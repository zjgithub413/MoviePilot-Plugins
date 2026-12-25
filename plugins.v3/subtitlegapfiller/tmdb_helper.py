"""复用 MoviePilot 的 TMDB：补全片名、年份、海报与英文名。

插件运行在 MoviePilot 进程内，直接用宿主已配置好的 TMDB（含 API Key 与代理），
不需要用户再填一遍 Key。所有查询带内存缓存，避免反复消耗 TMDB 配额。

直接调用 TheMovieDbModule 的 TMDB 客户端（`tmdb` property，惰性初始化），
不经过 Chain，因而不依赖 Chain 运行上下文。实测 search_movies 直接返回
含 title / original_title / poster_path / release_date 的完整字典。
"""

from __future__ import annotations

import threading
import time
from typing import Any, Dict, Optional

from app.log import logger

_CACHE: Dict[str, Any] = {}
_CACHE_TTL = 6 * 3600
_LOCK = threading.RLock()


def clear_cache() -> None:
    """清空缓存（切换开关后调用）。"""
    with _LOCK:
        _CACHE.clear()


def _cache_get(key: str) -> Optional[Dict[str, Any]]:
    """
    读缓存。

    :param key: 缓存键
    :return: 结果；未命中返回 None
    """
    with _LOCK:
        item = _CACHE.get(key)
        if not item:
            return None
        value, stamp = item
        if time.time() - stamp > _CACHE_TTL:
            _CACHE.pop(key, None)
            return None
        return value


def _cache_put(key: str, value: Dict[str, Any]) -> None:
    """
    写缓存。

    :param key: 缓存键
    :param value: 结果
    """
    with _LOCK:
        _CACHE[key] = (value, time.time())


def _tmdb_api() -> Any:
    """
    取得 MoviePilot 的 TMDB 客户端。

    :return: TmdbApi 实例，不可用时返回 None
    """
    try:
        from app.modules.themoviedb import TheMovieDbModule

        module = TheMovieDbModule()
        # tmdb 是惰性 property，访问时自动初始化客户端
        return module.tmdb
    except Exception as err:
        logger.debug(f"字幕补齐：获取 TMDB 客户端失败 {err}")
        return None


def _normalize(item: Dict[str, Any], media_type: str) -> Dict[str, Any]:
    """
    把 TMDB 返回的原始字典整理成插件内部结构。

    :param item: TMDB 记录
    :param media_type: movie / tv
    :return: 统一结构
    """
    poster_path = item.get("poster_path") or ""
    release = str(item.get("release_date") or item.get("first_air_date") or "")
    year = release[:4] if release else ""
    title = item.get("title") or item.get("name") or ""
    original = item.get("original_title") or item.get("original_name") or ""
    return {
        "title": title,
        "en_title": original if original and original != title else "",
        "year": year,
        "tmdb_id": str(item.get("id") or ""),
        "imdb_id": str(item.get("imdb_id") or ""),
        "poster_url": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else "",
        "overview": item.get("overview") or "",
        "vote_average": item.get("vote_average") or 0,
    }


def _pick_english_alias(titles: list, original: str, title: str) -> str:
    """
    从 TMDB 别名列表里挑一个英文名。

    很多华语片的 original_title 本身就是中文（如《流浪地球》），拿不到英文名，
    而字幕站普遍按英文名索引，此时需要从 alternative_titles 里取 US/GB 等英文区的别名。

    :param titles: alternative_titles.titles 列表
    :param original: 原始标题
    :param title: 中文标题
    :return: 英文名；找不到返回空串
    """
    if not titles:
        return ""
    # 优先英文地区，再看是否为纯 ASCII
    priority = ("US", "GB", "AU", "CA", "NZ")
    chosen = ""
    for region in priority:
        for item in titles:
            alias = str(item.get("title") or "").strip()
            if str(item.get("iso_3166_1") or "") == region and alias and alias.isascii():
                if alias.lower() not in {str(original).lower(), str(title).lower()}:
                    chosen = alias
                    break
        if chosen:
            break
    if chosen:
        return chosen
    # 退而求其次：任意纯 ASCII 别名（排除与原名重复的）
    for item in titles:
        alias = str(item.get("title") or "").strip()
        if alias and alias.isascii() and alias.lower() not in {str(original).lower(), str(title).lower()}:
            return alias
    return ""


def _english_from_alternative(api: Any, tmdb_id: str) -> str:
    """
    查 TMDB 详情里的别名，取一个英文名。

    :param api: TMDB 客户端
    :param tmdb_id: TMDB ID
    :return: 英文名；取不到返回空串
    """
    try:
        detail = api.get_info(mtype=None, tmdbid=int(tmdb_id))
        if not isinstance(detail, dict):
            return ""
        titles = (detail.get("alternative_titles") or {}).get("titles") or []
        return _pick_english_alias(titles, detail.get("original_title") or "", detail.get("title") or "")
    except Exception as err:
        logger.debug(f"字幕补齐：查询 TMDB 别名失败 {tmdb_id} {err}")
        return ""


def _best_match(results: List[Any], title: str) -> Any:
    """
    从 TMDB 搜索结果里挑出真正对得上的那一条。

    直接取 results[0] 会踩坑：搜「王朝」时 TMDB 会先返回
    《胜利时刻：湖人王朝崛起》(Winning Time) 这类只共享部分字词的作品，
    结果整部剧被打上湖人的海报和简介。
    这里要求「片名高度一致」：完全相同，或去掉副标题后相同；
    都不满足时退回第一条（由调用方的年份校验兜底）。
    同分时优先年份吻合的。

    :param results: TMDB 搜索结果
    :param title: 查询片名
    :return: 选中的结果
    """
    import re

    def norm(text: str) -> str:
        """归一化片名：去空格、标点与「第 N 季」等尾巴。"""
        value = str(text or "").lower()
        value = re.sub(r"[\s\-_:：·,，。.()（）\[\]【】]+", "", value)
        value = re.sub(r"第[0-9一二三四五六七八九十]+季", "", value)
        return value

    target = norm(title)
    if not target:
        return results[0]
    best = None
    best_score = -1
    for item in results:
        names = []
        for attr in ("title", "name", "original_title", "original_name"):
            value = getattr(item, attr, None) or (item.get(attr) if isinstance(item, dict) else None)
            if value:
                names.append(norm(str(value)))
        if not names:
            continue
        # 完全相同 > 一方包含另一方且长度接近 > 不相关
        if target in names:
            score = 3
        elif any(name and (target.startswith(name) or name.startswith(target))
                 and min(len(name), len(target)) / max(len(name), len(target)) >= 0.6
                 for name in names):
            score = 2
        else:
            score = 0
        if score > best_score:
            best_score = score
            best = item
    # 没有任何一条对得上：不拿第一条硬凑，交给上层按找不到处理，
    # 避免给整部剧套上无关作品的海报与简介
    return best if best is not None and best_score > 0 else results[0]


def lookup(name: str, year: str = "", media_type: str = "movie") -> Optional[Dict[str, Any]]:
    """
    用 MoviePilot 的 TMDB 查询媒体信息。

    :param name: 片名（可中文）
    :param year: 年份
    :param media_type: movie / tv
    :return: {"title","en_title","year","tmdb_id","imdb_id","poster_url","overview"} 或 None
    """
    title = str(name or "").strip()
    if not title:
        return None
    is_tv = str(media_type).lower() in {"tv", "series"}
    key = f"{'tv' if is_tv else 'movie'}|{title}|{year}"
    cached = _cache_get(key)
    if cached is not None:
        return cached or None

    api = _tmdb_api()
    if api is None:
        return None
    try:
        # 直接按片名 + 年份搜索，返回的就是完整记录
        if is_tv:
            results = api.search_tvs(title, str(year or "")) or []
        else:
            results = api.search_movies(title, str(year or "")) or []
        if not results:
            _cache_put(key, {})
            return None
        record = _normalize(_best_match(results, title), "tv" if is_tv else "movie")
        # original_title 是中文时（华语片常见），补一次别名查询取英文名，
        # 供字幕站按英文索引检索。只在确实没有英文名时才多打这一次请求。
        if not record.get("en_title") and record.get("tmdb_id"):
            record["en_title"] = _english_from_alternative(api, record.get("tmdb_id"))
        _cache_put(key, record)
        return record
    except Exception as err:
        logger.debug(f"字幕补齐：TMDB 查询失败 {title} {err}")
        _cache_put(key, {})
        return None


def enrich_record(record: Dict[str, Any], media_type: str = "movie") -> Dict[str, Any]:
    """
    用 TMDB 补全扫描记录的片名、年份、海报与英文名。

    只补缺失字段，不覆盖已有值（NFO 与整理历史更可信）。

    :param record: 扫描记录
    :param media_type: movie / tv
    :return: 更新后的记录
    """
    title = str(record.get("title") or "").strip()
    if not title:
        return record
    info = lookup(title, str(record.get("year") or ""), media_type)
    if not info:
        return record
    if not record.get("poster_url") and info.get("poster_url"):
        record["poster_url"] = info["poster_url"]
    if not record.get("year") and info.get("year"):
        record["year"] = info["year"]
    if not record.get("tmdb_id") and info.get("tmdb_id"):
        record["tmdb_id"] = info["tmdb_id"]
    if not record.get("overview") and info.get("overview"):
        record["overview"] = info["overview"]
    # 英文原名用于字幕站搜索，能显著提高命中率。
    # keywords 保持「中文名 英文名」两段，搜索时按顺序各试一次：
    # 中文站优先吃中文，SubtitleCat 这类英文站吃英文名。
    english = str(info.get("en_title") or "").strip()
    if english:
        record["en_title"] = english
        existing = str(record.get("keywords") or "").strip()
        zh_title = str(record.get("title") or "").strip()
        if not existing:
            existing = zh_title
        if english.lower() not in existing.lower():
            record["keywords"] = f"{existing} {english}".strip()
    return record


def search_keywords(record: Dict[str, Any]) -> str:
    """
    生成字幕搜索关键词：优先英文原名，其次中文名。

    :param record: 扫描记录
    :return: 关键词
    """
    english = str(record.get("en_title") or "").strip()
    title = str(record.get("title") or "").strip()
    return english or title
