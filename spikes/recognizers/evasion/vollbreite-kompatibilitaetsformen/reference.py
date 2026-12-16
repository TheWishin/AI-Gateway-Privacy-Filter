#!/usr/bin/env python3
"""Reference checker for the evasion technique "fullwidth and compatibility forms".

Throwaway validation code for the concept phase (not product code).
Implements the normalisation rules K1-K12 of
docs/design/recognizers/evasion/vollbreite-kompatibilitaetsformen.md:

* NFKC analysis view built segment by segment with a per-code-point map,
* decimal digits of other scripts (Nd) and digit look-alikes (No with a
  digit value) folded to ASCII 1:1,
* every hit mapped back to code point offsets of the ORIGINAL text,
  spans that start or end inside an expansion are widened outwards,
* the vector file is read and every expectation is checked.

Standard library only. Exit code 0 on success, 1 on any deviation.

Usage:
    python3 reference.py [path/to/vollbreite-kompatibilitaetsformen.jsonl]
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

SEGMENT_MAX = 32          # K3: max code points per normalisation segment
EXPANSION_ABS = 256       # K10: extra view code points tolerated ...
# ... or as many as the original has, whichever is larger

FLAG_ORDER = [
    "NFKC_CHANGED",
    "NFKC_LENGTH_CHANGED",
    "SPAN_WIDENED",
    "FOREIGN_DIGIT",
    "DIGIT_LOOKALIKE",
    "MIXED_DIGITS",
    "NFKC_SEGMENT_LIMIT",
    "NFKC_EXPANSION_LIMIT",
    "NFKC_MAPPING_ERROR",
]
BLOCK_FLAGS = {"NFKC_SEGMENT_LIMIT", "NFKC_EXPANSION_LIMIT", "NFKC_MAPPING_ERROR"}


class MappingError(Exception):
    """View and original disagree -> block (Master v0.2 section 03)."""


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


# --------------------------------------------------------------------------
# K1-K4: segmentation and NFKC view with per-code-point map
# --------------------------------------------------------------------------
class View:
    def __init__(self) -> None:
        self.text = ""                      # final analysis view (K1-K6)
        self.seg_of: list[int] = []         # view index -> segment index
        self.segs: list[tuple[int, int, int, int]] = []  # (os, oe, vs, ve)
        self.digit_sys: list[str | None] = []  # view index -> digit system
        self.flags: set[str] = set()


def _extends(seg: str, c: str) -> bool:
    """K2: c belongs to the current segment."""
    if unicodedata.combining(c):
        return True
    piece = nfkc(c)
    if piece and unicodedata.combining(piece[0]):
        return True  # e.g. U+FF9E -> U+3099 (combining)
    return nfkc(seg + c) != nfkc(seg) + piece


def build_view(text: str, fault: str | None = None) -> View:
    v = View()
    # K2: segmentation
    bounds: list[tuple[int, int]] = []
    i, n = 0, len(text)
    while i < n:
        j = i + 1
        while j < n and _extends(text[i:j], text[j]):
            j += 1
            if j - i > SEGMENT_MAX:
                v.flags.add("NFKC_SEGMENT_LIMIT")  # K3
                break
        bounds.append((i, j))
        i = j
    # K4: per-segment NFKC, K5/K6: digit folding (1:1)
    out: list[str] = []
    vpos = 0
    for si, (os_, oe) in enumerate(bounds):
        orig = text[os_:oe]
        piece = nfkc(orig)
        if fault == "drop" and si == 0 and len(piece) > 0:
            piece = piece[1:]
        if piece != orig:
            v.flags.add("NFKC_CHANGED")
        folded = []
        one_to_one = len(orig) == len(piece)
        for k, ch in enumerate(piece):
            system = None
            if "0" <= ch <= "9":                              # K11 digit system
                oc = orig[k] if one_to_one else ""
                if oc == ch:
                    system = "ascii"
                elif oc and unicodedata.category(oc) == "Nd":
                    system = "nd-%04X" % (ord(oc) - unicodedata.decimal(oc))
                else:
                    system = "compat"
            elif unicodedata.category(ch) == "Nd":           # K5
                system = "nd-%04X" % (ord(ch) - unicodedata.decimal(ch))
                ch = str(unicodedata.decimal(ch))
                v.flags.add("FOREIGN_DIGIT")
            elif unicodedata.category(ch) == "No" and unicodedata.digit(ch, None) is not None:
                system = "lookalike"                          # K6
                ch = str(unicodedata.digit(ch))
                v.flags.add("DIGIT_LOOKALIKE")
            folded.append(ch)
            v.digit_sys.append(system)
            v.seg_of.append(si)
        out.append("".join(folded))
        v.segs.append((os_, oe, vpos, vpos + len(piece)))
        vpos += len(piece)
    v.text = "".join(out)
    nfkc_len = sum(s[3] - s[2] for s in v.segs)
    if nfkc_len != n:
        v.flags.add("NFKC_LENGTH_CHANGED")
    # K7: global consistency check against whole-string NFKC
    whole = nfkc(text)
    concat = "".join(nfkc(text[a:b]) for a, b in bounds) if fault != "drop" else None
    if concat != whole or len(whole) != nfkc_len:
        v.flags.add("NFKC_MAPPING_ERROR")
    # K10: expansion limit
    if nfkc_len - n > max(EXPANSION_ABS, n):
        v.flags.add("NFKC_EXPANSION_LIMIT")
    return v


def map_back(v: View, a: int, b: int) -> tuple[int, int, bool]:
    """K8: view span [a, b) -> original span, widened outwards."""
    if not (0 <= a < b <= len(v.text)):
        raise MappingError("span outside view")
    s0 = v.segs[v.seg_of[a]]
    s1 = v.segs[v.seg_of[b - 1]]
    widened = a != s0[2] or b != s1[3]
    return s0[0], s1[1], widened


def verify(text: str, v: View, a: int, b: int, s: int, e: int) -> None:
    """K9: the original slice must reproduce the analysed value."""
    seg_view = v.text[v.segs[v.seg_of[a]][2]:v.segs[v.seg_of[b - 1]][3]]
    if build_view(text[s:e]).text != seg_view or v.text[a:b] not in seg_view:
        raise MappingError("slice does not reproduce view value")


# --------------------------------------------------------------------------
# Recognisers on the analysis view (simplified; full rules in type documents)
# All patterns: no nested unbounded quantifiers -> linear per start position.
# --------------------------------------------------------------------------
RE_AHV = re.compile(r"(?<![0-9])756[. ]?[0-9]{4}[. ]?[0-9]{4}[. ]?[0-9]{2}(?![0-9])")
RE_IBAN_START = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}[0-9]{2}")
RE_CARD = re.compile(r"(?<![0-9])[0-9](?:[ -]?[0-9]){12,18}(?![0-9])")
RE_PHONE = re.compile(r"(?<![0-9A-Za-z+])(?:\+41|0041|0) ?[1-9][0-9] ?[0-9]{3} ?[0-9]{2} ?[0-9]{2}(?![0-9])")
RE_EMAIL = re.compile(r"(?<![\w.%+-])[\w.%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.){1,8}[A-Za-z]{2,24}(?![A-Za-z0-9-])")
RE_SECRET = re.compile(r"(?<![A-Za-z0-9_-])(?:sk-[A-Za-z0-9_-]{20,64}|AKIA[A-Z0-9]{16})(?![A-Za-z0-9_-])")
NAMES = ("Lena Keller", "Jonas Brunner", "Zoë Müller")
IBAN_LEN = {"CH": 21, "LI": 21, "DE": 22, "AT": 20, "FR": 27, "IT": 27}
PRIORITY = ["SECRET", "CH_AHV", "IBAN", "CARD", "EMAIL", "PHONE", "PERSON"]


def ean13_ok(d: str) -> bool:
    total = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(d[:12]))
    return (10 - total % 10) % 10 == int(d[12])


def luhn_ok(d: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(d)):
        x = int(c) * (2 if i % 2 else 1)
        total += x - 9 if x > 9 else x
    return total % 10 == 0


def card_format_ok(d: str) -> bool:
    if d[0] == "4":
        return len(d) == 16
    if 51 <= int(d[:2]) <= 55 or 2221 <= int(d[:4]) <= 2720:
        return len(d) == 16
    if d[:2] in ("34", "37"):
        return len(d) == 15
    return False


def mod97_ok(iban: str) -> bool:
    r = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in r)) % 97 == 1


def scan(view: str) -> list[tuple[str, int, int]]:
    hits: list[tuple[str, int, int]] = []
    for m in RE_SECRET.finditer(view):
        hits.append(("SECRET", m.start(), m.end()))
    for m in RE_AHV.finditer(view):
        if ean13_ok(re.sub(r"[. ]", "", m.group())):
            hits.append(("CH_AHV", m.start(), m.end()))
    for m in RE_IBAN_START.finditer(view):
        cc = m.group()[:2]
        if cc not in IBAN_LEN:
            continue
        need, chars, j, last = IBAN_LEN[cc], [], m.start(), m.start()
        while j < len(view) and len(chars) < need:
            c = view[j]
            if c.isascii() and c.isalnum() and (c.isdigit() or c.isupper()):
                chars.append(c)
                last = j + 1
            elif not (c == " " and j + 1 < len(view) and view[j + 1] != " "):
                break
            j += 1
        tail_ok = last >= len(view) or not (view[last].isascii() and view[last].isalnum())
        if len(chars) == need and tail_ok and mod97_ok("".join(chars)):
            hits.append(("IBAN", m.start(), last))
    for m in RE_CARD.finditer(view):
        d = re.sub(r"[ -]", "", m.group())
        if card_format_ok(d) and luhn_ok(d):
            hits.append(("CARD", m.start(), m.end()))
    for m in RE_EMAIL.finditer(view):
        hits.append(("EMAIL", m.start(), m.end()))
    for m in RE_PHONE.finditer(view):
        hits.append(("PHONE", m.start(), m.end()))
    for name in NAMES:
        start = view.find(name)
        while start != -1:
            end = start + len(name)
            if (start == 0 or not view[start - 1].isalnum()) and (end == len(view) or not view[end].isalnum()):
                hits.append(("PERSON", start, end))
            start = view.find(name, end)
    # overlap resolution: priority, then longer span, then earlier start
    hits.sort(key=lambda h: (PRIORITY.index(h[0]), -(h[2] - h[1]), h[1]))
    chosen: list[tuple[str, int, int]] = []
    for h in hits:
        if all(h[2] <= c[1] or h[1] >= c[2] for c in chosen):
            chosen.append(h)
    return sorted(chosen, key=lambda h: h[1])


def analyse(text: str, fault: str | None = None) -> dict:
    v = build_view(text, fault)
    flags = set(v.flags)
    spans = []
    if not flags & BLOCK_FLAGS:
        try:
            for typ, a, b in scan(v.text):
                s, e, widened = map_back(v, a, b)
                verify(text, v, a, b, s, e)
                if widened:
                    flags.add("SPAN_WIDENED")
                systems = {v.digit_sys[k] for k in range(a, b) if v.digit_sys[k]}
                if len(systems) > 1:
                    flags.add("MIXED_DIGITS")
                spans.append({"type": typ, "start": s, "end": e})
        except MappingError:
            flags.add("NFKC_MAPPING_ERROR")
            spans = []
    decision = "block" if flags & BLOCK_FLAGS else "continue"
    return {
        "expect": spans,
        "decision": decision,
        "flags": [f for f in FLAG_ORDER if f in flags],
        "view": v.text,
    }


# --------------------------------------------------------------------------
# Self checks
# --------------------------------------------------------------------------
LENGTH_CASES = [  # (input, expected NFKC, original length, NFKC length)
    ("ﬃ", "ffi", 1, 3),
    ("℅", "c/o", 1, 3),
    ("¼", "1⁄4", 1, 3),
    ("⒇", "(20)", 1, 4),
    ("㉑", "21", 1, 2),
    ("ﷺ", None, 1, 18),
    ("é", "é", 2, 1),
    ("각", "각", 3, 1),
    ("ｶﾞ", "ガ", 2, 1),
]


def check_length_cases() -> list[str]:
    errs = []
    for src, want, lo, ln in LENGTH_CASES:
        v = build_view(src)
        got = nfkc(src)
        if (want is not None and got != want) or len(src) != lo or len(got) != ln:
            errs.append("length case %r: got %r" % (src, got))
        if len(v.segs) != 1 or v.segs[0][:2] != (0, len(src)):
            errs.append("length case %r: not one segment %r" % (src, v.segs))
    # mid-expansion: every inner view position maps to the whole segment
    v = build_view("x℅y")
    if map_back(v, 2, 3) != (1, 2, True) or map_back(v, 1, 4) != (1, 2, False):
        errs.append("mid-expansion back-mapping wrong")
    return errs


def check_mapping_fault() -> list[str]:
    r = analyse("Mail ｌｅｎａ@example.com", fault="drop")
    return [] if r["decision"] == "block" else ["mapping fault not blocked"]


def check_linear() -> list[str]:
    def cost(k: int) -> float:
        text = ("７５６．ﬃ℅é٧ " * k)
        t = time.perf_counter()
        analyse(text)
        return time.perf_counter() - t
    small, big = cost(500), cost(2000)
    ratio = big / small if small else 0
    return [] if ratio < 8 else ["non-linear runtime: ratio %.1f" % ratio]


def load(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def main() -> int:
    default = (Path(__file__).resolve().parents[4] / "tests/fixtures/recognizers/evasion"
               / "vollbreite-kompatibilitaetsformen.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    rows = load(path)
    errors: list[str] = []
    ids = set()
    for row in rows:
        rid = row["id"]
        if rid in ids:
            errors.append("%s: duplicate id" % rid)
        ids.add(rid)
        for key in ("expect", "tags", "note", "technique"):
            if key not in row:
                errors.append("%s: missing %s" % (rid, key))
        text = "".join(row["text_parts"]) if "text_parts" in row else row["text"]
        r = analyse(text)
        if r["expect"] != row["expect"]:
            errors.append("%s: spans %s != expected %s" % (rid, r["expect"], row["expect"]))
        if r["decision"] != row.get("expect_decision", "continue"):
            errors.append("%s: decision %s" % (rid, r["decision"]))
        if r["flags"] != row.get("expect_flags", []):
            errors.append("%s: flags %s != %s" % (rid, r["flags"], row.get("expect_flags")))
    errors += check_length_cases()
    errors += check_mapping_fault()
    errors += check_linear()
    types = {e["type"] for row in rows for e in row["expect"]}
    print("unicodedata.unidata_version=%s python=%s" % (unicodedata.unidata_version, sys.version.split()[0]))
    print("vectors=%d entity_types=%s" % (len(rows), ",".join(sorted(types))))
    print("self_checks=length_cases:%d mapping_fault linearity" % len(LENGTH_CASES))
    if errors:
        for e in errors:
            print("FAIL", e)
        return 1
    print("OK all expectations met")
    return 0


if __name__ == "__main__":
    sys.exit(main())
