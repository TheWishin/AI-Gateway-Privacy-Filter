"""Login use case (D1-10): password bounds and the audit events of login and logout, against
the in-memory fakes. Synthetic values only; the passwords here are test values."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.control import login as login_use_case
from gateway.application.control.login import PASSWORD_MAX_LENGTH, password_accepted
from gateway.application.services import Services
from gateway.domain.stores import ANONYMOUS_ACTOR, DEMO_ADMIN_ACTOR, AuditRecord
from gateway.platform.config import Secret, load_settings
from gateway.platform.errors import ErrorCode, GatewayError

from tests.conftest import TEST_ENV, assert_not_logged
from tests.integration.control_plane.fakes import FakeClock, FakeStores

PASSWORD = TEST_ENV["GATEWAY_ADMIN_PASSWORD"]
REQUEST_ID = "req_unitlogin01"


@pytest.fixture
def fake_stores() -> FakeStores:
    clock = FakeClock(datetime(2026, 12, 15, 9, 0, tzinfo=UTC))
    return FakeStores.build(clock, pepper=b"test-only-pepper-for-fakes-000001")


@pytest.fixture
def services(tmp_path: Path, fake_stores: FakeStores) -> Services:
    settings = load_settings(dict(TEST_ENV, GATEWAY_DATABASE_PATH=str(tmp_path / "x.sqlite3")))
    return Services(
        settings=settings,
        secrets=InMemoryProviderSecrets(),
        stores=fake_stores.container(),
        clock=fake_stores.audit.clock,
    )


def _events(fake_stores: FakeStores) -> list[tuple[str, str, str | None, str | None, str | None]]:
    return [
        (e.event_type, e.actor_ref, e.resource_type, e.resource_id, e.reason)
        for e in fake_stores.audit.admin_events()
    ]


def _assert_no_secret(record: AuditRecord, *secrets: str) -> None:
    text = repr(record)
    for secret in secrets:
        assert secret not in text


# --- Password bounds ------------------------------------------------------------------------------


def test_password_of_the_maximum_length_is_accepted() -> None:
    value = "p" * PASSWORD_MAX_LENGTH
    assert password_accepted(value, Secret(value))


@pytest.mark.parametrize(
    "value", ["", "p" * (PASSWORD_MAX_LENGTH + 1)], ids=["empty", "one-over-the-maximum"]
)
def test_empty_or_overlong_password_is_never_accepted(value: str) -> None:
    # Even if it equals the configured value, it is refused like a wrong password.
    assert not password_accepted(value, Secret(value))


def test_wrong_password_is_not_accepted() -> None:
    assert not password_accepted("wrong-" + PASSWORD, Secret(PASSWORD))
    assert password_accepted(PASSWORD, Secret(PASSWORD))


# --- Events ---------------------------------------------------------------------------------------


def test_login_writes_session_created_without_session_reference(
    services: Services, fake_stores: FakeStores
) -> None:
    session = login_use_case.login(
        services, password=PASSWORD, replaced_session_id=None, request_id=REQUEST_ID
    )
    assert _events(fake_stores) == [("session.created", DEMO_ADMIN_ACTOR, "session", None, None)]
    (record,) = fake_stores.audit.admin_events()
    assert record.request_id == REQUEST_ID
    _assert_no_secret(record, session.session_id, session.csrf_token, PASSWORD)


def test_login_with_a_valid_session_revokes_it_as_replaced(
    services: Services, fake_stores: FakeStores
) -> None:
    first = login_use_case.login(
        services, password=PASSWORD, replaced_session_id=None, request_id=REQUEST_ID
    )
    second = login_use_case.login(
        services, password=PASSWORD, replaced_session_id=first.session_id, request_id=REQUEST_ID
    )
    assert _events(fake_stores) == [
        ("session.created", DEMO_ADMIN_ACTOR, "session", None, None),
        ("session.revoked", DEMO_ADMIN_ACTOR, "session", None, "replaced"),
        ("session.created", DEMO_ADMIN_ACTOR, "session", None, None),
    ]
    assert services.control.sessions.count() == 1
    for record in fake_stores.audit.admin_events():
        _assert_no_secret(record, first.session_id, second.session_id, first.csrf_token)


@pytest.mark.parametrize(
    "presented", ["A" * 43, "not-a-session"], ids=["unknown-session", "malformed"]
)
def test_login_with_an_unknown_session_writes_no_revocation(
    services: Services, fake_stores: FakeStores, presented: str
) -> None:
    login_use_case.login(
        services, password=PASSWORD, replaced_session_id=presented, request_id=REQUEST_ID
    )
    assert [event[0] for event in _events(fake_stores)] == ["session.created"]


@pytest.mark.parametrize(
    "password",
    ["wrong-password-0000", "", "p" * (PASSWORD_MAX_LENGTH + 1)],
    ids=["wrong", "empty", "overlong"],
)
def test_refused_password_writes_login_failed_without_identity(
    services: Services, fake_stores: FakeStores, password: str
) -> None:
    with pytest.raises(GatewayError) as raised:
        login_use_case.login(
            services, password=password, replaced_session_id=None, request_id=REQUEST_ID
        )
    assert raised.value.code == ErrorCode.UNAUTHENTICATED
    assert _events(fake_stores) == [
        ("auth.login_failed", ANONYMOUS_ACTOR, "session", None, "invalid_credentials")
    ]
    assert ANONYMOUS_ACTOR != DEMO_ADMIN_ACTOR
    assert services.control.sessions.count() == 0


def test_logout_writes_session_revoked_with_reason_logout(
    services: Services, fake_stores: FakeStores
) -> None:
    session = login_use_case.login(
        services, password=PASSWORD, replaced_session_id=None, request_id=REQUEST_ID
    )
    assert login_use_case.logout(services, session=session, request_id="req_unitlogout1")
    assert _events(fake_stores)[-1] == (
        "session.revoked",
        DEMO_ADMIN_ACTOR,
        "session",
        None,
        "logout",
    )
    assert services.control.sessions.count() == 0
    # A second logout of the same session changes nothing and writes no second event.
    assert login_use_case.logout(services, session=session, request_id="req_unitlogout2")
    assert [event[0] for event in _events(fake_stores)] == ["session.created", "session.revoked"]


# --- Failure handling (fail closed) ---------------------------------------------------------------


@pytest.mark.parametrize("fault", ["event", "commit"])
def test_login_whose_event_fails_is_revoked_and_503(
    services: Services, fake_stores: FakeStores, caplog: pytest.LogCaptureFixture, fault: str
) -> None:
    first = login_use_case.login(
        services, password=PASSWORD, replaced_session_id=None, request_id=REQUEST_ID
    )
    if fault == "event":
        fake_stores.audit.fail_admin = True
    else:
        fake_stores.unit_of_work.fail_commit = True
    caplog.set_level(logging.DEBUG)
    with pytest.raises(GatewayError) as raised:
        login_use_case.login(
            services, password=PASSWORD, replaced_session_id=first.session_id, request_id=REQUEST_ID
        )
    assert raised.value.status == 503
    # No session is left: the new one is revoked again, the replaced one stays revoked.
    assert services.control.sessions.count() == 0
    assert [event[0] for event in _events(fake_stores)] == ["session.created"]
    assert "admin_event_failed" in caplog.text
    # Every attribute of every record, also the extra= fields that caplog.text leaves out.
    assert_not_logged(caplog, PASSWORD, first.session_id, first.csrf_token)


def test_login_without_stores_is_503(services: Services) -> None:
    services.stores = None
    with pytest.raises(GatewayError) as raised:
        login_use_case.login(
            services, password=PASSWORD, replaced_session_id=None, request_id=REQUEST_ID
        )
    assert raised.value.status == 503
    assert services.control.sessions.count() == 0


def test_logout_whose_event_fails_still_ends_the_session(
    services: Services, fake_stores: FakeStores, caplog: pytest.LogCaptureFixture
) -> None:
    session = login_use_case.login(
        services, password=PASSWORD, replaced_session_id=None, request_id=REQUEST_ID
    )
    fake_stores.audit.fail_admin = True
    caplog.set_level(logging.DEBUG)
    assert not login_use_case.logout(services, session=session, request_id="req_unitlogout1")
    assert services.control.sessions.count() == 0
    assert "admin_event_failed" in caplog.text
    assert_not_logged(caplog, PASSWORD, session.session_id, session.csrf_token)


def test_failed_login_whose_event_fails_is_still_401(
    services: Services, fake_stores: FakeStores, caplog: pytest.LogCaptureFixture
) -> None:
    fake_stores.audit.fail_admin = True
    caplog.set_level(logging.DEBUG)
    with pytest.raises(GatewayError) as raised:
        login_use_case.login(
            services,
            password="wrong-password-0000",
            replaced_session_id=None,
            request_id=REQUEST_ID,
        )
    assert raised.value.code == ErrorCode.UNAUTHENTICATED
    assert fake_stores.audit.admin_events() == []
    assert "admin_event_failed" in caplog.text
    assert_not_logged(caplog, "wrong-password-0000", PASSWORD)
