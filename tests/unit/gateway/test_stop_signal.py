"""``gateway-demo`` stopped by signals: the real server in a child process, on 127.0.0.1.

uvicorn shuts down gracefully on SIGTERM. It would then raise the signal again with Python's
default handler, which ends the process at once, while the last log lines of the shutdown are
still in the console queue. ``gateway.serving`` keeps the signal from uvicorn, ``gateway.main``
writes the queue to stderr and then ends the process by SIGTERM. No handler of the gateway raises
an exception: while uvicorn runs, a stop signal starts the graceful shutdown; before uvicorn takes
over and while the queue is written, it ends the process at once, as Python's default handler
does. On Windows, SIGTERM from outside ends a process at once; these tests run on POSIX only.
"""

from __future__ import annotations

import http.client
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO

import pytest

from tests.conftest import TEST_ENV

#: Start and shutdown take a few seconds; generous for a busy CI machine.
WAIT_SECONDS = 60.0
#: Starts the gateway as the console script ``gateway-demo`` does.
RUN = "from gateway.main import run; run()"
#: Raises SIGTERM at the first callback of uvicorn's event loop, before uvicorn sets its
#: handlers: a profile hook on the first ``popleft`` of asyncio's run loop. A handler that raised
#: an exception there would drop that callback, and the event loop would wait forever.
SIGTERM_BEFORE_UVICORN = """
import os, signal, sys
sys.modules["uvloop"] = None  # the hook needs asyncio's own event loop
import uvicorn
from gateway import main
run = uvicorn.Server.run
def hook(frame, event, arg):
    if (event == "c_return" and getattr(arg, "__name__", "") == "popleft"
            and frame.f_code.co_filename.endswith(os.path.join("asyncio", "base_events.py"))):
        sys.setprofile(None)
        os.kill(os.getpid(), signal.SIGTERM)
def run_with_hook(self, sockets=None):
    sys.setprofile(hook)
    return run(self, sockets)
uvicorn.Server.run = run_with_hook
main.run()
"""
#: Each request writes one log line (``request_done``) of more than 40 bytes.
REQUEST_LINE_BYTES = 40

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="on Windows, SIGTERM from outside ends a process at once"
)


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
    tmp_path: Path, port: int, stderr: IO[bytes] | int, code: str = RUN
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


def last_line(output: str) -> str:
    """The last line without its time stamp."""
    return output.splitlines()[-1].split(" INFO ", 1)[-1]


def test_sigterm_ends_the_gateway_after_its_last_log_lines(tmp_path: Path) -> None:
    port = free_port()
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, port, stderr)
    try:
        wait_until(lambda: port_open(port), child, "open port")
        child.send_signal(signal.SIGTERM)
        code = child.wait(timeout=WAIT_SECONDS)
    finally:
        stop(child)
    output = stderr_path.read_text(encoding="utf-8")
    assert code == -signal.SIGTERM, output
    assert "INFO uvicorn.error Application shutdown complete." in output
    assert last_line(output).startswith("uvicorn.error Finished server process"), output


def test_ctrl_c_during_the_shutdown_still_ends_the_gateway_by_sigterm(tmp_path: Path) -> None:
    """Ctrl+C while uvicorn waits for an open request: uvicorn skips the application's shutdown,
    there is no traceback, and the SIGTERM still counts."""
    port = free_port()
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, port, stderr)
    request = None
    try:
        wait_until(lambda: port_open(port), child, "open port")
        request = socket.create_connection(("127.0.0.1", port), timeout=5)
        request.sendall(b"GET /health/live HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        assert request.recv(65536).startswith(b"HTTP/1.1 200 ")
        # The body stays incomplete, so the request stays open during the shutdown.
        request.sendall(
            b"POST /api/v1/auth/login HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            b"Content-Type: application/json\r\nContent-Length: 60\r\n\r\n{"
        )
        time.sleep(0.5)
        child.send_signal(signal.SIGTERM)
        waiting = "INFO uvicorn.error Waiting for connections to close."
        wait_until(lambda: waiting in stderr_path.read_text(encoding="utf-8"), child, waiting)
        child.send_signal(signal.SIGINT)  # uvicorn: "CTRL+C to force quit"
        time.sleep(1.0)  # uvicorn stops waiting; asyncio still waits for the open connection
        request.close()
        request = None
        code = child.wait(timeout=WAIT_SECONDS)
    finally:
        if request is not None:
            request.close()
        stop(child)
    output = stderr_path.read_text(encoding="utf-8")
    assert code == -signal.SIGTERM, output
    # uvicorn skips the application's shutdown only after Ctrl+C (force_exit).
    assert "Application shutdown complete." not in output, output
    assert "Traceback" not in output
    assert last_line(output).startswith("uvicorn.error Finished server process"), output


def test_sigterm_before_uvicorn_takes_over_ends_the_gateway_at_once(tmp_path: Path) -> None:
    """Python's default handler is still in place: the process ends as it did before the queue."""
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = start_gateway(tmp_path, free_port(), stderr, SIGTERM_BEFORE_UVICORN)
    try:
        code = child.wait(timeout=WAIT_SECONDS)
    finally:
        stop(child)
    output = stderr_path.read_text(encoding="utf-8")
    assert code == -signal.SIGTERM, output
    # The signal came before uvicorn's first line.
    assert "Started server process" not in output, output


def catches(pid: int, signum: int) -> bool:
    """Whether the process has a handler of its own for ``signum`` (Linux)."""
    for line in Path(f"/proc/{pid}/status").read_text(encoding="ascii").splitlines():
        if line.startswith("SigCgt:"):
            return bool(int(line.split()[1], 16) >> (signum - 1) & 1)
    raise AssertionError("no SigCgt in /proc")


def flood(port: int, requests: int) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        for _ in range(requests):
            connection.request("GET", "/health/live")
            response = connection.getresponse()
            response.read()
            assert response.status == 200
    finally:
        connection.close()


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="pipe size and /proc of Linux")
@pytest.mark.parametrize("then", ["output flows again", "Ctrl+C"])
def test_held_output_after_sigterm(tmp_path: Path, then: str) -> None:
    """stderr on a small pipe that nobody reads, as with a stuck terminal: the gateway keeps
    serving, and after SIGTERM it waits with every stop signal at its default handler until the
    lines are written. Then it ends by SIGTERM, or at once by a Ctrl+C meanwhile."""
    import fcntl  # Linux only

    read_end, write_end = os.pipe()
    # Linux rounds the size up to whole pages: 4 KiB on most machines, 64 KiB on some.
    capacity = fcntl.fcntl(write_end, fcntl.F_SETPIPE_SZ, 4096)
    # Enough lines to fill the pipe, and 200 more that wait in the queue.
    requests = capacity // REQUEST_LINE_BYTES + 200
    port = free_port()
    child = start_gateway(tmp_path, port, write_end)
    os.close(write_end)
    chunks: list[bytes] = []

    def read_all() -> None:
        while chunk := os.read(read_end, 65536):
            chunks.append(chunk)

    reader = threading.Thread(target=read_all, daemon=True)
    try:
        wait_until(lambda: port_open(port), child, "open port")
        flood(port, requests)
        child.send_signal(signal.SIGTERM)
        wait_until(
            lambda: (
                not catches(child.pid, signal.SIGTERM) and not catches(child.pid, signal.SIGINT)
            ),
            child,
            "default handlers while the queue is written",
        )
        time.sleep(0.5)
        assert child.poll() is None, "the gateway did not wait for the held output"
        if then == "Ctrl+C":
            child.send_signal(signal.SIGINT)  # while the output is still held
            code = child.wait(timeout=10)
            reader.start()
        else:
            reader.start()
            code = child.wait(timeout=WAIT_SECONDS)
    finally:
        stop(child)
        if reader.ident is None:
            reader.start()  # the child has ended: reads up to the end of the pipe
        reader.join(WAIT_SECONDS)
        os.close(read_end)
    output = b"".join(chunks).decode("utf-8")
    if then == "Ctrl+C":
        assert code == -signal.SIGINT, output
    else:
        assert code == -signal.SIGTERM, output
        assert output.count("INFO gateway.access request_done") == requests
        assert last_line(output).startswith("uvicorn.error Finished server process"), output
    assert "Traceback" not in output
