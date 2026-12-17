"""Process entry point: ``gateway-demo`` (D1-01). Binds to 127.0.0.1 by default, no reload,
no access log of uvicorn (own log without content), no server header.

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
import sys
from typing import Final

from gateway.platform.config import ConfigError, Settings, load_settings
from gateway.platform.process_hardening import (
    START_CHECK,
    ProcessHardeningError,
    disable_core_dumps,
)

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
    uvicorn.run(
        app,
        host=settings.bind_host,
        port=settings.port,
        access_log=False,
        server_header=False,
        date_header=True,
        proxy_headers=False,
        log_level="info",
    )


if __name__ == "__main__":
    run()
