#!/usr/bin/env python3
"""Reference checker for the Swiss VAT number recognizer CH_MWST (spike, not product code).

The Swiss VAT number is the company identification number (UID, "CHE" plus
nine digits, the last one a modulo-11 check digit) with the suffix MWST, TVA
or IVA (English "VAT" is seen in practice). This module is self-contained: it
implements the UID check digit itself and does not import other recognizers.

Standard library only. Reads the JSON Lines vector file located relative to
this script, runs the reference recognizer and compares type, start and end
(half-open Unicode code point offsets into the ORIGINAL text). Vectors tagged
"checksum:<state>" are also compared with the checksum state the recognizer
reports. A linear-runtime self-check runs on adversarial input of at least
100'000 code points.

Usage:
    python3 reference.py [path/to/mwst-nummer.jsonl]

Exit code 0 if every vector and every self-check passes, 1 otherwise.
Output never contains vector text, only ids, offsets and states.

Design: docs/design/recognizers/ch/mwst-nummer.md
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ENTITY_TYPE = "CH_MWST"  # assumption: name not literal in the specification
DATA_CLASS = "CH_ID"     # Master v0.2 §03, default action BLOCK

DEFAULT_VECTORS = (Path(__file__).resolve().parents[4]
                   / "tests" / "fixtures" / "recognizers" / "ch" / "mwst-nummer.jsonl")

# --- check digit (eCH-0097 V5.1, 2.4.2) ---------------------------------------
WEIGHTS = (5, 4, 3, 2, 7, 6, 5, 4)


def uid_check_digit(first8: str) -> int | None:
    """Return the modulo-11 check digit for 8 digits, or None if it would be 10."""
    total = sum(int(d) * w for d, w in zip(first8, WEIGHTS, strict=True))
    raw = 11 - total % 11
    if raw == 11:
        return 0
    if raw == 10:
        return None  # number is never issued
    return raw


def checksum_state(digits9: str) -> str:
    expected = uid_check_digit(digits9[:8])
    if expected is None:
        return "impossible"
    return "valid" if expected == int(digits9[8]) else "invalid"


# --- analysis view ------------------------------------------------------------
ZERO_WIDTH = {"​", "‌", "‍", "⁠", "﻿", "­"}
DASHES = {"‐", "‑", "‒", "–", "—", "−"}
APOSTROPHES = {"’", "ʼ"}
LINE_BREAKS = {"\v", "\f", "\x85", "\u2028", "\u2029"}


def build_view(text: str) -> tuple[str, list[int]]:
    """Return (view, index_map); index_map[i] is the original offset of view[i].

    Per code point: zero-width characters and every other format character
    (category Cf, e.g. bidi marks, invisible operators) and non-spacing marks
    (category Mn, e.g. combining overlays, variation selectors) are dropped;
    dash variants become "-", typographic apostrophes become "'", Unicode line
    and paragraph separators become "\\n", everything else is NFKC-normalised
    (full-width forms, no-break spaces). The original text is never modified.
    """
    out: list[str] = []
    idx: list[int] = []
    for pos, ch in enumerate(text):
        if ch in ZERO_WIDTH or unicodedata.category(ch) in ("Cf", "Mn"):
            continue
        if ch in LINE_BREAKS:
            rep = "\n"
        elif ch in DASHES:
            rep = "-"
        elif ch in APOSTROPHES:
            rep = "'"
        else:
            rep = unicodedata.normalize("NFKC", ch)
        for r in rep:
            out.append(r)
            idx.append(pos)
    return "".join(out), idx


# --- patterns (bounded quantifiers only, no nested quantifiers) ---------------
SEP = r"[ .\-'\t\r\n]{0,3}"
SUFFIX = r"(?:MWST|TVA|IVA|VAT)"
# R1: UID core with prefix CHE
CORE_CHE = re.compile(
    r"(?<![0-9A-Za-z])CHE[ \-\t\r\n]{0,3}([0-9]{3})" + SEP + r"([0-9]{3})" + SEP
    + r"([0-9]{3})(?![0-9])", re.IGNORECASE)
# R2: core without prefix, groups separated by one consistent character:
# dot (ESTV spelling "123.456.789"), space or apostrophe. No digit group may
# directly precede or follow (no partial spans of longer digit sequences).
CORE_PLAIN = re.compile(
    r"(?<![0-9A-Za-z.,'])(?<![0-9][.,' \-])([0-9]{3})([. '])([0-9]{3})\2([0-9]{3})"
    r"(?![0-9]|[.,' \-][0-9])")
SUFFIX_AFTER = re.compile(r"[ \-\t\r\n]{0,3}" + SUFFIX + r"(?![A-Za-z])", re.IGNORECASE)
SUFFIX_BEFORE = re.compile(r"(?<![A-Za-z])" + SUFFIX + r"[ \-\t\r\n]{0,3}$", re.IGNORECASE)
LABEL = re.compile(r"(?<![A-Za-z])(?:MWST|Mehrwertsteuer|TVA|IVA|VAT)", re.IGNORECASE)
CURRENCY_BEFORE = re.compile(r"(?:CHF|EUR|USD|Fr\.|€|\$)\s{0,2}$", re.IGNORECASE)
CURRENCY_AFTER = re.compile(r"\s{0,2}(?:CHF|EUR|USD|Fr\.|€|\$)", re.IGNORECASE)
# R4: legacy six-digit number, only directly after an explicit number label
LEGACY = re.compile(
    r"(?<![A-Za-z])(?:(?:MWST|TVA|IVA|VAT)[ \-]{0,2}(?:Nr|Nummer|No|N°|number|numéro|numero)\.?"
    r"|(?:N°|No\.|Nr\.|numéro|numero|number)[ ]{0,2}(?:MWST|TVA|IVA|VAT))"
    r"[ :\t]{0,3}([0-9]{3})[ .]?([0-9]{3})(?![0-9]|[.,' \-][0-9]|[ ]?%)", re.IGNORECASE)

LABEL_WINDOW = 40   # view code points inspected before a core for a context word
BEFORE_WINDOW = 8   # view code points inspected for a prefixed suffix


def recognize(text: str) -> list[dict]:
    """Return CH_MWST spans as dicts with type, start, end, checksum, rule."""
    view, idx = build_view(text)
    found: list[tuple[int, int, str, str]] = []  # view start, view end, checksum, rule
    taken: list[tuple[int, int]] = []

    def emit(vs: int, ve: int, state: str, rule: str) -> None:
        found.append((vs, ve, state, rule))
        taken.append((vs, ve))

    def overlaps(vs: int, ve: int) -> bool:
        return any(vs < e and s < ve for s, e in taken)

    def extend(m: re.Match) -> tuple[int, int, bool, bool]:
        vs, ve = m.start(), m.end()
        after = SUFFIX_AFTER.match(view, ve)
        # search(view, pos, endpos): lookbehinds still see text before pos,
        # "$" anchors at endpos, so word boundaries at the window edge hold.
        before = SUFFIX_BEFORE.search(view, max(0, vs - BEFORE_WINDOW), vs)
        if after:
            ve = after.end()
        if before:
            vs = before.start()
        return vs, ve, bool(after or before), bool(LABEL.search(view, max(0, vs - LABEL_WINDOW), vs))

    for m in CORE_CHE.finditer(view):  # R1
        state = checksum_state("".join(m.groups()))
        vs, ve, has_suffix, has_label = extend(m)
        if has_suffix:
            emit(vs, ve, state, "R1-suffix")
        elif has_label:
            emit(m.start(), m.end(), state, "R1-label")
        # no suffix, no label: plain UID, left to the UID recognizer

    for m in CORE_PLAIN.finditer(view):  # R2, valid check digit required
        if overlaps(m.start(), m.end()):
            continue
        if checksum_state(m.group(1) + m.group(3) + m.group(4)) != "valid":
            continue
        if (CURRENCY_BEFORE.search(view, max(0, m.start() - 6), m.start())
                or CURRENCY_AFTER.match(view, m.end())):
            continue
        after = SUFFIX_AFTER.match(view, m.end())
        if after:
            emit(m.start(), after.end(), "valid", "R2-suffix")
        elif LABEL.search(view, max(0, m.start() - LABEL_WINDOW), m.start()):
            emit(m.start(), m.end(), "valid", "R2-label")

    for m in LEGACY.finditer(view):  # R4, heuristic
        vs, ve = m.start(1), m.end(2)
        if not overlaps(vs, ve):
            emit(vs, ve, "legacy", "R4-legacy")

    result = []
    for vs, ve, state, rule in sorted(found):
        result.append({"type": ENTITY_TYPE, "start": idx[vs], "end": idx[ve - 1] + 1,
                       "checksum": state, "rule": rule})
    return result


# --- self-checks --------------------------------------------------------------
def self_check_digits() -> list[str]:
    errors = []
    cases = {"10932255": 1,   # worked example in eCH-0097 V5.1, 2.4.2
             "12345678": 8, "11001100": 0, "45645645": None}
    for first8, want in cases.items():
        got = uid_check_digit(first8)
        if got != want:
            errors.append(f"check digit {first8}: got {got}, want {want}")
    return errors


def self_check_runtime() -> list[str]:
    chunks = ["CHE-123.456.7 ", "MWST ", "CHE 1 2 3 ", "123.456.78 ", "N° TVA 12 ",
              "123 456 78 ", "\u200e\u0336" * 5, "MWST-Nr. 123 45",
              "​" * 7, "C" * 13, "9" * 17, "-.-'' "]
    adversarial = "".join(chunks) * 1
    while len(adversarial) < 100_000:
        adversarial += "".join(chunks)
    t0 = time.perf_counter()
    recognize(adversarial)
    t1 = time.perf_counter()
    worst = "CHE" + " " * 3 + "1" * 100_000
    recognize(worst)
    t2 = time.perf_counter()
    print(f"runtime: mixed {len(adversarial)} cp in {t1 - t0:.3f} s; "
          f"digit run {len(worst)} cp in {t2 - t1:.3f} s")
    errors = []
    if t1 - t0 >= 2.0 or t2 - t1 >= 2.0:
        errors.append("runtime limit of 2 s exceeded")
    return errors


def load_vectors(path: Path) -> list[dict]:
    vectors = []
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            for key in ("id", "expect", "tags", "note"):
                if key not in obj:
                    raise ValueError(f"line {line_no}: missing {key}")
            if "text" not in obj and "text_parts" not in obj:
                raise ValueError(f"line {line_no}: missing text")
            vectors.append(obj)
    return vectors


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_VECTORS
    vectors = load_vectors(path)
    failures = self_check_digits()
    passed = 0
    for vec in vectors:
        text = vec["text"] if "text" in vec else "".join(vec["text_parts"])
        got = recognize(text)
        want = sorted((e["type"], e["start"], e["end"]) for e in vec["expect"])
        have = sorted((g["type"], g["start"], g["end"]) for g in got)
        ok = want == have
        states = [t.split(":", 1)[1] for t in vec["tags"] if t.startswith("checksum:")]
        if ok and states and any(g["checksum"] != states[0] for g in got):
            ok = False
        for e in vec["expect"]:
            if not (0 <= e["start"] < e["end"] <= len(text)):
                ok = False
        if ok:
            passed += 1
        else:
            failures.append(f"{vec['id']}: want {want} {states}, got "
                            f"{[(g['start'], g['end'], g['checksum'], g['rule']) for g in got]}")
    failures += self_check_runtime()
    print(f"vectors: {passed}/{len(vectors)} passed")
    for f in failures:
        print("FAIL", f)
    print("RESULT:", "OK" if not failures else "FAILED")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
