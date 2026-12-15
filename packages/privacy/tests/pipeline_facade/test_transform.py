"""Transformer: placeholders, reservation of incoming numbers, REDACT (ADR-017 R-17-01 to -04)."""

from __future__ import annotations

import re

import pytest
from gw_privacy.transform import (
    MAX_PLACEHOLDER_NUMBER,
    find_incoming_placeholders,
    transform,
)
from gw_privacy.types import (
    PLACEHOLDER_LABEL,
    PLACEHOLDER_PATTERN,
    Action,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
)
from hypothesis import given, settings
from hypothesis import strategies as st

from .conftest import AHV, COMPACT_IBAN, IBAN, make_policy, span_of

MASTER_EXAMPLE = "Bitte schreibe an Demo Person (demo@example.test)."


def test_find_incoming_placeholders_uses_the_grammar() -> None:
    texts = ["Hallo [PERSON_1] und [Person_2], [PERSON 3]", "[REDACTED] [IBAN_12] [PERSON_0]"]
    assert find_incoming_placeholders(texts) == {"[PERSON_1]", "[REDACTED]", "[IBAN_12]"}
    assert find_incoming_placeholders([]) == frozenset()
    assert find_incoming_placeholders(["[UNBEKANNT] PERSON_1"]) == frozenset()


def test_find_incoming_placeholders_keeps_only_issuable_labels() -> None:
    # Grammar matches with another label are ordinary text and hide nothing.
    forged = [f"[{COMPACT_IBAN}_1]", "[PERSONX_1]", "[REDACTED_1]", "[X_PERSON_2]", "[A_1]"]
    issuable = ["[HIGH_RISK_2]", "[IP_3]", "[PERSON_9999]", "[REDACTED]"]
    assert all(PLACEHOLDER_PATTERN.fullmatch(token) for token in forged + issuable)
    assert find_incoming_placeholders([" ".join(forged + issuable)]) == set(issuable)
    labels = [f"[{label}_7]" for label in PLACEHOLDER_LABEL.values()]
    assert find_incoming_placeholders(["".join(labels)]) == set(labels)


def test_forged_tokens_reserve_no_number(policy: PolicySnapshot) -> None:
    text = "[PERSONX_1] [EMAIL_X_2] Anna Muster a@example.com"
    findings = [
        span_of(text, "Anna Muster", EntityType.PERSON),
        span_of(text, "a@example.com", EntityType.EMAIL),
    ]
    result = transform([text], [findings], policy)
    assert result.texts == ("[PERSONX_1] [EMAIL_X_2] [PERSON_1] [EMAIL_1]",)
    assert result.incoming == frozenset()


def test_master_example(policy: PolicySnapshot) -> None:
    findings = [
        span_of(MASTER_EXAMPLE, "Demo Person", EntityType.PERSON),
        span_of(MASTER_EXAMPLE, "demo@example.test", EntityType.EMAIL),
    ]
    result = transform([MASTER_EXAMPLE], [findings], policy)
    assert result.texts == ("Bitte schreibe an [PERSON_1] ([EMAIL_1]).",)
    assert result.issued == {"[PERSON_1]", "[EMAIL_1]"}
    assert result.incoming == frozenset()


def test_collision_with_user_typed_placeholder(policy: PolicySnapshot) -> None:
    text = "[PERSON_1] hat Anna Muster eingeladen."
    result = transform([text], [[span_of(text, "Anna Muster", EntityType.PERSON)]], policy)
    assert result.texts == ("[PERSON_1] hat [PERSON_2] eingeladen.",)
    assert result.incoming == {"[PERSON_1]"}
    assert result.issued == {"[PERSON_2]"}


def test_reserved_numbers_are_skipped_per_label(policy: PolicySnapshot) -> None:
    history = "Verlauf: [PERSON_1], [PERSON_2], [PERSON_4], [EMAIL_2], [IP_1]"
    text = "Anna Muster, Beat Muster, Lea Brunner, a@example.com, b@example.com"
    findings = [
        span_of(text, "Anna Muster", EntityType.PERSON),
        span_of(text, "Beat Muster", EntityType.PERSON),
        span_of(text, "Lea Brunner", EntityType.PERSON),
        span_of(text, "a@example.com", EntityType.EMAIL),
        span_of(text, "b@example.com", EntityType.EMAIL),
    ]
    result = transform([history, text], [[], findings], policy)
    assert result.texts == (
        history,
        "[PERSON_3], [PERSON_5], [PERSON_6], [EMAIL_1], [EMAIL_3]",
    )
    assert result.issued.isdisjoint(result.incoming)


def test_same_value_gets_same_placeholder_across_texts(policy: PolicySnapshot) -> None:
    first = "Kontakt: anna.muster@example.com"
    second = "Kopie an lea@example.org und an Anna.Muster@Example.com"
    findings = [
        [span_of(first, "anna.muster@example.com", EntityType.EMAIL)],
        [
            span_of(second, "lea@example.org", EntityType.EMAIL),
            span_of(second, "Anna.Muster@Example.com", EntityType.EMAIL),
        ],
    ]
    result = transform([first, second], findings, policy)
    assert result.texts == ("Kontakt: [EMAIL_1]", "Kopie an [EMAIL_2] und an [EMAIL_1]")
    assert result.issued == {"[EMAIL_1]", "[EMAIL_2]"}


@pytest.mark.parametrize(
    "variant",
    ["anna  muster", "ANNA MUSTER", "Anna\u00a0Muster", "Anna\u200b Muster", "\uff21nna Muster"],
)
def test_normalized_value_is_the_same_entity(policy: PolicySnapshot, variant: str) -> None:
    text = f"Anna Muster trifft {variant}."
    findings = [
        span_of(text, "Anna Muster", EntityType.PERSON),
        span_of(text, variant, EntityType.PERSON, start=12),
    ]
    result = transform([text], [findings], policy)
    assert result.texts == ("[PERSON_1] trifft [PERSON_1].",)


def test_same_value_of_another_type_gets_its_own_placeholder(policy: PolicySnapshot) -> None:
    text = "Anna und Anna"
    findings = [
        Finding(EntityType.PERSON, 0, 4, Source.HEURISTIC),
        Finding(EntityType.CONFIDENTIAL, 9, 13, Source.RULE),
    ]
    result = transform([text], [findings], make_policy(CONFIDENTIAL=Action.PSEUDONYMIZE))
    assert result.texts == ("[PERSON_1] und [CONFIDENTIAL_1]",)


def test_labels_follow_placeholder_label(policy: PolicySnapshot) -> None:
    text = "IP 192.0.2.10 und Tel. +41 00 000 00 00"
    findings = [
        span_of(text, "192.0.2.10", EntityType.IP_ADDRESS),
        span_of(text, "+41 00 000 00 00", EntityType.PHONE),
    ]
    result = transform([text], [findings], policy)
    assert result.texts == ("IP [IP_1] und Tel. [PHONE_1]",)


def test_redact_and_allow(policy: PolicySnapshot) -> None:
    text = f"IBAN {IBAN}, Tel. +41 00 000 00 00"
    findings = [
        span_of(text, IBAN, EntityType.IBAN),
        span_of(text, "+41 00 000 00 00", EntityType.PHONE),
    ]
    result = transform([text], [findings], make_policy(PHONE=Action.ALLOW))
    assert result.texts == ("IBAN [REDACTED], Tel. +41 00 000 00 00",)
    assert result.issued == frozenset()


def test_unsorted_findings_are_numbered_by_position(policy: PolicySnapshot) -> None:
    text = "a@example.com, b@example.com"
    findings = [
        span_of(text, "b@example.com", EntityType.EMAIL),
        span_of(text, "a@example.com", EntityType.EMAIL),
    ]
    assert transform([text], [findings], policy).texts == ("[EMAIL_1], [EMAIL_2]",)


def test_block_finding_raises(policy: PolicySnapshot) -> None:
    text = f"AHV {AHV}"
    with pytest.raises(ValueError, match="BLOCK"):
        transform([text], [[span_of(text, AHV, EntityType.CH_AHV)]], policy)


def test_overlapping_findings_raise(policy: PolicySnapshot) -> None:
    text = "Anna Muster"
    findings = [
        Finding(EntityType.PERSON, 0, 11, Source.HEURISTIC),
        Finding(EntityType.EMAIL, 5, 11, Source.RULE),
    ]
    with pytest.raises(ValueError, match="overlapping"):
        transform([text], [findings], policy)


def test_invalid_input_shapes_raise(policy: PolicySnapshot) -> None:
    with pytest.raises(ValueError, match="match"):
        transform(["a", "b"], [[]], policy)
    with pytest.raises(ValueError, match="outside"):
        transform(["kurz"], [[Finding(EntityType.PERSON, 0, 10, Source.HEURISTIC)]], policy)


def test_placeholder_numbers_exhausted(policy: PolicySnapshot) -> None:
    history = " ".join(f"[PERSON_{n}]" for n in range(1, MAX_PLACEHOLDER_NUMBER + 1))
    text = "Anna Muster"
    with pytest.raises(ValueError, match="exhausted"):
        transform([history, text], [[], [Finding(EntityType.PERSON, 0, 11, Source.RULE)]], policy)


def test_repr_shows_no_values_or_tokens(policy: PolicySnapshot) -> None:
    result = transform(
        [MASTER_EXAMPLE], [[span_of(MASTER_EXAMPLE, "Demo Person", EntityType.PERSON)]], policy
    )
    text = repr(result)
    assert "Demo" not in text
    assert "PERSON" not in text
    assert text == "TransformResult()"


def test_consecutive_calls_share_no_numbering(policy: PolicySnapshot) -> None:
    first = "a@example.com"
    second = "b@example.com"
    one = transform([first], [[span_of(first, first, EntityType.EMAIL)]], policy)
    two = transform([second], [[span_of(second, second, EntityType.EMAIL)]], policy)
    assert one.texts == two.texts == ("[EMAIL_1]",)
    # The same value in a new request is numbered from scratch as well.
    again = transform([first, "[EMAIL_1]"], [[span_of(first, first, EntityType.EMAIL)], []], policy)
    assert again.texts == ("[EMAIL_2]", "[EMAIL_1]")


_NAMES = ["anna", "beat", "lea", "noah", "mia", "ANNA"]


@settings(deadline=None, derandomize=True, max_examples=100)
@given(st.lists(st.sampled_from(_NAMES), min_size=1, max_size=12))
def test_property_consistent_numbering_without_originals(names: list[str]) -> None:
    policy = make_policy()
    emails = [f"{name}.muster@example.com" for name in names]
    text = " und ".join(emails)
    findings: list[Finding] = []
    position = 0
    for email in emails:
        finding = span_of(text, email, EntityType.EMAIL, start=position)
        findings.append(finding)
        position = finding.end
    result = transform([text], [findings], policy)
    output = result.texts[0]

    first_seen: list[str] = []
    for email in emails:
        if email.casefold() not in first_seen:
            first_seen.append(email.casefold())
    expected = [f"[EMAIL_{first_seen.index(email.casefold()) + 1}]" for email in emails]
    assert output == " und ".join(expected)
    assert result.issued == {f"[EMAIL_{n}]" for n in range(1, len(first_seen) + 1)}
    assert "@" not in output
    assert all(PLACEHOLDER_PATTERN.fullmatch(token) for token in result.issued)
    assert re.sub(PLACEHOLDER_PATTERN, "", output).replace(" und ", "") == ""
