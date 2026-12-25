"""
目录选项：媒体库目录下拉（设定-目录）与下载目录列表。

选项都以宿主当前配置为准，插件不缓存旧值；插件只处理本机可访问的本地目录。
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from app.sdk.logging import logger

# 允许的媒体库目录类型（电影为主，电视剧目录同样可能存在原盘）
LIBRARY_DIRECTORY_TYPES = {"电影", "movie", "电视剧", "tv"}


def _directory_helper() -> Any:
    """
    延迟构造宿主目录帮助类。

    :return: DirectoryHelper 实例；不可用时返回 None
    """
    try:
        from app.application.directory import DirectoryHelper
    except Exception as err:  # pragma: no cover - 宿主缺少目录服务
        logger.warning(f"BDMV Remux：目录服务不可用 {err}")
        return None
    return DirectoryHelper()


def library_directory_options() -> List[Dict[str, str]]:
    """
    读取媒体库目录下拉选项。

    :return: [{title, value, path}] 形式，value 为目录别名
    """
    helper = _directory_helper()
    if helper is None:
        return []
    options: List[Dict[str, str]] = []
    seen: set[str] = set()
    try:
        directories = helper.get_library_dirs()
    except Exception as err:
        logger.warning(f"BDMV Remux：读取媒体库目录失败 {err}")
        return []
    for directory in directories or []:
        name = str(getattr(directory, "name", "") or "").strip()
        path = str(getattr(directory, "library_path", "") or "").strip()
        storage = str(getattr(directory, "storage", "") or getattr(directory, "library_storage", "") or "local")
        media_type = str(getattr(directory, "media_type", "") or "").strip()
        if not name or not path or name in seen:
            continue
        if storage and storage != "local":
            continue
        if media_type and media_type not in LIBRARY_DIRECTORY_TYPES:
            continue
        kind = "电视剧" if media_type in {"电视剧", "tv"} else "电影"
        options.append({
            "title": f"{name}（{kind} · {path}）",
            "value": name,
            "path": path,
        })
        seen.add(name)
    return options


def download_directory_options() -> List[Dict[str, str]]:
    """
    读取下载目录下拉选项。

    :return: [{title, value, path}] 形式，value 为目录名（无名称时为路径）
    """
    helper = _directory_helper()
    if helper is None:
        return []
    options: List[Dict[str, str]] = []
    seen: set[str] = set()
    try:
        directories = helper.get_download_dirs()
    except Exception as err:
        logger.warning(f"BDMV Remux：读取下载目录失败 {err}")
        return []
    for directory in directories or []:
        path = str(getattr(directory, "download_path", "") or "").strip()
        storage = str(getattr(directory, "storage", "") or "local")
        if not path or storage != "local":
            continue
        name = str(getattr(directory, "name", "") or "").strip() or path
        if name in seen:
            continue
        kind = str(getattr(directory, "media_type", "") or "").strip()
        title = f"{name}（{kind} · {path}）" if kind else f"{name}（{path}）"
        options.append({"title": title, "value": name, "path": path})
        seen.add(name)
    return options


def library_path_by_name(name: Optional[str]) -> Optional[str]:
    """
    按目录别名查询媒体库路径。

    :param name: 目录别名
    :return: 媒体库路径；未找到时返回 None
    """
    if not name:
        return None
    for option in library_directory_options():
        if option["value"] == str(name).strip():
            return option["path"]
    return None


def download_path_by_name(name: Optional[str]) -> Optional[str]:
    """
    按目录名查询下载目录路径。

    :param name: 目录名
    :return: 下载目录路径；未找到时返回 None
    """
    if not name:
        return None
    for option in download_directory_options():
        if option["value"] == str(name).strip():
            return option["path"]
    return None


def resolve_directory(name: str, stored_path: Optional[str], library: bool = True) -> Optional[Path]:
    """
    解析配置中选定的目录。

    优先使用目录别名当前的路径；目录被改名或删除时回退到保存时记录的路径。

    :param name: 目录名称
    :param stored_path: 保存时记录的路径
    :param library: 是否为媒体库目录
    :return: 存在的目录路径；不可用时返回 None
    """
    resolved = library_path_by_name(name) if library else download_path_by_name(name)
    for candidate in (resolved, stored_path):
        if not candidate:
            continue
        path = Path(str(candidate))
        if path.is_dir():
            return path
    return None
