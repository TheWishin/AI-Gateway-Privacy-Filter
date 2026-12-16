"""Data plane error variants (D1-08)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

#: Catalogue text for a blocked provider answer (docs/design/api/fehlerkatalog.md ÄV-FK-02,
#: docs/design/api/examples/errors.json). The standard POLICY_BLOCKED text says that nothing
#: was sent, which is wrong after the provider call.
OUTPUT_BLOCKED_MESSAGE: Final = (
    "Die Antwort wurde gemäss Organisationsrichtlinie gesperrt. Die Anfrage wurde an den "
    "KI-Anbieter übermittelt, die Antwort wird nicht ausgeliefert. Formulieren Sie die "
    "Anfrage anders."
)


class OutputBlockedError(GatewayError):
    """403 POLICY_BLOCKED for an answer blocked by the output check (stage ``output``).

    The data plane routes render it with ``OUTPUT_BLOCKED_MESSAGE``; any other handler still
    produces a valid 403 envelope with the standard text (fail closed either way).
    """

    message: Final = OUTPUT_BLOCKED_MESSAGE

    def __init__(
        self,
        *,
        category_counts: Mapping[str, int],
        headers: Mapping[str, str],
        reason: ErrorReason = ErrorReason.POLICY_RULE,
    ) -> None:
        """``reason`` is POLICY_RULE or, for an answer that cannot be analysed (ADR-017
        R-17-13), NOT_ANALYZABLE."""
        super().__init__(
            ErrorCode.POLICY_BLOCKED,
            reason=reason,
            details={
                "stage": "output",
                "category_counts": dict(category_counts),
                "provider_dispatched": True,
            },
            headers=headers,
        )
