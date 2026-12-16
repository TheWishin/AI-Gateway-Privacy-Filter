"""``ProviderRegistry`` implementation (D1-07).

Routes are computed on every call from the provider configs and the secret store, so changes
in the control plane apply to the next request without a restart. The demo provider is always
available. A real provider is listed only if all of these hold:

1. ``settings.allow_real_providers`` is true;
2. a provider config with the provider's name exists, has status ``approved`` and the
   expected adapter type (``configs`` may be ``None``: then only the demo route exists);
3. a key is present in the secret store;
4. a valid model id is configured (config model first, then ``GATEWAY_<P>_MODEL``).

``endpoint_ref`` is deliberately ignored: endpoints are constants of the adapters. A failing
config store hides the real routes (fail closed); there is no fallback to another provider.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Final

import httpx

from gateway.adapters.providers.anthropic import ANTHROPIC_PROVIDER_ID, AnthropicAdapter
from gateway.adapters.providers.demo import DemoProvider
from gateway.adapters.providers.http import build_http_client, is_valid_model_id
from gateway.adapters.providers.openai import OPENAI_PROVIDER_ID, OpenAIAdapter
from gateway.domain.providers import (
    DEMO_MODEL_ALIAS,
    DEMO_PROVIDER_ID,
    ModelRoute,
    ProviderPort,
)
from gateway.domain.stores import AdapterType, ProviderConfigStore, ProviderSecretStore
from gateway.platform.config import Settings

logger = logging.getLogger("gateway.providers")

DEMO_PROVIDER_MODEL: Final = "demo-offline"
DEMO_ROUTE: Final = ModelRoute(
    alias=DEMO_MODEL_ALIAS,
    provider_id=DEMO_PROVIDER_ID,
    provider_model=DEMO_PROVIDER_MODEL,
    display_name="Demo-Anbieter (offline)",
    route_kind="local",
)


@dataclass(frozen=True, slots=True)
class RealProviderSpec:
    """A real provider: config name, public alias and the adapter type its config must have."""

    provider_id: str
    alias: str
    display_name: str
    adapter_type: AdapterType
    factory: Callable[[httpx.Client, ProviderSecretStore], ProviderPort]


def _openai(client: httpx.Client, secrets: ProviderSecretStore) -> ProviderPort:
    return OpenAIAdapter(client=client, secrets=secrets)


def _anthropic(client: httpx.Client, secrets: ProviderSecretStore) -> ProviderPort:
    return AnthropicAdapter(client=client, secrets=secrets)


REAL_PROVIDERS: Final = (
    RealProviderSpec(
        provider_id=OPENAI_PROVIDER_ID,
        alias="openai",
        display_name="OpenAI",
        adapter_type="openai_compatible_external",
        factory=_openai,
    ),
    RealProviderSpec(
        provider_id=ANTHROPIC_PROVIDER_ID,
        alias="anthropic",
        display_name="Anthropic",
        adapter_type="anthropic",
        factory=_anthropic,
    ),
)


class GatewayProviderRegistry:
    """Resolves public aliases to providers. ``http_client`` exists for tests (fake provider);
    by default one hardened client is created on first use of a real provider."""

    def __init__(
        self,
        settings: Settings,
        configs: ProviderConfigStore | None,
        secrets: ProviderSecretStore,
        *,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings
        self._configs = configs
        self._secrets = secrets
        self._client = http_client
        self._client_lock = threading.Lock()
        self._demo = DemoProvider()

    def _http_client(self) -> httpx.Client:
        with self._client_lock:
            if self._client is None:
                self._client = build_http_client(timeout_s=self._settings.provider_timeout_s)
            return self._client

    def _model_for(self, spec: RealProviderSpec, config_model: str | None) -> str | None:
        env = self._settings.providers.get(spec.provider_id)
        model = config_model or (env.model if env is not None else None)
        return model if is_valid_model_id(model) else None

    def _real_routes(self) -> Iterator[tuple[ModelRoute, RealProviderSpec]]:
        if not self._settings.allow_real_providers or self._configs is None:
            return
        for spec in REAL_PROVIDERS:
            try:
                record = self._configs.get(spec.provider_id)
                has_key = self._secrets.has(spec.provider_id)
            except Exception:  # noqa: BLE001 - store failure: the route is not usable
                logger.warning("provider_route_unavailable", extra={"provider": spec.provider_id})
                continue
            if record is None or record.status != "approved" or not has_key:
                continue
            if record.adapter_type != spec.adapter_type:
                continue
            model = self._model_for(spec, record.model)
            if model is None:
                continue
            route = ModelRoute(
                alias=spec.alias,
                provider_id=spec.provider_id,
                provider_model=model,
                display_name=spec.display_name,
                route_kind="external",
            )
            yield route, spec

    def routes(self) -> Sequence[ModelRoute]:
        """Usable routes only: the demo route first, then the real providers."""
        return (DEMO_ROUTE, *(route for route, _ in self._real_routes()))

    def resolve(self, alias: str) -> tuple[ModelRoute, ProviderPort] | None:
        """``None`` if the alias is unknown or currently not usable. Never another provider."""
        if alias == DEMO_ROUTE.alias:
            return DEMO_ROUTE, self._demo
        for route, spec in self._real_routes():
            if route.alias == alias:
                return route, spec.factory(self._http_client(), self._secrets)
        return None

    def __repr__(self) -> str:
        return "GatewayProviderRegistry()"
