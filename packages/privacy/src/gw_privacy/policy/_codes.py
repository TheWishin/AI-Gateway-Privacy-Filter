"""Stable ``PolicyError`` codes (UPPER_SNAKE). Codes never carry values or custom terms."""

from __future__ import annotations

from typing import Final

UNSUPPORTED_SCHEMA_VERSION: Final = "UNSUPPORTED_SCHEMA_VERSION"
UNKNOWN_FIELD: Final = "UNKNOWN_FIELD"
MISSING_FIELD: Final = "MISSING_FIELD"
INVALID_TYPE: Final = "INVALID_TYPE"
INVALID_VALUE: Final = "INVALID_VALUE"
LIMIT_EXCEEDED: Final = "LIMIT_EXCEEDED"
UNKNOWN_ENTITY: Final = "UNKNOWN_ENTITY"
DUPLICATE_RULE: Final = "DUPLICATE_RULE"
INVALID_CUSTOM_TERM: Final = "INVALID_CUSTOM_TERM"
PLATFORM_MINIMUM_VIOLATION: Final = "PLATFORM_MINIMUM_VIOLATION"
#: ``decide`` or ``resolve_overlaps`` received no ``PolicySnapshot`` (missing policy).
INVALID_POLICY: Final = "INVALID_POLICY"

POLICY_ERROR_CODES: Final = frozenset(
    {
        UNSUPPORTED_SCHEMA_VERSION,
        UNKNOWN_FIELD,
        MISSING_FIELD,
        INVALID_TYPE,
        INVALID_VALUE,
        LIMIT_EXCEEDED,
        UNKNOWN_ENTITY,
        DUPLICATE_RULE,
        INVALID_CUSTOM_TERM,
        PLATFORM_MINIMUM_VIOLATION,
        INVALID_POLICY,
    }
)
