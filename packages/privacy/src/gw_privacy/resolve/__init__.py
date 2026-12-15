"""Overlap resolution (ticket D1-04, owner: team B).

Frozen signature (D1-02). Semantics: docs/design/pipeline/core/spannen-zusammenfuehrung.md and
auswertungssemantik.md R7.

Exact rule implemented here:

1. Each finding gets the action of its entity type under the policy, never below the platform
   minimum (the same function ``decide`` uses).
2. Protective findings (action stronger than ALLOW) form overlap groups: the connected
   components of the overlap graph (``a.start < b.end and b.start < a.end``; touching spans do
   not overlap). Each group becomes one finding whose span is the union of the group and whose
   entity, source, certainty and recognizer come from the group winner. The winner is the
   minimum of the key (action descending, length descending, source RULE < MODEL < HEURISTIC,
   entity name ascending, start ascending, certainty CONFIRMED < HEURISTIC, recognizer). The
   last three keys only make the order total, so the result never depends on the input order.
3. ALLOW findings never extend, split or label a protective span. Only their parts outside
   the protective spans are kept; these parts are grouped among themselves the same way.

Consequences: every character covered by an input finding stays covered, and its action is at
least the strongest input action at that character. Every rule finding lies completely inside
one output finding with at least its action, so a model or heuristic finding never removes or
weakens it (INV-03). The union may mask more text than strictly needed, never less
(auswertungssemantik A3). Adjacent spans are not merged.

The result is checked before it is returned; a violated invariant raises (fail closed).
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import pairwise
from types import MappingProxyType
from typing import Final

from gw_privacy.policy import PolicyError
from gw_privacy.policy._codes import INVALID_POLICY
from gw_privacy.policy._effective import as_snapshot, entity_action
from gw_privacy.types import Action, Certainty, EntityType, Finding, PolicySnapshot, Source

_SOURCE_ORDER: Final = MappingProxyType({Source.RULE: 0, Source.MODEL: 1, Source.HEURISTIC: 2})
_CERTAINTY_ORDER: Final = MappingProxyType({Certainty.CONFIRMED: 0, Certainty.HEURISTIC: 1})

_Ranked = tuple[Finding, Action]


def resolve_overlaps(findings: Sequence[Finding], policy: PolicySnapshot) -> list[Finding]:
    """Return non-overlapping findings sorted by start.

    Overlaps: strongest action wins, then the longest span, then a stable tie-breaker
    (source RULE before MODEL before HEURISTIC, then entity name). A model or heuristic
    finding never removes a rule finding (INV-03): if a weaker finding would win over a rule
    finding, the merged span keeps the stronger action.
    """
    snapshot = as_snapshot(policy)
    if snapshot is None:
        raise PolicyError(INVALID_POLICY)
    ranked = [
        (finding, entity_action(finding.entity, snapshot)) for finding in map(_valid, findings)
    ]
    protective = _merge_groups([item for item in ranked if item[1] is not Action.ALLOW])
    allowed = [item for item in ranked if item[1] is Action.ALLOW]
    remainders = _merge_groups(_outside(allowed, protective))
    result = sorted(protective + remainders, key=lambda item: (item[0].start, item[0].end))
    _verify(ranked, result)
    return [finding for finding, _ in result]


def _valid(item: object) -> Finding:
    """Reject anything that is not a well-formed ``Finding`` (no values in the message)."""
    if not isinstance(item, Finding):
        raise TypeError("invalid finding")
    fields: tuple[object, ...] = (item.entity, item.source, item.certainty, item.start, item.end)
    entity, source, certainty, start, end = fields
    if not (
        isinstance(entity, EntityType)
        and isinstance(source, Source)
        and isinstance(certainty, Certainty)
        and _is_offset(start)
        and _is_offset(end)
    ):
        raise TypeError("invalid finding")
    return item


def _is_offset(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _winner_key(item: _Ranked) -> tuple[int, int, int, str, int, int, str]:
    finding, action = item
    return (
        -action.rank,
        -finding.length,
        _SOURCE_ORDER[finding.source],
        finding.entity.value,
        finding.start,
        _CERTAINTY_ORDER[finding.certainty],
        finding.recognizer,
    )


def _merge_groups(items: list[_Ranked]) -> list[_Ranked]:
    """One finding per overlap group: union span, labels and action of the group winner."""
    ordered = sorted(items, key=lambda item: (item[0].start, item[0].end))
    merged: list[_Ranked] = []
    index = 0
    while index < len(ordered):
        group = [ordered[index]]
        start, end = ordered[index][0].start, ordered[index][0].end
        index += 1
        while index < len(ordered) and ordered[index][0].start < end:
            group.append(ordered[index])
            end = max(end, ordered[index][0].end)
            index += 1
        winner, action = min(group, key=_winner_key)
        merged.append((replace(winner, start=start, end=end), action))
    return merged


def _outside(items: list[_Ranked], protective: list[_Ranked]) -> list[_Ranked]:
    """Parts of ``items`` that lie outside the (sorted, disjoint) protective spans."""
    ends = [finding.end for finding, _ in protective]
    pieces: list[_Ranked] = []
    for finding, action in items:
        cursor = finding.start
        index = bisect_right(ends, cursor)
        while index < len(protective) and protective[index][0].start < finding.end:
            blocker = protective[index][0]
            if cursor < blocker.start:
                pieces.append((replace(finding, start=cursor, end=blocker.start), action))
            cursor = max(cursor, blocker.end)
            index += 1
        if cursor < finding.end:
            pieces.append((replace(finding, start=cursor, end=finding.end), action))
    return pieces


def _verify(inputs: list[_Ranked], output: list[_Ranked]) -> None:
    """Runtime self-check (span merging INV-SPM-12); raises instead of returning a weaker result."""
    if any(left[0].end > right[0].start for left, right in pairwise(output)):
        raise RuntimeError("overlap resolution produced overlapping spans")
    if _union(finding for finding, _ in inputs) != _union(finding for finding, _ in output):
        raise RuntimeError("overlap resolution changed the covered text")
    starts = [finding.start for finding, _ in output]
    for finding, action in inputs:
        if action is Action.ALLOW:
            continue
        index = bisect_right(starts, finding.start) - 1
        if index < 0:
            raise RuntimeError("overlap resolution dropped a finding")
        holder, holder_action = output[index]
        if holder.end < finding.end or holder_action.rank < action.rank:
            raise RuntimeError("overlap resolution weakened a finding")


def _union(findings: Iterable[Finding]) -> list[tuple[int, int]]:
    """Covered text as sorted, disjoint, non-touching intervals."""
    spans: list[tuple[int, int]] = []
    for start, end in sorted((finding.start, finding.end) for finding in findings):
        if spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((start, end))
    return spans
