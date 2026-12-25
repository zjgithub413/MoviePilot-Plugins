"""
记录解析：把整理记录与下载记录投影为可填充媒体库版本未知事实的来源。

记录优先级：
1. 整理记录的目标路径（含 BDMV 与电影目录）精确命中，判定为“记录优先”；
2. 电影目录内 NFO 媒体身份命中整理记录；
3. 下载记录/整理记录按标题与年份匹配（候选标题全部指向同一部媒体时才算命中），
   传入的标题或年份必须与记录一致，匹配到的规格文本用于补全规则维度。
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.sdk.logging import logger
from app.sdk.media import resolve_media_identity

from .scanner import LibraryEntry, LibraryScanner

# 下载记录中可间接反映资源规格的字段（种子名与副标题包含完整资源描述）
SPEC_KEYS = ("torrent_name", "torrent_description")


def _date_distance(left: str, right: str) -> int:
    """
    计算两个时间字符串的绝对距离（秒）。

    :param left: 时间字符串
    :param right: 时间字符串
    :return: 距离秒数；无法解析时返回一个很大的值
    """
    from datetime import datetime

    def parse(value: str):
        """解析常见时间格式。"""
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(value[:19], fmt)
            except ValueError:
                continue
        return None

    first, second = parse(left), parse(right)
    if first is None or second is None:
        return 10 ** 9
    return abs(int((first - second).total_seconds()))


class _TitleProbe:
    """仅用于按标题匹配下载记录的最小条目视图。"""

    def __init__(self, title: str, year: Optional[str] = None) -> None:
        """
        初始化标题探测对象。

        :param title: 媒体标题
        :param year: 发行年份
        """
        self.title = title
        self.year = year
        self.identity_key = LibraryScanner.normalize_title(title)


class RecordSource:
    """一条可用于填充版本事实的媒体记录。"""

    def __init__(
        self,
        record: Any,
        origin: str,
        media_source: Optional[str] = None,
        media_id: Optional[str] = None,
    ) -> None:
        """
        初始化记录来源。

        :param record: 整理记录或下载记录
        :param origin: 来源说明
        :param media_source: 补充的媒体数据源
        :param media_id: 补充的数据源原生 ID
        """
        self.record = record
        self.origin = origin
        # 同一媒体身份下载记录中的资源规格文本
        self.extra_texts: List[str] = []
        # 是否已用下载记录补全规格（只有补全后规格才可信）
        self.spec_complete: bool = False
        self.media_source = str(media_source) if media_source else None
        self.media_id = str(media_id) if media_id else None
        # 该来源服务的版本条目，用于按版本形态挑选下载记录
        self.entry: Optional[Any] = None

    @property
    def priority(self) -> int:
        """
        返回记录来源的可信度等级，数字越小越可信。

        :return: 可信度等级
        """
        # 原盘转封装记录来自本机实测的转封装结果，可信度与下载记录同级
        if self.origin.startswith("原盘转封装"):
            return 0
        if self.origin.startswith("下载记录") or self.spec_complete:
            return 0
        return 2

    def spec_texts(self) -> List[str]:
        """
        返回可用于补全规则维度的文本。

        :return: 文本列表
        """
        # 外部插件记录（原盘转封装）自带结构化技术文本
        if hasattr(self.record, "spec_texts"):
            try:
                external_texts = list(self.record.spec_texts() or [])
            except Exception as err:
                logger.debug(f"重复清理：读取外部记录文本失败 {err}")
                external_texts = []
            if external_texts:
                return external_texts
        texts: List[str] = list(self.extra_texts)
        for key in SPEC_KEYS:
            value = getattr(self.record, key, None)
            if isinstance(value, str) and value.strip():
                texts.append(value.strip())
        note = getattr(self.record, "note", None)
        if isinstance(note, str) and note.strip():
            texts.append(note.strip())
        elif isinstance(note, dict):
            for value in note.values():
                if isinstance(value, str) and value.strip():
                    texts.append(value.strip())
        return texts


class RecordResolver:
    """按媒体库版本条目解析对应的整理记录与下载记录。"""

    def __init__(self, entries: List[LibraryEntry]) -> None:
        """
        初始化解析器。

        :param entries: 本次扫描得到的全部版本条目
        """
        self._entries = entries
        from app.db.oper.downloadhistory import DownloadHistoryOper
        from app.db.oper.transferhistory import TransferHistoryOper

        self._transfer = TransferHistoryOper()
        self._download = DownloadHistoryOper()
        self._dest_cache: Dict[str, Optional[Any]] = {}
        self._title_cache: Dict[Tuple[str, str], List[Any]] = {}
        self._transfer_identity_cache: Dict[Tuple[str, str], List[Any]] = {}
        self._download_identity_cache: Dict[Tuple[str, str], List[Any]] = {}
        self._download_hash_cache: Dict[str, Optional[Any]] = {}
        # 原盘转封装插件的记录（只读），用于补全音轨、杜比视界与时长
        self._external: List[Any] = []

    def set_external(self, sources: List[Any]) -> None:
        """
        注入外部插件记录（原盘转封装）。

        :param sources: 外部记录列表
        """
        self._external = list(sources or [])

    def external_origin(self, entry: LibraryEntry) -> Optional[str]:
        """
        返回与条目匹配的外部记录说明（找不到时返回 None）。

        :param entry: 版本条目
        :return: 来源说明
        """
        if not self._external:
            return None
        from . import external

        source = external.match(self._external, entry)
        return source.origin if source else None

    def resolve(self, entry: LibraryEntry) -> Tuple[Optional[RecordSource], str]:
        """
        解析单个版本条目的最可信记录来源。

        :param entry: 版本条目
        :return: (记录来源, 说明)
        """
        # 原盘转封装记录描述的是“这部原盘转出了什么成品”，
        # 拿到它就说明该版本规格可信，优先于标题推断
        if self._external:
            from . import external

            matched = external.match(self._external, entry)
            if matched is not None:
                return (
                    self.__bind(RecordSource(matched, matched.origin), entry),
                    f"{matched.origin}命中",
                )
        transfer = self.transfer_by_path(entry)
        if transfer is not None:
            return (
                self.__with_download(
                    self.__bind(RecordSource(
                        transfer, f"整理记录 {transfer.id}", transfer.media_source, transfer.media_id), entry)
                ),
                "整理记录路径命中",
            )

        if entry.media_source and entry.media_id:
            transfer = self.transfer_by_identity(entry.media_source, entry.media_id)
            if transfer is not None:
                return (
                    self.__with_download(
                        self.__bind(RecordSource(
                            transfer, f"整理记录 {transfer.id}", transfer.media_source, transfer.media_id), entry)
                    ),
                    "NFO 媒体身份命中整理记录",
                )
            download = self.download_by_identity(entry.media_source, entry.media_id)
            if download is not None:
                return (
                    self.__bind(RecordSource(
                        download, f"下载记录 {download.id}", download.media_source, download.media_id), entry),
                    "NFO 媒体身份命中下载记录",
                )

        transfer, download = self.match_by_title(entry)
        if transfer is not None:
            return (
                self.__with_download(
                    self.__bind(RecordSource(
                        transfer, f"整理记录 {transfer.id}", transfer.media_source, transfer.media_id), entry)
                ),
                "标题与年份命中整理记录",
            )
        if download is not None:
            return (
                self.__bind(RecordSource(
                    download, f"下载记录 {download.id}", download.media_source, download.media_id), entry),
                "标题与年份命中下载记录",
            )
        return None, "未找到可用于比对的记录，按文件特征估算"

    @staticmethod
    def __bind(source: "RecordSource", entry: LibraryEntry) -> "RecordSource":
        """
        把记录来源绑定到版本条目，供补全规格时按形态挑选下载记录。

        :param source: 记录来源
        :param entry: 版本条目
        :return: 绑定后的来源
        """
        source.entry = entry
        return source

    def with_download_specs(self, source: "RecordSource") -> "RecordSource":
        """
        用同一媒体身份的下载记录补全记录来源的规格文本。

        :param source: 记录来源
        :return: 补全后的来源
        """
        if source.spec_complete:
            return source
        completed = self.__with_download(source)
        if not completed.spec_complete and not completed.extra_texts:
            completed.spec_complete = bool(completed.spec_texts())
        return completed

    def downloads_by_identity(self, media_source: str, media_id: str) -> List[Any]:
        """
        按媒体身份查询全部下载记录（时间倒序）。

        :param media_source: 媒体数据源
        :param media_id: 数据源原生 ID
        :return: 下载记录列表
        """
        normalized_source, normalized_id = resolve_media_identity(
            media_source=media_source, media_id=media_id)
        if not normalized_source or not normalized_id:
            return []
        key = (str(getattr(normalized_source, "value", normalized_source)), str(normalized_id))
        if key not in self._download_identity_cache:
            try:
                histories = self._download.get_last_by(
                    mtype="电影",
                    media_source=normalized_source,
                    media_id=str(normalized_id),
                )
                self._download_identity_cache[key] = list(histories or [])
            except Exception as err:
                logger.debug(f"重复清理：按媒体身份查询下载记录失败 {key} {err}")
                self._download_identity_cache[key] = []
        return list(self._download_identity_cache[key])

    def __with_download(self, source: "RecordSource") -> "RecordSource":
        """
        用与版本形态对应的下载记录补全整理记录缺失的资源规格。

        :param source: 整理记录来源
        :return: 补全后的来源
        """
        download = self.__download_by_hash(source)
        if download is None and source.media_source and source.media_id:
            candidates = self.downloads_by_identity(source.media_source, source.media_id)
            download = self.__pick_download(candidates, source.entry)
        if download is None:
            title = getattr(source.record, "title", None)
            year = getattr(source.record, "year", None)
            if title and source.entry is not None:
                probe = _TitleProbe(str(title), str(year) if year else None)
                records = self.__downloads_by_title(probe)
                download = self.__pick_download(records, source.entry)
        if download is None:
            return source
        source.extra_texts = RecordSource(
            download, f"下载记录 {download.id}", download.media_source, download.media_id
        ).spec_texts()
        source.spec_complete = bool(source.extra_texts)
        return source

    def __download_by_hash(self, source: "RecordSource") -> Optional[Any]:
        """
        用整理记录自带的下载 hash 精确取回对应的下载记录。

        同一部电影可能先后下载多份不同规格的资源（如 WEB-DL 与蓝盘原盘），
        只看媒体身份或标题无法区分哪份下载记录属于当前版本；整理记录里的
        `download_hash` 是这次实际整理的那条下载任务的唯一标识，命中即最准确。
        整理记录没有 hash 或查不到下载记录时返回 None，由调用方回退到原逻辑。

        :param source: 整理记录来源
        :return: 对应的下载记录；无法确定时返回 None
        """
        record = source.record
        if record is None or not hasattr(record, "download_hash"):
            return None
        download_hash = str(getattr(record, "download_hash", "") or "").strip()
        if not download_hash:
            return None
        if download_hash in self._download_hash_cache:
            return self._download_hash_cache[download_hash]
        try:
            download = self._download.get_by_hash(download_hash)
        except Exception as err:
            logger.debug(f"重复清理：按下载 hash 查询下载记录失败 {download_hash} {err}")
            download = None
        self._download_hash_cache[download_hash] = download
        return download

    def __downloads_by_title(self, probe: "_TitleProbe") -> List[Any]:
        """
        按标题查询同一部电影的下载记录。

        :param probe: 标题探测对象
        :return: 下载记录列表
        """
        key = ("download", probe.title, probe.year or "")
        if key not in self._title_cache:
            try:
                records = list(self._download.get_last_by(
                    mtype="电影", title=probe.title, year=probe.year or None,
                ) or [])
            except Exception as err:
                logger.debug(f"重复清理：按标题查询下载记录失败 {key} {err}")
                records = []
            self._title_cache[key] = records
        return [record for record in self._title_cache[key] if self.__coherent(record, probe)]

    def __pick_download(self, candidates: Sequence[Any], entry: Optional[LibraryEntry]) -> Optional[Any]:
        """
        从候选下载记录里挑出与本版本形态一致的一条。

        形态依据同一部电影的整理记录判断：整理记录 src 为目录或 dest 为目录时是原盘整理。

        :param candidates: 候选下载记录（时间倒序）
        :param entry: 版本条目
        :return: 选中的下载记录或 None
        """
        items = [record for record in candidates if record is not None]
        if not items:
            return None
        if entry is None:
            return items[0]
        transfers = self.__transfers_by_title(entry)
        if not transfers:
            return items[0]
        # ISO 镜像同样是原盘形态，挑选记录时与 BDMV 原盘目录一致
        wanted_disc = entry.kind in ("bluray", "iso")
        for record in items:
            transfer = self.__nearest_transfer(record, transfers)
            if transfer is None:
                continue
            if self.__transfer_is_disc(transfer) == wanted_disc:
                return record
        return items[0]

    def __transfers_by_title(self, entry: LibraryEntry) -> List[Any]:
        """
        查询同一部电影的整理记录。

        :param entry: 版本条目
        :return: 整理记录列表
        """
        key = ("transfer-list", entry.title, entry.year or "")
        if key not in self._title_cache:
            try:
                records = list(self._transfer.get_by(
                    title=entry.title, year=entry.year or None, mtype="电影", match_all_versions=True,
                ) or [])
            except Exception as err:
                logger.debug(f"重复清理：按标题查询整理记录失败 {key} {err}")
                records = []
            self._title_cache[key] = records
        return [record for record in self._title_cache[key] if self.__coherent(record, entry)]

    @staticmethod
    def __transfer_is_disc(transfer: Any) -> bool:
        """
        判断整理记录对应的资源是否为原盘（目录）形态。

        :param transfer: 整理记录
        :return: 原盘整理返回 True
        """
        for raw in (getattr(transfer, "dest", ""), getattr(transfer, "src", "")):
            value = str(raw or "").strip().replace("\\", "/")
            if not value:
                continue
            name = value.rstrip("/").rsplit("/", 1)[-1]
            if "." not in name:
                return True
        return False

    @staticmethod
    def __nearest_transfer(record: Any, transfers: Sequence[Any]) -> Optional[Any]:
        """
        为下载记录找到时间上最接近的整理记录。

        :param record: 下载记录
        :param transfers: 整理记录列表
        :return: 最接近的整理记录或 None
        """
        record_date = str(getattr(record, "date", "") or "")
        if not record_date:
            return None
        best = None
        best_gap = None
        for transfer in transfers:
            transfer_date = str(getattr(transfer, "date", "") or "")
            if not transfer_date:
                continue
            gap = _date_distance(record_date, transfer_date)
            if best_gap is None or gap < best_gap:
                best_gap = gap
                best = transfer
        return best

    def transfer_by_path(self, entry: LibraryEntry) -> Optional[Any]:
        """
        按目标路径查询整理记录（含原盘内部目录）。

        :param entry: 版本条目
        :return: 整理记录或 None
        """
        for candidate in entry.path_candidates:
            key = str(candidate)
            if key not in self._dest_cache:
                try:
                    self._dest_cache[key] = self._transfer.get_by_dest(key)
                except Exception as err:
                    logger.debug(f"重复清理：按目标路径查询整理记录失败 {key} {err}")
                    self._dest_cache[key] = None
            history = self._dest_cache.get(key)
            if history is not None and self.__compatible(history, entry):
                return history
        return None

    def transfer_by_identity(self, media_source: str, media_id: str) -> Optional[Any]:
        """
        按媒体身份查询整理记录。

        :param media_source: 媒体数据源
        :param media_id: 数据源原生 ID
        :return: 整理记录或 None
        """
        normalized_source, normalized_id = resolve_media_identity(media_source, media_id)
        if not normalized_source or not normalized_id:
            return None
        key = (str(normalized_source.value if hasattr(normalized_source, "value") else normalized_source),
               str(normalized_id))
        if key not in self._transfer_identity_cache:
            try:
                history = self._transfer.get_by_media_identity(
                    normalized_source, str(normalized_id), "电影",
                )
                self._transfer_identity_cache[key] = [history] if history else []
            except Exception as err:
                logger.debug(f"重复清理：按媒体身份查询整理记录失败 {key} {err}")
                self._transfer_identity_cache[key] = []
        histories = self._transfer_identity_cache[key]
        return histories[0] if histories else None

    def download_by_identity(self, media_source: str, media_id: str) -> Optional[Any]:
        """
        按媒体身份查询下载记录。

        :param media_source: 媒体数据源
        :param media_id: 数据源原生 ID
        :return: 下载记录或 None
        """
        normalized_source, normalized_id = resolve_media_identity(media_source, media_id)
        if not normalized_source or not normalized_id:
            return None
        key = (str(normalized_source.value if hasattr(normalized_source, "value") else normalized_source),
               str(normalized_id))
        if key not in self._download_identity_cache:
            try:
                histories = self._download.get_last_by(
                    mtype="电影",
                    media_source=normalized_source,
                    media_id=str(normalized_id),
                )
                self._download_identity_cache[key] = list(histories or [])
            except Exception as err:
                logger.debug(f"重复清理：按媒体身份查询下载记录失败 {key} {err}")
                self._download_identity_cache[key] = []
        histories = self._download_identity_cache[key]
        return histories[0] if histories else None

    def match_by_title(self, entry: LibraryEntry) -> Tuple[Optional[Any], Optional[Any]]:
        """
        按标题与年份匹配整理记录与下载记录。

        :param entry: 版本条目
        :return: (整理记录, 下载记录)
        """
        if not entry.year:
            return None, None
        key = (entry.title, entry.year)
        if key not in self._title_cache:
            records: List[Any] = []
            try:
                records.extend(self._transfer.get_by(
                    title=entry.title, year=entry.year, mtype="电影", match_all_versions=True,
                ) or [])
            except Exception as err:
                logger.debug(f"重复清理：按标题查询整理记录失败 {key} {err}")
            try:
                records.extend(self._download.get_last_by(
                    mtype="电影", title=entry.title, year=entry.year,
                ) or [])
            except Exception as err:
                logger.debug(f"重复清理：按标题查询下载记录失败 {key} {err}")
            self._title_cache[key] = records
        records = self._title_cache[key]
        coherent = [record for record in records if self.__coherent(record, entry)]
        if not coherent:
            return None, None
        identities = {(record.media_source, record.media_id) for record in coherent
                      if getattr(record, "media_source", None) and getattr(record, "media_id", None)}
        if len(identities) > 1:
            # 同一部电影可能因数据源切换而存在多个媒体身份（如 TMDB 与豆瓣）。
            # 优先取与电影目录 NFO 一致的记录身份，其次取最近记录的身份，避免整部电影被放弃。
            preferred = None
            if entry.media_source and entry.media_id:
                preferred = (str(entry.media_source), str(entry.media_id))
            if preferred and preferred in identities:
                coherent = [
                    record for record in coherent
                    if (str(getattr(record, "media_source", "")), str(getattr(record, "media_id", "")))
                    == preferred
                ]
            else:
                latest = max(
                    coherent,
                    key=lambda record: str(getattr(record, "date", "") or ""),
                )
                chosen = (str(getattr(latest, "media_source", "")), str(getattr(latest, "media_id", "")))
                coherent = [
                    record for record in coherent
                    if (str(getattr(record, "media_source", "")), str(getattr(record, "media_id", ""))) == chosen
                ]
            logger.info(
                f"重复清理：{entry.title} 存在多个候选媒体身份，"
                f"按 {'目录 NFO' if preferred and preferred in identities else '最近记录'} 身份匹配"
            )
        transfers = [record for record in coherent if hasattr(record, "dest")]
        downloads = [record for record in coherent if not hasattr(record, "dest")]
        transfers.sort(key=lambda record: getattr(record, "date", "") or "", reverse=True)
        downloads.sort(key=lambda record: getattr(record, "date", "") or "", reverse=True)
        return (transfers[0] if transfers else None), (downloads[0] if downloads else None)

    @staticmethod
    def __coherent(record: Any, entry: LibraryEntry) -> bool:
        """
        判断记录与条目是否指向同一部媒体。

        :param record: 媒体记录
        :param entry: 版本条目
        :return: 标题与年份一致时返回 True
        """
        record_title = getattr(record, "title", None)
        if not record_title:
            return False
        if LibraryScanner.normalize_title(record_title) != entry.identity_key:
            return False
        record_year = getattr(record, "year", None)
        if record_year and entry.year and str(record_year) != str(entry.year):
            return False
        return True

    @classmethod
    def __compatible(cls, record: Any, entry: LibraryEntry) -> bool:
        """
        判断路径命中的整理记录是否确实对应本条目。

        :param record: 整理记录
        :param entry: 版本条目
        :return: 未被明确证伪时返回 True
        """
        record_type = getattr(record, "type", None)
        if record_type and str(record_type) != "电影":
            return False
        return cls.__coherent(record, entry)
