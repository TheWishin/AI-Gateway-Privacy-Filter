"""Engine, transactions, validation helpers and time encoding for the SQLite store."""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from gateway.domain.stores import DEMO_TENANT_ID, StoreError

TENANT: Final = DEMO_TENANT_ID
BUSY_TIMEOUT_MS: Final = 5000
MAX_LIMIT: Final = 500

# Identifier-like metadata only. Anything else (spaces, quotes, free text) is refused, so a
# caller bug can never turn a metadata column into a text sink.
_SAFE_TEXT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")
_TS = "%Y-%m-%dT%H:%M:%S.%fZ"


def _quiet_engine_logger() -> None:
    # SQLAlchemy logs statements at INFO and every result row at DEBUG; rows carry stored values
    # (key prefixes, policy terms). Keep the library below the level that emits them, also when
    # the process runs with log level DEBUG (canary suite, SK-01).
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def open_engine(path: Path) -> Engine:
    """File database with WAL, foreign keys and a busy timeout on every connection."""
    _quiet_engine_logger()
    try:
        parent = path.parent
        if not parent.exists():
            parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            with suppress(OSError):
                os.chmod(parent, 0o700)
        fresh = not path.exists()
        engine = create_engine(
            URL.create("sqlite+pysqlite", database=str(path)),
            connect_args={"check_same_thread": False, "timeout": BUSY_TIMEOUT_MS / 1000},
            hide_parameters=True,
        )
    except (OSError, SQLAlchemyError):
        raise StoreError() from None

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi: sqlite3.Connection, _record: object) -> None:
        dbapi.isolation_level = None  # explicit transactions below
        cur = dbapi.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.execute("PRAGMA trusted_schema = OFF")
        cur.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        cur.execute("PRAGMA synchronous = FULL")
        cur.execute("PRAGMA journal_mode = WAL")
        cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn: Connection) -> None:
        # Writes: one short IMMEDIATE transaction (serialises writers cleanly).
        # Read-only operations use a deferred BEGIN and never take the write lock.
        if conn.get_execution_options().get("gw_read_only", False):
            conn.exec_driver_sql("BEGIN")
        else:
            conn.exec_driver_sql("BEGIN IMMEDIATE")

    if fresh:
        try:
            with engine.connect():
                pass
            os.chmod(path, 0o600)
        except (OSError, SQLAlchemyError):
            pass
    return engine


class Db:
    """Wraps the engine; maps every low-level failure to a content-free ``StoreError``."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def tx(self, *, read_only: bool = False) -> Iterator[Connection]:
        try:
            with (
                self.engine.connect().execution_options(gw_read_only=read_only) as conn,
                conn.begin(),
            ):
                yield conn
        except (StoreError, KeyError):
            raise
        except (SQLAlchemyError, sqlite3.Error, OSError, ValueError, TypeError):
            # ``from None``: driver messages may echo bound values.
            raise StoreError() from None


def invalid() -> StoreError:
    return StoreError("STORE_INVALID_INPUT")


def safe_text(value: str | None, *, optional: bool = False) -> str | None:
    if value is None:
        if optional:
            return None
        raise invalid()
    if not isinstance(value, str) or _SAFE_TEXT.fullmatch(value) is None:
        raise invalid()
    return value


def req_text(value: str) -> str:
    if not isinstance(value, str) or _SAFE_TEXT.fullmatch(value) is None:
        raise invalid()
    return value


def counts_json(counts: Mapping[str, int]) -> str:
    clean: dict[str, int] = {}
    for key, num in counts.items():
        if safe_text(key) is None or isinstance(num, bool) or not isinstance(num, int) or num < 0:
            raise invalid()
        clean[key] = num
    return json.dumps(clean, sort_keys=True, separators=(",", ":"))


def counts_load(raw: str) -> dict[str, int]:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise StoreError()
    return {str(k): int(v) for k, v in data.items()}


def non_negative(value: int | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise invalid()
    return value


def enc(dt: datetime) -> str:
    """UTC, fixed width: lexicographic order equals chronological order."""
    if dt.tzinfo is None:
        raise invalid()
    return dt.astimezone(UTC).strftime(_TS)


def dec(text: str) -> datetime:
    return datetime.strptime(text, _TS).replace(tzinfo=UTC)


def dec_opt(text: str | None) -> datetime | None:
    return None if text is None else dec(text)


def enc_day(day: date) -> str:
    # datetime is a date subclass; a usage day must be a plain date.
    if not isinstance(day, date) or isinstance(day, datetime):
        raise invalid()
    return day.isoformat()


def now() -> datetime:
    return datetime.now(UTC)


def clamp_limit(limit: int) -> int:
    return max(1, min(int(limit), MAX_LIMIT))
