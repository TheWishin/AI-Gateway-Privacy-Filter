"""Shared building blocks of the rule scanner: candidates, match view and check digits."""

from __future__ import annotations

import unicodedata
from typing import Final, NamedTuple

from gw_privacy.types import Certainty, EntityType


class Candidate(NamedTuple):
    """A recognizer hit in analysis view coordinates (half-open). Holds no text."""

    start: int
    end: int
    entity: EntityType
    certainty: Certainty
    recognizer: str


#: Dash variants that act as separators like "-" (NFKC keeps them as they are).
_DASHES: Final = (
    "\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{FIGURE DASH}\N{EN DASH}\N{EM DASH}"
    "\N{HORIZONTAL BAR}\N{MINUS SIGN}\N{SMALL EM DASH}\N{SMALL HYPHEN-MINUS}"
    "\N{FULLWIDTH HYPHEN-MINUS}"
)

#: Cyrillic, Greek and small capital letters that look like Latin letters (evasion by
#: homoglyphs).
_CONFUSABLES: Final = {
    # Cyrillic upper case
    "\N{CYRILLIC CAPITAL LETTER A}": "A",
    "\N{CYRILLIC CAPITAL LETTER VE}": "B",
    "\N{CYRILLIC CAPITAL LETTER IE}": "E",
    "\N{CYRILLIC CAPITAL LETTER KA}": "K",
    "\N{CYRILLIC CAPITAL LETTER EM}": "M",
    "\N{CYRILLIC CAPITAL LETTER EN}": "H",
    "\N{CYRILLIC CAPITAL LETTER O}": "O",
    "\N{CYRILLIC CAPITAL LETTER ER}": "P",
    "\N{CYRILLIC CAPITAL LETTER ES}": "C",
    "\N{CYRILLIC CAPITAL LETTER TE}": "T",
    "\N{CYRILLIC CAPITAL LETTER HA}": "X",
    "\N{CYRILLIC CAPITAL LETTER U}": "Y",
    "\N{CYRILLIC CAPITAL LETTER DZE}": "S",
    "\N{CYRILLIC CAPITAL LETTER BYELORUSSIAN-UKRAINIAN I}": "I",
    "\N{CYRILLIC CAPITAL LETTER JE}": "J",
    "\N{CYRILLIC CAPITAL LETTER STRAIGHT U}": "Y",
    "\N{CYRILLIC LETTER PALOCHKA}": "I",
    # Cyrillic lower case
    "\N{CYRILLIC SMALL LETTER A}": "a",
    "\N{CYRILLIC SMALL LETTER IE}": "e",
    "\N{CYRILLIC SMALL LETTER O}": "o",
    "\N{CYRILLIC SMALL LETTER ER}": "p",
    "\N{CYRILLIC SMALL LETTER ES}": "c",
    "\N{CYRILLIC SMALL LETTER U}": "y",
    "\N{CYRILLIC SMALL LETTER HA}": "x",
    "\N{CYRILLIC SMALL LETTER DZE}": "s",
    "\N{CYRILLIC SMALL LETTER BYELORUSSIAN-UKRAINIAN I}": "i",
    "\N{CYRILLIC SMALL LETTER JE}": "j",
    "\N{CYRILLIC SMALL LETTER SHHA}": "h",
    "\N{CYRILLIC SMALL LETTER QA}": "q",
    "\N{CYRILLIC SMALL LETTER WE}": "w",
    "\N{CYRILLIC SMALL LETTER PALOCHKA}": "l",
    # Greek upper case
    "\N{GREEK CAPITAL LETTER ALPHA}": "A",
    "\N{GREEK CAPITAL LETTER BETA}": "B",
    "\N{GREEK CAPITAL LETTER EPSILON}": "E",
    "\N{GREEK CAPITAL LETTER ZETA}": "Z",
    "\N{GREEK CAPITAL LETTER ETA}": "H",
    "\N{GREEK CAPITAL LETTER IOTA}": "I",
    "\N{GREEK CAPITAL LETTER KAPPA}": "K",
    "\N{GREEK CAPITAL LETTER MU}": "M",
    "\N{GREEK CAPITAL LETTER NU}": "N",
    "\N{GREEK CAPITAL LETTER OMICRON}": "O",
    "\N{GREEK CAPITAL LETTER RHO}": "P",
    "\N{GREEK CAPITAL LETTER TAU}": "T",
    "\N{GREEK CAPITAL LETTER UPSILON}": "Y",
    "\N{GREEK CAPITAL LETTER CHI}": "X",
    # Greek lower case
    "\N{GREEK SMALL LETTER OMICRON}": "o",
    "\N{GREEK SMALL LETTER IOTA}": "i",
    "\N{GREEK SMALL LETTER KAPPA}": "k",
    "\N{GREEK SMALL LETTER NU}": "v",
    # Latin small capitals look like capitals; NFKC keeps them (Unicode has no small capital X)
    "\N{LATIN LETTER SMALL CAPITAL A}": "A",
    "\N{LATIN LETTER SMALL CAPITAL B}": "B",
    "\N{LATIN LETTER SMALL CAPITAL C}": "C",
    "\N{LATIN LETTER SMALL CAPITAL D}": "D",
    "\N{LATIN LETTER SMALL CAPITAL E}": "E",
    "\N{LATIN LETTER SMALL CAPITAL F}": "F",
    "\N{LATIN LETTER SMALL CAPITAL G}": "G",
    "\N{LATIN LETTER SMALL CAPITAL H}": "H",
    "\N{LATIN LETTER SMALL CAPITAL I}": "I",
    "\N{LATIN LETTER SMALL CAPITAL J}": "J",
    "\N{LATIN LETTER SMALL CAPITAL K}": "K",
    "\N{LATIN LETTER SMALL CAPITAL L}": "L",
    "\N{LATIN LETTER SMALL CAPITAL M}": "M",
    "\N{LATIN LETTER SMALL CAPITAL N}": "N",
    "\N{LATIN LETTER SMALL CAPITAL O}": "O",
    "\N{LATIN LETTER SMALL CAPITAL P}": "P",
    "\N{LATIN LETTER SMALL CAPITAL Q}": "Q",
    "\N{LATIN LETTER SMALL CAPITAL R}": "R",
    "\N{LATIN LETTER SMALL CAPITAL S}": "S",
    "\N{LATIN LETTER SMALL CAPITAL T}": "T",
    "\N{LATIN LETTER SMALL CAPITAL U}": "U",
    "\N{LATIN LETTER SMALL CAPITAL V}": "V",
    "\N{LATIN LETTER SMALL CAPITAL W}": "W",
    "\N{LATIN LETTER SMALL CAPITAL Y}": "Y",
    "\N{LATIN LETTER SMALL CAPITAL Z}": "Z",
    "\N{LATIN CAPITAL LETTER SMALL CAPITAL I}": "I",
}


def _build_match_table() -> dict[int, str]:
    table: dict[int, str] = dict.fromkeys(map(ord, _DASHES), "-")
    table.update({ord(key): value for key, value in _CONFUSABLES.items()})
    # Ogham space mark is the only space separator that NFKC does not map to U+0020.
    table[0x1680] = " "
    # Decimal digits of other scripts and digit look-alikes such as dingbat digits (NFKC
    # keeps them, rules K5 and K6); all lie below U+1FC00.
    for code_point in range(0x80, 0x1FC00):
        char = chr(code_point)
        digit = unicodedata.decimal(char, None)
        if digit is None:
            digit = unicodedata.digit(char, None)
        if digit is not None:
            table[code_point] = str(digit)
    return table


_MATCH_TABLE: Final = _build_match_table()


def match_view(analysis: str) -> str:
    """Length-preserving view for matching: ASCII digits, ``-`` for dashes, Latin homoglyphs.

    Every character maps to exactly one character, so offsets stay those of ``analysis``.
    """
    if analysis.isascii():
        return analysis
    return analysis.translate(_MATCH_TABLE)


def mod97(compact: str) -> int:
    """ISO 7064 MOD 97-10 remainder of an IBAN (upper-case ASCII alphanumerics)."""
    rearranged = compact[4:] + compact[:4]
    digits = "".join(str(int(char, 36)) for char in rearranged)
    return int(digits) % 97


def luhn_valid(digits: str) -> bool:
    """Luhn check over ASCII digits."""
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = ord(char) - 48
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def ean13_valid(digits: str) -> bool:
    """EAN-13 check digit over 13 ASCII digits (weights 1, 3 from the left)."""
    if len(digits) != 13:
        return False
    weights = (1, 3) * 6
    total = sum((ord(char) - 48) * weight for char, weight in zip(digits, weights, strict=False))
    return (10 - total % 10) % 10 == ord(digits[12]) - 48


def is_word_char(char: str) -> bool:
    """Letter or digit (Unicode), the word boundary notion of the recognizers."""
    return char.isalnum()
