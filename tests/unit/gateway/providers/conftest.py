"""Fixtures for provider adapter unit tests (D1-07). Synthetic values only, no network."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import httpx
import pytest
from gateway.adapters.secrets import InMemoryProviderSecrets

from tests.unit.gateway.providers.support import Recorder, synthetic_key

Handler = Callable[[httpx.Request], httpx.Response]
MockFactory = Callable[[Handler], httpx.Client]


@pytest.fixture
def secrets() -> InMemoryProviderSecrets:
    store = InMemoryProviderSecrets()
    store.set("openai", synthetic_key("openai"))
    store.set("anthropic", synthetic_key("anthropic"))
    return store


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def mock_client(recorder: Recorder) -> Iterator[MockFactory]:
    """Builds an ``httpx.Client`` whose transport records each request and calls ``handler``."""
    clients: list[httpx.Client] = []

    def factory(handler: Handler) -> httpx.Client:
        def wrapped(request: httpx.Request) -> httpx.Response:
            request.read()
            recorder.requests.append(request)
            return handler(request)

        client = httpx.Client(transport=httpx.MockTransport(wrapped))
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.close()
