"""Classifier budget and bounded gate in the data plane (security review dos-limits-02).

Real privacy core, fake classifiers. With ``GATEWAY_CLASSIFIER=ollama`` every request gets one
time budget for all classifier calls and fails closed with 503 once it is used up or the gate
is full; with the default heuristic nothing changes. Synthetic values only.
"""

from __future__ import annotations

import dataclasses
import threading
import time

import pytest
from gateway.application.data import common
from gateway.application.data.common import require_components
from gateway.application.services import Services
from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy.budget import BudgetedClassifier
from gw_privacy.types import ClassificationContext, DetectionResult, DetectionStatus

from tests.integration.data_plane.conftest import DataPlane, PlaneFactory
from tests.integration.data_plane.fakes import AHV, PERSON_NAME
from tests.unit.inference.conftest import BASE_URL, DIGEST, MODEL, BlockingRuntime

CLEAN = "Bitte fasse das Protokoll der Sitzung zusammen."


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeRuntime:
    """Classifier whose calls cost ``cost`` seconds on ``clock``; gives up at the deadline."""

    def __init__(self, clock: Clock, cost: float) -> None:
        self.clock = clock
        self.cost = cost
        self.calls = 0

    @property
    def label(self) -> str:
        return "ollama:fake"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.calls += 1
        if context.deadline is not None and self.clock.now + self.cost > context.deadline:
            self.clock.now = max(self.clock.now, context.deadline)
            return DetectionResult.incomplete("TIMEOUT", detector=self.label)
        self.clock.now += self.cost
        return DetectionResult(status=DetectionStatus.COMPLETE, detector=self.label)


class CountingDetector:
    def __init__(self, inner: object) -> None:
        self.inner = inner
        self.calls = 0

    @property
    def label(self) -> str:
        return "heuristic"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.calls += 1
        result: DetectionResult = self.inner.classify(text, context)  # type: ignore[attr-defined]
        return result


def _ollama_mode(plane: DataPlane, deadline_s: float = 10.0) -> None:
    plane.services.settings = dataclasses.replace(
        plane.services.settings,
        classifier="ollama",
        ollama_model=MODEL,
        ollama_digest=DIGEST,
        classifier_deadline_s=deadline_s,
    )


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """The per-request budget reads this clock instead of ``time.monotonic``."""
    fake = Clock()

    def budgeted(inner: object, seconds: float, *, clock: object) -> BudgetedClassifier:
        return BudgetedClassifier(inner, seconds, clock=fake)  # type: ignore[arg-type]

    monkeypatch.setattr(common, "BudgetedClassifier", budgeted)
    return fake


def test_heuristic_detector_is_used_as_it_is(plane: DataPlane) -> None:
    assert plane.services.settings.classifier == "heuristic"
    assert require_components(plane.services).detector is plane.detector


def test_ollama_detector_gets_a_budget_per_request(plane: DataPlane) -> None:
    _ollama_mode(plane, deadline_s=7.5)
    first = require_components(plane.services).detector
    second = require_components(plane.services).detector
    assert isinstance(first, BudgetedClassifier)
    assert first is not second
    assert first.remaining == 7.5
    assert first.label == plane.detector.label


def test_heuristic_chat_classifies_every_message_as_before(make_plane: PlaneFactory) -> None:
    from gw_privacy.heuristics import HeuristicDetector

    detector = CountingDetector(HeuristicDetector())
    plane = make_plane(fake_core=False, detector=detector)

    response = plane.chat(f"Meine AHV-Nummer ist {AHV}.", "Gerne.", f"Gruss an {PERSON_NAME}.")

    assert response.status_code == 403
    counts = response.json()["error"]["details"]["category_counts"]
    # The name in the last message is still found: no early stop without the budget.
    assert counts == {"CH_ID": 1, "PERSON": 1}
    assert detector.calls == 3
    assert plane.provider.requests == []


def test_long_chat_stops_at_the_request_deadline(make_plane: PlaneFactory, clock: Clock) -> None:
    runtime = FakeRuntime(clock, cost=4.0)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(*[CLEAN] * 30)

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "PRIVACY_UNAVAILABLE"
    assert error["details"] == {"provider_dispatched": False, "stage": "input"}
    # Before: 30 input calls plus 30 egress rechecks plus one output check (61 calls).
    assert runtime.calls == 3
    assert clock.now == 10.0
    assert plane.provider.requests == []


def test_output_check_is_skipped_when_the_budget_is_used_up(
    make_plane: PlaneFactory, clock: Clock
) -> None:
    runtime = FakeRuntime(clock, cost=5.0)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(CLEAN)

    # Input check and egress recheck use the whole budget; the provider is called, then the
    # output check fails closed without a classifier call and the answer is withheld.
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "PRIVACY_UNAVAILABLE"
    assert error["details"] == {"provider_dispatched": True, "stage": "output"}
    assert runtime.calls == 2
    assert len(plane.provider.requests) == 1


def test_full_gate_answers_503_at_once(make_plane: PlaneFactory) -> None:
    runtime = BlockingRuntime()
    settings = OllamaSettings(base_url=BASE_URL, model=MODEL, expected_digest=DIGEST)
    classifier = OllamaClassifier(settings, client=runtime.client())
    plane = make_plane(fake_core=False, detector=classifier)
    _ollama_mode(plane, deadline_s=10.0)
    # One call runs in the runtime, a second waits for the slot: the gate is full.
    context = ClassificationContext(deadline=time.monotonic() + 10.0)
    holders = [
        threading.Thread(target=classifier.classify, args=(CLEAN, context)) for _ in range(2)
    ]
    holders[0].start()
    assert runtime.chat_started.wait(5.0)
    holders[1].start()
    end = time.monotonic() + 5.0
    while classifier._gate._admitted._value:  # type: ignore[attr-defined]
        assert time.monotonic() < end
        time.sleep(0.005)

    started = time.monotonic()
    response = plane.chat(CLEAN)
    elapsed = time.monotonic() - started

    runtime.release.set()
    for holder in holders:
        holder.join(5.0)
    assert response.status_code == 503
    assert response.json()["error"]["details"] == {"provider_dispatched": False, "stage": "input"}
    assert elapsed < 2.0
    assert runtime.chat_calls() == 2
    assert plane.provider.requests == []


def test_services_without_settings_change_keep_the_heuristic(bare_services: Services) -> None:
    assert bare_services.settings.classifier_deadline_s == 10.0
    assert bare_services.settings.ollama_max_parallel == 1
