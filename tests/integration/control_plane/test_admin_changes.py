"""Use case side of INV-35 (ADR-006): every control plane change runs in one unit of work with
its admin event. In-memory fakes; the SQLite side is tested in ``tests/integration/store``."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Iterable

import pytest
from gateway.application.control.use_cases import admin_change
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.domain.auth import Principal
from gateway.domain.stores import DEMO_SERVICE_ACCOUNT_ID, IssuedApiKey, StoreError, Stores
from gateway.platform.config import Settings
from gateway.platform.errors import ErrorCode, GatewayError
from gw_privacy.policy.defaults import default_policy_document
from httpx import Response

from tests.integration.control_plane.conftest import AdminClient
from tests.integration.control_plane.fakes import FakeStores

KEYS_PATH = f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"
ADMIN = Principal(kind="session", actor_ref="act_demoadmin01")
#: Every mutating route of the app that changes the control plane, with its admin events.
AUDITED_ROUTES = {
    ("POST", "/api/v1/policies"): {"policy.created"},
    ("POST", "/api/v1/policies/{policy_id}/activate"): {"policy.activated"},
    ("POST", "/api/v1/service-accounts/{service_account_id}/keys"): {"api_key.created"},
    ("DELETE", "/api/v1/keys/{key_id}"): {"api_key.revoked"},
    ("POST", "/api/v1/provider-configs"): {"provider_config.created", "provider_config.updated"},
}
#: The other mutating routes of the app: they change nothing in the control plane.
NOT_ADMIN_CHANGES = {
    # Only the in-memory session store changes; nothing is written to the database.
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    # Data plane: request events of the audit stream (INV-33), no admin events.
    ("POST", "/v1/chat/completions"),
    ("POST", "/api/v1/privacy/preview"),
}

Setup = Callable[[AdminClient], str]
Change = Callable[[AdminClient, str], Response]


def _nothing(admin: AdminClient) -> str:
    return ""


def _draft_policy(admin: AdminClient) -> str:
    response = admin.post("/api/v1/policies", json={"definition": default_policy_document()})
    return str(response.json()["id"])


def _key(admin: AdminClient) -> str:
    return str(admin.post(KEYS_PATH, json={"expires_in_days": 30}).json()["id"])


def _provider_secret() -> str:
    # Assembled at runtime so that no key-like literal lives in the repository.
    return "test-only-" + "provider-" + "Q" * 24


NEW_PROVIDER = {
    "name": "gemini",
    "adapter_type": "google_gemini",
    "endpoint_ref": "gemini-public",
    "region_claim": "US",
    "enabled": False,
}
DEMO_DISABLED = {
    "name": "demo",
    "adapter_type": "demo_offline",
    "endpoint_ref": "demo-offline",
    "region_claim": "CH",
    "enabled": False,
}


CHANGES: list[tuple[Setup, Change]] = [
    (
        _nothing,
        lambda admin, _: admin.post(
            "/api/v1/policies", json={"definition": default_policy_document()}
        ),
    ),
    (_draft_policy, lambda admin, policy_id: admin.post(f"/api/v1/policies/{policy_id}/activate")),
    (_nothing, lambda admin, _: admin.post(KEYS_PATH, json={"expires_in_days": 30})),
    (_key, lambda admin, key_id: admin.delete(f"/api/v1/keys/{key_id}")),
    (
        _nothing,
        lambda admin, _: admin.post(
            "/api/v1/provider-configs", json={**NEW_PROVIDER, "secret": _provider_secret()}
        ),
    ),
    (_nothing, lambda admin, _: admin.post("/api/v1/provider-configs", json=DEMO_DISABLED)),
]
CHANGE_IDS = [
    "policy.created",
    "policy.activated",
    "api_key.created",
    "api_key.revoked",
    "provider_config.created",
    "provider_config.updated",
]


def _mutating_routes(routes: Iterable[object], prefix: str = "") -> set[tuple[str, str]]:
    """(method, path) of every route that is not read-only. FastAPI keeps an included router
    as one nested route object; its routes are collected with the prefix of the include."""
    found: set[tuple[str, str]] = set()
    for route in routes:
        nested = getattr(route, "original_router", None)
        if nested is not None:
            include = getattr(route, "include_context", None)
            found |= _mutating_routes(nested.routes, prefix + getattr(include, "prefix", ""))
            continue
        for method in getattr(route, "methods", None) or ():
            if method not in {"GET", "HEAD", "OPTIONS"}:
                found.add((method, prefix + str(getattr(route, "path", ""))))
    return found


def test_every_mutating_route_of_the_app_is_an_audited_change(
    settings: Settings, services: Services
) -> None:
    """All routers of the app, not only the control router: a new mutating route fails here
    until it writes its admin event in ``admin_change`` and the failure injection tests cover
    it, or is listed in ``NOT_ADMIN_CHANGES`` with the reason why it changes nothing."""
    mutating = _mutating_routes(create_app(settings, services).routes)
    assert not set(AUDITED_ROUTES) & NOT_ADMIN_CHANGES
    assert mutating == set(AUDITED_ROUTES) | NOT_ADMIN_CHANGES
    assert set().union(*AUDITED_ROUTES.values()) == set(CHANGE_IDS)


@pytest.mark.parametrize(("setup", "change"), CHANGES, ids=CHANGE_IDS)
def test_a_failed_commit_leaves_nothing_behind(
    admin: AdminClient,
    fake_stores: FakeStores,
    services: Services,
    setup: Setup,
    change: Change,
) -> None:
    target = setup(admin)
    before = fake_stores.snapshot()
    fake_stores.unit_of_work.fail_commit = True
    response = change(admin, target)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    assert "secret" not in response.text
    assert fake_stores.snapshot() == before
    assert not services.secrets.has("gemini")  # secrets are stored only after the commit


@pytest.mark.parametrize(("setup", "change"), CHANGES, ids=CHANGE_IDS)
def test_every_change_writes_exactly_one_admin_event(
    admin: AdminClient,
    fake_stores: FakeStores,
    setup: Setup,
    change: Change,
    request: pytest.FixtureRequest,
) -> None:
    target = setup(admin)
    events = len(fake_stores.audit.admin_events())
    response = change(admin, target)
    assert response.status_code in {200, 201, 204}
    (event,) = fake_stores.audit.admin_events()[events:]
    assert event.event_type == request.node.callspec.id
    assert event.actor_ref == ADMIN.actor_ref


def test_a_change_without_admin_event_is_not_committed(fake_stores: FakeStores) -> None:
    with (
        pytest.raises(GatewayError) as raised,
        admin_change(fake_stores.container(), ADMIN, request_id="req_noevent01") as change,
    ):
        change.stores.api_keys.issue(
            DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ADMIN.actor_ref
        )
    assert raised.value.code == ErrorCode.PRIVACY_UNAVAILABLE
    assert fake_stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == []
    assert fake_stores.audit.admin_events() == []


def test_an_error_of_the_change_is_passed_on_after_the_rollback(fake_stores: FakeStores) -> None:
    with (
        pytest.raises(GatewayError) as raised,
        admin_change(fake_stores.container(), ADMIN, request_id="req_notfound1") as change,
    ):
        change.record("api_key.revoked", "api_key", None)
        raise GatewayError(ErrorCode.NOT_FOUND)
    assert raised.value.code == ErrorCode.NOT_FOUND
    assert fake_stores.audit.admin_events() == []


def _issue(stores: Stores) -> IssuedApiKey:
    return stores.api_keys.issue(DEMO_SERVICE_ACCOUNT_ID, expires_in_days=30, actor=ADMIN.actor_ref)


def _outer_event(stores: Stores) -> None:
    stores.audit.admin_event(
        request_id="req_outer0001",
        actor_ref=ADMIN.actor_ref,
        event_type="api_key.created",
        resource_type="api_key",
        resource_id=None,
    )


def test_unchanged_ends_the_block_without_event_and_stores_nothing(fake_stores: FakeStores) -> None:
    """A request that changes nothing (W1: revoking a revoked key) ends normally, without an
    admin event; the block is rolled back, so not even a stray write of it is stored."""
    before = fake_stores.snapshot()
    with admin_change(fake_stores.container(), ADMIN, request_id="req_nochange1") as change:
        _issue(change.stores)
        change.unchanged()
    assert fake_stores.snapshot() == before


@pytest.mark.parametrize("record_first", [True, False], ids=["record_first", "unchanged_first"])
def test_a_block_is_either_a_change_or_none(fake_stores: FakeStores, record_first: bool) -> None:
    before = fake_stores.snapshot()
    with (
        pytest.raises(GatewayError) as raised,
        admin_change(fake_stores.container(), ADMIN, request_id="req_conflict1") as change,
    ):
        issued = _issue(change.stores)
        if record_first:
            change.record("api_key.created", "api_key", issued.record.key_id)
            change.unchanged()
        else:
            change.unchanged()
            change.record("api_key.created", "api_key", issued.record.key_id)
    assert raised.value.code == ErrorCode.PRIVACY_UNAVAILABLE
    assert fake_stores.snapshot() == before


# --- The fake unit of work is as strict as the SQLite one ------------------------------------


def test_the_fake_unit_refuses_writes_through_the_outer_stores(fake_stores: FakeStores) -> None:
    """On SQLite such a write waits for the block's own write lock and fails. Reads outside
    the block see the state from before it, as SQLite readers do."""
    outer = fake_stores.container()
    with fake_stores.unit_of_work.atomic() as tx:
        issued = _issue(tx)
        with pytest.raises(StoreError):
            _issue(outer)
        with pytest.raises(StoreError):
            _outer_event(outer)
        assert outer.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == []
    assert outer.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == [issued.record]
    assert fake_stores.audit.admin_events() == []
    _outer_event(outer)  # after the block, the outer stores write again
    assert len(fake_stores.audit.admin_events()) == 1


def test_a_fake_rollback_never_loses_a_write_made_outside_the_block(
    fake_stores: FakeStores,
) -> None:
    """A write outside the block is refused while the block runs, or it is kept: the rollback
    of the block must not silently undo it."""
    outer = fake_stores.container()
    with pytest.raises(LookupError), fake_stores.unit_of_work.atomic() as tx:
        _issue(tx)
        try:
            outside: IssuedApiKey | None = _issue(outer)
        except StoreError:
            outside = None
        raise LookupError("synthetic")
    expected = [] if outside is None else [outside.record]
    assert fake_stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == expected


def test_fake_units_do_not_nest(fake_stores: FakeStores) -> None:
    with fake_stores.unit_of_work.atomic() as tx:
        with pytest.raises(StoreError), tx.unit_of_work.atomic():
            pass
        issued = _issue(tx)
    # The refused inner block left the outer one intact.
    assert fake_stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == [issued.record]


def test_the_stores_of_a_fake_unit_are_unusable_after_the_block(fake_stores: FakeStores) -> None:
    with fake_stores.unit_of_work.atomic() as tx:
        pass
    with pytest.raises(StoreError):
        tx.policies.list()
    with pytest.raises(StoreError):
        _issue(tx)
    with pytest.raises(StoreError), tx.unit_of_work.atomic() as again:  # as on SQLite
        _issue(again)
    assert fake_stores.api_keys.list(DEMO_SERVICE_ACCOUNT_ID) == []


@pytest.mark.parametrize("end", ["record", "unchanged"])
def test_a_fake_block_that_saw_a_store_call_fail_is_not_committed(
    fake_stores: FakeStores, end: str
) -> None:
    """As on SQLite: a store call of the block raised and the block handled it. Neither an
    event nor "nothing changed" ends such a block as success (503), and nothing is kept."""
    fake_stores.policies.fail = True
    before = fake_stores.snapshot()
    with (
        pytest.raises(GatewayError) as raised,
        admin_change(fake_stores.container(), ADMIN, request_id="req_swallow01") as change,
    ):
        with contextlib.suppress(StoreError):
            change.stores.policies.create(default_policy_document(), actor=ADMIN.actor_ref)
        if end == "record":
            change.record("policy.created", "policy", None)
        else:
            change.unchanged()
    assert raised.value.code == ErrorCode.PRIVACY_UNAVAILABLE
    assert fake_stores.snapshot() == before
