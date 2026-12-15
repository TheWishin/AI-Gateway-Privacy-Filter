"""Internal span helpers shared by the pipeline facade, egress recheck and output check (D1-05).

Offsets only; no function here returns or embeds text.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Sequence
from itertools import pairwise
from types import MappingProxyType

from gw_privacy.types import (
    PLACEHOLDER_PATTERN,
    Action,
    DataClass,
    Finding,
    PolicySnapshot,
    Source,
    empty_category_counts,
)

_DETECTOR_SOURCES = frozenset({Source.MODEL, Source.HEURISTIC})


class PlaceholderSpans:
    """Sorted, disjoint spans of placeholder tokens in one text, with containment lookup."""

    __slots__ = ("_ends", "_starts")

    def __init__(self, text: str, tokens: frozenset[str]) -> None:
        spans = [m.span() for m in PLACEHOLDER_PATTERN.finditer(text) if m.group(0) in tokens]
        self._starts = [start for start, _ in spans]
        self._ends = [end for _, end in spans]

    def __repr__(self) -> str:
        return f"PlaceholderSpans(count={len(self._starts)})"

    def contains(self, finding: Finding) -> bool:
        """True if ``finding`` lies entirely inside one placeholder token (R-17-02, R-17-06)."""
        index = bisect_right(self._starts, finding.start) - 1
        return index >= 0 and finding.end <= self._ends[index]

    def without_contained(self, findings: Iterable[Finding]) -> list[Finding]:
        return [finding for finding in findings if not self.contains(finding)]


def check_bounds(findings: Iterable[Finding], text_length: int) -> None:
    """Raise ``ValueError`` if a finding reaches beyond the text."""
    if any(finding.end > text_length for finding in findings):
        raise ValueError("finding outside text")


def detector_findings_valid(findings: Sequence[Finding], text_length: int) -> bool:
    """Port postconditions (I-2): spans inside the text, source MODEL or HEURISTIC only."""
    return all(
        finding.end <= text_length and finding.source in _DETECTOR_SOURCES for finding in findings
    )


def verify_resolution(
    raw: Sequence[Finding], resolved: Sequence[Finding], policy: PolicySnapshot
) -> None:
    """Defence in depth around overlap resolution (INV-03; INV-SPM-03 and -04).

    Every code point of a raw finding with an action other than ALLOW must be covered by
    resolved findings whose action is at least as strong. Raises ``ValueError`` otherwise.
    """
    ordered = sorted(resolved, key=lambda finding: (finding.start, finding.end))
    for previous, current in pairwise(ordered):
        if current.start < previous.end:
            raise ValueError("resolved findings overlap")
    ends = [segment.end for segment in ordered]
    for finding in raw:
        rank = policy.action_for(finding.entity).rank
        if rank == Action.ALLOW.rank:
            continue
        cursor = finding.start
        index = bisect_right(ends, cursor)
        while cursor < finding.end:
            if index >= len(ordered) or ordered[index].start > cursor:
                raise ValueError("resolution dropped part of a finding")
            if policy.action_for(ordered[index].entity).rank < rank:
                raise ValueError("resolution weakened a finding")
            cursor = ordered[index].end
            index += 1


def strongest_action(
    findings: Iterable[Finding], flags: Iterable[DataClass], policy: PolicySnapshot
) -> Action:
    """Strongest policy action over single findings and document flags."""
    actions = [policy.action_for(finding.entity) for finding in findings]
    actions += [policy.action_for_class(flag) for flag in flags]
    return Action.strongest(actions)


def count_by_class(
    findings: Iterable[Finding], flags: Iterable[DataClass] = ()
) -> MappingProxyType[DataClass, int]:
    """Findings per data class plus document flags, all eight classes present."""
    counts = empty_category_counts()
    for finding in findings:
        counts[finding.data_class] += 1
    for flag in flags:
        counts[flag] += 1
    return MappingProxyType(counts)


def empty_counts() -> MappingProxyType[DataClass, int]:
    return MappingProxyType(empty_category_counts())
