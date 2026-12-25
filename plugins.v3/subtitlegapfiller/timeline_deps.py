"""调轴的第三方依赖：加载、状态自检与运行环境注入。

时间轴校正（FFT 互相关 + webrtcvad 语音检测）除了 ffmpeg 之外还要三个 Python 包：
- pysubs2：读写 SRT/ASS/SSA/VTT 字幕（改写时间轴必需）
- webrtcvad-wheels：webrtcvad 的预编译分发版，判断「哪一段有语音」
- numpy：FFT 与信号处理

和 opencc / chardet 一样，这三样都不是 MoviePilot 的显式依赖，容器重建就没了。
区别在于**插件 import 的时机**：textlibs 是按需加载，而 numpy / webrtcvad 可能在
任何模块里被直接 import，因此这里除了提供加载函数，还会在插件初始化时把
持久化目录注入 sys.path（见 prepare_environment），保证任何调用点都能拿到已安装的包。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.log import logger

# 与 py7zr / subtitlelib / tesseract 同级的持久化目录（三个包也可以各用各的目录）
DEFAULT_LIB_DIR = "/config/tools/subtitlelib"

# 依赖清单：pip 包名 → 各依赖共用的导入名
# 注意 numpy 用 python -m pip 装到独立目录时会和宿主自带的那份打架，
# 所以安装时只按「缺失才装」处理，已能导入就跳过（见 plan）
TIMELINE_PACKAGES: Dict[str, str] = {
    "pysubs2": "pysubs2",
    "webrtcvad-wheels": "webrtcvad",
    "numpy": "numpy",
}

# 涉及调轴的模块，安装/重载后需要清掉，否则会继续用旧的失败导入结果
_MODULE_ROOTS = ("pysubs2", "webrtcvad", "_webrtcvad", "numpy", "numpy_distutils", "numpy.libs")

_ENV_READY = ""
# 已经注入 sys.path 的目录集合：三个依赖各有目录，逐个注入，互不抵消
_INJECTED: List[str] = []


def resolve_lib_dir(configured: str = "") -> Path:
    """
    解析调轴依赖目录。

    :param configured: 用户配置的目录
    :return: 目录路径
    """
    text = str(configured or "").strip()
    return Path(text) if text else Path(DEFAULT_LIB_DIR)


def _inject(text: str) -> None:
    """
    把一个目录放进 sys.path 最前面，并补上可能的库目录。

    :param text: 目录字符串
    """
    import importlib

    if not text:
        return
    if text in sys.path:
        sys.path.remove(text)
    sys.path.insert(0, text)
    if text not in _INJECTED:
        _INJECTED.append(text)
    directory = Path(text)
    lib_paths = [str(directory / "lib"), str(directory / "libs")]
    existing = os.environ.get("LD_LIBRARY_PATH", "").split(":")
    parts = [path for path in lib_paths if Path(path).is_dir() and path not in existing]
    if parts:
        os.environ["LD_LIBRARY_PATH"] = ":".join(parts + ([os.environ["LD_LIBRARY_PATH"]] if
                                                          os.environ.get("LD_LIBRARY_PATH") else []))
    importlib.invalidate_caches()


def prepare_environment(lib_dirs: Any = "") -> Dict[str, Any]:
    """
    把一个或多个依赖目录注入 sys.path 与 LD_LIBRARY_PATH。

    pysubs2 / webrtcvad-wheels / numpy 可以分别装在各自的目录里，
    所以这里接受「目录字符串」或「目录列表」，全部注入且互不覆盖；
    同一目录只注入一次，重复调用没有额外开销。

    :param lib_dirs: 目录或目录列表
    :return: {directories, exists, ready}
    """
    global _ENV_READY
    if isinstance(lib_dirs, (list, tuple, set)):
        candidates = [str(item).strip() for item in lib_dirs if str(item or "").strip()]
    else:
        candidates = [str(lib_dirs or "").strip()] if str(lib_dirs or "").strip() else []
    if not candidates:
        candidates = [str(DEFAULT_LIB_DIR)]
    injected: List[str] = []
    for text in reversed(candidates):       # 后注入的排最前，保持「先到先得」不变
        if not Path(text).is_dir():
            continue
        _inject(text)
        injected.append(text)
    info = {
        "directories": injected or candidates,
        "exists": bool(injected),
        "ready": bool(injected),
    }
    _ENV_READY = "|".join(candidates)
    return info


def clear_modules() -> None:
    """清掉调轴相关模块的导入缓存，让下一次 import 从新目录加载。"""
    global _ENV_READY
    for name in list(sys.modules):
        if name.split(".")[0] in _MODULE_ROOTS:
            sys.modules.pop(name, None)
    _ENV_READY = ""


def _package_version(module: Any, fallback: str = "") -> str:
    """
    读模块版本：先看 __version__，再看看 dist-info 里的元数据。

    :param module: 已导入的模块
    :param fallback: 兜底版本
    :return: 版本字符串
    """
    version = str(getattr(module, "__version__", "") or "")
    if version:
        return version
    try:
        from importlib.metadata import version as dist_version

        return dist_version(fallback) if fallback else ""
    except Exception:
        return ""


def _version_from_distinfo(module_path: str, package: str) -> str:
    """
    从模块所在目录的 dist-info 里读版本号。

    持久化目录是运行时注入 sys.path 的，importlib.metadata 的默认搜索
    不一定包含它，所以直接看目录里的 <名字>-<版本>.dist-info。

    :param module_path: 模块文件路径
    :param package: 分发名
    :return: 版本；找不到为空
    """
    if not module_path:
        return ""
    try:
        base = Path(module_path).parent.parent
        keys = {str(package).lower().replace("_", "-")}
        for dist in base.glob("*.dist-info"):
            stem = dist.name[: -len(".dist-info")]
            if "-" not in stem:
                continue
            name, version = stem.rsplit("-", 1)
            if name.lower().replace("_", "-") in keys:
                return version
    except OSError:
        return ""
    return ""


def _probe_one(package: str, module_name: str) -> Dict[str, Any]:
    """
    探测单个依赖是否可用、装在哪里、版本多少。

    :param package: pip 包名
    :param module_name: 导入名
    :return: 条目
    """
    item: Dict[str, Any] = {
        "name": package,
        "module": module_name,
        "available": False,
        "version": "",
        "path": "",
        # numpy 缺失只影响 FFT 加速，pysubs2 缺失则完全无法调轴
        "required": package in ("pysubs2", "webrtcvad-wheels"),
    }
    try:
        # 已导入过的模块直接从 sys.modules 取：重复 import 可能撞上
        # 「cannot load module more than once per process」（从别的路径
        # 再导入同名 C 扩展时很常见），但那份其实完全可用
        module = sys.modules.get(module_name)
        if module is None:
            __import__(module_name)
            module = sys.modules.get(module_name)
        item["available"] = module is not None
        item["path"] = str(getattr(module, "__file__", "") or "")
        item["version"] = _package_version(module, package) if module else ""
        if item["available"] and not item["version"]:
            # 从 __file__ 旁找 <名字>-<版本>.dist-info，补上版本号
            item["version"] = _version_from_distinfo(item["path"], package)
    except Exception as err:
        item["error"] = f"{type(err).__name__}: {err}"
    return item


def probe(lib_dirs: Any = "", dirs: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    逐个尝试导入调轴依赖，返回每项的可用性、版本与所属目录。

    导入前会先注入所有依赖目录（prepare_environment），所以「装好就能用」；
    每个包可以放在不同目录（dirs），也可以共用一个目录（lib_dirs）。

    :param lib_dirs: 共用目录或目录列表
    :param dirs: {pip 包名: 目录}，按包指定目录
    :return: {directory, directories, items, available}
    """
    dirs = dirs or {}
    all_dirs: List[str] = []
    for package in TIMELINE_PACKAGES:
        text = str(dirs.get(package) or "").strip()
        if text and text not in all_dirs:
            all_dirs.append(text)
    prepare_environment(all_dirs or lib_dirs)
    items = [_probe_one(package, module_name) for package, module_name in TIMELINE_PACKAGES.items()]
    for item in items:
        item["directory"] = str(dirs.get(item["name"]) or (all_dirs[0] if all_dirs else resolve_lib_dir(
            lib_dirs if isinstance(lib_dirs, str) else "")))
    available = all(item["available"] for item in items if item["required"])
    return {
        "directory": all_dirs[0] if all_dirs else str(resolve_lib_dir(lib_dirs if isinstance(lib_dirs, str) else "")),
        "directories": all_dirs or [str(resolve_lib_dir(""))],
        "items": items,
        "available": available,
    }


def missing(lib_dirs: Any = "", dirs: Optional[Dict[str, str]] = None) -> List[str]:
    """
    还缺哪些 pip 包。

    :param lib_dirs: 共用目录或目录列表
    :param dirs: {pip 包名: 目录}
    :return: 缺失的 pip 包名
    """
    return [item["name"] for item in probe(lib_dirs, dirs)["items"] if not item["available"]]
