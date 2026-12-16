"""SQLite store (D1-09): policies, keys, audit, providers, usage, schema and concurrency."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import sqlite3
import stat
import threading
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from gateway.adapters.persistence.sqlite import _keys, build_stores
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.services import Services
from gateway.bootstrap import build_services, create_app
from gateway.domain.stores import (
    DEMO_SERVICE_ACCOUNT_ID,
    IssuedApiKey,
    RequestEventEnd,
    RequestEventStart,
    StoreError,
    Stores,
)
from gw_privacy.policy.defaults import default_policy_document
from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import CursorResult

from .conftest import PEPPER, make_settings

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
SECRET_RE = re.compile(r"gwk_[a-z0-9]{8}_[A-Za-z0-9_-]{43}")

EXPECTED_COLUMNS: dict[str, dict[str, str]] = {
    "schema_version": {"version": "INTEGER", "applied_at": "TEXT"},
    "service_accounts": {
        "tenant_id": "TEXT",
        "id": "TEXT",
        "name": "TEXT",
        "created_at": "TEXT",
    },
    "policies": {
        "tenant_id": "TEXT",
        "id": "TEXT",
        "version": "INTEGER",
        "route": "TEXT",
        "document": "TEXT",
        "digest": "TEXT",
        "created_at": "TEXT",
        "created_by": "TEXT",
    },
    "policy_activations": {
        "seq": "INTEGER",
        "tenant_id": "TEXT",
        "policy_id": "TEXT",
        "activated_at": "TEXT",
        "activated_by": "TEXT",
    },
    "request_events": {
        "seq": "INTEGER",
        "tenant_id": "TEXT",
        "event_id": "TEXT",
        "request_id": "TEXT",
        "event_type": "TEXT",
        "occurred_at": "TEXT",
        "endpoint": "TEXT",
        "actor_ref": "TEXT",
        "route": "TEXT",
        "provider_id": "TEXT",
        "policy_id": "TEXT",
        "policy_version": "INTEGER",
        "decision": "TEXT",
        "category_counts": "TEXT",
        "status": "TEXT",
        "error_code": "TEXT",
        "provider_dispatched": "INTEGER",
        "latency_ms": "INTEGER",
        "tokens_in": "INTEGER",
        "tokens_out": "INTEGER",
    },
    "admin_events": {
        "seq": "INTEGER",
        "tenant_id": "TEXT",
        "event_id": "TEXT",
        "request_id": "TEXT",
        "actor_ref": "TEXT",
        "event_type": "TEXT",
        "resource_type": "TEXT",
        "resource_id": "TEXT",
        "occurred_at": "TEXT",
        "reason": "TEXT",
    },
    "api_keys": {
        "tenant_id": "TEXT",
        "id": "TEXT",
        "service_account_id": "TEXT",
        "prefix": "TEXT",
        "digest": "BLOB",
        "created_at": "TEXT",
        "created_by": "TEXT",
        "expires_at": "TEXT",
        "revoked_at": "TEXT",
        "revoked_by": "TEXT",
    },
    "provider_configs": {
        "tenant_id": "TEXT",
        "id": "TEXT",
        "name": "TEXT",
        "adapter_type": "TEXT",
        "endpoint_ref": "TEXT",
        "region_claim": "TEXT",
        "status": "TEXT",
        "model": "TEXT",
        "created_at": "TEXT",
        "approved_at": "TEXT",
        "updated_by": "TEXT",
    },
    "usage_daily": {
        "tenant_id": "TEXT",
        "day": "TEXT",
        "route": "TEXT",
        "decision": "TEXT",
        "requests": "INTEGER",
        "tokens_in": "INTEGER",
        "tokens_out": "INTEGER",
    },
    "usage_categories_daily": {
        "tenant_id": "TEXT",
        "day": "TEXT",
        "route": "TEXT",
        "category": "TEXT",
        "hits": "INTEGER",
    },
}


# --- Schema ------------------------------------------------------------------------------------


def test_schema_has_no_text_column(stores: Stores, db_path: Path) -> None:
    """Allowlist of table, column name and type. A new column fails this test on purpose."""
    inspector = inspect(create_engine(f"sqlite:///{db_path}"))
    actual = {
        table: {col["name"]: str(col["type"]) for col in inspector.get_columns(table)}
        for table in inspector.get_table_names()
    }
    assert actual == EXPECTED_COLUMNS
    forbidden = re.compile(r"text|prompt|answer|content|hash|term|secret|password|body", re.I)
    for table, cols in actual.items():
        if table in {"policies"}:
            continue  # ``document`` is the validated policy definition, not request content
        assert not [c for c in cols if forbidden.search(c)], table


def test_files_and_pragmas(stores: Stores, db_path: Path) -> None:
    assert stat.S_IMODE(db_path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(db_path.stat().st_mode) == 0o600
    with sqlite3.connect(db_path) as con:
        assert con.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert con.execute("SELECT version FROM schema_version").fetchall() == [(2,)]
        tenants = {
            row[0]
            for table in ("policies", "api_keys", "provider_configs", "service_accounts")
            for row in con.execute(f"SELECT DISTINCT tenant_id FROM {table}")  # noqa: S608 - fixed table names
        }
    assert tenants == {"t_demo"}


def test_unknown_schema_version_fails_closed(stores: Stores, db_path: Path) -> None:
    with sqlite3.connect(db_path) as con:
        con.execute("INSERT INTO schema_version VALUES (99, 'x')")
    with pytest.raises(StoreError):
        build_stores(make_settings(db_path))


def test_version_1_database_is_upgraded_in_place(stores: Stores, db_path: Path) -> None:
    """A demo database of version 1 (no ``admin_events.reason``) keeps its rows and gains the
    column; afterwards session events with a reason are stored."""
    stores.audit.admin_event(
        request_id="req_v1event01",
        actor_ref="act_demoadmin01",
        event_type="policy.created",
        resource_type="policy",
        resource_id=None,
    )
    with sqlite3.connect(db_path) as con:
        con.execute("ALTER TABLE admin_events DROP COLUMN reason")
        con.execute("DELETE FROM schema_version")
        con.execute("INSERT INTO schema_version VALUES (1, 'x')")
    again = build_stores(make_settings(db_path))
    again.audit.admin_event(
        request_id="req_v2event01",
        actor_ref="act_demoadmin01",
        event_type="session.revoked",
        resource_type="session",
        resource_id=None,
        reason="logout",
    )
    events = again.audit.list(stream="admin")
    assert [(e.event_type, e.reason) for e in events] == [
        ("session.revoked", "logout"),
        ("policy.created", None),
    ]
    with sqlite3.connect(db_path) as con:
        versions = con.execute("SELECT version FROM schema_version ORDER BY version").fetchall()
    assert versions == [(1,), (2,)]
    build_stores(make_settings(db_path))  # an upgraded database opens like a new one


def test_free_text_reason_is_refused(stores: Stores) -> None:
    with pytest.raises(StoreError):
        stores.audit.admin_event(
            request_id="req_reason001",
            actor_ref="act_demoadmin01",
            event_type="session.revoked",
            resource_type="session",
            resource_id=None,
            reason="free text with spaces",
        )
    assert stores.audit.list(stream="admin") == []


def test_append_only_tables_reject_update_and_delete(stores: Stores, db_path: Path) -> None:
    stores.audit.admin_event(
        request_id="req_a1",
        actor_ref="act_x",
        event_type="policy.created",
        resource_type="p",
        resource_id=None,
    )
    with sqlite3.connect(db_path) as con:
        for sql in (
            "UPDATE policies SET created_by = 'x'",
            "DELETE FROM policies",
            "UPDATE admin_events SET actor_ref = 'x'",
            "DELETE FROM admin_events",
            "DELETE FROM policy_activations",
        ):
            with pytest.raises(sqlite3.DatabaseError):
                con.execute(sql)


def test_ping(stores: Stores, db_path: Path) -> None:
    assert stores.ping() is True
    with sqlite3.connect(db_path) as con:
        con.execute("DROP TABLE policy_activations")
    assert stores.ping() is False


# --- Seeding -----------------------------------------------------------------------------------


def test_seed_default_policy_account_and_provider(stores: Stores) -> None:
    active = stores.policies.active()
    assert active is not None
    assert (active.version, active.status) == (1, "active")
    assert dict(active.definition) == default_policy_document()
    assert re.fullmatch(r"[0-9a-f]{64}", active.digest)
    demo = stores.provider_configs.get("demo")
    assert demo is not None
    assert (demo.adapter_type, demo.status) == ("demo_offline", "approved")
    assert demo.approved_at is not None
    assert stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == []


def test_seeding_is_idempotent_on_restart(stores: Stores, db_path: Path) -> None:
    first = stores.policies.active()
    changed = stores.policies.create(
        {**default_policy_document(), "mode": "monitor"}, actor="act_a"
    )
    stores.policies.activate(changed.policy_id, actor="act_a")
    again = build_stores(make_settings(db_path))
    assert len(again.policies.list()) == 2
    assert again.policies.active() is not None
    assert again.policies.active().policy_id == changed.policy_id  # type: ignore[union-attr]
    assert first is not None
    assert len(again.provider_configs.list()) == 1
    with sqlite3.connect(db_path) as con:
        assert con.execute("SELECT count(*) FROM service_accounts").fetchone() == (1,)
        assert con.execute("SELECT count(*) FROM schema_version").fetchone() == (1,)


# --- Policies ----------------------------------------------------------------------------------


def test_policy_change_creates_new_version_and_keeps_old(stores: Stores) -> None:
    v1 = stores.policies.active()
    assert v1 is not None
    doc = {**default_policy_document(), "mode": "monitor"}
    v2 = stores.policies.create(doc, actor="act_admin")
    assert (v2.version, v2.status, v2.activated_at) == (2, "draft", None)
    assert stores.policies.active() == v1  # creating does not activate
    activated = stores.policies.activate(v2.policy_id, actor="act_admin")
    assert activated.status == "active"
    assert activated.activated_at is not None
    old = stores.policies.get(v1.policy_id)
    assert old is not None
    assert old.status == "superseded"
    assert old.definition == v1.definition  # old version is untouched
    assert old.digest == v1.digest != v2.digest
    assert [p.version for p in stores.policies.list()] == [2, 1]
    # Re-activation of the active version is a no-op; going back works too.
    assert stores.policies.activate(v2.policy_id, actor="act_admin").status == "active"
    assert stores.policies.activate(v1.policy_id, actor="act_admin").status == "active"
    assert stores.policies.get(v2.policy_id).status == "superseded"  # type: ignore[union-attr]


def test_policy_digest_is_canonical(stores: Stores) -> None:
    a = stores.policies.create({"route": "r1", "a": 1, "b": [1, 2]}, actor="act_a")
    b = stores.policies.create({"b": [1, 2], "route": "r1", "a": 1}, actor="act_a")
    assert a.digest == b.digest
    assert a.digest == hashlib.sha256(b'{"a":1,"b":[1,2],"route":"r1"}').hexdigest()


def test_policy_negative_cases(stores: Stores) -> None:
    with pytest.raises(KeyError):
        stores.policies.activate("00000000-0000-4000-8000-00000000dead", actor="act_a")
    assert stores.policies.get("nope") is None
    with pytest.raises(StoreError):
        stores.policies.create({"mode": "x"}, actor="act_a")  # no route
    with pytest.raises(StoreError):
        stores.policies.create({"route": "r", "x": object()}, actor="act_a")  # type: ignore[dict-item]
    assert len(stores.policies.list()) == 1
    assert len(stores.policies.list(limit=0)) == 1  # clamped to at least one


def test_policy_record_repr_hides_definition(stores: Stores) -> None:
    doc = {**default_policy_document(), "custom_terms": ["ZZ-Projekt-Nebel"]}
    created = stores.policies.create(doc, actor="act_a")
    assert "ZZ-Projekt-Nebel" not in repr(created)


# --- API keys ----------------------------------------------------------------------------------


def test_issue_and_verify_roundtrip(stores: Stores) -> None:
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor="act_a")
    assert SECRET_RE.fullmatch(issued.secret)
    assert issued.secret.startswith(issued.record.prefix + "_")
    assert issued.secret not in repr(issued)
    assert issued.record.expires_at - issued.record.created_at == timedelta(days=30)
    found = stores.api_keys.verify(issued.secret, now=datetime.now(UTC))
    assert found == issued.record
    assert stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == [issued.record]


def test_secret_is_never_stored_and_digest_needs_pepper(stores: Stores, db_path: Path) -> None:
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a")
    # Format gwk_<8 chars>_<43 chars>. The random part may itself contain "_",
    # so split at the first two separators only.
    token = issued.secret.split("_", 2)[2]
    assert len(token) == 43
    raw = db_path.read_bytes() + db_path.with_name(db_path.name + "-wal").read_bytes()
    assert issued.secret.encode() not in raw
    assert token.encode() not in raw
    with sqlite3.connect(db_path) as con:
        (digest,) = con.execute("SELECT digest FROM api_keys").fetchone()
    assert len(digest) == 32
    expected = hmac.new(PEPPER.encode(), issued.secret.encode(), hashlib.sha256).digest()
    assert digest == expected
    assert digest != hashlib.sha256(issued.secret.encode()).digest()
    other = hmac.new(b"x" * 40, issued.secret.encode(), hashlib.sha256).digest()
    assert digest != other


def test_other_pepper_rejects_existing_keys(stores: Stores, db_path: Path) -> None:
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a")
    rotated = build_stores(make_settings(db_path, pepper="other-test-pepper-0000000000000000002"))
    assert rotated.api_keys.verify(issued.secret, now=NOW) is None


def test_revoked_key_is_rejected_immediately(stores: Stores) -> None:
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=5, actor="act_a")
    now = datetime.now(UTC)
    assert stores.api_keys.verify(issued.secret, now=now) is not None
    assert stores.api_keys.revoke(issued.record.key_id, actor="act_a") is True
    assert stores.api_keys.verify(issued.secret, now=now) is None
    assert stores.api_keys.revoke(issued.record.key_id, actor="act_a") is True  # idempotent
    assert stores.api_keys.revoke("00000000-0000-4000-8000-00000000dead", actor="a") is False
    (record,) = stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID)
    assert record.revoked_at is not None


def test_revoke_once_reports_whether_this_call_revoked(stores: Stores, db_path: Path) -> None:
    """W1: only the first revocation changes the key; ``revoked_at`` and ``revoked_by`` keep
    their first values."""
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=5, actor="act_a")
    key_id = issued.record.key_id
    assert stores.api_keys.revoke_once(key_id, actor="act_a") == "revoked"
    with closing(sqlite3.connect(db_path)) as con:
        first = con.execute("SELECT revoked_at, revoked_by FROM api_keys").fetchall()
    assert stores.api_keys.revoke_once(key_id, actor="act_b") == "already_revoked"
    assert stores.api_keys.revoke(key_id, actor="act_b") is True
    with closing(sqlite3.connect(db_path)) as con:
        assert con.execute("SELECT revoked_at, revoked_by FROM api_keys").fetchall() == first
    assert first[0][1] == "act_a"
    assert stores.api_keys.revoke_once("00000000-0000-4000-8000-00000000dead", actor="a") is None


@pytest.mark.parametrize("reported", [-1, 2])
def test_revoke_once_fails_closed_on_an_unexpected_row_count(
    stores: Stores, monkeypatch: pytest.MonkeyPatch, reported: int
) -> None:
    """Only 1 (now revoked) or 0 (revoked before) is a valid count for one key: any other count
    raises and rolls back, instead of reporting the key as revoked before."""
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=5, actor="act_a")
    with monkeypatch.context() as patch:
        patch.setattr(CursorResult, "rowcount", property(lambda _: reported))
        with pytest.raises(StoreError):
            stores.api_keys.revoke_once(issued.record.key_id, actor="act_a")
    (record,) = stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID)
    assert record.revoked_at is None  # rolled back
    assert stores.api_keys.verify(issued.secret, now=datetime.now(UTC)) == record


def test_expired_key_is_rejected(stores: Stores) -> None:
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a")
    exp = issued.record.expires_at
    assert stores.api_keys.verify(issued.secret, now=exp - timedelta(seconds=1)) is not None
    assert stores.api_keys.verify(issued.secret, now=exp) is None
    assert stores.api_keys.verify(issued.secret, now=exp + timedelta(days=9)) is None


def test_verify_rejects_malformed_and_tampered(stores: Stores) -> None:
    issued = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a")
    now = datetime.now(UTC)
    last = issued.secret[-1]
    tampered = issued.secret[:-1] + ("A" if last != "A" else "B")
    for bad in (
        "",
        "gwk_",
        issued.secret + "\n",
        " " + issued.secret,
        issued.secret.upper(),
        issued.secret[:-1],
        tampered,
        issued.record.prefix,
        "gwk_" + "a" * 8 + "_" + "A" * 43,  # well-formed, unknown prefix
        "gwk_١٢٣٤٥٦٧٨_" + "A" * 43,
    ):
        assert stores.api_keys.verify(bad, now=now) is None
    assert stores.api_keys.verify(issued.secret, now=datetime(2026, 1, 1)) is None  # naive


def test_issue_validation(stores: Stores) -> None:
    for days in (0, -1, 10_000):
        with pytest.raises(StoreError):
            stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=days, actor="act_a")
    with pytest.raises(KeyError):
        stores.api_keys.issue("00000000-0000-4000-8000-00000000dead", expires_in_days=1, actor="a")


def test_keys_are_unique_and_random(stores: Stores) -> None:
    secrets_ = {
        stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a").secret
        for _ in range(20)
    }
    assert len(secrets_) == 20


# The random part of a key is URL-safe Base64 of 32 random bytes: 43 characters of
# A-Z a-z 0-9 - _. The last character holds 4 data bits and 2 zero bits, so it is always one
# of "048AEIMQUYcgkosw", never "-" or "_". The tests below force the shapes instead of relying
# on chance.
FILL = "aZ09" * 11  # letters and digits only
MIXED = "a_b-" * 10 + "__s"  # 12 "_" and 10 "-"

RANDOM_PART_SHAPES = [
    pytest.param(FILL[:42] + "Q", id="letters-and-digits-only"),
    pytest.param("_" + FILL[:41] + "A", id="underscore-first"),
    pytest.param("-" + FILL[:41] + "E", id="dash-first"),
    pytest.param(FILL[:21] + "_" + FILL[:20] + "g", id="underscore-in-the-middle"),
    pytest.param(FILL[:41] + "_Q", id="underscore-second-to-last"),  # made the old test flaky
    pytest.param(MIXED, id="several-underscores-and-dashes"),
    pytest.param(FILL[:42] + "A", id="ends-with-A"),
    pytest.param(FILL[:42] + "w", id="ends-with-w"),
    pytest.param(FILL[:42] + "0", id="ends-with-0"),
    pytest.param(FILL[:42] + "8", id="ends-with-8"),
]


def _issue_with_random_part(stores: Stores, token: str) -> IssuedApiKey:
    """Issue a key whose random part is ``token``: ``secrets.token_bytes``, as ``_keys`` sees
    it, returns the 32 bytes behind ``token`` for this one call."""
    assert len(token) == 43
    data = base64.urlsafe_b64decode(token + "=")
    assert len(data) == 32
    # Round trip: a token with an impossible last character would come back changed.
    assert base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii") == token

    def token_bytes(nbytes: int) -> bytes:
        assert nbytes == 32
        return data

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_keys.secrets, "token_bytes", token_bytes)
        return stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a")


def _one_char_changed(token: str) -> str:
    """``token`` with one character changed, still 43 characters of the key alphabet. The first
    "_" or "-" turns into the other one; a token without either gets a new first character."""
    for index, char in enumerate(token):
        if char in "_-":
            return token[:index] + ("-" if char == "_" else "_") + token[index + 1 :]
    return ("b" if token[0] == "a" else "a") + token[1:]


@pytest.mark.parametrize("token", RANDOM_PART_SHAPES)
def test_issue_and_verify_with_forced_random_part(
    stores: Stores, db_path: Path, token: str
) -> None:
    issued = _issue_with_random_part(stores, token)
    assert SECRET_RE.fullmatch(issued.secret)
    assert issued.secret == issued.record.prefix + "_" + token

    raw = db_path.read_bytes() + db_path.with_name(db_path.name + "-wal").read_bytes()
    assert issued.secret.encode() not in raw
    assert token.encode() not in raw

    now = issued.record.created_at
    assert stores.api_keys.verify(issued.secret, now=now) == issued.record
    changed = issued.record.prefix + "_" + _one_char_changed(token)
    assert SECRET_RE.fullmatch(changed)
    assert stores.api_keys.verify(changed, now=now) is None


def test_bearer_key_with_underscore_and_dash_passes_the_data_plane(db_path: Path) -> None:
    """The data plane checks the key format itself (``gateway.api.deps``) before ``verify``.
    Real app with the SQLite store and the offline demo provider."""
    config = make_settings(db_path)
    services = build_services(config)
    assert services.stores is not None
    issued = _issue_with_random_part(services.stores, MIXED)
    assert issued.secret == issued.record.prefix + "_" + MIXED
    changed = issued.record.prefix + "_" + _one_char_changed(MIXED)
    with TestClient(create_app(config, services)) as client:
        accepted = client.get("/v1/models", headers={"Authorization": "Bearer " + issued.secret})
        rejected = client.get("/v1/models", headers={"Authorization": "Bearer " + changed})
    assert accepted.status_code == 200
    assert [model["id"] for model in accepted.json()["data"]] == ["demo"]
    assert rejected.status_code == 401


# --- Audit -------------------------------------------------------------------------------------


def _start(request_id: str, at: datetime) -> RequestEventStart:
    return RequestEventStart(
        request_id=request_id,
        occurred_at=at,
        endpoint="chat",
        actor_ref="act_client01",
        route="demo-model",
        provider_id="demo",
        policy_id="pol-1",
        policy_version=1,
        decision="redact",
        category_counts={"FINANCIAL": 2},
    )


def test_request_event_lifecycle(stores: Stores) -> None:
    stores.audit.start(_start("req_1", NOW))
    stores.audit.finish(
        RequestEventEnd(
            request_id="req_1",
            occurred_at=NOW + timedelta(seconds=1),
            status="succeeded",
            provider_dispatched=True,
            output_decision="allow",
            latency_ms=120,
            tokens_in=10,
            tokens_out=20,
        )
    )
    done, started = stores.audit.list()
    assert (started.event_type, started.status, started.category_counts) == (
        "request.started",
        "started",
        {"FINANCIAL": 2},
    )
    assert (started.policy_version, started.route) == ("1", "demo-model")
    assert (done.event_type, done.status, done.provider_dispatched) == (
        "request.succeeded",
        "succeeded",
        True,
    )
    assert (done.actor_ref, done.route, done.latency_ms, done.tokens_out) == (
        "act_client01",
        "demo-model",
        120,
        20,
    )


def test_failed_request_keeps_the_decision_of_the_completed_output_check(
    stores: Stores, db_path: Path
) -> None:
    """Product decision (audit-ereignisse.md, D1 note on rule 5): an end event that the data
    plane writes in the output check or on the success path carries the decision of the output
    check, also ``request.failed`` (here 502 PROVIDER_ERROR, no visible text left, ADR-017
    R-17-11). The console shows it under «Entscheidung» next to the status, and the audit
    filter ``decision`` matches it. A provider failure, like an unexpected error after the
    check (``chat_failed``), leaves the end event without a decision."""
    stores.audit.start(_start("req_empty0001", NOW))
    stores.audit.finish(
        RequestEventEnd(
            request_id="req_empty0001",
            occurred_at=NOW + timedelta(seconds=1),
            status="failed",
            error_code="PROVIDER_ERROR",
            provider_dispatched=True,
            output_decision="allow",
        )
    )
    stores.audit.start(_start("req_upstream01", NOW + timedelta(seconds=2)))
    stores.audit.finish(
        RequestEventEnd(
            request_id="req_upstream01",
            occurred_at=NOW + timedelta(seconds=3),
            status="failed",
            error_code="PROVIDER_ERROR",
            provider_dispatched=True,
        )
    )
    failed = [r for r in stores.audit.list() if r.event_type == "request.failed"]
    assert [(r.request_id, r.status, r.error_code, r.decision) for r in failed] == [
        ("req_upstream01", "failed", "PROVIDER_ERROR", None),
        ("req_empty0001", "failed", "PROVIDER_ERROR", "allow"),
    ]

    config = make_settings(db_path)
    services = Services(
        settings=config,
        secrets=InMemoryProviderSecrets(),
        stores=stores,
        clock=lambda: NOW + timedelta(minutes=1),
    )
    with TestClient(create_app(config, services)) as client:
        login = client.post("/api/v1/auth/login", json={"password": config.admin_password.reveal()})
        assert login.status_code == 200
        response = client.get("/api/v1/audit/events", params={"decision": "allow"})
    assert response.status_code == 200
    [row] = response.json()["data"]
    assert (row["event_type"], row["request_id"], row["error_code"]) == (
        "request.failed",
        "req_empty0001",
        "PROVIDER_ERROR",
    )
    assert (row["status"], row["decision"], row["provider_dispatched"]) == ("failed", "allow", True)


def test_audit_fails_closed(stores: Stores) -> None:
    with pytest.raises(StoreError):
        stores.audit.finish(RequestEventEnd(request_id="req_x", occurred_at=NOW, status="failed"))
    stores.audit.start(_start("req_2", NOW))
    with pytest.raises(StoreError):
        stores.audit.start(_start("req_2", NOW))  # duplicate start
    with pytest.raises(StoreError):
        stores.audit.finish(RequestEventEnd(request_id="req_2", occurred_at=NOW, status="started"))
    with pytest.raises(StoreError):
        stores.audit.start(_start("req_3", datetime(2026, 1, 1)))  # naive timestamp


def test_audit_refuses_free_text(stores: Stores) -> None:
    """Metadata columns only accept identifier-like values; prose never reaches the file."""
    prose = "Anna Muster wohnt in Bern"
    for bad in (
        RequestEventStart(
            request_id="req_4",
            occurred_at=NOW,
            endpoint="chat",
            actor_ref=prose,
            route=None,
            provider_id=None,
            policy_id=None,
            policy_version=None,
            decision=None,
        ),
        RequestEventStart(
            request_id="req_4",
            occurred_at=NOW,
            endpoint="chat",
            actor_ref="act_a",
            route=None,
            provider_id=None,
            policy_id=None,
            policy_version=None,
            decision=prose,
        ),
        RequestEventStart(
            request_id="req_4",
            occurred_at=NOW,
            endpoint="chat",
            actor_ref="act_a",
            route=None,
            provider_id=None,
            policy_id=None,
            policy_version=None,
            decision=None,
            category_counts={prose: 1},
        ),
        RequestEventStart(
            request_id="req_4",
            occurred_at=NOW,
            endpoint="chat",
            actor_ref="act_a",
            route=None,
            provider_id=None,
            policy_id=None,
            policy_version=None,
            decision=None,
            category_counts={"PERSON": -1},
        ),
    ):
        with pytest.raises(StoreError):
            stores.audit.start(bad)
    with pytest.raises(StoreError):
        stores.audit.admin_event(
            request_id="req_5",
            actor_ref="act_a",
            event_type="x.y",
            resource_type="k",
            resource_id=prose,
        )
    assert stores.audit.list() == []


def test_store_error_carries_no_values(stores: Stores) -> None:
    stores.audit.start(_start("req_dup", NOW))
    with pytest.raises(StoreError) as info:
        stores.audit.start(_start("req_dup", NOW))
    assert str(info.value) == "STORE_FAILED"
    assert "act_client01" not in repr(info.value)
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True


def test_audit_list_order_paging_and_streams(stores: Stores) -> None:
    for i in range(5):
        stores.audit.start(_start(f"req_{i}", NOW + timedelta(minutes=i)))
    stores.audit.admin_event(
        request_id="req_adm",
        actor_ref="act_demoadmin01",
        event_type="policy.activated",
        resource_type="policy",
        resource_id="pol-9",
    )
    only_req = stores.audit.list(stream="request")
    assert [r.request_id for r in only_req] == [f"req_{i}" for i in (4, 3, 2, 1, 0)]
    admin = stores.audit.list(stream="admin")
    assert [(r.stream, r.event_type, r.resource_id) for r in admin] == [
        ("admin", "policy.activated", "pol-9")
    ]
    page1 = stores.audit.list(limit=2, stream="request")
    page2 = stores.audit.list(limit=2, before=page1[-1].occurred_at, stream="request")
    assert [r.request_id for r in page1 + page2] == ["req_4", "req_3", "req_2", "req_1"]
    assert stores.audit.list(before=NOW) == [r for r in stores.audit.list() if r.occurred_at < NOW]
    assert len(stores.audit.list(limit=3)) == 3


# --- Providers ---------------------------------------------------------------------------------


def test_provider_upsert(stores: Stores) -> None:
    created = stores.provider_configs.upsert(
        name="openai",
        adapter_type="openai_compatible_external",
        endpoint_ref="openai-chat",
        region_claim="US",
        status="pending_review",
        model=None,
        actor="act_a",
    )
    assert created.approved_at is None
    approved = stores.provider_configs.upsert(
        name="openai",
        adapter_type="openai_compatible_external",
        endpoint_ref="openai-chat",
        region_claim="US",
        status="approved",
        model="cfg-model-1",
        actor="act_a",
    )
    assert approved.config_id == created.config_id
    assert approved.created_at == created.created_at
    assert approved.approved_at is not None
    assert approved.model == "cfg-model-1"
    disabled = stores.provider_configs.upsert(
        name="openai",
        adapter_type="openai_compatible_external",
        endpoint_ref="openai-chat",
        region_claim="US",
        status="disabled",
        model=None,
        actor="act_a",
    )
    assert disabled.approved_at is None
    assert [p.name for p in stores.provider_configs.list()] == ["demo", "openai"]
    assert stores.provider_configs.get("missing") is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"name": "Bad Name"},
        {"adapter_type": "other"},
        {"endpoint_ref": "https://example.com"},
        {"region_claim": "ch"},
        {"status": "enabled"},
        {"model": "a b"},
    ],
)
def test_provider_validation(stores: Stores, overrides: dict[str, str]) -> None:
    args: dict[str, object] = {
        "name": "p1",
        "adapter_type": "anthropic",
        "endpoint_ref": "anthropic-msgs",
        "region_claim": "US",
        "status": "approved",
        "model": "m1",
        "actor": "act_a",
    }
    args.update(overrides)
    with pytest.raises(StoreError):
        stores.provider_configs.upsert(**args)  # type: ignore[arg-type]


# --- Usage -------------------------------------------------------------------------------------


def test_issue_rejects_bool_expiry(stores: Stores) -> None:
    for flag in (True, False):
        with pytest.raises(StoreError):
            stores.api_keys.issue(
                DEMO_SERVICE_ACCOUNT_ID,
                expires_in_days=flag,
                actor="act_a",  # type: ignore[arg-type]
            )


def test_usage_rejects_datetime_day(stores: Stores) -> None:
    with pytest.raises(StoreError):
        stores.usage.record(
            day=datetime(2026, 12, 15, tzinfo=UTC),  # type: ignore[arg-type]
            route="demo-model",
            decision="allow",
            category_counts={},
            tokens_in=1,
            tokens_out=1,
        )
    with pytest.raises(StoreError):
        stores.usage.report(start=datetime(2026, 12, 15), end=date(2026, 12, 15))  # type: ignore[arg-type]


@pytest.mark.parametrize("name", ["a?b#c%25d", "q?mode=ro", "h#x"])
def test_database_path_with_url_syntax_characters(tmp_path: Path, name: str) -> None:
    path = tmp_path / name / "store.sqlite3"
    built = build_stores(make_settings(path))
    assert built.ping() is True
    assert path.exists()


def test_usage_report(stores: Stores) -> None:
    d1, d2 = date(2026, 12, 14), date(2026, 12, 15)
    for decision, cats in (("block", {"SECRET": 1}), ("allow", {}), ("block", {"SECRET": 2})):
        stores.usage.record(
            day=d1,
            route="demo-model",
            decision=decision,
            category_counts=cats,
            tokens_in=5,
            tokens_out=7,
        )
    stores.usage.record(
        day=d2,
        route="demo-model",
        decision="redact",
        category_counts={"FINANCIAL": 1},
        tokens_in=1,
        tokens_out=2,
    )
    report = stores.usage.report(start=d1, end=d2)
    assert [r.day for r in report] == [d2, d1]
    first = report[1]
    assert (first.requests, first.tokens_in, first.tokens_out) == (3, 15, 21)
    assert first.decision_counts == {"block": 2, "allow": 1}
    assert first.category_counts == {"SECRET": 3}
    assert stores.usage.report(start=d2, end=d2)[0].decision_counts == {"redact": 1}
    assert stores.usage.report(start=date(2020, 1, 1), end=date(2020, 1, 2)) == []
    with pytest.raises(StoreError):
        stores.usage.record(
            day=d1, route="r", decision="a b", category_counts={}, tokens_in=0, tokens_out=0
        )
    with pytest.raises(StoreError):
        stores.usage.record(
            day=d1, route="r", decision="allow", category_counts={}, tokens_in=-1, tokens_out=0
        )


# --- Concurrency -------------------------------------------------------------------------------


def test_concurrent_issue_verify_and_usage(stores: Stores) -> None:
    errors: list[BaseException] = []
    secrets_: list[str] = []
    lock = threading.Lock()

    def worker(n: int) -> None:
        try:
            for _ in range(5):
                issued = stores.api_keys.issue(
                    DEMO_SERVICE_ACCOUNT_ID, expires_in_days=1, actor="act_a"
                )
                assert stores.api_keys.verify(issued.secret, now=datetime.now(UTC)) is not None
                stores.usage.record(
                    day=date(2026, 12, 15),
                    route="r",
                    decision="allow",
                    category_counts={"PERSON": 1},
                    tokens_in=1,
                    tokens_out=1,
                )
                stores.audit.start(_start(f"req_t{n}_{len(secrets_)}_{issued.record.prefix}", NOW))
                with lock:
                    secrets_.append(issued.secret)
        except BaseException as exc:  # noqa: BLE001 - collected and asserted below
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(set(secrets_)) == 40
    assert len(stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID)) == 40
    day = stores.usage.report(start=date(2026, 12, 15), end=date(2026, 12, 15))[0]
    assert (day.requests, day.category_counts) == (40, {"PERSON": 40})


def test_concurrent_policy_versions_are_unique(stores: Stores) -> None:
    errors: list[BaseException] = []

    def worker(n: int) -> None:
        try:
            stores.policies.create({"route": f"r{n}"}, actor="act_a")
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert sorted(p.version for p in stores.policies.list()) == list(range(1, 10))


# --- Properties --------------------------------------------------------------------------------


@settings(max_examples=60, deadline=None)
@given(st.text(max_size=80))
def test_verify_never_raises_on_arbitrary_input(presented: str) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        local = build_stores(make_settings(Path(tmp) / "h.sqlite3"))
        assert local.api_keys.verify(presented, now=NOW) is None
