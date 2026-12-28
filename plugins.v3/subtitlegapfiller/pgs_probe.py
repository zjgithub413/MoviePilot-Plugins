"""内封图形字幕（PGS）中文探测。

PGS/VobSub 这类字幕轨没有语言标记时（大量 rip 都是 `und`），
只读容器语言标记会把「明明有中文字幕」的片子误判成缺口。这里直接解码
图形字幕帧做 OCR，判断是否有中文台词；不产出字幕文件。

依赖 ffmpeg 自带的 PGS 解码器，由 pyav 调用：不需要分发 .sup，也不必自己解 RLE。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.log import logger

from .hard_subtitle import _run_env, ensure_tesseract, tesseract_available

# 抽样窗口：从这些时间点开始各取若干条字幕（秒）
SAMPLE_STARTS = (300, 1200, 2400, 3600)
# 每个起点最多看多少条字幕
PER_WINDOW = 6
# 一条字幕里至少多少汉字才算中文（繁体经简体模型识别会有错字，阈值不宜太高）
MIN_HAN_PER_LINE = 5
MIN_HAN_RATIO = 0.6
MIN_HAN_RUN = 3


# pyav 的持久化安装目录（与 py7zr / tesseract 同级）
DEFAULT_AV_DIR = "/config/tools/subtitlepgs"
# 与 opencc / timelib 同一套 Python 解释器
PYTHON_BIN = "/opt/venv/bin/python"


def resolve_av_dir(configured: str = "") -> Path:
    """
    解析 pyav 的安装目录。

    :param configured: 用户配置的目录
    :return: 目录路径
    """
    text = str(configured or "").strip()
    return Path(text) if text else Path(DEFAULT_AV_DIR)


def install_av_offline(directory: Optional[Path] = None) -> Dict[str, Any]:
    """
    用安装目录里的 whl 离线安装 pyav。

    适合容器完全断网的情况：在能上网的机器上下载好 av 及其依赖的 whl
    （文件名需匹配本机架构与 Python 版本），放进安装目录后点一次即可。

    :param directory: 安装目录
    :return: {success, mode, message, wheels, output}
    """
    import importlib

    target = Path(directory) if directory else Path(DEFAULT_AV_DIR)
    target.mkdir(parents=True, exist_ok=True)
    wheels = sorted(target.glob("*.whl"))
    if not wheels:
        return {"success": False, "available": False, "mode": "offline", "wheels": [],
                "message": "安装目录里没有 .whl 文件，请先上传 pyav 的 wheel"}
    last = ""
    success = False
    for command in ([["uv", "pip", "install", "--target", str(target), "--python", PYTHON_BIN,
                      "--no-index"] + [str(p) for p in wheels]],
                    [[PYTHON_BIN, "-m", "pip", "install", "--target", str(target), "--no-index"]
                     + [str(p) for p in wheels]]):
        if not shutil.which(command[0]) and not Path(command[0]).exists():
            continue
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=900)
        except Exception as err:
            last = str(err)
            continue
        last = (completed.stderr or completed.stdout or "")[-3000:]
        if completed.returncode == 0:
            success = True
            break
    for name in [key for key in sys.modules if key == "av" or key.startswith("av.")]:
        sys.modules.pop(name, None)
    if str(target) not in sys.path:
        sys.path.insert(0, str(target))
    importlib.invalidate_caches()
    try:
        module = importlib.import_module("av")
        version = str(getattr(module, "__version__", "") or "")
        available = True
    except Exception as err:
        version = ""
        available = False
        last = f"{err}"
    return {
        "success": bool(success and available),
        "available": available,
        "mode": "offline",
        "version": version,
        "directory": str(target),
        "wheels": [p.name for p in wheels],
        "message": (f"已离线安装 pyav {version}" if available
                    else f"离线安装失败：{', '.join(p.name for p in wheels)}"),
        "output": last,
    }


def install_av(directory: Optional[Path] = None) -> Dict[str, Any]:
    """
    安装 pyav 到持久化目录（联网优先，失败退回目录内的 whl）。

    与 opencc / 调轴依赖同一套逻辑：uv pip → python -m pip → 离线 whl，
    装完立刻清导入缓存并试导入一次，返回能否真的用起来。

    :param directory: 安装目录
    :return: {success, mode, message, installed, output}
    """
    import importlib

    target = Path(directory) if directory else Path(DEFAULT_AV_DIR)
    target.mkdir(parents=True, exist_ok=True)
    commands = [
        ["uv", "pip", "install", "--target", str(target), "--python", PYTHON_BIN, "av"],
        [PYTHON_BIN, "-m", "pip", "install", "--target", str(target), "av"],
    ]
    last = "没有可用的 uv 或 pip 命令"
    success = False
    mode = "online"
    for command in commands:
        if not shutil.which(command[0]) and not Path(command[0]).exists():
            continue
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=900)
        except Exception as err:
            last = str(err)
            continue
        last = (completed.stderr or completed.stdout or "")[-3000:]
        if completed.returncode == 0:
            success = True
            break
    if not success:
        wheels = sorted(target.glob("*.whl"))
        if wheels:
            for command in ([["uv", "pip", "install", "--target", str(target), "--python", PYTHON_BIN,
                              "--no-index"] + [str(p) for p in wheels]],
                            [[PYTHON_BIN, "-m", "pip", "install", "--target", str(target), "--no-index"]
                             + [str(p) for p in wheels]]):
                if not shutil.which(command[0]) and not Path(command[0]).exists():
                    continue
                try:
                    completed = subprocess.run(command, capture_output=True, text=True, timeout=900)
                except Exception as err:
                    last = str(err)
                    continue
                last = (completed.stderr or completed.stdout or "")[-3000:]
                if completed.returncode == 0:
                    success = True
                    mode = "offline"
                    break
    # 装完清掉旧的失败导入，再真正试一次
    for name in [key for key in sys.modules if key == "av" or key.startswith("av.")]:
        sys.modules.pop(name, None)
    if str(target) not in sys.path:
        sys.path.insert(0, str(target))
    importlib.invalidate_caches()
    try:
        module = importlib.import_module("av")
        version = str(getattr(module, "__version__", "") or "")
        available = True
    except Exception as err:
        available = False
        version = ""
        last = f"{err}"
    return {
        "success": bool(success and available),
        "available": available,
        "mode": mode,
        "version": version,
        "directory": str(target),
        "message": (f"已{'离线' if mode == 'offline' else '联网'}安装 pyav {version}".strip()
                    if available else "pyav 安装或导入失败"),
        "output": last,
    }


def av_available(directory: Optional[Path] = None) -> bool:
    """
    只检查 pyav 是否能导入，缺失也不安装。

    状态查询接口（api_pgs_status）必须用这个：_load_av 缺失时会就地下载安装
    （111MB），状态检查不该有副作用——否则点一下 tesseract 的「安装 / 修复」，
    前端刷新状态就会顺手把 pyav 也装上。

    :param directory: pyav 安装目录（缺省用默认目录）
    :return: 能否导入
    """
    import sys

    target = Path(directory) if directory else Path(DEFAULT_AV_DIR)
    for extra in (str(target), "/config/tools/av"):
        if Path(extra).is_dir() and extra not in sys.path:
            sys.path.insert(0, extra)
    try:
        import av  # noqa: F401
        return True
    except Exception:
        return False


def _load_av() -> Any:
    """
    加载 pyav（ffmpeg 绑定），缺失时就地安装到持久化目录。

    放在 /config/tools 下而不是装进 Python 环境：容器重建后依然可用。

    :return: av 模块；装不上时 None
    """
    import sys

    target = Path("/config/tools/subtitlepgs")
    for extra in (str(target), "/config/tools/av"):
        if Path(extra).is_dir() and extra not in sys.path:
            sys.path.insert(0, extra)
    try:
        import av
        return av
    except Exception:
        pass
    try:
        result = install_av(target)
        if not result.get("available"):
            logger.warning(f"字幕补齐：安装 pyav 失败 {str(result.get('output') or '')[-200:]}")
            return None
        import av
        return av
    except Exception as err:
        logger.warning(f"字幕补齐：安装 pyav 失败 {err}")
        return None


def _chinese_line(text: str) -> Optional[str]:
    """
    在 OCR 文本里找像中文台词的一行。

    :param text: OCR 文本
    :return: 命中的行；没有则 None
    """
    for line in text.splitlines():
        chars = [ch for ch in line if not ch.isspace()]
        if len(chars) < MIN_HAN_PER_LINE:
            continue
        han = sum(1 for ch in chars if "\u4e00" <= ch <= "\u9fff")
        if han < MIN_HAN_PER_LINE:
            continue
        if han / len(chars) < MIN_HAN_RATIO:
            continue
        run = best = 0
        for ch in line:
            if "\u4e00" <= ch <= "\u9fff":
                run += 1
                best = max(best, run)
            else:
                run = 0
        if best >= MIN_HAN_RUN:
            return line.strip()[:60]
    return None


def _ocr(path: Path, root: Optional[Path] = None) -> str:
    """
    调用 tesseract 识别一张图。

    :param path: 图片路径
    :return: 识别文本
    """
    binary = ensure_tesseract(root)
    if not binary:
        return ""
    env = _run_env(root)
    # 单行字幕用 --psm 6（统一文本块）识别率最差，实测漏笔画严重；
    # --psm 13（原始单行，跳过布局分析）对这字形最准
    for psm in ("13", "6"):
        try:
            result = subprocess.run(
                [binary, str(path), "-", "-l", "chi_sim", "--psm", psm],
                capture_output=True, text=True, timeout=30, env=env,
            )
        except Exception:
            continue
        text = result.stdout or ""
        if text.strip():
            return text
    return ""


def _frame_to_image(frame: Any) -> Optional[Any]:
    """
    把 pyav 的图形字幕帧转成 PIL 图像（白字黑底，OCR 更稳）。

    PGS 的调色板索引没有「0 是背景」的约定：蓝光原盘常见 255 背景 + 254 文字，
    0 可能根本没用过。早先按 idx>0 当文字，整帧会几乎全白，OCR 读不出东西，
    这类片子就被误判成「没有中文字幕」。这里按像素统计自动判定：
    出现最多的索引当背景、次多的当文字前景；统计不明显时再退回「0 为背景」。

    :param frame: av.subtitles.subtitle.BitmapSubtitle
    :return: PIL.Image；不可用时 None
    """
    try:
        from PIL import Image
        import numpy as np
    except Exception:
        return None
    try:
        width, height = int(frame.width), int(frame.height)
        if width <= 0 or height <= 0:
            return None
        raw = bytes(frame.planes[0])
        idx = np.frombuffer(raw, dtype="uint8")[: width * height].reshape(height, width)
        counts = np.bincount(idx.ravel(), minlength=256)
        total = int(width * height)
        # 只统计「有意义」的几种颜色：超过 32 像素的索引，避免把零星抗锯齿色当背景
        significant = [int(i) for i in range(256) if counts[i] >= 32]
        if significant:
            # 背景 = 这几种颜色里像素最少的那一种（字幕图里背景只是字形周围的一圈）；
            # 字形本体 = 像素最多的那一种。实测蓝光 PGS 是 255 背景 + 254 字形，
            # 而像素数 255 反而更多（透明区域也算进去了），所以不能简单取最多当背景。
            backgrounds = sorted(significant, key=lambda i: counts[i])
            text_color = max(significant, key=lambda i: counts[i])
            background = backgrounds[0] if backgrounds[0] != text_color else (
                backgrounds[1] if len(backgrounds) > 1 else -1)
            if background >= 0 and counts[text_color] < total * 0.9:
                text = idx == text_color
            else:
                text = idx != background if background >= 0 else (idx > 0)
        else:
            # 没有明显的主背景色：退回「0 是背景」的旧约定
            text = idx > 0
        img = np.zeros((height, width, 3), dtype="uint8")
        img[text] = (255, 255, 255)
        return Image.fromarray(img)
    except Exception as err:
        logger.debug(f"字幕补齐：图形字幕帧转换失败 {err}")
        return None


def detect_chinese_pgs(video: Path, *, stream_index: int, length: float = 0.0,
                       root: Optional[Path] = None) -> Dict[str, Any]:
    """
    解码指定图形字幕轨，抽样 OCR 判断是否含中文。

    :param video: 视频路径
    :param stream_index: 字幕轨索引
    :param length: 已知时长（秒），用于截断抽样窗口
    :param root: tesseract 安装根目录（图形字幕 OCR 自己的那份）
    :return: {available, is_chinese, samples, texts, reason}
    """
    if not tesseract_available(root):
        return {"available": False, "is_chinese": False, "samples": 0,
                "reason": "未找到 tesseract 或 chi_sim 语言包"}
    av = _load_av()
    if av is None:
        return {"available": False, "is_chinese": False, "samples": 0,
                "reason": "未安装图形字幕解码库（pyav）"}
    work = Path(tempfile.mkdtemp(prefix="pgs_ocr_"))
    texts: List[str] = []
    checked = 0
    try:
        container = av.open(str(video))
        stream = container.streams[stream_index]
        wanted = [t for t in SAMPLE_STARTS if not length or t < length - 60] or [0]
        saved = 0
        for start in wanted:
            # 每段重新解一次：PGS 轨无法随机 seek，只能从头顺序读，读到窗口就停
            container = av.open(str(video))
            stream = container.streams[stream_index]
            got = 0
            for packet in container.demux(stream):
                if packet.pts is None:
                    continue
                moment = float(packet.pts * packet.time_base)
                if moment < start:
                    continue
                for frame in packet.decode():
                    image = _frame_to_image(frame)
                    if image is None:
                        continue
                    png = work / f"s{start}_{got}.png"
                    image.save(png)
                    got += 1
                    checked += 1
                    line = _chinese_line(_ocr(png, root))
                    if line:
                        texts.append(line)
                        return {"available": True, "is_chinese": True, "samples": checked,
                                "texts": texts[:5], "reason": ""}
                    break
                if got >= PER_WINDOW:
                    break
            if got >= PER_WINDOW:
                saved += 1
            if saved >= 2:
                break
    except Exception as err:
        logger.debug(f"字幕补齐：图形字幕 OCR 失败 {err}")
        if not checked:
            return {"available": False, "is_chinese": False, "samples": 0, "reason": str(err)[:120]}
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"available": True, "is_chinese": False, "samples": checked, "texts": [], "reason": ""}
