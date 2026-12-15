"""Egress recheck (ticket D1-05, owner: team B). Frozen signature (D1-02)."""

from __future__ import annotations

from collections.abc import Sequence

from gw_privacy.ports import LocalClassifier
from gw_privacy.types import Action, PolicySnapshot


def recheck_egress(
    texts: Sequence[str],
    known_placeholders: frozenset[str],
    policy: PolicySnapshot,
    detector: LocalClassifier | None = None,
) -> Action:
    """Scan the rebuilt payload texts again (INV-06).

    Returns ALLOW only if no finding remains outside known placeholders; otherwise BLOCK.
    Any exception inside counts as BLOCK. Must be called on the exact texts that are sent.
    """
    raise NotImplementedError("D1-05")
