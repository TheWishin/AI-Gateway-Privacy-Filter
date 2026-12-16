"""Health endpoints (D1-01 live; D1-10 extends ready). No configuration details.

Ready needs stores, provider registry and detector, a readable database, the classifier runtime
(if any) and the privacy canary: fixed synthetic texts through the request check, cached
(``gateway.application.readiness``). Without a canary the answer is 503 (fail closed).
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from starlette.requests import Request

from gateway.api.schemas.common import HealthStatus

router = APIRouter()


@router.get("/health/live", response_model=HealthStatus)
def live() -> HealthStatus:
    return HealthStatus(status="ok")


@router.get("/health/ready", response_model=HealthStatus)
def ready(request: Request) -> JSONResponse:
    services = getattr(request.app.state, "services", None)
    ok = (
        services is not None
        and services.stores is not None
        and services.providers is not None
        and services.detector is not None
        and services.stores.ping()
        and (services.classifier_ready is None or services.classifier_ready())
        and services.privacy_ready is not None
        and services.privacy_ready()
    )
    status = HealthStatus(status="ok" if ok else "unavailable")
    return JSONResponse(status.model_dump(), status_code=200 if ok else 503)
