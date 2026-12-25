"""
订阅优先级处理：转封装完成后，按用户选择调整该电影订阅的洗版优先级。

三种模式（对应插件设置里的下拉选项）：
- off ：不做任何操作；
- lock：直接把订阅标记为 100（洗版完成），此后不再为它洗版；
- bump：只向上提升到“含 REMUX 的最近一档”（通常 +1 分），仍然可以继续被更高档位洗版。

bump 的取档规则：
- 订阅已有有效分数时，从当前档位向上一档找第一个含 REMUX 的档位；
- 订阅没有有效分数（None/0/负数）时，按成品的实际分辨率，取该分辨率下
  最低的一档 REMUX 作为起点；
- 该分辨率在规则组里没有 REMUX 档（如 720P/480P）时跳过，不做改动。

为确保只加不减，任何情况下计算出的目标分不高于当前分时都不写入。
"""

import json
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from app.sdk.logging import logger

# 洗版完成分数
PERFECT_PRIORITY = 100
# 处理模式
MODE_OFF = "off"
MODE_BUMP = "bump"
MODE_LOCK = "lock"


class QueryFailed(Exception):
    """查询数据库失败（与“没有记录”区分开）。"""


@dataclass
class LockResult:
    """一次优先级处理的结果。"""

    # 是否写入成功
    written: bool = False
    # 订阅名称
    subscribe_name: str = ""
    # 旧优先级
    old_priority: Optional[int] = None
    # 新优先级
    new_priority: Optional[int] = None
    # 目标档位说明（bump 模式）
    target_rule: str = ""
    # 面向用户的结果说明
    message: str = ""


def _identity(item: Any) -> Optional[Tuple[str, str]]:
    """
    从任务对象取媒体身份。

    :param item: 原盘任务
    :return: (数据源, 原生 ID)；缺失时返回 None
    """
    source = str(getattr(item, "media_source", "") or "").strip()
    media_id = str(getattr(item, "media_id", "") or "").strip()
    if not source or not media_id:
        return None
    return source, media_id


def find_subscription(item: Any) -> Optional[Any]:
    """
    按媒体身份查找电影订阅。

    :param item: 原盘任务
    :return: 订阅记录；没有时返回 None
    :raises QueryFailed: 数据库查询失败
    """
    identity = _identity(item)
    if identity is None:
        return None
    try:
        from app.db.oper.subscribe import SubscribeOper
        from app.schemas.types import MediaSource

        subs = SubscribeOper().list_by_media_identity(MediaSource(identity[0]), identity[1])
    except Exception as err:  # noqa: BLE001
        raise QueryFailed(f"查询订阅失败：{err}") from err
    movies = [sub for sub in (subs or []) if str(getattr(sub, "type", "") or "") == "电影"]
    for sub in movies:
        if str(getattr(sub, "state", "") or "").upper() in {"R", "P"}:
            return sub
    return movies[0] if movies else None


def load_movie_rules(groups: List[str]) -> List[str]:
    """
    读取电影规则组的档位表达式（按优先级从高到低）。

    :param groups: 订阅使用的规则组名称
    :return: 档位表达式列表
    """
    try:
        from app.application.rules import RuleHelper

        helper = RuleHelper()
        all_groups = helper.get_rule_groups()
    except Exception as err:  # noqa: BLE001
        logger.warning(f"BDMV Remux：读取规则组失败 {err}")
        return []
    wanted = set(groups or [])
    for group in all_groups or []:
        if group.name in wanted:
            text = str(getattr(group, "rule_string", "") or "")
            return [item.strip() for item in text.split(">") if item.strip()]
    return []


def score_of_rank(rank: int) -> int:
    """
    档位换算分数：第 1 档 = 100，每档递减 1。

    :param rank: 档位号（从 1 开始）
    :return: 分数
    """
    return PERFECT_PRIORITY - (rank - 1)


def rank_of_score(score: int) -> int:
    """
    分数反推档位。

    :param score: 分数
    :return: 档位号
    """
    return PERFECT_PRIORITY - score + 1


def _has_remux(rule: str) -> bool:
    """判断档位表达式是否要求 REMUX。"""
    return "REMUX" in rule.upper()


def next_remux_rank(rules: List[str], current_rank: int) -> Tuple[int, str]:
    """
    从当前档位向上找第一个含 REMUX 的档位。

    :param rules: 档位表达式列表
    :param current_rank: 当前档位号
    :return: (档位号, 表达式)；找不到时返回 (0, "")
    """
    for index in range(current_rank - 1, 0, -1):
        if _has_remux(rules[index - 1]):
            return index, rules[index - 1]
    return 0, ""


def lowest_remux_rank_for(rules: List[str], resolution: str) -> Tuple[int, str]:
    """
    取指定分辨率下最低（最靠后）的一档 REMUX。

    :param rules: 档位表达式列表
    :param resolution: 4K / 1080P / 720P / 480P
    :return: (档位号, 表达式)；该分辨率没有 REMUX 档时返回 (0, "")
    """
    target = (resolution or "").upper()
    if not target:
        return 0, ""
    found: Tuple[int, str] = (0, "")
    for index, rule in enumerate(rules, start=1):
        upper = rule.upper()
        if not _has_remux(upper):
            continue
        if target == "4K":
            # 4K 档位里也可能出现 1080P 字样，必须排除
            if "4K" not in upper or "1080P" in upper:
                continue
        elif target not in upper:
            continue
        found = (index, rule)
    return found


def _resolution_of(item: Any) -> str:
    """
    从任务对象推断成品分辨率标签。

    插件在扫描时把分辨率写在 video_range_text（如「1080p 8bit」）或
    video_range 里，这里统一归一化为 4K/1080P/720P/480P。

    :param item: 原盘任务
    :return: 分辨率标签；无法判断时返回空字符串
    """
    text = f"{getattr(item, 'video_range_text', '') or ''} {getattr(item, 'video_range', '') or ''}".upper()
    # 扫描时的字段可能缺失（例如手动触发、旧记录），退回到成品 MKV 实测分辨率
    if not any(tag in text for tag in ("2160", "4K", "UHD", "1080", "720", "576", "480")):
        probed = _probe_output_resolution(item)
        if probed:
            return probed
    if "2160" in text or "4K" in text or "UHD" in text:
        return "4K"
    if "1080" in text:
        return "1080P"
    if "720" in text:
        return "720P"
    if "576" in text or "480" in text:
        return "480P"
    return ""


def _write_priority(sid: int, score: int) -> bool:
    """
    在宿主同步事务中写入订阅优先级（SubscribeOper.update 只 flush，不会提交）。

    :param sid: 订阅 ID
    :param score: 目标分数
    :return: 是否写入成功
    """
    from app.db.models.subscribe import Subscribe
    from app.db.uow import run_sync_transaction

    def _apply(session: Any) -> bool:
        """在事务内更新优先级。"""
        row = session.get(Subscribe, sid)
        if row is None:
            return False
        row.current_priority = score
        return True

    return bool(run_sync_transaction(_apply))


def process_subscription_priority(item: Any, mode: str, dry_run: bool = False) -> LockResult:
    """
    按指定模式处理订阅优先级。

    :param item: 原盘任务
    :param mode: off / bump / lock
    :param dry_run: 只计算不写入
    :return: 处理结果
    """
    result = LockResult()
    if mode == MODE_OFF:
        result.message = "按设置不处理订阅优先级"
        return result
    if _identity(item) is None:
        result.message = "缺少媒体身份，跳过"
        return result

    try:
        subscription = find_subscription(item)
    except QueryFailed as err:
        result.message = f"{err}（未改动订阅）"
        logger.warning(f"BDMV Remux：{result.message}")
        return result
    if subscription is None:
        result.message = "该影片没有对应订阅，无需处理"
        return result

    result.subscribe_name = str(getattr(subscription, "name", "") or "")
    result.old_priority = getattr(subscription, "current_priority", None)
    if not bool(getattr(subscription, "best_version", False)):
        result.message = "该订阅未开启洗版，无需处理"
        return result

    old = int(result.old_priority or 0)

    if mode == MODE_LOCK:
        if old >= PERFECT_PRIORITY:
            result.new_priority = old
            result.message = "订阅已是完成状态，无需改动"
            return result
        target = PERFECT_PRIORITY
    elif mode == MODE_BUMP:
        rules = load_movie_rules(list(getattr(subscription, "filter_groups", None) or []))
        if not rules:
            result.message = "订阅未配置可用规则组，无法计算档位，跳过"
            return result
        if old > 0:
            rank, rule = next_remux_rank(rules, rank_of_score(old))
            source_text = f"当前 {old} 分"
        else:
            resolution = _resolution_of(item)
            rank, rule = lowest_remux_rank_for(rules, resolution)
            if rank:
                source_text = f"原盘无有效分数，按 {resolution or '未知分辨率'} 取最低 REMUX 档"
            else:
                result.message = (
                    f"原盘无有效分数，且 {resolution or '该分辨率'} 在规则组中没有 REMUX 档，跳过"
                )
                return result
        if not rank:
            result.message = f"{source_text}，未找到更高的 REMUX 档位，跳过"
            return result
        target = score_of_rank(rank)
        result.target_rule = rule
        if target <= old:
            result.new_priority = old
            result.message = f"{source_text}，目标档位 {rank}（{target} 分）不高于当前值，保持不变"
            return result
        logger.info(f"BDMV Remux：{result.subscribe_name} {source_text} → 目标第 {rank} 档（{target} 分）")
    else:
        result.message = f"未知的处理模式：{mode}"
        return result

    result.new_priority = target
    if dry_run:
        result.message = f"[试算] 将把优先级 {old} 调整为 {target}"
        return result

    try:
        applied = _write_priority(int(getattr(subscription, "id")), target)
    except Exception as err:  # noqa: BLE001
        result.message = f"写入订阅优先级失败：{err}"
        logger.warning(f"BDMV Remux：{result.message}")
        return result
    if not applied:
        result.message = "写入订阅优先级失败：订阅未找到"
        return result

    result.written = True
    if mode == MODE_LOCK:
        result.message = f"优先级 {old} → {target}，已标记为最佳版本，不再洗版"
    else:
        result.message = f"优先级 {old} → {target}（第 {rank_of_score(target)} 档），仍可被更高档位洗版"
    logger.info(f"BDMV Remux：{result.subscribe_name} {result.message}")
    return result

def _probe_output_resolution(item: Any) -> str:
    """
    读取已生成成品的实际分辨率（扫描字段缺失时兜底）。

    :param item: 原盘任务
    :return: 分辨率标签；无法判断时返回空字符串
    """
    import subprocess
    from pathlib import Path

    output_dir = str(getattr(item, "output_dir", "") or "")
    output_name = str(getattr(item, "output_name", "") or "")
    if not output_dir or not output_name:
        return ""
    path = Path(output_dir) / output_name
    if not path.is_file():
        return ""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    text = (result.stdout or "").strip()
    if not text:
        return ""
    try:
        height = int(text.split(",")[-1])
    except (IndexError, ValueError):
        return ""
    if height >= 2000:
        return "4K"
    if height >= 1000:
        return "1080P"
    if height >= 700:
        return "720P"
    return "480P"
