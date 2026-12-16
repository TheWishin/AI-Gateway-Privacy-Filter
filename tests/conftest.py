"""Shared fixtures for gateway tests. Only synthetic values."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.platform.config import Settings, load_settings

REPO_ROOT = Path(__file__).resolve().parents[1]
TEST_ENV = {
    "GATEWAY_ADMIN_PASSWORD": "test-only-password-0001",
    "GATEWAY_KEY_PEPPER": "test-only-pepper-000000000000000000000001",
}


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    env = dict(TEST_ENV, GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"))
    return load_settings(env)


@pytest.fixture
def bare_services(settings: Settings) -> Services:
    """Services without stores, providers or detector (all fail closed)."""
    return Services(settings=settings, secrets=InMemoryProviderSecrets())


@pytest.fixture
def bare_client(settings: Settings, bare_services: Services) -> Iterator[TestClient]:
    app = create_app(settings, services=bare_services)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
