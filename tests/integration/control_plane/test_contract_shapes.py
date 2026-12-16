"""Success responses of the control plane match gateway-d1.yaml on presence and ``null`` (D1-10).

The contract declares most optional properties without ``null``: without a value they are left
out (AuditEvent, UsageRow, the count objects, ``Me.csrf_token``). Properties typed with ``null``
stay present, required or not (``next_cursor``, ``revoked_at``, ``approved_at``,
``relaxes_active_policy``, ``replaced_policy_id``, ``activated_at``, ``model``, ...).
gateway-v1.yaml declares the same for every schema used here except the D1 proposals.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gateway.domain.stores import DEMO_SERVICE_ACCOUNT_ID, AuditRecord, UsageDay
from gw_privacy.policy import default_policy_document

from tests.integration.control_plane.conftest import START, AdminClient, login
from tests.integration.control_plane.contract import contract_problems
from tests.integration.control_plane.fakes import FakeClock, FakeStores

AUDIT = "/api/v1/audit/events"
KEYS = "/api/v1/service-accounts/{service_account_id}/keys"
KEYS_PATH = KEYS.format(service_account_id=DEMO_SERVICE_ACCOUNT_ID)
#: Request fields that only an end event can carry.
END_ONLY = ("error_code", "provider_dispatched", "latency_ms", "tokens_in", "tokens_out")
ADMIN_ONLY = ("resource_type", "resource_id")


def _request_record(n: int, event_type: str, **fields: Any) -> AuditRecord:
    return AuditRecord(
        event_id=f"00000000-0000-4000-8000-{n:012d}",
        stream="request",
        event_type=event_type,
        occurred_at=START - timedelta(minutes=10 - n),
        request_id=f"req_shape{n:04d}",
        actor_ref="act_demoadmin01",
        route="demo",
        policy_version="1",
        **fields,
    )


def _nulls(body: object, path: str = "$") -> list[str]:
    if isinstance(body, dict):
        return [p for key, item in body.items() for p in _nulls(item, f"{path}.{key}")]
    if isinstance(body, list):
        return [p for index, item in enumerate(body) for p in _nulls(item, f"{path}[{index}]")]
    return [path] if body is None else []


def test_request_events_leave_out_fields_without_value(
    admin: AdminClient, fake_stores: FakeStores
) -> None:
    fake_stores.audit.records.extend(
        [
            # Start: the decision of the input check, nothing about the provider yet.
            _request_record(
                1,
                "request.started",
                status="started",
                decision="block",
                category_counts={"CH_ID": 1},
            ),
            # End of an input block: no decision, no counts, nothing transmitted.
            _request_record(
                2,
                "request.blocked",
                status="blocked",
                error_code="POLICY_BLOCKED",
                provider_dispatched=False,
                latency_ms=4,
            ),
            # End after a provider error: no decision (the console shows «Fehler»).
            _request_record(
                3,
                "request.failed",
                status="failed",
                error_code="PROVIDER_ERROR",
                provider_dispatched=True,
                latency_ms=1500,
            ),
        ]
    )
    response = admin.get(AUDIT)
    assert response.status_code == 200
    assert contract_problems(response, "GET", AUDIT) == []
    body = response.json()
    assert body["next_cursor"] is None  # required and nullable: still sent
    failed, blocked, started = body["data"]
    assert _nulls(body["data"]) == []
    assert (started["decision"], started["category_counts"]) == ("block", {"CH_ID": 1})
    assert [key for key in (*END_ONLY, *ADMIN_ONLY) if key in started] == []
    for end in (blocked, failed):
        assert "decision" not in end
        assert "category_counts" not in end
        assert "tokens_in" not in end
        assert [key for key in ADMIN_ONLY if key in end] == []
    assert (blocked["provider_dispatched"], blocked["error_code"]) == (False, "POLICY_BLOCKED")
    assert (failed["provider_dispatched"], failed["error_code"]) == (True, "PROVIDER_ERROR")


def test_admin_events_carry_no_request_fields(admin: AdminClient, clock: FakeClock) -> None:
    clock.advance(timedelta(seconds=1))  # after the login of the fixture (stable order)
    assert admin.post(KEYS_PATH, json={"expires_in_days": 5}).status_code == 201
    clock.advance(timedelta(seconds=1))
    assert admin.get(AUDIT).status_code == 200  # writes «audit.read» without a resource id
    clock.advance(timedelta(seconds=1))
    response = admin.get(AUDIT, params={"stream": "admin"})
    assert response.status_code == 200
    assert contract_problems(response, "GET", AUDIT) == []
    read, created, login = response.json()["data"]
    base = {"id", "stream", "event_type", "occurred_at", "request_id", "actor_ref"}
    assert (read["event_type"], set(read)) == ("audit.read", base | {"resource_type"})
    assert (created["event_type"], set(created)) == ("api_key.created", base | set(ADMIN_ONLY))
    # The login of the fixture: no session reference, no reason.
    assert (login["event_type"], set(login)) == ("session.created", base | {"resource_type"})


def test_usage_rows_leave_out_missing_counts(admin: AdminClient, fake_stores: FakeStores) -> None:
    fake_stores.usage.rows.extend(
        [
            UsageDay(
                day=date(2026, 12, 14),
                route="demo",
                requests=3,
                tokens_in=30,
                tokens_out=60,
                decision_counts={"allow": 3},
                category_counts={},  # no findings
            ),
            UsageDay(
                day=date(2026, 12, 15),
                route="demo",
                requests=1,
                tokens_in=0,
                tokens_out=0,
                decision_counts={"not_a_decision": 1},  # dropped: no known decision left
                category_counts={"PERSON": 1, "NOT_A_CLASS": 2},
            ),
        ]
    )
    response = admin.get("/api/v1/usage", params={"from": "2026-12-14", "to": "2026-12-15"})
    assert response.status_code == 200
    assert contract_problems(response, "GET", "/api/v1/usage") == []
    first, second = response.json()["data"]
    assert first["decision_counts"] == {"allow": 3}
    assert "category_counts" not in first
    assert "decision_counts" not in second
    assert second["category_counts"] == {"PERSON": 1}
    assert _nulls(response.json()) == []


def test_login_response_matches_the_contract(client: TestClient) -> None:
    response = login(client)
    assert response.status_code == 200
    # Checked by path only: the body holds the CSRF token.
    assert contract_problems(response, "POST", "/api/v1/auth/login") == []


def test_me_leaves_out_the_csrf_token_for_api_keys(admin: AdminClient, client: TestClient) -> None:
    session = admin.get("/api/v1/me")
    assert contract_problems(session, "GET", "/api/v1/me") == []
    assert "csrf_token" in set(session.json())  # keys only: a failure prints no token
    created = admin.post(KEYS_PATH, json={"expires_in_days": 5})
    assert created.status_code == 201
    secret = str(created.json()["secret"])
    client.cookies.clear()
    by_key = client.get("/api/v1/me", headers={"Authorization": f"Bearer {secret}"})
    assert by_key.status_code == 200
    assert contract_problems(by_key, "GET", "/api/v1/me") == []
    assert "csrf_token" not in set(by_key.json())


@pytest.mark.usefixtures("policy_engine")
def test_policy_responses_keep_nullable_fields(admin: AdminClient) -> None:
    listed = admin.get("/api/v1/policies")
    assert contract_problems(listed, "GET", "/api/v1/policies") == []
    active_id = listed.json()["data"][0]["id"]
    active = admin.get(f"/api/v1/policies/{active_id}")
    assert contract_problems(active, "GET", "/api/v1/policies/{policy_id}") == []
    assert active.json()["relaxes_active_policy"] is None  # required and nullable
    created = admin.post("/api/v1/policies", json={"definition": default_policy_document()})
    assert created.status_code == 201
    assert contract_problems(created, "POST", "/api/v1/policies") == []
    assert created.json()["activated_at"] is None
    activated = admin.post(f"/api/v1/policies/{created.json()['id']}/activate")
    assert activated.status_code == 200
    path = "/api/v1/policies/{policy_id}/activate"
    assert contract_problems(activated, "POST", path) == []


def test_service_account_and_key_responses_keep_revoked_at(admin: AdminClient) -> None:
    accounts = admin.get("/api/v1/service-accounts")
    assert contract_problems(accounts, "GET", "/api/v1/service-accounts") == []
    created = admin.post(KEYS_PATH, json={"expires_in_days": 5})
    assert created.status_code == 201
    # Checked by path only (revoked_at is required): the body holds the key secret and must
    # not reach a test report.
    assert contract_problems(created, "POST", KEYS) == []
    listed = admin.get(KEYS_PATH)
    assert contract_problems(listed, "GET", KEYS) == []
    (key,) = listed.json()["data"]
    assert key["revoked_at"] is None  # required and nullable
    assert admin.delete(f"/api/v1/keys/{key['id']}").status_code == 204
    revoked = admin.get(KEYS_PATH)
    assert contract_problems(revoked, "GET", KEYS) == []
    assert revoked.json()["data"][0]["revoked_at"] is not None


def test_provider_config_responses_keep_nullable_fields(admin: AdminClient) -> None:
    listed = admin.get("/api/v1/provider-configs")
    assert contract_problems(listed, "GET", "/api/v1/provider-configs") == []
    saved = admin.post(
        "/api/v1/provider-configs",
        json={
            "name": "openai",
            "adapter_type": "openai_compatible_external",
            "endpoint_ref": "openai-public",
            "region_claim": "US",
            "enabled": False,
        },
    )
    assert saved.status_code == 201
    assert contract_problems(saved, "POST", "/api/v1/provider-configs") == []
    body = saved.json()
    assert (body["status"], body["approved_at"], body["model"]) == ("disabled", None, None)
