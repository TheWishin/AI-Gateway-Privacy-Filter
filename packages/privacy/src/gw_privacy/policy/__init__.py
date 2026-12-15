"""Policy engine (ticket D1-04, owner: team B).

Frozen signatures (D1-02). D1-04 replaces the bodies and may add private modules.
Semantics: docs/design/pipeline/policy/{policy-schema,auswertungssemantik,
fail-closed-und-unbekannte-zustaende}.md
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from gw_privacy.policy.defaults import (
    DEFAULT_ENTITY_ACTIONS,
    PLATFORM_MINIMUM,
    POLICY_SCHEMA_VERSION,
    default_policy_document,
)
from gw_privacy.types import Action, DataClass, Finding, PolicySnapshot

__all__ = [
    "DEFAULT_ENTITY_ACTIONS",
    "PLATFORM_MINIMUM",
    "POLICY_SCHEMA_VERSION",
    "PolicyError",
    "decide",
    "default_policy_document",
    "parse_policy",
]


class PolicyError(Exception):
    """Invalid policy document. ``code`` is stable (e.g. ``UNKNOWN_FIELD``,
    ``PLATFORM_MINIMUM_VIOLATION``); ``pointer`` is a JSON pointer into the document
    (``/rules/3/action``) and never contains values or custom terms."""

    def __init__(self, code: str, pointer: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.pointer = pointer


def parse_policy(document: Mapping[str, object], *, policy_id: str, version: int) -> PolicySnapshot:
    """Validate a ``schema_version`` 2 policy definition and build the effective snapshot.

    Rejects unknown fields, missing fields, wrong types (no coercion), duplicate entity rules,
    unknown entities or actions, invalid custom terms and every rule weaker than
    ``PLATFORM_MINIMUM`` (``PolicyError``). Never returns a snapshot that is weaker than the
    platform minimum.
    """
    raise NotImplementedError("D1-04")


def decide(
    findings: Sequence[Finding],
    flags: Collection[DataClass],
    policy: PolicySnapshot,
    *,
    detection_complete: bool,
) -> Action:
    """Strongest action over all findings and document flags.

    No findings, no flags and complete detection -> ALLOW. Incomplete detection -> BLOCK.
    A flag uses ``policy.action_for_class``; ``UNKNOWN`` uses ``policy.unknown_content``.
    The platform minimum is applied again here (defence in depth).
    """
    raise NotImplementedError("D1-04")
