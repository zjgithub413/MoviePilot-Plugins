
"""从 mpls 播放列表的 PlayListMark 提取章节（音乐会曲目/分轨）。"""
from __future__ import annotations
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_TIME_BASE = 45000

def _u16(data: bytes, off: int) -> int:
    if off < 0 or off + 2 > len(data):
        return -1
    return struct.unpack(">H", data[off:off+2])[0]

def _u32(data: bytes, off: int) -> int:
    if off < 0 or off + 4 > len(data):
        return -1
    return struct.unpack(">I", data[off:off+4])[0]

def parse_playitems(data: bytes) -> List[Dict[str, Any]]:
    """解析 PlayList 段内的全部 PlayItem（片段名、in/out 时间、长度）。"""
    ps = _u32(data, 8)
    if ps <= 0 or ps + 8 > len(data):
        return []
    pos = data.find(b"M2TS", ps)
    if pos < 0:
        return []
    clip_start = pos - 5
    items: List[Dict[str, Any]] = []
    while clip_start >= 2 and clip_start + 20 <= len(data):
        length = _u16(data, clip_start - 2)
        if length <= 0 or data[clip_start + 5:clip_start + 9] != b"M2TS":
            break
        try:
            name = data[clip_start:clip_start + 5].decode("ascii")
        except UnicodeDecodeError:
            break
        in_t = _u32(data, clip_start + 12)
        out_t = _u32(data, clip_start + 16)
        if in_t < 0 or out_t < 0 or out_t < in_t:
            break
        items.append({"name": name, "in_time": in_t, "out_time": out_t, "seconds": (out_t - in_t) / _TIME_BASE})
        nxt = clip_start + length + 2
        if nxt + 9 > len(data) or data[nxt + 5:nxt + 9] != b"M2TS":
            break
        clip_start = nxt
        if len(items) > 256:
            break
    return items

def parse_marks(data: bytes) -> List[Dict[str, int]]:
    """解析 PlayListMark 段：返回 mark_type/ref/time(45kHz)。"""
    ms = _u32(data, 12)
    if ms <= 0 or ms + 6 > len(data):
        return []
    count = _u16(data, ms + 4)
    if count <= 0 or count > 4096:
        return []
    marks: List[Dict[str, int]] = []
    for i in range(count):
        e = data[ms + 6 + i * 14: ms + 6 + (i + 1) * 14]
        if len(e) < 14:
            break
        marks.append({
            "mark_type": e[1],
            "playitem": struct.unpack(">H", e[2:4])[0],
            "time": struct.unpack(">I", e[4:8])[0],
        })
    return marks

def playlist_chapters(path: Path, kept_clips: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """
    从 mpls 中提取章节（PlayListMark）并按保留的片段换算到成片时间轴。

    :param path: mpls 文件路径
    :param kept_clips: 实际保留的片段名（如 ['00003.m2ts']）；None 表示全部保留
    :return: [{title, start, end, start_ms, end_ms}] 按时间升序
    """
    try:
        data = Path(path).read_bytes()
    except OSError:
        return []
    if data[:4] != b"MPLS":
        return []
    items = parse_playitems(data)
    if not items:
        return []
    total = sum(it["seconds"] for it in items)
    kept = set(kept_clips) if kept_clips else None
    # 每项在成片里的起点（只保留 kept 的项）
    starts: List[float] = []
    acc = 0.0
    for it in items:
        starts.append(acc)
        if kept is None or (it["name"] + ".m2ts") in kept:
            acc += it["seconds"]
    out_total = acc or total
    raw: List[float] = []
    marks = parse_marks(data)
    for m in marks:
        if m["mark_type"] != 1:
            continue
        idx = m["playitem"]
        if idx < 0 or idx >= len(items):
            continue
        it = items[idx]
        rel = (m["time"] - it["in_time"]) / _TIME_BASE
        if rel < 0:
            rel = 0.0
        # 如果该片段未被保留，章节归到下一个保留项起点
        start = starts[idx] + rel
        if start < 0:
            start = 0.0
        raw.append(start)
    if not raw:
        return []
    cleaned: List[float] = []
    for v in sorted(raw):
        if v >= out_total - 0.5:
            continue
        if cleaned and v - cleaned[-1] < 0.5:
            continue
        cleaned.append(round(v, 3))
    raw = cleaned
    if not raw or raw[0] > 1.0:
        raw.insert(0, 0.0)
    chapters: List[Dict[str, Any]] = []
    for i, start in enumerate(raw):
        end = raw[i + 1] if i + 1 < len(raw) else out_total
        if end <= start:
            continue
        chapters.append({
            "title": f"Chapter {i + 1:02d}",
            "start": start,
            "end": end,
            "start_ms": int(round(start * 1000)),
            "end_ms": int(round(end * 1000)),
        })
    return chapters
