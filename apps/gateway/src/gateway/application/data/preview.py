"""Use case ``POST /api/v1/privacy/preview`` (D1-08; Master v0.2 section 06, INV-12).

Same policy snapshot and ``pipeline.inspect`` as the chat path, but no provider port: the
model alias is checked against ``ProviderRegistry.routes()`` only, ``resolve`` (which hands
out a port) is never called. Nothing is persisted and nothing of the text is audited or
logged. A policy block is a regular result; a technical failure of the check is 503.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from gw_privacy.types import Action, BlockReason

from gateway.application.data.common import (
    Components,
    inspect_texts,
    load_policy,
    log_check_unavailable,
    log_failure,
    privacy_headers,
    require_components,
    unavailable,
)
from gateway.application.services import Services
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError


@dataclass(frozen=True, slots=True)
class PreviewResult:
    decision: Action
    category_counts: Mapping[str, int]
    #: ``None`` when the decision is BLOCK.
    transformed_text: str | None = field(repr=False)
    detector: str
    policy_version: str


def ensure_alias_approved(components: Components, alias: str, request_id: str) -> None:
    """Same answer as the chat path for unknown or unusable aliases, without a port."""
    try:
        approved = {route.alias for route in components.providers.routes()}
    except Exception as exc:  # noqa: BLE001 - registry defect: fail closed
        log_failure("routes_unavailable", request_id, exc)
        raise unavailable() from None
    if alias not in approved:
        raise GatewayError(ErrorCode.FORBIDDEN, reason=ErrorReason.MODEL_NOT_APPROVED)


def preview_privacy(services: Services, request_id: str, model: str, text: str) -> PreviewResult:
    """Inspect one text. Raises ``GatewayError``; never contacts a provider."""
    try:
        return _preview(services, request_id, model, text)
    except GatewayError:
        raise
    except Exception as exc:  # noqa: BLE001 - unknown defect: fail closed without details
        log_failure("preview_failed", request_id, exc)
        raise unavailable() from None


def _preview(services: Services, request_id: str, model: str, text: str) -> PreviewResult:
    components = require_components(services)
    ensure_alias_approved(components, model, request_id)
    snapshot = load_policy(components.stores, request_id)
    inspection, stage = inspect_texts([text], snapshot, components.detector, request_id)
    if inspection.decision is Action.BLOCK:
        if inspection.block_reason is not BlockReason.POLICY:
            log_check_unavailable(
                "input_check_unavailable",
                request_id,
                block_reason=inspection.block_reason,
                detector=components.detector,
            )
            raise unavailable(
                stage="input", headers=privacy_headers(version_ref=snapshot.version_ref)
            )
        transformed: str | None = None
    else:
        texts = inspection.transformed_texts
        if texts is None or len(texts) != 1:  # checked by inspect_texts; defence in depth
            raise unavailable(
                stage="input", headers=privacy_headers(version_ref=snapshot.version_ref)
            )
        transformed = texts[0]
    return PreviewResult(
        decision=inspection.decision,
        category_counts=stage.category_counts,
        transformed_text=transformed,
        detector=inspection.detector or components.detector.label,
        policy_version=snapshot.version_ref,
    )
