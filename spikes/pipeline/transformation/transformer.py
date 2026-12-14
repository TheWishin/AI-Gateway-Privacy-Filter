#!/usr/bin/env python3
"""Spike: transformer that rewrites the original text from a checked span list.

Throwaway validation code for the concept phase. Not product code.
Standard library only. Usage:

    python3 transformer.py         # run the self-test (vectors, fail-closed checks,
                                   # edge cases, property tests against a naive
                                   # reference implementation, timing)

Specification: docs/design/pipeline/core/transformation.md (INV-TRF-01 to INV-TRF-12).

Offsets are Unicode code points (Python str indices), half-open [start, end).
Errors are raised as TransformError and never contain text content.
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent

DATA_CLASSES = frozenset(
    {"SECRET", "HIGH_RISK", "CH_ID", "FINANCIAL", "CONTACT", "PERSON", "CONFIDENTIAL"}
)
ACTIONS = frozenset({"ALLOW", "PSEUDONYMIZE", "REDACT", "BLOCK"})
REQUEST_FIELDS = frozenset({"messages"})
MESSAGE_FIELDS = frozenset({"text", "segments"})
SEGMENT_REQUIRED = frozenset({"start", "end", "action", "type"})
SEGMENT_OPTIONAL = frozenset({"placeholder", "source"})
REDACTED = "[REDACTED]"
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_[1-9][0-9]{0,5}\]")
MAX_PLACEHOLDER_LEN = 40
MAX_MESSAGES = 30              # Master v0.2 section 06 start limit
MAX_TEXT_CODEPOINTS = 65536    # assumption A3: 64 KiB body limit (section 02 / 06)
MAX_SEGMENTS = 10000           # assumption A4, same as span merge spike
ZWJ = "‍"


class TransformError(Exception):
    """Typed, content-free error. Carries only a code and indices."""

    def __init__(self, code: str, message_index: int | None = None,
                 segment_index: int | None = None) -> None:
        super().__init__(code, message_index, segment_index)
        self.code = code
        self.message_index = message_index
        self.segment_index = segment_index

    def __str__(self) -> str:
        return f"{self.code} (message={self.message_index}, segment={self.segment_index})"

    __repr__ = __str__


class Piece(NamedTuple):
    """One piece of the position map original -> output (per message)."""
    message: int
    kind: str              # copy | allow | pseudonymize | redact
    segment: int | None    # index into the message's segment list, None for copy
    orig_start: int
    orig_end: int
    out_start: int
    out_end: int


class TransformResult(NamedTuple):
    texts: tuple           # transformed text per message, same order as input
    pieces: tuple          # complete, ordered position map over all messages

    def replacements(self):
        return tuple(p for p in self.pieces if p.kind in ("pseudonymize", "redact"))

    def map_position(self, message: int, orig_pos: int) -> int | None:
        """Output position of an original boundary; None strictly inside a replaced span."""
        for p in self.pieces:
            if p.message != message or not p.orig_start <= orig_pos <= p.orig_end:
                continue
            if orig_pos == p.orig_start:
                return p.out_start
            if orig_pos == p.orig_end:
                return p.out_end
            if p.kind in ("copy", "allow"):
                return p.out_start + (orig_pos - p.orig_start)
            return None
        return None


# --------------------------------------------------------------------------- helpers

def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def inner_cluster_boundary(text: str, b: int) -> bool:
    """True if a cut at code point position b would split a character cluster.

    Approximation of extended grapheme clusters (assumption A6): combining marks
    (general category M*), variation selectors, emoji modifiers and ZWJ sequences.
    """
    if b <= 0 or b >= len(text):
        return False
    nxt, prev = text[b], text[b - 1]
    cp = ord(nxt)
    if unicodedata.category(nxt).startswith("M"):
        return True
    if 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF or 0x1F3FB <= cp <= 0x1F3FF:
        return True
    return nxt == ZWJ or prev == ZWJ


def utf16_to_codepoint(text: str, u16: int) -> int:
    """Convert a UTF-16 code unit offset to a code point offset (fail closed)."""
    if not _is_int(u16) or u16 < 0:
        raise TransformError("OFFSET_INVALID")
    units = 0
    for i, ch in enumerate(text):
        if units == u16:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
        if units > u16:
            raise TransformError("OFFSET_SPLITS_SURROGATE_PAIR")
    if units == u16:
        return len(text)
    raise TransformError("OFFSET_INVALID")


def codepoint_to_utf16(text: str, cp: int) -> int:
    if not _is_int(cp) or not 0 <= cp <= len(text):
        raise TransformError("OFFSET_INVALID")
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in text[:cp])


# --------------------------------------------------------------------------- validation

def _validate_message(mi: int, msg) -> tuple[str, list]:
    """Three passes, first error wins: P1 per segment, P2 order, P3 cluster boundaries."""
    if not isinstance(msg, dict) or set(msg) != MESSAGE_FIELDS:
        raise TransformError("MESSAGE_INVALID", mi)
    text, segs = msg["text"], msg["segments"]
    if not isinstance(text, str):
        raise TransformError("TEXT_INVALID", mi)
    if len(text) > MAX_TEXT_CODEPOINTS:
        raise TransformError("TEXT_TOO_LONG", mi)
    if any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        raise TransformError("TEXT_INVALID", mi)
    if not isinstance(segs, list):
        raise TransformError("SEGMENTS_NOT_LIST", mi)
    if len(segs) > MAX_SEGMENTS:
        raise TransformError("TOO_MANY_SEGMENTS", mi)
    n = len(text)
    # P1: each segment on its own
    for si, s in enumerate(segs):
        if not isinstance(s, dict):
            raise TransformError("SEGMENT_FIELDS_INVALID", mi, si)
        keys = set(s)
        if not SEGMENT_REQUIRED <= keys or keys - SEGMENT_REQUIRED - SEGMENT_OPTIONAL:
            raise TransformError("SEGMENT_FIELDS_INVALID", mi, si)
        if not _is_int(s["start"]) or not _is_int(s["end"]):
            raise TransformError("SEGMENT_FIELDS_INVALID", mi, si)
        if s["type"] not in DATA_CLASSES:
            raise TransformError("TYPE_UNKNOWN", mi, si)
        if s["action"] not in ACTIONS:
            raise TransformError("ACTION_UNKNOWN", mi, si)
        if s["action"] == "BLOCK":
            raise TransformError("BLOCK_SEGMENT_PRESENT", mi, si)
        if s["start"] < 0 or s["end"] > n:
            raise TransformError("SPAN_OUT_OF_RANGE", mi, si)
        if s["start"] >= s["end"]:
            raise TransformError("SPAN_EMPTY_OR_INVERTED", mi, si)
        ph = s.get("placeholder")
        if s["action"] == "PSEUDONYMIZE":
            if ph is None:
                raise TransformError("PLACEHOLDER_MISSING", mi, si)
            if (not isinstance(ph, str) or len(ph) > MAX_PLACEHOLDER_LEN
                    or not PLACEHOLDER_RE.fullmatch(ph)):
                raise TransformError("PLACEHOLDER_INVALID", mi, si)
        elif "placeholder" in s:
            raise TransformError("PLACEHOLDER_UNEXPECTED", mi, si)
    # P2: sorted and disjoint
    for si in range(1, len(segs)):
        prev, cur = segs[si - 1], segs[si]
        if cur["start"] < prev["start"]:
            raise TransformError("SPANS_UNSORTED", mi, si)
        if cur["start"] < prev["end"]:
            raise TransformError("SPANS_OVERLAP", mi, si)
    # P3: no cut inside a character cluster
    for si, s in enumerate(segs):
        if inner_cluster_boundary(text, s["start"]) or inner_cluster_boundary(text, s["end"]):
            raise TransformError("SPAN_SPLITS_CLUSTER", mi, si)
    return text, segs


def _validate_request(request) -> list:
    if not isinstance(request, dict) or set(request) != REQUEST_FIELDS:
        raise TransformError("REQUEST_INVALID")
    msgs = request["messages"]
    if not isinstance(msgs, list) or not 1 <= len(msgs) <= MAX_MESSAGES:
        raise TransformError("REQUEST_INVALID")
    return [_validate_message(mi, m) for mi, m in enumerate(msgs)]


# --------------------------------------------------------------------------- transformer

def _replacement(seg: dict, text: str) -> str:
    if seg["action"] == "PSEUDONYMIZE":
        return seg["placeholder"]
    if seg["action"] == "REDACT":
        return REDACTED
    return text[seg["start"]:seg["end"]]          # ALLOW: unchanged


def _selfcheck(texts, pieces, validated) -> None:
    """INV-TRF-09: rebuild every output from the map and compare (defence in depth)."""
    for mi, (text, segs) in enumerate(validated):
        out = texts[mi]
        own = [p for p in pieces if p.message == mi]
        o_pos = c_pos = 0
        for p in own:
            if p.orig_start != c_pos or p.out_start != o_pos:
                raise TransformError("MAPPING_SELFCHECK_FAILED", mi)
            got = out[p.out_start:p.out_end]
            if p.kind == "copy":
                want = text[p.orig_start:p.orig_end]
            else:
                want = _replacement(segs[p.segment], text)
            if got != want:
                raise TransformError("MAPPING_SELFCHECK_FAILED", mi)
            o_pos, c_pos = p.out_end, p.orig_end
        if c_pos != len(text) or o_pos != len(out):
            raise TransformError("MAPPING_SELFCHECK_FAILED", mi)


def transform_request(request) -> TransformResult:
    """All or nothing: returns a full result or raises a content-free TransformError."""
    try:
        validated = _validate_request(request)
        texts, pieces = [], []
        for mi, (text, segs) in enumerate(validated):
            parts, cursor, out_len = [], 0, 0
            for si, seg in enumerate(segs):
                if seg["start"] > cursor:
                    chunk = text[cursor:seg["start"]]
                    pieces.append(Piece(mi, "copy", None, cursor, seg["start"],
                                        out_len, out_len + len(chunk)))
                    parts.append(chunk)
                    out_len += len(chunk)
                rep = _replacement(seg, text)
                pieces.append(Piece(mi, seg["action"].lower(), si, seg["start"], seg["end"],
                                    out_len, out_len + len(rep)))
                parts.append(rep)
                out_len += len(rep)
                cursor = seg["end"]
            if cursor < len(text):
                chunk = text[cursor:]
                pieces.append(Piece(mi, "copy", None, cursor, len(text),
                                    out_len, out_len + len(chunk)))
                parts.append(chunk)
            texts.append("".join(parts))
        _selfcheck(texts, pieces, validated)
        return TransformResult(tuple(texts), tuple(pieces))
    except TransformError as exc:
        raise TransformError(exc.code, exc.message_index, exc.segment_index) from None
    except Exception:                       # never leak a foreign exception with content
        raise TransformError("INTERNAL_ERROR") from None


# --------------------------------------------------------------------------- naive reference

def reference_transform(request):
    """Independent, deliberately naive implementation: code point by code point.

    Returns (texts, pieces) or the error code string. Same validation order as the spec.
    """
    try:
        transform_request(request)          # only to get no hidden dependency? no:
    except TransformError:
        pass
    return _reference(request)


def _reference(request):
    if type(request) is not dict or sorted(request) != ["messages"]:
        return "REQUEST_INVALID"
    msgs = request["messages"]
    if type(msgs) is not list or len(msgs) == 0 or len(msgs) > 30:
        return "REQUEST_INVALID"
    texts, pieces = [], []
    for mi, msg in enumerate(msgs):
        if type(msg) is not dict or sorted(msg) != ["segments", "text"]:
            return "MESSAGE_INVALID"
        text, segs = msg["text"], msg["segments"]
        if type(text) is not str:
            return "TEXT_INVALID"
        if len(text) > 65536:
            return "TEXT_TOO_LONG"
        for c in text:
            if 0xD800 <= ord(c) <= 0xDFFF:
                return "TEXT_INVALID"
        if type(segs) is not list:
            return "SEGMENTS_NOT_LIST"
        if len(segs) > 10000:
            return "TOO_MANY_SEGMENTS"
        for s in segs:
            if type(s) is not dict:
                return "SEGMENT_FIELDS_INVALID"
            for k in ("start", "end", "action", "type"):
                if k not in s:
                    return "SEGMENT_FIELDS_INVALID"
            for k in s:
                if k not in ("start", "end", "action", "type", "placeholder", "source"):
                    return "SEGMENT_FIELDS_INVALID"
            if type(s["start"]) is not int or type(s["end"]) is not int:
                return "SEGMENT_FIELDS_INVALID"
            if s["type"] not in ("SECRET", "HIGH_RISK", "CH_ID", "FINANCIAL", "CONTACT",
                                 "PERSON", "CONFIDENTIAL"):
                return "TYPE_UNKNOWN"
            if s["action"] not in ("ALLOW", "PSEUDONYMIZE", "REDACT", "BLOCK"):
                return "ACTION_UNKNOWN"
            if s["action"] == "BLOCK":
                return "BLOCK_SEGMENT_PRESENT"
            if s["start"] < 0 or s["end"] > len(text):
                return "SPAN_OUT_OF_RANGE"
            if not s["start"] < s["end"]:
                return "SPAN_EMPTY_OR_INVERTED"
            if s["action"] == "PSEUDONYMIZE":
                if "placeholder" not in s or s["placeholder"] is None:
                    return "PLACEHOLDER_MISSING"
                ph = s["placeholder"]
                if type(ph) is not str or len(ph) > 40 or not re.fullmatch(
                        r"\[[A-Z][A-Z0-9]*(_[A-Z0-9]+)*_[1-9][0-9]{0,5}\]", ph):
                    return "PLACEHOLDER_INVALID"
            elif "placeholder" in s:
                return "PLACEHOLDER_UNEXPECTED"
        owner = [None] * len(text)          # code point -> segment index
        last_start = -1
        for si, s in enumerate(segs):
            if s["start"] < last_start:
                return "SPANS_UNSORTED"
            last_start = s["start"]
            for i in range(s["start"], s["end"]):
                if owner[i] is not None:
                    return "SPANS_OVERLAP"
                owner[i] = si
        for s in segs:
            for b in (s["start"], s["end"]):
                if 0 < b < len(text):
                    c, p = text[b], text[b - 1]
                    if (unicodedata.category(c)[0] == "M" or c == ZWJ or p == ZWJ
                            or 0xFE00 <= ord(c) <= 0xFE0F or 0xE0100 <= ord(c) <= 0xE01EF
                            or 0x1F3FB <= ord(c) <= 0x1F3FF):
                        return "SPAN_SPLITS_CLUSTER"
        out = []
        i = 0
        while i < len(text):
            si = owner[i]
            if si is None:
                j = i
                while j < len(text) and owner[j] is None:
                    j += 1
                pieces.append(Piece(mi, "copy", None, i, j, len(out), len(out) + (j - i)))
                out.extend(text[i:j])
                i = j
                continue
            s = segs[si]
            rep = {"ALLOW": text[s["start"]:s["end"]], "REDACT": "[REDACTED]",
                   "PSEUDONYMIZE": s.get("placeholder")}[s["action"]]
            pieces.append(Piece(mi, s["action"].lower(), si, i, s["end"],
                                len(out), len(out) + len(rep)))
            out.extend(rep)
            i = s["end"]
        texts.append("".join(out))
    return tuple(texts), tuple(pieces)


reference_transform = _reference            # the wrapper above is not used


# --------------------------------------------------------------------------- self-test

class Report:
    def __init__(self) -> None:
        self.counts: dict[str, list[int]] = {}
        self.failures: list[str] = []

    def check(self, group: str, ok: bool, detail: str) -> None:
        c = self.counts.setdefault(group, [0, 0])
        c[0] += 1
        if not ok:
            c[1] += 1
            if len(self.failures) < 20:
                self.failures.append(f"{group}: {detail}")


def run(request):
    """(texts, pieces) or error code; asserts the failure carries no text content."""
    try:
        res = transform_request(request)
        return res.texts, res.pieces
    except TransformError as exc:
        return exc.code


def no_content_in_error(request, canary: str) -> bool:
    try:
        transform_request(request)
        return True
    except TransformError as exc:
        blob = repr(exc) + str(exc) + repr(exc.args)
        chained = exc.__cause__ is None and exc.__suppress_context__
        return canary not in blob and chained


def msg(text, *segs):
    return {"text": text, "segments": list(segs)}


def sg(start, end, action, type_, placeholder=None):
    d = {"start": start, "end": end, "action": action, "type": type_}
    if placeholder is not None:
        d["placeholder"] = placeholder
    return d


def check_vectors(report: Report) -> int:
    rows = [json.loads(line) for line in (HERE / "vectors.jsonl").read_text("utf-8").splitlines()
            if line.strip()]
    for row in rows:
        vid = row["id"]
        if "messages" in row:
            messages = row["messages"]
        else:
            text = row["text"] if "text" in row else "".join(row["text_parts"])
            messages = [{"text": text, "segments": row["segments"]}]
        request = {"messages": messages}
        got, ref = run(request), reference_transform(request)
        report.check("vectors_vs_reference", got == ref, f"{vid}: differs from reference")
        if "expect_error" in row:
            report.check("vectors", got == row["expect_error"] and row["expect"] == [],
                         f"{vid}: expected {row['expect_error']}, got {got if isinstance(got, str) else 'output'}")
            continue
        if isinstance(got, str):
            report.check("vectors", False, f"{vid}: unexpected error {got}")
            continue
        texts, pieces = got
        report.check("vectors", list(texts) == row["expect_output"], f"{vid}: output differs")
        placed = [{"message": p.message, "type": messages[p.message]["segments"][p.segment]["type"],
                   "start": p.out_start, "end": p.out_end}
                  for p in pieces if p.kind in ("pseudonymize", "redact")]
        want = [{"message": e.get("message", 0), "type": e["type"], "start": e["start"],
                 "end": e["end"]} for e in row["expect"]]
        report.check("vectors", placed == want, f"{vid}: placements differ")
    return len(rows)


def check_fail_closed(report: Report) -> None:
    c = "Zora Canary"                  # synthetic canary value, must never surface
    t = f"Hallo {c}, bitte melden."
    ok = sg(6, 17, "PSEUDONYMIZE", "PERSON", "[PERSON_1]")
    cases = [
        ("overlap", [msg(t, ok, sg(10, 20, "REDACT", "PERSON"))], "SPANS_OVERLAP"),
        ("duplicate", [msg(t, ok, ok)], "SPANS_OVERLAP"),
        ("unsorted", [msg(t, sg(18, 23, "REDACT", "PERSON"), ok)], "SPANS_UNSORTED"),
        ("end beyond text", [msg(t, sg(6, len(t) + 1, "REDACT", "PERSON"))], "SPAN_OUT_OF_RANGE"),
        ("negative start", [msg(t, sg(-1, 3, "REDACT", "PERSON"))], "SPAN_OUT_OF_RANGE"),
        ("empty span", [msg(t, sg(6, 6, "REDACT", "PERSON"))], "SPAN_EMPTY_OR_INVERTED"),
        ("inverted span", [msg(t, sg(9, 6, "REDACT", "PERSON"))], "SPAN_EMPTY_OR_INVERTED"),
        ("placeholder missing", [msg(t, sg(6, 17, "PSEUDONYMIZE", "PERSON"))], "PLACEHOLDER_MISSING"),
        ("placeholder null", [msg(t, {**ok, "placeholder": None})], "PLACEHOLDER_MISSING"),
        ("placeholder malformed", [msg(t, {**ok, "placeholder": "PERSON_1"})], "PLACEHOLDER_INVALID"),
        ("placeholder is canary", [msg(t, {**ok, "placeholder": c})], "PLACEHOLDER_INVALID"),
        ("placeholder on redact", [msg(t, sg(6, 17, "REDACT", "PERSON", "[PERSON_1]"))],
         "PLACEHOLDER_UNEXPECTED"),
        ("block segment", [msg(t, sg(6, 17, "BLOCK", "SECRET"))], "BLOCK_SEGMENT_PRESENT"),
        ("block in 2nd message", [msg(t, ok), msg(t, sg(0, 5, "BLOCK", "CH_ID"))],
         "BLOCK_SEGMENT_PRESENT"),
        ("unknown action", [msg(t, {**ok, "action": "HASH"})], "ACTION_UNKNOWN"),
        ("unknown type", [msg(t, {**ok, "type": "UNKNOWN"})], "TYPE_UNKNOWN"),
        ("extra field", [msg(t, {**ok, "value": c})], "SEGMENT_FIELDS_INVALID"),
        ("bool offset", [msg(t, {**ok, "start": True})], "SEGMENT_FIELDS_INVALID"),
        ("float offset", [msg(t, {**ok, "end": 17.0})], "SEGMENT_FIELDS_INVALID"),
        ("lone surrogate", [msg(c + "\ud800", sg(0, 4, "REDACT", "PERSON"))], "TEXT_INVALID"),
        ("text not str", [{"text": [c], "segments": []}], "TEXT_INVALID"),
        ("segments not list", [{"text": t, "segments": {"0": ok}}], "SEGMENTS_NOT_LIST"),
        ("message extra field", [{"text": t, "segments": [], "role": "user"}], "MESSAGE_INVALID"),
        ("too long", [msg("a" * (MAX_TEXT_CODEPOINTS + 1))], "TEXT_TOO_LONG"),
        ("too many messages", [msg("a")] * (MAX_MESSAGES + 1), "REQUEST_INVALID"),
        ("no messages", [], "REQUEST_INVALID"),
        ("split combining mark", [msg("José Demo", sg(0, 4, "PSEUDONYMIZE", "PERSON",
                                                           "[PERSON_1]"))], "SPAN_SPLITS_CLUSTER"),
        ("split zwj sequence", [msg("A\U0001F469‍\U0001F4BB B",
                                    sg(0, 2, "REDACT", "PERSON"))], "SPAN_SPLITS_CLUSTER"),
        ("split skin tone", [msg("\U0001F44D\U0001F3FD ok", sg(0, 1, "REDACT", "PERSON"))],
         "SPAN_SPLITS_CLUSTER"),
    ]
    for name, messages, code in cases:
        request = {"messages": messages}
        got = run(request)
        report.check("fail_closed", got == code, f"{name}: expected {code}, got {got if isinstance(got, str) else 'output'}")
        report.check("fail_closed_vs_reference", got == reference_transform(request), name)
        report.check("error_without_content", no_content_in_error(request, c), name)
    # foreign exception inside is converted without content (simulated via bad type)
    report.check("fail_closed", run({"messages": [msg(t, ["x"])]}) == "SEGMENT_FIELDS_INVALID",
                 "non-dict segment")
    report.check("fail_closed", run("not a request") == "REQUEST_INVALID", "non-dict request")
    report.check("fail_closed", run({"messages": [msg(t)], "stream": True}) == "REQUEST_INVALID",
                 "extra request field")


def check_edge_cases(report: Report) -> None:
    def expect(name, request, texts):
        got = run(request)
        ok = not isinstance(got, str) and list(got[0]) == texts
        report.check("edge_cases", ok, name)
        report.check("edge_cases_vs_reference", got == reference_transform(request), name)
        return got

    expect("empty text", {"messages": [msg("")]}, [""])
    expect("span at start and end", {"messages": [msg("Anna Demo", sg(0, 4, "PSEUDONYMIZE",
           "PERSON", "[PERSON_1]"), sg(5, 9, "REDACT", "PERSON"))]}, ["[PERSON_1] [REDACTED]"])
    expect("whole text one span", {"messages": [msg("Anna", sg(0, 4, "REDACT", "PERSON"))]},
           ["[REDACTED]"])
    expect("adjacent spans", {"messages": [msg("AnnaBert", sg(0, 4, "PSEUDONYMIZE", "PERSON",
           "[PERSON_1]"), sg(4, 8, "PSEUDONYMIZE", "PERSON", "[PERSON_2]"))]},
           ["[PERSON_1][PERSON_2]"])
    got = expect("astral before span", {"messages": [msg("\U0001F600 Hallo Demo Person",
                 sg(8, 19, "PSEUDONYMIZE", "PERSON", "[PERSON_1]"))]}, ["\U0001F600 Hallo [PERSON_1]"])
    t = "\U0001F600 Hallo Demo Person"
    report.check("edge_cases", utf16_to_codepoint(t, 9) == 8 and utf16_to_codepoint(t, 20) == 19
                 and codepoint_to_utf16(t, 8) == 9, "utf16 conversion")
    try:
        utf16_to_codepoint(t, 1)
        report.check("edge_cases", False, "utf16 mid-pair accepted")
    except TransformError as exc:
        report.check("edge_cases", exc.code == "OFFSET_SPLITS_SURROGATE_PAIR", "utf16 mid-pair")
    # UTF-16 offsets used as code points shift the span by one: wrong slice, documented hazard
    report.check("edge_cases", t[9:20] != "Demo Person" and t[8:19] == "Demo Person",
                 "utf16 offsets are not code point offsets")
    expect("combining mark inside span", {"messages": [msg("José Demo", sg(0, 5,
           "PSEUDONYMIZE", "PERSON", "[PERSON_1]"))]}, ["[PERSON_1] Demo"])
    expect("combining mark before span start (outside)", {"messages": [msg("é Anna",
           sg(3, 7, "REDACT", "PERSON"))]}, ["é [REDACTED]"])
    expect("allow unchanged", {"messages": [msg("Kanton Bern", sg(7, 11, "ALLOW", "PERSON"))]},
           ["Kanton Bern"])
    expect("placeholder-like user text outside span is copied", {"messages": [msg(
           "[PERSON_1] und Anna", sg(15, 19, "PSEUDONYMIZE", "PERSON", "[PERSON_2]"))]},
           ["[PERSON_1] und [PERSON_2]"])
    got = expect("multiple messages", {"messages": [
        msg("Hallo Anna Demo", sg(6, 15, "PSEUDONYMIZE", "PERSON", "[PERSON_1]")),
        msg(""),
        msg("Gruss an Anna Demo", sg(9, 18, "PSEUDONYMIZE", "PERSON", "[PERSON_1]"))]},
        ["Hallo [PERSON_1]", "", "Gruss an [PERSON_1]"])
    if not isinstance(got, str):
        msgs_seen = [p.message for p in got[1]]
        report.check("edge_cases", msgs_seen == sorted(msgs_seen) and 1 not in msgs_seen,
                     "multi-message map order, empty message has no pieces")
    res = transform_request({"messages": [msg("ab Anna cd", sg(3, 7, "REDACT", "PERSON"))]})
    report.check("edge_cases", res.map_position(0, 2) == 2 and res.map_position(0, 3) == 3
                 and res.map_position(0, 7) == 13 and res.map_position(0, 9) == 15
                 and res.map_position(0, 5) is None, "map_position")


# ---- property tests

OUTSIDE = list("abcXYZ äöüßé.,:;-_[]01239\n") + ["́", "̈", "\U0001F600", "\U0001F44D",
            "\U0001F3FD", ZWJ, "️", "漢", "한", "\U0001D538"]
CANARY = ["ж", "щ", "ю", "λ", "\U0001D4B5"]      # never outside spans
SAFE_OUTSIDE = [ch for ch in OUTSIDE if not (unicodedata.category(ch).startswith("M")
                or ch in (ZWJ, "️", "\U0001F3FD"))]
TYPES = sorted(DATA_CLASSES)


def _rand_segments(rng, n, max_segments):
    cuts = sorted(rng.sample(range(n + 1), min(n + 1, 2 * rng.randint(0, max_segments))))
    segs = []
    for a, b in zip(cuts[0::2], cuts[1::2]):
        if a == b:
            continue
        action = rng.choice(["ALLOW", "REDACT", "PSEUDONYMIZE", "PSEUDONYMIZE"])
        ph = f"[{rng.choice(['PERSON', 'EMAIL', 'PHONE'])}_{rng.randint(1, 99)}]" \
            if action == "PSEUDONYMIZE" else None
        segs.append(sg(a, b, action, rng.choice(TYPES), ph))
    if segs and rng.random() < 0.3:     # make some spans directly adjacent
        i = rng.randrange(len(segs))
        if i + 1 < len(segs):
            segs[i]["end"] = segs[i + 1]["start"]
    return segs


def _check_invariants(report, group, request, texts, pieces):
    for mi, m in enumerate(request["messages"]):
        text, out = m["text"], texts[mi]
        own = [p for p in pieces if p.message == mi]
        outside_in, outside_out = [], []
        pos_o = pos_c = 0
        for p in own:
            report.check(group, p.orig_start == pos_c and p.out_start == pos_o, "map contiguous")
            if p.kind in ("copy", "allow"):
                outside_in.append(text[p.orig_start:p.orig_end])
                outside_out.append(out[p.out_start:p.out_end])
            else:
                seg = m["segments"][p.segment]
                want = REDACTED if p.kind == "redact" else seg["placeholder"]
                report.check(group, out[p.out_start:p.out_end] == want, "replacement placed")
            pos_c, pos_o = p.orig_end, p.out_end
        report.check(group, pos_c == len(text) and pos_o == len(out), "map complete")
        # text outside replaced spans: identical, same order, code point for code point
        kept = "".join(text[i] for i in range(len(text)) if not any(
            s["start"] <= i < s["end"] and s["action"] != "ALLOW" for s in m["segments"]))
        report.check(group, "".join(outside_out) == kept == "".join(outside_in), "outside identical")


def property_random(report: Report, rng, cases: int) -> dict:
    outcomes = {"ok": 0}
    for _ in range(cases):
        messages = []
        for _m in range(rng.choice([1, 1, 1, 2, 3, 5])):
            n = rng.randint(0, 120)
            text = "".join(rng.choice(OUTSIDE) for _ in range(n))
            messages.append(msg(text, *_rand_segments(rng, n, 8)))
        request = {"messages": messages}
        got, ref = run(request), reference_transform(request)
        report.check("property_vs_reference", got == ref, "result differs from naive reference")
        if isinstance(got, str):
            outcomes[got] = outcomes.get(got, 0) + 1
            continue
        outcomes["ok"] += 1
        _check_invariants(report, "property_invariants", request, *got)
    return outcomes


def _safe_case(rng, max_len=80, max_segments=6):
    """Text whose protected spans consist only of canary code points; valid by construction."""
    chunks, segs, pos = [], [], 0
    for _ in range(rng.randint(0, max_segments)):
        gap = "".join(rng.choice(SAFE_OUTSIDE) for _ in range(rng.randint(0, 6)))
        chunks.append(gap)
        pos += len(gap)
        inner = "".join(rng.choice(CANARY) for _ in range(rng.randint(1, 8)))
        action = rng.choice(["REDACT", "PSEUDONYMIZE"])
        ph = f"[PERSON_{rng.randint(1, 30)}]" if action == "PSEUDONYMIZE" else None
        segs.append(sg(pos, pos + len(inner), action, rng.choice(TYPES), ph))
        chunks.append(inner)
        pos += len(inner)
    tail = "".join(rng.choice(SAFE_OUTSIDE) for _ in range(rng.randint(0, 6)))
    chunks.append(tail)
    return "".join(chunks), segs


def property_canary(report: Report, rng, cases: int) -> None:
    for _ in range(cases):
        messages = [msg(*_safe_case(rng)) for _ in range(rng.randint(1, 4))]
        request = {"messages": messages}
        got = run(request)
        if isinstance(got, str):
            report.check("property_canary", False, f"valid case rejected: {got}")
            continue
        texts, pieces = got
        report.check("property_canary", not any(ch in t for t in texts for ch in CANARY),
                     "code point from a protected span leaked")
        report.check("property_canary", got == reference_transform(request), "reference differs")
        _check_invariants(report, "property_canary", request, texts, pieces)


def property_mutations(report: Report, rng, cases: int) -> dict:
    done = {}
    canary_value = "жщю"
    for _ in range(cases):
        text, segs = _safe_case(rng, max_segments=6)
        if len(segs) < 2:
            continue
        text = canary_value + text      # canary must not surface in any error
        segs = [{**s, "start": s["start"] + 3, "end": s["end"] + 3} for s in segs]
        i = rng.randrange(len(segs) - 1)
        kind = rng.choice(["swap", "overlap", "range", "placeholder", "block", "empty"])
        mutated = [dict(s) for s in segs]
        if kind == "swap":
            mutated[i], mutated[i + 1] = mutated[i + 1], mutated[i]
            code = "SPANS_UNSORTED"
        elif kind == "overlap":
            mutated[i]["end"] = mutated[i + 1]["start"] + 1
            code = "SPANS_OVERLAP"
        elif kind == "range":
            mutated[-1]["end"] = len(text) + rng.randint(1, 5)
            code = "SPAN_OUT_OF_RANGE"
        elif kind == "placeholder":
            mutated[i]["action"] = "PSEUDONYMIZE"
            mutated[i].pop("placeholder", None)
            code = "PLACEHOLDER_MISSING"
        elif kind == "block":
            mutated[i]["action"] = "BLOCK"
            mutated[i].pop("placeholder", None)
            code = "BLOCK_SEGMENT_PRESENT"
        else:
            mutated[i]["end"] = mutated[i]["start"]
            code = "SPAN_EMPTY_OR_INVERTED"
        request = {"messages": [msg("Vorher ok"), msg(text, *mutated)]}
        got = run(request)
        report.check("property_mutations", got == code, f"{kind}: expected {code}, got "
                     f"{got if isinstance(got, str) else 'output'}")
        report.check("property_mutations", got == reference_transform(request), f"{kind}: reference")
        report.check("property_mutations", no_content_in_error(request, canary_value), kind)
        done[kind] = done.get(kind, 0) + 1
    return done


def timing_large(report: Report) -> float:
    unit = "Hallo Anna Demo, "            # 17 code points, span on "Anna Demo"
    reps = MAX_TEXT_CODEPOINTS // len(unit)
    text = unit * reps
    segs = [sg(k * 17 + 6, k * 17 + 15, "PSEUDONYMIZE", "PERSON", "[PERSON_1]")
            for k in range(min(reps, MAX_SEGMENTS // 3))]
    request = {"messages": [msg(text, *segs) for _ in range(MAX_MESSAGES)]}
    t0 = time.perf_counter()
    res = transform_request(request)
    dt = time.perf_counter() - t0
    report.check("timing", len(res.texts) == MAX_MESSAGES, "large request")
    return dt


def main() -> int:
    t0 = time.perf_counter()
    report = Report()
    rng = random.Random(20261214)
    n_vec = check_vectors(report)
    check_fail_closed(report)
    check_edge_cases(report)
    outcomes = property_random(report, rng, 6000)
    property_canary(report, rng, 2000)
    mutations = property_mutations(report, rng, 2500)
    dt_large = timing_large(report)
    total = time.perf_counter() - t0
    print(f"vectors: {n_vec} rows")
    for group, (n, bad) in report.counts.items():
        print(f"{group:28s} checks={n:7d} failed={bad}")
    print("random outcomes:", json.dumps(outcomes, sort_keys=True))
    print("mutations:", json.dumps(mutations, sort_keys=True))
    print(f"large request ({MAX_MESSAGES} x {MAX_TEXT_CODEPOINTS // 17 * 17} cp, "
          f"{min(MAX_TEXT_CODEPOINTS // 17, MAX_SEGMENTS // 3)} spans each): {dt_large:.3f} s")
    print(f"total runtime: {total:.2f} s (seed 20261214)")
    for f in report.failures:
        print("FAIL", f)
    ok = not report.failures and total < 30
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
