#!/usr/bin/env python3
"""Reference checker: Swiss enterprise identification number (UID, CHE prefix).

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements the rules of
docs/design/recognizers/ch/uid-nummer.md:

  * analysis view: per code point NFKC, invisible code points removed,
    any Unicode decimal digit mapped to ASCII, offset map view -> original
  * rule P (prefix): CHE + 9 digits, check digit modulo 11 with weights
    5 4 3 2 7 6 5 4; valid -> CH_UID, invalid or remainder 10 -> CH_UID_INVALID
  * rule K (context): context word + 9 digits without prefix, only with a
    valid check digit -> CH_UID
  * linear-time patterns: bounded repetitions, disjoint separator/digit classes

It reads the JSONL vector file relative to its own location, checks every
expectation including offsets, runs self-tests and an adversarial timing
test, and exits with 0 only if everything passes.

Usage:
    python3 reference.py [path/to/vectors.jsonl]
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

WEIGHTS = (5, 4, 3, 2, 7, 6, 5, 4)

# Code points removed from the analysis view (zero-width and invisible format
# characters). Aligned with docs/design/recognizers/evasion (class "remove").
REMOVE = {0x00AD, 0x034F, 0x180E, 0x200B, 0x200C, 0x200D, 0x2060, 0x2061,
          0x2062, 0x2063, 0x2064, 0xFEFF}

# Separators allowed between prefix and digits and between digits (after NFKC).
# NFKC already maps NBSP, NNBSP, figure space and fullwidth punctuation.
SEP = r"[ \t\r\n.\-'/‐-―−’]"
DIGITS = r"([0-9](?:" + SEP + r"{0,3}[0-9]){8})"
TAIL = r"(?![0-9])(?![.\-/][0-9])"

PREFIX_RE = re.compile(r"(?<!\w)([Cc][Hh][Ee])" + SEP + r"{0,3}" + DIGITS + TAIL)

CONTEXT_WORDS = (
    r"UID|IDE|IDI"
    r"|[Uu]nternehmens-?[Ii]dentifikationsnummer"
    r"|identification des entreprises"
    r"|identificazione delle imprese"
    r"|[Ee]nterprise [Ii]dentification [Nn]umber"
    r"|[Bb]usiness [Ii]dentification [Nn]umber"
)
CONTEXT_RE = re.compile(
    r"(?<!\w)(?:" + CONTEXT_WORDS + r")(?!\w)[^0-9\n]{0,16}(?<![0-9A-Za-z])"
    + DIGITS + TAIL
)


def check_digit(first8: str) -> int | None:
    """Return the UID check digit for 8 digits, or None if it would be 10."""
    total = sum(w * int(d) for w, d in zip(WEIGHTS, first8))
    rest = total % 11
    if rest == 0:
        return 0
    value = 11 - rest
    return None if value == 10 else value


def uid_valid(nine: str) -> bool:
    if len(nine) != 9 or not nine.isdigit():
        return False
    expected = check_digit(nine[:8])
    return expected is not None and expected == int(nine[8])


def build_view(text: str) -> tuple[str, list[int]]:
    """Analysis view and map from view index to original code point index."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        if ord(ch) in REMOVE:
            continue
        for c in unicodedata.normalize("NFKC", ch):
            if not ("0" <= c <= "9") and unicodedata.category(c) == "Nd":
                c = str(unicodedata.decimal(c))
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def to_original(idx: list[int], start: int, end: int) -> tuple[int, int]:
    if not (0 <= start < end <= len(idx)):
        raise ValueError("offset mapping error")  # fail closed in product
    return idx[start], idx[end - 1] + 1


def recognize(text: str) -> list[dict]:
    view, idx = build_view(text)
    hits: list[tuple[str, int, int]] = []
    for m in PREFIX_RE.finditer(view):
        digits = re.sub(r"[^0-9]", "", m.group(2))
        typ = "CH_UID" if uid_valid(digits) else "CH_UID_INVALID"
        hits.append((typ, m.start(1), m.end(2)))
    for m in CONTEXT_RE.finditer(view):
        s, e = m.start(1), m.end(1)
        if any(not (e <= hs or s >= he) for _, hs, he in hits):
            continue
        if uid_valid(re.sub(r"[^0-9]", "", m.group(1))):
            hits.append(("CH_UID", s, e))
    result = []
    for typ, s, e in sorted(hits, key=lambda h: (h[1], h[2])):
        os_, oe = to_original(idx, s, e)
        result.append({"type": typ, "start": os_, "end": oe})
    return result


def self_tests() -> list[str]:
    errors: list[str] = []
    # Worked examples from the design document (section 4).
    cases = {"12345678": 8, "50607080": 0, "77777777": 1, "44444444": None,
             "12345672": None}
    for first8, want in cases.items():
        got = check_digit(first8)
        if got != want:
            errors.append(f"check_digit({first8}) = {got}, want {want}")
    if uid_valid("123456789"):
        errors.append("CHE-123.456.789 must be invalid (check digit 8)")
    # Every 8-digit body has exactly one valid check digit or none (rest 10).
    for body in ("00000000", "31313131", "45645645", "98765432"):
        n = sum(uid_valid(body + str(d)) for d in range(10))
        if n not in (0, 1):
            errors.append(f"body {body}: {n} valid check digits")
    return errors


def adversarial(limit_s: float = 2.0) -> list[str]:
    errors: list[str] = []
    texts = {
        "che-dash": "CHE-" * 30_000,
        "che-digits8": "CHE 1 2 3 4 5 6 7 8 " * 6_000,
        "context-pad": ("UID" + "-" * 16) * 6_000,
        "context-digits8": "UID: 12.345.678 " * 7_000,
        "dots-digits": "1." * 60_000,
        "sep-runs": ("CHE" + ".-'" * 40 + "1") * 1_000,
        "zw-mix": ("C​H​E " + "1​" * 8) * 6_000,
    }
    total = 0.0
    for name, t in texts.items():
        if len(t) < 100_000:
            errors.append(f"adversarial text {name} too short: {len(t)}")
        t0 = time.perf_counter()
        recognize(t)
        dt = time.perf_counter() - t0
        total = max(total, dt)
        print(f"  adversarial {name:16s} len={len(t):7d} time={dt:.3f}s")
        if dt >= limit_s:
            errors.append(f"adversarial {name} took {dt:.3f}s (limit {limit_s}s)")
    return errors


def main() -> int:
    default = (Path(__file__).resolve().parents[4] / "tests" / "fixtures"
               / "recognizers" / "ch" / "uid-nummer.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures: list[str] = []
    count = 0
    seen: set[str] = set()
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            if not line.strip():
                continue
            vec = json.loads(line)
            count += 1
            vid = vec["id"]
            if vid in seen:
                failures.append(f"{vid}: duplicate id")
            seen.add(vid)
            for key in ("expect", "tags", "note"):
                if key not in vec:
                    failures.append(f"{vid}: missing field {key}")
            text = vec["text"] if "text" in vec else "".join(vec["text_parts"])
            want = sorted((e["type"], e["start"], e["end"]) for e in vec["expect"])
            got = sorted((h["type"], h["start"], h["end"]) for h in recognize(text))
            if want != got:
                failures.append(f"{vid} (line {line_no}): want {want}, got {got}")
    print(f"vectors: {count}, failures: {len(failures)}")
    failures += self_tests()
    failures += adversarial()
    for f in failures:
        print("FAIL", f)
    if failures:
        return 1
    print("OK: all vectors, self-tests and adversarial timing passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
