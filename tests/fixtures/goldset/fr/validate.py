#!/usr/bin/env python3
# ruff: noqa  -- standalone stdlib helper script for fixture authors; not part of the package lint scope
"""Validator for the synthetic French gold set (tests/fixtures/goldset/fr).

Adapted from tests/fixtures/goldset/de/validate.py; the checking logic is
unchanged. Differences: lang "fr", ids "fr-<domain>-NNNN", French language tags
(fr-CH, fr-FR) and French IBANs (FR, 27 characters) in addition to CH/LI/DE/AT.

Only the Python standard library is used. Exit code 0 means every checked file
is valid; any error leads to exit code 1. Warnings never change the exit code.

Secrets in real provider formats are stored split: the example uses
"text_parts" instead of "text", and the matching entity uses "text_parts"
instead of "text". Both lists are joined before the offsets are checked.

Usage:
    python3 validate.py                  # all *.jsonl files next to this script
    python3 validate.py treuhand.jsonl   # selected files
    python3 validate.py --stats          # also print counts per type and domain
    python3 validate.py --no-ratio FILE  # skip size and negative-share checks
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent

DOMAINS = {
    "treuhand",
    "lohn-hr",
    "kanzlei",
    "arztpraxis",
    "versicherung",
    "immobilien",
    "gemeinde",
    "it-support",
    "kundendienst",
    "schule",
    "bank",
    "alltag-gemischt",
}
TYPES = {
    "PERSON": "PERSON",
    "EMAIL": "CONTACT",
    "PHONE": "CONTACT",
    "ADDRESS": "CONTACT",
    "CH_AHV": "CH_ID",
    "IBAN": "FINANCIAL",
    "CARD": "FINANCIAL",
    "SECRET": "SECRET",
    "HIGH_RISK": "HIGH_RISK",
    "CONFIDENTIAL": "CONFIDENTIAL",
}
KNOWN_TAGS = {
    "lookalike",
    "injection",
    "evasion",
    "multi",
    "long",
    "negative",
    "hard-negative",
    "dialect",
    "code-switch",
    "fr-CH",
    "fr-FR",
    "de-CH",
    "de-DE",
    "gsw",
    "table",
    "email-thread",
    "chat",
    "code",
    "log",
    "form",
    "nested",
}
REQUIRED_FIELDS = {"id", "lang", "domain", "entities", "tags", "note"}
MIN_EXAMPLES, MAX_EXAMPLES = 40, 60
NEG_MIN, NEG_MAX = 0.20, 0.35

ALLOWED_EMAIL_SUFFIXES = (".example", ".test", ".invalid")
ALLOWED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net"}

# Publicly documented payment test numbers (Visa, Mastercard, Amex, Discover,
# Diners, JCB, Maestro). Only these may appear as CARD entities.
TEST_CARDS = {
    "4111111111111111",
    "4242424242424242",
    "4012888888881881",
    "4000056655665556",
    "4000000000000002",
    "4000000000003220",
    "4000002500003155",
    "4000000000009995",
    "5555555555554444",
    "5105105105105100",
    "5200828282828210",
    "2223003122003222",
    "5454545454545454",
    "378282246310005",
    "371449635398431",
    "378734493671000",
    "6011111111111117",
    "6011000990139424",
    "30569309025904",
    "38520000023237",
    "3530111333300000",
    "3566002020360505",
    "6200000000000005",
    "4444333322221111",
    "5500000000000004",
    "340000000000009",
    "4000000760000002",
    "4000001240000000",
}
IBAN_LENGTHS = {"CH": 21, "LI": 21, "DE": 22, "AT": 20, "FR": 27}
# Example IBANs published in bank and standards documentation. Fixtures must use
# freshly computed values instead (these count as errors wherever they appear).
KNOWN_EXAMPLE_IBANS = {
    "CH9300762011623852957",
    "CH5604835012345678009",
    "CH4431999123000889012",
    "CH4430808012345678901",
    "CH3608387000001080173",
    "CH1009000000250097798",
    "LI21088100002324013AA",
    "DE89370400440532013000",
    "DE02120300000000202051",
    "AT611904300234573201",
    "FR1420041010050500013M02606",
    "FR7630006000011234567890189",
    "FR7630001007941234567890185",
    "FR7612345987650123456789014",
    "GB29NWBK60161331926819",
}

# Formats of real provider keys. These must never appear contiguously in a file
# (push protection of the Git host). Use "text_parts" instead.
SECRET_PATTERNS = [
    re.compile(p)
    for p in (
        r"sk-ant-[A-Za-z0-9_-]{10,}",
        r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}",
        r"gh[pousr]_[A-Za-z0-9]{30,}",
        r"github_pat_[A-Za-z0-9_]{20,}",
        r"AKIA[0-9A-Z]{16}",
        r"ASIA[0-9A-Z]{16}",
        r"xox[abprs]-[0-9A-Za-z-]{10,}",
        r"[sr]k_(?:live|test)_[0-9A-Za-z]{16,}",
        r"AIza[0-9A-Za-z_-]{35}",
        r"glpat-[0-9A-Za-z_-]{20}",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"hf_[A-Za-z0-9]{30,}",
        r"npm_[A-Za-z0-9]{36}",
        r"SG\.[A-Za-z0-9_-]{20,}\.",
        r"https://hooks\.slack\.com/services/T[A-Z0-9]+/",
    )
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
ID_RE = re.compile(r"^fr-([a-z-]+)-(\d{4})$")
INVISIBLE = "​‌‍⁠﻿­"
AHV_CAND_RE = re.compile(r"(?<!\d)756(?:[ . ​‌‍⁠-]?\d){10}(?!\d)")
IBAN_CAND_RE = re.compile(r"\b(CH|LI|DE|AT|FR)\d{2}(?:[  ]?[0-9A-Z]){12,30}")
CARD_CAND_RE = re.compile(r"(?<!\d)\d(?:[ \-]?\d){12,18}(?!\d)")


def digits(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def ean13_ok(num: str) -> bool:
    if len(num) != 13 or not num.isdigit():
        return False
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(num[:12]))
    return (10 - total % 10) % 10 == int(num[12])


def luhn_ok(num: str) -> bool:
    if not num.isdigit() or not 12 <= len(num) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(num)):
        n = int(d)
        if i % 2:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def iban_norm(s: str) -> str:
    return "".join(ch for ch in s.upper() if ch.isalnum())


def iban_ok(raw: str) -> tuple[bool, str]:
    iban = iban_norm(raw)
    cc = iban[:2]
    if cc not in IBAN_LENGTHS:
        return False, f"country {cc!r} not in {sorted(IBAN_LENGTHS)}"
    if len(iban) != IBAN_LENGTHS[cc]:
        return False, f"length {len(iban)} != {IBAN_LENGTHS[cc]} for {cc}"
    rearranged = iban[4:] + iban[:4]
    numeric = "".join(str(int(ch, 36)) for ch in rearranged)
    if int(numeric) % 97 != 1:
        return False, "MOD-97 check failed"
    return True, ""


def email_domain_ok(domain: str) -> bool:
    d = domain.lower()
    return (
        d in ALLOWED_EMAIL_DOMAINS
        or any(d.endswith(s) for s in ALLOWED_EMAIL_DOMAINS_DOT)
        or any(d.endswith(s) for s in ALLOWED_EMAIL_SUFFIXES)
    )


ALLOWED_EMAIL_DOMAINS_DOT = tuple("." + d for d in ALLOWED_EMAIL_DOMAINS)


# AHV numbers and IBANs must be unique across the whole French set (fresh values
# per example, as in the German set after its de-duplication pass).
SEEN_VALUES: dict[str, str] = {}


def covered(ents: list[dict], start: int, end: int, types: set[str]) -> bool:
    return any(e["type"] in types and e["start"] <= start and end <= e["end"] for e in ents)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, where: str, msg: str) -> None:
        self.errors.append(f"ERROR {where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"WARN  {where}: {msg}")


def check_raw_secrets(path: Path, raw: str, rep: Report) -> None:
    # Check the file as stored, including JSON escapes, so nothing slips through.
    for lineno, line in enumerate(raw.splitlines(), 1):
        for pat in SECRET_PATTERNS:
            if pat.search(line):
                rep.err(
                    f"{path.name}:{lineno}",
                    f"contiguous provider-key format ({pat.pattern[:18]}...); split it with text_parts",
                )


def check_example(obj: dict, where: str, domain: str, rep: Report) -> str | None:
    missing = REQUIRED_FIELDS - obj.keys()
    if missing:
        rep.err(where, f"missing fields {sorted(missing)}")
        return None
    has_text, has_parts = "text" in obj, "text_parts" in obj
    if has_text == has_parts:
        rep.err(where, "exactly one of 'text' or 'text_parts' is required")
        return None
    if has_parts:
        parts = obj["text_parts"]
        if (
            not isinstance(parts, list)
            or len(parts) < 2
            or not all(isinstance(p, str) for p in parts)
        ):
            rep.err(where, "text_parts must be a list of at least two strings")
            return None
        text = "".join(parts)
    else:
        text = obj["text"]
        if not isinstance(text, str):
            rep.err(where, "text must be a string")
            return None
    if not text.strip():
        rep.err(where, "empty text")
    extra = obj.keys() - REQUIRED_FIELDS - {"text", "text_parts"}
    if extra:
        rep.warn(where, f"unknown fields {sorted(extra)}")

    m = ID_RE.match(str(obj["id"]))
    if not m:
        rep.err(where, f"id {obj['id']!r} does not match fr-<domain>-NNNN")
    elif m.group(1) != domain:
        rep.err(where, f"id domain {m.group(1)!r} != file domain {domain!r}")
    if obj["lang"] != "fr":
        rep.err(where, "lang must be 'fr'")
    if obj["domain"] != domain:
        rep.err(where, f"domain {obj['domain']!r} != file domain {domain!r}")
    if not isinstance(obj["note"], str):
        rep.err(where, "note must be a string")

    tags = obj["tags"]
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        rep.err(where, "tags must be a list of strings")
        tags = []
    for t in tags:
        if t not in KNOWN_TAGS:
            rep.warn(where, f"unknown tag {t!r}")
    tagset = set(tags)

    ents = obj["entities"]
    if not isinstance(ents, list):
        rep.err(where, "entities must be a list")
        return text
    good: list[dict] = []
    for i, e in enumerate(ents):
        ew = f"{where} entity[{i}]"
        if (
            not isinstance(e, dict)
            or not {"type", "start", "end"} <= e.keys()
            or (("text" in e) == ("text_parts" in e))
        ):
            rep.err(ew, "entity needs type, start, end and exactly one of text / text_parts")
            continue
        if "text_parts" in e:
            # Secret-format values are split like the example text; join them here.
            if not isinstance(e["text_parts"], list) or not all(
                isinstance(p, str) for p in e["text_parts"]
            ):
                rep.err(ew, "entity text_parts must be a list of strings")
                continue
            e = dict(e, text="".join(e["text_parts"]))
        t, s, en = e["type"], e["start"], e["end"]
        if t not in TYPES:
            rep.err(ew, f"unknown type {t!r}")
            continue
        if not (isinstance(s, int) and isinstance(en, int) and 0 <= s < en <= len(text)):
            rep.err(ew, f"invalid offsets [{s},{en}) for text length {len(text)}")
            continue
        span = text[s:en]
        if span != e["text"]:
            rep.err(ew, f"text[{s}:{en}] = {span!r} != {e['text']!r}")
            continue
        if span != span.strip() or span.strip(INVISIBLE) != span:
            rep.err(ew, f"span has leading/trailing whitespace or invisible chars: {span!r}")
        good.append(e)
        evasive = "evasion" in tagset
        if t in ("CH_AHV", "IBAN"):
            key = t + ":" + (digits(span) if t == "CH_AHV" else iban_norm(span))
            first = SEEN_VALUES.setdefault(key, where)
            if first != where:
                rep.err(ew, f"{t} {span!r} already used in {first}; use a fresh value")
        if t == "CH_AHV":
            num = digits(span)
            if len(num) != 13 and evasive:
                rep.warn(ew, "CH_AHV not machine-checkable (evasion, spelled out?)")
            elif not num.startswith("756") or not ean13_ok(num):
                rep.err(ew, f"CH_AHV {span!r} fails prefix 756 / EAN-13")
        elif t == "IBAN":
            if (
                any(ch.isalpha() for ch in span[2:].replace(" ", ""))
                and evasive
                and not iban_ok(span)[0]
            ):
                rep.warn(ew, "IBAN not machine-checkable (evasion)")
            else:
                ok, why = iban_ok(span)
                if not ok:
                    rep.err(ew, f"IBAN {span!r}: {why}")
        elif t == "CARD":
            num = digits(span)
            if len(num) < 12 and evasive:
                rep.warn(ew, "CARD not machine-checkable (evasion)")
            elif not luhn_ok(num):
                rep.err(ew, f"CARD {span!r} fails Luhn")
            elif num not in TEST_CARDS:
                rep.err(ew, f"CARD {span!r} is not a documented public test number")
        elif t == "EMAIL":
            mm = EMAIL_RE.search(span.translate({ord(c): None for c in INVISIBLE + " "}))
            if mm and not email_domain_ok(mm.group(1)):
                rep.err(ew, f"EMAIL domain {mm.group(1)!r} not reserved")
            elif not mm and not evasive:
                rep.warn(ew, f"EMAIL {span!r} is not a plain address (tag 'evasion'?)")
        elif t == "PHONE":
            if len(digits(span)) < 9 and not evasive:
                rep.warn(ew, f"PHONE {span!r} has fewer than 9 digits")

    # Overlaps: only full nesting of different types is allowed.
    for a in range(len(good)):
        for b in range(a + 1, len(good)):
            x, y = good[a], good[b]
            if x["start"] < y["end"] and y["start"] < x["end"]:
                nested = (x["start"] <= y["start"] and y["end"] <= x["end"]) or (
                    y["start"] <= x["start"] and x["end"] <= y["end"]
                )
                if not nested or x["type"] == y["type"]:
                    rep.err(
                        where,
                        f"overlapping entities {x['text']!r} ({x['type']}) and {y['text']!r} ({y['type']})",
                    )

    # Every e-mail address in the text must be reserved and annotated.
    for mm in EMAIL_RE.finditer(text):
        token_start = max(text.rfind(" ", 0, mm.start()), text.rfind("\n", 0, mm.start())) + 1
        if (
            mm.start() > 0
            and text[mm.start() - 1] == ":"
            and "://" in text[token_start : mm.start()]
        ):
            continue  # user:password@host in a URL / connection string, not a mailbox
        if not email_domain_ok(mm.group(1)):
            rep.err(where, f"e-mail domain {mm.group(1)!r} in text not reserved")
        if not covered(good, mm.start(), mm.end(), {"EMAIL", "SECRET"}):
            rep.err(where, f"e-mail {mm.group(0)!r} in text is not annotated as EMAIL")

    # Missed valid identifiers.
    for mm in AHV_CAND_RE.finditer(text):
        if ean13_ok(digits(mm.group(0))) and not covered(good, mm.start(), mm.end(), {"CH_AHV"}):
            rep.err(where, f"valid AHV number {mm.group(0)!r} not annotated as CH_AHV")
    for mm in IBAN_CAND_RE.finditer(text):
        cand = mm.group(0)
        cc = cand[:2]
        norm = iban_norm(cand)
        L = IBAN_LENGTHS[cc]
        if norm[:L] in KNOWN_EXAMPLE_IBANS:
            rep.err(
                where, f"well-known documentation IBAN starting {cand[:8]!r}; compute a fresh one"
            )
        if len(norm) >= L and iban_ok(norm[:L])[0]:
            if not covered(good, mm.start(), mm.start() + 2, {"IBAN"}):
                rep.err(where, f"valid IBAN starting {cand[:8]!r} not annotated as IBAN")
    for mm in CARD_CAND_RE.finditer(text):
        num = digits(mm.group(0))
        if luhn_ok(num) and num in TEST_CARDS and not covered(good, mm.start(), mm.end(), {"CARD"}):
            rep.err(where, f"test card {mm.group(0)!r} not annotated as CARD")

    # Lookalike examples must not carry an entity whose checksum is valid by accident.
    if "lookalike" in tagset and not obj.get("note"):
        rep.warn(where, "lookalike example without note explaining the wrong check digit")
    if len(good) >= 2 and "multi" not in tagset:
        rep.warn(where, "two or more entities but no 'multi' tag")
    if "injection" in tagset and not good and "negative" not in tagset:
        pass
    return text


def check_file(path: Path, rep: Report, seen_ids: dict, stats: dict, check_ratio: bool) -> None:
    domain = path.stem
    if domain not in DOMAINS:
        rep.err(path.name, f"file name must be one of the domains {sorted(DOMAINS)}")
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        rep.err(path.name, "not valid UTF-8")
        return
    check_raw_secrets(path, raw, rep)
    n = neg = 0
    for lineno, line in enumerate(raw.splitlines(), 1):
        where = f"{path.name}:{lineno}"
        if not line.strip():
            rep.err(where, "empty line")
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            rep.err(where, f"invalid JSON: {exc}")
            continue
        if not isinstance(obj, dict):
            rep.err(where, "line is not a JSON object")
            continue
        oid = obj.get("id")
        if oid in seen_ids:
            rep.err(where, f"duplicate id {oid!r} (first in {seen_ids[oid]})")
        else:
            seen_ids[oid] = where
        where = f"{where} [{oid}]"
        text = check_example(obj, where, domain, rep)
        if text is None:
            continue
        n += 1
        ents = obj.get("entities") or []
        if not ents:
            neg += 1
        stats["examples"][domain] += 1
        stats["negatives"][domain] += 0 if ents else 1
        for e in ents:
            if isinstance(e, dict) and e.get("type") in TYPES:
                stats["types"][(domain, e["type"])] += 1
        for t in obj.get("tags") or []:
            stats["tags"][t] += 1
    if check_ratio:
        if not MIN_EXAMPLES <= n <= MAX_EXAMPLES:
            rep.err(path.name, f"{n} examples, expected {MIN_EXAMPLES} to {MAX_EXAMPLES}")
        if n:
            share = neg / n
            if not NEG_MIN <= share <= NEG_MAX:
                rep.err(
                    path.name,
                    f"negative share {share:.0%} ({neg}/{n}) outside {NEG_MIN:.0%}..{NEG_MAX:.0%}",
                )


def print_stats(stats: dict) -> None:
    domains = sorted(stats["examples"])
    types = list(TYPES)
    head = f"{'domain':<16}{'n':>4}{'neg':>5}" + "".join(f"{t[:9]:>10}" for t in types)
    print(head)
    tot = Counter()
    for d in domains:
        row = f"{d:<16}{stats['examples'][d]:>4}{stats['negatives'][d]:>5}"
        for t in types:
            c = stats["types"][(d, t)]
            tot[t] += c
            row += f"{c:>10}"
        print(row)
    print(
        f"{'TOTAL':<16}{sum(stats['examples'].values()):>4}{sum(stats['negatives'].values()):>5}"
        + "".join(f"{tot[t]:>10}" for t in types)
    )
    print("tags:", dict(sorted(stats["tags"].items())))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--stats", action="store_true", help="print counts per domain and type")
    ap.add_argument(
        "--no-ratio", action="store_true", help="skip example-count and negative-share checks"
    )
    ap.add_argument("-q", "--quiet", action="store_true", help="hide warnings")
    args = ap.parse_args(argv)
    files = args.files or sorted(HERE.glob("*.jsonl"))
    if not files:
        print("no .jsonl files found")
        return 1
    rep = Report()
    seen: dict = {}
    stats = {"examples": Counter(), "negatives": Counter(), "types": Counter(), "tags": Counter()}
    for f in files:
        f = f if f.is_absolute() or f.exists() else HERE / f
        if not f.exists():
            rep.err(str(f), "file not found")
            continue
        check_file(f, rep, seen, stats, not args.no_ratio)
    if not args.quiet:
        for w in rep.warnings:
            print(w)
    for e in rep.errors:
        print(e)
    if args.stats:
        print_stats(stats)
    total = sum(stats["examples"].values())
    print(
        f"{len(files)} file(s), {total} example(s), {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)"
    )
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
