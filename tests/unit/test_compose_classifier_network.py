"""compose.yaml keeps the classifier on an internal network (egress-providers-01).

The name ``ollama`` must come from /etc/hosts of the gateway (static), so that a missing
classifier container never lets the name fall through to the LAN or upstream DNS, and the
gateway's allowed classifier networks must cover the fixed address.
"""

from __future__ import annotations

import ipaddress
from typing import Any

import yaml  # type: ignore[import-untyped]
from gateway.platform.config import DEFAULT_OLLAMA_ALLOWED_CIDRS

from tests.conftest import REPO_ROOT


def _compose() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((REPO_ROOT / "compose.yaml").read_text())
    return data


def test_classifier_network_is_internal_with_fixed_subnet() -> None:
    network = _compose()["networks"]["classifier"]
    assert network["internal"] is True
    (pool,) = network["ipam"]["config"]
    subnet = ipaddress.ip_network(pool["subnet"])
    assert subnet.is_private


def test_ollama_has_a_fixed_address_on_the_internal_network_only() -> None:
    compose = _compose()
    subnet = ipaddress.ip_network(compose["networks"]["classifier"]["ipam"]["config"][0]["subnet"])
    ollama = compose["services"]["ollama"]
    assert set(ollama["networks"]) == {"classifier"}
    address = ipaddress.ip_address(ollama["networks"]["classifier"]["ipv4_address"])
    assert address in subnet
    assert "ports" not in ollama


def test_gateway_resolves_ollama_statically_and_allows_only_that_network() -> None:
    compose = _compose()
    gateway = compose["services"]["gateway"]
    ollama_address = compose["services"]["ollama"]["networks"]["classifier"]["ipv4_address"]
    assert f"ollama:{ollama_address}" in gateway["extra_hosts"]
    assert set(gateway["networks"]) == {"default", "classifier"}
    gateway_address = gateway["networks"]["classifier"]["ipv4_address"]
    assert gateway_address != ollama_address
    environment = gateway["environment"]
    assert environment["GATEWAY_OLLAMA_URL"] == "http://ollama:11434"
    allowed = environment["GATEWAY_OLLAMA_ALLOWED_CIDRS"]
    assert tuple(allowed.split(",")) == DEFAULT_OLLAMA_ALLOWED_CIDRS
    networks = [ipaddress.ip_network(value) for value in DEFAULT_OLLAMA_ALLOWED_CIDRS]
    assert any(ipaddress.ip_address(ollama_address) in network for network in networks)


def test_model_volume_has_the_fixed_name_the_start_guide_pulls_into() -> None:
    """Compose would derive the name from the lower-cased project folder; the start guide loads
    the model with a separate container and must hit the same volume, with the same layout
    (OLLAMA_MODELS at the root of the volume, secrets-ci-ops-05)."""
    compose = _compose()
    ollama = compose["services"]["ollama"]
    models = ollama["environment"]["OLLAMA_MODELS"]
    assert f"ollama-models:{models}:ro" in ollama["volumes"]
    name = compose["volumes"]["ollama-models"]["name"]
    guide = (REPO_ROOT / "docs" / "runbooks" / "demo-d1-start.md").read_text()
    assert f"-e OLLAMA_MODELS={models}" in guide
    assert f"-v {name}:{models}" in guide
