"""Write path of the deadline transport over real sockets (security review egress-providers-03).

httpcore writes a plain TCP stream as a loop of ``send()`` calls and sets the timeout again
before each one. A peer that drains a little at a time keeps every single ``send()`` within
its timeout, so one write ran several times past the deadline. Small kernel buffers on both
sides keep the body from simply disappearing into them. No external network is used.
"""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import httpcore
import pytest
from gw_inference import transport
from gw_inference.transport import DeadlineBackend, deadline_scope

from tests.scripted_server import wait_for

DEADLINE_S = 1.0
#: Scheduling slack on a loaded CI machine; far below the overrun without the fix (about 3x).
SLACK_S = 0.6
BUFFER_BYTES = 4096
BURST_BYTES = 4096
BURST_INTERVAL_S = 0.05
#: About three times what the peer drains before the deadline.
BODY = b"x" * (256 * 1024)


@dataclass
class _Peer:
    port: int
    received: int = 0


@contextmanager
def _peer_draining_in_bursts() -> Iterator[_Peer]:
    """Plain-TCP peer on 127.0.0.1 that reads ``BURST_BYTES`` every ``BURST_INTERVAL_S``."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, BUFFER_BYTES)  # inherited
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5.0)
    peer = _Peer(port=listener.getsockname()[1])
    stop = threading.Event()

    def drain() -> None:
        try:
            sock, _ = listener.accept()
        except OSError:
            return
        with sock:
            sock.settimeout(1.0)
            while not stop.wait(BURST_INTERVAL_S):
                try:
                    data = sock.recv(BURST_BYTES)
                except OSError:
                    return
                if not data:
                    return
                peer.received += len(data)

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    try:
        yield peer
    finally:
        stop.set()
        thread.join(2)
        listener.close()


def _connect(port: int) -> httpcore.NetworkStream:
    return DeadlineBackend().connect_tcp(
        "127.0.0.1",
        port,
        timeout=5.0,
        socket_options=[(socket.SOL_SOCKET, socket.SO_SNDBUF, BUFFER_BYTES)],
    )


def test_plain_write_ends_at_the_deadline_against_a_peer_draining_in_bursts() -> None:
    with _peer_draining_in_bursts() as peer:
        stream = _connect(peer.port)
        try:
            with deadline_scope(time.monotonic() + DEADLINE_S) as budget:
                start = time.monotonic()
                with pytest.raises(httpcore.WriteTimeout):
                    stream.write(BODY, timeout=5.0)
                elapsed = time.monotonic() - start
        finally:
            stream.close()
    assert budget.overrun is True
    assert elapsed < DEADLINE_S + SLACK_S
    # The peer did drain: partial sends kept succeeding, yet the deadline ended the write.
    assert peer.received > 4 * BURST_BYTES


def test_plain_write_within_the_deadline_sends_everything() -> None:
    body = b"y" * (8 * BURST_BYTES)
    with _peer_draining_in_bursts() as peer:
        stream = _connect(peer.port)
        try:
            with deadline_scope(time.monotonic() + 5.0) as budget:
                stream.write(body, timeout=5.0)
            assert wait_for(lambda: peer.received == len(body))
        finally:
            stream.close()
    assert budget.overrun is False


class _InnerStream(httpcore.NetworkStream):
    """Stands in for httpcore's stream; reports a socket and, for TLS, an SSL object."""

    def __init__(self, sock: socket.socket, ssl_object: object | None) -> None:
        self.extra: dict[str, Any] = {"socket": sock, "ssl_object": ssl_object}
        self.writes: list[bytes] = []

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return b""

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        self.writes.append(buffer)

    def close(self) -> None:
        pass

    def get_extra_info(self, info: str) -> Any:
        return self.extra.get(info)


@pytest.mark.parametrize("tls", [True, False])
def test_tls_is_never_written_around(tls: bool) -> None:
    """With an SSL object the inner stream writes (CPython bounds an SSL write as a whole);
    only a plain socket is written directly."""
    local, remote = socket.socketpair()
    with local, remote:
        inner = _InnerStream(local, object() if tls else None)
        transport._DeadlineStream(inner).write(b"request", timeout=1.0)
        remote.setblocking(False)
        try:
            on_the_wire = remote.recv(64)
        except BlockingIOError:
            on_the_wire = b""
    assert inner.writes == ([b"request"] if tls else [])
    assert on_the_wire == (b"" if tls else b"request")
