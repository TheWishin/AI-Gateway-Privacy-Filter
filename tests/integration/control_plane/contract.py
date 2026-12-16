"""Presence and ``null`` check of control plane responses against gateway-d1.yaml.

Not a full JSON Schema validator. It checks what a client relies on and what the response
models alone do not guarantee: every required key is present, ``null`` appears only where the
contract types a property with ``null``, and no key lies outside ``properties``. It follows
``$ref``, nested objects and arrays. Problems name the JSON path only, never a value: some of
these bodies carry a key secret.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import yaml  # type: ignore[import-untyped]
from httpx import Response

from tests.conftest import REPO_ROOT

CONTRACT = REPO_ROOT / "packages" / "contracts" / "openapi" / "gateway-d1.yaml"

Schema = dict[str, Any]


@cache
def _document() -> dict[str, Any]:
    document: dict[str, Any] = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    return document


def _resolve(schema: Schema) -> Schema:
    while "$ref" in schema:
        schema = _document()["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def allows_null(schema: Schema) -> bool:
    schema = _resolve(schema)
    kind = schema.get("type")
    if kind == "null" or (isinstance(kind, list) and "null" in kind):
        return True
    options = [*schema.get("oneOf", []), *schema.get("anyOf", [])]
    return any(allows_null(option) for option in options)


def shape_problems(schema: Schema, value: object, path: str = "$") -> list[str]:
    """JSON paths where ``value`` breaks ``schema`` on presence or ``null``; empty if none."""
    schema = _resolve(schema)
    if value is None:
        return [] if allows_null(schema) else [f"{path}: null"]
    if isinstance(value, list):
        items = schema.get("items", {})
        return [
            problem
            for index, item in enumerate(value)
            for problem in shape_problems(items, item, f"{path}[{index}]")
        ]
    if not isinstance(value, dict):
        return []
    properties: dict[str, Schema] = schema.get("properties", {})
    problems = [f"{path}.{key}: missing" for key in schema.get("required", []) if key not in value]
    for key, item in value.items():
        if key in properties:
            problems.extend(shape_problems(properties[key], item, f"{path}.{key}"))
        elif schema.get("additionalProperties") is False:
            problems.append(f"{path}.{key}: not in the contract")
    return problems


def response_schema(method: str, path: str, status: int) -> Schema:
    """Schema of the JSON body that the contract declares for this operation and status."""
    operation = _document()["paths"][path][method.lower()]
    response = operation["responses"][str(status)]
    schema: Schema = response["content"]["application/json"]["schema"]
    return schema


def contract_problems(response: Response, method: str, path: str) -> list[str]:
    """Problems of a response body; ``path`` is the template of the contract, e.g. ``{key_id}``."""
    return shape_problems(response_schema(method, path, response.status_code), response.json())
