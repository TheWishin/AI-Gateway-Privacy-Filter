"""Provider registry (D1-07): route rules, call-time reads, fail closed."""

from __future__ import annotations

import logging
from dataclasses import replace

import pytest
from gateway.adapters.providers import build_provider_registry
from gateway.adapters.providers import registry as registry_module
from gateway.adapters.providers.anthropic import AnthropicAdapter
from gateway.adapters.providers.demo import DemoProvider
from gateway.adapters.providers.openai import OpenAIAdapter
from gateway.adapters.providers.registry import DEMO_ROUTE, GatewayProviderRegistry
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.bootstrap import build_services
from gateway.domain.providers import DEMO_MODEL_ALIAS, ProviderRegistry
from gateway.platform.config import Settings, load_settings

from tests.conftest import TEST_ENV
from tests.unit.gateway.providers.support import FakeConfigs, Status, config, synthetic_key


def make_settings(allow: bool = True, **env: str) -> Settings:
    values = dict(TEST_ENV, GATEWAY_ALLOW_REAL_PROVIDERS="true" if allow else "false", **env)
    return load_settings(values)


@pytest.fixture
def configs() -> FakeConfigs:
    return FakeConfigs(
        config("openai", "openai_compatible_external"),
        config("anthropic", "anthropic", model="config-model-2"),
    )


@pytest.fixture
def keys() -> InMemoryProviderSecrets:
    store = InMemoryProviderSecrets()
    store.set("openai", synthetic_key("openai"))
    store.set("anthropic", synthetic_key("anthropic"))
    return store


def aliases(registry: ProviderRegistry) -> list[str]:
    return [route.alias for route in registry.routes()]


def test_factory_returns_registry_with_demo_route(keys: InMemoryProviderSecrets) -> None:
    registry = build_provider_registry(make_settings(allow=False), None, keys)
    assert isinstance(registry, ProviderRegistry)
    assert list(registry.routes()) == [DEMO_ROUTE]
    resolved = registry.resolve(DEMO_MODEL_ALIAS)
    assert resolved is not None
    route, port = resolved
    assert route.route_kind == "local" and route.display_name == "Demo-Anbieter (offline)"
    assert isinstance(port, DemoProvider)


def test_bootstrap_wires_the_registry() -> None:
    services = build_services(make_settings(allow=False))
    assert services.providers is not None
    assert aliases(services.providers) == ["demo"]


def test_real_providers_listed_when_all_conditions_hold(
    configs: FakeConfigs, keys: InMemoryProviderSecrets
) -> None:
    registry = GatewayProviderRegistry(make_settings(), configs, keys)
    routes = {route.alias: route for route in registry.routes()}
    assert list(routes) == ["demo", "openai", "anthropic"]
    assert routes["openai"].provider_model == "config-model-1"
    assert routes["openai"].display_name == "OpenAI"
    assert routes["anthropic"].provider_model == "config-model-2"
    assert routes["anthropic"].display_name == "Anthropic"
    assert routes["openai"].route_kind == "external"
    openai = registry.resolve("openai")
    anthropic = registry.resolve("anthropic")
    assert openai is not None and isinstance(openai[1], OpenAIAdapter)
    assert anthropic is not None and isinstance(anthropic[1], AnthropicAdapter)


def test_real_providers_off_unless_allowed(
    configs: FakeConfigs, keys: InMemoryProviderSecrets
) -> None:
    registry = GatewayProviderRegistry(make_settings(allow=False), configs, keys)
    assert aliases(registry) == ["demo"]
    assert registry.resolve("openai") is None


def test_without_config_store_only_demo(keys: InMemoryProviderSecrets) -> None:
    settings = make_settings(GATEWAY_OPENAI_MODEL="env-model-1")
    registry = GatewayProviderRegistry(settings, None, keys)
    assert aliases(registry) == ["demo"]


@pytest.mark.parametrize("status", ["pending_review", "disabled"])
def test_config_must_be_approved(
    status: Status, configs: FakeConfigs, keys: InMemoryProviderSecrets
) -> None:
    configs.records["openai"] = replace(configs.records["openai"], status=status)
    assert aliases(GatewayProviderRegistry(make_settings(), configs, keys)) == ["demo", "anthropic"]


def test_adapter_type_must_match(configs: FakeConfigs, keys: InMemoryProviderSecrets) -> None:
    configs.records["anthropic"] = replace(
        configs.records["anthropic"], adapter_type="openai_compatible_external"
    )
    assert aliases(GatewayProviderRegistry(make_settings(), configs, keys)) == ["demo", "openai"]


def test_key_must_be_present(configs: FakeConfigs, keys: InMemoryProviderSecrets) -> None:
    keys.clear("anthropic")
    assert aliases(GatewayProviderRegistry(make_settings(), configs, keys)) == ["demo", "openai"]


def test_model_from_config_then_environment(
    configs: FakeConfigs, keys: InMemoryProviderSecrets
) -> None:
    configs.records["openai"] = replace(configs.records["openai"], model=None)
    configs.records["anthropic"] = replace(configs.records["anthropic"], model=None)
    settings = make_settings(GATEWAY_OPENAI_MODEL="env-model-1")
    routes = {r.alias: r for r in GatewayProviderRegistry(settings, configs, keys).routes()}
    assert routes["openai"].provider_model == "env-model-1"
    assert "anthropic" not in routes  # no model anywhere


def test_config_model_wins_over_environment(
    configs: FakeConfigs, keys: InMemoryProviderSecrets
) -> None:
    settings = make_settings(GATEWAY_OPENAI_MODEL="env-model-1")
    routes = {r.alias: r for r in GatewayProviderRegistry(settings, configs, keys).routes()}
    assert routes["openai"].provider_model == "config-model-1"


def test_invalid_model_id_hides_route(configs: FakeConfigs, keys: InMemoryProviderSecrets) -> None:
    configs.records["openai"] = replace(configs.records["openai"], model="bad model / id")
    assert "openai" not in aliases(GatewayProviderRegistry(make_settings(), configs, keys))


def test_changes_apply_without_rebuild(configs: FakeConfigs, keys: InMemoryProviderSecrets) -> None:
    registry = GatewayProviderRegistry(make_settings(), configs, keys)
    assert "openai" in aliases(registry)
    keys.clear("openai")
    assert "openai" not in aliases(registry)
    assert registry.resolve("openai") is None
    keys.set("openai", synthetic_key("openai-new"))
    assert "openai" in aliases(registry)
    configs.upsert(
        name="openai",
        adapter_type="openai_compatible_external",
        endpoint_ref="demo-endpoint",
        region_claim="CH",
        status="disabled",
        model="config-model-1",
        actor="act_demoadmin01",
    )
    assert "openai" not in aliases(registry)


def test_store_failure_hides_real_routes_only(
    configs: FakeConfigs, keys: InMemoryProviderSecrets, caplog: pytest.LogCaptureFixture
) -> None:
    configs.fail = True
    registry = GatewayProviderRegistry(make_settings(), configs, keys)
    with caplog.at_level(logging.WARNING):
        assert aliases(registry) == ["demo"]
        assert registry.resolve("openai") is None
    for record in caplog.records:
        assert synthetic_key("openai") not in record.getMessage()


def test_unknown_alias_and_gemini_are_not_resolved(
    configs: FakeConfigs, keys: InMemoryProviderSecrets
) -> None:
    configs.records["gemini"] = config("gemini", "google_gemini")
    keys.set("gemini", synthetic_key("gemini"))
    registry = GatewayProviderRegistry(make_settings(), configs, keys)
    assert registry.resolve("gemini") is None
    assert registry.resolve("unknown") is None
    assert registry.resolve("") is None


def test_http_client_is_created_lazily_once(
    configs: FakeConfigs, keys: InMemoryProviderSecrets, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[float] = []
    original = registry_module.build_http_client

    def counting(*, timeout_s: float) -> object:
        built.append(timeout_s)
        return original(timeout_s=timeout_s)

    monkeypatch.setattr(registry_module, "build_http_client", counting)
    registry = GatewayProviderRegistry(make_settings(GATEWAY_PROVIDER_TIMEOUT_S="9"), configs, keys)
    registry.resolve("demo")
    registry.routes()
    assert built == []
    registry.resolve("openai")
    registry.resolve("anthropic")
    assert built == [9.0]


def test_repr_has_no_secrets(configs: FakeConfigs, keys: InMemoryProviderSecrets) -> None:
    registry = GatewayProviderRegistry(make_settings(), configs, keys)
    assert synthetic_key("openai") not in repr(registry)
    resolved = registry.resolve("openai")
    assert resolved is not None
    assert synthetic_key("openai") not in repr(resolved)
