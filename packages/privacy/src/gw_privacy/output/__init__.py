"""Output check of the provider answer (ticket D1-05, owner: team B). Frozen signature (D1-02).

Rules: ADR-017 R-17-05 to R-17-13.
"""

from __future__ import annotations

from gw_privacy import resolve
from gw_privacy._findings import (
    PlaceholderSpans,
    check_bounds,
    count_by_class,
    detector_findings_valid,
    empty_counts,
    known_tokens,
    scan_rules,
    verify_resolution,
)
from gw_privacy.egress import recheck_egress
from gw_privacy.ports import LocalClassifier
from gw_privacy.rules import NotAnalyzableError
from gw_privacy.types import (
    PLACEHOLDER_PATTERN,
    REDACTED_TOKEN,
    UNKNOWN_PLACEHOLDER_TOKEN,
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    Direction,
    Finding,
    OutputCheckResult,
    PolicySnapshot,
)


def check_output(
    text: str,
    known_placeholders: frozenset[str],
    policy: PolicySnapshot,
    detector: LocalClassifier | None = None,
    *,
    truncated: bool = False,
) -> OutputCheckResult:
    """Check the complete, buffered answer before release.

    Known placeholders stay; invented ones become ``[UNBEKANNT]``; new findings of a BLOCK class
    block the whole answer; other findings become ``[REDACTED]`` (PSEUDONYMIZE -> REDACT); no
    re-identification. ``truncated`` (finish_reason ``length``) also drops the last unfinished
    word (R-17-11). An answer the rule scanner cannot analyse (hidden characters, too long)
    -> BLOCK with ``BlockReason.NOT_ANALYZABLE`` (R-17-13); other exceptions inside -> BLOCK
    with ``BlockReason.INTERNAL_ERROR``.
    """
    try:
        return _check(text, known_placeholders, policy, detector, truncated=truncated)
    except NotAnalyzableError:
        return _blocked(BlockReason.NOT_ANALYZABLE)
    except Exception:  # noqa: BLE001 - fail closed (R-17-13, INV-02); the error carries no text
        return _blocked(BlockReason.INTERNAL_ERROR)


def _check(
    text: str,
    known_placeholders: frozenset[str],
    policy: PolicySnapshot,
    detector: LocalClassifier | None,
    *,
    truncated: bool,
) -> OutputCheckResult:
    # Only issuable tokens are known; any other grammar match becomes [UNBEKANNT] (R-17-07).
    known = known_tokens(known_placeholders)
    if truncated:
        text = drop_unfinished_word(text)
    text, unknown = _replace_invented_placeholders(text, known)

    findings = scan_rules(text, policy)
    flags: list[DataClass] = []
    detection_complete = True
    if detector is not None:
        result = detector.classify(text, ClassificationContext(direction=Direction.OUTPUT))
        valid = detector_findings_valid(result.findings, len(text))
        detection_complete = result.complete and valid
        if valid:
            findings.extend(result.findings)
        # R-17-10: UNKNOWN is not applied to the answer.
        flags = [flag for flag in result.flags if flag is not DataClass.UNKNOWN]

    # R-17-06: findings entirely inside a known placeholder are dropped.
    new_findings = PlaceholderSpans(text, known).without_contained(findings)
    resolved = resolve.resolve_overlaps(new_findings, policy)
    check_bounds(resolved, len(text))
    verify_resolution(new_findings, resolved, policy)

    counts = count_by_class(resolved, flags)
    # R-17-09: the action of the class from the same policy version, PSEUDONYMIZE -> REDACT.
    actions = [_output_action(policy.action_for(finding.entity)) for finding in resolved]
    # A document flag has no span and cannot be redacted: any flag that is not allowed blocks.
    flag_blocks = any(policy.action_for_class(flag) is not Action.ALLOW for flag in flags)
    decision = Action.BLOCK if flag_blocks else Action.strongest(actions)
    if decision is Action.BLOCK:
        return OutputCheckResult(
            decision=Action.BLOCK,
            category_counts=counts,
            placeholders_unknown=unknown,
            block_reason=BlockReason.POLICY,
        )
    if not detection_complete:
        return _blocked(BlockReason.DETECTION_INCOMPLETE)

    redactions = [
        finding
        for finding, action in zip(resolved, actions, strict=True)
        if action is Action.REDACT
    ]
    released = _redact(text, redactions)
    # Independent rule recheck of the exact text that is released (defence in depth).
    if recheck_egress([released], known, policy) is not Action.ALLOW:
        return _blocked(BlockReason.INTERNAL_ERROR)
    return OutputCheckResult(
        decision=decision,
        text=released,
        category_counts=counts,
        placeholders_unknown=unknown,
    )


def drop_unfinished_word(text: str) -> str:
    """Remove the trailing piece of text that is not terminated by whitespace (R-17-11)."""
    index = len(text)
    while index > 0 and not text[index - 1].isspace():
        index -= 1
    return text[:index]


def _replace_invented_placeholders(text: str, known: frozenset[str]) -> tuple[str, int]:
    """Replace grammar matches outside ``known`` by ``[UNBEKANNT]`` (R-17-07)."""
    unknown = 0
    pieces: list[str] = []
    position = 0
    for match in PLACEHOLDER_PATTERN.finditer(text):
        if match.group(0) in known:
            continue
        pieces.append(text[position : match.start()])
        pieces.append(UNKNOWN_PLACEHOLDER_TOKEN)
        position = match.end()
        unknown += 1
    pieces.append(text[position:])
    return "".join(pieces), unknown


def _redact(text: str, findings: list[Finding]) -> str:
    pieces: list[str] = []
    position = 0
    for finding in sorted(findings, key=lambda item: (item.start, item.end)):
        pieces.append(text[position : finding.start])
        pieces.append(REDACTED_TOKEN)
        position = finding.end
    pieces.append(text[position:])
    return "".join(pieces)


def _output_action(action: Action) -> Action:
    return Action.REDACT if action is Action.PSEUDONYMIZE else action


def _blocked(reason: BlockReason) -> OutputCheckResult:
    return OutputCheckResult(
        decision=Action.BLOCK, category_counts=empty_counts(), block_reason=reason
    )
