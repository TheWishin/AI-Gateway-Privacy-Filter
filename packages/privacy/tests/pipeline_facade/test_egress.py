"""Egress recheck on the exact payload texts (INV-06)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from gw_privacy import rules
from gw_privacy.egress import recheck_egress
from gw_privacy.testing import FailingDetector, StaticDetector
from gw_privacy.types import (
    Action,
    DataClass,
    DetectionResult,
    DetectionStatus,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
)

from .conftest import (
    ACCESS_KEY,
    AHV,
    COMPACT_IBAN,
    IBAN,
    FakeScanner,
    make_policy,
    names_detector,
    shape_skipping,
)

KNOWN = frozenset({"[PERSON_1]", "[EMAIL_1]", "[REDACTED]"})


def test_clean_payload_with_known_placeholders_is_allowed(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    texts = ["Bitte schreibe an [PERSON_1] ([EMAIL_1]).", "IBAN [REDACTED]"]
    assert recheck_egress(texts, KNOWN, policy) is Action.ALLOW
    assert len(scanner.calls) == 2


def test_remaining_finding_blocks(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    assert recheck_egress(["[PERSON_1] (anna@example.com)"], KNOWN, policy) is Action.BLOCK
    assert recheck_egress([f"IBAN {IBAN}"], KNOWN, policy) is Action.BLOCK
    assert recheck_egress([f"AHV {AHV}"], KNOWN, policy) is Action.BLOCK


def test_every_text_is_checked(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    texts = ["harmlos", "auch harmlos", "a@example.com"]
    assert recheck_egress(texts, KNOWN, policy) is Action.BLOCK


def test_detector_finding_inside_known_placeholder_is_ignored(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = names_detector("[PERSON_1]", "PERSON_1", "REDACTED")
    texts = ["Sehr geehrte Frau [PERSON_1]", "[REDACTED]"]
    assert recheck_egress(texts, KNOWN, policy, detector) is Action.ALLOW


def test_finding_inside_unknown_placeholder_blocks(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = names_detector("[PERSON_2]")
    assert recheck_egress(["Frau [PERSON_2]"], KNOWN, policy, detector) is Action.BLOCK


def test_finding_reaching_beyond_a_placeholder_blocks(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = names_detector("[PERSON_1] Muster")
    assert recheck_egress(["Frau [PERSON_1] Muster"], KNOWN, policy, detector) is Action.BLOCK


def test_allowed_entity_does_not_block(scanner: FakeScanner) -> None:
    policy = make_policy(PERSON=Action.ALLOW)
    detector = names_detector("Anna Muster")
    assert recheck_egress(["Anna Muster"], KNOWN, policy, detector) is Action.ALLOW


def test_redacted_token_is_always_known(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    detector = names_detector("[REDACTED]")
    assert recheck_egress(["[REDACTED]"], frozenset(), policy, detector) is Action.ALLOW


def test_custom_terms_are_rechecked(scanner: FakeScanner) -> None:
    policy = PolicySnapshot(
        policy_id="pol-test",
        version=2,
        entity_actions=make_policy().entity_actions,
        custom_terms=("Projekt Falke",),
    )
    assert recheck_egress(["Stand projekt falke"], KNOWN, policy) is Action.BLOCK


def test_scanner_error_blocks(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    scanner.error = RuntimeError("scanner failure")
    assert recheck_egress(["harmlos"], KNOWN, policy) is Action.BLOCK


def test_detector_problems_block(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    incomplete = StaticDetector(DetectionResult.incomplete("TIMEOUT"))
    assert recheck_egress(["harmlos"], KNOWN, policy, incomplete) is Action.BLOCK
    assert recheck_egress(["harmlos"], KNOWN, policy, FailingDetector()) is Action.BLOCK
    rule_claim = names_detector("harmlos", source=Source.RULE)
    assert recheck_egress(["harmlos"], KNOWN, policy, rule_claim) is Action.BLOCK
    beyond = StaticDetector(
        DetectionResult(
            status=DetectionStatus.COMPLETE,
            findings=(Finding(EntityType.PERSON, 0, 99, Source.MODEL),),
        )
    )
    assert recheck_egress(["harmlos"], KNOWN, policy, beyond) is Action.BLOCK


def test_document_flags_block_unless_allowed(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    high_risk = names_detector(flags=frozenset({DataClass.HIGH_RISK}))
    assert recheck_egress(["harmlos"], KNOWN, policy, high_risk) is Action.BLOCK
    unknown = names_detector(flags=frozenset({DataClass.UNKNOWN}))
    assert recheck_egress(["harmlos"], KNOWN, policy, unknown) is Action.BLOCK
    person_flag = names_detector(flags=frozenset({DataClass.PERSON}))
    allowing = make_policy(PERSON=Action.ALLOW)
    assert recheck_egress(["harmlos"], KNOWN, allowing, person_flag) is Action.ALLOW


def test_scanner_finding_beyond_text_blocks(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def broken_scan(text: str, *, custom_terms: Sequence[str] = ()) -> list[Finding]:
        return [Finding(EntityType.EMAIL, 0, len(text) + 5, Source.RULE)]

    monkeypatch.setattr(rules, "scan", broken_scan)
    assert recheck_egress(["harmlos"], KNOWN, policy) is Action.BLOCK


def test_single_string_instead_of_texts_blocks(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    assert recheck_egress("a@example.com", KNOWN, policy) is Action.BLOCK
    assert scanner.calls == []


def test_forged_token_never_counts_as_known(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    # A caller cannot widen K with a token the gateway never issues.
    for forged in (f"[{COMPACT_IBAN}_1]", f"[SECRET_{ACCESS_KEY}_1]"):
        assert recheck_egress([f"Wert {forged}"], KNOWN | {forged}, policy) is Action.BLOCK


def test_forged_token_is_rechecked_with_a_scanner_that_skips_shapes(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    monkeypatch.setattr(rules, "scan", shape_skipping(scanner))
    assert recheck_egress([f"Konto [{COMPACT_IBAN}_1]"], KNOWN, policy) is Action.BLOCK
    assert recheck_egress(["Konto [REDACTED] und [PERSON_1]"], KNOWN, policy) is Action.ALLOW
