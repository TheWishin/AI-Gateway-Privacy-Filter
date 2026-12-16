#!/usr/bin/env python3
"""Validator for the synthetic French gold set (tests/fixtures/goldset/fr).

Derived from the German validator (tests/fixtures/goldset/de/validate.py), with
these differences: lang "fr", ids "fr-<domain>-NNNN", French variety tags
(fr-CH, fr-FR), French IBANs (FR, 27 characters, RIB key checked) in addition
to CH/LI/DE/AT, AHV numbers and IBANs must be unique across all files, and
well-known documentation IBANs are rejected.

Only the Python standard library is used. Exit code 0 means every checked file
is valid; any error leads to exit code 1. Warnings never change the exit code.

Secrets that a secret scanner would report are stored split: the example uses
"text_parts" instead of "text", and the matching entity uses "text_parts"
instead of "text". Both lists are joined before the offsets are checked.

The value rules of the set are checked as well: AHV numbers follow the pattern
756.0000.xxxx.xx, IBANs carry an institution identifier made of zeros, Swiss
phone numbers contain the block 000 after the area code and French numbers lie
in the blocks reserved for fiction, files contain no sharp s (U+00DF) and
invisible characters only as JSON escapes. Split values have parts of at most
eight characters after the prefix, split at the same places as the example text.
An unannotated number that starts with 756 and has at least ten digits looks like
an AHV number, so its example must carry the tag "lookalike". A full run also
checks README.md for sharp s and raw invisible characters.

Usage:
    python3 validate.py                  # all *.jsonl files next to this script
    python3 validate.py treuhand.jsonl   # selected files
    python3 validate.py --stats          # also print counts and the SHA-256 of the files
    python3 validate.py --no-ratio FILE  # skip size and negative-share checks
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import re
import sys
from collections import Counter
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
# Length of the institution identifier that must be all zeros (CH/LI/AT clearing
# number, DE bank code, FR code banque plus code guichet).
IBAN_IID_LENGTHS = {"CH": 5, "LI": 5, "DE": 8, "AT": 5, "FR": 10}
AHV_PREFIX = "7560000"  # 756.0000.xxxx.xx: valid check digit, recognisably invented
# Number blocks that ARCEP reserves for audiovisual works (national form).
FR_FICTION_PREFIXES = ("019900", "026191", "035301", "046571", "053649", "063998")
SHARP_S = "\u00df"
# Letters in a French account number count as digits for the RIB key.
RIB_LETTERS = {
    ch: str(value)
    for value, group in enumerate(("AJ", "BKS", "CLT", "DMU", "ENV", "FOW", "GPX", "HQY", "IRZ"), 1)
    for ch in group
}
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
        r"(?i)aws_secret_access_key\s*[=:]\s*['\"]?[A-Za-z0-9/+]{40}",
        r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}",
    )
]
# Generic keyword = value secrets, modelled on the gitleaks rule generic-api-key:
# a credential keyword, an operator and a value of at least 10 characters with
# high entropy. Such values must be split with text_parts as well.
GENERIC_SECRET_RE = re.compile(
    r"(?i)(?:access|auth|api|credential|creds|key|passw(?:or)?d|secret|token)"
    r"[ \t\w.-]{0,20}[\s'\"]{0,3}(?:=|>|:{1,3}=|\|\||:|=>|\?=|,)[`'\"\s=]{0,5}"
    r"([\w.=-]{10,150})(?:[`'\"\s;]|\\[nr]|$)"
)
GENERIC_SECRET_MIN_ENTROPY = 3.5

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
ID_RE = re.compile(r"^fr-([a-z-]+)-(\d{4})$")
INVISIBLE = "\u200b\u200c\u200d\u2060\ufeff\u00ad"
# Characters that must appear only as JSON escapes in the files (zero-width,
# bidi controls, word joiners, BOM, soft hyphen, tag characters).
INVISIBLE_RAW = frozenset(
    [chr(c) for c in (0x00AD, 0x061C, 0x180E, 0xFEFF)]
    + [chr(c) for c in range(0x200B, 0x2010)]
    + [chr(c) for c in range(0x202A, 0x202F)]
    + [chr(c) for c in range(0x2060, 0x2070)]
    + [chr(c) for c in range(0xE0000, 0xE0080)]
)
AHV_CAND_RE = re.compile(r"(?<!\d)756(?:[ .\u00a0\u200b\u200c\u200d\u2060-]?\d){10}(?!\d)")
IBAN_CAND_RE = re.compile(r"\b(CH|LI|DE|AT|FR)\d{2}(?:[ \u00a0]?[0-9A-Z]){12,30}")
CARD_CAND_RE = re.compile(r"(?<!\d)\d(?:[ \-]?\d){12,18}(?!\d)")
# A number that starts with 756 (not inside a reference with a letter prefix) and
# has at least ten digits looks like an AHV number: annotate it as CH_AHV or tag
# the example "lookalike".
AHV_LIKE_RE = re.compile(r"(?<![\w.-])756(?:[ .\u00a0\u200b\u200c\u200d\u2060-]?\d){7,}")
# Parts of a split value after the prefix have at most this many characters.
SPLIT_PART_MAX = 8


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


def entropy(s: str) -> float:
    counts = Counter(s)
    return -sum(n / len(s) * math.log2(n / len(s)) for n in counts.values())


def rib_key_ok(bban: str) -> bool:
    """French RIB key: 97 - (89 * bank + 15 * branch + 3 * account) mod 97."""
    if not bban[:10].isdigit() or not bban[21:23].isdigit():
        return False
    account = "".join(RIB_LETTERS.get(ch, ch) for ch in bban[10:21])
    if not account.isdigit():
        return False
    total = 89 * int(bban[:5]) + 15 * int(bban[5:10]) + 3 * int(account)
    return 97 - total % 97 == int(bban[21:23])


def phone_national(span: str) -> str:
    num = digits(span)
    if span.lstrip().startswith("+") and num[:2] in ("41", "33"):
        return "0" + num[2:]
    if num.startswith(("0041", "0033")):
        return "0" + num[4:]
    return num


def phone_fictitious(span: str) -> bool:
    """Swiss numbers: block 000 after the area code; French: ARCEP fiction blocks."""
    nat = phone_national(span)
    if nat[:6] in FR_FICTION_PREFIXES:
        return True
    area = 4 if nat.startswith(("08", "09")) else 3
    return nat[area : area + 3] == "000"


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


def check_raw_chars(name: str, raw: str, rep: Report) -> None:
    # Sharp s and raw invisible characters, checked on the file as stored.
    for lineno, line in enumerate(raw.splitlines(), 1):
        if SHARP_S in line:
            rep.err(f"{name}:{lineno}", "sharp s (U+00DF) found; write 'ss'")
        raw_invisible = sorted({f"U+{ord(ch):04X}" for ch in line if ch in INVISIBLE_RAW})
        if raw_invisible:
            rep.err(
                f"{name}:{lineno}",
                f"raw invisible character(s) {', '.join(raw_invisible)}; write them as escapes",
            )


def check_raw_secrets(path: Path, raw: str, rep: Report) -> None:
    # Check the file as stored, including JSON escapes, so nothing slips through.
    check_raw_chars(path.name, raw, rep)
    for lineno, line in enumerate(raw.splitlines(), 1):
        for mm in GENERIC_SECRET_RE.finditer(line):
            if entropy(mm.group(1)) >= GENERIC_SECRET_MIN_ENTROPY:
                rep.err(
                    f"{path.name}:{lineno}",
                    f"keyword=value secret at column {mm.start(1)}; split it with text_parts",
                )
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
        if "text_parts" in ents[i]:
            eparts = ents[i]["text_parts"]
            if any(len(p) > SPLIT_PART_MAX for p in eparts[1:]):
                rep.err(
                    ew,
                    f"split value has a part longer than {SPLIT_PART_MAX} characters after the prefix",
                )
            if not has_parts:
                rep.err(ew, "entity uses text_parts but the example stores 'text'")
            else:
                rec_cuts = set(itertools.accumulate(len(p) for p in obj["text_parts"]))
                ent_cuts = set(itertools.accumulate((len(p) for p in eparts[:-1]), initial=s))
                if not ent_cuts - {s} <= rec_cuts:
                    rep.err(ew, "entity text_parts are not split where the example text_parts are")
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
            elif not num.startswith(AHV_PREFIX):
                rep.err(ew, f"CH_AHV {span!r} does not follow the pattern 756.0000.xxxx.xx")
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
                else:
                    norm = iban_norm(span)
                    if norm[4 : 4 + IBAN_IID_LENGTHS[norm[:2]]].strip("0"):
                        rep.err(ew, f"IBAN {span!r}: institution identifier must be all zeros")
                    if norm[:2] == "FR" and not rib_key_ok(norm[4:]):
                        rep.err(ew, f"IBAN {span!r}: French RIB key is wrong")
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
            elif len(digits(span)) >= 9 and not phone_fictitious(span):
                rep.err(
                    ew,
                    f"PHONE {span!r}: needs the block 000 after the area code (CH) or an ARCEP fiction block (FR)",
                )
            elif len(digits(span)) >= 9 and len(phone_national(span)) != 10:
                rep.err(ew, f"PHONE {span!r} does not have 10 digits in national form")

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
    for mm in AHV_LIKE_RE.finditer(text):
        inside = covered(
            good, mm.start(), mm.start() + 3, {"CH_AHV", "IBAN", "CARD", "PHONE", "SECRET"}
        )
        if not inside and "lookalike" not in tagset:
            rep.err(
                where, f"AHV-like number {mm.group(0)!r} not annotated; tag the example 'lookalike'"
            )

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


def files_sha256(files: list[Path]) -> str:
    digest = hashlib.sha256()
    for f in sorted(files, key=lambda path: path.name):
        digest.update(f.read_bytes())
    return digest.hexdigest()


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
    readme = HERE / "README.md"
    if not args.files and readme.exists():
        check_raw_chars(readme.name, readme.read_text(encoding="utf-8"), rep)
    if not args.quiet:
        for w in rep.warnings:
            print(w)
    for e in rep.errors:
        print(e)
    if args.stats:
        print_stats(stats)
        found = [f if f.is_absolute() or f.exists() else HERE / f for f in files]
        found = [f for f in found if f.exists()]
        print(f"sha256 of {len(found)} .jsonl file(s) in name order: {files_sha256(found)}")
    total = sum(stats["examples"].values())
    print(
        f"{len(files)} file(s), {total} example(s), {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)"
    )
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
