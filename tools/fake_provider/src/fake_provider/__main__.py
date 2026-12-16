"""Start the fake provider as its own process on the loopback interface (tests only).

Usage: ``uv run --locked python -m fake_provider --port 0`` (port 0 picks a free port). The
first output line names the address; stop the process with Ctrl+C or a signal.
"""

from __future__ import annotations

import argparse
import socket
import sys

import uvicorn

from fake_provider.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="fake_provider", description="Fake KI-Anbieter (Tests)")
    parser.add_argument("--port", type=int, default=0, help="Port auf 127.0.0.1 (0: frei)")
    args = parser.parse_args()
    # Bind first so that port 0 resolves to a real port that can be printed (no race).
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", args.port))
    port = sock.getsockname()[1]
    sys.stdout.write(f"Fake-Anbieter hört auf http://127.0.0.1:{port}\n")
    sys.stdout.flush()
    config = uvicorn.Config(create_app(), log_level="warning")
    uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    main()
