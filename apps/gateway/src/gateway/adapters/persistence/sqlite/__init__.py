"""SQLite store (ticket D1-09, owner: team A). Frozen factory signature (D1-02).

Schema: docs/architecture/datenmodell-und-mandantentrennung.md section 13 (D1 sub-model),
SQLAlchemy Core, ``create_all`` plus ``schema_version`` table (ADR-023 AB-1).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from gw_privacy.policy.defaults import default_policy_document
from sqlalchemy import func, insert, select

from gateway.adapters.persistence.sqlite import _schema as s
from gateway.adapters.persistence.sqlite._audit import SqliteAuditStore
from gateway.adapters.persistence.sqlite._db import TENANT, Db, enc, now, open_engine
from gateway.adapters.persistence.sqlite._keys import SqliteApiKeyStore
from gateway.adapters.persistence.sqlite._policies import (
    SqlitePolicyStore,
    insert_activation,
    insert_policy,
)
from gateway.adapters.persistence.sqlite._providers import SqliteProviderConfigStore, upsert_config
from gateway.adapters.persistence.sqlite._usage import SqliteUsageStore
from gateway.domain.stores import (
    DEMO_ADMIN_ACTOR,
    DEMO_SERVICE_ACCOUNT_ID,
    DEMO_SERVICE_ACCOUNT_NAME,
    StoreError,
    Stores,
)
from gateway.platform.config import Settings


def _init_schema(db: Db) -> None:
    with db.tx() as conn:
        s.metadata.create_all(conn)
        for ddl in s.TRIGGER_DDL:
            conn.exec_driver_sql(ddl)
        found = conn.execute(select(func.max(s.schema_version.c.version))).scalar()
        if found is None:
            conn.execute(
                insert(s.schema_version).values(version=s.SCHEMA_VERSION, applied_at=enc(now()))
            )
            return
        # Known older layout: upgrade in the same transaction (all or nothing).
        while found in s.UPGRADE_DDL and found < s.SCHEMA_VERSION:
            for ddl in s.UPGRADE_DDL[found]:
                conn.exec_driver_sql(ddl)
            found += 1
            conn.execute(insert(s.schema_version).values(version=found, applied_at=enc(now())))
        if found != s.SCHEMA_VERSION:
            # Unknown layout: never run against it (fail closed). Demo reset = delete the file.
            raise StoreError("STORE_SCHEMA_MISMATCH")


def _seed(db: Db) -> None:
    """Idempotent first-start data: default policy v1 (active), demo account and provider."""
    with db.tx() as conn:
        has_policy = conn.execute(
            select(s.policies.c.id).where(s.policies.c.tenant_id == TENANT).limit(1)
        ).first()
        if has_policy is None:
            # Stored as given: parsing and validation belong to the policy engine (D1-04).
            policy_id = insert_policy(conn, default_policy_document(), DEMO_ADMIN_ACTOR)
            insert_activation(conn, policy_id, DEMO_ADMIN_ACTOR)
        conn.exec_driver_sql(
            "INSERT OR IGNORE INTO service_accounts (tenant_id, id, name, created_at) "
            "VALUES (?, ?, ?, ?)",
            (TENANT, DEMO_SERVICE_ACCOUNT_ID, DEMO_SERVICE_ACCOUNT_NAME, enc(now())),
        )
        exists = conn.execute(
            select(s.provider_configs.c.id).where(
                s.provider_configs.c.tenant_id == TENANT, s.provider_configs.c.name == "demo"
            )
        ).first()
        if exists is None:
            upsert_config(
                conn,
                name="demo",
                adapter_type="demo_offline",
                endpoint_ref="demo-offline",
                region_claim="CH",
                status="approved",
                model=None,
                actor=DEMO_ADMIN_ACTOR,
            )


class SqliteUnitOfWork:
    """``UnitOfWork`` on SQLite: one ``BEGIN IMMEDIATE`` transaction that all stores share.
    A block that went on after a store method raised is rolled back (``StoreError``), wherever
    in the method the exception came from (``Db.bound()``)."""

    def __init__(self, db: Db, pepper: bytes) -> None:
        self._db = db
        self._pepper = pepper

    @contextmanager
    def atomic(self) -> Iterator[Stores]:
        with self._db.atomic() as bound:
            yield _stores(bound, self._pepper)


def _stores(db: Db, pepper: bytes) -> Stores:
    return Stores(
        policies=db.bound(SqlitePolicyStore(db)),
        audit=db.bound(SqliteAuditStore(db)),
        api_keys=db.bound(SqliteApiKeyStore(db, pepper)),
        provider_configs=db.bound(SqliteProviderConfigStore(db)),
        usage=db.bound(SqliteUsageStore(db)),
        unit_of_work=SqliteUnitOfWork(db, pepper),
    )


def build_stores(settings: Settings) -> Stores:
    """Open (or create) the database at ``settings.database_path``, create the schema, seed the
    default policy version 1 (active), the demo service account and the demo provider config."""
    db = Db(open_engine(settings.database_path))
    _init_schema(db)
    _seed(db)
    return _stores(db, settings.key_pepper.reveal().encode("utf-8"))
