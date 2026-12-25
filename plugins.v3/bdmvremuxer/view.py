"""
页面数据组装：把检查报告、任务列表、执行历史与进度组装为前端结构。

页面只读取这里返回的数据，避免在前端重复计算进度与待处理数量。
"""

from typing import Any, Dict, List

from .scanner import (
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_SKIPPED,
    STATUS_TEXT,
)


class ProgressView:
    """侧栏页面的数据视图。"""

    def __init__(
        self,
        report: Dict[str, Any],
        items: List[Dict[str, Any]],
        history: List[Dict[str, Any]],
        progress: Dict[str, Any],
        process_mode: str,
        show_sidebar_nav: bool,
        running: bool,
    ) -> None:
        """
        初始化视图。

        :param report: 最近一次检查报告
        :param items: 任务列表
        :param history: 执行历史
        :param progress: 进度数据
        :param process_mode: 整理模式
        :param show_sidebar_nav: 侧栏入口开关
        :param running: 当前是否在运行
        """
        self._report = dict(report or {})
        self._items = [dict(row) for row in (items or [])]
        self._history = list(history or [])
        self._progress = dict(progress or {})
        self._process_mode = process_mode
        self._show_sidebar_nav = show_sidebar_nav
        self._running = running

    def payload(self) -> Dict[str, Any]:
        """
        组装页面数据。

        :return: 页面数据字典
        """
        pending = [
            row for row in self._items
            if row.get("status") in (STATUS_PENDING, STATUS_FAILED)
        ]
        # 待整理按扫描出来的时间由近到远（新的在前）
        pending.sort(key=lambda row: str(row.get("checked_at") or ""), reverse=True)
        # 整理明细按完成整理的时间由近到远，缺时间的排在最后
        finished = [
            row for row in self._items
            if row.get("status") in (STATUS_DONE, STATUS_SKIPPED)
        ]
        finished.sort(key=lambda row: str(row.get("finished_at") or ""), reverse=True)
        processed = sum(
            1 for row in self._items if row.get("status") in (STATUS_DONE, STATUS_SKIPPED)
        )
        return {
            "success": True,
            "report": self._report,
            "items": self._items,
            "pending": pending,
            "history": self._history,
            "summary": {
                "last_check": self._report.get("time") or "暂无记录",
                "libraries": self._report.get("library_count") or 0,
                "download_dirs": self._report.get("download_count") or 0,
                "movie_dirs": self._report.get("movie_dir_count") or 0,
                "disc_count": self._report.get("disc_count") or len(self._items),
                "processed": self._report.get("processed_count") or processed,
                "pending": len(pending),
                "errors": list(self._report.get("errors") or []),
            },
            "process_mode": self._process_mode,
            "show_sidebar_nav": self._show_sidebar_nav,
            "progress": self._progress_payload(),
        }

    def _progress_payload(self) -> Dict[str, Any]:
        """
        规范化进度载荷。

        :return: 进度字典
        """
        raw = self._progress
        total = int(raw.get("total") or 0)
        done = int(raw.get("done") or 0)
        percent = int(raw.get("percent") or 0)
        if total and not percent:
            percent = min(100, int(done * 100 / total))
        return {
            "running": bool(raw.get("running")) or self._running,
            "total": total,
            "done": done,
            "success": int(raw.get("success") or 0),
            "failed": int(raw.get("failed") or 0),
            "percent": max(0, min(100, percent)),
            "item_percent": int(raw.get("item_percent") or 0),
            "current": str(raw.get("current") or ""),
            "current_id": str(raw.get("current_id") or ""),
            "stage": str(raw.get("stage") or ""),
            "started_at": raw.get("started_at"),
            "finished_at": raw.get("finished_at"),
            "updated_at": raw.get("updated_at"),
            "error": raw.get("error") or "",
        }


def status_text(status: str) -> str:
    """
    返回状态中文说明。

    :param status: 状态值
    :return: 说明文本
    """
    return STATUS_TEXT.get(status, status)
