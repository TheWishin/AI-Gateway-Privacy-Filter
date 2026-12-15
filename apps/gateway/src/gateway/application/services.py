"""Service container handed to the API layer (frozen with D1-02).

Built once by ``gateway.bootstrap``. A component that is not available is ``None``; every use
case that needs it must fail closed (503 PRIVACY_UNAVAILABLE), never skip it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from gw_privacy.ports import LocalClassifier

from gateway.application.control.state import ControlPlaneState
from gateway.domain.providers import ProviderRegistry
from gateway.domain.stores import ProviderSecretStore, Stores
from gateway.platform.config import Settings


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class Services:
    settings: Settings
    secrets: ProviderSecretStore
    stores: Stores | None = None
    providers: ProviderRegistry | None = None
    detector: LocalClassifier | None = None
    clock: Callable[[], datetime] = field(default=utc_now)
    #: D1-10: demo admin sessions, login throttling, cursor key (process memory only).
    control: ControlPlaneState = field(default_factory=ControlPlaneState)
