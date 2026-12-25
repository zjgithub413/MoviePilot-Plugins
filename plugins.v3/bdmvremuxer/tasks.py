"""
扫描目标与清理动作：解析配置中的媒体库/下载目录，产出原盘任务，并清理原盘文件。

清理范围与“电影重复版本清理”插件保持一致：删除 BDMV、CERTIFICATE、MAKEMKV
等结构目录与 disc.inf 等原盘文件；同名 NFO、图片、字幕与刚生成的 MKV 保留。
"""

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from app.sdk.logging import logger

from .isomount import _detach_orphan_loops, release_and_remove
from .scanner import (
    STATUS_DONE,
    RemuxItem,
    disc_structure_paths,
    format_size,
)

# 原盘结构目录里若出现这些后缀的文件，说明是被刮削误写进去的附件，删目录前移到电影目录
_RESCUE_SUFFIXES = {
    ".nfo", ".srt", ".ass", ".ssa", ".sup", ".sub", ".idx", ".vtt", ".smi",
    ".jpg", ".jpeg", ".png", ".webp", ".tbn", ".txt", ".url",
}


@dataclass
class ScanResult:
    """扫描结果汇总。"""

    items: List[RemuxItem] = field(default_factory=list)
    movie_dirs: set = field(default_factory=set)
    errors: List[str] = field(default_factory=list)
    library_count: int = 0
    download_count: int = 0
    # 本次扫描中镜像（.iso）的挂载情况说明
    image_note: str = ""


def scan_targets(
    libraries: Sequence[Dict[str, str]],
    downloads: Sequence[Dict[str, str]],
    resolve: Callable[..., Optional[Path]],
    library_options: Callable[[], List[Dict[str, str]]],
    download_options: Callable[[], List[Dict[str, str]]],
    scanner: Any,
    tracker: Any,
    should_stop: Callable[[], bool],
    stop_event: Any = None,
) -> ScanResult:
    """
    扫描已配置的媒体库与下载目录。

    :param libraries: 配置中的媒体库目录
    :param downloads: 配置中的下载目录
    :param resolve: 目录解析函数（别名 + 保存路径 → Path）
    :param library_options: 媒体库目录选项来源
    :param download_options: 下载目录选项来源
    :param scanner: 原盘扫描器
    :param tracker: 进度跟踪器
    :param should_stop: 停止信号
    :return: 扫描结果
    """
    result = ScanResult()
    target_libraries = list(libraries)
    target_downloads = list(downloads)
    if not target_libraries and not target_downloads:
        # 未选择任何目录时，默认扫描全部电影类本地媒体库
        target_libraries = [{"name": row["value"], "path": row["path"]} for row in library_options()]
    if not target_libraries and not target_downloads:
        result.errors.append("未选择扫描目录，请先在插件设置中选择媒体库目录")
        logger.warning("BDMV Remux：未选择媒体库目录与下载目录，无法扫描")
        return result

    # 扫描会逐个挂载镜像：先清掉无人使用的 loop 残留，避免设备被占满导致后续镜像全部失败
    if getattr(scanner, "_scan_iso", False):
        try:
            _detach_orphan_loops()
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：清理空闲 loop 设备失败 {err}")
    roots = [("library", row) for row in target_libraries] + [
        ("download", row) for row in target_downloads
    ]
    for index, (kind, row) in enumerate(roots, start=1):
        if should_stop():
            break
        label = "媒体库" if kind == "library" else "下载"
        name = str(row.get("name") or "")
        path = resolve(name, row.get("path"), library=(kind == "library"))
        if path is None:
            result.errors.append(f"{label}目录 {name or row.get('path')} 不可用")
            logger.warning(f"BDMV Remux：{label}目录 {name} 不可用")
            continue
        if kind == "library":
            result.library_count += 1
        else:
            result.download_count += 1

        def on_progress(current: str, _name: str = name, _label: str = label) -> None:
            """更新扫描进度说明。"""
            tracker._data.update({"stage": "扫描", "current": f"{_label} {_name}：{current}"})  # noqa: SLF001
            tracker._save()  # noqa: SLF001

        if kind == "library":
            found = scanner.scan_library(path, name, stop_event, on_progress)
        else:
            found = scanner.scan_download_dir(path, name, stop_event, on_progress)
        for item in found:
            result.movie_dirs.add(str(item.movie_dir))
        result.items.extend(found)
        tracker.plan(index)
    notes = [scanner.image_summary()] if hasattr(scanner, "image_summary") else []
    if notes and notes[0]:
        result.image_note = notes[0]
    # 同一部电影有多个盘（多 ISO 或多碟套装）时合并成一条任务：海报一个，详情/预览显示多个盘，
    # 封装时按盘顺序拼成一个 MKV 并合并章节
    try:
        from .discmerge import merge_discs_of_movie

        result.items = merge_discs_of_movie(result.items)
    except Exception as err:  # noqa: BLE001
        logger.warning(f"BDMV Remux：合并多盘任务失败 {err}")
    return result


class Cleaner:
    """转封装完成后的命名与清理动作。"""

    @staticmethod
    def safe_filename(name: str) -> str:
        """
        生成文件系统安全的文件名主体。

        :param name: 原始名称
        :return: 替换非法字符后的名称
        """
        text = str(name or "").strip()
        for char in '/\\:*?"<>|':
            text = text.replace(char, " ")
        return " ".join(text.split()) or "movie"

    @staticmethod
    def clean_disc(item: RemuxItem, final_path: Path) -> str:
        """
        删除电影目录中的蓝光原盘结构与纯原盘目录。

        :param item: 原盘任务
        :param final_path: 已生成的 MKV
        :return: 清理结果说明
        """
        disc_dir = item.disc_dir
        movie_dir = item.movie_dir
        try:
            if not final_path.is_file() or final_path.stat().st_size <= 0:
                return "未找到已生成的 MKV，保留原盘文件"
        except OSError:
            return "未找到已生成的 MKV，保留原盘文件"
        # 镜像任务：原盘是 .iso 文件，卸载挂载后删除镜像本体（保留电影目录、NFO 与图片）
        if item.from_image:
            return Cleaner.clean_image(item, final_path)
        if not disc_dir.exists():
            return "原盘目录已不存在"
        targets = [
            path for path in disc_structure_paths(disc_dir, movie_dir)
            if path not in (movie_dir, final_path, final_path.parent)
        ]
        if not targets:
            return "未识别到原盘结构，未删除"
        # 刮削可能把 NFO/图片误写进 BDMV 等结构目录（宿主目录刮削会进子目录），
        # 整目录删除会连带丢掉这些文件；删除前先把非原盘文件挪到电影目录顶层。
        rescued = Cleaner.__rescue_from_structure_dirs(targets, movie_dir)
        if rescued:
            logger.info(f"BDMV Remux：已从原盘结构目录取出 {rescued} 个文件到 {movie_dir.name}")
        for target in targets:
            try:
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=True)
                else:
                    target.unlink(missing_ok=True)
            except OSError as err:
                logger.warning(f"BDMV Remux：删除 {target} 失败 {err}")
            if target.exists():
                logger.warning(f"BDMV Remux：原盘结构仍有残留 {target}")
                return f"原盘文件未完全删除：{target.name}"
        summary = f"已删除原盘 {len(targets)} 项（{format_size(item.size)}）"
        if disc_dir != movie_dir:
            try:
                remaining = [child for child in disc_dir.iterdir() if not _is_kept(child)]
                if not remaining:
                    shutil.rmtree(disc_dir, ignore_errors=True)
                    if not disc_dir.exists():
                        summary += f"，并移除空原盘目录 {disc_dir.name}"
            except OSError as err:
                logger.debug(f"BDMV Remux：检查原盘目录失败 {err}")
        logger.info(f"BDMV Remux：{summary}（{disc_dir}）")
        return summary

    @staticmethod
    def __rescue_from_structure_dirs(targets: Sequence[Path], movie_dir: Path) -> int:
        """
        删除原盘结构目录前，把被误写进去的附件（NFO、图片、字幕等）移到电影目录顶层。

        宿主目录刮削会进到 BDMV 等子目录写入 NFO，直接整目录删除会连带丢掉这些文件
        （实测 护肝人 (2026) 残留一个只有 index.nfo 的 BDMV 空壳）。

        :param targets: 即将删除的结构目录
        :param movie_dir: 电影目录（附件落点）
        :return: 移出的文件数量
        """
        moved = 0
        for target in targets:
            if not target.is_dir():
                continue
            for path in sorted(target.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                if path.suffix.casefold() not in _RESCUE_SUFFIXES:
                    continue
                destination = movie_dir / path.name
                try:
                    if destination.exists():
                        destination = movie_dir / f"{path.stem}.saved{path.suffix}"
                    shutil.move(str(path), str(destination))
                    moved += 1
                except OSError as err:
                    logger.debug(f"BDMV Remux：移出附件失败 {path} {err}")
        return moved

    @staticmethod
    def clean_image(item: RemuxItem, final_path: Path) -> str:
        """
        清理镜像任务的原始镜像：先卸载挂载，再删除 .iso 文件。

        卸载失败（镜像内仍有引用）时不删除镜像，避免破坏正在进行的任务；
        只删除镜像文件本身，电影目录中的 NFO、图片与刚生成的 MKV 都保留。

        :param item: 镜像任务
        :param final_path: 已生成的 MKV
        :return: 清理结果说明
        """
        image = item.image
        if image is None:
            return "未记录镜像路径，保留镜像文件"
        ok, message = release_and_remove(image)
        if not ok:
            logger.warning(f"BDMV Remux：{message}")
            return message
        summary = f"已删除镜像 {image.name}（{format_size(item.size)}）"
        logger.info(f"BDMV Remux：{summary}（{final_path.name}）")
        return summary

    @staticmethod
    def clean_discs(item: RemuxItem, final_path: Path) -> str:
        """
        清理多盘合并任务的全部盘：逐盘按单盘规则清理，汇总结果说明。

        每个盘可能是 .iso 镜像或 BDMV 目录：镜像盘走 clean_image（卸载后删除镜像），
        目录盘走 clean_disc（删除 BDMV/CERTIFICATE 等结构目录）。
        任一盘清理失败都如实写进说明，不影响其它盘。

        :param item: 多盘合并任务
        :param final_path: 已生成的 MKV
        :return: 清理结果说明
        """
        discs = [row for row in (item.discs or []) if isinstance(row, dict)]
        if not discs:
            return Cleaner.clean_disc(item, final_path)
        parts: List[str] = []
        failed: List[str] = []
        for disc in discs:
            label = str(disc.get("disc_label") or disc.get("image_path") or disc.get("disc_dir") or "盘")
            from copy import copy

            clone = copy(item)
            clone.image_path = str(disc.get("image_path") or "")
            clone.disc_dir = Path(str(disc.get("disc_dir") or item.disc_dir))
            clone.disc_root = str(disc.get("disc_root") or "")
            clone.size = int(disc.get("size") or 0)
            try:
                summary = Cleaner.clean_disc(clone, final_path)
            except Exception as err:  # noqa: BLE001
                logger.warning(f"BDMV Remux：多盘清理 {label} 失败 {err}")
                summary = f"清理失败：{err}"
            parts.append(f"{label}：{summary}")
            if "未完全删除" in summary or "失败" in summary or "保留" in summary:
                failed.append(label)
        text = "；".join(parts)
        if failed:
            text = f"部分盘未清理（{', '.join(failed)}）：{text}"
        logger.info(f"BDMV Remux：多盘清理结果：{text}")
        return text

    @staticmethod
    def drop_legacy_remux_files(movie_dir: Path) -> List[Path]:
        """
        清理旧版本遗留的带 remux 后缀的副件。

        旧实现把中间文件命名为 xxx.remux.mkv，刮削后会在同目录留下
        xxx.remux.nfo 等副件；这些不是正常产物，需要删除。

        :param movie_dir: 电影目录
        :return: 已删除的路径
        """
        removed: List[Path] = []
        try:
            children = list(movie_dir.iterdir())
        except OSError:
            return removed
        for child in children:
            if not child.is_file():
                continue
            if ".remux." not in child.name.casefold():
                continue
            try:
                child.unlink()
                removed.append(child)
                logger.info(f"BDMV Remux：清理遗留副件 {child.name}")
            except OSError as err:
                logger.warning(f"BDMV Remux：删除遗留副件失败 {child} {err}")
        return removed

    @staticmethod
    def remove_temp(item: RemuxItem) -> None:
        """
        清理任务遗留的临时 MKV（不触碰原盘结构）。

        覆盖历史与当前的中间文件名：*.remux.mkv、.*.remuxing.mkv，
        以及转封装过程中写入同目录的临时产物。

        :param item: 任务
        """
        patterns = ("*.remux.mkv", ".*.remuxing.mkv")
        for pattern in patterns:
            try:
                for temp in item.movie_dir.glob(pattern):
                    if temp.is_file():
                        temp.unlink(missing_ok=True)
                        logger.info(f"BDMV Remux：已清理临时文件 {temp.name}")
            except OSError as err:
                logger.debug(f"BDMV Remux：清理临时文件失败 {err}")
        # 转封装时还会在目标旁写 .xxx.remuxing.mkv，统一兜底清理
        try:
            for temp in item.movie_dir.glob(".*.remuxing.mkv"):
                if temp.is_file():
                    temp.unlink(missing_ok=True)
        except OSError:
            pass

    @staticmethod
    def existing_video(movie_dir: Path) -> Optional[Path]:
        """
        返回电影目录中已存在的成品视频。

        :param movie_dir: 电影目录
        :return: 视频文件或 None
        """
        from .organizer import existing_video

        return existing_video(movie_dir)


def _is_kept(path: Path) -> bool:
    """
    判断原盘目录内的条目是否属于需要保留的电影附件。

    :param path: 目录内条目
    :return: 属于附件时返回 True
    """
    if path.is_dir():
        return False
    suffix = path.suffix.casefold()
    return suffix in (
        ".nfo", ".srt", ".ass", ".ssa", ".sup", ".sub", ".idx", ".vtt", ".smi",
        ".jpg", ".jpeg", ".png", ".webp", ".tbn", ".txt", ".url", ".mkv", ".mp4",
    )
