#!/usr/bin/env python3
"""Reference checker: invisible and zero-width characters (evasion technique).

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements the normalisation rules R1-R14 of
docs/design/recognizers/evasion/zero-width-unsichtbare-zeichen.md:

  * analysis view = original text without invisible code points
  * offset map view -> original, tight back-mapping of spans
  * risk flags, forbidden code points, density thresholds
  * mapping validation; any mapping error blocks

It reads the JSONL vector file, checks every expectation and exits with 0
only if all vectors and all self-tests pass.

Usage:
    python3 reference.py [path/to/vectors.jsonl]
"""

from __future__ import annotations

import json
import random
import re
import sys
import time
import unicodedata
from pathlib import Path

# --------------------------------------------------------------------------
# Code point table (document section 3). Treatment classes:
#   remove  removed from the analysis view
#   tag     removed; blocks unless part of a listed emoji tag sequence
#   block   removed from the analysis view and the field is blocked
#   report  kept in the view, risk flag only (blank with advance width)
#   keep    kept, no flag (visible format characters)
#   bidi    not handled here (directional controls, separate work package)
# --------------------------------------------------------------------------
TABLE: list[tuple[int, int, str]] = [
    (0x00AD, 0x00AD, "remove"),
    (0x034F, 0x034F, "remove"),
    (0x0600, 0x0605, "keep"),
    (0x061C, 0x061C, "bidi"),
    (0x06DD, 0x06DD, "keep"),
    (0x070F, 0x070F, "keep"),
    (0x0890, 0x0891, "keep"),
    (0x08E2, 0x08E2, "keep"),
    (0x115F, 0x1160, "report"),
    (0x180B, 0x180F, "remove"),
    (0x200B, 0x200D, "remove"),
    (0x200E, 0x200F, "bidi"),
    (0x202A, 0x202E, "bidi"),
    (0x2060, 0x2064, "remove"),
    (0x2065, 0x2065, "block"),
    (0x2066, 0x2069, "bidi"),
    (0x206A, 0x206F, "block"),
    (0x2800, 0x2800, "report"),
    (0x3164, 0x3164, "report"),
    (0xFE00, 0xFE0F, "remove"),
    (0xFEFF, 0xFEFF, "remove"),
    (0xFFA0, 0xFFA0, "report"),
    (0xFFF0, 0xFFF8, "block"),
    (0xFFF9, 0xFFFB, "block"),
    (0x110BD, 0x110BD, "keep"),
    (0x110CD, 0x110CD, "keep"),
    (0x13430, 0x1343F, "remove"),
    (0x1BCA0, 0x1BCA3, "remove"),
    (0x1D173, 0x1D17A, "remove"),
    (0xE0000, 0xE001F, "block"),
    (0xE0020, 0xE007F, "tag"),
    (0xE0080, 0xE00FF, "block"),
    (0xE0100, 0xE01EF, "remove"),
    (0xE01F0, 0xE0FFF, "block"),
]

RUN_BLOCK = 8          # R9a: suspicious code points in one uninterrupted run
COUNT_MIN = 16         # R9b: minimum count for the ratio rule
RATIO_DIV = 20         # R9b: more than 1/20 (5 %) of all code points
ABS_BLOCK = 256        # R9c: absolute count per field

RGI_TAG_PAYLOADS = {"gbeng", "gbsct", "gbwls"}
BLACK_FLAG = 0x1F3F4
CANCEL_TAG = 0xE007F

EMOJI_RANGES = [(0x2190, 0x21FF), (0x2300, 0x23FF), (0x25A0, 0x27BF),
                (0x2B00, 0x2BFF), (0x1F000, 0x1FAFF)]
JOINER_SCRIPT_RANGES = [(0x0600, 0x06FF), (0x0700, 0x077F), (0x08A0, 0x08FF),
                        (0x0900, 0x0DFF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFC)]
NO_SPACE_SCRIPT_RANGES = [(0x0E00, 0x0EFF), (0x1000, 0x109F), (0x1780, 0x17FF)]
CJK_RANGES = [(0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF),
              (0x20000, 0x3FFFF)]
MONGOLIAN_RANGE = [(0x1800, 0x18AF)]


def _in(cp: int, ranges: list[tuple[int, int]]) -> bool:
    return any(lo <= cp <= hi for lo, hi in ranges)


def treatment(cp: int) -> str:
    """Return the treatment class of a code point (R1, R2)."""
    for lo, hi, cls in TABLE:
        if lo <= cp <= hi:
            return cls
    if unicodedata.category(chr(cp)) == "Cf":
        return "block"  # R2: format character unknown to the table
    return "none"


REMOVED = ("remove", "tag", "block")


def view_char(c: str) -> str:
    """Analysis-view form of one original code point (R3, R7).

    Removed classes vanish, blank look-alikes become U+0020 (1:1), all
    other code points are copied unchanged.
    """
    cls = treatment(ord(c))
    if cls in REMOVED:
        return ""
    if cls == "report":
        return " "
    return c


class MappingError(Exception):
    """Raised when a view span cannot be mapped back unambiguously."""


class Result:
    def __init__(self) -> None:
        self.view = ""
        self.omap: list[int] = []
        self.flags: set[str] = set()
        self.block = False
        self.suspicious = 0
        self.legit: set[int] = set()   # removed, but legitimate context (R6)


def _rgi_tag_positions(text: str) -> set[int]:
    """Indices of tag characters inside a listed emoji tag sequence (R6g)."""
    ok: set[int] = set()
    i, n = 0, len(text)
    while i < n:
        if ord(text[i]) == BLACK_FLAG:
            j = i + 1
            while j < n and 0xE0020 <= ord(text[j]) <= 0xE007E:
                j += 1
            if j < n and ord(text[j]) == CANCEL_TAG and j > i + 1:
                payload = "".join(chr(ord(c) - 0xE0000) for c in text[i + 1:j])
                if payload in RGI_TAG_PAYLOADS:
                    ok.update(range(i + 1, j + 1))
            i = j
        else:
            i += 1
    return ok


def _legit(text: str, i: int, rgi: set[int]) -> bool:
    """Legitimate context of a removed code point (R6). Immediate neighbours only."""
    cp = ord(text[i])
    prev = ord(text[i - 1]) if i > 0 else -1
    nxt = ord(text[i + 1]) if i + 1 < len(text) else -1
    if cp == 0xFEFF:
        return i == 0
    if cp == 0x00AD:
        return (prev >= 0 and nxt >= 0
                and unicodedata.category(chr(prev)).startswith("L")
                and unicodedata.category(chr(nxt)).startswith("L"))
    if cp in (0x200C, 0x200D):
        if _in(prev, JOINER_SCRIPT_RANGES) and _in(nxt, JOINER_SCRIPT_RANGES):
            return True
        if cp == 0x200D:
            if prev == 0xFE0F and i > 1:
                prev = ord(text[i - 2])
            return _in(prev, EMOJI_RANGES) and _in(nxt, EMOJI_RANGES)
        return False
    if cp == 0x200B:
        return _in(prev, NO_SPACE_SCRIPT_RANGES) and _in(nxt, NO_SPACE_SCRIPT_RANGES)
    if cp in (0xFE0E, 0xFE0F):
        return _in(prev, EMOJI_RANGES)
    if 0xFE00 <= cp <= 0xFE0D or 0xE0100 <= cp <= 0xE01EF:
        return _in(prev, CJK_RANGES)
    if 0x180B <= cp <= 0x180F:
        return _in(prev, MONGOLIAN_RANGE)
    if 0xE0020 <= cp <= 0xE007F:
        return i in rgi
    return False


def normalize(text: str) -> Result:
    """Build the analysis view, the offset map and the risk flags (R1-R9).

    Three linear passes over the text; no backtracking.
    """
    res = Result()
    n = len(text)
    cls = [treatment(ord(c)) for c in text]
    removed = [c in REMOVED for c in cls]
    rgi = _rgi_tag_positions(text)

    # nearest visible neighbour to the left / right (for the in-token flag)
    left_vis = [-1] * n
    last = -1
    for i in range(n):
        left_vis[i] = last
        if not removed[i]:
            last = i
    right_vis = [-1] * n
    last = -1
    for i in range(n - 1, -1, -1):
        right_vis[i] = last
        if not removed[i]:
            last = i

    view: list[str] = []
    run = 0
    for i in range(n):
        if not removed[i]:
            run = 0
            res.omap.append(i)
            if cls[i] == "report":
                view.append(" ")
                res.flags.add("BLANK_LOOKALIKE")
            else:
                view.append(text[i])
            continue
        legit = _legit(text, i, rgi)
        if cls[i] == "block" or (cls[i] == "tag" and not legit):
            res.flags.add("INVISIBLE_FORBIDDEN")
            res.block = True
            legit = False
        if legit:
            res.legit.add(i)
            continue
        res.suspicious += 1
        run += 1
        res.flags.add("INVISIBLE_REMOVED")
        lv, rv = left_vis[i], right_vis[i]
        if lv >= 0 and rv >= 0 and text[lv].isalnum() and text[rv].isalnum():
            res.flags.add("INVISIBLE_IN_TOKEN")
        if run >= RUN_BLOCK:
            res.flags.add("INVISIBLE_DENSITY")
            res.block = True
    s = res.suspicious
    if s >= ABS_BLOCK or (s >= COUNT_MIN and s * RATIO_DIV > n):
        res.flags.add("INVISIBLE_DENSITY")
        res.block = True
    res.view = "".join(view)
    return res


def map_span(text: str, res: Result, s: int, e: int) -> tuple[int, int]:
    """Tight back-mapping of a view span to the original text (R10, R11)."""
    view, omap = res.view, res.omap
    if len(omap) != len(view) or not (0 <= s < e <= len(view)):
        raise MappingError("span outside view or map length mismatch")
    a, b = omap[s], omap[e - 1] + 1
    if not (0 <= a < b <= len(text)):
        raise MappingError("span outside original")
    prev = a - 1
    for k in range(s, e):                       # M2: strictly increasing
        if not (prev < omap[k] < len(text)):
            raise MappingError("offset map not monotonic")
        prev = omap[k]
    for edge in (a, b - 1):                     # M3: edges are visible
        if treatment(ord(text[edge])) in REMOVED:
            raise MappingError("span edge is a removed code point")
    stripped = "".join(view_char(c) for c in text[a:b])
    if stripped != view[s:e]:                   # M4: slice equivalence
        raise MappingError("original slice does not match view slice")
    return a, b


# --------------------------------------------------------------------------
# Stand-in recognisers on the analysis view. They only make the vectors
# checkable; the real recognisers are specified in their own work packages.
# All patterns use bounded quantifiers or a manual linear scan.
# --------------------------------------------------------------------------
RE_AHV = re.compile(r"(?<![0-9])756[. ]?[0-9]{4}[. ]?[0-9]{4}[. ]?[0-9]{2}(?![0-9])")
RE_IBAN_START = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}[0-9]{2}")
RE_EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@"
                      r"[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}")
RE_PHONE = re.compile(r"(?<![0-9A-Za-z+])(?:\+41|0041|0) ?[1-9][0-9] ?[0-9]{3}"
                      r" ?[0-9]{2} ?[0-9]{2}(?![0-9])")
RE_SECRET = re.compile(r"(?<![A-Za-z0-9_-])(?:sk-[A-Za-z0-9_-]{20,64}"
                       r"|AKIA[A-Z0-9]{16})(?![A-Za-z0-9_-])")
IBAN_LEN = {"CH": 21, "LI": 21, "DE": 22, "AT": 20, "FR": 27, "IT": 27}
NAMES = ("Lena Keller", "Jonas Brunner", "Mara Steiner")
PRIORITY = ["SECRET", "CH_AHV", "IBAN", "EMAIL", "PHONE", "PERSON"]


def ean13_ok(digits: str) -> bool:
    total = sum(int(d) * (3 if k % 2 else 1) for k, d in enumerate(digits[:12]))
    return (10 - total % 10) % 10 == int(digits[12])


def mod97_ok(iban: str) -> bool:
    rearranged = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def scan(view: str) -> list[tuple[str, int, int]]:
    found: list[tuple[str, int, int]] = []
    for m in RE_SECRET.finditer(view):
        found.append(("SECRET", m.start(), m.end()))
    for m in RE_AHV.finditer(view):
        if ean13_ok(re.sub(r"[. ]", "", m.group())):
            found.append(("CH_AHV", m.start(), m.end()))
    for m in RE_IBAN_START.finditer(view):
        need = IBAN_LEN.get(m.group()[:2])
        if need is None:
            continue
        j, count, compact, last_space = m.start(), 0, [], True
        while j < len(view) and count < need:
            c = view[j]
            if c.isascii() and (c.isdigit() or c.isupper()):
                compact.append(c)
                count += 1
                last_space = False
            elif c == " " and not last_space:
                last_space = True
            else:
                break
            j += 1
        if count == need and not (j < len(view) and view[j].isalnum()) \
                and mod97_ok("".join(compact)):
            found.append(("IBAN", m.start(), j))
    for m in RE_EMAIL.finditer(view):
        found.append(("EMAIL", m.start(), m.end()))
    for m in RE_PHONE.finditer(view):
        found.append(("PHONE", m.start(), m.end()))
    for name in NAMES:
        pos = view.find(name)
        while pos >= 0:
            end = pos + len(name)
            if (pos == 0 or not view[pos - 1].isalpha()) and \
                    (end == len(view) or not view[end].isalpha()):
                found.append(("PERSON", pos, end))
            pos = view.find(name, pos + 1)
    found.sort(key=lambda t: (PRIORITY.index(t[0]), t[1]))
    kept: list[tuple[str, int, int]] = []
    for t in found:
        if all(t[2] <= k[1] or t[1] >= k[2] for k in kept):
            kept.append(t)
    return kept


def outgoing(text: str, res: Result, spans: list[tuple[str, int, int]]) -> str:
    """Outgoing text (R12): original with spans replaced by placeholders,
    suspicious invisible code points deleted, legitimate ones kept and
    blank look-alikes replaced by U+0020. Only used for continue decisions."""
    starts = {a: (t, b) for t, a, b in spans}
    out: list[str] = []
    i = 0
    while i < len(text):
        if i in starts:
            typ, end = starts[i]
            out.append(f"[{typ}]")
            i = end
            continue
        cls = treatment(ord(text[i]))
        if cls in REMOVED and i not in res.legit:
            pass
        elif cls == "report":
            out.append(" ")
        else:
            out.append(text[i])
        i += 1
    return "".join(out)


def analyse(text: str, fault: str | None = None) -> dict:
    """Full reference pipeline for one text field."""
    res = normalize(text)
    if fault == "shift" and res.omap:
        res.omap = [min(len(text) - 1, k + 1) for k in res.omap]
    elif fault == "truncate":
        res.omap = res.omap[:-1]
    elif fault == "reverse":
        res.omap = res.omap[::-1]
    spans: list[tuple[str, int, int]] = []
    try:
        for typ, s, e in scan(res.view):
            a, b = map_span(text, res, s, e)
            spans.append((typ, a, b))
    except MappingError:
        res.flags.add("OFFSET_MAPPING_ERROR")
        res.block = True
        spans = []                      # R11: no spans leave a failed mapping
    spans.sort(key=lambda t: (t[1], t[2], t[0]))
    return {"spans": spans,
            "decision": "block" if res.block else "continue",
            "flags": sorted(res.flags), "view": res.view,
            "outgoing": None if res.block else outgoing(text, res, spans)}


# --------------------------------------------------------------------------
# Self-tests
# --------------------------------------------------------------------------
def check_table() -> list[str]:
    """Table covers every Cf code point of this Python's Unicode data."""
    errors = []
    for lo, hi, _ in TABLE:
        if lo > hi:
            errors.append(f"bad range {lo:04X}")
    for (_, hi, _), (lo2, _, _) in zip(TABLE, TABLE[1:]):
        if lo2 <= hi:
            errors.append(f"overlapping or unsorted range at {lo2:04X}")
    counts: dict[str, int] = {}
    for cp in range(0x110000):
        if unicodedata.category(chr(cp)) != "Cf":
            continue
        cls = "none"
        for lo, hi, c in TABLE:
            if lo <= cp <= hi:
                cls = c
                break
        if cls == "none":
            errors.append(f"Cf code point U+{cp:04X} missing in table")
        counts[cls] = counts.get(cls, 0) + 1
    print("table: Unicode", unicodedata.unidata_version, "Cf code points by class:",
          ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for cp in (0x00AD, 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0xFE0F, 0xE0041):
        if unicodedata.normalize("NFKC", "a" + chr(cp) + "b") != "a" + chr(cp) + "b":
            errors.append(f"NFKC unexpectedly changes U+{cp:04X}")
    return errors


def check_mapping_faults() -> list[str]:
    errors = []
    text = "Konto \u200bCH\u200b93 ok, Mail lena.kel\u00adler@example.com"
    base = analyse("AHV 756.\u200b0000.0000.02 und lena.kel\u00adler@example.com")
    if base["decision"] != "continue" or len(base["spans"]) != 2:
        errors.append("fault baseline wrong")
    for fault in ("shift", "truncate", "reverse"):
        out = analyse("AHV 756.\u200b0000.0000.02 und lena.kel\u00adler@example.com", fault)
        if out["decision"] != "block" or out["spans"] or \
                "OFFSET_MAPPING_ERROR" not in out["flags"]:
            errors.append(f"mapping fault '{fault}' did not block: {out}")
    res = normalize(text)
    for s, e in ((0, 0), (3, 2), (0, len(res.view) + 1), (-1, 2)):
        try:
            map_span(text, res, s, e)
            errors.append(f"invalid view span ({s},{e}) accepted")
        except MappingError:
            pass
    return errors


def check_never_weaker(texts: list[str]) -> tuple[list[str], int]:
    """P4: inserted invisible characters never weaken the result."""
    errors, trials = [], 0
    rng = random.Random(20261214)
    pool = [0x00AD, 0x034F, 0x200B, 0x200C, 0x200D, 0x2060, 0x2063, 0xFEFF, 0xFE0F]
    for base_text in texts:
        base = analyse(base_text)
        base_vals = [(t, base_text[a:b]) for t, a, b in base["spans"]]
        for _ in range(40):
            trials += 1
            chars = list(base_text)
            for _ in range(rng.randint(1, 12)):
                pos = rng.randint(0, len(chars))
                chars.insert(pos, chr(rng.choice(pool)) * rng.choice((1, 1, 1, 2, 3)))
            text = "".join(chars)
            out = analyse(text)
            if out["decision"] == "block":
                continue
            vals = []
            for t, a, b in out["spans"]:
                raw = text[a:b]
                if treatment(ord(raw[0])) != "none" or treatment(ord(raw[-1])) != "none":
                    errors.append("span edge is invisible")
                vals.append((t, "".join(view_char(c) for c in raw)))
            if vals != base_vals:
                errors.append(f"weaker result for {text!r}: {vals} != {base_vals}")
    return errors, trials


def check_linear() -> list[str]:
    """Runtime grows linearly: 10x input must stay well below 40x time."""
    unit = "Lena Keller 756.\u200b0000.0000.02 \u2060x\u00ady " * 20
    times = []
    for factor in (5, 50):
        text = unit * factor
        t0 = time.perf_counter()
        analyse(text)
        times.append(time.perf_counter() - t0)
    ratio = times[1] / max(times[0], 1e-9)
    print(f"runtime: {len(unit) * 5} cp {times[0] * 1000:.1f} ms, "
          f"{len(unit) * 50} cp {times[1] * 1000:.1f} ms, ratio {ratio:.1f}")
    return [] if ratio < 40 else [f"runtime ratio {ratio:.1f} not linear"]


def main() -> int:
    default = Path(__file__).resolve().parents[4] / "tests" / "fixtures" / \
        "recognizers" / "evasion" / "zero-width-unsichtbare-zeichen.jsonl"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures: list[str] = []
    failures += check_table()
    failures += check_mapping_faults()

    total = 0
    outgoing_checked = 0
    clean_texts: list[str] = []
    types: set[str] = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        total += 1
        vec = json.loads(line)
        vid = vec.get("id", f"line {lineno}")
        for key in ("id", "expect", "tags", "note", "technique"):
            if key not in vec:
                failures.append(f"{vid}: missing field {key}")
        if ("text" in vec) == ("text_parts" in vec):
            failures.append(f"{vid}: exactly one of text / text_parts required")
            continue
        text = vec["text"] if "text" in vec else "".join(vec["text_parts"])
        out = analyse(text)
        want = sorted(((e["type"], e["start"], e["end"]) for e in vec["expect"]),
                      key=lambda t: (t[1], t[2], t[0]))
        types.update(t for t, _, _ in want)
        if out["spans"] != want:
            failures.append(f"{vid}: spans {out['spans']} != expected {want}")
        if out["decision"] != vec.get("expect_decision", "continue"):
            failures.append(f"{vid}: decision {out['decision']}")
        if out["flags"] != sorted(vec.get("expect_flags", [])):
            failures.append(f"{vid}: flags {out['flags']}")
        for typ, a, b in want:
            raw = text[a:b]
            if not raw or treatment(ord(raw[0])) != "none" \
                    or treatment(ord(raw[-1])) != "none":
                failures.append(f"{vid}: expected span edge is not visible")
            val = "".join(view_char(c) for c in raw)
            compact = re.sub(r"[. ]", "", val)
            if typ == "CH_AHV" and not ean13_ok(compact):
                failures.append(f"{vid}: AHV check digit wrong")
            if typ == "IBAN" and not mod97_ok(compact):
                failures.append(f"{vid}: IBAN check digits wrong")
            if typ == "EMAIL" and not re.search(
                    r"(?:[@.]example\.(?:com|org|net)|\.example|\.test|\.invalid)$", val):
                failures.append(f"{vid}: e-mail domain not reserved")
        if out["decision"] == "continue":
            # R12 egress recheck: outgoing text carries no suspicious
            # invisible code point and no original entity value
            again = normalize(out["outgoing"])
            bad = {"INVISIBLE_REMOVED", "INVISIBLE_FORBIDDEN", "BLANK_LOOKALIKE",
                   "INVISIBLE_DENSITY"} & again.flags
            if bad:
                failures.append(f"{vid}: outgoing text still flagged {sorted(bad)}")
            for typ, a, b in want:
                if "".join(view_char(c) for c in text[a:b]) in again.view:
                    failures.append(f"{vid}: entity value survives in outgoing text")
            outgoing_checked += 1
        if want and out["decision"] == "continue":
            clean_texts.append(out["view"])

    p4_errors, trials = check_never_weaker(clean_texts)
    failures += p4_errors
    failures += check_linear()
    print(f"vectors: {total} checked, entity types: {', '.join(sorted(types))}")
    print(f"outgoing text (R12) re-checked for {outgoing_checked} continue vectors")
    print(f"self-tests: mapping faults (3 kinds + 4 invalid spans), "
          f"never-weaker property ({trials} random insertions)")
    for f in failures:
        print("FAIL", f)
    print("RESULT:", "OK" if not failures else f"{len(failures)} failure(s)")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
