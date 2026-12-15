"""Name heuristic detector (ticket D1-06, owner: team C). Frozen signature (D1-02).

Pure, no network. Default detector when no local model is configured.
"""

from __future__ import annotations

from gw_privacy.types import ClassificationContext, DetectionResult


class HeuristicDetector:
    """Recognizes names after a salutation or title, or after a built-in synthetic first name.

    Returns findings with ``source=HEURISTIC``, ``certainty=HEURISTIC``, entity ``PERSON``.
    Never returns flags (health and other high-risk topics need the local model).
    """

    @property
    def label(self) -> str:
        return "heuristic"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        raise NotImplementedError("D1-06")
