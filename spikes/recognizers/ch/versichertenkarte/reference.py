#!/usr/bin/env python3
"""Reference checker: Swiss health insurance card number (KVG card, 20 digits).

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements the rules of
docs/design/recognizers/ch/versichertenkarte.md:

  * analysis view: per code point NFKC, invisible code points removed,
    any Unicode decimal digit mapped to ASCII, offset map view -> original
  * candidate: exactly 20 digits, at most 3 separators between two digits,
    not part of a longer digit run (no digit, no digit+separator around it)
  * a context word in the window (60 code points before, 40 after) is
    mandatory, because no check digit procedure is verified:
      rule V: digits start with 80756 (UNVERIFIED prefix) + any context word
      rule W: other 20 digits + strong (card specific) context word
  * Luhn over all 20 digits is computed only as a confidence signal
    (UNVERIFIED), never as a gate
  * linear-time patterns: bounded repetitions, disjoint separator/digit
    classes, bounded context windows

It reads the JSONL vector file relative to its own location, checks every
expectation including offsets and the optional "conf:" tag, runs self-tests
and an adversarial timing test, and exits with 0 only if everything passes.

Usage:
    python3 reference.py [path/to/vectors.jsonl]
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

TYPE = "CH_HEALTH_CARD"
PREFIX = "80756"
WINDOW_BEFORE = 60
WINDOW_AFTER = 40

# Code points removed from the analysis view (zero-width and invisible format
# characters). Aligned with the evasion packages (class "remove").
REMOVE = {0x00AD, 0x034F, 0x180E, 0x200B, 0x200C, 0x200D, 0x2060, 0x2061,
          0x2062, 0x2063, 0x2064, 0xFEFF}

# Separators between digits (after NFKC; NBSP, NNBSP and fullwidth
# punctuation are already mapped).
SEP1 = r"[ \t\r\n.\-'/‐-―−’]"
CANDIDATE_RE = re.compile(
    r"(?<![0-9])(?<![0-9]" + SEP1 + r")"  # not inside a longer run
    + r"([0-9](?:" + SEP1 + r"{0,3}[0-9]){19})"
    + r"(?![0-9])(?!" + SEP1 + r"[0-9])"
)

APOS = r"['’]"
STRONG_CI = (
    r"versichertenkarte|krankenversicherungskarte|krankenkassenkarte"
    r"|versicherungskarte|kvg-karte|eu-kvk"
    r"|europäische krankenversicherungskarte"
    r"|carte d" + APOS + r"assurance(?:[- ]maladie)?"
    r"|carte européenne d" + APOS + r"assurance[- ]maladie"
    r"|tessera d" + APOS + r"assicurazione(?: malattie)?"
    r"|tessera sanitaria|tessera europea"
    r"|health insurance card|insurance card"
)
STRONG_CS = r"EHIC|CEAM|TEAM"
GENERIC_CI = (
    r"karten-?nr\.?|kartennummer|kennnummer|karte"
    r"|krankenkasse|krankenversicherung|krankenversicherer"
    r"|caisse-maladie|assurance-maladie|n[o°]\.? (?:de )?carte"
    r"|numéro de (?:la )?carte|cassa malati|n\. carta|numero (?:della )?carta"
    r"|card number|card no\.?|health insurer"
)
GENERIC_CS = r"KVG|LAMal|LAMai|OKP|AOS|AOMS"


def _word(alts: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)(?:" + alts + r")(?!\w)", flags)


STRONG = [_word(STRONG_CI, re.IGNORECASE), _word(STRONG_CS)]
GENERIC = STRONG + [_word(GENERIC_CI, re.IGNORECASE), _word(GENERIC_CS)]


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def build_view(text: str) -> tuple[str, list[int]]:
    """Analysis view and map from view index to original code point index."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        if ord(ch) in REMOVE:
            continue
        for c in unicodedata.normalize("NFKC", ch):
            if not ("0" <= c <= "9") and unicodedata.category(c) == "Nd":
                c = str(unicodedata.decimal(c))
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def to_original(idx: list[int], start: int, end: int) -> tuple[int, int]:
    if not (0 <= start < end <= len(idx)):
        raise ValueError("offset mapping error")  # fail closed in product
    return idx[start], idx[end - 1] + 1


def has_context(view: str, s: int, e: int, patterns: list[re.Pattern[str]]) -> bool:
    before = view[max(0, s - WINDOW_BEFORE):s]
    after = view[e:e + WINDOW_AFTER]
    return any(p.search(before) or p.search(after) for p in patterns)


def recognize(text: str) -> list[dict]:
    view, idx = build_view(text)
    result = []
    for m in CANDIDATE_RE.finditer(view):
        s, e = m.start(1), m.end(1)
        digits = re.sub(r"[^0-9]", "", m.group(1))
        if digits.startswith(PREFIX):
            if not has_context(view, s, e, GENERIC):
                continue
            conf = 0.95 if luhn_ok(digits) else 0.85
        else:
            if not has_context(view, s, e, STRONG):
                continue
            conf = 0.70
        os_, oe = to_original(idx, s, e)
        result.append({"type": TYPE, "start": os_, "end": oe, "conf": conf})
    return result


def self_tests() -> list[str]:
    errors: list[str] = []
    # Worked examples from the design document (section 3).
    if not luhn_ok("80756999010000000010"):
        errors.append("80756999010000000010 must be Luhn-valid")
    if luhn_ok("80756999010000000011"):
        errors.append("80756999010000000011 must be Luhn-invalid")
    if not luhn_ok("4111111111111111"):
        errors.append("public test card 4111111111111111 must be Luhn-valid")
    # Recursive modulo 10 of the synthetic QR reference (negative vector).
    table = (0, 9, 4, 6, 8, 2, 7, 1, 3, 5)
    carry = 0
    for d in "00000000000000999012345678":
        carry = table[(carry + int(d)) % 10]
    if (10 - carry) % 10 != 1:
        errors.append("QR reference check digit must be 1")
    # EAN-13 of the synthetic AHV numbers used next to card numbers.
    for ahv in ("7561234567897", "7569999000017"):
        t = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(ahv[:12]))
        if (10 - t % 10) % 10 != int(ahv[12]):
            errors.append(f"AHV {ahv} check digit wrong")
    return errors


def adversarial(limit_s: float = 2.0) -> list[str]:
    errors: list[str] = []
    texts = {
        "digit-run": "8" * 120_000,
        "spaced-digits": "Versichertenkarte 1 " * 6_000,
        "sep-runs": ("8" + " .-" * 3) * 15_000,
        "groups-of-5": "80756 " * 20_000,
        "ctx-19-digits": "Karten-Nr. 8075699901000000001 " * 4_000,
        "ctx-20-digits": "Karten-Nr. 80756999010000000010 " * 4_000,
        "zw-mix": ("8\u200b0\u200b7\u200b5\u200b6 " + "1\u200b" * 15) * 3_000,
    }
    for name, t in texts.items():
        if len(t) < 100_000:
            errors.append(f"adversarial text {name} too short: {len(t)}")
        t0 = time.perf_counter()
        recognize(t)
        dt = time.perf_counter() - t0
        print(f"  adversarial {name:14s} len={len(t):7d} time={dt:.3f}s")
        if dt >= limit_s:
            errors.append(f"adversarial {name} took {dt:.3f}s (limit {limit_s}s)")
    return errors


def main() -> int:
    default = (Path(__file__).resolve().parents[4] / "tests" / "fixtures"
               / "recognizers" / "ch" / "versichertenkarte.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    failures: list[str] = []
    count = 0
    seen: set[str] = set()
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            if not line.strip():
                continue
            vec = json.loads(line)
            count += 1
            vid = vec["id"]
            if vid in seen:
                failures.append(f"{vid}: duplicate id")
            seen.add(vid)
            for key in ("expect", "tags", "note"):
                if key not in vec:
                    failures.append(f"{vid}: missing field {key}")
            text = vec["text"] if "text" in vec else "".join(vec["text_parts"])
            hits = recognize(text)
            want = sorted((e["type"], e["start"], e["end"]) for e in vec["expect"])
            got = sorted((h["type"], h["start"], h["end"]) for h in hits)
            if want != got:
                failures.append(f"{vid} (line {line_no}): want {want}, got {got}")
                continue
            confs = [t[5:] for t in vec.get("tags", []) if t.startswith("conf:")]
            if confs and hits:
                got_conf = sorted({f"{h['conf']:.2f}" for h in hits})
                if sorted(set(confs)) != got_conf:
                    failures.append(f"{vid}: conf tags {confs}, got {got_conf}")
    print(f"vectors: {count}, failures: {len(failures)}")
    failures += self_tests()
    failures += adversarial()
    for f in failures:
        print("FAIL", f)
    if failures:
        return 1
    print("OK: all vectors, self-tests and adversarial timing passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
