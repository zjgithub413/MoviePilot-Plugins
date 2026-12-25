"""提供轻量的 HDR / 杜比视界分类，供扫描结果与列表展示。

扫描 200+ 部原盘时不能逐部读帧，因此只读视频流属性（无需解码）：
- 传输特性 smpte2084/arib-std-b67 判定为 HDR
- 视频流数量与增强层 RPU 判定双层杜比视界（仅在判断为 HDR 后按需读一帧）
"""

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.sdk.logging import logger

_PROBE_TIMEOUT = 120
_TIME_BASE = 45000


def _read_u32(data: bytes, offset: int) -> int:
    """
    读取大端 u32。

    :param data: 字节数据
    :param offset: 偏移
    :return: 整数值
    """
    import struct

    return struct.unpack(">I", data[offset:offset + 4])[0]


def classify_video(sample: Path, ffprobe: str = "ffprobe") -> Tuple[str, str]:
    """
    分类片源的动态范围。

    杜比视界与原盘的 HDR10 基座可能同时存在（Profile 7 的 BL 层带 HDR10 静态元数据，
    且 bl_compat=6 表示 HDR10 兼容），因此这里列出全部实际存在的标识，
    例如 "DV + HDR10"，而不是只保留最高优先级的一项。

    :param sample: 片段路径
    :param ffprobe: ffprobe 可执行文件
    :return: (标签, 说明)，例如 ("DV + HDR10", "4K 杜比视界双层 + HDR10 10bit")
    """
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v", "-show_entries",
             "stream=index,width,height,color_transfer,color_primaries,pix_fmt",
             "-of", "json", str(sample)],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT, check=False,
        )
        data = json.loads(result.stdout or "{}")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as err:
        logger.warning(f"BDMV Remux：读取视频属性失败 {err}")
        return "", ""
    streams = data.get("streams") or []
    if not streams:
        return "", ""
    streams.sort(key=lambda item: int(item.get("index") or 0))
    base = streams[0]
    transfer = (base.get("color_transfer") or "").lower()
    width = int(base.get("width") or 0)
    bits = "10bit" if "10" in (base.get("pix_fmt") or "") else "8bit"
    resolution = "4K" if width >= 3000 else ("1080p" if width >= 1500 else "SD")

    # HDR 基础判定：PQ 视为 HDR10，HLG 单独标注
    hdr_kind = ""
    if transfer == "smpte2084":
        hdr_kind = "HDR10"
    elif transfer == "arib-std-b67":
        hdr_kind = "HLG"
    dual_layer = len(streams) >= 2 and width >= 1900 and _stream_has_dv(sample, 1, ffprobe)

    if dual_layer:
        # 双层杜比视界：BL 层通常同时携带 HDR10 静态元数据，两者并列显示
        parts = ["DV"] + ([hdr_kind] if hdr_kind else [])
        detail = f"{resolution} 杜比视界双层"
        if hdr_kind:
            detail += f" + {hdr_kind}"
        return " + ".join(parts), f"{detail} {bits}".strip()
    if hdr_kind:
        return hdr_kind, f"{resolution} {hdr_kind} {bits}"
    return "SDR", f"{resolution} {bits}"


# 无损音轨编码，排序时优先
_LOSSLESS_AUDIO = {"truehd", "mlp", "dts-hd", "flac", "lpcm", "pcm_bluray", "pcm_dvd"}


def _channels_value(channels: Any, channel_layout: str = "") -> int:
    """
    把声道数或声道布局转为可比较的数值。

    :param channels: 声道数字段
    :param channel_layout: 声道布局文本（如 7.1）
    :return: 比较用数值，越大声道越多
    """
    layout = str(channel_layout or "")
    import re

    match = re.search(r"(\d)\.(\d)", layout)
    if match:
        return int(match.group(1)) * 10 + int(match.group(2))
    if layout.lower() == "mono":
        return 10
    if layout.lower() == "stereo":
        return 20
    try:
        return int(channels or 0) * 10
    except (TypeError, ValueError):
        return 0


def pick_best_audio(streams: list, ffprobe: str = "ffprobe", sample: Path | None = None) -> str:
    """
    从 ffprobe 的音轨流数据中挑出质量最高的一条并生成说明。

    :param streams: ffprobe 的 audio 流列表
    :param ffprobe: ffprobe 可执行文件（保留参数以兼容调用方）
    :param sample: 片段路径（保留参数以兼容调用方）
    :return: 形如“TrueHD Atmos 7.1”的文本；无音轨时返回空字符串
    """
    best = None
    best_score = None
    for stream in streams or []:
        codec = str(stream.get("codec_name") or "").lower()
        layout = str(stream.get("channel_layout") or "")
        channels = _channels_value(stream.get("channels"), layout)
        try:
            bitrate = int(stream.get("bit_rate") or 0)
        except (TypeError, ValueError):
            bitrate = 0
        try:
            sample_rate = int(stream.get("sample_rate") or 0)
        except (TypeError, ValueError):
            sample_rate = 0
        score = (1 if codec in _LOSSLESS_AUDIO else 0, channels, bitrate, sample_rate)
        if best_score is None or score > best_score:
            best, best_score = stream, score
    if best is None:
        return ""
    codec = str(best.get("codec_name") or "").lower()
    label = {
        "truehd": "TrueHD",
        "mlp": "MLP",
        "dts": "DTS",
        "ac3": "AC3",
        "eac3": "E-AC3",
        "aac": "AAC",
        "flac": "FLAC",
        "lpcm": "LPCM",
        "pcm_bluray": "LPCM",
        "pcm_dvd": "LPCM",
        "opus": "Opus",
        "vorbis": "Vorbis",
    }.get(codec, codec.upper())
    layout = str(best.get("channel_layout") or "")
    channels_text = ""
    import re

    match = re.search(r"(\d\.\d)", layout)
    if match:
        channels_text = match.group(1)
    elif layout.lower() == "stereo":
        channels_text = "2.0"
    elif layout.lower() == "mono":
        channels_text = "1.0"
    elif best.get("channels"):
        channels_text = f"{best.get('channels')}ch"
    return " ".join(item for item in (label, channels_text) if item)


def classify_media(sample: Path, ffprobe: str = "ffprobe") -> Tuple[str, str, str]:
    """
    一次探测同时得到动态范围与最佳音轨。

    对已封装的 MKV 会额外检查 Dolby Vision 配置（dvcC），
    因为单流 MKV 的 DV 元数据不在视频流属性里，ffprobe 只会报 HDR10。

    :param sample: 片段路径
    :param ffprobe: ffprobe 可执行文件
    :return: (动态范围标签, 动态范围说明, 最佳音轨说明)
    """
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "stream=index,codec_type,codec_name,width,height,color_transfer,color_primaries,"
             "pix_fmt,channels,channel_layout,sample_rate,bit_rate",
             "-of", "json", str(sample)],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT, check=False,
        )
        data = json.loads(result.stdout or "{}")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as err:
        logger.warning(f"BDMV Remux：读取媒体属性失败 {err}")
        return "", "", ""
    streams = data.get("streams") or []
    audio_streams = [row for row in streams if row.get("codec_type") == "audio"]
    audio_text = pick_best_audio(audio_streams)
    tag, detail = classify_video(sample, ffprobe)
    # 成品 MKV：DV 信息保存在 dvcC 块附加映射中，需单独读取。
    # DV 与原盘 HDR10 基座通常同时存在，因此把 DV 追加到已有标签，而不是覆盖。
    if str(sample).lower().endswith(".mkv") and "DV" not in tag.split(" + "):
        try:
            from .dolbyvision import read_dv_config

            dv = read_dv_config(sample)
            if dv:
                label = dv.get("label") or "Dolby Vision"
                width = 0
                for row in streams:
                    if row.get("codec_type") == "video" or row.get("width"):
                        width = int(row.get("width") or 0)
                        break
                resolution = "4K" if width >= 3000 else ("1080p" if width >= 1500 else "SD")
                dv_text = f"杜比视界 {label}（{resolution}）"
                if tag and tag != "SDR":
                    # 例如 "HDR10" → "DV + HDR10"，两者并存如实标注
                    tag = f"DV + {tag}"
                    detail = f"{dv_text} + {detail}"
                else:
                    tag = "DV"
                    detail = dv_text
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：检查成品杜比视界失败 {err}")
    return tag, detail, audio_text


def _stream_has_dv(sample: Path, index: int, ffprobe: str = "ffprobe") -> bool:
    """
    检查指定流首帧是否含杜比视界侧数据。

    :param sample: 片段路径
    :param index: 流序号
    :param ffprobe: ffprobe 可执行文件
    :return: 含 Dolby Vision 返回 True
    """
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", f"v:{index}", "-show_frames",
             "-read_intervals", "%+#1", "-show_entries", "frame=side_data_list",
             "-of", "json", str(sample)],
            capture_output=True, text=True, timeout=_PROBE_TIMEOUT, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return "Dolby Vision" in (result.stdout or "")


def probe_sample(playlists: List[str], stream_dir: Path) -> Path:
    """
    找出用于探测的片段：STREAM 目录中体积最大的 m2ts。

    正片片段远大于菜单、预告与花絮，因此取最大文件即可命中正片，
    避免逐部解析全部播放列表带来的开销。

    :param playlists: mpls 路径列表（保留参数以兼容调用方）
    :param stream_dir: STREAM 目录
    :return: 片段路径；找不到时返回 stream_dir
    """
    try:
        # 大小写不敏感：镜像挂载出的片段名可能全为小写
        clips = [
            p for p in stream_dir.iterdir()
            if p.is_file() and p.suffix.casefold() == ".m2ts"
        ]
    except OSError:
        return stream_dir
    if not clips:
        return stream_dir
    return max(clips, key=lambda item: item.stat().st_size)
