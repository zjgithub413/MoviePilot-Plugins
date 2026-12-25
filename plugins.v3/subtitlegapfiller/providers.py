"""字幕来源适配层：统一搜索、下载、代理与限流接口。

每个来源返回统一的 Candidate 结构；限流与每日上限由 limiter 统一记账，
所有网络请求都经过 net.fetch 以便套用 MP 系统代理或自定义代理。
"""

from __future__ import annotations

import asyncio
import json
import random
import re
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote, urljoin

from app.log import logger

# 站点临时性错误：5xx 与 509（assrt 等站点在带宽/请求密集时返回的超限码）
# 这类状态码不代表账号或接口永久不可用，应当退避后重试
TRANSIENT_STATUS_CODES = {500, 502, 503, 504, 509}
TRANSIENT_STATUS_RETRIES = 2
TRANSIENT_BACKOFF_SECONDS = 5


@dataclass
class Candidate:
    """一条候选字幕。"""

    provider: str
    title: str
    language: str
    url: str
    file_name: str = ""
    size: float = 0
    grabs: int = 0
    site_name: str = ""
    cookie: str = ""
    ua: str = ""
    proxy: bool = False
    extra: Dict[str, Any] = field(default_factory=dict)

    def brief(self) -> Dict[str, Any]:
        """
        可序列化摘要（不含字节内容）。

        :return: 摘要字典
        """
        return {
            "provider": self.provider,
            "site_name": self.site_name,
            "title": self.title,
            "language": self.language,
            "file_name": self.file_name,
            "size": int(self.size or 0),
            "grabs": int(self.grabs or 0),
        }


class NetClient:
    """统一 HTTP 客户端：代理选择 + UA + Cookie。"""

    def __init__(self, config: Dict[str, Any]) -> None:
        """
        构造客户端。

        :param config: 插件配置（含代理与凭据）
        """
        self._config = config
        # 最近一次请求的失败说明（异常类型或 HTTP 状态），供上层写进任务失败原因，
        # 否则「下载失败」只是个干巴巴的结论，事后无法定位是哪一步出的问题。
        self._last_error = ""

    def describe_last_error(self) -> str:
        """
        返回最近一次请求失败的具体原因。

        :return: 形如「HTTP 403」或「Timeout: ...」的简短说明；没有失败记录时为空串
        """
        return self._last_error

    def clear_last_error(self) -> None:
        """清空失败记录，避免把上一次请求的结论算到下一次上。"""
        self._last_error = ""

    def proxy_for(self, provider_id: str) -> Optional[Dict[str, str]]:
        """
        按来源配置决定是否使用代理。

        各来源可在设置里单独指定是否走代理：API 类站点经 SOCKS5 常被拒绝，
        网页类站点则往往需要代理才能访问。

        :param provider_id: 来源标识
        :return: 代理字典；该来源配置为直连时返回 None
        """
        conf = (self._config.get("providers") or {}).get(provider_id) or {}
        if not bool(conf.get("use_proxy", True)):
            return None
        # 代理总开关关闭时一律直连：proxies() 内部已返回 None，这里提前短路更直观
        if not bool(self._config.get("proxy_enabled", True)):
            return None
        return self.proxies()

    def proxies(self) -> Optional[Dict[str, str]]:
        """
        计算本次请求要用的代理。

        遵循代理总开关与代理模式：
        - 总开关关闭：一律直连，各来源的单独开关也不再生效
        - 模式 system：使用 MoviePilot 已配置的系统代理
        - 模式 custom：使用下面填写的协议 / 地址 / 端口（可按需带认证）

        :return: requests 风格代理字典；不使用代理时 None
        """
        if not bool(self._config.get("proxy_enabled", True)):
            return None
        mode = str(self._config.get("proxy_mode") or "system").lower()
        if mode == "custom":
            address = str(self._config.get("proxy_address") or "").strip()
            port = int(self._config.get("proxy_port") or 0)
            if not address or not port:
                return None
            protocol = str(self._config.get("proxy_protocol") or "http")
            auth = ""
            if self._config.get("proxy_need_auth") and self._config.get("proxy_username"):
                user = quote(str(self._config.get("proxy_username") or ""), safe="")
                password = quote(str(self._config.get("proxy_password") or ""), safe="")
                auth = f"{user}:{password}@" if user else ""
            proxy_url = f"{protocol}://{auth}{address}:{port}"
            return {"http": proxy_url, "https": proxy_url}
        # system 模式
        try:
            from app.core.config import settings

            return settings.PROXY or None
        except Exception:
            return None

    def get(self, url: str, *, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None,
            cookies: Optional[str] = None, timeout: int = 20, binary: bool = False,
            direct: bool = False, provider: str = "") -> Any:
        """
        发起 GET 请求。

        :param url: 地址
        :param params: 查询参数
        :param headers: 额外请求头
        :param cookies: Cookie 字符串
        :param timeout: 超时秒数
        :param binary: 是否返回原始字节
        :param direct: 是否强制直连（绕过代理）
        :param provider: 来源标识；给出时按该来源的 use_proxy 配置决定是否走代理
        :return: 文本/字节；失败返回 None
        """
        from app.utils.http import RequestUtils

        ua = (headers or {}).pop("User-Agent", None) or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
        if direct:
            proxies = None
        elif provider:
            proxies = self.proxy_for(provider)
        else:
            proxies = self.proxies()
        attempts = TRANSIENT_STATUS_RETRIES + 1
        for index in range(attempts):
            try:
                response = RequestUtils(ua=ua, cookies=cookies, headers=headers, proxies=proxies).get_res(
                    url, params=params, timeout=timeout
                )
            except Exception as err:
                self._last_error = f"{type(err).__name__}: {err}"
                logger.warning(f"字幕补齐：请求失败 {url} {err}")
                return None
            status = getattr(response, "status_code", 0) if response else 0
            if response and status < 400:
                return response.content if binary else response.text
            self._last_error = f"HTTP {status or 'N/A'}"
            if status in TRANSIENT_STATUS_CODES and index < attempts - 1:
                # 5xx / 509 多为站点高峰限流：退避后重试，而不是把整站判死
                delay = TRANSIENT_BACKOFF_SECONDS * (index + 1)
                logger.info(f"字幕补齐：请求返回 {status}（临时限流），{delay} 秒后重试 {url}")
                time.sleep(delay)
                continue
            logger.info(f"字幕补齐：请求返回 {status or 'N/A'} {url}")
            return None
        return None

    def post(self, url: str, *, json_body: Any = None, data: Any = None, headers: Optional[Dict[str, str]] = None,
             timeout: int = 25, direct: bool = False, provider: str = "") -> Optional[str]:
        """
        发起 POST 请求。

        :param url: 地址
        :param json_body: JSON 请求体
        :param data: 表单请求体
        :param headers: 额外请求头
        :param timeout: 超时秒数
        :param direct: 是否强制直连（绕过代理）
        :param provider: 来源标识；给出时按该来源配置决定是否走代理
        :return: 响应文本；失败返回 None
        """
        from app.utils.http import RequestUtils

        try:
            if direct:
                proxies = None
            elif provider:
                proxies = self.proxy_for(provider)
            else:
                proxies = self.proxies()
            response = RequestUtils(headers=headers, proxies=proxies).post_res(
                url, json=json_body, data=data, timeout=timeout
            )
        except Exception as err:
            self._last_error = f"{type(err).__name__}: {err}"
            logger.warning(f"字幕补齐：请求失败 {url} {err}")
            return None
        if not response or response.status_code >= 400:
            self._last_error = f"HTTP {getattr(response, 'status_code', 'N/A')}"
            logger.info(f"字幕补齐：请求返回 {getattr(response, 'status_code', 'N/A')} {url}")
            return None
        return response.text

    def download(self, url: str, *, headers: Optional[Dict[str, str]] = None, cookies: Optional[str] = None,
                 proxy: bool = False, timeout: int = 60, direct: bool = False,
                 provider: str = "") -> Optional[bytes]:
        """
        下载文件内容。

        :param url: 下载地址
        :param headers: 额外请求头
        :param cookies: Cookie
        :param proxy: 是否强制走代理
        :param timeout: 超时秒数
        :return: 字节内容；失败返回 None
        """
        from app.utils.http import RequestUtils

        # 优先级：强制直连 > 候选自带的站点代理标记 > 来源的 use_proxy 配置 > 默认直连。
        # 站点代理标记来自 MoviePilot 的站点配置（该站要求走代理），必须尊重，
        # 不能被插件的全局开关覆盖掉。
        if direct:
            proxies = None
        elif proxy:
            proxies = self.proxies()
        elif provider:
            proxies = self.proxy_for(provider)
        else:
            proxies = None
        try:
            response = RequestUtils(
                ua=(headers or {}).pop("User-Agent", None) or "Mozilla/5.0", cookies=cookies, headers=headers, proxies=proxies
            ).get_res(url, timeout=timeout)
        except Exception as err:
            self._last_error = f"{type(err).__name__}: {err}"
            logger.warning(f"字幕补齐：下载失败 {url} {err}")
            return None
        # 下载同样要扛住站点临时限流：5xx / 509 退避后重试
        retried = 0
        while True:
            status = getattr(response, "status_code", 0) if response else 0
            if not (response and status in TRANSIENT_STATUS_CODES and retried < TRANSIENT_STATUS_RETRIES):
                break
            retried += 1
            delay = TRANSIENT_BACKOFF_SECONDS * retried
            logger.info(f"字幕补齐：下载返回 {status}（临时限流），{delay} 秒后重试 {url}")
            time.sleep(delay)
            try:
                response = RequestUtils(
                    ua=(headers or {}).get("User-Agent") or "Mozilla/5.0", cookies=cookies,
                    headers=headers, proxies=proxies
                ).get_res(url, timeout=timeout)
            except Exception as err:
                self._last_error = f"{type(err).__name__}: {err}"
                logger.warning(f"字幕补齐：下载失败 {url} {err}")
                return None
        if not response or response.status_code >= 400 or not response.content:
            # 分开记录：拿不到响应、状态码异常、响应为空，排查方向完全不同
            if not response:
                self._last_error = "无响应"
            elif getattr(response, "status_code", 0) >= 400:
                self._last_error = f"HTTP {response.status_code}"
            else:
                self._last_error = "响应内容为空"
            return None
        return response.content


class RateLimiter:
    """每个来源的每日上限与最小间隔记账（持久化到插件数据目录）。"""

    def __init__(self, state_file: Any) -> None:
        """
        构造限流器。

        :param state_file: 记账文件路径（Path）
        """
        self._path = state_file
        self._lock = threading.RLock()
        self._state: Dict[str, Any] = {"date": "", "counts": {}, "manual_counts": {},
                                      "last": {}, "failures": {}}
        self._load()

    def _load(self) -> None:
        """从磁盘恢复当日计数。"""
        try:
            if self._path.exists():
                payload = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    self._state.update(payload)
        except Exception as err:
            logger.warning(f"字幕补齐：读取限流记录失败 {err}")
        self._roll()

    def _roll(self) -> None:
        """跨天时清零当日计数（自动与手动分开清零）。"""
        today = time.strftime("%Y-%m-%d")
        if self._state.get("date") != today:
            self._state = {"date": today, "counts": {}, "manual_counts": {},
                           "last": {}, "failures": self._state.get("failures") or {}}
            self._save()

    def _save(self) -> None:
        """写回磁盘。"""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(self._state, ensure_ascii=False), encoding="utf-8")
        except Exception as err:
            logger.warning(f"字幕补齐：保存限流记录失败 {err}")

    def wait_seconds(self, provider_id: str, min_interval: int) -> float:
        """
        计算距离允许下一次请求还需等待的秒数（随机 1x~2x 间隔，降低站点风控风险）。

        :param provider_id: 来源标识
        :param min_interval: 最小间隔秒数
        :return: 需等待的秒数
        """
        with self._lock:
            self._roll()
            last = float(self._state["last"].get(provider_id) or 0)
            gap = max(1, int(min_interval)) * random.uniform(1.0, 2.0)
            return max(0.0, last + gap - time.time())

    def mark(self, provider_id: str) -> None:
        """
        记录一次请求时间。

        :param provider_id: 来源标识
        """
        with self._lock:
            self._roll()
            self._state["last"][provider_id] = time.time()
            self._save()

    def over_limit(self, provider_id: str, daily_limit: int, *, manual: bool = False) -> bool:
        """
        是否已超过当日下载次数上限。

        自动补齐与手动下载分开计数：manual=True 时读 manual_counts，
        这样给手动下载单独设额度不会挤占自动补齐的额度。

        :param provider_id: 来源标识
        :param daily_limit: 当日上限，None 或 <0 表示不限
        :param manual: 是否按手动下载的计数判断
        :return: 是否超限
        """
        if daily_limit is None:
            return False
        try:
            limit = int(daily_limit)
        except (TypeError, ValueError):
            return False
        if limit < 0:
            return False
        with self._lock:
            self._roll()
            bucket = "manual_counts" if manual else "counts"
            used = int((self._state.get(bucket) or {}).get(provider_id) or 0)
            # 预留余量避免刚好撞上限被站点风控。
            # 这里按上限比例预留（20%），不再固定留 5 次：
            # 上限 20 时旧逻辑留 5 次，实际只用到 15 次就整站跳过，
            # 表现为「配额还很充裕却一个来源都搜不到」。
            headroom = max(1, int(limit * 0.2)) if limit > 5 else 0
            return used >= max(1, limit - headroom)

    def consumed(self, provider_id: str, *, manual: bool = False) -> int:
        """
        当日已用次数。

        :param provider_id: 来源标识
        :param manual: 是否读手动下载的计数
        :return: 次数
        """
        with self._lock:
            self._roll()
            bucket = "manual_counts" if manual else "counts"
            return int((self._state.get(bucket) or {}).get(provider_id) or 0)

    def consume(self, provider_id: str, *, manual: bool = False) -> None:
        """
        记一次下载消耗（自动补齐与手动下载分开计数）。

        :param provider_id: 来源标识
        :param manual: 是否计入手动下载额度
        """
        with self._lock:
            self._roll()
            bucket = "manual_counts" if manual else "counts"
            counts = self._state.get(bucket) or {}
            counts[provider_id] = int(counts.get(provider_id) or 0) + 1
            self._state[bucket] = counts
            self._save()

    def failure(self, provider_id: str) -> int:
        """
        记录一次失败并返回累计失败次数。

        :param provider_id: 来源标识
        :return: 累计失败次数
        """
        with self._lock:
            self._roll()
            failures = self._state["failures"] or {}
            failures[provider_id] = int(failures.get(provider_id) or 0) + 1
            self._state["failures"] = failures
            self._save()
            return failures[provider_id]

    def snapshot(self, providers: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        输出各来源当日使用情况，供“下载队列/总览”展示。

        :param providers: 来源配置
        :return: 列表
        """
        with self._lock:
            self._roll()
            rows = []
            # 已下架/失效的来源不再出现在用量列表里（配置仍保留，便于日后恢复）
            from .config import DEPRECATED_PROVIDER_IDS

            for provider_id, conf in providers.items():
                if provider_id in DEPRECATED_PROVIDER_IDS:
                    continue
                rows.append({
                    "id": provider_id,
                    "enabled": bool(conf.get("enabled")),
                    "daily_limit": int(conf.get("daily_download_limit") or -1),
                    "used": int(self._state["counts"].get(provider_id) or 0),
                    # 手动下载的额度与用员单独呈现，便于判断还能自选下载几次
                    "manual_daily_limit": int(conf.get("manual_daily_limit") or -1),
                    "manual_used": int((self._state.get("manual_counts") or {}).get(provider_id) or 0),
                    "failures": int((self._state.get("failures") or {}).get(provider_id) or 0),
                    "over_limit": self.over_limit(provider_id, conf.get("daily_download_limit")),
                })
            return rows


class ProviderHub:
    """字幕来源调度：逐个来源搜索，汇总候选。"""

    def __init__(self, config: Dict[str, Any], net: NetClient, limiter: RateLimiter) -> None:
        """
        构造调度器。

        :param config: 插件配置
        :param net: HTTP 客户端
        :param limiter: 限流器
        """
        self._config = config
        self._net = net
        self._limiter = limiter
        # 每个来源一把锁：「等待间隔 + 打点」必须原子完成，否则并发检索会同时越过间隔；
        # 按来源分锁，互不阻塞，才能保持并发效果
        self._throttle_locks: Dict[str, threading.Lock] = {}
        self._throttle_guard = threading.Lock()

    def search(self, video: Dict[str, Any], *, ignore_daily_limit: bool = False,
               provider_search_timeout: float = 45.0
               ) -> Tuple[List[Candidate], List[Dict[str, Any]]]:
        """
        对所有启用的来源执行搜索。

        搜索本身不扣减每日下载额度（额度只在真正下载时记），
        ignore_daily_limit 只用于取消「已到当日上限就跳过该来源」的短路：
        手动检索时用户要看全部来源的结果，不该因为额度用完就看不到。

        :param video: 视频记录（title/year/season/episode/imdb/tmdb/keywords 等）
        :param ignore_daily_limit: 是否忽略当日上限继续检索
        :param provider_search_timeout: 整轮检索的兜底秒数，超时来源单独标注后返回
        :return: (候选列表, 每个来源的执行状态)
        """
        candidates: List[Candidate] = []
        statuses: List[Dict[str, Any]] = []
        jobs: List[Tuple[str, Dict[str, Any]]] = []
        # 电影检索策略（涉及所有来源，所以在 hub 层统一注入）：
        #   movie_cn_first   中文名优先，英文名兜底（默认开）
        #   movie_strict_cn  严格模式：只用中文名搜，搜不到就放弃，
        #                    避免用英文名在中文站搜到同名的外国片（默认关）
        video = dict(video)
        is_movie = not int(video.get("season") or 0)
        video["_cn_first"] = bool(self._config.get("movie_cn_first", True))
        if is_movie and bool(self._config.get("movie_strict_cn", False)):
            # 严格模式：把非中文名的词全部剔除，只留中文名
            video["_strict_cn"] = True
        for provider_id, conf in (self._config.get("providers") or {}).items():
            if not conf.get("enabled"):
                continue
            limit = int(conf.get("daily_download_limit") or -1)
            if not ignore_daily_limit and self._limiter.over_limit(provider_id, limit):
                statuses.append({"provider": provider_id, "ok": False, "reason": "已到当日上限", "count": 0})
                continue
            jobs.append((provider_id, conf))
        if not jobs:
            return candidates, statuses

        def _run(provider_id: str, conf: Dict[str, Any]) -> Tuple[str, List[Candidate], Optional[str]]:
            """在独立线程里检索单个来源，返回 (来源, 候选, 错误信息)。"""
            # 按来源加锁：同一来源的等待与打点串行执行，避免并发时同时越过间隔
            with self._throttle_guard:
                lock = self._throttle_locks.setdefault(provider_id, threading.Lock())
            with lock:
                wait = self._limiter.wait_seconds(provider_id, int(conf.get("min_interval_seconds") or 10))
                if wait > 0:
                    time.sleep(min(wait, 30))
                self._limiter.mark(provider_id)
            try:
                return provider_id, self._search_one(provider_id, conf, video), None
            except Exception as err:
                return provider_id, [], str(err)[:200]

        # 来源之间并发检索：串行时每个来源都要等 10~20 秒间隔，
        # 一次检索能拖到十分钟以上；并发后总耗时约等于最慢的那个来源
        executor = ThreadPoolExecutor(max_workers=min(12, len(jobs)), thread_name_prefix="sgf-search")
        try:
            futures = {executor.submit(_run, provider_id, conf): provider_id for provider_id, conf in jobs}
            # 整体兜底：慢来源（例如 OpenSubtitles 单次就要 80 秒以上）不能拖住整轮检索
            deadline = time.time() + provider_search_timeout
            pending = set(futures)
            while pending:
                remaining = deadline - time.time()
                if remaining <= 0:
                    break
                done, pending = wait(pending, timeout=min(remaining, 5), return_when=FIRST_COMPLETED)
                for future in done:
                    provider_id = futures[future]
                    try:
                        name, found, error = future.result()
                    except Exception as err:
                        name, found, error = provider_id, [], str(err)[:200]
                    if error:
                        logger.warning(f"字幕补齐：来源 {name} 搜索失败 {error}")
                        statuses.append({"provider": name, "ok": False, "reason": error, "count": 0})
                    else:
                        candidates.extend(found)
                        statuses.append({"provider": name, "ok": True, "count": len(found)})
            # 到点仍未返回的来源：如实标注为超时，不阻塞返回
            for future in pending:
                provider_id = futures[future]
                future.cancel()
                statuses.append({"provider": provider_id, "ok": False,
                                 "reason": f"检索超时（>{int(provider_search_timeout)} 秒）", "count": 0})
        finally:
            # 不等慢线程：它们各自有网络超时，自行结束
            executor.shutdown(wait=False)
        return candidates, statuses

    def _search_one(self, provider_id: str, conf: Dict[str, Any], video: Dict[str, Any]) -> List[Candidate]:
        """
        分派到具体来源实现。

        :param provider_id: 来源标识
        :param conf: 来源配置
        :param video: 视频记录
        :return: 候选列表
        """
        search = _SEARCHERS.get(provider_id)
        if search is None:
            return []
        return search(self._config, conf, self._net, video) or []


# ----------------------------------------------------------------------
# 具体来源实现
# ----------------------------------------------------------------------

_CHINESE_LANG_TOKENS = ("chi", "zh", "chs", "cht", "zho", "chinese", "简", "繁", "中文")
_CHINESE_LANG_CODES = {"25", "26", "27", "28", "30"}
_LANG_LABEL_CN = ("简体", "繁體", "繁体", "中文", "简中", "繁中")


def _looks_like_release(title: str) -> bool:
    """
    判断标题是否像影视资源名（含分辨率、来源、编码等标记）。

    SubHD 的搜索结果标题常是这种资源名，语言是中文但标题本身是英文，
    不能因为「标题里没有中文」就丢掉。

    :param title: 标题
    :return: 是否像资源名
    """
    text = str(title or "").lower()
    markers = (
        "1080p", "2160p", "720p", "480p", "4k", "bluray", "blu-ray", "webrip", "web-dl",
        "webdl", "hdtv", "bdrip", "remux", "x264", "x265", "h264", "h265", "hevc",
        "aac", "dts", "truehd", "atmos", "ddp", "imax", "hdr",
    )
    hits = sum(1 for marker in markers if marker in text)
    return hits >= 2


def _search_keywords(video: Dict[str, Any], limit: int = 2) -> List[str]:
    """
    为「按片名搜索」的来源挑出要试的检索词。

    剧集必须优先用带集号的词（「王朝 S02E01」），照抄前两个词
    会永远只用纯片名去搜，站点按集索引的资源就一条都搜不到。
    这里把带 SxxExx 的词排到最前面，没有集号时退回原名。

    :param video: 视频记录
    :param limit: 最多试几个词（每个词都是一次请求，别太多）
    :return: 检索词列表
    """
    all_keywords = _detail_keywords(video)
    if not all_keywords:
        return []
    season = int(video.get("season") or 0)
    episode = int(video.get("episode") or 0)
    if season <= 0:
        # 电影：中文名优先（参考 ChineseSubFinder 的做法）。
        # 中文站吃中文名命中率明显更高；英文名排在后面兜底，
        # 避免英文站能搜到、中文站却只收到英文词而搜空。
        if bool(video.get("_cn_first", True)):
            zh = [kw for kw in all_keywords if any("\u4e00" <= ch <= "\u9fff" for ch in kw)]
            other = [kw for kw in all_keywords if kw not in zh]
            all_keywords = zh + other
        # 严格模式：只用中文名搜，没有中文名就返回空（该来源直接跳过），
        # 不对英文名做兜底——同名外国片比「搜不到」更麻烦
        if bool(video.get("_strict_cn")):
            zh_only = [kw for kw in all_keywords if any("\u4e00" <= ch <= "\u9fff" for ch in kw)]
            all_keywords = zh_only[:limit]
            return all_keywords
        return all_keywords[:limit]
    # 带集号的优先，其次带季号的，最后才是纯片名
    with_ep = [kw for kw in all_keywords if re.search(r"[Ss]\d{1,2}[Ee]\d{1,3}", kw)]
    with_season = [kw for kw in all_keywords if re.search(r"[Ss]\d{1,2}(?!\d)", kw) and kw not in with_ep]
    others = [kw for kw in all_keywords if kw not in with_ep and kw not in with_season]
    ordered = with_ep + with_season + others
    if episode > 0 and with_ep:
        # 具体某一集：只用带集号的词，避免整季包混进来
        ordered = with_ep + others[:1]
    return ordered[:limit]


def _detail_keywords(video: Dict[str, Any]) -> List[str]:
    """
    把记录里的关键词与标题拆成可依次尝试的检索词。

    TMDB 补全后 keywords 形如「流浪地球 The Wandering Earth」：
    中文段给中文站，英文段（可含空格）给 SubtitleCat 这类英文索引站。
    因此按「连续同类字符」切段，而不是按空格切，否则英文片名会被拆碎。

    :param video: 视频记录
    :return: 检索词列表（去重，保持顺序）
    """
    candidates: List[str] = []

    def push(text: str) -> None:
        """追加一个去重后的检索词。"""
        value = str(text or "").strip()
        if value and value not in candidates:
            candidates.append(value)

    for raw in (video.get("keywords") or "", video.get("title") or ""):
        for segment in _split_by_script(str(raw or "")):
            push(segment)
    season = int(video.get("season") or 0)
    episode = int(video.get("episode") or 0)
    # 剧集的检索词要带上集号，这是字幕站索引里最常见的写法
    # （参考 ChineseSubFinder：关键词一律是「片名 S02E01」）。
    # 而且中文名、英文名、原名各搜一次——中文站吃中文，英文站吃英文，
    # 只用一个名字会整站搜空。
    base_names: List[str] = [str(video.get("title") or "").strip()]
    base_names += [seg for seg in _split_by_script(str(video.get("keywords") or ""))]
    for extra in ("en_title", "original_title"):
        value = str(video.get(extra) or "").strip()
        if value:
            base_names.append(value)
    seen_base = set()
    bases: List[str] = []
    for name in base_names:
        key = name.strip()
        if key and key not in seen_base:
            seen_base.add(key)
            bases.append(key)
    if season > 0 and bases:
        if episode > 0:
            # 具体某一集：片名 + S02E01，优先（命中率最高）
            for base in bases[:3]:
                push(f"{base} S{season:02d}E{episode:02d}")
            # 再补「第 N 集」这类中文写法，部分站点按这个索引
            for base in bases[:2]:
                if not base.isascii():
                    push(f"{base} 第{episode}集")
        # 整季：片名 + S02 / Season 2，用于找季包
        for base in bases[:2]:
            push(f"{base} S{season:02d}")
            push(f"{base} Season {season}" if base.isascii() else f"{base} 第{season}季")
    return candidates


def _split_by_script(text: str) -> List[str]:
    """
    把中英混排的文本切成语言段。

    「流浪地球 The Wandering Earth」→ ['流浪地球', 'The Wandering Earth']

    :param text: 原始文本
    :return: 语言段列表
    """
    import re as _re

    text = str(text or "").strip()
    if not text:
        return []
    # 连续的非 ASCII（中日韩）为一段，其余按连续 ASCII 词（允许空格）为一段
    parts = _re.findall(r"[^\x00-\x7F]+|[\x00-\x7F]+", text)
    result: List[str] = []
    for part in parts:
        cleaned = part.strip(" -_./[]()（）")
        if cleaned:
            result.append(cleaned)
    return result


def _is_chinese_language(language: str) -> bool:
    """
    语言字段是否表示中文。

    :param language: 站点语言字段
    :return: 是否中文
    """
    text = str(language or "").lower()
    return text in _CHINESE_LANG_CODES or any(token in text for token in _CHINESE_LANG_TOKENS) \
        or any(label in text for label in _LANG_LABEL_CN)


def _search_moviepilot(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                       video: Dict[str, Any]) -> List[Candidate]:
    """
    MoviePilot 站点字幕：复用宿主搜索链（站点凭据由宿主注入）。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    from app.chain.search import SearchChain

    keywords = [str(video.get("keywords") or "").strip(), str(video.get("title") or "").strip()]
    keywords = [kw for kw in dict.fromkeys(keywords) if kw]

    async def run() -> List[Candidate]:
        chain = SearchChain()
        # MoviePilot 走的是站点的原生字幕搜索：站点按「作品」索引，
        # 传「王朝 S02E01」这种带集号的串反而一条都匹配不上（实测从 8 条变 0 条）。
        # 这里用纯片名搜，季集交给后续的候选筛选与落盘环节。
        all_items: List[Any] = []
        seen_titles: set = set()
        for keyword in keywords[:2]:
            items = await chain.async_search_subtitles_by_title(title=keyword, page=0)
            for item in items or []:
                key = (str(getattr(item, "title", "") or ""), str(getattr(item, "enclosure", "") or ""))
                if key in seen_titles:
                    continue
                seen_titles.add(key)
                all_items.append(item)
        if all_items:
            return [
                    Candidate(
                        provider="moviepilot",
                        title=str(getattr(item, "title", "") or ""),
                        language=str(getattr(item, "language", "") or ""),
                        url=str(getattr(item, "enclosure", "") or ""),
                        file_name=str(getattr(item, "file_name", "") or ""),
                        size=float(getattr(item, "size", 0) or 0),
                        grabs=int(getattr(item, "grabs", 0) or 0),
                        site_name=str(getattr(item, "site_name", "") or ""),
                        cookie=str(getattr(item, "site_cookie", "") or ""),
                        ua=str(getattr(item, "site_ua", "") or ""),
                        proxy=bool(getattr(item, "site_proxy", False)),
                    )
                    for item in all_items
                ]
        return []

    return _run_coroutine(run(), timeout=int(config.get("one_job_time_out") or 300))


def _search_subtitle_best(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                          video: Dict[str, Any]) -> List[Candidate]:
    """
    Subtitle Best：Bearer API Key + imdb_id 查询。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    api_key = str(config.get("subtitle_best_api_key") or "").strip()
    imdb_id = str(video.get("imdb_id") or "").strip()
    if not api_key or not imdb_id:
        return []
    root = str(conf.get("root_url") or "https://api.subtitle.best/share-sub/v1").rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if int(video.get("season") or 0) and int(video.get("episode") or 0):
        url = f"{root}/search-sub"
        body = {"imdb_id": imdb_id, "season": int(video["season"]), "episode": int(video["episode"]), "api_key": api_key}
    else:
        url = f"{root}{conf.get('search_url') or '/search-movie'}"
        body = {"imdb_id": imdb_id, "api_key": api_key}
    text = net.post(url, json_body=body, headers=headers, provider="subtitle_best")
    if not text:
        return []
    try:
        payload = json.loads(text)
    except Exception:
        return []
    out: List[Candidate] = []
    for item in payload.get("subtitles") or []:
        sha = str(item.get("sub_sha256") or "")
        language = str(item.get("language") or "")
        if not sha or not _is_chinese_language(language):
            continue
        out.append(Candidate(
            provider="subtitle_best",
            title=str(item.get("name") or item.get("title") or sha[:12]),
            language=language,
            url=f"{root}/download/{sha}",
            file_name=str(item.get("name") or ""),
            size=float(item.get("size") or 0),
            extra={"sha256": sha, "imdb_id": imdb_id, "token": item.get("token") or ""},
        ))
    return out


def _search_assrt(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                  video: Dict[str, Any]) -> List[Candidate]:
    """
    Assrt：token + 关键词搜索。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    token = str(config.get("assrt_token") or "").strip()
    if not token:
        return []
    root = str(conf.get("root_url") or "https://api.assrt.net/v1").rstrip("/")
    # 依次用「片名 S02E01」「片名 S02」「片名」等多个词搜，合并去重：
    # assrt 的索引里既有按集命名的资源（王朝 II 全六集），也有整季包，
    # 只用一个词必然漏掉另一类。
    keywords = _search_keywords(video, 4)
    if not keywords:
        keywords = [str(video.get("keywords") or video.get("title") or "").strip()]
    subs: List[Dict[str, Any]] = []
    seen_ids: set = set()
    for keyword in [kw for kw in keywords if kw][:4]:
        text = net.get(f"{root}/sub/search", provider="assrt", params={"q": keyword, "token": token})
        if not text:
            continue
        try:
            payload = json.loads(text)
        except Exception:
            continue
        if str(payload.get("status") or "0") not in {"0", ""}:
            # 非 0 多为 token 失效或限流，记下来便于排查，避免静默 0 结果
            logger.info(f"字幕补齐：assrt 返回 {payload.get('status')} {payload.get('errmsg')}")
            continue
        for item in ((payload.get("sub") or {}).get("subs")) or []:
            sub_id = item.get("id")
            if sub_id in seen_ids:
                continue
            seen_ids.add(sub_id)
            subs.append(item)
    out: List[Candidate] = []
    for item in subs:
        native = ",".join(str(x) for x in (item.get("lang") or {}).get("langlist", {}).get("lang", [])) \
            if isinstance(item.get("lang"), dict) else ""
        if native and not _is_chinese_language(native):
            continue
        out.append(Candidate(
            provider="assrt",
            title=str(item.get("native_name") or item.get("videoname") or ""),
            language=native or "chi",
            # 这里只是占位：assrt 真正的下载地址要先用 id 调 /sub/detail 换取，
            # 由 fetcher._download_assrt 负责，不能直接拿这个 URL 去下载
            url=f"{root}/sub/detail?id={item.get('id')}",
            # 带上文件名，落盘时才能用对扩展名（assrt 的 .ass 不能存成 .srt）
            file_name=str(item.get("filename") or ""),
            extra={"id": item.get("id")},
        ))
    return out


def _search_subhd(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                  video: Dict[str, Any]) -> List[Candidate]:
    """
    SubHD：搜索页解析（需要 Cookie 时使用配置里的 Cookie）。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    root = str(conf.get("root_url") or "https://subhd.tv").rstrip("/")
    keyword = str(video.get("keywords") or video.get("title") or "").strip()
    if not keyword:
        return []
    search_path = str(conf.get("search_url") or "/search/%s")
    url = root + (search_path % quote(keyword) if "%s" in search_path else search_path)
    html = net.get(url, cookies=str(config.get("subhd_cookie") or "") or None, provider="subhd")
    if not html:
        return []
    out: List[Candidate] = []
    # SubHD 的详情链接是 /a/<短码>，但页面上：
    # 1) href 可能用单引号（href='/a/s6NSZ8'），只匹配双引号会一条都取不到
    # 2) 同一个短码会出现两次：一次是片名，一次是资源标题，按短码去重后取更长/更完整的一条
    # 3) 侧栏推荐用的是 /d/<数字>，与搜索结果无关，不能混进来
    seen: Dict[str, str] = {}
    for match in re.finditer(r"href=['\"](/a/[\w-]+)['\"][^>]*>(?:'??)([^<]{2,160})</a>", html):
        path, title = match.group(1), match.group(2).strip()
        title = title.strip("'\" ")
        if not title:
            continue
        previous = seen.get(path)
        if previous is None or len(title) > len(previous):
            seen[path] = title
    for path, title in seen.items():
        if not _is_chinese_language(title) and "中" not in title and not _looks_like_release(title):
            continue
        out.append(Candidate(provider="subhd", title=title, language="chi",
                             url=urljoin(root + "/", path.lstrip("/"))))
    return out[:20]


def _search_shooter(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                    video: Dict[str, Any]) -> List[Candidate]:
    """
    射手网(伪)：api/subapi.php 按文件指纹查询。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    url = str(conf.get("root_url") or "https://www.shooter.cn/api/subapi.php")
    path = str(video.get("path") or "")
    if not path:
        return []
    text = net.post(url, provider="shooter", data={"filehash": video.get("filehash") or "", "pathinfo": path, "format": "json",
                               "lang": "Chn"})
    if not text:
        return []
    try:
        payload = json.loads(text)
    except Exception:
        return []
    out: List[Candidate] = []
    for item in payload if isinstance(payload, list) else []:
        for file_item in item.get("Files") or []:
            link = str(file_item.get("Link") or "")
            if link:
                out.append(Candidate(provider="shooter", title=str(item.get("Desc") or "shooter"),
                                     language="chi", url=link))
    return out


def _search_xunlei(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                   video: Dict[str, Any]) -> List[Candidate]:
    """
    迅雷字幕：按文件指纹或名称查询。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    root = str(conf.get("root_url") or "http://sub.xmp.sandai.net:8000/subxl/%s.json")
    cid = str(video.get("filehash") or "") or str(video.get("name") or "")
    if not cid:
        return []
    url = root % quote(cid) if "%s" in root else root
    text = net.get(url, provider="xunlei")
    if not text:
        return []
    try:
        payload = json.loads(text)
    except Exception:
        return []
    out: List[Candidate] = []
    for item in payload.get("sublist") or []:
        name = str(item.get("sname") or "")
        if "中" not in name and not _is_chinese_language(name):
            continue
        out.append(Candidate(provider="xunlei", title=name, language="chi", url=str(item.get("surl") or "")))
    return out


def _search_a4k(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                video: Dict[str, Any]) -> List[Candidate]:
    """
    A4K 字幕搜索页解析。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    root = str(conf.get("root_url") or "https://www.a4k.net").rstrip("/")
    keyword = str(video.get("keywords") or video.get("title") or "").strip()
    if not keyword:
        return []
    search_path = str(conf.get("search_url") or "/search?keyword=%s")
    url = root + (search_path % quote(keyword) if "%s" in search_path else search_path)
    html = net.get(url)
    if not html:
        return []
    out: List[Candidate] = []
    for match in re.finditer(r'href="(/post/\d+)"[^>]*>([^<]{2,120})</a>', html):
        out.append(Candidate(provider="a4k", title=match.group(2).strip(), language="chi",
                             url=urljoin(root + "/", match.group(1).lstrip("/"))))
    return out[:20]


# OpenSubtitles 服务端响应很慢：实测单次请求常在 40~85 秒，且当前 Key 持续返回 403。
# 超时设得过长会让整轮检索（以及前端请求）卡在这个来源上，
# 这里压到 25 秒：正常来源通常 1~7 秒返回，慢到这个程度的结果不值得等。
OPENSUBTITLES_TIMEOUT = 25


def _search_opensubtitles(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                          video: Dict[str, Any]) -> List[Candidate]:
    """
    OpenSubtitles REST API：先登录拿 token，再按 imdb/tmdb 查询。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    api_key = str(config.get("opensubtitles_api_key") or "").strip()
    if not api_key:
        return []
    api_root = str(conf.get("search_url") or "https://api.opensubtitles.com/api/v1").rstrip("/")
    headers = {"Api-Key": api_key, "Content-Type": "application/json", "Accept": "application/json"}
    params: Dict[str, Any] = {"languages": "zh-cn,zh-tw"}
    if video.get("imdb_id"):
        params["imdb_id"] = str(video["imdb_id"]).replace("tt", "")
    if video.get("tmdb_id"):
        params["tmdb_id"] = str(video["tmdb_id"])
    # 没有 IMDb/TMDB 时按片名搜：OpenSubtitles 的 query 参数是必需的，
    # 只传 languages 会返回空结果（实测 Key 有效但数量为 0 就是这个原因）
    if "imdb_id" not in params and "tmdb_id" not in params:
        for keyword in _search_keywords(video, 2):
            if keyword:
                english = keyword.isascii()
                params["query"] = keyword
                # 英文名命中率更高，优先用它；纯中文关键词留作兜底
                if english:
                    break
    if int(video.get("season") or 0):
        params["season_number"] = int(video["season"])
    if int(video.get("episode") or 0):
        params["episode_number"] = int(video["episode"])
    # 注意两个坑：
    # 1) 不要用 /infos/user 校验 Key —— 它要的是用户登录 token，只用 Api-Key 必然 401
    # 2) 该 API 经 SOCKS5 代理访问会被拒（实测走代理 0 条、直连 50 条），因此强制直连
    # 该 API 响应偏慢（实测常 40s+），给它更长的超时；NetClient 默认 20s 会直接判失败。
    # 同时避免上层（前端/反代）先超时，这里最多尝试两次，第二次用简体中文关键词兜底。
    text = ""
    attempts = [params]
    zh_keyword = next((kw for kw in _search_keywords(video, 2) if kw and not kw.isascii()), "")
    if zh_keyword and params.get("query") != zh_keyword:
        attempts.append({**params, "query": zh_keyword})
    # 直接用 requests 发一次请求，而不是走 NetClient：
    # MoviePilot 的 RequestUtils 带隐式重试，实测把 25s 超时放大到 53s，
    # 导致前端/反向代理先返回 504。这里只发一次，超时即放弃。
    import requests

    # 统一走 net.proxy_for：它会同时考虑代理总开关、代理模式（系统/自定义）与来源开关
    proxies = net.proxy_for("opensubtitles")
    for index, attempt_params in enumerate(attempts):
        try:
            resp = requests.get(f"{api_root}/subtitles", params=attempt_params, headers=headers,
                                proxies=proxies, timeout=OPENSUBTITLES_TIMEOUT)
        except Exception as err:
            logger.info(f"字幕补齐：OpenSubtitles 第 {index + 1} 次请求失败 "
                        f"{type(err).__name__}，query={attempt_params.get('query')}")
            continue
        if resp.status_code == 200:
            text = resp.text
            logger.info(f"字幕补齐：OpenSubtitles 第 {index + 1} 次请求成功，"
                        f"query={attempt_params.get('query')}")
            break
        logger.info(f"字幕补齐：OpenSubtitles 第 {index + 1} 次返回 "
                    f"{resp.status_code}，query={attempt_params.get('query')}")
        if resp.status_code in {401, 403, 429}:
            # 鉴权失败/配额用尽/被限速：换关键词重试也不会有结果，
            # 继续重试只会让整个检索多等一个超时周期（实测每次 25 秒以上）
            logger.info("字幕补齐：OpenSubtitles 认证或配额异常，本次跳过该来源")
            break
    if not text:
        return []
    try:
        payload = json.loads(text)
    except Exception:
        return []
    out: List[Candidate] = []
    for item in payload.get("data") or []:
        attributes = item.get("attributes") or {}
        files = attributes.get("files") or []
        file_id = files[0].get("file_id") if files else None
        if not file_id:
            continue
        out.append(Candidate(
            provider="opensubtitles",
            title=str(attributes.get("release") or attributes.get("feature_details", {}).get("title") or ""),
            language=str(attributes.get("language") or ""),
            url=f"{api_root}/download",
            file_name=str(attributes.get("release") or ""),
            size=float(attributes.get("files", [{}])[0].get("file_size") or 0),
            extra={"file_id": file_id},
        ))
    return out


def _search_subtitlecat(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                        video: Dict[str, Any]) -> List[Candidate]:
    """
    SubtitleCat 搜索页解析，默认只保留中文页。

    SubtitleCat 资源按英文名索引，中文名基本搜不到，因此中英文关键词各试一次，
    优先用英文原名（TMDB 补全提供），没有再退回中文名。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    root = str(conf.get("root_url") or "https://www.subtitlecat.com").rstrip("/")
    keywords = _detail_keywords(video)
    if not keywords:
        return []
    search_path = str(conf.get("search_url") or "/index.php?search=%s")
    include_translations = bool(config.get("subtitlecat_include_translations"))
    out: List[Candidate] = []
    seen: set = set()
    for keyword in _search_keywords(video, 2):
        url = root + (search_path % quote(keyword) if "%s" in search_path else search_path)
        html = net.get(url, provider="subtitlecat")
        if not html:
            continue
        # SubtitleCat 详情页有两处变化：
        # 1) 路径从 /subtitles/<id>/ 改为 /subs/<id>/
        # 2) 链接是相对路径（subs/... 不带前导斜杠），锚文本后还会跟一句 (translated from English)
        # 因此正则需要同时兼容新旧前缀与可选前导斜杠。
        for match in re.finditer(
                r'href="(?:https?://[^"]*)?/?(?:subtitles|subs)/(\d+)/([^"]+)"[^>]*>([^<]{2,200})</a>', html):
            sub_id, slug, title = match.group(1), match.group(2), match.group(3).strip()
            path = f"/subs/{sub_id}/{slug}"
            if path in seen:
                continue
            lowered = f"{path} {title}".lower()
            is_translation = any(marker in lowered for marker in ("translat", "machine", "机翻", "机器翻译"))
            if is_translation and not include_translations:
                continue
            if not _is_chinese_language(title) and "zh" not in path.lower() and not is_translation:
                continue
            seen.add(path)
            out.append(Candidate(provider="subtitlecat", title=title, language="chi",
                                 url=urljoin(root + "/", path.lstrip("/"))))
        # 英文名搜到结果就不用再试中文名
        if out:
            break
    return out[:20]


def _search_subdl(config: Dict[str, Any], conf: Dict[str, Any], net: NetClient,
                  video: Dict[str, Any]) -> List[Candidate]:
    """
    SubDL API：api key + 关键词搜索。

    :param config: 插件配置
    :param conf: 来源配置
    :param net: HTTP 客户端
    :param video: 视频记录
    :return: 候选列表
    """
    api_key = str(config.get("subdl_api_key") or "").strip()
    if not api_key:
        return []
    root = str(conf.get("root_url") or "https://api.subdl.com").rstrip("/")
    keyword = str(video.get("keywords") or video.get("title") or "").strip()
    if not keyword:
        return []
    text = net.get(f"{root}/api/v1/subtitles", provider="subdl", params={"api_key": api_key, "film_name": keyword, "languages": "ZH"})
    if not text:
        return []
    try:
        payload = json.loads(text)
    except Exception:
        return []
    out: List[Candidate] = []
    for item in (payload.get("subtitles") or []):
        url = str(item.get("url") or "")
        if not url:
            continue
        out.append(Candidate(provider="subdl", title=str(item.get("name") or ""),
                             language=str(item.get("language") or "zh"),
                             url=url if url.startswith("http") else f"{root}{url}",
                             extra={"sd_id": item.get("sd_id")}))
    return out


_SEARCHERS = {
    "moviepilot": _search_moviepilot,
    "subtitle_best": _search_subtitle_best,
    "assrt": _search_assrt,
    "subhd": _search_subhd,
    "shooter": _search_shooter,
    "xunlei": _search_xunlei,
    "a4k": _search_a4k,
    "opensubtitles": _search_opensubtitles,
    "subtitlecat": _search_subtitlecat,
    "subdl": _search_subdl,
}

_LOOP: Optional[asyncio.AbstractEventLoop] = None
_LOOP_LOCK = threading.Lock()


def _run_coroutine(coro: Any, timeout: int = 300) -> Any:
    """
    在常驻事件循环中执行协程（插件线程没有默认事件循环）。

    :param coro: 协程对象
    :param timeout: 超时秒数
    :return: 协程结果
    """
    global _LOOP
    with _LOOP_LOCK:
        if _LOOP is None or _LOOP.is_closed():
            _LOOP = asyncio.new_event_loop()
            threading.Thread(target=_LOOP.run_forever, daemon=True, name="SubtitleGapFillerLoop").start()
        loop = _LOOP
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=timeout)
