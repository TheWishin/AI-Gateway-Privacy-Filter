#!/usr/bin/env python3
"""Reference checker for the PERSON recognizer (salutation/title rule part).

Spike code for the concept phase, not product code. Standard library only.

What it does:
  1. Reads the vector file (JSON Lines) and validates schema and all offsets
     (Unicode codepoints, half-open [start, end)).
  2. Runs the rule-based part (salutation/title trigger -> following name
     span proposal) and compares it with the expectation in the ``rule:*`` tag:
       rule:exact     proposals == gold spans
       rule:subset    every proposal is a gold span, at least one gold span
                      is left to the classifier
       rule:known-fp  at least one proposal is not a gold span (documented
                      false alarm or span too long)
       rule:none      no proposal at all
  3. Runs a small linear-time smoke test.

The rule part uses no regular expressions: one left-to-right whitespace
tokenizer plus bounded look-ahead (at most MAX_TITLES + MAX_NAME_TOKENS
tokens per trigger). Runtime is linear in the input length and catastrophic
backtracking is impossible by construction.

Usage:
  python3 reference.py [path/to/person-name.jsonl]
Exit code 0 on success, 1 on any failure.
"""

from __future__ import annotations

import json
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

DEFAULT_VECTORS = (
    Path(__file__).resolve().parents[4]
    / "tests/fixtures/recognizers/names/person-name.jsonl"
)

ALLOWED_TYPES = frozenset({"PERSON"})
ALLOWED_KINDS = frozenset({"positive", "negative", "boundary", "evasion"})
ALLOWED_RULE_TAGS = frozenset({"exact", "subset", "known-fp", "none"})
LANGS = ("de", "fr", "it", "en")
RESERVED_MAIL_SUFFIXES = (
    "example.com", "example.org", "example.net", ".example", ".test", ".invalid",
)

MAX_TITLES = 4
MAX_NAME_TOKENS = 5

# --------------------------------------------------------------------------
# Trigger and title lexicon (per language; "mixed" uses the union)
# --------------------------------------------------------------------------

TRIGGERS = {
    "de": {"Herr", "Herrn", "Frau", "Dr.", "Prof."},
    "fr": {"M.", "Mme", "Mme.", "Mlle", "Me", "Dr", "Dr.", "Pr", "Pr.",
           "Monsieur", "Madame", "Mademoiselle"},
    "it": {"Sig.", "Sig.ra", "Sig.na", "Signor", "Signora", "Signorina",
           "Dott.", "Dott.ssa", "Avv.", "Ing.", "Prof.", "Prof.ssa", "Arch."},
    "en": {"Mr", "Mr.", "Mrs", "Mrs.", "Ms", "Ms.", "Miss", "Dr", "Dr.",
           "Prof", "Prof."},
}

# Tokens consumed between trigger and name (academic titles, role nouns).
TITLES = {
    "de": {"Dr.", "Prof.", "med.", "dent.", "vet.", "phil.", "iur.", "rer.",
           "nat.", "oec.", "h.c.", "lic.", "Dipl.-Ing.", "Doktor", "Professor",
           "Professorin", "Präsident", "Präsidentin", "Direktor", "Direktorin",
           "Pfarrer", "Pfarrerin"},
    "fr": {"Dr", "Dr.", "Pr", "Pr.", "Me", "docteur", "professeur"},
    "it": {"Dott.", "Dott.ssa", "Prof.", "Prof.ssa", "Avv.", "Ing.", "Arch."},
    "en": {"Dr", "Dr.", "Prof", "Prof."},
}

# Lower-case particles allowed only between two name tokens.
PARTICLES = frozenset({"von", "van", "de", "du", "des", "del", "della", "di",
                       "da", "der", "den", "ten", "zu", "dos"})

ELISIONS = ("l'", "L'", "d'", "D'", "l’", "L’", "d’", "D’")
APOSTROPHES = frozenset("'’")
TRAILING_PUNCT = frozenset(",;:!?")
ZERO_WIDTH = frozenset("​‌‍⁠﻿­")


def lexicon(lang: str) -> tuple[set[str], set[str]]:
    langs = LANGS if lang == "mixed" else (lang,)
    trig: set[str] = set()
    tit: set[str] = set()
    for code in langs:
        trig |= TRIGGERS[code]
        tit |= TITLES[code]
    # Accept the exact form and the all-uppercase form, never lower case.
    return trig | {t.upper() for t in trig}, tit | {t.upper() for t in tit}


# --------------------------------------------------------------------------
# Analysis view (Master v0.2 section 03: NFKC as separate view, offset mapping)
# --------------------------------------------------------------------------


def analysis_view(text: str) -> tuple[str, list[int]]:
    """Return (view, index_map); index_map[i] is the original codepoint index
    of view[i]. Zero-width characters are dropped, every other codepoint is
    NFKC-normalised on its own so the mapping stays exact."""
    out: list[str] = []
    index_map: list[int] = []
    for i, ch in enumerate(text):
        if ch in ZERO_WIDTH:
            continue
        for c in unicodedata.normalize("NFKC", ch):
            out.append(c)
            index_map.append(i)
    return "".join(out), index_map


def tokenize(view: str) -> list[tuple[int, str]]:
    """Whitespace tokenizer, single pass. Returns (start, token)."""
    tokens: list[tuple[int, str]] = []
    start = -1
    for i, ch in enumerate(view):
        if ch.isspace():
            if start >= 0:
                tokens.append((start, view[start:i]))
                start = -1
        elif start < 0:
            start = i
    if start >= 0:
        tokens.append((start, view[start:]))
    return tokens


def name_prefix(tok: str) -> int:
    """Length of the valid name prefix of a token, 0 if none.

    Valid: initial ("K.") or capitalised word whose inner hyphens and
    apostrophes are followed by an upper-case letter (Meier-Keller,
    Dell'Orto, O'Connor). A bare single letter is no name token."""
    if not tok or not (tok[0].isalpha() and tok[0].isupper()):
        return 0
    if len(tok) >= 2 and tok[1] == ".":
        return 2
    i = 1
    n = len(tok)
    while i < n:
        ch = tok[i]
        if ch.isalpha():
            i += 1
        elif (ch == "-" or ch in APOSTROPHES) and i + 1 < n and tok[i + 1].isupper():
            i += 1
        else:
            break
    return i if i >= 2 else 0


def strip_elision(tok: str) -> tuple[int, str]:
    for e in ELISIONS:
        if tok.startswith(e) and len(tok) > len(e):
            return len(e), tok[len(e):]
    return 0, tok


def strip_trailing(tok: str) -> tuple[str, bool]:
    if tok and tok[-1] in TRAILING_PUNCT:
        return tok[:-1], True
    return tok, False


def propose(text: str, lang: str) -> list[tuple[int, int]]:
    """Rule part: span proposals (original codepoint offsets) for names that
    follow a salutation or title trigger."""
    triggers, titles = lexicon(lang)
    view, index_map = analysis_view(text)
    tokens = tokenize(view)
    proposals: list[tuple[int, int]] = []
    n = len(tokens)
    k = 0
    while k < n:
        _, raw = tokens[k]
        word, punct = strip_trailing(strip_elision(raw)[1])
        if word not in triggers or punct:
            k += 1
            continue
        j = k + 1
        stopped = False
        titles_seen = 0
        while j < n and titles_seen < MAX_TITLES:
            w, p = strip_trailing(tokens[j][1])
            if w not in titles:
                break
            j += 1
            titles_seen += 1
            if p:
                stopped = True
                break
        if stopped:
            k = j
            continue
        span_start = span_end = -1
        names = 0
        pending_particles = 0
        first_particle = -1
        while j < n and names < MAX_NAME_TOKENS:
            pos, tok = tokens[j]
            if tok in PARTICLES and pending_particles < 2:
                if names == 0 and first_particle < 0:
                    first_particle = pos  # leading particle: "Frau van der Berg"
                pending_particles += 1
                j += 1
                continue
            plen = name_prefix(tok)
            if plen == 0:
                break
            if span_start < 0:
                span_start = first_particle if first_particle >= 0 else pos
            span_end = pos + plen
            names += 1
            pending_particles = 0
            j += 1
            if plen < len(tok):
                break
        if span_start >= 0:
            proposals.append((index_map[span_start], index_map[span_end - 1] + 1))
        # Consumed titles/names are never re-read as triggers.
        k = max(k + 1, j)
    return proposals


# --------------------------------------------------------------------------
# Vector validation
# --------------------------------------------------------------------------


def tag_value(tags: list[str], prefix: str) -> list[str]:
    return [t[len(prefix):] for t in tags if t.startswith(prefix)]


def check_mail_domains(text: str) -> list[str]:
    errors = []
    for tok in text.replace("<", " ").replace(">", " ").split():
        if "@" in tok:
            domain = tok.split("@", 1)[1].rstrip(".,;:)")
            if not domain.endswith(RESERVED_MAIL_SUFFIXES):
                errors.append(f"non-reserved mail domain {domain!r}")
    return errors


def validate(obj: object, line_no: int, seen: set[str]) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return [f"line {line_no}: not an object"]
    keys = set(obj)
    if keys != {"id", "text", "expect", "tags", "note"}:
        errs.append(f"line {line_no}: keys {sorted(keys)}")
        return errs
    vid, text, expect, tags, note = (obj[k] for k in ("id", "text", "expect", "tags", "note"))
    if not isinstance(vid, str) or not vid.startswith("person-name-") or vid in seen:
        errs.append(f"line {line_no}: bad or duplicate id {vid!r}")
    seen.add(vid)
    if not isinstance(text, str) or not text:
        return errs + [f"{vid}: empty text"]
    if not isinstance(note, str) or not note:
        errs.append(f"{vid}: empty note")
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        return errs + [f"{vid}: tags must be list of str"]
    langs = tag_value(tags, "lang:")
    kinds = tag_value(tags, "kind:")
    rules = tag_value(tags, "rule:")
    if len(langs) != 1 or langs[0] not in LANGS + ("mixed",):
        errs.append(f"{vid}: need exactly one lang tag")
    if len(kinds) != 1 or kinds[0] not in ALLOWED_KINDS:
        errs.append(f"{vid}: need exactly one kind tag")
    if len(rules) != 1 or rules[0] not in ALLOWED_RULE_TAGS:
        errs.append(f"{vid}: need exactly one rule tag")
    if not isinstance(expect, list):
        return errs + [f"{vid}: expect must be a list"]
    if kinds and (kinds[0] == "negative") != (len(expect) == 0):
        errs.append(f"{vid}: kind:negative iff expect is empty")
    prev_end = -1
    slices = []
    for e in expect:
        if not isinstance(e, dict) or set(e) != {"type", "start", "end"}:
            errs.append(f"{vid}: bad expect entry {e!r}")
            continue
        s, t = e["start"], e["end"]
        if e["type"] not in ALLOWED_TYPES:
            errs.append(f"{vid}: type {e['type']!r}")
        if not (isinstance(s, int) and isinstance(t, int)) or isinstance(s, bool):
            errs.append(f"{vid}: offsets must be int")
            continue
        if not 0 <= s < t <= len(text):
            errs.append(f"{vid}: offsets out of range [{s},{t})")
            continue
        if s < prev_end:
            errs.append(f"{vid}: spans overlap or unsorted")
        prev_end = t
        sl = text[s:t]
        if sl != sl.strip() or sl[-1] in ",;:'’":
            errs.append(f"{vid}: span {sl!r} has surrounding whitespace/punct")
        slices.append(sl)
    # The note documents the gold slices after "|| spans=" (cross-check).
    if "|| spans=" in note:
        documented = note.split("|| spans=", 1)[1].split("|")
        if documented != slices:
            errs.append(f"{vid}: note spans {documented!r} != slices {slices!r}")
    elif slices:
        errs.append(f"{vid}: positive vector without '|| spans=' in note")
    errs.extend(f"{vid}: {m}" for m in check_mail_domains(text))
    return errs


def check_rule(obj: dict) -> str | None:
    tags = obj["tags"]
    lang = tag_value(tags, "lang:")[0]
    rule = tag_value(tags, "rule:")[0]
    gold = {(e["start"], e["end"]) for e in obj["expect"]}
    props = propose(obj["text"], lang)
    pset = set(props)
    ok = {
        "exact": pset == gold and len(props) == len(gold),
        "subset": bool(pset) and pset < gold,
        "known-fp": bool(pset - gold),
        "none": not props,
    }[rule]
    if ok:
        return None
    shown = [obj["text"][s:t] for s, t in props]
    return f"{obj['id']}: rule:{rule} expected, proposals {props} {shown!r}"


def linear_smoke() -> str | None:
    """Doubling the adversarial input must not much more than double time."""
    def run(n: int) -> float:
        text = ("Herr Prof. Dr. von " + "Anna-Keller von der " * 3) * n
        t0 = time.perf_counter()
        propose(text, "mixed")
        return time.perf_counter() - t0
    t1 = min(run(2000) for _ in range(2))
    t2 = min(run(4000) for _ in range(2))
    ratio = t2 / t1 if t1 > 0 else 0.0
    if ratio > 3.5:
        return f"non-linear runtime suspected (ratio {ratio:.2f})"
    print(f"linear smoke test: 2000 -> 4000 blocks, time ratio {ratio:.2f}")
    return None


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_VECTORS
    errors: list[str] = []
    vectors: list[dict] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8") as fh:
        for no, line in enumerate(fh, 1):
            if not line.strip():
                errors.append(f"line {no}: empty line")
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"line {no}: invalid JSON ({exc.msg})")
                continue
            errs = validate(obj, no, seen)
            errors.extend(errs)
            if not errs:
                vectors.append(obj)
    for obj in vectors:
        msg = check_rule(obj)
        if msg:
            errors.append(msg)
    langs = Counter(tag_value(v["tags"], "lang:")[0] for v in vectors)
    kinds = Counter(tag_value(v["tags"], "kind:")[0] for v in vectors)
    rules = Counter(tag_value(v["tags"], "rule:")[0] for v in vectors)
    spans = sum(len(v["expect"]) for v in vectors)
    if len(vectors) < 30:
        errors.append(f"only {len(vectors)} valid vectors (< 30)")
    for code in LANGS:
        if langs[code] < 5:
            errors.append(f"lang {code}: only {langs[code]} vectors (< 5)")
    for kind in ALLOWED_KINDS:
        if kinds[kind] < 5:
            errors.append(f"kind {kind}: only {kinds[kind]} vectors (< 5)")
    smoke = linear_smoke()
    if smoke:
        errors.append(smoke)
    print(f"vectors: {len(vectors)}, gold spans: {spans}")
    print("lang:", dict(sorted(langs.items())))
    print("kind:", dict(sorted(kinds.items())))
    print("rule:", dict(sorted(rules.items())))
    if errors:
        for e in errors:
            print("FAIL", e)
        print(f"RESULT: FAIL ({len(errors)} errors)")
        return 1
    print("RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
