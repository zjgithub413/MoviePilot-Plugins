"""
媒体文件流信息探测：优先 ffprobe，语言缺失时用 mkvmerge 兜底。

原盘与压制版的目录名、下载记录常常缺失音轨与字幕信息，导致规则组无法判断
（例如“缺少 CNSUB 的实际信息”）。本模块只对**存在重复的电影目录**探测，
每个版本读一次文件头，得到真实的：

- 视频：分辨率、编码、位深、HDR/SDR、3D；
- 音轨：格式与声道（truehd / dts hd ma / atmos / lpcm / ac3 / eac3 / aac）、语言；
- 字幕：语言码，含 zho/chi/cmn/yue 时补充中文字幕标记。

为什么需要两套工具：ffprobe 能读 mkv/mp4/ts 的完整标签与分辨率，但对蓝光 m2ts 的
PMT 语言描述符不做解析（实测语言全为空）；mkvmerge -J 能正确读出 m2ts 的轨道语言，
因此 ffprobe 结果缺少语言时用 mkvmerge 补一次。

探测结果按「路径 + 大小 + 修改时间」缓存到插件数据，文件未变化不会重复调用。
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.sdk.logging import logger

# 单次探测的最长等待时间（秒）
PROBE_TIMEOUT = 180
# 单次探测最多读取的字节数，避免在超大文件上做全量扫描
PROBE_READ_LIMIT = 64 * 1024 * 1024
# 缓存版本号：解析规则变化时递增，使旧缓存失效
# v2：无语言标签的字幕流记为 `sub und`，旧缓存里缺这条文本
# v3：补记字幕流条数 `subcount N`（无语言字幕会被去重成一条，条数另行保存）
CACHE_VERSION = 3
# 缓存最多保留的条目数
CACHE_LIMIT = 4000
# 音视频扩展名
MEDIA_EXTENSIONS = {
    ".mkv", ".mp4", ".m4v", ".avi", ".ts", ".m2ts", ".mts", ".mov",
    ".wmv", ".flv", ".mpg", ".mpeg", ".rmvb", ".webm",
}
# 中文字幕语言码（含 BCP-47 前缀与简体/繁体标记）
CHINESE_LANGS = {"zho", "chi", "cmn", "yue", "zh", "chs", "cht"}
# ffprobe codec_name → 规则文本
VIDEO_CODEC_LABELS = {
    "hevc": "hevc", "h265": "hevc",
    "h264": "h264", "avc": "h264",
    "mpeg2video": "mpeg 2", "mpeg2": "mpeg 2",
    "vc1": "vc 1", "mpeg4": "mpeg 4", "av1": "av1",
}
AUDIO_CODEC_LABELS = {
    "truehd": "truehd", "dts": "dts", "eac3": "eac3", "ac3": "ac3",
    "aac": "aac", "flac": "flac", "mp3": "mp3", "opus": "opus",
}
# mkvmerge track codec → 规则文本（小写包含匹配）
MKV_VIDEO_CODECS = (("hevc", "hevc"), ("avc", "h264"), ("mpeg-2", "mpeg 2"), ("vc-1", "vc 1"))
MKV_AUDIO_CODECS = (
    ("truehd", "truehd"), ("dts-hd ma", "dts hd ma"), ("dts-hd", "dts hd"),
    ("dts", "dts"), ("e-ac3", "eac3"), ("ac-3", "ac3"), ("aac", "aac"),
    ("flac", "flac"), ("pcm", "lpcm"), ("opus", "opus"),
)


def ffprobe_path() -> Optional[str]:
    """
    返回可用的 ffprobe 路径。

    :return: ffprobe 路径；未安装时返回 None
    """
    return shutil.which("ffprobe")


def mkvmerge_path() -> Optional[str]:
    """
    返回可用的 mkvmerge 路径（兼容 MoviePilot 自带的 mkvtoolnix 目录）。

    :return: mkvmerge 路径；未安装时返回 None
    """
    # 设置里关闭「启用 MKVToolNix」时完全不调用 mkvmerge，只靠 ffprobe 探测
    from .config import mkvtoolnix_enabled

    if not mkvtoolnix_enabled():
        return None
    # 优先使用 /config/tools 下的持久化安装（容器重建后依然存在），
    # 该套件动态链接自带库，直接执行二进制会因缺少 libboost 等库失败，
    # 必须经 mkvmerge.sh 包装脚本设置 LD_LIBRARY_PATH 后才能运行
    for wrapper in (
        "/config/tools/mkvtoolnix/mkvmerge.sh",
        "/config/tools/mkvmerge.sh",
    ):
        if Path(wrapper).is_file() and _mkvmerge_works(wrapper):
            return wrapper
    found = shutil.which("mkvmerge")
    if found and _mkvmerge_works(found):
        return found
    for candidate in ("/config/tools/mkvtoolnix/mkvmerge", "/usr/local/bin/mkvmerge"):
        if Path(candidate).is_file() and _mkvmerge_works(candidate):
            return candidate
    return None


def _mkvmerge_works(binary: str) -> bool:
    """
    判断 mkvmerge 可执行文件能否正常运行（动态库是否齐全）。

    :param binary: 可执行文件路径
    :return: 能输出版本信息时返回 True
    """
    output = _run([binary, "--version"], env=_mkvmerge_env(binary))
    return bool(output) and b"mkvmerge" in output


def _mkvmerge_env(binary: str) -> Dict[str, str]:
    """
    构造 mkvmerge 运行环境：自带目录需要额外指定共享库路径。

    :param binary: mkvmerge 路径
    :return: 环境变量
    """
    env = dict(os.environ)
    base = Path(binary).parent
    lib = base / "lib"
    if lib.is_dir():
        current = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = f"{lib}:{current}" if current else str(lib)
    return env


def cache_key(path: Path) -> str:
    """
    生成探测缓存的键：路径 + 大小 + 修改时间 + 缓存版本。

    :param path: 媒体文件
    :return: 缓存键
    """
    try:
        stat = path.stat()
        return f"v{CACHE_VERSION}|{path}|{stat.st_size}|{int(stat.st_mtime)}"
    except OSError:
        return ""


def _resolution_text(height: Any) -> Optional[str]:
    """
    根据高度返回分辨率文本。

    :param height: 画面高度
    :return: 分辨率文本；无法判断时返回 None
    """
    try:
        value = int(height or 0)
    except (TypeError, ValueError):
        return None
    if value >= 1600:
        return "2160p 4k uhd"
    if value >= 900:
        return "1080p"
    if value >= 600:
        return "720p"
    if value >= 360:
        return "480p"
    return None


def _is_chinese(language: str) -> bool:
    """
    判断语言码是否为中文。

    :param language: 语言码（可能带地区后缀）
    :return: 中文时返回 True
    """
    code = (language or "").strip().casefold()
    if not code:
        return False
    return code.split("-")[0] in CHINESE_LANGS or code in CHINESE_LANGS


def _finalize(texts: List[str]) -> Dict[str, Any]:
    """
    去重并补充中文字幕标记。

    :param texts: 原始技术文本
    :return: {"texts": [...]}
    """
    unique: List[str] = []
    chinese = False
    for item in texts:
        if not item:
            continue
        if item.startswith("sub ") and _is_chinese(item[4:]):
            chinese = True
        if item not in unique:
            unique.append(item)
    if chinese:
        for extra in ("cmsub", "中字", "chs", "cht"):
            if extra not in unique:
                unique.append(extra)
    return {"texts": unique, "chinese_sub": chinese}


def analyse_ffprobe(probe: Dict[str, Any]) -> Dict[str, Any]:
    """
    把 ffprobe 结果整理成规则可用的技术文本。

    :param probe: ffprobe JSON
    :return: {"texts": [...]}
    """
    texts: List[str] = []
    subtitle_streams = 0
    for stream in probe.get("streams") or []:
        kind = str(stream.get("codec_type") or "")
        tags = stream.get("tags") or {}
        language = str(tags.get("language") or "").strip().casefold()
        if kind == "subtitle":
            subtitle_streams += 1
        if kind == "video":
            codec = str(stream.get("codec_name") or "").casefold()
            label = VIDEO_CODEC_LABELS.get(codec, codec)
            if label:
                texts.append(label)
            resolution = _resolution_text(stream.get("height"))
            if resolution:
                texts.append(resolution)
            # 码率是区分“重编码压缩”与“REMUX（原盘码率直拷）”最直接的依据
            bitrate = _video_bitrate(stream, tags)
            if not bitrate:
                # 蓝光 m2ts 常没有逐流统计标签，退回整文件码率（TOTAL_BITRATE / format）
                bitrate = _fallback_bitrate(probe, stream)
            if bitrate:
                texts.append(f"{round(bitrate / 1e6)}mbps")
                texts.append(f"video bitrate {round(bitrate / 1e6)}mbps")
            if "10" in str(stream.get("pix_fmt") or ""):
                texts.append("10bit")
            transfer = str(stream.get("color_transfer") or "").casefold()
            if transfer in {"smpte2084", "arib-std-b67"}:
                texts.append("hdr")
            elif transfer:
                texts.append("sdr")
            for side in stream.get("side_data_list") or []:
                if "dovi" in str(side.get("side_data_type") or "").lower():
                    texts.append("dovi 杜比视界")
        elif kind == "audio":
            texts.extend(_ffprobe_audio(stream, language))
        elif kind == "subtitle":
            # 蓝光 PGS 等图形字幕的语言标签常为空，此时仍要记一笔字幕流，
            # 否则“多条字幕”的完整度判断会因缺语言而误判为没有字幕
            if language:
                texts.append(f"sub {language}")
            else:
                texts.append("sub und")
                if "pgs" in codec or "hdmv" in codec:
                    texts.append("subtitle pgs")
    # 字幕流条数：无语言字幕会被去重成一条 `sub und`，需要单独记下真实条数，
    # 供 REMUX 的“多条字幕”完整度判断使用（例如 2 条 PGS 无语言标记）
    if subtitle_streams:
        texts.append(f"subcount {subtitle_streams}")
    return _finalize(texts)


def _video_bitrate(stream: Dict[str, Any], tags: Dict[str, Any]) -> Optional[float]:
    """
    读取视频流码率（bps）。

    ffprobe 对 mkv 常把码率放在统计标签里（`BPS` / `BPS-eng`），
    只有拿不到标签时才退回 stream.bit_rate 字段。

    :param stream: ffprobe 视频流
    :param tags: 该流的标签
    :return: 码率（bps）；无法获取时返回 None
    """
    for key in ("BPS", "BPS-eng", "bps", "bit_rate"):
        raw = tags.get(key, stream.get(key))
        try:
            value = float(str(raw))
        except (TypeError, ValueError):
            continue
        if value > 0:
            return value
    return None


def _fallback_bitrate(probe: Dict[str, Any], stream: Dict[str, Any]) -> Optional[float]:
    """
    逐流码率缺失时，用整文件码率估算视频码率。

    蓝光 m2ts 常常没有 `BPS` 统计标签，但 `format.bit_rate` 或
    `format.tags.TOTAL_BITRATE` 有整文件平均码率；视频占比通常 >85%，
    用于“和原盘比码率”这种相对判断足够准确。

    :param probe: ffprobe JSON
    :param stream: 视频流
    :return: 估算的视频码率（bps）；无法获取时返回 None
    """
    fmt = probe.get("format") or {}
    tags = fmt.get("tags") or {}
    for key in ("bit_rate", "BIT_RATE", "TOTAL_BITRATE"):
        raw = fmt.get(key) or tags.get(key)
        try:
            value = float(str(raw))
        except (TypeError, ValueError):
            continue
        if value > 0:
            return value * 0.9
    # 最后用 文件大小 / 时长 估算
    size = fmt.get("size")
    duration = fmt.get("duration")
    try:
        if size and duration and float(duration) > 0:
            return float(size) * 8 / float(duration) * 0.9
    except (TypeError, ValueError):
        pass
    return None


def _ffprobe_audio(stream: Dict[str, Any], language: str) -> List[str]:
    """
    把一条 ffprobe 音频流转成文本。

    :param stream: ffprobe 音频流
    :param language: 语言码
    :return: 文本列表
    """
    codec = str(stream.get("codec_name") or "").casefold()
    label = AUDIO_CODEC_LABELS.get(codec, "")
    if codec.startswith("pcm_"):
        label = "lpcm"
    profile = str(stream.get("profile") or "").casefold()
    if codec in {"dts", "dca"}:
        if "ma" in profile or "master" in profile:
            label = "dts hd ma"
        elif "hd" in profile or "hires" in profile:
            label = "dts hd"
    if not label:
        return []
    texts = [label]
    channels = stream.get("channels")
    if channels:
        texts.append(f"{label} {channels}ch")
    if language:
        texts.append(f"{label} {language}")
    tags = stream.get("tags") or {}
    if "atmos" in str(tags.get("title") or "").casefold() or "atmos" in profile:
        texts.append("atmos")
    return texts


def analyse_mkvmerge(probe: Dict[str, Any]) -> Dict[str, Any]:
    """
    把 mkvmerge -J 的结果整理成规则可用的技术文本。

    :param probe: mkvmerge JSON
    :return: {"texts": [...]}
    """
    texts: List[str] = []
    for track in probe.get("tracks") or []:
        kind = str(track.get("type") or "")
        codec = str(track.get("codec") or "").casefold()
        props = track.get("properties") or {}
        language = str(props.get("language") or "").strip().casefold()
        if language in {"und", "undefined", ""}:
            language = ""
        if kind == "video":
            for needle, label in MKV_VIDEO_CODECS:
                if needle in codec:
                    texts.append(label)
                    break
            dimensions = str(props.get("pixel_dimensions") or "")
            if "x" in dimensions:
                height = dimensions.rsplit("x", 1)[-1]
                resolution = _resolution_text(height)
                if resolution:
                    texts.append(resolution)
            if props.get("stereo_mode"):
                texts.append("3d")
        elif kind == "audio":
            label = ""
            for needle, candidate in MKV_AUDIO_CODECS:
                if needle in codec:
                    label = candidate
                    break
            if not label:
                continue
            texts.append(label)
            channels = props.get("audio_channels") or props.get("audio_channels_original")
            if channels:
                texts.append(f"{label} {channels}ch")
            if language:
                texts.append(f"{label} {language}")
        elif kind == "subtitles":
            if language:
                texts.append(f"sub {language}")
    return _finalize(texts)


def _run(command: List[str], env: Optional[Dict[str, str]] = None) -> Optional[bytes]:
    """
    执行外部命令，返回标准输出。

    :param command: 命令参数
    :param env: 环境变量
    :return: 标准输出；失败时返回 None
    """
    try:
        result = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=PROBE_TIMEOUT, check=False, env=env or dict(os.environ),
        )
    except (OSError, subprocess.SubprocessError) as err:
        logger.debug(f"重复清理：探测命令失败 {command[:1]} {err}")
        return None
    if result.returncode != 0:
        logger.debug(
            "重复清理：探测命令返回 %s %s",
            result.returncode, (result.stderr or b"")[:200],
        )
        return None
    return result.stdout


def run_ffprobe(binary: str, target: Path) -> Optional[Dict[str, Any]]:
    """
    用 ffprobe 读取文件流信息。

    :param binary: ffprobe 路径
    :param target: 媒体文件
    :return: ffprobe JSON；失败时返回 None
    """
    command = [
        binary, "-v", "error", "-hide_banner",
        "-probesize", str(PROBE_READ_LIMIT), "-analyzeduration", str(PROBE_READ_LIMIT),
        "-print_format", "json", "-show_streams", "-show_format", "-show_programs",
        str(target),
    ]
    output = _run(command)
    if not output:
        return None
    try:
        return json.loads(output.decode("utf-8", "replace") or "{}")
    except ValueError:
        return None


def run_mkvmerge(binary: str, target: Path) -> Optional[Dict[str, Any]]:
    """
    用 mkvmerge -J 读取文件轨道信息（可解析蓝光 m2ts 的语言标签）。

    :param binary: mkvmerge 路径
    :param target: 媒体文件
    :return: mkvmerge JSON；失败时返回 None
    """
    output = _run([binary, "-J", str(target)], env=_mkvmerge_env(binary))
    if not output:
        return None
    text = output.decode("utf-8", "replace").strip()
    # mkvmerge 成功时返回 JSON，失败时返回纯文本提示
    if not text.startswith("{"):
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


class ProbeCache:
    """探测结果缓存：按文件身份保存，避免每次扫描重复调用外部工具。"""

    def __init__(self, data: Optional[Dict[str, Any]] = None) -> None:
        """
        初始化缓存。

        :param data: 已保存的缓存内容
        """
        self._data: Dict[str, Any] = dict(data or {})
        self._dirty = False
        self._ffprobe = ffprobe_path()
        self._mkvmerge = mkvmerge_path()

    @property
    def available(self) -> bool:
        """
        返回当前环境是否至少有一个可用的探测工具。

        :return: 可用时返回 True
        """
        return bool(self._ffprobe or self._mkvmerge)

    def lookup(self, path: Path) -> Optional[Dict[str, Any]]:
        """
        读取缓存中的探测结果。

        :param path: 媒体文件
        :return: 缓存结果；没有或已失效时返回 None
        """
        key = cache_key(path)
        if not key:
            return None
        return self._data.get(key)

    def analyse_file(self, path: Path) -> Optional[Dict[str, Any]]:
        """
        探测单个文件（命中缓存则直接返回）。

        ISO 镜像先只读挂载，再探测其中的正片，探测后立即卸载。
        先用 ffprobe 取完整信息；如果结果里没有任何字幕语言，再用 mkvmerge 补一次，
        因为 ffprobe 不解析蓝光 m2ts 的 PMT 语言描述符。

        :param path: 媒体文件
        :return: {"texts": [...], "sources": [...]}；无法探测时返回 None
        """
        cached = self.lookup(path)
        if cached is not None:
            return cached
        if path.suffix.casefold() == ".iso":
            info = analyse_iso(self, path)
            self._store(path, info)
            return info
        info = self.probe(path)
        self._store(path, info)
        return info

    def _store(self, path: Path, info: Optional[Dict[str, Any]]) -> None:
        """
        把探测结果写入缓存。

        :param path: 媒体文件
        :param info: 探测结果
        """
        if not info:
            return
        key = cache_key(path)
        if key:
            self._data[key] = info
            self._dirty = True

    def probe(self, path: Path) -> Optional[Dict[str, Any]]:
        """
        探测单个可读文件的流信息（不读写缓存）。

        :param path: 媒体文件（ISO 内部文件也可以）
        :return: {"texts": [...], "sources": [...]}；无法探测时返回 None
        """
        texts: List[str] = []
        sources: List[str] = []
        if self._ffprobe:
            data = run_ffprobe(self._ffprobe, path)
            if data:
                info = analyse_ffprobe(data)
                texts.extend(info["texts"])
                sources.append("ffprobe")
        needs_lang = not any(item.startswith("sub ") for item in texts)
        if needs_lang and self._mkvmerge:
            data = run_mkvmerge(self._mkvmerge, path)
            if data:
                info = analyse_mkvmerge(data)
                if info["texts"]:
                    texts.extend(info["texts"])
                    sources.append("mkvmerge")
        if not texts:
            return None
        final = _finalize(texts)
        final["sources"] = sources
        return final

    def export(self) -> Dict[str, Any]:
        """
        导出缓存数据供持久化。

        :return: 缓存字典
        """
        if len(self._data) > CACHE_LIMIT:
            self._data = dict(list(self._data.items())[-CACHE_LIMIT:])
        return self._data

    @property
    def dirty(self) -> bool:
        """
        返回缓存是否有未保存的变更。

        :return: 有变更时返回 True
        """
        return self._dirty


def is_probeable(path: Path) -> bool:
    """
    判断文件是否适合探测。

    :param path: 文件路径
    :return: 扩展名受支持时返回 True
    """
    return path.suffix.casefold() in MEDIA_EXTENSIONS


def probe_targets(entries: List[Any]) -> List[Tuple[Any, Path]]:
    """
    列出需要探测的文件：单文件版本取自身，原盘取正片 m2ts。

    :param entries: 版本条目
    :return: (条目, 探测目标) 列表
    """
    from . import disc

    result: List[Tuple[Any, Path]] = []
    for entry in entries:
        raw = getattr(entry, "path", None)
        if not raw:
            continue
        path = Path(str(raw))
        kind = str(getattr(entry, "kind", "") or "")
        if kind == "bluray":
            feature = disc.main_feature(path)
            if feature is not None:
                result.append((entry, feature))
            continue
        # ISO 镜像没有可直接读取的正片文件，由 analyse_iso 挂载后探测；
        # 这里把镜像本身作为探测目标交出去，否则枚举类版本永远拿不到流信息
        if path.suffix.casefold() == ".iso":
            if path.is_file():
                result.append((entry, path))
            continue
        if path.is_file() and is_probeable(path):
            result.append((entry, path))
    return result


# ISO 挂载点根目录：挂载成功后立刻探测并卸载，不会长期占用
ISO_MOUNT_ROOT = Path("/config/temp/iso_probe")
# 挂载 ISO 的操作超时（秒）
ISO_MOUNT_TIMEOUT = 30
# 单个 ISO 内最多尝试探测的正片候选数
ISO_FEATURE_CANDIDATES = 3


def _execute(command: List[str], timeout: int = ISO_MOUNT_TIMEOUT) -> Tuple[int, str, str]:
    """
    执行挂载相关命令，返回退出码与标准输出、标准错误。

    :param command: 命令参数
    :param timeout: 超时秒数
    :return: (退出码, 标准输出, 标准错误)
    """
    try:
        result = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, check=False,
        )
    except (OSError, subprocess.SubprocessError) as err:
        return 1, "", str(err)
    return (
        result.returncode,
        (result.stdout or b"").decode("utf-8", "replace"),
        (result.stderr or b"").decode("utf-8", "replace"),
    )


def mount_iso(image: Path) -> Optional[Path]:
    """
    用只读 loop 设备挂载 ISO 镜像。

    没有 loop 设备权限或挂载失败时返回 None；成功时返回挂载点，
    调用方必须用 `unmount_iso` 释放。

    :param image: ISO 镜像路径
    :return: 挂载点；失败时返回 None
    """
    losetup = shutil.which("losetup")
    mount = shutil.which("mount")
    if not losetup or not mount:
        logger.debug("重复清理：缺少 losetup/mount，跳过 ISO 探测")
        return None
    code, out, err = _execute([losetup, "-r", "-f", "--show", str(image)])
    if code != 0:
        logger.debug(f"重复清理：losetup 挂载 ISO 失败 {image} {err.strip()[:160]}")
        return None
    # --show 把设备名输出到 stdout；stdout 为空时再从 loop 表反查
    device = out.strip().splitlines()[-1] if out.strip() else ""
    if not device.startswith("/dev/loop"):
        code2, listing, _ = _execute([losetup, "-a"])
        if code2 == 0:
            for line in listing.splitlines():
                if str(image) in line and ":" in line:
                    device = line.split(":", 1)[0].strip()
                    break
    if not device.startswith("/dev/loop"):
        # 未能确定 loop 设备：此时镜像可能已被 losetup 绑定，必须显式释放，避免设备泄漏
        _release_by_image(image)
        return None
    ISO_MOUNT_ROOT.mkdir(parents=True, exist_ok=True)
    point = ISO_MOUNT_ROOT / f"{abs(hash(str(image)))}"
    point.mkdir(parents=True, exist_ok=True)
    code, _out, err = _execute([mount, "-o", "ro", device, str(point)])
    if code != 0:
        logger.debug(f"重复清理：mount ISO 失败 {image} {err.strip()[:160]}")
        _execute([losetup, "-d", device])
        _cleanup_dir(point)
        return None
    return point


def _release_by_image(image: Path) -> int:
    """
    释放挂载在指定镜像上的 loop 设备。

    用于异常路径：losetup 已经绑定镜像但后续步骤失败时，按镜像反查设备并解除绑定，
    防止多次扫描后 loop 设备被耗尽。

    :param image: ISO 镜像路径
    :return: 释放的设备数量
    """
    losetup = shutil.which("losetup")
    if not losetup:
        return 0
    code, out, _ = _execute([losetup, "-a"])
    if code != 0:
        return 0
    released = 0
    for line in out.splitlines():
        if str(image) not in line or ":" not in line:
            continue
        device = line.split(":", 1)[0].strip()
        if device.startswith("/dev/loop"):
            _execute([losetup, "-d", device])
            released += 1
    return released


def _cleanup_dir(point: Path) -> None:
    """
    删除空的挂载点目录。

    :param point: 挂载点
    """
    try:
        point.rmdir()
    except OSError:
        pass


def unmount_iso(point: Optional[Path]) -> None:
    """
    卸载 ISO 挂载点并释放对应 loop 设备。

    :param point: mount_iso 返回的挂载点
    """
    if point is None:
        return
    umount = shutil.which("umount") or "/bin/umount"
    _execute([umount, str(point)])
    # 找到该挂载点对应的 loop 设备并释放
    losetup = shutil.which("losetup")
    if losetup:
        code, out, _ = _execute([losetup, "-a"])
        if code == 0:
            for line in out.splitlines():
                if str(point) in line and ":" in line:
                    device = line.split(":", 1)[0].strip()
                    if device.startswith("/dev/loop"):
                        _execute([losetup, "-d", device])
    _cleanup_dir(point)


def iso_features(point: Path) -> List[Path]:
    """
    列出挂载后的 ISO 中体积最大的若干正片候选。

    :param point: ISO 挂载点
    :return: m2ts 文件列表（按体积降序）
    """
    stream_dir = point / "BDMV" / "STREAM"
    try:
        if not stream_dir.is_dir():
            return []
        videos = [item for item in stream_dir.iterdir() if item.suffix.casefold() in {".m2ts", ".mts"}]
    except OSError:
        return []
    videos.sort(key=lambda item: _safe_size(item), reverse=True)
    return videos[:ISO_FEATURE_CANDIDATES]


def _safe_size(path: Path) -> int:
    """
    读取文件大小，失败时返回 0。

    :param path: 文件路径
    :return: 字节数
    """
    try:
        return path.stat().st_size
    except OSError:
        return 0


def analyse_iso(cache: "ProbeCache", image: Path) -> Optional[Dict[str, Any]]:
    """
    挂载 ISO 后探测其主正片，探测完立即卸载。

    :param cache: 探测缓存（复用 ffprobe/mkvmerge 调用）
    :param image: ISO 镜像
    :return: 探测结果；挂载失败或没有正片时返回 None
    """
    point = mount_iso(image)
    if point is None:
        return None
    try:
        for candidate in iso_features(point):
            if _safe_size(candidate) < 1024 * 1024 * 1024:
                continue
            info = cache.probe(candidate)
            if info:
                info["sources"] = list(info.get("sources") or []) + ["iso-mount"]
                return info
        logger.debug(f"重复清理：ISO 中没有可探测的正片 {image}")
        return None
    finally:
        unmount_iso(point)


def enrich(entries: List[Any], cache: ProbeCache) -> int:
    """
    为多版本比对的条目补充探测出的技术文本。

    只处理传入的条目（调用方只传存在重复的电影），不会全库探测。

    :param entries: 需要比对的版本条目
    :param cache: 探测缓存
    :return: 成功补充信息的条目数
    """
    if not cache.available or not entries:
        return 0
    enriched = 0
    for entry, target in probe_targets(entries):
        info = cache.analyse_file(target)
        if not info:
            continue
        merged: List[str] = list(getattr(entry, "tech_texts", []) or [])
        for item in info.get("texts") or []:
            if item not in merged:
                merged.append(item)
        entry.tech_texts = merged
        enriched += 1
    return enriched
