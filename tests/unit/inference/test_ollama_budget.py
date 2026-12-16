"""Ollama adapter under the request budget (security review dos-limits-02): the deadline of the
request caps every HTTP timeout, and the bounded gate refuses calls at once when it is full.
Scripted runtime only (httpx.MockTransport), no network, no text in results."""

from __future__ import annotations

import threading
import time
from typing import Any

import httpx
import pytest
from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy.types import ClassificationContext, DetectionResult, DetectionStatus

from tests.unit.inference.conftest import BASE_URL, DIGEST, MODEL, BlockingRuntime, FakeOllama

TEXT = "Bitte fasse das Protokoll der Sitzung zusammen."


def _classifier(fake: FakeOllama, **overrides: Any) -> OllamaClassifier:
    settings = OllamaSettings(base_url=BASE_URL, model=MODEL, expected_digest=DIGEST, **overrides)
    return OllamaClassifier(settings, client=fake.client())


def _in(seconds: float) -> ClassificationContext:
    return ClassificationContext(deadline_monotonic=time.monotonic() + seconds)


def _wait_until(condition: Any, seconds: float = 5.0) -> None:
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "condition not reached"
        time.sleep(0.005)


def _start(classifier: OllamaClassifier, context: ClassificationContext) -> tuple[Any, list[Any]]:
    results: list[DetectionResult] = []
    thread = threading.Thread(target=lambda: results.append(classifier.classify(TEXT, context)))
    thread.start()
    return thread, results


def test_request_deadline_caps_every_http_timeout(fake: FakeOllama) -> None:
    result = _classifier(fake, timeout_s=20.0).classify(TEXT, _in(2.0))

    assert result.status is DetectionStatus.COMPLETE
    assert [request.url.path for request in fake.requests] == ["/api/tags", "/api/chat"]
    for request in fake.requests:
        timeouts = request.extensions["timeout"]
        assert 0 < timeouts["read"] <= 2.0
        assert 0 < timeouts["connect"] <= 2.0


def test_own_timeout_applies_when_it_is_shorter(fake: FakeOllama) -> None:
    _classifier(fake, timeout_s=3.0).classify(TEXT, _in(60.0))
    assert all(request.extensions["timeout"]["read"] <= 3.0 for request in fake.requests)


def test_deadline_already_passed_sends_nothing(fake: FakeOllama) -> None:
    result = _classifier(fake).classify(
        TEXT, ClassificationContext(deadline_monotonic=time.monotonic())
    )

    assert result.status is DetectionStatus.INCOMPLETE
    assert result.reason == "TIMEOUT"
    assert fake.requests == []


def test_full_gate_refuses_at_once() -> None:
    runtime = BlockingRuntime()
    classifier = _classifier(runtime, max_parallel=1)
    first, first_results = _start(classifier, _in(10.0))
    assert runtime.chat_started.wait(5.0)
    second, second_results = _start(classifier, _in(10.0))
    # The second call waits for the slot; with it the gate is full (one running, one waiting).
    _wait_until(lambda: classifier._gate._admitted._value == 0)  # type: ignore[attr-defined]

    started = time.monotonic()
    refused = classifier.classify(TEXT, _in(10.0))
    elapsed = time.monotonic() - started

    assert refused.status is DetectionStatus.INCOMPLETE
    assert refused.reason == "CLASSIFIER_BUSY"
    assert elapsed < 0.5
    assert runtime.chat_calls() == 1
    runtime.release.set()
    first.join(5.0)
    second.join(5.0)
    assert [result.status for result in first_results + second_results] == [
        DetectionStatus.COMPLETE,
        DetectionStatus.COMPLETE,
    ]
    assert runtime.chat_calls() == 2


def test_waiting_call_gives_up_at_its_deadline() -> None:
    runtime = BlockingRuntime()
    classifier = _classifier(runtime, max_parallel=1)
    first, _ = _start(classifier, _in(10.0))
    assert runtime.chat_started.wait(5.0)

    started = time.monotonic()
    waited = classifier.classify(TEXT, _in(0.3))
    elapsed = time.monotonic() - started

    assert waited.status is DetectionStatus.INCOMPLETE
    assert waited.reason == "TIMEOUT"
    assert 0.25 <= elapsed < 2.0
    assert runtime.chat_calls() == 1
    runtime.release.set()
    first.join(5.0)


def test_failed_calls_free_their_slot(fake: FakeOllama) -> None:
    classifier = _classifier(fake, max_parallel=1)
    fake.fail = httpx.ConnectError
    assert classifier.classify(TEXT, _in(5.0)).reason == "UNAVAILABLE"
    fake.fail = None
    results = [classifier.classify(TEXT, _in(5.0)) for _ in range(3)]
    assert all(result.status is DetectionStatus.COMPLETE for result in results)


def test_max_parallel_must_be_positive(fake: FakeOllama) -> None:
    with pytest.raises(ValueError, match="positiv"):
        _classifier(fake, max_parallel=0)
