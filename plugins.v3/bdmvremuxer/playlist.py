"""
mpls 解析：得到正片播放列表与需要裁剪的片段区间。

实测布局（多张真实原盘一致）：
  [0]  "MPLS"
  [8]  PlayListStartAddress u32 → PlayList 段起点 S（部分原盘该值偏大 2~8 字节，需按结构校正）
  [S+0]  PlayList 段长度 u32（72 等）
  [S+4]  播放项数量 u32（1、2 等，整体大端 u32）
  [S+6]  第一个 PlayItem 的保留字节，其后的长度字段在 +4、片段名在 +10
  PlayItem：保留 u32（+0）| 长度 u32（+4）| 标志 u16（+8）| 片段名 5 字节（+10）|
            "M2TS" 4 字节（+14）| 标志 u16（+18）| STC id u32（+20）|
            in_time u32（+26）| out_time u32（+30）
  步进 = 10 + 长度 + 2；in/out 单位为 45kHz

in_time / out_time 使用 45kHz 时间基；片段名对应 STREAM 下的 <片段名>.m2ts。
头部不含可靠主时长，正片判定以“解析出的片段总时长”为准。
"""

import json
import re
import struct
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# mpls 播放列表不超过 1MB，超出视为异常文件
_MPLS_MAX_SIZE = 1024 * 1024
# 单条播放列表最多解析的 PlayItem 数
_MAX_PLAYITEMS = 1024
# 播放时长的合理上限（12 小时）
_MAX_DURATION_SECONDS = 12 * 60 * 60
# 蓝光的 45kHz 时间基
_TIME_BASE = 45000
# 低于该时长不算正片
_MIN_FEATURE_SECONDS = 60
# 参与正片评选的候选，片长不得低于最长者的该比例（排除预告片、花絮、菜单）
_FEATURE_LENGTH_RATIO = 0.85
# 首帧平均饱和度低于该值视为分镜脚本版（絵コンテ）的黑白线稿
_STORYBOARD_SATURATION = 0.25
# 回退挑片段时的最小体积（1GB），用于排除菜单与短片
_MIN_STREAM_BYTES = 1024 * 1024 * 1024
# BD 视频码率上限（bps），用于按体积估算片段时长
_MAX_VIDEO_BITRATE = 40_000_000
# 候选播放列表：5 位数字 mpls 与 movie.mpls
MPLS_NAME_PATTERN = re.compile(r"^(\d{5}\.mpls|movie\.mpls)$", re.IGNORECASE)
# PlayItem 内字段相对播放项起点的偏移（多张真实原盘交叉验证）
_CLIP_NAME_OFFSET = 4
_IN_TIME_OFFSET = 21
_OUT_TIME_OFFSET = 25
# 单个 PlayItem 的最小字节数
_MIN_ITEM_LENGTH = 29
# 相邻 PlayItem 之间的填充字节上限（实测 2 字节）
_ITEM_GAP = 2
# 头部 PlayListStartAddress 记录值与真实起点的最大偏差搜索范围
_START_SEARCH_RANGE = 16
# in_time / out_time 的合法上限（45kHz 下约 12 小时）
_MAX_STC_VALUE = _MAX_DURATION_SECONDS * _TIME_BASE


@dataclass(frozen=True)
class RemuxSource:
    """一个待转封装的片段。"""

    path: Path
    # 片段在播放列表中的起点（秒）；0 表示不裁剪
    start: float = 0.0
    # 片段在播放列表中的终点（秒）；0 表示到片段结尾
    end: float = 0.0

    @property
    def need_clip(self) -> bool:
        """
        返回是否需要裁剪。

        :return: in/out 时间非零时返回 True
        """
        return self.start > 0.0 or self.end > 0.0


@dataclass
class PlaylistInfo:
    """播放列表解析结果。"""

    # 播放列表文件
    path: Path
    # 按播放顺序排列的片段
    sources: List[RemuxSource] = field(default_factory=list)
    # 播放时长（秒）
    duration: float = 0.0
    # 章节标记（PlayListMark）数量
    mark_count: int = 0
    # 按真实片段时长回填的片长（秒）；0 表示未回填
    probed_duration: float = 0.0
    # 首个片段的流明细：[{kind, codec, channels, language}]；用于挑正片时评估完整度
    streams: List[Dict[str, Any]] = field(default_factory=list)
    # 解析失败原因
    error: str = ""

    @property
    def audio_count(self) -> int:
        """音轨数量。"""
        return sum(1 for item in self.streams if item.get("kind") == "audio")

    @property
    def subtitle_count(self) -> int:
        """字幕数量。"""
        return sum(1 for item in self.streams if item.get("kind") == "subtitle")

    @property
    def max_audio_channels(self) -> int:
        """音轨中最大的声道数；读不到时按 2 计。"""
        values = [int(item.get("channels") or 0) for item in self.streams if item.get("kind") == "audio"]
        return max(values) if values else 2

    @property
    def source_bytes(self) -> int:
        """
        播放列表引用的素材总体积。

        同时长的两条播放列表里，正片素材体积通常是低码率附属版本的数倍
        （实测《虞美人盛开的山坡》正片 30.95GB、附属版本仅 4.50GB），
        因此这是区分两者的关键信号。
        """
        total = 0
        for source in self.sources:
            try:
                total += source.path.stat().st_size
            except OSError:
                continue
        return total

    @property
    def feature_duration(self) -> float:
        """
        返回用于“挑正片”和展示的片长。

        优先使用真实片段时长回填值，缺省时退回解析/识别得到的时长。

        :return: 秒数
        """
        return self.probed_duration or self.duration


def _read_u32(data: bytes, offset: int) -> int:
    """
    读取大端 u32。

    :param data: 字节数据
    :param offset: 偏移
    :return: 整数值
    """
    return struct.unpack(">I", data[offset:offset + 4])[0]


def _read_u16(data: bytes, offset: int) -> int:
    """
    读取大端 u16。

    :param data: 字节数据
    :param offset: 偏移
    :return: 整数值
    """
    return struct.unpack(">H", data[offset:offset + 2])[0]


def clip_seconds(path: Optional[Path]) -> float:
    """
    读取 m2ts 片段的真实时长；无法用 ffprobe 读取时按体积估算。

    :param path: m2ts 片段
    :return: 秒数，无法读取时返回 0
    """
    if not path:
        return 0.0
    duration = _probe_duration(path)
    if duration > 0:
        return duration
    try:
        size = path.stat().st_size
    except OSError:
        return 0.0
    if size <= 0:
        return 0.0
    return size * 8 / _MAX_VIDEO_BITRATE


# 片段时长缓存：键 = 路径字符串，值 = (mtime, size, 时长秒)。
# 一个多片段的原盘（实测《地球特派员》289 个 mpls / 55 段正片）里，
# 同一批 m2ts 会被几十条播放列表反复引用，逐条重跑 ffprobe 会让预览超时。
_PROBE_DURATION_CACHE: Dict[str, Tuple[float, int, float]] = {}


def _probe_duration(path: Path) -> float:
    """
    用 ffprobe 读取片段时长（同文件只探测一次，结果按 mtime+size 校验失效）。

    :param path: 片段路径
    :return: 秒数；失败返回 0
    """
    try:
        st = path.stat()
        cache_key = str(path)
        cached = _PROBE_DURATION_CACHE.get(cache_key)
        if cached and cached[0] == st.st_mtime and cached[1] == st.st_size:
            return cached[2]
    except OSError:
        cache_key = None
    try:
        result = subprocess.run(
            [_ffprobe_binary(), "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=60, check=False,
        )
        if result.returncode != 0:
            return 0.0
        value = float((result.stdout or "").strip() or 0)
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0
    if cache_key is not None:
        _PROBE_DURATION_CACHE[cache_key] = (st.st_mtime, st.st_size, value)
    return value


def _ffprobe_binary() -> str:
    """
    推断 ffprobe 可执行文件。

    :return: ffprobe 命令名
    """
    import shutil

    found = shutil.which("ffprobe")
    return found or "ffprobe"


def _valid_clip_name(raw: bytes) -> Optional[str]:
    """
    校验并返回 5 字节片段名。

    :param raw: 候选字节
    :return: 合法片段名；不合法时返回 None
    """
    if len(raw) != 5:
        return None
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        return None
    if not text.isdigit():
        return None
    return text


def _stream_clip(stream_dir: Path, clip_name: str) -> Optional[Path]:
    """
    返回 STREAM 目录中的片段文件。

    镜像缺少 Rock Ridge/Joliet 扩展时，挂载后文件名的大小写可能与 mpls 记录不一致，
    因此精确名不存在时再按后缀忽略大小写匹配一次。

    :param stream_dir: STREAM 目录
    :param clip_name: 5 位片段名（不含后缀）
    :return: 片段路径；不存在时返回 None
    """
    exact = stream_dir / f"{clip_name}.m2ts"
    try:
        if exact.is_file():
            return exact
    except OSError:
        pass
    try:
        for candidate in stream_dir.glob(f"{clip_name}.*"):
            if candidate.is_file() and candidate.suffix.casefold() == ".m2ts":
                return candidate
        lowered = clip_name.casefold()
        for candidate in stream_dir.iterdir():
            if candidate.is_file() and candidate.stem.casefold() == lowered \
                    and candidate.suffix.casefold() == ".m2ts":
                return candidate
    except OSError:
        return None
    return None


def _find_playitems(data: bytes, play_start: int) -> List[Tuple[str, int]]:
    """
    从 PlayList 段起点开始，按 PlayItem 结构逐项走完整个播放列表。

    原盘的段首字节并不统一（不同压制在“段长/项数/保留字节”的排列上存在差异），
    按固定偏移读“项数”会把长播放列表截断成第一项。这里不再依赖项数字段，而是从段首
    容差范围内找到第一个 "M2TS" 标记，按“片段名 + M2TS + 标志 + STC + in/out + 选项块”
    的固定结构连续走项：每项用片段名 / "M2TS" / 时间码合法性校验，任何一步对不上即认为
    播放列表结束（或结构损坏）。

    :param data: mpls 数据
    :param play_start: PlayList 段起点（头部记录值）
    :return: [(5 位片段名, 项起点)] 列表；找不到结构时返回空列表
    """
    items: List[Tuple[str, int]] = []
    item_start = -1
    for shift in range(0, _START_SEARCH_RANGE):
        for candidate in (play_start + shift, play_start - shift):
            if candidate < 0x14 or candidate >= len(data) - _MIN_ITEM_LENGTH:
                continue
            if _valid_clip_name(data[candidate:candidate + 5]) \
                    and data[candidate + 5:candidate + 9] == b"M2TS":
                item_start = candidate
                break
        if item_start > 0:
            break
    while 0 <= item_start < len(data) - _MIN_ITEM_LENGTH:
        clip_name = _valid_clip_name(data[item_start:item_start + 5])
        if clip_name is None or data[item_start + 5:item_start + 9] != b"M2TS":
            break
        item_length = _read_u32(data, item_start - 4)
        if item_length < _MIN_ITEM_LENGTH or item_start + item_length > len(data):
            break
        in_time = _read_u32(data, item_start + _IN_TIME_OFFSET)
        out_time = _read_u32(data, item_start + _OUT_TIME_OFFSET)
        # 蓝光时间基 45kHz 下 12 小时约 19.4 亿，越界即视为结构错误
        if in_time > _MAX_STC_VALUE or out_time > _MAX_STC_VALUE:
            break
        items.append((clip_name, item_start))
        nxt = _find_item_start(data, item_start + item_length)
        item_start = nxt if nxt is not None else -1
    return items


def _find_item_start(data: bytes, from_offset: int) -> Optional[int]:
    """
    从播放项结束位置向后找下一项的起点（5 位片段名 + "M2TS"）。

    选项块长度随音轨/字幕配置变化，不能用固定步进，这里只容忍少量填充字节。

    :param data: mpls 数据
    :param from_offset: 上一项结束位置
    :return: 下一项起点；找不到返回 None
    """
    for offset in range(max(from_offset - _ITEM_GAP, 0), min(from_offset + _ITEM_GAP + 1, len(data))):
        if _valid_clip_name(data[offset:offset + 5]) and data[offset + 5:offset + 9] == b"M2TS":
            return offset
    return None
def parse_playlist(path: Path, stream_dir: Path) -> PlaylistInfo:
    """
    解析单个 mpls 播放列表。

    :param path: mpls 路径
    :param stream_dir: STREAM 目录，用于校验片段并估算时长
    :return: 解析结果
    """
    info = PlaylistInfo(path=path)
    try:
        size = path.stat().st_size
    except OSError as err:
        info.error = f"读取失败：{err}"
        return info
    if size <= 0 or size > _MPLS_MAX_SIZE:
        info.error = f"文件大小异常：{size}"
        return info
    try:
        data = path.read_bytes()
    except OSError as err:
        info.error = f"读取失败：{err}"
        return info
    if data[0:4] != b"MPLS":
        info.error = "不是有效的 mpls 播放列表"
        return info

    try:
        play_start = _read_u32(data, 8)
        if play_start is None or play_start <= 0 or play_start + 10 > len(data):
            info.error = "PlayList 地址越界"
            return info
        items = _find_playitems(data, play_start)
        if len(items) > _MAX_PLAYITEMS:
            items = items[:_MAX_PLAYITEMS]
        if not items:
            info.error = "播放列表不含播放项"
            return info
        total = 0.0
        for clip_name, cursor in items:
            clip_path = _stream_clip(stream_dir, clip_name)
            if clip_path is None:
                info.error = f"片段 {clip_name}.m2ts 不存在"
                continue
            in_time = _read_u32(data, cursor + _IN_TIME_OFFSET)
            out_time = _read_u32(data, cursor + _OUT_TIME_OFFSET)
            clip_length = clip_seconds(clip_path)
            start = in_time / _TIME_BASE
            end = out_time / _TIME_BASE
            # 只有区间落在片段内才裁剪；否则整段复制，避免误裁正片
            if end > start and end <= clip_length * 1.05:
                pass
            else:
                start, end = 0.0, 0.0
            source = RemuxSource(path=clip_path, start=start, end=end)
            # 同一片段连续重复出现时（多角度/重复条目）只保留一次，避免 MKV 里出现重复正片
            if info.sources and info.sources[-1] == source:
                continue
            info.sources.append(source)
            total += (end - start) if end > 0 else clip_length
        if not info.sources:
            info.error = info.error or "未解析到播放片段"
            return info
        info.duration = min(total, _MAX_DURATION_SECONDS)
        info.mark_count = parse_mark_count(data, play_start)
    except (struct.error, IndexError, ValueError) as err:
        info.error = f"解析失败：{err}"
        info.sources = []
        info.duration = 0.0
    return info


def identify_playlist(path: Path) -> Optional[PlaylistInfo]:
    """
    用 mkvmerge 识别播放列表，返回真实时长与片段清单。

    自制/叠加压制的原盘里，头部 PlayList 段起始地址常常与实际结构错位，
    内置字节解析可能只读到第一项（实测尼克松 1995 因此只封装出 91 秒）。
    mkvmerge 是封装阶段的同一执行器，识别结果与最终成品一致，
    因此选主播放列表时优先采用它。

    :param path: mpls 路径
    :return: 播放列表信息；识别失败或未安装 mkvmerge 时返回 None
    """
    binary, env = _mkvmerge_runner()
    if not binary:
        return None
    try:
        result = subprocess.run(
            [binary, "-J", str(path)],
            capture_output=True, text=True, timeout=180, check=False, env=env,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout or "{}")
    except ValueError:
        return None
    container = payload.get("container") or {}
    props = container.get("properties") or {}
    # mkvmerge 版本差异：播放列表标记可能落在 container 或 container.properties 层，
    # 这里两处都认，避免把真正的正片播放列表误判为“不可用”
    if not (container.get("playlist") or props.get("playlist")):
        return None
    duration_ns = props.get("playlist_duration") or 0
    files = props.get("playlist_file") or []
    sources: List[RemuxSource] = []
    seen = set()
    for text in files:
        clip = Path(text)
        if str(clip) in seen:
            continue
        seen.add(str(clip))
        sources.append(RemuxSource(path=clip))
    if not sources:
        return None
    # 播放列表里常带一段独立的小“片头”片段（例如 11 秒的厂标），真正正片是含音轨的那一段。
    # 多个输入同时映射视频会让 ffmpeg 卡死（实测只写入十几秒），因此只取主片段封装。
    primary = _primary_sources(sources)
    if primary:
        sources = primary
    info = PlaylistInfo(
        path=path,
        sources=sources,
        duration=min(duration_ns / 1_000_000_000, _MAX_DURATION_SECONDS) if duration_ns > 0 else 0.0,
    )
    # mkvmerge 的 playlist_duration 在部分原盘上明显偏短 / 偏长（实测 00005.mpls 报 240 分钟、
    # 正片实际 145 分钟），选出主播放列表后须用真实片段时长回填，避免选错与时长失真
    info.probed_duration = measure_duration(sources)
    chapters = payload.get("chapters") or []
    if chapters and isinstance(chapters[0], dict):
        info.mark_count = int(chapters[0].get("num_entries") or 0)
    return info


def _primary_sources(sources: List[RemuxSource]) -> List[RemuxSource]:
    """
    从播放列表片段中挑出真正包含正片的片段。

    这类播放列表的长片段是正片本体，其余片段是几秒到十几秒的厂标/片头（可能带音轨，也可能只有视频）。
    多输入同时映射视频会让 ffmpeg 卡死（实测只写入十几秒），因此只保留明显最长、且占绝对多数的片段。
    所有片段时长接近时（真正的分段正片）保持原样，交给多输入拼接。

    :param sources: 播放列表片段
    :return: 主片段列表；无法判断时返回空列表（调用方保留全部片段）
    """
    if len(sources) <= 1:
        return []
    lengths = [clip_seconds(source.path) for source in sources]
    if not any(length > 0 for length in lengths):
        return []
    longest = max(lengths)
    total = sum(length for length in lengths if length > 0)
    # 最长片段需占一半以上，且其余片段都很短，才认定它是正片本体
    if longest <= 0 or total <= 0 or longest / total < 0.5:
        return []
    if any(0.5 * longest <= length < longest for length in lengths):
        return []  # 存在长度相近的另一段：属于真正的分段正片
    keeper = sources[lengths.index(longest)]
    return [keeper]


def _has_audio(path: Path) -> bool:
    """
    判断片段是否含音轨。

    :param path: m2ts 片段
    :return: 含音轨返回 True
    """
    try:
        result = subprocess.run(
            [_ffprobe_binary(), "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=120, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return bool((result.stdout or "").strip())


def measure_duration(sources: List[RemuxSource]) -> float:
    """
    按片段真实时长汇总播放列表时长。

    :param sources: 播放列表片段
    :return: 秒数；全部片段都读不到时长时返回 0
    """
    total = 0.0
    measured = False
    for source in sources:
        length = clip_seconds(source.path)
        if length <= 0:
            continue
        measured = True
        if source.end > source.start > 0:
            total += source.end - source.start
        else:
            total += length
    if not measured:
        return 0.0
    return min(total, _MAX_DURATION_SECONDS)


def _mkvmerge_runner() -> Tuple[Optional[str], Optional[Dict[str, str]]]:
    """
    返回插件配置的 mkvmerge 可执行文件及其运行环境。

    mkvmerge 依赖随包分发的动态库，直接执行会因找不到 so 而失败，
    必须带上 dolbyvision 模块构造的 LD_LIBRARY_PATH；同时遵循插件的 MKVToolNix 开关。

    :return: (可执行文件路径, 运行环境)；不可用时返回 (None, None)
    """
    try:
        from .dolbyvision import _env_with_libs, mkvmerge_path

        path = mkvmerge_path()
        if not path:
            return None, None
        return path, _env_with_libs()
    except Exception:  # noqa: BLE001 - 识别不可用时退回内置字节解析
        return None, None


def source_fingerprint(sources: List[RemuxSource]) -> str:
    """
    生成片段内容指纹，用于判断两条播放列表是否指向同一段视频。

    :param sources: 片段列表
    :return: 形如 "00080.m2ts@0-0" 的指纹
    """
    parts = []
    for source in sources:
        parts.append(f"{source.path.name}@{source.start:.0f}-{source.end:.0f}")
    return "|".join(parts)


def parse_mark_count(data: bytes, play_start: int) -> int:
    """
    解析 PlayListMark 段的标记数量。

    结构：PlayList 段之后是 PlayListMark 段（长度 u32 + 数量 u16 + 标记项[]）。
    解析失败时返回 0，不影响主流程。

    :param data: mpls 数据
    :param play_start: PlayList 段起点
    :return: 标记数量
    """
    try:
        section_length = _read_u32(data, play_start)
        mark_offset = play_start + 4 + section_length
        if mark_offset + 6 > len(data):
            return 0
        mark_length = _read_u32(data, mark_offset)
        if mark_length <= 0 or mark_offset + 4 + mark_length > len(data):
            return 0
        return _read_u16(data, mark_offset + 4)
    except (struct.error, IndexError):
        return 0


def probe_streams(path: Path) -> List[Dict[str, Any]]:
    """
    读取片段内的流构成（类型、编码、声道、语言），用于评估播放列表的“完整度”。

    正片通常音轨多、声道宽、带字幕；工作样片/内部预览版往往只有单声道、无字幕。

    :param path: 片段路径
    :return: 流明细列表；读取失败返回空列表
    """
    try:
        result = subprocess.run(
            [_ffprobe_binary(), "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,channels:stream_tags=language",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=120, check=False,
        )
        payload = json.loads(result.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    streams: List[Dict[str, Any]] = []
    for row in payload.get("streams") or []:
        kind = str(row.get("codec_type") or "")
        if kind not in ("video", "audio", "subtitle"):
            continue
        tags = row.get("tags") or {}
        streams.append({
            "kind": kind,
            "codec": str(row.get("codec_name") or ""),
            "channels": int(row.get("channels") or 0),
            "language": str(tags.get("language") or ""),
        })
    return streams


def select_main_playlist(
    playlist_files: List[str],
    stream_dir: Path,
) -> Tuple[Optional[PlaylistInfo], List[str]]:
    """
    在候选播放列表中挑选正片。

    优先使用 mkvmerge 的播放列表识别结果（与封装阶段同源），识别不可用时退回内置字节解析；
    两种方式都用片段真实时长回填片长（部分原盘的 mpls 头部与 mkvmerge 自报时长会失真）。
    有 movie.mpls 时优先在其内部选择；否则在全部可解析的播放列表里取片长最长的一条，
    因为正片必然长于菜单、预告与花絮。

    :param playlist_files: mpls 路径列表
    :param stream_dir: STREAM 目录
    :return: (正片播放列表信息或 None, 解析错误说明列表)
    """
    parsed: List[PlaylistInfo] = []
    errors: List[str] = []
    for text in ordered_playlists(playlist_files):
        path = Path(text)
        if not path.is_file():
            continue
        info = identify_playlist(path) or parse_playlist(path, stream_dir)
        if not info.probed_duration:
            info.probed_duration = measure_duration(info.sources)
        if info.sources and info.feature_duration > 0:
            parsed.append(info)
        elif info.error:
            errors.append(f"{path.name}：{info.error}")
    if not parsed:
        return None, errors
    main = [info for info in parsed if info.path.name.casefold() == "movie.mpls"]
    pool = main or parsed
    best = _pick_feature(pool)
    if best.feature_duration < _MIN_FEATURE_SECONDS:
        return None, errors
    return best, errors


def _pick_feature(pool: List["PlaylistInfo"]) -> "PlaylistInfo":
    """
    在候选播放列表中挑出正片。

    单纯“取最长”会把内部工作样片当成正片（实测《艾特熊和赛娜鼠》的工作样片比成片还长 4.7 分钟），
    因此先看“完整度”再比时长：
      1. 只在明显接近最长片长的候选里选（不低于最长者的 PART_RATIO），排除预告花絮；
      2. 完整度打分：音轨数、最大声道数、字幕数、章节数越多越像正片；
      3. 完整度相同才比时长。

    :param pool: 可解析的播放列表
    :return: 选中的播放列表
    """
    longest = max(item.feature_duration for item in pool)
    # 时长不足最长者 85% 的候选直接排除（预告、花絮、菜单）
    candidates = [
        item for item in pool
        if item.feature_duration >= longest * _FEATURE_LENGTH_RATIO
    ] or pool
    # 分镜脚本版（絵コンテ / 绘コンテ）虽是全长且常比正片还长，但不是正片，优先排除
    storyboard = [item for item in candidates if not _is_storyboard(item)]
    if storyboard:
        candidates = storyboard
    for item in candidates:
        if not getattr(item, "streams", None) and item.sources:
            item.streams = probe_streams(item.sources[0].path)

    def score(item: "PlaylistInfo") -> Tuple[int, int, int, int, int, float]:
        """
        完整度评分：音轨、声道、字幕、章节、素材体积优先，片长最后。

        素材体积放在章节之后、片长之前：同时长的两条播放列表里相差数倍的体积
        几乎只可能来自“正片 vs 低码率附属版本”。
        """
        return (
            item.audio_count,
            item.max_audio_channels,
            item.subtitle_count,
            item.mark_count,
            item.source_bytes,
            item.feature_duration,
        )

    return max(candidates, key=score)


def _is_storyboard(info: "PlaylistInfo") -> bool:
    """
    判断播放列表是否为分镜脚本版（絵コンテ / 绘コンテ）。

    这类版本与正片等长甚至更长，画面上是黑白线稿，开头会打出「絵コンテ」标题，
    因此参考播放列表文件名与首帧画面缩略特征判断；判断失败按“不是分镜版”处理。

    :param info: 播放列表信息
    :return: 是分镜脚本版返回 True
    """
    name = info.path.name.casefold()
    if any(token in name for token in ("econte", "storyboard")):
        return True
    if not info.sources:
        return False
    # 首帧若基本是灰白线稿（饱和度极低），多半是分镜脚本版
    try:
        import shutil

        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-nostdin", "-ss", "5", "-i", str(info.sources[0].path),
             "-frames:v", "1", "-vf", "scale=32:18,format=rgb24", "-f", "rawvideo", "-"],
            capture_output=True, timeout=120,
        )
        data = result.stdout[:32 * 18 * 3]
    except (OSError, subprocess.SubprocessError):
        return False
    if len(data) < 32 * 18 * 3:
        return False
    # 计算平均饱和度：线稿/灰度画面饱和度接近 0
    total = 0.0
    pixels = len(data) // 3
    for index in range(0, pixels * 3, 3):
        r, g, b = data[index], data[index + 1], data[index + 2]
        high, low = max(r, g, b), min(r, g, b)
        total += 0 if high == 0 else (high - low) / high
    return (total / pixels) < _STORYBOARD_SATURATION


def _estimate_duration(path: Path) -> float:
    """
    按文件体积与采样码率估算片段时长。

    用于导航数据损坏、ffprobe 读不到时长但视频数据完好的原盘。

    :param path: 片段路径
    :return: 估算的秒数；无法估算时返回 0
    """
    try:
        size = path.stat().st_size
    except OSError:
        return 0.0
    if size <= 0:
        return 0.0
    # 采样 60 秒视频数据量推算码率
    try:
        result = subprocess.run(
            [_ffprobe_binary(), "-v", "error", "-select_streams", "v:0",
             "-read_intervals", "%+60", "-show_entries", "packet=size",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=180, check=False,
        )
        total = 0
        for line in (result.stdout or "").splitlines():
            text = line.strip().rstrip(",")
            if text.isdigit():
                total += int(text)
        if total <= 0:
            return 0.0
        # 采样窗口内视频字节数 → 全片时长（秒）
        ratio = size / total
        return round(ratio * 60, 2)
    except (OSError, subprocess.SubprocessError):
        return 0.0


def fallback_playlist_from_stream(stream_dir: Path) -> Optional[PlaylistInfo]:
    """
    播放列表全部损坏时，直接取 STREAM 中体积最大的正片片段。

    少数原盘的 mpls/clpi 导航数据为空文件（全零），但 m2ts 视频数据完好。
    此时按体积挑出正片片段，作为单片段播放列表继续转封装。

    :param stream_dir: STREAM 目录
    :return: 播放列表信息；没有可用片段时返回 None
    """
    if not stream_dir.is_dir():
        return None
    try:
        # 大小写不敏感：镜像挂载出的片段名可能全为小写
        clips = [
            path for path in stream_dir.iterdir()
            if path.is_file() and path.suffix.casefold() == ".m2ts"
        ]
        candidates = [path for path in clips if path.stat().st_size > _MIN_STREAM_BYTES]
        if not candidates:
            # 镜像里的小片段（测试镜像、短片）达不到 1GB，退回取最大片段，
            # 避免导航不可用时整部镜像被判为没有正片
            sized = [(path, path.stat().st_size) for path in clips]
            sized = [(path, size) for path, size in sized if size > 0]
            if sized:
                candidates = [max(sized, key=lambda item: item[1])[0]]
    except OSError:
        return None
    if not candidates:
        return None
    best = max(candidates, key=lambda path: path.stat().st_size)
    duration = _probe_duration(best)
    if duration <= 0:
        # 导航损坏的片段常常读不到时长，按体积与采样码率估算，避免进度条失效
        duration = _estimate_duration(best)
    return PlaylistInfo(
        path=best,
        sources=[RemuxSource(path=best)],
        duration=duration,
        mark_count=0,
    )


def ordered_playlists(playlists: List[str]) -> List[str]:
    """
    按候选优先级排列播放列表，movie.mpls 优先，其次按文件大小降序。

    大 = 段数多的播放列表，更可能是正片（实测《地球特派员》289 条 mpls：
    26462 字节的是 55 段 / 98 分钟的正片，622 字节的只是 1 段片头）。
    预览识别有时间预算，把最像正片的排在前面，超时也先拿到正片。

    :param playlists: mpls 路径列表
    :return: 排序后的列表
    """
    def key(text: str) -> Tuple[int, int, str]:
        """排序键：主播放列表 > 文件大小（大在前）> 文件名。"""
        path = Path(text)
        name = path.name.casefold()
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        return (0 if name == "movie.mpls" else 1, -size, name)

    return sorted([text for text in playlists if MPLS_NAME_PATTERN.match(Path(text).name)], key=key)
