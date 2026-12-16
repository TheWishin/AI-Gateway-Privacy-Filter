"""AuditStore on SQLite: append-only request and admin events, metadata only."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal, cast

from sqlalchemy import insert, select

from gateway.adapters.persistence.sqlite import _schema as s
from gateway.adapters.persistence.sqlite._db import (
    TENANT,
    Db,
    clamp_limit,
    counts_json,
    counts_load,
    dec,
    enc,
    invalid,
    non_negative,
    now,
    req_text,
    safe_text,
)
from gateway.domain.stores import (
    AuditRecord,
    RequestEventEnd,
    RequestEventStart,
    RequestStatus,
    StoreError,
)

_FINISH_STATUS = ("succeeded", "blocked", "failed")


def _request_record(row: Any) -> AuditRecord:
    dispatched = row.provider_dispatched
    return AuditRecord(
        event_id=row.event_id,
        stream="request",
        event_type=row.event_type,
        occurred_at=dec(row.occurred_at),
        request_id=row.request_id,
        actor_ref=row.actor_ref,
        route=row.route,
        policy_version=None if row.policy_version is None else str(row.policy_version),
        decision=row.decision,
        category_counts=counts_load(row.category_counts),
        status=cast(RequestStatus | None, row.status),
        error_code=row.error_code,
        provider_dispatched=None if dispatched is None else bool(dispatched),
        latency_ms=row.latency_ms,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
    )


def _admin_record(row: Any) -> AuditRecord:
    return AuditRecord(
        event_id=row.event_id,
        stream="admin",
        event_type=row.event_type,
        occurred_at=dec(row.occurred_at),
        request_id=row.request_id,
        actor_ref=row.actor_ref,
        resource_type=row.resource_type,
        resource_id=row.resource_id,
        reason=row.reason,
    )


class SqliteAuditStore:
    def __init__(self, db: Db) -> None:
        self._db = db

    def start(self, event: RequestEventStart) -> None:
        if event.endpoint not in ("chat", "preview"):
            raise invalid()
        version = non_negative(event.policy_version)
        values = {
            "tenant_id": TENANT,
            "event_id": str(uuid.uuid4()),
            "request_id": req_text(event.request_id),
            "event_type": "request.started",
            "occurred_at": enc(event.occurred_at),
            "endpoint": event.endpoint,
            "actor_ref": req_text(event.actor_ref),
            "route": safe_text(event.route, optional=True),
            "provider_id": safe_text(event.provider_id, optional=True),
            "policy_id": safe_text(event.policy_id, optional=True),
            "policy_version": version,
            "decision": safe_text(event.decision, optional=True),
            "category_counts": counts_json(event.category_counts),
            "status": "started",
        }
        with self._db.tx() as conn:
            conn.execute(insert(s.request_events).values(**values))

    def finish(self, event: RequestEventEnd) -> None:
        if event.status not in _FINISH_STATUS:
            raise invalid()
        values = {
            "request_id": req_text(event.request_id),
            "occurred_at": enc(event.occurred_at),
            "status": event.status,
            "error_code": safe_text(event.error_code, optional=True),
            "provider_dispatched": 1 if event.provider_dispatched else 0,
            "decision": safe_text(event.output_decision, optional=True),
            "category_counts": counts_json(event.output_category_counts),
            "latency_ms": non_negative(event.latency_ms),
            "tokens_in": non_negative(event.tokens_in),
            "tokens_out": non_negative(event.tokens_out),
        }
        with self._db.tx() as conn:
            start = conn.execute(
                select(s.request_events).where(
                    s.request_events.c.tenant_id == TENANT,
                    s.request_events.c.request_id == values["request_id"],
                    s.request_events.c.event_type == "request.started",
                )
            ).first()
            if start is None:
                # No durable start event: refuse (fail closed).
                raise StoreError("STORE_NOT_FOUND")
            conn.execute(
                insert(s.request_events).values(
                    tenant_id=TENANT,
                    event_id=str(uuid.uuid4()),
                    event_type=f"request.{event.status}",
                    endpoint=start.endpoint,
                    actor_ref=start.actor_ref,
                    route=start.route,
                    provider_id=start.provider_id,
                    policy_id=start.policy_id,
                    policy_version=start.policy_version,
                    **values,
                )
            )

    def admin_event(
        self,
        *,
        request_id: str,
        actor_ref: str,
        event_type: str,
        resource_type: str,
        resource_id: str | None,
        reason: str | None = None,
    ) -> None:
        with self._db.tx() as conn:
            conn.execute(
                insert(s.admin_events).values(
                    tenant_id=TENANT,
                    event_id=str(uuid.uuid4()),
                    request_id=req_text(request_id),
                    actor_ref=req_text(actor_ref),
                    event_type=req_text(event_type),
                    resource_type=req_text(resource_type),
                    resource_id=safe_text(resource_id, optional=True),
                    occurred_at=enc(now()),
                    reason=safe_text(reason, optional=True),
                )
            )

    def list(
        self,
        *,
        limit: int = 50,
        before: datetime | None = None,
        stream: Literal["request", "admin"] | None = None,
    ) -> Sequence[AuditRecord]:
        """Newest first, optionally only events strictly before ``before``.

        Known D1 limit: the frozen signature pages by timestamp only, so events sharing the
        exact ``before`` timestamp can be skipped across page boundaries. The control plane
        must treat this as a known limit until the cursor gains a tie-breaker.
        """
        size = clamp_limit(limit)
        cutoff = None if before is None else enc(before)
        records: list[AuditRecord] = []
        with self._db.tx(read_only=True) as conn:
            for name, table, build in (
                ("request", s.request_events, _request_record),
                ("admin", s.admin_events, _admin_record),
            ):
                if stream is not None and stream != name:
                    continue
                query = select(table).where(table.c.tenant_id == TENANT)
                if cutoff is not None:
                    query = query.where(table.c.occurred_at < cutoff)
                query = query.order_by(table.c.occurred_at.desc(), table.c.seq.desc()).limit(size)
                records.extend(build(row) for row in conn.execute(query))
        records.sort(key=lambda r: (r.occurred_at, r.event_id), reverse=True)
        return records[:size]
