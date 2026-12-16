"""Provider adapters (ticket D1-07, owner: team C). Frozen factory signature (D1-02).

Modules (D1-07): ``demo`` (offline, default), ``openai``, ``anthropic``, ``gemini``,
``registry`` (``ProviderRegistry`` implementation), ``http`` (shared hardened httpx client).
State of D1: ``gemini`` is deprioritized (backlog section 11) and not implemented yet.
"""

from __future__ import annotations

from gateway.adapters.providers.registry import GatewayProviderRegistry
from gateway.domain.providers import ProviderRegistry
from gateway.domain.stores import ProviderConfigStore, ProviderSecretStore
from gateway.platform.config import Settings


def build_provider_registry(
    settings: Settings,
    configs: ProviderConfigStore | None,
    secrets: ProviderSecretStore,
) -> ProviderRegistry:
    """Registry with the demo provider always available and real providers only if
    ``settings.allow_real_providers`` is true, the provider is enabled and a key is present."""
    return GatewayProviderRegistry(settings, configs, secrets)
