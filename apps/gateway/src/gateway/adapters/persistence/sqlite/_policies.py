"""PolicyStore on SQLite: immutable versions, an append-only activation log."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import Connection, func, insert, select

from gateway.adapters.persistence.sqlite import _schema as s
from gateway.adapters.persistence.sqlite._db import (
    TENANT,
    Db,
    clamp_limit,
    dec,
    enc,
    invalid,
    now,
    req_text,
)
from gateway.domain.stores import PolicyStatus, StoredPolicy, StoreError


def canonical_json(definition: Mapping[str, object]) -> str:
    return json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest_of(canonical: str) -> str:
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def _active_id(conn: Connection) -> str | None:
    return conn.execute(
        select(s.policy_activations.c.policy_id)
        .where(s.policy_activations.c.tenant_id == TENANT)
        .order_by(s.policy_activations.c.seq.desc())
        .limit(1)
    ).scalar()


def _to_record(conn: Connection, row: Any, active_id: str | None) -> StoredPolicy:
    acts = conn.execute(
        select(func.max(s.policy_activations.c.activated_at)).where(
            s.policy_activations.c.tenant_id == TENANT,
            s.policy_activations.c.policy_id == row.id,
        )
    ).scalar()
    status: PolicyStatus = (
        "active" if row.id == active_id else ("superseded" if acts is not None else "draft")
    )
    definition = json.loads(row.document)
    if not isinstance(definition, dict):
        raise StoreError()
    return StoredPolicy(
        policy_id=row.id,
        version=row.version,
        status=status,
        route=row.route,
        digest=row.digest,
        created_at=dec(row.created_at),
        created_by=row.created_by,
        activated_at=None if acts is None else dec(acts),
        definition=definition,
    )


def insert_policy(conn: Connection, definition: Mapping[str, object], actor: str) -> str:
    """Insert the next version inside an open (immediate) transaction. Returns the id."""
    route = definition.get("route")
    if not isinstance(route, str):
        raise invalid()
    req_text(route)
    req_text(actor)
    canonical = canonical_json(definition)
    version = (
        conn.execute(
            select(func.coalesce(func.max(s.policies.c.version), 0)).where(
                s.policies.c.tenant_id == TENANT
            )
        ).scalar_one()
        + 1
    )
    policy_id = str(uuid.uuid4())
    conn.execute(
        insert(s.policies).values(
            tenant_id=TENANT,
            id=policy_id,
            version=version,
            route=route,
            document=canonical,
            digest=digest_of(canonical),
            created_at=enc(now()),
            created_by=actor,
        )
    )
    return policy_id


def insert_activation(conn: Connection, policy_id: str, actor: str) -> None:
    conn.execute(
        insert(s.policy_activations).values(
            tenant_id=TENANT, policy_id=policy_id, activated_at=enc(now()), activated_by=actor
        )
    )


class SqlitePolicyStore:
    def __init__(self, db: Db) -> None:
        self._db = db

    def _get(self, conn: Connection, policy_id: str) -> StoredPolicy | None:
        row = conn.execute(
            select(s.policies).where(s.policies.c.tenant_id == TENANT, s.policies.c.id == policy_id)
        ).first()
        return None if row is None else _to_record(conn, row, _active_id(conn))

    def active(self) -> StoredPolicy | None:
        with self._db.tx(read_only=True) as conn:
            active_id = _active_id(conn)
            return None if active_id is None else self._get(conn, active_id)

    def get(self, policy_id: str) -> StoredPolicy | None:
        with self._db.tx(read_only=True) as conn:
            return self._get(conn, policy_id)

    def list(self, *, limit: int = 50) -> Sequence[StoredPolicy]:
        with self._db.tx(read_only=True) as conn:
            active_id = _active_id(conn)
            rows = conn.execute(
                select(s.policies)
                .where(s.policies.c.tenant_id == TENANT)
                .order_by(s.policies.c.version.desc())
                .limit(clamp_limit(limit))
            ).all()
            return [_to_record(conn, row, active_id) for row in rows]

    def create(self, definition: Mapping[str, object], *, actor: str) -> StoredPolicy:
        with self._db.tx() as conn:
            policy_id = insert_policy(conn, definition, actor)
            record = self._get(conn, policy_id)
        if record is None:
            raise StoreError()
        return record

    def activate(self, policy_id: str, *, actor: str) -> StoredPolicy:
        req_text(actor)
        with self._db.tx() as conn:
            if self._get(conn, policy_id) is None:
                raise KeyError(policy_id)
            if _active_id(conn) != policy_id:
                insert_activation(conn, policy_id, actor)
            record = self._get(conn, policy_id)
        if record is None:
            raise StoreError()
        return record
