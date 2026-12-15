"""Control plane routes (ticket D1-10). Frozen: module path and ``router`` name (D1-02).

D1-10 adds ``/api/v1/me``, policies, audit, usage, service accounts, keys and provider
configs; use cases live in ``gateway.application.control``.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()
