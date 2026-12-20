"""ASGI middleware: host allowlist, request id, security headers, minimal access log,
last-resort error envelope (D1-01).

The access log contains method, route template, status, duration and request id only. Never
paths with values, query strings, headers or bodies. A client that closes the connection while
its request is read adds one line ``client_disconnected`` with the request id only.
"""

from __future__ import annotations

import logging
import secrets
import time
from collections.abc import MutableMapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Final

from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from gateway.platform.errors import HTTP_STATUS, ErrorCode, ErrorReason, error_body
from gateway.platform.hosts import LOOPBACK_HOSTS, host_allowed

logger = logging.getLogger("gateway.access")
error_logger = logging.getLogger("gateway.errors")

REQUEST_ID_HEADER: Final = "X-Request-Id"

#: CSP of ADR-010: only own origin, no inline script or style, no framing.
CONTENT_SECURITY_POLICY: Final = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
    "form-action 'self'; object-src 'none'"
)

SECURITY_HEADERS: Final = (
    (b"content-security-policy", CONTENT_SECURITY_POLICY.encode()),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), interest-cohort=()"),
    (b"cache-control", b"no-store"),
    # No DNS lookups for link targets before a click (ux-konzept.md 7.2, links to lelu.one).
    (b"x-dns-prefetch-control", b"off"),
)


def new_request_id() -> str:
    """``req_`` plus 32 random alphanumerics (matches ``RequestId`` of the contract)."""
    return "req_" + secrets.token_hex(16)


def request_id_of(scope: MutableMapping[str, Any]) -> str:
    state = scope.setdefault("state", {})
    rid = state.get("request_id")
    if not isinstance(rid, str):
        rid = new_request_id()
        state["request_id"] = rid
    return rid


def response_headers(request_id: str) -> dict[str, str]:
    """Request id and security headers as a plain mapping, for responses that are sent outside
    ``GatewayMiddleware`` (Starlette's outermost error middleware)."""
    headers = {name.decode(): value.decode() for name, value in SECURITY_HEADERS}
    headers[REQUEST_ID_HEADER] = request_id
    return headers


def _error_origin(exc: BaseException) -> str:
    """``file.py:line:function`` of the innermost frame. Code location only, never the
    exception message or local values (they can hold request content)."""
    tb = exc.__traceback__
    if tb is None:
        return "unknown"
    while tb.tb_next is not None:
        tb = tb.tb_next
    code = tb.tb_frame.f_code
    return f"{Path(code.co_filename).name}:{tb.tb_lineno}:{code.co_name}"


def _log_failure(request_id: str, error_type: str, error_origin: str) -> None:
    error_logger.error(
        "unexpected_error",
        extra={"request_id": request_id, "error_type": error_type, "error_origin": error_origin},
    )


def log_unexpected_error(request_id: str, exc: BaseException) -> None:
    """The only log line for an unexpected exception: type and code location, no message, no
    traceback (``exc_info`` would print the message)."""
    _log_failure(request_id, type(exc).__name__, _error_origin(exc))


class _ClientGone(Enum):
    """Result of ``GatewayMiddleware._call_app`` when the connection was gone before the app
    began its answer. Usually the client went away (closed tab, timeout, lost network); uvicorn
    also closes the connection after rejecting malformed request data with its own 400."""

    DISCONNECTED = "disconnected"


@dataclass(slots=True)
class _Exchange:
    """What ``GatewayMiddleware`` has seen of one request so far."""

    #: Status of the answer begun so far, by the app or by the middleware itself; 0 while there
    #: is none.
    status: int = 0
    #: ``receive`` returned ``http.disconnect`` before any answer began, so the connection was
    #: gone (see ``_ClientGone``). Usually a body read sees this; Starlette's disconnect listener
    #: of a file or streamed answer can too. Once the answer is complete, servers return
    #: ``http.disconnect`` to every further ``receive`` although the client is still there, so
    #: those do not count.
    client_gone: bool = False


def _single_host_header(scope: Scope) -> str | None:
    values = [value for name, value in scope.get("headers", []) if name == b"host"]
    return values[0].decode("latin-1") if len(values) == 1 else None


class GatewayMiddleware:
    """Assigns a server-side request id (client values are ignored), adds security headers to
    every HTTP response and writes one access log line without content.

    Before routing it refuses every request whose ``Host`` header is missing, repeated or not
    one of ``allowed_hosts`` (any port) with 400 ``INVALID_REQUEST``: a page that rebinds its
    own DNS name to 127.0.0.1 must not become a same-origin client of the gateway (ADR-023
    AB-10). The header value is neither logged nor echoed.

    It is also the last resort for exceptions that no handler mapped: it answers 503
    ``PRIVACY_UNAVAILABLE`` itself (with request id and security headers) and does not re-raise.
    Otherwise Starlette's outermost ``ServerErrorMiddleware`` would answer without these headers
    and re-raise, and the server would log the traceback including the exception message.

    A connection that is gone before any answer began, usually because the client went away,
    is no failure of the gateway. It counts as gone only if the server reported the disconnect
    before any answer began (``_Exchange.client_gone``) and the app then ended with Starlette's
    ``ClientDisconnect``, usually from reading the body, raised while no other exception was
    being handled. No answer can reach the client any more, so the middleware sends none, the
    only extra line is ``client_disconnected`` at INFO, and ``request_done`` reports the status
    of the answer begun so far: 0 in this gateway, where nothing reads a body or raises
    ``ClientDisconnect`` after an answer has begun. Every other case is handled as before,
    including a client that goes away once the answer has begun.
    """

    def __init__(self, app: ASGIApp, allowed_hosts: frozenset[str] = LOOPBACK_HOSTS) -> None:
        self.app = app
        self.allowed_hosts = allowed_hosts

    def _host_allowed(self, scope: Scope) -> bool:
        host = _single_host_header(scope)
        return host is not None and host_allowed(host, self.allowed_hosts)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket" and not self._host_allowed(scope):
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = request_id_of(scope)
        started = time.perf_counter()
        exchange = _Exchange()

        async def receive_wrapper() -> Message:
            message = await receive()
            if message["type"] == "http.disconnect" and exchange.status == 0:
                exchange.client_gone = True
            return message

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                exchange.status = message["status"]
                headers = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() not in {b"x-request-id", b"server"}
                    and k.lower() not in {name for name, _ in SECURITY_HEADERS}
                ]
                headers.append((b"x-request-id", rid.encode()))
                headers.extend(SECURITY_HEADERS)
                message["headers"] = headers
            await send(message)

        try:
            if not self._host_allowed(scope):
                logger.warning("host_not_allowed", extra={"request_id": rid})
                await _send_error(
                    scope,
                    receive,
                    send_wrapper,
                    rid,
                    ErrorCode.INVALID_REQUEST,
                    details={"reason": ErrorReason.INVALID_VALUE.value},
                )
                return
            failure = await self._call_app(scope, receive_wrapper, send_wrapper, exchange)
            if failure is _ClientGone.DISCONNECTED:
                logger.info("client_disconnected", extra={"request_id": rid})
            elif failure is not None:
                # Fail closed. Deliberately no re-raise: see the class docstring.
                _log_failure(rid, *failure)
                if exchange.status == 0:
                    await _send_unavailable(scope, receive, send_wrapper, rid)
                # A response that had already started stays incomplete; the server then closes
                # the connection instead of delivering a partial answer as complete.
        finally:
            route = scope.get("route")
            template = getattr(route, "path", None) or "<unmatched>"
            logger.info(
                "request_done",
                extra={
                    "request_id": rid,
                    "method": scope.get("method", ""),
                    "route": template,
                    "status": exchange.status,
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                },
            )

    async def _call_app(
        self, scope: Scope, receive: Receive, send: Send, exchange: _Exchange
    ) -> tuple[str, str] | _ClientGone | None:
        """Run the app; on an exception return its type and code location only.

        ``ClientDisconnect`` comes back as ``_ClientGone.DISCONNECTED`` only if the server also
        reported the disconnect (``exchange.client_gone``). The exception alone proves nothing:
        Starlette raises it when ``receive`` returns ``http.disconnect`` while the app reads the
        body, but from ASGI HTTP 2.4 on also for every ``OSError`` while a ``StreamingResponse``
        is sent, including one of the app's own stream. It must also have arisen while no other
        exception was being handled (``__context__``): code that reads the body in an ``except``
        or ``finally`` block after a real failure must not turn that failure into a disconnect.
        Python sets ``__context__`` each time the exception is raised while another one is being
        handled, so a layer between this middleware and the route that re-raises it that way, as
        Starlette's ``BaseHTTPMiddleware`` and its collapsing task group do, would turn every
        disconnect into a failure (fail closed). The stack has no such layer; every case of
        ``test_client_gone_mid_body_is_no_error`` would show one.

        Nothing is logged inside the ``except`` block: a failing log handler prints the
        exception being handled, message included (``--- Logging error ---``).
        """
        try:
            await self.app(scope, receive, send)
        except Exception as exc:  # noqa: BLE001 - last resort, see the class docstring
            if (
                isinstance(exc, ClientDisconnect)
                and exchange.client_gone
                and exc.__context__ is None
            ):
                return _ClientGone.DISCONNECTED
            return type(exc).__name__, _error_origin(exc)
        return None


async def _send_unavailable(scope: Scope, receive: Receive, send: Send, request_id: str) -> None:
    await _send_error(scope, receive, send, request_id, ErrorCode.PRIVACY_UNAVAILABLE)


async def _send_error(
    scope: Scope,
    receive: Receive,
    send: Send,
    request_id: str,
    code: ErrorCode,
    *,
    details: dict[str, object] | None = None,
) -> None:
    response = JSONResponse(
        error_body(code, request_id, details),
        status_code=HTTP_STATUS[code],
        headers={"x-should-retry": "false"},
    )
    failed_type: str | None = None
    try:
        await response(scope, receive, send)
    except Exception as exc:  # noqa: BLE001 - client gone; nothing left to answer
        failed_type = type(exc).__name__
    if failed_type is not None:
        error_logger.warning(
            "error_response_failed", extra={"request_id": request_id, "error_type": failed_type}
        )
