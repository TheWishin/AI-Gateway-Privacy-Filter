"""No core dumps of the gateway process (INV-20, start check ``START_SWAP_COREDUMP``).

A core dump holds the whole process memory: raw text from before pseudonymisation, provider
keys, the admin password and the key pepper. ``gateway.main.run`` calls ``disable_core_dumps``
first, before the web stack is imported, before the configuration is loaded and before a port
is open, so no request text can exist yet. Before it run only the interpreter start and the
import of ``gateway.main``, which needs the standard library only; the environment already holds
the secrets then. With Compose, ``ulimits core: 0`` from compose.yaml covers this window; a plain
``docker run`` needs ``--ulimit core=0`` (runbook demo-d1-start, section 5).
This module therefore imports nothing outside the standard library.

- Linux: ``RLIMIT_CORE`` soft and hard 0 and ``prctl(PR_SET_DUMPABLE, 0)``, both read back. The
  kernel writes no core for a process that is not dumpable, not even to a pipe handler such as
  systemd-coredump, which may ignore ``RLIMIT_CORE`` (container-haertung.md R-01). Side effect:
  other processes of the same user can no longer attach to the gateway or read its
  ``/proc/<pid>/environ`` and ``/proc/<pid>/mem``. If either step fails, the gateway does not
  start (fail closed).
- Other systems with the ``resource`` module (macOS): ``RLIMIT_CORE`` soft and hard 0, read back.
  There is no counterpart to ``PR_SET_DUMPABLE``. If the limit cannot be set, no start.
- Without the ``resource`` module (Windows): one warning, the start continues. Crash dumps there
  depend on Windows Error Reporting, a host setting (documented residual risk).

Lowering a limit and clearing the dumpable flag need no privilege, so the start works the same
on Linux, macOS, in CI and in the container. Swap is not a process setting: compose.yaml sets
``memswap_limit`` equal to ``mem_limit`` (``--memory`` equal to ``--memory-swap`` for a plain
``docker run``); the host itself is out of scope (OPS-HARD-22).
"""

from __future__ import annotations

import ctypes
import importlib
import logging
import sys
from collections.abc import Callable
from typing import Final, Protocol, cast

logger = logging.getLogger("gateway.platform.process_hardening")

#: ``<linux/prctl.h>``; stable kernel ABI.
PR_GET_DUMPABLE: Final = 3
PR_SET_DUMPABLE: Final = 4

#: Start check from bereitstellungsvarianten.md 7.1; a deviation blocks the start.
START_CHECK: Final = "START_SWAP_COREDUMP"

#: Fixed text without values, logged once where core dumps cannot be limited (Windows).
CORE_DUMPS_NOT_LIMITED_WARNING: Final = (
    "core_dumps_not_limited: Dieses System kennt kein RLIMIT_CORE. Ob ein Absturz ein "
    "Speicherabbild mit Rohtext und Schlüsseln schreibt, bestimmt die Einstellung des Hosts "
    "(Windows-Fehlerberichterstattung). Nur erfundene Testdaten verwenden."
)

#: Controls that can fail; fixed names, never values.
RLIMIT_CORE_CONTROL: Final = "RLIMIT_CORE"
DUMPABLE_CONTROL: Final = "PR_SET_DUMPABLE"


class ProcessHardeningError(Exception):
    """Core dumps could not be switched off; the gateway must not start."""

    def __init__(self, control: str) -> None:
        super().__init__(control)
        self.control = control

    def __str__(self) -> str:
        return (
            f"Core Dumps lassen sich nicht abschalten ({self.control}, Startprüfung "
            f"{START_CHECK}). Ohne diesen Schutz könnte ein Absturz Rohtext und Schlüssel auf "
            "die Platte schreiben."
        )


class CoreLimits(Protocol):
    """The part of the ``resource`` module used here (the module is missing on Windows)."""

    RLIMIT_CORE: int

    def getrlimit(self, resource: int, /) -> tuple[int, int]: ...

    def setrlimit(self, resource: int, limits: tuple[int, int], /) -> None: ...


#: ``int prctl(int option, unsigned long arg2, unsigned long arg3, unsigned long arg4,
#: unsigned long arg5)``
Prctl = Callable[[int, int, int, int, int], int]


def load_core_limits() -> CoreLimits | None:
    """The ``resource`` module, or ``None`` where it does not exist (Windows)."""
    try:
        return cast(CoreLimits, importlib.import_module("resource"))
    except ImportError:
        return None


def load_prctl() -> Prctl:
    """``prctl`` from the C library of the running process (glibc or musl); Linux only."""
    function = ctypes.CDLL(None, use_errno=True).prctl
    ulong = ctypes.c_ulong
    function.argtypes = (ctypes.c_int, ulong, ulong, ulong, ulong)
    function.restype = ctypes.c_int
    return cast(Prctl, function)


def disable_core_dumps() -> None:
    """Apply the policy of this module to the running process; see the module docstring.

    Raises ``ProcessHardeningError`` if a required step fails. Call before anything else.
    """
    apply_core_dump_policy(sys.platform, load_core_limits(), load_prctl)


def apply_core_dump_policy(
    platform: str, limits: CoreLimits | None, prctl_loader: Callable[[], Prctl]
) -> None:
    """Policy with its system interfaces as parameters (tests pass fakes)."""
    linux = platform.startswith("linux")
    if limits is None:
        if linux:
            raise ProcessHardeningError(RLIMIT_CORE_CONTROL)
        logger.warning(CORE_DUMPS_NOT_LIMITED_WARNING)
        return
    _limit_core_size_to_zero(limits)
    if linux:
        _clear_dumpable_flag(prctl_loader)


def _limit_core_size_to_zero(limits: CoreLimits) -> None:
    try:
        limits.setrlimit(limits.RLIMIT_CORE, (0, 0))
        applied = limits.getrlimit(limits.RLIMIT_CORE)
    except (OSError, ValueError) as exc:
        raise ProcessHardeningError(RLIMIT_CORE_CONTROL) from exc
    if tuple(applied) != (0, 0):
        raise ProcessHardeningError(RLIMIT_CORE_CONTROL)


def _clear_dumpable_flag(prctl_loader: Callable[[], Prctl]) -> None:
    try:
        prctl = prctl_loader()
        result = prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)
        dumpable = prctl(PR_GET_DUMPABLE, 0, 0, 0, 0)
    except (OSError, AttributeError, TypeError, ValueError) as exc:
        # No C library or no prctl symbol: the flag stays set, so the start is refused.
        raise ProcessHardeningError(DUMPABLE_CONTROL) from exc
    if result != 0 or dumpable != 0:
        raise ProcessHardeningError(DUMPABLE_CONTROL)
