"""
插件配置模型：规则组与媒体库目录一一对应的映射组。

每个映射组把「设定-规则-优先级规则组」中的一个规则组与「设定-目录」中的一个
媒体库目录绑定，扫描时按组分别比对版本优先级。
"""

from typing import Any, Dict, List, Optional

# MKVToolNix 开关：运行时由 init_plugin 写入，供探测模块判断是否调用 mkvmerge
_MKVTOOLNIX_ENABLED = True
# MKVToolNix 安装目录默认值（持久化目录，容器重建不丢）
DEFAULT_MKVTOOLNIX_DIR = "/config/tools/mkvtoolnix"


def normalize_mkvtoolnix_dir(value: Any) -> str:
    """
    规范化 MKVToolNix 安装目录。

    :param value: 配置值
    :return: 目录路径；为空时回退默认值
    """
    text = str(value or "").strip()
    return text or DEFAULT_MKVTOOLNIX_DIR


def set_mkvtoolnix_enabled(value: Any) -> None:
    """
    记录「启用 MKVToolNix」开关的当前值。

    :param value: 配置中的开关值
    """
    global _MKVTOOLNIX_ENABLED
    if isinstance(value, str):
        _MKVTOOLNIX_ENABLED = value.strip().lower() not in {"false", "0", "no", "off", ""}
    else:
        _MKVTOOLNIX_ENABLED = True if value is None else bool(value)


def mkvtoolnix_enabled() -> bool:
    """
    返回是否启用 MKVToolNix。

    :return: 启用返回 True
    """
    return _MKVTOOLNIX_ENABLED


def normalize_mappings(value: Any) -> List[Dict[str, Any]]:
    """
    规范化映射组配置。

    兼容旧版单组配置：存在 rule_group / library_paths 时转换为单个映射组。

    :param value: 原始配置值
    :return: 规范化后的映射组列表
    """
    rows: List[Dict[str, Any]] = []
    raw_rows: Any = value
    if isinstance(value, dict) and "mappings" in value:
        raw_rows = value.get("mappings")
    if isinstance(raw_rows, list):
        for item in raw_rows:
            if not isinstance(item, dict):
                continue
            row = normalize_mapping_item(item)
            if row:
                rows.append(row)
    elif isinstance(value, dict):
        legacy = normalize_mapping_item(value)
        if legacy:
            rows.append(legacy)
    return rows


def normalize_mapping_item(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    规范化单个映射组。

    :param item: 映射组原始数据
    :return: 规范化结果；缺少规则组或媒体库目录时返回 None
    """
    rule_group = str(item.get("rule_group") or "").strip()
    directory = str(item.get("media_directory") or "").strip()
    library_path = str(item.get("library_path") or "").strip()
    enabled = item.get("enabled", True)
    if isinstance(enabled, str):
        enabled = enabled.strip().lower() not in {"false", "0", "no", "off"}
    if not rule_group or not (directory or library_path):
        return None
    return {
        "enabled": bool(enabled),
        "rule_group": rule_group,
        "media_directory": directory or library_path,
        "library_path": library_path,
    }


def mapping_key(row: Dict[str, Any]) -> str:
    """
    生成映射组的稳定标识，供手动清理时定位。

    :param row: 映射组
    :return: 标识文本
    """
    return f"{row.get('rule_group') or ''}|{row.get('media_directory') or row.get('library_path') or ''}"
