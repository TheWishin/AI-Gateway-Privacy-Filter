"""Detector selection (ticket D1-06, owner: team C). Frozen factory signature (D1-02)."""

from __future__ import annotations

from gw_privacy.ports import LocalClassifier

from gateway.platform.config import Settings


def build_detector(settings: Settings) -> LocalClassifier:
    """``heuristic`` -> ``HeuristicDetector``; ``ollama`` -> ``OllamaClassifier`` with the pinned
    model. Never falls back silently from ollama to heuristic."""
    raise NotImplementedError("D1-06")
