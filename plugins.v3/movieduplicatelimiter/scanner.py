"""
媒体库扫描：识别电影目录中的蓝光原盘与单文件视频，并给出标题、年份、版本身份。

扫描以“电影目录”为单位：媒体库根目录或分类目录下的一级子目录视为一部电影；
仅当一级子项直接是 BDMV 数据目录或视频文件时，才把该层当作电影层。
"""

import os
import re
import shutil
from pathlib import Path
from threading import Event
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.sdk.logging import logger
from app.sdk.media import MetaInfo, MetaInfoPath, NfoReader

from . import disc

# 视为“单文件视频”的正片扩展名（不含 strm、iso 等特殊载体）
VIDEO_EXTENSIONS = {
    ".mkv", ".mp4", ".m4v", ".avi", ".ts", ".m2ts", ".mov",
    ".wmv", ".flv", ".mpg", ".mpeg", ".rmvb", ".webm",
}
# 蓝光镜像扩展名：ISO 原盘（整盘镜像）按原盘同等对待，与视频文件一起参与重复比对
ISO_EXTENSIONS = {".iso"}
# 载体类型：BDMV 原盘目录、ISO 原盘镜像、单文件视频
KIND_BLURAY = "bluray"
KIND_ISO = "iso"
KIND_FILE = "file"
# 原盘类载体（目录原盘与 ISO 镜像），规则判定时同样视为蓝光原盘
DISC_KINDS = (KIND_BLURAY, KIND_ISO)
# 非原盘类载体（普通视频文件）
FILE_KINDS = (KIND_FILE,)
KIND_LABELS = {
    KIND_BLURAY: "蓝光原盘",
    KIND_ISO: "ISO原盘镜像",
    KIND_FILE: "单文件视频",
}
# 媒体服务器生成目录、原盘内部结构与常见花絮目录，扫描时跳过
IGNORED_DIR_NAMES = {
    "bdmv", "certificate", "stream", "clipinf", "playlist", "backup",
    "meta", "auxdata", "playitem", "javacli", "jar",
    "extrafanart", "extrathumbs", "behind the scenes", "deleted scenes",
    "interviews", "scenes", "shorts", "trailers", "trailer", "featurettes",
    "samples", "sample", "extras", "#recycle", "@eadir", "lost+found",
    "specials", "season 0",
}
# 蓝光原盘的结构目录（媒体库实测出现过的形态）
BLURAY_STRUCTURE_DIRS = (
    "BDMV", "CERTIFICATE", "MAKEMKV", "AACS", "FAB!", "ANY!", "BDSVM", "BDJO", "EXTRA", "EXT",
    "HVDVD_TS",
)
# 原盘目录内属于原盘自身的文件：NFO 与 disc.inf
BLURAY_STRUCTURE_FILES = (".nfo", ".inf")
# 原盘专属素材前缀（BDMV-poster.jpg 等）
BLURAY_STRUCTURE_FILE_PREFIX = "bdmv"
# 花絮/样片等附属视频的关键词：出现在片名之后（如 `片名 (1996) 1080p AC3-trailer.webm`）时不是正片
EXTRA_VIDEO_KEYWORDS = (
    "trailer", "teaser", "sample", "featurette", "featurettes",
    "behindthescenes", "behindthescene", "behind the scenes",
    "deletedscenes", "deleted-scenes", "deleted scenes", "bloopers", "interview", "interviews",
    "预告", "花絮", "特辑", "片花", "样片", "删减片段",
)
# 只在词首判定为附属视频的词：片名可能以它们开头（如 Trailernight），必须保留
EXTRA_VIDEO_PREFIX_WORDS = ("sample", "trailer", "teaser")
# 附属视频与同目录主版本的大小比：小于主版本的该比例即视为花絮/样片
EXTRA_VIDEO_SIZE_RATIO = 0.05
# BDMV 正片数据目录与原盘正片最小体积（字节）
BDMV_STREAM_DIR = "STREAM"
BDMV_MIN_MEDIA_BYTES = 1024 * 1024 * 1024
# 转封装中间文件名中的标识片段（.<片名>.remuxing.mkv）
REMUXING_MARKER = ".remuxing."
# 外挂字幕后缀：原盘目录内的字幕同样保留
SUBTITLE_EXTENSIONS = (".srt", ".ass", ".ssa", ".sup", ".sub", ".idx", ".vtt", ".smi", ".sami", ".ttml")

# 明确不是电影的电视类目录，扫描电影库时整目录跳过
NON_MOVIE_CATEGORIES = {"剧集", "动画剧集", "纪录片剧集", "综艺", "季", "season", "specials"}
# 原盘目录名中的载体描述词
BLURAY_WORDS = re.compile(
    r"(?i)(\b1080[pi]\b|\b2160p?\b|\b4k\b|\buhd\b|blu-?ray|\bbdmv\b|\bbd\b|"
    r"\bbd25\b|\bbd50\b|\bbd66\b|\bbd100\b|complete|minibd|原盘|蓝光|iso)"
)
# 版本身份标签（存在多个版本时不做自动取舍）
VERSION_PATTERNS: Sequence[Tuple[str, str]] = (
    ("导演剪辑版", r"(?i)(director'?s?[ ._-]?cut|导演剪辑|导演版|dc版)"),
    ("加长版", r"(?i)(extended|加长版|extended[ ._-]?edition)"),
    ("终极版", r"(?i)(ultimate[ ._-]?edition|终极版)"),
    ("最终版", r"(?i)(final[ ._-]?cut|最终版)"),
    ("剧场版", r"(?i)(theatrical|剧场版)"),
    ("未分级", r"(?i)(unrated|未分级)"),
    ("重制版", r"(?i)(remastered|修复版|重制版)"),
    ("4K修复", r"(?i)(4k[ ._-]?restor|4k修复)"),
    ("IMAX", r"(?i)\bimax\b"),
    ("Criterion", r"(?i)(criterion|cc标准收藏)"),
    ("特别版", r"(?i)(special[ ._-]?edition|特别版)"),
    ("周年纪念", r"(?i)(anniversary|周年)"),
)
# 分卷/上下集标识
PART_PATTERN = re.compile(r"(?i)(?<![a-z0-9])(part[ ._-]?\d+|cd[ ._-]?\d+|disc[ ._-]?\d+|dvd\d+|上集|下集|上部|下部|前篇|后篇)(?![a-z0-9])")
YEAR_PATTERN = re.compile(r"(19\d{2}|20\d{2})")
NFO_SOURCE_XPATHS = {
    "tmdb": (
        "uniqueid[@type='Tmdb']",
        "uniqueid[@type='tmdb']",
        "uniqueid[@type='TMDB']",
        "tmdbid",
    ),
    "imdb": (
        "uniqueid[@type='Imdb']",
        "uniqueid[@type='imdb']",
        "uniqueid[@type='IMDB']",
        "imdbid",
    ),
    "tvdb": (
        "uniqueid[@type='Tvdb']",
        "uniqueid[@type='tvdb']",
        "uniqueid[@type='TVDB']",
        "tvdbid",
    ),
}


class LibraryEntry:
    """媒体库中的一个电影版本条目（蓝光原盘目录、ISO 原盘镜像或单文件视频）。"""

    def __init__(
        self,
        path: Path,
        kind: str,
        size: int,
        signature: str,
        meta: Optional[Any] = None,
        title: Optional[str] = None,
        year: Optional[str] = None,
        version_label: Optional[str] = None,
        part: Optional[str] = None,
        folder: Optional[Path] = None,
        media_source: Optional[str] = None,
        media_id: Optional[str] = None,
        duration: Optional[float] = None,
    ) -> None:
        """
        初始化条目。

        :param path: 版本对应的目录或文件路径
        :param kind: `bluray` 表示蓝光原盘目录，`iso` 表示 ISO 原盘镜像，`file` 表示单文件视频
        :param size: 版本体积（字节）
        :param signature: 参与规则比对的标题文本
        :param meta: 识别得到的元信息
        :param title: 媒体标题
        :param year: 发行年份
        :param version_label: 版本身份标签
        :param part: 分卷标识
        :param folder: 所属电影目录
        :param media_source: 媒体数据源
        :param media_id: 数据源原生 ID
        :param duration: 视频时长（秒）
        """
        self.path = path
        self.kind = kind
        self.size = size
        self.signature = signature
        self.meta = meta
        self.title = title or ""
        self.year = year
        self.version_label = version_label
        self.part = part
        self.folder = folder or (path.parent if path.is_file() else path)
        self.media_source = media_source
        self.media_id = media_id
        self.duration = duration
        # 原盘条目实际要清理的结构路径
        self.disc_paths: List[Path] = []
        # 原盘目录内必须保留的路径（成品视频、字幕），清理时逐项排除
        self.keep_paths: List[Path] = []
        # 原盘自身技术信息（BDMV 流信息），用于补全记录缺失的规格
        self.tech_texts: List[str] = []
        # 以下字段由记录解析阶段填充
        self.record: Optional[Any] = None
        self.record_texts: List[str] = []
        self.record_priority: int = 9
        self.record_basis: str = "文件特征估算"
        self.record_origin: Optional[str] = None

    @property
    def identity_key(self) -> str:
        """
        返回用于同名比对的标题标识。

        :return: 归一化标题
        """
        return LibraryScanner.normalize_title(self.title)

    @property
    def label(self) -> str:
        """
        返回版本类型与体积描述。

        :return: 展示文本
        """
        kind = KIND_LABELS.get(self.kind, KIND_LABELS[KIND_FILE])
        return f"{kind} {LibraryScanner.format_size(self.size)}"

    @property
    def is_disc(self) -> bool:
        """
        判断条目是否为原盘类载体（BDMV 原盘目录或 ISO 原盘镜像）。

        :return: 原盘类载体返回 True
        """
        return self.kind in DISC_KINDS

    def cleanup_label(self) -> str:
        """
        返回淘汰该版本时实际删除的范围描述。

        :return: 清理范围文本
        """
        paths = self.cleanup_paths()
        if not paths:
            return "无"
        if self.kind == KIND_BLURAY and paths == [self.path]:
            return f"{self.path}（整个目录）"
        if self.kind == KIND_BLURAY:
            names = "、".join(item.name for item in paths)
            return f"{names}（保留电影目录内其他文件）"
        if len(paths) == 1:
            return self.path.name
        names = "、".join(item.name for item in paths[1:])
        return f"{self.path.name}（同时删除 {names}）"

    def cleanup_paths(self) -> List[Path]:
        """
        返回清理该版本时需要删除的路径。

        原盘只删除结构目录与原盘素材，单文件删除视频与其专属 NFO/图片，字幕一律保留。
        ISO 镜像没有目录结构，删除镜像文件本身。

        :return: 待删除路径列表
        """
        if self.kind != KIND_BLURAY:
            paths = [self.path]
            paths.extend(self.__file_sidecars())
            return [item for item in paths if item.exists()]
        if self.disc_paths:
            keep = self.keep_paths or []

            def protected(item: Path) -> bool:
                """判断路径是否落在需要保留的成品或字幕上。"""
                for keep_path in keep:
                    if item == keep_path:
                        return True
                    try:
                        if item.is_relative_to(keep_path) or keep_path.is_relative_to(item):
                            return True
                    except (OSError, ValueError):
                        continue
                return False

            return [item for item in self.disc_paths if item.exists() and not protected(item)]
        return [self.path]

    def __file_sidecars(self) -> List[Path]:
        """
        返回单文件视频的同名附属文件（专属 NFO 与图片）。

        同一部电影的另一个正片版本（其他视频或 ISO 镜像）不算附属文件，
        避免淘汰 ISO 时连带删除要保留的 MKV。

        :return: 附属文件路径列表
        """
        stem = self.path.stem
        if not stem:
            return []
        try:
            children = list(self.path.parent.iterdir())
        except OSError:
            return []
        result: List[Path] = []
        for child in children:
            if not child.is_file() or child == self.path:
                continue
            name = child.name
            if not name.startswith(f"{stem}.") and not name.startswith(f"{stem}-"):
                continue
            suffix = child.suffix.casefold()
            # 其他正片载体（视频、ISO 镜像）属于另一版本，绝不作为附属文件删除
            if suffix in VIDEO_EXTENSIONS or suffix in ISO_EXTENSIONS:
                continue
            if suffix == self.path.suffix.casefold():
                continue
            # 字幕不属于某一版本，始终保留
            if suffix in SUBTITLE_EXTENSIONS:
                continue
            result.append(child)
        return result

    @property
    def size_text(self) -> str:
        """
        返回易读体积。

        :return: 体积文本
        """
        return LibraryScanner.format_size(self.size)

    @property
    def path_candidates(self) -> List[Path]:
        """
        返回整理记录可能记录的目标路径候选。

        :return: 路径候选列表
        """
        if self.kind == KIND_BLURAY:
            return [self.path, self.path / "BDMV"]
        return [self.path, self.folder]

    @property
    def version_label_safe(self) -> str:
        """
        返回非空版本身份标签。

        :return: 版本身份标签
        """
        return self.version_label or "标准版"

    def signature_texts(self) -> List[str]:
        """
        返回参与规则比对的全部标题文本。

        :return: 标题列表
        """
        texts = [self.signature]
        parent = self.folder.name if self.folder else ""
        if parent and parent not in texts:
            texts.append(parent)
        return [text for text in texts if text]

    def to_dict(self) -> Dict[str, Any]:
        """
        序列化条目信息用于页面展示。

        :return: 条目字典
        """
        return {
            "kind": self.kind,
            "path": str(self.path),
            "size": self.size_text,
            "title": self.title,
            "year": self.year,
            "media_source": self.media_source,
            "media_id": self.media_id,
            "signature": self.signature,
        }


class LibraryScanner:
    """扫描媒体库，产出可直接比对优先级的电影版本条目。"""

    def __init__(self, exclude_paths: Optional[List[str]] = None) -> None:
        """
        初始化扫描器。

        :param exclude_paths: 需要跳过的目录
        """
        self._exclude = [Path(path) for path in (exclude_paths or []) if path]

    @staticmethod
    def normalize_title(title: Optional[str]) -> str:
        """
        归一化标题用于同名比对。

        :param title: 原始标题
        :return: 仅保留字母与数字的小写标题
        """
        if not title:
            return ""
        return "".join(char for char in str(title).casefold() if char.isalnum())

    @staticmethod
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

    @staticmethod
    def is_temp_video(name: str) -> bool:
        """
        判断是否为其他进程写入中的临时视频文件。

        只排除 BDMV 原盘转封装实际产生的中间文件名（`.<片名>.remuxing.mkv`）。
        常见正式命名如 `Movie.2020.2160p.BluRay.REMUX.mkv` 中的 `REMUX` 属于
        片名的一部分，不能作为临时文件排除，因此只匹配完整的 `.remuxing.` 片段。

        :param name: 文件或目录名称
        :return: 是临时文件时返回 True
        """
        text = (name or "").strip().casefold()
        if not text:
            return False
        # 转封装中间文件：.<stem>.remuxing.mkv
        if text.startswith(".") and ".remuxing." in text:
            return True
        # 兜底：带前导点的任意视频文件名，避免其他写盘产物被当作正片
        return text.startswith(".")

    @staticmethod
    def is_remuxing_file(name: str) -> bool:
        """
        判断是否为 BDMV 转封装只写了一半的中间文件（`.<片名>.remuxing.mkv`）。

        这类文件不是成品版本，既不能作为版本候选参与比对，也不能在稳定期判断时
        被排除，否则转封装进行中会被误判为“目录已稳定”，把中间文件当成重复版本。

        :param name: 文件或目录名称
        :return: 是转封装中间文件时返回 True
        """
        return REMUXING_MARKER in (name or "").strip().casefold()

    @staticmethod
    def is_extra_video(name: str) -> bool:
        """
        判断是否为预告片、样片等附属视频。

        命名位置不固定：样片常以 `sample`/`trailer` 开头，但更多媒体库使用
        `片名 (年份) 1080p AC3-trailer.webm` 这类后缀写法。因此只要文件名里出现
        独立出现的关键词片段（以分隔符或词边界隔开）就判定为附属视频，
        避免把 `Trailernight.2020.mkv` 这类片名误杀。

        :param name: 文件或目录名称（可含扩展名）
        :return: 附属视频时返回 True
        """
        text = (name or "").strip().casefold()
        if not text:
            return False
        stem = Path(text).stem if Path(text).suffix else text
        # 词首判定只接受完整单词：`Sample001`、`trailer 1080p` 成立，`Trailernight` 不成立
        if re.match(r"^(?:sample|trailer|teaser)(?![a-z0-9])", stem) or re.match(r"^sample\d+$", stem):
            return True
        # 开头关键词后跟随分辨率等标记时同样成立（`trailer.1080p`、`sample-4k`）
        if re.match(r"^(?:sample|trailer|teaser)[ ._-]+\d{3,4}[pi]", stem):
            return True
        for keyword in EXTRA_VIDEO_KEYWORDS:
            if re.search(rf"(?:^|[^a-z0-9])(?:{re.escape(keyword)})(?![a-z0-9])", text):
                return True
        return False

    @staticmethod
    def ignore_name(name: str) -> bool:
        """
        判断目录或文件是否应跳过。

        ISO 镜像文件名本身含 `iso` 关键词，不能因为原盘描述词被跳过，
        否则 `xxx.ISO` 形式的镜像会被忽略。

        :param name: 名称
        :return: 是否跳过
        """
        text = (name or "").strip()
        if text.casefold().endswith("iso"):
            text = text[:-3].rstrip(" ._-")
        return not text or text.startswith(".") or text.casefold() in IGNORED_DIR_NAMES

    @staticmethod
    def is_library_root(root: Path) -> bool:
        """
        判断目录更像媒体库根目录（或分类目录）而不是电影目录。

        :param root: 待判断目录
        :return: 一级子项直接是 BDMV 数据目录或视频文件时返回 True
        """
        try:
            for child in root.iterdir():
                if child.is_dir():
                    if child.name.casefold() == "bdmv":
                        return True
                else:
                    return True
        except OSError:
            return False
        return False

    def scan_root(self, root: Path, as_root: bool, stop: Optional[Event] = None) -> List[LibraryEntry]:
        """
        扫描一个媒体库或分类目录。

        :param root: 根目录
        :param as_root: 是否把一级子目录当作电影目录
        :param stop: 停止信号
        :return: 电影版本条目列表
        """
        entries: List[LibraryEntry] = []
        if not root or not root.is_dir():
            return entries
        # 整库根目录下散落的 ISO 镜像归组到其所在目录，避免同一部电影的多个版本各自成组
        loose: Dict[Path, List[LibraryEntry]] = {}
        try:
            children = sorted(root.iterdir())
        except OSError as err:
            logger.warning(f"重复清理：读取目录 {root} 失败 {err}")
            return entries
        for child in children:
            if stop is not None and stop.is_set():
                break
            if self._excluded(child):
                continue
            if as_root:
                if self.ignore_name(child.name):
                    continue
                entries.extend(self.scan_movie_dir(child))
            elif child.is_file() and child.suffix.lower() in ISO_EXTENSIONS:
                entry = self.__build_iso_entry(child)
                if entry:
                    loose.setdefault(child.parent, []).append(entry)
            elif child.is_file() and child.suffix.lower() in VIDEO_EXTENSIONS:
                entry = self.__build_file_entry(child)
                if entry:
                    entries.append(entry)
        for group in loose.values():
            entries.extend(group)
        return entries

    def scan_movie_dir(self, movie_dir: Path) -> List[LibraryEntry]:
        """
        扫描一部电影目录，返回其中的原盘与单文件版本。

        :param movie_dir: 电影目录
        :return: 版本条目列表
        """
        entries: List[LibraryEntry] = []
        if not movie_dir.exists():
            return entries
        if movie_dir.is_file():
            entry = (
                self.__build_iso_entry(movie_dir)
                if movie_dir.suffix.lower() in ISO_EXTENSIONS
                else self.__build_file_entry(movie_dir)
            )
            return [entry] if entry else []
        if self.ignore_name(movie_dir.name):
            return entries
        if self.is_invalid_disc_shell(movie_dir):
            # 只剩 CERTIFICATE 等原盘结构目录、已无 BDMV 的目录是删除后的残壳，
            # 扫到这种中间状态时不能把其中的成品视频当成“重复版本”
            return entries
        # 原盘必须存在 BDMV 数据目录；仅残留 CERTIFICATE 的目录是被删过的残缺原盘，不参与比对
        try:
            is_disc = (movie_dir / "BDMV").is_dir()
        except OSError:
            return entries
        identity = self.__read_identity(movie_dir)
        duration = self.__read_duration(movie_dir)
        if iso_entry := self.__build_iso_entry_for_dir(movie_dir, identity, duration):
            # ISO 镜像与目录原盘属于同一种载体形态，目录内同时存在两份原盘时交给规则层判定
            entries.append(iso_entry)
        if is_disc:
            bluray_entry = self.__build_bluray_entry(movie_dir, identity, duration)
            # 原盘没有正片数据说明 BDMV 已空、正在删除或只有目录骨架（转封装收尾阶段），
            # 不能再把它当成有效版本参与比对，否则会误判“保留空原盘、淘汰成品”
            if bluray_entry and self.has_disc_media(movie_dir):
                entries.append(bluray_entry)
                bluray_entry.keep_paths = self.keep_paths(movie_dir)
            elif bluray_entry:
                logger.info(
                    "重复清理：%s 的 BDMV 没有正片数据（%s），不参与比对",
                    movie_dir, bluray_entry.size_text,
                )
        videos = self.__list_movies(movie_dir)
        for video in videos:
            entry = self.__build_file_entry(video, movie_dir, identity, duration)
            if entry:
                entries.append(entry)
        return entries

    @staticmethod
    def has_disc_media(folder: Path) -> bool:
        """
        判断蓝光原盘目录是否仍持有可用的正片数据。

        以 `BDMV/STREAM` 内 m2ts 的总字节数为准：目录被删空、只剩 BDMV 骨架
        （PLAYLIST/CLIPINF 等小文件）时视为无效原盘，不能参与“保留原盘”的判定。

        :param folder: 原盘目录
        :return: 正片数据达到阈值时返回 True
        """
        stream_dir = folder / "BDMV" / BDMV_STREAM_DIR
        try:
            if not stream_dir.is_dir():
                return False
            total = 0
            for item in stream_dir.iterdir():
                try:
                    if item.is_file():
                        total += item.stat().st_size
                except OSError:
                    continue
                if total >= BDMV_MIN_MEDIA_BYTES:
                    return True
        except OSError:
            return False
        return total >= BDMV_MIN_MEDIA_BYTES

    @staticmethod
    def is_invalid_disc_shell(folder: Path) -> bool:
        """
        判断电影目录是否为只剩原盘结构目录、已无 BDMV 的残壳。

        :param folder: 电影目录
        :return: 只有原盘结构目录（CERTIFICATE/MAKEMKV 等）且没有 BDMV 时返回 True
        """
        try:
            if (folder / "BDMV").is_dir():
                return False
            names = {item.name.casefold() for item in folder.iterdir() if item.is_dir()}
        except OSError:
            return False
        if not names:
            return False
        structural = {name.casefold() for name in BLURAY_STRUCTURE_DIRS}
        return names <= structural

    def __build_bluray_entry(
        self,
        folder: Path,
        identity: Optional[Tuple[str, str]],
        duration: Optional[float],
    ) -> LibraryEntry:
        """
        构建蓝光原盘条目。

        :param folder: 原盘目录
        :param identity: NFO 中的媒体身份
        :param duration: 影片时长（秒）
        """
        name = folder.name
        parent_name = folder.parent.name
        meta = MetaInfo(name)
        title = self.__guess_title(name, parent_name, meta)
        year = self.__guess_year(name, parent_name, meta, title)
        entry = LibraryEntry(
            path=folder,
            kind="bluray",
            size=self.__dir_size(folder),
            signature=name if title and self.normalize_title(title) in self.normalize_title(name) else name,
            meta=meta,
            title=title,
            year=year,
            version_label=self.__version_label(" ".join([name, parent_name])),
            part=self.__part_label(" ".join([name, parent_name])),
            folder=folder,
            media_source=identity[0] if identity else None,
            media_id=identity[1] if identity else None,
            duration=duration,
        )
        entry.disc_paths = self.disc_structure_paths(folder, entry.title or title)
        entry.tech_texts = self.__disc_tech_texts(folder)
        return entry

    def __disc_tech_texts(self, folder: Path) -> List[str]:
        """
        读取原盘 BDMV 流信息，构造技术描述文本。

        :param folder: 原盘目录
        :return: 技术描述文本列表
        """
        texts: List[str] = []
        stream_dir = folder / "BDMV" / "STREAM"
        if not stream_dir.is_dir():
            return texts
        widths: set[int] = set()
        codecs: set[str] = set()
        try:
            files = sorted(stream_dir.glob("*.nfo"))[:8]
        except OSError:
            return texts
        if not files:
            # 没有 MediaInfo 导出的 nfo 时，按大小取正片 m2ts 文件名（通常带分辨率/编码/编码级信息）
            try:
                candidates = [item for item in stream_dir.iterdir()
                              if item.suffix.casefold() in {".m2ts", ".mts"}]
            except OSError:
                candidates = []
            candidates.sort(key=lambda item: self.__safe_size(item), reverse=True)
            texts.append(" ".join(item.stem for item in candidates[:1]))
        for path in files:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for match in re.finditer(r"<width>(\d+)</width>", content):
                widths.add(int(match.group(1)))
            for match in re.finditer(r"<(?:mi)?codec>([^<]+)</(?:mi)?codec>", content):
                codecs.add(match.group(1).strip().casefold())
        for width in widths:
            if width >= 3800:
                texts.append("2160p 4k uhd")
            elif width >= 1900:
                texts.append("1080p")
            elif width >= 1200:
                texts.append("720p")
        for codec in codecs:
            if codec in {"hevc", "h265", "h 265"}:
                texts.append("hevc")
            elif codec in {"h264", "avc", "h 264"}:
                texts.append("h264")
            elif codec in {"vc-1", "vc 1"}:
                texts.append("vc 1")
            elif codec in {"mpeg2", "mpeg-2"}:
                texts.append("mpeg 2")
        return texts

    def __build_file_entry(
        self,
        video: Path,
        movie_dir: Optional[Path] = None,
        identity: Optional[Tuple[str, str]] = None,
        duration: Optional[float] = None,
    ) -> Optional[LibraryEntry]:
        """
        构建单文件视频条目。

        :param video: 视频文件
        :param movie_dir: 所属电影目录
        :param identity: NFO 中的媒体身份
        :param duration: 影片时长（秒）
        :return: 版本条目，无法识别时返回 None
        """
        try:
            size = video.stat().st_size
        except OSError as err:
            logger.warning(f"重复清理：读取文件 {video} 失败 {err}")
            return None
        meta = MetaInfoPath(video)
        folder = movie_dir or video.parent
        title = self.__guess_title(video.stem, folder.name, meta)
        year = self.__guess_year(video.stem, folder.name, meta, title)
        return LibraryEntry(
            path=video,
            kind="file",
            size=size,
            signature=video.stem,
            meta=meta,
            title=title,
            year=year,
            version_label=self.__version_label(" ".join([video.stem, folder.name])),
            part=self.__part_label(video.stem),
            folder=folder,
            media_source=identity[0] if identity else None,
            media_id=identity[1] if identity else None,
            duration=duration,
        )

    def __build_iso_entry_for_dir(
        self,
        movie_dir: Path,
        identity: Optional[Tuple[str, str]],
        duration: Optional[float],
    ) -> Optional[LibraryEntry]:
        """
        在电影目录内查找 Blue-ray ISO 镜像并构建条目。

        只在电影目录自身与一层子目录中查找，跳过原盘结构目录与花絮目录，
        与正片视频文件的收集范围保持一致。

        :param movie_dir: 电影目录
        :param identity: NFO 中的媒体身份
        :param duration: 影片时长（秒）
        :return: ISO 条目，目录内没有镜像时返回 None
        """
        videos = self.__list_movies(movie_dir, ISO_EXTENSIONS)
        if not videos:
            return None
        if len(videos) > 1:
            # 目录内存在多个镜像（如 CD/DISC 分卷）时无法判断哪一个是正片，保持原行为不参与比对
            logger.info(
                "重复清理：目录 %s 内存在 %d 个 ISO 镜像，跳过自动比对",
                movie_dir, len(videos),
            )
            return None
        return self.__build_iso_entry(videos[0], movie_dir, identity, duration)

    def __build_iso_entry(
        self,
        image: Path,
        movie_dir: Optional[Path] = None,
        identity: Optional[Tuple[str, str]] = None,
        duration: Optional[float] = None,
    ) -> Optional[LibraryEntry]:
        """
        构建 ISO 蓝光镜像条目。

        ISO 属于整盘镜像，与 BDMV 原盘目录同样视为蓝光原盘载体：
        标题、年份、版本身份优先取镜像文件名，`iso` 关键词会被清理，
        因此同目录的 `电影.iso` 与 `电影.mkv` 会归入同一组参与比对。

        :param image: ISO 镜像文件
        :param movie_dir: 所属电影目录
        :param identity: NFO 中的媒体身份
        :param duration: 影片时长（秒）
        :return: 版本条目，读取失败时返回 None
        """
        try:
            size = image.stat().st_size
        except OSError as err:
            logger.warning(f"重复清理：读取文件 {image} 失败 {err}")
            return None
        if size <= 0:
            # 空文件通常是下载或复制尚未写完的中间状态，不能作为有效版本参与比对
            return None
        meta = MetaInfoPath(image)
        folder = movie_dir or image.parent
        title = self.__guess_title(image.stem, folder.name, meta)
        year = self.__guess_year(image.stem, folder.name, meta, title)
        return LibraryEntry(
            path=image,
            kind=KIND_ISO,
            size=size,
            signature=image.stem,
            meta=meta,
            title=title,
            year=year,
            version_label=self.__version_label(" ".join([image.stem, folder.name])),
            part=self.__part_label(image.stem),
            folder=folder,
            media_source=identity[0] if identity else None,
            media_id=identity[1] if identity else None,
            duration=duration,
        )

    def __list_movies(self, folder: Path, extensions: set[str] = None) -> List[Path]:
        """
        列出电影目录中的正片文件（视频或 ISO 镜像）。

        只在电影目录内与一层子目录中查找正片，跳过蓝光结构、花絮目录和原盘子目录，
        避免进入 CD1/CD2、Extras 等目录，也避免在大型原盘目录上做全量递归。

        :param folder: 电影目录
        :param extensions: 参与收集的扩展名集合，默认按单文件视频扩展名收集
        :return: 文件列表
        """
        wanted = extensions or VIDEO_EXTENSIONS
        videos: List[Path] = []
        if not folder.is_dir():
            return videos

        def collect(current: Path, depth: int) -> None:
            """按深度收集正片视频。"""
            try:
                children = sorted(current.iterdir())
            except OSError:
                return
            for item in children:
                if item.is_dir():
                    if depth >= 1 or self.ignore_name(item.name):
                        continue
                    if (item / "BDMV").is_dir():
                        continue
                    collect(item, depth + 1)
                    continue
                # 跳过隐藏文件与其他进程写入中的临时产物：
                # BDMV 转封装会写 .<文件名>.remuxing.mkv，未加这一步会被误判为本片的重复版本
                if self.ignore_name(item.name) or self.is_temp_video(item.name):
                    continue
                if item.suffix.lower() not in wanted:
                    continue
                if self.is_extra_video(item.name):
                    continue
                videos.append(item)

        collect(folder, 0)
        if len(videos) > 1:
            videos = self.__drop_small_extras(videos)
        return videos

    @staticmethod
    def __drop_small_extras(videos: Sequence[Path]) -> List[Path]:
        """
        丢弃体积远小于同目录最大正片的视频，兜底过滤命名不规范的样片与花絮。

        只有存在多个候选、且最大文件足够大（至少 1GB）时才启用比例判断，
        避免把分卷等正常小文件误删；只剩一个候选时保持原样。

        :param videos: 正片候选
        :return: 过滤后的候选
        """
        sizes: Dict[Path, int] = {}
        for path in videos:
            try:
                sizes[path] = path.stat().st_size
            except OSError:
                continue
        if not sizes:
            return list(videos)
        largest = max(sizes.values())
        if largest < BDMV_MIN_MEDIA_BYTES:
            return list(videos)
        threshold = largest * EXTRA_VIDEO_SIZE_RATIO
        kept = [path for path in videos if sizes.get(path, 0) >= threshold]
        dropped = [path for path in videos if path not in kept]
        for path in dropped:
            logger.info(
                "重复清理：%s 体积远小于同目录正片，按花絮/样片跳过", path
            )
        return kept or list(videos)

    @staticmethod
    def __read_identity(folder: Path) -> Optional[Tuple[str, str]]:
        """
        从电影目录内 NFO 读取固定媒体身份。

        :param folder: 电影目录
        :return: (数据源, 原生 ID)，无法读取时返回 None
        """
        candidates: List[Path] = []
        for pattern in ("*.nfo", "movie.nfo"):
            try:
                candidates.extend(sorted(folder.glob(pattern)))
            except OSError:
                continue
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
                        text = str(value).strip()
                        if source != "tmdb" or text.isdigit():
                            return source, text
        return None

    @staticmethod
    def __read_duration(folder: Path) -> Optional[float]:
        """
        从电影目录内 NFO 读取影片时长。

        :param folder: 电影目录
        :return: 秒数，无法读取时返回 None
        """
        try:
            nfos = sorted(folder.glob("*.nfo"))[:3]
        except OSError:
            return None
        for nfo in nfos:
            try:
                reader = NfoReader(nfo)
                value = reader.get_element_value("runtime")
            except Exception:
                continue
            if not value:
                continue
            try:
                minutes = float(str(value).strip())
            except ValueError:
                continue
            if minutes > 0:
                return minutes * 60
        return None

    @staticmethod
    def __guess_title(name: str, parent_name: str, meta: Optional[Any]) -> str:
        """
        推断电影标题，优先使用识别结果。

        :param name: 目录名或文件名
        :param parent_name: 上级目录名
        :param meta: 识别得到的元信息
        :return: 电影标题
        """
        title = getattr(meta, "name", None) if meta else None
        if title and title != name:
            return str(title)
        cleaned = BLURAY_WORDS.sub(" ", str(name or "")).strip(" .-_[]【】()")
        if cleaned:
            return cleaned
        return str(parent_name or name or "")

    def __guess_year(self, name: str, parent_name: str, meta: Optional[Any], title: str) -> Optional[str]:
        """
        推断发行年份，优先使用识别结果。

        :param name: 目录名或文件名
        :param parent_name: 上级目录名
        :param meta: 识别得到的元信息
        :param title: 已推断的标题
        :return: 年份字符串
        """
        year = getattr(meta, "year", None) if meta else None
        if year:
            return str(year)
        for text in (name, parent_name):
            match = YEAR_PATTERN.search(str(text or ""))
            if match:
                return match.group(1)
        return None

    @staticmethod
    def __version_label(text: str) -> str:
        """
        识别版本身份标签。

        :param text: 目录名或文件名组合
        :return: 版本身份标签
        """
        labels = [label for label, pattern in VERSION_PATTERNS if re.search(pattern, text or "")]
        return "、".join(labels) if labels else "标准版"

    @staticmethod
    def __part_label(text: str) -> str:
        """
        识别分卷或上下集标识。

        :param text: 目录名或文件名
        :return: 分卷标识
        """
        match = PART_PATTERN.search(text or "")
        return match.group(1).upper() if match else ""

    def _excluded(self, path: Path) -> bool:
        """
        判断路径是否被排除。

        :param path: 待判断路径
        :return: 是否排除
        """
        for exclude in self._exclude:
            try:
                if path == exclude or path.is_relative_to(exclude):
                    return True
            except (OSError, ValueError):
                continue
        return False

    @staticmethod
    def __dir_size(folder: Path) -> int:
        """
        统计蓝光原盘的媒体数据体积。

        只统计正片数据目录（BDMV），跳过 CERTIFICATE、Java 等非媒体内容。

        :param folder: 原盘目录或普通目录
        :return: 字节数
        """
        target = folder / "BDMV" if (folder / "BDMV").is_dir() else folder
        total = 0
        for current, dirs, files in os.walk(target):
            dirs[:] = [name for name in dirs if name.casefold() not in {"javacli", "jar", "auxdata"}]
            for name in files:
                try:
                    total += (Path(current) / name).stat().st_size
                except OSError:
                    continue
        return total

    @staticmethod
    def __safe_size(path: Path) -> int:
        """
        读取文件大小，失败时返回 0。

        :param path: 文件路径
        :return: 字节数
        """
        try:
            return path.stat().st_size
        except OSError:
            return 0

    def keep_paths(self, folder: Path) -> List[Path]:
        """
        返回原盘目录中必须保留的路径（正片视频与字幕）。

        清理原盘时只删除结构目录与原盘素材；目录内的成品视频与字幕属于
        另一个版本，必须逐项排除，避免“淘汰原盘”时连带删除要保留的成品。

        :param folder: 电影（原盘）目录
        :return: 需要保留的路径列表
        """
        keep: List[Path] = list(self.__list_movies(folder))
        try:
            children = list(folder.iterdir())
        except OSError:
            return keep
        for child in children:
            if child.is_file() and not self.ignore_name(child.name) \
                    and child.suffix.casefold() in SUBTITLE_EXTENSIONS:
                keep.append(child)
            elif child.is_dir() and child not in keep:
                # 子目录中的成品视频（如 ISO 镜像目录）整体保留，不做结构判断
                if not self.ignore_name(child.name) and self.__list_movies(child):
                    keep.append(child)
        return keep

    @staticmethod
    def disc_structure_paths(folder: Path, title: str = "") -> List[Path]:
        """
        返回原盘目录中属于蓝光原盘结构的路径。

        :param folder: 电影（原盘）目录
        :param title: 媒体标题
        :return: 待清理的结构路径列表
        """
        paths: List[Path] = []
        try:
            children = list(folder.iterdir())
        except OSError:
            children = []
        upper_dirs = {name.upper() for name in BLURAY_STRUCTURE_DIRS}
        for child in children:
            if child.is_dir() and (child.name.upper() in upper_dirs or LibraryScanner.__is_disc_structure_dir(child)):
                paths.append(child)
        for child in children:
            if not child.is_file():
                continue
            suffix = child.suffix.casefold()
            stem = child.stem.casefold()
            if stem.startswith(BLURAY_STRUCTURE_FILE_PREFIX) and suffix not in SUBTITLE_EXTENSIONS:
                paths.append(child)
                continue
            if suffix == ".inf":
                paths.append(child)
                continue
            if suffix in BLURAY_STRUCTURE_FILES and suffix == ".nfo":
                if LibraryScanner.nfo_belongs_to_disc(child, folder):
                    paths.append(child)
        return paths

    @staticmethod
    def __is_disc_structure_dir(folder: Path) -> bool:
        """
        按内容特征判断目录是否属于原盘结构（CPSUnit*.cci / Content*.cer / disc.bbd）。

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
            if name == "backup" and (folder / "disc.bbd").exists():
                return True
        return False

    @staticmethod
    def nfo_belongs_to_disc(nfo: Path, folder: Path) -> bool:
        """
        判断目录内的 NFO 是否属于原盘本身（需与电影目录同名）。

        :param nfo: NFO 文件
        :param folder: 电影目录
        :return: 属于原盘时返回 True
        """
        nfo_stem = LibraryScanner.normalize_title(nfo.stem)
        folder_stem = LibraryScanner.normalize_title(folder.name)
        return bool(nfo_stem and folder_stem and nfo_stem == folder_stem)

def orphan_nfo_files(folder: Path) -> List[Path]:
    """
    找出电影目录里“没有对应视频文件”的多余 NFO。

    判定规则（只删除明确冗余的，不做猜测）：
    - 目录内存在正片视频或原盘结构时，以正片文件名为基准；
    - 与正片同名的 `<正片名>.nfo` 保留（它是这个版本的 NFO）；
    - 其余 NFO 若去掉末尾的分辨率/编码/音频规格后仍与正片同名，说明是旧版本残留，判为冗余；
    - 若目录内没有任何正片，则不处理（可能是纯元数据目录，避免误删）。

    :param folder: 电影目录
    :return: 可删除的 NFO 路径列表
    """
    if not folder.is_dir():
        return []
    try:
        children = list(folder.iterdir())
    except OSError:
        return []
    videos = [
        child for child in children
        if child.is_file() and child.suffix.casefold() in VIDEO_EXTENSIONS.union(ISO_EXTENSIONS)
    ]
    has_disc = (folder / "BDMV").is_dir()
    if not videos and not has_disc:
        return []
    # 正片基准名：单文件取文件名主干；纯原盘目录用目录名
    bases = {video.stem.casefold() for video in videos}
    bases.add(folder.name.casefold())
    killable: List[Path] = []
    for child in children:
        if not child.is_file() or child.suffix.casefold() != ".nfo":
            continue
        stem = child.stem.casefold()
        if stem in bases:
            # 与正片同名的 NFO 属于当前版本，保留
            continue
        normalized = _strip_spec_suffix(stem)
        if normalized in bases and normalized != stem:
            killable.append(child)
    return killable


# NFO 文件名里常见的规格片段：1080p / 2160p / 4k / x265 / DTSHD-MA / TrueHD / Atmos…
_SPEC_TOKEN_RE = re.compile(
    r"(\b\d{3,4}[pi]\b|\b4k\b|\b8k\b|\buhd\b|\b\d{2}bit\b|"
    r"\bh\.?26[45]\b|\bx26[45]\b|\bhevc\b|\bavc\b|"
    r"\bremux\b|\bblu-?ray\b|\bweb-?dl\b|\bwebrip\b|\bhdtv\b|\bbdrip\b|"
    r"\b(dts[- ]?hd([- ]?ma)?|truehd|atmos|dolby|ddp?|eac3|ac3|aac|flac|pcm|lpcm)\b)",
    re.IGNORECASE,
)


def _strip_spec_suffix(stem: str) -> str:
    """
    去掉文件名末尾的规格片段，返回“版本名”基准。

    例如 `下水道 (1957) 1080p PCM` → `下水道 (1957)`。

    :param stem: 文件名主干（不含扩展名）
    :return: 去掉规格后的名称（小写）
    """
    text = str(stem)
    previous = None
    while previous != text:
        previous = text
        text = text.strip()
        # 逐个剥离末尾的规格词，直到不再变化
        text = re.sub(r"[\s._-]*(" + _SPEC_TOKEN_RE.pattern + r")$", "", text, flags=re.IGNORECASE)
    return text.strip().casefold()


class EntryDeleter:
    """清理媒体库中的版本文件。"""

    @staticmethod
    def delete_entry(entry: LibraryEntry) -> bool:
        """
        删除版本条目在媒体库中的目标文件或原盘结构。

        原盘条目位于电影目录本身，目录内可能还有需要保留的单文件视频，
        因此只删除 BDMV/CERTIFICATE/MAKEMKV 等结构目录与原盘自身素材，绝不整体删除电影目录；
        单文件条目删除视频本身，以及以该文件名命名的专属 NFO/图片（字幕一律保留）。

        :param entry: 待删除条目
        :return: 删除后目标不再存在时返回 True
        """
        path = entry.path
        if not path.exists():
            return True
        if entry.kind != "bluray":
            targets = entry.cleanup_paths() or [path]
            for target in targets:
                try:
                    target.unlink(missing_ok=True)
                except OSError as err:
                    logger.error(f"重复清理：删除文件 {target} 失败 {err}")
            remaining = [item for item in targets if item.exists()]
            if remaining:
                logger.warning(
                    "重复清理：文件仍有残留 %s",
                    "、".join(str(item) for item in remaining),
                )
                return False
            return True

        targets = entry.cleanup_paths()
        for target in targets:
            if target == path:
                logger.warning(f"重复清理：原盘结构未识别，跳过删除 {path}")
                return False
            try:
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=True)
                else:
                    target.unlink(missing_ok=True)
            except OSError as err:
                logger.error(f"重复清理：删除原盘结构 {target} 失败 {err}")
        remaining = [item for item in targets if item.exists()]
        if remaining:
            logger.warning(
                "重复清理：原盘结构仍有残留 %s",
                "、".join(str(item) for item in remaining),
            )
            return False
        return True

    @staticmethod
    def remove_empty_parent(path: Path, boundaries: Sequence[Path]) -> None:
        """
        删除目标后清理空的上级电影/分类目录，不越过扫描边界。

        :param path: 已删除的目标路径
        :param boundaries: 允许清理的边界目录
        """
        current = path.parent
        while current and str(current) not in ("", "."):
            if any(current == boundary for boundary in boundaries):
                break
            try:
                if any(current.iterdir()):
                    break
            except OSError:
                break
            logger.info(f"重复清理：删除空目录 {current}")
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent
