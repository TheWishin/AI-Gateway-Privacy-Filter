"""A client that closes the connection while its request body is read (review of PR #57).

Starlette raises ``ClientDisconnect`` when the server returns ``http.disconnect`` during the body
read. That is no failure of the gateway: no response (none can reach the client), one INFO line
``client_disconnected`` with the request id only, ``request_done`` with status 0, and never ERROR
``unexpected_error``. Near misses still fail closed with 503 and the existing log line.

The in-process tests drive the app over raw ASGI the way uvicorn 0.55 (h11, ASGI HTTP 2.3) does:
``TestClient`` always delivers the whole body before the app reads it. The real-server tests
start the gateway as ``gateway-demo`` does, in a child process on 127.0.0.1, and close a socket
before the announced body is complete. Synthetic data only.
"""

from __future__ import annotations

import asyncio
import http.client
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.platform.config import Settings
from starlette.background import BackgroundTask
from starlette.requests import ClientDisconnect, Request
from starlette.types import Message

from tests.conftest import TEST_ENV, assert_not_logged

#: Synthetic password fragment: part of a body that never arrives complete.
PARTIAL_PASSWORD = "test-only-partial-0001"
PARTIAL_BODY = b'{"password": "' + PARTIAL_PASSWORD.encode()
#: More than ``PARTIAL_BODY``: the body stays incomplete.
ANNOUNCED_LENGTH = 60
LOGIN_PATH = "/api/v1/auth/login"
LOGIN_HEADERS = [
    (b"host", b"127.0.0.1"),
    (b"content-type", b"application/json"),
    (b"content-length", str(ANNOUNCED_LENGTH).encode()),
]
DISCONNECT: Message = {"type": "http.disconnect"}
#: Synthetic marker that must never show up in a response or a log record.
CONTENT = "test-only-content-0001"
#: Attributes every log record has; anything else came in through ``extra``.
STANDARD_RECORD_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


def body_part(data: bytes) -> Message:
    return {"type": "http.request", "body": data, "more_body": True}


class FakeServer:
    """One request served the way uvicorn's h11 protocol serves it. ``receive`` hands out the
    scripted messages in order; a scripted ``http.disconnect`` is returned again on every later
    call, and once the response is complete every call returns ``http.disconnect`` (uvicorn
    does that although the client may still be connected). ``send`` records every message."""

    def __init__(self, *incoming: Message) -> None:
        self.incoming = list(incoming)
        self.sent: list[Message] = []
        self.response_complete = False

    async def receive(self) -> Message:
        if self.response_complete:
            return DISCONNECT
        if not self.incoming:
            raise AssertionError("the app waits for a message the test did not script")
        if self.incoming[0]["type"] == "http.disconnect":
            return self.incoming[0]
        return self.incoming.pop(0)

    async def send(self, message: Message) -> None:
        self.sent.append(message)
        if message["type"] == "http.response.body" and not message.get("more_body", False):
            self.response_complete = True

    def serve(self, app: FastAPI, path: str, headers: list[tuple[bytes, bytes]]) -> None:
        scope: dict[str, Any] = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": headers,
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8080),
        }
        asyncio.run(asyncio.wait_for(app(scope, self.receive, self.send), timeout=10))

    @property
    def statuses(self) -> list[int]:
        return [m["status"] for m in self.sent if m["type"] == "http.response.start"]

    def json_body(self) -> Any:
        body = b"".join(m.get("body", b"") for m in self.sent if m["type"] == "http.response.body")
        return json.loads(body)


async def _raises_client_disconnect() -> None:
    # Application code, not the server: the client is still connected and waits for an answer.
    raise ClientDisconnect


async def _fails_after_the_client_left(request: Request) -> None:
    try:
        await request.body()
    except ClientDisconnect:
        raise RuntimeError(CONTENT) from None


async def _reads_the_body_after_the_response(request: Request) -> JSONResponse:
    # The background task runs once the response is complete; uvicorn then answers every
    # ``receive`` with ``http.disconnect`` although the client is still connected.
    return JSONResponse({"ok": True}, background=BackgroundTask(request.body))


@pytest.fixture
def app(settings: Settings, bare_services: Services) -> FastAPI:
    app = create_app(settings, services=bare_services)
    app.add_api_route("/test/client-disconnect", _raises_client_disconnect, methods=["POST"])
    app.add_api_route("/test/after-client-left", _fails_after_the_client_left, methods=["POST"])
    app.add_api_route("/test/late-read", _reads_the_body_after_the_response, methods=["POST"])
    return app


def records(caplog: pytest.LogCaptureFixture, event: str) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.getMessage() == event]


def extra_fields(record: logging.LogRecord) -> dict[str, Any]:
    return {k: v for k, v in vars(record).items() if k not in STANDARD_RECORD_ATTRIBUTES}


def unexpected_error_type(caplog: pytest.LogCaptureFixture) -> str:
    (error,) = records(caplog, "unexpected_error")
    assert (error.name, error.levelno) == ("gateway.errors", logging.ERROR)
    return str(error.__dict__["error_type"])


@pytest.mark.parametrize(
    "incoming",
    [
        pytest.param([body_part(PARTIAL_BODY), DISCONNECT], id="after part of the body"),
        pytest.param([DISCONNECT], id="before any of the body"),
    ],
)
def test_client_gone_while_the_body_is_read_is_no_error(
    app: FastAPI, caplog: pytest.LogCaptureFixture, incoming: list[Message]
) -> None:
    caplog.set_level(logging.DEBUG)
    server = FakeServer(*incoming)
    server.serve(app, LOGIN_PATH, LOGIN_HEADERS)
    # No response: none can reach a client that is gone.
    assert server.sent == []
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    (gone,) = records(caplog, "client_disconnected")
    assert (gone.name, gone.levelno, gone.args) == ("gateway.access", logging.INFO, ())
    assert list(extra_fields(gone)) == ["request_id"]
    (done,) = records(caplog, "request_done")
    assert done.__dict__["status"] == 0
    assert done.__dict__["request_id"] == gone.__dict__["request_id"]
    assert str(gone.__dict__["request_id"]).startswith("req_")
    assert_not_logged(caplog, PARTIAL_PASSWORD)


def test_client_disconnect_without_a_disconnect_from_the_server_fails_closed(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    """The exception alone proves nothing: the client still waits, so it gets the 503."""
    caplog.set_level(logging.INFO)
    server = FakeServer()
    server.serve(app, "/test/client-disconnect", [(b"host", b"127.0.0.1")])
    assert server.statuses == [503]
    assert server.json_body()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    assert unexpected_error_type(caplog) == "ClientDisconnect"
    assert records(caplog, "client_disconnected") == []


def test_another_failure_after_the_client_left_stays_an_error(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    server = FakeServer(body_part(PARTIAL_BODY), DISCONNECT)
    server.serve(app, "/test/after-client-left", LOGIN_HEADERS)
    # Fail closed as before: the 503 is sent (uvicorn drops it, the client is gone).
    assert server.statuses == [503]
    assert unexpected_error_type(caplog) == "RuntimeError"
    assert records(caplog, "client_disconnected") == []
    assert_not_logged(caplog, CONTENT, PARTIAL_PASSWORD)


def test_disconnect_after_the_response_began_does_not_count(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    """``http.disconnect`` after a complete response says nothing about the client: a body read
    in a background task that ends with ``ClientDisconnect`` stays ERROR ``unexpected_error``."""
    caplog.set_level(logging.INFO)
    server = FakeServer()
    server.serve(app, "/test/late-read", LOGIN_HEADERS)
    assert server.statuses == [200]  # the answer was complete; no second response
    assert unexpected_error_type(caplog) == "ClientDisconnect"
    assert records(caplog, "client_disconnected") == []
    (done,) = records(caplog, "request_done")
    assert done.__dict__["status"] == 200


# Real server in a child process ---------------------------------------------------------------

#: Start and shutdown take a few seconds; generous for a busy CI machine.
WAIT_SECONDS = 60.0
#: Starts the gateway as the console script ``gateway-demo`` does.
RUN = "from gateway.main import run; run()"
#: A login that announces more body than it sends.
PARTIAL_LOGIN = (
    f"POST {LOGIN_PATH} HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
    f"Content-Length: {ANNOUNCED_LENGTH}\r\n\r\n"
).encode() + PARTIAL_BODY


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def start_gateway(tmp_path: Path, port: int, stderr: IO[bytes]) -> subprocess.Popen[bytes]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GATEWAY_")}
    env.update(
        TEST_ENV,
        GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"),
        GATEWAY_PORT=str(port),
    )
    return subprocess.Popen(  # noqa: S603 - the test interpreter with a fixed script
        [sys.executable, "-c", RUN],
        cwd=tmp_path,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=stderr,
    )


def wait_until(condition: Callable[[], bool], child: subprocess.Popen[bytes], what: str) -> None:
    """Wait for ``condition()`` while the child runs."""
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition():
        assert child.poll() is None, f"the gateway ended before {what}"
        assert time.monotonic() < deadline, f"no {what}"
        time.sleep(0.02)


def stop(child: subprocess.Popen[bytes]) -> None:
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def read_output(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def leave_halfway(port: int, pause_s: float) -> None:
    """Send ``PARTIAL_LOGIN``, wait ``pause_s`` and close the connection."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as client:
        client.sendall(PARTIAL_LOGIN)
        time.sleep(pause_s)


def test_real_server_logs_no_error_when_the_client_leaves_during_the_body(
    tmp_path: Path,
) -> None:
    port = free_port()
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, port, stderr)
    try:
        wait_until(lambda: port_open(port), child, "open port")
        leave_halfway(port, 0.0)  # gone before the login reads the body
        leave_halfway(port, 0.5)  # gone while the login waits for the rest of the body
        wait_until(
            lambda: read_output(stderr_path).count("request_done") == 2, child, "request_done"
        )
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request("GET", "/health/live")
            assert connection.getresponse().status == 200  # still serving
        finally:
            connection.close()
    finally:
        stop(child)
    output = read_output(stderr_path)
    assert "ERROR" not in output, output
    assert "Traceback" not in output, output
    assert output.count("INFO gateway.access client_disconnected") == 2, output
    assert PARTIAL_PASSWORD not in output


@pytest.mark.skipif(
    sys.platform == "win32", reason="on Windows, SIGTERM from outside ends a process at once"
)
def test_real_server_logs_no_error_when_the_client_leaves_during_the_shutdown(
    tmp_path: Path,
) -> None:
    """SIGTERM, then Ctrl+C while uvicorn waits for the open login, then the client closes."""
    port = free_port()
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, port, stderr)
    client = None
    try:
        wait_until(lambda: port_open(port), child, "open port")
        client = socket.create_connection(("127.0.0.1", port), timeout=5)
        client.sendall(PARTIAL_LOGIN)
        time.sleep(0.5)  # the login now waits for the rest of the body
        child.send_signal(signal.SIGTERM)
        waiting = "Waiting for connections to close."
        wait_until(lambda: waiting in read_output(stderr_path), child, waiting)
        child.send_signal(signal.SIGINT)  # uvicorn: "CTRL+C to force quit"
        time.sleep(0.5)  # uvicorn stops waiting; asyncio still waits for the open connection
        client.close()
        client = None
        child.wait(timeout=WAIT_SECONDS)
    finally:
        if client is not None:
            client.close()
        stop(child)
    output = read_output(stderr_path)
    assert "ERROR" not in output, output
    assert "Traceback" not in output, output
    assert output.count("INFO gateway.access client_disconnected") == 1, output
