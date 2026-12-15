"""Deterministic rule scanner (ticket D1-03, owner: team B).

Frozen signature (D1-02). D1-03 replaces the body and may add private modules in this package.
"""

from __future__ import annotations

from collections.abc import Sequence

from gw_privacy.types import Finding


class ScanError(Exception):
    """Scan could not complete. Carries a stable code only; callers block."""

    def __init__(self, code: str = "SCAN_FAILED") -> None:
        super().__init__(code)
        self.code = code


def scan(text: str, *, custom_terms: Sequence[str] = ()) -> list[Finding]:
    """Scan ``text`` with all D1 recognizers.

    Recognizers: e-mail, phone (CH and international), IBAN (MOD-97), AHV13 (756, EAN-13),
    payment card (Luhn), secret and token formats by known prefixes, IPv4/IPv6,
    confidentiality markers and ``custom_terms`` (case-insensitive, word bounded).

    Returns findings with ``source=RULE`` and offsets into ``text`` (original, code points,
    half-open), sorted by ``(start, end)``. Overlapping findings are allowed; overlap
    resolution is done by ``gw_privacy.resolve``. A look-alike with an invalid check digit is a
    finding with ``certainty=HEURISTIC`` (ST-RULE-11). Placeholders matching
    ``PLACEHOLDER_PATTERN`` are never findings.

    Raises ``ScanError`` if the analysis view cannot be mapped back (ST-RULE-03).
    """
    raise NotImplementedError("D1-03")
