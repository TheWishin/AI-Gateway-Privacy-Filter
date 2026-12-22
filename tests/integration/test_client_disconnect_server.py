"""A client that closes the connection before the request body is complete, against the real
server: ``gateway-demo`` on 127.0.0.1 in a child process (uvicorn 0.55 with h11).

``test_error_paths.py`` drives the app in process with a stand-in for uvicorn's ``receive``.
These tests check the same chain with uvicorn itself. Once the client is gone, ``receive``
returns ``http.disconnect``, Starlette raises ``ClientDisconnect`` while the login reads its
body, and the gateway logs one INFO line ``client_disconnected`` and nothing at WARNING or
above. That holds during a shutdown as well: after SIGTERM and Ctrl+C uvicorn no longer waits
for open requests, but asyncio still waits for the open connection until the client closes it.

The console format holds no ``extra`` fields, so these tests see levels and event names only.
``test_error_paths.py`` checks the fields, the status 0 in ``request_done`` and that no answer
is sent.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

import pytest

from tests.conftest import TEST_ENV

#: Start and shutdown take a few seconds; generous for a busy CI machine.
WAIT_SECONDS = 60.0
#: Starts the gateway as the console script ``gateway-demo`` does.
RUN = "from gateway.main import run; run()"
#: Message of the control failure below; it must never reach the log.
FAILURE_MARKER = "synthetic-failure-0001"
#: As ``RUN``, with one more route that fails with an unexpected exception: the control that the
#: log check finds an ERROR line when there is one.
RUN_WITH_FAILING_ROUTE = f"""
from gateway import bootstrap, main
create_app = bootstrap.create_app
def fail():
    raise RuntimeError("{FAILURE_MARKER}")
def create_app_with_failing_route(settings, services=None):
    app = create_app(settings, services)
    app.add_api_route("/test/fail", fail)
    return app
bootstrap.create_app = create_app_with_failing_route
main.run()
"""
#: A login that announces 60 bytes of body and sends the first 12 (synthetic, no password).
PARTIAL_LOGIN = (
    b"POST /api/v1/auth/login HTTP/1.1\r\n"
    b"Host: 127.0.0.1\r\n"
    b"Content-Type: application/json\r\n"
    b"Content-Length: 60\r\n"
    b"\r\n"
    b'{"password":'
)
#: A level of WARNING or above in the gateway's format (``LEVEL logger event``) or in uvicorn's
#: own (``LEVEL:``), or a traceback.
PROBLEM = re.compile(r"\b(?:WARNING|ERROR|CRITICAL)\b|Traceback")
CLIENT_DISCONNECTED = "INFO gateway.access client_disconnected"
REQUEST_DONE = "INFO gateway.access request_done"
UNEXPECTED_ERROR = "ERROR gateway.errors unexpected_error"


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


def start_gateway(
    tmp_path: Path, port: int, stderr: IO[bytes], code: str = RUN
) -> subprocess.Popen[bytes]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GATEWAY_")}
    env.update(
        TEST_ENV,
        GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"),
        GATEWAY_PORT=str(port),
    )
    return subprocess.Popen(  # noqa: S603 - the test interpreter with a fixed script
        [sys.executable, "-c", code],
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
        child.kill()
        child.wait()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def problems(output: str) -> list[str]:
    return [line for line in output.splitlines() if PROBLEM.search(line)]


def get(port: int, path: str) -> tuple[int, Any]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="on Windows the start already logs WARNING core_dumps_not_limited (no RLIMIT_CORE)",
)
def test_client_gone_mid_body_is_logged_without_error(tmp_path: Path) -> None:
    """The client closes the connection while the login waits for the rest of its body. The
    same server then still fails closed on an unexpected exception: 503 and one ERROR line."""
    port = free_port()
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, port, stderr, RUN_WITH_FAILING_ROUTE)
    try:
        wait_until(lambda: port_open(port), child, "open port")
        with socket.create_connection(("127.0.0.1", port), timeout=5) as client:
            client.sendall(PARTIAL_LOGIN)
            time.sleep(0.5)  # the login now waits for the rest of its body
        wait_until(lambda: read(stderr_path).count(REQUEST_DONE) == 1, child, "end of the login")
        after_disconnect = read(stderr_path)
        status, body = get(port, "/test/fail")
        wait_until(lambda: read(stderr_path).count(REQUEST_DONE) == 2, child, "end of the failure")
    finally:
        stop(child)
    output = read(stderr_path)
    assert problems(after_disconnect) == [], after_disconnect
    assert after_disconnect.count(CLIENT_DISCONNECTED) == 1, after_disconnect
    # Control: an unexpected exception still gives 503 and exactly one ERROR line, no message.
    assert status == 503
    assert body["error"]["code"] == "PRIVACY_UNAVAILABLE"
    found = problems(output)
    assert len(found) == 1, output
    assert found[0].endswith(UNEXPECTED_ERROR), output
    assert output.count(CLIENT_DISCONNECTED) == 1, output
    assert FAILURE_MARKER not in output


@pytest.mark.skipif(
    sys.platform == "win32", reason="on Windows, SIGTERM from outside ends a process at once"
)
def test_client_gone_mid_body_during_shutdown_is_logged_without_error(tmp_path: Path) -> None:
    """SIGTERM while the login waits for the rest of its body, then Ctrl+C: uvicorn stops
    waiting for open requests, asyncio still waits for the open connection. The client closes
    it only then."""
    port = free_port()
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, port, stderr)
    client: socket.socket | None = None
    try:
        wait_until(lambda: port_open(port), child, "open port")
        client = socket.create_connection(("127.0.0.1", port), timeout=5)
        client.sendall(PARTIAL_LOGIN)
        time.sleep(0.5)  # the login now waits for the rest of its body
        child.send_signal(signal.SIGTERM)
        waiting = "Waiting for connections to close."
        wait_until(lambda: waiting in read(stderr_path), child, waiting)
        child.send_signal(signal.SIGINT)  # uvicorn: "CTRL+C to force quit"
        time.sleep(1.0)  # uvicorn stops waiting; asyncio still waits for the open connection
        assert child.poll() is None, read(stderr_path)
        client.close()
        client = None
        child.wait(timeout=WAIT_SECONDS)
    finally:
        if client is not None:
            client.close()
        stop(child)
    output = read(stderr_path)
    assert problems(output) == [], output
    assert output.count(CLIENT_DISCONNECTED) == 1, output
    assert output.count(REQUEST_DONE) == 1, output
