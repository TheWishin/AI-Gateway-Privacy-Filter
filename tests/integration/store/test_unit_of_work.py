"""Unit of work of the SQLite store (INV-35, ADR-006): a change and its admin event share one
transaction and are stored together or not at all. Synthetic data only."""

from __future__ import annotations

import contextlib
import itertools
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from gateway.adapters.persistence.sqlite import _keys, _providers
from gateway.adapters.persistence.sqlite._audit import SqliteAuditStore
from gateway.adapters.persistence.sqlite._db import Db, open_engine
from gateway.adapters.persistence.sqlite._policies import SqlitePolicyStore
from gateway.domain.stores import (
    DEMO_SERVICE_ACCOUNT_ID,
    AuditStore,
    Rollback,
    StoreError,
    Stores,
)
from gw_privacy.policy.defaults import default_policy_document
from sqlalchemy import Connection, event

from .conftest import committed_rows, failing_admin_events, failing_after_write, row_counts

ACTOR = "act_uowtest01"
#: An activation of a policy that does not exist; with deferred foreign keys only COMMIT fails.
ORPHAN_ACTIVATION = (
    "INSERT INTO policy_activations (tenant_id, policy_id, activated_at, activated_by) "
    "VALUES ('t_demo', 'missing', '2026-12-15T09:00:00.000000+00:00', 'act_uowtest01')"
)


def _event(audit: AuditStore, request_id: str = "req_uow0001") -> None:
    audit.admin_event(
        request_id=request_id,
        actor_ref=ACTOR,
        event_type="policy.created",
        resource_type="policy",
        resource_id=None,
    )


def _change_everything(tx: Stores) -> None:
    """One write per store that the control plane changes, plus the admin event."""
    tx.policies.create(default_policy_document(), actor=ACTOR)
    tx.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR)
    tx.provider_configs.upsert(
        name="gemini",
        adapter_type="google_gemini",
        endpoint_ref="gemini-public",
        region_claim="US",
        status="disabled",
        model=None,
        actor=ACTOR,
    )
    _event(tx.audit)


def test_change_and_admin_event_commit_together(stores: Stores, db_path: Path) -> None:
    before = row_counts(db_path)
    with stores.unit_of_work.atomic() as tx:
        _change_everything(tx)
        assert row_counts(db_path) == before  # nothing is visible before the commit
    assert row_counts(db_path) == {
        **before,
        "policies": before["policies"] + 1,
        "api_keys": 1,
        "provider_configs": before["provider_configs"] + 1,
        "admin_events": 1,
    }
    (key,) = stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID)
    assert key.revoked_at is None
    assert stores.provider_configs.get("gemini") is not None


def test_an_exception_in_the_block_rolls_everything_back(stores: Stores, db_path: Path) -> None:
    before = row_counts(db_path)
    with pytest.raises(LookupError, match="synthetic"), stores.unit_of_work.atomic() as tx:
        _change_everything(tx)
        raise LookupError("synthetic")  # passed on unchanged after the rollback
    assert row_counts(db_path) == before
    assert stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == []
    assert stores.provider_configs.get("gemini") is None


def test_a_failed_admin_event_rolls_back_the_change(stores: Stores, db_path: Path) -> None:
    before = row_counts(db_path)
    with (
        failing_admin_events(db_path),
        pytest.raises(StoreError),
        stores.unit_of_work.atomic() as tx,
    ):
        _change_everything(tx)
    assert row_counts(db_path) == before
    # The store keeps working: the same change commits once the audit is writable again.
    with stores.unit_of_work.atomic() as tx:
        _change_everything(tx)
    assert row_counts(db_path)["admin_events"] == 1


def test_a_failed_commit_stores_nothing_and_releases_the_connection(
    stores: Stores, db_path: Path
) -> None:
    db = Db(open_engine(db_path))
    before = row_counts(db_path)
    with pytest.raises(StoreError), db.atomic() as bound:
        _event(SqliteAuditStore(bound))
        with bound.tx() as conn:
            conn.exec_driver_sql("PRAGMA defer_foreign_keys = ON")
            conn.exec_driver_sql(ORPHAN_ACTIVATION)
    assert row_counts(db_path) == before
    # The connection did not go back to the pool inside the failed transaction: the next
    # write on the same engine neither fails nor waits for the write lock.
    _event(SqliteAuditStore(db))
    assert row_counts(db_path)["admin_events"] == 1


def test_a_lost_transaction_is_not_continued_outside_the_unit(
    stores: Stores, db_path: Path
) -> None:
    """SQLite rolls a transaction back by itself after some I/O errors; later writes of the
    block must fail instead of running one by one in autocommit mode."""
    db = Db(open_engine(db_path))
    before = row_counts(db_path)
    with pytest.raises(StoreError), db.atomic() as bound:
        audit = SqliteAuditStore(bound)
        _event(audit, "req_uow0001")
        with bound.tx() as conn:
            conn.exec_driver_sql("ROLLBACK")
        _event(audit, "req_uow0002")
    assert row_counts(db_path) == before
    with pytest.raises(StoreError), db.atomic() as bound:
        _event(SqliteAuditStore(bound))
        with bound.tx() as conn:
            conn.exec_driver_sql("ROLLBACK")
    assert row_counts(db_path) == before
    _event(SqliteAuditStore(db))
    assert row_counts(db_path)["admin_events"] == 1


def test_units_of_work_do_not_nest(stores: Stores, db_path: Path) -> None:
    with stores.unit_of_work.atomic() as tx:
        with pytest.raises(StoreError), tx.unit_of_work.atomic():
            pass
        _event(tx.audit)
    # The refused inner block left the outer transaction intact.
    assert row_counts(db_path)["admin_events"] == 1


def test_a_nested_unit_is_refused_without_a_second_connection(
    stores: Stores, db_path: Path
) -> None:
    """Refused by the guard, not by the write lock: a second connection would wait for the
    lock of the outer transaction for the whole busy timeout and only then fail."""
    db = Db(open_engine(db_path))  # schema and seed from ``stores``
    checkouts: list[object] = []

    def checkout(*args: object) -> None:
        checkouts.append(args)

    with db.atomic() as bound:
        event.listen(db.engine, "checkout", checkout)
        try:
            with pytest.raises(StoreError), bound.atomic():
                pass
        finally:
            event.remove(db.engine, "checkout", checkout)
        _event(SqliteAuditStore(bound))
    assert checkouts == []
    assert row_counts(db_path)["admin_events"] == 1


def test_a_block_that_goes_on_after_a_failed_store_call_is_not_committed(
    stores: Stores, db_path: Path
) -> None:
    """``policies.create`` inserts the version, then its read-back fails: SQLite undoes only
    that statement, the version stays in the transaction. The unit does not commit it, also
    when the caller handles the error and ends the block normally."""
    before = committed_rows(db_path)
    with pytest.raises(StoreError), stores.unit_of_work.atomic() as tx:
        _event(tx.audit)
        with failing_after_write("policies") as failed, pytest.raises(StoreError):
            tx.policies.create(default_policy_document(), actor=ACTOR)
        assert failed == ["SELECT"]
        with pytest.raises(StoreError):  # later calls of the block fail as well
            _event(tx.audit, "req_uow0002")
    assert committed_rows(db_path) == before
    # The store keeps working after the rollback.
    with stores.unit_of_work.atomic() as tx:
        _event(tx.audit)
    assert row_counts(db_path)["admin_events"] == 1


def _read_back_finds_nothing(monkeypatch: pytest.MonkeyPatch, *, after: int) -> None:
    """``SqlitePolicyStore._get`` finds the row ``after`` times, then returns ``None``: the
    read-back of ``create`` or ``activate`` comes back empty, and the method raises after its
    statement block."""
    real = SqlitePolicyStore._get
    calls = itertools.count()

    def get(self: SqlitePolicyStore, conn: Connection, policy_id: str) -> object:
        return real(self, conn, policy_id) if next(calls) < after else None

    monkeypatch.setattr(SqlitePolicyStore, "_get", get)


def _row_cannot_be_decoded(module: object) -> Callable[[pytest.MonkeyPatch], None]:
    """``module._record`` raises: the row that the method wrote and read back cannot be turned
    into a record, after the statement block."""

    def inject(monkeypatch: pytest.MonkeyPatch) -> None:
        def record(row: object) -> object:
            raise ValueError("synthetic decode fault")

        monkeypatch.setattr(module, "_record", record)

    return inject


def _no_setup(stores: Stores) -> str:
    return ""


def _draft(stores: Stores) -> str:
    return stores.policies.create(default_policy_document(), actor=ACTOR).policy_id


def _upsert_gemini(tx: Stores, _: str) -> object:
    return tx.provider_configs.upsert(
        name="gemini",
        adapter_type="google_gemini",
        endpoint_ref="gemini-public",
        region_claim="US",
        status="disabled",
        model=None,
        actor=ACTOR,
    )


@dataclass(frozen=True)
class AfterBlock:
    """A store method that writes and then fails after its statement block."""

    name: str
    setup: Callable[[Stores], str]
    inject: Callable[[pytest.MonkeyPatch], None]
    change: Callable[[Stores, str], object]
    error: type[Exception]


AFTER_BLOCK_FAULTS = [
    AfterBlock(
        "policies.create",
        _no_setup,
        lambda patch: _read_back_finds_nothing(patch, after=0),
        lambda tx, _: tx.policies.create(default_policy_document(), actor=ACTOR),
        StoreError,
    ),
    AfterBlock(
        "policies.activate",
        _draft,
        lambda patch: _read_back_finds_nothing(patch, after=1),
        lambda tx, policy_id: tx.policies.activate(policy_id, actor=ACTOR),
        StoreError,
    ),
    AfterBlock(
        "provider_configs.upsert",
        _no_setup,
        _row_cannot_be_decoded(_providers),
        _upsert_gemini,
        ValueError,
    ),
    AfterBlock(
        "api_keys.issue",
        _no_setup,
        _row_cannot_be_decoded(_keys),
        lambda tx, _: tx.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR),
        ValueError,
    ),
]


@pytest.mark.parametrize("fault", AFTER_BLOCK_FAULTS, ids=lambda fault: fault.name)
def test_a_store_method_that_fails_after_its_statements_is_not_committed(
    stores: Stores, db_path: Path, monkeypatch: pytest.MonkeyPatch, fault: AfterBlock
) -> None:
    """The method has written its row and fails afterwards, outside its statement block. The
    caller swallows the error and records the event as if the change had worked: the unit
    rolls back, nothing of the block is stored."""
    target = fault.setup(stores)
    before = committed_rows(db_path)
    with monkeypatch.context() as patch:
        fault.inject(patch)
        with pytest.raises(StoreError), stores.unit_of_work.atomic() as tx:
            with pytest.raises(fault.error):
                fault.change(tx, target)
            with contextlib.suppress(StoreError):
                _event(tx.audit)
    assert committed_rows(db_path) == before
    # Without the fault, the same change commits together with its event.
    with stores.unit_of_work.atomic() as tx:
        fault.change(tx, target)
        _event(tx.audit)
    after = committed_rows(db_path)
    assert len(after["admin_events"]) == len(before["admin_events"]) + 1
    assert after != {**before, "admin_events": after["admin_events"]}  # and the change itself


def test_rollback_ends_a_block_without_storing_anything(stores: Stores, db_path: Path) -> None:
    """``Rollback``: a block that changed nothing ends without an exception and stores nothing,
    not even what it wrote."""
    before = committed_rows(db_path)
    with stores.unit_of_work.atomic() as tx:
        _change_everything(tx)
        raise Rollback
    assert committed_rows(db_path) == before


@pytest.mark.parametrize("fault", AFTER_BLOCK_FAULTS, ids=lambda fault: fault.name)
def test_rollback_after_a_failed_store_call_raises_store_error(
    stores: Stores, db_path: Path, monkeypatch: pytest.MonkeyPatch, fault: AfterBlock
) -> None:
    """A block that handled a failed store call cannot report "nothing changed": ``Rollback``
    then raises ``StoreError``, and nothing of the block is stored."""
    target = fault.setup(stores)
    before = committed_rows(db_path)
    with monkeypatch.context() as patch:
        fault.inject(patch)
        with pytest.raises(StoreError), stores.unit_of_work.atomic() as tx:
            with pytest.raises(fault.error):
                fault.change(tx, target)
            raise Rollback
    assert committed_rows(db_path) == before


def _prefixes(monkeypatch: pytest.MonkeyPatch, *letters: str) -> None:
    """``secrets.choice`` as ``_keys`` sees it: the n-th key prefix drawn is eight times
    ``letters[n]``; drawing more prefixes than given fails the test."""
    chars = iter("".join(letter * 8 for letter in letters))

    def choice(_alphabet: str) -> str:
        char = next(chars, None)
        assert char is not None, "more key prefixes drawn than the test expects"
        return char

    monkeypatch.setattr(_keys.secrets, "choice", choice)


def test_a_taken_prefix_is_retried_inside_the_unit(
    stores: Stores, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prefixes(monkeypatch, "a", "a", "b")
    taken = stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR)
    assert taken.record.prefix == "gwk_" + "a" * 8
    with stores.unit_of_work.atomic() as tx:
        issued = tx.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR)
        _event(tx.audit)
    assert issued.record.prefix == "gwk_" + "b" * 8
    assert row_counts(db_path)["api_keys"] == 2  # the collision left no row behind
    assert row_counts(db_path)["admin_events"] == 1
    assert stores.api_keys.verify(issued.secret, now=issued.record.created_at) == issued.record


def test_a_key_is_not_issued_when_every_prefix_is_taken(
    stores: Stores, db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prefixes(monkeypatch, *"a" * (1 + 2 * _keys._PREFIX_RETRIES))
    stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR)
    before = committed_rows(db_path)
    with pytest.raises(StoreError):
        stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR)
    with pytest.raises(StoreError), stores.unit_of_work.atomic() as tx:
        tx.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ACTOR)
    assert committed_rows(db_path) == before


def test_bound_stores_are_unusable_after_the_block(stores: Stores, db_path: Path) -> None:
    with stores.unit_of_work.atomic() as tx:
        pass
    with pytest.raises(StoreError):
        tx.policies.list()
    with pytest.raises(StoreError):
        _event(tx.audit)
    assert row_counts(db_path)["admin_events"] == 0
