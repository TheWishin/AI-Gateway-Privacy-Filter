"""Pipeline facade ``inspect`` (interface I-4) against fakes of scan, resolve and decide."""

from __future__ import annotations

from collections.abc import Collection, Sequence

import pytest
from gw_privacy import pipeline, resolve, rules
from gw_privacy import policy as policy_engine
from gw_privacy.pipeline import inspect
from gw_privacy.testing import FailingDetector, ScriptedDetector, StaticDetector
from gw_privacy.types import (
    PLACEHOLDER_PATTERN,
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    DetectionResult,
    DetectionStatus,
    Direction,
    EntityType,
    Finding,
    InspectionResult,
    PolicySnapshot,
    Source,
)
from hypothesis import given, settings
from hypothesis import strategies as st

from .conftest import (
    ACCESS_KEY,
    AHV,
    COMPACT_AHV,
    COMPACT_IBAN,
    IBAN,
    FakeScanner,
    fake_decide,
    fake_resolve,
    make_policy,
    names_detector,
    shape_skipping,
)

MASTER_EXAMPLE = "Bitte schreibe an Demo Person (demo@example.test)."


def _released(result: InspectionResult) -> tuple[str, ...]:
    assert result.decision is not Action.BLOCK
    assert result.block_reason is None
    assert result.transformed_texts is not None
    return result.transformed_texts


def _nonzero(result: InspectionResult) -> dict[DataClass, int]:
    return {key: value for key, value in result.category_counts.items() if value}


def test_reexports() -> None:
    assert set(pipeline.__all__) == {"check_output", "inspect", "recheck_egress"}


def test_master_example(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = inspect([MASTER_EXAMPLE], policy, names_detector("Demo Person"))
    assert _released(result) == ("Bitte schreibe an [PERSON_1] ([EMAIL_1]).",)
    assert result.decision is Action.PSEUDONYMIZE
    assert _nonzero(result) == {DataClass.PERSON: 1, DataClass.CONTACT: 1}
    assert set(result.category_counts) == set(DataClass)
    assert result.known_placeholders == {"[PERSON_1]", "[EMAIL_1]", "[REDACTED]"}
    assert result.detector == "heuristic"
    assert result.detection_complete is True


def test_collision_with_user_typed_placeholder(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    texts = ["[PERSON_1] hat geschrieben.", "Bitte antworte Anna Muster (anna@example.com)."]
    result = inspect(texts, policy, names_detector("Anna Muster", "PERSON_1"))
    assert _released(result) == (
        "[PERSON_1] hat geschrieben.",
        "Bitte antworte [PERSON_2] ([EMAIL_1]).",
    )
    assert result.known_placeholders == {"[PERSON_1]", "[PERSON_2]", "[EMAIL_1]", "[REDACTED]"}
    # The incoming placeholder is not counted as a finding (R-17-02).
    assert _nonzero(result) == {DataClass.PERSON: 1, DataClass.CONTACT: 1}


def test_same_email_twice_gets_the_same_placeholder(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    texts = ["Kopie an anna@example.com", "und nochmals an anna@example.com, b@example.org"]
    result = inspect(texts, policy, StaticDetector())
    assert _released(result) == ("Kopie an [EMAIL_1]", "und nochmals an [EMAIL_1], [EMAIL_2]")
    assert _nonzero(result) == {DataClass.CONTACT: 3}


def test_iban_is_redacted(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = inspect([f"Zahlung auf {IBAN} an a@example.com"], policy, StaticDetector())
    assert _released(result) == ("Zahlung auf [REDACTED] an [EMAIL_1]",)
    assert result.decision is Action.REDACT


def test_nothing_found_is_allowed_unchanged(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    texts = ["Fasse die Vorteile eines festen Wochenplans zusammen.", ""]
    result = inspect(texts, policy, StaticDetector())
    assert _released(result) == tuple(texts)
    assert result.decision is Action.ALLOW
    assert result.known_placeholders == {"[REDACTED]"}
    assert _nonzero(result) == {}


def test_allowed_entity_passes_recheck(scanner: FakeScanner) -> None:
    result = inspect(
        ["Gruss an Anna Muster"], make_policy(PERSON=Action.ALLOW), names_detector("Anna Muster")
    )
    assert _released(result) == ("Gruss an Anna Muster",)
    assert result.decision is Action.ALLOW
    assert _nonzero(result) == {DataClass.PERSON: 1}


def test_block_class_blocks_without_texts(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = inspect([f"Meine AHV-Nummer ist {AHV}", "a@example.com"], policy, StaticDetector())
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY
    assert result.transformed_texts is None
    assert result.known_placeholders == frozenset()
    assert _nonzero(result) == {DataClass.CH_ID: 1, DataClass.CONTACT: 1}


def test_custom_term_blocks(scanner: FakeScanner) -> None:
    policy = PolicySnapshot(
        policy_id="pol-test",
        version=4,
        entity_actions=make_policy().entity_actions,
        custom_terms=("Projekt Falke",),
    )
    result = inspect(["Stand Projekt Falke"], policy, StaticDetector())
    assert result.block_reason is BlockReason.POLICY
    assert "Falke" not in repr(result)


def test_high_risk_flag_blocks(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    detector = names_detector(flags=frozenset({DataClass.HIGH_RISK}))
    result = inspect(["Termin beim Arzt"], policy, detector)
    assert result.block_reason is BlockReason.POLICY
    assert _nonzero(result) == {DataClass.HIGH_RISK: 1}


def test_scanner_exception_blocks_with_internal_error(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # T03: an exception in the scanner never passes text through.
    scanner.error = RuntimeError("scanner failure")
    result = inspect([MASTER_EXAMPLE], policy, names_detector("Demo Person"))
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.INTERNAL_ERROR
    assert result.transformed_texts is None
    assert result.detection_complete is False
    assert result.detector == "heuristic"
    assert "Demo" not in repr(result)


def test_not_analyzable_content_is_a_policy_block(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # ADR-015 E6: content the scanner cannot analyse (hidden characters) is a decision on the
    # content, not a fault of the check; nothing is sent and nothing is counted.
    scanner.error = rules.NotAnalyzableError("FORBIDDEN_CHARACTER")
    result = inspect([MASTER_EXAMPLE], policy, names_detector("Demo Person"))
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.NOT_ANALYZABLE
    assert result.transformed_texts is None
    assert result.detection_complete is False
    assert _nonzero(result) == {}
    assert result.detector == "heuristic"


def test_technical_scan_error_stays_an_internal_error(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    scanner.error = rules.ScanError("MAPPING_INCONSISTENT")
    result = inspect([MASTER_EXAMPLE], policy, names_detector("Demo Person"))
    assert result.block_reason is BlockReason.INTERNAL_ERROR


def test_incomplete_detector_blocks(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    detector = StaticDetector(
        DetectionResult.incomplete("TIMEOUT", detector="ollama"), label="ollama"
    )
    result = inspect(["Hallo", "a@example.com"], policy, detector)
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.DETECTION_INCOMPLETE
    assert result.detection_complete is False
    assert result.detector == "ollama"
    assert _nonzero(result) == {DataClass.CONTACT: 1}


def test_incomplete_detection_blocks_even_if_decide_allows(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def lenient_decide(
        findings: Sequence[Finding],
        flags: Collection[DataClass],
        snapshot: PolicySnapshot,
        *,
        detection_complete: bool,
    ) -> Action:
        return Action.ALLOW

    monkeypatch.setattr(policy_engine, "decide", lenient_decide)
    detector = StaticDetector(DetectionResult.incomplete("SCHEMA_INVALID"))
    assert inspect(["Hallo"], policy, detector).block_reason is BlockReason.DETECTION_INCOMPLETE


def test_invalid_detector_result_counts_as_incomplete(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    beyond = StaticDetector(
        DetectionResult(
            status=DetectionStatus.COMPLETE,
            findings=(Finding(EntityType.PERSON, 0, 99, Source.MODEL),),
        )
    )
    assert inspect(["Hallo"], policy, beyond).block_reason is BlockReason.DETECTION_INCOMPLETE
    rule_claim = names_detector("Hallo", source=Source.RULE)
    assert inspect(["Hallo"], policy, rule_claim).block_reason is BlockReason.DETECTION_INCOMPLETE


def test_detector_exception_blocks(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = inspect(["Hallo"], policy, FailingDetector())
    assert result.block_reason is BlockReason.INTERNAL_ERROR
    assert result.detector == "failing"


def test_detector_gets_input_direction(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    seen: list[Direction] = []

    def script(text: str, context: ClassificationContext) -> DetectionResult:
        seen.append(context.direction)
        return DetectionResult(status=DetectionStatus.COMPLETE)

    inspect(["Hallo"], policy, ScriptedDetector(script))
    # Once for the analysis and once for the egress recheck.
    assert seen == [Direction.INPUT, Direction.INPUT]


def test_egress_recheck_failure_blocks(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    # The detector only reports a name in the transformed text (non-deterministic model).
    def script(text: str, context: ClassificationContext) -> DetectionResult:
        findings: tuple[Finding, ...] = ()
        if "[EMAIL_1]" in text:
            start = text.index("Muster")
            findings = (Finding(EntityType.PERSON, start, start + 6, Source.MODEL),)
        return DetectionResult(status=DetectionStatus.COMPLETE, findings=findings)

    result = inspect(["Muster: a@example.com"], policy, ScriptedDetector(script))
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.EGRESS_RECHECK
    assert result.transformed_texts is None


def test_decision_never_weaker_than_findings(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def lenient_decide(
        findings: Sequence[Finding],
        flags: Collection[DataClass],
        snapshot: PolicySnapshot,
        *,
        detection_complete: bool,
    ) -> Action:
        return Action.ALLOW

    monkeypatch.setattr(policy_engine, "decide", lenient_decide)
    result = inspect(["Kopie an a@example.com"], policy, StaticDetector())
    assert result.decision is Action.PSEUDONYMIZE
    assert _released(result) == ("Kopie an [EMAIL_1]",)
    blocked = inspect([f"AHV {AHV}"], policy, StaticDetector())
    assert blocked.block_reason is BlockReason.POLICY


def test_resolution_that_drops_a_finding_blocks(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def dropping_resolve(findings: Sequence[Finding], snapshot: PolicySnapshot) -> list[Finding]:
        return [item for item in findings if item.entity is not EntityType.EMAIL]

    monkeypatch.setattr(resolve, "resolve_overlaps", dropping_resolve)
    result = inspect(["Kopie an a@example.com"], policy, StaticDetector())
    assert result.block_reason is BlockReason.INTERNAL_ERROR


def test_resolution_that_weakens_a_finding_blocks(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def weakening_resolve(findings: Sequence[Finding], snapshot: PolicySnapshot) -> list[Finding]:
        return [Finding(EntityType.PERSON, item.start, item.end, item.source) for item in findings]

    monkeypatch.setattr(resolve, "resolve_overlaps", weakening_resolve)
    result = inspect([f"IBAN {IBAN}"], policy, StaticDetector())
    assert result.block_reason is BlockReason.INTERNAL_ERROR


def test_unimplemented_dependency_blocks(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    def stub(*args: object, **kwargs: object) -> Action:
        raise NotImplementedError("D1-04")

    monkeypatch.setattr(policy_engine, "decide", stub)
    assert inspect(["Hallo"], policy, StaticDetector()).block_reason is BlockReason.INTERNAL_ERROR


def test_overlapping_findings_are_merged_before_transformation(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    # The heuristic marks the local part of the e-mail as a name; the rule finding wins.
    text = "Kopie an anna.muster@example.com"
    result = inspect([text], policy, names_detector("anna.muster"))
    assert _released(result) == ("Kopie an [EMAIL_1]",)
    assert _nonzero(result) == {DataClass.CONTACT: 1}


def test_single_string_instead_of_texts_blocks(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    result = inspect("a@example.com", policy, StaticDetector())
    assert result.block_reason is BlockReason.INTERNAL_ERROR
    assert scanner.calls == []


def test_consecutive_calls_share_no_numbering_or_state(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    first = inspect(["Kopie an a@example.com, b@example.com"], policy, StaticDetector())
    second = inspect(["Kopie an c@example.com"], policy, StaticDetector())
    assert _released(first) == ("Kopie an [EMAIL_1], [EMAIL_2]",)
    assert _released(second) == ("Kopie an [EMAIL_1]",)
    assert second.known_placeholders == {"[EMAIL_1]", "[REDACTED]"}
    third = inspect(["Kopie an b@example.com"], policy, StaticDetector())
    assert _released(third) == ("Kopie an [EMAIL_1]",)


def test_repr_hides_texts_and_placeholders(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    result = inspect([MASTER_EXAMPLE], policy, names_detector("Demo Person"))
    text = repr(result)
    assert "Demo" not in text
    assert "demo@" not in text
    assert "PERSON_1" not in text
    assert "EMAIL_1" not in text


def test_policy_block_wins_over_incomplete_detection(
    scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    detector = StaticDetector(DetectionResult.incomplete("TIMEOUT"))
    result = inspect([f"AHV {AHV}"], policy, detector)
    assert result.block_reason is BlockReason.POLICY
    assert result.detection_complete is False


#: Placeholder-shaped tokens with a label the gateway never issues, around a sensitive value.
_FORGED = [
    (f"[{COMPACT_IBAN}_1]", COMPACT_IBAN, Action.REDACT),
    (f"[IBAN_{COMPACT_IBAN}_1]", COMPACT_IBAN, Action.REDACT),
    (f"[AHV{COMPACT_AHV}_1]", COMPACT_AHV, Action.BLOCK),
    (f"[{ACCESS_KEY}_1]", ACCESS_KEY, Action.BLOCK),
    (f"[SECRET_{ACCESS_KEY}_2]", ACCESS_KEY, Action.BLOCK),
]


@pytest.mark.parametrize(
    ("token", "value", "action"), _FORGED, ids=["iban", "iban-label", "ahv", "key", "key-label"]
)
def test_forged_placeholder_does_not_hide_a_value(
    scanner: FakeScanner, policy: PolicySnapshot, token: str, value: str, action: Action
) -> None:
    # Brackets hide nothing: only issuable placeholders are incoming placeholders (R-17-02).
    assert PLACEHOLDER_PATTERN.fullmatch(token) is not None
    plain = inspect([f"Wert {value} bitte"], policy, StaticDetector())
    result = inspect([f"Wert {token} bitte"], policy, StaticDetector())
    assert plain.decision is action
    assert result.decision is action
    assert token not in result.known_placeholders
    if action is Action.BLOCK:
        assert result.block_reason is BlockReason.POLICY
        assert result.transformed_texts is None
    else:
        (sent,) = _released(result)
        assert value not in sent
        assert sent == f"Wert {token.replace(value, '[REDACTED]')} bitte"
        assert result.known_placeholders == {"[REDACTED]"}


def test_forged_placeholder_with_custom_term_blocks(scanner: FakeScanner) -> None:
    policy = PolicySnapshot(
        policy_id="pol-test",
        version=5,
        entity_actions=make_policy().entity_actions,
        custom_terms=("Falke",),
    )
    result = inspect(["Stand [PROJEKT_FALKE_2]"], policy, StaticDetector())
    assert result.block_reason is BlockReason.POLICY


def test_scanner_that_skips_placeholder_shapes_still_sees_forged_content(
    monkeypatch: pytest.MonkeyPatch, scanner: FakeScanner, policy: PolicySnapshot
) -> None:
    monkeypatch.setattr(rules, "scan", shape_skipping(scanner))
    result = inspect([f"Konto [{COMPACT_IBAN}_1] bitte"], policy, StaticDetector())
    assert _released(result) == ("Konto [[REDACTED]_1] bitte",)
    blocked = inspect([f"AHV [AHV{COMPACT_AHV}_1]"], policy, StaticDetector())
    assert blocked.block_reason is BlockReason.POLICY


def test_unknown_label_is_ordinary_text(scanner: FakeScanner, policy: PolicySnapshot) -> None:
    texts = ["Siehe [ANHANG_1] und [PERSONX_1] von Anna Muster", "[HIGH_RISK_1] [IP_2]"]
    result = inspect(texts, policy, names_detector("Anna Muster"))
    # Unknown labels reserve no number and are not known; issuable labels are (R-17-02).
    assert _released(result) == ("Siehe [ANHANG_1] und [PERSONX_1] von [PERSON_1]", texts[1])
    assert result.known_placeholders == {"[PERSON_1]", "[HIGH_RISK_1]", "[IP_2]", "[REDACTED]"}
    assert _nonzero(result) == {DataClass.PERSON: 1}


_WORDS = ["Termin", "morgen", "Bericht", "bitte", "senden", "an", "und", "Gruss"]
_EMAILS = ["anna@example.com", "beat.muster@example.org", "lea@example.net"]
_NAMES = ["Anna Muster", "Lea Brunner", "Noah Meier"]


@settings(deadline=None, derandomize=True, max_examples=100)
@given(
    st.lists(
        st.lists(
            st.sampled_from(_WORDS + _EMAILS + _NAMES + ["[PERSON_1]", "[EMAIL_2]"]), max_size=10
        ),
        min_size=1,
        max_size=4,
    )
)
def test_property_no_original_reaches_the_payload(parts: list[list[str]]) -> None:
    texts = [" ".join(words) for words in parts]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rules, "scan", FakeScanner())
        patch.setattr(resolve, "resolve_overlaps", fake_resolve)
        patch.setattr(policy_engine, "decide", fake_decide)
        result = inspect(texts, make_policy(), names_detector(*_NAMES))
    sent = _released(result)
    assert len(sent) == len(texts)
    for text in sent:
        for value in _EMAILS + _NAMES:
            assert value not in text
        assert {match.group(0) for match in PLACEHOLDER_PATTERN.finditer(text)} <= (
            result.known_placeholders
        )
    # Incoming placeholders stay unchanged and their numbers are never issued again (R-17-02).
    for token in ("[PERSON_1]", "[EMAIL_2]"):
        if any(token in text for text in texts):
            assert sum(t.count(token) for t in sent) == sum(t.count(token) for t in texts)
