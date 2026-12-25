"""浏览器兜底：为「HTTP 直连失败」的字幕源提供浏览器渲染能力。

复用 MoviePilot 自带的浏览器控制层（playwright 与 cloakbrowser，含 Cloudflare 绕过
与拟人化操作），只补装缺失的 Chromium 二进制。

三个关键取舍：
1. 二进制装到 /config/tools/browsers —— /moviepilot 位于容器根分区，重建即丢。
2. 下载走 MoviePilot 已配置的代理 —— 实测直连 CDN 仅约 100KB/s（120MB 要 20 分钟），
   经代理可达 6MB/s，20 秒下完。
3. 浏览器是最后手段，只有 HTTP 直连拿不到内容时才启动，避免扫描极慢与内存吃紧。
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.log import logger

DEFAULT_BROWSER_DIR = "/config/tools/browsers"
# MoviePilot 自带 Chromium 的位置（cloakbrowser 自己管理，随镜像提供）
MP_BROWSER_DIR = "/moviepilot/.cloakbrowser"
PYTHON_BIN = "/opt/venv/bin/python"
# 下载地址由 playwright 的 dry-run 输出解析，自动适配 x86_64 / arm64 等架构


def resolve_browser_dir(configured: str = "") -> Path:
    """
    解析浏览器二进制目录。

    :param configured: 用户配置的目录
    :return: 目录路径
    """
    text = str(configured or "").strip()
    return Path(text) if text else Path(DEFAULT_BROWSER_DIR)


def find_mp_chromium() -> Optional[Path]:
    """
    查找 MoviePilot 自带的 Chromium 可执行文件。

    MoviePilot 用 cloakbrowser 管理浏览器，布局为
    /moviepilot/.cloakbrowser/chromium-<版本>/chrome，优先复用它以免重复占用空间。

    :return: 可执行文件路径或 None
    """
    return find_chromium(Path(MP_BROWSER_DIR))


def find_chromium(browser_dir: Path) -> Optional[Path]:
    """
    在目录里找可用的 Chromium 可执行文件。

    支持两种布局（具体目录名随平台不同，如 linux64 / linux-arm64）：
    - 手动解压的 <chrome-headless-shell-*> 目录下的 chrome-headless-shell
    - playwright 安装的 chromium-<ver>/chrome-linux*/chrome

    :param browser_dir: 浏览器目录
    :return: 可执行文件路径或 None
    """
    if not browser_dir.is_dir():
        return None
    names = ("chrome-headless-shell", "chrome", "headless_shell")
    for name in names:
        for candidate in browser_dir.rglob(name):
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate
    return None


def installed_info(browser_dir: Path) -> Dict[str, Any]:
    """
    汇总目录内浏览器安装情况。

    :param browser_dir: 浏览器目录
    :return: 信息
    """
    binary = find_chromium(browser_dir)
    total = 0
    if browser_dir.is_dir():
        for path in browser_dir.rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:
                continue
    return {
        "directory": str(browser_dir),
        "directory_exists": browser_dir.is_dir(),
        "binary": str(binary) if binary else "",
        "available": binary is not None,
        "size_mb": round(total / 1024 / 1024, 1),
    }


def proxy_url() -> str:
    """
    取 MoviePilot 已配置的代理地址（socks5 转 socks5h 走远端解析）。

    :return: 代理 URL；未配置返回空串
    """
    try:
        from app.core.config import settings

        server = getattr(settings, "PROXY_SERVER", None) or {}
        host = str(server.get("server") or "")
        user = str(server.get("username") or "")
        password = str(server.get("password") or "")
        if host.startswith("socks5://"):
            tail = host[len("socks5://"):]
            # Chrome 只认 socks5:// 前缀（socks5h 会报 ERR_NO_SUPPORTED_PROXIES），
            # 浏览器侧的域名解析由 --host-resolver-rules 之外的默认行为处理
            return f"socks5://{user}:{password}@{tail}" if user else f"socks5://{tail}"
        if host.startswith(("http://", "https://")):
            return host
    except Exception as err:
        logger.debug(f"字幕补齐：读取代理配置失败 {err}")
    return ""


def _remote_zip_url() -> Tuple[str, str]:
    """
    解析当前平台对应的 Chrome 下载地址。

    由 playwright 的 dry-run 输出决定，因此 x86_64 得到 linux64、arm64 得到
    linux-arm64 等，无需在代码里判断架构。

    :return: (下载地址, 压缩包文件名)
    """
    try:
        completed = subprocess.run(
            [PYTHON_BIN, "-m", "playwright", "install", "--dry-run", "chromium"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, check=False,
        )
        text = (completed.stdout or b"").decode("utf-8", errors="ignore")
        # 优先精简版 headless shell，体积更小；没有则用完整 chromium
        for pattern in (r"(https://[^\s]*(chrome-headless-shell)[^\s]*\.zip)",
                        r"(https://[^\s]*(chrome-linux)[^\s]*\.zip)",
                        r"(https://[^\s]*/cft/[^\s]*\.zip)"):
            match = re.search(pattern, text)
            if match:
                url = match.group(1)
                return url, url.rsplit("/", 1)[-1]
    except Exception as err:
        logger.debug(f"字幕补齐：解析下载地址失败 {err}")
    return "", ""


def _download(url: str, target: Path) -> Tuple[bool, str]:
    """
    下载 zip：先走代理，失败再直连。

    :param url: 下载地址
    :param target: 保存路径
    :return: (是否成功, 说明)
    """
    attempts: List[Tuple[str, List[str]]] = []
    proxy = proxy_url()
    if proxy:
        attempts.append(("代理", ["curl", "-s", "--proxy", proxy, "-L", "--max-time", "900", "-o", str(target), url]))
    attempts.append(("直连", ["curl", "-s", "-L", "--max-time", "1800", "-o", str(target), url]))
    for label, command in attempts:
        try:
            completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       timeout=1900, check=False)
            if completed.returncode == 0 and target.is_file() and target.stat().st_size > 1024 * 1024:
                return True, f"{label}下载完成（{round(target.stat().st_size / 1024 / 1024, 1)} MB）"
            logger.warning(f"字幕补齐：{label}下载失败，返回码 {completed.returncode}")
        except Exception as err:
            logger.warning(f"字幕补齐：{label}下载异常 {err}")
    return False, "代理与直连均未能下载浏览器内核"


def install_chromium(browser_dir: Path, use_proxy: bool = True) -> Dict[str, Any]:
    """
    安装 Chromium 到指定目录。

    用 curl 下载 zip 再解压，而不是 playwright install —— 后者不接受代理参数，
    直连 CDN 在部分网络下慢到几乎无法完成。

    :param browser_dir: 浏览器目录
    :param use_proxy: 是否优先走 MoviePilot 代理
    :return: 安装结果
    """
    browser_dir.mkdir(parents=True, exist_ok=True)
    existing = find_chromium(browser_dir)
    if existing:
        return {
            "success": True,
            "message": "浏览器内核已存在，无需重复安装",
            "info": installed_info(browser_dir),
            "output": "",
        }

    url, zip_name = _remote_zip_url()
    if not url:
        return {
            "success": False,
            "message": "无法解析浏览器下载地址，请检查 playwright 是否正常",
            "info": installed_info(browser_dir),
            "output": "",
        }

    logger.info(f"字幕补齐：开始下载浏览器内核 {url}")
    archive = Path("/config/temp") / (zip_name or "chrome.zip")
    ok, detail = _download(url, archive)
    if not ok:
        return {
            "success": False,
            "message": detail,
            "info": installed_info(browser_dir),
            "output": "",
        }

    # 解压到目标目录
    try:
        completed = subprocess.run(
            ["unzip", "-q", "-o", str(archive), "-d", str(browser_dir)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600, check=False,
        )
        if completed.returncode != 0:
            output = (completed.stdout or b"").decode("utf-8", errors="ignore")
            return {
                "success": False,
                "message": f"解压失败：{output[-300:]}",
                "info": installed_info(browser_dir),
                "output": output[-1000:],
            }
    except Exception as err:
        return {
            "success": False,
            "message": f"解压异常：{err}",
            "info": installed_info(browser_dir),
            "output": "",
        }
    finally:
        try:
            archive.unlink()
        except OSError:
            pass

    info = installed_info(browser_dir)
    # 补上可执行权限（zip 解压后一般已保留）
    if info.get("binary"):
        try:
            os.chmod(info["binary"], 0o755)
        except OSError:
            pass
    if info["available"]:
        return {"success": True, "message": f"Chromium 安装完成（{info['size_mb']} MB）",
                "info": info, "output": detail}
    return {"success": False, "message": "安装完成但未找到可执行文件", "info": info, "output": detail}


def status(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    浏览器兜底状态自检。

    :param config: 插件配置
    :return: 状态
    """
    enabled = bool(config.get("enable_browser_fallback"))
    directory = resolve_browser_dir(str(config.get("browser_dir") or ""))
    # 优先用 MoviePilot 自带 Chromium；没有才看插件自己装的那份
    mp_binary = find_mp_chromium()
    info = installed_info(directory)
    try:
        import playwright  # noqa: F401

        layer = True
    except Exception:
        layer = False
    effective = mp_binary or (Path(info["binary"]) if info.get("binary") else None)
    info.update({
        "enabled": enabled,
        "layer_available": layer,
        "proxy": bool(proxy_url()),
        "mp_binary": str(mp_binary) if mp_binary else "",
        "mp_available": mp_binary is not None,
        "effective_binary": str(effective) if effective else "",
        "effective_source": ("MoviePilot 自带" if mp_binary else ("插件安装目录" if info.get("available") else "")),
    })
    return info
