"""Strict JSON reading for request bodies (ST-API-06, policy schema R5).

FastAPI and Pydantic silently accept duplicate keys (last one wins). Every JSON body in the
gateway is therefore read with ``read_json_body``: size limit before parsing, UTF-8 only,
duplicate keys, ``NaN``/``Infinity`` and overly deep nesting rejected.
"""

from __future__ import annotations

import json
from typing import Any, Final

from starlette.requests import Request

from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

DATA_PLANE_BODY_LIMIT: Final = 64 * 1024
CONTROL_PLANE_BODY_LIMIT: Final = 64 * 1024
MAX_DEPTH: Final = 32


class _DuplicateKeyError(ValueError):
    pass


class _InvalidConstantError(ValueError):
    pass


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKeyError
        result[key] = value
    return result


def _reject_constant(_: str) -> Any:
    raise _InvalidConstantError


def _depth(value: Any, level: int = 0) -> int:
    if level > MAX_DEPTH:
        return level
    if isinstance(value, dict):
        return max((_depth(v, level + 1) for v in value.values()), default=level + 1)
    if isinstance(value, list):
        return max((_depth(v, level + 1) for v in value), default=level + 1)
    return level


def parse_strict_json(raw: bytes) -> Any:
    """Parse ``raw`` strictly. Raises ``GatewayError(INVALID_REQUEST)`` without echoing input."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON) from exc
    try:
        value = json.loads(
            text, object_pairs_hook=_reject_duplicates, parse_constant=_reject_constant
        )
    except _DuplicateKeyError as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.DUPLICATE_KEY) from exc
    except (_InvalidConstantError, ValueError, RecursionError) as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON) from exc
    if _depth(value) > MAX_DEPTH:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.LIMIT_EXCEEDED)
    return value


async def read_limited_body(request: Request, limit: int) -> bytes:
    """Read the body with a hard limit; 413 as soon as it is exceeded (before parsing)."""
    declared = request.headers.get("content-length")
    if declared is not None:
        if not declared.isdigit():
            raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON)
        if int(declared) > limit:
            raise GatewayError(ErrorCode.PAYLOAD_TOO_LARGE, reason=ErrorReason.LIMIT_EXCEEDED)
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise GatewayError(ErrorCode.PAYLOAD_TOO_LARGE, reason=ErrorReason.LIMIT_EXCEEDED)
        chunks.append(chunk)
    return b"".join(chunks)


async def read_json_body(request: Request, limit: int = DATA_PLANE_BODY_LIMIT) -> Any:
    """Content type check, size limit, strict parse. Use in every route with a JSON body."""
    content_type = request.headers.get("content-type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise GatewayError(
            ErrorCode.INVALID_REQUEST, reason=ErrorReason.UNSUPPORTED_FEATURE, status=415
        )
    raw = await read_limited_body(request, limit)
    if not raw:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON)
    return parse_strict_json(raw)
