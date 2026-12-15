"""Pipeline facade (interface I-4, ticket D1-05, owner: team B). Frozen signatures (D1-02).

The data plane (D1-08) only talks to this module.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from gw_privacy import policy as policy_engine
from gw_privacy import resolve, rules
from gw_privacy._findings import (
    PlaceholderSpans,
    check_bounds,
    count_by_class,
    detector_findings_valid,
    empty_counts,
    strongest_action,
    verify_resolution,
)
from gw_privacy.egress import recheck_egress
from gw_privacy.output import check_output
from gw_privacy.ports import LocalClassifier
from gw_privacy.transform import find_incoming_placeholders, transform
from gw_privacy.types import (
    REDACTED_TOKEN,
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    Direction,
    Finding,
    InspectionResult,
    PolicySnapshot,
)

__all__ = ["check_output", "inspect", "recheck_egress"]


def inspect(
    texts: Sequence[str], policy: PolicySnapshot, detector: LocalClassifier
) -> InspectionResult:
    """Scan, classify, decide and transform all text-bearing fields of one request.

    Steps: incoming placeholders -> rule scan (with ``policy.custom_terms``) -> detector ->
    overlap resolution -> decision -> transformation -> egress recheck. Every exception results
    in BLOCK with ``BlockReason.INTERNAL_ERROR`` (never pass-through); incomplete detection
    results in BLOCK with ``BlockReason.DETECTION_INCOMPLETE``.
    """
    label = ""
    try:
        label = detector.label
        return _inspect(texts, policy, detector, label)
    except Exception:  # noqa: BLE001 - fail closed (INV-02); the error carries no text
        return InspectionResult(
            decision=Action.BLOCK,
            category_counts=empty_counts(),
            detector=label,
            detection_complete=False,
            block_reason=BlockReason.INTERNAL_ERROR,
        )


@dataclass(frozen=True, slots=True)
class _TextAnalysis:
    """Offsets only; never holds text."""

    raw: tuple[Finding, ...]
    resolved: tuple[Finding, ...]
    flags: frozenset[DataClass] = field(default=frozenset())
    complete: bool = True


def _inspect(
    texts: Sequence[str], policy: PolicySnapshot, detector: LocalClassifier, label: str
) -> InspectionResult:
    if isinstance(texts, str):
        raise TypeError("texts must be a sequence of texts")
    texts = tuple(texts)
    incoming = find_incoming_placeholders(texts)
    analyses = [_analyse(text, incoming, policy, detector) for text in texts]

    resolved = [finding for analysis in analyses for finding in analysis.resolved]
    flags = [flag for analysis in analyses for flag in sorted(analysis.flags)]
    complete = all(analysis.complete for analysis in analyses)
    counts = count_by_class(resolved, flags)

    decided = policy_engine.decide(resolved, frozenset(flags), policy, detection_complete=complete)
    # Defence in depth: the decision is never weaker than any single finding or flag (INV-03).
    raw = [finding for analysis in analyses for finding in analysis.raw]
    floor = strongest_action([*raw, *resolved], flags, policy)
    decision = Action.strongest([decided, floor])

    def blocked(reason: BlockReason) -> InspectionResult:
        return InspectionResult(
            decision=Action.BLOCK,
            category_counts=counts,
            detector=label,
            detection_complete=complete,
            block_reason=reason,
        )

    # A block that follows from the findings alone is a policy block, even if detection is
    # incomplete; otherwise incomplete detection blocks on its own (fail closed).
    if floor is Action.BLOCK:
        return blocked(BlockReason.POLICY)
    if not complete:
        return blocked(BlockReason.DETECTION_INCOMPLETE)
    if decision is Action.BLOCK:
        return blocked(BlockReason.POLICY)

    result = transform(texts, [analysis.resolved for analysis in analyses], policy)
    known = result.issued | result.incoming | {REDACTED_TOKEN}
    if recheck_egress(result.texts, known, policy, detector) is not Action.ALLOW:
        return blocked(BlockReason.EGRESS_RECHECK)
    return InspectionResult(
        decision=decision,
        category_counts=counts,
        transformed_texts=result.texts,
        known_placeholders=known,
        detector=label,
        detection_complete=True,
    )


def _analyse(
    text: str, incoming: frozenset[str], policy: PolicySnapshot, detector: LocalClassifier
) -> _TextAnalysis:
    findings = list(rules.scan(text, custom_terms=policy.custom_terms))
    check_bounds(findings, len(text))
    result = detector.classify(text, ClassificationContext(direction=Direction.INPUT))
    valid = detector_findings_valid(result.findings, len(text))
    if valid:
        findings.extend(result.findings)
    # R-17-02: incoming placeholders are no findings and stay unchanged.
    raw = tuple(PlaceholderSpans(text, incoming).without_contained(findings))
    resolved = tuple(resolve.resolve_overlaps(raw, policy))
    check_bounds(resolved, len(text))
    verify_resolution(raw, resolved, policy)
    return _TextAnalysis(
        raw=raw,
        resolved=resolved,
        flags=frozenset(result.flags),
        complete=result.complete and valid,
    )
