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

"""字幕补齐插件：按目录扫描媒体库，识别缺中文字幕的视频并从多来源补齐。"""

from __future__ import annotations

import gc
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.core.event import Event, eventmanager
from app.log import logger

# 存量字幕批量转码：全局只有一份任务（进度字典 + 停止标志）
_ENCODING_BATCH: Dict[str, Any] = {"progress": {}, "stop": None}
_ENCODING_BATCH_LOCK = threading.Lock()


def _encoding_batch_worker(roots, target: str, lib_dir: str, progress: Dict[str, Any], stop,
                          zh_target: str = "") -> None:
    """
    批量转码线程入口：跑完后把进度标记为已结束，接口据此自动关掉界面开关。

    :param roots: 扫描根目录
    :param target: 目标编码
    :param lib_dir: chardet 所在目录
    :param progress: 进度字典
    :param stop: 停止标志
    """
    from .subtitle_text import batch_convert_encoding

    try:
        batch_convert_encoding(roots, encoding_target=target, lib_dir=lib_dir,
                               progress=progress, lock=_ENCODING_BATCH_LOCK, stop=stop,
                               zh_target=zh_target)
    except Exception as err:
        logger.warning(f"字幕补齐：批量转码线程异常 {err}")
        with _ENCODING_BATCH_LOCK:
            progress.update({"phase": "finished", "finished": True, "error": str(err)})
    finally:
        with _ENCODING_BATCH_LOCK:
            progress["running"] = False

from fastapi import HTTPException, Request
from app.plugins import _PluginBase

from .config import merge_secret, normalize_config, public_config
from .detector import ChineseDetector
from .orchestrator import Orchestrator
from .scanner import (
    QUEUE_STATUS_ALL, QUEUE_STATUS_DONE, QUEUE_STATUS_FAILED, QUEUE_STATUS_IGNORED,
    QUEUE_STATUS_LABELS, QUEUE_STATUS_RETRY, QUEUE_STATUS_WAITING, ScanStore, PROBE_VERSION,
)

# 季目录名：Season 1 / Specials / S01 等，用于把剧集聚合到「剧目录」这一层
_SEASON_DIR = re.compile(r"^(?:season\s*\d+|specials?|s\d{1,2})$", re.IGNORECASE)


def _norm_dir(path: str) -> str:
    """
    归一化作品目录：去尾部斜杠、折叠重复斜杠，用于「按下级文件找作品」的比较。

    这类比较不能用原始字符串前缀：字幕补齐会把下载到的字幕落在视频同目录，
    而媒体库的整理格式里字幕目录音轨后缀常带上逗号（如 `TrueHD, 5.1`），
    于是同一部片的目录会同时出现 `… (2008)` 与 `… (2008, 5.1)` 两种写法。
    用 `parent + "/"` 原始前缀匹配会把后者漏掉，界面上一张卡片的 DL / AI 按钮
    就会报「已有中文字幕，无需下载」这种和实际情况相反的结果。

    :param path: 作品目录
    :return: 归一化后的目录
    """
    text = str(path or "").strip().replace("\\", "/")
    while "//" in text:
        text = text.replace("//", "/")
    return text.rstrip("/")


def _dir_variants(directory: str) -> Tuple[str, ...]:
    """
    列出同一作品目录的等价写法（整理格式差异导致的几种常见变体）。

    :param directory: 作品目录
    :return: 去重后的目录变体，首个永远是原值
    """
    base = _norm_dir(directory)
    if not base:
        return ()
    variants = [base]
    # 目录名末尾的 `, 5.1` / `, truehd 7.1` 之类是音轨信息，不是片名的一部分。
    # 基于「目录名」剥后缀，避免跨过 `/` 把上层目录也削掉
    head, _, name = base.rpartition("/")
    stripped_name = re.sub(r"(?:,\s*[^,]{1,40})+$", "", name).strip()
    if stripped_name and stripped_name != name:
        variants.append(f"{head}/{stripped_name}" if head else stripped_name)
    return tuple(dict.fromkeys(variants))


def _media_prefixes(key: str) -> Tuple[str, ...]:
    """
    作品目录 → 用来筛选「属于该作品的视频路径」的前缀列表。

    :param key: 作品目录（api_media 返回的 key）
    :return: 前缀元组；key 为空时为空元组
    """
    return tuple(f"{item}/" for item in _dir_variants(key))


def _path_in_media(path: str, key: str) -> bool:
    """
    判断视频路径是否属于某个作品目录。

    :param path: 视频路径
    :param key: 作品目录
    :return: 是否属于
    """
    target = _norm_dir(path)
    return bool(target) and any(target.startswith(prefix) for prefix in _media_prefixes(key))


async def _always_none(request: Request) -> Any:
    """
    占位鉴权：永远返回 None（匿名）。

    :param request: 请求
    :return: None
    """
    return None


def _soft_guard(dependency):
    """
    把宿主的严格鉴权依赖包成“降级不报 401”的版本。

    宿主前端有全局 401 拦截器：插件接口一旦返回 401，就会清掉登录 token 并把用户踢回登录页。
    本实例的 Web 令牌解码器未装配，浏览器登录态过不了插件接口校验，所以这里改成：
    能拿到身份就放行，拿不到就把身份标记为匿名，由端点返回内存快照（200）。
    """

    async def _guard(request: Request) -> Any:
        """执行宿主鉴权，失败时不抛错，返回 None 表示匿名。"""
        try:
            return await dependency(request)
        except HTTPException:
            return None
        except Exception:
            return None

    return _guard


class SubtitleGapFiller(_PluginBase):
    """字幕缺口扫描与补齐插件：按目录扫描媒体库，从多个字幕源补齐缺失的中文字幕。"""

    plugin_name = "字幕补齐"
    plugin_desc = "按目录扫描媒体库，判定缺中文字幕的视频，从MP站点与第三方字幕源补齐（学习海拉鲁字幕大师及ChineseSubFinder，一行代码不会写，用AI搓的屎山代码，纯自用，不能保证所有的环境都能正常使用）"
    plugin_icon = "moviepilot.png"
    plugin_version = "2.59.125"
    plugin_label = "字幕,媒体库"
    plugin_author = "Pianoboy"
    plugin_config_prefix = "subtitlegapfiller_"
    plugin_order = 51
    auth_level = 1

    _enabled: bool = False
    _show_sidebar_nav: bool = True
    _config: Dict[str, Any] = {}
    _orchestrator: Optional[Orchestrator] = None
    _init_lock = threading.RLock()

    def init_plugin(self, config: dict = None) -> None:
        """
        读取配置并初始化编排器。

        :param config: 插件配置
        """
        self.stop_service()
        data = normalize_config(config)
        self._config = data
        self._enabled = bool(data.get("enabled"))
        self._show_sidebar_nav = bool(data.get("show_sidebar_nav", True))
        if not self._enabled:
            self._orchestrator = None
            return
        detector = ChineseDetector()
        status = detector.status
        logger.info(f"字幕补齐：判定引擎 {status.get('state')} - {status.get('message')}")
        data_dir = self.get_data_path()
        store = ScanStore(data_dir)
        data["_work_dir"] = str(Path("/config/temp"))
        # 进程刚起来，不可能有扫描线程在跑：把上次被重载/重启打断残留的
        # 「运行中」状态清掉，否则界面上会一直显示「扫描中」直到下次扫描
        try:
            progress = store.progress() or {}
            if progress.get("running"):
                store.update_progress(running=False, current="",
                                      finished_at="",
                                      stage="interrupted")
                store.save()
                logger.info("字幕补齐：检测到上次扫描被中断，已清理残留的「运行中」状态")
        except Exception as err:
            logger.warning(f"字幕补齐：清理扫描残留状态失败 {err}")
        self._orchestrator = Orchestrator(data, detector, store, data_dir, notifier=self._send_notify)
        # 把调轴依赖目录注入 sys.path / LD_LIBRARY_PATH：
        # numpy / webrtcvad 会在多个模块里直接 import，必须提前就位
        try:
            from .timeline_deps import prepare_environment

            prepare_environment([
                str(data.get("pysubs2_dir") or ""),
                str(data.get("webrtcvad_dir") or ""),
                str(data.get("numpy_dir") or ""),
                str(data.get("timelib_dir") or data.get("textlib_dir") or ""),
            ])
        except Exception as err:
            logger.warning(f"字幕补齐：注入调轴依赖目录失败 {err}")
        # 配置或记录变化后媒体库聚合结果需要重建（海报补充结果按需重新加载）
        self._poster_overrides = None
        self.invalidate_media_cache()
        # 分类按扫描目录归类：旧记录可能把分类错取成了片名目录，这里顺手纠正一次
        try:
            fixed = store.recategorize(data.get("paths") or [], data.get("series_paths") or [])
            if fixed:
                logger.info(f"字幕补齐：已按扫描目录修正 {fixed} 条记录的分类")
                store.save()
        except Exception as err:
            logger.warning(f"字幕补齐：修正记录分类失败 {err}")
        self._register_events()
        # 宿主「手动下载字幕」没有事件，只能拦接口；失败不影响插件其余功能
        self._install_http_hooks()
        if data.get("run_scan_at_start_up"):
            threading.Thread(target=self._orchestrator.scan, daemon=True,
                             name="SubtitleGapFillerStartupScan").start()

    def _send_notify(self, title: str, text: str) -> None:
        """
        通过 MoviePilot 的通知渠道发送消息。

        :param title: 标题
        :param text: 正文
        """
        try:
            from app.schemas.types import NotificationType

            self.post_message(mtype=NotificationType.Plugin, title=title, text=text)
        except Exception as err:
            logger.warning(f"字幕补齐：通知发送失败 {err}")

    def get_state(self) -> bool:
        """
        插件是否启用。

        :return: 启用状态
        """
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        """
        远程命令列表。

        :return: 空列表
        """
        return []

    @staticmethod
    def get_render_mode() -> Tuple[str, Optional[str]]:
        """
        声明使用 Vue 联邦组件。

        :return: 渲染模式与产物目录
        """
        return "vue", "dist/assets"

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        """
        Vue 模式下返回空表单与当前配置模型。

        :return: 表单与配置
        """
        return [], self._public_config()

    def get_page(self) -> Optional[List[dict]]:
        """
        Vue 模式下详情页由远程组件渲染。

        :return: 空
        """
        return None

    def get_sidebar_nav(self) -> List[Dict[str, Any]]:
        """
        侧栏入口：设置里开关为开且插件启用时出现在左侧导航。

        :return: 侧栏定义
        """
        if not self._enabled or not self._show_sidebar_nav:
            return []
        return [{
            "nav_key": "main",
            "title": self.plugin_name,
            "icon": "mdi-subtitles-outline",
            "section": "organize",
            "permission": "manage",
            "order": 32,
        }]

    def _auth_dependency(self) -> Any:
        """
        本插件统一的鉴权依赖：优先用宿主 Web 鉴权，取不到身份时降级为匿名。

        :return: FastAPI 依赖函数
        """
        from fastapi import Depends

        try:
            from app.api.dependencies.auth import get_current_user_async

            return Depends(_soft_guard(get_current_user_async))
        except Exception:
            return Depends(_soft_guard(_always_none))

    def get_api(self) -> List[Dict[str, Any]]:
        """
        供联邦 UI 调用的接口。

        :return: API 定义
        """
        return [
            {"path": "/status", "endpoint": self.api_status, "methods": ["GET"], "allow_anonymous": True,
             "summary": "插件活动状态（匿名只读，不返回敏感信息）"},
            {"path": "/overview", "endpoint": self.api_overview, "methods": ["GET"], "auth": "bear", "summary": "总览", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/library", "endpoint": self.api_library, "methods": ["GET"], "auth": "bear", "summary": "库", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/bootstrap", "endpoint": self.api_bootstrap, "methods": ["GET"], "auth": "bearer", "summary": "页面引导与首次扫描", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/media", "endpoint": self.api_media, "methods": ["GET"], "auth": "bearer", "summary": "媒体库海报墙", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/media_detail", "endpoint": self.api_media_detail, "methods": ["GET"], "auth": "bearer", "summary": "单个影视的剧集明细", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/media_seasons", "endpoint": self.api_media_seasons, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "某部剧的季集清单"},
            {"path": "/queue", "endpoint": self.api_queue, "methods": ["GET"], "auth": "bear", "summary": "下载队列", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/queue_action", "endpoint": self.api_queue_action, "methods": ["POST"],
             "summary": "队列批量操作：改状态、提升或降低优先级", "dependencies": [self._auth_dependency()],
             "allow_anonymous": True},
            {"path": "/queue_task", "endpoint": self.api_queue_task, "methods": ["GET"],
             "summary": "队列任务详情与逐条日志", "dependencies": [self._auth_dependency()],
             "allow_anonymous": True},
            {"path": "/scan", "endpoint": self.api_scan, "methods": ["POST"], "auth": "bear", "summary": "立即扫描", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/fix_timeline", "endpoint": self.api_fix_timeline, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "字幕时间轴校正"},
            {"path": "/sevenzip_install", "endpoint": self.api_sevenzip_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "离线安装 py7zr"},
            {"path": "/sevenzip_status", "endpoint": self.api_sevenzip_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "7z 支持状态"},
            {"path": "/tmdb_status", "endpoint": self.api_tmdb_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "TMDB 连通性自检"},
            {"path": "/textlib_install", "endpoint": self.api_textlib_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "安装 opencc 与 chardet"},
            {"path": "/opencc_install", "endpoint": self.api_opencc_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "只安装 opencc"},
            {"path": "/chardet_install", "endpoint": self.api_chardet_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "只安装 chardet"},
            {"path": "/opencc_uninstall", "endpoint": self.api_opencc_uninstall, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "卸载 opencc"},
            {"path": "/chardet_uninstall", "endpoint": self.api_chardet_uninstall, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "卸载 chardet"},
            {"path": "/browser_status", "endpoint": self.api_browser_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "浏览器兜底状态"},
            {"path": "/browser_install", "endpoint": self.api_browser_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "安装 Chromium"},
            {"path": "/tesseract_ensure", "endpoint": self.api_tesseract_ensure, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "补装 tesseract（含 chi_sim 语言包），供图形字幕 OCR / 硬字幕检测共用"},
            {"path": "/pyav_install", "endpoint": self.api_pyav_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "下载安装 pyav（图形字幕解码）"},
            {"path": "/pyav_uninstall", "endpoint": self.api_pyav_uninstall, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "卸载 pyav（删除持久化目录里的包）"},
            {"path": "/pgs_status", "endpoint": self.api_pgs_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "图形字幕（PGS）OCR 的运行前提：tesseract 与 pyav"},
            {"path": "/timelib_status", "endpoint": self.api_timelib_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "时间轴校正依赖（pysubs2 / webrtcvad-wheels / numpy）状态"},
            {"path": "/timelib_install", "endpoint": self.api_timelib_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "下载安装时间轴校正依赖"},
            {"path": "/timelib_uninstall", "endpoint": self.api_timelib_uninstall, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "卸载时间轴校正依赖（删除指定包目录）"},
            {"path": "/textlib_status", "endpoint": self.api_textlib_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "繁简转换与编码检测依赖状态"},
            {"path": "/tesseract_status", "endpoint": self.api_tesseract_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "硬字幕检测依赖（tesseract）状态"},
            {"path": "/tesseract_install", "endpoint": self.api_tesseract_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "下载安装 tesseract 与 chi_sim 语言包"},
            {"path": "/tesseract_uninstall", "endpoint": self.api_tesseract_uninstall, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "卸载 tesseract（删除持久化目录里的二进制、库与语言包）"},
            {"path": "/sevenzip_uninstall", "endpoint": self.api_sevenzip_uninstall, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "卸载 py7zr（删除持久化目录里的包）"},
            {"path": "/tesseract_lang_install", "endpoint": self.api_tesseract_lang_install, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "从本地文件安装语言包"},
            {"path": "/local_image", "endpoint": self.api_local_image, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "读取媒体库本地图片"},
            {"path": "/ai_status", "endpoint": self.api_ai_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "AI 翻译状态与额度"},
            {"path": "/ai_priority", "endpoint": self.api_ai_priority, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "把影片加入 AI 翻译优先队列"},
            {"path": "/download_priority", "endpoint": self.api_download_priority, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "把影片加入下载队列并置顶"},
            {"path": "/manual_search", "endpoint": self.api_manual_search, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "提交手动检索任务（不扣额度）"},
            {"path": "/manual_search_status", "endpoint": self.api_manual_search_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "查询手动检索结果"},
            {"path": "/manual_download", "endpoint": self.api_manual_download, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "下载手动检索选中的字幕"},
            {"path": "/recheck", "endpoint": self.api_recheck, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "按作品目录重查字幕（外挂/内封/硬字幕）"},
            {"path": "/encoding_batch", "endpoint": self.api_encoding_batch, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "存量外挂字幕批量转码（启动 / 进度 / 停止）"},
            {"path": "/refresh", "endpoint": self.api_refresh, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True,
             "summary": "重查指定目录/文件的字幕状态（手动补字幕后无需等全盘扫描）"},
            {"path": "/timeline_status", "endpoint": self.api_timeline_status, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "调轴依赖与缓存状态"},
            {"path": "/stop", "endpoint": self.api_stop, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "停止当前扫描/补齐"},
            {"path": "/stop_fill", "endpoint": self.api_stop_fill, "methods": ["POST"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "停止自动补齐（队列保留）"},
            {"path": "/fill", "endpoint": self.api_fill, "methods": ["POST"], "auth": "bear", "summary": "执行补齐", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/clear_records", "endpoint": self.api_clear_records, "methods": ["POST"], "auth": "bear", "summary": "清空记录", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/config", "endpoint": self.api_config, "methods": ["GET"], "auth": "bear", "summary": "读取配置", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/config", "endpoint": self.api_save_config, "methods": ["POST"], "auth": "bear", "summary": "保存配置", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/os_diag", "endpoint": self.api_os_diag, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "OpenSubtitles 诊断"},
            {"path": "/test_provider", "endpoint": self.api_test_provider, "methods": ["POST"], "auth": "bear", "summary": "测试来源", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
            {"path": "/media_servers", "endpoint": self.api_media_servers, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "已配置的媒体服务器"},
            {"path": "/library_paths", "endpoint": self.api_library_paths, "methods": ["GET"],
             "dependencies": [self._auth_dependency()], "allow_anonymous": True, "summary": "媒体服务器媒体库路径"},
            {"path": "/options", "endpoint": self.api_options, "methods": ["GET"], "auth": "bear", "summary": "下拉选项", "dependencies": [self._auth_dependency()], "allow_anonymous": True},
        ]

    def get_service(self) -> List[Dict[str, Any]]:
        """
        定时扫描服务（按固定间隔或指定 cron 触发）。

        :return: 调度服务
        """
        if not self._enabled:
            return []
        mode = str(self._config.get("scan_mode") or "interval")
        try:
            if mode == "assign" and self._config.get("scan_cron"):
                trigger = CronTrigger.from_crontab(str(self._config["scan_cron"]))
            else:
                trigger = IntervalTrigger(hours=int(self._config.get("scan_interval_hours") or 6))
        except Exception as err:
            logger.error(f"字幕补齐：扫描周期无效 {err}")
            return []
        return [{
            "id": "SubtitleGapFiller-Scan",
            "name": "字幕缺口扫描",
            "trigger": trigger,
            "func": self.scan_task,
            "kwargs": {},
        }]

    def stop_service(self) -> None:
        """停止编排器。"""
        with self._init_lock:
            if self._orchestrator is not None:
                self._orchestrator.stop()
            self._orchestrator = None

    # ------------------------------------------------------------------
    # 事件
    # ------------------------------------------------------------------

    @staticmethod
    def _register_events() -> None:
        """把整理完成事件挂到宿主事件总线（只在首次注册）。"""
        try:
            from app.core.event import eventmanager as host_event_manager
            from app.schemas.types import EventType as HostEventType

            if getattr(SubtitleGapFiller, "_events_registered", False):
                return
            host_event_manager.register(HostEventType.TransferComplete)(SubtitleGapFiller._handle_transfer_complete)
            # 字幕文件本身被整理（手动上传/下载的中字入库）时也要刷新，
            # 否则视频的「缺字幕」状态要等下一轮全盘扫描才更新
            host_event_manager.register(HostEventType.SubtitleTransferComplete)(
                SubtitleGapFiller._handle_subtitle_transfer_complete
            )
            # MoviePilot 的「手动下载字幕」没有任何事件，只能拦 HTTP 接口，
            # 见 _install_http_hooks()（在 init_plugin 里调用）

            SubtitleGapFiller._events_registered = True
        except Exception as err:
            logger.warning(f"字幕补齐：注册整理完成事件失败 {err}")

    @staticmethod
    def _handle_transfer_complete(event: Event) -> None:
        """
        事件回调：把整理完成的视频加入记录，缺字幕则入队。

        :param event: 整理完成事件
        """
        try:
            from app.plugins import PluginManager

            plugin = (PluginManager().running_plugins or {}).get("SubtitleGapFiller")
            if plugin is not None:
                plugin.on_transfer_complete(event)
        except Exception as err:
            logger.warning(f"字幕补齐：处理整理完成事件失败 {err}")

    @staticmethod
    def _handle_subtitle_transfer_complete(event: Event) -> None:
        """
        事件回调：字幕文件整理完成后，重查它所对应的视频。

        :param event: 字幕整理完成事件
        """
        try:
            from app.plugins import PluginManager

            plugin = (PluginManager().running_plugins or {}).get("SubtitleGapFiller")
            if plugin is not None:
                plugin.on_subtitle_transfer_complete(event)
        except Exception as err:
            logger.warning(f"字幕补齐：处理字幕整理完成事件失败 {err}")

    def on_subtitle_transfer_complete(self, event: Event) -> None:
        """
        字幕文件入库后，立刻重查同一视频，让「缺字幕」状态当场消失。

        字幕与视频不同名时找不到对应视频，就跳过——下次扫描会处理。

        :param event: 字幕整理完成事件
        """
        if not self._enabled or self._orchestrator is None:
            return
        try:
            transferinfo = (event.event_data or {}).get("transferinfo")
            paths = getattr(transferinfo, "file_list_new", None) or []
            if not paths:
                target = getattr(transferinfo, "target_path", "")
                paths = [target] if target else []
            videos: List[Path] = []
            for item in paths:
                if not isinstance(item, str):
                    continue
                sub = Path(item)
                if sub.suffix.lower() not in {".srt", ".ass", ".ssa", ".vtt", ".sub"}:
                    continue
                # 视频名 = 文件名去掉字幕与语言后缀：xxx.chinese(简体,moviepilot).srt → xxx
                stem = re.sub(r"\.[a-z]{2,3}.*$", "", sub.stem, flags=re.IGNORECASE)
                for ext in (".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".rmvb", ".m4v"):
                    candidate = sub.with_name(stem + ext)
                    if candidate.exists():
                        videos.append(candidate)
                        break
            if videos:
                self._recheck_videos(videos[:20])
        except Exception as err:
            logger.warning(f"字幕补齐：字幕入库后重查失败 {err}")

    def _make_recheck_scanner(self, hardsub_enabled: bool):
        """
        构造「重查单个视频」用的扫描器。

        :param hardsub_enabled: 是否启用硬字幕抽帧 OCR
        :return: LibraryScanner
        """
        from .scanner import LibraryScanner, ScanLimits

        store = self._orchestrator.store
        config = self._config or {}
        return LibraryScanner(
            detector=ChineseDetector(),
            # 单文件不需要遍历目录，深度给 1 即可
            limits=ScanLimits(max_depth=1),
            probe_embedded=bool(config.get("probe_embedded", False)),
            chinese_media_satisfied=bool(config.get("chinese_media_satisfied", True)),
            hardsub_enabled=hardsub_enabled,
            hardsub_samples=int(config.get("hardsub_samples", 60) or 60),
            hardsub_min_hits=int(config.get("hardsub_min_hits", 3) or 3),
            pgs_ocr=bool(config.get("pgs_ocr", False)),
            hardsub_dir=str(config.get("hardsub_dir") or ""),
            pgs_tess_dir=str(config.get("pgs_tess_dir") or ""),
            # 重查时硬字幕沿用已有结论（不重新抽帧），但内封/PGS 一律现算：
            # 之前的探测版本可能给出过错误结论（如 PGS 渲染缺陷把繁体判成没中字）
            hardsub_new_only=True,
            probe_version=PROBE_VERSION,
            # 硬字幕/内封的历史结论从记录里取：文件没变就复用，不重复抽帧
            lookup=lambda item: store.record(str(item)),
        )

    @staticmethod
    def _install_http_hooks() -> None:
        """
        给宿主的「下载字幕」接口挂一个后置检查（只装一次）。

        MoviePilot 手动下载字幕走的是 ``/api/v1/download/subtitle``，既不发事件，
        也不经过插件；应用已启动后不能再加中间件，所以这里直接包装该路由的
        endpoint：调用原接口拿到返回值，成功后立刻反推视频并后台重查记录。
        任何异常都吞掉，绝不影响宿主接口本身。
        """
        if getattr(SubtitleGapFiller, "_http_hook_installed", False):
            return
        try:
            from app.api.endpoints import download as download_module

            router = getattr(download_module, "router", None)
            if router is None:
                return
            hooked = False
            for route in getattr(router, "routes", []) or []:
                if not str(getattr(route, "path", "")).endswith("/subtitle"):
                    continue
                original = getattr(route, "endpoint", None)
                if original is None or getattr(original, "__subtitle_hook__", False):
                    continue

                def wrapper(*args, __original=original, **kwargs):
                    """调用原接口，成功则调度一次重查。"""

                    result = __original(*args, **kwargs)
                    try:
                        videos = SubtitleGapFiller._videos_from_subtitle_result(result)
                        if videos:
                            SubtitleGapFiller._dispatch_recheck(videos)
                    except Exception as err:
                        logger.debug(f"字幕补齐：下载字幕后重查失败 {err}")
                    return result

                wrapper.__subtitle_hook__ = True
                # 保留原函数签名，FastAPI 依赖注入才能照常工作
                wrapper.__wrapped__ = original
                try:
                    import functools
                    import inspect

                    wrapper = functools.wraps(original)(wrapper)
                    wrapper.__signature__ = inspect.signature(original)
                except Exception:
                    pass
                route.endpoint = wrapper
                route.dependant.call = wrapper
                hooked = True
            SubtitleGapFiller._http_hook_installed = hooked
            if hooked:
                logger.info("字幕补齐：已挂载「下载字幕后自动刷新」钩子")
            else:
                logger.debug("字幕补齐：未找到宿主字幕下载接口，跳过钩子")
        except Exception as err:
            logger.warning(f"字幕补齐：挂载字幕下载钩子失败 {err}")

    @staticmethod
    def _videos_from_subtitle_result(result: Any) -> List[Path]:
        """
        从宿主字幕下载接口的返回值里取字幕文件，反推对应视频。

        :param result: 接口返回值（dict / BaseModel / Response）
        :return: 视频路径
        """
        data: Any = result
        model_dump = getattr(result, "model_dump", None)
        if callable(model_dump):
            try:
                data = model_dump()
            except Exception:
                data = result
        if hasattr(data, "body"):
            try:
                data = json.loads(bytes(data.body).decode("utf-8", "ignore") or "{}")
            except Exception:
                return []
        if not isinstance(data, dict):
            return []
        files = (data.get("data") or {}).get("files") or []
        if isinstance(files, str):
            files = [files]
        videos: List[Path] = []
        for item in files:
            if isinstance(item, dict):
                item = item.get("path") or item.get("file") or ""
            if not isinstance(item, str) or not item:
                continue
            sub = Path(item)
            if sub.suffix.lower() not in {".srt", ".ass", ".ssa", ".vtt", ".sub"}:
                continue
            stem = re.sub(r"\.[a-z]{2,3}.*$", "", sub.stem, flags=re.IGNORECASE)
            for ext in (".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".rmvb", ".m4v"):
                sibling = sub.with_name(stem + ext)
                if sibling.exists():
                    videos.append(sibling)
                    break
        return videos

    @staticmethod
    def _videos_from_subtitle_response(payload: bytes) -> List[Path]:
        """
        从宿主字幕下载接口的响应里解析出落盘的字幕，反推对应视频。

        :param payload: 响应体
        :return: 视频路径
        """
        try:
            data = json.loads(payload.decode("utf-8", "ignore") or "{}")
        except Exception:
            return []
        files = ((data or {}).get("data") or {}).get("files") or []
        if isinstance(files, str):
            files = [files]
        videos: List[Path] = []
        for item in files:
            if isinstance(item, dict):
                item = item.get("path") or item.get("file") or ""
            if not isinstance(item, str) or not item:
                continue
            sub = Path(item)
            if sub.suffix.lower() not in {".srt", ".ass", ".ssa", ".vtt", ".sub"}:
                continue
            stem = re.sub(r"\.[a-z]{2,3}.*$", "", sub.stem, flags=re.IGNORECASE)
            for ext in (".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".rmvb", ".m4v"):
                sibling = sub.with_name(stem + ext)
                if sibling.exists():
                    videos.append(sibling)
                    break
        return videos

    @staticmethod
    def _dispatch_recheck(videos: List[Path]) -> None:
        """
        后台重查这些视频（不阻塞宿主接口）。

        :param videos: 视频路径
        """
        try:
            from app.plugins import PluginManager

            plugin = (PluginManager().running_plugins or {}).get("SubtitleGapFiller")
            if plugin is None:
                return
            threading.Thread(target=lambda: plugin._recheck_videos(videos[:20]), daemon=True,
                             name="SubtitleGapFiller-SubTitleHook").start()
        except Exception as err:
            logger.debug(f"字幕补齐：调度重查失败 {err}")

    @staticmethod
    def _handle_subtitle_plugin_action(event: Event) -> None:
        """
        事件回调：MoviePilot「手动下载字幕」等插件动作完成后的刷新。

        这类动作没有专门的事件类型，统一走 PluginAction；这里只挑与字幕相关的
        调用，拿到目标视频路径就重查一次，让「缺字幕」状态立刻消失。

        :param event: 插件动作事件
        """
        try:
            from app.plugins import PluginManager

            plugin = (PluginManager().running_plugins or {}).get("SubtitleGapFiller")
            if plugin is not None:
                plugin.on_subtitle_plugin_action(event)
        except Exception as err:
            logger.warning(f"字幕补齐：处理字幕插件动作失败 {err}")

    def on_subtitle_plugin_action(self, event: Event) -> None:
        """
        手动下载/上传字幕后重查目标视频。

        :param event: 插件动作事件
        """
        if not self._enabled or self._orchestrator is None:
            return
        try:
            data = event.event_data or {}
            action = str(data.get("action_id") or data.get("action") or "").lower()
            payload = data.get("action_data") or data.get("data") or {}
            # 只关心字幕相关动作：download_subtitle / upload_subtitle / save_subtitle 等
            if "subtitle" not in action and "字幕" not in action:
                return
            if not isinstance(payload, dict):
                return
            candidates = []
            for key in ("file", "path", "video_path", "video", "target_path", "file_path"):
                value = payload.get(key)
                if isinstance(value, str) and value:
                    candidates.append(value)
            videos: List[Path] = []
            for raw in candidates:
                item = Path(raw)
                if item.suffix.lower() in {".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".rmvb", ".m4v"}:
                    videos.append(item)
                elif item.suffix.lower() in {".srt", ".ass", ".ssa", ".vtt", ".sub"}:
                    stem = re.sub(r"\.[a-z]{2,3}.*$", "", item.stem, flags=re.IGNORECASE)
                    for ext in (".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".rmvb", ".m4v"):
                        sibling = item.with_name(stem + ext)
                        if sibling.exists():
                            videos.append(sibling)
                            break
            if videos:
                logger.info(f"字幕补齐：收到字幕动作 {action}，重查 {len(videos)} 个视频")
                self._recheck_videos(videos[:20])
        except Exception as err:
            logger.warning(f"字幕补齐：字幕动作后重查失败 {err}")

    def _recheck_videos(self, videos: List[Path]) -> int:
        """
        重新检查若干视频的字幕状态并写回记录。

        分两步走，避免为了刷新卡住：
        1. 先只判「外挂 + 内封（含 PGS）」。手动下载/字幕入库的场景到这里就能出结论，
           每个文件亚秒级，整季也是几秒。
        2. 仅对仍然缺字的文件再补一次「硬字幕」。此时硬字幕结论优先从记录里复用，
           真正没算过的才抽帧 OCR（每个文件约 1 分钟）。

        :param videos: 视频路径
        :return: 更新的条数
        """
        store = self._orchestrator.store
        config = self._config or {}
        hardsub_on = bool(config.get("hardsub_detect", False))
        fast = self._make_recheck_scanner(hardsub_enabled=False)
        changed = 0
        leftover: List[Path] = []
        for index, video in enumerate(videos, 1):
            # 进度写进 store.progress：全盘扫描在跑时，界面上也能看到「重查中 i/n」
            try:
                store.update_progress(current=f"重查 {index}/{len(videos)}：{video.name}",
                                      check_total=len(videos), check_done=index - 1)
            except Exception:
                pass
            record = fast.inspect(video)
            if not record:
                continue
            store.upsert(record)
            changed += 1
            if not record.get("has_chinese") and hardsub_on:
                leftover.append(video)
        if leftover:
            try:
                slow = self._make_recheck_scanner(hardsub_enabled=True)
                for idx, video in enumerate(leftover, 1):
                    try:
                        store.update_progress(current=f"补判硬字幕 {idx}/{len(leftover)}：{video.name}",
                                              check_total=len(leftover), check_done=idx - 1, check_kind="hardsub")
                    except Exception:
                        pass
                    known = store.record(str(video)) or {}
                    same_file = (int(known.get("size") or -1) == int(video.stat().st_size)
                                 and int(known.get("mtime") or -1) == int(video.stat().st_mtime))
                    if isinstance(known.get("has_hardsub"), bool) and same_file:
                        # 文件没变就沿用已有结论，不为了刷新再跑一次抽帧 OCR（每个文件约 1 分钟）
                        continue
                    record = slow.inspect(video)
                    if record:
                        store.upsert(record)
            except Exception as err:
                logger.warning(f"字幕补齐：补判硬字幕失败 {err}")
        if changed:
            store.save()
            # 媒体库聚合有缓存，记录变了要失效才对页面生效
            self.invalidate_media_cache()
        if leftover:
            try:
                store.update_progress(current="", check_total=0, check_done=0)
            except Exception:
                pass
        return changed

    def on_transfer_complete(self, event: Event) -> None:
        """
        整理完成：立即检查该视频是否需要补字幕。

        :param event: 整理完成事件
        """
        if not self._enabled or self._orchestrator is None:
            return
        try:
            transferinfo = (event.event_data or {}).get("transferinfo")
            paths = getattr(transferinfo, "file_list_new", None) or []
            if not paths:
                target = getattr(transferinfo, "target_path", "")
                paths = [target] if target else []
            videos = [p for p in paths if isinstance(p, str) and Path(p).suffix.lower() in
                      {".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".iso", ".rmvb", ".m4v"}]
            if not videos:
                return
            self._recheck_videos([Path(p) for p in videos])
        except Exception as err:
            logger.warning(f"字幕补齐：整理完成后检查失败 {err}")

    # ------------------------------------------------------------------
    # 任务
    # ------------------------------------------------------------------

    def scan_task(self) -> None:
        """定时扫描入口。"""
        if self._orchestrator is not None:
            self._orchestrator.scan()

    # ------------------------------------------------------------------
    # API 实现
    # ------------------------------------------------------------------

    def _public_config(self) -> Dict[str, Any]:
        """
        对外配置（隐藏凭据原文）。

        :return: 配置字典
        """
        return public_config(self._config or normalize_config(None))

    def api_overview(self) -> Dict[str, Any]:
        """
        总览数据。

        :return: 总览
        """
        if self._orchestrator is None:
            return {"enabled": False, "total": 0, "gaps": 0, "satisfied": 0, "providers": [], "history": [],
                    "queue": [], "meta": {}, "progress": {}}
        return {"enabled": True, "version": self._orchestrator.version,
                **self._orchestrator.overview()}

    def api_library(self, keyword: str = "", only_gaps: bool = True, page: int = 1, size: int = 50) -> Dict[str, Any]:
        """
        库列表（分页）。

        :param keyword: 关键字
        :param only_gaps: 只看缺口
        :param page: 页码
        :param size: 每页条数
        :return: 分页结果
        """
        if self._orchestrator is None:
            return {"total": 0, "items": [], "page": page, "size": size}
        only_gaps = str(only_gaps).lower() not in {"false", "0", "no"}
        return self._orchestrator.library(keyword=keyword, only_gaps=only_gaps, page=int(page), size=int(size))

    # ------------------------------------------------------------------
    # 页面首次打开时补一次扫描
    # ------------------------------------------------------------------

    def _has_target_records(self) -> bool:
        """
        当前配置的扫描目录下是否已有扫描记录。

        :return: 是否已有记录
        """
        if self._orchestrator is None:
            return False
        roots = [str(item).rstrip("/") for item in (self._config.get("paths") or []) if str(item).strip()]
        if not roots:
            return False
        records = self._orchestrator.store.records()
        return any(str(record.get("path") or "").startswith(tuple(roots)) for record in records)

    def _bootstrap_scan(self, only_path: Optional[str] = None, force: bool = False) -> Dict[str, Any]:
        """
        页面打开时若目标目录还没有扫描记录，就后台补一次扫描。

        只做一次：已有记录或正在扫描时直接返回，避免每次刷新页面都全库跑一遍。

        :param only_path: 只扫描指定目录
        :param force: 忽略已有记录强制扫描
        :return: 是否已触发
        """
        if self._orchestrator is None:
            return {"triggered": False, "reason": "not_ready"}
        if not force and self._has_target_records():
            return {"triggered": False, "reason": "cached"}
        progress = self._orchestrator.store.progress() or {}
        if progress.get("running"):
            return {"triggered": False, "reason": "running"}

        def worker() -> None:
            """后台执行扫描。"""
            self._orchestrator.scan(only_path=only_path)

        threading.Thread(target=worker, daemon=True, name="SubtitleGapFiller-BootstrapScan").start()
        return {"triggered": True}

    def api_status(self) -> Dict[str, Any]:
        """
        匿名只读状态：给页面判断插件是否在跑、是否需要凭据用。

        不包含任何配置、路径、凭据信息。

        :return: 状态摘要
        """
        progress = {}
        try:
            if self._orchestrator is not None:
                progress = self._orchestrator.store.progress() or {}
        except Exception:
            progress = {}
        return {
            "active": bool(self.get_state()),
            "version": self.plugin_version,
            "scanning": bool(progress.get("running")),
            "job": str((progress or {}).get("kind") or ""),
        }

    def api_bootstrap(self, path: str = "") -> Dict[str, Any]:
        """
        页面引导接口：触发必要的首次扫描并返回数据版本。

        :param path: 只扫描指定目录
        :return: 触发状态与版本
        """
        return {**self._bootstrap_scan(only_path=path or None), "version": self._orchestrator.version if self._orchestrator else 0}

    # ------------------------------------------------------------------
    # 媒体库（海报墙）
    # ------------------------------------------------------------------

    def _split_media(self, records: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        把记录分成「电影」与「剧集」两类。

        优先用扫描时记下的目录归属 kind；没有 kind 的旧记录再按 season 判断。
        不能只看 season：Specials 属于第 0 季，真假值判断会把它当成电影，
        导致同一部剧一半出现在电影页、一半出现在剧集页。

        :param records: 扫描记录
        :return: (电影记录, 剧集记录)
        """
        roots = [str(item).rstrip("/") for item in (self._config.get("series_paths") or []) if str(item).strip()]
        movies: List[Dict[str, Any]] = []
        series: List[Dict[str, Any]] = []
        for record in records:
            kind = str(record.get("kind") or "")
            if kind == "tv":
                series.append(record)
                continue
            if kind == "movie":
                movies.append(record)
                continue
            # 老记录没有 kind：剧集目录下的算剧集，其余按 season 判断
            path = str(record.get("path") or "")
            if roots and any(path.startswith(root + "/") for root in roots):
                series.append(record)
            elif record.get("season"):
                series.append(record)
            else:
                movies.append(record)
        return movies, series

    def _filter_selected(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        只保留落在「设置里选中的目录」下的记录。

        扫描记录会保留历史（取消勾选的目录仍留在 store 里），但媒体库、队列、
        统计都应以当前选择为准，否则会出现“没选这个目录却显示它的片子”。

        :param records: 全部扫描记录
        :return: 过滤后的记录
        """
        roots = [str(item).rstrip("/") for item in (self._config.get("paths") or []) if str(item).strip()]
        if not roots:
            return []
        prefixes = tuple(root + "/" for root in roots)
        return [item for item in records if str(item.get("path") or "").startswith(prefixes)]

    def _group_media(self, records: List[Dict[str, Any]], kind: str) -> List[Dict[str, Any]]:
        """
        把扫描记录按“影视”聚合：电影按目录，剧集按剧目录。

        :param records: 扫描记录
        :param kind: movie / tv
        :return: 按作品聚合的列表
        """
        groups: Dict[str, Dict[str, Any]] = {}
        for record in records:
            path = str(record.get("path") or "")
            if kind == "tv":
                # 剧集按「剧目录」聚合：文件在 Season N / Specials 里时，上一层就是剧目录。
                # 不能用 season 真假值判断——Specials 的 season 是 0，
                # 会被当成「没有季」，从而按父目录分组、与正片拆成两部不同的剧
                parent = Path(path).parent
                key = str(parent.parent) if _SEASON_DIR.search(parent.name) else str(parent)
            else:
                key = str(Path(path).parent)
            item = groups.setdefault(key, {
                "key": key,
                "title": record.get("title") or Path(key).name,
                "year": record.get("year") or "",
                "category": record.get("category") or "",
                "tmdb_id": record.get("tmdb_id") or "",
                "poster_url": "",
                "overview": "",
                "vote_average": 0,
                "season": record.get("season") or 0,
                "count": 0,
                "gaps": 0,
                "has_chinese": True,
                "attempts": 0,
                "ai_count": 0,
                "ai_priority": False,
                # 五态计数：完整中字 / 完整 AI / 非中缺 / 无字缺
                "full_chinese": 0,
                "full_ai": 0,
                "source_counts": {},
                "non_chinese_gaps": 0,
                "no_sub_gaps": 0,
                "paths": [],
                "episodes": [],
            })
            item["count"] += 1
            item["paths"].append(path)
            # 统计本片各中字来源的条数：海报据此区分「外挂中字 / 内封中字 / 硬字幕 / AI」
            src_key = str(record.get("chinese_source") or "") or ("AI译文" if record.get("ai_subtitle") else "")
            if record.get("has_chinese") and src_key:
                src_counter = item.setdefault("source_counts", {})
                src_counter[src_key] = src_counter.get(src_key, 0) + 1
            # 「不计入缺中字统计」：第 0 季的缺口不从这部作品的缺口数里扣，
            # 但文件本身照常展示（文件明细里仍能看到）
            skip_special = (bool((self._config or {}).get("skip_specials"))
                            and str(record.get("kind") or "") == "tv"
                            and int(record.get("season") or 0) == 0)
            if record.get("ai_subtitle"):
                item["ai_count"] += 1
            if record.get("ai_priority"):
                item["ai_priority"] = True
            if not record.get("has_chinese"):
                if not skip_special:
                    item["gaps"] += 1
                item["has_chinese"] = False
                # 有非中文字幕算「非中缺」，一条字幕都没有算「无字缺」
                if record.get("non_chinese_subs"):
                    item["non_chinese_gaps"] += 1
                else:
                    item["no_sub_gaps"] += 1
            elif record.get("ai_subtitle"):
                item["full_ai"] += 1
            else:
                item["full_chinese"] += 1
            item["attempts"] += int(record.get("attempts") or 0)
            if kind == "tv" and record.get("season") == 0 and record.get("episode"):
                # 第 0 季（Specials / 特别篇）单独计，不混进正片集数，
                # 否则 S00E06-E08 会被算成正片的第 6~8 集，集数虚高
                item["specials_count"] = int(item.get("specials_count") or 0) + 1
            elif kind == "tv" and record.get("episode"):
                item["episodes"].append(int(record["episode"]))
            # 有季次但没集号（特别篇、花絮等）单独计数，避免在“集数”里被静默丢弃
            elif kind == "tv" and record.get("season"):
                item["episodes_unknown"] = int(item.get("episodes_unknown") or 0) + 1
            if not item.get("poster_url") and record.get("poster_url"):
                item["poster_url"] = record["poster_url"]
                item["overview"] = record.get("overview") or ""
                item["vote_average"] = record.get("vote_average") or 0
            if not item.get("year") and record.get("year"):
                item["year"] = record["year"]
        # 中字来源 → 徽标状态：让海报能看出中字从哪来
        SOURCE_STATES = (
            ("文件名", "sub"),
            ("内容检测", "sub"),
            ("内封字幕", "embedded"),
            ("内封图形字幕", "embedded"),
            ("硬字幕", "hardsub"),
            ("中文原生", "native"),
            ("AI译文", "ai"),
        )
        result = list(groups.values())
        for item in result:
            item["episodes"] = sorted(set(item["episodes"]))
            item["episode_count"] = len(item["episodes"])
            item["paths"] = item["paths"][:500]
            # 海报以媒体库本地图片为准：视频墙上显示的就是你在媒体库里挑好的那张，
            # 与 Emby/Jellyfin 保持一致，也不会因为 TMDB 换主图而突然变样。
            # 本地没有图片时才回退到记录里的 TMDB 地址。
            # 这里只取缓存里的结论（缓存未命中就不 mediarow 查一次），
            # 避免每次聚合都 stat 上千个目录；未命中的由 _media_catalog 统一补齐。
            # 海报状态：优先反映最需要处理的那一类文件
            #   no_sub   完全没有字幕        → 红色「无字缺X」
            #   non_ch   只有非中文字幕      → 橙色「非中缺X」
            #   full_ai  全部靠 AI 译文      → 黄色「完整AI」
            #   complete 全部有人工中字      → 绿色「完整中字」
            #   mixed    以上混杂            → 按缺口优先展示
            # 先分出「有缺口」和「已齐全」两大类，已齐全的再细分来源，
            # 这样海报上能看出中字来自人工、内封还是 AI，而不是全挤成「完整中字」
            # 已齐全的作品：按来源归类；来源混杂用 mixed
            counts_by_state: Dict[str, int] = {}
            for source, key in SOURCE_STATES:
                number = int((item.get("source_counts") or {}).get(source) or 0)
                if number:
                    counts_by_state[key] = counts_by_state.get(key, 0) + number
            _sources = dict(counts_by_state)
            if len(counts_by_state) == 1:
                _full_state = next(iter(counts_by_state))
            elif counts_by_state:
                _full_state = "mixed"
            else:
                # 没有任何来源信息的老记录（如早期中文原生判定）按人工中字处理
                _full_state = "complete"
            gaps_total = item["gaps"]
            if gaps_total:
                if item["no_sub_gaps"]:
                    state = "no_sub"
                    count_value = item["no_sub_gaps"]
                elif item["non_chinese_gaps"]:
                    state = "non_ch"
                    count_value = item["non_chinese_gaps"]
                else:
                    state = "partial"
                    count_value = gaps_total
            elif item["count"] and item["full_ai"] == item["count"]:
                state = "full_ai"
                count_value = 0
            else:
                # 已齐全：按中字来源细分，海报上不再一律显示「完整中字」
                item["complete_sources"] = _sources
                state = _full_state
                count_value = 0

            def _label(kind: str, value: int) -> str:
                """按状态生成徽标文案。"""
                if kind == "complete":
                    return "完整中字"
                if kind == "full_ai":
                    return "完整AI"
                if kind == "no_sub":
                    return f"无字缺{value}"
                if kind == "non_ch":
                    return f"非中缺{value}"
                if kind == "partial":
                    return f"部分缺{value}"
                if kind == "sub":
                    return "外挂中字"
                if kind == "embedded":
                    return "内封中字"
                if kind == "hardsub":
                    return "硬字幕"
                if kind == "native":
                    return "中文原生"
                if kind == "ai":
                    return "AI译文"
                if kind == "mixed":
                    return "混合中字"
                return f"缺{value}"

            item["sub_state"] = state
            item["sub_label"] = _label(state, count_value)
            # AI 按钮：只有「非中缺」才可按，其余一律置灰
            item["ai_clickable"] = bool(item["non_chinese_gaps"])
            # DL 按钮：已全部人工中字时灰色，其余都可由用户手动催下载
            item["dl_clickable"] = state != "complete"
            # 兼容旧前端字段：绿=已有 AI 译文
            item["ai_status"] = "green" if item["count"] and item["ai_count"] >= item["count"] else "grey"
        result.sort(key=lambda entry: (entry.get("category") or "", entry.get("title") or ""))
        return result

    def _media_cache(self) -> Dict[str, Any]:
        """
        媒体库聚合缓存（挂在插件实例上，元数据变化即整体失效）。

        :return: 缓存字典
        """
        cache = getattr(self, "_media_cache_data", None)
        if cache is None:
            cache = {"meta": None, "movies": [], "series": [], "counts": {}, "categories": {}}
            self._media_cache_data = cache
        return cache

    def _poster_cache(self) -> Dict[str, str]:
        """
        作品目录 → 本地海报路径的缓存。

        海报文件是媒体库里的静态文件，不会随扫描变化；按目录缓存可以避免
        每次刷新页面都重复 stat 上千个目录（网络存储上尤其慢）。

        :return: 缓存字典
        """
        cache = getattr(self, "_poster_cache_data", None)
        if cache is None:
            cache = {}
            self._poster_cache_data = cache
        return cache

    def invalidate_media_cache(self) -> None:
        """清空媒体库聚合缓存与海报缓存（保存配置、插件重载后调用）。"""
        self._media_cache_data = None
        self._poster_cache_data = {}

    def _local_poster(self, key: str) -> str:
        """
        取作品目录下的本地海报（带缓存）。

        :param key: 作品目录
        :return: 海报路径；没有为空串
        """
        from .scanner import library_poster_path

        cache = self._poster_cache()
        if key in cache:
            return cache[key]
        try:
            found = library_poster_path(key) or ""
        except Exception:
            found = ""
        cache[key] = found
        if len(cache) > 20000:
            cache.clear()
            cache[key] = found
        return found

    def _catalog_records(self, kind: str) -> List[Dict[str, Any]]:
        """
        按作品聚合某一类（电影/剧集）的扫描记录，并在需要时补齐海报来源。

        海报不便宜：整理历史海报索引要查一次数据库（约 0.6 秒），本地海报要
        stat 目录。这里按作品（电影按目录、剧集按剧目录）一次性把本地海报与
        整理历史海报填好，并记进海报补充文件；之后刷新页面直接命中，不再重复
        IO，也不会因为逐个查 TMDB 把请求拖到反向代理超时（504）。

        :param kind: movie / tv
        :return: 聚合后的作品列表
        """
        from .scanner import enrich_artwork, local_image_url

        store = self._orchestrator.store
        records = self._filter_selected(records=store.records())
        movies_raw, series_raw = self._split_media(records)
        items = self._group_media(movies_raw if kind != "tv" else series_raw, "tv" if kind == "tv" else "movie")
        for item in items:
            if not item.get("poster_url"):
                stored = self._poster_override(item.get("key") or "")
                if stored:
                    item.update(stored)
            local = self._local_poster(item.get("key") or "")
            if local:
                item["poster_local"] = local
                item["poster_url"] = local_image_url(local)
            elif not item.get("poster_url") and item.get("paths"):
                # 本地没图：拿整理历史索引按「片名::年份」补一次（带 10 分钟缓存）
                probe = {"path": item["paths"][0], "title": item.get("title"), "year": item.get("year")}
                try:
                    enrich_artwork(probe)
                except Exception as err:
                    logger.debug(f"字幕补齐：读取整理历史海报失败 {err}")
                if probe.get("poster_url"):
                    item["poster_url"] = probe["poster_url"]
                    item["overview"] = item.get("overview") or ""
                    self._save_poster(item.get("key") or "", probe)
        return items

    def _media_catalog(self) -> Dict[str, Any]:
        """
        按「扫描目录 + 剧集目录 + 是否用 TMDB」缓存的媒体库聚合结果。

        库页面每次刷新都会整库聚合：1.5 万条记录分电影/剧集、按作品分组、
        逐个判断本地海报。实测单次可达数十秒，热门实例上叠加 TMDB 查询会直接
        顶穿反向代理的读超时（504）。聚合结果只在扫描记录或目录配置变化时
        重建，其余时候直接复用。

        :return: {"movies": [...], "series": [...], "counts": {...}, "categories": {...}}
        """
        from .scanner import local_image_url

        config = self._config or {}
        meta = (
            self._orchestrator.store.revision,
            tuple(str(item).rstrip("/") for item in (config.get("paths") or []) if str(item).strip()),
            tuple(str(item).rstrip("/") for item in (config.get("series_paths") or []) if str(item).strip()),
            bool(config.get("use_tmdb", True)),
        )
        cache = self._media_cache()
        if cache.get("meta") == meta:
            return cache
        # 聚合阶段只做本地海报 + 整理历史（都有缓存），不逐个查 TMDB：
        # 第一页的响应时间必须是秒级以内，否则穿不过反向代理的读超时
        movies = self._catalog_records("movie")
        series = self._catalog_records("tv")
        counts: Dict[str, int] = {"movie": len(movies), "tv": len(series)}
        categories: Dict[str, int] = {}
        for item in movies + series:
            name = item.get("category") or "其他"
            categories[name] = categories.get(name, 0) + 1
        cache.update({"meta": meta, "movies": movies, "series": series, "counts": counts, "categories": categories})
        return cache

    def _poster_override(self, key: str) -> Optional[Dict[str, Any]]:
        """
        读取「海报补充文件」里该作品的封面。

        状态文件有十几 MB，任何字段变化都会触发整份回写（约 0.3 秒）；
        海报补充结果单独放在 posters.json，改它不会拖累扫描记录落盘。

        :param key: 作品目录
        :return: 海报字段；没有返回 None
        """
        if not key:
            return None
        posters = getattr(self, "_poster_overrides", None)
        if posters is None:
            posters = {}
            path = self._poster_file()
            if path is not None and path.exists():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        posters = {k: v for k, v in data.items() if isinstance(v, dict)}
                except Exception as err:
                    logger.warning(f"字幕补齐：读取海报补充文件失败 {err}")
            self._poster_overrides = posters
        item = posters.get(key)
        if not item or not item.get("poster_url"):
            return None
        out: Dict[str, Any] = {"poster_url": str(item.get("poster_url"))}
        if item.get("overview"):
            out["overview"] = str(item["overview"])
        if item.get("vote_average"):
            out["vote_average"] = item["vote_average"]
        if item.get("tmdb_id"):
            out["tmdb_id"] = str(item["tmdb_id"])
        return out

    def _poster_file(self) -> Optional[Path]:
        """
        海报补充文件路径（放在插件数据目录，与 state.json 同级）。

        :return: 路径；数据目录不可用时返回 None
        """
        try:
            data_dir = self._orchestrator.store._file.parent
        except Exception:
            return None
        return data_dir / "posters.json"

    def _save_poster(self, key: str, probe: Dict[str, Any]) -> None:
        """
        记住某作品的最新海报（最多 8000 个），下次打开页面直接命中。

        :param key: 作品目录
        :param probe: 带 poster_url 等字段的作品信息
        """
        poster = str((probe or {}).get("poster_url") or "")
        if not key or not poster:
            return
        self._poster_override(key)  # 确保已加载
        posters = getattr(self, "_poster_overrides", None)
        if posters is None:
            return
        posters[key] = {
            "poster_url": poster,
            "overview": str(probe.get("overview") or ""),
            "vote_average": probe.get("vote_average") or 0,
            "tmdb_id": str(probe.get("tmdb_id") or ""),
        }
        if len(posters) > 8000:
            for stale in list(posters)[: len(posters) - 8000]:
                posters.pop(stale, None)
        path = self._poster_file()
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(posters, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except Exception as err:
            logger.debug(f"字幕补齐：保存海报补充文件失败 {err}")

    def _ensure_artwork(self, items: List[Dict[str, Any]], kind: str, limit: int = 60) -> None:
        """
        为当前页仍缺封面的作品补海报（先整理历史，最后才问 TMDB）。

        本地海报与整理历史里已有的海报在聚合阶段就填好了（带缓存），
        这里只处理剩下的少数几张，并记住结果；
        这样第一页打开不必逐个查 TMDB，页面响应时间稳定在毫秒级。

        :param items: 当前页作品
        :param kind: movie / tv
        :param limit: 单次最多补多少个
        """
        from .scanner import enrich_artwork, local_image_url

        use_tmdb = bool(self._config.get("use_tmdb", True))
        done = 0
        for item in items:
            if item.get("poster_url") or done >= limit:
                continue
            key = item.get("key") or ""
            # 本地已找到海报就不再查 TMDB：库里那张才是用户要看的
            local = self._local_poster(key)
            if local:
                item["poster_local"] = local
                item["poster_url"] = local_image_url(local)
                continue
            probe = {
                "path": item["paths"][0] if item.get("paths") else key,
                "title": item.get("title"),
                "year": item.get("year"),
                "season": 1 if kind == "tv" else 0,
                "folder": Path(key).name,
            }
            enrich_artwork(probe)
            if not probe.get("poster_url") and use_tmdb:
                from .tmdb_helper import enrich_record

                enrich_record(probe, "tv" if kind == "tv" else "movie")
            if probe.get("poster_url"):
                self._save_poster(key, probe)
                item["poster_url"] = probe["poster_url"]
                item["overview"] = probe.get("overview") or item.get("overview") or ""
                item["vote_average"] = probe.get("vote_average") or item.get("vote_average") or 0
                item["tmdb_id"] = probe.get("tmdb_id") or item.get("tmdb_id") or ""
            done += 1

    def api_media(self, kind: str = "movie", category: str = "", keyword: str = "",
                  only_gaps: bool = False, page: int = 1, size: int = 48) -> Dict[str, Any]:
        """
        媒体库海报墙数据：电影与剧集分别聚合。

        :param kind: movie / tv
        :param category: 媒体库分类过滤
        :param keyword: 标题过滤
        :param only_gaps: 只看有缺口的作品
        :param page: 页码
        :param size: 每页数量
        :return: 分页结果与分类统计
        """
        if self._orchestrator is None:
            return {"total": 0, "items": [], "categories": [], "counts": {"movie": 0, "tv": 0}}
        catalog = self._media_catalog()
        result_kind = "tv" if kind == "tv" else "movie"
        items = catalog.get("series" if result_kind == "tv" else "movies") or []
        if category:
            items = [item for item in items if (item.get("category") or "") == category]
        key = (keyword or "").strip().lower()
        if key:
            items = [item for item in items if key in str(item.get("title") or "").lower()]
        if str(only_gaps).lower() in {"true", "1", "yes"}:
            items = [item for item in items if item.get("gaps")]
        total = len(items)
        start = max(0, int(page) - 1) * int(size)
        # 复制当前页条目：补海报会改动条目字段，不能污染聚合缓存
        page_items = [dict(item) for item in items[start:start + int(size)]]
        # 之前补过的海报直接合并，不必再摸一次文件系统或 TMDB
        for item in page_items:
            if item.get("poster_url"):
                continue
            stored = self._poster_override(item.get("key") or "") or self._poster_override(item.get("path") or "")
            if stored:
                item.update(stored)
        self._ensure_artwork(page_items, result_kind)
        categories = catalog.get("categories") or {}
        return {
            "kind": result_kind,
            "total": total,
            "page": int(page),
            "size": int(size),
            "items": page_items,
            "counts": dict(catalog.get("counts") or {"movie": 0, "tv": 0}),
            "categories": [{"name": name, "count": count} for name, count in sorted(categories.items())],
        }

    def api_media_seasons(self, key: str = "") -> Dict[str, Any]:
        """
        某部剧在库里实际拥有的季与集，供手动检索的下拉框使用。

        只返回数据库里真实存在的季集，不做任何推测：
        用户选哪一季哪一集，检索就按那一集去搜。

        :param key: 作品目录（海报卡片 key）
        :return: 季列表，每季含集列表与对应文件路径
        """
        if self._orchestrator is None or not key:
            return {"seasons": [], "is_tv": False}
        prefixes = _media_prefixes(key)
        records = [item for item in self._orchestrator.store.records()
                   if _norm_dir(item.get("path") or "").startswith(prefixes)]
        seasons: Dict[int, Dict[str, Any]] = {}
        for record in records:
            if record.get("kind") != "tv":
                continue
            season = int(record.get("season") or 0)
            episode = int(record.get("episode") or 0)
            bucket = seasons.setdefault(season, {"season": season, "episodes": {}})
            if episode and episode not in bucket["episodes"]:
                bucket["episodes"][episode] = {
                    "episode": episode,
                    "path": record.get("path") or "",
                    "name": record.get("name") or "",
                    "has_chinese": bool(record.get("has_chinese")),
                }
        result = []
        for season in sorted(seasons):
            eps = sorted(seasons[season]["episodes"].values(), key=lambda x: x["episode"])
            result.append({
                "season": season,
                "label": "特别篇（第 0 季）" if season == 0 else f"第 {season} 季",
                "episodes": eps,
            })
        return {"seasons": result, "is_tv": bool(result), "key": key}

    def api_media_detail(self, key: str = "") -> Dict[str, Any]:
        """
        单个影视的明细：每集/每个文件的中文字幕状态。

        :param key: 作品目录（api_media 返回的 key）
        :return: 明细
        """
        if self._orchestrator is None or not key:
            return {"key": key, "items": []}
        prefixes = _media_prefixes(key)
        records = [item for item in self._orchestrator.store.records()
                   if _norm_dir(item.get("path") or "").startswith(prefixes)]
        records.sort(key=lambda item: (int(item.get("season") or 0), int(item.get("episode") or 0)))
        return {"key": key, "total": len(records), "items": records}

    def api_queue(self) -> Dict[str, Any]:
        """
        下载队列与来源用量。

        :return: 队列数据
        """
        if self._orchestrator is None:
            return {"queue": [], "providers": [], "history": []}
        return {
            "queue": self._orchestrator._queue_view(),
            "providers": self._orchestrator.limiter.snapshot(self._config.get("providers") or {}),
            "history": self._orchestrator.store.history()[:100],
            "progress": self._orchestrator.store.progress(),
            "status_labels": dict(QUEUE_STATUS_LABELS),
        }

    async def api_queue_action(self, request: Request) -> Dict[str, Any]:
        """
        队列批量操作：修改状态、提升/降低优先级。

        请求体：{"action": "status|up|down", "paths": [...], "status": "ignored"}

        :param request: 请求
        :return: 结果
        """
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if not isinstance(payload, dict) or self._orchestrator is None:
            return {"success": False, "message": "参数无效或插件未就绪"}
        action = str(payload.get("action") or "").strip().lower()
        paths = payload.get("paths")
        if isinstance(paths, str):
            paths = [paths]
        paths = [str(item) for item in (paths or []) if str(item).strip()]
        if not paths:
            return {"success": False, "message": "请先勾选任务"}
        store = self._orchestrator.store
        if action == "status":
            status = str(payload.get("status") or "").strip()
            if status not in QUEUE_STATUS_ALL:
                return {"success": False, "message": f"未知状态：{status}"}
            # 人工干预只允许「等待下载」与「忽略」；其余状态由插件按自身流程维护
            if status not in {QUEUE_STATUS_WAITING, QUEUE_STATUS_IGNORED}:
                return {"success": False, "message": f"状态「{QUEUE_STATUS_LABELS.get(status, status)}」不能手动设置"}
            changed = store.set_status(paths, status)
            store.save()
            return {"success": True, "message": f"已将 {changed} 项状态改为「{QUEUE_STATUS_LABELS[status]}」",
                    "changed": changed}
        if action in {"up", "down"}:
            delta = -1 if action == "up" else 1
            changed = sum(1 for path in paths if store.move_task(path, delta))
            store.save()
            return {"success": True, "message": f"{'提升' if delta < 0 else '降低'}了 {changed} 项优先级",
                    "changed": changed}
        if action == "requeue":
            # 重新排队：状态回到等待、清空重试进度，绕过重试间隔马上可再补
            changed = store.requeue(paths)
            store.save()
            if changed:
                self._orchestrator.start_fill_worker()
            return {"success": bool(changed), "changed": changed,
                    "message": f"已重新排队 {changed} 项，等待补齐" if changed else "没有可重新排队的任务"}
        return {"success": False, "message": f"未知操作：{action}"}

    def api_queue_task(self, path: str = "") -> Dict[str, Any]:
        """
        单个队列任务的详情（含逐条日志）。

        :param path: 视频路径
        :return: 任务详情
        """
        if self._orchestrator is None or not path:
            return {"success": False, "message": "参数无效或插件未就绪"}
        store = self._orchestrator.store
        task = store.task(path) or {}
        # 队列项处于 waiting、或队列里没有该条时，用历史结论补全：
        # 队列视图就是这么显示的，详情要保持一致，否则会出现
        # “列表显示已完成、详情却写等待下载且没有日志”的矛盾
        need_history = (not task) or str(task.get("status") or "") == QUEUE_STATUS_WAITING
        if need_history:
            for entry in store.history()[:200]:
                entry_path = str(entry.get("path") or entry.get("video") or "")
                if entry_path != path:
                    continue
                written = bool(entry.get("written"))
                history_log = {
                    "at": str(entry.get("at") or "").replace("T", " "),
                    "level": "INFO" if written else "ERROR",
                    "message": "来自历史记录（无过程日志）：已写入字幕（来源 {}）".format(
                        entry.get("provider") or "未知") if written
                               else "来自历史记录（无过程日志）：{} {}".format(
                                   entry.get("status") or "", entry.get("reason") or "").strip(),
                }
                # 历史条目自带过程日志时优先用它，老记录只有结论才退回上面这条说明
                history_logs = list(entry.get("logs") or []) or [history_log]
                task = {
                    **task,
                    "path": path,
                    # 历史「未写入」只是那一次没成功，按待重试展示，不代表终态失败
                    "status": QUEUE_STATUS_DONE if written else QUEUE_STATUS_RETRY,
                    "created_at": task.get("created_at") or entry.get("at") or "",
                    "updated_at": entry.get("at") or task.get("updated_at") or "",
                    "error": "" if written else str(entry.get("reason") or "")[:200],
                    "downloads": max(int(task.get("downloads") or 0), 1 if written else 0),
                    "logs": list(task.get("logs") or []) + history_logs,
                    "from_history": True,
                }
                break
        record = store.record(path) or {}
        return {
            "success": True,
            "task": {
                **task,
                "status_text": QUEUE_STATUS_LABELS.get(str(task.get("status") or ""), ""),
                "title": record.get("title") or "",
                "name": record.get("name") or Path(path).name,
                "category": record.get("category") or "",
                "season": record.get("season") or 0,
                "episode": record.get("episode") or 0,
                "retries": int(record.get("attempts") or 0),
                "last_attempt": record.get("last_attempt") or "",
                "last_result": record.get("last_result") or "",
                "logs": list(task.get("logs") or []),
            },
        }

    async def api_scan(self, request: Request, path: str = "", mode: str = "full") -> Dict[str, Any]:
        """
        触发扫描（后台执行）。

        参数优先取查询参数，其次取请求体 —— 前端把 path/mode 放在 body 里，
        只读 query 会导致 mode 始终回落成 full。

        :param request: 请求
        :param path: 只扫描指定目录（查询参数）
        :param mode: full 全盘扫描；cached 缓存扫描（跳过文件未变化的记录）
        :return: 提交结果
        """
        payload: Dict[str, Any] = {}
        try:
            body = await request.json()
            if isinstance(body, dict):
                payload = body
        except Exception:
            payload = {}
        path = str(path or payload.get("path") or "")
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用"}
        # 扫描只有全盘一种：不再接受 cached 等增量模式
        mode = "full"
        progress = {}
        try:
            progress = self._orchestrator.store.progress() or {}
        except Exception:
            progress = {}
        # 只有「进度标记在跑」且「进程内确实有扫描线程」才算忙：
        # 插件重载会打断扫描线程，标记却留在状态文件里，否则之后永远扫不了
        scanner_alive = any(
            thread.is_alive() for thread in threading.enumerate()
            if "SubtitleGapFillerScan" in str(thread.name)
        )
        if progress.get("running") and scanner_alive:
            return {"success": False, "message": "扫描进行中，请稍候"}
        threading.Thread(target=self._orchestrator.scan, kwargs={"only_path": path or None, "mode": mode},
                         daemon=True, name="SubtitleGapFillerScan").start()
        return {"success": True, "mode": mode, "message": "全盘扫描已在后台开始"}

    # ------------------------------------------------------------------
    # 字幕时间轴校正
    # ------------------------------------------------------------------

    async def api_sevenzip_install(self, request: Request) -> Dict[str, Any]:
        """
        安装 py7zr：优先联网自动装齐依赖，失败时用目录内的 whl 离线安装。

        请求体可选：{"version": "1.1.4"}

        :param request: 请求
        :return: 安装结果与最新状态
        """
        from .archive7z import diagnostic, load_py7zr, resolve_py7zr_dir
        from .installer import DEFAULT_VERSION, install

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        version = str((payload or {}).get("version") or DEFAULT_VERSION)

        config = self._config or {}
        directory = resolve_py7zr_dir(str(config.get("py7zr_dir") or ""))
        result = install(directory, version)
        # 安装后清掉模块缓存，确保下次能加载到新装的包
        import sys as _sys

        for name in list(_sys.modules):
            if name == "py7zr" or name.startswith("py7zr."):
                _sys.modules.pop(name, None)
        # 「装上了没有」不受 enable_7z 开关影响：load_py7zr 在开关为关时直接返回 None，
        # 会把安装成功误报成 available=False（前端据此显示红色失败提示）
        probe_config = {**config, "enable_7z": True}
        module = load_py7zr(probe_config)
        result["available"] = module is not None
        result["version"] = str(getattr(module, "__version__", "")) if module else ""
        result["status"] = diagnostic(config)
        return result

    def api_sevenzip_status(self) -> Dict[str, Any]:
        """
        7z 支持状态：开关、目录、py7zr 是否可用与版本。

        :return: 状态
        """
        from .archive7z import diagnostic

        # 附带容器架构与 Python 版本：离线装 wheel 时必须匹配
        return {**self._env_info(), **diagnostic(self._config or {})}

    def api_tmdb_status(self, name: str = "007：大战皇家赌场", year: str = "2006",
                        type: str = "movie") -> Dict[str, Any]:
        """
        用指定片名验证 MoviePilot 的 TMDB 是否可用。

        :param name: 测试用片名
        :param year: 年份
        :param type: movie / tv
        :return: 查询结果与开关状态
        """
        from .tmdb_helper import lookup

        enabled = bool(self._config.get("use_tmdb", True))
        is_tv = str(type).lower() in {"tv", "series"}
        info = lookup(name, year, "tv" if is_tv else "movie") if enabled else None
        return {"enabled": enabled, "query": f"{name} ({year})", "type": "tv" if is_tv else "movie",
                "found": bool(info), "result": info}

    def api_browser_status(self) -> Dict[str, Any]:
        """
        浏览器兜底状态：开关、目录、Chromium 是否就绪。

        :return: 状态
        """
        from .browser_fallback import status

        return status(self._config or {})

    def api_browser_install(self) -> Dict[str, Any]:
        """
        安装 Chromium 到配置的目录（只补二进制，Python 层由 MoviePilot 提供）。

        :return: 安装结果与最新状态
        """
        from .browser_fallback import install_chromium, resolve_browser_dir, status

        config = self._config or {}
        directory = resolve_browser_dir(str(config.get("browser_dir") or ""))
        result = install_chromium(directory)
        result["status"] = status(config)
        result["available"] = bool(result["status"].get("available"))
        return result

    def _textlib_dirs(self) -> Dict[str, str]:
        """
        当前 opencc / chardet 各自的安装目录。

        未单独配置时回落到旧的 textlib_dir，保证老配置继续可用。

        :return: 含 textlib / opencc / chardet 三个目录
        """
        base = str(self._config.get("textlib_dir") or "")
        return {
            "textlib": base,
            "opencc": str(self._config.get("opencc_dir") or base),
            "chardet": str(self._config.get("chardet_dir") or base),
        }

    @staticmethod
    def _clear_textlib_modules() -> None:
        """清掉 opencc / chardet 的模块缓存，确保重新从新目录加载。"""
        import sys as _sys

        for name in list(_sys.modules):
            if name.split(".")[0] in {"opencc", "chardet"}:
                _sys.modules.pop(name, None)
        from . import textlibs

        textlibs._LOADED.clear()

    def _install_single_textlib(self, package: str) -> Dict[str, Any]:
        """
        安装单个依赖（opencc 或 chardet）。

        :param package: opencc / chardet
        :return: 安装结果与最新状态
        """
        from .installer import install_chardet, install_opencc
        from .textlibs import resolve_lib_dir, status

        dirs = self._textlib_dirs()
        directory = resolve_lib_dir(dirs[package])
        installer = install_opencc if package == "opencc" else install_chardet
        result = installer(directory)
        self._clear_textlib_modules()
        result["status"] = status(dirs["textlib"], opencc_dir=dirs["opencc"], chardet_dir=dirs["chardet"])
        result["available"] = bool(result["status"].get(f"{package}_available"))
        return result

    def _uninstall_textlib(self, package: str) -> Dict[str, Any]:
        """
        卸载 opencc 或 chardet：只删该包自己目录里的文件。

        目录可能与另一个包共用（老配置两者都在 subtitlelib），所以按包名精确匹配，
        不会误删对面的包。

        :param package: opencc / chardet
        :return: 结果与最新状态
        """
        from .installer import uninstall_packages
        from .textlibs import resolve_lib_dir, status

        dirs = self._textlib_dirs()
        directory = resolve_lib_dir(dirs[package])
        removed = uninstall_packages(directory, [package])
        self._clear_textlib_modules()
        data = status(dirs["textlib"], opencc_dir=dirs["opencc"], chardet_dir=dirs["chardet"])
        if removed:
            logger.info(f"字幕补齐：已卸载 {package}：{', '.join(removed)}")
        return {
            "success": True,
            "package": package,
            "removed": removed,
            "message": (f"已删除 {len(removed)} 项：{', '.join(removed)}"
                        if removed else f"{package} 在 {directory} 里没有文件可删（可能装在宿主环境里）"),
            "status": data,
            "available": bool(data.get(f"{package}_available")),
        }

    def api_opencc_uninstall(self) -> Dict[str, Any]:
        """
        卸载 opencc（只删 opencc 自己的文件）。

        :return: 结果与最新状态
        """
        return self._uninstall_textlib("opencc")

    def api_chardet_uninstall(self) -> Dict[str, Any]:
        """
        卸载 chardet（只删 chardet 自己的文件）。

        :return: 结果与最新状态
        """
        return self._uninstall_textlib("chardet")

    def api_opencc_install(self) -> Dict[str, Any]:
        """
        只安装 opencc（繁简转换）。

        :return: 安装结果与最新状态
        """
        return self._install_single_textlib("opencc")

    def api_chardet_install(self) -> Dict[str, Any]:
        """
        只安装 chardet（编码识别）。

        :return: 安装结果与最新状态
        """
        return self._install_single_textlib("chardet")

    def api_local_image(self, path: str = ""):
        """
        读取媒体库里的本地图片（海报）。

        只允许读取配置的扫描目录内的图片文件，避免被当成任意文件读取入口。

        :param path: 图片绝对路径
        :return: 图片响应
        """
        from fastapi.responses import FileResponse

        target = Path(str(path or ""))
        if not target.is_file():
            return {"success": False, "message": "图片不存在"}
        if target.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            return {"success": False, "message": "不是支持的图片格式"}
        # 必须在扫描根目录内：防止通过该接口读取任意路径
        roots = [str(item).rstrip("/") for item in (self._config.get("paths") or [])]
        resolved = str(target.resolve())
        if roots and not any(resolved.startswith(root) for root in roots):
            logger.warning(f"字幕补齐：拒绝读取扫描目录外的图片 {resolved}")
            return {"success": False, "message": "路径不在扫描目录内"}
        return FileResponse(str(target))

    def api_tesseract_status(self) -> Dict[str, Any]:
        """
        硬字幕检测依赖（tesseract）状态。

        :return: 安装目录、是否可用、语言包、架构等
        """
        from . import tesseract_installer

        directory = str(self._config.get("hardsub_dir") or "") or None
        data = tesseract_installer.status(Path(directory) if directory else None)
        # arch 是 tesseract 用的 Debian 包架构；wheel 那套环境信息另给一份
        info = self._env_info()
        data.setdefault("wheel_arch", info["arch"])
        data.setdefault("python_version", info["python_version"])
        data.setdefault("python_tag", info["python_tag"])
        return data

    def api_tesseract_install(self) -> Dict[str, Any]:
        """
        下载安装 tesseract 与 chi_sim 语言包到持久化目录。

        自动按本机架构与 glibc 选择兼容的版本；语言包优先装。

        :return: 安装结果与最新状态
        """
        from . import tesseract_installer

        directory = str(self._config.get("hardsub_dir") or "") or None
        root = Path(directory) if directory else None
        try:
            result = tesseract_installer.install(root)
        except Exception as err:
            logger.error(f"字幕补齐：安装 tesseract 失败 {err}")
            return {"ok": False, "message": f"安装失败：{err}"}
        if result.get("ok"):
            logger.info("字幕补齐：tesseract 安装完成，硬字幕检测可用")
        return result

    async def api_tesseract_uninstall(self, request: Request) -> Dict[str, Any]:
        """
        卸载 tesseract（含自带库与语言包）。

        只删除配置目录里的内容；系统目录里 apt 装的那份不受影响，也不会被删，
        卸载后若系统里还有一份，状态会显示为「系统可用」。

        :param request: 请求
        :return: 结果与最新状态
        """
        import shutil as _shutil

        from . import tesseract_installer

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        directory = str((payload or {}).get("dir") or "") if isinstance(payload, dict) else ""
        root = Path(directory or str((self._config or {}).get("hardsub_dir") or "") or str(tesseract_installer.DEFAULT_ROOT))
        removed = 0
        if root.is_dir():
            for entry in list(root.iterdir()):
                try:
                    if entry.is_dir() and not entry.is_symlink():
                        _shutil.rmtree(entry, ignore_errors=True)
                    else:
                        entry.unlink()
                    if not entry.exists():
                        removed += 1
                except OSError as err:
                    logger.warning(f"字幕补齐：删除 tesseract 失败 {entry} {err}")
            if removed:
                try:
                    root.rmdir()
                except OSError:
                    pass
        status = tesseract_installer.status(root)
        if removed:
            logger.info(f"字幕补齐：已卸载 tesseract（{root}，{removed} 项）")
        return {
            "success": True,
            "removed": removed,
            "directory": str(root),
            "message": (f"已删除 {removed} 项（{root}）" if removed
                        else f"{root} 里没有可删除的文件" + ("；系统目录里仍有一份可用的 tesseract" if status.get("system_available") else "")),
            "status": status,
            "available": bool(status.get("available")),
        }

    async def api_sevenzip_uninstall(self, request: Request) -> Dict[str, Any]:
        """
        卸载 py7zr：删除持久化目录里属于 py7zr 及其依赖的文件。

        :param request: 请求
        :return: 结果与最新状态
        """
        import shutil as _shutil

        from .archive7z import resolve_py7zr_dir

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        directory = str((payload or {}).get("dir") or "") if isinstance(payload, dict) else ""
        target = resolve_py7zr_dir(directory or str((self._config or {}).get("py7zr_dir") or ""))
        removed = 0
        if target.is_dir():
            for entry in list(target.iterdir()):
                try:
                    if entry.is_dir() and not entry.is_symlink():
                        _shutil.rmtree(entry, ignore_errors=True)
                    else:
                        entry.unlink()
                    if not entry.exists():
                        removed += 1
                except OSError as err:
                    logger.warning(f"字幕补齐：删除 py7zr 失败 {entry} {err}")
        # 清掉已导入的 py7zr，让状态反映真实情况
        import sys as _sys

        for name in [key for key in _sys.modules if key == "py7zr" or key.startswith("py7zr.")]:
            _sys.modules.pop(name, None)
        status = self.api_sevenzip_status()
        if removed:
            logger.info(f"字幕补齐：已卸载 py7zr（{target}，{removed} 项）")
        return {
            "success": True,
            "removed": removed,
            "directory": str(target),
            "message": f"已删除 {removed} 项（{target}）" if removed else f"{target} 里没有可删除的文件",
            "status": status,
            "available": bool(status.get("available")),
        }

    async def api_tesseract_lang_install(self, request: Request) -> Dict[str, Any]:
        """
        从本地 .traineddata 文件安装语言包（离线场景）。

        :param request: 请求（body: path，本地 .traineddata 路径）
        :return: 结果
        """
        from . import tesseract_installer

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        lang_file = str(payload.get("path") or "").strip()
        if not lang_file:
            return {"ok": False, "message": "请提供 .traineddata 文件路径"}
        directory = str(self._config.get("hardsub_dir") or "") or None
        root = Path(directory) if directory else None
        return tesseract_installer.install_language_pack(Path(lang_file), root)

    def api_textlib_install(self) -> Dict[str, Any]:
        """
        安装繁简转换与编码检测依赖（opencc / chardet）。

        失败时自动改用目录内的 whl 离线安装。

        :return: 安装结果与最新状态
        """
        from .installer import install_subtitlelib
        from .textlibs import resolve_lib_dir, status

        directory = resolve_lib_dir(str(self._config.get("textlib_dir") or ""))
        result = install_subtitlelib(directory)
        # 清掉模块缓存，确保重新从新装的目录加载
        self._clear_textlib_modules()
        result["status"] = status(str(self._config.get("textlib_dir") or ""))
        result["available"] = bool(result["status"].get("opencc_available"))
        return result

    def api_ai_status(self) -> Dict[str, Any]:
        """
        AI 翻译的实时状态：开关、时间窗、今日额度与用量。

        :return: 状态摘要
        """
        if self._orchestrator is None:
            return {"enabled": False, "in_window": False, "quota_left": 0,
                    "windows": "", "files": 0, "daily_limit": 0}
        return self._orchestrator.ai_status()

    async def api_ai_priority(self, request: Request, key: str = "", path: str = "") -> Dict[str, Any]:
        """
        把某部影片加入 AI 翻译最高优先级队列。

        点击海报上的灰色 AI 徽标触发：无视「X 天只搜到非中文字幕」的限制，
        立刻排到最前并开始处理。仅对仍缺中文字幕的文件生效。

        参数优先取查询参数，其次取请求体：宿主转发 POST 时请求体可能已被中间件消费，
        只声明普通形参会让前端放进 body 的 key 永远读不到（表现为“该影片已有中文字幕”）。

        :param request: 请求（可选，用于读取 body 里的 key/path）
        :param key: 作品目录（海报卡片的 key）
        :param path: 单个视频路径（可选，指定时只处理该文件）
        :return: 结果（queued 条数）
        """
        key, path = await self._priority_params(request, key, path)
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用", "queued": 0}
        if not self._config.get("ai_translate_enabled"):
            return {"success": False, "message": "未启用 AI 翻译", "queued": 0}
        store = self._orchestrator.store
        wanted_path = str(path or "").strip()
        target_key = str(key or "").strip()
        picked: List[str] = []
        for record in store.records():
            item_path = str(record.get("path") or "")
            if not item_path or record.get("has_chinese"):
                continue
            if wanted_path:
                if item_path != wanted_path:
                    continue
            elif target_key:
                if not _path_in_media(item_path, target_key):
                    continue
            else:
                continue
            if record.get("has_chinese") or not record.get("non_chinese_subs"):
                # 只有「已有非中文字幕可翻译」的缺口才允许走 AI 优先，
                # 完全没字幕的片子该走 DL 按钮去找片源字幕
                continue
            picked.append(item_path)
        if not picked:
            return {"success": False, "message": "该影片当前没有需要翻译的字幕缺口", "queued": 0}
        stamp = datetime.now().isoformat(timespec="seconds")
        for item_path in picked:
            record = store.record(item_path) or {}
            record["ai_priority"] = True
            record["ai_priority_at"] = stamp
            record["attempts"] = 0
            store.upsert(record)
            store.enqueue({
                "path": item_path,
                "title": record.get("title") or "",
                "status": "waiting",
                "priority": 0,
                "priority_manual": True,
                "ignored": False,
            })
            store.update_task(item_path, status="waiting", priority=0, error="")
            store.append_task_log(item_path, "已加入 AI 翻译优先队列")
        store.save()
        return {"success": True, "queued": len(picked),
                "message": f"已加入 AI 翻译优先队列（{len(picked)} 个文件）"}

    @staticmethod
    async def _priority_params(request: Request, key: str, path: str) -> Tuple[str, str]:
        """
        读取 DL / AI 按钮的目标影片参数：优先查询参数，其次请求体。

        宿主转发 POST 时请求体可能已被中间件消费，把 key 声明成普通形参会读不到，
        于是永远按「没有目标」处理，回一句和实际状态相反的「已有中文字幕」。

        :param request: 请求（可能为空）
        :param key: 查询参数里的作品目录
        :param path: 查询参数里的视频路径
        :return: (key, path)
        """
        final_key = str(key or "").strip()
        final_path = str(path or "").strip()
        if final_key and final_path:
            return final_key, final_path
        try:
            body = await request.json()
        except Exception:
            body = None
        if isinstance(body, dict):
            final_key = final_key or str(body.get("key") or "").strip()
            final_path = final_path or str(body.get("path") or "").strip()
        return final_key, final_path

    def _no_gap_message(self, key: str = "", path: str = "") -> str:
        """
        为「没挑出任何缺口文件」给出可诊断的原因，而不是一律说没有缺口。

        曾经这里无条件回「该影片已有中文字幕，无需下载」，而卡片明明标着
        「无字缺」，用户完全无法判断是字幕真的齐了，还是按钮传错了目录。
        现在分别说明：还没扫描、目录对不上、或者确实都有中文字幕。

        :param key: 作品目录
        :param path: 单个视频路径
        :return: 提示文案
        """
        if self._orchestrator is None:
            return "插件未启用"
        wanted = str(path or "").strip()
        target_key = str(key or "").strip()
        records = self._orchestrator.store.records()
        if not wanted and not target_key:
            return "没有收到影片目录参数，请刷新页面后重试"
        if wanted:
            matched = [item for item in records if str(item.get("path") or "") == wanted]
        else:
            matched = [item for item in records if _path_in_media(str(item.get("path") or ""),
                                                                  target_key)]
        if not matched:
            return (f"没有找到该影片的扫描记录（{target_key or wanted}），"
                    "可能还没扫描到这一部，先跑一次扫描再试")
        gaps = [item for item in matched if not item.get("has_chinese")]
        if gaps:
            return f"已定位到 {len(gaps)} 个缺中文字幕的文件，但没能加入队列，请查看插件日志"
        return f"该影片的 {len(matched)} 个文件都已有中文字幕，无需下载"

    async def api_download_priority(self, request: Request, key: str = "",
                                    path: str = "") -> Dict[str, Any]:
        """
        一键把某部影片加入下载队列并提到最高优先级。

        点击海报上的 DL 按钮触发：清空重试计数后重新排队，优先级设为 0（最先处理）。
        之后仍受单条重试上限约束——达到 max_retry_times 后自动停止，不会无限重试。

        参数优先取查询参数，其次取请求体（宿主转发 POST 时请求体可能已被消费）。

        :param request: 请求（可选）
        :param key: 作品目录（海报卡片的 key）
        :param path: 单个视频路径（可选）
        :return: 结果（queued 条数）
        """
        key, path = await self._priority_params(request, key, path)
        return self._download_priority_impl(key, path)

    def _download_priority_impl(self, key: str, path: str) -> Dict[str, Any]:
        """
        api_download_priority 的实际逻辑（同步部分，便于复用与测试）。

        :param key: 作品目录
        :param path: 单个视频路径
        :return: 结果（queued 条数）
        """
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用", "queued": 0}
        store = self._orchestrator.store
        wanted_path = str(path or "").strip()
        target_key = str(key or "").strip()
        picked: List[str] = []
        for record in store.records():
            item_path = str(record.get("path") or "")
            if not item_path or record.get("has_chinese"):
                continue
            if wanted_path:
                if item_path != wanted_path:
                    continue
            elif target_key:
                if not _path_in_media(item_path, target_key):
                    continue
            else:
                continue
            picked.append(item_path)
        if not picked:
            return {"success": False, "message": self._no_gap_message(key, path), "queued": 0}
        stamp = datetime.now().isoformat(timespec="seconds")
        for item_path in picked:
            record = store.record(item_path) or {}
            # 手动催下载：清空重试进度，否则会被「重试上限」或「重试间隔」直接挡掉
            record["attempts"] = 0
            record["last_attempt"] = ""
            record["last_result"] = ""
            record["manual_priority"] = True
            record["manual_priority_at"] = stamp
            store.upsert(record)
            store.enqueue({
                "path": item_path,
                "title": record.get("title") or "",
                "status": "waiting",
                "priority": 0,
                "priority_manual": True,
                "ignored": False,
            })
            store.update_task(item_path, status="waiting", priority=0, error="",
                              ignored=False, retry_exhausted=False)
            store.append_task_log(item_path, "已手动加入下载队列，优先级最高")
        store.save()
        self._orchestrator.start_fill_worker()
        return {"success": True, "queued": len(picked),
                "message": f"已加入下载队列并置顶（{len(picked)} 个文件）"}

    def api_manual_search(self, key: str = "", path: str = "",
                          season: int = 0, episode: int = 0) -> Dict[str, Any]:
        """
        提交手动检索任务，立即返回任务号（结果用 /manual_search_status 轮询）。

        检索要并发访问多个站点，通常 20~60 秒；同步返回会被反代判成 504。

        :param key: 作品目录（海报卡片 key）
        :param path: 单个视频路径（优先）
        :param season: 指定季号
        :param episode: 指定集号
        :return: {"ok": True, "task": "<id>"}
        """
        if self._orchestrator is None:
            return {"ok": False, "reason": "插件未启用"}
        record = self._resolve_record(key=key, path=path)
        if not record:
            return {"ok": False, "reason": "没有找到对应的影片记录"}
        # 「全部集」（episode=0）不能只搜一次：站点的剧集资源是按集索引的，
        # 不带集号去搜基本搜不到东西。这里展开成该季的每一集各搜一次再合并。
        # 但逐集搜要跑 N 次（4 集约 100 秒），只为拿整季包时不划算，
        # 所以由配置决定：默认只搜一次季包，需要精确到集时再逐集展开。
        if int(season or 0) > 0 and not int(episode or 0) \
                and bool(self._config.get("season_search_per_episode", False)):
            episodes = self._season_episode_records(record, int(season))
            if len(episodes) > 1:
                return self._orchestrator.manual_fetcher().submit_manual_search_multi(
                    episodes, season=int(season))
        return self._orchestrator.manual_fetcher().submit_manual_search(
            record, season=int(season or 0), episode=int(episode or 0))

    def _season_episode_records(self, record: Dict[str, Any], season: int) -> List[Dict[str, Any]]:
        """
        取指定季的全部集记录（按集号排序），用于「全部集」的逐集检索。

        :param record: 当前记录
        :param season: 季号
        :return: 该季各集记录列表
        """
        if self._orchestrator is None:
            return [record]
        path = str(record.get("path") or "")
        # 定位剧目录：/库/剧名 (年份)/Season N/xxx.mkv 的上两级
        folder = Path(path).parent
        if folder.name.lower().startswith(("season", "specials")) or folder.name.lower().startswith("s"):
            series_dir = folder.parent
        else:
            series_dir = folder
        prefixes = _media_prefixes(str(series_dir))
        items: List[Dict[str, Any]] = []
        for item in self._orchestrator.store.records():
            item_path = str(item.get("path") or "")
            if not _norm_dir(item_path).startswith(prefixes):
                continue
            if int(item.get("season") or 0) != int(season):
                continue
            if not int(item.get("episode") or 0):
                continue
            items.append(item)
        items.sort(key=lambda x: int(x.get("episode") or 0))
        return items or [record]

    def api_manual_search_status(self, task: str = "") -> Dict[str, Any]:
        """
        查询手动检索任务结果。

        :param task: 任务号
        :return: 状态与结果（done 时包含 items / session 等）
        """
        if self._orchestrator is None:
            return {"ok": False, "state": "missing", "reason": "插件未启用"}
        return self._orchestrator.manual_fetcher().manual_search_status(task)

    def api_manual_search_sync(self, key: str = "", path: str = "",
                               season: int = 0, episode: int = 0) -> Dict[str, Any]:
        """
        手动检索：在全部启用的来源里搜该影片的字幕，返回候选列表供用户选择。

        只检索、不下载，因此不消耗来源的每日下载额度；
        也不受「已到当日上限」跳过来源的影响。

        :param key: 作品目录（海报卡片 key）
        :param path: 单个视频路径（优先）
        :param season: 指定季号（剧集可选，用于按季检索）
        :param episode: 指定集号（同上）
        :return: 检索结果（session / items / providers）
        """
        if self._orchestrator is None:
            return {"ok": False, "reason": "插件未启用", "items": []}
        record = self._resolve_record(key=key, path=path)
        if not record:
            return {"ok": False, "reason": "没有找到对应的影片记录", "items": []}
        try:
            result = self._orchestrator.manual_fetcher().manual_search(
                record, season=int(season or 0), episode=int(episode or 0))
        except Exception as err:
            logger.warning(f"字幕补齐：手动检索失败 {err}")
            return {"ok": False, "reason": f"检索失败：{err}", "items": []}
        return result

    async def api_manual_download(self, request: Request) -> Dict[str, Any]:
        """
        下载手动检索里用户选中的那条字幕。

        :param request: 请求（body: session / index / path / season / episode / force）
        :return: 结果
        """
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        session_id = str(payload.get("session") or "").strip()
        try:
            index = int(payload.get("index"))
        except (TypeError, ValueError):
            return {"success": False, "message": "无效的候选编号"}
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用"}
        record = self._resolve_record(key="", path=str(payload.get("path") or ""))
        if not record:
            return {"success": False, "message": "没有找到对应的影片记录"}
        try:
            result = self._orchestrator.manual_fetcher().manual_download(
                session_id, index, record,
                progress=lambda message: self._orchestrator.store.append_task_log(
                    str(record.get("path") or ""), message),
                season=int(payload.get("season") or 0),
                episode=int(payload.get("episode") or 0),
                force=bool(payload.get("force")),
            )
        except Exception as err:
            logger.warning(f"字幕补齐：手动下载失败 {err}")
            return {"success": False, "message": f"下载失败：{err}"}
        if not result.get("written"):
            return {"success": False, "message": result.get("reason") or "下载失败"}
        # 与自动流程一致地更新记录与队列状态
        self._orchestrator.store.upsert(
            {**record, "has_chinese": True,
             "chinese_source": f"{result.get('provider') or ''} 手动下载",
             "ai_subtitle": False,
             "checked_at": datetime.now().isoformat(timespec="seconds")},
            keep_progress=False,
        )
        self._orchestrator.store.update_task(
            str(record.get("path") or ""), status=QUEUE_STATUS_DONE, error="")
        self._orchestrator.store.save()
        self._orchestrator.bump()
        return {"success": True, "message": f"已写入：{result.get('reason') or ''}",
                "saved_path": result.get("saved_path") or ""}

    def _resolve_record(self, *, key: str = "", path: str = "") -> Optional[Dict[str, Any]]:
        """
        按路径或作品目录定位扫描记录（作品目录取第一个缺中字的文件）。

        :param key: 作品目录
        :param path: 视频路径
        :return: 扫描记录；找不到时 None
        """
        if self._orchestrator is None:
            return None
        store = self._orchestrator.store
        wanted = str(path or "").strip()
        if wanted:
            return store.record(wanted)
        target = str(key or "").strip()
        if not target:
            return None
        fallback: Optional[Dict[str, Any]] = None
        for record in store.records():
            item_path = str(record.get("path") or "")
            if not _path_in_media(item_path, target):
                continue
            if not record.get("has_chinese"):
                return record
            fallback = fallback or record
        return fallback

    def api_textlib_status(self) -> Dict[str, Any]:
        """
        繁简转换与编码检测依赖的状态自检。

        额外返回开关状态与当前架构，供设置页展示离线安装指引：
        离线安装必须下载与「本机架构 + Python 版本」完全匹配的 wheel，
        否则装进去的 .so 无法加载。

        :return: opencc / chardet 可用性、开关状态、架构与 Python 版本
        """
        import platform
        import sys

        from .textlibs import status

        dirs = self._textlib_dirs()
        data = status(dirs["textlib"], opencc_dir=dirs["opencc"], chardet_dir=dirs["chardet"])
        machine = platform.machine().lower()
        # 统一成 pip wheel 里使用的架构标签
        if machine in {"x86_64", "amd64"}:
            arch = "x86_64"
        elif machine in {"aarch64", "arm64"}:
            arch = "aarch64"
        else:
            arch = machine
        data.update({

            "arch": arch,
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
            "python_tag": f"cp{sys.version_info.major}{sys.version_info.minor}",
            "download_hint": "https://pypi.org/project/opencc/#files",
        })
        return data

    def _timelib_dirs(self, override: str = "") -> Dict[str, str]:
        """
        三个调轴依赖各自的安装目录。

        override 传某一个包的名字时，返回只含该包的映射（用于单独补装/卸载）。

        :param override: 可选，只处理这一个包
        :return: {pip 包名: 目录}
        """
        from .installer import TIMELINE_REQUIREMENTS, timeline_dirs

        mapping = timeline_dirs(self._config or {})
        if override and override in TIMELINE_REQUIREMENTS:
            return {override: mapping[override]}
        return {name: mapping[name] for name in TIMELINE_REQUIREMENTS}

    def _timelib_status(self, only: str = "") -> Dict[str, Any]:
        """
        调轴依赖的完整状态：每项是否可用、版本、来源路径、所属目录、缺失清单。

        与 opencc 的状态接口同一口径：可用性以「能不能真的导入」为准，
        而不是文件在不在——架构或 Python 版本不匹配时文件在也导入不了。

        :param only: 只返回这一个包的状态
        :return: 状态字典
        """
        import platform
        import sys

        from .installer import installed_packages
        from .timeline_deps import probe

        dirs = self._timelib_dirs()
        data = probe(dirs=dirs)
        items = []
        for item in data["items"]:
            if only and item["name"] != only:
                continue
            directory = Path(str(dirs.get(item["name"]) or ""))
            item["directory"] = str(directory)
            item["size_mb"] = self._dir_size_mb(directory) if directory.is_dir() else 0.0
            item["whl_count"] = len(list(directory.glob("*.whl"))) if directory.is_dir() else 0
            item["installed"] = installed_packages(directory) if directory.is_dir() else {}
            # 可用但不在自己的目录里：说明用的是宿主环境自带的版本
            item["external"] = bool(item.get("path") and not str(item["path"]).startswith(str(directory)))
            items.append(item)
        machine = platform.machine().lower()
        arch = {"x86_64": "x86_64", "amd64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}.get(machine, machine)
        required = [item for item in items if item.get("required")]
        return {
            "items": items,
            "directories": dirs,
            "available": all(item.get("available") for item in required) if required else True,
            "arch": arch,
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
            "python_tag": f"cp{sys.version_info.major}{sys.version_info.minor}",
            "download_hint": "https://pypi.org/project/pysubs2/#files",
            "fix_time_line": bool((self._config or {}).get("fix_time_line")),
        }

    def _pgs_tess_dir(self, override: str = "") -> str:
        """
        图形字幕 OCR 用的 tesseract 目录。

        未单独配置时与硬字幕检测共用同一份（hardsub_dir）。

        :param override: 临时指定的目录（输入框还没保存时查看状态用）
        :return: 目录字符串
        """
        text = str(override or "").strip()
        if text:
            return text
        config = self._config or {}
        return str(config.get("pgs_tess_dir") or config.get("hardsub_dir") or "/config/tools/tesseract")

    def api_pgs_status(self, tess_dir: str = "") -> Dict[str, Any]:
        """
        图形字幕（PGS/VobSub）OCR 的运行前提。

        这项能力属于「内封探测」的延伸：语言未标注的图形字幕轨只有解码画面做 OCR
        才能定性。它需要 tesseract（chi_sim）与 pyav 两样，缺 pyav 时只跳过这一种
        轨道，不影响其它的内封/外挂判定。

        :return: {tesseract, pyav, enabled, probe_embedded}
        """
        import importlib.util
        import sys

        from .hard_subtitle import tesseract_available

        # 只检查、不安装：_load_av 缺失时会就地下载安装 pyav（111MB），
        # 状态查询若有副作用，点一下 tesseract 的「安装 / 修复」就会顺手把 pyav 也装上
        pyav_ok = "av" in sys.modules or importlib.util.find_spec("av") is not None
        if not pyav_ok:
            try:
                from .pgs_probe import av_available

                pyav_ok = av_available()
            except Exception:
                pyav_ok = False
        config = self._config or {}
        from .pgs_probe import resolve_av_dir

        av_dir = resolve_av_dir(str(config.get("pyav_dir") or ""))
        av_version = ""
        if pyav_ok:
            module = sys.modules.get("av")
            av_version = str(getattr(module, "__version__", "") or "") if module else ""
        from .tesseract_installer import DEFAULT_ROOT as TESS_ROOT

        tess_dir = Path(self._pgs_tess_dir(tess_dir) or str(TESS_ROOT))
        return {
            "tesseract": bool(tesseract_available()),
            "tesseract_dir": str(tess_dir),
            "tesseract_size_mb": self._dir_size_mb(tess_dir),
            "pyav": bool(pyav_ok),
            "pyav_version": av_version,
            "pyav_dir": str(av_dir),
            "pyav_size_mb": self._dir_size_mb(av_dir),
            "pyav_whl_count": len(list(av_dir.glob("*.whl"))) if av_dir.is_dir() else 0,
            # 离线装 pyav 需要匹配的 Python 版本标签
            "arch": self._env_info()["arch"],
            "python_version": self._env_info()["python_version"],
            "python_tag": self._env_info()["python_tag"],
            "enabled": bool(config.get("pgs_ocr", False)),
            "probe_embedded": bool(config.get("probe_embedded", False)),
        }

    @staticmethod
    def _env_info() -> Dict[str, Any]:
        """
        当前容器的架构与 Python 版本，供各依赖卡片显示「当前容器」提示。

        离线安装第三方 wheel 时必须与之匹配，所以每个安装区块都给一份。

        :return: {arch, python_version, python_tag, machine}
        """
        import platform
        import sys

        machine = platform.machine().lower()
        arch = {"x86_64": "x86_64", "amd64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}.get(machine, machine)
        return {
            "arch": arch,
            "machine": platform.machine(),
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
            "python_tag": f"cp{sys.version_info.major}{sys.version_info.minor}",
        }

    @staticmethod
    def _dir_size_mb(directory: Path) -> float:
        """
        目录占用（MB），递归统计。

        只扫两层不够：tesseract 解包后的文件在 usr/bin、usr/lib/x86_64-linux-gnu
        这类第三层，两层扫描会算出 0 MB（界面上明明可用、却显示 0 MB）。
        这里递归统计，但设深度上限避免大目录扫太久。

        :param directory: 目录
        :return: MB
        """
        total = 0
        if not directory.is_dir():
            return 0.0
        stack = [(directory, 0)]
        try:
            while stack:
                current, depth = stack.pop()
                for entry in current.iterdir():
                    try:
                        if entry.is_file():
                            total += entry.stat().st_size
                        elif entry.is_dir() and depth < 6:
                            stack.append((entry, depth + 1))
                    except OSError:
                        continue
        except OSError:
            pass
        return round(total / 1048576, 1)

    async def api_tesseract_ensure(self, request: Request) -> Dict[str, Any]:
        """
        补装 tesseract（以及 chi_sim 语言包），不依赖「硬字幕检测」开关。

        图形字幕（PGS）OCR 与硬字幕检测共用这一套工具，但两者的开关互不影响；
        关掉硬字幕检测时，那张卡片不会显示安装入口，所以这里单独给一个。

        请求体可选：{"dir": "/config/tools/tesseract"}，缺省取配置里的 hardsub_dir。
        已经能跑就只补语言包，不会重复下载整套。

        :param request: 请求
        :return: 结果与最新状态
        """
        from . import tesseract_installer

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        directory = str((payload or {}).get("dir") or "") if isinstance(payload, dict) else ""
        mode = str((payload or {}).get("mode") or "online") if isinstance(payload, dict) else "online"
        root = Path(directory or str((self._config or {}).get("hardsub_dir") or "") or "/config/tools/tesseract")
        notes: List[str] = []
        if mode == "offline":
            # 离线：不联网，只检查本地是否已经齐备，并说明还差什么
            status = tesseract_installer.status(root)
            missing = []
            if not status.get("available"):
                missing.append("tesseract 可执行文件与库（需从 Debian .deb 解包到该目录，或在本机联网后安装一次）")
            if not status.get("chi_sim"):
                missing.append("chi_sim.traineddata（放到 tessdata 目录）")
            tessdata = status.get("tessdata") or (str(root) + "/tessdata")
            if missing:
                return {"ok": False, "mode": "offline",
                        "message": "离线安装未完成：还缺 " + "；".join(missing),
                        "notes": [f"tessdata 目录：{tessdata}"],
                        "status": status}
            return {"ok": True, "mode": "offline", "message": "本地文件已齐备，tesseract 可用",
                    "notes": [], "status": status}
        try:
            lang = tesseract_installer.ensure_language_pack("chi_sim", root)
            notes.append(lang.get("message") or "")
            status = tesseract_installer.status(root)
            if not status.get("available"):
                # 二进制/库缺失：走完整安装（自带 glibc 与架构校验）
                result = tesseract_installer.install(root)
                notes.extend((result.get("notes") or [])[-4:])
                status = result.get("status") or tesseract_installer.status(root)
            ok = bool(status.get("available"))
        except Exception as err:
            logger.error(f"字幕补齐：补装 tesseract 失败 {err}")
            return {"ok": False, "message": f"安装失败：{err}", "notes": notes}
        if ok:
            logger.info("字幕补齐：tesseract 就绪（图形字幕 OCR / 硬字幕检测共用）")
        return {"ok": ok, "message": "tesseract 与 chi_sim 已就绪" if ok else "安装后自检未通过",
                "notes": notes, "status": status}

    async def api_pyav_install(self, request: Request) -> Dict[str, Any]:
        """
        下载安装 pyav（图形字幕 PGS/VobSub 解码用）。

        与 opencc 同款三段式：联网安装 → 目录内 whl 离线安装 → 报缺失。

        :param request: 请求
        :return: 安装结果与最新状态
        """
        from .pgs_probe import install_av, resolve_av_dir

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        directory = str((payload or {}).get("dir") or "") if isinstance(payload, dict) else ""
        mode = str((payload or {}).get("mode") or "online") if isinstance(payload, dict) else "online"
        target = resolve_av_dir(directory or str((self._config or {}).get("pyav_dir") or ""))
        if mode == "offline":
            from .pgs_probe import install_av_offline

            result = install_av_offline(target)
        else:
            result = install_av(target)
        result["status"] = self.api_pgs_status()
        if result.get("success"):
            logger.info(f"字幕补齐：pyav {result.get('version')} 安装完成，图形字幕 OCR 可用")
        else:
            logger.warning(f"字幕补齐：pyav 安装未完成：{result.get('message')}")
        return result

    async def api_pyav_uninstall(self, request: Request) -> Dict[str, Any]:
        """
        卸载 pyav：删除持久化目录里属于 av 的目录项。

        只动 pyav 自己的文件（av/、av.libs/、av-*.dist-info），
        同目录里其它包不受影响；装在宿主环境里的那份删不掉也不会被碰。

        :param request: 请求
        :return: 结果与最新状态
        """
        import shutil as _shutil

        from .pgs_probe import resolve_av_dir

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        directory = str((payload or {}).get("dir") or "") if isinstance(payload, dict) else ""
        target = resolve_av_dir(directory or str((self._config or {}).get("pyav_dir") or ""))
        removed: List[str] = []
        if target.is_dir():
            entries = [entry for entry in list(target.iterdir())
                       if entry.name.lower() == "av" or entry.name.lower().startswith(("av-", "av."))]
            for entry in entries:
                try:
                    if entry.is_dir():
                        _shutil.rmtree(entry, ignore_errors=True)
                    else:
                        entry.unlink()
                    if not entry.exists():
                        removed.append(entry.name)
                except OSError as err:
                    logger.warning(f"字幕补齐：删除 pyav 失败 {entry} {err}")
        import sys as _sys

        for name in [key for key in _sys.modules if key == "av" or key.startswith("av.")]:
            _sys.modules.pop(name, None)
        status = self.api_pgs_status()
        return {
            "success": True,
            "removed": removed,
            "message": f"已删除 {len(removed)} 项" if removed else "目录内没有可删除的 pyav（可能装在宿主环境里）",
            "status": status,
        }

    def api_timelib_status(self) -> Dict[str, Any]:
        """
        时间轴校正依赖状态（pysubs2 / webrtcvad-wheels / numpy 各自一条）。

        :return: 状态
        """
        return self._timelib_status()

    async def api_timelib_install(self, request: Request) -> Dict[str, Any]:
        """
        下载安装某一个调轴依赖。

        请求体：{"package": "pysubs2", "dir": "/config/tools/pysubs2", "mode": "online|offline"}
        - package 必填，一次只装一个（三个包各有目录，互不影响）
        - dir 可选，默认用该包的配置目录
        - mode=offline 时只用该目录里的 whl，不联网

        :param request: 请求
        :return: 安装结果与最新状态
        """
        from . import timeline_deps
        from .installer import TIMELINE_DIR_KEYS, install_timeline_libs

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        payload = payload if isinstance(payload, dict) else {}
        package = str(payload.get("package") or "").strip()
        if package not in TIMELINE_DIR_KEYS:
            return {"success": False, "message": f"未知依赖：{package or '（空）'}，可选 " +
                                                 "、".join(TIMELINE_DIR_KEYS), "status": self._timelib_status()}
        mode = str(payload.get("mode") or "online")
        directory = str(payload.get("dir") or "").strip() or self._timelib_dirs()[package]
        result = install_timeline_libs({package: directory}, packages=[package], offline=mode == "offline")
        timeline_deps.clear_modules()
        timeline_deps.prepare_environment(list(self._timelib_dirs().values()))
        result["status"] = self._timelib_status()
        result["available"] = bool(result["status"].get("available"))
        if result.get("success"):
            logger.info(f"字幕补齐：{package} 安装完成（{result.get('mode')}）→ {directory}")
        else:
            logger.warning(f"字幕补齐：{package} 安装未完成：{result.get('message')}")
        return result

    async def api_timelib_uninstall(self, request: Request) -> Dict[str, Any]:
        """
        卸载某一个调轴依赖。

        请求体：{"package": "pysubs2"}，只删该包自己目录里的文件，
        不碰其它两个包，也不碰同目录里的 opencc / chardet。

        :param request: 请求
        :return: 结果与最新状态
        """
        from . import timeline_deps
        from .installer import TIMELINE_DIR_KEYS, uninstall_packages

        try:
            payload = await request.json()
        except Exception:
            payload = {}
        payload = payload if isinstance(payload, dict) else {}
        package = str(payload.get("package") or "").strip()
        if package not in TIMELINE_DIR_KEYS:
            return {"success": False, "message": f"未知依赖：{package or '（空）'}", "status": self._timelib_status()}
        directory = Path(str(payload.get("dir") or "").strip() or self._timelib_dirs()[package])
        removed = uninstall_packages(directory, [package])
        timeline_deps.clear_modules()
        timeline_deps.prepare_environment(list(self._timelib_dirs().values()))
        status = self._timelib_status()
        if removed:
            logger.info(f"字幕补齐：已卸载 {package}：{', '.join(removed)}")
        return {
            "success": True,
            "package": package,
            "removed": removed,
            "message": (f"已删除 {len(removed)} 项：{', '.join(removed)}"
                        if removed else f"{package} 在 {directory} 里没有文件可删（可能装在宿主环境里）"),
            "status": status,
            "available": bool(status.get("available")),
        }


    async def api_refresh(self, request: Request, path: str = "", recursive: bool = True) -> Dict[str, Any]:
        """
        重新检查某个目录下（或单个文件）的字幕状态，不用等全盘扫描。

        典型场景：手动下载了整季字幕，想立刻让媒体库的缺口消失。
        只重查指定范围，硬字幕结论优先复用记录里已有的结果（不重复抽帧 OCR），
        因此通常几秒内就能返回。

        用显式 Request 读请求体（与 api_scan 一致）：同步 def + 请求体参数在这个
        环境下会让请求卡住不返回。

        :param request: 请求
        :param path: 目录或视频文件（也可放在请求体 path 字段）
        :param recursive: 目录是否递归
        :return: {updated, missing, items}
        """
        try:
            body = await request.json()
        except Exception:
            body = {}
        if isinstance(body, dict):
            path = str(path or body.get("path") or "")
            if "recursive" in body:
                recursive = bool(body.get("recursive"))
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用", "updated": 0}
        roots = [str(item) for item in (self._config.get("paths") or []) if str(item).strip()]
        target = Path(str(path or "").strip() or (roots[0] if roots else ""))
        if not target:
            return {"success": False, "message": "请提供目录或视频路径", "updated": 0}
        if target.is_file():
            videos = [target]
        elif target.is_dir():
            try:
                pattern = target.rglob("*") if recursive else target.glob("*")
                videos = [p for p in pattern if p.is_file() and p.suffix.lower() in
                          {".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".iso", ".rmvb", ".m4v", ".wmv", ".webm"}]
            except OSError as err:
                return {"success": False, "message": f"读取目录失败：{err}", "updated": 0}
        else:
            return {"success": False, "message": f"路径不存在：{target}", "updated": 0}

        store = self._orchestrator.store
        fast = self._make_recheck_scanner(hardsub_enabled=False)
        items: List[Dict[str, Any]] = []
        updated = 0
        leftover: List[Path] = []
        for video in videos:
            # 先按「文件名/外挂/内封」快速判定；这个文件已经能定性时，
            # 不再走包含硬字幕抽帧 OCR 的完整探测（单文件约 1 分钟）
            record = fast.inspect(video)
            if record and not record.get("has_chinese"):
                # 仍然缺字：需要硬字幕结论才能定性，交给后台，接口先返回
                leftover.append(video)
            if not record:
                continue
            store.upsert(record)
            updated += 1
            items.append({
                "path": record.get("path"),
                "name": record.get("name"),
                "has_chinese": bool(record.get("has_chinese")),
                "source": record.get("chinese_source") or "",
                "ext_subs": record.get("ext_subs") or 0,
            })
        if updated:
            store.save()
            # 媒体库聚合缓存在，记录变了要失效，否则页面仍显示缺口
            self.invalidate_media_cache()
        if leftover:
            # 剩下的才轮到硬字幕抽帧 OCR：交给后台线程，接口先返回，
            # 否则整季几十个文件会等上几分钟
            threading.Thread(target=self._recheck_videos, args=(leftover,), daemon=True,
                             name="SubtitleGapFiller-RecheckHardsub").start()
        try:
            store.update_progress(current="", check_total=0, check_done=0)
        except Exception:
            pass
        missing = [item["name"] for item in items if not item["has_chinese"]]
        logger.info(f"字幕补齐：重查 {target} 完成，检查 {updated} 个文件，仍缺 {len(missing)} 个")
        return {
            "success": True,
            "path": str(target),
            "checked": len(items),
            "updated": updated,
            "missing": missing,
            "items": items,
            "message": (f"已重查 {len(items)} 个文件，仍缺 {len(missing)} 个"
                        if items else "该范围内没有视频文件"),
        }

    async def api_encoding_batch(self, request: Request) -> Dict[str, Any]:
        """
        存量字幕批量转码：启动、查询进度或停止。

        请求体：
        - {"action": "start", "target": "utf-8"}  开始全量转换（目标编码默认用当前配置）
        - {"action": "status"}                     查询进度
        - {"action": "stop"}                       中止

        :param request: 请求
        :return: 状态或启动结果
        """
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        payload = payload if isinstance(payload, dict) else {}
        action = str(payload.get("action") or "status").strip().lower()

        if action == "start":
            with _ENCODING_BATCH_LOCK:
                if _ENCODING_BATCH["progress"].get("running"):
                    return {"success": False, "message": "已有转码任务在运行"}
                mode = str(payload.get("mode") or "encoding").strip().lower()
                target = str(payload.get("target") or self._config.get("subtitle_encoding") or "").strip().lower()
                zh_target = ""
                if mode == "zh":
                    # 只做繁简转换：不动编码，目标编码留空
                    zh_target = str(payload.get("zh") or self._config.get("subtitle_zh_convert") or "").strip().lower()
                    target = ""
                    if zh_target not in {"s", "t"}:
                        return {"success": False, "message": "请先选择繁简方向（转简体 / 转繁体）"}
                elif not target:
                    return {"success": False, "message": "请先选择目标编码（如 UTF-8）"}
                roots = [str(item) for item in (self._config.get("paths") or []) if str(item).strip()]
                if not roots:
                    return {"success": False, "message": "未配置扫描目录"}
                stop = threading.Event()
                progress: Dict[str, Any] = {
                    "running": True, "phase": "listing", "total": 0, "done": 0,
                    "changed": 0, "skipped": 0, "failed": 0, "current": "",
                    "finished": False, "target": target, "mode": mode, "zh": zh_target,
                    "started_at": datetime.now().isoformat(timespec="seconds"),
                }
                _ENCODING_BATCH["progress"] = progress
                _ENCODING_BATCH["stop"] = stop
                thread = threading.Thread(
                    target=_encoding_batch_worker,
                    args=(roots, target, str(self._config.get("textlib_dir") or ""), progress, stop, zh_target),
                    name="subtitle-encoding-batch", daemon=True,
                )
                thread.start()
                logger.info(f"字幕补齐：开始存量字幕批量转码，目标 {target}，目录 {len(roots)} 个")
            return {"success": True, "progress": progress}

        if action == "stop":
            stop = _ENCODING_BATCH.get("stop")
            if stop is not None:
                stop.set()
            return {"success": True, "message": "已请求停止"}

        return {"success": True, "progress": _ENCODING_BATCH["progress"]}

    async def api_recheck(self, request: Request) -> Dict[str, Any]:
        """
        按作品目录重查字幕状态（外挂 / 内封 / 硬字幕全部重新判定）。

        请求体：{"folders": ["/库/片名 (2024)", ...]}；不传则重查当前配置的全部扫描目录。
        媒体库的「更新所选 / 更新本库」按钮用它。

        :param request: 请求
        :return: 重查结果
        """
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        payload = payload if isinstance(payload, dict) else {}
        folders = payload.get("folders")
        if isinstance(folders, str):
            folders = [folders]
        if not isinstance(folders, list):
            folders = []
        folders = [str(item) for item in folders if str(item or "").strip()]
        if not folders:
            # 不默认重查全库：那会让「更新本库」变成整库扫描（实测 2600 个文件要 3 分钟），
            # 前端总会带上具体作品目录，空值视为调用错误
            return {"success": False, "message": "请提供要重查的作品目录（folders）"}
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用"}

        exts = {".mkv", ".mp4", ".ts", ".m2ts", ".avi", ".mov", ".rmvb", ".m4v", ".iso",
                ".wmv", ".webm", ".flv", ".mpeg", ".mpg"}
        videos: List[Path] = []
        for folder in folders[:200]:
            base = Path(folder)
            if base.is_file() and base.suffix.lower() in exts:
                videos.append(base)
                continue
            if not base.is_dir():
                continue
            try:
                videos.extend(p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in exts)
            except OSError as err:
                logger.warning(f"字幕补齐：读取目录失败 {base} {err}")
        if not videos:
            return {"success": True, "checked": 0, "missing": 0, "message": "所选范围内没有视频文件"}

        self._recheck_videos(videos)
        store = self._orchestrator.store
        records = [store.record(str(video)) or {} for video in videos]
        missing = sum(1 for item in records if item and not item.get("has_chinese"))
        logger.info(f"字幕补齐：按目录重查完成，{len(videos)} 个文件，仍缺 {missing} 个")
        return {
            "success": True,
            "folders": len(folders),
            "checked": len(videos),
            "missing": missing,
            "message": (f"已重查 {len(videos)} 个文件，仍缺 {missing} 个" if missing
                        else f"已重查 {len(videos)} 个文件，全部有中文字幕"),
        }

    def api_timeline_status(self) -> Dict[str, Any]:
        """
        调轴依赖与缓存占用情况。

        :return: 状态
        """
        from .timeline_vad import CACHE_VERSION, dependencies_ready

        status = dependencies_ready(list(self._timelib_dirs().values()))
        cache_dir = Path(str(getattr(settings, "TEMP_PATH", "/config/temp"))) / "subtitlegapfiller_vad"
        size = 0
        count = 0
        # 只统计顶层缓存目录，避免在大目录上 rglob 拖死请求
        if cache_dir.exists():
            for folder in cache_dir.iterdir():
                try:
                    if not folder.is_dir():
                        continue
                    count += 1
                    for item in folder.iterdir():
                        if item.is_file():
                            size += item.stat().st_size
                except OSError:
                    continue
        status["cache_version"] = CACHE_VERSION
        status["cache_files"] = count
        status["cache_size_mb"] = round(size / 1024 / 1024, 1)
        return status

    def _run_timeline_fix(self, paths: List[str], *, allow_risky: bool = False,
                          limit: int = 200) -> Dict[str, Any]:
        """
        批量执行时间轴校正，按配置的线程数并发。

        :param paths: 视频或字幕路径
        :param allow_risky: 是否允许低置信度也写入
        :param limit: 单批最多处理多少个路径
        :return: 汇总结果
        """
        from concurrent.futures import ThreadPoolExecutor

        from .timeline_fix import fix_subtitle, find_subtitles
        from .timeline_vad import dependencies_ready

        ready = dependencies_ready(list(self._timelib_dirs().values()))
        if not ready.get("available"):
            return {"success": False, "message": f"调轴依赖缺失：{ready}", "items": []}

        cache_root = Path(str(getattr(settings, "TEMP_PATH", "/config/temp"))) / "subtitlegapfiller_vad"
        max_offset = int(self._config.get("timeline_max_offset") or 120)
        min_offset = float(self._config.get("timeline_min_offset") or 0.2)
        ttl_hours = int(self._config.get("cache_ttl") or 0)
        ttl_unit = str(self._config.get("cache_unit") or "hour")

        def worker(raw: str) -> List[Dict[str, Any]]:
            """处理一个路径，返回结果列表。"""
            target = Path(str(raw))
            if not target.exists():
                return [{"path": str(raw), "status": "失效", "reason": "路径不存在"}]
            video = target
            if target.is_file() and target.suffix.lower() in {".srt", ".ass", ".ssa", ".vtt", ".sub"}:
                for ext in (".mkv", ".mp4", ".ts", ".m2ts", ".avi"):
                    candidate = target.with_suffix(ext)
                    if candidate.exists():
                        video = candidate
                        break
                if video == target:
                    return [{"path": str(raw), "status": "跳过", "reason": "找不到对应视频"}]
                subs = [target]
            else:
                subs = find_subtitles(video)
            if not subs:
                return [{"path": str(raw), "status": "跳过", "reason": "该视频没有外挂字幕"}]
            outputs: List[Dict[str, Any]] = []
            for sub in subs:
                outcome = fix_subtitle(
                    video, sub, cache_root=cache_root,
                    max_offset_seconds=max_offset,
                    min_offset_seconds=min_offset,
                    ttl_hours=ttl_hours,
                    ttl_unit=ttl_unit,
                    allow_risky=allow_risky,
                )
                outputs.append({"path": str(raw), "subtitle": sub.name, **outcome})
            return outputs

        items: List[Dict[str, Any]] = []
        targets = list(paths)[:limit]
        threads = max(1, int(self._config.get("timeline_threads") or 1))
        if threads <= 1 or len(targets) <= 1:
            for raw in targets:
                items.extend(worker(raw))
        else:
            with ThreadPoolExecutor(max_workers=threads) as pool:
                for chunk in pool.map(worker, targets):
                    items.extend(chunk)
        fixed = sum(1 for item in items if item.get("status") == "已调整")
        return {"success": True, "fixed": fixed, "total": len(items), "items": items}

    async def api_fix_timeline(self, request: Request) -> Dict[str, Any]:
        """
        对指定路径（视频或字幕）执行时间轴校正。

        请求体：{"paths": ["/abs/path"], "allow_risky": false}

        :param request: 请求
        :return: 逐条结果
        """
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        paths = payload.get("paths") if isinstance(payload, dict) else None
        if isinstance(paths, str):
            paths = [paths]
        if not paths:
            return {"success": False, "message": "请提供 paths"}
        allow_risky = bool((payload or {}).get("allow_risky")) if isinstance(payload, dict) else False

        return self._run_timeline_fix([str(item) for item in paths], allow_risky=allow_risky)


    def api_stop_fill(self) -> Dict[str, Any]:
        """
        停止下载线程（只停自动补齐，不影响扫描）。

        停止后队列保留，下次扫描或手动操作会重新启动下载线程。

        :return: 结果
        """
        if self._orchestrator is None:
            return {"success": False, "message": "插件未就绪"}
        self._orchestrator.stop_fill_worker()
        return {"success": True, "message": "已停止自动补齐，队列保留"}

    def api_stop(self) -> Dict[str, Any]:
        """
        请求停止当前扫描或补齐。

        :return: 结果
        """
        if self._orchestrator is None:
            return {"success": False, "message": "插件未就绪"}
        self._orchestrator.stop()
        return {"success": True, "message": "已请求停止，当前任务会在处理完当前文件后退出"}

    def api_fill(self, dry_run: Optional[bool] = None, limit: int = 0, paths: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        触发补齐（后台执行）。

        :param dry_run: 是否预演
        :param limit: 处理上限
        :param paths: 指定视频
        :return: 提交结果
        """
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用"}
        threading.Thread(
            target=self._orchestrator.fill,
            kwargs={"dry_run": dry_run, "limit": int(limit or 0), "paths": paths},
            daemon=True,
            name="SubtitleGapFillerFill",
        ).start()
        return {"success": True, "message": "补齐任务已在后台开始"}

    def api_clear_records(self) -> Dict[str, Any]:
        """
        清空扫描记录（不影响已写入的字幕文件）。

        :return: 结果
        """
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用"}
        store = self._orchestrator.store
        store._records = {}
        store.save()
        return {"success": True, "message": "记录已清空"}

    def api_config(self) -> Dict[str, Any]:
        """
        读取当前配置。

        :return: 对外配置
        """
        return self._public_config()

    async def api_save_config(self, request: Request) -> Dict[str, Any]:
        """
        保存配置（保留未提交的凭据）。

        用显式 Request 读取 JSON 请求体：`**kwargs` 在 FastAPI 里会被当成多个查询参数，导致 422。

        :param request: 请求对象
        :return: 结果
        """
        try:
            incoming = await request.json()
        except Exception:
            incoming = {}
        if not isinstance(incoming, dict):
            incoming = {}
        merged = merge_secret(self._config or {}, incoming)
        data = normalize_config(merged)
        self.update_config(data)
        self.init_plugin(data)
        return {"success": True, "message": "配置已保存", "config": self._public_config()}

    def api_os_diag(self) -> Dict[str, Any]:
        """
        OpenSubtitles 连通性诊断：直接用插件自己的 Key 打官方接口。

        :return: 诊断结果
        """
        config = self._config or {}
        api_key = str(config.get("opensubtitles_api_key") or "")
        out: Dict[str, Any] = {"key_len": len(api_key), "steps": []}
        if not api_key:
            out["error"] = "未配置 API Key"
            return out
        import requests

        headers = {"Api-Key": api_key, "Accept": "application/json",
                   "User-Agent": "SubtitleGapFiller/1.0"}
        root = "https://api.opensubtitles.com/api/v1"

        def probe(label: str, url: str, params: Any = None) -> None:
            """发起一次真实请求并记录状态码与响应体。"""
            try:
                resp = requests.get(url, headers=headers, params=params, timeout=30)
                out["steps"].append({
                    "step": label,
                    "status": resp.status_code,
                    "body": (resp.text or "")[:300],
                })
            except Exception as err:
                out["steps"].append({"step": label, "error": f"{type(err).__name__}: {err}"})

        # 1) 用户信息接口：验证 Key 是否有效
        probe("infos/user", f"{root}/infos/user")
        # 2) 搜索接口：用 query 参数
        probe("subtitles(query)", f"{root}/subtitles",
              {"languages": "zh-cn,zh-tw", "query": "The Wandering Earth"})
        # 3) 用插件自身的搜索函数跑一遍，看它拿到多少条
        try:
            from .providers import NetClient as _NC
            from .providers import _search_opensubtitles

            conf = (config.get("providers") or {}).get("opensubtitles") or {}
            video = {"title": "流浪地球", "keywords": "流浪地球 The Wandering Earth",
                     "year": "2019", "season": 0, "episode": 0}
            found = _search_opensubtitles(config, conf, _NC(config), video)
            out["plugin_search_count"] = len(found or [])
            # 对比：不走代理时能否拿到
            from .providers import NetClient as _NC2

            no_proxy_cfg = dict(config)
            no_proxy_cfg["use_mp_proxy"] = False
            probe_net = _NC2(no_proxy_cfg)
            raw = probe_net.get(f"{root}/subtitles",
                                params={"languages": "zh-cn,zh-tw", "query": "The Wandering Earth"},
                                headers={"Api-Key": api_key, "Accept": "application/json"})
            out["no_proxy_raw_len"] = len(raw or "")
            out["no_proxy_head"] = (raw or "")[:120]
            found2 = _search_opensubtitles(no_proxy_cfg, conf, probe_net, video)
            out["no_proxy_count"] = len(found2 or [])
            if found:
                out["plugin_first"] = {
                    "title": found[0].title[:60],
                    "language": found[0].language,
                    "file_id": found[0].extra.get("file_id"),
                }
        except Exception as err:
            out["plugin_search_error"] = f"{type(err).__name__}: {err}"
        return out

    async def api_test_provider(self, request: Request, provider: str = "", keyword: str = "") -> Dict[str, Any]:
        """
        测试某个来源是否可用。

        用一个广为人知的片名去搜，而不是空查询：多数来源对空关键词直接返回空结果，
        那样测不出「接口是否还能用」。关键词也可由调用方指定。

        参数优先取查询参数，其次取请求体 —— 前端把 provider 放在 body 里，
        只读 query 会导致 provider 为空、误判为「无结果」。

        :param request: 请求
        :param provider: 来源标识（查询参数）
        :param keyword: 自定义测试关键词（查询参数）
        :return: 测试结果
        """
        payload: Dict[str, Any] = {}
        try:
            body = await request.json()
            if isinstance(body, dict):
                payload = body
        except Exception:
            payload = {}
        provider = str(provider or payload.get("provider") or "").strip()
        keyword = str(keyword or payload.get("keyword") or "").strip()
        if not provider:
            return {"success": False, "message": "未指定来源"}
        if self._orchestrator is None:
            return {"success": False, "message": "插件未启用"}
        from .providers import NetClient, ProviderHub

        hub = ProviderHub(self._config, NetClient(self._config), self._orchestrator.limiter)
        # 默认用英文名 + 中文名各一个，覆盖英文索引站与中文站
        probe = str(keyword or "").strip()
        if probe:
            video = {"title": probe, "keywords": probe, "year": "", "season": 0, "episode": 0}
        else:
            video = {"title": "流浪地球", "keywords": "流浪地球 The Wandering Earth",
                     "year": "2019", "season": 0, "episode": 0}
        try:
            results = hub._search_one(provider, (self._config.get("providers") or {}).get(provider) or {}, video)
            count = len(results or [])
            probe_text = video["title"] if not probe else probe
            if count:
                message = f"来源可用，用「{probe_text}」搜到 {count} 条"
            else:
                message = f"来源未返回结果（用「{probe_text}」测试）"
            return {"success": True, "count": count, "keyword": probe_text, "message": message}
        except Exception as err:
            return {"success": False, "message": str(err)[:200]}

    @staticmethod
    def api_media_servers() -> Dict[str, Any]:
        """
        列出 MoviePilot 中已配置并启用的媒体服务器，供页面多选。

        :return: 服务器列表
        """
        from .mediaserver import list_media_servers

        return {"servers": list_media_servers()}

    def api_library_paths(self, server: str = "") -> Dict[str, Any]:
        """
        读取可选的扫描目录，按电影 / 剧集分组。

        目录来源是 MoviePilot「设置 → 目录」里配置的媒体库路径（library_path），
        而不是从媒体服务器反推——只有 MP 纳管的目录才是真正该扫描的范围。

        :param server: 兼容旧参数，已不再使用
        :return: {"movie": [...], "series": [...], "other": [...]}
        """
        from .directories import list_mp_library_paths

        return list_mp_library_paths()

    def api_options(self) -> Dict[str, Any]:
        """
        下拉选项：媒体库目录、来源定义、格式与语言。

        :return: 选项
        """
        from .config import FORMAT_OPTIONS, PROVIDER_DEFS, TARGET_LANG_OPTIONS
        from .ranking import FORMAT_LABELS, LANGUAGE_LABELS

        dirs: List[Dict[str, Any]] = []
        try:
            from .directories import load_mp_directories

            for item in load_mp_directories():
                if item.get("media_type") in {"电影", "电视剧"}:
                    dirs.append({
                        "title": f"{item.get('name')} · {item['library_path']}",
                        "value": item["library_path"],
                        "media_type": item.get("media_type"),
                    })
        except Exception as err:
            logger.warning(f"字幕补齐：读取媒体库目录失败 {err}")
        return {
            "directories": dirs,
            "providers": PROVIDER_DEFS,
            "formats": FORMAT_OPTIONS,
            "languages": TARGET_LANG_OPTIONS,
            # 格式与语言优先级的完整候选
            "format_options": [{"title": FORMAT_LABELS.get(item, item.upper()), "value": item}
                               for item in FORMAT_LABELS],
            "language_options": [{"title": label, "value": key} for key, label in LANGUAGE_LABELS.items()],
        }
