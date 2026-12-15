"""Exception handlers: every error becomes the envelope of section 06 (D1-02).

No handler ever puts exception messages, validation input or upstream text into a response or
a log line. ``x-should-retry: false`` stops OpenAI-compatible SDKs from retrying on their own.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request

from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError, error_body
from gateway.platform.middleware import request_id_of

logger = logging.getLogger("gateway.errors")


def error_response(
    request: Request,
    code: ErrorCode,
    *,
    status: int,
    details: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    rid = request_id_of(request.scope)
    merged = {"x-should-retry": "false", **(headers or {})}
    return JSONResponse(error_body(code, rid, details), status_code=status, headers=merged)


async def _gateway_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, GatewayError):
        return await _unexpected_error(request, exc)
    return error_response(
        request, exc.code, status=exc.status, details=exc.body_details(), headers=exc.headers
    )


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    # FastAPI-level validation (path and query parameters). Never echo input or location.
    return error_response(
        request,
        ErrorCode.INVALID_REQUEST,
        status=400,
        details={"reason": ErrorReason.INVALID_VALUE.value},
    )


_HTTP_STATUS_CODES: dict[int, ErrorCode] = {
    401: ErrorCode.UNAUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.INVALID_REQUEST,
    413: ErrorCode.PAYLOAD_TOO_LARGE,
    429: ErrorCode.RATE_LIMITED,
}


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    status = exc.status_code if isinstance(exc, StarletteHTTPException) else 400
    code = _HTTP_STATUS_CODES.get(status)
    if code is None:
        return error_response(request, ErrorCode.INVALID_REQUEST, status=400)
    return error_response(request, code, status=status)


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Fail closed: nothing is passed through. Log the type only, never the message.
    logger.error(
        "unexpected_error",
        extra={"request_id": request_id_of(request.scope), "error_type": type(exc).__name__},
    )
    return error_response(request, ErrorCode.PRIVACY_UNAVAILABLE, status=503)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(GatewayError, _gateway_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
