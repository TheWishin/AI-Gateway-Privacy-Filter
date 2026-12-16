"""Generate packages/contracts/openapi/gateway-d1.yaml from gateway-v1.yaml (ticket D1-02).

Run: uv run --locked python scripts/gen_openapi_d1.py (CI checks the result).
The excerpt is a subset of gateway-v1.yaml except the parts marked ``x-d1-proposal``.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "packages/contracts/openapi/gateway-v1.yaml"
TARGET = ROOT / "packages/contracts/openapi/gateway-d1.yaml"

D1_OPERATIONS: dict[str, list[str]] = {
    "/v1/chat/completions": ["post"],
    "/v1/models": ["get"],
    "/api/v1/privacy/preview": ["post"],
    "/api/v1/me": ["get"],
    "/api/v1/policies": ["get", "post"],
    "/api/v1/policies/{policy_id}": ["get"],
    "/api/v1/policies/{policy_id}/activate": ["post"],
    "/api/v1/audit/events": ["get"],
    "/api/v1/usage": ["get"],
    "/api/v1/service-accounts": ["get"],
    "/api/v1/service-accounts/{service_account_id}/keys": ["get", "post"],
    "/api/v1/keys/{key_id}": ["delete"],
    "/api/v1/provider-configs": ["get", "post"],
    "/health/live": ["get"],
    "/health/ready": ["get"],
}
TEN_CODES = [
    "INVALID_REQUEST",
    "UNAUTHENTICATED",
    "FORBIDDEN",
    "POLICY_BLOCKED",
    "NOT_FOUND",
    "PAYLOAD_TOO_LARGE",
    "RATE_LIMITED",
    "PROVIDER_ERROR",
    "PRIVACY_UNAVAILABLE",
    "PROVIDER_TIMEOUT",
]
MODEL_ID = "^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$"


LOGIN_D1 = (
    "Every well-formed attempt counts against the login limits (per client and global, 429 with\n"
    "`Retry-After`). Requests that cannot be a login of the console are refused before, without\n"
    "counting: `Sec-Fetch-Site` other than `same-origin`, an `Origin` that is not an allowed\n"
    "host (`null` included) or, without `Sec-Fetch-Site`, not exactly the request's own origin\n"
    "give 403 `FORBIDDEN` with `details.reason: CSRF_CHECK_FAILED`; a body not declared as\n"
    "`application/json` gives 415 (CS-05, CS-06, ADR-023 AB-2).\n\n"
    "A wrong, empty or overlong password (more than 256 characters) gives the same generic\n"
    "401 `UNAUTHENTICATED` and counts; a missing field, a wrong JSON type or invalid JSON gives\n"
    "400 `INVALID_REQUEST`. Audit (admin stream, without content): `session.created`,\n"
    "`session.revoked` with `reason: replaced` for a session presented with the login, and\n"
    "`auth.login_failed` with `reason: invalid_credentials` and no actor identity. Throttled\n"
    "(429) and refused requests (400, 403, 415) write no event. If the events of a successful\n"
    "login cannot be written, the new session is ended again and the answer is 503 without a\n"
    "cookie.\n"
)
LOGOUT_D1 = (
    "Writes `session.revoked` with `reason: logout`. If that audit event cannot be written,\n"
    "the session is ended and the cookie cleared all the same (204); the failure is logged.\n"
)
AUDIT_EVENT_TYPES_D1 = (
    "Dotted event name, for example `request.started`, `request.completed`, `request.blocked`,\n"
    "`request.failed`, `preview.completed`, `policy.created`, `policy.activated`, `api_key.revoked`,\n"
    "`audit.read`. D1 admin stream (proposal D1-10, ZU-08): `session.created`, `session.revoked`,\n"
    "`auth.login_failed`. Open catalogue: clients must tolerate unknown values.\n"
)
AUDIT_REASON_D1 = {
    "type": "string",
    "enum": ["replaced", "logout", "invalid_credentials"],
    "x-d1-proposal": "D1-10",
    "description": (
        "Admin events only, closed list: `session.revoked` `replaced` (new login in the same "
        "browser) or `logout`; `auth.login_failed` failure class `invalid_credentials` (wrong, "
        "empty or overlong password)."
    ),
}
HOST_D1 = (
    "D1 deviation (ADR-023 AB-10): a request whose `Host` header is missing, repeated or not an\n"
    "allowed host name is answered 400 `INVALID_REQUEST` before routing, on every path.\n"
)


def _auth_paths() -> dict[str, Any]:
    login = {
        "operationId": "login",
        "summary": "Demo administrator login (D1 proposal, ADR-010)",
        "description": LOGIN_D1,
        "x-d1-proposal": "ADR-010",
        "security": [],
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/LoginRequest"}}
            },
        },
        "responses": {
            "200": {
                "description": "Session created. Sets the HttpOnly session cookie.",
                "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/LoginResponse"}}
                },
            },
            "400": {"$ref": "#/components/responses/InvalidRequest"},
            "401": {"$ref": "#/components/responses/Unauthenticated"},
            "403": {"$ref": "#/components/responses/Forbidden"},
            "415": {"$ref": "#/components/responses/UnsupportedMediaType"},
            "429": {"$ref": "#/components/responses/RateLimited"},
            "503": {"$ref": "#/components/responses/ServiceUnavailable"},
        },
    }
    logout = {
        "operationId": "logout",
        "summary": "End the demo session (D1 proposal, ADR-010)",
        "description": LOGOUT_D1,
        "x-d1-proposal": "ADR-010",
        "security": [{"sessionCookie": [], "csrfToken": []}],
        "responses": {
            "204": {"description": "Session ended, cookie cleared."},
            "400": {"$ref": "#/components/responses/InvalidRequest"},
            "401": {"$ref": "#/components/responses/Unauthenticated"},
            "403": {"$ref": "#/components/responses/Forbidden"},
        },
    }
    return {"/api/v1/auth/login": {"post": login}, "/api/v1/auth/logout": {"post": logout}}


def _collect(node: Any, components: dict[str, Any], needed: set[tuple[str, str]]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str) and value.startswith("#/components/"):
                _, _, kind, name = value.split("/", 3)
                if (kind, name) not in needed and name in components.get(kind, {}):
                    needed.add((kind, name))
                    _collect(components[kind][name], components, needed)
            else:
                _collect(value, components, needed)
    elif isinstance(node, list):
        for item in node:
            _collect(item, components, needed)


def _patch_schemas(schemas: dict[str, Any]) -> None:
    schemas["ErrorCode"]["enum"] = TEN_CODES
    schemas["LoginRequest"] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["password"],
        "x-d1-proposal": "ADR-010",
        "properties": {
            "password": {
                "type": "string",
                "writeOnly": True,
                "description": (
                    "At most 256 characters are accepted. An empty or longer password is "
                    "answered like a wrong one (401), not with 400."
                ),
            }
        },
    }
    schemas["LoginResponse"] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["csrf_token"],
        "x-d1-proposal": "ADR-010",
        "properties": {"csrf_token": {"type": "string", "minLength": 32, "maxLength": 128}},
    }
    schemas["Me"]["properties"]["csrf_token"] = {
        "type": "string",
        "x-d1-proposal": "ADR-010",
        "description": "CSRF token of the current session; absent for API keys.",
    }
    schemas["AuditEventType"]["description"] = AUDIT_EVENT_TYPES_D1
    schemas["AuditEvent"]["properties"]["reason"] = copy.deepcopy(AUDIT_REASON_D1)
    entities = schemas["PolicyEntity"]["enum"]
    if "IP_ADDRESS" not in entities:
        entities.insert(entities.index("PERSON"), "IP_ADDRESS")
    definition = schemas["PolicyDefinition"]
    definition["properties"]["schema_version"] = {
        "type": "integer",
        "const": 2,
        "x-d1-proposal": "AEV-02",
    }
    definition["properties"]["custom_terms"] = {
        "type": "array",
        "maxItems": 50,
        "x-d1-proposal": "AEV-02",
        "description": "Confidential tenant terms (class CONFIDENTIAL). Never in audit or errors.",
        "items": {"type": "string", "minLength": 2, "maxLength": 64},
    }
    definition["properties"]["unknown_content"] = {"type": "string", "const": "block"}
    if "custom_terms" not in definition["required"]:
        definition["required"].insert(definition["required"].index("uncertain"), "custom_terms")
    schemas["ChatCompletionRequest"]["properties"]["max_tokens"]["description"] = (
        "Upper bound of generated tokens, including the reasoning tokens of models with a "
        "reasoning phase. If omitted, the server applies the route default (D1: 2048 for all "
        "routes)."
    )
    config = schemas["ProviderConfig"]["properties"]
    config["model"] = {"type": ["string", "null"], "x-d1-proposal": "D1", "pattern": MODEL_ID}
    config["model_alias"] = {
        "type": ["string", "null"],
        "x-d1-proposal": "D1",
        "pattern": "^[a-z0-9][a-z0-9._-]{0,63}$",
    }
    create = schemas["ProviderConfigCreateRequest"]["properties"]
    create["model"] = {"type": "string", "x-d1-proposal": "D1", "pattern": MODEL_ID}
    create["enabled"] = {"type": "boolean", "default": True, "x-d1-proposal": "D1"}
    create["name"] = {"type": "string", "enum": ["demo", "openai", "anthropic", "gemini"]}
    schemas["PrivacyPreviewResponse"]["properties"]["detector"] = {
        "type": "string",
        "x-d1-proposal": "D1",
        "description": "Detector that ran, e.g. heuristic or ollama:<model>.",
    }
    schemas["AdapterType"]["enum"] = [
        "openai_compatible_external",
        "anthropic",
        "google_gemini",
        "demo_offline",
    ]


ACTIVATE_D1 = (
    "D1 deviation (ADR-023): there is one demo admin and no four-eyes check. `If-Match` is "
    "optional;\nwhen it is sent and stale the answer is 412 with code `INVALID_REQUEST`.\n"
)
PROVIDER_CONFIGS_D1 = (
    "D1 deviation (ADR-023): POST is an upsert by `name` (fixed names `demo`, `openai`, "
    "`anthropic`,\n`gemini`) and answers 201 for create and update. There is no review step: "
    "`enabled: true` stores\nstatus `approved`, `enabled: false` stores `disabled`. While "
    "`GATEWAY_ALLOW_REAL_PROVIDERS` is off,\nenabling a real provider answers 403 `FORBIDDEN` "
    "with `details.reason: REAL_PROVIDERS_DISABLED`.\nAt startup the gateway creates a disabled "
    "configuration for each real provider whose key is set in\nthe environment, so the admin "
    "only enables it.\n"
)


def _with_d1_note(operation: dict[str, Any], note: str) -> dict[str, Any]:
    """Append the D1 deviation to the description and mark it right after the description."""
    result: dict[str, Any] = {}
    for key, value in operation.items():
        if key == "description":
            result[key] = value.rstrip("\n") + "\n\n" + note
            result["x-d1-proposal"] = "D1"
        else:
            result[key] = value
    return result


def _patch_paths(paths: dict[str, Any]) -> None:
    """D1 deviations of single operations (ADR-023); examples must pass the D1 validators."""
    create = paths["/api/v1/policies"]["post"]["requestBody"]["content"]["application/json"]
    definition = create["examples"]["draft"]["value"]["definition"]
    patched: dict[str, Any] = {}
    for key, value in definition.items():
        if key == "uncertain":
            patched["custom_terms"] = []
        patched[key] = value
    patched["schema_version"] = 2
    patched["unknown_content"] = "block"
    create["examples"]["draft"]["value"]["definition"] = patched

    activate = paths["/api/v1/policies/{policy_id}/activate"]
    activate["post"] = _with_d1_note(activate["post"], ACTIVATE_D1)

    for health in ("/health/live", "/health/ready"):
        operation = paths[health]["get"]
        responses = {
            **operation["responses"],
            "400": {"$ref": "#/components/responses/InvalidRequest"},
        }
        operation["responses"] = dict(sorted(responses.items()))
        paths[health]["get"] = _with_d1_note(operation, HOST_D1)

    configs = paths["/api/v1/provider-configs"]
    configs["post"] = _with_d1_note(configs["post"], PROVIDER_CONFIGS_D1)
    body = configs["post"]["requestBody"]["content"]["application/json"]
    example = body["examples"]["create"]["value"]
    example.update({"name": "openai", "endpoint_ref": "openai", "region_claim": "US"})


def main() -> None:
    source = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    info = copy.deepcopy(source["info"])
    info["title"] = "Gateway AI API (Demo D1 excerpt)"
    info["version"] = "0.1.0-d1"
    info["description"] = (
        "Excerpt of gateway-v1.yaml for demo release D1 (docs/backlog/release-d1-demo.md, "
        "ticket D1-02). Subset of gateway-v1.yaml except the parts marked x-d1-proposal: "
        "login and logout routes and csrf_token on Me (ADR-010), reason on audit events and "
        "the session and login event types (D1-10), policy definition "
        "schema_version 2 with IP_ADDRESS and custom_terms (AEV-02), model and model_alias on "
        "provider configs, detector on the preview response. Error codes are reduced to the "
        "ten codes of Master v0.2 section 06.\n\n"
        "Inbound rules of D1 (ADR-023 AB-2, AB-10): every path answers 400 INVALID_REQUEST "
        "before routing when the Host header is not an allowed host name (127.0.0.1, "
        "localhost and [::1] with any port, plus GATEWAY_ALLOWED_HOSTS). A request with an "
        "Authorization header and the session cookie together is answered 401 "
        "UNAUTHENTICATED (CK-03). A state-changing request with the session cookie needs, "
        "besides X-CSRF-Token, Sec-Fetch-Site same-origin (an Origin, if sent, of an allowed "
        "host) or, without Sec-Fetch-Site, an Origin exactly equal to the request's own origin "
        "(scheme, host and port of the Host header; never null); otherwise 403 FORBIDDEN with "
        "details.reason CSRF_CHECK_FAILED (CS-05)."
    )
    out: dict[str, Any] = {
        "openapi": source["openapi"],
        "info": info,
        "servers": source.get("servers", []),
        "tags": source.get("tags", []),
        "security": source.get("security", []),
        "paths": {},
        "components": {},
    }
    for path, methods in D1_OPERATIONS.items():
        item = source["paths"][path]
        out["paths"][path] = {
            k: copy.deepcopy(v) for k, v in item.items() if k in methods or k == "parameters"
        }
    out["paths"].update(_auth_paths())
    _patch_paths(out["paths"])
    needed: set[tuple[str, str]] = set()
    _collect(out["paths"], source["components"], needed)
    for kind, name in sorted(needed):
        out["components"].setdefault(kind, {})[name] = copy.deepcopy(
            source["components"][kind][name]
        )
    out["components"]["securitySchemes"] = copy.deepcopy(source["components"]["securitySchemes"])
    _patch_schemas(out["components"]["schemas"])
    header = (
        "# Generated from gateway-v1.yaml by scripts/gen_openapi_d1.py (ticket D1-02).\n"
        "# Edit the generator, not this file.\n"
    )
    body = yaml.safe_dump(out, sort_keys=False, allow_unicode=True, width=110)
    TARGET.write_text(header + body, encoding="utf-8")


if __name__ == "__main__":
    main()
