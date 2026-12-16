"""Audit events of the demo admin login and logout over HTTP (D1-10, ZU-08), the generic 401 for
empty and overlong passwords, and the failure handling when the audit cannot be written.

Event catalogue: docs/design/observability/audit-ereignisse.md section 10. Synthetic values
only; ``testclient`` is the client address of Starlette's ``TestClient``.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from gateway.application.control.login import PASSWORD_MAX_LENGTH
from gateway.application.control.state import LOGIN_LIMIT_PER_CLIENT, ControlPlaneState
from gateway.application.services import Services
from gateway.domain.stores import ANONYMOUS_ACTOR, DEMO_ADMIN_ACTOR
from gateway.platform.config import Settings
from gateway.platform.errors import MESSAGES, ErrorCode
from gateway.platform.ratelimit import SlidingWindowLimiter
from httpx import Response

from tests.conftest import SAME_ORIGIN_HEADERS, assert_not_logged
from tests.integration.control_plane.conftest import PASSWORD, AdminClient, build_app, login
from tests.integration.control_plane.contract import contract_problems
from tests.integration.control_plane.fakes import FakeClock, FakeStores

AUDIT = "/api/v1/audit/events"
LOGIN = "/api/v1/auth/login"
OVERLONG = "p" * (PASSWORD_MAX_LENGTH + 1)
CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Origin": "https://ads.example"}
CLIENT_ADDRESS = "testclient"


class MonotonicClock:
    def __init__(self) -> None:
        self.value = 1000.0

    def __call__(self) -> float:
        return self.value


def _limited_client(settings: Settings, services: Services, per_client: int) -> TestClient:
    monotonic = MonotonicClock()
    services.control = ControlPlaneState(
        login_per_client=SlidingWindowLimiter(per_client, 60.0, clock=monotonic),
        login_global=SlidingWindowLimiter(100, 60.0, clock=monotonic),
    )
    return TestClient(build_app(settings, services), raise_server_exceptions=False)


def _types(fake_stores: FakeStores) -> list[str]:
    return [event.event_type for event in fake_stores.audit.admin_events()]


def _assert_generic_401(response: Response) -> None:
    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "UNAUTHENTICATED"
    assert error["message"] == MESSAGES[ErrorCode.UNAUTHENTICATED]
    assert "details" not in error
    assert response.headers["www-authenticate"] == "Bearer"
    assert "set-cookie" not in response.headers


# --- Events -------------------------------------------------------------------------------------


def test_login_relogin_and_logout_write_session_events(
    client: TestClient, fake_stores: FakeStores, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    first = login(client)
    first_id = client.cookies.get("gw_session")
    clock.advance(timedelta(seconds=1))
    second = login(client)  # the cookie of the first session is sent along
    clock.advance(timedelta(seconds=1))
    csrf = second.json()["csrf_token"]
    headers = {**SAME_ORIGIN_HEADERS, "X-CSRF-Token": csrf}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    events = fake_stores.audit.admin_events()
    assert [
        (e.event_type, e.actor_ref, e.resource_type, e.resource_id, e.reason) for e in events
    ] == [
        ("session.created", DEMO_ADMIN_ACTOR, "session", None, None),
        ("session.revoked", DEMO_ADMIN_ACTOR, "session", None, "replaced"),
        ("session.created", DEMO_ADMIN_ACTOR, "session", None, None),
        ("session.revoked", DEMO_ADMIN_ACTOR, "session", None, "logout"),
    ]
    second_id = second.cookies.get("gw_session")
    assert first_id is not None and second_id is not None
    secrets = [PASSWORD, first_id, second_id, first.json()["csrf_token"], csrf, CLIENT_ADDRESS]
    for event in events:
        # Only the allowlisted admin fields carry a value.
        assert (event.route, event.policy_version, event.decision, event.status) == (None,) * 4
        assert (event.error_code, event.latency_ms, dict(event.category_counts)) == (None, None, {})
        for secret in secrets:
            assert secret not in repr(event)
    assert "admin_login_succeeded" in caplog.text
    assert_not_logged(caplog, *secrets)


def test_failed_logins_write_login_failed_without_identity(
    client: TestClient, fake_stores: FakeStores
) -> None:
    for password in ("wrong-password-0000", "", OVERLONG):
        _assert_generic_401(login(client, password))
    events = fake_stores.audit.admin_events()
    assert [(e.event_type, e.actor_ref, e.resource_id, e.reason) for e in events] == [
        ("auth.login_failed", ANONYMOUS_ACTOR, None, "invalid_credentials")
    ] * 3
    for event in events:
        assert DEMO_ADMIN_ACTOR not in repr(event)
        for secret in ("wrong-password-0000", OVERLONG, CLIENT_ADDRESS):
            assert secret not in repr(event)
        # No field holds the password length. The random event id and request id are left out:
        # they can contain the same digits by chance.
        assert str(len(OVERLONG)) not in repr(replace(event, event_id="", request_id=""))


def test_read_api_shows_the_reason_within_the_contract(
    admin: AdminClient, client: TestClient, clock: FakeClock
) -> None:
    clock.advance(timedelta(seconds=1))
    _assert_generic_401(login(TestClient(client.app, raise_server_exceptions=False), ""))
    clock.advance(timedelta(seconds=1))
    response = admin.get(AUDIT, params={"stream": "admin"})
    assert response.status_code == 200
    assert contract_problems(response, "GET", AUDIT) == []
    failed, created = response.json()["data"]
    base = {"id", "stream", "event_type", "occurred_at", "request_id", "actor_ref"}
    assert set(failed) == base | {"resource_type", "reason"}
    assert (failed["event_type"], failed["actor_ref"], failed["reason"]) == (
        "auth.login_failed",
        ANONYMOUS_ACTOR,
        "invalid_credentials",
    )
    assert (created["event_type"], set(created)) == ("session.created", base | {"resource_type"})
    filtered = admin.get(AUDIT, params={"stream": "admin", "event_type": "auth.login_failed"})
    assert [e["event_type"] for e in filtered.json()["data"]] == ["auth.login_failed"]


# --- Empty and overlong passwords: generic 401, counted ------------------------------------------


@pytest.mark.parametrize(
    "password",
    ["", OVERLONG, "x" * 1000],
    ids=["empty", "one-over-the-maximum", "far-over-the-maximum"],
)
def test_empty_or_overlong_password_is_the_generic_401(client: TestClient, password: str) -> None:
    wrong = login(client, "wrong-password-0000")
    response = login(client, password)
    _assert_generic_401(response)
    assert response.json()["error"]["message"] == wrong.json()["error"]["message"]


def test_empty_and_overlong_passwords_count_against_the_throttle(
    settings: Settings, services: Services, fake_stores: FakeStores
) -> None:
    client = _limited_client(settings, services, per_client=3)
    for password in ("", OVERLONG, "wrong-password-0000"):
        _assert_generic_401(login(client, password))
    limited = login(client)
    assert limited.status_code == 429
    assert "set-cookie" not in limited.headers
    # Three failed attempts, nothing for the throttled one.
    assert _types(fake_stores) == ["auth.login_failed"] * 3


@pytest.mark.parametrize(
    "body",
    [b"{}", b'{"password": 12345678}', b'{"password": null}', b"{", b'{"password": "x", "u": 1}'],
    ids=["missing-field", "wrong-type", "null", "invalid-json", "extra-field"],
)
def test_malformed_bodies_stay_400_and_write_no_event(
    client: TestClient, fake_stores: FakeStores, body: bytes
) -> None:
    response = client.post(LOGIN, content=body, headers={"content-type": "application/json"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert "set-cookie" not in response.headers
    assert fake_stores.audit.admin_events() == []


def test_body_size_limit_is_kept(client: TestClient, fake_stores: FakeStores) -> None:
    body = b'{"password": "' + b"p" * (5 * 1024) + b'"}'
    response = client.post(LOGIN, content=body, headers={"content-type": "application/json"})
    assert response.status_code == 413
    assert fake_stores.audit.admin_events() == []


# --- No events for refused or throttled requests ------------------------------------------------


@pytest.mark.parametrize(
    ("content_type", "headers", "status"),
    [
        ("application/json", CROSS_SITE, 403),
        ("text/plain", {"Sec-Fetch-Site": "cross-site"}, 403),
        ("text/plain", {}, 415),
        ("application/x-www-form-urlencoded", SAME_ORIGIN_HEADERS, 415),
    ],
    ids=["cross-site-json", "cross-site-text", "text-plain", "form"],
)
def test_requests_refused_before_counting_write_no_event(
    client: TestClient,
    fake_stores: FakeStores,
    content_type: str,
    headers: dict[str, str],
    status: int,
) -> None:
    # More refused requests than the per-client window of the app allows.
    assert LOGIN_LIMIT_PER_CLIENT == 10
    for attempt in range(LOGIN_LIMIT_PER_CLIENT + 2):
        password = PASSWORD if attempt % 2 == 0 else "wrong-password-0000"
        body = b'{"password": "' + password.encode() + b'"}'
        response = client.post(
            LOGIN, content=body, headers={"Content-Type": content_type, **headers}
        )
        assert response.status_code == status
        assert "set-cookie" not in response.headers
    assert fake_stores.audit.admin_events() == []
    # Nothing was counted: the correct login still gets through, it is not throttled (429).
    assert login(client).status_code == 200
    assert _types(fake_stores) == ["session.created"]
    # The window is in force: it ends after the limit of counted attempts, the login included.
    for _ in range(LOGIN_LIMIT_PER_CLIENT - 1):
        _assert_generic_401(login(client, "wrong-password-0000"))
    assert login(client).status_code == 429


def test_throttled_attempts_write_no_event(
    settings: Settings,
    services: Services,
    fake_stores: FakeStores,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = _limited_client(settings, services, per_client=1)
    caplog.set_level(logging.DEBUG)
    _assert_generic_401(login(client, "wrong-password-0000"))
    for password in (PASSWORD, "wrong-password-0000", ""):
        assert login(client, password).status_code == 429
    assert _types(fake_stores) == ["auth.login_failed"]
    # The throttle is the only login log call that is handed the client address.
    assert "admin_login_rate_limited" in caplog.text
    assert_not_logged(caplog, "wrong-password-0000", PASSWORD, CLIENT_ADDRESS)


# --- Failure handling when the audit cannot be written -------------------------------------------


@pytest.mark.parametrize("fault", ["event", "commit"])
def test_login_whose_event_fails_is_503_without_cookie(
    client: TestClient,
    services: Services,
    fake_stores: FakeStores,
    caplog: pytest.LogCaptureFixture,
    fault: str,
) -> None:
    previous = login(client)
    previous_id = client.cookies.get("gw_session")
    assert previous.status_code == 200
    if fault == "event":
        fake_stores.audit.fail_admin = True
    else:
        fake_stores.unit_of_work.fail_commit = True
    caplog.set_level(logging.DEBUG)
    response = login(client)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    assert "set-cookie" not in response.headers
    assert "csrf_token" not in response.text
    # The new session is revoked again; the replaced one stays revoked (security first).
    assert services.control.sessions.count() == 0
    client.cookies.set("gw_session", str(previous_id))
    assert client.get("/api/v1/me").status_code == 401
    assert _types(fake_stores) == ["session.created"]  # the first login only
    assert "admin_event_failed" in caplog.text
    # Every attribute of every record, also the extra= fields that caplog.text leaves out.
    previous_csrf = previous.json()["csrf_token"]
    assert_not_logged(caplog, PASSWORD, str(previous_id), previous_csrf, CLIENT_ADDRESS)


def test_logout_whose_event_fails_still_ends_the_session(
    admin: AdminClient,
    services: Services,
    fake_stores: FakeStores,
    caplog: pytest.LogCaptureFixture,
) -> None:
    session_id = admin.client.cookies.get("gw_session")
    fake_stores.audit.fail_admin = True
    caplog.set_level(logging.DEBUG)
    response = admin.post("/api/v1/auth/logout")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("gw_session=")
    assert "max-age=0" in cookie
    assert services.control.sessions.count() == 0
    admin.client.cookies.set("gw_session", str(session_id))
    assert admin.get("/api/v1/me").status_code == 401
    assert _types(fake_stores) == ["session.created"]
    assert "admin_event_failed" in caplog.text
    assert_not_logged(caplog, PASSWORD, str(session_id), admin.csrf, CLIENT_ADDRESS)


def test_failed_login_whose_event_fails_is_still_401(
    client: TestClient, fake_stores: FakeStores, caplog: pytest.LogCaptureFixture
) -> None:
    fake_stores.audit.fail_admin = True
    caplog.set_level(logging.DEBUG)
    _assert_generic_401(login(client, "wrong-password-0000"))
    assert fake_stores.audit.admin_events() == []
    assert "admin_event_failed" in caplog.text
    assert_not_logged(caplog, "wrong-password-0000", PASSWORD, CLIENT_ADDRESS)
