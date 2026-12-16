"""``POST /v1/chat/completions`` against fakes (D1-08; T01, T03, T04, T10, T14)."""

from __future__ import annotations

import dataclasses
from typing import Any

import httpx
import pytest
from gateway.api.data import routes as data_routes
from gateway.application.data.chat import DEFAULT_MAX_TOKENS
from gateway.application.data.errors import OUTPUT_BLOCKED_MESSAGE
from gateway.domain.providers import (
    TIMEOUT_REASONS,
    CanonicalRequest,
    CanonicalResponse,
    ProviderError,
    ProviderReason,
    TokenUsage,
)
from gateway.domain.stores import StoreError
from gateway.platform.errors import MESSAGES, ErrorCode
from gw_privacy.policy import PolicyError
from gw_privacy.testing import FailingDetector, StaticDetector
from gw_privacy.types import (
    Action,
    BlockReason,
    DataClass,
    DetectionResult,
    InspectionResult,
    OutputCheckResult,
)
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tests.integration.data_plane.conftest import (
    SESSION_PRINCIPAL,
    DataPlane,
    PlaneFactory,
    data_log_events,
)
from tests.integration.data_plane.fakes import (
    AHV,
    CANARIES,
    CANARY,
    EMAIL,
    FIXED_NOW,
    IBAN,
    PERSON_NAME,
    POLICY_ID,
    UPSTREAM_ID,
)

PII_TEXT = f"Bitte schreibe an {PERSON_NAME} ({EMAIL}) wegen des Termins."


def _assert_no_raw_values(text: str) -> None:
    for value in (PERSON_NAME, EMAIL, IBAN, AHV):
        assert value not in text


def _records_text(plane: DataPlane) -> str:
    events = [dataclasses.asdict(e) for e in [*plane.audit.starts, *plane.audit.finishes]]
    return repr(events) + repr(plane.usage.records)


def _error(response: httpx.Response, code: ErrorCode, status: int) -> dict[str, Any]:
    assert response.status_code == status
    body = response.json()
    error = body["error"]
    assert error["code"] == code.value
    assert error["request_id"] == response.headers["x-request-id"]
    assert response.headers["x-should-retry"] == "false"
    assert response.headers["cache-control"] == "no-store"
    _assert_no_raw_values(response.text)
    return dict(error)


# --- success path -------------------------------------------------------------------------


def test_success_returns_checked_answer_with_privacy_summary(plane: DataPlane) -> None:
    response = plane.chat(PII_TEXT, max_tokens=300)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == response.headers["x-request-id"]
    assert body["object"] == "chat.completion"
    assert body["created"] == int(FIXED_NOW.timestamp())
    assert body["model"] == "demo"
    assert body["choices"] == [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": (
                    "Antwort zu: Bitte schreibe an [PERSON_1] ([EMAIL_1]) wegen des Termins."
                ),
            },
            "finish_reason": "stop",
        }
    ]
    assert body["usage"] == {"prompt_tokens": 12, "completion_tokens": 7, "total_tokens": 19}
    assert body["privacy"] == {
        "decision": "pseudonymize",
        "input": {"decision": "pseudonymize", "category_counts": {"PERSON": 1, "CONTACT": 1}},
        "output": {"decision": "allow", "category_counts": {}},
    }
    assert response.headers["x-privacy-decision"] == "pseudonymize"
    assert response.headers["x-policy-version"] == "1"
    assert response.headers["cache-control"] == "no-store"
    _assert_no_raw_values(response.text)


def test_provider_receives_only_transformed_text(plane: DataPlane) -> None:
    """T01 / AK-09.2 / AK-09.3: every message is checked; only transformed text leaves."""
    history = (f"Kontakt: {EMAIL}", "Notiert.", f"Und {PERSON_NAME}, bitte. {CANARY}")
    response = plane.chat(*history, max_tokens=64)

    assert response.status_code == 200
    assert plane.core.inspect_calls == [history]
    [request] = plane.provider.requests
    assert isinstance(request, CanonicalRequest)
    assert [m.role for m in request.messages] == ["user", "assistant", "user"]
    assert [m.content for m in request.messages] == [
        "Kontakt: [EMAIL_1]",
        "Notiert.",
        f"Und [PERSON_1], bitte. {CANARY}",
    ]
    assert request.provider_model == UPSTREAM_ID
    assert request.max_tokens == 64
    assert request.request_id == response.headers["x-request-id"]
    assert plane.provider.timeouts == [plane.services.settings.provider_timeout_s]
    _assert_no_raw_values(repr(request))


def test_missing_max_tokens_uses_server_default(plane: DataPlane) -> None:
    assert plane.chat("Hallo").status_code == 200
    assert plane.provider.requests[0].max_tokens == DEFAULT_MAX_TOKENS <= 2048


def test_usage_is_omitted_when_provider_reports_none(plane: DataPlane) -> None:
    plane.provider.respond = lambda request: CanonicalResponse(text="Gern.", finish_reason="stop")
    response = plane.chat("Hallo")
    assert response.status_code == 200
    assert "usage" not in response.json()


def test_session_principal_is_accepted(make_plane: PlaneFactory) -> None:
    plane = make_plane(principal=SESSION_PRINCIPAL)
    assert plane.chat("Hallo").status_code == 200
    assert plane.audit.starts[0].actor_ref == SESSION_PRINCIPAL.actor_ref


def test_audit_and_usage_hold_metadata_only(plane: DataPlane) -> None:
    """Section 04 allowlist: decision, counts, policy version, ids, route, status; no text."""
    response = plane.chat(PII_TEXT + " " + CANARY)
    assert response.status_code == 200
    rid = response.headers["x-request-id"]

    [start] = plane.audit.starts
    assert start.request_id == rid
    assert start.endpoint == "chat"
    assert start.actor_ref == "act_client0001"
    assert start.route == "demo"
    assert start.provider_id == "demo"
    assert start.policy_id == POLICY_ID
    assert start.policy_version == 1
    assert start.decision == "pseudonymize"
    assert dict(start.category_counts) == {"PERSON": 1, "CONTACT": 1}
    [end] = plane.audit.finishes
    assert end.request_id == rid
    assert end.status == "succeeded"
    assert end.error_code is None
    assert end.provider_dispatched is True
    assert end.output_decision == "allow"
    assert (end.tokens_in, end.tokens_out) == (12, 7)
    [usage] = plane.usage.records
    assert usage["route"] == "demo"
    assert usage["decision"] == "pseudonymize"
    assert usage["day"] == FIXED_NOW.date()
    for canary in CANARIES:
        assert canary not in _records_text(plane)


def test_answer_is_released_only_after_audit_finish(plane: DataPlane) -> None:
    order: list[str] = []
    original_finish = plane.audit.finish

    def finish(event: object) -> None:
        order.append("finish")
        original_finish(event)

    def respond(request: CanonicalRequest) -> CanonicalResponse:
        order.append("provider")
        return CanonicalResponse(text="Gern.", finish_reason="stop")

    plane.audit.finish = finish
    plane.provider.respond = respond
    assert plane.chat("Hallo").status_code == 200
    assert order == ["provider", "finish"]


@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    parts=st.lists(
        st.sampled_from([PERSON_NAME, EMAIL, IBAN, "Hallo", "Termin am Montag", "ä ö ü"]),
        min_size=1,
        max_size=6,
    ),
    messages=st.integers(min_value=1, max_value=4),
)
def test_raw_values_never_reach_the_provider(
    plane: DataPlane, parts: list[str], messages: int
) -> None:
    """Property (T01): whatever the mix, no raw value is in the provider payload or answer."""
    plane.provider.requests.clear()
    text = " ".join(parts)
    response = plane.chat(*([text] * messages))
    assert response.status_code == 200
    [request] = plane.provider.requests
    assert len(request.messages) == messages
    for message in request.messages:
        _assert_no_raw_values(message.content)
    _assert_no_raw_values(response.text)


# --- input block ----------------------------------------------------------------------------


def test_policy_block_returns_403_without_provider_call(plane: DataPlane) -> None:
    response = plane.chat(f"Meine AHV-Nummer ist {AHV}, Gruss {PERSON_NAME}.")

    error = _error(response, ErrorCode.POLICY_BLOCKED, 403)
    assert error["message"] == MESSAGES[ErrorCode.POLICY_BLOCKED]
    assert error["details"] == {
        "reason": "POLICY_RULE",
        "stage": "input",
        "category_counts": {"CH_ID": 1, "PERSON": 1},
        "provider_dispatched": False,
    }
    assert response.headers["x-privacy-decision"] == "block"
    assert response.headers["x-policy-version"] == "1"
    assert plane.provider.requests == []
    assert plane.registry.resolve_calls == ["demo"]
    [end] = plane.audit.finishes
    assert (end.status, end.error_code, end.provider_dispatched) == (
        "blocked",
        "POLICY_BLOCKED",
        False,
    )
    assert plane.usage.records[0]["decision"] == "block"


def test_not_analyzable_input_is_a_policy_block_without_provider_call(plane: DataPlane) -> None:
    """ADR-015 E6: content the check cannot analyse (hidden characters) is 403, not 503."""
    plane.core.inspect_override = lambda texts: InspectionResult(
        decision=Action.BLOCK, category_counts={}, block_reason=BlockReason.NOT_ANALYZABLE
    )
    response = plane.chat(PII_TEXT)

    error = _error(response, ErrorCode.POLICY_BLOCKED, 403)
    assert error["message"] == MESSAGES[ErrorCode.POLICY_BLOCKED]
    assert error["details"] == {
        "reason": "NOT_ANALYZABLE",
        "stage": "input",
        "category_counts": {},
        "provider_dispatched": False,
    }
    assert response.headers["x-privacy-decision"] == "block"
    assert response.headers["x-policy-version"] == "1"
    assert response.headers["x-should-retry"] == "false"
    assert plane.provider.requests == []
    [end] = plane.audit.finishes
    assert (end.status, end.error_code, end.provider_dispatched) == (
        "blocked",
        "POLICY_BLOCKED",
        False,
    )
    _assert_no_raw_values(response.text)


#: Block reasons that are decisions on the content (403); every other reason is a fault (503).
POLICY_REASONS = frozenset({BlockReason.POLICY, BlockReason.NOT_ANALYZABLE})


@pytest.mark.parametrize(
    "reason",
    [r for r in BlockReason if r not in POLICY_REASONS],
)
def test_non_policy_block_is_503(plane: DataPlane, reason: BlockReason) -> None:
    plane.core.inspect_override = lambda texts: InspectionResult(
        decision=Action.BLOCK, category_counts={}, block_reason=reason
    )
    response = plane.chat(PII_TEXT)

    error = _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"provider_dispatched": False, "stage": "input"}
    assert "x-privacy-decision" not in response.headers
    assert response.headers["x-policy-version"] == "1"
    assert plane.provider.requests == []
    assert plane.audit.finishes[0].status == "failed"


@pytest.mark.parametrize(
    "detector",
    [
        FailingDetector(RuntimeError(f"detector saw {EMAIL}")),
        StaticDetector(DetectionResult.incomplete("TIMEOUT")),
    ],
    ids=["detector-raises", "detector-incomplete"],
)
def test_detector_failure_fails_closed(make_plane: PlaneFactory, detector: object) -> None:
    plane = make_plane(detector=detector)
    response = plane.chat(PII_TEXT)
    _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert plane.provider.requests == []


def _forged[T](result: T, **fields: object) -> T:
    """Bypass the frozen dataclass to simulate a core that breaks its own type contract."""
    for name, value in fields.items():
        object.__setattr__(result, name, value)
    return result


def test_pipeline_exception_fails_closed(plane: DataPlane) -> None:
    def explode(texts: object) -> InspectionResult:
        raise ValueError(f"cannot handle {PERSON_NAME}")

    plane.core.inspect_override = explode
    response = plane.chat(PII_TEXT)
    _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert plane.provider.requests == []
    assert plane.audit.starts == []


@pytest.mark.parametrize(
    "result",
    [
        InspectionResult(decision=Action.ALLOW, category_counts={}, transformed_texts=("a", "b")),
        InspectionResult(
            decision=Action.ALLOW, category_counts={"NOT_A_CLASS": 1}, transformed_texts=("a",)
        ),
        InspectionResult(
            decision=Action.ALLOW, category_counts={DataClass.PERSON: -1}, transformed_texts=("a",)
        ),
        InspectionResult(
            decision=Action.ALLOW,
            category_counts={},
            transformed_texts=("a",),
            detection_complete=False,
        ),
        _forged(
            InspectionResult(decision=Action.ALLOW, category_counts={}, transformed_texts=("a",)),
            decision="allow",
        ),
        "not an inspection result",
    ],
    ids=[
        "text-count-mismatch",
        "unknown-class",
        "negative-count",
        "incomplete-but-released",
        "decision-not-an-action",
        "wrong-type",
    ],
)
def test_contract_violation_of_the_core_fails_closed(plane: DataPlane, result: object) -> None:
    plane.core.inspect_override = lambda texts: result
    response = plane.chat("Hallo")
    _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert plane.provider.requests == []


# --- policy snapshot and components ---------------------------------------------------------


def test_missing_policy_is_503(plane: DataPlane) -> None:
    plane.policies.missing = True
    error = _error(plane.chat("Hallo"), ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"reason": "NO_ACTIVE_POLICY", "provider_dispatched": False}
    assert plane.core.inspect_calls == []
    assert plane.provider.requests == []


@pytest.mark.parametrize("failure", ["store", "parse"])
def test_policy_failure_is_503(plane: DataPlane, failure: str) -> None:
    if failure == "store":
        plane.policies.error = StoreError()
    else:
        plane.core.parse_error = PolicyError("UNKNOWN_FIELD", "/rules/0/x")
    response = plane.chat("Hallo")
    _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert "x-privacy-decision" not in response.headers
    assert plane.core.inspect_calls == []
    assert plane.provider.requests == []


def test_policy_is_loaded_once_per_request(plane: DataPlane) -> None:
    assert plane.chat("Hallo").status_code == 200
    assert plane.policies.calls == 1
    assert plane.core.parse_calls == 1


@pytest.mark.parametrize("missing", ["with_stores", "with_providers", "with_detector"])
def test_missing_component_is_503(make_plane: PlaneFactory, missing: str) -> None:
    plane = make_plane(**{missing: False})
    response = plane.chat("Hallo")
    _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert plane.provider.requests == []
    assert plane.core.inspect_calls == []


def test_unknown_model_alias_is_403_without_provider_call(plane: DataPlane) -> None:
    response = plane.chat("Hallo", model="unapproved-route")
    error = _error(response, ErrorCode.FORBIDDEN, 403)
    assert error["details"] == {"reason": "MODEL_NOT_APPROVED"}
    assert plane.core.inspect_calls == []
    assert plane.provider.requests == []


def test_registry_failure_is_503(plane: DataPlane) -> None:
    plane.registry.error = RuntimeError("registry down")
    _error(plane.chat("Hallo"), ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert plane.provider.requests == []


# --- audit (T03, T14) -----------------------------------------------------------------------


def test_audit_start_failure_prevents_provider_call(plane: DataPlane) -> None:
    """T03 / INV-33: without a written start event no provider is contacted."""
    plane.audit.fail_start = True
    response = plane.chat(PII_TEXT)
    error = _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"provider_dispatched": False}
    assert plane.provider.requests == []


def test_audit_finish_failure_withholds_the_answer(plane: DataPlane) -> None:
    """T14: the provider answered, but without audit finish nothing is released."""
    plane.provider.respond = lambda request: CanonicalResponse(
        text=f"Geheime Antwort {CANARY}", finish_reason="stop"
    )
    plane.audit.fail_finish = True
    response = plane.chat("Hallo")
    error = _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"provider_dispatched": True}
    assert CANARY not in response.text
    assert "Geheime Antwort" not in response.text
    assert len(plane.provider.requests) == 1
    assert len(plane.audit.starts) == 1


def test_usage_failure_withholds_the_answer(plane: DataPlane) -> None:
    plane.usage.fail = True
    response = plane.chat("Hallo")
    error = _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"provider_dispatched": True}
    assert "Antwort zu" not in response.text
    [end] = plane.audit.finishes
    # Written after the completed output check: the end event keeps its decision
    # (audit-ereignisse.md, D1 note on rule 5).
    assert (end.status, end.error_code, end.output_decision) == (
        "failed",
        "PRIVACY_UNAVAILABLE",
        "allow",
    )


def test_render_failure_is_audited_as_failed_not_succeeded(
    plane: DataPlane, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer is rendered before usage and audit finish; no ``succeeded`` without it."""

    def broken_render(result: object) -> object:
        raise RuntimeError(f"cannot render {CANARY}")

    monkeypatch.setattr(data_routes, "_chat_response", broken_render)
    plane.provider.respond = lambda request: CanonicalResponse(
        text=f"Antwort {CANARY}", finish_reason="stop"
    )
    response = plane.chat("Hallo")
    error = _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"provider_dispatched": True}
    assert CANARY not in response.text
    [end] = plane.audit.finishes
    assert (end.status, end.error_code, end.provider_dispatched) == (
        "failed",
        "PRIVACY_UNAVAILABLE",
        True,
    )
    # Unexpected error after the completed output check (chat_failed): the end event has no
    # decision (audit-ereignisse.md, D1 note on rule 5).
    assert end.output_decision is None


def test_audit_failure_on_block_keeps_the_block_response(plane: DataPlane) -> None:
    plane.audit.fail_start = True
    plane.usage.fail = True
    response = plane.chat(f"AHV {AHV}")
    _error(response, ErrorCode.POLICY_BLOCKED, 403)
    assert plane.provider.requests == []


# --- provider errors (T10) ------------------------------------------------------------------


@pytest.mark.parametrize("reason", list(ProviderReason))
def test_provider_errors_are_mapped_without_provider_text(
    plane: DataPlane, caplog: pytest.LogCaptureFixture, reason: ProviderReason
) -> None:
    plane.provider.error = ProviderError(reason, upstream_status=503)
    response = plane.chat(PII_TEXT)

    timed_out = reason in TIMEOUT_REASONS
    code = ErrorCode.PROVIDER_TIMEOUT if timed_out else ErrorCode.PROVIDER_ERROR
    error = _error(response, code, 504 if timed_out else 502)
    assert error["message"] == MESSAGES[code]
    dispatched = ProviderError(reason).dispatched
    assert error["details"]["provider_dispatched"] is dispatched
    if reason is ProviderReason.UPSTREAM_RATE_LIMITED:
        assert error["details"]["reason"] == "PROVIDER_RATE_LIMITED"
    assert reason.value not in response.text
    assert response.headers["x-privacy-decision"] == "pseudonymize"
    assert response.headers["x-policy-version"] == "1"
    assert len(plane.provider.requests) == 1  # no retry, no fallback
    assert data_log_events(caplog) == [("provider_failed", reason.value)]
    [end] = plane.audit.finishes
    assert (end.status, end.error_code, end.provider_dispatched) == (
        "failed",
        code.value,
        dispatched,
    )
    assert end.output_decision is None


def test_unexpected_provider_exception_is_provider_error(plane: DataPlane) -> None:
    plane.provider.error = RuntimeError(f"upstream said {CANARY}")
    response = plane.chat("Hallo")
    error = _error(response, ErrorCode.PROVIDER_ERROR, 502)
    assert error["details"] == {"provider_dispatched": True}
    assert CANARY not in response.text


@pytest.mark.parametrize(
    "answer",
    [
        "plain string",
        CanonicalResponse(text="x", finish_reason="tool_calls"),
    ],
    ids=["wrong-type", "unsupported-finish-reason"],
)
def test_invalid_provider_answer_is_provider_error(plane: DataPlane, answer: object) -> None:
    plane.provider.respond = lambda request: answer
    _error(plane.chat("Hallo"), ErrorCode.PROVIDER_ERROR, 502)


# --- output check (T04) ---------------------------------------------------------------------


def test_output_redaction_is_released_with_strongest_decision(plane: DataPlane) -> None:
    plane.provider.respond = lambda request: CanonicalResponse(
        text=f"Überweise an {IBAN}, Gruss [PERSON_1] und [PERSON_7].",
        finish_reason="length",
        usage=TokenUsage(input_tokens=3, output_tokens=4),
    )
    response = plane.chat(f"Frage von {PERSON_NAME}")

    assert response.status_code == 200
    body = response.json()
    content = body["choices"][0]["message"]["content"]
    assert content == "Überweise an [REDACTED], Gruss [PERSON_1] und [UNBEKANNT]."
    assert body["choices"][0]["finish_reason"] == "length"
    assert body["privacy"]["decision"] == "redact"
    assert body["privacy"]["output"] == {"decision": "redact", "category_counts": {"FINANCIAL": 1}}
    assert response.headers["x-privacy-decision"] == "redact"
    [call] = plane.core.output_calls
    assert call["truncated"] is True
    assert "[PERSON_1]" in call["known"]
    _assert_no_raw_values(response.text)


@pytest.mark.parametrize("released", ["", "  "], ids=["empty", "whitespace"])
def test_answer_without_text_after_output_check_is_provider_error(
    plane: DataPlane, caplog: pytest.LogCaptureFixture, released: str
) -> None:
    # A cut answer whose only word was unfinished has no text left after the output check.
    plane.provider.respond = lambda request: CanonicalResponse(
        text="Hal", finish_reason="length", usage=TokenUsage(input_tokens=3, output_tokens=4)
    )
    plane.core.output_override = lambda text: OutputCheckResult(
        decision=Action.ALLOW, text=released
    )
    response = plane.chat(PII_TEXT)

    _error(response, ErrorCode.PROVIDER_ERROR, 502)
    # Error after a decision: the privacy headers carry the input decision, not the output one.
    assert response.headers["x-privacy-decision"] == "pseudonymize"
    assert response.headers["x-policy-version"] == "1"
    # Only the static envelope: no choice, no assistant message, no refinement reason.
    assert response.json() == {
        "error": {
            "code": ErrorCode.PROVIDER_ERROR.value,
            "message": MESSAGES[ErrorCode.PROVIDER_ERROR],
            "request_id": response.headers["x-request-id"],
            "details": {"provider_dispatched": True},
        }
    }
    assert len(plane.provider.requests) == 1
    [call] = plane.core.output_calls
    assert call["truncated"] is True
    # The provider answer was valid: own log event without provider reason, no provider_failed.
    assert data_log_events(caplog) == [("output_empty_after_check", None)]
    [start] = plane.audit.starts
    assert start.decision == "pseudonymize"
    [end] = plane.audit.finishes
    assert (end.status, end.error_code, end.provider_dispatched) == (
        "failed",
        ErrorCode.PROVIDER_ERROR.value,
        True,
    )
    assert (end.output_decision, end.output_category_counts) == ("allow", {})


def test_output_block_withholds_answer_with_output_message(plane: DataPlane) -> None:
    plane.provider.respond = lambda request: CanonicalResponse(
        text=f"Die AHV lautet {AHV}.", finish_reason="stop"
    )
    response = plane.chat("Hallo")

    error = _error(response, ErrorCode.POLICY_BLOCKED, 403)
    assert error["message"] == OUTPUT_BLOCKED_MESSAGE
    assert len(str(error["message"])) <= 200
    assert error["details"] == {
        "reason": "POLICY_RULE",
        "stage": "output",
        "category_counts": {"CH_ID": 1},
        "provider_dispatched": True,
    }
    assert response.headers["x-privacy-decision"] == "block"
    assert response.headers["x-policy-version"] == "1"
    [end] = plane.audit.finishes
    assert (end.status, end.output_decision, end.provider_dispatched) == ("blocked", "block", True)


def test_not_analyzable_answer_is_withheld_as_policy_block(plane: DataPlane) -> None:
    """ADR-017 R-17-13: an answer that cannot be analysed is a 403 at stage output."""
    plane.core.output_override = lambda text: OutputCheckResult(
        decision=Action.BLOCK, block_reason=BlockReason.NOT_ANALYZABLE
    )
    plane.provider.respond = lambda request: CanonicalResponse(
        text=f"Antwort {CANARY}", finish_reason="stop"
    )
    response = plane.chat("Hallo")

    error = _error(response, ErrorCode.POLICY_BLOCKED, 403)
    assert error["message"] == OUTPUT_BLOCKED_MESSAGE
    assert error["details"] == {
        "reason": "NOT_ANALYZABLE",
        "stage": "output",
        "category_counts": {},
        "provider_dispatched": True,
    }
    assert response.headers["x-privacy-decision"] == "block"
    assert CANARY not in response.text
    [end] = plane.audit.finishes
    assert (end.status, end.output_decision, end.provider_dispatched) == ("blocked", "block", True)


@pytest.mark.parametrize(
    "failure", ["raises", "internal-block", "broken-object", "decision-not-an-action", "wrong-type"]
)
def test_output_check_failure_withholds_answer(plane: DataPlane, failure: str) -> None:
    def override(text: str) -> OutputCheckResult:
        if failure == "raises":
            raise RuntimeError(f"output check saw {text}")
        if failure == "internal-block":
            return OutputCheckResult(decision=Action.BLOCK, block_reason=BlockReason.INTERNAL_ERROR)
        if failure == "broken-object":
            return object.__new__(OutputCheckResult)  # no fields set at all
        if failure == "decision-not-an-action":
            return _forged(OutputCheckResult(decision=Action.ALLOW, text=text), decision="allow")
        return "not a result"

    plane.core.output_override = override
    plane.provider.respond = lambda request: CanonicalResponse(
        text=f"Antwort {CANARY}", finish_reason="stop"
    )
    response = plane.chat("Hallo")
    error = _error(response, ErrorCode.PRIVACY_UNAVAILABLE, 503)
    assert error["details"] == {"provider_dispatched": True, "stage": "output"}
    assert CANARY not in response.text
    assert plane.audit.finishes[0].status == "failed"


def test_identical_requests_get_own_ids_and_events(plane: DataPlane) -> None:
    """AK-15.2: no response cache, no idempotency store; every call is its own request."""
    first = plane.chat("Hallo")
    second = plane.client.post(
        "/v1/chat/completions",
        json={"model": "demo", "messages": [{"role": "user", "content": "Hallo"}]},
        headers={"Idempotency-Key": "abc", "X-Request-Id": "req_client"},
    )
    assert first.status_code == second.status_code == 200
    ids = {first.headers["x-request-id"], second.headers["x-request-id"]}
    assert len(ids) == 2
    assert "req_client" not in ids
    assert {event.request_id for event in plane.audit.starts} == ids
    assert len(plane.provider.requests) == 2
