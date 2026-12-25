"""
DVD 视频原盘（VIDEO_TS）解析：识别标题集、按分卷排序，并给出转封装用的分段。

很多老片的「原盘」其实是 DVD 视频镜像，而不是蓝光 BDMV。DVD 的正片被切成
若干个不超过 1GB 的 VOB 分卷（VTS_01_1.VOB、VTS_01_2.VOB …），必须按播放顺序
拼起来才是完整影片。

两个实测出来的坑：
1. 分卷的文件名顺序不一定是播放顺序：部分镜像的分卷时间戳是乱的
   （实测《夜半歌声》第 4 段首包 PTS 比第 2 段还小）。
2. 更糟的是分卷内的 PTS 会跳到几万秒以外（实测 96517 秒），直接 concat 会得到
   几十小时的假时长，且 ffmpeg 会因“无时间戳包”在 stream copy 下报错中断。

因此这里不信任时间戳：每段时长用「视频帧数 ÷ 帧率」计算，转封装时用 -t 精确截断
该段，再按顺序拼接，既避开坏的 PTS，也不会录进多余的空白。
"""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.sdk.logging import logger

# 视为 DVD 视频结构与正片分卷的标识
DVD_VIDEO_DIR = "VIDEO_TS"
# 正片分卷：VTS_01_1.VOB（第二个编号从 1 开始；_0 是菜单）
TITLE_VOB_PATTERN = re.compile(r"^vts_(\d{2})_([1-9]\d*)\.vob$", re.IGNORECASE)
# 小于该体积的 VOB 视为菜单或空文件
_MIN_TITLE_VOB_BYTES = 64 * 1024
# 默认帧率（探测失败时按 PAL 25fps 估算）
_DEFAULT_FPS = 25.0
# ffprobe 单次调用超时（秒）
_PROBE_TIMEOUT = 300


@dataclass
class DvdPart:
    """一个正片分卷（单个 VOB 文件）。"""

    path: Path
    # 视频帧数：用于计算真实时长，不依赖（可能损坏的）时间戳
    frames: int = 0
    # 帧率
    fps: float = _DEFAULT_FPS
    # 视频编码、分辨率
    video_codec: str = ""
    width: int = 0
    height: int = 0
    # 音轨与字幕说明
    audio_text: str = ""
    subtitle_count: int = 0
    # 文件体积
    size: int = 0

    @property
    def seconds(self) -> float:
        """
        返回该分卷的真实时长（秒）。

        :return: 秒数；无法统计时为 0
        """
        if self.frames <= 0 or self.fps <= 0:
            return 0.0
        return self.frames / self.fps


@dataclass
class DvdTitle:
    """一个 DVD 标题（同一标题集的全部分卷）。"""

    name: str
    # 标题集编号（VTS_01 → 1）
    vts: int
    parts: List[DvdPart] = field(default_factory=list)

    @property
    def seconds(self) -> float:
        """
        返回标题总时长（秒）。

        :return: 秒数
        """
        return sum(part.seconds for part in self.parts)

    @property
    def size(self) -> int:
        """
        返回标题总体积。

        :return: 字节数
        """
        return sum(part.size for part in self.parts)

    @property
    def part_count(self) -> int:
        """
        返回分卷数量。

        :return: 分卷数
        """
        return len(self.parts)

    @property
    def resolution(self) -> str:
        """
        返回分辨率说明。

        :return: 形如 720x576
        """
        part = self.parts[0] if self.parts else None
        if part and part.width and part.height:
            return f"{part.width}x{part.height}"
        return ""

    @property
    def audio_text(self) -> str:
        """
        返回音轨说明。

        :return: 首段音轨说明
        """
        return self.parts[0].audio_text if self.parts else ""

    @property
    def subtitle_count(self) -> int:
        """
        返回字幕轨道数量。

        DVD 的字幕轨可能只出现在部分分卷里（实测某片只有中间一段带 3 条字幕），
        因此取所有分卷的最大值，而不是只看首段。

        :return: 字幕轨数量
        """
        return max((part.subtitle_count for part in self.parts), default=0)

    @property
    def has_subtitles(self) -> bool:
        """
        判断标题内是否有任何分卷带字幕轨。

        :return: 有字幕时返回 True
        """
        return any(part.subtitle_count for part in self.parts)

    def duration_text(self) -> str:
        """
        返回易读时长。

        :return: 形如 1 小时 21 分
        """
        total = int(self.seconds)
        hours, rest = divmod(total, 3600)
        minutes = rest // 60
        if hours:
            return f"{hours} 小时 {minutes} 分"
        return f"{minutes} 分"


def is_dvd_video(root: Path) -> bool:
    """
    判断目录是否为 DVD 视频结构（含 VIDEO_TS 目录）。

    DVD 镜像常无 Rock Ridge/Joliet，挂载后目录名可能是小写。

    :param root: 目录（通常是镜像挂载点）
    :return: 是 DVD 视频结构时返回 True
    """
    try:
        for child in root.iterdir():
            if child.is_dir() and child.name.casefold() == DVD_VIDEO_DIR.casefold():
                return True
    except OSError:
        return False
    return False


def video_ts_dir(root: Path) -> Optional[Path]:
    """
    返回 DVD 结构中的 VIDEO_TS 目录。

    :param root: 目录
    :return: VIDEO_TS 目录；不存在时返回 None
    """
    try:
        for child in root.iterdir():
            if child.is_dir() and child.name.casefold() == DVD_VIDEO_DIR.casefold():
                return child
        if root.name.casefold() == DVD_VIDEO_DIR.casefold():
            return root
    except OSError:
        return None
    return None


def _ffprobe() -> str:
    """
    返回 ffprobe 可执行文件。

    :return: 命令名
    """
    import shutil

    return shutil.which("ffprobe") or "ffprobe"


def _probe_streams(path: Path) -> List[dict]:
    """
    读取视频文件的基础流信息。

    :param path: VOB 文件
    :return: 流信息列表
    """
    try:
        result = subprocess.run(
            [
                _ffprobe(), "-v", "error",
                "-show_entries", "stream=codec_type,codec_name,width,height,channels,r_frame_rate",
                "-of", "json", str(path),
            ],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError) as err:
        logger.debug(f"BDMV Remux：读取 DVD 流信息失败 {err}")
        return []
    if result.returncode != 0:
        return []
    import json

    try:
        return (json.loads(result.stdout or "{}") or {}).get("streams") or []
    except ValueError:
        return []


def _count_frames(path: Path) -> int:
    """
    统计视频帧数（按 pts_time 行计数，忽略 N/A 行）。

    这里刻意不使用 -count_frames：它需要完整解码，DVD 分卷体积大、耗时长；
    包计数同样精确（每个视频帧对应一个包），而且只需读索引。

    :param path: VOB 文件
    :return: 帧数；失败时返回 0
    """
    try:
        result = subprocess.run(
            [
                _ffprobe(), "-v", "error", "-select_streams", "v:0",
                "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path),
            ],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError) as err:
        logger.debug(f"BDMV Remux：统计 DVD 帧数失败 {err}")
        return 0
    if result.returncode != 0:
        return 0
    lines = [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]
    return sum(1 for line in lines if not line.startswith("N/A"))


def _parse_fps(text: str) -> float:
    """
    解析 ffprobe 的帧率文本（如 25/1、24000/1001）。

    :param text: 原始帧率
    :return: 帧率；无法解析时返回默认值
    """
    try:
        if "/" in text:
            numerator, denominator = text.split("/", 1)
            value = float(numerator) / float(denominator)
            return value if value > 0 else _DEFAULT_FPS
        value = float(text)
        return value if value > 0 else _DEFAULT_FPS
    except (AttributeError, ValueError, ZeroDivisionError):
        return _DEFAULT_FPS


def probe_part(path: Path) -> DvdPart:
    """
    探测一个正片分卷。

    :param path: VOB 文件
    :return: 分卷信息
    """
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    part = DvdPart(path=path, size=size)
    streams = _probe_streams(path)
    audio_texts: List[str] = []
    for stream in streams:
        kind = str(stream.get("codec_type") or "")
        if kind == "video":
            part.video_codec = str(stream.get("codec_name") or "")
            part.width = int(stream.get("width") or 0)
            part.height = int(stream.get("height") or 0)
            part.fps = _parse_fps(str(stream.get("r_frame_rate") or ""))
        elif kind == "audio":
            codec = str(stream.get("codec_name") or "").upper()
            channels = stream.get("channels")
            audio_texts.append(f"{codec} {channels}ch" if channels else codec)
        elif kind == "subtitle":
            part.subtitle_count += 1
    part.audio_text = " / ".join(audio_texts)
    part.frames = _count_frames(path)
    return part


def scan_titles(root: Path) -> List[DvdTitle]:
    """
    扫描 DVD 结构并列出所有标题（按标题集分组、组内按分卷号排序）。

    :param root: 镜像挂载点或 DVD 目录
    :return: 标题列表，按时长从长到短排序
    """
    folder = video_ts_dir(root)
    if folder is None:
        return []
    groups: dict = {}
    try:
        children = list(folder.iterdir())
    except OSError:
        return []
    for child in children:
        match = TITLE_VOB_PATTERN.match(child.name)
        if not match:
            continue
        try:
            if child.stat().st_size < _MIN_TITLE_VOB_BYTES:
                continue
        except OSError:
            continue
        vts = int(match.group(1))
        index = int(match.group(2))
        groups.setdefault(vts, {})[index] = child
    titles: List[DvdTitle] = []
    for vts in sorted(groups):
        parts = [probe_part(groups[vts][index]) for index in sorted(groups[vts])]
        parts = [part for part in parts if part.seconds > 0]
        if not parts:
            continue
        titles.append(DvdTitle(name=f"VTS_{vts:02d}", vts=vts, parts=parts))
    titles.sort(key=lambda item: item.seconds, reverse=True)
    return titles


def main_title(titles: List[DvdTitle]) -> Optional[DvdTitle]:
    """
    返回最长的一个标题（DVD 正片通常就是最长的标题集）。

    :param titles: 标题列表
    :return: 正片标题；为空时返回 None
    """
    return titles[0] if titles else None
