"""Pipeline facade (interface I-4, ticket D1-05, owner: team B). Frozen signatures (D1-02).

The data plane (D1-08) only talks to this module.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from gw_privacy import policy as policy_engine
from gw_privacy import resolve
from gw_privacy._findings import (
    PlaceholderSpans,
    check_bounds,
    count_by_class,
    detector_findings_valid,
    empty_counts,
    known_tokens,
    scan_rules,
    strongest_action,
    verify_resolution,
)
from gw_privacy.budget import BudgetedClassifier
from gw_privacy.egress import recheck_egress
from gw_privacy.output import check_output
from gw_privacy.ports import LocalClassifier
from gw_privacy.transform import find_incoming_placeholders, transform
from gw_privacy.types import (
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
    analyses: list[_TextAnalysis] = []
    for text in texts:
        analysis = _analyse(text, incoming, policy, detector)
        analyses.append(analysis)
        if isinstance(detector, BudgetedClassifier) and _blocks_anyway(analysis, policy):
            # dos-limits-02: the request blocks whatever the other texts contain. They still get
            # the rule scan and the decision stays BLOCK, but no further classifier call. The
            # block reason stays POLICY when a BLOCK finding or flag caused the stop or the rule
            # scan of any text blocks. After an incomplete result, a BLOCK finding only the model
            # would have made in a later text is lost, so the reason can become
            # DETECTION_INCOMPLETE (403 becomes 503).
            detector.stop()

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
    known = known_tokens(result.issued | result.incoming)
    # Independent recheck of the exact payload (INV-06), detector included. With a model
    # classifier this doubles the latency, and a non-deterministic extra finding blocks with
    # EGRESS_RECHECK (fail closed, never a leak). Accepted for D1. A budgeted classifier
    # (dos-limits-02) whose budget is used up answers INCOMPLETE without a call: BLOCK.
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


def _blocks_anyway(analysis: _TextAnalysis, policy: PolicySnapshot) -> bool:
    """Incomplete detection or a BLOCK finding or flag: the request ends in BLOCK."""
    if not analysis.complete:
        return True
    findings = [*analysis.raw, *analysis.resolved]
    return strongest_action(findings, analysis.flags, policy) is Action.BLOCK


def _analyse(
    text: str, incoming: frozenset[str], policy: PolicySnapshot, detector: LocalClassifier
) -> _TextAnalysis:
    # Rule scan of the text and of its neutral view: forged placeholder-shaped tokens hide nothing.
    findings = scan_rules(text, policy)
    result = detector.classify(text, ClassificationContext(direction=Direction.INPUT))
    valid = detector_findings_valid(result.findings, len(text))
    if valid:
        findings.extend(result.findings)
    # R-17-02: incoming placeholders (issuable tokens only) are no findings and stay unchanged.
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
