"""ProviderConfigStore on SQLite. Never holds a key (ADR-023 AB-4), only configuration."""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from typing import Any, Literal, cast

from sqlalchemy import Connection, insert, select, update

from gateway.adapters.persistence.sqlite import _schema as s
from gateway.adapters.persistence.sqlite._db import (
    TENANT,
    Db,
    dec,
    dec_opt,
    enc,
    invalid,
    now,
    req_text,
    safe_text,
)
from gateway.domain.stores import AdapterType, ProviderConfigRecord

_ADAPTERS = ("demo_offline", "openai_compatible_external", "anthropic", "google_gemini")
_STATUSES = ("pending_review", "approved", "disabled")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
_ENDPOINT_REF = re.compile(r"[a-z0-9][a-z0-9-]{1,62}")
_REGION = re.compile(r"[A-Z]{2}")
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")

ProviderStatus = Literal["pending_review", "approved", "disabled"]


def _record(row: Any) -> ProviderConfigRecord:
    return ProviderConfigRecord(
        config_id=row.id,
        name=row.name,
        adapter_type=cast(AdapterType, row.adapter_type),
        endpoint_ref=row.endpoint_ref,
        region_claim=row.region_claim,
        status=cast(ProviderStatus, row.status),
        model=row.model,
        created_at=dec(row.created_at),
        approved_at=dec_opt(row.approved_at),
    )


def _validate(
    *,
    name: str,
    adapter_type: str,
    endpoint_ref: str,
    region_claim: str,
    status: str,
    model: str | None,
    actor: str,
) -> None:
    ok = (
        _NAME.fullmatch(name)
        and adapter_type in _ADAPTERS
        and _ENDPOINT_REF.fullmatch(endpoint_ref)
        and _REGION.fullmatch(region_claim)
        and status in _STATUSES
        and (model is None or _MODEL.fullmatch(model))
    )
    if not ok:
        raise invalid()
    req_text(actor)


def upsert_config(
    conn: Connection,
    *,
    name: str,
    adapter_type: str,
    endpoint_ref: str,
    region_claim: str,
    status: str,
    model: str | None,
    actor: str,
) -> Any:
    _validate(
        name=name,
        adapter_type=adapter_type,
        endpoint_ref=endpoint_ref,
        region_claim=region_claim,
        status=status,
        model=model,
        actor=actor,
    )
    safe_text(model, optional=True)
    stamp = enc(now())
    existing = conn.execute(
        select(s.provider_configs).where(
            s.provider_configs.c.tenant_id == TENANT, s.provider_configs.c.name == name
        )
    ).first()
    if existing is None:
        conn.execute(
            insert(s.provider_configs).values(
                tenant_id=TENANT,
                id=str(uuid.uuid4()),
                name=name,
                adapter_type=adapter_type,
                endpoint_ref=endpoint_ref,
                region_claim=region_claim,
                status=status,
                model=model,
                created_at=stamp,
                approved_at=stamp if status == "approved" else None,
                updated_by=actor,
            )
        )
    else:
        approved_at = existing.approved_at
        if status == "approved" and approved_at is None:
            approved_at = stamp
        elif status != "approved":
            approved_at = None
        conn.execute(
            update(s.provider_configs)
            .where(s.provider_configs.c.tenant_id == TENANT, s.provider_configs.c.name == name)
            .values(
                adapter_type=adapter_type,
                endpoint_ref=endpoint_ref,
                region_claim=region_claim,
                status=status,
                model=model,
                approved_at=approved_at,
                updated_by=actor,
            )
        )
    return conn.execute(
        select(s.provider_configs).where(
            s.provider_configs.c.tenant_id == TENANT, s.provider_configs.c.name == name
        )
    ).one()


class SqliteProviderConfigStore:
    def __init__(self, db: Db) -> None:
        self._db = db

    def list(self) -> Sequence[ProviderConfigRecord]:
        with self._db.tx(read_only=True) as conn:
            rows = conn.execute(
                select(s.provider_configs)
                .where(s.provider_configs.c.tenant_id == TENANT)
                .order_by(s.provider_configs.c.name)
            ).all()
        return [_record(row) for row in rows]

    def get(self, name: str) -> ProviderConfigRecord | None:
        with self._db.tx(read_only=True) as conn:
            row = conn.execute(
                select(s.provider_configs).where(
                    s.provider_configs.c.tenant_id == TENANT, s.provider_configs.c.name == name
                )
            ).first()
        return None if row is None else _record(row)

    def upsert(
        self,
        *,
        name: str,
        adapter_type: AdapterType,
        endpoint_ref: str,
        region_claim: str,
        status: ProviderStatus,
        model: str | None,
        actor: str,
    ) -> ProviderConfigRecord:
        with self._db.tx() as conn:
            row = upsert_config(
                conn,
                name=name,
                adapter_type=adapter_type,
                endpoint_ref=endpoint_ref,
                region_claim=region_claim,
                status=status,
                model=model,
                actor=actor,
            )
        return _record(row)
