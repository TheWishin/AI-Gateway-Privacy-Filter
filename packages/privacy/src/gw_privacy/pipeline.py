"""Pipeline facade (interface I-4, ticket D1-05, owner: team B). Frozen signatures (D1-02).

The data plane (D1-08) only talks to this module.
"""

from __future__ import annotations

from collections.abc import Sequence

from gw_privacy.egress import recheck_egress
from gw_privacy.output import check_output
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import InspectionResult, PolicySnapshot

__all__ = ["check_output", "inspect", "recheck_egress"]


def inspect(
    texts: Sequence[str], policy: PolicySnapshot, detector: LocalClassifier
) -> InspectionResult:
    """Scan, classify, decide and transform all text-bearing fields of one request.

    Steps: incoming placeholders -> rule scan (with ``policy.custom_terms``) -> detector ->
    overlap resolution -> decision -> transformation -> egress recheck. Every exception results
    in BLOCK with ``BlockReason.INTERNAL_ERROR`` (never pass-through); incomplete detection
    results in BLOCK with ``BlockReason.DETECTION_INCOMPLETE``.
    """
    raise NotImplementedError("D1-05")
