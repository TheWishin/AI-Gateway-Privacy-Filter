"""compose.yaml limits the services that hold raw text (secrets-ci-ops-01, secrets-ci-ops-05).

Both the gateway and the optional Ollama classifier run without core dumps (``ulimits core``
soft and hard 0, INV-20), without swap (``memswap_limit`` equal to ``mem_limit``) and with a
process limit. The classifier additionally runs as non-root with a read-only root filesystem,
reads its models from a read-only volume and uses the D1 profile of ADR-003.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]

from tests.conftest import REPO_ROOT

MIB = 1024**2
GIB = 1024**3
_UNITS = {"": 1, "b": 1, "k": 1024, "m": MIB, "g": GIB}


def _compose() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((REPO_ROOT / "compose.yaml").read_text())
    return data


def _service(name: str) -> dict[str, Any]:
    service: dict[str, Any] = _compose()["services"][name]
    return service


def _bytes(value: str | int) -> int:
    match = re.fullmatch(r"(\d+)([bkmg]?)", str(value).lower())
    assert match is not None, value
    return int(match.group(1)) * _UNITS[match.group(2)]


@pytest.mark.parametrize("name", ["gateway", "ollama"])
def test_no_core_dumps(name: str) -> None:
    assert _service(name)["ulimits"]["core"] == {"soft": 0, "hard": 0}


@pytest.mark.parametrize("name", ["gateway", "ollama"])
def test_memory_limit_without_swap(name: str) -> None:
    service = _service(name)
    assert _bytes(service["memswap_limit"]) == _bytes(service["mem_limit"])


@pytest.mark.parametrize(("name", "at_least"), [("gateway", 512 * MIB), ("ollama", 8 * GIB)])
def test_memory_limit_leaves_room_for_the_demo(name: str, at_least: int) -> None:
    """Gateway about 85 MiB at rest; Ollama model plus prompt cache (compose.yaml comments)."""
    assert _bytes(_service(name)["mem_limit"]) >= at_least


@pytest.mark.parametrize(("name", "at_least"), [("gateway", 128), ("ollama", 256)])
def test_process_limit(name: str, at_least: int) -> None:
    limit = _service(name)["pids_limit"]
    assert isinstance(limit, int)
    assert limit >= at_least


@pytest.mark.parametrize("name", ["gateway", "ollama"])
def test_read_only_without_capabilities(name: str) -> None:
    service = _service(name)
    assert service["read_only"] is True
    assert service["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in service["security_opt"]
    assert "privileged" not in service


def test_ollama_runs_as_the_non_root_user_with_home_on_tmpfs() -> None:
    ollama = _service("ollama")
    user, _, group = str(ollama["user"]).partition(":")
    assert user.isdigit() and int(user) != 0
    assert group.isdigit() and int(group) != 0
    home = ollama["environment"]["HOME"]
    assert any(home == mount or home.startswith(f"{mount}/") for mount in ollama["tmpfs"])


def test_ollama_reads_models_from_the_read_only_volume() -> None:
    ollama = _service("ollama")
    models = ollama["environment"]["OLLAMA_MODELS"]
    assert f"ollama-models:{models}:ro" in ollama["volumes"]
    assert ollama["environment"]["OLLAMA_NOPRUNE"] == "1"


def test_ollama_uses_the_d1_profile_of_adr_003() -> None:
    environment = _service("ollama")["environment"]
    assert environment["OLLAMA_NO_CLOUD"] == "1"
    assert environment["OLLAMA_NUM_PARALLEL"] == "1"
    assert environment["OLLAMA_MAX_LOADED_MODELS"] == "1"
    assert 1 <= int(environment["OLLAMA_MAX_QUEUE"]) <= 8
    forbidden = {
        "OLLAMA_DEBUG",
        "OLLAMA_DEBUG_LOG_REQUESTS",
        "OLLAMA_CONTEXT_LENGTH",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "http_proxy",
        "https_proxy",
    }
    assert forbidden.isdisjoint(environment)
