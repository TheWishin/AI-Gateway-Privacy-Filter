"""Classifier budget of one request (security review dos-limits-02) with the real rule scanner,
policy and overlap resolution, a fake classifier and a fake clock. Only synthetic values."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from gw_privacy.budget import BUDGET_EXHAUSTED, SKIPPED, BudgetedClassifier
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.pipeline import check_output, inspect
from gw_privacy.types import (
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    DetectionResult,
    DetectionStatus,
    Direction,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
)

from .conftest import AHV, make_policy

CLEAN = "Bitte fasse das Protokoll der Sitzung zusammen."
PERSON_TEXT = "Bitte schreibe Anna Muster wegen der Offerte."


@dataclass
class Clock:
    now: float = 0.0

    def __call__(self) -> float:
        return self.now


@dataclass
class FakeRuntime:
    """Fake classifier: every call costs ``cost`` seconds on ``clock`` and, like the Ollama
    adapter, gives up with TIMEOUT at the deadline of its context."""

    clock: Clock
    cost: float = 1.0
    result: DetectionResult = field(
        default_factory=lambda: DetectionResult(status=DetectionStatus.COMPLETE, detector="fake")
    )
    contexts: list[ClassificationContext] = field(default_factory=list)

    @property
    def label(self) -> str:
        return "fake"

    @property
    def calls(self) -> int:
        return len(self.contexts)

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.contexts.append(context)
        if (
            context.deadline_monotonic is not None
            and self.clock.now + self.cost > context.deadline_monotonic
        ):
            self.clock.now = max(self.clock.now, context.deadline_monotonic)
            return DetectionResult.incomplete("TIMEOUT", detector="fake")
        self.clock.now += self.cost
        return self.result


@dataclass
class CountingDetector:
    """Plain detector (no budget) that counts its calls."""

    inner: HeuristicDetector = field(default_factory=HeuristicDetector)
    calls: int = 0

    @property
    def label(self) -> str:
        return self.inner.label

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.calls += 1
        return self.inner.classify(text, context)


@pytest.fixture
def policy() -> PolicySnapshot:
    return make_policy()


def _budgeted(runtime: FakeRuntime, seconds: float) -> BudgetedClassifier:
    return BudgetedClassifier(runtime, seconds, clock=runtime.clock)


def test_one_budget_spans_all_calls_and_caps_each_deadline() -> None:
    runtime = FakeRuntime(Clock(), cost=4.0)
    budget = _budgeted(runtime, 10.0)
    context = ClassificationContext()

    results = [budget.classify(CLEAN, context) for _ in range(4)]

    # Calls 1 and 2 complete (8 s); call 3 gets the 2 s left and times out; call 4 is refused.
    assert [result.complete for result in results] == [True, True, False, False]
    assert results[2].reason == "TIMEOUT"
    assert results[3].reason == SKIPPED
    assert runtime.calls == 3
    assert [ctx.deadline_monotonic for ctx in runtime.contexts] == [10.0, 10.0, 10.0]
    assert runtime.clock.now == 10.0
    assert budget.remaining == 0.0


def test_time_outside_classifier_calls_is_not_counted() -> None:
    runtime = FakeRuntime(Clock(), cost=3.0)
    budget = _budgeted(runtime, 10.0)

    budget.classify(CLEAN, ClassificationContext())
    runtime.clock.now += 100.0  # the provider call between input and output check
    budget.classify(CLEAN, ClassificationContext(direction=Direction.OUTPUT))

    assert [ctx.deadline_monotonic for ctx in runtime.contexts] == [10.0, 110.0]
    assert runtime.contexts[1].direction is Direction.OUTPUT
    assert budget.remaining == pytest.approx(4.0)


def test_used_up_budget_refuses_without_a_call() -> None:
    runtime = FakeRuntime(Clock(), cost=5.0)
    budget = _budgeted(runtime, 5.0)
    assert budget.classify(CLEAN, ClassificationContext()).complete

    result = budget.classify(CLEAN, ClassificationContext())

    assert result.status is DetectionStatus.INCOMPLETE
    assert result.reason == BUDGET_EXHAUSTED
    assert result.detector == "fake"
    assert runtime.calls == 1


def test_an_earlier_context_deadline_wins() -> None:
    runtime = FakeRuntime(Clock(), cost=1.0)
    _budgeted(runtime, 10.0).classify(CLEAN, ClassificationContext(deadline_monotonic=3.0))
    assert runtime.contexts[0].deadline_monotonic == 3.0


@pytest.mark.parametrize("seconds", [0.0, -1.0])
def test_budget_must_be_positive(seconds: float) -> None:
    with pytest.raises(ValueError, match="positive"):
        BudgetedClassifier(HeuristicDetector(), seconds, clock=Clock())


def test_inspect_stops_classifying_when_the_deadline_is_reached(policy: PolicySnapshot) -> None:
    runtime = FakeRuntime(Clock(), cost=4.0)

    result = inspect([CLEAN] * 30, policy, _budgeted(runtime, 10.0))

    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.DETECTION_INCOMPLETE
    # Two complete calls, the third ends at the deadline; no call for the other 27 texts and
    # no egress recheck. Classifier time is the budget, not 30 or 61 calls.
    assert runtime.calls == 3
    assert runtime.clock.now == 10.0


def test_inspect_stops_after_an_incomplete_result(policy: PolicySnapshot) -> None:
    runtime = FakeRuntime(Clock(), result=DetectionResult.incomplete("UNAVAILABLE"))

    result = inspect([CLEAN, CLEAN, f"AHV {AHV}"], policy, _budgeted(runtime, 10.0))

    assert runtime.calls == 1
    # The other texts still get the rule scan: the AHV number in the last one makes it a
    # policy block, exactly as without the budget.
    assert result.block_reason is BlockReason.POLICY
    assert result.category_counts[DataClass.CH_ID] == 1


def test_inspect_stops_after_a_complete_result_with_a_span_outside_the_text(
    policy: PolicySnapshot,
) -> None:
    """Review of PR #47, F4: a COMPLETE result whose finding lies outside the text fails the
    port postcondition (``detector_findings_valid``), so the text counts as incomplete. The
    budget stops on its own only after an INCOMPLETE status; here the pipeline must stop it."""
    outside = Finding(entity=EntityType.PERSON, start=0, end=len(CLEAN) + 5, source=Source.MODEL)
    runtime = FakeRuntime(
        Clock(),
        result=DetectionResult(
            status=DetectionStatus.COMPLETE, findings=(outside,), detector="fake"
        ),
    )
    budget = _budgeted(runtime, 10.0)

    result = inspect([CLEAN, CLEAN, CLEAN], policy, budget)

    assert runtime.calls == 1
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.DETECTION_INCOMPLETE
    assert not result.detection_complete
    assert budget.reason == SKIPPED


def test_budget_keeps_the_reason_of_the_first_incomplete_result() -> None:
    """Review of PR #47, F6: the gateway logs this code for a 503 of the check."""
    runtime = FakeRuntime(Clock(), result=DetectionResult.incomplete("CLASSIFIER_BUSY"))
    budget = _budgeted(runtime, 10.0)
    assert budget.reason is None

    first = budget.classify(CLEAN, ClassificationContext())
    second = budget.classify(CLEAN, ClassificationContext())

    assert (first.reason, second.reason) == ("CLASSIFIER_BUSY", SKIPPED)
    assert budget.reason == "CLASSIFIER_BUSY"
    exhausted = _budgeted(FakeRuntime(Clock(), cost=5.0), 5.0)
    exhausted.classify(CLEAN, ClassificationContext())
    assert exhausted.reason is None
    exhausted.classify(CLEAN, ClassificationContext())
    assert exhausted.reason == BUDGET_EXHAUSTED


def test_inspect_stops_once_the_request_blocks(policy: PolicySnapshot) -> None:
    runtime = FakeRuntime(Clock())

    result = inspect([f"AHV {AHV}", CLEAN, CLEAN, CLEAN], policy, _budgeted(runtime, 10.0))

    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY
    assert runtime.calls == 1


def test_inspect_stops_on_a_blocking_flag_of_the_classifier(policy: PolicySnapshot) -> None:
    flagged = DetectionResult(
        status=DetectionStatus.COMPLETE, flags=frozenset({DataClass.HIGH_RISK}), detector="fake"
    )
    runtime = FakeRuntime(Clock(), result=flagged)

    result = inspect([CLEAN, CLEAN, CLEAN], policy, _budgeted(runtime, 10.0))

    assert result.block_reason is BlockReason.POLICY
    assert runtime.calls == 1


def test_egress_recheck_is_skipped_once_the_budget_is_used_up(policy: PolicySnapshot) -> None:
    runtime = FakeRuntime(Clock(), cost=5.0)

    result = inspect([CLEAN, CLEAN], policy, _budgeted(runtime, 10.0))

    # Both input calls complete and use the whole budget; the recheck blocks without a call.
    assert runtime.calls == 2
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.EGRESS_RECHECK


def test_output_check_is_skipped_once_the_budget_is_used_up(policy: PolicySnapshot) -> None:
    runtime = FakeRuntime(Clock(), cost=5.0)
    budget = _budgeted(runtime, 10.0)
    assert inspect([CLEAN], policy, budget).decision is Action.ALLOW  # input and recheck: 10 s

    result = check_output("Das Protokoll ist kurz.", frozenset(), policy, budget)

    assert runtime.calls == 2
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.DETECTION_INCOMPLETE


def test_within_the_budget_results_are_the_same(policy: PolicySnapshot) -> None:
    texts = [PERSON_TEXT, CLEAN, "Antwort an anna.muster@example.com"]
    plain = inspect(texts, policy, HeuristicDetector())
    budgeted = inspect(texts, policy, BudgetedClassifier(HeuristicDetector(), 10.0, clock=Clock()))
    assert budgeted == plain
    assert plain.decision is Action.PSEUDONYMIZE


def test_heuristic_path_classifies_every_text_as_before(policy: PolicySnapshot) -> None:
    """Without a budget (GATEWAY_CLASSIFIER=heuristic) nothing stops early: every text is
    classified even after a block, and the counts include the findings of all texts."""
    detector = CountingDetector()

    result = inspect([f"AHV {AHV}", PERSON_TEXT, CLEAN], policy, detector)

    assert detector.calls == 3
    assert result.block_reason is BlockReason.POLICY
    assert result.category_counts[DataClass.CH_ID] == 1
    assert result.category_counts[DataClass.PERSON] == 1
