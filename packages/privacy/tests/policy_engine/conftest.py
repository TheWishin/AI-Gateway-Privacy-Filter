"""Fixtures for the policy engine tests (D1-04). Only synthetic values."""

from __future__ import annotations

import pytest
from gw_privacy.policy import default_policy_document, parse_policy
from gw_privacy.types import PolicySnapshot


@pytest.fixture
def document() -> dict[str, object]:
    """Fresh default policy definition (``schema_version`` 2) that a test may change."""
    return default_policy_document()


@pytest.fixture
def default_snapshot() -> PolicySnapshot:
    """Snapshot of the default policy, as the store creates it as version 1."""
    return parse_policy(default_policy_document(), policy_id="policy-default", version=1)
