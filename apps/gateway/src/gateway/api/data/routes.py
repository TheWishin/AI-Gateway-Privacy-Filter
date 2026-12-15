"""Data plane routes (ticket D1-08). Frozen: module path and ``router`` name (D1-02).

D1-08 adds ``POST /v1/chat/completions``, ``GET /v1/models`` and
``POST /api/v1/privacy/preview`` here; use cases live in ``gateway.application.data``.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()
