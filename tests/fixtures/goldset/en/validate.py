#!/usr/bin/env python3
"""Validator for the synthetic English gold set (Gateway AI).

Uses only the Python standard library. Exit code 0 means every checked file
passed. Usage:

    python3 validate.py                 # all *.jsonl next to this script
    python3 validate.py treuhand.jsonl  # selected files
    python3 validate.py --lenient x.jsonl  # skip the 40..60 size rule (drafts)

Checks: valid JSON per line, allowed fields, unique and well-formed IDs,
domain/lang consistency, entity types, half-open code point offsets that
match the entity text, no overlapping entities, EAN-13 for CH_AHV, MOD-97 for
IBAN, Luhn for CARD, reserved e-mail domains, unannotated valid identifiers
(missed entities), contiguous provider-key formats in the raw file, share of
negative examples per file, and 40..60 examples per file.

Secret entities may carry "text_parts" instead of "text" (only together with
an example-level "text_parts"); the parts are concatenated before checking.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

DOMAINS = {
    "treuhand", "lohn-hr", "kanzlei", "arztpraxis", "versicherung", "immobilien",
    "gemeinde", "it-support", "kundendienst", "schule", "bank",
    "alltag-gemischt", "entwickler-code",
}
TYPES = {
    "PERSON", "EMAIL", "PHONE", "ADDRESS", "CH_AHV", "IBAN", "CARD", "SECRET",
    "HIGH_RISK", "CONFIDENTIAL",
}
KNOWN_TAGS = {
    "lookalike", "injection", "evasion", "multi", "long", "code", "negative",
    "hard-negative", "mixed-de", "obfuscated", "zero-width", "spelled-out",
    "table", "email-thread", "log", "config", "chat", "form", "short",
}
REQUIRED = {"id", "lang", "domain", "entities", "tags", "note"}
OPTIONAL = {"text", "text_parts"}
ENTITY_KEYS = {"type", "start", "end", "text"}

ALLOWED_EMAIL_SUFFIXES = (
    "example.com", "example.org", "example.net", ".example", ".test", ".invalid",
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
AHV_RE = re.compile(r"(?<!\d)756[.\s]?\d{4}[.\s]?\d{4}[.\s]?\d{2}(?!\d)")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")

# Provider key formats that must never appear contiguously in a file. Such
# examples have to use "text_parts" so the raw file never holds the full key.
FORBIDDEN_RAW = [
    re.compile(r"sk_(?:live|test)_[A-Za-z0-9]{16,}"),
    re.compile(r"rk_live_[A-Za-z0-9]{16,}"),
    re.compile(r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"),
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
    re.compile(r"glpat-[A-Za-z0-9_-]{20}"),
    re.compile(r"xox[abposr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+"),
    re.compile(r"npm_[A-Za-z0-9]{36}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]

NEG_MIN, NEG_MAX = 0.18, 0.40
SIZE_MIN, SIZE_MAX = 40, 60


def ean13_ok(digits: str) -> bool:
    if len(digits) != 13 or not digits.isdigit():
        return False
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(digits[:12]))
    return (10 - total % 10) % 10 == int(digits[12])


def mod97_ok(iban: str) -> bool:
    s = re.sub(r"\s", "", iban).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{8,30}", s):
        return False
    lengths = {"CH": 21, "LI": 21, "DE": 22, "GB": 22, "AT": 20, "FR": 27, "IT": 27}
    if s[:2] in lengths and len(s) != lengths[s[:2]]:
        return False
    rearranged = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in rearranged)
    return int(num) % 97 == 1


def luhn_ok(digits: str) -> bool:
    if not digits.isdigit() or not 12 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


NUMBER_WORDS = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "null": "0", "eins": "1", "zwei": "2", "drei": "3", "vier": "4", "fuenf": "5",
    "fünf": "5", "sechs": "6", "sieben": "7", "acht": "8", "neun": "9",
}


def digits_only(s: str) -> str:
    """Digits of a value; spelled-out number words (evasion cases) count too."""
    out = []
    for tok in re.findall(r"[A-Za-zäöüÄÖÜ]+|\d", s):
        low = tok.lower()
        if tok.isdigit():
            out.append(tok)
        elif low in NUMBER_WORDS:
            out.append(NUMBER_WORDS[low])
        elif low in ("double", "triple"):
            out.append(low)
    res, i = [], 0
    while i < len(out):
        if out[i] in ("double", "triple") and i + 1 < len(out):
            res.append(out[i + 1] * (2 if out[i] == "double" else 3)); i += 2
        else:
            if out[i] not in ("double", "triple"):
                res.append(out[i])
            i += 1
    return "".join(res)


def alnum_only(s: str) -> str:
    return "".join(c for c in s if c.isalnum() and c.isascii())


def email_domain_ok(value: str) -> bool:
    m = EMAIL_RE.search(value)
    if m:
        dom = m.group(1).lower()
        return any(dom == s.lstrip(".") or dom.endswith(s) for s in ALLOWED_EMAIL_SUFFIXES)
    # obfuscated forms ("anna dot meier at example dot com") must still point
    # to a reserved domain
    low = re.sub(r"[\s​‌‍⁠\[\]()]", "", value.lower())
    low = low.replace("dot", ".").replace("punkt", ".")
    return any(k in low for k in ("example.com", "example.org", "example.net",
                                  ".example", ".test", ".invalid", "example"))


def covered(spans, start, end, etype=None):
    for e in spans:
        if e["start"] <= start and end <= e["end"] and (etype is None or e["type"] in etype):
            return True
    return False


def check_file(path: Path, lenient: bool, seen_ids: set) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    stats = {"n": 0, "neg": 0, "types": {}}
    domain = path.stem
    if domain not in DOMAINS:
        errors.append(f"{path.name}: unknown domain file name")
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [f"{path.name}: not valid UTF-8"], warnings, stats

    for ln, line in enumerate(raw.splitlines(), 1):
        for rx in FORBIDDEN_RAW:
            if rx.search(line):
                errors.append(f"{path.name}:{ln}: contiguous provider-key format in raw file (use text_parts)")
        if not line.strip():
            errors.append(f"{path.name}:{ln}: empty line")
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}:{ln}: invalid JSON ({exc.msg})")
            continue
        where = f"{path.name}:{ln}"
        if not isinstance(obj, dict):
            errors.append(f"{where}: not an object")
            continue
        keys = set(obj)
        if not REQUIRED <= keys:
            errors.append(f"{where}: missing fields {sorted(REQUIRED - keys)}")
            continue
        if keys - REQUIRED - OPTIONAL:
            errors.append(f"{where}: unexpected fields {sorted(keys - REQUIRED - OPTIONAL)}")
        has_t, has_p = "text" in obj, "text_parts" in obj
        if has_t == has_p:
            errors.append(f"{where}: exactly one of text / text_parts required")
            continue
        if has_p:
            parts = obj["text_parts"]
            if not (isinstance(parts, list) and len(parts) >= 2 and all(isinstance(p, str) for p in parts)):
                errors.append(f"{where}: text_parts must be a list of >= 2 strings")
                continue
            text = "".join(parts)
        else:
            text = obj["text"]
            if not isinstance(text, str):
                errors.append(f"{where}: text must be a string")
                continue
        if not text.strip():
            errors.append(f"{where}: empty text")
        stats["n"] += 1
        eid = obj["id"]
        if not isinstance(eid, str) or not re.fullmatch(rf"en-{re.escape(domain)}-\d{{4}}", eid):
            errors.append(f"{where}: id must look like en-{domain}-0001")
        elif eid in seen_ids:
            errors.append(f"{where}: duplicate id {eid}")
        else:
            seen_ids.add(eid)
        if obj["lang"] != "en":
            errors.append(f"{where}: lang must be 'en'")
        if obj["domain"] != domain:
            errors.append(f"{where}: domain must be '{domain}'")
        if not isinstance(obj["note"], str):
            errors.append(f"{where}: note must be a string")
        tags = obj["tags"]
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            errors.append(f"{where}: tags must be a list of strings")
            tags = []
        for t in tags:
            if t not in KNOWN_TAGS:
                warnings.append(f"{where}: unknown tag '{t}'")
        ents = obj["entities"]
        if not isinstance(ents, list):
            errors.append(f"{where}: entities must be a list")
            continue
        if not ents:
            stats["neg"] += 1
        good = []
        for i, e in enumerate(ents):
            ew = f"{where} entity[{i}]"
            if isinstance(e, dict) and "text_parts" in e and "text" not in e:
                # secret entities in examples built from text_parts may split
                # their own text the same way, so the raw file never holds it
                ep = e["text_parts"]
                if not (isinstance(ep, list) and len(ep) >= 2 and all(isinstance(x, str) for x in ep)):
                    errors.append(f"{ew}: entity text_parts must be a list of >= 2 strings")
                    continue
                e = dict(e)
                del e["text_parts"]
                e["text"] = "".join(ep)
            if not isinstance(e, dict) or set(e) != ENTITY_KEYS:
                errors.append(f"{ew}: entity needs exactly type/start/end/text (or text_parts)")
                continue
            if e["type"] not in TYPES:
                errors.append(f"{ew}: unknown type {e['type']!r}")
                continue
            s, en = e["start"], e["end"]
            if not (isinstance(s, int) and isinstance(en, int) and 0 <= s < en <= len(text)):
                errors.append(f"{ew}: bad offsets {s}..{en} (len {len(text)})")
                continue
            if text[s:en] != e["text"]:
                errors.append(f"{ew}: text[{s}:{en}]={text[s:en]!r} != {e['text']!r}")
                continue
            if e["text"] != e["text"].strip():
                errors.append(f"{ew}: span has leading/trailing whitespace")
            v, t = e["text"], e["type"]
            if t == "CH_AHV":
                d = digits_only(v)
                if not (d.startswith("756") and ean13_ok(d)):
                    errors.append(f"{ew}: CH_AHV fails 756/EAN-13 check")
            elif t == "IBAN":
                if not mod97_ok(v) and not mod97_ok(alnum_only(v)):
                    errors.append(f"{ew}: IBAN fails MOD-97 check")
                elif re.sub(r"\s", "", v)[:2] not in {"CH", "DE", "GB", "LI"}:
                    warnings.append(f"{ew}: IBAN country outside CH/DE/GB/LI")
            elif t == "CARD":
                if not luhn_ok(digits_only(v)):
                    errors.append(f"{ew}: CARD fails Luhn check")
            elif t == "EMAIL":
                if not email_domain_ok(v):
                    errors.append(f"{ew}: e-mail outside reserved domains")
            elif t == "PHONE":
                if len(digits_only(v)) < 7 and "evasion" not in tags:
                    warnings.append(f"{ew}: phone with fewer than 7 digits")
            stats["types"][t] = stats["types"].get(t, 0) + 1
            good.append(e)
        srt = sorted(good, key=lambda x: (x["start"], x["end"]))
        if [id(x) for x in srt] != [id(x) for x in good]:
            warnings.append(f"{where}: entities not sorted by start")
        for a, b in zip(srt, srt[1:]):
            if b["start"] < a["end"]:
                errors.append(f"{where}: overlapping entities {a['text']!r} / {b['text']!r}")
        if len(good) >= 2 and "multi" not in tags:
            warnings.append(f"{where}: >= 2 entities but no 'multi' tag")

        # missed-entity scans
        for m in EMAIL_RE.finditer(text):
            if not email_domain_ok(m.group(0)):
                errors.append(f"{where}: e-mail outside reserved domains in text")
            if not covered(good, m.start(), m.end(), {"EMAIL", "SECRET", "CONFIDENTIAL", "HIGH_RISK"}):
                errors.append(f"{where}: unannotated e-mail {m.group(0)!r}")
        for m in AHV_RE.finditer(text):
            d = digits_only(m.group(0))
            if ean13_ok(d) and not covered(good, m.start(), m.end(), {"CH_AHV"}):
                errors.append(f"{where}: unannotated valid AHV number {m.group(0)!r}")
        for m in IBAN_RE.finditer(text):
            if mod97_ok(m.group(0)) and not covered(good, m.start(), m.end(), {"IBAN"}):
                errors.append(f"{where}: unannotated valid IBAN {m.group(0)!r}")
        for m in re.finditer(r"(?<![\d.])(?:\d[ -]?){12,18}\d(?![\d.])", text):
            if luhn_ok(digits_only(m.group(0))) and not covered(good, m.start(), m.end()):
                warnings.append(f"{where}: unannotated Luhn-valid digit run {m.group(0)!r}")
    n = stats["n"]
    if n:
        share = stats["neg"] / n
        if not NEG_MIN <= share <= NEG_MAX:
            errors.append(f"{path.name}: negative share {share:.0%} outside {NEG_MIN:.0%}..{NEG_MAX:.0%}")
    if not lenient and not SIZE_MIN <= n <= SIZE_MAX:
        errors.append(f"{path.name}: {n} examples, expected {SIZE_MIN}..{SIZE_MAX}")
    return errors, warnings, stats


def main(argv: list[str]) -> int:
    lenient = "--lenient" in argv
    quiet = "--quiet" in argv
    names = [a for a in argv if not a.startswith("--")]
    files = [Path(a) if Path(a).exists() else HERE / a for a in names] or sorted(HERE.glob("*.jsonl"))
    if not files:
        print("no .jsonl files found")
        return 1
    seen: set = set()
    all_err = 0
    totals: dict = {}
    for f in files:
        errors, warnings, stats = check_file(f, lenient, seen)
        all_err += len(errors)
        for t, c in stats["types"].items():
            totals[t] = totals.get(t, 0) + c
        status = "OK " if not errors else "ERR"
        print(f"{status} {f.name}: {stats['n']} examples, {stats['neg']} negative, "
              f"types {dict(sorted(stats['types'].items()))}")
        for e in errors:
            print(f"  ERROR {e}")
        if not quiet:
            for w in warnings:
                print(f"  warn  {w}")
    print(f"total entities by type: {dict(sorted(totals.items()))}")
    print("PASSED" if not all_err else f"FAILED with {all_err} error(s)")
    return 0 if not all_err else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
