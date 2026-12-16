"""ApiKeyStore on SQLite: HMAC-SHA256 digests only, the secret is returned exactly once."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, Final

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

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
)
from gateway.domain.stores import ApiKeyRecord, IssuedApiKey, RevokeOutcome, StoreError

_ALPHABET: Final = "abcdefghijklmnopqrstuvwxyz0123456789"
_SECRET = re.compile(r"gwk_([a-z0-9]{8})_[A-Za-z0-9_-]{43}")
MAX_EXPIRY_DAYS: Final = 3650
_PREFIX_RETRIES: Final = 5


def _record(row: Any) -> ApiKeyRecord:
    return ApiKeyRecord(
        key_id=row.id,
        service_account_id=row.service_account_id,
        prefix=row.prefix,
        created_at=dec(row.created_at),
        expires_at=dec(row.expires_at),
        revoked_at=dec_opt(row.revoked_at),
    )


class SqliteApiKeyStore:
    def __init__(self, db: Db, pepper: bytes) -> None:
        self._db = db
        self._pepper = pepper

    def _digest(self, secret: str) -> bytes:
        return hmac.new(self._pepper, secret.encode("ascii"), hashlib.sha256).digest()

    def issue(self, service_account_id: str, *, expires_in_days: int, actor: str) -> IssuedApiKey:
        if (
            isinstance(expires_in_days, bool)
            or not isinstance(expires_in_days, int)
            or not 1 <= expires_in_days <= MAX_EXPIRY_DAYS
        ):
            raise invalid()
        req_text(actor)
        created = now()
        for _ in range(_PREFIX_RETRIES):
            short = "".join(secrets.choice(_ALPHABET) for _ in range(8))
            token = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
            secret = f"gwk_{short}_{token}"
            key_id = str(uuid.uuid4())
            values = {
                "tenant_id": TENANT,
                "id": key_id,
                "service_account_id": service_account_id,
                "prefix": f"gwk_{short}",
                "digest": self._digest(secret),
                "created_at": enc(created),
                "created_by": actor,
                "expires_at": enc(created + timedelta(days=expires_in_days)),
            }
            with self._db.tx() as conn:
                account = conn.execute(
                    select(s.service_accounts.c.id).where(
                        s.service_accounts.c.tenant_id == TENANT,
                        s.service_accounts.c.id == service_account_id,
                    )
                ).first()
                if account is None:
                    raise KeyError(service_account_id)
                # A taken prefix inserts nothing instead of failing. No failed statement is
                # caught and retried: inside a unit of work SQLite would undo only that
                # statement, and the earlier writes of the attempt would be committed with the
                # change (INV-35). Every other failure ends the call.
                conn.execute(
                    sqlite_insert(s.api_keys)
                    .values(**values)
                    .on_conflict_do_nothing(index_elements=["prefix"])
                )
                row = conn.execute(
                    select(s.api_keys).where(
                        s.api_keys.c.tenant_id == TENANT, s.api_keys.c.id == key_id
                    )
                ).first()
            if row is not None:
                return IssuedApiKey(record=_record(row), secret=secret)
            # Prefix collision, the only expected conflict: try a new prefix.
        raise StoreError()

    def verify(self, presented: str, *, now: datetime) -> ApiKeyRecord | None:
        if not isinstance(presented, str) or now.tzinfo is None:
            return None
        match = _SECRET.fullmatch(presented)
        if match is None:
            return None
        prefix = f"gwk_{match.group(1)}"
        candidate = self._digest(presented)
        with self._db.tx(read_only=True) as conn:
            row = conn.execute(
                select(s.api_keys).where(
                    s.api_keys.c.tenant_id == TENANT, s.api_keys.c.prefix == prefix
                )
            ).first()
        # Compare against a dummy digest for unknown prefixes to keep timing uniform.
        stored = bytes(row.digest) if row is not None else bytes(32)
        equal = hmac.compare_digest(candidate, stored)
        if row is None or not equal:
            return None
        if row.revoked_at is not None or dec(row.expires_at) <= now:
            return None
        return _record(row)

    def revoke(self, key_id: str, *, actor: str) -> bool:
        return self.revoke_once(key_id, actor=actor) is not None

    def revoke_once(self, key_id: str, *, actor: str) -> RevokeOutcome | None:
        req_text(actor)
        with self._db.tx() as conn:
            known = conn.execute(
                select(s.api_keys.c.revoked_at).where(
                    s.api_keys.c.tenant_id == TENANT, s.api_keys.c.id == key_id
                )
            ).first()
            if known is None:
                return None
            # Only a key that is not revoked yet changes: ``revoked_at`` keeps the first time,
            # and of two revocations of the same key only one reports ``revoked`` (W1).
            changed = conn.execute(
                update(s.api_keys)
                .where(
                    s.api_keys.c.tenant_id == TENANT,
                    s.api_keys.c.id == key_id,
                    s.api_keys.c.revoked_at.is_(None),
                )
                .values(revoked_at=enc(now()), revoked_by=actor)
            ).rowcount
            # Both statements run in one write transaction: nobody revokes in between. The
            # outcome follows the row count the driver reports; the key is not read back, so a
            # trigger that rewrites the new values would still count as one changed row. Any
            # other count (a driver that reports -1, an update that something skipped) fails
            # closed and rolls back.
            if known.revoked_at is None and changed == 1:
                return "revoked"
            if known.revoked_at is not None and changed == 0:
                return "already_revoked"
            raise StoreError()

    def list(self, service_account_id: str) -> Sequence[ApiKeyRecord]:
        with self._db.tx(read_only=True) as conn:
            rows = conn.execute(
                select(s.api_keys)
                .where(
                    s.api_keys.c.tenant_id == TENANT,
                    s.api_keys.c.service_account_id == service_account_id,
                )
                .order_by(s.api_keys.c.created_at.desc(), s.api_keys.c.id)
            ).all()
        return [_record(row) for row in rows]
