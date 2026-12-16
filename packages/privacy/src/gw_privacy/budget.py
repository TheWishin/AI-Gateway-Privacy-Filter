"""Classifier budget of one request (security review dos-limits-02, INV-LAI-10).

One budget in seconds covers every classifier call of one request: input check, egress recheck
and output check (``docs/architecture/lokale-ki-architektur.md`` section 9, "Zeitbudget"). Only
time spent inside classifier calls counts, waiting for the runtime included; the provider call
between input and output check does not. Each call gets the time left as an absolute
``ClassificationContext.deadline_monotonic``, so the adapter caps its HTTP timeouts at it.

After the first incomplete result, once the budget is used up, or after ``stop`` (the pipeline
calls it when the request blocks anyway), no further call reaches the classifier: the result is
``INCOMPLETE``, which every caller turns into BLOCK or 503 (fail closed). ``reason`` keeps the
reason code of the first incomplete result, so the gateway can log why a request ended in 503.
Pure: no I/O, no logging, no clock of its own (the caller passes ``time.monotonic``), no text
kept.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Final

from gw_privacy.ports import LocalClassifier
from gw_privacy.types import ClassificationContext, DetectionResult

#: Reason code once the budget of the request is used up.
BUDGET_EXHAUSTED: Final = "BUDGET_EXHAUSTED"
#: Reason code after ``stop`` or an earlier incomplete result of the same request.
SKIPPED: Final = "SKIPPED"


class BudgetedClassifier:
    """``LocalClassifier`` for exactly one request; never shared between requests."""

    def __init__(
        self,
        inner: LocalClassifier,
        seconds: float,
        *,
        clock: Callable[[], float],
    ) -> None:
        if not seconds > 0:
            raise ValueError("the classifier budget must be positive")
        self._inner = inner
        self._remaining = float(seconds)
        self._clock = clock
        self._stopped = False
        self._reason: str | None = None

    @property
    def label(self) -> str:
        return self._inner.label

    @property
    def remaining(self) -> float:
        """Seconds left for classifier calls of this request."""
        return max(0.0, self._remaining)

    @property
    def reason(self) -> str | None:
        """Reason code of the first incomplete result of this request (a code, never text);
        ``None`` while every result was complete."""
        return self._reason

    def stop(self) -> None:
        """No further classifier call for this request (its outcome is BLOCK already)."""
        self._stopped = True

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        if self._stopped:
            return self._incomplete(SKIPPED)
        if self._remaining <= 0:
            self._stopped = True
            return self._incomplete(BUDGET_EXHAUSTED)
        started = self._clock()
        deadline = started + self._remaining
        if context.deadline_monotonic is not None:
            deadline = min(deadline, context.deadline_monotonic)
        try:
            result = self._inner.classify(text, replace(context, deadline_monotonic=deadline))
        finally:
            self._remaining -= self._clock() - started
        if not result.complete:
            self._stopped = True
            if self._reason is None:
                self._reason = result.reason
        return result

    def _incomplete(self, reason: str) -> DetectionResult:
        if self._reason is None:
            self._reason = reason
        return DetectionResult.incomplete(reason, detector=self.label)
