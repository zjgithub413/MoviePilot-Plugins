"""
下拉选项来源：优先级规则组与媒体库目录别名。

规则组来自宿主「设定-规则-优先级规则组」，媒体库目录来自「设定-目录」中的
目录别名及其对应的本地媒体库路径。两者都以宿主当前配置为准，插件不缓存旧值。
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from app.application.directory import DirectoryHelper
from app.sdk.logging import logger
from app.sdk.services import RuleHelper

# 目录条目允许的媒体类型：电影及电视剧（两者都可能有 BDMV 原盘），另含音乐视频
MOVIE_DIRECTORY_TYPES = {"电影", "movie", "电视剧", "tv", "音乐视频", "musicvideo"}


def rule_group_options() -> List[Dict[str, str]]:
    """
    读取优先级规则组下拉选项。

    :return: [{title, value}] 形式的选项列表
    """
    try:
        groups = RuleHelper().get_rule_groups()
    except Exception as err:
        logger.warning(f"重复清理：读取优先级规则组失败 {err}")
        return []
    options: List[Dict[str, str]] = []
    for group in groups:
        name = str(getattr(group, "name", "") or "").strip()
        if not name:
            continue
        media_type = str(getattr(group, "media_type", "") or "").strip()
        title = name if not media_type else f"{name}（{media_type}）"
        options.append({"title": title, "value": name})
    return options


def library_directory_options() -> List[Dict[str, str]]:
    """
    读取媒体库目录下拉选项（目录别名 + 本地媒体库路径）。

    仅返回本机可访问的本地媒体库目录，远程存储目录无法直接扫描文件系统。
    电影与电视剧目录都可选：电视剧同样可能存在 BDMV 蓝光原盘。

    :return: [{title, value}] 形式的选项列表；value 为目录别名
    """
    options: List[Dict[str, str]] = []
    seen: set[str] = set()
    try:
        directories = DirectoryHelper().get_library_dirs()
    except Exception as err:
        logger.warning(f"重复清理：读取媒体库目录失败 {err}")
        return options
    for directory in directories:
        name = str(getattr(directory, "name", "") or "").strip()
        path = str(getattr(directory, "library_path", "") or "").strip()
        storage = str(getattr(directory, "library_storage", "local") or "local")
        media_type = str(getattr(directory, "media_type", "") or "").strip()
        if not name or not path or name in seen:
            continue
        if storage and storage != "local":
            continue
        if media_type and media_type not in MOVIE_DIRECTORY_TYPES:
            continue
        kind = "电视剧" if media_type in {"电视剧", "tv"} else "电影"
        title = f"{name}（{kind} · {path}）"
        options.append({"title": title, "value": name})
        seen.add(name)
    return options


def library_path_by_name(name: Optional[str]) -> Optional[str]:
    """
    按目录别名查询本地媒体库路径。

    :param name: 目录别名
    :return: 媒体库路径；未找到时返回 None
    """
    if not name:
        return None
    try:
        directories = DirectoryHelper().get_library_dirs()
    except Exception:
        return None
    for directory in directories:
        if str(getattr(directory, "name", "") or "").strip() != str(name).strip():
            continue
        path = str(getattr(directory, "library_path", "") or "").strip()
        if path:
            return path
    return None


def resolve_scan_root(directory_name: str, stored_path: Optional[str] = None) -> Optional[Path]:
    """
    解析映射组实际要扫描的目录。

    优先使用目录别名当前对应的媒体库路径；目录被改名或删除时回退到保存时记录的路径。

    :param directory_name: 目录别名
    :param stored_path: 保存的媒体库路径
    :return: 存在的目录路径，无法解析时返回 None
    """
    for candidate in (library_path_by_name(directory_name), stored_path):
        if not candidate:
            continue
        path = Path(str(candidate))
        if path.is_dir():
            return path
    return None
