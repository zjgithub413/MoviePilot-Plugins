"""
转封装完成后的整理：把 MKV 放回原电影目录，并按 TMDB 信息重命名与刮削。

整理遵循 MoviePilot 的标准重命名与刮削流程：
1. 识别媒体身份：优先使用电影目录 NFO 中的固定身份（TMDB/IMDb/豆瓣），
   其次沿用整理历史中的身份，最后按目录名识别；
2. 用系统的电影重命名格式渲染目标路径，渲染期间会触发插件的重命名事件；
3. 目标目录不是当前电影目录时移动文件，并在原目录保留 NFO 与图片；
4. 使用宿主刮削链写入 NFO、海报与背景图。
"""

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.sdk.logging import logger
from app.sdk.media import MetaInfoPath

# 视为成品视频的后缀，用于判断电影目录里是否已存在正片
VIDEO_EXTENSIONS = {
    ".mkv", ".mp4", ".m4v", ".avi", ".ts", ".m2ts", ".mov",
    ".wmv", ".flv", ".mpg", ".mpeg", ".rmvb", ".webm",
}
# 目录内保留的附件：移动 MKV 后这些文件继续留在原电影目录
SIDECAR_PATTERNS = ("*.nfo", "poster.*", "fanart.*", "folder.*", "backdrop.*", "banner.*",
                    "logo.*", "clearart.*", "landscape.*", "thumb.*", "disc.*", "*.srt",
                    "*.ass", "*.ssa", "*.sup", "*.sub", "*.idx", "*.vtt")
# 镜像任务使用的后缀：目录名不带片名时用于回退推断标题
IMAGE_SUFFIXES = (".iso",)


def _system_rename_format() -> str:
    """
    读取系统的电影重命名格式。

    :return: 重命名模板；读取失败时使用默认模板
    """
    default = "{{title}}{% if year %} ({{year}}){% endif %}/{{title}} - {{year}}{% if part %}{{part}}{% endif %}"
    try:
        from app.runtime.settings import get_runtime_setting
        from app.schemas.types import MediaType

        value = get_runtime_setting("MOVIE_RENAME_FORMAT", default)
        if isinstance(value, str) and value.strip():
            return value.strip()
    except Exception as err:
        logger.debug(f"BDMV Remux：读取重命名格式失败 {err}")
    return default


def _follow_scrape_source() -> bool:
    """
    读取“是否跟随 TMDB 信息变化”设置。

    :return: 开关状态
    """
    try:
        from app.runtime.settings import get_runtime_setting

        return bool(get_runtime_setting("SCRAP_FOLLOW_TMDB", False))
    except Exception:
        return False


def recognize_media(item: Any) -> Tuple[Any, Optional[str]]:
    """
    识别电影媒体信息。

    :param item: 原盘任务（含 NFO 身份、标题与年份）
    :return: (MediaInfo 或 None, 识别来源说明)
    """
    try:
        from app.chain.media import MediaChain
        from app.schemas.types import MediaSource, MediaType
    except Exception as err:
        logger.warning(f"BDMV Remux：媒体识别链不可用 {err}")
        return None, None
    # MediaChain 是宿主单例，使用启动组合根装配好的运行上下文
    chain = MediaChain()
    source = str(getattr(item, "media_source", "") or "").strip()
    media_id = str(getattr(item, "media_id", "") or "").strip()
    if source and media_id:
        try:
            info = chain.recognize_media(
                mtype=MediaType.MOVIE,
                media_source=MediaSource(source),
                media_id=media_id,
            )
            if info:
                return info, f"NFO 身份 {source}:{media_id}"
        except Exception as err:
            logger.warning(f"BDMV Remux：按 NFO 身份 {source}:{media_id} 识别失败 {err}")
    history = _history_identity(item)
    if history:
        try:
            info = chain.recognize_media(
                mtype=MediaType.MOVIE,
                media_source=MediaSource(history[0]),
                media_id=str(history[1]),
            )
            if info:
                return info, f"整理/下载记录 {history[0]}:{history[1]}"
        except Exception as err:
            logger.warning(f"BDMV Remux：按记录身份识别失败 {err}")
    meta = MetaInfoPath(Path(item.movie_dir))
    if getattr(item, "from_image", False):
        # 电影目录名不含片名（如直接放在媒体库根或按年份命名）时，用镜像文件名补充识别
        try:
            image_name = Path(str(getattr(item, "image_path", "") or "")).stem
        except (TypeError, ValueError):
            image_name = ""
        if image_name:
            meta = MetaInfoPath(Path(f"{Path(item.movie_dir).name} {image_name}"))
    try:
        info = chain.recognize_media(meta=meta, mtype=MediaType.MOVIE)
    except Exception as err:
        logger.warning(f"BDMV Remux：按目录名识别失败 {err}")
        return None, None
    return info, "目录名识别" if info else None


def _history_identity(item: Any) -> Optional[Tuple[str, str]]:
    """
    从整理历史中查找该电影的媒体身份。

    :param item: 原盘任务
    :return: (数据源, 原生 ID)；未找到时返回 None
    """
    try:
        from app.db.oper.transferhistory import TransferHistoryOper

        records = TransferHistoryOper().get_by_path(str(item.disc_dir))
    except Exception as err:
        logger.debug(f"BDMV Remux：查询整理历史失败 {err}")
        return None
    for record in records or []:
        source = getattr(record, "media_source", None)
        media_id = getattr(record, "media_id", None)
        if source and media_id:
            return str(getattr(source, "value", source)), str(media_id)
    return None


def render_target(mediainfo: Any, movie_dir: Path, source_name: str) -> Optional[Path]:
    """
    按系统重命名格式渲染 MKV 的目标路径。

    :param mediainfo: 已识别的媒体信息
    :param movie_dir: 当前电影目录（作为模板根目录）
    :param source_name: 源文件名（不含后缀）
    :return: 目标路径；渲染失败时返回 None
    """
    try:
        from app.application.directory import DirectoryHelper
        from app.domain.meta.metainfo import MetaInfo
        from app.modules.filemanager.transhandler import TransHandler

        meta = MetaInfo(source_name)
        meta.type = getattr(mediainfo, "type", None)
        naming = TransHandler.get_naming_dict(meta=meta, mediainfo=mediainfo, file_ext=".mkv")
        template = _system_rename_format()
        target = TransHandler.get_rename_path(
            template_string=template,
            rename_dict=naming,
            path=movie_dir,
            source_path=str(movie_dir / f"{source_name}.mkv"),
        )
        root = DirectoryHelper.get_media_root_path(template, rename_path=target)
        if root is None:
            logger.warning(f"BDMV Remux：重命名格式无法推导媒体根目录：{template}")
            return None
        if not _within(root, movie_dir):
            logger.info(f"BDMV Remux：重命名目标 {root} 不在原电影目录内，保留原目录命名")
            return movie_dir / f"{source_name}.mkv"
        return target
    except Exception as err:
        logger.warning(f"BDMV Remux：渲染重命名路径失败 {err}")
        return None


def _within(child: Path, parent: Path) -> bool:
    """
    判断路径是否位于父目录内。

    :param child: 子路径
    :param parent: 父路径
    :return: 是否位于父目录内
    """
    try:
        return child == parent or child.is_relative_to(parent)
    except (OSError, ValueError):
        return False


def move_into_place(temp_file: Path, target: Path, movie_dir: Path) -> Path:
    """
    把转封装完成的 MKV 放到目标路径。

    目标目录与电影目录不同时移动文件，并留下原目录中的 NFO 与图片副件。

    :param temp_file: 已完成转封装的 MKV（位于电影目录内）
    :param target: 目标路径
    :param movie_dir: 原电影目录
    :return: 最终文件路径
    """
    if target == temp_file:
        return temp_file
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.parent != movie_dir:
        for pattern in SIDECAR_PATTERNS:
            for sidecar in movie_dir.glob(pattern):
                if sidecar.is_file():
                    try:
                        shutil.copy2(sidecar, target.parent / sidecar.name)
                    except OSError as err:
                        logger.debug(f"BDMV Remux：复制附件 {sidecar} 失败 {err}")
    if target.exists():
        target.unlink(missing_ok=True)
    shutil.move(str(temp_file), str(target))
    return target


def identify_for_scrape(item: Any) -> Tuple[Any, Optional[str]]:
    """
    识别用于刮削的媒体信息，并按“跟随 TMDB”设置回填标题。

    :param item: 原盘任务
    :return: (MediaInfo 或 None, 识别来源)
    """
    mediainfo, origin = recognize_media(item)
    if not mediainfo:
        return None, origin
    if not _follow_scrape_source():
        try:
            from app.db.oper.transferhistory import TransferHistoryOper

            records = TransferHistoryOper().get_by_media_identity(
                media_source=getattr(mediainfo, "media_source", None),
                media_id=getattr(mediainfo, "media_id", None),
                mtype=getattr(getattr(mediainfo, "type", None), "value", "电影"),
            )
            if records:
                mediainfo.title = getattr(records[0], "title", None) or mediainfo.title
        except Exception as err:
            logger.debug(f"BDMV Remux：回填整理记录标题失败 {err}")
    return mediainfo, origin


def scrape(path: Path, mediainfo: Any, is_file: bool) -> Tuple[bool, str]:
    """
    使用宿主刮削链刮削文件或目录。

    :param path: 待刮削路径
    :param mediainfo: 媒体信息
    :param is_file: 是否为单个文件
    :return: (是否成功, 说明)
    """
    try:
        from app.chain.scraping import ScrapingChain
        from app.schemas import FileItem
    except Exception as err:
        return False, f"刮削链不可用：{err}"
    item = FileItem(
        storage="local",
        type="file" if is_file else "dir",
        path=str(path) + ("/" if not is_file else ""),
        name=path.name,
        basename=path.stem if is_file else path.name,
        extension=path.suffix[1:] if is_file and path.suffix else None,
        modify_time=path.stat().st_mtime if path.exists() else None,
    )
    try:
        chain = ScrapingChain()
        try:
            chain.obtain_images(mediainfo)
        except Exception as err:
            logger.debug(f"BDMV Remux：获取图片失败 {err}")
        success, message = chain.scrape_metadata(
            fileitem=item,
            mediainfo=mediainfo,
            overwrite=False,
        )
        return bool(success), str(message or "")
    except Exception as err:
        logger.warning(f"BDMV Remux：刮削 {path} 失败 {err}")
        return False, str(err)


def existing_video(movie_dir: Path, exclude: Optional[Path] = None) -> Optional[Path]:
    """
    查找电影目录中是否已有成品视频。

    :param movie_dir: 电影目录
    :param exclude: 需要排除的文件
    :return: 视频文件或 None
    """
    try:
        children = sorted(movie_dir.iterdir())
    except OSError:
        return None
    for child in children:
        if not child.is_file() or child.suffix.casefold() not in VIDEO_EXTENSIONS:
            continue
        if exclude and child == exclude:
            continue
        return child
    return None


def describe_mediainfo(mediainfo: Any) -> str:
    """
    生成媒体信息的简短描述。

    :param mediainfo: 媒体信息
    :return: 描述文本
    """
    if not mediainfo:
        return ""
    try:
        data: Dict[str, Any] = {
            "title": getattr(mediainfo, "title", ""),
            "year": getattr(mediainfo, "year", ""),
            "source": str(getattr(mediainfo, "media_source", "")),
            "id": str(getattr(mediainfo, "media_id", "")),
        }
        return json.dumps(data, ensure_ascii=False)
    except Exception:
        return ""
