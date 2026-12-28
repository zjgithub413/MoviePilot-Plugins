"""
MKVToolNix 支持：状态检测与联网安装（仅 x86_64）。

MKVToolNix 不是 MoviePilot 镜像自带的工具，本插件的字幕与音轨判定依赖它：
- 蓝光 m2ts 的 PMT 语言描述符 ffprobe 不解析，实测语言字段全为空；
  只有 mkvmerge 能读出轨道语言，缺它时中文字幕 / 国配判定会少一半依据。

安装方式：
- 联网安装（仅 x86_64）：下载官方 AppImage，解包到 /config/tools/mkvtoolnix；
- 离线安装：用户自行把 AppImage 或发行版软件包解开后放到同一目录。

ARM 设备官方不提供 AppImage，只能使用发行版（Debian/Ubuntu 的 apt、Alpine 的 apk、
Arch 的 pacman）安装后，让插件的 PATH 回退生效，或手动把二进制复制到该目录。
"""

import io
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
import platform
from pathlib import Path
from typing import Any, Dict, Optional

from app.sdk.logging import logger

# 默认安装目录（持久化，容器重建后仍在）
INSTALL_DIR = Path("/config/tools/mkvtoolnix")
# 用户配置的安装目录（为空时使用默认值）
_configured_dir: str = ""


def set_install_dir(configured: Optional[str] = None) -> Path:
    """
    设置并返回 MKVToolNix 安装目录。

    学习 py7zr 的做法：配置为空时回退到默认目录，配置了就用配置值。

    :param configured: 用户配置的目录
    :return: 实际使用的目录
    """
    global _configured_dir
    text = str(configured or "").strip()
    _configured_dir = text
    return install_dir()


def install_dir() -> Path:
    """
    返回当前生效的安装目录。

    :return: 目录路径
    """
    return Path(_configured_dir) if _configured_dir else INSTALL_DIR
# 官方 AppImage 地址模板
APPIMAGE_URL = "https://mkvtoolnix.download/appimage/MKVToolNix_GUI-{version}-x86_64.AppImage"
# 默认尝试的版本（依次尝试）
CANDIDATE_VERSIONS = ("104.0", "103.0")
# 需要校验的可执行文件
REQUIRED_BINARIES = ("mkvmerge", "mkvextract")


def current_arch() -> str:
    """
    返回当前机器架构。

    :return: x86_64 / aarch64 等
    """
    return platform.machine().lower()


def is_x86_64() -> bool:
    """
    判断当前是否为 x86_64 架构（官方 AppImage 仅支持该架构）。

    :return: 是则返回 True
    """
    return current_arch() in {"x86_64", "amd64"}


def find_binary(name: str) -> Optional[str]:
    """
    查找 MKVToolNix 的可执行文件。

    优先使用安装目录中的文件，其次回退到系统 PATH（发行版安装的情形）。

    :param name: 可执行文件名，如 mkvmerge
    :return: 路径；未找到时返回 None
    """
    local = install_dir() / name
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    found = shutil.which(name)
    return found or None


def _binary_version(path: str) -> str:
    """
    读取 mkvmerge 版本号。

    :param path: 可执行文件路径
    :return: 版本说明；失败时返回空字符串
    """
    lib_dir = install_dir() / "lib"
    env = dict(os.environ)
    if lib_dir.is_dir():
        existing = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = f"{lib_dir}:{existing}" if existing else str(lib_dir)
    try:
        result = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30, env=env)
    except (OSError, subprocess.SubprocessError) as err:
        logger.debug(f"重复清理·MKVToolNix：读取版本失败 {err}")
        return ""
    first = (result.stdout or result.stderr or "").strip().splitlines()
    return first[0] if first else ""


def status() -> Dict[str, Any]:
    """
    返回 MKVToolNix 的可用状态。

    :return: 包含 arch / available / version / directory 等字段
    """
    merge = find_binary("mkvmerge")
    extract = find_binary("mkvextract")
    installed = bool(merge and extract)
    # available 表示“当前会不会被插件使用”，受设置里的启用开关约束
    try:
        from .config import mkvtoolnix_enabled

        MKVTOOLNIX_ENABLED = mkvtoolnix_enabled()
    except Exception:  # noqa: BLE001
        MKVTOOLNIX_ENABLED = True
    available = bool(installed and MKVTOOLNIX_ENABLED)
    version = _binary_version(merge) if merge else ""
    if not MKVTOOLNIX_ENABLED:
        hint = "未启用：只依赖 ffprobe 探测，中文字幕与音轨语言判定会缺失"
    elif not installed:
        hint = "未检测到 mkvmerge：蓝光原盘的字幕与音轨语言无法识别，中字判定会退化"
    else:
        hint = ""
    return {
        "arch": current_arch(),
        "x86_64": is_x86_64(),
        "available": available,
        "version": version,
        "directory": str(install_dir()),
        "mkvmerge": merge or "",
        "mkvextract": extract or "",
        "installed": installed,
        "enabled": bool(MKVTOOLNIX_ENABLED),
        "installed_here": bool((install_dir() / "mkvmerge").is_file()),
        "hint": hint,
    }


def mp_proxies() -> Optional[Dict[str, str]]:
    """
    读取 MoviePilot 配置的代理（支持 socks5 / http）。

    直连官方源通常只有十几 KB/s，走 MP 代理可到数 MB/s，因此优先使用。

    :return: requests 兼容的代理字典；未配置时返回 None
    """
    try:
        from app.runtime.config import settings

        return settings.PROXY or None
    except Exception as err:  # noqa: BLE001
        logger.debug(f"重复清理·MKVToolNix：读取 MP 代理失败 {err}")
        return None


def _download(url: str, target: Path, timeout: int = 900) -> None:
    """
    下载文件到目标路径：先走 MP 代理，失败再直连。

    :param url: 下载地址
    :param target: 保存路径
    :param timeout: 超时秒数
    :return: 无返回值
    :raises RuntimeError: 下载失败
    """
    import requests

    proxies = mp_proxies()
    attempts = [("MP 代理", proxies)] if proxies else []
    attempts.append(("直连", None))
    errors = []
    for label, proxy in attempts:
        try:
            logger.info(f"重复清理·MKVToolNix：通过{label}下载 {url}")
            with requests.get(url, proxies=proxy, stream=True, timeout=(20, timeout),
                              headers={"User-Agent": "MoviePilot/BDmvRemuxer"}) as response:
                response.raise_for_status()
                with open(target, "wb") as handle:
                    for chunk in response.iter_content(1 << 16):
                        if chunk:
                            handle.write(chunk)
            if target.is_file() and target.stat().st_size > 0:
                size = target.stat().st_size / 1024 / 1024
                logger.info(f"重复清理·MKVToolNix：{label}下载完成，{size:.1f}MB")
                return
            errors.append(f"{label}：内容为空")
        except Exception as err:  # noqa: BLE001
            errors.append(f"{label}：{type(err).__name__} {str(err)[:80]}")
            target.unlink(missing_ok=True)
    raise RuntimeError("下载失败（" + "；".join(errors) + "）")


def _extract_appimage(appimage: Path, target: Path) -> None:
    """
    解包 AppImage 到目标目录。

    AppImage 是自解压格式：末尾为 squashfs 镜像，需用 --appimage-extract 解出；
    容器内没有 FUSE，所以不能直接运行。

    :param appimage: AppImage 路径
    :param target: 目标目录
    :return: 无返回值
    :raises RuntimeError: 解包失败
    """
    appimage.chmod(appimage.stat().st_mode | stat.S_IEXEC)
    workdir = appimage.parent
    result = subprocess.run(
        [str(appimage), "--appimage-extract"],
        cwd=str(workdir), capture_output=True, text=True, timeout=600,
    )
    extracted = workdir / "squashfs-root"
    if not extracted.is_dir():
        detail = (result.stderr or result.stdout or "").strip()[:200]
        raise RuntimeError(f"AppImage 解包失败：{detail or '未生成 squashfs-root'}")
    target.mkdir(parents=True, exist_ok=True)
    # 复制可执行文件与依赖库
    for name in ("mkvmerge", "mkvextract", "mkvinfo", "mkvpropedit"):
        source = extracted / "usr" / "bin" / name
        if source.is_file():
            shutil.copy2(source, target / name)
            (target / name).chmod(0o755)
    lib_source = extracted / "usr" / "lib"
    if lib_source.is_dir():
        lib_target = target / "lib"
        if lib_target.exists():
            shutil.rmtree(lib_target, ignore_errors=True)
        shutil.copytree(lib_source, lib_target, symlinks=True)
        # AppImage 内的目录权限是 0700，复制后要让其他进程也能读
        for current, dirs, files in os.walk(lib_target):
            try:
                os.chmod(current, 0o755)
            except OSError:
                pass
            for name in files:
                try:
                    os.chmod(Path(current) / name, 0o644)
                except OSError:
                    pass


def install_online(version: Optional[str] = None) -> Dict[str, Any]:
    """
    联网安装 MKVToolNix（仅 x86_64）。

    :param version: 指定版本；为空时依次尝试候选版本
    :return: 安装结果
    """
    if not is_x86_64():
        return {
            "success": False,
            "mode": "online",
            "message": f"当前架构 {current_arch()} 不支持在线安装（官方 AppImage 仅提供 x86_64），"
                       "请按离线说明使用发行版软件包",
        }
    versions = [version] if version else list(CANDIDATE_VERSIONS)
    errors = []
    for ver in versions:
        url = APPIMAGE_URL.format(version=ver)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                workdir = Path(tmp)
                appimage = workdir / f"MKVToolNix-{ver}.AppImage"
                logger.info(f"原盘封装：开始下载 MKVToolNix {ver}（{url}）")
                _download(url, appimage)
                _extract_appimage(appimage, install_dir())
            state = status()
            if state["available"]:
                logger.info(f"原盘封装：MKVToolNix {ver} 安装完成 → {install_dir()}")
                return {"success": True, "mode": "online", "version": state["version"],
                        "message": f"安装成功：{state['version']}", "status": state}
            errors.append(f"{ver}：解包后未找到可执行文件")
        except Exception as err:  # noqa: BLE001
            errors.append(f"{ver}：{err}")
            logger.warning(f"原盘封装：MKVToolNix {ver} 安装失败 {err}")
    return {
        "success": False,
        "mode": "online",
        "message": "在线安装失败，可改用离线安装：" + "；".join(errors[-2:]),
    }


def install_offline(bundle: Optional[Path] = None) -> Dict[str, Any]:
    """
    离线安装：解包用户放入安装目录的 AppImage。

    也接受 .tar/.tar.xz 形式的发行版软件包。

    :param bundle: 指定的包文件；为空时在安装目录中自动查找
    :return: 安装结果
    """
    target_dir = install_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    bundle = bundle or _find_bundle()
    if bundle is None:
        return {
            "success": False,
            "mode": "offline",
            "message": f"未在 {target_dir} 找到 .AppImage 或 .tar.* 包，请先按说明上传",
        }
    try:
        name = bundle.name.lower()
        if name.endswith(".appimage"):
            _extract_appimage(bundle, target_dir)
        elif ".tar" in name:
            _extract_tarball(bundle, target_dir)
        else:
            return {"success": False, "mode": "offline", "message": f"不支持的包格式：{bundle.name}"}
    except Exception as err:  # noqa: BLE001
        return {"success": False, "mode": "offline", "message": f"解包失败：{err}"}
    state = status()
    if not state["available"]:
        return {"success": False, "mode": "offline", "message": "解包完成但未找到 mkvmerge，请确认包内容"}
    return {"success": True, "mode": "offline", "version": state["version"],
            "message": f"安装成功：{state['version']}", "status": state}


def uninstall() -> Dict[str, Any]:
    """
    卸载安装目录里装好的 MKVToolNix。

    只删本插件安装时放进去的东西：可执行文件（mkvmerge / mkvextract /
    mkvinfo / mkvpropedit）与依赖库目录 lib/。用户自己放进来准备离线安装的
    安装包（.appimage / .tar.*）不动 —— 那是用来「再装一次」的材料。

    :return: 卸载结果与最新状态
    """
    target = install_dir()
    removed: list = []
    for name in ("mkvmerge", "mkvextract", "mkvinfo", "mkvpropedit"):
        path = target / name
        if path.is_file():
            try:
                path.unlink()
                removed.append(name)
            except OSError as err:
                logger.warning(f"MKVToolNix：删除 {path} 失败 {err}")
    lib = target / "lib"
    if lib.is_dir():
        try:
            shutil.rmtree(lib, ignore_errors=True)
            if not lib.exists():
                removed.append("lib/")
        except OSError as err:
            logger.warning(f"MKVToolNix：删除 {lib} 失败 {err}")
    state = status()
    return {
        "success": True,
        "removed": removed,
        "message": ("已卸载 MKVToolNix：" + "、".join(removed)) if removed else "安装目录里没有可卸载的 MKVToolNix 文件",
        "status": state,
    }


def _find_bundle() -> Optional[Path]:
    """
    在安装目录中查找可用的离线包。

    :return: 包路径；没有时返回 None
    """
    try:
        for item in sorted(install_dir().iterdir()):
            lowered = item.name.lower()
            if item.is_file() and (lowered.endswith(".appimage") or ".tar" in lowered):
                return item
    except OSError:
        return None
    return None


def _extract_tarball(bundle: Path, target: Path) -> None:
    """
    解包 tar/tar.xz 包，把 bin 中的可执行文件与 lib 复制到目标目录。

    :param bundle: 包路径
    :param target: 目标目录
    :return: 无返回值
    """
    with tarfile.open(bundle, "r:*") as archive:
        members = archive.getmembers()
        for member in members:
            name = member.name
            if "/bin/" not in f"/{name}" and not name.endswith(("mkvmerge", "mkvextract")):
                continue
            if not member.isfile():
                continue
            handle = archive.extractfile(member)
            if handle is None:
                continue
            base = Path(name).name
            if base not in {"mkvmerge", "mkvextract", "mkvinfo", "mkvpropedit"}:
                continue
            (target / base).write_bytes(handle.read())
            (target / base).chmod(0o755)
