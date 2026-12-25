"""字幕文本处理：编码转换与繁简互转。

两个功能：
1. 自动转换字幕文件编码（UTF-8 / GBK 互转），解决乱码问题
2. 简、繁字幕互转（OpenCC 的 t2s / s2t）

两点设计取舍：
- 繁简转换内部统一先解码成 Unicode 文本再转换，不要求文件本身是 UTF-8，
  但不改变原文件的编码，只保证转换正确。
- ASS/SSA 只处理 Dialogue/Comment 行的文本字段，绝不动 [Script Info]、Style 等结构，
  否则字幕会整片失效。
"""

from __future__ import annotations

import shutil
from pathlib import Path
from threading import Event, Lock
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.log import logger

# 允许做纯文本处理的字幕格式（图形字幕如 sup/idx 不处理）
TEXT_SUBTITLE_EXTS = {
    ".ass", ".ssa", ".srt", ".vtt", ".webvtt", ".sbv", ".sub",
    ".smi", ".sami", ".ttml", ".dfxp",
}

# ASS/SSA 中需要保留结构、只改文本的行前缀
_ASS_TEXT_PREFIXES = ("dialogue:", "comment:")
# ASS/SSA 的样式定义行与脚本信息，绝不能碰
_ASS_KEEP_PREFIXES = (
    "scripttype:", "title:", "scripttype", "playresx:", "playresy:", "wrapstyle:",
    "scaledborderandshadow:", "collisions:", "timer:", "original script:", "synch point:",
    "style:", "styles:", "format:", "events:",
)


def detect_encoding(raw: bytes, *, use_chardet: bool = True) -> str:
    """
    猜测字节流的编码。

    :param raw: 原始字节
    :param use_chardet: 是否允许调用 chardet；关闭时只用内置判定（BOM + UTF-8 试解码，其余按 GBK）
    :return: 编码名
    """
    # 带 BOM 的直接判定
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass
    # chardet 被关闭时不做统计推断，直接按常见的中文 Windows 编码处理
    if not use_chardet:
        return "gbk"
    try:
        from .textlibs import load_chardet

        chardet = load_chardet()
        if chardet is None:
            return "gbk"
        guess = chardet.detect(raw[:200000])
        name = str(guess.get("encoding") or "").lower()
        confidence = float(guess.get("confidence") or 0)
        if name and confidence > 0.5:
            # GB2312/GB18030 统一按 GBK 处理，兼容性更好
            if name in {"gb2312", "gbk", "gb18030", "hz-gb-2312"}:
                return "gbk"
            return name
    except Exception:
        pass
    return "gbk"


def _looks_broken(text: str) -> bool:
    """
    文本是否像是「用错编码解出来的」乱码。

    chardet 有时会给出低置信度的 latin-1 / iso-8859-1 之类结论，
    解出来的全是 Ã¤Â¸Â­ 这种字符。这类结果对中文字幕毫无意义。

    :param text: 解码后的文本
    :return: 是否疑似乱码
    """
    if not text:
        return False
    sample = text[:20000]
    # 连续两个以上「高位拉丁字符」基本可以确定是编码误判
    latin = sum(1 for ch in sample if "\u00c0" <= ch <= "\u00ff")
    return latin / len(sample) > 0.15


def decode_subtitle_bytes(raw: bytes, *, use_chardet: bool = True) -> Tuple[str, str]:
    """
    把字幕字节解码成文本，并给出最终采用的编码。

    比单纯的 detect_encoding 多做一步校验：解码结果若明显是乱码，
    就改用 GB18030 重试（GB18030 覆盖全部中日韩字符，是中文老字幕的最稳兜底）。

    :param raw: 原始字节
    :param use_chardet: 是否允许调用 chardet
    :return: (文本, 采用的编码)
    """
    encoding = detect_encoding(raw, use_chardet=use_chardet)
    try:
        text = raw.decode(encoding, errors="replace")
    except (LookupError, UnicodeDecodeError):
        text = raw.decode("utf-8", errors="replace")
        encoding = "utf-8"
    if _looks_broken(text) and encoding not in {"utf-8", "utf-8-sig", "gbk", "gb18030"}:
        try:
            fallback = raw.decode("gb18030")
            if not _looks_broken(fallback):
                return fallback, "gbk"
        except UnicodeDecodeError:
            pass
    return text, encoding


def _convert_text(text: str, target: str, lib_dir: str = "") -> str:
    """
    繁简转换。

    依赖缺失时抛 RuntimeError，由上层转成明确提示，避免「静默不转换」让用户以为生效了。

    :param text: 原文
    :param target: s 转简体 / t 转繁体
    :param lib_dir: opencc 所在目录
    :return: 转换后文本
    """
    from .textlibs import load_opencc

    module = load_opencc(lib_dir)
    if module is None:
        raise RuntimeError(
            "未找到 opencc，繁简转换无法执行。请把 opencc 安装到 /config/tools/subtitlelib"
        )
    # 转简体优先用 tw2sp：同时做字形转换与台湾用语转大陆用语
    # （如「軟體」→「软件」、「網路」→「网络」），失败再退回纯字形转换 t2s
    candidates = ("tw2sp", "t2s") if target == "s" else ("s2t",)
    last_error = None
    for name in candidates:
        try:
            return module.OpenCC(name).convert(text)
        except Exception as err:
            last_error = err
            continue
    raise RuntimeError(f"繁简转换失败：{last_error}")


def _process_ass_text_line(line: str, target: str, lib_dir: str = "") -> str:
    """
    处理 ASS/SSA 的一行：只改 Dialogue/Comment 的文本字段。

    Dialogue 格式：Dialogue: layer,start,end,style,name,marginL,marginR,marginV,effect,text
    前 9 个逗号字段是结构，第 10 个才是文本。

    :param line: 原始行
    :param target: s / t
    :return: 处理后的行
    """
    lowered = line.strip().lower()
    if lowered.startswith(_ASS_KEEP_PREFIXES):
        return line
    if not lowered.startswith(_ASS_TEXT_PREFIXES):
        # Format 行、空行、注释块等一律不动
        return line
    parts = line.split(",", 9)
    if len(parts) < 10:
        return line
    parts[9] = _convert_text(parts[9], target, lib_dir)
    return ",".join(parts)


def _process_plain_text(text: str, target: str, lib_dir: str = "") -> str:
    """
    处理纯文本字幕（srt/vtt 等）：整体转换即可。

    :param text: 全文
    :param target: s / t
    :return: 处理后的全文
    """
    return _convert_text(text, target, lib_dir)


def convert_subtitle(path: Path, *, encoding_target: str = "", zh_target: str = "",
                     backup: bool = True, lib_dir: str = "",
                     use_chardet: bool = True) -> Dict[str, Any]:
    """
    对一条字幕做编码转换与繁简转换。

    :param path: 字幕路径
    :param encoding_target: utf-8 / gbk / 空表示不改编码
    :param zh_target: s 转简体 / t 转繁体 / 空表示不转
    :param backup: 是否备份原文件
    :param lib_dir: opencc / chardet 所在目录
    :param use_chardet: 是否用 chardet 识别源编码；关闭后退回内置判定
    :return: {"changed", "encoding_before", "encoding_after", "zh", "reason"}
    """
    result: Dict[str, Any] = {"changed": False, "encoding_before": "", "encoding_after": "", "zh": "", "reason": ""}
    if not path.is_file():
        result["reason"] = "文件不存在"
        return result
    if path.suffix.lower() not in TEXT_SUBTITLE_EXTS:
        result["reason"] = "图形字幕或非文本格式，跳过"
        return result
    if not encoding_target and not zh_target:
        return result

    try:
        raw = path.read_bytes()
    except OSError as err:
        result["reason"] = f"读取失败：{err}"
        return result

    text, source_encoding = decode_subtitle_bytes(raw, use_chardet=use_chardet)
    result["encoding_before"] = source_encoding

    original = text

    # 1) 繁简转换（在 Unicode 文本上做，与文件编码无关）
    if zh_target in {"s", "t"}:
        try:
            is_ass = path.suffix.lower() in {".ass", ".ssa"}
            if is_ass:
                text = "\n".join(
                    _process_ass_text_line(line, zh_target, lib_dir) for line in text.splitlines()
                )
            else:
                text = _process_plain_text(text, zh_target, lib_dir)
            result["zh"] = "简体" if zh_target == "s" else "繁体"
        except RuntimeError as err:
            result["reason"] = str(err)
            result["failed"] = True
            return result

    # 2) 编码转换
    target_encoding = str(encoding_target or "").strip().lower()
    if target_encoding in {"utf-8", "utf8"}:
        target_encoding = "utf-8"
    elif target_encoding in {"gbk", "gb2312", "gb18030"}:
        target_encoding = "gbk"
    else:
        target_encoding = ""

    if target_encoding:
        result["encoding_after"] = target_encoding
        if source_encoding != target_encoding or text != original:
            if text == original and source_encoding == target_encoding:
                return result
    else:
        # 只做繁简时，保持原编码写回
        target_encoding = "utf-8" if source_encoding in {"utf-8", "utf-8-sig"} else source_encoding

    if text == original and source_encoding == target_encoding:
        result["reason"] = "无需改动"
        return result

    if backup:
        try:
            backup_path = path.with_suffix(path.suffix + ".bak")
            if not backup_path.exists():
                shutil.copy2(path, backup_path)
        except OSError as err:
            logger.debug(f"字幕补齐：备份字幕失败 {path} {err}")

    try:
        data = text.encode(target_encoding, errors="ignore")
    except (LookupError, UnicodeEncodeError) as err:
        result["reason"] = f"编码写入失败：{err}"
        return result
    try:
        path.write_bytes(data)
    except OSError as err:
        result["reason"] = f"写入失败：{err}"
        return result

    result["changed"] = True
    result["reason"] = "已完成处理"
    return result


def process_subtitles(paths: list, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    按配置批量处理字幕。

    :param paths: 字幕路径列表
    :param config: 插件配置
    :return: 汇总
    """
    encoding_target = str(config.get("subtitle_encoding") or "").strip()
    zh_target = str(config.get("subtitle_zh_convert") or "").strip()
    if not encoding_target and not zh_target:
        return {"processed": 0, "changed": 0, "items": []}
    lib_dir = str(config.get("textlib_dir") or "")
    items = []
    changed = 0
    failed = 0
    for item in paths:
        outcome = convert_subtitle(Path(item), encoding_target=encoding_target,
                                   zh_target=zh_target, lib_dir=lib_dir)
        if outcome.get("changed"):
            changed += 1
        if outcome.get("failed"):
            failed += 1
        items.append({"path": str(item), **outcome})
    return {"processed": len(items), "changed": changed, "failed": failed, "items": items}


def _iter_subtitle_files(roots: Sequence[str], stop: Event) -> List[Path]:
    """
    列出扫描目录下的全部文本字幕文件。

    :param roots: 扫描根目录
    :param stop: 停止标志
    :return: 字幕文件列表
    """
    found: List[Path] = []
    for root in roots:
        base = Path(str(root))
        if not base.is_dir():
            continue
        try:
            for path in base.rglob("*"):
                if stop.is_set():
                    return found
                if path.is_file() and path.suffix.lower() in TEXT_SUBTITLE_EXTS:
                    found.append(path)
        except OSError as err:
            logger.debug(f"字幕补齐：遍历字幕目录失败 {base} {err}")
    return found


def batch_convert_encoding(roots: Sequence[str], *, encoding_target: str, lib_dir: str,
                           progress: Dict[str, Any], lock: Lock, stop: Event,
                           use_chardet: bool = True, zh_target: str = "") -> None:
    """
    存量字幕批量转码（后台线程执行）。

    结果写进 progress 字典供接口读取：total / done / changed / skipped / failed / finished。

    :param roots: 扫描根目录
    :param zh_target: s 转简体 / t 转繁体 / 空表示只处理编码
    :param encoding_target: 目标编码（utf-8 / gbk）
    :param lib_dir: chardet 所在目录
    :param progress: 进度字典（调用方持有）
    :param lock: 保护 progress 的锁
    :param stop: 停止标志
    :param use_chardet: 是否用 chardet 识别源编码
    """
    files: List[Path] = []
    try:
        with lock:
            progress.update({"phase": "listing", "current": "正在列出字幕文件…"})
        files = _iter_subtitle_files(roots, stop)
        with lock:
            progress.update({"total": len(files), "phase": "converting"})
        changed = skipped = failed = 0
        for index, path in enumerate(files, 1):
            if stop.is_set():
                break
            try:
                outcome = convert_subtitle(path, encoding_target=encoding_target,
                                           zh_target=zh_target, lib_dir=lib_dir,
                                           use_chardet=use_chardet)
            except Exception as err:
                failed += 1
                logger.warning(f"字幕补齐：批量转码失败 {path.name} {err}")
                outcome = {"changed": False, "reason": str(err)}
            if outcome.get("changed"):
                changed += 1
            elif outcome.get("failed"):
                failed += 1
            else:
                skipped += 1
            with lock:
                progress.update({"done": index, "changed": changed,
                                 "skipped": skipped, "failed": failed,
                                 "current": path.name})
    except Exception as err:
        logger.warning(f"字幕补齐：批量转码异常 {err}")
    finally:
        with lock:
            progress.update({"phase": "finished", "finished": True,
                             "current": "", "stopped": stop.is_set()})
        logger.info(f"字幕补齐：存量字幕转码结束，共 {len(files)} 个文件")
