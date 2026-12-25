"""
优先规则组求值：把用户规则串翻译为可对媒体库版本求值的分层条件。

媒体库文件只能确定“特征类”规则（分辨率、片源、编码、HDR、字幕、音轨等）；
站点、做种、促销、播放量等种子或站点专属规则无法判断。因此判断分两步：

1. 规则组的每一层按版本已知事实严格求值：维度无信息时视为“无法判断”，
   而不是“不满足”，避免把没写规格的版本误判为低优先级；
2. 同一部电影的原盘与单文件候选按“规则组层级顺序”逐层对比，
   命中同一层则继续比较下一层，直到某层能区分两者。

只有“胜出方有下载/整理记录、落败方对应维度有明确信息”时才输出删除结论，否则跳过等待人工确认。
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.sdk.services import RuleHelper

# 原盘类载体类型（BDMV 原盘目录、ISO 原盘镜像），与 scanner 中的定义保持一致
DISC_KINDS = ("bluray", "iso")

# 可以由媒体库文件或记录确定的特征规则
FEATURE_RULES = {
    "BLU", "4K", "1080P", "720P", "REMUX", "BLURAY", "UHD", "WEBDL",
    "H265", "H264", "DOLBY", "ATMOS", "HDR", "SDR", "3D", "60FPS",
    "CNSUB", "SPECSUB", "CNVOI", "HKVOI",
}
# 种子或站点专属规则，媒体库版本无法独立判断
CONTEXT_RULES = {
    "GZ", "HIRES", "LOSSLESS", "TEAM", "FREE", "SITE",
}
# 由内置求值器直接判定的规则标识（含原盘载体 ISO/BDMV）。
# 自定义过滤规则可能恰好同名（如自定义 BDMV/ISO），内置判定必须优先，否则载体规则会退化成文本匹配。
_BUILTIN_TOKENS = FEATURE_RULES | {
    "ISO", "BDMV", "GZ",
}
# 分层规则解析用的词元正则
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_YEAR_TOKEN_RE = re.compile(r"^(19|20)\d{2}$")

# 标题特征解析：(正则, (维度字段, 取值))，正则作用于归一化文本
_DIMENSION_PATTERNS: Tuple[Tuple[str, Tuple[str, str]], ...] = (
    (r"(\b2160p?\b|\b4k\b|\buhd\b|\bx2160\b)", ("resolutions", "4k")),
    (r"(\b1080[pi]?\b|\bx1080\b)", ("resolutions", "1080p")),
    (r"(\b720[pi]?\b|\bx720\b)", ("resolutions", "720p")),
    (r"(\b480[pi]?\b)", ("resolutions", "480p")),
    (r"(remux|完整码率|无损)", ("sources", "remux")),
    (r"(blu ray|bluray|bdmv|蓝光|原盘)", ("sources", "bluray")),
    (r"(\bbdrip\b|\bbrrip\b|\bbd\b)", ("sources", "bdrip")),
    (r"(\bweb dl\b|webdl|webrip|\bweb\b)", ("sources", "web")),
    (r"(\bhdtv\b)", ("sources", "hdtv")),
    (r"(\bh 265\b|\bh265\b|\bx265\b|hevc)", ("vcodecs", "h265")),
    (r"(\bh 264\b|\bh264\b|\bx264\b|\bavc\b)", ("vcodecs", "h264")),
    (r"(dolby vision|dovi|\bdv\b|杜比视界)", ("audio", "dv")),
    (r"(dolby atmos|\batmos\b|杜比全景)", ("audio", "atmos")),
    # 只匹配独立的 hdr 标识；`no hdr`（表示不具备 HDR）不能算命中
    (r"((?<!no )hdr10\+|(?<!no )hdr vivid|(?<!no )\bhdr10\b|(?<!no )\bhdr\b)", ("hdr", "hdr")),
    (r"(\bsdr\b)", ("hdr", "sdr")),
    (r"(\b3d\b|\bhsbs\b|half sbs|\bhtab\b|\btab\b)", ("effects", "3d")),
    (r"(\b60fps\b|60帧)", ("effects", "60fps")),
    (r"(特效|specsub)", ("subtitles", "spec")),
    (r"(\bchs\b|\bcht\b|\bgb\b|big5|中字|简中|繁中|简体|繁体|中文|中英)", ("subtitles", "cn")),
    (r"(国语配音|国配|国语|mandarin)", ("voices", "cn")),
    (r"(粤语配音|粤语|cantonese)", ("voices", "hk")),
    # 原盘转封装记录里的字幕明细（HDMV_PGS_SUBTITLE / PGS / SUBRIP 等）
    (r"(hdmv pgs subtitle|\bpgs\b|\bsup\b)", ("subtitles", "spec")),
    (r"(subrip|\bsrt\b|\bass\b|\bssa\b|简体|繁体|简英|繁英)", ("subtitles", "cn")),
)


def normalize_text(text: Any) -> str:
    """
    归一化文本用于正则命中。

    :param text: 原始文本
    :return: 去分隔符并小写的文本
    """
    return re.sub(r"[._\-\[\]()（）【】]", " ", str(text or "")).casefold()


# 原盘自身技术信息解析出的特征
_TECH_PATTERNS: Sequence[Tuple[str, Tuple[str, str]]] = (
    (r"(\b2160p?\b|\b4k\b|\buhd\b)", ("resolutions", "4k")),
    (r"(\b1080[pi]?\b)", ("resolutions", "1080p")),
    (r"(\b720[pi]?\b)", ("resolutions", "720p")),
    (r"(\b480[pi]?\b)", ("resolutions", "480p")),
    (r"(\bhevc\b|\bh265\b|\bh 265\b)", ("vcodecs", "h265")),
    (r"(\bh264\b|\bavc\b|\bh 264\b)", ("vcodecs", "h264")),
    (r"(\bvc 1\b)", ("vcodecs", "mpeg2")),
    (r"(\bmpeg 2\b)", ("vcodecs", "mpeg2")),
    # 原盘 PMT 探测出的音轨与字幕：用于补全音轨档次与中文字幕维度
    (r"(\bdts hd ma\b|\bdts hd\b)", ("audio", "dtshd")),
    (r"(\btruehd\b)", ("audio", "truehd")),
    (r"(\batmos\b)", ("audio", "atmos")),
    (r"(\bdolby vision\b|\bdovi\b|\bdv\b)", ("audio", "dv")),
    (r"((?<!no )hdr10\b|(?<!no )hdr\b)", ("hdr", "hdr")),
    (r"(\bsdr\b)", ("hdr", "sdr")),
    (r"(\bcmsub\b|中字)", ("subtitles", "cn")),
)

# 版本在结论文案中的称呼：原盘类载体统一说“原盘”，其余按载体名
_CARRIER_NAMES = {
    "bluray": "原盘",
    "iso": "原盘",
    "file": "单文件",
}

# 无原盘参照时，只有“码率远超压制常见量级 + 流清单完整”才判 REMUX：
# 实测 1080p 原盘直拷码率可低至 15Mbps（音乐现场类），单靠码率阈值会漏判或误判，
# 因此码率只作为必要条件之一，且阈值取压制常见的上限。
_REMUX_BITRATE_MBPS = {
    "4k": 45.0,
    "1080p": 22.0,
    "720p": 8.0,
}
# 与原盘码率的比值：达到该比例视为直拷
_REMUX_RATIO_SAME = 0.95
# 低于该比例视为重编码压缩
_REMUX_RATIO_ENCODED = 0.8


def _disc_bitrate_mbps(entries: Sequence[Any]) -> Optional[float]:
    """
    从同目录原盘条目（BDMV/ISO）的实测码率中取参照值。

    :param entries: 同一部电影的全部版本条目
    :return: 原盘码率（Mbps）；没有原盘或未探测到码率时返回 None
    """
    values = []
    for entry in entries or []:
        kind = str(getattr(entry, "kind", "") or "")
        if kind not in DISC_KINDS:
            continue
        bitrate = _video_bitrate_mbps(getattr(entry, "tech_texts", []) or [])
        if bitrate:
            values.append(bitrate)
    return max(values) if values else None


def _stream_complete(tech_texts: Sequence[str]) -> bool:
    """
    判断探测结果是否呈现“保留完整流清单”的特征（多条音轨 + 多条字幕）。

    REMUX 通常原样保留原盘的多条音轨与字幕；压制版往往只留一两条。

    字幕语言标签可能缺失：蓝光 m2ts/PGS 字幕的 language 常为空，ffprobe 只对其中
    少数几条写出 `sub zho`，不能据此认定“没有多条字幕”。因此字幕条数按“带语言的
    字幕文本 + PGS 特征文本”合并计数，音轨按去重后的格式计数。

    :param tech_texts: 技术探测文本
    :return: 满足完整度特征时返回 True
    """
    audio = {text for text in tech_texts or [] if re.match(r"^(truehd|dts|ac3|eac3|lpcm|flac|aac)", str(text))}
    subs = {text for text in tech_texts or [] if str(text).startswith("sub ")}
    # 探测文本里记录了真实字幕流条数时以它为准：无语言字幕会被去重成一条 `sub und`，
    # 只数 `sub ` 前缀会把“2 条 PGS 都无语言”误判成只有 1 条字幕
    declared = None
    for text in tech_texts or []:
        match = re.fullmatch(r"subcount\s+(\d+)", str(text).strip().casefold())
        if match:
            declared = int(match.group(1))
            break
    if declared is not None:
        sub_count = declared
    else:
        # PGS 字幕至少算一条字幕（探测文本里有 `hdmv pgs subtitle` 而没有语言时）
        pgs = any("pgs" in str(text) for text in tech_texts or [])
        sub_count = len(subs) + (1 if pgs and not any("pgs" in str(t) for t in subs) else 0)
    return len(audio) >= 2 and sub_count >= 2


def _detect_remux(facts: "VersionFacts", tech_texts: Sequence[str]) -> str:
    """
    判断单文件版本是否为原盘码率直拷（REMUX），返回判定依据。

    三重策略，可靠性从高到低：
    1. 同目录存在原盘（BDMV/ISO）且探测到码率时，直接比较码率比值；
    2. 无原盘参照时，要求同样满足“码率超过压制常见量级”且“保留了多条音轨与字幕”；
    3. 只有码率达到很高的量级（压制极少出现）时才单独定案。

    :param facts: 版本事实
    :param tech_texts: 技术探测文本
    :return: 判定依据文本；判为 REMUX 时返回非空字符串
    """
    bitrate = _video_bitrate_mbps(tech_texts)
    if bitrate is None:
        return ""
    # 原盘类载体本身就是原盘，不需要用码率推断是否为直拷
    if str(getattr(facts, "carrier", "")) in DISC_KINDS:
        return ""
    # 1) 同目录原盘码率参照
    disc = _disc_bitrate_mbps(getattr(facts, "siblings", []) or [])
    if disc:
        ratio = bitrate / disc
        if ratio >= _REMUX_RATIO_SAME:
            return f"原盘比对（码率 {bitrate:.0f}/{disc:.0f} Mbps）"
        if ratio < _REMUX_RATIO_ENCODED:
            return ""
    resolution = next(iter(sorted(facts.resolutions)), "")
    threshold = _REMUX_BITRATE_MBPS.get(resolution)
    if not threshold:
        return ""
    # 低码率但流清单非常完整（多条音轨 + 多条字幕）：少量音乐现场/老片原盘本身码率就低，
    # 只要能确认“不是网络压制”就按直拷处理
    if bitrate >= threshold * 0.6 and _stream_complete(tech_texts):
        return f"码率 {bitrate:.0f} Mbps + 多音轨多字幕"
    # 2) 码率达标 + 流清单完整
    if bitrate >= threshold and _stream_complete(tech_texts):
        return f"码率 {bitrate:.0f} Mbps + 多音轨多字幕"
    # 3) 极高码率单独定案（阈值的 1.5 倍以上）
    if bitrate >= threshold * 1.5:
        return f"码率 {bitrate:.0f} Mbps（远高于压制常见量级）"
    return ""


def _video_bitrate_mbps(tech_texts: Sequence[str]) -> Optional[float]:
    """
    从技术探测文本中取出视频码率（Mbps）。

    :param tech_texts: 技术探测文本（probe 写入的 `<n>mbps` 条目）
    :return: 码率；未探测到码率时返回 None
    """
    for text in tech_texts or []:
        match = re.fullmatch(r"(\d+(?:\.\d+)?)mbps", str(text).strip().casefold())
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                continue
    return None


def _score_name(score: "VersionScore") -> str:
    """
    返回版本在提示文案中的称呼。

    :param score: 版本得分
    :return: 载体称呼
    """
    kind = str(getattr(score.entry, "kind", "") or "")
    return _CARRIER_NAMES.get(kind, kind or "版本")


def add_dimension(facts: "VersionFacts", dimension: str, value: Tuple[str, str], text: str) -> None:
    """
    按维度写入命中值。

    :param facts: 版本事实
    :param dimension: 维度名
    :param value: (维度, 取值) 元组
    :param text: 参与匹配的文本
    """
    _, name = value
    target = getattr(facts, dimension, None)
    if target is None:
        return
    if callable(name):
        match = re.search(value[0], text)
        if match:
            target.add(name(match))
        return
    target.add(name)


def apply_negative_dimensions(facts: "VersionFacts", text: str) -> None:
    """
    按完整资源描述标记“不具备”的特征。

    下载记录中的种子名与副标题包含完整资源描述，未出现的音轨/动态范围/字幕/配音特征即视为不具备，
    以 no-xxx 取值表达，使规则中的 !DOLBY、!ATMOS、CNSUB 等可以确定判定。

    :param facts: 版本事实
    :param text: 归一化后的完整文本
    """
    if "dolby vision" not in text and "dovi" not in text and "杜比视界" not in text:
        facts.audio.add("no-dv")
    if "atmos" not in text and "杜比全景" not in text:
        facts.audio.add("no-atmos")
    if not re.search(r"(hdr10\+|hdr vivid|\bhdr10\b|\bhdr\b|杜比视界)", text):
        facts.hdr.add("no-hdr")
    if not re.search(r"(\b3d\b|\bhsbs\b|half sbs|\bhtab\b|\btab\b)", text):
        facts.effects.add("no-3d")
    if not re.search(r"(\b60fps\b|60帧)", text):
        facts.effects.add("no-60fps")
    if not re.search(r"(\bchs\b|\bcht\b|\bchinese\b|\bcnsub\b|中字|简体|繁体|简繁|中文|内封|外挂字幕)", text):
        facts.subtitles.add("no-cn")
    if not re.search(r"(\bspec\b|\bspsub\b|特效字幕|特效|sup\b|ass\b)", text):
        facts.subtitles.add("no-spec")
    if not re.search(r"(\bmandarin\b|\bchs\b|国语|国配|中文音轨|\bcan\b)", text):
        facts.voices.add("no-cn")
    if not re.search(r"(\bcantonese\b|粤语|\bcan\b|\bhk\b|港配|粤配)", text):
        facts.voices.add("no-hk")


@dataclass
class VersionFacts:
    """一个媒体库版本可用于规则求值的已知事实。"""

    signatures: List[str] = field(default_factory=list)
    record_texts: List[str] = field(default_factory=list)
    record_priority: int = 9
    is_bluray_disc: bool = False
    # 版本实际载体：bluray（BDMV 原盘目录）/ iso（镜像）/ file（单文件）
    carrier: str = "file"
    size_bytes: int = 0
    duration: Optional[float] = None
    year: Optional[str] = None
    # 由标题解析出的结构化特征，空集合表示“该维度未知”
    resolutions: set[str] = field(default_factory=set)
    sources: set[str] = field(default_factory=set)
    vcodecs: set[str] = field(default_factory=set)
    hdr: set[str] = field(default_factory=set)
    audio: set[str] = field(default_factory=set)
    effects: set[str] = field(default_factory=set)
    subtitles: set[str] = field(default_factory=set)
    voices: set[str] = field(default_factory=set)
    # 原盘自身技术信息（BDMV 流信息），仅在记录缺规格时补全维度
    tech_texts: List[str] = field(default_factory=list)
    # 同一部电影的全部版本条目，用于同目录原盘码率参照
    siblings: List[Any] = field(default_factory=list)
    # REMUX 判定依据（为空表示未判为 REMUX）
    remux_basis: str = ""

    def text(self) -> str:
        """
        返回参与比对的完整文本。

        :return: 归一化文本
        """
        parts = [item for item in self.signatures if item]
        parts.extend(item for item in self.record_texts if item)
        return normalize_text(" ".join(parts))

    def headline(self) -> str:
        """
        返回仅由版本自身名称构成的文本。

        :return: 归一化文本
        """
        return normalize_text(" ".join(self.signatures))


@dataclass
class Evaluation:
    """一层规则对单个版本的求值结果。"""

    matched: bool
    unknown: bool = False
    explanation: str = ""
    # 该层涉及但当前版本无法确定的规则标识
    unknown_tokens: List[str] = field(default_factory=list)


@dataclass
class VersionScore:
    """一个版本在规则组中的得分。"""

    entry: Any
    facts: VersionFacts
    priority: int
    determined: bool
    note: str = ""


@dataclass
class Decision:
    """同名版本的最终处理结论。"""

    kind: str
    reason: str
    winner: Optional[VersionScore] = None
    loser: Optional[VersionScore] = None
    # true 表示结论来自“至少一个版本缺记录”的推断，尚未达到可自动删除的可信度
    inferred: bool = False
    # 需要淘汰的全部版本（多版本场景下可能不止一个）
    losers: List[VersionScore] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """
        序列化结论用于页面展示。

        :return: 结论字典
        """
        losers = list(self.losers or ([] if self.loser is None else [self.loser]))
        return {
            "kind": self.kind,
            "reason": self.reason,
            "winner": str(self.winner.entry.path) if self.winner else None,
            "loser": str(self.loser.entry.path) if self.loser else None,
            "winner_priority": (self.winner.priority + 1) if self.winner else None,
            "loser_priority": (self.loser.priority + 1) if self.loser else None,
            "inferred": bool(self.inferred),
            "losers": [
                {
                    "path": str(score.entry.path),
                    "label": getattr(score.entry, "label", ""),
                    "priority": score.priority + 1,
                }
                for score in losers
            ],
        }


class RuleExpression:
    """单层规则表达式（支持 !、&、| 与括号）。"""

    def __init__(self, expression: str) -> None:
        """
        解析一层规则表达式。

        :param expression: 形如 `4K & BLU & !3D` 的表达式
        :raises ValueError: 表达式存在语法错误
        """
        self.raw = expression
        self._identifiers: List[str] = []
        self._tree = self.__parse(self.__tokenize(expression))
        self.feature_only = all(
            token in FEATURE_RULES or bool(_YEAR_TOKEN_RE.match(token)) for token in self._identifiers
        )
        self.has_zones = any(token.endswith("ZONE") for token in self._identifiers)
        self.blocked = any(token in CONTEXT_RULES and token != "GZ" for token in self._identifiers)

    def identifiers(self) -> List[str]:
        """
        返回表达式引用的规则标识。

        :return: 规则标识列表
        """
        return list(self._identifiers)

    def evaluate(self, evaluator: "FactEvaluator", facts: VersionFacts) -> Evaluation:
        """
        对版本事实求值。

        :param evaluator: 规则求值器
        :param facts: 版本事实
        :return: 求值结果
        """
        matched, unknown, reason, tokens = self.__eval(self._tree, evaluator, facts)
        return Evaluation(
            matched=matched, unknown=unknown, explanation=reason,
            unknown_tokens=list(dict.fromkeys(tokens)),
        )

    def __tokenize(self, text: str) -> List[Tuple[str, str]]:
        """
        将表达式切分为符号流。

        :param text: 表达式
        :return: (类型, 值) 列表
        :raises ValueError: 遇到非法字符
        """
        items: List[Tuple[str, str]] = []
        index = 0
        while index < len(text):
            char = text[index]
            if char.isspace():
                index += 1
                continue
            if char in "!&|()":
                items.append((char, char))
                index += 1
                continue
            match = _TOKEN_RE.match(text, index)
            if not match:
                raise ValueError(f"规则表达式包含无法解析的字符: {char}")
            items.append(("id", match.group(0)))
            index = match.end()
        return items

    def __parse(self, items: List[Tuple[str, str]]) -> Any:
        """
        将符号流解析为语法树。

        :param items: 符号流
        :return: 语法树
        :raises ValueError: 表达式不完整或括号不匹配
        """
        if not items:
            raise ValueError("规则表达式为空")
        position = 0

        def parse_or() -> Any:
            """解析或运算。"""
            nonlocal position
            node = parse_and()
            while position < len(items) and items[position][0] == "|":
                position += 1
                node = ("or", node, parse_and())
            return node

        def parse_and() -> Any:
            """解析与运算。"""
            nonlocal position
            node = parse_unary()
            while position < len(items) and items[position][0] == "&":
                position += 1
                node = ("and", node, parse_unary())
            return node

        def parse_unary() -> Any:
            """解析取反或原子。"""
            nonlocal position
            if position >= len(items):
                raise ValueError("规则表达式不完整")
            kind, value = items[position]
            if kind == "!":
                position += 1
                return ("not", parse_unary())
            if kind == "(":
                position += 1
                node = parse_or()
                if position >= len(items) or items[position][0] != ")":
                    raise ValueError("规则表达式缺少右括号")
                position += 1
                return node
            if kind == "id":
                position += 1
                if value not in self._identifiers:
                    self._identifiers.append(value)
                return ("id", value)
            raise ValueError(f"规则表达式存在非法符号: {value}")

        tree = parse_or()
        if position != len(items):
            raise ValueError("规则表达式包含无法解析的尾部内容")
        return tree

    def __eval(
        self, node: Any, evaluator: "FactEvaluator", facts: VersionFacts,
    ) -> Tuple[bool, bool, str, List[str]]:
        """
        递归求值，返回 (是否匹配, 是否含无法判断的规则, 说明, 无法判断的规则标识)。

        :param node: 语法树节点
        :param evaluator: 规则求值器
        :param facts: 版本事实
        :return: 四元组结果
        """
        kind = node[0]
        if kind == "id":
            matched, unknown, reason = evaluator.check(node[1], facts)
            return matched, unknown, reason, ([node[1]] if unknown else [])
        if kind == "not":
            matched, unknown, reason, tokens = self.__eval(node[1], evaluator, facts)
            return (not matched), unknown, f"!{reason}", tokens
        left = self.__eval(node[1], evaluator, facts)
        if kind == "and":
            if not left[0]:
                return False, left[1], left[2], left[3]
            right = self.__eval(node[2], evaluator, facts)
            return (right[0], left[1] or right[1], f"{left[2]} & {right[2]}", left[3] + right[3])
        if left[0]:
            return left
        right = self.__eval(node[2], evaluator, facts)
        return (right[0], left[1] or right[1], f"{left[2]} | {right[2]}", left[3] + right[3])


class FactEvaluator:
    """把规则标识转换为对媒体库版本事实的判断。"""

    def __init__(self, custom_rules: Optional[Dict[str, Any]] = None) -> None:
        """
        初始化规则求值器。

        :param custom_rules: 自定义规则映射，键为规则标识
        """
        self._custom = custom_rules or {}

    def check(self, token: str, facts: VersionFacts) -> Tuple[bool, bool, str]:
        """
        判断单个规则标识。

        :param token: 规则标识
        :param facts: 版本事实
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if _YEAR_TOKEN_RE.match(token):
            return self.__check_year(token, facts)
        # 内置规则标识（分辨率/片源/编码/音轨/HDR/字幕……）优先使用内置判定：
        # 用户自定义过滤规则里可能存在同名标识（如自定义 BDMV、ISO），
        # 若让自定义规则抢先，原盘载体会被当成纯文本匹配，BDMV 规则永远判 False
        if token not in _BUILTIN_TOKENS and token in self._custom:
            return self.__check_custom(token, facts)
        # 原盘载体标识：ISO 镜像 / BDMV 目录，由版本实际载体直接判定
        if token == "ISO":
            return self.__check_carrier(token, facts, "iso")
        if token == "BDMV":
            return self.__check_carrier(token, facts, "bluray")
        if token == "BLU":
            return self.__check_blu(facts)
        if token == "4K":
            return self.__check_resolution(token, facts, "4k")
        if token == "1080P":
            return self.__check_resolution(token, facts, "1080p")
        if token == "720P":
            return self.__check_resolution(token, facts, "720p")
        if token == "REMUX":
            return self.__check_source(token, facts, "remux")
        if token == "BLURAY":
            return self.__check_source(token, facts, "bluray")
        if token == "UHD":
            return self.__check_source(token, facts, "uhd")
        if token == "WEBDL":
            return self.__check_source(token, facts, "web")
        if token == "H265":
            return self.__check_codec(token, facts, "h265")
        if token == "H264":
            return self.__check_codec(token, facts, "h264")
        if token == "DOLBY":
            return self.__check_audio(token, facts, "dv")
        if token == "ATMOS":
            return self.__check_audio(token, facts, "atmos")
        if token == "HDR":
            return self.__check_hdr(token, facts, "hdr")
        if token == "SDR":
            return self.__check_hdr(token, facts, "sdr")
        if token == "3D":
            return self.__check_effect(token, facts, "3d")
        if token == "60FPS":
            return self.__check_effect(token, facts, "60fps")
        if token == "CNSUB":
            return self.__check_subtitle(token, facts, "cn")
        if token == "SPECSUB":
            return self.__check_subtitle(token, facts, "spec")
        if token == "CNVOI":
            return self.__check_voice(token, facts, "cn")
        if token == "HKVOI":
            return self.__check_voice(token, facts, "hk")
        if token == "GZ":
            return self.__check_gz(facts)
        return False, True, token

    @staticmethod
    def __check_dimension(
        token: str, values: set, expected: str,
    ) -> Tuple[bool, bool, str]:
        """
        按结构化维度判断规则：维度无值时视为无法判断，避免把“没写”当成“不是”。

        :param token: 规则标识
        :param values: 该版本已知的维度取值
        :param expected: 规则要求的取值
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if expected in values:
            return True, False, token
        # 有完整资源描述时已标记 no-xxx，未出现即为“不具备”
        if f"no-{expected}" in values:
            return False, False, token
        if not values:
            return False, True, token
        if all(str(item).startswith("no-") for item in values):
            return False, True, token
        return False, False, token

    def __check_resolution(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断分辨率规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 分辨率标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        return self.__check_dimension(token, facts.resolutions, expected)

    def __check_source(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断片源规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 片源标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        return self.__check_dimension(token, facts.sources, expected)

    def __check_codec(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断视频编码规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 编码标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        return self.__check_dimension(token, facts.vcodecs, expected)

    def __check_hdr(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断动态范围规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 动态范围标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if expected == "hdr":
            if facts.hdr & {"hdr", "hdr10", "hdr10+"}:
                return True, False, token
        return self.__check_dimension(token, facts.hdr, expected)

    def __check_audio(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断音轨特征规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 音轨特征标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        return self.__check_dimension(token, facts.audio, expected)

    def __check_effect(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断画面特征规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 画面特征标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        return self.__check_dimension(token, facts.effects, expected)

    def __check_subtitle(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断字幕规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 字幕标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if expected == "cn" and self.__text_confirms_cn(facts, "subtitles"):
            # 记录或探测文本里明确写了中文字幕，直接判定命中，避免被 no-cn 标记压掉
            return True, False, token
        return self.__check_dimension(token, facts.subtitles, expected)

    @staticmethod
    def __text_confirms_cn(facts: VersionFacts, dimension: str) -> bool:
        """
        检查记录文本与技术探测文本里是否明确写了中文特征。

        版本名里出现“简繁/默认/中字”时，规则解析可能同时写入 no-cn 标记，
        导致“本来有中字”的版本被判为不具备；这里用文本再确认一次。

        :param facts: 版本事实
        :param dimension: 维度（subtitles 或 voices）
        :return: 文本明确包含中文特征时返回 True
        """
        sources = list(facts.record_texts) + list(facts.signatures) + list(getattr(facts, "tech_texts", []) or [])
        if not sources:
            return False
        text = normalize_text(" ".join(str(item) for item in sources if item))
        if dimension == "subtitles":
            return bool(re.search(r"(简|繁|中字|中文|中英|双语|字幕|chs|cht|cmsub)", text))
        return bool(re.search(r"(国语|国配|粤语|mandarin|cantonese)", text))

    def __check_voice(self, token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断配音规则。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 配音标识
        :return: (是否匹配, 是否无法判断, 说明)
        """
        return self.__check_dimension(token, facts.voices, expected)

    def __check_gz(self, facts: VersionFacts) -> Tuple[bool, bool, str]:
        """
        判断“官种”规则，只能从记录文本判断。

        :param facts: 版本事实
        :return: (是否匹配, 是否无法判断, 说明)
        """
        text = normalize_text(" ".join(facts.record_texts))
        if not text:
            return False, True, "GZ"
        if re.search(r"(官方|官种|官组)", text):
            return True, False, "GZ"
        return False, False, "GZ"

    @staticmethod
    def __check_year(token: str, facts: VersionFacts) -> Tuple[bool, bool, str]:
        """
        判断年份规则。

        :param token: 年份规则标识
        :param facts: 版本事实
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if not facts.year:
            return False, True, token
        return (str(facts.year) == token), False, token

    @staticmethod
    def __check_carrier(token: str, facts: VersionFacts, expected: str) -> Tuple[bool, bool, str]:
        """
        判断原盘载体规则（ISO 镜像 / BDMV 原盘目录）。

        以版本实际载体判定：镜像命中 ISO，BDMV 目录命中 BDMV，其余载体明确不命中，
        不存在“无法判断”的情况——这样规则组里 ISO 与 BDMV 分开书写的层级才能真正区分。

        :param token: 规则标识
        :param facts: 版本事实
        :param expected: 期望载体类型
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if facts.carrier == expected:
            return True, False, token
        return False, False, token

    def __check_blu(self, facts: VersionFacts) -> Tuple[bool, bool, str]:
        """
        判断 BLU（蓝光原盘）规则。

        :param facts: 版本事实
        :return: (是否匹配, 是否无法判断, 说明)
        """
        if facts.is_bluray_disc:
            return True, False, "BLU"
        if "remux" in facts.sources:
            return True, False, "BLU"
        if facts.sources:
            # 已有明确片源（WEBDL/HDTV 或蓝光压制文件）时不是原盘
            return False, False, "BLU"
        if facts.record_priority == 0:
            return False, False, "BLU"
        return False, True, "BLU"

    def __check_custom(self, token: str, facts: VersionFacts) -> Tuple[bool, bool, str]:
        """
        判断自定义规则。

        :param token: 自定义规则标识
        :param facts: 版本事实
        :return: (是否匹配, 是否无法判断, 说明)
        """
        rule = self._custom.get(token)
        text = facts.text()
        exclude = str(getattr(rule, "exclude", "") or "")
        include = str(getattr(rule, "include", "") or "")
        if exclude:
            try:
                if re.search(normalize_text(exclude), text):
                    return False, False, token
            except re.error:
                return False, True, token
        if include:
            try:
                return (bool(re.search(normalize_text(include), text))), False, token
            except re.error:
                return False, True, token
        return False, True, token


class PriorityEvaluator:
    """读取优先规则组并对同名版本给出保留结论。"""

    def __init__(self, group_name: str = "电影") -> None:
        """
        初始化评估器。

        :param group_name: 规则组名称
        """
        self.group_name = group_name
        self._levels: List[RuleExpression] = []
        self._error: Optional[str] = None
        self._facts = FactEvaluator()
        # 同一部电影的全部版本条目，供原盘码率参照
        self._siblings: List[Any] = []
        self._load()

    def _load(self) -> None:
        """
        从系统配置读取规则组并解析每一层表达式。
        """
        helper = RuleHelper()
        try:
            groups = helper.get_rule_groups()
        except Exception as err:
            self._error = f"读取规则组失败：{err}"
            return
        group = next((item for item in groups if item.name == self.group_name), None)
        if group is None or not group.rule_string:
            self._error = f"规则组“{self.group_name}”不存在或规则串为空"
            return
        try:
            custom_rules = {rule.id: rule for rule in helper.get_custom_rules() if rule.id}
        except Exception:
            custom_rules = {}
        self._facts = FactEvaluator(custom_rules)
        for index, level in enumerate(group.rule_string.split(">")):
            expression = level.strip()
            if not expression:
                continue
            try:
                self._levels.append(RuleExpression(expression))
            except ValueError as err:
                self._error = f"规则组第 {index + 1} 层解析失败：{err}"
                return
        if not self._levels:
            self._error = "规则组未配置任何优先层级"

    def error(self) -> Optional[str]:
        """
        返回规则组加载错误。

        :return: 错误说明
        """
        return self._error

    def level_count(self) -> int:
        """
        返回规则组优先层级数。

        :return: 层级数
        """
        return len(self._levels)

    def decide(self, entries: Sequence[Any]) -> Decision:
        """
        对一组同名版本给出处理结论。

        不限制载体组合：原盘目录、ISO 镜像、单文件视频、甚至多个单文件中任意组合都参与比对，
        逐个版本按规则组计算命中的最高层级，层级最高者保留，其余全部淘汰。

        判定顺序：
        1. 多版本/分卷/上下集、规则组本身异常时跳过；
        2. 所有版本都有记录时按层级严格判定；
        3. 有版本缺记录时，只用“已确认的层级”判定：若结论不依赖缺失信息，标为“推定”（需人工确认后才清理）。

        :param entries: 同名版本条目
        :return: 处理结论
        """
        if self._error:
            return Decision("skip", f"跳过：{self._error}")
        if len(entries) < 2:
            return Decision("single", "仅识别到一个版本")
        versions = {entry.version_label_safe for entry in entries}
        if len(versions) > 1:
            return Decision("skip", f"跳过：存在多个版本（{'、'.join(sorted(versions))}）")
        if len({entry.part or "" for entry in entries}) > 1:
            return Decision("skip", "跳过：存在分卷或上下集")

        # 先登记整组版本，再逐个评分：单文件评分时可拿同目录原盘码率作参照
        self._siblings = list(entries)
        scores = [self.__score(entry) for entry in entries]
        missing = [score for score in scores if score.facts.record_priority > 0]
        # 缺少下载/整理记录的版本，名称命中规则不可信；但有其它版本的完整记录时，
        # 仍可用“已确认的层级”给出推定结论，交由人工确认后再清理
        inferred = bool(missing)
        result = self.__pick_winner(scores)
        if result is None:
            if missing:
                names = "、".join(_score_name(score) for score in missing)
                return Decision(
                    "skip",
                    f"跳过：{names}缺少下载/整理记录，规则组没有可比较的层级，需人工确认",
                    winner=self.__best(scores),
                    inferred=True,
                )
            return Decision("skip", "跳过：规则组没有可比较的层级，各版本无法区分优先级")

        winner, losers, level_text, undetermined = result
        if any(score.facts.record_priority > 0 for score in [winner] + losers):
            names = "、".join(_score_name(score) for score in [winner] + losers
                              if score.facts.record_priority > 0)
            return Decision(
                "skip",
                f"跳过：{names}缺少下载/整理记录，无法确认其真实规格，需人工确认",
                winner=winner,
                inferred=True,
            )
        loser_text = "、".join(score.entry.label for score in losers)
        reason = f"按{level_text}保留{winner.entry.label}，淘汰{loser_text}"
        decision = Decision(
            "delete",
            f"{reason}（推定：部分版本缺记录）" if inferred else reason,
            winner=winner,
            loser=losers[0] if losers else None,
            inferred=inferred,
            losers=list(losers),
        )
        return decision

    def __pick_winner(
        self, scores: Sequence[VersionScore],
    ) -> Optional[Tuple[VersionScore, List[VersionScore], str, List[str]]]:
        """
        按规则组层级挑选保留版本与淘汰版本。

        从第 1 层开始逐层比较：本层能区分出“命中的版本”和“未命中的版本”时，
        命中者进入候选集合并进入下一层继续比较；全部层级比较完毕后候选集只剩一个即为保留版本。

        :param scores: 各版本得分
        :return: (保留版本, 淘汰版本列表, 命中层级说明, 无法判断的层级)；无法区分时返回 None
        """
        candidates = list(scores)
        # 让原盘码率参照在整组判定里生效
        self._siblings = [score.entry for score in scores]
        win_level = ""
        for index, level in enumerate(self._levels):
            if len(candidates) <= 1:
                break
            results = [(score, level.evaluate(self._facts, score.facts)) for score in candidates]
            matched = [score for score, evaluation in results if evaluation.matched]
            if not matched:
                continue
            if len(matched) == len(candidates):
                # 本层全员命中：若恰好有一个版本被这一层的“原盘载体词”命中，
                # 视为并列中的载体优先（规则组里 ISO 层与 BDMV 层分开书写时，靠此区分）
                carrier = [score for score in matched if self.__carrier_hit(score, level)]
                if len(carrier) == 1 and len(matched) > 1:
                    candidates = carrier
                    win_level = f"第 {index + 1} 层（{self.__summarize(level)}，载体优先）"
                continue
            candidates = matched
            win_level = f"第 {index + 1} 层（{self.__summarize(level)}）"
        if len(candidates) != 1:
            return None
        winner = candidates[0]
        losers = [score for score in scores if score.entry is not winner.entry]
        return winner, losers, win_level or "记录等级", []

    @staticmethod
    def __carrier_hit(score: VersionScore, level: "RuleExpression") -> bool:
        """
        判断该版本是否被本层中的原盘载体词（ISO/BDMV）命中。

        规则组把原盘拆成 `ISO & …` 与 `BDMV & …` 两层时，两个原盘类版本的层级相同，
        需要按载体细分；这里只在层级含 ISO/BDMV 标识时启用，不影响普通层级。

        :param score: 版本得分
        :param level: 规则层级
        :return: 被载体词命中时返回 True
        """
        identifiers = set(getattr(level, "_identifiers", []) or [])
        if not identifiers & {"ISO", "BDMV"}:
            return False
        kind = str(getattr(score.entry, "kind", "") or "")
        if "ISO" in identifiers and kind == "iso":
            return True
        if "BDMV" in identifiers and kind == "bluray":
            return True
        return False

    @staticmethod
    def __best(scores: Sequence[VersionScore]) -> VersionScore:
        """
        返回层级最高的版本，用于跳过时给出参考。

        :param scores: 各版本得分
        :return: 层级最高的版本
        """
        return min(scores, key=lambda score: (score.priority, -len(score.facts.record_texts)))

    def compare(self, entry_a: Any, entry_b: Any) -> Decision:
        """
        直接比对两个版本条目，供诊断与测试使用。

        :param entry_a: 版本条目 A
        :param entry_b: 版本条目 B
        :return: 处理结论
        """
        return self.decide([entry_a, entry_b])

    def score_only(self, entry: Any) -> VersionScore:
        """
        计算单个版本得分，供诊断使用。

        :param entry: 版本条目
        :return: 版本得分
        """
        return self.__score(entry)

    def set_siblings(self, entries: Sequence[Any]) -> None:
        """
        记录同一部电影的全部版本条目，供单版本评分时做原盘码率参照。

        :param entries: 同一部电影的全部版本条目
        """
        self._siblings = list(entries or [])

    @staticmethod
    def __summarize(level: RuleExpression) -> str:
        """
        生成层级摘要用于提示信息。

        :param level: 规则层级
        :return: 层级摘要文本
        """
        text = level.raw.strip()
        return text if len(text) <= 60 else text[:57] + "..."

    def __score(self, entry: Any) -> VersionScore:
        """
        计算版本在规则组中命中的最高层级。

        :param entry: 版本条目
        :return: 版本得分
        """
        facts = VersionFacts(
            signatures=list(entry.signature_texts()),
            record_texts=list(getattr(entry, "record_texts", []) or []),
            record_priority=int(getattr(entry, "record_priority", 9)),
            is_bluray_disc=entry.kind in DISC_KINDS,
            carrier=str(getattr(entry, "kind", "") or "file"),
            size_bytes=entry.size,
            duration=entry.duration,
            year=entry.year,
            tech_texts=list(getattr(entry, "tech_texts", []) or []),
            siblings=[item for item in (self._siblings or []) if item is not entry],
        )
        self.__fill_dimensions(facts)
        undetermined: List[int] = []
        for index, level in enumerate(self._levels):
            result = level.evaluate(self._facts, facts)
            if result.matched:
                return VersionScore(
                    entry=entry, facts=facts, priority=index, determined=True,
                    note=f"命中第 {index + 1} 层",
                )
            if result.unknown:
                undetermined.append(index + 1)
        note = "未命中任何层级"
        if undetermined:
            note = "未命中任何层级（第 %s 层含无法判断的规则）" % "、".join(
                str(item) for item in undetermined[:5]
            )
        return VersionScore(
            entry=entry, facts=facts, priority=len(self._levels), determined=False, note=note,
        )

    @staticmethod
    def __fill_dimensions(facts: VersionFacts) -> None:
        """
        从版本标题与记录文本解析结构化特征，供规则求值使用。

        记录文本（种子名、副标题、NFO 标题）优先，其次使用媒体库文件或目录名。

        :param facts: 版本事实
        """
        text = facts.text()
        if not text:
            return
        # 先解析条目自身文件名，再用记录文本补全未覆盖的维度
        own = normalize_text(" ".join(facts.signatures))
        filled: set[str] = set()
        if own:
            for pattern, value in _DIMENSION_PATTERNS:
                dimension, name = value
                if dimension in filled and dimension != "sources":
                    continue
                if re.search(pattern, own):
                    add_dimension(facts, dimension, value, own)
                    if dimension != "sources":
                        filled.add(dimension)
        for pattern, value in _DIMENSION_PATTERNS:
            dimension, name = value
            if dimension in filled and dimension != "sources":
                continue
            if re.search(pattern, text):
                add_dimension(facts, dimension, value, text)
                if dimension != "sources":
                    filled.add(dimension)

        # 记录缺规格时，用原盘自身的技术信息补全
        tech_texts = getattr(facts, "tech_texts", None) or []
        if tech_texts:
            tech = normalize_text(" ".join(tech_texts))
            for pattern, value in _TECH_PATTERNS:
                dimension, name = value
                # 技术探测只能补全记录缺失的维度，不能覆盖记录已确定的结论；
                # audio 例外：探测能细分“DOLBY（DDP）”与“TrueHD/DTS-HD”，记录常只写粗档
                if dimension in filled and dimension not in {"sources", "audio"}:
                    continue
                if re.search(pattern, tech):
                    add_dimension(facts, dimension, value, tech)
                    if dimension not in {"sources", "audio"}:
                        filled.add(dimension)

        # 原盘目录与 ISO 镜像即蓝光原盘载体，形态不以同名 REMUX 记录为准
        if facts.is_bluray_disc:
            facts.sources.discard("remux")
            facts.sources.add("bluray")

        # 无 REMUX/网络源记录时，用实测码率与流清单推断是否为原盘直拷（REMUX）；
        # 仅有“bluray 片源”不足以说明是重编码，仍需要用码率判断是否直拷
        if not facts.sources & {"remux", "web", "hdtv", "bdrip"}:
            detection = _detect_remux(facts, tech_texts)
            if detection:
                facts.sources.add("remux")
                facts.sources.add("bluray")
                # 记录判定依据，供待人工对比与日志排查
                facts.remux_basis = detection

        # 有完整资源描述时，未出现的特征判定为“不具备”
        if facts.record_priority == 0:
            apply_negative_dimensions(facts, text)
