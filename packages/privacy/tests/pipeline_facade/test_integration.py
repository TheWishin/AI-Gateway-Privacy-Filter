"""Integration with the real scanner (D1-03), policy engine and overlap resolution (D1-04).

Skipped automatically while those modules are still stubs; they run after the merge.
"""

from __future__ import annotations

import pytest
from gw_privacy import policy as policy_engine
from gw_privacy import resolve, rules
from gw_privacy.pipeline import check_output, inspect, recheck_egress
from gw_privacy.testing import StaticDetector
from gw_privacy.types import Action, BlockReason, DataClass, PolicySnapshot

from .conftest import AHV, IBAN, make_policy, names_detector

MASTER_EXAMPLE = "Bitte schreibe an Demo Person (demo@example.test)."


@pytest.fixture
def real_policy() -> PolicySnapshot:
    snapshot = make_policy()
    try:
        rules.scan("Probe ohne Treffer")
        resolve.resolve_overlaps([], snapshot)
        policy_engine.decide([], frozenset(), snapshot, detection_complete=True)
    except NotImplementedError:
        pytest.skip("real scan, resolve or decide not merged yet (D1-03, D1-04)")
    return snapshot


def test_master_example(real_policy: PolicySnapshot) -> None:
    result = inspect([MASTER_EXAMPLE], real_policy, names_detector("Demo Person"))
    assert result.block_reason is None
    assert result.transformed_texts == ("Bitte schreibe an [PERSON_1] ([EMAIL_1]).",)
    assert result.decision is Action.PSEUDONYMIZE
    assert result.category_counts[DataClass.PERSON] == 1
    assert result.category_counts[DataClass.CONTACT] == 1


def test_collision_and_same_email(real_policy: PolicySnapshot) -> None:
    texts = [
        "[PERSON_1] hat geschrieben.",
        "Antworte Anna Muster (anna@example.com), Kopie an anna@example.com.",
    ]
    result = inspect(texts, real_policy, names_detector("Anna Muster"))
    assert result.transformed_texts == (
        "[PERSON_1] hat geschrieben.",
        "Antworte [PERSON_2] ([EMAIL_1]), Kopie an [EMAIL_1].",
    )


def test_block_class_in_input(real_policy: PolicySnapshot) -> None:
    result = inspect([f"Meine AHV-Nummer ist {AHV}."], real_policy, StaticDetector())
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY
    assert result.transformed_texts is None


def test_iban_in_input_is_redacted(real_policy: PolicySnapshot) -> None:
    result = inspect([f"Zahlung auf {IBAN} bitte."], real_policy, StaticDetector())
    assert result.transformed_texts == ("Zahlung auf [REDACTED] bitte.",)
    known = result.known_placeholders
    assert recheck_egress(result.transformed_texts, known, real_policy) is Action.ALLOW


def test_answer_checks(real_policy: PolicySnapshot) -> None:
    known = frozenset({"[PERSON_1]", "[EMAIL_1]", "[REDACTED]"})
    redacted = check_output(f"Neue IBAN: {IBAN} fuer [PERSON_1].", known, real_policy)
    assert redacted.text == "Neue IBAN: [REDACTED] fuer [PERSON_1]."
    assert redacted.decision is Action.REDACT
    blocked = check_output(f"AHV {AHV}", known, real_policy)
    assert blocked.decision is Action.BLOCK
    assert blocked.block_reason is BlockReason.POLICY
    invented = check_output("Gruss an [PERSON_9] und [PERSON_1].", known, real_policy)
    assert invented.text == "Gruss an [UNBEKANNT] und [PERSON_1]."
    assert invented.placeholders_unknown == 1
