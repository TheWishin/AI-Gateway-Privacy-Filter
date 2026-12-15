"""Normalizer with offset mapping (ticket D1-03, owner: team B).

Frozen signatures (D1-02). D1-03 replaces the bodies, not the names or parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class NormalizationError(Exception):
    """Mapping between analysis view and original failed. Carries a stable code only."""

    def __init__(self, code: str = "NORMALIZATION_FAILED") -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class NormalizedText:
    """Analysis view of a text: NFKC, invisible format characters removed.

    ``offsets[i]`` is the original code point index of analysis character ``i``;
    ``offsets[len(analysis)]`` equals ``len(original)``.
    """

    analysis: str = field(repr=False)
    offsets: tuple[int, ...] = field(repr=False)
    #: Number of removed invisible characters (zero-width, bidi controls, soft hyphen ...).
    removed_invisible: int = 0

    def to_original(self, start: int, end: int) -> tuple[int, int]:
        """Map a half-open span of the analysis view to the original text."""
        raise NotImplementedError("D1-03")


def normalize(text: str) -> NormalizedText:
    """Build the analysis view of ``text``. Raises ``NormalizationError`` (never with text)."""
    raise NotImplementedError("D1-03")
