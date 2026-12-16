"""In-memory fakes of the store ports (I-5) for control plane tests. Synthetic data only.

The fakes follow the port docstrings. ``UnitOfWork.atomic()`` follows the SQLite store (D1-09)
on the points listed at ``FakeUnitOfWork``: all or nothing, no commit after a failed store
call, ``Rollback``, no writes through other stores while a block runs, no nesting, and the
stores of a block are unusable after it.
"""

from __future__ import annotations

import copy
import hashlib
import hmac
import json
import secrets
import string
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Literal, cast

from gateway.domain.stores import (
    DEMO_ADMIN_ACTOR,
    AdapterType,
    ApiKeyRecord,
    ApiKeyStore,
    AuditRecord,
    AuditStore,
    IssuedApiKey,
    PolicyStore,
    ProviderConfigRecord,
    ProviderConfigStore,
    RequestEventEnd,
    RequestEventStart,
    RevokeOutcome,
    Rollback,
    StoredPolicy,
    StoreError,
    Stores,
    UsageDay,
    UsageStore,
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


class _Access:
    """Whether a fake may be used now (see ``FakeUnitOfWork``). The outer fakes refuse writes
    while ``unit`` has a block open; the copies of a block refuse every call once it ended.
    ``failed``: a method of a copy raised (``_Watched``), so the block must not be committed."""

    def __init__(self, unit: FakeUnitOfWork | None = None) -> None:
        self.unit = unit
        self.closed = False
        self.failed = False

    def check(self, *, write: bool) -> None:
        if self.closed or (write and self.unit is not None and self.unit.open):
            raise StoreError


class _Watched:
    """A store of one fake block: an exception from any of its methods marks the block failed,
    as ``Db.bound()`` does on SQLite (the method may already have written part of its change)."""

    __slots__ = ("_access", "_store")

    def __init__(self, store: object, access: _Access) -> None:
        self._store = store
        self._access = access

    def __getattr__(self, name: str) -> object:
        if name.startswith("__"):
            raise AttributeError(name)
        member = getattr(self._store, name)
        if not callable(member):
            return member
        access = self._access

        def call(*args: object, **kwargs: object) -> object:
            try:
                return member(*args, **kwargs)
            except BaseException:
                access.failed = True
                raise

        return call


class _RefusedUnitOfWork:
    """The ``unit_of_work`` of a block's stores: units do not nest, and the stores of a block
    are unusable after it, so it always raises ``StoreError`` (as on SQLite)."""

    def atomic(self) -> AbstractContextManager[Stores]:
        raise StoreError


class FakePolicyStore:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._items: list[StoredPolicy] = []
        self.fail = False
        self.access = _Access()
        seeded = self.create(default_policy_document(), actor=DEMO_ADMIN_ACTOR)
        self.activate(seeded.policy_id, actor=DEMO_ADMIN_ACTOR)

    def _check(self, *, write: bool = False) -> None:
        self.access.check(write=write)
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
        self._check(write=True)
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
        self._check(write=True)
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
    access: _Access = field(default_factory=_Access, repr=False, compare=False)

    def start(self, event: RequestEventStart) -> None:
        self.access.check(write=True)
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
        self.access.check(write=True)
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
        reason: str | None = None,
    ) -> None:
        self.access.check(write=True)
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
                reason=reason,
            )
        )

    def list(
        self,
        *,
        limit: int = 50,
        before: datetime | None = None,
        stream: Literal["request", "admin"] | None = None,
    ) -> Sequence[AuditRecord]:
        self.access.check(write=False)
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
        self.access = _Access()

    def _mac(self, secret: str) -> bytes:
        return hmac.new(self._pepper, secret.encode(), hashlib.sha256).digest()

    def issue(self, service_account_id: str, *, expires_in_days: int, actor: str) -> IssuedApiKey:
        self.access.check(write=True)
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
        self.access.check(write=False)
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
        return self.revoke_once(key_id, actor=actor) is not None

    def revoke_once(self, key_id: str, *, actor: str) -> RevokeOutcome | None:
        self.access.check(write=True)
        record = self._records.get(key_id)
        if record is None:
            return None
        if record.revoked_at is not None:
            return "already_revoked"
        self._records[key_id] = replace(record, revoked_at=self._clock())
        return "revoked"

    def list(self, service_account_id: str) -> Sequence[ApiKeyRecord]:
        self.access.check(write=False)
        return [r for r in self._records.values() if r.service_account_id == service_account_id]


class FakeProviderConfigStore:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._items: dict[str, ProviderConfigRecord] = {}
        self.access = _Access()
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
        self.access.check(write=False)
        return list(self._items.values())

    def get(self, name: str) -> ProviderConfigRecord | None:
        self.access.check(write=False)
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
        self.access.check(write=True)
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
    access: _Access = field(default_factory=_Access, repr=False, compare=False)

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
        self.access.check(write=True)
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
        self.access.check(write=False)
        return [row for row in self.rows if start <= row.day <= end]


class FakeUnitOfWork:
    """``UnitOfWork`` over the fakes. On these points it behaves as the SQLite store (D1-09):

    * The block works on copies of the fakes. Their state becomes the state of the fakes when
      the block ends normally and is dropped when it raises: a rollback never undoes a write
      made outside the block, and reads outside the block see the state from before it.
    * An exception from any method of the block's stores marks the block failed, also when the
      block handles it: the block is then not committed (``StoreError``).
    * A block that raises ``Rollback`` keeps nothing and ends without an exception, unless it
      was marked failed (then ``StoreError``).
    * While a block runs, every write through the outer fakes raises ``StoreError`` (on SQLite
      it would wait for the block's write lock and fail), so the commit cannot lose one either.
    * Blocks do not nest, and the stores of a block, its ``unit_of_work`` included, raise
      ``StoreError`` once it has ended.

    The fakes raise at once where SQLite waits for its busy timeout. ``fail_commit`` makes the
    commit itself fail after the block (the port raises ``StoreError`` and nothing of the
    block is kept)."""

    def __init__(self, stores: FakeStores) -> None:
        self._stores = stores
        self.fail_commit = False
        self.open = False

    @contextmanager
    def atomic(self) -> Iterator[Stores]:
        if self.open:
            raise StoreError  # units do not nest: the open block owns the transaction
        access = _Access()
        copied = self._stores.copy_for_unit(access)
        self.open = True
        try:
            yield copied.block_container(access)
            if access.failed or self.fail_commit:
                raise StoreError  # the block went on after a failed store call, or no commit
        except Rollback:
            if access.failed:
                raise StoreError from None  # a failed store call never ends as "no change"
            return  # nothing of the block is kept
        finally:
            self.open = False
            access.closed = True
        self._stores.load(copied.snapshot())  # commit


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
        self._grant(_Access(self.unit_of_work))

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

    def _grant(self, access: _Access) -> None:
        self.policies.access = access
        self.audit.access = access
        self.api_keys.access = access
        self.provider_configs.access = access
        self.usage.access = access

    def copy_for_unit(self, access: _Access) -> FakeStores:
        """Copies of the fakes for one block of ``unit_of_work``: same clock, pepper and fault
        switches, and a state of their own."""
        copied = FakeStores(
            policies=copy.copy(self.policies),
            audit=copy.copy(self.audit),
            api_keys=copy.copy(self.api_keys),
            provider_configs=copy.copy(self.provider_configs),
            usage=copy.copy(self.usage),
        )
        copied.load(self.snapshot())
        copied._grant(access)
        return copied

    def block_container(self, access: _Access) -> Stores:
        """The ``Stores`` that a block of ``FakeUnitOfWork`` yields over these copies."""
        return Stores(
            policies=cast(PolicyStore, _Watched(self.policies, access)),
            audit=cast(AuditStore, _Watched(self.audit, access)),
            api_keys=cast(ApiKeyStore, _Watched(self.api_keys, access)),
            provider_configs=cast(ProviderConfigStore, _Watched(self.provider_configs, access)),
            usage=cast(UsageStore, _Watched(self.usage, access)),
            unit_of_work=_RefusedUnitOfWork(),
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

    def load(self, saved: _Snapshot) -> None:
        """Replace the state of the fakes with ``saved`` (copies, so that the two stay apart)."""
        self.policies._items = list(saved.policies)
        self.audit.records = list(saved.audit)
        self.api_keys._records = dict(saved.key_records)
        self.api_keys._digests = dict(saved.key_digests)
        self.provider_configs._items = dict(saved.providers)
        self.usage.rows = list(saved.usage)
