"""resolve_overlaps: disjoint findings, strongest action wins, rules never removed (INV-03)."""

from __future__ import annotations

import itertools

import pytest
from gw_privacy import resolve as resolve_module
from gw_privacy.policy import PolicyError, parse_policy
from gw_privacy.resolve import resolve_overlaps
from gw_privacy.types import Action, Certainty, EntityType, Finding, PolicySnapshot, Source
from hypothesis import given
from hypothesis import strategies as st

from .strategies import (
    PROPERTY_SETTINGS,
    action_per_char,
    expected_action,
    finding_lists,
    snapshots,
)

E = EntityType


def rule(entity: EntityType, start: int, end: int, **kwargs: object) -> Finding:
    return Finding(entity, start, end, Source.RULE, **kwargs)  # type: ignore[arg-type]


def model(entity: EntityType, start: int, end: int) -> Finding:
    return Finding(entity, start, end, Source.MODEL)


def heuristic(entity: EntityType, start: int, end: int) -> Finding:
    return Finding(entity, start, end, Source.HEURISTIC, Certainty.HEURISTIC)


def spans(findings: list[Finding]) -> list[tuple[str, int, int, str]]:
    return [(f.entity.value, f.start, f.end, f.source.value) for f in findings]


@pytest.fixture
def person_allowed(document: dict[str, object]) -> PolicySnapshot:
    """Tenant policy that releases PERSON (allowed: PERSON is not in the platform minimum)."""
    rules = document["rules"]
    assert isinstance(rules, list)
    for item in rules:
        if item["entity"] == "PERSON":
            item["action"] = "allow"
    return parse_policy(document, policy_id="policy-person-allowed", version=2)


def test_nothing_to_resolve(default_snapshot: PolicySnapshot) -> None:
    assert resolve_overlaps([], default_snapshot) == []


def test_disjoint_and_touching_findings_stay_separate(default_snapshot: PolicySnapshot) -> None:
    findings = [rule(E.PHONE, 20, 30), rule(E.PERSON, 5, 9), rule(E.EMAIL, 0, 5)]
    assert resolve_overlaps(findings, default_snapshot) == sorted(findings, key=lambda f: f.start)


@pytest.mark.parametrize(
    ("findings", "expected"),
    [
        # Same span, different types: stronger action keeps its type (auswertung pe-14).
        ([rule(E.IBAN, 0, 10), model(E.PERSON, 0, 10)], [("IBAN", 0, 10, "rule")]),
        # Longer model span encloses a rule finding: union, rule action wins (pe-16).
        ([rule(E.IBAN, 5, 20), model(E.PERSON, 0, 30)], [("IBAN", 0, 30, "rule")]),
        # Partial overlap: union, stronger action wins (pe-18).
        ([rule(E.IBAN, 5, 20), heuristic(E.PERSON, 0, 10)], [("IBAN", 0, 20, "rule")]),
        # Stronger model finding escalates a rule finding (span merging SPM-18).
        ([rule(E.EMAIL, 0, 10), model(E.SECRET, 2, 8)], [("SECRET", 0, 10, "model")]),
        # Equal action: the longer span labels the union (frozen docstring order).
        ([rule(E.EMAIL, 0, 10), heuristic(E.PERSON, 5, 20)], [("PERSON", 0, 20, "heuristic")]),
        # Equal action and length: RULE before MODEL before HEURISTIC.
        (
            [heuristic(E.ADDRESS, 0, 10), model(E.PERSON, 0, 10), rule(E.PHONE, 0, 10)],
            [("PHONE", 0, 10, "rule")],
        ),
        ([heuristic(E.EMAIL, 0, 10), model(E.PERSON, 0, 10)], [("PERSON", 0, 10, "model")]),
        # Equal action, length and source: entity name.
        ([rule(E.PHONE, 0, 10), rule(E.EMAIL, 0, 10)], [("EMAIL", 0, 10, "rule")]),
        # Chain A-B-C with A and C disjoint: one span over all (SPM-10).
        (
            [rule(E.EMAIL, 0, 10), model(E.PERSON, 8, 20), rule(E.PHONE, 18, 30)],
            [("PHONE", 0, 30, "rule")],
        ),
        # Identical duplicates collapse.
        ([rule(E.IBAN, 3, 9), rule(E.IBAN, 3, 9)], [("IBAN", 3, 9, "rule")]),
    ],
)
def test_overlap_groups(
    default_snapshot: PolicySnapshot,
    findings: list[Finding],
    expected: list[tuple[str, int, int, str]],
) -> None:
    for permutation in itertools.permutations(findings):
        assert spans(resolve_overlaps(list(permutation), default_snapshot)) == expected


def test_winner_keeps_certainty_and_recognizer(default_snapshot: PolicySnapshot) -> None:
    lookalike = rule(E.IBAN, 4, 20, certainty=Certainty.HEURISTIC, recognizer="iban.lookalike")
    [merged] = resolve_overlaps([model(E.PERSON, 0, 8), lookalike], default_snapshot)
    assert merged == Finding(E.IBAN, 0, 20, Source.RULE, Certainty.HEURISTIC, "iban.lookalike")


def test_allow_findings_never_extend_or_label_protective_spans(
    person_allowed: PolicySnapshot,
) -> None:
    enclosing = [heuristic(E.PERSON, 0, 30), rule(E.IBAN, 10, 20)]
    assert spans(resolve_overlaps(enclosing, person_allowed)) == [
        ("PERSON", 0, 10, "heuristic"),
        ("IBAN", 10, 20, "rule"),
        ("PERSON", 20, 30, "heuristic"),
    ]
    partial = [rule(E.PERSON, 0, 15), rule(E.IBAN, 10, 20)]
    assert spans(resolve_overlaps(partial, person_allowed)) == [
        ("PERSON", 0, 10, "rule"),
        ("IBAN", 10, 20, "rule"),
    ]
    inside = [model(E.PERSON, 12, 15), rule(E.IBAN, 10, 20)]
    assert spans(resolve_overlaps(inside, person_allowed)) == [("IBAN", 10, 20, "rule")]
    only_allowed = [heuristic(E.PERSON, 5, 15), rule(E.PERSON, 0, 10)]
    assert spans(resolve_overlaps(only_allowed, person_allowed)) == [("PERSON", 0, 15, "rule")]


def test_platform_minimum_applies_inside_resolution() -> None:
    weakened = PolicySnapshot(
        policy_id="policy-hand-built",
        version=1,
        entity_actions={E.SECRET: Action.ALLOW, E.PERSON: Action.PSEUDONYMIZE},
    )
    findings = [model(E.PERSON, 0, 20), rule(E.SECRET, 5, 10)]
    assert spans(resolve_overlaps(findings, weakened)) == [("SECRET", 0, 20, "rule")]


def test_entity_without_rule_is_treated_as_block(document: dict[str, object]) -> None:
    document["rules"] = [{"entity": "PERSON", "action": "pseudonymize", "threshold": 0.5}]
    minimal = parse_policy(document, policy_id="policy-minimal", version=2)
    findings = [model(E.PERSON, 0, 20), heuristic(E.EMAIL, 5, 10)]
    assert spans(resolve_overlaps(findings, minimal)) == [("EMAIL", 0, 20, "heuristic")]


@pytest.mark.parametrize("policy", [None, {}, "policy"])
def test_missing_policy_raises(policy: object) -> None:
    with pytest.raises(PolicyError) as caught:
        resolve_overlaps([rule(E.EMAIL, 0, 5)], policy)  # type: ignore[arg-type]
    assert caught.value.code == "INVALID_POLICY"


@pytest.mark.parametrize(
    "item",
    [
        "Anna Muster",
        (0, 5),
        Finding("ORG", 0, 5, Source.MODEL),  # type: ignore[arg-type]
        Finding(E.PERSON, 0, 5, "model"),  # type: ignore[arg-type]
        Finding(E.PERSON, 0, 5, Source.MODEL, "sure"),  # type: ignore[arg-type]
        Finding(E.PERSON, False, True, Source.MODEL),
        Finding(E.PERSON, 0, 5.5, Source.MODEL),  # type: ignore[arg-type]
    ],
)
def test_malformed_findings_raise_without_values(
    default_snapshot: PolicySnapshot, item: object
) -> None:
    with pytest.raises(TypeError) as caught:
        resolve_overlaps([rule(E.EMAIL, 0, 5), item], default_snapshot)  # type: ignore[list-item]
    assert str(caught.value) == "invalid finding"


def test_self_check_fails_closed(
    default_snapshot: PolicySnapshot, monkeypatch: pytest.MonkeyPatch
) -> None:
    findings = [rule(E.IBAN, 5, 20), model(E.PERSON, 0, 10), rule(E.EMAIL, 30, 40)]
    sabotage = [
        ("_merge_groups", lambda items: []),
        ("_outside", lambda items, protective: [*items, *protective]),
        ("_winner_key", lambda item: (item[1].rank, -item[0].length)),
    ]
    for name, broken in sabotage:
        with monkeypatch.context() as patch:
            patch.setattr(resolve_module, name, broken)
            with pytest.raises(RuntimeError, match="overlap resolution"):
                resolve_overlaps(findings, default_snapshot)


# --- properties ---------------------------------------------------------------------------


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists)
def test_output_is_sorted_and_disjoint(policy: PolicySnapshot, findings: list[Finding]) -> None:
    resolved = resolve_overlaps(findings, policy)
    assert all(left.end <= right.start for left, right in itertools.pairwise(resolved))


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists)
def test_coverage_and_action_per_character(policy: PolicySnapshot, findings: list[Finding]) -> None:
    before = action_per_char(findings, policy)
    after = action_per_char(resolve_overlaps(findings, policy), policy)
    assert set(after) == set(before)
    for char, action in before.items():
        assert after[char].rank >= action.rank


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists)
def test_rule_findings_are_never_removed(policy: PolicySnapshot, findings: list[Finding]) -> None:
    resolved = resolve_overlaps(findings, policy)
    for finding in findings:
        action = expected_action(finding, policy)
        if finding.source is not Source.RULE or action is Action.ALLOW:
            continue
        holders = [f for f in resolved if f.start <= finding.start and finding.end <= f.end]
        assert len(holders) == 1
        assert expected_action(holders[0], policy).rank >= action.rank


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists)
def test_no_escalation_beyond_the_overlapping_inputs(
    policy: PolicySnapshot, findings: list[Finding]
) -> None:
    for output in resolve_overlaps(findings, policy):
        overlapping = [f for f in findings if f.overlaps(output)]
        assert expected_action(output, policy) is Action.strongest(
            expected_action(f, policy) for f in overlapping
        )
        labels = (output.entity, output.source, output.certainty, output.recognizer)
        assert labels in {(f.entity, f.source, f.certainty, f.recognizer) for f in overlapping}


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists, st.randoms(use_true_random=False))
def test_result_does_not_depend_on_input_order(
    policy: PolicySnapshot, findings: list[Finding], rng: object
) -> None:
    shuffled = list(findings)
    rng.shuffle(shuffled)  # type: ignore[attr-defined]
    assert resolve_overlaps(shuffled, policy) == resolve_overlaps(findings, policy)
    assert resolve_overlaps(findings[::-1], policy) == resolve_overlaps(findings, policy)


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists)
def test_resolution_is_idempotent(policy: PolicySnapshot, findings: list[Finding]) -> None:
    resolved = resolve_overlaps(findings, policy)
    assert resolve_overlaps(resolved, policy) == resolved


@PROPERTY_SETTINGS
@given(snapshots(), finding_lists, finding_lists)
def test_more_findings_never_lower_a_character(
    policy: PolicySnapshot, findings: list[Finding], more: list[Finding]
) -> None:
    base = action_per_char(resolve_overlaps(findings, policy), policy)
    extended = action_per_char(resolve_overlaps(findings + more, policy), policy)
    for char, action in base.items():
        assert extended[char].rank >= action.rank
