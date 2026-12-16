"""Running time on adversarial 64 KiB input (64 KiB is the body limit of the data plane).

The fake scanner is linear, so the measurement covers the D1-05 code: placeholder matching,
neutral view, transformation, egress recheck and output check. CPU time of this process is
measured, so load from other processes on the machine does not count.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from gw_privacy.pipeline import check_output, inspect, recheck_egress
from gw_privacy.testing import StaticDetector
from gw_privacy.types import Action, BlockReason, PolicySnapshot

from .conftest import COMPACT_IBAN, FakeScanner

SIZE = 64 * 1024
#: Generous bound per call; linear code needs a few milliseconds, quadratic code seconds.
LIMIT_SECONDS = 1.0


def _fill(unit: str) -> str:
    return (unit * (SIZE // len(unit) + 1))[:SIZE]


CASES = {
    "unclosed underscore run": "[" + _fill("A_")[1:],
    "many openings": _fill("[A"),
    "brackets only": _fill("["),
    "unclosed placeholder starts": _fill("[A_1"),
    "digit runs": "[A" + _fill("_1")[2:],
    "one huge forged token": "[" + "A" * (SIZE - 4) + "_1]",
    "many forged tokens": _fill("[X_1]"),
    "many incoming placeholders": _fill("[PERSON_1]"),
    "many findings and placeholders": _fill(f"a.b@example.com [EMAIL_1] {COMPACT_IBAN} "),
    "forged tokens around values": _fill(f"[{COMPACT_IBAN}_1] [IBAN_{COMPACT_IBAN}_2] "),
}


def _cpu_seconds(call: Callable[[], object]) -> float:
    start = time.process_time()
    call()
    return time.process_time() - start


@pytest.mark.parametrize("text", CASES.values(), ids=CASES.keys())
def test_adversarial_input_runs_in_linear_time(
    scanner: FakeScanner, policy: PolicySnapshot, text: str
) -> None:
    assert len(text) == SIZE
    known = frozenset({"[PERSON_1]", "[EMAIL_1]", "[REDACTED]"})
    result = inspect([text], policy, StaticDetector())
    assert result.block_reason is not BlockReason.INTERNAL_ERROR
    assert _cpu_seconds(lambda: inspect([text], policy, StaticDetector())) < LIMIT_SECONDS
    assert _cpu_seconds(lambda: check_output(text, known, policy)) < LIMIT_SECONDS
    assert _cpu_seconds(lambda: recheck_egress([text], known, policy)) < LIMIT_SECONDS


def test_adversarial_results_stay_correct(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    # Values inside forged tokens are found; nothing is passed through unchanged.
    released = inspect([CASES["forged tokens around values"]], policy, StaticDetector())
    assert released.decision is Action.REDACT
    assert released.transformed_texts is not None
    assert COMPACT_IBAN not in released.transformed_texts[0]
    forged = check_output(CASES["many forged tokens"], frozenset(), policy)
    assert forged.placeholders_unknown == SIZE // len("[X_1]")
    assert forged.text is not None
    assert "[X_1]" not in forged.text
    incoming = inspect([CASES["many incoming placeholders"]], policy, StaticDetector())
    assert incoming.transformed_texts == (CASES["many incoming placeholders"],)
