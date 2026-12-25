"""媒体服务器接入：读取 MoviePilot 已配置的媒体服务器、媒体库路径，并在写入字幕后刷新该条目。

接入媒体服务器的用途有两处：
1. 拿到「最近入库」的视频列表；
2. 字幕落地后调用 `Items/{id}/Refresh` 让 Emby 重新读取字幕列表。

其中第 2 点是关键——不刷新的话，新字幕要等媒体服务器下一次全库扫描才会出现。
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.log import logger


def _media_server_helper() -> Any:
    """
    构造宿主媒体服务器辅助器。

    :return: MediaServerHelper 实例，不可用时返回 None
    """
    try:
        from app.sdk.services import MediaServerHelper

        return MediaServerHelper()
    except Exception as err:
        logger.warning(f"字幕补齐：媒体服务器服务不可用 {err}")
        return None


def list_media_servers() -> List[Dict[str, Any]]:
    """
    列出 MoviePilot 中已配置并启用的媒体服务器，供页面下拉选择。

    :return: [{name, type, enabled}] 列表
    """
    helper = _media_server_helper()
    if helper is None:
        return []
    try:
        configs = helper.get_configs(include_disabled=False)
    except Exception as err:
        logger.warning(f"字幕补齐：读取媒体服务器配置失败 {err}")
        return []
    result: List[Dict[str, Any]] = []
    for name, conf in (configs or {}).items():
        result.append({
            "name": name,
            "type": str(getattr(conf, "type", "") or ""),
            "enabled": bool(getattr(conf, "enabled", True)),
        })
    result.sort(key=lambda item: item["name"])
    return result


def list_library_paths(server_names: Optional[List[str]] = None) -> Dict[str, List[Dict[str, str]]]:
    """
    读取指定媒体服务器的媒体库目录路径。

    返回按「电影 / 剧集」分组的路径，供页面下拉选择。

    :param server_names: 指定的服务器名；为空时使用全部已启用服务器
    :return: {"movie": [...], "series": [...]}
    """
    buckets: Dict[str, List[Dict[str, str]]] = {"movie": [], "series": [], "other": []}
    helper = _media_server_helper()
    if helper is None:
        return buckets
    try:
        services = helper.get_services(name_filters=server_names or None)
    except Exception as err:
        logger.warning(f"字幕补齐：读取媒体服务器实例失败 {err}")
        return buckets
    seen = set()
    for name, service in (services or {}).items():
        instance = getattr(service, "instance", None) or getattr(service, "module", None)
        if instance is None:
            continue
        for folder, library_name in _read_folders(instance, name):
            if not folder or folder in seen:
                continue
            seen.add(folder)
            kind = _guess_kind(f"{folder} {library_name}")
            buckets[kind].append({"path": folder, "server": name, "library": library_name})
    for key in buckets:
        buckets[key].sort(key=lambda item: item["path"])
    return buckets


_LOCAL_HINTS: tuple = ("/Video", "/video", "/media", "/Media", "/mnt", "/share", "/volume1", "/volume2")


def _localize(path: str) -> str:
    """
    把媒体服务器里的路径映射成 MoviePilot 本机可访问的路径。

    Emby 容器里常见 `/电影`，而 MoviePilot 侧是 `/Video/Hard link-1/电影`：
    先看原路径在本机是否存在，不存在就在常见挂载根下按目录名（及末段名）找同名目录。

    :param path: 媒体服务器给出的路径
    :return: 本机可用路径；找不到时原样返回
    """
    raw = str(path or "").strip()
    if not raw:
        return raw
    try:
        if Path(raw).is_dir():
            return raw
    except OSError:
        pass
    tail = Path(raw).name
    if not tail:
        return raw
    for base in _LOCAL_HINTS:
        try:
            for candidate in Path(base).glob(f"*/{tail}"):
                if candidate.is_dir():
                    return str(candidate)
            direct = Path(base) / tail
            if direct.is_dir():
                return str(direct)
        except (OSError, ValueError):
            continue
    return raw


def _read_folders(instance: Any, server_name: str) -> List[tuple]:
    """
    读取一个媒体服务器实例的全部媒体库目录。

    优先用 `get_emby_virtual_folders`（返回库名与路径，不受 MoviePilot 同步库过滤影响），
    其次退回 `get_user_library_folders`（只返回允许同步的目录）。

    :param instance: 媒体服务器模块实例
    :param server_name: 服务器名（仅用于日志）
    :return: [(路径, 媒体库名)] 列表
    """
    result: List[tuple] = []
    virtual = getattr(instance, "get_emby_virtual_folders", None)
    if callable(virtual):
        try:
            for library in virtual() or []:
                name = str(library.get("Name") or "")
                paths = library.get("Path") or []
                if isinstance(paths, str):
                    paths = [paths]
                for item in paths:
                    if item:
                        result.append((_localize(str(item)), name))
        except Exception as err:
            logger.warning(f"字幕补齐：读取 {server_name} 虚拟媒体库失败 {err}")
    if result:
        return result
    user_folders = getattr(instance, "get_user_library_folders", None)
    if callable(user_folders):
        try:
            for item in user_folders() or []:
                if item:
                    result.append((_localize(str(item)), ""))
        except Exception as err:
            logger.warning(f"字幕补齐：读取 {server_name} 媒体库路径失败 {err}")
    return result


# 剧集类关键词：命中即归入剧集
_SERIES_WORDS: Tuple[str, ...] = (
    "剧集", "电视剧", "番剧", "动画剧", "纪录片剧", "上美剧", "series", "shows",
)
# 既不属电影也不属剧集的媒体库（综艺、音乐、MV 等）。
# 不能放 "video"/"music" 这类宽泛词：路径首段的 /Video 会把所有库误判成「其他」
_OTHER_WORDS: Tuple[str, ...] = (
    "综艺", "音乐视频", "演唱会", "戏曲", "相声", "短视频", "mv",
)


def _guess_kind(path: str) -> str:
    """
    根据目录名判断媒体库类型。

    只看末两级目录名与媒体库名，忽略 /Video、/media 这类挂载根，避免挂载点名污染判断。

    :param path: 目录路径，或「路径 + 媒体库名」的组合文本
    :return: series / other / movie
    """
    text = str(path).replace("\\", "/")
    parts = [item.strip() for item in text.split("/") if item.strip()]
    candidates = [item.lower() for item in parts[-2:]]
    for part in candidates:
        for word in _OTHER_WORDS:
            if word.lower() in part:
                return "other"
    for part in candidates:
        for word in _SERIES_WORDS:
            if word.lower() in part:
                return "series"
    return "movie"

def _refresh_via_chain(server_name: str):
    """
    没有现成的按路径刷新入口时，走 MoviePilot 的媒体服务器模块接口。

    Emby / Jellyfin 的实现会把条目 ID 查出来再 POST /Items/{id}/Refresh。

    :param server_name: 媒体服务器实例名
    :return: 可调用的刷新函数，或 None
    """
    try:
        from app.sdk.services import MediaServerHelper

        helper = MediaServerHelper()
        service = helper.get_service(server_name)
        instance = getattr(service, "instance", None) if service else None
    except Exception:
        return None
    if instance is None:
        return None
    # 常见命名：refresh_item_metadata / refresh_item
    for attr in ("refresh_item_metadata", "refresh_item"):
        func = getattr(instance, attr, None)
        if callable(func):
            def _call(path: str, _func=func) -> bool:
                """按文件路径刷新单个条目。"""
                return bool(_func(path))

            return _call
    return None


class MediaServerRefresher:
    """
    字幕后刷新媒体服务器条目，让新字幕立刻出现在媒体库里。

    即调用媒体服务器的条目刷新接口（POST /Items/{id}/Refresh）。
    """

    def __init__(self) -> None:
        """初始化刷新器。"""
        self._lock = threading.Lock()

    def refresh_paths(self, paths: List[str]) -> Dict[str, Any]:
        """
        按文件路径刷新对应媒体服务器条目。

        :param paths: 视频绝对路径列表
        :return: {requested, refreshed, errors}
        """
        result: Dict[str, Any] = {"requested": len(paths or []), "refreshed": 0, "errors": []}
        if not paths:
            return result
        helper = _media_server_helper()
        if helper is None:
            result["errors"].append("媒体服务器服务不可用")
            return result
        try:
            services = helper.get_services()
        except Exception as err:
            result["errors"].append(str(err)[:120])
            return result
        for path in paths:
            done = False
            for name, service in (services or {}).items():
                instance = getattr(service, "instance", None) or getattr(service, "module", None)
                if instance is None:
                    continue
                refresh_one = getattr(instance, "refresh_item_by_path", None)
                if not callable(refresh_one):
                    refresh_one = _refresh_via_chain(name)
                if refresh_one is None:
                    continue
                try:
                    if refresh_one(path):
                        result["refreshed"] += 1
                        done = True
                        break
                except Exception as err:
                    result["errors"].append(f"{name}: {str(err)[:80]}")
            if not done:
                result["errors"].append(f"未匹配到条目：{path}")
        return result
