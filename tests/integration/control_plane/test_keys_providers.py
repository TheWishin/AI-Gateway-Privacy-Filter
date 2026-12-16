"""Service accounts, API keys and provider configs of the control plane (D1-10)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gateway.application.services import Services
from gateway.domain.stores import DEMO_SERVICE_ACCOUNT_ID
from gateway.platform.config import Settings, load_settings

from tests.conftest import TEST_ENV
from tests.integration.control_plane.conftest import AdminClient, build_app
from tests.integration.control_plane.fakes import FakeClock, FakeStores

KEYS_PATH = f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"
OTHER_ACCOUNT = "00000000-0000-4000-8000-0000000000b2"


def _provider_secret() -> str:
    # Assembled at runtime so that no key-like literal lives in the repository.
    return "sk-" + "test-" + "Z" * 32


def _provider(name: str = "openai", **changes: Any) -> dict[str, Any]:
    adapters = {
        "demo": "demo_offline",
        "openai": "openai_compatible_external",
        "anthropic": "anthropic",
        "gemini": "google_gemini",
    }
    body: dict[str, Any] = {
        "name": name,
        "adapter_type": adapters[name],
        "endpoint_ref": f"{name}-public",
        "region_claim": "US",
    }
    body.update(changes)
    return body


# --- Service accounts and keys --------------------------------------------------------------------


def test_service_account_list_shows_demo_account(admin: AdminClient) -> None:
    response = admin.get("/api/v1/service-accounts")
    assert response.status_code == 200
    body = response.json()
    assert body["next_cursor"] is None
    (account,) = body["data"]
    assert account["id"] == DEMO_SERVICE_ACCOUNT_ID
    assert account["status"] == "active"
    assert set(account["scopes"]) == {"chat:invoke", "models:read", "privacy:preview"}
    assert account["model_aliases"] == []


def test_issue_and_revoke_keys_with_admin_events(
    admin: AdminClient, fake_stores: FakeStores, clock: FakeClock
) -> None:
    created = admin.post(KEYS_PATH, json={"expires_in_days": 90})
    assert created.status_code == 201
    body = created.json()
    assert set(body) == {
        "id",
        "service_account_id",
        "prefix",
        "created_at",
        "expires_at",
        "revoked_at",
        "secret",
    }
    assert body["revoked_at"] is None
    event = fake_stores.audit.admin_events()[-1]
    assert (event.event_type, event.resource_type, event.resource_id) == (
        "api_key.created",
        "api_key",
        body["id"],
    )
    assert body["secret"] not in repr(fake_stores.audit.records)

    assert admin.delete(f"/api/v1/keys/{body['id']}").status_code == 204
    (listed,) = admin.get(KEYS_PATH).json()["data"]
    assert listed["revoked_at"] is not None
    clock.advance(timedelta(minutes=5))
    # W1: a repeated revocation answers 204, changes nothing and writes no second event.
    assert admin.delete(f"/api/v1/keys/{body['id']}").status_code == 204
    assert admin.get(KEYS_PATH).json()["data"] == [listed]
    assert [e.event_type for e in fake_stores.audit.admin_events()] == [
        "session.created",  # the login of the fixture
        "api_key.created",
        "api_key.revoked",
    ]


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"expires_in_days": 0}, 400),
        ({"expires_in_days": 366}, 400),
        ({"expires_in_days": "30"}, 400),
        ({"expires_in_days": 30, "scopes": ["policy:write"]}, 400),
        ({}, 400),
    ],
)
def test_invalid_key_requests(admin: AdminClient, body: dict[str, Any], status: int) -> None:
    assert admin.post(KEYS_PATH, json=body).status_code == status


def test_unknown_service_account_and_key(admin: AdminClient) -> None:
    other = f"/api/v1/service-accounts/{OTHER_ACCOUNT}/keys"
    assert admin.post(other, json={"expires_in_days": 30}).status_code == 404
    assert admin.get(other).status_code == 404
    assert admin.delete("/api/v1/keys/00000000-0000-4000-8000-0000000000c9").status_code == 404
    assert admin.delete("/api/v1/keys/not-a-uuid").status_code == 400
    assert (
        admin.post("/api/v1/service-accounts/x/keys", json={"expires_in_days": 1}).status_code
        == 400
    )


def test_key_is_not_handed_out_without_admin_event(
    admin: AdminClient, fake_stores: FakeStores
) -> None:
    fake_stores.audit.fail_admin = True
    response = admin.post(KEYS_PATH, json={"expires_in_days": 30})
    assert response.status_code == 503
    assert "secret" not in response.text
    # Rolled back with its admin event (INV-35): no key, not even a revoked one, is stored.
    assert fake_stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == []
    # Only the login of the fixture, written before the fault.
    assert [e.event_type for e in fake_stores.audit.admin_events()] == ["session.created"]


def test_key_list_pagination(admin: AdminClient, clock: Any) -> None:
    ids = []
    for _ in range(3):
        ids.append(admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()["id"])
        clock.advance(timedelta(seconds=1))
    first = admin.get(f"{KEYS_PATH}?limit=2").json()
    assert [k["id"] for k in first["data"]] == [ids[2], ids[1]]
    second = admin.get(f"{KEYS_PATH}?limit=2&cursor={first['next_cursor']}").json()
    assert [k["id"] for k in second["data"]] == [ids[0]]
    assert second["next_cursor"] is None


# --- Provider configs -----------------------------------------------------------------------------


def test_list_provider_configs_never_shows_secrets(admin: AdminClient, services: Services) -> None:
    services.secrets.set("openai", _provider_secret())
    admin.post("/api/v1/provider-configs", json=_provider("openai", enabled=False))
    response = admin.get("/api/v1/provider-configs")
    assert response.status_code == 200
    configs = {c["name"]: c for c in response.json()["data"]}
    assert configs["demo"]["secret_set"] is False
    assert configs["demo"]["status"] == "approved"
    assert configs["openai"]["secret_set"] is True
    assert _provider_secret() not in response.text


def test_real_provider_cannot_be_enabled_while_disallowed(
    admin: AdminClient, services: Services, fake_stores: FakeStores
) -> None:
    response = admin.post(
        "/api/v1/provider-configs", json=_provider("anthropic", secret=_provider_secret())
    )
    assert response.status_code == 403
    assert response.json()["error"]["details"] == {"reason": "REAL_PROVIDERS_DISABLED"}
    assert not services.secrets.has("anthropic")
    assert fake_stores.provider_configs.get("anthropic") is None
    assert _provider_secret() not in response.text


def test_secret_is_write_only(
    admin: AdminClient,
    services: Services,
    fake_stores: FakeStores,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    secret = _provider_secret()
    response = admin.post(
        "/api/v1/provider-configs",
        json=_provider("gemini", enabled=False, secret=secret, model="model-from-config-1"),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["secret_set"] is True
    assert body["status"] == "disabled"
    assert body["model"] == "model-from-config-1"
    assert "secret" not in body
    assert secret not in response.text
    assert services.secrets.get("gemini") == secret
    assert secret not in caplog.text
    assert secret not in repr(services)
    assert secret not in repr(fake_stores.provider_configs.list())
    event = fake_stores.audit.admin_events()[-1]
    assert (event.event_type, event.resource_id) == ("provider_config.created", body["id"])
    again = admin.post("/api/v1/provider-configs", json=_provider("gemini", enabled=False))
    assert again.status_code == 201
    assert again.json()["secret_set"] is True  # unchanged without a new secret
    assert fake_stores.audit.admin_events()[-1].event_type == "provider_config.updated"


def test_real_provider_can_be_enabled_when_allowed(tmp_path: Any, services: Services) -> None:
    settings: Settings = load_settings(
        dict(
            TEST_ENV,
            GATEWAY_ALLOW_REAL_PROVIDERS="true",
            GATEWAY_DATABASE_PATH=str(tmp_path / "x.sqlite3"),
        )
    )
    services.settings = settings
    admin = AdminClient(TestClient(build_app(settings, services), raise_server_exceptions=False))
    response = admin.post(
        "/api/v1/provider-configs", json=_provider("openai", secret=_provider_secret())
    )
    assert response.status_code == 201
    assert response.json()["status"] == "approved"
    assert response.json()["approved_at"] is not None


@pytest.mark.parametrize(
    "body",
    [
        _provider("openai", adapter_type="anthropic", enabled=False),
        _provider("demo", secret="x" * 12),
        _provider("openai", enabled=False, endpoint_ref="https://evil.example/v1"),
        _provider("openai", enabled=False, region_claim="ch"),
        _provider("openai", enabled=False, secret="short"),
        {**_provider("openai", enabled=False), "url": "https://evil.example"},
        {**_provider("openai", enabled=False), "name": "custom"},
    ],
)
def test_invalid_provider_configs_are_400(admin: AdminClient, body: dict[str, Any]) -> None:
    response = admin.post("/api/v1/provider-configs", json=body)
    assert response.status_code == 400
    assert "evil" not in response.text
    assert "x" * 12 not in response.text


def test_demo_provider_can_be_disabled_and_enabled(admin: AdminClient) -> None:
    off = admin.post("/api/v1/provider-configs", json=_provider("demo", enabled=False))
    assert off.status_code == 201
    assert off.json()["status"] == "disabled"
    on = admin.post("/api/v1/provider-configs", json=_provider("demo"))
    assert on.json()["status"] == "approved"
    assert on.json()["id"] == off.json()["id"]
