#!/usr/bin/env python3
"""Spike: Unicode normalizer with a reversible offset map (Gateway AI core pipeline).

Throw-away validation code for the concept phase. Not product code.
Standard library only. Run the self-test with:  python3 normalizer.py

Model
-----
* The original text is never changed here. The normalizer builds a separate
  analysis view: invisible/format characters are classified (keep, remove,
  report, block), the kept characters are NFKC-normalized.
* The offset map consists of segments. Each segment links a non-empty range
  of the original to a non-empty range of the view. Segments are cut only at
  positions where NFKC cannot interact across the cut, so a view span is
  always mapped back to whole segments (never into the middle of an
  expansion such as a ligature or a combining sequence).
* All offsets are Unicode code points, half-open [start, end).
* Every failure raises NormalizationError(code). The exception carries the
  code only, never text content.
"""

from __future__ import annotations

import bisect
import json
import random
import sys
import time
import unicodedata
from array import array
from pathlib import Path

# --------------------------------------------------------------------------
# Limits and constants
# --------------------------------------------------------------------------

MAX_INPUT_CODEPOINTS = 65_536    # assumption: 64 KiB body limit (Master v0.2 §06)
MAX_VIEW_CODEPOINTS = 131_072    # assumption: view may grow by factor 2 at most
NFKC_MAX_EXPANSION = 18          # U+FDFA -> 18 code points (Unicode 15.1.0)
UNICODE_VERSION = unicodedata.unidata_version

KEEP_CONTROLS = {0x09, 0x0A, 0x0D}


class NormalizationError(Exception):
    """Typed error. str(err) is the code only; no text content."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code

    def __str__(self) -> str:
        return self.code

    def __repr__(self) -> str:
        return f"NormalizationError({self.code!r})"


INVALID_INPUT_TYPE = "INVALID_INPUT_TYPE"
LONE_SURROGATE = "LONE_SURROGATE"
INPUT_TOO_LONG = "INPUT_TOO_LONG"
VIEW_TOO_LONG = "VIEW_TOO_LONG"
INVALID_SPAN_TYPE = "INVALID_SPAN_TYPE"
SPAN_OUT_OF_RANGE = "SPAN_OUT_OF_RANGE"
EMPTY_SPAN = "EMPTY_SPAN"
SPAN_NOT_ALIGNED = "SPAN_NOT_ALIGNED"
MAPPING_NOT_MONOTONIC = "MAPPING_NOT_MONOTONIC"
MAPPING_INCOMPLETE = "MAPPING_INCOMPLETE"
MAPPING_INCONSISTENT = "MAPPING_INCONSISTENT"

# --------------------------------------------------------------------------
# Character decision table (see document, section "Entscheidungstabelle")
# --------------------------------------------------------------------------

KEEP, REMOVE = "keep", "remove"
NONE, REPORT, BLOCK = "none", "report", "block"

ZWSP, ZWNJ, ZWJ, WJ, BOM_CP, SHY = 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0x00AD
BIDI_CONTROLS = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A))
BIDI_MARKS = {0x200E, 0x200F, 0x061C}
INVISIBLE_OTHER = {0x034F, 0x115F, 0x1160, 0x3164, 0xFFA0, 0x180E} | set(range(0x2061, 0x2065))
BLACK_FLAG = 0x1F3F4


def _is_variation_selector(cp: int) -> bool:
    return 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF


def _is_tag(cp: int) -> bool:
    return cp == 0xE0001 or 0xE0020 <= cp <= 0xE007F


def _is_emoji_like(cp: int) -> bool:
    """Approximation of Extended_Pictographic (not available in unicodedata).

    Only NFKC-stable characters qualify, so the ZWJ decision is the same in
    the original and in the view (needed for idempotence).
    """
    in_range = (
        0x1F000 <= cp <= 0x1FAFF
        or 0x2600 <= cp <= 0x27BF
        or 0x2300 <= cp <= 0x23FF
        or 0x2B00 <= cp <= 0x2BFF
    )
    if not in_range:
        return False
    ch = chr(cp)
    return unicodedata.category(ch) != "Cn" and unicodedata.normalize("NFKC", ch) == ch


def _neighbour(text: str, i: int, step: int) -> int | None:
    """Nearest code point left (step=-1) or right (+1), skipping variation selectors."""
    j = i + step
    while 0 <= j < len(text):
        cp = ord(text[j])
        if not _is_variation_selector(cp):
            return cp
        j += step
    return None


def classify(text: str, i: int) -> tuple[str, str | None, str]:
    """Return (action, signal_type, severity) for text[i]."""
    cp = ord(text[i])
    if cp == ZWJ:
        prev, nxt = _neighbour(text, i, -1), _neighbour(text, i, +1)
        if prev is not None and nxt is not None and _is_emoji_like(prev) and _is_emoji_like(nxt):
            return KEEP, None, NONE                      # emoji ZWJ sequence
        return REMOVE, "ZERO_WIDTH", REPORT
    if cp in (ZWSP, ZWNJ, WJ):
        return REMOVE, "ZERO_WIDTH", REPORT
    if cp == BOM_CP:
        return (REMOVE, "BOM", REPORT) if i == 0 else (REMOVE, "ZERO_WIDTH", REPORT)
    if cp == SHY:
        return REMOVE, "SOFT_HYPHEN", REPORT
    if cp in BIDI_CONTROLS:
        return REMOVE, "BIDI_CONTROL", BLOCK
    if cp in BIDI_MARKS:
        return REMOVE, "BIDI_MARK", REPORT
    if _is_variation_selector(cp):
        prev = _neighbour(text, i, -1)
        if prev is not None and _is_emoji_like(prev):
            return REMOVE, None, NONE                    # emoji presentation
        return REMOVE, "VARIATION_SELECTOR", REPORT
    if _is_tag(cp):
        j = i - 1
        while j >= 0 and _is_tag(ord(text[j])):
            j -= 1
        if j >= 0 and ord(text[j]) == BLACK_FLAG:
            return KEEP, None, NONE                      # subdivision flag
        return REMOVE, "TAG_CHARACTER", BLOCK            # invisible ASCII smuggling
    cat = unicodedata.category(text[i])
    if cat == "Cc" and cp not in KEEP_CONTROLS:
        return REMOVE, "CONTROL", REPORT
    if cp in INVISIBLE_OTHER or cat == "Cf":
        return REMOVE, "FORMAT_OTHER", REPORT
    if cat == "Cn":
        return KEEP, "UNASSIGNED", REPORT
    return KEEP, None, NONE


def removable_codepoint(cp: int) -> bool:
    """Context-free superset of code points that classify() may remove."""
    if cp in (ZWSP, ZWNJ, ZWJ, WJ, BOM_CP, SHY) or cp in BIDI_CONTROLS or cp in BIDI_MARKS:
        return True
    if cp in INVISIBLE_OTHER or _is_variation_selector(cp) or _is_tag(cp):
        return True
    cat = unicodedata.category(chr(cp))
    return (cat == "Cc" and cp not in KEEP_CONTROLS) or cat == "Cf"


# --------------------------------------------------------------------------
# Safe NFKC cut points
# --------------------------------------------------------------------------

_COMPOSE_SECOND: frozenset[int] | None = None


def _compose_second() -> frozenset[int]:
    """Code points that can be the 2nd element of a canonical composition (superset)."""
    global _COMPOSE_SECOND
    if _COMPOSE_SECOND is None:
        s = set(range(0x1161, 0x1176)) | set(range(0x11A8, 0x11C3))   # Hangul V and T
        for cp in range(0x110000):
            if 0xD800 <= cp <= 0xDFFF:
                continue
            d = unicodedata.decomposition(chr(cp))
            if d and not d.startswith("<"):
                parts = d.split()
                if len(parts) == 2:
                    s.add(int(parts[1], 16))
        _COMPOSE_SECOND = frozenset(s)
    return _COMPOSE_SECOND


def _is_cut_before(ch: str) -> bool:
    """True if NFKC cannot interact across a cut directly before ch."""
    second = _compose_second()
    if unicodedata.combining(ch) != 0 or ord(ch) in second:
        return False
    head = unicodedata.normalize("NFKC", ch)[0]
    return unicodedata.combining(head) == 0 and ord(head) not in second


# --------------------------------------------------------------------------
# Offset map
# --------------------------------------------------------------------------


def _is_int(x: object) -> bool:
    return type(x) is int


class MappedSpan(tuple):
    """(start, end, aligned) in original code points."""

    __slots__ = ()

    def __new__(cls, start: int, end: int, aligned: bool) -> "MappedSpan":
        return super().__new__(cls, (start, end, aligned))

    start = property(lambda self: self[0])
    end = property(lambda self: self[1])
    aligned = property(lambda self: self[2])


class OffsetMap:
    """Segment map view -> original. Validated on construction (fail closed)."""

    __slots__ = ("orig_len", "view_len", "orig_starts", "orig_ends", "view_starts", "view_ends")

    def __init__(self, orig_len, view_len, orig_starts, orig_ends, view_starts, view_ends):
        if not (_is_int(orig_len) and _is_int(view_len)) or orig_len < 0 or view_len < 0:
            raise NormalizationError(MAPPING_INCOMPLETE)
        arrays = [array("q", a) for a in (orig_starts, orig_ends, view_starts, view_ends)]
        n = len(arrays[0])
        if any(len(a) != n for a in arrays):
            raise NormalizationError(MAPPING_INCOMPLETE)
        os_, oe, vs, ve = arrays
        if n == 0:
            if view_len != 0:
                raise NormalizationError(MAPPING_INCOMPLETE)
        else:
            if vs[0] != 0 or ve[-1] != view_len:
                raise NormalizationError(MAPPING_INCOMPLETE)
            if os_[0] < 0 or oe[-1] > orig_len:
                raise NormalizationError(MAPPING_NOT_MONOTONIC)
            for k in range(n):
                if not (vs[k] < ve[k] and os_[k] < oe[k]):
                    raise NormalizationError(MAPPING_NOT_MONOTONIC)
                if k:
                    if os_[k] < oe[k - 1] or vs[k] < ve[k - 1]:
                        raise NormalizationError(MAPPING_NOT_MONOTONIC)
                    if vs[k] != ve[k - 1]:
                        raise NormalizationError(MAPPING_INCOMPLETE)
        self.orig_len, self.view_len = orig_len, view_len
        self.orig_starts, self.orig_ends, self.view_starts, self.view_ends = os_, oe, vs, ve

    def to_original(self, start: int, end: int, strict: bool = False) -> MappedSpan:
        if not (_is_int(start) and _is_int(end)):
            raise NormalizationError(INVALID_SPAN_TYPE)
        if start < 0 or end > self.view_len or start > end:
            raise NormalizationError(SPAN_OUT_OF_RANGE)
        if start == end:
            raise NormalizationError(EMPTY_SPAN)
        k1 = bisect.bisect_right(self.view_starts, start) - 1
        k2 = bisect.bisect_left(self.view_ends, end)
        if not (0 <= k1 <= k2 < len(self.view_starts)):
            raise NormalizationError(MAPPING_NOT_MONOTONIC)
        aligned = self.view_starts[k1] == start and self.view_ends[k2] == end
        if strict and not aligned:
            raise NormalizationError(SPAN_NOT_ALIGNED)
        return MappedSpan(self.orig_starts[k1], self.orig_ends[k2], aligned)


class Signal(tuple):
    """(type, start, end, severity) in original code points; no text content."""

    __slots__ = ()

    def __new__(cls, type_: str, start: int, end: int, severity: str) -> "Signal":
        return super().__new__(cls, (type_, start, end, severity))


class NormalizationResult:
    __slots__ = ("view", "offset_map", "signals", "blocked", "keep_mask", "unicode_version")

    def __init__(self, view, offset_map, signals, keep_mask):
        self.view = view
        self.offset_map = offset_map
        self.signals = tuple(signals)
        self.blocked = any(s[3] == BLOCK for s in self.signals)
        self.keep_mask = keep_mask
        self.unicode_version = UNICODE_VERSION

    def signal_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for t, s, e, _ in self.signals:
            counts[t] = counts.get(t, 0) + (e - s)
        return counts


# --------------------------------------------------------------------------
# normalize()
# --------------------------------------------------------------------------


def normalize(text: str) -> NormalizationResult:
    if type(text) is not str:
        raise NormalizationError(INVALID_INPUT_TYPE)
    if len(text) > MAX_INPUT_CODEPOINTS:
        raise NormalizationError(INPUT_TOO_LONG)
    for ch in text:
        if 0xD800 <= ord(ch) <= 0xDFFF:
            raise NormalizationError(LONE_SURROGATE)

    keep_mask = bytearray(len(text))
    signals: list[list] = []
    kept: list[int] = []
    for i in range(len(text)):
        action, sig, sev = classify(text, i)
        if action == KEEP:
            keep_mask[i] = 1
            kept.append(i)
        if sig is not None:
            last = signals[-1] if signals else None
            if last and last[0] == sig and last[2] == i and last[3] == sev:
                last[2] = i + 1
            else:
                signals.append([sig, i, i + 1, sev])

    os_, oe, vs, ve = array("q"), array("q"), array("q"), array("q")
    parts: list[str] = []
    view_len = 0
    k = 0
    while k < len(kept):
        j = k + 1
        while j < len(kept) and not _is_cut_before(text[kept[j]]):
            j += 1
        seg = "".join(text[x] for x in kept[k:j])
        out = unicodedata.normalize("NFKC", seg)
        if not out:
            raise NormalizationError(MAPPING_INCONSISTENT)
        os_.append(kept[k])
        oe.append(kept[j - 1] + 1)
        vs.append(view_len)
        view_len += len(out)
        ve.append(view_len)
        if view_len > MAX_VIEW_CODEPOINTS:
            raise NormalizationError(VIEW_TOO_LONG)
        parts.append(out)
        k = j

    view = "".join(parts)
    whole = unicodedata.normalize("NFKC", "".join(text[x] for x in kept))
    if whole != view:                       # segmentation must not change NFKC
        raise NormalizationError(MAPPING_INCONSISTENT)
    omap = OffsetMap(len(text), view_len, os_, oe, vs, ve)
    return NormalizationResult(view, omap, (Signal(*s) for s in signals), keep_mask)


# ==========================================================================
# Self-test
# ==========================================================================

SEED = 20261215
PROPERTY_CASES = 2000

ALPHABET = (
    list("abcdefXYZ0123456789 .-@")
    + ["ﬁ", "ﬂ", "ﬃ", "①", "⑳", "０", "５", "９", "Ａ",
       "ﷺ", "㎒", "Ω", "Å", "é", "́", "̈", "̣", "̧",
       "ẛ", "ཱི", "̈́", "ᄀ", "ᅡ", "ᆨ", "가", "ｶ", "ﾞ",
       " ", " ", "™", "½", "㎡", "⁵",
       "​", "‌", "‍", "⁠", "﻿", "­", "‎", "‮", "⁦",
       "\u0000", "\u0007", "️", "\U000E0067", "\U000E007F", "\U0001F3F4", "\U0001F44D",
       "\U0001F3FB", "❤", "\U0001F525", "ㅤ", "ﾠ", "͸", ""]
)


def _random_text(rng: random.Random) -> str:
    n = rng.randint(0, 40)
    out = []
    for _ in range(n):
        r = rng.random()
        if r < 0.85:
            out.append(rng.choice(ALPHABET))
        else:
            cp = rng.randint(0x20, 0x2FFFF)
            if 0xD800 <= cp <= 0xDFFF:
                cp = 0x41
            out.append(chr(cp))
    return "".join(out)


def _kept(text: str, mask: bytearray, a: int, b: int) -> str:
    return "".join(text[i] for i in range(a, b) if mask[i])


def check_span(text: str, res: NormalizationResult, s: int, e: int) -> None:
    """INV-03/INV-04: the mapped original span is a closed NFKC unit containing the view span."""
    r = res.offset_map.to_original(s, e)
    nf = lambda x: unicodedata.normalize("NFKC", x)
    a = nf(_kept(text, res.keep_mask, 0, r.start))
    b = nf(_kept(text, res.keep_mask, r.start, r.end))
    c = nf(_kept(text, res.keep_mask, r.end, len(text)))
    assert a + b + c == res.view, "partition"
    assert len(a) <= s and len(a) + len(b) >= e, "cover"
    if r.aligned:
        assert len(a) == s and len(a) + len(b) == e and b == res.view[s:e], "aligned"
    assert 0 <= r.start < r.end <= len(text), "range"


def expect_error(code: str, fn, *args, **kw) -> None:
    try:
        fn(*args, **kw)
    except NormalizationError as err:
        assert err.code == code, f"expected {code}, got {err.code}"
        assert str(err) == code and err.args == (code,), "error must carry code only"
        return
    raise AssertionError(f"expected {code}, no error")


def selftest_exhaustive() -> str:
    max_len, arg = 0, 0
    leaks = 0
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        out = unicodedata.normalize("NFKC", chr(cp))
        if len(out) > max_len:
            max_len, arg = len(out), cp
        if out != chr(cp) and not removable_codepoint(cp):
            if any(removable_codepoint(ord(o)) for o in out):
                leaks += 1
    assert max_len == NFKC_MAX_EXPANSION and arg == 0xFDFA, (max_len, hex(arg))
    assert leaks == 0, f"NFKC output contains removable code points: {leaks}"
    return f"max NFKC expansion {max_len} at U+{arg:04X}; NFKC output never yields removable code points"


def selftest_vectors(path: Path) -> int:
    n = 0
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            v = json.loads(line)
            for key in ("id", "expect", "tags", "note"):
                assert key in v, f"line {lineno}: missing {key}"
            text = "".join(v["text_parts"]) if "text_parts" in v else v["text"]
            vid = v["id"]
            if "error" in v:
                expect_error(v["error"], normalize, text)
                assert v["expect"] == [], vid
                n += 1
                continue
            res = normalize(text)
            got = [{"type": t, "start": s, "end": e} for t, s, e, _ in res.signals]
            assert got == v["expect"], f"{vid}: signals {got}"
            if "view" in v:
                assert res.view == v["view"], f"{vid}: view {res.view!r}"
            if "blocked" in v:
                assert res.blocked == v["blocked"], f"{vid}: blocked"
            for q in v.get("spans", []):
                s, e = q["view"]
                strict = q.get("strict", False)
                if "error" in q:
                    expect_error(q["error"], res.offset_map.to_original, s, e, strict=strict)
                else:
                    r = res.offset_map.to_original(s, e, strict=strict)
                    assert [r.start, r.end] == q["orig"], f"{vid}: span {q} -> {tuple(r)}"
                    assert r.aligned == q["aligned"], f"{vid}: aligned {q}"
                    check_span(text, res, s, e)
            n += 1
    assert n >= 25, "at least 25 vectors required"
    return n


def selftest_errors() -> int:
    checks = 0
    expect_error(INVALID_INPUT_TYPE, normalize, b"abc"); checks += 1
    expect_error(INVALID_INPUT_TYPE, normalize, None); checks += 1
    expect_error(LONE_SURROGATE, normalize, "ab\udc00"); checks += 1
    expect_error(INPUT_TOO_LONG, normalize, "a" * (MAX_INPUT_CODEPOINTS + 1)); checks += 1
    normalize("a" * MAX_INPUT_CODEPOINTS); checks += 1                         # boundary ok
    expect_error(VIEW_TOO_LONG, normalize, "ﷺ" * 8000); checks += 1       # 144000 > limit
    normalize("ﷺ" * 7281); checks += 1                                    # 131058 <= limit
    m = normalize("abﬁ").offset_map
    for args, code in [((0, 0), EMPTY_SPAN), ((2, 2), EMPTY_SPAN), ((-1, 1), SPAN_OUT_OF_RANGE),
                       ((0, 5), SPAN_OUT_OF_RANGE), ((3, 1), SPAN_OUT_OF_RANGE),
                       ((True, 2), INVALID_SPAN_TYPE), ((0, 1.0), INVALID_SPAN_TYPE),
                       (("0", 1), INVALID_SPAN_TYPE)]:
        expect_error(code, m.to_original, *args); checks += 1
    expect_error(SPAN_NOT_ALIGNED, m.to_original, 2, 3, strict=True); checks += 1
    OffsetMap(3, 3, [0, 2], [2, 3], [0, 1], [1, 3]); checks += 1          # valid reference map
    bad = [
        ((3, 3, [1, 0], [2, 1], [0, 1], [1, 3]), MAPPING_NOT_MONOTONIC),   # orig goes backwards
        ((3, 3, [0, 1], [1, 3], [0, 2], [1, 3]), MAPPING_INCOMPLETE),      # view gap 1..2
        ((3, 3, [0, 1], [2, 3], [0, 1], [1, 3]), MAPPING_NOT_MONOTONIC),   # orig overlap
        ((3, 3, [0, 1], [1, 3], [0, 1], [1, 2]), MAPPING_INCOMPLETE),      # view not covered
        ((3, 3, [0, 1], [1, 1], [0, 1], [1, 3]), MAPPING_NOT_MONOTONIC),   # empty orig segment
        ((3, 3, [0, 1], [1, 4], [0, 1], [1, 3]), MAPPING_NOT_MONOTONIC),   # beyond original
        ((3, 3, [0], [1, 2], [0], [3]), MAPPING_INCOMPLETE),               # array length mismatch
        ((0, 2, [], [], [], []), MAPPING_INCOMPLETE),                      # view without segments
    ]
    for args, code in bad:
        expect_error(code, OffsetMap, *args); checks += 1
    return checks


def selftest_properties() -> tuple[int, int]:
    rng = random.Random(SEED)
    spans = 0
    for _ in range(PROPERTY_CASES):
        text = _random_text(rng)
        if any(0xD800 <= ord(c) <= 0xDFFF for c in text):
            continue
        res = normalize(text)
        assert unicodedata.normalize("NFKC", _kept(text, res.keep_mask, 0, len(text))) == res.view
        assert len(res.view) <= NFKC_MAX_EXPANSION * len(text), "INV-07 length bound"
        res2 = normalize(res.view)
        assert res2.view == res.view, "INV-06 idempotence"
        again = normalize(text)
        assert again.view == res.view and again.signals == res.signals, "determinism"
        n = len(res.view)
        if n <= 12:
            pairs = [(s, e) for s in range(n) for e in range(s + 1, n + 1)]
        else:
            pairs = []
            for _ in range(30):
                s = rng.randrange(n)
                pairs.append((s, rng.randint(s + 1, n)))
        for s, e in pairs:
            check_span(text, res, s, e)
            spans += 1
        # every segment boundary is an aligned span start
        m = res.offset_map
        for k in range(len(m.view_starts)):
            r = m.to_original(m.view_starts[k], m.view_ends[k], strict=True)
            assert r.aligned
    return PROPERTY_CASES, spans


def main() -> int:
    t0 = time.perf_counter()
    print(f"python {sys.version.split()[0]}, unicodedata {UNICODE_VERSION}, seed {SEED}")
    try:
        print("[1] exhaustive:", selftest_exhaustive())
        nvec = selftest_vectors(Path(__file__).with_name("vectors.jsonl"))
        print(f"[2] vectors: {nvec} lines OK")
        print(f"[3] error behaviour: {selftest_errors()} checks OK")
        cases, spans = selftest_properties()
        print(f"[4] properties: {cases} random strings, {spans} view spans checked OK")
    except AssertionError as err:
        print(f"FAIL: {err}")
        return 1
    print(f"OK in {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
