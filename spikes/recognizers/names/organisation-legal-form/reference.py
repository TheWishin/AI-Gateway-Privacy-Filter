#!/usr/bin/env python3
"""Reference checker for the ORG recognizer (legal-form suffix heuristic).

Spike code for the concept phase, standard library only. Not product code.

What it does:
  1. Reads the JSONL vector file and validates schema and all offsets.
  2. Runs the rule-based part (legal-form suffix plus preceding name span,
     prefix keywords such as "Verein"/"Fondation" plus following name span)
     and compares it with the vectors according to their tag
     rule:exact | rule:none | rule:partial | rule:fp (known false alarm on
     a negative vector; the rule must still propose something so the risk
     stays visible).
  3. Checks the overlap resolution of Master v0.2 section 03 (strongest
     action, then longest span, then stable tie-breaker) on nested
     ORG/PERSON spans under the policy options A and C of the design document.
  4. Checks linear runtime of the rule on adversarial inputs.
Exit code 0 on success, 1 on any failure.

Usage: python3 reference.py [path/to/organisation-legal-form.jsonl]
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

DEFAULT_VECTORS = (
    Path(__file__).resolve().parents[4]
    / "tests/fixtures/recognizers/names/organisation-legal-form.jsonl"
)

ALLOWED_TYPES = {"ORG", "PERSON"}
CATEGORIES = {"positive", "negative", "boundary", "evasion"}
LANGS = {"de", "fr", "it", "en"}
RULE_TAGS = {"exact", "none", "partial", "fp"}
MIN_VECTORS = 30
MIN_PER_LANG = 5
REPEATS = 5  # timing runs per input size in the linear-runtime check

# Characters removed in the analysis view (zero-width and soft hyphen).
INVISIBLE = {"​", "‌", "‍", "⁠", "﻿", "­"}

# Legal-form suffixes, longer alternatives first. Only literals, single-char
# classes and bounded optional parts: no nested or unbounded quantifiers, so
# the work per start position is constant and the scan is linear.
SUFFIX_RE = re.compile(
    r"(?<![\w\-.&])(?:"
    r"(?P<SARL>(?i:s\.\s?[àa]\.?\s?r\.\s?l\.|s[àa]rl))"
    r"|(?P<SAGL>(?i:sagl))"
    r"|(?P<GMBH>(?i:g\.\s?m\.\s?b\.\s?h\.|gmbh))"
    r"|(?P<KLG>(?i:klg|kollektivgesellschaft))"
    r"|(?P<SNC>S\.\s?N\.\s?C\.|SNC)"
    r"|(?P<AG>A\.\s?G\.|AG|Aktiengesellschaft)"
    r"|(?P<SA>S\.\s?A\.|SA)"
    r"|(?P<LTD>(?i:ltd\.?)|Limited)"
    r"|(?P<INC>(?i:inc\.?))"
    r"|(?P<COOP>Genossenschaft)"
    r"|(?P<ASSOC>Verein)"
    r"|(?P<FOUND>Stiftung)"
    r")(?![\w\-/])"
)

# Keywords that may precede the name ("Verein Musikfreunde Seeberg").
PREFIX_RE = re.compile(
    r"(?<![\w\-])(?:Verein|Stiftung|Genossenschaft|Fondation|Association"
    r"|Coopérative|Fondazione|Associazione|Cooperativa"
    r"|[A-ZÄÖÜ][a-zäöü]{1,30}(?:verein|stiftung|genossenschaft))(?![\w\-])"
)
# German compounds on -stiftung that are not organisations.
COMPOUND_EXCLUDE = {"Anstiftung", "Brandstiftung", "Unruhestiftung",
                    "Sinnstiftung", "Friedensstiftung"}

MAX_NAME_TOKENS = 5
MAX_TOKEN_LEN = 64
TOKEN_EXTRA = set("&+'’-«»\".")
CONNECTORS = {"&", "+", "und", "et", "e", "and", "y", "de", "du", "des", "di",
              "della", "von", "van"}
STOP = {
    # de
    "die", "der", "das", "den", "dem", "des", "ein", "eine", "einer", "einem",
    "einen", "bei", "mit", "von", "für", "an", "auf", "aus", "nach", "zu",
    "zur", "zum", "im", "in", "am", "heute", "gestern", "morgen", "bitte",
    "danke", "liebe", "lieber", "hallo", "grüezi", "sehr", "firma",
    "unternehmen", "gesellschaft", "kunde", "kundin", "mandant", "mandantin",
    "lieferant", "lieferantin", "rechnung", "herr", "frau", "dr", "dr.",
    "kanton", "kt", "kt.", "gemeinde", "stadt", "laut", "gemäss", "wir",
    "ich", "sie", "er", "es", "unsere", "unser",
    # fr
    "la", "le", "les", "un", "une", "chez", "avec", "pour", "par", "à", "au",
    "aux", "société", "entreprise", "madame", "monsieur", "bonjour", "merci",
    "canton",
    # it
    "il", "lo", "i", "gli", "presso", "con", "per", "da", "ditta",
    "società", "azienda", "signor", "signora", "buongiorno", "grazie",
    "cantone",
    # en
    "the", "a", "an", "at", "with", "for", "from", "by", "to", "of",
    "company", "firm", "client", "customer", "mr", "mrs", "ms", "dear",
    "hello", "thanks", "please", "contact", "our", "we",
}


def analysis_view(text: str) -> tuple[str, list[int]]:
    """NFKC per code point, invisible characters removed, with offset map."""
    out: list[str] = []
    mapping: list[int] = []
    for i, ch in enumerate(text):
        if ch in INVISIBLE:
            continue
        for n in unicodedata.normalize("NFKC", ch):
            out.append(n)
            mapping.append(i)
    return "".join(out), mapping


def _is_tok_char(c: str) -> bool:
    return c.isalnum() or c in TOKEN_EXTRA


def _classify(tok: str) -> str:
    """Return 'name', 'connector', 'postcode' or 'stop'."""
    core = tok.strip("«»\"'’")
    if not core:
        return "stop"
    if core.isdigit() and len(core) == 4:
        return "postcode"
    if core in {"&", "+"}:
        return "connector"
    if core in CONNECTORS:  # lower-case particles only
        return "connector"
    if core.lower() in STOP:
        return "stop"
    first = next((c for c in core if c.isalnum()), "")
    if first and (first.isupper() or first.isdigit()):
        return "name"
    return "stop"


def _extend_left(s: str, pos: int) -> int | None:
    """Start of the name span that ends with one space before pos, or None.

    Walks at most MAX_NAME_TOKENS + 2 tokens of at most MAX_TOKEN_LEN chars:
    constant work per suffix match. A connector is accepted only between
    name tokens; the span always starts with a name token.
    """
    start = None
    i = pos
    for _ in range(MAX_NAME_TOKENS + 2):
        if i == 0 or s[i - 1] != " ":
            break
        j = i - 1
        k = j
        while k > 0 and _is_tok_char(s[k - 1]) and j - k < MAX_TOKEN_LEN:
            k -= 1
        if k == j:
            break
        kind = _classify(s[k:j])
        if kind == "postcode":
            return None  # "5000 Aarau AG": canton code, not a legal form
        if kind == "stop":
            break
        if kind == "name":
            start = k
        i = k
    return start


def _extend_right(s: str, pos: int) -> int | None:
    """End of the name span that starts one space after pos, or None."""
    end = None
    i = pos
    for _ in range(MAX_NAME_TOKENS):
        if i >= len(s) or s[i] != " ":
            break
        k = i + 1
        j = k
        while j < len(s) and _is_tok_char(s[j]) and j - k < MAX_TOKEN_LEN:
            j += 1
        tok = s[k:j].rstrip(".")
        if not tok:
            break
        kind = _classify(tok)
        if kind in ("stop", "postcode"):
            break
        if kind == "name":
            end = k + len(tok)
        i = k + len(tok)
        if len(tok) != j - k:  # sentence dot ends the name
            break
    return end


def find_org_candidates(text: str) -> list[tuple[int, int, str]]:
    """Rule-based ORG proposals as (start, end, form) in original offsets."""
    s, m = analysis_view(text)
    found: set[tuple[int, int, str]] = set()
    used_keywords: set[int] = set()
    for mt in SUFFIX_RE.finditer(s):
        left = _extend_left(s, mt.start())
        if left is not None:
            found.add((left, mt.end(), mt.lastgroup or "?"))
            used_keywords.add(mt.start())
    for mt in PREFIX_RE.finditer(s):
        if mt.start() in used_keywords or mt.group(0) in COMPOUND_EXCLUDE:
            continue
        right = _extend_right(s, mt.end())
        if right is not None:
            found.add((mt.start(), right, "PREFIX"))
    return [(m[a], m[b - 1] + 1, form) for a, b, form in sorted(found)]


# Overlap resolution, Master v0.2 section 03: strongest action, then longest
# span, then stable tie-breaker. The tie-breaker follows keys K3-K5 of
# docs/design/pipeline/core/spannen-zusammenfuehrung.md (length, start, type
# by code point); the source key K2 is not modelled because all vector spans
# are treated as coming from the same source.
RANK = {"BLOCK": 3, "REDACT": 2, "PSEUDONYMIZE": 1, "ALLOW": 0}
OPTIONS = {
    "A": {"ORG": "PSEUDONYMIZE", "PERSON": "PSEUDONYMIZE"},
    "C": {"ORG": "ALLOW", "PERSON": "PSEUDONYMIZE"},
}


def resolve(spans: list[dict], actions: dict[str, str]) -> list[dict]:
    """Non-overlapping winners that lead to a transformation (action > ALLOW)."""
    order = sorted(
        spans,
        key=lambda d: (-RANK[actions[d["type"]]], -(d["end"] - d["start"]),
                       d["start"], d["type"]),
    )
    winners: list[dict] = []
    for d in order:
        if all(d["end"] <= w["start"] or d["start"] >= w["end"] for w in winners):
            winners.append(d)
    return sorted((w for w in winners if RANK[actions[w["type"]]] > 0),
                  key=lambda d: d["start"])


def validate(lines: list[str]) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    recs: list[dict] = []
    seen: set[str] = set()
    for n, line in enumerate(lines, 1):
        try:
            r = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {n}: invalid JSON ({exc.msg})")
            continue
        if not isinstance(r, dict):
            errors.append(f"line {n}: not an object")
            continue
        rid = r.get("id")
        where = f"line {n} ({rid})"
        if set(r) != {"id", "text", "expect", "tags", "note"}:
            errors.append(f"{where}: keys {sorted(r)}")
            continue
        if not isinstance(rid, str) or not rid or rid in seen:
            errors.append(f"{where}: id missing or duplicate")
        seen.add(rid)
        text, expect, tags = r["text"], r["expect"], r["tags"]
        if not isinstance(text, str) or not text:
            errors.append(f"{where}: text")
            continue
        if not isinstance(r["note"], str) or not r["note"]:
            errors.append(f"{where}: note")
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            errors.append(f"{where}: tags")
            continue
        cats = [t for t in tags if t in CATEGORIES]
        langs = [t[5:] for t in tags if t.startswith("lang:")]
        rules = [t[5:] for t in tags if t.startswith("rule:")]
        if len(cats) != 1 or len(langs) != 1 or langs[0] not in LANGS \
                or len(rules) != 1 or rules[0] not in RULE_TAGS:
            errors.append(f"{where}: need one category, one lang:, one rule: tag")
            continue
        if not isinstance(expect, list):
            errors.append(f"{where}: expect")
            continue
        ok = True
        for e in expect:
            if not isinstance(e, dict) or set(e) != {"type", "start", "end"} \
                    or e["type"] not in ALLOWED_TYPES \
                    or not all(type(e[k]) is int for k in ("start", "end")) \
                    or not 0 <= e["start"] < e["end"] <= len(text):
                errors.append(f"{where}: bad span {e}")
                ok = False
                continue
            frag = text[e["start"]:e["end"]]
            if frag != frag.strip():
                errors.append(f"{where}: span has outer whitespace {frag!r}")
            before = text[e["start"] - 1] if e["start"] > 0 else " "
            after = text[e["end"]] if e["end"] < len(text) else " "
            if before.isalnum() or after.isalnum():
                errors.append(f"{where}: span splits a word {frag!r}")
        if not ok:
            continue
        orgs = [e for e in expect if e["type"] == "ORG"]
        for p in (e for e in expect if e["type"] == "PERSON"):
            if not any(o["start"] <= p["start"] and p["end"] <= o["end"] for o in orgs):
                errors.append(f"{where}: PERSON not nested in an ORG span")
        if cats[0] == "negative" and expect:
            errors.append(f"{where}: negative vector must have expect []")
        if cats[0] != "negative" and not orgs:
            errors.append(f"{where}: non-negative vector without ORG span")
        r["_cat"], r["_lang"], r["_rule"] = cats[0], langs[0], rules[0]
        recs.append(r)
    return recs, errors


def check_rules(recs: list[dict]) -> list[str]:
    errors = []
    for r in recs:
        got = [(a, b) for a, b, _ in find_org_candidates(r["text"])]
        want = [(e["start"], e["end"]) for e in r["expect"] if e["type"] == "ORG"]
        mode = r["_rule"]
        if mode == "exact" and got != want:
            errors.append(f"{r['id']}: rule:exact expected {want}, got {got}")
        elif mode == "none" and got:
            errors.append(f"{r['id']}: rule:none expected [], got {got}")
        elif mode == "partial":
            overlap = bool(got) and all(
                any(a < wb and wa < b for wa, wb in want) for a, b in got)
            if not overlap or got == want:
                errors.append(f"{r['id']}: rule:partial expected overlap with "
                              f"{want} but not equal, got {got}")
        elif mode == "fp" and (want or not got):
            errors.append(f"{r['id']}: rule:fp needs expect [] and a rule "
                          f"proposal, got {got}")
    return errors


def check_resolution(recs: list[dict]) -> tuple[int, list[str]]:
    errors, n = [], 0
    for r in recs:
        if {e["type"] for e in r["expect"]} != {"ORG", "PERSON"}:
            continue
        n += 1
        a = [d["type"] for d in resolve(r["expect"], OPTIONS["A"])]
        c = [d["type"] for d in resolve(r["expect"], OPTIONS["C"])]
        if a != ["ORG"]:
            errors.append(f"{r['id']}: option A should transform ORG only, got {a}")
        if c != ["PERSON"]:
            errors.append(f"{r['id']}: option C should transform PERSON only, got {c}")
    return n, errors


def check_linear() -> tuple[str, list[str]]:
    units = {
        "names": "Muster ",
        "dots": "A.",
        "sarl": "S.à r.",
        "letters": "a",
        "prefix": "Vereinverein ",
        "suffixes": "& Muster AG ",
    }
    errors, report = [], []
    for name, unit in units.items():
        times = []
        for size in (20_000, 40_000):
            s = (unit * (size // len(unit) + 1))[:size] + " AG"
            best = float("inf")
            for _ in range(REPEATS):  # best of n: damps scheduler noise
                t0 = time.perf_counter()
                find_org_candidates(s)
                best = min(best, time.perf_counter() - t0)
            times.append(best)
        ratio = times[1] / max(times[0], 1e-6)
        report.append(f"{name} {times[0]*1000:.0f}/{times[1]*1000:.0f} ms")
        if times[1] > 2.0 or ratio > 3.5:
            errors.append(f"linear check {name}: {times} ratio {ratio:.2f}")
    return ", ".join(report), errors


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_VECTORS
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    recs, errors = validate(lines)
    if len(recs) < MIN_VECTORS:
        errors.append(f"only {len(recs)} valid vectors (< {MIN_VECTORS})")
    for lang in sorted(LANGS):
        k = sum(r["_lang"] == lang for r in recs)
        if k < MIN_PER_LANG:
            errors.append(f"lang {lang}: {k} vectors (< {MIN_PER_LANG})")
    errors += check_rules(recs)
    n_res, res_err = check_resolution(recs)
    errors += res_err
    lin_report, lin_err = check_linear()
    errors += lin_err

    by_cat = {c: sum(r["_cat"] == c for r in recs) for c in sorted(CATEGORIES)}
    by_lang = {g: sum(r["_lang"] == g for r in recs) for g in sorted(LANGS)}
    by_rule = {t: sum(r["_rule"] == t for r in recs) for t in sorted(RULE_TAGS)}
    spans = sum(len(r["expect"]) for r in recs)
    print(f"vectors: {len(recs)}  spans: {spans}")
    print(f"categories: {by_cat}")
    print(f"languages: {by_lang}")
    print(f"rule tags: {by_rule}")
    print(f"overlap resolution (options A, C) checked on {n_res} nested ORG/PERSON vectors")
    print(f"linear runtime 20k/40k chars: {lin_report}")
    for e in errors:
        print("FAIL", e)
    print("RESULT:", "OK" if not errors else f"{len(errors)} failure(s)")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
