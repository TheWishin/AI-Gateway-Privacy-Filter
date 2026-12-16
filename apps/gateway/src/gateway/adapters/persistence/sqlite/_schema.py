"""Table definitions (SQLAlchemy Core) for the D1 SQLite store.

Metadata only: no column can hold prompt, answer, finding text or a hash of them (INV-13 to
INV-15, ADR-023 AB-1). Only ``Text``, ``Integer`` and ``LargeBinary`` are used so that tables
can be STRICT. Every table carries ``tenant_id`` (always ``t_demo`` in D1).
"""

from __future__ import annotations

from typing import Final

from sqlalchemy import (
    Column,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    PrimaryKeyConstraint,
    Table,
    Text,
    UniqueConstraint,
)

SCHEMA_VERSION: Final = 2

metadata = MetaData()


schema_version = Table(
    "schema_version",
    metadata,
    Column("version", Integer, primary_key=True, autoincrement=False),
    Column("applied_at", Text, nullable=False),
    sqlite_strict=True,
)

service_accounts = Table(
    "service_accounts",
    metadata,
    Column("tenant_id", Text, nullable=False),
    Column("id", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("created_at", Text, nullable=False),
    PrimaryKeyConstraint("tenant_id", "id"),
    UniqueConstraint("tenant_id", "name"),
    sqlite_strict=True,
)

policies = Table(
    "policies",
    metadata,
    Column("tenant_id", Text, nullable=False),
    Column("id", Text, nullable=False),
    Column("version", Integer, nullable=False),
    Column("route", Text, nullable=False),
    Column("document", Text, nullable=False),  # canonical JSON, may hold custom terms
    Column("digest", Text, nullable=False),  # sha256 hex of the canonical JSON
    Column("created_at", Text, nullable=False),
    Column("created_by", Text, nullable=False),
    PrimaryKeyConstraint("tenant_id", "id"),
    UniqueConstraint("tenant_id", "version"),
    sqlite_strict=True,
)

policy_activations = Table(
    "policy_activations",
    metadata,
    Column("seq", Integer, primary_key=True, autoincrement=True),
    Column("tenant_id", Text, nullable=False),
    Column("policy_id", Text, nullable=False),
    Column("activated_at", Text, nullable=False),
    Column("activated_by", Text, nullable=False),
    ForeignKeyConstraint(["tenant_id", "policy_id"], ["policies.tenant_id", "policies.id"]),
    sqlite_strict=True,
)

request_events = Table(
    "request_events",
    metadata,
    Column("seq", Integer, primary_key=True, autoincrement=True),
    Column("tenant_id", Text, nullable=False),
    Column("event_id", Text, nullable=False),
    Column("request_id", Text, nullable=False),
    Column("event_type", Text, nullable=False),
    Column("occurred_at", Text, nullable=False),
    Column("endpoint", Text),
    Column("actor_ref", Text, nullable=False),
    Column("route", Text),
    Column("provider_id", Text),
    Column("policy_id", Text),
    Column("policy_version", Integer),
    Column("decision", Text),
    Column("category_counts", Text, nullable=False),  # JSON object category -> count
    Column("status", Text),
    Column("error_code", Text),
    Column("provider_dispatched", Integer),
    Column("latency_ms", Integer),
    Column("tokens_in", Integer),
    Column("tokens_out", Integer),
    UniqueConstraint("tenant_id", "event_id"),
    UniqueConstraint("tenant_id", "request_id", "event_type"),
    sqlite_strict=True,
)
Index("request_events_time_idx", request_events.c.tenant_id, request_events.c.occurred_at)

admin_events = Table(
    "admin_events",
    metadata,
    Column("seq", Integer, primary_key=True, autoincrement=True),
    Column("tenant_id", Text, nullable=False),
    Column("event_id", Text, nullable=False),
    Column("request_id", Text, nullable=False),
    Column("actor_ref", Text, nullable=False),
    Column("event_type", Text, nullable=False),  # action
    Column("resource_type", Text, nullable=False),
    Column("resource_id", Text),  # target id
    Column("occurred_at", Text, nullable=False),
    # Closed code of the audit catalogue (session and login events); added in version 2.
    Column("reason", Text),
    UniqueConstraint("tenant_id", "event_id"),
    sqlite_strict=True,
)
Index("admin_events_time_idx", admin_events.c.tenant_id, admin_events.c.occurred_at)

api_keys = Table(
    "api_keys",
    metadata,
    Column("tenant_id", Text, nullable=False),
    Column("id", Text, nullable=False),
    Column("service_account_id", Text, nullable=False),
    Column("prefix", Text, nullable=False),
    Column("digest", LargeBinary, nullable=False),  # HMAC-SHA256(pepper, secret), 32 bytes
    Column("created_at", Text, nullable=False),
    Column("created_by", Text, nullable=False),
    Column("expires_at", Text, nullable=False),
    Column("revoked_at", Text),
    Column("revoked_by", Text),
    PrimaryKeyConstraint("tenant_id", "id"),
    UniqueConstraint("prefix"),
    ForeignKeyConstraint(
        ["tenant_id", "service_account_id"],
        ["service_accounts.tenant_id", "service_accounts.id"],
    ),
    sqlite_strict=True,
)
Index("api_keys_sa_idx", api_keys.c.tenant_id, api_keys.c.service_account_id)

provider_configs = Table(
    "provider_configs",
    metadata,
    Column("tenant_id", Text, nullable=False),
    Column("id", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("adapter_type", Text, nullable=False),
    Column("endpoint_ref", Text, nullable=False),
    Column("region_claim", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("model", Text),
    Column("created_at", Text, nullable=False),
    Column("approved_at", Text),
    Column("updated_by", Text, nullable=False),
    PrimaryKeyConstraint("tenant_id", "id"),
    UniqueConstraint("tenant_id", "name"),
    sqlite_strict=True,
)

usage_daily = Table(
    "usage_daily",
    metadata,
    Column("tenant_id", Text, nullable=False),
    Column("day", Text, nullable=False),
    Column("route", Text, nullable=False),
    Column("decision", Text, nullable=False),
    Column("requests", Integer, nullable=False),
    Column("tokens_in", Integer, nullable=False),
    Column("tokens_out", Integer, nullable=False),
    PrimaryKeyConstraint("tenant_id", "day", "route", "decision"),
    sqlite_strict=True,
)

usage_categories_daily = Table(
    "usage_categories_daily",
    metadata,
    Column("tenant_id", Text, nullable=False),
    Column("day", Text, nullable=False),
    Column("route", Text, nullable=False),
    Column("category", Text, nullable=False),
    Column("hits", Integer, nullable=False),
    PrimaryKeyConstraint("tenant_id", "day", "route", "category"),
    sqlite_strict=True,
)

#: Statements that take a database from the version (key) to the next one, oldest first.
#: Version 2 adds ``admin_events.reason`` (session and login events, D1-10). One-way: an older
#: build refuses a newer database (``STORE_SCHEMA_MISMATCH``); going back needs a demo reset.
UPGRADE_DDL: Final[dict[int, tuple[str, ...]]] = {
    1: ("ALTER TABLE admin_events ADD COLUMN reason TEXT",),
}

#: Append-only tables: UPDATE and DELETE are rejected by triggers (SQLite has no GRANTs).
IMMUTABLE_TABLES: Final = ("policies", "policy_activations", "request_events", "admin_events")

#: Request events are append-only too, so no ``UPDATE`` trigger exemption is needed.
TRIGGER_DDL: Final[tuple[str, ...]] = tuple(
    f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb.lower()} BEFORE {verb} ON {table} "
    f"BEGIN SELECT RAISE(ABORT, 'append-only'); END"
    for table in IMMUTABLE_TABLES
    for verb in ("UPDATE", "DELETE")
)
