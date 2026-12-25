"""
DVD 标题转封装：把同一标题集的多个 VOB 分卷拼成单个 MKV。

流程分两步，都是为了绕开 DVD 分卷的时间戳问题：

1. 逐段处理：每个 VOB 用 -t 精确截断到「帧数 ÷ 帧率」的真实时长，视频重新编码为
   MPEG-2（-q:v 2，与源同为 MPEG-2，画质几乎无损，速度约 40 倍速），音频与 DVD
   图形字幕直接复制。这样每个中间文件的时长都准确，且不再含无时间戳的坏包。
2. 顺序拼接：把上一步的中间文件用 concat 分离器按顺序接起来（全部 stream copy）。

为什么不直接 concat 原始 VOB：实测这些镜像的分卷内 PTS 会跳到几万秒外，
直接拼接会得到几十小时的假时长，stream copy 还会因“无时间戳包”中途报错。
"""

import shutil
import subprocess
import threading
from pathlib import Path
from typing import Callable, List, Optional

from app.sdk.logging import logger

from .dolbyvision import _env_with_libs, mkvmerge_path
from .dvd import DvdTitle
from .remuxer import RemuxCanceled, RemuxError

# 视频重编码质量：MPEG-2 的 -q:v 2 接近视觉无损
_VIDEO_QSCALE = "2"
# 单段的等待上限（秒），超出视为卡死
_PART_TIMEOUT = 6 * 60 * 60
# 拼接的等待上限（秒）
_JOIN_TIMEOUT = 3 * 60 * 60


def source_subtitles(path: Path) -> int:
    """
    统计分卷内的字幕轨数量（DVD 图形字幕）。

    :param path: VOB 分卷
    :return: 字幕轨数量
    """
    import json
    import shutil

    ffprobe = shutil.which("ffprobe") or "ffprobe"
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=600,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    if result.returncode != 0:
        return 0
    try:
        streams = (json.loads(result.stdout or "{}") or {}).get("streams") or []
    except ValueError:
        return 0
    return sum(1 for stream in streams if stream.get("codec_type") == "subtitle")


def _empty_vobsub(folder: Path) -> Optional[Path]:
    """
    生成一份不含时间条目的 VobSub 索引，作为无字幕分卷的占位字幕轨。

    concat 要求各输入流结构一致，否则拼接时会丢掉整条字幕轨。占位轨只声明
    语言与调色板、不含任何 timestamp，因此成品里是一条不会显示内容的字幕轨。

    :param folder: 中间文件目录
    :return: .idx 路径；生成失败时返回 None
    """
    folder.mkdir(parents=True, exist_ok=True)
    idx = folder / "empty.idx"
    sub = folder / "empty.sub"
    if idx.is_file() and sub.is_file():
        return idx
    head = (
        "# VobSub index file, v7 (do not modify this line!)\n"
        "palette: 000000, 0000ff, 00ff00, ff0000, ffff00, ff00ff, 00ffff, ffffff, "
        "808000, 8080ff, 800080, 80ff80, 008080, ff8080, 555555, aaaaaa\n"
        "langidx: 0\n\nid: und, index: 0\n"
    )
    try:
        idx.write_text(head, encoding="latin-1")
        sub.write_bytes(b"")
    except OSError as err:
        logger.debug(f"BDMV Remux：生成占位字幕索引失败 {err}")
        return None
    return idx


class DvdRemuxer:
    """把一个 DVD 标题的分卷拼成 MKV。"""

    def __init__(self, ffmpeg: str = "ffmpeg") -> None:
        """
        初始化转封装器。

        :param ffmpeg: ffmpeg 可执行文件
        """
        self._ffmpeg = ffmpeg
        self._process: Optional[subprocess.Popen] = None
        self._terminated = threading.Event()
        # 占位字幕索引（从本组带字幕的分卷中提取），无字幕分卷复用
        self._subtitle_placeholder: Optional[Path] = None
        # 带字幕分卷的字幕条数上限（用于给无字幕分卷补齐占位轨）
        self._subtitle_width: int = 1

    def cancel(self) -> None:
        """
        终止当前转封装（等待中的拼接也会随之退出）。

        :return: 无返回值
        """
        self._terminated.set()
        process = self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def remux(
        self,
        title: DvdTitle,
        target: Path,
        work_dir: Path,
        subtitle_track: int = 0,
        on_progress: Optional[Callable[[int, str], None]] = None,
    ) -> Path:
        """
        把标题的所有分卷拼成 target。

        :param title: DVD 标题
        :param target: 输出 MKV
        :param work_dir: 中间文件目录
        :param subtitle_track: 保留第几条字幕轨；0 表示全部
        :param on_progress: 进度回调（百分比, 阶段说明）
        :return: 输出文件路径
        :raises RemuxError: 转封装失败
        :raises RemuxCanceled: 用户停止
        """
        if not title.parts:
            raise RemuxError("该 DVD 标题没有可用分卷")
        target.parent.mkdir(parents=True, exist_ok=True)
        work_dir.mkdir(parents=True, exist_ok=True)
        total = sum(part.seconds for part in title.parts) or 1.0
        done = 0.0
        parts: List[Path] = []
        # 先准备好占位字幕（仅当标题里既有带字幕又有不带字幕的分卷时才需要）
        self._subtitle_width = max((part.subtitle_count for part in title.parts), default=1)
        self._subtitle_placeholder = self._prepare_placeholder(title, work_dir)
        try:
            # 第一步：逐段截断到真实时长
            for index, part in enumerate(title.parts, start=1):
                self._check_cancel()
                if part.seconds <= 0:
                    continue
                part_file = work_dir / f"part_{index:02d}.mkv"
                stage = f"处理第 {index}/{len(title.parts)} 段"
                self._run_part(part.path, part_file, part.seconds, subtitle_track, done / total, on_progress, stage)
                parts.append(part_file)
                done += part.seconds
                if on_progress:
                    on_progress(int(min(99, done / total * 100)), stage)
            if not parts:
                raise RemuxError("分卷时长读取失败，无法拼接")
            self._check_cancel()
            # 第二步：按顺序拼接
            if on_progress:
                on_progress(99, "拼接分卷")
            self._join(parts, target)
            if not target.is_file() or target.stat().st_size <= 0:
                raise RemuxError("拼接后没有得到有效文件")
            return target
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def _check_cancel(self) -> None:
        """
        检查是否已被用户停止。

        :return: 无返回值
        :raises RemuxCanceled: 已停止
        """
        if self._terminated.is_set():
            raise RemuxCanceled("用户停止 DVD 转封装")

    def _run_part(
        self,
        source: Path,
        target: Path,
        seconds: float,
        subtitle_track: int,
        base_ratio: float,
        on_progress: Optional[Callable[[int, str], None]],
        stage: str,
    ) -> None:
        """
        处理单个分卷：截断到真实时长并输出中间 MKV。

        :param source: VOB 分卷
        :param target: 中间文件
        :param seconds: 该段真实时长
        :param subtitle_track: 保留第几条字幕轨；0 表示全部
        :param base_ratio: 本段之前已完成的比例
        :param on_progress: 进度回调
        :param stage: 阶段说明
        :return: 无返回值
        """
        # DVD 的字幕往往只出现在部分分卷里（实测《夜半歌声》只有第 3、5 段带 3 条字幕），
        # 而 concat 拼接要求各段流结构一致，否则字幕轨会被整体丢弃。
        # 因此无字幕的分卷也挂一条「占位 VobSub」轨：它来自本组带字幕片段的极小样本，
        # 成品里只是一条没有可见内容的字幕轨，不影响播放，却能保住真字幕。
        placeholder = self._subtitle_placeholder
        subtitle_count = source_subtitles(source)
        command = [self._ffmpeg, "-hide_banner", "-nostdin", "-y", "-i", str(source)]
        if placeholder is not None and subtitle_count == 0:
            # 用占位字幕补齐到与带字幕分卷相同的条数，否则 concat 只保留 1 条
            for _ in range(max(1, self._subtitle_width)):
                command += ["-i", str(placeholder)]
            command += ["-map", "0:v:0", "-map", "0:a?"]
            for index in range(1, max(1, self._subtitle_width) + 1):
                command += ["-map", f"{index}:s:0"]
            command += ["-c:s", "copy"]
        elif subtitle_count > 0:
            command += ["-map", "0:v:0", "-map", "0:a?"]
            if subtitle_track == 0:
                command += ["-map", "0:s?"]
            else:
                command += ["-map", f"0:s:{subtitle_track - 1}?"]
            command += ["-c:s", "dvdsub"]
        else:
            command += ["-map", "0:v:0", "-map", "0:a?"]
        # -t 必须写在输出文件之前：放在 -i 之后会被当成输入端裁剪，导致整段都被录入
        command += [
            "-c:v", "mpeg2video", "-q:v", _VIDEO_QSCALE,
            "-c:a", "copy",
            "-max_muxing_queue_size", "4096",
            "-t", f"{seconds:.3f}",
            str(target),
        ]
        self._launch(command, _PART_TIMEOUT, f"{stage} 失败")
        # 中途被终止时 ffmpeg 返回非 0，这里补一次停止检查，避免误报为失败
        self._check_cancel()

    def _join(self, parts: List[Path], target: Path) -> None:
        """
        按顺序拼接中间文件。

        :param parts: 中间文件（按播放顺序）
        :param target: 输出 MKV
        :return: 无返回值
        """
        if len(parts) == 1:
            shutil.move(str(parts[0]), str(target))
            return
        list_file = parts[0].parent / "concat.txt"
        lines = []
        for part in parts:
            text = str(part).replace("'", "'\\''")
            lines.append(f"file '{text}'")
        list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        command = [
            self._ffmpeg, "-hide_banner", "-nostdin", "-y",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-map", "0", "-c", "copy",
            "-max_muxing_queue_size", "4096",
            str(target),
        ]
        self._launch(command, _JOIN_TIMEOUT, "拼接分卷失败")

    def _launch(self, command: List[str], timeout: int, error_prefix: str) -> None:
        """
        运行一个 ffmpeg 命令并收集失败原因。

        :param command: 命令参数
        :param timeout: 超时秒数
        :param error_prefix: 失败说明前缀
        :return: 无返回值
        :raises RemuxError: 命令失败
        """
        logger.info(f"BDMV Remux：DVD 转封装命令 {' '.join(command[:8])} …")
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as err:
            raise RemuxError(f"{error_prefix}：无法启动 ffmpeg（{err}）") from err
        self._process = process
        try:
            _, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as err:
            process.kill()
            process.communicate()
            raise RemuxError(f"{error_prefix}：超过 {timeout // 3600} 小时未完成") from err
        finally:
            self._process = None
        if process.returncode != 0:
            tail = (stderr or "").strip().splitlines()
            reason = " / ".join(tail[-3:]) if tail else f"ffmpeg 返回码 {process.returncode}"
            raise RemuxError(f"{error_prefix}：{reason}"[:300])

    def _prepare_placeholder(self, title: DvdTitle, work_dir: Path) -> Optional[Path]:
        """
        从带字幕的分卷里提取一份极小的 VobSub 索引，供无字幕分卷做占位轨。

        只有「部分分卷带字幕、部分不带」时才需要占位；每段都带或都不带字幕时跳过。
        实测做法：ffmpeg 截取该分卷前 2 秒的字幕轨封装进临时 MKV，再用 mkvextract
        导出 .idx/.sub —— 这份索引能被 ffmpeg 当作合法字幕输入。

        :param title: DVD 标题
        :param work_dir: 中间文件目录
        :return: .idx 路径；不需要或提取失败时返回 None
        """
        with_sub = [part for part in title.parts if part.subtitle_count]
        if not with_sub or len(with_sub) == len(title.parts):
            return None
        binary = mkvmerge_path()
        if not binary:
            logger.info("BDMV Remux：未安装 mkvmerge，DVD 分卷间的字幕无法保留（其余部分正常转封装）")
            return None
        work_dir.mkdir(parents=True, exist_ok=True)
        idx = work_dir / "placeholder.idx"
        if idx.is_file():
            return idx
        sample = work_dir / "placeholder.mkv"
        command = [
            self._ffmpeg, "-hide_banner", "-nostdin", "-y",
            "-i", str(with_sub[0].path),
            "-map", "0:s:0", "-c:s", "dvdsub", "-t", "2",
            str(sample),
        ]
        try:
            self._launch(command, 600, "提取占位字幕失败")
        except (RemuxError, RemuxCanceled) as err:
            logger.debug(f"BDMV Remux：占位字幕提取失败，跳过（{err}）")
            return None
        extractor = str(Path(binary).parent / "mkvextract")
        if not Path(extractor).is_file():
            extractor = "mkvextract"
        try:
            result = subprocess.run(
                [extractor, str(sample), "tracks", f"0:{idx}"],
                capture_output=True, text=True, timeout=600, env=_env_with_libs(),
            )
        except (OSError, subprocess.SubprocessError) as err:
            logger.debug(f"BDMV Remux：导出占位字幕失败 {err}")
            return None
        if result.returncode != 0 or not idx.is_file():
            logger.debug(f"BDMV Remux：导出占位字幕返回 {result.returncode}")
            return None
        return idx
