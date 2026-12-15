"""Model output contract (ticket D1-06, owner: team C). Frozen signatures (D1-02).

Prompt, JSON schema and validation of local model output live in the pure core (AE-21);
the HTTP call lives in ``gw_inference``. See docs/design/pipeline/classifier/.
"""

from __future__ import annotations

from collections.abc import Mapping

from gw_privacy.types import ClassificationContext, DetectionResult


def output_json_schema() -> Mapping[str, object]:
    """JSON schema the model must follow (passed to the runtime as structured output format)."""
    raise NotImplementedError("D1-06")


def build_messages(text: str, context: ClassificationContext) -> list[dict[str, str]]:
    """Chat messages for the classifier. ``text`` is embedded as untrusted data."""
    raise NotImplementedError("D1-06")


def resolve_model_output(raw: str, text: str, *, detector: str) -> DetectionResult:
    """Validate raw model output strictly and resolve quotes to spans in ``text``.

    Never raises: schema errors, unknown types, quotes that do not occur, invented offsets and
    every other problem return ``DetectionResult.incomplete(<CODE>)``. A quote occurring several
    times marks every occurrence. Model offsets are never trusted.
    """
    raise NotImplementedError("D1-06")
