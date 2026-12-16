"""Fixtures for the D1-06 detector tests. Only synthetic values."""

from __future__ import annotations

import pytest
from gw_privacy.types import ClassificationContext


@pytest.fixture
def context() -> ClassificationContext:
    return ClassificationContext()
