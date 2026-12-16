"""Fixtures for the SQLite store tests (databases live under ``tmp_path``)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Final

import pytest
from gateway.adapters.persistence.sqlite import build_stores
from gateway.domain.stores import Stores
from gateway.platform.config import Settings, load_settings

PEPPER = "test-only-pepper-000000000000000000000001"


def make_settings(path: Path, pepper: str = PEPPER) -> Settings:
    return load_settings(
        {
            "GATEWAY_ADMIN_PASSWORD": "test-only-password-0001",
            "GATEWAY_KEY_PEPPER": pepper,
            "GATEWAY_DATABASE_PATH": str(path),
        }
    )


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "store.sqlite3"


@pytest.fixture
def stores(db_path: Path) -> Stores:
    return build_stores(make_settings(db_path))


#: Row counts that tests compare before and after a change (fixed statements, no formatting).
COUNT_SQL: Final = {
    "policies": "SELECT count(*) FROM policies",
    "policy_activations": "SELECT count(*) FROM policy_activations",
    "admin_events": "SELECT count(*) FROM admin_events",
    "api_keys": "SELECT count(*) FROM api_keys",
    "provider_configs": "SELECT count(*) FROM provider_configs",
}


def row_counts(path: Path) -> dict[str, int]:
    """Committed rows per table, read through a connection of its own."""
    with closing(sqlite3.connect(path)) as con:
        return {table: con.execute(sql).fetchone()[0] for table, sql in COUNT_SQL.items()}


def admin_rows(path: Path) -> list[tuple[str, str, str | None]]:
    """Committed admin events as (event_type, resource_type, resource_id), oldest first."""
    with closing(sqlite3.connect(path)) as con:
        sql = "SELECT event_type, resource_type, resource_id FROM admin_events ORDER BY seq"
        return list(con.execute(sql).fetchall())


@contextmanager
def failing_admin_events(path: Path) -> Iterator[None]:
    """Every insert into ``admin_events`` fails while the block runs (audit not writable)."""
    with closing(sqlite3.connect(path)) as con:
        con.execute(
            "CREATE TRIGGER test_admin_events_fail BEFORE INSERT ON admin_events "
            "BEGIN SELECT RAISE(ABORT, 'synthetic audit failure'); END"
        )
    try:
        yield
    finally:
        with closing(sqlite3.connect(path)) as con:
            con.execute("DROP TRIGGER test_admin_events_fail")
