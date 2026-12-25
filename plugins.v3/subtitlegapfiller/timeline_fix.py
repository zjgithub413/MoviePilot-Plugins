"""字幕时间轴校正：对已存在的单条或整季外挂字幕做平移 / 帧率缩放。

流程：提取参考信号 → 与目标字幕做 FFT 对齐 → 判定置信度 → 足够可信才改写。
改写前把原字幕备份成 `<名字>.bak`，出错可直接还原。
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.log import logger

from .timeline_align import AlignmentResult, align, should_apply
from .timeline_vad import build_base_signal, dependencies_ready, load_subtitle_events


def _pysubs2() -> Any:
    """
    延迟导入 pysubs2。

    :return: pysubs2
    """
    import pysubs2

    return pysubs2


def apply_alignment(sub_path: Path, result: AlignmentResult, *, backup: bool = True) -> Dict[str, Any]:
    """
    按对齐结果改写字幕时间轴。

    先按帧率比缩放时间戳，再整体平移偏移量。

    :param sub_path: 字幕路径
    :param result: 对齐结果
    :param backup: 是否备份原文件
    :return: 执行结果
    """
    try:
        pysubs2 = _pysubs2()
        subs = pysubs2.load(str(sub_path))
    except Exception as err:
        return {"success": False, "reason": f"读取字幕失败：{err}"}

    if backup:
        try:
            backup_path = sub_path.with_suffix(sub_path.suffix + ".bak")
            if not backup_path.exists():
                shutil.copy2(sub_path, backup_path)
        except Exception as err:
            logger.warning(f"字幕补齐：备份字幕失败 {sub_path} {err}")

    ratio = float(result.scale_factor or 1.0)
    if abs(ratio - 1.0) > 1e-6:
        try:
            # pysubs2 1.9 起移除了 SSAFile.scale()，改为 transform_framerate(in_fps, out_fps)，
            # 语义是「按 in/out 的比例缩放时间戳」，因此传 (ratio, 1.0) 与此前 scale(ratio) 等价。
            # 老版本没有这个接口，退回 scale()，两边都能用。
            if hasattr(subs, "transform_framerate"):
                subs.transform_framerate(ratio, 1.0)
            else:
                subs.scale(ratio)
        except Exception as err:
            return {"success": False, "reason": f"帧率缩放失败：{err}"}
    offset_ms = int(round(float(result.offset_seconds) * 1000))
    if offset_ms:
        try:
            subs.shift(s=offset_ms / 1000.0)
        except Exception as err:
            return {"success": False, "reason": f"平移失败：{err}"}

    # 把负时间戳拉回 0，避免生成非法事件
    try:
        earliest = min((line.start for line in subs), default=0)
        if earliest < 0:
            subs.shift(ms=-earliest)
    except Exception:
        pass

    try:
        subs.save(str(sub_path))
    except Exception as err:
        return {"success": False, "reason": f"写回字幕失败：{err}"}
    return {
        "success": True,
        "offset_seconds": round(result.offset_seconds, 3),
        "scale_factor": round(float(result.scale_factor or 1.0), 6),
        "confidence": result.confidence,
    }


def fix_subtitle(video: Path, sub_path: Path, *, cache_root: Path, max_offset_seconds: int = 700,
                 min_offset_seconds: float = 0.2, ttl_hours: int = 0, ttl_unit: str = "hour",
                 allow_risky: bool = False) -> Dict[str, Any]:
    """
    对单个视频的单条字幕做时间轴校正。

    :param video: 视频路径
    :param sub_path: 字幕路径
    :param cache_root: VAD 缓存目录
    :param max_offset_seconds: 最大允许偏移
    :param min_offset_seconds: 最小有效偏移
    :param ttl_hours: 缓存有效期
    :param allow_risky: 是否允许低置信度结果也写入
    :return: 结果字典
    """
    status = dependencies_ready()
    if not status.get("available"):
        return {"success": False, "status": "依赖缺失", "reason": str(status)}

    events = load_subtitle_events(sub_path)
    if len(events) < 30:
        return {"success": False, "status": "跳过", "reason": f"字幕事件过少（{len(events)}）"}

    base, source = build_base_signal(video, cache_root, ttl_hours=ttl_hours, ttl_unit=ttl_unit)
    if base is None:
        return {"success": False, "status": "跳过", "reason": "无法获取参考信号（无内封字幕且音轨不可读）"}

    result = align(base, events, max_offset_seconds=max_offset_seconds, base_source=source)
    if result is None:
        return {"success": False, "status": "无法对齐", "reason": "没有任何可用的对齐候选"}

    apply_flag = should_apply(result, min_offset_seconds=min_offset_seconds)
    if not apply_flag and allow_risky and result.confidence == "low":
        apply_flag = True
    if not apply_flag:
        return {"success": False, "status": "未应用", "reason": f"置信度 {result.confidence}",
                "alignment": result.brief()}

    applied = apply_alignment(sub_path, result)
    return {
        "success": bool(applied.get("success")),
        "status": "已调整" if applied.get("success") else "失败",
        "reason": applied.get("reason") or sub_path.name,
        "alignment": result.brief(),
    }


def find_subtitles(video: Path) -> List[Path]:
    """
    找出与视频配对的外挂字幕。

    :param video: 视频路径
    :return: 字幕路径列表
    """
    from .ranking import matching_subtitles

    return matching_subtitles(video)
