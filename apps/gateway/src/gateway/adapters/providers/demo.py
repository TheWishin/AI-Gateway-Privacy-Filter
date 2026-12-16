"""Demo provider (D1-07): deterministic simulation inside the gateway, no network at all.

The answer is German and lists the distinct placeholder tokens (for example ``[PERSON_1]``,
``[EMAIL_1]``, ``[REDACTED]``) found in the last user message, in order of first appearance.
No other part of the received text is echoed, so the audience sees that only placeholders
reached the provider.

Documented trigger for the demo of the answer check: if the last user message contains
``Demo: Antwortprüfung`` (or ``Demo: Antwortpruefung``, case-insensitive), the answer also
contains a new synthetic IBAN (valid check digits, test bank code 00000) and the invented
placeholder ``[PERSON_99]``. The gateway's answer check then redacts the IBAN and replaces the
invented placeholder (D1-05, R-17-06 to R-17-12).

Token usage is simulated: one token per whitespace-separated word. ``max_tokens`` cuts the
answer after that many words and reports ``finish_reason="length"``.
"""

from __future__ import annotations

import re
from typing import Final

from gateway.adapters.providers.http import check_canonical_request, check_timeout
from gateway.domain.providers import (
    DEMO_PROVIDER_ID,
    CanonicalRequest,
    CanonicalResponse,
    FinishReason,
    TokenUsage,
)

#: Trigger phrases (compared case-insensitively) for the answer-check demonstration.
ANSWER_CHECK_TRIGGERS: Final = ("demo: antwortprüfung", "demo: antwortpruefung")
#: Synthetic Swiss IBAN with valid MOD-97 check digits (test bank code 00000, not an account).
DEMO_SYNTHETIC_IBAN: Final = "CH56 0000 0000 4819 2037 5"
#: Placeholder the gateway never assigned; the answer check must flag it.
DEMO_INVENTED_PLACEHOLDER: Final = "[PERSON_99]"
#: Most placeholders listed in one answer; the rest is only counted.
MAX_LISTED_PLACEHOLDERS: Final = 20

_PLACEHOLDER: Final = re.compile(r"\[(?:[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_[0-9]{1,4}|REDACTED)\]")
_PREFIX: Final = "Demo-Anbieter (Simulation im Gateway, keine echte KI):"


def placeholders_in(text: str) -> list[str]:
    """Distinct placeholder tokens of ``text`` in order of first appearance."""
    seen: dict[str, None] = {}
    for match in _PLACEHOLDER.finditer(text):
        seen.setdefault(match.group(0), None)
    return list(seen)


def _wants_answer_check(text: str) -> bool:
    folded = text.casefold()
    return any(trigger in folded for trigger in ANSWER_CHECK_TRIGGERS)


def _answer(text: str) -> str:
    tokens = placeholders_in(text)
    if tokens:
        listed = ", ".join(tokens[:MAX_LISTED_PLACEHOLDERS])
        rest = len(tokens) - MAX_LISTED_PLACEHOLDERS
        more = f" und {rest} weitere" if rest > 0 else ""
        body = (
            f"Ich habe Ihre Nachricht erhalten. Darin standen nur diese Platzhalter: "
            f"{listed}{more}. Die Originalwerte habe ich nie gesehen."
        )
    else:
        body = "Ich habe Ihre Nachricht erhalten. Sie enthielt keine Platzhalter."
    if _wants_answer_check(text):
        body += (
            f" Zur Vorführung der Antwortprüfung enthält diese Antwort die erfundene IBAN "
            f"{DEMO_SYNTHETIC_IBAN} und den erfundenen Platzhalter {DEMO_INVENTED_PLACEHOLDER}."
        )
    return f"{_PREFIX} {body}"


def _words(text: str) -> int:
    return len(text.split())


class DemoProvider:
    """``ProviderPort`` without network access; the same request always gives the same answer."""

    @property
    def provider_id(self) -> str:
        return DEMO_PROVIDER_ID

    def complete(self, request: CanonicalRequest, *, timeout_s: float) -> CanonicalResponse:
        check_timeout(timeout_s)
        check_canonical_request(request)
        last_user = next((m.content for m in reversed(request.messages) if m.role == "user"), "")
        words = _answer(last_user).split(" ")
        finish_reason: FinishReason = "length" if len(words) > request.max_tokens else "stop"
        text = " ".join(words[: request.max_tokens])
        usage = TokenUsage(
            input_tokens=sum(_words(m.content) for m in request.messages),
            output_tokens=_words(text),
        )
        return CanonicalResponse(text=text, finish_reason=finish_reason, usage=usage)

    def __repr__(self) -> str:
        return "DemoProvider()"
