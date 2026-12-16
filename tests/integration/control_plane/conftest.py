"""Fixtures for control plane tests (D1-10). In-memory fakes only; synthetic values."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from typing import Annotated, Any

import gw_privacy.policy
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.api.deps import data_plane_principal
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.domain.auth import Principal
from gateway.platform.config import Settings
from gw_privacy.policy import PolicyError
from gw_privacy.types import Action, EntityType, PolicySnapshot
from httpx import Response

from tests.conftest import SAME_ORIGIN_HEADERS, TEST_ENV
from tests.integration.control_plane.fakes import FakeClock, FakeStores

PASSWORD = TEST_ENV["GATEWAY_ADMIN_PASSWORD"]
START = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
_MINIMUM = {"SECRET", "CH_AHV", "HIGH_RISK"}


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(START)


@pytest.fixture
def fake_stores(clock: FakeClock) -> FakeStores:
    return FakeStores.build(clock, pepper=b"test-only-pepper-for-fakes-000001")


@pytest.fixture
def services(settings: Settings, fake_stores: FakeStores, clock: FakeClock) -> Services:
    return Services(
        settings=settings,
        secrets=InMemoryProviderSecrets(),
        stores=fake_stores.container(),
        clock=clock,
    )


def _probe(principal: Annotated[Principal, Depends(data_plane_principal)]) -> dict[str, object]:
    return {"kind": principal.kind, "actor_ref": principal.actor_ref, "key_id": principal.key_id}


def build_app(settings: Settings, services: Services) -> FastAPI:
    """Gateway app plus a probe route that uses ``data_plane_principal`` (D1-08 is separate)."""
    app = create_app(settings, services=services)
    app.add_api_route("/__probe__", _probe, methods=["GET", "POST"])
    return app


@pytest.fixture
def client(settings: Settings, services: Services) -> Iterator[TestClient]:
    with TestClient(build_app(settings, services), raise_server_exceptions=False) as test_client:
        yield test_client


def login(client: TestClient, password: str = PASSWORD) -> Response:
    return client.post("/api/v1/auth/login", json={"password": password})


class AdminClient:
    """Logged-in test client that sends the CSRF token on every non-GET request, together with
    the Fetch Metadata and ``Origin`` of a same-origin browser request (CS-05)."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        response = login(client)
        assert response.status_code == 200
        self.csrf = str(response.json()["csrf_token"])

    def get(self, path: str, **kwargs: Any) -> Response:
        return self.client.get(path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Response:
        headers = {**SAME_ORIGIN_HEADERS, "X-CSRF-Token": self.csrf, **kwargs.pop("headers", {})}
        return self.client.post(path, headers=headers, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Response:
        headers = {**SAME_ORIGIN_HEADERS, "X-CSRF-Token": self.csrf, **kwargs.pop("headers", {})}
        return self.client.delete(path, headers=headers, **kwargs)


@pytest.fixture
def admin(client: TestClient) -> AdminClient:
    return AdminClient(client)


def fake_parse_policy(
    document: Mapping[str, object], *, policy_id: str, version: int
) -> PolicySnapshot:
    """Stand-in for the D1-04 engine: platform minimum only (SECRET, CH_AHV, HIGH_RISK)."""
    rules = document["rules"]
    assert isinstance(rules, list)
    actions: dict[EntityType, Action] = {}
    for index, rule in enumerate(rules):
        if rule["entity"] in _MINIMUM and rule["action"] != "block":
            raise PolicyError("PLATFORM_MINIMUM_VIOLATION", f"/rules/{index}/action")
        actions[EntityType(rule["entity"])] = Action(str(rule["action"]).upper())
    return PolicySnapshot(policy_id=policy_id, version=version, entity_actions=actions)


@pytest.fixture
def policy_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gw_privacy.policy, "parse_policy", fake_parse_policy)
