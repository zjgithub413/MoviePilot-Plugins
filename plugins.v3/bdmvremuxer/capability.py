"""检测容器是否具备挂载 ISO 所需的能力，并给出可操作的修复建议。"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

LOOP_CONTROL = Path("/dev/loop-control")
# CAP_SYS_ADMIN 在能力位图中的位置（第 21 位）
CAP_SYS_ADMIN_BIT = 21


def _effective_caps() -> Optional[int]:
    """
    读取进程的有效能力位图。

    :return: 位图整数；读取失败返回 None
    """
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("CapEff:"):
                    return int(line.split(":", 1)[1].strip(), 16)
    except (OSError, ValueError):
        return None
    return None


def has_sys_admin() -> Optional[bool]:
    """
    判断当前进程是否具备 CAP_SYS_ADMIN。

    :return: True/False；无法判断时返回 None
    """
    caps = _effective_caps()
    if caps is None:
        return None
    return bool(caps & (1 << CAP_SYS_ADMIN_BIT))


def loop_devices() -> List[str]:
    """
    列出容器内可见的 loop 设备节点。

    :return: 设备名列表
    """
    try:
        return sorted(item.name for item in Path("/dev").glob("loop[0-9]*"))
    except OSError:
        return []


def mount_capability() -> Dict[str, Any]:
    """
    汇总挂载能力检查结果，供设置页与接口使用。

    :return: 含 ok / problems / advice / compose_snippet 等字段
    """
    caps = _effective_caps()
    sys_admin = None if caps is None else bool(caps & (1 << CAP_SYS_ADMIN_BIT))
    devices = loop_devices()
    has_control = LOOP_CONTROL.exists()

    problems: List[str] = []
    if sys_admin is False:
        problems.append("缺少 CAP_SYS_ADMIN 能力")
    if not has_control:
        problems.append("容器内没有 /dev/loop-control")
    if not devices:
        problems.append("容器内没有可见的 /dev/loop* 设备")

    ok = not problems
    compose_snippet = ""
    if not ok:
        compose_snippet = (
            "    cap_add:\n"
            "      - SYS_ADMIN\n"
            "    devices:\n"
            "      - /dev/loop-control\n"
        )

    if ok:
        advice = ""
    else:
        advice = (
            "插件无法自行提升权限（这是容器的安全边界），需要在容器配置里加权限后重启容器。"
            "如果使用 docker-compose，在服务下加：\n" + compose_snippet +
            "或改用 privileged: true。加完执行 docker compose up -d 重建容器。"
        )

    return {
        "ok": ok,
        "sys_admin": sys_admin,
        "loop_control": has_control,
        "loop_devices": devices[:8],
        "loop_count": len(devices),
        "problems": problems,
        "advice": advice,
        "compose_snippet": compose_snippet,
        "privileged_like": bool(caps is not None and caps.bit_count() >= 40),
    }


def describe(capability: Optional[Dict[str, Any]] = None) -> str:
    """
    生成一行人类可读的结论。

    :param capability: 挂载能力结果；为空时现场检测
    :return: 结论文本
    """
    data = capability or mount_capability()
    if data["ok"]:
        return f"挂载能力正常（可见 loop 设备 {data['loop_count']} 个）"
    return "挂载能力不足：" + "、".join(data["problems"])
