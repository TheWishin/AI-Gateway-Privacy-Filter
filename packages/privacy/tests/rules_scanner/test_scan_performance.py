"""Linear-time guard: 64 KiB adversarial inputs scan well under one second.

CPU time of this process is measured, so other processes on a shared machine do not distort
the result. A super-linear pattern or step turns these inputs into many seconds; measured values
are about 0.01 to 0.3 s per input. The AHV and IBAN mix of security review finding dos-limits-01
took 1.3 s per scan (2.7 s per ``inspect``) before the double-match removal became linear.
"""

from __future__ import annotations

import contextlib
import random
import time

import pytest
from gw_privacy import pipeline
from gw_privacy import policy as policy_engine
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.policy.defaults import default_policy_document
from gw_privacy.rules import ScanError, scan
from gw_privacy.types import Action, BlockReason

from ._support import ahv, grouped, iban

SIZE = 64 * 1024
LIMIT_SECONDS = 1.0


def _fill(unit: str) -> str:
    return (unit * (SIZE // len(unit) + 1))[:SIZE]


def _random_digit_groups() -> str:
    rng = random.Random(7)  # noqa: S311 - deterministic test data, not cryptography
    groups = ("".join(rng.choice("0123456789") for _ in range(4)) for _ in range(SIZE // 5 + 1))
    return " ".join(groups)[:SIZE]


def _ahv_iban_mix() -> str:
    """Spaced valid IBANs, then one-gap AHV numbers with a valid check digit (dos-limits-01).
    Each value gives two identical candidates (type and chain recognizer)."""
    compact_ahv = ahv("000000000")
    spaced_iban = grouped(iban("NO", "86011117947"))
    return ((spaced_iban + ",") * 1700 + _fill(f"{compact_ahv[:4]} {compact_ahv[4:]},"))[:SIZE]


ADVERSARIAL = {
    "digits": "1" * SIZE,
    "spaced-digits": _fill("1 "),
    "spaced-card-prefix": _fill("4 "),
    "random-digit-groups": _random_digit_groups(),
    "dotted-digits": _fill("1."),
    "dashed-digits": _fill("1-"),
    "plus-digits": _fill("+41 "),
    "iban-heads": _fill("CH12 "),
    "glued-iban-heads": _fill("CH12"),
    "iban-words": _fill("FR76 0000 "),
    "ahv-heads": _fill("756."),
    "spaced-ahv-heads": _fill("7 5 6 "),
    "ipv4-like": _fill("1.2.3.4."),
    "ipv6-like": _fill("ab:"),
    "at-signs": "@" * SIZE,
    "email-like": _fill("a.b@c.d "),
    "brackets": "[" * SIZE,
    "placeholders": _fill("[EMAIL_1]"),
    "unissued-placeholders": _fill("[CH93_1]"),
    "marker-lines": _fill("VERTRAULICH\n"),
    "letter-spaced": _fill("V E R T R A U L I C H "),
    "token-heads": _fill("sk-" + "a" * 19 + " "),
    "assignment-heads": _fill('"pass' + 'word": '),
    "short-assignments": _fill("pw=to" + "ken:"),
    "jwt-heads": _fill("eyJ" + "a" * 6 + ".eyJ"),
    "pem-heads": _fill("-----BEGIN " + "PRIVATE KEY-----"),
    "combining-marks": _fill("a" + "\N{COMBINING ACUTE ACCENT}" * 31),
    "zero-width": "\N{ZERO WIDTH SPACE}" * SIZE,
    "mixed": _fill("Anna Muster, CH93 0076 2011 6238 5295 7, 079 123 45 67, [EMAIL_1] "),
    "ahv-iban-mix": _ahv_iban_mix(),
}


def _cpu_seconds(text: str, terms: tuple[str, ...] = ()) -> float:
    start = time.process_time()
    with contextlib.suppress(ScanError):  # refusing is fine, it only has to be fast
        scan(text, custom_terms=terms)
    return time.process_time() - start


@pytest.mark.parametrize("name", sorted(ADVERSARIAL))
def test_adversarial_input_scans_fast(name: str) -> None:
    assert len(ADVERSARIAL[name]) == SIZE
    assert _cpu_seconds(ADVERSARIAL[name]) < LIMIT_SECONDS


def test_custom_terms_scan_fast() -> None:
    terms = (*("a" * n for n in range(2, 52)), "a a a a a")
    assert _cpu_seconds(_fill("a "), terms) < LIMIT_SECONDS
    assert _cpu_seconds(_fill("a"), terms) < LIMIT_SECONDS


def test_inspect_and_output_check_of_the_ahv_iban_mix_stay_fast() -> None:
    """The bracket makes ``scan_rules`` scan the neutral view as well, which doubles the work
    of the rule stage (dos-limits-01: 2.7 s before the fix)."""
    text = ("[x] " + ADVERSARIAL["ahv-iban-mix"])[:SIZE]
    policy = policy_engine.parse_policy(default_policy_document(), policy_id="pol-perf", version=1)
    detector = HeuristicDetector()
    start = time.process_time()
    result = pipeline.inspect([text], policy, detector)
    assert time.process_time() - start < LIMIT_SECONDS
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY
    start = time.process_time()
    output = pipeline.check_output(text, frozenset(), policy, detector)
    assert time.process_time() - start < LIMIT_SECONDS
    assert output.decision is Action.BLOCK
