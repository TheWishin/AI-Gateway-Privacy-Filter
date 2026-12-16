#!/usr/bin/env python3
"""Reference checker: French social security number (NIR) with key 97.

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements the rules R1-R12 of
docs/design/recognizers/eu/fr-nir.md:

  * analysis view: zero-width characters removed, NFKC per code point,
    dash variants mapped to '-', offset map back to the original text
  * linear pattern (fixed-width groups 1-2-2-2-3-3 + optional 2-digit key,
    optional single separator per gap, no nested quantifiers)
  * key = 97 - (N mod 97), Corsica 2A -> 19, 2B -> 18 before the division
  * structural plausibility (sex digit, month, department, commune, order)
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
import time
import unicodedata
from pathlib import Path

TYPE_VALID = "FR_NIR"
TYPE_SUSPECT = "FR_NIR_SUSPECT"

SEX_DIGITS = set("123478")
# Month field: 01-12 real month, 13 unknown month (UNVERIFIZIERT),
# 20-30 and 50-99 fictitious, 31-42 pseudo-fictitious.
VALID_MONTHS = set(range(1, 14)) | set(range(20, 43)) | set(range(50, 100))

# Removed from the analysis view (subset of the evasion work package table).
ZERO_WIDTH = {0x00AD, 0x034F, 0x180E, 0x200B, 0x200C, 0x200D, 0x2060,
              0x2061, 0x2062, 0x2063, 0x2064, 0xFEFF}
DASHES = {0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212}

S = r"[ .\-/]?"  # at most one separator per gap (after NFKC: NBSP -> space)
PATTERN = re.compile(
    r"(?<![0-9])"                # R1: no digit before (letters allowed)
    r"([1-9])" + S +             # 1 sex digit (structure checked later)
    r"([0-9]{2})" + S +          # 2 year
    r"([0-9]{2})" + S +          # 3 month
    r"([0-9]{2}|2[ABab])" + S +  # 4 department (2A/2B Corsica)
    r"([0-9]{3})" + S +          # 5 commune / country
    r"([0-9]{3})"                # 6 order number
    r"(?:"
    r"(?:" + S + r"([0-9]{2})(?![0-9A-Za-z]))"   # 7 key -> 15 chars
    r"|(?![0-9A-Za-z])(?![ .\-/][0-9])"          # or keyless (13)
    r")"
)

CONTEXT_WORDS = (
    # fr (accent-folded, casefolded)
    "numero de securite sociale", "n° de securite sociale",
    "no de securite sociale", "numero de secu", "numero secu",
    "securite sociale", "n° ss", "n° secu", "numero d'inscription au repertoire",
    "carte vitale", "numero insee", "n° insee", "matricule secu",
    "numero d'immatriculation",
    # de
    "sozialversicherungsnummer", "versicherungsnummer", "sv-nummer",
    "sv-nr", "franzosische sozialversicherung", "nir-nummer",
    # it
    "numero di sicurezza sociale", "numero di previdenza sociale",
    "previdenza sociale francese", "codice nir",
    # en
    "social security number", "french social security", "insee number",
)
# Short tokens matched as whole words only ("ssn" would otherwise match
# inside "Anschlussnummer").
CONTEXT_TOKENS = re.compile(r"(?<![a-z0-9])(nir|nss|secu|ssn)(?![a-z0-9])")
CONTEXT_WINDOW = 60  # code points before the candidate in the analysis view


def numeric_value(nir13: str) -> int:
    """Value N of the first 13 characters; 2A -> 19, 2B -> 18 at the
    department position (characters 6-7, index 5-6) only."""
    dept = nir13[5:7].upper()
    if dept == "2A":
        nir13 = nir13[:5] + "19" + nir13[7:]
    elif dept == "2B":
        nir13 = nir13[:5] + "18" + nir13[7:]
    assert len(nir13) == 13 and nir13.isdigit(), nir13
    return int(nir13)


def key97(nir13: str) -> int:
    """Control key: 97 - (N mod 97), always in 1..97."""
    return 97 - numeric_value(nir13) % 97


def plausible(nir13: str) -> bool:
    sex, month, dept = nir13[0], int(nir13[3:5]), nir13[5:7].upper()
    commune, order = nir13[7:10], nir13[10:13]
    if sex not in SEX_DIGITS:
        return False
    if month not in VALID_MONTHS:
        return False
    if dept == "00":
        return False
    if commune == "000" or order == "000":
        return False
    return True


def analysis_view(text: str) -> tuple[str, list[int]]:
    """Return (view, index_map); index_map[i] is the original index of
    view[i]. Zero-width code points are dropped, dash variants become '-',
    every other code point is NFKC-normalised on its own."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        cp = ord(ch)
        if cp in ZERO_WIDTH:
            continue
        norm = "-" if cp in DASHES else unicodedata.normalize("NFKC", ch)
        for c in norm:
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.casefold().replace("’", "'"))
    return "".join(c for c in s if not unicodedata.combining(c))


def has_context(view: str, start: int) -> bool:
    window = fold(view[max(0, start - CONTEXT_WINDOW):start])
    return (any(w in window for w in CONTEXT_WORDS)
            or CONTEXT_TOKENS.search(window) is not None)


def classify(nir13: str, key: str | None, context: bool) -> str | None:
    ok_struct = plausible(nir13)
    if key is None:                                           # R9
        return TYPE_SUSPECT if (ok_struct and context) else None
    ok_key = 1 <= int(key) <= 97 and key97(nir13) == int(key)
    if ok_key and ok_struct:                                  # R7
        return TYPE_VALID
    return TYPE_SUSPECT if context else None                  # R8


def detect(text: str) -> list[dict]:
    view, idx = analysis_view(text)
    hits = []
    for m in PATTERN.finditer(view):
        nir13 = "".join(m.group(i) for i in range(1, 7))
        t = classify(nir13, m.group(7), has_context(view, m.start()))
        if t is None:
            continue
        hits.append({"type": t, "start": idx[m.start()],
                     "end": idx[m.end() - 1] + 1})
    return hits


def self_tests() -> list[str]:
    errors = []
    # Worked examples of the design document, section 4.
    if numeric_value("1850578006084") % 97 != 6 or key97("1850578006084") != 91:
        errors.append("worked example 1 85 05 78 006 084 -> 91 failed")
    if numeric_value("292112A123045") != 2921119123045 or \
            key97("292112A123045") != 50:
        errors.append("worked example 2A -> 50 failed")
    if numeric_value("170032B045210") != 1700318045210 or \
            key97("170032B045210") != 51:
        errors.append("worked example 2B -> 51 failed")
    # Key never 0 and exactly one valid key per body.
    if any(key97(f"18505780060{n:02d}") == 0 for n in range(100)):
        errors.append("key 0 reachable")
    # 2A/2B substitution only at the department position.
    if numeric_value("185052A123123") != 1850519123123:
        errors.append("2A substitution position wrong")
    # Linear behaviour smoke test: long adversarial input must stay fast.
    adv = ("1 85 05 78 006 08 " * 20000) + "1 85 05 78 006 084 91"
    t0 = time.perf_counter()
    detect(adv)
    if time.perf_counter() - t0 > 5.0:
        errors.append("adversarial input too slow")
    return errors


def main() -> int:
    default = (Path(__file__).resolve().parents[4] / "tests" / "fixtures" /
               "recognizers" / "eu" / "fr-nir.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures = self_tests()
    count = 0
    ids: set[str] = set()
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            if not line.strip():
                continue
            v = json.loads(line)
            count += 1
            missing = [k for k in ("id", "expect", "tags", "note") if k not in v]
            if missing or ("text" not in v and "text_parts" not in v):
                failures.append(f"line {line_no}: missing {missing or 'text'}")
                continue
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
