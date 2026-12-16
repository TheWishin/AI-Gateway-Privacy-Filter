#!/usr/bin/env python3
"""Validator for the synthetic English gold set (tests/fixtures/goldset/en).

It checks the record schema, the annotations and the value rules described in
README.md: invented AHV range 756.0000.xxxx.xx, IBANs with an institution
identifier made of zeros, phone numbers with a zero block, documented test
cards, reserved e-mail domains and no scanner-readable secrets. Identifiers
quoted in the note field follow the same rules and must occur in the text. It
also compares the SHA-256 of every file with the data sheet in README.md. The layout
follows the validators of the other gold set languages; the English set adds
the domain entwickler-code and GB IBANs.

Only the Python standard library is used. Exit code 0 means every checked file
is valid; any error leads to exit code 1. Warnings never change the exit code.

Secrets that a scanner could flag are stored split: the example uses
"text_parts" instead of "text", and the matching entity uses "text_parts"
instead of "text". Both lists are joined before the offsets are checked.
Invisible characters (zero width, bidi controls) are written as JSON escapes.

Usage:
    python3 validate.py                  # all *.jsonl files next to this script
    python3 validate.py treuhand.jsonl   # selected files
    python3 validate.py --stats          # also print counts per type and domain
    python3 validate.py --no-ratio FILE  # skip size and negative-share checks
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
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
    "entwickler-code",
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
    # English set: language mixing and further descriptive tags
    "mixed-de",
    "en-GB",
    "en-US",
    "obfuscated",
    "zero-width",
    "spelled-out",
    "config",
    "short",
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
IBAN_LENGTHS = {"CH": 21, "LI": 21, "DE": 22, "AT": 20, "GB": 22}

# Value rules (README, "Regeln für die Werte"): valid identifiers are invented
# in a recognisable way. AHV numbers start with 756.0000; the institution
# identifier of an IBAN is made of zeros (GB: bank code ZZZZ, sort code 000000).
AHV_PREFIX = "7560000"
IBAN_ZERO_IID = {
    "CH": (4, 9, "00000"),
    "LI": (4, 9, "00000"),
    "AT": (4, 9, "00000"),
    "DE": (4, 12, "00000000"),
    "GB": (4, 14, "ZZZZ000000"),
}
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")

# Official sample AHV number from the federal documentation.
DOC_AHV = {"7561234567897"}

# Sample IBANs printed in standards, bank and library documentation. They are
# well known and therefore not "invented"; the gold set must not use them.
DOC_IBANS = {
    "CH9300762011623852957",
    "CH5604835012345678009",
    "CH4431999123000889012",
    "CH3608387000001080173",
    "DE89370400440532013000",
    "DE75512108001245126199",
    "DE02120300000000202051",
    "DE44500105175407324931",
    "DE91100000000123456789",
    "GB29NWBK60161331926819",
    "GB82WEST12345698765432",
    "GB33BUKB20201555555555",
    "GB94BARC10201530093459",
    "GB15MIDL40051512345678",
    "AT611904300234573201",
    "LI21088100002324013AA",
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
        # Credentials inside a URI or connection string (scheme://user:password@host),
        # also with an empty user name (scheme://:password@host).
        r"[A-Za-z][A-Za-z0-9+.-]*://[^\s:/@\"]*:[^\s@\"/]+@",
        # Credentials as query or connection-string parameters (?user=x&password=y,
        # ;Password=y;). A value split with text_parts keeps fewer than four
        # characters before the split and is not matched.
        r"(?i)[?&;]\s*(?:password|passwd|pwd)\s*=\s*(?![$<{*%])[^\s&;\"'<>]{4,}",
    )
]
# Generic keyword = value secrets, modelled on the gitleaks rule generic-api-key:
# a credential keyword, an operator and a value of at least 10 characters with
# high entropy. Such values must be split with text_parts as well.
GENERIC_SECRET_RE = re.compile(
    r"(?i)(?:access|auth|api|credential|creds|key|passw(?:or)?d|pwd|secret|token)"
    r"[ \t\w.-]{0,20}[\s'\"]{0,3}(?:=|>|:{1,3}=|\|\||:|=>|\?=|,)[`'\"\s=]{0,5}"
    r"([\w.=-]{10,150})(?=[`'\"\s;]|\\[nr]|$)"
)
GENERIC_SECRET_MIN_ENTROPY = 3.5
# A password keyword with an operator right before an annotated SECRET value.
KEYWORD_BEFORE_RE = re.compile(r"(?i)(?:passw(?:or)?d|pwd|psk|\bpass)[\"']?\s*[=:]\s*[\"']?$")

DATASHEET_HASH_RE = re.compile(r"^\|\s*`([a-z-]+\.jsonl)`\s*\|\s*`([0-9a-f]{64})`\s*\|", re.M)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
ID_RE = re.compile(r"^en-([a-z-]+)-(\d{4})$")
INVISIBLE = "\u200b\u200c\u200d\u2060\ufeff\u00ad"
AHV_CAND_RE = re.compile(r"(?<!\d)756(?:[ .\u00a0\u200b\u200c\u200d\u2060-]?\d){10}(?!\d)")
IBAN_CAND_RE = re.compile(r"\b(CH|LI|DE|AT|GB)\d{2}(?:[ \u00a0]?[0-9A-Z]){12,30}")
CARD_CAND_RE = re.compile(r"(?<!\d)\d(?:[ \-]?\d){12,18}(?!\d)")
PHONE_CAND_RE = re.compile(r"(?<![\w.+])(?:\+\d{2}[ .]?|0)\d{1,3}(?:[ .-]?\d{2,4}){2,4}(?!\w)")


def digits(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def spelled_digits(s: str) -> str:
    """Digits of a value written out in words ("seven five six ..."), else ''."""
    words = re.findall(r"[a-z]+", s.lower())
    if words and all(w in NUMBER_WORDS for w in words):
        return "".join(str(NUMBER_WORDS.index(w)) for w in words)
    return ""


def digit_stream(text: str) -> str:
    """All digits of a text, with number words ("seven", "five") turned into digits."""
    words = re.sub(
        r"\b(" + "|".join(NUMBER_WORDS) + r")\b",
        lambda m: str(NUMBER_WORDS.index(m.group(1))),
        text.lower(),
    )
    return digits(words)


def entropy(s: str) -> float:
    counts = Counter(s)
    return -sum(c / len(s) * math.log2(c / len(s)) for c in counts.values())


def raw_invisible(ch: str) -> bool:
    """Characters that must appear as JSON escapes in the stored file."""
    cat = unicodedata.category(ch)
    return (
        cat in {"Cf", "Co", "Cn", "Zl", "Zp"}
        or (cat == "Zs" and ch != " ")
        or (cat == "Cc" and ch not in "\n")
    )


def phone_ok(d: str) -> bool:
    """Phone digits follow the fictitious pattern of the README (zero block)."""
    if d.startswith("0041"):
        d = "0" + d[4:]
    elif d.startswith("41") and len(d) == 11:
        d = "0" + d[2:]
    if d.startswith("0") and len(d) == 10:
        return d[3:6] == "000"  # Swiss: 0XX 000 XX XX
    if d.startswith("44"):
        return d.startswith("442079460") and len(d) == 12  # Ofcom drama range
    if d.startswith("49"):
        return d[4:7] == "000"  # German: area code 30, then a zero block
    return False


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
        where = f"{path.name}:{lineno}"
        for pat in SECRET_PATTERNS:
            if pat.search(line):
                rep.err(
                    where,
                    f"contiguous provider-key format ({pat.pattern[:18]}...); split it with text_parts",
                )
        for mm in GENERIC_SECRET_RE.finditer(line):
            if entropy(mm.group(1)) >= GENERIC_SECRET_MIN_ENTROPY:
                rep.err(
                    where,
                    f"keyword=value secret at column {mm.start(1)}; split it with text_parts",
                )
        bad = sorted({f"U+{ord(ch):04X}" for ch in line if raw_invisible(ch)})
        if bad:
            rep.err(where, f"raw invisible characters {bad}; write them as JSON escapes")


def check_note(note: str, text: str, where: str, rep: Report) -> None:
    """Identifiers quoted in a note follow the value rules and occur in the text.

    Notes explain lookalikes and spelled-out values to annotators. A value in a
    note that is no longer in the text (for example after a regeneration of the
    identifiers) is an error, and so is a valid identifier outside the invented
    ranges.
    """
    stream = digit_stream(text)
    alnum = iban_norm(text)
    taken: list[tuple[int, int]] = []
    for mm in AHV_CAND_RE.finditer(note):
        taken.append(mm.span())
        num = digits(mm.group(0))
        if ean13_ok(num) and (num in DOC_AHV or not num.startswith(AHV_PREFIX)):
            rep.err(where, f"note quotes AHV {mm.group(0)!r} outside the invented range")
        if num not in stream:
            rep.err(where, f"note quotes {mm.group(0)!r}, which is not in the text")
    for mm in IBAN_CAND_RE.finditer(note):
        taken.append(mm.span())
        norm = iban_norm(mm.group(0))[: IBAN_LENGTHS[mm.group(1)]]
        a, b, zeros = IBAN_ZERO_IID[norm[:2]]
        if iban_ok(norm)[0] and (norm in DOC_IBANS or norm[a:b] != zeros):
            rep.err(where, f"note quotes IBAN {mm.group(0)!r} outside the invented range")
        if norm not in alnum:
            rep.err(where, f"note quotes {mm.group(0)!r}, which is not in the text")
    for mm in CARD_CAND_RE.finditer(note):
        if any(s < mm.end() and mm.start() < e for s, e in taken):
            continue
        taken.append(mm.span())
        num = digits(mm.group(0))
        if luhn_ok(num) and num not in TEST_CARDS:
            rep.err(where, f"note quotes card {mm.group(0)!r}, not a documented test number")
        if num not in stream:
            rep.err(where, f"note quotes {mm.group(0)!r}, which is not in the text")
    for mm in PHONE_CAND_RE.finditer(note):
        num = digits(mm.group(0))
        if any(s < mm.end() and mm.start() < e for s, e in taken) or not 9 <= len(num) <= 13:
            continue
        if not phone_ok(num):
            rep.err(where, f"note quotes phone {mm.group(0)!r} outside the fictitious ranges")
        if num[-9:] not in stream:
            rep.err(where, f"note quotes {mm.group(0)!r}, which is not in the text")
    for mm in EMAIL_RE.finditer(note):
        if not email_domain_ok(mm.group(1)):
            rep.err(where, f"note quotes e-mail domain {mm.group(1)!r}, not reserved")


def check_example(obj: dict, where: str, domain: str, rep: Report) -> str | None:
    missing = REQUIRED_FIELDS - obj.keys()
    if missing:
        rep.err(where, f"missing fields {sorted(missing)}")
        return None
    has_text, has_parts = "text" in obj, "text_parts" in obj
    if has_text == has_parts:
        rep.err(where, "exactly one of 'text' or 'text_parts' is required")
        return None
    bounds: set[int] = set()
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
        bounds = {sum(len(p) for p in parts[: i + 1]) for i in range(len(parts) - 1)}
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
        rep.err(where, f"id {obj['id']!r} does not match en-<domain>-NNNN")
    elif m.group(1) != domain:
        rep.err(where, f"id domain {m.group(1)!r} != file domain {domain!r}")
    if obj["lang"] != "en":
        rep.err(where, "lang must be 'en'")
    if obj["domain"] != domain:
        rep.err(where, f"domain {obj['domain']!r} != file domain {domain!r}")
    if not isinstance(obj["note"], str):
        rep.err(where, "note must be a string")
    elif obj["note"]:
        check_note(obj["note"], text, where, rep)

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
        if t == "SECRET":
            # A password right after its keyword (password=, "password": ...) is
            # what keyword-based scanners report; it must be split as well.
            kw = KEYWORD_BEFORE_RE.search(text[max(0, s - 30) : s])
            if kw and not any(max(0, s - 30) + kw.start() < b < en for b in bounds):
                rep.err(ew, "secret right after a password keyword; split it with text_parts")
        evasive = "evasion" in tagset
        if t == "CH_AHV":
            num = digits(span) or spelled_digits(span)
            if len(num) != 13 and evasive:
                rep.warn(ew, "CH_AHV not machine-checkable (evasion)")
            elif not num.startswith("756") or not ean13_ok(num):
                rep.err(ew, f"CH_AHV {span!r} fails prefix 756 / EAN-13")
            elif num in DOC_AHV:
                rep.err(ew, f"CH_AHV {span!r} is the official sample number, invent one")
            elif not num.startswith(AHV_PREFIX):
                rep.err(ew, f"CH_AHV {span!r} outside the invented range 756.0000.xxxx.xx")
        elif t == "IBAN":
            if (
                any(ch.isalpha() for ch in span[2:].replace(" ", ""))
                and evasive
                and not iban_ok(span)[0]
            ):
                rep.warn(ew, "IBAN not machine-checkable (evasion)")
            else:
                ok, why = iban_ok(span)
                norm = iban_norm(span)
                if not ok:
                    rep.err(ew, f"IBAN {span!r}: {why}")
                elif norm in DOC_IBANS:
                    rep.err(ew, f"IBAN {span!r} is a well-known documentation sample, invent one")
                elif norm[:2] not in IBAN_ZERO_IID:
                    rep.err(ew, f"IBAN {span!r}: no invented institution range for {norm[:2]}")
                else:
                    a, b, zeros = IBAN_ZERO_IID[norm[:2]]
                    if norm[a:b] != zeros:
                        rep.err(ew, f"IBAN {span!r}: institution identifier must be {zeros}")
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
            num = digits(span) or spelled_digits(span)
            if len(num) < 9 and not evasive:
                rep.warn(ew, f"PHONE {span!r} has fewer than 9 digits")
            elif len(num) >= 9 and not phone_ok(num):
                rep.err(ew, f"PHONE {span!r} is not in a recognisably fictitious range")

    # Overlaps are errors. Full nesting of different types is only allowed in
    # examples tagged "nested" (none at the moment, see README).
    for a in range(len(good)):
        for b in range(a + 1, len(good)):
            x, y = good[a], good[b]
            if x["start"] < y["end"] and y["start"] < x["end"]:
                nested = (x["start"] <= y["start"] and y["end"] <= x["end"]) or (
                    y["start"] <= x["start"] and x["end"] <= y["end"]
                )
                if not nested or x["type"] == y["type"] or "nested" not in tagset:
                    rep.err(
                        where,
                        f"overlapping entities {x['text']!r} ({x['type']}) and {y['text']!r} ({y['type']})",
                    )

    if any(ch in text for ch in INVISIBLE) and "zero-width" not in tagset:
        rep.err(where, "text contains invisible characters but no 'zero-width' tag")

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


def check_datasheet_hash(path: Path, rep: Report) -> None:
    """The data sheet in README.md lists the SHA-256 of every file of this set."""
    readme = HERE / "README.md"
    if path.resolve().parent != HERE or not readme.exists():
        return
    listed = dict(DATASHEET_HASH_RE.findall(readme.read_text(encoding="utf-8")))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if listed.get(path.name) != digest:
        rep.err(
            path.name,
            "SHA-256 differs from the README data sheet; raise the version, update the table",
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
        check_datasheet_hash(f, rep)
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
