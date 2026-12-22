"""Deadline-bounded, address-checked HTTP transport (security review egress-providers-01 to 03).

httpx applies its timeouts per operation: every read starts the read timeout again. A peer
that drips header or body bytes, sends endless ``1xx`` interim answers or stalls after the
headers can hold a call far beyond its deadline. ``DeadlineTransport`` gives httpcore a network
backend that bounds every connect, TLS handshake, write and read by the time left until the
deadline of the current call (``deadline_scope``) and stops after ``MAX_INTERIM_RESPONSES``
interim answers. A write is bounded as a whole, also over plain TCP, where httpcore would set
the timeout again before every partial ``send()``. An overrun raises an httpcore timeout;
httpcore then closes the connection and httpx raises its own timeout exception.

The backend resolves the host once and connects to exactly the resolved address (no second
lookup inside ``socket.create_connection``). With ``address_allowed`` it connects only to
addresses the check accepts; the classifier adapter uses this to reach nothing but loopback or
its internal network. The system resolver call itself is bounded by the resolver's own time
limits, not by the deadline; the deadline is checked again right after it.

Shared by the Ollama adapter and the provider egress of the gateway
(``gateway.adapters.providers.http``): this package is the lowest layer that may use httpx.
Nothing here logs, and no exception carries request or response content.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import ssl
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Final

import httpcore
import httpx

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
AddressCheck = Callable[[IPAddress], bool]

#: Interim (1xx) answers accepted before the final response head; ``101`` counts as final.
MAX_INTERIM_RESPONSES: Final = 4
#: Upper bound for response head bytes buffered while interim answers are counted.
_MAX_HEAD_BYTES: Final = 128 * 1024
#: End of a response head: an empty line (h11 accepts LF as well as CRLF line ends).
_HEAD_END: Final = re.compile(rb"\n\r?\n")


@dataclass(slots=True)
class CallBudget:
    """Deadline of one call (``time.monotonic`` seconds) and what the transport observed."""

    deadline: float
    #: An operation was cut short, or refused, because the deadline was reached.
    overrun: bool = False
    #: The peer sent more than ``MAX_INTERIM_RESPONSES`` interim answers.
    interim_limit_hit: bool = False

    def remaining(self) -> float:
        return self.deadline - time.monotonic()


_BUDGET: ContextVar[CallBudget | None] = ContextVar("gw_http_call_budget", default=None)


@contextmanager
def deadline_scope(deadline: float) -> Iterator[CallBudget]:
    """Bound every network operation of the enclosed calls by ``deadline`` (monotonic)."""
    budget = CallBudget(deadline)
    token = _BUDGET.set(budget)
    try:
        yield budget
    finally:
        _BUDGET.reset(token)


class InterimLimitExceededError(httpcore.RemoteProtocolError):
    """More interim (1xx) answers than ``MAX_INTERIM_RESPONSES``; the connection is dropped."""


def _bounded(
    timeout: float | None, error: type[httpcore.TimeoutException]
) -> tuple[float | None, CallBudget | None]:
    """Operation timeout limited by the current deadline. Returns the budget if the deadline,
    not the phase timeout, limits the operation. Raises ``error`` once nothing is left."""
    budget = _BUDGET.get()
    if budget is None:
        return timeout, None
    left = budget.remaining()
    if left <= 0:
        budget.overrun = True
        raise error("deadline exceeded")
    if timeout is None or left < timeout:
        return left, budget
    return timeout, None


def _is_interim(head: bytes) -> bool:
    status_line = head.lstrip(b"\r\n").split(b"\n", 1)[0]
    parts = status_line.split(b" ", 2)
    return (
        len(parts) >= 2
        and parts[0].startswith(b"HTTP/")
        and parts[1][:1] == b"1"
        and parts[1].strip() != b"101"
    )


class _DeadlineStream(httpcore.NetworkStream):
    """Network stream whose operations end at the deadline; counts interim answers."""

    def __init__(self, inner: httpcore.NetworkStream) -> None:
        self._inner = inner
        #: Response head bytes not yet parsed; ``None`` outside the response head.
        self._head: bytearray | None = None
        self._scanned = 0
        self._interim = 0

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        bounded, limiting = _bounded(timeout, httpcore.ReadTimeout)
        try:
            data = self._inner.read(max_bytes, bounded)
        except httpcore.TimeoutException:
            if limiting is not None:
                limiting.overrun = True
            raise
        self._count_interim(data)
        return data

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        # A request is written before its response is read: a new response head follows.
        self._head, self._scanned, self._interim = bytearray(), 0, 0
        bounded, limiting = _bounded(timeout, httpcore.WriteTimeout)
        try:
            self._write(buffer, bounded)
        except httpcore.TimeoutException:
            if limiting is not None:
                limiting.overrun = True
            raise

    def _write(self, buffer: bytes, timeout: float | None) -> None:
        """Write ``buffer`` within ``timeout`` as a whole (security review egress-providers-03)."""
        sock = self._inner.get_extra_info("socket")
        if type(sock) is not socket.socket or self._inner.get_extra_info("ssl_object") is not None:
            # TLS: CPython bounds a whole SSL write by the socket timeout.
            self._inner.write(buffer, timeout)
            return
        # Plain TCP: httpcore sets the timeout again before every partial send(), so a peer
        # that drains in bursts could stretch one write far past the deadline. CPython bounds
        # sendall as a whole by the socket timeout.
        try:
            sock.settimeout(timeout)
            sock.sendall(buffer)
        except TimeoutError:
            raise httpcore.WriteTimeout("write timed out") from None
        except OSError:
            raise httpcore.WriteError("write failed") from None

    def close(self) -> None:
        self._inner.close()

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.NetworkStream:
        bounded, limiting = _bounded(timeout, httpcore.ConnectTimeout)
        try:
            stream = self._inner.start_tls(ssl_context, server_hostname, bounded)
        except httpcore.TimeoutException:
            if limiting is not None:
                limiting.overrun = True
            raise
        return _DeadlineStream(stream)

    def get_extra_info(self, info: str) -> Any:
        return self._inner.get_extra_info(info)

    def _count_interim(self, data: bytes) -> None:
        head = self._head
        if head is None or not data:
            return
        head += data
        while True:
            match = _HEAD_END.search(head, max(0, self._scanned - 2))
            if match is None:
                self._scanned = len(head)
                if len(head) > _MAX_HEAD_BYTES:
                    self._interim_limit()
                return
            block = bytes(head[: match.end()])
            del head[: match.end()]
            self._scanned = 0
            if not _is_interim(block):
                self._head = None  # final response head complete; the rest is body
                return
            self._interim += 1
            if self._interim > MAX_INTERIM_RESPONSES:
                self._interim_limit()

    def _interim_limit(self) -> None:
        budget = _BUDGET.get()
        if budget is not None:
            budget.interim_limit_hit = True
        raise InterimLimitExceededError("too many interim responses")


class DeadlineBackend(httpcore.NetworkBackend):
    """``httpcore.SyncBackend`` with one resolution, an optional address check and the deadline
    of the current call on every operation."""

    def __init__(self, *, address_allowed: AddressCheck | None = None) -> None:
        self._inner = httpcore.SyncBackend()
        self._address_allowed = address_allowed

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore.NetworkStream:
        _bounded(timeout, httpcore.ConnectTimeout)  # nothing left: not even a lookup
        addresses = self._addresses(host, port)
        failure: httpcore.ConnectError | httpcore.ConnectTimeout | None = None
        for address in addresses:
            bounded, limiting = _bounded(timeout, httpcore.ConnectTimeout)
            try:
                # An address literal: create_connection does no second lookup.
                stream = self._inner.connect_tcp(
                    str(address),
                    port,
                    timeout=bounded,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except httpcore.ConnectTimeout as exc:
                if limiting is not None:
                    limiting.overrun = True
                failure = exc
            except httpcore.ConnectError as exc:
                failure = exc
            else:
                return _DeadlineStream(stream)
        if failure is None:  # pragma: no cover - _addresses never returns an empty list
            raise httpcore.ConnectError("no address")
        raise failure

    def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore.NetworkStream:
        raise httpcore.ConnectError("unix sockets are not used")

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def _addresses(self, host: str, port: int) -> list[IPAddress]:
        try:
            candidates: list[IPAddress] = [ipaddress.ip_address(host)]
        except ValueError:
            candidates = self._resolve(host, port)
        allowed: list[IPAddress] = []
        for address in candidates:
            if address in allowed:
                continue
            if self._address_allowed is None or self._address_allowed(address):
                allowed.append(address)
        if not allowed:
            raise httpcore.ConnectError("peer address not allowed")
        return allowed

    @staticmethod
    def _resolve(host: str, port: int) -> list[IPAddress]:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as exc:
            # Keep the cause: the provider egress tells a DNS failure apart (socket.gaierror).
            raise httpcore.ConnectError("name resolution failed") from exc
        addresses: list[IPAddress] = []
        for info in infos:
            try:
                addresses.append(ipaddress.ip_address(info[4][0]))
            except ValueError:
                continue
        return addresses


class DeadlineTransport(httpx.HTTPTransport):
    """httpx transport whose connections use ``DeadlineBackend``: HTTP/1.1 only, no proxy from
    the environment, no TLS key log, no retries, certificates checked unless ``verify`` says
    otherwise."""

    def __init__(
        self,
        *,
        limits: httpx.Limits,
        verify: bool = True,
        address_allowed: AddressCheck | None = None,
    ) -> None:
        ssl_context = httpx.create_ssl_context(verify=verify, trust_env=False)
        # trust_env=False does not cover SSLKEYLOGFILE: ssl.create_default_context reads it and
        # would write the TLS session keys of every connection to that file (threat model LP-17).
        # Python opens the file at once; clearing the setting closes it before any connection.
        ssl_context.keylog_filename = None  # type: ignore[assignment]
        super().__init__(
            verify=ssl_context, trust_env=False, http1=True, http2=False, limits=limits, retries=0
        )
        # httpx has no parameter for the network backend: replace the pool it built (no
        # connection exists yet) by one with the same settings and the deadline backend.
        self._pool = httpcore.ConnectionPool(
            ssl_context=ssl_context,
            max_connections=limits.max_connections,
            max_keepalive_connections=limits.max_keepalive_connections,
            keepalive_expiry=limits.keepalive_expiry,
            http1=True,
            http2=False,
            retries=0,
            network_backend=DeadlineBackend(address_allowed=address_allowed),
        )
