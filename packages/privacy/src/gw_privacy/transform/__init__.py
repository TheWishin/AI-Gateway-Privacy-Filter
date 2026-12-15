"""Transformer (ticket D1-05, owner: team B). Frozen signatures (D1-02).

Rules: ADR-017 R-17-01 to R-17-04, Master v0.2 section 03 "Transformation".
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from gw_privacy.types import Finding, PolicySnapshot


@dataclass(frozen=True, slots=True)
class TransformResult:
    texts: tuple[str, ...] = field(repr=False)
    #: Placeholders issued in this request (V). Tokens only, no originals.
    issued: frozenset[str] = field(repr=False)
    #: Placeholders already present in the input (E).
    incoming: frozenset[str] = field(repr=False)


def find_incoming_placeholders(texts: Sequence[str]) -> frozenset[str]:
    """All strings in ``texts`` matching ``PLACEHOLDER_PATTERN`` (E)."""
    raise NotImplementedError("D1-05")


def transform(
    texts: Sequence[str],
    findings_per_text: Sequence[Sequence[Finding]],
    policy: PolicySnapshot,
) -> TransformResult:
    """Apply PSEUDONYMIZE and REDACT to non-overlapping findings.

    Placeholders are numbered per type in order of first occurrence across all texts; the same
    normalized value of the same type gets the same placeholder; numbers used by incoming
    placeholders are skipped (R-17-02). The value-to-placeholder map lives only inside this
    call (INV-42). Raises ``ValueError`` if any finding has action BLOCK or overlaps another.
    """
    raise NotImplementedError("D1-05")
