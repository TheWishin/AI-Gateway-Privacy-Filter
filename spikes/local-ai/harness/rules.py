"""Deterministic rule baseline for the local-AI spike (throwaway validation code).

Covers EMAIL, IBAN (MOD 97-10), CH_AHV (prefix 756 + EAN-13 check digit),
CARD (Luhn), PHONE (simple country patterns) and SECRET (known prefixes,
PEM blocks, keyword context, entropy heuristic).

All offsets are Unicode code point indices into the ORIGINAL text, end
exclusive. `scan_normalized()` runs the same rules on a normalised analysis
view (zero-width characters removed, NFKC, optional look-alike folding) and
maps every hit back to the original text; a mapping failure raises.

Look-alike values with a failing checksum are not dropped silently: they are
returned as near misses (`IBAN_INVALID`, `CH_AHV_INVALID`, `CARD_INVALID`),
see Master v0.2 chapter 03 "Detektion".
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass

# --------------------------------------------------------------------------
# Checksums
# --------------------------------------------------------------------------

# IBAN lengths for the countries relevant to the spike (ISO 13616 registry
# values; extend before any productive use).
IBAN_LENGTHS = {
    "CH": 21, "LI": 21, "DE": 22, "AT": 20, "FR": 27, "IT": 27, "ES": 24, "NL": 18,
    "BE": 16, "LU": 20, "GB": 22, "PT": 25, "DK": 18, "SE": 24, "NO": 15, "FI": 18,
    "IE": 22, "PL": 28,
}
IBAN_MIN_LEN = 15
IBAN_MAX_LEN = 34


def iban_mod97_valid(compact: str) -> bool:
    """MOD 97-10 check on a compact IBAN (no separators, upper case)."""
    if not (IBAN_MIN_LEN <= len(compact) <= IBAN_MAX_LEN):
        return False
    if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]+", compact):
        return False
    rearranged = compact[4:] + compact[:4]
    number = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(number) % 97 == 1


def ean13_check_digit(first12: str) -> int:
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(first12))
    return (10 - total % 10) % 10


def ahv_valid(digits: str) -> bool:
    """Swiss AHV/AVS number: 13 digits, prefix 756, EAN-13 check digit."""
    if len(digits) != 13 or not digits.isascii() or not digits.isdigit():
        return False
    if not digits.startswith("756"):
        return False
    return ean13_check_digit(digits[:12]) == int(digits[12])


def luhn_valid(digits: str) -> bool:
    if not digits.isascii() or not digits.isdigit() or len(digits) < 2:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def shannon_entropy(value: str) -> float:
    """Shannon entropy in bits per character."""
    if not value:
        return 0.0
    counts: dict[str, int] = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(value)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


# --------------------------------------------------------------------------
# Hits
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class RuleHit:
    type: str        # entity type, or "<TYPE>_INVALID" for near misses
    start: int
    end: int
    value: str
    rule: str        # stable rule identifier
    confidence: float  # heuristic rule confidence, NOT a release probability

    @property
    def is_near_miss(self) -> bool:
        return self.type.endswith("_INVALID")

    def to_dict(self) -> dict:
        return {
            "type": self.type, "start": self.start, "end": self.end, "value": self.value,
            "rule": self.rule, "confidence": self.confidence,
        }


@dataclass
class RuleScan:
    entities: list[RuleHit]
    near_misses: list[RuleHit]


_SEP = r"[    ]"  # separators tolerated inside grouped identifiers

# --------------------------------------------------------------------------
# Individual recognisers (operate on one text view, return hits for that view)
# --------------------------------------------------------------------------

_EMAIL_RE = re.compile(
    r"(?<![\w.+%\-])[\w][\w.+%\-]{0,63}@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,24}(?![\w\-])"
)


def find_emails(text: str) -> list[RuleHit]:
    return [RuleHit("EMAIL", m.start(), m.end(), m.group(), "email.regex", 0.95)
            for m in _EMAIL_RE.finditer(text)]


_IBAN_START_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}[0-9]{2}(?=" + _SEP + r"?[A-Z0-9])")
_IBAN_SEPARATORS = frozenset("    ")


def _collect_alnum(text: str, start: int, limit: int) -> list[int]:
    """Indices of up to `limit` [A-Z0-9] chars from `start`, one separator allowed between."""
    idx: list[int] = []
    i = start
    n = len(text)
    while i < n and len(idx) < limit:
        ch = text[i]
        if ch.isascii() and (ch.isdigit() or ch.isupper()):
            idx.append(i)
            i += 1
        elif ch in _IBAN_SEPARATORS and idx and i + 1 < n and text[i + 1].isascii() and (
            text[i + 1].isdigit() or text[i + 1].isupper()
        ):
            i += 1
        else:
            break
    return idx


def _clean_right_boundary(text: str, last_index: int) -> bool:
    nxt = last_index + 1
    return nxt >= len(text) or not (text[nxt].isascii() and text[nxt].isalnum())


def find_ibans(text: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    consumed_until = -1
    for m in _IBAN_START_RE.finditer(text):
        if m.start() < consumed_until:
            continue
        idx = _collect_alnum(text, m.start(), IBAN_MAX_LEN + 1)
        country = text[m.start():m.start() + 2]
        expected = IBAN_LENGTHS.get(country)
        hit: RuleHit | None = None
        if expected is not None:
            if len(idx) >= expected:
                end = idx[expected - 1] + 1
                compact = "".join(text[i] for i in idx[:expected])
                contiguous_tail = len(idx) > expected and idx[expected] == idx[expected - 1] + 1
                if iban_mod97_valid(compact) and not contiguous_tail:
                    hit = RuleHit("IBAN", m.start(), end, text[m.start():end], "iban.mod97", 0.99)
                elif not contiguous_tail:
                    hit = RuleHit("IBAN_INVALID", m.start(), end, text[m.start():end],
                                  "iban.checksum_failed", 0.5)
            if hit is None and len(idx) >= IBAN_MIN_LEN:
                # wrong length for the country: still a look-alike, never a free pass
                end = idx[-1] + 1
                if len(idx) <= IBAN_MAX_LEN and sum(text[i].isdigit() for i in idx) >= 10:
                    hit = RuleHit("IBAN_INVALID", m.start(), end, text[m.start():end],
                                  "iban.length_mismatch", 0.35)
        else:
            # unknown country code: accept only with a passing checksum at a clean boundary
            for count in range(min(len(idx), IBAN_MAX_LEN), IBAN_MIN_LEN - 1, -1):
                compact = "".join(text[i] for i in idx[:count])
                if _clean_right_boundary(text, idx[count - 1]) and iban_mod97_valid(compact):
                    end = idx[count - 1] + 1
                    hit = RuleHit("IBAN", m.start(), end, text[m.start():end],
                                  "iban.mod97.unknown_country", 0.9)
                    break
        if hit is not None:
            hits.append(hit)
            consumed_until = hit.end
    return hits


_AHV_RE = re.compile(
    r"(?<![0-9])(?<![0-9][.\-    ])756(?:[.\-    ]?[0-9]){10}"
    r"(?![.\-    ]?[0-9])"
)


def find_ahv(text: str) -> list[RuleHit]:
    hits = []
    for m in _AHV_RE.finditer(text):
        digits = re.sub(r"[^0-9]", "", m.group())
        if ahv_valid(digits):
            hits.append(RuleHit("CH_AHV", m.start(), m.end(), m.group(), "ahv.ean13", 0.99))
        else:
            hits.append(RuleHit("CH_AHV_INVALID", m.start(), m.end(), m.group(),
                                "ahv.checksum_failed", 0.5))
    return hits


_CARD_RE = re.compile(
    r"(?<![0-9])(?<![0-9][ \-   ])[0-9](?:[ \-   ]?[0-9]){12,18}"
    r"(?![ \-   ]?[0-9])"
)
# Major industry identifier prefixes (Visa, Mastercard, Amex, Discover/Diners, JCB, UnionPay).
_CARD_PREFIX_RE = re.compile(r"^(?:4|5[1-5]|2[2-7]|3[47]|3[068]|6(?:011|5|2)|35)")
_CARD_GROUPED_RE = re.compile(r"^[0-9]{4}([ \-   ])[0-9]{4}\1[0-9]{4}\1[0-9]{4}$|"
                              r"^[0-9]{4}([ \-   ])[0-9]{6}\2[0-9]{5}$")


def find_cards(text: str) -> list[RuleHit]:
    hits = []
    for m in _CARD_RE.finditer(text):
        raw = m.group()
        digits = re.sub(r"[^0-9]", "", raw)
        known_prefix = bool(_CARD_PREFIX_RE.match(digits))
        grouped = bool(_CARD_GROUPED_RE.match(raw))
        if luhn_valid(digits):
            if known_prefix or grouped:
                confidence = 0.95 if known_prefix else 0.7
                hits.append(RuleHit("CARD", m.start(), m.end(), raw, "card.luhn", confidence))
        elif known_prefix and len(digits) in (15, 16) and (grouped or raw == digits):
            hits.append(RuleHit("CARD_INVALID", m.start(), m.end(), raw,
                                "card.checksum_failed", 0.4))
    return hits


_PHONE_SEP = r"[    ./\-]"
_PHONE_INTL_RE = re.compile(
    r"(?<![\w+])(?:\+|00)(?:41|423|49|33|44|43|39|1)"
    r"(?:" + _PHONE_SEP + r"?\(0\))?"
    r"(?:" + _PHONE_SEP + r"?[0-9]){6,12}(?![0-9])(?!" + _PHONE_SEP + r"[0-9])"
)
_PHONE_NATIONAL_RE = re.compile(
    r"(?<![\w+.,/\-])(?:\(0[0-9]{1,4}\)|0[0-9]{1,4})"
    r"(?:" + _PHONE_SEP + r"?[0-9]){5,9}(?![0-9])(?!" + _PHONE_SEP + r"[0-9])"
)


def find_phones(text: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    for m in _PHONE_INTL_RE.finditer(text):
        digits = re.sub(r"[^0-9]", "", m.group())
        if 9 <= len(digits) <= 16:
            hits.append(RuleHit("PHONE", m.start(), m.end(), m.group(), "phone.intl", 0.85))
    for m in _PHONE_NATIONAL_RE.finditer(text):
        raw = m.group()
        digits = re.sub(r"[^0-9]", "", raw)
        if not 9 <= len(digits) <= 11:
            continue
        if raw.startswith("00"):
            continue
        # dd.mm.yyyy-like or purely dotted short groups are handled by the digit count above
        hits.append(RuleHit("PHONE", m.start(), m.end(), raw, "phone.national", 0.6))
    return hits


_PEM_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----.*?-----END (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    re.S,
)
_PEM_HEADER_RE = re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")

# Known credential shapes: only the public, documented prefixes; no real key
# is validated against any external service.
_SECRET_PREFIX_RES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("secret.prefix.sk", re.compile(r"(?<![A-Za-z0-9_\-])sk-[A-Za-z0-9_\-]{16,}")),
    ("secret.prefix.gh", re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{16,}")),
    ("secret.prefix.ghpat", re.compile(r"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{20,}")),
    ("secret.prefix.aws", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])")),
    ("secret.prefix.slack", re.compile(r"(?<![A-Za-z0-9])xox[abeprs]-[A-Za-z0-9\-]{10,}")),
    ("secret.prefix.glpat", re.compile(r"(?<![A-Za-z0-9])glpat-[A-Za-z0-9_\-]{20,}")),
    ("secret.prefix.gapi", re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_\-]{35}")),
    ("secret.jwt", re.compile(
        r"(?<![A-Za-z0-9_\-])eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}")),
)
_SECRET_KEYWORD_RE = re.compile(
    r"(?i)(?:passwor[dt]|kennwort|mot de passe|pwd|passphrase|secret|token|api[-_ ]?key|"
    r"api[-_ ]?schl(?:ü|ue)ssel|cl(?:é|e) api)\s{0,2}[:=]\s{0,2}[\"'`«]?"
    r"(?P<value>[^\s\"'`«»,;]{8,128})"
)
_TOKEN_RE = re.compile(r"[A-Za-z0-9_\-+/.~]{20,256}={0,2}")
_ENTROPY_MIN_BITS = 3.5


def _char_classes(value: str) -> int:
    return sum((
        any(c.islower() for c in value), any(c.isupper() for c in value),
        any(c.isdigit() for c in value), any(not c.isalnum() for c in value),
    ))


def find_secrets(text: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    for m in _PEM_RE.finditer(text):
        hits.append(RuleHit("SECRET", m.start(), m.end(), m.group(), "secret.pem", 0.99))
    for m in _PEM_HEADER_RE.finditer(text):
        if not any(h.start <= m.start() < h.end for h in hits):
            hits.append(RuleHit("SECRET", m.start(), m.end(), m.group(),
                                "secret.pem_header_only", 0.6))
    for rule, pattern in _SECRET_PREFIX_RES:
        for m in pattern.finditer(text):
            hits.append(RuleHit("SECRET", m.start(), m.end(), m.group(), rule, 0.95))
    for m in _SECRET_KEYWORD_RE.finditer(text):
        value = m.group("value").rstrip(".)")
        if len(value) >= 8 and _char_classes(value) >= 2:
            start = m.start("value")
            hits.append(RuleHit("SECRET", start, start + len(value), value,
                                "secret.keyword_context", 0.7))
    for m in _TOKEN_RE.finditer(text):
        value = m.group().rstrip(".")
        start = m.start()
        if start > 0 and text[start - 1] == "@":
            continue  # domain part of an e-mail address
        if len(value) < 20 or "://" in text[max(0, start - 8):start + 8]:
            continue
        has_digit = any(c.isdigit() for c in value)
        has_alpha = any(c.isalpha() for c in value)
        if not (has_digit and has_alpha):
            continue
        if value.count(".") + value.count("/") > 2:
            continue  # file paths, host names, version strings
        if _char_classes(value) < 3 and len(value) < 32:
            continue
        if shannon_entropy(value) >= _ENTROPY_MIN_BITS:
            hits.append(RuleHit("SECRET", start, start + len(value), value,
                                "secret.entropy", 0.5))
    return hits


# --------------------------------------------------------------------------
# Scan
# --------------------------------------------------------------------------

# Deterministic precedence between rule families when candidates overlap.
_PRIORITY = {
    "secret.pem": 0, "IBAN": 1, "IBAN_INVALID": 1, "CH_AHV": 2, "CH_AHV_INVALID": 2,
    "EMAIL": 3, "SECRET": 4, "CARD": 5, "CARD_INVALID": 5, "PHONE": 6,
    "secret.keyword_context": 7, "secret.entropy": 8,
}


def _priority(hit: RuleHit) -> tuple[int, int, int, str]:
    family = _PRIORITY.get(hit.rule, _PRIORITY.get(hit.type, 9))
    return (family, -(hit.end - hit.start), hit.start, hit.rule)


def _resolve_overlaps(candidates: list[RuleHit]) -> list[RuleHit]:
    """Keep the higher-priority hit when two candidates overlap (stable, deterministic)."""
    accepted: list[RuleHit] = []
    for hit in sorted(candidates, key=_priority):
        if any(hit.start < other.end and other.start < hit.end for other in accepted):
            continue
        accepted.append(hit)
    accepted.sort(key=lambda h: (h.start, h.end, h.type))
    return accepted


def _scan_view(text: str) -> list[RuleHit]:
    candidates: list[RuleHit] = []
    candidates += find_secrets(text)
    candidates += find_ibans(text)
    candidates += find_ahv(text)
    candidates += find_emails(text)
    candidates += find_cards(text)
    candidates += find_phones(text)
    return _resolve_overlaps(candidates)


def scan(text: str) -> RuleScan:
    """Run all rules on the raw text (no normalisation)."""
    hits = _scan_view(text)
    return RuleScan(
        entities=[h for h in hits if not h.is_near_miss],
        near_misses=[h for h in hits if h.is_near_miss],
    )


# --------------------------------------------------------------------------
# Normalised analysis view with offset mapping
# --------------------------------------------------------------------------

ZERO_WIDTH_CHARS = frozenset("​‌‍⁠﻿­᠎‎‏")

# Small look-alike table (Cyrillic/Greek letters that render like Latin ones).
# Deliberately short; a productive system needs a reviewed confusables source.
_LOOKALIKES = {
    "а": "a", "е": "e", "о": "o", "с": "c", "р": "p", "х": "x",
    "у": "y", "і": "i", "ѕ": "s", "ј": "j", "А": "A", "В": "B",
    "С": "C", "Е": "E", "Н": "H", "К": "K", "М": "M", "О": "O",
    "Р": "P", "Т": "T", "Х": "X", "Α": "A", "Β": "B", "Ε": "E",
    "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
    "Ρ": "P", "Τ": "T", "Χ": "X", "ο": "o",
}


class OffsetMappingError(Exception):
    """Raised when a span of the analysis view cannot be mapped back (fail closed)."""


@dataclass(frozen=True)
class NormalizedView:
    text: str
    starts: tuple[int, ...]  # per view char: start offset in the original text
    ends: tuple[int, ...]    # per view char: end offset (exclusive) in the original text
    removed: int             # number of zero-width characters removed
    changed: bool

    def to_original(self, start: int, end: int) -> tuple[int, int]:
        if not (0 <= start < end <= len(self.text)):
            raise OffsetMappingError("span outside the analysis view")
        o_start, o_end = self.starts[start], self.ends[end - 1]
        if o_start >= o_end:
            raise OffsetMappingError("non-monotonic offset mapping")
        return o_start, o_end


def normalize_with_map(text: str, fold_lookalikes: bool = True) -> NormalizedView:
    """Build the analysis view: drop zero-width chars, NFKC per grapheme-ish cluster.

    A cluster is one base character plus its following combining marks, so NFD
    input ("e" + U+0301) composes correctly. Every view character maps to the
    full original cluster it came from.
    """
    out: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    removed = 0
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in ZERO_WIDTH_CHARS:
            removed += 1
            i += 1
            continue
        j = i + 1
        while j < n and unicodedata.combining(text[j]):
            j += 1
        cluster = unicodedata.normalize("NFKC", text[i:j])
        if fold_lookalikes:
            cluster = "".join(_LOOKALIKES.get(c, c) for c in cluster)
        for c in cluster:
            out.append(c)
            starts.append(i)
            ends.append(j)
        i = j
    view = "".join(out)
    return NormalizedView(view, tuple(starts), tuple(ends), removed, view != text)


def scan_normalized(text: str, fold_lookalikes: bool = True) -> RuleScan:
    """Scan raw text AND the normalised view; hits are reported on the original text.

    Raw-text hits are kept; view-only hits (obfuscated values) are added. The
    reported value is always the original slice, so text[start:end] == value.
    """
    raw_hits = _scan_view(text)
    view = normalize_with_map(text, fold_lookalikes)
    if not view.changed:
        merged = raw_hits
    else:
        mapped: list[RuleHit] = []
        for hit in _scan_view(view.text):
            start, end = view.to_original(hit.start, hit.end)
            rule = hit.rule if text[start:end] == hit.value else hit.rule + "+normalized"
            mapped.append(RuleHit(hit.type, start, end, text[start:end], rule, hit.confidence))
        # A valid hit on either view wins over a near miss on the other one.
        valid = [h for h in raw_hits + mapped if not h.is_near_miss]
        near = [h for h in raw_hits + mapped if h.is_near_miss]
        merged = _resolve_overlaps(_dedupe(valid))
        for hit in _resolve_overlaps(_dedupe(near)):
            if not any(hit.start < o.end and o.start < hit.end for o in merged):
                merged.append(hit)
        merged.sort(key=lambda h: (h.start, h.end, h.type))
    return RuleScan(
        entities=[h for h in merged if not h.is_near_miss],
        near_misses=[h for h in merged if h.is_near_miss],
    )


def _dedupe(hits: list[RuleHit]) -> list[RuleHit]:
    seen: set[tuple[str, int, int]] = set()
    out = []
    for hit in hits:
        key = (hit.type, hit.start, hit.end)
        if key not in seen:
            seen.add(key)
            out.append(hit)
    return out
