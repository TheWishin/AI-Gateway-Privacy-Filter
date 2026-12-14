#!/usr/bin/env python3
"""Reference validator for policy.schema.json (concept-phase spike, not production code).

Standard library only. Implements exactly the JSON Schema keywords used by
policy.schema.json and refuses to run if the schema contains anything else
(fail closed). On top of the schema it checks four rules that JSON Schema
cannot express:

  Z1  rules[].entity is unique within one policy       -> duplicate_entity
  Z2  no duplicate keys in any JSON object             -> duplicate_key
  Z3  no NaN / Infinity / overflowing number literals  -> non_finite_number
  Z4  input is at most MAX_BYTES bytes (UTF-8)         -> too_large

Usage:
  python3 validate_policy.py --examples examples.jsonl   # check all examples
  python3 validate_policy.py policy.json                 # validate one policy
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

MAX_BYTES = 65536  # same bound as the size check on the stored definition

ANNOTATIONS = {"$schema", "$id", "title", "description", "$comment", "$defs"}
ASSERTIONS = {
    "type", "enum", "required", "properties", "additionalProperties", "items",
    "minItems", "maxItems", "uniqueItems", "minimum", "maximum", "pattern", "$ref",
}
TYPES = {"object", "array", "string", "number", "integer"}


class SchemaError(Exception):
    """The schema uses something this validator does not implement."""


class _Reject(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


# ---------------------------------------------------------------- schema audit

def audit_schema(node: object, where: str = "#") -> None:
    """Refuse unsupported keywords and any object schema that is not closed."""
    if not isinstance(node, dict):
        raise SchemaError(f"{where}: schema node must be an object")
    unknown = set(node) - ANNOTATIONS - ASSERTIONS
    if unknown:
        raise SchemaError(f"{where}: unsupported keyword(s) {sorted(unknown)}")
    if "$ref" in node:
        if set(node) - {"$ref", "description"}:
            raise SchemaError(f"{where}: $ref must stand alone")
        if not re.fullmatch(r"#/\$defs/[a-z_]+", node["$ref"]):
            raise SchemaError(f"{where}: only local $defs references are supported")
        return
    if node.get("type") not in TYPES:
        raise SchemaError(f"{where}: missing or unsupported type")
    if node["type"] == "object":
        if node.get("additionalProperties") is not False:
            raise SchemaError(f"{where}: object schema without additionalProperties=false")
        props = node.get("properties", {})
        if set(node.get("required", [])) - set(props):
            raise SchemaError(f"{where}: required field without property definition")
        for name, sub in props.items():
            audit_schema(sub, f"{where}/properties/{name}")
    elif "properties" in node or "additionalProperties" in node:
        raise SchemaError(f"{where}: object keywords on non-object schema")
    if node["type"] == "array":
        if "items" not in node:
            raise SchemaError(f"{where}: array schema without items")
        audit_schema(node["items"], f"{where}/items")
    if "pattern" in node and not (node["pattern"].startswith("^") and node["pattern"].endswith("$")):
        raise SchemaError(f"{where}: pattern must be anchored with ^ and $")
    for name, sub in node.get("$defs", {}).items():
        audit_schema(sub, f"{where}/$defs/{name}")


# ------------------------------------------------------------------ validation

def _type_ok(expected: str, value: object) -> bool:
    if isinstance(value, bool):  # bool is an int in Python, but not a JSON number
        return False
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "number":
        return isinstance(value, (int, float))
    if expected == "integer":
        return isinstance(value, int) or (isinstance(value, float) and value.is_integer())
    return False


def _json_equal(a: object, b: object) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    return a == b


def _check(schema: dict, value: object, path: str, root: dict, errors: list[dict]) -> None:
    if "$ref" in schema:
        schema = root["$defs"][schema["$ref"].rsplit("/", 1)[1]]

    def err(code: str, detail: str, at: str = path) -> None:
        errors.append({"code": code, "path": at, "detail": detail})

    if not _type_ok(schema["type"], value):
        err("type", f"expected {schema['type']}")
        return
    if "enum" in schema and not any(_json_equal(value, allowed) for allowed in schema["enum"]):
        err("enum", f"allowed: {schema['enum']}")
    if schema["type"] == "object":
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                err("required", "mandatory field is missing", f"{path}/{name}")
        for name, item in value.items():
            if name in props:
                _check(props[name], item, f"{path}/{name}", root, errors)
            else:
                err("unknown_field", "field is not part of the schema", f"{path}/{name}")
    elif schema["type"] == "array":
        if len(value) < schema.get("minItems", 0):
            err("min_items", f"at least {schema['minItems']} item(s)")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            err("max_items", f"at most {schema['maxItems']} item(s)")
        if schema.get("uniqueItems"):
            seen: list[object] = []
            for item in value:
                if any(_json_equal(item, other) for other in seen):
                    err("unique_items", "items must be unique")
                    break
                seen.append(item)
        for index, item in enumerate(value):
            _check(schema["items"], item, f"{path}/{index}", root, errors)
    elif schema["type"] in ("number", "integer"):
        if "minimum" in schema and value < schema["minimum"]:
            err("minimum", f"must be >= {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            err("maximum", f"must be <= {schema['maximum']}")
    elif schema["type"] == "string":
        # fullmatch instead of search: in Python "$" would accept a trailing newline
        if "pattern" in schema and not re.fullmatch(schema["pattern"][1:-1], value):
            err("pattern", "value does not match the allowed pattern")


def _check_unique_entities(policy: object, errors: list[dict]) -> None:
    """Z1: at most one rule per entity type."""
    rules = policy.get("rules") if isinstance(policy, dict) else None
    if not isinstance(rules, list):
        return
    first_seen: dict[str, int] = {}
    for index, rule in enumerate(rules):
        entity = rule.get("entity") if isinstance(rule, dict) else None
        if not isinstance(entity, str):
            continue
        if entity in first_seen:
            errors.append({"code": "duplicate_entity", "path": f"/rules/{index}/entity",
                           "detail": f"entity already used by rule {first_seen[entity]}"})
        else:
            first_seen[entity] = index


def validate_text(text: str, schema: dict) -> dict:
    """Validate one policy given as JSON text. Returns {"valid": bool, "errors": [...]}."""
    errors: list[dict] = []
    if len(text.encode("utf-8")) > MAX_BYTES:
        errors.append({"code": "too_large", "path": "", "detail": f"more than {MAX_BYTES} bytes"})
        return {"valid": False, "errors": errors}

    duplicates: list[str] = []

    def pairs_hook(pairs: list[tuple[str, object]]) -> dict:
        result: dict[str, object] = {}
        for key, item in pairs:
            if key in result:
                duplicates.append(key)
            result[key] = item
        return result

    def reject_constant(name: str) -> None:
        raise _Reject("non_finite_number", name)

    def parse_float(literal: str) -> float:
        number = float(literal)
        if not math.isfinite(number):
            raise _Reject("non_finite_number", "number literal overflows")
        return number

    try:
        policy = json.loads(text, object_pairs_hook=pairs_hook,
                            parse_constant=reject_constant, parse_float=parse_float)
    except _Reject as exc:
        return {"valid": False, "errors": [{"code": exc.code, "path": "", "detail": str(exc)}]}
    except (json.JSONDecodeError, RecursionError):
        return {"valid": False, "errors": [{"code": "invalid_json", "path": "", "detail": "not parseable"}]}

    for key in duplicates:  # Z2: position is not known inside the hook, so path stays ""
        errors.append({"code": "duplicate_key", "path": "", "detail": f"key {key!r} occurs twice"})
    _check(schema, policy, "", schema, errors)
    _check_unique_entities(policy, errors)
    errors.sort(key=lambda e: (e["path"], e["code"]))
    return {"valid": not errors, "errors": errors}


# ------------------------------------------------------------------------- CLI

def _signature(errors: list[dict]) -> list[tuple[str, str]]:
    return sorted((e["code"], e["path"]) for e in errors)


def run_examples(examples_path: Path, schema: dict) -> int:
    counts = {"valid": 0, "invalid": 0}
    mismatches = 0
    codes: set[str] = set()
    ids: set[str] = set()
    for number, line in enumerate(examples_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        case = json.loads(line)
        if case["id"] in ids:
            raise SystemExit(f"line {number}: duplicate example id {case['id']}")
        ids.add(case["id"])
        text = case["policy_raw"] if "policy_raw" in case else json.dumps(case["policy"])
        result = validate_text(text, schema)
        expect = case["expect"]
        ok = result["valid"] == expect["valid"] and _signature(result["errors"]) == _signature(expect["errors"])
        counts["valid" if expect["valid"] else "invalid"] += 1
        codes.update(e["code"] for e in result["errors"])
        mismatches += not ok
        shown = ", ".join(f"{code}@{path or '/'}" for code, path in _signature(result["errors"])) or "valid"
        print(f"{'ok  ' if ok else 'FAIL'} {case['id']}: {shown}")

    # Z4 cannot be shown as a readable example line, so it is checked here.
    padded = json.dumps({"schema_version": 1}) + " " * MAX_BYTES
    z4_ok = _signature(validate_text(padded, schema)["errors"]) == [("too_large", "")]
    codes.add("too_large")
    mismatches += not z4_ok
    print(f"{'ok  ' if z4_ok else 'FAIL'} self-check-z4: too_large@/")

    print(f"examples: {counts['valid']} valid, {counts['invalid']} invalid, "
          f"1 self-check; mismatches: {mismatches}")
    print(f"error codes covered ({len(codes)}): {', '.join(sorted(codes))}")
    return 1 if mismatches else 0


def main() -> int:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("policy", nargs="?", type=Path, help="policy JSON file to validate")
    parser.add_argument("--schema", type=Path, default=here / "policy.schema.json")
    parser.add_argument("--examples", type=Path, help="JSON Lines file with examples")
    args = parser.parse_args()

    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    try:
        audit_schema(schema)
    except SchemaError as exc:
        print(f"schema rejected: {exc}", file=sys.stderr)
        return 2
    if args.examples:
        return run_examples(args.examples, schema)
    if args.policy:
        result = validate_text(args.policy.read_text(encoding="utf-8"), schema)
        print(json.dumps(result, indent=2))
        return 0 if result["valid"] else 1
    parser.error("give a policy file or --examples")
    return 2


if __name__ == "__main__":
    sys.exit(main())
