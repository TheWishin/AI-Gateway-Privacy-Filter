"""Fixtures of the D1-03 tests. Only synthetic values."""

from __future__ import annotations

from typing import Any

import pytest

from ._support import load_scenarios


@pytest.fixture(scope="session")
def demo_scenarios() -> list[dict[str, Any]]:
    """The demo scenarios of ``tests/fixtures/demo/scenarios.json``."""
    return load_scenarios()
