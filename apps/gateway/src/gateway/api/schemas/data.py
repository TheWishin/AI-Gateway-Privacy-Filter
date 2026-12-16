"""Data plane schemas: chat completions, models, privacy preview (Master v0.2 section 06)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, NonNegativeInt

from gateway.api.schemas.common import (
    CategoryCounts,
    ModelAlias,
    PrivacyDecision,
    RequestId,
    ResponseModel,
    StrictModel,
)

MAX_MESSAGES = 30
MAX_CONTENT_CHARS = 65_536
MAX_TOKENS_LIMIT = 2048


class ChatMessage(StrictModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, Field(min_length=1, max_length=MAX_CONTENT_CHARS)]


class ResponseFormatText(StrictModel):
    type: Literal["text"]


class ChatCompletionRequest(StrictModel):
    model: ModelAlias
    messages: Annotated[list[ChatMessage], Field(min_length=1, max_length=MAX_MESSAGES)]
    max_tokens: Annotated[int, Field(ge=1, le=MAX_TOKENS_LIMIT)] | None = None
    stream: Literal[False] | None = None
    response_format: ResponseFormatText | None = None


class AssistantMessage(ResponseModel):
    role: Literal["assistant"] = "assistant"
    content: str


class ChatChoice(ResponseModel):
    index: Literal[0] = 0
    message: AssistantMessage
    finish_reason: Literal["stop", "length", "content_filter"]


class Usage(ResponseModel):
    prompt_tokens: NonNegativeInt
    completion_tokens: NonNegativeInt
    total_tokens: NonNegativeInt


class PrivacyStageResult(ResponseModel):
    decision: PrivacyDecision
    category_counts: CategoryCounts


class PrivacySummary(ResponseModel):
    """Proposed extension (API-ABW-08)."""

    decision: PrivacyDecision
    input: PrivacyStageResult
    output: PrivacyStageResult


class ChatCompletionResponse(ResponseModel):
    id: RequestId
    object: Literal["chat.completion"] = "chat.completion"
    created: NonNegativeInt
    model: ModelAlias
    choices: Annotated[list[ChatChoice], Field(min_length=1, max_length=1)]
    usage: Usage | None = None
    privacy: PrivacySummary | None = None


class Model(ResponseModel):
    id: ModelAlias
    object: Literal["model"] = "model"
    created: NonNegativeInt
    owned_by: Literal["gateway"] = "gateway"
    route_kind: Literal["external", "local"] | None = None


class ModelList(ResponseModel):
    object: Literal["list"] = "list"
    data: Annotated[list[Model], Field(max_length=200)]


class PrivacyPreviewRequest(StrictModel):
    model: ModelAlias
    text: Annotated[str, Field(min_length=1, max_length=MAX_CONTENT_CHARS)]


class PrivacyPreviewResponse(ResponseModel):
    """BLOCK is a regular 200 answer without ``transformed_text``."""

    decision: PrivacyDecision
    category_counts: CategoryCounts
    transformed_text: str | None = None
    #: D1 extension (proposed): which detector ran, e.g. ``heuristic`` or ``ollama:<model>``.
    detector: str | None = None
