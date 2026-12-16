"""Cached readiness probes (security review egress-providers-01, ADR-003 item 4).

``/health/ready`` must not hit the classifier runtime on every poll, and parallel polls must not
pile up behind a slow runtime. ``CachedProbe`` keeps the last answer for a short time and runs
at most one probe at a time; a caller that finds a probe running gets the last answer (false
before the first one). Logs carry the event name and the component only, never text.

``privacy_canary`` checks that the privacy check of the data plane works on fixed synthetic
texts (``/health/ready`` probe ``privacy_check``): rule scanner, decision, transformation and
egress recheck, including that the recheck blocks a value left in the payload (a recheck that
lets everything pass is caught too). The detector is only checked for not failing or
over-detecting, not for what it finds.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Final

from gw_privacy import pipeline
from gw_privacy import policy as policy_engine
from gw_privacy.policy.defaults import default_policy_document
from gw_privacy.ports import LocalClassifier
from gw_privacy.types import (
    Action,
    BlockReason,
    ClassificationContext,
    DataClass,
    DetectionResult,
    DetectionStatus,
    InspectionResult,
)

logger = logging.getLogger("gateway.readiness")

#: How long a probe answer stays valid, in seconds.
PROBE_TTL_S: Final = 10.0


class CachedProbe:
    def __init__(
        self,
        probe: Callable[[], bool],
        *,
        name: str,
        ttl_s: float = PROBE_TTL_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._probe = probe
        self._name = name
        self._ttl_s = ttl_s
        self._clock = clock
        self._lock = threading.Lock()
        self._ready = False
        self._checked_at: float | None = None

    def __call__(self) -> bool:
        if not self._lock.acquire(blocking=False):
            return self._ready
        try:
            checked_at = self._checked_at
            if checked_at is not None and self._clock() - checked_at < self._ttl_s:
                return self._ready
            try:
                ready = self._probe() is True
            except Exception:  # noqa: BLE001 - a failing probe means: not ready
                ready = False
            if checked_at is None or ready != self._ready:
                if ready:
                    logger.info("component_ready", extra={"component": self._name})
                else:
                    logger.warning("component_not_ready", extra={"component": self._name})
            self._ready = ready
            self._checked_at = self._clock()
            return ready
        finally:
            self._lock.release()


# --- Privacy canary ----------------------------------------------------------------------------
#
# Before the rule scanner was merged, ``/health/ready`` said ok while every request was
# blocked. The canary runs fixed synthetic texts through ``pipeline.inspect``, the check every
# request goes through, and is ready only if it detects, replaces and allows as expected and
# the egress recheck of the same facade blocks a value that was not replaced. It never touches
# the stores (no audit, no usage), never calls a provider and logs nothing; the texts exist only
# inside ``privacy_canary``.

#: Placeholder the transformation issues for the first e-mail address of a request.
CANARY_EMAIL_PLACEHOLDER: Final = "[EMAIL_1]"


def canary_texts() -> tuple[str, str, str]:
    """E-mail text, value text (e-mail and AHV number) and clean sentence. The values are
    synthetic (reserved domain, AHV number of the form 756.0000.xxxx.xx with a valid check
    digit) and are assembled from parts, so no value stands contiguously in the source."""
    mail = "kanarie" + "@" + "example" + ".com"
    ahv = ".".join(("756", "0000", "4711", "09"))
    return (
        f"Bitte antworten Sie an {mail}.",
        f"Kontakt {mail}, Versichertennummer {ahv}.",
        "Die Sitzung beginnt morgen um neun Uhr im grossen Saal.",
    )


class _RulesOnly:
    """Detector stand-in without findings: with it the canary runs the rule scanner, the
    policy decision, the transformation and the egress recheck without any model call."""

    @property
    def label(self) -> str:
        return "rules-only"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        return DetectionResult(status=DetectionStatus.COMPLETE, detector=self.label)


#: Used instead of a model classifier (see ``gateway.adapters.detection``).
RULES_ONLY: Final[LocalClassifier] = _RulesOnly()


def _counts(result: InspectionResult) -> dict[str, int]:
    return {str(name): count for name, count in result.category_counts.items() if count}


def privacy_canary(detector: LocalClassifier) -> bool:
    """True only if the request check behaves as expected on the canary texts.

    Policy: the default policy (store version 1), not the active one, so that a policy change
    by the admin never makes the gateway unready. Expected: (1) the e-mail address is replaced
    by its placeholder while the clean sentence passes unchanged; (2) the text with e-mail and
    AHV number is detected (both classes counted) and blocked by the platform minimum;
    (3) the clean sentence alone is allowed unchanged; (4) the egress recheck blocks the e-mail
    text as it was before the transformation, with the placeholder of step 1 as known
    placeholder. Incomplete detection fails each step.

    Coverage: the rule scanner, the policy decision, the transformation and the egress
    recheck. Steps 1 and 3 catch a recheck that fails or blocks a clean payload, step 4 one
    that lets everything pass (fail open). The detector is only checked for not failing
    (raising or incomplete) and for not over-detecting (the clean sentence must stay clean),
    not for what it finds: the rule scanner already finds both values, so a detector that finds
    nothing still passes.
    """
    mail_text, value_text, clean_text = canary_texts()
    policy = policy_engine.parse_policy(
        default_policy_document(), policy_id="readiness-canary", version=1
    )

    replaced = pipeline.inspect((mail_text, clean_text), policy, detector)
    texts = replaced.transformed_texts
    if (
        replaced.decision is not Action.PSEUDONYMIZE
        or not replaced.detection_complete
        or texts is None
        or len(texts) != 2
        or CANARY_EMAIL_PLACEHOLDER not in texts[0]
        or "@" in texts[0]
        or texts[1] != clean_text
        or _counts(replaced).get(DataClass.CONTACT.value, 0) < 1
    ):
        return False

    blocked = pipeline.inspect((value_text,), policy, detector)
    counts = _counts(blocked)
    if (
        blocked.decision is not Action.BLOCK
        or blocked.block_reason is not BlockReason.POLICY
        or not blocked.detection_complete
        or counts.get(DataClass.CH_ID.value, 0) < 1
        or counts.get(DataClass.CONTACT.value, 0) < 1
    ):
        return False

    allowed = pipeline.inspect((clean_text,), policy, detector)
    if (
        allowed.decision is not Action.ALLOW
        or not allowed.detection_complete
        or allowed.transformed_texts != (clean_text,)
        or _counts(allowed)
    ):
        return False

    # A payload in which the transformation left the e-mail address in place: the recheck that
    # ``pipeline.inspect`` runs on every payload before it is sent must refuse it.
    recheck = pipeline.recheck_egress((mail_text,), replaced.known_placeholders, policy, detector)
    return recheck is Action.BLOCK


def build_privacy_probe(detector: LocalClassifier, *, ttl_s: float = PROBE_TTL_S) -> CachedProbe:
    """``privacy_canary`` behind the cache and single flight of ``CachedProbe``."""
    return CachedProbe(lambda: privacy_canary(detector), name="privacy_check", ttl_s=ttl_s)
