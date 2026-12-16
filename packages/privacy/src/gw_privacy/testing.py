"""Test doubles for the detector port. Used by tests of D1-05 and D1-08; never wired in the app."""

from __future__ import annotations

from collections.abc import Callable

from gw_privacy.types import ClassificationContext, DetectionResult, DetectionStatus


class StaticDetector:
    """Returns the same result for every call (default: complete, nothing found)."""

    def __init__(self, result: DetectionResult | None = None, *, label: str = "static") -> None:
        self._result = result or DetectionResult(status=DetectionStatus.COMPLETE, detector=label)
        self._label = label
        self.calls = 0

    @property
    def label(self) -> str:
        return self._label

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.calls += 1
        return self._result


class ScriptedDetector:
    """Computes the result from the text with a test-provided function."""

    def __init__(
        self,
        script: Callable[[str, ClassificationContext], DetectionResult],
        *,
        label: str = "scripted",
    ) -> None:
        self._script = script
        self._label = label

    @property
    def label(self) -> str:
        return self._label

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        return self._script(text, context)


class FailingDetector:
    """Raises on every call, to prove that callers fail closed."""

    def __init__(self, error: Exception | None = None) -> None:
        self._error = error or RuntimeError("detector failure")

    @property
    def label(self) -> str:
        return "failing"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        raise self._error
