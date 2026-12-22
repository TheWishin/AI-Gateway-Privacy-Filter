"""Process entry point: ``gateway-demo`` (D1-01). Binds to 127.0.0.1 by default, no reload,
no access log of uvicorn (own log without content), no server header. While the server runs,
log records reach the console through a queue (``gateway.platform.console_log``); ``run`` writes
what is still queued before a stop signal ends the process.

At module level only the standard library and stdlib-only modules of ``gateway.platform`` are
imported. ``run`` switches core dumps off before it imports the web stack (uvicorn through
``gateway.serving`` and, through ``gateway.bootstrap``, FastAPI, SQLAlchemy, the privacy core and
the inference adapter), because that import takes about half a second and loads native
extensions while the environment already holds the admin password, the key pepper and provider
keys (INV-20). The beta launcher (``gateway-start``, ``gateway.launcher``) switches core dumps
off itself, before it creates or reads any secret, and then calls
``run(core_dumps_disabled=True)``.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
from typing import TYPE_CHECKING, Any, Final

from gateway.platform.config import ConfigError, Settings, load_settings
from gateway.platform.console_log import queue_console_log
from gateway.platform.process_hardening import (
    START_CHECK,
    ProcessHardeningError,
    disable_core_dumps,
)

if TYPE_CHECKING:
    from gateway.platform.console_log import ConsoleQueue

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


def stop_signals_with_default_handler() -> frozenset[int]:
    """The stop signals that Python's default handler would end the process with at once.

    uvicorn raises such a signal again after its shutdown, and the process would end before the
    queue is written (``gateway.serving``). Outside the main thread uvicorn takes over no
    signals, so the set is empty there.
    """
    if threading.current_thread() is not threading.main_thread():
        return frozenset()
    return frozenset(
        signum for signum in STOP_SIGNALS if signal.getsignal(signum) is signal.SIG_DFL
    )


def write_console_queue(console: ConsoleQueue | None) -> None:
    """Close the console queue; a stop signal meanwhile ends the process at once.

    ``close`` waits as long as a selection holds the window. Until it is done, every stop signal
    has Python's default handler: Ctrl+C or a further ``kill`` then end the process right away
    instead of raising an exception inside ``close``; lines still in the queue are lost. As PID 1
    in a container the kernel drops such signals, and ``close`` waits until the output flows
    again or SIGKILL ends the process. Afterwards the handlers are as before.
    """
    if console is None:
        return
    previous: list[tuple[int, Any]] = []
    if threading.current_thread() is threading.main_thread():
        previous = [(signum, signal.signal(signum, signal.SIG_DFL)) for signum in STOP_SIGNALS]
    try:
        console.close()
    finally:
        for signum, handler in previous:
            if handler is not None:  # None: a handler that was not set from Python
                signal.signal(signum, handler)


def end_by_signal(signum: int) -> None:
    """End the process by ``signum`` as Python's default handler does.

    Exit code as without the queue: on POSIX the signal, on Windows 3. As PID 1 in a container
    the kernel ignores the signal, and the call returns.
    """
    signal.signal(signum, signal.SIG_DFL)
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
    from gateway.bootstrap import create_app  # noqa: PLC0415 - after disable_core_dumps (INV-20)
    from gateway.serving import serve  # noqa: PLC0415 - imports uvicorn (INV-20)

    app = create_app(settings)
    # From here on, log records go through a queue: a selection in the Windows console then
    # holds only the output in the window, not the requests.
    console = queue_console_log()

    def write_then_end(signum: int) -> None:
        # Right after uvicorn's shutdown, where uvicorn would have raised the signal again.
        write_console_queue(console)
        end_by_signal(signum)

    try:
        stop_signal = serve(
            app,
            host=settings.bind_host,
            port=settings.port,
            kept=stop_signals_with_default_handler(),
            on_stop=write_then_end,
        )
    finally:
        write_console_queue(console)
    if stop_signal is not None:
        # Still to do if Ctrl+C broke off uvicorn's serve before write_then_end. And as PID 1 in
        # a container, where the kernel ignores the signal: run then returns.
        end_by_signal(stop_signal)


if __name__ == "__main__":
    run()
