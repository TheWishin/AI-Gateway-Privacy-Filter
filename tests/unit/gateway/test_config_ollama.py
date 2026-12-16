"""Classifier configuration (review of PR #4): no model id in code, model pinned by name and
digest, and the runtime address limited to internal hosts."""

from __future__ import annotations

import pytest
from gateway.platform.config import (
    DEFAULT_OLLAMA_ALLOWED_CIDRS,
    MAX_OLLAMA_PARALLEL,
    ConfigError,
    Settings,
    load_settings,
)

from tests.conftest import TEST_ENV

#: Synthetic values: an arbitrary name in model id format and a made-up digest.
MODEL = "local-classifier:test"
DIGEST = "0123456789abcdef" * 4


def _ollama_env(**overrides: str) -> dict[str, str]:
    env = dict(
        TEST_ENV,
        GATEWAY_CLASSIFIER="ollama",
        GATEWAY_OLLAMA_MODEL=MODEL,
        GATEWAY_OLLAMA_DIGEST=DIGEST,
    )
    env.update(overrides)
    return env


def test_no_model_is_defaulted_in_code() -> None:
    assert Settings.__dataclass_fields__["ollama_model"].default == ""
    settings = load_settings(dict(TEST_ENV))
    assert settings.classifier == "heuristic"
    assert settings.ollama_model == ""
    assert settings.ollama_digest is None


def test_ollama_with_pinned_model_and_digest() -> None:
    settings = load_settings(_ollama_env())
    assert settings.classifier == "ollama"
    assert settings.ollama_model == MODEL
    assert settings.ollama_digest == DIGEST
    assert settings.ollama_url == "http://127.0.0.1:11434"


@pytest.mark.parametrize("missing", ["GATEWAY_OLLAMA_MODEL", "GATEWAY_OLLAMA_DIGEST"])
def test_ollama_requires_model_and_digest(missing: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings(_ollama_env(**{missing: ""}))
    assert missing in str(info.value)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://127.0.0.1:11434", "http://127.0.0.1:11434"),
        ("http://localhost:11434/", "http://localhost:11434"),
        ("http://ollama:11434", "http://ollama:11434"),
        ("http://[::1]:11434", "http://[::1]:11434"),
        ("https://127.0.0.2:8443", "https://127.0.0.2:8443"),
    ],
)
def test_ollama_url_internal_hosts(url: str, expected: str) -> None:
    assert load_settings(_ollama_env(GATEWAY_OLLAMA_URL=url)).ollama_url == expected


@pytest.mark.parametrize(
    "url",
    [
        "http://192.0.2.10:11434",
        "https://ollama.example.com",
        "ftp://127.0.0.1:11434",
        "http://demo@127.0.0.1:11434",
        "http://127.0.0.1:11434/api",
        "http://127.0.0.1:11434?next=1",
        "http://127.0.0.1:11434#x",
        "http://127.0.0.1:99999",
        "127.0.0.2:11434",
    ],
)
def test_ollama_url_rejects_other_egress_targets(url: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings(_ollama_env(GATEWAY_OLLAMA_URL=url))
    assert "GATEWAY_OLLAMA_URL" in str(info.value)
    assert url not in str(info.value)


def test_ollama_url_is_checked_with_heuristic_too() -> None:
    with pytest.raises(ConfigError):
        load_settings(dict(TEST_ENV, GATEWAY_OLLAMA_URL="http://192.0.2.10:11434"))


def test_allowed_networks_default_to_the_compose_network() -> None:
    settings = load_settings(_ollama_env())
    assert settings.ollama_allowed_cidrs == DEFAULT_OLLAMA_ALLOWED_CIDRS


def test_allowed_networks_from_the_environment() -> None:
    raw = " 10.213.89.0/28, 192.168.50.0/24 ,fd00:ab::/64"
    settings = load_settings(_ollama_env(GATEWAY_OLLAMA_ALLOWED_CIDRS=raw))
    assert settings.ollama_allowed_cidrs == ("10.213.89.0/28", "192.168.50.0/24", "fd00:ab::/64")


@pytest.mark.parametrize(
    "raw",
    [
        "0.0.0.0/0",
        "8.8.8.0/24",
        "169.254.0.0/16",
        "10.213.89.5/28",
        "0.0.0.0/8",
        "10.0.0.0/7",
        "::/0",
        "fe80::/10",
        "kein-netz",
        ",",
    ],
)
def test_allowed_networks_must_be_internal(raw: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings(_ollama_env(GATEWAY_OLLAMA_ALLOWED_CIDRS=raw))
    assert "GATEWAY_OLLAMA_ALLOWED_CIDRS" in str(info.value)
    assert raw not in str(info.value) or raw == ","


def test_request_budget_and_gate_defaults() -> None:
    """ADR-003 start value 10 s for the classifier deadline; one call at a time as the D1
    profile's OLLAMA_NUM_PARALLEL=1 (security review dos-limits-02)."""
    settings = load_settings(_ollama_env())
    assert settings.classifier_deadline_s == 10.0
    assert settings.ollama_max_parallel == 1


def test_request_budget_and_gate_from_the_environment() -> None:
    settings = load_settings(
        _ollama_env(GATEWAY_CLASSIFIER_DEADLINE_S="45.5", GATEWAY_OLLAMA_MAX_PARALLEL="4")
    )
    assert settings.classifier_deadline_s == 45.5
    assert settings.ollama_max_parallel == 4
    # Empty values (compose passes unset variables as "") keep the defaults.
    empty = load_settings(
        _ollama_env(GATEWAY_CLASSIFIER_DEADLINE_S="", GATEWAY_OLLAMA_MAX_PARALLEL="")
    )
    assert (empty.classifier_deadline_s, empty.ollama_max_parallel) == (10.0, 1)


@pytest.mark.parametrize("raw", ["0", "0.5", "121", "zehn", "nan"])
def test_request_budget_must_be_in_range(raw: str) -> None:
    with pytest.raises(ConfigError, match="GATEWAY_CLASSIFIER_DEADLINE_S"):
        load_settings(_ollama_env(GATEWAY_CLASSIFIER_DEADLINE_S=raw))


@pytest.mark.parametrize(
    "raw", ["0", "9", "33", "-1", "1.5", "zwei", "²", "0000000001", "1" + "0" * 5000]
)
def test_gate_size_must_be_a_small_whole_number(raw: str) -> None:
    """More than 9 digits is refused before int(): Python refuses to convert strings of more
    than 4300 digits with a plain ValueError, which would end the start with a traceback."""
    with pytest.raises(ConfigError, match="GATEWAY_OLLAMA_MAX_PARALLEL"):
        load_settings(_ollama_env(GATEWAY_OLLAMA_MAX_PARALLEL=raw))


def test_gate_size_is_at_most_eight() -> None:
    """Review of PR #47, F2: the gate admits twice MAX_PARALLEL calls (running plus waiting);
    with 8 that is 16 of the 40 worker threads shared with /health/live and the console."""
    assert MAX_OLLAMA_PARALLEL == 8
    assert load_settings(_ollama_env(GATEWAY_OLLAMA_MAX_PARALLEL="8")).ollama_max_parallel == 8
    with pytest.raises(ConfigError) as info:
        load_settings(_ollama_env(GATEWAY_OLLAMA_MAX_PARALLEL="9"))
    message = str(info.value)
    assert message.startswith("GATEWAY_OLLAMA_MAX_PARALLEL muss eine ganze Zahl zwischen 1 und 8")
    assert "Worker-Thread" in message
