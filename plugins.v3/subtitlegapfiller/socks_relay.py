"""本地 SOCKS5 中继：给不支持 SOCKS 认证的 Chrome 用。

Chromium 不支持带用户名密码的 SOCKS5（playwright 会直接报
"Browser does not support socks5 proxy authentication"）。做法是在本机临时起一个
免认证的 SOCKS5 服务，把上游代理的用户名密码替客户端补上去，Chrome 只连本地这一个端口。

只监听回环地址，仅转发 SOCKS 握手与数据，不做额外解析，风险可控。
"""

from __future__ import annotations

import selectors
import socket
import struct
import threading
from typing import Optional, Tuple


class SocksRelay:
    """把无认证的本地 SOCKS5 请求转发到带认证的上游 SOCKS5 代理。"""

    def __init__(self, upstream_host: str, upstream_port: int,
                 username: str = "", password: str = "") -> None:
        """
        初始化中继。

        :param upstream_host: 上游代理地址
        :param upstream_port: 上游代理端口
        :param username: 上游用户名
        :param password: 上游密码
        """
        self.upstream = (upstream_host, upstream_port)
        self.username = username.encode()
        self.password = password.encode()
        self._server: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.port = 0

    # ------------------------------------------------------------------ 生命周期
    def start(self) -> int:
        """
        启动中继并返回本地端口。

        :return: 本地端口
        """
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(64)
        server.settimeout(1.0)
        self._server = server
        self.port = server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, name="SocksRelay", daemon=True)
        self._thread.start()
        return self.port

    def stop(self) -> None:
        """停止中继。"""
        self._stop.set()
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=3)

    @property
    def url(self) -> str:
        """
        给 Chrome 用的代理地址（无认证）。

        :return: socks5://127.0.0.1:<port>
        """
        return f"socks5://127.0.0.1:{self.port}"

    # ------------------------------------------------------------------ 内部实现
    def _serve(self) -> None:
        """接受连接并为每个连接开一个处理线程。"""
        server = self._server
        while not self._stop.is_set() and server is not None:
            try:
                client, _ = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(client,), daemon=True).start()

    def _handle(self, client: socket.socket) -> None:
        """
        处理单个客户端连接。

        :param client: 客户端 socket
        """
        upstream: Optional[socket.socket] = None
        try:
            client.settimeout(20)
            # 1) 客户端握手：版本 + 方法数量 + 方法列表
            head = self._recv_exact(client, 2)
            if not head or head[0] != 5:
                return
            methods = self._recv_exact(client, head[1])
            if methods is None:
                return
            # 只回「无认证」，由中继自己完成上游认证
            client.sendall(b"\x05\x00")

            # 2) 客户端请求：版本 + 命令 + 保留 + 地址类型 + 地址 + 端口
            req = self._recv_exact(client, 4)
            if not req or req[1] != 1:  # 只支持 CONNECT
                client.sendall(b"\x05\x07\x00\x01\x00\x00\x00\x00\x00\x00")
                return
            atyp = req[3]
            if atyp == 1:
                host = socket.inet_ntoa(self._recv_exact(client, 4))
            elif atyp == 3:
                length = self._recv_exact(client, 1)[0]
                host = self._recv_exact(client, length).decode("idna")
            elif atyp == 4:
                host = socket.inet_ntop(socket.AF_INET6, self._recv_exact(client, 16))
            else:
                return
            port = struct.unpack("!H", self._recv_exact(client, 2))[0]

            # 3) 连上游并完成带认证的握手
            upstream = socket.create_connection(self.upstream, timeout=20)
            upstream.settimeout(20)
            if self.username:
                upstream.sendall(b"\x05\x02\x00\x02")
            else:
                upstream.sendall(b"\x05\x01\x00")
            choice = self._recv_exact(upstream, 2)
            if not choice or choice[0] != 5:
                return
            if choice[1] == 2:
                upstream.sendall(
                    b"\x01" + bytes([len(self.username)]) + self.username
                    + bytes([len(self.password)]) + self.password
                )
                auth = self._recv_exact(upstream, 2)
                if not auth or auth[1] != 0:
                    client.sendall(b"\x05\x01\x00\x01\x00\x00\x00\x00\x00\x00")
                    return
            elif choice[1] != 0:
                client.sendall(b"\x05\x01\x00\x01\x00\x00\x00\x00\x00\x00")
                return

            # 4) 转发目标请求（域名交给上游解析）
            if atyp == 1:
                target = b"\x05\x01\x00\x01" + socket.inet_aton(host)
            elif atyp == 3:
                encoded = host.encode("idna")
                target = b"\x05\x01\x00\x03" + bytes([len(encoded)]) + encoded
            else:
                target = b"\x05\x01\x00\x04" + socket.inet_pton(socket.AF_INET6, host)
            upstream.sendall(target + struct.pack("!H", port))
            reply = self._recv_exact(upstream, 4)
            if not reply or reply[1] != 0:
                client.sendall(b"\x05\x01\x00\x01\x00\x00\x00\x00\x00\x00")
                return
            # 吃掉上游 reply 的地址部分
            if reply[3] == 1:
                self._recv_exact(upstream, 4 + 2)
            elif reply[3] == 3:
                length = self._recv_exact(upstream, 1)[0]
                self._recv_exact(upstream, length + 2)
            elif reply[3] == 4:
                self._recv_exact(upstream, 16 + 2)
            client.sendall(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")

            # 5) 双向转发
            self._pipe(client, upstream)
        except Exception:
            pass
        finally:
            for sock in (client, upstream):
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass

    @staticmethod
    def _recv_exact(sock: socket.socket, count: int) -> Optional[bytes]:
        """
        精确读取 count 字节。

        :param sock: socket
        :param count: 字节数
        :return: 数据；不足返回 None
        """
        chunks = b""
        while len(chunks) < count:
            try:
                part = sock.recv(count - len(chunks))
            except OSError:
                return None
            if not part:
                return None
            chunks += part
        return chunks

    @staticmethod
    def _pipe(left: socket.socket, right: socket.socket) -> None:
        """
        双向转发两个 socket 的数据。

        :param left: 客户端
        :param right: 上游
        """
        selector = selectors.DefaultSelector()
        selector.register(left, selectors.EVENT_READ, right)
        selector.register(right, selectors.EVENT_READ, left)
        try:
            while True:
                events = selector.select(timeout=120)
                if not events:
                    return
                for key, _ in events:
                    try:
                        data = key.fileobj.recv(65536)
                    except OSError:
                        return
                    if not data:
                        return
                    key.data.sendall(data)
        finally:
            selector.close()


def parse_socks_url(url: str) -> Optional[Tuple[str, int, str, str]]:
    """
    解析 socks5 URL。

    :param url: socks5://user:pass@host:port
    :return: (host, port, user, password)；无法解析返回 None
    """
    try:
        from urllib.parse import unquote, urlparse

        parsed = urlparse(url)
        if not parsed.hostname or not parsed.port:
            return None
        return (parsed.hostname, int(parsed.port),
                unquote(parsed.username or ""), unquote(parsed.password or ""))
    except Exception:
        return None
