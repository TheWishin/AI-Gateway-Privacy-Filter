"""Fixtures of ``canary_leak_d1``: one run per module (register, baseline, traffic, control,
collect, scan, evaluate); the tests assert its results per case. The JSON report goes to
pytest's temporary directory, never into the repository."""

from __future__ import annotations

import pytest

from tests.security.canary_leak_d1.run import RunResult, run_suite


@pytest.fixture(scope="module")
def canary_run(tmp_path_factory: pytest.TempPathFactory) -> RunResult:
    workdir = tmp_path_factory.mktemp("canary_leak_d1_run")
    report_dir = tmp_path_factory.mktemp("canary_leak_d1_report")
    return run_suite(workdir, report_dir / "report.json")
