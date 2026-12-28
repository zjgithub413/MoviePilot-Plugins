"""编排层：扫描任务、补齐队列、下载周期与重试控制。"""

from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from app.log import logger

# 目录名里的年份：片名 (1999) / 片名（1999）
_YEAR_IN_DIR = re.compile(r"[（(]\s*(19\d{2}|20\d{2})\s*[）)]")

from .fetcher import Fetcher
from .providers import NetClient, RateLimiter
from .ai_translate import AiTranslator
from .scanner import (
    QUEUE_PRIORITY_DEFAULT, QUEUE_PRIORITY_MAX, QUEUE_STATUS_DONE, QUEUE_STATUS_FAILED,
    QUEUE_STATUS_RETRY, QUEUE_STATUS_RUNNING, QUEUE_STATUS_WAITING, LibraryScanner, ScanLimits,
    ScanStore, QUEUE_STATUS_IGNORED, QUEUE_STATUS_LABELS, PROBE_VERSION,
)

# 分卷标记：与 scanner 保持一致（CD1 / Disc2 等），用于区分「多卷」与「多文件」
_PART_MARKER = re.compile(r"[.\s_\-](?:cd|disc|disk)\s*([1-9])(?![0-9])", re.IGNORECASE)


class Orchestrator:
    """把扫描、补齐、限流与队列状态串起来。"""

    def _load_ai_usage(self) -> Dict[str, Any]:
        """
        读取 AI 翻译用量记录。

        :return: 用量字典（date / files / blocks / chars）
        """
        try:
            if self._ai_usage_path.exists():
                payload = json.loads(self._ai_usage_path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    return payload
        except Exception as err:
            logger.warning(f"字幕补齐：读取 AI 用量失败 {err}")
        return {}

    def save_ai_usage(self) -> None:
        """把 AI 翻译用量写回磁盘。"""
        try:
            self._ai_usage_path.parent.mkdir(parents=True, exist_ok=True)
            self._ai_usage_path.write_text(
                json.dumps(self._translator.usage_snapshot(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as err:
            logger.warning(f"字幕补齐：保存 AI 用量失败 {err}")

    def ai_status(self) -> Dict[str, Any]:
        """
        AI 翻译的当前状态，供界面显示额度与时间窗。

        :return: 开关、时间窗、用量快照
        """
        self._translator.refresh(self._config, self._ai_usage)
        return {
            "enabled": self._translator.enabled(),
            "embedded": bool(self._config.get("ai_translate_embedded")),
            "days": int(self._config.get("ai_translate_days") or 0),
            **self._translator.usage_snapshot(),
        }

    def ai_eligible(self, record: Dict[str, Any]) -> bool:
        """
        判断该记录是否满足「连续 X 天只搜到非中文字幕」才允许 AI 翻译。

        判定依据：上次尝试结果是非中文（不是下载失败/无结果），
        且最近一次非中文失败距现在已满 X 天。

        :param record: 扫描记录
        :return: 是否允许交给 AI 翻译
        """
        if not self._translator.enabled():
            return False
        days = int(self._config.get("ai_translate_days") or 0)
        if days <= 0:
            return True
        # 点击海报「优先 AI」的记录无视天数限制
        if record.get("ai_priority"):
            return True
        last_text = str(record.get("last_non_chinese_at") or "")
        if not last_text:
            # 还没有出现过非中文候选：等下一次搜索确认
            return False
        try:
            last_at = datetime.fromisoformat(last_text)
        except (TypeError, ValueError):
            return False
        return datetime.now() - last_at >= timedelta(days=days)

    def _attach_ai(self, fetcher: Fetcher) -> None:
        """
        把 AI 翻译器注入执行器，含额度、时间窗与 X 天规则。

        :param fetcher: 字幕补齐执行器
        """
        self._translator.refresh(self._config, self._ai_usage)
        fetcher._translator = self._translator
        fetcher._ai_usage = self._ai_usage
        fetcher._ai_eligible = self.ai_eligible
        fetcher._ai_finished = self._on_ai_finished

    def _on_ai_finished(self) -> None:
        """AI 翻译结束后落盘用量。"""
        self._ai_usage = self._translator.usage_snapshot()
        self.save_ai_usage()

    def __init__(self, config: Dict[str, Any], detector: Any, store: ScanStore, data_dir: Path,
                 notifier: Optional[Callable[[str, str], None]] = None) -> None:
        """
        构造编排器。

        :param config: 插件配置
        :param detector: 中文字幕判定器
        :param store: 状态存储
        :param data_dir: 插件数据目录
        :param notifier: 通知回调 (标题, 正文)
        """
        self._config = config
        self._detector = detector
        self._store = store
        self._data_dir = Path(data_dir)
        self._notifier = notifier
        self._limiter = RateLimiter(data_dir / "rate_limit.json")
        self._net = NetClient(config)
        # AI 翻译：用量单独存盘，便于每日额度跨重启累计
        self._ai_usage_path = Path(data_dir) / "ai_usage.json"
        self._ai_usage = self._load_ai_usage()
        self._translator = AiTranslator(config, self._ai_usage)
        self._scan_running = False
        self._fill_running = False
        self._stop = threading.Event()
        # 下载线程：与扫描并行，从队列 FIFO 消费
        self._fill_worker: Optional[threading.Thread] = None
        # 手动检索用的执行器：缓存检索结果，供用户挑完再下载
        self._manual_fetcher: Optional[Fetcher] = None
        self._fill_stop = threading.Event()
        self._lock = threading.RLock()
        # 数据版本：任何扫描/补齐导致状态变化时自增，前端缓存据此失效
        self._version = 0
        # 清掉上次中断遗留的「下载中」任务：否则它们既不会被取走，也不会自动结束
        stale = self._store.reset_running()
        if stale:
            logger.info(f"字幕补齐：{stale} 个上次中断的任务已重置为等待下载")
            self._store.save()
        # 重启（插件重载 / MoviePilot 重启）后若队列里还有待办，
        # 自动把下载线程拉起来，否则线程会随旧实例一起消失，队列永远不动
        if bool(self._config.get("auto_fill_after_scan", True)) and self._store.pending_count() > 0:
            self.start_fill_worker()

    @property
    def version(self) -> int:
        """
        当前数据版本。

        :return: 版本号
        """
        return self._version

    def bump(self) -> int:
        """
        递增数据版本，通知前端缓存失效。

        :return: 新版本号
        """
        self._version += 1
        return self._version

    @property
    def limiter(self) -> RateLimiter:
        """
        限流器。

        :return: RateLimiter
        """
        return self._limiter

    @property
    def store(self) -> ScanStore:
        """
        状态存储。

        :return: ScanStore
        """
        return self._store

    def stop(self) -> None:
        """请求停止扫描（下载线程继续消费已有队列）。"""
        self._stop.set()

    # ------------------------------------------------------------------
    # 扫描
    # ------------------------------------------------------------------

    def scan(self, only_path: Optional[str] = None, mode: str = "full") -> Dict[str, Any]:
        """
        执行一次扫描。

        扫描一律全盘进行：不再有“缓存扫描”，旧的扫描记录只用于展示与补齐，
        不作为跳过探测的依据。

        :param only_path: 只扫描指定目录/文件
        :param mode: 兼容旧调用，已固定为 full
        :return: 统计结果
        """
        with self._lock:
            if self._scan_running:
                # 进程内没有扫描线程却在「运行中」：这是上次扫描被插件重载打断后
                # 留在状态文件里的残影。进程重启后不可能还有线程在跑，直接接管。
                alive = any(
                    thread.is_alive()
                    for thread in threading.enumerate()
                    if "SubtitleGapFillerScan" in str(thread.name)
                )
                if alive:
                    return {"success": False, "message": "扫描进行中"}
                logger.info("字幕补齐：检测到残留的「扫描进行中」状态，已自动清理后继续扫描")
                self._scan_running = False
            self._scan_running = True
        self._stop.clear()
        self._store.update_progress(running=True, kind="scan", started_at=datetime.now().isoformat(timespec="seconds"),
                                    scanned=0, total=0, current="")
        started = time.time()
        try:
            scanner = LibraryScanner(
                detector=self._detector,
                limits=ScanLimits(
                    max_depth=int(self._config.get("max_depth") or 4),
                    recent_skip_days=int(self._config.get("skip_recent_days") or 0),
                    extra_video_exts=self._config.get("custom_video_exts") or [],
                    exclude_paths=self._config.get("exclude_paths") or [],
                ),
                probe_embedded=bool(self._config.get("probe_embedded", False)),
                threads=int(self._config.get("threads") or 1),
                # 固定全盘扫描：不传上次记录，所有文件都重新探测，避免沿用陈旧结论
                lookup=None,
                chinese_media_satisfied=bool(self._config.get("chinese_media_satisfied", True)),
                # 硬字幕检测：外挂与内封都没有中字时，抽样 OCR 判断画面里是否已有中字
                hardsub_enabled=bool(self._config.get("hardsub_detect", False)),
                hardsub_samples=int(self._config.get("hardsub_samples", 60) or 60),
                hardsub_min_hits=int(self._config.get("hardsub_min_hits", 3) or 3),
                # 只扫新入库：已有硬字幕结论的老文件不再抽帧 OCR
                hardsub_new_only=bool(self._config.get("hardsub_new_only", False)),
                probe_version=PROBE_VERSION,
                # 图形字幕 OCR 是「内封探测」的延伸，与硬字幕检测各自独立
                pgs_ocr=bool(self._config.get("pgs_ocr", True)),
                # 两个功能可以各装一份 tesseract，目录各自传
                hardsub_dir=str(self._config.get("hardsub_dir") or ""),
                pgs_tess_dir=str(self._config.get("pgs_tess_dir") or ""),
            )
            roots = [only_path] if only_path else list(self._config.get("paths") or [])

            def progress(done: int, total: int) -> None:
                """
                扫描进度回调。

                total 为 0 表示还在遍历目录收集文件，此时界面显示「正在收集文件」。

                :param done: 已检查数量
                :param total: 总数
                """
                stage = "scanning" if total else "collecting"
                self._store.update_progress(scanned=done, total=total, stage=stage,
                                            current="" if not total else f"已检查 {done} / {total}")

            auto_fill = bool(self._config.get("auto_fill_after_scan", True))
            roots_cfg = [str(item).rstrip("/") for item in (self._config.get("paths") or []) if str(item).strip()]
            prefixes = tuple(root + "/" for root in roots_cfg)
            # 扫描前的已完成快照：收口与去重都会改动状态，必须在这之前取
            done_before = self._snapshot_done_paths()
            # 新一轮扫描只清掉「等待下载」的旧待办（多半已过期：文件删除、已补齐），
            # 由本轮扫描重新入队。
            # done / failed / ignored / running 一律保留：
            #   - done 在下载队列页有独立的「已完成」栏，扫描不能把它清掉
            #   - failed / ignored 需要人工复核
            #   - running 正在执行不能丢
            if auto_fill:
                keep_status = {
                    QUEUE_STATUS_DONE, QUEUE_STATUS_FAILED,
                    QUEUE_STATUS_IGNORED, QUEUE_STATUS_RUNNING,
                }
                self._store.replace_queue([
                    task for task in self._store.queue()
                    if str(task.get("status") or QUEUE_STATUS_WAITING) in keep_status
                ])
                # 失败任务到期自动重排：必须放在清空等待队列之后，
                # 否则刚被改回等待的条目会立刻被上面的清理抹掉
                self.requeue_failed_if_due()
                # 失败太久（默认 7 天）的任务改为忽略，避免队列里越积越多；
                # 放在重排之后，刚重排的不受影响
                self.ignore_stale_failures()
                # 扫描一开始就启动下载线程：队列里一出现任务就立刻被消费，
                # 不必等全盘扫完（15000 个文件要近一小时）
                self.start_fill_worker()

            def on_record(record: Dict[str, Any]) -> None:
                """扫到一个视频就处理：是缺口就入队，交给下载线程立刻消费。"""
                self._store.upsert(record)
                if not auto_fill or record.get("has_chinese"):
                    return
                # 第 0 季 / 特殊季按开关跳过：只在媒体库展示，不进下载队列、不算缺口
                if self._skip_specials() and self._is_special(record):
                    return
                # 重试超限的不再入队，避免死循环
                if int(record.get("attempts") or 0) >= int(self._config.get("max_retry_times") or 3):
                    return
                path = str(record.get("path") or "")
                # 只处理设置里选中的目录
                if prefixes and not path.startswith(prefixes):
                    return
                # 已有外挂/内封中字却仍标缺口：几乎都是旧探测版本留下的结论
                # （例如 PGS 渲染修正前把繁体图形字幕判成没中字），
                # 直接当作已满足收进记录，不再白白入队。
                if record.get("embedded_chinese") or int(record.get("ext_subs") or 0) > 0:
                    return
                self._store.enqueue({"path": path, "title": record.get("title") or "",
                                     "added_at": datetime.now().isoformat(timespec="seconds")})

            summary = scanner.scan(
                roots,
                progress=progress,
                movie_roots=self._config.get("movie_paths") or [],
                series_roots=self._config.get("series_paths") or [],
                should_stop=self._stop.is_set,
                on_record=on_record,
            )
            for record in summary.get("records") or []:
                self._store.upsert(record)
            # 清理文件已不存在的陈旧记录，避免「同一部片两个版本」的假重复
            pruned = self._store.prune_missing()
            if pruned:
                logger.info(f"字幕补齐：清理已不存在的记录 {pruned} 条")
            deduped = self._store.dedupe_queue()
            if deduped:
                logger.info(f"字幕补齐：队列去重，移除重复项 {deduped} 条")
            # 已经补到中文字幕（外挂或内封）的失败/等待条目改判为已完成：
            # 否则字幕后来补上了，队列里还停着「失败」，看着像还要下载
            closed = self._store.close_resolved_tasks()
            if closed:
                logger.info(f"字幕补齐：{closed} 个任务已确认存在中文字幕，改判为已完成")
            self._store.meta("last_scan_at", datetime.now().isoformat(timespec="seconds"))
            self._store.update_progress(running=False, finished_at=datetime.now().isoformat(timespec="seconds"),
                                        scanned=summary.get("scanned", 0), total=summary.get("scanned", 0),
                                        current="")
            self._store.save()
            self.bump()
            # 扫描完成通知：队列总量、失败数、两次扫描间新增完成数
            self._notify_scan_result(summary.get("scanned", 0), len(self._store.gaps()), done_before)
            # 扫描结束时把剩余队列交给下载线程继续消费（下载与扫描并行，不必等扫完）
            if bool(self._config.get("auto_fill_after_scan", True)):
                self.start_fill_worker()
            logger.info(
                f"字幕补齐：扫描完成，视频 {summary.get('scanned', 0)} 个，缺口 {len(self._store.gaps())} 个，"
                f"耗时 {int(time.time() - started)}s"
            )
            return {"success": True, "scanned": summary.get("scanned", 0),
                    "skipped": summary.get("skipped", 0), "gaps": len(self._store.gaps())}
        except Exception as err:
            logger.error(f"字幕补齐：扫描失败 {err}")
            self._store.update_progress(running=False, error=str(err)[:200])
            return {"success": False, "message": str(err)[:200]}
        finally:
            with self._lock:
                self._scan_running = False

    # ------------------------------------------------------------------
    # 补齐
    # ------------------------------------------------------------------


    def _snapshot_done_paths(self) -> set:
        """
        当前队列里「已完成」任务的路径集合，用于统计两次扫描之间的增量。

        :return: 路径集合
        """
        return {str(task.get("path") or "") for task in self._store.queue()
                if str(task.get("status") or "") == QUEUE_STATUS_DONE}

    def _notify_scan_result(self, scanned: int, gaps: int, done_before: set) -> None:
        """
        扫描结束后发送统计通知：队列总量、失败数、两次扫描间新增完成数。

        :param scanned: 本次扫描的视频数
        :param gaps: 当前仍缺字幕的数量
        :param done_before: 扫描前的已完成路径集合
        """
        if not self._notifier or not self._config.get("notify_scan"):
            return
        queue = list(self._store.queue())
        total = len(queue)
        failed = sum(1 for task in queue if str(task.get("status") or "") == QUEUE_STATUS_FAILED)
        retry = sum(1 for task in queue if str(task.get("status") or "") == QUEUE_STATUS_RETRY)
        waiting = sum(1 for task in queue if str(task.get("status") or "") == QUEUE_STATUS_WAITING)
        done_now = {str(task.get("path") or "") for task in queue
                    if str(task.get("status") or "") == QUEUE_STATUS_DONE}
        new_done = len(done_now - done_before)
        lines = [
            f"队列任务 {total} 个（等待 {waiting} · 待重试 {retry} · 失败 {failed}）",
            f"本次新增完成 {new_done} 个",
            f"扫描视频 {scanned} 个，仍缺字幕 {gaps} 个",
        ]
        try:
            self._notifier("字幕补齐 · 扫描完成", "\n".join(lines))
        except Exception as err:  # noqa: BLE001
            logger.warning(f"字幕补齐：发送扫描通知失败 {err}")

    def _notify_fill_result(self, written: int, processed: int, dry_run: bool,
                            timeline: Dict[str, Any]) -> None:
        """
        补齐结束后发送通知。

        :param written: 实际写入条数
        :param processed: 处理条数
        :param dry_run: 是否预演
        :param timeline: 调轴统计
        """
        if not self._notifier:
            return
        title = "字幕补齐" + ("（预演）" if dry_run else "")
        lines = [f"处理 {processed} 个视频，写入 {written} 条字幕"]
        if timeline.get("enabled"):
            lines.append(f"调轴：调整 {timeline.get('fixed', 0)}/{timeline.get('total', 0)} 条")
        try:
            self._notifier(title, "\n".join(lines))
        except Exception as err:
            logger.warning(f"字幕补齐：发送通知失败 {err}")

    def _auto_fix_timeline(self, videos: List[str]) -> Dict[str, Any]:
        """
        对新写入字幕的视频自动做时间轴校正。

        按 timeline_threads 并发；只有高/中置信度结果会落到文件。

        :param videos: 视频路径列表
        :return: 汇总
        """
        try:
            from concurrent.futures import ThreadPoolExecutor

            from .timeline_fix import find_subtitles, fix_subtitle
            from .timeline_vad import dependencies_ready
        except Exception as err:
            logger.warning(f"字幕补齐：调轴模块不可用 {err}")
            return {"enabled": False}
        if not dependencies_ready().get("available"):
            return {"enabled": False, "reason": "依赖缺失"}
        cache_root = self._data_dir.parent / "subtitlegapfiller_vad"
        max_offset = int(self._config.get("timeline_max_offset") or 120)
        min_offset = float(self._config.get("timeline_min_offset") or 0.2)
        ttl_hours = int(self._config.get("cache_ttl") or 0)
        ttl_unit = str(self._config.get("cache_unit") or "hour")

        def worker(video_path: str) -> List[Dict[str, Any]]:
            """对单个视频的外挂字幕做调轴。"""
            video = Path(video_path)
            if not video.is_file():
                return []
            outcomes = []
            for sub in find_subtitles(video):
                outcome = fix_subtitle(video, sub, cache_root=cache_root, max_offset_seconds=max_offset,
                                       min_offset_seconds=min_offset, ttl_hours=ttl_hours, ttl_unit=ttl_unit)
                outcomes.append({"video": video.name, "subtitle": sub.name, "status": outcome.get("status"),
                                 "reason": outcome.get("reason"), "alignment": outcome.get("alignment")})
            return outcomes

        items: List[Dict[str, Any]] = []
        threads = max(1, int(self._config.get("timeline_threads") or 1))
        try:
            if threads <= 1 or len(videos) <= 1:
                for video_path in videos:
                    items.extend(worker(video_path))
            else:
                with ThreadPoolExecutor(max_workers=threads) as pool:
                    for chunk in pool.map(worker, videos):
                        items.extend(chunk)
        except Exception as err:
            logger.warning(f"字幕补齐：自动调轴失败 {err}")
        fixed = sum(1 for item in items if item.get("status") == "已调整")
        if items:
            logger.info(f"字幕补齐：自动调轴完成，调整 {fixed}/{len(items)} 条字幕")
        return {"enabled": True, "fixed": fixed, "total": len(items), "items": items}

    def start_fill_worker(self) -> None:
        """
        启动下载线程：从队列 FIFO 取任务，按配置间隔逐个补齐。

        扫描线程只管往队列塞任务，
        这个线程持续消费，因此扫描还没结束字幕就已经在下载了。
        """
        with self._lock:
            if self._fill_worker is not None and self._fill_worker.is_alive():
                return
            # 拉起下载线程前先处理到期的失败任务，避免它们一直停在失败状态
            self.requeue_failed_if_due()
            # 每次启动前清除停止标志：stop_scan 只应停止当前任务，
            # 不能让下载线程被永久关闭（否则之后再也起不来）
            self._fill_stop.clear()
            self._stop.clear()
            self._fill_worker = threading.Thread(
                target=self._fill_loop, daemon=True, name="SubtitleGapFiller-Fill"
            )
            self._fill_worker.start()
            logger.info("字幕补齐：下载线程已启动")

    def requeue_failed_if_due(self) -> int:
        """
        按配置把到期的失败任务改回等待下载。

        开关关闭或没有到期任务时什么也不做。

        :return: 重新排队的条数
        """
        if not self._config.get("auto_requeue_failed"):
            return 0
        changed = self._store.requeue_expired_failures(
            int(self._config.get("one_sub_download_interval_hours") or 12),
            int(self._config.get("max_retry_times") or 3),
        )
        if changed:
            logger.info(f"字幕补齐：{changed} 个失败任务已过重试间隔，自动重新排队")
            self._store.save()
        return changed

    def ignore_stale_failures(self) -> int:
        """
        把失败超过设定天数的任务改为「忽略」。

        放在重新排队之后执行：刚被重排的任务已不是失败态，不会被误伤。

        :return: 改为忽略的条数
        """
        days = int(self._config.get("ignore_failed_after_days") or 0)
        if days <= 0:
            return 0
        changed = self._store.mark_stale_failures_ignored(days)
        if changed:
            logger.info(f"字幕补齐：{changed} 个失败任务超过 {days} 天，已自动标记为忽略")
            self._store.save()
        return changed

    def stop_fill_worker(self) -> None:
        """停止下载线程（队列保留，下次继续）。"""
        self._fill_stop.set()
        worker = self._fill_worker
        if worker is not None:
            worker.join(timeout=5)
        self._fill_worker = None

    def _fill_loop(self) -> None:
        """
        下载线程主循环：不断从队列取任务下载，直到队列空且扫描已结束。

        间隔可在设置里调整（fill_interval_seconds），默认 20 秒一个，
        既不会冲垮站点，又能让扫描刚发现的缺口尽快补上。
        """
        fetcher = None
        # 只看下载线程自己的停止标志：_stop 是「停止扫描」用的，
        # 若也纳入判断，点过一次停止扫描后下载线程会立刻退出。
        while not self._fill_stop.is_set():
            item = self._store.dequeue()
            if item is None:
                # 队列空：如果扫描还在跑，说明后续可能还有新任务，稍等再看
                if self._scan_running:
                    time.sleep(2)
                    continue
                logger.info(f"字幕补齐：没有待下载任务且扫描结束，下载线程退出（队列共 {self._store.queue_size()} 项）")
                break
            if fetcher is None:
                fetcher = Fetcher(self._config, detector=self._detector,
                                  net=self._net, limiter=self._limiter)
                self._attach_ai(fetcher)
            path = str(item.get("path") or "")
            # 文件已被删除（原盘转封装后清理掉 .iso 等）：直接丢弃该任务
            if not Path(path).is_file():
                self._store.update_task(path, status=QUEUE_STATUS_FAILED, error="文件已不存在")
                self._store.append_task_log(path, "文件已不存在，跳过", level="ERROR")
                self._store.save()
                continue
            record = self._store.record(path)
            if not record or record.get("has_chinese"):
                # 已有中文字幕：任务收尾为已完成，不再占用队列
                self._store.update_task(path, status=QUEUE_STATUS_DONE)
                self._store.append_task_log(path, "已有中文字幕，无需补齐")
                self._store.save()
                continue
            if int(record.get("attempts") or 0) >= int(self._config.get("max_retry_times") or 3):
                # 重试次数用尽：自动下调优先级到底，但仍留在队列里等待（不再标记失败后不管）
                # 手动按过 DL 的影片回到默认优先级 5，避免用户主动催过的片子被沉底
                manual = bool(record.get("manual_priority"))
                target_priority = QUEUE_PRIORITY_DEFAULT if manual else QUEUE_PRIORITY_MAX
                self._store.update_task(
                    path, status=QUEUE_STATUS_WAITING, error="",
                    priority=target_priority, retry_exhausted=True, ignored=False,
                )
                self._store.append_task_log(
                    path,
                    "重试次数已达上限，优先级{}为 {}，等待失败超期后自动忽略".format(
                        "恢复" if manual else "下调", target_priority),
                    level="WARN",
                )
                self._store.save()
                continue
            # 进入“下载中”，让队列页能看到正在处理的是哪一条
            self._store.update_task(path, status=QUEUE_STATUS_RUNNING, error="")
            self._store.append_task_log(path, "开始处理")
            self._store.save()
            try:
                # 内封只有非中文字幕时，先尝试抽取并翻译成本地外挂中文
                embedded = self._try_embedded_ai(fetcher, record)
                if embedded is not None:
                    result = embedded
                else:
                    result = fetcher.fill(
                        record, dry_run=bool(self._config.get("dry_run")),
                        # 处理过程中的每一步都写进任务日志，详情里不再只有起止两条
                        progress=lambda message, p=path: self._store.append_task_log(p, message),
                    )
            except Exception as err:
                logger.warning(f"字幕补齐：队列任务失败 {path} {err}")
                result = {"status": "失败", "written": False, "reason": str(err)[:200]}
            # 无论成败都记录，否则界面上看不出下载线程在工作
            self._record_fill_result(record, result)
            self._store.save()
            interval = int(self._config.get("fill_interval_seconds") or 20)
            if interval > 0 and self._fill_stop.wait(interval):
                break
        logger.info("字幕补齐：下载线程结束")

    def _try_embedded_ai(self, fetcher: Fetcher, record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        内封只有非中文字幕时，抽取并翻译成本地外挂中文。

        只在开关打开、且该记录确实「没有外挂中字、内封也没有中字」时介入；
        X 天门槛同样适用（优先排队的记录豁免）。返回 None 表示应交回常规搜索流程。

        :param fetcher: 已注入 AI 能力的执行器
        :param record: 扫描记录
        :return: 补齐结果；不需要或不适用时 None
        """
        if not self._translator.enabled() or not self._config.get("ai_translate_embedded"):
            return None
        if record.get("has_chinese") or record.get("embedded_chinese"):
            return None
        if not record.get("probe_embedded"):
            # 没探测到内封字幕轨：可能是图形字幕或压根没有，交给 fetcher 判断
            pass
        if not self.ai_eligible(record):
            return None
        path = str(record.get("path") or "")
        try:
            result = fetcher.translate_embedded(
                record,
                progress=lambda message, p=path: self._store.append_task_log(p, message),
            )
        except Exception as err:
            logger.warning(f"字幕补齐：内封 AI 翻译失败 {path} {err}")
            return None
        # 只有真正写入才算数；其余情况（无文本轨、非中文、额度不足）回落到常规搜索
        if result.get("written"):
            return result
        if result.get("reason"):
            self._store.append_task_log(path, f"内封 AI 翻译未成功：{result.get('reason')}")
        return None

    def manual_fetcher(self) -> Fetcher:
        """
        取一个用于手动检索/下载的执行器。

        检索结果缓存在执行器实例里，所以手动检索与随后的下载必须用同一个实例；
        这里缓存一份长期复用的实例，避免每次请求都新建导致 session 丢失。

        :return: 已注入 AI 能力的执行器
        """
        with self._lock:
            if self._manual_fetcher is None:
                fetcher = Fetcher(self._config, detector=self._detector,
                                  net=self._net, limiter=self._limiter)
                self._attach_ai(fetcher)
                self._manual_fetcher = fetcher
            else:
                self._manual_fetcher._config = self._config
                self._attach_ai(self._manual_fetcher)
            return self._manual_fetcher

    def _retry_left(self, record: Dict[str, Any]) -> bool:
        """
        本次执行之后是否还有重试机会。

        注意 record 是执行前的快照，本次尝试尚未计入，所以按 attempts + 1 判断。

        :param record: 扫描记录
        :return: 是否还有剩余重试次数
        """
        limit = int(self._config.get("max_retry_times") or 3)
        used = int(record.get("attempts") or 0) + 1
        return used < limit

    def _record_fill_result(self, record: Dict[str, Any], result: Dict[str, Any]) -> None:
        """
        记录一次补齐结果（更新重试计数与历史）。

        :param record: 原始记录
        :param result: 补齐结果
        """
        written = bool(result.get("written"))
        updated = dict(record)
        updated["attempts"] = int(record.get("attempts") or 0) + 1
        updated["last_attempt"] = datetime.now().isoformat(timespec="seconds")
        updated["last_result"] = str(result.get("status") or "")
        if written:
            updated["has_chinese"] = True
            updated["chinese_source"] = str(result.get("provider") or "")
            # AI 译文与原生中文字幕分开标记，供标签与海报徽标区分
            if result.get("ai_translated"):
                updated["ai_subtitle"] = True
                updated["ai_translated_at"] = datetime.now().isoformat(timespec="seconds")
                updated["ai_provider"] = str(result.get("provider") or "")
                updated["chinese_source"] = "AI 翻译"
            else:
                updated["ai_subtitle"] = False
        elif "不是中文字幕" in str(result.get("reason") or ""):
            # X 天门槛的计时起点：明确搜到过字幕、但都不是中文
            updated["last_non_chinese_at"] = datetime.now().isoformat(timespec="seconds")
        # 补齐流程自己的进度必须写入，不能让 upsert 用旧值覆盖
        self._store.upsert(updated, keep_progress=False)
        # 同步队列项状态：预演/无结果等非写入结果也要落到队列上，
        # 否则队列永远显示“等待下载”，看不出这条已经被尝试过
        dry = bool(result.get("dry_run")) or str(result.get("status") or "") == "预演"
        if written:
            task_status, task_error = QUEUE_STATUS_DONE, ""
        elif dry:
            task_status, task_error = QUEUE_STATUS_WAITING, ""
        elif not record.get("has_chinese") and self._retry_left(record):
            # 还有重试机会：这是「待重试」而不是失败，下次会自动再试
            task_status, task_error = QUEUE_STATUS_RETRY, str(result.get("reason") or "")[:200]
        else:
            task_status, task_error = QUEUE_STATUS_FAILED, str(result.get("reason") or "")[:200]
        self._store.update_task(
            str(record.get("path") or ""), status=task_status, error=task_error,
            downloads=int((self._store.task(str(record.get("path") or "")) or {}).get("downloads") or 0)
            + (1 if written else 0),
        )
        self._store.append_task_log(
            str(record.get("path") or ""),
            ("已写入字幕（{}）".format("AI 翻译" if result.get("ai_translated") else f"来源 {result.get('provider') or '未知'}")) if written
            else "{}：{}".format(result.get("status") or "", result.get("reason") or ""),
            level="INFO" if written else ("INFO" if dry else "ERROR"),
        )
        if result.get("ai_translated"):
            self._on_ai_finished()
        self._store.add_history({
            "at": datetime.now().isoformat(timespec="seconds"),
            "title": record.get("title") or "",
            "video": record.get("path") or "",
            "status": "已写入" if written else str(result.get("status") or "失败"),
            "provider": str(result.get("provider") or ""),
            "ai": bool(result.get("ai_translated")),
            "reason": str(result.get("reason") or ""),
            "written": written,
            # 把这次执行的过程日志一并存进历史：队列被重建后，
            # 历史记录里仍能还原当时到底做了哪些步骤
            "logs": list((self._store.task(str(record.get("path") or "")) or {}).get("logs") or []),
        })
        if written:
            self._store.meta("last_fill_at", datetime.now().isoformat(timespec="seconds"))
        self._store.save()
        self.bump()

    def pending_targets(self) -> List[Dict[str, Any]]:
        """
        计算本轮应当补齐的目标（应用过期天数、单条重试间隔、重试上限、华语跳过）。

        :return: 记录列表
        """
        now = datetime.now()
        expiration = int(self._config.get("expiration_days") or 90)
        # 新片窗口：入库不足 N 天的片子优先补，不受过期天数限制；0 表示关闭该例外
        new_window_days = int(self._config.get("download_sub_during_x_days") or 0)
        retry_gap = timedelta(hours=int(self._config.get("one_sub_download_interval_hours") or 12))
        max_retry = int(self._config.get("max_retry_times") or 3)
        skip_cn_movie = bool(self._config.get("skip_chinese_movie"))
        skip_cn_series = bool(self._config.get("skip_chinese_series"))
        roots = [str(item).rstrip("/") for item in (self._config.get("paths") or []) if str(item).strip()]
        prefixes = tuple(root + "/" for root in roots)
        targets: List[Dict[str, Any]] = []
        # 被标记“忽略”的任务一开始就排除，不必让它们在后面白算一轮
        ignored_paths = {
            str(task.get("path") or "")
            for task in self._store.queue()
            if task.get("ignored") or str(task.get("status") or "") == "ignored"
        }
        for record in self._store.gaps():
            # 只处理设置里选中的目录，取消勾选的目录即便有历史记录也不补
            if prefixes and not str(record.get("path") or "").startswith(prefixes):
                continue
            if ignored_paths and str(record.get("path") or "") in ignored_paths:
                continue
            if record.get("chinese_media") and (skip_cn_movie or skip_cn_series):
                continue
            if int(record.get("attempts") or 0) >= max_retry:
                continue
            last = record.get("last_attempt") or ""
            if last:
                try:
                    if now - datetime.fromisoformat(last) < retry_gap:
                        continue
                except ValueError:
                    pass
            # 入库时间超过过期天数且从未尝试过的，也不再自动处理（避免翻十几年前的老片）；
            # 但新片窗口内的例外：入库不足 N 天的片子无论如何都要补
            mtime = int(record.get("mtime") or 0)
            if mtime and not last:
                age_days = (now.timestamp() - mtime) / 86400
                in_new_window = new_window_days > 0 and age_days <= new_window_days
                if age_days > expiration and int(record.get("attempts") or 0) == 0 and not in_new_window:
                    continue
            targets.append(record)
        return targets

    def fill(self, *, dry_run: Optional[bool] = None, limit: int = 0, paths: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        执行一轮补齐。

        :param dry_run: 是否预演（默认取配置）
        :param limit: 本轮最多处理数量
        :param paths: 指定只处理这些视频路径
        :return: 统计
        """
        with self._lock:
            if self._fill_running:
                return {"success": False, "message": "补齐进行中"}
            self._fill_running = True
        self._stop.clear()
        dry = bool(self._config.get("dry_run")) if dry_run is None else dry_run
        started = time.time()
        self._store.update_progress(running=True, kind="fill", started_at=datetime.now().isoformat(timespec="seconds"),
                                    done=0, total=0, current="")
        fetcher = Fetcher(self._config, detector=self._detector, net=self._net, limiter=self._limiter)
        self._attach_ai(fetcher)
        try:
            targets = (self._store.gaps() if paths is None else [self._store.record(path) for path in paths])
            if self._skip_specials():
                targets = [item for item in targets if item and not self._is_special(item)]
            if paths is None:
                targets = self.pending_targets()
            targets = [item for item in targets if item]
            # 跳过被标记“忽略”的任务；其余按优先级排序（数字越小越先补）
            queue_tasks = {str(task.get("path") or ""): task for task in self._store.queue()}
            targets = [
                item for item in targets
                if not (queue_tasks.get(str(item.get("path") or "")) or {}).get("ignored")
            ]
            targets.sort(key=lambda item: int(
                (queue_tasks.get(str(item.get("path") or "")) or {}).get("priority", QUEUE_PRIORITY_DEFAULT)
            ))
            if limit:
                targets = targets[:limit]
            self._store.update_progress(total=len(targets))
            written = 0
            written_paths: List[str] = []
            for index, record in enumerate(targets, start=1):
                if self._stop.is_set():
                    break
                self._store.update_progress(done=index, current=str(record.get("name") or ""))
                path = str(record.get("path") or "")
                # 任务进入“下载中”并记录起始日志，供队列页展示实时进展
                self._store.update_task(path, status=QUEUE_STATUS_RUNNING, error="")
                self._store.append_task_log(path, "开始处理")
                if dry:
                    self._store.append_task_log(path, "当前为预演模式，只搜索不写入")
                record["attempts"] = int(record.get("attempts") or 0) + (0 if dry else 1)
                record["last_attempt"] = datetime.now().isoformat(timespec="seconds")
                self._store.upsert(record)
                result = fetcher.fill(
                    record, dry_run=dry,
                    progress=lambda message, p=path: self._store.append_task_log(p, message),
                )
                record["last_result"] = f"{result.get('status')} {result.get('reason') or ''}".strip()[:200]
                # 把搜索/候选/结果整理成逐条日志，替代只记一行 last_result
                self._store.append_task_log(
                    path,
                    "搜索：{} 个来源有结果，{} 个候选可判定为中文".format(
                        sum(1 for item in (result.get("providers") or []) if item.get("ok")),
                        int(result.get("usable") or 0),
                    ),
                )
                for candidate in (result.get("candidates") or [])[:3]:
                    self._store.append_task_log(
                        path,
                        "候选 · {} · {}（{}）".format(
                            candidate.get("provider") or "未知",
                            str(candidate.get("title") or "")[:60],
                            candidate.get("reason") or candidate.get("site_name") or "",
                        ),
                    )
                if result.get("written"):
                    record["has_chinese"] = True
                    record["chinese_source"] = f"{result.get('provider') or ''} 下载"
                    record["checked_at"] = datetime.now().isoformat(timespec="seconds")
                    # AI 译文与人工中文字幕分开标记：海报徽标与列表标签都据此区分
                    if result.get("ai_translated"):
                        record["ai_subtitle"] = True
                        record["ai_translated_at"] = datetime.now().isoformat(timespec="seconds")
                        record["ai_provider"] = str(result.get("provider") or "")
                        record["chinese_source"] = "AI 翻译"
                    else:
                        record["ai_subtitle"] = False
                    written += 1
                    written_paths.append(str(record.get("path") or ""))
                    self._store.update_task(
                        path, status=QUEUE_STATUS_DONE, error="",
                        provider=str(result.get("provider") or ""),
                        ai=bool(result.get("ai_translated")),
                        downloads=int((queue_tasks.get(path) or {}).get("downloads") or 0) + 1,
                    )
                    source_note = "AI 翻译" if result.get("ai_translated") else f"来源 {result.get('provider') or '未知'}"
                    self._store.append_task_log(path, f"已写入字幕（{source_note}）")
                elif dry:
                    # 预演不改状态，保持原样等待真实执行
                    self._store.update_task(path, status=QUEUE_STATUS_WAITING)
                else:
                    failed = str(result.get("status") or "") != "已写入"
                    reason_text = str(result.get("reason") or "")
                    # 把「搜到过但都不是中文」的时间记下来，作为 X 天门槛的计时起点
                    if "不是中文字幕" in reason_text:
                        record["last_non_chinese_at"] = datetime.now().isoformat(timespec="seconds")
                    self._store.update_task(
                        path,
                        status=QUEUE_STATUS_FAILED if failed else QUEUE_STATUS_WAITING,
                        error=reason_text[:200] if failed else "",
                    )
                    if failed:
                        self._store.append_task_log(
                            path, f"失败：{reason_text or result.get('status') or ''}", level="ERROR",
                        )
                # AI 用量已变化：落盘并让前端缓存失效
                if result.get("ai_translated"):
                    self._on_ai_finished()
                self._store.upsert(record)
                self._store.add_history({
                    "at": datetime.now().isoformat(timespec="seconds"),
                    "video": record.get("name"),
                    "path": record.get("path"),
                    "title": record.get("title"),
                    "status": result.get("status"),
                    "reason": result.get("reason"),
                    "provider": result.get("provider") or "",
                    "written": bool(result.get("written")),
                    "candidates": result.get("candidates") or [],
                })
                if index % 5 == 0 or index == len(targets):
                    self._store.save()
                if index < len(targets):
                    time.sleep(max(0, int(self._config.get("interval_seconds") or 10)))
            # 补齐完成后按需自动调轴：只对本次新写入的字幕做，且只应用高置信度结果
            timeline_result = {}
            if written_paths and self._config.get("fix_time_line"):
                timeline_result = self._auto_fix_timeline(written_paths)
            # 字幕落地后通知媒体服务器刷新该条目，否则要等它下次全库扫描才认
            if written and self._config.get("refresh_after_save", True) and self._config.get("media_servers"):
                try:
                    from .mediaserver import MediaServerRefresher

                    refreshed = MediaServerRefresher().refresh_paths(written_paths)
                    logger.info(f"字幕补齐：已请求媒体服务器刷新 {refreshed.get('refreshed')}/{refreshed.get('requested')} 个条目")
                except Exception as err:
                    logger.warning(f"字幕补齐：刷新媒体服务器失败 {err}")
            if self._notifier and self._config.get("notify"):
                self._notify_fill_result(written, len(targets), dry, timeline_result)
            self._store.meta("last_fill_at", datetime.now().isoformat(timespec="seconds"))
            self._store.update_progress(running=False, finished_at=datetime.now().isoformat(timespec="seconds"))
            self._store.save()
            return {"success": True, "processed": len(targets), "written": written, "dry_run": dry,
                    "elapsed": int(time.time() - started), "timeline": timeline_result}
        except Exception as err:
            logger.error(f"字幕补齐：补齐失败 {err}")
            self._store.update_progress(running=False, error=str(err)[:200])
            return {"success": False, "message": str(err)[:200]}
        finally:
            with self._lock:
                self._fill_running = False

    # ------------------------------------------------------------------
    # 状态视图
    # ------------------------------------------------------------------

    def _scoped_records(self) -> List[Dict[str, Any]]:
        """
        当前选中目录下的记录。

        取消勾选的目录（如不再扫描剧集）不应继续出现在总览与媒体库列表里，
        否则旧数据会一直挂着，让人以为还在处理。

        :return: 记录列表
        """
        records = self._store.records()
        roots_cfg = [str(item).rstrip("/") for item in (self._config.get("paths") or []) if str(item).strip()]
        if roots_cfg:
            prefixes = tuple(root + "/" for root in roots_cfg)
            records = [item for item in records if str(item.get("path") or "").startswith(prefixes)]
        # 封装中间产物不算影片（旧记录里可能还留着，比如 xxx.remuxing.mkv）
        records = [item for item in records
                   if ".remuxing." not in str(item.get("path") or "").lower()]
        # 只保留磁盘上真实存在的视频：原盘转封装后 .iso 被删掉，但记录还留着，
        # 会让同一部片看起来有两个「版本」（实际只有一个文件）。
        # 每次统计都做一次存在性检查，成本远低于全盘扫描。
        return [item for item in records if Path(str(item.get("path") or "")).is_file()]

    def _skip_specials(self) -> bool:
        """
        是否不统计剧集第 0 季 / 特殊季的字幕缺口。

        :return: 是否跳过
        """
        return bool((self._config or {}).get("skip_specials", False))

    @staticmethod
    def _is_special(item: Dict[str, Any]) -> bool:
        """
        该记录是否属于剧集的第 0 季（Specials / 特别篇 / 特殊季）。

        :param item: 扫描记录
        :return: 是否特殊季
        """
        return str(item.get("kind") or "") == "tv" and int(item.get("season") or 0) == 0

    def overview(self) -> Dict[str, Any]:
        """
        总览数据：记录统计、来源使用量、最近历史。

        :return: 总览字典
        """
        records = self._scoped_records()
        if self._skip_specials():
            # 只影响统计口径：媒体库里照常展示，只是不算缺口、不进队列
            records = [item for item in records if not self._is_special(item)]
        gaps = [item for item in records if not item.get("has_chinese")]
        by_source: Dict[str, int] = {}
        for item in records:
            if item.get("has_chinese"):
                key = str(item.get("chinese_source") or "未知")
                by_source[key] = by_source.get(key, 0) + 1

        def is_episode(item: Dict[str, Any]) -> bool:
            """季度大于 0 视为剧集（电影记为第 0 季）。"""
            return int(item.get("season") or 0) > 0

        # 按电影 / 剧集拆开统计：电影论「部」（同标题同年份去重），剧集论「集」。
        # 同一部电影可能同时在「缺口」和「已满足」两侧有版本，
        # 因此先把该片归到「已满足」（只要有一个版本有中字就算满足），
        # 保证「缺 + 已满足 = 总数」三者自洽。
        def movie_key(item: Dict[str, Any]) -> str:
            """
            电影去重键：所在目录 + 标题 + 年份。

            按以下规则认定「一部电影」：
            1) .remuxing. 等封装中间产物不计入（扫描阶段已跳过）
            2) 同名不同年份 → 不同的电影，年份进键
            3) 同名不同目录 → 不同的电影，目录进键
            4) 同一目录下的多个视频（原盘 + 重封装）与多个 nfo（旧文件未清理）只算一部，
               因此键里不含文件名与 nfo 数量
            """
            video = Path(str(item.get("path") or ""))
            folder = str(video.parent)
            # 年份优先用目录名解析：记录里的 year 可能来自旧版本的文件名误判
            # （如 `xxx 1080p PCM.iso` 被当成 1961 年），会让同目录的两个封装算成两部
            year = ""
            found = _YEAR_IN_DIR.search(video.parent.name)
            if found:
                year = found.group(1)
            else:
                year = str(item.get("year") or "")
            return f"{folder}::{item.get('title') or ''}::{year}"

        ok_movie_keys = {movie_key(item) for item in records
                         if not is_episode(item) and item.get("has_chinese")}
        all_movie_keys = {movie_key(item) for item in records if not is_episode(item)}
        gap_movie_keys = all_movie_keys - ok_movie_keys

        movie_records = [item for item in records if not is_episode(item)]
        episode_records = [item for item in records if is_episode(item)]
        gap_episodes = [item for item in gaps if is_episode(item)]
        ok_episodes = [item for item in episode_records if item.get("has_chinese")]
        return {
            "total": len(records),
            "gaps": len(gaps),
            "satisfied": len(records) - len(gaps),
            # 分项统计：电影按部（去重），剧集按集
            "total_movies": len(all_movie_keys),
            "total_episodes": len(episode_records),
            "gap_movies": len(gap_movie_keys),
            "gap_episodes": len(gap_episodes),
            "ok_movies": len(ok_movie_keys),
            "ok_episodes": len(ok_episodes),
            "total_size": sum(int(item.get("size") or 0) for item in gaps),
            "by_source": by_source,
            "meta": self._store.meta(),
            "progress": self._store.progress(),
            "providers": self._limiter.snapshot(self._config.get("providers") or {}),
            "history": self._store.history()[:30],
            "queue": self._queue_view(),
            # 队列长度：与「缺口」口径不同 ——
            #   缺口 N 部 = 按「目录+标题+年份」去重后的影片数
            #   队列 M 条 = 待下载的文件条数（一部片有多个版本/分卷时会出现多条）
            "queue_count": len(self._queue_view()),
        }

    def library(self, keyword: str = "", only_gaps: bool = True, page: int = 1, size: int = 50) -> Dict[str, Any]:
        """
        库视图：分页列出视频与字幕状态。

        :param keyword: 关键字过滤
        :param only_gaps: 只看缺口
        :param page: 页码（从 1 开始）
        :param size: 每页数量
        :return: 分页结果
        """
        records = self._scoped_records()
        key = (keyword or "").strip().lower()
        if key:
            records = [item for item in records if key in f"{item.get('title')} {item.get('name')}".lower()]
        if only_gaps:
            records = [item for item in records if not item.get("has_chinese")]
        records.sort(key=lambda item: (item.get("category") or "", item.get("title") or ""))
        total = len(records)
        start = max(0, (int(page) - 1)) * int(size)
        return {"total": total, "page": int(page), "size": int(size), "items": records[start:start + int(size)]}

    def _queue_view(self, limit: int = 0) -> List[Dict[str, Any]]:
        """
        下载队列视图：按「部」展示待下载影片。

        与总览口径保持一致：同一部片的多卷（CD1/CD2、Disc1/Disc2）
        合并为一行，一部片只算一条待处理。多卷各自的路径放在 files 里，
        下载线程仍然会逐个文件补齐（每卷都需要一份字幕）。

        :param limit: 最多返回多少部，0 表示全部
        :return: 队列列表
        """
        pending = self._store.queue()
        # 队列项按路径索引，用于给聚合行补状态、优先级与日志
        queue_tasks = {str(task.get("path") or ""): task for task in pending}
        # 按「部」聚合：同一部片的多卷合并成一条
        grouped: Dict[str, Dict[str, Any]] = {}
        order: List[str] = []
        # 同一路径可能被重复入队，先按路径去重，避免同一文件被算成「2 卷」
        seen_paths: set = set()
        for item in pending:
            path = str(item.get("path") or "")
            if not path or path in seen_paths:
                continue
            # 队列里可能残留已删除文件的旧任务（如已经移除的 .iso），不展示也不处理
            if not Path(path).is_file():
                continue
            seen_paths.add(path)
            record = self._store.record(path) or {}
            group_key = self._movie_group_key(record or {"path": path})
            row = grouped.get(group_key)
            if row is None:
                grouped[group_key] = {
                    "path": path,
                    # 展示名优先用「标题 (年份)」，多卷时不会带上具体某一卷的文件名
                    "name": record.get("title") or item.get("title") or Path(path).stem,
                    "title": item.get("title") or record.get("title") or "",
                    "category": record.get("category") or "",
                    "attempts": int(record.get("attempts") or 0),
                    "last_attempt": record.get("last_attempt") or "",
                    "last_result": record.get("last_result") or "",
                    "added_at": item.get("added_at") or "",
                    "files": [path],
                }
                order.append(group_key)
            else:
                row["files"].append(path)
                row["attempts"] = max(row["attempts"], int(record.get("attempts") or 0))
        # 只有真正由分卷标记（CD1/CD2、Disc1/Disc2）拆开的文件才叫「N 卷」，
        # 同一部片的其他情况（如原盘 + 压制）标成「N 个文件」，避免误标
        for row in grouped.values():
            files: List[str] = row.get("files") or []
            # 任务状态/优先级/日志取自队列项（同一部片取首个任务）
            task = queue_tasks.get(str(row.get("path") or "")) or {}
            row["status"] = task.get("status") or QUEUE_STATUS_WAITING
            row["status_text"] = QUEUE_STATUS_LABELS.get(row["status"], row["status"])
            row["priority"] = int(task.get("priority", QUEUE_PRIORITY_DEFAULT))
            row["created_at"] = task.get("created_at") or ""
            row["updated_at"] = task.get("updated_at") or ""
            row["error"] = task.get("error") or ""
            row["downloads"] = int(task.get("downloads") or 0)
            row["retries"] = int(row.get("attempts") or 0)
            row["ignored"] = bool(task.get("ignored"))
            row["ai"] = bool(record.get("ai_subtitle"))
            row["logs"] = list(task.get("logs") or [])
            if len(files) <= 1:
                continue
            parts = {_PART_MARKER.search(Path(path).stem) for path in files}
            numbered = [match for match in parts if match]
            base = row.get("name") or ""
            if numbered and len(numbered) == len(files):
                row["name"] = f"{base}（{len(files)} 卷）"
            else:
                row["name"] = f"{base}（{len(files)} 个文件）"
            row["multi"] = True
        rows = [grouped[key] for key in order]
        # 用历史结果修正队列行：队列项可能因重新入队退回 waiting，
        # 但历史里已经有明确结论，这时以历史为准，否则界面看不到已完成/失败
        by_path = {str(row.get("path") or ""): row for row in rows}
        known = set(by_path)
        for entry in self._store.history()[:200]:
            path = str(entry.get("path") or entry.get("video") or "")
            if not path:
                continue
            written = bool(entry.get("written"))
            # 历史里「未写入」只代表那一次没成功，不等于终态失败：
            # 还有重试机会的按「待重试」展示，否则状态整体改成失败会误导人
            status = QUEUE_STATUS_DONE if written else QUEUE_STATUS_RETRY
            existing = by_path.get(path)
            if existing is not None:
                # 队列里已有该条：只在它还处于 waiting 时用历史结论覆盖
                if str(existing.get("status") or "") == QUEUE_STATUS_WAITING:
                    existing["status"] = status
                    existing["status_text"] = QUEUE_STATUS_LABELS.get(status, "")
                    existing["error"] = "" if written else str(entry.get("reason") or "")[:200]
                    existing["updated_at"] = entry.get("at") or existing.get("updated_at") or ""
                    if written:
                        existing["downloads"] = max(int(existing.get("downloads") or 0), 1)
                    existing["logs"] = list(existing.get("logs") or []) + (
                        list(entry.get("logs") or []) or [{
                            "at": str(entry.get("at") or "").replace("T", " "),
                            "level": "INFO" if written else "ERROR",
                            "message": "来自历史记录（无过程日志）：已写入字幕（来源 {}）".format(
                                entry.get("provider") or "未知") if written
                                       else "来自历史记录（无过程日志）：{} {}".format(
                                           entry.get("status") or "", entry.get("reason") or "").strip(),
                        }]
                    )
                continue
            known.add(path)
            rows.append({
                "path": path,
                "title": entry.get("title") or Path(path).stem,
                "name": Path(path).name,
                "category": "",
                "files": [path],
                "attempts": 0,
                "status": status,
                "status_text": QUEUE_STATUS_LABELS.get(status, ""),
                "priority": QUEUE_PRIORITY_DEFAULT,
                "created_at": entry.get("at") or "",
                "updated_at": entry.get("at") or "",
                "error": "" if written else str(entry.get("reason") or "")[:200],
                "downloads": 1 if written else 0,
                "retries": 0,
                "ignored": False,
                "ai": bool(entry.get("ai")),
                # 历史条目自带过程日志时直接用；老记录没有日志才退回一条结论说明
                "logs": list(entry.get("logs") or []) or [{
                    "at": str(entry.get("at") or "").replace("T", " "),
                    "level": "INFO" if written else "ERROR",
                    "message": "来自历史记录（无过程日志）：已写入字幕（来源 {}）".format(
                        entry.get("provider") or "未知") if written
                               else "来自历史记录（无过程日志）：{} {}".format(
                                   entry.get("status") or "", entry.get("reason") or "").strip(),
                }],
                "from_history": True,
            })
        if limit and limit > 0:
            rows = rows[:limit]
        return rows

    @staticmethod
    def _movie_group_key(record: Dict[str, Any]) -> str:
        """
        队列聚合键：目录 + 标题 + 年份（与总览「部数」口径一致）。

        :param record: 扫描记录
        :return: 聚合键
        """
        video = Path(str(record.get("path") or ""))
        found = _YEAR_IN_DIR.search(video.parent.name)
        year = found.group(1) if found else str(record.get("year") or "")
        return f"{video.parent}::{record.get('title') or ''}::{year}"

    def queue_count(self) -> int:
        """
        当前待下载影片「部数」（多卷合并为一部）。

        :return: 待下载部数
        """
        return len(self._queue_view())
