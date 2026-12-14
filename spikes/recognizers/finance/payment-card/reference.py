#!/usr/bin/env python3
"""Reference checker for the CARD (payment card number, PAN) recognizer draft.

Concept-phase spike: throwaway validation code, not product code.
Standard library only.

Usage:
    python3 reference.py [path/to/payment-card.jsonl]

Reads the test vectors (JSON Lines), runs the reference detector on every
vector and compares the detected spans (half-open Unicode code point offsets
into the ORIGINAL text) with the expectations. A tag "conf:<stage>" on a
vector is checked against the confidence stage of every detected span.
Afterwards a linearity check runs on long synthetic inputs.
Exit code 0 on success, 1 on any mismatch or malformed vector.

Pipeline (see docs/design/recognizers/finance/payment-card.md):
    original text
      -> analysis view: format characters (Cf) removed, every decimal digit
         (any script, incl. full-width) mapped to ASCII, other characters
         NFKC-normalised, each view character mapped to its original index
      -> single linear pass: groups of digits / mask characters separated by
         1..3 separator characters form a run
      -> per run: Luhn, issuer range (IIN) table, grouping, context words
      -> decision table (HIGH / MEDIUM / LOW / no hit)
      -> spans mapped back to original offsets
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import NamedTuple

ENTITY = "CARD"
MIN_LEN = 13
MAX_LEN = 19
MAX_SEP = 3  # separator characters tolerated between two groups
CTX_BEFORE = 48
CTX_AFTER = 32

SEPARATORS = frozenset(" \t\n\r-.‐‑‒–—−")
MASK_CHARS = frozenset("*x#•")  # compared after lower-casing ('X' -> 'x')

# Issuer ranges: (brand, low prefix, high prefix, allowed lengths).
# Prefixes are compared on equal width. Source: see design document, table 4.
_R = range
IIN_TABLE: tuple[tuple[str, str, str, frozenset[int]], ...] = (
    ("VISA", "4", "4", frozenset({13, 16, 19})),
    ("MASTERCARD", "51", "55", frozenset({16})),
    ("MASTERCARD", "2221", "2720", frozenset({16})),
    ("AMEX", "34", "34", frozenset({15})),
    ("AMEX", "37", "37", frozenset({15})),
    ("DINERS", "30", "30", frozenset(_R(14, 20))),
    ("DINERS", "36", "36", frozenset(_R(14, 20))),
    ("DINERS", "38", "39", frozenset(_R(14, 20))),
    ("DISCOVER", "6011", "6011", frozenset(_R(16, 20))),
    ("DISCOVER", "644", "649", frozenset(_R(16, 20))),
    ("DISCOVER", "65", "65", frozenset(_R(16, 20))),
    ("JCB", "3528", "3589", frozenset(_R(16, 20))),
    ("UNIONPAY", "62", "62", frozenset(_R(16, 20))),
    ("MAESTRO", "5018", "5018", frozenset(_R(13, 20))),
    ("MAESTRO", "5020", "5020", frozenset(_R(13, 20))),
    ("MAESTRO", "5038", "5038", frozenset(_R(13, 20))),
    ("MAESTRO", "5893", "5893", frozenset(_R(13, 20))),
    ("MAESTRO", "6304", "6304", frozenset(_R(13, 20))),
    ("MAESTRO", "6759", "6759", frozenset(_R(13, 20))),
    ("MAESTRO", "6761", "6763", frozenset(_R(13, 20))),
)

CARD_CONTEXT = (
    # de
    "kreditkarte", "debitkarte", "karte", "kartennummer", "kartennr",
    "gültig bis", "ablaufdatum", "prüfnummer",
    # fr
    "carte bancaire", "carte de crédit", "carte", "numéro de carte",
    "date d'expiration", "cryptogramme",
    # it
    "carta di credito", "carta", "numero della carta", "scadenza", "bancomat",
    # en
    "credit card", "debit card", "card", "card number", "card no", "expiry",
    # brands and technical terms (all languages)
    "visa", "mastercard", "amex", "american express", "maestro", "diners",
    "discover", "jcb", "unionpay", "pan", "cvc", "cvv",
)
NEGATIVE_CONTEXT = (
    # de
    "bestellnummer", "bestell-nr", "auftragsnummer", "sendungsnummer",
    "rechnungsnummer", "referenz", "seriennummer", "zeitstempel",
    # fr
    "numéro de commande", "numéro de suivi", "référence", "horodatage",
    # it
    "numero d'ordine", "numero di spedizione", "riferimento",
    # en
    "order number", "tracking", "reference", "invoice", "serial", "timestamp",
    # other Luhn identifiers, handled by their own recognizer package
    "imei",
)


def _word_regex(words: tuple[str, ...]) -> re.Pattern[str]:
    # Plain alternation of literals inside word boundaries; applied only to a
    # bounded window, so the cost per run is constant.
    alt = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)")


CARD_RE = _word_regex(CARD_CONTEXT)
NEG_RE = _word_regex(NEGATIVE_CONTEXT)

STEPS = 0  # deterministic work counter for the linearity check


class Group(NamedTuple):
    start: int  # view index, inclusive
    end: int  # view index, exclusive
    chars: str  # digits and mask characters ('x', '*', '#', bullet)


class Hit(NamedTuple):
    start: int  # original index, inclusive
    end: int  # original index, exclusive
    stage: str  # high | medium | low
    reason: str


def build_view(text: str) -> tuple[str, list[int]]:
    """Return (view, origin) where origin[i] is the original index of view[i]."""
    chars: list[str] = []
    origin: list[int] = []
    for i, ch in enumerate(text):
        if unicodedata.category(ch) == "Cf":
            continue  # zero-width and other format characters
        dec = unicodedata.decimal(ch, None)
        norm = str(dec) if dec is not None else unicodedata.normalize("NFKC", ch)
        for c in norm.lower():
            chars.append(c)
            origin.append(i)
    return "".join(chars), origin


def luhn_ok(digits: str) -> bool:
    total = 0
    for pos, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if pos % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def issuer(digits: str) -> str | None:
    for brand, low, high, lengths in IIN_TABLE:
        width = len(low)
        if len(digits) in lengths and low <= digits[:width] <= high:
            return brand
    return None


def standard_grouping(groups: list[str]) -> bool:
    sizes = [len(g) for g in groups]
    if len(sizes) == 1:
        return True
    if sizes in ([4, 6, 5], [4, 6, 4]):
        return True
    return len(sizes) >= 4 and all(s == 4 for s in sizes[:-1]) and 1 <= sizes[-1] <= 4


def is_group_char(c: str) -> bool:
    return "0" <= c <= "9" or c in MASK_CHARS


def scan_groups(view: str) -> list[list[Group]]:
    """Single pass: split the view into runs of valid groups."""
    global STEPS
    runs: list[list[Group]] = []
    current: list[Group] = []
    gap = 0  # separator characters since the last group
    i, n = 0, len(view)
    while i < n:
        STEPS += 1
        c = view[i]
        if is_group_char(c):
            j = i
            while j < n and is_group_char(view[j]):
                STEPS += 1
                j += 1
            chunk = view[i:j]
            before_ok = i == 0 or not view[i - 1].isalnum()
            after_ok = j == n or not view[j].isalnum()
            mask_only = all(ch in MASK_CHARS for ch in chunk)
            valid = before_ok and after_ok and not (mask_only and len(chunk) < 2)
            if valid and current and 1 <= gap <= MAX_SEP:
                current.append(Group(i, j, chunk))
            else:
                if current:
                    runs.append(current)
                current = [Group(i, j, chunk)] if valid else []
            gap = 0
            i = j
            continue
        if c in SEPARATORS and current:
            gap += 1
            if gap > MAX_SEP:
                runs.append(current)
                current = []
        elif current:
            runs.append(current)
            current = []
            gap = 0
        i += 1
    if current:
        runs.append(current)
    return runs


def context(view: str, start: int, end: int) -> tuple[bool, bool]:
    window = view[max(0, start - CTX_BEFORE):start] + " " + view[end:end + CTX_AFTER]
    return bool(CARD_RE.search(window)), bool(NEG_RE.search(window))


def classify(digits: str, grouped_ok: bool, card_ctx: bool, neg_ctx: bool) -> tuple[str, str] | None:
    """Decision table of the design document, section 6."""
    if len(set(digits)) == 1:
        return None  # repeated digits (rule R7)
    valid = luhn_ok(digits)
    brand = issuer(digits)
    if valid and brand:
        return ("high", "luhn+iin:" + brand)  # grouping irrelevant (evasion)
    if not grouped_ok:
        return None
    if valid and card_ctx:
        return ("medium", "luhn+context")
    if valid and not neg_ctx:
        return ("low", "luhn-only")
    if not valid and brand and card_ctx:
        return ("medium", "iin+context, luhn failed")
    if not valid and card_ctx:
        return ("low", "context, luhn failed")
    return None


def detect(text: str) -> list[Hit]:
    global STEPS
    view, origin = build_view(text)
    hits: list[Hit] = []

    def emit(first: Group, last: Group, stage: str, reason: str) -> None:
        hits.append(Hit(origin[first.start], origin[last.end - 1] + 1, stage, reason))

    for run in scan_groups(view):
        chars = "".join(g.chars for g in run)
        if len(chars) < MIN_LEN:
            continue
        card_ctx, neg_ctx = context(view, run[0].start, run[-1].end)
        masked = any(c in MASK_CHARS for c in chars)
        if masked:
            # Rule R8: masked numbers. Only last-four visible -> no hit.
            lead = re.match(r"\d*", chars).group(0)
            if MIN_LEN <= len(chars) <= MAX_LEN and len(lead) >= 6 and issuer(
                lead[:6] + "0" * (len(chars) - 6)
            ):
                emit(run[0], run[-1], "low", "masked, bin visible")
            continue
        if len(chars) <= MAX_LEN:
            res = classify(chars, standard_grouping([g.chars for g in run]), card_ctx, neg_ctx)
            if res and res[0] == "high":
                emit(run[0], run[-1], *res)
                continue
        # Rule R5: group-aligned windows inside the run, only HIGH accepted.
        k = 0
        found_window = False
        while k < len(run):
            best = None
            total = 0
            m = k
            while m < len(run) and total + len(run[m].chars) <= MAX_LEN:
                STEPS += 1
                total += len(run[m].chars)
                if total >= MIN_LEN:
                    digits = "".join(g.chars for g in run[k:m + 1])
                    if luhn_ok(digits) and issuer(digits) and len(set(digits)) > 1:
                        best = m
                m += 1
            if best is not None:
                emit(run[k], run[best], "high", "window luhn+iin")
                found_window = True
                k = best + 1
            else:
                k += 1
        if found_window or len(chars) > MAX_LEN:
            continue
        res = classify(chars, standard_grouping([g.chars for g in run]), card_ctx, neg_ctx)
        if res:
            emit(run[0], run[-1], *res)
    return hits


def load_vectors(path: Path) -> list[dict]:
    vectors = []
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        obj = json.loads(line)
        for key in ("id", "expect", "tags", "note"):
            if key not in obj:
                raise ValueError(f"line {no}: missing field {key!r}")
        if ("text" in obj) == ("text_parts" in obj):
            raise ValueError(f"line {no}: exactly one of text / text_parts required")
        vectors.append(obj)
    return vectors


def check_vectors(vectors: list[dict]) -> int:
    failures = 0
    seen: set[str] = set()
    for v in vectors:
        vid = v["id"]
        if vid in seen:
            print(f"FAIL {vid}: duplicate id")
            failures += 1
        seen.add(vid)
        text = v["text"] if "text" in v else "".join(v["text_parts"])
        expected = sorted((e["type"], e["start"], e["end"]) for e in v["expect"])
        for typ, s, e in expected:
            if not (0 <= s < e <= len(text)):
                print(f"FAIL {vid}: offsets out of range {s}..{e}")
                failures += 1
        hits = detect(text)
        got = sorted((ENTITY, h.start, h.end) for h in hits)
        stage_tags = [t[5:] for t in v["tags"] if t.startswith("conf:")]
        problems = []
        if got != expected:
            problems.append(f"expected {expected}, got {got}")
        if stage_tags and any(h.stage != stage_tags[0] for h in hits):
            problems.append(f"stage {stage_tags[0]} expected, got {[h.stage for h in hits]}")
        if hits and not stage_tags:
            problems.append("positive vector without conf: tag")
        if problems:
            failures += 1
            print(f"FAIL {vid}: " + "; ".join(problems))
        else:
            spans = ",".join(f"{h.start}-{h.end}:{h.stage}" for h in hits) or "none"
            print(f"ok   {vid}  [{spans}]")
    return failures


def check_linearity() -> int:
    """Work counter must grow linearly; long inputs must finish quickly."""
    global STEPS
    failures = 0
    samples = {
        "digits": "7",
        "groups": "1234 ",
        "mixed": "8 ",
        "masked": "xx-",
    }
    for name, unit in samples.items():
        ratios = []
        for size in (20_000, 80_000):
            text = unit * (size // len(unit))
            STEPS = 0
            t0 = time.perf_counter()
            hits = detect(text)
            dt = time.perf_counter() - t0
            ratios.append(STEPS / len(text))
            if hits:
                print(f"FAIL linearity/{name}: unexpected hits {len(hits)}")
                failures += 1
            print(f"lin  {name:7s} n={len(text):6d} steps={STEPS:7d} "
                  f"steps/char={STEPS / len(text):.2f} time={dt * 1000:.1f} ms")
        if ratios[1] > ratios[0] * 1.1 or ratios[1] > 30:
            print(f"FAIL linearity/{name}: steps per char not constant {ratios}")
            failures += 1
    return failures


def main() -> int:
    default = (Path(__file__).resolve().parents[4]
               / "tests/fixtures/recognizers/finance/payment-card.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    vectors = load_vectors(path)
    failures = check_vectors(vectors)
    failures += check_linearity()
    print(f"{len(vectors)} vectors, {failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
