"""Fixtures for the SQLite store tests (databases live under ``tmp_path``)."""

from __future__ import annotations

from pathlib import Path

import pytest
from gateway.adapters.persistence.sqlite import build_stores
from gateway.domain.stores import Stores
from gateway.platform.config import Settings, load_settings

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
