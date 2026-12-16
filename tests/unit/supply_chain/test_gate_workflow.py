"""The gate jobs of .github/workflows/ci.yml (SEC-01) run the checks with pinned arguments.

The self-tests use the defaults of the scripts, so a weaker argument in the workflow (a
higher npm threshold, an SBOM left out of the licence check or moved to the dev scope, a
narrower ruff selection) would leave them green. This test pins every command of the four
gate jobs and the keys that decide whether and how a command runs: step conditions and
the step ids they name, the actions and their inputs, and no shell, environment, job
condition or job dependency of its own. A change to one is a change to this test and a
sensitive change (engineering handbook 9.3, 10.1 no. 5). The test runs in the python job,
which must be a required check too (docs/infrastructure/lieferketten-gate.md, section 10):
the same rules apply to it, its test step has no condition, and the pytest configuration
cannot leave tests out.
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
# The only script of several lines in the gate jobs: it installs gitleaks. Pinned as a
# whole, because a line such as 'echo ... >> "$GITHUB_PATH"' could replace the commands of
# the later steps.
INSTALL_GITLEAKS = """\
dir="$RUNNER_TEMP/gitleaks"
mkdir -p "$dir"
curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 \\
  --output "$dir/gitleaks.tar.gz" \\
  "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
echo "${GITLEAKS_SHA256}  $dir/gitleaks.tar.gz" | sha256sum --check --strict
tar -xzf "$dir/gitleaks.tar.gz" -C "$dir" gitleaks
"$dir/gitleaks" version
"""

# The keys a gate job may have. Not among them: if (skips the job), needs (a skipped or
# failed dependency skips the job, and a skipped required check counts as passed),
# continue-on-error, defaults (a shell for every step), container and services (another
# environment for the commands), strategy, uses (a reusable workflow instead of the steps).
JOB_KEYS = {"name", "runs-on", "timeout-minutes", "env", "steps"}
# The only job environment: the pinned gitleaks release.
JOB_ENV = {"secret-scan": {"GITLEAKS_VERSION", "GITLEAKS_SHA256"}}
# The keys a gate step may have. Not among them: shell (a template such as 'true {0}' would
# run instead of the command), env (BASH_ENV or PATH could replace the command too),
# continue-on-error.
STEP_KEYS = {"name", "id", "uses", "with", "run", "if", "working-directory"}
# The condition of each gate step, in order (None: the step always runs). A later check
# still runs after an earlier one failed, never after a cancel. The whole condition is
# pinned: behind the prefix '${{ !cancelled()' a condition could still skip the step.
NOT_CANCELLED = "${{ !cancelled() }}"
GITLEAKS_INSTALLED = "${{ !cancelled() && steps.gitleaks.outcome == 'success' }}"
TOOLS_INSTALLED = "${{ !cancelled() && steps.tools.outcome == 'success' }}"
SBOMS_WRITTEN = "${{ !cancelled() && steps.sbom.outcome == 'success' }}"
STEP_CONDITIONS: dict[str, list[str | None]] = {
    "secret-scan": [None, None, GITLEAKS_INSTALLED, GITLEAKS_INSTALLED, GITLEAKS_INSTALLED],
    "dependency-audit": [None, None, None, None, TOOLS_INSTALLED, NOT_CANCELLED, TOOLS_INSTALLED],
    "sbom-licenses": [None, None, None, None, None, SBOMS_WRITTEN, SBOMS_WRITTEN, NOT_CANCELLED],
    "sast": [None, None, None, None, NOT_CANCELLED, NOT_CANCELLED, NOT_CANCELLED, NOT_CANCELLED],
}
# The id of each gate step, in order (None: no id). A condition such as
# "steps.tools.outcome == 'success'" reads an empty value when no step has that id: the
# condition is false, the checks behind it are skipped and the job stays green.
STEP_IDS: dict[str, list[str | None]] = {
    "secret-scan": [None, "gitleaks", None, None, None],
    "dependency-audit": [None, None, None, "tools", None, None, None],
    "sbom-licenses": [None, None, None, None, "sbom", None, None, None],
    "sast": [None, None, None, None, None, None, None, None],
}
_STEP_REFERENCE = re.compile(r"\bsteps\.([A-Za-z0-9_-]+)\.")
# The actions of the gate jobs (pinned by commit SHA) and their inputs: the checkout of the
# commit under test (no ref, repository, path or sparse checkout), uv and Node.js in the
# pinned versions without cache. Another action, or another source for uv, could replace
# the tools that the later steps run.
ACTION_INPUTS: dict[str, dict[str, object]] = {
    "actions/checkout": {"persist-credentials": False},
    "astral-sh/setup-uv": {"version": "0.11.32", "enable-cache": False},
    "actions/setup-node": {"node-version": "22.23.5", "package-manager-cache": False},
    "actions/upload-artifact": {
        "name": "sbom",
        "path": "${{ runner.temp }}/sbom/",
        "if-no-files-found": "error",
        "retention-days": 90,
    },
}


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
        scripts = [step["run"] for step in gate["steps"] if "\n" in step.get("run", "").strip()]
        assert scripts == ([INSTALL_GITLEAKS] if name == "secret-scan" else []), name


def test_gate_jobs_cannot_pass_by_skipping_or_ignoring_a_failure() -> None:
    for name in GATE_JOBS:
        gate = job(name)
        assert set(gate) <= JOB_KEYS, (name, sorted(set(gate) - JOB_KEYS))
        assert gate["runs-on"] == "ubuntu-24.04", name
        assert set(gate.get("env", {})) == JOB_ENV.get(name, set()), name
        for step in gate["steps"]:
            assert set(step) <= STEP_KEYS, (name, step.get("name"), sorted(set(step) - STEP_KEYS))
        assert [step.get("if") for step in gate["steps"]] == STEP_CONDITIONS[name], name
        assert [step.get("id") for step in gate["steps"]] == STEP_IDS[name], name
        # Every step that a condition names is exactly one earlier step of the same job.
        for index, step in enumerate(gate["steps"]):
            earlier = [other.get("id") for other in gate["steps"][:index]]
            for referenced in _STEP_REFERENCE.findall(str(step.get("if", ""))):
                assert earlier.count(referenced) == 1, (name, step.get("name"), referenced)


def test_workflow_sets_no_shell_or_environment_for_all_jobs() -> None:
    # defaults (run.shell) or env at the top level would apply to the gate jobs as well.
    # PyYAML reads the key "on" as True.
    assert set(workflow()) == {"name", True, "permissions", "concurrency", "jobs"}


def test_gate_jobs_use_pinned_actions_with_pinned_inputs() -> None:
    for name in GATE_JOBS:
        for step in job(name)["steps"]:
            if "uses" not in step:
                continue
            action, _, revision = str(step["uses"]).partition("@")
            assert action in ACTION_INPUTS, (name, step["uses"])
            assert re.fullmatch(r"[0-9a-f]{40}", revision), (name, step["uses"])
            expected = ACTION_INPUTS[action]
            if (name, action) == ("secret-scan", "actions/checkout"):
                expected = {**expected, "fetch-depth": 0}
            assert step.get("with") == expected, (name, action)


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
    assert install["id"] == "gitleaks"
    assert "sha256sum --check --strict" in install["run"]


def test_python_job_runs_the_tests_without_condition_or_ignored_failure() -> None:
    # The python job runs this test and the other pins of the gate (tests/unit/supply_chain);
    # the rules of the gate jobs apply to it, and none of its steps has a condition.
    python = job("python")
    assert set(python) <= JOB_KEYS - {"env"}, sorted(set(python) - JOB_KEYS)
    assert python["runs-on"] == "ubuntu-24.04"
    for step in python["steps"]:
        assert set(step) <= STEP_KEYS - {"if"}, (step.get("name"), sorted(step))
    (tests,) = [step for step in python["steps"] if step.get("name") == "Tests"]
    assert tests == {"name": "Tests", "run": "uv run --locked pytest"}


def test_pytest_configuration_cannot_deselect_the_gate_tests() -> None:
    # A run without arguments collects testpaths; addopts (--deselect, -k, --ignore) or a
    # key such as norecursedirs or python_files could leave tests/unit/supply_chain out.
    # pytest 9.2 reads pytest.toml, .pytest.toml, pytest.ini and .pytest.ini before
    # pyproject.toml, and also a [tool.pytest] table of its own there.
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    tool = pyproject["tool"]["pytest"]
    assert set(tool) == {"ini_options"}
    options = tool["ini_options"]
    assert set(options) == {"testpaths", "addopts", "markers"}
    assert options["testpaths"] == ["packages/privacy/tests", "tests"]
    assert options["addopts"] == "-q --strict-markers -p no:cacheprovider"
    for name in ("pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini"):
        assert not (REPO_ROOT / name).exists(), name


def test_web_sast_script_and_python_tests_are_wired() -> None:
    package = (REPO_ROOT / "apps" / "web" / "package.json").read_text(encoding="utf-8")
    assert '"sast": "node sast/check.mjs"' in package
    # The python job runs the unit tests of the gate scripts (tests/unit/supply_chain).
    python = job("python")
    assert python["name"] == "python (ruff, mypy, import-linter, pytest)"
    assert (None, ["uv", "run", "--locked", "pytest"]) in commands(python["steps"])
    pytest_config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "tests" in pytest_config["tool"]["pytest"]["ini_options"]["testpaths"]
