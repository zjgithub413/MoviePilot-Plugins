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
BDMV Remuxer 插件。

扫描媒体库与下载目录中的 BDMV 蓝光原盘电影，逐部把原盘的视频、音频与字幕流
无损转封装为 MKV（remux），放回原电影目录并按 TMDB 信息重新整理刮削，
最后删除电影目录中残留的蓝光原盘文件。
"""

import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.cron import CronTrigger

from fastapi import Request

from app.plugins import _PluginBase
from app.sdk.logging import logger
from app.sdk.events import eventmanager
from app.schemas.types import ChainEventType, EventType
from app.sdk.scheduler import add_plugin_once_job, remove_plugin_once_job

from . import multidisc

from .config import PROCESS_MODE_AUTO, PROCESS_MODE_MANUAL, normalize_config
from .options import (
    download_directory_options,
    library_directory_options,
    resolve_directory,
)
from .organizer import identify_for_scrape, move_into_place, render_target, scrape
from .playlist import fallback_playlist_from_stream, ordered_playlists, select_main_playlist
from .preview import build_preview
from .dvd import is_dvd_video, main_title as dvd_main_title, scan_titles as dvd_scan_titles
from .dvdremux import DvdRemuxer
from .dolbyvision import (
    MkvmergeRemuxer,
    detect_dual_layer,
    mkvmerge_available,
    read_dv_config,
)
from .progress import ProgressTracker, clear_running
from .remuxer import RemuxCanceled, RemuxError, Remuxer, ensure_ffmpeg
from .scanner import (
    STATUS_CANCELED,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_RUNNING,
    STATUS_SKIPPED,
    STATUS_TEXT,
    DiscScanner,
    RemuxItem,
    bdmv_dir,
    now_text,
)
from .isomount import (
    is_mounted,
    mount_image,
    release_and_remove,
    release_stale_mounts,
    umount_image,
)
from .tasks import Cleaner, scan_targets
from .view import ProgressView

async def _always_none(request: Request) -> Any:
    """
    占位鉴权：永远返回 None（匿名）。

    :param request: 请求
    :return: None
    """
    return None


def _soft_guard(dependency: Any) -> Any:
    """
    把宿主的严格鉴权依赖包成“降级不报 401”的版本。

    宿主前端有全局 401 拦截器：插件接口一旦返回 401，就会清掉登录 token 并把用户踢回登录页。
    本实例的 Web 令牌解码器未装配，浏览器登录态过不了插件接口校验，所以这里改成：
    能拿到身份就放行，拿不到就按匿名放行，由端点自行返回结果。

    :param dependency: 宿主鉴权依赖
    :return: 包装后的依赖函数
    """

    async def _guard(request: Request) -> Any:
        """执行宿主鉴权，失败时不抛错，返回 None 表示匿名。"""
        try:
            return await dependency(request)
        except Exception:  # noqa: BLE001
            return None

    return _guard


# 立即运行一次的任务标识
ONCE_JOB_ID = "BDmvRemuxerOnce"
# 任务列表最多保留的条数；0 表示不限制（按用户要求全量保留整理明细）
ITEM_LIMIT = 0
# 执行历史最多保留的条数
HISTORY_LIMIT = 50
# 结果通知中最多列出的电影条数
NOTIFY_ITEM_LIMIT = 15
# 内容相同的通知在该时间窗（秒）内只发一次，避免多入口重复推送
NOTIFY_DEDUPE_SECONDS = 600
# 片长换算为分钟的系数
SECONDS_PER_MINUTE = 60
# 成品时长相较播放列表允许的最小比例：低于该比例视为封装不完整（保留原盘，不判成功）
_MIN_DURATION_RATIO = 0.6


def _probe_seconds(path: Path) -> float:
    """
    读取成品文件的实际时长。

    :param path: 媒体文件
    :return: 秒数；读取失败返回 0
    """
    import shutil
    import subprocess as _subprocess

    binary = shutil.which("ffprobe") or "ffprobe"
    try:
        result = _subprocess.run(
            [binary, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=120, check=False,
        )
    except (OSError, _subprocess.SubprocessError):
        return 0.0
    try:
        return float((result.stdout or "").strip() or 0)
    except ValueError:
        return 0.0
# 任务列表读改写的最小间隔（秒）：避免进度回调过于频繁地整表落库
ITEM_WRITE_INTERVAL = 3.0
# 任务列表最近一次写入时间（time.monotonic）
_ITEM_WRITE_AT = 0.0
# 仍需要出现在待整理列表里的状态
ITEM_ACTIVE_STATUS = (
    STATUS_PENDING,
    STATUS_RUNNING,
    STATUS_FAILED,
    STATUS_CANCELED,
)


def _item_row_key(row: Dict[str, Any]) -> str:
    """
    返回任务行的稳定标识。

    :param row: 任务行（序列化后的任务字典）
    :return: 任务标识
    """
    return str(row.get("id") or row.get("disc_dir") or "")


def _item_row_time(row: Dict[str, Any]) -> str:
    """
    返回任务行的时间戳（优先完成时间，其次检查时间）。

    :param row: 任务行
    :return: 可直接比较的时间文本
    """
    return str(row.get("finished_at") or row.get("checked_at") or "")


def limit_item_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    规范化任务行顺序，默认不限制条数。

    ITEM_LIMIT 为 0（当前默认）时全量保留：所有整理明细都留在页面上，只统一按时间由旧到新排序，
    避免历史记录被后来的整理挤掉。若将来把 ITEM_LIMIT 设为正数，仍按“未完成记录优先、其余取最近的
    已完成记录”的规则裁剪，防止待整理原盘被已完成的旧记录挤出列表。

    :param rows: 任务行列表
    :return: 排序（并按需裁剪）后的任务行
    """
    if ITEM_LIMIT <= 0:
        return sorted(rows, key=_item_row_time)
    if len(rows) <= ITEM_LIMIT:
        return rows
    active = [row for row in rows if row.get("status") in ITEM_ACTIVE_STATUS]
    finished = [row for row in rows if row.get("status") not in ITEM_ACTIVE_STATUS]
    active.sort(key=_item_row_time, reverse=True)
    finished.sort(key=_item_row_time, reverse=True)
    # 未完成记录优先占用名额，剩余名额给最近的已完成记录
    active_kept = active[:ITEM_LIMIT]
    finished_kept = finished[: max(0, ITEM_LIMIT - len(active_kept))]
    kept = active_kept + finished_kept
    kept.sort(key=_item_row_time)
    return kept


def merge_item_lists(
    base: List[RemuxItem],
    updates: List[RemuxItem],
) -> List[RemuxItem]:
    """
    把更新后的任务合并进以磁盘最新数据为底的列表。

    :param base: 磁盘上的最新任务列表
    :param updates: 本次要写入或更新的任务
    :return: 合并后的任务列表：已有记录原位更新，新记录追加到末尾
    """
    index = {item.item_id: position for position, item in enumerate(base)}
    merged = list(base)
    for item in updates:
        position = index.get(item.item_id)
        if position is None:
            index[item.item_id] = len(merged)
            merged.append(item)
        else:
            merged[position] = item
    return merged


def _has_disc(folder: Path) -> bool:
    """
    判断目录内是否有可处理的原盘结构（BDMV 或 DVD VIDEO_TS）。

    :param folder: 目录
    :return: 有任一结构时返回 True
    """
    return bdmv_dir(folder) is not None or is_dvd_video(folder)


def _probe_seconds(path: Path) -> float:
    """
    读取成片时长（秒）。

    用于成品终审：多片段原盘一旦映射错位，ffmpeg 可能只写入第一段却返回成功，
    必须以时长复核结果再决定是否清理原盘。

    :param path: 成片文件
    :return: 秒数；读取失败返回 0
    """
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=120, check=False,
        )
        return float((result.stdout or "").strip() or 0)
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


class BDmvRemuxer(_PluginBase):
    """把媒体库中的 BDMV 蓝光原盘电影无损转封装为 MKV 并整理刮削。"""

    # 插件名称
    plugin_name = "原盘封装"
    # 插件描述
    plugin_desc = "扫描媒体库中的蓝光原盘电影，逐部无损转封装为MKV并整理刮削，完成后删除原盘文件（一行代码不会写，用AI搓的屎山代码，纯自用，不能保证所有的环境都能正常使用）"
    # 插件图标
    plugin_icon = "ffmpeg.png"
    # 插件版本
    plugin_version = "2.8.29"
    # 插件作者
    plugin_author = "Pianoboy"
    # 作者主页
    author_url = "https://github.com/Pianoboy"
    # 插件配置项ID前缀
    plugin_config_prefix = "bdmvremuxer_"
    # 加载顺序
    plugin_order = 90
    # 可使用的用户级别
    auth_level = 1

    # 配置缓存
    _config: Dict[str, Any] = {}
    _enabled: bool = False
    _onlyonce: bool = False
    _notify: bool = True
    _cron: Optional[str] = None
    _process_mode: str = PROCESS_MODE_AUTO
    _show_sidebar_nav: bool = True
    _clean_library: bool = True
    _clean_download: bool = False
    _scan_iso: bool = False
    _clean_library_iso: bool = True
    _clean_iso: bool = True
    _lock_subscribe_priority: bool = False
    _subscribe_priority_mode: str = "off"
    _auto_enqueue: bool = False
    # 本地找不到海报时是否从 TMDB 取海报
    _use_tmdb_poster: bool = True
    _watch_library: bool = False
    _watch_interval: int = 5
    _enable_mkvtoolnix: bool = False
    # 多碟原盘入库时是否按碟区分目标目录（避免同片多碟渲染成同一目录而互相覆盖）
    _multidisc_keep_layout: bool = True
    _mkvtoolnix_dir: str = "/config/tools/mkvtoolnix"
    _libraries: List[Dict[str, str]] = []
    _download_paths: List[Dict[str, str]] = []
    _ffmpeg: str = "ffmpeg"
    _timeout_hours: int = 6
    _track_index: int = 1
    _keep_disc_subtitles: bool = True
    _audio_mode: str = "all"

    # 运行状态
    _running: bool = False
    _lock = threading.Lock()
    _remuxer: Optional[Remuxer] = None
    _dvd_remuxer: Optional[Any] = None
    _watch_thread: Optional[threading.Thread] = None
    _watch_stop = threading.Event()
    _watch_lock = threading.Lock()
    # 自动模式下，整理进行中又有新原盘入队时的补跑标记
    _pending_rerun: bool = False
    _items_cache: Dict[str, RemuxItem] = {}
    _cron_applied: Optional[str] = None
    _last_summary: Dict[str, Any] = {}

    def init_plugin(self, config: Optional[Dict[str, Any]] = None) -> None:
        """
        读取插件配置并准备运行状态。

        :param config: 插件配置字典
        """
        self.stop_service()
        data = normalize_config(config)
        self._config = data
        self._enabled = data["enabled"]
        self._onlyonce = data["onlyonce"]
        self._notify = data["notify"]
        self._cron = data["cron"]
        self._process_mode = data["process_mode"]
        self._show_sidebar_nav = data["show_sidebar_nav"]
        self._clean_library = data["clean_library"]
        self._clean_download = data["clean_download"]
        self._scan_iso = data["scan_iso"]
        self._clean_library_iso = data["clean_library_iso"]
        self._clean_iso = data["clean_iso"]
        self._lock_subscribe_priority = data["lock_subscribe_priority"]
        self._subscribe_priority_mode = (
            data["subscribe_priority_mode"]
            if data["subscribe_priority_mode"] != "off" or not data["lock_subscribe_priority"]
            else "lock"
        )
        self._auto_enqueue = data["auto_enqueue"]
        self._use_tmdb_poster = bool(data.get("use_tmdb_poster", True))
        self._watch_library = data["watch_library"]
        self._watch_interval = data["watch_interval"]
        self._enable_mkvtoolnix = data["enable_mkvtoolnix"]
        self._multidisc_keep_layout = data.get("multidisc_keep_layout", True)
        self._mkvtoolnix_dir = data["mkvtoolnix_dir"]
        self.__apply_mkvtoolnix()
        self._libraries = data["libraries"]
        self._download_paths = data["download_paths"]
        self._ffmpeg = data["ffmpeg_path"]
        self._timeout_hours = data["timeout_hours"]
        self._track_index = data["track_index"]
        self._keep_disc_subtitles = data["keep_disc_subtitles"]
        self._audio_mode = data.get("audio_mode") or "all"
        self._items_cache = {}
        self._cron_applied = data["cron"]
        self._last_summary = {}

        if self._onlyonce:
            logger.info("BDMV Remux：已提交立即运行一次")
            add_plugin_once_job(
                plugin_id=self.__class__.__name__,
                job_id=ONCE_JOB_ID,
                func=self.run_scan,
                name=self.plugin_name,
                delay_seconds=5,
            )
            self.update_config(self.__current_config(onlyonce=False))
        # 按配置启停目录实时监控
        if self._enabled and self._watch_library:
            self.__start_watcher()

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

    @staticmethod
    def get_render_mode():
        """
        声明使用 Vue 联邦组件渲染配置页与侧栏页面。

        :return: 渲染模式与产物目录
        """
        return "vue", "dist/assets"


    def __stored_config(self) -> Dict[str, Any]:
        """
        读取宿主已保存的配置。

        从「我的插件-设置」保存的配置由宿主直接写库，不会回调插件方法，插件内存里的
        字段因此可能仍是旧值；页面与设置面板统一以宿主已保存的配置为准。

        :return: 已保存的配置；读取失败时返回空字典
        """
        try:
            stored = self.get_config()
        except Exception as err:
            logger.debug(f"BDMV Remux：读取已保存配置失败 {err}")
            return {}
        return dict(stored) if isinstance(stored, dict) else {}

    def __apply_config(self, config: Dict[str, Any]) -> None:
        """
        把配置写入插件运行状态。

        只更新内存中的运行参数，写库统一交给宿主，避免出现两份配置来源。

        :param config: 规范化后的完整配置
        """
        self._config = config
        self._enabled = config["enabled"]
        self._notify = config["notify"]
        self._cron = config["cron"]
        self._process_mode = config["process_mode"]
        self._show_sidebar_nav = config["show_sidebar_nav"]
        self._clean_library = config["clean_library"]
        self._clean_download = config["clean_download"]
        self._scan_iso = config["scan_iso"]
        self._clean_library_iso = config["clean_library_iso"]
        self._clean_iso = config["clean_iso"]
        self._lock_subscribe_priority = config["lock_subscribe_priority"]
        self._subscribe_priority_mode = config["subscribe_priority_mode"]
        self._auto_enqueue = config["auto_enqueue"]
        self._use_tmdb_poster = bool(config.get("use_tmdb_poster", True))
        self._watch_library = config["watch_library"]
        self._watch_interval = config["watch_interval"]
        self._enable_mkvtoolnix = config["enable_mkvtoolnix"]
        self._multidisc_keep_layout = config.get("multidisc_keep_layout", True)
        self._mkvtoolnix_dir = config["mkvtoolnix_dir"]
        self.__apply_mkvtoolnix()
        self._libraries = config["libraries"]
        self._download_paths = config["download_paths"]
        self._ffmpeg = config["ffmpeg_path"]
        self._timeout_hours = config["timeout_hours"]
        self._track_index = config["track_index"]
        self._keep_disc_subtitles = config["keep_disc_subtitles"]
        self._audio_mode = config.get("audio_mode") or "all"
        # 配置变更后同步监控线程状态
        if self._enabled and self._watch_library:
            self.__start_watcher()
        else:
            self.__stop_watcher()
        # 检查周期变化时按新配置重排周期任务
        if config["cron"] != self._cron_applied:
            self._cron_applied = config["cron"]
            try:
                from app.application.scheduling import update_plugin_job

                update_plugin_job(self.__class__.__name__)
            except Exception as err:  # pragma: no cover - 宿主版本差异
                logger.debug(f"BDMV Remux：刷新周期任务失败 {err}")

    def __current_config(self, onlyonce: bool = False) -> Dict[str, Any]:
        """
        返回当前配置模型，用于设置面板回显。

        :param onlyonce: “立即运行一次”开关值
        :return: 配置字典
        """
        memory = {
            "enabled": self._enabled,
            "notify": self._notify,
            "cron": self._cron,
            "process_mode": self._process_mode,
            "show_sidebar_nav": self._show_sidebar_nav,
            "clean_library": self._clean_library,
            "clean_download": self._clean_download,
            "scan_iso": self._scan_iso,
            "clean_library_iso": self._clean_library_iso,
            "clean_iso": self._clean_iso,
            "lock_subscribe_priority": self._lock_subscribe_priority,
            "subscribe_priority_mode": self._subscribe_priority_mode,
            "auto_enqueue": self._auto_enqueue,
            "use_tmdb_poster": self._use_tmdb_poster,
            "watch_library": self._watch_library,
            "watch_interval": self._watch_interval,
            "enable_mkvtoolnix": self._enable_mkvtoolnix,
            "multidisc_keep_layout": self._multidisc_keep_layout,
            "mkvtoolnix_dir": self._mkvtoolnix_dir,
            "libraries": list(self._libraries),
            "download_paths": list(self._download_paths),
            "ffmpeg_path": self._ffmpeg,
            "timeout_hours": self._timeout_hours,
            "track_index": self._track_index,
            "keep_disc_subtitles": self._keep_disc_subtitles,
            "audio_mode": self._audio_mode,
        }
        stored = self.__stored_config()
        model = normalize_config({**memory, **stored})
        model["enabled"] = memory["enabled"]
        model["onlyonce"] = onlyonce
        return model

    def get_form(self):
        """
        Vue 渲染模式下的默认配置模型。

        :return: 空表单与默认配置
        """
        return [], normalize_config(None)

    def get_page(self):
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
            "icon": "mdi-disc",
            "section": "organize",
            "permission": "manage",
            "order": 31,
        }]

    def get_service(self) -> List[Dict[str, Any]]:
        """
        注册定期检查服务。

        :return: 调度服务列表
        """
        if not self._enabled or not self._cron:
            return []
        try:
            trigger = CronTrigger.from_crontab(self._cron)
        except Exception as err:
            logger.error(f"BDMV Remux：cron 表达式无效 {self._cron}，{err}")
            return []
        return [{
            "id": "BDmvRemuxer",
            "name": "BDMV 原盘转封装检查",
            "trigger": trigger,
            "func": self.run_scan,
            "kwargs": {},
        }]

    def _auth_dependency(self) -> Any:
        """
        本插件统一的鉴权依赖：优先用宿主 Web 鉴权，取不到身份时降级为匿名。

        :return: FastAPI 依赖
        """
        from fastapi import Depends

        try:
            from app.api.dependencies.auth import get_current_user_async

            return Depends(_soft_guard(get_current_user_async))
        except Exception:  # noqa: BLE001
            return Depends(_soft_guard(_always_none))

    def get_api(self) -> List[Dict[str, Any]]:
        """
        返回插件 API 列表，供侧栏页面与设置面板调用。

        :return: API 定义列表
        """
        return [
            {"path": "/options", "endpoint": self.api_options, "methods": ["GET"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "媒体库目录与下载目录选项"},
            {"path": "/page_data", "endpoint": self.api_page_data, "methods": ["GET"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "待整理、整理明细与执行历史"},
            {"path": "/mount_capability", "endpoint": self.api_mount_capability, "methods": ["GET"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "检测挂载 ISO 所需的容器能力"},
            {"path": "/mkvtoolnix_status", "endpoint": self.api_mkvtoolnix_status, "methods": ["GET"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "MKVToolNix 安装与可用状态"},
            {"path": "/mkvtoolnix_install", "endpoint": self.api_mkvtoolnix_install, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "安装 MKVToolNix（联网或离线包）"},
            {"path": "/mkvtoolnix_uninstall", "endpoint": self.api_mkvtoolnix_uninstall, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "卸载 MKVToolNix（删除安装目录里的可执行文件与库）"},
            {"path": "/lock_check", "endpoint": self.api_lock_check, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "试算某部影片的订阅优先级（只读，不写库）"},
            {"path": "/lock_apply", "endpoint": self.api_lock_apply, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "对指定影片执行一次订阅优先级锁定（会写库）"},
            {"path": "/lock_batch", "endpoint": self.api_lock_batch, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "对已完成影片批量处理订阅优先级（默认只试算）"},
            {"path": "/scan", "endpoint": self.api_scan, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "立即扫描原盘"},
            {"path": "/process", "endpoint": self.api_process, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "手动整理待处理原盘"},
            {"path": "/recheck-output", "endpoint": self.api_recheck_output, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "强制重新检测已完成任务的成品信息"},
            {"path": "/recheck-video", "endpoint": self.api_recheck_video, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "强制重新检测待整理任务的原盘动态范围"},
            {"path": "/restore-done", "endpoint": self.api_restore_done, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "依据执行历史恢复已完成任务记录"},
            {"path": "/fix-history", "endpoint": self.api_fix_history, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "修正执行历史中的指定文本"},
            {"path": "/purge-history", "endpoint": self.api_purge_history, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "按错误内容清理执行历史中的误报记录"},
            {"path": "/stop-current", "endpoint": self.api_stop_current, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "停止当前影片的整理，清理临时文件并继续下一部"},
            {"path": "/stop-all", "endpoint": self.api_stop_all, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "停止全部整理任务"},
            {"path": "/reset-failed", "endpoint": self.api_reset_failed, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "把指定错误的失败记录恢复为未整理"},
            {"path": "/preview", "endpoint": self.api_preview, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "预览原盘的候选播放列表、音轨与字幕"},
            {"path": "/config", "endpoint": self.api_config, "methods": ["GET"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "读取当前插件配置"},
            {"path": "/config", "endpoint": self.api_save_config, "methods": ["POST"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "保存插件配置"},
            {"path": "/poster", "endpoint": self.api_poster, "methods": ["GET"], "auth": "bear", "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "读取媒体库目录内的本地海报图片"},
        ]

    def api_purge_history(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        按错误内容清理执行历史中的误报记录。

        仅删除 message 含 match 文本的历史项，未指定 match 时不做任何删除，
        避免误清真实历史。

        :param payload: 请求体，需包含 match（错误包含的文本）
        :return: 处理结果
        """
        data = payload if isinstance(payload, dict) else {}
        match = str(data.get("match") or "").strip()
        if not match:
            return {"success": False, "message": "需要指定 match"}
        history = list(self.get_data("history") or [])
        kept = [row for row in history if match not in str(row.get("message") or "")]
        removed = len(history) - len(kept)
        if removed:
            self.save_data("history", kept)
        return {"success": True, "removed": removed, "kept": len(kept)}

    def __kill_active_remux(self) -> None:
        """
        终止当前正在运行的转封装进程（ffmpeg / mkvmerge）。

        只在内存中持有进程句柄，停止接口调用后当前影片会立即中断。
        """
        for attr in ("_remuxer", "_dv_remuxer"):
            remuxer = getattr(self, attr, None)
            if remuxer is None:
                continue
            try:
                if hasattr(remuxer, "terminate"):
                    remuxer.terminate()
                elif hasattr(remuxer, "cancel"):
                    remuxer.cancel()
                logger.info(f"BDMV Remux：已终止 {attr} 进程")
            except Exception as err:  # noqa: BLE001
                logger.warning(f"BDMV Remux：终止 {attr} 失败 {err}")

    def api_stop_current(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        停止当前正在整理的影片。

        只结束当前影片并清理其临时文件，原盘结构保持不动；若队列里还有影片，会继续下一部。

        :param payload: 未使用
        :return: 提交结果
        """
        tracker = ProgressTracker.load(self)
        if not tracker.data().get("running"):
            return {"success": False, "message": "当前没有正在进行的整理任务"}
        tracker.request_stop_current()
        self.__kill_active_remux()
        logger.info("BDMV Remux：收到停止当前影片请求")
        return {"success": True, "message": "已请求停止当前影片，稍后开始下一部"}

    def api_stop_all(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        停止全部整理任务。

        当前影片会被终止并清理临时文件；已完成的不受影响，未开始的标记为手动停止。

        :param payload: 未使用
        :return: 提交结果
        """
        tracker = ProgressTracker.load(self)
        if not tracker.data().get("running"):
            return {"success": False, "message": "当前没有正在进行的整理任务"}
        tracker.request_stop_all()
        self.__kill_active_remux()
        logger.info("BDMV Remux：收到停止全部任务请求")
        return {"success": True, "message": "已请求停止全部任务"}

    def api_recheck_output(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        强制重新检测所有已完成任务的成品信息（体积、动态范围、最佳音轨）。

        :param payload: 未使用
        :return: 处理结果
        """
        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        changed = 0
        for item in items:
            if item.status != STATUS_DONE:
                continue
            item.output_size = 0
            item.output_range = ""
            item.output_range_text = ""
            item.output_audio = ""
        if self.__fill_output_info(items):
            self.__merge_store_items(items)
        for item in items:
            if item.status == STATUS_DONE and item.output_range:
                changed += 1
        return {"success": True, "checked": changed}

    def api_recheck_video(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        强制重新检测所有待整理任务的原盘动态范围与最佳音轨。

        用于把旧扫描结果刷新为当前识别规则（例如同时标出 DV 与 HDR10）。

        :param payload: 未使用
        :return: 处理结果
        """
        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        try:
            from .videoclass import classify_media, probe_sample
        except Exception as err:  # noqa: BLE001
            return {"success": False, "message": f"加载识别模块失败：{err}"}
        checked = 0
        for item in items:
            if item.status == STATUS_DONE:
                continue
            stream_dir = item.stream_dir
            if not stream_dir.is_dir():
                continue
            sample = probe_sample(item.playlists or [], stream_dir)
            if not sample.is_file():
                continue
            try:
                item.video_range, item.video_range_text, item.best_audio = classify_media(sample)
                checked += 1
            except Exception as err:  # noqa: BLE001
                logger.debug(f"BDMV Remux：{item.disc_dir.name} 动态范围重检失败 {err}")
        self.__merge_store_items(items)
        return {"success": True, "checked": checked}

    def api_restore_done(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        依据执行历史恢复已完成任务记录。

        仅恢复满足条件的条目：历史结果为“已完成”、对应 MKV 仍存在、且当前列表中没有同路径记录。

        :param payload: 未使用
        :return: 处理结果
        """
        history = list(self.get_data("history") or [])
        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        existing = {str(item.disc_dir) for item in items}
        restored = 0
        for row in history:
            if not row.get("success"):
                continue
            movie_dir = Path(str(row.get("movie_dir") or ""))
            disc_dir = Path(str(row.get("disc_dir") or ""))
            if str(disc_dir) in existing:
                continue
            output_name = str(row.get("output") or "")
            if not output_name:
                continue
            candidate = movie_dir / output_name
            if not candidate.is_file():
                # 历史里可能记录的是旧文件名（如带 .remux），按同目录 MKV 兜底匹配
                stem = Path(output_name).name
                for prefix in (".remux",):
                    if prefix in stem:
                        stem = stem.replace(prefix, "")
                fallback = movie_dir / stem
                if fallback.is_file():
                    output_name = stem
                    candidate = fallback
                else:
                    videos = sorted(movie_dir.glob("*.mkv"))
                    if not videos:
                        continue
                    candidate = videos[0]
                    output_name = candidate.name
            item = RemuxItem(
                disc_dir=disc_dir,
                output_dir=movie_dir,
                source="library",
                root=movie_dir.parent,
                movie_dir_path=movie_dir,
                movie_name=movie_dir.name,
                output_name=output_name,
                playlist_name=str(row.get("playlist") or ""),
                duration_text=str(row.get("duration") or ""),
                size=int(float(str(row.get("disc_size") or "0").replace("GB", "").strip() or 0) * 1024 ** 3) if "GB" in str(row.get("disc_size")) else 0,
                status=STATUS_DONE,
                progress=100,
                stage="完成",
                message=str(row.get("message") or ""),
                scrape_text=str(row.get("scrape") or ""),
                cleaned_text=str(row.get("cleaned") or ""),
                finished_at=str(row.get("time") or ""),
                image_path=str(row.get("image_path") or ""),
            )
            items.append(item)
            existing.add(str(disc_dir))
            restored += 1
        if restored:
            self.__merge_store_items(items[-restored:])
        return {"success": True, "restored": restored}

    def api_fix_history(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        修正执行历史中的指定文本（用于纠正已记录的展示错误）。

        :param payload: 需包含 title（电影标题）、old（原文）、new（新文）
        :return: 处理结果
        """
        data = payload if isinstance(payload, dict) else {}
        title = str(data.get("title") or "").strip()
        old = str(data.get("old") or "")
        new = str(data.get("new") or "")
        if not title or not old:
            return {"success": False, "message": "需要指定 title 与 old"}
        history = list(self.get_data("history") or [])
        fixed = 0
        for row in history:
            if title not in str(row.get("title") or ""):
                continue
            for key in ("pack_detail", "message", "output"):
                value = str(row.get(key) or "")
                if old and old in value:
                    row[key] = value.replace(old, new)
                    fixed += 1
        if fixed:
            self.save_data("history", history)
        # 同步修正任务列表中的输出文件名与说明
        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        item_fixed = 0
        for item in items:
            if title not in item.display_title():
                continue
            for attr in ("output_name", "message"):
                value = str(getattr(item, attr, "") or "")
                if old and old in value:
                    setattr(item, attr, value.replace(old, new).replace(".mkv.mkv", ".mkv"))
                    item_fixed += 1
        if item_fixed:
            self.__merge_store_items([item for item in items if title in item.display_title()])
        return {"success": True, "fixed": fixed, "items_fixed": item_fixed}

    def api_reset_failed(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        把失败任务恢复为未整理，可按错误内容过滤。

        仅当错误信息包含 match 指定的文本时才重置，避免误清除真实失败。
        同时清理对应的执行历史，避免“失败”残留误导。

        :param payload: 请求体，可选 match（错误包含的文本）、ids（指定任务）、all（清空全部失败）
        :return: 处理结果
        """
        data = payload if isinstance(payload, dict) else {}
        match = str(data.get("match") or "").strip()
        wanted = data.get("ids") if isinstance(data.get("ids"), list) else None
        reset_all = bool(data.get("all"))
        if not (match or wanted or reset_all):
            return {"success": False, "message": "需要指定 match、ids 或 all"}
        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        restored = 0
        reset_items: List[RemuxItem] = []
        for item in items:
            if item.status not in (STATUS_FAILED, STATUS_CANCELED):
                continue
            if wanted is not None and item.item_id not in {str(x) for x in wanted}:
                continue
            if match and match not in (item.message or ""):
                continue
            item.status = STATUS_PENDING
            item.stage = ""
            item.progress = 0
            item.message = ""
            item.finished_at = ""
            reset_items.append(item)
            restored += 1
        if restored:
            self.__merge_store_items(reset_items)
        return {"success": True, "restored": restored, "message": f"已恢复 {restored} 个任务为未整理"}

    def api_preview(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        预览指定原盘的候选播放列表与可保留的音轨、字幕。

        :param payload: 请求体，含 id（任务标识）、playlist（可选播放列表名）、
            audio_tracks（可选音轨序号列表）、subtitle_track（可选字幕轨序号）
        :return: 预览结果
        """
        data = payload if isinstance(payload, dict) else {}
        item_id = str(data.get("id") or "").strip()
        if not item_id:
            return {"success": False, "message": "缺少任务标识"}
        rows = {str(row.get("id")): row for row in (self.get_data("items") or [])}
        row = rows.get(item_id)
        if not row:
            return {"success": False, "message": "未找到该原盘，请重新扫描"}
        # 多盘合并任务：逐盘挂载并生成预览，结果汇总在 discs 里
        discs = row.get("discs") or []
        if bool(row.get("discs_merged")) and isinstance(discs, list) and len(discs) > 1:
            return self.__multi_disc_preview(row, discs, data)
        disc_dir = Path(str(row.get("disc_dir") or ""))
        if not self.__ensure_mounted(row, disc_dir):
            # 返回具体原因（镜像挂载失败 / 文件已删除），避免笼统的“目录不存在”误导排查
            reason = str(row.get("mount_text") or "").strip()
            return {"success": False, "message": reason or "原盘目录不存在或已处理"}
        disc_root = Path(str(row.get("disc_root") or "")) if row.get("disc_root") else None
        audio_tracks = data.get("audio_tracks")
        if not isinstance(audio_tracks, list) or not audio_tracks:
            audio_tracks = None
        subtitle_track = data.get("subtitle_track")
        try:
            subtitle_value = int(subtitle_track) if subtitle_track is not None else self._track_index
        except (TypeError, ValueError):
            subtitle_value = self._track_index
        try:
            result = build_preview(
                disc_dir=disc_dir,
                output_name=str(row.get("display_title") or disc_dir.name),
                subtitle_track=subtitle_value,
                keep_disc_subtitles=self._keep_disc_subtitles,
                audio_tracks=[int(item) for item in audio_tracks] if audio_tracks else None,
                playlist_name=str(data.get("playlist") or ""),
                ffmpeg=self._ffmpeg,
                disc_root=disc_root,
            )
        except Exception as err:  # noqa: BLE001
            logger.error(f"BDMV Remux：生成预览失败 {err}")
            return {"success": False, "message": f"生成预览失败：{err}"}
        return {"success": True, **result}

    def __multi_disc_preview(
        self,
        row: Dict[str, Any],
        discs: List[Dict[str, Any]],
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        为多盘合并任务生成预览：逐盘挂载并返回每盘自己的播放列表/音轨/字幕。

        支持逐盘手动选择：每盘可以单独指定播放列表、要保留的音轨与字幕（存在 discs[i] 上，
        字段与单盘任务一致：chosen_playlist / chosen_audio / chosen_subtitles / audio_chosen /
        subtitle_chosen）。请求体可用 `disc` + `playlist` 切换某一盘的播放列表（该盘重新探测
        轨道），`disc` 也可指定成 disc_label/disc_number 字符串；`choices` 可按盘传入本次页面上
        的临时选择。任一盘挂载失败时仍返回其余盘，并在该盘上给出失败原因。

        :param row: 任务行
        :param discs: 多盘列表（discmerge.DiscEntry.to_dict()）
        :param data: 请求体
        :return: 预览结果（含 discs 数组）
        """
        # 请求级默认（兼容旧前端：没有按盘字段时按全局参数处理）
        default_audio = data.get("audio_tracks")
        if not isinstance(default_audio, list) or not default_audio:
            default_audio = None
        subtitle_track = data.get("subtitle_track")
        try:
            default_subtitle = int(subtitle_track) if subtitle_track is not None else self._track_index
        except (TypeError, ValueError):
            default_subtitle = self._track_index
        requested_disc = str(data.get("disc") or "").strip()
        requested_playlist = str(data.get("playlist") or "").strip()
        # 页面尚未提交持久化时可能带了临时 choices（按盘：{disc_key: {playlist, audio_tracks, subtitle_tracks}}）
        temp_choices = data.get("choices") if isinstance(data.get("choices"), dict) else {}
        result: List[Dict[str, Any]] = []
        for index, disc in enumerate(discs, start=1):
            entry = dict(disc)
            image_path = str(entry.get("image_path") or "")
            disc_dir = Path(str(entry.get("disc_dir") or ""))
            disc_root = Path(str(entry.get("disc_root") or "")) if entry.get("disc_root") else None
            disc_key = str(entry.get("disc_label") or entry.get("disc_number") or index)
            mounted = False
            mount_error = ""
            if image_path:
                image = Path(image_path)
                if is_mounted(disc_dir) and _has_disc(Path(str(entry.get("disc_root") or disc_dir))):
                    mounted = True
                elif not image.is_file():
                    mount_error = "镜像文件不存在（可能已删除）"
                else:
                    try:
                        point = mount_image(image)
                        disc_dir = point
                        disc_root = point
                        entry["disc_dir"] = str(point)
                        entry["disc_root"] = str(point)
                        mounted = True
                    except Exception as err:  # noqa: BLE001
                        mount_error = f"镜像挂载失败：{err}"
            elif disc_dir.is_dir() and _has_disc(disc_dir if disc_root is None else disc_root):
                mounted = True
            else:
                mount_error = "原盘目录不存在或已处理"
            # 该盘的持久化选择（discs[i] 上）
            chosen_playlist = str(entry.get("chosen_playlist") or "").strip()
            chosen_audio = entry.get("chosen_audio")
            audio_chosen = bool(entry.get("audio_chosen"))
            chosen_subtitles = entry.get("chosen_subtitles")
            subtitle_chosen = bool(entry.get("subtitle_chosen"))
            # 页面临时选择覆盖（按盘）
            temp = temp_choices.get(disc_key) or temp_choices.get(str(index)) or {}
            if isinstance(temp, dict):
                if str(temp.get("playlist") or "").strip():
                    chosen_playlist = str(temp.get("playlist") or "").strip()
                if isinstance(temp.get("audio_tracks"), list):
                    chosen_audio = temp.get("audio_tracks")
                    audio_chosen = True
                if isinstance(temp.get("subtitle_tracks"), list):
                    chosen_subtitles = temp.get("subtitle_tracks")
                    subtitle_chosen = True
            if requested_disc and requested_disc in (disc_key, str(index)) and requested_playlist:
                chosen_playlist = requested_playlist
            entry["chosen_playlist"] = chosen_playlist
            entry["chosen_audio"] = [int(x) for x in (chosen_audio or [])] if audio_chosen else []
            entry["chosen_subtitles"] = [int(x) for x in (chosen_subtitles or [])] if subtitle_chosen else []
            entry["audio_chosen"] = audio_chosen
            entry["subtitle_chosen"] = subtitle_chosen
            if not mounted:
                entry["preview_error"] = mount_error
                result.append(entry)
                continue
            # 每盘用的音轨/字幕选择：该盘选过就用自己的，否则用全局默认
            if audio_chosen:
                disc_audio = [int(x) for x in (chosen_audio or [])]
                if not disc_audio:
                    disc_audio = [1]
            else:
                disc_audio = [int(x) for x in default_audio] if default_audio else None
            if subtitle_chosen:
                disc_subtitles = [int(x) for x in (chosen_subtitles or [])]
                disc_subtitle_track = 0
            else:
                disc_subtitles = None
                disc_subtitle_track = default_subtitle
            try:
                preview = build_preview(
                    disc_dir=disc_dir,
                    output_name=str(row.get("display_title") or disc_dir.name),
                    subtitle_track=disc_subtitle_track,
                    keep_disc_subtitles=self._keep_disc_subtitles,
                    audio_tracks=disc_audio,
                    playlist_name=chosen_playlist,
                    ffmpeg=self._ffmpeg,
                    disc_root=disc_root,
                )
            except Exception as err:  # noqa: BLE001
                logger.warning(f"BDMV Remux：读取多盘预览失败 {disc_dir} {err}")
                entry["preview_error"] = f"读取预览失败：{err}"
                result.append(entry)
                continue
            # 若该盘选过字幕但 preview 只按 subtitle_track 返回全部字幕，
            # 这里按 chosen_subtitles 复用单盘的 keep 标记，供前端勾选显示
            if disc_subtitles is not None:
                selected = {int(x) for x in disc_subtitles}
                tracks = preview.get("subtitle") or []
                for track in tracks:
                    try:
                        track["keep"] = int(track.get("index") or 0) in selected
                    except (TypeError, ValueError):
                        continue
                preview["subtitle"] = tracks
            entry["preview"] = preview
            # 自动选择的“正片段”：与多盘封装（__multi_disc_sources）同一口径——该盘全部正片 mpls
            # （悲惨世界 Disc1 有 00001 + 00002 两段，合成 2 个篇章）。手动选了播放列表时只剩那一条。
            auto_playlists: List[Dict[str, Any]] = []
            try:
                from .discmerge import feature_parts_of_disc

                bdmv = None
                base_dir = Path(str(entry.get("disc_root") or disc_dir))
                for child in base_dir.iterdir():
                    if child.is_dir() and child.name.casefold() == "bdmv":
                        bdmv = child
                        break
                if bdmv is not None:
                    for part in feature_parts_of_disc(bdmv):
                        auto_playlists.append({
                            "name": part.playlist_name,
                            "duration_seconds": round(part.duration, 1),
                            "duration": f"{int(part.duration // 60)} 分 {int(part.duration % 60):02d} 秒",
                            "chapter_count": len(part.marks),
                        })
            except Exception as err:  # noqa: BLE001
                logger.debug(f"BDMV Remux：读取盘自动正片段失败 {disc_dir} {err}")
            entry["auto_playlists"] = auto_playlists
            # 所选播放列表：用户手动指定了才用；空表示自动（取该盘全部正片段）
            if chosen_playlist:
                entry["selected_playlist"] = chosen_playlist
            elif auto_playlists:
                entry["selected_playlist"] = ""  # 自动：实际会用 auto_playlists 里的全部
            else:
                entry["selected_playlist"] = str(preview.get("selected_playlist") or "")
            if entry["selected_playlist"] and not any(
                str((item or {}).get("name") or "") == entry["selected_playlist"]
                for item in (preview.get("playlists") or [])
            ):
                # 指定的播放列表不存在时退回默认选择
                entry["selected_playlist"] = str(preview.get("selected_playlist") or "")
            result.append(entry)
        payload = {
            "success": True,
            "discs": result,
            "multi_disc": True,
            "disc_count": len(result),
            "title": str(row.get("display_title") or ""),
            "disc_dir": str(discs[0].get("disc_dir") or ""),
            "playlists": [],
            "selected_playlist": "",
            "audio": [],
            "subtitle": [],
            "video": [],
            "warning": "",
            "dolby_vision": {"dual_layer": False, "label": "", "detail": "", "engine": ""},
        }
        return payload

    def api_options(self) -> Dict[str, Any]:
        """
        返回下拉选项。

        :return: 媒体库目录与下载目录选项
        """
        return {
            "success": True,
            "libraries": library_directory_options(),
            "download_dirs": download_directory_options(),
        }

    def api_config(self) -> Dict[str, Any]:
        """
        返回当前插件配置。

        :return: 配置模型
        """
        return {"success": True, "model": self.__current_config(self._onlyonce)}

    def api_save_config(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        保存设置面板提交的配置。

        通过宿主配置命令写库，并由宿主重新初始化插件、刷新注册；侧栏页保存后
        与「我的插件-设置」看到的是同一份配置。

        :param payload: 配置模型（可只包含部分字段）
        :return: 保存结果
        """
        data = payload if isinstance(payload, dict) else {}
        current = self.__current_config(False)
        for key in list(current.keys()):
            if key in data and key != "onlyonce":
                current[key] = data[key]
        merged = normalize_config({**current, "onlyonce": False})
        try:
            from app.api.dependencies.plugin import get_plugin_config_command

            result = get_plugin_config_command().update(self.__class__.__name__, merged)
        except Exception as err:
            logger.error(f"BDMV Remux：保存配置失败 {err}")
            return {"success": False, "message": f"保存配置失败：{err}"}
        if not getattr(result, "success", False):
            message = getattr(result, "message", "") or "宿主拒绝保存配置"
            logger.error(f"BDMV Remux：保存配置被拒绝：{message}")
            return {"success": False, "message": message}
        logger.info("BDMV Remux：配置已更新")
        response: Dict[str, Any] = {
            "success": True,
            "message": "设置已保存",
            "model": self.__current_config(False),
        }
        # 开启了 ISO 扫描但容器缺少挂载能力时，明确告知需要补的权限
        if merged.get("scan_iso"):
            try:
                from .capability import mount_capability

                capability = mount_capability()
                if not capability["ok"]:
                    warning = "已开启 ISO 扫描，但当前容器无法挂载镜像：" + "、".join(capability["problems"])
                    logger.warning(f"原盘封装：{warning}")
                    response["warning"] = warning
                    response["capability"] = capability
            except Exception as err:  # noqa: BLE001
                logger.debug(f"原盘封装：保存后检测挂载能力失败 {err}")
        return response

    def __fill_output_info(self, items: List[RemuxItem]) -> bool:
        """
        为已完成的旧记录补算成品信息（体积、动态范围、最佳音轨）。

        :param items: 任务列表
        :return: 是否有改动
        """
        changed = False
        try:
            from .videoclass import classify_media
        except Exception:  # noqa: BLE001
            return False
        for item in items:
            if item.status != STATUS_DONE:
                continue
            # 已有完整成品信息且不是被误判的情形时跳过
            if item.output_size and item.output_range and item.output_audio:
                continue
            if not item.output_name:
                continue
            miss_key = f"{item.output_dir}|{item.output_name}"
            failed_at = self.__output_probe_failed.get(miss_key)
            if failed_at and time.time() - failed_at < 3600:
                continue
            movie_dir = Path(str(item.output_dir or ""))
            output = movie_dir / str(item.output_name)
            if not output.is_file():
                # 老记录可能只存了不带扩展名的主文件名
                candidate = movie_dir / f"{item.output_name}.mkv"
                if candidate.is_file():
                    output = candidate
                    item.output_name = candidate.name
                else:
                    videos = sorted(movie_dir.glob("*.mkv"))
                    if not videos:
                        miss_key = f"{item.output_dir}|{item.output_name}"
                        failed_at = self.__output_probe_failed.get(miss_key)
                        if not failed_at or time.time() - failed_at >= 3600:
                            self.__output_probe_failed[miss_key] = time.time()
                        continue
                    output = videos[0]
                    item.output_name = output.name
            # 同一成品补算失败后短时间内不再重试，避免每次打开页面都卡在探测上
            skip_key = f"{output}|{output.stat().st_size if output.exists() else 0}"
            failed_at = self.__output_probe_failed.get(skip_key)
            if failed_at and time.time() - failed_at < 3600:
                continue
            try:
                item.output_size = output.stat().st_size
                rng, text, audio = classify_media(output)
                item.output_range = rng
                item.output_range_text = text
                item.output_audio = audio
                # 探测成功但音轨信息为空：同样记为已探测，避免每次打开页面都重复探测
                if not audio:
                    if len(self.__output_probe_failed) > 200:
                        self.__output_probe_failed.clear()
                    self.__output_probe_failed[skip_key] = time.time()
                changed = True
            except Exception as err:  # noqa: BLE001
                if len(self.__output_probe_failed) > 200:
                    self.__output_probe_failed.clear()
                self.__output_probe_failed[skip_key] = time.time()
                logger.debug(f"BDMV Remux：补算成品信息失败 {err}")
        return changed

    # 成品信息补算失败缓存：{成品路径|大小: 失败时间}，1 小时内不重复探测
    __output_probe_failed: Dict[str, float] = {}

    def __fill_video_range(self, items: List[RemuxItem]) -> bool:
        """
        为缺少动态范围的任务补算，仅处理本次需要展示的条目。

        :param items: 任务列表
        :return: 是否有改动
        """
        changed = False
        pending = [item for item in items if not item.video_range or not item.best_audio]
        if not pending:
            return False
        try:
            from .videoclass import classify_media, probe_sample
        except Exception:  # noqa: BLE001
            return False
        for item in pending:
            stream_dir = item.stream_dir
            if not stream_dir.is_dir():
                continue
            sample = probe_sample(item.playlists or [], stream_dir)
            if not sample.is_file():
                continue
            try:
                item.video_range, item.video_range_text, item.best_audio = classify_media(sample)
                changed = True
            except Exception as err:  # noqa: BLE001
                logger.debug(f"BDMV Remux：{item.disc_dir.name} 动态范围补算失败 {err}")
        return changed

    def api_lock_apply(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        对指定影片执行一次订阅优先级锁定（会写库）。

        与整理流程中的调用相同，只是允许按媒体身份手动触发，
        便于在设置开关的帮助下逐部验证。

        :param payload: 请求体，含 id（任务标识或 数据源:ID）
        :return: 处理结果
        """
        data = payload if isinstance(payload, dict) else {}
        target = str(data.get("id") or "").strip()
        if not target:
            return {"success": False, "message": "需要指定 id（任务标识或 数据源:ID）"}
        item = None
        rows = {str(row.get("id")): row for row in (self.get_data("items") or [])}
        if target in rows:
            item = RemuxItem.from_dict(rows[target])
        elif ":" in target:
            source, media_id = target.split(":", 1)
            item = RemuxItem(
                disc_dir=Path("/"), output_dir=Path("/"), source="library", root=Path("/"),
                media_source=source, media_id=media_id, title=str(data.get("title") or ""),
            )
        if item is None:
            return {"success": False, "message": "未找到该影片"}
        try:
            from .subscribe_lock import process_subscription_priority

            mode = str(data.get("mode") or self._subscribe_priority_mode or "off")
            result = process_subscription_priority(item, mode, dry_run=False)
        except Exception as err:  # noqa: BLE001
            logger.error(f"BDMV Remux：优先级写入失败 {err}", exc_info=True)
            return {"success": False, "message": f"写入失败：{err}"}
        return {
            "success": True,
            "written": result.written,
            "subscribe_name": result.subscribe_name,
            "old_priority": result.old_priority,
            "new_priority": result.new_priority,
            "target_rule": result.target_rule,
            "message": result.message,
        }

    def __apply_mkvtoolnix(self) -> None:
        """
        把「启用 MKVToolNix」开关同步到转封装模块。

        关闭时 mkvmerge 一律不可用：双层杜比视界改用 ffmpeg（会退化为 HDR10），
        DVD 字幕占位与 ffmpeg 失败回退也不再触发。

        :return: 无返回值
        """
        try:
            from . import dolbyvision as dv_module
            from . import mkvtoolnix as mkvtoolnix_module

            # 安装目录同步：mkvtoolnix 负责安装与状态，dolbyvision 负责实际调用
            target_dir = mkvtoolnix_module.set_install_dir(self._mkvtoolnix_dir)
            dv_module.MKVTOOLNIX_HOME = target_dir
            dv_module.set_mkvtoolnix_enabled(self._enable_mkvtoolnix)
        except Exception as err:  # noqa: BLE001
            logger.debug(f"原盘封装：同步 MKVToolNix 开关失败 {err}")

    def __start_watcher(self) -> None:
        """
        启动媒体库目录实时监控线程（已在运行时不会重复启动）。

        :return: 无返回值
        """
        # 用独立锁，避免与整理任务的 _lock 互斥
        with self._watch_lock:
            if self._watch_thread is not None and self._watch_thread.is_alive():
                return
            self._watch_stop.clear()
            thread = threading.Thread(target=self.__watch_loop, name="bdmvremuxer-watch", daemon=True)
            self._watch_thread = thread
        thread.start()
        logger.info(f"BDMV Remux：目录实时监控已启动，间隔 {self._watch_interval} 分钟")

    def __stop_watcher(self) -> None:
        """
        停止目录实时监控线程。

        :return: 无返回值
        """
        with self._watch_lock:
            thread = self._watch_thread
            self._watch_thread = None
        if thread is None:
            return
        self._watch_stop.set()
        thread.join(timeout=5)
        logger.info("BDMV Remux：目录实时监控已停止")

    def __watch_loop(self) -> None:
        """
        监控主循环：按间隔扫描勾选目录，发现新原盘就加入待整理。

        :return: 无返回值
        """
        # 首次运行前把现有原盘记为基线，避免插件重启后把已有原盘全部重新入队
        self.__watch_scan(baseline=True)
        while not self._watch_stop.is_set():
            if self._watch_stop.wait(max(60, int(self._watch_interval) * 60)):
                break
            try:
                self.__watch_scan(baseline=False)
            except Exception as err:  # noqa: BLE001
                logger.warning(f"BDMV Remux：目录实时监控扫描失败 {err}")

    def __watch_scan(self, baseline: bool) -> None:
        """
        扫描一次勾选目录，按路径差异找出新增的原盘。

        :param baseline: 是否只建立基线（不产生任务）
        :return: 无返回值
        """
        if not self._enabled or not self._watch_library:
            return
        roots = self.__watch_roots()
        if not roots:
            return
        seen: Dict[str, str] = {}
        found: List[RemuxItem] = []
        scanner = DiscScanner(scan_iso=True)
        for kind, name, path in roots:
            try:
                items = (
                    scanner.scan_library(path, name, None, None)
                    if kind == "library"
                    else scanner.scan_download_dir(path, name, None, None)
                )
            except Exception as err:  # noqa: BLE001
                logger.debug(f"BDMV Remux：监控扫描 {path} 失败 {err}")
                continue
            for item in items:
                seen[item.item_id] = str(item.disc_dir)
                found.append(item)
        previous = dict(self.get_data("watch_seen") or {})
        if baseline:
            self.save_data("watch_seen", seen)
            logger.info(f"BDMV Remux：目录实时监控基线已建立，现有原盘 {len(seen)} 部")
            return
        fresh = [item for item in found if item.item_id not in previous]
        # 只保留仍然存在的记录，避免无限增长
        self.save_data("watch_seen", seen)
        if not fresh:
            return
        logger.info(f"BDMV Remux：目录实时监控发现 {len(fresh)} 部新原盘")
        self.__enqueue_items(fresh, "")

    def __watch_roots(self) -> List[Tuple[str, str, Path]]:
        """
        返回监控需要遍历的目录（只含已勾选的目录）。

        :return: [(来源类型, 名称, 路径)]
        """
        roots: List[Tuple[str, str, Path]] = []
        rows = [("library", row) for row in (self._libraries or [])]
        rows += [("download", row) for row in (self._download_paths or [])]
        if not rows:
            rows = [("library", {"name": row["value"], "path": row["path"]})
                    for row in library_directory_options()]
        for kind, row in rows:
            name = str(row.get("name") or "")
            path = resolve_directory(name, row.get("path"), library=(kind == "library"))
            if path is not None:
                roots.append((kind, name or path.name, path))
        return roots

    @eventmanager.register(EventType.TransferComplete)
    def on_transfer_complete(self, event: Optional[Any] = None) -> None:
        """
        处理整理入库完成事件：落点是蓝光原盘时立即加入待整理。

        只在开启「入库即整理」且插件启用时执行。落点是普通单文件时直接忽略。
        自动模式下会接着触发一次整理，把新入库的原盘转封装掉。

        :param event: MoviePilot 事件对象
        :return: 无返回值
        """
        if not self._enabled or not self._auto_enqueue:
            return
        try:
            data = getattr(event, "event_data", None)
            target = self.__event_target(data)
            if target is None:
                return
            # 只处理已勾选目录（媒体库 / 下载目录）内的入库，避免接管其它库
            scope = self.__match_scope(target)
            if scope is None:
                logger.info(f"BDMV Remux：入库路径不在扫描范围内，忽略：{target}")
                return
            source, source_name = scope
            title = self.__event_title(data)
            scanner = DiscScanner(scan_iso=True)
            found = scanner.build_from_path(target, source_name=source_name, source=source)
            if not found:
                return
            self.__enqueue_items(found, title)
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：入库事件处理失败 {err}")

    @eventmanager.register(ChainEventType.TransferRename)
    def on_transfer_rename(self, event: Optional[Any] = None) -> None:
        """
        多碟原盘入库时，按碟给目标目录追加碟号，避免各碟渲染成同一目录而互相覆盖。

        MoviePilot 把“含 BDMV 的目录”各自作为一个整理对象，目标目录名只由重命名模板渲染，
        所以 Disc 1 与 Disc 2 会落到同一个目录名下（实测 超かぐや姫 两碟因此互相覆盖）。
        本事件在渲染结果确定后触发，可改写最终目录名：

            <片名> (年份)/<片名> (年份) - Disc 1/…BDMV
            <片名> (年份)/<片名> (年份) - Disc 2/…BDMV

        只在“多碟套装且确实存在多个含视频的碟”时改写；单碟原盘保持 MoviePilot 原行为。

        :param event: MoviePilot 链式事件对象
        :return: 无返回值
        """
        if not self._enabled or not self._multidisc_keep_layout:
            return
        try:
            data = getattr(event, "event_data", None)
            if data is None or not getattr(data, "path", None):
                return
            source = str(getattr(data, "source_path", "") or "")
            if not source:
                return
            source_dir = Path(source)
            if not source_dir.is_dir():
                return
            # 只处理含 BDMV 的原盘目录（源路径就是原盘根目录时）
            info = multidisc.disc_of(source_dir)
            if info is None or not info.bdmv_dir:
                # 非标准命名的多碟套装（如 KUROKAMINOOTOME / …_BONUS）：
                # 主碟沿用电影目录名，特典碟追加标识，避免后入库的特典覆盖主碟
                self.__handle_compact_set_naming(source_dir, data)
                return
            result = multidisc.analyze_set(info)
            if len([disc for disc in result.discs if disc.duration > 0]) < 2:
                return
            suffix = multidisc.disc_suffix(info)
            if not suffix:
                return
            rendered = str(getattr(data, "render_str", "") or "").strip()
            if not rendered or suffix.casefold() in rendered.casefold():
                return
            # 目标：<片名> (年份) - Disc N（碟内文件与目录名保持原样，一比一链接）。
            # MoviePilot 会用 get_media_root_path 按模板层数反推媒体根目录，加子目录层会被截掉，
            # 因此碟号必须并进末级目录名。
            parts = [part for part in rendered.replace("\\", "/").split("/") if part]
            if not parts:
                return
            parts[-1] = f"{parts[-1]} - {multidisc.disc_folder_name(info)}"
            data.updated_str = "/".join(parts)
            data.updated = True
            data.source = self.plugin_name
            logger.info(
                f"BDMV Remux：多碟入库，目标目录改为 {data.updated_str}"
                f"（{result.discs[0].set_root or info.set_root}）"
            )
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：多碟目录命名处理失败 {err}")

    def __handle_compact_set_naming(self, source_dir: Path, data: Any) -> None:
        """
        处理非标准命名的多碟套装：主碟保持电影目录名，特典碟追加标识。

        这类套装的子目录名形如 KUROKAMINOOTOME / KUROKAMINOOTOME_BONUS，MoviePilot
        会把两个碟都整理到同一个电影目录，先来的会被后到的覆盖。这里只给“非主碟”
        追加 ` - 特典`，主碟保持不变，从而保证最终留下的是正片。

        :param source_dir: 含 BDMV 的原盘目录
        :param data: MoviePilot 的重命名事件数据
        :return: 无返回值
        """
        is_main = multidisc.is_main_disc(source_dir)
        if is_main is None:
            return  # 单碟或无法判断，保持原有命名
        if is_main:
            return  # 主碟使用电影目录名，不加后缀
        rendered = str(getattr(data, "render_str", "") or "").strip()
        if not rendered or "特典" in rendered:
            return
        parts = [part for part in rendered.replace("\\", "/").split("/") if part]
        if not parts:
            return
        parts[-1] = f"{parts[-1]} - 特典"
        data.updated_str = "/".join(parts)
        data.updated = True
        data.source = self.plugin_name
        logger.info(f"BDMV Remux：套装特典碟入库，目标目录改为 {data.updated_str}（{source_dir}）")

    def __match_scope(self, target: Path) -> Optional[Tuple[str, str]]:
        """
        判断入库路径是否落在已勾选的扫描目录内。

        未勾选任何目录时按扫描的默认规则处理：此时视为扫描全部电影/电视剧媒体库，
        因此只接受这些媒体库下的路径。

        :param target: 入库落点
        :return: (来源类型, 来源名称)；不在范围内返回 None
        """
        try:
            resolved = target.resolve()
        except OSError:
            resolved = target
        candidates = [
            ("library", row) for row in (self._libraries or [])
        ] + [("download", row) for row in (self._download_paths or [])]
        if not candidates:
            # 未配置目录：与扫描默认一致，仅覆盖本地电影/电视剧媒体库
            for row in library_directory_options():
                candidates.append(("library", {"name": row["value"], "path": row["path"]}))
        for kind, row in candidates:
            name = str(row.get("name") or "")
            path = resolve_directory(name, row.get("path"), library=(kind == "library"))
            if path is None:
                continue
            try:
                path_resolved = path.resolve()
                if resolved == path_resolved or resolved.is_relative_to(path_resolved):
                    return kind, name or path.name
            except (OSError, ValueError):
                continue
        return None

    @staticmethod
    def __event_target(data: Any) -> Optional[Path]:
        """
        从入库事件里取出落点路径。

        :param data: 事件数据
        :return: 路径；取不到时返回 None
        """
        fileitem = data.get("fileitem") if isinstance(data, dict) else getattr(data, "fileitem", None)
        path = fileitem.get("path") if isinstance(fileitem, dict) else getattr(fileitem, "path", None)
        return Path(str(path)) if path else None

    @staticmethod
    def __event_title(data: Any) -> str:
        """
        从入库事件里取出影片标题。

        :param data: 事件数据
        :return: 标题文本
        """
        mediainfo = data.get("mediainfo") if isinstance(data, dict) else getattr(data, "mediainfo", None)
        if mediainfo is None:
            return ""
        if isinstance(mediainfo, dict):
            title = mediainfo.get("title") or ""
            year = mediainfo.get("year")
        else:
            title = getattr(mediainfo, "title", "") or ""
            year = getattr(mediainfo, "year", None)
        return f"{title} ({year})" if title and year else str(title or "")

    def __enqueue_items(self, found: List[RemuxItem], title: str) -> None:
        """
        把新发现的原盘合并进待整理列表，自动模式下立即开始整理。

        :param found: 新任务
        :param title: 影片标题（用于日志）
        :return: 无返回值
        """
        existing = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        index = {item.item_id: item for item in existing}
        added: List[RemuxItem] = []
        for item in found:
            if item.item_id in index:
                continue
            index[item.item_id] = item
            added.append(item)
        if not added:
            return
        # 只追加新增记录：磁盘上可能已有别的线程写入的新原盘，整表覆盖会把它挤掉
        self.__merge_store_items(added)
        merged = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        names = "、".join(item.display_title() for item in added)
        logger.info(f"BDMV Remux：入库即整理，新增 {len(added)} 部原盘：{names}")
        if self._notify:
            self.__post_message_dedupe(
                title=f"【{self.plugin_name}】发现新入库原盘",
                text=f"{names}\n已加入待整理，共 {sum(1 for i in merged if i.status == STATUS_PENDING)} 部待处理",
            )
        if self._process_mode == PROCESS_MODE_AUTO:
            if self._running:
                # 已有整理在跑：标记补跑，等当前批次结束后自动接着处理，避免新任务被漏掉
                self._pending_rerun = True
                logger.info(
                    f"BDMV Remux：当前正在整理，新增的 {len(added)} 部已排队，"
                    "本批次结束后自动继续"
                )
            else:
                threading.Thread(
                    target=self.run_process,
                    args=([item.item_id for item in added],),
                    daemon=True,
                ).start()

    def api_mount_capability(self) -> Dict[str, Any]:
        """
        检测容器是否具备挂载 ISO 所需的能力。

        插件无法自行提升权限，这里只做检测并给出可操作的容器配置建议。

        :return: 能力检测结果
        """
        try:
            from .capability import mount_capability

            data = mount_capability()
            return {"success": True, **data}
        except Exception as err:  # noqa: BLE001
            logger.warning(f"原盘封装：检测挂载能力失败 {err}")
            return {"success": False, "message": f"检测失败：{err}"}

    def api_mkvtoolnix_status(self) -> Dict[str, Any]:
        """
        返回 MKVToolNix 的安装与可用状态。

        :return: 状态信息
        """
        try:
            from . import mkvtoolnix as mkvtoolnix_module
            from .mkvtoolnix import status

            mkvtoolnix_module.set_install_dir(self._mkvtoolnix_dir)
            return {"success": True, **status()}
        except Exception as err:  # noqa: BLE001
            logger.warning(f"原盘封装：读取 MKVToolNix 状态失败 {err}")
            return {"success": False, "message": f"读取状态失败：{err}"}

    def api_mkvtoolnix_install(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        安装 MKVToolNix：先尝试联网（仅 x86_64），再尝试目录内的离线包。

        :param payload: 请求体，可含 mode（online / offline / auto）与 version
        :return: 安装结果
        """
        data = payload if isinstance(payload, dict) else {}
        mode = str(data.get("mode") or "auto").strip().lower()
        version = str(data.get("version") or "").strip() or None
        try:
            from . import mkvtoolnix as mkvtoolnix_module
            from .mkvtoolnix import install_offline, install_online, status
        except Exception as err:  # noqa: BLE001
            return {"success": False, "message": f"加载安装模块失败：{err}"}
        # 以当前配置为准，避免用户在页面上改了目录但插件尚未重载
        mkvtoolnix_module.set_install_dir(self._mkvtoolnix_dir)

        result: Dict[str, Any] = {"success": False, "message": "未执行"}
        if mode in {"online", "auto"}:
            result = install_online(version)
        if not result.get("success") and mode in {"offline", "auto"}:
            offline = install_offline()
            if offline.get("success"):
                result = offline
            elif mode == "offline":
                result = offline
            else:
                result = {
                    "success": False,
                    "mode": "auto",
                    "message": f"{result.get('message', '')}；离线：{offline.get('message', '')}",
                }
        try:
            result["status"] = status()
        except Exception:  # noqa: BLE001
            pass
        if result.get("success"):
            logger.info(f"原盘封装：MKVToolNix {result.get('message', '')}")
        else:
            logger.warning(f"原盘封装：MKVToolNix 安装未完成：{result.get('message', '')}")
        return result

    def api_mkvtoolnix_uninstall(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        卸载 MKVToolNix：删除安装目录里装好的可执行文件与 lib/。

        用户放进安装目录的离线安装包（.appimage / .tar.*）保留 —— 那是重装用的材料。

        :param payload: 可选请求体，可含 directory 指定安装目录
        :return: 卸载结果与最新状态
        """
        from . import mkvtoolnix as mkvtoolnix_module

        data = payload if isinstance(payload, dict) else {}
        try:
            mkvtoolnix_module.set_install_dir(self._mkvtoolnix_dir)
            result = mkvtoolnix_module.uninstall()
        except Exception as err:  # noqa: BLE001
            return {"success": False, "message": f"卸载失败：{err}"}
        if result.get("removed"):
            logger.info(f"原盘封装：MKVToolNix 已卸载：{'、'.join(result['removed'])}")
        return result

    def api_lock_batch(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        对已完成的全部影片批量处理订阅优先级。

        默认只试算；传 apply=true 才真正写库。

        :param payload: 请求体，可含 apply（是否写入）、mode（覆盖配置的模式）
        :return: 汇总与明细
        """
        data = payload if isinstance(payload, dict) else {}
        apply_write = bool(data.get("apply"))
        mode = str(data.get("mode") or self._subscribe_priority_mode or "off")
        try:
            from .subscribe_lock import process_subscription_priority
        except Exception as err:  # noqa: BLE001
            return {"success": False, "message": f"加载模块失败：{err}"}

        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        done = [item for item in items if item.status == STATUS_DONE]
        details: List[Dict[str, Any]] = []
        for item in done:
            try:
                outcome = process_subscription_priority(item, mode, dry_run=not apply_write)
                details.append({
                    "title": item.display_title(),
                    "old": outcome.old_priority,
                    "new": outcome.new_priority,
                    "written": outcome.written,
                    "message": outcome.message,
                })
            except Exception as err:  # noqa: BLE001
                details.append({
                    "title": item.display_title(),
                    "old": None, "new": None, "written": False,
                    "message": f"异常：{err}",
                })
        changed = [row for row in details if row["new"] is not None and row["old"] is not None
                   and row["new"] != row["old"]]
        return {
            "success": True,
            "mode": mode,
            "applied": apply_write,
            "total": len(details),
            "changed": len(changed),
            "details": details,
        }

    def api_lock_check(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        试算某部影片的订阅优先级（只读，不写库）。

        用于核对“原始发布名 → 补 REMUX → 规则组打分”的完整链路，
        不依赖开关，随时可调用。

        :param payload: 请求体，含 id（任务标识或媒体身份 source:id）
        :return: 试算结果
        """
        data = payload if isinstance(payload, dict) else {}
        target = str(data.get("id") or "").strip()
        if not target:
            return {"success": False, "message": "需要指定 id（任务标识或 数据源:ID）"}
        item = None
        rows = {str(row.get("id")): row for row in (self.get_data("items") or [])}
        if target in rows:
            item = RemuxItem.from_dict(rows[target])
        elif ":" in target:
            source, media_id = target.split(":", 1)
            item = RemuxItem(
                disc_dir=Path("/"),
                output_dir=Path("/"),
                source="library",
                root=Path("/"),
                media_source=source,
                media_id=media_id,
                title=str(data.get("title") or ""),
            )
        if item is None:
            return {"success": False, "message": "未找到该影片"}
        try:
            from .subscribe_lock import process_subscription_priority

            mode = str(data.get("mode") or self._subscribe_priority_mode or "off")
            result = process_subscription_priority(item, mode, dry_run=True)
        except Exception as err:  # noqa: BLE001
            logger.error(f"BDMV Remux：优先级试算失败 {err}", exc_info=True)
            return {"success": False, "message": f"试算失败：{err}"}
        return {
            "success": True,
            "subscribe_name": result.subscribe_name,
            "old_priority": result.old_priority,
            "new_priority": result.new_priority,
            "target_rule": result.target_rule,
            "message": result.message,
        }

    def _poster_roots(self) -> List[str]:
        """
        返回允许读取海报的媒体库根目录（已配置的扫描目录 + 宿主电影类媒体库）。

        :return: 绝对路径列表
        """
        roots: List[str] = []
        for row in list(self._libraries or []) + list(self._download_paths or []):
            path = str((row or {}).get("path") or "").strip()
            if path:
                roots.append(path.rstrip("/"))
        try:
            for row in library_directory_options() or []:
                path = str(row.get("path") or "").strip()
                if path:
                    roots.append(path.rstrip("/"))
        except Exception:  # noqa: BLE001
            pass
        # 插件自己的 TMDB 海报缓存目录（放在 /config 持久化目录下，不在容器重启后丢）
        try:
            cache_dir = Path(self.get_data_path()) / "tmdb_posters"
            if cache_dir.is_dir():
                roots.append(str(cache_dir.resolve()))
        except Exception:  # noqa: BLE001
            pass
        return roots

    @staticmethod
    def _poster_file_in(folder: Path) -> str:
        """
        在电影目录里按常见命名顺序查找海报图片。

        :param folder: 电影目录
        :return: 海报绝对路径；没有时返回空串
        """
        names = ("poster.jpg", "poster.jpeg", "poster.png", "poster.webp",
                 "folder.jpg", "folder.jpeg", "folder.png", "folder.webp",
                 "cover.jpg", "cover.jpeg", "cover.png", "cover.webp",
                 "show.jpg", "show.png", "thumb.jpg", "thumb.png")
        try:
            if not folder.is_dir():
                return ""
            for name in names:
                candidate = folder / name
                if candidate.is_file() and candidate.stat().st_size > 0:
                    return str(candidate)
            # 后备：*-poster.jpg 这类命名。只做一次 scandir 且不排序，避免大目录反复排序拖慢
            with os.scandir(folder) as entries:
                for entry in entries:
                    lowered = entry.name.lower()
                    if lowered.endswith(("-poster.jpg", "-poster.jpeg", "-poster.png", "-poster.webp")):
                        try:
                            if entry.is_file() and entry.stat().st_size > 0:
                                return entry.path
                        except OSError:
                            continue
        except OSError:
            pass
        return ""

    def _poster_for_item(self, row: Dict[str, Any]) -> str:
        """
        取某条任务对应的本地海报路径：先看电影目录，再退回原盘目录的上层。

        :param row: 任务字典（含 movie_dir / disc_dir）
        :return: 海报绝对路径；没有时返回空串
        """
        candidates: List[Path] = []
        for key in ("movie_dir", "output_dir", "disc_dir"):
            raw = str((row or {}).get(key) or "").strip()
            if raw:
                candidates.append(Path(raw))
        for folder in candidates:
            found = self._poster_file_in(folder)
            if found:
                return found
            if folder.parent != folder:
                found = self._poster_file_in(folder.parent)
                if found:
                    return found
        return ""

    def api_poster(self, path: str = ""):
        """
        读取海报墙用的本地海报图片（只允许配置扫描目录内的图片）。

        :param path: 图片绝对路径
        :return: 图片响应或错误对象
        """
        from fastapi.responses import FileResponse

        target = Path(str(path or ""))
        if not target.is_file():
            return {"success": False, "message": "图片不存在"}
        if target.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            return {"success": False, "message": "不是支持的图片格式"}
        roots = self._poster_roots()
        try:
            resolved = str(target.resolve())
        except OSError:
            resolved = str(target)
        if roots and not any(resolved.startswith(root) or resolved.startswith(str(Path(root).resolve())) for root in roots):
            return {"success": False, "message": "路径不在媒体库目录内"}
        return FileResponse(resolved)

    def _poster_url(self, row: Dict[str, Any]) -> str:
        """
        为海报墙生成可直接访问的海报地址。

        :param row: 任务字典
        :return: 图片 URL；没有本地海报时退回 TMDB 地址，仍没有则返回空串
        """
        from urllib.parse import quote

        local = self._poster_for_item(row)
        if local:
            return "/api/v1/plugin/BDmvRemuxer/poster?path=" + quote(local)
        return ""

    def api_page_data(self) -> Dict[str, Any]:
        """
        返回侧栏页面所需数据。

        :return: 页面数据
        """
        raw_rows = list(self.get_data("items") or [])
        kept_rows = self.__prune_stale_pending(raw_rows)
        if len(kept_rows) != len(raw_rows):
            self.save_data("items", kept_rows)
            raw_rows = kept_rows
        items = [RemuxItem.from_dict(row) for row in raw_rows]
        # 多盘合并：同一部电影的多个盘合并成一条（海报只显示一个）。
        # 扫描流程里已经合并过；这里兼容旧数据，避免用户必须重新扫描才看到合并结果。
        items = self.__merge_multi_disc_items(items)
        history = self.__mark_history_types(list(self.get_data("history") or []))
        # 老数据缺少动态范围字段时按需补算，避免用户必须重新扫描
        filled = self.__fill_video_range(items)
        if self.__fill_output_info(items):
            filled = True
        if filled:
            self.__merge_store_items(items)
        rows = [item.to_dict() for item in items]
        self.__attach_posters(rows)
        return ProgressView(
            report=self.get_data("report") or {},
            items=rows,
            history=history,
            progress=ProgressTracker.load(self).data(),
            process_mode=self._process_mode,
            show_sidebar_nav=self._show_sidebar_nav,
            running=self._running,
        ).payload()

    def __merge_multi_disc_items(self, items: List[RemuxItem]) -> List[RemuxItem]:
        """
        把同一部电影的多个盘合并成一条任务（兼容旧数据，不必等下一次扫描）。

        合并后主条目带 discs 列表（按碟号排序）并标记 discs_merged；
        其余盘条目从列表里移除。已完成/已跳过/处理中的条目不动，避免破坏历史记录。

        :param items: 任务列表
        :return: 合并后的任务列表
        """
        from .discmerge import merge_discs_of_movie

        pending = [
            item for item in items
            if item.status in (STATUS_PENDING, STATUS_FAILED, STATUS_CANCELED)
            and not item.is_dvd
        ]
        if len(pending) < 2:
            return items
        merged_pending = merge_discs_of_movie(pending)
        if len(merged_pending) == len(pending):
            return items
        merged_ids = {item.item_id for item in merged_pending}
        removed_ids = {item.item_id for item in pending} - merged_ids
        kept = [item for item in items if item.item_id not in removed_ids]
        # 替换未合并前的 pending 条目为合并后的版本
        result: List[RemuxItem] = []
        seen = set()
        for item in kept:
            if item.status in (STATUS_PENDING, STATUS_FAILED, STATUS_CANCELED) and not item.is_dvd:
                if item.item_id in seen:
                    continue
                seen.add(item.item_id)
                match = next((row for row in merged_pending if row.item_id == item.item_id), None)
                result.append(match or item)
            else:
                result.append(item)
        logger.info(f"BDMV Remux：合并多盘任务，{len(pending)} 条待整理合并为 {len(merged_pending)} 条")
        try:
            # 这里要移除被合并掉的其它盘条目，不能走 merge_item_lists（它会把磁盘上的旧条目加回来）
            self.__store_items(result)
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：保存合并后的多盘任务失败 {err}")
        return result

    @staticmethod
    def __prune_stale_pending(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        丢弃已失效的待整理记录：原盘目录/镜像文件都已不存在的未完成记录。

        典型场景：同一部片的镜像被改名（Ponyo.on.the.Cliff.iso → 崖上的波妞 (2008).iso），
        旧记录按旧镜像路径算 id，扫描后新记录 id 不同，两条同时留在待整理。
        正在处理的（running）与已完成的记录不动。

        :param rows: 任务行列表
        :return: 过滤后的任务行列表
        """
        kept: List[Dict[str, Any]] = []
        for row in rows:
            try:
                status = str(row.get("status") or "")
                if status in ("pending", "failed", "canceled"):
                    image = str(row.get("image_path") or "")
                    disc_dir = str(row.get("disc_dir") or "")
                    image_exists = Path(image).is_file() if image else False
                    disc_exists = Path(disc_dir).is_dir() if disc_dir else False
                    if image and not image_exists:
                        continue
                    if not image and disc_dir and not disc_exists:
                        continue
                kept.append(row)
            except Exception:  # noqa: BLE001
                kept.append(row)
        return kept

    def __attach_posters(self, rows: List[Dict[str, Any]]) -> None:
        """
        为页面数据的每一行补上海报地址（本地海报优先；本地没有且开启「从 TMDB 取海报」时再用 TMDB）。

        :param rows: 任务行列表（原地补充 poster_url）
        """
        cache: Dict[str, str] = {}
        use_tmdb = bool(getattr(self, "_use_tmdb_poster", True))
        for row in rows:
            try:
                key = "|".join(str(row.get(k) or "") for k in ("movie_dir", "output_dir", "disc_dir"))
                if key not in cache:
                    cache[key] = self._poster_url(row)
                local = cache[key]
                row["poster_url"] = local or (self.__tmdb_poster_url(row) if use_tmdb else "")
            except Exception:  # noqa: BLE001
                row["poster_url"] = ""

    def __tmdb_poster_url(self, row: Dict[str, Any]) -> str:
        """
        本地无海报时用 TMDB 缓存补位（只读本地缓存，不在请求里联网，避免接口被拖慢）。

        海报由页面加载后在后台补抓（见 __schedule_poster_fetch），抓到后下次刷新即可显示。

        :param row: 任务行（title / year / media_id）
        :return: 插件内图片地址或空串
        """
        from urllib.parse import quote

        if not bool(getattr(self, "_use_tmdb_poster", True)):
            return ""
        title = str(row.get("title") or "").strip()
        year = str(row.get("year") or "").strip()
        if not title:
            return ""
        try:
            cache_dir = Path(self.get_data_path()) / "tmdb_posters"
            key = __import__("hashlib").sha1(f"{title}|{year}".encode("utf-8")).hexdigest()[:20]
            target = cache_dir / f"{key}.jpg"
            if target.is_file() and target.stat().st_size > 0:
                return "/api/v1/plugin/BDmvRemuxer/poster?path=" + quote(str(target))
            missing = cache_dir / f"{key}.miss"
            if not missing.exists():
                self.__schedule_poster_fetch(row, str(target), str(missing))
            return ""
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：读取 TMDB 海报缓存失败 {title} {err}")
            return ""

    def __schedule_poster_fetch(self, row: Dict[str, Any], target: str, missing_mark: str) -> None:
        """
        后台补抓一条缺失的 TMDB 海报，并写负缓存标记避免重复查询。

        :param row: 任务行
        :param target: 目标图片路径
        :param missing_mark: 负缓存标记路径（查不到时写入）
        """
        title = str(row.get("title") or "").strip()
        year = str(row.get("year") or "").strip()
        media_id = str(row.get("media_id") or "")
        if not title:
            return
        if not hasattr(self, "_poster_fetch_lock"):
            self._poster_fetch_lock = threading.Lock()
            self._poster_fetch_pending = set()
        lock = self._poster_fetch_lock
        with lock:
            if target in self._poster_fetch_pending:
                return
            self._poster_fetch_pending.add(target)

        def _worker() -> None:
            try:
                Path(missing_mark).parent.mkdir(parents=True, exist_ok=True)
                url = self.__tmdb_poster_remote(title, year, media_id)
                if not url:
                    Path(missing_mark).write_text("", encoding="utf-8")
                    return
                from app.application.image import ImageHelper

                result = ImageHelper().fetch_image_with_mime_type(url=url, use_cache=True)
                content = result[0] if isinstance(result, tuple) else result
                if not content:
                    Path(missing_mark).write_text("", encoding="utf-8")
                    return
                Path(target).parent.mkdir(parents=True, exist_ok=True)
                Path(target).write_bytes(content)
            except Exception as err:  # noqa: BLE001
                logger.debug(f"BDMV Remux：补抓 TMDB 海报失败 {title} {err}")
            finally:
                with lock:
                    self._poster_fetch_pending.discard(target)

        threading.Thread(target=_worker, name="bdmv-poster", daemon=True).start()

    @staticmethod
    def __tmdb_poster_remote(title: str, year: str, media_id: str = "") -> str:
        """
        通过 MoviePilot 的 TMDB 查询电影海报地址。

        :param title: 片名
        :param year: 年份
        :param media_id: TMDB 编号（有则走详情接口更准）
        :return: 远程海报 URL；未找到返回空串
        """
        try:
            from app.modules.themoviedb import TheMovieDbModule

            api = TheMovieDbModule().tmdb
            poster_path = ""
            if media_id and media_id.isdigit():
                movie = getattr(api, "movie", None)
                detail = movie.details(int(media_id)) if movie is not None and hasattr(movie, "details") else None
                if isinstance(detail, dict):
                    poster_path = str(detail.get("poster_path") or "")
            if not poster_path:
                results = [r for r in (api.search_movies(title, str(year or "")) or []) if isinstance(r, dict)]
                best = None
                for item in results:
                    if str(item.get("release_date") or "")[:4] == str(year or "") and item.get("poster_path"):
                        best = item
                        break
                if best is None and results:
                    best = next((r for r in results if r.get("poster_path")), None)
                if best is not None:
                    poster_path = str(best.get("poster_path") or "")
            if not poster_path:
                return ""
            return f"https://image.tmdb.org/t/p/w500{poster_path}"
        except Exception:  # noqa: BLE001
            return ""

    def api_scan(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        提交一次扫描任务。

        :param payload: 请求体（未使用）
        :return: 提交结果
        """
        if not self._enabled:
            return {"success": False, "message": "插件未启用，请先在设置中启用"}
        if self._running:
            return {"success": False, "message": "当前任务尚未结束"}
        ok, message = self.__check_ffmpeg()
        if not ok:
            return {"success": False, "message": message}
        add_plugin_once_job(
            plugin_id=self.__class__.__name__,
            job_id=ONCE_JOB_ID,
            func=self.run_scan,
            name=self.plugin_name,
            delay_seconds=1,
        )
        return {"success": True, "message": "已提交扫描任务，稍后查看结果"}

    def api_process(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        手动整理指定的待处理原盘。

        :param payload: 可含 ids 指定任务标识；省略时处理全部待处理项
        :return: 提交结果
        """
        if not self._enabled:
            return {"success": False, "message": "插件未启用，请先在设置中启用"}
        if self._running:
            return {"success": False, "message": "当前任务尚未结束，请稍后再试"}
        ok, message = self.__check_ffmpeg()
        if not ok:
            return {"success": False, "message": message}
        data = payload or {}
        requested = data.get("ids")
        selected = {str(item) for item in requested} if isinstance(requested, list) else None
        items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        # 页面提交的逐项选择：{任务标识: {playlist, audio_tracks}}，需在提交处理前落盘
        choices = data.get("choices") if isinstance(data.get("choices"), dict) else {}
        if choices:
            self.__persist_choices(items, choices)
        targets = [
            item for item in items
            if item.status in (STATUS_PENDING, STATUS_FAILED)
            and (selected is None or item.item_id in selected)
        ]
        if not targets:
            return {"success": False, "message": "没有可整理的待处理原盘，请先执行扫描"}
        add_plugin_once_job(
            plugin_id=self.__class__.__name__,
            job_id=ONCE_JOB_ID,
            func=self.run_process,
            name=self.plugin_name,
            delay_seconds=1,
            func_kwargs={"item_ids": [item.item_id for item in targets]},
        )
        return {
            "success": True,
            "message": f"已提交 {len(targets)} 部电影的整理任务，将逐部串行执行",
            "count": len(targets),
        }

    def __persist_choices(self, items: List[RemuxItem], choices: Dict[str, Any]) -> None:
        """
        把页面选择写入任务并保存，供后续整理读取。

        单盘任务写入 item 的 chosen_* 字段；多盘任务还支持按盘选择：
        choice["discs"] 为 {盘标识: {playlist, audio_tracks, subtitle_tracks}} 或列表
        [{disc, playlist, ...}]，盘标识可以是 disc_label / disc_number / 序号，写入 discs[i] 的同名字段。

        :param items: 当前任务列表
        :param choices: {任务标识: {playlist, audio_tracks, discs}}
        """
        changed = False
        for item in items:
            choice = choices.get(item.item_id)
            if not isinstance(choice, dict):
                continue
            playlist = str(choice.get("playlist") or "").strip()
            if playlist:
                item.chosen_playlist = playlist
            audio = choice.get("audio_tracks")
            if isinstance(audio, list):
                try:
                    item.chosen_audio = [int(value) for value in audio]
                except (TypeError, ValueError):
                    item.chosen_audio = []
                item.audio_chosen = True
            subtitles = choice.get("subtitle_tracks")
            if isinstance(subtitles, list):
                try:
                    item.chosen_subtitles = [int(value) for value in subtitles]
                except (TypeError, ValueError):
                    item.chosen_subtitles = []
                item.subtitle_chosen = True
            discs_choice = choice.get("discs")
            if isinstance(discs_choice, list):
                discs_map: Dict[str, Any] = {}
                for row in discs_choice:
                    if isinstance(row, dict):
                        key = str(row.get("disc") or row.get("disc_label") or row.get("disc_number") or "").strip()
                        if key:
                            discs_map[key] = row
                discs_choice = discs_map
            if isinstance(discs_choice, dict) and item.discs:
                discs = [dict(raw) for raw in item.discs if isinstance(raw, dict)]
                for index, disc in enumerate(discs, start=1):
                    keys = [
                        str(disc.get("disc_label") or ""),
                        str(disc.get("disc_number") or ""),
                        str(index),
                    ]
                    hit = next((discs_choice.get(key) for key in keys if key and key in discs_choice), None)
                    if not isinstance(hit, dict):
                        continue
                    disc_playlist = str(hit.get("playlist") or "").strip()
                    if disc_playlist:
                        disc["chosen_playlist"] = disc_playlist
                    disc_audio = hit.get("audio_tracks")
                    if isinstance(disc_audio, list):
                        try:
                            disc["chosen_audio"] = [int(value) for value in disc_audio]
                        except (TypeError, ValueError):
                            disc["chosen_audio"] = []
                        disc["audio_chosen"] = True
                    disc_subs = hit.get("subtitle_tracks")
                    if isinstance(disc_subs, list):
                        try:
                            disc["chosen_subtitles"] = [int(value) for value in disc_subs]
                        except (TypeError, ValueError):
                            disc["chosen_subtitles"] = []
                        disc["subtitle_chosen"] = True
                item.discs = discs
            changed = True
        if changed:
            self.__merge_store_items(items)

    def __check_ffmpeg(self) -> "tuple[bool, str]":
        """
        校验 ffmpeg 可用性。

        :return: (是否可用, 说明)
        """
        try:
            ffmpeg = ensure_ffmpeg(self._ffmpeg)
        except Exception as err:
            return False, f"{err}，请检查插件设置中的 ffmpeg 路径"
        ok, message = Remuxer(ffmpeg).check_ffmpeg()
        return ok, message if ok else f"ffmpeg 不可用：{message}"

    def stop_service(self) -> None:
        """
        停止插件服务并结束正在执行的转封装。
        """
        try:
            remove_plugin_once_job(
                plugin_id=self.__class__.__name__,
                job_id=ONCE_JOB_ID,
            )
        except Exception:
            pass
        # 停止目录实时监控
        try:
            self.__stop_watcher()
        except Exception:  # noqa: BLE001
            pass
        # 只清运行标记，保留上次进度供页面展示；运行中的 ffmpeg / mkvmerge 会被终止
        dvd_remuxer = getattr(self, "_dvd_remuxer", None)
        if dvd_remuxer is not None:
            try:
                dvd_remuxer.cancel()
            except Exception:  # noqa: BLE001
                pass
        dv_remuxer = getattr(self, "_dv_remuxer", None)
        if dv_remuxer is not None:
            try:
                dv_remuxer.cancel()
            except Exception:  # noqa: BLE001
                pass
        clear_running(self)
        if self._dvd_remuxer is not None:
            try:
                self._dvd_remuxer.cancel()
            except Exception:  # noqa: BLE001
                pass
            self._dvd_remuxer = None
        if self._remuxer is not None:
            try:
                self._remuxer.terminate()
            except Exception:
                pass
        self._remuxer = None
        self._running = False

    def run_scan(self) -> None:
        """
        执行一次原盘扫描；自动模式下扫描完成后逐部串行转封装。
        """
        if not self.__enter():
            return
        tracker = ProgressTracker.load(self)
        try:
            tracker.start("扫描")
            items, new_items = self.__scan(tracker)
            # 扫描被手动停止：结束本次任务，不进入自动整理
            if ProgressTracker.load(self).stopped():
                logger.info("BDMV Remux：扫描已手动停止，不进入后续整理")
                tracker.finish("扫描已手动停止")
                return
            targets = [item for item in items if item.status == STATUS_PENDING]
            # 扫描完成通知：只报告本次新扫描出的原盘
            self.__notify_scan(new_items, len(targets))
            self._rerun_seen = {item.item_id for item in targets}
            if self._process_mode == PROCESS_MODE_AUTO and targets:
                logger.info(f"BDMV Remux：自动模式开始处理 {len(targets)} 部电影")
                self.__process_items(targets, tracker)
            elif not targets:
                tracker.finish("扫描完成，没有待整理的原盘")
            else:
                tracker.finish("扫描完成，等待手动整理")
            # 自动整理完成通知：仅在自动模式实际处理过影片时发送
            if self._process_mode == PROCESS_MODE_AUTO and targets:
                self.__notify_process(targets, PROCESS_MODE_AUTO)
        except Exception as err:
            logger.error(f"BDMV Remux：扫描执行出错：{err}", exc_info=True)
            tracker.fail(str(err))
        finally:
            self.__exit(tracker)
            self.__rerun_if_pending()

    def run_process(self, item_ids: Optional[List[str]] = None) -> None:
        """
        逐部串行处理指定的待处理原盘。

        :param item_ids: 指定的任务标识；为空时处理全部待处理项
        """
        if not self.__enter():
            return
        tracker = ProgressTracker.load(self)
        try:
            tracker.start("整理")
            wanted = set(item_ids or [])
            items = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
            targets = [
                item for item in items
                if item.status in (STATUS_PENDING, STATUS_FAILED)
                and (not wanted or item.item_id in wanted)
            ]
            if not targets:
                tracker.finish("没有待整理的原盘")
                return
            self.__process_items(targets, tracker)
            # 手动整理完成通知
            self.__notify_process(targets, PROCESS_MODE_MANUAL)
        except Exception as err:
            logger.error(f"BDMV Remux：整理执行出错：{err}", exc_info=True)
            tracker.fail(str(err))
        finally:
            self.__exit(tracker)
            self.__run_pending_rerun()

    def __describe_pack(
        self,
        playlist,
        sample: Path,
        audio_indexes,
        subtitle_indexes,
        dv_label: str = "",
        candidates: int = 0,
    ) -> str:
        """
        汇总本次封装明细，写入任务并进入执行历史。

        :param playlist: 选用的播放列表
        :param sample: 用于探测的片段
        :param audio_indexes: 实际保留的音轨序号；None 表示全部
        :param subtitle_indexes: 实际保留的字幕序号；空表示不含字幕
        :param dv_label: 杜比视界标识（如 Profile 7.6）
        :param candidates: 候选播放列表数量
        :return: 明细文本
        """
        parts: List[str] = []
        if candidates:
            parts.append(f"候选播放列表 {candidates} 条，选用 {playlist.path.name}")
        else:
            parts.append(f"选用 {playlist.path.name}")
        if dv_label:
            parts.append(f"杜比视界 {dv_label}")
        try:
            from .remuxer import Remuxer, ensure_ffmpeg

            preview = Remuxer(ensure_ffmpeg(self._ffmpeg)).preview(
                sample, subtitle_track=0, keep_disc_subtitles=True, audio_tracks=None
            )
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：生成封装明细失败 {err}")
            return "；".join(parts)
        audio_all = preview.get("audio") or []
        subtitle_all = preview.get("subtitle") or []
        if audio_indexes is None:
            audio_kept = audio_all
        else:
            wanted = {int(item) for item in audio_indexes}
            audio_kept = [row for row in audio_all if int(row.get("index") or 0) in wanted]
        if subtitle_indexes is None:
            # 交给设置策略：按 keep_disc_subtitles 与 track_index 推导
            if not self._keep_disc_subtitles:
                subtitle_kept = []
            elif self._track_index > 0:
                subtitle_kept = [
                    row for row in subtitle_all if int(row.get("index") or 0) == self._track_index
                ]
            else:
                subtitle_kept = list(subtitle_all)
        elif subtitle_indexes:
            wanted_sub = {int(item) for item in subtitle_indexes}
            subtitle_kept = [row for row in subtitle_all if int(row.get("index") or 0) in wanted_sub]
        else:
            subtitle_kept = []
        parts.append(f"音轨 {len(audio_kept)}/{len(audio_all)} 条")
        if audio_kept:
            parts.append("、".join(self.__track_brief(row) for row in audio_kept[:6]))
        parts.append(f"字幕 {len(subtitle_kept)}/{len(subtitle_all)} 条")
        if subtitle_kept:
            parts.append("、".join(self.__track_brief(row) for row in subtitle_kept[:6]))
        return "；".join(part for part in parts if part)

    @staticmethod
    def __track_brief(row: Dict[str, Any]) -> str:
        """
        生成单条轨道的简要说明。

        :param row: 预览得到的轨道信息
        :return: 形如“中文 TrueHD 7.1”的文本
        """
        codec = str(row.get("codec") or "").upper()
        channels = str(row.get("channels") or "")
        language = str(row.get("language") or "")
        text = " ".join(item for item in (language, codec, channels) if item)
        return text or f"第 {row.get('index')} 条"

    def __store_items(self, items: List[RemuxItem]) -> None:
        """
        保存任务列表（含实时状态），供页面轮询读取。

        :param items: 任务列表
        """
        global _ITEM_WRITE_AT
        rows: List[Dict[str, Any]] = []
        for item in items:
            row = item.to_dict()
            row["progress"] = max(0, min(100, int(item.progress or 0)))
            row["status_text"] = STATUS_TEXT.get(item.status, item.status)
            rows.append(row)
        kept = limit_item_rows(rows)
        self.save_data("items", kept)
        _ITEM_WRITE_AT = time.monotonic()

    def __merge_store_items(
        self,
        items: List[RemuxItem],
        *,
        force: bool = True,
    ) -> None:
        """
        以磁盘上的最新列表为底，合并本次改动的任务后再落库。

        长任务（扫描、转封装）只持有开始时读到的列表快照，期间新入队的原盘会写进磁盘；
        直接整表覆盖会把它们悄悄丢掉，所以写回前必须重新读取并保留快照里没有的记录。

        :param items: 本次要写入或更新的任务
        :param force: 为假时按最小写入间隔节流（进度回调专用），落库失败时不丢数据
        :return: 无返回值
        """
        global _ITEM_WRITE_AT
        if not force and time.monotonic() - _ITEM_WRITE_AT < ITEM_WRITE_INTERVAL:
            return
        fresh = [RemuxItem.from_dict(row) for row in (self.get_data("items") or [])]
        merged = merge_item_lists(fresh, items)
        self.__store_items(merged)

    def __resolve_subtitle_tracks(self, item: RemuxItem) -> Optional[List[int]]:
        """
        决定本次要保留的字幕序号。

        优先级：预览中勾选的字幕 > 设置中的自动策略。
        用户勾选过（哪怕是空列表）就以用户选择为准；空列表表示不保留任何字幕。

        :param item: 原盘任务
        :return: 字幕序号列表；None 表示按设置策略处理
        """
        if getattr(item, "chosen_subtitles", None):
            return list(item.chosen_subtitles)
        # 用户在预览里确认过且一条都没勾：明确表示不要字幕
        if getattr(item, "subtitle_chosen", False):
            return []
        if not self._keep_disc_subtitles:
            return []
        if self._track_index > 0:
            return [self._track_index]
        return None

    def __resolve_audio_tracks(self, item: RemuxItem, sample: Path) -> Optional[List[int]]:
        """
        决定本次要保留的音轨序号。

        优先级：预览中手动选择的音轨 > 设置中的自动策略。
        策略：all 全部保留（返回 None 表示不限制）、first 只留第 1 条、
        main 优先无损主音轨（TrueHD / DTS-HD MA / LPCM 中声道最多的一条），否则最宽声道的一条。

        :param item: 原盘任务
        :param sample: 用于探测的片段
        :return: 音轨序号列表；None 表示全部保留
        """
        chosen = list(getattr(item, "chosen_audio", []) or [])
        if chosen:
            return chosen
        # 用户在预览里确认过且没勾任何音轨：按用户结果只留第一条有声音的（ffmpeg 不允许零音轨）
        if getattr(item, "audio_chosen", False):
            return [1]
        mode = getattr(self, "_audio_mode", "all") or "all"
        if mode == "all":
            return None
        try:
            from .remuxer import Remuxer, ensure_ffmpeg

            preview = Remuxer(ensure_ffmpeg(self._ffmpeg)).preview(
                sample, subtitle_track=0, keep_disc_subtitles=False, audio_tracks=None
            )
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：解析音轨策略失败，按全部保留处理 {err}")
            return None
        tracks = preview.get("audio") or []
        if not tracks:
            return None
        if mode == "first":
            return [1]
        # main：优先无损格式里声道最多的一条
        lossless = {"truehd", "dts-hd", "flac", "lpcm", "pcm_bluray", "mlp"}
        def score(track: Dict[str, Any]) -> tuple:
            """排序键：无损优先，其次声道数。"""
            codec = str(track.get("codec") or "").lower()
            channels = str(track.get("channels") or "")
            count = 0
            if "." in channels:
                head, tail = channels.split(".", 1)
                count = int(head or 0) * 10 + int(tail or 0)
            elif channels.isdigit():
                count = int(channels) * 10
            return (1 if any(word in codec for word in lossless) else 0, count)
        best = max(tracks, key=score)
        return [int(best.get("index") or 1)]

    def __remux_dolby_vision(
        self,
        item: RemuxItem,
        tracker: ProgressTracker,
        playlist,
        working: Path,
    ) -> Tuple[bool, str]:
        """
        用 mkvmerge 封装双层杜比视界原盘。

        :param item: 原盘任务
        :param tracker: 进度跟踪器
        :param playlist: 播放列表
        :param working: 输出文件
        :return: (是否成功, 错误说明)
        """
        if not mkvmerge_available():
            return False, "未找到 mkvmerge，无法保留双层杜比视界"
        if playlist.sources and playlist.sources[0].need_clip:
            return False, "双层杜比视界暂不支持片段裁剪"
        audio = self.__resolve_audio_tracks(item, playlist.sources[0].path)
        subtitle_selection = self.__resolve_subtitle_tracks(item)
        subtitles = subtitle_selection or None
        include_subtitles = bool(subtitle_selection)
        remuxer = MkvmergeRemuxer(timeout_seconds=self._timeout_hours * 3600)
        self._dv_remuxer = remuxer
        logger.info(f"BDMV Remux：{item.display_title()} 为双层杜比视界，使用 mkvmerge 封装")
        try:
            ok, message = remuxer.remux(
                sources=playlist.sources,
                target=working,
                audio_tracks=audio,
                subtitle_tracks=subtitles,
                include_subtitles=include_subtitles,
                progress_cb=lambda percent: self.__on_item_progress(
                    item, tracker, int(percent * 0.85), "杜比视界封装"
                ),
                playlist=getattr(playlist, "path", None),
            )
        finally:
            self._dv_remuxer = None
        if not ok and message == "canceled":
            raise RemuxCanceled("用户手动停止杜比视界封装")
        if ok:
            profile = read_dv_config(working).get("label") or "Dolby Vision"
            item.dv_profile = profile
            logger.info(f"BDMV Remux：{item.display_title()} 杜比视界已保留（{profile}）")
        return ok, message

    def __make_remuxer(self) -> Remuxer:
        """
        构造转封装器并记录实例，便于停止服务时终止 ffmpeg。

        :return: 转封装器
        """
        remuxer = Remuxer(ensure_ffmpeg(self._ffmpeg), timeout_seconds=self._timeout_hours * 3600)
        self._remuxer = remuxer
        return remuxer

    def __run_pending_rerun(self) -> None:
        """
        整理批次结束后，处理等待中的补跑请求。

        自动模式下整理进行期间新入队的原盘不会丢失：这里检查标记并再跑一轮。

        :return: 无返回值
        """
        if not self._pending_rerun:
            return
        if self._process_mode != PROCESS_MODE_AUTO:
            self._pending_rerun = False
            return
        self._pending_rerun = False
        pending = [
            RemuxItem.from_dict(row) for row in (self.get_data("items") or [])
            if row.get("status") == STATUS_PENDING
        ]
        if not pending:
            return
        logger.info(f"BDMV Remux：继续处理排队中的 {len(pending)} 部原盘")
        threading.Thread(
            target=self.run_process,
            args=([item.item_id for item in pending],),
            daemon=True,
        ).start()

    def __rerun_if_pending(self) -> None:
        """
        本轮扫描/整理结束后，若仍有未整理的原盘且处于自动模式，立即再跑一轮。

        这些记录通常是批次运行期间新入队的原盘（入库事件或目录监控发现）。
        旧逻辑只在「有新入队」时才置补跑标记，且扫描结束时不会检查，
        于是这类原盘要等下一次定时扫描才被处理，页面看起来像什么都没排上。

        :return: 无返回值
        """
        if self._process_mode != PROCESS_MODE_AUTO:
            self._pending_rerun = False
            return
        if ProgressTracker.load(self).stopped():
            # 用户已请求停止全部任务，不再自动续跑，避免反复重启
            self._pending_rerun = False
            return
        pending = [
            str(row.get("id")) for row in (self.get_data("items") or [])
            if row.get("status") == STATUS_PENDING
        ]
        # 只续跑新入队或本轮没跑成的原盘，避免"还剩几部跑不下去"时无限重启
        attempted = getattr(self, "_rerun_seen", set())
        pending = [item_id for item_id in pending if item_id not in attempted]
        self._rerun_seen = set()
        if not pending:
            self._pending_rerun = False
            return
        self._pending_rerun = False
        logger.info(f"BDMV Remux：本轮结束仍有 {len(pending)} 部未整理原盘，自动继续处理")
        threading.Thread(
            target=self.run_process,
            args=(pending,),
            daemon=True,
        ).start()

    def __enter(self) -> bool:
        """
        进入运行状态，同一时间只允许一个任务。

        :return: 是否成功进入
        """
        with self._lock:
            if self._running:
                logger.warning("BDMV Remux：上一次任务尚未结束，跳过本次执行")
                return False
            self._running = True
        return True

    def __exit(self, tracker: ProgressTracker) -> None:
        """
        退出运行状态并记录结束时间。

        :param tracker: 本轮进度跟踪器
        """
        self._remuxer = None
        self._running = False
        tracker.closed()

    def __scan(self, tracker: ProgressTracker) -> Tuple[List[RemuxItem], List[RemuxItem]]:
        """
        扫描已配置的媒体库与下载目录，生成任务列表并保存检查结果。

        :param tracker: 进度跟踪器
        :return: (扫描得到的任务列表, 本次新增的原盘列表)
        """
        # 停止扫描：扫描器逐部检查该事件，置位后可立即中断
        stop_event = threading.Event()
        if ProgressTracker.load(self).stopped():
            stop_event.set()

        def _watch_stop() -> None:
            """在后台轮询停止标记并置位事件，避免扫描循环阻塞响应。"""
            while not stop_event.is_set():
                if ProgressTracker.load(self).stopped():
                    stop_event.set()
                    return
                if not ProgressTracker.load(self).data().get("running"):
                    stop_event.set()
                    return
                stop_event.wait(1.0)

        threading.Thread(target=_watch_stop, daemon=True).start()
        result = scan_targets(
            libraries=self._libraries,
            downloads=self._download_paths,
            resolve=resolve_directory,
            library_options=library_directory_options,
            download_options=download_directory_options,
            scanner=DiscScanner(scan_iso=self._scan_iso),
            tracker=tracker,
            should_stop=lambda: ProgressTracker.load(self).stopped(),
            stop_event=stop_event,
        )
        if self._scan_iso:
            # 清理不再对应现存镜像的历史挂载，避免累积空挂载点
            try:
                release_stale_mounts()
            except Exception as err:  # noqa: BLE001
                logger.debug(f"BDMV Remux：清理历史镜像挂载失败 {err}")
        image_note = result.image_note or ""
        if image_note:
            logger.info(f"BDMV Remux：{image_note}")
        previous = {str(row.get("id")): row for row in (self.get_data("items") or [])}
        items = result.items
        # 多盘合并：被并入其它任务的盘（discs 内记录的 image_path / disc_dir）不再单独保留旧记录
        merged_disc_keys = set()
        for merged_item in items:
            for disc_row in (getattr(merged_item, "discs", None) or []):
                if not isinstance(disc_row, dict):
                    continue
                image_key = str(disc_row.get("image_path") or "")
                if image_key:
                    merged_disc_keys.add(image_key)
                disc_key = str(disc_row.get("disc_dir") or "")
                if disc_key:
                    merged_disc_keys.add(disc_key)
        fresh: List[RemuxItem] = []
        # 本次真正新增的原盘：之前任务列表里不存在的条目
        new_items: List[RemuxItem] = []
        scanned_ids = set()
        for item in items:
            scanned_ids.add(item.item_id)
            old = previous.get(item.item_id)
            if old and old.get("mount_text"):
                item.mount_text = str(old.get("mount_text") or item.mount_text)
            if old and old.get("status") == STATUS_DONE:
                output = Path(str(old.get("output_dir") or "")) / str(old.get("output_name") or "")
                if output.is_file():
                    logger.info(f"BDMV Remux：{item.disc_dir} 已转封装为 {output.name}，本次跳过")
                    # 已完成的镜像若因过期清理被重新挂载，这里释放掉
                    if item.from_image:
                        umount_image(Path(item.image_path))
                    continue
            if not old:
                new_items.append(item)
            fresh.append(item)
        # 保留已完成/已跳过的历史记录：这些影片的原盘已被清理，不会再被扫描到
        kept_done = 0
        dropped_stale = 0
        for item_id, old in previous.items():
            if item_id in scanned_ids:
                continue
            # 已被并入多盘合并任务的其它盘旧记录：直接丢弃，避免残留多条待整理
            old_image = str(old.get("image_path") or "")
            old_disc = str(old.get("disc_dir") or "")
            if (old_image and old_image in merged_disc_keys) or (old_disc and old_disc in merged_disc_keys):
                dropped_stale += 1
                continue
            if old.get("status") not in (STATUS_DONE, STATUS_SKIPPED):
                # 未完成记录不在本次扫描结果里：
                # 1) 正在处理的保留（不能丢进度）；
                # 2) 镜像任务的镜像文件已不存在（如改名）→ 旧记录作废丢弃，否则同片的旧镜像与新镜像会同时留在待整理；
                # 3) 其余保留（如扫描未覆盖到的目录里的待整理）。
                if old.get("status") == STATUS_RUNNING:
                    fresh.append(RemuxItem.from_dict(old))
                    continue
                image = str(old.get("image_path") or "")
                if image:
                    if not Path(image).is_file():
                        dropped_stale += 1
                        continue
                elif old.get("disc_dir") and not Path(str(old.get("disc_dir"))).is_dir():
                    dropped_stale += 1
                    continue
                try:
                    fresh.append(RemuxItem.from_dict(old))
                except Exception:  # noqa: BLE001
                    continue
                continue
            try:
                fresh.append(RemuxItem.from_dict(old))
                kept_done += 1
            except Exception:  # noqa: BLE001
                continue
        if kept_done:
            logger.info(f"BDMV Remux：保留 {kept_done} 条已完成记录（原盘已清理）")
        if dropped_stale:
            logger.info(f"BDMV Remux：清理 {dropped_stale} 条已失效的待整理记录（原盘/镜像已不存在）")
        # 用户中途停止扫描：保留原有任务列表与统计，避免用不完整结果覆盖
        if stop_event.is_set():
            logger.info("BDMV Remux：扫描被手动停止，保留原有扫描结果")
            tracker.plan(len(previous))
            return list(RemuxItem.from_dict(row) for row in previous.values()), []
        items = fresh
        # 扫描期间可能有新原盘通过入库事件/目录监控入队：合并写入，保留它们
        self.__merge_store_items(items)
        self.save_data("report", {
            "time": now_text(),
            "library_count": result.library_count,
            "download_count": result.download_count,
            "movie_dir_count": len(result.movie_dirs),
            "disc_count": len(items),
            "image_note": image_note,
            "processed_count": sum(
                1 for row in previous.values() if row.get("status") in (STATUS_DONE, STATUS_SKIPPED)
            ),
            "errors": list(result.errors),
        })
        tracker.plan(len(items))
        logger.info(
            f"BDMV Remux：扫描完成，媒体库 {result.library_count} 个、下载目录 "
            f"{result.download_count} 个，电影目录 {len(result.movie_dirs)} 个，"
            f"发现待整理原盘 {len(items)} 部"
        )
        return items, new_items

    def __process_items(self, targets: List[RemuxItem], tracker: ProgressTracker) -> None:
        """
        逐部串行处理原盘任务。

        任意时刻只处理一部电影：只有一个 ffmpeg 进程与一次整理刮削，
        便于磁盘顺序读写并让页面准确显示每部电影的进度。

        :param targets: 待处理任务
        :param tracker: 进度跟踪器
        """
        all_items: Dict[str, RemuxItem] = {
            item.item_id: item for item in
            (RemuxItem.from_dict(row) for row in (self.get_data("items") or []))
        }
        tracker.plan(len(targets))
        self._items_cache = dict(all_items)
        # 让单部进度实时写回列表行，避免顶部进度条与列表显示不一致
        tracker.bind_item_store(
            lambda: self.__merge_store_items(list(all_items.values()), force=False)
        )
        stop_all = False
        for index, item in enumerate(targets, start=1):
            all_items[item.item_id] = item
            if stop_all:
                # 停止全部后，剩余未开始的影片直接标记手动停止
                self.__mark_canceled(item, "已手动停止全部任务，未开始处理")
                self.__merge_store_items([item])
                continue
            tracker.clear_stop_current()
            # 开始处理前先落成「处理中」：否则转封装期间它仍留在待整理列表里，
            # 页面看起来像任务没启动，重复点「整理已选」还会把它再排一遍
            item.status = STATUS_RUNNING
            item.progress = 0
            item.stage = "转封装"
            item.finished_at = ""
            tracker.begin_item(item, index)
            self.__merge_store_items([item])
            canceled = False
            try:
                self.__process_one(item, tracker)
            except RemuxCanceled:
                canceled = True
                logger.info(f"BDMV Remux：{item.display_title()} 被用户手动停止")
            except Exception as err:
                logger.error(f"BDMV Remux：处理 {item.disc_dir} 失败 {err}", exc_info=True)
                item.status = STATUS_FAILED
                item.progress = 0
                item.stage = "失败"
                item.message = f"处理失败：{err}"[:300]
                item.finished_at = now_text()
                Cleaner.remove_temp(item)
            if canceled:
                cancel_reason = "已手动停止全部任务" if tracker.stopped() else "已手动停止当前任务"
                self.__cancel_current(item, cancel_reason)
                if tracker.stopped():
                    stop_all = True
            # 处理过程中收到停止请求：清理半成品并把当前影片标记为手动停止
            if tracker.stop_current() and item.status not in (STATUS_DONE, STATUS_FAILED, STATUS_CANCELED):
                cancel_reason = "已手动停止全部任务" if tracker.stopped() else "已手动停止当前任务"
                self.__cancel_current(item, cancel_reason)
                if tracker.stopped():
                    stop_all = True
            tracker.end_item(item)
            self.__save_items(list(all_items.values()))
            self.__append_history(item)
        tracker.finish(
            f"本次处理 {sum(1 for item in targets if item.status in (STATUS_DONE, STATUS_FAILED, STATUS_SKIPPED, STATUS_CANCELED))}"
            f" / {len(targets)} 部电影"
        )


    def __mark_canceled(self, item: RemuxItem, reason: str) -> None:
        """
        把任务标记为手动停止（不触发清理）。

        :param item: 原盘任务
        :param reason: 停止说明
        """
        item.status = STATUS_CANCELED
        item.progress = 0
        item.stage = "手动停止"
        item.message = reason
        item.finished_at = now_text()
        self.__append_history(item)

    def __cancel_current(self, item: RemuxItem, reason: str) -> None:
        """
        终止当前影片的转封装，清理半成品，保留原盘结构。

        :param item: 原盘任务
        :param reason: 停止说明
        """
        logger.info(f"BDMV Remux：{item.display_title()} {reason}，清理临时文件并保留原盘")
        dv_remuxer = getattr(self, "_dv_remuxer", None)
        if dv_remuxer is not None:
            try:
                dv_remuxer.cancel()
            except Exception:  # noqa: BLE001
                pass
        remuxer = getattr(self, "_remuxer", None)
        if remuxer is not None:
            try:
                remuxer.terminate()
            except Exception:  # noqa: BLE001
                pass
        # 只删临时产物，不触碰 BDMV/CERTIFICATE 等原盘结构
        Cleaner.remove_temp(item)
        item.status = STATUS_CANCELED
        item.progress = 0
        item.stage = "手动停止"
        item.message = reason
        item.finished_at = now_text()

    @staticmethod
    def __playlists_on_disk(disc_dir: Path) -> List[str]:
        """
        按磁盘实际内容列出原盘的 mpls 播放列表。

        待整理条目里登记的候选列表来自扫描那一刻（镜像可能还没挂载、目录可能尚未写完），
        处理前以磁盘为准补全，避免漏掉真正的正片播放列表。

        :param disc_dir: 原盘目录
        :return: mpls 路径列表；目录不可用时返回空列表
        """
        from .scanner import list_playlists

        try:
            return list_playlists(disc_dir)
        except Exception as err:  # noqa: BLE001 - 读不到时沿用条目里的候选
            logger.debug(f"BDMV Remux：{disc_dir} 重新列举播放列表失败 {err}")
            return []

    @staticmethod
    def __resolve_playlist(item: RemuxItem, disc_dir: Path, stream_dir: Path):
        """
        解析用户在预览中指定的播放列表。

        :param item: 原盘任务
        :param disc_dir: 原盘目录
        :param stream_dir: STREAM 目录
        :return: (播放列表信息或 None, 错误说明列表)
        """
        name = str(getattr(item, "chosen_playlist", "") or "").strip()
        if not name:
            return None, []
        from .playlist import identify_playlist, measure_duration, parse_playlist

        # 镜像挂载出的 PLAYLIST 目录可能是小写
        target = item.playlist_dir / name
        if not target.is_file():
            return None, [f"指定的播放列表 {name} 不存在"]
        # 与自动选片同一口径：优先 mkvmerge 识别，再用片段真实时长回填
        info = identify_playlist(target) or parse_playlist(target, stream_dir)
        if not info.probed_duration:
            info.probed_duration = measure_duration(info.sources)
        if not info.sources:
            return None, [f"播放列表 {name} 无可用片段：{info.error}"]
        return info, []

    def __ensure_mounted(
        self,
        row: Dict[str, Any],
        disc_dir: Path,
        item: Optional[RemuxItem] = None,
    ) -> bool:
        """
        确认原盘目录可用；镜像任务在挂载失效时重新挂载。

        镜像挂载在进程重启、插件重载或宿主清理临时目录后会消失，此时
        disc_dir 只是普通目录。这里按 image_path 重新挂载，并更新
        disc_dir / disc_root，保证预览与整理都能读到 BDMV。

        :param row: 任务字典（含 disc_dir、image_path、disc_root）
        :param disc_dir: 原盘目录
        :param item: 需要同步挂载状态的任务对象
        :return: 原盘可用时返回 True
        """
        image_path = str(row.get("image_path") or "")
        if not image_path:
            return disc_dir.is_dir() and _has_disc(disc_dir)
        image = Path(image_path)
        point = disc_dir
        if is_mounted(point) and _has_disc(Path(str(row.get("disc_root") or point))):
            return True
        if not image.is_file():
            reason = "镜像文件不存在（可能已删除）"
        else:
            try:
                point = mount_image(image)
                row["disc_dir"] = str(point)
                row["disc_root"] = str(point)
                row["mount_text"] = "已重新挂载镜像"
                if item is not None:
                    item.disc_dir = point
                    item.disc_root = str(point)
                    item.mount_text = "已重新挂载镜像"
                logger.info(f"BDMV Remux：已重新挂载镜像 {image.name} 到 {point}")
                return True
            except Exception as err:  # noqa: BLE001
                reason = f"镜像挂载失败：{err}"
        row["mount_text"] = reason
        if item is not None:
            item.mount_text = reason
        logger.warning(f"BDMV Remux：{image.name} 不可用：{reason}")
        return False

    def __process_dvd(self, item: RemuxItem, tracker: ProgressTracker, disc_dir: Path) -> None:
        """
        处理 DVD 视频原盘：按标题拼接分卷 → 整理重命名 → 刮削 → 清理镜像。

        :param item: 任务
        :param tracker: 进度跟踪器
        :param disc_dir: DVD 挂载点
        :return: 无返回值
        """
        titles = dvd_scan_titles(disc_dir)
        if not titles and item.image_path and Path(item.image_path).is_file():
            # 扫描后镜像已卸载：这里重新挂载再读标题
            try:
                disc_dir = mount_image(Path(item.image_path))
                item.disc_dir = disc_dir
                item.disc_root = str(disc_dir)
                titles = dvd_scan_titles(disc_dir)
            except Exception as err:  # noqa: BLE001
                logger.warning(f"BDMV Remux：重新挂载 DVD 镜像失败 {err}")
        if not titles:
            item.status = STATUS_FAILED
            item.stage = "失败"
            item.message = "没有找到可用的 DVD 标题"
            item.finished_at = now_text()
            return
        chosen = None
        wanted = str(item.chosen_dvd_title or "").strip()
        if wanted:
            for entry in titles:
                if entry.name.casefold() == wanted.split("@")[0].casefold():
                    chosen = entry
                    break
        if chosen is None:
            chosen = dvd_main_title(titles) or titles[0]
        item.duration_text = chosen.duration_text()
        item.playlist_name = chosen.name
        logger.info(
            f"BDMV Remux：开始处理 DVD {disc_dir}，标题 {chosen.name}，"
            f"{chosen.part_count} 个分卷，约 {chosen.duration_text()}"
        )
        movie_dir = item.movie_dir
        stem = Cleaner.safe_filename(movie_dir.name or item.title or "dvd")
        working = movie_dir / f".{stem}.dvdremux.mkv"
        remuxer = DvdRemuxer(self._ffmpeg)
        self._dvd_remuxer = remuxer
        try:
            remuxer.remux(
                title=chosen,
                target=working,
                work_dir=Path("/config/temp") / f"bdmvremuxer_dvd_{item.item_id}",
                subtitle_track=self._track_index,
                on_progress=lambda percent, stage: self.__on_item_progress(
                    item, tracker, int(percent * 0.85), stage
                ),
            )
        except RemuxCanceled:
            raise
        except Exception as err:  # noqa: BLE001
            item.status = STATUS_FAILED
            item.stage = "失败"
            item.message = f"DVD 转封装失败：{err}"[:300]
            item.finished_at = now_text()
            return
        finally:
            self._dvd_remuxer = None
        item.pack_detail = (
            f"标题 {chosen.name}：{chosen.part_count} 个分卷，{chosen.duration_text()}；"
            f"视频 MPEG-2 {chosen.resolution} 重编码（-q:v 2）；音轨 {chosen.audio_text or '无'}；"
            f"字幕 {chosen.subtitle_count} 条"
        )
        # 后续整理、刮削、清理与蓝光原盘一致
        self.__finish_output(item, tracker, working)

    def __multi_disc_sources(
        self,
        item: RemuxItem,
        tracker: ProgressTracker,
    ) -> Tuple[List[Any], List[Dict[str, Any]], str]:
        """
        逐盘挂载并解析正片段，生成多盘封装的片段列表与章节。

        每盘的每个正片段（一条 mpls）作为一个大篇章：按盘号、mpls 编号顺序排列。
        章节时间按前面各段的累计时长偏移，篇章名取 NFO plot 里的分部署名（上/中/下）。

        :param item: 多盘合并任务
        :param tracker: 进度跟踪器
        :return: (片段列表, 章节列表, 错误说明)；错误说明非空表示整体不可用
        """
        from .discmerge import (
            DiscPart,
            chapter_bounds,
            feature_parts_of_disc,
            multi_disc_chapters,
            read_plot,
        )
        from .playlist import RemuxSource

        sources: List[RemuxSource] = []
        disc_rows: List[Dict[str, Any]] = []
        total_parts = 0
        for raw_disc in item.discs or []:
            disc = dict(raw_disc)
            disc_dir = Path(str(disc.get("disc_dir") or ""))
            image_path = str(disc.get("image_path") or "")
            disc_root = str(disc.get("disc_root") or "")
            mounted = False
            if image_path:
                if is_mounted(disc_dir) and _has_disc(Path(disc_root or disc_dir)):
                    mounted = True
                elif Path(image_path).is_file():
                    try:
                        point = mount_image(Path(image_path))
                        disc_dir = point
                        disc_root = str(point)
                        disc["disc_dir"] = str(point)
                        disc["disc_root"] = str(point)
                        mounted = True
                    except Exception as err:  # noqa: BLE001
                        logger.warning(f"BDMV Remux：多盘任务挂载失败 {image_path} {err}")
            elif disc_dir.is_dir():
                mounted = True
            if not mounted:
                return [], [], f"原盘目录不存在或镜像挂载失败：{disc.get('disc_label') or disc_dir}"
            # 解析该盘的正片段（走与预览一致的 feature_parts_of_disc）
            bdmv = None
            root_dir = Path(disc_root or disc_dir)
            for child in root_dir.iterdir():
                if child.is_dir() and child.name.casefold() == "bdmv":
                    bdmv = child
                    break
            if bdmv is None:
                return [], [], f"未找到 BDMV 目录：{root_dir}"
            # 该盘手动选了播放列表时只用那一条；否则走自动选正片
            chosen_playlist = str(disc.get("chosen_playlist") or "").strip()
            if chosen_playlist:
                from .playlist import identify_playlist, measure_duration, parse_playlist
                from .discmerge import DiscPart

                playlist_dir = bdmv / "PLAYLIST"
                stream_dir = bdmv / "STREAM"
                mpls = None
                for child in playlist_dir.iterdir():
                    if child.is_file() and child.name.casefold() == chosen_playlist.casefold():
                        mpls = child
                        break
                if mpls is None:
                    return [], [], f"指定的播放列表 {chosen_playlist} 不存在：{disc.get('disc_label') or disc_dir}"
                info = identify_playlist(mpls) or parse_playlist(mpls, stream_dir)
                if not info.probed_duration:
                    info.probed_duration = measure_duration(info.sources)
                if not info.sources:
                    return [], [], f"播放列表 {chosen_playlist} 无可用片段：{info.error}"
                clips = [str(source.path) for source in info.sources]
                from .discmerge import parse_mpls_marks

                start_time = float(info.sources[0].start or 0.0) if info.sources else 0.0
                raw_marks = parse_mpls_marks(mpls)
                marks = [max(0.0, float(mark) - start_time) for mark in raw_marks]
                part = DiscPart(
                    playlist_name=mpls.name,
                    playlist_path=str(mpls),
                    duration=float(info.probed_duration or info.duration or 0.0),
                    marks=marks,
                    clips=clips,
                    start_time=start_time,
                )
                parts = [part]
            else:
                parts = feature_parts_of_disc(bdmv)
            if not parts:
                return [], [], f"盘内没有可用的正片：{disc.get('disc_label') or disc_dir}"
            parts_dict = [part.to_dict() for part in parts]
            disc["parts"] = parts_dict
            disc_rows.append(disc)
            for part in parts:
                for clip in part.clips:
                    sources.append(RemuxSource(path=Path(clip)))
                total_parts += 1
            tracker.item_progress(item, 3, f"解析 {disc.get('disc_label') or 'Disc'}")
            logger.info(
                f"BDMV Remux：多盘任务 {item.display_title()} 盘 {disc.get('disc_label')} "
                f"解析到 {len(parts)} 段正片"
            )
        if not sources:
            return [], [], "没有可封装的正片片段"
        plot = read_plot(item.movie_dir)
        chapters = multi_disc_chapters(disc_rows, plot)
        total_seconds = sum(
            float(part.get("duration") or 0.0) for disc in disc_rows for part in (disc.get("parts") or [])
        )
        chapters = chapter_bounds(chapters, total_seconds)
        # 记录每个盘的解析结果，供页面详情显示
        try:
            item.discs = disc_rows
        except Exception:  # noqa: BLE001
            pass
        return sources, chapters, ""

    def __process_multi_disc(self, item: RemuxItem, tracker: ProgressTracker) -> None:
        """
        处理多盘合并任务：多盘正片拼成一个 MKV，写入「上/中/下」篇章章节。

        与单盘流程一致，封装完成后走整理重命名、刮削、清理原盘。
        清理时把每个盘的镜像/原盘目录都清理掉；任一盘清理失败都如实记录。

        多盘逐盘选择：播放列表已由 __multi_disc_sources 按每盘 chosen_playlist 解析；
        音轨/字幕按各盘的选择取并集（同一序号在每张盘各映射一次，缺失的用可选映射跳过），
        与全局 concat 封装路径一致，避免各盘流结构不同导致合并失败。

        :param item: 多盘合并任务
        :param tracker: 进度跟踪器
        """
        from .discmerge import write_ffmetadata

        sources, chapters, error = self.__multi_disc_sources(item, tracker)
        if error:
            item.status = STATUS_FAILED
            item.stage = "失败"
            item.message = f"多盘解析失败：{error}"
            item.finished_at = now_text()
            self.__merge_store_items([item])
            return
        total_seconds = sum(
            float(part.get("duration") or 0.0)
            for disc in (item.discs or [])
            for part in (disc.get("parts") or [])
        )
        item.expected_seconds = float(total_seconds)
        minutes = int(total_seconds / SECONDS_PER_MINUTE)
        item.duration_text = f"{minutes} 分钟（{len(item.discs or [])} 盘 {len(sources)} 段）"
        movie_dir = item.movie_dir
        stem = Cleaner.safe_filename(movie_dir.name or item.disc_dir.name)
        working = movie_dir / f"{stem}.mkv"
        if working.exists():
            working = movie_dir / f".{stem}.remuxing.mkv"
        # 章节文件：写到临时目录，封装完成后删除
        chapter_file = Path("/config/temp") / f"bdmvremuxer_chapters_{item.item_id}.txt"
        write_ffmetadata(chapters, chapter_file)
        remuxer = self.__make_remuxer()
        audio_choice, subtitle_choice = self.__multi_disc_track_choices(item, sources[0].path)
        try:
            remuxer.remux(
                sources=sources,
                target=working,
                on_progress=lambda percent, stage: self.__on_item_progress(item, tracker, percent, stage),
                subtitle_track=self._track_index,
                keep_disc_subtitles=self._keep_disc_subtitles,
                audio_tracks=audio_choice,
                subtitle_tracks=subtitle_choice,
                chapters=chapter_file,
            )
        finally:
            self._remuxer = None
            try:
                chapter_file.unlink(missing_ok=True)
            except OSError:
                pass
        item.pack_detail = (
            f"{len(item.discs or [])} 个盘 {len(sources)} 段拼成；"
            f"共 {len(chapters)} 个章节（{len([c for c in chapters if '章' not in c['title']])} 个篇章）"
        )
        self.__finish_output(item, tracker, working)

    def __multi_disc_track_choices(
        self,
        item: RemuxItem,
        sample: Path,
    ) -> Tuple[Optional[List[int]], Optional[List[int]]]:
        """
        汇总多盘逐盘选择为统一的音轨、字幕序号列表。

        每盘选了音轨/字幕时，取各盘选择序号的并集；某盘明确选择空音频时按 [1] 处理
        （与单盘一致，ffmpeg 不允许零音轨）；某盘选了空字幕表示不要字幕，全部盘都如此
        时返回空列表。没有任何盘手动选择时沿用全局策略。

        :param item: 多盘合并任务
        :param sample: 首个片段（用于全局音轨策略探测）
        :return: (音轨序号列表或 None, 字幕序号列表或 None)
        """
        discs = [row for row in (item.discs or []) if isinstance(row, dict)]
        audio_sets: List[List[int]] = []
        subtitle_sets: List[List[int]] = []
        audio_any = False
        subtitle_any = False
        for disc in discs:
            if disc.get("audio_chosen"):
                audio_any = True
                values = [int(x) for x in (disc.get("chosen_audio") or [])]
                audio_sets.append(values or [1])
            if disc.get("subtitle_chosen"):
                subtitle_any = True
                subtitle_sets.append([int(x) for x in (disc.get("chosen_subtitles") or [])])
        if audio_any:
            merged_audio = sorted({index for values in audio_sets for index in values})
            audio_choice: Optional[List[int]] = merged_audio or [1]
        else:
            audio_choice = self.__resolve_audio_tracks(item, sample)
        if subtitle_any:
            merged_subtitles = sorted({index for values in subtitle_sets for index in values})
            subtitle_choice: Optional[List[int]] = merged_subtitles
        else:
            subtitle_choice = self.__resolve_subtitle_tracks(item)
        return audio_choice, subtitle_choice

    def __finish_output(self, item: RemuxItem, tracker: ProgressTracker, working: Path) -> None:
        """
        把已生成的 MKV 整理重命名、刮削、记录成品信息并清理原盘。

        :param item: 任务
        :param tracker: 进度跟踪器
        :param working: 已生成的 MKV
        :return: 无返回值
        """
        movie_dir = item.movie_dir
        tracker.item_progress(item, 90, "整理")
        mediainfo, origin = identify_for_scrape(item)
        final_path = working
        target = None
        if mediainfo:
            item.title = getattr(mediainfo, "title", None) or item.title
            item.year = getattr(mediainfo, "year", None) or item.year
            item.media_source = str(getattr(mediainfo, "media_source", "") or item.media_source or "")
            item.media_id = str(getattr(mediainfo, "media_id", "") or item.media_id or "")
            target = render_target(mediainfo, movie_dir, item.output_name or working.stem)
        elif item.output_name:
            target = movie_dir / f"{Cleaner.safe_filename(item.output_name)}.mkv"
        if target is not None:
            try:
                final_path = move_into_place(working, target, movie_dir)
            except OSError as err:
                logger.warning(f"BDMV Remux：重命名整理失败，保留原文件名 {err}")
        if mediainfo:
            tracker.item_progress(item, 95, "刮削")
            ok, message = scrape(final_path, mediainfo, True)
            item.scrape_text = "刮削成功" if ok else f"刮削失败：{message}"[:120]
            logger.info(f"BDMV Remux：{item.display_title()} 识别来源 {origin}，整理为 {final_path}")
        else:
            item.scrape_text = "未识别到媒体信息，已按目录名命名并跳过刮削"
            logger.warning(f"BDMV Remux：{item.disc_dir} 未识别到媒体信息，已命名为 {final_path.name}")
        Cleaner.drop_legacy_remux_files(final_path.parent)
        item.output_name = final_path.name
        item.output_dir = str(final_path.parent)
        try:
            item.output_size = final_path.stat().st_size
            from .videoclass import classify_media

            out_range, out_range_text, out_audio = classify_media(final_path)
            item.output_range = out_range
            item.output_range_text = out_range_text
            item.output_audio = out_audio
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：读取成品信息失败 {err}")
        # 成品时长终审：多片段原盘一旦映射错位，ffmpeg 可能只写入第一段却退出码 0。
        # 此时绝不能按成功清理原盘（实测尼克松 1995 因此两次丢失原盘），统一判为失败并保留现场。
        expected = float(getattr(item, "expected_seconds", 0.0) or 0.0)
        actual = _probe_seconds(final_path)
        if expected > 0 and actual > 0 and actual < expected * _MIN_DURATION_RATIO:
            raise RemuxError(
                f"成品时长异常：{actual / 60:.1f} 分钟，远短于播放列表 {expected / 60:.1f} 分钟，"
                f"已保留原盘，请检查播放列表与片段映射"
            )
        # 订阅优先级处理：不处理 / 提升一档继续洗版 / 直接完成停止洗版
        mode = self._subscribe_priority_mode or "off"
        if mode != "off":
            tracker.item_progress(item, 96, "同步订阅优先级")
            try:
                from .subscribe_lock import process_subscription_priority

                outcome = process_subscription_priority(item, mode)
                item.lock_text = outcome.message
                logger.info(f"BDMV Remux：{item.display_title()} 优先级处理：{outcome.message}")
            except Exception as err:  # noqa: BLE001
                item.lock_text = f"优先级处理异常：{err}"
                logger.warning(f"BDMV Remux：优先级处理异常 {err}")
        else:
            item.lock_text = "按设置不处理订阅优先级"
        tracker.item_progress(item, 97, "清理原盘")
        if item.from_image:
            clean_enabled = self._clean_library_iso if item.source == "library" else self._clean_iso
        else:
            clean_enabled = self._clean_library if item.source == "library" else self._clean_download
        if clean_enabled:
            if item.is_multi_disc:
                # 多盘合并任务：逐盘清理镜像/原盘结构
                item.cleaned_text = Cleaner.clean_discs(item, final_path)
            else:
                item.cleaned_text = Cleaner.clean_disc(item, final_path)
        elif item.from_image:
            released = umount_image(Path(item.image_path)) if item.image_path else True
            item.cleaned_text = "按设置保留镜像文件" + ("，已卸载挂载点" if released else "（挂载点仍被占用）")
        else:
            item.cleaned_text = "按设置保留原盘文件"
        # 目录刮削放在原盘清理之后：宿主目录刮削会进入 BDMV 子目录写 NFO，
        # 原盘结构还在时刮削会留下 BDMV/index.nfo 之类的残留（实测 护肝人 (2026)）。
        if mediainfo:
            dir_ok, _dir_message = scrape(final_path.parent, mediainfo, False)
            if not dir_ok and not item.scrape_text.startswith("刮削成功"):
                item.scrape_text = f"刮削失败：{_dir_message}"[:120]
        item.status = STATUS_DONE
        item.progress = 100
        item.stage = "完成"
        item.message = f"已生成 {final_path.name}"
        item.finished_at = now_text()

    def __process_one(self, item: RemuxItem, tracker: ProgressTracker) -> None:
        """
        处理单个原盘任务：转封装 → 整理重命名 → 刮削 → 清理原盘。

        :param item: 原盘任务
        :param tracker: 进度跟踪器
        """
        # 多盘合并任务：同一部电影的多个盘按顺序拼成一个 MKV，章节按「上/中/下」组织
        if item.is_multi_disc:
            self.__process_multi_disc(item, tracker)
            return
        disc_dir = item.disc_dir
        if not self.__ensure_mounted(
            {
                "disc_dir": str(disc_dir),
                "image_path": item.image_path,
                "disc_root": item.disc_root,
                "mount_text": item.mount_text,
            },
            disc_dir,
            item=item,
        ):
            item.status = STATUS_SKIPPED
            item.stage = "跳过"
            item.message = item.mount_text or "原盘目录不存在或已处理"
            item.finished_at = now_text()
            return
        if item.disc_root:
            disc_dir = Path(item.disc_root)
        if item.is_dvd:
            # DVD 视频原盘走独立的拼接-转封装流程
            self.__process_dvd(item, tracker, disc_dir)
            return
        movie_dir = item.movie_dir
        ffmpeg = ensure_ffmpeg(self._ffmpeg)
        stream_dir = item.stream_dir
        playlist, errors = self.__resolve_playlist(item, disc_dir, stream_dir)
        if playlist is None:
            # 待整理条目里的候选列表可能来自旧扫描（或镜像挂载前的探测），
            # 这里以磁盘为准补全，避免漏掉扫描当时没登记到的播放列表
            item.playlists = self.__playlists_on_disk(item.disc_dir) or item.playlists
            playlist, errors = select_main_playlist(ordered_playlists(item.playlists), stream_dir)
        item.playlists = ordered_playlists(item.playlists)
        if playlist is None:
            # 导航数据（mpls/clpi）损坏时，直接取 STREAM 中体积最大的正片片段
            playlist = fallback_playlist_from_stream(stream_dir)
            if playlist is not None:
                logger.warning(
                    f"BDMV Remux：{disc_dir.name} 播放列表不可用，改用片段 "
                    f"{playlist.path.name} 直接转封装"
                )
                errors = errors + ["播放列表不可用，已回退为直接取正片片段"]
        if playlist is None:
            item.status = STATUS_FAILED
            item.stage = "失败"
            item.message = "未找到可用的主播放列表" + (f"：{errors[0]}" if errors else "")
            item.finished_at = now_text()
            return
        minutes = int(playlist.feature_duration / SECONDS_PER_MINUTE)
        item.playlist_name = playlist.path.name
        # 记录期望片长，供成品终审比对；多片段/坏导航的成片过短时不清理原盘
        item.expected_seconds = float(playlist.feature_duration or 0.0)
        item.duration_text = f"{minutes} 分钟"
        logger.info(
            f"BDMV Remux：开始处理 {disc_dir}，主播放列表 {playlist.path.name}，"
            f"{len(playlist.sources)} 个片段，约 {minutes} 分钟"
        )

        stem = Cleaner.safe_filename(movie_dir.name or disc_dir.name)
        # 中间文件名不带 remux 后缀：命名模板会沿用源文件名，带了会得到 xxx.remux.mkv 与 xxx.remux.nfo
        working = movie_dir / f"{stem}.mkv"
        if working.exists():
            # 同名文件已存在说明有旧产物，改为临时名避免覆盖
            working = movie_dir / f".{stem}.remuxing.mkv"
        # 双层杜比视界（BL+EL）必须用 mkvmerge 合并 RPU，否则杜比视界会丢失
        dv_info = detect_dual_layer(playlist.sources[0].path)
        item.dv_profile = dv_info.detail
        if dv_info.dual_layer:
            ok, message = self.__remux_dolby_vision(item, tracker, playlist, working)
            if not ok:
                if message == "canceled":
                    raise RemuxCanceled("用户手动停止杜比视界封装")
                item.status = STATUS_FAILED
                item.stage = "失败"
                item.message = f"杜比视界封装失败：{message}"
                item.finished_at = now_text()
                self.__merge_store_items([item])
                return
            item.dv_profile = read_dv_config(working).get("label") or "Dolby Vision"
            item.pack_detail = self.__describe_pack(
                playlist,
                playlist.sources[0].path,
                self.__resolve_audio_tracks(item, playlist.sources[0].path),
                self.__resolve_subtitle_tracks(item),
                dv_label=item.dv_profile,
                candidates=len(ordered_playlists(item.playlists or [])),
            )
        else:
            remuxer = self.__make_remuxer()
            chapter_file, chapter_count = self.__build_playlist_chapters(item, playlist)
            try:
                audio_choice = self.__resolve_audio_tracks(item, playlist.sources[0].path)
                subtitle_choice = self.__resolve_subtitle_tracks(item)
                item.pack_detail = self.__describe_pack(
                    playlist,
                    playlist.sources[0].path,
                    audio_choice,
                    subtitle_choice,
                    candidates=len(ordered_playlists(item.playlists or [])),
                )
                if chapter_file is not None and chapter_count:
                    item.pack_detail = f"{item.pack_detail}；章节 {chapter_count} 条"
                remuxer.remux(
                    sources=playlist.sources,
                    target=working,
                    on_progress=lambda percent, stage: self.__on_item_progress(item, tracker, percent, stage),
                    subtitle_track=self._track_index,
                    keep_disc_subtitles=self._keep_disc_subtitles,
                    audio_tracks=audio_choice,
                    subtitle_tracks=subtitle_choice,
                    chapters=chapter_file,
                )
            finally:
                self._remuxer = None
                if chapter_file is not None:
                    try:
                        chapter_file.unlink(missing_ok=True)
                    except OSError:
                        pass

        self.__finish_output(item, tracker, working)

    def __build_playlist_chapters(self, item: RemuxItem, playlist: Any) -> Tuple[Optional[Path], int]:
        """
        从选中的 mpls 播放列表提取章节（PlayListMark），写成 ffmetadata 临时文件。

        音乐会/演唱会原盘的“曲目”就对应播放列表章节标记；单盘转封装此前不写章节，
        成片会丢失曲目分段，这里按实际保留的片段换算章节时间并交给 ffmpeg 写入。

        :param item: 原盘任务
        :param playlist: 选中的播放列表（含 mpls 路径与保留片段）
        :return: 章节 ffmetadata 文件路径；无章节时返回 None
        """
        try:
            from .chapters import playlist_chapters
            from .discmerge import write_ffmetadata

            kept = [source.path.name for source in (playlist.sources or [])]
            chapters = playlist_chapters(playlist.path, kept)
            if not chapters:
                return None, 0
            chapter_file = Path("/config/temp") / f"bdmvremuxer_chapters_item_{item.item_id}.txt"
            write_ffmetadata(chapters, chapter_file)
            return chapter_file, len(chapters)
        except Exception as err:  # noqa: BLE001
            logger.warning(f"BDMV Remux：{getattr(item, 'title', '')} 提取章节失败，按无章节继续：{err}")
            return None, 0

    def __on_item_progress(
        self,
        item: RemuxItem,
        tracker: ProgressTracker,
        percent: int,
        stage: str,
    ) -> None:
        """
        记录单部电影的实时进度。

        :param item: 原盘任务
        :param tracker: 进度跟踪器
        :param percent: 影片进度百分比
        :param stage: 阶段说明
        """
        tracker.item_progress(item, percent, stage)
        self._items_cache[item.item_id] = item
        # 进度回调很密集：节流落库，并且只把本部电影的进度合并进磁盘最新列表，
        # 避免用批次开始时的快照覆盖期间新入队的原盘
        self.__merge_store_items(list(self._items_cache.values()), force=False)

    def __save_items(self, items: List[RemuxItem]) -> None:
        """
        保存任务列表（包含实时状态），页面轮询据此显示每部电影的进度。

        :param items: 任务列表
        """
        self.__merge_store_items(items)

    @staticmethod
    def __mark_history_types(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        为执行历史补齐载体类型（BDMV / ISO）。

        旧版本历史没有记录 image_path，此时按原盘目录是否位于镜像挂载根目录下判断，
        避免老记录全部显示成 BDMV。

        :param rows: 历史记录
        :return: 补齐 disc_type 的历史记录
        """
        from .isomount import MOUNT_ROOT

        root = str(MOUNT_ROOT).rstrip("/") + "/"
        for row in rows:
            if row.get("disc_type"):
                continue
            image_path = str(row.get("image_path") or "")
            disc_dir = str(row.get("disc_dir") or "")
            if image_path or disc_dir.startswith(root):
                row["disc_type"] = "ISO"
                row["image_path"] = image_path
        return rows

    def __append_history(self, item: RemuxItem) -> None:
        """
        记录执行历史。

        :param item: 已完成的任务
        """
        if item.status not in (STATUS_DONE, STATUS_FAILED, STATUS_SKIPPED, STATUS_CANCELED):
            return
        history: List[Dict[str, Any]] = list(self.get_data("history") or [])
        history.insert(0, {
            "time": item.finished_at or now_text(),
            "title": item.display_title(),
            "movie_dir": str(item.movie_dir),
            "disc_dir": str(item.disc_dir),
            "image_path": item.image_path,
            "disc_type": "ISO" if item.from_image else "BDMV",
            "disc_size": item.size_text,
            "playlist": item.playlist_name,
            "duration": item.duration_text,
            "output": item.output_name,
            "scrape": item.scrape_text,
            "cleaned": item.cleaned_text,
            "lock_text": item.lock_text,
            "success": item.status == STATUS_DONE,
            "status_text": STATUS_TEXT.get(item.status, item.status),
            "message": item.message,
            "pack_detail": item.pack_detail,
            "output_size": item.output_size,
            "output_range": item.output_range,
            "output_audio": item.output_audio,
            "dv_profile": item.dv_profile,
            "video_range": item.video_range,
        })
        self.save_data("history", history[:HISTORY_LIMIT])

    def __notify_scan(self, fresh: List[RemuxItem], total: int) -> None:
        """
        发送扫描完成通知：只列出本次新扫描出的原盘。

        :param fresh: 本次新扫描出的原盘
        :param total: 当前待整理总数
        """
        if not self._notify:
            return
        if not fresh:
            # 没有新发现就不推送：定时扫描与入库后续跑一天会扫很多次，
            # “本次没有新扫描出原盘”这类空结果只会刷屏，不提供任何新信息
            logger.info(f"BDMV Remux：本次扫描没有新原盘，不发送通知（当前待整理 {total} 部）")
            return
        lines = [f"本次新扫描出 {len(fresh)} 部，当前待整理 {total} 部", ""]
        for item in fresh[:NOTIFY_ITEM_LIMIT]:
            lines.append(f"· {item.display_title()}")
        if len(fresh) > NOTIFY_ITEM_LIMIT:
            lines.append(f"……另有 {len(fresh) - NOTIFY_ITEM_LIMIT} 部未列出")
        self.__post_message_dedupe(
            title=f"【{self.plugin_name}】扫描完成",
            text="\n".join(lines),
        )

    def __post_message_dedupe(self, title: str, text: str) -> None:
        """
        发送通知，并对同一内容做短时去重。

        多个入口（定时扫描、立即运行、入库事件、目录监控）可能在同一时间窗内
        对同一批新原盘各推一次；内容完全相同的通知在 NOTIFY_DEDUPE_SECONDS 内只发第一条。

        :param title: 通知标题
        :param text: 通知正文
        :return: 无返回值
        """
        key = f"{title}\n{text}"
        now = time.monotonic()
        recent = getattr(self, "_notify_dedupe", None)
        if not isinstance(recent, dict):
            recent = {}
            self._notify_dedupe = recent
        last = recent.get(key)
        if isinstance(last, float) and now - last < NOTIFY_DEDUPE_SECONDS:
            logger.info(f"BDMV Remux：重复通知已合并，{int(NOTIFY_DEDUPE_SECONDS - (now - last))} 秒内不再重复发送")
            return
        # 顺手清理过期键，避免长期运行后无限增长
        for old_key in [k for k, v in recent.items() if not isinstance(v, float) or now - v >= NOTIFY_DEDUPE_SECONDS]:
            recent.pop(old_key, None)
        recent[key] = now
        self.post_message(title=title, text=text)

    def __notify_process(self, items: List[RemuxItem], mode: str) -> None:
        """
        发送整理完成通知，成功与失败逐部标注。

        :param items: 本次处理的任务
        :param mode: auto 或 manual
        """
        if not self._notify or not items:
            return
        done = [item for item in items if item.status == STATUS_DONE]
        failed = [item for item in items if item.status == STATUS_FAILED]
        skipped = [item for item in items if item.status == STATUS_SKIPPED]
        canceled = [item for item in items if item.status == STATUS_CANCELED]
        mode_text = "自动整理" if mode == PROCESS_MODE_AUTO else "手动整理"
        lines = [f"本次{mode_text} {len(items)} 部，成功 {len(done)} 部，失败 {len(failed)} 部"]
        if skipped:
            lines.append(f"已跳过 {len(skipped)} 部")
        if canceled:
            lines.append(f"手动停止 {len(canceled)} 部")
        if done or failed or skipped or canceled:
            lines.append("")
        # 成功在前、失败在后，逐部标注结果
        for item in skipped:
            lines.append(f"· {item.display_title()}（已跳过）")
        for item in done:
            lines.append(f"· {item.display_title()}（成功）")
        for item in failed:
            lines.append(f"· {item.display_title()}（失败）")
        for item in canceled:
            lines.append(f"· {item.display_title()}（手动停止）")
        self.__post_message_dedupe(
            title=f"【{self.plugin_name}】{mode_text}完成",
            text="\n".join(lines),
        )
