"""parse_policy: strict schema_version 2 validation and platform minimum (D1-04, INV-31)."""

from __future__ import annotations

import copy
import math
import re
import traceback
from collections.abc import Callable
from types import MappingProxyType

import pytest
from gw_privacy.policy import (
    DEFAULT_ENTITY_ACTIONS,
    PLATFORM_MINIMUM,
    POLICY_ERROR_CODES,
    PolicyError,
    default_policy_document,
    parse_policy,
)
from gw_privacy.policy.defaults import (
    CUSTOM_TERM_MAX_LENGTH,
    CUSTOM_TERM_MIN_LENGTH,
    MAX_CUSTOM_TERMS,
)
from gw_privacy.types import ENTITY_DATA_CLASS, Action, EntityType, PolicySnapshot
from hypothesis import given
from hypothesis import strategies as st

from .strategies import PROPERTY_SETTINGS, custom_terms, json_values, valid_documents

Mutation = Callable[[dict[str, object]], None]

POINTER = re.compile(r"(/[a-z0-9_]+)*")
SCHEMA_NAMES = frozenset(default_policy_document()) | {"entity", "action", "threshold"}
MINIMUM_ENTITIES = [e for e in EntityType if ENTITY_DATA_CLASS[e] in PLATFORM_MINIMUM]
VALID_RULE = {"entity": "PERSON", "action": "pseudonymize", "threshold": 0.5}


def parse(document: object, *, version: int = 1) -> object:
    return parse_policy(document, policy_id="policy-test", version=version)  # type: ignore[arg-type]


def parse_error(document: object) -> PolicyError:
    with pytest.raises(PolicyError) as caught:
        parse(document)
    return caught.value


def set_at(*path: str | int, value: object) -> Mutation:
    def apply(document: dict[str, object]) -> None:
        target: object = document
        for key in path[:-1]:
            target = target[key]  # type: ignore[index]
        target[path[-1]] = value  # type: ignore[index]

    return apply


def delete_at(*path: str | int) -> Mutation:
    def apply(document: dict[str, object]) -> None:
        target: object = document
        for key in path[:-1]:
            target = target[key]  # type: ignore[index]
        del target[path[-1]]  # type: ignore[attr-defined]

    return apply


def rule_index(document: dict[str, object], entity: EntityType) -> int:
    rules = document["rules"]
    assert isinstance(rules, list)
    return next(i for i, rule in enumerate(rules) if rule["entity"] == entity.value)


def error_texts(error: PolicyError) -> list[str]:
    return [
        str(error),
        repr(error),
        error.pointer,
        *(str(arg) for arg in error.args),
        "".join(traceback.format_exception(error)),
    ]


# --- valid documents ----------------------------------------------------------------------


def test_default_document_parses_to_the_defaults() -> None:
    snapshot = parse_policy(default_policy_document(), policy_id="policy-default", version=1)
    assert snapshot.entity_actions == DEFAULT_ENTITY_ACTIONS
    assert snapshot.custom_terms == ()
    assert snapshot.unknown_content is Action.BLOCK
    assert (snapshot.policy_id, snapshot.version, snapshot.version_ref) == (
        "policy-default",
        1,
        "1",
    )
    for entity in EntityType:
        assert snapshot.action_for(entity) is DEFAULT_ENTITY_ACTIONS[entity]


def test_rule_order_has_no_meaning(document: dict[str, object]) -> None:
    reordered = copy.deepcopy(document)
    rules = reordered["rules"]
    assert isinstance(rules, list)
    rules.reverse()
    assert parse(reordered) == parse(document)


def test_entity_without_rule_is_denied_by_default(document: dict[str, object]) -> None:
    document["rules"] = [dict(VALID_RULE)]
    snapshot = parse_policy(document, policy_id="policy-minimal", version=2)
    assert dict(snapshot.entity_actions) == {EntityType.PERSON: Action.PSEUDONYMIZE}
    for entity in EntityType:
        expected = Action.PSEUDONYMIZE if entity is EntityType.PERSON else Action.BLOCK
        assert snapshot.action_for(entity) is expected


@pytest.mark.parametrize("threshold", [0, 1, 0.0, 1.0, 0.35])
def test_threshold_bounds_are_accepted(document: dict[str, object], threshold: float) -> None:
    set_at("rules", 6, "threshold", value=threshold)(document)
    parse(document)


def test_relaxed_and_stricter_rules_outside_the_minimum_are_accepted(
    document: dict[str, object],
) -> None:
    changes = {
        EntityType.EMAIL: "allow",
        EntityType.IBAN: "pseudonymize",
        EntityType.CONFIDENTIAL: "redact",
        EntityType.PERSON: "block",
    }
    for entity, action in changes.items():
        set_at("rules", rule_index(document, entity), "action", value=action)(document)
    snapshot = parse_policy(document, policy_id="policy-relaxed", version=3)
    for entity, action in changes.items():
        assert snapshot.action_for(entity).api_value == action


def test_custom_terms_are_kept_in_order(document: dict[str, object]) -> None:
    terms = ["Projekt Falke", "Kundenliste Nord", "x" * CUSTOM_TERM_MIN_LENGTH]
    terms.append("y" * CUSTOM_TERM_MAX_LENGTH)
    document["custom_terms"] = list(terms)
    snapshot = parse_policy(document, policy_id="policy-terms", version=4)
    assert snapshot.custom_terms == tuple(terms)
    assert "Falke" not in repr(snapshot)
    assert "Kundenliste" not in repr(snapshot)


def test_maximum_number_of_custom_terms_is_accepted(document: dict[str, object]) -> None:
    document["custom_terms"] = [f"Begriff {i:02d}" for i in range(MAX_CUSTOM_TERMS)]
    assert len(parse_policy(document, policy_id="p", version=1).custom_terms) == MAX_CUSTOM_TERMS


def test_tuples_and_read_only_mappings_are_accepted(document: dict[str, object]) -> None:
    rules = document["rules"]
    assert isinstance(rules, list)
    frozen = dict(document)
    frozen["rules"] = tuple(MappingProxyType(rule) for rule in rules)
    frozen["supported_languages"] = ("de",)
    assert parse(MappingProxyType(frozen)) == parse(document)


def test_parse_is_pure(document: dict[str, object]) -> None:
    document["custom_terms"] = ["Projekt Falke"]
    before = copy.deepcopy(document)
    first = parse(document)
    assert document == before
    assert parse(document) == first


def test_snapshot_actions_are_read_only(default_snapshot: PolicySnapshot) -> None:
    with pytest.raises(TypeError):
        default_snapshot.entity_actions[EntityType.SECRET] = Action.ALLOW  # type: ignore[index]


@pytest.mark.parametrize(("policy_id", "version"), [(None, 1), ("p", True), ("p", "1"), ("p", 1.0)])
def test_invalid_identity_arguments_raise(policy_id: object, version: object) -> None:
    with pytest.raises(TypeError):
        parse_policy(default_policy_document(), policy_id=policy_id, version=version)  # type: ignore[arg-type]


# --- invalid documents --------------------------------------------------------------------


@pytest.mark.parametrize("root", [None, [], "schema_version", 2, ("schema_version", 2)])
def test_root_must_be_an_object(root: object) -> None:
    error = parse_error(root)
    assert (error.code, error.pointer) == ("INVALID_TYPE", "")


def test_missing_or_empty_policy_is_rejected() -> None:
    error = parse_error({})
    assert (error.code, error.pointer) == ("MISSING_FIELD", "/schema_version")


INVALID_CASES: list[tuple[str, Mutation, str, str]] = [
    ("schema-version-missing", delete_at("schema_version"), "MISSING_FIELD", "/schema_version"),
    (
        "schema-version-1",
        set_at("schema_version", value=1),
        "UNSUPPORTED_SCHEMA_VERSION",
        "/schema_version",
    ),
    (
        "schema-version-3",
        set_at("schema_version", value=3),
        "UNSUPPORTED_SCHEMA_VERSION",
        "/schema_version",
    ),
    ("schema-version-text", set_at("schema_version", value="2"), "INVALID_TYPE", "/schema_version"),
    (
        "schema-version-bool",
        set_at("schema_version", value=True),
        "INVALID_TYPE",
        "/schema_version",
    ),
    (
        "schema-version-float",
        set_at("schema_version", value=2.0),
        "INVALID_TYPE",
        "/schema_version",
    ),
    ("unknown-root-field", set_at("default_action", value="allow"), "UNKNOWN_FIELD", ""),
    ("spec-version-field", set_at("version", value=1), "UNKNOWN_FIELD", ""),
    ("missing-mode", delete_at("mode"), "MISSING_FIELD", "/mode"),
    ("missing-custom-terms", delete_at("custom_terms"), "MISSING_FIELD", "/custom_terms"),
    ("missing-output-mode", delete_at("output_mode"), "MISSING_FIELD", "/output_mode"),
    ("mode-observe", set_at("mode", value="observe"), "INVALID_VALUE", "/mode"),
    ("mode-upper-case", set_at("mode", value="ENFORCE"), "INVALID_VALUE", "/mode"),
    ("mode-number", set_at("mode", value=1), "INVALID_TYPE", "/mode"),
    ("route-upper-case", set_at("route", value="External"), "INVALID_VALUE", "/route"),
    ("route-trailing-newline", set_at("route", value="external\n"), "INVALID_VALUE", "/route"),
    ("route-empty", set_at("route", value=""), "INVALID_VALUE", "/route"),
    ("route-too-long", set_at("route", value="r" * 65), "INVALID_VALUE", "/route"),
    ("route-null", set_at("route", value=None), "INVALID_TYPE", "/route"),
    (
        "languages-empty",
        set_at("supported_languages", value=[]),
        "INVALID_VALUE",
        "/supported_languages",
    ),
    (
        "languages-text",
        set_at("supported_languages", value="de"),
        "INVALID_TYPE",
        "/supported_languages",
    ),
    (
        "languages-italian",
        set_at("supported_languages", value=["de", "it"]),
        "INVALID_VALUE",
        "/supported_languages/1",
    ),
    (
        "languages-duplicate",
        set_at("supported_languages", value=["de", "de"]),
        "INVALID_VALUE",
        "/supported_languages/1",
    ),
    (
        "languages-upper-case",
        set_at("supported_languages", value=["DE"]),
        "INVALID_VALUE",
        "/supported_languages/0",
    ),
    (
        "languages-number",
        set_at("supported_languages", value=[1]),
        "INVALID_TYPE",
        "/supported_languages/0",
    ),
    (
        "languages-too-many",
        set_at("supported_languages", value=["de", "en", "fr", "de"]),
        "LIMIT_EXCEEDED",
        "/supported_languages",
    ),
    (
        "unknown-language-allow",
        set_at("unknown_language", value="allow"),
        "INVALID_VALUE",
        "/unknown_language",
    ),
    ("rules-empty", set_at("rules", value=[]), "INVALID_VALUE", "/rules"),
    ("rules-object", set_at("rules", value={}), "INVALID_TYPE", "/rules"),
    ("rules-too-many", set_at("rules", value=[VALID_RULE] * 65), "LIMIT_EXCEEDED", "/rules"),
    ("rule-not-object", set_at("rules", 3, value="block"), "INVALID_TYPE", "/rules/3"),
    ("rule-unknown-field", set_at("rules", 4, "comment", value="x"), "UNKNOWN_FIELD", "/rules/4"),
    ("rule-missing-entity", delete_at("rules", 0, "entity"), "MISSING_FIELD", "/rules/0/entity"),
    (
        "rule-missing-threshold",
        delete_at("rules", 6, "threshold"),
        "MISSING_FIELD",
        "/rules/6/threshold",
    ),
    (
        "entity-unknown",
        set_at("rules", 10, "entity", value="ORG"),
        "UNKNOWN_ENTITY",
        "/rules/10/entity",
    ),
    (
        "entity-class-name",
        set_at("rules", 2, "entity", value="CH_ID"),
        "UNKNOWN_ENTITY",
        "/rules/2/entity",
    ),
    (
        "entity-unknown-class",
        set_at("rules", 10, "entity", value="UNKNOWN"),
        "UNKNOWN_ENTITY",
        "/rules/10/entity",
    ),
    (
        "entity-lower-case",
        set_at("rules", 6, "entity", value="email"),
        "UNKNOWN_ENTITY",
        "/rules/6/entity",
    ),
    ("entity-number", set_at("rules", 6, "entity", value=7), "INVALID_TYPE", "/rules/6/entity"),
    (
        "entity-duplicate",
        set_at("rules", 7, "entity", value="EMAIL"),
        "DUPLICATE_RULE",
        "/rules/7/entity",
    ),
    (
        "action-upper-case",
        set_at("rules", 4, "action", value="REDACT"),
        "INVALID_VALUE",
        "/rules/4/action",
    ),
    (
        "action-unknown",
        set_at("rules", 4, "action", value="warn"),
        "INVALID_VALUE",
        "/rules/4/action",
    ),
    ("action-null", set_at("rules", 4, "action", value=None), "INVALID_TYPE", "/rules/4/action"),
    (
        "threshold-text",
        set_at("rules", 6, "threshold", value="0.5"),
        "INVALID_TYPE",
        "/rules/6/threshold",
    ),
    (
        "threshold-bool",
        set_at("rules", 6, "threshold", value=True),
        "INVALID_TYPE",
        "/rules/6/threshold",
    ),
    (
        "threshold-null",
        set_at("rules", 6, "threshold", value=None),
        "INVALID_TYPE",
        "/rules/6/threshold",
    ),
    (
        "threshold-above-one",
        set_at("rules", 6, "threshold", value=1.01),
        "INVALID_VALUE",
        "/rules/6/threshold",
    ),
    (
        "threshold-below-zero",
        set_at("rules", 6, "threshold", value=-0.01),
        "INVALID_VALUE",
        "/rules/6/threshold",
    ),
    (
        "threshold-integer-two",
        set_at("rules", 6, "threshold", value=2),
        "INVALID_VALUE",
        "/rules/6/threshold",
    ),
    (
        "threshold-nan",
        set_at("rules", 6, "threshold", value=math.nan),
        "INVALID_VALUE",
        "/rules/6/threshold",
    ),
    (
        "threshold-infinity",
        set_at("rules", 6, "threshold", value=math.inf),
        "INVALID_VALUE",
        "/rules/6/threshold",
    ),
    ("custom-terms-text", set_at("custom_terms", value="Begriff"), "INVALID_TYPE", "/custom_terms"),
    (
        "custom-terms-too-many",
        set_at("custom_terms", value=[f"Begriff {i}" for i in range(51)]),
        "LIMIT_EXCEEDED",
        "/custom_terms",
    ),
    (
        "custom-term-number",
        set_at("custom_terms", value=["Begriff", 7]),
        "INVALID_TYPE",
        "/custom_terms/1",
    ),
    ("uncertain-allow", set_at("uncertain", value="allow"), "INVALID_VALUE", "/uncertain"),
    (
        "unknown-content-low-risk",
        set_at("unknown_content", value="block_unless_approved_low_risk_use_case"),
        "INVALID_VALUE",
        "/unknown_content",
    ),
    (
        "unknown-content-allow",
        set_at("unknown_content", value="allow"),
        "INVALID_VALUE",
        "/unknown_content",
    ),
    (
        "output-mode-observe",
        set_at("output_mode", value="observe"),
        "INVALID_VALUE",
        "/output_mode",
    ),
]


@pytest.mark.parametrize(
    ("mutation", "code", "pointer"),
    [case[1:] for case in INVALID_CASES],
    ids=[case[0] for case in INVALID_CASES],
)
def test_invalid_document_is_rejected(
    document: dict[str, object], mutation: Mutation, code: str, pointer: str
) -> None:
    mutation(document)
    error = parse_error(document)
    assert (error.code, error.pointer) == (code, pointer)
    assert error.code in POLICY_ERROR_CODES
    assert POINTER.fullmatch(error.pointer)
    assert str(error) == code


def test_specification_yaml_shape_is_rejected(document: dict[str, object]) -> None:
    # Master section 03 uses ``version`` instead of ``schema_version`` (policy schema ÄV-01).
    document["version"] = document.pop("schema_version")
    error = parse_error(document)
    assert (error.code, error.pointer) == ("MISSING_FIELD", "/schema_version")


def test_first_missing_field_in_schema_order_is_reported(document: dict[str, object]) -> None:
    for name in ("output_mode", "uncertain", "route"):
        del document[name]
    error = parse_error(document)
    assert (error.code, error.pointer) == ("MISSING_FIELD", "/route")


def test_unknown_field_names_never_appear_in_the_pointer(document: dict[str, object]) -> None:
    document["Projekt_Falke"] = True
    assert parse_error(document).pointer == ""
    del document["Projekt_Falke"]
    set_at("rules", 2, "projekt_falke", value=True)(document)
    assert parse_error(document).pointer == "/rules/2"


# --- platform minimum (INV-31) ------------------------------------------------------------


def test_platform_minimum_covers_the_d1_assumption() -> None:
    assert set(MINIMUM_ENTITIES) == {EntityType.SECRET, EntityType.CH_AHV, EntityType.HIGH_RISK}
    assert set(PLATFORM_MINIMUM.values()) == {Action.BLOCK}


@pytest.mark.parametrize("entity", MINIMUM_ENTITIES, ids=lambda e: e.value)
@pytest.mark.parametrize("action", ["allow", "pseudonymize", "redact"])
def test_weakening_the_platform_minimum_is_rejected(
    document: dict[str, object], entity: EntityType, action: str
) -> None:
    index = rule_index(document, entity)
    set_at("rules", index, "action", value=action)(document)
    error = parse_error(document)
    assert (error.code, error.pointer) == ("PLATFORM_MINIMUM_VIOLATION", f"/rules/{index}/action")


@pytest.mark.parametrize("entity", MINIMUM_ENTITIES, ids=lambda e: e.value)
def test_omitting_a_minimum_rule_still_blocks(
    document: dict[str, object], entity: EntityType
) -> None:
    delete_at("rules", rule_index(document, entity))(document)
    assert parse_policy(document, policy_id="p", version=1).action_for(entity) is Action.BLOCK


def test_structural_errors_are_reported_before_the_platform_minimum(
    document: dict[str, object],
) -> None:
    set_at("rules", 0, "action", value="allow")(document)
    set_at("rules", 9, "entity", value="ORG")(document)
    assert parse_error(document).code == "UNKNOWN_ENTITY"
    set_at("rules", 9, "entity", value="IP_ADDRESS")(document)
    document["custom_terms"] = ["x"]
    assert parse_error(document).code == "INVALID_CUSTOM_TERM"
    document["custom_terms"] = []
    assert parse_error(document).code == "PLATFORM_MINIMUM_VIOLATION"


# --- custom terms never leak ---------------------------------------------------------------


def _fullwidth(text: str) -> str:
    return "".join(chr(ord(char) + 0xFEE0) if "!" <= char <= "~" else char for char in text)


INVALID_TERMS: list[tuple[str, list[str], int]] = [
    ("too-short", ["F"], 0),
    ("too-long", ["Projekt Falke " + "x" * CUSTOM_TERM_MAX_LENGTH], 0),
    ("empty", [""], 0),
    ("nul", ["Projekt\x00Falke"], 0),
    ("tab", ["Projekt\tFalke"], 0),
    ("newline", ["Projekt\nFalke"], 0),
    ("delete", ["Projekt\x7fFalke"], 0),
    ("zero-width-space", ["Projekt\u200bFalke"], 0),
    ("bidi-override", ["Projekt\u202eFalke"], 0),
    ("line-separator", ["Projekt\u2028Falke"], 0),
    ("private-use", ["Projekt\ue000Falke"], 0),
    ("selector-run", ["Projekt\ufe00\ufe01Falke"], 0),
    ("selectors-without-base", ["Pro\ufe0fjekt Fal\ufe0fke"], 0),
    ("supplementary-selectors", ["Kundenliste Nord", "Projekt\U000e0100 F\U000e0101alke"], 1),
    ("leading-space", [" Projekt Falke"], 0),
    ("trailing-space", ["Projekt Falke "], 0),
    ("trailing-no-break-space", ["Projekt Falke\u00a0"], 0),
    ("whitespace-only", ["   "], 0),
    ("duplicate-case", ["Projekt Falke", "PROJEKT FALKE"], 1),
    ("duplicate-nfkc", ["Projekt Falke", _fullwidth("Projekt Falke")], 1),
    ("duplicate-after-valid", ["Kundenliste Nord", "Projekt Falke", "projekt falke"], 2),
]


def test_custom_term_with_an_emoji_selector_is_accepted(document: dict[str, object]) -> None:
    """One selector after an emoji is ordinary text; the scanner accepts the term (ADR-015 N2)."""
    terms = ["Projekt \N{HEAVY BLACK HEART}\N{VARIATION SELECTOR-16}"]
    document["custom_terms"] = list(terms)
    assert parse_policy(document, policy_id="p", version=1).custom_terms == tuple(terms)


@pytest.mark.parametrize(
    ("terms", "index"),
    [case[1:] for case in INVALID_TERMS],
    ids=[case[0] for case in INVALID_TERMS],
)
def test_invalid_custom_term_is_rejected_without_echo(
    document: dict[str, object], terms: list[str], index: int
) -> None:
    document["custom_terms"] = terms
    error = parse_error(document)
    assert (error.code, error.pointer) == ("INVALID_CUSTOM_TERM", f"/custom_terms/{index}")
    texts = error_texts(error)
    for term in terms:
        probes = {term, term.strip(), "Falke", "Kundenliste"} if len(term.strip()) >= 4 else set()
        for probe in probes:
            assert all(probe not in text for text in texts)


# --- properties ---------------------------------------------------------------------------


@PROPERTY_SETTINGS
@given(valid_documents())
def test_valid_documents_parse_to_their_rules(document: dict[str, object]) -> None:
    snapshot = parse_policy(document, policy_id="policy-generated", version=5)
    rules = document["rules"]
    assert isinstance(rules, list)
    assert dict(snapshot.entity_actions) == {
        EntityType(rule["entity"]): Action(rule["action"].upper()) for rule in rules
    }
    assert snapshot.custom_terms == tuple(document["custom_terms"])  # type: ignore[arg-type]
    for entity in EntityType:
        floor = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[entity], Action.ALLOW)
        assert snapshot.action_for(entity).rank >= floor.rank


@PROPERTY_SETTINGS
@given(valid_documents(), st.sampled_from(MINIMUM_ENTITIES), st.sampled_from(["allow", "redact"]))
def test_generated_weakening_is_always_rejected(
    document: dict[str, object], entity: EntityType, action: str
) -> None:
    rules = document["rules"]
    assert isinstance(rules, list)
    rules[:] = [rule for rule in rules if rule["entity"] != entity.value]
    rules.append({"entity": entity.value, "action": action, "threshold": 0.5})
    error = parse_error(document)
    assert (error.code, error.pointer) == (
        "PLATFORM_MINIMUM_VIOLATION",
        f"/rules/{len(rules) - 1}/action",
    )


@PROPERTY_SETTINGS
@given(custom_terms.filter(bool), st.data())
def test_duplicate_terms_are_rejected_without_echo(terms: list[str], data: st.DataObject) -> None:
    # Distinctive prefix: short random terms could occur in a traceback by coincidence.
    marked = [f"Projekt Falke {term}" for term in terms]
    duplicate = data.draw(st.sampled_from(marked)).swapcase()
    document = default_policy_document()
    document["custom_terms"] = [*marked, duplicate]
    error = parse_error(document)
    assert (error.code, error.pointer) == ("INVALID_CUSTOM_TERM", f"/custom_terms/{len(marked)}")
    texts = error_texts(error)
    for term in [*marked, duplicate]:
        assert all(term not in text for text in texts)


ROOT_KEYS = [*default_policy_document(), "default_action", "Projekt Falke"]
RULE_KEYS = ["entity", "action", "threshold", "comment"]


@st.composite
def mutated_documents(draw: st.DrawFn) -> dict[str, object]:
    """Default document with one to three random structural changes."""
    document = default_policy_document()
    for _ in range(draw(st.integers(1, 3))):
        target = draw(st.sampled_from(["root", "rule", "terms"]))
        rules = document.get("rules")
        if target == "rule" and isinstance(rules, list) and rules:
            rule = rules[draw(st.integers(0, len(rules) - 1))]
            if isinstance(rule, dict):
                key = draw(st.sampled_from(RULE_KEYS))
                vocabulary = [e.value for e in EntityType] + [a.api_value for a in Action]
                value = draw(json_values | st.sampled_from(vocabulary))
                if draw(st.booleans()) and key in rule:
                    del rule[key]
                else:
                    rule[key] = value
        elif target == "terms":
            document["custom_terms"] = draw(
                st.lists(json_values | st.text(max_size=70), max_size=4)
            )
        else:
            key = draw(st.sampled_from(ROOT_KEYS))
            if draw(st.booleans()) and key in document:
                del document[key]
            else:
                document[key] = draw(json_values)
    return document


@PROPERTY_SETTINGS
@given(mutated_documents())
def test_any_document_parses_or_fails_with_a_stable_code(document: dict[str, object]) -> None:
    try:
        snapshot = parse_policy(document, policy_id="policy-fuzz", version=1)
    except PolicyError as error:
        assert error.code in POLICY_ERROR_CODES
        assert POINTER.fullmatch(error.pointer)
        segments = [segment for segment in error.pointer.split("/") if segment]
        assert all(segment in SCHEMA_NAMES or segment.isdigit() for segment in segments)
        assert error.args == (error.code,)
    else:
        for entity in EntityType:
            floor = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[entity], Action.ALLOW)
            assert snapshot.action_for(entity).rank >= floor.rank
