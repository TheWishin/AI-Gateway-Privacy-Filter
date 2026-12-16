"""In-memory fakes of the store ports (I-5) for control plane tests. Synthetic data only.

The SQLite store (D1-09) is built in parallel; these fakes follow the port docstrings, including
the all-or-nothing contract of ``UnitOfWork.atomic()``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import string
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Literal

from gateway.domain.stores import (
    DEMO_ADMIN_ACTOR,
    AdapterType,
    ApiKeyRecord,
    AuditRecord,
    IssuedApiKey,
    ProviderConfigRecord,
    RequestEventEnd,
    RequestEventStart,
    StoredPolicy,
    StoreError,
    Stores,
    UsageDay,
)
from gw_privacy.policy.defaults import default_policy_document

Clock = Callable[[], datetime]


class FakeClock:
    """Mutable UTC clock for deterministic expiry tests."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta


def _digest(definition: Mapping[str, object]) -> str:
    canonical = json.dumps(definition, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class FakePolicyStore:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._items: list[StoredPolicy] = []
        self.fail = False
        seeded = self.create(default_policy_document(), actor=DEMO_ADMIN_ACTOR)
        self.activate(seeded.policy_id, actor=DEMO_ADMIN_ACTOR)

    def _check(self) -> None:
        if self.fail:
            raise StoreError

    def active(self) -> StoredPolicy | None:
        self._check()
        return next((p for p in self._items if p.status == "active"), None)

    def get(self, policy_id: str) -> StoredPolicy | None:
        self._check()
        return next((p for p in self._items if p.policy_id == policy_id), None)

    def list(self, *, limit: int = 50) -> Sequence[StoredPolicy]:
        self._check()
        return sorted(self._items, key=lambda p: p.version, reverse=True)[:limit]

    def create(self, definition: Mapping[str, object], *, actor: str) -> StoredPolicy:
        self._check()
        policy = StoredPolicy(
            policy_id=str(uuid.uuid4()),
            version=max((p.version for p in self._items), default=0) + 1,
            status="draft",
            route=str(definition.get("route", "external-approved")),
            digest=_digest(definition),
            created_at=self._clock(),
            created_by=actor,
            activated_at=None,
            definition=dict(definition),
        )
        self._items.append(policy)
        return policy

    def activate(self, policy_id: str, *, actor: str) -> StoredPolicy:
        self._check()
        target = self.get(policy_id)
        if target is None:
            raise KeyError(policy_id)
        updated: list[StoredPolicy] = []
        for item in self._items:
            if item.policy_id == policy_id:
                updated.append(replace(item, status="active", activated_at=self._clock()))
            elif item.status == "active":
                updated.append(replace(item, status="superseded"))
            else:
                updated.append(item)
        self._items = updated
        result = self.get(policy_id)
        assert result is not None
        return result


@dataclass
class FakeAuditStore:
    clock: Clock
    records: list[AuditRecord] = field(default_factory=list)
    fail_admin: bool = False

    def start(self, event: RequestEventStart) -> None:
        self.records.append(
            AuditRecord(
                event_id=str(uuid.uuid4()),
                stream="request",
                event_type="request.started",
                occurred_at=event.occurred_at,
                request_id=event.request_id,
                actor_ref=event.actor_ref,
                route=event.route,
                policy_version=str(event.policy_version) if event.policy_version else None,
                decision=event.decision,
                category_counts=dict(event.category_counts),
                status="started",
            )
        )

    def finish(self, event: RequestEventEnd) -> None:
        self.records.append(
            AuditRecord(
                event_id=str(uuid.uuid4()),
                stream="request",
                event_type=f"request.{event.status}",
                occurred_at=event.occurred_at,
                request_id=event.request_id,
                actor_ref=DEMO_ADMIN_ACTOR,
                status=event.status,
                error_code=event.error_code,
                provider_dispatched=event.provider_dispatched,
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
    ) -> None:
        if self.fail_admin:
            raise StoreError
        self.records.append(
            AuditRecord(
                event_id=str(uuid.uuid4()),
                stream="admin",
                event_type=event_type,
                occurred_at=self.clock(),
                request_id=request_id,
                actor_ref=actor_ref,
                resource_type=resource_type,
                resource_id=resource_id,
            )
        )

    def list(
        self,
        *,
        limit: int = 50,
        before: datetime | None = None,
        stream: Literal["request", "admin"] | None = None,
    ) -> Sequence[AuditRecord]:
        selected = [
            r
            for r in self.records
            if (stream is None or r.stream == stream) and (before is None or r.occurred_at < before)
        ]
        return sorted(selected, key=lambda r: r.occurred_at, reverse=True)[:limit]

    def admin_events(self) -> list[AuditRecord]:
        return [r for r in self.records if r.stream == "admin"]


_PREFIX_ALPHABET = string.ascii_lowercase + string.digits


class FakeApiKeyStore:
    def __init__(self, pepper: bytes, clock: Clock) -> None:
        self._pepper = pepper
        self._clock = clock
        self._records: dict[str, ApiKeyRecord] = {}
        self._digests: dict[str, bytes] = {}

    def _mac(self, secret: str) -> bytes:
        return hmac.new(self._pepper, secret.encode(), hashlib.sha256).digest()

    def issue(self, service_account_id: str, *, expires_in_days: int, actor: str) -> IssuedApiKey:
        prefix = "gwk_" + "".join(secrets.choice(_PREFIX_ALPHABET) for _ in range(8))
        secret = f"{prefix}_{secrets.token_urlsafe(32)}"
        now = self._clock()
        record = ApiKeyRecord(
            key_id=str(uuid.uuid4()),
            service_account_id=service_account_id,
            prefix=prefix,
            created_at=now,
            expires_at=now + timedelta(days=expires_in_days),
        )
        self._records[record.key_id] = record
        self._digests[record.key_id] = self._mac(secret)
        return IssuedApiKey(record=record, secret=secret)

    def verify(self, presented: str, *, now: datetime) -> ApiKeyRecord | None:
        digest = self._mac(presented)
        for key_id, record in self._records.items():
            if record.prefix != presented[:12]:
                continue
            if not hmac.compare_digest(digest, self._digests[key_id]):
                continue
            if record.revoked_at is not None or record.expires_at <= now:
                return None
            return record
        return None

    def revoke(self, key_id: str, *, actor: str) -> bool:
        record = self._records.get(key_id)
        if record is None:
            return False
        if record.revoked_at is None:
            self._records[key_id] = replace(record, revoked_at=self._clock())
        return True

    def list(self, service_account_id: str) -> Sequence[ApiKeyRecord]:
        return [r for r in self._records.values() if r.service_account_id == service_account_id]


class FakeProviderConfigStore:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._items: dict[str, ProviderConfigRecord] = {}
        self.upsert(
            name="demo",
            adapter_type="demo_offline",
            endpoint_ref="demo-offline",
            region_claim="CH",
            status="approved",
            model=None,
            actor=DEMO_ADMIN_ACTOR,
        )

    def list(self) -> Sequence[ProviderConfigRecord]:
        return list(self._items.values())

    def get(self, name: str) -> ProviderConfigRecord | None:
        return self._items.get(name)

    def upsert(
        self,
        *,
        name: str,
        adapter_type: AdapterType,
        endpoint_ref: str,
        region_claim: str,
        status: Literal["pending_review", "approved", "disabled"],
        model: str | None,
        actor: str,
    ) -> ProviderConfigRecord:
        existing = self._items.get(name)
        now = self._clock()
        record = ProviderConfigRecord(
            config_id=existing.config_id if existing else str(uuid.uuid4()),
            name=name,
            adapter_type=adapter_type,
            endpoint_ref=endpoint_ref,
            region_claim=region_claim,
            status=status,
            model=model,
            created_at=existing.created_at if existing else now,
            approved_at=now if status == "approved" else None,
        )
        self._items[name] = record
        return record


@dataclass
class FakeUsageStore:
    rows: list[UsageDay] = field(default_factory=list)

    def record(
        self,
        *,
        day: date,
        route: str,
        decision: str,
        category_counts: Mapping[str, int],
        tokens_in: int,
        tokens_out: int,
    ) -> None:
        self.rows.append(
            UsageDay(
                day=day,
                route=route,
                requests=1,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                decision_counts={decision: 1},
                category_counts=dict(category_counts),
            )
        )

    def report(self, *, start: date, end: date) -> Sequence[UsageDay]:
        return [row for row in self.rows if start <= row.day <= end]


class FakeUnitOfWork:
    """All-or-nothing writes over the fakes: their state is restored when the block raises.

    ``fail_commit`` makes the commit itself fail after the block (the port raises
    ``StoreError`` and nothing of the block is kept)."""

    def __init__(self, stores: FakeStores) -> None:
        self._stores = stores
        self.fail_commit = False

    @contextmanager
    def atomic(self) -> Iterator[Stores]:
        saved = self._stores.snapshot()
        try:
            yield self._stores.container()
            if self.fail_commit:
                raise StoreError
        except BaseException:
            self._stores.restore(saved)
            raise


@dataclass(frozen=True)
class _Snapshot:
    policies: list[StoredPolicy]
    audit: list[AuditRecord]
    key_records: dict[str, ApiKeyRecord]
    key_digests: dict[str, bytes]
    providers: dict[str, ProviderConfigRecord]
    usage: list[UsageDay]


@dataclass
class FakeStores:
    """Typed access to the fakes plus the ``Stores`` container handed to the gateway."""

    policies: FakePolicyStore
    audit: FakeAuditStore
    api_keys: FakeApiKeyStore
    provider_configs: FakeProviderConfigStore
    usage: FakeUsageStore
    unit_of_work: FakeUnitOfWork = field(init=False)

    def __post_init__(self) -> None:
        self.unit_of_work = FakeUnitOfWork(self)

    @classmethod
    def build(cls, clock: Clock, pepper: bytes) -> FakeStores:
        return cls(
            policies=FakePolicyStore(clock),
            audit=FakeAuditStore(clock),
            api_keys=FakeApiKeyStore(pepper, clock),
            provider_configs=FakeProviderConfigStore(clock),
            usage=FakeUsageStore(),
        )

    def container(self) -> Stores:
        return Stores(
            policies=self.policies,
            audit=self.audit,
            api_keys=self.api_keys,
            provider_configs=self.provider_configs,
            usage=self.usage,
            unit_of_work=self.unit_of_work,
        )

    # Records are frozen and replaced, never changed in place: shallow copies suffice.
    def snapshot(self) -> _Snapshot:
        return _Snapshot(
            policies=list(self.policies._items),
            audit=list(self.audit.records),
            key_records=dict(self.api_keys._records),
            key_digests=dict(self.api_keys._digests),
            providers=dict(self.provider_configs._items),
            usage=list(self.usage.rows),
        )

    def restore(self, saved: _Snapshot) -> None:
        self.policies._items = list(saved.policies)
        self.audit.records = list(saved.audit)
        self.api_keys._records = dict(saved.key_records)
        self.api_keys._digests = dict(saved.key_digests)
        self.provider_configs._items = dict(saved.providers)
        self.usage.rows = list(saved.usage)
