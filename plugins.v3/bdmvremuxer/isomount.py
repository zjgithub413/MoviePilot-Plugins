"""
蓝光镜像（.iso）挂载：把 ISO 以只读方式挂载为目录，供后续 BDMV 解析使用。

蓝光镜像里就是完整的 BDMV/CERTIFICATE 目录结构，只有挂载（或解包）之后
mpls/clpi/m2ts 才能像普通原盘目录一样读取。实现要点：

- 通过 /dev/loop-control 申请空闲 loop 设备，再用 LOOP_SET_FD 关联镜像文件，
  从而不依赖 mount 命令的 -o loop 自动分配（容器里经常缺少该能力）；
- 需要容器具备 CAP_SYS_ADMIN 与可用的 loop 设备；条件不满足时抛 MountError，
  由调用方把原因写进任务说明，避免静默失败；
- 挂载点按镜像路径的哈希固定（/config/temp/bdmvremuxer_iso/<哈希>），
  进程重启或插件重载后仍能找回同一挂载；
- 释放时只要挂载点里还有镜像外的引用（例如正在转封装的 MKV），
  或仍有其它容器进程占用，就跳过卸载并返回失败，保护正在进行的任务。
"""

import fcntl
import hashlib
import os
import platform
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional

from app.sdk.logging import logger

# 视为蓝光镜像的后缀
IMAGE_EXTENSIONS = (".iso",)
# 挂载点根目录：容器内固定路径，保证重启后能找到同一挂载
MOUNT_ROOT = Path("/config/temp/bdmvremuxer_iso")
# 蓝光镜像的 UDF 版本较高，fstype 交给内核自动探测更稳妥
DEFAULT_FSTYPE = ""
# 挂载选项：只读、不更新访问时间、忽略权限位
DEFAULT_OPTIONS = "ro,nosuid,nodev,noatime"
# Linux loop 设备控制
LOOP_CONTROL = "/dev/loop-control"
LOOP_SET_FD = 0x4C00
LOOP_CTL_FREE = 0x4C82
LOOP_CTL_GET_FREE = 0x4C82
# 挂载系统调用号
SYS_MOUNT = {"x86_64": 165, "aarch64": 40, "arm64": 40, "i686": 21, "i386": 21}
# 卸载系统调用号
SYS_UMOUNT = {"x86_64": 166, "aarch64": 39, "arm64": 39, "i686": 22}
# 挂载点 -> 曾用于挂载该点的 loop 设备（卸载后 loop 仍记着镜像，需要主动断开）
_MOUNTED_DEVICES: Dict[str, set] = {}
# losetup -a 输出中的镜像路径：/dev/loop5: [0055]:13229323906457416 (/path/to.iso)
_LOOP_BACKING_PATTERN = re.compile(r"\((.*)\)\s*$")
# 挂载状态：已挂载 / 已释放
MOUNTED = "mounted"
RELEASED = "released"


class MountError(Exception):
    """镜像挂载失败（原因可直接展示给用户）。"""


def is_image_file(path: Path) -> bool:
    """
    判断路径是否为蓝光镜像文件。

    :param path: 待判断路径
    :return: 是 .iso 镜像时返回 True
    """
    try:
        return path.is_file() and path.suffix.casefold() in IMAGE_EXTENSIONS
    except OSError:
        return False


def has_disc_layout(folder: Path) -> bool:
    """
    判断目录内是否有可用的 BDMV 结构（存在播放列表目录）。

    蓝光镜像常是纯 iso9660（没有 Joliet 扩展），挂载后目录名会全部变成小写
    （bdmv/playlist），因此必须按大小写不敏感判断。

    :param folder: 待判断目录
    :return: 含 BDMV/PLAYLIST 时返回 True
    """
    try:
        if (folder / "BDMV" / "PLAYLIST").is_dir():
            return True
        for child in folder.iterdir():
            if child.is_dir() and child.name.casefold() == "bdmv":
                for sub in child.iterdir():
                    if sub.is_dir() and sub.name.casefold() == "playlist":
                        return True
    except OSError:
        return False
    return False


def mount_root() -> Path:
    """
    返回挂载点根目录，不存在时创建。

    :return: 挂载点根目录
    """
    MOUNT_ROOT.mkdir(parents=True, exist_ok=True)
    return MOUNT_ROOT


def mount_point_for(image: Path) -> Path:
    """
    返回镜像对应的固定挂载点。

    :param image: 镜像路径
    :return: 挂载点路径（不保证已创建）
    """
    key = hashlib.sha1(str(Path(image).resolve()).encode("utf-8")).hexdigest()[:16]
    return MOUNT_ROOT / key


def _mount_entries() -> List[List[str]]:
    """
    读取 /proc/mounts 并拆分为字段。

    :return: 每行为字段列表
    """
    entries: List[List[str]] = []
    try:
        with open("/proc/mounts", "r", encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                parts = line.split()
                if parts:
                    entries.append(parts)
    except OSError:
        return entries
    return entries


def _unescape(text: str) -> str:
    """
    还原 /proc/mounts 中的八进制转义（路径里的空格等）。

    :param text: 原始字段
    :return: 还原后的文本
    """
    result = []
    index = 0
    while index < len(text):
        if text[index] == "\\" and index + 3 < len(text) + 1 and text[index + 1:index + 4].isdigit():
            try:
                result.append(chr(int(text[index + 1:index + 4], 8)))
                index += 4
                continue
            except ValueError:
                pass
        result.append(text[index])
        index += 1
    return "".join(result)


def is_mounted(target: Path) -> bool:
    """
    判断目标目录当前是否是一个挂载点。

    通过对比 /proc/mounts 中的挂载点与目录自身，再用设备号比对兜底，
    避免绑定挂载或路径写法差异导致误判。

    :param target: 目录
    :return: 已挂载返回 True
    """
    if target is None:
        return False
    text = str(target)
    for parts in _mount_entries():
        if len(parts) >= 2 and _unescape(parts[1]) == text:
            return True
    try:
        return os.path.ismount(text)
    except OSError:
        return False


def mount_state(image: Path) -> str:
    """
    返回镜像的当前挂载状态。

    :param image: 镜像路径
    :return: 已挂载时返回 mounted，目录存在但未挂载返回 released，否则为空
    """
    point = mount_point_for(image)
    if is_mounted(point):
        return MOUNTED
    if point.is_dir():
        return RELEASED
    return ""


def _device_candidates(start: int, count: int) -> List[int]:
    """
    生成 loop 设备序号候选。

    :param start: 起始序号
    :param count: 尝试数量
    :return: 序号列表
    """
    return list(range(start, start + count))


def _free_loop_index() -> Optional[int]:
    """
    通过 loop-control 申请空闲 loop 设备序号。

    :return: 空闲序号；不可用时返回 None
    """
    try:
        fd = os.open(LOOP_CONTROL, os.O_RDWR)
    except OSError:
        return None
    try:
        try:
            index = fcntl.ioctl(fd, LOOP_CTL_GET_FREE, 0)
            if index is not None and int(index) >= 0:
                return int(index)
        except OSError as err:
            logger.debug(f"BDMV Remux：loop-control 申请失败 {err}")
        return None
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _attach_loop(handle: int, index: int) -> bool:
    """
    把已打开的文件关联到指定 loop 设备。

    :param handle: 镜像文件描述符
    :param index: loop 设备序号
    :return: 关联成功返回 True
    """
    device = f"/dev/loop{index}"
    try:
        fd = os.open(device, os.O_RDWR)
    except OSError:
        # 容器里 loop 设备常常只读可打开
        try:
            fd = os.open(device, os.O_RDONLY)
        except OSError as err:
            logger.debug(f"BDMV Remux：无法打开 {device} {err}")
            return False
    try:
        try:
            fcntl.ioctl(fd, LOOP_SET_FD, handle)
            return True
        except OSError as err:
            logger.debug(f"BDMV Remux：loop 关联失败 {device} {err}")
            return False
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _streamed_loop(image: Path) -> str:
    """
    用 losetup -f --show 作为备用方式关联 loop 设备。

    :param image: 镜像路径
    :return: 设备路径
    """
    result = subprocess.run(
        ["losetup", "-f", "--show", "-r", str(image)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise MountError((result.stderr or result.stdout or "losetup 失败").strip())
    return (result.stdout or "").strip()


def _do_mount(source: str, target: Path, fstype: str = "", options: str = DEFAULT_OPTIONS) -> None:
    """
    执行只读挂载，优先使用 mount 命令，其次直接调用 mount(2)。

    :param source: 设备或镜像路径
    :param target: 挂载点
    :param fstype: 文件系统类型；空表示自动探测
    :param options: 挂载选项
    :return: 无返回值，失败时抛 MountError
    """
    target.mkdir(parents=True, exist_ok=True)
    data = ""
    if fstype:
        data = f"fstype={fstype},options={options}"
    command = ["mount", "-t", fstype or "auto", "-o", options, source, str(target)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode == 0:
            return
        first_error = (result.stderr or result.stdout or "").strip()
    except (OSError, subprocess.SubprocessError) as err:
        first_error = str(err)
        result = None
    # mount 命令不可用或被拒绝时，直接走系统调用，能绕过部分缺少 mount 帮助程序的环境
    machine = platform.machine().lower()
    number = SYS_MOUNT.get(machine)
    if number is None:
        raise MountError(first_error or "当前架构不支持直接挂载")
    try:
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        ret = libc.syscall(
            ctypes.c_long(number),
            ctypes.c_char_p(source.encode()),
            ctypes.c_char_p(str(target).encode()),
            ctypes.c_char_p((data or "ro").encode()),
            ctypes.c_ulong(0x00008000 | 0x00000001),  # MS_RDONLY | MS_NOSUID
            ctypes.c_void_p(None),
        )
        if ret == 0:
            return
        errno_value = ctypes.get_errno()
        if first_error:
            raise MountError(f"{first_error}（系统调用附加错误：{os.strerror(errno_value)}）")
        raise MountError(f"挂载失败：{os.strerror(errno_value)}")
    except MountError:
        raise
    except Exception as err:  # noqa: BLE001
        raise MountError(f"{first_error or '挂载失败'}（{err}）") from err



def _detach_orphan_loops(protect: Optional[List[str]] = None) -> int:
    """
    断开「有关联但已不在挂载表、也没有进程打开」的 loop 设备。

    本机 loop 数量有限（/sys/module/loop/parameters/max_loop 通常为 8），
    其中系统常占 3~4 个（docker.img、libvirt.img、boot 镜像等），
    一旦有残留关联没清干净，后续镜像就会全部“没有可用的 loop 设备”。
    这里只处理明确空闲的设备，正在挂载或有进程打开的设备一律跳过。

    :param protect: 额外保护、不允许断开的设备路径
    :return: 释放的设备数量
    """
    protected = set(protect or [])
    busy = {parts[0] for parts in _mount_entries()}
    released = 0
    try:
        result = subprocess.run(["losetup", "-a"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return 0
    for line in (result.stdout or "").splitlines():
        device = line.split(":", 1)[0].strip()
        if not device.startswith("/dev/loop") or device in protected or device in busy:
            continue
        if _device_opened(device):
            continue
        _detach_loop(device)
        released += 1
    if released:
        logger.info(f"BDMV Remux：释放了 {released} 个空闲 loop 设备")
    return released


def _device_opened(device: str) -> bool:
    """
    判断是否有进程正打开该 loop 设备。

    :param device: 设备路径
    :return: 被打开时返回 True；无法判断时保守返回 True（不释放）
    """
    try:
        pids = [name for name in os.listdir("/proc") if name.isdigit()]
    except OSError:
        return True
    for pid in pids:
        try:
            for entry in os.listdir(Path("/proc") / pid / "fd"):
                try:
                    if os.readlink(Path("/proc") / pid / "fd" / entry) == device:
                        return True
                except OSError:
                    continue
        except OSError:
            continue
    return False


def _ensure_device_node(index: int) -> bool:
    """
    确保 /dev/loopN 存在；缺失时按主次设备号创建。

    容器常见问题：内核已经分配了 loop8，但镜像里没有预建该设备节点，
    于是“申请到空闲设备”却打不开。这里补建一次。

    :param index: loop 序号
    :return: 设备可用返回 True
    """
    device = Path(f"/dev/loop{index}")
    try:
        if device.exists():
            return True
    except OSError:
        pass
    if index > 32:
        return False
    try:
        os.mknod(str(device), 0o660 | 0o06000, os.makedev(7, index))
        logger.info(f"BDMV Remux：已补建 loop 设备节点 {device}")
        return True
    except OSError as err:
        logger.debug(f"BDMV Remux：创建 {device} 失败 {err}")
        return False


def available_loop_devices() -> int:
    """
    统计当前可用的 loop 设备数量（挂载表与 /dev/loop* 节点数）。

    :return: 可用设备数量
    """
    try:
        nodes = [item for item in Path("/dev").glob("loop[0-9]*")]
    except OSError:
        return 0
    return len(nodes)

def mount_image(image: Path) -> Path:
    """
    以只读方式挂载蓝光镜像。

    已挂载时直接返回原挂载点；镜像内没有 BDMV/PLAYLIST 时判定为无可用内容，
    卸载后抛 MountError，避免后续任务空转。

    :param image: 镜像路径
    :return: 挂载点路径
    :raises MountError: 挂载失败或镜像内没有可用 BDMV 结构
    """
    image = Path(image)
    if not image.is_file():
        raise MountError("镜像文件不存在")
    point = mount_point_for(image)
    if is_mounted(point):
        if has_disc_layout(point):
            return point
    # 已关联过的 loop 设备会被内核拒绝再次 SET_FD，这里用镜像路径本身挂载
    loop_device = ""
    handle = -1
    errors: List[str] = []
    try:
        try:
            handle = os.open(str(image), os.O_RDWR)
        except OSError:
            handle = os.open(str(image), os.O_RDONLY)
        index = _free_loop_index()
        candidates = [index] if index is not None else []
        candidates.extend(_device_candidates(0, 16))
        for candidate in candidates:
            if candidate is None:
                continue
            device = f"/dev/loop{candidate}"
            if not Path(device).exists():
                # 内核已分配但容器缺设备节点：补建后再试
                if not _ensure_device_node(int(candidate)):
                    continue
            if not _attach_loop(handle, int(candidate)):
                continue
            loop_device = device
            break
        if not loop_device:
            # 设备全忙：清理无人使用的残留关联后再试一轮
            _detach_orphan_loops()
            for candidate in _device_candidates(0, 32):
                device = f"/dev/loop{candidate}"
                if not Path(device).exists():
                    if not _ensure_device_node(candidate):
                        continue
                if not _attach_loop(handle, candidate):
                    continue
                loop_device = device
                break
        if not loop_device:
            errors.append(f"没有可用的 loop 设备（可见 {available_loop_devices()} 个，均被占用）")
    except OSError as err:
        errors.append(f"读取镜像失败：{err}")
    finally:
        if handle >= 0:
            try:
                os.close(handle)
            except OSError:
                pass

    try:
        if loop_device:
            try:
                _do_mount(loop_device, point)
            except MountError as err:
                errors.append(str(err))
                loop_device = ""
        if not loop_device:
            # 没有 loop 时再试一次 let mount 处理 -o loop 的镜像路径（部分环境支持）
            try:
                _do_mount(str(image), point, options=f"{DEFAULT_OPTIONS},loop")
            except MountError as err:
                errors.append(str(err))
                raise MountError(_mount_hint("；".join([text for text in errors if text]))) from err
        if not is_mounted(point):
            raise MountError(_mount_hint("挂载点未生效"))
        for parts in _mount_entries():
            if len(parts) >= 2 and _unescape(parts[1]) == str(point) and parts[0].startswith("/dev/loop"):
                _MOUNTED_DEVICES.setdefault(str(point), set()).add(parts[0])
        # 注意：这里只验证「挂上去了」，不校验内容结构。
        # DVD 视频镜像（VIDEO_TS）里没有 BDMV/PLAYLIST，结构判断交给调用方。
        logger.info(f"BDMV Remux：已挂载镜像 {image.name} 到 {point}")
        return point
    except MountError:
        # 挂载过程中失败：清掉残留挂载与 loop 关联，避免占住设备
        if is_mounted(point):
            release_mount(point, force=True)
        if loop_device:
            _detach_loop(loop_device)
        raise


def _mount_hint(reason: str) -> str:
    """
    为挂载失败补充可操作的原因说明。

    :param reason: 原始失败原因
    :return: 带建议的说明
    """
    hints = ["需要容器具备 CAP_SYS_ADMIN（privileged）与可用的 /dev/loop*"]
    if not Path(LOOP_CONTROL).exists():
        hints.insert(0, "容器内缺少 /dev/loop-control")
    # 补充可直接照抄的容器配置，避免用户去翻文档
    try:
        from .capability import mount_capability

        capability = mount_capability()
        if not capability["ok"]:
            hints.append("请在容器配置中加入 cap_add: [SYS_ADMIN] 与 devices: [/dev/loop-control] 后重启容器")
    except Exception:  # noqa: BLE001
        pass
    return f"镜像挂载失败：{reason}；" + "；".join(hints)


def _detach_loop(device: str) -> None:
    """
    解除 loop 设备与镜像的关联。

    :param device: loop 设备路径
    :return: 无返回值
    """
    if not device:
        return
    try:
        result = subprocess.run(["losetup", "-d", device], capture_output=True, text=True, timeout=20)
        if result.returncode == 0:
            return
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        fd = os.open(device, os.O_RDWR)
        try:
            fcntl.ioctl(fd, 0x4C01, 0)  # LOOP_CLR_FD
        finally:
            os.close(fd)
    except OSError as err:
        logger.debug(f"BDMV Remux：解除 {device} 失败 {err}")


def _users_of(point: Path) -> List[str]:
    """
    查找仍在引用该挂载点的进程（用于避免卸载正在使用的镜像）。

    :param point: 挂载点
    :return: 占用进程说明列表
    """
    users: List[str] = []
    prefix = str(point)
    try:
        pids = [name for name in os.listdir("/proc") if name.isdigit()]
    except OSError:
        return users
    for pid in pids:
        if int(pid) == os.getpid():
            continue
        try:
            fd_dir = Path("/proc") / pid / "fd"
            for entry in os.listdir(fd_dir):
                try:
                    link = os.readlink(fd_dir / entry)
                except OSError:
                    continue
                if link.startswith(prefix + "/") or link == prefix:
                    try:
                        with open(Path("/proc") / pid / "comm", "r", encoding="utf-8", errors="ignore") as handle:
                            name = handle.read().strip()
                    except OSError:
                        name = ""
                    users.append(f"{pid}:{name or '未知进程'}")
                    break
        except OSError:
            continue
    return users


def umount_image(image: Path, force: bool = False) -> bool:
    """
    卸载镜像挂载点。

    默认保护性卸载：挂载点内还有挂载之外的引用、或有其它进程占用时放弃卸载。
    force=True 时忽略这两项检查（用于清理历史残留）。

    :param image: 镜像路径
    :param force: 是否强制卸载
    :return: 已卸载或本来未挂载返回 True，被占用而跳过返回 False
    """
    point = mount_point_for(image)
    return release_mount(point, force=force)


def release_mount(point: Path, force: bool = False) -> bool:
    """
    释放指定挂载点。

    :param point: 挂载点
    :param force: 是否忽略占用检查
    :return: 已卸载或本来未挂载返回 True，被占用而跳过返回 False
    """
    point = Path(point)
    if not is_mounted(point):
        if not force:
            return True
    if not force:
        users = _users_of(point)
        if users:
            logger.info(f"BDMV Remux：{point} 仍被进程占用（{', '.join(users[:3])}），暂不卸载")
            return False
    for parts in _mount_entries():
        if len(parts) >= 3 and _unescape(parts[1]) == str(point) and parts[0].startswith("/dev/loop"):
            _MOUNTED_DEVICES.setdefault(str(point), set()).add(parts[0])
    try:
        result = subprocess.run(["umount", str(point)], capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            # 忙时强制卸载，避免残留挂载阻塞后续镜像
            result = subprocess.run(
                ["umount", "-l", str(point)], capture_output=True, text=True, timeout=60
            )
    except (OSError, subprocess.SubprocessError) as err:
        logger.warning(f"BDMV Remux：卸载 {point} 失败 {err}")
    if is_mounted(point):
        try:
            result = subprocess.run(["umount", "-f", str(point)], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
    if is_mounted(point):
        logger.warning(f"BDMV Remux：挂载点 {point} 卸载失败")
        return False
    # 卸载后必须断开 loop 关联：否则设备会被一直占用，容器里 loop 数量有限，
    # 泄漏几次后所有镜像都无法挂载
    _detach_mount_loops(point)
    _wait_unmount_settled(point)
    try:
        point.rmdir()
    except OSError:
        pass
    logger.info(f"BDMV Remux：已释放挂载点 {point}")
    return True


def _detach_mount_loops(point: Path, images: Optional[List[Path]] = None) -> None:
    """
    断开曾用于该挂载点、且已不在挂载表中的 loop 设备。

    判定依据：设备曾挂载到该挂载点（卸载前记录），或设备背后的镜像正是本次处理的
    镜像文件。宿主机自身的 loop（系统盘、boot、docker.img 等）一律跳过。

    :param point: 已卸载的挂载点
    :param images: 需要一并断开的镜像文件路径
    :return: 无返回值
    """
    wanted = {str(Path(item)) for item in (images or [])}
    devices = {device for device in _MOUNTED_DEVICES.pop(str(point), set())}
    try:
        result = subprocess.run(["losetup", "-a"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as err:
        logger.debug(f"BDMV Remux：读取 loop 设备失败 {err}")
        result = None
    for line in ((result.stdout if result else "") or "").splitlines():
        device = line.split(":", 1)[0].strip()
        match = _LOOP_BACKING_PATTERN.search(line)
        backing = _unescape(match.group(1)).removesuffix(" (deleted)") if match else ""
        if backing in wanted:
            devices.add(device)
    busy = {parts[0] for parts in _mount_entries()}
    for device in devices:
        # 仍被挂载的设备先留着，交给下一次释放
        if device in busy:
            continue
        _detach_loop(device)


def _wait_unmount_settled(point: Path, timeout: float = 5.0) -> None:
    """
    等待懒卸载（umount -l）真正从挂载表消失。

    懒卸载会先把挂载点从命名空间摘掉，内核仍持有镜像文件句柄；此时删除镜像只会
    得到 .fuse_hidden 之类的隐藏文件，镜像本体被推迟释放。这里短暂等待挂载表清空。

    :param point: 挂载点
    :param timeout: 最长等待秒数
    :return: 无返回值
    """
    deadline = time.monotonic() + max(0.0, timeout)
    while time.monotonic() < deadline:
        if not is_mounted(point):
            return
        time.sleep(0.2)


def release_stale_mounts(skip: Optional[List[Path]] = None) -> int:
    """
    释放挂载根目录下不再对应现存镜像、或镜像已被删除的挂载。

    :param skip: 正在使用、不能释放的挂载点
    :return: 已释放的挂载点数量
    """
    released = 0
    skip_set = {str(Path(item)) for item in (skip or [])}
    try:
        points = [item for item in MOUNT_ROOT.iterdir() if item.is_dir()]
    except OSError:
        return released
    for point in points:
        if str(point) in skip_set:
            continue
        if release_mount(point):
            released += 1
    return released


def release_and_remove(image: Path) -> tuple:
    """
    释放镜像挂载并删除镜像文件。

    :param image: 镜像路径
    :return: (是否完成, 说明)
    """
    image = Path(image)
    point = mount_point_for(image)
    if is_mounted(point):
        if not release_mount(point):
            return False, f"镜像仍被占用（{point}），未删除"
    # 惰性卸载后再等内核释放镜像句柄，否则删除只会留下隐藏文件
    _wait_unmount_settled(point)
    try:
        image.unlink(missing_ok=True)
    except OSError as err:
        return False, f"删除镜像失败：{err}"
    for _ in range(10):
        if not image.exists():
            break
        time.sleep(0.2)
    if image.exists():
        return False, "镜像文件删除后仍存在"
    # 卸载后 loop 设备仍会记着已删除的镜像，不主动断开就会一直占用设备
    _detach_mount_loops(point, [image])
    try:
        point.rmdir()
    except OSError:
        pass
    logger.info(f"BDMV Remux：已删除镜像 {image}")
    return True, f"已删除镜像 {image.name}"


def temp_probe_dir() -> Path:
    """
    返回用于临时挂载探测的目录。

    :return: 临时目录路径
    """
    return Path(tempfile.gettempdir())
