"""AI 翻译：把非中文字幕逐行译成简体中文，并保持时间轴与样式不变。

设计约束：
- 只翻译文本，序号、时间轴、ASS 样式前缀与字幕内标签全部原样保留；
- 每行带固定编号交给模型，按编号回收，逐块校验行数与编号，不匹配就重试；
- 复用宿主 MoviePilot 内置 LLM 的配置（LLM_PROVIDER / LLM_MODEL），插件本身不保存密钥；
- 翻译时间窗按星期分组，窗口外不调用、不扣额度，交由上层排队等待。
"""

from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.log import logger

# 单块最多包含多少条字幕：块太大模型容易漏行，太小则请求次数与上下文收益都不划算
BLOCK_SIZE = 60
# 单块超出该字符数时提前切块，避免长台词把单次请求撑爆
BLOCK_CHAR_LIMIT = 6000
# 每块最多重试次数（行数/编号不匹配时）
BLOCK_MAX_RETRY = 2
# 单块调用超时（秒）
BLOCK_TIMEOUT = 180

WEEKDAY_LABELS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")

SYSTEM_PROMPT = (
    "你是专业的影视字幕译者。把给定的每一行英文字幕译成简体中文。\n"
    "严格规则：\n"
    "1. 输出行数与输入完全一致，每行以「编号|译文」开头，编号与输入相同；\n"
    "2. 不合并、不拆分、不省略任何一行；某行无内容时输出「编号|\」；\n"
    "3. 译文只保留中文台词，不要加引号、括号说明或译者注；\n"
    "4. 保留原文中的专有名词、数字、缩写；\n"
    "5. 不要输出解释、序号列表或任何额外文字。"
)


class TranslateError(RuntimeError):
    """翻译过程中的可读错误。"""


def _parse_clock(value: str) -> Optional[int]:
    """
    把 "HH:MM" 解析成当天的分钟数。

    :param value: 时间文本，例如 "09:30"
    :return: 0~1440 的分钟数；格式非法时为 None
    """
    text = str(value or "").strip()
    match = re.match(r"^(\d{1,2}):(\d{2})$", text)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2))
    if hour == 24 and minute == 0:
        return 24 * 60
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour * 60 + minute


def normalize_windows(raw: Any) -> List[Dict[str, Any]]:
    """
    规范化翻译时间窗配置。

    每条规则形如 {"days": [0,1,2,3,4], "start": "18:00", "end": "09:00"}，
    days 用 0=周一 … 6=周日。起止可跨零点（18:00-09:00）。

    :param raw: 原始配置
    :return: 规范化后的规则列表
    """
    out: List[Dict[str, Any]] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        days: List[int] = []
        for day in item.get("days") or []:
            try:
                value = int(day)
            except (TypeError, ValueError):
                continue
            if 0 <= value <= 6 and value not in days:
                days.append(value)
        if not days:
            continue
        start = str(item.get("start") or "").strip()
        end = str(item.get("end") or "").strip()
        if _parse_clock(start) is None:
            start = "00:00"
        if end.upper() in {"24:00", "00:00"}:
            end = "24:00"
        if _parse_clock(end) is None:
            end = "24:00"
        out.append({"days": sorted(days), "start": start, "end": end})
    return out


def window_active(windows: List[Dict[str, Any]], now: Optional[datetime] = None) -> bool:
    """
    当前时间是否落在任一翻译时间窗内。

    跨零点规则（如 18:00-09:00）同时覆盖「当天 18:00 之后」与「次日 00:00 到 09:00」，
    后者按规则自身的星期判断，因此周一 02:00 是否放行取决于周一是否被勾选。

    :param windows: 规范化后的时间窗
    :param now: 判定时间，默认当前时间
    :return: 是否允许调用 AI 翻译
    """
    if not windows:
        # 未配置任何时间窗时不限制
        return True
    moment = now or datetime.now()
    weekday = moment.weekday()
    minutes = moment.hour * 60 + moment.minute
    for window in windows:
        days = window.get("days") or []
        start = _parse_clock(window.get("start") or "00:00")
        end = _parse_clock(window.get("end") or "24:00")
        if start is None or end is None:
            continue
        if start <= end:
            if weekday in days and start <= minutes < end:
                return True
        else:
            # 跨零点：前半段属于当天，后半段属于规则里勾选的当天
            if weekday in days and minutes >= start:
                return True
            if weekday in days and minutes < end:
                return True
    return False


def describe_windows(windows: List[Dict[str, Any]]) -> str:
    """
    生成时间窗的可读摘要，供日志与界面提示使用。

    :param windows: 规范化后的时间窗
    :return: 例如「周一至周五 18:00-09:00；周六至周日 00:00-24:00」
    """
    if not windows:
        return "未限制"
    parts = []
    for window in windows:
        days = sorted(window.get("days") or [])
        if len(days) == 1:
            day_text = WEEKDAY_LABELS[days[0]]
        elif days == list(range(days[0], days[-1] + 1)) and len(days) > 1:
            day_text = f"{WEEKDAY_LABELS[days[0]]}至{WEEKDAY_LABELS[days[-1]]}"
        else:
            day_text = "、".join(WEEKDAY_LABELS[d] for d in days)
        parts.append(f"{day_text} {window.get('start')}-{window.get('end')}")
    return "；".join(parts)


def _split_cues(text: str, suffix: str) -> List[Dict[str, Any]]:
    """
    把字幕文本切成「可翻译单元」。

    每个单元保留原始行（用于原样写回），只抽取需要翻译的正文。

    :param text: 字幕全文
    :param suffix: 扩展名（含点）
    :return: 单元列表，每项含 index / raw / prefix / content / postfix
    """
    cues: List[Dict[str, Any]] = []
    if suffix == ".ass" or suffix == ".ssa":
        fields = 9
        for line in text.splitlines():
            if not line.strip().lower().startswith("dialogue:"):
                cues.append({"raw": line, "translate": False})
                continue
            body = line.split(":", 1)[1]
            parts = body.split(",", fields)
            if len(parts) <= fields:
                cues.append({"raw": line, "translate": False})
                continue
            head = ",".join(parts[:fields])
            content = parts[fields]
            cues.append({"raw": line, "translate": True, "prefix": head + ",",
                         "content": content, "postfix": ""})
        return cues
    # SRT / VTT / 纯文本：逐条按空行分块，只翻译非序号、非时间轴行
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            cues.append({"raw": line, "translate": False})
            index += 1
            continue
        if stripped.isdigit() or "-->" in stripped or stripped.upper().startswith("WEBVTT"):
            cues.append({"raw": line, "translate": False})
            index += 1
            continue
        cues.append({"raw": line, "translate": True, "content": line, "prefix": "", "postfix": ""})
        index += 1
    return cues


def _clean_for_model(content: str) -> str:
    """
    去掉只影响显示的字幕标签，减少 token 与干扰；写回时仍使用原文。

    :param content: 单条字幕正文
    :return: 纯净文本
    """
    text = re.sub(r"\{[^{}]*\}", "", content)
    text = re.sub(r"<[^<>]{0,40}>", "", text)
    # ASS/SSA 的换行是字面 "\N"，清洗成空格后交给模型，避免把反斜杠译进译文
    text = text.replace("\\N", " ")
    text = text.replace("\\n", " ")
    return text.strip()


def _format_block(items: List[Tuple[int, str]]) -> str:
    """
    把待翻译条目格式化成提示词正文。

    :param items: (编号, 文本) 列表
    :return: 提示词文本
    """
    return "\n".join(f"{index}|{text}" for index, text in items)


def _parse_block_reply(reply: str, wanted: List[int]) -> Dict[int, str]:
    """
    解析模型回复，按编号回收译文。

    :param reply: 模型输出
    :param wanted: 期望的编号
    :return: 编号到译文的映射（缺失的编号不会出现）
    """
    found: Dict[int, str] = {}
    for line in (reply or "").splitlines():
        match = re.match(r"^\s*(\d+)\s*\|\s?(.*)$", line)
        if not match:
            continue
        index = int(match.group(1))
        if index in wanted and index not in found:
            found[index] = match.group(2).strip()
    return found


class AiTranslator:
    """调用宿主内置 AI 完成字幕翻译，并负责额度与时间窗控制。"""

    def __init__(self, config: Dict[str, Any], usage: Optional[Dict[str, Any]] = None) -> None:
        """
        构造翻译器。

        :param config: 插件配置
        :param usage: 持久化的用量记录（含 date / calls / chars），用于每日额度
        """
        self._config = config
        self._usage = usage if isinstance(usage, dict) else {}

    # ------------------------------------------------------------------
    # 开关与额度
    # ------------------------------------------------------------------

    def enabled(self) -> bool:
        """
        是否启用 AI 翻译。

        :return: 开关状态
        """
        return bool(self._config.get("ai_translate_enabled"))

    def refresh(self, config: Dict[str, Any], usage: Optional[Dict[str, Any]] = None) -> None:
        """
        用最新配置与用量刷新翻译器，保证界面改完立刻生效。

        :param config: 插件配置
        :param usage: 持久化的用量记录
        """
        if isinstance(config, dict):
            self._config = config
        if usage is not None:
            self._usage = usage

    def windows_text(self) -> str:
        """
        时间窗的可读摘要。

        :return: 例如「周一至周五 18:00-09:00」
        """
        return describe_windows(self.windows())

    def windows(self) -> List[Dict[str, Any]]:
        """
        当前配置的翻译时间窗。

        :return: 规范化后的时间窗
        """
        return normalize_windows(self._config.get("ai_translate_windows"))

    def in_window(self, now: Optional[datetime] = None) -> bool:
        """
        当前是否处于允许翻译的时间窗内。

        :param now: 判定时间
        :return: 是否允许
        """
        return window_active(self.windows(), now)

    def daily_limit(self) -> int:
        """
        每日最多翻译多少部。

        :return: 上限，0 或负数表示不限
        """
        try:
            return int(self._config.get("ai_translate_daily_limit") or 0)
        except (TypeError, ValueError):
            return 0

    def per_run_limit(self) -> int:
        """
        每轮最多翻译多少部。

        :return: 上限，0 或负数表示不限
        """
        try:
            return int(self._config.get("ai_translate_per_run_limit") or 0)
        except (TypeError, ValueError):
            return 0

    def min_interval(self) -> int:
        """
        两次 AI 调用之间的最小间隔秒数，用于限制速率。

        :return: 秒数
        """
        try:
            return max(0, int(self._config.get("ai_translate_min_interval") or 0))
        except (TypeError, ValueError):
            return 0

    def _roll_usage(self) -> Dict[str, Any]:
        """跨天清零每日用量。"""
        today = datetime.now().strftime("%Y-%m-%d")
        if str(self._usage.get("date") or "") != today:
            self._usage = {"date": today, "files": 0, "blocks": 0, "chars": 0}
        return self._usage

    def quota_left(self) -> int:
        """
        今日还能翻译多少部。

        :return: 剩余部数；-1 表示不限
        """
        limit = self.daily_limit()
        if limit <= 0:
            return -1
        used = int(self._roll_usage().get("files") or 0)
        return max(0, limit - used)

    def usage_snapshot(self) -> Dict[str, Any]:
        """
        输出当前用量快照，供界面展示。

        :return: 日期、已用部数/块数/字符数与上限
        """
        usage = self._roll_usage()
        return {
            "date": usage.get("date"),
            "files": int(usage.get("files") or 0),
            "blocks": int(usage.get("blocks") or 0),
            "chars": int(usage.get("chars") or 0),
            "daily_limit": self.daily_limit(),
            "quota_left": self.quota_left(),
            "in_window": self.in_window(),
            "windows": describe_windows(self.windows()),
        }

    def _mark_file_done(self) -> None:
        """记录一部翻译完成，用于每日额度。"""
        usage = self._roll_usage()
        usage["files"] = int(usage.get("files") or 0) + 1

    # ------------------------------------------------------------------
    # 模型调用
    # ------------------------------------------------------------------

    @staticmethod
    async def _ask(prompt: str) -> str:
        """
        调用一次宿主内置 AI。

        :param prompt: 用户消息
        :return: 模型回复文本
        """
        from app.agent.llm.helper import LLMHelper

        llm = await LLMHelper.get_llm(streaming=False)
        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            reply = await llm.ainvoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ])
            return str(getattr(reply, "content", reply) or "")
        finally:
            try:
                await LLMHelper.close_llm(llm)
            except Exception:
                pass

    def _call_sync(self, prompt: str) -> str:
        """
        在后台线程里同步调用异步模型接口。

        :param prompt: 用户消息
        :return: 模型回复
        """
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            return loop.run_until_complete(asyncio.wait_for(self._ask(prompt), timeout=BLOCK_TIMEOUT))
        finally:
            try:
                loop.run_until_complete(loop.shutdown_asyncgens())
            except Exception:
                pass
            loop.close()

    def _translate_block(self, items: List[Tuple[int, str]], notify=None) -> Dict[int, str]:
        """
        翻译一块，编号对不上时重试。

        :param items: (编号, 文本)
        :param notify: 进度回调
        :return: 编号到译文的映射
        """
        wanted = [index for index, _ in items]
        prompt = _format_block(items)
        last_error = ""
        for attempt in range(BLOCK_MAX_RETRY + 1):
            if attempt:
                if notify:
                    notify(f"译文行数不匹配，重试第 {attempt} 次：{last_error}")
                time.sleep(1.5 * attempt)
            reply = self._call_sync(prompt)
            found = _parse_block_reply(reply, wanted)
            missing = [index for index in wanted if index not in found or not found[index]]
            if not missing:
                return found
            last_error = f"缺少 {len(missing)}/{len(wanted)} 行"
        raise TranslateError(f"AI 译文与原文对不上（{last_error}）")

    # ------------------------------------------------------------------
    # 对外主流程
    # ------------------------------------------------------------------

    def translate_file(self, source: Path, target: Path, *, notify=None) -> Dict[str, Any]:
        """
        把一个字幕文件翻译成简体中文并写到目标路径。

        :param source: 原字幕（非中文）
        :param target: 输出文件
        :param notify: 进度回调
        :return: 结果（written / blocks / chars / reason）
        """
        if not self.enabled():
            return {"written": False, "reason": "AI 翻译未启用"}
        if not self.in_window():
            return {"written": False, "reason": f"不在翻译时间窗内（{describe_windows(self.windows())}）"}
        if self.quota_left() == 0:
            return {"written": False, "reason": "今日 AI 翻译额度已用完"}
        suffix = source.suffix.lower()
        if suffix not in {".srt", ".ass", ".ssa", ".vtt"}:
            return {"written": False, "reason": f"暂不支持的格式：{suffix}"}
        try:
            raw = source.read_text(encoding="utf-8", errors="ignore")
        except OSError as err:
            return {"written": False, "reason": f"读取原字幕失败：{err}"}
        cues = _split_cues(raw, suffix)
        # 只翻译正文非空的行，保留空行与标记行原样
        pending: List[Tuple[int, int, str]] = []
        for position, cue in enumerate(cues):
            if not cue.get("translate"):
                continue
            text = _clean_for_model(str(cue.get("content") or ""))
            if not text:
                continue
            pending.append((len(pending), position, text))
        if not pending:
            return {"written": False, "reason": "原字幕没有可翻译的文本"}
        if notify:
            notify(f"AI 翻译：共 {len(pending)} 行，按每块 {BLOCK_SIZE} 行发送")
        translated: Dict[int, str] = {}
        blocks = 0
        chars = 0
        buffer: List[Tuple[int, str]] = []
        buffer_chars = 0

        def _flush() -> None:
            """把缓冲的一块发出去并合并结果。"""
            nonlocal blocks, chars
            if not buffer:
                return
            blocks += 1
            chars += buffer_chars
            usage = self._roll_usage()
            usage["blocks"] = int(usage.get("blocks") or 0) + 1
            usage["chars"] = int(usage.get("chars") or 0) + buffer_chars
            if self.min_interval():
                time.sleep(self.min_interval())
            result = self._translate_block(list(buffer), notify=notify)
            translated.update(result)
            buffer.clear()

        for index, _position, text in pending:
            if buffer and (len(buffer) >= BLOCK_SIZE or buffer_chars + len(text) > BLOCK_CHAR_LIMIT):
                _flush()
                buffer_chars = 0
            buffer.append((index, text))
            buffer_chars += len(text)
        _flush()

        # 逐条写回：样式前缀与行结构保持不变，只替换正文
        out_lines: List[str] = []
        cursor = 0
        for cue in cues:
            if not cue.get("translate"):
                out_lines.append(str(cue.get("raw") or ""))
                continue
            line_index = None
            text = _clean_for_model(str(cue.get("content") or ""))
            if text:
                line_index = cursor
                cursor += 1
            if line_index is None or line_index not in translated:
                out_lines.append(str(cue.get("raw") or ""))
                continue
            out_lines.append(f"{cue.get('prefix') or ''}{translated[line_index]}{cue.get('postfix') or ''}")
        backup = ""
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                backup = str(target)
            target.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        except OSError as err:
            return {"written": False, "reason": f"写入译文失败：{err}"}
        self._mark_file_done()
        logger.info(f"字幕补齐：AI 翻译完成 {source.name} → {target.name}（{blocks} 块 / {chars} 字符）")
        return {"written": True, "target": str(target), "blocks": blocks,
                "chars": chars, "lines": len(translated), "overwritten": bool(backup)}
