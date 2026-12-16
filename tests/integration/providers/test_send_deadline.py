"""Total deadline of the provider exchange over real sockets (security review egress-providers-03).

The transport rewrites only the allowlisted provider URL to a scripted plain-HTTP server on
127.0.0.1, so connect, header and body reads run through the real httpcore code and the
deadline backend. Before the fix ``send`` ran to about twice the deadline when headers came
late, and without bound with a header drip or a flood of 1xx interim answers.
"""

from __future__ import annotations

import time

import httpx
import pytest
from gateway.adapters.providers.http import (
    OPENAI_CHAT_COMPLETIONS_URL,
    OutboundRequest,
    build_http_client,
    send,
)
from gateway.domain.providers import ProviderError, ProviderReason
from gw_inference.transport import MAX_INTERIM_RESPONSES, DeadlineTransport

from tests.scripted_server import Connection, json_response, scripted_server, wait_for

OUTBOUND = OutboundRequest(
    url=OPENAI_CHAT_COMPLETIONS_URL, headers={"Content-Type": "application/json"}, body=b"{}"
)
DEADLINE_S = 1.0
#: Scheduling slack on a loaded CI machine; far below the old overrun (2x, or unbounded).
SLACK_S = 0.6
OK_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 64\r\n\r\n"


class _ToLocalServer(DeadlineTransport):
    """Production transport; only the allowlisted URL is pointed at the local server."""

    def __init__(self, port: int, *, tls: bool = False) -> None:
        super().__init__(limits=httpx.Limits(max_connections=4, max_keepalive_connections=2))
        self._port = port
        self._scheme = "https" if tls else "http"

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        request.url = request.url.copy_with(scheme=self._scheme, host="127.0.0.1", port=self._port)
        return super().handle_request(request)


def _send(port: int, *, tls: bool = False, timeout_s: float = DEADLINE_S) -> tuple[bytes, float]:
    client = build_http_client(timeout_s=timeout_s, transport=_ToLocalServer(port, tls=tls))
    start = time.monotonic()
    try:
        return send(client, OUTBOUND, timeout_s=timeout_s), time.monotonic() - start
    finally:
        client.close()


def _expect(
    port: int, reason: ProviderReason, *, tls: bool = False, timeout_s: float = DEADLINE_S
) -> float:
    start = time.monotonic()
    with pytest.raises(ProviderError) as info:
        _send(port, tls=tls, timeout_s=timeout_s)
    elapsed = time.monotonic() - start
    assert info.value.reason is reason
    assert info.value.__cause__ is None and info.value.__context__ is None
    return elapsed


def _stall_after_headers(connection: Connection) -> None:
    connection.read_request()
    connection.wait(DEADLINE_S * 0.8)
    connection.send(OK_HEAD + b'{"partial": ')


def _header_drip(connection: Connection) -> None:
    connection.read_request()
    connection.drip(b"HTTP/1.1 200 OK\r\nX-Drip: " + b"a" * 10_000, 0.02)


def _body_drip(connection: Connection) -> None:
    connection.read_request()
    connection.send(OK_HEAD)
    connection.drip(b" " * 64, 0.05)


def _interim_flood(interval_s: float) -> object:
    def script(connection: Connection) -> None:
        connection.read_request()
        while True:
            connection.send(b"HTTP/1.1 102 Processing\r\n\r\n")
            connection.wait(interval_s)

    return script


def test_late_headers_then_stall_end_at_the_deadline() -> None:
    with scripted_server(_stall_after_headers) as server:
        elapsed = _expect(server.port, ProviderReason.DEADLINE_EXCEEDED)
        assert elapsed < DEADLINE_S + SLACK_S
        # The connection is closed on overrun, not left to the server.
        assert wait_for(lambda: bool(server.closed_by_client))


def test_header_drip_ends_at_the_deadline() -> None:
    with scripted_server(_header_drip) as server:
        elapsed = _expect(server.port, ProviderReason.DEADLINE_EXCEEDED)
        assert DEADLINE_S * 0.9 < elapsed < DEADLINE_S + SLACK_S
        assert wait_for(lambda: bool(server.closed_by_client))


def test_body_drip_ends_at_the_deadline() -> None:
    with scripted_server(_body_drip) as server:
        elapsed = _expect(server.port, ProviderReason.DEADLINE_EXCEEDED)
        assert elapsed < DEADLINE_S + SLACK_S
        assert wait_for(lambda: bool(server.closed_by_client))


def test_interim_flood_is_capped() -> None:
    with scripted_server(_interim_flood(0.01)) as server:  # type: ignore[arg-type]
        elapsed = _expect(server.port, ProviderReason.RESPONSE_UNSUPPORTED)
        assert elapsed < DEADLINE_S
        assert wait_for(lambda: bool(server.closed_by_client))


def test_slow_interim_flood_ends_at_the_deadline() -> None:
    # Fewer interim answers than the cap before the deadline: the deadline ends the call.
    # One answer every 2 x deadline / cap, so the answer over the cap comes a full deadline
    # after the deadline. With deadline / cap it came right at the deadline, and on a busy CI
    # machine the client read it first and failed with response_unsupported.
    interval_s = 2 * DEADLINE_S / MAX_INTERIM_RESPONSES
    with scripted_server(_interim_flood(interval_s)) as server:  # type: ignore[arg-type]
        elapsed = _expect(server.port, ProviderReason.DEADLINE_EXCEEDED)
        assert elapsed < DEADLINE_S + SLACK_S


def test_tls_handshake_stall_is_bounded_and_not_dispatched() -> None:
    def silent(connection: Connection) -> None:
        connection.stall()  # accepts TCP, never answers the TLS ClientHello

    with scripted_server(silent) as server:
        start = time.monotonic()
        with pytest.raises(ProviderError) as info:
            _send(server.port, tls=True)
        assert info.value.reason is ProviderReason.CONNECT_TIMEOUT
        assert info.value.dispatched is False
        assert time.monotonic() - start < DEADLINE_S + SLACK_S


def test_few_interim_answers_then_success() -> None:
    body = {"ok": True}

    def script(connection: Connection) -> None:
        connection.read_request()
        for _ in range(MAX_INTERIM_RESPONSES):
            connection.send(b"HTTP/1.1 100 Continue\r\n\r\n")
        connection.send(json_response(body))

    with scripted_server(script) as server:
        raw, elapsed = _send(server.port)
    assert raw == b'{"ok": true}'
    assert elapsed < DEADLINE_S


def test_normal_answer_reuses_the_connection() -> None:
    def script(connection: Connection) -> None:
        while True:
            connection.read_request()
            connection.send(json_response({"ok": True}))

    with scripted_server(script) as server:
        client = build_http_client(timeout_s=DEADLINE_S, transport=_ToLocalServer(server.port))
        try:
            for _ in range(3):
                assert send(client, OUTBOUND, timeout_s=DEADLINE_S) == b'{"ok": true}'
        finally:
            client.close()
        assert server.connections == 1
