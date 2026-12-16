"""Control plane changes and their admin event in one transaction (INV-35, ADR-006).

Through the API against the real SQLite store: while the audit cannot be written, or when a
statement of the change fails with a driver error, every change answers 503 and leaves nothing
behind. Once the fault is gone, the same request succeeds and writes exactly one admin event.
Synthetic data only.
"""

from __future__ import annotations

import contextlib
import copy
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gateway.application.control import use_cases
from gateway.application.services import Services
from gateway.bootstrap import build_services, create_app
from gateway.domain.auth import Principal
from gateway.domain.stores import DEMO_ADMIN_ACTOR, DEMO_SERVICE_ACCOUNT_ID, StoreError
from gateway.platform.errors import ErrorCode, GatewayError
from gw_privacy.policy.defaults import default_policy_document
from httpx import Response

from tests.integration.control_plane.conftest import AdminClient

from .conftest import (
    admin_rows,
    committed_rows,
    failing_admin_events,
    failing_after_write,
    failing_statement,
    make_settings,
    row_counts,
    skipping_key_updates,
)

KEYS_PATH = f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"
#: Admin event of the login of the ``admin`` fixture (D1-10): it comes before every change.
LOGIN = ("session.created", "session", None)
CUSTOM_TERM = "Projekt Falkenstein"
ADMIN_ACTOR = DEMO_ADMIN_ACTOR
ADMIN = Principal(kind="session", actor_ref=ADMIN_ACTOR)


def _provider_secret() -> str:
    # Assembled at runtime so that no key-like literal lives in the repository.
    return "test-only-" + "provider-" + "Q" * 24


def _definition() -> dict[str, Any]:
    document = copy.deepcopy(default_policy_document())
    document["custom_terms"] = [CUSTOM_TERM]
    return document


def _application(admin: AdminClient) -> TestClient:
    """A client like an application: the gateway key without the console's session cookie.
    Both together are refused with 401 whatever the key's state (CK-03)."""
    return TestClient(admin.client.app, raise_server_exceptions=False)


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
    assert admin_rows(db_path) == [LOGIN, ("policy.created", "policy", created.json()["id"])]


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
        LOGIN,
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
    assert admin_rows(db_path) == [LOGIN, ("api_key.created", "api_key", created.json()["id"])]


def test_key_revocation_is_stored_only_with_its_admin_event(
    admin: AdminClient, db_path: Path
) -> None:
    created = admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()
    bearer = {"Authorization": "Bearer " + created["secret"]}
    application = _application(admin)
    before = row_counts(db_path)
    with failing_admin_events(db_path):
        response = admin.delete(f"/api/v1/keys/{created['id']}")
    _assert_unavailable(response)
    assert row_counts(db_path) == before
    (listed,) = admin.get(KEYS_PATH).json()["data"]
    assert listed["revoked_at"] is None
    assert application.get("/v1/models", headers=bearer).status_code == 200  # still valid

    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    assert application.get("/v1/models", headers=bearer).status_code == 401
    assert admin_rows(db_path) == [
        LOGIN,
        ("api_key.created", "api_key", created["id"]),
        ("api_key.revoked", "api_key", created["id"]),
    ]


def test_a_repeated_revocation_answers_204_without_a_second_event(
    admin: AdminClient, db_path: Path
) -> None:
    """W1, LZ-T15: revoking a revoked key changes nothing; ``revoked_at`` keeps the first time
    and there is exactly one ``api_key.revoked``."""
    created = admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()
    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    first = committed_rows(db_path)
    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    assert committed_rows(db_path) == first
    assert admin_rows(db_path) == [
        LOGIN,
        ("api_key.created", "api_key", created["id"]),
        ("api_key.revoked", "api_key", created["id"]),
    ]


def test_parallel_revocations_of_one_key_write_one_event(
    sqlite_services: Services, db_path: Path
) -> None:
    """LZ-T15, in parallel: both calls succeed, one revokes and records the event, the other
    finds the key revoked inside its own write transaction and records nothing."""
    stores = sqlite_services.stores
    assert stores is not None
    key = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ADMIN_ACTOR)
    start = threading.Barrier(2)
    errors: list[BaseException] = []

    def revoke(request_id: str) -> None:
        start.wait()
        try:
            use_cases.revoke_api_key(
                sqlite_services, ADMIN, request_id=request_id, key_id=key.record.key_id
            )
        except BaseException as exc:  # noqa: BLE001 - reported by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=revoke, args=(f"req_parallel{n}",)) for n in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert errors == []
    assert admin_rows(db_path) == [("api_key.revoked", "api_key", key.record.key_id)]
    (listed,) = stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID)
    assert listed.revoked_at is not None


#: Statements of a repeated revocation: the lookup of the key and its conditional update.
REVOCATION_STATEMENTS = {"lookup": r"SELECT\b.*\bFROM api_keys\b", "update": r"UPDATE api_keys\b"}


@pytest.mark.parametrize("pattern", REVOCATION_STATEMENTS.values(), ids=REVOCATION_STATEMENTS)
def test_a_failed_repeated_revocation_answers_503(
    admin: AdminClient, db_path: Path, pattern: str
) -> None:
    """W1 must not turn a failure into success: when a statement of a repeated revocation
    fails, the call answers 503, not 204, and nothing changes."""
    created = admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()
    bearer = {"Authorization": "Bearer " + created["secret"]}
    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    before = committed_rows(db_path)
    with failing_statement(pattern) as failed:
        response = admin.delete(f"/api/v1/keys/{created['id']}")
    assert failed, "the injected fault did not fire"
    _assert_unavailable(response)
    assert committed_rows(db_path) == before
    assert _application(admin).get("/v1/models", headers=bearer).status_code == 401  # revoked


def test_a_revocation_that_the_database_skips_answers_503(
    admin: AdminClient, db_path: Path
) -> None:
    """The update of a valid key reports 0 rows although the key was not revoked before (here
    a trigger skips it): the store fails closed, so the API never answers 204 for a key that
    stays valid."""
    created = admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()
    bearer = {"Authorization": "Bearer " + created["secret"]}
    before = committed_rows(db_path)
    with skipping_key_updates(db_path):
        response = admin.delete(f"/api/v1/keys/{created['id']}")
    _assert_unavailable(response)
    assert committed_rows(db_path) == before
    application = _application(admin)
    assert application.get("/v1/models", headers=bearer).status_code == 200  # not revoked

    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    assert application.get("/v1/models", headers=bearer).status_code == 401
    assert [row[0] for row in admin_rows(db_path)] == [
        LOGIN[0],
        "api_key.created",
        "api_key.revoked",
    ]


def test_unchanged_cannot_hide_a_failed_store_call(
    sqlite_services: Services, db_path: Path
) -> None:
    """A block that swallows a failed revocation and then reports "nothing changed" fails with
    503 instead of succeeding: the unit saw the store call fail (``Rollback``)."""
    stores = sqlite_services.stores
    assert stores is not None
    key = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ADMIN_ACTOR)
    before = committed_rows(db_path)
    with (
        failing_statement(r"UPDATE api_keys\b") as failed,
        pytest.raises(GatewayError) as raised,
        use_cases.admin_change(stores, ADMIN, request_id="req_swallow01") as change,
    ):
        with contextlib.suppress(StoreError):
            change.stores.api_keys.revoke_once(key.record.key_id, actor=ADMIN_ACTOR)
        change.unchanged()
    assert failed, "the injected fault did not fire"
    assert raised.value.code == ErrorCode.PRIVACY_UNAVAILABLE
    assert committed_rows(db_path) == before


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
        LOGIN,
        ("provider_config.created", "provider_config", created.json()["id"]),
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
    assert admin_rows(db_path) == [LOGIN]

    updated = admin.post("/api/v1/provider-configs", json=body)
    assert updated.status_code == 201
    assert updated.json()["status"] == "disabled"
    assert admin_rows(db_path) == [
        LOGIN,
        ("provider_config.updated", "provider_config", demo["id"]),
    ]


Setup = Callable[[AdminClient], str]
Change = Callable[[AdminClient, str], Response]


def _nothing(admin: AdminClient) -> str:
    return ""


def _draft_policy(admin: AdminClient) -> str:
    return str(admin.post("/api/v1/policies", json={"definition": _definition()}).json()["id"])


def _key(admin: AdminClient) -> str:
    return str(admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()["id"])


DEMO_DISABLED = {
    "name": "demo",
    "adapter_type": "demo_offline",
    "endpoint_ref": "demo-offline",
    "region_claim": "CH",
    "enabled": False,
}


@dataclass(frozen=True)
class Fault:
    """A change, its admin event and the table it writes first (the next statement fails)."""

    event: str
    setup: Setup
    change: Change
    table: str


DRIVER_FAULTS = [
    Fault(
        "policy.created",
        _nothing,
        lambda admin, _: admin.post("/api/v1/policies", json={"definition": _definition()}),
        "policies",
    ),
    Fault(
        "policy.activated",
        _draft_policy,
        lambda admin, policy_id: admin.post(f"/api/v1/policies/{policy_id}/activate"),
        "policy_activations",
    ),
    Fault(
        "api_key.created",
        _nothing,
        lambda admin, _: admin.post(KEYS_PATH, json={"expires_in_days": 30}),
        "api_keys",
    ),
    Fault(
        "api_key.revoked",
        _key,
        lambda admin, key_id: admin.delete(f"/api/v1/keys/{key_id}"),
        "api_keys",
    ),
    Fault(
        "provider_config.created",
        _nothing,
        lambda admin, _: admin.post(
            "/api/v1/provider-configs", json=_gemini(secret=_provider_secret())
        ),
        "provider_configs",
    ),
    Fault(
        "provider_config.updated",
        _nothing,
        lambda admin, _: admin.post("/api/v1/provider-configs", json=DEMO_DISABLED),
        "provider_configs",
    ),
]


@pytest.mark.parametrize("fault", DRIVER_FAULTS, ids=lambda fault: fault.event)
def test_a_driver_error_inside_a_change_leaves_nothing_behind(
    admin: AdminClient, sqlite_services: Services, db_path: Path, fault: Fault
) -> None:
    """The statement after the change's own write fails once (the read-back, or for the
    revocation the admin event). SQLite undoes only that statement, so the change must not go
    on. Key creation used to catch a failed read-back as a prefix collision: it stored a second
    key and committed the first one with it, never shown and never audited."""
    target = fault.setup(admin)
    before = committed_rows(db_path)
    with failing_after_write(fault.table) as failed:
        response = fault.change(admin, target)
    assert failed, "the injected fault did not fire"
    _assert_unavailable(response)
    assert "secret" not in response.text
    assert CUSTOM_TERM not in response.text
    assert committed_rows(db_path) == before  # the change is not visible, not even in part
    assert not sqlite_services.secrets.has("gemini")

    retried = fault.change(admin, target)
    assert retried.status_code in {200, 201, 204}
    (event,) = admin_rows(db_path)[len(before["admin_events"]) :]
    assert event[0] == fault.event
    if fault.event == "api_key.created":  # exactly one key, the one that was shown
        (key,) = set(committed_rows(db_path)["api_keys"]) - set(before["api_keys"])
        assert key[1] == retried.json()["id"] == event[2]


def test_audit_is_not_returned_when_its_read_cannot_be_audited(
    admin: AdminClient, db_path: Path
) -> None:
    admin.post(KEYS_PATH, json={"expires_in_days": 30})
    with failing_admin_events(db_path):
        response = admin.get("/api/v1/audit/events?stream=admin")
    _assert_unavailable(response)
    assert "api_key" not in response.text
    assert [row[0] for row in admin_rows(db_path)] == [LOGIN[0], "api_key.created"]
