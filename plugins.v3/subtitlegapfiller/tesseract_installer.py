"""tesseract 的持久化安装与状态检测。

为什么不直接 apt install：容器里的系统目录不持久，重启就丢。
这里把 Debian/Ubuntu 官方仓库的包下载后解包到 /config/tools/tesseract，
和 py7zr、subtitlelib 一样落在持久化目录里。

需要三样东西：
1. tesseract 可执行文件；
2. libtesseract / libleptonica 共享库（基础镜像通常没有，必须自带）；
3. chi_sim 语言包（纯数据，与架构无关）。

架构从 uname -m 推断，映射到 Debian 的包架构名：
x86_64 → amd64，aarch64 → arm64，armv7l → armhf。
"""

from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.log import logger

# 持久化安装目录（与 py7zr / subtitlelib 同级）
DEFAULT_ROOT = Path("/config/tools/tesseract")
# Debian 包的镜像：可换成国内镜像
DEFAULT_MIRROR = "http://deb.debian.org/debian"

# uname 机器名 → Debian 包架构
ARCH_MAP = {
    "x86_64": "amd64",
    "amd64": "amd64",
    "aarch64": "arm64",
    "arm64": "arm64",
    "armv7l": "armhf",
    "armv6l": "armhf",
    "armhf": "armhf",
    "i686": "i386",
    "i386": "i386",
}

# 包在 pool 里的相对路径（固定部分），版本号在运行时从目录索引里解析
PACKAGE_POOLS = {
    "tesseract-ocr": "pool/main/t/tesseract",
    "libtesseract5": "pool/main/t/tesseract",
    "libleptonica6": "pool/main/l/leptonlib",
    # leptonica 依赖、基础镜像里又不一定有的库，必须自带：
    # 缺 libarchive.so.13 / libgif.so.7 时 tesseract 会直接报
    # "error while loading shared libraries" 起不来
    "libarchive13": "pool/main/liba/libarchive",
    "libgif7": "pool/main/g/giflib",
    "tesseract-ocr-chi-sim": "pool/main/t/tesseract-lang",
    "tesseract-ocr-eng": "pool/main/t/tesseract-lang",
}


def current_arch() -> str:
    """
    当前系统的 Debian 包架构名。

    :return: amd64 / arm64 / armhf / i386 等
    """
    machine = platform.machine().lower()
    return ARCH_MAP.get(machine, machine)


def _glibc_version() -> Optional[tuple]:
    """
    本机 glibc 版本，形如 (2, 41)。

    Debian 包按 glibc 编译，新版本可能要求比系统更高的 glibc
    （实测 tesseract 5.5.4 需要 GLIBC_2.43，而 Debian 13 只有 2.41），
    提前拿到版本号就能挑出跑得起来的包，不必「装了再回退」。

    :return: 版本元组；读不到时 None
    """
    try:
        out = subprocess.run(["ldd", "--version"], capture_output=True, text=True, timeout=20)
        text = (out.stdout or "") + (out.stderr or "")
        import re

        match = re.search(r"(\d+)\.(\d+)$", text.strip().splitlines()[0])
        if match:
            return int(match.group(1)), int(match.group(2))
    except Exception:
        pass
    # 兜底：直接看 libc.so.6 里的版本标记
    try:
        import re

        out = subprocess.run(["sh", "-c", "strings /lib/x86_64-linux-gnu/libc.so.6 2>/dev/null | "
                                          "grep -oE 'GLIBC_2\\.[0-9]+' | sort -V | tail -1"],
                             capture_output=True, text=True, timeout=30)
        match = re.search(r"GLIBC_(\d+)\.(\d+)", out.stdout or "")
        if match:
            return int(match.group(1)), int(match.group(2))
    except Exception:
        pass
    return None


def _bin_path(root: Path) -> Path:
    """可执行文件路径。"""
    return root / "usr" / "bin" / "tesseract"


def _tessdata_path(root: Path) -> Optional[Path]:
    """
    语言包目录（不同版本号后缀不同，逐个探测）。

    :param root: 安装根目录
    :return: tessdata 目录；不存在时 None
    """
    base = root / "usr" / "share" / "tesseract-ocr"
    if not base.is_dir():
        return None
    for candidate in sorted(base.glob("*/tessdata")):
        if candidate.is_dir():
            return candidate
    return None


def _run_env(root: Path) -> Dict[str, str]:
    """
    运行 tesseract 所需的环境变量（自带库与语言包路径）。

    :param root: 安装根目录
    :return: 环境变量
    """
    import os

    env = dict(os.environ)
    # deb 解包后库在 usr/lib/<triplet>，手工拷贝的版本放在 lib/，两处都要认
    lib_dirs = [root / "lib", root / "usr" / "lib" / "x86_64-linux-gnu",
                root / "usr" / "lib" / "aarch64-linux-gnu", root / "usr" / "lib"]
    found = [str(path) for path in lib_dirs if path.is_dir()]
    if found:
        existing = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = ":".join(found + ([existing] if existing else []))
    tessdata = _tessdata_path(root)
    if tessdata and not env.get("TESSDATA_PREFIX"):
        env["TESSDATA_PREFIX"] = str(tessdata)
    return env


def _lang_present(root: Path, lang: str = "chi_sim") -> bool:
    """
    检查语言包文件是否就位。

    语言包是纯数据（.traineddata），与架构无关，可以跨机器直接复制。
    除了标准 tessdata 目录，也认用户手动放进 BIN/tessdata 的那份。

    :param root: 安装根目录
    :param lang: 语言名
    :return: 是否存在
    """
    filename = f"{lang}.traineddata"
    candidates = []
    tessdata = _tessdata_path(root)
    if tessdata:
        candidates.append(tessdata / filename)
    # 手动放置的备用位置：<root>/tessdata 与 <root>/usr/bin/tessdata
    candidates.append(root / "tessdata" / filename)
    candidates.append(root / "usr" / "bin" / "tessdata" / filename)
    if any(path.is_file() and path.stat().st_size > 0 for path in candidates):
        return True
    # 系统安装的那份也算（容器重启会丢，但能解燃眉之急）
    for base in ("/usr/share/tesseract-ocr", "/usr/share/tessdata"):
        try:
            for path in Path(base).glob(f"*/{filename}"):
                if path.is_file():
                    return True
            if (Path(base) / filename).is_file():
                return True
        except Exception:
            continue
    return False


def install_language_pack(lang_file: Path, root: Optional[Path] = None) -> Dict[str, Any]:
    """
    从本地文件安装语言包（离线场景）。

    用户手动下载 chi_sim.traineddata 后，直接调用即可放进标准目录。

    :param lang_file: 本地 .traineddata 路径
    :param root: 安装根目录
    :return: 结果
    """
    root = Path(root) if root else DEFAULT_ROOT
    source = Path(lang_file)
    if not source.is_file():
        return {"ok": False, "message": f"文件不存在：{source}"}
    if source.suffix.lower() != ".traineddata":
        return {"ok": False, "message": "请提供 .traineddata 文件"}
    tessdata = _tessdata_path(root)
    if tessdata is None:
        # 目录还不存在时按标准布局创建
        tessdata = root / "usr" / "share" / "tesseract-ocr" / "5" / "tessdata"
        tessdata.mkdir(parents=True, exist_ok=True)
    target = tessdata / source.name
    try:
        shutil.copy2(source, target)
    except OSError as err:
        return {"ok": False, "message": f"复制失败：{err}"}
    logger.info(f"字幕补齐：已安装语言包 {target}")
    return {"ok": True, "message": f"语言包已安装到 {target}", "status": status(root)}


def _probe(root: Path) -> Dict[str, Any]:
    """
    试跑一次 tesseract，确认二进制、库、语言包都能用。

    只看文件是否存在是不够的：换架构迁移时文件在但跑不起来
    （Exec format error / 缺库），必须实际执行一次才可靠。

    :param root: 安装根目录
    :return: {ok, languages, error}
    """
    binary = _bin_path(root)
    if not binary.exists():
        return {"ok": False, "languages": [], "error": "未找到 tesseract 可执行文件"}
    try:
        result = subprocess.run([str(binary), "--list-langs"], capture_output=True,
                                text=True, timeout=25, env=_run_env(root))
    except Exception as err:
        return {"ok": False, "languages": [], "error": f"{type(err).__name__}: {err}"}
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "").strip().splitlines()
        return {"ok": False, "languages": [], "error": message[-1] if message else "执行失败"}
    langs = [line.strip() for line in (result.stdout or "").splitlines()[1:] if line.strip()]
    if not langs:
        # 部分版本把语言列表打到 stderr
        langs = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()
                 and "List of available" not in line]
    return {"ok": "chi_sim" in langs, "languages": langs,
            "error": "" if "chi_sim" in langs else "缺少 chi_sim 语言包"}


def ensure_language_pack(lang: str = "chi_sim", root: Optional[Path] = None,
                         timeout: int = 180) -> Dict[str, Any]:
    """
    语言包不在就自动下载安装（纯数据，与架构无关，体积约 1.7MB）。

    图形字幕 OCR 与硬字幕检测都要 chi_sim；用户只点了「安装 pyav」时，
    这里会把语言包顺手补上，不必再跑去硬字幕卡片。

    :param lang: 语言名
    :param root: 安装根目录
    :param timeout: 单次下载超时
    :return: {ok, message, downloaded}
    """
    root = Path(root) if root else DEFAULT_ROOT
    if _lang_present(root, lang):
        return {"ok": True, "downloaded": False, "message": f"{lang} 语言包已就位"}
    pool = PACKAGE_POOLS.get(f"tesseract-ocr-{lang.replace('_', '-')}") or PACKAGE_POOLS.get("tesseract-ocr-chi-sim")
    if not pool:
        return {"ok": False, "downloaded": False, "message": f"未知语言 {lang}"}
    names = _list_pool(DEFAULT_MIRROR, pool)
    package = f"tesseract-ocr-{lang.replace('_', '-')}"
    candidates = [name for name in names if name.startswith(package + "_")]
    if not candidates:
        return {"ok": False, "downloaded": False, "message": "镜像里没有找到语言包"}
    # 语言包是 all 架构的纯数据包
    chosen = sorted(candidates)[-1]
    payload = _fetch(f"{DEFAULT_MIRROR.rstrip('/')}/{pool}/{chosen}", timeout=timeout)
    if not payload:
        return {"ok": False, "downloaded": False, "message": "语言包下载失败（网络或代理不可用）"}
    import tempfile

    work = Path(tempfile.mkdtemp(prefix="tess_lang_"))
    try:
        deb = work / chosen
        deb.write_bytes(payload)
        if not _extract(deb, root):
            return {"ok": False, "downloaded": False, "message": "语言包解包失败"}
    finally:
        shutil.rmtree(work, ignore_errors=True)
    ok = _lang_present(root, lang)
    logger.info(f"字幕补齐：{lang} 语言包{'已自动安装' if ok else '自动安装后仍未找到'}")
    return {"ok": ok, "downloaded": True,
            "message": f"{lang} 语言包已安装" if ok else f"{lang} 语言包安装后未找到"}


def status(root: Optional[Path] = None) -> Dict[str, Any]:
    """
    硬字幕检测依赖的状态自检。

    :param root: 安装根目录
    :return: 状态字典
    """
    root = Path(root) if root else DEFAULT_ROOT
    arch = current_arch()
    probe = _probe(root) if root.exists() else {"ok": False, "languages": [], "error": "目录不存在"}
    # 系统里装的那份（apt 安装）作为备选，容器重启会丢，仅作参考
    system_binary = shutil.which("tesseract") or ""
    system_ok = False
    system_version = ""
    if system_binary:
        try:
            out = subprocess.run([system_binary, "--version"], capture_output=True, text=True, timeout=20)
            system_version = (out.stdout or "").splitlines()[0] if out.stdout else ""
            langs = subprocess.run([system_binary, "--list-langs"], capture_output=True,
                                   text=True, timeout=20)
            system_ok = "chi_sim" in (langs.stdout or "") + (langs.stderr or "")
        except Exception:
            system_ok = False
    size_mb = 0.0
    if root.is_dir():
        total = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
        size_mb = round(total / 1048576, 1)
    return {
        "directory": str(root),
        "exists": root.is_dir(),
        "available": bool(probe.get("ok")),
        "languages": probe.get("languages") or [],
        # chi_sim 语言包是否就位：与架构无关，可离线手动放入
        "chi_sim": _lang_present(root, "chi_sim"),
        "tessdata": str(_tessdata_path(root) or ""),
        "error": probe.get("error") or "",
        "size_mb": size_mb,
        "arch": arch,
        "machine": platform.machine(),
        "system_binary": system_binary,
        "system_available": system_ok,
        "system_version": system_version,
        "mirror": DEFAULT_MIRROR,
    }


def _list_pool(mirror: str, pool: str, timeout: int = 60) -> List[str]:
    """
    列出 pool 目录下的包文件名。

    :param mirror: 镜像地址
    :param pool: pool 相对路径
    :return: 文件名列表
    """
    url = f"{mirror.rstrip('/')}/{pool}/"
    payload = _fetch(url, timeout=timeout)
    if not payload:
        return []
    html = payload.decode("utf-8", "ignore")
    import re

    return re.findall(r'href="([^"]+\.deb)"', html)


def _proxy_url() -> str:
    """
    取配置的代理地址（MoviePilot 的 PROXY 设置）。

    实测直连 deb.debian.org 只有约 11KB/s，1.6MB 的语言包两分钟都下不完；
    走代理 7 秒就能完成。所以下载一律优先用代理。

    :return: 代理地址；没有时为空
    """
    try:
        from app.core.config import settings

        value = settings.PROXY
    except Exception:
        return ""
    # MoviePilot 的 PROXY 是 dict（{'http': 'socks5://...', 'https': ...}），
    # 不是字符串；直接 str() 会得到 "{'http': ...}" 这种没法用的东西
    if isinstance(value, dict):
        for key in ("https", "http", "all"):
            text = str(value.get(key) or "").strip()
            if text:
                return text
        return ""
    return str(value or "").strip()


def _fetch(url: str, timeout: int = 60, proxy: str = "") -> bytes:
    """
    下载 URL 内容，优先走代理，失败时退回直连。

    :param url: 地址
    :param timeout: 单次超时（秒）
    :param proxy: 代理地址；留空时自动取配置
    :return: 内容；失败时为空
    """
    proxy = proxy if proxy is not None else _proxy_url()
    curl = shutil.which("curl")
    if curl:
        # curl 支持 socks5（Python urllib 不支持），配置的代理正是 socks5
        args = [curl, "-sSL", "--max-time", str(timeout), "-o", "-", url]
        if proxy:
            if str(proxy).startswith("socks"):
                args[1:1] = ["--socks5-hostname", str(proxy).split("://", 1)[-1]]
            else:
                args[1:1] = ["-x", str(proxy)]
        try:
            result = subprocess.run(args, capture_output=True, timeout=timeout + 20)
            if result.returncode == 0 and result.stdout:
                return result.stdout
            logger.warning(f"字幕补齐：下载失败 {url} curl={result.returncode}")
        except Exception as err:
            logger.warning(f"字幕补齐：下载异常 {url} {err}")
    import urllib.request

    handlers: List[Any] = []
    if proxy and not str(proxy).startswith("socks"):
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    else:
        # socks 代理 urllib 用不了，这里只能直连兜底
        handlers.append(urllib.request.ProxyHandler({}))
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(url, timeout=timeout) as response:
            return response.read()
    except Exception as err:
        logger.warning(f"字幕补齐：下载失败 {url} {err}")
        return b""


def _pick_deb(names: List[str], package: str, arch: str) -> Optional[str]:
    """
    从索引里挑出指定包与架构的 .deb（取版本最高的）。

    :param names: 索引中的文件名
    :param package: 包名
    :param arch: 目标架构
    :return: 文件名；没有时 None
    """
    import re

    # 必须精确匹配「包名_版本_架构.deb」：tesseract-ocr-chi-sim-vert（竖排变体）
    # 也会以 tesseract-ocr-chi-sim 开头，不能用 startswith 一刀切
    # 版本段里可能含下划线，所以用「.+」而不是「[^_]+」，只要求整体以 _架构.deb 结尾
    pattern = re.compile(rf"^{re.escape(package)}_.+_{re.escape(arch)}\.deb$")
    hits = [name for name in names if pattern.match(name)]
    if not hits:
        return None

    def version_key(name: str) -> tuple:
        """按版本号排序用。"""
        match = re.search(rf"{re.escape(package)}_(.+?)_{re.escape(arch)}\.deb", name)
        text = match.group(1) if match else ""
        return tuple(int(part) for part in re.findall(r"\d+", text))

    return sorted(hits, key=version_key)[-1]


def _pick_glibc_compatible(mirror: str, pool: str, candidates: List[str],
                          glibc: tuple) -> Optional[str]:
    """
    在候选版本里挑第一个不要求更高 glibc 的包。

    做法：下载 .deb 的控制信息（control.tar.*）读 Depends 里的 libc6 要求，
    或者直接读包内 .so 的 GLIBC_ 符号版本。读不到的版本按兼容处理
    （由安装后的自检兜底）。

    :param mirror: 镜像
    :param pool: pool 路径
    :param candidates: 候选文件名（从新到旧）
    :param glibc: 本机 glibc 版本 (major, minor)
    :return: 选中的文件名；都读不出来时返回第一个
    """
    for name in candidates[:4]:
        url = f"{mirror.rstrip('/')}/{pool}/{name}"
        payload = _fetch(url, timeout=180)
        if not payload:
            continue
        required = _deb_glibc_requirement(payload)
        if required is None:
            # 读不到要求，认为可用（装完还有一次真实自检）
            return name
        if required <= glibc:
            return name
        logger.info(f"字幕补齐：{name} 需要 GLIBC_{required[0]}.{required[1]}，"
                    f"本机 {glibc[0]}.{glibc[1]}，跳过")
    return candidates[-1] if candidates else None


def _deb_glibc_requirement(payload: bytes) -> Optional[tuple]:
    """
    解析 .deb 内容，取出它要求的最低 glibc 版本。

    两条路：1) 包内 .so 里最大的 GLIBC_x.y 符号版本；
    2) 控制信息的 Depends: libc6 (>= x.y)。

    :param payload: .deb 字节
    :return: (major, minor)；读不出时 None
    """
    import io
    import re
    import tarfile
    import tempfile

    highest: Optional[tuple] = None
    work = Path(tempfile.mkdtemp(prefix="debscan_"))
    try:
        deb = work / "pkg.deb"
        deb.write_bytes(payload)
        if not _extract(deb, work / "x"):
            return None

        def _scan(path: Path) -> Optional[tuple]:
            """读一个文件里最大的 GLIBC_x.y 符号版本。"""
            try:
                out = subprocess.run(["sh", "-c",
                                      f"strings {path} 2>/dev/null | grep -oE 'GLIBC_[0-9]+\\.[0-9]+' | sort -V | tail -1"],
                                     capture_output=True, text=True, timeout=40)
            except Exception:
                return None
            match = re.search(r"GLIBC_(\d+)\.(\d+)", out.stdout or "")
            if not match:
                return None
            return int(match.group(1)), int(match.group(2))

        # 1) 读包内动态库的 GLIBC 符号版本（最直接）
        for so in list((work / "x").rglob("lib*.so*"))[:6]:
            if not so.is_file():
                continue
            version = _scan(so)
            if version and (highest is None or version > highest):
                highest = version
        # 2) 包内没有 .so（例如 tesseract-ocr 只有可执行文件）时，扫可执行文件：
        #    它们同样带着 GLIBC_x.y 符号版本，能反映真实要求。
        if not highest:
            for exe in list((work / "x").rglob("usr/bin/*"))[:6]:
                if not exe.is_file():
                    continue
                version = _scan(exe)
                if version and (highest is None or version > highest):
                    highest = version
        if highest:
            return highest
        # 3) 退而读控制信息里的 libc6 依赖（dpkg-deb -f 读 data 之外的 control）
        try:
            out = subprocess.run(["dpkg-deb", "-f", str(deb), "Depends"],
                                 capture_output=True, text=True, timeout=30)
            match = re.search(r"libc6\s*\(>=\s*(\d+)\.(\d+)", out.stdout or "")
            if match:
                return int(match.group(1)), int(match.group(2))
        except Exception:
            pass
        for control in (work / "x").rglob("control"):
            text = control.read_text(encoding="utf-8", errors="ignore")
            match = re.search(r"libc6\s*\(>=\s*(\d+)\.(\d+)", text)
            if match:
                return int(match.group(1)), int(match.group(2))
    except Exception:
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return None


def _deb_libtesseract_requirement(payload: bytes) -> Optional[str]:
    """
    读 .deb 的 control，取出对 libtesseract5 的精确版本要求。

    tesseract-ocr 的 Depends 里写着 `libtesseract5 (= 5.5.4-1)`——可执行文件
    与库必须严格同版本，否则会报 undefined symbol（实测 5.5.4 的二进制配
    5.5.0 的库报 SIMDDetect）。这里解析它，用来锁定要下载的库版本。

    :param payload: .deb 字节
    :return: 版本号（如 "5.5.4"）；读不到时 None
    """
    import re
    import tempfile

    work = Path(tempfile.mkdtemp(prefix="debctl_"))
    try:
        deb = work / "pkg.deb"
        deb.write_bytes(payload)
        out = subprocess.run(["dpkg-deb", "-f", str(deb), "Depends"],
                             capture_output=True, text=True, timeout=30)
        text = out.stdout or ""
        match = re.search(r"libtesseract5\s*\(\s*(?:=|>=)\s*([0-9][^)\s]*)", text)
        if not match:
            return None
        # 版本可能带 -1 修订号，取主版本段
        return match.group(1).split("-")[0]
    except Exception:
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _libtesseract_usable(version: str, mirror: str, glibc: Optional[tuple],
                         arch: str = "") -> bool:
    """
    指定版本的 libtesseract5 是否能装（受 glibc 限制）。

    tesseract-ocr 的 Depends 里写着 `libtesseract5 (= 5.5.4-1)`，但那个版本的库
    可能要求比本机更高的 glibc（实测 5.5.4 要 GLIBC_2.43，本机 Debian 13 只有
    2.41），装不上。这时 tesseract-ocr 5.5.4 即使能装上也是跑不起来的，
    得换旧版——所以装 tesseract-ocr 前先探一下它要求的库能不能用。

    :param version: 库版本号（如 "5.5.4"）
    :param mirror: 包镜像
    :param glibc: 本机 glibc 版本 (major, minor)；None 表示未知（不拦）
    :param arch: 架构（省略则用当前架构）
    :return: True 表示可用（或无法判定，按可用处理）
    """
    import re

    if not glibc or not version:
        return True
    arch = arch or current_arch()
    try:
        names = _list_pool(mirror, PACKAGE_POOLS["libtesseract5"])
        # 精确匹配版本号：libtesseract5_5.5.4-1_amd64.deb → 版本段以 "5.5.4-" 开头
        candidates = [
            n for n in _deb_candidates(names, "libtesseract5", arch)
            if re.search(rf"_{re.escape(version)}[-+_]", n)
        ]
        if not candidates:
            return True        # 找不到对应包，交给后面的下载失败来处理
        payload = _fetch(f"{mirror.rstrip('/')}/{PACKAGE_POOLS['libtesseract5']}/{candidates[0]}",
                         timeout=180)
        if not payload:
            return True        # 下载失败不在这里下结论
        required = _deb_glibc_requirement(payload)
        return not (required and required > glibc)
    except Exception:
        return True


def _deb_candidates(names: List[str], package: str, arch: str) -> List[str]:
    """
    列出指定包与架构的全部 .deb，按版本从新到旧排序。

    新版本可能要求更高的 glibc（实测 tesseract 5.5.4 需要 GLIBC_2.43，
    而 Debian 13 只带 2.41），所以安装时要能逐个往回退。

    :param names: 索引中的文件名
    :param package: 包名
    :param arch: 架构（语言包用 all）
    :return: 文件名列表
    """
    import re

    # 版本段可能含下划线，用「.+」只要求整体以 _架构.deb 结尾；
    # 这样不会把 tesseract-ocr-chi-sim-vert（竖排变体）误选进来
    pattern = re.compile(rf"^{re.escape(package)}_.+_{re.escape(arch)}\.deb$")
    hits = [name for name in names if pattern.match(name)]

    def version_key(name: str) -> tuple:
        """按版本号排序用。"""
        match = re.search(rf"{re.escape(package)}_(.+?)_{re.escape(arch)}\.deb", name)
        text = match.group(1) if match else ""
        return tuple(int(part) for part in re.findall(r"\d+", text))

    return sorted(hits, key=version_key, reverse=True)


def install(root: Optional[Path] = None, mirror: str = DEFAULT_MIRROR,
            log: Optional[Any] = None) -> Dict[str, Any]:
    """
    下载并解包 tesseract 到持久化目录。

    需要 dpkg-deb（基础镜像自带）；没有时退回 ar + tar 手工解包。

    :param root: 安装根目录
    :param mirror: 包镜像
    :param log: 进度回调
    :return: 安装结果
    """
    import tempfile
    import urllib.request

    root = Path(root) if root else DEFAULT_ROOT
    arch = current_arch()
    notes: List[str] = []
    import re

    def emit(message: str) -> None:
        """输出进度。"""
        notes.append(message)
        logger.info(f"字幕补齐：{message}")
        if log is not None:
            try:
                log(message)
            except Exception:
                pass

    if not shutil.which("dpkg-deb") and not shutil.which("ar"):
        return {"ok": False, "message": "系统缺少 dpkg-deb 与 ar，无法解包 deb", "notes": notes}

    # 语言包排在前面：chi_sim 是硬字幕检测的核心，先把它拿到手，
    # 即使后面某个库下载失败，语言包也该先落地
    # 顺序有讲究（二进制与库必须严格同版本，实测 5.5.4 的二进制配 5.5.0 的库
    # 会报 undefined symbol SIMDDetect）：
    # 1) 语言包最先（硬字幕检测的核心，与架构/glibc 都无关，必定能装上）
    # 2) tesseract-ocr 次之：它是"主角"，先定下它的版本；
    #    读它 Depends 里的 `libtesseract5 (= X)` 拿到精确库版本要求
    # 3) libtesseract5 按 2) 定下的版本装（否则可能装成更高版本的库）
    # 4) 其余依赖库跟着装
    packages = ["tesseract-ocr-chi-sim", "tesseract-ocr-eng",
                "libarchive13", "libgif7",
                "tesseract-ocr", "libtesseract5", "libleptonica6"]
    work = Path(tempfile.mkdtemp(prefix="tess_install_"))
    downloaded = 0
    lang_ok = False
    try:
        # 先确定本机 glibc，再据此挑版本：新版本可能要求更高的 glibc，
        # 装上去直接报 GLIBC_2.xx not found，不如一开始就选兼容的那版
        glibc = _glibc_version()
        emit(f"本机 glibc {'.'.join(str(x) for x in glibc) if glibc else '未知'}，架构 {arch}")
        # 二进制与库必须同版本，这里记录第一个装成功的版本号
        locked_major = ""
        for package in packages:
            pool = PACKAGE_POOLS[package]
            names = _list_pool(mirror, pool)
            if not names:
                emit(f"跳过 {package}：读取索引失败")
                continue
            # 语言包是 all 架构（纯数据，与架构和 glibc 都无关）
            target_arch = "all" if package.endswith(("-lang", "-chi-sim", "-eng")) else arch
            candidates = _deb_candidates(names, package, target_arch)
            if not candidates:
                candidates = _deb_candidates(names, package, "all")
            if not candidates:
                emit(f"跳过 {package}：没有 {target_arch} 架构的包")
                continue
            # 从新到旧尝试：下载后先读包里要求的 glibc，不满足就换旧版，
            # 避免「装上才发现跑不起来」。二进制与库才需要这一步。
            # 关键：可执行文件与 libtesseract 必须同一版本，否则会符号找不到
            # （实测 5.5.4 的二进制配 5.5.0 的库报 undefined symbol SIMDDetect）。
            needs_glibc_check = package in ("tesseract-ocr", "libtesseract5", "libleptonica6",
                                            "libarchive13", "libgif7")
            # libtesseract5 必须用 tesseract-ocr 的 Depends 里写的那个精确版本
            # （`libtesseract5 (= 5.5.4-1)`），否则二进制与库版本不一致会报
            # undefined symbol。只在已经拿到要求时才过滤。
            if package == "libtesseract5" and locked_major:
                candidates = [
                    name for name in candidates
                    if re.search(rf"_{re.escape(locked_major)}[-+_]", name)
                ] or candidates
            installed = False
            for chosen in candidates[:4]:
                url = f"{mirror.rstrip('/')}/{pool}/{chosen}"
                deb = work / chosen
                emit(f"下载 {chosen}")
                # 大文件给更长的超时；实测走代理 7 秒，直连两分钟都不够
                payload = _fetch(url, timeout=180)
                if not payload:
                    emit(f"下载失败 {package}")
                    continue
                if needs_glibc_check and glibc:
                    required = _deb_glibc_requirement(payload)
                    if required and required > glibc:
                        emit(f"{chosen} 需要 GLIBC_{required[0]}.{required[1]}，"
                             f"本机 {glibc[0]}.{glibc[1]}，换旧版")
                        continue
                    # 连带检查：tesseract-ocr 的 Depends 要求某个 libtesseract5 版本。
                    # 该库可能要求更高的 glibc（实测 tesseract 5.5.4 的库要 2.43，
                    # 而本机 2.41）。库装不上，二进制单独装上也是跑不起来的，
                    # 提前拦下、换旧一点的 tesseract-ocr。
                    if package == "tesseract-ocr":
                        req_lib = _deb_libtesseract_requirement(payload)
                        if req_lib and not _libtesseract_usable(req_lib, mirror, glibc):
                            emit(f"{chosen} 需要 libtesseract5 {req_lib}（本机 glibc 装不上），换旧版")
                            continue
                try:
                    deb.write_bytes(payload)
                except OSError as err:
                    emit(f"写入失败 {package}：{err}")
                    continue
                if not _extract(deb, root):
                    emit(f"解包失败 {package}")
                    continue
                if package == "tesseract-ocr" and not locked_major:
                    # 从 tesseract-ocr 的 Depends 里读出它要求的 libtesseract5
                    # 精确版本，后续装 libtesseract5 时按这个版本挑，
                    # 避免出现「5.5.4 的二进制配 5.5.0 的库」→ undefined symbol
                    required_lib = _deb_libtesseract_requirement(payload)
                    if required_lib:
                        locked_major = required_lib
                        emit(f"tesseract-ocr 要求 libtesseract5 = {required_lib}，锁定之")
                    else:
                        import re as _re
                        match = _re.search(r"_(\d+\.\d+\.\d+)-", chosen)
                        if match:
                            locked_major = match.group(1)
                            emit(f"锁定 tesseract 版本 {locked_major}")
                installed = True
                break
            if not installed:
                emit(f"跳过 {package}：没有可用的包")
                continue
            downloaded += 1
            if package == "tesseract-ocr-chi-sim":
                lang_ok = _lang_present(root, "chi_sim")
                emit(f"chi_sim 语言包{'已就位' if lang_ok else '解包后未找到'}")
        if downloaded == 0:
            return {"ok": False, "message": "没有成功下载任何包，请检查网络或镜像地址", "notes": notes}
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if not lang_ok:
        lang_ok = _lang_present(root, "chi_sim")
    if not lang_ok:
        emit("缺少 chi_sim.traineddata，硬字幕检测无法工作")
        return {"ok": False, "message": "缺少 chi_sim 语言包，检测无法工作",
                "notes": notes, "status": status(root)}
    probe = _probe(root)
    ok = bool(probe.get("ok"))
    if ok:
        emit(f"安装完成（{platform.machine()} / {arch}），chi_sim 可用")
    else:
        emit(f"安装后自检未通过：{probe.get('error')}")
    return {"ok": ok, "message": "安装完成" if ok else f"自检未通过：{probe.get('error')}",
            "notes": notes, "status": status(root)}


def _extract(deb: Path, root: Path) -> bool:
    """
    把 .deb 解包到根目录。

    :param deb: 包文件
    :param root: 目标根目录
    :return: 是否成功
    """
    root.mkdir(parents=True, exist_ok=True)
    if shutil.which("dpkg-deb"):
        try:
            result = subprocess.run(["dpkg-deb", "-x", str(deb), str(root)],
                                    capture_output=True, timeout=180)
            return result.returncode == 0
        except Exception:
            return False
    # 兜底：deb 本质是 ar 归档，内含 data.tar.*
    import tarfile

    try:
        data = subprocess.run(["ar", "p", str(deb), "data.tar.xz"], capture_output=True, timeout=180)
        payload = data.stdout
        if not payload:
            data = subprocess.run(["ar", "p", str(deb), "data.tar.zst"], capture_output=True, timeout=180)
            payload = data.stdout
        if not payload:
            return False
        import io

        with tarfile.open(fileobj=io.BytesIO(payload)) as tar:
            tar.extractall(root)
        return True
    except Exception:
        return False
