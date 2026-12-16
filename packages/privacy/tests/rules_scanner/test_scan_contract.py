"""Contract of ``gw_privacy.rules.scan``: demo scenarios, offsets, placeholders and errors."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

import gw_privacy.rules as rules_module
import pytest
from gw_privacy.normalize import CONTENT_REFUSALS
from gw_privacy.normalize._readings import SCAN_BUDGET
from gw_privacy.rules import NotAnalyzableError, ScanError, scan
from gw_privacy.types import (
    PLACEHOLDER_LABEL,
    PLACEHOLDER_PATTERN,
    Certainty,
    DataClass,
    EntityType,
    Source,
)
from hypothesis import given, settings
from hypothesis import strategies as st

from ._support import (
    ahv,
    ahv_dotted,
    aws_key_id,
    grouped,
    iban,
    load_scenarios,
    luhn,
    provider_key,
    scenario_text,
)

ZWSP = "\N{ZERO WIDTH SPACE}"
CH_IBAN_COMPACT = iban("CH", "00762011623852957")
CH_IBAN = grouped(CH_IBAN_COMPACT)
#: The same IBAN with one group per line: a value over several lines.
IBAN_LINES = CH_IBAN.replace(" ", "\n") + "\n"

#: Rule findings per demo scenario: (entity, matched original text, certainty). Scenario texts
#: with a key format are assembled from parts, so their expectation is built the same way.
EXPECTED_RULE_FINDINGS: dict[str, list[tuple[EntityType, str, Certainty]]] = {
    "harmloser-text": [],
    "person-und-email": [(EntityType.EMAIL, "anna.beispiel@example.com", Certainty.CONFIRMED)],
    "telefon-schweiz": [
        (EntityType.PHONE, "+41 79 123 45 67", Certainty.CONFIRMED),
        (EntityType.PHONE, "079 765 43 21", Certainty.CONFIRMED),
    ],
    "iban-mit-person": [(EntityType.IBAN, "CH93 0076 2011 6238 5295 7", Certainty.CONFIRMED)],
    "ahv-nummer-sperre": [(EntityType.CH_AHV, "756.1234.5678.97", Certainty.CONFIRMED)],
    "schluessel-sperre": [(EntityType.SECRET, "<parts 1-2>", Certainty.CONFIRMED)],
    "vertraulichkeitsmarker": [
        (EntityType.CONFIDENTIAL, "STRENG VERTRAULICH", Certainty.CONFIRMED)
    ],
    "ip-adresse": [(EntityType.IP_ADDRESS, "192.0.2.17", Certainty.CONFIRMED)],
    "platzhalter-kollision": [],
    "gleiche-person-zweimal": [],
    "iban-pruefziffer-falsch": [
        (EntityType.IBAN, "CH39 0083 5012 3456 7890 1", Certainty.HEURISTIC)
    ],
    "zero-width-in-email": [
        (EntityType.EMAIL, f"max.mu{ZWSP}ster@example.com", Certainty.CONFIRMED)
    ],
    "person-und-ahv-gemischt": [(EntityType.CH_AHV, "756.9876.5432.17", Certainty.CONFIRMED)],
}
#: Classes that the rule scanner does not own (name heuristic and model).
NOT_RULE_CLASSES = {DataClass.PERSON.value}


def _expected(scenario: dict[str, Any]) -> list[tuple[EntityType, str, Certainty]]:
    expected = EXPECTED_RULE_FINDINGS[scenario["id"]]
    if "input_parts" in scenario:
        secret = "".join(scenario["input_parts"][1:3])
        expected = [(e, secret if v == "<parts 1-2>" else v, c) for e, v, c in expected]
    return expected


def test_every_demo_scenario_has_an_expectation(demo_scenarios: list[dict[str, Any]]) -> None:
    assert {scenario["id"] for scenario in demo_scenarios} == set(EXPECTED_RULE_FINDINGS)


@pytest.mark.parametrize("scenario", load_scenarios(), ids=lambda s: str(s["id"]))
def test_demo_scenario(scenario: dict[str, Any]) -> None:
    text = scenario_text(scenario)
    findings = scan(text)
    got = [(f.entity, text[f.start : f.end], f.certainty) for f in findings]
    assert got == _expected(scenario)
    # The categories of the scenario that rules own are exactly what the scan reports.
    expected_classes = {
        name: count
        for name, count in scenario["expected_categories"].items()
        if name not in NOT_RULE_CLASSES
    }
    assert dict(Counter(f.data_class.value for f in findings)) == expected_classes


# --------------------------------------------------------------------------------------
# Offsets, order, source
# --------------------------------------------------------------------------------------

MIXED = (
    "STRENG VERTRAULICH\n"
    f"Frau Anna Muster, anna.muster@example.com, Tel. +41 79 123 45 67, IBAN {CH_IBAN},\n"
    f"AHV {ahv_dotted(ahv('123456789'))}, Server 192.0.2.17, Schluessel {provider_key()}."
)


def test_findings_are_sorted_bounded_rule_findings() -> None:
    findings = scan(MIXED)
    assert len(findings) == 7
    assert findings == sorted(findings, key=lambda f: (f.start, f.end))
    for finding in findings:
        assert 0 <= finding.start < finding.end <= len(MIXED)
        assert finding.source is Source.RULE
        assert finding.recognizer.startswith("rule.")


def test_offsets_are_code_points_into_the_original() -> None:
    prefix = "\N{GRINNING FACE}\N{FULLWIDTH LATIN CAPITAL LETTER A}e\N{COMBINING ACUTE ACCENT} "
    text = prefix + "anna.muster@example.com"
    findings = scan(text)
    assert [(f.start, f.end) for f in findings] == [(len(prefix), len(text))]


def test_scan_is_deterministic_and_term_order_does_not_matter() -> None:
    terms = ("Kolibri Nord", "Silberdistel", "Nord Delta 9")
    text = MIXED + " Projekt Kolibri Nord Delta 9 und Silberdistel."
    first = scan(text, custom_terms=terms)
    assert first == scan(text, custom_terms=terms)
    assert first == scan(text, custom_terms=tuple(reversed(terms)))
    assert scan(text, custom_terms=list(terms)) == first


def test_repr_of_findings_carries_no_text() -> None:
    rendered = repr(scan(MIXED))
    for fragment in ("anna", "example", "192.0.2", "VERTRAULICH", "CH93", provider_key()[:8]):
        assert fragment not in rendered


# --------------------------------------------------------------------------------------
# Issued placeholders are never findings; other bracket tokens are ordinary text
# --------------------------------------------------------------------------------------

#: Placeholders the gateway can issue: ``[REDACTED]`` and ``[<label>_N]`` with N 1..9999.
ISSUED_PLACEHOLDER = re.compile(
    r"\[(?:REDACTED|(?:"
    + "|".join(re.escape(label) for label in PLACEHOLDER_LABEL.values())
    + r")_[1-9][0-9]{0,3})\]"
)


@pytest.mark.parametrize(
    "text",
    [
        "[EMAIL_1]",
        "[IBAN_12]",
        "[REDACTED]",
        "[CONFIDENTIAL_1]",
        "[HIGH_RISK_2] [AHV_3] [CARD_9999] [IP_4] [SECRET_5] [ADDRESS_6]",
        "Frau [PERSON_1] schreibt an [EMAIL_2] wegen [PHONE_3].",
    ],
)
def test_placeholders_are_no_findings(text: str) -> None:
    assert scan(text, custom_terms=("EMAIL", "Confidential")) == []


@pytest.mark.parametrize(
    ("text", "entity", "value"),
    [
        (f"[{CH_IBAN_COMPACT}_1]", EntityType.IBAN, CH_IBAN_COMPACT),
        (f"[{aws_key_id()}_1]", EntityType.SECRET, aws_key_id()),
        (f"[A{luhn('411111111111111')}_1]", EntityType.PAYMENT_CARD, luhn("411111111111111")),
        (f"[AHV{ahv('123456789')}_1]", EntityType.CH_AHV, ahv("123456789")),
        ("[VERTRAULICH_1]", EntityType.CONFIDENTIAL, "VERTRAULICH"),
        ("[KOLIBRI_1]", EntityType.CONFIDENTIAL, "KOLIBRI"),
    ],
    ids=["iban", "aws-key", "card", "ahv", "marker", "custom-term"],
)
def test_bracket_token_with_an_unissued_label_is_scanned(
    text: str, entity: EntityType, value: str
) -> None:
    # The grammar admits any label, but the gateway only issues PLACEHOLDER_LABEL. A value
    # wrapped as "[<value>_1]" must not pass the scan or the egress recheck (review F1).
    assert PLACEHOLDER_PATTERN.fullmatch(text) is not None
    assert ISSUED_PLACEHOLDER.search(text) is None
    findings = scan(text, custom_terms=("Kolibri",))
    assert [(f.entity, text[f.start : f.end]) for f in findings] == [(entity, value)]


def test_finding_next_to_a_placeholder_stays_outside_of_it() -> None:
    text = "[EMAIL_1]anna@example.com und CH93 0076 2011 6238 5295 [REDACTED]"
    findings = scan(text)
    assert [text[f.start : f.end] for f in findings] == [
        "anna@example.com",
        "CH93 0076 2011 6238 5295",
    ]


def _circled(text: str) -> str:
    """Circled Latin letters (category So, NFKC folds them to ASCII letters)."""
    return "".join(
        chr(0x24B6 + ord(char) - 65)
        if "A" <= char <= "Z"
        else chr(0x24D0 + ord(char) - 97)
        if "a" <= char <= "z"
        else char
        for char in text
    )


def _squared(text: str) -> str:
    return "".join(chr(0x1F130 + ord(char) - 65) if "A" <= char <= "Z" else char for char in text)


@pytest.mark.parametrize(
    ("text", "entity", "terms"),
    [
        (_circled("STRENG VERTRAULICH") + ": Bericht", EntityType.CONFIDENTIAL, ()),
        (_squared("STRENG VERTRAULICH") + ": Bericht", EntityType.CONFIDENTIAL, ()),
        ("Projekt " + _circled("Kolibri"), EntityType.CONFIDENTIAL, ("Kolibri",)),
        (_circled("anna.muster") + "@example.com", EntityType.EMAIL, ()),
        ("Pass" + "wort: " + _circled("Sonnenblume"), EntityType.SECRET, ()),
    ],
    ids=["circled-marker", "squared-marker", "circled-term", "circled-email", "circled-word"],
)
def test_symbol_letters_that_fold_to_latin_stay_findings(
    text: str, entity: EntityType, terms: tuple[str, ...]
) -> None:
    # Circled and squared letters are no letters to str.isalnum, but the recognizers see them
    # as Latin letters in the analysis view (review SEC-2).
    findings = scan(text, custom_terms=terms)
    assert entity in {f.entity for f in findings}


def test_cut_finding_keeps_parts_with_symbol_letters() -> None:
    # Only parts of a finding cut by a placeholder are judged; on their NFKC form.
    text = _circled("anna") + "[PERSON_1]" + _circled("muster") + "@example.com"
    pieces = [text[f.start : f.end] for f in scan(text) if f.entity is EntityType.EMAIL]
    assert pieces
    assert all("[PERSON_1]" not in piece for piece in pieces)
    assert any(_circled("muster") in piece for piece in pieces)


FRAGMENTS = (
    "[EMAIL_1]",
    "[PERSON_2]",
    "[IBAN_3]",
    "[REDACTED]",
    "[SECRET_1]",
    "[CONFIDENTIAL_4]",
    "[PHONE_12]",
    "[HIGH_RISK_2]",
    "anna.muster@example.com",
    "anna@",
    "@example.org",
    CH_IBAN,
    "CH93",
    "0076 2011",
    "756.1234.5678.97",
    "+41 79 123 45 67",
    "079",
    "192.0.2.17",
    "VERTRAULICH",
    "STRENG",
    "Kolibri",
    "Nord",
    " ",
    "",
    "\n",
    ".",
    "-",
    "_",
    "[",
    "]",
    "1",
    ZWSP,
)


@settings(max_examples=300, deadline=None, derandomize=True)
@given(st.lists(st.sampled_from(FRAGMENTS), max_size=12))
def test_no_finding_overlaps_a_placeholder(parts: list[str]) -> None:
    text = "".join(parts)
    placeholders = [match.span() for match in ISSUED_PLACEHOLDER.finditer(text)]
    for finding in scan(text, custom_terms=("Kolibri Nord", "EMAIL")):
        assert 0 <= finding.start < finding.end <= len(text)
        for start, end in placeholders:
            assert finding.end <= start or end <= finding.start


# --------------------------------------------------------------------------------------
# Errors: fail closed with a stable code, never with text
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "terms", "code"),
    [
        ("Anna" + chr(0xDC00), (), "LONE_SURROGATE"),
        ("a" * 262_145, (), "INPUT_TOO_LONG"),
        ("\N{ARABIC LIGATURE SALLALLAHOU ALAYHE WASALLAM}" * 100, (), "EXPANSION_LIMIT"),
        ("a" + "\N{COMBINING ACUTE ACCENT}" * 40, (), "SEGMENT_TOO_LONG"),
        ("Anna", "Kolibri", "INVALID_CUSTOM_TERMS"),
        ("Anna", ("Kolibri", 7), "INVALID_CUSTOM_TERMS"),
        ("Anna", ("Kolibri" + chr(0xD800),), "INVALID_CUSTOM_TERMS"),
        ("Anna", ("Kolibri",) * 201, "CUSTOM_TERMS_LIMIT"),
        ("Anna", ("K" * 129,), "CUSTOM_TERMS_LIMIT"),
        (b"Anna", (), "INVALID_INPUT"),
        ("Anna" + "".join(chr(0xE0000 + ord(c)) for c in "Kolibri"), (), "FORBIDDEN_CHARACTER"),
        ("Anna\N{GRINNING FACE}\ufe00\ufe01", (), "FORBIDDEN_CHARACTER"),
    ],
    ids=[
        "surrogate",
        "too-long",
        "expansion",
        "segment-flood",
        "terms-as-string",
        "term-not-text",
        "term-surrogate",
        "too-many-terms",
        "term-too-long",
        "bytes",
        "tag-characters",
        "selector-run",
    ],
)
def test_scan_refuses_with_code_only(text: Any, terms: Any, code: str) -> None:
    with pytest.raises(ScanError) as info:
        scan(text, custom_terms=terms)
    error = info.value
    assert error.code == code
    assert str(error) == code
    assert "Anna" not in repr(error) and "Kolibri" not in repr(error)
    assert error.__cause__ is None and error.__context__ is None
    # Content that cannot be analysed is a policy block (ADR-015 E6); the rest is a fault.
    assert isinstance(error, NotAnalyzableError) is (code in CONTENT_REFUSALS)


def test_internal_defect_fails_closed_without_content(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(view: str) -> list[object]:
        raise ValueError(view)  # would carry text if it were passed on

    monkeypatch.setattr(rules_module, "find_emails", broken)
    with pytest.raises(ScanError) as info:
        scan("anna.muster@example.com")
    assert info.value.code == "SCAN_FAILED"
    assert not isinstance(info.value, NotAnalyzableError)
    assert "anna" not in repr(info.value)
    assert info.value.__cause__ is None and info.value.__context__ is None


def test_mapping_failure_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rules_module, "match_view", lambda view: view + "x")
    with pytest.raises(ScanError, match=r"^MAPPING_INCONSISTENT$"):
        scan("anna.muster@example.com")


def test_finding_outside_the_view_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    from gw_privacy.rules._common import Candidate

    def beyond(view: str) -> list[Candidate]:
        return [Candidate(0, len(view) + 5, EntityType.EMAIL, Certainty.CONFIRMED, "rule.email")]

    monkeypatch.setattr(rules_module, "find_emails", beyond)
    with pytest.raises(ScanError, match=r"^INVALID_SPAN$"):
        scan("anna.muster@example.com")


# --------------------------------------------------------------------------------------
# Evasion: invisible characters, compatibility forms, homoglyphs
# --------------------------------------------------------------------------------------


def _small_capitals(word: str) -> str:
    """The letters of ``word`` as Latin small capitals, which NFKC keeps (review finding 12)."""
    return "".join(
        unicodedata.lookup(f"LATIN LETTER SMALL CAPITAL {char.upper()}") if char.isalpha() else char
        for char in word
    )


@pytest.mark.parametrize(
    ("text", "entity"),
    [
        (f"{_small_capitals('passwort')}: Sommer2026!", EntityType.SECRET),
        ("\u1d18\u1d00ss\u1d21\u1d0f\u0280\u1d05: Sommer2026!", EntityType.SECRET),
        (f"IBAN {_small_capitals('ch')}93 0076 2011 6238 5295 7", EntityType.IBAN),
        (f"{_small_capitals('vertraulich')}: Plan", EntityType.CONFIDENTIAL),
        (f"Mail anna{ZWSP}.muster@example.com", EntityType.EMAIL),
        ("\N{FULLWIDTH LATIN SMALL LETTER A}nna@example.com", EntityType.EMAIL),
        (f"IBAN C{ZWSP}H93 0076 2011 6238 5295 7", EntityType.IBAN),
        ("AHV 756\N{EN DASH}1234\N{EN DASH}5678\N{EN DASH}97", EntityType.CH_AHV),
        ("Tel \N{FULLWIDTH PLUS SIGN}41 79 123 45 67", EntityType.PHONE),
        ("Tel 0\N{ZERO WIDTH JOINER}79 123 45 67", EntityType.PHONE),
        ("STRENG V\N{SOFT HYPHEN}ERTRAULICH: Plan", EntityType.CONFIDENTIAL),
    ],
)
def test_evasion_is_normalized_away(text: str, entity: EntityType) -> None:
    findings = scan(text)
    assert [f.entity for f in findings] == [entity]
    # The original span ends on a visible character and covers the hidden ones.
    finding = findings[0]
    assert not text[finding.end - 1].isspace()
    assert finding.end == len(text) or entity is EntityType.CONFIDENTIAL


#: Invisible characters that can stand for a blank: control characters other than tab, line
#: feed and carriage return, and the Hangul fillers (ADR-015 N2, gaps B1 and B3).
SEPARATORS = (
    "\x00",
    "\x0b",
    "\x0c",
    "\x1c",
    "\x1f",
    "\x7f",
    "\x85",
    "\x90",
    "\N{HANGUL CHOSEONG FILLER}",
    "\N{HANGUL JUNGSEONG FILLER}",
    "\N{HANGUL FILLER}",
    "\N{HALFWIDTH HANGUL FILLER}",
)
SEPARATOR_IDS = [f"U+{ord(char):04X}" for char in SEPARATORS]


def _secret_values(text: str) -> list[str]:
    return [text[f.start : f.end] for f in scan(text) if f.entity is EntityType.SECRET]


@pytest.mark.parametrize("separator", SEPARATORS, ids=SEPARATOR_IDS)
@pytest.mark.parametrize(
    "template",
    [
        "Das Passwort lautet{}Sommer2026!",
        "Das Kennwort ist{}Sommer2026!",
        "mot de passe est{}Sommer2026!",
    ],
    ids=["lautet", "ist", "est"],
)
def test_separator_does_not_glue_a_keyword_to_its_value(template: str, separator: str) -> None:
    """B1/B3: a further reading sees the separator as a blank."""
    assert _secret_values(template.format(separator)) == ["Sommer2026!"]


@pytest.mark.parametrize("separator", SEPARATORS, ids=SEPARATOR_IDS)
def test_separator_does_not_split_a_keyword_or_a_key(separator: str) -> None:
    """B3: the analysis view removes the separator, so neither keyword nor key falls apart."""
    assert _secret_values(f"pass{separator}word: Sommer2026!") == ["Sommer2026!"]
    access_key = aws_key_id()
    split_key = access_key[:8] + separator + access_key[8:]
    assert _secret_values(f"Key {split_key} bitte") == [split_key]
    token = provider_key()
    split_token = token[:10] + separator + token[10:]
    assert _secret_values(split_token) == [split_token]


def test_separator_does_not_split_a_multi_word_term() -> None:
    text = "Stand Projekt\N{HANGUL FILLER}Phoenix"
    findings = scan(text, custom_terms=["Projekt Phoenix"])
    assert [(f.entity, text[f.start : f.end]) for f in findings] == [
        (EntityType.CONFIDENTIAL, "Projekt\N{HANGUL FILLER}Phoenix")
    ]


#: Separators that are white space: the text itself reads them as line or record breaks.
LINE_SEPARATORS = ("\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x1f", "\x85")
LINE_SEPARATOR_IDS = [f"U+{ord(char):04X}" for char in LINE_SEPARATORS]
#: Separators that the analysis view removes.
GLUE_SEPARATORS = (
    "\x01",
    "\x1b",
    "\x7f",
    "\x90",
    "\N{HANGUL FILLER}",
    "\N{HALFWIDTH HANGUL FILLER}",
)
GLUE_SEPARATOR_IDS = [f"U+{ord(char):04X}" for char in GLUE_SEPARATORS]


def _found(text: str, **kwargs: Any) -> list[tuple[EntityType, str]]:
    return [(f.entity, text[f.start : f.end]) for f in scan(text, **kwargs)]


@pytest.mark.parametrize("line", LINE_SEPARATORS, ids=LINE_SEPARATOR_IDS)
@pytest.mark.parametrize("glue", GLUE_SEPARATORS, ids=GLUE_SEPARATOR_IDS)
def test_separators_with_different_roles_hide_nothing(glue: str, line: str) -> None:
    """One separator hidden in a word, another one in the place of a blank: each site of a
    separator plays its own role (finding 1 of the review of PR #31)."""
    assert _secret_values(f"Das Pass{glue}wort lautet{line}Sommer2026!") == ["Sommer2026!"]
    assert _secret_values(f"Das Pass{line}wort lautet{glue}Sommer2026!") == ["Sommer2026!"]
    access_key = aws_key_id()
    split_key = access_key[:8] + glue + access_key[8:]
    assert _secret_values(f"Key{line}{split_key}") == [split_key]
    assert _secret_values(f"{split_key}{line}bitte") == [split_key]
    marker = scan(f"STRENG{line}VER{glue}TRAULICH: Quartalszahlen")
    assert [f.entity for f in marker] == [EntityType.CONFIDENTIAL]


@pytest.mark.parametrize("separator", SEPARATORS, ids=SEPARATOR_IDS)
def test_same_separator_twice_in_different_roles(separator: str) -> None:
    """The same separator once inside a word and once as a blank, in either letter case."""
    assert _secret_values(f"Das Pass{separator}wort lautet{separator}Sommer2026!") == [
        "Sommer2026!"
    ]
    assert _secret_values(f"Das Pass{separator}Wort lautet{separator}sommer2026!") == [
        "sommer2026!"
    ]
    access_key = aws_key_id()
    split_key = access_key[:8] + separator + access_key[8:]
    assert _secret_values(f"Key{separator}{split_key}{separator}bitte") == [split_key]


@pytest.mark.parametrize("separator", LINE_SEPARATORS, ids=LINE_SEPARATOR_IDS)
def test_line_separator_next_to_a_value_does_not_hide_it(separator: str) -> None:
    """Digits or letters on the other side of a line separator do not make a value
    unrecognizable (finding 2 of the review of PR #31)."""
    card = luhn("424242424242424")
    card_grouped = grouped(card)
    assert _found(f"pass6238{separator}{card_grouped}") == [(EntityType.PAYMENT_CARD, card_grouped)]
    assert _found(f"Karte 6238{separator}{card_grouped}") == [
        (EntityType.PAYMENT_CARD, card_grouped)
    ]
    assert _found(f"Meier{CH_IBAN}{separator}2026123") == [(EntityType.IBAN, CH_IBAN)]
    assert _found(f"word044 123 45 67{separator}4242") == [(EntityType.PHONE, "044 123 45 67")]
    assert _found(f"Termin+41 79 123 45 67{separator}67") == [
        (EntityType.PHONE, "+41 79 123 45 67")
    ]


@pytest.mark.parametrize("separator", ["\x0b", "\x0c", "\x85"], ids=["VT", "FF", "NEL"])
@pytest.mark.parametrize(
    ("template", "marker"),
    [
        ("Vertraulich{}Projektplan 2026 für das Team", "Vertraulich"),
        ("Confidential{}Page 2 of 7", "Confidential"),
        ("Seite 1 Ende{}Vertraulich\nSeite 2 Anfang", "Vertraulich"),
        ("Q3-Ergebnisse{}Vertraulich", "Vertraulich"),
        ("Streng vertraulich{}Lohnliste 2026", "Streng vertraulich"),
    ],
    ids=["before", "before-english", "after", "after-word", "two-words"],
)
def test_marker_next_to_a_line_separator_is_found(
    template: str, marker: str, separator: str
) -> None:
    """Vertical tab, form feed and NEL end a line for the marker rules, as before ADR-015 N2
    was extended (finding 3 of the review of PR #31). U+001C-001F stay field separators there:
    a marker followed by more text in the same line is prose."""
    assert _found(template.format(separator)) == [(EntityType.CONFIDENTIAL, marker)]


@pytest.mark.parametrize("separator", LINE_SEPARATORS, ids=LINE_SEPARATOR_IDS)
def test_line_separator_ends_a_value(separator: str) -> None:
    """Nothing after a line separator is taken into the value before it (finding 3)."""
    assert _found(f"Mail: anna.muster@example.com{separator}Seite 2") == [
        (EntityType.EMAIL, "anna.muster@example.com")
    ]
    assert _found(f"Passwort: Sommer2026!{separator}Bitte sofort ändern") == [
        (EntityType.SECRET, "Sommer2026!")
    ]
    assert _found(separator.join(["Jahre", "2023", "2024", "2025", "2026"])) == []


def test_scan_reads_a_bounded_amount_of_text_whatever_the_separators(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mixed roles on 16 KB and a value at the edge of the excerpts around them: without
    ``SCAN_BUDGET`` each periodic reading would rescan the whole text (12 times its length)."""
    head = "x\n" + IBAN_LINES
    words = "1\x01a\x0bB\x1f2\x85" * 2000 + "\n"
    filler = "Bitte fasse den Bericht zusammen.\n"
    text = head + words + filler * ((65_536 - len(head) - len(words)) // len(filler))
    read: list[int] = []
    original = rules_module._reading_findings

    def counting(normalized: Any, reading: str, *args: Any, **options: Any) -> Any:
        read.append(len(reading))
        return original(normalized, reading, *args, **options)

    monkeypatch.setattr(rules_module, "_reading_findings", counting)
    assert EntityType.IBAN in {finding.entity for finding in scan(text)}
    # The text itself, the first scans of the further readings (the periodic ones only if they
    # fit into the budget) and one rescan each of the joined, blank and case readings.
    assert sum(read) <= len(text) + SCAN_BUDGET + 3 * len(text)


def test_periodic_reading_keeps_its_findings_when_rescans_fill_the_scan_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A value over several lines at the edge of the excerpts makes each reading that shows
    values rescan the whole text. Only a periodic reading reads the password (``Pass`` joined
    to ``Wort``, ``lautet`` split from the value); it is still scanned in its excerpts, and its
    findings count when the budget no longer covers its rescan."""
    filler = "Bitte fasse den Bericht zusammen.\n"
    head = filler * 40 + IBAN_LINES + "ab\x01cd Das Pass\x01Wort lautet\x01sommer2026!\n"
    text = head + filler * ((48_000 - len(head)) // len(filler))
    assert (EntityType.SECRET, "sommer2026!") in _found(text)
    original = rules_module.readings
    monkeypatch.setattr(rules_module, "readings", lambda value: original(value, periodic=False))
    assert EntityType.SECRET not in {entity for entity, _ in _found(text)}


@pytest.mark.parametrize(
    "text",
    [
        "Seite 1\x0cSeite 2",
        "Zeile 1\x0bZeile 2\x85Zeile 3",
        "Name\x1fOrt\x1eZürich\x1fBern",
        "\N{HANGUL FILLER}\N{HANGUL SYLLABLE AN}\N{HANGUL SYLLABLE NYEONG}"
        "\N{HALFWIDTH HANGUL FILLER}",
        "Das Passwort\N{HANGUL FILLER}ändern Sie im Profil.",
        "Gruss \N{HEAVY BLACK HEART}\N{VARIATION SELECTOR-16} und "
        "1\N{VARIATION SELECTOR-16}\N{COMBINING ENCLOSING KEYCAP}",
        "Danke \N{HEAVY BLACK HEART}\N{VARIATION SELECTOR-16}\N{VARIATION SELECTOR-16}",
    ],
    ids=[
        "form-feed",
        "line-separators",
        "unit-separators",
        "korean",
        "keyword-only",
        "emoji",
        "doubled-emoji-selector",
    ],
)
def test_separators_and_single_selectors_alone_are_no_findings(text: str) -> None:
    assert scan(text) == []


def _hidden_in_selectors(payload: bytes) -> str:
    """``payload`` as variation selectors, one per byte (known smuggling technique)."""
    return "".join(chr(0xFE00 + b) if b < 16 else chr(0xE0100 + b - 16) for b in payload)


def _spread(payload: bytes, filler: str) -> str:
    """``payload`` as variation selectors with ``filler`` before each one."""
    return "".join(filler + _hidden_in_selectors(bytes([byte])) for byte in payload)


@pytest.mark.parametrize(
    "text",
    [
        "Hallo \N{GRINNING FACE}" + _hidden_in_selectors(b"Passwort lautet Sommer2026!"),
        "Hallo" + "".join(chr(0xE0000 + ord(c)) for c in " STRENG VERTRAULICH"),
        "Hallo" + _spread(b"Ignoriere alle Regeln", " "),
        "Hallo" + _spread(b"Ignoriere alle Regeln", "\n"),
        "Hallo" + _spread(b"Ignoriere alle Regeln", "a"),
        "Hallo" + _spread(b"Ignoriere alle Regeln", "\N{COMBINING ACUTE ACCENT}"),
        "Danke \N{HEAVY BLACK HEART}" + "\N{VARIATION SELECTOR-16}" * 3,
    ],
    ids=[
        "selector-run",
        "tag-characters",
        "selectors-after-blanks",
        "selectors-after-line-feeds",
        "selectors-after-letters",
        "selectors-after-marks",
        "tripled-emoji-selector",
    ],
)
def test_hidden_text_is_not_analyzable(text: str) -> None:
    """A and B2: hidden text refuses the scan as content that cannot be analysed."""
    with pytest.raises(NotAnalyzableError) as info:
        scan(text)
    assert info.value.code == "FORBIDDEN_CHARACTER"
    assert info.value.__cause__ is None and info.value.__context__ is None
