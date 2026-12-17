"""``gateway-demo`` stopped with SIGTERM: the real server in a child process, on 127.0.0.1.

uvicorn shuts down gracefully and then raises the signal again with the handler it found. At that
moment the last log lines of the shutdown are still in the console queue. They have to reach
stderr before the signal ends the process, and the process still ends by SIGTERM.
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.conftest import TEST_ENV

#: Start and shutdown take a few seconds; generous for a busy CI machine.
WAIT_SECONDS = 60.0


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


@pytest.mark.skipif(sys.platform == "win32", reason="on Windows, SIGTERM from outside ends at once")
def test_sigterm_ends_the_gateway_after_its_last_log_lines(tmp_path: Path) -> None:
    port = free_port()
    env = {key: value for key, value in os.environ.items() if not key.startswith("GATEWAY_")}
    env.update(
        TEST_ENV,
        GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"),
        GATEWAY_PORT=str(port),
    )
    stderr_path = tmp_path / "stderr.log"
    with stderr_path.open("wb") as stderr:
        child = subprocess.Popen(
            [sys.executable, "-c", "from gateway.main import run; run()"],
            cwd=tmp_path,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=stderr,
        )
        try:
            deadline = time.monotonic() + WAIT_SECONDS
            while not port_open(port):
                assert child.poll() is None, stderr_path.read_text(encoding="utf-8")
                assert time.monotonic() < deadline, "the gateway did not open its port"
                time.sleep(0.05)
            child.send_signal(signal.SIGTERM)
            code = child.wait(timeout=WAIT_SECONDS)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    output = stderr_path.read_text(encoding="utf-8")
    assert code == -signal.SIGTERM, output
    assert "INFO uvicorn.error Application shutdown complete." in output
    assert (
        output.splitlines()[-1]
        .split(" INFO ", 1)[1]
        .startswith("uvicorn.error Finished server process")
    ), output
