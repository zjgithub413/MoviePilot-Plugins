"""
运行进度：把任务状态写入插件数据，供页面轮询读取。

进度放在插件数据表而不是内存变量，插件重载、重启或长时间任务期间
页面始终能读到最新的整体进度与当前影片进度；停止信号同样通过数据表传递，
避免线程间共享内存状态。
"""

from typing import Any, Callable, Dict, Optional

from app.sdk.logging import logger

# 进度数据键
PROGRESS_KEY = "progress"
# 可处理状态
ACTIVE = "running"


def clear_running(plugin: Any) -> None:
    """
    清除进度中的运行标记。

    :param plugin: 插件实例
    """
    try:
        data = plugin.get_data(PROGRESS_KEY) or {}
    except Exception:
        return
    if not isinstance(data, dict):
        return
    data["running"] = False
    data["stage"] = ""
    data["updated_at"] = _now()
    try:
        plugin.save_data(PROGRESS_KEY, data)
    except Exception as err:
        logger.debug(f"BDMV Remux：更新进度失败 {err}")


def _now() -> str:
    """
    返回当前时间文本。

    :return: 时间文本
    """
    from .scanner import now_text

    return now_text()


class ProgressTracker:
    """单个任务的进度跟踪，所有状态同时持久化到插件数据。"""

    def __init__(self, plugin: Any, data: Dict[str, Any]) -> None:
        """
        初始化跟踪器。

        :param plugin: 插件实例
        :param data: 初始进度数据
        """
        self._plugin = plugin
        self._data: Dict[str, Any] = data

    @classmethod
    def load(cls, plugin: Any) -> "ProgressTracker":
        """
        读取持久化的进度。

        :param plugin: 插件实例
        :return: 跟踪器
        """
        try:
            data = plugin.get_data(PROGRESS_KEY) or {}
        except Exception:
            data = {}
        return cls(plugin, dict(data) if isinstance(data, dict) else {})

    def start(self, stage: str) -> None:
        """
        标记任务开始。

        :param stage: 当前阶段
        """
        self._data = {
            "running": True,
            "stop_requested": False,
            # 仅停止当前影片，处理完当前后继续下一部
            "stop_current": False,
            "stage": stage,
            "current": "",
            "total": 0,
            "done": 0,
            "success": 0,
            "failed": 0,
            "percent": 0,
            "item_percent": 0,
            "started_at": _now(),
            "finished_at": None,
            "error": "",
            "updated_at": _now(),
        }
        self._save()

    def plan(self, total: int) -> None:
        """
        设置本批任务总数。

        :param total: 任务总数
        """
        self._data["total"] = max(0, int(total))
        self._data["done"] = 0
        self._data["success"] = 0
        self._data["failed"] = 0
        self._data["percent"] = 0
        self._save()

    def bind_item_store(self, store: Callable[[], None]) -> None:
        """
        绑定任务列表的持久化回调，使单部进度同步到列表行。

        :param store: 无参回调，负责把当前任务列表写回插件数据
        """
        self._item_store = store

    def _sync_item(self, item: Any, percent: int, stage: str) -> None:
        """
        把单部进度同步到任务对象并保存列表。

        :param item: 原盘任务
        :param percent: 影片进度百分比
        :param stage: 阶段说明
        """
        try:
            item.progress = max(0, min(100, int(percent)))
            item.stage = stage
            store = getattr(self, "_item_store", None)
            if callable(store):
                store()
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：同步单部进度失败 {err}")

    def begin_item(self, item: Any, index: int) -> None:
        """
        开始处理一部电影。

        :param item: 原盘任务
        :param index: 当前序号（1 起）
        """
        self._data.update({
            "stage": "转封装",
            "current": item.display_title(),
            "item_percent": 0,
            "current_index": index,
            "current_id": item.item_id,
            "updated_at": _now(),
        })
        self._save()
        self._sync_item(item, 0, "转封装")

    def item_progress(self, item: Any, percent: int, stage: str) -> None:
        """
        更新当前影片进度。

        :param item: 原盘任务
        :param percent: 影片进度百分比
        :param stage: 阶段
        """
        self._data.update({
            "current": item.display_title(),
            "stage": stage,
            "item_percent": max(0, min(100, int(percent))),
            "updated_at": _now(),
        })
        self._save()
        self._sync_item(item, percent, stage)

    def end_item(self, item: Any) -> None:
        """
        结束一部电影并累计完成、成功与失败数。

        :param item: 原盘任务
        """
        done = int(self._data.get("done") or 0) + 1
        total = int(self._data.get("total") or done)
        status = str(getattr(item, "status", "") or "")
        success = int(self._data.get("success") or 0)
        failed = int(self._data.get("failed") or 0)
        # 已完成与已跳过都算成功；失败单独累计；手动停止不算失败
        if status in ("done", "skipped"):
            success += 1
        elif status == "failed":
            failed += 1
        self._data.update({
            "done": done,
            "success": success,
            "failed": failed,
            "percent": min(100, int(done * 100 / total)) if total else 0,
            "item_percent": 100 if status == "done" else 0,
            "updated_at": _now(),
        })
        self._save()
        self._sync_item(item, 100 if status == "done" else 0, "完成" if status == "done" else "结束")

    def finish(self, message: str) -> None:
        """
        标记任务完成。

        :param message: 结束说明
        """
        self._data.update({
            "running": False,
            "stage": "",
            "current": message,
            "item_percent": 0,
            "percent": 100,
            "finished_at": _now(),
            "updated_at": _now(),
        })
        self._save()

    def fail(self, error: str) -> None:
        """
        标记任务失败。

        :param error: 错误说明
        """
        self._data.update({
            "running": False,
            "stage": "",
            "error": str(error)[:300],
            "finished_at": _now(),
            "updated_at": _now(),
        })
        self._save()

    def stop(self, reason: str = "") -> None:
        """
        标记任务被停止。

        :param reason: 停止原因
        """
        self._data.update({
            "running": False,
            "stage": "",
            "current": reason,
            "finished_at": _now(),
            "updated_at": _now(),
        })
        self._save()

    def closed(self) -> None:
        """
        任务线程结束，确保运行标记已清除。
        """
        self._data["running"] = False
        self._data["updated_at"] = _now()
        self._save()

    def request_stop_current(self) -> None:
        """
        请求停止当前影片（后续影片继续处理）。
        """
        self._data.update({
            "stop_current": True,
            "updated_at": _now(),
        })
        self._save()

    def request_stop_all(self, reason: str = "已手动停止全部任务") -> None:
        """
        请求停止全部任务。

        :param reason: 停止说明
        """
        self._data.update({
            "stop_requested": True,
            "stop_current": True,
            "current": reason,
            "updated_at": _now(),
        })
        self._save()

    def clear_stop_current(self) -> None:
        """
        清除“停止当前”标记，供进入下一部时调用。
        """
        self._data["stop_current"] = False
        self._data["updated_at"] = _now()
        self._save()

    def stop_current(self) -> bool:
        """
        是否请求停止当前影片（读取最新持久化标记）。

        :return: 已请求时返回 True
        """
        latest = ProgressTracker.load(self._plugin)._data
        return bool(latest.get("stop_current"))

    def stopped(self) -> bool:
        """
        判断是否已请求停止（读取最新持久化标记）。

        :return: 已请求停止时返回 True
        """
        latest = ProgressTracker.load(self._plugin)._data
        return bool(latest.get("stop_requested"))

    def data(self) -> Dict[str, Any]:
        """
        返回当前进度数据。

        :return: 进度字典
        """
        return dict(self._data)

    def _save(self) -> None:
        """持久化进度数据。"""
        try:
            self._plugin.save_data(PROGRESS_KEY, dict(self._data))
        except Exception as err:
            logger.debug(f"BDMV Remux：保存进度失败 {err}")

    @staticmethod
    def payload(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        规范化为页面使用的进度载荷。

        :param data: 进度数据
        :return: 进度载荷
        """
        raw = dict(data or {})
        total = int(raw.get("total") or 0)
        done = int(raw.get("done") or 0)
        percent = int(raw.get("percent") or 0)
        if total and not percent:
            percent = min(100, int(done * 100 / total))
        return {
            "running": bool(raw.get("running")),
            "total": total,
            "done": done,
            "success": int(raw.get("success") or 0),
            "failed": int(raw.get("failed") or 0),
            "current_index": int(raw.get("current_index") or 0),
            "percent": max(0, min(100, percent)),
            "item_percent": int(raw.get("item_percent") or 0),
            "current": str(raw.get("current") or ""),
            "stage": str(raw.get("stage") or ""),
            "started_at": raw.get("started_at"),
            "finished_at": raw.get("finished_at"),
            "updated_at": raw.get("updated_at"),
            "error": raw.get("error") or "",
        }
