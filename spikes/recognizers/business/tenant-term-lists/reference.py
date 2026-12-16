#!/usr/bin/env python3
"""Reference checker: tenant-specific term lists (data class CONFIDENTIAL).

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements rules N1-N8, M1-M7 and T1-T7 of
docs/design/recognizers/business/tenant-term-lists.md (T8/T9 concern the
control plane and cache eviction and are not modelled here):

  * match-key view: removal of invisible format characters (Cf, fillers),
    NFKC per cluster (base + marks), look-alike folding before and after
    case folding, umlaut/diacritic folding, separators removed but remembered
  * Aho-Corasick automaton over the match keys, one automaton per
    (tenant_id, list_version), never shared between tenants
  * word boundaries, longest match, leftmost tie-break, offset back-mapping
  * fail closed: missing/unloadable/invalid list, mapping error, limits
  * no list content in logs, exceptions or results other than spans

It reads the JSONL vector file, checks every expectation and offset, runs
the tenant-separation, logging, benchmark (>= 5'000 synthetic terms) and
adversarial runtime tests (>= 50'000 characters) and exits with 0 only if
everything passes.

Usage:
    python3 reference.py [path/to/vectors.jsonl]
"""

from __future__ import annotations

import io
import json
import logging
import random
import sys
import time
import unicodedata
from collections import deque
from pathlib import Path

# --------------------------------------------------------------------------
# Limits (document section "Mandantentrennung", values are assumptions)
# --------------------------------------------------------------------------
MAX_TERMS = 50_000            # terms per list version
MAX_TERM_RAW = 200            # code points of a raw term
MIN_KEY = 3                   # code points of a normalised term key
MAX_KEY = 100
MIN_KEY_DIGITS_ONLY = 6
MAX_TOTAL_KEY = 1_000_000     # sum of key lengths per list version
MAX_TERM_WORDS = 10
MAX_TEXT = 65_536             # code points per scanned text field
MAX_COMBINING_RUN = 32        # combining marks after one base character

# --------------------------------------------------------------------------
# Normalisation tables (rules N1-N6)
# --------------------------------------------------------------------------
ZERO_WIDTH = frozenset(
    "­͏᠎​‌‍‎‏⁠⁡⁢⁣⁤﻿"
)
# Invisible letters that are not format characters (Hangul fillers).
FILLERS = frozenset("ᅟᅠㅤﾠ")
HYPHENS = frozenset("-‐‑‒–—―−﹘﹣－")
INTERNAL_PUNCT = frozenset("&.'+/")
# Short look-alike table, same scope as spikes/local-ai/harness/rules.py.
LOOKALIKES = {
    "а": "a", "е": "e", "о": "o", "с": "c", "р": "p", "х": "x",
    "у": "y", "і": "i", "ѕ": "s", "ј": "j", "А": "A", "В": "B",
    "С": "C", "Е": "E", "Н": "H", "К": "K", "М": "M", "О": "O",
    "Р": "P", "Т": "T", "Х": "X", "Α": "A", "Β": "B", "Ε": "E",
    "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
    "Ρ": "P", "Τ": "T", "Χ": "X", "ο": "o",
}
# Applied after case folding; umlauts fold to the German transcription.
FOLD = {
    "ä": "ae", "ö": "oe", "ü": "ue", "æ": "ae", "œ": "oe", "ø": "o",
    "đ": "d", "ł": "l", "ħ": "h", "ı": "i", "’": "'", "‘": "'",
}

LOG = logging.getLogger("tenant_terms")


class AnalysisError(Exception):
    """Text cannot be analysed safely -> BLOCK. Message is a code only."""


class OffsetMappingError(Exception):
    """Span cannot be mapped back to the original -> BLOCK."""


class TermListError(Exception):
    """Invalid term list. Carries an error code and the term index only."""

    def __init__(self, code: str, index: int | None = None):
        self.code = code
        self.index = index
        super().__init__(code if index is None else f"{code} at index {index}")


class TermListUnavailable(Exception):
    """List missing or not loadable -> BLOCK."""


class TenantMismatch(Exception):
    """Automaton used with a foreign tenant context -> BLOCK."""


def is_separator(c: str) -> bool:
    return c.isspace() or c in HYPHENS or c == "_"


def is_invisible(c: str) -> bool:
    """N1: zero-width list, every format character (Cf: bidi controls, tags,
    BOM, soft hyphen ...) and Hangul fillers. Removed, not a boundary."""
    return c in ZERO_WIDTH or c in FILLERS or unicodedata.category(c) == "Cf"


def is_mark(c: str) -> bool:
    """N2: combining, spacing and enclosing marks incl. variation selectors."""
    return unicodedata.category(c)[0] == "M"


def fold_cluster(cluster: str) -> str:
    """N2-N5: NFKC, look-alikes, case folding, umlaut and diacritic folding."""
    out: list[str] = []
    for c in unicodedata.normalize("NFKC", cluster):
        c = LOOKALIKES.get(c, c)
        for d in c.casefold():
            d = LOOKALIKES.get(d, d)  # lower-case look-alikes after folding
            if d in FOLD:
                out.append(FOLD[d])
                continue
            for e in unicodedata.normalize("NFD", d):
                if is_mark(e) or is_invisible(e):
                    continue
                out.append(FOLD.get(e, e))
    return "".join(out)


class KeyView:
    """Match-key view with offset map and separator flags (rule N6, N7)."""

    __slots__ = ("key", "starts", "ends", "boundary")

    def __init__(self, text: str):
        if len(text) > MAX_TEXT:
            raise AnalysisError("TEXT_TOO_LONG")
        out: list[str] = []
        starts: list[int] = []
        ends: list[int] = []
        sep_before: list[bool] = []
        pending = False
        i, n = 0, len(text)
        while i < n:
            ch = text[i]
            if is_invisible(ch):
                i += 1
                continue
            j = i + 1
            while j < n and is_mark(text[j]):
                j += 1
                if j - i - 1 > MAX_COMBINING_RUN:
                    raise AnalysisError("COMBINING_RUN_LIMIT")
            for c in fold_cluster(text[i:j]):
                if is_separator(c):
                    pending = True
                    continue
                out.append(c)
                starts.append(i)
                ends.append(j)
                sep_before.append(pending)
                pending = False
            i = j
        key = "".join(out)
        word = [c.isalnum() for c in key]
        m = len(key)
        # boundary[p]: a word boundary lies between key[p-1] and key[p] (M2)
        boundary = bytearray(m + 1)
        boundary[0] = 1
        boundary[m] = 1
        for p in range(1, m):
            if sep_before[p] or not word[p - 1] or not word[p]:
                boundary[p] = 1
        self.key, self.starts, self.ends, self.boundary = key, starts, ends, boundary

    def to_original(self, s: int, e: int) -> tuple[int, int]:
        if not (0 <= s < e <= len(self.key)):
            raise OffsetMappingError("SPAN_OUTSIDE_VIEW")
        o_s, o_e = self.starts[s], self.ends[e - 1]
        if o_s >= o_e:
            raise OffsetMappingError("NON_MONOTONIC_MAPPING")
        return o_s, o_e


def term_key(raw: str, index: int) -> str:
    """Normalise and validate one term (rules T4, T5). Errors carry no content."""
    if not isinstance(raw, str) or not raw:
        raise TermListError("TERM_EMPTY", index)
    if len(raw) > MAX_TERM_RAW:
        raise TermListError("TERM_TOO_LONG", index)
    if any(unicodedata.category(c) == "Cc" and not c.isspace() for c in raw):
        raise TermListError("TERM_CONTROL_CHAR", index)
    if len([w for w in "".join(" " if is_separator(c) else c for c in raw).split() if w]) > MAX_TERM_WORDS:
        raise TermListError("TERM_TOO_MANY_WORDS", index)
    try:
        view = KeyView(raw)
    except AnalysisError:
        raise TermListError("TERM_NOT_NORMALISABLE", index) from None
    key = view.key
    if len(key) < MIN_KEY:
        raise TermListError("TERM_TOO_SHORT", index)
    if len(key) > MAX_KEY:
        raise TermListError("TERM_TOO_LONG", index)
    if not (key[0].isalnum() and key[-1].isalnum()):
        raise TermListError("TERM_BAD_EDGE", index)
    if any(not (c.isalnum() or c in INTERNAL_PUNCT) for c in key):
        raise TermListError("TERM_BAD_CHAR", index)
    if key.isdigit() and len(key) < MIN_KEY_DIGITS_ONLY:
        raise TermListError("TERM_DIGITS_TOO_SHORT", index)
    return key


class TermAutomaton:
    """Aho-Corasick automaton for one (tenant_id, list_version) (rules M1, T1)."""

    __slots__ = ("tenant_id", "list_version", "goto", "fail", "out_len", "dict_link", "term_count")

    def __init__(self, tenant_id: str, list_version: str, terms: list[str]):
        if not tenant_id or not list_version:
            raise TermListError("CACHE_KEY_INCOMPLETE")
        if not isinstance(terms, list) or not terms:
            raise TermListError("LIST_EMPTY")
        if len(terms) > MAX_TERMS:
            raise TermListError("LIST_TOO_MANY_TERMS")
        keys: set[str] = set()
        total = 0
        for idx, raw in enumerate(terms):
            k = term_key(raw, idx)
            if k not in keys:
                keys.add(k)
                total += len(k)
                if total > MAX_TOTAL_KEY:
                    raise TermListError("LIST_TOO_LARGE", idx)
        goto: list[dict[str, int]] = [{}]
        out_len = [0]
        for k in sorted(keys):  # sorted: build is independent of input order
            node = 0
            for c in k:
                nxt = goto[node].get(c)
                if nxt is None:
                    nxt = len(goto)
                    goto[node][c] = nxt
                    goto.append({})
                    out_len.append(0)
                node = nxt
            out_len[node] = len(k)
        fail = [0] * len(goto)
        dict_link = [0] * len(goto)
        queue: deque[int] = deque(goto[0].values())
        while queue:
            r = queue.popleft()
            for c, u in goto[r].items():
                queue.append(u)
                f = fail[r]
                while f and c not in goto[f]:
                    f = fail[f]
                cand = goto[f].get(c, 0)
                fail[u] = cand if cand != u else 0
                dict_link[u] = fail[u] if out_len[fail[u]] else dict_link[fail[u]]
        self.tenant_id, self.list_version = tenant_id, list_version
        self.goto, self.fail, self.out_len, self.dict_link = goto, fail, out_len, dict_link
        self.term_count = len(keys)
        LOG.info("term_list_built tenant=%s version=%s terms=%d", tenant_id, list_version, len(keys))

    def next_valid(self, node: int, e: int, boundary: bytearray) -> tuple[int, int]:
        """Walk the output chain from node; first entry with a valid start
        boundary is the longest remaining match ending at e. (0, 0) if none."""
        out_len, dict_link = self.out_len, self.dict_link
        while node:  # chain lengths strictly decrease, at most 98 steps
            s = e - out_len[node]
            if boundary[s]:
                return node, s
            node = dict_link[node]
        return 0, 0

    def candidates(self, view: KeyView) -> list[tuple[int, int, int]]:
        """Longest boundary-valid match per end position (rules M2, M5)."""
        goto, fail, out_len, dict_link = self.goto, self.fail, self.out_len, self.dict_link
        boundary = view.boundary
        found: list[tuple[int, int, int]] = []
        state = 0
        for i, c in enumerate(view.key):
            while state and c not in goto[state]:
                state = fail[state]
            state = goto[state].get(c, 0)
            e = i + 1
            if not boundary[e]:
                continue
            node, s = self.next_valid(state if out_len[state] else dict_link[state], e, boundary)
            if node:
                found.append((s, e, node))
        return found


def resolve(cands: list[tuple[int, int, int]], view: KeyView, aut: TermAutomaton) -> list[tuple[int, int]]:
    """Overlap rule M6: longest span, then leftmost start (stable).

    Equivalent to the greedy choice over ALL boundary-valid matches: a
    candidate that loses keeps its end position in play through the next
    shorter valid match with the same end (M5), unless its last character is
    already covered (then every shorter match with that end overlaps, too).
    Buckets per length; each bucket holds at most ~98 sorted runs, so the
    per-bucket sort is linear in practice (Timsort merges runs).
    """
    occupied = bytearray(len(view.key))
    buckets: list[list[tuple[int, int, int]]] = [[] for _ in range(MAX_KEY + 1)]
    for s, e, node in cands:
        buckets[e - s].append((s, e, node))
    accepted: list[tuple[int, int]] = []
    for length in range(MAX_KEY, 0, -1):
        bucket = buckets[length]
        if not bucket:
            continue
        bucket.sort()
        for s, e, node in bucket:
            if occupied.find(1, s, e) == -1:
                occupied[s:e] = b"\x01" * (e - s)
                accepted.append((s, e))
            elif not occupied[e - 1]:
                nxt, s2 = aut.next_valid(aut.dict_link[node], e, view.boundary)
                if nxt:
                    buckets[e - s2].append((s2, e, nxt))
    accepted.sort()
    return accepted


def scan(text: str, tenant_id: str, automaton: TermAutomaton) -> list[dict]:
    if automaton.tenant_id != tenant_id:
        raise TenantMismatch("TENANT_MISMATCH")
    view = KeyView(text)
    spans = resolve(automaton.candidates(view), view, automaton)
    hits = []
    for s, e in spans:
        o_s, o_e = view.to_original(s, e)
        hits.append({"type": "CONFIDENTIAL", "start": o_s, "end": o_e, "rule": "tenant_term"})
    LOG.info("term_scan tenant=%s version=%s hits=%d", tenant_id, automaton.list_version, len(hits))
    return hits


class TermListRegistry:
    """Per-tenant cache keyed by (tenant_id, list_version) (rules T1-T3)."""

    def __init__(self, loader):
        self._loader = loader
        self._cache: dict[tuple[str, str], TermAutomaton] = {}

    def get(self, tenant_id: str, list_version: str) -> TermAutomaton:
        key = (tenant_id, list_version)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        try:
            terms = self._loader(tenant_id, list_version)
        except Exception:
            LOG.warning("term_list_unavailable tenant=%s version=%s", tenant_id, list_version)
            raise TermListUnavailable("TERM_LIST_UNAVAILABLE") from None
        if terms is None:
            raise TermListUnavailable("TERM_LIST_UNAVAILABLE")
        automaton = TermAutomaton(tenant_id, list_version, terms)
        self._cache[key] = automaton
        return automaton


def decide(registry: TermListRegistry, tenant_id: str, list_version: str | None, text: str) -> tuple[str, str, int]:
    """Returns (action, reason_code, hit_count). Fail closed on every error (T6)."""
    if list_version is None:
        return ("NO_FINDING", "NO_LIST_CONFIGURED", 0)
    try:
        automaton = registry.get(tenant_id, list_version)
        hits = scan(text, tenant_id, automaton)
    except TermListUnavailable:
        return ("BLOCK", "TERM_LIST_UNAVAILABLE", 0)
    except TermListError as exc:
        LOG.warning("term_list_invalid tenant=%s version=%s code=%s index=%s",
                    tenant_id, list_version, exc.code, exc.index)
        return ("BLOCK", "TERM_LIST_INVALID", 0)
    except (AnalysisError, OffsetMappingError, TenantMismatch) as exc:
        return ("BLOCK", str(exc), 0)
    if hits:
        return ("BLOCK", "CONFIDENTIAL_TERM", len(hits))
    return ("NO_FINDING", "NO_MATCH", 0)


# --------------------------------------------------------------------------
# Synthetic term lists (document section 2.1). Invented, not real entities.
# --------------------------------------------------------------------------
TERMS = {
    "A": [
        "Silberdistel", "Projekt Kolibri Nord", "Kolibri Nord", "Nord Delta 9",
        "Bärenklau Logistik", "Café Lindenblüte", "ZQV-8842", "48213907", "Zedernhain",
    ],
    "B": ["Wolkenbruch Consulting", "Eisvogel 3000"],
    "C": ["Kolibri Nord", "Nord Delta 9", "Delta 9"],  # overlap fallback (M5)
}
TENANT_IDS = {"A": "tenant-a", "B": "tenant-b", "C": "tenant-c"}
LIST_VERSION = "v1"


# --------------------------------------------------------------------------
# Test runner
# --------------------------------------------------------------------------
FAILURES: list[str] = []


def check(cond: bool, label: str) -> None:
    if not cond:
        FAILURES.append(label)


def run_vectors(path: Path, registry: TermListRegistry) -> int:
    count = 0
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            vec = json.loads(line)
            count += 1
            vid = vec["id"]
            for field in ("id", "expect", "tags", "note"):
                check(field in vec, f"{vid}: missing field {field}")
            text = "".join(vec["text_parts"]) if "text_parts" in vec else vec["text"]
            tenant = next((t.split(":", 1)[1] for t in vec["tags"] if t.startswith("tenant:")), "A")
            tid = TENANT_IDS[tenant]
            got = [(h["type"], h["start"], h["end"]) for h in scan(text, tid, registry.get(tid, LIST_VERSION))]
            want = [(x["type"], x["start"], x["end"]) for x in vec["expect"]]
            for _, s, e in want:
                check(0 <= s < e <= len(text), f"{vid}: expected span out of range")
            check(got == want, f"{vid}: got {got} want {want}")
    return count


def test_tenant_separation(registry: TermListRegistry) -> None:
    a = registry.get("tenant-a", LIST_VERSION)
    b = registry.get("tenant-b", LIST_VERSION)
    check(a is not b, "automata shared between tenants")
    check(registry.get("tenant-a", LIST_VERSION) is a, "cache miss for same key")
    try:
        scan("Silberdistel", "tenant-b", a)
        check(False, "foreign automaton accepted")
    except TenantMismatch:
        pass
    check(decide(registry, "tenant-b", LIST_VERSION, "Silberdistel")[0] == "NO_FINDING",
          "tenant B sees tenant A term")
    check(decide(registry, "tenant-a", LIST_VERSION, "Silberdistel")[0] == "BLOCK", "tenant A hit")
    # missing version / loader failure / no list configured
    check(decide(registry, "tenant-a", "v999", "harmlos")[:2] == ("BLOCK", "TERM_LIST_UNAVAILABLE"),
          "missing version not blocked")
    check(decide(registry, "tenant-z", LIST_VERSION, "harmlos")[:2] == ("BLOCK", "TERM_LIST_UNAVAILABLE"),
          "unknown tenant list not blocked")
    check(decide(registry, "tenant-a", None, "Silberdistel")[1] == "NO_LIST_CONFIGURED",
          "no list configured must not block by itself")
    # invalid lists are rejected as a whole
    bad = TermListRegistry(lambda t, v: ["Gültig", "ab"])
    check(decide(bad, "tenant-x", "v1", "harmlos")[:2] == ("BLOCK", "TERM_LIST_INVALID"), "invalid list")
    for terms, code in (
        (["ok-Term", "x" * 101], "TERM_TOO_LONG"), (["12345"], "TERM_DIGITS_TOO_SHORT"),
        (["Kante&"], "TERM_BAD_EDGE"), (["a<b>c"], "TERM_BAD_CHAR"), ([], "LIST_EMPTY"),
        (["a\x07bc"], "TERM_CONTROL_CHAR"), (["ä"], "TERM_TOO_SHORT"),
    ):
        try:
            TermAutomaton("t", "v", terms)
            check(False, f"invalid list accepted ({code})")
        except TermListError as exc:
            check(exc.code == code, f"wrong code {exc.code} for {code}")
    check(decide(registry, "tenant-a", LIST_VERSION, "e" + "́" * 40)[:2] == ("BLOCK", "COMBINING_RUN_LIMIT"),
          "combining flood not blocked")
    check(decide(registry, "tenant-a", LIST_VERSION, "a" * (MAX_TEXT + 1))[:2] == ("BLOCK", "TEXT_TOO_LONG"),
          "over-long text not blocked")


def test_no_content_in_logs() -> None:
    secret_terms = ["Geheimprojekt Morgentau", "Kunde Ahornblatt", "x"]  # last one invalid
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    LOG.addHandler(handler)
    LOG.setLevel(logging.DEBUG)
    messages: list[str] = []
    try:
        reg = TermListRegistry(lambda t, v: secret_terms)
        messages.append(str(decide(reg, "tenant-l", "v1", "Geheimprojekt Morgentau")))
        try:
            TermAutomaton("tenant-l", "v1", secret_terms)
        except TermListError as exc:
            messages.append(str(exc))
            messages.append(repr(exc))
        ok = TermAutomaton("tenant-l", "v2", secret_terms[:2])
        messages.append(str(scan("Info zu Kunde Ahornblatt", "tenant-l", ok)))
        reg2 = TermListRegistry(lambda t, v: (_ for _ in ()).throw(OSError("Morgentau")))
        messages.append(str(decide(reg2, "tenant-l", "v1", "x")))
    finally:
        LOG.removeHandler(handler)
    blob = (stream.getvalue() + "\n".join(messages)).casefold()
    for word in ("morgentau", "ahornblatt", "geheimprojekt"):
        check(word not in blob, "list content leaked into logs/errors/results")


def test_overlap_equivalence() -> int:
    """M5/M6: automaton + resolve equals a naive greedy over all valid matches."""
    rng = random.Random(11)
    trials = 300
    for _ in range(trials):
        terms = sorted({"".join(rng.choice("ab") for _ in range(rng.randint(3, 6)))
                        for _ in range(rng.randint(1, 6))})
        aut = TermAutomaton("eq", "v1", terms)
        text = "".join(rng.choice("ab  -.") for _ in range(rng.randint(0, 40)))
        view = KeyView(text)
        key, b = view.key, view.boundary
        allm = [(s, s + len(k)) for k in terms for s in range(len(key) - len(k) + 1)
                if key.startswith(k, s) and b[s] and b[s + len(k)]]
        occ = bytearray(len(key))
        want = []
        for s, e in sorted(set(allm), key=lambda se: (se[0] - se[1], se[0])):
            if not any(occ[s:e]):
                occ[s:e] = b"\x01" * (e - s)
                want.append((s, e))
        got = resolve(aut.candidates(view), view, aut)
        check(got == sorted(want), f"overlap equivalence: {terms!r} {text!r}")
    return trials


def synthetic_terms(n: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    syl = ["ka", "ro", "lin", "ve", "tor", "mus", "fel", "dra", "sen", "qui", "bar", "zel", "nu", "ost", "pra", "gim"]
    out: set[str] = set()
    while len(out) < n:
        kind = rng.random()
        word = "".join(rng.choice(syl) for _ in range(rng.randint(2, 4))).capitalize()
        if kind < 0.4:
            out.add(word)
        elif kind < 0.8:
            out.add(word + " " + "".join(rng.choice(syl) for _ in range(rng.randint(2, 3))).capitalize())
        else:
            out.add(f"{word[:3].upper()}-{rng.randint(1000, 9999)}")
    return sorted(out)


def timed(fn, *args):
    t0 = time.perf_counter()
    result = fn(*args)
    return result, time.perf_counter() - t0


def bench_text(rng: random.Random, embedded: list[str], length: int) -> str:
    filler = "Bericht ueber Termine und Offerten fuer das naechste Quartal wurde erstellt. "
    parts: list[str] = []
    size = 0
    it = iter(embedded)
    while size < length:
        chunk = filler if rng.random() < 0.8 else (next(it, "Termin") + ". ")
        parts.append(chunk)
        size += len(chunk)
    return "".join(parts)[:length]


def test_benchmark() -> list[str]:
    report = []
    rng = random.Random(7)
    terms5k = synthetic_terms(5_000, 1)
    terms20k = synthetic_terms(20_000, 2)
    terms50 = terms5k[:50]
    embedded = rng.sample(terms5k[:50], 50) * 4
    text = bench_text(rng, embedded, 50_000)
    for label, terms in (("50", terms50), ("5000", terms5k), ("20000", terms20k)):
        aut, t_build = timed(TermAutomaton, "bench", "v1", terms)
        best = min(timed(scan, text, "bench", aut)[1] for _ in range(3))
        hits = scan(text, "bench", aut)
        report.append(f"terms={label} nodes={len(aut.goto)} build={t_build:.3f}s scan50k={best:.3f}s hits={len(hits)}")
        if label == "5000":
            t5k, h5k = best, len(hits)
        if label == "50":
            t50, h50 = best, len(hits)
    check(h5k >= h50 > 0, "benchmark: embedded terms not found")
    check(t5k < 3 * t50 + 0.05, "benchmark: scan time depends on list size")
    return report


def test_adversarial() -> list[str]:
    report = []
    a_terms = ["a" * k for k in range(MIN_KEY, MAX_KEY + 1)]  # 98 nested terms
    aut = TermAutomaton("adv", "v1", a_terms)
    cases = {
        "a*60000 (no boundary)": "a" * 60_000,
        "(a*99+' ')*600": ("a" * 99 + " ") * 600,
        "'a '*30000 (boundary everywhere)": "a " * 30_000,
        "'- '*30000 (separators only)": "- " * 30_000,
        "zero-width*60000": "​" * 60_000,
        "U+FDFA*60000 (NFKC expansion)": "ﷺ" * 60_000,
    }
    for label, text in cases.items():
        check(len(text) >= 50_000, f"adversarial input too short: {label}")
        hits, dt = timed(scan, text, "adv", aut)
        report.append(f"{label}: len={len(text)} hits={len(hits)} t={dt:.3f}s")
        check(dt < 5.0, f"adversarial too slow: {label}")
    # linear scaling: doubling the input must not more than ~double the time
    t1 = min(timed(scan, "a " * 15_000, "adv", aut)[1] for _ in range(3))
    t2 = min(timed(scan, "a " * 30_000, "adv", aut)[1] for _ in range(3))
    report.append(f"scaling 'a ': 30k={t1:.3f}s 60k={t2:.3f}s ratio={t2 / t1:.2f}")
    check(t2 / t1 < 3.0, "adversarial scaling not linear")
    check(len(scan("a" * 60_000, "adv", aut)) == 0, "no-boundary input produced hits")
    return report


def main() -> int:
    default = Path(__file__).resolve().parents[4] / "tests/fixtures/recognizers/business/tenant-term-lists.jsonl"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    store = {(TENANT_IDS[k], LIST_VERSION): v for k, v in TERMS.items()}

    def loader(tenant_id: str, version: str) -> list[str]:
        return list(store[(tenant_id, version)])  # KeyError -> unavailable

    registry = TermListRegistry(loader)
    n = run_vectors(path, registry)
    check(n >= 25, "fewer than 25 vectors")
    test_tenant_separation(registry)
    test_no_content_in_logs()
    eq = test_overlap_equivalence()
    bench = test_benchmark()
    adv = test_adversarial()
    print(f"vectors: {n}")
    print(f"overlap equivalence trials: {eq}")
    for line in bench + adv:
        print(line)
    if FAILURES:
        for f in FAILURES:
            print("FAIL:", f)
        print(f"RESULT: FAIL ({len(FAILURES)})")
        return 1
    print("RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
