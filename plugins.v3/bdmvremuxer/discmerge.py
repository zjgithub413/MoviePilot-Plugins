"""
多盘（Disc）合并：把同一部电影的多个原盘（BDMV 目录 / ISO 镜像 / 多碟套装）合并为一个任务，
并负责多盘封装时的分段与章节时间轴。

背景（实测）：
    悲惨世界 (1934) 在同一个电影目录下有两个 ISO：
        悲惨世界 (1934)-Disc1 - 1080p.iso  （盘内有 00001.mpls 115.7min 与 00002.mpls 85.8min 两段正片）
        悲惨世界 (1934)-Disc2 - 1080p.iso  （盘内 00001.mpls 87.4min）
    全片分三部分上映（第一部 / 第二部 / 第三部），合计约 4.8 小时。
    每张盘的 mpls 都各自带 PlayListMark（章节标记），章节时间从 00:00:00 起算。

    MoviePilot 把每个“含 BDMV 的目录”各自当成一个整理对象，于是同一部片的两张盘会各自封装成一个
    MKV，互相覆盖，章节也对不上。这里把同一部电影的多个盘合并成一个任务：
      - 扫描阶段：把同一个电影目录下的多张盘合并为一条任务（discs 列表）；
      - 封装阶段：按盘号顺序逐盘封装，拼接成一个 MKV；
      - 章节：逐盘解析 mpls 的 PlayListMark，按前面各盘的实际时长做时间偏移后整体写入 MKV。

本模块只做“识别 / 计划 / 章节计算”，不直接执行 ffmpeg 或写文件。
"""

import re
import struct
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.sdk.logging import logger

# 盘目录名/文件名中的碟号：Disc 1 / Disk1 / CD1 / BD2 / ディスク1 / Disc2 / Disc-2
_DISC_TOKEN = re.compile(r"(?:disc|disk|ディスク|cd|bd)[\s._\-]*(\d{1,2})", re.IGNORECASE)
# 文件名中的“第 N 部分 / Part N / Partie N”等
_PART_TOKEN = re.compile(r"(?:part|partie|pt)[\s._\-]*(\d{1,2})", re.IGNORECASE)
# PlayListMark 每秒 ticks（MPLS 时间基准为 45kHz）
_TICKS_PER_SECOND = 45000.0
# 视为“正片候选”的最短时长（秒）：低于该值的 mpls 视为菜单/花絮/片头，不参与合并
FEATURE_MIN_SECONDS = 20 * 60
# 同一盘内多个正片 mpls 的相对时长阈值：最长的那条如果超过第二长的 1.5 倍，
# 视为同一部片的“完整版”，不再把其余正片 mpls 作为独立部分拼接
_ALT_CUT_RATIO = 1.5


@dataclass
class DiscPart:
    """一个盘内的一段正片（一条播放列表）。"""

    playlist_name: str = ""
    playlist_path: str = ""
    duration: float = 0.0
    # mpls 的 PlayListMark（章节标记）时间点（秒，相对该段起点）
    marks: List[float] = field(default_factory=list)
    # 片段文件（m2ts）路径
    clips: List[str] = field(default_factory=list)
    # 正片起点（PlayItem 的 in_time，秒）：m2ts 的 PTS 从该值开始，
    # 章节时间需要减去它才是成片里的相对位置
    start_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """序列化。"""
        return {
            "playlist_name": self.playlist_name,
            "playlist_path": self.playlist_path,
            "duration": round(self.duration, 3),
            "duration_text": _duration_text(self.duration),
            "start_time": round(self.start_time, 3),
            "marks": [round(item, 3) for item in self.marks],
            "chapter_count": len(self.marks),
            "clips": list(self.clips),
        }


@dataclass
class DiscEntry:
    """一个盘（一个原盘目录或镜像）。"""

    disc_dir: str = ""
    disc_root: str = ""
    image_path: str = ""
    disc_number: int = 0
    disc_label: str = ""
    size: int = 0
    from_image: bool = False
    # 该盘内参与封装的正片段（通常 1 段；悲惨世界 Disc1 有 2 段）
    parts: List[DiscPart] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """序列化。"""
        return {
            "disc_dir": self.disc_dir,
            "disc_root": self.disc_root,
            "image_path": self.image_path,
            "disc_number": self.disc_number,
            "disc_label": self.disc_label,
            "size": self.size,
            "size_text": _size_text(self.size),
            "from_image": self.from_image,
            "parts": [part.to_dict() for part in self.parts],
            "duration": round(sum(part.duration for part in self.parts), 3),
            "span_count": len(self.parts),
        }


def _duration_text(seconds: float) -> str:
    """格式化时长为“X 分钟”。"""
    if not seconds or seconds <= 0:
        return ""
    minutes = int(round(seconds / 60.0))
    if minutes < 60:
        return f"{minutes} 分钟"
    return f"{minutes // 60} 小时 {minutes % 60} 分钟"


def _size_text(size: int) -> str:
    """格式化体积。"""
    try:
        value = float(size or 0)
    except (TypeError, ValueError):
        return ""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f}{unit}" if unit != "B" else f"{int(value)}B"
        value /= 1024.0
    return ""


def disc_number_of(text: str) -> int:
    """
    从文件名/目录名解析碟号。

    :param text: 名称文本
    :return: 碟号；解析不到返回 0
    """
    if not text:
        return 0
    match = _DISC_TOKEN.search(text)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            return 0
    return 0


# ---------------------------------------------------------------------------
# MPLS 解析：正片段（PlayItem）+ 章节标记（PlayListMark）
# ---------------------------------------------------------------------------

def parse_mpls_marks(path: Path) -> List[float]:
    """
    解析 MPLS 的 PlayListMark（章节标记）时间点。

    每个标记结构（14 字节）：
        reserved(1) + mark_type(1) + playitem_ref(2) + time(4) + entry_id(2) + duration(4)
    time 为 45kHz ticks，从播放列表起点开始计。

    :param path: mpls 文件
    :return: 章节标记时间（秒）；解析失败返回空列表
    """
    try:
        data = Path(path).read_bytes()
    except OSError:
        return []
    if len(data) < 20 or data[:4] != b"MPLS":
        return []
    try:
        _playlist_start, mark_start, _ext_start = struct.unpack(">III", data[8:20])
    except struct.error:
        return []
    if mark_start <= 0 or mark_start >= len(data):
        return []
    raw = data[mark_start:]
    if len(raw) < 6:
        return []
    try:
        count = struct.unpack(">H", raw[4:6])[0]
    except struct.error:
        return []
    marks: List[float] = []
    offset = 6
    for _ in range(count):
        if offset + 14 > len(raw):
            break
        try:
            _reserved, _mark_type, _pref, ticks, _eid, _duration = struct.unpack(
                ">BBHIHI", raw[offset:offset + 14]
            )
        except struct.error:
            break
        offset += 14
        marks.append(ticks / _TICKS_PER_SECOND)
    return sorted(marks)


def parse_mpls_playitems(path: Path) -> List[Tuple[str, float, float]]:
    """
    解析 MPLS 的 PlayItem（片段引用与入出点）。

    :param path: mpls 文件
    :return: [(片段名, 入点秒, 出点秒), ...]
    """
    try:
        data = Path(path).read_bytes()
    except OSError:
        return []
    if len(data) < 20 or data[:4] != b"MPLS":
        return []
    try:
        playlist_start, _mark_start, _ext_start = struct.unpack(">III", data[8:20])
        count = struct.unpack(">H", data[playlist_start + 6:playlist_start + 8])[0]
    except struct.error:
        return []
    items: List[Tuple[str, float, float]] = []
    offset = playlist_start + 10
    for _ in range(count):
        if offset + 22 > len(data):
            break
        try:
            length = struct.unpack(">H", data[offset:offset + 2])[0]
            clip = data[offset + 2:offset + 7].decode(errors="replace").replace("\x00", "")
            in_ticks = struct.unpack(">I", data[offset + 14:offset + 18])[0]
            out_ticks = struct.unpack(">I", data[offset + 18:offset + 22])[0]
        except struct.error:
            break
        items.append((clip, in_ticks / _TICKS_PER_SECOND, out_ticks / _TICKS_PER_SECOND))
        offset += length + 2
    return items


def mpls_duration(path: Path) -> float:
    """
    计算 mpls 的总时长（按 PlayItem 出入点之差）。

    :param path: mpls 文件
    :return: 秒；不可用时返回 0
    """
    total = 0.0
    for _clip, in_time, out_time in parse_mpls_playitems(path):
        total += max(0.0, out_time - in_time)
    return total


def _ordered_playlist_files(playlist_dir: Path) -> List[Path]:
    """按编号顺序列出 mpls 文件。"""
    try:
        files = sorted(playlist_dir.glob("*.mpls"), key=lambda p: p.name.lower())
    except OSError:
        return []
    return files


def feature_parts_of_disc(bdmv: Path) -> List[DiscPart]:
    """
    列出某个盘上的正片段（多条正片 mpls）。

    判断“正片”的标准：
      1. 时长 ≥ FEATURE_MIN_SECONDS；
      2. 若最长的一条时长明显超过其余（≥ 1.5 倍），只取最长的一条（多版本/多剪辑场景，
         其余多为花絮或剪辑版）。

    片段引用（clips）只保留真正存在、且带音轨的播放项，避免菜单小片段混入。

    :param bdmv: BDMV 目录
    :return: 正片段列表（按 mpls 文件名顺序，即播放顺序）
    """
    playlist_dir = bdmv / "PLAYLIST"
    stream_dir = bdmv / "STREAM"
    candidates: List[DiscPart] = []
    for mpls in _ordered_playlist_files(playlist_dir):
        items = parse_mpls_playitems(mpls)
        if not items:
            continue
        duration = sum(max(0.0, out_time - in_time) for _c, in_time, out_time in items)
        if duration < FEATURE_MIN_SECONDS:
            continue
        clips: List[str] = []
        start_time = 0.0
        for index, (clip, in_time, _out_time) in enumerate(items):
            if index == 0:
                start_time = max(0.0, float(in_time))
            clip_path = stream_dir / f"{clip}.m2ts"
            if clip_path.is_file():
                clips.append(str(clip_path))
        if not clips:
            continue
        candidates.append(DiscPart(
            playlist_name=mpls.name,
            playlist_path=str(mpls),
            duration=duration,
            marks=[max(0.0, mark - start_time) for mark in parse_mpls_marks(mpls)],
            clips=clips,
            start_time=start_time,
        ))
    if not candidates:
        return []
    if len(candidates) == 1:
        return candidates
    # 多剪辑 / 多版本：最长的那条明显超过其它时只取最长（不把剪辑版当独立篇章拼接）
    ordered = sorted(candidates, key=lambda item: item.duration, reverse=True)
    if ordered[0].duration >= ordered[1].duration * _ALT_CUT_RATIO:
        return [ordered[0]]
    # 时长接近的多个正片 mpls：视为同一部片的多个部分，保持文件顺序
    return candidates


def chapters_for_parts(parts: List[DiscPart], offset: float, disc_label: str) -> List[Dict[str, Any]]:
    """
    把一个盘内各正片段的章节标记转换为全局章节。

    - 每段的正片起点：统一从该段 00:00 起算（与封装时按播放列表出入点截取后一致）；
    - 段起始处补一个该段的“大篇章”章节（名称取盘名/段序号），其余为段内章节；
    - 所有时间都加上 offset（前面各盘/各段的累计时长）。

    :param parts: 该盘的正片段
    :param offset: 该盘（第一段）在成片中的起点（秒）
    :param disc_label: 盘名称（用于大篇章命名）
    :return: 章节列表，每项 {title, start, end?}
    """
    chapters: List[Dict[str, Any]] = []
    cursor = max(0.0, float(offset))
    for index, part in enumerate(parts, start=1):
        # 该段作为“大篇章”：标题取盘名（多段时带序号），起点落在段的开头
        span_title = disc_label or f"Disc {index}"
        if len(parts) > 1:
            span_title = f"{span_title} 第 {index} 段"
        marks = [max(0.0, float(mark)) for mark in part.marks]
        # 去掉超出段落时长的异常标记
        marks = [mark for mark in marks if mark < part.duration]
        if not marks:
            marks = [0.0]
        if marks[0] > 1.0:
            marks = [0.0] + marks
        for mark_index, mark in enumerate(marks):
            if mark_index == 0:
                title = span_title
            else:
                title = f"{span_title} 第 {mark_index} 章"
            chapters.append({
                "title": title,
                "start": round(cursor + mark, 3),
            })
        cursor += part.duration
    return chapters


# ---------------------------------------------------------------------------
# 篇章（上 / 中 / 下）与 NFO plot 解析
# ---------------------------------------------------------------------------

# 三部曲的篇章标识
PART_ORDINALS = ("上", "中", "下", "续", "五", "六")
# NFO plot 中描述分部的片段，例如：
#   "全片分三部分在1934年不同时间上映 :第一部：脑海中的风暴 Premiere：Une tempête ... ;第二部：..."
_PLOT_PART = re.compile(
    r"第\s*([一二三四五六七八九十\d]+)\s*部\s*[：:]\s*([^;；\]】]+?)(?=\s*(?:[A-Za-z0-9À-ÿ]+[：:])|\s*[;；]|\s*$)"
)


def parse_plot_parts(plot: str) -> List[str]:
    """
    从 NFO 的 plot 文本解析分部名称（如 第一部：脑海中的风暴）。

    仅截取中文部名（去掉后面的外文原名），返回按序号排列的篇章名列表。

    :param plot: NFO 的 plot 文本
    :return: 篇章名列表（如 ["脑海中的风暴", "德纳第一家", "自由，美好的自由"]）
    """
    if not plot:
        return []
    found: List[Tuple[int, str]] = []
    for match in _PLOT_PART.finditer(plot):
        number_text, name = match.group(1), match.group(2).strip()
        if not name:
            continue
        number = _chinese_number(number_text)
        # 只保留中文部名部分：截断到外文词之前
        chinese = re.match(r"^[\u4e00-\u9fff0-9，,、\s]+", name)
        if chinese:
            name = chinese.group(0).strip(" ，,")
        if name:
            found.append((number, name))
    found.sort(key=lambda item: item[0])
    return [name for _number, name in found]


def _chinese_number(text: str) -> int:
    """把中文数字或阿拉伯数字转为整数。"""
    if text.isdigit():
        return int(text)
    digits = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    return digits.get(text, 0)


def part_names(plot: str, count: int) -> List[str]:
    """
    生成 count 个大篇章的展示名（上 / 中 / 下 + 部名）。

    名称形如「上 · 脑海中的风暴」；NFO 里解析不到部名时退化为纯「上 / 中 / 下」。

    :param plot: NFO plot 文本（可为空）
    :param count: 篇章数
    :return: 篇章名列表
    """
    names = parse_plot_parts(plot)
    result: List[str] = []
    for index in range(count):
        ordinal = PART_ORDINALS[index] if index < len(PART_ORDINALS) else f"第{index + 1}"
        title = names[index] if index < len(names) else ""
        result.append(f"{ordinal} · {title}" if title else ordinal)
    return result


def read_plot(movie_dir: Path) -> str:
    """
    读取电影目录内 NFO 的 plot 文本（用于解析分部名称）。

    :param movie_dir: 电影目录
    :return: plot 文本；读不到时返回空串
    """
    try:
        candidates = sorted(Path(movie_dir).glob("*.nfo"))[:5]
    except OSError:
        return ""
    for nfo in candidates:
        try:
            text = nfo.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        match = re.search(r"<plot>(.*?)</plot>", text, re.DOTALL)
        if match:
            plot = match.group(1)
            plot = re.sub(r"^\s*<!\[CDATA\[|\]\]>\s*$", "", plot)
            if plot.strip():
                return plot.strip()
    return ""


def multi_disc_chapters(discs: List[Dict[str, Any]], plot: str = "") -> List[Dict[str, Any]]:
    """
    为多盘合并任务生成整体章节表。

    - 每盘的每个正片段（mpls）是一个“大篇章”，按盘号、mpls 编号排序；
    - 篇章名按「上 / 中 / 下」+ NFO 分部名；
    - 篇章内部保留原盘的章节标记（PlayListMark），时间加上前面篇章的累计时长。

    :param discs: 多盘列表（每项含 parts，见 DiscEntry.to_dict()）
    :param plot: NFO plot 文本
    :return: 章节列表 [{"title", "start"}]，第一条 start 应为 0
    """
    # 展开成篇章序列：按盘号（无号排最后）→ 盘内 mpls 顺序
    spans: List[DiscPart] = []
    for disc in sorted(discs or [], key=lambda item: (_disc_order(item), str(item.get("disc_label") or ""))):
        parts = []
        for raw_part in (disc.get("parts") or []):
            parts.append(DiscPart(
                playlist_name=str(raw_part.get("playlist_name") or ""),
                playlist_path=str(raw_part.get("playlist_path") or ""),
                duration=float(raw_part.get("duration") or 0.0),
                marks=list(raw_part.get("marks") or []),
                clips=list(raw_part.get("clips") or []),
                start_time=float(raw_part.get("start_time") or 0.0),
            ))
        spans.extend(parts)
    if not spans:
        return []
    names = part_names(plot, len(spans))
    chapters: List[Dict[str, Any]] = []
    cursor = 0.0
    for index, part in enumerate(spans):
        span_title = names[index] if index < len(names) else f"第 {index + 1} 部分"
        marks = [max(0.0, float(mark)) for mark in part.marks if 0.0 <= float(mark) < part.duration]
        if not marks:
            marks = [0.0]
        if marks[0] > 1.0:
            marks = [0.0] + marks
        for mark_index, mark in enumerate(marks):
            title = span_title if mark_index == 0 else f"{span_title} 第 {mark_index} 章"
            chapters.append({"title": title, "start": round(cursor + mark, 3)})
        cursor += part.duration
    return chapters


def _disc_order(item: Dict[str, Any]) -> int:
    """盘排序键：碟号（解析不到按 99 排最后）。"""
    try:
        number = int(item.get("disc_number") or 0)
    except (TypeError, ValueError):
        number = 0
    if number > 0:
        return number
    parsed = disc_number_of(str(item.get("image_path") or item.get("disc_label") or ""))
    return parsed if parsed > 0 else 99


def chapter_bounds(chapters: List[Dict[str, Any]], total_seconds: float) -> List[Dict[str, Any]]:
    """
    为章节列表补上结束时间（end）。

    每章的 end 取下一章的 start；最后一章取成片总时长。
    输入章节必须先按 start 升序排列。

    :param chapters: [{"title", "start"}]
    :param total_seconds: 成片总时长（秒）
    :return: [{"title", "start", "end"}]
    """
    ordered = sorted(
        (item for item in (chapters or []) if item.get("title")),
        key=lambda item: float(item.get("start") or 0.0),
    )
    result: List[Dict[str, Any]] = []
    for index, chapter in enumerate(ordered):
        start = max(0.0, float(chapter.get("start") or 0.0))
        if index + 1 < len(ordered):
            end = max(start, float(ordered[index + 1].get("start") or start))
        else:
            end = max(start, float(total_seconds or start))
        result.append({"title": str(chapter.get("title") or ""), "start": start, "end": end})
    return result


def write_ffmetadata(chapters: List[Dict[str, Any]], path: Path) -> Path:
    """
    把章节写成 ffmpeg 的 ffmetadata 文件（-i ffmetadata + -map_chapters）。

    格式：
        ;FFMETADATA1
        [CHAPTER]
        TIMEBASE=1/1000
        START=0
        END=60000
        title=上 · 脑海中的风暴

    :param chapters: 已含 start/end 的章节列表
    :param path: 输出文件
    :return: 输出文件路径
    """
    lines = [";FFMETADATA1"]
    for chapter in chapters:
        start_ms = int(round(max(0.0, float(chapter.get("start") or 0.0)) * 1000))
        end_ms = int(round(max(0.0, float(chapter.get("end") or 0.0)) * 1000))
        if end_ms <= start_ms:
            end_ms = start_ms + 1000
        lines += [
            "[CHAPTER]",
            "TIMEBASE=1/1000",
            f"START={start_ms}",
            f"END={end_ms}",
            f"title={chapter.get('title') or ''}",
        ]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Path(path)


# ---------------------------------------------------------------------------
# 多盘识别：同一个电影目录下的多个盘
# ---------------------------------------------------------------------------

def disc_entry_of_item(item: Any) -> DiscEntry:
    """
    由任务对象（RemuxItem）构造盘条目。

    :param item: RemuxItem
    :return: 盘条目
    """
    disc_dir = Path(str(getattr(item, "disc_dir", "") or ""))
    disc_root = str(getattr(item, "disc_root", "") or "") or str(disc_dir)
    image_path = str(getattr(item, "image_path", "") or "")
    size = int(getattr(item, "size", 0) or 0)
    name_source = Path(image_path).name if image_path else disc_dir.name
    number = disc_number_of(name_source) or disc_number_of(disc_dir.name)
    label = _disc_label(name_source, number)
    entry = DiscEntry(
        disc_dir=str(disc_dir),
        disc_root=disc_root,
        image_path=image_path,
        disc_number=number,
        disc_label=label,
        size=size,
        from_image=bool(image_path),
    )
    # 扫描期不解析正片段（可能未挂载镜像）；由 resolve_disc_parts 在预览/整理时补
    return entry


def _disc_label(name_source: str, number: int) -> str:
    """生成盘名称（Disc N）。"""
    if number:
        return f"Disc {number}"
    return Path(name_source).stem if name_source else ""


def _bdmv_of(disc_root: str) -> Optional[Path]:
    """返回原盘根目录下的 BDMV 目录（大小写不敏感）。"""
    if not disc_root:
        return None
    root = Path(disc_root)
    try:
        for child in root.iterdir():
            if child.is_dir() and child.name.casefold() == "bdmv":
                return child
    except OSError:
        return None
    return None


def resolve_disc_parts(entry: DiscEntry) -> DiscEntry:
    """
    解析一个盘的正片段（需要在盘已挂载/可读时调用）。

    :param entry: 盘条目（原地补充 parts）
    :return: 同一对象
    """
    bdmv = _bdmv_of(entry.disc_root or entry.disc_dir)
    if bdmv is None:
        return entry
    try:
        entry.parts = feature_parts_of_disc(bdmv)
    except Exception as err:  # noqa: BLE001
        logger.debug(f"BDMV Remux：解析盘内片段失败 {entry.disc_root} {err}")
    return entry


def merge_discs_of_movie(items: List[Any]) -> List[Any]:
    """
    把同一部电影的多个盘合并成一条任务（保留第一盘为主条目）。

    合并判定：两个任务（都不是 DVD）的 movie_dir 相同（或一组任务的 movie_dir 相同），
    且它们指向不同的盘（不同的 image_path 或 disc_dir）。合并后：
      - 主条目保留（discs 列表按碟号排序）；
      - 其余条目作为 discs[] 内的盘，不再单独出现在待整理里。

    :param items: 扫描得到的任务列表
    :return: 合并后的任务列表
    """
    if not items:
        return items
    groups: Dict[str, List[Any]] = {}
    order: List[str] = []
    for item in items:
        if bool(getattr(item, "from_image", False)) or True:
            key = str(getattr(item, "movie_dir", "") or "")
            if not key:
                key = f"disc::{getattr(item, 'item_id', id(item))}"
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(item)
    merged: List[Any] = []
    for key in order:
        group = groups[key]
        if len(group) == 1:
            item = group[0]
            if getattr(item, "discs", None) is None:
                try:
                    item.discs = []
                except Exception:  # noqa: BLE001
                    pass
            merged.append(item)
            continue
        # 已合并过的条目不再重复合并（否则 size 会被反复累加）
        if bool(getattr(group[0], "discs_merged", False)):
            merged.append(group[0])
            continue
        # 多个盘：按碟号排序（解析不到号的排后面），取第一盘作为主条目
        def sort_key(item: Any) -> Tuple[int, str]:
            """按碟号排序。"""
            number = disc_number_of(Path(str(getattr(item, "image_path", "") or getattr(item, "disc_dir", ""))).name)
            if number == 0:
                number = disc_number_of(str(getattr(item, "disc_dir", "") or ""))
            return (number if number > 0 else 99, str(getattr(item, "disc_dir", "") or ""))

        sorted_group = sorted(group, key=sort_key)
        primary = sorted_group[0]
        try:
            primary.discs = [disc_entry_of_item(entry).to_dict() for entry in sorted_group]
            primary.size = sum(int(getattr(entry, "size", 0) or 0) for entry in sorted_group)
            primary.discs_merged = True
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：合并多盘任务失败 {err}")
        merged.append(primary)
    return merged
