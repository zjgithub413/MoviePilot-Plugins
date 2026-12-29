"""
原盘预览：列出候选播放列表，以及选中播放列表的音轨与字幕。

用于在整理前确认“这条播放列表是不是正片、音轨和字幕是否齐全”，
避免只能等到转封装完成才发现选错版本或漏掉中文字幕轨。
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from app.sdk.logging import logger

from .playlist import (
    PlaylistInfo,
    measure_duration,
    fallback_playlist_from_stream,
    identify_playlist,
    ordered_playlists,
    parse_playlist,
    source_fingerprint,
)
from .dolbyvision import detect_dual_layer, mkvmerge_available
from .remuxer import Remuxer, ensure_ffmpeg
from .scanner import bdmv_dir, sub_dir
from .dvd import is_dvd_video, scan_titles as scan_dvd_titles


def _codec_text(codec: str) -> str:
    """
    把 ffmpeg 编码名转为更易读的名称。

    :param codec: 编码名
    :return: 展示文本
    """
    mapping = {
        "hdmv_pgs_subtitle": "PGS 图形字幕",
        "dvd_subtitle": "VobSub 图形字幕",
        "dvdsub": "VobSub 图形字幕",
        "subrip": "SRT 文本字幕",
        "ass": "ASS 文本字幕",
        "ssa": "SSA 文本字幕",
        "mov_text": "MP4 文本字幕",
        "dts": "DTS",
        "ac3": "AC3",
        "eac3": "E-AC3",
        "truehd": "TrueHD",
        "mlp": "MLP",
        "aac": "AAC",
        "flac": "FLAC",
        "mp3": "MP3",
        "lpcm": "LPCM",
        "pcm_bluray": "LPCM",
        "hevc": "HEVC",
        "h264": "H.264",
        "mpeg2video": "MPEG-2",
        "vc1": "VC-1",
    }
    return mapping.get(codec, codec.upper() if codec else "未知")


def _language_text(code: str) -> str:
    """
    把三位语言代码转为中文名称。

    :param code: 语言代码，如 chi/eng
    :return: 展示文本
    """
    mapping = {
        "chi": "中文",
        "zho": "中文",
        "cmn": "国语",
        "yue": "粤语",
        "eng": "英语",
        "jpn": "日语",
        "kor": "韩语",
        "fra": "法语",
        "fre": "法语",
        "ger": "德语",
        "deu": "德语",
        "spa": "西班牙语",
        "ita": "意大利语",
        "rus": "俄语",
        "por": "葡萄牙语",
        "tha": "泰语",
        "may": "马来语",
        "msa": "马来语",
        "ind": "印尼语",
        "vie": "越南语",
        "ara": "阿拉伯语",
        "hin": "印地语",
        "tam": "泰米尔语",
        "tel": "泰卢固语",
        "nld": "荷兰语",
        "dut": "荷兰语",
        "swe": "瑞典语",
        "nor": "挪威语",
        "dan": "丹麦语",
        "fin": "芬兰语",
        "pol": "波兰语",
        "ces": "捷克语",
        "cze": "捷克语",
        "hun": "匈牙利语",
        "ell": "希腊语",
        "gre": "希腊语",
        "tur": "土耳其语",
        "heb": "希伯来语",
        "ukr": "乌克兰语",
        "ron": "罗马尼亚语",
        "rum": "罗马尼亚语",
        "cat": "加泰罗尼亚语",
        "lat": "拉丁语",
        "fil": "菲律宾语",
        "tgl": "他加禄语",
        "zxx": "无语言",
        "und": "未标注",
    }
    text = (code or "").lower()
    if not text:
        return "未标注"
    if text in mapping:
        return mapping[text]
    # 两位 ISO 639-1 代码（mkvmerge 偶尔返回，如 zh/ja）
    two = {
        "zh": "中文", "ja": "日语", "ko": "韩语", "en": "英语", "fr": "法语", "de": "德语",
        "es": "西班牙语", "it": "意大利语", "ru": "俄语", "pt": "葡萄牙语", "th": "泰语",
    }
    return two.get(text, text)


def _track_rows(tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    把探测得到的轨道记录整理为展示行。

    :param tracks: 轨道记录（来自 Remuxer.preview）
    :return: 展示行
    """
    rows: List[Dict[str, Any]] = []
    for track in tracks:
        # 优先使用 mkvmerge 读到的声明语言，ffmpeg 读不到时能补上“未标注”
        raw_language = track.get("disc_language") or track.get("language") or ""
        language = _language_text(raw_language)
        title = track.get("title") or ""
        codec = _codec_text(track.get("codec") or "")
        label = f"第 {track['index']} 条 · {codec}"
        if track.get("channels"):
            label += f" · {track['channels']}"
        if language and language != "未标注":
            label += f" · {language}"
        if title:
            label += f" · {title}"
        rows.append({
            "index": track["index"],
            "label": label,
            "language": language,
            "language_known": bool(raw_language),
            "language_source": track.get("language_source") or "",
            "title": title,
            "codec": _codec_text(track.get("codec") or ""),
            "channels": track.get("channels") or "",
            "keep": bool(track.get("keep", True)),
        })
    return rows


def _playlist_row(info: PlaylistInfo, main: Optional[PlaylistInfo], index: int) -> Dict[str, Any]:
    """
    构造单个播放列表的展示行。

    :param info: 播放列表解析结果
    :param main: 自动选中的主播放列表
    :param index: 顺序号（1 起）
    :return: 展示行
    """
    minutes = int(info.feature_duration // 60)
    seconds = int(info.feature_duration % 60)
    clips = [source.path.name for source in info.sources]
    return {
        "index": index,
        "name": info.path.name,
        "path": str(info.path),
        "duration": f"{minutes} 分 {seconds:02d} 秒",
        "duration_seconds": round(info.feature_duration, 1),
        "clips": clips,
        "clip_count": len(clips),
        # 片段指纹：相同指纹表示播放内容完全一致（不同菜单入口）
        "fingerprint": source_fingerprint(info.sources),
        "mark_count": info.mark_count,
        "selected": bool(main is not None and info.path == main.path),
        "error": info.error or "",
    }


def _apply_declared_languages(
    tracks: Dict[str, List[Dict[str, Any]]],
    disc_tracks: List[Dict[str, Any]],
) -> str:
    """
    用 mkvmerge 读取的声明语言/名称补全 ffmpeg 探测结果。

    ffmpeg 读蓝光 m2ts 时通常拿不到语言标签（预览会显示“未标注”），
    mkvmerge 能解码 TS 节目描述给出 eng/chi 等代码。两条链路对“第几条”的
    计数方式一致（视频、音频、字幕各自计数，跳过附件与数据流），因此按类型
    顺序一一对应；数量不一致时不强行对齐，避免写错语言。

    :param tracks: build_preview 的 {audio, subtitle, video} 结果，原地修改
    :param disc_tracks: mkvmerge -J 得到的轨道列表
    :return: 语言来源说明（如“语言来自 mkvmerge”）；未使用时返回空字符串
    """
    if not disc_tracks:
        return ""
    pairs = {"video": "video", "audio": "audio", "subtitle": "subtitles"}
    applied = 0
    for kind, mkv_type in pairs.items():
        rows = tracks.get(kind) or []
        declared = [item for item in disc_tracks if item.get("type") == mkv_type]
        if not rows or len(declared) != len(rows):
            continue
        for row, source in zip(rows, declared):
            language = str(source.get("language") or "").strip()
            name = str(source.get("name") or "").strip()
            if language and language.casefold() not in {"und", ""}:
                row["disc_language"] = language
                applied += 1
            if name and not row.get("title"):
                row["disc_title"] = name
    return "语言来自原盘节目描述" if applied else ""


def build_dvd_preview(disc_dir: Path, output_name: str) -> Dict[str, Any]:
    """
    生成 DVD 视频原盘的预览：标题列表、分卷数量、时长与音轨。

    DVD 的正片由多个 VOB 分卷拼成，页面只需要展示“有哪几个标题、选哪个”，
    具体拼接在整理时完成。

    :param disc_dir: DVD 目录（含 VIDEO_TS 的挂载点）
    :param output_name: 展示用电影名
    :return: 预览数据
    """
    payload: Dict[str, Any] = {
        "disc_dir": str(disc_dir),
        "title": output_name,
        "format": "dvd",
        "playlists": [],
        "selected_playlist": "",
        "audio": [],
        "subtitle": [],
        "video": [],
        "warning": "",
        "dolby_vision": {"dual_layer": False, "label": "", "detail": "", "engine": ""},
    }
    titles = scan_dvd_titles(disc_dir)
    if not titles:
        payload["warning"] = "没有找到可用的 DVD 标题"
        return payload
    main = titles[0]
    payload["playlists"] = [
        {
            "index": index,
            "name": title.name,
            "path": title.name,
            "duration": title.duration_text(),
            "duration_seconds": round(title.seconds, 1),
            "clips": [f"共 {title.part_count} 段分卷"],
            "clip_count": title.part_count,
            "fingerprint": title.name,
            "mark_count": 0,
            "selected": title.name == main.name,
            "error": "",
        }
        for index, title in enumerate(titles, start=1)
    ]
    payload["selected_playlist"] = main.name
    payload["video"] = [{
        "index": 1, "label": f"MPEG-2 {main.resolution}".strip(), "language": "",
        "language_known": False, "title": "", "codec": "MPEG-2", "channels": "", "keep": True,
    }]
    part = main.parts[0] if main.parts else None
    if part and part.audio_text:
        payload["audio"] = [{
            "index": 1, "label": f"第 1 条 · {part.audio_text}", "language": "未标注",
            "language_known": False, "title": "", "codec": part.audio_text.split(" ")[0],
            "channels": "", "keep": True,
        }]
    count = main.subtitle_count
    if count:
        payload["subtitle"] = [
            {
                "index": index, "label": f"第 {index} 条 · DVD 图形字幕", "language": "未标注",
                "language_known": False, "title": "", "codec": "VobSub", "channels": "", "keep": True,
            }
            for index in range(1, count + 1)
        ]
    else:
        payload["warning"] = "该 DVD 标题没有字幕轨"
    payload["dvd_note"] = (
        f"DVD 原盘：正片 {main.name} 由 {main.part_count} 个分卷拼成，"
        f"共 {main.duration_text()}；视频 MPEG-2 会重新编码为 MPEG-2（-q:v 2，画质接近无损），"
        "音轨与图形字幕直接复制"
    )
    return payload


def _with_groups(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    按片段指纹分组，标记同源播放列表。

    同一张原盘常有多条指向同一段视频的播放列表（不同菜单入口），时长与内容一致；
    分组后页面可提示“与 xxx 内容相同，任选其一即可”。

    :param rows: 播放列表展示行
    :return: 补充了 group_size / same_as 的行
    """
    groups: Dict[str, List[str]] = {}
    for row in rows:
        key = row.get("fingerprint") or row.get("name") or ""
        groups.setdefault(key, []).append(str(row.get("name") or ""))
    for row in rows:
        key = row.get("fingerprint") or row.get("name") or ""
        members = groups.get(key, [])
        row["group_size"] = len(members)
        row["same_as"] = [name for name in members if name != row.get("name")]
    return rows


def build_preview(
    disc_dir: Path,
    output_name: str,
    subtitle_track: int = 0,
    keep_disc_subtitles: bool = True,
    audio_tracks: Optional[List[int]] = None,
    playlist_name: str = "",
    ffmpeg: str = "ffmpeg",
    max_playlists: int = 30,
    disc_root: Optional[Path] = None,
    budget_seconds: float = 30.0,
) -> Dict[str, Any]:
    """
    生成原盘预览数据。

    :param disc_dir: 原盘目录（包含 BDMV）
    :param output_name: 展示用电影名
    :param subtitle_track: 保留第几条字幕轨；0 表示全部
    :param keep_disc_subtitles: 是否保留原盘字幕
    :param audio_tracks: 保留第几条音轨；None 表示全部
    :param playlist_name: 指定播放列表文件名；为空时自动选正片
    :param ffmpeg: ffmpeg 可执行文件
    :param max_playlists: 最多列出的候选播放列表数
    :param disc_root: 镜像挂载点内的 BDMV 所在目录；为空时使用 disc_dir
    :param budget_seconds: 识别候选播放列表的时间预算（秒）；超出就带着已识别的结果返回，
        避免像 289 条 mpls 的多段原盘那样把同步预览接口拖到网关超时（504）
    :return: 预览数据
    """
    # DVD 视频（VIDEO_TS）：列出标题与分卷，不解析 mpls
    dvd_base = Path(disc_root) if disc_root else disc_dir
    if is_dvd_video(dvd_base):
        return build_dvd_preview(dvd_base, output_name)
    # 镜像挂载出的目录名可能是小写，统一按实际存在的 BDMV 目录读取
    base = Path(disc_root) if disc_root else disc_dir
    sector = bdmv_dir(base) or (base / "BDMV")
    stream_dir = sub_dir(sector, "STREAM")
    playlist_dir = sub_dir(sector, "PLAYLIST")
    files = [str(path) for path in sorted(playlist_dir.glob("*.mpls"))]
    ordered = ordered_playlists(files)
    parsed: List[PlaylistInfo] = []
    errors: List[str] = []
    # 识别候选播放列表有时间预算：大原盘（289 条 mpls）逐条 mkvmerge 识别要几分钟，
    # 同步预览接口会被网关掐断（504）。超出预算就带着已识别的结果返回。
    import time as _time

    deadline = _time.time() + budget_seconds if budget_seconds and budget_seconds > 0 else 0
    skipped = 0
    for text in ordered:
        if deadline and _time.time() > deadline:
            skipped = max(0, len(ordered) - len(parsed) - len(errors))
            break
        # 与自动整理一致：优先用 mkvmerge 识别（结构错位的 mpls 只能读到第一项），
        # 再用片段真实时长回填，避免预览把 91 秒的短片显示成“正片”
        info = identify_playlist(Path(text)) or parse_playlist(Path(text), stream_dir)
        if not info.probed_duration:
            info.probed_duration = measure_duration(info.sources)
        if info.sources:
            parsed.append(info)
        elif info.error:
            errors.append(info.error)
    parsed.sort(key=lambda item: item.feature_duration, reverse=True)
    main = max(parsed, key=lambda item: item.feature_duration) if parsed else None
    if any(item.path.name.casefold() == "movie.mpls" for item in parsed):
        main = max(
            (item for item in parsed if item.path.name.casefold() == "movie.mpls"),
            key=lambda item: item.feature_duration,
        )

    chosen = main
    if playlist_name:
        for item in parsed:
            if item.path.name.casefold() == playlist_name.casefold():
                chosen = item
                break

    payload: Dict[str, Any] = {
        "disc_dir": str(disc_dir),
        "title": output_name,
        "playlists": _with_groups([
            _playlist_row(item, main, index)
            for index, item in enumerate(parsed[:max_playlists], start=1)
        ]),
        "selected_playlist": chosen.path.name if chosen else "",
        "audio": [],
        "subtitle": [],
        "video": [],
        "warning": "",
        "dolby_vision": {"dual_layer": False, "label": "", "detail": "", "engine": ""},
    }
    if skipped:
        payload["warning"] = (
            f"播放列表太多，识别超出 {int(budget_seconds)} 秒预算，还有 {skipped} 条没识别；"
            "列表可能不全，可切换播放列表后再看（已识别的结果已按正片程度排序）"
        )
    if not parsed:
        # 导航数据不可用（镜像内 mpls 记录与片段不匹配时很常见）：
        # 回退为 STREAM 中体积最大的片段，预览与整理使用同一逻辑
        payload["warning"] = "播放列表不可用，已回退为直接取正片片段"
        fallback = fallback_playlist_from_stream(stream_dir)
        if fallback is None:
            payload["warning"] = "没有解析出可用播放列表"
            return payload
        parsed = [fallback]
        chosen = fallback
        payload["playlists"] = _with_groups([_playlist_row(fallback, fallback, 1)])
        payload["selected_playlist"] = fallback.path.name
    if not chosen or not chosen.sources:
        payload["warning"] = "选中的播放列表没有可用片段"
        return payload

    # 双层杜比视界检测：决定整理时走 mkvmerge 还是 ffmpeg
    dv_info = detect_dual_layer(chosen.sources[0].path)
    payload["dolby_vision"] = {
        "dual_layer": dv_info.dual_layer,
        "label": "",
        "detail": dv_info.detail,
        "engine": "mkvmerge" if dv_info.dual_layer else "ffmpeg",
        "mkvmerge_available": mkvmerge_available(),
        "base_size": dv_info.base_size,
        "enhancement_size": dv_info.enhancement_size,
    }
    if dv_info.dual_layer and not mkvmerge_available():
        payload["warning"] = "检测到双层杜比视界，但未安装 mkvmerge，整理会丢失杜比视界"

    try:
        remuxer = Remuxer(ensure_ffmpeg(ffmpeg))
        tracks = remuxer.preview(
            chosen.sources[0].path,
            subtitle_track=subtitle_track,
            keep_disc_subtitles=keep_disc_subtitles,
            audio_tracks=audio_tracks,
        )
    except Exception as err:  # noqa: BLE001
        logger.warning(f"BDMV Remux：预览轨道失败 {err}")
        payload["warning"] = f"读取轨道信息失败：{err}"
        return payload
    # 先整理 ffmpeg 结果（含保留策略），再用 mkvmerge 的声明语言补全
    rows = {
        "video": _track_rows(tracks["video"]),
        "audio": _track_rows(tracks["audio"]),
        "subtitle": _track_rows(tracks["subtitle"]),
    }
    language_source = ""
    if mkvmerge_available():
        try:
            from .dolbyvision import probe_languages

            probe_target = chosen.sources[0].path
            playlist_file = chosen.path if chosen.path.suffix.casefold() == ".mpls" else None
            disc_tracks = probe_languages(playlist_file) if playlist_file else []
            if not disc_tracks:
                disc_tracks = probe_languages(probe_target)
            language_source = _apply_declared_languages(rows, disc_tracks)
        except Exception as err:  # noqa: BLE001
            logger.debug(f"BDMV Remux：读取声明语言失败 {err}")
    if language_source:
        # 语言补全后重新生成展示文本
        rows = {kind: _track_rows(items) for kind, items in rows.items()}
        payload["language_source"] = language_source
    payload["audio"] = rows["audio"]
    payload["subtitle"] = rows["subtitle"]
    payload["video"] = rows["video"]
    if not payload["subtitle"]:
        payload["warning"] = "该片段没有字幕轨，可考虑使用外挂字幕"
    elif all(not row.get("language_known") for row in payload["subtitle"]):
        payload["warning"] = "原盘字幕未标注语言，无法自动判断哪条是中文；可先选“全部字幕”，播放器里再挑。"
    return payload
