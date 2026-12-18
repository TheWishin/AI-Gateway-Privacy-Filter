"""Process entry point: ``gateway-demo`` (D1-01). Binds to 127.0.0.1 by default, no reload,
no access log of uvicorn (own log without content), no server header. While the server runs,
log records reach the console through a queue (``gateway.platform.console_log``); ``run`` writes
what is still queued before a stop signal ends the process.

At module level only the standard library and stdlib-only modules of ``gateway.platform`` are
imported. ``run`` switches core dumps off before it imports the web stack (uvicorn and, through
``gateway.bootstrap``, FastAPI, SQLAlchemy, the privacy core and the inference adapter), because
that import takes about half a second and loads native extensions while the environment already
holds the admin password, the key pepper and provider keys (INV-20). The beta launcher
(``gateway-start``, ``gateway.launcher``) switches core dumps off itself, before it creates or
reads any secret, and then calls ``run(core_dumps_disabled=True)``.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
from typing import TYPE_CHECKING, Final

from gateway.platform.config import ConfigError, Settings, load_settings
from gateway.platform.console_log import queue_console_log
from gateway.platform.process_hardening import (
    START_CHECK,
    ProcessHardeningError,
    disable_core_dumps,
)

if TYPE_CHECKING:
    from types import FrameType

logger = logging.getLogger("gateway.main")

#: Fixed text without values: the start relies on an assertion of the operator (ADR-023 AB-10).
PUBLISHED_ON_LOOPBACK_WARNING: Final = (
    "bind_not_loopback: GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true erlaubt eine Bindung ausserhalb "
    "von Loopback. Das ist nur im Container zulässig, wenn der Port ausschliesslich auf "
    "127.0.0.1 veröffentlicht ist (Präfix 127.0.0.1:, zum Beispiel 127.0.0.1:8080:8080). Ohne "
    "dieses Präfix sind Admin-Passwort, Gateway-Schlüssel und Rohtext unverschlüsselt im Netz."
)


#: Log event when the start is refused because core dumps stay possible (fields: control, check).
CORE_DUMPS_NOT_DISABLED: Final = "core_dumps_not_disabled"

#: The signals uvicorn takes over while it runs (Ctrl+C, ``kill``, on Windows also Ctrl+Break).
STOP_SIGNALS: Final = tuple(
    getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGBREAK") if hasattr(signal, name)
)


class _Stopped(SystemExit):
    """A stop signal arrived while ``catch_stop_signals`` had replaced Python's default handler.

    A ``SystemExit``, because asyncio passes it on when a callback raises it (any other exception
    except ``KeyboardInterrupt`` it logs and drops, and the event loop can then hang), and
    ``uvicorn.run`` does not catch it (``KeyboardInterrupt`` it would).
    """

    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def _raise_stopped(signum: int, frame: FrameType | None) -> None:
    # Only once: a second signal must not interrupt the way out of uvicorn and asyncio (shutdown,
    # Runner.close), so from now on the caught signals do nothing until release_stop_signals puts
    # the default handler back.
    for caught in STOP_SIGNALS:
        if signal.getsignal(caught) is _raise_stopped:
            signal.signal(caught, _stop_already_raised)
    raise _Stopped(signum)


def _stop_already_raised(signum: int, frame: FrameType | None) -> None:
    """A further stop signal while ``_Stopped`` is on its way out: nothing left to do."""


def catch_stop_signals(caught: list[int]) -> None:
    """Let stop signals that would end the process at once raise ``_Stopped`` instead.

    uvicorn takes over ``STOP_SIGNALS`` while it runs. After the graceful shutdown it puts back
    the handler it found and raises the signal again. With Python's default handler (SIGTERM,
    and SIGBREAK without the launcher) that ends the process inside ``uvicorn.run``, before the
    queued log lines are written. With this handler, the signal comes back as ``_Stopped``.

    Each signal goes into ``caught`` before its handler changes, so ``release_stop_signals``
    puts the default handler back even if a signal interrupts this function. Outside the main
    thread, signals cannot be set and nothing changes. A signal in the millisecond before
    uvicorn takes over also ends the start through ``_Stopped``. If it arrives while asyncio
    builds its event loop, Python may print a warning and an ignored exception about the
    unfinished loop; the process still ends by the signal.
    """
    if threading.current_thread() is not threading.main_thread():
        return
    for signum in STOP_SIGNALS:
        if signal.getsignal(signum) is signal.SIG_DFL:
            caught.append(signum)
            signal.signal(signum, _raise_stopped)


def release_stop_signals(caught: list[int]) -> None:
    """Put Python's default handler back for the signals that ``catch_stop_signals`` took."""
    for signum in caught:
        signal.signal(signum, signal.SIG_DFL)


def end_by_signal(signum: int) -> None:
    """Raise ``signum`` again with the handler put back, so the process ends as it would have."""
    signal.raise_signal(signum)


def warn_if_published_on_loopback(settings: Settings) -> None:
    """Warn when the start depends on ``GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY`` (container)."""
    if settings.published_on_loopback_only and not settings.is_loopback:
        logger.warning(PUBLISHED_ON_LOOPBACK_WARNING)


def run(*, core_dumps_disabled: bool = False) -> None:
    """Start the gateway (console script ``gateway-demo``).

    ``core_dumps_disabled`` is ``True`` only when the caller has already called
    ``disable_core_dumps`` successfully in this process (``gateway.launcher``). The policy holds
    for the whole process, so a second call would only repeat the warning on Windows.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # A failing log handler would print "--- Logging error ---" with the exception being handled,
    # message included, and that message can carry request content (INV-13 to INV-15).
    logging.raiseExceptions = False
    # First, before the web stack is imported, before the configuration and before any
    # request: no core dumps (INV-20).
    if not core_dumps_disabled:
        try:
            disable_core_dumps()
        except ProcessHardeningError as exc:
            logger.critical(
                CORE_DUMPS_NOT_DISABLED, extra={"control": exc.control, "check": START_CHECK}
            )
            print(f"Gateway AI startet nicht: {exc}", file=sys.stderr)  # noqa: T201
            raise SystemExit(2) from None
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Gateway AI startet nicht: {exc}", file=sys.stderr)  # noqa: T201
        raise SystemExit(2) from None
    warn_if_published_on_loopback(settings)
    # The web stack only now, after disable_core_dumps (see the module docstring).
    import uvicorn  # noqa: PLC0415 - imported after disable_core_dumps (INV-20)

    from gateway.bootstrap import create_app  # noqa: PLC0415 - after disable_core_dumps (INV-20)

    app = create_app(settings)
    # From here on, log records go through a queue: a selection in the Windows console then
    # holds only the output in the window, not the requests.
    console = queue_console_log()
    caught: list[int] = []
    stopped: int | None = None
    try:
        catch_stop_signals(caught)
        uvicorn.run(
            app,
            host=settings.bind_host,
            port=settings.port,
            access_log=False,
            server_header=False,
            date_header=True,
            proxy_headers=False,
            log_level="info",
            # No handlers of its own for uvicorn: its records go to the root logger and with it
            # through the queue, in the same format as the gateway's own lines.
            log_config=None,
        )
    except _Stopped as signal_raised:
        stopped = signal_raised.signum
    finally:
        # The default handlers first: a second stop signal while close waits for held output
        # then ends the process at once.
        release_stop_signals(caught)
        if console is not None:
            console.close()
    if stopped is not None:
        # Only now, with the queue written: exit code as without the queue (POSIX: the signal,
        # Windows: 3); as PID 1 in the container, the signal is ignored and run returns.
        end_by_signal(stopped)


if __name__ == "__main__":
    run()
