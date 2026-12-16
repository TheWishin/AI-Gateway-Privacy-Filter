"""Unit of work of the SQLite store (INV-35, ADR-006): a change and its admin event share one
transaction and are stored together or not at all. Synthetic data only."""

from __future__ import annotations

from pathlib import Path

import pytest
from gateway.adapters.persistence.sqlite._audit import SqliteAuditStore
from gateway.adapters.persistence.sqlite._db import Db, open_engine
from gateway.domain.stores import DEMO_SERVICE_ACCOUNT_ID, AuditStore, StoreError, Stores
from gw_privacy.policy.defaults import default_policy_document

from .conftest import failing_admin_events, row_counts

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


def test_bound_stores_are_unusable_after_the_block(stores: Stores, db_path: Path) -> None:
    with stores.unit_of_work.atomic() as tx:
        pass
    with pytest.raises(StoreError):
        tx.policies.list()
    with pytest.raises(StoreError):
        _event(tx.audit)
    assert row_counts(db_path)["admin_events"] == 0
