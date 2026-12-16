"""Host allowlist before routing (auth-web-02): a page that rebinds its own DNS name to
127.0.0.1 must not reach login, session or health routes. Synthetic values only."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.platform.config import Settings, load_settings
from gateway.platform.errors import MESSAGES, ErrorCode
from gateway.platform.middleware import CONTENT_SECURITY_POLICY
from starlette.types import Message

from tests.conftest import TEST_ENV
from tests.integration.control_plane.fakes import FakeClock, FakeStores

PASSWORD = TEST_ENV["GATEWAY_ADMIN_PASSWORD"]
REBIND_HOST = "rebind.attacker.example:8080"
ROUTES = [
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/me"),
    ("GET", "/health/live"),
    ("GET", "/health/ready"),
    ("GET", "/v1/models"),
    ("POST", "/v1/chat/completions"),
    ("GET", "/"),
]


def _services(settings: Settings, clock: FakeClock) -> Services:
    return Services(
        settings=settings,
        secrets=InMemoryProviderSecrets(),
        stores=FakeStores.build(clock, b"test-only-pepper-for-fakes-000001").container(),
        clock=clock,
    )


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(datetime(2026, 12, 15, 9, 0, tzinfo=UTC))


@pytest.fixture
def services(settings: Settings, clock: FakeClock) -> Services:
    return _services(settings, clock)


@pytest.fixture
def app(settings: Settings, services: Services) -> FastAPI:
    return create_app(settings, services=services)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _assert_refused(response: Any) -> None:
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "INVALID_REQUEST"
    assert error["message"] == MESSAGES[ErrorCode.INVALID_REQUEST]
    assert error["details"] == {"reason": "INVALID_VALUE"}
    assert error["request_id"] == response.headers["x-request-id"]
    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    assert "rebind" not in response.text


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_foreign_host_is_refused_before_routing(client: TestClient, method: str, path: str) -> None:
    response = client.request(
        method, path, json={"password": PASSWORD}, headers={"Host": REBIND_HOST}
    )
    _assert_refused(response)


def test_rebinding_login_creates_no_session_and_is_not_counted(
    client: TestClient, services: Services, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    for _ in range(12):  # more than the per-client window of 10
        response = client.post(
            "/api/v1/auth/login", json={"password": PASSWORD}, headers={"Host": REBIND_HOST}
        )
        _assert_refused(response)
    assert services.control.sessions.count() == 0
    me = client.get("/api/v1/me", headers={"Host": REBIND_HOST})
    _assert_refused(me)
    assert client.post("/api/v1/auth/login", json={"password": PASSWORD}).status_code == 200
    assert "host_not_allowed" in caplog.text
    assert "rebind" not in caplog.text
    assert all("rebind" not in str(vars(record)) for record in caplog.records)


@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1:8080",
        "127.0.0.1",
        "localhost:5173",
        "LOCALHOST:8080",
        "localhost.:8080",
        "[::1]:8080",
        "[::1]",
        "testserver",  # test settings only
    ],
)
def test_loopback_names_with_any_port_are_served(client: TestClient, host: str) -> None:
    response = client.get("/health/live", headers={"Host": host})
    assert response.status_code == 200


@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1.attacker.example",
        "evil.example",
        "169.254.169.254",
        "127.0.0.2:8080",
        "[::2]:8080",
        "::1",
        "127.0.0.1:99999",
        "127.0.0.1:8080:8080",
        "[::1",
        "x" * 200,
    ],
)
def test_other_hosts_are_refused(client: TestClient, host: str) -> None:
    _assert_refused(client.get("/health/live", headers={"Host": host}))


def test_production_default_refuses_the_test_client_host(tmp_path: Path, clock: FakeClock) -> None:
    """Without GATEWAY_ALLOWED_HOSTS only loopback names are served: TestClient's own host
    ``testserver`` gets 400, 127.0.0.1 with any port is served."""
    env = {k: v for k, v in TEST_ENV.items() if k != "GATEWAY_ALLOWED_HOSTS"}
    settings = load_settings(dict(env, GATEWAY_DATABASE_PATH=str(tmp_path / "x.sqlite3")))
    app = create_app(settings, services=_services(settings, clock))
    with TestClient(app, raise_server_exceptions=False) as client:
        _assert_refused(client.get("/health/live"))
    with TestClient(app, base_url="http://127.0.0.1:8080") as client:
        assert client.get("/health/live").status_code == 200
        login = client.post("/api/v1/auth/login", json={"password": PASSWORD})
        assert login.status_code == 200
        assert client.get("/api/v1/me").status_code == 200


def test_configured_extra_name_is_served(tmp_path: Path, clock: FakeClock) -> None:
    settings = load_settings(
        dict(
            TEST_ENV,
            GATEWAY_ALLOWED_HOSTS="gateway.localhost",
            GATEWAY_DATABASE_PATH=str(tmp_path / "x.sqlite3"),
        )
    )
    app = create_app(settings, services=_services(settings, clock))
    with TestClient(app, base_url="http://gateway.localhost:8080") as client:
        assert client.get("/health/live").status_code == 200
    with TestClient(app, raise_server_exceptions=False) as client:
        _assert_refused(client.get("/health/live"))  # testserver is no longer named


def _call(app: FastAPI, headers: list[tuple[bytes, bytes]]) -> tuple[int, dict[str, Any]]:
    """Raw ASGI request: TestClient always sends exactly one Host header."""
    messages: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/health/live",
        "raw_path": b"/health/live",
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8080),
    }
    asyncio.run(app(scope, receive, send))
    start = next(m for m in messages if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return start["status"], json.loads(body)


def test_missing_host_header_is_refused(app: FastAPI) -> None:
    status, body = _call(app, [(b"accept", b"application/json")])
    assert status == 400
    assert body["error"]["code"] == "INVALID_REQUEST"


def test_repeated_host_header_is_refused(app: FastAPI) -> None:
    status, _ = _call(app, [(b"host", b"127.0.0.1:8080"), (b"host", b"127.0.0.1:8080")])
    assert status == 400
    status, _ = _call(app, [(b"host", b"127.0.0.1:8080")])
    assert status == 200


def test_websocket_with_foreign_host_is_closed(app: FastAPI) -> None:
    messages: list[Message] = []

    async def receive() -> Message:
        return {"type": "websocket.connect"}

    async def send(message: Message) -> None:
        messages.append(message)

    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "path": "/ws",
        "raw_path": b"/ws",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", REBIND_HOST.encode())],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8080),
        "subprotocols": [],
    }
    asyncio.run(app(scope, receive, send))
    assert messages == [{"type": "websocket.close", "code": 1008}]
