"""Detector selection (ticket D1-06, owner: team C). Frozen factory signature (D1-02)."""

from __future__ import annotations

from collections.abc import Callable

from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.ports import LocalClassifier

from gateway.application.readiness import RULES_ONLY, CachedProbe, build_privacy_probe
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
                    allowed_networks=settings.ollama_allowed_cidrs,
                    max_parallel=settings.ollama_max_parallel,
                )
            )
        except ValueError as exc:
            # The message names the rule, never the configured value.
            raise ConfigError(
                f"Ungültige Ollama-Konfiguration: {exc} GATEWAY_OLLAMA_URL erlaubt nur localhost, "
                "private IP-Adressen und Dienstnamen ohne Punkt; GATEWAY_OLLAMA_ALLOWED_CIDRS "
                "nur interne Netze."
            ) from None
    raise ConfigError("GATEWAY_CLASSIFIER muss heuristic oder ollama sein.")


def build_classifier_probe(detector: LocalClassifier | None) -> Callable[[], bool] | None:
    """Readiness of the classifier runtime for ``/health/ready`` and the start check (ADR-003
    item 4): the pin check of ``OllamaClassifier.check_ready`` (no text is sent), cached for a
    short time. ``None`` for detectors without a runtime (heuristic)."""
    if isinstance(detector, OllamaClassifier):
        return CachedProbe(detector.check_ready, name="classifier")
    return None


def build_privacy_canary(detector: LocalClassifier | None) -> Callable[[], bool] | None:
    """Privacy canary for ``/health/ready`` (``privacy_canary``), cached like the classifier
    probe (at most one run per 10 s, single flight). ``None`` without a detector.

    With the ollama classifier the canary uses the rule scanner only (``RULES_ONLY``): through
    the model, one run would take up to eight classifier calls (check and egress recheck per
    text, plus the recheck of the unreplaced e-mail text) every 10 s. The model runtime is
    covered by ``build_classifier_probe`` (pin check, no text); a request whose classification
    fails still fails closed on its own."""
    if detector is None:
        return None
    if isinstance(detector, OllamaClassifier):
        return build_privacy_probe(RULES_ONLY)
    return build_privacy_probe(detector)
