"""Fixtures and small fakes for D1-05 tests. Only synthetic values.

The rule scanner (D1-03), the policy engine and the overlap resolution (D1-04) are developed in
parallel. Unit tests replace them with the fakes below via ``monkeypatch``; the integration
tests in ``test_integration.py`` use the real modules and skip while they are stubs.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterator, Sequence
from dataclasses import dataclass, field

import pytest
from gw_privacy import policy as policy_engine
from gw_privacy import resolve, rules
from gw_privacy.policy.defaults import DEFAULT_ENTITY_ACTIONS
from gw_privacy.testing import ScriptedDetector
from gw_privacy.types import (
    PLACEHOLDER_PATTERN,
    Action,
    ClassificationContext,
    DataClass,
    DetectionResult,
    DetectionStatus,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
)

# Synthetic values. IBAN and AHV have valid check digits (see docs/quality/testfaelle/t04-*).
IBAN = "CH45 0000 0000 0987 6543 2"
AHV = "756.0000.0000.71"
#: Forms that fit into the placeholder grammar (upper case letters, digits, underscores).
COMPACT_IBAN = IBAN.replace(" ", "")
COMPACT_AHV = AHV.replace(".", "")
#: Synthetic access key in a known prefix format, assembled at runtime for secret scanners.
ACCESS_KEY = "AKIA" + "Z" * 16

# Boundaries are letters and digits only, so values are also found next to "_" or "[". The
# look-behind and the possessive quantifier keep the e-mail pattern linear on long input.
_PATTERNS: tuple[tuple[EntityType, re.Pattern[str]], ...] = (
    (
        EntityType.EMAIL,
        re.compile(
            r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]++@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,}"
        ),
    ),
    (EntityType.IBAN, re.compile(r"(?<![A-Za-z0-9])CH\d{2}(?: ?\d{4}){4} ?\d(?!\d)")),
    (EntityType.CH_AHV, re.compile(r"(?<!\d)756(?:\.?\d{4}){2}\.?\d{2}(?!\d)")),
    (EntityType.SECRET, re.compile(r"(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![0-9A-Z])")),
)


def make_policy(**overrides: Action) -> PolicySnapshot:
    """Default D1 policy; ``overrides`` maps entity names to actions (e.g. ``PERSON=ALLOW``)."""
    actions = dict(DEFAULT_ENTITY_ACTIONS)
    for name, action in overrides.items():
        actions[EntityType(name)] = action
    return PolicySnapshot(policy_id="pol-test", version=1, entity_actions=actions)


@dataclass
class FakeScanner:
    """Regex stand-in for ``rules.scan``: e-mail, Swiss IBAN, AHV, access key, custom terms."""

    calls: list[int] = field(default_factory=list)
    error: Exception | None = None

    def __call__(self, text: str, *, custom_terms: Sequence[str] = ()) -> list[Finding]:
        self.calls.append(len(text))
        if self.error is not None:
            raise self.error
        findings = [
            Finding(entity, match.start(), match.end(), Source.RULE, recognizer="fake")
            for entity, pattern in _PATTERNS
            for match in pattern.finditer(text)
        ]
        for term in custom_terms:
            bounded = rf"(?<![^\W_]){re.escape(term)}(?![^\W_])"
            for match in re.finditer(bounded, text, flags=re.IGNORECASE):
                findings.append(
                    Finding(EntityType.CONFIDENTIAL, match.start(), match.end(), Source.RULE)
                )
        return sorted(findings, key=lambda item: (item.start, item.end))


def shape_skipping(scanner: FakeScanner) -> Callable[..., list[Finding]]:
    """``scanner`` that reports nothing inside a ``PLACEHOLDER_PATTERN`` match (strict reading of
    the scan contract), to prove that forged tokens cannot hide a value from the pipeline."""

    def scan(text: str, *, custom_terms: Sequence[str] = ()) -> list[Finding]:
        shapes = [match.span() for match in PLACEHOLDER_PATTERN.finditer(text)]
        return [
            finding
            for finding in scanner(text, custom_terms=custom_terms)
            if not any(start <= finding.start and finding.end <= end for start, end in shapes)
        ]

    return scan


def fake_resolve(findings: Sequence[Finding], policy: PolicySnapshot) -> list[Finding]:
    """Cluster union labelled by the winner (spannen-zusammenfuehrung, simplified).

    Protective findings are merged per cluster; ALLOW clusters that touch a protective segment
    are dropped instead of split, which is good enough for tests.
    """

    def key(item: Finding) -> tuple[int, int, int, int, str]:
        rule_first = 0 if item.source is Source.RULE else 1
        rank = policy.action_for(item.entity).rank
        return (-rank, rule_first, -item.length, item.start, item.entity)

    def merge(items: list[Finding]) -> list[Finding]:
        clusters: list[list[Finding]] = []
        for item in sorted(items, key=lambda entry: (entry.start, entry.end)):
            if clusters and item.start < max(member.end for member in clusters[-1]):
                clusters[-1].append(item)
            else:
                clusters.append([item])
        return [
            Finding(
                min(cluster, key=key).entity,
                min(member.start for member in cluster),
                max(member.end for member in cluster),
                min(cluster, key=key).source,
            )
            for cluster in clusters
        ]

    protective = merge([f for f in findings if policy.action_for(f.entity) is not Action.ALLOW])
    allowed = [
        item
        for item in merge([f for f in findings if policy.action_for(f.entity) is Action.ALLOW])
        if not any(item.overlaps(other) for other in protective)
    ]
    return sorted(protective + allowed, key=lambda item: (item.start, item.end))


def fake_decide(
    findings: Sequence[Finding],
    flags: Collection[DataClass],
    policy: PolicySnapshot,
    *,
    detection_complete: bool,
) -> Action:
    if not detection_complete:
        return Action.BLOCK
    actions = [policy.action_for(item.entity) for item in findings]
    actions += [policy.action_for_class(flag) for flag in flags]
    return Action.strongest(actions)


def names_detector(
    *names: str,
    source: Source = Source.HEURISTIC,
    flags: frozenset[DataClass] = frozenset(),
    label: str = "heuristic",
) -> ScriptedDetector:
    """Detector that marks every occurrence of ``names`` as PERSON."""

    def script(text: str, context: ClassificationContext) -> DetectionResult:
        findings = tuple(
            Finding(EntityType.PERSON, match.start(), match.end(), source, recognizer="names")
            for name in names
            for match in re.finditer(re.escape(name), text)
        )
        return DetectionResult(
            status=DetectionStatus.COMPLETE, findings=findings, flags=flags, detector=label
        )

    return ScriptedDetector(script, label=label)


def span_of(text: str, value: str, entity: EntityType, start: int = 0) -> Finding:
    """Finding for the first occurrence of ``value`` in ``text`` at or after ``start``."""
    index = text.index(value, start)
    return Finding(entity, index, index + len(value), Source.RULE)


@pytest.fixture
def policy() -> PolicySnapshot:
    return make_policy()


@pytest.fixture
def scanner(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeScanner]:
    """Replace scan, overlap resolution and decide by the fakes above."""
    fake = FakeScanner()
    monkeypatch.setattr(rules, "scan", fake)
    monkeypatch.setattr(resolve, "resolve_overlaps", fake_resolve)
    monkeypatch.setattr(policy_engine, "decide", fake_decide)
    yield fake
