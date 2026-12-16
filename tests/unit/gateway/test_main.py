"""Start of ``gateway-demo`` beyond loopback (auth-web-06): refused without the container flag,
a warning without secrets with it. Nothing binds: uvicorn is replaced."""

from __future__ import annotations

import logging
import os
from typing import Any

import pytest
from gateway import main
from gateway.platform.config import load_settings

from tests.conftest import TEST_ENV

#: Configuration value under test only; nothing binds in these tests.
ALL_INTERFACES = "0.0.0.0"  # noqa: S104 - config value under test, nothing binds
SECRETS = (TEST_ENV["GATEWAY_ADMIN_PASSWORD"], TEST_ENV["GATEWAY_KEY_PEPPER"])


@pytest.fixture
def environment(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Process environment with the test settings only; ``run`` changes global logging."""
    for name in list(os.environ):
        if name.startswith("GATEWAY_"):
            monkeypatch.delenv(name)
    for name, value in TEST_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(logging, "raiseExceptions", logging.raiseExceptions)
    return monkeypatch


@pytest.fixture
def served(environment: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    environment.setattr(main.uvicorn, "run", lambda app, **kwargs: calls.append(kwargs))
    return calls


def test_non_loopback_bind_without_flag_does_not_start(
    environment: pytest.MonkeyPatch,
    served: list[dict[str, Any]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment.setenv("GATEWAY_BIND_HOST", ALL_INTERFACES)
    with pytest.raises(SystemExit) as info:
        main.run()
    assert info.value.code == 2
    assert served == []
    err = capsys.readouterr().err
    assert err.startswith("Gateway AI startet nicht: GATEWAY_BIND_HOST muss 127.0.0.1")
    assert "127.0.0.1:8080:8080" in err
    assert all(secret not in err for secret in SECRETS)


def test_overlong_admin_password_does_not_start(
    environment: pytest.MonkeyPatch,
    served: list[dict[str, Any]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    overlong = "test-only-overlong-" + "p" * 256
    environment.setenv("GATEWAY_ADMIN_PASSWORD", overlong)
    with pytest.raises(SystemExit) as info:
        main.run()
    assert info.value.code == 2
    assert served == []
    err = capsys.readouterr().err
    assert err.startswith(
        "Gateway AI startet nicht: GATEWAY_ADMIN_PASSWORD ist länger als 256 Zeichen."
    )
    assert "test-only-overlong" not in err
    assert all(secret not in err for secret in SECRETS)


def test_container_start_warns_without_secrets(
    environment: pytest.MonkeyPatch,
    served: list[dict[str, Any]],
    caplog: pytest.LogCaptureFixture,
    tmp_path: Any,
) -> None:
    environment.setenv("GATEWAY_BIND_HOST", ALL_INTERFACES)
    environment.setenv("GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY", "true")
    environment.setenv("GATEWAY_COOKIE_SECURE", "false")
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    caplog.set_level(logging.WARNING, logger="gateway.main")
    main.run()
    assert [call["host"] for call in served] == [ALL_INTERFACES]
    [record] = [r for r in caplog.records if r.name == "gateway.main"]
    assert record.levelno == logging.WARNING
    assert record.getMessage() == main.PUBLISHED_ON_LOOPBACK_WARNING
    assert "127.0.0.1:" in record.getMessage()
    assert all(secret not in str(vars(record)) for secret in SECRETS)


@pytest.mark.parametrize("flag", ["true", "false"])
def test_no_warning_on_loopback(flag: str, caplog: pytest.LogCaptureFixture) -> None:
    settings = load_settings(dict(TEST_ENV, GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=flag))
    caplog.set_level(logging.WARNING, logger="gateway.main")
    main.warn_if_published_on_loopback(settings)
    assert [r for r in caplog.records if r.name == "gateway.main"] == []
