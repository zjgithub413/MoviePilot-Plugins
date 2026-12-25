"""硬字幕（烧录字幕）中文检测。

硬字幕已经烘进画面像素，文件里没有字幕轨可读，只能用 OCR 抽样判断。
用途只有一个：**判断这部片已经有中文字幕**，避免被误判成缺口反复去下载。
不产出任何字幕文件（OCR 重建时间轴不可靠，不做）。

判定思路：
1. 沿时间轴均匀抽若干帧，避开片头片尾；
2. 每帧裁出画面下部字幕带，灰度化 + 放大 + 二值化（白字深描边最难识别，
   二值化后识别率提升明显）；
3. 用 tesseract（chi_sim）逐帧识别，按「行」判断是否是中文台词：
   汉字数够多、且汉字在本行可见字符里占多数；
4. 命中帧数达到阈值即认为该片带中文字幕。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.log import logger

# tesseract 的持久化安装位置：与 py7zr 一样放在 /config/tools 下，
# 容器重启不会丢失（用 apt 装在系统里的会随容器重置消失）。
# 自带 libtesseract/libleptonica 与 chi_sim 语言包，不依赖系统安装。
PERSIST_ROOT = Path("/config/tools/tesseract")
PERSIST_BIN = PERSIST_ROOT / "usr" / "bin" / "tesseract"
PERSIST_LIB = PERSIST_ROOT / "lib"
PERSIST_TESSDATA = PERSIST_ROOT / "usr" / "share" / "tesseract-ocr" / "5" / "tessdata"


def _tool(name: str) -> str:
    """
    定位外部工具（ffmpeg/ffprobe）。

    显式解析路径而不是依赖 PATH：插件的运行环境可能被裁剪过 PATH，
    直接写 "ffmpeg" 会静默失败，表现为「抽不到帧」而不是报错。

    :param name: 工具名
    :return: 可执行文件路径（找不到时回退为工具名，交给系统解析）
    """
    for candidate in (shutil.which(name), f"/usr/local/bin/{name}", f"/usr/bin/{name}"):
        if candidate and os.path.exists(candidate):
            return candidate
    return name

# 字幕带：画面底部这个高度区间（0.72~1.0）
BAND_TOP = 0.72
# 每帧放大倍数：字太小 OCR 会失败
SCALE = 3
# 一行至少多少汉字才算中文台词
MIN_HAN_PER_LINE = 5
# 汉字在该行可见字符中的最低占比
MIN_HAN_RATIO = 0.8
# 要求出现连续汉字串的最小长度：真实台词是成词的（「它也害怕」「捕猎成功率」），
# 而复杂画面产生的噪声是零星单字（「区二二」「人 必 届」），按这个区分
MIN_HAN_RUN = 3
# 允许的噪声字符上限：台词行里夹杂的标点/零星拉丁字母不多
MAX_JUNK_CHARS = 3
# 单帧 OCR 超时（秒）
OCR_TIMEOUT = 30
# 抽帧超时（秒）
FRAME_TIMEOUT = 45


def _run_env(root: Optional[Path] = None) -> Dict[str, str]:
    """
    构造运行 tesseract 所需的环境变量。

    持久化版本要把自带的库目录与语言包目录显式指出去，
    否则会去 /lib 与 /usr/share 找，容器重置后就找不到了。
    两个功能可以各装一份 tesseract，所以目录按调用方传入的根目录解析。

    :param root: tesseract 安装根目录，默认 /config/tools/tesseract
    :return: 环境变量
    """
    target = Path(root) if root else PERSIST_ROOT
    # 统一交给安装器模块处理：库可能在 lib/ 或 usr/lib/<triplet>/，
    # 两处逻辑必须一致，否则「能装上却跑不起来」
    try:
        from .tesseract_installer import _run_env as installer_env

        return installer_env(target)
    except Exception:
        env = dict(os.environ)
        lib_dir = target / "lib"
        tessdata = _tessdata_of(target)
        if lib_dir.exists():
            existing = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{lib_dir}:{existing}" if existing else str(lib_dir)
        if tessdata and not env.get("TESSDATA_PREFIX"):
            env["TESSDATA_PREFIX"] = str(tessdata)
        return env


def _tessdata_of(root: Path) -> Optional[Path]:
    """
    取某个安装根目录下的 tessdata 目录。

    :param root: 安装根目录
    :return: 目录；不存在时 None
    """
    try:
        from .tesseract_installer import _tessdata_path

        return _tessdata_path(Path(root))
    except Exception:
        base = Path(root) / "usr" / "share" / "tesseract-ocr"
        if base.is_dir():
            for candidate in sorted(base.glob("*/tessdata")):
                if candidate.is_dir():
                    return candidate
        return None


def ensure_tesseract(root: Optional[Path] = None) -> Optional[str]:
    """
    定位可用的 tesseract 可执行文件。

    优先用该功能自己的持久化目录，其次才用系统安装的。

    :param root: tesseract 安装根目录
    :return: 可执行文件路径；都不可用时 None
    """
    target = Path(root) if root else PERSIST_ROOT
    binary = target / "usr" / "bin" / "tesseract"
    if binary.exists():
        return str(binary)
    if target != PERSIST_ROOT:
        # 该功能自己的目录里没有再回退到默认目录，最后才是系统
        fallback = PERSIST_BIN
        if fallback.exists():
            return str(fallback)
    return shutil.which("tesseract")


def tesseract_available(root: Optional[Path] = None) -> bool:
    """
    检查 tesseract 与中文语言包是否就绪。

    :param root: tesseract 安装根目录
    :return: 是否可用
    """
    binary = ensure_tesseract(root)
    if not binary:
        return False
    # 语言包与二进制必须来自同一套：可执行文件回退到默认目录/系统时，
    # 环境变量也要按那个目录算，否则会在错的 tessdata 里找 chi_sim
    owner = Path(binary).parent.parent.parent if Path(binary).name == "tesseract" else None
    env = _run_env(owner if owner and (owner / "usr").is_dir() else root)
    try:
        out = subprocess.run([binary, "--list-langs"], capture_output=True, text=True,
                             timeout=20, env=env)
    except Exception:
        return False
    return "chi_sim" in (out.stdout or "") + (out.stderr or "")


def _grab_frame(video: Path, seconds: int, out: Path) -> bool:
    """
    在指定时间点抽一帧并缩到 1280 宽（统一尺度，OCR 更稳也更省时）。

    :param video: 视频路径
    :param seconds: 时间点（秒）
    :param out: 输出图片
    :return: 是否成功
    """
    try:
        result = subprocess.run(
            [_tool("ffmpeg"), "-v", "error", "-y", "-ss", str(seconds), "-i", str(video),
             "-vf", "scale=1280:-1", "-frames:v", "1", str(out)],
            capture_output=True, timeout=FRAME_TIMEOUT,
        )
    except Exception:
        return False
    return result.returncode == 0 and out.exists() and out.stat().st_size > 0


def _grab_frames(video: Path, start: int, interval: int, count: int, out_dir: Path) -> List[Path]:
    """
    在多个时间点各抽一帧。

    实测结论（1080p/4K 大码率片源）：
    - 「一次抽一批」的顺序解码要从片头一路解码到片尾，45 秒只能抽 3~8 帧；
    - 逐点 -ss seek 直接跳到关键帧，单点仅约 1.3 秒。
    因此这里用逐点 seek，并用线程池并发，几十秒内就能覆盖整部片。

    :param video: 视频路径
    :param start: 起始秒
    :param interval: 间隔秒
    :param count: 抽多少帧
    :param out_dir: 输出目录
    :return: 抽到的帧路径
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = [(index, start + index * max(1, interval)) for index in range(count)]

    def _one(item: Tuple[int, int]) -> Optional[Path]:
        """抽单个时间点的帧。"""
        index, second = item
        out = out_dir / f"f_{index:03d}.jpg"
        try:
            subprocess.run(
                [_tool("ffmpeg"), "-v", "error", "-y", "-ss", str(second), "-i", str(video),
                 "-frames:v", "1", "-q:v", "3", "-vf", "scale=1280:-1", str(out)],
                capture_output=True, timeout=FRAME_TIMEOUT,
            )
        except Exception:
            return None
        return out if out.exists() and out.stat().st_size > 0 else None

    from concurrent.futures import ThreadPoolExecutor

    frames: List[Path] = []
    # 并发 4 路：I/O 为主，开太多反而拖慢机械盘
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(_one, targets):
            if result:
                frames.append(result)
    return frames


def _prepare(frame: Path, out: Path) -> bool:
    """
    裁出字幕带并二值化。

    :param frame: 原始帧
    :param out: 处理后图片
    :return: 是否成功
    """
    try:
        from PIL import Image
    except Exception:
        return False
    try:
        img = Image.open(frame)
        width, height = img.size
        band = img.crop((0, int(height * BAND_TOP), width, height)).convert("L")
        band = band.resize((band.width * SCALE, band.height * SCALE), Image.LANCZOS)
        hist = band.histogram()
        total = sum(hist) or 1
        mean = sum(i * count for i, count in enumerate(hist)) / total
        # 字幕字通常比背景亮，取均值上方的阈值做二值化
        threshold = max(120, min(235, mean + 45))
        band.point(lambda p: 0 if p > threshold else 255).save(out)
        return True
    except Exception as err:
        logger.debug(f"字幕补齐：硬字幕帧预处理失败 {err}")
        return False


def _ocr(path: Path, root: Optional[Path] = None) -> str:
    """
    调用 tesseract 识别一张图。

    :param path: 图片路径
    :return: 识别文本
    """
    binary = ensure_tesseract(root)
    if not binary:
        return ""
    try:
        result = subprocess.run(
            [binary, str(path), "-", "-l", "chi_sim", "--psm", "6"],
            capture_output=True, text=True, timeout=OCR_TIMEOUT, env=_run_env(root),
        )
        return result.stdout or ""
    except Exception:
        return ""


def _chinese_line(text: str) -> Optional[Tuple[int, str]]:
    """
    在 OCR 文本里找像中文字幕的一行。

    只按行判断，避免把「一」「四」这类零星噪声累加成高占比。

    :param text: OCR 文本
    :return: (汉字数, 该行文本)；没有合格行时 None
    """
    best: Optional[Tuple[int, str]] = None
    for line in text.splitlines():
        chars = [ch for ch in line if not ch.isspace()]
        if len(chars) < MIN_HAN_PER_LINE:
            continue
        han = sum(1 for ch in chars if "\u4e00" <= ch <= "\u9fff")
        if han < MIN_HAN_PER_LINE:
            continue
        if han / len(chars) < MIN_HAN_RATIO:
            continue
        # 必须有连续汉字串（成词），否则就是画面纹理产生的散字噪声。
        # 注意用**原始行**判断连续：OCR 里的空格也要算断开，
        # 否则「一 四 区 本 国」这种被空格隔开的散字会被当成连续中文
        run = 0
        longest = 0
        for ch in line:
            if "\u4e00" <= ch <= "\u9fff":
                run += 1
                longest = max(longest, run)
            else:
                run = 0
        if longest < MIN_HAN_RUN:
            continue
        # 非汉字字符不能太多：真实台词行基本是汉字加少量标点
        if len(chars) - han > MAX_JUNK_CHARS:
            continue
        if best is None or han > best[0]:
            best = (han, line.strip())
    return best


def detect_chinese_hardsub(video: Path, *, samples: int = 60,
                           min_hits: int = 3,
                           duration: Optional[float] = None,
                           root: Optional[Path] = None) -> Dict[str, Any]:
    """
    抽样检测视频是否带硬字幕中文。

    :param video: 视频路径
    :param samples: 抽样帧数
    :param min_hits: 命中多少帧判为「有中文字幕」
    :param duration: 已知时长（秒），省一次探测
    :param root: tesseract 安装根目录（硬字幕检测自己的那份）
    :return: {available, is_chinese, hits, samples, texts}
    """
    if not tesseract_available(root):
        return {"available": False, "is_chinese": False, "hits": 0, "samples": 0,
                "reason": "未找到 tesseract 或 chi_sim 语言包"}
    if not video.is_file():
        return {"available": True, "is_chinese": False, "hits": 0, "samples": 0,
                "reason": "视频文件不存在"}
    length = float(duration or 0)
    if length <= 0:
        try:
            probe = subprocess.run(
                [_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                capture_output=True, text=True, timeout=30,
            )
            length = float((probe.stdout or "0").strip() or 0)
        except Exception:
            length = 0
    if length < 120:
        return {"available": True, "is_chinese": False, "hits": 0, "samples": 0,
                "reason": "视频过短或读不到时长"}
    work = Path(tempfile.mkdtemp(prefix="hardsub_"))
    hits = 0
    checked = 0
    texts: List[str] = []
    try:
        # 均匀抽样，两端各留 10%：片头片尾常是台标与演职员表。
        # 一次抽一批，比逐帧调用 ffmpeg 快一个数量级
        # 按固定间隔抽帧（分钟级），比按片长均分更稳定：
        # 长片不会因为间隔过大而漏掉字幕时段，短片也不会抽得过密
        interval = max(30, min(180, int(length / max(samples, 1))))
        frames = _grab_frames(video, 0, interval, samples, work)
        if not frames:
            # 批量抽帧失败时退回逐帧，保证功能可用
            frames = [work / f"f{index}.png" for index in range(samples)
                      if _grab_frame(video, int(start + step * index), work / f"f{index}.png")]
        for index, frame in enumerate(frames):
            if hits >= max(1, int(min_hits)):
                # 已经够判定「有中文字幕」，不必再跑剩余帧
                break
            prepared = work / f"p{index}.png"
            if not _prepare(frame, prepared):
                continue
            checked += 1
            line = _chinese_line(_ocr(prepared, root))
            if line:
                hits += 1
                texts.append(line[1][:40])
    finally:
        shutil.rmtree(work, ignore_errors=True)
    is_chinese = hits >= max(1, int(min_hits))
    if is_chinese:
        logger.info(f"字幕补齐：硬字幕检测命中 {hits}/{checked} 帧，判定含中文字幕 {video.name}")
    return {"available": True, "is_chinese": is_chinese, "hits": hits,
            "samples": checked, "texts": texts[:5]}
