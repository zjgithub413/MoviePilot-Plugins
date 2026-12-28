"""媒体库目录扫描：找视频、配对同目录字幕、判定是否缺中文字幕。"""

from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import subprocess
import time
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from app.log import logger

from .ranking import matching_subtitles, normalize_lang_bucket

SUBTITLE_EXTS = {".srt", ".ass", ".ssa", ".sup", ".vtt", ".sub", ".idx", ".smi", ".ttml", ".sbv"}
VIDEO_EXTS = {".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".wmv", ".rmvb", ".m4v", ".flv", ".iso", ".mpeg", ".mpg"}
# 蓝光原盘、回收站等不应被当作影片目录
SKIP_DIR_NAMES = {"bdmv", "certificate", "@eadir", "#recycle", "$recycle.bin", "extrathumbs", ".actors"}
# 非正片文件：样片/花絮，以及封装过程的中间产物（.remuxing. 是 remux 未完成时留下的临时文件）
_NON_CONTENT_MARKERS = ("sample", "trailer", "预告", "花絮", "extra", ".remuxing.")

_EPISODE_ONLY = re.compile(r"[.\s_-]E(\d{1,3})(?:[.\s_-]|$)", re.IGNORECASE)
_SEASON_EPISODE = re.compile(r"[Ss](\d{1,2})[Ee](\d{1,3})")
_SEASON_DIR = re.compile(r"(?:^|/)[Ss]eason\s*(\d{1,2})(?:/|$)|第\s*(\d{1,2})\s*季")
# 特别篇目录：Specials / 特别篇 / Season 0，内部文件没有季集标记时归入第 0 季
_SPECIALS_DIR = re.compile(r"(?:^|/)(?:[Ss]pecials|特别篇|[Ss]eason\s*0)(?:/|$)")
# 电影分卷标记：一部电影被切成多段（CD1/CD2、Disc1/Disc2 等）
_PART_MARKER = re.compile(r"[.\s_\-](?:cd|disc|disk)\s*([1-9])(?![0-9])", re.IGNORECASE)
_YEAR = re.compile(r"\((\d{4})\)")


class ScanLimits:
    """扫描限制参数。"""

    def __init__(
        self,
        *,
        max_depth: int = 4,
        skip_dir_names: Optional[Iterable[str]] = None,
        skip_file_markers: Sequence[str] = _NON_CONTENT_MARKERS,
        recent_skip_days: int = 0,
        extra_video_exts: Sequence[str] = (),
        exclude_paths: Sequence[str] = (),
    ) -> None:
        """
        构造扫描限制。

        :param max_depth: 相对根目录的最大深度
        :param skip_dir_names: 跳过的目录名（小写）
        :param skip_file_markers: 跳过文件名包含的字样（样片、花絮）
        :param recent_skip_days: 跳过最近 N 天入库的文件（按 nfo/视频修改时间）
        :param extra_video_exts: 额外视频扩展名
        :param exclude_paths: 排除目录（含子目录整体跳过）
        """
        self.max_depth = max(1, int(max_depth))
        self.skip_dir_names = {name.lower() for name in (skip_dir_names or SKIP_DIR_NAMES)}
        self.skip_file_markers = tuple(marker.lower() for marker in skip_file_markers)
        self.recent_skip_days = max(0, int(recent_skip_days))
        self.video_exts = set(VIDEO_EXTS)
        # 排除目录：按绝对路径前缀匹配，命中则该目录及其子目录整体跳过
        self.exclude_paths: List[str] = [
            str(item).rstrip("/") for item in (exclude_paths or []) if str(item).strip()
        ]
        for ext in extra_video_exts or []:
            text = str(ext or "").strip().lower()
            if text:
                self.video_exts.add(text if text.startswith(".") else f".{text}")


# 内封探测逻辑的版本号：探测方式有变化时递增，使旧缓存失效
# v3：即使已有外挂中字也照常探测内封，旧记录里 embedded_chinese 恒为 false 需重算
# v5：新增硬字幕（烧录字幕）检测，旧记录没有 has_hardsub 字段，
#     必须重算，否则硬字幕片会一直显示「缺中字」
# v8：PGS 图形字幕渲染修正（背景/字形色改为按像素统计判定），旧记录的内封结论必须重算
PROBE_VERSION = 8

# 下载队列任务状态
QUEUE_STATUS_WAITING = "waiting"     # 等待下载
QUEUE_STATUS_RUNNING = "running"     # 下载中
QUEUE_STATUS_DONE = "done"           # 已完成
QUEUE_STATUS_RETRY = "retry"         # 待重试：这次没补上，但还会自动再试（非终态）
QUEUE_STATUS_FAILED = "failed"       # 失败：真正的终态失败（文件已不存在等）
QUEUE_STATUS_IGNORED = "ignored"     # 忽略
QUEUE_STATUS_ALL = (
    QUEUE_STATUS_WAITING, QUEUE_STATUS_RUNNING, QUEUE_STATUS_DONE,
    QUEUE_STATUS_RETRY, QUEUE_STATUS_FAILED, QUEUE_STATUS_IGNORED,
)
QUEUE_STATUS_LABELS = {
    QUEUE_STATUS_WAITING: "等待下载",
    QUEUE_STATUS_RUNNING: "下载中",
    QUEUE_STATUS_DONE: "已完成",
    QUEUE_STATUS_RETRY: "待重试",
    QUEUE_STATUS_FAILED: "失败",
    QUEUE_STATUS_IGNORED: "忽略",
}
# 优先级：数字越小越先处理，0 最高、9 最低
QUEUE_PRIORITY_DEFAULT = 5
QUEUE_PRIORITY_MIN = 0
QUEUE_PRIORITY_MAX = 9
# 每个任务保留的日志条数上限
QUEUE_LOG_LIMIT = 200

# TMDB 英文名查询缓存：{(标题, 类型, 年份): 英文名}
# 扫描时同一部剧的每一集都会走关键词生成，不缓存会导致几百次重复请求
_TMDB_NAME_CACHE: Dict[Tuple[str, str, str], str] = {}
_TMDB_CACHE_LOCK = threading.RLock()


def _tmdb_english_cached(title: str, mtype: Any, year: str) -> str:
    """
    带缓存的 TMDB 英文名查询。

    :param title: 片名
    :param mtype: 媒体类型
    :param year: 年份
    :return: 英文名；查不到返回空串
    """
    key = (str(title or ""), str(mtype), str(year or ""))
    with _TMDB_CACHE_LOCK:
        if key in _TMDB_NAME_CACHE:
            return _TMDB_NAME_CACHE[key]
    english = ""
    try:
        from app.chain.tmdb import TmdbChain

        matched = TmdbChain().match_tmdbinfo(name=title, mtype=mtype, year=str(year) or None)
        if isinstance(matched, dict):
            english = str(matched.get("en_title") or matched.get("title") or "")
        else:
            english = str(getattr(matched, "en_title", "") or "")
    except Exception:
        english = ""
    with _TMDB_CACHE_LOCK:
        _TMDB_NAME_CACHE[key] = english
    return english


def probe_embedded_chinese(video: Path, *, timeout: int = 10) -> bool:
    """
    判断视频内封字幕里是否有中文。

    只读容器的字幕轨语言/标题标记，用 JSON 解析，不能用文本包含匹配。

    :param video: 视频路径
    :param timeout: 超时秒数
    :return: 是否存在中文字幕轨
    """
    try:
        completed = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "s",
                "-show_entries", "stream=index:stream_tags=language,title:stream_disposition=forced",
                "-of", "json", str(video),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        payload = json.loads((completed.stdout or b"{}").decode("utf-8", errors="ignore") or "{}")
    except Exception:
        return False
    for stream in payload.get("streams") or []:
        if (stream.get("disposition") or {}).get("forced"):
            continue
        tags = stream.get("tags") or {}
        language = str(tags.get("language") or "").strip().lower()
        title = str(tags.get("title") or "").lower()
        # ISO 639 语言码按“整词”判断，避免 zh 去匹配其它语言的子串
        if language in {"chi", "zho", "zh", "chs", "cht", "cmn", "zh-cn", "zh-tw", "zh-hans", "zh-hant"}:
            return True
        if language.startswith(("zh-", "chi-", "zho-")):
            return True
        if any(marker in title for marker in ("简", "繁", "中文", "中字", "chinese", "chs", "cht", "chi", "中英", "chinese(simplified)")):
            return True
    return False


def unlabeled_bitmap_tracks(video: Path, *, timeout: int = 15) -> List[int]:
    """
    列出语言未标注的图形字幕轨索引（PGS / VobSub / DVD sub）。

    大量 rip 的字幕轨语言是 `und`，只读语言标记会把「明明有中文字幕」的片子
    误判成缺口。这类轨需要解码画面 OCR 才能定性，这里只负责把它们找出来。
    已标注中文的轨不会出现在结果里（没必要再 OCR）。

    :param video: 视频路径
    :param timeout: 超时秒数
    :return: 字幕轨索引列表
    """
    bitmap_codecs = {"hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub"}
    chinese_langs = {"chi", "zho", "zh", "chs", "cht", "cmn", "zh-cn", "zh-tw", "zh-hans", "zh-hant"}
    try:
        completed = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "s",
                "-show_entries", "stream=index,codec_name:stream_tags=language,title:stream_disposition=forced",
                "-of", "json", str(video),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        payload = json.loads((completed.stdout or b"{}").decode("utf-8", errors="ignore") or "{}")
    except Exception:
        return []
    found: List[int] = []
    for stream in payload.get("streams") or []:
        if (stream.get("disposition") or {}).get("forced"):
            continue
        if str(stream.get("codec_name") or "").lower() not in bitmap_codecs:
            continue
        tags = stream.get("tags") or {}
        language = str(tags.get("language") or "").strip().lower()
        title = str(tags.get("title") or "").lower()
        if language in chinese_langs or language.startswith(("zh-", "chi-", "zho-")):
            continue
        if any(marker in title for marker in ("简", "繁", "中文", "中字", "chinese", "chs", "cht", "中英")):
            continue
        if language not in {"", "und"}:
            # 明确标了日语/英语等，不必 OCR
            continue
        index = stream.get("index")
        if isinstance(index, int):
            found.append(index)
    return found


def pick_embedded_source_track(video: Path, *, timeout: int = 15) -> Optional[Dict[str, Any]]:
    """
    挑选内封里可用于翻译的文本字幕轨。

    只认能转成文本的字幕编码（subrip/ass/ssa/mov_text/webvtt），
    PGS/VobSub 等图形字幕无法直接取文本，这里直接跳过、不做 OCR。
    优先没有中文语言标记的轨，其次是没有语言标记的轨。

    :param video: 视频路径
    :param timeout: 超时秒数
    :return: 含 index / language / codec / ext 的字典；没有可抽取轨道时 None
    """
    try:
        completed = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "s",
                "-show_entries", "stream=index,codec_name:stream_tags=language,title:stream_disposition=forced",
                "-of", "json", str(video),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        payload = json.loads((completed.stdout or b"{}").decode("utf-8", errors="ignore") or "{}")
    except Exception:
        return None
    text_codecs = {
        "subrip": ".srt", "srt": ".srt", "ass": ".ass", "ssa": ".ssa",
        "mov_text": ".srt", "webvtt": ".vtt", "text": ".srt",
    }
    chinese_langs = {"chi", "zho", "zh", "chs", "cht", "cmn", "zh-cn", "zh-tw", "zh-hans", "zh-hant"}
    ranked: List[Tuple[int, Dict[str, Any]]] = []
    for stream in payload.get("streams") or []:
        if (stream.get("disposition") or {}).get("forced"):
            continue
        codec = str(stream.get("codec_name") or "").lower()
        if codec not in text_codecs:
            continue
        tags = stream.get("tags") or {}
        language = str(tags.get("language") or "").strip().lower()
        chinese = language in chinese_langs or language.startswith(("zh-", "chi-", "zho-"))
        # 有中文标记的轨不拿来翻译（它本来就是中文），无标记的排在有外文标记的前面
        priority = 2 if chinese else (1 if language in {"", "und"} else 0)
        ranked.append((priority, {
            "index": stream.get("index"),
            "language": language or "und",
            "codec": codec,
            "ext": text_codecs[codec],
        }))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0])
    return ranked[0][1]


def extract_embedded_subtitle(video: Path, track: Dict[str, Any], target: Path,
                              *, timeout: int = 600) -> bool:
    """
    用 ffmpeg 把指定内封字幕轨抽成文本字幕文件。

    :param video: 视频路径
    :param track: pick_embedded_source_track 返回的轨道信息
    :param target: 输出文件路径
    :param timeout: 超时秒数
    :return: 是否成功
    """
    codec = str(track.get("codec") or "").lower()
    out_codec = {"ass": "ass", "ssa": "ass"}.get(codec, "srt")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        completed = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-i", str(video),
                "-map", f"0:{track.get('index')}",
                "-c:s", out_codec,
                str(target),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except Exception as err:
        logger.warning(f"字幕补齐：抽取内封字幕失败 {video.name} {err}")
        return False
    if completed.returncode != 0 or not target.exists() or target.stat().st_size == 0:
        detail = (completed.stderr or b"")[:200].decode("utf-8", errors="ignore")
        logger.warning(f"字幕补齐：抽取内封字幕失败 {video.name} {detail}")
        return False
    return True


def _nfo_of(video: Path) -> Optional[Path]:
    """
    找同目录同名的 nfo。

    :param video: 视频路径
    :return: nfo 路径或 None
    """
    candidate = video.with_suffix(".nfo")
    if candidate.exists():
        return candidate
    try:
        for entry in video.parent.iterdir():
            if entry.suffix.lower() == ".nfo" and entry.stem.lower().startswith(video.stem.lower()[:20]):
                return entry
    except OSError:
        return None
    return None


def read_nfo_meta(video: Path) -> Dict[str, Any]:
    """
    从 nfo 读取 imdb/tmdb/年份等身份信息。

    :param video: 视频路径
    :return: 元数据（imdb_id/tmdb_id/year/season/episode/chinese）
    """
    meta: Dict[str, Any] = {}
    nfo = _nfo_of(video)
    if nfo is None:
        return meta
    try:
        text = nfo.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return meta
    imdb = re.search(r"<imdbid>\s*(tt\d+)\s*</imdbid>", text)
    if imdb:
        meta["imdb_id"] = imdb.group(1)
    tmdb = re.search(r"<tmdbid>\s*(\d+)\s*</tmdbid>", text)
    if tmdb:
        meta["tmdb_id"] = tmdb.group(1)
    year = re.search(r"<year>\s*(\d{4})\s*</year>", text)
    if year:
        meta["year"] = year.group(1)
    season = re.search(r"<season>\s*(\d+)\s*</season>", text)
    episode = re.search(r"<episode>\s*(\d+)\s*</episode>", text)
    if season:
        meta["season"] = int(season.group(1))
    if episode:
        meta["episode"] = int(episode.group(1))
    language = re.search(r"<original_language>\s*([a-zA-Z]+)\s*</original_language>", text)
    if language:
        meta["original_language"] = language.group(1).lower()
    country = re.search(r"<country>\s*([^<]+)\s*</country>", text)
    if country:
        meta["country"] = country.group(1).strip().lower()
    if "<plot>" in text or "<title>" in text:
        meta["has_nfo"] = True
    return meta


def _is_chinese_media(meta: Dict[str, Any], title: str) -> bool:
    """
    判断是否华语影视（原语言/国家/标题）。

    :param meta: nfo 元数据
    :param title: 标题
    :return: 是否华语
    """
    if (meta.get("original_language") or "") in {"zh", "cn", "zho", "cmn", "yue"}:
        return True
    if (meta.get("country") or "") in {"china", "hong kong", "taiwan", "singapore", "中国", "香港", "台湾"}:
        return True
    if re.search(r"华语|国产|香港|台湾|港剧|港片|台剧|上美", title or ""):
        return True
    return False



_POSTER_CACHE: Dict[str, Any] = {"at": 0.0, "by_title": {}}


def load_poster_index() -> Dict[str, str]:
    """
    从 MoviePilot 整理历史回填海报索引（标题+年份 → 海报地址），10 分钟内复用。

    整理历史本身就带 `image` 和标题年份，比逐个查 TMDB 快得多，也不消耗 TMDB 配额。

    :return: 索引字典
    """
    now = time.time()
    if _POSTER_CACHE["by_title"] and now - float(_POSTER_CACHE["at"]) < 600:
        return _POSTER_CACHE["by_title"]
    index: Dict[str, str] = {}
    try:
        from app.db.session import SessionFactory

        from sqlalchemy import select

        from app.db.models.transferhistory import TransferHistory

        with SessionFactory() as session:
            rows = session.execute(
                select(TransferHistory.title, TransferHistory.year, TransferHistory.image).limit(20000)
            ).all()
        for title, year, image in rows:
            if not title or not image:
                continue
            index[f"{title}::{year or ''}"] = image
    except Exception as err:
        logger.warning(f"字幕补齐：读取整理历史海报失败 {err}")
    _POSTER_CACHE["by_title"] = index
    _POSTER_CACHE["at"] = now
    return index


def enrich_artwork(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    为扫描记录补上海报地址：先查整理历史索引，再用同目录本地海报兜底。

    :param record: 扫描记录
    :return: 更新后的记录
    """
    if record.get("poster_url"):
        return record
    title = str(record.get("title") or "")
    year = str(record.get("year") or "")
    index = load_poster_index()
    for key in (f"{title}::{year}", f"{title}::"):
        if index.get(key):
            record["poster_url"] = index[key]
            return record
    try:
        candidates = video_poster_path(Path(str(record.get("path") or "")))
        if candidates:
            record["poster_local"] = candidates[0]
    except Exception:
        pass
    return record


def library_poster_path(key: str) -> str:
    """
    取媒体库目录里的本地海报（优先级最高的图片来源）。

    海报墙以「库里的图」为准：用户在媒体库里精挑过的海报，
    不该被 TMDB 的当前主图覆盖。剧集目录与电影目录布局一致，
    都按 Kodi/Emby 常见命名依次尝试。

    :param key: 作品目录
    :return: 本地海报路径；没找到时为空
    """
    folder = Path(str(key or ""))
    if not folder.is_dir():
        return ""
    # 顺序即优先级：poster > folder > cover > show > thumb
    for name in ("poster.jpg", "poster.png", "folder.jpg", "folder.png",
                 "cover.jpg", "cover.png", "show.jpg", "show.png",
                 "thumb.jpg", "thumb.png"):
        candidate = folder / name
        try:
            if candidate.is_file() and candidate.stat().st_size > 0:
                return str(candidate)
        except OSError:
            continue
    return ""


def local_image_url(path: str) -> str:
    """
    把本地图片路径转成插件可对外提供的图片地址。

    :param path: 本地文件路径
    :return: 可访问的 URL；为空时返回空串
    """
    if not path:
        return ""
    from urllib.parse import quote

    return f"/api/v1/plugin/SubtitleGapFiller/local_image?path={quote(str(path))}"


def video_poster_path(video: Path) -> List[str]:
    """
    返回本地海报候选路径（MediaServer 常见约定）。

    :param video: 视频路径
    :return: 存在的图片路径列表
    """
    result: List[str] = []
    try:
        folder = video.parent
        stem = video.stem
        for name in ("poster.jpg", "folder.jpg", f"{stem}-poster.jpg", f"{stem}.jpg", "cover.jpg"):
            candidate = folder / name
            if candidate.exists():
                result.append(str(candidate))
    except Exception:
        return result
    return result


class LibraryScanner:
    """遍历媒体库目录，产出“视频 + 是否有中文字幕”的记录。"""

    def _reusable_record(self, video: Path, stat: os.stat_result) -> Optional[Dict[str, Any]]:
        """
        缓存扫描时判断能否直接沿用上次记录。

        条件：文件大小与修改时间未变，且上次是用当前探测版本检查过的。

        :param video: 视频路径
        :param stat: 当前文件状态
        :return: 可复用的记录；不能复用返回 None
        """
        if self._lookup is None:
            return None
        try:
            previous = self._lookup(str(video))
        except Exception:
            return None
        if not isinstance(previous, dict) or not previous.get("path"):
            return None
        if int(previous.get("size") or -1) != int(stat.st_size):
            return None
        if int(previous.get("mtime") or -1) != int(stat.st_mtime):
            return None
        if int(previous.get("probe_version") or 0) < PROBE_VERSION:
            return None
        return previous

    def _cached_probe(self, path: str, stat: os.stat_result) -> Optional[bool]:
        """
        读取上次的内封字幕探测结果（文件未变化时有效）。

        :param path: 视频路径
        :param stat: 当前文件状态
        :return: 上次结果；无缓存或文件已变化返回 None
        """
        if self._lookup is None:
            return None
        try:
            previous = self._lookup(path)
        except Exception:
            return None
        if not isinstance(previous, dict):
            return None
        if int(previous.get("size") or -1) != int(stat.st_size):
            return None
        if int(previous.get("mtime") or -1) != int(stat.st_mtime):
            return None
        # 只信任带探测版本的记录：早期版本没有做内封探测，其 embedded_chinese 恒为 false，
        # 若照搬会把错误结论一直缓存下去
        if int(previous.get("probe_version") or 0) < PROBE_VERSION:
            return None
        value = previous.get("embedded_chinese")
        return bool(value) if isinstance(value, bool) else None

    def _cached_hardsub(self, path: str, stat: os.stat_result) -> Optional[bool]:
        """
        读取本次扫描里已算过的硬字幕结论（文件未变化时有效）。

        硬字幕检测要抽帧 + OCR，比内封探测慢得多，同一次扫描里同一文件
        绝不能重复算；跨次扫描靠记录里的 has_hardsub 复用。

        :param path: 视频路径
        :param stat: 当前文件状态
        :return: 上次结果；无缓存或文件已变化返回 None
        """
        cached = self._hardsub_cache.get(path)
        if cached and cached[0] == int(stat.st_size) and cached[1] == int(stat.st_mtime):
            return bool(cached[2])
        if self._lookup is None:
            return None
        try:
            previous = self._lookup(path)
        except Exception:
            return None
        if not isinstance(previous, dict):
            return None
        if int(previous.get("size") or -1) != int(stat.st_size):
            return None
        if int(previous.get("mtime") or -1) != int(stat.st_mtime):
            return None
        value = previous.get("has_hardsub")
        if isinstance(value, bool):
            # 已有结论（无论有/无）：只扫新入库时直接沿用；全量扫描时，
            # 低于当前探测版本的旧记录视为没扫过，需要重算
            if self._hardsub_new_only:
                return value
            if int(previous.get("probe_version") or 0) < self._probe_version:
                return None
            return value
        # 记录存在但没有硬字幕结论：只扫新入库时视为「已有旧结论」跳过，
        # 真正新入库的文件根本查不到记录，会在上面 return None 并正常检测
        if self._hardsub_new_only:
            return False
        return None

    def _probe_pgs_chinese(self, video: Path, cached_embedded: Optional[bool]) -> tuple:
        """
        对语言未标注的图形字幕轨做 OCR 判定（结果按本次扫描缓存）。

        只在「内封语言标记判不出中文、外挂也没有中字」时才调用，
        每次最多代理解码几秒字幕帧，不会拖垮整库扫描。

        :param video: 视频路径
        :param cached_embedded: 上次的内封探测结论（None 表示需要现算）
        :return: (是否有内封字幕轨, 是否含中文字幕)
        """
        key = str(video)
        if key in self._pgs_cache:
            return self._pgs_cache[key]
        result = (bool(cached_embedded), False)
        try:
            tracks = unlabeled_bitmap_tracks(video)
            if tracks:
                from . import pgs_probe

                for index in tracks[:2]:
                    verdict = pgs_probe.detect_chinese_pgs(
                        video, stream_index=index,
                        root=Path(self._pgs_tess_dir) if self._pgs_tess_dir else None,
                    )
                    if verdict.get("is_chinese"):
                        logger.info(f"字幕补齐：内封图形字幕判定含中文 {video.name}（轨 {index}）")
                        result = (True, True)
                        break
                else:
                    result = (True, False)
        except Exception as err:
            logger.debug(f"字幕补齐：内封图形字幕探测失败 {video.name} {err}")
        self._pgs_cache[key] = result
        return result

    def _store_hardsub(self, path: str, stat: os.stat_result, value: bool) -> None:
        """
        记住本次算出的硬字幕结论。

        :param path: 视频路径
        :param stat: 文件状态
        :param value: 是否含硬字幕中文
        """
        self._hardsub_cache[path] = (int(stat.st_size), int(stat.st_mtime), bool(value))

    def _detect_hardsub(self, video: Path) -> bool:
        """
        抽样判断视频是否带硬字幕中文。

        :param video: 视频路径
        :return: 是否含中文字幕
        """
        try:
            from .hard_subtitle import detect_chinese_hardsub

            result = detect_chinese_hardsub(video, samples=self._hardsub_samples,
                                            min_hits=self._hardsub_min_hits,
                                            root=Path(self._hardsub_dir) if self._hardsub_dir else None)
            if not result.get("available"):
                logger.debug(f"字幕补齐：硬字幕检测不可用 {result.get('reason')}")
                return False
            return bool(result.get("is_chinese"))
        except Exception as err:
            logger.warning(f"字幕补齐：硬字幕检测失败 {video.name} {err}")
            return False

    def __init__(self, *, detector: Any, limits: Optional[ScanLimits] = None, probe_embedded: bool = False,
                 enrich: bool = False, threads: int = 1,
                 lookup: Optional[Callable[[str], Optional[Dict[str, Any]]]] = None,
                 chinese_media_satisfied: bool = True,
                 hardsub_enabled: bool = False, hardsub_samples: int = 60,
                 hardsub_min_hits: int = 3, pgs_ocr: bool = True,
                 hardsub_dir: str = "", pgs_tess_dir: str = "",
                 hardsub_new_only: bool = False, probe_version: int = 0) -> None:
        """
        构造扫描器。

        :param detector: 中文字幕判定器（ChineseDetector）
        :param limits: 扫描限制
        :param probe_embedded: 是否探测内封字幕
        :param lookup: 读取上次扫描记录的函数，用于复用内封字幕探测结果
        :param chinese_media_satisfied: 中文原生影片是否视为已满足
        :param hardsub_enabled: 是否开启硬字幕（烧录字幕）中文检测
        :param hardsub_samples: 硬字幕检测抽样帧数
        :param hardsub_min_hits: 命中多少帧判为含中文字幕
        :param pgs_ocr: 是否对语言未标注的图形字幕轨（PGS 等）做 OCR 判定
        :param hardsub_dir: 硬字幕检测用的 tesseract 安装目录
        :param pgs_tess_dir: 图形字幕 OCR 用的 tesseract 安装目录（可与上者不同）
        :param hardsub_new_only: 只对「从没检测过硬字幕」的新文件做抽帧 OCR
        :param probe_version: 旧记录里低于此版本视为「从未完整探测」，需要检测硬字幕
        """
        self._detector = detector
        self._limits = limits or ScanLimits()
        self._probe_embedded = probe_embedded
        # 上次扫描结果查询：文件大小与修改时间都没变时，直接复用内封字幕探测结论
        self._lookup = lookup
        # 中文原生影片视为已满足（这类片子本来就不需要中文字幕）
        self._chinese_media_satisfied = chinese_media_satisfied
        # 硬字幕检测：默认关闭（要抽帧 + OCR，耗时明显）
        self._hardsub_enabled = hardsub_enabled
        self._hardsub_samples = max(4, int(hardsub_samples or 60))
        self._hardsub_min_hits = max(1, int(hardsub_min_hits or 3))
        # 硬字幕检测结果缓存：{路径: (大小, mtime, 是否含中字)}
        self._hardsub_cache: Dict[str, tuple] = {}
        # 内封图形字幕（PGS 等，语言未标注）OCR 结果缓存：{路径: (是否有内封轨, 是否含中字)}
        self._pgs_cache: Dict[str, tuple] = {}
        # 是否对无语言标记的图形字幕轨做 OCR 判定。
        # 只取决于「内封探测开着」+「自己的开关」：它是内封判定的延伸，
        # 与硬字幕检测是两个独立功能，互相启用与否都不应该影响对方
        self._pgs_ocr_enabled = bool(pgs_ocr) and probe_embedded
        # 两个功能可以各装一份 tesseract，目录分开记录
        self._hardsub_dir = str(hardsub_dir or "").strip()
        # 只扫新入库：记录里已有 has_hardsub 结论的（文件没变）跳过，不再抽帧
        self._hardsub_new_only = bool(hardsub_new_only)
        # 旧记录判定用：低于该探测版本视为「没做过硬字幕检测」
        self._probe_version = int(probe_version or PROBE_VERSION)
        self._pgs_tess_dir = str(pgs_tess_dir or hardsub_dir or "").strip()
        # 本次扫描的根目录，用于按扫描目录归类（scan() 开始时写入）
        self._scan_roots: List[str] = []
        # 扫描阶段默认不查 TMDB（几千个文件会拖慢），海报在媒体库页按媒体聚合时再补
        self._enrich = enrich
        # 并发探测内封字幕 / 读字幕文件；探测以 ffprobe 子进程为主，多线程收益明显
        self._threads = max(1, int(threads or 1))

    def scan(self, roots: Iterable[str], *, progress: Optional[Callable[[int, int], None]] = None,
             movie_roots: Optional[Iterable[str]] = None,
             series_roots: Optional[Iterable[str]] = None,
             should_stop: Optional[Callable[[], bool]] = None,
             on_record: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]:
        """
        扫描全部根目录。

        :param roots: 目录列表
        :param progress: 进度回调 (已扫描, 总数)
        :param movie_roots: 电影目录（这些目录下即使文件名带集号也按电影处理）
        :param series_roots: 剧集目录（这些目录下即使没有季集标记也按剧集处理）
        :return: 含 records / scanned / skipped 的统计
        """
        movie_set = [str(item).rstrip("/") for item in (movie_roots or []) if str(item).strip()]
        series_set = [str(item).rstrip("/") for item in (series_roots or []) if str(item).strip()]
        # 分类按扫描目录归类：把本次扫描的目录记下来，inspect() 取分类时据此判断层级
        self._scan_roots = [str(item).rstrip("/") for item in roots if str(item).strip()]
        videos: List[Path] = []
        # 先回报一次 0/0，让界面知道已进入扫描（遍历大目录本身可能要几十秒）
        if progress is not None:
            progress(0, 0)
        for root in roots:
            if not root:
                continue
            path = Path(root)
            if path.is_file() and path.suffix.lower() in self._limits.video_exts:
                videos.append(path)
            elif path.is_dir():
                videos.extend(self._iter_videos(path))
        def kind_of(video: Path) -> str:
            """按目录归属判断电影/剧集。"""
            video_text = video.as_posix()
            if any(video_text.startswith(item + "/") for item in series_set):
                return "tv"
            if any(video_text.startswith(item + "/") for item in movie_set):
                return "movie"
            return ""

        records: List[Dict[str, Any]] = []
        skipped = 0
        total = len(videos)
        # 文件数已知，立即把总数推给界面，进度条从这一刻起才有分母
        if progress is not None:
            progress(0, total)
        if self._threads <= 1 or total <= 1:
            for index, video in enumerate(videos, start=1):
                if should_stop is not None and should_stop():
                    break
                record = self.inspect(video, kind_hint=kind_of(video))
                if record is None:
                    skipped += 1
                else:
                    records.append(record)
                    # 立刻把结果交给调用方：缺口可立即入队，不必等全部扫完
                    if on_record is not None:
                        try:
                            on_record(record)
                        except Exception as err:
                            logger.debug(f"字幕补齐：记录回调失败 {err}")
                if progress is not None and (index % 5 == 0 or index == total):
                    progress(index, total)
        else:
            with ThreadPoolExecutor(max_workers=self._threads) as pool:
                futures = {pool.submit(self.inspect, video, kind_of(video)): video for video in videos}
                done = 0
                for future in as_completed(futures):
                    done += 1
                    if should_stop is not None and should_stop():
                        pool.shutdown(wait=False, cancel_futures=True)
                        break
                    try:
                        record = future.result()
                    except Exception as err:
                        logger.debug(f"字幕补齐：检查失败 {futures[future]} {err}")
                        record = None
                    if record is None:
                        skipped += 1
                    else:
                        records.append(record)
                        # 与单线程一致：每完成一个立即回调，缺口可马上入队
                        if on_record is not None:
                            try:
                                on_record(record)
                            except Exception as err:
                                logger.debug(f"字幕补齐：记录回调失败 {err}")
                    if progress is not None and (done % 5 == 0 or done == total):
                        progress(done, total)
        records.sort(key=lambda item: str(item.get("path") or ""))
        return {"records": records, "scanned": len(records), "skipped": skipped,
                "stopped": bool(should_stop is not None and should_stop())}

    def _iter_videos(self, root: Path) -> List[Path]:
        """
        枚举视频文件，跳过原盘结构与无关目录。

        :param root: 根目录
        :return: 视频路径列表
        """
        results: List[Path] = []
        root = root.resolve()
        stack: List[tuple] = [(root, 0)]
        while stack:
            current, depth = stack.pop()
            try:
                entries = list(current.iterdir())
            except OSError:
                continue
            for entry in entries:
                try:
                    if entry.is_dir():
                        if depth + 1 > self._limits.max_depth:
                            continue
                        if entry.name.lower() in self._limits.skip_dir_names:
                            continue
                        if self._is_excluded(entry):
                            # 命中排除目录：连同其子目录整体跳过
                            continue
                        stack.append((entry, depth + 1))
                        continue
                    if entry.suffix.lower() not in self._limits.video_exts:
                        continue
                    lowered = entry.name.lower()
                    if any(marker in lowered for marker in self._limits.skip_file_markers):
                        continue
                    results.append(entry)
                except OSError:
                    continue
        return results

    def _is_excluded(self, path: Path) -> bool:
        """
        判断路径是否落在排除目录内（含子目录）。

        :param path: 待判断的路径
        :return: 命中排除规则时返回 True
        """
        excludes = getattr(self._limits, "exclude_paths", None) or []
        if not excludes:
            return False
        text = path.as_posix().rstrip("/")
        for item in excludes:
            if text == item or text.startswith(item + "/"):
                return True
        return False
        results.sort()
        return results

    def inspect(self, video: Path, kind_hint: str = "") -> Optional[Dict[str, Any]]:
        """
        检查单个视频是否缺中文字幕。

        :param video: 视频路径
        :param kind_hint: 目录给出的类型提示，tv 表示来自剧集目录，movie 表示来自电影目录
        :return: 记录字典；文件不可读或需要跳过时返回 None
        """
        try:
            stat = video.stat()
        except OSError:
            return None
        if self._limits.recent_skip_days:
            age_days = (datetime.now().timestamp() - stat.st_mtime) / 86400
            if age_days < self._limits.recent_skip_days:
                return None

        # 缓存扫描：文件大小与修改时间都没变、且上次用完整探测逻辑检查过，直接沿用旧记录，
        # 连外挂字幕扫描与 ffprobe 都省掉（全盘扫描不会走到这里，因为 lookup 为 None）
        if self._lookup is not None and self._probe_embedded:
            previous = self._reusable_record(video, stat)
            if previous is not None:
                # 旧记录可能没有 kind（早期版本），这里按当前目录归属补齐，
                # 否则 Specials（第 0 季）会被当成电影
                if kind_hint and previous.get("kind") != kind_hint:
                    previous = {**previous, "kind": kind_hint}
                return previous

        subs = self._matched_subtitles(video)
        has_chinese = False
        chinese_source = ""
        for sub in subs:
            if sub["name_chinese"]:
                has_chinese = True
                chinese_source = "文件名"
                break
            if not sub.get("is_text"):
                continue
            try:
                verdict = self._detector.classify(sub["path"].read_bytes())
            except OSError:
                continue
            if verdict.get("is_chinese"):
                has_chinese = True
                chinese_source = "内容检测"
                break

        embedded = False
        # 内封字幕探测与外挂字幕无关：无论有没有外挂中字都要探测，
        # 这样“既有外挂中字又有内封轨”的文件两者都能被记录。
        # 探测结果按「路径 + 大小 + 修改时间」缓存：三者都没变就直接复用上次结论，
        # 避免每次全量重扫都为同一个文件重复启动 ffprobe。
        if self._probe_embedded:
            cached = self._cached_probe(str(video), stat)
            embedded = cached if cached is not None else probe_embedded_chinese(video)
            if embedded and not has_chinese:
                has_chinese = True
                chinese_source = "内封字幕"
            elif not has_chinese and self._pgs_ocr_enabled:
                # 语言标记是 und 的图形字幕轨（PGS 等）：只读标记判不出来，
                # 解码画面 OCR 一次再定性，避免把「有中字」的片子当成缺口反复下载
                scanned_embedded, pgs_hit = self._probe_pgs_chinese(video, cached)
                embedded = embedded or scanned_embedded
                if pgs_hit and not has_chinese:
                    has_chinese = True
                    chinese_source = "内封图形字幕"

        # 硬字幕（烧录字幕）检测：抽帧 OCR 很贵（单个视频约 1 分钟），所以
        # 只要已经有中文字幕（外挂或内封轨道）就不再抽帧——这种片子本来就不算缺口，
        # 画面里有没有烧录中字不影响结论。
        # 只有「外挂和内封都没有中字」时，硬字幕结论才会改变判定，才值得检测。
        hardsub = False
        if self._hardsub_enabled and not has_chinese:
            cached_hard = self._cached_hardsub(str(video), stat)
            if cached_hard is not None:
                hardsub = cached_hard
            else:
                hardsub = self._detect_hardsub(video)
                self._store_hardsub(str(video), stat, hardsub)
            if hardsub:
                has_chinese = True
                chinese_source = "硬字幕"

        meta = read_nfo_meta(video)
        season, episode = self._season_episode(video)
        if kind_hint == "tv":
            # 剧集目录下一律按剧集归类，季集缺失时也至少标记为第 1 季的某集
            # 例外：Specials 特别篇目录保留第 0 季，不能被提升成第 1 季
            in_specials = bool(_SPECIALS_DIR.search(video.as_posix()))
            if not season and not in_specials:
                season = 1
            if not episode:
                episode = 0
        elif kind_hint == "movie":
            season, episode = 0, 0
        title = self._title_of(video)
        chinese_media = _is_chinese_media(meta, f"{title} {video.parent.name}")
        # 中文原生影片本身不需要中文字幕；开启此开关时直接算作已满足，
        # 否则会被当成缺口去下载外挂字幕，白白消耗配额
        if chinese_media and self._chinese_media_satisfied and not has_chinese:
            has_chinese = True
            chinese_source = "中文原生"
        return {
            "path": str(video),
            "name": video.name,
            "category": self._category_of(video, self._scan_roots),
            # 目录归属（movie/tv）：用来区分电影与剧集，避免把 Specials（第 0 季）当成电影
            "kind": kind_hint or "",
            "title": title or video.stem,
            "folder": video.parent.name,
            # 年份优先取目录名（片名 (年份)），文件名只在目录没有年份时兜底：
            # 文件名里的 1080p/2160p 之类数字会被误当成上映年份，
            # 导致同一部片的原盘与重封装被判成两部不同电影
            "year": self._year_of_strict(video) or meta.get("year") or self._year_of(video),
            "season": meta.get("season") or season,
            "episode": meta.get("episode") or episode,
            "imdb_id": meta.get("imdb_id", ""),
            "tmdb_id": meta.get("tmdb_id", ""),
            "original_language": meta.get("original_language", ""),
            "chinese_media": chinese_media,
            "keywords": " ".join(self._keyword_pool(video, title)),
            "ext_subs": len(subs),
            "sub_names": [sub["path"].name for sub in subs][:10],
            # 有外挂字幕、但一条中文都没有：这类缺口用「非中缺」展示，可直接交给 AI 翻译
            "non_chinese_subs": bool(subs) and not any(
                sub.get("name_chinese") for sub in subs
            ) and chinese_source not in {"内容检测"},
            "has_chinese": has_chinese,
            "chinese_source": chinese_source,
            "embedded_chinese": embedded,
            # 硬字幕检测结论：缓存用，也让界面能看出「中字来自画面」
            "has_hardsub": hardsub,
            # 分卷序号：一部电影被切成 CD1/CD2 时各自记一条，用于统计与补齐时合并处理
            "part": self._part_of(video),
            "probe_version": PROBE_VERSION,
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "size": stat.st_size,
            "mtime": int(stat.st_mtime),
            "attempts": 0,
            "last_attempt": "",
            "last_result": "",
        }
        return enrich_artwork(record) if self._enrich else record

    def _matched_subtitles(self, video: Path) -> List[Dict[str, Any]]:
        """
        找同目录下属于该视频的外挂字幕。

        :param video: 视频路径
        :return: 字幕信息列表
        """
        result: List[Dict[str, Any]] = []
        for path in matching_subtitles(video, sorted(SUBTITLE_EXTS)):
            rest = path.name.lower()[len(video.stem.lower()):]
            result.append({
                "path": path,
                "name_chinese": any(marker in rest for marker in (
                    "chs", "chi", "zho", "zh-cn", "zh_cn", "zh-hans", "简", "简中", "简体",
                    "cht", "zh-tw", "zh_tw", "zh-hant", "繁", "繁中", "繁體", "中字", "中文",
                )),
                "is_text": path.suffix.lower() in {".srt", ".ass", ".ssa", ".vtt"},
            })
        return result

    @staticmethod
    def _category_of(video: Path, roots: Optional[Sequence[str]] = None) -> str:
        """
        取分类：优先按用户在「扫描目录」里配置的那一级归类。

        例如扫描目录是 /Video/Hard link-1/纪录片剧集，
        则其下所有影片的分类都是「纪录片剧集」，而不是各自的片名目录。
        未命中任何扫描目录时才退回「上一级目录名」。

        :param video: 视频路径
        :param roots: 扫描目录列表
        :return: 分类名
        """
        target = video.as_posix()
        matched = ""
        for root in roots or []:
            text = str(root or "").rstrip("/")
            if not text:
                continue
            # 命中更深的扫描目录优先：嵌套目录时以最具体的那个为准
            if target == text or target.startswith(text + "/"):
                if len(text) > len(matched):
                    matched = text
        if matched:
            return Path(matched).name
        parts = video.parent.parts
        if len(parts) >= 2:
            return parts[-2]
        return parts[-1] if parts else ""

    @staticmethod
    def _part_of(video: Path) -> int:
        """
        取分卷序号（CD1 / Disc2 等）。

        一部电影被切成多段时，每段的字幕通常是同一份，
        统计与补齐都要按「部」而不是按文件来处理。

        :param video: 视频路径
        :return: 分卷序号；不是分卷返回 0
        """
        match = _PART_MARKER.search(video.stem)
        if not match:
            return 0
        try:
            return int(match.group(1))
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _title_of(video: Path) -> str:
        """
        从目录名或文件名提取标题。

        :param video: 视频路径
        :return: 标题
        """
        folder = video.parent.name
        if _YEAR.search(folder):
            return _YEAR.sub("", folder).strip()
        stem = video.stem
        if _SEASON_EPISODE.search(stem):
            return _SEASON_EPISODE.split(stem)[0].strip(" -_.")
        return _YEAR.sub("", stem).strip(" -_.")

    @staticmethod
    def _year_of(video: Path) -> str:
        """
        从目录名或文件名提取年份。

        :param video: 视频路径
        :return: 年份字符串
        """
        for text in (video.parent.name, video.stem):
            found = _YEAR.search(text)
            if found:
                return found.group(1)
        return ""

    @staticmethod
    def _year_of_strict(video: Path) -> str:
        """
        只从目录名提取年份（库结构为「片名 (年份)/」）。

        文件名里的数字容易误判：`xxx 1080p PCM.iso` 会被当成 1961 年，
        导致同一部片的两个封装被判成两部不同电影。

        :param video: 视频路径
        :return: 年份字符串；目录名没有年份返回空串
        """
        found = _YEAR.search(video.parent.name)
        return found.group(1) if found else ""

    @staticmethod
    def _season_episode(video: Path) -> Tuple[int, int]:
        """
        提取季集信息。

        :param video: 视频路径
        :return: (season, episode)
        """
        found = _SEASON_EPISODE.search(video.stem)
        if found:
            season, episode = int(found.group(1)), int(found.group(2))
            # S00Exx 是特别篇（Specials），必须保留第 0 季，不能走下面的季号兜底，
            # 否则会被目录名或其它季号覆盖，导致特别篇混进正片季里
            if season == 0:
                return 0, episode
            return season, episode
        # 文件名带单集编号（S01E01 / 1x01）但没匹配到标准写法时，按目录名里的季号兜底，
        # 否则这类剧集会被当成电影，媒体库里“剧集”永远是空的
        episode_only = _EPISODE_ONLY.search(video.stem)
        if episode_only:
            season_match = _SEASON_DIR.search(video.as_posix())
            season_text = (season_match.group(1) or season_match.group(2)) if season_match else ""
            return (int(season_text) if season_text else 1), int(episode_only.group(1))
        season_match = _SEASON_DIR.search(video.as_posix())
        if season_match:
            season_text = season_match.group(1) or season_match.group(2)
            if season_text:
                return int(season_text), 0
        # 路径里的 Specials / 特别篇 目录：没有季集标记时归为第 0 季
        if _SPECIALS_DIR.search(video.as_posix()):
            return 0, 0
        return 0, 0

    @staticmethod
    def _keyword_pool(video: Path, title: str) -> List[str]:
        """
        生成字幕匹配关键词池：优先 TMDB 英文名，其次文件名里的英文片段。

        同目录下的多个视频（同一部剧的若干集）共用一次 TMDB 查询结果：
        逐个视频查询会让几百集的合集变成几百次网络请求，是扫描的主要瓶颈。

        :param video: 视频路径
        :param title: 目录标题
        :return: 关键词列表
        """
        english = ""
        meta = read_nfo_meta(video)
        if meta.get("imdb_id"):
            # 有 IMDb 的片子交给 subtitle_best/OpenSubtitles 精确查询，关键词仍按标题生成
            pass
        try:
            from app.schemas.types import MediaType

            mtype = MediaType.TV if _SEASON_EPISODE.search(video.stem) or "Season" in video.as_posix() else MediaType.MOVIE
            english = _tmdb_english_cached(title or video.parent.name, mtype, meta.get("year") or "")
        except Exception:
            english = ""
        if not english:
            try:
                from app.domain.metainfo import MetaInfo

                english = str(MetaInfo(title=video.name).en_name or "")
            except Exception:
                english = ""
        if english:
            return [part for part in re.split(r"[\s:_\-\.]+", english) if len(part) > 1][:8]
        return re.findall(r"[A-Za-z][A-Za-z0-9']{1,}", f"{title} {video.parent.name}")[:6]


class ScanStore:
    """扫描记录与下载队列的持久化。"""

    def __init__(self, data_dir: Path) -> None:
        """
        构造存储器。

        :param data_dir: 插件数据目录
        """
        self._file = data_dir / "state.json"
        self._lock = threading.RLock()
        self._records: Dict[str, Dict[str, Any]] = {}
        self._queue: List[Dict[str, Any]] = []
        # 状态文件是否读取失败过：为 True 时禁止回写，避免用空状态覆盖原记录
        self._load_failed = False
        self._load_failed_logged = False
        self._history: List[Dict[str, Any]] = []
        self._progress: Dict[str, Any] = {}
        self._meta: Dict[str, Any] = {}
        # 记录版本号：记录内容每次变更 +1，供上层缓存（如媒体库聚合结果）判断是否需要重建
        self._revision = 0
        # 记录快照：列表与单条记录结构不变，只有字幕状态字段会变，
        # 因此列表本身可共享、单条记录只在改动时复制，读接口无需深拷贝 1.5 万条字典。
        # 外层字典只在增删/替换记录时整体替换，读取时无需加锁：
        # 单条记录一旦放进快照就不再原地修改（改动走 _mutate 生成新对象）
        self._snapshot_records: Dict[str, Dict[str, Any]] = {}
        self._snapshot_list: List[Dict[str, Any]] = []
        self.load()

    @property
    def revision(self) -> int:
        """
        记录版本号：记录内容每次变更都会 +1。

        :return: 版本号
        """
        return self._revision

    def _refresh_snapshot(self) -> None:
        """按当前记录重建读取用快照（列表共享，单条记录不复制）。调用方需持有锁。"""
        self._snapshot_records = dict(self._records)
        self._snapshot_list = list(self._records.values())
        self._revision += 1

    def _mutate(self, path: str, changes: Dict[str, Any]) -> bool:
        """
        修改单条记录的指定字段，其他调用方手里的旧快照保持不变。

        记录字典一旦写进快照就视为只读：改动时复制一份再替换，
        这样读接口可以直接使用快照，不必每次都深拷贝所有记录。

        :param path: 视频路径
        :param changes: 字段改动
        :return: 是否真的改到了记录
        """
        with self._lock:
            current = self._records.get(path)
            if current is None:
                return False
            updated = dict(current)
            updated.update(changes)
            self._records[path] = updated
            snapshot = dict(self._snapshot_records)
            snapshot[path] = updated
            self._snapshot_records = snapshot
            self._snapshot_list = list(self._records.values())
            self._revision += 1
            return True

    def load(self) -> None:
        """读取磁盘状态。"""
        try:
            if self._file.exists():
                payload = json.loads(self._file.read_text(encoding="utf-8"))
                self._records = dict(payload.get("records") or {})
                self._queue = list(payload.get("queue") or [])
                self._history = list(payload.get("history") or [])
                self._meta = dict(payload.get("meta") or {})
                self._progress = dict(payload.get("progress") or {})
                # 旧版队列项没有状态/优先级字段：就地补齐，否则界面全是空白、
                # 下载线程也认不出哪些该处理
                self._migrate_queue()
                self._refresh_snapshot()
        except Exception as err:
            logger.warning(f"字幕补齐：读取状态失败 {err}")
            # 读坏了绝不能静默用空状态覆盖：先把原文件留档，再禁止本次覆盖写入，
            # 否则一次读取失败就会把整库扫描记录抹掉（只能重扫恢复）
            self._load_failed = True
            try:
                broken = self._file.with_suffix(f".broken-{datetime.now().strftime('%Y%m%d%H%M%S')}.json")
                self._file.rename(broken)
                logger.warning(f"字幕补齐：已把无法解析的状态文件留档为 {broken.name}，本次不回写状态")
            except OSError as rename_err:
                logger.warning(f"字幕补齐：留档状态文件失败 {rename_err}")
            self._records = {}
            self._queue = []
            self._history = []
            self._refresh_snapshot()

    def _migrate_queue(self) -> None:
        """
        补齐旧版队列项缺失的字段（状态、优先级、时间、日志）。

        旧数据只有 path/title/added_at，直接沿用会让状态列显示空白、
        下载线程取不到“等待下载”的任务。
        """
        changed = False
        for task in self._queue:
            if not isinstance(task, dict):
                continue
            if not task.get("status"):
                task["status"] = QUEUE_STATUS_WAITING
                changed = True
            if task.get("priority") is None:
                task["priority"] = QUEUE_PRIORITY_DEFAULT
                changed = True
            if not task.get("created_at"):
                task["created_at"] = str(task.get("added_at") or "")
                changed = True
            if not task.get("updated_at"):
                task["updated_at"] = task.get("created_at") or ""
                changed = True
            if task.get("logs") is None:
                task["logs"] = []
                changed = True
            if task.get("errors") is None:
                task["errors"] = []
                changed = True
        if changed:
            logger.info(f"字幕补齐：已为 {len(self._queue)} 条旧队列项补齐状态字段")
            # 迁移结果要落盘，否则下次启动仍是旧格式，界面继续显示空白
            self.save()

    def reset_running(self) -> int:
        """
        把残留的「下载中」任务重置为「等待下载」。

        补齐是同步阻塞执行的：插件重载、进程重启或线程异常退出时，
        正在处理的任务会永远停在 running，而取任务只看 waiting，
        结果就是这条任务既不动也不消失。启动时必须清一次。

        :return: 被重置的任务数
        """
        reset = 0
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            for task in self._queue:
                if str(task.get("status") or "") != QUEUE_STATUS_RUNNING:
                    continue
                task["status"] = QUEUE_STATUS_WAITING
                task["updated_at"] = now
                logs = list(task.get("logs") or [])
                logs.append({
                    "at": now.replace("T", " "),
                    "level": "WARN",
                    "message": "上次处理被中断，状态已重置为等待下载",
                })
                task["logs"] = logs[-QUEUE_LOG_LIMIT:]
                reset += 1
        return reset

    def save(self) -> None:
        """写回磁盘（原子替换）。"""
        if self._load_failed:
            # 上次读取失败过：本次内存里是空/不完整状态，写回去会抹掉历史记录
            if not self._load_failed_logged:
                logger.warning("字幕补齐：状态文件曾读取失败，已跳过本次回写以免覆盖原有记录")
                self._load_failed_logged = True
            return
        with self._lock:
            payload = {
                "records": self._records,
                "queue": self._queue[-500:],
                "history": self._history[-300:],
                "meta": self._meta,
                "progress": self._progress,
            }
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._file)
        except Exception as err:
            logger.warning(f"字幕补齐：保存状态失败 {err}")

    def upsert(self, record: Dict[str, Any], *, keep_progress: bool = True) -> None:
        """
        写入/更新一条扫描记录。

        扫描结果不应覆盖「补齐进度」（重试次数、最近尝试时间与结果）——
        否则每次重扫都会把 attempts 清零，失败次数无法累计。
        但补齐流程自己回写进度时必须能覆盖，因此用 keep_progress 区分。

        :param record: 扫描记录
        :param keep_progress: True 保留库中已有的补齐进度（扫描用）；
                              False 使用 record 里的值（补齐结果回写用）
        """
        path = str(record.get("path") or "")
        if not path:
            return
        with self._lock:
            old = self._records.get(path) or {}
            merged = {**old, **record}
            if keep_progress:
                merged["attempts"] = int(old.get("attempts") or 0)
                merged["last_attempt"] = old.get("last_attempt", "")
                merged["last_result"] = old.get("last_result", "")
            self._records[path] = merged
            snapshot = dict(self._snapshot_records)
            snapshot[path] = merged
            self._snapshot_records = snapshot
            self._snapshot_list = list(self._records.values())
            self._revision += 1

    def record(self, path: str) -> Optional[Dict[str, Any]]:
        """
        读取单条记录。

        :param path: 视频路径
        :return: 记录
        """
        # 快照里的记录不会被原地修改，直接返回即可（不持锁、不复制）
        return self._snapshot_records.get(path)

    def records(self) -> List[Dict[str, Any]]:
        """
        全部记录。

        :return: 记录列表
        """
        # 快照列表中的记录同样不被原地修改，返回副本列表即可（不持锁、不深拷贝）
        return list(self._snapshot_list)

    def prune_missing(self) -> int:
        """
        删除文件已不存在的记录（原盘转封装后 .iso 被删、片源被移动等）。

        :return: 删除条数
        """
        with self._lock:
            gone = [path for path in self._records if not Path(path).is_file()]
            for path in gone:
                self._records.pop(path, None)
            if gone:
                gone_set = set(gone)
                self._queue = [item for item in self._queue
                               if str(item.get("path") or "") not in gone_set]
                self._refresh_snapshot()
            return len(gone)

    def gaps(self) -> List[Dict[str, Any]]:
        """
        仍缺中文字幕的记录。

        :return: 记录列表
        """
        return [item for item in self._snapshot_list if not item.get("has_chinese")]

    def update_progress(self, **kwargs: Any) -> None:
        """
        更新进度信息。

        :param kwargs: 进度字段
        """
        with self._lock:
            self._progress.update(kwargs)

    def progress(self) -> Dict[str, Any]:
        """
        读取进度。

        :return: 进度字典
        """
        with self._lock:
            return dict(self._progress)

    def meta(self, key: Optional[str] = None, value: Any = None) -> Any:
        """
        读写元信息（最近扫描/补齐时间等）。

        :param key: 字段名；为 None 时返回全部
        :param value: 要写入的值
        :return: 读取结果
        """
        with self._lock:
            if key is None:
                return dict(self._meta)
            if value is not None:
                self._meta[key] = value
                return value
            return self._meta.get(key)

    def enqueue(self, item: Dict[str, Any]) -> None:
        """
        加入下载队列（同路径不重复入队，并有总长度上限）。

        :param item: 队列项
        """
        with self._lock:
            path = str(item.get("path") or "")
            if path:
                for existing in self._queue:
                    if str(existing.get("path") or "") != path:
                        continue
                    # 已在队列：保留用户设置的状态/优先级/忽略标记，只补充新字段
                    for key, value in item.items():
                        existing.setdefault(key, value)
                    # 已忽略的任务被重新入队（用户手动恢复或重新发现缺口）：
                    # 优先级回到默认值，否则会带着沉底的 9 一直排不上
                    if existing.get("ignored") and str(item.get("status") or "") == QUEUE_STATUS_WAITING:
                        existing["ignored"] = False
                        existing["status"] = QUEUE_STATUS_WAITING
                        existing["priority"] = QUEUE_PRIORITY_DEFAULT
                        existing["retry_exhausted"] = False
                    return
            task = {
                "status": QUEUE_STATUS_WAITING,
                "priority": QUEUE_PRIORITY_DEFAULT,
                "priority_manual": False,
                "ignored": False,
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": datetime.now().isoformat(timespec="seconds"),
                "errors": [],
                "logs": [],
                "downloads": 0,
                **item,
            }
            # 用户手动设置过的状态/优先级优先于默认值
            task.setdefault("created_at", datetime.now().isoformat(timespec="seconds"))
            self._queue.append(task)
            # 上限 500：扫描一次可能发现上万个缺口，全塞进来会让队列与状态文件无限膨胀
            if len(self._queue) > 500:
                self._queue = self._trim_queue(500)

    def recategorize(self, roots: Sequence[str],
                     series_roots: Optional[Sequence[str]] = None) -> int:
        """
        按扫描目录重算已有记录的分类，并补齐目录归属 kind。

        旧版本把分类错取成了「片名目录」，也没有记录 kind；
        这里一次性纠正，不需要重新扫描媒体库。

        :param roots: 当前扫描目录列表
        :param series_roots: 剧集目录列表，用于补 kind
        :return: 有变化的条数
        """
        wanted = [str(item).rstrip("/") for item in (roots or []) if str(item).strip()]
        if not wanted:
            return 0
        series_set = [str(item).rstrip("/") for item in (series_roots or []) if str(item).strip()]
        changed = 0
        with self._lock:
            for record in self._records.values():
                path = str(record.get("path") or "")
                if not path:
                    continue
                changes: Dict[str, Any] = {}
                category = LibraryScanner._category_of(Path(path), wanted)
                if category and record.get("category") != category:
                    changes["category"] = category
                    changed += 1
                # 补齐 kind：剧集目录下的记 tv，其余记 movie
                if not record.get("kind") and series_set:
                    kind = "tv" if any(path.startswith(item + "/") for item in series_set) else "movie"
                    changes["kind"] = kind
                    changed += 1
                if changes:
                    self._mutate(path, changes)
        return changed

    def _trim_queue(self, limit: int) -> List[Dict[str, Any]]:
        """
        裁剪队列到上限，优先丢弃最早的已完成/失败记录，尽量保留待下载任务。

        :param limit: 保留条数
        :return: 裁剪后的队列
        """
        if len(self._queue) <= limit:
            return self._queue
        finished = [
            index for index, task in enumerate(self._queue)
            if str(task.get("status") or QUEUE_STATUS_WAITING) in {
                QUEUE_STATUS_DONE, QUEUE_STATUS_FAILED, QUEUE_STATUS_IGNORED
            }
        ]
        drop = set(finished[: max(0, len(self._queue) - limit)])
        return [task for index, task in enumerate(self._queue) if index not in drop][-limit:]

    def dedupe_queue(self) -> int:
        """
        按路径去重队列，保留最早入队的那条（先到先补）。

        多次扫描会把同一批文件反复入队，历史数据里也会残留重复项。

        :return: 移除条数
        """
        with self._lock:
            seen: set = set()
            kept: List[Dict[str, Any]] = []
            for item in self._queue:
                path = str(item.get("path") or "")
                if not path or path in seen:
                    continue
                seen.add(path)
                kept.append(item)
            removed = len(self._queue) - len(kept)
            self._queue = kept
            return removed

    def queue(self) -> List[Dict[str, Any]]:
        """
        当前队列。

        :return: 队列列表
        """
        with self._lock:
            return list(self._queue)

    def dequeue(self) -> Optional[Dict[str, Any]]:
        """
        取出下一个“等待下载”任务（按优先级，数字小的先处理）。

        任务不再从队列中删除：完成后状态改为「已完成」/「失败」并继续留在队列里，
        这样界面上的“队列”能看到完整结果，而不是执行完就消失。

        :return: 队列项；没有可处理任务时返回 None
        """
        with self._lock:
            best_index = -1
            best_priority = QUEUE_PRIORITY_MAX + 1
            for index, task in enumerate(self._queue):
                if str(task.get("status") or QUEUE_STATUS_WAITING) != QUEUE_STATUS_WAITING:
                    continue
                if task.get("ignored"):
                    continue
                priority = int(task.get("priority", QUEUE_PRIORITY_DEFAULT))
                if priority < best_priority:
                    best_priority = priority
                    best_index = index
            if best_index < 0:
                return None
            return dict(self._queue[best_index])

    def pending_count(self) -> int:
        """
        仍处于“等待下载”的任务数（下载线程据此判断是否收工）。

        :return: 待处理数量
        """
        with self._lock:
            return sum(
                1 for task in self._queue
                if str(task.get("status") or QUEUE_STATUS_WAITING) == QUEUE_STATUS_WAITING
                and not task.get("ignored")
            )

    def queue_size(self) -> int:
        """
        队列长度。

        :return: 待下载任务数
        """
        with self._lock:
            return len(self._queue)

    def replace_queue(self, queue: List[Dict[str, Any]]) -> None:
        """
        整体替换队列（用于状态迁移）。

        :param queue: 新队列
        """
        with self._lock:
            self._queue = list(queue)
            self.save()

    def update_task(self, path: str, **fields: Any) -> bool:
        """
        更新单个队列任务。

        :param path: 视频路径
        :param fields: 要更新的字段
        :return: 找到并更新返回 True
        """
        with self._lock:
            for task in self._queue:
                if str(task.get("path") or "") != path:
                    continue
                task.update(fields)
                task["updated_at"] = datetime.now().isoformat(timespec="seconds")
                return True
            return False

    def append_task_log(self, path: str, message: str, *, level: str = "INFO") -> None:
        """
        给队列任务追加一条执行日志。

        :param path: 视频路径
        :param message: 日志内容
        :param level: 级别
        """
        entry = {
            "at": datetime.now().isoformat(timespec="seconds").replace("T", " "),
            "level": level,
            "message": str(message)[:500],
        }
        with self._lock:
            for task in self._queue:
                if str(task.get("path") or "") != path:
                    continue
                logs = list(task.get("logs") or [])
                logs.append(entry)
                task["logs"] = logs[-QUEUE_LOG_LIMIT:]
                task["updated_at"] = entry["at"]
                return

    def task(self, path: str) -> Optional[Dict[str, Any]]:
        """
        读取单个队列任务。

        :param path: 视频路径
        :return: 任务；不在队列时返回 None
        """
        with self._lock:
            for task in self._queue:
                if str(task.get("path") or "") == path:
                    return dict(task)
            return None

    def move_task(self, path: str, delta: int) -> bool:
        """
        提升或降低队列任务优先级。

        :param path: 视频路径
        :param delta: -1 提升（数字变小）、+1 降低
        :return: 是否修改成功
        """
        with self._lock:
            for task in self._queue:
                if str(task.get("path") or "") != path:
                    continue
                current = int(task.get("priority", QUEUE_PRIORITY_DEFAULT))
                target = max(QUEUE_PRIORITY_MIN, min(QUEUE_PRIORITY_MAX, current + delta))
                task["priority"] = target
                task["priority_manual"] = True
                task["updated_at"] = datetime.now().isoformat(timespec="seconds")
                return target != current
            return False

    def set_status(self, paths: Sequence[str], status: str) -> int:
        """
        批量修改任务状态（含“忽略”）。

        :param paths: 视频路径列表
        :param status: 目标状态
        :return: 实际修改条数
        """
        if status not in QUEUE_STATUS_ALL:
            return 0
        wanted = {str(path) for path in paths if str(path).strip()}
        changed = 0
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            for task in self._queue:
                if str(task.get("path") or "") not in wanted:
                    continue
                was_ignored = bool(task.get("ignored")) or str(task.get("status") or "") == QUEUE_STATUS_IGNORED
                task["status"] = status
                task["ignored"] = status == QUEUE_STATUS_IGNORED
                # 从「忽略」恢复为「等待下载」时优先级回到默认值，
                # 否则它会带着当初被压到底部的优先级静默排在最后
                if was_ignored and status == QUEUE_STATUS_WAITING:
                    task["priority"] = QUEUE_PRIORITY_DEFAULT
                    task["retry_exhausted"] = False
                if status == QUEUE_STATUS_IGNORED:
                    task["retry_exhausted"] = False
                task["updated_at"] = now
                changed += 1
        return changed

    def requeue(self, paths: Sequence[str]) -> int:
        """
        把失败任务重新排队：状态改回等待下载，并清空上次尝试时间。

        清空 last_attempt 是为了绕过「同一视频重试间隔」的限制，
        否则手动重试也会被 12 小时的间隔挡掉。

        :param paths: 视频路径列表
        :return: 实际重新排队的条数
        """
        wanted = {str(path) for path in paths if str(path).strip()}
        if not wanted:
            return 0
        changed = 0
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            for task in self._queue:
                path = str(task.get("path") or "")
                if path not in wanted:
                    continue
                if str(task.get("status") or "") == QUEUE_STATUS_DONE:
                    # 已完成的没有重试意义
                    continue
                task["status"] = QUEUE_STATUS_WAITING
                task["ignored"] = False
                task["error"] = ""
                task["updated_at"] = now
                logs = list(task.get("logs") or [])
                logs.append({
                    "at": now.replace("T", " "),
                    "level": "INFO",
                    "message": "已手动重新排队",
                })
                task["logs"] = logs[-QUEUE_LOG_LIMIT:]
                changed += 1
                # 同步清空扫描记录里的重试进度，否则会立刻触到「重试上限」
                # 或被「同一视频重试间隔」挡住，手动重试等于白点
                if self._records.get(path):
                    self._mutate(path, {"attempts": 0, "last_attempt": "", "last_result": ""})
        return changed

    def close_resolved_tasks(self) -> int:
        """
        把「已经不需要处理」的队列任务改判为已完成。

        扫描后记录显示有中字（外挂或内封），但队列里还停着失败/等待的条目，
        说明字幕是后来补上的。这类条目继续留在队列里会让人以为还要下载，
        因此统一改为已完成并记一条说明；真正的下载成功记录不动。

        :return: 改判的条数
        """
        changed = 0
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            for task in self._queue:
                status = str(task.get("status") or "")
                # 「待重试」也属于还没补上的状态，扫描发现已有中字时同样要收尾为已完成
                if status not in (QUEUE_STATUS_FAILED, QUEUE_STATUS_WAITING, QUEUE_STATUS_RETRY):
                    continue
                path = str(task.get("path") or "")
                record = self._records.get(path) or {}
                if not record.get("has_chinese"):
                    continue
                source = str(record.get("chinese_source") or "") or "已有中文字幕"
                task["status"] = QUEUE_STATUS_DONE
                task["ignored"] = False
                task["error"] = ""
                task["updated_at"] = now
                logs = list(task.get("logs") or [])
                logs.append({
                    "at": now.replace("T", " "),
                    "level": "INFO",
                    "message": f"扫描确认已有中文字幕（{source}），无需补齐",
                })
                task["logs"] = logs[-QUEUE_LOG_LIMIT:]
                changed += 1
        return changed

    def requeue_expired_failures(self, gap_hours: int, max_retry: int) -> int:
        """
        把已过重试间隔的失败任务自动改回等待下载。

        :param gap_hours: 重试间隔（小时），距上次尝试不足该时长的不动
        :param max_retry: 重试上限，达到上限的不再按重试间隔重排（由工作线程排到末尾继续处理），避免无限循环
        :return: 重新排队的条数
        """
        if gap_hours < 0:
            return 0
        now = datetime.now()
        changed = 0
        stamp = now.isoformat(timespec="seconds")
        with self._lock:
            for task in self._queue:
                # 「待重试」与「失败」都会在过了重试间隔后自动重排
                if str(task.get("status") or "") not in {QUEUE_STATUS_FAILED, QUEUE_STATUS_RETRY}:
                    continue
                path = str(task.get("path") or "")
                record = self._records.get(path) or {}
                attempts = int(record.get("attempts") or 0)
                if max_retry and attempts >= max_retry:
                    continue
                last = str(record.get("last_attempt") or "")
                if last:
                    try:
                        if now - datetime.fromisoformat(last) < timedelta(hours=gap_hours):
                            continue
                    except ValueError:
                        pass
                task["status"] = QUEUE_STATUS_WAITING
                task["ignored"] = False
                task["error"] = ""
                task["retry_exhausted"] = False
                task["updated_at"] = stamp
                logs = list(task.get("logs") or [])
                logs.append({
                    "at": stamp.replace("T", " "),
                    "level": "INFO",
                    "message": f"已过重试间隔（{gap_hours} 小时），自动重新排队",
                })
                task["logs"] = logs[-QUEUE_LOG_LIMIT:]
                changed += 1
        return changed

    def mark_stale_failures_ignored(self, days: int) -> int:
        """
        把失败超过 N 天的任务自动改为「忽略」。

        失败任务会一直留在队列里，冷门片永远搜不到，久了越积越多。
        超过指定天数仍未成功的，说明短期内没希望，标记为忽略便于和「待处理」区分。

        :param days: 天数，<=0 表示不处理
        :return: 改为忽略的条数
        """
        if days <= 0:
            return 0
        now = datetime.now()
        stamp = now.isoformat(timespec="seconds")
        changed = 0
        with self._lock:
            for task in self._queue:
                status_now = str(task.get("status") or "")
                # 重试用尽的任务现在以「等待下载」留在队列里，同样要能被老化忽略；
                # 只有失败态、待重试态或重试用尽态才进入老化判定
                if status_now not in {QUEUE_STATUS_FAILED, QUEUE_STATUS_RETRY} and not task.get("retry_exhausted"):
                    continue
                path = str(task.get("path") or "")
                record = self._records.get(path) or {}
                # 以「最近一次尝试」为准，没有尝试时间就退回任务自身的更新时间
                anchor = str(record.get("last_attempt") or task.get("updated_at") or "")
                if not anchor:
                    continue
                try:
                    if now - datetime.fromisoformat(anchor) < timedelta(days=days):
                        continue
                except ValueError:
                    continue
                task["status"] = QUEUE_STATUS_IGNORED
                task["ignored"] = True
                task["retry_exhausted"] = False
                task["updated_at"] = stamp
                logs = list(task.get("logs") or [])
                logs.append({
                    "at": stamp.replace("T", " "),
                    "level": "INFO",
                    "message": f"失败已超过 {days} 天，自动标记为忽略",
                })
                task["logs"] = logs[-QUEUE_LOG_LIMIT:]
                changed += 1
        return changed

    def add_history(self, item: Dict[str, Any]) -> None:
        """
        追加一条历史。

        :param item: 历史项
        """
        with self._lock:
            self._history.append(item)

    def history(self) -> List[Dict[str, Any]]:
        """
        历史列表（倒序）。

        :return: 历史
        """
        with self._lock:
            return list(reversed(self._history))
