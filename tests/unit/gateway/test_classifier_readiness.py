"""Classifier readiness (egress-providers-01, ADR-003 item 4): pin check at start and in
``/health/ready`` with GATEWAY_CLASSIFIER=ollama, cached for a short time, no text in logs."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from gateway.adapters.detection import build_classifier_probe
from gateway.application.readiness import CachedProbe
from gateway.bootstrap import build_services, create_app
from gateway.platform.config import Settings, load_settings
from gw_inference.ollama import OllamaClassifier
from gw_privacy.heuristics import HeuristicDetector

from tests.conftest import TEST_ENV

MODEL = "classifier-test:1"
DIGEST = "ab" * 32


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _ollama_settings(tmp_path: Path) -> Settings:
    return load_settings(
        dict(
            TEST_ENV,
            GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"),
            GATEWAY_CLASSIFIER="ollama",
            GATEWAY_OLLAMA_MODEL=MODEL,
            GATEWAY_OLLAMA_DIGEST=DIGEST,
        )
    )


def test_probe_answer_is_cached_for_a_short_time() -> None:
    answers = [True, False]
    calls: list[int] = []
    clock = _Clock()

    def probe() -> bool:
        calls.append(1)
        return answers[len(calls) - 1]

    cached = CachedProbe(probe, name="classifier", ttl_s=10.0, clock=clock)
    assert cached() is True
    clock.now += 9.0
    assert cached() is True
    assert len(calls) == 1
    clock.now += 2.0
    assert cached() is False
    assert len(calls) == 2


def test_failing_probe_means_not_ready_and_logs_no_detail(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def probe() -> bool:
        raise RuntimeError("Anna Muster")

    caplog.set_level(logging.DEBUG)
    assert CachedProbe(probe, name="classifier")() is False
    assert [r.getMessage() for r in caplog.records] == ["component_not_ready"]
    assert all("Anna" not in repr(r.__dict__) for r in caplog.records)


def test_parallel_callers_do_not_pile_up_behind_a_running_probe() -> None:
    entered, release = threading.Event(), threading.Event()

    def slow() -> bool:
        entered.set()
        release.wait(5)
        return True

    cached = CachedProbe(slow, name="classifier")
    worker = threading.Thread(target=cached)
    worker.start()
    assert entered.wait(5)
    assert cached() is False  # last known answer, no second probe
    release.set()
    worker.join(5)
    assert cached() is True


def test_probe_only_for_the_ollama_classifier(tmp_path: Path) -> None:
    assert build_classifier_probe(HeuristicDetector()) is None
    assert build_classifier_probe(None) is None


def test_start_runs_the_pin_check_and_ready_follows_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    state = {"ready": False}

    def check_ready(self: OllamaClassifier) -> bool:
        calls.append(1)
        return state["ready"]

    monkeypatch.setattr(OllamaClassifier, "check_ready", check_ready)
    services = build_services(_ollama_settings(tmp_path))
    assert calls == [1]  # start check
    assert services.classifier_ready is not None
    app = create_app(services.settings, services=services)
    with TestClient(app) as client:
        assert client.get("/health/ready").status_code == 503
        assert client.get("/health/ready").json() == {"status": "unavailable"}
        assert len(calls) == 1  # cached
        state["ready"] = True
        monkeypatch.setattr(services.classifier_ready, "_checked_at", None)  # expire the cache
        response = client.get("/health/ready")
        assert (response.status_code, response.json()) == (200, {"status": "ok"})
    assert len(calls) == 2


def test_heuristic_ready_needs_no_probe(settings: Settings) -> None:
    services = build_services(settings)
    assert services.classifier_ready is None
    with TestClient(create_app(settings, services=services)) as client:
        assert client.get("/health/ready").status_code == 200
