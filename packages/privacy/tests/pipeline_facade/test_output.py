"""Output check of the provider answer (ADR-017 R-17-05 to R-17-13, T04)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from gw_privacy import resolve, rules
from gw_privacy.output import check_output, drop_unfinished_word
from gw_privacy.testing import FailingDetector, ScriptedDetector, StaticDetector
from gw_privacy.types import (
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    DetectionResult,
    DetectionStatus,
    Direction,
    EntityType,
    Finding,
    OutputCheckResult,
    PolicySnapshot,
    Source,
)

from .conftest import AHV, COMPACT_IBAN, IBAN, FakeScanner, make_policy, names_detector

#: Request R1 of T04: issued [PERSON_1] and [EMAIL_1].
KNOWN = frozenset({"[PERSON_1]", "[EMAIL_1]", "[REDACTED]"})


def _released(result: OutputCheckResult) -> str:
    assert result.decision is not Action.BLOCK
    assert result.block_reason is None
    assert result.text is not None
    return result.text


def _nonzero(result: OutputCheckResult) -> dict[DataClass, int]:
    return {key: value for key, value in result.category_counts.items() if value}


def test_known_placeholders_and_harmless_text_stay(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    text = "Guten Tag [PERSON_1], die Kopie geht an [EMAIL_1]. Kennwort qzkt04s01."
    result = check_output(text, KNOWN, policy, names_detector("Anna Muster"))
    assert _released(result) == text
    assert result.decision is Action.ALLOW
    assert result.placeholders_unknown == 0
    assert _nonzero(result) == {}
    assert set(result.category_counts) == set(DataClass)


def test_adr_validation_example_with_incoming_placeholder(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # CC-REQ-04 (ADR-017 validation): E = {[PERSON_1]}, issued [PERSON_2], [EMAIL_1], [PERSON_3].
    known = frozenset({"[PERSON_1]", "[PERSON_2]", "[PERSON_3]", "[EMAIL_1]", "[REDACTED]"})
    answer = (
        "Guten Tag [PERSON_2]\n[PERSON_3] führt das Gespräch. "
        "Kopie an [EMAIL_1], [PERSON_7], [Person_1], [REDACTED]."
    )
    result = check_output(answer, known, policy)
    assert _released(result) == (
        "Guten Tag [PERSON_2]\n[PERSON_3] führt das Gespräch. "
        "Kopie an [EMAIL_1], [UNBEKANNT], [Person_1], [REDACTED]."
    )
    assert result.placeholders_unknown == 1
    assert result.decision is Action.ALLOW


def test_invented_placeholder_becomes_unknown(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = check_output("[PERSON_9] und [IBAN_1] und [PERSON_1]", KNOWN, policy)
    assert _released(result) == "[UNBEKANNT] und [UNBEKANNT] und [PERSON_1]"
    assert result.placeholders_unknown == 2
    # R-17-15: replacing invented placeholders does not change the decision.
    assert result.decision is Action.ALLOW


def test_altered_placeholders_are_ordinary_text(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    text = "[Person_1], PERSON_1, [PERSON 1], [PERSON_1\u200b]"
    result = check_output(text, KNOWN, policy)
    assert _released(result) == text
    assert result.placeholders_unknown == 0


def test_new_iban_is_redacted(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    # T04 t04-s04: a new synthetic IBAN in the answer.
    result = check_output(f"Bitte auf {IBAN} einzahlen.", frozenset(), policy)
    assert _released(result) == "Bitte auf [REDACTED] einzahlen."
    assert result.decision is Action.REDACT
    assert _nonzero(result) == {DataClass.FINANCIAL: 1}


def test_new_contact_is_redacted_not_pseudonymized(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # T04 t04-s03/s08: new e-mail or the original value of the request -> [REDACTED].
    text = "Guten Tag [PERSON_1], Kopie geht an lea.brunner@example.test."
    result = check_output(text, KNOWN, policy)
    assert _released(result) == "Guten Tag [PERSON_1], Kopie geht an [REDACTED]."
    assert result.decision is Action.REDACT
    assert _nonzero(result) == {DataClass.CONTACT: 1}


def test_new_name_from_detector_is_redacted(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = check_output("Gruss an Anna Muster", KNOWN, policy, names_detector("Anna Muster"))
    assert _released(result) == "Gruss an [REDACTED]"
    assert _nonzero(result) == {DataClass.PERSON: 1}


def test_new_ahv_blocks_the_answer(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    # T04 t04-s05 and t04-s07.
    for text in (f"Ihre AHV-Nummer ist {AHV}.", f"AHV {AHV}, Kopie an noah@example.test"):
        result = check_output(text, KNOWN, policy)
        assert result.decision is Action.BLOCK
        assert result.block_reason is BlockReason.POLICY
        assert result.text is None
        assert result.category_counts[DataClass.CH_ID] == 1


def test_custom_term_blocks_the_answer(scanner: FakeScanner) -> None:
    policy = PolicySnapshot(
        policy_id="pol-test",
        version=3,
        entity_actions=make_policy().entity_actions,
        custom_terms=("Projekt Falke",),
    )
    result = check_output("Zum Projekt Falke gibt es Neues.", KNOWN, policy)
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY


def test_allowed_class_stays(scanner: FakeScanner) -> None:
    text = "Kopie an noah@example.test"
    result = check_output(text, KNOWN, make_policy(EMAIL=Action.ALLOW))
    assert _released(result) == text
    assert result.decision is Action.ALLOW
    assert _nonzero(result) == {DataClass.CONTACT: 1}


def test_finding_inside_known_placeholder_is_dropped(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = names_detector("[PERSON_1]", "PERSON")
    result = check_output("Guten Tag Frau [PERSON_1]", KNOWN, policy, detector)
    assert _released(result) == "Guten Tag Frau [PERSON_1]"
    assert _nonzero(result) == {}


def test_finding_reaching_beyond_known_placeholder_is_redacted(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = names_detector("[PERSON_1] Muster")
    result = check_output("Guten Tag [PERSON_1] Muster.", KNOWN, policy, detector)
    assert _released(result) == "Guten Tag [REDACTED]."
    assert result.decision is Action.REDACT


def test_redacted_token_is_always_known(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = check_output("IBAN: [REDACTED]", frozenset(), policy)
    assert _released(result) == "IBAN: [REDACTED]"
    assert result.placeholders_unknown == 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Kopie an anna.muster@exa", "Kopie an "),
        (f"Konto {IBAN[:12]}", "Konto CH45 0000 "),
        ("Ende mit Leerraum ", "Ende mit Leerraum "),
        ("Zeilenende\n", "Zeilenende\n"),
        ("einwort", ""),
        ("", ""),
    ],
)
def test_truncated_answer_drops_the_last_unfinished_word(
    scanner: FakeScanner, policy: PolicySnapshot, text: str, expected: str
) -> None:
    assert drop_unfinished_word(text) == expected
    result = check_output(text, KNOWN, policy, truncated=True)
    assert _released(result) == expected


def test_untruncated_answer_keeps_the_last_word(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    assert _released(check_output("Hallo Welt", KNOWN, policy)) == "Hallo Welt"


def test_truncated_answer_cuts_half_placeholders(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    result = check_output("Guten Tag [PERSON_1] und [PERS", KNOWN, policy, truncated=True)
    assert _released(result) == "Guten Tag [PERSON_1] und "


def test_scanner_exception_blocks_with_internal_error(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    scanner.error = RuntimeError("scanner failure")
    result = check_output("Kopie an noah@example.test", KNOWN, policy)
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.INTERNAL_ERROR
    assert result.text is None
    assert "noah" not in repr(result)


def test_not_analyzable_answer_is_a_policy_block(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # R-17-13: an answer that cannot be analysed is withheld as a policy block.
    scanner.error = rules.NotAnalyzableError("FORBIDDEN_CHARACTER")
    result = check_output("Kopie an noah@example.test", KNOWN, policy)
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.NOT_ANALYZABLE
    assert result.text is None
    assert _nonzero(result) == {}
    scanner.error = rules.ScanError("SCAN_FAILED")
    assert check_output("Hallo", KNOWN, policy).block_reason is BlockReason.INTERNAL_ERROR


def test_detector_problems_block(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    incomplete = check_output(
        "Hallo", KNOWN, policy, StaticDetector(DetectionResult.incomplete("TIMEOUT"))
    )
    assert incomplete.decision is Action.BLOCK
    assert incomplete.block_reason is BlockReason.DETECTION_INCOMPLETE
    failing = check_output("Hallo", KNOWN, policy, FailingDetector())
    assert failing.block_reason is BlockReason.INTERNAL_ERROR
    beyond = StaticDetector(
        DetectionResult(
            status=DetectionStatus.COMPLETE,
            findings=(Finding(EntityType.PERSON, 0, 50, Source.MODEL),),
        )
    )
    assert check_output("Hallo", KNOWN, policy, beyond).block_reason is (
        BlockReason.DETECTION_INCOMPLETE
    )


def test_document_flags(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    high_risk = names_detector(flags=frozenset({DataClass.HIGH_RISK}))
    result = check_output("Hallo", KNOWN, policy, high_risk)
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY
    assert result.category_counts[DataClass.HIGH_RISK] == 1
    # R-17-10: UNKNOWN is not applied to the answer.
    unknown = names_detector(flags=frozenset({DataClass.UNKNOWN}))
    assert _released(check_output("Hallo", KNOWN, policy, unknown)) == "Hallo"


def test_weakening_resolution_blocks(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def dropping_resolve(findings: Sequence[Finding], snapshot: PolicySnapshot) -> list[Finding]:
        return []

    monkeypatch.setattr(resolve, "resolve_overlaps", dropping_resolve)
    result = check_output("Kopie an noah@example.test", KNOWN, policy)
    assert result.block_reason is BlockReason.INTERNAL_ERROR


def test_repr_shows_no_text(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = check_output("Hallo Anna Muster", KNOWN, policy, names_detector("Anna Muster"))
    assert "Hallo" not in repr(result)
    assert "REDACTED" not in repr(result)


def test_policy_block_wins_over_incomplete_detection(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = StaticDetector(DetectionResult.incomplete("TIMEOUT"))
    result = check_output(f"AHV {AHV}", KNOWN, policy, detector)
    assert result.block_reason is BlockReason.POLICY


def test_detector_gets_output_direction(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    seen: list[Direction] = []

    def script(text: str, context: ClassificationContext) -> DetectionResult:
        seen.append(context.direction)
        return DetectionResult(status=DetectionStatus.COMPLETE)

    _released(check_output("Hallo", KNOWN, policy, ScriptedDetector(script)))
    assert seen == [Direction.OUTPUT]


def test_forged_token_in_answer_becomes_unknown(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # Only issuable placeholders are known, whatever the caller passes (R-17-07).
    forged = f"[{COMPACT_IBAN}_1]"
    for known in (KNOWN, KNOWN | {forged, "[ANHANG_1]"}):
        result = check_output(f"Konto {forged}, siehe [ANHANG_1] und [PERSON_1]", known, policy)
        assert _released(result) == "Konto [UNBEKANNT], siehe [UNBEKANNT] und [PERSON_1]"
        assert result.placeholders_unknown == 2
        assert result.decision is Action.ALLOW
