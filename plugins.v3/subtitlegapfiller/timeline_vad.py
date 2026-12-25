"""语音活动（VAD）特征提取与缓存。

对齐算法需要把「哪里有声音」变成一条 0/1 信号。参考信号优先取视频内封字幕
（比音频精确），其次用 webrtcvad 分析音轨，最后退回 RMS 能量阈值。

特征序列按 1/采样率 秒一个采样点，值域 0~1。同一视频重复处理时直接读缓存，
避免每次重新解码几十 GB 的音轨。
"""

from __future__ import annotations

import os

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.log import logger

SAMPLE_RATE = 50          # 每秒 50 个采样点，即 20ms 一格
FRAME_DURATION_MS = 20    # webrtcvad 只接受 10/20/30 毫秒的帧
CACHE_VERSION = "v1"


def _numpy() -> Any:
    """
    延迟导入 numpy。

    :return: numpy 模块
    """
    import numpy as np

    return np


def _pysubs2() -> Any:
    """
    延迟导入 pysubs2。

    :return: pysubs2 模块
    """
    import pysubs2

    return pysubs2


def _module_loadable(name: str) -> bool:
    """
    用子进程再试一次导入，判断模块本身是否装好。

    主进程里导入失败并不代表没装：numpy 这类 C 扩展若被别处以另一个路径
    先导入过，它们的主状态对象会走共享内存，进程内再次导入必然抛
    「cannot load module more than once per process」。子进程是干净环境，
    装上就能导入，用它来区分「没装」和「装好了但本进程导不进」。

    :param name: 模块名
    :return: 是否可用
    """
    try:
        env = dict(os.environ)
        result = subprocess.run([sys.executable, "-c", f"import {name}"], capture_output=True,
                                timeout=30, env=env)
        if result.returncode == 0:
            return True
        message = (result.stderr or b"").decode("utf-8", "ignore")
        logger.debug(f"字幕补齐：子进程导入 {name} 失败 {message[-200:]}")
    except Exception as err:
        logger.debug(f"字幕补齐：子进程导入 {name} 异常 {err}")
    return False


def dependencies_ready(lib_dir: Any = "") -> Dict[str, Any]:
    """
    检查调轴依赖是否齐备。

    扫描前会先调用 prepare_environment，把持久化依赖目录注入 sys.path，
    否则「装好了」和「能用」会是两回事。

    :param lib_dir: 调轴依赖目录
    :return: 各依赖状态
    """
    from .timeline_deps import prepare_environment

    prepare_environment(lib_dir)
    status = {
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
        "numpy": False,
        "pysubs2": False,
        "webrtcvad": False,
    }
    for name in ("numpy", "pysubs2", "webrtcvad"):
        if name in sys.modules:
            status[name] = True
            continue
        try:
            __import__(name)

            status[name] = True
        except Exception:
            status[name] = _module_loadable(name)
    status["available"] = bool(status["ffmpeg"] and status["ffprobe"] and status["numpy"] and status["pysubs2"])
    return status


# ----------------------------------------------------------------------
# 缓存
# ----------------------------------------------------------------------

def _cache_dir(root: Path, video: Path) -> Path:
    """
    视频对应的缓存目录。

    :param root: 缓存根目录
    :param video: 视频路径
    :return: 目录
    """
    digest = hashlib.sha1(str(video).encode("utf-8")).hexdigest()[:16]
    folder = root / digest
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _signature(video: Path) -> str:
    """
    视频文件签名（大小 + 修改时间），变化即视为缓存失效。

    :param video: 视频路径
    :return: 签名
    """
    try:
        stat = video.stat()
        return f"{CACHE_VERSION}:{stat.st_size}:{int(stat.st_mtime)}"
    except OSError:
        return CACHE_VERSION


def purge_expired(root: Path, ttl: int, unit: str = "hour") -> int:
    """
    清理超过有效期的缓存目录。

    :param root: 缓存根目录
    :param ttl: 有效期数值，<=0 表示不清理
    :param unit: 单位，hour 或 day
    :return: 清理的目录数
    """
    if ttl <= 0 or not root.exists():
        return 0
    seconds = ttl * 3600 if str(unit or "hour").lower() != "day" else ttl * 86400
    deadline = time.time() - seconds
    removed = 0
    for entry in root.iterdir():
        try:
            if entry.is_dir() and entry.stat().st_mtime < deadline:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


# ----------------------------------------------------------------------
# 内封字幕
# ----------------------------------------------------------------------

def probe_text_subtitle_streams(video: Path, *, timeout: int = 20) -> List[Dict[str, Any]]:
    """
    列出视频里可转成文本的字幕轨。

    :param video: 视频路径
    :param timeout: 超时秒数
    :return: 字幕轨信息列表
    """
    try:
        completed = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "s",
             "-show_entries", "stream=index,codec_name:stream_tags=language,title",
             "-of", "json", str(video)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False,
        )
        payload = json.loads((completed.stdout or b"{}").decode("utf-8", errors="ignore") or "{}")
    except Exception:
        return []
    text_codecs = {"subrip", "srt", "ass", "ssa", "mov_text", "text", "webvtt", "microdvd", "subviewer"}
    result: List[Dict[str, Any]] = []
    for stream in payload.get("streams") or []:
        if str(stream.get("codec_name") or "").lower() not in text_codecs:
            continue
        result.append({
            "index": stream.get("index"),
            "codec": stream.get("codec_name"),
            "language": ((stream.get("tags") or {}).get("language") or "").lower(),
            "title": (stream.get("tags") or {}).get("title") or "",
        })
    return result


def extract_embedded_subtitle(video: Path, stream_index: int, out_path: Path, *, timeout: int = 120) -> bool:
    """
    把内封字幕轨导出成 srt。

    :param video: 视频路径
    :param stream_index: 字幕流序号
    :param out_path: 输出路径
    :param timeout: 超时秒数
    :return: 是否成功
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        completed = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-map", f"0:{stream_index}",
             "-c:s", "srt", str(out_path)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False,
        )
        return out_path.exists() and out_path.stat().st_size > 0
    except Exception:
        return False


# ----------------------------------------------------------------------
# 字幕 → VAD
# ----------------------------------------------------------------------

def events_to_vad(events: Sequence[Tuple[int, int, str]], *, scale_factor: float = 1.0,
                  duration: Optional[float] = None) -> Any:
    """
    把字幕事件转成 0/1 语音信号。

    :param events: [(起, 止, 文本)]，单位毫秒
    :param scale_factor: 帧率比；>1 表示原帧率更高，时间轴按比例放大
    :param duration: 序列总时长（秒），为空时取最后一个事件的结束时间
    :return: numpy 数组
    """
    np = _numpy()
    if not events:
        return np.zeros(1, dtype=np.float32)
    scaled = []
    for start, end, _text in events:
        s = max(0, int(start * scale_factor))
        e = max(s + 1, int(end * scale_factor))
        scaled.append((s, e))
    last_ms = max(end for _s, end in scaled)
    total_seconds = duration if duration else last_ms / 1000.0
    size = max(1, int(round(total_seconds * SAMPLE_RATE)) + 1)
    signal = np.zeros(size, dtype=np.float32)
    for start, end in scaled:
        i = max(0, int(round(start / 1000.0 * SAMPLE_RATE)))
        j = min(size, int(round(end / 1000.0 * SAMPLE_RATE)))
        if j > i:
            signal[i:j] = 1.0
    return signal


def load_subtitle_events(sub_path: Path) -> List[Tuple[int, int, str]]:
    """
    读取字幕文件的对话事件。

    :param sub_path: 字幕路径
    :return: [(起, 止, 文本)]，单位毫秒
    """
    try:
        pysubs2 = _pysubs2()
        subs = pysubs2.load(str(sub_path), encoding="utf-8")
    except Exception:
        try:
            pysubs2 = _pysubs2()
            subs = pysubs2.load(str(sub_path))
        except Exception as err:
            logger.warning(f"字幕补齐：读取字幕失败 {sub_path} {err}")
            return []
    events: List[Tuple[int, int, str]] = []
    for line in subs:
        text = str(getattr(line, "text", "") or "").strip()
        start = int(getattr(line, "start", 0))
        end = int(getattr(line, "end", 0))
        if end <= start:
            continue
        events.append((start, end, text))
    events.sort(key=lambda item: item[0])
    return events


# ----------------------------------------------------------------------
# 音轨 → VAD
# ----------------------------------------------------------------------

def _video_duration(video: Path, *, timeout: int = 20) -> float:
    """
    读取视频时长。

    :param video: 视频路径
    :param timeout: 超时秒数
    :return: 秒；失败返回 0
    """
    try:
        completed = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(video)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False,
        )
        return float((completed.stdout or b"0").decode().strip() or 0)
    except Exception:
        return 0.0


def _pcm_chunks(video: Path, sample_rate: int = 8000):
    """
    逐段产出 16bit 单声道 PCM。

    :param video: 视频路径
    :param sample_rate: 采样率（webrtcvad 支持 8/16/32/48k）
    :return: 生成器，产出 bytes
    """
    # 只保留人声频段并做轻度降噪：电影配乐与低频轰鸣会被 webrtcvad 当成语音，
    # 原始频谱下 20ms 帧的「有声」占比能高到 85%，参考信号近乎全白，对齐自然算不准。
    process = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(sample_rate),
         "-af", "highpass=f=200,lowpass=f=3400,afftdn=nf=-25",
         "-f", "s16le", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    bytes_per_frame = int(sample_rate * FRAME_DURATION_MS / 1000) * 2
    try:
        buffer = b""
        while True:
            chunk = process.stdout.read(bytes_per_frame * 200)
            if not chunk:
                break
            buffer += chunk
            while len(buffer) >= bytes_per_frame:
                yield buffer[:bytes_per_frame]
                buffer = buffer[bytes_per_frame:]
        if buffer:
            yield buffer.ljust(bytes_per_frame, b"\x00")
    finally:
        try:
            process.stdout.close()
        except Exception:
            pass
        process.terminate()
        try:
            process.wait(timeout=5)
        except Exception:
            process.kill()


def audio_vad_webrtc(video: Path) -> Optional[Any]:
    """
    用 webrtcvad 检测音轨的语音活动。

    :param video: 视频路径
    :return: 0/1 序列；不可用时返回 None
    """
    try:
        import webrtcvad
    except Exception:
        return None
    np = _numpy()
    try:
        detector = webrtcvad.Vad(int(os.environ.get("SGF_VAD_MODE", "3")))
    except Exception:
        return None
    frames: List[float] = []
    try:
        for frame in _pcm_chunks(video):
            try:
                frames.append(1.0 if detector.is_speech(frame, 8000) else 0.0)
            except Exception:
                frames.append(0.0)
    except Exception as err:
        logger.warning(f"字幕补齐：音轨 VAD 失败 {video.name} {err}")
        return None
    if not frames:
        return None
    # webrtcvad 的帧长是 20ms，与 SAMPLE_RATE 一致
    return np.asarray(frames, dtype=np.float32)


def audio_vad_rms(video: Path) -> Optional[Any]:
    """
    用 RMS 能量做兜底 VAD。

    :param video: 视频路径
    :return: 0/1 序列；失败返回 None
    """
    np = _numpy()
    levels: List[float] = []
    try:
        for frame in _pcm_chunks(video):
            samples = np.frombuffer(frame, dtype=np.int16).astype(np.float32)
            if samples.size == 0:
                continue
            levels.append(float(np.sqrt(np.mean(samples ** 2))))
    except Exception as err:
        logger.warning(f"字幕补齐：RMS VAD 失败 {video.name} {err}")
        return None
    if not levels:
        return None
    values = np.asarray(levels, dtype=np.float32)
    # 低于均值的 35% 视为静音，避免整段被判定为有声
    threshold = max(float(values.mean()) * 0.35, 50.0)
    return (values > threshold).astype(np.float32)


# ----------------------------------------------------------------------
# 组合入口
# ----------------------------------------------------------------------

def build_base_signal(video: Path, cache_root: Path, *, ttl_hours: int = 0,
                      ttl_unit: str = "hour") -> Tuple[Optional[Any], str]:
    """
    构造参考信号：内封字幕优先，其次 webrtcvad，最后 RMS。

    :param video: 视频路径
    :param cache_root: 缓存根目录
    :param ttl_hours: 缓存有效期；>0 时先清理过期缓存
    :return: (信号数组, 来源标识)
    """
    np = _numpy()
    purge_expired(cache_root, ttl_hours, ttl_unit)
    folder = _cache_dir(cache_root, video)
    signature = _signature(video)
    manifest_path = folder / "manifest.json"
    manifest: Dict[str, Any] = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}
    if manifest.get("signature") != signature:
        manifest = {"signature": signature}

    # 1) 内封字幕
    embedded_cache = folder / "embedded.npy"
    if embedded_cache.exists() and manifest.get("embedded"):
        try:
            return np.load(str(embedded_cache)).astype(np.float32), manifest["embedded_source"]
        except Exception:
            pass
    streams = probe_text_subtitle_streams(video)
    best: Optional[Tuple[Any, str]] = None
    if streams:
        with tempfile.TemporaryDirectory(prefix="sgf-sub-") as tmp:
            for order, stream in enumerate(streams[:8]):
                out_path = Path(tmp) / f"s{order}.srt"
                if not extract_embedded_subtitle(video, int(stream["index"]), out_path):
                    continue
                events = load_subtitle_events(out_path)
                if len(events) < 30:
                    continue
                signal = events_to_vad(events)
                if best is None or int(signal.sum()) > int(best[0].sum()):
                    best = (signal, f"embedded:{stream.get('language') or stream.get('codec')}")
    if best is not None:
        try:
            np.save(str(embedded_cache), best[0])
            manifest["embedded"] = True
            manifest["embedded_source"] = best[1]
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        return best[0], best[1]

    # 2) 音轨 VAD
    for kind, builder in (("webrtc", audio_vad_webrtc), ("rms", audio_vad_rms)):
        cache_file = folder / f"audio-{kind}.npy"
        if cache_file.exists() and manifest.get(f"audio_{kind}"):
            try:
                return np.load(str(cache_file)).astype(np.float32), f"audio:{kind}:cache"
            except Exception:
                pass
        signal = builder(video)
        if signal is None:
            continue
        try:
            np.save(str(cache_file), signal)
            manifest[f"audio_{kind}"] = True
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        return signal, f"audio:{kind}"
    return None, ""
