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
from gateway.platform.middleware import log_unexpected_error, request_id_of, response_headers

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
    415: ErrorCode.INVALID_REQUEST,
    429: ErrorCode.RATE_LIMITED,
}

#: Headers of an ``HTTPException`` that reach the client. They are set by server code (router,
#: static files, auth), never from input; everything else is dropped.
_FORWARDED_HEADERS = frozenset({"allow", "retry-after", "www-authenticate"})


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):
        return await _unexpected_error(request, exc)
    headers = {
        name: value
        for name, value in (exc.headers or {}).items()
        if name.lower() in _FORWARDED_HEADERS
    }
    if exc.status_code >= 500:
        # A server-side failure is never reported as a client error: fail closed with 503.
        logger.error(
            "http_server_error",
            extra={"request_id": request_id_of(request.scope), "status": exc.status_code},
        )
        return error_response(request, ErrorCode.PRIVACY_UNAVAILABLE, status=503, headers=headers)
    code = _HTTP_STATUS_CODES.get(exc.status_code)
    if code is None:
        return error_response(request, ErrorCode.INVALID_REQUEST, status=400, headers=headers)
    return error_response(request, code, status=exc.status_code, headers=headers)


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Fail closed: nothing is passed through. Log the type only, never the message.
    # Normally ``GatewayMiddleware`` answers unexpected exceptions itself. This handler also
    # runs in Starlette's outermost error middleware, outside ``GatewayMiddleware``, so it sets
    # the request id and security headers on its own.
    rid = request_id_of(request.scope)
    log_unexpected_error(rid, exc)
    return error_response(
        request, ErrorCode.PRIVACY_UNAVAILABLE, status=503, headers=response_headers(rid)
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(GatewayError, _gateway_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
