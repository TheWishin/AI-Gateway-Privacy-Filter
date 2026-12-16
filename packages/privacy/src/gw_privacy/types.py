"""Domain types of the privacy core (interfaces I-1, I-2 and I-4, frozen with D1-02).

Rules for every type in this module:

* Immutable (frozen dataclasses, enums).
* No raw text, no match values and no hashes of them. Findings refer to text only by
  code point offsets (half-open ``[start, end)``) into the original string.
* Fields that do carry user text after transformation (``transformed_texts``) are excluded
  from ``repr`` so that they never end up in tracebacks or logs by accident.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Final


class DataClass(StrEnum):
    """Data classes of Master v0.2 section 03."""

    SECRET = "SECRET"  # noqa: S105 - class name, not a secret
    HIGH_RISK = "HIGH_RISK"
    CH_ID = "CH_ID"
    FINANCIAL = "FINANCIAL"
    CONTACT = "CONTACT"
    PERSON = "PERSON"
    CONFIDENTIAL = "CONFIDENTIAL"
    UNKNOWN = "UNKNOWN"


class Action(StrEnum):
    """Privacy action. Order of strength: BLOCK > REDACT > PSEUDONYMIZE > ALLOW."""

    ALLOW = "ALLOW"
    PSEUDONYMIZE = "PSEUDONYMIZE"
    REDACT = "REDACT"
    BLOCK = "BLOCK"

    @property
    def rank(self) -> int:
        return _ACTION_RANK[self]

    @property
    def api_value(self) -> str:
        """Lower-case value used by the public API (``PrivacyDecision``)."""
        return self.value.lower()

    @classmethod
    def strongest(cls, actions: Iterable[Action]) -> Action:
        """Strongest action of ``actions``; ``ALLOW`` for an empty iterable."""
        result = cls.ALLOW
        for action in actions:
            if action.rank > result.rank:
                result = action
        return result


_ACTION_RANK: Final[Mapping[Action, int]] = MappingProxyType(
    {Action.ALLOW: 0, Action.PSEUDONYMIZE: 1, Action.REDACT: 2, Action.BLOCK: 3}
)

#: The decision of a request is the strongest action applied. Same values as ``Action``.
Decision = Action


class EntityType(StrEnum):
    """Closed list of entity types (policy ``schema_version`` 2, change proposal ÄV-02).

    Names follow ``docs/design/pipeline/policy/policy-schema.md`` section 4, extended by
    ``IP_ADDRESS``. Confidentiality markers and custom policy terms are both ``CONFIDENTIAL``.
    """

    SECRET = "SECRET"  # noqa: S105 - entity type, not a secret
    HIGH_RISK = "HIGH_RISK"
    CH_AHV = "CH_AHV"
    IBAN = "IBAN"
    PAYMENT_CARD = "PAYMENT_CARD"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    ADDRESS = "ADDRESS"
    IP_ADDRESS = "IP_ADDRESS"
    PERSON = "PERSON"
    CONFIDENTIAL = "CONFIDENTIAL"


#: Entity type -> data class (D1 decision, see docs/konzeption/phasentor-1-entscheid.md).
ENTITY_DATA_CLASS: Final[Mapping[EntityType, DataClass]] = MappingProxyType(
    {
        EntityType.SECRET: DataClass.SECRET,
        EntityType.HIGH_RISK: DataClass.HIGH_RISK,
        EntityType.CH_AHV: DataClass.CH_ID,
        EntityType.IBAN: DataClass.FINANCIAL,
        EntityType.PAYMENT_CARD: DataClass.FINANCIAL,
        EntityType.EMAIL: DataClass.CONTACT,
        EntityType.PHONE: DataClass.CONTACT,
        EntityType.ADDRESS: DataClass.CONTACT,
        EntityType.IP_ADDRESS: DataClass.CONTACT,
        EntityType.PERSON: DataClass.PERSON,
        EntityType.CONFIDENTIAL: DataClass.CONFIDENTIAL,
    }
)

#: Type name used inside placeholders, e.g. ``[PERSON_1]``, ``[IP_2]``.
PLACEHOLDER_LABEL: Final[Mapping[EntityType, str]] = MappingProxyType(
    {
        EntityType.SECRET: "SECRET",
        EntityType.HIGH_RISK: "HIGH_RISK",
        EntityType.CH_AHV: "AHV",
        EntityType.IBAN: "IBAN",
        EntityType.PAYMENT_CARD: "CARD",
        EntityType.EMAIL: "EMAIL",
        EntityType.PHONE: "PHONE",
        EntityType.ADDRESS: "ADDRESS",
        EntityType.IP_ADDRESS: "IP",
        EntityType.PERSON: "PERSON",
        EntityType.CONFIDENTIAL: "CONFIDENTIAL",
    }
)

#: Replacement for REDACT.
REDACTED_TOKEN: Final = "[REDACTED]"  # noqa: S105 - placeholder text
#: Replacement for placeholders in a provider answer that were never issued (R-17-07).
UNKNOWN_PLACEHOLDER_TOKEN: Final = "[UNBEKANNT]"  # noqa: S105 - placeholder text
#: Placeholder grammar (ADR-017 A-17-1). Matches ``[REDACTED]`` and ``[TYPE_N]`` with N 1..9999.
PLACEHOLDER_PATTERN: Final = re.compile(
    r"\[(REDACTED|[A-Z][A-Z0-9]*(?:_[A-Z][A-Z0-9]*)*_[1-9][0-9]{0,3})\]"
)

_RECOGNIZER_ID = re.compile(r"[a-z0-9_.-]{0,64}")
_REASON_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,63}")


class Source(StrEnum):
    """Origin of a finding. Model and heuristic findings never cancel a rule finding."""

    RULE = "rule"
    MODEL = "model"
    HEURISTIC = "heuristic"


class Certainty(StrEnum):
    """``CONFIRMED``: pattern and check digit valid. ``HEURISTIC``: look-alike, name heuristic
    or invalid check digit. Both lead to the action of the class (ST-RULE-11)."""

    CONFIRMED = "confirmed"
    HEURISTIC = "heuristic"


class Direction(StrEnum):
    INPUT = "input"
    OUTPUT = "output"


class DetectionStatus(StrEnum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"


class BlockReason(StrEnum):
    """Why a request or answer was blocked. Mapped by the data plane:
    ``POLICY`` -> 403 POLICY_BLOCKED (reason POLICY_RULE), ``NOT_ANALYZABLE`` -> 403
    POLICY_BLOCKED (reason NOT_ANALYZABLE), every other value -> 503 PRIVACY_UNAVAILABLE."""

    POLICY = "POLICY"
    #: The content itself cannot be analysed: characters that hide text (tag characters outside
    #: flag emoji, runs of variation selectors, deprecated format characters), too long or
    #: crafted sequences (ADR-015 E6). A decision on the content, not a fault of the check.
    NOT_ANALYZABLE = "NOT_ANALYZABLE"
    DETECTION_INCOMPLETE = "DETECTION_INCOMPLETE"
    EGRESS_RECHECK = "EGRESS_RECHECK"
    INVALID_POLICY = "INVALID_POLICY"
    INTERNAL_ERROR = "INTERNAL_ERROR"


@dataclass(frozen=True, slots=True)
class Finding:
    """One detected span. Offsets are code points into the original text, half-open."""

    entity: EntityType
    start: int
    end: int
    source: Source
    certainty: Certainty = Certainty.CONFIRMED
    #: Stable recognizer id (``[a-z0-9_.-]{0,64}``), e.g. ``iban.mod97``. Never content.
    recognizer: str = ""

    def __post_init__(self) -> None:
        if not (0 <= self.start < self.end):
            raise ValueError("invalid span")
        if _RECOGNIZER_ID.fullmatch(self.recognizer) is None:
            raise ValueError("invalid recognizer id")

    @property
    def data_class(self) -> DataClass:
        return ENTITY_DATA_CLASS[self.entity]

    @property
    def length(self) -> int:
        return self.end - self.start

    def overlaps(self, other: Finding) -> bool:
        return self.start < other.end and other.start < self.end


@dataclass(frozen=True, slots=True)
class ClassificationContext:
    """Context for a detector call. Contains no tenant, actor or request data."""

    direction: Direction = Direction.INPUT
    #: Optional hint (``de``, ``en``, ``fr``, ``it``); D1 has no language gate (ADR-023 AB-8).
    language_hint: str | None = None


@dataclass(frozen=True, slots=True)
class DetectionResult:
    """Result of a detector (interface I-2). Contains no text, quotes or model output."""

    status: DetectionStatus
    findings: tuple[Finding, ...] = ()
    #: Document-level signals without span, e.g. ``HIGH_RISK`` topic or ``UNKNOWN`` risk.
    flags: frozenset[DataClass] = frozenset()
    #: Display label of the detector, e.g. ``heuristic`` or ``ollama:<model>``.
    detector: str = ""
    #: Stable reason code when ``status`` is ``INCOMPLETE`` (e.g. ``TIMEOUT``). Never text.
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.reason is not None and _REASON_CODE.fullmatch(self.reason) is None:
            raise ValueError("invalid reason code")
        if self.status is DetectionStatus.INCOMPLETE and self.reason is None:
            raise ValueError("incomplete result needs a reason code")

    @property
    def complete(self) -> bool:
        return self.status is DetectionStatus.COMPLETE

    @classmethod
    def incomplete(cls, reason: str, *, detector: str = "") -> DetectionResult:
        return cls(status=DetectionStatus.INCOMPLETE, detector=detector, reason=reason)


@dataclass(frozen=True, slots=True)
class PolicySnapshot:
    """Effective, validated policy version used for exactly one request (INV-30).

    ``entity_actions`` already contains the platform minimum. An entity type without a rule
    yields ``BLOCK`` (deny by default, policy schema R3).
    """

    policy_id: str
    version: int
    entity_actions: Mapping[EntityType, Action]
    #: Confidential tenant data: never in audit, errors, logs or ``repr``.
    custom_terms: tuple[str, ...] = field(default=(), repr=False)
    #: Action for ``UNKNOWN`` flags and uncertain classification. Always BLOCK in D1.
    unknown_content: Action = Action.BLOCK

    def action_for(self, entity: EntityType) -> Action:
        return self.entity_actions.get(entity, Action.BLOCK)

    def action_for_class(self, data_class: DataClass) -> Action:
        """Strongest action over all entity types of ``data_class``.

        ``UNKNOWN`` maps to ``unknown_content``. Used for document-level flags.
        """
        if data_class is DataClass.UNKNOWN:
            return self.unknown_content
        actions = [
            self.action_for(entity)
            for entity, cls in ENTITY_DATA_CLASS.items()
            if cls is data_class
        ]
        return Action.strongest(actions) if actions else Action.BLOCK

    @property
    def version_ref(self) -> str:
        """Opaque policy version reference for headers and audit (``PolicyVersionRef``)."""
        return str(self.version)


@dataclass(frozen=True, slots=True)
class InspectionResult:
    """Result of ``pipeline.inspect`` (interface I-4)."""

    decision: Action
    #: Count of findings per data class after overlap resolution, plus document flags.
    category_counts: Mapping[DataClass, int]
    #: Texts to send, same order as the input. ``None`` when the decision is BLOCK.
    transformed_texts: tuple[str, ...] | None = field(default=None, repr=False)
    #: Known placeholders K = issued ∪ incoming ∪ {[REDACTED]} (ADR-017). Tokens only.
    known_placeholders: frozenset[str] = field(default=frozenset(), repr=False)
    detector: str = ""
    detection_complete: bool = True
    block_reason: BlockReason | None = None

    def __post_init__(self) -> None:
        if self.decision is Action.BLOCK:
            if self.transformed_texts is not None:
                raise ValueError("blocked result must not carry texts")
            if self.block_reason is None:
                raise ValueError("blocked result needs a reason")
        elif self.transformed_texts is None:
            raise ValueError("released result needs texts")


@dataclass(frozen=True, slots=True)
class OutputCheckResult:
    """Result of ``pipeline.check_output`` (ADR-017 R-17-05 to R-17-13)."""

    #: ALLOW, REDACT or BLOCK. PSEUDONYMIZE never occurs on the output side.
    decision: Action
    #: Releasable text. ``None`` when the decision is BLOCK.
    text: str | None = field(default=None, repr=False)
    category_counts: Mapping[DataClass, int] = field(default_factory=dict)
    #: Number of invented placeholders replaced by ``[UNBEKANNT]``.
    placeholders_unknown: int = 0
    block_reason: BlockReason | None = None

    def __post_init__(self) -> None:
        if self.decision is Action.PSEUDONYMIZE:
            raise ValueError("output check never pseudonymizes")
        if self.decision is Action.BLOCK:
            if self.text is not None:
                raise ValueError("blocked output must not carry text")
            if self.block_reason is None:
                raise ValueError("blocked output needs a reason")
        elif self.text is None:
            raise ValueError("released output needs text")


def empty_category_counts() -> dict[DataClass, int]:
    """All eight data classes with count 0, in declaration order."""
    return dict.fromkeys(DataClass, 0)
