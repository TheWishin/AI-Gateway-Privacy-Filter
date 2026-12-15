"""Error catalogue as acceptance table (D1-08; epic-01 section 5, T07, T25 proposal).

One row per code of section 06: status, code, fixed German message, request id equal to the
header, no raw values, and whether the provider was (or may have been) called.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

import httpx
import pytest
from gateway.application.data.errors import OUTPUT_BLOCKED_MESSAGE
from gateway.domain.providers import ProviderError, ProviderReason
from gateway.platform.errors import HTTP_STATUS, MESSAGES, ErrorCode
from gateway.platform.ratelimit import SlidingWindowLimiter
from gw_privacy.types import Action, BlockReason, InspectionResult

from tests.conftest import REPO_ROOT
from tests.integration.data_plane.conftest import DataPlane, PlaneFactory
from tests.integration.data_plane.fakes import AHV, CANARIES, CANARY, EMAIL, PERSON_NAME

ERRORS_JSON = "docs/design/api/examples/errors.json"


@dataclass(frozen=True)
class Row:
    name: str
    code: ErrorCode
    status: int
    provider_called: bool
    act: Callable[[DataPlane], httpx.Response]
    authenticated: bool = True


def _chat(plane: DataPlane, **body: object) -> httpx.Response:
    payload: dict[str, object] = {
        "model": "demo",
        "messages": [{"role": "user", "content": f"Hallo {PERSON_NAME}, {EMAIL}, {CANARY}"}],
    }
    payload.update(body)
    return plane.client.post("/v1/chat/completions", json=payload)


def _raw(plane: DataPlane, raw: bytes) -> httpx.Response:
    return plane.client.post(
        "/v1/chat/completions", content=raw, headers={"content-type": "application/json"}
    )


def _provider_fails(reason: ProviderReason) -> Callable[[DataPlane], httpx.Response]:
    def act(plane: DataPlane) -> httpx.Response:
        plane.provider.error = ProviderError(reason)
        return _chat(plane)

    return act


def _rate_limited(plane: DataPlane) -> httpx.Response:
    plane.app.state.preview_limiters = {
        "api_key": SlidingWindowLimiter(1, 60.0),
        "session": SlidingWindowLimiter(1, 60.0),
    }
    plane.client.post("/api/v1/privacy/preview", json={"model": "demo", "text": "Hallo"})
    return plane.client.post("/api/v1/privacy/preview", json={"model": "demo", "text": CANARY})


def _detector_down(plane: DataPlane) -> httpx.Response:
    plane.core.inspect_override = lambda texts: InspectionResult(
        decision=Action.BLOCK, category_counts={}, block_reason=BlockReason.DETECTION_INCOMPLETE
    )
    return _chat(plane)


ROWS = [
    Row(
        "unknown-field",
        ErrorCode.INVALID_REQUEST,
        400,
        False,
        lambda p: _chat(p, **{"x-" + CANARY: 1}),
    ),
    Row(
        "duplicate-key",
        ErrorCode.INVALID_REQUEST,
        400,
        False,
        lambda p: _raw(p, b'{"model":"demo","model":"x","messages":[]}'),
    ),
    Row("stream-true", ErrorCode.INVALID_REQUEST, 400, False, lambda p: _chat(p, stream=True)),
    Row(
        "31-messages",
        ErrorCode.INVALID_REQUEST,
        400,
        False,
        lambda p: _chat(p, messages=[{"role": "user", "content": CANARY}] * 31),
    ),
    Row("no-credentials", ErrorCode.UNAUTHENTICATED, 401, False, _chat, authenticated=False),
    Row(
        "model-not-approved",
        ErrorCode.FORBIDDEN,
        403,
        False,
        lambda p: _chat(p, model="unapproved-route"),
    ),
    Row(
        "policy-blocked",
        ErrorCode.POLICY_BLOCKED,
        403,
        False,
        lambda p: _chat(p, messages=[{"role": "user", "content": f"AHV {AHV}"}]),
    ),
    Row(
        "undefined-path",
        ErrorCode.NOT_FOUND,
        404,
        False,
        lambda p: p.client.post("/v1/completions", json={"prompt": CANARY}),
    ),
    Row(
        "payload-too-large",
        ErrorCode.PAYLOAD_TOO_LARGE,
        413,
        False,
        lambda p: _raw(p, b'{"model":"demo","messages":"' + b"a" * 65_537 + b'"}'),
    ),
    Row("rate-limited", ErrorCode.RATE_LIMITED, 429, False, _rate_limited),
    Row(
        "provider-error",
        ErrorCode.PROVIDER_ERROR,
        502,
        True,
        _provider_fails(ProviderReason.UPSTREAM_UNAVAILABLE),
    ),
    Row("privacy-unavailable", ErrorCode.PRIVACY_UNAVAILABLE, 503, False, _detector_down),
    Row(
        "provider-timeout",
        ErrorCode.PROVIDER_TIMEOUT,
        504,
        True,
        _provider_fails(ProviderReason.READ_TIMEOUT),
    ),
]


def test_table_covers_every_code() -> None:
    assert {row.code for row in ROWS} == set(ErrorCode)


@pytest.mark.parametrize("row", ROWS, ids=[row.name for row in ROWS])
def test_error_catalogue(make_plane: PlaneFactory, row: Row) -> None:
    plane = make_plane(principal=None) if not row.authenticated else make_plane()
    response = row.act(plane)

    assert response.status_code == row.status == HTTP_STATUS[row.code]
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert error["code"] == row.code.value
    assert error["message"] == MESSAGES[row.code]
    assert error["request_id"] == response.headers["x-request-id"]
    assert error["request_id"].startswith("req_")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-should-retry"] == "false"
    for canary in CANARIES:
        assert canary not in response.text
    assert bool(plane.provider.requests) is row.provider_called
    if row.code is ErrorCode.UNAUTHENTICATED:
        assert response.headers["www-authenticate"] == "Bearer"
    if row.code is ErrorCode.RATE_LIMITED:
        assert response.headers["retry-after"].isdigit()


def test_messages_match_the_documented_catalogue() -> None:
    """The fixed texts equal docs/design/api/examples/errors.json (T25 proposal)."""
    documented = json.loads((REPO_ROOT / ERRORS_JSON).read_text("utf-8"))
    for entry in documented["errors"]:
        code = ErrorCode(entry["code"])
        assert entry["http_status"] == HTTP_STATUS[code]
        assert entry["body"]["error"]["message"] == MESSAGES[code]
    variants = [v["body"]["error"] for v in documented["proposed_variants"]]
    [output_blocked] = [v for v in variants if v["details"].get("stage") == "output"]
    assert output_blocked["message"] == OUTPUT_BLOCKED_MESSAGE


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("POST", "/v1/chat/completions", {"model": "demo", "messages": []}),
        ("GET", "/v1/models", None),
        ("POST", "/api/v1/privacy/preview", {"model": "demo", "text": CANARY}),
    ],
)
def test_every_data_plane_route_requires_authentication(
    make_plane: PlaneFactory, method: str, path: str, payload: object
) -> None:
    plane = make_plane(principal=None)
    response = plane.client.request(method, path, json=payload)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
    assert plane.core.inspect_calls == []
    assert plane.registry.routes_calls == 0
    assert plane.registry.resolve_calls == []
    assert plane.provider.requests == []
