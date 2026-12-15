#!/usr/bin/env python3
"""Reference prototype: quote-based span resolution (design spike, NOT product code).

Maps classifier findings of the form {"type", "quote"} deterministically to
half-open Unicode code point spans [start, end) in the ORIGINAL text.
Standard library only. No model calls, no network, no logging of text.

Usage:
    python3 resolve_quotes.py vectors.jsonl

Design document: docs/design/pipeline/classifier/zitat-spannenaufloesung.md
Rule numbers (R1..R16) refer to section 3 of that document.
"""
from __future__ import annotations

import json
import sys
import unicodedata

# --- Parameters (assumptions, to be confirmed by ADR / spike) -----------------
ALLOWED_TYPES = frozenset(
    {"PERSON", "CONTACT", "FINANCIAL", "CH_ID", "SECRET", "HIGH_RISK", "CONFIDENTIAL"}
)
ALLOWED_KEYS = frozenset({"type", "quote"})
MIN_QUOTE_CP = 2        # R4: after normalization and trimming
MAX_QUOTE_CP = 200      # R3: schema limit; reaching it counts as truncated
MAX_FINDINGS = 64       # R3: schema limit per chunk; reaching it counts as truncated
MAX_OCCURRENCES = 32    # R11: per finding, after merging
# Code points removed from the analysis view (soft hyphen, zero-width, BOM).
# Stand-in for the normalizer package, which owns the authoritative list.
IGNORABLE = frozenset("­​‌‍⁠﻿")

# Stable error codes (top level as in the detector port sketch) ------------------
INVALID_OUTPUT = "INVALID_OUTPUT"
UNRESOLVABLE_SPAN = "UNRESOLVABLE_SPAN"
INCOMPLETE_COVERAGE = "INCOMPLETE_COVERAGE"
INPUT_NOT_ANALYZABLE = "INPUT_NOT_ANALYZABLE"


class Block(Exception):
    """Carries codes and counters only, never text (R16)."""

    def __init__(self, code: str, detail: str, finding_index: int | None = None):
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.finding_index = finding_index


class Layer:
    """A derived view. starts[j]/ends[j] give the half-open source range (in the
    previous layer) that produced code point j of this view."""

    __slots__ = ("text", "starts", "ends")

    def __init__(self, text: str, starts: list[int], ends: list[int]):
        self.text, self.starts, self.ends = text, starts, ends

    def to_source(self, a: int, b: int) -> tuple[int, int]:
        # R12: outward rounding; a hit that cuts an expansion covers its whole source.
        if not (0 <= a < b <= len(self.text)):
            raise Block(UNRESOLVABLE_SPAN, "MAP_RANGE")
        s, e = self.starts[a], self.ends[b - 1]
        if not s < e:
            raise Block(UNRESOLVABLE_SPAN, "MAP_EMPTY")
        return s, e


def strip_ignorable(s: str) -> str:
    return "".join(c for c in s if c not in IGNORABLE)


def build_analysis(original: str) -> Layer:
    """L1 (R6): remove ignorables, NFKC per cluster (base + combining marks)."""
    out: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    i, n = 0, len(original)
    while i < n:
        if original[i] in IGNORABLE:
            i += 1
            continue
        buf = [original[i]]
        end = j = i + 1
        while j < n and (original[j] in IGNORABLE or unicodedata.combining(original[j]) != 0):
            if original[j] not in IGNORABLE:
                buf.append(original[j])
                end = j + 1
            j += 1
        norm = unicodedata.normalize("NFKC", "".join(buf))
        out.append(norm)
        starts.extend([i] * len(norm))
        ends.extend([end] * len(norm))
        i = end
    text = "".join(out)
    # Verification: cluster-wise view must equal whole-string NFKC, else block.
    if text != unicodedata.normalize("NFKC", strip_ignorable(original)):
        raise Block(INPUT_NOT_ANALYZABLE, "OFFSET_MAP_VERIFY_FAILED")
    if any(starts[k] > starts[k + 1] for k in range(len(starts) - 1)):
        raise Block(INPUT_NOT_ANALYZABLE, "OFFSET_MAP_NOT_MONOTONIC")
    return Layer(text, starts, ends)


def build_ws(prev: str) -> Layer:
    """L2: every whitespace run becomes one U+0020."""
    out: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    i, n = 0, len(prev)
    while i < n:
        j = i + 1
        if prev[i].isspace():
            while j < n and prev[j].isspace():
                j += 1
            out.append(" ")
        else:
            out.append(prev[i])
        starts.append(i)
        ends.append(j)
        i = j
    return Layer("".join(out), starts, ends)


def build_casefold(prev: str) -> Layer:
    """L3: full case folding per code point (may expand, e.g. U+00DF -> 'ss')."""
    out: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    for i, c in enumerate(prev):
        f = c.casefold()
        out.append(f)
        starts.extend([i] * len(f))
        ends.extend([i + 1] * len(f))
    return Layer("".join(out), starts, ends)


def normalize_quote(quote: str) -> str:
    q = unicodedata.normalize("NFKC", strip_ignorable(quote))
    return " ".join(q.split())


def find_all(hay: str, needle: str) -> list[int]:
    """All occurrences including overlapping ones, ascending."""
    hits: list[int] = []
    pos = hay.find(needle)
    while pos != -1:
        hits.append(pos)
        pos = hay.find(needle, pos + 1)
    return hits


def validate_findings(findings: object) -> list[tuple[str, str, str]]:
    """R1-R5: check ALL findings before any resolution (defence in depth behind
    the validation chain V01-V12). Returns (type, raw_quote, normalized_quote)."""
    if not isinstance(findings, list):
        raise Block(INVALID_OUTPUT, "FINDINGS_NOT_A_LIST")
    if len(findings) >= MAX_FINDINGS:
        raise Block(INCOMPLETE_COVERAGE, "FINDINGS_LIMIT_REACHED")
    checked: list[tuple[str, str, str]] = []
    seen: dict[str, str] = {}
    for idx, f in enumerate(findings):
        if not isinstance(f, dict) or set(f) != ALLOWED_KEYS:
            raise Block(INVALID_OUTPUT, "FINDING_SHAPE", idx)
        ftype, quote = f["type"], f["quote"]
        if not isinstance(ftype, str) or ftype not in ALLOWED_TYPES:
            raise Block(INVALID_OUTPUT, "TYPE_UNKNOWN", idx)
        if not isinstance(quote, str):
            raise Block(INVALID_OUTPUT, "QUOTE_NOT_A_STRING", idx)
        if len(quote) == 0:
            raise Block(INVALID_OUTPUT, "QUOTE_EMPTY", idx)
        if len(quote) > MAX_QUOTE_CP:
            raise Block(INVALID_OUTPUT, "QUOTE_TOO_LONG", idx)
        if len(quote) == MAX_QUOTE_CP:
            raise Block(INCOMPLETE_COVERAGE, "QUOTE_LIMIT_REACHED", idx)
        norm = normalize_quote(quote)
        if len(norm) < MIN_QUOTE_CP or not any(c.isalnum() for c in norm):
            raise Block(INVALID_OUTPUT, "QUOTE_TOO_SHORT", idx)
        if quote in seen:
            detail = "ENTITY_DUPLICATE" if seen[quote] == ftype else "ENTITY_CONFLICT"
            raise Block(INVALID_OUTPUT, detail, idx)
        seen[quote] = ftype
        checked.append((ftype, quote, norm))
    return checked


def stage_view(text: str, stage: int) -> str:
    """Stage-specific normal form of an arbitrary slice (used for the round trip)."""
    view = build_analysis(text).text
    if stage >= 2:
        view = build_ws(view).text
    if stage >= 3:
        view = build_casefold(view).text
    return view


def in_word(original: str, s: int, e: int) -> bool:
    left = s > 0 and original[s - 1].isalnum() and original[s].isalnum()
    right = e < len(original) and original[e - 1].isalnum() and original[e].isalnum()
    return left or right


def resolve(original: str, findings: object) -> dict:
    """Total function. Returns {"status": "complete", "detections", "stats"} or
    {"status": "incomplete", "code", "detail", "finding_index", "detections": []}."""
    try:
        checked = validate_findings(findings)
        la = build_analysis(original)
        lw = build_ws(la.text)
        lc = build_casefold(lw.text)
        spans: dict[tuple[int, int], set[str]] = {}
        stats: list[dict] = []
        for idx, (ftype, raw, norm) in enumerate(checked):
            try:
                ladder = (
                    (1, raw, la.text, (la,)),
                    (2, norm, lw.text, (lw, la)),
                    (3, norm.casefold(), lc.text, (lc, lw, la)),
                )
                first_stage = 0
                mapped: set[tuple[int, int]] = set()
                for stage, needle, hay, chain in ladder:  # R7, R9: union of all stages
                    for pos in find_all(hay, needle):
                        s, e = pos, pos + len(needle)
                        for layer in chain:
                            s, e = layer.to_source(s, e)
                        if not (0 <= s < e <= len(original)):
                            raise Block(UNRESOLVABLE_SPAN, "MAP_RANGE")
                        if needle not in stage_view(original[s:e], stage):
                            raise Block(UNRESOLVABLE_SPAN, "ROUNDTRIP_MISMATCH")
                        mapped.add((s, e))
                        first_stage = first_stage or stage
                if not mapped:  # R8: hallucinated or altered quote
                    raise Block(UNRESOLVABLE_SPAN, "QUOTE_NOT_FOUND")
                merged: list[tuple[int, int]] = []
                for s, e in sorted(mapped):  # R10: merge strictly overlapping only
                    if merged and s < merged[-1][1]:
                        merged[-1] = (merged[-1][0], max(merged[-1][1], e))
                    else:
                        merged.append((s, e))
                if len(merged) > MAX_OCCURRENCES:  # R11
                    raise Block(UNRESOLVABLE_SPAN, "TOO_MANY_OCCURRENCES")
                for s, e in merged:
                    spans.setdefault((s, e), set()).add(ftype)
                stats.append(
                    {
                        "finding_index": idx,
                        "stage": first_stage,
                        "spans": len(merged),
                        "in_word": sum(1 for s, e in merged if in_word(original, s, e)),
                    }
                )
            except Block as b:
                if b.finding_index is None:
                    b.finding_index = idx
                raise
        for types in spans.values():  # R13
            if len(types) > 1:
                raise Block(INVALID_OUTPUT, "CONFLICTING_TYPES")
        detections = [
            {"type": next(iter(t)), "start": s, "end": e} for (s, e), t in sorted(spans.items())
        ]
        return {"status": "complete", "detections": detections, "stats": stats}
    except Block as b:
        return {
            "status": "incomplete",
            "code": b.code,
            "detail": b.detail,
            "finding_index": b.finding_index,
            "detections": [],
        }


# --- Test vector runner --------------------------------------------------------
def iban_ok(s: str) -> bool:
    c = "".join(s.split()).upper()
    if not c.isalnum() or len(c) < 15:
        return False
    r = c[4:] + c[:4]
    return int("".join(str(int(ch, 36)) for ch in r)) % 97 == 1


def ahv_ok(s: str) -> bool:
    d = [int(ch) for ch in s if ch.isdigit()]
    if len(d) != 13 or d[:3] != [7, 5, 6]:
        return False
    total = sum(x * (3 if k % 2 else 1) for k, x in enumerate(d[:12]))
    return (10 - total % 10) % 10 == d[12]


def join_parts(obj: dict, key: str) -> str:
    return "".join(obj[key + "_parts"]) if key + "_parts" in obj else obj[key]


def run(path: str) -> int:
    total = failed = 0
    by_status = {"complete": 0, "incomplete": 0}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            v = json.loads(line)
            total += 1
            text = join_parts(v, "text")
            findings = v["findings"]
            if isinstance(findings, list):
                findings = [
                    {"type": f["type"], "quote": join_parts(f, "quote")}
                    if isinstance(f, dict) and "quote_parts" in f
                    else {"type": f["type"], "quote": "x" * f["quote_gen"]}
                    if isinstance(f, dict) and "quote_gen" in f
                    else f
                    for f in findings
                ]
            res = resolve(text, findings)
            again = resolve(text, findings)  # determinism: identical on repetition
            problems: list[str] = []
            if res != again:
                problems.append("non-deterministic")
            if res["status"] != v["expect_status"]:
                problems.append("status")
            if res["detections"] != v["expect"]:
                problems.append("spans")
            if v["expect_status"] == "incomplete":
                if res.get("code") != v.get("expect_code"):
                    problems.append("code")
                if res.get("detail") != v.get("expect_detail"):
                    problems.append("detail")
            elif "expect_stages" in v and [s["stage"] for s in res.get("stats", [])] != v["expect_stages"]:
                problems.append("stages")
            for d in v["expect"]:
                chunk = text[d["start"] : d["end"]]
                if "iban" in v["tags"] and d["type"] == "FINANCIAL" and not iban_ok(chunk):
                    problems.append("iban-checksum")
                if "ahv" in v["tags"] and d["type"] == "CH_ID" and not ahv_ok(chunk):
                    problems.append("ahv-checksum")
            by_status[v["expect_status"]] += 1
            if problems:
                failed += 1
            # Output carries ids, codes and counters only, never text (R16).
            print(f"{'FAIL' if problems else 'ok  '} {v['id']:<4} {res['status']:<10} "
                  f"{res.get('code', '-'):<20} {res.get('detail', '-'):<24} "
                  f"spans={len(res['detections'])}" + (f"  <- {','.join(problems)}" if problems else ""))
    print(f"vectors={total} passed={total - failed} failed={failed} "
          f"expect_complete={by_status['complete']} expect_incomplete={by_status['incomplete']}")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(run(sys.argv[1]))
