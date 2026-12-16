"""Audit read API on the SQLite store: the payload behind the console's «Protokoll» (D1).

The events are written the way the data plane writes them (``_start_event`` and
``_end_event`` in ``gateway/application/data/chat.py``): a start per request, then an end for
a success, an input block and a provider error. The read API leaves out fields without a value
instead of sending ``null`` (gateway-d1.yaml). The result must equal the shared fixture
``apps/web/src/pages/audit/audit-events.fixture.json``, which the console unit test renders
(``apps/web/src/pages/audit/audit.test.tsx``), so both sides test the same payload. The fixture
lives in the web tree because the web stage of the Dockerfile builds without ``tests/``.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.domain.stores import RequestEventEnd, RequestEventStart, Stores

from tests.conftest import REPO_ROOT

from .conftest import make_settings

FIXTURE = REPO_ROOT / "apps" / "web" / "src" / "pages" / "audit" / "audit-events.fixture.json"
T0 = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def _write_chats(stores: Stores) -> None:
    def start(request_id: str, at: datetime, decision: str, counts: dict[str, int]) -> None:
        stores.audit.start(
            RequestEventStart(
                request_id=request_id,
                occurred_at=at,
                endpoint="chat",
                actor_ref="act_demoadmin01",
                route="demo",
                provider_id="demo",
                policy_id="00000000-0000-4000-8000-0000000000c1",
                policy_version=1,
                decision=decision,
                category_counts=counts,
            )
        )

    # Success: the end carries the decision of the output check and the token counts.
    start("req_demoaccepted01", T0, "pseudonymize", {"PERSON": 1, "CONTACT": 1})
    stores.audit.finish(
        RequestEventEnd(
            request_id="req_demoaccepted01",
            occurred_at=T0 + timedelta(seconds=1),
            status="succeeded",
            provider_dispatched=True,
            output_decision="allow",
            output_category_counts={},
            latency_ms=840,
            tokens_in=31,
            tokens_out=42,
        )
    )
    # Input block: no answer, so the end has no decision and nothing was transmitted.
    start("req_demoblocked01", T0 + timedelta(seconds=2), "block", {"CH_ID": 1})
    stores.audit.finish(
        RequestEventEnd(
            request_id="req_demoblocked01",
            occurred_at=T0 + timedelta(seconds=3),
            status="blocked",
            error_code="POLICY_BLOCKED",
            provider_dispatched=False,
            latency_ms=4,
        )
    )
    # Provider error: the end has no decision; the console shows «Fehler».
    start("req_demofailed01", T0 + timedelta(seconds=4), "allow", {})
    stores.audit.finish(
        RequestEventEnd(
            request_id="req_demofailed01",
            occurred_at=T0 + timedelta(seconds=5),
            status="failed",
            error_code="PROVIDER_ERROR",
            provider_dispatched=True,
            latency_ms=1500,
        )
    )


def _read_audit(stores: Stores, db_path: Path) -> Any:
    config = make_settings(db_path)
    services = Services(
        settings=config,
        secrets=InMemoryProviderSecrets(),
        stores=stores,
        clock=lambda: T0 + timedelta(minutes=1),
    )
    with TestClient(create_app(config, services)) as client:
        login = client.post("/api/v1/auth/login", json={"password": config.admin_password.reveal()})
        assert login.status_code == 200
        response = client.get("/api/v1/audit/events", params={"stream": "request"})
    assert response.status_code == 200
    return response.json()


def _without_ids(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: value for key, value in event.items() if key != "id"} for event in events]


def test_audit_payload_equals_the_console_fixture(stores: Stores, db_path: Path) -> None:
    _write_chats(stores)
    body = _read_audit(stores, db_path)
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    # Event ids are random in the store; the fixture holds fixed ones for the console test.
    assert all(_UUID.fullmatch(event["id"]) for event in body["data"])
    assert _without_ids(body["data"]) == _without_ids(fixture["data"])
    assert body["next_cursor"] is None
    assert fixture["next_cursor"] is None


def test_audit_payload_has_no_null_and_no_dispatch_on_start(stores: Stores, db_path: Path) -> None:
    _write_chats(stores)
    events = _read_audit(stores, db_path)["data"]
    assert [(e["event_type"], k) for e in events for k, v in e.items() if v is None] == []
    by_status = {(e["request_id"], e["status"]): e for e in events}
    for request_id in ("req_demoaccepted01", "req_demoblocked01", "req_demofailed01"):
        assert "provider_dispatched" not in by_status[(request_id, "started")]
    assert "decision" not in by_status[("req_demoblocked01", "blocked")]
    assert "decision" not in by_status[("req_demofailed01", "failed")]
    assert "category_counts" not in by_status[("req_demofailed01", "started")]
