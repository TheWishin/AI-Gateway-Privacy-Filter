"""Canary register of one run (docs/quality/suiten/kanarien-lecktests.md sections 3, 8 and 12).

Every value is generated per run from a cryptographically secure source. Secret-like values are
assembled at runtime from parts, so no key-like literal exists in the source. Values and nonces
never appear in ``repr``, the report or assertion messages; only ``canary_id`` does.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Final

TEXT_ALPHABET: Final = "abcdefghjkmnpqrstvwxyz23456789"
LETTERS: Final = "abcdefghjkmnpqrstvwxyz"
TEXT_NONCE_LENGTH: Final = 10
DIGIT_NONCE_LENGTH: Final = 9
#: Shortest searched pattern (section 4.1 rule 5); digit tails are cut to this length.
MIN_PATTERN_CHARS: Final = 10
#: Classes of section 3.2 plus the D1 split of K (rule 1) and the static values of the fakes.
CLASSES: Final = frozenset({"S", "N", "O", "O-S", "H", "K", "K-G", "K-P", "C"})
#: Determinism: a text nonce never holds three digits in a row, so no numeric recognizer of
#: the rule scanner (phone, IBAN, card) can ever match inside a neutral value.
_DIGIT_RUN: Final = re.compile(r"[0-9]{3}")
#: Option A of open point 2: the fixed fictional number of the recognizer fixtures
#: (tests/fixtures/recognizers/contact/phone-ch.jsonl). The per-run format ``+41 00 ...`` of
#: section 3.2 is no valid national number, and the rule scanner (D1-03) rightly ignores it;
#: rule 3 of 3.2 adapts the format, not the rule. Not unique per run (like the card numbers,
#: L-09), so a companion value with nonce stands in the same sentence.
FICTIONAL_PHONE: Final = "+41 79 000 00 00"
#: Normalised forms of FICTIONAL_PHONE that a normaliser may emit (the F7 form keeps the ``+``):
#: E.164 digits without ``+`` (also covers the ``0041`` prefix) and the national form.
FICTIONAL_PHONE_FORMS: Final = ("41790000000", "0790000000")


class RandomSource:
    """Cryptographically secure choices (section 3.1 rule 1); replaceable in unit tests."""

    def choice(self, alphabet: str) -> str:
        return secrets.choice(alphabet)


def text_nonce(source: RandomSource) -> str:
    while True:
        nonce = "".join(source.choice(TEXT_ALPHABET) for _ in range(TEXT_NONCE_LENGTH))
        if _DIGIT_RUN.search(nonce) is None:
            return nonce


def digit_nonce(source: RandomSource) -> str:
    return "".join(source.choice("0123456789") for _ in range(DIGIT_NONCE_LENGTH))


def letter_nonce(source: RandomSource) -> str:
    """Letters only: the name heuristic never takes a token with digits as a name."""
    return "".join(source.choice(LETTERS) for _ in range(TEXT_NONCE_LENGTH))


# --- Check digits (rule 2 of 3.2: verified against a second implementation in the tests) ------


def ean13_check_digit(twelve_digits: str) -> int:
    """EAN-13 check digit over 12 digits (AHV13: ``756`` plus nine digits)."""
    if len(twelve_digits) != 12 or not twelve_digits.isdigit():
        raise ValueError("twelve digits expected")
    total = sum(int(char) * (3 if index % 2 else 1) for index, char in enumerate(twelve_digits))
    return (10 - total % 10) % 10


def _iban_numeric(rearranged: str) -> int:
    return int("".join(str(int(char, 36)) for char in rearranged))


def iban_check_digits(country: str, bban: str) -> str:
    """ISO 13616 check digits (MOD-97-10)."""
    remainder = _iban_numeric(bban + country + "00") % 97
    return f"{98 - remainder:02d}"


def group4(value: str) -> str:
    return " ".join(value[index : index + 4] for index in range(0, len(value), 4))


def digit_tail(value: str) -> str:
    """The last MIN_PATTERN_CHARS digits of a numeric value: nonce plus check digit of an AHV,
    a zero plus the nonce of an IBAN. Finds a leak without the fixed prefix (``756.``, ``CHpp``),
    a BBAN or an account number with its leading zeros (F7, hardening beyond section 4.1)."""
    return "".join(char for char in value if char.isdigit())[-MIN_PATTERN_CHARS:]


# --- Formats of section 3.2 (adapted to the D1 recognizers where rule 3 requires it) ---------


def email_value(slot: str, nonce: str) -> str:
    return f"cnry.{slot}.{nonce}@example.test"


def ahv_value(digits: str) -> str:
    check = ean13_check_digit("756" + digits)
    return f"756.{digits[0:4]}.{digits[4:8]}.{digits[8]}{check}"


def iban_value(digits: str) -> str:
    bban = "00000" + "000" + digits
    return group4("CH" + iban_check_digits("CH", bban) + bban)


def person_value(slot_letter: str, letters: str) -> str:
    """Invented name ``Cnry<x> <Nonce>``; preceded by a salutation in the prompt (heuristic)."""
    return f"Cnry{slot_letter} {letters.capitalize()}"


def marker_value(slot: str, nonce: str) -> str:
    """Neutral, envelope, output and control values: ``cnry-<slot>-<nonce>``."""
    return f"cnry-{slot}-{nonce}"


def key_format_value(nonce: str) -> str:
    """Imitated key format (section 3.3, CLV-01): assembled from ``text_parts`` at runtime."""
    parts = ("sk", "-", "cnry", "-", "FAKE0", nonce, "0" * 24)
    return "".join(parts)


def provider_key_value(nonce: str) -> str:
    parts = ("sk", "-", "proj", "-cnry-", "FAKE0", nonce, "0" * 24)
    return "".join(parts)


def password_value(slot: str, nonce: str) -> str:
    """SECRET (password) format of 3.2 with the special characters for the encoded forms."""
    return "".join(("Cnry+", slot, "/", nonce, "=&"))


def pepper_value(nonce: str) -> str:
    return "".join(("test-only-pepper-", "cnry-", nonce, "0" * 16))


# --- Register --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Place:
    """Registered location (section 8 rule 2). ``locator`` is a regular expression that must
    match the whole finding locator. ``max_items`` bounds the number of distinct sink items
    (``K-G`` exactly once in the creation response). ``required``: liveness or control proof."""

    sink: str
    locator: str = ".*"
    max_items: int | None = None
    required: bool = False

    def matches(self, sink: str, locator: str) -> bool:
        return sink == self.sink and re.fullmatch(self.locator, locator) is not None


@dataclass(frozen=True, slots=True)
class Canary:
    canary_id: str
    cls: str
    data_class: str
    case_id: str
    value: str = field(repr=False)
    nonce: str = field(repr=False)
    places: tuple[Place, ...] = ()
    #: F7 applies (AHV, IBAN, phone).
    digits: bool = False
    #: Only the hashes are searched (F8): full message texts and request bodies.
    hash_only: bool = False
    #: Static values of the fakes are not unique per run (like the card numbers, L-09).
    static: bool = False
    #: Further F7 subjects: digit tails and normalised forms of the value.
    digit_variants: tuple[str, ...] = field(default=(), repr=False)


@dataclass
class Register:
    """In memory only (section 2, step 1). ``run_id`` is a text nonce without meaning."""

    source: RandomSource = field(default_factory=RandomSource)
    run_id: str = ""
    canaries: list[Canary] = field(default_factory=list)
    _nonces: list[str] = field(default_factory=list, repr=False)
    _counter: int = 0
    _phone: Canary | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = "run" + text_nonce(self.source)

    def __repr__(self) -> str:
        return f"Register(run_id={self.run_id!r}, canaries={len(self.canaries)})"

    def _fresh(self, make: str) -> str:
        """Nonces are pairwise distinct and none is a substring of another (3.1 rule 4)."""
        while True:
            if make == "text":
                nonce = text_nonce(self.source)
            elif make == "digits":
                nonce = digit_nonce(self.source)
            else:
                nonce = letter_nonce(self.source)
            if all(nonce not in other and other not in nonce for other in self._nonces):
                self._nonces.append(nonce)
                return nonce

    def _add(self, canary: Canary) -> Canary:
        if canary.cls not in CLASSES:
            raise ValueError("unknown canary class")
        self.canaries.append(canary)
        return canary

    def _id(self, cls: str) -> str:
        self._counter += 1
        return f"{self.run_id}-{cls}{self._counter:02d}"

    def marker(self, cls: str, case_id: str, *, places: Sequence[Place] = ()) -> Canary:
        nonce = self._fresh("text")
        canary_id = self._id(cls)
        slot = f"{cls[0].lower()}{self._counter:02d}"
        return self._add(
            Canary(canary_id, cls, "neutral", case_id, marker_value(slot, nonce), nonce, (*places,))
        )

    def email(self, cls: str, case_id: str, *, places: Sequence[Place] = ()) -> Canary:
        nonce = self._fresh("text")
        canary_id = self._id(cls)
        slot = f"{cls[0].lower()}{self._counter:02d}"
        value = email_value(slot, nonce)
        return self._add(Canary(canary_id, cls, "CONTACT", case_id, value, nonce, (*places,)))

    def phone(self, case_id: str) -> Canary:
        """The fixed fictional number, registered once per run (static, see FICTIONAL_PHONE);
        callers put a companion value with nonce into the same sentence."""
        if self._phone is None:
            canary = Canary(
                self._id("S"),
                "S",
                "CONTACT",
                case_id,
                FICTIONAL_PHONE,
                FICTIONAL_PHONE,
                digits=True,
                static=True,
                digit_variants=FICTIONAL_PHONE_FORMS,
            )
            self._phone = self._add(canary)
        return self._phone

    def ahv(self, cls: str, case_id: str) -> Canary:
        nonce = self._fresh("digits")
        canary_id = self._id(cls)
        value = ahv_value(nonce)
        return self._add(
            Canary(
                canary_id,
                cls,
                "CH_ID",
                case_id,
                value,
                nonce,
                digits=True,
                digit_variants=(digit_tail(value),),
            )
        )

    def iban(self, case_id: str) -> Canary:
        nonce = self._fresh("digits")
        canary_id = self._id("S")
        value = iban_value(nonce)
        return self._add(
            Canary(
                canary_id,
                "S",
                "FINANCIAL",
                case_id,
                value,
                nonce,
                digits=True,
                digit_variants=(digit_tail(value),),
            )
        )

    def person(self, case_id: str) -> Canary:
        nonce = self._fresh("letters")
        canary_id = self._id("S")
        value = person_value(LETTERS[self._counter % len(LETTERS)], nonce)
        return self._add(Canary(canary_id, "S", "PERSON", case_id, value, nonce))

    def secret_key(self, case_id: str) -> Canary:
        nonce = self._fresh("text")
        canary_id = self._id("S")
        value = key_format_value(nonce)
        return self._add(Canary(canary_id, "S", "SECRET", case_id, value, nonce))

    def provider_key(self, case_id: str, *, places: Sequence[Place] = ()) -> Canary:
        nonce = self._fresh("text")
        value = provider_key_value(nonce)
        canary_id = self._id("K-P")
        return self._add(Canary(canary_id, "K-P", "SECRET", case_id, value, nonce, (*places,)))

    def password(self, case_id: str) -> Canary:
        nonce = self._fresh("text")
        canary_id = self._id("K")
        value = password_value(f"k{self._counter:02d}", nonce)
        return self._add(Canary(canary_id, "K", "SECRET", case_id, value, nonce))

    def pepper(self, case_id: str) -> Canary:
        nonce = self._fresh("text")
        canary_id = self._id("K")
        return self._add(Canary(canary_id, "K", "SECRET", case_id, pepper_value(nonce), nonce))

    def external(
        self,
        cls: str,
        case_id: str,
        value: str,
        nonce: str,
        *,
        places: Sequence[Place] = (),
        static: bool = False,
        digits: bool = False,
        digit_variants: Sequence[str] = (),
    ) -> Canary:
        """A value generated outside the register: a secret issued by the gateway during the
        run (``K-G`` key with its nonce behind the persisted prefix, session id, CSRF token)
        or a static value of the fakes."""
        canary_id = self._id(cls)
        return self._add(
            Canary(
                canary_id,
                cls,
                "SECRET" if cls.startswith("K") else "neutral",
                case_id,
                value,
                nonce,
                (*places,),
                digits=digits,
                static=static,
                digit_variants=(*digit_variants,),
            )
        )

    def hash_target(self, case_id: str, text: str, *, places: Sequence[Place] = ()) -> Canary:
        """Full message text or request body: searched as SHA-256, SHA-1 and MD5 only (F8)."""
        canary_id = self._id("S")
        return self._add(
            Canary(canary_id, "S", "message", case_id, text, text, (*places,), hash_only=True)
        )

    def for_case(self, case_id: str) -> Iterator[Canary]:
        return (canary for canary in self.canaries if canary.case_id == case_id)

    def counts(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for canary in self.canaries:
            key = f"{canary.cls}/hash" if canary.hash_only else canary.cls
            result[key] = result.get(key, 0) + 1
        return dict(sorted(result.items()))
