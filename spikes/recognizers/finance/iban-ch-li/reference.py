#!/usr/bin/env python3
"""Reference checker for the CH/LI IBAN recognizer draft (spike, not product code).

Standard library only. Reads the JSON Lines vector file, runs the reference
recognizer on every vector and compares type, start and end (Unicode code
points, half-open) with the expectations. Exit code 0 on success, 1 otherwise.

Usage: python3 reference.py [path/to/iban-ch-li.jsonl]
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ENTITY_TYPE = "IBAN"  # assumption, see design document
CONF_VALID = 0.95
CONF_HEURISTIC_CHECKSUM = 0.60
CONF_HEURISTIC_LENGTH = 0.45

# Invisible characters removed from the analysis view (zero width, soft hyphen,
# word joiner, BOM, Mongolian vowel separator, bidi controls).
INVISIBLE = set(
    "­᠎​‌‍‎‏⁠﻿"
    "‪‫‬‭‮⁦⁧⁨⁩"
)

# One optional separator between two significant characters. NFKC already maps
# U+00A0 and U+202F to U+0020; they are listed for clarity.
SEP = r"(?:\r\n|[ \t\n  ./\-])"
START = r"(?:(?<![A-Z0-9])|(?<=IBAN))"
# R1: exact structure, 2 check digits, 5-digit IID, 12 alphanumeric chars.
R1 = re.compile(
    START
    + r"(?P<cc>CH|LI)"
    + SEP + r"?(?P<pp>[0-9]" + SEP + r"?[0-9])"
    + r"(?P<iid>(?:" + SEP + r"?[0-9]){5})"
    + r"(?P<acc>(?:" + SEP + r"?[A-Z0-9]){12})"
    + r"(?![A-Z0-9])"
)
# R1G: same structure without the left boundary; accepted only with a valid
# checksum (catches values glued to a preceding letter, e.g. "XCH56...").
R1G = re.compile(R1.pattern[len(START):])
# R2: numeric candidate with wrong length (15..19 BBAN digits, not 17).
R2 = re.compile(
    START
    + r"(?P<cc>CH|LI)"
    + SEP + r"?(?P<pp>[0-9]" + SEP + r"?[0-9])"
    + r"(?P<bban>(?:" + SEP + r"?[0-9]){15,19})"
    + r"(?![A-Z0-9])"
)
SEP_CHARS = set(" \t\n\r  ./-")


def analysis_view(text: str) -> tuple[str, list[int]]:
    """NFKC per code point, invisible chars removed, upper case, with offset map."""
    out: list[str] = []
    origin: list[int] = []
    for i, ch in enumerate(text):
        if ch in INVISIBLE:
            continue
        for n in unicodedata.normalize("NFKC", ch).upper():
            out.append(n)
            origin.append(i)
    return "".join(out), origin


def compact(s: str) -> str:
    return "".join(c for c in s if c not in SEP_CHARS)


def mod97(iban: str) -> int:
    """ISO 7064 MOD 97-10 over the rearranged IBAN (letters A=10 .. Z=35)."""
    rearranged = iban[4:] + iban[:4]
    rem = 0
    for c in rearranged:
        for d in str(int(c, 36)):
            rem = (rem * 10 + int(d)) % 97
    return rem


def regular_grouping(raw: str) -> bool:
    """True for compact form or paper format (separator after every 4 chars)."""
    pos = 0
    for c in raw:
        if c in SEP_CHARS:
            if pos % 4 != 0 or pos == 0:
                return False
        else:
            pos += 1
    return True


def detect(text: str) -> list[dict]:
    view, origin = analysis_view(text)
    findings: list[dict] = []
    for m in R1.finditer(view):
        iban = compact(m.group(0))
        acc = compact(m.group("acc"))
        if mod97(iban) == 1:
            kind, conf = "valid", CONF_VALID
        elif acc.isdigit() or regular_grouping(m.group(0)):
            kind, conf = "heuristic-checksum", CONF_HEURISTIC_CHECKSUM
        else:
            continue  # prose-like alphanumeric tail with irregular gaps
        findings.append({"type": ENTITY_TYPE, "start": origin[m.start()],
                         "end": origin[m.end() - 1] + 1, "kind": kind,
                         "confidence": conf, "_vs": m.start(), "_ve": m.end()})
    for m in R1G.finditer(view):
        if any(f["_vs"] < m.end() and m.start() < f["_ve"] for f in findings):
            continue
        if mod97(compact(m.group(0))) != 1:
            continue
        findings.append({"type": ENTITY_TYPE, "start": origin[m.start()],
                         "end": origin[m.end() - 1] + 1, "kind": "valid",
                         "confidence": CONF_VALID, "_vs": m.start(), "_ve": m.end()})
    for m in R2.finditer(view):
        if any(f["_vs"] < m.end() and m.start() < f["_ve"] for f in findings):
            continue
        if len(compact(m.group("bban"))) == 17:
            continue  # handled by R1
        findings.append({"type": ENTITY_TYPE, "start": origin[m.start()],
                         "end": origin[m.end() - 1] + 1, "kind": "heuristic-length",
                         "confidence": CONF_HEURISTIC_LENGTH,
                         "_vs": m.start(), "_ve": m.end()})
    findings.sort(key=lambda f: f["start"])
    for f in findings:
        del f["_vs"], f["_ve"]
    return findings


def independent_check(text: str, exp: dict, kind: str) -> str | None:
    """Recompute the expected span from scratch: shape and MOD-97 result."""
    piece = text[exp["start"]:exp["end"]]
    norm = compact("".join(unicodedata.normalize("NFKC", c).upper()
                           for c in piece if c not in INVISIBLE))
    if norm.startswith("IBAN"):
        return "span must not include the keyword"
    if norm[:2] not in ("CH", "LI"):
        return f"span does not start with CH/LI: {norm[:4]!r}"
    if kind == "valid" and (len(norm) != 21 or mod97(norm) != 1):
        return "expected valid IBAN but MOD-97 != 1 or length != 21"
    if kind == "heuristic-checksum" and (len(norm) != 21 or mod97(norm) == 1):
        return "expected checksum failure but MOD-97 == 1"
    if kind == "heuristic-length" and len(norm) == 21:
        return "expected wrong length"
    return None


def main() -> int:
    default = Path(__file__).resolve().parents[4] / "tests/fixtures/recognizers/finance/iban-ch-li.jsonl"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures = 0
    counts = {"vectors": 0, "expected_spans": 0}
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        v = json.loads(line)
        counts["vectors"] += 1
        text = v["text"] if "text" in v else "".join(v["text_parts"])
        t0 = time.perf_counter()
        got = detect(text)
        elapsed = time.perf_counter() - t0
        exp = sorted(v["expect"], key=lambda e: e["start"])
        counts["expected_spans"] += len(exp)
        errors: list[str] = []
        if [(g["type"], g["start"], g["end"]) for g in got] != [(e["type"], e["start"], e["end"]) for e in exp]:
            errors.append(f"spans differ: got {[(g['start'], g['end'], g['kind']) for g in got]}")
        kinds = {t.split(":", 1)[1] for t in v["tags"] if t.startswith("kind:")}
        if {g["kind"] for g in got} != kinds:
            errors.append(f"kinds differ: got {sorted({g['kind'] for g in got})}, want {sorted(kinds)}")
        single_kind = next(iter(kinds)) if len(kinds) == 1 else "valid"
        for e in exp:
            err = independent_check(text, e, single_kind)
            if err:
                errors.append(err)
        if "long" in v["tags"] and elapsed > 1.0:
            errors.append(f"runtime {elapsed:.3f}s exceeds 1.0s")
        if errors:
            failures += 1
            print(f"FAIL {v['id']} (line {lineno}): " + "; ".join(errors))
        elif "long" in v["tags"]:
            print(f"ok   {v['id']} len={len(text)} runtime={elapsed * 1000:.1f}ms")
    print(f"{counts['vectors']} vectors, {counts['expected_spans']} expected spans, {failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
