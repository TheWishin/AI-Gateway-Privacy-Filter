"""Effective action of a finding or document flag (shared by ``decide`` and ``resolve_overlaps``).

The platform minimum is applied again on every evaluation (INV-31, defence in depth), so even a
hand-built or corrupted snapshot can never weaken SECRET, CH_ID or HIGH_RISK. Source and
certainty never change an action: model, heuristic and look-alike findings get the action of
their entity type (INV-03, ST-RULE-11). Anything malformed yields BLOCK (fail closed).
"""

from __future__ import annotations

from typing import Final

from gw_privacy.policy.defaults import PLATFORM_MINIMUM
from gw_privacy.types import (
    ENTITY_DATA_CLASS,
    Action,
    DataClass,
    EntityType,
    Finding,
    PolicySnapshot,
)

#: D1 never releases UNKNOWN content (backlog release-d1-demo section 9); valid snapshots carry
#: ``unknown_content`` BLOCK anyway, this floor only guards hand-built snapshots.
UNKNOWN_CONTENT_FLOOR: Final = Action.BLOCK


def as_snapshot(policy: object) -> PolicySnapshot | None:
    """``policy`` if it is a ``PolicySnapshot``, else ``None`` (callers raise and block)."""
    return policy if isinstance(policy, PolicySnapshot) else None


def entity_action(entity: object, policy: PolicySnapshot) -> Action:
    """Action for a finding of ``entity``: policy rule (deny by default), raised to the minimum."""
    if not isinstance(entity, EntityType):
        return Action.BLOCK
    configured: object = policy.action_for(entity)
    floor = PLATFORM_MINIMUM.get(ENTITY_DATA_CLASS[entity], Action.ALLOW)
    return _at_least(configured, floor)


def finding_action(finding: object, policy: PolicySnapshot) -> Action:
    """Action for ``finding``; anything that is not a ``Finding`` blocks."""
    if not isinstance(finding, Finding):
        return Action.BLOCK
    return entity_action(finding.entity, policy)


def flag_action(flag: object, policy: PolicySnapshot) -> Action:
    """Action for a document-level flag; unknown classes block."""
    if not isinstance(flag, DataClass):
        return Action.BLOCK
    if flag is DataClass.UNKNOWN:
        unknown: object = policy.unknown_content
        return _at_least(unknown, UNKNOWN_CONTENT_FLOOR)
    configured: object = policy.action_for_class(flag)
    return _at_least(configured, PLATFORM_MINIMUM.get(flag, Action.ALLOW))


def _at_least(configured: object, floor: Action) -> Action:
    if not isinstance(configured, Action):
        return Action.BLOCK
    return configured if configured.rank >= floor.rank else floor
