"""Login and logout (ticket D1-10, proposal of ADR-010). Frozen: ``router`` name (D1-02).

``POST /api/v1/auth/login`` and ``POST /api/v1/auth/logout``.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()
