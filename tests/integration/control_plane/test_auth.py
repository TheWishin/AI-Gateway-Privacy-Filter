"""Demo admin login, session cookie, CSRF and access rules of the control plane (D1-10),
with the Fetch Metadata and Origin rules of CS-05 (OL-T15), the refusal of a key together with
the session cookie (CK-03, OL-T24) and the uncounted refusal of cross-site login posts
(auth-web-03)."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.control.state import ControlPlaneState
from gateway.application.services import Services
from gateway.domain.stores import DEMO_ADMIN_ACTOR, DEMO_SERVICE_ACCOUNT_ID
from gateway.platform.config import Settings, load_settings
from gateway.platform.errors import MESSAGES, ErrorCode
from gateway.platform.ratelimit import SlidingWindowLimiter

from tests.conftest import SAME_ORIGIN_HEADERS, TEST_ENV
from tests.integration.control_plane.conftest import (
    PASSWORD,
    AdminClient,
    build_app,
    login,
)
from tests.integration.control_plane.fakes import FakeClock, FakeStores

UUID_X = "00000000-0000-4000-8000-0000000000ff"
KEYS_PATH = f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"
#: A simple post from a foreign web page as a current browser sends it (no preflight).
CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Origin": "https://ads.example"}

#: Every control plane route with method and path (session-only).
ADMIN_READS = [
    "/api/v1/policies",
    f"/api/v1/policies/{UUID_X}",
    "/api/v1/audit/events",
    "/api/v1/usage?from=2026-12-01&to=2026-12-15",
    "/api/v1/service-accounts",
    f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys",
    "/api/v1/provider-configs",
]
ADMIN_MUTATIONS = [
    ("POST", "/api/v1/policies"),
    ("POST", f"/api/v1/policies/{UUID_X}/activate"),
    ("POST", f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"),
    ("DELETE", f"/api/v1/keys/{UUID_X}"),
    ("POST", "/api/v1/provider-configs"),
    ("POST", "/api/v1/auth/logout"),
]


def _fake_key() -> str:
    # Assembled at runtime: well-formed gateway key format, never issued.
    return "gwk_" + "abcd1234" + "_" + "A" * 43


def _error(response_json: dict[str, object]) -> dict[str, object]:
    error = response_json["error"]
    assert isinstance(error, dict)
    return error


# --- Login ----------------------------------------------------------------------------------------


def test_login_sets_hardened_cookie_and_returns_csrf(client: TestClient) -> None:
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"csrf_token"}
    assert len(body["csrf_token"]) == 43
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("gw_session=")  # loopback test settings: cookie_secure is off
    lowered = cookie.lower()
    assert "httponly" in lowered
    assert "samesite=strict" in lowered
    assert "path=/" in lowered
    assert "domain" not in lowered
    assert "max-age" not in lowered
    assert "secure" not in lowered


def test_secure_cookie_uses_host_prefix(tmp_path: Path, clock: FakeClock) -> None:
    settings = load_settings(
        dict(
            TEST_ENV,
            GATEWAY_COOKIE_SECURE="true",
            GATEWAY_DATABASE_PATH=str(tmp_path / "x.sqlite3"),
        )
    )
    services = Services(
        settings=settings,
        secrets=InMemoryProviderSecrets(),
        stores=FakeStores.build(clock, b"pepper-for-tests-0000000000000001").container(),
        clock=clock,
    )
    with TestClient(build_app(settings, services), base_url="https://testserver") as client:
        response = login(client)
        cookie = response.headers["set-cookie"]
        assert cookie.startswith("__Host-gw_session=")
        assert "; secure" in cookie.lower()
        assert "domain" not in cookie.lower()
        me = client.get("/api/v1/me")
        assert me.status_code == 200
        # The non-prefixed name is not accepted when Secure cookies are configured.
        session_id = client.cookies.get("__Host-gw_session")
        assert session_id is not None
        client.cookies.clear()
        client.cookies.set("gw_session", session_id)
        assert client.get("/api/v1/me").status_code == 401


def test_wrong_password_gives_generic_401(client: TestClient) -> None:
    response = login(client, "wrong-password-0000")
    assert response.status_code == 401
    error = _error(response.json())
    assert error["code"] == "UNAUTHENTICATED"
    assert error["message"] == MESSAGES[ErrorCode.UNAUTHENTICATED]
    assert "details" not in error
    assert response.headers["www-authenticate"] == "Bearer"
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize(
    ("candidate", "status"),
    [
        (PASSWORD[:-1], 401),
        (PASSWORD + "x", 401),
        (PASSWORD.upper(), 401),
        ("\ud800" + PASSWORD[1:], 400),  # the strict JSON reader refuses a lone surrogate
        ("", 401),  # answered like a wrong password (D1-10), no longer 400
    ],
    ids=["shorter", "longer", "upper", "lone-surrogate", "empty"],
)
def test_near_misses_are_rejected(client: TestClient, candidate: str, status: int) -> None:
    response = client.post(
        "/api/v1/auth/login",
        content=('{"password": "' + candidate.encode("unicode_escape").decode() + '"}').encode(),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == status
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize(
    ("body", "content_type", "status"),
    [
        (b'{"password": "x", "user": "admin"}', "application/json", 400),
        (b'{"password": "a", "password": "b"}', "application/json", 400),
        (b"password=x", "application/x-www-form-urlencoded", 415),
        (b"", "application/json", 400),
        (b'{"password": 12345678}', "application/json", 400),
    ],
)
def test_malformed_login_is_rejected(
    client: TestClient, body: bytes, content_type: str, status: int
) -> None:
    response = client.post(
        "/api/v1/auth/login", content=body, headers={"content-type": content_type}
    )
    assert response.status_code == status
    assert "set-cookie" not in response.headers


def test_password_never_appears_in_responses_logs_or_repr(
    client: TestClient, services: Services, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    wrong = "wrong-" + PASSWORD
    responses = [
        login(client, wrong),
        client.post("/api/v1/auth/login", json={"password": PASSWORD, "extra": PASSWORD}),
        login(client),
    ]
    csrf = responses[-1].json()["csrf_token"]
    responses.append(client.get("/api/v1/me"))
    responses.append(
        client.post("/api/v1/auth/logout", headers={**SAME_ORIGIN_HEADERS, "X-CSRF-Token": csrf})
    )
    for response in responses:
        assert PASSWORD not in response.text
        assert PASSWORD not in str(response.headers)
    assert PASSWORD not in caplog.text
    assert wrong not in caplog.text
    assert "admin_login_failed" in caplog.text
    for record in caplog.records:
        assert PASSWORD not in str(record.__dict__)
    assert PASSWORD not in repr(services)
    assert csrf not in repr(services)


def test_every_login_gets_a_new_session_and_revokes_the_presented_one(
    client: TestClient, services: Services
) -> None:
    first = login(client)
    first_id = client.cookies.get("gw_session")
    second = login(client)  # the cookie of the first session is sent along
    second_id = client.cookies.get("gw_session")
    assert first_id != second_id
    assert first.json()["csrf_token"] != second.json()["csrf_token"]
    assert services.control.sessions.count() == 1
    client.cookies.set("gw_session", str(first_id))
    assert client.get("/api/v1/me").status_code == 401


@pytest.mark.parametrize(
    "headers",
    [
        SAME_ORIGIN_HEADERS,
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": "http://testserver"},
        # Vite dev server: the proxy rewrites Host to the gateway, Origin keeps its own port.
        {
            "Host": "127.0.0.1:8080",
            "Origin": "http://127.0.0.1:5173",
            "Sec-Fetch-Site": "same-origin",
        },
        # Browser without Fetch Metadata on a container port published under another number:
        # Host and Origin carry the same port.
        {"Host": "127.0.0.1:9090", "Origin": "http://127.0.0.1:9090"},
        {},  # no browser: curl, scripts
    ],
    ids=[
        "browser",
        "fetch-metadata-only",
        "origin-only",
        "vite-dev-proxy",
        "published-port-origin-only",
        "no-browser",
    ],
)
def test_login_from_the_console_or_without_browser_is_accepted(
    client: TestClient, headers: dict[str, str]
) -> None:
    response = client.post("/api/v1/auth/login", json={"password": PASSWORD}, headers=headers)
    assert response.status_code == 200


# --- Login: refusals before the throttle (auth-web-03) --------------------------------------------


def test_cross_site_text_posts_do_not_lock_the_admin_out(client: TestClient) -> None:
    """Regression auth-web-03: ten cross-site text/plain posts (a full per-client window)
    from a page in the admin's browser, then the admin's own login succeeds."""
    for _ in range(10):
        response = client.post(
            "/api/v1/auth/login",
            content=b"x",
            headers={"Content-Type": "text/plain", **CROSS_SITE},
        )
        assert response.status_code == 403
        assert _error(response.json())["details"] == {"reason": "CSRF_CHECK_FAILED"}
    response = login(client)
    assert response.status_code == 200
    assert "set-cookie" in response.headers


@pytest.mark.parametrize(
    ("content_type", "headers", "status"),
    [
        ("text/plain", {"Sec-Fetch-Site": "cross-site"}, 403),
        ("text/plain", {"Sec-Fetch-Site": "same-site"}, 403),  # page on another local port
        ("text/plain", {"Sec-Fetch-Site": "none"}, 403),
        ("application/x-www-form-urlencoded", {"Origin": "null"}, 403),
        ("multipart/form-data; boundary=x", {"Origin": "https://evil.example"}, 403),
        ("application/json", {"Origin": "http://127.0.0.1.attacker.example:8080"}, 403),
        ("application/json", {"Origin": "null"}, 403),
        # Page of another local service in a browser without Fetch Metadata (CS-05).
        ("text/plain", {"Origin": "http://testserver:3000"}, 403),
        ("application/json", {"Host": "127.0.0.1:8080", "Origin": "http://127.0.0.1:3000"}, 403),
        ("text/plain", {}, 415),  # no browser, wrong type
        ("application/x-www-form-urlencoded", SAME_ORIGIN_HEADERS, 415),
    ],
)
def test_requests_that_cannot_be_logins_are_refused_without_counting(
    client: TestClient, content_type: str, headers: dict[str, str], status: int
) -> None:
    body = b'{"password": "' + PASSWORD.encode() + b'"}'
    for _ in range(12):
        response = client.post(
            "/api/v1/auth/login", content=body, headers={"Content-Type": content_type, **headers}
        )
        assert response.status_code == status
        assert "set-cookie" not in response.headers
        if status == 403:
            assert _error(response.json())["details"] == {"reason": "CSRF_CHECK_FAILED"}
    assert login(client).status_code == 200


def test_well_formed_attempts_still_count(settings: Settings, services: Services) -> None:
    monotonic = MonotonicClock()
    client = _limited_client(settings, services, monotonic, per_client=3, total=100)
    wrong = {"password": "wrong-password-0000"}
    assert client.post("/api/v1/auth/login", json=wrong).status_code == 401
    assert (
        client.post("/api/v1/auth/login", json=wrong, headers=SAME_ORIGIN_HEADERS).status_code
        == 401
    )
    malformed = client.post(
        "/api/v1/auth/login", content=b"{", headers={"Content-Type": "application/json"}
    )
    assert malformed.status_code == 400
    limited = login(client)
    assert limited.status_code == 429
    assert "set-cookie" not in limited.headers


# --- Rate limit -----------------------------------------------------------------------------------


class MonotonicClock:
    def __init__(self) -> None:
        self.value = 1000.0

    def __call__(self) -> float:
        return self.value


def _limited_client(
    settings: Settings, services: Services, monotonic: MonotonicClock, per_client: int, total: int
) -> TestClient:
    services.control = ControlPlaneState(
        login_per_client=SlidingWindowLimiter(per_client, 60.0, clock=monotonic),
        login_global=SlidingWindowLimiter(total, 60.0, clock=monotonic),
    )
    return TestClient(build_app(settings, services), raise_server_exceptions=False)


def test_login_rate_limit_per_client(settings: Settings, services: Services) -> None:
    monotonic = MonotonicClock()
    client = _limited_client(settings, services, monotonic, per_client=3, total=100)
    for _ in range(3):
        assert login(client, "wrong-password-0000").status_code == 401
    limited = login(client)  # even the right password is refused while limited
    assert limited.status_code == 429
    assert _error(limited.json())["code"] == "RATE_LIMITED"
    assert int(limited.headers["retry-after"]) >= 1
    assert "set-cookie" not in limited.headers
    monotonic.value += 61
    assert login(client).status_code == 200


def test_login_rate_limit_global(settings: Settings, services: Services) -> None:
    monotonic = MonotonicClock()
    client = _limited_client(settings, services, monotonic, per_client=100, total=2)
    other = TestClient(build_app(settings, services), client=("192.0.2.7", 50000))
    assert login(client, "wrong-password-0000").status_code == 401
    assert login(other, "wrong-password-0000").status_code == 401
    response = login(client)
    assert response.status_code == 429
    assert "retry-after" in response.headers


# --- Session lifetime and logout ------------------------------------------------------------------


def test_me_returns_session_identity_and_csrf(admin: AdminClient) -> None:
    response = admin.get("/api/v1/me")
    assert response.status_code == 200
    body = response.json()
    assert body["actor_type"] == "user"
    assert body["csrf_token"] == admin.csrf
    assert body["active_tenant_id"] == "00000000-0000-4000-8000-000000000001"
    assert "policy:write" in body["permissions"]
    assert body["memberships"][0]["status"] == "active"


def test_me_rejects_unknown_query_parameters(admin: AdminClient) -> None:
    response = admin.get("/api/v1/me?tenant=other")
    assert response.status_code == 400
    assert _error(response.json())["details"] == {"reason": "UNKNOWN_FIELD"}


def test_idle_timeout_ends_session(admin: AdminClient, clock: FakeClock) -> None:
    clock.advance(timedelta(minutes=29))
    assert admin.get("/api/v1/me").status_code == 200
    clock.advance(timedelta(minutes=29))  # activity above refreshed the idle timer
    assert admin.get("/api/v1/me").status_code == 200
    clock.advance(timedelta(minutes=30))
    response = admin.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_absolute_lifetime_ends_session_despite_activity(
    admin: AdminClient, clock: FakeClock
) -> None:
    for _ in range(16):
        clock.advance(timedelta(minutes=29))
        assert admin.get("/api/v1/me").status_code == 200
    clock.advance(timedelta(minutes=29))  # 8 h 13 min after login
    assert admin.get("/api/v1/me").status_code == 401


def test_logout_invalidates_session_and_clears_cookie(admin: AdminClient) -> None:
    session_id = admin.client.cookies.get("gw_session")
    response = admin.post("/api/v1/auth/logout")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("gw_session=")
    assert "max-age=0" in cookie
    admin.client.cookies.set("gw_session", str(session_id))
    assert admin.get("/api/v1/me").status_code == 401
    assert admin.post("/api/v1/auth/logout").status_code == 401


def test_logout_needs_csrf(admin: AdminClient) -> None:
    response = admin.client.post("/api/v1/auth/logout", headers=SAME_ORIGIN_HEADERS)
    assert response.status_code == 403
    assert _error(response.json())["details"] == {"reason": "CSRF_CHECK_FAILED"}
    assert admin.get("/api/v1/me").status_code == 200


# --- Access rules of the control plane ------------------------------------------------------------


@pytest.mark.parametrize("path", ADMIN_READS)
def test_reads_without_session_are_401(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 401
    assert _error(response.json())["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize(("method", "path"), ADMIN_MUTATIONS)
def test_mutations_without_session_are_401(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path, json={}, headers={"X-CSRF-Token": "A" * 43})
    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), ADMIN_MUTATIONS)
def test_mutations_without_csrf_are_403(admin: AdminClient, method: str, path: str) -> None:
    response = admin.client.request(method, path, json={}, headers=SAME_ORIGIN_HEADERS)
    assert response.status_code == 403
    assert _error(response.json())["details"] == {"reason": "CSRF_CHECK_FAILED"}


@pytest.mark.parametrize(
    "headers",
    [
        {"X-CSRF-Token": "B" * 43},
        {"X-CSRF-Token": "short"},
        {"X-CSRF-Token": ""},
    ],
)
def test_wrong_csrf_is_403(admin: AdminClient, headers: dict[str, str]) -> None:
    response = admin.client.post(
        "/api/v1/policies", json={}, headers={**SAME_ORIGIN_HEADERS, **headers}
    )
    assert response.status_code == 403
    assert _error(response.json())["details"] == {"reason": "CSRF_CHECK_FAILED"}


def test_csrf_of_another_session_is_403(settings: Settings, services: Services) -> None:
    app = build_app(settings, services)
    first = AdminClient(TestClient(app, raise_server_exceptions=False))
    second = AdminClient(TestClient(app, raise_server_exceptions=False))
    response = first.client.post(
        "/api/v1/auth/logout", headers={**SAME_ORIGIN_HEADERS, "X-CSRF-Token": second.csrf}
    )
    assert response.status_code == 403


def test_repeated_csrf_header_is_403(admin: AdminClient) -> None:
    response = admin.client.post(
        "/api/v1/auth/logout",
        headers=[
            *SAME_ORIGIN_HEADERS.items(),
            ("X-CSRF-Token", admin.csrf),
            ("X-CSRF-Token", admin.csrf),
        ],
    )
    assert response.status_code == 403


def test_cross_site_fetch_metadata_is_403(admin: AdminClient) -> None:
    response = admin.post("/api/v1/auth/logout", headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403
    same_origin = admin.post("/api/v1/auth/logout", headers={"Sec-Fetch-Site": "same-origin"})
    assert same_origin.status_code == 204


# --- CS-05: Fetch Metadata and Origin with a valid token (OL-T15) --------------------------------


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Sec-Fetch-Site": "none"},
        {"Origin": "null"},
        {"Origin": "https://evil.example"},
        {"Origin": "http://127.0.0.1.attacker.example:8080"},
        {"Sec-Fetch-Site": "same-origin", "Origin": "https://evil.example"},
        # Without Fetch Metadata the Origin must be exactly the request's own (CS-05).
        {"Origin": "http://testserver:3000"},
        {"Host": "127.0.0.1:8080", "Origin": "http://127.0.0.1:3000"},
        {"Host": "127.0.0.1:8080", "Origin": "http://127.0.0.1:5173"},
        {"Host": "127.0.0.1:8080", "Origin": "http://localhost:8080"},
        {"Origin": "https://testserver"},
        {},
    ],
    ids=[
        "cross-site",
        "same-site",
        "fetch-site-none",
        "origin-null",
        "foreign-origin",
        "lookalike-origin",
        "same-origin-but-foreign-origin",
        "other-port-without-fetch-metadata",
        "other-local-service-without-fetch-metadata",
        "vite-dev-proxy-without-fetch-metadata",
        "other-name-without-fetch-metadata",
        "other-scheme-without-fetch-metadata",
        "neither-header",
    ],
)
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", KEYS_PATH),
        ("POST", "/api/v1/auth/logout"),
        ("POST", "/__probe__"),  # data plane with the session (preview, chat)
    ],
)
def test_ol_t15_mutation_with_valid_token_is_refused(
    admin: AdminClient,
    fake_stores: FakeStores,
    method: str,
    path: str,
    headers: dict[str, str],
) -> None:
    before = len(fake_stores.audit.admin_events())
    response = admin.client.request(
        method,
        path,
        json={"expires_in_days": 7},
        headers={"X-CSRF-Token": admin.csrf, **headers},
    )
    assert response.status_code == 403
    assert _error(response.json())["details"] == {"reason": "CSRF_CHECK_FAILED"}
    # No state change: no key, no admin event, the session is still alive.
    assert len(fake_stores.audit.admin_events()) == before
    assert admin.get(KEYS_PATH).json()["data"] == []
    assert admin.get("/api/v1/me").status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": "http://testserver"},  # browser without Fetch Metadata
        SAME_ORIGIN_HEADERS,
        {"Sec-Fetch-Site": "same-origin", "Origin": "http://127.0.0.1:5173"},  # Vite dev proxy
        {"Host": "127.0.0.1:8080", "Origin": "http://127.0.0.1:8080"},
        {"Host": "127.0.0.1:9090", "Origin": "http://127.0.0.1:9090"},  # published port
        {"Host": "[::1]:8080", "Origin": "http://[0:0:0:0:0:0:0:1]:8080"},
    ],
    ids=[
        "fetch-metadata",
        "origin",
        "both",
        "vite-dev-proxy",
        "loopback-origin-only",
        "published-port-origin-only",
        "ipv6-origin-only",
    ],
)
def test_same_origin_mutation_with_valid_token_passes(
    admin: AdminClient, headers: dict[str, str]
) -> None:
    response = admin.client.post(
        KEYS_PATH, json={"expires_in_days": 7}, headers={"X-CSRF-Token": admin.csrf, **headers}
    )
    assert response.status_code == 201


# --- CK-03: gateway key and session cookie together (OL-T24) -------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/me"),
        ("GET", "/__probe__"),
        ("POST", "/__probe__"),
        ("POST", "/api/v1/privacy/preview"),
        ("POST", "/v1/chat/completions"),
        ("GET", "/v1/models"),
    ],
)
def test_ol_t24_key_and_session_cookie_together_are_401(
    admin: AdminClient, method: str, path: str
) -> None:
    secret = admin.post(KEYS_PATH, json={"expires_in_days": 7}).json()["secret"]
    response = admin.client.request(
        method,
        path,
        json={"model": "demo", "text": "Hallo"},
        headers={
            **SAME_ORIGIN_HEADERS,
            "X-CSRF-Token": admin.csrf,
            "Authorization": f"Bearer {secret}",
        },
    )
    assert response.status_code == 401
    assert _error(response.json())["code"] == "UNAUTHENTICATED"
    assert response.headers["www-authenticate"] == "Bearer"
    assert secret not in response.text
    # Each credential alone still works.
    bare = TestClient(admin.client.app, raise_server_exceptions=False)
    as_key = bare.get("/api/v1/me", headers={"Authorization": f"Bearer {secret}"})
    assert as_key.json()["actor_type"] == "service_account"
    assert admin.get("/api/v1/me").json()["actor_type"] == "user"


@pytest.mark.parametrize("path", ADMIN_READS)
def test_api_key_on_admin_read_is_403(admin: AdminClient, path: str) -> None:
    response = admin.get(path, headers={"Authorization": f"Bearer {_fake_key()}"})
    assert response.status_code == 403
    assert _error(response.json())["code"] == "FORBIDDEN"


@pytest.mark.parametrize(("method", "path"), ADMIN_MUTATIONS)
def test_api_key_on_admin_mutation_is_403(admin: AdminClient, method: str, path: str) -> None:
    response = admin.client.request(
        method,
        path,
        json={},
        headers={"Authorization": f"Bearer {_fake_key()}", "X-CSRF-Token": admin.csrf},
    )
    assert response.status_code == 403


def test_issued_api_key_is_refused_on_admin_endpoints(admin: AdminClient) -> None:
    created = admin.post(
        f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys", json={"expires_in_days": 7}
    )
    secret = created.json()["secret"]
    bare = TestClient(admin.client.app, raise_server_exceptions=False)
    response = bare.get("/api/v1/policies", headers={"Authorization": f"Bearer {secret}"})
    assert response.status_code == 403


def test_other_authorization_schemes_are_401_on_admin_endpoints(admin: AdminClient) -> None:
    response = admin.get("/api/v1/policies", headers={"Authorization": "Basic YWRtaW46eA=="})
    assert response.status_code == 401


def test_malformed_session_cookie_is_401(client: TestClient) -> None:
    client.cookies.set("gw_session", "not-a-session")
    assert client.get("/api/v1/policies").status_code == 401


def test_session_actor_is_server_side(admin: AdminClient, fake_stores: FakeStores) -> None:
    admin.post(
        f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys",
        json={"expires_in_days": 7},
        headers={"X-Actor": "act_attacker0001"},
    )
    events = fake_stores.audit.admin_events()
    assert events[-1].actor_ref == DEMO_ADMIN_ACTOR
