"""Composition root (foundation, D1-01/D1-02). Does not change in wave 1.

Each ticket implements its factory in its own module. A factory that is not implemented yet
leaves its component ``None``; use cases then fail closed with 503.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import FastAPI

from gateway.adapters.detection import build_detector
from gateway.adapters.persistence.sqlite import build_stores
from gateway.adapters.providers import build_provider_registry
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.api.error_handlers import install_error_handlers
from gateway.api.router import include_routers
from gateway.api.static import mount_web_ui
from gateway.application.services import Services
from gateway.platform.config import Settings
from gateway.platform.middleware import GatewayMiddleware

logger = logging.getLogger("gateway.bootstrap")


def _optional[T](name: str, factory: Callable[[], T]) -> T | None:
    try:
        return factory()
    except NotImplementedError:
        logger.warning("component_unavailable", extra={"component": name})
        return None


def build_services(settings: Settings) -> Services:
    secrets = InMemoryProviderSecrets.from_env(settings.providers)
    stores = _optional("stores", lambda: build_stores(settings))
    providers = _optional(
        "providers",
        lambda: build_provider_registry(
            settings, stores.provider_configs if stores else None, secrets
        ),
    )
    detector = _optional("detector", lambda: build_detector(settings))
    return Services(
        settings=settings, secrets=secrets, stores=stores, providers=providers, detector=detector
    )


def create_app(settings: Settings, services: Services | None = None) -> FastAPI:
    app = FastAPI(
        title="Gateway AI",
        version="0.1.0-d1",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.services = services if services is not None else build_services(settings)
    install_error_handlers(app)
    include_routers(app)
    mount_web_ui(app, settings.web_dist)
    app.add_middleware(GatewayMiddleware)
    return app
