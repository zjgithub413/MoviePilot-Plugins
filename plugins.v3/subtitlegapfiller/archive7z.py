"""7z 解压支持：从用户指定的目录动态加载 py7zr。

py7zr 不随 MoviePilot 镜像提供，需要用户自行下载放到持久化目录
（默认 /config/tools/py7zr），这样容器重建后依然可用。
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from app.log import logger

DEFAULT_PY7ZR_DIR = "/config/tools/py7zr"
RECOMMENDED_VERSION = "1.1.4"
DOWNLOAD_PAGE = "https://pypi.org/project/py7zr/#files"


def resolve_py7zr_dir(configured: str = "") -> Path:
    """
    解析 py7zr 安装目录。

    :param configured: 用户配置的目录
    :return: 目录路径
    """
    text = str(configured or "").strip()
    return Path(text) if text else Path(DEFAULT_PY7ZR_DIR)


def _ensure_on_path(directory: Path) -> bool:
    """
    把目录临时加入 sys.path。

    :param directory: 目录
    :return: 目录是否存在
    """
    if not directory.is_dir():
        return False
    text = str(directory)
    if text not in sys.path:
        sys.path.insert(0, text)
    return True


def load_py7zr(config: Dict[str, Any]) -> Optional[Any]:
    """
    按配置加载 py7zr 模块。

    先查进程内已安装的包，再从配置目录 / 默认目录加载。

    :param config: 插件配置
    :return: py7zr 模块，不可用时返回 None
    """
    if not config.get("enable_7z"):
        return None
    # 1) 已经在环境里
    try:
        return importlib.import_module("py7zr")
    except Exception:
        pass
    # 2) 从用户目录加载
    candidates = []
    configured = resolve_py7zr_dir(str(config.get("py7zr_dir") or ""))
    candidates.append(configured)
    if configured != Path(DEFAULT_PY7ZR_DIR):
        candidates.append(Path(DEFAULT_PY7ZR_DIR))
    for directory in candidates:
        if not _ensure_on_path(directory):
            continue
        importlib.invalidate_caches()
        try:
            module = importlib.import_module("py7zr")
            logger.info(f"字幕补齐：已从 {directory} 加载 py7zr {getattr(module, '__version__', '')}")
            return module
        except Exception as err:
            logger.debug(f"字幕补齐：从 {directory} 加载 py7zr 失败 {err}")
            continue
    return None


def diagnostic(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    7z 支持状态自检，供设置页显示。

    :param config: 插件配置
    :return: 状态信息
    """
    enabled = bool(config.get("enable_7z"))
    directory = resolve_py7zr_dir(str(config.get("py7zr_dir") or ""))
    module = load_py7zr(config) if enabled else None
    # 「装上了没有」与「是否启用」分开：开关关着时也要能看出 py7zr 在不在，
    # 否则装完还显示「未找到 py7zr」、安装成功的提示也变红
    probe = load_py7zr({**config, "enable_7z": True}) if not enabled else module
    installed = probe is not None
    installed_version = str(getattr(probe, "__version__", "")) if probe else ""
    wheels = []
    if directory.is_dir():
        try:
            wheels = sorted(path.name for path in directory.iterdir()
                            if path.is_file() and path.suffix.lower() == ".whl")
        except OSError:
            wheels = []
    return {
        "enabled": enabled,
        "directory": str(directory),
        "directory_exists": directory.is_dir(),
        "available": module is not None,
        "installed": installed,
        "installed_version": installed_version,
        "version": str(getattr(module, "__version__", "")) if module else "",
        "recommended_version": RECOMMENDED_VERSION,
        "download_page": DOWNLOAD_PAGE,
        # 目录里待安装的 whl（上传后点「安装」即可）
        "wheels": wheels,
        "wheel_count": len(wheels),
    }
