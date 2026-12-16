"""Pydantic models of the public API (interface I-1, frozen with D1-02).

Mirror of packages/contracts/openapi/gateway-d1.yaml. All request models are strict (no type
coercion), forbid unknown fields and hide input in validation errors. JSON bodies are parsed
with ``gateway.platform.strict_json`` first (duplicate keys rejected).
"""
