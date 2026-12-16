#!/usr/bin/env python3
"""Reference checker for the classifier output schema (quote variant).

Design prototype for the concept phase. Standard library only. NOT product code.
It never calls a model: it validates recorded, synthetic example outputs.

Usage:
    python3 validate_output.py cases.jsonl      # run all vectors
    python3 validate_output.py --print-schema   # emit the JSON Schema (Draft 2020-12)

Rule of the prototype: no part of the model output may appear in a verdict,
an exception message or on stdout. A verdict carries a code, a step number and
counters only.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field

# --- pinned contract constants (start values, see design document) -----------
SCHEMA_VERSION = 1
STATUS_VALUES = ("complete", "incomplete")
ENTITY_TYPES = ("PERSON", "CONTACT", "FINANCIAL", "CH_ID", "SECRET", "HIGH_RISK", "CONFIDENTIAL")
RISK_FLAGS = ("HEALTH", "SOCIAL_AID", "BIOMETRIC", "CRIMINAL", "POSSIBLE_INJECTION")
MAX_ENTITIES = 64
MAX_QUOTE_CHARS = 200  # Unicode code points
MAX_RAW_BYTES = 32768
MAX_DEPTH = 3  # object -> array -> object
TOP_KEYS = ("schema_version", "status", "risk_flags", "entities")
ENTITY_KEYS = ("type", "quote")
FINISH_STOP, FINISH_LENGTH = "stop", "length"  # normalized by the adapter

BLOCK = "BLOCK"              # 403 POLICY_BLOCKED, not retryable
UNAVAILABLE = "UNAVAILABLE"  # 503 PRIVACY_UNAVAILABLE

# code -> (step, consequence, is_truncation_case)
CODES = {
    "ENVELOPE_INCOMPLETE": (1, UNAVAILABLE, False),
    "FINISH_REASON_UNKNOWN": (1, UNAVAILABLE, False),
    "OUTPUT_LIMIT_REACHED": (2, BLOCK, True),
    "OUTPUT_EMPTY": (3, BLOCK, False),
    "OUTPUT_TOO_LARGE": (3, BLOCK, False),
    "ENCODING_INVALID": (4, BLOCK, False),
    "DEPTH_EXCEEDED": (5, BLOCK, False),
    "JSON_TRUNCATED": (5, BLOCK, True),
    "JSON_INVALID": (5, BLOCK, False),
    "DUPLICATE_KEY": (5, BLOCK, False),
    "ROOT_NOT_OBJECT": (6, BLOCK, False),
    "FIELD_UNKNOWN": (6, BLOCK, False),
    "FIELD_MISSING": (6, BLOCK, False),
    "SCHEMA_VERSION_MISMATCH": (7, BLOCK, False),
    "STATUS_INVALID": (8, BLOCK, False),
    "STATUS_NOT_COMPLETE": (8, BLOCK, True),
    "FLAGS_INVALID": (9, BLOCK, False),
    "FLAG_UNKNOWN": (9, BLOCK, False),
    "FLAG_DUPLICATE": (9, BLOCK, False),
    "ENTITIES_INVALID": (10, BLOCK, False),
    "LIMIT_EXCEEDED": (10, BLOCK, False),
    "ENTITY_INVALID": (10, BLOCK, False),
    "TYPE_UNKNOWN": (10, BLOCK, False),
    "TYPE_NOT_ALLOWED": (10, BLOCK, False),
    "QUOTE_INVALID": (10, BLOCK, False),
    "LIMIT_SATURATED": (11, BLOCK, True),
    "ENTITY_DUPLICATE": (12, BLOCK, False),
    "ENTITY_CONFLICT": (12, BLOCK, False),
}


@dataclass(frozen=True)
class Envelope:
    """Adapter metadata. Comes from the runtime, not from the model text."""
    done: bool
    finish_reason: str
    completion_tokens: int
    max_output_tokens: int


@dataclass(frozen=True)
class Verdict:
    ok: bool
    code: str = "OK"
    step: int = 0
    consequence: str = ""
    truncation: bool = False
    # allowlisted metadata only: counters, never names or values from the output
    raw_bytes: int = 0
    entity_count: int = 0
    flag_count: int = 0
    type_counts: dict = field(default_factory=dict)


class _Reject(Exception):
    """Internal signal. Carries a code from CODES (and optionally the step that
    raised it, if it differs from the default step of the code) and nothing else."""

    def __init__(self, code: str, step: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.step = step


def output_schema() -> dict:
    """JSON Schema (Draft 2020-12) generated from the constants above."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:gateway-ai:classifier-output:v1",
        "title": "ClassifierOutput",
        "type": "object",
        "additionalProperties": False,
        "required": list(TOP_KEYS),
        "properties": {
            "schema_version": {"const": SCHEMA_VERSION},
            "status": {"enum": list(STATUS_VALUES)},
            "risk_flags": {
                "type": "array",
                "maxItems": len(RISK_FLAGS),
                "uniqueItems": True,
                "items": {"enum": list(RISK_FLAGS)},
            },
            "entities": {
                "type": "array",
                "maxItems": MAX_ENTITIES,
                "uniqueItems": True,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": list(ENTITY_KEYS),
                    "properties": {
                        "type": {"enum": list(ENTITY_TYPES)},
                        "quote": {"type": "string", "minLength": 1, "maxLength": MAX_QUOTE_CHARS},
                    },
                },
            },
        },
    }


def _scan(text: str) -> tuple[int, bool]:
    """Return (max nesting depth, ends_open). ends_open: input stops inside a
    string or with unclosed brackets, i.e. it looks cut off."""
    depth = max_depth = 0
    in_string = escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "{[":
            depth += 1
            max_depth = max(max_depth, depth)
        elif ch in "}]":
            depth -= 1
    return max_depth, (in_string or depth > 0)


def _no_duplicates(pairs: list) -> dict:
    obj: dict = {}
    for key, value in pairs:
        if key in obj:
            raise _Reject("DUPLICATE_KEY")
        obj[key] = value
    return obj


def _bad_constant(_name: str):
    raise _Reject("JSON_INVALID")  # NaN, Infinity, -Infinity


def _has_surrogate(value: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in value)


def _check_keys(obj: dict, expected: tuple) -> None:
    if any(key not in expected for key in obj):
        raise _Reject("FIELD_UNKNOWN")
    if any(key not in obj for key in expected):
        raise _Reject("FIELD_MISSING")


def _validate(raw: bytes, env: Envelope, allowed_types: frozenset) -> tuple[int, int, dict]:
    # Step 1: runtime envelope (exact types: "false" is not False, True is not 1)
    if env.done is not True:
        raise _Reject("ENVELOPE_INCOMPLETE")
    for count in (env.completion_tokens, env.max_output_tokens):
        if type(count) is not int or count < 0:
            raise _Reject("ENVELOPE_INCOMPLETE")
    if env.max_output_tokens == 0:  # no explicit output limit set by the adapter
        raise _Reject("ENVELOPE_INCOMPLETE")
    if type(env.finish_reason) is not str or env.finish_reason not in (FINISH_STOP, FINISH_LENGTH):
        raise _Reject("FINISH_REASON_UNKNOWN")
    # Step 2: output limit (truncation)
    if env.finish_reason == FINISH_LENGTH or env.completion_tokens >= env.max_output_tokens:
        raise _Reject("OUTPUT_LIMIT_REACHED")
    # Step 3: size
    if not raw.strip(b" \t\r\n"):
        raise _Reject("OUTPUT_EMPTY")
    if len(raw) > MAX_RAW_BYTES:
        raise _Reject("OUTPUT_TOO_LARGE")
    # Step 4: encoding (strict UTF-8, no BOM)
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise _Reject("ENCODING_INVALID") from None
    if text.startswith("\ufeff"):
        raise _Reject("ENCODING_INVALID")
    # Step 5: strict JSON
    max_depth, ends_open = _scan(text)
    if max_depth > MAX_DEPTH:
        raise _Reject("DEPTH_EXCEEDED")
    try:
        doc = json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_bad_constant)
    except _Reject:
        raise
    except (ValueError, RecursionError):
        # "from None": JSONDecodeError keeps the raw document in .doc
        raise _Reject("JSON_TRUNCATED" if ends_open else "JSON_INVALID") from None
    # Step 6: root object and key set
    if type(doc) is not dict:
        raise _Reject("ROOT_NOT_OBJECT")
    _check_keys(doc, TOP_KEYS)
    # Step 7: schema version (bool and float are not int)
    if type(doc["schema_version"]) is not int or doc["schema_version"] != SCHEMA_VERSION:
        raise _Reject("SCHEMA_VERSION_MISMATCH")
    # Step 8: status
    if type(doc["status"]) is not str or doc["status"] not in STATUS_VALUES:
        raise _Reject("STATUS_INVALID")
    if doc["status"] != "complete":
        raise _Reject("STATUS_NOT_COMPLETE")
    # Step 9: risk flags
    flags = doc["risk_flags"]
    if type(flags) is not list:
        raise _Reject("FLAGS_INVALID")
    if len(flags) > len(RISK_FLAGS):
        raise _Reject("LIMIT_EXCEEDED", step=9)
    for flag in flags:
        if type(flag) is not str:
            raise _Reject("FLAGS_INVALID")
        if flag not in RISK_FLAGS:
            raise _Reject("FLAG_UNKNOWN")
    if len(set(flags)) != len(flags):
        raise _Reject("FLAG_DUPLICATE")
    # Step 10: entities
    entities = doc["entities"]
    if type(entities) is not list:
        raise _Reject("ENTITIES_INVALID")
    if len(entities) > MAX_ENTITIES:
        raise _Reject("LIMIT_EXCEEDED")
    type_counts: dict = {}
    for ent in entities:
        if type(ent) is not dict:
            raise _Reject("ENTITY_INVALID")
        _check_keys(ent, ENTITY_KEYS)
        etype, quote = ent["type"], ent["quote"]
        if type(etype) is not str or etype not in ENTITY_TYPES:
            raise _Reject("TYPE_UNKNOWN")
        if etype not in allowed_types:
            raise _Reject("TYPE_NOT_ALLOWED")
        if type(quote) is not str or not 1 <= len(quote) <= MAX_QUOTE_CHARS:
            raise _Reject("QUOTE_INVALID")
        if not quote.strip():
            raise _Reject("QUOTE_INVALID")
        if _has_surrogate(quote):  # lone surrogate from an escape sequence
            raise _Reject("QUOTE_INVALID")
        type_counts[etype] = type_counts.get(etype, 0) + 1
    # Step 11: saturation counts as truncation (grammar limits end "regularly")
    if len(entities) == MAX_ENTITIES or any(len(e["quote"]) == MAX_QUOTE_CHARS for e in entities):
        raise _Reject("LIMIT_SATURATED")
    # Step 12: internal consistency
    pairs = [(e["type"], e["quote"]) for e in entities]
    if len(set(pairs)) != len(pairs):
        raise _Reject("ENTITY_DUPLICATE")
    if len({quote for _type, quote in pairs}) != len(pairs):
        raise _Reject("ENTITY_CONFLICT")
    return len(entities), len(flags), type_counts


def validate(raw: bytes, env: Envelope, allowed_types: frozenset) -> Verdict:
    """Total function: returns a Verdict, never raises, never echoes the output."""
    try:
        n_entities, n_flags, type_counts = _validate(raw, env, allowed_types)
    except _Reject as rej:
        step, consequence, truncation = CODES[rej.code]
        return Verdict(False, rej.code, rej.step or step, consequence, truncation, raw_bytes=len(raw))
    except Exception:  # noqa: BLE001 - fail closed on any unforeseen error, no details
        return Verdict(False, "VALIDATOR_FAULT", 0, UNAVAILABLE, False, raw_bytes=len(raw))
    return Verdict(True, raw_bytes=len(raw), entity_count=n_entities,
                   flag_count=n_flags, type_counts=type_counts)


# --- vector runner ------------------------------------------------------------
def _build_raw(case: dict) -> bytes:
    if "output_hex" in case:
        return bytes.fromhex(case["output_hex"])
    if "output_gen" in case:  # synthetic bulk outputs, generated at run time
        gen = case["output_gen"]
        filler = gen.get("quote_len", 0)
        entities = [
            {"type": "PERSON", "quote": f"Demo Person {i:03d}" + "x" * max(0, filler - 15)}
            for i in range(gen["entities"])
        ]
        doc = {"schema_version": 1, "status": "complete", "risk_flags": [], "entities": entities}
        return json.dumps(doc, ensure_ascii=False).encode("utf-8")
    return case["output"].encode("utf-8")


def run(path: str) -> int:
    total = passed = n_valid = n_invalid = n_trunc = 0
    seen_codes: set = set()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            case = json.loads(line)
            env = Envelope(
                done=case.get("done", True),
                finish_reason=case.get("finish_reason", FINISH_STOP),
                completion_tokens=case.get("completion_tokens", 40),
                max_output_tokens=case.get("max_output_tokens", 2048),
            )
            allowed = frozenset(case.get("allowed_types", ENTITY_TYPES))
            verdict = validate(_build_raw(case), env, allowed)
            expected = case["expect_code"]
            good = verdict.code == expected and verdict.ok == (expected == "OK")
            if "expect_step" in case:  # optional: also pin the reporting step
                good = good and verdict.step == case["expect_step"]
            total += 1
            passed += good
            n_valid += expected == "OK"
            n_invalid += expected != "OK"
            n_trunc += verdict.truncation
            seen_codes.add(verdict.code)
            # prints ids, codes and counters only; never the output itself
            print(f"{'PASS' if good else 'FAIL'} {case['id']:<8} step={verdict.step:<2} "
                  f"code={verdict.code:<24} -> {verdict.consequence or 'CANDIDATES'}")
    covered = len(seen_codes - {"OK"})
    print(f"\ncases={total} passed={passed} failed={total - passed} "
          f"valid={n_valid} invalid={n_invalid} truncation_cases={n_trunc} "
          f"codes_covered={covered}/{len(CODES)}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--print-schema":
        print(json.dumps(output_schema(), indent=2))
        sys.exit(0)
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(run(sys.argv[1]))
