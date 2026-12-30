"""
双层杜比视界（Profile 7）处理。

蓝光原盘的双层 DV 表现为同一片段内的两条视频流：
    v:0  2160p 基础层（BL），通常只有 HDR10 静态元数据
    v:1  1080p 增强层（EL），携带 Dolby Vision RPU 与 Metadata

ffmpeg 的流复制会丢弃 EL，导致输出退化为 HDR10。mkvmerge（103+）能识别 EL，
把 RPU 合并进基础层，并在 MKV 的 Block Addition Mapping 中写入 dvcC（Dolby Vision
configuration）与 hvcE（增强层配置），因此播放器可正常识别为杜比视界。

本模块负责：
1. 探测片段是否为双层 DV；
2. 在有 mkvmerge 时用它封装，产出带 DV 配置的 MKV；
3. 解析 dvcC 得到 Profile 与兼容标识，供页面展示。
"""

import json
import os
import shutil
import struct
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.sdk.logging import logger

from .playlist import RemuxSource

# mkvmerge 安装目录（AppImage 解包后的固定位置）
MKVTOOLNIX_HOME = Path("/config/tools/mkvtoolnix")
# 是否启用 MKVToolNix（由插件设置控制；关闭时全程只用 ffmpeg）
MKVTOOLNIX_ENABLED = False
# 备选：系统 PATH 中的 mkvmerge
_MKVTOOLNIX_FALLBACK = ("mkvmerge", "mkvinfo")
# 单帧探测超时（秒）
_PROBE_TIMEOUT = 180
# dvcC 的 block addition 类型 ID
_DVCC_TYPE = 1685480259
_HVCE_TYPE = 1752589125


@dataclass
class DoblyVisionInfo:
    """杜比视界探测结果。"""

    # 是否为双层杜比视界
    dual_layer: bool
    # 视频流数量
    video_count: int
    # 基础层分辨率（如 3840x2160）
    base_size: str = ""
    # 增强层分辨率
    enhancement_size: str = ""
    # 说明
    detail: str = ""


def _env_with_libs() -> Dict[str, str]:
    """
    构造带 mkvmerge 库路径的环境变量。

    :return: 环境变量字典
    """
    env = dict(os.environ)
    lib_dir = MKVTOOLNIX_HOME / "lib"
    if lib_dir.is_dir():
        existing = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = f"{lib_dir}:{existing}" if existing else str(lib_dir)
    return env


def mkvmerge_path() -> Optional[str]:
    """
    返回可用的 mkvmerge 可执行文件。

    插件设置里的「启用 MKVToolNix」关闭时直接返回 None，
    所有调用点（双层杜比视界、DVD 字幕占位、ffmpeg 失败回退）随之退回纯 ffmpeg 流程。

    :return: 路径；关闭或不可用时返回 None
    """
    if not MKVTOOLNIX_ENABLED:
        return None
    local = MKVTOOLNIX_HOME / "mkvmerge"
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    found = shutil.which(_MKVTOOLNIX_FALLBACK[0])
    return found or None


def mkvmerge_available() -> bool:
    """
    判断 mkvmerge 是否可用。

    :return: 可用返回 True
    """
    return mkvmerge_path() is not None


def detect_dual_layer(sample: Path, ffprobe: str = "ffprobe") -> DoblyVisionInfo:
    """
    探测片段是否为双层杜比视界（BL + EL 两条视频流）。

    判据：
      1. ffprobe 的 v 流列表恰好包含 2 条视频流；
      2. 第一条（BL）宽度 >= 1900（2160p 级别）；
      3. 第二条（EL）携带 Dolby Vision RPU 侧数据——蓝光双层 DV 的 RPU 只存在于 EL。

    :param sample: 片段路径
    :param ffprobe: ffprobe 可执行文件
    :return: 探测结果
    """
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v", "-show_entries",
             "stream=index,width,height", "-of", "json", str(sample)],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT, check=False,
        )
        data = json.loads(result.stdout or "{}")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as err:
        logger.warning(f"BDMV Remux：探测视频流失败 {err}")
        return DoblyVisionInfo(dual_layer=False, video_count=0, detail=str(err))
    streams = data.get("streams") or []
    sizes = [(str(item.get("width") or 0), str(item.get("height") or 0)) for item in streams]
    base_size = f"{sizes[0][0]}x{sizes[0][1]}" if sizes else ""
    if len(sizes) != 2:
        return DoblyVisionInfo(dual_layer=False, video_count=len(sizes), base_size=base_size,
                               detail="单视频流，按普通 HDR10 处理" if len(sizes) < 2 else "视频流数量异常")
    enhancement_size = f"{sizes[1][0]}x{sizes[1][1]}"
    base_width = int(sizes[0][0] or 0)
    if base_width < 1900:
        return DoblyVisionInfo(dual_layer=False, video_count=2, base_size=base_size,
                               enhancement_size=enhancement_size,
                               detail="第二条视频流不是双层 DV 结构（基础层非 2160p）")
    if not _stream_has_dolby_vision(sample, 1, ffprobe):
        return DoblyVisionInfo(dual_layer=False, video_count=2, base_size=base_size,
                               enhancement_size=enhancement_size,
                               detail="第二条视频流未发现杜比视界 RPU，按普通片源处理")
    return DoblyVisionInfo(
        dual_layer=True,
        video_count=2,
        base_size=base_size,
        enhancement_size=enhancement_size,
        detail="检测到双层杜比视界（BL + EL），使用 mkvmerge 合并 RPU",
    )


def _stream_has_dolby_vision(sample: Path, stream_index: int, ffprobe: str = "ffprobe") -> bool:
    """
    检查指定视频流首帧是否含杜比视界侧数据。

    :param sample: 片段路径
    :param stream_index: 流序号（0 起）
    :param ffprobe: ffprobe 可执行文件
    :return: 含 Dolby Vision 侧数据返回 True
    """
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", f"v:{stream_index}", "-show_frames",
             "-read_intervals", "%+#1", "-show_entries", "frame=side_data_list",
             "-of", "json", str(sample)],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return "Dolby Vision" in (result.stdout or "")


# MKV 中 Dolby Vision 配置元素的 ID
_DV_C = b"dvcC"
_DV_E = b"hvcE"
_HEAD_SCAN_BYTES = 8 * 1024 * 1024


def read_dv_config_fast(path: Path) -> Dict[str, str]:
    """
    直接扫描 MKV 文件头定位 dvcC，避免 mkvinfo 全文遍历（大文件会超时）。

    dvcC 数据布局：dv_version_major, dv_version_minor, 然后 2 字节含 profile/level，
    下一字节高 4 位为 BL 兼容标识。为兼容不同封装器写入的头部差异，
    在 dvcC 标识后的小窗口内匹配合法的版本字节（major=1, minor=0）。

    :param path: MKV 文件
    :return: {profile, level, bl_compat, label}；未找到返回空字典
    """
    try:
        with open(path, "rb") as handle:
            head = handle.read(_HEAD_SCAN_BYTES)
    except OSError as err:
        logger.debug(f"BDMV Remux：读取 {path.name} 头部失败 {err}")
        return {}
    pos = head.find(_DV_C)
    if pos < 0:
        return {}
    window = head[pos + len(_DV_C): pos + len(_DV_C) + 32]
    # 从窗口内寻找 dv_version_major=1, dv_version_minor=0 的起点
    for offset in range(0, max(0, len(window) - 4)):
        if window[offset] != 0x01 or window[offset + 1] != 0x00:
            continue
        values = list(window[offset:offset + 5])
        if len(values) < 5:
            break
        profile = (values[2] >> 1) & 0x7F
        level = ((values[2] & 0x01) << 5) | ((values[3] >> 3) & 0x1F)
        bl_compat = (values[4] >> 4) & 0x0F
        if profile > 15:
            continue
        return {
            "profile": str(profile),
            "level": str(level),
            "bl_compat": str(bl_compat),
            "label": f"Profile {profile}.{bl_compat}",
        }
    return {}


def read_dv_config(path: Path) -> Dict[str, str]:
    """
    读取 MKV 中的 dvcC 配置，解析 Profile 与兼容标识。

    只看文件头：dvcC 位于 MKV 头部轨道的 Block Addition Mapping 中，
    头部 8MB 扫描足以覆盖。不做 mkvinfo 全文遍历，因为它是逐包解析，
    几十 GB 的成品文件会跑上数分钟甚至超时，而 SDR 片源必然扫不到结果。

    :param path: MKV 文件
    :return: {profile, level, bl_compat, label}；未找到返回空字典
    """
    return read_dv_config_fast(path)


def parse_dv_config_text(text: str) -> Dict[str, str]:
    """
    从 mkvinfo 输出中解析 dvcC 数据。

    mkvinfo 的详细输出形如：
        |   + Block addition ID type: 1685480259 (dvcC) at 4390
        |   + Block addition ID extra data: length 24, data: 0x01 0x00 0x0e ...

    :param text: mkvinfo 详细输出
    :return: {profile, level, bl_compat, label}
    """
    lines = (text or "").splitlines()
    for index, line in enumerate(lines):
        if "(dvcC)" not in line:
            continue
        # 数据可能在同行，也可能在紧随的若干行内
        for probe in lines[index:index + 4]:
            if "data:" not in probe:
                continue
            hex_part = probe.split("data:", 1)[1]
            values: List[int] = []
            for token in hex_part.replace(",", " ").split():
                if not token.startswith("0x"):
                    if values:
                        break
                    continue
                try:
                    values.append(int(token, 16))
                except ValueError:
                    break
            if len(values) < 5:
                continue
            profile = (values[2] >> 1) & 0x7F
            level = ((values[2] & 0x01) << 5) | ((values[3] >> 3) & 0x1F)
            bl_compat = (values[4] >> 4) & 0x0F
            return {
                "profile": str(profile),
                "level": str(level),
                "bl_compat": str(bl_compat),
                "label": f"Profile {profile}.{bl_compat}",
            }
    return {}


class MkvmergeRemuxer:
    """使用 mkvmerge 把原盘片段封装为 MKV，保留杜比视界配置。"""

    def __init__(self, timeout_seconds: int = 6 * 3600) -> None:
        """
        初始化。

        :param timeout_seconds: 单部电影超时秒数
        """
        self._timeout = max(60, int(timeout_seconds))
        self._process: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        # 是否由用户主动终止
        self._terminated = False

    def available(self) -> bool:
        """
        返回 mkvmerge 是否可用。

        :return: 可用返回 True
        """
        return mkvmerge_available()

    def remux(
        self,
        sources: Sequence[RemuxSource],
        target: Path,
        audio_tracks: Optional[List[int]] = None,
        subtitle_tracks: Optional[List[int]] = None,
        include_subtitles: bool = True,
        progress_cb=None,
        playlist: Optional[Path] = None,
    ) -> Tuple[bool, str]:
        """
        封装为 MKV。

        :param sources: 片段列表（通常只有一个）
        :param target: 输出文件
        :param audio_tracks: 保留的第几条音轨（1 起，按 mkvmerge 识别顺序）；None 表示全部
        :param subtitle_tracks: 保留的第几条字幕（1 起）；None 表示全部
        :param include_subtitles: 是否包含字幕
        :param progress_cb: 进度回调，接收 0-100 的进度值
        :param playlist: 播放列表（mpls）路径；多片段时以它作为输入让 mkvmerge 串接整条播放列表
        :return: (是否成功, 错误说明)
        """
        binary = mkvmerge_path()
        if not binary:
            return False, "未找到 mkvmerge，无法处理双层杜比视界"
        if not sources:
            return False, "没有可封装的片段"
        # 多片段播放列表（分段正片）：mkvmerge 的多个输入是并行轨道而非串接，
        # 只取 sources[0] 会只写出第一个片段（实测《地球特派员》55 段只写出 56.9 秒）。
        # mkvmerge 原生支持以 mpls 作为输入按播放顺序串接整条播放列表，此时改用它。
        if len(sources) > 1 and playlist is not None and Path(playlist).is_file():
            source = str(playlist)
        else:
            source = str(sources[0].path)
        args: List[str] = [binary, "-o", str(target), "--no-date", "--disable-track-statistics-tags"]
        if audio_tracks is not None:
            track_ids = self._select_track_ids(source, "audio", audio_tracks)
            if not track_ids:
                return False, "无法匹配要保留的音轨"
            args += ["--audio-tracks", ",".join(str(item) for item in track_ids)]
        if not include_subtitles:
            args += ["--no-subtitles"]
        elif subtitle_tracks:
            track_ids = self._select_track_ids(source, "subtitles", subtitle_tracks)
            if track_ids:
                args += ["--subtitle-tracks", ",".join(str(item) for item in track_ids)]
        # 语言与默认轨：mkvmerge 不会自动把原盘语言写进 MKV 轨道（mkvmerge -J 才读得到），
        # 用 --language/--default-track 显式写入；默认字幕优先第一条中文轨，没有中文取第一条
        args += self._language_and_default_args(source, include_subtitles)
        args.append(source)
        logger.info(f"BDMV Remux：使用 mkvmerge 封装 {target.name}")
        try:
            with self._lock:
                self._process = subprocess.Popen(
                    args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, env=_env_with_libs(),
                )
                process = self._process
            assert process.stdout is not None
            errors: List[str] = []
            for line in process.stdout:
                # 保留 mkvmerge 的 Error: 行：失败时它就是唯一线索
                # （原来只回「返回码 2」，看不出到底是哪条轨道/哪个片段出问题）
                if line.startswith("Error:"):
                    errors.append(line.strip())
                if progress_cb is None:
                    continue
                percent = _parse_mkvmerge_progress(line)
                if percent is not None:
                    progress_cb(percent)
            code = process.wait(timeout=self._timeout)
        except subprocess.TimeoutExpired:
            self.cancel()
            return False, "封装超时"
        except (OSError, subprocess.SubprocessError) as err:
            return False, f"封装失败：{err}"
        finally:
            with self._lock:
                self._process = None
        if code != 0:
            # 主动终止不是错误，交由上层判定为手动停止
            if self._terminated:
                return False, "canceled"
            detail = _explain_mkvmerge_error(errors)
            if detail:
                return False, detail
            return False, f"mkvmerge 返回码 {code}"
        return True, ""

    def _inspect_tracks(self, source: str) -> List[Dict[str, Any]]:
        """
        用 mkvmerge -J 读取源的全部轨道（含 id、类型、语言、名称）。

        :param source: 输入文件
        :return: 轨道列表；失败时返回空列表
        """
        binary = mkvmerge_path()
        if not binary:
            return []
        try:
            result = subprocess.run(
                [binary, "-J", source], capture_output=True, text=True,
                timeout=_PROBE_TIMEOUT, check=False, env=_env_with_libs(),
            )
            data = json.loads(result.stdout or "{}")
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as err:
            logger.warning(f"BDMV Remux：读取轨道列表失败 {err}")
            return []
        return list(data.get("tracks") or [])

    def _language_and_default_args(self, source: str, include_subtitles: bool) -> List[str]:
        """
        生成写入轨道语言与默认轨的 mkvmerge 参数。

        mkvmerge 不会把源 TS 的声明语言自动写进输出：中文/英文语言标签会丢成 und。
        这里用 --language 按轨道号补回语言，并用 --default-track 设默认轨：
        音轨取第一条，字幕取第一条中文轨（无中文时取第一条）。

        :param source: 输入文件
        :param include_subtitles: 输出是否包含字幕轨
        :return: 追加到 mkvmerge 命令的参数
        """
        tracks = self._inspect_tracks(source)
        args: List[str] = []
        if not tracks:
            return args
        audio_tracks = [t for t in tracks if t.get("type") == "audio"]
        subtitle_tracks = [t for t in tracks if t.get("type") == "subtitles"]
        for index, track in enumerate(audio_tracks):
            language = self._track_language(track)
            if language:
                args += ["--language", f"{track.get('id')}:{language}"]
            # mkvmerge 默认把所有音轨都标成 default，非默认轨必须显式写 :no
            args += ["--default-track", f"{track.get('id')}:{'yes' if index == 0 else 'no'}"]
        if include_subtitles and subtitle_tracks:
            chosen = 0
            for index, track in enumerate(subtitle_tracks):
                if self._track_language(track) in {"chi", "zho", "cmn", "chs", "cht"}:
                    chosen = index
                    break
            for index, track in enumerate(subtitle_tracks):
                language = self._track_language(track)
                if language:
                    args += ["--language", f"{track.get('id')}:{language}"]
                args += ["--default-track", f"{track.get('id')}:{'yes' if index == chosen else 'no'}"]
        return args

    @staticmethod
    def _track_language(track: Dict[str, Any]) -> str:
        """
        取 mkvmerge -J 轨道语言，过滤 und 等无效值。

        :param track: mkvmerge -J 的单个轨道对象
        :return: 语言代码；未知时返回空字符串
        """
        props = track.get("properties") or {}
        language = str(props.get("language") or "").strip().lower()
        if language in {"", "und", "unknown"}:
            return ""
        return language

    def _select_track_ids(self, source: str, track_type: str, wanted: List[int]) -> List[int]:
        """
        把“第几条”映射为 mkvmerge 的轨道号。

        :param source: 输入文件
        :param track_type: mkvmerge 的轨道类型（audio / subtitles）
        :param wanted: 需要的序号（1 起）
        :return: mkvmerge 轨道号列表
        """
        binary = mkvmerge_path()
        if not binary:
            return []
        try:
            result = subprocess.run(
                [binary, "-J", source], capture_output=True, text=True,
                timeout=_PROBE_TIMEOUT, check=False, env=_env_with_libs(),
            )
            data = json.loads(result.stdout or "{}")
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as err:
            logger.warning(f"BDMV Remux：读取轨道列表失败 {err}")
            return []
        tracks = [item for item in data.get("tracks") or [] if item.get("type") == track_type]
        selected: List[int] = []
        for index in sorted(wanted):
            position = index - 1
            if 0 <= position < len(tracks):
                selected.append(int(tracks[position].get("id")))
        return selected

    def cancel(self) -> None:
        """终止当前封装进程。"""
        self._terminated = True
        with self._lock:
            process = self._process
        if process and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=15)
            except (subprocess.SubprocessError, OSError):
                try:
                    process.kill()
                except (subprocess.SubprocessError, OSError):
                    pass


def _explain_mkvmerge_error(errors: List[str]) -> str:
    """
    把 mkvmerge 的 Error 行翻成用户能照着做的提示。

    目前只处理「多片段播放列表拼接时轨道对不上」这一类（实测《地球特派员》
    00000.mpls 的 55 段里 00056.m2ts 的 E-AC-3 是 4 声道，其余片段是 8 声道，
    mkvmerge 拒绝把这两条音轨接在一起，返回码 2）。

    :param errors: mkvmerge 的 Error 行
    :return: 可读的提示；不认识的错误返回空字符串（调用方回退到「返回码 N」）
    """
    if not errors:
        return ""
    text = " ".join(errors)
    if "cannot be appended to the track" not in text:
        return ""
    # 例：The track number 4 from the file '.../00056.m2ts' cannot be appended to
    #     the track number 4 from the file '.../00053.m2ts'. The number of channels
    #     of the two audio tracks is different: 4 and 8
    import re as _re

    match = _re.search(
        r"track number (\d+) from the file '([^']+)' cannot be appended to the track number (\d+)"
        r" from the file '([^']+)'",
        text,
    )
    if match:
        track_a, file_a, _track_b, file_b = match.groups()
        name_a = Path(file_a).name
        name_b = Path(file_b).name
        reason = ""
        ch = _re.search(r"The number of channels of the two audio tracks is different:\s*(\S+) and (\S+)", text)
        if ch:
            reason = f"（声道数不同：{ch.group(1)} vs {ch.group(2)}）"
        else:
            other = _re.search(r"of the two [^:]*is different:\s*(.+)$", text)
            if other:
                reason = f"（{other.group(1).strip()}）"
        return (
            f"该原盘各片段的轨道不一致：{name_a} 的第 {track_a} 条轨道与 {name_b} 的对应轨道对不上{reason}，"
            "mkvmerge 拼接时会拒绝。请在「原盘预览」里只勾选各片段一致的轨道"
            "（通常保留第 1 条音轨即可），再重新开始整理"
        )
    return (
        "该原盘各片段的轨道不一致，mkvmerge 拼接时拒绝；"
        "请在「原盘预览」里只勾选各片段一致的轨道后再重新整理"
    )


def _parse_mkvmerge_progress(line: str) -> Optional[float]:
    """
    解析 mkvmerge 进度输出。

    :param line: 输出行
    :return: 0-100 的进度；无法解析时返回 None
    """
    marker = "Progress:"
    if marker not in line:
        return None
    try:
        text = line.split(marker, 1)[1].strip().rstrip("%")
    except IndexError:
        return None
    try:
        return max(0.0, min(100.0, float(text)))
    except ValueError:
        return None


def probe_languages(target: Path, timeout: int = 120) -> List[Dict[str, Any]]:
    """
    用 mkvmerge 读取轨道声明信息（语言、名称、类型），按 mkvmerge 轨道顺序返回。

    蓝光原盘的音轨/字幕语言写在 TS 的节目描述里，ffmpeg 通常读不到
    （预览会显示“未标注”），而 mkvmerge 能正确解码并给出 eng/chi/jpn 等代码。
    这里只做只读探测，不参与封装。

    :param target: m2ts 片段或 mpls 播放列表
    :param timeout: 超时秒数
    :return: [{type, language, name, channels}]，顺序与 mkvmerge 轨道号一致；不可用时返回空列表
    """
    binary = mkvmerge_path()
    if not binary:
        return []
    try:
        result = subprocess.run(
            [binary, "-J", str(target)],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_env_with_libs(),
        )
    except (OSError, subprocess.SubprocessError) as err:
        logger.debug(f"BDMV Remux：mkvmerge 探测语言失败 {err}")
        return []
    if result.returncode != 0:
        logger.debug(f"BDMV Remux：mkvmerge 探测 {target.name} 返回 {result.returncode}")
        return []
    try:
        data = json.loads(result.stdout or "{}")
    except ValueError:
        return []
    tracks: List[Dict[str, Any]] = []
    for track in data.get("tracks") or []:
        props = track.get("properties") or {}
        tracks.append({
            "type": str(track.get("type") or ""),
            "language": str(props.get("language") or ""),
            "name": str(props.get("track_name") or ""),
            "code": str(props.get("codec_id") or track.get("codec") or ""),
            "channels": props.get("audio_channels"),
        })
    return tracks


def set_mkvtoolnix_enabled(enabled: bool) -> None:
    """
    设置是否启用 MKVToolNix。

    :param enabled: True 表示允许使用 mkvmerge / mkvextract
    :return: 无返回值
    """
    global MKVTOOLNIX_ENABLED
    MKVTOOLNIX_ENABLED = bool(enabled)
