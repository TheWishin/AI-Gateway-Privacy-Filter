"""Start of ``gateway-demo`` beyond loopback (auth-web-06): refused without the container flag,
a warning without secrets with it. Core dumps are switched off first, and a failure there stops
the start (secrets-ci-ops-01). Nothing binds: ``uvicorn.run`` is replaced (``run`` imports
uvicorn only after the hardening), and the hardening of the real process is replaced too
(tests/unit/gateway/test_process_hardening.py runs it in a child)."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import threading
from collections.abc import Iterator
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
#: A coroutine waits this long for a stop signal that must arrive at once.
SIGNAL_WAIT_SECONDS = 2.0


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


def test_server_logs_through_the_console_queue(
    environment: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    """uvicorn gets no handlers of its own, and the queue closes even when uvicorn ends badly."""
    events: list[str] = []

    class Console:
        def close(self) -> None:
            events.append("close")

    def queue_console_log() -> Console:
        events.append("queue")
        return Console()

    def serve(app: Any, **kwargs: Any) -> None:
        events.append("serve")
        assert kwargs["log_config"] is None
        assert kwargs["access_log"] is False
        raise SystemExit(3)  # what uvicorn.run does when the server did not start

    environment.setattr(main, "queue_console_log", queue_console_log)
    environment.setattr(uvicorn, "run", serve)
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    with pytest.raises(SystemExit) as info:
        main.run()
    assert info.value.code == 3
    assert events == ["queue", "serve", "close"]


@pytest.fixture
def default_sigterm() -> Iterator[None]:
    """SIGTERM with Python's default handler, as in a fresh process; put back afterwards.

    SIGINT is put back too, should a change ever replace its handler.
    """
    sigint = signal.getsignal(signal.SIGINT)
    previous = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    yield
    signal.signal(signal.SIGTERM, previous)
    signal.signal(signal.SIGINT, sigint)


def raise_sigterm() -> None:
    """Raise SIGTERM, but never with the default handler: that would end the test process."""
    assert signal.getsignal(signal.SIGTERM) is not signal.SIG_DFL, "SIGTERM has the default handler"
    signal.raise_signal(signal.SIGTERM)


def sigterm_handler() -> str:
    """Name of the current SIGTERM handler, for the order of events."""
    handler = signal.getsignal(signal.SIGTERM)
    if isinstance(handler, signal.Handlers):
        return handler.name
    return str(getattr(handler, "__name__", handler))


@pytest.mark.usefixtures("default_sigterm")
def test_stop_signal_ends_the_process_only_after_the_queue_is_written(
    environment: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    """uvicorn raises a stop signal again after its shutdown, with the handler it found."""
    events: list[str] = []

    class Console:
        def close(self) -> None:
            # The default handler is back: a further SIGTERM while close waits ends the process.
            events.append(f"close {sigterm_handler()}")

    def queue_console_log() -> Console:
        events.append("queue")
        return Console()

    def serve(app: Any, **kwargs: Any) -> None:
        # As uvicorn/server.py (capture_signals) does after SIGTERM, without a signal from outside.
        found = signal.signal(signal.SIGTERM, signal.SIG_IGN)
        events.append("serve")
        signal.signal(signal.SIGTERM, found)
        try:
            raise_sigterm()
        except main._Stopped:
            # A second SIGTERM on the way out (asyncio, uvicorn) must not raise again.
            raise_sigterm()
            events.append(f"second signal, {sigterm_handler()}")
            raise
        events.append("after the signal")

    environment.setattr(main, "queue_console_log", queue_console_log)
    environment.setattr(uvicorn, "run", serve)
    environment.setattr(main, "end_by_signal", lambda signum: events.append(f"end {signum}"))
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    sigint = signal.getsignal(signal.SIGINT)
    main.run()
    assert events == [
        "queue",
        "serve",
        "second signal, _stop_already_raised",
        "close SIG_DFL",
        f"end {int(signal.SIGTERM)}",
    ]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
    # Only the signals that catch_stop_signals took change: Ctrl+C keeps its handler.
    assert signal.getsignal(signal.SIGINT) is sigint


@pytest.mark.usefixtures("default_sigterm")
def test_stop_signal_right_after_the_handlers_change_still_writes_the_queue(
    environment: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    """A signal can arrive before uvicorn runs; ``run`` still closes the queue and ends by it."""
    events: list[str] = []

    class Console:
        def close(self) -> None:
            events.append(f"close {sigterm_handler()}")

    def queue_console_log() -> Console:
        events.append("queue")
        return Console()

    catch_stop_signals = main.catch_stop_signals

    def catch_then_signal(caught: list[int]) -> None:
        catch_stop_signals(caught)
        raise_sigterm()

    environment.setattr(main, "queue_console_log", queue_console_log)
    environment.setattr(main, "catch_stop_signals", catch_then_signal)
    environment.setattr(uvicorn, "run", lambda app, **kwargs: events.append("serve"))
    environment.setattr(main, "end_by_signal", lambda signum: events.append(f"end {signum}"))
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    main.run()
    assert events == ["queue", "close SIG_DFL", f"end {int(signal.SIGTERM)}"]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL


@pytest.mark.usefixtures("default_sigterm")
def test_stop_signal_in_an_asyncio_callback_reaches_the_caller() -> None:
    """asyncio logs and drops most exceptions from callbacks, and its event loop can then hang."""
    caught: list[int] = []

    async def wait_for_the_signal() -> None:
        asyncio.get_running_loop().call_soon(raise_sigterm)
        await asyncio.sleep(SIGNAL_WAIT_SECONDS)

    try:
        main.catch_stop_signals(caught)
        with pytest.raises(main._Stopped) as info:
            asyncio.run(wait_for_the_signal())
    finally:
        main.release_stop_signals(caught)
    assert info.value.signum == signal.SIGTERM


@pytest.mark.usefixtures("default_sigterm")
def test_signal_right_after_a_handler_change_is_put_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """``catch_stop_signals`` notes each signal before it changes the handler."""
    signal_signal = signal.signal
    raised: list[int] = []

    def change_then_signal(signum: int, handler: Any) -> Any:
        previous = signal_signal(signum, handler)
        if handler is main._raise_stopped and not raised:
            raised.append(signum)
            # Arrives before the next line of catch_stop_signals; the handler is ours by now.
            signal.raise_signal(signum)
        return previous

    caught: list[int] = []
    with monkeypatch.context() as patch:
        patch.setattr(signal, "signal", change_then_signal)
        with pytest.raises(main._Stopped):
            main.catch_stop_signals(caught)
    main.release_stop_signals(caught)
    assert raised == [signal.SIGTERM]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL


@pytest.mark.usefixtures("default_sigterm")
def test_only_stop_signals_with_the_default_handler_are_caught() -> None:
    sigint = signal.getsignal(signal.SIGINT)
    caught: list[int] = []
    try:
        main.catch_stop_signals(caught)
        assert signal.SIGTERM in caught
        assert signal.getsignal(signal.SIGTERM) is not signal.SIG_DFL
        assert signal.SIGINT not in caught
        assert signal.getsignal(signal.SIGINT) is sigint
    finally:
        main.release_stop_signals(caught)
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL


@pytest.mark.usefixtures("default_sigterm")
def test_stop_signals_stay_as_they_are_outside_the_main_thread() -> None:
    caught: list[int] = []
    thread = threading.Thread(target=main.catch_stop_signals, args=(caught,))
    thread.start()
    thread.join()
    assert caught == []
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
