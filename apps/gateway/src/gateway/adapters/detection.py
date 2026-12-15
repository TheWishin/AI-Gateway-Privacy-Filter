"""Detector selection (ticket D1-06, owner: team C). Frozen factory signature (D1-02)."""

from __future__ import annotations

from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.ports import LocalClassifier

from gateway.platform.config import ConfigError, Settings


def build_detector(settings: Settings) -> LocalClassifier:
    """``heuristic`` -> ``HeuristicDetector``; ``ollama`` -> ``OllamaClassifier`` with the pinned
    model. Never falls back silently from ollama to heuristic."""
    if settings.classifier == "heuristic":
        return HeuristicDetector()
    if settings.classifier == "ollama":
        if settings.ollama_digest is None:
            # ADR-003: the model is pinned by name and digest; no unpinned model in the gateway.
            raise ConfigError(
                "GATEWAY_OLLAMA_DIGEST fehlt: das lokale Modell muss mit Digest festgelegt sein."
            )
        try:
            return OllamaClassifier(
                OllamaSettings(
                    base_url=settings.ollama_url,
                    model=settings.ollama_model,
                    expected_digest=settings.ollama_digest,
                    timeout_s=settings.ollama_timeout_s,
                )
            )
        except ValueError as exc:
            # The message names the rule, never the configured value.
            raise ConfigError(
                f"Ungültige Ollama-Konfiguration: {exc} GATEWAY_OLLAMA_URL erlaubt nur localhost, "
                "private IP-Adressen und Dienstnamen ohne Punkt."
            ) from None
    raise ConfigError("GATEWAY_CLASSIFIER muss heuristic oder ollama sein.")
