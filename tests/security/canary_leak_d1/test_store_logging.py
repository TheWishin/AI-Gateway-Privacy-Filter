"""Regression test for the finding of the first run (SK-01): with the process at log level
DEBUG, SQLAlchemy logged every result row, including key prefixes and policy terms. The store
keeps the engine logger below that level; this test reads a stored value back at DEBUG."""

from __future__ import annotations

import logging
import secrets
from pathlib import Path

from gateway.adapters.persistence.sqlite._db import open_engine
from sqlalchemy import text

from tests.security.canary_leak_d1.canaries import TEXT_ALPHABET, marker_value
from tests.security.canary_leak_d1.harness import LogCollector, debug_logging


def test_result_rows_stay_out_of_debug_logs(tmp_path: Path) -> None:
    value = marker_value("c01", "".join(secrets.choice(TEXT_ALPHABET) for _ in range(10)))
    collector = LogCollector()
    with debug_logging(collector):
        engine = open_engine(tmp_path / "store.sqlite3")
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE TABLE probe (value TEXT NOT NULL)"))
                connection.execute(text("INSERT INTO probe (value) VALUES (:v)"), {"v": value})
            with engine.connect() as connection:
                stored = connection.execute(text("SELECT value FROM probe")).scalar_one()
        finally:
            engine.dispose()
        logging.getLogger("canary_leak_d1.selftest").debug("collector alive")
    assert stored == value
    data = b"".join(item.data for item in collector.items())
    assert b"collector alive" in data  # the capture itself worked at DEBUG
    assert value.encode() not in data, "SQLAlchemy-Zeilen im DEBUG-Log"
