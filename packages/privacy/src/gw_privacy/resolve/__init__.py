"""Overlap resolution (ticket D1-04, owner: team B).

Frozen signature (D1-02). Semantics: docs/design/pipeline/core/spannen-zusammenfuehrung.md and
auswertungssemantik.md R7.
"""

from __future__ import annotations

from collections.abc import Sequence

from gw_privacy.types import Finding, PolicySnapshot


def resolve_overlaps(findings: Sequence[Finding], policy: PolicySnapshot) -> list[Finding]:
    """Return non-overlapping findings sorted by start.

    Overlaps: strongest action wins, then the longest span, then a stable tie-breaker
    (source RULE before MODEL before HEURISTIC, then entity name). A model or heuristic
    finding never removes a rule finding (INV-03): if a weaker finding would win over a rule
    finding, the merged span keeps the stronger action.
    """
    raise NotImplementedError("D1-04")
