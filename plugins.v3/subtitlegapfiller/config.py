"""插件配置：默认值、规范化与字段结构说明。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

# 目标语言（判定用的语言桶）
TARGET_LANG_OPTIONS = [
    {"title": "简体中文", "value": "chi"},
    {"title": "繁體中文", "value": "cht"},
]

LANG_LABELS = {"chi": "简体中文", "cht": "繁體中文"}

# 字幕格式优先级候选项
FORMAT_OPTIONS = [
    {"title": "ASS", "value": "ass"},
    {"title": "SSA", "value": "ssa"},
    {"title": "SRT", "value": "srt"},
    {"title": "SUP", "value": "sup"},
    {"title": "VTT", "value": "vtt"},
]

# 字幕源定义：id → (名称, 说明, 需要凭据)
PROVIDER_DEFS: List[Dict[str, Any]] = [
    {"id": "moviepilot", "name": "MoviePilot 站点字幕", "kind": "mp",
     "auth": "none", "auth_note": "无需配置：复用 MoviePilot 已登录的站点凭据",
     "desc": "复用 MoviePilot 已配置站点与站点字幕接口（馒头、他吹吹风、南洋等），不需要额外账号。网络出口完全跟随 MoviePilot 的站点配置。"},
    {"id": "subtitle_best", "name": "Subtitle Best", "kind": "key",
     "auth": "api_key", "auth_note": "需要 API Key：在 subtitle.best 控制台获取",
     "desc": "字幕聚合服务，需要 API Key；按 IMDb / TMDB 精确查询。"},
    {"id": "assrt", "name": "Assrt 字幕站", "kind": "key",
     "auth": "api_token", "auth_note": "需要 API Token：登录 assrt.net 后在用户中心获取",
     "desc": "assrt.net，需要 API Token（在站点会员中心获取）。原常被称为「射手网(伪)」，与下方的原版射手网不是同一站点。"},
    {"id": "subhd", "name": "SubHD", "kind": "url",
     "auth": "cookie_optional", "auth_note": "可直连抓取搜索页；遇到反爬时再填 Cookie（选填）",
     "desc": "按关键词搜索，可能需要 Cookie 应对反爬；建议限制每日下载量。"},
    {"id": "shooter", "name": "射手网 shooter.cn（原版）", "kind": "url", "deprecated": True,
     "desc": "该站已于 2014 年关站，接口 api/subapi.php 实测返回空响应（2026-11）。保留配置以便日后恢复后启用。"},
    {"id": "xunlei", "name": "迅雷字幕", "kind": "url", "deprecated": True,
     "desc": "该站接口已失效（实测 2026-11 不可达：域名仅解析到 IPv6、强制 IPv4 与经代理均超时）。保留配置以便日后恢复后启用。"},
    {"id": "a4k", "name": "A4K 字幕", "kind": "url", "deprecated": True,
     "desc": "该站已失效（实测 2026-11：a4k.net 超时，a4k.io 域名已跳转到搜索结果页）。保留配置以便日后恢复后启用。"},
    {"id": "opensubtitles", "name": "OpenSubtitles", "kind": "account",
     "auth": "api_key_account", "auth_note": "需要 API Key（必填）；用户名密码选填，用于提高每日配额",
     "desc": "需要 API Key，可选用户名密码提高配额。该站响应较慢（实测单次 40~55 秒），测试与补齐时请耐心等待。"},
    {"id": "subtitlecat", "name": "SubtitleCat", "kind": "url",
     "auth": "none", "auth_note": "无需鉴权：直接抓取搜索页",
     "desc": "聚合站，默认只抓中文页。"},
    {"id": "subdl", "name": "SubDL", "kind": "key",
     "auth": "api_key", "auth_note": "需要 API Key：在 subdl.com 免费注册后获取",
     "desc": "需要 API Key（免费注册）。"},
]

PROVIDER_IDS = [item["id"] for item in PROVIDER_DEFS]

# 实测经 SOCKS5 代理会被拒绝的来源：默认直连（用户仍可在界面上改）
PROXY_UNSUPPORTED_PROVIDERS = {"opensubtitles"}
# 已失效的字幕站：保留配置结构以便日后恢复，但强制停用
DEPRECATED_PROVIDER_IDS = {item["id"] for item in PROVIDER_DEFS if item.get("deprecated")}


def _default_provider(provider_id: str) -> Dict[str, Any]:
    """
    生成单个字幕源的默认配置（统一各来源的字段结构）。

    :param provider_id: 来源标识
    :return: 来源配置
    """
    definition = next(item for item in PROVIDER_DEFS if item["id"] == provider_id)
    defaults: Dict[str, Any] = {
        "enabled": provider_id == "moviepilot",
        "root_url": "",
        "search_url": "",
        "daily_download_limit": -1 if definition["kind"] in {"mp", "key"} else 20,
        # 手动下载（放大镜检索后自选）的每日上限，与自动补齐分开计数
        "manual_daily_limit": -1 if definition["kind"] in {"mp", "key"} else 20,
        "min_interval_seconds": 10,
        # 是否走 MoviePilot 代理。API 类站点（OpenSubtitles 等）经代理常被拒，
        # 因此默认直连；网页类站点默认走代理以便应对网络限制。
        "use_proxy": provider_id not in PROXY_UNSUPPORTED_PROVIDERS,
    }
    if provider_id == "moviepilot":
        defaults["root_url"] = "MoviePilot"
    elif provider_id == "subtitle_best":
        defaults.update({"root_url": "https://api.subtitle.best/share-sub/v1",
                         "search_url": "/search-movie", "daily_download_limit": -1})
    elif provider_id == "assrt":
        defaults.update({"root_url": "https://api.assrt.net/v1", "search_url": "/sub/search"})
    elif provider_id == "subhd":
        defaults.update({"root_url": "https://subhd.tv", "search_url": "/search/%s"})
    elif provider_id == "shooter":
        defaults.update({"root_url": "https://www.shooter.cn/api/subapi.php"})
    elif provider_id == "xunlei":
        defaults.update({"root_url": "http://sub.xmp.sandai.net:8000/subxl/%s.json"})
    elif provider_id == "a4k":
        defaults.update({"root_url": "https://www.a4k.net", "search_url": "/search?keyword=%s"})
    elif provider_id == "opensubtitles":
        defaults.update({"root_url": "https://www.opensubtitles.com",
                         "search_url": "https://api.opensubtitles.com/api/v1"})
    elif provider_id == "subtitlecat":
        defaults.update({"root_url": "https://www.subtitlecat.com", "search_url": "/index.php?search=%s"})
    elif provider_id == "subdl":
        defaults.update({"root_url": "https://api.subdl.com", "search_url": "/api/v1/subtitles"})
    return defaults


DEFAULT_CONFIG: Dict[str, Any] = {
    # 基本
    "enabled": False,
    "show_sidebar_nav": True,
    "notify": False,
    # 每次扫描结束后发送一次统计通知（队列总量、失败数、新增完成数）
    "notify_scan": False,
    "dry_run": True,
    # 媒体服务器：接入媒体服务器用于刷新字幕列表
    "media_servers": [],
    "refresh_after_save": True,
    # 扫描：电影与剧集目录分开维护
    "paths": [],
    "movie_paths": [],
    "series_paths": [],
    # 排除目录：一行一个，扫描时连同其子目录整体跳过
    "exclude_paths": [],
    "exclude_paths_text": "",
    "scan_mode": "interval",          # interval 间隔 / assign 指定时间
    "scan_interval_hours": 6,
    "scan_cron": "",
    "run_scan_at_start_up": False,
    "threads": 4,
    "max_depth": 4,
    "skip_chinese_movie": False,
    "skip_chinese_series": False,
    "probe_embedded": False,
    # 语言未标注的图形字幕轨（PGS/VobSub）做 OCR 判定：属于「内封探测」的延伸，
    # 与硬字幕（烧录字幕）检测互相独立，各自开关互不影响
    "pgs_ocr": False,
    # pyav（图形字幕解码）的持久化安装目录
    "pyav_dir": "/config/tools/subtitlepgs",
    # 中文原生影片（原语言为中文）本身不需要中文字幕，视为已满足
    "chinese_media_satisfied": True,
    # 硬字幕（烧录字幕）检测：外挂与内封都没有中字时，抽样画面 OCR 判断是否已有中字。
    # 这类片的中字烘在画面里，没有字幕轨可读，不检测就会被当成缺口反复下载。
    # 需要容器内装好 tesseract 与 chi_sim 语言包；检测要抽帧 + OCR，每部约 15~40 秒。
    "hardsub_detect": False,
    # tesseract 持久化安装目录（与 py7zr、subtitlelib 同级）
    "hardsub_dir": "/config/tools/tesseract",
    # 图形字幕（PGS）OCR 专用的 tesseract 目录：留空则与 hardsub_dir 共用同一份。
    # 想给两个功能各装一份、互不影响时在这里单独填路径。
    "pgs_tess_dir": "",
    # 只对新入库（从没检测过硬字幕）的文件做抽帧 OCR；
    # 老文件已有外挂/内封中字的本来就不扫，这一项进一步省掉「老文件首次检测」的开销
    "hardsub_new_only": True,
    # 不统计剧集第 0 季 / 特殊季的字幕缺口：打开后这类文件只在媒体库展示，
    # 不进下载队列、不计入「缺少字幕」统计
    "skip_specials": False,
    "hardsub_samples": 60,
    "hardsub_min_hits": 3,
    # 「全部集」检索方式：False 只搜一次季包（快，适合拿整季资源）；
    # True 按集逐个检索再合并（慢，适合精确补某一集）
    "season_search_per_episode": False,
    # 电影检索策略：
    # cn_first 中文名优先（英文名仍作兜底）；strict_cn 只用中文名，搜不到就放弃
    "movie_cn_first": True,
    "movie_strict_cn": False,
    "skip_recent_days": 0,
    # 任务队列
    "max_retry_times": 3,
    "one_job_time_out": 300,
    "interval_seconds": 10,
    "expiration_days": 90,
    "download_sub_during_x_days": 7,
    "one_sub_download_interval_hours": 12,
    # 失败任务过了重试间隔自动回到等待下载（无需手动重排）
    "auto_requeue_failed": False,
    # 语言与格式
    "target_langs": ["chi"],
    "accept_bilingual": True,
    "language_priority": ["chi&eng", "chi&jp", "chi&kr", "other_bilingual", "chi", "cht", "eng"],
    "sub_type_priority": 0,           # 0 自动 / 1 srt 优先 / 2 ass/ssa 优先
    "format_priority": ["ass", "srt", "ssa", "vtt", "sbv", "sub", "webvtt", "dfxp", "idx", "sami", "smi", "sup", "ttml"],
    "overwrite": False,
    "multi_subtitle_mode": "best",    # best 按偏好选最佳 / chinese_all 中文双语全部入库 / all 全部入库
    "save_multi_sub": False,
    # 字幕命名格式
    "sub_name_formatter": 0,          # 0 Emby 格式 / 1 常规格式 / 2 与视频名称一致
    "custom_video_exts": [],
    # 字幕文本处理：编码转换与繁简互转
    "subtitle_encoding": "",           # "" 不转换 / utf-8 / gbk
    "subtitle_zh_convert": "",         # "" 不转换 / s 转简体 / t 转繁体
    # AI 翻译：把非中文字幕交给宿主内置 AI 译成简体中文
    "ai_translate_enabled": False,
    "ai_translate_days": 3,            # 连续多少天只搜到非中文字幕才交给 AI 翻译
    "ai_translate_embedded": True,      # 内封只有非中文字幕时，抽取出来翻译
    "ai_translate_daily_limit": 20,    # 每日最多翻译几部，0 表示不限
    "ai_translate_per_run_limit": 5,   # 每轮最多翻译几部，0 表示不限
    "ai_translate_min_interval": 3,    # 两次 AI 调用的最小间隔（秒）
    "ai_translate_windows": [],         # 翻译时间窗：按星期分组的时间段列表
    # opencc / chardet 的安装目录（持久化，避免容器重建后功能失效）
    "textlib_dir": "/config/tools/subtitlelib",
    # 调轴依赖（pysubs2 / webrtcvad-wheels / numpy）的安装目录，三个包各自一份。
    # 未单独配置时回落到 textlib_dir（opencc 所在目录），保持老用户已装好的包仍可用。
    "pysubs2_dir": "",
    "webrtcvad_dir": "",
    "numpy_dir": "",
    # 兼容旧配置：三者都没填时使用该目录
    "timelib_dir": "",
    # 拆开后的独立目录：opencc 与 chardet 分开装，互不影响。
    # 默认沿用旧的 subtitlelib 目录，保证老用户升级后已装好的依赖仍然可用；
    # 想彻底隔离可分别改成 /config/tools/opencc 与 /config/tools/chardet。
    "opencc_dir": "/config/tools/subtitlelib",
    "chardet_dir": "/config/tools/subtitlelib",


    # 浏览器兜底：HTTP 直连失败时用 Headless Chrome 渲染页面（最后手段）
    "enable_browser_fallback": False,
    "browser_dir": "/config/tools/browsers",
    # 扫描时同步下载：扫到一个缺口就入队，下载线程立刻消费（扫描与下载并行）
    "auto_fill_after_scan": True,
    # 失败超过 N 天自动改为「忽略」；0 表示关闭该功能
    "ignore_failed_after_days": 7,
    # 下载线程每个任务之间的间隔（秒），0 表示不等待
    "fill_interval_seconds": 20,
    # 复用 MoviePilot 的 TMDB：补全英文原名、年份、海报，提升字幕搜索命中率
    "use_tmdb": True,
    # 7z 解压：默认用系统 unar（零配置）；py7zr 仅作为 unar 解不动时的兜底
    "enable_7z": False,
    "py7zr_dir": "/config/tools/py7zr",
    # 网络与代理（MP 系统代理或自定义代理）
    # 代理总开关：关闭时所有独立字幕站的代理开关都会失效（强制直连）
    "proxy_enabled": True,
    # 代理模式：system 用 MoviePilot 系统代理；custom 用下面填写的自定义代理
    "proxy_mode": "system",
    "use_mp_proxy": True,
    "proxy_protocol": "http",
    "proxy_address": "",
    "proxy_port": 0,
    "proxy_need_auth": False,
    "proxy_username": "",
    "proxy_password": "",
    # 时间轴与编码
    "fix_time_line": False,
    "timeline_max_offset": 120,          # 最大偏移（秒），超过视为不可信
    "timeline_min_offset": 0.2,          # 小于此偏移不做调整
    "timeline_threads": 5,
    "save_full_season_tmp_subtitles": False,
    # 下载文件缓存
    "cache_ttl": 168,               # VAD 缓存有效期（小时），0 表示不清理
    "cache_unit": "hour",
    # 来源配置
    "providers": {},
    # 凭据
    "subtitle_best_api_key": "",
    "assrt_token": "",
    "opensubtitles_api_key": "",
    "opensubtitles_username": "",
    "opensubtitles_password": "",
    "subhd_cookie": "",
    "subdl_api_key": "",
    "subtitlecat_include_translations": False,
}


def _text(value: Any) -> str:
    """
    去空白字符串。

    :param value: 任意值
    :return: 字符串
    """
    return str(value or "").strip()

def normalize_ai_windows(raw: Any) -> List[Dict[str, Any]]:
    """
    规范化 AI 翻译时间窗。

    每条规则形如 {"days": [0,1,2,3,4], "start": "18:00", "end": "09:00"}，
    days 用 0=周一 … 6=周日；起止时间允许跨零点。

    :param raw: 原始配置
    :return: 规范化后的规则列表（非法规则直接丢弃）
    """
    out: List[Dict[str, Any]] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        days: List[int] = []
        for day in item.get("days") or []:
            try:
                value = int(day)
            except (TypeError, ValueError):
                continue
            if 0 <= value <= 6 and value not in days:
                days.append(value)
        if not days:
            continue
        start = _clock(item.get("start"), "00:00")
        end_raw = _text(item.get("end")).upper()
        end = "24:00" if end_raw in {"24:00", ""} else _clock(item.get("end"), "24:00")
        out.append({"days": sorted(days), "start": start, "end": end})
    return out


def _clock(value: Any, default: str) -> str:
    """
    校验 "HH:MM" 文本，非法时返回默认值。

    :param value: 时间文本
    :param default: 非法时的回退值
    :return: 合法的 HH:MM 文本
    """
    import re

    text = _text(value)
    match = re.match(r"^(\d{1,2}):(\d{2})$", text)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}"
    return default


def _int(value: Any, default: int, minimum: int = -1, maximum: int = 100000) -> int:
    """
    带范围限制的整数。

    :param value: 输入值
    :param default: 缺省值
    :param minimum: 最小值
    :param maximum: 最大值
    :return: 整数
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


def _float(value: Any, default: float, minimum: float = 0.0) -> float:
    """
    带下限的浮点数。

    :param value: 输入值
    :param default: 缺省值
    :param minimum: 最小值
    :return: 浮点数
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, number)


def normalize_paths(raw: Any) -> List[str]:
    """
    规范化扫描目录：支持多行文本或数组。

    :param raw: 目录输入
    :return: 绝对路径列表
    """
    if isinstance(raw, str):
        rows = [line.strip() for line in raw.splitlines()]
    elif isinstance(raw, list):
        rows = [_text(item) for item in raw]
    else:
        rows = []
    result: List[str] = []
    for row in rows:
        if row.startswith("/") and row not in result:
            result.append(row.rstrip("/") or "/")
    return result


def normalize_names(raw: Any) -> List[str]:
    """
    规范化名称列表（媒体服务器名等），不做绝对路径限制。

    :param raw: 字符串或数组
    :return: 去重后的名称列表
    """
    if isinstance(raw, str):
        rows = [item.strip() for item in raw.replace(",", "\n").splitlines()]
    elif isinstance(raw, list):
        rows = [_text(item) for item in raw]
    else:
        rows = []
    result: List[str] = []
    for row in rows:
        if row and row not in result:
            result.append(row)
    return result


def normalize_providers(raw: Any) -> Dict[str, Dict[str, Any]]:
    """
    规范化字幕源配置，保证每个来源字段齐全。

    :param raw: 原始来源配置
    :return: 来源配置字典
    """
    incoming = raw if isinstance(raw, dict) else {}
    providers: Dict[str, Dict[str, Any]] = {}
    for provider_id in PROVIDER_IDS:
        base = _default_provider(provider_id)
        item = incoming.get(provider_id)
        if isinstance(item, dict):
            base.update({
                "enabled": bool(item.get("enabled", base["enabled"])),
                "root_url": _text(item.get("root_url")) or base["root_url"],
                "search_url": _text(item.get("search_url")) or base["search_url"],
                "daily_download_limit": _int(item.get("daily_download_limit"), base["daily_download_limit"], -1, 1000),
                "manual_daily_limit": _int(item.get("manual_daily_limit"), base["manual_daily_limit"], -1, 1000),
                "min_interval_seconds": _int(item.get("min_interval_seconds"), base["min_interval_seconds"], 1, 3600),
                "use_proxy": bool(item.get("use_proxy", base["use_proxy"])),
            })
        # 已失效的字幕站强制停用：即使旧配置里开着也不生效，避免白白浪费时间与配额
        if provider_id in DEPRECATED_PROVIDER_IDS:
            base["enabled"] = False
        # MoviePilot 站点字幕的代理完全跟随宿主站点配置（item.site_proxy），
        # 界面上不提供开关，这里固定为 True 以免旧配置残留造成歧义
        if provider_id == "moviepilot":
            base["use_proxy"] = True
        providers[provider_id] = base
    return providers


def normalize_config(config: Any) -> Dict[str, Any]:
    """
    把插件配置整理成完整结构。

    :param config: 原始配置
    :return: 规范化配置
    """
    data = dict(DEFAULT_CONFIG)
    data["providers"] = normalize_providers(None)
    if isinstance(config, dict):
        data.update(config)
    if isinstance(config, dict) and isinstance(config.get("paths"), str) and not config.get("path_list"):
        data["paths"] = config.get("paths")
    result: Dict[str, Any] = {
        "enabled": bool(data.get("enabled")),
        "show_sidebar_nav": bool(data.get("show_sidebar_nav", True)),
        "notify": bool(data.get("notify")),
        "notify_scan": bool(data.get("notify_scan")),
        "dry_run": bool(data.get("dry_run", True)),
        "paths": normalize_paths(data.get("paths")),
        "scan_mode": "assign" if _text(data.get("scan_mode")) == "assign" else "interval",
        "scan_interval_hours": _int(data.get("scan_interval_hours"), 6, 1, 720),
        "scan_cron": _text(data.get("scan_cron")),
        "run_scan_at_start_up": bool(data.get("run_scan_at_start_up")),
        "threads": _int(data.get("threads"), 4, 1, 16),
        "max_depth": _int(data.get("max_depth"), 4, 1, 12),
        "skip_chinese_movie": bool(data.get("skip_chinese_movie")),
        "skip_chinese_series": bool(data.get("skip_chinese_series")),
        "probe_embedded": bool(data.get("probe_embedded", False)),
        "pgs_ocr": bool(data.get("pgs_ocr", False)),
        "pyav_dir": _text(data.get("pyav_dir")) or "/config/tools/subtitlepgs",
        "chinese_media_satisfied": bool(data.get("chinese_media_satisfied", True)),
        "hardsub_detect": bool(data.get("hardsub_detect", False)),
        "hardsub_dir": str(data.get("hardsub_dir") or "/config/tools/tesseract").strip(),
        # 图形字幕 OCR 的 tesseract 目录，留空回落 hardsub_dir
        "pgs_tess_dir": str(data.get("pgs_tess_dir") or "").strip() or
                        str(data.get("hardsub_dir") or "/config/tools/tesseract").strip(),
        "hardsub_new_only": bool(data.get("hardsub_new_only", True)),
        "skip_specials": bool(data.get("skip_specials", False)),
        "hardsub_samples": _int(data.get("hardsub_samples"), 60, 4, 200),
        "hardsub_min_hits": _int(data.get("hardsub_min_hits"), 3, 1, 50),
        "season_search_per_episode": bool(data.get("season_search_per_episode", False)),
        "movie_cn_first": bool(data.get("movie_cn_first", True)),
        "movie_strict_cn": bool(data.get("movie_strict_cn", False)),
        "skip_recent_days": _int(data.get("skip_recent_days"), 0, 0, 365),
        "max_retry_times": _int(data.get("max_retry_times"), 3, 1, 5),
        "one_job_time_out": _int(data.get("one_job_time_out"), 300, 60, 3600),
        "interval_seconds": _int(data.get("interval_seconds"), 10, 1, 600),
        "expiration_days": _int(data.get("expiration_days"), 90, 1, 1800),
        "download_sub_during_x_days": _int(data.get("download_sub_during_x_days"), 7, 0, 365),
        "one_sub_download_interval_hours": _int(data.get("one_sub_download_interval_hours"), 12, 0, 720),
        "auto_requeue_failed": bool(data.get("auto_requeue_failed", False)),
        "target_langs": [item for item in (data.get("target_langs") or ["chi"]) if item in LANG_LABELS] or ["chi"],
        "accept_bilingual": bool(data.get("accept_bilingual", True)),
        "language_priority": [str(item) for item in (data.get("language_priority") or DEFAULT_CONFIG["language_priority"])],
        "sub_type_priority": _int(data.get("sub_type_priority"), 0, 0, 2),
        "format_priority": [str(item) for item in (data.get("format_priority") or DEFAULT_CONFIG["format_priority"])],
        "overwrite": bool(data.get("overwrite")),
        "multi_subtitle_mode": _text(data.get("multi_subtitle_mode")) or "best",
        "save_multi_sub": bool(data.get("save_multi_sub")),
        "sub_name_formatter": _int(data.get("sub_name_formatter"), 0, 0, 2),
        "custom_video_exts": [_text(item) for item in (data.get("custom_video_exts") or []) if _text(item)],
        "subtitle_encoding": _text(data.get("subtitle_encoding")),
        "subtitle_zh_convert": _text(data.get("subtitle_zh_convert")),
        # AI 翻译：开启后，下载/内封得到的非中文字幕交给宿主内置 AI 译成简体中文
        "ai_translate_enabled": bool(data.get("ai_translate_enabled")),
        "ai_translate_days": _int(data.get("ai_translate_days"), 3, 0, 365),
        "ai_translate_embedded": bool(data.get("ai_translate_embedded")),
        "ai_translate_daily_limit": _int(data.get("ai_translate_daily_limit"), 20, 0, 10000),
        "ai_translate_per_run_limit": _int(data.get("ai_translate_per_run_limit"), 5, 0, 1000),
        "ai_translate_min_interval": _int(data.get("ai_translate_min_interval"), 3, 0, 600),
        "ai_translate_windows": normalize_ai_windows(data.get("ai_translate_windows")),
        "textlib_dir": _text(data.get("textlib_dir")) or "/config/tools/subtitlelib",
        # 调轴依赖目录：留空即跟随 textlib_dir（opencc 所在目录），便于统一管理
        "timelib_dir": _text(data.get("timelib_dir")) or _text(data.get("textlib_dir")) or "/config/tools/subtitlelib",
        # 三个包各自的目录，未配置时回落到 timelib_dir
        "pysubs2_dir": (_text(data.get("pysubs2_dir")) or _text(data.get("timelib_dir"))
                        or _text(data.get("textlib_dir")) or "/config/tools/subtitlelib"),
        "webrtcvad_dir": (_text(data.get("webrtcvad_dir")) or _text(data.get("timelib_dir"))
                          or _text(data.get("textlib_dir")) or "/config/tools/subtitlelib"),
        "numpy_dir": (_text(data.get("numpy_dir")) or _text(data.get("timelib_dir"))
                      or _text(data.get("textlib_dir")) or "/config/tools/subtitlelib"),
        # 未单独配置时回落到 textlib_dir，兼容旧配置
        "opencc_dir": _text(data.get("opencc_dir")) or _text(data.get("textlib_dir")) or "/config/tools/subtitlelib",
        "chardet_dir": _text(data.get("chardet_dir")) or _text(data.get("textlib_dir")) or "/config/tools/subtitlelib",


        "enable_browser_fallback": bool(data.get("enable_browser_fallback")),
        "browser_dir": _text(data.get("browser_dir")) or "/config/tools/browsers",
        "auto_fill_after_scan": bool(data.get("auto_fill_after_scan", True)),
        "ignore_failed_after_days": _int(data.get("ignore_failed_after_days"), 7, 0, 365),
        "fill_interval_seconds": _int(data.get("fill_interval_seconds"), 20, 0, 3600),
        "use_tmdb": bool(data.get("use_tmdb", True)),
        "enable_7z": bool(data.get("enable_7z")),
        "py7zr_dir": _text(data.get("py7zr_dir")) or "/config/tools/py7zr",
        "proxy_enabled": bool(data.get("proxy_enabled", True)),
        "proxy_mode": "custom" if _text(data.get("proxy_mode")) == "custom" else "system",
        "use_mp_proxy": bool(data.get("use_mp_proxy", True)),
        "proxy_protocol": _text(data.get("proxy_protocol")) or "http",
        "proxy_address": _text(data.get("proxy_address")),
        "proxy_port": _int(data.get("proxy_port"), 0, 0, 65535),
        "proxy_need_auth": bool(data.get("proxy_need_auth")),
        "proxy_username": _text(data.get("proxy_username")),
        "proxy_password": _text(data.get("proxy_password")),
        "fix_time_line": bool(data.get("fix_time_line")),
        "timeline_max_offset": _int(data.get("timeline_max_offset"), 120, 10, 3000),
        "timeline_min_offset": _float(data.get("timeline_min_offset"), 0.2),
        "timeline_threads": _int(data.get("timeline_threads"), 5, 1, 32),
        "save_full_season_tmp_subtitles": bool(data.get("save_full_season_tmp_subtitles")),
        "cache_ttl": _int(data.get("cache_ttl"), 168, 0, 100000),
        "cache_unit": _text(data.get("cache_unit")) or "hour",
        "providers": normalize_providers(data.get("providers")),
        "subtitle_best_api_key": _text(data.get("subtitle_best_api_key")),
        "assrt_token": _text(data.get("assrt_token")),
        "opensubtitles_api_key": _text(data.get("opensubtitles_api_key")),
        "opensubtitles_username": _text(data.get("opensubtitles_username")),
        "opensubtitles_password": _text(data.get("opensubtitles_password")),
        "subhd_cookie": _text(data.get("subhd_cookie")),
        "subdl_api_key": _text(data.get("subdl_api_key")),
        "subtitlecat_include_translations": bool(data.get("subtitlecat_include_translations")),
    }
    # 前端表单用多行文本展示目录
    result["media_servers"] = normalize_names(data.get("media_servers"))
    result["refresh_after_save"] = bool(data.get("refresh_after_save", True))
    # 电影 / 剧集目录合并成实际扫描目录
    movie_paths = normalize_paths(data.get("movie_paths"))
    series_paths = normalize_paths(data.get("series_paths"))
    # 只有在「用户从未设置过分组」时才从旧 paths 推断一次；
    # 一旦分组字段出现过（哪怕是空列表），就以用户的选择为准，
    # 否则取消勾选会被当成老配置而把所有目录又填回来
    grouping_touched = isinstance(config, dict) and (
        "movie_paths" in config or "series_paths" in config
    )
    if not grouping_touched and not movie_paths and not series_paths:
        for item in result["paths"]:
            if any(word in item for word in ("剧集", "电视剧", "番剧", "动画剧", "Series", "Shows")):
                series_paths.append(item)
            else:
                movie_paths.append(item)
    result["movie_paths"] = movie_paths
    result["series_paths"] = series_paths
    merged: List[str] = []
    for item in movie_paths + series_paths:
        if item not in merged:
            merged.append(item)
    result["paths"] = merged
    result["path_list"] = "\n".join(result["paths"])
    # 排除目录：支持多行文本或数组，统一成去重后的路径列表
    raw_exclude = data.get("exclude_paths")
    if isinstance(raw_exclude, str):
        raw_exclude = raw_exclude.splitlines()
    exclude_paths = normalize_paths(raw_exclude)
    result["exclude_paths"] = exclude_paths
    result["exclude_paths_text"] = "\n".join(exclude_paths)
    return result


SECRET_KEYS = ("subtitle_best_api_key", "assrt_token", "opensubtitles_api_key",
               "opensubtitles_password", "subhd_cookie", "subdl_api_key",
               "proxy_username", "proxy_password")


def mask_secret(value: Any) -> str:
    """
    把凭据替换成等长星号。

    只暴露长度、不暴露内容：用户能一眼看出「有没有配、配了多长」，
    又拿不到真实的 Key 或密码。

    :param value: 原始凭据
    :return: 等长星号；未配置返回空串
    """
    text = _text(value)
    return "*" * len(text) if text else ""


def public_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    对外（前端）输出的配置：凭据以等长星号返回，不回传原值。

    :param config: 规范化配置
    :return: 可安全返回的配置
    """
    result = dict(config)
    for key in SECRET_KEYS:
        value = _text(result.get(key))
        result[key] = mask_secret(value)
        result[f"{key}_set"] = bool(value)
    return result


def merge_secret(config: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """
    保存配置时保留未改动的凭据（前端只回传空值）。

    :param config: 现有配置
    :param incoming: 前端提交的配置
    :return: 合并后的配置
    """
    merged = dict(incoming)
    for key in SECRET_KEYS:
        value = _text(merged.get(key))
        # 前端拿到的是等长星号占位符，原样提交回来时必须保留旧值，
        # 否则会把一串星号当成新的 Key 保存
        if not value or set(value) == {"*"}:
            merged[key] = config.get(key, "")
    return merged
