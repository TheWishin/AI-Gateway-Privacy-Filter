"""Error paths of the app skeleton (review of PR #4): unexpected exceptions, HTTPException
mapping, strict body reading and clients that go away halfway. Every error carries the envelope,
the request id and the security headers, and no log line carries request content."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterator
from contextlib import suppress
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.testclient import TestClient
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.platform.config import Settings
from gateway.platform.middleware import CONTENT_SECURITY_POLICY
from gateway.platform.strict_json import read_json_body
from starlette.background import BackgroundTask
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import ClientDisconnect, Request
from starlette.types import Message

#: Synthetic content that must never show up in a response or a log record.
CONTENT = "Anna Muster CH93 0076 2011 6238 5295 7"


def _boom() -> None:
    raise RuntimeError(CONTENT)


def _os_error() -> None:
    raise OSError(CONTENT)


def _http_error(status: int) -> None:
    headers = {"WWW-Authenticate": "Bearer", "X-Debug": CONTENT}
    raise StarletteHTTPException(status_code=status, headers=headers)


def _broken_stream() -> StreamingResponse:
    def chunks() -> Iterator[bytes]:
        yield b"partial"
        raise ValueError(CONTENT)

    return StreamingResponse(chunks(), media_type="text/plain")


def _stream_os_error() -> StreamingResponse:
    def chunks() -> Iterator[bytes]:
        yield b"first"
        raise OSError(CONTENT)

    return StreamingResponse(chunks(), media_type="text/plain")


def _stream_then_claims_disconnect() -> StreamingResponse:
    def chunks() -> Iterator[bytes]:
        yield b"first"

    def claim() -> None:
        raise ClientDisconnect

    return StreamingResponse(chunks(), media_type="text/plain", background=BackgroundTask(claim))


async def _answers_then_reads_body(request: Request) -> JSONResponse:
    async def read_body() -> None:
        await request.body()

    return JSONResponse({"ok": True}, background=BackgroundTask(read_body))


async def _claims_disconnect(request: Request) -> None:
    await request.body()
    raise ClientDisconnect


async def _fails_after_disconnect(request: Request, kind: str) -> None:
    with suppress(ClientDisconnect):
        await request.body()
    # Not inside an ``except``: ``__context__`` stays empty, so only the exception type decides.
    if kind == "os":
        raise OSError(CONTENT)
    raise RuntimeError(CONTENT)


async def _reads_body_after_failure(request: Request, where: str) -> None:
    """Fails, then reads the body while the failure is being handled."""
    if where == "finally":
        try:
            _boom()
        finally:
            await request.body()
    try:
        _boom()
    except RuntimeError:
        await request.body()
        raise


async def _json_echo(request: Request) -> dict[str, object]:
    body = await read_json_body(request)
    return {"keys": len(body) if isinstance(body, dict) else 0}


@pytest.fixture
def app(settings: Settings, bare_services: Services) -> FastAPI:
    app = create_app(settings, services=bare_services)
    app.add_api_route("/test/boom", _boom)
    app.add_api_route("/test/os-error", _os_error)
    app.add_api_route("/test/http/{status}", _http_error)
    app.add_api_route("/test/stream", _broken_stream)
    app.add_api_route("/test/stream/os-error", _stream_os_error)
    app.add_api_route("/test/stream/then-disconnect", _stream_then_claims_disconnect)
    app.add_api_route("/test/answer-then-read", _answers_then_reads_body, methods=["POST"])
    app.add_api_route("/test/claims-disconnect", _claims_disconnect, methods=["POST"])
    app.add_api_route(
        "/test/fails-after-disconnect/{kind}", _fails_after_disconnect, methods=["POST"]
    )
    app.add_api_route(
        "/test/reads-body-after-failure/{where}", _reads_body_after_failure, methods=["POST"]
    )
    app.add_api_route("/test/json", _json_echo, methods=["POST"])
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # Default ``raise_server_exceptions=True``: an exception escaping the app fails the test.
    with TestClient(app) as test_client:
        yield test_client


#: Attributes every log record has; anything else came in through ``extra``.
STANDARD_RECORD_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


def _extra_fields(record: logging.LogRecord) -> list[str]:
    return [key for key in vars(record) if key not in STANDARD_RECORD_ATTRIBUTES]


def _assert_no_content_logged(caplog: pytest.LogCaptureFixture) -> None:
    for record in caplog.records:
        assert record.exc_info is None
        assert CONTENT not in record.getMessage()
        assert all(CONTENT not in str(value) for value in vars(record).values())


def _assert_envelope(response_headers: dict[str, str], body: dict[str, object]) -> None:
    error = body["error"]
    assert isinstance(error, dict)
    assert error["request_id"] == response_headers["x-request-id"]
    assert response_headers["x-request-id"].startswith("req_")
    assert response_headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert response_headers["x-content-type-options"] == "nosniff"
    assert response_headers["cache-control"] == "no-store"
    assert response_headers["x-should-retry"] == "false"


def test_unhandled_exception_is_answered_fail_closed(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    response = client.get("/test/boom")
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "PRIVACY_UNAVAILABLE"
    _assert_envelope(dict(response.headers), body)
    assert CONTENT not in response.text
    errors = [r for r in caplog.records if r.getMessage() == "unexpected_error"]
    assert len(errors) == 1
    assert errors[0].__dict__["error_type"] == "RuntimeError"
    assert errors[0].__dict__["request_id"] == response.headers["x-request-id"]
    assert errors[0].__dict__["error_origin"].startswith("test_error_paths.py:")
    access = [r for r in caplog.records if r.getMessage() == "request_done"]
    assert access[0].__dict__["status"] == 503
    _assert_no_content_logged(caplog)


def test_exception_after_response_start_is_not_reraised(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    response = client.get("/test/stream")
    # The answer had already started; it is cut off, never completed with an error body.
    assert response.status_code == 200
    assert CONTENT not in response.text
    assert [r.__dict__["error_type"] for r in caplog.records if r.name == "gateway.errors"] == [
        "ValueError"
    ]
    _assert_no_content_logged(caplog)


def test_http_5xx_is_reported_as_privacy_unavailable(client: TestClient) -> None:
    response = client.get("/test/http/500")
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "PRIVACY_UNAVAILABLE"
    _assert_envelope(dict(response.headers), body)


@pytest.mark.parametrize(
    ("status", "code"),
    [(401, "UNAUTHENTICATED"), (415, "INVALID_REQUEST"), (418, "INVALID_REQUEST")],
)
def test_http_4xx_mapping_and_header_allowlist(client: TestClient, status: int, code: str) -> None:
    response = client.get(f"/test/http/{status}")
    assert response.status_code == (400 if status == 418 else status)
    assert response.json()["error"]["code"] == code
    assert response.headers["www-authenticate"] == "Bearer"
    assert "x-debug" not in response.headers
    assert CONTENT not in response.text


def test_method_not_allowed_keeps_allow_header(client: TestClient) -> None:
    response = client.post("/health/live")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert response.headers["allow"] == "GET"


@pytest.mark.parametrize(
    "content_type",
    ["application/json; charset=latin-1", "text/plain", "application/json; charset=utf-16"],
)
def test_json_body_needs_utf8_json_content_type(client: TestClient, content_type: str) -> None:
    response = client.post(
        "/test/json", content=b'{"a": 1}', headers={"content-type": content_type}
    )
    assert response.status_code == 415
    assert response.json()["error"]["details"] == {"reason": "UNSUPPORTED_FEATURE"}


@pytest.mark.parametrize(
    "content_type",
    ["application/json", "application/json; charset=UTF-8", 'application/json;charset="utf-8"'],
)
def test_json_body_accepts_utf8(client: TestClient, content_type: str) -> None:
    response = client.post(
        "/test/json", content=b'{"a": 1}', headers={"content-type": content_type}
    )
    assert response.status_code == 200
    assert response.json() == {"keys": 1}


@pytest.mark.parametrize(
    "raw", [b'{"a": 1e999}', b'{"a": -1e999}', b'{"a": "\\ud800"}', b'{"\\udc00": 1}']
)
def test_json_body_rejects_non_finite_numbers_and_lone_surrogates(
    client: TestClient, raw: bytes
) -> None:
    response = client.post("/test/json", content=raw, headers={"content-type": "application/json"})
    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"reason": "MALFORMED_JSON"}


def _scope(
    method: str, path: str, *, spec_version: str = "2.3", chunked: bool = False
) -> dict[str, Any]:
    """Raw ASGI scope for what TestClient cannot drive: a client that goes away halfway, a
    server that answers ``receive`` with ``http.disconnect`` once the answer is complete even if
    the body was never handed out, and ASGI HTTP 2.4 (TestClient sends no
    ``asgi.spec_version``, so Starlette takes its pre-2.4 path). The default is 2.3, the version
    uvicorn 0.55 speaks. The body is announced with ``Content-Length: 200``, or ``chunked``
    without a length."""
    framing = (b"transfer-encoding", b"chunked") if chunked else (b"content-length", b"200")
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": spec_version},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8080"), (b"content-type", b"application/json"), framing],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8080),
    }


def _send_partial_body(
    app: FastAPI, path: str, *, half_body: bool = True, chunked: bool = False
) -> list[Message]:
    """POST whose client goes away before the body is complete (closed tab, timeout, lost
    network). With ``half_body`` the app gets part of the body first. Without it
    ``http.disconnect`` is the first message: uvicorn answers so once the client is gone, even if
    part of the body had arrived. Returns what the app sent back."""
    sent: list[Message] = []
    part: Message = {
        "type": "http.request",
        "body": f'{{"password": "{CONTENT}'.encode(),
        "more_body": True,
    }
    incoming: list[Message] = [*([part] if half_body else []), {"type": "http.disconnect"}]

    async def receive() -> Message:
        return incoming.pop(0) if incoming else {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(app(_scope("POST", path, chunked=chunked), receive, send))
    return sent


def _answer_staying_client(app: FastAPI, method: str, path: str) -> tuple[list[Message], int]:
    """Request whose client stays connected, served as uvicorn serves it: the first ``receive``
    before the answer is complete gets the body, every ``receive`` once the answer is complete
    gets ``http.disconnect``. A stall fails as ``TimeoutError`` instead of hanging the run.
    Returns what the app sent back and how many ``http.disconnect`` it was given."""
    sent: list[Message] = []
    disconnects = 0

    async def exchange() -> None:
        complete = asyncio.Event()
        body_given = False

        async def receive() -> Message:
            nonlocal body_given, disconnects
            if not complete.is_set() and not body_given:
                body_given = True
                return {"type": "http.request", "body": b"{}", "more_body": False}
            await complete.wait()
            disconnects += 1
            return {"type": "http.disconnect"}

        async def send(message: Message) -> None:
            sent.append(message)
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                complete.set()

        async with asyncio.timeout(5):
            await app(_scope(method, path), receive, send)

    asyncio.run(exchange())
    return sent, disconnects


def _assert_client_disconnect_logged(caplog: pytest.LogCaptureFixture) -> None:
    """One INFO line ``client_disconnected`` with the request id, status 0 in ``request_done``,
    no warning, no error, no content: a client that goes away is no failure of the gateway."""
    # asyncio's debug mode (python -X dev) warns about slow event loop steps.
    warnings = [r for r in caplog.records if r.levelno >= logging.WARNING and r.name != "asyncio"]
    assert [r.getMessage() for r in warnings] == []
    gone = [r for r in caplog.records if r.getMessage() == "client_disconnected"]
    done = [r for r in caplog.records if r.getMessage() == "request_done"]
    assert len(gone) == 1
    assert len(done) == 1
    assert gone[0].name == "gateway.access"
    assert gone[0].levelno == logging.INFO
    # Metadata only (INV-14): the request id is the line's single field, no arguments.
    assert gone[0].args == ()
    assert _extra_fields(gone[0]) == ["request_id"]
    assert gone[0].__dict__["request_id"] == done[0].__dict__["request_id"]
    assert done[0].__dict__["request_id"].startswith("req_")
    assert done[0].__dict__["status"] == 0
    _assert_no_content_logged(caplog)


def _assert_failure_logged(caplog: pytest.LogCaptureFixture, error_type: str) -> None:
    errors = [r for r in caplog.records if r.getMessage() == "unexpected_error"]
    assert [r.__dict__["error_type"] for r in errors] == [error_type]
    assert not [r for r in caplog.records if r.getMessage() == "client_disconnected"]
    _assert_no_content_logged(caplog)


@pytest.mark.parametrize("chunked", [False, True], ids=["length", "chunked"])
@pytest.mark.parametrize("half_body", [True, False], ids=["half-body", "no-body"])
@pytest.mark.parametrize("path", ["/test/json", "/api/v1/auth/login"], ids=["json", "login"])
def test_client_gone_mid_body_is_no_error(
    app: FastAPI, caplog: pytest.LogCaptureFixture, path: str, half_body: bool, chunked: bool
) -> None:
    """A test route with ``read_json_body`` and the real login route, which checks origin,
    content type and its throttle before it reads the body."""
    caplog.set_level(logging.INFO)
    sent = _send_partial_body(app, path, half_body=half_body, chunked=chunked)
    # No answer can reach the client any more: none is sent.
    assert sent == []
    _assert_client_disconnect_logged(caplog)


def test_os_error_of_the_app_stays_a_failure(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """An ``OSError`` of the gateway itself, a full disk for example, is answered fail closed as
    before."""
    caplog.set_level(logging.INFO)
    response = client.get("/test/os-error")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    _assert_failure_logged(caplog, "OSError")


def test_os_error_of_a_stream_is_no_disconnect(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    """From ASGI HTTP 2.4 on, Starlette turns every ``OSError`` while streaming into
    ``ClientDisconnect``, also one of the gateway's own stream. The client is still there, so the
    server reports no disconnect and it stays a failure."""
    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    caplog.set_level(logging.INFO)
    asyncio.run(app(_scope("GET", "/test/stream/os-error", spec_version="2.4"), receive, send))
    # The answer had already started; it stays cut off, as before.
    assert [message["type"] for message in sent] == ["http.response.start", "http.response.body"]
    done = [r for r in caplog.records if r.getMessage() == "request_done"]
    assert [r.__dict__["status"] for r in done] == [200]
    _assert_failure_logged(caplog, "ClientDisconnect")


def test_client_disconnect_alone_stays_a_failure(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """``ClientDisconnect`` without a disconnect reported by the server is answered fail closed:
    the exception alone does not prove that the client is gone."""
    caplog.set_level(logging.INFO)
    response = client.post(
        "/test/claims-disconnect", content=b"{}", headers={"content-type": "application/json"}
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    _assert_failure_logged(caplog, "ClientDisconnect")


@pytest.mark.parametrize(("kind", "error_type"), [("runtime", "RuntimeError"), ("os", "OSError")])
def test_failure_after_the_client_left_stays_a_failure(
    app: FastAPI, caplog: pytest.LogCaptureFixture, kind: str, error_type: str
) -> None:
    """Only ``ClientDisconnect`` itself is no failure. Any other exception stays an
    ``unexpected_error``, even when the client has already gone."""
    caplog.set_level(logging.INFO)
    sent = _send_partial_body(app, f"/test/fails-after-disconnect/{kind}")
    assert sent[0]["status"] == 503
    _assert_failure_logged(caplog, error_type)


@pytest.mark.parametrize("where", ["except", "finally"])
def test_disconnect_while_a_failure_is_handled_stays_a_failure(
    app: FastAPI, caplog: pytest.LogCaptureFixture, where: str
) -> None:
    """Code that reads the body in an ``except`` or ``finally`` block after a real failure
    gets ``ClientDisconnect`` once the client is gone. That must not hide the failure: it stays
    an ``unexpected_error`` and is answered fail closed."""
    caplog.set_level(logging.INFO)
    sent = _send_partial_body(app, f"/test/reads-body-after-failure/{where}")
    assert sent[0]["status"] == 503
    _assert_failure_logged(caplog, "ClientDisconnect")


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "/test/answer-then-read"), ("GET", "/test/stream/then-disconnect")],
)
def test_client_disconnect_after_the_answer_stays_a_failure(
    app: FastAPI, caplog: pytest.LogCaptureFixture, method: str, path: str
) -> None:
    """Once the answer is complete, servers return ``http.disconnect`` to every further
    ``receive``, and Starlette's listener of a streamed answer reads it, although the client is
    still connected. A ``ClientDisconnect`` after that, from a background task for example,
    stays a failure."""
    caplog.set_level(logging.INFO)
    sent, disconnects = _answer_staying_client(app, method, path)
    assert sent[0]["status"] == 200
    # The background read or Starlette's listener really was given ``http.disconnect``.
    assert disconnects == 1
    _assert_failure_logged(caplog, "ClientDisconnect")
