"""Use case ``GET /v1/models`` (D1-08; Master v0.2 section 06, ST-API-16).

Returns the usable routes of the registry. The API layer exposes aliases only, never the
provider, the upstream model id or an endpoint.
"""

from __future__ import annotations

from collections.abc import Sequence

from gateway.application.data.common import log_failure, unavailable
from gateway.application.services import Services
from gateway.domain.providers import ModelRoute


def list_model_routes(services: Services, request_id: str) -> Sequence[ModelRoute]:
    """Usable routes; registry missing or failing -> 503."""
    providers = services.providers
    if providers is None:
        raise unavailable()
    try:
        return tuple(providers.routes())
    except Exception as exc:  # noqa: BLE001 - registry defect: fail closed
        log_failure("routes_unavailable", request_id, exc)
        raise unavailable() from None
