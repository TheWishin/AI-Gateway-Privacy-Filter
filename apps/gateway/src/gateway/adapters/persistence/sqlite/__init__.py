"""SQLite store (ticket D1-09, owner: team A). Frozen factory signature (D1-02).

Schema: docs/architecture/datenmodell-und-mandantentrennung.md section 13 (D1 sub-model),
SQLAlchemy Core, ``create_all`` plus ``schema_version`` table (ADR-023 AB-1).
"""

from __future__ import annotations

from gateway.domain.stores import Stores
from gateway.platform.config import Settings


def build_stores(settings: Settings) -> Stores:
    """Open (or create) the database at ``settings.database_path``, create the schema, seed the
    default policy version 1 (active), the demo service account and the demo provider config."""
    raise NotImplementedError("D1-09")
