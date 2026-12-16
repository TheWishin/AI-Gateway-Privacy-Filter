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
#: Host name of Starlette's ``TestClient``. Allowed in test settings only; the production
#: default serves loopback names only (``gateway.platform.hosts.LOOPBACK_HOSTS``).
TEST_HOST = "testserver"
TEST_ORIGIN = f"http://{TEST_HOST}"
TEST_ENV = {
    "GATEWAY_ADMIN_PASSWORD": "test-only-password-0001",
    "GATEWAY_KEY_PEPPER": "test-only-pepper-000000000000000000000001",
    "GATEWAY_ALLOWED_HOSTS": TEST_HOST,
}
#: What a current browser sends with a same-origin ``fetch`` of the console (CS-05).
SAME_ORIGIN_HEADERS = {"Sec-Fetch-Site": "same-origin", "Origin": TEST_ORIGIN}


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


def assert_not_logged(caplog: pytest.LogCaptureFixture, *secrets: str) -> None:
    """No value of ``secrets`` in any attribute of any captured log record. ``caplog.text`` holds
    the formatted message only and leaves out the ``extra=`` fields, so every attribute of the
    record is checked. A finding names the position in ``secrets``, never the value."""
    assert caplog.records, "no log record captured"
    assert all(len(secret) >= 8 for secret in secrets), "value too short to search for"
    for record in caplog.records:
        attributes = vars(record)
        dump = "\n".join([record.getMessage(), repr(attributes), *map(str, attributes.values())])
        leaked = [index for index, secret in enumerate(secrets) if secret in dump]
        assert not leaked, f"secrets {leaked} in a log record of {record.name}"
