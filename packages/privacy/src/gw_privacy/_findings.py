"""Internal span helpers shared by the pipeline facade, egress recheck and output check (D1-05).

Offsets only; no function here returns or embeds text, except ``neutral_view`` which returns a
same-length analysis copy of its input for the rule scanner.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from itertools import pairwise
from types import MappingProxyType
from typing import Final

from gw_privacy import rules
from gw_privacy.types import (
    PLACEHOLDER_LABEL,
    REDACTED_TOKEN,
    Action,
    DataClass,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
    empty_category_counts,
)

_DETECTOR_SOURCES = frozenset({Source.MODEL, Source.HEURISTIC})

#: Placeholders the transformer can issue: ``[REDACTED]`` and ``[LABEL_N]`` with a label from
#: ``PLACEHOLDER_LABEL``. Every match is also a match of ``PLACEHOLDER_PATTERN``; the other
#: grammar matches (for example an IBAN or a key between brackets with ``_1``) are user text
#: and never exempt findings. At most 19 characters, so matching stays linear on long input.
ISSUABLE_PLACEHOLDER: Final = re.compile(
    r"\[(?:REDACTED|(?:"
    + "|".join(
        re.escape(label)
        for label in sorted(PLACEHOLDER_LABEL.values(), key=lambda item: (-len(item), item))
    )
    + r")_[1-9][0-9]{0,3})\]"
)
#: Square brackets and the characters that NFKC maps to them (fullwidth, vertical forms).
_BRACKET: Final = re.compile(r"[\[\]\uff3b\uff3d\ufe47\ufe48]")
#: A bracketed template of letters, blanks and hyphens ("[temporaeres Passwort]"), with any of
#: these brackets: the secret rule treats it as a placeholder, not as a value.
_BRACKET_TEMPLATE: Final = re.compile(
    r"[\[\uff3b\ufe47][A-Za-z\u00c0-\u024f _\-]{1,60}[\]\uff3d\ufe48]"
)


def is_issuable_placeholder(token: str) -> bool:
    """True for ``[REDACTED]`` and ``[LABEL_N]`` with a label from ``PLACEHOLDER_LABEL``."""
    return ISSUABLE_PLACEHOLDER.fullmatch(token) is not None


def known_tokens(tokens: Iterable[str]) -> frozenset[str]:
    """Known placeholders K: the issuable tokens of ``tokens`` plus ``[REDACTED]``.

    Tokens of another shape never count as known, even if a caller passes them (R-17-06).
    """
    issuable = frozenset(token for token in tokens if is_issuable_placeholder(token))
    return issuable | {REDACTED_TOKEN}


class PlaceholderSpans:
    """Sorted, disjoint spans of issuable placeholder tokens in one text, with containment
    lookup. Only tokens in ``tokens`` that ``ISSUABLE_PLACEHOLDER`` matches are spans."""

    __slots__ = ("_ends", "_starts")

    def __init__(self, text: str, tokens: frozenset[str]) -> None:
        spans = [m.span() for m in ISSUABLE_PLACEHOLDER.finditer(text) if m.group(0) in tokens]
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


def neutral_view(text: str) -> str:
    """``text`` with every square bracket replaced by a space, except the brackets of issuable
    placeholders. Same length, so offsets stay valid for ``text``.

    The rule scanner may skip ``PLACEHOLDER_PATTERN`` matches, possibly after normalization
    (fullwidth brackets become ``[``). In this view no other bracket is left, so a value hidden
    in a forged token such as ``[<IBAN>_1]`` is scanned like ordinary text.
    """
    kept: set[int] = set()
    for match in ISSUABLE_PLACEHOLDER.finditer(text):
        kept.update((match.start(), match.end() - 1))
    positions = [match.start() for match in _BRACKET.finditer(text) if match.start() not in kept]
    if not positions:
        return text
    chars = list(text)
    for position in positions:
        chars[position] = " "
    return "".join(chars)


def scan_rules(text: str, policy: PolicySnapshot) -> list[Finding]:
    """Rule findings of ``text`` and of its ``neutral_view`` (identical offsets), without
    duplicates, sorted by position. Raises ``ValueError`` if a finding reaches beyond the text.
    """
    findings = list(rules.scan(text, custom_terms=policy.custom_terms))
    view = neutral_view(text)
    if view != text:
        extra = (
            finding
            for finding in rules.scan(view, custom_terms=policy.custom_terms)
            if not _in_bracket_template(finding, text, view)
        )
        union = set(findings).union(extra)
        findings = sorted(union, key=_position_key)
    check_bounds(findings, len(text))
    return findings


def _in_bracket_template(finding: Finding, text: str, view: str) -> bool:
    """A secret finding of the view that starts right after a blanked opening bracket and lies
    inside a bracketed template of letters ("Passwort: [temporaeres Passwort]").

    The scan of ``text`` decides such templates itself; without the brackets their first word
    would look like a password. Values with a digit or symbol never match the template, and a
    blank after the bracket ("[ Sommer2026! ]") keeps the finding.
    """
    opening = finding.start - 1
    if finding.entity is not EntityType.SECRET or opening < 0 or view[opening] != " ":
        return False
    template = _BRACKET_TEMPLATE.match(text, opening)
    return template is not None and finding.end < template.end()


def _position_key(finding: Finding) -> tuple[int, int, str, str, str, str]:
    return (
        finding.start,
        finding.end,
        finding.entity.value,
        finding.source.value,
        finding.certainty.value,
        finding.recognizer,
    )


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
