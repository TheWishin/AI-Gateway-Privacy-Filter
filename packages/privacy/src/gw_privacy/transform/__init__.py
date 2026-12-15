"""Transformer (ticket D1-05, owner: team B). Frozen signatures (D1-02).

Rules: ADR-017 R-17-01 to R-17-04, Master v0.2 section 03 "Transformation".
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final

from gw_privacy._findings import ISSUABLE_PLACEHOLDER
from gw_privacy.types import (
    PLACEHOLDER_LABEL,
    REDACTED_TOKEN,
    Action,
    EntityType,
    Finding,
    PolicySnapshot,
)

#: Highest number the placeholder grammar allows (``[TYPE_1]`` to ``[TYPE_9999]``).
MAX_PLACEHOLDER_NUMBER: Final = 9999


@dataclass(frozen=True, slots=True)
class TransformResult:
    texts: tuple[str, ...] = field(repr=False)
    #: Placeholders issued in this request (V). Tokens only, no originals.
    issued: frozenset[str] = field(repr=False)
    #: Placeholders already present in the input (E).
    incoming: frozenset[str] = field(repr=False)


def find_incoming_placeholders(texts: Sequence[str]) -> frozenset[str]:
    """All strings in ``texts`` matching ``PLACEHOLDER_PATTERN`` (E) that the gateway can issue.

    Only ``[REDACTED]`` and ``[LABEL_N]`` with a label from ``PLACEHOLDER_LABEL`` count. Other
    grammar matches, such as a value between brackets with ``_1`` appended, are ordinary text:
    they reserve no number and findings inside them count, so brackets cannot hide a value.
    """
    return frozenset(
        match.group(0) for text in texts for match in ISSUABLE_PLACEHOLDER.finditer(text)
    )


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
    if len(texts) != len(findings_per_text):
        raise ValueError("findings do not match texts")
    incoming = find_incoming_placeholders(texts)
    allocator = _Allocator(incoming)
    output: list[str] = []
    for text, findings in zip(texts, findings_per_text, strict=True):
        pieces: list[str] = []
        position = 0
        for finding in _checked(findings, len(text)):
            action = policy.action_for(finding.entity)
            if action is Action.BLOCK:
                raise ValueError("finding with action BLOCK cannot be transformed")
            if action is Action.ALLOW:
                continue
            pieces.append(text[position : finding.start])
            if action is Action.REDACT:
                pieces.append(REDACTED_TOKEN)
            else:
                pieces.append(allocator.token(finding.entity, text[finding.start : finding.end]))
            position = finding.end
        pieces.append(text[position:])
        output.append("".join(pieces))
    return TransformResult(texts=tuple(output), issued=allocator.issued(), incoming=incoming)


def _checked(findings: Sequence[Finding], text_length: int) -> list[Finding]:
    """Findings sorted by position; raises ``ValueError`` on overlap or out-of-range spans."""
    ordered = sorted(findings, key=lambda finding: (finding.start, finding.end))
    previous_end = 0
    for finding in ordered:
        if finding.end > text_length:
            raise ValueError("finding outside text")
        if finding.start < previous_end:
            raise ValueError("overlapping findings")
        previous_end = finding.end
    return ordered


def _value_key(value: str) -> str:
    """Comparison key: NFKC, invisible format characters removed, casefold, collapsed spaces."""
    visible = "".join(
        char for char in unicodedata.normalize("NFKC", value) if unicodedata.category(char) != "Cf"
    )
    return " ".join(unicodedata.normalize("NFKC", visible.casefold()).split())


class _Allocator:
    """Request-local placeholder allocation. Instances never outlive one ``transform`` call."""

    __slots__ = ("_by_value", "_next", "_reserved")

    def __init__(self, incoming: frozenset[str]) -> None:
        self._reserved: dict[str, set[int]] = {}
        for token in incoming:
            if token == REDACTED_TOKEN:
                continue
            label, _, number = token[1:-1].rpartition("_")
            self._reserved.setdefault(label, set()).add(int(number))
        self._next: dict[str, int] = {}
        self._by_value: dict[tuple[EntityType, str], str] = {}

    def __repr__(self) -> str:  # never show the mapping
        return "_Allocator()"

    def token(self, entity: EntityType, value: str) -> str:
        key = (entity, _value_key(value))
        existing = self._by_value.get(key)
        if existing is not None:
            return existing
        label = PLACEHOLDER_LABEL[entity]
        reserved = self._reserved.get(label, set())
        number = self._next.get(label, 1)
        while number in reserved:
            number += 1
        if number > MAX_PLACEHOLDER_NUMBER:
            raise ValueError("placeholder numbers exhausted")
        self._next[label] = number + 1
        placeholder = f"[{label}_{number}]"
        self._by_value[key] = placeholder
        return placeholder

    def issued(self) -> frozenset[str]:
        return frozenset(self._by_value.values())
