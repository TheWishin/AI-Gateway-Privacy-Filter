"""Pydantic validation without echoing input (ST-API-06, finding F-API "422 echoes input")."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ValidationError

from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

_SAFE_PARAM = re.compile(r"(/[a-z0-9_]+)*")


def _reason_and_param(exc: ValidationError) -> tuple[ErrorReason, str | None]:
    first = exc.errors(include_input=False, include_url=False, include_context=False)[0]
    kind = first.get("type", "")
    loc = first.get("loc", ())
    if kind == "extra_forbidden":
        # The key is client-controlled: never echo it.
        return ErrorReason.UNKNOWN_FIELD, None
    param = "/" + "/".join(str(part) for part in loc) if loc else None
    if param is not None and _SAFE_PARAM.fullmatch(param) is None:
        param = None
    if kind in {"too_long", "too_short", "less_than_equal", "greater_than_equal"}:
        return ErrorReason.LIMIT_EXCEEDED, param
    if kind in {"literal_error"} and param in {"/stream", "/response_format/type"}:
        return ErrorReason.UNSUPPORTED_FEATURE, param
    return ErrorReason.INVALID_VALUE, param


def validate_model[M: BaseModel](model: type[M], data: Any) -> M:
    """Validate parsed JSON against ``model``; map errors to 400 ``INVALID_REQUEST``."""
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        reason, param = _reason_and_param(exc)
        details: dict[str, object] = {}
        if param:
            details["param"] = param
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=reason, details=details) from None
