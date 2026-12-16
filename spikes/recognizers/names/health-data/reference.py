#!/usr/bin/env python3
"""Reference checker for the HEALTH recognizer type (spike, not product code).

Reads tests/fixtures/recognizers/names/health-data.jsonl, validates schema and
all offsets (Unicode code points, half-open), checks the rule-based trigger
lexicon against the rule:* tag of every vector and runs a linear-time smoke
test. Standard library only. Exit code 0 on success, 1 on any failure.

The trigger lexicon only yields candidates. It never produces a HEALTH span;
spans are gold annotations for the local classifier.
"""
from __future__ import annotations

import json
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEFAULT_VECTORS = REPO / "tests/fixtures/recognizers/names/health-data.jsonl"

ALLOWED_KEYS = {"id", "text", "expect", "tags", "note"}
LANGS = {"de", "fr", "it", "en", "gsw"}
KINDS = {"positive", "negative", "boundary", "evasion"}
RULES = {"hit", "none"}
FLAGS = {"HEALTH", "none"}
EDGE_FORBIDDEN = set(" \t\n\r,;:!?()[]{}«»\"'‹›“”„.")
ZERO_WIDTH = {"​", "‌", "‍", "⁠", "﻿", "­"}
RESERVED_MAIL = ("example.com", "example.org", "example.net", ".example", ".test", ".invalid")
MIN_VECTORS = 30
MIN_PER_LANG = 5  # de, fr, it, en
MIN_PER_KIND = 5

# Trigger lexicon, already folded (NFKC, accents stripped, casefolded).
# A trailing "*" on the last token means prefix match on that token.
LEXICON = [
    # DE
    "diagnos*", "arztzeugnis*", "krankgeschrieben", "krankschreibung*",
    "arbeitsunfahig*", "behinderung*", "therapie*", "medikament*",
    "hospitalisiert*", "spital*", "iv rente*", "krankheitsbedingt*",
    # FR
    "certificat medical", "arret maladie", "arret de travail",
    "incapacite de travail", "conge maladie", "handicap*", "traitement*",
    "medicament*", "hospitalis*", "ordonnance",
    # IT
    "certificato medico", "in malattia", "incapacita lavorativa",
    "inabile al lavoro", "disabilita", "invalidita", "terapi*", "farmac*",
    "ricoverat*", "prescritt*", "ricetta medica",
    # EN
    "sick leave", "sick note", "medical certificate", "unfit for work",
    "disabilit*", "treatment*", "medication*", "prescri*", "hospitali*",
]


def fold_view(text: str) -> tuple[str, list[int]]:
    """Analysis view plus index map (view position -> original position)."""
    chars: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        if ch in ZERO_WIDTH:
            continue
        s = unicodedata.normalize("NFKC", ch)
        s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
        for c in s.casefold():
            chars.append(c)
            idx.append(i)
    return "".join(chars), idx


def tokenize(view: str) -> list[tuple[str, int, int]]:
    """Single pass: maximal runs of alphanumeric characters."""
    toks: list[tuple[str, int, int]] = []
    start = -1
    for i, c in enumerate(view):
        if c.isalnum():
            if start < 0:
                start = i
        elif start >= 0:
            toks.append((view[start:i], start, i))
            start = -1
    if start >= 0:
        toks.append((view[start:], start, len(view)))
    return toks


def compile_lexicon(entries: list[str]):
    exact_single: set[str] = set()
    prefix_single: list[str] = []
    multi: dict[str, list[tuple[tuple[str, ...], bool]]] = {}
    for e in entries:
        parts = e.split()
        is_prefix = parts[-1].endswith("*")
        if is_prefix:
            parts[-1] = parts[-1][:-1]
        if len(parts) == 1:
            (prefix_single.append(parts[0]) if is_prefix else exact_single.add(parts[0]))
        else:
            multi.setdefault(parts[0], []).append((tuple(parts), is_prefix))
    return exact_single, prefix_single, multi


COMPILED = compile_lexicon(LEXICON)
MAX_TOKENS = max(len(e.split()) for e in LEXICON)


def find_candidates(text: str) -> list[tuple[int, int, str]]:
    """Return candidate trigger positions in original offsets. Linear in len(text)."""
    exact_single, prefix_single, multi = COMPILED
    view, idx = fold_view(text)
    toks = tokenize(view)
    out: list[tuple[int, int, str]] = []
    for k, (tok, s, e) in enumerate(toks):
        term = None
        if tok in exact_single or any(tok.startswith(p) for p in prefix_single):
            term = tok
        for parts, is_prefix in multi.get(tok, ()):
            n = len(parts)
            if k + n > len(toks):
                continue
            window = [t[0] for t in toks[k:k + n]]
            ok = all(window[j] == parts[j] for j in range(n - 1))
            last = window[-1]
            ok = ok and (last.startswith(parts[-1]) if is_prefix else last == parts[-1])
            if ok:
                term = " ".join(parts)
                e = toks[k + n - 1][2]
                break
        if term is not None:
            out.append((idx[s], idx[e - 1] + 1, term))
    return out


def check_row(row: dict, seen: set[str], errors: list[str]) -> dict | None:
    if not isinstance(row, dict):
        errors.append(f"row is {type(row).__name__}, expected JSON object")
        return None
    rid = row.get("id", "?")

    def err(msg: str) -> None:
        errors.append(f"{rid}: {msg}")

    if set(row) != ALLOWED_KEYS:
        err(f"keys {sorted(row)} != {sorted(ALLOWED_KEYS)}")
        return None
    if not isinstance(rid, str) or not rid.startswith("health-data-"):
        err("bad id")
    if rid in seen:
        err("duplicate id")
    seen.add(rid)
    text, expect, tags, note = row["text"], row["expect"], row["tags"], row["note"]
    if not isinstance(text, str) or not text:
        err("text must be non-empty string")
        return None
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        err("tags must be list of strings")
        return None
    if not isinstance(note, str) or not note:
        err("note must be non-empty string")

    def one(prefix: str, allowed: set[str]) -> str | None:
        vals = [t.split(":", 1)[1] for t in tags if t.startswith(prefix + ":")]
        if len(vals) != 1 or vals[0] not in allowed:
            err(f"need exactly one {prefix}: tag from {sorted(allowed)}, got {vals}")
            return None
        return vals[0]

    lang, kind, rule, flag = one("lang", LANGS), one("kind", KINDS), one("rule", RULES), one("flag", FLAGS)
    if not isinstance(expect, list):
        err("expect must be a list")
        return None
    prev_end = -1
    slices = []
    for sp in expect:
        if not isinstance(sp, dict) or set(sp) != {"type", "start", "end"}:
            err(f"bad span object {sp}")
            continue
        if sp["type"] != "HEALTH":
            err(f"type {sp['type']} != HEALTH")
        s, e = sp["start"], sp["end"]
        if not (isinstance(s, int) and isinstance(e, int)) or isinstance(s, bool) or isinstance(e, bool):
            err("offsets must be int")
            continue
        if not (0 <= s < e <= len(text)):
            err(f"offsets out of range [{s},{e}) len={len(text)}")
            continue
        if s < prev_end:
            err("spans not sorted or overlapping")
        prev_end = e
        sl = text[s:e]
        if sl[0] in EDGE_FORBIDDEN or sl[-1] in EDGE_FORBIDDEN:
            err(f"span [{s},{e}) has whitespace or punctuation at edge: {sl!r}")
        if sl[0] in ZERO_WIDTH or sl[-1] in ZERO_WIDTH:
            err(f"span [{s},{e}) starts or ends with zero-width char")
        slices.append(sl)
    # Invariants between expect and tags.
    if flag is not None and (flag == "HEALTH") != bool(expect):
        err("flag:HEALTH must be set exactly when expect is non-empty")
    if kind in ("positive", "evasion") and not expect:
        err(f"kind:{kind} needs at least one span")
    if kind == "negative" and expect:
        err("kind:negative must have empty expect")
    # Note convention: '|| spans=a|b' equals the actual slices.
    if "|| spans=" in note:
        claimed = note.split("|| spans=", 1)[1]
        if claimed != "|".join(slices):
            err(f"note spans {claimed!r} != slices {'|'.join(slices)!r}")
    elif expect:
        err("note lacks '|| spans=' for annotated vector")
    # Synthetic data: reserved e-mail domains only.
    for word in text.replace(",", " ").split():
        if "@" in word:
            dom = word.split("@", 1)[1].rstrip(".;:)").lower()
            if not (dom in RESERVED_MAIL or dom.endswith(RESERVED_MAIL)):
                err(f"non-reserved e-mail domain {dom}")
    # Rule-based part against the rule:* tag.
    cands = find_candidates(text)
    for cs, ce, _term in cands:
        if not (0 <= cs < ce <= len(text)):
            err("candidate offsets out of range")
    if rule is not None and (rule == "hit") != bool(cands):
        err(f"rule:{rule} but candidates={[(text[a:b], t) for a, b, t in cands]}")
    return {"lang": lang, "kind": kind, "rule": rule, "spans": len(expect), "cands": len(cands)}


def linear_smoke() -> tuple[float, bool]:
    block = "krank vor Lachen arr3t sick and tired diagnos in in in malattia " + "a" * 40 + " "
    def run(n: int) -> float:
        t = "".join([block] * n)
        t0 = time.perf_counter()
        find_candidates(t)
        return time.perf_counter() - t0
    run(200)  # warm-up
    small = min(run(1000) for _ in range(3))
    big = min(run(2000) for _ in range(3))
    ratio = big / small if small > 0 else 0.0
    return ratio, ratio < 3.5


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_VECTORS
    errors: list[str] = []
    seen: set[str] = set()
    stats = []
    with path.open(encoding="utf-8") as fh:
        for ln, line in enumerate(fh, 1):
            if not line.strip():
                errors.append(f"line {ln}: empty line")
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"line {ln}: invalid JSON ({exc.msg})")
                continue
            r = check_row(row, seen, errors)
            if r:
                stats.append(r)
    lang = Counter(s["lang"] for s in stats)
    kind = Counter(s["kind"] for s in stats)
    rule = Counter(s["rule"] for s in stats)
    if len(stats) < MIN_VECTORS:
        errors.append(f"only {len(stats)} vectors, need {MIN_VECTORS}")
    for lg in ("de", "fr", "it", "en"):
        if lang[lg] < MIN_PER_LANG:
            errors.append(f"lang {lg}: {lang[lg]} < {MIN_PER_LANG}")
    for kd in sorted(KINDS):
        if kind[kd] < MIN_PER_KIND:
            errors.append(f"kind {kd}: {kind[kd]} < {MIN_PER_KIND}")
    # Rule-part confusion on vector level (not a benchmark in the sense of Master §10).
    pos_hit = sum(1 for s in stats if s["spans"] and s["cands"])
    pos_miss = sum(1 for s in stats if s["spans"] and not s["cands"])
    neg_hit = sum(1 for s in stats if not s["spans"] and s["cands"])
    neg_quiet = sum(1 for s in stats if not s["spans"] and not s["cands"])
    ratio, linear_ok = linear_smoke()
    if not linear_ok:
        errors.append(f"linear smoke test failed, ratio {ratio:.2f}")
    print(f"linear smoke test: 1000 -> 2000 blocks, time ratio {ratio:.2f}")
    print(f"vectors: {len(stats)}, gold spans: {sum(s['spans'] for s in stats)}")
    print(f"lang: {dict(sorted(lang.items()))}")
    print(f"kind: {dict(sorted(kind.items()))}")
    print(f"rule: {dict(sorted(rule.items()))}")
    print(f"rule vs gold (vector level): flagged+candidate={pos_hit}, flagged+no-candidate={pos_miss}, "
          f"unflagged+candidate={neg_hit}, unflagged+no-candidate={neg_quiet}")
    for e in errors:
        print("ERROR", e)
    print("RESULT:", "FAIL" if errors else "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
