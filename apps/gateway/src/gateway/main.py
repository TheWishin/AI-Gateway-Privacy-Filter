"""Process entry point: ``gateway-demo`` (D1-01). Binds to 127.0.0.1 by default, no reload,
no access log of uvicorn (own log without content), no server header."""

from __future__ import annotations

import logging
import sys

import uvicorn

from gateway.bootstrap import create_app
from gateway.platform.config import ConfigError, load_settings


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
