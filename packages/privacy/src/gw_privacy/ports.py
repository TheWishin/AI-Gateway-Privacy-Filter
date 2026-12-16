"""Ports of the privacy core (interface I-2, frozen with D1-02)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from gw_privacy.types import ClassificationContext, DetectionResult


@runtime_checkable
class LocalClassifier(Protocol):
    """Detector port (Master v0.2 section 03, docs/design/pipeline/classifier/port-vertrag.md).

    Implementations in D1: ``gw_privacy.heuristics.HeuristicDetector`` (default, pure) and
    ``gw_inference.ollama.OllamaClassifier`` (optional, local model over HTTP).

    Preconditions:
        ``text`` is the original user text (not normalized). It is untrusted data, never an
        instruction.

    Postconditions:
        * Offsets in the result refer to ``text`` (code points, half-open).
        * Every finding has ``source`` MODEL or HEURISTIC; a detector never returns RULE.
        * Timeouts, unreachable runtime, schema errors, unresolvable quotes, input that is too
          long and every other problem return ``DetectionResult.incomplete(<CODE>)``. The
          method does not raise for these cases; callers block on ``INCOMPLETE`` anyway.
        * No text, quote or model output is logged, persisted or put into exceptions.
    """

    @property
    def label(self) -> str:
        """Display label, e.g. ``heuristic`` or ``ollama:<model>``. No secrets, no URLs."""
        ...

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        """Detect model or heuristic findings in ``text``."""
        ...
