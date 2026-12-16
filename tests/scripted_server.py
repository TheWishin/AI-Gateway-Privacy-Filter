"""Scripted plain-TCP server on 127.0.0.1 for wire-level contract tests (no external network).

Each accepted connection runs ``script(connection)`` in its own thread. Scripts write raw bytes
(stalls, drips, interim floods) and stop as soon as the client closes the connection or the
server stops. ``closed_by_client`` records connections the client dropped.
"""

from __future__ import annotations

import json
import select
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field


class ClientGone(Exception):
    """The client closed the connection (or the server is stopping)."""


@dataclass
class Connection:
    sock: socket.socket
    stop: threading.Event
    buffer: bytearray = field(default_factory=bytearray)

    def read_request(self) -> tuple[str, bytes]:
        """Read one request head and its ``Content-Length`` body. Returns (path, body)."""
        while b"\r\n\r\n" not in self.buffer:
            self._fill()
        head, _, rest = bytes(self.buffer).partition(b"\r\n\r\n")
        length = 0
        for line in head.split(b"\r\n")[1:]:
            name, _, value = line.partition(b":")
            if name.strip().lower() == b"content-length":
                length = int(value.strip())
        while len(rest) < length:
            self._fill()
            rest = bytes(self.buffer).partition(b"\r\n\r\n")[2]
        del self.buffer[: len(head) + 4 + length]
        path = head.split(b"\r\n", 1)[0].split(b" ")[1].decode("ascii")
        return path, rest[:length]

    def send(self, data: bytes) -> None:
        if self.stop.is_set() or self.client_closed():
            raise ClientGone
        try:
            self.sock.sendall(data)
        except OSError:
            raise ClientGone from None

    def drip(self, data: bytes, interval_s: float) -> None:
        """Send ``data`` one byte at a time."""
        for index in range(len(data)):
            self.send(data[index : index + 1])
            self.wait(interval_s)

    def wait(self, seconds: float) -> None:
        """Sleep, but raise ``ClientGone`` as soon as the client closes the connection."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if self.stop.is_set():
                raise ClientGone
            readable, _, _ = select.select([self.sock], [], [], min(left, 0.02))
            if readable and self._peek_closed():
                raise ClientGone

    def stall(self) -> None:
        """Send nothing until the client goes away or the server stops."""
        while True:
            self.wait(0.05)

    def client_closed(self) -> bool:
        readable, _, _ = select.select([self.sock], [], [], 0)
        return bool(readable) and self._peek_closed()

    def _peek_closed(self) -> bool:
        try:
            data = self.sock.recv(65536)
        except OSError:
            return True
        if not data:
            return True
        self.buffer += data
        return False

    def _fill(self) -> None:
        readable, _, _ = select.select([self.sock], [], [], 5.0)
        if self.stop.is_set() or not readable or self._peek_closed():
            raise ClientGone


Script = Callable[[Connection], None]


@dataclass
class ScriptedServer:
    script: Script
    port: int = 0
    connections: int = 0
    closed_by_client: list[float] = field(default_factory=list)
    _stop: threading.Event = field(default_factory=threading.Event)

    def handle(self, sock: socket.socket) -> None:
        connection = Connection(sock, self._stop)
        try:
            self.script(connection)
            connection.stall()
        except ClientGone:
            if not self._stop.is_set():
                self.closed_by_client.append(time.monotonic())
        except OSError:
            pass
        finally:
            sock.close()


@contextmanager
def scripted_server(script: Script, host: str = "127.0.0.1") -> Iterator[ScriptedServer]:
    listener = socket.create_server((host, 0))
    listener.settimeout(0.05)
    server = ScriptedServer(script, port=listener.getsockname()[1])
    threads: list[threading.Thread] = []

    def accept_loop() -> None:
        while not server._stop.is_set():
            try:
                sock, _ = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            server.connections += 1
            thread = threading.Thread(target=server.handle, args=(sock,), daemon=True)
            threads.append(thread)
            thread.start()

    acceptor = threading.Thread(target=accept_loop, daemon=True)
    acceptor.start()
    try:
        yield server
    finally:
        server._stop.set()
        acceptor.join(2)
        listener.close()
        for thread in threads:
            thread.join(2)


def json_response(payload: object, status: str = "200 OK", **headers: str) -> bytes:
    body = json.dumps(payload).encode()
    lines = [
        f"HTTP/1.1 {status}",
        "Content-Type: application/json",
        f"Content-Length: {len(body)}",
        *(f"{name.replace('_', '-')}: {value}" for name, value in headers.items()),
    ]
    return ("\r\n".join(lines) + "\r\n\r\n").encode() + body


def wait_for(condition: Callable[[], bool], timeout_s: float = 2.0) -> bool:
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


def lan_address() -> str | None:
    """A local non-loopback IPv4 address (no packet is sent), or ``None``."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 9))
        address: str = probe.getsockname()[0]
    except OSError:
        return None
    finally:
        probe.close()
    return None if address.startswith("127.") else address
