"""Ollama classifier adapter (ticket D1-06, owner: team C). Frozen signatures (D1-02).

Runtime rules (ADR-003, spikes/local-ai/SETUP.md): ``OLLAMA_NO_CLOUD=1`` on the runtime,
``think=false``, ``truncate=false``, ``shift=false``, JSON schema format, temperature 0,
``keep_alive`` bounded, no model pull at runtime, model pinned by name and digest.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from gw_privacy.types import ClassificationContext, DetectionResult


@dataclass(frozen=True, slots=True)
class OllamaSettings:
    #: Internal base URL, e.g. ``http://127.0.0.1:11434``. Fixed at startup, never from a request.
    base_url: str
    model: str
    #: Expected model digest (sha256 hex). ``None`` skips the digest check (development only).
    expected_digest: str | None = None
    timeout_s: float = 20.0
    num_ctx: int = 8192
    #: Upper bound for the text length sent to the model, in code points.
    max_chars: int = 12_000


class OllamaClassifier:
    """``LocalClassifier`` backed by a local Ollama runtime."""

    def __init__(self, settings: OllamaSettings, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._client = client

    @property
    def label(self) -> str:
        return f"ollama:{self._settings.model}"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        raise NotImplementedError("D1-06")

    def check_ready(self) -> bool:
        """True if the runtime answers and the pinned model (and digest) is present."""
        raise NotImplementedError("D1-06")
