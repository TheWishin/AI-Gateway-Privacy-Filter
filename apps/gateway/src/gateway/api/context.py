"""Request context accessors for route handlers (foundation, D1-02)."""

from __future__ import annotations

from typing import cast

from starlette.requests import Request

from gateway.application.services import Services
from gateway.platform.errors import ErrorCode, GatewayError
from gateway.platform.middleware import request_id_of


def get_services(request: Request) -> Services:
    services = getattr(request.app.state, "services", None)
    if services is None:
        raise GatewayError(ErrorCode.PRIVACY_UNAVAILABLE)
    return cast(Services, services)


def get_request_id(request: Request) -> str:
    return request_id_of(request.scope)
