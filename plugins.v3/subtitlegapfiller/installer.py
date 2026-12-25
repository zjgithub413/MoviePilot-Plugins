"""py7zr 安装器：优先联网自动安装（含全部依赖），无网络时退回离线 whl 安装。

py7zr 不是单文件包，它硬依赖 8 个包（brotli、inflate64、multivolumefile、psutil、
pybcj、pycryptodomex、pyppmd、texttable），少一个都无法 import。
所以「安装」按钮默认走联网安装，让包管理器自己拉齐依赖；容器无外网时才提示用户
把 9 个 whl 一起放进目录走离线安装。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from app.log import logger

# py7zr 1.1.4 的完整依赖清单，用于校验与提示
PY7ZR_REQUIREMENTS = (
    "py7zr",
    "brotli",
    "inflate64",
    "multivolumefile",
    "psutil",
    "pybcj",
    "pycryptodomex",
    "pyppmd",
    "texttable",
)

PYTHON_BIN = "/opt/venv/bin/python"
DEFAULT_VERSION = "1.1.4"


def find_wheels(directory: Path) -> List[Path]:
    """
    列出目录下的所有 wheel 文件。

    :param directory: 安装目录
    :return: whl 列表
    """
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() == ".whl")


def installed_packages(directory: Path) -> Dict[str, str]:
    """
    解析目录内已安装的包名与版本（读 dist-info 目录名）。

    两种目录名都要认：pysubs2-1.9.1.dist-info、webrtcvad_wheels-2.0.14.dist-info。
    名字取自 dist-info 的「元数据目录名」，装进目录的包不会出现在
    importlib.metadata.distributions() 的默认搜索路径里（插件目录是运行时注入的），
    直接读文件名最稳。

    :param directory: 安装目录
    :return: {包名: 版本}
    """
    result: Dict[str, str] = {}
    if not directory.is_dir():
        return result
    for entry in directory.iterdir():
        if not entry.is_dir() or not entry.name.endswith(".dist-info"):
            continue
        stem = entry.name[: -len(".dist-info")]
        if "-" not in stem:
            continue
        name, version = stem.rsplit("-", 1)
        # 分发名里的下划线等价于连字符（pip 把 webrtcvad-wheels 存成 webrtcvad_wheels）
        result[name.lower().replace("_", "-")] = version
    return result


def _dist_key(name: str) -> str:
    """
    规范化分发名：下划线与连字符、大小写都视为同一个包。

    :param name: 包名
    :return: 规范化后的名字
    """
    return str(name or "").strip().lower().replace("_", "-")


def module_present(directory: Path, module: str) -> bool:
    """
    目录里是否已经有该模块（不导入，只看文件）。

    有的包安装后给的 dist-info 名字和 import 名不同（如 webrtcvad-wheels → webrtcvad），
    只看 dist-info 会误判为缺失，这里再按模块文件/目录名兜底。

    :param directory: 安装目录
    :param module: 导入名
    :return: 是否存在
    """
    if not directory.is_dir():
        return False
    patterns = [f"{module}.py", f"{module}.so", f"{module}.pyd", f"{module}.*.so", f"{module}"]
    for pattern in patterns:
        try:
            if any(directory.glob(pattern)):
                return True
        except OSError:
            continue
    return False


def missing_requirements(directory: Path) -> List[str]:
    """
    哪些 py7zr 依赖还没装。

    :param directory: 安装目录
    :return: 缺失包名列表
    """
    installed = installed_packages(directory)
    return [name for name in PY7ZR_REQUIREMENTS if name not in installed]


def _run(command: List[str], *, timeout: int = 600) -> Dict[str, Any]:
    """
    执行一条安装命令。

    :param command: 命令与参数
    :param timeout: 超时秒数
    :return: {success, output}
    """
    try:
        completed = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=timeout, check=False,
        )
        output = (completed.stdout or b"").decode("utf-8", errors="ignore")
        return {"success": completed.returncode == 0, "output": output[-3000:]}
    except Exception as err:
        return {"success": False, "output": str(err)}


def install_online(directory: Path, version: str = DEFAULT_VERSION) -> Dict[str, Any]:
    """
    联网安装 py7zr 及其全部依赖到目标目录。

    :param directory: 安装目录
    :param version: py7zr 版本
    :return: 结果
    """
    directory.mkdir(parents=True, exist_ok=True)
    requirement = f"py7zr=={version}"
    commands = [
        ["uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, requirement],
        [PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), requirement],
    ]
    last = ""
    for command in commands:
        if not shutil.which(command[0]) and not Path(command[0]).exists():
            continue
        result = _run(command)
        last = result.get("output", "")
        if result["success"]:
            return {"success": True, "mode": "online", "output": last}
    return {"success": False, "mode": "online", "output": last or "没有可用的 uv 或 pip 命令"}


def install_offline(directory: Path) -> Dict[str, Any]:
    """
    从目录内的 whl 离线安装。

    :param directory: 安装目录
    :return: 结果
    """
    wheels = find_wheels(directory)
    if not wheels:
        return {"success": False, "mode": "offline", "output": "目录里没有 .whl 文件"}
    commands = [
        ["uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, "--no-index"] + [str(p) for p in wheels],
        [PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), "--no-index"] + [str(p) for p in wheels],
    ]
    last = ""
    for command in commands:
        if not shutil.which(command[0]) and not Path(command[0]).exists():
            continue
        result = _run(command)
        last = result.get("output", "")
        if result["success"]:
            return {"success": True, "mode": "offline", "output": last, "wheels": [p.name for p in wheels]}
    return {"success": False, "mode": "offline", "output": last, "wheels": [p.name for p in wheels]}


def install(directory: Path, version: str = DEFAULT_VERSION) -> Dict[str, Any]:
    """
    安装 py7zr：先尝试联网自动装齐依赖，失败再退回离线 whl 安装。

    :param directory: 安装目录
    :param version: py7zr 版本
    :return: 统一格式的安装结果
    """
    directory.mkdir(parents=True, exist_ok=True)

    logger.info(f"字幕补齐：尝试联网安装 py7zr {version} 到 {directory}")
    online = install_online(directory, version)
    missing = missing_requirements(directory)
    if online["success"] and not missing:
        return {
            "success": True,
            "mode": "online",
            "message": f"已联网安装 py7zr {version} 及全部依赖",
            "installed": installed_packages(directory),
            "missing": [],
            "output": online.get("output", ""),
        }

    # 联网失败或依赖不全：退回离线
    wheels = find_wheels(directory)
    if wheels:
        logger.info(f"字幕补齐：联网安装未完成，改用目录内 {len(wheels)} 个 whl 离线安装")
        offline = install_offline(directory)
        missing = missing_requirements(directory)
        if offline["success"] and not missing:
            return {
                "success": True,
                "mode": "offline",
                "message": "已离线安装 py7zr 及全部依赖",
                "installed": installed_packages(directory),
                "missing": [],
                "wheels": offline.get("wheels", []),
                "output": offline.get("output", ""),
            }
        return {
            "success": False,
            "mode": "offline",
            "message": f"离线安装失败，仍缺少：{', '.join(missing) or '未知'}",
            "installed": installed_packages(directory),
            "missing": missing,
            "wheels": offline.get("wheels", []),
            "output": offline.get("output", "") or online.get("output", ""),
        }

    return {
        "success": False,
        "mode": "online",
        "message": (
            "联网安装失败，且目录里没有可用的 whl。"
            "请检查容器能否访问外网，或按说明把 py7zr 及其 8 个依赖的 whl 上传到该目录后重试"
        ),
        "installed": installed_packages(directory),
        "missing": missing,
        "output": online.get("output", ""),
    }

# ---------------------------------------------------------------------------
# subtitlelib：繁简转换（opencc）与编码检测（chardet）
# ---------------------------------------------------------------------------

SUBTITLELIB_REQUIREMENTS = ("opencc", "chardet")


def subtitlelib_missing(directory: Path) -> List[str]:
    """
    subtitlelib 还缺哪些包。

    :param directory: 安装目录
    :return: 缺失包名
    """
    installed = installed_packages(directory)
    return [name for name in SUBTITLELIB_REQUIREMENTS if name not in installed]


def install_subtitlelib(directory: Path) -> Dict[str, Any]:
    """
    安装 opencc 与 chardet 到指定目录。

    与 py7zr 一致：先联网自动安装，失败再退回目录内 whl 离线安装。
    opencc 官方版是 C++ 绑定，转换质量与纯 Python 重实现版基本一致，
    但装到持久化目录可避免容器重建后功能失效。

    :param directory: 安装目录
    :return: 统一格式的安装结果
    """
    directory.mkdir(parents=True, exist_ok=True)

    logger.info(f"字幕补齐：尝试联网安装 opencc / chardet 到 {directory}")
    online = _run([
        "uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, "opencc", "chardet"
    ])
    if not online["success"]:
        online = _run([
            PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), "opencc", "chardet"
        ])
    missing = subtitlelib_missing(directory)
    if online["success"] and not missing:
        return {
            "success": True,
            "mode": "online",
            "message": "已联网安装 opencc 与 chardet",
            "installed": installed_packages(directory),
            "missing": [],
            "output": online.get("output", ""),
        }

    wheels = find_wheels(directory)
    if wheels:
        logger.info(f"字幕补齐：联网安装未完成，改用目录内 {len(wheels)} 个 whl 离线安装")
        offline = _run([
            "uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, "--no-index"
        ] + [str(path) for path in wheels])
        if not offline["success"]:
            offline = _run([
                PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), "--no-index"
            ] + [str(path) for path in wheels])
        missing = subtitlelib_missing(directory)
        if offline["success"] and not missing:
            return {
                "success": True,
                "mode": "offline",
                "message": "已离线安装 opencc 与 chardet",
                "installed": installed_packages(directory),
                "missing": [],
                "wheels": [path.name for path in wheels],
                "output": offline.get("output", ""),
            }
        return {
            "success": False,
            "mode": "offline",
            "message": f"离线安装失败，仍缺少：{', '.join(missing) or '未知'}",
            "installed": installed_packages(directory),
            "missing": missing,
            "wheels": [path.name for path in wheels],
            "output": offline.get("output", "") or online.get("output", ""),
        }

    return {
        "success": False,
        "mode": "online",
        "message": (
            "联网安装失败，且目录里没有可用的 whl。"
            "请检查容器能否访问外网，或把 opencc、chardet 的 whl 上传到该目录后重试"
        ),
        "installed": installed_packages(directory),
        "missing": missing,
        "output": online.get("output", ""),
    }

# ---------------------------------------------------------------------------
# 单包安装：opencc 与 chardet 各自独立目录，互不影响
# ---------------------------------------------------------------------------

def _install_single(directory: Path, package: str) -> Dict[str, Any]:
    """
    安装单个包到指定目录（优先联网，失败退回目录内 whl）。

    opencc 与 chardet 完全独立：各自的目录、各自的 whl、各自的安装结果，
    卸载或关闭其中一个不影响另一个。

    :param directory: 安装目录
    :param package: 包名
    :return: 统一格式的安装结果
    """
    directory.mkdir(parents=True, exist_ok=True)
    logger.info(f"字幕补齐：尝试联网安装 {package} 到 {directory}")

    online = _run([
        "uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, package
    ])
    if not online["success"]:
        online = _run([
            PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), package
        ])

    installed = installed_packages(directory)
    if online["success"] and package in installed:
        return {
            "success": True,
            "mode": "online",
            "message": f"已联网安装 {package}",
            "installed": installed,
            "missing": [],
            "output": online.get("output", ""),
        }

    wheels = find_wheels(directory)
    if wheels:
        logger.info(f"字幕补齐：联网安装未完成，改用目录内 {len(wheels)} 个 whl 离线安装 {package}")
        offline = _run([
            "uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, "--no-index"
        ] + [str(path) for path in wheels])
        if not offline["success"]:
            offline = _run([
                PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), "--no-index"
            ] + [str(path) for path in wheels])
        installed = installed_packages(directory)
        if offline["success"] and package in installed:
            return {
                "success": True,
                "mode": "offline",
                "message": f"已离线安装 {package}",
                "installed": installed,
                "missing": [],
                "wheels": [path.name for path in wheels],
                "output": offline.get("output", ""),
            }
        return {
            "success": False,
            "mode": "offline",
            "message": f"离线安装 {package} 失败：目录里没有匹配的 whl",
            "installed": installed,
            "missing": [package],
            "wheels": [path.name for path in wheels],
            "output": offline.get("output", "") or online.get("output", ""),
        }

    return {
        "success": False,
        "mode": "online",
        "message": (
            f"联网安装 {package} 失败，且目录里没有可用的 whl。"
            f"请检查容器能否访问外网，或把 {package} 的 whl 上传到该目录后重试"
        ),
        "installed": installed,
        "missing": [package],
        "output": online.get("output", ""),
    }


def install_opencc(directory: Path) -> Dict[str, Any]:
    """
    安装 opencc（繁简转换）。

    :param directory: 安装目录
    :return: 安装结果
    """
    return _install_single(directory, "opencc")


def install_chardet(directory: Path) -> Dict[str, Any]:
    """
    安装 chardet（编码识别）。

    :param directory: 安装目录
    :return: 安装结果
    """
    return _install_single(directory, "chardet")


# ---------------------------------------------------------------------------
# 调轴依赖：pysubs2 / webrtcvad-wheels / numpy
# ---------------------------------------------------------------------------

# webrtcvad 的原始工程只发源码包，装它需要编译 C 扩展；webrtcvad-wheels 是
# 同一份代码的预编译分发（导入名仍是 webrtcvad），离线部署时只认后者。
TIMELINE_REQUIREMENTS = {
    "pysubs2": "pysubs2",
    "webrtcvad-wheels": "webrtcvad",
    "numpy": "numpy",
}


def _rmtree_retry(func: Any, path: str, _exc: Any) -> None:
    """
    shutil.rmtree 的失败回调：先改权限再删一次，仍失败就交给上层兜底。

    :param func: 原操作（os.unlink / os.rmdir）
    :param path: 目标路径
    :param _exc: 原始异常信息（三元组）
    """
    import os
    import stat as _stat

    try:
        os.chmod(path, _stat.S_IRWXU)
        func(path)
    except Exception:
        pass


def _relax_permissions(root: Path) -> None:
    """
    递归放开目录权限，便于删除（失败忽略）。

    :param root: 目录
    """
    import os
    import stat as _stat

    try:
        os.chmod(root, _stat.S_IRWXU)
    except OSError:
        pass
    try:
        for child in root.rglob("*"):
            if child.is_dir() and not child.is_symlink():
                try:
                    os.chmod(child, _stat.S_IRWXU)
                except OSError:
                    continue
    except OSError:
        pass


def uninstall_packages(directory: Path, packages: List[str]) -> List[str]:
    """
    从安装目录里删除指定的调轴依赖（模块、包目录、dist-info 一并清掉）。

    只按「这些包的顶层目录项」精确匹配，不会顺手删掉 opencc / chardet 等
    同目录的其它包。目录名与模块名可能不同（webrtcvad-wheels → webrtcvad、
    numpy → numpy.libs），所以三种写法都认。

    :param directory: 安装目录
    :param packages: pip 包名列表
    :return: 实际删除的目录项名
    """
    removed: List[str] = []
    if not directory.is_dir() or not packages:
        return removed

    keys = set()
    for package in packages:
        module = TIMELINE_REQUIREMENTS.get(package, package)
        for candidate in (package, module):
            text = str(candidate).strip().lower()
            keys.update({text, text.replace("-", "_"), text.replace("_", "-")})

    def belongs(entry_name: str) -> bool:
        """目录项是否属于这些包。"""
        name = entry_name.lower()
        for key in keys:
            if name == key or name.startswith(key + "-") or name.startswith(key + "."):
                return True
        return False

    def force_remove(target: Path) -> None:
        """
        删除目录项；rmtree 失败（子目录非空、只读、FUSE 残留）时逐个再试。

        :param target: 文件或目录
        """
        if target.is_dir() and not target.is_symlink():
            # ignore_errors=False：失败会走 _rmtree_retry 改权限重试；
            # 全部都失败也不在这里抛，交给下面的逐项清理
            try:
                shutil.rmtree(target, onerror=_rmtree_retry)
            except Exception:
                pass
            if target.exists():
                # 仍然在：先删内容再删目录，避免一个顽固子目录导致整个包都留着
                for child in sorted(target.rglob("*"), key=lambda path: len(path.parts), reverse=True):
                    try:
                        if child.is_dir() and not child.is_symlink():
                            child.rmdir()
                        else:
                            child.unlink()
                    except OSError:
                        continue
                try:
                    target.rmdir()
                except OSError as err:
                    logger.warning(f"字幕补齐：删除目录失败 {target} {err}")
        else:
            try:
                target.unlink()
            except OSError as err:
                logger.warning(f"字幕补齐：删除文件失败 {target} {err}")

    # 先收集再删：删 numpy 会连带清 numpy.libs，边遍历边删会踩到已消失的路径
    entries = [entry for entry in list(directory.iterdir()) if belongs(entry.name)]
    # 兜底：目录本身的权限被收紧（例如 root 属主 0700）时，插件进程连列出内容都会失败，
    # 这里先放开权限再删。顺带确认「真的属于这些包」，避免误删其它目录
    for entry in entries:
        if entry.is_dir() and not entry.is_symlink():
            _relax_permissions(entry)
    for entry in entries:
        if not entry.exists():
            continue
        force_remove(entry)
        # 以删除后的实际状态为准：目录还在就不报「已删除」
        if entry.exists():
            logger.warning(f"字幕补齐：{entry.name} 未能完全删除，目录里可能还有被占用的文件")
            continue
        removed.append(entry.name)

    # 整包已被删掉时，再按「模块名 + .so/.py」清理顶层残留文件，
    # 否则下次 import 会优先加载这个孤立的 .so，报 cannot load module more than once
    for key in keys:
        for pattern in (f"{key}*.so", f"{key}*.pyd", f"{key}.py"):
            for leftover in directory.glob(pattern):
                if leftover.is_dir() or leftover.name in removed:
                    continue
                try:
                    leftover.unlink()
                    removed.append(leftover.name)
                except OSError as err:
                    logger.warning(f"字幕补齐：删除残留文件失败 {leftover} {err}")
    return removed


TIMELINE_DIR_KEYS = {
    "pysubs2": "pysubs2_dir",
    "webrtcvad-wheels": "webrtcvad_dir",
    "numpy": "numpy_dir",
}


def timeline_dirs(config: Optional[Dict[str, Any]] = None, fallback: str = "") -> Dict[str, str]:
    """
    取三个调轴依赖各自的安装目录。

    未单独配置的包回落到 fallback（一般是 timelib_dir / textlib_dir），
    这样老用户已经装在共享目录里的包仍然可用。

    :param config: 插件配置
    :param fallback: 兜底目录
    :return: {pip 包名: 目录}
    """
    data = config or {}
    base = (fallback or str(data.get("timelib_dir") or "") or str(data.get("textlib_dir") or "")
            or "/config/tools/subtitlelib")
    dirs: Dict[str, str] = {}
    for package, key in TIMELINE_DIR_KEYS.items():
        dirs[package] = str(data.get(key) or "").strip() or base
    return dirs


def timeline_missing(directory: Any) -> List[str]:
    """
    调轴依赖还缺哪些（按 dist-info 判断，不导入）。

    :param directory: 安装目录
    :return: 缺失的 pip 包名
    """
    # directory 可以是单个目录，也可以是 {包名: 目录}（三个包各装各的）
    mapping = directory if isinstance(directory, dict) else {name: directory for name in TIMELINE_REQUIREMENTS}
    missing: List[str] = []
    for package, module in TIMELINE_REQUIREMENTS.items():
        target = Path(str(mapping.get(package) or mapping.get(next(iter(mapping), "")) or directory))
        installed = {_dist_key(name) for name in installed_packages(target)}
        if _dist_key(package) in installed or _dist_key(module) in installed:
            continue
        if module_present(target, module):
            continue
        missing.append(package)
    return missing


def _pip_install(directory: Path, packages: List[str], *, offline: bool = False) -> Dict[str, Any]:
    """
    执行一次 pip/uv 安装到指定目录（联网或离线 whl）。

    :param directory: 安装目录
    :param packages: 要安装的包；离线时传 whl 路径
    :param offline: 是否 --no-index 离线安装
    :return: {success, output}
    """
    tail = ["--no-index"] if offline else []
    commands = [
        ["uv", "pip", "install", "--target", str(directory), "--python", PYTHON_BIN, *tail, *packages],
        [PYTHON_BIN, "-m", "pip", "install", "--target", str(directory), *tail, *packages],
    ]
    last: Dict[str, Any] = {"success": False, "output": "没有可用的 uv 或 pip 命令"}
    for command in commands:
        if not shutil.which(command[0]) and not Path(command[0]).exists():
            continue
        result = _run(command, timeout=900)
        last = result
        if result["success"]:
            return result
    return last


def install_timeline_libs(directory: Any, packages: Optional[List[str]] = None,
                          offline: bool = False) -> Dict[str, Any]:
    """
    安装调轴依赖（pysubs2 / webrtcvad-wheels / numpy）。

    与 opencc 完全一致的三段式：先联网（uv → pip），失败再退回目录内的 whl，
    最后给出「还缺什么」的明确结论。directory 可以传单个目录，
    也可以传 {包名: 目录} 让三个包各装各的、互不影响。

    :param directory: 安装目录或 {包名: 目录}
    :param packages: 只装这些包；默认装全部缺失项
    :param offline: 只用目录内的 whl 离线安装，不联网
    :return: 统一格式的安装结果
    """
    mapping = directory if isinstance(directory, dict) else {name: directory for name in TIMELINE_REQUIREMENTS}
    mapping = {str(name): str(path) for name, path in mapping.items()}
    for target in set(mapping.values()):
        Path(target).mkdir(parents=True, exist_ok=True)

    def target_of(package: str) -> Path:
        """该包装到哪个目录。"""
        return Path(mapping.get(package) or next(iter(mapping.values())))

    wanted = list(packages or timeline_missing(mapping))
    if not wanted:
        return {
            "success": True,
            "mode": "skip",
            "message": "调轴依赖已齐全，无需安装",
            "installed": {name: installed_packages(Path(path)) for name, path in mapping.items()},
            "missing": [],
        }

    success = True
    outputs: List[str] = []
    failure_hints: List[str] = []
    if offline:
        mode = "offline"
        logger.info(f"字幕补齐：离线安装调轴依赖 {', '.join(wanted)}")
        for package in wanted:
            target = target_of(package)
            wheels = find_wheels(target)
            if not wheels:
                success = False
                outputs.append(f"{package}：{target} 里没有 .whl 文件")
                failure_hints.append(f"{package}：{target} 里没有 .whl 文件，请先上传 wheel")
                continue
            res = _pip_install(target, [str(path) for path in wheels], offline=True)
            success = success and bool(res.get("success"))
            outputs.append(f"{package}：{target} 目录内 {len(wheels)} 个 whl")
    else:
        mode = "online"
        logger.info(f"字幕补齐：尝试联网安装调轴依赖 {', '.join(wanted)}")
        for package in wanted:
            target = target_of(package)
            res = _pip_install(target, [package])
            outputs.append(f"{package}：{target}")
            if not res.get("success"):
                success = False
                outputs.append(str(res.get("output") or "")[-400:])
                failure_hints.append(f"{package}：联网安装失败（{target}），可改用目录内 whl 离线安装")

    remaining = timeline_missing(mapping)
    if not (success and not remaining) and mode == "online":
        # 联网没成：再试试各目录里的 whl（与 opencc 一致）
        wheels_found = False
        for package in remaining:
            target = target_of(package)
            wheels = find_wheels(target)
            if not wheels:
                continue
            wheels_found = True
            res = _pip_install(target, [str(path) for path in wheels], offline=True)
            outputs.append(f"{package}（离线 whl）：{'成功' if res.get('success') else '失败'}")
        if wheels_found:
            mode = "offline"
            remaining = timeline_missing(mapping)
            if not remaining:
                success = True

    # 失败原因直接说明「这个包在报错」或「它还缺」，不要甩一个「未知」
    if success and not remaining:
        message = f"已{'离线' if mode == 'offline' else '联网'}安装 {', '.join(wanted)}"
    elif failure_hints:
        message = "；".join(failure_hints)
    else:
        message = f"安装未完成，仍缺少：{', '.join(remaining)}" if remaining else "安装未完成"
    return {
        "success": bool(success and not remaining),
        "mode": mode,
        "message": message,
        "installed": {name: installed_packages(Path(path)) for name, path in mapping.items()},
        "directories": mapping,
        "missing": remaining,
        "output": "\n".join(item for item in outputs if item)[-3000:],
    }

