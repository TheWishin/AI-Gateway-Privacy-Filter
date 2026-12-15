"""``GET /v1/models`` (D1-08; ST-API-16): aliases only, never endpoints or upstream ids."""

from __future__ import annotations

from gateway.domain.providers import ModelRoute

from tests.integration.data_plane.conftest import DataPlane, PlaneFactory
from tests.integration.data_plane.fakes import FIXED_NOW, UPSTREAM_ID, demo_route


def test_lists_aliases_only(make_plane: PlaneFactory) -> None:
    local = ModelRoute(
        alias="local-general",
        provider_id="local",
        provider_model="local-upstream-id",
        display_name="Lokal",
        route_kind="local",
    )
    plane = make_plane(routes=[demo_route(), local])
    response = plane.client.get("/v1/models")

    assert response.status_code == 200
    assert response.json() == {
        "object": "list",
        "data": [
            {
                "id": "demo",
                "object": "model",
                "created": int(FIXED_NOW.timestamp()),
                "owned_by": "gateway",
                "route_kind": "external",
            },
            {
                "id": "local-general",
                "object": "model",
                "created": int(FIXED_NOW.timestamp()),
                "owned_by": "gateway",
                "route_kind": "local",
            },
        ],
    }
    for hidden in (UPSTREAM_ID, "local-upstream-id", "http", "provider"):
        assert hidden not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert plane.registry.resolve_calls == []
    assert plane.provider.requests == []


def test_empty_list_is_200(make_plane: PlaneFactory) -> None:
    response = make_plane(routes=[]).client.get("/v1/models")
    assert response.status_code == 200
    assert response.json() == {"object": "list", "data": []}


def test_alias_outside_the_public_pattern_is_not_offered(make_plane: PlaneFactory) -> None:
    plane = make_plane(routes=[demo_route("Bad Alias"), demo_route("demo")])
    response = plane.client.get("/v1/models")
    assert [entry["id"] for entry in response.json()["data"]] == ["demo"]


def test_list_is_capped(make_plane: PlaneFactory) -> None:
    plane = make_plane(routes=[demo_route(f"route-{index}") for index in range(205)])
    assert len(plane.client.get("/v1/models").json()["data"]) == 200


def test_missing_registry_is_503(make_plane: PlaneFactory) -> None:
    response = make_plane(with_providers=False).client.get("/v1/models")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"


def test_registry_failure_is_503(plane: DataPlane) -> None:
    plane.registry.error = RuntimeError("registry down")
    response = plane.client.get("/v1/models")
    assert response.status_code == 503
