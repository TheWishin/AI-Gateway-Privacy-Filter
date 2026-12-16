"""Classifier budget and bounded gate in the data plane (security review dos-limits-02).

Real privacy core, fake classifiers. With ``GATEWAY_CLASSIFIER=ollama`` every request gets one
time budget for all classifier calls and fails closed with 503 once it is used up or the gate
is full; with the default heuristic nothing changes. Synthetic values only.
"""

from __future__ import annotations

import ast
import dataclasses
import inspect as pyinspect
import re
import threading
import time

import pytest
from gateway.application.data import common
from gateway.application.data.common import require_components
from gateway.application.services import Services
from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy.budget import BudgetedClassifier
from gw_privacy.types import (
    ClassificationContext,
    DetectionResult,
    DetectionStatus,
    EntityType,
    Finding,
    Source,
)

from tests.conftest import assert_not_logged
from tests.integration.data_plane.conftest import DataPlane, PlaneFactory
from tests.integration.data_plane.fakes import AHV, CANARY, PERSON_NAME
from tests.unit.inference.conftest import BASE_URL, DIGEST, MODEL, BlockingRuntime

CLEAN = "Bitte fasse das Protokoll der Sitzung zusammen."


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeRuntime:
    """Classifier whose calls cost ``cost`` seconds on ``clock``; gives up at the deadline.
    ``result``: what a call within the deadline returns (default: complete, no finding)."""

    def __init__(self, clock: Clock, cost: float, result: DetectionResult | None = None) -> None:
        self.clock = clock
        self.cost = cost
        self.calls = 0
        self.result = result

    @property
    def label(self) -> str:
        return "ollama:fake"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.calls += 1
        if (
            context.deadline_monotonic is not None
            and self.clock.now + self.cost > context.deadline_monotonic
        ):
            self.clock.now = max(self.clock.now, context.deadline_monotonic)
            return DetectionResult.incomplete("TIMEOUT", detector=self.label)
        self.clock.now += self.cost
        if self.result is not None:
            return self.result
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


def test_long_chat_stops_at_the_request_deadline(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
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
    assert _unavailable_lines(caplog) == [
        ("input_check_unavailable", "TIMEOUT", "DETECTION_INCOMPLETE")
    ]


def test_output_check_is_skipped_when_the_budget_is_used_up(
    make_plane: PlaneFactory, clock: Clock
) -> None:
    runtime = FakeRuntime(clock, cost=5.0)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(f"{CLEAN} {CANARY}")

    # Input check and egress recheck use the whole budget; the provider is called, then the
    # output check fails closed without a classifier call and the answer is withheld.
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "PRIVACY_UNAVAILABLE"
    assert error["details"] == {"provider_dispatched": True, "stage": "output"}
    assert runtime.calls == 2
    assert len(plane.provider.requests) == 1
    assert CANARY not in response.text


def test_output_budget_503_keeps_the_request_trail_and_provider_tokens(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    """Interplay with #42: the 503 of the output check after dispatch, caused by the used-up
    budget, still writes start event, end event and usage row and counts the tokens of the
    provider answer; one log line carries the reason code (review of PR #47, F6)."""
    runtime = FakeRuntime(clock, cost=5.0)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(f"{CLEAN} {CANARY}")

    assert response.status_code == 503
    assert len(plane.audit.starts) == 1
    (end,) = plane.audit.finishes
    assert (end.status, end.error_code, end.provider_dispatched) == (
        "failed",
        "PRIVACY_UNAVAILABLE",
        True,
    )
    assert (end.tokens_in, end.tokens_out) == (12, 7)
    (usage,) = plane.usage.records
    assert (usage["tokens_in"], usage["tokens_out"]) == (12, 7)
    assert _unavailable_lines(caplog) == [
        ("output_check_unavailable", "BUDGET_EXHAUSTED", "DETECTION_INCOMPLETE")
    ]
    assert_not_logged(caplog, CANARY, CLEAN)


def test_egress_recheck_503_logs_budget_exhausted(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    runtime = FakeRuntime(clock, cost=10.0)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(CLEAN)

    # The input call uses the whole budget; the egress recheck blocks without a call.
    assert response.status_code == 503
    assert response.json()["error"]["details"] == {"provider_dispatched": False, "stage": "input"}
    assert runtime.calls == 1
    assert _unavailable_lines(caplog) == [
        ("input_check_unavailable", "BUDGET_EXHAUSTED", "EGRESS_RECHECK")
    ]
    # #42: start event, end event and usage row also for this 503 before dispatch.
    assert len(plane.audit.starts) == len(plane.audit.finishes) == 1
    assert plane.audit.finishes[0].provider_dispatched is False
    assert [(row["tokens_in"], row["tokens_out"]) for row in plane.usage.records] == [(0, 0)]


def test_skipped_texts_log_skipped(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    """A complete result with a span outside the text makes the first text incomplete; the
    budget is stopped, the next text is SKIPPED, and the 503 says so in the log."""
    outside = Finding(entity=EntityType.PERSON, start=0, end=len(CLEAN) + 5, source=Source.MODEL)
    invalid = DetectionResult(
        status=DetectionStatus.COMPLETE, findings=(outside,), detector="ollama:fake"
    )
    runtime = FakeRuntime(clock, cost=1.0, result=invalid)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(CLEAN, "Gerne.", CLEAN)

    assert response.status_code == 503
    assert runtime.calls == 1
    assert _unavailable_lines(caplog) == [
        ("input_check_unavailable", "SKIPPED", "DETECTION_INCOMPLETE")
    ]


def test_full_gate_answers_503_at_once(
    make_plane: PlaneFactory, caplog: pytest.LogCaptureFixture
) -> None:
    runtime = BlockingRuntime()
    settings = OllamaSettings(base_url=BASE_URL, model=MODEL, expected_digest=DIGEST)
    classifier = OllamaClassifier(settings, client=runtime.client())
    plane = make_plane(fake_core=False, detector=classifier)
    _ollama_mode(plane, deadline_s=10.0)
    # One call runs in the runtime, a second waits for the slot: the gate is full.
    context = ClassificationContext(deadline_monotonic=time.monotonic() + 10.0)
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
    assert _unavailable_lines(caplog) == [
        ("input_check_unavailable", "CLASSIFIER_BUSY", "DETECTION_INCOMPLETE")
    ]
    # #42: start event, end event and usage row also for this 503 before dispatch.
    assert len(plane.audit.starts) == len(plane.audit.finishes) == 1
    assert plane.audit.finishes[0].error_code == "PRIVACY_UNAVAILABLE"
    assert len(plane.usage.records) == 1


def test_preview_503_logs_the_reason_code(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    runtime = FakeRuntime(clock, cost=6.0)
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.preview(CLEAN)

    # The input call takes 6 s; the egress recheck would need 6 more and ends at the deadline.
    assert response.status_code == 503
    assert _unavailable_lines(caplog) == [("input_check_unavailable", "TIMEOUT", "EGRESS_RECHECK")]


def test_unknown_reason_codes_are_logged_as_other(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    runtime = FakeRuntime(clock, cost=1.0, result=DetectionResult.incomplete("NEW_CODE_X"))
    plane = make_plane(fake_core=False, detector=runtime)
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(f"{CLEAN} {CANARY}")

    assert response.status_code == 503
    assert _unavailable_lines(caplog) == [
        ("input_check_unavailable", "OTHER", "DETECTION_INCOMPLETE")
    ]
    assert_not_logged(caplog, CANARY)


def test_policy_blocks_log_no_unavailable_line(
    make_plane: PlaneFactory, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    plane = make_plane(fake_core=False, detector=FakeRuntime(clock, cost=1.0))
    _ollama_mode(plane, deadline_s=10.0)

    response = plane.chat(f"Meine AHV-Nummer ist {AHV}.")

    assert response.status_code == 403
    assert _unavailable_lines(caplog) == []


def test_services_without_settings_change_keep_the_heuristic(bare_services: Services) -> None:
    assert bare_services.settings.classifier_deadline_s == 10.0
    assert bare_services.settings.ollama_max_parallel == 1


def test_readiness_does_not_use_the_classifier_gate() -> None:
    """Interplay with #42: with ollama the privacy canary of ``/health/ready`` runs on the rule
    scanner only and the classifier probe is the pin check without text; neither takes a slot
    of the gate. A full gate therefore neither makes readiness 503 nor waits for a slot, and
    readiness never takes a slot from a request (default GATEWAY_OLLAMA_MAX_PARALLEL 1)."""
    from gateway.adapters.detection import build_classifier_probe, build_privacy_canary

    runtime = BlockingRuntime()
    settings = OllamaSettings(base_url=BASE_URL, model=MODEL, expected_digest=DIGEST)
    classifier = OllamaClassifier(settings, client=runtime.client())
    context = ClassificationContext(deadline_monotonic=time.monotonic() + 10.0)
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
    canary = build_privacy_canary(classifier)
    probe = build_classifier_probe(classifier)
    assert canary is not None
    assert probe is not None

    started = time.monotonic()
    ready = (canary(), probe())
    elapsed = time.monotonic() - started

    runtime.release.set()
    for holder in holders:
        holder.join(5.0)
    assert ready == (True, True)
    assert elapsed < 2.0
    assert runtime.chat_calls() == 2


def _contract_codes() -> set[str]:
    """String constants in the first argument of ``_Rejected(...)`` and ``*.incomplete(...)``
    in ``gw_privacy.classifier_contract``, conditional expressions included."""
    from gw_privacy import classifier_contract

    tree = ast.parse(pyinspect.getsource(classifier_contract))
    codes: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
        if name not in {"_Rejected", "incomplete"}:
            continue
        for part in ast.walk(node.args[0]):
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                codes.add(part.value)
    return codes


def test_reason_code_set_covers_every_adapter_code() -> None:
    """Every reason code of the Ollama adapter, of the output contract it applies and of the
    heuristic is logged as itself (review of PR #47 after a42f5c0: contract codes such as
    STATUS_NOT_COMPLETE were logged as OTHER)."""
    from gw_inference import ollama
    from gw_privacy import heuristics

    ollama_source = pyinspect.getsource(ollama)
    codes = set(re.findall(r'(?:_Incomplete|incomplete)\("([A-Z_]+)"', ollama_source))
    codes |= set(re.findall(r'incomplete\("([A-Z_]+)"', pyinspect.getsource(heuristics)))
    contract = _contract_codes()
    assert {
        "STATUS_NOT_COMPLETE",
        "JSON_INVALID",
        "JSON_TRUNCATED",
        "UNRESOLVABLE_SPAN",
    } <= contract
    assert {"VALIDATOR_FAULT"} <= contract
    codes |= contract
    assert {"CLASSIFIER_BUSY", "TIMEOUT", "ADAPTER_FAULT", "HEURISTIC_FAULT"} <= codes
    # Both ways: no produced code is missing, and no listed code is produced by nothing.
    assert codes | {"BUDGET_EXHAUSTED", "SKIPPED"} == common.DETECTION_REASON_CODES


def _unavailable_lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, object, object]]:
    """Event, reason code and block reason of the ``*_check_unavailable`` lines (F6)."""
    return [
        (record.getMessage(), record.__dict__.get("reason"), record.__dict__.get("block_reason"))
        for record in caplog.records
        if record.name == "gateway.data" and record.getMessage().endswith("_check_unavailable")
    ]
