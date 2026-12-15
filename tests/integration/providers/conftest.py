"""Fixtures for adapter tests against the in-process fake provider (D1-07).

The fake provider runs in-process via ``TestClient`` (an ``httpx.Client``) injected into the
adapters; no socket is opened and no real provider is ever called. Synthetic values only.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fake_provider.app import create_app
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets

from tests.unit.gateway.providers.support import synthetic_key

#: Short enough to keep the timeout scenario fast, long enough for the ordinary scenarios.
FAKE_TIMEOUT_DELAY_S = 0.3


@pytest.fixture
def fake_app() -> FastAPI:
    app = create_app()
    app.state.timeout_delay_s = FAKE_TIMEOUT_DELAY_S
    return app


@pytest.fixture
def openai_http(fake_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(fake_app, base_url="https://api.openai.com") as client:
        yield client


@pytest.fixture
def anthropic_http(fake_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(fake_app, base_url="https://api.anthropic.com") as client:
        yield client


@pytest.fixture
def secrets() -> InMemoryProviderSecrets:
    store = InMemoryProviderSecrets()
    store.set("openai", synthetic_key("openai"))
    store.set("anthropic", synthetic_key("anthropic"))
    return store
