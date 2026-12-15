#!/usr/bin/env python3
"""Reference checker for the IBAN recognizer draft DE/AT/FR/IT plus generic
fallback for other countries (spike, not product code).

Standard library only. Self-contained: brings its own MOD-97 computation and
does not depend on the CH/LI package. Reads the JSON Lines vector file, runs
the reference recognizer on every vector and compares type, start and end
(Unicode code points, half-open) and the finding kind with the expectations.
Additionally recomputes MOD-97 and the national checks (FR cle RIB, IT CIN)
independently for every expected span. Exit code 0 on success, 1 otherwise.

Usage: python3 reference.py [path/to/iban-neighbours.jsonl]
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ENTITY_TYPE = "IBAN"  # assumption, see design document section 1

CONF = {
    "valid": 0.95,
    "valid-length-only": 0.90,
    "heuristic-checksum": 0.60,
    "heuristic-unknown-country": 0.55,
    "heuristic-structure": 0.50,
    "heuristic-length": 0.45,
    "heuristic-unknown-context": 0.40,
}

# Tier A: length and BBAN structure (SWIFT format strings, see document 2.1).
TIER_A = {
    "DE": (22, re.compile(r"[0-9]{18}")),                       # 8!n10!n
    "AT": (20, re.compile(r"[0-9]{16}")),                       # 5!n11!n
    "FR": (27, re.compile(r"[0-9]{10}[A-Z0-9]{11}[0-9]{2}")),   # 5!n5!n11!c2!n
    "IT": (27, re.compile(r"[A-Z][0-9]{10}[A-Z0-9]{12}")),      # 1!a5!n5!n12!c
}
# Tier B: length only (document 2.2).
TIER_B = {
    "BE": 16, "BG": 22, "CZ": 24, "DK": 18, "ES": 24, "FI": 18, "GB": 22,
    "GR": 27, "HR": 21, "HU": 28, "IE": 22, "LU": 20, "MC": 27, "MT": 31,
    "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24, "SE": 24, "SI": 19,
    "SK": 24, "SM": 27,
}
DELEGATED = {"CH", "LI"}  # handled by package iban-ch-li

INVISIBLE = set(
    "­᠎​‌‍‎‏⁠﻿"
    "‪‫‬‭‮⁦⁧⁨⁩"
)
SEP_CHARS = set(" \t\n\r  ./-")
SEP = r"(?:\r\n|[ \t\n  ./\-])"
START = r"(?:(?<![A-Z0-9])|(?<=IBAN))"
# One linear candidate pattern: country code, two check digits, 10..30 BBAN
# characters with at most one separator between two characters. Fixed upper
# bound, no nested unbounded quantifiers.
CAND = re.compile(
    START
    + r"(?P<cc>[A-Z]{2})" + SEP + r"?(?P<kk>[0-9]" + SEP + r"?[0-9])"
    + r"(?P<bban>(?:" + SEP + r"?[A-Z0-9]){10,30})(?![A-Z0-9])"
)
CONTEXT = re.compile(
    r"(?<![A-Z])(?:IBAN|KONTO\w{0,8}|BANKVERBINDUNG|COMPTE|RIB|VIREMENT|CONTO|"
    r"BONIFICO|COORDINATE BANCARIE|ACCOUNT|BANK DETAILS)(?![A-Z])"
)
CONTEXT_WINDOW = 40


def analysis_view(text: str) -> tuple[str, list[int]]:
    """NFKC per code point, invisible chars removed, upper case, offset map."""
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
    """ISO 7064 MOD 97-10 over the rearranged IBAN (A=10 .. Z=35)."""
    rem = 0
    for c in iban[4:] + iban[:4]:
        for d in str(int(c, 36)):
            rem = (rem * 10 + int(d)) % 97
    return rem


RIB_MAP = {c: str(i + 1) for i, grp in enumerate(
    ["AJ", "BKS", "CLT", "DMU", "ENV", "FOW", "GPX", "HQY", "IRZ"]) for c in grp}


def fr_rib_ok(bban: str) -> bool:
    """cle RIB: letters mapped 1..9, whole 23-digit number divisible by 97."""
    return int("".join(RIB_MAP.get(c, c) for c in bban)) % 97 == 0


_T = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_EVEN = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
         12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25]
_ODD = [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 1, 0, 5, 7, 9, 13, 15, 17, 19, 21,
        2, 4, 18, 20, 11, 3, 6, 8, 12, 14, 16, 10, 22, 25, 24, 23]


def it_cin(rest22: str) -> str:
    """CIN over ABI+CAB+account (22 chars, positions 1-based: odd/even tables)."""
    s = sum((_EVEN if i % 2 == 0 else _ODD)[_T.index(c)]
            for i, c in enumerate(rest22, start=1))
    return chr(ord("A") + s % 26)


def national_ok(cc: str, bban: str) -> bool | None:
    if cc == "FR":
        return fr_rib_ok(bban)
    if cc == "IT":
        return it_cin(bban[1:]) == bban[0]
    return None


GROUP = re.compile(r"[A-Z0-9]+")


def groups_of(raw: str) -> list[str]:
    return GROUP.findall(raw)


def prefix_end(raw: str, n: int) -> int | None:
    """Raw end index after exactly n significant chars, if n ends a group."""
    count = 0
    for i, c in enumerate(raw):
        if c not in SEP_CHARS:
            count += 1
            if count == n:
                nxt = raw[i + 1] if i + 1 < len(raw) else ""
                return i + 1 if nxt == "" or nxt in SEP_CHARS else None
    return None


NEW_START = re.compile(r"[A-Z]{2}[0-9]{2}")


def trimmed_end(raw: str) -> int:
    """Raw end index for heuristic candidates: stop before a group that looks
    like the start of another IBAN, drop trailing letter-only groups (prose)."""
    end = 0
    for i, g in enumerate(GROUP.finditer(raw)):
        if i > 0 and NEW_START.match(g.group()):
            break
        if any(ch.isdigit() for ch in g.group()):
            end = g.end()
    return end


def classify(view: str, m: re.Match, cc_upper_in_original: bool) -> tuple[str, int] | None:
    """Return (kind, end index in view) or None."""
    cc = m.group("cc")
    b0 = m.start("bban")
    raw = m.group("bban")
    head = cc + compact(m.group("kk"))
    has_context = bool(CONTEXT.search(view[max(0, m.start() - CONTEXT_WINDOW):m.start()]))
    heuristic_allowed = cc_upper_in_original or has_context

    if cc in DELEGATED:
        return None
    if cc in TIER_A or cc in TIER_B:
        length = TIER_A[cc][0] if cc in TIER_A else TIER_B[cc]
        n = length - 4
        end = prefix_end(raw, n)
        if end is not None:
            rest = groups_of(raw[end:])
            last = groups_of(raw[:end])[-1]
            # irregular tail: short last group followed by a digit-only group
            if rest and len(last) < 4 and rest[0].isdigit() and len(groups_of(raw[:end])) > 1:
                end = None
        if end is not None:
            bban = compact(raw[:end])
            ok = mod97(head + bban) == 1
            digits = sum(ch.isdigit() for ch in bban)
            if cc in TIER_A and not TIER_A[cc][1].fullmatch(bban):
                if ok or digits * 10 >= len(bban) * 6:
                    return ("heuristic-structure", b0 + end) if heuristic_allowed else None
                return None
            if ok:
                return ("valid" if cc in TIER_A else "valid-length-only", b0 + end)
            if cc in TIER_A or digits >= 8:
                return ("heuristic-checksum", b0 + end) if heuristic_allowed else None
            return None
        tend = trimmed_end(raw)
        bban = compact(raw[:tend])
        digits = sum(ch.isdigit() for ch in bban)
        if abs(len(bban) - n) <= 3 and len(bban) != n and digits >= 8 and heuristic_allowed:
            return "heuristic-length", b0 + tend
        return None
    # unknown or untabulated country code: longest group-aligned MOD-97 hit
    best = None
    for k in range(11, 31):
        end = prefix_end(raw, k)
        if end is not None and mod97(head + compact(raw[:end])) == 1:
            best = end
    if best is not None and heuristic_allowed:
        return "heuristic-unknown-country", b0 + best
    if has_context:
        tend = trimmed_end(raw)
        bban = compact(raw[:tend])
        if 11 <= len(bban) <= 30 and sum(ch.isdigit() for ch in bban) >= 8:
            return "heuristic-unknown-context", b0 + tend
    return None


def detect(text: str) -> list[dict]:
    view, origin = analysis_view(text)
    findings: list[dict] = []
    pos = 0
    while True:
        m = CAND.search(view, pos)
        if not m:
            break
        o0 = origin[m.start()]
        cc_upper = text[o0:o0 + 2].isupper() or not text[o0:o0 + 2].isascii()
        res = classify(view, m, cc_upper)
        if res is None:
            pos = m.start() + 1
            continue
        kind, vend = res
        findings.append({"type": ENTITY_TYPE, "start": o0, "end": origin[vend - 1] + 1,
                         "kind": kind, "confidence": CONF[kind]})
        pos = vend
    return findings


def independent_check(text: str, exp: dict, kind: str, tags: list[str]) -> list[str]:
    """Recompute the expected span from scratch: shape, MOD-97, national check."""
    errs: list[str] = []
    piece = text[exp["start"]:exp["end"]]
    norm = compact("".join(unicodedata.normalize("NFKC", c).upper()
                           for c in piece if c not in INVISIBLE))
    if norm.startswith("IBAN"):
        errs.append("span must not include the keyword")
    cc = norm[:2]
    ok = len(norm) >= 5 and mod97(norm) == 1
    if kind in ("valid", "valid-length-only", "heuristic-unknown-country") and not ok:
        errs.append(f"expected MOD-97 == 1 for {norm}")
    if kind == "heuristic-checksum" and ok:
        errs.append("expected checksum failure but MOD-97 == 1")
    if kind == "valid":
        length = TIER_A[cc][0]
        if len(norm) != length or not TIER_A[cc][1].fullmatch(norm[4:]):
            errs.append("valid span has wrong length or structure")
        nat = national_ok(cc, norm[4:])
        want = "national:ok" in tags, "national:fail" in tags
        if nat is True and not want[0]:
            errs.append("national check passes but tag national:ok missing")
        if nat is False and not want[1]:
            errs.append("national check fails but tag national:fail missing")
    if kind == "heuristic-length":
        length = TIER_A[cc][0] if cc in TIER_A else TIER_B[cc]
        if len(norm) == length:
            errs.append("expected wrong length")
    return errs


def main() -> int:
    default = Path(__file__).resolve().parents[4] / "tests/fixtures/recognizers/finance/iban-neighbours.jsonl"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures = 0
    n_vec = n_spans = 0
    per_country: dict[str, int] = {}
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        v = json.loads(line)
        n_vec += 1
        text = v["text"] if "text" in v else "".join(v["text_parts"])
        for t in v["tags"]:
            if t.startswith("country:"):
                per_country[t[8:]] = per_country.get(t[8:], 0) + 1
        t0 = time.perf_counter()
        got = detect(text)
        elapsed = time.perf_counter() - t0
        exp = sorted(v["expect"], key=lambda e: e["start"])
        n_spans += len(exp)
        errors: list[str] = []
        if [(g["type"], g["start"], g["end"]) for g in got] != [(e["type"], e["start"], e["end"]) for e in exp]:
            errors.append(f"spans differ: got {[(g['start'], g['end'], g['kind']) for g in got]}")
        kinds = [t.split(":", 1)[1] for t in v["tags"] if t.startswith("kind:")]
        if sorted(g["kind"] for g in got) != sorted(kinds):
            errors.append(f"kinds differ: got {sorted(g['kind'] for g in got)}, want {sorted(kinds)}")
        for e, k in zip(exp, kinds if len(kinds) == len(exp) else [None] * len(exp)):
            if k:
                errors += independent_check(text, e, k, v["tags"])
        if "long" in v["tags"] and elapsed > 1.0:
            errors.append(f"runtime {elapsed:.3f}s exceeds 1.0s")
        if errors:
            failures += 1
            print(f"FAIL {v['id']} (line {lineno}): " + "; ".join(errors))
        elif "long" in v["tags"]:
            print(f"ok   {v['id']} len={len(text)} runtime={elapsed * 1000:.1f}ms")
    print("vectors per country: " + ", ".join(f"{k}={per_country[k]}" for k in sorted(per_country)))
    print(f"{n_vec} vectors, {n_spans} expected spans, {failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
