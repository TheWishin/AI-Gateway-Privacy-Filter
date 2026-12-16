"""Process entry point: ``gateway-demo`` (D1-01). Binds to 127.0.0.1 by default, no reload,
no access log of uvicorn (own log without content), no server header."""

from __future__ import annotations

import logging
import sys
from typing import Final

import uvicorn

from gateway.bootstrap import create_app
from gateway.platform.config import ConfigError, Settings, load_settings

logger = logging.getLogger("gateway.main")

#: Fixed text without values: the start relies on an assertion of the operator (ADR-023 AB-10).
PUBLISHED_ON_LOOPBACK_WARNING: Final = (
    "bind_not_loopback: GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true erlaubt eine Bindung ausserhalb "
    "von Loopback. Das ist nur im Container zulässig, wenn der Port ausschliesslich auf "
    "127.0.0.1 veröffentlicht ist (Präfix 127.0.0.1:, zum Beispiel 127.0.0.1:8080:8080). Ohne "
    "dieses Präfix sind Admin-Passwort, Gateway-Schlüssel und Rohtext unverschlüsselt im Netz."
)


def warn_if_published_on_loopback(settings: Settings) -> None:
    """Warn when the start depends on ``GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY`` (container)."""
    if settings.published_on_loopback_only and not settings.is_loopback:
        logger.warning(PUBLISHED_ON_LOOPBACK_WARNING)


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # A failing log handler would print "--- Logging error ---" with the exception being handled,
    # message included, and that message can carry request content (INV-13 to INV-15).
    logging.raiseExceptions = False
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Gateway AI startet nicht: {exc}", file=sys.stderr)  # noqa: T201
        raise SystemExit(2) from None
    warn_if_published_on_loopback(settings)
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
