"""Output check of the provider answer (ticket D1-05, owner: team B). Frozen signature (D1-02).

Rules: ADR-017 R-17-05 to R-17-13.
"""

from __future__ import annotations

from gw_privacy.ports import LocalClassifier
from gw_privacy.types import OutputCheckResult, PolicySnapshot


def check_output(
    text: str,
    known_placeholders: frozenset[str],
    policy: PolicySnapshot,
    detector: LocalClassifier | None = None,
    *,
    truncated: bool = False,
) -> OutputCheckResult:
    """Check the complete, buffered answer before release.

    Known placeholders stay; invented ones become ``[UNBEKANNT]``; new findings of a BLOCK class
    block the whole answer; other findings become ``[REDACTED]`` (PSEUDONYMIZE -> REDACT); no
    re-identification. ``truncated`` (finish_reason ``length``) also drops the last unfinished
    word (R-17-11). Exceptions inside -> BLOCK with ``BlockReason.INTERNAL_ERROR``.
    """
    raise NotImplementedError("D1-05")
