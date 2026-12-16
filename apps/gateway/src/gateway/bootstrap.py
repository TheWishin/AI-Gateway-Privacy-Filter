"""Composition root (foundation, D1-01/D1-02).

Each ticket implements its factory in its own module. A factory that is not implemented yet
leaves its component ``None``; use cases then fail closed with 503.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import FastAPI

from gateway.adapters.detection import (
    build_classifier_probe,
    build_detector,
    build_privacy_canary,
)
from gateway.adapters.persistence.sqlite import build_stores
from gateway.adapters.providers import build_provider_registry
from gateway.adapters.providers.registry import REAL_PROVIDERS
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.api.error_handlers import install_error_handlers
from gateway.api.router import include_routers
from gateway.api.static import mount_web_ui
from gateway.application.services import Services
from gateway.domain.stores import DEMO_ADMIN_ACTOR, Stores
from gateway.platform.config import Settings
from gateway.platform.middleware import GatewayMiddleware

logger = logging.getLogger("gateway.bootstrap")


def _optional[T](name: str, factory: Callable[[], T]) -> T | None:
    try:
        return factory()
    except NotImplementedError:
        logger.warning("component_unavailable", extra={"component": name})
        return None


def seed_env_provider_configs(settings: Settings, stores: Stores) -> None:
    """Show providers whose key comes from the environment in the admin UI (D1).

    Only with GATEWAY_ALLOW_REAL_PROVIDERS=true and a key in the environment. The record is
    created disabled and without a model (the registry then uses GATEWAY_<P>_MODEL); the admin
    still enables the provider in the UI. Existing records are never changed. A failure leaves
    the provider unconfigured, which keeps it unavailable (fail closed). This is a startup action
    of the operator's configuration, not an admin change, so it writes no admin event; enabling
    the provider in the UI is audited as provider_config.updated.
    """
    if not settings.allow_real_providers:
        return
    for spec in REAL_PROVIDERS:
        env = settings.providers.get(spec.provider_id)
        if env is None or env.api_key is None:
            continue
        try:
            if stores.provider_configs.get(spec.provider_id) is not None:
                continue
            stores.provider_configs.upsert(
                name=spec.provider_id,
                adapter_type=spec.adapter_type,
                endpoint_ref=spec.provider_id,
                region_claim="US",
                status="disabled",
                model=None,
                actor=DEMO_ADMIN_ACTOR,
            )
        except Exception as exc:  # noqa: BLE001 - the provider simply stays unavailable
            logger.warning(
                "provider_seed_failed",
                extra={"provider": spec.provider_id, "error_type": type(exc).__name__},
            )


def build_services(settings: Settings) -> Services:
    secrets = InMemoryProviderSecrets.from_env(settings.providers)
    stores = _optional("stores", lambda: build_stores(settings))
    if stores is not None:
        seed_env_provider_configs(settings, stores)
    providers = _optional(
        "providers",
        lambda: build_provider_registry(
            settings, stores.provider_configs if stores else None, secrets
        ),
    )
    detector = _optional("detector", lambda: build_detector(settings))
    classifier_ready = build_classifier_probe(detector)
    if classifier_ready is not None:
        # Start check (ADR-003 item 4): pin check without text. A runtime that is not ready yet
        # does not stop the start (compose starts both services together); /health/ready stays
        # 503 and every request fails closed until the check passes.
        classifier_ready()
    privacy_ready = build_privacy_canary(detector)
    if privacy_ready is not None:
        # Same at start: a broken check logs component_not_ready (event name only) right away.
        privacy_ready()
    return Services(
        settings=settings,
        secrets=secrets,
        stores=stores,
        providers=providers,
        detector=detector,
        classifier_ready=classifier_ready,
        privacy_ready=privacy_ready,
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
    app.add_middleware(GatewayMiddleware, allowed_hosts=settings.allowed_hosts)
    return app
