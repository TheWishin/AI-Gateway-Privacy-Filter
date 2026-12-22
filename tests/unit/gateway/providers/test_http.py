"""Hardened HTTP egress (D1-07): error mapping, limits, client settings. No network."""

from __future__ import annotations

import json
import pathlib
import socket
import ssl
import time
from collections.abc import Iterator

import httpx
import pytest
from gateway.adapters.providers import http as provider_http
from gateway.adapters.providers.http import (
    MAX_RESPONSE_BYTES,
    OutboundRequest,
    build_http_client,
    check_answer_text,
    encode_payload,
    parse_json_object,
    send,
    status_reason,
)
from gateway.domain.providers import ProviderError, ProviderReason
from hypothesis import given
from hypothesis import strategies as st

from tests.unit.gateway.providers.conftest import MockFactory
from tests.unit.gateway.providers.support import Recorder

URL = "https://api.openai.com/v1/chat/completions"
OUTBOUND = OutboundRequest(url=URL, headers={"Content-Type": "application/json"}, body=b"{}")
OK_BODY = b'{"ok": true}'
CANARY = "CANARY-HTTP-4711"


def _json(status: int = 200, body: bytes = OK_BODY, **headers: str) -> httpx.Response:
    return httpx.Response(
        status, headers={"content-type": "application/json", **headers}, content=body
    )


class _ExplodingStream(httpx.SyncByteStream):
    """Fails the test if anyone reads the body."""

    def __iter__(self) -> Iterator[bytes]:
        raise AssertionError("body must not be read")


class _ChunkStream(httpx.SyncByteStream):
    def __init__(self, chunks: int, size: int, delay_s: float = 0.0) -> None:
        self.chunks, self.size, self.delay_s, self.served = chunks, size, delay_s, 0

    def __iter__(self) -> Iterator[bytes]:
        for _ in range(self.chunks):
            if self.delay_s:
                time.sleep(self.delay_s)
            self.served += 1
            yield b" " * self.size


def _send_expect(client: httpx.Client, reason: ProviderReason, timeout_s: float = 5.0) -> None:
    with pytest.raises(ProviderError) as info:
        send(client, OUTBOUND, timeout_s=timeout_s)
    assert info.value.reason is reason
    # Library exceptions are translated, never chained (P-14).
    assert info.value.__cause__ is None
    assert info.value.__context__ is None


def test_send_returns_buffered_body(mock_client: MockFactory, recorder: Recorder) -> None:
    client = mock_client(lambda request: _json())
    assert send(client, OUTBOUND, timeout_s=5.0) == OK_BODY
    assert recorder.count == 1
    assert recorder.requests[0].method == "POST"
    assert str(recorder.requests[0].url) == URL


def test_send_accepts_json_with_charset(mock_client: MockFactory) -> None:
    client = mock_client(
        lambda request: _json(**{"content-type": "application/json; charset=utf-8"})
    )
    assert send(client, OUTBOUND, timeout_s=5.0) == OK_BODY


@pytest.mark.parametrize(
    ("exc", "reason", "dispatched", "timed_out"),
    [
        (httpx.ConnectTimeout("x"), ProviderReason.CONNECT_TIMEOUT, False, True),
        (httpx.ReadTimeout("x"), ProviderReason.READ_TIMEOUT, True, True),
        (httpx.WriteTimeout("x"), ProviderReason.READ_TIMEOUT, True, True),
        (httpx.PoolTimeout("x"), ProviderReason.CONNECT_FAILED, False, False),
        (httpx.ConnectError("x"), ProviderReason.CONNECT_FAILED, False, False),
        (httpx.RemoteProtocolError("x"), ProviderReason.CONNECTION_LOST, True, False),
        (httpx.ReadError("x"), ProviderReason.CONNECTION_LOST, True, False),
        (httpx.WriteError("x"), ProviderReason.CONNECTION_LOST, True, False),
        (RuntimeError(CANARY), ProviderReason.UNCLASSIFIED, True, False),
    ],
)
def test_transport_errors_are_mapped(
    mock_client: MockFactory,
    exc: Exception,
    reason: ProviderReason,
    dispatched: bool,
    timed_out: bool,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    with pytest.raises(ProviderError) as info:
        send(mock_client(handler), OUTBOUND, timeout_s=5.0)
    error = info.value
    assert error.reason is reason
    assert error.dispatched is dispatched
    assert error.timed_out is timed_out
    assert error.__cause__ is None and error.__context__ is None
    assert CANARY not in repr(error) and CANARY not in str(error)


@pytest.mark.parametrize(
    ("cause", "reason"),
    [
        (socket.gaierror(-2, "synthetic resolver failure"), ProviderReason.DNS_FAILED),
        (ssl.SSLCertVerificationError("synthetic certificate failure"), ProviderReason.TLS_FAILED),
        (ConnectionRefusedError("synthetic refusal"), ProviderReason.CONNECT_FAILED),
    ],
)
def test_connect_errors_are_classified_by_cause(
    mock_client: MockFactory, cause: Exception, reason: ProviderReason
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        try:
            raise cause
        except Exception as inner:
            raise httpx.ConnectError("synthetic") from inner

    _send_expect(mock_client(handler), reason)


@given(st.integers(min_value=100, max_value=599))
def test_status_reason_table(status: int) -> None:
    reason = status_reason(status)
    if status == 200:
        assert reason is None
    elif 300 <= status <= 399:
        assert reason is ProviderReason.REDIRECT_REFUSED
    elif status in (401, 403):
        assert reason is ProviderReason.UPSTREAM_AUTH_FAILED
    elif status == 429:
        assert reason is ProviderReason.UPSTREAM_RATE_LIMITED
    elif 400 <= status <= 499:
        assert reason is ProviderReason.UPSTREAM_REJECTED
    elif 500 <= status <= 599:
        assert reason is ProviderReason.UPSTREAM_UNAVAILABLE
    else:
        assert reason is ProviderReason.RESPONSE_UNSUPPORTED


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (301, ProviderReason.REDIRECT_REFUSED),
        (302, ProviderReason.REDIRECT_REFUSED),
        (307, ProviderReason.REDIRECT_REFUSED),
        (308, ProviderReason.REDIRECT_REFUSED),
        (400, ProviderReason.UPSTREAM_REJECTED),
        (401, ProviderReason.UPSTREAM_AUTH_FAILED),
        (403, ProviderReason.UPSTREAM_AUTH_FAILED),
        (404, ProviderReason.UPSTREAM_REJECTED),
        (429, ProviderReason.UPSTREAM_RATE_LIMITED),
        (500, ProviderReason.UPSTREAM_UNAVAILABLE),
        (503, ProviderReason.UPSTREAM_UNAVAILABLE),
        (204, ProviderReason.RESPONSE_UNSUPPORTED),
    ],
)
def test_error_status_body_and_location_are_never_read(
    mock_client: MockFactory, recorder: Recorder, status: int, reason: ProviderReason
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status,
            headers={"location": f"https://redirect.invalid/{CANARY}", "x-canary": CANARY},
            stream=_ExplodingStream(),
        )

    with pytest.raises(ProviderError) as info:
        send(mock_client(handler), OUTBOUND, timeout_s=5.0)
    assert info.value.reason is reason
    assert info.value.upstream_status == status
    assert info.value.dispatched is True
    assert recorder.count == 1  # no retry, no redirect
    assert CANARY not in repr(info.value) and CANARY not in str(info.value.args)


@pytest.mark.parametrize(
    ("headers", "reason"),
    [
        ({"content-type": "text/html"}, ProviderReason.RESPONSE_NOT_JSON),
        ({}, ProviderReason.RESPONSE_NOT_JSON),
        ({"content-type": "text/event-stream"}, ProviderReason.RESPONSE_NOT_JSON),
        (
            {"content-type": "application/json", "content-encoding": "gzip"},
            ProviderReason.RESPONSE_UNSUPPORTED,
        ),
        (
            {"content-type": "application/json", "content-length": str(MAX_RESPONSE_BYTES + 1)},
            ProviderReason.RESPONSE_TOO_LARGE,
        ),
    ],
)
def test_wrong_answer_form_is_refused_before_reading(
    mock_client: MockFactory, headers: dict[str, str], reason: ProviderReason
) -> None:
    client = mock_client(
        lambda request: httpx.Response(200, headers=headers, stream=_ExplodingStream())
    )
    _send_expect(client, reason)


def test_streamed_body_over_cap_stops_reading(mock_client: MockFactory) -> None:
    stream = _ChunkStream(chunks=100, size=64 * 1024)
    client = mock_client(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, stream=stream
        )
    )
    _send_expect(client, ProviderReason.RESPONSE_TOO_LARGE)
    assert stream.served <= MAX_RESPONSE_BYTES // (64 * 1024) + 1


def test_body_at_cap_is_accepted(mock_client: MockFactory) -> None:
    stream = _ChunkStream(chunks=16, size=64 * 1024)
    client = mock_client(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, stream=stream
        )
    )
    assert len(send(client, OUTBOUND, timeout_s=5.0)) == MAX_RESPONSE_BYTES


def test_slow_body_hits_total_deadline(mock_client: MockFactory) -> None:
    stream = _ChunkStream(chunks=20, size=10, delay_s=0.02)
    client = mock_client(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, stream=stream
        )
    )
    _send_expect(client, ProviderReason.DEADLINE_EXCEEDED, timeout_s=0.05)
    assert stream.served < 20


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (httpx.ReadTimeout("x"), ProviderReason.READ_TIMEOUT),
        (httpx.ReadError("x"), ProviderReason.RESPONSE_TRUNCATED),
        (httpx.RemoteProtocolError("x"), ProviderReason.RESPONSE_TRUNCATED),
        (ValueError(CANARY), ProviderReason.UNCLASSIFIED),
    ],
)
def test_failure_while_reading_body(
    mock_client: MockFactory, failure: Exception, reason: ProviderReason
) -> None:
    class Broken(httpx.SyncByteStream):
        def __iter__(self) -> Iterator[bytes]:
            yield b'{"partial": '
            raise failure

    client = mock_client(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, stream=Broken()
        )
    )
    _send_expect(client, reason)


@pytest.mark.parametrize("timeout_s", [0, -1.0, float("nan"), float("inf"), True])
def test_invalid_deadline_sends_nothing(
    mock_client: MockFactory, recorder: Recorder, timeout_s: float
) -> None:
    client = mock_client(lambda request: _json())
    with pytest.raises(ProviderError) as info:
        send(client, OUTBOUND, timeout_s=timeout_s)
    assert info.value.reason is ProviderReason.CONFIG_INVALID
    assert info.value.dispatched is False
    assert recorder.count == 0


def test_oversized_request_is_not_sent(mock_client: MockFactory, recorder: Recorder) -> None:
    big = OutboundRequest(url=URL, headers={}, body=b" " * (provider_http.MAX_REQUEST_BYTES + 1))
    with pytest.raises(ProviderError) as info:
        send(mock_client(lambda request: _json()), big, timeout_s=5.0)
    assert info.value.reason is ProviderReason.CAPABILITY_UNSUPPORTED
    assert recorder.count == 0


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com/v1/models",
        "http://api.openai.com/v1/chat/completions",
        "https://api.openai.com.evil.invalid/v1/chat/completions",
        "https://api.anthropic.com/v1/messages?beta=true",
        "https://127.0.0.1/v1/messages",
    ],
)
def test_non_allowlisted_url_is_not_sent(
    url: str, mock_client: MockFactory, recorder: Recorder
) -> None:
    outbound = OutboundRequest(url=url, headers={}, body=b"{}")
    with pytest.raises(ProviderError) as info:
        send(mock_client(lambda request: _json()), outbound, timeout_s=5.0)
    assert info.value.reason is ProviderReason.EGRESS_DENIED
    assert info.value.dispatched is False
    assert url not in str(info.value)
    assert recorder.count == 0


def test_outbound_request_repr_hides_headers_and_body() -> None:
    outbound = OutboundRequest(url=URL, headers={"Authorization": CANARY}, body=CANARY.encode())
    assert CANARY not in repr(outbound)


# --- Client factory -----------------------------------------------------------------------------


def test_factory_hardening_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("SSL_CERT_FILE", "/nonexistent/ca.pem")
    keylog = tmp_path / "keys.log"
    monkeypatch.setenv("SSLKEYLOGFILE", str(keylog))
    with build_http_client(timeout_s=12.0) as client:
        assert keylog.exists()  # Python read the variable, so the check below means something
        assert client.follow_redirects is False
        assert client.trust_env is False
        assert client.max_redirects == 0
        assert client.timeout.read == 12.0
        assert client.timeout.connect == provider_http.CONNECT_TIMEOUT_S
        assert client.headers["accept-encoding"] == "identity"
        assert client.headers["user-agent"] == provider_http.USER_AGENT
        assert not client._mounts  # no proxy from the environment
        context = client._transport._pool._ssl_context  # type: ignore[attr-defined]
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True
        assert context.keylog_filename is None


def test_factory_short_deadline_caps_connect_timeout() -> None:
    with build_http_client(timeout_s=2.0) as client:
        assert client.timeout.connect == 2.0
        assert client.timeout.pool == 2.0


def test_factory_client_keeps_no_cookies() -> None:
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("cookie"))
        return _json(**{"set-cookie": "session=synthetic; Path=/; Secure"})

    with build_http_client(timeout_s=5.0, transport=httpx.MockTransport(handler)) as client:
        send(client, OUTBOUND, timeout_s=5.0)
        send(client, OUTBOUND, timeout_s=5.0)
        assert len(client.cookies.jar) == 0
    assert seen == [None, None]


def test_factory_client_does_not_follow_redirects() -> None:
    hits: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hits.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://redirect.invalid/next"})

    transport = httpx.MockTransport(handler)
    with (
        build_http_client(timeout_s=5.0, transport=transport) as client,
        pytest.raises(ProviderError) as info,
    ):
        send(client, OUTBOUND, timeout_s=5.0)
    assert info.value.reason is ProviderReason.REDIRECT_REFUSED
    assert hits == [URL]


# --- Payload and JSON -------------------------------------------------------------------------


def test_encode_payload_is_deterministic_utf8() -> None:
    payload = {"model": "test-model-a", "messages": [{"role": "user", "content": "Grüezi"}]}
    assert encode_payload(payload) == encode_payload(dict(payload))
    assert json.loads(encode_payload(payload)) == payload
    assert "Grüezi".encode() in encode_payload(payload)


@pytest.mark.parametrize(
    "payload",
    [{"content": "\ud800"}, {"value": float("nan")}, {"content": "x" * (2 * 1024 * 1024)}],
)
def test_encode_payload_refuses_unsendable(payload: dict[str, object]) -> None:
    with pytest.raises(ProviderError) as info:
        encode_payload(payload)
    assert info.value.reason is ProviderReason.CAPABILITY_UNSUPPORTED
    assert info.value.__context__ is None


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b'{"a": 1, "a": 2}', ProviderReason.RESPONSE_NOT_JSON),
        (b'{"a": NaN}', ProviderReason.RESPONSE_NOT_JSON),
        (b'{"a": Infinity}', ProviderReason.RESPONSE_NOT_JSON),
        (b'{"a": "\xff"}', ProviderReason.RESPONSE_NOT_JSON),
        (b"", ProviderReason.RESPONSE_NOT_JSON),
        (b"[1, 2]", ProviderReason.RESPONSE_SCHEMA),
        (b'"text"', ProviderReason.RESPONSE_SCHEMA),
        (b'{"a":' + b"[" * 40 + b"]" * 40 + b"}", ProviderReason.RESPONSE_SCHEMA),
        (b"[" * 100_000 + b"]" * 100_000, ProviderReason.RESPONSE_NOT_JSON),
    ],
)
def test_parse_json_object_is_strict(raw: bytes, reason: ProviderReason) -> None:
    with pytest.raises(ProviderError) as info:
        parse_json_object(raw)
    assert info.value.reason is reason
    assert info.value.__context__ is None


@given(st.binary(max_size=200))
def test_parse_json_object_never_leaks_other_errors(raw: bytes) -> None:
    try:
        value = parse_json_object(raw)
    except ProviderError as error:
        assert error.reason in (ProviderReason.RESPONSE_NOT_JSON, ProviderReason.RESPONSE_SCHEMA)
    else:
        assert isinstance(value, dict)


def test_check_answer_text_rejects_lone_surrogate_without_chaining() -> None:
    with pytest.raises(ProviderError) as info:
        check_answer_text("Antwort \udc80")
    assert info.value.reason is ProviderReason.RESPONSE_SCHEMA
    assert info.value.__context__ is None


def test_check_answer_text_size_bound() -> None:
    assert check_answer_text("A" * provider_http.MAX_RESPONSE_CHARS)
    with pytest.raises(ProviderError) as info:
        check_answer_text("A" * (provider_http.MAX_RESPONSE_CHARS + 1))
    assert info.value.reason is ProviderReason.RESPONSE_TOO_LARGE
