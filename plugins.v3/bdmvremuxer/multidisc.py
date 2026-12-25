"""
多碟原盘识别：把“Disc N/碟名/BDMV”这类结构当成同一部影片的多个碟，并判断碟间关系。

背景（实测）：
    超かぐや姫 特装限定版的下载目录结构是
        [BDMV][...][Cosmic Princess Kaguya][特装限定版]/
            Disc 1/COSMIC_PRINCESS_KAGUYA/{BDMV, CERTIFICATE}
            Disc 2/COSMIC_PRINCESS_KAGUYA/{BDMV, CERTIFICATE}
            Disc 3/…特典CD/*.flac
    MoviePilot 把每个“含 BDMV 的目录”各自当成一个整理对象，目标目录名又只由重命名模板渲染，
    两碟因此渲染成同一个目录名而互相覆盖（Disc 2 先入库、Disc 1 后入库，最终只剩 Disc 1）。

本模块只负责“识别与判定”，不直接操作文件：
    1. 判定某个原盘目录是否位于碟目录下，取得碟号与套装根目录；
    2. 列出同一套装内其余碟；
    3. 判断多碟关系：上下部分（可合并）或不同剪辑（需分别入库）。
"""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

# 碟目录名：Disc 1 / DISC_2 / disc-3 / ディスク1 / CD1 / BD1
_DISC_DIR_PATTERN = re.compile(
    r"^(?:disc|disk|ディスク|cd|bd)[\s._\-]*(\d{1,2})$", re.IGNORECASE
)
# 判定“上下部分”时允许的最大时长差（秒）：上下部分两碟时长接近，差值通常只有几分钟
_PART_MAX_DIFF_RATIO = 0.15
# 采样指纹的帧尺寸（越小越快，16x16 足够区分画面）
_FRAME_SIZE = 16
# 判断“开头是否一致”的采样窗口（秒）：同一部的不同剪辑通常在大约 20 分钟内保持相同的开场
_HEAD_WINDOW_SECONDS = 20 * 60


@dataclass
class DiscInfo:
    """一个碟（含 BDMV 的目录）的基本信息。"""

    # 含 BDMV 的目录
    disc_dir: Path
    # 碟号；无法解析时为 0
    disc_number: int = 0
    # 碟目录名（如 "Disc 1"）；原盘直接在套装根目录下时为空
    disc_label: str = ""
    # 套装根目录（多个碟共同的父目录）
    set_root: Optional[Path] = None
    # BDMV 目录
    bdmv_dir: Optional[Path] = None
    # 正片播放列表文件名
    playlist: str = ""
    # 正片时长（秒）
    duration: float = 0.0
    # 正片所用片段
    clips: List[Path] = field(default_factory=list)

    @property
    def is_multidisc(self) -> bool:
        """是否位于多碟套装内（碟号 > 0）。"""
        return self.disc_number > 0


@dataclass
class DiscSetInfo:
    """同一套装内的多个碟。"""

    root: Path
    discs: List[DiscInfo] = field(default_factory=list)
    # 关系：parts=上下部分（应合并）；editions=不同剪辑（应分别入库）；unknown=无法判定
    relation: str = "unknown"
    # 关系判定说明
    detail: str = ""


def disc_of(disc_dir: Path) -> Optional[DiscInfo]:
    """
    解析原盘目录是否位于碟目录下。

    仅当“含 BDMV 的目录”的父目录名形如 Disc 1 时才认为是多碟结构；
    普通原盘（xxx/BDMV）返回 None，保持原有行为。

    :param disc_dir: 含 BDMV 的目录
    :return: 碟信息（未填充时长）；不是多碟结构时返回 None
    """
    parent = disc_dir.parent
    match = _DISC_DIR_PATTERN.match(parent.name.strip())
    if not match:
        return None
    return DiscInfo(
        disc_dir=disc_dir,
        disc_number=int(match.group(1)),
        disc_label=parent.name,
        set_root=parent.parent,
        bdmv_dir=_bdmv_dir(disc_dir),
    )


def _bdmv_dir(disc_dir: Path) -> Optional[Path]:
    """
    返回目录下的 BDMV 目录（大小写不敏感）。

    :param disc_dir: 含 BDMV 的目录
    :return: BDMV 路径；不存在时返回 None
    """
    try:
        for child in disc_dir.iterdir():
            if child.is_dir() and child.name.casefold() == "bdmv":
                return child
    except OSError:
        return None
    return None


def sibling_discs(info: DiscInfo) -> List[DiscInfo]:
    """
    列出同一套装内的其它碟。

    :param info: 当前碟信息
    :return: 同套装的碟列表（含自身），按碟号排列
    """
    if not info.set_root or not info.set_root.is_dir():
        return [info]
    discs: List[DiscInfo] = []
    try:
        children = sorted(info.set_root.iterdir())
    except OSError:
        return [info]
    for child in children:
        if not child.is_dir():
            continue
        match = _DISC_DIR_PATTERN.match(child.name.strip())
        if not match:
            continue
        # 碟目录内可能还套一层（如 COSMIC_PRINCESS_KAGUYA），取其中含 BDMV 的目录
        inner = _find_disc_content(child)
        if inner is None:
            continue
        bdmv = _bdmv_dir(inner)
        if bdmv is None:
            continue
        discs.append(DiscInfo(
            disc_dir=inner,
            disc_number=int(match.group(1)),
            disc_label=child.name,
            set_root=info.set_root,
            bdmv_dir=bdmv,
        ))
    if not any(disc.disc_dir == info.disc_dir for disc in discs):
        discs.append(info)
    return sorted(discs, key=lambda item: item.disc_number)


def _find_disc_content(disc_root: Path) -> Optional[Path]:
    """
    在碟目录内找到真正含 BDMV 的目录。

    :param disc_root: 碟目录（如 Disc 1）
    :return: 含 BDMV 的目录；没有时返回 None
    """
    if _bdmv_dir(disc_root):
        return disc_root
    try:
        for child in sorted(disc_root.iterdir()):
            if child.is_dir() and _bdmv_dir(child):
                return child
    except OSError:
        return None
    return None


# 特典碟目录名特征（分大小写无关匹配）
_BONUS_TOKENS = ("bonus", "extra", "special", "特典", "映像特典", "おまけ", "bonusdisc")
# 分类根目录名特征：这些目录下是互不相关的多部影片，不能当作多碟套装
_CATEGORY_TOKENS = ("电影", "动画", "纪录片", "剧集", "音乐视频", "download", "downloads", "media")
# 特典碟素材体积占主碟的最大比例：低于该值才算特典
_BONUS_MAX_RATIO = 0.75


def is_main_disc(disc_dir: Path) -> Optional[bool]:
    """
    判断含 BDMV 的目录是否为“套装里的主碟”。

    同一父目录下有多个含 BDMV 的子目录时（双碟/多碟套装，子目录名可能是
    KUROKAMINOOTOME / KUROKAMINOOTOME_BONUS 这类非标准命名），MoviePilot 会把它们
    都整理到同一个电影目录，先整理的会被后整理的覆盖（实测《春宵苦短，少女前进吧！》
    主碟 33G 被 20G 的特典碟覆盖，最终封装成 50 分钟的短片）。

    判定顺序：
      1. 名字带 bonus/extra/特典 等字样的判为特典碟；
      2. 其余碟按“正片时长最长的播放列表”比较，明显更长的判为主碟；
      3. 时长接近时才比素材体积。

    :param disc_dir: 含 BDMV 的目录
    :return: 主碟返回 True、特典碟返回 False；不在多碟套装内返回 None
    """
    bdmv = _bdmv_dir(disc_dir)
    if bdmv is None:
        return None
    set_root = disc_dir.parent
    # 下载目录/媒体库的分类目录（如“电影”“动画电影”）下会有大量互不相关的原盘，
    # 不能把它们当成同一个多碟套装，否则会误判主碟。
    if _is_category_root(set_root):
        return None
    try:
        children = [child for child in set_root.iterdir() if child.is_dir()]
    except OSError:
        return None
    disc_entries: List[Tuple[Path, Path]] = []
    for child in children:
        inner = _find_disc_content(child)
        if inner is not None and _bdmv_dir(inner) is not None:
            disc_entries.append((child, inner))
    if len(disc_entries) < 2:
        return None  # 单碟套装，无需判断

    # 1. 名字特征
    name_flag = _bonus_by_name(disc_dir)
    if name_flag is not None:
        return not name_flag

    # 2. 正片时长 / 素材体积
    stats: List[Tuple[Path, float, int, bool]] = []
    for label_dir, inner in disc_entries:
        feature_seconds, source_bytes = _feature_stats(inner)
        stats.append((inner, feature_seconds, source_bytes, _bonus_by_name(inner) is True))
    main = max(stats, key=lambda item: (item[1], item[2]))
    mine = next((item for item in stats if item[0] == disc_dir), None)
    return mine is not None and mine[0] == main[0]


def _is_category_root(folder: Path) -> bool:
    """
    判断目录是否为下载/媒体库的分类根目录（如“电影”“动画电影”“纪录片电影”）。

    这类目录下会同时存放大量互不相关的原盘，不能当作多碟套装的根目录。

    :param folder: 待判断目录
    :return: 是分类根目录返回 True
    """
    name = folder.name.casefold()
    for token in _CATEGORY_TOKENS:
        if token in name:
            return True
    return False


def _bonus_by_name(disc_dir: Path) -> Optional[bool]:
    """
    按目录名判断是否为特典碟。

    :param disc_dir: 含 BDMV 的目录
    :return: 特典碟 True、明确是主碟 False、无法判断 None
    """
    texts = [disc_dir.name, disc_dir.parent.name]
    lowered = " ".join(texts).casefold()
    if any(token in lowered for token in _BONUS_TOKENS):
        return True
    return None


def _feature_stats(disc_dir: Path) -> Tuple[float, int]:
    """
    返回碟内“最长正片”的时长与素材体积，用于比较主碟与特典碟。

    :param disc_dir: 含 BDMV 的目录
    :return: (秒数, 字节数)
    """
    try:
        from .playlist import identify_playlist, measure_duration, ordered_playlists, select_main_playlist

        bdmv = _bdmv_dir(disc_dir)
        if bdmv is None:
            return 0.0, 0
        files = [str(p) for p in sorted((bdmv / "PLAYLIST").glob("*.mpls"))]
        best, _ = select_main_playlist(ordered_playlists(files), bdmv / "STREAM")
        if best is None:
            return 0.0, 0
        return measure_duration(best.sources), best.source_bytes
    except Exception:  # noqa: BLE001 - 判定失败时按“非主碟更优”处理
        return 0.0, 0



def fill_feature(info: DiscInfo) -> DiscInfo:
    """
    补齐碟的正片播放列表、时长与片段。

    :param info: 碟信息
    :return: 同一对象（已填充）
    """
    if not info.bdmv_dir:
        return info
    try:
        from .playlist import identify_playlist, measure_duration, ordered_playlists, select_main_playlist

        playlist_dir = info.bdmv_dir / "PLAYLIST"
        stream_dir = info.bdmv_dir / "STREAM"
        files = [str(path) for path in sorted(playlist_dir.glob("*.mpls"))]
        best, _errors = select_main_playlist(ordered_playlists(files), stream_dir)
        if best is None:
            return info
        info.playlist = best.path.name
        info.clips = [source.path for source in best.sources]
        info.duration = measure_duration(best.sources) or best.feature_duration
    except Exception:  # noqa: BLE001 - 识别失败时保持原样，由调用方回退
        return info
    return info


def analyze_set(info: DiscInfo) -> DiscSetInfo:
    """
    分析当前碟所在套装，并判定碟间关系。

    判定规则（按顺序）：
        1. 只有一个碟：not-multidisc，无需特殊处理；
        2. 各碟时长差很小（≤15%）且前段画面高度一致、后段互不对应：不同剪辑（同一部片的不同版本）；
        3. 各碟时长差很小（≤15%）且不是第 2 种：上下部分不可靠，保守判为不同剪辑；
        4. 时长差明显（某一碟只占全片一小部分）：上下部分。

    :param info: 当前碟信息
    :return: 套装分析结果
    """
    result = DiscSetInfo(root=info.set_root or info.disc_dir, discs=[info])
    if not info.is_multidisc:
        result.relation = "single"
        result.detail = "不是多碟结构"
        return result
    discs = [fill_feature(disc) for disc in sibling_discs(info)]
    result.discs = discs
    video_discs = [disc for disc in discs if disc.duration > 0]
    if len(video_discs) <= 1:
        result.relation = "single"
        result.detail = "套装内只识别到一个含视频的碟"
        return result

    durations = [disc.duration for disc in video_discs]
    longest, shortest = max(durations), min(durations)
    if longest <= 0:
        result.relation = "unknown"
        result.detail = "无法读取碟时长"
        return result
    spread = (longest - shortest) / longest
    if spread <= _PART_MAX_DIFF_RATIO:
        overlap = _head_overlap(video_discs)
        if overlap >= 0.6:
            result.relation = "editions"
            result.detail = f"各碟片长接近（差 {spread:.0%}），前 {overlap:.0%} 的画面一致，判为不同剪辑"
        else:
            result.relation = "editions"
            result.detail = f"各碟片长接近（差 {spread:.0%}），画面不一致，判为不同剪辑"
        return result
    result.relation = "parts"
    result.detail = f"各碟片长差异明显（相差 {spread:.0%}），判为同一部的上下部分"
    return result


def _head_overlap(discs: List[DiscInfo], samples: int = 6) -> float:
    """
    估算各碟开头一段画面的重合比例。

    只取开头 20 分钟内的固定时间点：同一部片的不同剪辑通常在片头（厂标、开场）完全一致，
    之后才分岐；若把采样平均到全片，会把共同片头稀释掉而误判成“画面不一致”。

    :param discs: 含视频的碟
    :param samples: 采样点数
    :return: 0~1 的重合比例；无法比对时返回 0
    """
    base = discs[0]
    if not base.clips or not base.duration:
        return 0.0
    ratios: List[float] = []
    for other in discs[1:]:
        if not other.clips or not other.duration:
            continue
        hits = 0
        checked = 0
        # 取开头 20 分钟内的采样点（不足 20 分钟时按实际片长）
        window = min(_HEAD_WINDOW_SECONDS, base.duration, other.duration)
        for index in range(samples):
            sec = int(window * (index + 1) / (samples + 1))
            left = _frame_signature(base.clips[0], sec)
            right = _frame_signature(other.clips[0], sec)
            if left is None or right is None:
                continue
            checked += 1
            if _frame_diff(left, right) < 6:
                hits += 1
        if checked:
            ratios.append(hits / checked)
    return max(ratios) if ratios else 0.0


def _frame_signature(path: Path, sec: int) -> Optional[bytes]:
    """
    抽取指定秒的灰度缩略帧。

    :param path: 视频/片段文件
    :param sec: 秒数
    :return: 16x16 灰度字节；失败返回 None
    """
    import shutil

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-nostdin", "-ss", str(sec), "-i", str(path),
             "-frames:v", "1", "-vf", f"scale={_FRAME_SIZE}:{_FRAME_SIZE},format=gray",
             "-f", "rawvideo", "-"],
            capture_output=True, timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    data = result.stdout[: _FRAME_SIZE * _FRAME_SIZE]
    return data if len(data) == _FRAME_SIZE * _FRAME_SIZE else None


def _frame_diff(left: bytes, right: bytes) -> float:
    """
    两帧的平均绝对差。

    :param left: 帧一
    :param right: 帧二
    :return: 0~255 的平均差
    """
    return sum(abs(a - b) for a, b in zip(left, right)) / len(left)


def disc_suffix(info: DiscInfo) -> str:
    """
    生成用于目录/文件名的碟标识。

    :param info: 碟信息
    :return: 如 "Disc 1"；非多碟时返回空串
    """
    if not info.is_multidisc:
        return ""
    return info.disc_label or f"Disc {info.disc_number}"


def disc_folder_name(info: DiscInfo) -> str:
    """
    返回多碟入库时使用的碟目录名。

    用户要求“碟不改名、一比一链接、只有外层文件夹按电影名”，因此这里沿用原碟目录名
    （如 Disc 1）；原盘直接放在套装根目录、没有碟目录时退回 Disc N。

    :param info: 碟信息
    :return: 碟目录名；非多碟时返回空串
    """
    if not info.is_multidisc:
        return ""
    return info.disc_label or f"Disc {info.disc_number}"


def group_key(discs: Dict[int, DiscInfo]) -> str:
    """
    生成套装标识，用于判断两次整理是否属于同一套装。

    :param discs: 碟号到碟信息的映射
    :return: 套装根目录的字符串形式
    """
    for info in discs.values():
        if info.set_root:
            return str(info.set_root)
    return ""
