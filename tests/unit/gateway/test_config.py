from __future__ import annotations

import pytest
from gateway.application.control.login import password_accepted
from gateway.platform.config import MAX_ADMIN_PASSWORD_LENGTH, ConfigError, load_settings
from gateway.platform.hosts import LOOPBACK_HOSTS

from tests.conftest import TEST_ENV

#: Configuration value under test only; nothing binds in these tests.
ALL_INTERFACES = "0.0.0.0"  # noqa: S104 - config value under test, nothing binds
#: Test settings minus the test client host: what a real start without extra names gets.
PRODUCTION_ENV = {k: v for k, v in TEST_ENV.items() if k != "GATEWAY_ALLOWED_HOSTS"}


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
        ({"GATEWAY_PORT": "\u00b2"}, "GATEWAY_PORT"),
        ({"GATEWAY_PORT": "\u0668\u0660\u0668\u0660"}, "GATEWAY_PORT"),
        ({"GATEWAY_PORT": "1" + "0" * 5000}, "GATEWAY_PORT"),
        (
            {"GATEWAY_BIND_HOST": "192.0.2.10", "GATEWAY_COOKIE_SECURE": "false"},
            "GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true",
        ),
        ({"GATEWAY_BIND_HOST": ALL_INTERFACES}, "GATEWAY_BIND_HOST muss 127.0.0.1"),
        ({"GATEWAY_BIND_HOST": "::"}, "127.0.0.1:8080:8080"),
        (
            {"GATEWAY_BIND_HOST": ALL_INTERFACES, "GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY": "false"},
            "GATEWAY_BIND_HOST",
        ),
        ({"GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY": "maybe"}, "true oder false"),
        ({"GATEWAY_ALLOWED_HOSTS": "*"}, "GATEWAY_ALLOWED_HOSTS"),
    ],
)
def test_invalid_settings_abort(change: dict[str, str], fragment: str) -> None:
    env = dict(TEST_ENV, **change)
    with pytest.raises(ConfigError) as info:
        load_settings(env)
    assert fragment in str(info.value)
    assert "test-only" not in str(info.value)


def test_admin_password_longer_than_the_login_accepts_aborts_without_the_value() -> None:
    """The login accepts 1 to 256 characters: a longer configured password could never log in,
    so the start refuses it with a fixed message."""
    overlong = "test-only-" + "p" * MAX_ADMIN_PASSWORD_LENGTH
    with pytest.raises(ConfigError) as info:
        load_settings(dict(TEST_ENV, GATEWAY_ADMIN_PASSWORD=overlong))
    assert str(info.value) == (
        "GATEWAY_ADMIN_PASSWORD ist länger als 256 Zeichen. Die Anmeldung nimmt höchstens "
        "256 Zeichen an. Setzen Sie ein kürzeres Passwort."
    )
    assert "test-only" not in str(info.value)
    assert "p" * 20 not in str(info.value)


def test_admin_password_of_the_maximum_length_starts_and_can_log_in() -> None:
    value = "test-only-" + "p" * (MAX_ADMIN_PASSWORD_LENGTH - len("test-only-"))
    assert len(value) == MAX_ADMIN_PASSWORD_LENGTH
    settings = load_settings(dict(TEST_ENV, GATEWAY_ADMIN_PASSWORD=value))
    assert password_accepted(value, settings.admin_password)


def test_non_loopback_bind_needs_the_loopback_publication_flag() -> None:
    """auth-web-06: plain HTTP beyond loopback is refused unless the operator states that the
    container port is published on 127.0.0.1 only."""
    with pytest.raises(ConfigError):
        load_settings(dict(TEST_ENV, GATEWAY_BIND_HOST=ALL_INTERFACES))
    container = load_settings(
        dict(TEST_ENV, GATEWAY_BIND_HOST=ALL_INTERFACES, GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY="true")
    )
    assert container.published_on_loopback_only is True
    assert container.is_loopback is False
    # The bind address is no served host name: the browser uses the published 127.0.0.1 port.
    assert ALL_INTERFACES not in container.allowed_hosts


def test_non_loopback_bind_forces_secure_cookies() -> None:
    settings = load_settings(
        dict(TEST_ENV, GATEWAY_BIND_HOST="192.0.2.10", GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY="true")
    )
    assert settings.cookie_secure is True


def test_compose_settings_start() -> None:
    """The environment of compose.yaml plus the image (Dockerfile) still loads."""
    settings = load_settings(
        dict(
            TEST_ENV,
            GATEWAY_BIND_HOST=ALL_INTERFACES,
            GATEWAY_COOKIE_SECURE="false",
            GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY="true",
            GATEWAY_OLLAMA_URL="http://ollama:11434",
        )
    )
    assert settings.cookie_secure is False
    assert settings.allowed_hosts >= LOOPBACK_HOSTS


@pytest.mark.parametrize("bind_host", ["127.0.0.1", "localhost", "LOCALHOST", "::1", "127.0.0.2"])
def test_loopback_binds_start_without_flag(bind_host: str) -> None:
    settings = load_settings(dict(TEST_ENV, GATEWAY_BIND_HOST=bind_host))
    assert settings.published_on_loopback_only is False
    assert settings.is_loopback is True


def test_allowed_hosts_default_to_loopback_names() -> None:
    """auth-web-02: production default is 127.0.0.1, localhost and [::1]; the test client host
    is allowed only because the test settings name it."""
    settings = load_settings(dict(PRODUCTION_ENV))
    assert settings.allowed_hosts == LOOPBACK_HOSTS == {"127.0.0.1", "localhost", "::1"}
    assert "testserver" not in settings.allowed_hosts
    assert "testserver" in load_settings(dict(TEST_ENV)).allowed_hosts


def test_another_loopback_bind_address_is_served() -> None:
    settings = load_settings(dict(PRODUCTION_ENV, GATEWAY_BIND_HOST="127.0.0.2"))
    assert settings.allowed_hosts == LOOPBACK_HOSTS | {"127.0.0.2"}


def test_allowed_hosts_add_canonical_names() -> None:
    raw = " Gateway.Localhost. , demo-box,,[FD00::1], 192.0.2.10 ,fd00:0:0:0:0:0:0:2"
    settings = load_settings(dict(PRODUCTION_ENV, GATEWAY_ALLOWED_HOSTS=raw))
    assert settings.allowed_hosts == LOOPBACK_HOSTS | {
        "gateway.localhost",
        "demo-box",
        "fd00::1",
        "192.0.2.10",
        "fd00::2",
    }


@pytest.mark.parametrize(
    "raw",
    [
        "*",
        "*.example.org",
        "gateway.localhost:8080",
        "http://gateway.localhost",
        "gateway.localhost/admin",
        "user@gateway.localhost",
        "gate way",
        "-gateway",
        "[fe80::1%25eth0]",
        "gateway..localhost",
        "a" * 64 + ".example",
    ],
)
def test_invalid_allowed_hosts_abort_without_echo(raw: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings(dict(TEST_ENV, GATEWAY_ALLOWED_HOSTS=f"demo-box,{raw}"))
    assert "GATEWAY_ALLOWED_HOSTS" in str(info.value)
    assert raw not in str(info.value)


def test_provider_keys_are_hidden() -> None:
    env = dict(TEST_ENV, GATEWAY_OPENAI_API_KEY="fake-provider-key-0001")
    settings = load_settings(env)
    key = settings.providers["openai"].api_key
    assert key is not None and key.reveal() == "fake-provider-key-0001"
    assert "fake-provider-key" not in repr(settings.providers)
