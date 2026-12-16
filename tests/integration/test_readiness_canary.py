"""``/health/ready`` with the privacy canary on the real stack (SQLite store, heuristic
detector): ready only if the request check works; the canary writes no audit or usage rows and
never reaches a log."""

from __future__ import annotations

import logging
from datetime import date

import pytest
from fastapi.testclient import TestClient
from gateway.application.readiness import CachedProbe
from gateway.bootstrap import build_services, create_app
from gateway.platform.config import Settings
from gw_privacy import pipeline
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.types import (
    Action,
    BlockReason,
    ClassificationContext,
    DetectionResult,
    InspectionResult,
)


def _ready(settings: Settings) -> tuple[int, object]:
    services = build_services(settings)
    with TestClient(create_app(settings, services=services)) as client:
        response = client.get("/health/ready")
    return response.status_code, response.json()


def test_working_check_is_ready_and_leaves_no_trace(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    services = build_services(settings)
    probe = services.privacy_ready
    assert isinstance(probe, CachedProbe)
    with TestClient(create_app(settings, services=services)) as client:
        for _ in range(3):
            probe._checked_at = None  # expire the cache: run the canary on every poll
            response = client.get("/health/ready")
            assert (response.status_code, response.json()) == (200, {"status": "ok"})
    assert services.stores is not None
    assert services.stores.audit.list() == []
    today = date.today()
    assert services.stores.usage.report(start=today, end=today) == []
    dump = " ".join(record.getMessage() + repr(record.__dict__) for record in caplog.records)
    # Parts of the canary texts that cannot occur in timestamps, ids or library messages.
    for part in ("kanarie", "example.com", "756.0000", "Versichertennummer", "Sitzung", "EMAIL_1"):
        assert part not in dump


def test_broken_detector_is_not_ready(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    def incomplete(self: HeuristicDetector, text: str, context: ClassificationContext) -> object:
        return DetectionResult.incomplete("INTERNAL")

    monkeypatch.setattr(HeuristicDetector, "classify", incomplete)
    assert _ready(settings) == (503, {"status": "unavailable"})


def test_pipeline_that_blocks_everything_is_not_ready(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The D1 incident before the rule scanner was merged: every request blocked, ready ok."""

    def blocks(*args: object) -> InspectionResult:
        return InspectionResult(
            decision=Action.BLOCK,
            category_counts={},
            detection_complete=False,
            block_reason=BlockReason.INTERNAL_ERROR,
        )

    monkeypatch.setattr(pipeline, "inspect", blocks)
    assert _ready(settings) == (503, {"status": "unavailable"})


def test_fail_open_egress_recheck_is_not_ready(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A recheck that lets every payload pass: requests would still look fine, ready must not."""

    def passes(*args: object) -> Action:
        return Action.ALLOW

    monkeypatch.setattr(pipeline, "recheck_egress", passes)
    assert _ready(settings) == (503, {"status": "unavailable"})


def test_without_canary_ready_fails_closed(settings: Settings) -> None:
    services = build_services(settings)
    services.privacy_ready = None
    with TestClient(create_app(settings, services=services)) as client:
        assert client.get("/health/ready").status_code == 503
