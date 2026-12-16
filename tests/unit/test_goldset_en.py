"""Run the synthetic English gold set validator as part of the regular test run."""

import subprocess
import sys
from pathlib import Path

VALIDATOR = Path(__file__).resolve().parents[1] / "fixtures" / "goldset" / "en" / "validate.py"


def test_goldset_en_validates() -> None:
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(VALIDATOR)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert " 0 error(s)" in result.stdout
