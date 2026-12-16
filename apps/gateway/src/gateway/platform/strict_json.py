"""Strict JSON reading for request bodies (ST-API-06, policy schema R5).

FastAPI and Pydantic silently accept duplicate keys (last one wins). Every JSON body in the
gateway is therefore read with ``read_json_body``: size limit before parsing, UTF-8 only,
duplicate keys, non-finite numbers (``NaN``, ``Infinity``, ``1e999``), lone surrogates
(``\\ud800``) and overly deep nesting rejected.
"""

from __future__ import annotations

import json
import math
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


class _TooDeepError(ValueError):
    pass


class _InvalidTextError(ValueError):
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


def _finite_float(literal: str) -> float:
    # ``1e999`` parses to ``inf``: as invalid as the ``Infinity`` constant.
    value = float(literal)
    if not math.isfinite(value):
        raise _InvalidConstantError
    return value


def _check_text(text: str) -> None:
    # ``\ud800`` escapes yield lone surrogates: not valid text, and every later UTF-8
    # encoding (response, provider payload) would fail with 503 instead of a clean 400.
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise _InvalidTextError from None


def _check_tree(value: Any, containers: int = 0) -> None:
    """Reject more than ``MAX_DEPTH`` nested containers and strings that are not valid text."""
    if isinstance(value, str):
        _check_text(value)
    elif isinstance(value, dict | list):
        if containers >= MAX_DEPTH:
            raise _TooDeepError
        if isinstance(value, dict):
            for key, item in value.items():
                _check_text(key)
                _check_tree(item, containers + 1)
        else:
            for item in value:
                _check_tree(item, containers + 1)


def parse_strict_json(raw: bytes) -> Any:
    """Parse ``raw`` strictly. Raises ``GatewayError(INVALID_REQUEST)`` without echoing input."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON) from exc
    try:
        value = json.loads(
            text,
            object_pairs_hook=_reject_duplicates,
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
    except _DuplicateKeyError as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.DUPLICATE_KEY) from exc
    except (_InvalidConstantError, ValueError, RecursionError) as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON) from exc
    try:
        _check_tree(value)
    except _TooDeepError as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.LIMIT_EXCEEDED) from exc
    except _InvalidTextError as exc:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON) from exc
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


def _is_json_utf8(content_type: str) -> bool:
    """``application/json``, optionally with ``charset=utf-8``; any other charset is refused
    because the body is always decoded as UTF-8."""
    media_type, *params = content_type.split(";")
    if media_type.strip().lower() != "application/json":
        return False
    for param in params:
        name, _, value = param.partition("=")
        if name.strip().lower() == "charset" and value.strip().strip('"').lower() != "utf-8":
            return False
    return True


def require_json_content_type(request: Request) -> None:
    """415 unless the body is declared as UTF-8 JSON (CS-06). Reads headers only, so a route
    can refuse a form or text post before any other work."""
    if not _is_json_utf8(request.headers.get("content-type", "")):
        raise GatewayError(
            ErrorCode.INVALID_REQUEST, reason=ErrorReason.UNSUPPORTED_FEATURE, status=415
        )


async def read_json_body(request: Request, limit: int = DATA_PLANE_BODY_LIMIT) -> Any:
    """Content type check, size limit, strict parse. Use in every route with a JSON body."""
    require_json_content_type(request)
    raw = await read_limited_body(request, limit)
    if not raw:
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.MALFORMED_JSON)
    return parse_strict_json(raw)
