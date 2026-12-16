#!/usr/bin/env python3
"""Reference checker: confidentiality markings (data class CONFIDENTIAL).

Throwaway validation code for the concept phase. Not production code.
Standard library only, no regular expressions. Implements rules N1-N6,
K1-K6, F1-F5 and D1-D3 of
docs/design/recognizers/business/confidentiality-markings.md:

  * analysis view: zero-width removal, NFKC, look-alike folding, diacritic
    stripping, case folding; every view char maps back to the original text
  * line-based scanner with bounded windows (linear time)
  * a hit is a document signal: span = marking term, scope = whole request
  * e-mail disclaimers are reported as a separate flag, not as a marking

It reads the JSONL vector file, checks every expectation and offset, runs
an adversarial runtime test (>= 50'000 characters per input) and exits
with 0 only if everything passes.

Usage:
    python3 reference.py [path/to/vectors.jsonl]
"""

from __future__ import annotations

import json
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------------------
# Limits (assumptions, see document section "Erkennungsverfahren")
# --------------------------------------------------------------------------
MAX_STANDALONE_LETTERS = 80   # K1: letters per standalone marking line
MAX_BRACKET_WINDOW = 60       # K2/K3: chars between opening and closing bracket
MAX_TERM_TOKENS = 6           # longest catalog term in tokens
MAX_TOKEN_GAP = 5             # chars between two tokens of one term
MAX_REPLY_PREFIXES = 5        # K4: "Re: AW: WG: ..." repetitions
MAX_SHOUT_WORDS = 8           # K6: all-caps lines longer than this are shouting
NEXT_LINE_LOOKAHEAD = 400     # D2: chars of the next non-empty line inspected

LEVEL_INTERNAL = "internal"
LEVEL_CONFIDENTIAL = "confidential"
LEVEL_STRICT = "strictly_confidential"

# --------------------------------------------------------------------------
# Catalog (stored in view form: casefolded, diacritics stripped)
# weak=True: single common word, only counts with label, bracket or caps
# --------------------------------------------------------------------------
_CATALOG_RAW: list[tuple[str, str, str, bool]] = [
    # (term, level, lang, weak)
    ("intern", LEVEL_INTERNAL, "de", True),
    ("nur intern", LEVEL_INTERNAL, "de", False),
    ("nur fur den internen gebrauch", LEVEL_INTERNAL, "de", False),
    ("nur fuer den internen gebrauch", LEVEL_INTERNAL, "de", False),
    ("nur zum internen gebrauch", LEVEL_INTERNAL, "de", False),
    ("zum internen gebrauch", LEVEL_INTERNAL, "de", False),
    ("interne verwendung", LEVEL_INTERNAL, "de", False),
    ("interne", LEVEL_INTERNAL, "fr", True),
    ("usage interne", LEVEL_INTERNAL, "fr", False),
    ("a usage interne", LEVEL_INTERNAL, "fr", False),
    ("a usage interne uniquement", LEVEL_INTERNAL, "fr", False),
    ("diffusion interne", LEVEL_INTERNAL, "fr", False),
    ("uso interno", LEVEL_INTERNAL, "it", False),
    ("ad uso interno", LEVEL_INTERNAL, "it", False),
    ("solo per uso interno", LEVEL_INTERNAL, "it", False),
    ("internal", LEVEL_INTERNAL, "en", True),
    ("internal use only", LEVEL_INTERNAL, "en", False),
    ("for internal use only", LEVEL_INTERNAL, "en", False),
    ("internal only", LEVEL_INTERNAL, "en", False),
    ("vertraulich", LEVEL_CONFIDENTIAL, "de", False),
    ("personlich und vertraulich", LEVEL_CONFIDENTIAL, "de", False),
    ("persoenlich und vertraulich", LEVEL_CONFIDENTIAL, "de", False),
    ("confidentiel", LEVEL_CONFIDENTIAL, "fr", False),
    ("confidentielle", LEVEL_CONFIDENTIAL, "fr", False),
    ("personnel et confidentiel", LEVEL_CONFIDENTIAL, "fr", False),
    ("riservato", LEVEL_CONFIDENTIAL, "it", False),
    ("riservata", LEVEL_CONFIDENTIAL, "it", False),
    ("confidenziale", LEVEL_CONFIDENTIAL, "it", False),
    ("personale e riservato", LEVEL_CONFIDENTIAL, "it", False),
    ("riservato e confidenziale", LEVEL_CONFIDENTIAL, "it", False),
    ("confidential", LEVEL_CONFIDENTIAL, "en", False),
    ("private and confidential", LEVEL_CONFIDENTIAL, "en", False),
    ("privileged confidential", LEVEL_CONFIDENTIAL, "en", False),   # "&" is a gap
    ("privileged and confidential", LEVEL_CONFIDENTIAL, "en", False),
    ("streng vertraulich", LEVEL_STRICT, "de", False),
    ("hochvertraulich", LEVEL_STRICT, "de", False),
    ("geheim", LEVEL_STRICT, "de", False),
    ("streng geheim", LEVEL_STRICT, "de", False),
    ("strictement confidentiel", LEVEL_STRICT, "fr", False),
    ("tres confidentiel", LEVEL_STRICT, "fr", False),
    ("secret", LEVEL_STRICT, "fr/en", True),
    ("strettamente riservato", LEVEL_STRICT, "it", False),
    ("strettamente confidenziale", LEVEL_STRICT, "it", False),
    ("riservatissimo", LEVEL_STRICT, "it", False),
    ("segreto", LEVEL_STRICT, "it", True),
    ("strictly confidential", LEVEL_STRICT, "en", False),
    ("highly confidential", LEVEL_STRICT, "en", False),
    ("top secret", LEVEL_STRICT, "en", False),
]


@dataclass(frozen=True)
class Term:
    tokens: tuple[str, ...]
    compact: str
    level: str
    weak: bool


CATALOG: list[Term] = [
    Term(tuple(t.split()), t.replace(" ", ""), lvl, weak) for t, lvl, _l, weak in _CATALOG_RAW
]
assert max(len(t.tokens) for t in CATALOG) <= MAX_TERM_TOKENS
BY_COMPACT: dict[str, Term] = {}
for _t in CATALOG:
    BY_COMPACT.setdefault(_t.compact, _t)
BY_FIRST: dict[str, list[Term]] = {}
for _t in sorted(CATALOG, key=lambda x: -len(x.tokens)):
    BY_FIRST.setdefault(_t.tokens[0], []).append(_t)

# K1 labels (compact view form); label + term must fill the whole line
LABELS = [
    "klassifizierung", "klassifikation", "vertraulichkeitsstufe", "schutzstufe", "einstufung",
    "classification", "niveaudeconfidentialite", "classificazione", "livellodiriservatezza",
    "securityclassification", "sensitivity", "confidentialitylevel",
]
SUBJECT_LABELS = {"betreff", "betr", "subject", "objet", "oggetto"}
REPLY_PREFIXES = {"re", "aw", "wg", "fw", "fwd", "tr", "r", "rif", "i"}
# D1 disclaimer cues (view form: casefolded, no diacritics)
DISCLAIMER_CUES = [
    "intended solely", "intended only", "intended recipient", "if you have received",
    "if you received", "received this e-mail in error", "received this message in error",
    "ausschliesslich fur den adressaten", "ausschliesslich fur den empfanger",
    "nur fur den adressaten bestimmt", "irrtumlich erhalten", "nicht der richtige adressat",
    "exclusivement au destinataire", "destinataire", "par erreur",
    "destinatario", "per errore",
]
# F3 negative context: "treat as confidential"
TREAT_WORDS = {"behandeln", "behandelt", "treat", "treated", "traiter", "trattare", "trattato"}

LINE_BREAKS = frozenset("\n\r\x0b\x0c\x85  ")
DECOR = frozenset(" \t&*_-–—=#|:.·•/\\[](){}<>«»‹›\"'„“”‘’!+~")
SEPARATORS = frozenset(":-–—|/")
GAP_CHARS = frozenset(" \t-&/.·+")
ANY_CASE_BRACKETS = {"[": "]", "{": "}", "<": ">"}
CAPS_BRACKETS = {"(": ")", "«": "»", "‹": "›", "\"": "\"", "„": "“"}

ZERO_WIDTH = frozenset("​‌‍⁠﻿­᠎‎‏")
LOOKALIKES = {
    "а": "a", "е": "e", "о": "o", "с": "c", "р": "p", "х": "x",
    "у": "y", "і": "i", "ѕ": "s", "ј": "j", "А": "A", "В": "B",
    "С": "C", "Е": "E", "Н": "H", "К": "K", "М": "M", "О": "O",
    "Р": "P", "Т": "T", "Х": "X", "Α": "A", "Β": "B", "Ε": "E",
    "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
    "Ρ": "P", "Τ": "T", "Χ": "X", "ο": "o",
}


# --------------------------------------------------------------------------
# N1-N6: analysis view with offset mapping
# --------------------------------------------------------------------------
@dataclass
class View:
    chars: list[str]      # folded view chars
    case: list[int]       # +1 upper, -1 lower, 0 no case (pre-fold)
    starts: list[int]     # original start index per view char
    ends: list[int]       # original end index (exclusive) per view char


def build_view(text: str) -> View:
    chars: list[str] = []
    case: list[int] = []
    starts: list[int] = []
    ends: list[int] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in ZERO_WIDTH:                       # N1
            i += 1
            continue
        j = i + 1
        while j < n and unicodedata.combining(text[j]):
            j += 1
        cluster = unicodedata.normalize("NFKC", text[i:j])          # N2
        cluster = "".join(LOOKALIKES.get(c, c) for c in cluster)    # N3
        decomposed = unicodedata.normalize("NFKD", cluster)
        base = "".join(c for c in decomposed if not unicodedata.combining(c))  # N4
        for c in base:
            flag = 1 if c.isupper() else (-1 if c.islower() else 0)
            for f in c.casefold():                                  # N5
                chars.append(f)
                case.append(flag)
                starts.append(i)
                ends.append(j)
        i = j
    return View(chars, case, starts, ends)


# --------------------------------------------------------------------------
# Tokens (with N6 letter-spacing merge)
# --------------------------------------------------------------------------
@dataclass
class Token:
    text: str
    first: int   # view index of first letter
    last: int    # view index of last letter
    idx: list[int]


def tokenize(v: View, a: int, b: int) -> list[Token]:
    raw: list[Token] = []
    i = a
    while i < b:
        if v.chars[i].isalpha():
            j = i
            while j < b and v.chars[j].isalpha():
                j += 1
            raw.append(Token("".join(v.chars[i:j]), i, j - 1, list(range(i, j))))
            i = j
        else:
            i += 1
    # N6: merge runs of >= 3 single letters separated by exactly one gap char
    out: list[Token] = []
    k = 0
    while k < len(raw):
        if len(raw[k].text) == 1:
            m = k
            while (m + 1 < len(raw) and len(raw[m + 1].text) == 1
                   and raw[m + 1].first - raw[m].last == 2
                   and v.chars[raw[m].last + 1] in GAP_CHARS):
                m += 1
            if m - k >= 2:
                idx = [t.first for t in raw[k:m + 1]]
                out.append(Token("".join(t.text for t in raw[k:m + 1]), raw[k].first, raw[m].last, idx))
                k = m + 1
                continue
        out.append(raw[k])
        k += 1
    return out


def gap_ok(v: View, t1: Token, t2: Token) -> bool:
    gap = t2.first - t1.last - 1
    if gap < 1 or gap > MAX_TOKEN_GAP:
        return False
    return all(v.chars[p] in GAP_CHARS for p in range(t1.last + 1, t2.first))


def match_at(v: View, toks: list[Token], k: int) -> tuple[Term, int] | None:
    """Longest catalog term starting at token k; returns (term, last token index)."""
    for term in BY_FIRST.get(toks[k].text, ()):
        n = len(term.tokens)
        if k + n > len(toks):
            continue
        if all(toks[k + q].text == term.tokens[q] for q in range(n)) and all(
            gap_ok(v, toks[k + q], toks[k + q + 1]) for q in range(n - 1)
        ):
            return term, k + n - 1
    return None


def letters_case(v: View, toks: list[Token], k0: int, k1: int) -> str:
    flags = [v.case[p] for t in toks[k0:k1 + 1] for p in range(t.first, t.last + 1) if v.chars[p].isalpha()]
    if all(f == 1 for f in flags):
        return "upper"
    if flags and flags[0] == 1:
        return "title"
    return "other"


# --------------------------------------------------------------------------
# Scanner
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Hit:
    start: int
    end: int
    level: str
    rule: str


def _span(v: View, first: int, last: int) -> tuple[int, int]:
    s, e = v.starts[first], v.ends[last]
    if not (0 <= s < e):
        raise ValueError("offset mapping failed")  # fail closed
    return s, e


def lines_of(v: View) -> list[tuple[int, int]]:
    out, a = [], 0
    for i, c in enumerate(v.chars):
        if c in LINE_BREAKS:
            out.append((a, i))
            a = i + 1
    out.append((a, len(v.chars)))
    return out


def has_disclaimer(v: View, a: int, b: int) -> bool:
    line = "".join(v.chars[a:b])
    return any(cue in line for cue in DISCLAIMER_CUES)


def k1_standalone(v: View, a: int, b: int) -> tuple[int, int, Term] | None:
    letters: list[int] = []
    for p in range(a, b):
        c = v.chars[p]
        if c.isalpha():
            letters.append(p)
            if len(letters) > MAX_STANDALONE_LETTERS:
                return None
        elif c not in DECOR:
            return None
    if not letters:
        return None
    compact = "".join(v.chars[p] for p in letters)
    term = BY_COMPACT.get(compact)
    off = 0
    if term is None:
        for lab in LABELS:
            if compact.startswith(lab) and compact[len(lab):] in BY_COMPACT:
                # label must be followed by ":" before the term
                lab_end = letters[len(lab) - 1]
                term_start = letters[len(lab)]
                if ":" in v.chars[lab_end + 1:term_start]:
                    term, off = BY_COMPACT[compact[len(lab):]], len(lab)
                break
    if term is None:
        return None
    if term.weak and off == 0:
        # weak single word alone on a line: only in capitals (K1b)
        if not all(v.case[p] == 1 for p in letters):
            return None
    return letters[off], letters[-1], term


def scan(text: str) -> tuple[list[Hit], list[str]]:
    v = build_view(text)
    lines = lines_of(v)
    hits: dict[tuple[int, int], Hit] = {}
    flags: set[str] = set()
    disc_cache: dict[int, bool] = {}

    def disc(li: int) -> bool:
        if li not in disc_cache:
            a, b = lines[li]
            disc_cache[li] = has_disclaimer(v, a, b)
        return disc_cache[li]

    def next_nonempty(li: int) -> int | None:
        for lj in range(li + 1, len(lines)):
            a, b = lines[lj]
            if any(v.chars[p].isalpha() for p in range(a, min(b, a + NEXT_LINE_LOOKAHEAD))):
                return lj
            if lj - li > 3:
                return None
        return None

    def add(li: int, first: int, last: int, term: Term, rule: str, standalone: bool) -> None:
        # D1/D2: disclaimer context turns a marking into a flag
        nxt = next_nonempty(li) if standalone else None
        if disc(li) or (nxt is not None and disc(nxt)):
            flags.add("CONFIDENTIALITY_DISCLAIMER")
            return
        s, e = _span(v, first, last)
        hits.setdefault((s, e), Hit(s, e, term.level, rule))

    for li, (a, b) in enumerate(lines):
        if a >= b:
            continue
        # K1 standalone line (also letter-spaced)
        r = k1_standalone(v, a, b)
        if r:
            add(li, r[0], r[1], r[2], "K1", True)
            continue
        toks = tokenize(v, a, b)
        if not toks:
            continue
        # K2/K3 brackets
        p = a
        while p < b:
            c = v.chars[p]
            close = ANY_CASE_BRACKETS.get(c) or CAPS_BRACKETS.get(c)
            if close is None:
                p += 1
                continue
            q = p + 1
            limit = min(b, p + 1 + MAX_BRACKET_WINDOW)
            while q < limit and v.chars[q] != close and v.chars[q] != c:
                q += 1
            if q < limit and v.chars[q] == close:
                letters = [x for x in range(p + 1, q) if v.chars[x].isalpha()]
                inner_ok = all(v.chars[x].isalpha() or v.chars[x] in GAP_CHARS or v.chars[x] == ":"
                               for x in range(p + 1, q))
                term = BY_COMPACT.get("".join(v.chars[x] for x in letters)) if letters and inner_ok else None
                if term:
                    caps = all(v.case[x] == 1 for x in letters)
                    if c in ANY_CASE_BRACKETS or caps:
                        add(li, letters[0], letters[-1], term, "K2" if c in ANY_CASE_BRACKETS else "K3", False)
                p = q + 1
            else:
                p = q if q > p + 1 and q < b and v.chars[q] == c else p + 1
        # K4 subject prefix
        k = 0
        if toks[0].text in SUBJECT_LABELS and ":" in v.chars[toks[0].last + 1:toks[0].last + 3]:
            k = 1
            reps = 0
            while (k < len(toks) and reps < MAX_REPLY_PREFIXES and toks[k].text in REPLY_PREFIXES
                   and ":" in v.chars[toks[k].last + 1:toks[k].last + 3]):
                k += 1
                reps += 1
            if k < len(toks):
                m = match_at(v, toks, k)
                if m and _followed_by_separator(v, toks[m[1]].last + 1, b, allow_bracket=True):
                    add(li, toks[k].first, toks[m[1]].last, m[0], "K4", False)
        # K5 line start (after decoration), Upper/Title case + separator
        if _only_decor(v, a, toks[0].first):
            m = match_at(v, toks, 0)
            if m and letters_case(v, toks, 0, m[1]) in ("upper", "title") and \
                    _followed_by_separator(v, toks[m[1]].last + 1, b, allow_bracket=False):
                if not m[0].weak or letters_case(v, toks, 0, m[1]) == "upper" or m[0].level == LEVEL_STRICT:
                    add(li, toks[0].first, toks[m[1]].last, m[0], "K5", False)
        # K6 all-caps term anywhere, not shouting, not "treat as"
        shouting = len(toks) > MAX_SHOUT_WORDS and all(
            v.case[x] != -1 for t in toks for x in range(t.first, t.last + 1))
        if not shouting:
            for k in range(len(toks)):
                m = match_at(v, toks, k)
                if not m or m[0].weak or letters_case(v, toks, k, m[1]) != "upper":
                    continue
                if len(toks[k].text) < 4 and len(m[0].tokens) == 1:
                    continue
                follow = [t.text for t in toks[m[1] + 1:m[1] + 3]]
                prev = [t.text for t in toks[max(0, k - 2):k]]
                if any(w in TREAT_WORDS for w in follow + prev):
                    continue
                add(li, toks[k].first, toks[m[1]].last, m[0], "K6", False)
        # D3: disclaimer line with an inline catalog term (no marking) -> flag
        if disc(li):
            for k in range(len(toks)):
                m = match_at(v, toks, k)
                if m and not m[0].weak:
                    flags.add("CONFIDENTIALITY_DISCLAIMER")
                    break
    # Overlap rule (Master v0.2 §03): same action for all levels (BLOCK), so the
    # longest span wins; tie-break: earlier start.
    # Single sweep over start-sorted hits (no pairwise comparison).
    kept: list[Hit] = []
    for h in sorted(hits.values(), key=lambda h: (h.start, -(h.end - h.start))):
        while kept and h.start < kept[-1].end:
            if h.end - h.start > kept[-1].end - kept[-1].start:
                kept.pop()
                continue
            break
        else:
            kept.append(h)
    return kept, sorted(flags)


def _only_decor(v: View, a: int, b: int) -> bool:
    return all(v.chars[p] in DECOR for p in range(a, b))


def _followed_by_separator(v: View, p: int, b: int, allow_bracket: bool) -> bool:
    while p < b and v.chars[p] in " \t":
        p += 1
    if p >= b:
        return True
    c = v.chars[p]
    return c in SEPARATORS or (allow_bracket and c in "])")


# --------------------------------------------------------------------------
# Vector checks
# --------------------------------------------------------------------------
REQUIRED = {"id", "expect", "tags", "note"}
RESERVED_SUFFIXES = (".example.com", ".example.org", ".example.net", ".example", ".test", ".invalid")


def text_of(rec: dict) -> str:
    if "text" in rec:
        return rec["text"]
    return "".join(rec["text_parts"])


def check_vectors(path: Path) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    kinds: dict[str, int] = {}
    evasions: set[str] = set()
    lines = path.read_text(encoding="utf-8").splitlines()
    for no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        rid = rec.get("id", f"line{no}")
        missing = REQUIRED - rec.keys()
        if missing or ("text" in rec) == ("text_parts" in rec):
            errors.append(f"{rid}: schema (missing {sorted(missing)} or text/text_parts)")
            continue
        if rid in seen:
            errors.append(f"{rid}: duplicate id")
        seen.add(rid)
        text = text_of(rec)
        for tag in rec["tags"]:
            if tag.startswith("kind:"):
                kinds[tag] = kinds.get(tag, 0) + 1
            if tag.startswith("evasion:"):
                evasions.add(tag)
        for word in text.replace(">", " ").replace("<", " ").split():
            if "@" in word:
                dom = word.split("@", 1)[1].strip(".,;:)").lower()
                if not dom.endswith(RESERVED_SUFFIXES) and dom not in ("example.com", "example.org", "example.net"):
                    errors.append(f"{rid}: non-reserved e-mail domain")
        exp = sorted((e["type"], e["start"], e["end"]) for e in rec["expect"])
        for typ, s, e in exp:
            if typ != "CONFIDENTIAL" or not (0 <= s < e <= len(text)):
                errors.append(f"{rid}: invalid expectation {typ} {s} {e}")
            elif not (text[s].isalpha() and text[e - 1].isalpha()):
                errors.append(f"{rid}: span does not start/end on a letter")
        if ("kind:negative" in rec["tags"]) != (not exp) and "kind:boundary" not in rec["tags"] \
                and "kind:disclaimer" not in rec["tags"]:
            errors.append(f"{rid}: kind tag inconsistent with expect")
        try:
            hits, flags = scan(text)
        except ValueError as exc:
            errors.append(f"{rid}: scanner failed closed: {exc}")
            continue
        got = sorted(("CONFIDENTIAL", h.start, h.end) for h in hits)
        if got != exp:
            errors.append(f"{rid}: expected {exp}, got {got}")
        if "expect_level" in rec:
            levels = sorted(h.level for h in hits)
            want = sorted(rec["expect_level"]) if isinstance(rec["expect_level"], list) else [rec["expect_level"]]
            if levels != want:
                errors.append(f"{rid}: expected level {want}, got {levels}")
        if sorted(rec.get("expect_flags", [])) != flags:
            errors.append(f"{rid}: expected flags {rec.get('expect_flags', [])}, got {flags}")
        if rec.get("expect_scope", "request") != "request":
            errors.append(f"{rid}: scope must be 'request'")
    if len(seen) < 25:
        errors.append(f"only {len(seen)} vectors (< 25)")
    for need in ("kind:positive", "kind:negative", "kind:boundary", "kind:evasion", "kind:disclaimer"):
        if kinds.get(need, 0) < 1:
            errors.append(f"missing vectors with {need}")
    for need in ("evasion:zero-width", "evasion:separator", "evasion:case", "evasion:homoglyph", "evasion:nfkc"):
        if need not in evasions:
            errors.append(f"missing evasion vector {need}")
    print(f"vectors: {len(seen)}  kinds: {dict(sorted(kinds.items()))}")
    return errors


# --------------------------------------------------------------------------
# Adversarial runtime test (>= 50'000 characters per input)
# --------------------------------------------------------------------------
def runtime_test() -> list[str]:
    n = 50_000
    inputs = {
        "brackets-open": "[" * n,
        "brackets-unclosed-term": ("[vertraulich " * (n // 13 + 1))[:n],
        "letter-spaced-no-break": ("V E R T R A U L I C H " * (n // 22 + 1))[:n],
        "reply-chain": "Betreff: " + "Re: " * (n // 4),
        "caps-terms-one-line": ("STRENG VERTRAULICH x " * (n // 21 + 1))[:n],
        "standalone-lines": ("VERTRAULICH\n" * (n // 12 + 1))[:n],
        "zero-width-flood": "​" * n + "Vertraulich",
        "disclaimer-line": ("CONFIDENTIAL intended solely " * (n // 29 + 1))[:n],
        "long-letters": "a" * n,
    }
    errors = []
    for name, s in inputs.items():
        assert len(s) >= n, name
        t0 = time.perf_counter()
        scan(s)
        t1 = time.perf_counter()
        scan(s + s)
        t2 = time.perf_counter()
        single, double = t1 - t0, t2 - t1
        ratio = double / single if single > 0.005 else 2.0
        status = "ok" if single < 3.0 and ratio < 3.5 else "FAIL"
        print(f"runtime {name:24s} len={len(s):6d} t={single:.3f}s  ratio(2x)={ratio:.2f}  {status}")
        if status != "ok":
            errors.append(f"runtime {name}: t={single:.3f}s ratio={ratio:.2f}")
    return errors


def main() -> int:
    default = Path(__file__).resolve().parents[4] / "tests/fixtures/recognizers/business/confidentiality-markings.jsonl"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    errors = check_vectors(path)
    errors += runtime_test()
    for e in errors:
        print("ERROR", e)
    print("RESULT:", "PASS" if not errors else f"FAIL ({len(errors)} errors)")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
