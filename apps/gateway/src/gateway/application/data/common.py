"""Steps shared by the data plane use cases (D1-08).

The privacy core is called through its modules (``pipeline.inspect``, ``policy.parse_policy``)
so that tests can replace them. Log lines carry the request id, stable codes and exception
type names only, never messages, texts or values (INV-14).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from gw_privacy import budget as classifier_budget
from gw_privacy import pipeline
from gw_privacy import policy as policy_engine
from gw_privacy.budget import BUDGET_EXHAUSTED, SKIPPED, BudgetedClassifier
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import Action, BlockReason, DataClass, InspectionResult, PolicySnapshot

from gateway.application.services import Services
from gateway.domain.providers import ProviderRegistry
from gateway.domain.stores import Stores
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

logger = logging.getLogger("gateway.data")

PRIVACY_DECISION_HEADER: Final = "X-Privacy-Decision"
POLICY_VERSION_HEADER: Final = "X-Policy-Version"
CACHE_CONTROL_HEADER: Final = "Cache-Control"
NO_STORE: Final = "no-store"

_DATA_CLASS_NAMES: Final = frozenset(item.value for item in DataClass)

#: Reason codes of an incomplete detector result that may reach a log line (review of PR #47,
#: F6): those of the classifier budget (``gw_privacy.budget``), of the Ollama adapter
#: (``gw_inference.ollama``), of the output contract the adapter applies to the model answer
#: (``gw_privacy.classifier_contract``) and of the heuristic. All are fixed identifiers; no
#: model output reaches a code. Any other code is logged as ``OTHER``.
DETECTION_REASON_CODES: Final = frozenset(
    {
        BUDGET_EXHAUSTED,
        SKIPPED,
        "CLASSIFIER_BUSY",
        "TIMEOUT",
        "UNAVAILABLE",
        "HTTP_ERROR",
        "RESPONSE_INVALID",
        "MODEL_MISSING",
        "MODEL_PIN_MISMATCH",
        "INPUT_TOO_LONG",
        "INPUT_NOT_ANALYZABLE",
        "ENVELOPE_INCOMPLETE",
        "OUTPUT_LIMIT_REACHED",
        "CONTEXT_EXHAUSTED",
        "FINISH_REASON_UNKNOWN",
        "ADAPTER_FAULT",
        "HEURISTIC_FAULT",
        # gw_privacy.classifier_contract
        "VALIDATOR_FAULT",
        "OUTPUT_EMPTY",
        "ENCODING_INVALID",
        "OUTPUT_TOO_LARGE",
        "DEPTH_EXCEEDED",
        "JSON_TRUNCATED",
        "JSON_INVALID",
        "ROOT_NOT_OBJECT",
        "SCHEMA_VERSION_MISMATCH",
        "STATUS_INVALID",
        "STATUS_NOT_COMPLETE",
        "DUPLICATE_KEY",
        "FIELD_UNKNOWN",
        "FIELD_MISSING",
        "FLAGS_INVALID",
        "LIMIT_EXCEEDED",
        "FLAG_UNKNOWN",
        "FLAG_DUPLICATE",
        "ENTITIES_INVALID",
        "ENTITY_INVALID",
        "TYPE_UNKNOWN",
        "QUOTE_INVALID",
        "LIMIT_SATURATED",
        "ENTITY_DUPLICATE",
        "ENTITY_CONFLICT",
        "UNRESOLVABLE_SPAN",
        "TOO_MANY_OCCURRENCES",
    }
)
#: Logged instead of a reason code outside ``DETECTION_REASON_CODES``.
OTHER_REASON: Final = "OTHER"


class PrivacyCoreError(Exception):
    """The privacy core returned something outside its contract. Carries no content."""


@dataclass(frozen=True, slots=True)
class Components:
    """Components a data plane request needs; all present or the request fails closed."""

    stores: Stores
    providers: ProviderRegistry
    detector: LocalClassifier


@dataclass(frozen=True, slots=True)
class StageResult:
    """Decision and non-zero category counts of one check stage (input or output)."""

    decision: Action
    category_counts: Mapping[str, int]


def unavailable(
    *,
    dispatched: bool = False,
    stage: str | None = None,
    reason: ErrorReason | None = None,
    headers: Mapping[str, str] | None = None,
) -> GatewayError:
    """503 PRIVACY_UNAVAILABLE with enumerable details only."""
    details: dict[str, object] = {"provider_dispatched": dispatched}
    if stage is not None:
        details["stage"] = stage
    return GatewayError(
        ErrorCode.PRIVACY_UNAVAILABLE, reason=reason, details=details, headers=headers
    )


def log_failure(
    event: str,
    request_id: str,
    error: BaseException | None = None,
    *,
    reason: str | None = None,
    block_reason: str | None = None,
) -> None:
    """One error line without content: event name, request id, exception type, an enumerable
    reason code and block reason. Never the exception message (it may carry text)."""
    extra: dict[str, object] = {"request_id": request_id}
    if error is not None:
        extra["error_type"] = type(error).__name__
    if reason is not None:
        extra["reason"] = reason
    if block_reason is not None:
        extra["block_reason"] = block_reason
    logger.error(event, extra=extra)


def log_check_unavailable(
    event: str,
    request_id: str,
    *,
    block_reason: BlockReason | None,
    detector: LocalClassifier,
) -> None:
    """The line for a 503 of the input or output check after a BLOCK that is no policy block
    (``input_check_unavailable`` or ``output_check_unavailable``, review of PR #47, F6).

    ``reason``: code of the first incomplete classifier result of the request, as the budgeted
    view of the request saw it (``BUDGET_EXHAUSTED``, ``SKIPPED``, ``CLASSIFIER_BUSY``,
    ``TIMEOUT`` and so on), from the fixed set ``DETECTION_REASON_CODES``, else ``OTHER``;
    absent without a budgeted view (heuristic) or without an incomplete result.
    ``block_reason``: the block reason of the stage (``DETECTION_INCOMPLETE``,
    ``EGRESS_RECHECK`` and so on). Codes only, never text or request content."""
    # Through the module: tests replace ``BudgetedClassifier`` in this module by a factory.
    budgeted = classifier_budget.BudgetedClassifier
    reason = detector.reason if isinstance(detector, budgeted) else None
    if reason is not None and reason not in DETECTION_REASON_CODES:
        reason = OTHER_REASON
    block = block_reason.value if isinstance(block_reason, BlockReason) else None
    log_failure(event, request_id, reason=reason, block_reason=block)


def require_components(services: Services) -> Components:
    """All of stores, provider registry and detector, else 503 (never skip a step).

    Called once per request. With the ollama classifier the detector is a budgeted view for
    this request only (dos-limits-02): one time budget for all of its classifier calls, no
    further call once the outcome is BLOCK. The heuristic detector is used as it is.
    """
    if services.stores is None or services.providers is None or services.detector is None:
        raise unavailable()
    detector = services.detector
    if services.settings.classifier == "ollama":
        detector = BudgetedClassifier(
            detector, services.settings.classifier_deadline_s, clock=time.monotonic
        )
    return Components(stores=services.stores, providers=services.providers, detector=detector)


def privacy_headers(*, version_ref: str, decision: Action | None = None) -> dict[str, str]:
    """``X-Policy-Version`` (opaque), ``Cache-Control: no-store`` and, once a privacy decision
    was reached, ``X-Privacy-Decision`` with the lower-case API value."""
    headers = {POLICY_VERSION_HEADER: version_ref, CACHE_CONTROL_HEADER: NO_STORE}
    if decision is not None:
        headers[PRIVACY_DECISION_HEADER] = decision.api_value
    return headers


def category_counts(counts: Mapping[DataClass, int] | Mapping[str, int]) -> dict[str, int]:
    """Non-zero counts keyed by data class name. Unknown classes or invalid counts violate the
    core contract and raise ``PrivacyCoreError`` (callers fail closed)."""
    result: dict[str, int] = {}
    for key, value in counts.items():
        name = str(key)
        if name not in _DATA_CLASS_NAMES or isinstance(value, bool) or not isinstance(value, int):
            raise PrivacyCoreError("invalid category counts")
        if value < 0:
            raise PrivacyCoreError("invalid category counts")
        if value > 0:
            result[name] = value
    return result


def merge_counts(*parts: Mapping[str, int]) -> dict[str, int]:
    merged: dict[str, int] = {}
    for part in parts:
        for name, value in part.items():
            merged[name] = merged.get(name, 0) + value
    return merged


def load_policy(stores: Stores, request_id: str) -> PolicySnapshot:
    """Load the active policy version once for this request (INV-30). Any failure -> 503."""
    try:
        stored = stores.policies.active()
    except Exception as exc:  # noqa: BLE001 - fail closed on every store error
        log_failure("policy_unavailable", request_id, exc)
        raise unavailable() from None
    if stored is None:
        log_failure("policy_missing", request_id)
        raise unavailable(reason=ErrorReason.NO_ACTIVE_POLICY)
    try:
        snapshot = policy_engine.parse_policy(
            stored.definition, policy_id=stored.policy_id, version=stored.version
        )
    except Exception as exc:  # noqa: BLE001 - PolicyError or a defect: both fail closed
        log_failure("policy_invalid", request_id, exc)
        raise unavailable() from None
    if not isinstance(snapshot, PolicySnapshot) or snapshot.version != stored.version:
        log_failure("policy_invalid", request_id)
        raise unavailable()
    return snapshot


def inspect_texts(
    texts: Sequence[str],
    snapshot: PolicySnapshot,
    detector: LocalClassifier,
    request_id: str,
) -> tuple[InspectionResult, StageResult]:
    """Run ``pipeline.inspect`` and check its result against the I-4 contract.

    Exceptions and contract violations end in 503 before any provider contact.
    """
    headers = privacy_headers(version_ref=snapshot.version_ref)
    try:
        result = pipeline.inspect(texts, snapshot, detector)
        if not isinstance(result, InspectionResult) or not isinstance(result.decision, Action):
            raise PrivacyCoreError("unexpected inspection result")
        stage = StageResult(
            decision=result.decision, category_counts=category_counts(result.category_counts)
        )
        if result.decision is not Action.BLOCK and (
            not result.detection_complete
            or result.transformed_texts is None
            or len(result.transformed_texts) != len(texts)
            or not all(isinstance(text, str) for text in result.transformed_texts)
        ):
            raise PrivacyCoreError("transformed texts do not match the request")
    except Exception as exc:  # noqa: BLE001 - every failure of the check blocks (INV-02)
        log_failure("input_check_failed", request_id, exc)
        raise unavailable(stage="input", headers=headers) from None
    return result, stage


def input_block_error(
    result: InspectionResult, stage: StageResult, snapshot: PolicySnapshot
) -> GatewayError:
    """BlockReason POLICY -> 403 POLICY_BLOCKED; every other reason -> 503."""
    if result.block_reason is BlockReason.POLICY:
        return GatewayError(
            ErrorCode.POLICY_BLOCKED,
            reason=ErrorReason.POLICY_RULE,
            details={
                "stage": "input",
                "category_counts": dict(stage.category_counts),
                "provider_dispatched": False,
            },
            headers=privacy_headers(version_ref=snapshot.version_ref, decision=Action.BLOCK),
        )
    return unavailable(stage="input", headers=privacy_headers(version_ref=snapshot.version_ref))
