"""Fixtures of the data plane tests (D1-08): app with fake stores, recording provider registry,
fake privacy core and an overridden ``data_plane_principal``. Synthetic values only."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.api.deps import data_plane_principal
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.domain.auth import Principal
from gateway.domain.providers import ModelRoute
from gateway.domain.stores import Stores
from gateway.platform.config import Settings
from gw_privacy import pipeline
from gw_privacy import policy as policy_engine
from gw_privacy.ports import LocalClassifier
from gw_privacy.testing import StaticDetector

from tests.integration.data_plane.fakes import (
    CANARIES,
    FIXED_NOW,
    FakeAuditStore,
    FakeCore,
    FakePolicyStore,
    FakeRegistry,
    FakeUsageStore,
    RecordingProvider,
    UnusedStore,
    demo_route,
)

API_PRINCIPAL = Principal(kind="api_key", actor_ref="act_client0001", key_id="key-0001")
SESSION_PRINCIPAL = Principal(kind="session", actor_ref="act_demoadmin01")


@dataclass
class DataPlane:
    client: TestClient
    app: FastAPI
    services: Services
    provider: RecordingProvider
    registry: FakeRegistry
    policies: FakePolicyStore
    audit: FakeAuditStore
    usage: FakeUsageStore
    core: FakeCore
    detector: LocalClassifier

    def chat(self, *messages: str, **fields: object) -> httpx.Response:
        """POST a chat request; roles alternate and the last message is ``user``."""
        count = len(messages)
        body_messages = [
            {"role": "user" if (count - 1 - index) % 2 == 0 else "assistant", "content": text}
            for index, text in enumerate(messages)
        ]
        body: dict[str, object] = {"model": "demo", "messages": body_messages}
        body.update(fields)
        return self.client.post("/v1/chat/completions", json=body)

    def preview(self, text: str, model: str = "demo") -> httpx.Response:
        return self.client.post("/api/v1/privacy/preview", json={"model": model, "text": text})


PlaneFactory = Callable[..., DataPlane]


@pytest.fixture(autouse=True)
def no_raw_text_in_logs(caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """Every data plane test: no synthetic value ends up in any log record (INV-14)."""
    caplog.set_level(logging.DEBUG)
    yield
    for record in [*caplog.get_records("setup"), *caplog.get_records("call")]:
        dump = record.getMessage() + repr(record.__dict__)
        leaked = [index for index, canary in enumerate(CANARIES) if canary in dump]
        assert not leaked, f"raw text in log record of {record.name}"


def data_log_events(caplog: pytest.LogCaptureFixture) -> list[tuple[str, object]]:
    """Event name and reason code of every data plane log line (``gateway.data``) of the
    running test."""
    return [
        (record.getMessage(), record.__dict__.get("reason"))
        for record in caplog.records
        if record.name == "gateway.data"
    ]


@pytest.fixture
def make_plane(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[PlaneFactory]:
    clients: list[TestClient] = []

    def factory(
        *,
        fake_core: bool = True,
        principal: Principal | None = API_PRINCIPAL,
        detector: LocalClassifier | None = None,
        with_stores: bool = True,
        with_providers: bool = True,
        with_detector: bool = True,
        routes: list[ModelRoute] | None = None,
    ) -> DataPlane:
        core = FakeCore()
        if fake_core:
            monkeypatch.setattr(pipeline, "inspect", core.inspect)
            monkeypatch.setattr(pipeline, "check_output", core.check_output)
            monkeypatch.setattr(policy_engine, "parse_policy", core.parse_policy)
        provider = RecordingProvider()
        registry = FakeRegistry(provider, routes if routes is not None else [demo_route()])
        policies, audit, usage = FakePolicyStore(), FakeAuditStore(), FakeUsageStore()
        stores = Stores(
            policies=policies,
            audit=audit,
            api_keys=UnusedStore(),
            provider_configs=UnusedStore(),
            usage=usage,
            unit_of_work=UnusedStore(),
        )
        used_detector = detector or StaticDetector(label="heuristic")
        services = Services(
            settings=settings,
            secrets=InMemoryProviderSecrets(),
            stores=stores if with_stores else None,
            providers=registry if with_providers else None,
            detector=used_detector if with_detector else None,
            clock=lambda: FIXED_NOW,
        )
        app = create_app(settings, services=services)
        if principal is not None:
            app.dependency_overrides[data_plane_principal] = lambda: principal
        client = TestClient(app)
        clients.append(client)
        return DataPlane(
            client=client,
            app=app,
            services=services,
            provider=provider,
            registry=registry,
            policies=policies,
            audit=audit,
            usage=usage,
            core=core,
            detector=used_detector,
        )

    yield factory
    for client in clients:
        client.close()


@pytest.fixture
def plane(make_plane: PlaneFactory) -> DataPlane:
    return make_plane()
