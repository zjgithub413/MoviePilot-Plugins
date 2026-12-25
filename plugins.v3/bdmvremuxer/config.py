"""
插件配置模型：扫描范围、整理模式与清理开关的规范化。

配置项都与宿主当前设置保持一致的可选默认值，读取失败时回退到安全的“不删除原盘”。
"""

from typing import Any, Dict, List, Optional

# 整理模式
PROCESS_MODE_AUTO = "auto"
PROCESS_MODE_MANUAL = "manual"
# MKVToolNix 默认安装目录
DEFAULT_MKVTOOLNIX_DIR = "/config/tools/mkvtoolnix"
# 默认周期：每天 3 点
DEFAULT_CRON = "0 3 * * *"


def _to_bool(value: Any, default: bool = False) -> bool:
    """
    把配置值规范化为布尔值。

    :param value: 原始配置值
    :param default: 无法判断时的默认值
    :return: 布尔值
    """
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() not in {"false", "0", "no", "off", ""}
    return bool(value)


def normalize_libraries(value: Any) -> List[Dict[str, str]]:
    """
    规范化媒体库目录选择列表。

    :param value: 原始配置值，元素可为目录名或 {name, path}
    :return: [{name, path}] 列表
    """
    rows: List[Dict[str, str]] = []
    if isinstance(value, str):
        value = [item.strip() for item in value.split(",") if item.strip()]
    if not isinstance(value, list):
        return rows
    seen: set[str] = set()
    for item in value:
        name = ""
        path = ""
        if isinstance(item, dict):
            name = str(item.get("name") or item.get("value") or "").strip()
            path = str(item.get("path") or "").strip()
        else:
            name = str(item or "").strip()
        if not name or name in seen:
            continue
        rows.append({"name": name, "path": path})
        seen.add(name)
    return rows


def normalize_cron(value: Any) -> Optional[str]:
    """
    规范化检查周期表达式（统一为 5 段）。

    :param value: 原始配置值，可为 5 段或 6 段（首段为秒）
    :return: 5 段表达式；无效时返回 None
    """
    text = str(value or "").strip()
    if not text:
        return None
    parts = [part for part in text.split() if part]
    if len(parts) == 6:
        parts = parts[1:]
    if len(parts) != 5:
        return None
    return " ".join(parts)


def normalize_config(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    规范化完整插件配置。

    :param config: 原始配置
    :return: 规范化后的配置字典
    """
    data = config or {}
    mode = str(data.get("process_mode") or "").strip()
    return {
        "enabled": _to_bool(data.get("enabled")),
        "onlyonce": _to_bool(data.get("onlyonce")),
        "notify": _to_bool(data.get("notify"), True),
        "cron": normalize_cron(data.get("cron")) or DEFAULT_CRON,
        "process_mode": PROCESS_MODE_MANUAL if mode == PROCESS_MODE_MANUAL else PROCESS_MODE_AUTO,
        "show_sidebar_nav": _to_bool(data.get("show_sidebar_nav"), True),
        "clean_library": _to_bool(data.get("clean_library"), True),
        "clean_download": _to_bool(data.get("clean_download")),
        # 是否把 .iso 蓝光镜像也识别为原盘（需要容器可挂载 loop 镜像），默认关闭
        "scan_iso": _to_bool(data.get("scan_iso"), False),
        # 转封装成功后是否删除媒体库中的 .iso 镜像（与清理媒体库 BDMV 文件分开）
        "clean_library_iso": _to_bool(data.get("clean_library_iso"), True),
        # 转封装成功后是否删除下载目录里的 .iso 镜像
        "clean_iso": _to_bool(data.get("clean_iso"), True),
        # 是否启用 MKVToolNix（双层杜比视界与 DVD 字幕保留依赖它），默认关闭
        "enable_mkvtoolnix": _to_bool(data.get("enable_mkvtoolnix"), False),
        # 多碟原盘入库时是否按碟区分目标目录（默认开启，避免同片多碟互相覆盖）
        "multidisc_keep_layout": _to_bool(data.get("multidisc_keep_layout"), True),
        # MKVToolNix 安装目录（默认 /config/tools/mkvtoolnix，可改到自定义位置）
        "mkvtoolnix_dir": _text_or_default(
            data.get("mkvtoolnix_dir"), DEFAULT_MKVTOOLNIX_DIR
        ),
        # 本地找不到海报时是否从 TMDB 取海报（默认开启）
        "use_tmdb_poster": _to_bool(data.get("use_tmdb_poster"), True),
        # 入库即整理：收到整理入库事件时立即检查落点是否为原盘
        "auto_enqueue": _to_bool(data.get("auto_enqueue"), False),
        # 实时监控：按固定间隔轮询媒体库目录，发现新原盘立即加入待整理
        "watch_library": _to_bool(data.get("watch_library"), False),
        # 轮询间隔（分钟）
        "watch_interval": _normalize_watch_interval(data.get("watch_interval")),
        # 转封装完成后的订阅优先级处理：off 不处理 / bump 提升一档继续洗版 / lock 直接完成停止洗版
        "subscribe_priority_mode": _normalize_priority_mode(data.get("subscribe_priority_mode")),
        # 兼容旧开关：旧版本把布尔值存在 lock_subscribe_priority，开启即视为 lock
        "lock_subscribe_priority": _to_bool(data.get("lock_subscribe_priority"), False),
        "libraries": normalize_libraries(data.get("libraries")),
        "download_paths": normalize_libraries(data.get("download_paths")),
        "ffmpeg_path": str(data.get("ffmpeg_path") or "ffmpeg").strip() or "ffmpeg",
        "timeout_hours": _normalize_timeout_hours(data.get("timeout_hours")),
        "track_index": _normalize_track_index(data.get("track_index")),
        "keep_disc_subtitles": _to_bool(data.get("keep_disc_subtitles"), True),
        # 自动整理时的音轨策略：all 全部保留 / first 只留第一条 / main 保留主音轨（TrueHD/最大声道）
        "audio_mode": _normalize_audio_mode(data.get("audio_mode")),
    }


def _normalize_audio_mode(value: Any) -> str:
    """
    规范化自动整理时的音轨保留策略。

    :param value: 原始配置值
    :return: all / first / main
    """
    mode = str(value or "").strip().lower()
    return mode if mode in {"all", "first", "main"} else "all"


def _normalize_timeout_hours(value: Any) -> int:
    """
    规范化单部电影 remux 超时时间（小时）。

    :param value: 原始配置值
    :return: 小时数，范围 1 至 48
    """
    try:
        hours = int(float(value if value not in (None, "") else 6))
    except (TypeError, ValueError):
        hours = 6
    return max(1, min(48, hours))


def _normalize_track_index(value: Any) -> int:
    """
    规范化字幕轨道选择。

    :param value: 原始配置值；0 表示保留全部字幕轨，正整数表示只保留第几条
    :return: 0 表示全部，或 1 至 32 的轨道序号
    """
    try:
        index = int(float(value if value not in (None, "") else 1))
    except (TypeError, ValueError):
        index = 1
    if index <= 0:
        return 0
    return max(1, min(32, index))


def _normalize_priority_mode(value: Any) -> str:
    """
    规范化转封装完成后的订阅优先级处理方式。

    :param value: 原始配置值
    :return: off / bump / lock
    """
    mode = str(value or "").strip().lower()
    return mode if mode in {"off", "bump", "lock"} else "off"


def _normalize_watch_interval(value: Any) -> int:
    """
    规范化目录实时监控的轮询间隔。

    :param value: 原始配置值（分钟）
    :return: 1 至 120 的整数分钟
    """
    try:
        minutes = int(float(value if value not in (None, "") else 5))
    except (TypeError, ValueError):
        minutes = 5
    return max(1, min(120, minutes))


def _text_or_default(value: Any, default: str) -> str:
    """
    规范化文本配置：空值时使用默认值。

    :param value: 原始配置值
    :param default: 默认值
    :return: 去掉首尾空白的文本
    """
    text = str(value or "").strip()
    return text or default
