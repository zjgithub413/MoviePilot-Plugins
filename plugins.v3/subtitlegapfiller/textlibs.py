"""字幕文本处理依赖的加载与状态自检。

繁简转换与编码检测需要两个第三方库：
- opencc：官方 C++ 绑定版转换质量最好（/config/tools/subtitlelib 持久化安装）
- chardet：编码检测

两者都不是 MoviePilot 的显式依赖，容器重建有丢失风险，因此本模块按优先级
从持久化目录加载，并支持回退到纯 Python 实现（opencc-python-reimplemented），
以便在缺失时给出明确状态而不是静默失效。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from app.log import logger

DEFAULT_LIB_DIR = "/config/tools/subtitlelib"
_LOADED: Dict[str, Any] = {}


def resolve_lib_dir(configured: str = "") -> Path:
    """
    解析依赖库目录。

    :param configured: 用户配置的目录
    :return: 目录路径
    """
    text = str(configured or "").strip()
    return Path(text) if text else Path(DEFAULT_LIB_DIR)


def _import_from(directory: Path, module_name: str) -> Optional[Any]:
    """
    先把目录加入 sys.path 再导入模块。

    :param directory: 目录
    :param module_name: 模块名
    :return: 模块或 None
    """
    import importlib
    import sys

    if directory.is_dir():
        text = str(directory)
        if text not in sys.path:
            sys.path.insert(0, text)
    try:
        importlib.invalidate_caches()
        return importlib.import_module(module_name)
    except Exception:
        return None


def load_opencc(lib_dir: str = "", extra_dirs: Optional[List[str]] = None) -> Optional[Any]:
    """
    加载 opencc：优先持久化目录里的官方版，其次环境内已有版本。

    :param lib_dir: 依赖库目录
    :param extra_dirs: 额外观测目录（如独立的 opencc 目录），按顺序尝试
    :return: opencc 模块或 None
    """
    if "opencc" in _LOADED:
        return _LOADED["opencc"]
    module = None
    for candidate in [lib_dir, *(extra_dirs or [])]:
        directory = resolve_lib_dir(candidate)
        module = _import_from(directory, "opencc")
        if module is not None:
            break
    if module is None:
        try:
            import opencc as module  # type: ignore
        except Exception:
            module = None
    if module is not None:
        version = str(getattr(module, "__version__", "") or "未知")
        logger.info(f"字幕补齐：已加载 opencc {version}")
    _LOADED["opencc"] = module
    return module


def load_chardet(lib_dir: str = "", extra_dirs: Optional[List[str]] = None) -> Optional[Any]:
    """
    加载 chardet：优先持久化目录，其次环境内已有版本。

    :param lib_dir: 依赖库目录
    :param extra_dirs: 额外观测目录（如独立的 chardet 目录），按顺序尝试
    :return: chardet 模块或 None
    """
    if "chardet" in _LOADED:
        return _LOADED["chardet"]
    module = None
    for candidate in [lib_dir, *(extra_dirs or [])]:
        directory = resolve_lib_dir(candidate)
        module = _import_from(directory, "chardet")
        if module is not None:
            break
    if module is None:
        try:
            import chardet as module  # type: ignore
        except Exception:
            module = None
    _LOADED["chardet"] = module
    return module


def describe_opencc(module: Any) -> str:
    """
    描述 opencc 的实现来源，区分官方版与纯 Python 重实现。

    :param module: 模块
    :return: 说明
    """
    if module is None:
        return "未安装"
    return _describe_opencc_module(module)


def _describe_opencc_module(module: Any) -> str:
    """
    opencc 模块的来源描述（内部实现）。

    :param module: 模块
    :return: 说明
    """
    path = str(getattr(module, "__file__", "") or "")
    version = str(getattr(module, "__version__", "") or "")
    if "reimplemented" in path or (not version and "opencc/__init__.py" in path):
        return f"纯 Python 重实现版{(' ' + version) if version else ''}"
    return f"官方 OpenCC {version or ''}".strip()


def _wheel_names(directory: str) -> List[str]:
    """
    列出某目录里的 whl 文件名。

    :param directory: 目录
    :return: 文件名列表
    """
    path = resolve_lib_dir(directory)
    if not path.is_dir():
        return []
    try:
        return sorted(item.name for item in path.iterdir()
                      if item.is_file() and item.suffix.lower() == ".whl")
    except OSError:
        return []


def status(lib_dir: str = "", *, opencc_dir: str = "", chardet_dir: str = "") -> Dict[str, Any]:
    """
    依赖状态自检，供设置页显示。

    :param lib_dir: 依赖库目录
    :param opencc_dir: opencc 独立目录（为空时退回 lib_dir）
    :param chardet_dir: chardet 独立目录（为空时退回 lib_dir）
    :return: 状态
    """
    directory = resolve_lib_dir(lib_dir)
    cc_dir = str(opencc_dir or lib_dir or "")
    cd_dir = str(chardet_dir or lib_dir or "")
    cc = load_opencc(cc_dir, extra_dirs=[lib_dir])
    cd = load_chardet(cd_dir, extra_dirs=[lib_dir])
    wheels: list = []
    if directory.is_dir():
        try:
            wheels = sorted(path.name for path in directory.iterdir()
                            if path.is_file() and path.suffix.lower() == ".whl")
        except OSError:
            wheels = []
    return {
        "directory": str(directory),
        "directory_exists": directory.is_dir(),
        "opencc_available": cc is not None,
        "opencc_source": describe_opencc(cc),
        "opencc_dir": cc_dir,
        "opencc_wheels": _wheel_names(cc_dir),
        "chardet_available": cd is not None,
        "chardet_version": str(getattr(cd, "__version__", "")) if cd else "",
        "chardet_dir": cd_dir,
        "chardet_wheels": _wheel_names(cd_dir),
        # 目录里待安装的 whl（离线安装用）
        "wheels": wheels,
        "wheel_count": len(wheels),
    }
