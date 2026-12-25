"""候选打分：语言优先级、格式优先级、时间轴修正与命名规则。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .providers import Candidate, _is_chinese_language

# 语言桶：把站点语言字段归一成 chi / cht / chi&eng / chi&jp 等
_LANG_BUCKETS = {
    "chi": {"chi", "zh", "chs", "zho", "chinese", "简体", "简中", "简体中文", "sc"},
    "cht": {"cht", "zh-tw", "zh-tw ", "繁体", "繁中", "繁體", "繁體中文", "tc"},
}

# 双语判定顺序：先匹配具体的语种组合，最后才用泛化的「双语」兜底。
# 之前把「双语」放在中英里，导致「中日双语」「中韩双语」全被判成中英。
_BILINGUAL_PATTERNS = (
    ("chi&eng", ("中英", "简英", "繁英", "英中", "chs&eng", "cht&eng", "zh&en", "chi&eng")),
    ("chi&jp", ("中日", "简日", "繁日", "日中", "chs&jpn", "zh&ja", "chi&jp")),
    ("chi&kr", ("中韩", "中韓", "简韩", "繁韩", "韩中", "chs&kor", "zh&ko", "chi&kr")),
)


# 语言优先级标签（7 个选项）：
# 「其他中外双语」是通配概念，命中任何含中文的双语字幕
LANGUAGE_LABELS: Dict[str, str] = {
    "chi&eng": "中英双语",
    "chi&jp": "中日双语",
    "chi&kr": "中韩双语",
    "other_bilingual": "其他中外双语",
    "chi": "简中",
    "cht": "繁中",
    "eng": "英文",
}

# 反向映射：允许用中文标签保存配置
LANGUAGE_ALIASES: Dict[str, str] = {label: key for key, label in LANGUAGE_LABELS.items()}


def canonical_language_key(value: str) -> str:
    """
    把语言优先级配置项归一成内部键。

    同时接受键（chi&eng）与中文标签（中英双语）。

    :param value: 配置值
    :return: 内部键
    """
    text = str(value or "").strip()
    if not text:
        return ""
    return LANGUAGE_ALIASES.get(text, text.lower())


def is_bilingual_bucket(bucket: str) -> bool:
    """
    语言桶是否为双语（含 & 或通配）。

    :param bucket: 语言桶
    :return: 是否双语
    """
    text = str(bucket or "")
    return bool(text) and ("&" in text or text == "other_bilingual")


_FOREIGN_TOKENS = ("eng", "en", "jpn", "ja", "jp", "kor", "ko", "kr", "fre", "fra", "fr",
                   "ger", "deu", "de", "spa", "es", "rus", "ru", "ita", "it", "thai", "th", "vie", "vi")


def _is_known_foreign(language: str, title: str = "") -> bool:
    """
    是否可识别的外语字幕（用于「全部入库」模式）。

    :param language: 语言字段
    :param title: 标题
    :return: 是否外语
    """
    text = f"{language or ''} {title or ''}".lower()
    return any(re.search(rf"\b{token}\b", text) for token in _FOREIGN_TOKENS)


def _text_cn(text: str) -> bool:
    """
    文本中是否含中文字符。

    :param text: 文本
    :return: 是否含中文
    """
    return bool(re.search(r"[\u3400-\u9fff]", text or ""))


def normalize_lang_bucket(language: str, title: str = "") -> str:
    """
    把语言字段/标题归一成语言桶。

    :param language: 语言字段
    :param title: 标题（用于识别双语）
    :return: 语言桶标识；无法判断时返回空字符串
    """
    text = f"{language or ''} {title or ''}".lower()
    for bucket, markers in _BILINGUAL_PATTERNS:
        if any(marker.lower() in text for marker in markers):
            return bucket
    # 未明确语种的双语：标题含中文且出现其他语言标记，归入「其他中外双语」通配桶
    has_other_lang = re.search(
        r"\b(eng|en|jpn|ja|jp|kor|ko|kr|fre|fra|fr|ger|deu|de|spa|es|rus|ru|ita|it|thai|th|vie|vi|other)\b",
        text,
    )
    bilingual_word = any(word in text for word in ("双语", "雙語", "bilingual", "多语"))
    # 中文语种简称：中法、中德、中俄…（排除已在上方明确处理的中英/中日/中韩）
    cjk_other = re.search(r"中(法|德|俄|西|意|葡|泰|越|阿|印|荷|波兰|土耳其)", text)
    if _text_cn(text) and (has_other_lang or bilingual_word or cjk_other):
        return "other_bilingual"
    if any(token in text for token in _LANG_BUCKETS["cht"]):
        return "cht"
    if any(token in text for token in _LANG_BUCKETS["chi"]) or _text_cn(language or ""):
        return "chi"
    return ""


def video_stem(candidate: Candidate) -> str:
    """
    取候选的文件名主体（用于判断格式）。

    :param candidate: 候选
    :return: 小写文件名
    """
    name = candidate.file_name or candidate.title or candidate.url
    return Path(str(name).split("?")[0]).name.lower()


# 字幕格式：覆盖常见文本与图形字幕
SUBTITLE_FORMATS: Tuple[str, ...] = (
    "ass", "srt", "ssa", "vtt", "sbv", "sub", "webvtt", "dfxp", "idx", "sami", "smi", "sup", "ttml",
)

# 展示名：图形字幕单独标注，便于界面显示
FORMAT_LABELS: Dict[str, str] = {
    "ass": "ASS",
    "srt": "SRT",
    "ssa": "SSA",
    "vtt": "VTT",
    "sbv": "SBV",
    "sub": "SUB",
    "webvtt": "WebVTT",
    "dfxp": "DFXP",
    "idx": "VobSub (IDX)",
    "sami": "SAMI",
    "smi": "SMI",
    "sup": "SUP",
    "ttml": "TTML",
}

# 图形字幕：无法按文本解析，做中文检测时需要特殊处理
BITMAP_FORMATS = frozenset({"sup", "idx"})


def candidate_format(candidate: Candidate) -> str:
    """
    判断候选字幕格式。

    按扩展名精确匹配（先长后短，"webvtt" 优先于 "vtt"），无法识别时返回 other。

    :param candidate: 候选
    :return: 格式标识，见 SUBTITLE_FORMATS
    """
    name = video_stem(candidate)
    for ext in sorted(SUBTITLE_FORMATS, key=len, reverse=True):
        if f".{ext}" in name:
            return ext
    return "other"


class Ranker:
    """按语言与格式优先级给候选打分排序。"""

    def __init__(self, config: Dict[str, Any]) -> None:
        """
        构造打分器。

        :param config: 插件配置
        """
        self._config = config

    def _target_allowed(self, bucket: str) -> bool:
        """
        目标语言过滤：配置了目标语言时，只接受命中的字幕。

        「简体中文」也接受简英、简日双语；「繁體中文」同理接受繁英。

        :param bucket: 语言桶
        :return: 是否允许
        """
        targets = [canonical_language_key(item) for item in (self._config.get("target_langs") or []) if str(item).strip()]
        if not targets:
            return True
        text = str(bucket or "").lower()
        # 「其他中外双语」作为目标时，任何含中文的双语都接受
        if "other_bilingual" in targets and is_bilingual_bucket(text) and "chi" in text:
            return True
        for target in targets:
            if text == target or text.startswith(f"{target}&") or f"&{target}" in text:
                return True
            # 繁体目标也应接受「中英双语」这类含中文的双语
            if target == "cht" and text.startswith("chi&"):
                return True
        return False

    def _priority_index(self, bucket: str, priority: List[str]) -> int:
        """
        语言桶在优先级里的位置。

        精确匹配优先；「其他中外双语」作为通配，可命中任意含中文的双语桶。

        :param bucket: 语言桶
        :param priority: 优先级列表（内部键）
        :return: 位置，未命中返回 -1
        """
        if not bucket:
            return -1
        if bucket in priority:
            return priority.index(bucket)
        if is_bilingual_bucket(bucket) and bucket != "other_bilingual":
            if "other_bilingual" in priority:
                return priority.index("other_bilingual")
        if bucket == "other_bilingual":
            # 通配桶本身：只有在优先级里明确列出时才算命中
            return priority.index(bucket) if bucket in priority else -1
        return -1

    def score(self, candidate: Candidate) -> int:
        """
        计算候选得分，越高越好。

        :param candidate: 候选
        :return: 整数得分
        """
        priority: List[str] = [canonical_language_key(item) for item in (self._config.get("language_priority") or [])]
        bucket = normalize_lang_bucket(candidate.language, candidate.title)
        score = 0
        index = self._priority_index(bucket, priority)
        if index >= 0:
            # 越靠前分越高：第一位 100 分，之后每降一位减 10 分
            score += 100 - index * 10
        elif _is_chinese_language(candidate.language) or "chi" in bucket or "cht" in bucket:
            score += 40
        if is_bilingual_bucket(bucket):
            score += 5 if self._config.get("accept_bilingual", True) else -30
        fmt = candidate_format(candidate)
        formats: List[str] = [str(item).lower() for item in (self._config.get("format_priority") or [])]
        sub_type = int(self._config.get("sub_type_priority") or 0)
        if sub_type == 1 and fmt != "srt":
            score -= 25
        elif sub_type == 2 and fmt not in {"ass", "ssa"}:
            score -= 25
        if fmt in formats:
            score += 20 - formats.index(fmt) * 4
        try:
            score += min(int(candidate.grabs or 0) // 50, 10)
        except Exception:
            pass
        return score

    def rank(self, candidates: List[Candidate]) -> List[Candidate]:
        """
        过滤候选并按得分排序。

        默认只保留可判定中文的候选（插件目的是补中文字幕）；
        「全部入库」模式下额外保留外语字幕，按语言各取一条。

        :param candidates: 原始候选
        :return: 排序后的候选
        """
        if str(self._config.get("multi_subtitle_mode") or "best") == "all":
            usable = [
                item for item in candidates
                if normalize_lang_bucket(item.language, item.title)
                or _is_known_foreign(item.language, item.title)
            ]
            return sorted(usable, key=self.score, reverse=True)
        usable = [
            item for item in candidates
            if normalize_lang_bucket(item.language, item.title)
            and self._target_allowed(normalize_lang_bucket(item.language, item.title))
        ]
        return sorted(usable, key=self.score, reverse=True)


_BUCKET_LABELS = {
    "chi": "简体",
    "cht": "繁体",
    "eng": "英文",
    "jp": "日文",
    "kr": "韩文",
}

_PROVIDER_LABELS = {
    "moviepilot": "moviepilot",
    "subtitle_best": "subbest",
    "assrt": "assrt",
    "subhd": "subhd",
    "shooter": "shooter",
    "xunlei": "xunlei",
    "a4k": "a4k",
    "opensubtitles": "os",
    "subtitlecat": "subcat",
    "subdl": "subdl",
}


def _language_label(bucket: str) -> str:
    """
    把语言桶转成 Emby 命名格式里的中文标注。

    :param bucket: 语言桶，如 chi、cht、chi&eng
    :return: 如「简英」；无法识别时退回 chi
    """
    text = str(bucket or "chi").lower()
    parts = [part for part in text.split("&") if part]
    if not parts:
        return "简体"
    labels = []
    for part in parts:
        label = _BUCKET_LABELS.get(part)
        if not label:
            continue
        labels.append(label[0] if len(labels) else label)
    if not labels:
        return "简体"
    # 首段用全称、后续用简称：chi&eng -> 简英；chi -> 简体
    head = _BUCKET_LABELS.get(parts[0], "简体")
    tail = "".join(_BUCKET_LABELS.get(part, "")[0] for part in parts[1:] if _BUCKET_LABELS.get(part))
    return f"{head}{tail}"


def subtitle_suffix(formatter: int, bucket: str, language: str, provider: str) -> str:
    """
    生成字幕文件名后缀（三种命名格式）。

    - 0 Emby 格式：`.chinese(简英,subhd).ass`，与视频同名
    - 1 常规格式：`.zh.ass`，兼容性更好
    - 2 与视频名称一致：不加任何语言后缀，`.ass`

    :param formatter: 0 Emby / 1 常规 / 2 与视频同名
    :param bucket: 语言桶
    :param language: 原始语言字段
    :param provider: 来源标识
    :return: 文件名后缀（空串表示不加后缀）
    """
    mode = int(formatter or 0)
    if mode == 2:
        return ""
    if mode == 1:
        simple = "cht" if str(bucket or "").startswith("cht") else "zh"
        return f".{simple}"
    label = _language_label(bucket)
    source = _PROVIDER_LABELS.get(str(provider or ""), str(provider or "unknown"))
    return f".chinese({label},{source})"


def subtitle_target(video: Path, suffix: str, ext: str) -> Path:
    """
    计算字幕落盘路径。

    :param video: 视频路径
    :param suffix: 名称后缀
    :param ext: 字幕扩展名（不带点）
    :return: 目标路径
    """
    return video.parent / f"{video.stem}{suffix}.{ext.lstrip('.')}"


# 季集标记：S01E01 / s1e1 / 1x01
_EP_TAG = re.compile(r"[Ss](\d{1,2})[\s._-]?[Ee](\d{1,3})|(\d{1,2})[Xx](\d{1,3})")
# 只有季号没有集号：Season 2 / S02 / 第二季 / 第2季
_SEASON_TAG = re.compile(r"[Ss]eason[\s._-]?(\d{1,2})|(?<![A-Za-z])[Ss](\d{1,2})(?![\d])")
# 中文季号：第二季 / 第2季 / 第 二 季
_CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_CN_SEASON_TAG = re.compile(r"第\s*([0-9]{1,2}|[一二三四五六七八九十]{1,2})\s*季")
# 「第五集 / 第3集」：只有集号，季号未知（单季剧常见，此时只校验集号）
_CN_EPISODE_TAG = re.compile(r"第\s*([0-9]{1,2}|[一二三四五六七八九十]{1,2})\s*[集话話]")
# 「5of5 / 3of5」：前一个数字是集号
_OF_TAG = re.compile(r"(?<!\d)(\d{1,2})\s*of\s*\d{1,2}(?!\d)", re.IGNORECASE)


def parse_episode(text: str) -> Tuple[Optional[int], Optional[int]]:
    """
    从文本里解析季号与集号。

    :param text: 文件名、候选标题或目录名
    :return: (季号, 集号)，解析不到的项为 None
    """
    value = str(text or "")
    match = _EP_TAG.search(value)
    if match:
        groups = match.groups()
        if groups[0] is not None:
            return int(groups[0]), int(groups[1])
        return int(groups[2]), int(groups[3])
    season = _SEASON_TAG.search(value)
    if season:
        number = season.group(1) if season.group(1) is not None else season.group(2)
        return int(number), None
    # 中文「第二季」这类写法：中文站与部分资源标题常用，必须识别，
    # 否则「王朝第二季」会被当成无季集信息的整剧字幕放行
    cn_season = _CN_SEASON_TAG.search(value)
    if cn_season:
        token = cn_season.group(1)
        if token.isdigit():
            return int(token), None
        if token in _CN_NUM:
            return _CN_NUM[token], None
    # 只有集号的写法：「第五集」「5of5」——季号留空，只用于集号校验
    cn_episode = _CN_EPISODE_TAG.search(value)
    if cn_episode:
        token = cn_episode.group(1)
        if token.isdigit():
            return None, int(token)
        if token in _CN_NUM:
            return None, _CN_NUM[token]
    of_tag = _OF_TAG.search(value)
    if of_tag:
        return None, int(of_tag.group(1))
    return None, None


def episode_conflict(video: Path, text: str) -> bool:
    """
    判断候选是否与本集冲突（明确指向别的季或别的集）。

    只在候选**自带**季集信息、且与目标不一致时判为冲突；
    候选是完全不带季集的整剧字幕时不算冲突，交给上层按内容/集号再筛。

    :param video: 目标视频
    :param text: 候选标题或文件名
    :return: 是否冲突
    """
    want_season, want_episode = parse_episode(video.stem)
    if want_episode is None:
        # 目标本身不是剧集（电影），不做季集校验
        return False
    have_season, have_episode = parse_episode(text)
    if have_episode is not None and have_episode != want_episode:
        return True
    if have_season is not None and want_season is not None and have_season != want_season:
        return True
    return False


def episode_matches(video: Path, text: str) -> bool:
    """
    候选里的季集号是否与目标完全一致（用于给多文件包挑对应集）。

    :param video: 目标视频
    :param text: 候选文件名
    :return: 是否一致
    """
    want_season, want_episode = parse_episode(video.stem)
    if want_episode is None:
        return False
    have_season, have_episode = parse_episode(text)
    if have_episode != want_episode:
        return False
    if have_season is not None and want_season is not None and have_season != want_season:
        return False
    return True


def matching_subtitles(video: Path, exts: Optional[List[str]] = None) -> List[Path]:
    """
    找出与视频配对的外挂字幕（同目录 + 文件名以视频名开头）。

    :param video: 视频路径
    :param exts: 允许的扩展名（默认 srt/ass/ssa/sup/vtt）
    :return: 字幕文件列表
    """
    allowed = set(exts or [".srt", ".ass", ".ssa", ".sup", ".vtt", ".sub", ".idx", ".smi", ".ttml", ".sbv"])
    prefix = video.stem.lower()
    result: List[Path] = []
    try:
        for entry in video.parent.iterdir():
            if not entry.is_file() or entry.suffix.lower() not in allowed:
                continue
            name = entry.name.lower()
            if not name.startswith(prefix):
                continue
            rest = name[len(prefix):]
            if rest and rest[0] not in (".", "_", "-", " "):
                continue
            result.append(entry)
    except OSError:
        return []
    return sorted(result)


class MultiSubtitleSelector:
    """
    按「自动多字幕处理」模式从排序后的候选里决定入库哪些。

    - best：只取偏好最优的一条（默认）
    - chinese_all：所有中文/双语各取一条，每种语言保留最优
    - all：中文与外语都入库，每种语言保留最优
    """

    def __init__(self, config: Dict[str, Any]) -> None:
        """
        构造选择器。

        :param config: 插件配置
        """
        self._config = config

    def mode(self) -> str:
        """
        当前模式。

        :return: best / chinese_all / all
        """
        mode = str(self._config.get("multi_subtitle_mode") or "best").strip().lower()
        return mode if mode in {"best", "chinese_all", "all"} else "best"

    @staticmethod
    def _is_chinese(bucket: str) -> bool:
        """
        语言桶是否中文（含双语）。

        :param bucket: 语言桶
        :return: 是否中文
        """
        text = str(bucket or "").lower()
        return "chi" in text or "cht" in text or text.startswith("zh")

    def select(self, ranked: List[Candidate]) -> List[Candidate]:
        """
        按模式挑选要入库的候选。

        每种语言桶只保留得分最高的一条，避免同一语言塞进多个文件。
        「不接受双语」时，任何模式下都不会把双语字幕入库。

        :param ranked: 已按得分排序的候选
        :return: 要入库的候选列表（顺序即优先级）
        """
        mode = self.mode()
        accept_bilingual = bool(self._config.get("accept_bilingual", True))
        if not accept_bilingual:
            filtered = [item for item in ranked
                        if not is_bilingual_bucket(normalize_lang_bucket(item.language, item.title))]
            ranked = filtered
        if not ranked:
            return []
        if mode == "best":
            return ranked[:1]
        chosen: List[Candidate] = []
        seen_buckets: set = set()
        for candidate in ranked:
            bucket = normalize_lang_bucket(candidate.language, candidate.title)
            if not bucket:
                # 非中文候选（仅 all 模式会走到这里）：用原始语言字段做键，避免被当成中文去重
                bucket = f"foreign:{str(candidate.language or 'unknown').lower()}"
            if bucket in seen_buckets:
                continue
            if mode == "chinese_all" and not self._is_chinese(bucket):
                continue
            seen_buckets.add(bucket)
            chosen.append(candidate)
            # 上限 4 条，避免单部片子塞一堆字幕
            if len(chosen) >= 4:
                break
        return chosen or ranked[:1]
