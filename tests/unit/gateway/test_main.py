"""Start of ``gateway-demo`` beyond loopback (auth-web-06): refused without the container flag,
a warning without secrets with it. Core dumps are switched off first, and a failure there stops
the start (secrets-ci-ops-01). Nothing binds: ``uvicorn.run`` is replaced (``run`` imports
uvicorn only after the hardening), and the hardening of the real process is replaced too
(tests/unit/gateway/test_process_hardening.py runs it in a child)."""

from __future__ import annotations

import logging
import os
from typing import Any

import pytest
import uvicorn
from gateway import main
from gateway.platform.config import load_settings
from gateway.platform.process_hardening import ProcessHardeningError

from tests.conftest import TEST_ENV

#: Configuration value under test only; nothing binds in these tests.
ALL_INTERFACES = "0.0.0.0"  # noqa: S104 - config value under test, nothing binds
SECRETS = (TEST_ENV["GATEWAY_ADMIN_PASSWORD"], TEST_ENV["GATEWAY_KEY_PEPPER"])


@pytest.fixture(autouse=True)
def start_steps(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Order of the start steps; keeps the pytest process itself dumpable and unchanged."""
    steps: list[str] = []
    monkeypatch.setattr(main, "disable_core_dumps", lambda: steps.append("disable_core_dumps"))
    real_load_settings = main.load_settings

    def load_settings_spy() -> Any:
        steps.append("load_settings")
        return real_load_settings()

    monkeypatch.setattr(main, "load_settings", load_settings_spy)
    return steps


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
    environment.setattr(uvicorn, "run", lambda app, **kwargs: calls.append(kwargs))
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


def test_core_dumps_are_disabled_before_the_configuration_is_loaded(
    environment: pytest.MonkeyPatch,
    served: list[dict[str, Any]],
    start_steps: list[str],
    tmp_path: Any,
) -> None:
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    main.run()
    assert start_steps == ["disable_core_dumps", "load_settings"]
    assert len(served) == 1


def test_start_after_the_launcher_does_not_harden_a_second_time(
    environment: pytest.MonkeyPatch,
    served: list[dict[str, Any]],
    start_steps: list[str],
    tmp_path: Any,
) -> None:
    # gateway.launcher switches core dumps off itself before it handles any secret; the
    # policy holds for the whole process (tests/unit/launcher checks it in a child process).
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    main.run(core_dumps_disabled=True)
    assert start_steps == ["load_settings"]
    assert len(served) == 1


def test_start_is_refused_when_core_dumps_stay_possible(
    environment: pytest.MonkeyPatch,
    served: list[dict[str, Any]],
    start_steps: list[str],
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def refuse() -> None:
        raise ProcessHardeningError("PR_SET_DUMPABLE")

    environment.setattr(main, "disable_core_dumps", refuse)
    caplog.set_level(logging.INFO, logger="gateway.main")
    with pytest.raises(SystemExit) as info:
        main.run()
    assert info.value.code == 2
    assert served == []
    assert start_steps == []
    err = capsys.readouterr().err
    assert err.startswith("Gateway AI startet nicht: Core Dumps lassen sich nicht abschalten")
    assert "START_SWAP_COREDUMP" in err
    [record] = [r for r in caplog.records if r.name == "gateway.main"]
    assert record.levelno == logging.CRITICAL
    assert record.getMessage() == "core_dumps_not_disabled"
    assert vars(record)["control"] == "PR_SET_DUMPABLE"
    assert vars(record)["check"] == "START_SWAP_COREDUMP"
    assert all(secret not in err + str(vars(record)) for secret in SECRETS)
