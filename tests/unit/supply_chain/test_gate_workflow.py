"""The gate jobs of .github/workflows/ci.yml (SEC-01) run the checks with pinned arguments.

The self-tests use the defaults of the scripts, so a weaker argument in the workflow (a
higher npm threshold, an SBOM left out of the licence check or moved to the dev scope, a
narrower ruff selection) would leave them green. This test pins every command of the four
gate jobs; a change to one is a change to this test and a sensitive change (engineering
handbook 9.3, 10.1 no. 5). The test runs in the python job, which must be a required check
too (docs/infrastructure/lieferketten-gate.md, section 10).
"""

from __future__ import annotations

import re
import shlex
import tomllib
from typing import Any

import yaml  # type: ignore[import-untyped]

from tests.unit.supply_chain.support import REPO_ROOT, load_script

scan = load_script("secret_scan")

WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
GITLEAKS = "$RUNNER_TEMP/gitleaks/gitleaks"
TOOLS = "$RUNNER_TEMP/supply-chain-tools"
SBOM = "$RUNNER_TEMP/sbom"
IGNORES = ".github/supply-chain/vulnerability-ignores.toml"
Command = tuple[str | None, list[str]]
INSTALL_TOOLS: Command = (
    None,
    [f"UV_PROJECT_ENVIRONMENT={TOOLS}", "uv", "sync", "--locked", "--only-group", "supply-chain"],
)

SECRET_SCAN = ["python3", "scripts/secret_scan.py", "--gitleaks", GITLEAKS]
SECRET_SCAN_COMMANDS: list[Command] = [
    (None, [*SECRET_SCAN, "scan", "--target", "history"]),
    (None, [*SECRET_SCAN, "scan", "--target", "worktree"]),
    (None, [*SECRET_SCAN, "selftest"]),
]

# Check names (branch protection) and the single-line commands of each gate job, in order,
# as (working directory, arguments).
GATE_JOBS: dict[str, tuple[str, list[Command]]] = {
    "secret-scan": ("secret scan (gitleaks)", SECRET_SCAN_COMMANDS),
    "dependency-audit": (
        "dependency audit (pip-audit, npm audit)",
        [
            INSTALL_TOOLS,
            (
                None,
                [
                    "python3",
                    "scripts/check_vulnerabilities.py",
                    "python",
                    "--pip-audit",
                    f"{TOOLS}/bin/pip-audit",
                    "--ignores",
                    IGNORES,
                ],
            ),
            (
                None,
                [
                    "python3",
                    "scripts/check_vulnerabilities.py",
                    "npm",
                    "--project",
                    "apps/web",
                    "--min-severity",
                    "high",
                    "--ignores",
                    IGNORES,
                ],
            ),
            (
                None,
                [
                    "python3",
                    "scripts/supply_chain_selftest.py",
                    "vulnerabilities",
                    "--pip-audit",
                    f"{TOOLS}/bin/pip-audit",
                ],
            ),
        ],
    ),
    "sbom-licenses": (
        "SBOM and licence check",
        [
            INSTALL_TOOLS,
            (None, ["python3", "scripts/generate_sboms.py", "--tools", TOOLS, "--output", SBOM]),
            (
                None,
                [
                    "python3",
                    "scripts/check_licenses.py",
                    "--policy",
                    ".github/supply-chain/license-policy.toml",
                    "--runtime-sbom",
                    f"{SBOM}/python-runtime.cdx.json",
                    "--runtime-sbom",
                    f"{SBOM}/web.cdx.json",
                    "--dev-sbom",
                    f"{SBOM}/python-dev.cdx.json",
                    "--dev-sbom",
                    f"{SBOM}/python-ci-tools.cdx.json",
                ],
            ),
            (None, ["python3", "scripts/supply_chain_selftest.py", "licenses"]),
        ],
    ),
    "sast": (
        "SAST (ruff security rules, web rules)",
        [
            (None, ["uv", "run", "--locked", "--only-dev", "ruff", "check", "--select"]),
            (None, ["python3", "scripts/check_sast_suppressions.py"]),
            ("apps/web", ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]),
            ("apps/web", ["npm", "run", "sast"]),
            (
                None,
                [
                    "uv",
                    "run",
                    "--locked",
                    "--only-dev",
                    "python3",
                    "scripts/supply_chain_selftest.py",
                    "sast",
                ],
            ),
        ],
    ),
}
# The ruff selection of the SAST job (completed below from the self-test's constant).
GATE_JOBS["sast"][1][0][1].extend([load_script("supply_chain_selftest").RUFF_SELECT, "."])


def workflow() -> dict[str, Any]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def job(name: str) -> dict[str, Any]:
    jobs = workflow()["jobs"]
    assert name in jobs, name
    value = jobs[name]
    assert isinstance(value, dict)
    return value


def commands(steps: list[dict[str, Any]]) -> list[Command]:
    return [
        (step.get("working-directory"), shlex.split(step["run"]))
        for step in steps
        if "run" in step and "\n" not in step["run"].strip()
    ]


def test_gate_jobs_run_the_pinned_commands() -> None:
    for name, (check, expected) in GATE_JOBS.items():
        gate = job(name)
        assert gate["name"] == check
        assert commands(gate["steps"]) == expected, name


def test_gate_jobs_cannot_pass_by_skipping_or_ignoring_a_failure() -> None:
    for name in GATE_JOBS:
        gate = job(name)
        assert "if" not in gate, name
        assert "continue-on-error" not in gate, name
        for step in gate["steps"]:
            assert "continue-on-error" not in step, (name, step.get("name"))
            # A later check still runs after an earlier one failed, never after a cancel.
            condition = step.get("if")
            assert condition is None or condition.startswith("${{ !cancelled()"), condition


def test_node_is_pinned_without_cache_in_the_gate_jobs() -> None:
    for name in ("dependency-audit", "sbom-licenses", "sast"):
        (setup,) = [
            step
            for step in job(name)["steps"]
            if str(step.get("uses", "")).startswith("actions/setup-node@")
        ]
        assert setup["with"] == {"node-version": "22.23.5", "package-manager-cache": False}
    assert not any("setup-node" in str(step.get("uses")) for step in job("secret-scan")["steps"])


def test_secret_scan_runs_the_release_of_the_vendored_rules_with_full_history() -> None:
    gate = job("secret-scan")
    text = scan.DEFAULT_RULES.read_text(encoding="utf-8")
    assert gate["env"]["GITLEAKS_VERSION"] == scan.vendored_version(text)
    assert re.fullmatch(r"[0-9a-f]{64}", gate["env"]["GITLEAKS_SHA256"])
    checkout = gate["steps"][0]
    assert str(checkout["uses"]).startswith("actions/checkout@")
    assert checkout["with"]["fetch-depth"] == 0
    (install,) = [step for step in gate["steps"] if "\n" in str(step.get("run", "")).strip()]
    assert "sha256sum --check --strict" in install["run"]


def test_web_sast_script_and_python_tests_are_wired() -> None:
    package = (REPO_ROOT / "apps" / "web" / "package.json").read_text(encoding="utf-8")
    assert '"sast": "node sast/check.mjs"' in package
    # The python job runs the unit tests of the gate scripts (tests/unit/supply_chain).
    python = job("python")
    assert python["name"] == "python (ruff, mypy, import-linter, pytest)"
    assert (None, ["uv", "run", "--locked", "pytest"]) in commands(python["steps"])
    pytest_config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "tests" in pytest_config["tool"]["pytest"]["ini_options"]["testpaths"]
