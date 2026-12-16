"""Error envelope and error codes (Master v0.2 section 06, D1-02).

Public body: ``{"error": {"code", "message", "request_id", "details"?}}``. Messages are fixed
German texts; no input, no upstream text, no exception message ever reaches a client.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Final


class ErrorCode(StrEnum):
    INVALID_REQUEST = "INVALID_REQUEST"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    POLICY_BLOCKED = "POLICY_BLOCKED"
    NOT_FOUND = "NOT_FOUND"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    RATE_LIMITED = "RATE_LIMITED"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    PRIVACY_UNAVAILABLE = "PRIVACY_UNAVAILABLE"
    PROVIDER_TIMEOUT = "PROVIDER_TIMEOUT"


class ErrorReason(StrEnum):
    """Optional refinement in ``error.details.reason`` (subset of API-ABW-02, proposed)."""

    MALFORMED_JSON = "MALFORMED_JSON"
    DUPLICATE_KEY = "DUPLICATE_KEY"
    UNKNOWN_FIELD = "UNKNOWN_FIELD"
    INVALID_VALUE = "INVALID_VALUE"
    UNSUPPORTED_FEATURE = "UNSUPPORTED_FEATURE"
    LIMIT_EXCEEDED = "LIMIT_EXCEEDED"
    PLATFORM_MINIMUM_VIOLATION = "PLATFORM_MINIMUM_VIOLATION"
    MODEL_NOT_APPROVED = "MODEL_NOT_APPROVED"
    CSRF_CHECK_FAILED = "CSRF_CHECK_FAILED"
    POLICY_RULE = "POLICY_RULE"
    NOT_ANALYZABLE = "NOT_ANALYZABLE"
    NO_ACTIVE_POLICY = "NO_ACTIVE_POLICY"
    RATE_LIMIT = "RATE_LIMIT"
    PROVIDER_RATE_LIMITED = "PROVIDER_RATE_LIMITED"
    REAL_PROVIDERS_DISABLED = "REAL_PROVIDERS_DISABLED"


HTTP_STATUS: Final[Mapping[ErrorCode, int]] = MappingProxyType(
    {
        ErrorCode.INVALID_REQUEST: 400,
        ErrorCode.UNAUTHENTICATED: 401,
        ErrorCode.FORBIDDEN: 403,
        ErrorCode.POLICY_BLOCKED: 403,
        ErrorCode.NOT_FOUND: 404,
        ErrorCode.PAYLOAD_TOO_LARGE: 413,
        ErrorCode.RATE_LIMITED: 429,
        ErrorCode.PROVIDER_ERROR: 502,
        ErrorCode.PRIVACY_UNAVAILABLE: 503,
        ErrorCode.PROVIDER_TIMEOUT: 504,
    }
)

#: Fixed public messages from the error catalog (docs/design/api/examples/errors.json).
MESSAGES: Final[Mapping[ErrorCode, str]] = MappingProxyType(
    {
        ErrorCode.INVALID_REQUEST: (
            "Die Anfrage ist ungültig und wurde nicht verarbeitet. Es wurde nichts an einen "
            "KI-Anbieter gesendet. Prüfen Sie Aufbau und Felder der Anfrage und senden Sie "
            "sie erneut."
        ),
        ErrorCode.UNAUTHENTICATED: (
            "Die Anmeldung fehlt oder ist nicht mehr gültig. Die Anfrage wurde nicht "
            "verarbeitet. Melden Sie sich neu an oder verwenden Sie ein gültiges "
            "Gateway-Token."
        ),
        ErrorCode.FORBIDDEN: (
            "Für diese Aktion fehlt die Berechtigung. Die Anfrage wurde nicht ausgeführt. "
            "Wenden Sie sich an die Administration Ihrer Organisation."
        ),
        ErrorCode.POLICY_BLOCKED: (
            "Die Anfrage wurde gemäss Organisationsrichtlinie gesperrt. Es wurde nichts an "
            "einen KI-Anbieter gesendet. Entfernen Sie vertrauliche Angaben und senden Sie "
            "die Anfrage erneut."
        ),
        ErrorCode.NOT_FOUND: (
            "Die Ressource wurde nicht gefunden. Es wurde nichts geändert. Prüfen Sie die "
            "Kennung und den gewählten Mandanten."
        ),
        ErrorCode.PAYLOAD_TOO_LARGE: (
            "Die Anfrage ist zu gross und wurde nicht verarbeitet. Es wurde nichts an einen "
            "KI-Anbieter gesendet. Kürzen Sie den Text oder den Verlauf und senden Sie die "
            "Anfrage erneut."
        ),
        ErrorCode.RATE_LIMITED: (
            "Das Limit für Anfragen ist erreicht. Die Anfrage wurde nicht verarbeitet. Warten "
            "Sie die im Header Retry-After genannte Zeit ab und senden Sie die Anfrage dann "
            "erneut."
        ),
        ErrorCode.PROVIDER_ERROR: (
            "Der KI-Anbieter hat keine verwertbare Antwort geliefert. Die Anfrage kann "
            "bereits übermittelt worden sein. Wiederholen Sie nur bei Bedarf: Eine "
            "Wiederholung kann doppelt abgerechnet werden."
        ),
        ErrorCode.PRIVACY_UNAVAILABLE: (
            "Die Datenschutzprüfung ist vorübergehend nicht verfügbar. Ohne abgeschlossene "
            "Prüfung gibt das Gateway keine Inhalte weiter. Versuchen Sie es in einigen "
            "Minuten erneut."
        ),
        ErrorCode.PROVIDER_TIMEOUT: (
            "Der KI-Anbieter hat nicht rechtzeitig geantwortet. Die Anfrage kann bereits "
            "übermittelt worden sein. Wiederholen Sie nur bei Bedarf: Eine Wiederholung kann "
            "doppelt abgerechnet werden."
        ),
    }
)


class GatewayError(Exception):
    """Raised anywhere in the gateway to produce an error envelope.

    ``status`` overrides the default HTTP status of ``code`` (e.g. 405 or 415 with
    ``INVALID_REQUEST``). ``details`` must only contain enumerable values and counts.
    """

    def __init__(
        self,
        code: ErrorCode,
        *,
        reason: ErrorReason | None = None,
        status: int | None = None,
        details: Mapping[str, object] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code.value)
        self.code = code
        self.reason = reason
        self.status = status if status is not None else HTTP_STATUS[code]
        self.details = dict(details or {})
        self.headers = dict(headers or {})

    def body_details(self) -> dict[str, object] | None:
        details = dict(self.details)
        if self.reason is not None:
            details["reason"] = self.reason.value
        return details or None


def error_body(
    code: ErrorCode, request_id: str, details: Mapping[str, object] | None = None
) -> dict[str, object]:
    error: dict[str, object] = {
        "code": code.value,
        "message": MESSAGES[code],
        "request_id": request_id,
    }
    if details:
        error["details"] = dict(details)
    return {"error": error}
