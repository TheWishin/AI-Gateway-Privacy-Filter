"""Control plane changes and their admin event in one transaction (INV-35, ADR-006).

Through the API against the real SQLite store: while the audit cannot be written, every change
answers 503 and leaves nothing behind. Once it can be written again, the same request succeeds
and writes exactly one admin event. Synthetic data only.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gateway.application.services import Services
from gateway.bootstrap import build_services, create_app
from gateway.domain.stores import DEMO_SERVICE_ACCOUNT_ID
from gw_privacy.policy.defaults import default_policy_document
from httpx import Response

from tests.integration.control_plane.conftest import AdminClient

from .conftest import admin_rows, failing_admin_events, make_settings, row_counts

KEYS_PATH = f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"
CUSTOM_TERM = "Projekt Falkenstein"


def _provider_secret() -> str:
    # Assembled at runtime so that no key-like literal lives in the repository.
    return "test-only-" + "provider-" + "Q" * 24


def _definition() -> dict[str, Any]:
    document = copy.deepcopy(default_policy_document())
    document["custom_terms"] = [CUSTOM_TERM]
    return document


def _gemini(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": "gemini",
        "adapter_type": "google_gemini",
        "endpoint_ref": "gemini-public",
        "region_claim": "US",
        "enabled": False,
    }
    body.update(changes)
    return body


def _assert_unavailable(response: Response) -> None:
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"


@pytest.fixture
def sqlite_services(db_path: Path) -> Services:
    return build_services(make_settings(db_path))


@pytest.fixture
def admin(sqlite_services: Services) -> Iterator[AdminClient]:
    app = create_app(sqlite_services.settings, sqlite_services)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield AdminClient(client)


def test_policy_creation_is_stored_only_with_its_admin_event(
    admin: AdminClient, db_path: Path
) -> None:
    before = row_counts(db_path)
    with failing_admin_events(db_path):
        response = admin.post("/api/v1/policies", json={"definition": _definition()})
    _assert_unavailable(response)
    assert CUSTOM_TERM not in response.text
    assert row_counts(db_path) == before
    assert [p["version"] for p in admin.get("/api/v1/policies").json()["data"]] == [1]

    created = admin.post("/api/v1/policies", json={"definition": _definition()})
    assert created.status_code == 201
    assert created.json()["version"] == 2
    assert admin_rows(db_path) == [("policy.created", "policy", created.json()["id"])]


def test_policy_activation_is_stored_only_with_its_admin_event(
    admin: AdminClient, db_path: Path
) -> None:
    created = admin.post("/api/v1/policies", json={"definition": _definition()}).json()
    activate = f"/api/v1/policies/{created['id']}/activate"
    before = row_counts(db_path)
    with failing_admin_events(db_path):
        response = admin.post(activate)
    _assert_unavailable(response)
    assert row_counts(db_path) == before
    statuses = {p["version"]: p["status"] for p in admin.get("/api/v1/policies").json()["data"]}
    assert statuses == {1: "active", 2: "draft"}

    activated = admin.post(activate)
    assert activated.status_code == 200
    assert activated.json()["version"] == 2
    assert admin_rows(db_path) == [
        ("policy.created", "policy", created["id"]),
        ("policy.activated", "policy", created["id"]),
    ]


def test_key_creation_is_stored_only_with_its_admin_event(
    admin: AdminClient, db_path: Path
) -> None:
    before = row_counts(db_path)
    with failing_admin_events(db_path):
        response = admin.post(KEYS_PATH, json={"expires_in_days": 30})
    _assert_unavailable(response)
    assert "secret" not in response.text  # the key was never shown
    assert row_counts(db_path) == before  # and never stored, not even as revoked
    assert admin.get(KEYS_PATH).json()["data"] == []

    created = admin.post(KEYS_PATH, json={"expires_in_days": 30})
    assert created.status_code == 201
    assert admin_rows(db_path) == [("api_key.created", "api_key", created.json()["id"])]


def test_key_revocation_is_stored_only_with_its_admin_event(
    admin: AdminClient, db_path: Path
) -> None:
    created = admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()
    bearer = {"Authorization": "Bearer " + created["secret"]}
    before = row_counts(db_path)
    with failing_admin_events(db_path):
        response = admin.delete(f"/api/v1/keys/{created['id']}")
    _assert_unavailable(response)
    assert row_counts(db_path) == before
    (listed,) = admin.get(KEYS_PATH).json()["data"]
    assert listed["revoked_at"] is None
    assert admin.client.get("/v1/models", headers=bearer).status_code == 200  # still valid

    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    assert admin.client.get("/v1/models", headers=bearer).status_code == 401
    assert admin_rows(db_path) == [
        ("api_key.created", "api_key", created["id"]),
        ("api_key.revoked", "api_key", created["id"]),
    ]


def test_provider_config_creation_is_stored_only_with_its_admin_event(
    admin: AdminClient, sqlite_services: Services, db_path: Path
) -> None:
    before = row_counts(db_path)
    with failing_admin_events(db_path):
        response = admin.post("/api/v1/provider-configs", json=_gemini(secret=_provider_secret()))
    _assert_unavailable(response)
    assert _provider_secret() not in response.text
    assert row_counts(db_path) == before
    names = {c["name"] for c in admin.get("/api/v1/provider-configs").json()["data"]}
    assert names == {"demo"}
    assert not sqlite_services.secrets.has("gemini")  # the secret store was not touched

    created = admin.post("/api/v1/provider-configs", json=_gemini(secret=_provider_secret()))
    assert created.status_code == 201
    assert created.json()["secret_set"] is True
    assert admin_rows(db_path) == [
        ("provider_config.created", "provider_config", created.json()["id"])
    ]


def test_provider_config_update_is_stored_only_with_its_admin_event(
    admin: AdminClient, db_path: Path
) -> None:
    configs = {c["name"]: c for c in admin.get("/api/v1/provider-configs").json()["data"]}
    demo = configs["demo"]
    body = {
        "name": "demo",
        "adapter_type": "demo_offline",
        "endpoint_ref": demo["endpoint_ref"],
        "region_claim": demo["region_claim"],
        "enabled": False,
    }
    with failing_admin_events(db_path):
        response = admin.post("/api/v1/provider-configs", json=body)
    _assert_unavailable(response)
    configs = {c["name"]: c for c in admin.get("/api/v1/provider-configs").json()["data"]}
    assert configs["demo"]["status"] == "approved"
    assert configs["demo"]["approved_at"] == demo["approved_at"]
    assert admin_rows(db_path) == []

    updated = admin.post("/api/v1/provider-configs", json=body)
    assert updated.status_code == 201
    assert updated.json()["status"] == "disabled"
    assert admin_rows(db_path) == [("provider_config.updated", "provider_config", demo["id"])]


def test_audit_is_not_returned_when_its_read_cannot_be_audited(
    admin: AdminClient, db_path: Path
) -> None:
    admin.post(KEYS_PATH, json={"expires_in_days": 30})
    with failing_admin_events(db_path):
        response = admin.get("/api/v1/audit/events?stream=admin")
    _assert_unavailable(response)
    assert "api_key" not in response.text
    assert [row[0] for row in admin_rows(db_path)] == ["api_key.created"]
