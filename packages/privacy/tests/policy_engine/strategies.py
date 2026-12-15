"""Hypothesis strategies and oracles for the policy engine tests (synthetic values only)."""

from __future__ import annotations

import string
import unicodedata

from gw_privacy.policy import PLATFORM_MINIMUM, default_policy_document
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
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st

#: Deterministic, no example database, no deadline (shared CI machines are slow).
PROPERTY_SETTINGS = settings(
    max_examples=250,
    deadline=None,
    derandomize=True,
    database=None,
    suppress_health_check=[HealthCheck.too_slow],
)

RECOGNIZERS = ("", "rule.synthetic", "model.synthetic")
_TERM_ALPHABET = string.ascii_letters + string.digits + "äöüÄÖÜéè -"


@st.composite
def findings(draw: st.DrawFn, max_start: int = 40, max_length: int = 12) -> Finding:
    """Findings on a small text so that overlaps, nesting and duplicates are frequent."""
    start = draw(st.integers(0, max_start))
    return Finding(
        entity=draw(st.sampled_from(EntityType)),
        start=start,
        end=start + draw(st.integers(1, max_length)),
        source=draw(st.sampled_from(Source)),
        certainty=draw(st.sampled_from(Certainty)),
        recognizer=draw(st.sampled_from(RECOGNIZERS)),
    )


finding_lists = st.lists(findings(), max_size=12)
flag_sets = st.frozensets(st.sampled_from(DataClass), max_size=4)


@st.composite
def snapshots(draw: st.DrawFn) -> PolicySnapshot:
    """Hand-built snapshots, including weakened ones that ``parse_policy`` would reject."""
    entities = draw(st.lists(st.sampled_from(EntityType), unique=True))
    return PolicySnapshot(
        policy_id="policy-hypothesis",
        version=draw(st.integers(1, 99)),
        entity_actions={entity: draw(st.sampled_from(Action)) for entity in entities},
        unknown_content=draw(st.sampled_from(Action)),
    )


def term_key(term: str) -> str:
    return unicodedata.normalize("NFKC", term).casefold()


custom_terms = st.lists(
    st.text(_TERM_ALPHABET, min_size=2, max_size=24).filter(lambda term: term == term.strip()),
    max_size=8,
    unique_by=term_key,
)


@st.composite
def valid_documents(draw: st.DrawFn) -> dict[str, object]:
    """Valid ``schema_version`` 2 definitions that respect the platform minimum."""
    rules: list[dict[str, object]] = []
    for entity in draw(st.lists(st.sampled_from(EntityType), min_size=1, unique=True)):
        minimum = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[entity], Action.ALLOW)
        allowed = [action for action in Action if action.rank >= minimum.rank]
        rules.append(
            {
                "entity": entity.value,
                "action": draw(st.sampled_from(allowed)).api_value,
                "threshold": draw(st.floats(0, 1) | st.sampled_from([0, 1])),
            }
        )
    document = default_policy_document()
    document["rules"] = rules
    document["supported_languages"] = draw(
        st.lists(st.sampled_from(["de", "en", "fr"]), min_size=1, max_size=3, unique=True)
    )
    document["custom_terms"] = draw(custom_terms)
    return document


json_values = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(-3, 70)
    | st.floats(allow_nan=True, allow_infinity=True)
    | st.text(max_size=6),
    lambda children: (
        st.lists(children, max_size=3) | st.dictionaries(st.text(max_size=6), children, max_size=3)
    ),
    max_leaves=8,
)


def expected_action(finding: Finding, policy: PolicySnapshot) -> Action:
    """Independent oracle: policy rule (deny by default) raised to the platform minimum."""
    configured = policy.entity_actions.get(finding.entity, Action.BLOCK)
    floor = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[finding.entity], Action.ALLOW)
    return configured if configured.rank >= floor.rank else floor


def action_per_char(found: list[Finding], policy: PolicySnapshot) -> dict[int, Action]:
    """Strongest action of the findings covering each code point."""
    result: dict[int, Action] = {}
    for finding in found:
        action = expected_action(finding, policy)
        for char in range(finding.start, finding.end):
            current = result.get(char, Action.ALLOW)
            result[char] = action if action.rank > current.rank else current
    return result
