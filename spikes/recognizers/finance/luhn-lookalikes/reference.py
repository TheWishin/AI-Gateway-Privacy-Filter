#!/usr/bin/env python3
"""Reference checker for the Luhn look-alike rules (IMEI, ICCID, random Luhn hits).

Concept-phase spike: throwaway validation code, not product code.
Standard library only.

Usage:
    python3 reference.py [path/to/luhn-lookalikes.jsonl]

The checker
  1. runs a compact card detector (same issuer table, grouping rule and
     context idea as spikes/recognizers/finance/payment-card/reference.py)
     extended by the downgrade rules L1..L9 of
     docs/design/recognizers/finance/luhn-lookalikes.md,
  2. compares detected spans (types CARD and DEVICE_ID, half-open Unicode code
     point offsets into the ORIGINAL text) and confidence stages ("conf:" tag)
     with the expectations of every vector,
  3. computes the random hit rate for 13..19 digit strings exactly and by a
     deterministic sample (fixed seed),
  4. checks linear running time on long inputs (work counter).
Exit code 0 on success, 1 on any mismatch.
"""

from __future__ import annotations

import json
import random
import re
import sys
import time
import unicodedata
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

MIN_LEN = 13
MAX_CARD_LEN = 19
MAX_ICCID_LEN = 20
MAX_SEP = 3
CTX_BEFORE = 48
CTX_AFTER = 32
SEED = 20261214
SAMPLE_PER_LEN = 20_000

SEPARATORS = frozenset(" \t\n\r-.‐‑‒–—−")

_R = range
# Issuer ranges, copied from the payment-card spike (brand, low, high, lengths).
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
    "kreditkarte", "debitkarte", "karte", "kartennummer", "kartennr",
    "gültig bis", "ablaufdatum", "prüfnummer",
    "carte bancaire", "carte de crédit", "carte", "numéro de carte",
    "date d'expiration", "cryptogramme",
    "carta di credito", "carta", "numero della carta", "scadenza", "bancomat",
    "credit card", "debit card", "card", "card number", "card no", "expiry",
    "visa", "mastercard", "amex", "american express", "maestro", "diners",
    "discover", "jcb", "unionpay", "pan", "cvc", "cvv",
)
# Negative context of the payment-card draft WITHOUT "imei" (see rule L8).
NEGATIVE_CONTEXT = (
    "bestellnummer", "bestell-nr", "auftragsnummer", "sendungsnummer",
    "rechnungsnummer", "referenz", "seriennummer", "zeitstempel",
    "numéro de commande", "numéro de suivi", "référence", "horodatage",
    "numero d'ordine", "numero di spedizione", "riferimento",
    "order number", "tracking", "reference", "invoice", "serial", "timestamp",
)
IMEI_CONTEXT = (
    "imei", "imei-nummer", "imei-nr", "imei number", "imei no",
    "numéro imei", "code imei", "codice imei", "numero imei",
)
ICCID_CONTEXT = (
    "iccid", "sim-karte", "simkarte", "sim karte", "sim-kartennummer",
    "sim-nummer", "carte sim", "numéro de carte sim", "carta sim", "scheda sim",
    "sim card", "sim-card", "sim number", "sim",
)


def _word_regex(words: tuple[str, ...]) -> re.Pattern[str]:
    # Alternation of literals with word boundaries; used on bounded windows only.
    alt = "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))
    return re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)")


CARD_RE = _word_regex(CARD_CONTEXT)
NEG_RE = _word_regex(NEGATIVE_CONTEXT)
IMEI_RE = _word_regex(IMEI_CONTEXT)
ICCID_RE = _word_regex(ICCID_CONTEXT)

STEPS = 0


class Group(NamedTuple):
    start: int
    end: int
    digits: str


class Hit(NamedTuple):
    type: str
    start: int
    end: int
    stage: str
    rule: str


class Ctx(NamedTuple):
    card: bool
    neg: bool
    imei: bool
    iccid: bool


def build_view(text: str) -> tuple[str, list[int]]:
    """Analysis view: Cf removed, decimal digits to ASCII, NFKC, lower case."""
    chars: list[str] = []
    origin: list[int] = []
    for i, ch in enumerate(text):
        if unicodedata.category(ch) == "Cf":
            continue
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
        if len(digits) in lengths and low <= digits[: len(low)] <= high:
            return brand
    return None


def standard_grouping(sizes: list[int]) -> bool:
    if len(sizes) == 1:
        return True
    if sizes in ([4, 6, 5], [4, 6, 4]):
        return True
    return len(sizes) >= 4 and all(s == 4 for s in sizes[:-1]) and 1 <= sizes[-1] <= 4


def scan_groups(view: str) -> list[list[Group]]:
    """Single linear pass: digit groups separated by 1..MAX_SEP separators."""
    global STEPS
    runs: list[list[Group]] = []
    current: list[Group] = []
    gap = 0
    i, n = 0, len(view)
    while i < n:
        STEPS += 1
        c = view[i]
        if "0" <= c <= "9":
            j = i
            while j < n and "0" <= view[j] <= "9":
                STEPS += 1
                j += 1
            ok = (i == 0 or not view[i - 1].isalnum()) and (j == n or not view[j].isalnum())
            if ok and current and 1 <= gap <= MAX_SEP:
                current.append(Group(i, j, view[i:j]))
            else:
                if current:
                    runs.append(current)
                current = [Group(i, j, view[i:j])] if ok else []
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


def context(view: str, start: int, end: int) -> Ctx:
    window = view[max(0, start - CTX_BEFORE):start] + " " + view[end:end + CTX_AFTER]
    imei = bool(IMEI_RE.search(window))
    iccid = bool(ICCID_RE.search(window))
    # Rule L7: SIM phrases containing card words ("SIM-Karte", "carte SIM")
    # are blanked before the card context search.
    masked = ICCID_RE.sub(lambda m: " " * len(m.group(0)), window)
    return Ctx(bool(CARD_RE.search(masked)), bool(NEG_RE.search(window)), imei, iccid)


def decide(d: str, sizes: list[int], ctx: Ctx) -> tuple[str, str, str] | None:
    """Rules L1..L9 of the design document. Returns (type, stage, rule)."""
    n = len(d)
    if len(set(d)) == 1:
        return None
    valid = luhn_ok(d)
    brand = issuer(d) if n <= MAX_CARD_LEN else None
    if valid and brand:
        return ("CARD", "high", "L1")  # barrier: never released, never lowered
    iccid_shape = d.startswith("89") and n in (19, 20)
    if iccid_shape and not (ctx.card and not ctx.iccid):
        if valid:
            return ("DEVICE_ID", "high" if ctx.iccid else "medium", "L3")
        if ctx.iccid:
            return ("DEVICE_ID", "low", "L5")
    if n == 15 and ctx.imei and not ctx.card:
        return ("DEVICE_ID", "high", "L4") if valid else ("DEVICE_ID", "low", "L5")
    if n > MAX_CARD_LEN or not standard_grouping(sizes):
        return None
    if valid and ctx.card and (ctx.imei or ctx.iccid):
        return ("CARD", "low", "L6")  # conflicting context: confidence drops
    if valid and ctx.card:
        return ("CARD", "medium", "base")
    if valid and not ctx.neg:
        return ("CARD", "low", "L2")  # no context is never a release
    if not valid and issuer(d) and ctx.card:
        return ("CARD", "medium", "base")
    if not valid and ctx.card:
        return ("CARD", "low", "base")
    return None


def detect(text: str) -> list[Hit]:
    global STEPS
    view, origin = build_view(text)
    hits: list[Hit] = []

    def emit(a: Group, b: Group, typ: str, stage: str, rule: str) -> None:
        hits.append(Hit(typ, origin[a.start], origin[b.end - 1] + 1, stage, rule))

    for run in scan_groups(view):
        digits = "".join(g.digits for g in run)
        if len(digits) < MIN_LEN:
            continue
        ctx = context(view, run[0].start, run[-1].end)
        if len(digits) <= MAX_CARD_LEN and luhn_ok(digits) and issuer(digits) \
                and len(set(digits)) > 1:
            emit(run[0], run[-1], "CARD", "high", "L1")
            continue
        # Rule L9: group-aligned windows inside the run; only Luhn+IIN counts.
        found = False
        k = 0
        while k < len(run):
            best, total, m = None, 0, k
            while m < len(run) and total + len(run[m].digits) <= MAX_CARD_LEN:
                STEPS += 1
                total += len(run[m].digits)
                if total >= MIN_LEN and (k, m) != (0, len(run) - 1):
                    w = "".join(g.digits for g in run[k:m + 1])
                    if luhn_ok(w) and issuer(w) and len(set(w)) > 1:
                        best = m
                m += 1
            if best is not None:
                emit(run[k], run[best], "CARD", "high", "L9")
                found = True
                k = best + 1
            else:
                k += 1
        if found or len(digits) > MAX_ICCID_LEN:
            continue
        res = decide(digits, [len(g.digits) for g in run], ctx)
        if res:
            emit(run[0], run[-1], *res)
    return hits


def check_vectors(path: Path) -> tuple[int, int]:
    failures = 0
    count = 0
    seen: set[str] = set()
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        count += 1
        v = json.loads(line)
        for key in ("id", "expect", "tags", "note"):
            if key not in v:
                print(f"FAIL line {no}: missing field {key}")
                failures += 1
        vid = v.get("id", f"line{no}")
        if vid in seen:
            print(f"FAIL {vid}: duplicate id")
            failures += 1
        seen.add(vid)
        text = v["text"] if "text" in v else "".join(v["text_parts"])
        exp = sorted((e["type"], e["start"], e["end"]) for e in v["expect"])
        for typ, s, e in exp:
            if not 0 <= s < e <= len(text):
                print(f"FAIL {vid}: offsets out of range {s}..{e}")
                failures += 1
        hits = detect(text)
        got = sorted((h.type, h.start, h.end) for h in hits)
        stages = [t[5:] for t in v["tags"] if t.startswith("conf:")]
        rules = [t[5:] for t in v["tags"] if t.startswith("rule:")]
        problems = []
        if got != exp:
            problems.append(f"expected {exp}, got {got} {[h.rule for h in hits]}")
        if stages and any(h.stage != stages[0] for h in hits):
            problems.append(f"stage {stages[0]} expected, got {[h.stage for h in hits]}")
        if hits and not stages:
            problems.append("positive vector without conf: tag")
        if rules and hits and any(h.rule != rules[0] for h in hits):
            problems.append(f"rule {rules[0]} expected, got {[h.rule for h in hits]}")
        if problems:
            failures += 1
            print(f"FAIL {vid}: " + "; ".join(problems))
        else:
            spans = ",".join(f"{h.type}:{h.start}-{h.end}:{h.stage}:{h.rule}" for h in hits)
            print(f"ok   {vid}  [{spans or 'none'}]")
    return count, failures


def random_rate() -> None:
    """Exact and sampled share of random digit strings that pass Luhn / Luhn+IIN."""
    rng = random.Random(SEED)
    print(f"rate seed={SEED} sample={SAMPLE_PER_LEN} per length")
    print("rate len  luhn_exact  luhn_sample  iin_share_exact  luhn+iin_exact  luhn+iin_sample")
    for n in range(MIN_LEN, MAX_CARD_LEN + 1):
        share = Fraction(0)
        for _b, low, high, lengths in IIN_TABLE:
            if n in lengths:
                share += Fraction(int(high) - int(low) + 1, 10 ** len(low))
        luhn_hits = both = 0
        for _ in range(SAMPLE_PER_LEN):
            d = "".join(rng.choice("0123456789") for _ in range(n))
            if luhn_ok(d):
                luhn_hits += 1
                if issuer(d):
                    both += 1
        print(f"rate {n:3d}  {0.1:10.4f}  {luhn_hits / SAMPLE_PER_LEN:11.4f}  "
              f"{float(share):15.4f}  {float(share) / 10:14.5f}  {both / SAMPLE_PER_LEN:15.5f}")


def check_linearity() -> int:
    global STEPS
    failures = 0
    for name, unit in {"digits": "7", "groups": "1234 ", "imei-ctx": "imei 8 ",
                       "luhn-groups": "4242 "}.items():
        ratios = []
        for size in (20_000, 80_000):
            text = unit * (size // len(unit))
            STEPS = 0
            t0 = time.perf_counter()
            hits = detect(text)
            dt = time.perf_counter() - t0
            ratios.append(STEPS / len(text))
            print(f"lin  {name:11s} n={len(text):6d} steps={STEPS:7d} "
                  f"steps/char={STEPS / len(text):.2f} hits={len(hits)} time={dt * 1000:.1f} ms")
        if ratios[1] > ratios[0] * 1.1 or ratios[1] > 30:
            print(f"FAIL linearity/{name}: {ratios}")
            failures += 1
    return failures


def main() -> int:
    default = (Path(__file__).resolve().parents[4]
               / "tests/fixtures/recognizers/finance/luhn-lookalikes.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    count, failures = check_vectors(path)
    random_rate()
    failures += check_linearity()
    print(f"{count} vectors, {failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
