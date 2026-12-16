"""Shared schema building blocks."""

from __future__ import annotations

from typing import Annotated, Literal, TypeVar

from gw_privacy.types import DataClass
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt

_T = TypeVar("_T")


def _is_none(value: object) -> bool:
    return value is None


#: Optional property that the contract does not allow to be ``null`` (``type`` without
#: ``null``): ``None`` means "absent", so serialization leaves the key out. Required properties
#: that may be ``null`` (``next_cursor``, ``revoked_at``, ...) keep a plain ``X | None`` and are
#: always sent. Deliberately a ``TypeVar`` alias: Pydantic silently drops ``exclude_if`` inside a
#: ``type`` statement, and the key would be sent as ``null`` again.
Omittable = Annotated[_T | None, Field(exclude_if=_is_none)]

ModelAlias = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")]
RequestId = Annotated[str, Field(pattern=r"^req_[A-Za-z0-9]{1,40}$")]
ActorRef = Annotated[str, Field(pattern=r"^act_[A-Za-z0-9]{8,40}$")]
Uuid = Annotated[
    str, Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
]
PolicyVersionRef = Annotated[str, Field(pattern=r"^[A-Za-z0-9._:+-]{1,64}$")]
PrivacyDecision = Literal["allow", "pseudonymize", "redact", "block"]
NextCursor = Annotated[str | None, Field(max_length=512, pattern=r"^[A-Za-z0-9_-]+$")]


class StrictModel(BaseModel):
    """Base for request models: strict, closed, input never echoed."""

    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True, frozen=True)


class ResponseModel(BaseModel):
    """Base for response models (built by the server; closed)."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True, frozen=True)


class CategoryCounts(ResponseModel):
    """Findings per data class; a missing class means 0 and is left out."""

    SECRET: Omittable[NonNegativeInt] = None
    HIGH_RISK: Omittable[NonNegativeInt] = None
    CH_ID: Omittable[NonNegativeInt] = None
    FINANCIAL: Omittable[NonNegativeInt] = None
    CONTACT: Omittable[NonNegativeInt] = None
    PERSON: Omittable[NonNegativeInt] = None
    CONFIDENTIAL: Omittable[NonNegativeInt] = None
    UNKNOWN: Omittable[NonNegativeInt] = None

    @classmethod
    def from_counts(cls, counts: dict[DataClass, int] | dict[str, int]) -> CategoryCounts:
        """Keep only classes with a count above 0."""
        values = {str(k): v for k, v in counts.items() if v > 0}
        return cls.model_validate(values)


class ErrorDetails(ResponseModel):
    reason: str | None = None
    param: str | None = Field(default=None, max_length=128, pattern=r"^(/[a-z0-9_]+)*$")
    stage: Literal["input", "output"] | None = None
    category_counts: CategoryCounts | None = None
    provider_dispatched: bool | None = None


class ErrorObject(ResponseModel):
    code: str
    message: str = Field(max_length=200)
    request_id: RequestId
    details: ErrorDetails | None = None


class ErrorResponse(ResponseModel):
    error: ErrorObject


class HealthStatus(ResponseModel):
    status: Literal["ok", "unavailable"]
