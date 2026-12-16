"""Run every gold set validator (tests/fixtures/goldset/<lang>/validate.py)."""

import subprocess
import sys
from pathlib import Path

import pytest

GOLDSET_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "goldset"
VALIDATORS = sorted(GOLDSET_DIR.glob("*/validate.py"))


@pytest.mark.parametrize("validator", VALIDATORS, ids=lambda path: path.parent.name)
def test_goldset_validates(validator: Path) -> None:
    result = subprocess.run(  # noqa: S603 - fixed interpreter and repo-owned validator path
        [sys.executable, str(validator)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert " 0 error(s)" in result.stdout
