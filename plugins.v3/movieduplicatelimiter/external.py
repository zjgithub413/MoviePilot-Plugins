"""
外部插件记录：把原盘转封装插件（BDmvRemuxer）的处理结果并入版本事实。

原盘转封装插件会记录每部电影原盘的播放列表、杜比视界 Profile、HDR 范围、
最佳音轨与输出成品信息。这些记录比目录名可靠得多，用于补齐规则维度：

- 音轨档次：TrueHD / DTS-HD MA / Atmos 等；
- 动态范围：杜比视界 Profile 7.6、HDR10、SDR；
- 原盘规格：4K/1080p、时长。

只读对方插件的持久化数据，不修改、不触发对方任务。
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from app.sdk.logging import logger

# 原盘转封装插件的标识与数据结构
REMUX_PLUGIN_ID = "BDmvRemuxer"
# 只认成功的记录
REMUX_SUCCESS_STATUS = "已完成"
# 视为“已完成”的原始状态值（items 里 status 可能是代码值）
REMUX_DONE_STATUSES = {"done", "finished", "success", "completed", "已完成"}
# 记录条数上限，避免数据量过大
# items 里待整理任务排在末尾（最新扫描的在后），上限过小会把它们整批截掉
REMUX_ITEM_LIMIT = 2000
REMUX_HISTORY_LIMIT = 50
# 本地快照：原盘转封装插件不可用时仍能用上次读到的记录
SNAPSHOT_KEY = "remux_snapshot"
# 快照要与 load_sources 看到的记录一样多：截断会让排在末尾的待整理任务整批消失
SNAPSHOT_LIMIT = 2000
SNAPSHOT_FIELDS = (
    "movie_dir", "disc_dir", "output", "output_name", "dv_profile", "video_range",
    "video_range_text", "output_range", "output_range_text", "best_audio", "output_audio",
    "duration_text", "output_size", "pack_detail", "title", "year", "success", "status_text",
    "status", "finished_at", "checked_at",
)


def _text(value: Any) -> str:
    """
    把字段值转换为去空白的文本。

    :param value: 原始值
    :return: 文本
    """
    return str(value or "").strip()


class RemuxRecordSource:
    """一条原盘转封装记录（扫描任务或执行历史）。"""

    def __init__(self, row: Dict[str, Any], origin: str) -> None:
        """
        初始化记录来源。

        :param row: 记录字典
        :param origin: 来源说明
        """
        self.row = row or {}
        self.origin = origin

    @property
    def movie_dir(self) -> str:
        """
        返回记录对应的电影目录。

        :return: 目录路径
        """
        return _text(self.row.get("movie_dir")) or _text(self.row.get("disc_dir"))

    @property
    def disc_dir(self) -> str:
        """
        返回记录处理的源原盘路径。

        目录原盘任务指向电影目录内的原盘目录（与 movie_dir 相同或为其子目录）；
        ISO 镜像任务的 disc_dir 是挂载 ISO 用的临时目录（已卸载，不表示原盘仍在）。

        :return: 源原盘路径；未知时返回空
        """
        return _text(self.row.get("disc_dir"))

    @property
    def from_image(self) -> bool:
        """
        判断该记录是否为 ISO 镜像转封装任务。

        :return: ISO 镜像任务返回 True
        """
        value = self.row.get("from_image")
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes", "y"}
        return bool(value)

    @property
    def output_path(self) -> str:
        """
        返回生成的成品路径。

        :return: 成品文件路径；未知时返回空
        """
        output = _text(self.row.get("output")) or _text(self.row.get("output_name"))
        if not output:
            return ""
        if "/" in output:
            return output
        return f"{self.movie_dir.rstrip('/')}/{output}"

    def is_success(self) -> bool:
        """
        判断该记录是否为成功完成的转封装。

        items 里的任务可能还处于待整理/进行中，这类记录不能当作已完成的成品结果；
        :return: 成功时返回 True
        """
        if "success" in self.row:
            return bool(self.row.get("success"))
        status_text = _text(self.row.get("status_text"))
        status = _text(self.row.get("status")).casefold()
        if status_text:
            return status_text == REMUX_SUCCESS_STATUS
        return status in REMUX_DONE_STATUSES

    @property
    def has_spec(self) -> bool:
        """
        判断该记录是否已探测到可用的规格信息（动态范围或音轨档次）。

        待整理任务已经扫描过原盘，能给出“4K 杜比视界双层 + HDR10 10bit”这类规格；
        它没有成品，但对原盘本身的规格判断仍然可信。

        :return: 有规格信息时返回 True
        """
        return bool(
            _text(self.row.get("video_range_text"))
            or _text(self.row.get("video_range"))
            or _text(self.row.get("best_audio"))
            or _text(self.row.get("output_audio"))
        )

    def spec_texts(self) -> List[str]:
        """
        生成用于规则匹配的技术文本。

        文本同时包含杜比视界、HDR、音轨档次与时长，规则组据此判断 DOLBY/ATMOS/HDR 等维度。
        pack_detail 里是原盘原始信息（含“杜比视界”字样），会误导其他记录的判定，
        因此只在没有结构化字段时作为补充。

        :return: 文本列表
        """
        row = self.row
        texts: List[str] = []
        dv_profile = _text(row.get("dv_profile"))
        video_range = _text(row.get("video_range")) or _text(row.get("output_range"))
        video_range_text = _text(row.get("video_range_text")) or _text(row.get("output_range_text"))
        # “单视频流，按普通 HDR10 处理”这类说明里带有 HDR 字样，会被误判成 HDR10；
        # dv_profile 只用于判断杜比视界，其余说明文本剔除该句后再参与匹配
        range_notes = [value for value in (video_range_text, video_range) if "单视频流" in value]
        audio = _text(row.get("output_audio")) or _text(row.get("best_audio"))
        cleaned_range = video_range
        cleaned_text = video_range_text
        for note in range_notes:
            cleaned_range = cleaned_range.replace(note, "")
            cleaned_text = cleaned_text.replace(note, "")
        for value in (cleaned_range.strip(), cleaned_text.strip()):
            if value:
                texts.append(value)
        if dv_profile and "单视频流" not in dv_profile:
            texts.append(dv_profile)
        if dv_profile and "单视频流" not in dv_profile:
            texts.append("dolby vision dovi")
            texts.append("双层杜比视界")
        if "HDR" in cleaned_range.upper() or "HDR" in cleaned_text.upper():
            texts.append("hdr10")
        if cleaned_range.upper().startswith("SDR") or "SDR" in cleaned_text.upper():
            texts.append("sdr")
            if "HDR" not in cleaned_range.upper() and "HDR" not in cleaned_text.upper():
                texts.append("no-hdr")
        if audio:
            texts.append(audio)
            lowered = audio.casefold()
            if "atmos" in lowered:
                texts.append("atmos")
            if "truehd" in lowered:
                texts.append("truehd")
            if "dts-hd" in lowered or "dts hd" in lowered:
                texts.append("dts hd ma")
        duration = _text(row.get("duration_text"))
        if duration:
            texts.append(duration)
        if not texts:
            pack = _text(row.get("pack_detail"))
            if pack:
                texts.append(pack)
        return texts

    def display(self) -> str:
        """
        返回简短展示文本。

        :return: 展示文本
        """
        parts = []
        for key in ("video_range_text", "output_audio", "duration_text", "output_size"):
            value = self.row.get(key)
            if value:
                parts.append(str(value))
        return "；".join(parts)


def load_sources(plugin: Any) -> List[RemuxRecordSource]:
    """
    读取原盘转封装插件保存的任务与历史记录。

    :param plugin: 当前插件实例（用它的 get_data 读取其它插件数据）
    :return: 记录列表；对方未安装或没有数据时返回空列表
    """
    sources: List[RemuxRecordSource] = []
    for key, origin, limit in (
        ("items", "原盘转封装任务", REMUX_ITEM_LIMIT),
        ("history", "原盘转封装记录", REMUX_HISTORY_LIMIT),
    ):
        try:
            rows = plugin.get_data(key, plugin_id=REMUX_PLUGIN_ID) or []
        except AttributeError:
            # 宿主侧没有插件数据接口时直接放弃，改用本地快照
            raise
        except Exception as err:
            logger.debug(f"重复清理：读取 {REMUX_PLUGIN_ID}.{key} 失败 {err}")
            continue
        if not isinstance(rows, list):
            continue
        for row in rows[:limit]:
            if not isinstance(row, dict):
                continue
            source = RemuxRecordSource(row, origin)
            if not source.movie_dir:
                continue
            if not source.is_success() and not source.has_spec:
                continue
            sources.append(source)
    return sources


def save_snapshot(plugin: Any, sources: List[RemuxRecordSource]) -> None:
    """
    把本次读到的记录保存为本地快照，供对方插件不可用时使用。

    :param plugin: 当前插件实例
    :param sources: 记录列表
    """
    rows = []
    seen = set()
    for source in sources:
        row = {key: source.row.get(key) for key in SNAPSHOT_FIELDS if key in source.row}
        if not row.get("movie_dir"):
            continue
        # 同一条记录可能同时出现在 items 与 history 中，去重后再截断
        key = (row.get("movie_dir"), row.get("disc_dir"), row.get("video_range_text"), row.get("output_name"))
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)
        if len(rows) >= SNAPSHOT_LIMIT:
            break
    try:
        plugin.save_data(SNAPSHOT_KEY, {
            "time": _now_text(),
            "rows": rows,
        })
    except Exception as err:
        logger.debug(f"重复清理：保存原盘转封装记录快照失败 {err}")


def load_snapshot(plugin: Any) -> List[RemuxRecordSource]:
    """
    读取本地记录快照。

    :param plugin: 当前插件实例
    :return: 记录列表；没有快照时返回空列表
    """
    try:
        data = plugin.get_data(SNAPSHOT_KEY) or {}
    except Exception as err:
        logger.debug(f"重复清理：读取本地记录快照失败 {err}")
        return []
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    sources: List[RemuxRecordSource] = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("movie_dir"):
            continue
        # 保留原始状态：快照里既有已完成的成品记录，也有已探测规格的待整理任务，
        # 不能一概标成 success，否则 match 时会把待整理任务当成已完成的成品记录
        item = dict(row)
        if "success" not in item and "status_text" not in item and "status" not in item:
            item["success"] = True
        sources.append(RemuxRecordSource(item, "原盘转封装记录（本地快照）"))
    return sources


def _now_text() -> str:
    """
    返回当前时间文本。

    :return: 时间文本
    """
    import datetime

    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def match(sources: List[RemuxRecordSource], entry: Any) -> Optional[RemuxRecordSource]:
    """
    为版本条目匹配对应的原盘转封装记录。

    单文件版本要求记录的成品路径（或成品文件名）与条目一致；原盘版本要求电影目录一致。

    :param sources: 全部记录
    :param entry: 版本条目
    :return: 匹配到的记录；没有时返回 None
    """
    path = str(getattr(entry, "path", "") or "")
    if not path:
        return None
    kind = str(getattr(entry, "kind", "") or "")
    if kind == "bluray":
        # 同一电影目录可能先后有多条转封装记录（旧的 1080p ISO 任务 + 现在的 4K 目录任务）：
        # 只取最新一条，且优先取源原盘仍在的目录任务（ISO 任务的 disc_dir 是临时挂载点）。
        candidates = [
            source for source in sources
            if source.movie_dir.rstrip("/") == path.rstrip("/")
        ]
        if not candidates:
            return None
        candidates.sort(key=_record_order, reverse=True)
        present = [source for source in candidates if disc_still_present(source)]
        return (present or candidates)[0]
    # 成品文件可能在多次任务里重名：同样取最新一条
    output_matches: List[RemuxRecordSource] = []
    for source in sources:
        output = source.output_path
        if not output:
            continue
        if output.rstrip("/") == path.rstrip("/") or \
                output.rsplit("/", 1)[-1] == path.rsplit("/", 1)[-1]:
            output_matches.append(source)
    if not output_matches:
        return None
    output_matches.sort(key=_record_order, reverse=True)
    return output_matches[0]


def _record_order(source: RemuxRecordSource) -> str:
    """
    返回记录的时间排序键（完成时间优先，其次检查时间）。

    :param source: 转封装记录
    :return: 可比较的时间文本
    """
    for key in ("finished_at", "checked_at", "_time"):
        value = _text(source.row.get(key))
        if value:
            return value
    return ""


def disc_still_present(source: RemuxRecordSource) -> bool:
    """
    判断转封装记录对应的源原盘是否仍在媒体库中。

    目录原盘任务的 disc_dir 指向电影目录内的原盘目录（含 BDMV），删干净后该目录
    不再存在；ISO 镜像任务的 disc_dir 是临时挂载点，卸载即消失，不能据此认定原盘
    仍在，因此 ISO 任务一律返回 False。

    :param source: 转封装记录
    :return: 源原盘仍在时返回 True
    """
    if source.from_image:
        return False
    disc_dir = source.disc_dir
    if not disc_dir or disc_dir.rstrip("/") == source.movie_dir.rstrip("/"):
        # 目录原盘与电影目录同路径：成品 MKV 就是原盘唯一的替代物，不按此规则跳过
        return False
    try:
        return Path(disc_dir).is_dir() and (Path(disc_dir) / "BDMV").is_dir()
    except OSError:
        return False


def remux_output_files(plugin: Any) -> Dict[str, str]:
    """
    收集“由原盘转封装插件生成的成品文件”，用于跳过重复比对。

    只在源原盘仍然存在时才排除成品：转封装把原盘变成同目录同名的 MKV，原盘还在时
    两者天然构成重复，而这个 MKV 的规格完全来自原盘，没有比对意义，原盘的去留由
    转封装插件自己决定；而原盘已被清理（含 ISO 任务：ISO 还在同目录时属于另一份
    原盘载体）时，成品应作为普通版本参与比对，否则真实重复会被整组跳过。

    识别依据是转封装记录里的成品完整路径与成品文件名，只认同名文件，
    不会把同目录的其他版本（例如真正的压制版）排除掉。

    :param plugin: 当前插件实例
    :return: {成品路径: 说明} 与 {成品文件名: 说明} 两类键合并后的映射
    """
    result: Dict[str, str] = {}
    for loader in (load_sources, load_snapshot):
        try:
            sources = loader(plugin)
        except Exception as err:
            logger.debug(f"重复清理：读取转封装成品记录失败 {err}")
            continue
        for source in sources or []:
            if not disc_still_present(source):
                continue
            output = source.output_path
            if not output:
                continue
            result.setdefault(output.rstrip("/"), source.origin)
            name = output.rsplit("/", 1)[-1]
            if name:
                result.setdefault(name, source.origin)
    return result
