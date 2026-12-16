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
from typing import Final, TypeVar, cast

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from gateway.domain.stores import DEMO_TENANT_ID, Rollback, StoreError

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


#: Low-level failures that ``Db`` maps to a content-free ``StoreError``.
_DRIVER_ERRORS: Final = (SQLAlchemyError, sqlite3.Error, OSError, ValueError, TypeError)

_S = TypeVar("_S")


class _OpenTransaction:
    """The connection of one ``Db.atomic()`` block while that block runs."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn
        self.open = True
        #: A store call raised. SQLite usually undoes only the failed statement, so earlier
        #: writes of that call may still be in the transaction: it must not be committed.
        self.failed = False

    def active(self) -> bool:
        # SQLite rolls a transaction back by itself after some errors (I/O, full disk). Without
        # this check, later statements would run in autocommit mode outside the unit of work.
        raw: object = self.conn.connection.dbapi_connection
        return isinstance(raw, sqlite3.Connection) and raw.in_transaction

    def join(self) -> Connection:
        if not self.open or self.failed or not self.active():
            raise StoreError()
        return self.conn

    @contextmanager
    def call(self) -> Iterator[Connection]:
        """One statement block (``Db.tx()``) inside the unit. If it raises, the unit is marked
        failed: later calls raise ``StoreError`` and ``atomic()`` rolls back instead of
        committing, also when the caller handles the exception and ends the block normally.
        ``_BoundStore`` does the same for the rest of a store method."""
        conn = self.join()
        try:
            yield conn
        except BaseException:
            self.failed = True
            raise


class _BoundStore:
    """A store of one ``Db.atomic()`` block. An exception from any of its methods marks the
    transaction failed, also one raised after the method's statement block (a read-back check,
    the decoding of a row): the method may already have written part of its change."""

    __slots__ = ("_store", "_transaction")

    def __init__(self, store: object, transaction: _OpenTransaction) -> None:
        self._store = store
        self._transaction = transaction

    def __getattr__(self, name: str) -> object:
        if name.startswith("__"):
            raise AttributeError(name)  # protocols such as copy see a plain object
        member = getattr(self._store, name)
        if not callable(member):
            return member
        transaction = self._transaction

        def call(*args: object, **kwargs: object) -> object:
            try:
                return member(*args, **kwargs)
            except BaseException:
                transaction.failed = True
                raise

        return call


class Db:
    """Wraps the engine; maps every low-level failure to a content-free ``StoreError``.

    ``atomic()`` yields a ``Db`` bound to one open write transaction: its ``tx()`` reuses that
    connection and neither begins nor commits, so every store built on it writes into the same
    transaction (INV-35). A failed statement inside ``tx()`` marks the transaction failed, and
    so does any exception from a method of a store wrapped with ``bound()``; a failed
    transaction is rolled back instead of committed.
    """

    def __init__(self, engine: Engine, *, transaction: _OpenTransaction | None = None) -> None:
        self.engine = engine
        self._transaction = transaction

    def bound(self, store: _S) -> _S:
        """``store`` itself outside ``atomic()``. Inside, a proxy that marks the transaction
        failed when any method of ``store`` raises, wherever in the method: a statement fails
        inside ``tx()``, a check or the decoding of a row fails after it."""
        if self._transaction is None:
            return store
        return cast(_S, _BoundStore(store, self._transaction))

    @contextmanager
    def tx(self, *, read_only: bool = False) -> Iterator[Connection]:
        try:
            if self._transaction is not None:
                # Part of a unit of work: ``atomic()`` begins and commits, not this call.
                with self._transaction.call() as conn:
                    yield conn
            else:
                with (
                    self.engine.connect().execution_options(gw_read_only=read_only) as conn,
                    conn.begin(),
                ):
                    yield conn
        except (StoreError, KeyError):
            raise
        except _DRIVER_ERRORS:
            # ``from None``: driver messages may echo bound values.
            raise StoreError() from None

    @contextmanager
    def atomic(self) -> Iterator[Db]:
        """One write transaction (``BEGIN IMMEDIATE``) for several stores (``UnitOfWork``).

        Commits when the block ends normally and rolls back when it raises; the exception of
        the block is passed on unchanged, except ``Rollback``: that block ends without an
        exception. A transaction that cannot be opened, was lost, saw a store call raise or
        cannot be committed raises ``StoreError`` and nothing of the block is stored; so does
        a ``Rollback`` after a store call raised.
        """
        if self._transaction is not None:
            raise StoreError()  # no nesting: the outer block owns the transaction
        try:
            conn = self.engine.connect().execution_options(gw_read_only=False)
        except _DRIVER_ERRORS:
            raise StoreError() from None
        bound = _OpenTransaction(conn)
        try:
            try:
                transaction = conn.begin()
            except _DRIVER_ERRORS:
                raise StoreError() from None
            try:
                yield Db(self.engine, transaction=bound)
                if bound.failed:
                    raise StoreError()  # the block went on after a failed store call
            except BaseException as exc:
                bound.open = False
                with suppress(*_DRIVER_ERRORS):
                    transaction.rollback()
                if not isinstance(exc, Rollback):
                    raise
                if bound.failed:
                    # A block that saw a store call fail cannot report that nothing changed.
                    raise StoreError() from None
                return  # the block changed nothing: rolled back, it ends without an exception
            bound.open = False
            try:
                if not bound.active():
                    raise StoreError()
                transaction.commit()
            except _DRIVER_ERRORS:
                raise StoreError() from None
        finally:
            bound.open = False
            with suppress(*_DRIVER_ERRORS):
                if bound.active():
                    # Still inside the transaction (failed commit or rollback). Returned to the
                    # pool, the connection would keep it and the write lock; closed, it drops it.
                    conn.invalidate()
            with suppress(*_DRIVER_ERRORS):
                conn.close()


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
