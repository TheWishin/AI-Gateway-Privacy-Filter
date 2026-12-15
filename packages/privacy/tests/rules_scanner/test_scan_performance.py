"""Linear-time guard: 64 KiB adversarial inputs scan well under one second.

CPU time of this process is measured, so other processes on a shared machine do not distort
the result. A super-linear pattern turns these inputs into many seconds; measured values are
about 0.05 to 0.3 s per input.
"""

from __future__ import annotations

import contextlib
import random
import time

import pytest
from gw_privacy.rules import ScanError, scan

SIZE = 64 * 1024
LIMIT_SECONDS = 1.0


def _fill(unit: str) -> str:
    return (unit * (SIZE // len(unit) + 1))[:SIZE]


def _random_digit_groups() -> str:
    rng = random.Random(7)  # noqa: S311 - deterministic test data, not cryptography
    groups = ("".join(rng.choice("0123456789") for _ in range(4)) for _ in range(SIZE // 5 + 1))
    return " ".join(groups)[:SIZE]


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
