from __future__ import annotations

import pytest
from gateway.platform.config import ConfigError, load_settings

from tests.conftest import TEST_ENV


def test_valid_settings_and_defaults() -> None:
    settings = load_settings(dict(TEST_ENV))
    assert settings.bind_host == "127.0.0.1"
    assert settings.allow_real_providers is False
    assert settings.classifier == "heuristic"
    assert settings.cookie_secure is False  # loopback default
    assert "test-only" not in repr(settings)


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        ({"GATEWAY_ADMIN_PASSWORD": ""}, "GATEWAY_ADMIN_PASSWORD fehlt"),
        ({"GATEWAY_ADMIN_PASSWORD": "short"}, "zu kurz"),
        ({"GATEWAY_KEY_PEPPER": ""}, "GATEWAY_KEY_PEPPER"),
        ({"GATEWAY_CLASSIFIER": "magic"}, "GATEWAY_CLASSIFIER"),
        ({"GATEWAY_ALLOW_REAL_PROVIDERS": "maybe"}, "true oder false"),
        ({"GATEWAY_PORT": "99999"}, "GATEWAY_PORT"),
        ({"GATEWAY_BIND_HOST": "192.0.2.10", "GATEWAY_COOKIE_SECURE": "false"}, "COOKIE_SECURE"),
    ],
)
def test_invalid_settings_abort(change: dict[str, str], fragment: str) -> None:
    env = dict(TEST_ENV, **change)
    with pytest.raises(ConfigError) as info:
        load_settings(env)
    assert fragment in str(info.value)
    assert "test-only" not in str(info.value)


def test_non_loopback_bind_forces_secure_cookies() -> None:
    settings = load_settings(dict(TEST_ENV, GATEWAY_BIND_HOST="192.0.2.10"))
    assert settings.cookie_secure is True


def test_provider_keys_are_hidden() -> None:
    env = dict(TEST_ENV, GATEWAY_OPENAI_API_KEY="fake-provider-key-0001")
    settings = load_settings(env)
    key = settings.providers["openai"].api_key
    assert key is not None and key.reveal() == "fake-provider-key-0001"
    assert "fake-provider-key" not in repr(settings.providers)
