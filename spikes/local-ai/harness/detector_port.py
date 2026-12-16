"""Detector port sketch for the local-AI spike (throwaway validation code).

Mirrors Master v0.2 chapter 03 "Detector-Port (interner Vertrag)":

    class LocalClassifier:
        async def classify(self, text, context) -> DetectionResult

The validator in this module is STRICT: any deviation raises a DetectorError.
Callers must treat every DetectorError as fail-closed ("blocked"). Error
objects never carry document text or model output, only codes and positions,
so they are safe to log.

Offsets are Unicode code point indices (Python str indices), end exclusive.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

SCHEMA_VERSION = 1

ENTITY_TYPES: tuple[str, ...] = (
    "PERSON",
    "EMAIL",
    "PHONE",
    "ADDRESS",
    "IBAN",
    "CH_AHV",
    "CARD",
    "SECRET",
)
RISK_FLAGS: tuple[str, ...] = ("HIGH_RISK", "CONFIDENTIAL")

# "complete": the detector analysed the whole text.
# "uncertain": the detector itself reports doubt -> production blocks.
# "incomplete": truncated / over-length / cut-off output -> production blocks.
STATUSES: tuple[str, ...] = ("complete", "uncertain", "incomplete")

MAX_ENTITIES = 200
MAX_VALUE_CHARS = 4096

_RESULT_KEYS = frozenset({"schema_version", "status", "risk_flags", "entities"})
_ENTITY_KEYS = frozenset({"type", "start", "end", "value"})


# --------------------------------------------------------------------------
# Data classes
# --------------------------------------------------------------------------


@dataclass(frozen=True, order=True)
class Entity:
    type: str
    start: int
    end: int
    value: str

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "start": self.start, "end": self.end, "value": self.value}


@dataclass(frozen=True)
class DetectionResult:
    schema_version: int
    status: str
    risk_flags: tuple[str, ...]
    entities: tuple[Entity, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "risk_flags": list(self.risk_flags),
            "entities": [e.to_dict() for e in self.entities],
        }


@dataclass(frozen=True)
class ClassificationContext:
    """Per-request context. No tenant data, no provider tokens, no tools."""

    allowed_types: tuple[str, ...] = ENTITY_TYPES
    allowed_risk_flags: tuple[str, ...] = RISK_FLAGS
    language_hint: str | None = None
    max_entities: int = MAX_ENTITIES
    max_value_chars: int = MAX_VALUE_CHARS


class LocalClassifier(Protocol):
    """Port implemented by every detector adapter (rules, Ollama, GLiNER)."""

    async def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        ...


# --------------------------------------------------------------------------
# Error classes (every one of them means: fail closed / "blocked")
# --------------------------------------------------------------------------


class DetectorError(Exception):
    """Base class. `code` is a stable, text-free identifier for audit metadata."""

    code = "DETECTOR_ERROR"

    def __init__(self, detail: str = "", *, index: int | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.index = index

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"code": self.code, "detail": self.detail}
        if self.index is not None:
            out["index"] = self.index
        return out


class SchemaError(DetectorError):
    """Not JSON, wrong shape, missing/unknown/duplicate keys, wrong JSON types."""

    code = "SCHEMA_INVALID"


class TypeNotAllowedError(DetectorError):
    """Entity type or risk flag outside the allowlist."""

    code = "TYPE_NOT_ALLOWED"


class RangeError(DetectorError):
    """Offsets or sizes outside the permitted value range (incl. start >= end)."""

    code = "RANGE_INVALID"


class SliceMismatchError(DetectorError):
    """text[start:end] differs from the reported value (invented or shifted span)."""

    code = "SLICE_MISMATCH"


class ContradictionError(DetectorError):
    """Duplicate or contradictory entities (same span reported with two types)."""

    code = "CONTRADICTORY_RESULT"


class UnresolvedQuoteError(DetectorError):
    """Quote variant: a quote could not be located in the text."""

    code = "QUOTE_UNRESOLVED"


class IncompleteResultError(DetectorError):
    """Truncated, over-length or self-declared incomplete/uncertain result."""

    code = "RESULT_INCOMPLETE"


class DetectorUnavailableError(DetectorError):
    """Timeout, connection failure, HTTP error, out-of-memory of the detector."""

    code = "DETECTOR_UNAVAILABLE"


# --------------------------------------------------------------------------
# Strict JSON parsing
# --------------------------------------------------------------------------


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise SchemaError("duplicate JSON key")
        seen[key] = value
    return seen


def _reject_constant(_name: str) -> Any:
    raise SchemaError("non-finite JSON number")


def parse_json_strict(raw: str) -> Any:
    """Parse JSON, rejecting duplicate keys, NaN/Infinity and trailing garbage."""
    if not isinstance(raw, str):
        raise SchemaError("model output is not a string")
    try:
        return json.loads(
            raw, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_constant
        )
    except SchemaError:
        raise
    except (ValueError, RecursionError) as exc:
        raise SchemaError(f"invalid JSON ({type(exc).__name__})") from None


def _is_int(value: Any) -> bool:
    # bool is a subclass of int in Python; a JSON true/false is not an offset.
    return isinstance(value, int) and not isinstance(value, bool)


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


def check_envelope(obj: Any, context: ClassificationContext) -> tuple[str, tuple[str, ...], list]:
    """Validate everything except the individual entities.

    Returns (status, risk_flags, raw_entity_list). Raises DetectorError.
    """
    if not isinstance(obj, dict):
        raise SchemaError("root is not an object")
    keys = set(obj)
    if keys != _RESULT_KEYS:
        raise SchemaError("root key set differs from schema")
    if not _is_int(obj["schema_version"]) or obj["schema_version"] != SCHEMA_VERSION:
        raise SchemaError("unsupported schema_version")
    status = obj["status"]
    if not isinstance(status, str) or status not in STATUSES:
        raise SchemaError("status not in enum")
    flags = obj["risk_flags"]
    if not isinstance(flags, list):
        raise SchemaError("risk_flags is not an array")
    for i, flag in enumerate(flags):
        if not isinstance(flag, str):
            raise SchemaError("risk flag is not a string", index=i)
        if flag not in context.allowed_risk_flags:
            raise TypeNotAllowedError("risk flag not in allowlist", index=i)
    if len(set(flags)) != len(flags):
        raise ContradictionError("duplicate risk flag")
    entities = obj["entities"]
    if not isinstance(entities, list):
        raise SchemaError("entities is not an array")
    if len(entities) > context.max_entities:
        raise RangeError("too many entities")
    ordered_flags = tuple(f for f in context.allowed_risk_flags if f in flags)
    return status, ordered_flags, entities


def check_entity(raw: Any, text: str, context: ClassificationContext, index: int) -> Entity:
    """Validate a single entity against the text. Raises DetectorError."""
    if not isinstance(raw, dict):
        raise SchemaError("entity is not an object", index=index)
    if set(raw) != _ENTITY_KEYS:
        raise SchemaError("entity key set differs from schema", index=index)
    etype, start, end, value = raw["type"], raw["start"], raw["end"], raw["value"]
    if not isinstance(etype, str):
        raise SchemaError("entity type is not a string", index=index)
    if not _is_int(start) or not _is_int(end):
        raise SchemaError("offset is not an integer", index=index)
    if not isinstance(value, str):
        raise SchemaError("entity value is not a string", index=index)
    if etype not in context.allowed_types:
        raise TypeNotAllowedError("entity type not in allowlist", index=index)
    if start < 0 or end > len(text):
        raise RangeError("offset outside text", index=index)
    if start >= end:
        raise RangeError("start is not smaller than end", index=index)
    if len(value) > context.max_value_chars:
        raise RangeError("value too long", index=index)
    if text[start:end] != value:
        raise SliceMismatchError("text slice differs from value", index=index)
    return Entity(etype, start, end, value)


def check_consistency(entities: list[Entity]) -> None:
    """Reject exact duplicates and identical spans carrying different types.

    Partial overlaps are legal here; the engine resolves them deterministically
    (strongest action, longest span, stable tie-breaker).
    """
    seen: dict[tuple[int, int], str] = {}
    for i, ent in enumerate(entities):
        span = (ent.start, ent.end)
        if span in seen:
            if seen[span] == ent.type:
                raise ContradictionError("duplicate entity", index=i)
            raise ContradictionError("same span with different types", index=i)
        seen[span] = ent.type


def validate_detection_result(
    raw: Any, text: str, context: ClassificationContext | None = None
) -> DetectionResult:
    """Strict validation of a detector result. Any problem raises DetectorError.

    `raw` may be a JSON string or an already parsed object. A result whose
    status is not "complete" is rejected as well: production blocks on it.
    """
    context = context or ClassificationContext()
    obj = parse_json_strict(raw) if isinstance(raw, str) else raw
    status, flags, raw_entities = check_envelope(obj, context)
    entities = [check_entity(e, text, context, i) for i, e in enumerate(raw_entities)]
    check_consistency(entities)
    if status != "complete":
        raise IncompleteResultError(f"status is {status}")
    return DetectionResult(SCHEMA_VERSION, status, flags, tuple(sorted(entities, key=_span_key)))


def _span_key(ent: Entity) -> tuple[int, int, str]:
    return (ent.start, ent.end, ent.type)


@dataclass
class LenientValidation:
    """Per-entity outcome for MEASUREMENT only (production uses the strict path)."""

    accepted: list[Entity] = field(default_factory=list)
    rejected: list[dict[str, Any]] = field(default_factory=list)  # {"index", "code"}

    @property
    def all_valid(self) -> bool:
        return not self.rejected


def validate_entities_lenient(
    raw_entities: list, text: str, context: ClassificationContext | None = None
) -> LenientValidation:
    """Validate entity by entity and keep the valid ones.

    Used by the benchmark to compute slice_valid_rate and to score the valid
    part of a result. This is NOT a production code path: there, one invalid
    entity blocks the whole request.
    """
    context = context or ClassificationContext()
    out = LenientValidation()
    seen: set[tuple[str, int, int]] = set()
    for i, raw in enumerate(raw_entities):
        try:
            ent = check_entity(raw, text, context, i)
        except DetectorError as exc:
            out.rejected.append({"index": i, "code": exc.code})
            continue
        key = (ent.type, ent.start, ent.end)
        if key in seen:
            out.rejected.append({"index": i, "code": ContradictionError.code})
            continue
        seen.add(key)
        out.accepted.append(ent)
    out.accepted.sort(key=_span_key)
    return out


# --------------------------------------------------------------------------
# Fail-closed wrapper
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class GuardedOutcome:
    """What the engine sees: either a validated result or a block reason code."""

    decision: str  # "proceed" (hand validated result to the policy engine) | "blocked"
    result: DetectionResult | None
    error_code: str | None


def guard(raw: Any, text: str, context: ClassificationContext | None = None) -> GuardedOutcome:
    """Validate and translate every failure into a fail-closed outcome."""
    try:
        result = validate_detection_result(raw, text, context)
    except DetectorError as exc:
        return GuardedOutcome("blocked", None, exc.code)
    except Exception:  # noqa: BLE001 - unknown failure must never fail open
        return GuardedOutcome("blocked", None, DetectorError.code)
    return GuardedOutcome("proceed", result, None)
