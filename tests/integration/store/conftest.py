"""Fixtures for the SQLite store tests (databases live under ``tmp_path``)."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Final

import pytest
from gateway.adapters.persistence.sqlite import build_stores
from gateway.domain.stores import Stores
from gateway.platform.config import Settings, load_settings
from sqlalchemy import Engine, event

from tests.conftest import TEST_HOST

PEPPER = "test-only-pepper-000000000000000000000001"


def make_settings(path: Path, pepper: str = PEPPER) -> Settings:
    return load_settings(
        {
            "GATEWAY_ADMIN_PASSWORD": "test-only-password-0001",
            "GATEWAY_KEY_PEPPER": pepper,
            "GATEWAY_DATABASE_PATH": str(path),
            "GATEWAY_ALLOWED_HOSTS": TEST_HOST,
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


#: The same tables row by row, in a stable order (fixed statements, no formatting).
ROWS_SQL: Final = {
    "policies": "SELECT * FROM policies ORDER BY version",
    "policy_activations": "SELECT * FROM policy_activations ORDER BY seq",
    "admin_events": "SELECT * FROM admin_events ORDER BY seq",
    "api_keys": "SELECT * FROM api_keys ORDER BY id",
    "provider_configs": "SELECT * FROM provider_configs ORDER BY name",
}


def row_counts(path: Path) -> dict[str, int]:
    """Committed rows per table, read through a connection of its own."""
    with closing(sqlite3.connect(path)) as con:
        return {table: con.execute(sql).fetchone()[0] for table, sql in COUNT_SQL.items()}


def committed_rows(path: Path) -> dict[str, list[tuple[object, ...]]]:
    """Every committed row of the tables above, read through a connection of its own."""
    with closing(sqlite3.connect(path)) as con:
        return {table: list(con.execute(sql).fetchall()) for table, sql in ROWS_SQL.items()}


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


@contextmanager
def skipping_key_updates(path: Path) -> Iterator[None]:
    """Every ``UPDATE`` of ``api_keys`` is skipped without an error while the block runs (a
    trigger with ``RAISE(IGNORE)``): the statement succeeds and reports 0 changed rows."""
    with closing(sqlite3.connect(path)) as con:
        con.execute(
            "CREATE TRIGGER test_api_keys_skip BEFORE UPDATE ON api_keys "
            "BEGIN SELECT RAISE(IGNORE); END"
        )
    try:
        yield
    finally:
        with closing(sqlite3.connect(path)) as con:
            con.execute("DROP TRIGGER test_api_keys_skip")


@contextmanager
def failing_statement(pattern: str) -> Iterator[list[str]]:
    """The first statement that matches ``pattern`` (from its start, case-insensitive, ``.``
    matches newlines) fails once with a driver error. Applies to every engine while the block
    runs; the list receives the verb of the failed statement."""
    statement_re = re.compile(pattern, re.IGNORECASE | re.DOTALL)
    failed: list[str] = []

    def before_cursor_execute(*args: object) -> None:
        statement = args[2]
        assert isinstance(statement, str)
        if not failed and statement_re.match(statement.lstrip()) is not None:
            failed.append(statement.split(maxsplit=1)[0].upper())
            raise sqlite3.OperationalError("synthetic I/O fault")

    event.listen(Engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield failed
    finally:
        event.remove(Engine, "before_cursor_execute", before_cursor_execute)


@contextmanager
def failing_after_write(table: str) -> Iterator[list[str]]:
    """The statement right after the first ``INSERT`` or ``UPDATE`` on ``table`` fails once
    with a driver error, as an I/O error in the middle of a change would. The transaction stays
    open, as it usually does in SQLite when one statement fails. Applies to every engine while
    the block runs; the list receives the verb of the failed statement, so that a test can
    check that the fault fired.
    """
    write = re.compile(rf"\s*(INSERT INTO|UPDATE) {re.escape(table)}\b", re.IGNORECASE)
    armed = False
    failed: list[str] = []

    def before_cursor_execute(*args: object) -> None:
        nonlocal armed
        statement = args[2]
        assert isinstance(statement, str)
        if failed:
            return
        if armed:
            failed.append(statement.split(maxsplit=1)[0].upper())
            raise sqlite3.OperationalError("synthetic I/O fault")
        armed = write.match(statement) is not None

    event.listen(Engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield failed
    finally:
        event.remove(Engine, "before_cursor_execute", before_cursor_execute)
