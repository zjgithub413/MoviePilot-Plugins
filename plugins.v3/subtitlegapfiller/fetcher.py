"""字幕补齐执行：搜索 → 择优 → 下载 → 校验 → 落盘，所有下载都经过限流器。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.log import logger

from .providers import Candidate, NetClient, ProviderHub, RateLimiter
from .ranking import (MultiSubtitleSelector, Ranker, candidate_format, episode_conflict,
                      episode_matches, normalize_lang_bucket, parse_episode,
                      subtitle_suffix, subtitle_target)
from .scanner import extract_embedded_subtitle, pick_embedded_source_track

SUBTITLE_EXTS = {
    ".srt", ".ass", ".ssa", ".vtt", ".sbv", ".sub", ".webvtt",
    ".dfxp", ".idx", ".sami", ".smi", ".sup", ".ttml",
}

# 手动检索的兜底超时（秒）：到点返回已拿到的结果，避免请求无限挂起。
# 要略大于来源层自己的兜底（45 秒），让来源层先收口并标注超时来源，
# 而不是外层先掐断、把已经拿到的来源结果也丢掉
MANUAL_SEARCH_TIMEOUT = 55


class Fetcher:
    """面向单个视频的字幕补齐执行器。"""

    def __init__(self, config: Dict[str, Any], *, detector: Any, net: NetClient,
                 limiter: RateLimiter) -> None:
        """
        构造执行器。

        :param config: 插件配置
        :param detector: 中文字幕判定器
        :param net: HTTP 客户端
        :param limiter: 限流器
        """
        self._config = config
        self._detector = detector
        self._net = net
        self._selector = MultiSubtitleSelector(config)
        # 搜索结果缓存：同一部片（含分卷）在一次补齐中只搜一次
        self._search_cache: Dict[str, Any] = {}
        self._limiter = limiter
        self._hub = ProviderHub(config, net, limiter)
        self._ranker = Ranker(config)
        # AI 翻译：由上层注入翻译器与用量记录；候选不是中文时用它兜底
        self._translator = None
        self._ai_usage: Dict[str, Any] = {}
        self._ai_notify: Optional[Callable[[str], None]] = None
        self._ai_eligible: Optional[Callable[[Dict[str, Any]], bool]] = None
        self._ai_finished: Optional[Callable[[], None]] = None
        self._ai_record: Optional[Dict[str, Any]] = None
        self._ai_done_count = 0
        # 手动检索的候选缓存：{session_id: {path, at, candidates}}
        self._manual_sessions: Dict[str, Dict[str, Any]] = {}
        # 手动检索任务：{task_id: {state, at, result, error}}，前端轮询它取结果
        self._manual_tasks: Dict[str, Dict[str, Any]] = {}

    def fill(self, record: Dict[str, Any], *, dry_run: bool = True,
             progress: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
        """
        对单个视频补齐中文字幕。

        :param record: 扫描记录
        :param dry_run: 只搜索不写文件
        :param progress: 进度回调，用于把每一步写进任务日志
        :return: 结果（status/written/reason/candidates/provider）
        """
        def notify(message: str) -> None:
            """回调进度，回调本身出错不影响补齐流程。"""
            if progress is None:
                return
            try:
                progress(message)
            except Exception:
                pass

        # AI 翻译的过程日志与补齐主流程共用同一个回调
        self._ai_notify = notify
        # 当前记录的 AI 资格由 X 天规则判定，记录本身也交给判定函数
        self._ai_record = record

        video = Path(str(record.get("path") or ""))
        if not video.is_file():
            return {"status": "失效", "written": False, "reason": "视频文件不存在"}
        # 用 MoviePilot 的 TMDB 补全英文原名/年份/IMDb，字幕站按英文或 IMDb 搜命中率更高
        record = self._enrich_with_tmdb(record)
        # 同一部电影的分卷（CD1/CD2）共用一次搜索结果：
        # 分卷各自的字幕是同一份，重复搜索既慢又浪费站点配额。
        search_key = self._search_key(record)
        cached = self._search_cache.get(search_key)
        if cached is not None:
            candidates, statuses = cached
            logger.info(f"字幕补齐：{video.name} 复用同片搜索结果（{len(candidates)} 个候选）")
            notify(f"复用同片搜索结果（{len(candidates)} 个候选）")
        else:
            notify("开始搜索字幕来源")
            candidates, statuses = self._hub.search(record)
            self._search_cache[search_key] = (candidates, statuses)
            notify(f"搜索完成：{len(candidates)} 个候选")
        ranked = self._ranker.rank(candidates)
        base = {
            "video": str(video),
            "providers": statuses,
            "found": len(candidates),
            "usable": len(ranked),
            "candidates": [item.brief() for item in ranked[:5]],
        }
        if not ranked:
            return {**base, "status": "无结果", "written": False,
                    "reason": "没有可判定为中文的候选" if candidates else "各来源均无结果"}
        if dry_run:
            best = ranked[0]
            notify(f"预演：首选 {best.provider} / {best.site_name or best.title[:40]}")
            return {**base, "status": "预演", "written": False,
                    "reason": f"首选 {best.provider} / {best.site_name or best.title[:40]}"}
        # 按「自动多字幕处理」模式决定要入库的候选（best 只取一条，其余按语言各取最优）
        wanted = self._selector.select(ranked)
        # best 模式只选出 1 条：首候选下载失败或判成非中文就直接整片记失败，
        # 后面十几个候选根本没试过。这里按排序把候选排成回退序列，逐个尝试。
        attempts = list(wanted)
        tried_ids = {id(item) for item in attempts}
        attempts.extend(item for item in ranked if id(item) not in tried_ids)
        max_attempts = int(self._config.get("max_download_attempts") or 5)
        max_attempts = max(1, max_attempts)
        saved_items: List[Dict[str, Any]] = []
        failed_items: List[str] = []
        last_reason = ""
        skipped_providers: set = set()
        saved_providers: set = set()
        for candidate in attempts:
            if self._stop_requested() or len(failed_items) >= max_attempts:
                break
            if candidate.provider in skipped_providers:
                continue
            if str(candidate.provider) in saved_providers:
                continue
            # 候选明确属于别的季/别的集：不下，避免把第二季字幕存成第一季第一集
            if episode_conflict(video, f"{candidate.title} {candidate.file_name}"):
                reason = f"{candidate.provider} 候选是别的季/集（{str(candidate.title)[:40]}），已跳过"
                notify(reason)
                failed_items.append(reason)
                last_reason = reason
                continue
            notify(f"下载并校验候选：{candidate.provider} / {candidate.site_name or candidate.title[:40]}")
            result = self._apply(candidate, video, ranked_others=None,
                                 multi=len(wanted) > 1)
            if result.get("written"):
                notify(f"已写入：{Path(str(result.get('saved_path') or '')).name}")
                saved_items.append({
                    "provider": result.get("provider"),
                    "path": result.get("saved_path"),
                    "reason": result.get("reason"),
                })
                # 只取一条的「自动多字幕处理」模式下，成功一个就该收工
                if len(wanted) <= 1:
                    break
                # 多字幕模式：同一来源已成功写入，不再为它重复下载
                saved_providers.add(str(candidate.provider))
            else:
                last_reason = result.get("reason") or last_reason
                failed_items.append(f"{candidate.provider}：{last_reason}")
                notify(f"候选不可用，换下一个：{last_reason}")
                if result.get("skip_provider"):
                    skipped_providers.add(candidate.provider)
        if saved_items:
            first = saved_items[0]
            return {
                **base,
                "status": "已写入",
                "written": True,
                "reason": first.get("reason"),
                "saved_path": first.get("path"),
                "provider": first.get("provider"),
                "saved_extra": [Path(str(item["path"])).name for item in saved_items[1:]],
            }
        return {**base, "status": "失败", "written": False,
                "reason": last_reason or "候选均不可用",
                "tried": failed_items[:max_attempts]}

    @staticmethod
    def _stop_requested() -> bool:
        """
        是否收到停止信号（补齐可被中断）。

        :return: 是否停止
        """
        return False

    # ------------------------------------------------------------------
    # 下载与落盘
    # ------------------------------------------------------------------

    def _apply(self, candidate: Candidate, video: Path,
               ranked_others: Optional[List[Candidate]] = None,
               multi: bool = False, manual: bool = False) -> Dict[str, Any]:
        """
        下载并落盘单个候选。

        :param candidate: 候选
        :param video: 视频路径
        :param manual: 是否属于「手动下载」，额度与自动补齐分开计
        :return: 结果
        """
        provider_conf = (self._config.get("providers") or {}).get(candidate.provider) or {}
        limit_key = "manual_daily_limit" if manual else "daily_download_limit"
        limit = int(provider_conf.get(limit_key) or -1)
        if self._limiter.over_limit(candidate.provider, limit, manual=manual):
            scope = "手动下载" if manual else "自动下载"
            return {"status": "跳过", "written": False,
                    "reason": f"{candidate.provider} 已到当日{scope}上限",
                    "provider": candidate.provider, "skip_provider": True}
        work = Path(self._config.get("_work_dir") or "/config/temp") / f"gapfiller_{uuid.uuid4().hex[:8]}"
        work.mkdir(parents=True, exist_ok=True)
        try:
            if hasattr(self._net, "clear_last_error"):
                self._net.clear_last_error()
            payload = self._download(candidate, provider_conf)
            if not payload:
                failures = self._limiter.failure(candidate.provider)
                detail = ""
                if hasattr(self._net, "describe_last_error"):
                    detail = str(self._net.describe_last_error() or "")
                return {"status": "失败", "written": False, "provider": candidate.provider,
                        "reason": f"{candidate.provider} 下载失败（{detail or '原因未知'}）",
                        "skip_provider": self._should_switch_provider(
                            candidate.provider, "下载失败", failures)}
            self._limiter.consume(candidate.provider, manual=manual)
            try:
                files = self._extract(candidate, payload, work)
            except RuntimeError as err:                return {"status": "失败", "written": False, "reason": str(err)[:200]}
            if not files:
                return {"status": "失败", "written": False, "reason": "压缩包内没有字幕文件"}
            chosen = self._pick_chinese(files, video)
            if chosen is None:
                # AI 翻译兜底：候选本身不是中文时，挑内容最长的一条译成中文再落盘，
                # 而不是把这份候选直接判死（否则只能等下一个来源碰运气）。
                ai_result = self._translate_candidate(files, video, candidate)
                if ai_result.get("written"):
                    return {
                        "status": "已写入", "written": True,
                        "reason": ai_result.get("target_name") or "",
                        "saved_path": ai_result.get("target"),
                        "provider": candidate.provider,
                        "saved_format": candidate_format(candidate),
                        "ai_translated": True,
                        "ai_meta": ai_result.get("meta") or {},
                    }
                detail = str(getattr(self, "_reject_detail", "") or "")
                if ai_result.get("reason"):
                    detail = f"{detail}；AI 翻译：{ai_result.get('reason')}" if detail else f"AI 翻译：{ai_result.get('reason')}"
                return {"status": "失败", "written": False,
                        "reason": f"下载内容不是中文字幕（{detail}）" if detail else "下载内容不是中文字幕",
                        "provider": candidate.provider, "skip_provider": False}
            bucket = normalize_lang_bucket(candidate.language, candidate.title) or "chi"
            suffix = subtitle_suffix(int(self._config.get("sub_name_formatter") or 0), bucket,
                                     candidate.language, candidate.provider)
            if multi and int(self._config.get("sub_name_formatter") or 0) == 2:
                # 「与视频同名」模式下多字幕会撞名，退化成带语言后缀
                suffix = f".{bucket}"
            target = subtitle_target(video, suffix, chosen.suffix)
            if target.exists() and not self._config.get("overwrite"):
                target = target.with_name(f"{target.stem}.{uuid.uuid4().hex[:4]}{target.suffix}")
            shutil.move(str(chosen), str(target))
            # 字幕落地后按配置处理编码与繁简（只处理新下载的，不动已有外挂字幕）
            self._process_text(target)
            saved = [target]
            # 保留整季/整片缓存：把本次下载到的全部候选字幕另存一份，
            # 便于事后复查“选错了没”，同一来源再次需要时也能直接复用
            if self._config.get("save_full_season_tmp_subtitles"):
                self._keep_download_cache(video, files, candidate)
            # 保存多个来源的 Top1：其余来源各取最优候选再下一次，命名加来源区分
            if self._config.get("save_multi_sub"):
                saved.extend(self._save_extra_sources(ranked_others, video, bucket, chosen.suffix))
            return {"status": "已写入", "written": True, "reason": target.name,
                    "saved_path": str(target), "provider": candidate.provider,
                    "saved_format": candidate_format(candidate),
                    "saved_extra": [item.name for item in saved[1:]]}
        except Exception as err:
            logger.warning(f"字幕补齐：写入失败 {video.name} {err}")
            return {"status": "失败", "written": False, "reason": str(err)[:200]}
        finally:
            shutil.rmtree(work, ignore_errors=True)


    def _save_extra_sources(self, candidates: Optional[List[Candidate]], video: Path, bucket: str,
                           ext: str) -> List[Path]:
        """
        保存其它来源的 Top1 字幕，文件名带来源标识以便区分。

        :param candidates: 其余候选（已按得分排序）
        :param video: 视频
        :param bucket: 语言桶
        :param ext: 字幕扩展名（带点）
        :return: 已保存的路径列表
        """
        saved: List[Path] = []
        seen_providers = set()
        for item in candidates or []:
            provider = str(item.provider or "")
            if not provider or provider in seen_providers:
                continue
            seen_providers.add(provider)
            if len(saved) >= 2:      # 最多再存 2 个来源，避免目录里堆一堆字幕
                break
            provider_conf = (self._config.get("providers") or {}).get(provider) or {}
            limit = int(provider_conf.get("daily_download_limit") or -1)
            if self._limiter.over_limit(provider, limit):
                continue
            work = Path(self._config.get("_work_dir") or "/config/temp") / f"gapfiller_x_{uuid.uuid4().hex[:8]}"
            work.mkdir(parents=True, exist_ok=True)
            try:
                payload = self._download(item, provider_conf)
                if not payload:
                    continue
                self._limiter.consume(provider)
                files = self._extract(item, payload, work)
                chosen = self._pick_chinese(files, video) if files else None
                if chosen is None:
                    continue
                target = video.parent / f"{video.stem}.{bucket}.{provider}{ext}"
                if target.exists():
                    continue
                shutil.move(str(chosen), str(target))
                saved.append(target)
            except Exception as err:
                logger.debug(f"字幕补齐：保存额外来源失败 {provider} {err}")
            finally:
                shutil.rmtree(work, ignore_errors=True)
        return saved

    def _keep_download_cache(self, video: Path, files: List[Path], candidate: Candidate) -> None:
        """
        保留下载到的原始字幕文件，便于复查与复用。

        目录结构：<缓存根>/<视频名>/<来源>/<原文件名>，同名文件不重复写。

        :param video: 视频路径
        :param files: 本次解压出的全部字幕文件
        :param candidate: 命中的候选
        """
        try:
            root = Path(self._config.get("_work_dir") or "/config/temp") / "subtitlegapfiller_raw"
            provider = str(candidate.provider or "unknown")
            folder = root / video.stem[:120] / provider
            folder.mkdir(parents=True, exist_ok=True)
            for item in files:
                target = folder / item.name
                if target.exists():
                    continue
                shutil.copy2(item, target)
                # 同时落一份候选信息，方便判断当初为什么选了它
                meta = folder / f"{item.name}.json"
                if not meta.exists():
                    meta.write_text(json.dumps({
                        "provider": provider,
                        "title": candidate.title,
                        "language": candidate.language,
                        "url": candidate.url,
                        "video": str(video),
                    }, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as err:
            logger.debug(f"字幕补齐：保留下载缓存失败 {err}")

    def translate_embedded(self, record: Dict[str, Any],
                           progress: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
        """
        抽取内封的非中文字幕并译成外挂中文。

        找不到可抽取的文本轨（如 PGS 图形字幕）时如实返回原因，不做 OCR。

        :param record: 扫描记录
        :param progress: 进度回调
        :return: 结果（status / written / reason / saved_path）
        """

        def notify(message: str) -> None:
            """把每一步写进任务日志。"""
            if progress is None:
                return
            try:
                progress(message)
            except Exception:
                pass

        translator = getattr(self, "_translator", None)
        if translator is None or not translator.enabled():
            return {"status": "跳过", "written": False, "reason": "内封 AI 翻译未启用"}
        translator.refresh(self._config, getattr(self, "_ai_usage", None))
        if not translator.in_window():
            return {"status": "跳过", "written": False,
                    "reason": f"不在翻译时间窗内（{translator.windows_text()}）"}
        if translator.quota_left() == 0:
            return {"status": "跳过", "written": False, "reason": "今日 AI 翻译额度已用完"}
        video = Path(str(record.get("path") or ""))
        if not video.is_file():
            return {"status": "失效", "written": False, "reason": "视频文件不存在"}
        work = Path(self._config.get("_work_dir") or "/config/temp") / f"gaptr_{uuid.uuid4().hex[:8]}"
        work.mkdir(parents=True, exist_ok=True)
        try:
            track = pick_embedded_source_track(video)
            if not track:
                return {"status": "失败", "written": False,
                        "reason": "内封字幕没有可抽取的文本轨（图形字幕需 OCR，未支持）"}
            notify(f"内封字幕：抽取第 {track.get('index')} 轨（{track.get('language') or '未知语言'}）")
            source = work / f"embedded{track.get('ext') or '.srt'}"
            if not extract_embedded_subtitle(video, track, source):
                return {"status": "失败", "written": False, "reason": "抽取内封字幕失败"}
            try:
                probe = self._detector.classify(source.read_bytes())
            except OSError as err:
                return {"status": "失败", "written": False, "reason": f"读取内封字幕失败：{err}"}
            if probe.get("is_chinese"):
                return {"status": "跳过", "written": False, "reason": "内封字幕本身就是中文"}
            target = self._ai_target(video, source.suffix.lower())
            result = translator.translate_file(source, target, notify=notify)
            if not result.get("written"):
                return {"status": "失败", "written": False, "reason": result.get("reason") or "AI 翻译失败"}
            return {"status": "已写入", "written": True, "reason": target.name,
                    "saved_path": str(target), "provider": "内封字幕+AI",
                    "ai_translated": True,
                    "ai_meta": {"blocks": result.get("blocks"), "chars": result.get("chars"),
                                "lines": result.get("lines"), "source": source.name}}
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def submit_manual_search(self, record: Dict[str, Any], season: int = 0, episode: int = 0) -> Dict[str, Any]:
        """
        提交一次手动检索，立即返回任务号，由前端轮询结果。

        检索要并发访问十几个站点，通常 20~60 秒；同步等待会被反向代理
        当成超时直接返回 504，所以改成后台跑、前端轮询。

        :param record: 扫描记录
        :param season: 指定季号（0 表示按记录自身）
        :param episode: 指定集号（同上）
        :return: 任务号
        """
        task_id = uuid.uuid4().hex[:12]
        self._manual_tasks[task_id] = {"state": "running", "at": time.time(),
                                       "result": None, "error": ""}
        # 只保留最近 20 个任务，旧的自然淘汰
        if len(self._manual_tasks) > 20:
            oldest = sorted(self._manual_tasks.items(), key=lambda item: item[1]["at"])[:5]
            for key, _ in oldest:
                self._manual_tasks.pop(key, None)

        def _worker() -> None:
            """后台执行检索并写回结果。"""
            try:
                result = self.manual_search(record, season=season, episode=episode)
                self._manual_tasks[task_id] = {"state": "done", "at": time.time(),
                                               "result": result, "error": ""}
            except Exception as err:  # noqa: BLE001
                self._manual_tasks[task_id] = {"state": "failed", "at": time.time(),
                                               "result": None,
                                               "error": f"{type(err).__name__}: {err}"}

        threading.Thread(target=_worker, daemon=True, name="sgf-manual-search").start()
        return {"ok": True, "task": task_id}

    def submit_manual_search_multi(self, records: List[Dict[str, Any]], season: int = 0) -> Dict[str, Any]:
        """
        整季检索：对该季每一集分别检索，再把结果合并成一个列表。

        字幕站的剧集资源按集索引，所以「全部集」必须逐集去搜；
        只搜一次（不带集号）几乎必然空手而归。

        :param records: 该季的各集记录
        :param season: 季号
        :return: 任务号
        """
        task_id = uuid.uuid4().hex[:12]
        self._manual_tasks[task_id] = {"state": "running", "at": time.time(),
                                       "result": None, "error": "", "progress": ""}
        if len(self._manual_tasks) > 20:
            oldest = sorted(self._manual_tasks.items(), key=lambda item: item[1]["at"])[:5]
            for key, _ in oldest:
                self._manual_tasks.pop(key, None)

        def _worker() -> None:
            """逐集检索并合并。"""
            merged: List[Dict[str, Any]] = []
            statuses: Dict[str, Dict[str, Any]] = {}
            session_map: List[Dict[str, Any]] = []
            for index, record in enumerate(records, start=1):
                episode = int(record.get("episode") or 0)
                self._manual_tasks[task_id]["progress"] = f"第 {episode or index} 集（{index}/{len(records)}）"
                try:
                    result = self.manual_search(record, season=season, episode=episode)
                except Exception as err:  # noqa: BLE001
                    logger.warning(f"字幕补齐：整季检索第 {episode} 集失败 {err}")
                    continue
                if not result.get("ok"):
                    continue
                session_map.append({"episode": episode, "session": result.get("session"),
                                    "path": result.get("path")})
                for status in result.get("providers") or []:
                    key = str(status.get("provider") or "")
                    bucket = statuses.setdefault(key, {"provider": key, "ok": True, "count": 0, "reason": ""})
                    bucket["count"] = int(bucket.get("count") or 0) + int(status.get("count") or 0)
                    if not status.get("ok"):
                        bucket["ok"] = False
                        bucket["reason"] = status.get("reason") or ""
                # 合并候选：同一条资源只保留一次，并记下它属于哪一集
                seen = {(str(item.get("provider")), str(item.get("title")), str(item.get("file_name")))
                        for item in merged}
                for item in result.get("items") or []:
                    key = (str(item.get("provider")), str(item.get("title")), str(item.get("file_name")))
                    if key in seen:
                        continue
                    seen.add(key)
                    row = dict(item)
                    row["episode"] = episode
                    merged.append(row)
            for order, item in enumerate(merged):
                item["index"] = order
            self._manual_tasks[task_id] = {
                "state": "done", "at": time.time(), "error": "", "progress": "",
                "result": {
                    "ok": True,
                    "session": (session_map[0]["session"] if session_map else ""),
                    "sessions": session_map,
                    "path": records[0].get("path") if records else "",
                    "count": len(merged),
                    "items": merged,
                    "providers": list(statuses.values()),
                    "partial": False,
                    "unrelated_dropped": 0,
                    "season": season,
                    "episodes_searched": len(session_map),
                },
            }

        threading.Thread(target=_worker, daemon=True, name="sgf-manual-search-multi").start()
        return {"ok": True, "task": task_id, "episodes": len(records)}

    def manual_search_status(self, task_id: str) -> Dict[str, Any]:
        """
        查询手动检索任务状态。

        :param task_id: 任务号
        :return: 状态（running / done / failed）与结果
        """
        task = self._manual_tasks.get(str(task_id or ""))
        if not task:
            return {"ok": False, "state": "missing", "reason": "检索任务不存在或已过期"}
        if task["state"] == "running":
            return {"ok": True, "state": "running", "elapsed": round(time.time() - task["at"], 1)}
        if task["state"] == "failed":
            return {"ok": False, "state": "failed", "reason": task.get("error") or "检索失败"}
        return {"ok": True, "state": "done", **(task.get("result") or {})}

    def manual_search(self, record: Dict[str, Any], season: int = 0, episode: int = 0) -> Dict[str, Any]:
        """
        手动检索：在所有启用的来源里搜一遍，把候选按评分排序返回给用户挑。

        检索不扣减每日下载额度，也不受「已到当日上限」影响；
        候选按本次检索的 session 缓存在内存里，供用户选定后直接下载。

        :param record: 扫描记录
        :param season: 指定季号（剧集检索时使用；0 表示按记录自身）
        :param episode: 指定集号（同上）
        :return: 结果（session / items / providers / reason）
        """
        video = Path(str(record.get("path") or ""))
        if not video.is_file():
            return {"ok": False, "reason": "视频文件不存在", "items": []}
        record = self._enrich_with_tmdb(dict(record))
        # 手动检索允许指定季集：用户想补哪一季哪一集就按那一集搜，
        # 检索词会带上季号，返回结果里也会标出候选是否与本集对得上
        if season:
            record["season"] = int(season)
        if episode:
            record["episode"] = int(episode)
        target_stem = video.stem
        if season or episode:
            target_season = int(record.get("season") or 0)
            target_episode = int(record.get("episode") or 0)
            target_stem = f"{video.stem} S{target_season:02d}E{target_episode:02d}"
        # 兜底超时：自动补齐与手动检索共用限流与网络，极端情况下可能长时间拿不到结果，
        # 到点先返回已拿到的来源，避免请求一直挂着（前端也能看到部分结果）
        from concurrent.futures import ThreadPoolExecutor as _Pool
        from concurrent.futures import TimeoutError as _Timeout

        pool = _Pool(max_workers=1, thread_name_prefix="sgf-manual")
        # 手动检索是交互操作，不能让人干等：来源层 45 秒兜底，外层略多留余量
        future = pool.submit(
            self._hub.search, record, ignore_daily_limit=True,
            provider_search_timeout=max(10, MANUAL_SEARCH_TIMEOUT - 10),
        )
        timed_out = False
        try:
            candidates, statuses = future.result(timeout=MANUAL_SEARCH_TIMEOUT)
        except _Timeout:
            timed_out = True
            candidates, statuses = [], [{"provider": "-", "ok": False,
                                         "reason": f"检索超时（{MANUAL_SEARCH_TIMEOUT} 秒未全部返回）", "count": 0}]
        except Exception as err:
            return {"ok": False, "reason": f"检索失败：{err}", "items": []}
        finally:
            pool.shutdown(wait=False)
        ranked = self._ranker.rank(candidates)
        session_id = uuid.uuid4().hex[:12]
        # 相关性过滤：站点按关键词模糊搜索，会混进完全不相关的片子，
        # 手动挑选时必须先剔除，否则用户得在几百条无关结果里翻
        keep_main = bool(self._config.get("manual_keep_unrelated") is True)
        related = [item for item in ranked if self._is_related(item, record)]
        unrelated = len(ranked) - len(related)
        if related:
            ranked = related
        elif not keep_main:
            ranked = []
        ranked = ranked[:200]
        self._manual_sessions[session_id] = {
            "path": str(video),
            "at": time.time(),
            "candidates": ranked,
        }
        # 只保留最近 20 次检索，旧的自然淘汰
        if len(self._manual_sessions) > 20:
            oldest = sorted(self._manual_sessions.items(), key=lambda item: item[1]["at"])[:5]
            for key, _ in oldest:
                self._manual_sessions.pop(key, None)
        items = []
        target = Path(target_stem)
        for index, candidate in enumerate(ranked):
            bucket = normalize_lang_bucket(candidate.language, candidate.title)
            # 标出候选是否与本集对得上，前端据此高亮/筛选，避免误选整季合集
            matches = episode_matches(Path(target_stem), f"{candidate.title} {candidate.file_name}")
            conflict = episode_conflict(Path(target_stem), f"{candidate.title} {candidate.file_name}")
            items.append({
                "index": index,
                **candidate.brief(),
                "format": candidate_format(candidate),
                "bucket": bucket,
                "episode_match": bool(matches),
                "episode_conflict": bool(conflict),
            })
        return {
            "ok": True,
            "session": session_id,
            "path": str(video),
            "count": len(items),
            "items": items,
            "providers": statuses,
            "partial": timed_out,
            "unrelated_dropped": unrelated,
        }

    def manual_download(self, session_id: str, index: int, record: Dict[str, Any],
                        progress: Optional[Callable[[str], None]] = None,
                        season: int = 0, episode: int = 0,
                        force: bool = False) -> Dict[str, Any]:
        """
        按用户在手动检索结果里的选择下载指定候选。

        这是用户明确的下载动作，正常计入该来源的每日额度。

        剧集保护：候选若明确属于别的季/集，默认拒绝下载并返回原因；
        用户在界面上确认「仍要下载」时可传 force=True 放行。

        :param session_id: 检索 session
        :param index: 候选下标
        :param record: 扫描记录
        :param progress: 进度回调
        :param season: 指定季号（0 表示按记录自身）
        :param episode: 指定集号（0 表示按记录自身）
        :param force: 季集不一致时是否仍然下载
        :return: 结果（status / written / saved_path / reason）
        """
        session = self._manual_sessions.get(str(session_id) or "")
        if not session:
            return {"status": "失败", "written": False, "reason": "检索结果已过期，请重新检索"}
        candidates = session.get("candidates") or []
        try:
            candidate = candidates[int(index)]
        except (IndexError, TypeError, ValueError):
            return {"status": "失败", "written": False, "reason": "无效的候选编号"}
        video = Path(str(record.get("path") or session.get("path") or ""))
        if not video.is_file():
            return {"status": "失败", "written": False, "reason": "视频文件不存在"}
        # 目标季集：显式指定优先，否则沿用视频文件名里的季集
        want_season = int(season or record.get("season") or 0)
        want_episode = int(episode or record.get("episode") or 0)
        check_name = video.stem
        if want_episode:
            check_name = f"{video.stem} S{want_season:02d}E{want_episode:02d}"
        if not force and episode_conflict(Path(check_name), f"{candidate.title} {candidate.file_name}"):
            return {
                "status": "失败",
                "written": False,
                "reason": (f"该候选属于别的季/集（{str(candidate.title)[:40]}），"
                           f"与目标 S{want_season:02d}E{want_episode:02d} 不一致，已阻止下载"),
                "episode_conflict": True,
            }
        if progress is not None:
            try:
                progress(f"手动下载：{candidate.provider} / {candidate.site_name or str(candidate.title)[:40]}")
            except Exception:
                pass
        # 手动下载：走独立的每日手动额度（manual_daily_limit），不计入自动补齐额度
        result = self._apply(candidate, video, ranked_others=None, multi=False, manual=True)
        if result.get("written"):
            result = {**result, "provider": candidate.provider}
        return result

    def _is_related(self, candidate: Candidate, record: Dict[str, Any]) -> bool:
        """
        判断候选是否与目标影片相关（手动检索用）。

        站点的模糊搜索常把同年代、同类型甚至只是关键词相近的片子一起返回，
        这里用「片名关键词命中」或「年份命中」做最低限度的相关性校验：
        命中标题里任一词、或候选名里出现目标年份，才认为可能是这部片的字幕。

        :param candidate: 候选
        :param record: 扫描记录
        :return: 是否相关
        """
        import re

        text = f"{candidate.title or ''} {candidate.file_name or ''}".lower()
        if not text.strip():
            return False
        # IMDb/TMDB 有明确对应时最可信
        extra = candidate.extra or {}
        imdb = str(record.get("imdb_id") or "").strip().lower()
        if imdb and imdb in text:
            return True
        year = str(record.get("year") or "").strip()
        title = str(record.get("title") or "")
        # 纯数字 token 没有辨识度（「12」会命中所有 2012），不参与片名匹配
        tokens = [
            t for t in re.split(r"[\s:/：·,，\-_\[\]()（）]+", title.lower())
            if len(t) >= 2 and not t.isdigit()
        ]
        hit_title = any(re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", text) for t in tokens)
        # 反向排除：目标是「王朝」，候选是「剑王朝 / 湖人王朝」这类只共享后两个字的片子。
        # 做法：目标中文名（≥3 字）是候选标题里的「一部分但前面还接着别的汉字」，
        # 且整个候选也没命中其它关键词时，判为不相关。
        def _embedded_in_longer_word(needle: str) -> bool:
            """目标名是否被包在更长的中文词里（如「王朝」出现在「剑王朝」中）。"""
            for match in re.finditer(re.escape(needle.lower()), text):
                start, end = match.start(), match.end()
                before = text[start - 1] if start > 0 else ""
                after = text[end] if end < len(text) else ""
                if ("\u4e00" <= before <= "\u9fff") or ("\u4e00" <= after <= "\u9fff"):
                    return True
            return False

        cn_title = title.strip()
        if hit_title and len(cn_title) >= 2 and _embedded_in_longer_word(cn_title):
            # 中文名只是更长中文词的一部分（剑王朝 / 湖人王朝崛起）：
            # 必须英文原名以「整词」命中才放行，且排除 Dynasty 这种被更长词
            # （Dynasties / Lakers.Dynasty）包住的情况
            alt_names = [str(record.get("original_title") or ""), str(record.get("en_title") or "")]
            alt_names += [w for w in re.split(r"[\s:/：·,，\-_]+", str(record.get("keywords") or "")) if w.isascii()]

            def _whole_word(word: str) -> bool:
                """
                英文词是否以完整单词形式出现。

                除了要求前后不是字母，还要求它不与目标原名里的更长词混淆：
                目标是 Dynasties 时，候选里的 Dynasty / Lakers.Dynasty
                （「湖人王朝」）不应算命中。
                """
                pattern = r"(?<![a-z0-9])" + re.escape(word.lower()) + r"(?![a-z0-9])"
                return bool(re.search(pattern, text))

            hit_alt = any(len(w) >= 3 and _whole_word(w) for w in alt_names)
            if not hit_alt:
                hit_title = False
        if not hit_title and any("\u4e00" <= ch <= "\u9fff" for ch in title):
            # 中文标题：整串命中，或去掉「：」后任一片段 ≥3 字命中
            segments = [s for s in re.split(r"[\s:/：·，,]+", title) if len(s) >= 3]
            hit_title = title.lower() in text or any(s.lower() in text for s in segments)
        if not hit_title:
            # 中文标题的影片，候选常常只有英文原名（12 Angry Men），用原名再校一次；
            # 扫描记录里英文原名可能落在 en_title 或 keywords
            alt = [str(record.get("original_title") or ""), str(record.get("en_title") or ""),
                   str(record.get("keywords") or "")]
            for name in alt:
                words = [
                    w for w in re.split(r"[\s:/：·,，\-_\[\]()（）]+", name.lower())
                    if len(w) >= 3 and not w.isdigit()
                ]
                # 单名单词的作品（Dynasties / Parasite）必须也能匹配：
                # 此前要求「至少 2 个词全中」，导致《王朝》的英文原名永远对不上，
                # 纯英文名的候选（Dynasties.S02E01.Puma）被整条剔除。
                if len(words) == 1 and re.search(
                        r"(?<![a-z0-9])" + re.escape(words[0]) + r"(?![a-z0-9])", text):
                    hit_title = True
                    break
                if len(words) >= 2 and all(
                        re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text) for w in words):
                    hit_title = True
                    break
            if not hit_title:
                # 原名本身是纯数字（例如《12怒汉》原名就叫「12」）时，
                # 数字 + 正确年份同时出现也认为相关，否则这类片永远搜不出结果
                alt_digits = [w for name in alt for w in re.findall(r"(?<!\d)\d{1,3}(?!\d)", name)]
                if alt_digits and year:
                    for digit in alt_digits:
                        if re.search(r"(?<!\d)" + digit + r"(?!\d)", text) and year in text:
                            hit_title = True
                            break
        if hit_title:
            # 最终关卡：目标中文名在候选里只是更长中文词的一部分
            # （剑王朝 / 湖人王朝崛起 / 天国王朝），说明是别的片子。
            # 放在所有判定之后，避免被后续分支重新判回「相关」。
            if len(cn_title) >= 2:
                embedded = re.search(r"[\u4e00-\u9fff]" + re.escape(cn_title.lower()), text)
                standalone = re.search(
                    r"(?<![a-z0-9\u4e00-\u9fff])" + re.escape(cn_title.lower()) + r"(?![a-z0-9\u4e00-\u9fff])",
                    text)
                # 「王朝2 六集全」这种片名紧接季号的写法也算命中：
                # 中文名后面直接跟数字是集/季标记，不是更长中文词的一部分
                if not standalone and re.search(
                        r"(?<![a-z0-9\u4e00-\u9fff])" + re.escape(cn_title.lower()) + r"(?=\d)", text):
                    standalone = True
                if embedded and not standalone:
                    # 中文名被更长词包含时：只有英文原名整词命中才放行；
                    # 「湖人王朝崛起」这类中文标题本身没有 Dynasties 字样，会被正确剔除
                    alt_names = [str(record.get("original_title") or ""), str(record.get("en_title") or "")]
                    alt_names += [w for w in re.split(r"[\s:/：·,，\-_]+", str(record.get("keywords") or ""))
                                  if w.isascii()]
                    hit_alt = any(
                        len(w) >= 3 and re.search(r"(?<![a-z0-9])" + re.escape(w.lower()) + r"(?![a-z0-9])", text)
                        for w in alt_names)
                    if not hit_alt:
                        return False
            # 片名对上了，但候选标了**不同的**年份 → 多半是翻拍/同名不同片
            years = {m.group(0) for m in re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text)}
            if year and years and year not in years:
                # 例外：剧集的后续季常有自己的年份（王朝 S1=2018、S2=2022，
                # 站点的《王朝2 六集全（Dynasties II 2022）》就是这样标的）。
                # 片名已经确认对得上，且是第 2 季以后，就不拿年份否决。
                if int(record.get("season") or 0) <= 1:
                    return False
            return True
        # 只有年份对上、片名完全对不上：不算相关
        return False

    def _pick_translatable(self, files: List[Path], video: Path) -> Optional[Path]:
        """
        从解压出的字幕里挑一条最适合翻译的源字幕。

        优先取集号匹配的文件，其次取文本最多的一条（文本太少多半是花絮或广告字幕）。

        :param files: 候选文件
        :param video: 目标视频
        :return: 源字幕路径；没有可用文件时 None
        """
        import re

        candidates = [path for path in files
                      if path.suffix.lower() in {".srt", ".ass", ".ssa", ".vtt"}]
        if not candidates:
            return None
        episode = re.search(r"[Ss](\d{1,2})[Ee](\d{1,3})", video.stem)
        if episode and len(candidates) > 1:
            tag = f"s{int(episode.group(1)):02d}e{int(episode.group(2)):02d}"
            matched = [path for path in candidates if tag in path.name.lower()]
            if matched:
                candidates = matched
        best: Optional[Path] = None
        best_size = -1
        for path in candidates:
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size > best_size:
                best, best_size = path, size
        return best

    def _ai_target(self, video: Path, ext: str) -> Path:
        """
        计算 AI 译文的落盘路径，文件名里带 AI 标记。

        已有同名 AI 字幕时不覆盖，改为追加短标识，避免同名撞车。

        :param video: 目标视频
        :param ext: 源字幕扩展名（带点）
        :return: 目标路径
        """
        formatter = int(self._config.get("sub_name_formatter") or 0)
        if formatter == 2:
            base = f"{video.stem}.AI"
        else:
            base = f"{video.stem}.AI-翻译.chs"
        target = video.parent / f"{base}{ext}"
        if target.exists():
            target = video.parent / f"{base}.{uuid.uuid4().hex[:4]}{ext}"
        return target

    def _translate_candidate(self, files: List[Path], video: Path,
                             candidate: Candidate) -> Dict[str, Any]:
        """
        把候选里最合适的源字幕译成中文并落盘。

        :param files: 解压出的字幕文件
        :param video: 目标视频
        :param candidate: 候选
        :return: 结果（written / target / target_name / reason / meta）
        """
        translator = getattr(self, "_translator", None)
        if translator is None or not translator.enabled():
            return {"written": False, "reason": "未启用 AI 翻译"}
        translator.refresh(self._config, getattr(self, "_ai_usage", None))
        # X 天规则：只有连续多天都只搜到非中文字幕才允许翻译，优先排队的记录豁免
        eligible = getattr(self, "_ai_eligible", None)
        if callable(eligible) and not eligible(getattr(self, "_ai_record", None) or {}):
            days = int(self._config.get("ai_translate_days") or 0)
            return {"written": False, "reason": f"未满 {days} 天非中文门槛"}
        if not translator.in_window():
            return {"written": False, "reason": f"不在翻译时间窗内（{translator.windows_text()}）"}
        if translator.quota_left() == 0:
            return {"written": False, "reason": "今日 AI 翻译额度已用完"}
        # 每轮上限：超过本轮配额后本轮不再翻译，留给下一轮或下一个窗口
        per_run = translator.per_run_limit()
        if per_run > 0 and int(getattr(self, "_ai_done_count", 0)) >= per_run:
            return {"written": False, "reason": f"本轮 AI 翻译已达上限（{per_run} 部）"}
        source = self._pick_translatable(files, video)
        if source is None:
            return {"written": False, "reason": "候选里没有可翻译的字幕文本"}
        target = self._ai_target(video, source.suffix.lower())
        result = translator.translate_file(source, target, notify=getattr(self, "_ai_notify", None))
        if not result.get("written"):
            return {"written": False, "reason": result.get("reason") or "AI 翻译失败"}
        # 成功一部后累计本轮用量并落盘每日额度
        self._ai_done_count = int(getattr(self, "_ai_done_count", 0)) + 1
        self._ai_usage = translator.usage_snapshot()
        finished = getattr(self, "_ai_finished", None)
        if callable(finished):
            try:
                finished()
            except Exception as err:
                logger.warning(f"字幕补齐：记录 AI 用量失败 {err}")
        meta = {"blocks": result.get("blocks"), "chars": result.get("chars"),
                "lines": result.get("lines"), "source": source.name}
        return {"written": True, "target": str(target), "target_name": target.name, "meta": meta}

    def _should_switch_provider(self, provider: str, reason: str, failures: int) -> bool:
        """
        当前来源失败后是否值得换其它来源继续尝试。

        同一来源对同一部片的失败基本可以复现（站点要求登录、链接过期、资源本身有问题），
        在它身上逐个候选重试只会浪费时间；但「下载内容不是中文字幕」是候选自身的问题
        （该站只有英文字幕），换同站的下一个候选仍有意义。

        :param provider: 失败的来源
        :param reason: 失败原因
        :param failures: 该来源累计失败次数（含本次）
        :return: 是否应跳过该来源的其余候选
        """
        if reason == "下载内容不是中文字幕":
            return False
        return failures >= 2

    def _download(self, candidate: Candidate, provider_conf: Dict[str, Any]) -> Optional[bytes]:
        """
        按来源下载字幕文件。

        :param candidate: 候选
        :param provider_conf: 来源配置
        :return: 字节内容；失败返回 None
        """
        provider = candidate.provider
        if provider == "subtitle_best":
            return self._download_subtitle_best(candidate)
        if provider == "opensubtitles":
            return self._download_opensubtitles(candidate)
        if provider == "assrt":
            return self._download_assrt(candidate)
        headers = {}
        if provider == "subhd" and self._config.get("subhd_cookie"):
            payload = self._net.download(candidate.url, cookies=str(self._config.get("subhd_cookie")), provider="subhd",
                                         headers=headers, proxy=candidate.proxy)
        else:
            payload = self._net.download(candidate.url, headers=headers, cookies=candidate.cookie or None, provider=provider,
                                         proxy=candidate.proxy)
        if payload:
            return payload
        # HTTP 直连失败时才动用浏览器兜底（最后手段，避免每个候选都开浏览器）
        return self._download_by_browser(candidate)

    def _download_by_browser(self, candidate: Candidate) -> Optional[bytes]:
        """
        用浏览器打开下载页，从渲染后的页面里找直链再下载。

        :param candidate: 候选
        :return: 字节内容；失败或未启用返回 None
        """
        if not self._config.get("enable_browser_fallback"):
            return None
        try:
            from .browser_fetch import fetch_page

            page = fetch_page(candidate.url, self._config, use_proxy=candidate.proxy)
            if not page.get("ok"):
                logger.debug(f"字幕补齐：浏览器兜底未取到页面 {candidate.url} {page.get('reason')}")
                return None
            direct = self._pick_download_link(page.get("html") or "", page.get("final_url") or candidate.url)
            if not direct:
                return None
            logger.info(f"字幕补齐：浏览器兜底找到直链 {direct}")
            return self._net.download(direct, cookies=candidate.cookie or None, provider=candidate.provider)
        except Exception as err:
            logger.warning(f"字幕补齐：浏览器兜底失败 {candidate.url} {err}")
            return None

    @staticmethod
    def _pick_download_link(html: str, base_url: str) -> str:
        """
        从渲染后的 HTML 里挑出最可能是字幕直链的地址。

        :param html: 页面 HTML
        :param base_url: 页面地址（用于解析相对链接）
        :return: 直链；找不到返回空串
        """
        import re
        from urllib.parse import urljoin

        if not html:
            return ""
        patterns = (
            r'href="([^"]+\.(?:zip|rar|7z|srt|ass|ssa|vtt))"',
            r'"((?:https?:)?//[^"]+\.(?:zip|rar|7z|srt|ass|ssa|vtt))"',
            r'href="([^"]*(?:download|down)[^"]*)"',
        )
        for pattern in patterns:
            for match in re.finditer(pattern, html, re.IGNORECASE):
                link = match.group(1)
                if "javascript:" in link or link.startswith("#"):
                    continue
                return urljoin(base_url, link)
        return ""

    def _download_assrt(self, candidate: Candidate) -> Optional[bytes]:
        """
        Assrt 字幕下载。

        Assrt 不能直接下载搜索结果的 URL：必须先调 /sub/detail?id= 拿到文件地址，
        每个文件地址还要带 token 才能取到内容。

        :param candidate: 候选（extra 里带字幕 id）
        :return: 字节内容；失败返回 None
        """
        token = str(self._config.get("assrt_token") or "").strip()
        if not token:
            return None
        conf = (self._config.get("providers") or {}).get("assrt") or {}
        root = str(conf.get("root_url") or "https://api.assrt.net/v1").rstrip("/")
        sub_id = candidate.extra.get("id")
        if not sub_id:
            return None
        detail = self._net.get(f"{root}/sub/detail", provider="assrt",
                               params={"id": sub_id, "token": token})
        if not detail:
            return None
        try:
            payload = json.loads(detail)
        except Exception:
            return None
        subs = ((payload.get("sub") or {}).get("subs")) or []
        if not subs:
            return None
        sub = subs[0] or {}
        # Assrt 实测：filelist 常为空字典 {}，真正的下载地址在字幕对象的顶层 url 字段，
        # 所以两种形态都要支持，不能只看 filelist
        urls: List[str] = []
        filelist = sub.get("filelist")
        if isinstance(filelist, list):
            for item in filelist:
                url = str((item or {}).get("url") or "").strip() if isinstance(item, dict) else ""
                if url:
                    urls.append(url)
        elif isinstance(filelist, dict) and filelist.get("url"):
            urls.append(str(filelist.get("url")).strip())
        if sub.get("url"):
            urls.append(str(sub.get("url")).strip())
        if not urls:
            return None
        # 顶层 url 一般就是可下载地址，优先它
        for url in urls:
            if not url:
                continue
            # 文件地址有的已带 token，有的不带，统一补一次
            if "token=" not in url:
                url = f"{url}{'&' if '?' in url else '?'}token={token}"
            payload_bytes = self._net.download(url, provider="assrt")
            if payload_bytes:
                return payload_bytes
        return None

    def _download_subtitle_best(self, candidate: Candidate) -> Optional[bytes]:
        """
        Subtitle Best 走官方下载接口换取真实链接。

        :param candidate: 候选
        :return: 字节内容
        """
        api_key = str(self._config.get("subtitle_best_api_key") or "")
        root = ((self._config.get("providers") or {}).get("subtitle_best") or {}).get(
            "root_url") or "https://api.subtitle.best/share-sub/v1"
        body = {
            "sub_sha256": candidate.extra.get("sha256"),
            "imdb_id": candidate.extra.get("imdb_id"),
            "is_movie": not (candidate.extra.get("season")),
            "season": candidate.extra.get("season", 0),
            "episode": candidate.extra.get("episode", 0),
            "language": candidate.language,
            "api_key": api_key,
            "token": candidate.extra.get("token", ""),
        }
        text = self._net.post(f"{str(root).rstrip('/')}/get-sub-url", json_body=body,
                              headers={"Authorization": f"Bearer {api_key}"})
        if not text:
            return None
        try:
            link = json.loads(text).get("download_link")
        except Exception:
            return None
        if not link:
            return None
        return self._net.download(link, provider="subtitle_best")

    def _process_text(self, path: Path) -> None:
        """
        对刚写入的字幕做编码与繁简处理。

        :param path: 字幕路径
        """
        encoding_target = str(self._config.get("subtitle_encoding") or "").strip()
        zh_target = str(self._config.get("subtitle_zh_convert") or "").strip()
        # 编码识别由「自动转换字幕文件编码」统一接管：只有要改编码时才需要识别源编码，
        # 没开编码转换就没有 chardet 的用武之地
        use_chardet = bool(encoding_target)
        if not encoding_target and not zh_target:
            return
        try:
            from .subtitle_text import convert_subtitle

            outcome = convert_subtitle(path, encoding_target=encoding_target, zh_target=zh_target,
                                       lib_dir=str(self._config.get("textlib_dir") or ""),
                                       use_chardet=use_chardet)
            if outcome.get("failed"):
                logger.warning(f"字幕补齐：{path.name} 文本处理失败 —— {outcome.get('reason')}")
            if outcome.get("changed"):
                logger.info(
                    f"字幕补齐：{path.name} 文本处理完成 "
                    f"（{outcome.get('encoding_before') or '?'}→{outcome.get('encoding_after') or '不变'}"
                    f", {outcome.get('zh') or '不变繁简'}）"
                )
        except Exception as err:
            logger.warning(f"字幕补齐：字幕文本处理失败 {path.name} {err}")

    @staticmethod
    def _search_key(record: Dict[str, Any]) -> str:
        """
        生成搜索结果缓存键：同一部片的各分卷得到相同的键。

        :param record: 扫描记录
        :return: 缓存键
        """
        return f"{record.get('title') or ''}::{record.get('year') or ''}::" \
               f"{record.get('season') or 0}::{record.get('episode') or 0}"

    def _enrich_with_tmdb(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        用 MoviePilot 的 TMDB 补全记录的英文名、年份与 IMDb。

        只补缺失字段，不覆盖已有值（NFO/整理历史更可信）。

        剧集一律以「剧目录」为准：同一部剧的每一集都必须用同一个片名与年份去查，
        否则不同集会各自猜年份（S1 猜 2018、S2 猜 2022），查到不同的 TMDB 条目，
        英文名分别变成 Dynasties / Dynasty，后续检索就会混进「湖人王朝」这类不相干的片子。

        :param record: 扫描记录
        :return: 补全后的记录（原地修改并返回）
        """
        if not self._config.get("use_tmdb", True):
            return record
        try:
            from .tmdb_helper import enrich_record

            media_type = "tv" if record.get("season") else "movie"
            record = dict(record)
            if media_type == "tv":
                path = Path(str(record.get("path") or ""))
                # 剧目录：/库/剧名 (年份)/Season N/xxx.mkv 的上两级
                folder = path.parent.parent if path.parent.name.lower().startswith(
                    ("season", "specials", "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9")) else path.parent
                folder_name = folder.name
                # 用剧目录名与目录里的年份做查询依据，避免逐集猜测
                import re as _re

                match = _re.search(r"\((\d{4})\)", folder_name)
                record["title"] = _re.sub(r"\s*\(\d{4}\)\s*$", "", folder_name).strip() or record.get("title")
                if match:
                    record["year"] = match.group(1)
                # 同一部剧已有 TMDB 信息时直接沿用，不再重新查
                siblings = self._record_cache if hasattr(self, "_record_cache") else {}
                cached = siblings.get(str(folder))
                if cached:
                    for key in ("tmdb_id", "imdb_id", "en_title", "keywords", "year"):
                        if cached.get(key):
                            record[key] = cached[key]
                    return record
            result = enrich_record(record, media_type)
            if media_type == "tv":
                if not hasattr(self, "_record_cache"):
                    self._record_cache: Dict[str, Dict[str, Any]] = {}
                path = Path(str(record.get("path") or ""))
                folder = path.parent.parent if path.parent.name.lower().startswith(
                    ("season", "specials")) else path.parent
                self._record_cache[str(folder)] = {key: result.get(key) for key in
                                                   ("tmdb_id", "imdb_id", "en_title", "keywords", "year")}
            return result
        except Exception as err:
            logger.debug(f"字幕补齐：TMDB 补全失败 {err}")
            return record

    def _opensubtitles_token(self, api_root: str) -> str:
        """
        用配置的用户名密码换取 OpenSubtitles 的 JWT。

        登录后的下载配额远高于匿名，配置了账号才会调用。

        :param api_root: API 根地址
        :return: JWT；未配置或登录失败返回空串
        """
        api_key = str(self._config.get("opensubtitles_api_key") or "").strip()
        username = str(self._config.get("opensubtitles_username") or "").strip()
        password = str(self._config.get("opensubtitles_password") or "").strip()
        if not (api_key and username and password):
            return ""
        if not hasattr(self, "_token_cache"):
            self._token_cache: Dict[str, Tuple[str, float]] = {}
        cached = self._token_cache.get(api_root)
        if cached and cached[1] > time.time():
            return cached[0]
        text = self._net.post(f"{api_root.rstrip('/')}/login", provider="opensubtitles",
                              json_body={"username": username, "password": password},
                              headers={"Api-Key": api_key, "Content-Type": "application/json",
                                       "Accept": "application/json",
                                       "User-Agent": "MoviePilot SubtitleGapFiller v2"})
        if not text:
            return ""
        try:
            token = str(json.loads(text).get("token") or "").strip()
        except Exception:
            return ""
        if token:
            self._token_cache[api_root] = (token, time.time() + 12 * 3600)
            logger.info("字幕补齐：OpenSubtitles 已登录，下载配额提升")
        return token

    def _download_opensubtitles(self, candidate: Candidate) -> Optional[bytes]:
        """
        OpenSubtitles：先请求下载票据再下载。配置了账号时带 JWT 以提高配额。

        :param candidate: 候选
        :return: 字节内容
        """
        api_key = str(self._config.get("opensubtitles_api_key") or "")
        api_root = ((self._config.get("providers") or {}).get("opensubtitles") or {}).get(
            "search_url") or "https://api.opensubtitles.com/api/v1"
        headers = {"Api-Key": api_key, "Content-Type": "application/json",
                   "Accept": "application/json",
                   "User-Agent": "MoviePilot SubtitleGapFiller v2"}
        auth_token = self._opensubtitles_token(str(api_root))
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        text = self._net.post(f"{str(api_root).rstrip('/')}/download", provider="opensubtitles",
                              json_body={"file_id": candidate.extra.get("file_id")},
                              headers=headers)
        if not text:
            return None
        try:
            link = json.loads(text).get("link")
        except Exception:
            return None
        return self._net.download(link, headers={"User-Agent": "MoviePilot SubtitleGapFiller v2"}, provider="opensubtitles") if link else None

    # 解压安全限制：防止解压炸弹与异常包拖垮临时目录
    _MAX_EXTRACT_BYTES = 512 * 1024 * 1024      # 单个包解压后最多 512MB
    _MAX_EXTRACT_FILES = 2000                   # 最多解出 2000 个文件
    _MAX_ARCHIVE_DEPTH = 3                      # 最多解开 3 层嵌套包

    def _extract(self, candidate: Candidate, payload: bytes, work: Path) -> List[Path]:
        """
        把下载内容落成字幕文件。

        支持 zip / rar / 7z，并处理「压缩包里还有压缩包」的嵌套情况。
        解压带大小与数量上限，防止异常包占满临时目录。

        :param candidate: 候选
        :param payload: 字节内容
        :param work: 工作目录
        :return: 字幕文件列表
        """
        suffix = Path(candidate.file_name or candidate.url.split("?")[0]).suffix.lower()
        archive_exts = {".zip", ".rar", ".7z"}
        if suffix not in SUBTITLE_EXTS and suffix not in archive_exts:
            # 有些来源（assrt 走 detail 接口、subhd 给的是详情页）没有可推断的扩展名。
            # 不能在这里直接兜底成 .srt，否则下面的内容嗅探永远不会生效，
            # 会把 .ass / 压缩包都存成 .srt
            head = payload[:512].lstrip()
            lowered = head.lower()
            if head[:2] == b"PK" or head[:4] == b"7z\xbc\xaf":
                suffix = ".zip"
            elif head[:4] == b"Rar!":
                suffix = ".rar"
            elif b"[script info]" in lowered or b"dialogue:" in lowered:
                suffix = ".ass"
            elif lowered.startswith(b"webvtt"):
                suffix = ".vtt"
            elif b"-->" in payload[:4096]:
                suffix = ".srt"
            else:
                suffix = ".srt"
        raw = work / f"download{suffix if suffix in SUBTITLE_EXTS or suffix in archive_exts else '.srt'}"
        raw.write_bytes(payload)
        if raw.suffix in SUBTITLE_EXTS:
            return [raw]
        return self._unpack_recursive(raw, work / "unpack", depth=0)

    def _unpack_recursive(self, archive: Path, out_dir: Path, *, depth: int) -> List[Path]:
        """
        递归解压压缩包，返回其中所有字幕文件。

        :param archive: 压缩包
        :param out_dir: 解压目录
        :param depth: 当前嵌套层数
        :return: 字幕文件列表
        """
        if depth >= self._MAX_ARCHIVE_DEPTH:
            return []
        out_dir.mkdir(parents=True, exist_ok=True)
        extracted: List[Path] = []
        try:
            if zipfile.is_zipfile(archive):
                extracted = self._unpack_zip(archive, out_dir)
            elif archive.suffix.lower() == ".7z":
                extracted = self._unpack_7z(archive, out_dir)
            elif archive.suffix.lower() == ".rar":
                extracted = self._unpack_rar(archive, out_dir)
            elif zipfile.is_zipfile(archive):
                extracted = self._unpack_zip(archive, out_dir)
        except RuntimeError as err:
            # 7z 支持缺失这类「环境问题」要向上抛，交给用户看明确原因
            logger.warning(f"字幕补齐：{err}（{archive.name}）")
            raise
        except Exception as err:
            logger.warning(f"字幕补齐：解压失败 {archive.name} {err}")
            return []

        subtitles: List[Path] = []
        nested: List[Path] = []
        for path in extracted:
            if not path.is_file():
                continue
            ext = path.suffix.lower()
            if ext in SUBTITLE_EXTS:
                subtitles.append(path)
            elif ext in {".zip", ".rar", ".7z"}:
                nested.append(path)
        # 解出的字幕已经够用就不用再往下挖，避免无谓开销
        if subtitles:
            return subtitles
        for inner in nested:
            subtitles.extend(self._unpack_recursive(inner, out_dir / f"inner_{inner.stem[:20]}", depth=depth + 1))
            if subtitles:
                break
        return subtitles

    @staticmethod
    def _fix_zip_name(info: zipfile.ZipInfo) -> str:
        """
        修正 zip 内中文文件名乱码。

        非 UTF-8 标记的条目在 Windows 打包时常是 GBK，直接按 cp437 解出的名字是乱码。

        :param info: zip 条目
        :return: 可用的文件名
        """
        name = info.filename
        if info.flag_bits & 0x800:
            return name
        try:
            fixed = name.encode("cp437").decode("gbk")
            return fixed
        except Exception:
            return name

    def _unpack_zip(self, archive: Path, out_dir: Path) -> List[Path]:
        """
        解压 zip，按 UTF-8 / GBK 修正文件名，并遵守大小限制。

        :param archive: zip 文件
        :param out_dir: 输出目录
        :return: 解出的文件列表
        """
        result: List[Path] = []
        total = 0
        count = 0
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                count += 1
                if count > self._MAX_EXTRACT_FILES:
                    logger.warning("字幕补齐：压缩包内文件过多，已停止解压")
                    break
                total += int(info.file_size or 0)
                if total > self._MAX_EXTRACT_BYTES:
                    logger.warning("字幕补齐：压缩包解压体积超限，已停止解压")
                    break
                name = self._fix_zip_name(info)
                safe = Path(name.replace("\\", "/")).name
                if not safe:
                    continue
                target = out_dir / safe
                try:
                    target.write_bytes(zf.read(info))
                    result.append(target)
                except Exception as err:
                    logger.debug(f"字幕补齐：跳过 zip 条目 {name} {err}")
        return result

    def _unpack_7z(self, archive: Path, out_dir: Path) -> List[Path]:
        """
        解压 7z。

        优先用系统自带的 unar（libarchive，独立命令行，无需安装任何 Python 包）；
        只有 unar 解不动时才用 py7zr 兜底（需在设置里启用并安装）。

        :param archive: 7z 文件
        :param out_dir: 输出目录
        :return: 解出的文件列表
        """
        out_dir.mkdir(parents=True, exist_ok=True)
        # 1) unar / bsdtar：系统自带，零配置
        for command in (["unar", "-o", str(out_dir), "-f"], ["bsdtar", "-xf"]):
            if not shutil.which(command[0]):
                continue
            try:
                target = str(archive) if command[0] == "bsdtar" else None
                run_args = command + [str(archive)] if target is None else ["bsdtar", "-xf", str(archive), "-C", str(out_dir)]
                subprocess.run(run_args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=180, check=False)
                found = [path for path in out_dir.rglob("*") if path.is_file()]
                if found:
                    return found
            except Exception as err:
                logger.debug(f"字幕补齐：{command[0]} 解 7z 失败 {err}")
                continue

        # 2) 兜底：py7zr（可选增强，需用户启用并安装）
        from .archive7z import load_py7zr, resolve_py7zr_dir

        module = load_py7zr(self._config)
        if module is None:
            if not self._config.get("enable_7z"):
                raise RuntimeError(
                    "unar 无法解开该 7z，且未启用 py7zr 兜底：可在设置中启用 7z 增强并安装 py7zr"
                )
            raise RuntimeError(
                f"unar 无法解开该 7z，且未找到 py7zr：请安装到 "
                f"{resolve_py7zr_dir(str(self._config.get('py7zr_dir') or ''))}"
            )
        try:
            with module.SevenZipFile(str(archive), mode="r") as zf:
                names = [info.filename for info in zf.list() if not info.is_directory]
                if len(names) > self._MAX_EXTRACT_FILES:
                    logger.warning("字幕补齐：7z 内文件过多，已停止解压")
                    names = names[: self._MAX_EXTRACT_FILES]
                zf.extract(path=str(out_dir), targets=names)
        except Exception as err:
            logger.warning(f"字幕补齐：py7zr 解压失败 {archive.name} {err}")
            return []
        return [path for path in out_dir.rglob("*") if path.is_file()]

    def _unpack_rar(self, archive: Path, out_dir: Path) -> List[Path]:
        """
        解压 rar：用 unar / unrar / 7z 依次尝试。

        :param archive: rar 文件
        :param out_dir: 输出目录
        :return: 解出的文件列表
        """
        commands = (
            ["unar", "-o", str(out_dir), "-f"],
            ["unrar", "x", "-y", str(out_dir) + "/"],
            ["7z", "x", "-y", f"-o{out_dir}"],
        )
        for command in commands:
            try:
                subprocess.run(command + [str(archive)], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=180, check=False)
                found = [path for path in out_dir.rglob("*") if path.is_file()]
                if found:
                    return found
            except Exception:
                continue
        return []

        self._reject_detail = ""

    def _pick_chinese(self, files: List[Path], video: Path) -> Optional[Path]:
        """
        从字幕文件里挑出确实为中文的一个。

        剧集要点：
        1. 季包里有多集字幕时，只取与本视频季集完全一致的文件；
        2. 文件自带季集号但与目标不一致的，一律不选（否则会把第二季字幕当成第一季用）。

        :param files: 候选文件
        :param video: 目标视频
        :return: 选中的文件；没有合适的中文时 None
        """
        want_season, want_episode = parse_episode(video.stem)
        best: Optional[Dict[str, Any]] = None
        ordered: List[Path] = []
        seen: set = set()
        # 先放季集完全匹配的文件，其余保持原顺序
        for path in sorted(files, key=lambda p: (not episode_matches(video, p.name), str(p))):
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            ordered.append(path)
        for path in ordered:
            if path.suffix.lower() not in {".srt", ".ass", ".ssa", ".vtt"}:
                continue
            # 剧集：文件自带的季集号与目标不符时直接跳过，不进候选
            if want_episode is not None and episode_conflict(video, path.name):
                continue
            try:
                verdict = self._detector.classify(path.read_bytes())
            except OSError as err:
                self._reject_detail = f"读取失败 {type(err).__name__}"
                continue
            if verdict.get("is_chinese"):
                # 季包里有多集但没有任何一集能对上本视频时，宁可不下也不下错
                if want_episode is not None and len(files) > 1 and not episode_matches(video, path.name):
                    self._reject_detail = (
                        f"压缩包内有 {len(files)} 个字幕，但没有与本视频 "
                        f"S{int(want_season or 0):02d}E{int(want_episode):02d} 对得上的"
                    )
                    continue
                return path
            if best is None or int(verdict.get("stats", {}).get("han") or 0) > int(best["stats"].get("han") or 0):
                best = verdict
        if best is not None:
            self._reject_detail = (
                f"首个字幕判定为 {best.get('language')}"
                f"（汉字 {int(best.get('stats', {}).get('han') or 0)} 个，"
                f"占比 {float(best.get('han_ratio') or 0):.1%}，"
                f"中文行占比 {float(best.get('chinese_line_ratio') or 0):.1%}）"
            )
        return None
