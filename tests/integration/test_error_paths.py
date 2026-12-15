"""Error paths of the app skeleton (review of PR #4): unexpected exceptions, HTTPException
mapping and strict body reading. Every error carries the envelope, the request id and the
security headers, and no log line carries request content."""

from __future__ import annotations

import logging
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.platform.config import Settings
from gateway.platform.middleware import CONTENT_SECURITY_POLICY
from gateway.platform.strict_json import read_json_body
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request

#: Synthetic content that must never show up in a response or a log record.
CONTENT = "Anna Muster CH93 0076 2011 6238 5295 7"


def _boom() -> None:
    raise RuntimeError(CONTENT)


def _http_error(status: int) -> None:
    headers = {"WWW-Authenticate": "Bearer", "X-Debug": CONTENT}
    raise StarletteHTTPException(status_code=status, headers=headers)


def _broken_stream() -> StreamingResponse:
    def chunks() -> Iterator[bytes]:
        yield b"partial"
        raise ValueError(CONTENT)

    return StreamingResponse(chunks(), media_type="text/plain")


async def _json_echo(request: Request) -> dict[str, object]:
    body = await read_json_body(request)
    return {"keys": len(body) if isinstance(body, dict) else 0}


@pytest.fixture
def app(settings: Settings, bare_services: Services) -> FastAPI:
    app = create_app(settings, services=bare_services)
    app.add_api_route("/test/boom", _boom)
    app.add_api_route("/test/http/{status}", _http_error)
    app.add_api_route("/test/stream", _broken_stream)
    app.add_api_route("/test/json", _json_echo, methods=["POST"])
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # Default ``raise_server_exceptions=True``: an exception escaping the app fails the test.
    with TestClient(app) as test_client:
        yield test_client


def _assert_no_content_logged(caplog: pytest.LogCaptureFixture) -> None:
    for record in caplog.records:
        assert record.exc_info is None
        assert CONTENT not in record.getMessage()
        assert all(CONTENT not in str(value) for value in vars(record).values())


def _assert_envelope(response_headers: dict[str, str], body: dict[str, object]) -> None:
    error = body["error"]
    assert isinstance(error, dict)
    assert error["request_id"] == response_headers["x-request-id"]
    assert response_headers["x-request-id"].startswith("req_")
    assert response_headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert response_headers["x-content-type-options"] == "nosniff"
    assert response_headers["cache-control"] == "no-store"
    assert response_headers["x-should-retry"] == "false"


def test_unhandled_exception_is_answered_fail_closed(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    response = client.get("/test/boom")
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "PRIVACY_UNAVAILABLE"
    _assert_envelope(dict(response.headers), body)
    assert CONTENT not in response.text
    errors = [r for r in caplog.records if r.getMessage() == "unexpected_error"]
    assert len(errors) == 1
    assert errors[0].__dict__["error_type"] == "RuntimeError"
    assert errors[0].__dict__["request_id"] == response.headers["x-request-id"]
    assert errors[0].__dict__["error_origin"].startswith("test_error_paths.py:")
    access = [r for r in caplog.records if r.getMessage() == "request_done"]
    assert access[0].__dict__["status"] == 503
    _assert_no_content_logged(caplog)


def test_exception_after_response_start_is_not_reraised(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    response = client.get("/test/stream")
    # The answer had already started; it is cut off, never completed with an error body.
    assert response.status_code == 200
    assert CONTENT not in response.text
    assert [r.__dict__["error_type"] for r in caplog.records if r.name == "gateway.errors"] == [
        "ValueError"
    ]
    _assert_no_content_logged(caplog)


def test_http_5xx_is_reported_as_privacy_unavailable(client: TestClient) -> None:
    response = client.get("/test/http/500")
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "PRIVACY_UNAVAILABLE"
    _assert_envelope(dict(response.headers), body)


@pytest.mark.parametrize(
    ("status", "code"),
    [(401, "UNAUTHENTICATED"), (415, "INVALID_REQUEST"), (418, "INVALID_REQUEST")],
)
def test_http_4xx_mapping_and_header_allowlist(client: TestClient, status: int, code: str) -> None:
    response = client.get(f"/test/http/{status}")
    assert response.status_code == (400 if status == 418 else status)
    assert response.json()["error"]["code"] == code
    assert response.headers["www-authenticate"] == "Bearer"
    assert "x-debug" not in response.headers
    assert CONTENT not in response.text


def test_method_not_allowed_keeps_allow_header(client: TestClient) -> None:
    response = client.post("/health/live")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert response.headers["allow"] == "GET"


@pytest.mark.parametrize(
    "content_type",
    ["application/json; charset=latin-1", "text/plain", "application/json; charset=utf-16"],
)
def test_json_body_needs_utf8_json_content_type(client: TestClient, content_type: str) -> None:
    response = client.post(
        "/test/json", content=b'{"a": 1}', headers={"content-type": content_type}
    )
    assert response.status_code == 415
    assert response.json()["error"]["details"] == {"reason": "UNSUPPORTED_FEATURE"}


@pytest.mark.parametrize(
    "content_type",
    ["application/json", "application/json; charset=UTF-8", 'application/json;charset="utf-8"'],
)
def test_json_body_accepts_utf8(client: TestClient, content_type: str) -> None:
    response = client.post(
        "/test/json", content=b'{"a": 1}', headers={"content-type": content_type}
    )
    assert response.status_code == 200
    assert response.json() == {"keys": 1}


@pytest.mark.parametrize(
    "raw", [b'{"a": 1e999}', b'{"a": -1e999}', b'{"a": "\\ud800"}', b'{"\\udc00": 1}']
)
def test_json_body_rejects_non_finite_numbers_and_lone_surrogates(
    client: TestClient, raw: bytes
) -> None:
    response = client.post("/test/json", content=raw, headers={"content-type": "application/json"})
    assert response.status_code == 400
    assert response.json()["error"]["details"] == {"reason": "MALFORMED_JSON"}
