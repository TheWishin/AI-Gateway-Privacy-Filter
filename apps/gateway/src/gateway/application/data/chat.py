"""Use case ``POST /v1/chat/completions`` (D1-08; Master v0.2 sections 02, 04 and 06).

Order (INV-01, INV-33): components -> model alias -> policy snapshot -> ``pipeline.inspect``
(scan, decide, transform, egress recheck) -> audit start -> provider -> ``check_output`` ->
render -> usage and audit finish -> answer. The provider only receives the transformed texts
that the pipeline rechecked, in the original order and with the original roles. Every failure
before the provider call ends without provider call; every failure after it withholds the
answer.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Final

from gw_privacy import pipeline
from gw_privacy.types import (
    Action,
    BlockReason,
    InspectionResult,
    OutputCheckResult,
    PolicySnapshot,
)

from gateway.application.data.common import (
    Components,
    PrivacyCoreError,
    StageResult,
    category_counts,
    input_block_error,
    inspect_texts,
    load_policy,
    log_check_unavailable,
    log_failure,
    merge_counts,
    privacy_headers,
    require_components,
    unavailable,
)
from gateway.application.data.errors import OutputBlockedError
from gateway.application.services import Services
from gateway.domain.auth import Principal
from gateway.domain.providers import (
    MAX_TOKEN_COUNT,
    CanonicalMessage,
    CanonicalRequest,
    CanonicalResponse,
    FinishReason,
    ModelRoute,
    ProviderError,
    ProviderPort,
    ProviderReason,
    Role,
    TokenUsage,
)
from gateway.domain.stores import RequestEventEnd, RequestEventStart, RequestStatus, Stores
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

#: Server-side default when the client sends no ``max_tokens`` (AK-08.5, at most 2048). Set to
#: the upper bound because models with a reasoning phase count those tokens against the limit;
#: with a lower default a short answer can come back cut off or empty (finish reason ``length``,
#: provider specs: Anthropic 4.1, OpenAI R10).
DEFAULT_MAX_TOKENS: Final = 2048


@dataclass(frozen=True, slots=True)
class ChatInputMessage:
    role: Role
    content: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ChatCommand:
    """Validated chat request (schema checked by the API layer)."""

    model: str
    messages: tuple[ChatInputMessage, ...]
    max_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ChatResult:
    """Checked answer, ready for release. ``text`` passed the output check."""

    request_id: str
    created: int
    model: str
    text: str = field(repr=False)
    finish_reason: FinishReason
    #: ``None`` if the provider reported no token counts (the field is then omitted).
    usage: TokenUsage | None
    input: StageResult
    output: StageResult
    policy_version: str

    @property
    def decision(self) -> Action:
        """Strongest action across input and output check (``X-Privacy-Decision``)."""
        return Action.strongest((self.input.decision, self.output.decision))


def resolve_route(
    components: Components, alias: str, request_id: str
) -> tuple[ModelRoute, ProviderPort]:
    """Unknown or not usable alias -> 403 FORBIDDEN (MODEL_NOT_APPROVED, indistinguishable)."""
    try:
        resolved = components.providers.resolve(alias)
    except Exception as exc:  # noqa: BLE001 - registry defect: fail closed before dispatch
        log_failure("route_unavailable", request_id, exc)
        raise unavailable() from None
    if resolved is None:
        raise GatewayError(ErrorCode.FORBIDDEN, reason=ErrorReason.MODEL_NOT_APPROVED)
    return resolved


def complete_chat[T](
    services: Services,
    principal: Principal,
    request_id: str,
    command: ChatCommand,
    render: Callable[[ChatResult], T],
) -> T:
    """Run one chat request through the pipeline and return the rendered answer.

    ``render`` builds the response before usage and audit finish are written, so a request is
    recorded as succeeded only once its answer exists. Raises ``GatewayError`` on every failure.
    """
    return _ChatRun(services, principal, request_id, command).run(render)


class _ChatRun:
    """State of one request. Holds raw text only in memory and only for this call."""

    def __init__(
        self, services: Services, principal: Principal, request_id: str, command: ChatCommand
    ) -> None:
        self._services = services
        self._principal = principal
        self._request_id = request_id
        self._command = command
        self._started = time.perf_counter()

    def run[T](self, render: Callable[[ChatResult], T]) -> T:
        components = require_components(self._services)
        route, port = resolve_route(components, self._command.model, self._request_id)
        snapshot = load_policy(components.stores, self._request_id)
        inspection, input_stage = inspect_texts(
            [message.content for message in self._command.messages],
            snapshot,
            components.detector,
            self._request_id,
        )
        audit = _Audit(
            stores=components.stores,
            clock=self._services.clock,
            elapsed_ms=self._elapsed_ms,
            request_id=self._request_id,
            actor_ref=self._principal.actor_ref,
            route=route,
            snapshot=snapshot,
            input_stage=input_stage,
        )
        if inspection.decision is Action.BLOCK:
            error = input_block_error(inspection, input_stage, snapshot)
            if error.code is not ErrorCode.POLICY_BLOCKED:
                log_check_unavailable(
                    "input_check_unavailable",
                    self._request_id,
                    block_reason=inspection.block_reason,
                    detector=components.detector,
                )
            audit.record_rejection(error.code)
            raise error
        input_headers = privacy_headers(
            version_ref=snapshot.version_ref, decision=input_stage.decision
        )
        audit.start()  # raises 503 before any provider contact if not written (T03)
        dispatched = False
        answer: CanonicalResponse | None = None
        try:
            request = self._canonical_request(route, inspection)
            dispatched = True
            answer = self._call_provider(port, request, audit, input_headers)
            text, output_stage = self._check_output(
                answer,
                inspection=inspection,
                snapshot=snapshot,
                components=components,
                audit=audit,
                headers=input_headers,
            )
            result = ChatResult(
                request_id=self._request_id,
                created=max(0, int(self._services.clock().timestamp())),
                model=self._command.model,
                text=text,
                finish_reason=answer.finish_reason,
                usage=_reported_usage(answer.usage),
                input=input_stage,
                output=output_stage,
                policy_version=snapshot.version_ref,
            )
            rendered = render(result)
            audit.record_success(result.decision, output_stage, answer.usage)
            return rendered
        except GatewayError:
            raise
        except Exception as exc:  # noqa: BLE001 - unknown defect after audit start: block
            log_failure("chat_failed", self._request_id, exc)
            audit.finish_failed(
                ErrorCode.PRIVACY_UNAVAILABLE,
                dispatched=dispatched,
                usage=answer.usage if answer is not None else None,
            )
            raise unavailable(dispatched=dispatched, headers=input_headers) from None

    def _elapsed_ms(self) -> int:
        return max(0, int((time.perf_counter() - self._started) * 1000))

    def _canonical_request(
        self, route: ModelRoute, inspection: InspectionResult
    ) -> CanonicalRequest:
        """Rebuilt from the transformed, rechecked texts only (INV-06); roles preserved."""
        texts = inspection.transformed_texts
        if texts is None or len(texts) != len(self._command.messages):
            raise PrivacyCoreError("transformed texts do not match the request")
        messages = tuple(
            CanonicalMessage(role=message.role, content=text)
            for message, text in zip(self._command.messages, texts, strict=True)
        )
        return CanonicalRequest(
            request_id=self._request_id,
            provider_model=route.provider_model,
            messages=messages,
            max_tokens=self._command.max_tokens or DEFAULT_MAX_TOKENS,
        )

    def _call_provider(
        self,
        port: ProviderPort,
        request: CanonicalRequest,
        audit: _Audit,
        headers: Mapping[str, str],
    ) -> CanonicalResponse:
        """One call, no retry, no fallback (INV-08). Provider text never reaches the client.

        The returned answer has well-formed token counts within the plausibility bound, so the
        failure paths after it can count and store them without depending on what a defective
        port returned."""
        try:
            answer = port.complete(request, timeout_s=self._services.settings.provider_timeout_s)
            if (
                not isinstance(answer, CanonicalResponse)
                or not isinstance(answer.text, str)
                or not _is_token_usage(answer.usage)
            ):
                raise ProviderError(ProviderReason.RESPONSE_SCHEMA)
            if answer.finish_reason not in ("stop", "length"):
                raise ProviderError(ProviderReason.RESPONSE_UNSUPPORTED)
        except ProviderError as exc:
            raise self._provider_failure(
                exc.reason,
                timed_out=exc.timed_out,
                dispatched=exc.dispatched,
                audit=audit,
                headers=headers,
                usage=_billed_usage(exc),
            ) from None
        except Exception as exc:  # noqa: BLE001 - adapter defect: state unknown, never pass on
            log_failure("provider_defect", self._request_id, exc)
            raise self._provider_failure(
                ProviderReason.UNCLASSIFIED,
                timed_out=False,
                dispatched=True,
                audit=audit,
                headers=headers,
            ) from None
        return answer

    def _provider_failure(
        self,
        reason: ProviderReason,
        *,
        timed_out: bool,
        dispatched: bool,
        audit: _Audit,
        headers: Mapping[str, str],
        usage: TokenUsage | None = None,
    ) -> GatewayError:
        """``usage``: token counts of an answer that arrived but was refused (the provider
        bills them); ``None`` if no answer was read."""
        code = ErrorCode.PROVIDER_TIMEOUT if timed_out else ErrorCode.PROVIDER_ERROR
        log_failure("provider_failed", self._request_id, reason=reason.value)
        audit.finish_failed(code, dispatched=dispatched, usage=usage)
        refinement = (
            ErrorReason.PROVIDER_RATE_LIMITED
            if reason is ProviderReason.UPSTREAM_RATE_LIMITED
            else None
        )
        return GatewayError(
            code, reason=refinement, details={"provider_dispatched": dispatched}, headers=headers
        )

    def _check_output(
        self,
        answer: CanonicalResponse,
        *,
        inspection: InspectionResult,
        snapshot: PolicySnapshot,
        components: Components,
        audit: _Audit,
        headers: Mapping[str, str],
    ) -> tuple[str, StageResult]:
        """Output check on the complete, buffered answer (INV-10). Returns releasable text.

        Every path that withholds the answer still counts the provider's tokens: the provider
        has answered and bills them."""
        try:
            output = pipeline.check_output(
                answer.text,
                inspection.known_placeholders,
                snapshot,
                components.detector,
                truncated=answer.finish_reason == "length",
            )
            if (
                not isinstance(output, OutputCheckResult)
                or not isinstance(output.decision, Action)
                or output.decision is Action.PSEUDONYMIZE
            ):
                raise PrivacyCoreError("unexpected output check result")
            stage = StageResult(
                decision=output.decision, category_counts=category_counts(output.category_counts)
            )
            if output.decision is not Action.BLOCK and not isinstance(output.text, str):
                raise PrivacyCoreError("released output without text")
        except Exception as exc:  # noqa: BLE001 - output check failure withholds the answer
            log_failure("output_check_failed", self._request_id, exc)
            audit.finish_failed(ErrorCode.PRIVACY_UNAVAILABLE, dispatched=True, usage=answer.usage)
            raise unavailable(dispatched=True, stage="output", headers=headers) from None
        if output.decision is Action.BLOCK or output.text is None:
            if output.block_reason is BlockReason.POLICY:
                audit.finish_output_blocked(stage, usage=answer.usage)
                raise OutputBlockedError(
                    category_counts=stage.category_counts,
                    headers=privacy_headers(
                        version_ref=snapshot.version_ref, decision=Action.BLOCK
                    ),
                )
            log_check_unavailable(
                "output_check_unavailable",
                self._request_id,
                block_reason=output.block_reason,
                detector=components.detector,
            )
            audit.finish_failed(
                ErrorCode.PRIVACY_UNAVAILABLE, dispatched=True, output=stage, usage=answer.usage
            )
            raise unavailable(dispatched=True, stage="output", headers=headers)
        if not output.text.strip():
            # Empty or whitespace-only text after the output check (R-17-11 can leave nothing
            # of a cut answer) is not passed on.
            raise self._empty_output_failure(
                stage, usage=answer.usage, audit=audit, headers=headers
            )
        return output.text, stage

    def _empty_output_failure(
        self,
        stage: StageResult,
        *,
        usage: TokenUsage,
        audit: _Audit,
        headers: Mapping[str, str],
    ) -> GatewayError:
        """The client gets the same 502 ``PROVIDER_ERROR`` (dispatched) as for an unusable
        provider answer, but the provider answer was valid. So the log line is
        ``output_empty_after_check`` without a provider reason code, not ``provider_failed``:
        that line stands for every provider failure (timeouts, HTTP errors, rate limits,
        connection errors, invalid answers), and RB-02 P3 counts the ones with an invalid answer
        (reasons ``response_*``). The audit end event keeps the output stage, so its decision is
        set; after a provider failure it stays empty."""
        log_failure("output_empty_after_check", self._request_id)
        audit.finish_failed(ErrorCode.PROVIDER_ERROR, dispatched=True, output=stage, usage=usage)
        return GatewayError(
            ErrorCode.PROVIDER_ERROR, details={"provider_dispatched": True}, headers=headers
        )


def _is_token_usage(value: object) -> bool:
    """``TokenUsage`` with plain integer counts (no bool, no float) from 0 to
    ``MAX_TOKEN_COUNT``, as a port must return: the adapters count anything else as 0
    (A-CAN-07). Only such counts reach the stores, so a count they cannot hold (for example
    2**63 in SQLite) never costs a request its usage row or audit end event."""
    return isinstance(value, TokenUsage) and all(
        type(count) is int and 0 <= count <= MAX_TOKEN_COUNT
        for count in (value.input_tokens, value.output_tokens)
    )


def _billed_usage(error: ProviderError) -> TokenUsage | None:
    """Token counts of a refused answer, or ``None``. A request that was certainly not sent
    has no answer the provider could bill, so its counts are ignored (defence in depth: the
    adapters attach counts only after reading an answer)."""
    usage = error.usage
    if not error.dispatched or not _is_token_usage(usage):
        return None
    return usage


def _reported_usage(usage: TokenUsage) -> TokenUsage | None:
    if usage.input_tokens <= 0 and usage.output_tokens <= 0:
        return None
    return TokenUsage(
        input_tokens=max(0, usage.input_tokens), output_tokens=max(0, usage.output_tokens)
    )


class _Audit:
    """Request events of section 04 (metadata only, never text) and usage counters.

    ``start`` and the success path fail closed. On rejection paths the client gets an error
    without content anyway; a store failure there is logged as an alarm (FP-31) and the
    original error is kept.
    """

    def __init__(
        self,
        *,
        stores: Stores,
        clock: Callable[[], datetime],
        elapsed_ms: Callable[[], int],
        request_id: str,
        actor_ref: str,
        route: ModelRoute,
        snapshot: PolicySnapshot,
        input_stage: StageResult,
    ) -> None:
        self._stores = stores
        self._clock = clock
        self._elapsed_ms = elapsed_ms
        self._request_id = request_id
        self._actor_ref = actor_ref
        self._route = route
        self._policy_id = snapshot.policy_id
        self._policy_version = snapshot.version
        self._version_ref = snapshot.version_ref
        self._input = input_stage
        self._started = False

    def _start_event(self) -> RequestEventStart:
        return RequestEventStart(
            request_id=self._request_id,
            occurred_at=self._clock(),
            endpoint="chat",
            actor_ref=self._actor_ref,
            route=self._route.alias,
            provider_id=self._route.provider_id,
            policy_id=self._policy_id,
            policy_version=self._policy_version,
            decision=self._input.decision.api_value,
            category_counts=dict(self._input.category_counts),
        )

    def _end_event(
        self,
        status: RequestStatus,
        *,
        error_code: ErrorCode | None = None,
        dispatched: bool = False,
        output: StageResult | None = None,
        usage: TokenUsage | None = None,
    ) -> RequestEventEnd:
        return RequestEventEnd(
            request_id=self._request_id,
            occurred_at=self._clock(),
            status=status,
            error_code=error_code.value if error_code is not None else None,
            provider_dispatched=dispatched,
            output_decision=output.decision.api_value if output is not None else None,
            output_category_counts=dict(output.category_counts) if output is not None else {},
            latency_ms=self._elapsed_ms(),
            tokens_in=max(0, usage.input_tokens) if usage is not None else None,
            tokens_out=max(0, usage.output_tokens) if usage is not None else None,
        )

    def _record_usage(
        self, decision: Action, counts: Mapping[str, int], usage: TokenUsage | None = None
    ) -> None:
        tokens = usage or TokenUsage()
        self._stores.usage.record(
            day=self._clock().date(),
            route=self._route.alias,
            decision=decision.api_value,
            category_counts=dict(counts),
            tokens_in=max(0, tokens.input_tokens),
            tokens_out=max(0, tokens.output_tokens),
        )

    def start(self) -> None:
        """Audit start before egress (INV-33). Not written -> 503, no provider call."""
        try:
            self._stores.audit.start(self._start_event())
        except Exception as exc:  # noqa: BLE001 - fail closed on every store error
            log_failure("audit_start_failed", self._request_id, exc)
            raise unavailable(
                headers=privacy_headers(
                    version_ref=self._version_ref, decision=self._input.decision
                )
            ) from None
        self._started = True

    def _record_rejection_trail(
        self,
        end_event: Callable[[], RequestEventEnd],
        decision: Action,
        counts: Mapping[str, int],
        usage: TokenUsage | None = None,
    ) -> None:
        """Usage, then audit start (if not written yet) and end of a request without answer.

        A missing start event is built before the end event, so its timestamp is never later
        than the end's. ``usage`` holds the provider's counts of an answer that was withheld.
        """
        start_event = None if self._started else self._start_event()
        event = end_event()
        try:
            self._record_usage(decision, counts, usage)
        except Exception as exc:  # noqa: BLE001 - logged alarm; the answer stays withheld
            log_failure("usage_record_failed", self._request_id, exc)
        if start_event is not None:
            try:
                self._stores.audit.start(start_event)
            except Exception as exc:  # noqa: BLE001 - logged alarm (FP-31)
                log_failure("audit_start_failed", self._request_id, exc)
                return
            self._started = True
        try:
            self._stores.audit.finish(event)
        except Exception as exc:  # noqa: BLE001 - logged alarm (FP-31)
            log_failure("audit_finish_failed", self._request_id, exc)

    def record_rejection(self, code: ErrorCode) -> None:
        """Input blocked, no provider call: status ``blocked`` (policy) or ``failed``."""
        status: RequestStatus = "blocked" if code is ErrorCode.POLICY_BLOCKED else "failed"
        self._record_rejection_trail(
            lambda: self._end_event(status, error_code=code),
            Action.BLOCK,
            self._input.category_counts,
        )

    def finish_failed(
        self,
        code: ErrorCode,
        *,
        dispatched: bool,
        output: StageResult | None = None,
        usage: TokenUsage | None = None,
    ) -> None:
        reported = _reported_usage(usage) if usage is not None else None
        self._record_rejection_trail(
            lambda: self._end_event(
                "failed", error_code=code, dispatched=dispatched, output=output, usage=reported
            ),
            self._input.decision,
            self._input.category_counts,
            reported,
        )

    def finish_output_blocked(self, output: StageResult, *, usage: TokenUsage) -> None:
        reported = _reported_usage(usage)
        self._record_rejection_trail(
            lambda: self._end_event(
                "blocked",
                error_code=ErrorCode.POLICY_BLOCKED,
                dispatched=True,
                output=output,
                usage=reported,
            ),
            Action.BLOCK,
            merge_counts(self._input.category_counts, output.category_counts),
            reported,
        )

    def record_success(self, decision: Action, output: StageResult, usage: TokenUsage) -> None:
        """Usage and audit finish before release (INV-33, T14). Any failure -> no answer."""
        headers = privacy_headers(version_ref=self._version_ref, decision=decision)
        counts = merge_counts(self._input.category_counts, output.category_counts)
        try:
            self._record_usage(decision, counts, usage)
        except Exception as exc:  # noqa: BLE001 - fail closed: withhold the answer
            log_failure("usage_record_failed", self._request_id, exc)
            try:
                self._stores.audit.finish(
                    self._end_event(
                        "failed",
                        error_code=ErrorCode.PRIVACY_UNAVAILABLE,
                        dispatched=True,
                        output=output,
                        usage=usage,
                    )
                )
            except Exception as finish_exc:  # noqa: BLE001 - logged alarm
                log_failure("audit_finish_failed", self._request_id, finish_exc)
            raise unavailable(dispatched=True, headers=headers) from None
        try:
            self._stores.audit.finish(
                self._end_event("succeeded", dispatched=True, output=output, usage=usage)
            )
        except Exception as exc:  # noqa: BLE001 - T14: no answer without audit finish
            log_failure("audit_finish_failed", self._request_id, exc)
            raise unavailable(dispatched=True, headers=headers) from None
