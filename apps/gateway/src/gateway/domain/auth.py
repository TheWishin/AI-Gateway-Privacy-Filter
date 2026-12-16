"""Authenticated principal (frozen with D1-02)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Principal:
    """Who calls. ``api_key``: service account via gateway key; ``session``: demo admin."""

    kind: Literal["api_key", "session"]
    actor_ref: str
    key_id: str | None = None
