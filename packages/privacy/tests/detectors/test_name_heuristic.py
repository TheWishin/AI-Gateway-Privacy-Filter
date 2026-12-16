"""Tests of the name heuristic (D1-06). Only synthetic names."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from gw_privacy import heuristics
from gw_privacy.heuristics import RECOGNIZER_ID, HeuristicDetector
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import (
    Certainty,
    ClassificationContext,
    DetectionStatus,
    EntityType,
    Source,
)
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

DEMO_SCENARIOS = Path(__file__).resolve().parents[4] / "tests/fixtures/demo/scenarios.json"
ZWSP = chr(0x200B)
SHARP_S = chr(0xDF)  # built at runtime: the repository spells "ss"


def _scenarios() -> list[dict[str, Any]]:
    scenarios: list[dict[str, Any]] = json.loads(DEMO_SCENARIOS.read_text(encoding="utf-8"))
    for scenario in scenarios:
        scenario.setdefault("input", "".join(scenario.get("input_parts", [])))
    return scenarios


def _names(text: str, context: ClassificationContext | None = None) -> list[str]:
    result = HeuristicDetector().classify(text, context or ClassificationContext())
    assert result.status is DetectionStatus.COMPLETE
    return [text[finding.start : finding.end] for finding in result.findings]


def test_detector_satisfies_the_port() -> None:
    detector = HeuristicDetector()
    assert isinstance(detector, LocalClassifier)
    assert detector.label == "heuristic"


def test_findings_are_heuristic_person_findings(context: ClassificationContext) -> None:
    result = HeuristicDetector().classify("Bitte an Frau Anna Muster senden.", context)
    assert result.status is DetectionStatus.COMPLETE
    assert result.detector == "heuristic"
    assert result.flags == frozenset()
    (finding,) = result.findings
    assert finding.entity is EntityType.PERSON
    assert finding.source is Source.HEURISTIC
    assert finding.certainty is Certainty.HEURISTIC
    assert finding.recognizer == RECOGNIZER_ID
    assert (finding.start, finding.end) == (14, 25)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # rule 1: salutation and titles, salutation outside the span
        ("Bitte schreibe an Frau Anna Beispiel.", ["Anna Beispiel"]),
        ("Herr Dr. med. Hans Muster kommt.", ["Hans Muster"]),
        ("Sehr geehrter Herr Professor Muster", ["Muster"]),
        ("Hr. Muster und Fr. Beispiel", ["Muster", "Beispiel"]),
        ("Bitte informieren Sie Frau van der Berg-Meier, danke.", ["van der Berg-Meier"]),
        ("Frau K. Muster hat angerufen.", ["K. Muster"]),
        ("RÜCKRUF AN HERR PETER MUSTER.", ["PETER MUSTER"]),
        ("Veuillez appeler Mme Camille Dubois.", ["Camille Dubois"]),
        ("Il Dott. Marco De Luca firma domani.", ["Marco De Luca"]),
        ("L'Avv. Bernasconi arriva alle nove.", ["Bernasconi"]),
        ("La Sig.ra Giulia Bernasconi ha chiamato.", ["Giulia Bernasconi"]),
        ("Dr. Oliver J. Smith will chair the meeting.", ["Oliver J. Smith"]),
        ("Mr Baker's assistant confirmed.", ["Baker"]),
        ("Herr D'Angelo ist da.", ["D'Angelo"]),
        # rule 2: listed first name and surname
        ("Die Sitzung mit Sabine Meier-Keller findet statt.", ["Sabine Meier-Keller"]),
        ("Luzia von Allmen hat unterschrieben.", ["Luzia von Allmen"]),
        ("Hans Peter Muster ruft an.", ["Hans Peter Muster"]),
        ("Anna-Lena Muster ruft an.", ["Anna-Lena Muster"]),
        ("Le rapport d'Élodie Favre est arrivé.", ["Élodie Favre"]),
        # rule 3: greeting or thanks and listed first name
        ("Hallo Peter, wie geht es?", ["Peter"]),
        ("Merci Camille!", ["Camille"]),
        ("Danke Daniel Brunner.", ["Daniel Brunner"]),
        ("Bonjour Madame Dubois", ["Dubois"]),
        # rule 4: closing formula and name line
        ("Freundliche Grüsse\nAnna Muster\nMuster AG", ["Anna Muster"]),
        ("Liebe Grüsse, Ihre Anna", ["Anna"]),
        ("Freundliche Grü" + SHARP_S + "e\nNina Keller", ["Nina Keller"]),
        ("Best regards,\nEmily Carter", ["Emily Carter"]),
        ("Meilleures salutations\nCamille Dubois", ["Camille Dubois"]),
        ("Gruss Martina", ["Martina"]),
        # several findings, each span once
        (
            "Herr Peter Muster ruft an. Danach schreibt Herr Peter Muster.",
            ["Peter Muster", "Peter Muster"],
        ),
    ],
)
def test_detects_names(text: str, expected: list[str]) -> None:
    assert _names(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Neue Rechnung von der Firma Muster AG.",
        "Sehr geehrte Damen und Herren",
        "Liebe Kolleginnen und Kollegen",
        "Am Montag, 3. März, kommt der Bericht.",
        "Im April und Mai ist das Büro geschlossen.",
        "Die Offerte liegt bei. Bitte prüfen Sie die Unterlagen.",
        "Neue Mitarbeiterin Bescheid geben.",
        "STRENG VERTRAULICH: Der Entwurf darf nicht weitergegeben werden.",
        "Der Server antwortet seit heute Morgen nicht.",
        "Frau Doktor, bitte kommen Sie.",
        "Herr Kollege, danke.",
        "Freundliche Grüsse\nIhr Support-Team",
        "Freundliche Grüsse\nDie Buchhaltung",
        "Hallo Team, hallo zusammen",
        "Dear Sir or Madam",
        "Am Montag kommt Anna.",
        "ANNA MUSTER",
        "frau anna muster",
        "Grüsse aus Bern",
    ],
)
def test_no_false_positives(text: str) -> None:
    assert _names(text) == []


@pytest.mark.parametrize(
    "text",
    [
        "Frau [PERSON_1] hat geschrieben.",
        "Herr [REDACTED] hat geschrieben.",
        "Schreiben Sie an anna.muster@example.com wegen der Rechnung.",
        "Schreiben Sie an Anna.Muster@example.org bitte.",
        "Kontakt: Frau anna.muster@example.net",
        "Siehe https://example.com/Anna/Muster",
        "Herr Muster2 und Frau Anna_Muster",
        "Schreiben Sie an max.mu" + ZWSP + "ster@example.com wegen der Rechnung.",
    ],
)
def test_never_matches_inside_placeholders_or_addresses(text: str) -> None:
    assert _names(text) == []


def test_placeholder_next_to_a_real_name() -> None:
    text = "Frau [PERSON_1] hat geschrieben. Bitte antworte an Herr Max Beispiel."
    assert _names(text) == ["Max Beispiel"]


def test_spans_refer_to_the_original_text() -> None:
    text = "Bitte an Frau Mu" + ZWSP + "ster senden."
    result = HeuristicDetector().classify(text, ClassificationContext())
    (finding,) = result.findings
    assert text[finding.start : finding.end] == "Mu" + ZWSP + "ster"
    fullwidth = "Ｍｓ Ｅｍｍａ Ｂａｋｅｒ approved."
    assert _names(fullwidth) == ["Ｅｍｍａ Ｂａｋｅｒ"]


#: Invisible characters inside a name (ADR-015 N2): control characters, Hangul fillers,
#: variation selectors, combining grapheme joiner. The normalizer removes them; a white space
#: separator such as U+001F is joined by a further reading of the text.
HIDDEN = (
    "\x00",
    "\x1f",
    "\x90",
    "\N{HANGUL FILLER}",
    "\N{HALFWIDTH HANGUL FILLER}",
    "\N{VARIATION SELECTOR-16}",
    chr(0xE0100),
    "\N{COMBINING GRAPHEME JOINER}",
)


@pytest.mark.parametrize("hidden", HIDDEN, ids=lambda char: f"U+{ord(char):04X}")
def test_invisible_character_does_not_split_a_name(hidden: str) -> None:
    assert _names(f"Bitte an Frau Mu{hidden}ster senden.") == [f"Mu{hidden}ster"]
    assert _names(f"Bitte schreibe An{hidden}na Muster.") == [f"An{hidden}na Muster"]


@pytest.mark.parametrize(
    "separator",
    ["\x0b", "\x1f", "\x85", "\N{HANGUL FILLER}", "\N{HALFWIDTH HANGUL FILLER}"],
    ids=lambda char: f"U+{ord(char):04X}",
)
def test_separator_between_two_names_reads_as_a_blank(separator: str) -> None:
    assert _names(f"Bitte schreibe an Anna{separator}Muster wegen des Termins.") == [
        f"Anna{separator}Muster"
    ]
    assert _names(f"Bitte an Frau{separator}Muster senden.") == ["Muster"]


@pytest.mark.parametrize(
    "separator", ["\x0b", "\x0c", "\x85"], ids=lambda char: f"U+{ord(char):04X}"
)
def test_line_separator_ends_a_name(separator: str) -> None:
    """The word after a vertical tab, form feed or NEL is not taken into the name, as before
    ADR-015 N2 was extended (review of PR #31). U+001C-001F read as blanks there."""
    assert _names(f"Frau Meier{separator}Seite 2") == ["Meier"]
    assert _names(f"Termin mit Herrn Keller{separator}Raum 4") == ["Keller"]


def test_separators_alone_create_no_name() -> None:
    assert _names("Seite\x0cZwei und Name\x1fOrt\x1eZürich") == []
    assert _names("Projekt\N{HANGUL FILLER}Plan und Version\x85Zwei") == []


def _demo_cases() -> list[Any]:
    return [pytest.param(scenario, id=scenario["id"]) for scenario in _scenarios()]


@pytest.mark.parametrize("scenario", _demo_cases())
def test_demo_scenarios(scenario: dict[str, Any]) -> None:
    """Every PERSON expected by the demo is found; no PERSON elsewhere."""
    names = _names(scenario["input"])
    assert len(names) == scenario["expected_categories"].get("PERSON", 0)
    transformed = scenario.get("expected_transformed")
    if names and transformed is not None:
        assert transformed.count("[PERSON_") >= 1


def test_fault_is_incomplete_without_content(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(text: str) -> tuple[()]:
        raise RuntimeError(text)

    monkeypatch.setattr(heuristics, "_detect", boom)
    result = HeuristicDetector().classify("Frau Anna Muster", ClassificationContext())
    assert result.status is DetectionStatus.INCOMPLETE
    assert result.reason == "HEURISTIC_FAULT"
    assert "Muster" not in repr(result)


def test_linear_time_on_64_kib() -> None:
    adversarial = [
        ("Herr Frau Dr. Prof. von der " * 3000)[:65536],
        ("Anna Hans Peter Maria " * 4000)[:65536],
        ("Hallo Gruss, " * 6000)[:65536],
        "A" * 65536,
        ("Ab-" * 30000)[:65536],
    ]
    detector = HeuristicDetector()
    for text in adversarial:
        started = time.perf_counter()
        result = detector.classify(text, ClassificationContext())
        assert time.perf_counter() - started < 2.0
        assert result.status is DetectionStatus.COMPLETE


_NAMEISH = st.lists(
    st.sampled_from(
        [
            *"AaBcdeHMnrsuFKLPtüé .,;:-'\n@[]_0",
            "Herr ",
            "Frau ",
            "Anna ",
            ZWSP,
            "Ｍ",
            "\x1f",
            "\N{HANGUL FILLER}",
            "\N{VARIATION SELECTOR-16}",
        ]
    ),
    max_size=40,
).map("".join)


@settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.one_of(st.text(max_size=120), _NAMEISH))
def test_any_text_gives_valid_disjoint_spans(text: str) -> None:
    result = HeuristicDetector().classify(text, ClassificationContext())
    assert result.status is DetectionStatus.COMPLETE
    assert result.flags == frozenset()
    previous_end = 0
    for finding in result.findings:
        assert previous_end <= finding.start < finding.end <= len(text)
        previous_end = finding.end
        value = text[finding.start : finding.end]
        assert not any(char in "@[]_" or char.isdigit() for char in value)
        assert value == value.strip()
