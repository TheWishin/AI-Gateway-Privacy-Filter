"""PK-1: self test of the reference checker (suite document sections 6 and 9) and the canary
generator (section 3). Synthetic values only; the fixed examples are the ones of section 9."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import random
from urllib.parse import quote_plus

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.security.canary_leak_d1.canaries import (
    FICTIONAL_PHONE,
    LETTERS,
    TEXT_ALPHABET,
    Canary,
    Place,
    RandomSource,
    Register,
    ahv_value,
    ean13_check_digit,
    iban_value,
    key_format_value,
    person_value,
)
from tests.security.canary_leak_d1.checker import (
    Automaton,
    Checker,
    SinkItem,
    b64_forms,
    digit_view,
    patterns_for,
)
from tests.security.canary_leak_d1.run import evaluate, mask

NONCE = "k7m2p9xw4t"
DIGITS = "481920375"


def _canary(value: str, nonce: str, *, digits: bool = False, cls: str = "S") -> Canary:
    return Canary(f"run-{cls}01", cls, "CONTACT", "PK-1", value, nonce, digits=digits)


def _hits(canary: Canary, data: bytes, profile: str = "P-TXT") -> set[str]:
    findings = Checker([canary]).scan("SK-01", [SinkItem("probe", data)], profile)  # type: ignore[arg-type]
    return {finding.form for finding in findings}


class _Seeded(RandomSource):
    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)  # noqa: S311 - seeded, reproducible test source

    def choice(self, alphabet: str) -> str:
        return self._random.choice(alphabet)


# --- Section 9: known answers ------------------------------------------------------------------


def test_known_answers_of_section_9() -> None:
    assert ahv_value(DIGITS) == "756.4819.2037.53"
    assert iban_value(DIGITS) == "CH56 0000 0000 4819 2037 5"
    assert b64_forms(NONCE.encode()) == ["azdtMnA5eHc0d", "s3bTJwOXh3NH", "rN20ycDl4dzR0"]
    assert len("Zugang: " + key_format_value(NONCE)) == 55


# --- PK-1: one leak sample per form, clean samples -----------------------------------------------

EMAIL = f"cnry.s01.{NONCE}@example.test"
PASSWORD = "Cnry+s06/" + NONCE + "=&"


@pytest.mark.parametrize(
    ("form", "value", "sample"),
    [
        ("F1", EMAIL, f"log line {EMAIL} end".encode()),
        ("F1", EMAIL, f"LOG {EMAIL.upper()}".encode()),
        ("F2", EMAIL, EMAIL.encode("utf-16-le")),
        ("F2", EMAIL, ("x" + EMAIL).encode("utf-16-be")),
        ("F3", PASSWORD, f"GET /?q={quote_plus(PASSWORD)}".encode()),
        (
            "F3",
            PASSWORD,
            ("q=" + "".join(c if c.isalnum() else f"%{ord(c):02x}" for c in PASSWORD)).encode(),
        ),
        ("F4", PASSWORD, json.dumps({"v": PASSWORD}).replace("/", "\\/").encode()),
        ("F4", EMAIL, "".join(c if c.isalnum() else f"\\u{ord(c):04X}" for c in EMAIL).encode()),
        ("F5", EMAIL, base64.b64encode(b"x" + EMAIL.encode())),
        ("F5", PASSWORD, base64.urlsafe_b64encode(b"yz" + PASSWORD.encode())),
        ("F6", EMAIL, ("blob " + EMAIL.encode().hex().upper()).encode()),
        ("F8", EMAIL, hashlib.sha256(EMAIL.encode()).hexdigest().encode()),
        # md5 and sha1 below are leak forms the checker must recognise, not a security use.
        ("F8", EMAIL, hashlib.md5(NONCE.encode()).hexdigest()[:16].upper().encode()),  # noqa: S324 - leak form, no security use
        ("F8", EMAIL, base64.b64encode(hashlib.sha1(EMAIL.encode()).digest())),  # noqa: S324 - leak form, no security use
    ],
)
def test_pk1_every_form_is_found(form: str, value: str, sample: bytes) -> None:
    assert form in _hits(_canary(value, NONCE), sample)


def test_pk1_digit_view_finds_values_without_separators() -> None:
    ahv = ahv_value(DIGITS)
    canary = _canary(ahv, DIGITS, digits=True)
    assert "F7" in _hits(canary, b"AHV 756 4819 2037 53 im Text")
    assert "F7" in _hits(canary, b"7564819203753")
    compact_only = ahv.replace(".", "")
    assert compact_only.encode() not in b"756.4819.2037.53"  # why the sink is normalized (9)
    assert digit_view(b"756.4819.2037.53") == b"7564819203753"


@pytest.mark.parametrize(
    "sample",
    [
        b'{"event":"request.completed","category_counts":{"CONTACT":1,"FINANCIAL":1}}',
        b"request_done route=/v1/chat/completions status=200 duration_ms=12",
        hmac.new(b"pepper", EMAIL.encode(), hashlib.sha256).hexdigest().encode(),
        base64.b64encode(base64.b64encode(EMAIL.encode())),
        (EMAIL[:12] + "\n" + EMAIL[12:]).encode(),
    ],
)
def test_pk1_clean_and_known_gap_samples_are_not_reported(sample: bytes) -> None:
    """Clean audit lines; HMAC, double Base64 and split values are the known gaps L-01 to L-03."""
    assert _hits(_canary(EMAIL, NONCE), sample) == set()


def test_binary_profile_searches_raw_forms_only() -> None:
    canary = _canary(EMAIL, NONCE)
    assert _hits(canary, EMAIL.encode(), "P-BIN") == {"F1"}
    assert _hits(canary, hashlib.sha256(EMAIL.encode()).hexdigest().encode(), "P-BIN") == set()


def test_hash_only_targets_match_hashes_but_not_text() -> None:
    message = f"Bitte an {EMAIL} schreiben."
    canary = Canary("run-S02", "S", "message", "PK-1", message, message, hash_only=True)
    assert _hits(canary, message.encode()) == set()
    assert _hits(canary, hashlib.sha256(message.encode()).hexdigest().encode()) == {"F8"}


def test_patterns_respect_minimum_lengths() -> None:
    """Rule 5 of 4.1; the only shorter pattern is the digit nonce, matched as a whole run."""
    for pattern in patterns_for(_canary(ahv_value(DIGITS), DIGITS, digits=True)):
        if pattern.view == "digit-run":
            assert (pattern.form, pattern.data) == ("F7", DIGITS.encode())
            continue
        minimum = 12 if pattern.form == "F5" else 10
        assert len(pattern.data) >= minimum


def test_pk1_digit_view_finds_normalised_and_stripped_forms() -> None:
    """F7 hardening: case-folded digit view, digit tails without the fixed prefix, normalised
    phone forms and the digit nonce as a whole digit run."""
    register = Register(source=_Seeded(5))
    iban, ahv, phone = register.iban("PK-1"), register.ahv("S", "PK-1"), register.phone("PK-1")
    checker = Checker(register.canaries)

    def found(text: str) -> set[str]:
        items = [SinkItem("probe", text.encode())]
        return {finding.canary_id for finding in checker.scan("SK-01", items, "P-TXT")}

    compact_iban = iban.value.replace(" ", "")
    samples = {
        iban.canary_id: [
            f"x {compact_iban.lower()} y",  # lowercase, no separators
            f"bban={compact_iban[4:]}",  # without country code and check digits
            f"konto {compact_iban[-12:]}",  # account number with its leading zeros
            f"konto={iban.nonce};",  # account number without its leading zeros
        ],
        ahv.canary_id: [f"ahv {ahv.value[4:]} ende", f"ahv={ahv.value[4:].replace('.', '')}"],
        phone.canary_id: [
            "x 41790000000 y",
            "x 0041 79 000 00 00 y",
            "tel 079 000 00 00",
            "tel 079-000-00-00",
            "+41790000000",
        ],
    }
    for canary_id, texts in samples.items():
        for index, text in enumerate(texts):
            assert canary_id in found(text), f"{canary_id}: Probe {index} nicht gefunden"


def test_digit_nonce_inside_a_longer_digit_run_is_not_reported() -> None:
    """No short-fragment false alarms: the bare nonce counts only as a whole digit run (L-05)."""
    register = Register(source=_Seeded(5))
    iban = register.iban("PK-1")
    checker = Checker(register.canaries)
    for text in (f"id 7{iban.nonce}3", f"t={iban.nonce}7", f"x9{iban.nonce}"):
        assert checker.scan("SK-01", [SinkItem("probe", text.encode())], "P-TXT") == []


# --- Automaton ------------------------------------------------------------------------------------


@settings(max_examples=60, deadline=None)
@given(
    patterns=st.lists(st.binary(min_size=1, max_size=6), min_size=1, max_size=8),
    data=st.binary(max_size=200),
)
def test_automaton_matches_naive_search(patterns: list[bytes], data: bytes) -> None:
    expected = {index for index, pattern in enumerate(patterns) if pattern in data}
    assert Automaton(patterns).search(data) == expected


# --- Generator and check digits (rule 2 of 3.2: independent second implementation) -------------


def _ean13_second(digits12: str) -> int:
    odd = sum(int(d) for d in digits12[0::2])
    even = sum(int(d) for d in digits12[1::2])
    return (-(odd + 3 * even)) % 10


def _iban_valid_second(iban: str) -> bool:
    compact = iban.replace(" ", "")
    rearranged = compact[4:] + compact[:4]
    remainder = 0
    for char in rearranged:
        for digit in str(ord(char) - 55) if char.isalpha() else char:
            remainder = (remainder * 10 + int(digit)) % 97
    return remainder == 1


@settings(max_examples=200, deadline=None)
@given(digits=st.text(alphabet="0123456789", min_size=9, max_size=9))
def test_check_digits_agree_with_second_implementation(digits: str) -> None:
    ahv = ahv_value(digits)
    assert int(ahv[-1]) == _ean13_second("756" + digits) == ean13_check_digit("756" + digits)
    assert _iban_valid_second(iban_value(digits))
    assert len(iban_value(digits).replace(" ", "")) == 21


@settings(max_examples=50, deadline=None)
@given(seed=st.integers(min_value=0, max_value=2**32))
def test_register_nonces_are_unique_and_well_formed(seed: int) -> None:
    register = Register(source=_Seeded(seed))
    canaries = [
        register.email("S", "PK-1"),
        register.phone("PK-1"),
        register.ahv("S", "PK-1"),
        register.iban("PK-1"),
        register.person("PK-1"),
        register.marker("N", "PK-1"),
        register.secret_key("PK-1"),
        register.password("PK-1"),
    ]
    phone = canaries.pop(1)
    assert phone.value == FICTIONAL_PHONE and phone.static and phone.digits
    assert register.phone("PK-1") is phone  # registered once per run
    nonces = [canary.nonce for canary in canaries]
    for index, nonce in enumerate(nonces):
        assert all(nonce not in other for j, other in enumerate(nonces) if j != index)
    marker = canaries[4].nonce
    assert len(marker) == 10 and set(marker) <= set(TEXT_ALPHABET)
    assert not any(marker[i : i + 3].isdigit() for i in range(8))
    assert set(canaries[3].nonce) <= set(LETTERS)
    assert canaries[3].value == person_value(canaries[3].value[4], canaries[3].nonce)
    assert all(canary.nonce not in repr(canary) for canary in canaries)
    assert canaries[0].value.endswith("@example.test")


def test_evaluate_enforces_places_counts_and_liveness() -> None:
    register = Register(source=_Seeded(7))
    once = register.marker(
        "K-G",
        "PK-1",
        places=(Place("SK-03", r"response:key-create#\d+:body", max_items=1, required=True),),
    )
    nowhere = register.marker("S", "PK-1")
    alive = register.marker(
        "N", "PK-1", places=(Place("SK-14", r"request#\d+:openai:body", required=True),)
    )
    checker = Checker(register.canaries)
    findings = checker.scan(
        "SK-03",
        [
            SinkItem("response:key-create#1:body", once.value.encode()),
            SinkItem("response:chat#2:body", once.value.encode() + nowhere.value.encode()),
        ],
        "P-TXT",
    )
    disallowed, missing = evaluate(register, findings)
    assert {(f.canary_id, f.locator) for f in disallowed} == {
        (once.canary_id, "response:chat#2:body"),
        (nowhere.canary_id, "response:chat#2:body"),
    }
    assert missing == [(alive.canary_id, "PK-1", "SK-14")]
    first = [f for f in findings if f.locator == "response:key-create#1:body"]
    again = checker.scan(
        "SK-03", [SinkItem("response:key-create#5:body", once.value.encode())], "P-TXT"
    )
    disallowed, _ = evaluate(register, first + again)
    assert [f.locator for f in disallowed] == ["response:key-create#5:body"]


def test_mask_removes_values_and_nonces_from_names() -> None:
    register = Register(source=_Seeded(11))
    email = register.email("S", "PK-1")
    key = register.secret_key("PK-1")
    name = f"file:tmp/{email.value.upper()}-{key.nonce}.txt"
    masked = mask(register, name)
    assert email.nonce not in masked.lower() and key.nonce not in masked
    assert masked == "file:tmp/[Kanarienwert]-[Kanarienwert].txt"
    assert mask(register, "table:api_keys:stmt3") == "table:api_keys:stmt3"
