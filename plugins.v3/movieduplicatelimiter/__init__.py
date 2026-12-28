# -*- coding: utf-8 -*-
# Copyright (C) 2026 zjgithub413
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
电影重复版本清理插件。

同一部电影同时存在蓝光原盘（BDMV 原盘目录或 ISO 镜像）与单视频文件时，
按选定的优先级规则组保留最高优先级版本。
"""

import datetime
import hashlib
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote
from threading import Event
from typing import Any, Dict, List, Optional, Sequence, Tuple

from apscheduler.triggers.cron import CronTrigger

from app.application.directory import DirectoryHelper
from app.plugins import _PluginBase
from app.sdk.events import eventmanager
from app.sdk.logging import logger
from app.sdk.scheduler import add_plugin_once_job, remove_plugin_once_job
from app.schemas.types import EventType

from .config import (
    DEFAULT_MKVTOOLNIX_DIR,
    normalize_mappings,
    normalize_mkvtoolnix_dir,
    set_mkvtoolnix_enabled,
)
from .options import library_directory_options, resolve_scan_root, rule_group_options
from . import external as external_records
from .probe import ProbeCache
from .probe import enrich as probe_enrich
from .records import RecordResolver, RecordSource
from .rules import Decision, PriorityEvaluator
from .scanner import (
    DISC_KINDS, FILE_KINDS, EntryDeleter, LibraryEntry, LibraryScanner, orphan_nfo_files,
)

# 清理模式
CLEAN_MODE_AUTO = "auto"
CLEAN_MODE_MANUAL = "manual"
# 手动清理时保留待清理项的最大数量（None 表示全部保留）
PENDING_LIMIT: Optional[int] = None
# 人工跳过记录上限（None 表示全部保留）
SKIP_LIMIT: Optional[int] = None
# 由待清理转入待人工对比的记录上限（None 表示全部保留）
CONVERT_LIMIT: Optional[int] = None
# 执行历史、清理历史、已清理记录上限（None 表示全部保留）
HISTORY_LIMIT: Optional[int] = None
CLEAN_HISTORY_LIMIT: Optional[int] = None
CLEANED_ITEMS_LIMIT: Optional[int] = None
# 清理结果通知中最多列出的电影条数
NOTIFY_ITEM_LIMIT = 30


def keep_tail(rows: Sequence[Any], limit: Optional[int]) -> List[Any]:
    """
    按上限截取列表尾部；上限为空时全部保留。

    :param rows: 原列表
    :param limit: 最大保留条数，None 表示不限
    :return: 保留后的列表
    """
    if limit is None:
        return list(rows)
    return list(rows)[-limit:]


def keep_head(rows: Sequence[Any], limit: Optional[int]) -> List[Any]:
    """
    按上限截取列表头部；上限为空时全部保留。

    :param rows: 原列表
    :param limit: 最大保留条数，None 表示不限
    :return: 保留后的列表
    """
    if limit is None:
        return list(rows)
    return list(rows)[:limit]
# 本次扫描真正产生的重复版本状态：待清理、已自动清理、删除失败、需人工确认
# 历史已清理记录（cleaned）与单版本（single）、错误行（error）不属于重复项，通知里必须排除
ONLY_REAL_DUPLICATE_STATUSES = frozenset({"pending", "done", "failed", "skip"})
# 载体类型展示名
MODULE_KIND_LABELS = {
    "bluray": "蓝光原盘目录",
    "iso": "ISO 镜像",
    "file": "单文件视频",
}
# 立即运行一次任务标识
ONCE_JOB_ID = "MovieDuplicateLimiterOnce"
# 实时监控的目录轮询间隔（秒）
MONITOR_POLL_SECONDS = 60
# 入库后延迟复查的等待时间（秒）：给整理/转封装的收尾动作留出完成时间
MONITOR_SETTLE_SECONDS = 120
# 实时监控中同一电影目录的最小复查间隔（秒），避免整理未落盘时反复触发
MONITOR_REVISIT_SECONDS = 300


class MovieDuplicateLimiter(_PluginBase):
    """定期清理同一部电影同时存在的多个版本，按优先级规则组保留最高优先级版本。"""

    # 插件名称
    plugin_name = "重复清理"
    # 插件描述
    plugin_desc = "同一部电影同时存在多个版本（蓝光原盘目录、ISO 镜像、单文件视频，或其中任意组合）时，按选定的优先级规则组保留最高优先级版本（一行代码不会写，用AI搓的屎山代码，纯自用，不能保证所有的环境都能正常使用）"
    # 插件图标
    plugin_icon = "moviepilot.png"
    # 插件版本
    plugin_version = "1.11.12"
    # 插件作者
    plugin_author = "Pianoboy"
    # 作者主页
    author_url = "https://github.com/Pianoboy"
    # 插件配置项ID前缀
    plugin_config_prefix = "movieduplicatelimiter_"
    # 加载顺序
    plugin_order = 89
    # 可使用的用户级别
    auth_level = 1

    # 私有属性
    _enabled: bool = False
    _onlyonce: bool = False
    _notify: bool = False
    _realtime: bool = False
    _delete_winner_source: bool = False
    _delete_loser_torrent: bool = False
    _clean_mode: str = CLEAN_MODE_AUTO
    _show_sidebar_nav: bool = False
    _use_tmdb_poster: bool = True
    # 以下几项只有 init_plugin 里赋值；新装插件 config 为空时 init_plugin 会提前
    # return，__current_config() 取 get_form 就会 AttributeError。类级给默认值兜底。
    _read_remux_records: bool = True
    _clean_orphan_nfo: bool = False
    _enable_mkvtoolnix: bool = False
    _mkvtoolnix_dir: str = DEFAULT_MKVTOOLNIX_DIR
    _cron: Optional[str] = None
    _mappings: List[Dict[str, Any]] = []
    _exclude_paths: List[str] = []
    _event: Optional[Event] = None
    _running: bool = False
    _record_cache: Dict[str, Any] = {}
    _evaluators: Dict[str, PriorityEvaluator] = {}
    # 扫描进度：running / total / done / current / started_at / finished_at
    _progress: Dict[str, Any] = {}
    # 实时监控状态：running / last_run / checked / error / pending_paths
    _monitor: Dict[str, Any] = {}
    # 实时监控线程与唤醒事件
    _monitor_thread: Optional[threading.Thread] = None
    _monitor_wake: Optional[Event] = None
    _monitor_stop: Optional[Event] = None
    _monitor_lock: Optional[threading.Lock] = None
    # 实时监控待复检目录 -> 下次可复检时间戳
    _monitor_paths: Dict[str, float] = {}
    # 目录文件大小快照：路径 -> (总大小, 采集时间)，用于识别仍在写入的目录
    _monitor_sizes: Dict[str, Any] = {}

    def init_plugin(self, config: Optional[Dict[str, Any]] = None) -> None:
        """
        读取插件配置并准备运行状态。

        :param config: 插件配置字典
        """
        self.stop_service()
        self._enabled = False
        self._onlyonce = False
        self._record_cache = {}
        self._evaluators = {}
        self._progress = {}
        if not config:
            return
        self._enabled = bool(config.get("enabled"))
        self._onlyonce = bool(config.get("onlyonce"))
        self._notify = bool(config.get("notify"))
        self._realtime = bool(config.get("realtime"))
        self._delete_winner_source = bool(config.get("delete_winner_source"))
        self._delete_loser_torrent = bool(config.get("delete_loser_torrent"))
        self._clean_mode = (
            CLEAN_MODE_MANUAL if str(config.get("clean_mode") or "").strip() == CLEAN_MODE_MANUAL
            else CLEAN_MODE_AUTO
        )
        self._show_sidebar_nav = bool(config.get("show_sidebar_nav"))
        # 是否读取原盘转封装插件（BDmvRemuxer）的记录；对方缺失或出错时自动降级
        self._read_remux_records = bool(config.get("read_remux_records", True))
        # 扫描时自动删除没有对应视频文件的冗余 NFO（旧版本残留）
        self._clean_orphan_nfo = bool(config.get("clean_orphan_nfo", False))
        # 本地找不到海报时是否从 TMDB 取海报
        self._use_tmdb_poster = bool(config.get("use_tmdb_poster", True))
        # 是否启用 MKVToolNix（mkvmerge）：关闭后只用 ffprobe 探测
        self._enable_mkvtoolnix = bool(config.get("enable_mkvtoolnix", False))
        # MKVToolNix 安装目录：默认 /config/tools/mkvtoolnix，可改到自定义位置
        self._mkvtoolnix_dir = normalize_mkvtoolnix_dir(config.get("mkvtoolnix_dir"))
        set_mkvtoolnix_enabled(self._enable_mkvtoolnix)
        self.__apply_mkvtoolnix()
        self._cron = str(config.get("cron") or "").strip() or None
        self._mappings = normalize_mappings(config.get("mappings"))
        self._exclude_paths = self.__split_lines(config.get("exclude_paths"))
        self._event = Event()

        if self._realtime:
            self.__start_monitor()

        if self._onlyonce:
            logger.info("重复清理：已提交立即运行一次")
            add_plugin_once_job(
                plugin_id=self.__class__.__name__,
                job_id=ONCE_JOB_ID,
                func=self.run_scan,
                name="电影重复版本清理",
                delay_seconds=5,
            )
            self.update_config(self.__current_config(onlyonce=False))

    def get_state(self) -> bool:
        """
        返回插件启用状态。

        :return: 是否启用
        """
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        """
        返回插件命令。

        :return: 命令列表
        """
        return []

    def get_api(self) -> List[Dict[str, Any]]:
        """
        返回插件 API 列表，供侧栏页面调用。

        :return: API 定义列表
        """
        return [
            {"path": "/options", "endpoint": self.api_options, "methods": ["GET"], "auth": "bear",
             "summary": "优先级规则组与媒体库目录下拉选项"},
            {"path": "/page_data", "endpoint": self.api_page_data, "methods": ["GET"], "auth": "bear",
             "summary": "侧栏页面的检查结果、待清理项与历史记录"},
            {"path": "/review_choose", "endpoint": self.api_review_choose, "methods": ["POST"], "auth": "bear",
             "summary": "在待人工对比中指定保留版本，其余版本转入待清理"},
            {"path": "/review_skip", "endpoint": self.api_review_skip, "methods": ["POST"], "auth": "bear",
             "summary": "跳过某部电影的重复对比，后续扫描不再提示"},
            {"path": "/review_convert", "endpoint": self.api_review_convert, "methods": ["POST"], "auth": "bear",
             "summary": "把待清理项目转为待人工对比，由人工选择保留版本"},
            {"path": "/rescan", "endpoint": self.api_rescan, "methods": ["POST"], "auth": "bear",
             "summary": "立即执行一次扫描"},
            {"path": "/clean", "endpoint": self.api_clean, "methods": ["POST"], "auth": "bear",
             "summary": "手动清理待清理项（全部或指定项目）"},
            {"path": "/drop_pending", "endpoint": self.api_drop_pending, "methods": ["POST"], "auth": "bear",
             "summary": "仅移除失效的待清理记录，不删除任何文件"},
            {"path": "/mkvtoolnix_status", "endpoint": self.api_mkvtoolnix_status, "methods": ["GET"], "auth": "bear",
             "summary": "MKVToolNix 安装与可用状态"},
            {"path": "/mkvtoolnix_install", "endpoint": self.api_mkvtoolnix_install, "methods": ["POST"], "auth": "bear",
             "summary": "安装 MKVToolNix（联网或离线包）"},
            {"path": "/mkvtoolnix_uninstall", "endpoint": self.api_mkvtoolnix_uninstall, "methods": ["POST"], "auth": "bear",
             "summary": "卸载 MKVToolNix（删除安装目录里的可执行文件与库）"},
            {"path": "/config", "endpoint": self.api_config, "methods": ["GET"], "auth": "bear",
             "summary": "读取当前插件配置"},
            {"path": "/config", "endpoint": self.api_save_config, "methods": ["POST"], "auth": "bear",
             "summary": "在侧栏页保存插件配置"},
            {"path": "/poster", "endpoint": self.api_poster, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "读取海报墙用的本地海报图片"},
        ]

    def __apply_mkvtoolnix(self) -> None:
        """
        把 MKVToolNix 的开关与安装目录同步给探测模块。

        安装目录改了之后必须同步，否则 mkvmerge 路径查找仍指向旧位置。
        """
        try:
            from . import mkvtoolnix as mkvtoolnix_module

            mkvtoolnix_module.set_install_dir(self._mkvtoolnix_dir)
            set_mkvtoolnix_enabled(self._enable_mkvtoolnix)
        except Exception as err:  # noqa: BLE001
            logger.debug(f"重复清理：同步 MKVToolNix 设置失败 {err}")

    @staticmethod
    def _always_none() -> None:
        """兜底鉴权依赖：永远放行（匿名）。"""
        return None

    def _auth_dependency(self):
        """
        海报接口用的软鉴权：宿主鉴权能通过就用，通不过就匿名放行。

        :return: FastAPI 依赖
        """
        from fastapi import Depends

        try:
            from fastapi import Request
            from app.api.dependencies.auth import get_current_user_async

            async def _guard(request: Request):
                try:
                    return await get_current_user_async(request)
                except Exception:
                    return None

            return Depends(_guard)
        except Exception:
            return Depends(self._always_none)

    def _poster_roots(self) -> List[str]:
        """
        返回允许读取海报的媒体库根目录（配置里启用的映射组目录）。

        :return: 绝对路径列表
        """
        roots: List[str] = []
        for row in self._mappings or []:
            if not row.get("enabled", True):
                continue
            try:
                root = resolve_scan_root(str(row.get("media_directory") or ""), row.get("library_path"))
            except Exception:
                root = None
            if root is not None:
                roots.append(str(Path(root).resolve()))
        # 插件自己的 TMDB 海报缓存目录也允许读取
        try:
            cache_dir = self.__tmdb_poster_dir()
            if cache_dir.is_dir():
                roots.append(str(cache_dir.resolve()))
        except Exception:
            pass
        return roots

    def api_poster(self, path: str = ""):
        """
        读取海报墙用的本地海报图片。

        只允许读取配置媒体库目录内的图片文件，避免被当成任意文件读取入口。

        :param path: 图片绝对路径
        """
        from fastapi.responses import FileResponse

        target = Path(str(path or ""))
        if not target.is_file():
            return {"success": False, "message": "图片不存在"}
        if target.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            return {"success": False, "message": "不是支持的图片格式"}
        roots = self._poster_roots()
        resolved = str(target.resolve())
        if roots and not any(resolved.startswith(root) for root in roots):
            return {"success": False, "message": "路径不在媒体库目录内"}
        return FileResponse(resolved)

    @staticmethod
    def __poster_file_in(folder: Path) -> str:
        """
        在指定电影目录里按常见命名顺序查找海报图片。

        :param folder: 电影目录
        :return: 海报绝对路径；没有时返回空串
        """
        names = ("poster.jpg", "poster.png", "folder.jpg", "folder.png",
                 "cover.jpg", "cover.png", "show.jpg", "show.png",
                 "thumb.jpg", "thumb.png", "fanart.jpg", "fanart.png")
        try:
            if not folder.is_dir():
                return ""
            for name in names:
                candidate = folder / name
                if candidate.is_file() and candidate.stat().st_size > 0:
                    return str(candidate)
            # 后备：*-poster.jpg / 视频同名图片
            for candidate in sorted(folder.iterdir()):
                if candidate.is_file() and candidate.name.lower().endswith(("-poster.jpg", "-poster.png")):
                    return str(candidate)
        except OSError:
            pass
        return ""

    @classmethod
    def __poster_for_paths(cls, paths: Sequence[Any]) -> str:
        """
        根据版本路径推断电影目录并寻找海报。

        :param paths: 版本路径（目录或文件）
        :return: 海报路径；找不到返回空串
        """
        for raw in paths or []:
            path = str(raw or "").strip()
            if not path:
                continue
            target = Path(path)
            folder = target if target.is_dir() else target.parent
            found = cls.__poster_file_in(folder)
            if found:
                return found
            # 文件在电影目录的子目录里时再看上一级
            if folder.parent != folder:
                found = cls.__poster_file_in(folder.parent)
                if found:
                    return found
        return ""

    @staticmethod
    def __paths_from_labels(labels: Sequence[Any]) -> List[str]:
        """
        从检查明细的 keep_label / drop_label 文本里提取路径。

        已清理条目没有 entries，只有「蓝光原盘 60.3GB｜/path（删除 xxx）」这类标签，
        这里按分隔符切出以 / 开头的路径片段，供海报查找使用。

        :param labels: 标签文本列表
        :return: 路径列表
        """
        result: List[str] = []
        for label in labels or []:
            text = str(label or "")
            if not text:
                continue
            for piece in re.split(r"[｜|；;\n]", text):
                piece = piece.strip()
                # 去掉「（删除 xxx）」这类后缀
                piece = re.sub(r"（删除[^）]*）$", "", piece).strip()
                if piece.startswith("/") and piece not in result:
                    result.append(piece)
        return result

    def __poster_url_for(self, paths: Sequence[Any]) -> str:
        """
        把海报路径转成前端可加载的地址（保留已有路径直通）。

        :param paths: 版本路径
        :return: URL；未找到为空串
        """
        poster = self.__poster_for_paths(paths)
        if not poster:
            return ""
        return "/api/v1/plugin/MovieDuplicateLimiter/poster?path=" + quote(poster)

    def __tmdb_poster_dir(self) -> Path:
        """
        返回 TMDB 海报缓存目录。

        :return: 缓存目录路径
        """
        return Path(self.get_data_path()) / "tmdb_posters"

    @staticmethod
    def __normalize_poster_key(text: Any) -> str:
        """
        归一化片名用于和 TMDB 结果比对。

        :param text: 片名
        :return: 小写去符号文本
        """
        return "".join(ch for ch in str(text or "").casefold() if ch.isalnum())

    @classmethod
    def __pick_tmdb_match(cls, results: Sequence[Dict[str, Any]], title: str, year: str) -> Optional[Dict[str, Any]]:
        """
        从 TMDB 搜索结果中挑出最匹配的一条（同名优先，年份一致优先）。

        :param results: TMDB 搜索结果
        :param title: 片名
        :param year: 年份
        :return: 匹配的记录；找不到返回 None
        """
        target = cls.__normalize_poster_key(title)
        best: Optional[Dict[str, Any]] = None
        best_score = -1
        for item in results or []:
            if not isinstance(item, dict):
                continue
            names = [item.get("title"), item.get("original_title"), item.get("name"), item.get("original_name")]
            normalized = [cls.__normalize_poster_key(n) for n in names if n]
            score = 0
            if target and target in normalized:
                score += 4
            elif target and any(t and (target in n or n in target) for t, n in zip([target] * len(normalized), normalized)):
                score += 1
            if not score:
                continue
            release = str(item.get("release_date") or item.get("first_air_date") or "")
            if year and release[:4] == str(year):
                score += 2
            if item.get("poster_path"):
                score += 1
            if score > best_score:
                best_score = score
                best = item
        return best

    def __tmdb_poster_remote(self, title: str, year: str) -> str:
        """
        通过 MoviePilot 的 TMDB 查询影片海报地址。

        先按片名搜索；候选里只有中文片名副标题/译名完全一致、且年份一致时才采用，
        避免把同名相近的电影（如《弗兰肯斯坦：解剖课》）海报错配过来。
        搜索结果标题是英文时，再调用详情接口取中文标题做二次比对。

        :param title: 片名（不含年份）
        :param year: 年份
        :return: 远程海报 URL；未找到返回空串
        """
        try:
            from app.modules.themoviedb import TheMovieDbModule

            api = TheMovieDbModule().tmdb
            target = self.__normalize_poster_key(title)
            if not target:
                return ""
            results = [r for r in (api.search_movies(title, str(year or "")) or []) if isinstance(r, dict)]
            best: Optional[Dict[str, Any]] = None
            best_score = 0
            for item in results[:8]:
                names = [item.get("title"), item.get("original_title")]
                score = self.__tmdb_name_score(names, target, str(year or ""), str(item.get("release_date") or ""))
                if score < 5:
                    # 标题没完全对上时，查详情里的中文标题再比一次（英文片名的中文译名只在详情里有）
                    try:
                        detail = api.get_info(mtype="电影", tmdbid=item.get("id")) or {}
                        if isinstance(detail, dict):
                            names = names + [detail.get("title"), detail.get("original_title")]
                            score = max(score, self.__tmdb_name_score(
                                names, target, str(year or ""),
                                str(detail.get("release_date") or item.get("release_date") or ""),
                            ))
                    except Exception:
                        pass
                if score > best_score:
                    best_score = score
                    best = item
            if best is None or best_score < 5:
                return ""
            poster_path = str(best.get("poster_path") or "")
            if not poster_path:
                return ""
            return f"https://image.tmdb.org/t/p/w500{poster_path}"
        except Exception as err:  # noqa: BLE001
            logger.debug(f"重复清理：TMDB 查询海报失败 {title} {err}")
            return ""

    @classmethod
    def __tmdb_name_score(cls, names: Sequence[Any], target: str, year: str, release: str) -> int:
        """
        给 TMDB 候选打分：片名完全一致才给高分，年份一致加分。

        :param names: 候选的片名列表（title / original_title）
        :param target: 目标片名（已归一化）
        :param year: 目标年份
        :param release: 候选上映日期
        :return: 分数
        """
        normalized = [cls.__normalize_poster_key(n) for n in names if n]
        score = 0
        if target in normalized:
            score += 5
        if year and str(release)[:4] == str(year):
            score += 2
        if score and target in normalized:
            score += 1
        return score

    def __download_poster(self, url: str, title: str, year: str) -> str:
        """
        下载海报到插件缓存目录，供 /poster 接口读取。

        :param url: 远程海报 URL
        :param title: 片名
        :param year: 年份
        :return: 本地缓存路径；下载失败返回空串
        """
        if not url:
            return ""
        try:
            cache_dir = self.__tmdb_poster_dir()
            cache_dir.mkdir(parents=True, exist_ok=True)
            key = hashlib.sha1(f"{title}|{year}".encode("utf-8")).hexdigest()[:20]
            target = cache_dir / f"{key}.jpg"
            if target.is_file() and target.stat().st_size > 0:
                return str(target)
            from app.application.image import ImageHelper

            result = ImageHelper().fetch_image_with_mime_type(url=url, use_cache=True)
            if not result:
                return ""
            content = result[0] if isinstance(result, tuple) else result
            if not content:
                return ""
            target.write_bytes(content)
            return str(target)
        except Exception as err:  # noqa: BLE001
            logger.debug(f"重复清理：下载 TMDB 海报失败 {title} {err}")
            return ""

    def __tmdb_poster_url_for(self, title: str, year: str) -> str:
        """
        本地没有海报时，从 TMDB 取海报并缓存到本地。

        :param title: 片名
        :param year: 年份
        :return: 海报 URL；不启用或取不到返回空串
        """
        if not self._use_tmdb_poster or not str(title or "").strip():
            return ""
        year = str(year or "").strip()
        try:
            cache_dir = self.__tmdb_poster_dir()
            key = hashlib.sha1(f"{title}|{year}".encode("utf-8")).hexdigest()[:20]
            cached = cache_dir / f"{key}.jpg"
            if cached.is_file() and cached.stat().st_size > 0:
                return "/api/v1/plugin/MovieDuplicateLimiter/poster?path=" + quote(str(cached))
        except Exception:
            pass
        remote = self.__tmdb_poster_remote(title, year)
        if not remote:
            return ""
        local = self.__download_poster(remote, title, year)
        if not local:
            return ""
        return "/api/v1/plugin/MovieDuplicateLimiter/poster?path=" + quote(local)

    @staticmethod
    def __split_title_year(title: Any) -> Tuple[str, str]:
        """
        把“片名 (年份)”拆成片名与年份。

        :param title: 标题文本
        :return: (片名, 年份)
        """
        text = str(title or "").strip()
        match = re.search(r"\((\d{4})\)\s*$", text)
        if match:
            return text[:match.start()].strip(), match.group(1)
        return text, ""

    def api_options(self) -> Dict[str, Any]:
        """
        返回下拉选项。

        :return: 规则组与媒体库目录选项
        """
        return {
            "success": True,
            "rule_groups": rule_group_options(),
            "libraries": library_directory_options(),
        }

    def api_mkvtoolnix_status(self) -> Dict[str, Any]:
        """
        返回 MKVToolNix 的安装与可用状态。

        :return: 状态信息
        """
        from . import mkvtoolnix

        try:
            # 以当前配置为准，避免改了目录但插件尚未重载时读到旧路径
            mkvtoolnix.set_install_dir(self._mkvtoolnix_dir)
            return {"success": True, **mkvtoolnix.status()}
        except Exception as err:  # noqa: BLE001
            logger.warning(f"重复清理：读取 MKVToolNix 状态失败 {err}")
            return {"success": False, "message": f"读取状态失败：{err}"}

    def api_mkvtoolnix_install(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        安装 MKVToolNix：联网下载官方 AppImage，或解包安装目录里的离线包。

        :param payload: 请求体，可含 mode（auto / online / offline）与 version
        :return: 安装结果
        """
        from . import mkvtoolnix

        data = payload if isinstance(payload, dict) else {}
        mode = str(data.get("mode") or "auto").strip().lower()
        version = str(data.get("version") or "").strip() or None
        # 用户可能在页面上刚填了新目录还没保存/重载，这里以请求体里的目录优先
        mkvtoolnix.set_install_dir(normalize_mkvtoolnix_dir(data.get("directory") or self._mkvtoolnix_dir))
        if mode in {"online", "auto"}:
            result = mkvtoolnix.install_online(version)
            if result.get("success") or mode == "online":
                return result
        return mkvtoolnix.install_offline()

    def api_mkvtoolnix_uninstall(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        卸载 MKVToolNix：删除安装目录里装好的可执行文件与 lib/。

        用户放进安装目录的离线安装包（.appimage / .tar.*）保留 —— 那是重装用的材料。

        :param payload: 可选请求体
        :return: 卸载结果与最新状态
        """
        from . import mkvtoolnix

        try:
            mkvtoolnix.set_install_dir(self._mkvtoolnix_dir)
            result = mkvtoolnix.uninstall()
        except Exception as err:  # noqa: BLE001
            return {"success": False, "message": f"卸载失败：{err}"}
        if result.get("removed"):
            logger.info(f"重复清理：MKVToolNix 已卸载：{'、'.join(result['removed'])}")
        return result

    def api_config(self) -> Dict[str, Any]:
        """
        返回当前插件配置。

        :return: 配置模型
        """
        return {"success": True, "model": self.__current_config(onlyonce=self._onlyonce)}

    def api_save_config(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        保存侧栏页提交的配置。

        :param payload: 配置模型（可只包含部分字段）
        :return: 保存结果
        """
        data = payload if isinstance(payload, dict) else {}
        merged = self.__current_config(onlyonce=self._onlyonce)
        for key in merged:
            if key in data:
                merged[key] = data[key]
        runtime = dict(merged)
        runtime["onlyonce"] = False
        try:
            self.init_plugin(runtime)
            self.update_config(merged)
        except Exception as err:
            logger.error(f"重复清理：保存配置失败 {err}")
            return {"success": False, "message": f"保存配置失败：{err}"}
        logger.info("重复清理：配置已通过侧栏页更新")
        return {"success": True, "message": "设置已保存", "model": merged}

    def api_page_data(self) -> Dict[str, Any]:
        """
        返回侧栏页面所需的数据。

        :return: 页面数据
        """
        report = self.get_data("report") or None
        if report and report.get("items"):
            report = dict(report)
            items = self.__merged_report_items(report.get("items") or [])
            record_map: Dict[str, List[Dict[str, Any]]] = {}
            for row in self.get_data("clean_records") or []:
                if not isinstance(row, dict):
                    continue
                key = self.__clean_key(row.get("rule_group"), row.get("title"))
                record_map.setdefault(key, []).append(dict(row))
            # 没有 clean_records 的旧数据：退回用 cleaned_items 的单条记录
            for row in self.get_data("cleaned_items") or []:
                if not isinstance(row, dict):
                    continue
                key = self.__clean_key(row.get("rule_group"), row.get("title"))
                if key not in record_map:
                    record_map[key] = [dict(row)]
            for key in record_map:
                record_map[key].sort(key=lambda r: str(r.get("time") or ""), reverse=True)
            for item in items:
                if isinstance(item, dict):
                    key = self.__clean_key(item.get("rule_group"), item.get("title"))
                    item["clean_records"] = record_map.get(key) or []
            for item in items:
                if isinstance(item, dict) and not item.get("poster_url"):
                    paths = [e.get("path") for e in (item.get("entries") or []) if isinstance(e, dict)]
                    paths += [v.get("path") for v in (item.get("versions") or []) if isinstance(v, dict)]
                    if not paths:
                        paths = self.__paths_from_labels(
                            [item.get("keep_label"), item.get("drop_label"), item.get("drop_path"), item.get("keep_path")]
                        )
                    poster = self.__poster_url_for(paths)
                    if not poster:
                        name, year = self.__split_title_year(item.get("title"))
                        poster = self.__tmdb_poster_url_for(name, year)
                    item["poster_url"] = poster
            report["items"] = items
        pending_rows = [dict(item) for item in (self.get_data("pending") or [])]
        for item in pending_rows:
            poster = self.__poster_url_for([item.get("keep_path"), item.get("drop_path")])
            if not poster:
                name, year = self.__split_title_year(item.get("title"))
                poster = self.__tmdb_poster_url_for(name, year)
            item["poster_url"] = poster
            # 待清理项状态：pending 正常待清理 / failed 上次清理失败（留在列表里供“只看失败”筛选）
            if str(item.get("clean_state") or "") == "清理失败":
                item["status"] = "failed"
                if not item.get("status_text"):
                    item["status_text"] = "清理失败：未能删除目标文件，请查看插件日志"
            else:
                item["status"] = "pending"
        review_rows = self.__review_items(report)
        for item in review_rows:
            paths = [v.get("path") for v in (item.get("versions") or []) if isinstance(v, dict)]
            poster = self.__poster_url_for(paths)
            if not poster:
                name, year = self.__split_title_year(item.get("title"))
                poster = self.__tmdb_poster_url_for(name, year)
            item["poster_url"] = poster
        extra_rows = self.__review_extras(report)
        for item in extra_rows:
            paths = [v.get("path") for v in (item.get("versions") or []) if isinstance(v, dict)]
            poster = self.__poster_url_for(paths)
            if not poster:
                name, year = self.__split_title_year(item.get("title"))
                poster = self.__tmdb_poster_url_for(name, year)
            item["poster_url"] = poster
        return {
            "success": True,
            "report": report,
            "pending": pending_rows,
            "review": review_rows,
            # 由待清理项目转入待人工对比的记录（缺失时为空列表）
            "review_extra": extra_rows,
            "history": list(self.get_data("history") or []),
            "clean_history": list(self.get_data("clean_history") or []),
            "cleaned_items": list(self.get_data("cleaned_items") or []),
            "mapping_count": len([row for row in self._mappings if row.get("enabled", True)]),
            "clean_mode": self._clean_mode,
            "show_sidebar_nav": self._show_sidebar_nav,
            "realtime": self._realtime,
            "monitor": {
                **{key: value for key, value in (self._monitor or {}).items() if key != "current"},
                "running": bool((self._monitor or {}).get("running")),
                "thread_alive": bool(self._monitor_thread is not None and self._monitor_thread.is_alive()),
            },
            "progress": self.__progress_payload(),
        }

    def __merged_report_items(self, items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        规整检查明细：去掉重复的转换条目、补上清理情况，并保证待清理页转入的对比项始终可见。

        :param items: 报告原始明细
        :return: 页面最终使用的明细
        """
        # 历史报告里可能同时存在旧的普通行与转换行，转换行优先，同一标题只保留一条
        converted_titles = {
            str(item.get("title") or "")
            for item in items
            if isinstance(item, dict) and item.get("converted") and item.get("review")
        }
        picked: List[Dict[str, Any]] = []
        seen_converted: set[str] = set()
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "")
            if item.get("converted"):
                if title in seen_converted:
                    continue
                seen_converted.add(title)
                if item.get("review"):
                    picked.append(item)
                else:
                    picked.append(dict(item, review=dict(item, converted=True), status="skip"))
                continue
            if title and title in converted_titles:
                continue
            picked.append(item)
        rows = self.__with_clean_state(picked)
        known_titles = {
            str(item.get("title") or "") for item in rows
            if str(item.get("status") or "") == "skip"
        }
        for extra in self.get_data("review_extra") or []:
            title = str(extra.get("title") or "")
            if not title or title in known_titles:
                continue
            merged = self.__extra_report_items([extra])[0]
            merged.setdefault("status", "skip")
            merged["clean_state"] = "未清理"
            rows.append(merged)
            known_titles.add(title)
        return rows

    def __progress_payload(self) -> Dict[str, Any]:
        """
        返回扫描进度载荷，供侧栏页展示进度条。

        :return: 进度信息
        """
        data = dict(self._progress or {})
        running = bool(data.get("running")) or self._running
        total = int(data.get("total") or 0)
        done = int(data.get("done") or 0)
        percent = 0
        if total > 0:
            percent = min(100, int(done * 100 / total))
        elif running:
            percent = 0
        if running and total == 0:
            percent = 5
        if not running and total > 0:
            percent = 100
        return {
            "running": running,
            "total": total,
            "done": done,
            "percent": percent,
            "rules": int(data.get("rules") or 0),
            "current": str(data.get("current") or ""),
            "started_at": data.get("started_at"),
            "finished_at": data.get("finished_at"),
            "error": data.get("error"),
        }

    def api_rescan(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        提交一次扫描任务。

        :param payload: 请求体（未使用）
        :return: 提交结果
        """
        if not self._enabled:
            return {"success": False, "message": "插件未启用，请先在设置中启用"}
        if self._running:
            return {"success": False, "message": "上一次扫描尚未结束"}
        add_plugin_once_job(
            plugin_id=self.__class__.__name__,
            job_id=ONCE_JOB_ID,
            func=self.run_scan,
            name="电影重复版本清理",
            delay_seconds=1,
        )
        return {"success": True, "message": "已提交扫描任务，稍后在详情页查看结果"}

    def api_clean(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        手动清理待清理项。

        :param payload: 可含 ids 指定项目标识；省略时清理全部待清理项
        :return: 处理结果
        """
        payload = payload or {}
        requested = payload.get("ids")
        selected = {str(item) for item in requested} if isinstance(requested, list) else None
        pending: List[Dict[str, Any]] = list(self.get_data("pending") or [])
        if not pending:
            return {"success": False, "message": "没有待清理项目"}

        deleted: List[str] = []
        failed: List[str] = []
        handled_items: List[Dict[str, Any]] = []
        failed_rows: List[Dict[str, Any]] = []
        remaining: List[Dict[str, Any]] = []
        for item in pending:
            item_id = str(item.get("id") or "")
            if selected is not None and item_id not in selected:
                remaining.append(item)
                continue
            if self.__apply_pending(item):
                deleted.append(item_id)
                handled_items.append(item)
                self._record_cache.pop(item_id, None)
            else:
                failed.append(item_id)
                failed_rows.append(item)
                failed_item = dict(item)
                failed_item["clean_state"] = "清理失败"
                failed_item["status"] = "failed"
                failed_item["status_text"] = "清理失败：未能删除目标文件，请查看插件日志"
                remaining.append(failed_item)

        self.save_data("pending", keep_tail(remaining, PENDING_LIMIT))
        if deleted:
            cleaned_rows = [item for item in pending if str(item.get("id") or "") in set(deleted)]
            history: List[Dict[str, Any]] = list(self.get_data("clean_history") or [])
            history.insert(0, {
                "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "ids": deleted,
                "count": len(deleted),
                "items": [
                    {
                        "title": item.get("title"),
                        "rule_group": item.get("rule_group"),
                        "drop_path": item.get("drop_path"),
                        "drop_targets": item.get("drop_targets") or [],
                    }
                    for item in cleaned_rows
                ],
            })
            self.save_data("clean_history", keep_head(history, CLEAN_HISTORY_LIMIT))
            self.__mark_cleaned(cleaned_rows)
            self.__refresh_report_clean_state()
            report = self.get_data("report") or {}
            if report:
                report["handled_count"] = int(report.get("handled_count") or 0) + len(deleted)
                self.save_data("report", report)
        if deleted:
            # 已有的手动对比记录（先前转入过的影片）补挂到报告里，避免重载或历史报告丢失入口
            self.__attach_review_extras()
        message = f"已清理 {len(deleted)} 项" + (f"，失败 {len(failed)} 项" if failed else "")
        if self._notify and (handled_items or failed_rows):
            self.__notify_manual_clean(handled_items, failed_rows)
        return {
            "success": bool(deleted) or not failed,
            "message": message,
            "deleted": deleted,
            "failed": failed,
            "remaining": len(remaining),
        }

    def api_drop_pending(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        仅移除待清理记录，不删除任何文件。

        用于清理无效记录（例如已失效的转封装中间文件、残缺原盘目录），
        与 /clean 的区别是这里绝不触碰磁盘文件。

        :param payload: 可含 ids 指定记录标识；omitted 表示按 stale 规则自动挑选
        :return: 处理结果
        """
        payload = payload or {}
        pending: List[Dict[str, Any]] = list(self.get_data("pending") or [])
        if not pending:
            return {"success": False, "message": "没有待清理记录"}

        requested = payload.get("ids")
        selected = {str(item) for item in requested} if isinstance(requested, list) else None
        # 未指定 ids 时按“记录已失效”自动挑选，避免误删仍然有效的待清理项
        auto_stale = selected is None

        dropped: List[Dict[str, Any]] = []
        remaining: List[Dict[str, Any]] = []
        for item in pending:
            item_id = str(item.get("id") or "")
            if selected is not None:
                if item_id in selected:
                    dropped.append(item)
                else:
                    remaining.append(item)
                continue
            if self.__pending_is_stale(item):
                dropped.append(item)
            else:
                remaining.append(item)

        if not dropped:
            return {"success": False, "message": "没有符合条件的待清理记录", "remaining": len(pending)}

        self.save_data("pending", keep_tail(remaining, PENDING_LIMIT))
        for item in dropped:
            self._record_cache.pop(str(item.get("id") or ""), None)
        titles = [str(item.get("title") or item.get("id") or "") for item in dropped]
        logger.info(f"重复清理：移除 {len(dropped)} 条无效待清理记录：{'、'.join(titles[:10])}")
        return {
            "success": True,
            "message": f"已移除 {len(dropped)} 条待清理记录（未删除任何文件）",
            "dropped": titles,
            "remaining": len(remaining),
        }

    def api_review_choose(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        在“待人工对比”中指定保留版本，其余版本转为待清理项。

        本接口只生成待清理记录，不删除任何文件；真正删除仍需在“待清理”页确认。
        条目可能来自扫描报告的跳过项，也可能来自待清理页“对比”按钮转来的条目。

        :param payload: 含 title（影片标题）与 keep_path（保留版本路径）
        :return: 处理结果
        """
        payload = payload or {}
        title = str(payload.get("title") or "").strip()
        keep_path = str(payload.get("keep_path") or "").strip()
        if not title or not keep_path:
            return {"success": False, "message": "缺少影片标题或保留版本路径"}
        review = None
        converted: Optional[Dict[str, Any]] = None
        for item in self.get_data("review_extra") or []:
            if str(item.get("title") or "") != title:
                continue
            if any(str(version.get("path") or "") == keep_path for version in item.get("versions") or []):
                review = item
                converted = item
                break
        if review is None:
            report = self.get_data("report") or {}
            row = self.__find_report_row(report, title)
            review = (row or {}).get("review") or {}
        versions = [str(item.get("path") or "") for item in (review.get("versions") or [])]
        versions = [item for item in versions if item and item != keep_path]
        if not versions:
            return {"success": False, "message": "没有找到可转为待清理的其他版本"}
        keep_entry: Optional[LibraryEntry] = None
        for entry in (converted or {}).get("keep_entries") or []:
            if str(entry.get("path") or "") == keep_path:
                keep_entry = self.__entry_from_entries(entry)
        item_base = converted or {"title": title, "rule_group": (review or {}).get("rule_group"),
                                 "directory": (review or {}).get("directory")}
        winner_entry = keep_entry or self.__entry_from_item(item_base, keep_path, None)
        if winner_entry is None:
            return {"success": False, "message": "保留版本的路径无效"}
        keep_kind = str((keep_entry.kind if keep_entry is not None else "") or "")
        for version in review.get("versions") or []:
            if not keep_kind and str(version.get("path") or "") == keep_path:
                keep_kind = str(version.get("kind") or "")
        if keep_kind:
            winner_entry.kind = keep_kind
            winner_entry.disc_paths = (
                LibraryScanner.disc_structure_paths(winner_entry.path, winner_entry.title)
                if keep_kind == "bluray" else []
            )

        pending: List[Dict[str, Any]] = list(self.get_data("pending") or [])
        existing = {str(item.get("id") or "") for item in pending}
        boundary = Path(str(winner_entry.path))
        boundary = boundary if boundary.is_dir() else boundary.parent
        loser_entries: Dict[str, LibraryEntry] = {}
        for entry in (converted or {}).get("loser_entries") or []:
            rebuilt = self.__entry_from_entries(entry)
            if rebuilt is not None:
                loser_entries[str(entry.get("path") or "")] = rebuilt
        add_versions = []
        for version_path in versions:
            version = next(
                (item for item in review.get("versions") or [] if str(item.get("path") or "") == version_path),
                {},
            )
            entry = loser_entries.get(version_path) or self.__entry_from_item(
                item_base, version_path, version.get("kind")
            )
            if entry is None:
                continue
            add_versions.append(version)
            item_id = self.__item_id(entry)
            if item_id in existing:
                continue
            self._record_cache[item_id] = {"loser": entry, "winner": winner_entry}
            pending.append({
                "id": item_id,
                "title": title,
                "rule_group": item_base.get("rule_group") or (review or {}).get("rule_group"),
                "directory": item_base.get("directory") or (review or {}).get("directory"),
                "keep_label": f"{winner_entry.label}｜{winner_entry.path}",
                "drop_label": f"{entry.label}｜{entry.path}",
                "reason": f"人工对比后保留 {winner_entry.label}",
                "drop_path": str(entry.path),
                "drop_kind": entry.kind,
                "drop_targets": [str(item) for item in entry.cleanup_paths()],
                "keep_path": str(winner_entry.path),
                "keep_kind": winner_entry.kind,
                "boundary": str(boundary),
                "source": (converted or {}).get("source") or "人工对比",
                "manual": True,
                "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })
            existing.add(item_id)
        self.save_data("pending", keep_tail(pending, PENDING_LIMIT))
        if converted is not None:
            rest = [
                item for item in (self.get_data("review_extra") or [])
                if str(item.get("title") or "") != title
            ]
            self.save_data("review_extra", keep_tail(rest, CONVERT_LIMIT))
        message = (
            f"已保留 {winner_entry.label}，其余 {len(add_versions)} 个版本已转入待清理"
            if add_versions else "没有可转入待清理的版本"
        )
        logger.info(f"重复清理：人工对比 {title} 保留 {winner_entry.path}，待清理 {len(add_versions)} 项")
        return {
            "success": bool(add_versions),
            "message": message,
            "keep_path": str(winner_entry.path),
            "moved": len(add_versions),
        }

    def api_review_convert(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        把待清理项目转入“待人工对比”，由人工选择要保留的文件。

        系统自动判定的保留/删除结论会被撤回：待清理记录被改写为对比记录，
        对应影片的各版本连同探测信息一起进入待人工对比。本接口不删除任何文件，
        也不修改检查报告；重新扫描后生成的新待清理项仍需再次对比才会计入。

        :param payload: 含 title（单个影片标题）或 items（[{title, id}] 列表）
        :return: 处理结果
        """
        payload = payload or {}
        requests: List[Tuple[str, str]] = []
        raw_items = payload.get("items")
        if isinstance(raw_items, list):
            for row in raw_items:
                if isinstance(row, dict):
                    requests.append((str(row.get("title") or "").strip(), str(row.get("id") or "").strip()))
        if not requests:
            requests.append((str(payload.get("title") or "").strip(), str(payload.get("id") or "").strip()))
        requests = [(title, item_id) for title, item_id in requests if title or item_id]
        if not requests:
            return {"success": False, "message": "缺少要对比的影片"}

        pending: List[Dict[str, Any]] = list(self.get_data("pending") or [])
        report = self.get_data("report") or {}
        extra: List[Dict[str, Any]] = list(self.get_data("review_extra") or [])

        converted: List[str] = []
        already: List[str] = []
        missing: List[str] = []
        for title, item_id in requests:
            targets = [
                item for item in pending
                if (title and str(item.get("title") or "") == title)
                or (item_id and str(item.get("id") or "") == item_id)
            ]
            if not targets:
                missing.append(title or item_id)
                continue
            # 同一次请求里可能重复带入同一影片的多条记录，只在首个标题上构建对比项
            first = targets[0]
            real_title = str(first.get("title") or title)
            if any(str(item.get("title") or "") == real_title for item in extra):
                already.append(real_title)
                pending = [item for item in pending if item not in targets]
                continue
            row = self.__find_report_row(report, real_title) or {
                "title": real_title,
                "rule_group": first.get("rule_group"),
                "directory": first.get("directory"),
                "source": first.get("source"),
            }
            row.pop("review", None)
            entries, labels, sources = self.__convert_entries(row, targets)
            if not entries:
                missing.append(real_title)
                continue
            item = self.__review_item(row, entries)
            if labels:
                item["labels"] = labels
            if sources:
                item["sources"] = sources
            # __review_item 依赖报告里的 scores，报告缺失时这里按规则组重新打分
            try:
                evaluator = self.__evaluator(str(row.get("rule_group") or ""))
                item["versions"] = self.__score_summary(evaluator, entries)
            except Exception as err:  # noqa: BLE001
                logger.debug(f"重复清理：对比条目规格汇总失败 {err}")
            item["status_text"] = "由待清理转入：自动判定被撤回，请手动选择要保留的文件"
            item["converted"] = True
            item["keep_entries"] = [entry.to_dict() for entry in entries]
            item["loser_entries"] = [entry.to_dict() for entry in entries]
            extra = [row for row in extra if str(row.get("title") or "") != real_title]
            extra.append(item)
            converted.append(real_title)
            pending = [item_row for item_row in pending if item_row not in targets]

        if converted:
            self.save_data("review_extra", keep_tail(extra, CONVERT_LIMIT))
        self.save_data("pending", keep_tail(pending, PENDING_LIMIT))
        if converted:
            if not report:
                report = {
                    "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "items": [],
                }
            # 把对比项挂到当前报告的跳过状态明细里，待人工对比刷新后立刻可见
            # （下次扫描前记录由 review_extra 保存；重新扫描时会自动并入报告）
            report = dict(report)
            items = [
                item for item in (report.get("items") or [])
                if not (isinstance(item, dict) and item.get("converted"))
            ]
            for row in extra:
                title = str(row.get("title") or "")
                base = self.__find_report_row({"items": items}, title) or {"title": title}
                merged = {
                    key: value for key, value in base.items()
                    if key not in {"review", "entries", "scores", "decision"}
                }
                merged["title"] = title
                merged["status"] = "skip"
                merged["converted"] = True
                merged["status_text"] = row.get("status_text")
                merged["review"] = dict(row, converted=True)
                merged["entries"] = list(row.get("keep_entries") or base.get("entries") or [])
                scores = [
                    {key: value for key, value in version.items()
                     if key in {"kind", "path", "priority", "note", "resolutions", "sources",
                                "vcodecs", "hdr", "record_priority", "record_texts", "unknown_levels"}}
                    for version in row.get("versions") or []
                ]
                if scores:
                    merged["scores"] = scores
                items = [
                    item for item in items
                    if not (isinstance(item, dict) and str(item.get("title") or "") == title)
                ]
                items.append(merged)
            report["items"] = items
            self.save_data("report", report)
        if converted:
            logger.info(
                f"重复清理：{len(converted)} 部影片由待清理转入待人工对比："
                f"{'、'.join(converted[:10])}"
            )
        parts: List[str] = []
        if converted:
            parts.append(f"已将 {len(converted)} 部影片转入待人工对比")
        if already:
            parts.append(f"{len(already)} 部已在待人工对比中")
        if missing:
            parts.append(f"{len(missing)} 部未找到对应版本")
        return {
            "success": bool(converted),
            "message": "，".join(parts) + "，请到待人工对比页选择要保留的文件" if converted else "，".join(parts),
            "converted": converted,
            "already": already,
            "missing": missing,
            "remaining": len(pending),
        }

    def __convert_entries(
        self, row: Dict[str, Any], targets: Sequence[Dict[str, Any]],
    ) -> Tuple[List[LibraryEntry], Dict[str, str], Dict[str, str]]:
        """
        为“对比”操作收集影片的全部版本条目。

        优先使用检查报告里保存的版本条目（含探测与探测缓存），并把待清理项自身的
        保留/删除版本合并进来；报告缺失时退回按待清理记录重建条目。

        :param row: 检查报告条目
        :param targets: 该影片对应的待清理记录
        :return: (版本条目列表, 路径->展示标签, 路径->来源说明)
        """
        # 报告条目带原始体积与数据源标识；待清理记录只补缺，避免覆盖成实时体积
        candidates: List[Dict[str, Any]] = [dict(item) for item in (row.get("entries") or [])]
        known = {str(item.get("path") or "") for item in candidates}
        for target in targets:
            for path, kind in ((target.get("keep_path"), target.get("keep_kind")),
                               (target.get("drop_path"), target.get("drop_kind"))):
                path_text = str(path or "").strip()
                if path_text and path_text not in known:
                    candidates.append({"path": path_text, "kind": kind})
                    known.add(path_text)

        entries: List[LibraryEntry] = []
        by_path: Dict[str, LibraryEntry] = {}
        for candidate in candidates:
            path = str(candidate.get("path") or "").strip()
            if not path or path in by_path:
                continue
            entry = self.__entry_from_entries(candidate)
            if entry is None:
                continue
            by_path[path] = entry
            entries.append(entry)
        if not entries:
            return [], {}, {}

        title = str(row.get("title") or "")
        normalized = LibraryScanner.normalize_title(title.split("(")[0].strip() or title)
        same_title = [entry for entry in entries if entry.identity_key == normalized]
        if len(same_title) >= 2:
            entries = same_title

        # 用探测缓存补全技术信息，页面上的音轨/字幕/HDR 才有据可依
        try:
            self.__enrich_with_probe(entries)
        except Exception as err:  # noqa: BLE001
            logger.debug(f"重复清理：对比前补全探测信息失败 {err}")

        # 报告缺失时，用待清理记录里的来源补一份说明，避免对比页显示空来源
        sources: Dict[str, str] = {}
        for entry in entries:
            if entry.record_origin:
                continue
            path = str(entry.path)
            for item in targets:
                if path in {str(item.get("keep_path") or ""), str(item.get("drop_path") or "")}:
                    source = str(item.get("source") or "")
                    if source:
                        sources[path] = source
                    break
        return entries, {}, sources

    @staticmethod
    def __entry_from_entries(data: Dict[str, Any]) -> Optional[LibraryEntry]:
        """
        按检查报告中保存的条目字典重建版本条目。

        :param data: 条目字典（LibraryEntry.to_dict 产物）
        :return: 版本条目；路径无效时返回 None
        """
        path = Path(str((data or {}).get("path") or ""))
        if not str(path) or not path.exists():
            return None
        kind = str((data or {}).get("kind") or "file")
        title = str((data or {}).get("title") or "")
        year = (data or {}).get("year")
        try:
            size = path.stat().st_size if path.is_file() else None
        except OSError:
            size = None
        entry = LibraryEntry(
            path=path,
            kind=kind,
            size=size,
            signature=str((data or {}).get("signature") or ""),
            meta=None,
            title=title,
            year=year,
            version_label="",
            part=None,
            folder=path.parent if path.is_file() else path,
            media_source=(data or {}).get("media_source"),
            media_id=(data or {}).get("media_id"),
        )
        if kind == "bluray":
            entry.disc_paths = LibraryScanner.disc_structure_paths(entry.path, entry.title)
            try:
                entry.keep_paths = LibraryScanner().keep_paths(entry.path)
            except Exception as err:  # noqa: BLE001
                logger.debug(f"重复清理：重建原盘保留路径失败 {err}")
        return entry

    def api_review_skip(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        跳过某部电影的重复对比：不再出现在待人工对比与待清理中，后续扫描也跳过。

        :param payload: 含 title（影片标题）
        :return: 处理结果
        """
        payload = payload or {}
        title = str(payload.get("title") or "").strip()
        if not title:
            return {"success": False, "message": "缺少影片标题"}
        skips: List[str] = [str(item) for item in (self.get_data("review_skips") or []) if str(item).strip()]
        if title not in skips:
            skips.insert(0, title)
        self.save_data("review_skips", keep_head(skips, SKIP_LIMIT))
        # 同时移除该影片已存在的待清理记录（只移除记录，不删除文件）
        pending: List[Dict[str, Any]] = list(self.get_data("pending") or [])
        kept = [item for item in pending if str(item.get("title") or "") != title]
        removed = len(pending) - len(kept)
        if removed:
            self.save_data("pending", kept)
        logger.info(f"重复清理：已跳过 {title}，后续扫描不再提示")
        return {
            "success": True,
            "message": f"已跳过《{title}》，后续扫描不再提示" + (f"，同时移除 {removed} 条待清理记录" if removed else ""),
            "removed_pending": removed,
        }

    @staticmethod
    def __group_title(entry: Any) -> str:
        """
        生成与报告条目一致的影片标题（“标题 (年份)”）。

        :param entry: 版本条目
        :return: 标题文本
        """
        title = str(getattr(entry, "title", "") or "").strip()
        year = str(getattr(entry, "year", "") or "").strip()
        return f"{title} ({year})" if title and year else title

    @staticmethod
    def __find_report_row(report: Dict[str, Any], title: str) -> Optional[Dict[str, Any]]:
        """
        在检查报告中按标题定位条目。

        :param report: 检查报告
        :param title: 影片标题（带年份）
        :return: 报告条目；未找到时返回 None
        """
        for item in (report or {}).get("items") or []:
            if str(item.get("title") or "") == title:
                return item
        # 标题可能带年份差异，退化比较去空白的标题主体
        target = title.split("(")[0].strip()
        for item in (report or {}).get("items") or []:
            if str(item.get("title") or "").split("(")[0].strip() == target:
                return item
        return None

    def __pending_is_stale(self, item: Dict[str, Any]) -> bool:
        """
        判断待清理记录是否已失效。

        失效条件：保留项或淘汰项指向的文件/目录都已不存在，
        或命中其他进程写入中的临时文件。

        :param item: 待清理记录
        :return: 已失效返回 True
        """
        keep_path = str(item.get("keep_path") or "")
        drop_path = str(item.get("drop_path") or "")
        keep_missing = not keep_path or not Path(keep_path).exists()
        drop_missing = not drop_path or not Path(drop_path).exists()
        if keep_missing and drop_missing:
            return True
        # 保留项是转封装中间文件，说明这是写入过程中的无效记录
        if keep_path and LibraryScanner.is_temp_video(Path(keep_path).name):
            return True
        return False

    def get_service(self) -> List[Dict[str, Any]]:
        """
        注册定期检查服务。

        :return: 调度服务列表
        """
        services: List[Dict[str, Any]] = []
        if not self._enabled or not self._cron:
            return services
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.error(f"重复清理：cron 表达式无效 {self._cron}，{err}")
            return services
        services.append({
            "id": "MovieDuplicateLimiter",
            "name": "电影重复版本检查",
            "trigger": trigger,
            "func": self.run_scan,
            "kwargs": {},
        })
        return services

    @staticmethod
    def get_render_mode() -> Tuple[str, Optional[str]]:
        """
        声明使用 Vue 联邦组件渲染配置页与侧栏页面。

        :return: 渲染模式与产物目录
        """
        return "vue", "dist/assets"

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        """
        Vue 渲染模式下的默认配置模型。

        :return: 空表单与默认配置
        """
        return [], self.__current_config(onlyonce=self._onlyonce)

    def get_page(self) -> Optional[List[dict]]:
        """
        Vue 渲染模式下详情页由远程组件渲染。

        :return: 空页面结构
        """
        return []

    def get_sidebar_nav(self) -> List[Dict[str, Any]]:
        """
        在侧栏“整理”分组下声明插件入口。

        :return: 侧栏入口列表
        """
        if not self.get_state() or not self._show_sidebar_nav:
            return []
        return [{
            "nav_key": "main",
            "title": self.plugin_name,
            "icon": "mdi-filter-remove-outline",
            "section": "organize",
            "permission": "manage",
            "order": 30,
        }]

    def stop_service(self) -> None:
        """
        停止插件服务并释放资源。
        """
        self.__stop_monitor()
        try:
            remove_plugin_once_job(
                plugin_id=self.__class__.__name__,
                job_id=ONCE_JOB_ID,
            )
        except Exception:
            pass
        if self._event is not None:
            self._event.set()
        self._event = None
        self._running = False

    @eventmanager.register(EventType.TransferComplete)
    def listen_transfer_complete(self, event: Any) -> None:
        """
        监听到库事件，把整理完成的电影目录加入实时监控复查队列。

        :param event: 整理完成事件
        """
        if not self._enabled or not self._realtime:
            return
        try:
            event_data = getattr(event, "event_data", None) or {}
            if not isinstance(event_data, dict):
                return
            transferinfo = event_data.get("transferinfo")
            if transferinfo is not None and not bool(getattr(transferinfo, "success", True)):
                return
            added = self.__queue_transfer_targets(transferinfo)
            if added:
                logger.info(f"重复清理：实时监控已排队 {added} 个入库目录")
        except Exception as err:
            logger.warning(f"重复清理：处理整理完成事件失败 {err}")

    def run_scan(self) -> None:
        """
        执行一次媒体库扫描与清理，并保存检查结果。
        """
        if self._running:
            logger.warning("重复清理：上一次任务尚未结束，跳过本次执行")
            return
        self._running = True
        self._event = Event()
        self._progress = {
            "running": True,
            "total": 0,
            "done": 0,
            "rules": 0,
            "current": "",
            "started_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "finished_at": None,
        }
        try:
            self.__scan()
        except Exception as err:
            logger.error(f"电影重复版本清理执行出错：{err}", exc_info=True)
            self._progress["error"] = str(err)[:200]
        finally:
            self._running = False
            self._progress["running"] = False
            self._progress["finished_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def __scan(self) -> None:
        """
        按映射组扫描媒体库、比对版本优先级、执行清理并生成报告。
        """
        mappings = [row for row in self._mappings if row.get("enabled", True)]
        if not mappings:
            logger.warning("重复清理：未配置生效的映射组，请先在插件设置中添加")
            return
        scanner = LibraryScanner(self._exclude_paths)
        self._progress["rules"] = len(mappings)

        all_items: List[Dict[str, Any]] = []
        pending: List[Dict[str, Any]] = []
        # 用户在“待人工对比”中跳过的影片，后续扫描直接忽略
        skip_titles = {str(item).strip() for item in (self.get_data("review_skips") or []) if str(item).strip()}
        # 原盘转封装插件生成的成品文件：不参与重复比对（开关关闭时为空）
        remux_outputs = external_records.remux_output_files(self) if self._read_remux_records else {}
        handled = 0
        checked_total = 0
        # 本次自动删除的冗余 NFO 数量
        orphan_nfo = 0
        dirs: List[Path] = []
        errors: List[str] = []

        for row in mappings:
            group = str(row.get("rule_group") or "")
            root = resolve_scan_root(
                str(row.get("media_directory") or ""), row.get("library_path")
            )
            if root is None:
                message = f"映射组 {group} ↔ {row.get('media_directory')} 的媒体库目录不可用"
                logger.warning(f"重复清理：{message}")
                errors.append(message)
                continue
            dirs.append(root)
            evaluator = self.__evaluator(group)
            if evaluator.error():
                message = f"规则组 {group} 不可用：{evaluator.error()}"
                logger.warning(f"重复清理：{message}")
                errors.append(message)
                continue

            entries: List[LibraryEntry] = []
            checked = 0
            movie_dirs = self.__movie_dirs(root, True)
            self._progress["total"] = int(self._progress.get("total") or 0) + len(movie_dirs)
            self._progress["current"] = f"{group} ↔ {row.get('media_directory')}"
            for movie_dir in movie_dirs:
                if self._event is not None and self._event.is_set():
                    break
                if scanner.ignore_name(movie_dir.name):
                    continue
                items = scanner.scan_movie_dir(movie_dir)
                checked += 1
                if remux_outputs:
                    # 转封装插件生成的成品不参与重复比对：它与原盘规格同源，
                    # 原盘的去留由转封装插件负责，本插件不应抢先判重或清理
                    items = self.__drop_remux_outputs(items, remux_outputs)
                if self._clean_orphan_nfo:
                    removed = self.__clean_orphan_nfo(movie_dir)
                    if removed:
                        orphan_nfo += removed
                self._progress["done"] = int(self._progress.get("done") or 0) + 1
                # 任意载体组合都可能成为重复版本（原盘/ISO/多个单文件），只要存在两个以上版本就参与比对
                if len(items) >= 2:
                    entries.extend(items)
            checked_total += checked

            dup_dirs = len({entry.folder for entry in entries})
            logger.info(
                f"重复清理：{group} ↔ {row.get('media_directory')}（{root}）"
                f"检查 {checked} 个电影目录，{dup_dirs} 个版本目录同时存在原盘（含 ISO）与单文件"
            )
            if not entries:
                continue

            resolver = RecordResolver(entries)
            self.__attach_records(entries, resolver)
            groups: Dict[Tuple[str, str, str], List[LibraryEntry]] = {}
            for entry in entries:
                if not entry.identity_key:
                    continue
                key = (entry.identity_key, entry.year or "", entry.version_label_safe)
                groups.setdefault(key, []).append(entry)

            for items in groups.values():
                if self._event is not None and self._event.is_set():
                    break
                if len(items) < 2:
                    continue
                head = items[0]
                # 用户已跳过对比的影片：整条不再计入重复
                if skip_titles and self.__group_title(head) in skip_titles:
                    continue
                row_report: Dict[str, Any] = {
                    "title": f"{head.title} ({head.year})" if head.year else head.title,
                    "rule_group": group,
                    "directory": str(row.get("media_directory") or ""),
                    "source": "、".join(sorted({i.record_origin for i in items if i.record_origin}))
                              or "文件特征估算",
                    "entries": [entry.to_dict() for entry in items],
                }
                decision: Decision = evaluator.decide(items)
                row_report["decision"] = decision.to_dict()
                row_report["scores"] = self.__score_summary(evaluator, items)
                if decision.kind == "skip":
                    row_report["review"] = self.__review_item(row_report, items)

                if decision.kind != "delete" or decision.winner is None or decision.loser is None:
                    row_report["status"] = decision.kind
                    row_report["status_text"] = decision.reason
                    all_items.append(row_report)
                    continue

                winner: Any = decision.winner
                losers: List[Any] = list(decision.losers or [decision.loser])
                row_report["keep_label"] = f"{winner.entry.label}｜{winner.entry.path}"
                row_report["drop_label"] = "；".join(
                    f"{loser.entry.label}｜{loser.entry.path}"
                    f"（删除 {loser.entry.cleanup_label()}）"
                    for loser in losers
                )
                if self._clean_mode == CLEAN_MODE_MANUAL:
                    for loser in losers:
                        pending.append(self.__pending_item(row_report, winner, loser, root))
                    row_report["status"] = "pending"
                    row_report["status_text"] = f"待手动清理：{decision.reason}"
                    all_items.append(row_report)
                    continue

                # 有版本缺记录时结论只是推定，不自动删除，留给人工在待清理里确认
                if getattr(decision, "inferred", False):
                    for loser in losers:
                        pending.append(self.__pending_item(row_report, winner, loser, root))
                    row_report["status"] = "pending"
                    row_report["status_text"] = f"待人工确认：{decision.reason}"
                    all_items.append(row_report)
                    continue

                # 淘汰多个版本时逐个删除，任一失败都记为失败
                failed = False
                for loser in losers:
                    if not self.__delete_loser(winner, loser, [root], group):
                        failed = True
                if failed:
                    row_report["status"] = "failed"
                    row_report["status_text"] = "删除失败，请查看日志"
                    all_items.append(row_report)
                    continue
                handled += 1
                row_report["status"] = "done"
                row_report["status_text"] = decision.reason
                logger.info(
                    f"重复清理：{row_report['title']} 保留 {winner.entry.label}"
                    f"（{winner.entry.path}），删除 "
                    + "、".join(f"{loser.entry.label}（{loser.entry.path}）" for loser in losers)
                )
                all_items.append(row_report)

        report = self.__build_report(
            all_items, handled, dirs=dirs, checked_count=checked_total,
            errors=errors, mapping_count=len(mappings),
        )
        report["orphan_nfo_count"] = orphan_nfo
        # 待清理页“对比”转来的记录随本次报告一起出现在待人工对比中，清理完成或跳过前持续保留
        extras: List[Dict[str, Any]] = []
        # 本次扫描里仍然存在重复的影片标题（含跳过对比的），用于判断转入的对比项是否还有必要保留
        duplicate_titles = {str(item.get("title") or "") for item in all_items}
        for extra in self.get_data("review_extra") or []:
            extra_title = str(extra.get("title") or "")
            if not extra_title:
                continue
            if extra_title not in duplicate_titles:
                # 目录里已经不再有重复版本（例如原盘已清理），移除这条对比记录
                logger.info(f"重复清理：{extra_title} 已不再有重复版本，移除待人工对比记录")
                continue
            extras.append(extra)
        while CONVERT_LIMIT is not None and len(extras) > CONVERT_LIMIT:
            dropped = extras.pop(0)
            logger.info(
                f"重复清理：待人工对比记录超过 {CONVERT_LIMIT} 条，移除最早的 {dropped.get('title')}"
            )
        if extras:
            report["items"] = list(report.get("items") or []) + self.__extra_report_items(extras)
        self.save_data("review_extra", keep_tail(extras, CONVERT_LIMIT))
        if self._clean_mode == CLEAN_MODE_MANUAL:
            self.save_data("pending", keep_tail(pending, PENDING_LIMIT))
        else:
            self.save_data("pending", [])
        self.__save_report(report)
        if self._notify:
            final_report = self.get_data("report") or report
            duplicates = self.__notify_duplicates(final_report)
            self.__notify_scan(duplicates, final_report, errors)
            if self._clean_mode == CLEAN_MODE_AUTO:
                self.__notify_auto_clean(duplicates)

        # 扫描最后整理待清理记录：把已不再重复的条目（空原盘、转封装中间文件、已失效路径）移出，
        # 避免页面和下次清理继续显示已失效的结论
        self.__prune_pending(keep_ids={str(item.get("id")) for item in pending})

    def __prune_pending(self, keep_ids: set[str]) -> int:
        """
        清理待清理记录中已失效的条目。

        判定条件：本轮扫描已不再产生该条目；或条目指向的文件/目录/原盘结构已不存在；
        或旧记录指向转封装中间文件（`.<片名>.remuxing.mkv`）。

        :param keep_ids: 本轮扫描产出的待清理项标识集合
        :return: 被移出的条目数量
        """
        pending: List[Dict[str, Any]] = list(self.get_data("pending") or [])
        if not pending:
            return 0
        kept: List[Dict[str, Any]] = []
        dropped: List[Dict[str, Any]] = []
        for item in pending:
            drop_path = str(item.get("drop_path") or "").strip()
            targets = [str(target) for target in (item.get("drop_targets") or []) if str(target).strip()]
            stale = str(item.get("id")) not in keep_ids
            if not stale and drop_path:
                if LibraryScanner.is_remuxing_file(Path(drop_path).name):
                    stale = True
                elif not Path(drop_path).exists():
                    stale = True
                elif targets and not any(Path(target).exists() for target in targets):
                    stale = True
            if stale:
                dropped.append(item)
            else:
                kept.append(item)
        if not dropped:
            return 0
        self.save_data("pending", kept)
        logger.info(
            "重复清理：已移除 %d 条失效的待清理记录（%s）",
            len(dropped),
            "、".join(str(item.get("title") or "") for item in dropped[:5]),
        )
        return len(dropped)

    def __evaluator(self, group: str) -> PriorityEvaluator:
        """
        取得（或创建）指定规则组的评估器。

        :param group: 规则组名称
        :return: 评估器
        """
        if group not in self._evaluators:
            self._evaluators[group] = PriorityEvaluator(group)
        return self._evaluators[group]

    # ------------------------------------------------------------------
    # 实时监控：新进库一部电影就检查该目录是否存在重复版本
    # ------------------------------------------------------------------

    def __start_monitor(self) -> None:
        """
        启动实时监控线程，负责轮询待复查目录与媒体库根目录。
        """
        if self._monitor_thread is not None and self._monitor_thread.is_alive():
            if self._monitor_wake is not None:
                self._monitor_wake.set()
            return
        self._monitor_lock = threading.Lock()
        self._monitor_wake = Event()
        self._monitor_stop = Event()

        def loop() -> None:
            """监控循环：每轮扫描完等待一段时间或被新事件唤醒。"""
            # 启动后先等一轮，避免与插件加载、启动扫描抢占磁盘
            self._monitor_wake.wait(30)
            while not self._monitor_stop.is_set():
                try:
                    self.__monitor_round()
                except Exception as err:
                    logger.error(f"重复清理：实时监控执行出错 {err}", exc_info=True)
                    self._monitor["error"] = str(err)[:200]
                self._monitor_wake.wait(MONITOR_POLL_SECONDS)
                self._monitor_wake.clear()

        thread = threading.Thread(
            target=loop, name="MovieDuplicateLimiterMonitor", daemon=True
        )
        self._monitor_thread = thread
        thread.start()
        logger.info("重复清理：实时监控已启动")

    def __stop_monitor(self) -> None:
        """
        停止实时监控线程并清空待复查目录。
        """
        if self._monitor_stop is not None:
            self._monitor_stop.set()
        if self._monitor_wake is not None:
            self._monitor_wake.set()
        thread = self._monitor_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=3)
        self._monitor_thread = None
        self._monitor_wake = None
        self._monitor_stop = None
        self._monitor_paths = {}
        self._monitor = {}

    def __queue_transfer_targets(self, transferinfo: Any) -> int:
        """
        把整理结果中的落盘路径转换成需要复查的电影目录。

        :param transferinfo: 整理结果
        :return: 新加入队列的目录数
        """
        raw = getattr(transferinfo, "file_list_new", None) or []
        if isinstance(raw, (str, Path)):
            raw = [raw]
        paths = [str(item).strip() for item in raw if str(item or "").strip()]
        if not paths:
            target = str(getattr(transferinfo, "target_path", "") or "").strip()
            if target:
                paths = [target]
        if not paths:
            return 0
        lock = self._monitor_lock or threading.Lock()
        now = time.time()
        added = 0
        with lock:
            for path in paths:
                movie_dir = self.__movie_dir_of(Path(path))
                if movie_dir is None:
                    continue
                key = str(movie_dir)
                if key not in self._monitor_paths:
                    added += 1
                # 延迟复查：入库事件常发生在收尾阶段（例如 BDMV 转封装刚写好 MKV、
                # 原盘结构还在删除中），立即检查会读到“空原盘 + 成品”的中间状态并误判重复
                self._monitor_paths.setdefault(key, now + MONITOR_SETTLE_SECONDS)
        if added and self._monitor_wake is not None:
            self._monitor_wake.set()
        return added

    def __movie_dir_of(self, path: Path) -> Optional[Path]:
        """
        把落盘路径归到所属电影目录。

        视频文件取其所在目录；原盘结构（含 BDMV）回退到电影目录。

        :param path: 落盘路径
        :return: 电影目录；无法定位时返回 None
        """
        try:
            if path.is_file():
                folder = path.parent
            elif path.is_dir():
                folder = path
                # 落盘在 BDMV/STREAM 等结构目录内时回到上层电影目录
                while folder.parent != folder and folder.name.upper() in {
                    "BDMV", "STREAM", "PLAYLIST", "CLIPINF",
                }:
                    folder = folder.parent
            else:
                folder = path.parent
        except OSError:
            return None
        folder = folder.resolve() if folder.is_dir() else folder
        # 只在已配置的映射组目录内监控
        for row in self._mappings:
            if not row.get("enabled", True):
                continue
            root = resolve_scan_root(
                str(row.get("media_directory") or ""), row.get("library_path")
            )
            if root is None:
                continue
            try:
                folder.relative_to(root)
            except ValueError:
                continue
            if folder == root:
                return root
            return folder
        return None

    def __monitor_round(self) -> None:
        """
        执行一轮监控：复查排队目录与媒体库根目录下的新增电影目录。
        """
        if not self._enabled or not self._realtime:
            return
        mappings = [row for row in self._mappings if row.get("enabled", True)]
        if not mappings:
            return
        if self._running:
            # 全量扫描进行中，本轮跳过，等一下轮
            return

        now = time.time()
        lock = self._monitor_lock or threading.Lock()
        with lock:
            due = [path for path, at in self._monitor_paths.items() if at <= now]
        candidates: Dict[str, Path] = {path: Path(path) for path in due}
        # 兜底：根目录下新出现或刚被修改过的电影目录（整理事件可能被漏掉）
        for row in mappings:
            root = resolve_scan_root(
                str(row.get("media_directory") or ""), row.get("library_path")
            )
            if root is None:
                continue
            for movie_dir in self.__movie_dirs(root, True):
                key = str(movie_dir)
                if key in candidates:
                    continue
                if not self.__dir_touched_since(movie_dir, time.time()):
                    continue
                # 兜底命中的目录同样要等稳定期结束，避免读到整理/转封装的中间状态
                if self.__dir_settling(movie_dir, time.time()):
                    with lock:
                        self._monitor_paths.setdefault(key, now + MONITOR_SETTLE_SECONDS)
                    continue
                candidates[key] = movie_dir
        if not candidates:
            return

        self._monitor["running"] = True
        self._monitor["current"] = ""
        handled_any = False
        checked = 0
        for key, movie_dir in candidates.items():
            if self._monitor_stop is not None and self._monitor_stop.is_set():
                break
            # 真正检查前再确认一次目录是否已稳定：排队期间可能刚被写入
            # （转封装/整理写完文件后还会删除原盘结构），此时不能判定重复
            if self.__dir_settling(movie_dir, time.time()):
                with lock:
                    self._monitor_paths[key] = time.time() + MONITOR_SETTLE_SECONDS
                continue
            self._monitor["current"] = str(movie_dir)
            try:
                matched = self.__monitor_movie_dir(movie_dir)
            except Exception as err:
                logger.warning(f"重复清理：实时监控检查 {movie_dir} 失败 {err}")
                matched = False
            checked += 1
            # 已完成判定，释放该目录的大小快照
            self.__forget_size_snapshot(movie_dir)
            with lock:
                if matched:
                    # 已产生重复结果，无需继续复查
                    self._monitor_paths.pop(key, None)
                else:
                    self._monitor_paths[key] = time.time() + MONITOR_REVISIT_SECONDS
            handled_any = handled_any or matched
        self._monitor.update({
            "running": False,
            "last_run": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "checked": int(self._monitor.get("checked") or 0) + checked,
            "current": "",
        })
        with lock:
            self._monitor["pending_paths"] = len(self._monitor_paths)
        if handled_any:
            self.__send_monitor_notify()

    @staticmethod
    def __dir_touched_since(movie_dir: Path, now: float) -> bool:
        """
        判断电影目录是否刚被写入（用于兜底发现新入库电影）。

        除目录自身 mtime 外，也检查目录内文件的修改时间：转封装写入成品时
        目录 mtime 不变，只看目录会漏掉正在处理的目录。

        :param movie_dir: 电影目录
        :param now: 当前时间戳
        :return: 是否近期有变化
        """
        try:
            age = now - movie_dir.stat().st_mtime
        except OSError:
            return False
        if 0 <= age <= MONITOR_POLL_SECONDS * 3:
            return True
        try:
            children = list(movie_dir.iterdir())
        except OSError:
            return False
        for child in children:
            try:
                child_age = now - child.stat().st_mtime
            except OSError:
                continue
            if 0 <= child_age <= MONITOR_POLL_SECONDS * 3:
                return True
        return False

    def __dir_settling(self, movie_dir: Path, now: float) -> bool:
        """
        判断电影目录是否仍处于写入收尾期（刚被修改、尚未稳定）。

        转封装会持续写入成品 MKV（可达数分钟），但目录自身 mtime 在文件写入过程中
        并不更新，只看目录会误判为“已稳定”。因此同时检查目录内文件的最新修改时间。

        对写入间隙较长的情形（如 mkvmerge 末尾写索引）再补一层兜底：
        与上一轮记录的文件总大小比对，体积仍在变化即视为未稳定。

        :param movie_dir: 电影目录
        :param now: 当前时间戳
        :return: 仍在稳定期内返回 True
        """
        if self.__dir_touch_settling(movie_dir, now):
            return True
        return self.__dir_size_growing(movie_dir, now)

    @staticmethod
    def __dir_touch_settling(movie_dir: Path, now: float) -> bool:
        """
        按目录与目录内文件的修改时间判断是否仍在稳定期。

        :param movie_dir: 电影目录
        :param now: 当前时间戳
        :return: 仍在稳定期内返回 True
        """
        try:
            stat = movie_dir.stat()
        except OSError:
            return False
        age = now - stat.st_mtime
        if age < 0:
            return True
        if age < MONITOR_SETTLE_SECONDS:
            return True
        # 目录内任一文件（成品 MKV、原盘结构、刮削副件）刚被写入即视为未稳定
        try:
            children = list(movie_dir.iterdir())
        except OSError:
            return False
        for child in children:
            try:
                child_age = now - child.stat().st_mtime
            except OSError:
                continue
            if child_age < 0 or child_age < MONITOR_SETTLE_SECONDS:
                return True
        # 转封装中间文件（.<片名>.remuxing.mkv）已从版本候选中排除，这里必须单独确认它已停止移动，
        # 否则转封装进行中被判为“目录已稳定”，中间文件会被当成重复版本
        for child in children:
            if not LibraryScanner.is_remuxing_file(child.name):
                continue
            try:
                media_age = now - child.stat().st_mtime
            except OSError:
                continue
            if media_age < 0 or media_age < MONITOR_SETTLE_SECONDS:
                return True
        # 兼容原盘结构位于子目录的情况（BDMV/CERTIFICATE）
        for child_name in ("BDMV", "CERTIFICATE"):
            child = movie_dir / child_name
            try:
                if child.exists() and (now - child.stat().st_mtime) < MONITOR_SETTLE_SECONDS:
                    return True
            except OSError:
                continue
        return False

    def __dir_size_growing(self, movie_dir: Path, now: float) -> bool:
        """
        比对文件总大小快照，判断目录是否仍在写入。

        每次调用都会更新快照。总大小与上一轮不同（增大或减小，后者对应删除原盘）
        即说明目录仍在变动；需连续一轮大小不变才认为写入结束。

        :param movie_dir: 电影目录
        :param now: 当前时间戳
        :return: 仍在写入时返回 True
        """
        key = str(movie_dir)
        current = self.__dir_total_size(movie_dir)
        if current is None:
            return False
        snapshot = self._monitor_sizes.get(key)
        self._monitor_sizes[key] = (current, now)
        if snapshot is None:
            # 首次见到该目录：先记下大小，等下一轮确认体积未变再判定
            return True
        previous, _at = snapshot
        if current != previous:
            return True
        return False

    @staticmethod
    def __dir_total_size(movie_dir: Path) -> Optional[int]:
        """
        计算电影目录内（含一层子目录）文件的总字节数。

        :param movie_dir: 电影目录
        :return: 总字节数；无法读取时返回 None
        """
        total = 0
        try:
            for path in movie_dir.rglob("*"):
                try:
                    if path.is_file():
                        total += path.stat().st_size
                except OSError:
                    continue
        except OSError:
            return None
        return total

    def __forget_size_snapshot(self, movie_dir: Path) -> None:
        """
        清理已处理目录的大小快照，避免字典无限增长。

        :param movie_dir: 电影目录
        """
        self._monitor_sizes.pop(str(movie_dir), None)

    def __monitor_movie_dir(self, movie_dir: Path) -> int:
        """
        检查单个电影目录是否存在原盘（含 ISO 镜像）与单文件重复版本，并按清理模式处理。

        :param movie_dir: 电影目录
        :return: 本次新发现的重复电影数量
        """
        scanner = LibraryScanner(self._exclude_paths)
        if scanner.ignore_name(movie_dir.name):
            return 0
        if scanner.is_invalid_disc_shell(movie_dir):
            # 只剩原盘结构目录、已无 BDMV 的目录是删除后残壳，其中的成品不算重复版本
            return 0
        # 任意载体组合（原盘目录、ISO 镜像、多个单文件）都可能成为重复项，只要版本数达到两个
        entries = scanner.scan_movie_dir(movie_dir)
        if len(entries) < 2:
            return 0

        resolver = RecordResolver(entries)
        self.__attach_records(entries, resolver)
        groups: Dict[Tuple[str, str, str], List[LibraryEntry]] = {}
        for entry in entries:
            if not entry.identity_key:
                continue
            key = (entry.identity_key, entry.year or "", entry.version_label_safe)
            groups.setdefault(key, []).append(entry)
        if not groups:
            return 0

        rows = self.__process_groups(groups, movie_dir)
        if not rows:
            return 0
        self.__merge_monitor_rows(rows, movie_dir)
        logger.info(f"重复清理：实时监控在 {movie_dir} 发现 {len(rows)} 部重复电影")
        return len(rows)

    def __process_groups(
        self,
        groups: Dict[Tuple[str, str, str], List[LibraryEntry]],
        root: Path,
    ) -> List[Dict[str, Any]]:
        """
        对扫描分组做优先级判定，并按当前清理模式执行清理。

        :param groups: 版本分组
        :param root: 所属媒体库目录
        :return: 本次处理过的重复电影明细
        """
        rows: List[Dict[str, Any]] = []
        mappings = {str(row.get("rule_group") or ""): row for row in self._mappings}
        for items in groups.values():
            # 任意载体组合都参与判定（原盘/ISO/多个单文件）
            if len(items) < 2:
                continue
            head = items[0]
            group, mapping = self.__group_for(head, mappings)
            evaluator = self.__evaluator(group)
            if evaluator.error():
                logger.warning(f"重复清理：规则组 {group} 不可用：{evaluator.error()}")
                continue
            row_report: Dict[str, Any] = {
                "title": f"{head.title} ({head.year})" if head.year else head.title,
                "rule_group": group,
                "directory": str((mapping or {}).get("media_directory") or ""),
                "source": "、".join(sorted({i.record_origin for i in items if i.record_origin}))
                          or "文件特征估算",
                "entries": [entry.to_dict() for entry in items],
                "from_monitor": True,
            }
            decision: Decision = evaluator.decide(items)
            row_report["decision"] = decision.to_dict()
            row_report["scores"] = self.__score_summary(evaluator, items)
            if decision.kind == "skip":
                row_report["review"] = self.__review_item(row_report, items)
            if decision.kind != "delete" or decision.winner is None or decision.loser is None:
                row_report["status"] = decision.kind
                row_report["status_text"] = decision.reason
                rows.append(row_report)
                continue

            winner: Any = decision.winner
            losers: List[Any] = list(decision.losers or [decision.loser])
            row_report["keep_label"] = f"{winner.entry.label}｜{winner.entry.path}"
            row_report["drop_label"] = "；".join(
                f"{loser.entry.label}｜{loser.entry.path}"
                f"（删除 {loser.entry.cleanup_label()}）"
                for loser in losers
            )
            if self._clean_mode == CLEAN_MODE_MANUAL:
                pending = list(self.get_data("pending") or [])
                merge_ids = {self.__item_id(loser.entry) for loser in losers}
                pending = [row for row in pending if row.get("id") not in merge_ids]
                for loser in losers:
                    pending.append(self.__pending_item(row_report, winner, loser, root))
                self.save_data("pending", keep_tail(pending, PENDING_LIMIT))
                row_report["status"] = "pending"
                row_report["status_text"] = f"待手动清理：{decision.reason}"
                rows.append(row_report)
                continue

            # 推定结论：实时监控不自动删除，改写为待人工确认
            if getattr(decision, "inferred", False):
                pending = list(self.get_data("pending") or [])
                merge_ids = {self.__item_id(loser.entry) for loser in losers}
                pending = [row for row in pending if row.get("id") not in merge_ids]
                for loser in losers:
                    pending.append(self.__pending_item(row_report, winner, loser, root))
                self.save_data("pending", keep_tail(pending, PENDING_LIMIT))
                row_report["status"] = "pending"
                row_report["status_text"] = f"待人工确认：{decision.reason}"
                rows.append(row_report)
                continue

            failed = False
            for loser in losers:
                if not self.__delete_loser(winner, loser, [root], group):
                    failed = True
            if failed:
                row_report["status"] = "failed"
                row_report["status_text"] = "删除失败，请查看日志"
                rows.append(row_report)
                continue
            row_report["status"] = "done"
            row_report["status_text"] = decision.reason
            logger.info(
                f"重复清理：实时监控清理 {row_report['title']} 保留 {winner.entry.label}"
                f"（{winner.entry.path}），删除 "
                + "、".join(f"{loser.entry.label}（{loser.entry.path}）" for loser in losers)
            )
            rows.append(row_report)
        return rows

    def __group_for(
        self, entry: LibraryEntry, mappings: Dict[str, Dict[str, Any]],
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        按条目路径找到所属映射组。

        :param entry: 版本条目
        :param mappings: 规则组 -> 映射行
        :return: 规则组名与映射行
        """
        path = entry.path
        for row in self._mappings:
            if not row.get("enabled", True):
                continue
            root = resolve_scan_root(
                str(row.get("media_directory") or ""), row.get("library_path")
            )
            if root is None:
                continue
            try:
                path.relative_to(root)
            except ValueError:
                continue
            group = str(row.get("rule_group") or "")
            return group, mappings.get(group, row)
        fallback = str(next(iter(mappings), "") or "")
        return fallback or "电影", mappings.get(fallback)

    def __merge_monitor_rows(self, rows: Sequence[Dict[str, Any]], movie_dir: Path) -> None:
        """
        把实时监控结果合并进最近一次检查报告。

        同一电影已有条目时原地替换，保证只出现一条最新结论。

        :param rows: 实时监控明细
        :param movie_dir: 电影目录
        """
        report = self.get_data("report") or {}
        items = [dict(item) for item in (report.get("items") or [])]
        titles = {str(row.get("title") or "") for row in rows}
        prefix = str(movie_dir)
        kept: List[Dict[str, Any]] = []
        for item in items:
            if str(item.get("title") or "") in titles:
                continue
            if any(
                str(entry.get("path") or "").startswith(prefix)
                for entry in (item.get("entries") or [])
            ):
                continue
            kept.append(item)
        items = kept
        for row in rows:
            items.append(dict(row))
        new_titles = [str(row.get("title") or "") for row in rows]
        queued = [str(title) for title in (report.get("monitor_titles") or []) if title not in new_titles]
        merged = dict(report)
        merged.update({
            "items": self.__with_clean_state(items),
            "monitor_titles": (queued + new_titles)[-50:],
            "monitor_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            # 与扫描报告保持一致：只统计本次判定产生的重复项，不含历史已清理记录
            "duplicate_count": self.__count_status(items, ONLY_REAL_DUPLICATE_STATUSES),
        })
        self.save_data("report", merged)

    def __send_monitor_notify(self) -> None:
        """
        发送实时监控通知：新发现的重复电影，复用扫描完成与整理完成两种模板。
        """
        if not self._notify:
            return
        report = self.get_data("report") or {}
        titles = [str(title) for title in (report.get("monitor_titles") or []) if title]
        if not titles:
            return
        by_title = {
            str(item.get("title") or ""): item for item in (report.get("items") or [])
        }
        rows = [by_title[title] for title in titles if title in by_title]
        if not rows:
            return
        lines = self.__scan_lines(rows, heading="实时监控完成：新发现 {count} 部重复版本")
        if self._clean_mode == CLEAN_MODE_AUTO:
            lines.extend(self.__clean_result_lines(
                [row for row in rows if row.get("status") in {"done", "failed"}], "自动整理完成", "自动"
            ))
        else:
            lines.append(f"待手动清理 {len(rows)} 部，请到插件详情页确认后点击清理。")
        self.__post_notify("\n".join(lines))
        self.save_data("report", {**report, "monitor_titles": []})

    def __movie_dirs(self, root: Path, as_root: bool) -> List[Path]:
        """
        列出根目录下的电影目录。

        :param root: 扫描根目录
        :param as_root: 根目录本身是否就是电影目录
        :return: 电影目录列表
        """
        if as_root and (root / "BDMV").is_dir():
            return [root]
        try:
            children = list(root.iterdir())
        except OSError:
            return []
        return [child for child in children if child.is_dir() and not child.name.startswith(".")]

    @staticmethod
    def __drop_remux_outputs(items: List[LibraryEntry], remux_outputs: Dict[str, str]) -> List[LibraryEntry]:
        """
        移除由原盘转封装插件生成的成品条目。

        这类文件是原盘的直拷产物，规格与原盘完全同源；原盘还在时把它当成“重复版本”
        会让本插件与转封装插件争抢原盘的去留，所以跳过成品，由转封装插件自己收拾原盘。
        传入的映射只包含源原盘仍然存在的记录（见 external.remux_output_files），
        原盘已经不在同一目录时成品照常参与比对，不会被历史记录整组跳过。

        :param items: 单个电影目录的版本条目
        :param remux_outputs: 成品路径/文件名映射（仅源原盘仍存在的记录）
        :return: 过滤后的条目
        """
        if not items or not remux_outputs:
            return items
        kept: List[LibraryEntry] = []
        for entry in items:
            if str(getattr(entry, "kind", "")) == "file":
                path = str(entry.path)
                name = path.rsplit("/", 1)[-1]
                if path in remux_outputs or name in remux_outputs:
                    logger.debug(
                        "重复清理：%s 是原盘转封装的成品（%s），原盘仍在，不参与重复比对",
                        path, remux_outputs.get(path) or remux_outputs.get(name),
                    )
                    continue
            kept.append(entry)
        return kept

    @staticmethod
    def __clean_orphan_nfo(folder: Path) -> int:
        """
        删除电影目录中没有对应视频文件的冗余 NFO。

        典型场景：同一部电影换版本后，旧版本的 `<片名> 1080p DTSHD-MA.nfo` 留在目录里，
        既不再对应任何视频，又容易被其他按文件名识别版本的插件误当成第二个版本。
        只删“去掉规格后缀后与正片同名”的那类 NFO，与正片同名的 NFO 始终保留。

        :param folder: 电影目录
        :return: 删除的数量
        """
        removed = 0
        for path in orphan_nfo_files(folder):
            try:
                path.unlink()
                removed += 1
                logger.info(f"重复清理：已删除没有对应视频的冗余 NFO {path}")
            except OSError as err:
                logger.warning(f"重复清理：删除冗余 NFO {path} 失败 {err}")
        return removed

    def __attach_records(self, entries: List[LibraryEntry], resolver: RecordResolver) -> None:
        """
        为每个版本条目附加记录文本与判定依据。

        记录附加完成后，对存在重复的这批条目做一次 ffprobe 探测，
        用真实流信息补全编码、音轨与字幕维度，避免因记录缺规格而跳过判定。

        :param entries: 版本条目
        :param resolver: 记录解析器
        """
        # 先把原盘转封装插件的记录注入解析器，让“这部原盘转出了什么”参与判定；
        # 未开启开关时完全不读对方插件，对方异常时也只降级、不中断扫描
        resolver.set_external(self.__load_remux_records())
        for entry in entries:
            source, basis = resolver.resolve(entry)
            if entry.media_source and entry.media_id:
                by_identity = resolver.transfer_by_identity(entry.media_source, entry.media_id)
                if by_identity is not None:
                    rebuilt = RecordSource(
                        by_identity,
                        f"整理记录 {by_identity.id}",
                        by_identity.media_source,
                        by_identity.media_id,
                    )
                    rebuilt.entry = entry
                    source = resolver.with_download_specs(rebuilt)
                    basis = "NFO 媒体身份命中整理记录"
            entry.record_basis = basis
            entry.record = source.record if source else None
            if source is None:
                entry.record_texts = []
                entry.record_priority = 9
                entry.record_origin = None
                continue
            entry.record_texts = source.spec_texts()
            entry.record_priority = source.priority
            entry.record_origin = source.origin
            if not entry.media_source and source.media_source:
                entry.media_source = source.media_source
            if not entry.media_id and source.media_id:
                entry.media_id = source.media_id
            if not entry.duration:
                entry.duration = getattr(source.record, "duration", None) or entry.duration
        self.__enrich_with_probe(entries)

    def __load_remux_records(self) -> List[Any]:
        """
        读取原盘转封装插件的记录，任何异常都降级为空列表。

        开关关闭时完全不访问对方插件；开关打开但对方插件缺失、未安装或读取出错时，
        退回上次成功读取的本地快照，保证本插件独立可用。

        :return: 外部记录列表
        """
        if not self._read_remux_records:
            return []
        try:
            sources = external_records.load_sources(self)
        except Exception as err:
            logger.debug(f"重复清理：读取原盘转封装记录失败 {err}")
            sources = []
        if sources:
            external_records.save_snapshot(self, sources)
            return sources
        snapshot = external_records.load_snapshot(self)
        if snapshot:
            logger.debug(f"重复清理：原盘转封装插件不可用，改用本地记录快照 {len(snapshot)} 条")
        return snapshot

    def __enrich_with_probe(self, entries: List[LibraryEntry]) -> None:
        """
        用 ffprobe 探测结果补全条目技术文本（仅处理传入的重复条目）。

        探测结果写入条目的 `tech_texts`，规则评估时与记录文本一起参与匹配；
        结果按文件身份缓存，文件未变化不会重复调用 ffprobe。

        :param entries: 需要比对的版本条目
        """
        if not entries:
            return
        cache = ProbeCache(self.get_data("probe_cache"))
        if not cache.available:
            logger.debug("重复清理：未找到 ffprobe，跳过流信息探测")
            return
        try:
            enriched = probe_enrich(entries, cache)
        except Exception as err:
            logger.warning(f"重复清理：流信息探测失败 {err}")
            return
        if cache.dirty:
            self.save_data("probe_cache", cache.export())
        logger.info(
            f"重复清理：流信息探测完成，{enriched}/{len(entries)} 个版本补充了实际规格"
        )

    def __score_summary(self, evaluator: PriorityEvaluator, items: Sequence[LibraryEntry]) -> List[Dict[str, Any]]:
        """
        汇总各版本的层级得分与识别到的规格事实。

        :param evaluator: 规则组评估器
        :param items: 版本条目
        :return: 各版本得分摘要
        """
        summary: List[Dict[str, Any]] = []
        for entry in items:
            try:
                score = evaluator.score_only(entry)
            except Exception as err:
                logger.debug(f"重复清理：计算得分失败 {entry.path} {err}")
                continue
            facts = score.facts
            summary.append({
                "kind": entry.kind,
                "path": str(entry.path),
                "priority": score.priority + 1,
                "note": score.note,
                "resolutions": sorted(facts.resolutions),
                "sources": sorted(facts.sources),
                "vcodecs": sorted(facts.vcodecs),
                "hdr": sorted(facts.hdr),
                "record_priority": facts.record_priority,
                "record_texts": list(facts.record_texts)[:3],
                "unknown_levels": MovieDuplicateLimiter.__unknown_levels(evaluator, entry)[:5],
            })
        return summary

    @staticmethod
    def __review_item(row: Dict[str, Any], items: Sequence[LibraryEntry]) -> Dict[str, Any]:
        """
        构建“待人工对比”条目：列出每个版本探测到的完整音视频信息，供人工判断。

        只会收录规则组判不了的重复电影（缺少记录、层级无法区分等），
        不提供清理按钮，避免误操作。

        :param row: 本次判定明细
        :param items: 版本条目
        :return: 待人工对比条目
        """
        scores = {str(score.get("path")): score for score in (row.get("scores") or [])}
        versions: List[Dict[str, Any]] = []
        for entry in items:
            score = scores.get(str(entry.path)) or {}
            versions.append({
                "kind": entry.kind,
                "kind_text": MODULE_KIND_LABELS.get(entry.kind, entry.kind),
                "label": entry.label,
                "path": str(entry.path),
                "size": entry.size_text,
                "priority": score.get("priority"),
                "note": score.get("note"),
                "facts": {
                    "resolutions": score.get("resolutions") or [],
                    "sources": score.get("sources") or [],
                    "vcodecs": score.get("vcodecs") or [],
                    "hdr": score.get("hdr") or [],
                },
                "tech_texts": [text for text in (entry.tech_texts or []) if text],
                "record_origin": entry.record_origin or "",
                "record_texts": [text for text in (entry.record_texts or []) if text][:3],
                "record_priority": entry.record_priority,
                "unknown_levels": score.get("unknown_levels") or [],
            })
        decision = row.get("decision") or {}
        return {
            "title": row.get("title"),
            "rule_group": row.get("rule_group"),
            "directory": row.get("directory"),
            "reason": decision.get("reason") or row.get("status_text"),
            "source": row.get("source"),
            "versions": versions,
        }

    @staticmethod
    def __unknown_levels(evaluator: PriorityEvaluator, entry: LibraryEntry) -> List[Dict[str, Any]]:
        """
        列出无法判断的规则层级，便于排查判定依据。

        :param evaluator: 规则组评估器
        :param entry: 版本条目
        :return: 无法判断的层级摘要
        """
        result: List[Dict[str, Any]] = []
        try:
            score = evaluator.score_only(entry)
        except Exception:
            return result
        for index, level in enumerate(getattr(evaluator, "_levels", []) or []):
            evaluation = level.evaluate(getattr(evaluator, "_facts", None), score.facts)
            if evaluation.unknown:
                result.append({
                    "level": index + 1,
                    "rule": level.raw,
                    "missing": list(evaluation.unknown_tokens),
                })
        return result

    def __pending_item(
        self, row: Dict[str, Any], winner: Any, loser: Any, root: Path,
    ) -> Dict[str, Any]:
        """
        构建待清理项，供手动模式在详情页确认后清理。

        :param row: 本次判定明细
        :param winner: 保留版本得分
        :param loser: 淘汰版本得分
        :param root: 所属媒体库目录
        :return: 待清理项
        """
        item_id = self.__item_id(loser.entry)
        self._record_cache[item_id] = {"loser": loser.entry, "winner": winner.entry}
        return {
            "id": item_id,
            "title": row.get("title"),
            "rule_group": row.get("rule_group"),
            "directory": row.get("directory"),
            "status": "pending",
            "status_text": "待清理",
            "keep_label": row.get("keep_label"),
            "drop_label": row.get("drop_label"),
            "reason": (row.get("decision") or {}).get("reason"),
            "drop_path": str(loser.entry.path),
            "drop_kind": loser.entry.kind,
            "drop_targets": [str(item) for item in loser.entry.cleanup_paths()],
            "keep_path": str(winner.entry.path),
            "keep_kind": winner.entry.kind,
            "boundary": str(root),
            "source": row.get("source"),
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    @staticmethod
    def __item_id(entry: LibraryEntry) -> str:
        """
        生成待清理项标识。

        :param entry: 淘汰版本条目
        :return: 稳定标识
        """
        raw = f"{entry.kind}|{entry.path}|{entry.size}|{entry.title}|{entry.year}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

    def __apply_pending(self, item: Dict[str, Any]) -> bool:
        """
        执行一条待清理项。

        :param item: 待清理项
        :return: 是否清理成功
        """
        item_id = str(item.get("id") or "")
        cached = self._record_cache.get(item_id) or {}
        loser = cached.get("loser")
        if loser is None:
            loser = self.__entry_from_item(item, item.get("drop_path"), item.get("drop_kind"))
        if loser is None:
            logger.warning(f"重复清理：待清理项 {item_id} 的目标路径无效，已忽略")
            return False
        boundary = Path(str(item.get("boundary") or ""))
        boundaries = [boundary] if boundary and boundary.is_dir() else []
        try:
            deleted = EntryDeleter.delete_entry(loser)
        except Exception as err:
            logger.error(f"重复清理：删除 {loser.path} 失败 {err}", exc_info=True)
            return False
        if not deleted:
            return False
        EntryDeleter.remove_empty_parent(loser.path, boundaries)
        logger.info(f"重复清理：手动清理已删除 {loser.label}（{loser.path}）")
        if self._delete_loser_torrent and getattr(loser, "record", None) is not None:
            self.__cleanup_source(loser)
        winner = cached.get("winner")
        if winner is None:
            winner = self.__entry_from_item(item, item.get("keep_path"), item.get("keep_kind"))
        if self._delete_winner_source and winner is not None and getattr(winner, "record", None) is not None:
            self.__cleanup_source(winner)
        return True

    @staticmethod
    def __entry_from_item(item: Dict[str, Any], path: Any, kind: Any) -> Optional[LibraryEntry]:
        """
        按待清理项保存的路径重建条目。

        :param item: 待清理项
        :param path: 目标路径
        :param kind: 条目类型
        :return: 条目；路径为空时返回 None
        """
        if not path:
            return None
        target = Path(str(path))
        title = str(item.get("title") or "").strip()
        year = None
        match = re.search(r"\((\d{4})\)\s*$", title)
        if match:
            year = match.group(1)
            title = title[: match.start()].strip()
        try:
            size = target.stat().st_size if target.is_file() else 0
        except OSError:
            size = 0
        entry = LibraryEntry(
            path=target,
            kind=str(kind or "file"),
            size=size,
            signature=target.name,
            title=title or target.stem,
            year=year,
            folder=target.parent,
        )
        # 原盘目录需要恢复结构路径，否则删除时会因“结构未识别”被安全兜底拦下；
        # ISO 镜像没有目录结构，清理路径即镜像文件本身
        if entry.kind == "bluray":
            stored = [
                Path(str(item_target))
                for item_target in (item.get("drop_targets") or [])
                if str(item_target).strip()
            ]
            entry.disc_paths = stored or LibraryScanner.disc_structure_paths(target, entry.title)
            # 重建时同样要排除目录内的成品视频与字幕，避免清理原盘时连带删除保留版本
            entry.keep_paths = LibraryScanner().keep_paths(target)
        return entry

    def __delete_loser(
        self, winner: Any, loser: Any, roots: Sequence[Path], rule_group: Optional[str] = None,
    ) -> bool:
        """
        自动模式下删除淘汰版本，并按配置清理源文件与下载任务。

        :param winner: 保留版本得分
        :param loser: 淘汰版本得分
        :param roots: 允许清理的边界目录
        :param rule_group: 本次判定使用的规则组名称
        :return: 是否删除成功
        """
        try:
            deleted = EntryDeleter.delete_entry(loser.entry)
        except Exception as err:
            logger.error(f"重复清理：删除 {loser.entry.path} 失败 {err}", exc_info=True)
            return False
        if not deleted:
            return False
        EntryDeleter.remove_empty_parent(loser.entry.path, roots)
        if self._delete_loser_torrent:
            self.__cleanup_source(loser.entry)
        if self._delete_winner_source:
            self.__cleanup_source(winner.entry)
        # 自动清理同样登记，使检查明细显示“已自动清理”
        title = loser.entry.title
        if loser.entry.year:
            title = f"{title} ({loser.entry.year})"
        self.__mark_cleaned([{
            "title": title,
            "rule_group": rule_group or self.__fallback_group(),
            "drop_path": str(loser.entry.path),
            "drop_targets": [str(item) for item in loser.entry.cleanup_paths()],
            "keep_label": f"{winner.entry.label}｜{winner.entry.path}",
            "drop_label": (
                f"{loser.entry.label}｜{loser.entry.path}"
                f"（删除 {loser.entry.cleanup_label()}）"
            ),
            "reason": self.__decision_reason(loser) or "按规则组保留高优先级版本",
            "source": getattr(loser.entry, "record_origin", None) or getattr(winner.entry, "record_origin", None),
        }])
        return True

    @staticmethod
    def __decision_reason(loser: Any) -> str:
        """
        从淘汰版本得分里取出判定原因文本。

        :param loser: 淘汰版本得分
        :return: 判定原因，取不到时返回空串
        """
        decision = getattr(loser, "decision", None)
        reason = getattr(decision, "reason", None)
        return str(reason) if reason else ""

    def __fallback_group(self) -> str:
        """
        返回默认规则组名称。

        :return: 规则组名称
        """
        for row in self._mappings:
            if row.get("rule_group"):
                return str(row.get("rule_group"))
        return "电影"

    def __build_report(
        self,
        items: Sequence[Dict[str, Any]],
        handled: int,
        dirs: Optional[Sequence[Path]] = None,
        checked_count: int = 0,
        errors: Optional[Sequence[str]] = None,
        mapping_count: int = 0,
    ) -> Dict[str, Any]:
        """
        构建检查报告。

        :param items: 明细
        :param handled: 已处理数量
        :param dirs: 扫描目录
        :param checked_count: 实际检查的电影目录数
        :param errors: 本次错误
        :param mapping_count: 生效的映射组数量
        :return: 报告字典
        """
        levels = {name: ev.level_count() for name, ev in (self._evaluators or {}).items()}
        rule_errors = {
            name: ev.error() for name, ev in (self._evaluators or {}).items() if ev.error()
        }
        return {
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "clean_mode": self._clean_mode,
            "mapping_count": mapping_count,
            "rule_groups": sorted({str(row.get("rule_group") or "") for row in self._mappings}),
            "level_counts": levels,
            "rule_errors": rule_errors,
            "dir_count": len(dirs or []),
            "entry_count": checked_count,
            "duplicate_count": self.__count_status(items, ONLY_REAL_DUPLICATE_STATUSES),
            "cleaned_count": self.__count_status(items, {"cleaned"}),
            "handled_count": handled,
            "items": self.__with_clean_state(items),
            "errors": list(errors or []),
        }

    def __with_clean_state(self, items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        为检查明细补充清理情况，并把处理结果收敛为纯判定内容。

        :param items: 检查明细
        :return: 补充清理情况后的明细
        """
        cleaned = list(self.get_data("cleaned_items") or [])
        by_key = {
            self.__clean_key(row.get("rule_group"), row.get("title")): row
            for row in cleaned
        }
        result: List[Dict[str, Any]] = []
        shown: set[str] = set()
        for item in items:
            row = dict(item)
            key = self.__clean_key(item.get("rule_group"), item.get("title"))
            shown.add(key)
            state = by_key.get(key)
            if state:
                row["clean_state"] = self.__clean_state_text(state)
                row["clean_time"] = state.get("time")
                # 旧报告里清理后状态仍是 pending：统一收敛为 done，避免检查明细显示成待清理
                if str(row.get("status") or "") == "pending":
                    row["status"] = "done"
            else:
                row["clean_state"] = "未清理"
            row["status_text"] = self.__plain_status_text(row.get("status_text"))
            result.append(row)

        for row_state in cleaned:
            key = str(row_state.get("key") or "")
            if key in shown:
                continue
            shown.add(key)
            result.append({
                "title": row_state.get("title"),
                "rule_group": row_state.get("rule_group"),
                "status": "cleaned",
                "status_text": self.__plain_status_text(row_state.get("reason")),
                "keep_label": row_state.get("keep_label") or "-",
                "drop_label": row_state.get("drop_label") or row_state.get("drop_path") or "-",
                "source": row_state.get("source") or "-",
                "clean_state": self.__clean_state_text(row_state),
                "clean_time": row_state.get("time"),
            })
        return result

    def __clean_state_text(self, state: Dict[str, Any]) -> str:
        """
        返回清理情况文本：已手动清理 / 已自动清理。

        :param state: 清理记录
        :return: 清理情况文本
        """
        mode = str(state.get("mode") or "").strip() or self._clean_mode
        return "已自动清理" if mode == CLEAN_MODE_AUTO else "已手动清理"

    @staticmethod
    def __plain_status_text(text: Any) -> str:
        """
        去掉处理结果里的清理状态前缀，只保留“按…保留…淘汰…”判定内容。

        :param text: 原始处理结果文本
        :return: 去掉前缀后的判定文本
        """
        raw = str(text or "").strip()
        prefixes = (
            "待手动清理：", "待手动清理:", "待清理：", "待自动清理：",
            "已清理：", "已自动清理：", "已手动清理：",
        )
        changed = True
        while changed:
            changed = False
            for prefix in prefixes:
                if raw.startswith(prefix):
                    raw = raw[len(prefix):].strip()
                    changed = True
        return raw

    def __refresh_report_clean_state(self) -> None:
        """
        清理后刷新报告明细的清理情况。

        清理动作不触发重新扫描，报告仍是清理前的快照；这里把已清理电影的明细
        标记为已清理，使页面立刻反映清理结果。
        """
        report = self.get_data("report") or {}
        items = report.get("items") or []
        if not items:
            return
        cleaned = {
            self.__clean_key(row.get("rule_group"), row.get("title"))
            for row in (self.get_data("cleaned_items") or [])
        }
        updated = []
        for item in items:
            row = dict(item)
            key = self.__clean_key(row.get("rule_group"), row.get("title"))
            # 已清理的条目不再留在待清理状态：把状态从 pending 改为 done，页面按已清理展示
            if key in cleaned and str(row.get("status") or "") == "pending":
                row["status"] = "done"
            updated.append(row)
        report["items"] = self.__with_clean_state(updated)
        self.save_data("report", report)

    def __mark_cleaned(self, items: Sequence[Dict[str, Any]]) -> None:
        """
        记录已清理的电影，供检查明细展示清理情况。

        :param items: 已清理的待清理项
        """
        cleaned: List[Dict[str, Any]] = list(self.get_data("cleaned_items") or [])
        clean_records: Optional[List[Dict[str, Any]]] = list(self.get_data("clean_records") or [])
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for item in items:
            key = self.__clean_key(item.get("rule_group"), item.get("title"))
            cleaned = [
                row for row in cleaned
                if self.__clean_key(row.get("rule_group"), row.get("title")) != key
            ]
            record = {
                "key": key,
                "title": item.get("title"),
                "rule_group": item.get("rule_group"),
                "drop_path": item.get("drop_path"),
                "targets": item.get("drop_targets") or [],
                "time": now,
                "keep_label": item.get("keep_label"),
                "drop_label": item.get("drop_label"),
                "reason": item.get("reason"),
                "source": item.get("source"),
                "mode": self._clean_mode,
            }
            cleaned.insert(0, record)
            # 同一部电影可能被多次清理：单独保留每次的清理记录，供检查明细按时间回看
            records = clean_records
            records.insert(0, dict(record))
            clean_records = records
        self.save_data("cleaned_items", keep_head(cleaned, CLEANED_ITEMS_LIMIT))
        if clean_records is not None:
            self.save_data("clean_records", clean_records)

    @staticmethod
    def __clean_key(rule_group: Any, title: Any) -> str:
        """
        生成清理状态键。

        :param rule_group: 规则组
        :param title: 电影标题
        :return: 状态键
        """
        return f"{str(rule_group or '').strip()}|{str(title or '').strip()}"

    def __save_report(self, report: Dict[str, Any]) -> None:
        """
        保存最近一次检查报告。

        :param report: 报告字典
        """
        history: List[Dict[str, Any]] = list(self.get_data("history") or [])
        history.insert(0, {
            "time": report.get("time"),
            "entry_count": report.get("entry_count"),
            "duplicate_count": report.get("duplicate_count"),
            "handled_count": report.get("handled_count"),
            "clean_mode": report.get("clean_mode"),
        })
        self.save_data("history", keep_head(history, HISTORY_LIMIT))
        self.save_data("report", report)

    @staticmethod
    def __notify_duplicates(report: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        取出报告中的重复版本条目。

        报告明细里还合并了历史已清理记录（cleaned），它们不是本次扫描发现的重复项，
        必须排除，否则通知会把历史上已清理过的电影当成新发现的重复版本；单版本与错误行同理。

        :param report: 检查报告
        :return: 本次扫描产生的重复版本条目
        """
        return [
            item for item in (report.get("items") or [])
            if str(item.get("status") or "") in ONLY_REAL_DUPLICATE_STATUSES
        ]

    def __review_items(self, report: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        取出报告中的“待人工对比”条目。

        只保留本次扫描判定为跳过（无法识别或规则组无法区分）的重复电影，
        并附上每个版本探测到的完整音视频信息。已清理掉多余版本（只剩一个版本）
        的条目不再进入待人工对比。

        :param report: 检查报告
        :return: 待人工对比条目列表
        """
        rows: List[Dict[str, Any]] = []
        skips = {str(item).strip() for item in (self.get_data("review_skips") or []) if str(item).strip()}
        for item in (report or {}).get("items") or []:
            # 转换条目在报告里以 status=skip 或 converted=True 出现，两种都要进入待人工对比
            status = str(item.get("status") or "")
            if status != "skip" and not item.get("converted"):
                continue
            if str(item.get("title") or "") in skips:
                continue
            review = item.get("review")
            if not review:
                continue
            # 人工清理/选择后目录里只剩一个版本，对比已无对象，不再显示在待人工对比
            if not self.__review_extra_still_duplicate(review):
                continue
            row = dict(review)
            row["status_text"] = self.__plain_status_text(item.get("status_text"))
            row["time"] = (report or {}).get("time")
            rows.append(row)
        return rows

    def __review_extras(self, report: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        取出由待清理页“对比”转入的待人工对比条目。

        这些条目的检查明细状态被改写为 skip，因此会同时出现在待人工对比里；
        页面单独返回一份，用于在提示里区分来源。

        :param report: 检查报告
        :return: 由待清理转入的对比条目
        """
        skips = {str(item).strip() for item in (self.get_data("review_skips") or []) if str(item).strip()}
        converted = {
            str(item.get("title") or ""): item
            for item in (report or {}).get("items") or []
            if isinstance(item, dict) and item.get("converted")
        }
        rows: List[Dict[str, Any]] = []
        seen: set[str] = set()
        for item in self.get_data("review_extra") or []:
            title = str(item.get("title") or "")
            if not title or title in skips or title in seen:
                continue
            row = dict(converted.get(title) or item)
            if not self.__review_extra_still_duplicate(row):
                # 电影目录里已经不再有多个版本（例如原盘被清理），不再显示在待人工对比
                continue
            seen.add(title)
            row.setdefault("status_text", "由待清理转入：自动判定被撤回，请手动选择要保留的文件")
            rows.append(row)
        for title, item in converted.items():
            if not title or title in skips or title in seen:
                continue
            if not self.__review_extra_still_duplicate(item):
                continue
            seen.add(title)
            rows.append(dict(item))
        return rows

    @classmethod
    def __review_extra_still_duplicate(cls, item: Dict[str, Any]) -> bool:
        """
        判断转入的待人工对比记录是否仍然有意义：至少要有两个版本路径仍存在。

        原盘被清理后目录里只剩一个版本，人工再对比已没有对象，应当自动消退。

        :param item: 待人工对比记录
        :return: 仍存在两个及以上版本返回 True
        """
        versions = [v for v in item.get("versions") or [] if isinstance(v, dict)]
        existing = []
        for version in versions:
            path = str(version.get("path") or "").strip()
            if path and Path(path).exists():
                existing.append(path)
        if len(existing) >= 2:
            return True
        # 兜底：按 keep_entries/loser_entries 判断
        entries = [e for e in (item.get("keep_entries") or []) + (item.get("loser_entries") or [])
                   if isinstance(e, dict)]
        paths = {str(e.get("path") or "").strip() for e in entries if Path(str(e.get("path") or "")).exists()}
        return len(paths) >= 2

    def __extra_report_items(self, extras: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        把转换条目包装成检查明细行（状态 skip），供报告与待人工对比共用。

        :param extras: review_extra 中的转换条目
        :return: 检查明细行
        """
        rows: List[Dict[str, Any]] = []
        for row in extras:
            merged = {
                "title": str(row.get("title") or ""),
                "rule_group": row.get("rule_group"),
                "directory": row.get("directory"),
                "source": row.get("source"),
                "status": "skip",
                "status_text": row.get("status_text") or "由待清理转入：自动判定被撤回，请手动选择要保留的文件",
                "converted": True,
                "review": dict(row, converted=True),
                "entries": list(row.get("keep_entries") or []),
            }
            scores = [
                {key: value for key, value in version.items()
                 if key in {"kind", "path", "priority", "note", "resolutions", "sources",
                            "vcodecs", "hdr", "record_priority", "record_texts", "unknown_levels"}}
                for version in row.get("versions") or []
            ]
            if scores:
                merged["scores"] = scores
            rows.append(merged)
        return rows

    def __attach_review_extras(self) -> None:
        """
        把 review_extra 中尚未出现在报告里的转换条目并入报告的检查明细。

        转换条目的状态为 skip，这样它们既显示在检查明细里，也显示在待人工对比中；
        重新扫描时会重建检查明细，由扫描流程负责继续保留。
        """
        extras = [item for item in self.get_data("review_extra") or [] if str(item.get("title") or "")]
        if not extras:
            return
        report = self.get_data("report") or {}
        if not report:
            return
        report = dict(report)
        items = list(report.get("items") or [])

        def blocking(item: Dict[str, Any]) -> bool:
            """判断明细行是否属于真正会产生清理动作的重复项。"""
            if item.get("converted"):
                return True
            status = str(item.get("status") or "")
            if status in {"pending", "done", "failed"}:
                return True
            decision = item.get("decision")
            return isinstance(decision, dict) and bool(decision.get("winner"))

        kept = [item for item in items if not (isinstance(item, dict) and blocking(item))]
        kept.extend(self.__extra_report_items(keep_tail(extras, CONVERT_LIMIT)))
        report["items"] = kept
        self.save_data("report", report)

    @staticmethod
    def __count_status(items: Sequence[Dict[str, Any]], statuses: set[str]) -> int:
        """
        统计指定状态的明细条数。

        :param items: 检查明细
        :param statuses: 需要统计的状态集合
        :return: 条数
        """
        return sum(1 for item in items if str(item.get("status") or "") in statuses)

    @staticmethod
    def __heading_text(duplicates: Sequence[Dict[str, Any]]) -> str:
        """
        生成扫描完成通知的首行，按实际处理状态分别计数，避免把需要人工确认的条目说成待清理。

        :param duplicates: 本次扫描产生的重复版本条目
        :return: 首行文本
        """
        pending = MovieDuplicateLimiter.__count_status(duplicates, {"pending"})
        done = MovieDuplicateLimiter.__count_status(duplicates, {"done"})
        failed = MovieDuplicateLimiter.__count_status(duplicates, {"failed"})
        skipped = MovieDuplicateLimiter.__count_status(duplicates, {"skip"})
        detail: List[str] = []
        if pending:
            detail.append(f"待清理 {pending}")
        if done:
            detail.append(f"已处理 {done}")
        if failed:
            detail.append(f"删除失败 {failed}")
        if skipped:
            detail.append(f"需人工确认 {skipped}")
        suffix = f"（{'，'.join(detail)}）" if detail else ""
        return f"扫描完成：新扫描出 {len(duplicates)} 部重复版本{suffix}"

    def __notify_scan(
        self,
        duplicates: Sequence[Dict[str, Any]],
        report: Dict[str, Any],
        errors: Sequence[str],
    ) -> None:
        """
        发送扫描完成通知：新扫描出多少部重复电影及片名。

        :param duplicates: 重复版本条目
        :param report: 检查报告
        :param errors: 本次错误
        """
        checked = int(report.get("entry_count") or 0)
        empty_text = f"扫描完成：未发现重复版本（检查 {checked} 个电影目录）"
        lines = self.__scan_lines(duplicates, empty_text=empty_text)
        if errors:
            lines.append(f"另有 {len(errors)} 处扫描错误，请查看插件日志")
        self.__post_notify("\n".join(lines))

    def __scan_lines(
        self,
        duplicates: Sequence[Dict[str, Any]],
        heading: str = "",
        empty_text: str = "",
    ) -> List[str]:
        """
        渲染扫描完成类通知的正文行。

        :param duplicates: 重复版本条目
        :param heading: 有重复时的首行模板，`{count}` 会被替换为数量；留空时按处理状态自动生成
        :param empty_text: 没有重复时的单行结论
        :return: 通知正文行
        """
        if not duplicates:
            return [empty_text] if empty_text else []
        lines = [heading.format(count=len(duplicates)) if heading else self.__heading_text(duplicates)]
        for item in list(duplicates)[:NOTIFY_ITEM_LIMIT]:
            lines.append(f"- {item.get('title')}")
        if len(duplicates) > NOTIFY_ITEM_LIMIT:
            lines.append(f"- 另有 {len(duplicates) - NOTIFY_ITEM_LIMIT} 部，请到插件详情页查看")
        return lines

    def __notify_auto_clean(self, duplicates: Sequence[Dict[str, Any]]) -> None:
        """
        发送自动整理完成通知：成功与失败数量及逐部结果。

        :param duplicates: 重复版本条目
        """
        lines = self.__clean_result_lines(duplicates, "自动整理完成", "自动")
        if lines:
            self.__post_notify("\n".join(lines))

    def __notify_manual_clean(
        self,
        handled: Sequence[Dict[str, Any]],
        failed: Sequence[Dict[str, Any]],
    ) -> None:
        """
        发送手动整理完成通知：成功与失败数量及逐部结果。

        :param handled: 清理成功的待清理项
        :param failed: 清理失败的待清理项
        """
        rows: List[Dict[str, Any]] = []
        for item in handled:
            rows.append({"title": item.get("title"), "status": "done"})
        for item in failed:
            rows.append({"title": item.get("title"), "status": "failed"})
        lines = self.__clean_result_lines(rows, "手动整理完成", "手动")
        if lines:
            self.__post_notify("\n".join(lines))

    @staticmethod
    def __clean_result_lines(
        rows: Sequence[Dict[str, Any]],
        heading: str,
        mode_text: str,
    ) -> List[str]:
        """
        渲染整理结果通知：本次整理多少部、成功多少、失败多少，逐部标注成功或失败。

        :param rows: 整理条目（title 与 status）
        :param heading: 通知首行标题
        :param mode_text: 整理方式文本，用于“本次自动/手动整理了”
        :return: 通知正文行；没有整理条目时返回空列表
        """
        if not rows:
            return []
        success: List[str] = []
        fail: List[str] = []
        for row in rows:
            title = str(row.get("title") or "").strip() or "未知影片"
            if row.get("status") == "done":
                if title not in success:
                    success.append(title)
            elif title not in fail:
                fail.append(title)
        unique = success + fail
        lines = [
            f"{heading}：本次{mode_text}整理了 {len(unique)} 部，"
            f"成功 {len(success)} 部，失败 {len(fail)} 部",
        ]
        for title in unique[:NOTIFY_ITEM_LIMIT]:
            lines.append(f"- {title}：{'成功' if title in success else '失败'}")
        if len(unique) > NOTIFY_ITEM_LIMIT:
            lines.append(f"- 另有 {len(unique) - NOTIFY_ITEM_LIMIT} 部，请到插件详情页查看")
        return lines

    def __post_notify(self, text: str, title: str = "【电影重复版本清理】") -> None:
        """
        发送插件通知，失败只记录日志。

        :param text: 通知正文
        :param title: 通知标题
        """
        try:
            self.post_message(
                mtype="插件",
                title=title,
                text=text,
            )
        except Exception as err:
            logger.warning(f"重复清理：发送通知失败 {err}")

    def __current_config(self, onlyonce: bool) -> Dict[str, Any]:
        """
        组装当前配置。

        :param onlyonce: 回写后的“立即运行一次”状态
        :return: 完整配置字典
        """
        return {
            "enabled": self._enabled,
            "onlyonce": onlyonce,
            "notify": self._notify,
            "realtime": self._realtime,
            "clean_mode": self._clean_mode,
            "show_sidebar_nav": self._show_sidebar_nav,
            "read_remux_records": self._read_remux_records,
            "clean_orphan_nfo": self._clean_orphan_nfo,
            "use_tmdb_poster": self._use_tmdb_poster,
            "enable_mkvtoolnix": self._enable_mkvtoolnix,
            "mkvtoolnix_dir": self._mkvtoolnix_dir,
            "delete_loser_torrent": self._delete_loser_torrent,
            "delete_winner_source": self._delete_winner_source,
            "cron": self._cron or "",
            "mappings": self._mappings,
            "exclude_paths": "\n".join(self._exclude_paths),
        }

    @staticmethod
    def __split_lines(value: Any) -> List[str]:
        """
        将多行文本或列表拆分为去重后的非空字符串列表。

        :param value: 原始配置值
        :return: 字符串列表
        """
        if not value:
            return []
        raw = value if isinstance(value, (list, tuple)) else re.split(r"[\r\n]+", str(value))
        result: List[str] = []
        for item in raw:
            text = str(item or "").strip()
            if text and text not in result:
                result.append(text)
        return result

    def __cleanup_source(self, entry: LibraryEntry) -> None:
        """
        按配置删除淘汰版本的源文件与下载任务。

        :param entry: 版本条目
        """
        record = getattr(entry, "record", None)
        if record is None:
            return
        if self._delete_loser_torrent:
            download_hash = str(getattr(record, "download_hash", "") or "").strip()
            downloader = str(getattr(record, "downloader", "") or "").strip()
            if download_hash and downloader:
                try:
                    from app.sdk.services import DownloaderHelper

                    DownloaderHelper().delete_torrents(downloader, [download_hash])
                    logger.info(f"重复清理：已删除下载任务 {downloader}:{download_hash}")
                except Exception as err:
                    logger.warning(f"重复清理：删除下载任务 {download_hash} 失败 {err}")
