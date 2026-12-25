"""
蓝光原盘流信息探测：只读正片 m2ts 的文件头，解析 PMT 得到真实编码、音轨与字幕语言。

原盘目录名或记录常常缺失音轨、字幕信息，导致规则组无法判断（例如“缺少 CNSUB 的实际信息”）。
BDMV 的 m2ts 每个分包都带 PMT，读前几百 KB 即可拿到视频编码、音轨格式与字幕轨语言。

探测只读文件头 2MB，不读取整个影片，也不修改任何文件。
"""

from pathlib import Path
from typing import Dict, List, Optional

from app.sdk.logging import logger

# 探测时最多读取的字节数（PMT 在每个分包都有，很小就够）
PROBE_BYTES = 2 * 1024 * 1024
# 视频编码（stream_type）
VIDEO_CODECS = {
    0x01: "mpeg 1", 0x02: "mpeg 2", 0x1B: "h264", 0x24: "hevc", 0xEA: "vc 1",
}
# 音频编码（BD 私有 stream_type）
AUDIO_TYPES = {
    0x03: "mpeg 1 audio", 0x04: "mpeg 2 audio", 0x0F: "aac", 0x11: "aac",
    0x80: "lpcm", 0x81: "ac3", 0x82: "dts", 0x83: "truehd", 0x84: "eac3",
    0x85: "dts hd", 0x86: "dts hd ma", 0xA1: "lpcm", 0xA2: "lpcm",
}
# 字幕类型
SUB_TYPES = {0x90: "pgs", 0x91: "igs", 0x92: "text"}
# 中文字幕语言码
CHINESE_LANGS = {"zho", "chi", "cmn", "yue", "zh", "chs", "cht"}
# AC3 声道配置 → 声道描述
AUDIO_FORMATS = {
    0x01: "1ch", 0x02: "2ch", 0x03: "2ch", 0x04: "3ch", 0x05: "4ch",
    0x06: "5ch", 0x07: "5.1", 0x08: "6.1", 0x09: "7.1", 0x1F: "5.1",
}
# ES 头失效时，用描述符特征（ISO_639 language / BD audio_format）重建流表
LANG_TAG = 0x0A
AUDIO_FORMAT_TAG = 0x81


def _parse_descriptors(es: bytes) -> Dict[str, object]:
    """
    解析 PMT 中某个 ES 的描述符，取出语言码与声道配置。

    :param es: ES 信息中的描述符字节
    :return: {"langs": [语言码], "audio_format": 声道描述或 None}
    """
    info: Dict[str, object] = {"langs": [], "audio_format": None}
    pos = 0
    while pos + 2 <= len(es):
        tag = es[pos]
        length = es[pos + 1]
        value = es[pos + 2:pos + 2 + length]
        if tag == LANG_TAG and len(value) >= 4:
            # ISO_639_language_descriptor: lang(3) + audio_type(1)
            info["langs"].append(value[0:3].decode("latin1", "replace").casefold())
        elif tag == AUDIO_FORMAT_TAG and len(value) >= 2:
            info["audio_format"] = AUDIO_FORMATS.get(value[1], f"0x{value[1]:02x}")
        pos += 2 + length
    return info


def _collect(texts: List[str], code: Optional[str], lang: str, subtitle: bool) -> None:
    """
    把一条流写入技术文本列表。

    :param texts: 输出列表
    :param code: 编码/格式名
    :param lang: 语言码
    :param subtitle: 是否为字幕流
    """
    if code:
        texts.append(code)
    if subtitle:
        texts.append(f"pgs {lang}")


def _scan_streams(body: bytes, base: int, result: Dict[str, object]) -> None:
    """
    从给定偏移解析 ES 循环，把结果累加到 result。

    :param body: PMT 段正文
    :param base: ES 循环起始偏移
    :param result: 累加结果
    """
    if base < 0 or base + 5 > len(body):
        return
    pos = base
    end = len(body) - 4  # 去掉 CRC32
    while pos + 5 <= end:
        stream_type = body[pos]
        es_len = ((body[pos + 3] & 0x0F) << 8) | body[pos + 4]
        if pos + 5 + es_len > end:
            break
        info = _parse_descriptors(body[pos + 5:pos + 5 + es_len])
        lang = "/".join(info["langs"]) or "und"      # type: ignore[arg-type]
        if stream_type in VIDEO_CODECS:
            result["video"].append(VIDEO_CODECS[stream_type])   # type: ignore[union-attr]
        elif stream_type in AUDIO_TYPES:
            label = AUDIO_TYPES[stream_type]
            if info["audio_format"]:
                label = f"{label} {info['audio_format']}"
            result["audio"].append(label)                        # type: ignore[union-attr]
        elif stream_type in SUB_TYPES:
            result["subs"].append(f"{SUB_TYPES[stream_type]} {lang}")   # type: ignore[union-attr]
            if any(code in CHINESE_LANGS for code in info["langs"]):    # type: ignore[union-attr]
                result["chinese_sub"] = True
        pos += 5 + es_len


def _scan_by_descriptors(body: bytes, result: Dict[str, object]) -> None:
    """
    ES 头不可靠时按描述符特征补充判断。

    BD 私有 PMT 的偏移有时漂移，导致按 ES 头解析失败；此时直接扫描描述符：
    出现 ISO_639 语言码说明有音轨或字幕轨，出现 BD audio_format 说明有 AC3 系音轨。

    :param body: PMT 段正文
    :param result: 累加结果
    """
    pos = 0
    langs: List[str] = []
    audio_format = None
    while pos + 2 <= len(body):
        tag = body[pos]
        length = body[pos + 1]
        if pos + 2 + length > len(body):
            break
        value = body[pos + 2:pos + 2 + length]
        if tag == LANG_TAG and len(value) >= 4:
            langs.append(value[0:3].decode("latin1", "replace").casefold())
        elif tag == AUDIO_FORMAT_TAG and len(value) >= 2:
            audio_format = AUDIO_FORMATS.get(value[1], f"0x{value[1]:02x}")
        pos += 2 + length
    if audio_format:
        result["audio"].append(f"ac3 {audio_format}")            # type: ignore[union-attr]
    if langs:
        if not result["audio"]:
            result["audio"].append(" ".join(sorted(set(langs))))  # type: ignore[union-attr]
        result["subs"].append(" ".join(sorted(set(langs))))        # type: ignore[union-attr]
        if any(code in CHINESE_LANGS for code in langs):
            result["chinese_sub"] = True


def _parse_pmt_body(body: bytes) -> Dict[str, object]:
    """
    解析 PMT 段正文，返回视频编码、音轨与字幕信息。

    :param body: PMT 段正文（不含 table_id 与长度字段）
    :return: {"video": [...], "audio": [...], "subs": [...], "chinese_sub": bool}
    """
    result: Dict[str, object] = {"video": [], "audio": [], "subs": [], "chinese_sub": False}
    if len(body) < 16:
        return result
    prog_info_len = ((body[10] & 0x0F) << 8) | body[11]
    bases = [12 + prog_info_len]
    for offset in range(12, min(len(body) - 5, 48)):
        stream_type = body[offset]
        if stream_type in VIDEO_CODECS or stream_type in AUDIO_TYPES or stream_type in SUB_TYPES:
            if offset not in bases:
                bases.append(offset)
    for base in bases:
        _scan_streams(body, base, result)
        if result["video"] or result["audio"]:
            return result
    _scan_by_descriptors(body, result)
    return result


def _find_pmt(data: bytes) -> Optional[bytes]:
    """
    在文件头数据中定位第一个合法 PMT 段正文。

    :param data: 文件头数据
    :return: PMT 段正文；找不到时返回 None
    """
    start = 0
    while True:
        marker = data.find(b"\x02\xb0", start)
        if marker < 0:
            return None
        section = data[marker:marker + 1024]
        if len(section) >= 8:
            section_len = ((section[1] & 0x0F) << 8) | section[2]
            body = section[3:3 + section_len - 4]
            if len(body) >= 16:
                return body
        start = marker + 2


def probe_m2ts(path: Path, limit: int = PROBE_BYTES) -> Optional[Dict[str, object]]:
    """
    读取单个 m2ts 的文件头并解析 PMT 流信息。

    :param path: m2ts 文件
    :param limit: 最多读取的字节数
    :return: 解析结果；读取失败或没有 PMT 时返回 None
    """
    try:
        with open(path, "rb") as handle:
            data = handle.read(limit)
    except OSError as err:
        logger.debug(f"重复清理：读取 m2ts 失败 {path} {err}")
        return None
    body = _find_pmt(data)
    if not body:
        return None
    return _parse_pmt_body(body)


def _safe_size(path: Path) -> int:
    """
    读取文件大小，失败时返回 0。

    :param path: 文件路径
    :return: 字节数
    """
    try:
        return path.stat().st_size
    except OSError:
        return 0


def main_feature(folder: Path) -> Optional[Path]:
    """
    选出原盘的正片 m2ts：取 STREAM 中体积最大的文件，过小则视为无正片。

    :param folder: 原盘目录
    :return: 正片 m2ts；目录结构不完整时返回 None
    """
    stream_dir = folder / "BDMV" / "STREAM"
    try:
        if not stream_dir.is_dir():
            return None
        videos = [item for item in stream_dir.iterdir() if item.suffix.casefold() in {".m2ts", ".mts"}]
    except OSError:
        return None
    if not videos:
        return None
    videos.sort(key=_safe_size, reverse=True)
    return videos[0] if _safe_size(videos[0]) >= 1024 * 1024 * 1024 else None


def tech_texts(folder: Path) -> List[str]:
    """
    生成用于规则匹配的原盘技术文本。

    文本同时包含编码、音轨与中文字幕标记，规则组据此判断 BLU/REMUX/CNSUB 等维度。

    :param folder: 原盘目录
    :return: 技术描述文本列表；无法探测时返回空列表
    """
    feature = main_feature(folder)
    if feature is None:
        return []
    info = probe_m2ts(feature)
    if not info:
        return []
    texts: List[str] = []
    texts.extend(info["video"])      # type: ignore[arg-type]
    texts.extend(info["audio"])      # type: ignore[arg-type]
    for item in info["subs"]:        # type: ignore[union-attr]
        texts.append(item)
    if info["chinese_sub"]:
        texts.extend(["cmsub", "中字"])
    logger.debug(f"重复清理：{folder} 原盘探测 {feature.name} → {texts}")
    return texts
