"""Audit list (filters, window, cursor) and usage report of the control plane (D1-10)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from gateway.application.control.use_cases import as_utc
from gateway.domain.stores import AuditRecord, RequestEventEnd, RequestEventStart, UsageDay

from tests.integration.control_plane.conftest import START, AdminClient
from tests.integration.control_plane.fakes import FakeClock, FakeStores


def _request_events(stores: FakeStores, count: int, *, decision: str = "pseudonymize") -> None:
    for index in range(count):
        at = START - timedelta(minutes=count - index)
        rid = f"req_test{index:04d}"
        stores.audit.start(
            RequestEventStart(
                request_id=rid,
                occurred_at=at,
                endpoint="chat",
                actor_ref="act_demoadmin01",
                route="demo-general",
                provider_id="demo",
                policy_id=None,
                policy_version=1,
                decision=decision,
                category_counts={"PERSON": 1, "CONTACT": 2, "NOT_A_CLASS": 3},
            )
        )
        stores.audit.finish(
            RequestEventEnd(
                request_id=rid,
                occurred_at=at + timedelta(seconds=1),
                status="succeeded",
                provider_dispatched=True,
            )
        )


def test_request_stream_is_default_and_metadata_only(
    admin: AdminClient, fake_stores: FakeStores
) -> None:
    _request_events(fake_stores, 2)
    response = admin.get("/api/v1/audit/events")
    assert response.status_code == 200
    data = response.json()["data"]
    assert [e["event_type"] for e in data] == [
        "request.succeeded",
        "request.started",
        "request.succeeded",
        "request.started",
    ]
    started = data[1]
    assert started["decision"] == "pseudonymize"
    assert started["category_counts"] == {"PERSON": 1, "CONTACT": 2}
    assert started["policy_version"] == "1"
    assert all(e["stream"] == "request" for e in data)


def test_reading_is_audited_and_admin_stream_lists_mutations(
    admin: AdminClient, fake_stores: FakeStores, clock: FakeClock
) -> None:
    clock.advance(timedelta(seconds=1))  # after the login of the fixture (stable order)
    admin.post(
        "/api/v1/service-accounts/00000000-0000-4000-8000-0000000000a1/keys",
        json={"expires_in_days": 5},
    )
    clock.advance(timedelta(seconds=1))
    assert admin.get("/api/v1/audit/events").status_code == 200
    response = admin.get("/api/v1/audit/events?stream=admin")
    events = response.json()["data"]
    # The login of the fixture comes first (D1-10): session.created without a session reference.
    assert [e["event_type"] for e in events] == ["audit.read", "api_key.created", "session.created"]
    assert events[0]["actor_ref"] == "act_demoadmin01"
    assert events[1]["resource_type"] == "api_key"
    assert events[2]["actor_ref"] == "act_demoadmin01"
    assert events[2]["resource_type"] == "session"
    assert "resource_id" not in events[2]


def test_audit_is_not_returned_when_the_read_cannot_be_audited(
    admin: AdminClient, fake_stores: FakeStores
) -> None:
    _request_events(fake_stores, 1)
    fake_stores.audit.fail_admin = True
    response = admin.get("/api/v1/audit/events")
    assert response.status_code == 503
    assert "req_test" not in response.text


def test_filters(admin: AdminClient, fake_stores: FakeStores) -> None:
    _request_events(fake_stores, 3)
    by_request = admin.get("/api/v1/audit/events?request_id=req_test0001").json()["data"]
    assert {e["request_id"] for e in by_request} == {"req_test0001"}
    assert len(by_request) == 2
    by_type = admin.get("/api/v1/audit/events?event_type=request.started").json()["data"]
    assert len(by_type) == 3
    by_decision = admin.get("/api/v1/audit/events?decision=pseudonymize").json()["data"]
    assert len(by_decision) == 3
    assert admin.get("/api/v1/audit/events?decision=block").json()["data"] == []
    assert admin.get("/api/v1/audit/events?route=other-route").json()["data"] == []


def test_window(admin: AdminClient, fake_stores: FakeStores, clock: FakeClock) -> None:
    _request_events(fake_stores, 2)
    clock.advance(timedelta(days=2))
    admin = AdminClient(admin.client)  # the old session expired meanwhile
    assert admin.get("/api/v1/audit/events").json()["data"] == []  # default: last 24 h
    since = (START - timedelta(hours=1)).isoformat()
    until = START.isoformat()
    response = admin.get("/api/v1/audit/events", params={"from": since, "to": until})
    assert len(response.json()["data"]) == 4


@pytest.mark.parametrize(
    "params",
    [
        {"from": "2026-12-10T00:00:00+00:00", "to": "2026-12-09T00:00:00+00:00"},
        {"from": "2026-10-01T00:00:00+00:00", "to": "2026-12-09T00:00:00+00:00"},
        {"from": "2026-12-10"},
        {"from": "2026-12-10T00:00:00"},
        {"to": "yesterday"},
        {"stream": "everything"},
        {"decision": "BLOCK"},
        {"route": "Not An Alias"},
        {"event_type": "nodotsatall"},
        {"request_id": "x"},
        {"actor": "act_demoadmin01"},
        {"cursor": "!!!"},
        {"cursor": "A" * 600},
    ],
)
def test_invalid_audit_queries_are_400(admin: AdminClient, params: dict[str, str]) -> None:
    response = admin.get("/api/v1/audit/events", params=params)
    assert response.status_code == 400
    for value in params.values():
        if len(value) > 3:
            assert value not in response.text


def test_pagination_keeps_window_and_order(
    admin: AdminClient, fake_stores: FakeStores, clock: FakeClock
) -> None:
    _request_events(fake_stores, 5)  # 10 request events
    seen: list[str] = []
    cursor = None
    for _ in range(10):
        params = {"limit": "3", "event_type": "request.started"}
        if cursor:
            params["cursor"] = cursor
        body = admin.get("/api/v1/audit/events", params=params).json()
        seen.extend(e["request_id"] for e in body["data"])
        cursor = body["next_cursor"]
        clock.advance(timedelta(minutes=5))  # "now" moves; the window of page 1 is kept
        if cursor is None:
            break
    assert seen == [f"req_test{i:04d}" for i in (4, 3, 2, 1, 0)]
    # A cursor is bound to its filters.
    first = admin.get("/api/v1/audit/events", params={"limit": "1"}).json()
    other = admin.get(
        "/api/v1/audit/events",
        params={"limit": "1", "decision": "allow", "cursor": first["next_cursor"]},
    )
    assert other.status_code == 400


# --- Usage ----------------------------------------------------------------------------------------


def _usage(stores: FakeStores) -> None:
    for day, route in ((date(2026, 12, 14), "demo-general"), (date(2026, 12, 15), "other-route")):
        stores.usage.rows.append(
            UsageDay(
                day=day,
                route=route,
                requests=4,
                tokens_in=100,
                tokens_out=50,
                decision_counts={"ALLOW": 1, "block": 3, "weird": 9},
                category_counts={"PERSON": 2},
            )
        )


def test_usage_report(admin: AdminClient, fake_stores: FakeStores) -> None:
    _usage(fake_stores)
    response = admin.get("/api/v1/usage", params={"from": "2026-12-01", "to": "2026-12-15"})
    assert response.status_code == 200
    body = response.json()
    assert body["from"] == "2026-12-01"
    assert body["to"] == "2026-12-15"
    assert [row["route"] for row in body["data"]] == ["demo-general", "other-route"]
    assert body["data"][0]["decision_counts"] == {"allow": 1, "block": 3}
    assert body["data"][0]["category_counts"] == {"PERSON": 2}
    filtered = admin.get(
        "/api/v1/usage", params={"from": "2026-12-01", "to": "2026-12-15", "route": "other-route"}
    ).json()["data"]
    assert [row["day"] for row in filtered] == ["2026-12-15"]


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"from": "2026-12-01"},
        {"from": "2026-12-15", "to": "2026-12-01"},
        {"from": "2025-01-01", "to": "2026-12-15"},
        {"from": "2026-12-01", "to": "20261215"},
        {"from": "2026-02-30", "to": "2026-03-01"},
        {"from": "2026-12-01", "to": "2026-12-15", "actor": "act_demoadmin01"},
    ],
)
def test_invalid_usage_queries_are_400(admin: AdminClient, params: dict[str, str]) -> None:
    assert admin.get("/api/v1/usage", params=params).status_code == 400


def test_usage_without_stores_is_503(admin: AdminClient, services: object) -> None:
    from gateway.application.services import Services

    assert isinstance(services, Services)
    services.stores = None
    response = admin.get("/api/v1/usage", params={"from": "2026-12-01", "to": "2026-12-15"})
    assert response.status_code == 503


def test_naive_store_timestamps_are_emitted_as_utc(
    admin: AdminClient, fake_stores: FakeStores
) -> None:
    fake_stores.audit.records.append(
        AuditRecord(
            event_id="00000000-0000-4000-8000-00000000e001",
            stream="request",
            event_type="request.blocked",
            occurred_at=(START - timedelta(minutes=1)).replace(tzinfo=None),
            request_id="req_naive0001",
            actor_ref="act_demoadmin01",
            decision="BLOCK",
            status="blocked",
        )
    )
    original = fake_stores.audit.list

    def naive_list(**kwargs: object) -> object:
        before = kwargs.get("before")
        stream = kwargs.get("stream")
        assert isinstance(before, datetime)
        return [
            r
            for r in fake_stores.audit.records
            if r.stream == stream and as_utc(r.occurred_at) < before
        ]

    fake_stores.audit.list = naive_list  # type: ignore[method-assign,assignment]
    try:
        (event,) = admin.get("/api/v1/audit/events").json()["data"]
    finally:
        fake_stores.audit.list = original  # type: ignore[method-assign]
    assert event["occurred_at"].endswith(("+00:00", "Z"))
    assert event["decision"] == "block"
