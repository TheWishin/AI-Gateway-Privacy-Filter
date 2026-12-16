"""Policy versions: list, read, create (validated by the policy engine), activate (D1-10)."""

from __future__ import annotations

import copy
import json
import logging
import re
from collections.abc import Mapping
from typing import Any

import gw_privacy.policy
import pytest
from gw_privacy.policy import PolicyError, default_policy_document
from gw_privacy.types import PolicySnapshot

from tests.integration.control_plane.conftest import AdminClient
from tests.integration.control_plane.fakes import FakeStores

CUSTOM_TERM = "Projekt Falkenstein"


def _definition(**changes: Any) -> dict[str, Any]:
    document = copy.deepcopy(default_policy_document())
    document.update(changes)
    return document


def _with_action(entity: str, action: str) -> dict[str, Any]:
    document = _definition()
    for rule in document["rules"]:
        if rule["entity"] == entity:
            rule["action"] = action
    return document


def _create(admin: AdminClient, definition: Mapping[str, Any]) -> Any:
    return admin.post("/api/v1/policies", json={"definition": definition})


def test_list_shows_seeded_active_version(admin: AdminClient) -> None:
    response = admin.get("/api/v1/policies")
    assert response.status_code == 200
    body = response.json()
    assert body["next_cursor"] is None
    assert len(body["data"]) == 1
    summary = body["data"][0]
    assert summary["version"] == 1
    assert summary["status"] == "active"
    assert re.fullmatch(r"[a-f0-9]{64}", summary["digest"])
    assert "definition" not in summary


@pytest.mark.usefixtures("policy_engine")
def test_create_stores_new_draft_and_audits_without_content(
    admin: AdminClient, fake_stores: FakeStores
) -> None:
    definition = _definition(custom_terms=[CUSTOM_TERM])
    response = _create(admin, definition)
    assert response.status_code == 201
    body = response.json()
    assert body["version"] == 2
    assert body["status"] == "draft"
    assert body["definition"]["custom_terms"] == [CUSTOM_TERM]
    assert body["relaxes_active_policy"] is False
    assert response.headers["location"] == f"/api/v1/policies/{body['id']}"
    assert re.fullmatch(r'"[A-Za-z0-9_-]{1,64}"', response.headers["etag"])
    active = fake_stores.policies.active()
    assert active is not None
    assert active.version == 1  # creating never activates
    event = fake_stores.audit.admin_events()[-1]
    assert (event.event_type, event.resource_type, event.resource_id) == (
        "policy.created",
        "policy",
        body["id"],
    )
    assert event.actor_ref == "act_demoadmin01"
    assert CUSTOM_TERM not in repr(fake_stores.audit.records)


@pytest.mark.usefixtures("policy_engine")
def test_platform_minimum_violation_is_400_with_pointer_only(
    admin: AdminClient, fake_stores: FakeStores, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    definition = _with_action("SECRET", "allow")
    definition["custom_terms"] = [CUSTOM_TERM]
    response = _create(admin, definition)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "INVALID_REQUEST"
    assert error["details"] == {
        "reason": "PLATFORM_MINIMUM_VIOLATION",
        "param": "/definition/rules/0/action",
    }
    assert CUSTOM_TERM not in response.text
    assert CUSTOM_TERM not in caplog.text
    assert len(fake_stores.policies.list()) == 1
    # Only the login of the fixture: the refused definition writes no event.
    assert [e.event_type for e in fake_stores.audit.admin_events()] == ["session.created"]


@pytest.mark.parametrize(
    ("code", "pointer", "expected"),
    [
        ("UNKNOWN_FIELD", "/rules/2", {"reason": "UNKNOWN_FIELD", "param": "/definition/rules/2"}),
        (
            "INVALID_TERM",
            "/custom_terms/0",
            {"reason": "INVALID_VALUE", "param": "/definition/custom_terms/0"},
        ),
        # A pointer that would carry a value or custom term is dropped entirely.
        ("INVALID_TERM", "/custom_terms/projekt_falkenstein", {"reason": "INVALID_VALUE"}),
        ("INVALID_TERM", "/custom_terms/" + CUSTOM_TERM, {"reason": "INVALID_VALUE"}),
        ("DUPLICATE_RULE", "", {"reason": "INVALID_VALUE"}),
    ],
)
def test_policy_errors_map_to_reason_and_safe_pointer(
    admin: AdminClient,
    monkeypatch: pytest.MonkeyPatch,
    code: str,
    pointer: str,
    expected: dict[str, str],
) -> None:
    def failing(document: Mapping[str, object], *, policy_id: str, version: int) -> PolicySnapshot:
        raise PolicyError(code, pointer)

    monkeypatch.setattr(gw_privacy.policy, "parse_policy", failing)
    response = _create(admin, _definition(custom_terms=[CUSTOM_TERM]))
    assert response.status_code == 400
    assert response.json()["error"]["details"] == expected
    assert CUSTOM_TERM not in response.text


def test_unavailable_policy_engine_fails_closed(
    admin: AdminClient, fake_stores: FakeStores, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(*_args: object, **_kwargs: object) -> None:
        raise NotImplementedError

    monkeypatch.setattr(gw_privacy.policy, "parse_policy", unavailable)
    response = _create(admin, _definition())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    assert len(fake_stores.policies.list()) == 1


@pytest.mark.usefixtures("policy_engine")
@pytest.mark.parametrize(
    ("definition", "reason"),
    [
        (_definition(schema_version=1), "INVALID_VALUE"),
        (_definition(mode="monitor"), "INVALID_VALUE"),
        (_definition(rules=[]), "LIMIT_EXCEEDED"),
        (_definition(custom_terms=["x"]), "INVALID_VALUE"),
        (_definition(unexpected=True), "UNKNOWN_FIELD"),
    ],
)
def test_schema_violations_are_400(
    admin: AdminClient, definition: dict[str, Any], reason: str
) -> None:
    response = _create(admin, definition)
    assert response.status_code == 400
    assert response.json()["error"]["details"]["reason"] == reason
    assert "unexpected" not in response.text


@pytest.mark.usefixtures("policy_engine")
def test_duplicate_json_keys_are_rejected(admin: AdminClient) -> None:
    raw = json.dumps({"definition": _definition()})[:-1] + ', "definition": {}}'
    response = admin.post(
        "/api/v1/policies", content=raw, headers={"content-type": "application/json"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["details"]["reason"] == "DUPLICATE_KEY"


def test_get_policy_with_etag_and_errors(admin: AdminClient) -> None:
    listed = admin.get("/api/v1/policies").json()["data"][0]
    response = admin.get(f"/api/v1/policies/{listed['id']}")
    assert response.status_code == 200
    assert response.json()["definition"]["schema_version"] == 2
    assert response.json()["relaxes_active_policy"] is None
    assert response.headers["etag"].startswith('"')
    assert admin.get("/api/v1/policies/00000000-0000-4000-8000-0000000000ff").status_code == 404
    assert admin.get("/api/v1/policies/not-a-uuid").status_code == 400


@pytest.mark.usefixtures("policy_engine")
def test_activate_new_version_supersedes_old(admin: AdminClient, fake_stores: FakeStores) -> None:
    first = admin.get("/api/v1/policies").json()["data"][0]["id"]
    created = _create(admin, _definition(custom_terms=[CUSTOM_TERM])).json()
    etag = admin.get(f"/api/v1/policies/{created['id']}").headers["etag"]
    response = admin.post(f"/api/v1/policies/{created['id']}/activate", headers={"If-Match": etag})
    assert response.status_code == 200
    body = response.json()
    assert body["policy_id"] == created["id"]
    assert body["version"] == 2
    assert body["replaced_policy_id"] == first
    assert body["relaxation"] is False
    assert body["approved_by"] == "act_demoadmin01"
    statuses = {p["id"]: p["status"] for p in admin.get("/api/v1/policies").json()["data"]}
    assert statuses == {created["id"]: "active", first: "superseded"}
    event = fake_stores.audit.admin_events()[-1]
    assert (event.event_type, event.resource_id) == ("policy.activated", created["id"])
    # The old ETag no longer matches once the state changed.
    stale = admin.post(f"/api/v1/policies/{created['id']}/activate", headers={"If-Match": etag})
    assert stale.status_code == 412


@pytest.mark.usefixtures("policy_engine")
def test_activation_reports_relaxation(admin: AdminClient) -> None:
    weaker = _with_action("IBAN", "pseudonymize")
    created = _create(admin, weaker).json()
    assert created["relaxes_active_policy"] is True
    response = admin.post(f"/api/v1/policies/{created['id']}/activate")
    assert response.status_code == 200
    assert response.json()["relaxation"] is True


@pytest.mark.usefixtures("policy_engine")
def test_activation_errors(admin: AdminClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = _create(admin, _definition()).json()
    unknown = admin.post("/api/v1/policies/00000000-0000-4000-8000-0000000000ff/activate")
    assert unknown.status_code == 404
    bad_etag = admin.post(f"/api/v1/policies/{created['id']}/activate", headers={"If-Match": "*"})
    assert bad_etag.status_code == 400
    wrong = admin.post(f"/api/v1/policies/{created['id']}/activate", headers={"If-Match": '"abc"'})
    assert wrong.status_code == 412

    def failing(document: Mapping[str, object], *, policy_id: str, version: int) -> PolicySnapshot:
        raise PolicyError("PLATFORM_MINIMUM_VIOLATION", "/rules/0/action")

    monkeypatch.setattr(gw_privacy.policy, "parse_policy", failing)
    revalidated = admin.post(f"/api/v1/policies/{created['id']}/activate")
    assert revalidated.status_code == 400
    assert revalidated.json()["error"]["details"]["reason"] == "PLATFORM_MINIMUM_VIOLATION"


@pytest.mark.usefixtures("policy_engine")
def test_list_pagination_and_cursor_binding(admin: AdminClient) -> None:
    for _ in range(3):
        assert _create(admin, _definition()).status_code == 201
    first = admin.get("/api/v1/policies?limit=2").json()
    assert [p["version"] for p in first["data"]] == [4, 3]
    cursor = first["next_cursor"]
    assert cursor
    second = admin.get(f"/api/v1/policies?limit=2&cursor={cursor}").json()
    assert [p["version"] for p in second["data"]] == [2, 1]
    assert second["next_cursor"] is None
    drafts = admin.get("/api/v1/policies?status=draft").json()["data"]
    assert {p["version"] for p in drafts} == {2, 3, 4}
    # Cursor bound to the filter, tampering detected, values never echoed.
    assert admin.get(f"/api/v1/policies?status=draft&cursor={cursor}").status_code == 400
    tampered = cursor[:-1] + ("A" if cursor[-1] != "A" else "B")
    assert admin.get(f"/api/v1/policies?cursor={tampered}").status_code == 400
    for query in ("limit=0", "limit=101", "limit=x", "status=deleted", "page=2", "limit=1&limit=2"):
        response = admin.get(f"/api/v1/policies?{query}")
        assert response.status_code == 400, query
        assert "deleted" not in response.text


def test_store_failure_is_503(admin: AdminClient, fake_stores: FakeStores) -> None:
    fake_stores.policies.fail = True
    assert admin.get("/api/v1/policies").status_code == 503


def test_real_policy_engine_accepts_valid_and_rejects_invalid(admin: AdminClient) -> None:
    # Runs against the merged D1-04 engine, without the fake.
    assert _create(admin, _definition()).status_code == 201
    response = _create(admin, _definition(unexpected=True))
    assert response.status_code == 400
    assert response.json()["error"]["details"]["reason"] == "UNKNOWN_FIELD"
    assert "unexpected" not in response.text
