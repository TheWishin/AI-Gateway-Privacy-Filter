"""Egress recheck (ticket D1-05, owner: team B). Frozen signature (D1-02)."""

from __future__ import annotations

from collections.abc import Sequence

from gw_privacy._findings import (
    PlaceholderSpans,
    check_bounds,
    detector_findings_valid,
    known_tokens,
    scan_rules,
)
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import (
    Action,
    ClassificationContext,
    Direction,
    PolicySnapshot,
)


def recheck_egress(
    texts: Sequence[str],
    known_placeholders: frozenset[str],
    policy: PolicySnapshot,
    detector: LocalClassifier | None = None,
) -> Action:
    """Scan the rebuilt payload texts again (INV-06).

    Returns ALLOW only if no finding remains outside known placeholders; otherwise BLOCK.
    Any exception inside counts as BLOCK. Must be called on the exact texts that are sent.
    Findings of an entity type the policy allows (ALLOW) are not transformed by design and do
    not count; document flags count unless their class is allowed. Only placeholders the gateway
    can issue (labels from ``PLACEHOLDER_LABEL``) count as known, whatever the caller passes.
    """
    try:
        if isinstance(texts, str):
            raise TypeError("texts must be a sequence of texts")
        known = known_tokens(known_placeholders)
        for text in texts:
            if not _text_is_clean(text, known, policy, detector):
                return Action.BLOCK
    except Exception:  # noqa: BLE001 - fail closed (INV-02); the error carries no text
        return Action.BLOCK
    return Action.ALLOW


def _text_is_clean(
    text: str,
    known: frozenset[str],
    policy: PolicySnapshot,
    detector: LocalClassifier | None,
) -> bool:
    findings = scan_rules(text, policy)
    if detector is not None:
        result = detector.classify(text, ClassificationContext(direction=Direction.INPUT))
        if not result.complete or not detector_findings_valid(result.findings, len(text)):
            return False
        if any(policy.action_for_class(flag) is not Action.ALLOW for flag in result.flags):
            return False
        findings.extend(result.findings)
    check_bounds(findings, len(text))
    remaining = PlaceholderSpans(text, known).without_contained(findings)
    return all(policy.action_for(finding.entity) is Action.ALLOW for finding in remaining)
