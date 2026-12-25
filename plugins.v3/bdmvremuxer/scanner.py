"""
原盘扫描：在媒体库与下载目录中识别 BDMV 蓝光原盘电影目录。

一条扫描记录对应“一部电影的 remux 任务”：
- 原盘目录本身就是电影目录（媒体库中常见）时，MKV 直接生成在原盘目录内；
- 原盘目录位于电影目录之下（原盘放在子目录里）时，MKV 生成在上层电影目录内，
  避免被随后删除的原盘目录一起带走。
"""

import datetime
import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from app.sdk.logging import logger
from app.sdk.media import MetaInfoPath, NfoReader

from .dvd import is_dvd_video, main_title as dvd_main_title, scan_titles as dvd_scan_titles
from .isomount import _detach_orphan_loops, is_image_file, mount_image, release_mount

# 视为“单文件正片”的后缀，用于判断电影目录里是否已有成品视频
VIDEO_EXTENSIONS = {
    ".mkv", ".mp4", ".m4v", ".avi", ".ts", ".m2ts", ".mov",
    ".wmv", ".flv", ".mpg", ".mpeg", ".rmvb", ".webm",
}
# 外挂字幕后缀：清理原盘时保留
SUBTITLE_EXTENSIONS = (
    ".srt", ".ass", ".ssa", ".sup", ".sub", ".idx", ".vtt", ".smi", ".sami", ".ttml",
)
# 蓝光原盘结构目录（媒体库实测出现过的形态）
DISC_STRUCTURE_DIRS = {
    "BDMV", "CERTIFICATE", "MAKEMKV", "AACS", "FAB!", "ANY!", "BDSVM", "BDJO",
    "EXTRA", "EXT", "HVDVD_TS",
}
# 原盘结构目录的大小写无关映射（ISO 缺少 Rock Ridge/Joliet 时，挂载后目录名会变成小写）
DISC_STRUCTURE_NAMES = {name.casefold(): name for name in DISC_STRUCTURE_DIRS}

# 扫描时整体跳过的目录（媒体服务器生成目录、回收站、花絮目录）
IGNORED_DIR_NAMES = {
    "@eadir", "#recycle", "lost+found", "extrafanart", "extrathumbs",
    "behind the scenes", "deleted scenes", "interviews", "featurettes",
    "samples", "sample", "trailers", "trailer", "specials", "season 0",
}
# 清理纯原盘目录时：这些附件属于电影本身，保留在电影目录内
KEEP_FILES = ("*.nfo", "poster.*", "fanart.*", "folder.*", "backdrop.*", "banner.*",
              "logo.*", "clearart.*", "landscape.*", "thumb.*", "disc.*", "*.srt",
              "*.ass", "*.ssa", "*.sup", "*.sub", "*.idx", "*.vtt")
# NFO 中可读取的媒体身份
NFO_SOURCE_XPATHS = {
    "tmdb": ("uniqueid[@type='Tmdb']", "uniqueid[@type='tmdb']", "uniqueid[@type='TMDB']", "tmdbid"),
    "imdb": ("uniqueid[@type='Imdb']", "uniqueid[@type='imdb']", "uniqueid[@type='IMDB']", "imdbid"),
    "douban": ("uniqueid[@type='Douban']", "uniqueid[@type='douban']", "doubanid"),
}
YEAR_PATTERN = re.compile(r"(19\d{2}|20\d{2})")
# 原盘目录名中的常见载体描述词，用于从目录名里回退推断标题
DISC_WORDS = re.compile(
    r"(?i)(\b1080[pi]\b|\b2160p?\b|\b4k\b|\buhd\b|blu-?ray|\bbdmv\b|\bbd\b|"
    r"\bbd25\b|\bbd50\b|\bbd66\b|\bbd100\b|\bdisc\b|complete|minibd|原盘|蓝光|iso|remux)"
)
# 原盘目录内不应被视为正片的播放列表（菜单、花絮、广告）
NON_FEATURE_PLAYLIST_PATTERN = re.compile(
    r"(?i)(menu|trailer|teaser|warning|advert|logo|preview|interview|featurette|sample|bdmv_?full)"
)

# 任务状态
STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_SKIPPED = "skipped"
# 用户手动停止
STATUS_CANCELED = "canceled"

STATUS_TEXT = {
    STATUS_PENDING: "未整理",
    STATUS_RUNNING: "处理中",
    STATUS_DONE: "已完成",
    STATUS_FAILED: "失败",
    STATUS_SKIPPED: "已跳过",
    STATUS_CANCELED: "手动停止",
}


def now_text() -> str:
    """
    返回当前时间文本。

    :return: %Y-%m-%d %H:%M:%S 格式时间
    """
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def format_size(size: Optional[int]) -> str:
    """
    格式化文件体积。

    :param size: 字节数
    :return: 易读体积
    """
    value = float(size or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{value:.1f}TB"


def normalize_title(text: Optional[str]) -> str:
    """
    归一化标题用于同名比对。

    :param text: 原始标题
    :return: 仅保留字母与数字的小写文本
    """
    if not text:
        return ""
    return "".join(char for char in str(text).casefold() if char.isalnum())


def dir_media_size(folder: Path) -> int:
    """
    统计目录内文件总体积。

    :param folder: 目录
    :return: 字节数
    """
    total = 0
    for current, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += (Path(current) / name).stat().st_size
            except OSError:
                continue
    return total


def release_temp_mount(point: Path) -> None:
    """
    释放扫描时临时挂载的镜像（失败不抛出，避免打断扫描）。

    :param point: 挂载点
    :return: 无返回值
    """
    try:
        release_mount(point)
    except Exception as err:  # noqa: BLE001
        logger.debug(f"BDMV Remux：释放挂载点 {point} 失败 {err}")


def disc_name(folder: Path) -> str:
    """
    返回目录对应的蓝光结构名（统一大小写）。

    :param folder: 目录
    :return: BDMV、CERTIFICATE 等标准写法；非结构目录返回原目录名
    """
    return DISC_STRUCTURE_NAMES.get(folder.name.casefold(), folder.name)


def sub_dir(folder: Path, name: str) -> Path:
    """
    返回目录下指定名称的子目录（大小写不敏感）。

    蓝光镜像常是纯 iso9660，挂载后 BDMV、PLAYLIST、STREAM 全为小写，因此不能
    直接用大写名称拼接；找不到时退回大写拼接的预期路径，便于错误提示。

    :param folder: 父目录
    :param name: 子目录名（按大写书写）
    :return: 实际存在的子目录路径或预期路径
    """
    try:
        for child in folder.iterdir():
            if child.is_dir() and child.name.casefold() == name.casefold():
                return child
    except OSError:
        pass
    return folder / name


def bdmv_dir(disc_dir: Path) -> Optional[Path]:
    """
    返回原盘目录下的 BDMV 目录（兼容镜像挂载出的小写目录名）。

    蓝光镜像常是纯 iso9660，挂载后 BDMV、PLAYLIST、STREAM 全为小写，
    因此这里按大小写不敏感查找，并优先返回同时含 PLAYLIST 的目录。

    :param disc_dir: 原盘目录
    :return: BDMV 目录；不存在时返回 None
    """
    try:
        children = sorted(disc_dir.iterdir())
    except OSError:
        return None
    fallback: Optional[Path] = None
    for child in children:
        try:
            if not child.is_dir() or child.name.casefold() != "bdmv":
                continue
            if fallback is None:
                fallback = child
            for sub in child.iterdir():
                if sub.is_dir() and sub.name.casefold() == "playlist":
                    return child
        except OSError:
            continue
    return fallback


def image_disc_root(folder: Path) -> Optional[Path]:
    """
    在镜像挂载点内定位蓝光结构根目录。

    镜像根目录直接放 BDMV 时返回镜像根；镜像内再套一层（如“片名/BDMV”）时返回那一层。

    :param folder: 镜像挂载点
    :return: 原盘目录；没有 BDMV 结构时返回 None
    """
    if bdmv_dir(folder):
        return folder
    try:
        children = sorted(folder.iterdir())
    except OSError:
        return None
    for child in children:
        try:
            if child.is_dir() and bdmv_dir(child):
                return child
        except OSError:
            continue
    return None


@dataclass
class RemuxItem:
    """一部待 remux 的电影原盘。"""

    # 原盘目录（包含 BDMV 的目录）
    disc_dir: Path
    # 生成 MKV 所在目录
    output_dir: Path
    # 扫描来源：library / download
    source: str
    # 来源根目录（媒体库目录或下载目录）
    root: Path
    # 来源名称（媒体库目录别名或下载目录名）
    source_name: str = ""
    # 所属电影目录名
    movie_name: str = ""
    # 原盘体积
    size: int = 0
    # NFO 中的媒体身份
    media_source: Optional[str] = None
    media_id: Optional[str] = None
    # 解析出的标题与年份
    title: str = ""
    year: Optional[str] = None
    # 候选主播放列表
    playlists: List[str] = field(default_factory=list)
    # 输出文件名
    output_name: str = ""
    # 电影目录：MKV 的归属目录（原盘目录本身或其上层电影目录）
    movie_dir_path: Optional[Path] = None
    # 选中的主播放列表文件名
    playlist_name: str = ""
    # 本次封装期望的片长（秒）：成品终审时比对，过短则不清理原盘
    expected_seconds: float = 0.0
    # 片长说明
    duration_text: str = ""
    # 刮削结果说明
    scrape_text: str = ""
    # 原盘清理结果说明
    cleaned_text: str = ""
    # 杜比视界信息（双层 DV 会被识别，单层/普通片源为空或说明）
    dv_profile: str = ""
    # 动态范围标签：DV / HDR10 / HLG / SDR
    video_range: str = ""
    # 动态范围说明（分辨率、位深、DV 结构等）
    video_range_text: str = ""
    # 影片中质量最高的音轨说明（如 TrueHD 7.1）
    best_audio: str = ""
    # 封装后成品 MKV 的体积（字节）
    output_size: int = 0
    # 封装后成品的动态范围标签与说明
    output_range: str = ""
    output_range_text: str = ""
    # 封装后成品的最高质量音轨说明
    output_audio: str = ""
    # 本次封装明细：候选播放列表数、选用的播放列表、音轨与字幕清单
    pack_detail: str = ""
    # 蓝光镜像路径：非空表示该任务来自 .iso 镜像，原盘目录是它的挂载点
    image_path: str = ""
    # 镜像内的 BDMV 所在目录（镜像内可能多套一层目录）
    disc_root: str = ""
    # 镜像挂载状态说明（已挂载 / 已释放 / 失败原因）
    mount_text: str = ""
    # 订阅优先级处理结果说明
    lock_text: str = ""
    # 载体形态：bluray（BDMV 目录或蓝光镜像）/ dvd（VIDEO_TS）
    disc_format: str = "bluray"
    # DVD 可选标题（名称@秒数），首个为默认正片
    dvd_titles: List[str] = field(default_factory=list)
    # 用户选中的 DVD 标题（空表示自动取最长）
    chosen_dvd_title: str = ""
    # 多盘合并信息：同一部电影的多个盘（每项为 discmerge.DiscEntry.to_dict() 结构）
    discs: List[Dict[str, Any]] = field(default_factory=list)
    # 多盘合并后的主盘标识（discs 列表里的第一盘）；空表示单盘
    discs_merged: bool = False

    # 用户在预览中指定的播放列表文件名
    chosen_playlist: str = ""
    # 用户在预览中指定的音轨序号（空表示全部）
    chosen_audio: List[int] = field(default_factory=list)
    # 用户在预览中勾选的字幕序号（空表示按设置策略）
    chosen_subtitles: List[int] = field(default_factory=list)
    # 用户是否在预览中确认过音轨选择（确认后即使为空也按其执行）
    audio_chosen: bool = False
    # 用户是否在预览中确认过字幕选择
    subtitle_chosen: bool = False
    # 状态
    status: str = STATUS_PENDING
    # 处理进度（0-100）与阶段说明
    progress: int = 0
    stage: str = ""
    # 结果说明
    message: str = ""
    # 检查时间
    checked_at: str = ""
    # 完成时间
    finished_at: str = ""

    @property
    def item_id(self) -> str:
        """
        返回稳定的任务标识。

        :return: 原盘路径的短哈希
        """
        # 镜像任务的挂载点带哈希、可能随重启变化，标识固定按镜像文件路径计算
        key = self.image_path or str(self.disc_dir)
        return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]

    @property
    def is_dvd(self) -> bool:
        """
        判断任务是否为 DVD 视频（VIDEO_TS）原盘。

        :return: DVD 时返回 True
        """
        return self.disc_format == "dvd"

    @property
    def is_multi_disc(self) -> bool:
        """
        判断任务是否为多盘合并任务（同一部电影有多个盘）。

        :return: 多盘合并时返回 True
        """
        return bool(self.discs_merged and isinstance(self.discs, list) and len(self.discs) > 1)

    @property
    def from_image(self) -> bool:
        """
        判断任务是否来自蓝光镜像。

        :return: 来自 .iso 镜像时返回 True
        """
        return bool(self.image_path)

    @property
    def image(self) -> Optional[Path]:
        """
        返回镜像文件路径。

        :return: 镜像路径；非镜像任务返回 None
        """
        return Path(self.image_path) if self.image_path else None

    @property
    def disc_base(self) -> Path:
        """
        返回 BDMV 结构所在目录（镜像任务为镜像内的原盘根目录）。

        :return: 目录
        """
        return Path(self.disc_root) if self.disc_root else self.disc_dir

    @property
    def bdmv(self) -> Optional[Path]:
        """
        返回该任务的 BDMV 目录。

        :return: BDMV 目录；不存在时返回 None
        """
        return bdmv_dir(self.disc_base)

    @property
    def stream_dir(self) -> Path:
        """
        返回 STREAM 片段目录。

        :return: STREAM 目录；BDMV 不存在时为其预期路径
        """
        folder = self.bdmv
        return sub_dir(folder, "STREAM") if folder is not None else sub_dir(self.disc_base, "BDMV") / "STREAM"

    @property
    def playlist_dir(self) -> Path:
        """
        返回 PLAYLIST 播放列表目录。

        :return: PLAYLIST 目录；BDMV 不存在时为其预期路径
        """
        folder = self.bdmv
        return sub_dir(folder, "PLAYLIST") if folder is not None else sub_dir(self.disc_base, "BDMV") / "PLAYLIST"

    @property
    def size_text(self) -> str:
        """
        返回易读体积。

        :return: 体积文本
        """
        return format_size(self.size)

    @property
    def status_text(self) -> str:
        """
        返回状态中文说明。

        :return: 状态文本
        """
        return STATUS_TEXT.get(self.status, self.status)

    @property
    def movie_dir(self) -> Path:
        """
        返回电影目录（目录名中带年份、标题的一层）。

        :return: 电影目录路径
        """
        if self.movie_dir_path is not None:
            return self.movie_dir_path
        parent = self.disc_dir.parent
        # 原盘目录本身已是媒体库一级电影目录时，电影目录即原盘目录
        if parent == self.root or (self.root / self.disc_dir.name) == self.disc_dir:
            return self.disc_dir
        # 原盘位于子目录：若上一级仍是深层的分类目录，继续向上找带年份的一层
        if YEAR_PATTERN.search(parent.name) or parent == self.root:
            return parent
        grand = parent.parent
        if grand != self.root and YEAR_PATTERN.search(grand.name):
            return parent if not YEAR_PATTERN.search(parent.name) else grand
        return parent

    def display_title(self) -> str:
        """
        返回展示用标题（含年份）。

        :return: 展示标题
        """
        title = self.title or self.movie_dir.name or self.disc_dir.name
        return f"{title} ({self.year})" if self.year else title

    def to_dict(self) -> Dict[str, Any]:
        """
        序列化为前端展示结构。

        :return: 字典
        """
        return {
            "id": self.item_id,
            "title": self.title or self.movie_dir.name,
            "display_title": self.display_title(),
            "year": self.year,
            "source": self.source,
            "source_name": self.source_name,
            "size": self.size,
            "size_text": self.size_text,
            "disc_dir": str(self.disc_dir),
            "movie_dir": str(self.movie_dir),
            "output_dir": str(self.output_dir),
            "output_name": self.output_name,
            "playlists": list(self.playlists),
            "playlist_count": len(self.playlists),
            "playlist_name": self.playlist_name,
            "expected_seconds": self.expected_seconds,
            "duration_text": self.duration_text,
            "scrape_text": self.scrape_text,
            "cleaned_text": self.cleaned_text,
            "dv_profile": self.dv_profile,
            "video_range": self.video_range,
            "video_range_text": self.video_range_text,
            "best_audio": self.best_audio,
            "output_size": self.output_size,
            "output_range": self.output_range,
            "output_range_text": self.output_range_text,
            "output_audio": self.output_audio,
            "pack_detail": self.pack_detail,
            "chosen_playlist": self.chosen_playlist,
            "chosen_audio": list(self.chosen_audio),
            "chosen_subtitles": list(self.chosen_subtitles),
            "audio_chosen": self.audio_chosen,
            "subtitle_chosen": self.subtitle_chosen,
            "status": self.status,
            "status_text": self.status_text,
            "progress": self.progress,
            "stage": self.stage,
            "message": self.message,
            "checked_at": self.checked_at,
            "finished_at": self.finished_at,
            "media_source": self.media_source,
            "media_id": self.media_id,
            "image_path": self.image_path,
            "disc_root": self.disc_root,
            "mount_text": self.mount_text,
            "lock_text": self.lock_text,
            "from_image": self.from_image,
            "disc_type": "ISO 镜像" if self.from_image else "BDMV 目录",
            "disc_format": self.disc_format,
            "dvd_titles": list(self.dvd_titles),
            "chosen_dvd_title": self.chosen_dvd_title,
            "format_label": "DVD" if self.is_dvd else "BDMV",
            "discs": self._normalized_discs(),
            "discs_merged": bool(self.discs_merged),
            "disc_count": len(self.discs or []) or 1,
        }

    def _normalized_discs(self) -> List[Dict[str, Any]]:
        """
        返回多盘列表的副本，并按 size 重新计算 size_text。

        历史数据里可能残留旧的 size_text（合并时算错过），用 size 重算避免页面显示过期体积。

        :return: 盘信息列表（副本）
        """
        rows: List[Dict[str, Any]] = []
        for raw in (self.discs or []):
            if not isinstance(raw, dict):
                continue
            row = dict(raw)
            try:
                size = int(row.get("size") or 0)
            except (TypeError, ValueError):
                size = 0
            if size > 0:
                row["size_text"] = format_size(size)
            rows.append(row)
        return rows

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RemuxItem":
        """
        从持久化数据恢复任务。

        :param data: 字典
        :return: 任务对象
        """
        item = cls(
            disc_dir=Path(data.get("disc_dir") or ""),
            output_dir=Path(data.get("output_dir") or ""),
            source=str(data.get("source") or "library"),
            root=Path(data.get("root") or data.get("movie_dir") or ""),
            source_name=str(data.get("source_name") or ""),
            movie_name=str(data.get("movie_name") or ""),
            size=int(data.get("size") or 0),
            media_source=data.get("media_source"),
            media_id=data.get("media_id"),
            title=str(data.get("title") or ""),
            year=data.get("year"),
            playlists=list(data.get("playlists") or []),
            output_name=str(data.get("output_name") or ""),
            movie_dir_path=Path(data.get("movie_dir") or data.get("output_dir") or "")
            if (data.get("movie_dir") or data.get("output_dir")) else None,
            playlist_name=str(data.get("playlist_name") or ""),
            expected_seconds=float(data.get("expected_seconds") or 0.0),
            duration_text=str(data.get("duration_text") or ""),
            scrape_text=str(data.get("scrape_text") or ""),
            cleaned_text=str(data.get("cleaned_text") or ""),
            dv_profile=str(data.get("dv_profile") or ""),
            video_range=str(data.get("video_range") or ""),
            video_range_text=str(data.get("video_range_text") or ""),
            best_audio=str(data.get("best_audio") or ""),
            output_size=int(data.get("output_size") or 0),
            output_range=str(data.get("output_range") or ""),
            output_range_text=str(data.get("output_range_text") or ""),
            output_audio=str(data.get("output_audio") or ""),
            pack_detail=str(data.get("pack_detail") or ""),
            chosen_playlist=str(data.get("chosen_playlist") or ""),
            chosen_audio=[int(item) for item in (data.get("chosen_audio") or [])],
            chosen_subtitles=[int(item) for item in (data.get("chosen_subtitles") or [])],
            audio_chosen=bool(data.get("audio_chosen")),
            subtitle_chosen=bool(data.get("subtitle_chosen")),
            status=str(data.get("status") or STATUS_PENDING),
            progress=int(data.get("progress") or 0),
            stage=str(data.get("stage") or ""),
            message=str(data.get("message") or ""),
            checked_at=str(data.get("checked_at") or ""),
            finished_at=str(data.get("finished_at") or ""),
            image_path=str(data.get("image_path") or ""),
            disc_root=str(data.get("disc_root") or ""),
            mount_text=str(data.get("mount_text") or ""),
            lock_text=str(data.get("lock_text") or ""),
            disc_format=str(data.get("disc_format") or "bluray"),
            dvd_titles=list(data.get("dvd_titles") or []),
            chosen_dvd_title=str(data.get("chosen_dvd_title") or ""),
            discs=list(data.get("discs") or []),
            discs_merged=bool(data.get("discs_merged")),
        )
        return item


class DiscScanner:
    """扫描媒体库与下载目录中的 BDMV 蓝光原盘。"""

    def __init__(
        self,
        max_depth: int = 4,
        skip_categories: bool = True,
        scan_iso: bool = False,
    ) -> None:
        """
        初始化扫描器。

        :param max_depth: 媒体库内向下查找原盘的最大层级
        :param skip_categories: 是否跳过媒体库分类目录（分类目录由扫描器自行展开）
        :param scan_iso: 是否把 .iso 蓝光镜像也识别为原盘（需要能挂载 loop 镜像）
        """
        self._max_depth = max_depth
        self._skip_categories = skip_categories
        self._scan_iso = scan_iso
        self.images: List[Path] = []
        self.mount_errors: Dict[str, str] = {}

    def scan_library(
        self,
        root: Path,
        source_name: str,
        stop: Optional[Event] = None,
        on_progress: Optional[Callable[[str], None]] = None,
    ) -> List[RemuxItem]:
        """
        扫描一个媒体库目录（本地）。

        :param root: 媒体库路径
        :param source_name: 媒体库目录别名
        :param stop: 停止信号
        :param on_progress: 进度回调（当前目录）
        :return: 原盘任务列表
        """
        items: List[RemuxItem] = []
        if not root or not root.is_dir():
            return items
        try:
            children = sorted(root.iterdir())
        except OSError as err:
            logger.warning(f"BDMV Remux：读取媒体库目录 {root} 失败 {err}")
            return items
        for child in children:
            if stop is not None and stop.is_set():
                break
            # 蓝光镜像是一个文件，单独按镜像处理
            if child.is_file():
                item = self.__build_image_item(child, root, "library", root, source_name)
                if item:
                    items.append(item)
                continue
            if not child.is_dir() or self.__ignored(child.name):
                continue
            if on_progress:
                on_progress(child.name)
            if bdmv_dir(child):
                item = self.__build_item(child, child, "library", root, source_name)
                if item:
                    items.append(item)
                continue
            if self._skip_categories and self.__is_category_dir(child):
                items.extend(self.__scan_nested(child, 1, root, source_name, stop, on_progress))
                continue
            items.extend(self.__scan_nested(child, 1, root, source_name, stop, on_progress))
        return items

    def image_summary(self) -> str:
        """
        汇总本次扫描中镜像的挂载情况。

        :return: 挂载成功与失败数量的说明；没有镜像时返回空字符串
        """
        if not self.images and not self.mount_errors:
            return ""
        text = f"识别 ISO 镜像 {len(self.images) + len(self.mount_errors)} 个"
        if self.mount_errors:
            reasons = "；".join(
                f"{Path(path).name}：{reason}" for path, reason in list(self.mount_errors.items())[:3]
            )
            text += f"，其中 {len(self.mount_errors)} 个挂载失败（{reasons}）"
        return text

    def __scan_nested(
        self,
        folder: Path,
        depth: int,
        root: Path,
        source_name: str,
        stop: Optional[Event],
        on_progress: Optional[Callable[[str], None]],
    ) -> List[RemuxItem]:
        """
        递归查找电影目录内的原盘子目录。

        :param folder: 当前目录
        :param depth: 当前层级
        :param root: 扫描根目录
        :param source_name: 来源名称
        :param stop: 停止信号
        :param on_progress: 进度回调
        :return: 原盘任务列表
        """
        items: List[RemuxItem] = []
        if depth > self._max_depth:
            return items
        try:
            children = sorted(folder.iterdir())
        except OSError:
            return items
        for child in children:
            if stop is not None and stop.is_set():
                break
            if child.is_file():
                item = self.__build_image_item(child, folder, "library", root, source_name)
                if item:
                    items.append(item)
                continue
            if not child.is_dir() or self.__ignored(child.name):
                continue
            if bdmv_dir(child):
                item = self.__build_item(child, folder, "library", root, source_name)
                if item:
                    items.append(item)
                # 原盘子目录内部不再继续查找
                continue
            if self._skip_categories and self.__is_category_dir(child):
                items.extend(self.__scan_nested(child, depth + 1, root, source_name, stop, on_progress))
                continue
            if on_progress:
                on_progress(f"{folder.name}/{child.name}")
            items.extend(self.__scan_nested(child, depth + 1, root, source_name, stop, on_progress))
        return items

    @staticmethod
    def __is_category_dir(folder: Path) -> bool:
        """
        判断目录更像分类目录而不是电影目录。

        分类目录的直接子项都是目录，且目录名不含年份；电影目录内一定有文件
        （视频、NFO 或图片）。

        :param folder: 待判断目录
        :return: 分类目录返回 True
        """
        try:
            children = list(folder.iterdir())
        except OSError:
            return False
        if not children:
            return False
        if any(child.is_file() for child in children):
            return False
        return not YEAR_PATTERN.search(folder.name)

    def scan_download_dir(
        self,
        root: Path,
        source_name: str,
        stop: Optional[Event] = None,
        on_progress: Optional[Callable[[str], None]] = None,
    ) -> List[RemuxItem]:
        """
        扫描下载目录中的原盘。

        下载目录层级不固定：既可能是 “电影/原盘/BDMV”，也可能是 “原盘/BDMV”。

        :param root: 下载目录
        :param source_name: 来源名称
        :param stop: 停止信号
        :param on_progress: 进度回调
        :return: 原盘任务列表
        """
        items: List[RemuxItem] = []
        if not root or not root.is_dir():
            return items
        try:
            children = sorted(root.iterdir())
        except OSError as err:
            logger.warning(f"BDMV Remux：读取下载目录 {root} 失败 {err}")
            return items
        for child in children:
            if stop is not None and stop.is_set():
                break
            if child.is_file():
                item = self.__build_image_item(child, root, "download", root, source_name)
                if item:
                    items.append(item)
                continue
            if not child.is_dir() or self.__ignored(child.name):
                continue
            if on_progress:
                on_progress(child.name)
            if bdmv_dir(child):
                item = self.__build_item(child, child, "download", root, source_name)
                if item:
                    items.append(item)
                continue
            items.extend(self.__scan_nested(child, 1, root, source_name, stop, on_progress))
        return items

    @staticmethod
    def __ignored(name: str) -> bool:
        """
        判断目录是否应跳过。

        :param name: 目录名
        :return: 是否跳过
        """
        text = (name or "").strip()
        return not text or text.startswith(".") or text.casefold() in IGNORED_DIR_NAMES

    def build_from_path(
        self,
        target: Path,
        source_name: str = "实时入库",
        source: str = "library",
    ) -> List[RemuxItem]:
        """
        由单个路径直接构造任务（供入库事件使用，避免整库扫描）。

        支持三种落点：电影目录（内含 BDMV）、BDMV 目录本身、.iso 镜像。

        :param target: 事件给出的落点
        :param source_name: 来源名称
        :param source: 来源类型（library / download）
        :return: 任务列表；不是原盘时返回空列表
        """
        items: List[RemuxItem] = []
        try:
            if target.is_file() and target.suffix.casefold() == ".iso":
                parent = target.parent
                item = self.__build_image_item(target, parent, source, parent, source_name)
                return [item] if item else []
            if not target.is_dir():
                return items
            # 落点本身是 BDMV 目录：往上退一层当作原盘目录
            if target.name.casefold() == "bdmv" and (target / "PLAYLIST").is_dir():
                target = target.parent
            if bdmv_dir(target) is not None:
                item = self.__build_item(target, target, source, target.parent, source_name)
                return [item] if item else []
            # 落点是电影目录：找它下面（含自身）的原盘结构
            for child in sorted(target.iterdir()):
                try:
                    if child.is_dir() and bdmv_dir(child) is not None:
                        item = self.__build_item(child, target, source, target.parent, source_name)
                        if item:
                            items.append(item)
                except OSError:
                    continue
        except OSError as err:
            logger.warning(f"BDMV Remux：从入库路径构造任务失败 {err}")
        return items

    def __build_item(
        self,
        disc_dir: Path,
        movie_dir: Path,
        source: str,
        root: Path,
        source_name: str,
    ) -> Optional[RemuxItem]:
        """
        由原盘目录构造任务。

        :param disc_dir: 原盘目录
        :param movie_dir: 判定出的电影目录
        :param source: 来源类型
        :param root: 扫描根目录
        :param source_name: 来源名称
        :return: 任务对象，无法读取时返回 None
        """
        sector = bdmv_dir(disc_dir)
        if sector is None:
            return None
        identity = self.__read_identity(movie_dir) or self.__read_identity(disc_dir)
        meta = MetaInfoPath(movie_dir)
        title, year = self.__guess_title_year(movie_dir, disc_dir, meta, identity)
        # 电影目录：原盘就在媒体库一级时，电影目录即原盘目录；位于子目录时取上层目录
        movie_root = self.__movie_root(movie_dir, disc_dir)
        output_dir = movie_root
        output_name = movie_root.name
        item = RemuxItem(
            disc_dir=disc_dir,
            output_dir=output_dir,
            source=source,
            root=root,
            source_name=source_name,
            movie_name=movie_root.name,
            size=dir_media_size(sector),
            media_source=identity[0] if identity else None,
            media_id=identity[1] if identity else None,
            title=title,
            year=year,
            output_name=output_name,
            movie_dir_path=movie_root,
            disc_root=str(disc_dir),
            checked_at=now_text(),
        )
        item.playlists = list_playlists(disc_dir)
        try:
            from .videoclass import classify_media, probe_sample

            sample = probe_sample(item.playlists, sub_dir(sector, "STREAM"))
            if sample.is_file():
                item.video_range, item.video_range_text, item.best_audio = classify_media(sample)
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：{disc_dir.name} 媒体属性探测失败 {err}")
        return item

    def __build_image_item(
        self,
        image: Path,
        movie_dir: Path,
        source: str,
        root: Path,
        source_name: str,
    ) -> Optional[RemuxItem]:
        """
        由蓝光镜像（.iso）构造任务。

        镜像需要先只读挂载才能读取 mpls/m2ts；挂载失败时记录原因并返回 None，
        避免把无法处理的镜像写成待整理任务。转封装结束后由清理流程卸载并删除镜像。

        :param image: 镜像文件
        :param movie_dir: 镜像所在的电影目录
        :param source: 来源类型（library / download）
        :param root: 扫描根目录
        :param source_name: 来源名称
        :return: 任务对象；非镜像、无 BDMV 结构或挂载失败时返回 None
        """
        if not self._scan_iso or not is_image_file(image):
            return None
        if self.__ignored(image.stem):
            return None
        try:
            point = mount_image(image)
        except Exception as err:  # noqa: BLE001
            reason = str(err) or "未知原因"
            self.mount_errors[str(image)] = reason
            logger.warning(f"BDMV Remux：镜像 {image} 无法使用：{reason}")
            return None
        disc_root = image_disc_root(point)
        if disc_root is None:
            item = self.__build_dvd_item(
                image=image, point=point, movie_dir=movie_dir, source=source,
                root=root, source_name=source_name,
            )
            if item is None:
                self.mount_errors[str(image)] = "镜像内没有 BDMV 或 VIDEO_TS 结构"
                logger.warning(f"BDMV Remux：镜像 {image} 内没有 BDMV/VIDEO_TS 结构")
            release_temp_mount(point)
            return item
        if str(image) not in self.images:
            self.images.append(image)
        identity = (
            self.__read_identity(movie_dir)
            or self.__read_identity(disc_root)
            or self.__read_image_identity(image)
        )
        # 电影目录：镜像直接放在媒体库一级时就是所在目录，否则按原盘目录规则向上找
        movie_root = movie_dir
        title, year = self.__guess_title_year(
            movie_root, image.with_suffix(""), MetaInfoPath(movie_root), identity
        )
        sector_dir = bdmv_dir(disc_root) or disc_root
        try:
            size = dir_media_size(sector_dir)
        except OSError:
            size = 0
        item = RemuxItem(
            disc_dir=point,
            output_dir=movie_root,
            source=source,
            root=root,
            source_name=source_name,
            movie_name=movie_root.name,
            size=size,
            media_source=identity[0] if identity else None,
            media_id=identity[1] if identity else None,
            title=title,
            year=year,
            output_name=movie_root.name,
            movie_dir_path=movie_root,
            image_path=str(image),
            disc_root=str(disc_root),
            mount_text="已挂载镜像",
            checked_at=now_text(),
        )
        item.playlists = list_playlists(disc_root)
        try:
            from .videoclass import classify_media, probe_sample

            sample = probe_sample(item.playlists, sub_dir(sector_dir, "STREAM"))
            if sample.is_file():
                item.video_range, item.video_range_text, item.best_audio = classify_media(sample)
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：{image.name} 媒体属性探测失败 {err}")
        # 扫描阶段用完就卸载：loop 设备数量很少（本机仅 8 个），
        # 若一直挂着，库里几十个镜像会互相挤占，后面的全部挂载失败。
        # 预览与整理时会按需重新挂载（见 __ensure_mounted）。
        item.mount_text = "已识别镜像（扫描后已卸载）"
        release_temp_mount(point)
        return item

    def __build_dvd_item(
        self,
        image: Path,
        point: Path,
        movie_dir: Path,
        source: str,
        root: Path,
        source_name: str,
    ) -> Optional[RemuxItem]:
        """
        由 DVD 视频镜像（VIDEO_TS）构造任务。

        DVD 的正片被切成多个 1GB 以内的 VOB，必须整组拼接；这里只列出标题与时长，
        真正的拼接在转封装时完成。镜像扫描后立即卸载，整理时再挂载。

        :param image: 镜像文件
        :param point: 镜像挂载点
        :param movie_dir: 镜像所在电影目录
        :param source: 来源类型
        :param root: 扫描根目录
        :param source_name: 来源名称
        :return: 任务对象；不是 DVD 结构时返回 None
        """
        if not is_dvd_video(point):
            return None
        titles = dvd_scan_titles(point)
        if not titles:
            return None
        main = dvd_main_title(titles)
        if main is None or main.seconds <= 0:
            return None
        identity = self.__read_identity(movie_dir) or self.__read_image_identity(image)
        title, year = self.__guess_title_year(
            movie_dir, image.with_suffix(""), MetaInfoPath(movie_dir), identity
        )
        item = RemuxItem(
            disc_dir=point,
            output_dir=movie_dir,
            source=source,
            root=root,
            source_name=source_name,
            movie_name=movie_dir.name,
            size=sum(title_item.size for title_item in titles),
            media_source=identity[0] if identity else None,
            media_id=identity[1] if identity else None,
            title=title,
            year=year,
            output_name=movie_dir.name,
            movie_dir_path=movie_dir,
            image_path=str(image),
            disc_root=str(point),
            disc_format="dvd",
            dvd_titles=[f"{entry.name}@{int(entry.seconds)}" for entry in titles],
            duration_text=main.duration_text(),
            video_range="DVD",
            video_range_text=f"MPEG-2 {main.resolution}".strip(),
            best_audio=main.audio_text,
            mount_text="已识别 DVD 镜像（扫描后已卸载）",
            checked_at=now_text(),
        )
        logger.info(
            f"BDMV Remux：DVD 镜像 {image.name} 识别到 {len(titles)} 个标题，"
            f"正片 {main.name} {main.duration_text()}，{main.part_count} 个分卷"
        )
        return item

    @staticmethod
    def __read_image_identity(image: Path) -> Optional[Tuple[str, str]]:
        """
        从镜像文件同目录（镜像所在电影目录）的 NFO 读取媒体身份。

        :param image: 镜像文件
        :return: (数据源, 原生 ID)；无法读取时返回 None
        """
        return DiscScanner.__read_identity(image.parent)

    def __movie_root(self, movie_dir: Path, disc_dir: Path) -> Path:
        """
        确定 MKV 的归属电影目录。

        原盘目录即电影目录（扫描调用时两者相同）时直接使用该目录；原盘位于电影目录
        之下时，向上找到带年份的一层，找不到则使用上一层目录。

        :param movie_dir: 构造任务时使用的电影目录
        :param disc_dir: 原盘目录
        :return: 归属电影目录
        """
        if movie_dir == disc_dir:
            return disc_dir
        parent = disc_dir.parent
        if YEAR_PATTERN.search(parent.name):
            return parent
        grand = parent.parent
        if YEAR_PATTERN.search(grand.name):
            return grand
        return parent

    @staticmethod
    def __read_identity(folder: Path) -> Optional[Tuple[str, str]]:
        """
        从目录内 NFO 读取媒体身份。

        :param folder: 目录
        :return: (数据源, 原生 ID)；无法读取时返回 None
        """
        candidates: List[Path] = []
        try:
            candidates.extend(sorted(folder.glob("*.nfo")))
            movie_nfo = folder / "movie.nfo"
            if movie_nfo.is_file():
                candidates.append(movie_nfo)
        except OSError:
            return None
        for nfo in candidates[:5]:
            try:
                reader = NfoReader(nfo)
            except Exception:
                continue
            for source, xpaths in NFO_SOURCE_XPATHS.items():
                for xpath in xpaths:
                    try:
                        value = reader.get_element_value(xpath)
                    except Exception:
                        value = None
                    if value and str(value).strip():
                        return source, str(value).strip()
        return None

    @staticmethod
    def __guess_title_year(
        movie_dir: Path,
        disc_dir: Path,
        meta: Any,
        identity: Optional[Tuple[str, str]],
    ) -> Tuple[str, Optional[str]]:
        """
        推断标题与年份。

        :param movie_dir: 电影目录
        :param disc_dir: 原盘目录
        :param meta: 识别结果
        :param identity: NFO 媒体身份
        :return: (标题, 年份)
        """
        title = getattr(meta, "name", None) or ""
        year = getattr(meta, "year", None)
        if not title or normalize_title(title) == normalize_title(movie_dir.name) and not year:
            cleaned = DISC_WORDS.sub(" ", movie_dir.name).strip(" .-_[]【】()")
            title = title or cleaned or movie_dir.name
        if not year:
            for text in (movie_dir.name, disc_dir.name):
                match = YEAR_PATTERN.search(text or "")
                if match:
                    year = match.group(1)
                    break
        if not title:
            title = movie_dir.name
        return str(title), str(year) if year else None

    @staticmethod
    def existing_videos(movie_dir: Path, exclude: Optional[Path] = None) -> List[Path]:
        """
        列出电影目录中的成品视频文件（不进入原盘结构）。

        :param movie_dir: 电影目录
        :param exclude: 需要排除的路径
        :return: 视频文件列表
        """
        videos: List[Path] = []
        try:
            children = sorted(movie_dir.iterdir())
        except OSError:
            return videos
        for child in children:
            if child.is_dir():
                continue
            if child.suffix.casefold() not in VIDEO_EXTENSIONS:
                continue
            if exclude and child == exclude:
                continue
            videos.append(child)
        return videos


def list_playlists(disc_dir: Path) -> List[str]:
    """
    列出原盘的 mpls 播放列表文件名（按文件名排序）。

    :param disc_dir: 原盘目录
    :return: mpls 文件路径列表
    """
    sector = bdmv_dir(disc_dir)
    playlist_dir = sub_dir(sector, "PLAYLIST") if sector is not None else disc_dir / "BDMV" / "PLAYLIST"
    try:
        return [str(path) for path in sorted(playlist_dir.glob("*.mpls"))]
    except OSError:
        return []


def disc_structure_paths(disc_dir: Path, movie_dir: Path) -> List[Path]:
    """
    返回原盘中属于蓝光原盘结构、清理时需要删除的路径。

    该函数与“电影重复版本清理”插件的清理范围保持一致：删除 BDMV、CERTIFICATE、
    MAKEMKV 等结构目录与 disc.inf 等原盘文件；同名 NFO、图片与字幕保留。
    原盘目录与电影目录为同一层时，只删除结构项，不整体删除电影目录。

    :param disc_dir: 原盘目录
    :param movie_dir: 电影目录
    :return: 待删除路径列表
    """
    paths: List[Path] = []
    try:
        children = list(disc_dir.iterdir())
    except OSError:
        return paths
    # 大小写无关：镜像挂载出的目录名可能全是小写
    for child in children:
        if not child.is_dir():
            continue
        if child.name.casefold() in DISC_STRUCTURE_NAMES or _is_disc_structure_dir(child):
            paths.append(child)
    for child in children:
        if not child.is_file():
            continue
        suffix = child.suffix.casefold()
        stem = child.stem.casefold()
        if suffix in SUBTITLE_EXTENSIONS:
            continue
        if suffix == ".inf":
            paths.append(child)
            continue
        if stem.startswith("bdmv") and suffix not in KEEP_FILES:
            paths.append(child)
            continue
        if suffix == ".nfo" and child.stem.casefold() == disc_dir.name.casefold():
            # 同名 NFO 属于原盘自身（与电影目录同名时是电影 NFO，需保留）
            if child.stem.casefold() != movie_dir.name.casefold():
                paths.append(child)
    return paths


def _is_disc_structure_dir(folder: Path) -> bool:
    """
    按内容特征判断目录是否属于原盘结构。

    :param folder: 子目录
    :return: 属于原盘结构时返回 True
    """
    try:
        names = [item.name.casefold() for item in folder.iterdir()]
    except OSError:
        return False
    for name in names:
        if name.startswith("cpsunit") and name.endswith(".cci"):
            return True
        if name.startswith("content") and name.endswith(".cer"):
            return True
        if name == "disc.bbd":
            return True
    return False


def is_playlist_feature(path: str) -> bool:
    """
    粗判播放列表文件名是否不像菜单或花絮。

    :param path: mpls 路径
    :return: 可能是正片时返回 True
    """
    return not NON_FEATURE_PLAYLIST_PATTERN.search(Path(path).stem)
