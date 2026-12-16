"""In-memory fakes for the data plane tests (D1-08). Synthetic values only.

* ``FakeCore`` stands in for ``pipeline.inspect``, ``pipeline.check_output`` and
  ``policy.parse_policy`` (D1-04/D1-05 are implemented in parallel).
* Fake stores record metadata events and can be switched to fail.
* ``RecordingProvider`` and ``FakeRegistry`` record every port call.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any

from gateway.domain.providers import (
    CanonicalRequest,
    CanonicalResponse,
    ModelRoute,
    TokenUsage,
)
from gateway.domain.stores import (
    DEMO_ADMIN_ACTOR,
    RequestEventEnd,
    RequestEventStart,
    StoredPolicy,
    StoreError,
)
from gw_privacy.policy.defaults import DEFAULT_ENTITY_ACTIONS, default_policy_document
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import (
    ENTITY_DATA_CLASS,
    PLACEHOLDER_PATTERN,
    REDACTED_TOKEN,
    UNKNOWN_PLACEHOLDER_TOKEN,
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    EntityType,
    InspectionResult,
    OutputCheckResult,
    PolicySnapshot,
)

FIXED_NOW = datetime(2026, 12, 15, 17, 30, tzinfo=UTC)
POLICY_ID = "00000000-0000-4000-8000-0000000000b1"
UPSTREAM_ID = "upstream-test-id"

# Synthetic values (check digits verified: IBAN MOD-97 = 1, AHV EAN-13 check digit 7).
PERSON_NAME = "Anna Muster"
EMAIL = "anna.muster@example.com"
IBAN = "CH52 0000 0000 0123 4567 8"
AHV = "756.1234.5678.97"
CANARY = "KANARIE-D108-zitronenfalter"
#: Must never appear in logs, audit records, usage records or error bodies.
CANARIES = (PERSON_NAME, EMAIL, IBAN, AHV, CANARY)

_VALUES: Mapping[str, tuple[EntityType, str]] = {
    PERSON_NAME: (EntityType.PERSON, "[PERSON_1]"),
    EMAIL: (EntityType.EMAIL, "[EMAIL_1]"),
    IBAN: (EntityType.IBAN, REDACTED_TOKEN),
    AHV: (EntityType.CH_AHV, REDACTED_TOKEN),
}


def snapshot(version: int = 1) -> PolicySnapshot:
    return PolicySnapshot(
        policy_id=POLICY_ID, version=version, entity_actions=dict(DEFAULT_ENTITY_ACTIONS)
    )


class FakeCore:
    """Deterministic stand-in for the privacy core: literal synthetic values only."""

    def __init__(self) -> None:
        self.inspect_calls: list[tuple[str, ...]] = []
        self.output_calls: list[dict[str, Any]] = []
        self.parse_calls = 0
        self.inspect_override: Callable[[Sequence[str]], InspectionResult] | None = None
        self.output_override: Callable[[str], OutputCheckResult] | None = None
        self.parse_error: Exception | None = None

    def parse_policy(
        self, document: Mapping[str, object], *, policy_id: str, version: int
    ) -> PolicySnapshot:
        self.parse_calls += 1
        if self.parse_error is not None:
            raise self.parse_error
        return PolicySnapshot(
            policy_id=policy_id, version=version, entity_actions=dict(DEFAULT_ENTITY_ACTIONS)
        )

    def inspect(
        self, texts: Sequence[str], policy: PolicySnapshot, detector: LocalClassifier
    ) -> InspectionResult:
        self.inspect_calls.append(tuple(texts))
        if self.inspect_override is not None:
            return self.inspect_override(texts)
        label = detector.label
        try:
            results = [detector.classify(text, ClassificationContext()) for text in texts]
        except Exception:  # noqa: BLE001 - mirrors the facade contract
            return _blocked({}, BlockReason.INTERNAL_ERROR, label)
        if not all(result.complete for result in results):
            return _blocked({}, BlockReason.DETECTION_INCOMPLETE, label)
        counts: Counter[DataClass] = Counter()
        actions: list[Action] = []
        issued: set[str] = {REDACTED_TOKEN}
        transformed: list[str] = []
        for original in texts:
            text = original
            for value, (entity, placeholder) in _VALUES.items():
                hits = text.count(value)
                if not hits:
                    continue
                counts[ENTITY_DATA_CLASS[entity]] += hits
                action = policy.action_for(entity)
                actions.append(action)
                if action is Action.PSEUDONYMIZE:
                    text = text.replace(value, placeholder)
                    issued.add(placeholder)
                elif action is Action.REDACT:
                    text = text.replace(value, REDACTED_TOKEN)
            transformed.append(text)
        decision = Action.strongest(actions)
        if decision is Action.BLOCK:
            return _blocked(dict(counts), BlockReason.POLICY, label)
        return InspectionResult(
            decision=decision,
            category_counts=dict(counts),
            transformed_texts=tuple(transformed),
            known_placeholders=frozenset(issued),
            detector=label,
        )

    def check_output(
        self,
        text: str,
        known_placeholders: frozenset[str],
        policy: PolicySnapshot,
        detector: LocalClassifier | None = None,
        *,
        truncated: bool = False,
    ) -> OutputCheckResult:
        self.output_calls.append({"known": known_placeholders, "truncated": truncated})
        if self.output_override is not None:
            return self.output_override(text)
        counts: Counter[DataClass] = Counter()
        if AHV in text:
            return OutputCheckResult(
                decision=Action.BLOCK,
                category_counts={DataClass.CH_ID: text.count(AHV)},
                block_reason=BlockReason.POLICY,
            )
        decision = Action.ALLOW
        for value in (IBAN, EMAIL, PERSON_NAME):
            if value in text:
                counts[ENTITY_DATA_CLASS[_VALUES[value][0]]] += text.count(value)
                text = text.replace(value, REDACTED_TOKEN)
                decision = Action.REDACT
        unknown = 0

        def _replace(match: Any) -> str:
            nonlocal unknown
            if match.group(0) in known_placeholders:
                return str(match.group(0))
            unknown += 1
            return UNKNOWN_PLACEHOLDER_TOKEN

        text = PLACEHOLDER_PATTERN.sub(_replace, text)
        return OutputCheckResult(
            decision=decision,
            text=text,
            category_counts=dict(counts),
            placeholders_unknown=unknown,
        )


def _blocked(counts: dict[DataClass, int], reason: BlockReason, label: str) -> InspectionResult:
    return InspectionResult(
        decision=Action.BLOCK,
        category_counts=counts,
        detector=label,
        detection_complete=reason is not BlockReason.DETECTION_INCOMPLETE,
        block_reason=reason,
    )


class FakePolicyStore:
    def __init__(self) -> None:
        self.missing = False
        self.error: Exception | None = None
        self.version = 1
        self.calls = 0

    def active(self) -> StoredPolicy | None:
        self.calls += 1
        if self.error is not None:
            raise self.error
        if self.missing:
            return None
        return StoredPolicy(
            policy_id=POLICY_ID,
            version=self.version,
            status="active",
            route="external-approved",
            digest="0" * 64,
            created_at=FIXED_NOW,
            created_by=DEMO_ADMIN_ACTOR,
            activated_at=FIXED_NOW,
            definition=default_policy_document(),
        )

    def get(self, policy_id: str) -> StoredPolicy | None:
        raise NotImplementedError

    def list(self, *, limit: int = 50) -> list[StoredPolicy]:
        raise NotImplementedError

    def create(self, definition: Mapping[str, object], *, actor: str) -> StoredPolicy:
        raise NotImplementedError

    def activate(self, policy_id: str, *, actor: str) -> StoredPolicy:
        raise NotImplementedError


class FakeAuditStore:
    def __init__(self) -> None:
        self.starts: list[RequestEventStart] = []
        self.finishes: list[RequestEventEnd] = []
        self.fail_start = False
        self.fail_finish = False

    def start(self, event: RequestEventStart) -> None:
        if self.fail_start:
            raise StoreError()
        self.starts.append(event)

    def finish(self, event: RequestEventEnd) -> None:
        if self.fail_finish:
            raise StoreError()
        self.finishes.append(event)

    def admin_event(self, **_: object) -> None:
        raise NotImplementedError

    def list(self, **_: object) -> list[object]:
        return []


class FakeUsageStore:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []
        self.fail = False

    def record(
        self,
        *,
        day: date,
        route: str,
        decision: str,
        category_counts: Mapping[str, int],
        tokens_in: int,
        tokens_out: int,
    ) -> None:
        if self.fail:
            raise StoreError()
        self.records.append(
            {
                "day": day,
                "route": route,
                "decision": decision,
                "category_counts": dict(category_counts),
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
            }
        )

    def report(self, *, start: date, end: date) -> list[object]:
        return []


class UnusedStore:
    """API keys, provider configs and the unit of work are not used by the data plane use cases."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError("store not expected in the data plane")


def echo_answer(request: CanonicalRequest) -> CanonicalResponse:
    """Demo-like answer that repeats the last (transformed) message."""
    return CanonicalResponse(
        text="Antwort zu: " + request.messages[-1].content,
        finish_reason="stop",
        usage=TokenUsage(input_tokens=12, output_tokens=7),
    )


class RecordingProvider:
    """Provider port double: records requests, answers or raises as configured."""

    def __init__(self) -> None:
        self.requests: list[CanonicalRequest] = []
        self.timeouts: list[float] = []
        self.respond: Callable[[CanonicalRequest], CanonicalResponse] = echo_answer
        self.error: Exception | None = None

    @property
    def provider_id(self) -> str:
        return "demo"

    def complete(self, request: CanonicalRequest, *, timeout_s: float) -> CanonicalResponse:
        self.requests.append(request)
        self.timeouts.append(timeout_s)
        if self.error is not None:
            raise self.error
        return self.respond(request)


def demo_route(alias: str = "demo") -> ModelRoute:
    return ModelRoute(
        alias=alias, provider_id="demo", provider_model=UPSTREAM_ID, display_name="Demo"
    )


class FakeRegistry:
    def __init__(self, provider: RecordingProvider, routes: Sequence[ModelRoute]) -> None:
        self.provider = provider
        self.route_list = list(routes)
        self.resolve_calls: list[str] = []
        self.routes_calls = 0
        self.error: Exception | None = None

    def routes(self) -> list[ModelRoute]:
        self.routes_calls += 1
        if self.error is not None:
            raise self.error
        return list(self.route_list)

    def resolve(self, alias: str) -> tuple[ModelRoute, RecordingProvider] | None:
        self.resolve_calls.append(alias)
        if self.error is not None:
            raise self.error
        for route in self.route_list:
            if route.alias == alias:
                return route, self.provider
        return None
