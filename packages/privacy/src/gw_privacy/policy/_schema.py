"""Strict validation of policy definitions (``schema_version`` 2) for ``parse_policy``.

Mirrors ``PolicyDefinition`` in packages/contracts/openapi/gateway-d1.yaml and
docs/design/pipeline/policy/policy-schema.md (R2, R4, R6), plus the D1 rules for custom terms.

* No coercion: ``bool`` is never an integer or a number, floats are only accepted for
  ``threshold``, strings are compared exactly (no case or whitespace normalization).
* The first violation wins, in a fixed order: root type, ``schema_version``, unknown fields,
  missing fields, each field in schema order (rules in list order), platform minimum (INV-31).
* Pointers consist of schema field names and array indices only, so they always match
  ``^(/[a-z0-9_]+)*$``. For an unknown field the pointer names the containing object: field
  names outside the schema are client input and could carry content. Values and custom terms
  never appear in codes, pointers or exception arguments.
* Custom terms: list of at most ``MAX_CUSTOM_TERMS`` strings with ``CUSTOM_TERM_MIN_LENGTH`` to
  ``CUSTOM_TERM_MAX_LENGTH`` code points, without control, format, surrogate, private-use,
  unassigned or line/paragraph separator characters, without leading or trailing whitespace,
  accepted by the normalizer (no variation selectors that can carry hidden bytes, ADR-015 N2:
  the scanner normalizes every term, so such a term would make every scan of the policy fail)
  and unique after NFKC normalization and case folding. Invalid terms are rejected, never
  repaired, because a silently altered term could stop matching.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from gw_privacy.normalize import NormalizationError, normalize
from gw_privacy.policy._codes import (
    DUPLICATE_RULE,
    INVALID_CUSTOM_TERM,
    INVALID_TYPE,
    INVALID_VALUE,
    LIMIT_EXCEEDED,
    MISSING_FIELD,
    PLATFORM_MINIMUM_VIOLATION,
    UNKNOWN_ENTITY,
    UNKNOWN_FIELD,
    UNSUPPORTED_SCHEMA_VERSION,
)
from gw_privacy.policy.defaults import (
    CUSTOM_TERM_MAX_LENGTH,
    CUSTOM_TERM_MIN_LENGTH,
    MAX_CUSTOM_TERMS,
    PLATFORM_MINIMUM,
    POLICY_SCHEMA_VERSION,
)
from gw_privacy.types import ENTITY_DATA_CLASS, Action, EntityType, PolicySnapshot

_ROOT_FIELDS: Final = (
    "schema_version",
    "mode",
    "route",
    "supported_languages",
    "unknown_language",
    "rules",
    "custom_terms",
    "uncertain",
    "unknown_content",
    "output_mode",
)
_RULE_FIELDS: Final = ("entity", "action", "threshold")
_ROUTE: Final = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_LANGUAGES: Final = frozenset({"de", "en", "fr"})
_MAX_LANGUAGES: Final = len(_LANGUAGES)
_MAX_RULES: Final = 64
_ENTITIES: Final = MappingProxyType({entity.value: entity for entity in EntityType})
_ACTIONS: Final = MappingProxyType({action.api_value: action for action in Action})
#: Cc control, Cf format (zero-width, bidi), Cs surrogate, Co private use, Cn unassigned,
#: Zl/Zp line and paragraph separators.
_FORBIDDEN_TERM_CATEGORIES: Final = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"})


class SchemaViolation(Exception):
    """First violation found; ``parse_policy`` converts it into ``PolicyError``.

    Carries only a stable code and a value-free JSON pointer.
    """

    def __init__(self, code: str, pointer: str) -> None:
        super().__init__(code)
        self.code = code
        self.pointer = pointer


def build_snapshot(document: object, *, policy_id: str, version: int) -> PolicySnapshot:
    """Validate ``document`` and return the effective snapshot (raises ``SchemaViolation``)."""
    raw_id: object = policy_id
    raw_version: object = version
    if not isinstance(raw_id, str):
        raise TypeError("policy_id must be a string")
    if isinstance(raw_version, bool) or not isinstance(raw_version, int):
        raise TypeError("version must be an integer")

    root = _mapping(document, "")
    _check_schema_version(root)
    _check_fields(root, _ROOT_FIELDS, "")
    _constant(root["mode"], "enforce", "/mode")
    _check_route(root["route"])
    _check_languages(root["supported_languages"])
    _constant(root["unknown_language"], "block", "/unknown_language")
    rules = _parse_rules(root["rules"])
    terms = _parse_custom_terms(root["custom_terms"])
    _constant(root["uncertain"], "block", "/uncertain")
    _constant(root["unknown_content"], "block", "/unknown_content")
    _constant(root["output_mode"], "enforce", "/output_mode")
    _check_platform_minimum(rules)

    configured = {entity: action for _, entity, action in rules}
    # Canonical order (rule order has no meaning, policy schema R8). Entity types without a rule
    # stay absent: PolicySnapshot.action_for denies them by default (R3).
    entity_actions = {entity: configured[entity] for entity in EntityType if entity in configured}
    return PolicySnapshot(
        policy_id=policy_id,
        version=version,
        entity_actions=MappingProxyType(entity_actions),
        custom_terms=terms,
        unknown_content=Action.BLOCK,
    )


def _check_schema_version(root: Mapping[object, object]) -> None:
    pointer = "/schema_version"
    if "schema_version" not in root:
        raise SchemaViolation(MISSING_FIELD, pointer)
    value = root["schema_version"]
    if not _is_integer(value):
        raise SchemaViolation(INVALID_TYPE, pointer)
    if value != POLICY_SCHEMA_VERSION:
        raise SchemaViolation(UNSUPPORTED_SCHEMA_VERSION, pointer)


def _check_fields(obj: Mapping[object, object], fields: tuple[str, ...], pointer: str) -> None:
    if any(key not in fields for key in obj):
        raise SchemaViolation(UNKNOWN_FIELD, pointer)
    for name in fields:
        if name not in obj:
            raise SchemaViolation(MISSING_FIELD, f"{pointer}/{name}")


def _check_route(value: object) -> None:
    if _ROUTE.fullmatch(_string(value, "/route")) is None:
        raise SchemaViolation(INVALID_VALUE, "/route")


def _check_languages(value: object) -> None:
    pointer = "/supported_languages"
    items = _array(value, pointer)
    if not items:
        raise SchemaViolation(INVALID_VALUE, pointer)
    if len(items) > _MAX_LANGUAGES:
        raise SchemaViolation(LIMIT_EXCEEDED, pointer)
    seen: set[str] = set()
    for index, item in enumerate(items):
        language = _string(item, f"{pointer}/{index}")
        if language not in _LANGUAGES or language in seen:
            raise SchemaViolation(INVALID_VALUE, f"{pointer}/{index}")
        seen.add(language)


def _parse_rules(value: object) -> list[tuple[int, EntityType, Action]]:
    items = _array(value, "/rules")
    if not items:
        raise SchemaViolation(INVALID_VALUE, "/rules")
    if len(items) > _MAX_RULES:
        raise SchemaViolation(LIMIT_EXCEEDED, "/rules")
    rules: list[tuple[int, EntityType, Action]] = []
    seen: set[EntityType] = set()
    for index, item in enumerate(items):
        pointer = f"/rules/{index}"
        rule = _mapping(item, pointer)
        _check_fields(rule, _RULE_FIELDS, pointer)
        entity = _ENTITIES.get(_string(rule["entity"], f"{pointer}/entity"))
        if entity is None:
            raise SchemaViolation(UNKNOWN_ENTITY, f"{pointer}/entity")
        if entity in seen:
            raise SchemaViolation(DUPLICATE_RULE, f"{pointer}/entity")
        seen.add(entity)
        action = _ACTIONS.get(_string(rule["action"], f"{pointer}/action"))
        if action is None:
            raise SchemaViolation(INVALID_VALUE, f"{pointer}/action")
        _check_threshold(rule["threshold"], f"{pointer}/threshold")
        rules.append((index, entity, action))
    return rules


def _check_threshold(value: object, pointer: str) -> None:
    # Integers 0 and 1 are valid numbers (policy schema A-06); bool is not a number.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SchemaViolation(INVALID_TYPE, pointer)
    if isinstance(value, float) and not math.isfinite(value):
        raise SchemaViolation(INVALID_VALUE, pointer)
    if not 0 <= value <= 1:
        raise SchemaViolation(INVALID_VALUE, pointer)


def _parse_custom_terms(value: object) -> tuple[str, ...]:
    pointer = "/custom_terms"
    items = _array(value, pointer)
    if len(items) > MAX_CUSTOM_TERMS:
        raise SchemaViolation(LIMIT_EXCEEDED, pointer)
    terms: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        term = _string(item, f"{pointer}/{index}")
        if not _is_valid_term(term):
            raise SchemaViolation(INVALID_CUSTOM_TERM, f"{pointer}/{index}")
        key = unicodedata.normalize("NFKC", term).casefold()
        if key in seen:
            raise SchemaViolation(INVALID_CUSTOM_TERM, f"{pointer}/{index}")
        seen.add(key)
        terms.append(term)
    return tuple(terms)


def _is_valid_term(term: str) -> bool:
    if not CUSTOM_TERM_MIN_LENGTH <= len(term) <= CUSTOM_TERM_MAX_LENGTH:
        return False
    if term != term.strip():
        return False
    if any(unicodedata.category(char) in _FORBIDDEN_TERM_CATEGORIES for char in term):
        return False
    try:
        normalize(term)
    except NormalizationError:
        return False
    return True


def _check_platform_minimum(rules: list[tuple[int, EntityType, Action]]) -> None:
    for index, entity, action in rules:
        minimum = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[entity])
        if minimum is not None and action.rank < minimum.rank:
            raise SchemaViolation(PLATFORM_MINIMUM_VIOLATION, f"/rules/{index}/action")


def _constant(value: object, expected: str, pointer: str) -> None:
    if _string(value, pointer) != expected:
        raise SchemaViolation(INVALID_VALUE, pointer)


def _mapping(value: object, pointer: str) -> Mapping[object, object]:
    if not isinstance(value, Mapping):
        raise SchemaViolation(INVALID_TYPE, pointer)
    return value


def _array(value: object, pointer: str) -> list[object] | tuple[object, ...]:
    if not isinstance(value, list | tuple):
        raise SchemaViolation(INVALID_TYPE, pointer)
    return value


def _string(value: object, pointer: str) -> str:
    if not isinstance(value, str):
        raise SchemaViolation(INVALID_TYPE, pointer)
    return value


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)
