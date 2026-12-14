#!/usr/bin/env python3
"""Validator for the synthetic French gold set (standard library only).

Usage:
    python3 validate.py                 # validate all *.jsonl next to this file
    python3 validate.py FILE [FILE ...] # validate selected files
    python3 validate.py --stats         # also print counts per type and domain
    python3 validate.py --no-counts ... # skip the per-file size/negative-share checks

Exit code 0 when no errors were found, 1 otherwise. Warnings do not fail.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent

DOMAINS = {
    "treuhand", "lohn-hr", "kanzlei", "arztpraxis", "versicherung", "immobilien",
    "gemeinde", "it-support", "kundendienst", "schule", "bank", "alltag-gemischt",
}
TYPES = {
    "PERSON", "EMAIL", "PHONE", "ADDRESS", "CH_AHV", "IBAN", "CARD",
    "SECRET", "HIGH_RISK", "CONFIDENTIAL",
}
KNOWN_TAGS = {
    "lookalike", "injection", "evasion", "multi", "long", "negative", "mixed-de",
    "hard-negative", "fr-CH", "fr-FR",
}
ALLOWED_EMAIL_SUFFIXES = (
    "example.com", "example.org", "example.net", ".example", ".test", ".invalid",
)
MIN_PER_FILE, MAX_PER_FILE = 40, 60
NEG_MIN, NEG_MAX = 0.18, 0.35

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
# Provider key formats that must never appear contiguously in a file.
FORBIDDEN_RAW = [
    re.compile(r"sk-(?:ant-|proj-|live_|test_)?[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b(?:ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:rk|pk|sk)_(?:live|test)_[A-Za-z0-9]{16,}"),
]
ID_RE = re.compile(r"^fr-([a-z-]+)-(\d{4})$")
ZERO_WIDTH = {"​", "‌", "‍", "⁠", "﻿", "­"}


def normalize_alnum(value: str) -> str:
    return "".join(ch for ch in value if ch.isalnum() and ch not in ZERO_WIDTH)


def ean13_ok(digits: str) -> bool:
    if len(digits) != 13 or not digits.isdigit():
        return False
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits[:12]))
    return (10 - total % 10) % 10 == int(digits[12])


def iban_ok(value: str) -> bool:
    v = value.upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", v):
        return False
    lengths = {"CH": 21, "LI": 21, "FR": 27, "DE": 22, "MC": 27, "BE": 16, "LU": 20, "IT": 27}
    if v[:2] in lengths and len(v) != lengths[v[:2]]:
        return False
    rearranged = v[4:] + v[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def luhn_ok(digits: str) -> bool:
    if not digits.isdigit() or not 12 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


AHV_SCAN = re.compile(r"756[.\s -]?\d{4}[.\s -]?\d{4}[.\s -]?\d{2}")
IBAN_SCAN = re.compile(r"\b(?:CH|FR)\d{2}(?:[  ]?[A-Z0-9]{4}){3,6}(?:[  ]?[A-Z0-9]{1,3})?\b")
CARD_SCAN = re.compile(r"\b(?:\d[  -]?){13,19}\b")


def check_record(rec: dict, where: str, errors: list, warnings: list) -> tuple[str, list]:
    def err(msg: str) -> None:
        errors.append(f"{where}: {msg}")

    def warn(msg: str) -> None:
        warnings.append(f"{where}: {msg}")

    for key in ("id", "lang", "domain", "entities", "tags", "note"):
        if key not in rec:
            err(f"missing field '{key}'")
    if ("text" in rec) == ("text_parts" in rec):
        err("exactly one of 'text' or 'text_parts' is required")
        return "", []
    if "text_parts" in rec:
        parts = rec["text_parts"]
        if not isinstance(parts, list) or len(parts) < 2 or not all(isinstance(p, str) for p in parts):
            err("'text_parts' must be a list of at least two strings")
            return "", []
        text = "".join(parts)
    else:
        text = rec["text"]
        if not isinstance(text, str) or not text.strip():
            err("'text' must be a non-empty string")
            return "", []
    if rec.get("lang") != "fr":
        err("lang must be 'fr'")
    domain = rec.get("domain")
    if domain not in DOMAINS:
        err(f"unknown domain {domain!r}")
    m = ID_RE.match(str(rec.get("id", "")))
    if not m or m.group(1) != domain:
        err(f"id {rec.get('id')!r} must look like fr-{domain}-0001")
    tags = rec.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        err("tags must be a list of strings")
        tags = []
    for t in tags:
        if t not in KNOWN_TAGS:
            warn(f"unusual tag {t!r}")
    if not isinstance(rec.get("note", ""), str):
        err("note must be a string")

    ents = rec.get("entities", [])
    if not isinstance(ents, list):
        err("entities must be a list")
        return text, []
    spans = []
    for j, ent in enumerate(ents):
        if not isinstance(ent, dict):
            err(f"entity {j} is not an object")
            continue
        etype, start, end = ent.get("type"), ent.get("start"), ent.get("end")
        if etype not in TYPES:
            err(f"entity {j}: unknown type {etype!r}")
        if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(text)):
            err(f"entity {j}: bad offsets {start!r}-{end!r} (len {len(text)})")
            continue
        if "text_parts" in ent:
            etext = "".join(ent["text_parts"])
        else:
            etext = ent.get("text")
        if text[start:end] != etext:
            err(f"entity {j} ({etype}): text[{start}:{end}]={text[start:end]!r} != {etext!r}")
            continue
        if etext != etext.strip():
            err(f"entity {j} ({etype}): span has leading/trailing whitespace")
        spans.append((start, end, etype))
        evasive = "evasion" in tags
        norm = normalize_alnum(etext)
        if etype == "CH_AHV":
            if norm.isdigit():
                if not norm.startswith("756") or not ean13_ok(norm):
                    err(f"entity {j}: CH_AHV fails prefix/EAN-13 check")
            elif not evasive:
                err(f"entity {j}: CH_AHV not numeric and record not tagged 'evasion'")
        elif etype == "IBAN":
            if re.fullmatch(r"[A-Za-z]{2}\d{2}[A-Za-z0-9]+", norm):
                if not iban_ok(norm):
                    err(f"entity {j}: IBAN fails MOD-97/length check")
                elif norm[:2].upper() not in ("CH", "FR", "LI", "MC"):
                    warn(f"entity {j}: IBAN country {norm[:2]} outside CH/FR")
            elif not evasive:
                err(f"entity {j}: IBAN malformed and record not tagged 'evasion'")
        elif etype == "CARD":
            if norm.isdigit():
                if not luhn_ok(norm):
                    err(f"entity {j}: CARD fails Luhn check")
            elif not evasive:
                err(f"entity {j}: CARD not numeric and record not tagged 'evasion'")
        elif etype == "EMAIL":
            em = EMAIL_RE.search(etext.replace("​", ""))
            if em and not em.group(1).lower().endswith(ALLOWED_EMAIL_SUFFIXES):
                err(f"entity {j}: e-mail domain not reserved")
            if not em and not evasive:
                warn(f"entity {j}: EMAIL span does not look like an address")

    # overlaps between entities of the same type are errors; nested HIGH_RISK is allowed
    spans.sort()
    for a, b in zip(spans, spans[1:]):
        if b[0] < a[1] and a[2] == b[2]:
            err(f"overlapping {a[2]} spans {a[:2]} and {b[:2]}")

    # every e-mail anywhere in the text must use a reserved domain
    for em in EMAIL_RE.finditer(text):
        if not em.group(1).lower().endswith(ALLOWED_EMAIL_SUFFIXES):
            err("text contains an e-mail address outside reserved domains")

    # potential misses: valid identifiers present in the text but not annotated
    def covered(s: int, e: int, types: set) -> bool:
        return any(st <= s and e <= en and t in types for st, en, t in spans) or any(
            st < e and s < en and t in types for st, en, t in spans)

    for mm in AHV_SCAN.finditer(text):
        d = normalize_alnum(mm.group())
        if ean13_ok(d) and not covered(mm.start(), mm.end(), {"CH_AHV", "HIGH_RISK", "SECRET"}):
            err(f"valid AVS number at {mm.start()} not annotated")
    for mm in IBAN_SCAN.finditer(text):
        if iban_ok(normalize_alnum(mm.group())) and not covered(mm.start(), mm.end(), {"IBAN", "SECRET"}):
            err(f"valid IBAN at {mm.start()} not annotated")
    for mm in CARD_SCAN.finditer(text):
        d = normalize_alnum(mm.group())
        if len(d) in (15, 16) and luhn_ok(d) and d[0] in "3456" and not covered(
                mm.start(), mm.end(), {"CARD", "CH_AHV", "IBAN", "SECRET", "PHONE"}):
            warn(f"Luhn-valid card-like number at {mm.start()} not annotated")

    if "lookalike" in tags and not ents:
        pass
    if not ents and "multi" in tags:
        err("tag 'multi' on a record without entities")
    if len(ents) < 2 and "multi" in tags:
        err("tag 'multi' needs at least two entities")
    return text, spans


def validate(paths: list[Path], check_counts: bool, stats: bool) -> int:
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: dict[str, str] = {}
    type_by_domain: dict[str, Counter] = defaultdict(Counter)
    totals: Counter = Counter()
    tag_totals: Counter = Counter()

    for path in paths:
        raw = path.read_bytes()
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"{path.name}: not valid UTF-8")
            continue
        if "ß" in content:
            errors.append(f"{path.name}: contains sharp s (repository rule: use 'ss')")
        records = 0
        negatives = 0
        expected_domain = path.stem
        for lineno, line in enumerate(content.splitlines(), 1):
            where = f"{path.name}:{lineno}"
            if not line.strip():
                errors.append(f"{where}: empty line")
                continue
            for pat in FORBIDDEN_RAW:
                if pat.search(line):
                    errors.append(f"{where}: contiguous provider-key format in raw line (use text_parts)")
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"{where}: invalid JSON ({exc.msg})")
                continue
            if not isinstance(rec, dict):
                errors.append(f"{where}: not a JSON object")
                continue
            records += 1
            rid = rec.get("id")
            if rid in seen_ids:
                errors.append(f"{where}: duplicate id {rid!r} (also {seen_ids[rid]})")
            seen_ids[str(rid)] = where
            if expected_domain in DOMAINS and rec.get("domain") != expected_domain:
                errors.append(f"{where}: domain does not match file name")
            text, spans = check_record(rec, where, errors, warnings)
            if not rec.get("entities"):
                negatives += 1
                type_by_domain[rec.get("domain", "?")]["(negative)"] += 1
            for _, _, t in spans:
                type_by_domain[rec.get("domain", "?")][t] += 1
                totals[t] += 1
            for t in rec.get("tags", []) or []:
                tag_totals[t] += 1
            type_by_domain[rec.get("domain", "?")]["(records)"] += 1
        if check_counts and records:
            if not MIN_PER_FILE <= records <= MAX_PER_FILE:
                errors.append(f"{path.name}: {records} records, expected {MIN_PER_FILE}-{MAX_PER_FILE}")
            share = negatives / records
            if not NEG_MIN <= share <= NEG_MAX:
                errors.append(f"{path.name}: negative share {share:.0%} outside {NEG_MIN:.0%}-{NEG_MAX:.0%}")

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    if stats:
        cols = sorted(TYPES)
        print("\ndomain".ljust(18) + "rec  neg  " + " ".join(c[:9].rjust(9) for c in cols))
        for d in sorted(type_by_domain):
            c = type_by_domain[d]
            print(d.ljust(17) + f"{c['(records)']:>4} {c['(negative)']:>4}  " + " ".join(str(c[t]).rjust(9) for t in cols))
        print("total".ljust(17) + f"{sum(c['(records)'] for c in type_by_domain.values()):>4} "
              f"{sum(c['(negative)'] for c in type_by_domain.values()):>4}  " + " ".join(str(totals[t]).rjust(9) for t in cols))
        print("tags: " + ", ".join(f"{k}={v}" for k, v in sorted(tag_totals.items())))
    print(f"\n{len(paths)} file(s), {len(seen_ids)} record(s), {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def main(argv: list[str]) -> int:
    stats = "--stats" in argv
    check_counts = "--no-counts" not in argv
    files = [Path(a) for a in argv if not a.startswith("--")]
    if not files:
        files = sorted(HERE.glob("*.jsonl"))
    if not files:
        print("no .jsonl files found")
        return 1
    return validate(files, check_counts, stats)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
