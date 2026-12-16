"""Tests of the detector factory (D1-06): explicit choice, no silent fallback."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from gateway.adapters.detection import build_detector
from gateway.bootstrap import create_app
from gateway.platform.config import ConfigError, Settings, load_settings
from gw_inference.ollama import OllamaClassifier
from gw_privacy.heuristics import HeuristicDetector

from tests.conftest import TEST_ENV

MODEL = "classifier-test:1"
DIGEST = "ab" * 32


def _settings(tmp_path: Path, **env: str) -> Settings:
    values = dict(TEST_ENV, GATEWAY_DATABASE_PATH=str(tmp_path / "gateway.sqlite3"))
    values.update(env)
    return load_settings(values)


def _ollama_settings(tmp_path: Path, **env: str) -> Settings:
    base = {
        "GATEWAY_CLASSIFIER": "ollama",
        "GATEWAY_OLLAMA_MODEL": MODEL,
        "GATEWAY_OLLAMA_DIGEST": DIGEST,
    }
    return _settings(tmp_path, **(base | env))


def test_heuristic_is_the_default(settings: Settings) -> None:
    detector = build_detector(settings)
    assert isinstance(detector, HeuristicDetector)
    assert detector.label == "heuristic"


def test_ollama_builds_the_pinned_adapter(tmp_path: Path) -> None:
    settings = _ollama_settings(tmp_path, GATEWAY_OLLAMA_URL="http://ollama:11434")
    detector = build_detector(settings)
    assert isinstance(detector, OllamaClassifier)
    assert detector.label == f"ollama:{MODEL}"


def test_ollama_gate_size_comes_from_the_configuration(tmp_path: Path) -> None:
    settings = _ollama_settings(tmp_path, GATEWAY_OLLAMA_MAX_PARALLEL="3")
    detector = build_detector(settings)
    assert isinstance(detector, OllamaClassifier)
    assert detector._settings.max_parallel == 3


def test_ollama_without_digest_is_a_config_error(tmp_path: Path) -> None:
    # The configuration already refuses it ...
    with pytest.raises(ConfigError, match="GATEWAY_OLLAMA_DIGEST"):
        _ollama_settings(tmp_path, GATEWAY_OLLAMA_DIGEST="")
    # ... and the factory refuses it again if a caller bypasses load_settings.
    settings = dataclasses.replace(_ollama_settings(tmp_path), ollama_digest=None)
    with pytest.raises(ConfigError, match="GATEWAY_OLLAMA_DIGEST"):
        build_detector(settings)


@pytest.mark.parametrize(
    "url", ["http://1.2.3.4:11434", "https://ollama.example.com", "http://169.254.169.254"]
)
def test_ollama_with_external_url_is_a_config_error(tmp_path: Path, url: str) -> None:
    with pytest.raises(ConfigError, match="GATEWAY_OLLAMA_URL") as excinfo:
        _ollama_settings(tmp_path, GATEWAY_OLLAMA_URL=url)
    assert url not in str(excinfo.value)
    settings = dataclasses.replace(_ollama_settings(tmp_path), ollama_url=url)
    with pytest.raises(ConfigError, match="GATEWAY_OLLAMA_URL") as excinfo:
        build_detector(settings)
    assert url not in str(excinfo.value)


def test_startup_does_not_fall_back_to_the_heuristic(tmp_path: Path) -> None:
    settings = dataclasses.replace(_ollama_settings(tmp_path), ollama_digest=None)
    with pytest.raises(ConfigError):
        create_app(settings)


def test_app_starts_with_the_heuristic(settings: Settings) -> None:
    app = create_app(settings)
    assert isinstance(app.state.services.detector, HeuristicDetector)
