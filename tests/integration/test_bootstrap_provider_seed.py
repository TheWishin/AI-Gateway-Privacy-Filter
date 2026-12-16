"""Provider configs seeded from the environment at startup (D1 integration).

A provider whose key comes from the environment shows up in the admin UI as configured but
disabled. It only becomes routable after the admin enables it. Synthetic values only.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pytest
from gateway.adapters.persistence.sqlite import build_stores
from gateway.bootstrap import build_services, seed_env_provider_configs
from gateway.domain.stores import DEMO_ADMIN_ACTOR, Stores
from gateway.platform.config import Settings, load_settings

KEY = "dummy-" + "local-check-0001"


def _settings(db: Path, **extra: str) -> Settings:
    env: dict[str, str] = {
        "GATEWAY_ADMIN_PASSWORD": "test-only-password-0001",
        "GATEWAY_KEY_PEPPER": "test-only-pepper-000000000000000000000001",
        "GATEWAY_DATABASE_PATH": str(db),
    }
    env.update(extra)
    return load_settings(env)


def _real(**extra: str) -> Mapping[str, str]:
    return {"GATEWAY_ALLOW_REAL_PROVIDERS": "true", **extra}


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "data" / "seed.sqlite3"


def test_env_key_creates_disabled_config_without_model(db: Path) -> None:
    settings = _settings(
        db, **_real(GATEWAY_OPENAI_API_KEY=KEY, GATEWAY_OPENAI_MODEL="local-check-model")
    )
    services = build_services(settings)
    assert services.stores is not None
    record = services.stores.provider_configs.get("openai")
    assert record is not None
    assert record.status == "disabled"
    assert record.adapter_type == "openai_compatible_external"
    assert record.model is None
    assert services.stores.provider_configs.get("anthropic") is None
    assert services.secrets.has("openai")


def test_disabled_seed_is_not_routable_until_enabled(db: Path) -> None:
    settings = _settings(
        db, **_real(GATEWAY_OPENAI_API_KEY=KEY, GATEWAY_OPENAI_MODEL="local-check-model")
    )
    services = build_services(settings)
    assert services.stores is not None and services.providers is not None
    assert [route.alias for route in services.providers.routes()] == ["demo"]
    assert services.providers.resolve("openai") is None

    services.stores.provider_configs.upsert(
        name="openai",
        adapter_type="openai_compatible_external",
        endpoint_ref="openai",
        region_claim="US",
        status="approved",
        model=None,
        actor=DEMO_ADMIN_ACTOR,
    )
    assert "openai" in [route.alias for route in services.providers.routes()]


@pytest.mark.parametrize(
    "extra",
    [
        {"GATEWAY_OPENAI_API_KEY": KEY},  # flag off
        {"GATEWAY_ALLOW_REAL_PROVIDERS": "true"},  # no key
    ],
)
def test_no_seed_without_flag_and_key(db: Path, extra: dict[str, str]) -> None:
    services = build_services(_settings(db, **extra))
    assert services.stores is not None
    assert services.stores.provider_configs.get("openai") is None


def test_existing_record_is_never_changed(db: Path) -> None:
    stores: Stores = build_stores(_settings(db))
    stores.provider_configs.upsert(
        name="anthropic",
        adapter_type="anthropic",
        endpoint_ref="anthropic",
        region_claim="US",
        status="approved",
        model="configured-in-ui",
        actor=DEMO_ADMIN_ACTOR,
    )
    settings = _settings(db, **_real(GATEWAY_ANTHROPIC_API_KEY=KEY))
    seed_env_provider_configs(settings, stores)
    record = stores.provider_configs.get("anthropic")
    assert record is not None
    assert record.status == "approved"
    assert record.model == "configured-in-ui"


def test_seed_failure_leaves_provider_unconfigured(
    db: Path, caplog: pytest.LogCaptureFixture
) -> None:
    stores = build_stores(_settings(db))

    class Failing:
        def get(self, name: str) -> None:
            raise RuntimeError("store down " + KEY)

    broken = Stores(
        policies=stores.policies,
        audit=stores.audit,
        api_keys=stores.api_keys,
        provider_configs=Failing(),  # type: ignore[arg-type]
        usage=stores.usage,
        unit_of_work=stores.unit_of_work,
    )
    seed_env_provider_configs(_settings(db, **_real(GATEWAY_OPENAI_API_KEY=KEY)), broken)
    assert stores.provider_configs.get("openai") is None
    assert "provider_seed_failed" in caplog.text
    assert KEY not in caplog.text
