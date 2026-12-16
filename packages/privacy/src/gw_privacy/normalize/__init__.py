"""Normalizer with offset mapping (ticket D1-03, owner: team B).

Frozen signatures (D1-02). D1-03 replaces the bodies, not the names or parameters.

The analysis view is ``NFKC(keep(text))``: invisible format characters (zero-width
characters, bidi controls, soft hyphen, BOM, variation selectors, Hangul fillers,
non-whitespace control characters and the tag characters of RGI flag emoji) are removed, the
rest is NFKC-normalized. Tag characters anywhere else, variation selectors that can carry
hidden bytes (runs, or several without a valid base), deprecated format characters and
interlinear annotation refuse the text (``FORBIDDEN_CHARACTER``, ADR-015 N2): removing them
would hide content from every recognizer while it still reaches the provider. Callers that
must not miss content hidden by separators read the text in several variants
(``gw_privacy.normalize._readings``).
NFKC can expand (ligatures) and contract (combining sequences) text, so the kept characters
are cut into segments at positions where NFKC cannot interact across the cut; every analysis
character of a segment maps to the first original index of that segment. A view span thus
always maps back to whole segments and the original span covers every matched character.
"""

from __future__ import annotations

import bisect
import itertools
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Final

from gw_privacy.normalize._chars import (
    REMOVABLE_PATTERN,
    SEGMENT_FLOOD_PATTERN,
    composition_seconds,
    has_blocked_characters,
)

__all__ = ["CONTENT_REFUSALS", "NormalizationError", "NormalizedText", "normalize"]

#: Codes with which ``normalize`` refuses the content itself (too long, blocked characters,
#: crafted sequences): the text cannot be analysed, which is a policy decision (ADR-015 E6,
#: 403 POLICY_BLOCKED with reason NOT_ANALYZABLE). Every other code is a technical fault.
CONTENT_REFUSALS: Final = frozenset(
    {
        "INPUT_TOO_LONG",
        "LONE_SURROGATE",
        "FORBIDDEN_CHARACTER",
        "SEGMENT_TOO_LONG",
        "EXPANSION_LIMIT",
        "ANALYSIS_TOO_LONG",
    }
)

#: Longest accepted input (code points): four times the 64 KiB body limit, which leaves room
#: for placeholders that are longer than the values they replace.
_MAX_INPUT_CODEPOINTS: Final = 262_144
#: Longest accepted analysis view (NFKC expands a code point up to 18-fold).
_MAX_ANALYSIS_CODEPOINTS: Final = 524_288
#: NFKC may add at most max(this, len(text)) code points (expansion bomb, rule K10).
_MIN_EXPANSION_BUDGET: Final = 256

_ASCII_REMOVABLE: Final = re.compile(r"[\x00-\x08\x0e-\x1b\x7f]")
_SURROGATE: Final = re.compile("[\ud800-\udfff]")
_SECONDS: Final = composition_seconds()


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
        """Map a half-open span of the analysis view to the original text.

        The start is the original index of the segment holding ``analysis[start]``, the end is
        the original index of the next segment after the one holding ``analysis[end - 1]``.
        The result is never empty and covers every original character that produced
        ``analysis[start:end]`` (plus removed invisible characters directly before the next
        segment). Raises ``NormalizationError`` for an empty or out-of-range span.
        """
        offsets = self.offsets
        size = len(self.analysis)
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= size
            or len(offsets) != size + 1
        ):
            raise NormalizationError("INVALID_SPAN")
        original_start = offsets[start]
        last = offsets[end - 1]
        following = bisect.bisect_right(offsets, last, end)
        if following > size:
            raise NormalizationError("MAPPING_INCONSISTENT")
        original_end = offsets[following]
        if not 0 <= original_start <= last < original_end:
            raise NormalizationError("MAPPING_INCONSISTENT")
        return original_start, original_end


def normalize(text: str) -> NormalizedText:
    """Build the analysis view of ``text``. Raises ``NormalizationError`` (never with text),
    also for the characters that block a text (``FORBIDDEN_CHARACTER``)."""
    value: object = text
    if not isinstance(value, str):
        raise NormalizationError("INVALID_INPUT")
    size = len(value)
    if size > _MAX_INPUT_CODEPOINTS:
        raise NormalizationError("INPUT_TOO_LONG")
    if value.isascii():
        if _ASCII_REMOVABLE.search(value) is None:
            # Printable ASCII and ASCII whitespace are NFKC-stable: identity mapping.
            return NormalizedText(analysis=value, offsets=tuple(range(size + 1)))
    elif _SURROGATE.search(value) is not None:
        raise NormalizationError("LONE_SURROGATE")
    elif has_blocked_characters(value):
        raise NormalizationError("FORBIDDEN_CHARACTER")

    removed = [match.start() for match in REMOVABLE_PATTERN.finditer(value)]
    kept_index: Sequence[int]
    if removed:
        kept = REMOVABLE_PATTERN.sub("", value)
        kept_index = _kept_positions(size, removed)
        if len(kept_index) != len(kept):
            raise NormalizationError("MAPPING_INCONSISTENT")
    else:
        kept = value
        kept_index = range(size)

    if not kept.isascii() and SEGMENT_FLOOD_PATTERN.search(kept) is not None:
        raise NormalizationError("SEGMENT_TOO_LONG")
    if unicodedata.is_normalized("NFKC", kept):
        analysis = kept
        offsets = (*kept_index, size)
    else:
        analysis, segment_offsets = _normalize_segments(kept, kept_index)
        segment_offsets.append(size)
        offsets = tuple(segment_offsets)
    _check_expansion(size, len(analysis))
    return NormalizedText(analysis=analysis, offsets=offsets, removed_invisible=len(removed))


def _check_expansion(size: int, analysis_size: int) -> None:
    """Refuse views that NFKC blew up (absolute limit and expansion budget, rule K10)."""
    if analysis_size > _MAX_ANALYSIS_CODEPOINTS:
        raise NormalizationError("ANALYSIS_TOO_LONG")
    if analysis_size - size > max(_MIN_EXPANSION_BUDGET, size):
        raise NormalizationError("EXPANSION_LIMIT")


def _kept_positions(size: int, removed: list[int]) -> list[int]:
    """Original indices of all characters that are not in ``removed`` (sorted)."""
    kept: list[int] = []
    previous = 0
    for position in removed:
        kept.extend(range(previous, position))
        previous = position + 1
    kept.extend(range(previous, size))
    return kept


def _normalize_segments(kept: str, kept_index: Sequence[int]) -> tuple[str, list[int]]:
    """NFKC per segment; returns the view and the original index of every view character."""
    parts: list[str] = []
    offsets: list[int] = []
    count = len(kept)
    segment_start = 0
    for position in range(1, count + 1):
        if position < count and not _cut_before(kept[position]):
            continue
        if position - segment_start == 1:
            normalized = _nfkc_char(kept[segment_start])
        else:
            normalized = unicodedata.normalize("NFKC", kept[segment_start:position])
        if not normalized:
            raise NormalizationError("MAPPING_INCONSISTENT")
        parts.append(normalized)
        offsets.extend(itertools.repeat(kept_index[segment_start], len(normalized)))
        segment_start = position
    analysis = "".join(parts)
    # Cutting must not change the result of normalizing the whole text (fail closed).
    if analysis != unicodedata.normalize("NFKC", kept) or len(offsets) != len(analysis):
        raise NormalizationError("MAPPING_INCONSISTENT")
    return analysis, offsets


@lru_cache(maxsize=4096)
def _nfkc_char(char: str) -> str:
    return unicodedata.normalize("NFKC", char)


@lru_cache(maxsize=4096)
def _cut_before(char: str) -> bool:
    """True if NFKC cannot reorder or compose across a cut directly before ``char``.

    That holds when ``char`` and the first character of its NFKC form are starters
    (combining class 0) that never occur as the second part of a canonical composition.
    """
    if unicodedata.combining(char) != 0 or ord(char) in _SECONDS:
        return False
    head = _nfkc_char(char)[:1]
    return bool(head) and unicodedata.combining(head) == 0 and ord(head) not in _SECONDS
