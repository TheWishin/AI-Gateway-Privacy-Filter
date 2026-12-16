"""Skeleton behaviour of the app (D1-01/D1-02): health, headers, error envelope, fail closed."""

from __future__ import annotations

from fastapi.testclient import TestClient
from gateway.platform.middleware import CONTENT_SECURITY_POLICY


def test_health_live(bare_client: TestClient) -> None:
    response = bare_client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_security_headers_on_every_response(bare_client: TestClient) -> None:
    for response in (bare_client.get("/health/live"), bare_client.get("/api/v1/unknown")):
        assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-dns-prefetch-control"] == "off"
        assert response.headers["x-request-id"].startswith("req_")
        assert "server" not in response.headers


def test_client_request_id_is_ignored(bare_client: TestClient) -> None:
    response = bare_client.get("/health/live", headers={"X-Request-Id": "req_attacker"})
    assert response.headers["x-request-id"] != "req_attacker"


def test_unknown_route_returns_envelope(bare_client: TestClient) -> None:
    response = bare_client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["request_id"] == response.headers["x-request-id"]
    assert response.headers["x-should-retry"] == "false"


def test_ready_is_unavailable_without_components(bare_client: TestClient) -> None:
    response = bare_client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_no_openapi_or_docs_exposed(bare_client: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert bare_client.get(path).status_code == 404
