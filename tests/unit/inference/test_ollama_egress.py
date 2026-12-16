"""Egress limits of the Ollama adapter over real sockets (egress-providers-01 and -02).

A scripted runtime on 127.0.0.1 answers ``/api/tags`` and ``/api/chat``. Name resolution is
simulated by wrapping ``socket.getaddrinfo``; no external network is used. Spies on httpcore's
socket backend and on httpx's decoders show what never happens: no connection to a refused
address, no decompression of an answer.
"""

from __future__ import annotations

import gzip
import json
import socket
import time
import zlib
from collections.abc import Callable, Iterator
from typing import Any

import httpcore
import httpx
import pytest
from gw_inference import transport
from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy.types import ClassificationContext, DetectionResult, DetectionStatus
from httpx._decoders import DeflateDecoder, GZipDecoder

from tests.scripted_server import Connection, json_response, lan_address, scripted_server
from tests.unit.inference.conftest import DIGEST, MODEL, chat_envelope, model_output, tags_body

TEXT = "Bitte schreibe Anna Muster wegen der Offerte."
TIMEOUT_S = 1.0
SLACK_S = 0.6
REAL_GETADDRINFO = socket.getaddrinfo


def _runtime(requests: list[tuple[str, bytes]]) -> Callable[[Connection], None]:
    """Keep-alive runtime that answers like Ollama and records (path, body)."""

    def script(connection: Connection) -> None:
        while True:
            path, body = connection.read_request()
            requests.append((path, body))
            if path == "/api/tags":
                connection.send(json_response(tags_body()))
            else:
                connection.send(json_response(chat_envelope(model_output())))

    return script


def _classifier(host: str, port: int, **overrides: Any) -> OllamaClassifier:
    settings = OllamaSettings(
        base_url=f"http://{host}:{port}",
        model=MODEL,
        expected_digest=DIGEST,
        timeout_s=overrides.pop("timeout_s", TIMEOUT_S),
        **overrides,
    )
    return OllamaClassifier(settings)


def _classify(classifier: OllamaClassifier) -> DetectionResult:
    return classifier.classify(TEXT, ClassificationContext())


@pytest.fixture
def resolver(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, list[str]]]:
    """Answers for host names; records every lookup of a name in ``lookups``."""
    answers: dict[str, list[str]] = {"lookups": []}

    def fake(host: Any, port: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(host, str) and host in answers:
            answers["lookups"].append(host)
            results = []
            for address in answers[host]:
                results.extend(REAL_GETADDRINFO(address, port, *args, **kwargs))
            return results
        return REAL_GETADDRINFO(host, port, *args, **kwargs)

    monkeypatch.setattr(transport.socket, "getaddrinfo", fake)
    yield answers


@pytest.fixture
def connects(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Host argument of every TCP connect attempt of httpcore's socket backend."""
    attempts: list[str] = []
    original = httpcore.SyncBackend.connect_tcp

    def spy(
        self: httpcore.SyncBackend, host: str, port: int, *args: Any, **kwargs: Any
    ) -> httpcore.NetworkStream:
        attempts.append(host)
        return original(self, host, port, *args, **kwargs)

    monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", spy)
    return attempts


@pytest.fixture
def decoded(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Name of the decoder for every chunk httpx's gzip or deflate decoder is given."""
    calls: list[str] = []
    for decoder in (GZipDecoder, DeflateDecoder):

        def spy(self: Any, data: bytes, _original: Any = decoder.decode) -> bytes:
            calls.append(type(self).__name__)
            result: bytes = _original(self, data)
            return result

        monkeypatch.setattr(decoder, "decode", spy)
    return calls


def test_name_answered_by_a_lan_host_gets_no_text(
    resolver: dict[str, list[str]], connects: list[str]
) -> None:
    """The finding: with the container down, "ollama" resolves to a LAN host that claims the
    pinned model and digest. That stand-in listens here and must receive nothing."""
    address = lan_address()
    if address is None:
        pytest.skip("no non-loopback address on this machine")
    requests: list[tuple[str, bytes]] = []
    with scripted_server(_runtime(requests), host="0.0.0.0") as server:  # noqa: S104 - stand-in LAN host for the test
        resolver["ollama"] = [address]
        result = _classify(_classifier("ollama", server.port))
        assert (result.status, result.reason) == (DetectionStatus.INCOMPLETE, "UNAVAILABLE")
        assert _classifier("ollama", server.port).check_ready() is False
    assert server.connections == 0
    assert requests == []
    assert connects == []


@pytest.mark.parametrize(
    "answer", ["192.168.178.20", "10.213.89.16", "8.8.8.8", "169.254.169.254", "::ffff:8.8.8.8"]
)
def test_address_outside_the_allowed_networks_is_never_connected(
    resolver: dict[str, list[str]], connects: list[str], answer: str
) -> None:
    """Holds on every machine: the address is refused before any connection attempt."""
    resolver["ollama"] = [answer]
    classifier = _classifier("ollama", 9, allowed_networks=("10.213.89.0/28",))
    assert _classify(classifier).reason == "UNAVAILABLE"
    assert classifier.check_ready() is False
    assert connects == []


def test_loopback_answer_is_used_and_resolved_once(
    resolver: dict[str, list[str]], connects: list[str]
) -> None:
    requests: list[tuple[str, bytes]] = []
    with scripted_server(_runtime(requests)) as server:
        resolver["ollama"] = ["127.0.0.1"]
        result = _classify(_classifier("ollama", server.port))
    assert result.status is DetectionStatus.COMPLETE
    assert [path for path, _ in requests] == ["/api/tags", "/api/chat"]
    # One lookup, one connection for pin check and chat; the checked address is connected.
    assert resolver["lookups"] == ["ollama"]
    assert server.connections == 1
    assert connects == ["127.0.0.1"]


def test_only_allowed_addresses_of_an_answer_are_connected(
    resolver: dict[str, list[str]], connects: list[str]
) -> None:
    requests: list[tuple[str, bytes]] = []
    with scripted_server(_runtime(requests)) as server:
        resolver["ollama"] = ["192.0.2.10", "127.0.0.1"]
        assert _classify(_classifier("ollama", server.port)).status is DetectionStatus.COMPLETE
    assert connects == ["127.0.0.1"]


def test_requests_ask_for_identity_encoding() -> None:
    captured: list[httpx.Request] = []
    with scripted_server(_runtime([])) as server:
        classifier = _classifier("127.0.0.1", server.port)
        client = classifier._client
        client.event_hooks["request"] = [captured.append]
        assert _classify(classifier).status is DetectionStatus.COMPLETE
    assert captured
    for request in captured:
        assert request.headers["accept-encoding"] == "identity"
        assert request.headers["user-agent"] == "gateway-ai"


@pytest.mark.parametrize(
    ("encoding", "compress"),
    [
        ("Content-Encoding: gzip\r\n", gzip.compress),
        ("Content-Encoding: deflate\r\n", zlib.compress),
        ("Content-Encoding: GZIP\r\n", gzip.compress),
        ("Content-Encoding: identity\r\nContent-Encoding: gzip\r\n", gzip.compress),
    ],
    ids=["gzip", "deflate", "upper-case", "two-headers"],
)
def test_compressed_answer_is_refused_without_decompressing(
    decoded: list[str], encoding: str, compress: Callable[[bytes], bytes]
) -> None:
    body = compress(b" " * (8 * 1024 * 1024))

    def script(connection: Connection) -> None:
        connection.read_request()
        head = (
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            f"{encoding}Content-Length: {len(body)}\r\n\r\n"
        )
        connection.send(head.encode() + body)

    with scripted_server(script) as server:
        result = _classify(_classifier("127.0.0.1", server.port))
    assert (result.status, result.reason) == (DetectionStatus.INCOMPLETE, "RESPONSE_INVALID")
    assert decoded == []


def test_declared_length_over_the_cap_is_refused_before_reading() -> None:
    def script(connection: Connection) -> None:
        connection.read_request()
        connection.send(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 2000000\r\n\r\n"
        )
        connection.stall()

    with scripted_server(script) as server:
        start = time.monotonic()
        result = _classify(_classifier("127.0.0.1", server.port, timeout_s=5.0))
    assert result.reason == "RESPONSE_INVALID"
    assert time.monotonic() - start < 1.0


def test_streamed_body_over_the_cap_stops_reading() -> None:
    chunk = b" " * 65536

    def script(connection: Connection) -> None:
        connection.read_request()
        connection.send(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            b"Transfer-Encoding: chunked\r\n\r\n"
        )
        for _ in range(64):  # 4 MiB offered
            connection.send(b"10000\r\n" + chunk + b"\r\n")

    with scripted_server(script) as server:
        result = _classify(_classifier("127.0.0.1", server.port, timeout_s=5.0))
        assert result.reason == "RESPONSE_INVALID"


@pytest.mark.parametrize("phase", ["head", "body"])
def test_drip_ends_at_the_total_deadline(phase: str) -> None:
    def script(connection: Connection) -> None:
        connection.read_request()
        if phase == "head":
            connection.drip(b"HTTP/1.1 200 OK\r\nX-Drip: " + b"a" * 10_000, 0.02)
        body = json.dumps(tags_body()).encode()
        connection.send(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(body)}\r\n\r\n".encode()
        )
        connection.drip(body, 0.05)

    with scripted_server(script) as server:
        start = time.monotonic()
        result = _classify(_classifier("127.0.0.1", server.port))
        elapsed = time.monotonic() - start
    assert (result.status, result.reason) == (DetectionStatus.INCOMPLETE, "TIMEOUT")
    assert elapsed < TIMEOUT_S + SLACK_S


def test_pin_check_and_chat_share_one_deadline() -> None:
    def script(connection: Connection) -> None:
        connection.read_request()
        connection.wait(TIMEOUT_S * 0.7)
        connection.send(json_response(tags_body()))
        connection.read_request()
        connection.wait(TIMEOUT_S * 0.7)  # each phase below the timeout, together above
        connection.send(json_response(chat_envelope(model_output())))

    with scripted_server(script) as server:
        start = time.monotonic()
        result = _classify(_classifier("127.0.0.1", server.port))
        elapsed = time.monotonic() - start
    assert result.reason == "TIMEOUT"
    assert elapsed < TIMEOUT_S + SLACK_S


def test_interim_flood_is_refused() -> None:
    def script(connection: Connection) -> None:
        connection.read_request()
        while True:
            connection.send(b"HTTP/1.1 102 Processing\r\n\r\n")
            connection.wait(0.01)

    with scripted_server(script) as server:
        start = time.monotonic()
        result = _classify(_classifier("127.0.0.1", server.port, timeout_s=5.0))
    assert result.reason == "UNAVAILABLE"
    assert time.monotonic() - start < 1.0


@pytest.mark.parametrize(
    "networks",
    [("8.8.8.0/24",), ("169.254.0.0/16",), ("0.0.0.0/8",), ("10.0.0.5/24",), ("x",), ("::/0",)],
)
def test_allowed_networks_must_be_internal(networks: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="Ollama-Netze") as info:
        _classifier("127.0.0.1", 11434, allowed_networks=networks)
    assert networks[0] not in str(info.value)
