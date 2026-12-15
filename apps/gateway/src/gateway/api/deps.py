"""Authentication dependencies (ticket D1-10, owner: team A). Frozen signatures (D1-02).

Until D1-10 lands, every dependency rejects (fail closed). Data plane tests override them with
``app.dependency_overrides``.
"""

from __future__ import annotations

from starlette.requests import Request

from gateway.domain.auth import Principal
from gateway.platform.errors import ErrorCode, GatewayError


def data_plane_principal(request: Request) -> Principal:
    """Data plane: ``Authorization: Bearer <gateway key>`` or demo session cookie plus
    ``X-CSRF-Token`` (ADR-010). Raises 401 UNAUTHENTICATED or 403 FORBIDDEN (CSRF)."""
    raise GatewayError(ErrorCode.UNAUTHENTICATED, headers={"WWW-Authenticate": "Bearer"})


def admin_principal(request: Request) -> Principal:
    """Control plane reads: demo session cookie only; API keys are refused (API-ABW-05)."""
    raise GatewayError(ErrorCode.UNAUTHENTICATED)


def admin_mutation_principal(request: Request) -> Principal:
    """Control plane mutations: session cookie plus valid ``X-CSRF-Token``."""
    raise GatewayError(ErrorCode.UNAUTHENTICATED)
