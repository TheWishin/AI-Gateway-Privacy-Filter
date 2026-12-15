#!/usr/bin/env python3
"""Reference checker for the PHONE recognizer, Swiss numbers (spike, not product code).

Standard library only. Reads the JSON Lines vector file, runs the reference
recognizer and compares type, start, end (half-open Unicode code point offsets
into the ORIGINAL text) and, where a vector states them, the E.164 form, the
numbering class and the validity.

Usage:
    python3 reference.py [path/to/phone-ch.jsonl]

Exit code 0 if every vector passes and the self-checks hold, 1 otherwise.
Output never contains vector text, only ids and offsets.

Design: docs/design/recognizers/contact/phone-ch.md
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ENTITY_TYPE = "PHONE"  # assumption: type name is not literal in the specification

# --- numbering plan classes (first digits of the 9-digit national number) ----
# UNVERIFIED (model knowledge); to be checked against the regulator's plan.
GEO = {"21", "22", "24", "26", "27", "31", "32", "33", "34", "41", "43", "44",
       "52", "55", "56", "61", "62", "71", "81", "91"}
CORPORATE = {"51", "58"}
MOBILE = {"75", "76", "77", "78", "79"}
SPECIAL = {"800", "840", "842", "844", "848", "878", "900", "901", "906"}

# --- analysis view -----------------------------------------------------------
ZERO_WIDTH = {"​", "‌", "‍", "⁠", "﻿", "­"}
DASHES = {"‐", "‑", "‒", "–", "—", "−"}

MAX_SPAN = 26        # longest accepted number in the analysis view (code points)
CONTEXT_WINDOW = 32  # code points inspected before a candidate


def build_view(text: str) -> tuple[str, list[int]]:
    """Return (view, index_map); index_map[i] is the original offset of view[i].

    Per code point: zero-width characters are dropped, dash variants become
    "-", everything else is NFKC-normalised (full-width digits, no-break and
    thin spaces). The original text is never modified.
    """
    out: list[str] = []
    idx: list[int] = []
    for pos, ch in enumerate(text):
        if ch in ZERO_WIDTH:
            continue
        rep = "-" if ch in DASHES else unicodedata.normalize("NFKC", ch)
        for r in rep:
            out.append(r)
            idx.append(pos)
    return "".join(out), idx


# --- grammar -----------------------------------------------------------------
# Every pattern is anchored (used with .match at a position), contains only
# fixed-count quantifiers and optional single characters, and consumes at most
# MAX_SPAN characters. No nested or unbounded quantifier exists.
D = "[0-9]"
A = r"(?: ?[/\-] ?|[ .])"     # separator after the area code
S = r"(?P<s>[ .\-])"          # group separator, must repeat identically
T = r"(?P=s)"
NAT = r"(?:\(0" + D + D + r"\) ?|0" + D + D + A + ")"
NAT_SPECIAL = "0[89]" + D + D + A
INTL = r"(?:\+|00)41(?:[ .\-]?\(0\) ?|[ .\-]?0?)"

PATTERNS = [(name, re.compile(rx)) for name, rx in [
    ("intl-2322", INTL + D * 2 + A + D * 3 + S + D * 2 + T + D * 2),
    ("intl-234", INTL + D * 2 + A + D * 3 + "[ .\\-]" + D * 4),
    ("intl-27", INTL + D * 2 + A + D * 7),
    ("intl-9", INTL + D * 9),
    ("intl-333", INTL + "[89]" + D * 2 + A + D * 3 + S + D * 3),
    ("intl-3222", INTL + "[89]" + D * 2 + A + D * 2 + S + D * 2 + T + D * 2),
    ("intl-36", INTL + "[89]" + D * 2 + A + D * 6),
    ("nat-3322", NAT + D * 3 + S + D * 2 + T + D * 2),
    ("nat-334", NAT + D * 3 + "[ .\\-]" + D * 4),
    ("nat-37", NAT + D * 7),
    ("nat-10", "0" + D * 9),
    ("nat-433", NAT_SPECIAL + D * 3 + S + D * 3),
    ("nat-4222", NAT_SPECIAL + D * 2 + S + D * 2 + T + D * 2),
    ("nat-46", NAT_SPECIAL + D * 6),
]]

CLUSTER = re.compile(r"\+?\(?[0-9][0-9 ./()\-]*")   # single class, linear
RESIDUAL_OK = re.compile(r" ?/|\. | \(?[0-9]{3}")    # what may follow inside a cluster
# A short trailing group or a dash extension at the end of the cluster
# ("... 45 67 89", "... 45 67-89"): the number is still reported, but only as
# a heuristic finding (rule E7), never silently released.
EXT_TAIL = re.compile(r" [0-9]{1,2}|-[0-9]{1,4}")
# A cluster opened by a country code (+ or 00 followed by 1-9).
FOREIGN_LEAD = re.compile(r"(?:\+|00)[1-9]")
PAREN_AREA = re.compile(r"\(0[0-9][0-9]\)")
TRAILING = " ./()-"

_L = "a-zà-ÿ"
POS_CONTEXT = re.compile(
    "(?<![" + _L + "])(?:tel|tél|telefon(?:nummer|nr)?|téléphone|telefono|"
    "telephone|phone|natel|handy(?:nummer)?|mobile|mobil(?:nummer|telefon)?|"
    "portable|cellulare|cell|fax|direktwahl|hotline|chiamare|"
    "anrufen|call)(?![" + _L + "])")
NEG_CONTEXT = re.compile(
    "rechnung|facture|fattura|invoice|artikel|article|articolo|art\\.|item|sku|"
    "bestell|commande|ordine|order|referenz|référence|riferimento|reference|"
    "kunden|client|customer|konto|compte|conto|account|iban|ahv|avs|"
    "dossier|police|vertrag|contrat|contratto|contract|beleg|ticket")


def classify(nsn: str) -> str:
    if nsn[:3] in SPECIAL:
        return "special"
    if nsn[:2] in MOBILE:
        return "mobile"
    if nsn[:2] in GEO:
        return "fixed"
    if nsn[:2] in CORPORATE:
        return "corporate"
    return "unknown"


def national_number(matched: str, international: bool) -> str | None:
    """Return the 9-digit national significant number or None.

    "+41 (0)44 ...", "0041 44 ..." and the sloppy "+41 044 ..." all drop the
    trunk 0; the national form drops its leading trunk 0.
    """
    digits = "".join(c for c in matched if c in "0123456789")
    if international:
        digits = digits[4:] if digits.startswith("0041") else digits[2:]
        if len(digits) == 10 and digits[0] == "0":
            digits = digits[1:]
    else:
        digits = digits[1:]
    if len(digits) != 9 or digits[0] == "0":
        return None
    return digits


def to_e164(nsn: str) -> str:
    return "+41" + nsn


def _left_ok(view: str, pos: int) -> bool:
    if pos == 0:
        return True
    prev = view[pos - 1]
    if prev.isalnum() or prev in "_+@":
        return False
    before = view[pos - 2] if pos >= 2 else ""
    if prev in "-_/=" and before.isalnum():
        return False
    if prev in ",'’" and before.isdigit():
        return False
    return True


def _right_ok(view: str, pos: int) -> bool:
    if pos >= len(view):
        return True
    nxt = view[pos]
    if nxt.isalnum() or nxt in "_@":
        return False
    after = view[pos + 1] if pos + 1 < len(view) else ""
    if nxt in "-_/=" and after.isalnum():
        return False
    if nxt in ",'’" and after.isdigit():
        return False
    return True


def _best_match(cluster: str, i: int):
    best = None
    for name, rx in PATTERNS:
        m = rx.match(cluster, i)
        if m and (best is None or m.end() > best[1].end()):
            best = (name, m)
    return best


def find_phones(text: str) -> list[dict]:
    """Return PHONE findings with offsets into the original text."""
    view, idx = build_view(text)
    lowered = view.lower()
    findings: list[dict] = []
    for cm in CLUSTER.finditer(view):
        cluster = cm.group().rstrip(TRAILING)
        base = cm.start()
        if cluster.startswith("(") and not PAREN_AREA.match(cluster):
            cluster, base = cluster[1:], base + 1
        # A cluster opened by a country code that is not a CH match belongs to
        # the international recognizer (phone-intl) up to the next "/" list
        # separator; after that separator CH numbers are searched again.
        # A bare "00 " is no country code and does not hide what follows.
        foreign = FOREIGN_LEAD.match(cluster) is not None
        skipping = False
        n = len(cluster)
        i = 0
        while i < n:
            if skipping:
                if cluster[i] == "/":
                    skipping = False
                i += 1
                continue
            at_group_start = i == 0 or cluster[i - 1] in " /("
            if not at_group_start or not (cluster[i].isdigit() or cluster[i] in "+("):
                i += 1
                continue
            hit = _best_match(cluster, i)
            accepted = None
            if hit is not None:
                name, m = hit
                end = m.end()
                left = _left_ok(view, base) if i == 0 else True
                tail = False
                if end == n:
                    right = _right_ok(view, base + end)
                elif RESIDUAL_OK.match(cluster, end) is not None:
                    right = True
                else:
                    t = EXT_TAIL.match(cluster, end)
                    tail = t is not None and t.end() == n and _right_ok(view, base + n)
                    right = tail
                nsn = national_number(m.group(), name.startswith("intl"))
                if left and right and nsn is not None:
                    accepted = _decide(name, nsn, lowered, base + i, base + end, tail)
            if accepted is not None:
                vs, ve = base + i, base + end
                accepted.update(type=ENTITY_TYPE, start=idx[vs], end=idx[ve - 1] + 1)
                findings.append(accepted)
                i = end
            elif foreign and i == 0:
                skipping = True
                i += 1
            else:
                i += 1
    return findings


def _decide(name: str, nsn: str, lowered: str, vs: int, ve: int,
            tail: bool = False) -> dict | None:
    """Apply class and context rules (design doc, rules E1 to E7)."""
    if ve - vs > MAX_SPAN:  # explicit check, survives python -O
        raise RuntimeError("span exceeds MAX_SPAN")
    international = name.startswith("intl")
    grouped = name not in ("nat-10", "intl-9")
    cls = classify(nsn)
    window = lowered[max(0, vs - CONTEXT_WINDOW):vs]
    pos_ctx = POS_CONTEXT.search(window) is not None
    neg_ctx = NEG_CONTEXT.search(window) is not None
    validity = "plan_match"
    if cls == "unknown":
        if not (international or grouped or pos_ctx):
            return None                      # E2
        validity = "heuristic"               # E4
        confidence = 0.40
    elif international:
        confidence = 0.90                    # E1
    elif name == "nat-10":
        if neg_ctx and not pos_ctx:
            return None                      # E3
        confidence = 0.60
    else:
        confidence = 0.80
    if tail:
        validity = "heuristic"               # E7
        confidence = min(confidence, 0.40)
    if cls == "special":
        confidence -= 0.10                   # E5
    if pos_ctx:
        confidence = min(0.95, confidence + 0.10)  # E6
    return {"e164": to_e164(nsn), "class": cls, "validity": validity,
            "confidence": round(confidence, 2)}


# --- self-checks -------------------------------------------------------------
def ean13_ok(digits: str) -> bool:
    if len(digits) != 13 or not digits.isdigit():
        return False
    total = sum(int(c) * (3 if k % 2 else 1) for k, c in enumerate(digits[:12]))
    return (10 - total % 10) % 10 == int(digits[12])


def iban_ok(iban: str) -> bool:
    s = iban.replace(" ", "")
    moved = s[4:] + s[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


HOSTILE_UNITS = {
    # one endless cluster of near misses (every group start is tried)
    "near-miss": "079 000 00 0 " + "0/" * 6 + "(044) 12 ",
    # one endless cluster of valid numbers (every match is accepted)
    "all-hits": "079 000 00 00 ",
    # "+41 (0)" prefixes without a number, separated by text
    "intl-prefix": "Tel +41 (0) 0041-0 ",
}


def runtime_check() -> list[str]:
    """Doubling a hostile input may not more than triple the run time."""
    errors = []
    for label, unit in HOSTILE_UNITS.items():
        timings = []
        for n in (20000, 40000):
            hostile = unit * (n // len(unit))
            best = None
            for _ in range(3):
                t0 = time.perf_counter()
                find_phones(hostile)
                dt = time.perf_counter() - t0
                best = dt if best is None else min(best, dt)
            timings.append((len(hostile), best))
        (n1, t1), (n2, t2) = timings
        ratio = t2 / t1 if t1 > 0 else 0.0
        print(f"runtime {label}: {n1} cp in {t1*1000:.0f} ms, "
              f"{n2} cp in {t2*1000:.0f} ms, ratio {ratio:.2f}")
        if ratio > 3.0:
            errors.append(f"runtime ratio {ratio:.2f} ({label}) for doubled input exceeds 3.0")
    return errors


REQUIRED = {"id", "expect", "tags", "note"}


def check_row_schema(row: dict) -> list[str]:
    rid = row.get("id", "?")
    errs = []
    missing = REQUIRED - row.keys()
    if missing:
        errs.append(f"{rid}: missing keys {sorted(missing)}")
    if ("text" in row) == ("text_parts" in row):
        errs.append(f"{rid}: exactly one of text / text_parts required")
    if not isinstance(row.get("tags"), list) or not row.get("tags"):
        errs.append(f"{rid}: tags must be a non-empty list")
    if not isinstance(row.get("note"), str) or not row.get("note"):
        errs.append(f"{rid}: note must be a non-empty string")
    for e in row.get("expect", []):
        if e.get("type") != ENTITY_TYPE:
            errs.append(f"{rid}: unexpected type in expect")
    return errs


def main(argv: list[str]) -> int:
    default = (Path(__file__).resolve().parents[4]
               / "tests" / "fixtures" / "recognizers" / "contact" / "phone-ch.jsonl")
    path = Path(argv[1]) if len(argv) > 1 else default
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    failures: list[str] = []
    ids: set[str] = set()
    positives = negatives = 0
    tag_count: dict[str, int] = {}
    for row in rows:
        failures.extend(check_row_schema(row))
        rid = row["id"]
        if rid in ids:
            failures.append(f"{rid}: duplicate id")
        ids.add(rid)
        for t in row.get("tags", []):
            tag_count[t] = tag_count.get(t, 0) + 1
        text = row["text"] if "text" in row else "".join(row["text_parts"])
        expected = row["expect"]
        positives += bool(expected)
        negatives += not expected
        for e in expected:
            if not (0 <= e["start"] < e["end"] <= len(text)):
                failures.append(f"{rid}: offsets out of range")
        got = find_phones(text)
        want = [(e["type"], e["start"], e["end"]) for e in expected]
        have = [(g["type"], g["start"], g["end"]) for g in got]
        if want != have:
            failures.append(f"{rid}: expected {want}, got {have}")
            continue
        for e, g in zip(expected, got):
            for key in ("e164", "class", "validity"):
                if key in e and e[key] != g[key]:
                    failures.append(f"{rid}: {key} mismatch")
        chk = row.get("checksum")
        if chk:
            ok = ean13_ok(chk["value"]) if chk["kind"] == "ean13" else iban_ok(chk["value"])
            if not ok:
                failures.append(f"{rid}: check digit of synthetic {chk['kind']} is wrong")
    failures.extend(runtime_check())
    print(f"vectors: {len(rows)} (with hits: {positives}, without: {negatives})")
    print("tags: " + ", ".join(f"{k}={v}" for k, v in sorted(tag_count.items())))
    if failures:
        for f in failures:
            print("FAIL " + f)
        print(f"RESULT: {len(failures)} failure(s)")
        return 1
    print("RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
