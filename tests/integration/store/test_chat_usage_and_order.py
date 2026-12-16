"""Chat use case on the SQLite store: provider tokens on failed paths (usage_daily and audit end)
and the order of start and end event of an input rejection. Real privacy core with the
heuristic detector, scripted provider, synthetic values only."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from gateway.adapters.providers.demo import DemoProvider
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.api.data import routes as data_routes
from gateway.api.deps import data_plane_principal
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.domain.auth import Principal
from gateway.domain.providers import (
    MAX_TOKEN_COUNT,
    CanonicalRequest,
    CanonicalResponse,
    FinishReason,
    ProviderError,
    ProviderReason,
    TokenUsage,
)
from gateway.domain.stores import AuditRecord, Stores, UsageDay
from gw_privacy import pipeline
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import (
    Action,
    BlockReason,
    ClassificationContext,
    DetectionResult,
    OutputCheckResult,
)

from tests.integration.data_plane.fakes import FakeRegistry, RecordingProvider, demo_route
from tests.integration.store.conftest import make_settings

DAY = date(2026, 12, 16)
START = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)
PRINCIPAL = Principal(kind="api_key", actor_ref="act_client0001", key_id="key-0001")
#: Synthetic AHV number (valid check digit), assembled at runtime.
AHV = ".".join(("756", "1234", "5678", "97"))


class TickingClock:
    """Every call is one second later than the one before."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


class IncompleteDetector:
    """Detector whose runtime always fails: every request ends in 503 (fail closed)."""

    @property
    def label(self) -> str:
        return "heuristic"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        return DetectionResult.incomplete("TIMEOUT", detector=self.label)


class Plane:
    def __init__(self, client: TestClient, provider: RecordingProvider, stores: Stores) -> None:
        self.client = client
        self.provider = provider
        self.stores = stores

    def chat(self, text: str) -> httpx.Response:
        return self.client.post(
            "/v1/chat/completions",
            json={"model": "demo", "messages": [{"role": "user", "content": text}]},
        )

    def usage(self) -> UsageDay:
        [day] = self.stores.usage.report(start=DAY, end=DAY)
        return day

    def events(self, response: httpx.Response) -> list[AuditRecord]:
        request_id = response.headers["x-request-id"]
        rows = [r for r in self.stores.audit.list() if r.request_id == request_id]
        return sorted(rows, key=lambda r: r.event_type != "request.started")


@pytest.fixture
def make_plane(stores: Stores, db_path: Path) -> Iterator[object]:
    clients: list[TestClient] = []

    def factory(detector: LocalClassifier | None = None) -> Plane:
        config = make_settings(db_path)
        provider = RecordingProvider()
        services = Services(
            settings=config,
            secrets=InMemoryProviderSecrets(),
            stores=stores,
            providers=FakeRegistry(provider, [demo_route()]),
            detector=detector or HeuristicDetector(),
            clock=TickingClock(),
        )
        app = create_app(config, services=services)
        app.dependency_overrides[data_plane_principal] = lambda: PRINCIPAL
        client = TestClient(app)
        clients.append(client)
        return Plane(client, provider, stores)

    yield factory
    for client in clients:
        client.close()


@pytest.fixture
def plane(make_plane: object) -> Plane:
    assert callable(make_plane)
    built = make_plane()
    assert isinstance(built, Plane)
    return built


def _answer(text: str, finish_reason: FinishReason, usage: TokenUsage) -> object:
    def respond(request: CanonicalRequest) -> CanonicalResponse:
        return CanonicalResponse(text=text, finish_reason=finish_reason, usage=usage)

    return respond


# --- (a) Provider tokens on failed paths --------------------------------------------------------


def test_refused_provider_answer_counts_the_reported_tokens(plane: Plane) -> None:
    """Empty answer at the limit (reasoning used it up): 502, but the provider billed tokens."""
    refused = ProviderError(ProviderReason.RESPONSE_SCHEMA).with_usage(
        TokenUsage(input_tokens=17, output_tokens=2048)
    )
    plane.provider.error = refused
    response = plane.chat("Bitte fasse den Ablauf zusammen.")
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "PROVIDER_ERROR"
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 17, 2048)
    end = plane.events(response)[-1]
    assert (end.event_type, end.tokens_in, end.tokens_out) == ("request.failed", 17, 2048)


@pytest.mark.parametrize(
    "error",
    [
        ProviderError(ProviderReason.READ_TIMEOUT),
        ProviderError(ProviderReason.UPSTREAM_UNAVAILABLE, upstream_status=503),
        ProviderError(ProviderReason.RESPONSE_SCHEMA),  # answer without counts
        RuntimeError("adapter defect"),
    ],
    ids=["timeout", "http-error", "no-counts", "defect"],
)
def test_failure_without_reported_tokens_counts_zero(plane: Plane, error: Exception) -> None:
    plane.provider.error = error
    response = plane.chat("Bitte fasse den Ablauf zusammen.")
    assert response.status_code in (502, 504)
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 0, 0)
    end = plane.events(response)[-1]
    assert (end.tokens_in, end.tokens_out) == (None, None)


def test_answer_empty_after_the_output_check_counts_the_tokens(plane: Plane) -> None:
    """One unfinished word at the limit: the output check leaves nothing (R-17-11), 502."""
    plane.provider.respond = _answer("Zusammenfass", "length", TokenUsage(12, 1))  # type: ignore[assignment]
    response = plane.chat("Bitte fasse den Ablauf zusammen.")
    assert response.status_code == 502
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 12, 1)
    end = plane.events(response)[-1]
    assert (end.event_type, end.tokens_in, end.tokens_out) == ("request.failed", 12, 1)


def test_demo_answer_cut_to_nothing_counts_the_demo_tokens(plane: Plane) -> None:
    """Offline demo provider with ``max_tokens`` 1: one cut word, nothing left after the
    output check (502). The simulated counts (one per word) still go into usage_daily."""
    plane.provider.respond = lambda request: DemoProvider().complete(request, timeout_s=1.0)
    response = plane.client.post(
        "/v1/chat/completions",
        json={
            "model": "demo",
            "messages": [{"role": "user", "content": "Bitte fasse den Ablauf zusammen."}],
            "max_tokens": 1,
        },
    )
    assert response.status_code == 502
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 5, 1)


def test_answer_blocked_by_the_output_check_counts_the_tokens(plane: Plane) -> None:
    plane.provider.respond = _answer(  # type: ignore[assignment]
        f"Die Nummer lautet {AHV}.", "stop", TokenUsage(9, 6)
    )
    response = plane.chat("Bitte nenne eine Versichertennummer.")
    assert response.status_code == 403
    assert response.json()["error"]["details"]["stage"] == "output"
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 9, 6)
    assert day.decision_counts == {"block": 1}
    end = plane.events(response)[-1]
    assert (end.event_type, end.tokens_in, end.tokens_out) == ("request.blocked", 9, 6)


def test_answer_withheld_by_a_failing_output_check_counts_the_tokens(
    plane: Plane, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: object, **kwargs: object) -> object:
        raise RuntimeError("output check defect")

    monkeypatch.setattr(pipeline, "check_output", broken)
    plane.provider.respond = _answer("Alles klar.", "stop", TokenUsage(8, 3))  # type: ignore[assignment]
    response = plane.chat("Bitte bestätige den Termin.")
    assert response.status_code == 503
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 8, 3)


def test_answer_withheld_by_an_incomplete_output_check_counts_the_tokens(
    plane: Plane, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The output check blocks without a policy reason (detection incomplete): 503, and the
    end event keeps the output decision and the provider's tokens."""

    def incomplete(*args: object, **kwargs: object) -> OutputCheckResult:
        return OutputCheckResult(
            decision=Action.BLOCK, block_reason=BlockReason.DETECTION_INCOMPLETE
        )

    monkeypatch.setattr(pipeline, "check_output", incomplete)
    plane.provider.respond = _answer("Alles klar.", "stop", TokenUsage(8, 3))  # type: ignore[assignment]
    response = plane.chat("Bitte bestätige den Termin.")
    assert response.status_code == 503
    error = response.json()["error"]
    assert (error["code"], error["details"]["stage"]) == ("PRIVACY_UNAVAILABLE", "output")
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 8, 3)
    start, end = plane.events(response)
    assert (start.event_type, end.event_type) == ("request.started", "request.failed")
    assert (end.decision, end.provider_dispatched) == ("block", True)
    assert (end.tokens_in, end.tokens_out) == (8, 3)


def test_unexpected_error_after_the_answer_counts_the_tokens(
    plane: Plane, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Building the response fails after the output check: the generic handler answers 503
    and counts the tokens of the withheld answer once."""

    def broken(result: object) -> object:
        raise RuntimeError("render defect")

    monkeypatch.setattr(data_routes, "_render_chat", broken)
    plane.provider.respond = _answer("Alles klar.", "stop", TokenUsage(8, 3))  # type: ignore[assignment]
    response = plane.chat("Bitte bestätige den Termin.")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 8, 3)
    start, end = plane.events(response)
    assert (start.event_type, end.event_type) == ("request.started", "request.failed")
    assert (end.tokens_in, end.tokens_out) == (8, 3)


def test_failure_before_sending_never_counts_tokens(plane: Plane) -> None:
    """A defective port reports a not-sent failure with counts: nothing was sent, so there is
    nothing the provider could bill."""
    plane.provider.error = ProviderError(
        ProviderReason.CONFIG_INVALID, usage=TokenUsage(input_tokens=5, output_tokens=5)
    )
    response = plane.chat("Bitte fasse den Ablauf zusammen.")
    assert response.status_code == 502
    assert response.json()["error"]["details"]["provider_dispatched"] is False
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 0, 0)
    start, end = plane.events(response)
    assert (start.event_type, end.event_type) == ("request.started", "request.failed")
    assert end.provider_dispatched is False
    assert (end.tokens_in, end.tokens_out) == (None, None)


#: Counts outside 0 to ``MAX_TOKEN_COUNT``, which no shipped adapter passes on (they count such
#: values as 0). 2**63 does not fit an SQLite integer: before the bound, the store refused the
#: usage row and the audit end event of such a request.
IMPLAUSIBLE_USAGES = [
    TokenUsage(input_tokens=2**63, output_tokens=3),
    TokenUsage(input_tokens=8, output_tokens=MAX_TOKEN_COUNT + 1),
    TokenUsage(input_tokens=-1, output_tokens=3),
]
IMPLAUSIBLE_IDS = ["beyond-sqlite", "above-bound", "negative"]


@pytest.mark.parametrize("usage", IMPLAUSIBLE_USAGES, ids=IMPLAUSIBLE_IDS)
def test_refused_answer_with_implausible_token_counts_counts_zero(
    plane: Plane, usage: TokenUsage
) -> None:
    """A defective port refuses an answer and attaches counts outside the plausibility bound:
    the counts are ignored, and start event, end event and usage row are written with 0/0."""
    plane.provider.error = ProviderError(ProviderReason.RESPONSE_SCHEMA, usage=usage)
    response = plane.chat("Bitte fasse den Ablauf zusammen.")
    assert response.status_code == 502
    error = response.json()["error"]
    assert (error["code"], error["details"]["provider_dispatched"]) == ("PROVIDER_ERROR", True)
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 0, 0)
    start, end = plane.events(response)
    assert (start.event_type, end.event_type) == ("request.started", "request.failed")
    assert end.provider_dispatched is True
    assert (end.tokens_in, end.tokens_out) == (None, None)


def test_answer_with_token_counts_at_the_bound_is_counted(plane: Plane) -> None:
    plane.provider.respond = _answer(  # type: ignore[assignment]
        "Alles klar.", "stop", TokenUsage(input_tokens=MAX_TOKEN_COUNT, output_tokens=3)
    )
    response = plane.chat("Bitte bestätige den Termin.")
    assert response.status_code == 200
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, MAX_TOKEN_COUNT, 3)
    end = plane.events(response)[-1]
    assert (end.event_type, end.tokens_in, end.tokens_out) == (
        "request.succeeded",
        MAX_TOKEN_COUNT,
        3,
    )


def _malformed_usage(input_tokens: object, output_tokens: object) -> TokenUsage:
    """Counts of the wrong type, as a defective port might build them."""
    return TokenUsage(input_tokens=input_tokens, output_tokens=output_tokens)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "usage",
    [
        None,
        {"input_tokens": 8, "output_tokens": 3},
        _malformed_usage("8", 3),
        _malformed_usage(8, None),
        _malformed_usage(True, 3),
        _malformed_usage(8.0, 3),
        *IMPLAUSIBLE_USAGES,
    ],
    ids=[
        "none",
        "mapping",
        "text-count",
        "missing-count",
        "bool-count",
        "float-count",
        *IMPLAUSIBLE_IDS,
    ],
)
def test_answer_with_malformed_token_counts_is_refused(plane: Plane, usage: object) -> None:
    """A defective port returns an answer whose usage is no well-formed ``TokenUsage`` or
    breaks the plausibility bound: it is refused like any answer with an invalid schema (502),
    with start and end event and without counting anything."""

    def respond(request: CanonicalRequest) -> CanonicalResponse:
        return CanonicalResponse(text="Alles klar.", finish_reason="stop", usage=usage)  # type: ignore[arg-type]

    plane.provider.respond = respond
    response = plane.chat("Bitte bestätige den Termin.")
    assert response.status_code == 502
    error = response.json()["error"]
    assert (error["code"], error["details"]["provider_dispatched"]) == ("PROVIDER_ERROR", True)
    day = plane.usage()
    assert (day.requests, day.tokens_in, day.tokens_out) == (1, 0, 0)
    start, end = plane.events(response)
    assert (start.event_type, end.event_type) == ("request.started", "request.failed")
    assert (end.tokens_in, end.tokens_out) == (None, None)


# --- (c) Start before end on input rejections ---------------------------------------------------


def _assert_start_not_after_end(plane: Plane, response: httpx.Response, event_type: str) -> None:
    start, end = plane.events(response)
    assert (start.event_type, end.event_type) == ("request.started", event_type)
    assert start.occurred_at <= end.occurred_at
    assert plane.provider.requests == []


def test_input_block_writes_start_before_end(plane: Plane) -> None:
    response = plane.chat(f"Meine Versichertennummer ist {AHV}.")
    assert response.status_code == 403
    _assert_start_not_after_end(plane, response, "request.blocked")


def test_input_failure_writes_start_before_end(make_plane: object) -> None:
    assert callable(make_plane)
    plane = make_plane(IncompleteDetector())
    response = plane.chat("Bitte fasse den Ablauf zusammen.")
    assert response.status_code == 503
    _assert_start_not_after_end(plane, response, "request.failed")
