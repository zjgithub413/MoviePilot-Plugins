"""媒体目录来源：直接读取 MoviePilot「设置 → 目录」中配置的媒体库路径。

这是唯一可信来源：MoviePilot 里每个目录都明确声明了 media_type（电影/电视剧）、
library_path（实际入库位置）与 media_category（分类名）。

不再从媒体服务器（Emby/Jellyfin）反推目录——那会把 MP 未纳入管理的库也带进来，
且「综艺」在 MP 里本就是电视剧类型，靠目录名猜测必然出错。
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.log import logger


def load_mp_directories() -> List[Dict[str, Any]]:
    """
    读取 MoviePilot 的目录配置。

    :return: [{"name", "media_type", "library_path", "media_category"}]
    """
    try:
        from app.core.config import settings  # noqa: F401  确保运行环境就绪
        from app.db.models.systemconfig import SystemConfig
        from app.db.session import get_db
    except Exception as err:
        logger.warning(f"字幕补齐：无法导入宿主配置模块 {err}")
        return []
    try:
        db = next(get_db())
        row = db.query(SystemConfig).filter(SystemConfig.key == "Directories").first()
        raw = row.value if row else None
    except Exception as err:
        logger.warning(f"字幕补齐：读取 MoviePilot 目录配置失败 {err}")
        return []
    result: List[Dict[str, Any]] = []
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        path = str(item.get("library_path") or "").strip()
        if not path:
            continue
        result.append({
            "name": str(item.get("name") or ""),
            "media_type": str(item.get("media_type") or ""),
            "library_path": path.rstrip("/") or "/",
            "media_category": str(item.get("media_category") or ""),
            "priority": int(item.get("priority") or 0),
        })
    result.sort(key=lambda entry: entry.get("priority", 0))
    return result


def list_mp_library_paths() -> Dict[str, List[Dict[str, str]]]:
    """
    按媒体类型把 MP 目录分成电影 / 剧集两组，供设置页下拉选择。

    只收录视频类（电影、电视剧）；音乐等其他类型单独归入 other。

    :return: {"movie": [...], "series": [...], "other": [...]}
    """
    buckets: Dict[str, List[Dict[str, str]]] = {"movie": [], "series": [], "other": []}
    for item in load_mp_directories():
        media_type = item.get("media_type") or ""
        if media_type == "电影":
            key = "movie"
        elif media_type == "电视剧":
            key = "series"
        else:
            key = "other"
        buckets[key].append({
            "path": item["library_path"],
            "library": item.get("media_category") or item.get("name") or "",
            "name": item.get("name") or "",
        })
    return buckets
