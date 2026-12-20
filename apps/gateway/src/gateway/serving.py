"""uvicorn for the gateway: a stop signal ends the process only after the console queue is written.

uvicorn takes over ``SIGINT`` and ``SIGTERM`` (on Windows also ``SIGBREAK``) while it runs. After
the graceful shutdown it puts back the handlers it found and raises each signal it noted again.
With Python's default handler (``SIGTERM``, and ``SIGBREAK`` without the launcher) that ends the
process right there, before the listener of ``gateway.platform.console_log`` has written the last
lines of the shutdown.

``GatewayServer`` keeps such signals to itself: its ``handle_exit`` starts the graceful shutdown
as uvicorn's does, but does not note the signal for raising it again. Once uvicorn has put the
handlers back, ``serve`` hands the signal to ``on_stop``, at the point where uvicorn would have
raised it; ``gateway.main`` writes the queue there and then ends the process by the signal.

The gateway's handler raises no exception, so a kept signal never breaks off asyncio or uvicorn
halfway. Python's and asyncio's own Ctrl+C handling still can: a second Ctrl+C during the
shutdown raises ``KeyboardInterrupt`` out of uvicorn's ``serve``, and ``gateway.main.run`` then
writes the queue and ends the process by the kept signal. Python's default handler ends the
process at once before uvicorn takes over, for a kept signal once uvicorn has put the handlers
back, and for every stop signal while the queue is written; lines still in the queue then are
lost. Without the queue, uvicorn wrote its last lines before it put the handlers back. The
listener needs about 0.3 ms for them, and a further stop signal in that moment cuts them off.

``GatewayServer.handle_exit`` repeats what uvicorn 0.55 does for a signal, and ``serve`` relies on
uvicorn putting back the handlers and raising the noted signals again. A test in
``test_serving.py`` pins that code of uvicorn, so that a newer uvicorn is checked against it.
Checked is only the version in ``uv.lock``: ``apps/gateway/pyproject.toml`` still allows
``uvicorn>=0.32``, and every way of installing Gateway AI uses the lockfile.
Imported by ``gateway.main.run`` only after ``disable_core_dumps``, because it imports uvicorn
(INV-20).
"""

from __future__ import annotations

import contextlib
import signal
import sys
from typing import TYPE_CHECKING

import uvicorn
from uvicorn.config import STARTUP_FAILURE

if TYPE_CHECKING:
    import socket
    from collections.abc import Callable
    from types import FrameType

    from starlette.types import ASGIApp


class GatewayServer(uvicorn.Server):
    """uvicorn's server; stop signals in ``kept`` go to ``on_stop``, not back to uvicorn."""

    def __init__(
        self, config: uvicorn.Config, *, kept: frozenset[int], on_stop: Callable[[int], None]
    ) -> None:
        super().__init__(config)
        #: Signals that uvicorn must not raise again: with Python's default handler they would
        #: end the process at once.
        self.kept = kept
        #: Gets a kept signal right after the shutdown, where uvicorn would raise it again.
        self.on_stop = on_stop
        #: The last kept signal that arrived; it is still to end the process.
        self.stop_signal: int | None = None

    def handle_exit(self, sig: int, frame: FrameType | None) -> None:
        """The handler uvicorn sets for its signals while it runs."""
        if sig not in self.kept:
            super().handle_exit(sig, frame)
            return
        # What uvicorn's handler does, except noting the signal for raising it again.
        self.stop_signal = sig
        if self.should_exit and sig == signal.SIGINT:
            self.force_exit = True
        else:
            self.should_exit = True

    async def serve(self, sockets: list[socket.socket] | None = None) -> None:
        await super().serve(sockets)
        # uvicorn has put the handlers back and raised the signals it noted.
        if self.stop_signal is not None:
            self.on_stop(self.stop_signal)


def serve(
    app: ASGIApp, *, host: str, port: int, kept: frozenset[int], on_stop: Callable[[int], None]
) -> int | None:
    """Run ``app`` as ``uvicorn.run`` does; return the kept stop signal, if one arrived.

    No access log, server header or proxy headers, and no logging configuration of uvicorn's
    own: its records go to the root logger and with it through the console queue, in the same
    format as the gateway's lines. ``on_stop`` gets a kept signal right after the shutdown; if it
    returns, the signal comes back from here too.
    """
    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        access_log=False,
        server_header=False,
        date_header=True,
        proxy_headers=False,
        log_level="info",
        log_config=None,
    )
    server = GatewayServer(config, kept=kept, on_stop=on_stop)
    # Ctrl+C ends the gateway normally, as with uvicorn.run.
    with contextlib.suppress(KeyboardInterrupt):
        server.run()
    if not server.started:
        sys.exit(STARTUP_FAILURE)
    return server.stop_signal
