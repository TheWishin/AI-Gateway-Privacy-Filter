"""Separator-tolerant recognition of structured numbers.

Rules R1-R12 of ``docs/design/recognizers/evasion/trennzeichen-leerraum.md`` (port of the
reference checker in ``spikes/recognizers/evasion/trennzeichen-leerraum``): ASCII alphanumeric
tokens joined by separator runs of at most three characters form chains; token-aligned windows
are checked for AHV13, IBAN, payment card and Swiss phone numbers. Joining alone never makes a
hit: every type needs its structure and, where defined, its check digit. Windows without any
separator are compact values and stay with the type recognizers (and their context rules).

The work per token start is bounded by a fixed set of window lengths, so the scan is linear.
"""

from __future__ import annotations

import bisect
import itertools
import re
from dataclasses import dataclass, field
from typing import Final

from gw_privacy.rules._common import Candidate, ean13_valid, luhn_valid, mod97
from gw_privacy.rules._contact import RECOGNIZER_PHONE
from gw_privacy.rules._numbers import (
    IBAN_LENGTH,
    RECOGNIZER_AHV,
    RECOGNIZER_CARD,
    RECOGNIZER_IBAN,
    card_lengths,
)
from gw_privacy.types import Certainty, EntityType

_MAX_SEPARATOR_RUN: Final = 3
_MAX_SPAN: Final = 72
_AHV_LENGTH: Final = 13
_PHONE_NATIONAL: Final = 10
_PHONE_PLUS: Final = 11
_PHONE_DOUBLE_ZERO: Final = 13
_PREFIX: Final = 6

#: Separator set S in match-view form (dashes are already "-"; NFKC maps most spaces).
_SEPARATORS: Final = (
    "\t \xa0\N{OGHAM SPACE MARK}\N{NARROW NO-BREAK SPACE}\N{MEDIUM MATHEMATICAL SPACE}"
    "\N{IDEOGRAPHIC SPACE}.\xb7\N{ONE DOT LEADER}-/\N{FRACTION SLASH}\N{DIVISION SLASH}_'"
    "\N{RIGHT SINGLE QUOTATION MARK}"
)
_ITEM: Final = re.compile(
    "(?P<digits>[0-9]+)|(?P<letters>[A-Za-z]+)|(?P<plus>\\+)"
    "|(?P<separators>[" + re.escape(_SEPARATORS) + "\N{EN QUAD}-\N{HAIR SPACE}]+)"
)
_DIGIT: Final = re.compile("[0-9]")

#: Overlap priority of valid hits (strongest action first, rule R10).
_STRENGTH: Final = {
    EntityType.CH_AHV: 3,
    EntityType.IBAN: 2,
    EntityType.PAYMENT_CARD: 2,
    EntityType.PHONE: 1,
}
_RECOGNIZER: Final = {
    EntityType.CH_AHV: RECOGNIZER_AHV,
    EntityType.IBAN: RECOGNIZER_IBAN,
    EntityType.PAYMENT_CARD: RECOGNIZER_CARD,
    EntityType.PHONE: RECOGNIZER_PHONE,
}


@dataclass(frozen=True, slots=True)
class _Token:
    start: int
    end: int
    digits: bool


@dataclass(slots=True)
class _Chain:
    tokens: list[_Token] = field(default_factory=list)
    #: View index of a "+" bound to the first token (R3).
    plus: int | None = None


@dataclass(frozen=True, slots=True)
class _Hit:
    start: int
    end: int
    entity: EntityType
    certainty: Certainty


def _is_significant(char: str) -> bool:
    return char.isascii() and char.isalnum()


def _is_digit(char: str) -> bool:
    return char.isascii() and char.isdigit()


def _chains(view: str) -> list[_Chain]:
    """Chains of tokens (R1-R4). A boundary character, a long separator run or a plus ends a
    chain; a plus followed by at most three separators and a digit binds to the next token."""
    chains: list[_Chain] = []
    current = _Chain()
    pending_plus: int | None = None
    previous_end = 0
    size = len(view)
    for item in _ITEM.finditer(view):
        start, end = item.span()
        if start != previous_end:  # a boundary character lies in between
            if current.tokens:
                chains.append(current)
            current = _Chain()
            pending_plus = None
        previous_end = end
        kind = item.lastgroup
        if kind == "separators":
            following = view[end] if end < size else ""
            short = end - start <= _MAX_SEPARATOR_RUN
            if not (current.tokens and short and _is_significant(following)):
                if current.tokens:
                    chains.append(current)
                current = _Chain()
            if pending_plus is not None and not (short and _is_digit(following)):
                pending_plus = None
        elif kind == "plus":
            if current.tokens:
                chains.append(current)
            current = _Chain()
            # A plus right after a digit is arithmetic, not a phone prefix.
            pending_plus = None if start and _is_digit(view[start - 1]) else start
        else:
            digits = kind == "digits"
            if not current.tokens and pending_plus is not None and digits:
                current.plus = pending_plus
            pending_plus = None
            current.tokens.append(_Token(start, end, digits))
    if current.tokens:
        chains.append(current)
    return chains


def find_chain_candidates(view: str) -> list[Candidate]:
    """AHV13, IBAN, card and CH phone numbers written with unusual separators."""
    if _DIGIT.search(view) is None:
        return []
    hits: list[_Hit] = []
    for chain in _chains(view):
        if len(chain.tokens) > 1:
            hits.extend(_ChainWindows(view, chain).hits())
    return _resolve(hits, len(view))


class _ChainWindows:
    """Token-aligned windows of one chain (R5-R9)."""

    def __init__(self, view: str, chain: _Chain) -> None:
        self.view = view
        self.chain = chain
        self.tokens = chain.tokens
        self.cumulative = [0, *itertools.accumulate(t.end - t.start for t in chain.tokens)]
        self.letter_count = [0, *itertools.accumulate(not t.digits for t in chain.tokens)]

    def hits(self) -> list[_Hit]:
        found: list[_Hit] = []
        for index, token in enumerate(self.tokens):
            if token.digits:
                found.extend(self._digit_windows(index))
            else:
                hit = self._iban_window(index)
                if hit is not None:
                    found.append(hit)
        return found

    def _window_end(self, first: int, length: int) -> int | None:
        """Index of the last token of the window with ``length`` significant characters."""
        target = self.cumulative[first] + length
        position = bisect.bisect_left(self.cumulative, target, first + 1)
        if position < len(self.cumulative) and self.cumulative[position] == target:
            return position - 1
        return None

    def _window(self, first: int, length: int, start: int) -> tuple[int, int] | None:
        """(last token, end) of a window with ``length`` significant characters, a separator
        inside and a span within the limit."""
        last = self._window_end(first, length)
        if last is None:
            return None
        end = self.tokens[last].end
        if end - start > _MAX_SPAN or end - self.tokens[first].start == length:
            return None  # too long, or compact (no separator)
        return last, end

    def _value(self, first: int, last: int) -> str:
        return "".join(self.view[t.start : t.end] for t in self.tokens[first : last + 1])

    def _digits_at(self, index: int) -> bool:
        return 0 <= index < len(self.tokens) and self.tokens[index].digits

    def _digit_prefix(self, first: int) -> str:
        """The first six digits of the digit tokens from ``first`` on (no list copies: the
        work per token stays bounded)."""
        parts: list[str] = []
        count = 0
        index = first
        tokens = self.tokens
        while index < len(tokens) and count < _PREFIX and tokens[index].digits:
            token = tokens[index]
            take = min(token.end, token.start + _PREFIX - count)
            parts.append(self.view[token.start : take])
            count += take - token.start
            index += 1
        return "".join(parts)

    def _digit_windows(self, first: int) -> list[_Hit]:
        if self._digits_at(first - 1):
            return []  # part of a longer digit chain: left to the type recognizers
        token = self.tokens[first]
        plus = self.chain.plus if first == 0 else None
        start = plus if plus is not None else token.start
        prefix = self._digit_prefix(first)
        head = self.view[token.start : token.end]
        targets: list[tuple[int, EntityType]] = []
        if prefix.startswith("756"):
            targets.append((_AHV_LENGTH, EntityType.CH_AHV))
        if plus is not None:
            if head.startswith("41") and prefix[2:3] not in ("", "0"):
                targets.append((_PHONE_PLUS, EntityType.PHONE))
        elif prefix.startswith("0041") and head.startswith("00") and prefix[4:5] not in ("", "0"):
            targets.append((_PHONE_DOUBLE_ZERO, EntityType.PHONE))
        elif prefix[:1] == "0" and prefix[1:2] not in ("", "0") and len(head) >= 3:
            targets.append((_PHONE_NATIONAL, EntityType.PHONE))
        if plus is None:
            targets.extend((length, EntityType.PAYMENT_CARD) for length in card_lengths(prefix))
        found: list[_Hit] = []
        for length, entity in targets:
            window = self._window(first, length, start)
            if window is None:
                continue
            last, end = window
            if self.letter_count[last + 1] != self.letter_count[first]:
                continue  # letters inside: not a number
            if self._digits_at(last + 1):
                continue  # part of a longer digit chain: left to the type recognizers
            certainty = _digit_certainty(entity, self._value(first, last))
            if certainty is not None:
                found.append(_Hit(start, end, entity, certainty))
        return found

    def _iban_window(self, first: int) -> _Hit | None:
        tokens = self.tokens
        if tokens[first].end - tokens[first].start > 2:
            return None  # the country code cannot be followed by more letters
        head = "".join(self.view[t.start : t.end] for t in tokens[first : first + 4])[:4]
        shaped = len(head) == 4 and head[:2].isalpha() and head[2:].isdigit()
        expected = IBAN_LENGTH.get(head[:2].upper()) if shaped else None
        window = None if expected is None else self._window(first, expected, tokens[first].start)
        if window is None or self._digits_at(window[0] + 1):
            return None  # no exact length, or an irregular tail: left to the IBAN recognizer
        last, end = window
        if mod97(self._value(first, last).upper()) == 1:
            return _Hit(tokens[first].start, end, EntityType.IBAN, Certainty.CONFIRMED)
        if not head[:2].isupper():
            return None  # lower-case near miss: left to the IBAN recognizer (context rule)
        return _Hit(tokens[first].start, end, EntityType.IBAN, Certainty.HEURISTIC)


def _digit_certainty(entity: EntityType, value: str) -> Certainty | None:
    if entity is EntityType.CH_AHV:
        return Certainty.CONFIRMED if ean13_valid(value) else Certainty.HEURISTIC
    if entity is EntityType.PAYMENT_CARD:
        # 13 to 19 arbitrary digits are too common for a heuristic card hit (R9).
        return Certainty.CONFIRMED if luhn_valid(value) else None
    return Certainty.CONFIRMED  # phone structure checked by the window targets


def _resolve(hits: list[_Hit], size: int) -> list[Candidate]:
    """Valid hits first (strongest action, longest span, earliest start), then near misses;
    a hit that overlaps an accepted one is dropped (R10)."""
    valid = sorted(
        (hit for hit in hits if hit.certainty is Certainty.CONFIRMED),
        key=lambda hit: (-_STRENGTH[hit.entity], hit.start - hit.end, hit.start),
    )
    near = sorted(
        (hit for hit in hits if hit.certainty is not Certainty.CONFIRMED),
        key=lambda hit: (hit.start - hit.end, hit.start),
    )
    occupied = bytearray(size)
    accepted: list[Candidate] = []
    for hit in valid + near:
        if occupied.find(1, hit.start, hit.end) != -1:
            continue
        occupied[hit.start : hit.end] = b"\x01" * (hit.end - hit.start)
        accepted.append(
            Candidate(hit.start, hit.end, hit.entity, hit.certainty, _RECOGNIZER[hit.entity])
        )
    return accepted
