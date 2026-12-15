"""Default actions and platform minimum (Master v0.2 section 03; D1 decisions in
docs/konzeption/phasentor-1-entscheid.md). Owner: team B (D1-04)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from gw_privacy.types import Action, DataClass, EntityType

DEFAULT_ENTITY_ACTIONS: Final = MappingProxyType(
    {
        EntityType.SECRET: Action.BLOCK,
        EntityType.HIGH_RISK: Action.BLOCK,
        EntityType.CH_AHV: Action.BLOCK,
        EntityType.CONFIDENTIAL: Action.BLOCK,
        EntityType.IBAN: Action.REDACT,
        EntityType.PAYMENT_CARD: Action.REDACT,
        EntityType.EMAIL: Action.PSEUDONYMIZE,
        EntityType.PHONE: Action.PSEUDONYMIZE,
        EntityType.ADDRESS: Action.PSEUDONYMIZE,
        EntityType.IP_ADDRESS: Action.PSEUDONYMIZE,
        EntityType.PERSON: Action.PSEUDONYMIZE,
    }
)

#: Not weakenable, checked on save and on evaluation (INV-31).
PLATFORM_MINIMUM: Final = MappingProxyType(
    {
        DataClass.SECRET: Action.BLOCK,
        DataClass.CH_ID: Action.BLOCK,
        DataClass.HIGH_RISK: Action.BLOCK,
    }
)

POLICY_SCHEMA_VERSION: Final = 2
MAX_CUSTOM_TERMS: Final = 50
CUSTOM_TERM_MIN_LENGTH: Final = 2
CUSTOM_TERM_MAX_LENGTH: Final = 64
DEFAULT_THRESHOLD: Final = 0.5


def default_policy_document() -> dict[str, object]:
    """Policy definition (``schema_version`` 2) that the store creates as version 1."""
    return {
        "schema_version": POLICY_SCHEMA_VERSION,
        "mode": "enforce",
        "route": "external-approved",
        "supported_languages": ["de", "en", "fr"],
        "unknown_language": "block",
        "rules": [
            {"entity": entity.value, "action": action.api_value, "threshold": DEFAULT_THRESHOLD}
            for entity, action in DEFAULT_ENTITY_ACTIONS.items()
        ],
        "custom_terms": [],
        "uncertain": "block",
        "unknown_content": "block",
        "output_mode": "enforce",
    }
