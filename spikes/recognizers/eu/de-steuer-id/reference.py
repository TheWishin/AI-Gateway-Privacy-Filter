#!/usr/bin/env python3
"""Reference checker: German tax identification number (Steuer-IdNr, IdNr).

Throwaway validation code for the concept phase. Not production code.
Standard library only. Implements the rules of
docs/design/recognizers/eu/de-steuer-id.md:

  * analysis view: per-code-point NFKC, Unicode decimal digits -> ASCII,
    invisible code points removed, offset map back to the original text
  * linear candidate scan (digit runs with 1-2 separator characters)
  * structure rules (11 digits, first digit not 0, digit frequency rule)
  * check digit ISO 7064 MOD 11,10 (hybrid system, as published by ELSTER)
  * context words DE/FR/IT/EN, competing context, exclusion phrases
  * decision table -> DE_TAX_ID / DE_TAX_ID_INVALID with confidence

It reads the JSONL vector file, checks every expectation including offsets,
runs self-tests and exits with 0 only if everything passes.

Usage:
    python3 reference.py [path/to/de-steuer-id.jsonl]
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

TYPE_VALID = "DE_TAX_ID"
TYPE_INVALID = "DE_TAX_ID_INVALID"

# Confidence values are starting assumptions (to be calibrated, see document).
CONF_VALID_CTX = 0.95
CONF_VALID_PLAIN = 0.80
CONF_VALID_COMPETING = 0.60
CONF_HEURISTIC = 0.50

CTX_BEFORE = 48  # code points of the analysis view before the candidate
CTX_AFTER = 40   # code points of the analysis view after the candidate

# Invisible code points removed from the analysis view: this explicit set
# plus every code point of Unicode category Cf (format characters such as
# LRM/RLM, bidi embeddings and isolates). The full table belongs to the
# evasion work package.
INVISIBLE = {0x00AD, 0x034F, 0x180E, 0x200B, 0x200C, 0x200D,
             0x2060, 0x2061, 0x2062, 0x2063, 0x2064, 0xFEFF}

# Separators allowed between digits (in the analysis view, after NFKC:
# NBSP, narrow NBSP and figure space become U+0020). Tab, minus sign U+2212
# and em dash U+2014 are accepted as well. "/" is NOT allowed:
# it is the separator of the Finanzamt tax number (Steuernummer).
SEP = " \t.\\-\u2010\u2011\u2012\u2013\u2014\u2212"
# Linear pattern: the two alternatives start with disjoint classes,
# no nested quantifier over overlapping classes -> no catastrophic
# backtracking. At most one iteration is given back on failure.
RUN_RE = re.compile(r"[0-9](?:[" + SEP + r"]{1,2}[0-9]|[0-9])*")
BLOCK_RE = re.compile(r"[0-9]+")

IDNR_CTX_RE = re.compile(
    r"steuer[\s\-]?(?:id\b|idnr\b|identifikations(?:nummer|nr)|ident\b)"
    r"|steuerlichen?\s+identifikationsnummer"
    r"|identifikationsnummer"
    r"|\bidnr\b|\bid-nr\b"
    r"|\btax\s*id\b|\btax\s+identification\s+(?:number|no)\b"
    r"|\btaxpayer\s+identification\b|\btin\b"
    r"|identification\s+fiscale|identifiant\s+fiscal|\bnif\b"
    r"|identificazione\s+fiscale|identificativo\s+fiscale"
    r"|codice\s+fiscale\s+tedesco"
)
# Phrases that contain IdNr-like words but name a different identifier.
EXCLUDE_RE = re.compile(
    r"\bust[\s\-.]*id(?:nr)?\b\.?"
    r"|\bumsatzsteuer[\s\-]*id\w*"
    r"|\bvat\s*(?:id|no|number|reg\w*)\b"
    r"|\btva\b|partita\s+iva"
    r"|wirtschafts[\s\-]*id\w*|\bw-idnr\b"
)
COMPETING_RE = re.compile(
    r"\btel\b|telefon|phone|\bfax\b|mobil|handy|natel|t[ée]l[ée]phone"
    r"|\bt[ée]l\b|telefono|cellulare"
    r"|bestell|auftrag|\border\b|rechnung|invoice|facture|fattura"
    r"|kunden|customer|\bclient\b|cliente|artikel|\barticle\b"
    r"|steuernummer|steuer-?nr|\bst\.?-?nr|\bstnr\b|aktenzeichen|konto"
)


# --------------------------------------------------------------------------
# Check digit and structure
# --------------------------------------------------------------------------
def check_digit(first10: str) -> int:
    """ISO 7064 MOD 11,10 check digit over the first ten digits."""
    product = 10
    for ch in first10:
        s = (int(ch) + product) % 10
        if s == 0:
            s = 10
        product = (2 * s) % 11
    cd = 11 - product
    return 0 if cd == 10 else cd


def frequency_ok(first10: str) -> bool:
    """Exactly one digit occurs twice or three times, all others at most
    once; a digit occurring three times must not form a run of three."""
    counts = sorted(Counter(first10).values(), reverse=True)
    top = counts[0]
    rest_ok = len(counts) < 2 or counts[1] == 1
    if top == 2 and rest_ok:
        return True
    if top == 3 and rest_ok:
        triple = next(d for d, c in Counter(first10).items() if c == 3)
        return triple * 3 not in first10
    return False


def classify_digits(digits: str) -> tuple[bool, str]:
    """Return (valid, reason) for an 11-digit string."""
    if len(digits) != 11:
        return False, "length"
    if digits[0] == "0":
        return False, "leading_zero"
    if not frequency_ok(digits[:10]):
        return False, "frequency"
    if check_digit(digits[:10]) != int(digits[10]):
        return False, "check_digit"
    return True, "ok"


# --------------------------------------------------------------------------
# Analysis view with offset map
# --------------------------------------------------------------------------
def analysis_view(text: str) -> tuple[str, list[int]]:
    out: list[str] = []
    omap: list[int] = []
    for i, ch in enumerate(text):
        cp = ord(ch)
        if cp in INVISIBLE or unicodedata.category(ch) == "Cf":
            continue
        if unicodedata.category(ch) == "Nd":
            out.append(str(unicodedata.digit(ch)))
            omap.append(i)
            continue
        for c in unicodedata.normalize("NFKC", ch):
            low = c.lower()
            out.append(low if len(low) == 1 else c)  # keep 1:1 mapping
            omap.append(i)
    return "".join(out), omap


def to_original(omap: list[int], vs: int, ve: int) -> tuple[int, int]:
    return omap[vs], omap[ve - 1] + 1


# --------------------------------------------------------------------------
# Context
# --------------------------------------------------------------------------
def mask_exclusions(view: str) -> str:
    """Blank out exclusion phrases on the whole view (same length, so the
    indices stay valid). Masking before windowing prevents a window edge
    from cutting e.g. "ust-idnr" into a bare "idnr"."""
    return EXCLUDE_RE.sub(lambda m: " " * len(m.group()), view)


def context_flags(ctx_view: str, vs: int, ve: int) -> tuple[bool, bool]:
    window = (ctx_view[max(0, vs - CTX_BEFORE):vs] + " | "
              + ctx_view[ve:ve + CTX_AFTER])
    return bool(IDNR_CTX_RE.search(window)), bool(COMPETING_RE.search(window))


def is_word_char(c: str) -> bool:
    return c.isalnum() or c == "_"


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------
def decide(valid: bool, idnr_ctx: bool, competing: bool):
    """Decision table (document section 7)."""
    if valid:
        if idnr_ctx:
            return TYPE_VALID, CONF_VALID_CTX
        if competing:
            return TYPE_VALID, CONF_VALID_COMPETING
        return TYPE_VALID, CONF_VALID_PLAIN
    if idnr_ctx:
        return TYPE_INVALID, CONF_HEURISTIC
    return None


def detect(text: str) -> list[dict]:
    view, omap = analysis_view(text)
    ctx_view = mask_exclusions(view)
    hits: list[dict] = []
    for m in RUN_RE.finditer(view):
        vs, ve = m.start(), m.end()
        left = view[vs - 1] if vs > 0 else ""
        right = view[ve] if ve < len(view) else ""
        idnr_ctx, competing = context_flags(ctx_view, vs, ve)
        glued = left == "+" or (left and is_word_char(left)) or (right and is_word_char(right))
        if glued and not idnr_ctx:
            continue  # phone with country code, or part of a word/code
        run = m.group()
        digits = re.sub("[^0-9]", "", run)
        run_hits: list[dict] = []
        if len(digits) == 11:
            valid, reason = classify_digits(digits)
            res = decide(valid, idnr_ctx, competing)
            if res:
                run_hits.append(_hit(res, reason, omap, vs, ve))
        else:
            # 11-digit candidates inside a longer run: only with IdNr context
            # (otherwise e.g. 0049 + number is a phone number). A single
            # contiguous block of 11 digits is judged like a run of its own;
            # consecutive groups that add up to 11 digits count only if valid.
            groups = list(BLOCK_RE.finditer(run)) if idnr_ctx else []
            for i, g in enumerate(groups):
                total = 0
                for j in range(i, len(groups)):
                    total += len(groups[j].group())
                    if total >= 11:
                        break
                if total != 11:
                    continue
                cand = "".join(x.group() for x in groups[i:j + 1])
                bs, be = vs + g.start(), vs + groups[j].end()
                valid, reason = classify_digits(cand)
                if i != j and not valid:
                    continue
                res = decide(valid, True, competing)
                if res:
                    run_hits.append(_hit(res, reason, omap, bs, be))
            if not run_hits and idnr_ctx and len(digits) in (10, 12):
                run_hits.append(_hit((TYPE_INVALID, CONF_HEURISTIC), "length",
                                     omap, vs, ve))
        hits.extend(run_hits)
    return hits


def _hit(res, reason, omap, vs, ve) -> dict:
    start, end = to_original(omap, vs, ve)
    return {"type": res[0], "start": start, "end": end,
            "confidence": res[1], "reason": reason}


# --------------------------------------------------------------------------
# Self-tests
# --------------------------------------------------------------------------
def self_tests() -> list[str]:
    errors: list[str] = []
    # Published example numbers (ELSTER, "Pruefung der Steuer- und
    # Steueridentifikationsnummer", table 2-1); used only to verify the
    # algorithm, never as fixtures.
    published = ["86095742719", "47036892816", "65929970489",
                 "57549285017", "25768131411"]
    for n in published:
        ok, reason = classify_digits(n)
        if not ok:
            errors.append(f"self-test: published example rejected ({reason})")
    if check_digit("0247629135") != 8:  # published test IdNr (leading 0)
        errors.append("self-test: check digit of published test IdNr")
    if classify_digits("02476291358")[1] != "leading_zero":
        errors.append("self-test: leading zero not rejected")
    # every single-digit substitution in positions 1-10 changes the result
    base = "5197042876"
    cd = check_digit(base)
    for i in range(10):
        for d in "0123456789":
            if d == base[i]:
                continue
            if check_digit(base[:i] + d + base[i + 1:]) == cd:
                errors.append(f"self-test: substitution undetected at {i}")
    # frequency rule edge cases
    cases = {"5197042876": True, "8763208485": True, "6592997048": True,
             "4777801235": False, "4411235678": False, "3816429057": False,
             "7172737480": False}
    for k, v in cases.items():
        if frequency_ok(k) != v:
            errors.append(f"self-test: frequency rule {k}")
    # linear run time on adversarial input (kept small to spare the CPU)
    for adv in ("1 " * 50000 + "x", "1 -" * 30000, "9" * 100000 + "a",
                "Steuer-ID " + "1 " * 50000):
        t0 = time.perf_counter()
        detect(adv)
        if time.perf_counter() - t0 > 2.0:
            errors.append("self-test: run time not linear")
    return errors


# --------------------------------------------------------------------------
# Vector check
# --------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    default = (Path(__file__).resolve().parents[4]
               / "tests/fixtures/recognizers/eu/de-steuer-id.jsonl")
    path = Path(argv[1]) if len(argv) > 1 else default
    errors = self_tests()
    total = 0
    seen: set[str] = set()
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            total += 1
            vec = json.loads(line)
            vid = vec["id"]
            if vid in seen:
                errors.append(f"{vid}: duplicate id")
            seen.add(vid)
            for key in ("id", "expect", "tags", "note"):
                if key not in vec:
                    errors.append(f"{vid}: missing field {key}")
            text = vec["text"] if "text" in vec else "".join(vec["text_parts"])
            exp = sorted((e["type"], e["start"], e["end"]) for e in vec["expect"])
            got_full = detect(text)
            got = sorted((h["type"], h["start"], h["end"]) for h in got_full)
            if exp != got:
                errors.append(f"{vid}: expected {exp}, got {got}")
                continue
            # independent re-check of the check digit inside valid spans
            for t, s, e in exp:
                if not (0 <= s < e <= len(text)):
                    errors.append(f"{vid}: span out of range")
                    continue
                digits = "".join(str(unicodedata.digit(c)) for c in text[s:e]
                                 if unicodedata.category(c) == "Nd")
                if t == TYPE_VALID:
                    if len(digits) != 11 or check_digit(digits[:10]) != int(digits[10]):
                        errors.append(f"{vid}: valid span fails check digit")
                    if not frequency_ok(digits[:10]) or digits[0] == "0":
                        errors.append(f"{vid}: valid span fails structure")
    for err in errors:
        print("FAIL", err)
    print(f"vectors: {total}, errors: {len(errors)}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
