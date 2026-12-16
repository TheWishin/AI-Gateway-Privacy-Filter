"""``data_plane_principal``: gateway API keys and session plus CSRF (D1-10, T06 part)."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from gateway.api.deps import api_key_actor_ref
from gateway.application.services import Services
from gateway.domain.stores import DEMO_ADMIN_ACTOR, DEMO_SERVICE_ACCOUNT_ID, StoreError
from gateway.platform.config import Settings

from tests.conftest import SAME_ORIGIN_HEADERS
from tests.integration.control_plane.conftest import AdminClient, build_app
from tests.integration.control_plane.fakes import FakeClock, FakeStores

KEYS_PATH = f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"


def _issue(admin: AdminClient, days: int = 30) -> dict[str, str]:
    response = admin.post(KEYS_PATH, json={"expires_in_days": days})
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body, dict)
    return body


def _bearer(secret: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {secret}"}


@pytest.fixture
def bare(client: TestClient) -> TestClient:
    """Client without cookies on the same app."""
    return TestClient(client.app, raise_server_exceptions=False)


def test_key_lifecycle_created_shown_once_revoked_then_rejected(
    admin: AdminClient, bare: TestClient
) -> None:
    created = _issue(admin)
    secret = created["secret"]
    assert re.fullmatch(r"gwk_[a-z0-9]{8}_[A-Za-z0-9_-]{43}", secret)
    assert secret.startswith(created["prefix"] + "_")

    listed = admin.get(KEYS_PATH).json()["data"]
    assert [item["id"] for item in listed] == [created["id"]]
    assert "secret" not in listed[0]
    assert secret not in admin.get(KEYS_PATH).text

    ok = bare.post("/__probe__", headers=_bearer(secret))
    assert ok.status_code == 200
    assert ok.json() == {
        "kind": "api_key",
        "actor_ref": api_key_actor_ref(created["id"]),
        "key_id": created["id"],
    }
    assert re.fullmatch(r"act_[A-Za-z0-9]{8,40}", ok.json()["actor_ref"])

    assert admin.delete(f"/api/v1/keys/{created['id']}").status_code == 204
    rejected = bare.post("/__probe__", headers=_bearer(secret))
    assert rejected.status_code == 401
    assert rejected.headers["www-authenticate"] == "Bearer"
    assert rejected.json()["error"]["code"] == "UNAUTHENTICATED"
    assert secret not in rejected.text


def test_expired_key_is_rejected(admin: AdminClient, bare: TestClient, clock: FakeClock) -> None:
    secret = _issue(admin, days=1)["secret"]
    assert bare.get("/__probe__", headers=_bearer(secret)).status_code == 200
    clock.advance(timedelta(days=1))
    assert bare.get("/__probe__", headers=_bearer(secret)).status_code == 401


@pytest.mark.parametrize(
    "authorization",
    [
        "Bearer " + "gwk_" + "abcd1234_" + "A" * 43,  # well-formed, never issued
        "Bearer " + "gwk_" + "ABCD1234_" + "A" * 43,  # upper-case prefix
        "Bearer " + "sk-" + "proj-" + "A" * 40,  # provider key format, never a gateway key
        "Bearer",
        "Basic YWRtaW46eA==",
        "gwk_abcd1234",
    ],
)
def test_invalid_credentials_are_401(bare: TestClient, authorization: str) -> None:
    response = bare.post("/__probe__", headers={"Authorization": authorization})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"]["message"].startswith("Die Anmeldung fehlt")


def test_store_returning_revoked_record_is_still_rejected(
    admin: AdminClient, bare: TestClient, fake_stores: FakeStores, clock: FakeClock
) -> None:
    secret = _issue(admin)["secret"]
    original = fake_stores.api_keys.verify

    def leaky_verify(presented: str, *, now: object) -> object:
        record = original(presented, now=clock())
        assert record is not None
        from dataclasses import replace

        return replace(record, revoked_at=clock())

    fake_stores.api_keys.verify = leaky_verify  # type: ignore[method-assign,assignment]
    assert bare.get("/__probe__", headers=_bearer(secret)).status_code == 401


def test_key_without_stores_is_503(settings: Settings, services: Services) -> None:
    services.stores = None
    client = TestClient(build_app(settings, services), raise_server_exceptions=False)
    response = client.get("/__probe__", headers=_bearer("gwk_" + "abcd1234_" + "A" * 43))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"


def test_store_error_during_verify_is_503(
    admin: AdminClient, bare: TestClient, fake_stores: FakeStores
) -> None:
    secret = _issue(admin)["secret"]

    def failing_verify(presented: str, *, now: object) -> None:
        raise StoreError

    fake_stores.api_keys.verify = failing_verify  # type: ignore[method-assign,assignment]
    response = bare.get("/__probe__", headers=_bearer(secret))
    assert response.status_code == 503


def test_session_get_without_csrf_is_allowed(admin: AdminClient) -> None:
    response = admin.client.get("/__probe__")
    assert response.status_code == 200
    assert response.json()["kind"] == "session"
    assert response.json()["actor_ref"] == DEMO_ADMIN_ACTOR


def test_session_post_needs_csrf(admin: AdminClient) -> None:
    missing = admin.client.post(
        "/__probe__", json={"text": "Anna Muster"}, headers=SAME_ORIGIN_HEADERS
    )
    assert missing.status_code == 403
    assert missing.json()["error"]["details"] == {"reason": "CSRF_CHECK_FAILED"}
    ok = admin.post("/__probe__", json={"text": "Anna Muster"})
    assert ok.status_code == 200
    assert ok.json()["kind"] == "session"


def test_no_credentials_is_401(bare: TestClient) -> None:
    response = bare.post("/__probe__")
    assert response.status_code == 401


def test_invalid_key_never_falls_back_to_session(admin: AdminClient) -> None:
    response = admin.post(
        "/__probe__", headers={"Authorization": "Bearer " + "gwk_" + "abcd1234_" + "B" * 43}
    )
    assert response.status_code == 401


def test_valid_key_together_with_session_cookie_is_401(
    admin: AdminClient, bare: TestClient
) -> None:
    """CK-03, OL-T24, threat model 9.3: a request with both credentials is refused, never
    resolved to one of them. The web console never sends an Authorization header."""
    secret = _issue(admin)["secret"]
    response = admin.client.post("/__probe__", headers=_bearer(secret))
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    with_csrf = admin.post("/__probe__", headers=_bearer(secret))
    assert with_csrf.status_code == 401
    assert bare.post("/__probe__", headers=_bearer(secret)).json()["kind"] == "api_key"
    assert admin.post("/__probe__").json()["kind"] == "session"


def test_repeated_authorization_header_is_401(admin: AdminClient, bare: TestClient) -> None:
    secret = _issue(admin)["secret"]
    response = bare.get("/__probe__", headers=[("Authorization", f"Bearer {secret}")] * 2)
    assert response.status_code == 401


def test_me_with_api_key_shows_service_account(admin: AdminClient, bare: TestClient) -> None:
    secret = _issue(admin)["secret"]
    response = bare.get("/api/v1/me", headers=_bearer(secret))
    assert response.status_code == 200
    body = response.json()
    assert body["actor_type"] == "service_account"
    assert body["memberships"] == []
    # gateway-d1.yaml: csrf_token is a string, "absent for API keys" (left out, not null).
    assert "csrf_token" not in body
    assert set(body["permissions"]) == {"chat:invoke", "models:read", "privacy:preview"}
