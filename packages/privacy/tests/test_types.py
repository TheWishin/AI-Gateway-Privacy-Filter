"""Tests of the frozen core types (D1-02)."""

from __future__ import annotations

import pytest
from gw_privacy.policy.defaults import (
    DEFAULT_ENTITY_ACTIONS,
    PLATFORM_MINIMUM,
    default_policy_document,
)
from gw_privacy.types import (
    ENTITY_DATA_CLASS,
    PLACEHOLDER_LABEL,
    PLACEHOLDER_PATTERN,
    Action,
    BlockReason,
    DataClass,
    DetectionResult,
    DetectionStatus,
    EntityType,
    Finding,
    InspectionResult,
    OutputCheckResult,
    PolicySnapshot,
    Source,
)


def test_action_order() -> None:
    assert Action.strongest([]) is Action.ALLOW
    assert Action.strongest([Action.PSEUDONYMIZE, Action.REDACT]) is Action.REDACT
    assert Action.strongest([Action.REDACT, Action.BLOCK, Action.ALLOW]) is Action.BLOCK
    assert Action.BLOCK.api_value == "block"


def test_every_entity_has_class_label_and_default() -> None:
    assert set(ENTITY_DATA_CLASS) == set(EntityType)
    assert set(PLACEHOLDER_LABEL) == set(EntityType)
    assert set(DEFAULT_ENTITY_ACTIONS) == set(EntityType)


def test_defaults_respect_platform_minimum() -> None:
    for entity, action in DEFAULT_ENTITY_ACTIONS.items():
        minimum = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[entity])
        if minimum is not None:
            assert action.rank >= minimum.rank


def test_default_policy_document_lists_every_entity_once() -> None:
    document = default_policy_document()
    rules = document["rules"]
    assert isinstance(rules, list)
    assert sorted(rule["entity"] for rule in rules) == sorted(e.value for e in EntityType)


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("[PERSON_1]", True),
        ("[REDACTED]", True),
        ("[IP_12]", True),
        ("[HIGH_RISK_9999]", True),
        ("[PERSON_0]", False),
        ("[PERSON_10000]", False),
        ("[Person_1]", False),
        ("[PERSON 1]", False),
        ("PERSON_1", False),
        ("[UNBEKANNT]", False),
    ],
)
def test_placeholder_grammar(text: str, match: bool) -> None:
    assert (PLACEHOLDER_PATTERN.fullmatch(text) is not None) is match


def test_finding_validation_and_class() -> None:
    finding = Finding(EntityType.IBAN, 3, 10, Source.RULE, recognizer="iban.mod97")
    assert finding.data_class is DataClass.FINANCIAL
    assert finding.length == 7
    with pytest.raises(ValueError, match="span"):
        Finding(EntityType.IBAN, 5, 5, Source.RULE)
    with pytest.raises(ValueError, match="recognizer"):
        Finding(EntityType.IBAN, 0, 1, Source.RULE, recognizer="Has Spaces")


def test_policy_snapshot_denies_by_default() -> None:
    snapshot = PolicySnapshot(policy_id="p", version=3, entity_actions={})
    assert snapshot.action_for(EntityType.EMAIL) is Action.BLOCK
    assert snapshot.action_for_class(DataClass.UNKNOWN) is Action.BLOCK
    assert snapshot.version_ref == "3"
    assert "custom_terms" not in repr(snapshot)


def test_result_invariants() -> None:
    with pytest.raises(ValueError, match="reason"):
        InspectionResult(decision=Action.BLOCK, category_counts={})
    with pytest.raises(ValueError, match="texts"):
        InspectionResult(decision=Action.ALLOW, category_counts={})
    with pytest.raises(ValueError, match="pseudonymize"):
        OutputCheckResult(decision=Action.PSEUDONYMIZE, text="x")
    with pytest.raises(ValueError, match="reason"):
        DetectionResult(status=DetectionStatus.INCOMPLETE)
    blocked = InspectionResult(
        decision=Action.BLOCK, category_counts={}, block_reason=BlockReason.POLICY
    )
    assert blocked.transformed_texts is None
    assert DetectionResult.incomplete("TIMEOUT").complete is False
