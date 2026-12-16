"""``POST /api/v1/privacy/preview`` (D1-08; ST-API-17, ST-API-18, T30 proposal, INV-12)."""

from __future__ import annotations

import pytest
from gateway.domain.stores import StoreError
from gateway.platform.ratelimit import SlidingWindowLimiter
from gw_privacy.testing import StaticDetector
from gw_privacy.types import Action, BlockReason, DetectionResult, InspectionResult

from tests.integration.data_plane.conftest import (
    API_PRINCIPAL,
    SESSION_PRINCIPAL,
    DataPlane,
    PlaneFactory,
)
from tests.integration.data_plane.fakes import AHV, CANARY, EMAIL, IBAN, PERSON_NAME


def _assert_untouched(plane: DataPlane) -> None:
    """T30 / INV-12: no provider port, no persistence of anything."""
    assert plane.provider.requests == []
    assert plane.registry.resolve_calls == []
    assert plane.audit.starts == []
    assert plane.audit.finishes == []
    assert plane.usage.records == []


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_preview_pseudonymizes_without_provider_call(plane: DataPlane) -> None:
    response = plane.preview(f"Bitte schreibe an {PERSON_NAME} ({EMAIL}). {CANARY}")

    assert response.status_code == 200
    assert response.json() == {
        "decision": "pseudonymize",
        "category_counts": {"PERSON": 1, "CONTACT": 1},
        "transformed_text": f"Bitte schreibe an [PERSON_1] ([EMAIL_1]). {CANARY}",
        "detector": "heuristic",
    }
    assert response.headers["x-privacy-decision"] == "pseudonymize"
    assert response.headers["x-policy-version"] == "1"
    assert response.headers["cache-control"] == "no-store"
    assert plane.registry.routes_calls == 1
    _assert_untouched(plane)


def test_preview_redacts(plane: DataPlane) -> None:
    response = plane.preview(f"Konto {IBAN} von {PERSON_NAME}")
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "redact"
    assert body["transformed_text"] == "Konto [REDACTED] von [PERSON_1]"
    assert IBAN not in response.text


def test_preview_allow_has_empty_counts(plane: DataPlane) -> None:
    response = plane.preview("Fasse die Vorteile einer Viertagewoche zusammen.")
    assert response.status_code == 200
    assert response.json()["category_counts"] == {}
    assert response.json()["decision"] == "allow"
    assert response.headers["x-privacy-decision"] == "allow"


def test_preview_block_is_200_without_text(plane: DataPlane) -> None:
    """AK-17.3: a policy block is a result, without text, values or positions."""
    response = plane.preview(f"Die AHV-Nummer von {PERSON_NAME} lautet {AHV}.")

    assert response.status_code == 200
    assert response.json() == {
        "decision": "block",
        "category_counts": {"CH_ID": 1, "PERSON": 1},
        "detector": "heuristic",
    }
    assert response.headers["x-privacy-decision"] == "block"
    assert AHV not in response.text
    assert PERSON_NAME not in response.text
    _assert_untouched(plane)


def test_preview_not_analyzable_is_a_block_result(plane: DataPlane) -> None:
    """ADR-015 E6: content that cannot be analysed is a block result like a policy block
    (privacy-preview.md rule 7: the preview never answers 403 POLICY_BLOCKED)."""
    plane.core.inspect_override = lambda texts: InspectionResult(
        decision=Action.BLOCK, category_counts={}, block_reason=BlockReason.NOT_ANALYZABLE
    )
    response = plane.preview(f"Hallo {PERSON_NAME}")

    assert response.status_code == 200
    assert response.json() == {"decision": "block", "category_counts": {}, "detector": "heuristic"}
    assert response.headers["x-privacy-decision"] == "block"
    assert PERSON_NAME not in response.text
    _assert_untouched(plane)


@pytest.mark.parametrize(
    "reason",
    [r for r in BlockReason if r not in {BlockReason.POLICY, BlockReason.NOT_ANALYZABLE}],
)
def test_preview_technical_block_is_503(plane: DataPlane, reason: BlockReason) -> None:
    plane.core.inspect_override = lambda texts: InspectionResult(
        decision=Action.BLOCK, category_counts={}, block_reason=reason
    )
    response = plane.preview(f"Hallo {PERSON_NAME}")
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "PRIVACY_UNAVAILABLE"
    assert error["details"] == {"provider_dispatched": False, "stage": "input"}
    assert "x-privacy-decision" not in response.headers
    assert response.headers["x-policy-version"] == "1"
    _assert_untouched(plane)


def test_preview_with_unavailable_detector_is_503(make_plane: PlaneFactory) -> None:
    """AK-17.5: no 'unchecked allow' result."""
    plane = make_plane(detector=StaticDetector(DetectionResult.incomplete("UNAVAILABLE")))
    response = plane.preview(f"Hallo {PERSON_NAME}")
    assert response.status_code == 503
    assert "transformed_text" not in response.text
    _assert_untouched(plane)


@pytest.mark.parametrize("missing", ["with_stores", "with_providers", "with_detector"])
def test_preview_missing_component_is_503(make_plane: PlaneFactory, missing: str) -> None:
    plane = make_plane(**{missing: False})
    response = plane.preview("Hallo")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PRIVACY_UNAVAILABLE"


def test_preview_policy_failure_is_503(plane: DataPlane) -> None:
    plane.policies.error = StoreError()
    response = plane.preview("Hallo")
    assert response.status_code == 503
    assert plane.core.inspect_calls == []


def test_preview_unknown_alias_is_403(plane: DataPlane) -> None:
    response = plane.preview("Hallo", model="unapproved-route")
    assert response.status_code == 403
    assert response.json()["error"]["details"] == {"reason": "MODEL_NOT_APPROVED"}
    assert plane.core.inspect_calls == []
    _assert_untouched(plane)


def test_preview_registry_failure_is_503(plane: DataPlane) -> None:
    plane.registry.error = RuntimeError("registry down")
    assert plane.preview("Hallo").status_code == 503
    _assert_untouched(plane)


def test_preview_is_rate_limited_per_actor(plane: DataPlane) -> None:
    """ST-API-18 / T11 R-06: own limit, 429 with Retry-After, no check, no provider."""
    clock = FakeClock()
    plane.app.state.preview_limiters = {
        "api_key": SlidingWindowLimiter(3, 60.0, clock=clock),
        "session": SlidingWindowLimiter(3, 60.0, clock=clock),
    }
    for _ in range(3):
        assert plane.preview("Hallo").status_code == 200

    limited = plane.preview(f"Hallo {PERSON_NAME}")
    assert limited.status_code == 429
    error = limited.json()["error"]
    assert error["code"] == "RATE_LIMITED"
    assert error["details"] == {"reason": "RATE_LIMIT"}
    retry_after = int(limited.headers["retry-after"])
    assert 1 <= retry_after <= 61
    assert len(plane.core.inspect_calls) == 3
    assert "x-privacy-decision" not in limited.headers

    clock.now += retry_after
    assert plane.preview("Hallo").status_code == 200
    _assert_untouched(plane)


def test_preview_limit_does_not_affect_chat(plane: DataPlane) -> None:
    plane.app.state.preview_limiters = {
        "api_key": SlidingWindowLimiter(1, 60.0),
        "session": SlidingWindowLimiter(1, 60.0),
    }
    assert plane.preview("Hallo").status_code == 200
    assert plane.preview("Hallo").status_code == 429
    assert plane.chat("Hallo").status_code == 200


def test_preview_limit_is_keyed_by_principal(make_plane: PlaneFactory) -> None:
    first = make_plane(principal=API_PRINCIPAL)
    limiters = {
        "api_key": SlidingWindowLimiter(1, 60.0),
        "session": SlidingWindowLimiter(1, 60.0),
    }
    first.app.state.preview_limiters = limiters
    assert first.preview("Hallo").status_code == 200
    assert first.preview("Hallo").status_code == 429

    second = make_plane(principal=SESSION_PRINCIPAL)
    second.app.state.preview_limiters = limiters
    assert second.preview("Hallo").status_code == 200


def test_default_preview_limiter_is_created_once(plane: DataPlane) -> None:
    for _ in range(2):
        assert plane.preview("Hallo").status_code == 200
    limiters = plane.app.state.preview_limiters
    assert set(limiters) == {"api_key", "session"}
    assert plane.preview("Hallo").status_code == 200
    assert plane.app.state.preview_limiters is limiters
