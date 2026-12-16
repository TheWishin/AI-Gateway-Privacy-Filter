"""Recognizers with check digits: IBAN (MOD-97), AHV13 (EAN-13) and payment cards (Luhn).

All patterns use bounded or possessive quantifiers only, so matching stays linear.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

from gw_privacy.rules._common import Candidate, ean13_valid, luhn_valid, mod97
from gw_privacy.types import Certainty, EntityType

RECOGNIZER_IBAN: Final = "rule.iban"
RECOGNIZER_AHV: Final = "rule.ch_ahv"
RECOGNIZER_CARD: Final = "rule.payment_card"

# --------------------------------------------------------------------------------------
# IBAN
# --------------------------------------------------------------------------------------

#: IBAN length per country (ISO 13616 registry).
IBAN_LENGTH: Final[dict[str, int]] = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16, "BG": 22,
    "BH": 22, "BI": 27, "BR": 29, "BY": 28, "CH": 21, "CR": 22, "CY": 28, "CZ": 24,
    "DE": 22, "DJ": 27, "DK": 18, "DO": 28, "EE": 20, "EG": 29, "ES": 24, "FI": 18,
    "FK": 18, "FO": 18, "FR": 27, "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27,
    "GT": 28, "HR": 21, "HU": 28, "IE": 22, "IL": 23, "IQ": 23, "IS": 26, "IT": 27,
    "JO": 30, "KW": 30, "KZ": 20, "LB": 28, "LC": 32, "LI": 21, "LT": 20, "LU": 20,
    "LV": 21, "LY": 25, "MC": 27, "MD": 24, "ME": 22, "MK": 19, "MN": 20, "MR": 27,
    "MT": 31, "MU": 30, "NI": 28, "NL": 18, "NO": 15, "OM": 23, "PK": 24, "PL": 28,
    "PS": 29, "PT": 25, "QA": 29, "RO": 24, "RS": 22, "RU": 33, "SA": 24, "SC": 31,
    "SD": 18, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "SO": 23, "ST": 25, "SV": 28,
    "TL": 23, "TN": 24, "TR": 26, "UA": 29, "VA": 22, "VG": 24, "XK": 20, "YE": 30,
}  # fmt: skip

_IBAN_MIN: Final = 15
_IBAN_MAX: Final = 34
#: A length off by at most this much is still reported (heuristic, ST-RULE-11).
_IBAN_LENGTH_TOLERANCE: Final = 2

_ASCII_UPPER: Final = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_SEP: Final = r"(?:\r\n|[ \t\n.\-/])"
_IBAN_START: Final = re.compile(r"(?=[A-Z]{2}" + _SEP + r"?[0-9]{2})")
_IBAN_EXTENT: Final = re.compile(r"[A-Z]{2}" + _SEP + r"?[0-9]{2}(?:" + _SEP + r"?[A-Z0-9]){0,40}+")
_IBAN_CONTEXT: Final = re.compile(
    r"iban|konto|account|compte|conto|bankverbindung|rib\b", re.IGNORECASE
)
_GROUP_RUN: Final = re.compile(r"[A-Z0-9]+")


def find_ibans(view: str) -> list[Candidate]:
    """IBAN candidates. Valid MOD-97 -> CONFIRMED; wrong check digits or length -> HEURISTIC."""
    upper = view.translate(_ASCII_UPPER)
    found: list[Candidate] = []
    covered = 0
    for start_match in _IBAN_START.finditer(upper):
        start = start_match.start()
        if start < covered:
            continue
        extent = _IBAN_EXTENT.match(upper, start)
        if extent is None:  # pragma: no cover - the start pattern guarantees a match
            continue
        result = _evaluate_iban(view, upper, start, extent.end())
        if result is None:
            continue
        end, certainty = result
        glued = start > 0 and upper[start - 1].isascii() and upper[start - 1].isalnum()
        if glued and certainty is not Certainty.CONFIRMED:
            continue
        found.append(Candidate(start, end, EntityType.IBAN, certainty, RECOGNIZER_IBAN))
        covered = end
    return found


def _iban_groups(upper: str, start: int, end: int) -> list[list[int]]:
    """View positions of the alphanumeric characters, grouped by separators.

    The country code and check digits always form the first group, also if written with a
    separator in between (``CH 56``).
    """
    groups: list[list[int]] = []
    for run in _GROUP_RUN.finditer(upper, start, end):
        positions = list(range(run.start(), run.end()))
        if len(groups) == 1 and len(groups[0]) < 4:
            groups[0].extend(positions)
        else:
            groups.append(positions)
    return groups


def _iban_like(view: str, group: list[int], country_lower: bool) -> bool:
    """A group belongs to the IBAN if it has a digit or is a short letter group in the
    same case as the country code (bank codes such as ``ABNA``)."""
    chars = view[group[0] : group[-1] + 1]  # groups after the first are contiguous [A-Za-z0-9]
    if not chars.isalpha():
        return True
    if len(chars) > 4:
        return False
    return chars.islower() if country_lower else chars.isupper()


def _evaluate_iban(view: str, upper: str, start: int, end: int) -> tuple[int, Certainty] | None:
    """End offset and certainty of the IBAN starting at ``start``, or ``None``."""
    country_lower = view[start].islower() or view[start + 1].islower()
    groups = _iban_groups(upper, start, end)
    kept = [groups[0]]
    for group in groups[1:]:
        if not _iban_like(view, group, country_lower):
            break
        kept.append(group)
    positions = [position for group in kept for position in group]
    compact = "".join(map(upper.__getitem__, positions))
    context = _IBAN_CONTEXT.search(view, max(0, start - 24), start) is not None
    expected = IBAN_LENGTH.get(compact[:2])
    if expected is None:
        # Unknown country: only a valid checksum or an explicit keyword makes it an IBAN.
        plausible = _IBAN_MIN <= len(compact) <= _IBAN_MAX
        if plausible and (context or mod97(compact) == 1):
            return positions[-1] + 1, Certainty.HEURISTIC
        return None
    result = _known_country_length(upper, kept, compact, expected)
    if result is None:
        return None
    length, certainty = result
    # Lower-case letters plus digits are common in identifiers: heuristic hits need context.
    if certainty is Certainty.HEURISTIC and country_lower and not context:
        return None
    return positions[length - 1] + 1, certainty


def _known_country_length(
    upper: str, kept: list[list[int]], compact: str, expected: int
) -> tuple[int, Certainty] | None:
    """Exact length at a group boundary (MOD-97 decides), else a near miss (heuristic)."""
    counts: list[int] = []
    total = 0
    for group in kept:
        total += len(group)
        counts.append(total)
    for index, count in enumerate(counts):
        if count != expected:
            continue
        following = kept[index + 1] if index + 1 < len(kept) else None
        irregular_tail = (
            index > 0
            and len(kept[index]) < 4
            and following is not None
            and all(upper[position].isdigit() for position in following)
        )
        if irregular_tail:
            break
        valid = mod97(compact[:expected]) == 1
        return expected, Certainty.CONFIRMED if valid else Certainty.HEURISTIC
    # Near misses allow letters only in the bank code group (IT CIN, NL/GB bank codes); letters
    # further on make it a word sequence such as a repeated "FR76 0000".
    near = [
        count
        for count in counts
        if abs(count - expected) <= _IBAN_LENGTH_TOLERANCE
        and count >= _IBAN_MIN
        and compact[8:count].isdigit()
    ]
    return (near[-1], Certainty.HEURISTIC) if near else None


# --------------------------------------------------------------------------------------
# AHV13 (Swiss social security number)
# --------------------------------------------------------------------------------------

#: One consistent separator. A following digit group with the same separator makes it a
#: longer digit chain, unless that group starts the next AHV number.
_AHV: Final = re.compile(
    r"(?<![0-9])756(?P<sep>[ .\-/_'\t]?)[0-9]{4}(?P=sep)[0-9]{4}(?P=sep)[0-9]{2}"
    r"(?![0-9])(?!(?P=sep)(?!756)[0-9])"
)


#: Any separator run of up to three characters, also line breaks (valid check digit only).
_AHV_GAP: Final = "(?:[ .\\-/_'\\t\\r\\n\N{RIGHT SINGLE QUOTATION MARK}]{1,3}+)?+"
_AHV_LOOSE: Final = re.compile(
    "(?<![0-9])(?<![0-9][ .\\-/_'\\t])7"
    + _AHV_GAP
    + "5"
    + _AHV_GAP
    + "6"
    + ("(?:" + _AHV_GAP + "[0-9])") * 10
    + "(?![0-9])(?!"
    + _AHV_GAP.removesuffix("?+")
    + "[0-9])"
)


def find_ahv(view: str) -> list[Candidate]:
    """AHV13: 756 + 10 digits, plain or with one consistent separator; EAN-13 check digit.

    Other separator runs (mixed, up to three characters, line breaks) count only with a valid
    check digit.
    """
    found: list[Candidate] = []
    for match in _AHV.finditer(view):
        digits = "".join(char for char in match.group() if char.isdigit())
        if ean13_valid(digits):
            certainty = Certainty.CONFIRMED
        else:
            start = match.start()
            if start > 0 and view[start - 1].isalpha():
                continue
            certainty = Certainty.HEURISTIC
        found.append(
            Candidate(match.start(), match.end(), EntityType.CH_AHV, certainty, RECOGNIZER_AHV)
        )
    # View positions of the strict matches: a loose match that overlaps one is skipped. One
    # lookup per match instead of a scan over all strict matches (linear, dos-limits-01).
    covered = bytearray(len(view))
    for item in found:
        covered[item.start : item.end] = b"\x01" * (item.end - item.start)
    for match in _AHV_LOOSE.finditer(view):
        start, end = match.span()
        if covered.find(1, start, end) != -1:
            continue
        digits = "".join(char for char in match.group() if char.isdigit())
        if ean13_valid(digits):
            found.append(
                Candidate(start, end, EntityType.CH_AHV, Certainty.CONFIRMED, RECOGNIZER_AHV)
            )
    return found


# --------------------------------------------------------------------------------------
# Payment cards
# --------------------------------------------------------------------------------------

#: Maximal runs of digit groups joined by single spaces or hyphens (unambiguous, linear).
_DIGIT_RUN: Final = re.compile(r"[0-9]++(?:[ \-][0-9]++)*+")
_CARD_MIN: Final = 13
_CARD_MAX: Final = 19

#: Known issuer ranges (prefix ranges, inclusive) with their card lengths.
_IIN_RANGES: Final[tuple[tuple[int, int, frozenset[int]], ...]] = (
    (4, 4, frozenset({13, 16, 19})),  # Visa
    (51, 55, frozenset({16})),  # Mastercard
    (2221, 2720, frozenset({16})),  # Mastercard 2-series
    (34, 34, frozenset({15})),  # American Express
    (37, 37, frozenset({15})),
    (300, 305, frozenset({14, 16, 17, 18, 19})),  # Diners Club
    (36, 36, frozenset({14, 16, 17, 18, 19})),
    (38, 39, frozenset({14, 16, 17, 18, 19})),
    (6011, 6011, frozenset({16, 17, 18, 19})),  # Discover
    (644, 649, frozenset({16, 17, 18, 19})),
    (65, 65, frozenset({16, 17, 18, 19})),
    (3528, 3589, frozenset({16, 17, 18, 19})),  # JCB
    (62, 62, frozenset({16, 17, 18, 19})),  # UnionPay
    (2200, 2204, frozenset({16, 17, 18, 19})),  # Mir
    (50, 50, frozenset(range(13, 20))),  # Maestro
    (56, 58, frozenset(range(13, 20))),
    (67, 67, frozenset(range(13, 20))),
)


#: Issuer prefixes have at most this many digits.
_IIN_DIGITS: Final = 4


def _card_length_tables() -> tuple[tuple[frozenset[int], ...], ...]:
    """``tables[n][value]``: card lengths of the issuer ranges that an ``n``-digit head with the
    integer ``value`` belongs to (n = 0 to 4). The privacy core keeps no cache keyed by request
    text (INV-13, threat model LP-20): this static table replaces one."""
    shared: dict[frozenset[int], frozenset[int]] = {}
    tables: list[tuple[frozenset[int], ...]] = []
    for size in range(_IIN_DIGITS + 1):
        lengths: list[set[int]] = [set() for _ in range(10**size)]
        for low, high, allowed in _IIN_RANGES:
            width = len(str(low))
            if width > size:
                continue
            scale = 10 ** (size - width)
            for value in range(low * scale, (high + 1) * scale):
                lengths[value] |= allowed
        tables.append(
            tuple(shared.setdefault(frozenset(item), frozenset(item)) for item in lengths)
        )
    return tuple(tables)


_CARD_LENGTHS: Final = _card_length_tables()


def card_lengths(digits: str) -> frozenset[int]:
    """Card lengths of the issuer ranges that the leading ``digits`` (ASCII) belong to."""
    head = digits[:_IIN_DIGITS]
    return _CARD_LENGTHS[len(head)][int(head) if head else 0]


def _known_iin(digits: str) -> bool:
    return len(digits) in card_lengths(digits)


def _card_shaped(sizes: list[int]) -> bool:
    """Compact, 4-digit groups (last one may be shorter) or the 4-6-5 / 4-6-4 layout."""
    if len(sizes) == 1:
        return True
    if all(size == 4 for size in sizes[:-1]) and 1 <= sizes[-1] <= 4:
        return True
    return sizes in ([4, 6, 5], [4, 6, 4])


def find_payment_cards(view: str) -> list[Candidate]:
    """13 to 19 digits, optional single spaces or hyphens. Luhn valid -> CONFIRMED; Luhn
    invalid but card-shaped with a known issuer range and length -> HEURISTIC."""
    found: list[Candidate] = []
    for run in _DIGIT_RUN.finditer(view):
        if sum(char.isdigit() for char in run.group()) < _CARD_MIN:
            continue
        start, end = run.start(), run.end()
        glued = (start > 0 and view[start - 1].isalpha()) or (
            end < len(view) and view[end].isalpha()
        )
        for candidate in _cards_in_run(view, start, end):
            # Digits glued to letters are often identifiers: only a valid Luhn sum counts.
            if not glued or candidate.certainty is Certainty.CONFIRMED:
                found.append(candidate)
    return found


def _run_groups(view: str, start: int, end: int) -> list[tuple[int, int]]:
    groups: list[tuple[int, int]] = []
    group_start = start
    for position in range(start, end + 1):
        if position == end or not view[position].isdigit():
            groups.append((group_start, position))
            group_start = position + 1
    return groups


def _cards_in_run(view: str, start: int, end: int) -> Iterator[Candidate]:
    groups = _run_groups(view, start, end)
    index = 0
    while index < len(groups):
        window = _best_card_window(view, groups, index)
        if window is None:
            index += 1
            continue
        last, certainty = window
        yield Candidate(
            groups[index][0], groups[last][1], EntityType.PAYMENT_CARD, certainty, RECOGNIZER_CARD
        )
        index = last + 1


def _best_card_window(
    view: str, groups: list[tuple[int, int]], first: int
) -> tuple[int, Certainty] | None:
    """Longest Luhn-valid window of whole groups starting at ``first``; else a heuristic hit.

    All groups of a window except the last have 4 to 6 digits (or the window is one compact
    group), which keeps lists of short numbers out.
    """
    sizes: list[int] = []
    digits = ""
    best: tuple[int, Certainty] | None = None
    heuristic: int | None = None
    for last in range(first, len(groups)):
        group_start, group_end = groups[last]
        size = group_end - group_start
        if sizes and not 4 <= sizes[-1] <= 6:
            break
        sizes.append(size)
        digits += view[group_start:group_end]
        if len(digits) > _CARD_MAX:
            break
        if len(digits) < _CARD_MIN:
            continue
        if luhn_valid(digits):
            best = (last, Certainty.CONFIRMED)
        elif heuristic is None and _card_shaped(sizes) and _known_iin(digits):
            heuristic = last
    if best is not None:
        return best
    if heuristic is not None:
        return heuristic, Certainty.HEURISTIC
    return None
