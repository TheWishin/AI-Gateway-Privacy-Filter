"""uvicorn for the gateway (``gateway.serving``): a kept stop signal goes to ``on_stop`` right
after the shutdown, instead of back to uvicorn, which would raise it again with the handler it
found. In the test process that handler must never be Python's default one, which would end
pytest: a handler that notes the signal stands in for it, and ``kept`` is given explicitly.
Nothing binds; tests/unit/gateway/test_stop_signal.py runs the real server in a child process.
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import logging
import signal
from collections.abc import Iterator
from typing import Any

import pytest
import uvicorn
from gateway import serving

#: The loggers that ``uvicorn.Config`` changes.
UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access", "uvicorn.asgi")

#: SHA-256 of the code of ``uvicorn.Server`` (0.55.0, as locked) that ``GatewayServer`` repeats
#: (``handle_exit``) or relies on: ``serve`` enters ``capture_signals``, which puts back the
#: handlers and raises the noted signals again.
UVICORN_CODE = {
    "handle_exit": "553276efa26e09ea84b4626425f1d03647f1b043084f5a42994f3ae7e0d1aa1e",
    "capture_signals": "e1bbcd4770d1c8877454c17466d7bb229ec2cb9776e12703830ff64fc024758f",
    "serve": "112ef41af52167e35ebf82b8570d4aec9e64bdc952ed3905abb562fad5320ee5",
}


async def app(scope: Any, receive: Any, send: Any) -> None:
    """Never called: nothing binds."""
    raise AssertionError(scope)


def unused_on_stop(signum: int) -> None:
    """An ``on_stop`` for tests in which no stop signal arrives."""
    raise AssertionError(signum)


def signal_name(signum: int) -> str:
    return signal.Signals(signum).name


def handler_name(signum: int) -> str:
    handler = signal.getsignal(signum)
    return str(getattr(handler, "__name__", handler))


@pytest.fixture
def noted() -> Iterator[list[str]]:
    """SIGTERM and SIGINT with a handler that notes them, in place of the handlers that uvicorn
    finds in the gateway process; the old handlers come back afterwards."""
    events: list[str] = []

    def note(signum: int, frame: Any) -> None:
        events.append(f"noted {signal_name(signum)}")

    previous = [(signum, signal.getsignal(signum)) for signum in (signal.SIGTERM, signal.SIGINT)]
    for signum, _ in previous:
        signal.signal(signum, note)
    yield events
    for signum, handler in previous:
        if handler is not None:
            signal.signal(signum, handler)


@pytest.fixture
def uvicorn_loggers() -> Iterator[None]:
    """``uvicorn.Config`` sets levels and switches the access logger off; put them back."""
    loggers = [logging.getLogger(name) for name in UVICORN_LOGGERS]
    saved = [(log, log.level, log.propagate, list(log.handlers)) for log in loggers]
    yield
    for log, level, propagate, handlers in saved:
        log.setLevel(level)
        log.propagate = propagate
        log.handlers = handlers


def gateway_server(kept: set[int], events: list[str]) -> serving.GatewayServer:
    def on_stop(signum: int) -> None:
        events.append(
            f"on_stop {signal_name(signum)}, SIGTERM handler {handler_name(signal.SIGTERM)}"
        )

    # log_config=None and no log level: this configuration changes no logger.
    return serving.GatewayServer(
        uvicorn.Config(app, log_config=None), kept=frozenset(kept), on_stop=on_stop
    )


def test_kept_stop_signal_is_not_raised_again_after_the_shutdown(noted: list[str]) -> None:
    server = gateway_server({signal.SIGTERM}, noted)
    with server.capture_signals():
        signal.raise_signal(signal.SIGTERM)
        assert noted == []
    assert noted == []
    assert server.stop_signal == signal.SIGTERM
    assert server.should_exit
    assert not server.force_exit
    assert handler_name(signal.SIGTERM) == "note"


def test_other_stop_signals_are_raised_again_as_uvicorn_does(noted: list[str]) -> None:
    server = gateway_server(set(), noted)
    with server.capture_signals():
        signal.raise_signal(signal.SIGTERM)
        assert noted == []
    assert noted == ["noted SIGTERM"]
    assert server.stop_signal is None
    assert server.should_exit


def test_ctrl_c_after_a_kept_signal_forces_the_exit(noted: list[str]) -> None:
    """Python's handler for SIGINT is not kept: uvicorn raises Ctrl+C again, but not SIGTERM."""
    server = gateway_server({signal.SIGTERM}, noted)
    with server.capture_signals():
        signal.raise_signal(signal.SIGTERM)
        signal.raise_signal(signal.SIGINT)
    assert noted == ["noted SIGINT"]
    assert server.stop_signal == signal.SIGTERM
    assert server.force_exit


def test_a_second_sigterm_does_not_force_the_exit(noted: list[str]) -> None:
    """As in uvicorn, only Ctrl+C sets ``force_exit``, which skips the application's shutdown."""
    server = gateway_server({signal.SIGTERM}, noted)
    with server.capture_signals():
        signal.raise_signal(signal.SIGTERM)
        signal.raise_signal(signal.SIGTERM)
    assert noted == []
    assert server.stop_signal == signal.SIGTERM
    assert server.should_exit
    assert not server.force_exit


def test_a_second_kept_ctrl_c_forces_the_exit(noted: list[str]) -> None:
    """SIGINT is kept only with the default handler, set from outside before the start."""
    server = gateway_server({signal.SIGINT}, noted)
    with server.capture_signals():
        signal.raise_signal(signal.SIGINT)
        assert server.should_exit
        assert not server.force_exit
        signal.raise_signal(signal.SIGINT)
    assert noted == []
    assert server.stop_signal == signal.SIGINT
    assert server.force_exit


def test_the_last_kept_signal_is_the_one_that_ends_the_process(noted: list[str]) -> None:
    """uvicorn raises the signals it noted again in reverse order, so the last one ends it."""
    server = gateway_server({signal.SIGTERM, signal.SIGINT}, noted)
    with server.capture_signals():
        signal.raise_signal(signal.SIGTERM)
        signal.raise_signal(signal.SIGINT)
    assert noted == []
    assert server.stop_signal == signal.SIGINT


def test_on_stop_gets_the_signal_once_uvicorn_has_put_the_handlers_back(
    noted: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    server = gateway_server({signal.SIGTERM}, noted)

    async def serve_until_the_signal(sockets: Any = None) -> None:
        noted.append(f"serving, SIGTERM handler {handler_name(signal.SIGTERM)}")
        signal.raise_signal(signal.SIGTERM)

    monkeypatch.setattr(server, "_serve", serve_until_the_signal)
    asyncio.run(server.serve())
    assert noted == [
        "serving, SIGTERM handler handle_exit",
        "on_stop SIGTERM, SIGTERM handler note",
    ]


def test_without_a_stop_signal_on_stop_is_not_called(
    noted: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    server = gateway_server({signal.SIGTERM}, noted)

    async def serve_and_end(sockets: Any = None) -> None:
        noted.append("serving")

    monkeypatch.setattr(server, "_serve", serve_and_end)
    asyncio.run(server.serve())
    assert noted == ["serving"]


@pytest.mark.usefixtures("uvicorn_loggers")
def test_serve_runs_uvicorn_with_the_settings_of_the_gateway(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    servers: list[serving.GatewayServer] = []

    def run(server: serving.GatewayServer, sockets: Any = None) -> None:
        servers.append(server)
        server.started = True

    monkeypatch.setattr(serving.GatewayServer, "run", run)
    stops: list[int] = []
    kept = frozenset({signal.SIGTERM})
    returned = serving.serve(app, host="127.0.0.1", port=8080, kept=kept, on_stop=stops.append)
    assert returned is None
    [server] = servers
    assert server.kept == kept
    assert server.on_stop == stops.append
    config = server.config
    assert config.app is app
    assert (config.host, config.port) == ("127.0.0.1", 8080)
    # No access log, server header or proxy headers; the date header as uvicorn's default.
    assert config.access_log is False
    assert config.server_header is False
    assert config.proxy_headers is False
    assert config.date_header is True
    # No handlers of its own: uvicorn's records go to the root logger and the console queue.
    assert config.log_config is None
    assert config.log_level == "info"
    assert stops == []


def test_settings_left_out_have_the_defaults_of_uvicorn_run() -> None:
    """``serve`` stands in for ``uvicorn.run``; what it leaves out must mean the same."""
    run = inspect.signature(uvicorn.run).parameters
    config = inspect.signature(uvicorn.Config).parameters
    assert set(run) - set(config) == {"app_dir"}  # only puts a folder on sys.path
    differing = [
        name for name in run if name in config and config[name].default != run[name].default
    ]
    assert differing == []


def test_uvicorn_code_that_gateway_server_relies_on_is_unchanged() -> None:
    """After an update of uvicorn: check ``gateway.serving`` against the new code, then update
    ``UVICORN_CODE``."""
    hashes = {
        name: hashlib.sha256(inspect.getsource(getattr(uvicorn.Server, name)).encode()).hexdigest()
        for name in UVICORN_CODE
    }
    assert hashes == UVICORN_CODE


@pytest.mark.usefixtures("uvicorn_loggers")
def test_server_that_did_not_start_ends_with_the_startup_failure_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(serving.GatewayServer, "run", lambda server, sockets=None: None)
    with pytest.raises(SystemExit) as info:
        serving.serve(app, host="127.0.0.1", port=8080, kept=frozenset(), on_stop=unused_on_stop)
    assert info.value.code == 3


@pytest.mark.usefixtures("uvicorn_loggers")
def test_ctrl_c_ends_serve_normally_with_a_kept_signal_still_to_come(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """uvicorn raised Ctrl+C again before ``serve`` of the server could call ``on_stop``."""

    def run(server: serving.GatewayServer, sockets: Any = None) -> None:
        server.started = True
        server.stop_signal = signal.SIGTERM
        raise KeyboardInterrupt

    monkeypatch.setattr(serving.GatewayServer, "run", run)
    kept = frozenset({signal.SIGTERM})
    try:
        returned = serving.serve(
            app, host="127.0.0.1", port=8080, kept=kept, on_stop=unused_on_stop
        )
    except KeyboardInterrupt:
        pytest.fail("Ctrl+C escaped serve")
    assert returned == signal.SIGTERM
