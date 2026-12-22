"""Start of ``gateway-demo`` beyond loopback (auth-web-06): refused without the container flag,
a warning without secrets with it. Core dumps are switched off first, and a failure there stops
the start (secrets-ci-ops-01). Nothing binds: ``gateway.serving.serve`` is replaced (``run``
imports it, and with it uvicorn, only after the hardening), and the hardening of the real
process is replaced too (tests/unit/gateway/test_process_hardening.py runs it in a child).

A stop signal ends the process only after the console queue is written. The tests here cover
the part of ``gateway.main`` and raise no real signal; tests/unit/gateway/test_serving.py covers
the part of uvicorn, and tests/unit/gateway/test_stop_signal.py the real process.
"""

from __future__ import annotations

import logging
import os
import signal
import threading
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from gateway import main, serving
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
    """Calls of ``gateway.serving.serve``; each returns at once, without a stop signal."""
    calls: list[dict[str, Any]] = []

    def serve(app: Any, **kwargs: Any) -> None:
        calls.append(kwargs)

    environment.setattr(serving, "serve", serve)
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


def name_of(handler: Any) -> str:
    if isinstance(handler, signal.Handlers):
        return handler.name
    return str(getattr(handler, "__name__", handler))


def handler_name(signum: int) -> str:
    """Name of the current handler of ``signum``, for the order of events."""
    return name_of(signal.getsignal(signum))


def signal_name(signum: int) -> str:
    return signal.Signals(signum).name


class Console:
    """Stands in for ``ConsoleQueue``; notes its creation, and each ``close`` with the handlers
    that SIGTERM and SIGINT have at that moment."""

    def __init__(self, events: list[str]) -> None:
        self.events = events
        events.append("queue")

    def close(self) -> None:
        self.events.append(f"close {handler_name(signal.SIGTERM)} {handler_name(signal.SIGINT)}")


def note(signum: int, frame: Any) -> None:
    """A handler set from Python; never called, since no test here raises a signal."""


@pytest.fixture
def fresh_stop_signals() -> Iterator[None]:
    """The stop signals with the handlers of a fresh process; the old ones come back afterwards.

    Python's handler for SIGINT raises KeyboardInterrupt; SIGTERM (and SIGBREAK on Windows) has
    the default handler, which ends the process.
    """
    previous = [(signum, signal.getsignal(signum)) for signum in main.STOP_SIGNALS]
    for signum in main.STOP_SIGNALS:
        fresh = signal.default_int_handler if signum == signal.SIGINT else signal.SIG_DFL
        signal.signal(signum, fresh)
    yield
    for signum, handler in previous:
        if handler is not None:
            signal.signal(signum, handler)


def test_console_queue_closes_even_when_the_server_ends_badly(
    environment: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    events: list[str] = []

    def serve(app: Any, **kwargs: Any) -> None:
        events.append("serve")
        raise SystemExit(3)  # what gateway.serving.serve does when the server did not start

    environment.setattr(main, "queue_console_log", lambda: Console(events))
    environment.setattr(serving, "serve", serve)
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    with pytest.raises(SystemExit) as info:
        main.run()
    assert info.value.code == 3
    assert events == ["queue", "serve", "close SIG_DFL SIG_DFL"]


@pytest.mark.usefixtures("fresh_stop_signals")
def test_stop_signal_ends_the_process_right_after_the_queue_is_written(
    environment: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    """``on_stop`` runs where uvicorn would raise the signal again: write the queue, then end."""
    events: list[str] = []

    def serve(
        app: Any, *, host: str, port: int, kept: frozenset[int], on_stop: Callable[[int], None]
    ) -> int:
        assert signal.SIGTERM in kept  # the default handler would end the process at once
        assert signal.SIGINT not in kept  # Python's handler: KeyboardInterrupt, as before
        events.append("serve")
        on_stop(signal.SIGTERM)  # as GatewayServer.serve does right after uvicorn's shutdown
        events.append("on_stop returned")
        return signal.SIGTERM

    def end_by_signal(signum: int) -> None:
        # Returns, as for PID 1 in a container, where the kernel ignores the signal.
        events.append(f"end {signal_name(signum)}")

    environment.setattr(main, "queue_console_log", lambda: Console(events))
    environment.setattr(serving, "serve", serve)
    environment.setattr(main, "end_by_signal", end_by_signal)
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    main.run()
    assert events == [
        "queue",
        "serve",
        "close SIG_DFL SIG_DFL",
        "end SIGTERM",
        "on_stop returned",
        # run writes and ends once more; a second close of the real queue does nothing.
        "close SIG_DFL SIG_DFL",
        "end SIGTERM",
    ]
    assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


@pytest.mark.usefixtures("fresh_stop_signals")
@pytest.mark.parametrize(
    ("returned", "ending"),
    [(None, []), (signal.SIGTERM, ["end SIGTERM"])],
    ids=["no stop signal", "Ctrl+C before on_stop"],
)
def test_run_ends_by_the_stop_signal_that_serve_returns(
    environment: pytest.MonkeyPatch,
    tmp_path: Any,
    returned: int | None,
    ending: list[str],
) -> None:
    """A kept signal comes back without ``on_stop`` when uvicorn raised Ctrl+C again first."""
    events: list[str] = []

    def serve(app: Any, **kwargs: Any) -> int | None:
        events.append("serve")
        return returned

    def end_by_signal(signum: int) -> None:
        events.append(f"end {signal_name(signum)}")

    environment.setattr(main, "queue_console_log", lambda: Console(events))
    environment.setattr(serving, "serve", serve)
    environment.setattr(main, "end_by_signal", end_by_signal)
    environment.setenv("GATEWAY_DATABASE_PATH", str(tmp_path / "gateway.sqlite3"))
    main.run()
    assert events == ["queue", "serve", "close SIG_DFL SIG_DFL", *ending]


@pytest.mark.usefixtures("fresh_stop_signals")
def test_stop_signals_have_the_default_handler_while_the_queue_is_written() -> None:
    """Ctrl+C or a further ``kill`` meanwhile ends the process at once, as without the queue."""
    signal.signal(signal.SIGTERM, note)
    events: list[str] = []
    main.write_console_queue(Console(events))
    assert events == ["queue", "close SIG_DFL SIG_DFL"]
    assert signal.getsignal(signal.SIGTERM) is note
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


@pytest.mark.usefixtures("fresh_stop_signals")
def test_handlers_come_back_when_writing_the_queue_fails() -> None:
    class FailingConsole:
        def close(self) -> None:
            raise RuntimeError("synthetic failure")

    signal.signal(signal.SIGTERM, note)
    with pytest.raises(RuntimeError):
        main.write_console_queue(FailingConsole())
    assert signal.getsignal(signal.SIGTERM) is note
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


@pytest.mark.usefixtures("fresh_stop_signals")
def test_without_a_console_queue_nothing_is_written() -> None:
    signal.signal(signal.SIGTERM, note)
    main.write_console_queue(None)
    assert signal.getsignal(signal.SIGTERM) is note


@pytest.mark.usefixtures("fresh_stop_signals")
def test_queue_is_written_without_handler_changes_outside_the_main_thread() -> None:
    """Only the main thread may change signal handlers; elsewhere uvicorn takes over none."""
    signal.signal(signal.SIGTERM, note)
    events: list[str] = []
    console = Console(events)
    thread = threading.Thread(target=main.write_console_queue, args=(console,))
    thread.start()
    thread.join()
    assert events == ["queue", "close note default_int_handler"]


@pytest.mark.usefixtures("fresh_stop_signals")
def test_a_handler_not_set_from_python_stays_as_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    """``signal.signal`` returns ``None`` for such a handler, and ``None`` cannot be set again."""
    real_signal = signal.signal
    changes: list[str] = []

    def signal_spy(signum: int, handler: Any) -> Any:
        previous = real_signal(signum, handler)
        changes.append(f"{signal_name(signum)} {name_of(handler)}")
        return None if signum == signal.SIGTERM else previous

    with monkeypatch.context() as patch:
        patch.setattr(signal, "signal", signal_spy)
        main.write_console_queue(Console([]))
    assert [change for change in changes if change.startswith("SIGTERM ")] == ["SIGTERM SIG_DFL"]
    assert [change for change in changes if change.startswith("SIGINT ")] == [
        "SIGINT SIG_DFL",
        "SIGINT default_int_handler",
    ]


@pytest.mark.usefixtures("fresh_stop_signals")
def test_only_stop_signals_with_the_default_handler_are_kept() -> None:
    kept = main.stop_signals_with_default_handler()
    assert signal.SIGTERM in kept
    assert signal.SIGINT not in kept
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    assert signal.SIGTERM not in main.stop_signals_with_default_handler()
    signal.signal(signal.SIGTERM, note)
    assert signal.SIGTERM not in main.stop_signals_with_default_handler()
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    assert signal.SIGINT in main.stop_signals_with_default_handler()


@pytest.mark.usefixtures("fresh_stop_signals")
def test_no_stop_signal_is_kept_outside_the_main_thread() -> None:
    kept: list[frozenset[int]] = []
    thread = threading.Thread(target=lambda: kept.append(main.stop_signals_with_default_handler()))
    thread.start()
    thread.join()
    assert kept == [frozenset()]


@pytest.mark.usefixtures("fresh_stop_signals")
def test_end_by_signal_raises_it_with_the_default_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    signal.signal(signal.SIGTERM, note)
    raised: list[str] = []
    with monkeypatch.context() as patch:
        patch.setattr(
            signal,
            "raise_signal",
            lambda signum: raised.append(f"{signal_name(signum)} {handler_name(signum)}"),
        )
        main.end_by_signal(signal.SIGTERM)
    assert raised == ["SIGTERM SIG_DFL"]
