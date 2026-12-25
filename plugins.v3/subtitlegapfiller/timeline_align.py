"""字幕时间轴对齐：FFT 互相关 + 多帧率比搜索 + 置信度判定。

思路来自音频对齐的通用做法：把「哪里有声音」转成 0/1 信号，
通过 FFT 卷积找出让两条信号重合度最高的平移量，同时对多个常见帧率比各算一次，
取分数最高者。这里额外加了置信度与风险标记，避免把对错的偏移直接写进字幕。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.log import logger

from .timeline_vad import SAMPLE_RATE

# 常见帧率比：PAL/NTSC 互相转换会产生固定比例偏差
FRAMERATE_RATIOS: Tuple[float, ...] = (
    1.0,
    1.001001001001001,      # 24 -> 23.976
    1.0427093760427095,     # 23.976 -> 25
    1.0416666666666667,     # 24 -> 25
    0.9989999999999999,     # 23.976 -> 24
    0.9590399999999999,     # 25 -> 23.976
    0.96,                   # 25 -> 24
)

MIN_CONFIDENT_SCORE = 0.35   # 归一化后的最低可接受分数
MIN_SCORE_MARGIN = 0.02      # 最优与次优的最小差距
RISKY_OFFSET_SECONDS = 120   # 超过 2 分钟视为高风险
# 变帧率候选要比纯平移候选高出这个比例，才认为真的存在帧率漂移（见 align()）
SCALE_GAIN_MIN_RATIO = 1.15


@dataclass
class AlignmentResult:
    """一次对齐的完整结论。"""

    offset_seconds: float
    scale_factor: float        # 施加到字幕上的缩放比例（修正值，非产生偏差的比例）
    score: float
    score_margin: float
    confidence: str            # high / medium / low / rejected
    risk_flags: List[str]
    base_source: str

    def brief(self) -> Dict[str, Any]:
        """
        转成可 JSON 序列化的简要结果。

        :return: 字典
        """
        return {
            "offset_seconds": round(self.offset_seconds, 3),
            "scale_factor": round(self.scale_factor, 6),
            "score": round(self.score, 4),
            "score_margin": round(self.score_margin, 4),
            "confidence": self.confidence,
            "risk_flags": list(self.risk_flags),
            "base_source": self.base_source,
            "detected_drift": round(1.0 / self.scale_factor, 6) if self.scale_factor else 1.0,
        }


def _np() -> Any:
    """
    延迟导入 numpy。

    :return: numpy
    """
    import numpy as np

    return np


def _next_power_of_two(value: int) -> int:
    """
    向上取最近的 2 的幂，FFT 更快。

    :param value: 数值
    :return: 2 的幂
    """
    if value <= 1:
        return 1
    return 1 << (int(value) - 1).bit_length()


def _second_peak(values: Any, best_index: int, suppress_radius: int) -> float:
    """
    屏蔽最优峰附近后取次高峰，用于判断匹配是否明确。

    :param values: 卷积结果
    :param best_index: 最优峰下标
    :param suppress_radius: 屏蔽半径
    :return: 次高峰值
    """
    np = _np()
    work = np.array(values, copy=True)
    if work.size <= 1:
        return float("-inf")
    start = max(0, int(best_index) - int(suppress_radius))
    end = min(work.size, int(best_index) + int(suppress_radius) + 1)
    work[start:end] = -np.inf
    if not np.isfinite(work).any():
        return float("-inf")
    return float(np.nanmax(work))


def fft_fit(ref: Any, sub: Any, max_offset_samples: int) -> Tuple[int, float, float]:
    """
    用 FFT 卷积求最佳平移量。

    :param ref: 参考信号
    :param sub: 待对齐信号
    :param max_offset_samples: 最大搜索偏移（采样点）
    :return: (偏移采样点, 最优分数, 与次优的差值)
    """
    np = _np()
    ref = np.asarray(ref, dtype=np.float32)
    sub = np.asarray(sub, dtype=np.float32)
    if ref.size == 0 or sub.size == 0:
        raise ValueError("empty VAD features")
    total = _next_power_of_two(int(ref.size + sub.size))
    power2_sub = np.zeros(total, dtype=np.float32)
    power2_sub[total - sub.size:] = sub
    power2_ref = np.zeros(total, dtype=np.float32)
    power2_ref[: ref.size] = ref
    power2_ref = power2_ref[::-1]

    convolve = np.fft.ifft(np.fft.fft(power2_sub) * np.fft.fft(power2_ref)).real

    if max_offset_samples:
        center = convolve.size - 1 - sub.size
        start = max(0, center - max_offset_samples)
        end = min(convolve.size, center + max_offset_samples + 1)
        if start > 0:
            convolve[:start] = -np.inf
        if end < convolve.size:
            convolve[end:] = -np.inf

    best_index = int(np.nanargmax(convolve))
    best_score = float(convolve[best_index])
    best_offset = int(convolve.size - 1 - best_index - sub.size)
    second = _second_peak(convolve, best_index, suppress_radius=max(1, SAMPLE_RATE * 5))
    margin = best_score - second if second != float("-inf") else best_score
    return best_offset, best_score, float(margin)


def align(base_signal: Any, events: Sequence[Tuple[int, int, str]], *, max_offset_seconds: int,
          base_source: str = "") -> Optional[AlignmentResult]:
    """
    对一组字幕事件做多帧率比搜索，返回最佳对齐结论。

    :param base_signal: 参考信号
    :param events: 字幕事件 [(起, 止, 文本)]（毫秒）
    :param max_offset_seconds: 最大允许偏移（秒）
    :param base_source: 参考信号来源标识
    :return: 对齐结果；无有效候选时返回 None
    """
    from .timeline_vad import events_to_vad

    np = _np()
    base = np.asarray(base_signal, dtype=np.float32)
    if base.size < SAMPLE_RATE or not events:
        return None
    max_offset_samples = int(abs(max_offset_seconds) * SAMPLE_RATE)
    # 参考信号的时长决定序列长度，避免不同长度带来的归一化偏差
    duration = base.size / float(SAMPLE_RATE)

    candidates: List[Dict[str, Any]] = []
    ratios = list(FRAMERATE_RATIOS)
    last_end = max(end for _s, end, _t in events) / 1000.0
    if last_end > 0:
        inferred = duration / last_end
        if 0.5 < inferred < 2.0 and all(abs(inferred - item) > 1e-6 for item in ratios):
            ratios.append(inferred)

    for ratio in ratios:
        signal = events_to_vad(events, scale_factor=ratio, duration=duration)
        if signal.size < SAMPLE_RATE:
            continue
        # 长度对齐到参考信号
        if signal.size < base.size:
            signal = np.pad(signal, (0, base.size - signal.size))
        elif signal.size > base.size:
            signal = signal[: base.size]
        try:
            offset, score, margin = fft_fit(base, signal, max_offset_samples)
        except Exception as err:
            logger.debug(f"字幕补齐：帧率比 {ratio} 对齐失败 {err}")
            continue
        if abs(offset) > max_offset_samples:
            continue
        # 用「参考信号有声点数 × 待对齐信号有声点数」的几何均值做归一化：
        # 只用序列长度会把不同长度的片子分数拉偏，这个分母与匹配本身规模一致
        ref_active = float(np.count_nonzero(base))
        sub_active = float(np.count_nonzero(signal))
        norm = max(1.0, float(np.sqrt(max(1.0, ref_active) * max(1.0, sub_active))))
        candidates.append({
            "offset": offset,
            "score": score / norm,
            "margin": margin / norm,
            "ratio": float(ratio),
            "active": float(np.mean(signal > 0)),
        })

    if not candidates:
        return None
    candidates.sort(key=lambda item: item["score"], reverse=True)
    best = candidates[0]
    # 帧率缩放只在「确实明显更好」时才采用：否则 1.0427（23.976→25）这个固定档位
    # 会把本来只是整体平移的字幕也按 4% 拉伸一遍，反而把对齐算歪。
    # 要求变帧率候选比「纯平移」候选高出一定比例，才承认真的存在帧率漂移。
    if abs(float(best["ratio"]) - 1.0) > 1e-6:
        plain = next((item for item in candidates if abs(float(item["ratio"]) - 1.0) <= 1e-6), None)
        if plain is not None and best["score"] < plain["score"] * SCALE_GAIN_MIN_RATIO:
            candidates.remove(best)
            candidates.insert(0, {**plain, "score": plain["score"]})
            best = plain
    second_score = candidates[1]["score"] if len(candidates) > 1 else 0.0
    offset_seconds = best["offset"] / float(SAMPLE_RATE)
    confidence, risks = judge(
        offset_seconds=offset_seconds,
        scale_factor=best["ratio"],
        score=best["score"],
        score_margin=best["score"] - second_score,
        active_ratio=best["active"],
        max_offset_seconds=max_offset_seconds,
    )
    return AlignmentResult(
        offset_seconds=offset_seconds,
        scale_factor=best["ratio"],
        score=best["score"],
        score_margin=best["score"] - second_score,
        confidence=confidence,
        risk_flags=risks,
        base_source=base_source,
    )


def judge(*, offset_seconds: float, scale_factor: float, score: float, score_margin: float,
          active_ratio: float, max_offset_seconds: int) -> Tuple[str, List[str]]:
    """
    按多项风险信号判定置信度。

    :param offset_seconds: 偏移秒数
    :param scale_factor: 帧率比
    :param score: 归一化分数
    :param score_margin: 与次优的差距
    :param active_ratio: 字幕占用比例
    :param max_offset_seconds: 配置的最大偏移
    :return: (置信度, 风险标记)
    """
    risks: List[str] = []
    abs_offset = abs(float(offset_seconds))
    if abs_offset > max_offset_seconds:
        risks.append("offset_over_configured_max")
    if abs_offset >= max(0.0, float(max_offset_seconds) - 1.0):
        risks.append("boundary_offset")
    if abs_offset > RISKY_OFFSET_SECONDS:
        risks.append("offset_over_120s")
    if score < MIN_CONFIDENT_SCORE:
        risks.append("low_score")
    if score_margin < MIN_SCORE_MARGIN:
        risks.append("weak_score_margin")
    if active_ratio <= 0.01 or active_ratio >= 0.95:
        risks.append("unstable_subtitle_activity")
    if abs(float(scale_factor) - 1.0) > 0.08:
        risks.append("unusual_scale_factor")

    blocking = {"offset_over_configured_max", "boundary_offset", "low_score"}
    if risks and blocking & set(risks):
        return "rejected", risks
    if "offset_over_120s" in risks or "weak_score_margin" in risks or "unstable_subtitle_activity" in risks:
        return "low", risks
    if abs(float(scale_factor) - 1.0) > 1e-4:
        return "medium", risks
    return "high", risks


def should_apply(result: AlignmentResult, *, min_offset_seconds: float) -> bool:
    """
    判断是否应该真正写入调整结果。

    只有高/中置信度、且偏移超过最小阈值的才自动应用。

    :param result: 对齐结果
    :param min_offset_seconds: 最小偏移（秒），小于此值视为无需调整
    :return: 是否应用
    """
    if result.confidence not in {"high", "medium"}:
        return False
    if abs(result.offset_seconds) < max(0.0, float(min_offset_seconds)):
        return False
    return True
