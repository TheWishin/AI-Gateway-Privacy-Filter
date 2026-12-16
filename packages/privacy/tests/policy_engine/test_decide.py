"""decide: strongest action, fail closed, platform minimum again at evaluation (D1-04)."""

from __future__ import annotations

import pytest
from gw_privacy.policy import PLATFORM_MINIMUM, PolicyError, decide, parse_policy
from gw_privacy.resolve import resolve_overlaps
from gw_privacy.types import (
    ENTITY_DATA_CLASS,
    Action,
    Certainty,
    DataClass,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
)
from hypothesis import given

from .strategies import (
    PROPERTY_SETTINGS,
    expected_action,
    finding_lists,
    flag_sets,
    snapshots,
)

BLOCK, REDACT, PSEUDONYMIZE, ALLOW = Action.BLOCK, Action.REDACT, Action.PSEUDONYMIZE, Action.ALLOW

#: Decision table of the default policy per entity type (backlog D1-04 acceptance 1).
ENTITY_TABLE = {
    EntityType.SECRET: BLOCK,
    EntityType.HIGH_RISK: BLOCK,
    EntityType.CH_AHV: BLOCK,
    EntityType.CONFIDENTIAL: BLOCK,
    EntityType.IBAN: REDACT,
    EntityType.PAYMENT_CARD: REDACT,
    EntityType.EMAIL: PSEUDONYMIZE,
    EntityType.PHONE: PSEUDONYMIZE,
    EntityType.ADDRESS: PSEUDONYMIZE,
    EntityType.IP_ADDRESS: PSEUDONYMIZE,
    EntityType.PERSON: PSEUDONYMIZE,
}

#: Decision table of the default policy per data class (document-level flags).
CLASS_TABLE = {
    DataClass.SECRET: BLOCK,
    DataClass.HIGH_RISK: BLOCK,
    DataClass.CH_ID: BLOCK,
    DataClass.CONFIDENTIAL: BLOCK,
    DataClass.FINANCIAL: REDACT,
    DataClass.CONTACT: PSEUDONYMIZE,
    DataClass.PERSON: PSEUDONYMIZE,
    DataClass.UNKNOWN: BLOCK,
}


def found(entity: EntityType, start: int = 0, end: int = 5, **kwargs: object) -> Finding:
    return Finding(entity, start, end, kwargs.pop("source", Source.RULE), **kwargs)  # type: ignore[arg-type]


def hand_built(**actions: Action) -> PolicySnapshot:
    return PolicySnapshot(
        policy_id="policy-hand-built",
        version=1,
        entity_actions={EntityType[name]: action for name, action in actions.items()},
    )


def test_tables_cover_every_entity_type_and_data_class() -> None:
    assert set(ENTITY_TABLE) == set(EntityType)
    assert set(CLASS_TABLE) == set(DataClass)


@pytest.mark.parametrize(("entity", "expected"), ENTITY_TABLE.items(), ids=str)
def test_default_policy_per_entity(
    default_snapshot: PolicySnapshot, entity: EntityType, expected: Action
) -> None:
    assert decide([found(entity)], (), default_snapshot, detection_complete=True) is expected


@pytest.mark.parametrize(("data_class", "expected"), CLASS_TABLE.items(), ids=str)
def test_default_policy_per_data_class_flag(
    default_snapshot: PolicySnapshot, data_class: DataClass, expected: Action
) -> None:
    assert decide([], {data_class}, default_snapshot, detection_complete=True) is expected


@pytest.mark.parametrize(
    ("entities", "flags", "expected"),
    [
        ((EntityType.EMAIL, EntityType.PERSON), (), PSEUDONYMIZE),
        ((EntityType.EMAIL, EntityType.IBAN), (), REDACT),
        ((EntityType.PERSON, EntityType.PAYMENT_CARD, EntityType.PHONE), (), REDACT),
        ((EntityType.IBAN, EntityType.CH_AHV), (), BLOCK),
        ((EntityType.EMAIL, EntityType.SECRET), (), BLOCK),
        ((EntityType.IP_ADDRESS, EntityType.CONFIDENTIAL), (), BLOCK),
        ((EntityType.ADDRESS, EntityType.IP_ADDRESS, EntityType.PERSON), (), PSEUDONYMIZE),
        ((EntityType.PERSON,), (DataClass.HIGH_RISK,), BLOCK),
        ((EntityType.EMAIL,), (DataClass.UNKNOWN,), BLOCK),
        ((EntityType.IBAN,), (DataClass.CONTACT,), REDACT),
        ((), (DataClass.PERSON, DataClass.FINANCIAL), REDACT),
        ((), (DataClass.CONTACT,), PSEUDONYMIZE),
    ],
)
def test_multiple_classes_use_the_strongest_action(
    default_snapshot: PolicySnapshot,
    entities: tuple[EntityType, ...],
    flags: tuple[DataClass, ...],
    expected: Action,
) -> None:
    findings = [found(entity, 10 * i, 10 * i + 5) for i, entity in enumerate(entities)]
    assert decide(findings, flags, default_snapshot, detection_complete=True) is expected


def test_nothing_found_allows(default_snapshot: PolicySnapshot) -> None:
    assert decide([], frozenset(), default_snapshot, detection_complete=True) is ALLOW


@pytest.mark.parametrize(
    ("findings", "flags"),
    [([], ()), ([found(EntityType.PERSON)], ()), ([], (DataClass.PERSON,))],
)
def test_incomplete_detection_blocks(
    default_snapshot: PolicySnapshot, findings: list[Finding], flags: tuple[DataClass, ...]
) -> None:
    assert decide(findings, flags, default_snapshot, detection_complete=False) is BLOCK


def test_only_a_real_true_counts_as_complete(default_snapshot: PolicySnapshot) -> None:
    for value in (1, "true", object(), None):
        assert decide([], (), default_snapshot, detection_complete=value) is BLOCK  # type: ignore[arg-type]


@pytest.mark.parametrize("entity", list(EntityType), ids=lambda e: e.value)
def test_source_and_certainty_never_weaken(
    default_snapshot: PolicySnapshot, entity: EntityType
) -> None:
    expected = ENTITY_TABLE[entity]
    for source in Source:
        for certainty in Certainty:
            finding = found(entity, source=source, certainty=certainty)
            assert decide([finding], (), default_snapshot, detection_complete=True) is expected


def test_look_alike_iban_is_redacted(default_snapshot: PolicySnapshot) -> None:
    # Invalid check digit: heuristic certainty, still the action of the class (ST-RULE-11).
    finding = found(EntityType.IBAN, certainty=Certainty.HEURISTIC, recognizer="iban.lookalike")
    assert decide([finding], (), default_snapshot, detection_complete=True) is REDACT


def test_custom_term_finding_blocks(default_snapshot: PolicySnapshot) -> None:
    finding = found(EntityType.CONFIDENTIAL, recognizer="custom_term")
    assert decide([finding], (), default_snapshot, detection_complete=True) is BLOCK


def test_relaxed_tenant_policy_is_applied(document: dict[str, object]) -> None:
    rules = document["rules"]
    assert isinstance(rules, list)
    for rule in rules:
        if rule["entity"] in {"EMAIL", "PERSON"}:
            rule["action"] = "allow"
    snapshot = parse_policy(document, policy_id="policy-relaxed", version=2)
    email, person = found(EntityType.EMAIL), found(EntityType.PERSON, 6, 9)
    assert decide([email, person], (), snapshot, detection_complete=True) is ALLOW
    iban = found(EntityType.IBAN, 20, 30)
    assert decide([email, person, iban], (), snapshot, detection_complete=True) is REDACT


def test_entity_without_rule_blocks(document: dict[str, object]) -> None:
    document["rules"] = [{"entity": "PERSON", "action": "pseudonymize", "threshold": 0.5}]
    snapshot = parse_policy(document, policy_id="policy-minimal", version=2)
    assert decide([found(EntityType.PERSON)], (), snapshot, detection_complete=True) is PSEUDONYMIZE
    assert decide([found(EntityType.EMAIL)], (), snapshot, detection_complete=True) is BLOCK
    assert decide([], {DataClass.CONTACT}, snapshot, detection_complete=True) is BLOCK


def test_platform_minimum_is_applied_again_on_evaluation() -> None:
    weakened = hand_built(SECRET=ALLOW, HIGH_RISK=PSEUDONYMIZE, CH_AHV=REDACT, EMAIL=ALLOW)
    for entity in (EntityType.SECRET, EntityType.HIGH_RISK, EntityType.CH_AHV):
        assert decide([found(entity)], (), weakened, detection_complete=True) is BLOCK
    for data_class in PLATFORM_MINIMUM:
        assert decide([], {data_class}, weakened, detection_complete=True) is BLOCK
    assert decide([found(EntityType.EMAIL)], (), weakened, detection_complete=True) is ALLOW


def test_unknown_content_is_always_blocked_in_d1() -> None:
    lenient = PolicySnapshot(
        policy_id="policy-hand-built", version=1, entity_actions={}, unknown_content=ALLOW
    )
    assert decide([], {DataClass.UNKNOWN}, lenient, detection_complete=True) is BLOCK


@pytest.mark.parametrize("policy", [None, {}, "policy", object()])
def test_missing_policy_raises_so_callers_block(policy: object) -> None:
    with pytest.raises(PolicyError) as caught:
        decide([], (), policy, detection_complete=True)  # type: ignore[arg-type]
    assert caught.value.code == "INVALID_POLICY"


def test_malformed_inputs_block(default_snapshot: PolicySnapshot) -> None:
    strange_entity = Finding("ORG", 0, 3, Source.MODEL)  # type: ignore[arg-type]
    cases: list[tuple[list[object], list[object], PolicySnapshot]] = [
        (["EMAIL"], [], default_snapshot),
        ([strange_entity], [], default_snapshot),
        ([], ["PERSON"], default_snapshot),
        ([found(EntityType.EMAIL)], [], hand_built(EMAIL="allow")),  # type: ignore[arg-type]
    ]
    for findings, flags, policy in cases:
        assert decide(findings, flags, policy, detection_complete=True) is BLOCK  # type: ignore[arg-type]


# --- properties ---------------------------------------------------------------------------


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists, flag_sets, finding_lists, flag_sets)
def test_decision_is_monotone(
    policy: PolicySnapshot,
    findings: list[Finding],
    flags: frozenset[DataClass],
    more_findings: list[Finding],
    more_flags: frozenset[DataClass],
) -> None:
    base = decide(findings, flags, policy, detection_complete=True)
    extended = decide(findings + more_findings, flags | more_flags, policy, detection_complete=True)
    assert extended.rank >= base.rank
    assert decide(findings, flags, policy, detection_complete=False) is BLOCK


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists, flag_sets)
def test_decision_is_the_strongest_effective_action(
    policy: PolicySnapshot, findings: list[Finding], flags: frozenset[DataClass]
) -> None:
    expected = [expected_action(finding, policy) for finding in findings]
    for flag in flags:
        if flag is DataClass.UNKNOWN:
            expected.append(BLOCK)
            continue
        floor = PLATFORM_MINIMUM.get(flag, ALLOW)
        actions = [
            expected_action(Finding(entity, 0, 1, Source.RULE), policy)
            for entity, data_class in ENTITY_DATA_CLASS.items()
            if data_class is flag
        ]
        expected.append(Action.strongest([*actions, floor]))
    assert decide(findings, flags, policy, detection_complete=True) is Action.strongest(expected)


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists)
def test_overlap_resolution_never_changes_the_decision(
    policy: PolicySnapshot, findings: list[Finding]
) -> None:
    resolved = resolve_overlaps(findings, policy)
    assert decide(resolved, (), policy, detection_complete=True) is decide(
        findings, (), policy, detection_complete=True
    )
