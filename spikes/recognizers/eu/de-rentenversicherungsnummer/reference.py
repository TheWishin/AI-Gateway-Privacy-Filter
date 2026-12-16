#!/usr/bin/env python3
"""Reference checker: German pension / social insurance number (DE_SVNR).

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements the rules R1-R9 of
docs/design/recognizers/eu/de-rentenversicherungsnummer.md:

  * analysis view: zero-width characters removed, NFKC per code point,
    offset map back to the original text
  * linear pattern (fixed-width classes, optional single separators)
  * check digit per VKVV section 2 (6), area number table, date plausibility
  * context words (DE/FR/IT/EN) decide for uncertain candidates

It reads the JSONL vector file, checks every expectation including offsets
and exits with 0 only if all vectors and all self-tests pass.

Usage:
    python3 reference.py [path/to/vectors.jsonl]
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

TYPE_VALID = "DE_SVNR"
TYPE_SUSPECT = "DE_SVNR_SUSPECT"

WEIGHTS = (2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1)

# Area numbers (Bereichsnummern), annex to VKVV section 2 (2).
REGIONAL = {2, 3, 4, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21,
            23, 24, 25, 26, 28, 29}
FEDERAL = {n + 40 for n in REGIONAL}          # DRV Bund: regional + 40
KBS = {38, 39, 80, 81, 82, 89}                # Knappschaft-Bahn-See
ZFA = {40}                                    # central allowance office
VALID_AREAS = REGIONAL | FEDERAL | KBS | ZFA

# Removed from the analysis view (subset of the evasion work package table).
ZERO_WIDTH = {0x00AD, 0x034F, 0x180E, 0x200B, 0x200C, 0x200D, 0x2060,
              0x2061, 0x2062, 0x2063, 0x2064, 0xFEFF}

SEP = "[   -]?"
PATTERN = re.compile(
    r"(?<![0-9A-Za-z])"
    r"([0-9]{2})" + SEP +
    r"([0-9]{6})" + SEP +
    r"([A-Za-z])" + SEP +
    r"([0-9]{2})" + SEP +
    r"([0-9])"
    r"(?![0-9A-Za-z])"
)

CONTEXT_WORDS = (
    # de
    "sozialversicherungsnummer", "rentenversicherungsnummer",
    "versicherungsnummer", "sozialversicherungs-nr", "sv-nummer", "sv-nr",
    "svnr", "sv-ausweis", "rv-nummer", "rvnr", "vsnr", "vers.-nr",
    # fr
    "numéro de sécurité sociale", "numéro d'assurance sociale",
    "numéro d'assurance pension", "n° de sécurité sociale",
    "sécurité sociale allemande",
    # it
    "numero di previdenza sociale", "numero di sicurezza sociale",
    "numero di assicurazione sociale", "numero previdenziale",
    "previdenza sociale tedesca",
    # en
    "social security number", "social insurance number",
    "pension insurance number", "national insurance number (germany)",
)
CONTEXT_WINDOW = 60  # code points before the candidate in the analysis view


def check_digit(area: str, date6: str, letter: str, serial: str) -> int:
    """VKVV section 2 (6): letter -> two-digit alphabet position, weights,
    digit sums of the products, sum modulo 10."""
    pos = ord(letter.upper()) - ord("A") + 1
    digits = f"{area}{date6}{pos:02d}{serial}"
    assert len(digits) == 12 and digits.isdigit()
    total = 0
    for d, w in zip(digits, WEIGHTS):
        p = int(d) * w
        total += p // 10 + p % 10
    return total % 10


def date_status(date6: str) -> str:
    """'strict' = real calendar date, 'relaxed' = month 01-12 but day not a
    calendar day (e.g. day > 31, see design doc R6), 'invalid' otherwise."""
    dd, mm, yy = int(date6[0:2]), int(date6[2:4]), int(date6[4:6])
    if not 1 <= mm <= 12:
        return "invalid"
    days = [31, 29 if yy % 4 == 0 else 28, 31, 30, 31, 30,
            31, 31, 30, 31, 30, 31][mm - 1]
    if 1 <= dd <= days:
        return "strict"
    return "relaxed"


def analysis_view(text: str) -> tuple[str, list[int]]:
    """Return (view, index_map) where index_map[i] is the original index of
    view[i]. Zero-width code points are dropped, every other code point is
    NFKC-normalised on its own (full-width digits/letters -> ASCII)."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        if ord(ch) in ZERO_WIDTH:
            continue
        norm = unicodedata.normalize("NFKC", ch)
        for c in norm:
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def has_context(view: str, start: int) -> bool:
    window = view[max(0, start - CONTEXT_WINDOW):start].casefold()
    window = window.replace("’", "'")
    return any(w in window for w in CONTEXT_WORDS)


def classify(area: str, date6: str, letter: str, serial: str, check: str,
             context: bool) -> str | None:
    ok_check = check_digit(area, date6, letter, serial) == int(check)
    ok_area = int(area) in VALID_AREAS
    ds = date_status(date6)
    if ok_check and ok_area and ds == "strict":           # R7
        return TYPE_VALID
    if ok_check and ok_area and ds == "relaxed":          # R8
        return TYPE_VALID if context else TYPE_SUSPECT
    return TYPE_SUSPECT if context else None              # R9


def detect(text: str) -> list[dict]:
    view, idx = analysis_view(text)
    hits = []
    for m in PATTERN.finditer(view):
        area, date6, letter, serial, check = m.groups()
        t = classify(area, date6, letter, serial, check,
                     has_context(view, m.start()))
        if t is None:
            continue
        start = idx[m.start()]
        end = idx[m.end() - 1] + 1
        hits.append({"type": t, "start": start, "end": end})
    return hits


def self_tests() -> list[str]:
    errors = []
    # Worked example of the design document, section 4.
    if check_digit("12", "150385", "K", "52") != 4:
        errors.append("worked example 12 150385 K 52 -> 4 failed")
    # Every check digit 0-9 reachable and exactly one is valid.
    valid = [c for c in range(10)
             if check_digit("65", "010190", "B", "07") == c]
    if len(valid) != 1:
        errors.append("check digit not unique")
    if date_status("290284") != "strict" or date_status("290285") != "relaxed":
        errors.append("leap year rule failed")
    if date_status("451290") != "relaxed" or date_status("011390") != "invalid":
        errors.append("date status rule failed")
    if len(VALID_AREAS) != 23 + 23 + 6 + 1:
        errors.append("area table size changed")
    # Linear behaviour smoke test: long adversarial input must stay fast.
    import time
    adv = ("1" * 11 + " ") * 20000 + "65 010190 B 07"
    t0 = time.perf_counter()
    detect(adv)
    if time.perf_counter() - t0 > 5.0:
        errors.append("adversarial input too slow")
    return errors


def main() -> int:
    default = (Path(__file__).resolve().parents[4] / "tests" / "fixtures" /
               "recognizers" / "eu" / "de-rentenversicherungsnummer.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures = self_tests()
    count = 0
    ids = set()
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            if not line.strip():
                continue
            v = json.loads(line)
            count += 1
            for key in ("id", "expect", "tags", "note"):
                if key not in v:
                    failures.append(f"line {line_no}: missing {key}")
            if v["id"] in ids:
                failures.append(f"duplicate id {v['id']}")
            ids.add(v["id"])
            text = v["text"] if "text" in v else "".join(v["text_parts"])
            got = detect(text)
            want = [{"type": e["type"], "start": e["start"], "end": e["end"]}
                    for e in v["expect"]]
            if got != want:
                failures.append(f"{v['id']}: expected {want}, got {got}")
    for f in failures:
        print("FAIL", f)
    print(f"vectors={count} failures={len(failures)}")
    return 0 if not failures and count >= 25 else 1


if __name__ == "__main__":
    sys.exit(main())
