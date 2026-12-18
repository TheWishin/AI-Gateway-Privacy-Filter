"""No core dumps of the gateway process (secrets-ci-ops-01, INV-20, T-SEC-10).

The policy is tested with fakes for the platform, the ``resource`` module and ``prctl``; the
pytest process itself is never changed. One test starts ``gateway.main.run`` in a child process
with an unlimited core limit, as Docker hands it over, reads limit and flag back and checks that
the web stack was not imported before the hardening ran.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from gateway.platform import process_hardening
from gateway.platform.process_hardening import (
    PR_GET_DUMPABLE,
    PR_SET_DUMPABLE,
    ProcessHardeningError,
    apply_core_dump_policy,
)

from tests.conftest import TEST_ENV

UNLIMITED = -1


class FakeLimits:
    """Stands in for the ``resource`` module."""

    RLIMIT_CORE = 4

    def __init__(
        self, *, fail: bool = False, sticks: bool = True, start: tuple[int, int] = (-1, -1)
    ) -> None:
        self.current = start
        self.fail = fail
        self.sticks = sticks
        self.calls: list[tuple[int, tuple[int, int]]] = []

    def getrlimit(self, resource: int, /) -> tuple[int, int]:
        assert resource == self.RLIMIT_CORE
        return self.current

    def setrlimit(self, resource: int, limits: tuple[int, int], /) -> None:
        self.calls.append((resource, limits))
        if self.fail:
            raise ValueError("not allowed")
        if self.sticks:
            self.current = limits


class FakePrctl:
    def __init__(self, *, set_result: int = 0, flag_after: int = 0) -> None:
        self.set_result = set_result
        self.flag_after = flag_after
        self.calls: list[tuple[int, int, int, int, int]] = []

    def __call__(self, option: int, arg2: int, arg3: int, arg4: int, arg5: int) -> int:
        self.calls.append((option, arg2, arg3, arg4, arg5))
        return self.set_result if option == PR_SET_DUMPABLE else self.flag_after


def _never_loaded() -> FakePrctl:
    raise AssertionError("prctl must not be used on this platform")


def test_linux_sets_core_limit_to_zero_and_clears_the_dumpable_flag() -> None:
    limits, prctl = FakeLimits(), FakePrctl()
    apply_core_dump_policy("linux", limits, lambda: prctl)
    assert limits.calls == [(FakeLimits.RLIMIT_CORE, (0, 0))]
    assert limits.current == (0, 0)
    assert prctl.calls == [(PR_SET_DUMPABLE, 0, 0, 0, 0), (PR_GET_DUMPABLE, 0, 0, 0, 0)]


@pytest.mark.parametrize(
    "limits",
    [FakeLimits(fail=True), FakeLimits(sticks=False), None],
    ids=["setrlimit-refused", "limit-not-applied", "no-resource-module"],
)
def test_linux_refuses_to_start_without_core_limit(limits: FakeLimits | None) -> None:
    with pytest.raises(ProcessHardeningError) as info:
        apply_core_dump_policy("linux", limits, _never_loaded)
    assert info.value.control == "RLIMIT_CORE"


@pytest.mark.parametrize(
    "prctl",
    [FakePrctl(set_result=-1), FakePrctl(flag_after=1)],
    ids=["prctl-failed", "flag-still-set"],
)
def test_linux_refuses_to_start_while_dumpable(prctl: FakePrctl) -> None:
    with pytest.raises(ProcessHardeningError) as info:
        apply_core_dump_policy("linux", FakeLimits(), lambda: prctl)
    assert info.value.control == "PR_SET_DUMPABLE"


@pytest.mark.parametrize("error", [OSError("no libc"), AttributeError("prctl")])
def test_linux_refuses_to_start_without_prctl(error: Exception) -> None:
    def loader() -> FakePrctl:
        raise error

    with pytest.raises(ProcessHardeningError) as info:
        apply_core_dump_policy("linux", FakeLimits(), loader)
    assert info.value.control == "PR_SET_DUMPABLE"


def test_macos_sets_core_limit_to_zero_without_prctl(caplog: pytest.LogCaptureFixture) -> None:
    limits = FakeLimits(start=(0, UNLIMITED))
    apply_core_dump_policy("darwin", limits, _never_loaded)
    assert limits.current == (0, 0)
    assert caplog.records == []


def test_macos_refuses_to_start_when_the_limit_cannot_be_set() -> None:
    with pytest.raises(ProcessHardeningError):
        apply_core_dump_policy("darwin", FakeLimits(fail=True), _never_loaded)


def test_without_resource_module_one_warning_and_the_start_continues(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    apply_core_dump_policy("win32", None, _never_loaded)
    [record] = caplog.records
    assert record.levelno == logging.WARNING
    assert record.getMessage() == process_hardening.CORE_DUMPS_NOT_LIMITED_WARNING
    assert record.getMessage().startswith("core_dumps_not_limited: ")


def test_refusal_names_control_and_start_check_only() -> None:
    text = str(ProcessHardeningError("PR_SET_DUMPABLE"))
    assert "PR_SET_DUMPABLE" in text
    assert "START_SWAP_COREDUMP" in text


#: Loaded only after the hardening: the web stack takes about half a second to import and loads
#: native extensions while the environment already holds admin password, pepper and provider
#: keys (review of secrets-ci-ops-01).
LOADED_AFTER_HARDENING = (
    "gateway.bootstrap",
    "gateway.serving",
    "uvicorn",
    "fastapi",
    "starlette",
    "sqlalchemy",
    "pydantic",
    "pydantic_core",
    "httpx",
    "gw_privacy",
    "gw_inference",
    "_ssl",
    "_sqlite3",
)

#: Runs in a child process: raise the inherited soft limit to the hard limit (Docker hands
#: containers an unlimited one), start ``gateway.main.run``, note which of the modules above
#: are loaded when the hardening starts, and report the state at the moment uvicorn would open
#: the port. Nothing binds.
CHILD = """
import ctypes, json, resource, sys
_, hard = resource.getrlimit(resource.RLIMIT_CORE)
resource.setrlimit(resource.RLIMIT_CORE, (hard, hard))
from gateway import main
state = {}
harden = main.disable_core_dumps
def report(server, sockets=None):
    state["limit"] = list(resource.getrlimit(resource.RLIMIT_CORE))
    if sys.platform.startswith("linux"):
        state["dumpable"] = ctypes.CDLL(None, use_errno=True).prctl(3, 0, 0, 0, 0)
    print(json.dumps(state))
    server.started = True
def harden_and_watch():
    state["loaded"] = sorted(name for name in MODULES if name in sys.modules)
    harden()
    import uvicorn
    uvicorn.Server.run = report
main.disable_core_dumps = harden_and_watch
main.run()
"""


@pytest.mark.skipif(sys.platform == "win32", reason="no core limit on Windows")
def test_started_gateway_has_core_limit_zero_and_is_not_dumpable(tmp_path: Path) -> None:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GATEWAY_")}
    env.update(TEST_ENV, GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"))
    script = f"MODULES = {LOADED_AFTER_HARDENING!r}\n{CHILD}"
    result = subprocess.run(  # noqa: S603 - the test interpreter with a fixed script
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    state = json.loads(result.stdout.strip().splitlines()[-1])
    assert state["loaded"] == []
    assert state["limit"] == [0, 0]
    if sys.platform.startswith("linux"):
        assert state["dumpable"] == 0
