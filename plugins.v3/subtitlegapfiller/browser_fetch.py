"""用浏览器渲染页面，供 HTTP 直连失败的字幕源兜底。

直接用宿主自带的 playwright，以 executable_path 指定 /config/tools/browsers 下的二进制。

代理处理是这里最容易踩坑的地方，实测结论：
- Chromium 不支持带用户名密码的 SOCKS5（报 "Browser does not support socks5 proxy authentication"）
- chrome-headless-shell 对命令行 --proxy-server=socks5h 报 ERR_NO_SUPPORTED_PROXIES
因此需要代理时，由本地 SocksRelay 起一个免认证入口，把认证补到上游，Chrome 只连本地端口。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from app.log import logger

from .browser_fallback import find_chromium, find_mp_chromium, proxy_url, resolve_browser_dir
from .socks_relay import SocksRelay, parse_socks_url

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _build_proxy(use_proxy: bool) -> tuple[Optional[Dict[str, str]], Optional[SocksRelay]]:
    """
    准备代理配置，必要时启动本地中继。

    :param use_proxy: 是否使用 MoviePilot 代理
    :return: (playwright 的 proxy 参数, 需要关闭的中继)
    """
    if not use_proxy:
        return None, None
    address = proxy_url()
    if not address:
        return None, None
    if address.startswith("socks5://") or address.startswith("socks5h://"):
        parsed = parse_socks_url(address)
        if parsed is None:
            return None, None
        host, port, user, password = parsed
        if user:
            # 带认证：Chromium 不支持，起本地中继代劳
            relay = SocksRelay(host, port, user, password)
            try:
                relay.start()
                return {"server": relay.url}, relay
            except Exception as err:
                logger.warning(f"字幕补齐：启动本地 SOCKS 中继失败 {err}")
                return None, None
        return {"server": f"socks5://{host}:{port}"}, None
    return {"server": address}, None


def fetch_page(url: str, config: Dict[str, Any], *, timeout: int = 45,
               use_proxy: bool = False) -> Dict[str, Any]:
    """
    用浏览器打开页面并返回渲染后的 HTML。

    :param url: 目标地址
    :param config: 插件配置
    :param timeout: 超时秒数
    :param use_proxy: 是否走 MoviePilot 代理
    :return: {"ok", "html", "final_url", "reason"}
    """
    result: Dict[str, Any] = {"ok": False, "html": "", "final_url": "", "reason": ""}
    if not config.get("enable_browser_fallback"):
        result["reason"] = "未启用浏览器兜底"
        return result

    # 优先复用 MoviePilot 自带的 Chromium，避免重复占用磁盘
    binary = find_mp_chromium()
    if binary is None:
        directory = resolve_browser_dir(str(config.get("browser_dir") or ""))
        binary = find_chromium(directory)
    if binary is None:
        result["reason"] = "未找到浏览器内核（MoviePilot 自带的不可用，插件目录也没有）"
        return result

    launch_args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                   "--disable-extensions", "--mute-audio"]
    proxy, relay = _build_proxy(use_proxy)
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as player:
            browser = player.chromium.launch(headless=True, executable_path=str(binary),
                                             args=launch_args)
            try:
                context_kwargs: Dict[str, Any] = {
                    "user_agent": USER_AGENT,
                    "locale": "zh-CN",
                    "viewport": {"width": 1366, "height": 900},
                }
                if proxy:
                    context_kwargs["proxy"] = proxy
                context = browser.new_context(**context_kwargs)
                page = context.new_page()
                page.set_default_timeout(timeout * 1000)
                page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
                # 给 JS 渲染留时间，但不等全部资源
                try:
                    page.wait_for_load_state("networkidle", timeout=6000)
                except Exception:
                    pass
                result["html"] = page.content()
                result["final_url"] = page.url
                result["ok"] = bool(result["html"])
                context.close()
            finally:
                browser.close()
    except Exception as err:
        logger.warning(f"字幕补齐：浏览器渲染失败 {url} {err}")
        result["reason"] = f"渲染失败：{err}"
    finally:
        if relay is not None:
            relay.stop()
    return result
