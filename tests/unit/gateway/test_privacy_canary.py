"""Readiness canary (``/health/ready`` probe ``privacy_check``): fixed synthetic texts through
the request check; ready only if it detects, replaces and allows as expected."""

from __future__ import annotations

import logging
from collections.abc import Callable

import pytest
from gateway.adapters.detection import build_privacy_canary
from gateway.application import readiness
from gateway.application.readiness import (
    RULES_ONLY,
    CachedProbe,
    build_privacy_probe,
    canary_texts,
    privacy_canary,
)
from gw_inference.ollama import OllamaClassifier, OllamaSettings
from gw_privacy import pipeline
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.types import (
    Action,
    BlockReason,
    Certainty,
    ClassificationContext,
    DataClass,
    DetectionResult,
    DetectionStatus,
    EntityType,
    Finding,
    InspectionResult,
    Source,
)

MAIL_PARTS = ("kanarie", "example.com")
AHV_DIGITS = "756" + "0000" + "4711" + "09"


def _ean13_valid(digits: str) -> bool:
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(digits[:12]))
    return (10 - total % 10) % 10 == int(digits[12])


class _Detector:
    def __init__(self, classify: Callable[[str], DetectionResult]) -> None:
        self._classify = classify
        self.calls = 0

    @property
    def label(self) -> str:
        return "heuristic"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        self.calls += 1
        return self._classify(text)


def _over_detecting(text: str) -> DetectionResult:
    """Flags the first word of every text as a person: the clean sentence is no longer clean."""
    end = text.index(" ")
    finding = Finding(
        entity=EntityType.PERSON,
        start=0,
        end=end,
        source=Source.HEURISTIC,
        certainty=Certainty.HEURISTIC,
    )
    return DetectionResult(status=DetectionStatus.COMPLETE, findings=(finding,))


def test_canary_values_are_synthetic() -> None:
    mail_text, value_text, clean_text = canary_texts()
    mail = "@".join(MAIL_PARTS)
    assert mail in mail_text and mail in value_text
    ahv = ".".join((AHV_DIGITS[:3], AHV_DIGITS[3:7], AHV_DIGITS[7:11], AHV_DIGITS[11:]))
    assert ahv in value_text
    assert _ean13_valid(AHV_DIGITS)
    assert "@" not in clean_text and not any(ch.isdigit() for ch in clean_text)


@pytest.mark.parametrize("detector", [HeuristicDetector(), RULES_ONLY], ids=["heuristic", "rules"])
def test_working_check_is_ready(detector: object) -> None:
    assert privacy_canary(detector) is True  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "classify",
    [
        lambda text: DetectionResult.incomplete("TIMEOUT"),
        lambda text: (_ for _ in ()).throw(RuntimeError("defect")),
        _over_detecting,
    ],
    ids=["incomplete", "raises", "over-detects"],
)
def test_broken_detector_is_not_ready(classify: Callable[[str], DetectionResult]) -> None:
    assert privacy_canary(_Detector(classify)) is False


def _blocks_everything(*args: object) -> InspectionResult:
    return InspectionResult(
        decision=Action.BLOCK,
        category_counts={},
        detection_complete=False,
        block_reason=BlockReason.INTERNAL_ERROR,
    )


def _passes_everything(texts: tuple[str, ...], *args: object) -> InspectionResult:
    return InspectionResult(
        decision=Action.ALLOW, category_counts={}, transformed_texts=tuple(texts)
    )


def _detects_without_replacing(texts: tuple[str, ...], *args: object) -> InspectionResult:
    return InspectionResult(
        decision=Action.PSEUDONYMIZE,
        category_counts={DataClass.CONTACT: 1},
        transformed_texts=tuple(texts),
    )


@pytest.mark.parametrize(
    "inspect",
    [_blocks_everything, _passes_everything, _detects_without_replacing],
    ids=["blocks-everything", "passes-everything", "no-replacement"],
)
def test_broken_pipeline_is_not_ready(
    inspect: Callable[..., InspectionResult], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pipeline, "inspect", inspect)
    assert privacy_canary(HeuristicDetector()) is False


def _recheck_passes_everything(*args: object) -> Action:
    return Action.ALLOW


def _recheck_blocks_everything(*args: object) -> Action:
    return Action.BLOCK


def _recheck_raises(*args: object) -> Action:
    raise RuntimeError("recheck defect")


@pytest.mark.parametrize("detector", [HeuristicDetector(), RULES_ONLY], ids=["heuristic", "rules"])
@pytest.mark.parametrize(
    "recheck",
    [_recheck_passes_everything, _recheck_blocks_everything, _recheck_raises],
    ids=["fail-open", "blocks-everything", "raises"],
)
def test_broken_egress_recheck_is_not_ready(
    recheck: Callable[..., Action], detector: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The recheck of ``pipeline.inspect`` is the facade's ``recheck_egress``. One that fails or
    blocks a clean payload already fails step 1; one that lets everything pass (fail open) is
    caught only by step 4, the recheck of the e-mail text before the transformation."""
    monkeypatch.setattr(pipeline, "recheck_egress", recheck)
    assert privacy_canary(detector) is False  # type: ignore[arg-type]


def test_rules_only_finds_nothing_by_itself() -> None:
    result = RULES_ONLY.classify("irrelevant", ClassificationContext())
    assert result.complete and result.findings == () and result.flags == frozenset()


def test_heuristic_canary_uses_the_configured_detector() -> None:
    spy = _Detector(lambda text: DetectionResult(status=DetectionStatus.COMPLETE))
    probe = build_privacy_canary(spy)  # type: ignore[arg-type]
    assert isinstance(probe, CachedProbe)
    assert probe() is True
    # The figure the ollama decision rests on (``build_privacy_canary``, runbook demo-d1-start):
    # check and recheck of two texts (4), check of the blocked text (1), check and recheck of
    # the clean sentence (2), recheck of the unreplaced e-mail text (1).
    assert spy.calls == 8


def test_ollama_canary_never_calls_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Documented choice: with ollama the canary runs the rule scanner only (the model would
    need up to eight calls per run); the runtime is covered by the classifier probe."""

    def no_model_call(self: OllamaClassifier, text: str, context: object) -> DetectionResult:
        raise AssertionError("the canary must not call the model")

    monkeypatch.setattr(OllamaClassifier, "classify", no_model_call)
    detector = OllamaClassifier(
        OllamaSettings(
            base_url="http://127.0.0.1:11434",
            model="classifier-test:1",
            expected_digest="ab" * 32,
            timeout_s=1.0,
            allowed_networks=(),
        )
    )
    probe = build_privacy_canary(detector)
    assert probe is not None
    assert probe() is True


def test_no_detector_no_canary() -> None:
    assert build_privacy_canary(None) is None


def test_canary_is_cached_and_logs_event_names_only(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    runs: list[int] = []
    real = readiness.privacy_canary

    def counted(detector: object) -> bool:
        runs.append(1)
        return real(detector)  # type: ignore[arg-type]

    monkeypatch.setattr(readiness, "privacy_canary", counted)
    caplog.set_level(logging.DEBUG)
    probe = build_privacy_probe(HeuristicDetector(), ttl_s=10.0)
    assert probe() is True
    assert probe() is True
    assert len(runs) == 1
    assert [r.getMessage() for r in caplog.records] == ["component_ready"]
    dump = " ".join(repr(r.__dict__) for r in caplog.records)
    for part in (*MAIL_PARTS, "756.0000", "Versichertennummer", "Sitzung", "EMAIL_1"):
        assert part not in dump
