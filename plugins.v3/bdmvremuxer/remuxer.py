"""
ffmpeg 转封装（remux）：原盘 TS/M2TS 片段直接转为单个 MKV，不重新编码。

- 视频与音频流全部按原样复制，保证画质与音轨无损；
- 字幕按轨道类型分情况处理：文本字幕（PGS/VobSub 除外）复制，PGS 与 VobSub 转成
  MKV 可存的 sup 字幕并挂入字幕轨，其它无法转换的轨道跳过，避免转封装中断；
- 每条片段引用同名的外挂字幕（与原盘视频同名的 srt/ass/sup）时，自动附加到对应片段；
- 转封装先输出临时文件，成功后原子改名，失败时不会留下半成品。
"""

import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from app.sdk.logging import logger

from .playlist import RemuxSource, clip_seconds

# ffmpeg 进度输出行：time=01:02:03.45
_PROGRESS_PATTERN = re.compile(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)")
# 无法直接复制、需要转码为 MKV 字幕的编码
# 需要转码的字幕：仅 DVD 时代的图形字幕（MKV 不支持原生存放）
# 注意：hdmv_pgs_subtitle（蓝光 PGS）在 MKV 中原生支持，必须 stream copy，不能列入此处
# 无法直接封装进 MKV、需要转码的音轨（蓝光 LPCM 没有对应 codec tag）
_CONVERT_AUDIO_CODECS = {"pcm_bluray", "pcm_dvd"}
# 片头含无时间戳坏包时，重试跳过的秒数（实测 0.2 秒即可绕过，取 1 秒更稳妥）
_RETRY_SKIP_SECONDS = 1.0
# 片段数达到该值时先无损拼接再封装：几十个输入并行映射会让 ffmpeg 无法重建时间轴
_CONCAT_MIN_SOURCES = 4
# 判定“无时间戳导致封装失败”的特征文本
_BAD_TIMESTAMP_MARKS = (
    "unknown timestamp",
    "timestamps are unset",
    "error muxing a packet",
)
# 兜底判据：MKV 封装器以 -22(Invalid argument) 终止，且音频仅写入极少数据
_BAD_TIMESTAMP_CODES = ("error code: -22", "return code -22")
_CONVERT_SUBTITLE_CODECS = {
    "dvd_subtitle", "dvdsub", "xsub", "dvb_subtitle", "dvb_teletext",
}
# 外挂字幕后缀
SIDE_SUBTITLE_EXTENSIONS = (".srt", ".ass", ".ssa", ".sup", ".idx", ".sub", ".vtt")


class RemuxCanceled(Exception):
    """用户主动停止转封装。"""


class RemuxError(Exception):
    """转封装过程中的可预期错误。"""


def _looks_like_bad_timestamp(tail: str) -> bool:
    """
    判断 ffmpeg 失败输出是否属于“片头缺少时间戳”这一类。

    ffmpeg 的末尾输出只保留汇总行，因此除了特征文本，还按
    “MKV 封装器以 -22 Invalid argument 终止” 兜底匹配。

    :param tail: ffmpeg 输出的末尾片段
    :return: 命中特征时返回 True
    """
    text = (tail or "").lower()
    if any(mark in text for mark in _BAD_TIMESTAMP_MARKS):
        return True
    if any(code in text for code in _BAD_TIMESTAMP_CODES) and "invalid argument" in text:
        return True
    return False


def _float_text(value: float) -> str:
    """
    格式化秒数为 ffmpeg 可读的文本。

    :param value: 秒
    :return: 保留 3 位小数的文本
    """
    return f"{max(0.0, float(value)):.3f}"


def _track_metadata_args(tracks: Sequence[Dict[str, Any]]) -> List[str]:
    """
    根据流计划生成轨道元数据参数（语言、默认轨）。

    ffmpeg 封装 MKV 时不写轨道 language（全部变成 und），也不区分默认轨。
    这里把探测阶段从原盘读到的语言补回，并：
    - 音轨：第一条设为默认；
    - 字幕：第一条中文轨设为默认，没有中文时第一条为默认。

    :param tracks: 输出流计划；每项含 kind、out_index、info（含 language）
    :return: 追加到 ffmpeg 命令的参数
    """
    if not tracks:
        return []
    args: List[str] = []
    audio_tracks = [track for track in tracks if track.get("kind") == "audio"]
    subtitle_tracks = [track for track in tracks if track.get("kind") == "subtitle"]
    for index, track in enumerate(audio_tracks):
        language = _normalize_track_language(track.get("info"))
        if language:
            args += [f"-metadata:s:a:{index}", f"language={language}"]
        args += [f"-disposition:a:{index}", "default" if index == 0 else "0"]
    if subtitle_tracks:
        chosen = 0
        for index, track in enumerate(subtitle_tracks):
            if _normalize_track_language(track.get("info")) in {"chi", "zho", "cmn", "chs", "cht"}:
                chosen = index
                break
        for index, track in enumerate(subtitle_tracks):
            language = _normalize_track_language(track.get("info"))
            if language:
                args += [f"-metadata:s:s:{index}", f"language={language}"]
            # 默认轨同时置 default（默认选中），避免播放器自动选第一条字幕
            args += [f"-disposition:s:{index}", "default" if index == chosen else "0"]
    return args


def _normalize_track_language(info: Optional[Dict[str, Any]]) -> str:
    """
    取流信息里的语言代码，过滤 und 等无效值。

    :param info: 探测得到的流信息（含 language）
    :return: 语言代码；未知时返回空字符串
    """
    language = str((info or {}).get("language") or "").strip().lower()
    if language in {"", "und", "unknown"}:
        return ""
    return language


def build_command(
    ffmpeg: str,
    sources: Sequence[RemuxSource],
    target: Path,
    tracks: Optional[List[Dict[str, Any]]] = None,
    skip_head: float = 0.0,
    chapters: Optional[Path] = None,
) -> List[str]:
    """
    构造转封装命令。

    :param ffmpeg: ffmpeg 可执行文件
    :param sources: 片段列表（按播放顺序）
    :param target: 输出文件
    :param tracks: 由 probe 得到的输出流计划；为空时复制片段内全部流
    :param skip_head: 首个片段额外跳过开头的秒数，用于规避片头缺少时间戳的坏包
    :param chapters: 章节用的 ffmetadata 文件；给定时作为额外输入并映射其章节
    :return: 命令参数列表
    """
    args: List[str] = [ffmpeg, "-hide_banner", "-nostdin", "-y"]
    for index, source in enumerate(sources):
        start = source.start
        # 只有首个片段需要跳过坏包，后续片段保持原样
        if index == 0 and skip_head > 0:
            start = max(0.0, start) + skip_head
        if source.need_clip or (index == 0 and skip_head > 0):
            args += ["-ss", _float_text(start)]
        args += ["-i", str(source.path)]
        if source.need_clip and source.end > 0:
            args += ["-to", _float_text(source.end)]
    chapter_index = -1
    if chapters is not None:
        # 章节文件作为最后一个输入：-map_chapters 用它的输入序号
        chapter_index = len(sources)
        args += ["-i", str(chapters)]
    if chapters is None:
        # 不加 -map_metadata 时章节名会被整块清掉，因此有章节时不传这个参数
        args += ["-map_metadata", "-1"]
    args += ["-max_muxing_queue_size", "99999"]
    if tracks:
        # probe 的映射基于“第一个输入”（0:v:N / 0:a:N / 0:s:N）。多片段原盘的正片由
        # 片头片段 + 正文片段组成：同一路音轨/字幕分段存放在不同输入里，必须把同一类流的第 k 条
        # 依次映射到每个输入（0:a:0 1:a:0 ...），并从每个输入的 0 秒起完整拼接，否则后续片段会被丢弃。
        # 视频是整部一条流，只能取第一个带视频的输入一次——若逐个输入映射，会多出一条视频轨。
        per_kind: dict = {}
        for track in tracks:
            per_kind.setdefault(track.get("kind"), []).append(track)
        for kind, kind_tracks in per_kind.items():
            spec = "v" if kind == "video" else ("a" if kind == "audio" else "s")
            if kind == "video":
                for stream_index in range(len(kind_tracks)):
                    args += ["-map", f"{_video_input_index(sources)}:{spec}:{stream_index}?"]
                continue
            for stream_index in range(len(kind_tracks)):
                for input_index in range(len(sources)):
                    args += ["-map", f"{input_index}:{spec}:{stream_index}?"]
        convert_subtitles = any(
            track.get("kind") == "subtitle" and not track.get("copy", True) for track in tracks
        )
        convert_audio = any(
            track.get("kind") == "audio" and not track.get("copy", True) for track in tracks
        )
        args += ["-c", "copy"]
        # 蓝光 LPCM 无 MKV codec tag：转无损 FLAC，避免整部转封装失败
        if convert_audio:
            for track in tracks:
                if track.get("kind") != "audio" or track.get("copy", True):
                    continue
                args += [f"-c:a:{track['out_index']}", "flac"]
        if convert_subtitles:
            for track in tracks:
                if track.get("kind") != "subtitle" or track.get("copy", True):
                    continue
                args += [f"-c:s:{track['out_index']}", "dvdsub"]
        if not any(track.get("kind") == "subtitle" for track in tracks):
            args += ["-sn"]
        # 轨道元数据：ffmpeg 转封装默认不写 language，音频/字幕全部变成 und。
        # 这里按探测到的原盘语言补回，并给字幕/音轨设置默认轨：
        # 字幕默认选第一条中文轨，没有中文则选第一条；音轨默认第一条。
        args += _track_metadata_args(tracks)
    else:
        args += ["-map", "0:v?", "-map", "0:a?", "-map", "0:s?"]
        args += ["-c", "copy"]
        # 兜底：没有流计划时（探测失败）仍按第一条音频/字幕设为默认轨
        args += ["-disposition:a:0", "default", "-disposition:s:0", "default"]
    if chapter_index >= 0:
        args += ["-map_chapters", str(chapter_index)]
    args += ["-f", "matroska", str(target)]
    return [item for item in args if item]


def _needs_concat(sources: Sequence[RemuxSource]) -> bool:
    """
    判断是否需要先把片段无损拼接成一个中间文件。

    少量片段（典型的“片头 + 正文”两段）直接多输入封装即可；片段数较多时，
    几十个输入并行映射会让 ffmpeg 无法重建时间轴（实测 20 个片段只写出 7.8 分钟），
    此时改用 concat demuxer 先拼接。需要裁剪的片段不参与拼接，保持原有处理方式。

    :param sources: 片段列表
    :return: 需要拼接返回 True
    """
    if len(sources) < _CONCAT_MIN_SOURCES:
        return False
    return not any(source.need_clip for source in sources)


def _video_input_index(sources: Sequence[RemuxSource]) -> int:
    """
    返回应作为视频来源的输入序号。

    正片视频是整部一条流；分段播放列表里片头片段只是独立小片段，若逐个输入映射视频会产生
    多条视频轨。这里取第一个确实含有视频流的输入（无法探测时退回 0）。

    :param sources: 片段列表
    :return: 输入序号
    """
    for index, source in enumerate(sources):
        try:
            result = subprocess.run(
                [_ffprobe_binary_name(), "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=index", "-of", "csv=p=0", str(source.path)],
                capture_output=True, text=True, timeout=60, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return 0
        if (result.stdout or "").strip():
            return index
    return 0


def _ffprobe_binary_name() -> str:
    """
    返回 ffprobe 命令名（优先 PATH 中的 ffprobe）。

    :return: 命令名
    """
    import shutil

    return shutil.which("ffprobe") or "ffprobe"


def _is_progress_line(line: str) -> bool:
    """
    判断一行是否是 ffmpeg 的进度统计（frame=… size=… time=…）。

    :param line: 输出行
    :return: 进度行返回 True
    """
    text = line.strip()
    if not text:
        return True
    return text.startswith("frame=") or text.startswith("size=") or (
        "frame=" in text and "time=" in text and "bitrate=" in text
    )


def _parse_progress(line: str) -> Optional[float]:
    """
    从 ffmpeg 日志行中解析已处理秒数。

    :param line: 日志行
    :return: 秒数；无法解析时返回 None
    """
    match = _PROGRESS_PATTERN.search(line)
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


class Remuxer:
    """把原盘片段无损转封装为 MKV。"""

    def __init__(self, ffmpeg: str = "ffmpeg", timeout_seconds: int = 6 * 3600) -> None:
        """
        初始化转封装器。

        :param ffmpeg: ffmpeg 可执行文件
        :param timeout_seconds: 单部电影超时秒数
        """
        self._ffmpeg = ffmpeg or "ffmpeg"
        self._timeout = max(60, int(timeout_seconds))
        self._process: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        # 是否由用户主动终止，用于把结果判定为“手动停止”而非失败
        self._terminated = False

    def check_ffmpeg(self) -> Tuple[bool, str]:
        """
        校验 ffmpeg 可用性。

        :return: (是否可用, 版本或错误说明)
        """
        try:
            result = subprocess.run(
                [self._ffmpeg, "-hide_banner", "-version"],
                capture_output=True, text=True, timeout=30, check=False,
            )
        except (OSError, subprocess.SubprocessError) as err:
            return False, f"无法执行 {self._ffmpeg}：{err}"
        if result.returncode != 0:
            return False, (result.stderr or result.stdout or "").strip()[:200] or "ffmpeg 执行失败"
        first = (result.stdout or "").splitlines()[0].strip() if result.stdout else "ffmpeg"
        return True, first

    def terminate(self) -> None:
        """
        终止当前正在执行的转封装进程。
        """
        with self._lock:
            process = self._process
        self._terminated = True
        if process and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def remux(
        self,
        sources: Sequence[RemuxSource],
        target: Path,
        on_progress: Optional[Callable[[int, str], None]] = None,
        subtitle_track: int = 1,
        keep_disc_subtitles: bool = True,
        audio_tracks: Optional[List[int]] = None,
        subtitle_tracks: Optional[List[int]] = None,
        chapters: Optional[Path] = None,
    ) -> Path:
        """
        执行转封装。

        :param sources: 片段列表
        :param target: 目标 MKV
        :param on_progress: 进度回调（百分比, 阶段说明）
        :param subtitle_track: 保留第几条字幕轨；0 表示保留全部字幕轨（1 起）
        :param keep_disc_subtitles: 是否保留原盘内的 PGS 字幕轨
        :param audio_tracks: 保留第几条音轨（1 起）；None 表示全部
        :param subtitle_tracks: 保留第几条字幕（1 起，可多选）；None 表示按 subtitle_track 处理
        :param chapters: 章节 ffmetadata 文件（多盘合并时写入成片章节）；None 表示不写章节
        :return: 目标文件路径
        """
        if not sources:
            raise RemuxError("没有可转封装的片段")
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(f".{target.stem}.remuxing.mkv")
        if temp.exists():
            temp.unlink(missing_ok=True)

        # 片段较多时先无损拼接成一个中间文件：把几十个 m2ts 同时作为独立输入再交叉映射，
        # ffmpeg 无法重建时间轴（实测 20 个片段的播放列表只写出 7.8 分钟，time=N/A）。
        # 多盘合并（带章节）时即使只有 2~3 段也必须先拼接：多输入映射是并行叠放，不会串接时间轴。
        concat_temp: Optional[Path] = None
        if _needs_concat(sources) or (chapters is not None and len(sources) > 1):
            if on_progress:
                on_progress(2, f"拼接 {len(sources)} 个片段")
            concat_temp = target.with_name(f".{target.stem}.concat.mkv")
            sources = self.__concat_sources(
                sources, concat_temp, on_progress,
                subtitle_track=subtitle_track,
                keep_disc_subtitles=keep_disc_subtitles,
                audio_tracks=audio_tracks,
                subtitle_tracks=subtitle_tracks,
            )

        try:
            return self.__remux_sources(
                sources, target, temp, on_progress,
                subtitle_track, keep_disc_subtitles, audio_tracks, subtitle_tracks,
                chapters=chapters,
            )
        finally:
            # 拼接的中间文件体积很大（与原盘相当），无论成功、失败还是被停止都必须删除
            if concat_temp is not None:
                for leftover in (concat_temp, concat_temp.with_suffix(".txt")):
                    try:
                        leftover.unlink(missing_ok=True)
                    except OSError:
                        pass

    def __remux_sources(
        self,
        sources: Sequence[RemuxSource],
        target: Path,
        temp: Path,
        on_progress: Optional[Callable[[int, str], None]],
        subtitle_track: int,
        keep_disc_subtitles: bool,
        audio_tracks: Optional[List[int]],
        subtitle_tracks: Optional[List[int]],
        chapters: Optional[Path] = None,
    ) -> Path:
        """
        对（可能已拼接的）片段执行实际转封装。

        :param sources: 片段列表
        :param target: 目标 MKV
        :param temp: 临时输出文件
        :param on_progress: 进度回调
        :param subtitle_track: 保留第几条字幕轨
        :param keep_disc_subtitles: 是否保留原盘字幕
        :param audio_tracks: 保留第几条音轨
        :param subtitle_tracks: 保留第几条字幕
        :param chapters: 章节 ffmetadata 文件；None 表示不写章节
        :return: 目标文件路径
        """
        # 未裁剪的片段按片段真实时长计入，否则总时长为 0、进度会卡住
        total_seconds = sum(
            (source.end - source.start) if source.end > 0 else clip_seconds(source.path)
            for source in sources
        )
        # 流计划必须以“全部片段”为准：正片常由“片头片段 + 正文片段”组成，
        # 片头片段可能只有视频流，只看第一个片段会漏掉音轨与字幕
        tracks = self.probe_sources(
            [source.path for source in sources],
            subtitle_track,
            keep_disc_subtitles,
            audio_tracks=audio_tracks,
            subtitle_tracks=subtitle_tracks,
        )
        command = self.build(sources, temp, tracks, chapters=chapters)

        if on_progress:
            on_progress(5, "开始转封装")
        logger.info(f"BDMV Remux：ffmpeg {' '.join(command[1:6])} … 共 {len(sources)} 个片段")
        code, tail = self.__run(command, total_seconds, on_progress)
        if code != 0 and not self._terminated and _looks_like_bad_timestamp(tail):
            # 片头存在缺少时间戳的坏包时，MKV 封装器会直接拒绝写入。
            # 跳过开头少量内容重试一次，比整部失败更可取。
            logger.warning(
                f"BDMV Remux：{target.name} 片头含无时间戳数据包，跳过开头 {_RETRY_SKIP_SECONDS} 秒重试"
            )
            temp.unlink(missing_ok=True)
            retry = self.build(sources, temp, tracks, skip_head=_RETRY_SKIP_SECONDS, chapters=chapters)
            if on_progress:
                on_progress(5, "跳过片头坏包重试")
            logger.info(f"BDMV Remux：ffmpeg {' '.join(retry[1:6])} …（跳过片头重试）")
            code, tail = self.__run(retry, total_seconds, on_progress)
        if code != 0:
            temp.unlink(missing_ok=True)
            if self._terminated:
                raise RemuxCanceled("用户手动停止转封装")
            # ffmpeg 无法处理时间戳缺失的包（片头或中间都可能出现）。
            # mkvmerge 对该类源更宽容，可用时改用 mkvmerge 重新封装。
            # 退出码 255 且几乎无错误输出时，多为 ffmpeg 进程被信号终止（解码器崩溃）；
            # mkvmerge 不复用 ffmpeg 的解码器，遇到这种情况也改用 mkvmerge 重新封装。
            crashed = code in (255, 134, 139) and not any(
                "error" in line.lower() or "invalid" in line.lower() for line in tail
            )
            if _looks_like_bad_timestamp(tail) or crashed:
                if crashed and not _looks_like_bad_timestamp(tail):
                    logger.warning(
                        f"BDMV Remux：{target.name} ffmpeg 被异常终止（退出码 {code}），改用 mkvmerge 封装"
                    )
                ok, reason = self.__remux_with_mkvmerge(
                    sources, temp, subtitle_track, keep_disc_subtitles,
                    audio_tracks, subtitle_tracks, on_progress,
                )
                if ok and temp.is_file() and temp.stat().st_size > 0:
                    logger.info(f"BDMV Remux：{target.name} 已改用 mkvmerge 完成封装")
                    if on_progress:
                        on_progress(98, "写入目标文件")
                    os.replace(temp, target)
                    return target
                temp.unlink(missing_ok=True)
                logger.warning(f"BDMV Remux：{target.name} mkvmerge 回退未成功（{reason}）")
            raise RemuxError(f"ffmpeg 转封装失败（退出码 {code}）：{tail}")
        if not temp.is_file() or temp.stat().st_size <= 0:
            temp.unlink(missing_ok=True)
            raise RemuxError("ffmpeg 未生成有效输出文件")

        if on_progress:
            on_progress(98, "写入目标文件")
        os.replace(temp, target)
        return target

    def __concat_sources(
        self,
        sources: Sequence[RemuxSource],
        output: Path,
        on_progress: Optional[Callable[[int, str], None]] = None,
        subtitle_track: int = 1,
        keep_disc_subtitles: bool = True,
        audio_tracks: Optional[List[int]] = None,
        subtitle_tracks: Optional[List[int]] = None,
    ) -> List[RemuxSource]:
        """
        用 concat demuxer 把多个片段无损拼接成一个中间 MKV。

        m2ts 片段按播放顺序串接，时间轴由 demuxer 连续重建；只取第一组视频/音频/字幕，
        避免多角度结构把同一部片重复写入。拼接结果作为单片段继续走常规封装流程。

        :param sources: 片段列表（均无需裁剪）
        :param output: 中间文件路径
        :param on_progress: 进度回调
        :return: 只含该中间片段的片段列表
        """
        listing = output.with_suffix(".txt")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.unlink(missing_ok=True)
        lines = []
        for source in sources:
            # concat 清单使用单引号转义，避免路径中的特殊字符被解析
            path = str(source.path).replace("'", "'\\''")
            lines.append(f"file '{path}'")
        listing.write_text("\n".join(lines) + "\n", encoding="utf-8")

        total_seconds = sum(clip_seconds(source.path) for source in sources)
        tracks = self.probe_sources(
            [source.path for source in sources],
            subtitle_track,
            keep_disc_subtitles,
            audio_tracks=audio_tracks,
            subtitle_tracks=subtitle_tracks,
        )
        tracks = [track for track in (tracks or []) if track.get("kind") in ("video", "audio", "subtitle")]
        args: List[str] = [
            self._ffmpeg, "-hide_banner", "-nostdin", "-y",
            "-f", "concat", "-safe", "0", "-i", str(listing),
        ]
        for kind, spec in (("video", "v"), ("audio", "a"), ("subtitle", "s")):
            count = sum(1 for track in tracks if track.get("kind") == kind)
            for index in range(count):
                args += ["-map", f"0:{spec}:{index}?"]
        args += ["-c", "copy"]
        # 蓝光 LPCM（pcm_bluray）没有 MKV 可用的 wav codec tag，直接 copy 会写不了文件头；
        # 与主封装路径一致，把这类音轨转成无损 FLAC。字幕只能在输出阶段转，这里保持 copy。
        audio_index = 0
        for track in tracks:
            if track.get("kind") != "audio":
                continue
            if str(track.get("codec") or "") in _CONVERT_AUDIO_CODECS:
                args += [f"-c:a:{audio_index}", "flac"]
            audio_index += 1
        # 拼接的中间文件同样写入语言与默认轨：否则后续按中间文件封装时语言全丢成 und
        args += _track_metadata_args(tracks)
        args += ["-map_metadata", "-1", "-f", "matroska", str(output)]

        logger.info(
            f"BDMV Remux：{len(sources)} 个片段先无损拼接（{total_seconds / 60:.0f} 分钟）"
        )
        code, tail = self.__run(args, total_seconds, on_progress)
        if code != 0 or not output.is_file() or output.stat().st_size <= 0:
            output.unlink(missing_ok=True)
            if self._terminated:
                raise RemuxCanceled("用户手动停止拼接")
            raise RemuxError(f"片段拼接失败（退出码 {code}）：{tail}")
        return [RemuxSource(path=output)]

    def build(
        self,
        sources: Sequence[RemuxSource],
        target: Path,
        tracks: Optional[List[Dict[str, Any]]] = None,
        skip_head: float = 0.0,
        chapters: Optional[Path] = None,
    ) -> List[str]:
        """
        公开构造命令的入口，便于预检与诊断。

        :param sources: 片段列表
        :param target: 输出文件
        :param tracks: 输出流计划
        :param skip_head: 首个片段额外跳过开头的秒数
        :param chapters: 章节 ffmetadata 文件；None 表示不写章节
        :return: 命令参数
        """
        return build_command(self._ffmpeg, sources, target, tracks, skip_head, chapters)

    def __remux_with_mkvmerge(
        self,
        sources: Sequence[RemuxSource],
        target: Path,
        subtitle_track: int,
        keep_disc_subtitles: bool,
        audio_tracks: Optional[List[int]],
        subtitle_tracks: Optional[List[int]],
        on_progress: Optional[Callable[[int, str], None]],
    ) -> Tuple[bool, str]:
        """
        用 mkvmerge 重新封装（ffmpeg 因时间戳缺失失败时的回退路径）。

        mkvmerge 对缺失 PTS 的数据包更宽容，会自行重建时间戳。
        仅支持单片段源；多片段或 mkvmerge 不可用时返回失败。

        :param sources: 片段列表
        :param target: 目标 MKV（临时文件名）
        :param subtitle_track: 保留第几条字幕轨；0 表示全部
        :param keep_disc_subtitles: 是否保留原盘 PGS 字幕
        :param audio_tracks: 保留第几条音轨（1 起）；None 表示全部
        :param subtitle_tracks: 保留第几条字幕（1 起）；None 表示按 subtitle_track
        :param on_progress: 进度回调
        :return: (是否成功, 失败原因)
        """
        try:
            from .dolbyvision import MkvmergeRemuxer, mkvmerge_available
        except Exception as err:  # noqa: BLE001
            return False, f"加载 mkvmerge 模块失败：{err}"
        if not mkvmerge_available():
            return False, "mkvmerge 不可用"
        if len(sources) != 1:
            return False, "多片段源暂不支持 mkvmerge 回退"
        source = sources[0]
        if source.need_clip:
            return False, "需要裁剪的片段暂不支持 mkvmerge 回退"
        # 字幕策略：不保留字幕时关闭；指定了具体序号时按序号；否则全部保留
        if not keep_disc_subtitles:
            include_subtitles = False
            wanted_subtitles: Optional[List[int]] = None
        elif subtitle_tracks:
            include_subtitles = True
            wanted_subtitles = list(subtitle_tracks)
        elif subtitle_track > 0:
            include_subtitles = True
            wanted_subtitles = [subtitle_track]
        else:
            include_subtitles = True
            wanted_subtitles = None
        try:
            merger = MkvmergeRemuxer()
            ok, reason = merger.remux(
                sources=list(sources),
                target=target,
                audio_tracks=audio_tracks,
                subtitle_tracks=wanted_subtitles,
                include_subtitles=include_subtitles,
                progress_cb=(
                    (lambda percent: on_progress(max(5, min(97, int(percent))), "mkvmerge 封装"))
                    if on_progress else None
                ),
            )
            return ok, reason
        except Exception as err:  # noqa: BLE001
            return False, f"mkvmerge 封装异常：{err}"

    def inspect(self, sample: Path) -> List[Dict[str, Any]]:
        """
        探测片段内的全部流信息。

        :param sample: 首个片段（用于探测流结构）
        :return: 流信息列表（含语言、标题、声道），探测失败时返回空列表
        """
        try:
            # 只读流信息：不指定输出，ffmpeg 打印完输入信息后立即退出，避免整段解码超时
            result = subprocess.run(
                [self._ffmpeg, "-hide_banner", "-nostdin", "-i", str(sample)],
                capture_output=True, text=True, timeout=60, check=False,
            )
        except (OSError, subprocess.SubprocessError) as err:
            logger.warning(f"BDMV Remux：探测流信息失败 {err}")
            return []
        text = (result.stderr or "") + (result.stdout or "")
        return self.__parse_streams(text)

    def probe(
        self,
        sample: Path,
        subtitle_track: int,
        keep_disc_subtitles: bool,
        audio_tracks: Optional[List[int]] = None,
        subtitle_tracks: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        """
        探测片段内的流，生成输出流计划。

        :param sample: 首个片段（用于探测流结构）
        :param subtitle_track: 保留第几条字幕轨；0 表示全部
        :param keep_disc_subtitles: 是否保留原盘字幕
        :param audio_tracks: 保留第几条音轨；None 表示全部
        :return: 流计划列表，探测失败时返回空列表（由 ffmpeg 自动映射）
        """
        streams = self.inspect(sample)
        if not streams:
            return []
        keep_audio = None if audio_tracks is None else {int(item) for item in audio_tracks}
        plan: List[Dict[str, Any]] = []
        video_seen = 0
        audio_seen = 0
        subtitle_seen = 0
        out_audio = 0
        out_sub_index = 0
        for stream in streams:
            kind = stream["kind"]
            codec = stream["codec"]
            if kind == "video":
                plan.append({
                    "map": f"0:v:{video_seen}", "kind": "video", "copy": True,
                    "codec": codec, "out_index": video_seen, "info": stream,
                })
                video_seen += 1
            elif kind == "audio":
                audio_seen += 1
                if keep_audio is not None and audio_seen not in keep_audio:
                    continue
                need_convert = codec in _CONVERT_AUDIO_CODECS
                plan.append({
                    "map": f"0:a:{audio_seen - 1}", "kind": "audio", "copy": not need_convert,
                    "codec": codec, "out_index": out_audio, "info": stream,
                })
                out_audio += 1
            elif kind == "subtitle":
                subtitle_seen += 1
                if not keep_disc_subtitles:
                    continue
                # 指定了字幕列表时按列表保留；否则 subtitle_track=0 表示全部
                if subtitle_tracks is not None:
                    if subtitle_seen not in subtitle_tracks:
                        continue
                elif subtitle_track > 0 and subtitle_seen != subtitle_track:
                    continue
                convertible = codec not in _CONVERT_SUBTITLE_CODECS
                plan.append({
                    "map": f"0:s:{subtitle_seen - 1}", "kind": "subtitle", "copy": convertible,
                    "codec": codec, "out_index": out_sub_index, "text": convertible,
                    "info": stream,
                })
                out_sub_index += 1
        return plan

    def probe_sources(
        self,
        samples: Sequence[Path],
        subtitle_track: int,
        keep_disc_subtitles: bool,
        audio_tracks: Optional[List[int]] = None,
        subtitle_tracks: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        """
        按播放列表全部片段生成输出流计划。

        正片常由“片头片段 + 正文片段”组成，片头片段可能只有视频流。这里逐个片段探测，
        按同类流的序号取并集（每个输入的第 k 条同类流对应输出第 k 条），避免只看第一个
        片段时把音轨与字幕整体漏掉。

        :param samples: 播放列表内的片段（按播放顺序）
        :param subtitle_track: 保留第几条字幕轨；0 表示全部
        :param keep_disc_subtitles: 是否保留原盘字幕
        :param audio_tracks: 保留第几条音轨；None 表示全部
        :param subtitle_tracks: 保留第几条字幕（可多选）；None 表示按 subtitle_track
        :return: 流计划列表
        """
        primary = self.probe(
            samples[0], subtitle_track, keep_disc_subtitles,
            audio_tracks=audio_tracks, subtitle_tracks=subtitle_tracks,
        )
        if not primary or len(samples) <= 1:
            return primary
        counts = {kind: sum(1 for track in primary if track.get("kind") == kind)
                  for kind in ("video", "audio", "subtitle")}
        extra = {"video": [], "audio": [], "subtitle": []}
        for sample in samples[1:]:
            streams = self.inspect(sample)
            if not streams:
                continue
            for kind in ("video", "audio", "subtitle"):
                same = [stream for stream in streams if stream["kind"] == kind]
                while len(extra[kind]) < len(same):
                    extra[kind].append(dict(same[len(extra[kind])]))
            if all(len(extra[kind]) >= counts[kind] for kind in counts):
                break
        # 只有首个片段缺某类流时才追加；输出序号延续主片段计数
        plan = list(primary)
        for kind in ("audio", "subtitle"):
            while counts[kind] < len(extra[kind]):
                stream = extra[kind][counts[kind]]
                # 复用主片段的筛选规则：音轨序号、字幕策略
                index = counts[kind] + 1
                if kind == "audio":
                    if audio_tracks is not None and index not in {int(i) for i in audio_tracks}:
                        counts[kind] += 1
                        continue
                    codec = stream.get("codec")
                    plan.append({
                        "map": f"0:a:{counts[kind]}", "kind": "audio",
                        "copy": codec not in _CONVERT_AUDIO_CODECS, "codec": codec,
                        "out_index": sum(1 for t in plan if t.get("kind") == "audio"),
                        "info": stream,
                    })
                else:
                    if not keep_disc_subtitles:
                        counts[kind] = len(extra[kind])
                        continue
                    if subtitle_tracks is not None:
                        if index not in subtitle_tracks:
                            counts[kind] += 1
                            continue
                    elif subtitle_track > 0 and index != subtitle_track:
                        counts[kind] += 1
                        continue
                    codec = stream.get("codec")
                    convertible = codec not in _CONVERT_SUBTITLE_CODECS
                    plan.append({
                        "map": f"0:s:{counts[kind]}", "kind": "subtitle",
                        "copy": convertible, "codec": codec,
                        "out_index": sum(1 for t in plan if t.get("kind") == "subtitle"),
                        "text": convertible, "info": stream,
                    })
                counts[kind] += 1
        return plan

    def preview(
        self,
        sample: Path,
        subtitle_track: int,
        keep_disc_subtitles: bool,
        audio_tracks: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        """
        生成供页面展示的音轨与字幕清单。

        :param sample: 首个片段
        :param subtitle_track: 保留第几条字幕轨；0 表示全部
        :param keep_disc_subtitles: 是否保留原盘字幕
        :param audio_tracks: 保留第几条音轨；None 表示全部
        :return: {audio: [...], subtitle: [...], video: [...]}
        """
        streams = self.inspect(sample)
        keep_audio = None if audio_tracks is None else {int(item) for item in audio_tracks}
        result: Dict[str, List[Dict[str, Any]]] = {"video": [], "audio": [], "subtitle": []}
        counters = {"video": 0, "audio": 0, "subtitle": 0}
        for stream in streams:
            kind = stream["kind"]
            if kind not in counters:
                continue
            counters[kind] += 1
            index = counters[kind]
            keep = True
            if kind == "audio" and keep_audio is not None:
                keep = index in keep_audio
            if kind == "subtitle":
                keep = bool(keep_disc_subtitles) and (subtitle_track == 0 or index == subtitle_track)
            result[kind].append({
                "index": index,
                "codec": stream["codec"],
                "language": stream.get("language") or "",
                "title": stream.get("title") or "",
                "channels": stream.get("channels") or "",
                "keep": keep,
            })
        return result

    @staticmethod
    def __parse_streams(text: str) -> List[Dict[str, Any]]:
        """
        从 ffmpeg 日志中解析流列表。

        :param text: ffmpeg 输出
        :return: 含 kind/codec/language/title/channels 的流信息列表
        """
        streams: List[Dict[str, Any]] = []
        # 逐行解析流列表：只在遇到 Output 段时结束，忽略 "Stream #0:0 -> #0:0" 映射行。
        pattern = re.compile(r"^\s*Stream #0:(\d+)([^:]*): (\w+): ([A-Za-z0-9_\-]+)(.*)$")
        output_started = False
        for line in (text or "").splitlines():
            if "Output #0" in line:
                output_started = True
            if output_started:
                continue
            match = pattern.match(line)
            if not match:
                continue
            kind = match.group(3).lower()
            codec = match.group(4).lower()
            if kind in {"attachment", "data"}:
                continue
            head = match.group(2) or ""
            tail = match.group(5) or ""
            # 语言标签位于流编号后的括号内，形如 "(eng)" 或 "([0x1011])(eng)"
            language_match = re.search(r"\(([a-zA-Z]{2,3})\)", head)
            title_match = re.search(r"title\s*:\s*([^,\n]+)", tail)
            # 声道形如 "5.1(side)"、"stereo"、"mono"、"7.1"
            channels = ""
            channel_match = re.search(
                r"\b(mono|stereo|(?:[1-9])\.[0-9])\b(?:\s*\([^)]*\))?", tail, re.IGNORECASE
            )
            if channel_match:
                channels = channel_match.group(1).lower()
            streams.append({
                "kind": kind,
                "codec": codec,
                "language": (language_match.group(1).lower() if language_match else ""),
                "title": (title_match.group(1).strip() if title_match else ""),
                "channels": channels,
            })
        return streams

    def __run(
        self,
        command: List[str],
        total_seconds: float,
        on_progress: Optional[Callable[[int, str], None]],
    ) -> Tuple[int, str]:
        """
        执行 ffmpeg 并跟踪进度。

        :param command: 命令参数
        :param total_seconds: 预计总时长（秒）
        :param on_progress: 进度回调
        :return: (退出码, 尾部日志)
        """
        tail: List[str] = []
        # 失败时最有价值的是错误行，而不是最后几行进度统计；
        # 单独记录非进度行，避免被 frame=/size= 之类的进度信息挤出窗口。
        errors: List[str] = []
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="ignore",
                bufsize=1,
            )
        except OSError as err:
            raise RemuxError(f"启动 ffmpeg 失败：{err}") from err
        with self._lock:
            self._process = process
        assert process.stderr is not None
        try:
            for line in process.stderr:
                line = line.rstrip()
                if not line:
                    continue
                tail.append(line)
                if len(tail) > 40:
                    tail.pop(0)
                if not _is_progress_line(line):
                    errors.append(line)
                    if len(errors) > 20:
                        errors.pop(0)
                seconds = _parse_progress(line)
                if seconds is None or not on_progress:
                    continue
                if total_seconds > 0:
                    percent = 5 + int(min(1.0, seconds / total_seconds) * 90)
                else:
                    percent = min(95, 5 + len(tail))
                on_progress(percent, "正在转封装")
            code = process.wait(timeout=self._timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            raise RemuxError(f"转封装超时（超过 {self._timeout} 秒）")
        finally:
            with self._lock:
                self._process = None
        # 优先给出真正的错误行，其次才是进度尾部
        picked = errors[-5:] if errors else tail[-5:]
        return code, " | ".join(picked)[:500]


def ensure_ffmpeg(ffmpeg: str) -> str:
    """
    校验 ffmpeg 可执行文件路径，返回可执行文件。

    :param ffmpeg: 配置的 ffmpeg 路径
    :return: 可执行文件路径
    :raises RemuxError: 找不到 ffmpeg
    """
    candidate = ffmpeg or "ffmpeg"
    resolved = shutil.which(candidate)
    if resolved:
        return resolved
    path = Path(candidate)
    if path.is_file():
        return str(path)
    raise RemuxError(f"未找到 ffmpeg：{candidate}")


def side_subtitles(clip: Path) -> List[Path]:
    """
    返回与原盘片段同名或其所在电影目录下的外挂字幕。

    :param clip: m2ts 片段
    :return: 字幕文件列表
    """
    result: List[Path] = []
    for folder in (clip.parent, clip.parent.parent, clip.parent.parent.parent):
        if not folder.is_dir():
            continue
        try:
            children = sorted(folder.iterdir())
        except OSError:
            continue
        for child in children:
            if child.is_file() and child.suffix.casefold() in SIDE_SUBTITLE_EXTENSIONS:
                result.append(child)
    return result


def probe_json(ffprobe: str, path: Path) -> Optional[Dict[str, Any]]:
    """
    读取媒体文件的 ffprobe 信息。

    :param ffprobe: ffprobe 可执行文件
    :param path: 媒体文件
    :return: JSON 字典；失败时返回 None
    """
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=120, check=False,
        )
        if result.returncode != 0:
            return None
        return json.loads(result.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
