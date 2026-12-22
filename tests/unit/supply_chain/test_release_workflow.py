"""The release workflow (.github/workflows/release.yml) builds and starts the beta package.

The workflow builds the package once (web console, SBOMs, archives and SHA256SUMS), uploads
it as one artifact and starts it on Linux, macOS (Apple Silicon and Intel) and Windows. It
follows the rules of every workflow (docs/infrastructure/lieferketten-gate.md, section 10):
a token that may only read the contents, no job permissions, no matrix, job names without
expressions and different from the eight required checks. It is not a required check and
publishes nothing: the release owner creates the tag and the pre-release by hand from the
tested commit and its artifact (docs/runbooks/beta-release.md). The tag then names what this
workflow tested, so this test pins what decides that: the triggers, the actions and their
inputs (no persisted credentials, no cache), the commands of the build job, the one artifact
that the smoke jobs download, and that no job uploads anything else (the first start of the
gateway writes the admin password into the server log of the smoke test). A change to one is
a change to this test and a sensitive change (engineering handbook 9.3).
"""

from __future__ import annotations

import re
from typing import Any

import yaml  # type: ignore[import-untyped]

from tests.unit.supply_chain.support import REPO_ROOT
from tests.unit.supply_chain.test_gate_workflow import (
    ACTION_REVISIONS,
    GATE_JOBS,
    INSTALL_TOOLS,
    REQUIRED_CHECKS,
    SBOM,
    TOKEN_PERMISSIONS,
    TOOLS,
    Command,
    all_workflows,
    check_names,
    commands,
    permission_problems,
)

RELEASE = REPO_ROOT / ".github" / "workflows" / "release.yml"
ARTIFACT = "gateway-ai-beta-package"
# The package directory: in run steps through the environment of the runner, in the inputs
# of the artifact actions through an expression (never an expression in a run step).
PACKAGE = "$RUNNER_TEMP/release"
PACKAGE_INPUT = "${{ runner.temp }}/release"

PULL_REQUEST_PATHS = [
    "apps/**",
    "packages/**",
    "tools/**",
    "packaging/**",
    "scripts/build_release.py",
    "scripts/beta_smoke.py",
    "scripts/generate_sboms.py",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "docs/beta/**",
    ".github/workflows/release.yml",
]
# Triggers that run with a write token or on code and artifacts of another run.
FORBIDDEN_TRIGGERS = {"pull_request_target", "workflow_run"}

# The actions of the workflow: the commit of the pin and the tag in the comment after it.
ACTIONS: dict[str, tuple[str, str]] = {
    "actions/checkout": ("3d3c42e5aac5ba805825da76410c181273ba90b1", "v7.0.1"),
    "astral-sh/setup-uv": ("11f9893b081a58869d3b5fccaea48c9e9e46f990", "v8.3.2"),
    "actions/setup-node": ("949feb2413d6458794dcd2491c4babbbce0c15c1", "v7.1.0"),
    "actions/upload-artifact": ("cf430e030ddbb5b0abf93d22962f4752f3646cd9", "v7.0.2"),
    "actions/download-artifact": ("9000827ccba6bdab643e8b6fd33ac0654aef8333", "v8.0.2"),
}
# The inputs of each action: the checkout of the commit under test (no ref, repository or
# path) without persisted credentials, uv and Node.js in the pinned versions without cache,
# and the one artifact of the package.
ACTION_INPUTS: dict[str, dict[str, object]] = {
    "actions/checkout": {"persist-credentials": False},
    "astral-sh/setup-uv": {"version": "0.11.32", "enable-cache": False},
    "actions/setup-node": {"node-version": "22.23.5", "package-manager-cache": False},
    "actions/upload-artifact": {
        "name": ARTIFACT,
        "path": f"{PACKAGE_INPUT}/",
        "if-no-files-found": "error",
        "retention-days": 30,
    },
    "actions/download-artifact": {"name": ARTIFACT, "path": PACKAGE_INPUT},
}
_USES_LINE = re.compile(r"^\s*(?:-\s+)?uses\s*:\s*(?P<ref>[^\s#]+)(?P<rest>.*)$")
_PIN = re.compile(r"(?P<action>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)@(?P<sha>[0-9a-f]{40})")
_VERSION_COMMENT = re.compile(r"\s+# (?P<version>v[0-9]+(?:\.[0-9]+)*)\s*")
_SCRIPT = re.compile(r"scripts/[A-Za-z0-9_]+\.py")

BUILD = "build"
# The smoke jobs: check name, runner label and the archive format that the job starts.
SMOKE_JOBS: dict[str, tuple[str, str, str]] = {
    "smoke-linux": ("release smoke (linux)", "ubuntu-24.04", "tar.gz"),
    "smoke-macos": ("release smoke (macos)", "macos-15", "zip"),
    "smoke-macos-intel": ("release smoke (macos intel)", "macos-15-intel", "zip"),
    "smoke-windows": ("release smoke (windows)", "windows-2025", "zip"),
}
JOB_NAMES = {BUILD: "release package (build)"} | {
    key: name for key, (name, _, _) in SMOKE_JOBS.items()
}
# The keys a job may have. Not among them: permissions; if and continue-on-error (a skipped
# or failed smoke job could leave the run green); strategy (a matrix adds its values to the
# name); env, defaults, container and services (another environment or shell for the
# commands); uses (a reusable workflow instead of the steps).
JOB_KEYS = {"name", "runs-on", "timeout-minutes", "needs", "steps"}
# The keys a step may have. Not among them: if, continue-on-error, env (BASH_ENV or PATH
# could run other code first).
STEP_KEYS = {"name", "uses", "with", "run", "shell", "working-directory"}
# The smoke script waits up to ten minutes for each of its two starts by default.
MAX_TIMEOUT_MINUTES = 60

# The SBOM tools and SBOMs exactly as in the gate job "SBOM and licence check".
SBOM_COMMANDS: list[Command] = [
    INSTALL_TOOLS,
    (None, ["python3", "scripts/generate_sboms.py", "--tools", TOOLS, "--output", SBOM]),
]
# The single-line commands of the build job, in order, as (working directory, arguments).
BUILD_COMMANDS: list[Command] = [
    ("apps/web", ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]),
    ("apps/web", ["npm", "run", "build"]),
    *SBOM_COMMANDS,
    (None, ["mkdir", "-p", PACKAGE]),
    (
        None,
        [
            "python3",
            "scripts/build_release.py",
            "--web-dist",
            "apps/web/dist",
            "--sbom-dir",
            SBOM,
            "--out",
            PACKAGE,
        ],
    ),
]
# The only script of several lines: it verifies the package before the upload. Pinned as a
# whole, because one more line could change the package after the check.
VERIFY_PACKAGE = """\
cd "$RUNNER_TEMP/release"
sha256sum --check --strict SHA256SUMS
# SHA256SUMS lists every other file of the package, sorted by name, and nothing else.
diff <(find . -mindepth 1 -maxdepth 1 ! -name SHA256SUMS -printf '%P\\n' | LC_ALL=C sort) \\
  <(sed -E 's/^[0-9a-f]{64}  //' SHA256SUMS)
cat SHA256SUMS
"""


def smoke_command(archive_format: str) -> list[str]:
    return [
        "uv",
        "run",
        "--no-project",
        "--python",
        "3.12",
        "python",
        "scripts/beta_smoke.py",
        "--release-dir",
        PACKAGE,
        "--format",
        archive_format,
        "--port",
        "8181",
    ]


def release_text() -> str:
    return RELEASE.read_text(encoding="utf-8")


def release() -> dict[str, Any]:
    data = yaml.safe_load(release_text())
    assert isinstance(data, dict)
    return data


def jobs() -> dict[str, dict[str, Any]]:
    value = release()["jobs"]
    assert isinstance(value, dict)
    return value


def all_steps() -> list[tuple[str, dict[str, Any]]]:
    """Every step of the workflow with the key of its job."""
    return [(key, step) for key, job in jobs().items() for step in job["steps"]]


def action(step: dict[str, Any]) -> str | None:
    """The action of a step without its revision; None for a run step."""
    return str(step["uses"]).partition("@")[0] if "uses" in step else None


def pin_problems(text: str) -> list[str]:
    """The uses lines of a workflow that are not an allowed action, pinned to its commit and
    followed by the comment with its tag."""
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = _USES_LINE.match(line)
        if match is None:
            continue
        pin = _PIN.fullmatch(match["ref"])
        comment = _VERSION_COMMENT.fullmatch(match["rest"])
        if pin is None or comment is None:
            problems.append(f"line {number}: not pinned to a commit with a version comment")
        elif ACTIONS.get(pin["action"]) != (pin["sha"], comment["version"]):
            problems.append(f"line {number}: {pin['action']} is not an allowed pin")
    return problems


def scripts_run() -> set[str]:
    """The repository scripts that the run steps call."""
    return {script for _, step in all_steps() for script in _SCRIPT.findall(step.get("run", ""))}


def test_triggers_are_main_pull_requests_and_manual_runs() -> None:
    data = release()
    # PyYAML reads the key "on" as True (YAML 1.1).
    assert "on" not in data
    triggers = data[True]
    assert set(triggers) == {"push", "pull_request", "workflow_dispatch"}
    assert not FORBIDDEN_TRIGGERS & set(triggers)
    assert triggers["push"] == {"branches": ["main"]}
    assert triggers["pull_request"] == {"paths": PULL_REQUEST_PATHS}
    # No inputs: the version comes from the repository, so there is nothing to inject.
    assert triggers["workflow_dispatch"] is None


def test_pull_requests_that_change_what_the_workflow_runs_start_it() -> None:
    paths = release()[True]["pull_request"]["paths"]
    for script in sorted(scripts_run()):
        assert script in paths, script
    assert ".github/workflows/release.yml" in paths


def test_workflow_sets_only_name_triggers_permissions_and_concurrency() -> None:
    data = release()
    # No defaults and no env for all jobs.
    assert set(data) == {"name", True, "permissions", "concurrency", "jobs"}
    assert data["name"] == "release"
    # A newer run of a pull request replaces the older one; runs on main always finish.
    assert data["concurrency"] == {
        "group": "release-${{ github.ref }}",
        "cancel-in-progress": "${{ github.event_name == 'pull_request' }}",
    }


def test_token_may_only_read_the_contents() -> None:
    data = release()
    assert data["permissions"] == TOKEN_PERMISSIONS == {"contents": "read"}
    for key, job in jobs().items():
        assert "permissions" not in job, key
    assert permission_problems({RELEASE.name: data}) == []


def test_job_names_differ_from_the_required_checks() -> None:
    assert {key: job["name"] for key, job in jobs().items()} == JOB_NAMES
    assert not set(check_names({RELEASE.name: release()})) & set(REQUIRED_CHECKS)
    for key, job in jobs().items():
        assert "${{" not in str(job["name"]), key
    # Across all workflows, each required check is still exactly one job.
    names = check_names(all_workflows())
    assert [names.count(check) for check in REQUIRED_CHECKS] == [1] * len(REQUIRED_CHECKS)


def test_jobs_cannot_skip_or_hide_a_failure() -> None:
    for key, job in jobs().items():
        assert set(job) <= JOB_KEYS, (key, sorted(set(job) - JOB_KEYS))
        timeout = job["timeout-minutes"]
        assert type(timeout) is int, key
        assert 0 < timeout <= MAX_TIMEOUT_MINUTES, key
        for step in job["steps"]:
            assert set(step) <= STEP_KEYS, (key, step.get("name"), sorted(set(step) - STEP_KEYS))
            assert step.get("name"), key
            assert ("uses" in step) != ("run" in step), (key, step.get("name"))


def test_every_action_is_pinned_to_an_allowed_commit_with_its_tag() -> None:
    text = release_text()
    assert pin_problems(text) == []
    # The check read every action of the workflow (none in a flow mapping it cannot see).
    read = [match["ref"] for line in text.splitlines() if (match := _USES_LINE.match(line))]
    assert sorted(read) == sorted(str(step["uses"]) for _, step in all_steps() if "uses" in step)


def test_an_unpinned_or_unknown_action_is_found() -> None:
    checkout = "actions/checkout"
    sha, version = ACTIONS[checkout]
    assert pin_problems(f"      - uses: {checkout}@{sha} # {version}") == []
    for line in (
        f"      - uses: {checkout}@v7",
        f"        uses: {checkout}@{sha}",
        f"        uses: {checkout}@{sha} # v7.0.0",
        f"        uses: {checkout}@{sha[:39]} # {version}",
        f'        uses: "{checkout}@{sha}" # {version}',
        f"        uses: actions/cache@{sha} # {version}",
    ):
        assert pin_problems(line) != [], line


def test_actions_are_the_commits_of_the_gate_jobs() -> None:
    shared = {name: sha for name, (sha, _) in ACTIONS.items() if name in ACTION_REVISIONS}
    assert shared == ACTION_REVISIONS


def test_actions_run_with_pinned_inputs() -> None:
    for key, step in all_steps():
        name = action(step)
        if name is None:
            continue
        assert name in ACTION_INPUTS, (key, step["uses"])
        assert step.get("with") == ACTION_INPUTS[name], (key, name)


def test_every_checkout_keeps_no_credentials() -> None:
    checkouts = [(key, step) for key, step in all_steps() if action(step) == "actions/checkout"]
    assert sorted(key for key, _ in checkouts) == sorted(jobs())
    for key, step in checkouts:
        assert step["with"]["persist-credentials"] is False, key


def test_no_cache_is_switched_on() -> None:
    # A dependency cache could carry a poisoned package into the package (zizmor).
    for key, step in all_steps():
        for option, value in (step.get("with") or {}).items():
            if "cache" in option:
                assert value is False, (key, option)


def test_run_steps_use_bash_and_no_expressions() -> None:
    # An expression in a run step is expanded into the script before the shell reads it
    # (template injection, zizmor); the steps read the environment of the runner instead.
    # bash runs the same commands on Windows.
    for key, step in all_steps():
        if "run" in step:
            assert step["shell"] == "bash", (key, step["name"])
            assert "${{" not in step["run"], (key, step["name"])


def test_workflow_uses_no_credentials() -> None:
    text = release_text()
    for word in ("secrets.", "secrets:", "github.token", "GITHUB_TOKEN"):
        assert word not in text, word


def test_build_job_builds_and_verifies_the_package_of_the_checkout() -> None:
    build = jobs()[BUILD]
    assert build["runs-on"] == "ubuntu-24.04"
    assert "needs" not in build
    assert commands(build["steps"]) == BUILD_COMMANDS
    scripts = [step["run"] for step in build["steps"] if "\n" in step.get("run", "").strip()]
    assert scripts == [VERIFY_PACKAGE]
    # The checkout comes first; the upload is the last step, right after the verification.
    used = [action(step) for step in build["steps"]]
    assert used[:3] == ["actions/checkout", "astral-sh/setup-uv", "actions/setup-node"]
    assert used.count("actions/upload-artifact") == 1
    assert used[-1] == "actions/upload-artifact"
    assert build["steps"][-2]["run"] == VERIFY_PACKAGE


def test_build_job_generates_the_sboms_like_the_gate_job() -> None:
    sbom_licenses = GATE_JOBS["sbom-licenses"][1]
    assert sbom_licenses[: len(SBOM_COMMANDS)] == SBOM_COMMANDS


def test_smoke_jobs_start_the_built_package_on_four_runner_labels() -> None:
    assert set(jobs()) == {BUILD, *SMOKE_JOBS}
    # Each smoke job has its own runner label: macos-15 is Apple Silicon, macos-15-intel x86_64.
    labels = [label for _, label, _ in SMOKE_JOBS.values()]
    assert len(set(labels)) == len(labels) == 4
    for key, (_, label, archive_format) in SMOKE_JOBS.items():
        smoke = jobs()[key]
        assert smoke["runs-on"] == label, key
        assert smoke["needs"] == BUILD, key
        assert [action(step) for step in smoke["steps"]] == [
            "actions/checkout",
            "astral-sh/setup-uv",
            "actions/download-artifact",
            None,
        ], key
        assert commands(smoke["steps"]) == [(None, smoke_command(archive_format))], key


def test_smoke_jobs_download_the_artifact_that_the_build_job_uploads() -> None:
    (upload,) = [step for _, step in all_steps() if action(step) == "actions/upload-artifact"]
    downloads = [
        (key, step) for key, step in all_steps() if action(step) == "actions/download-artifact"
    ]
    assert sorted(key for key, _ in downloads) == sorted(SMOKE_JOBS)
    for key, download in downloads:
        assert download["with"]["name"] == upload["with"]["name"] == ARTIFACT, key
        assert download["with"]["path"] == upload["with"]["path"].rstrip("/") == PACKAGE_INPUT
    # The run steps name the same directory through the environment of the runner.
    assert PACKAGE.replace("$RUNNER_TEMP", "${{ runner.temp }}") == PACKAGE_INPUT
    (build_release,) = [
        arguments
        for _, arguments in commands(jobs()[BUILD]["steps"])
        if "scripts/build_release.py" in arguments
    ]
    assert build_release[build_release.index("--out") + 1] == PACKAGE
    for key in SMOKE_JOBS:
        ((_, smoke),) = commands(jobs()[key]["steps"])
        assert smoke[smoke.index("--release-dir") + 1] == PACKAGE, key


def test_only_the_package_is_uploaded() -> None:
    # The first start of the gateway writes the admin password into the server log of the
    # smoke test: no smoke job uploads anything, the build job only the package.
    uploads = [key for key, step in all_steps() if action(step) == "actions/upload-artifact"]
    assert uploads == [BUILD]


def test_every_script_that_the_workflow_runs_exists() -> None:
    # scripts/build_release.py and scripts/beta_smoke.py come with the beta package itself
    # (the version, the start scripts and the tester guide); this test fails without them.
    assert scripts_run() == {
        "scripts/generate_sboms.py",
        "scripts/build_release.py",
        "scripts/beta_smoke.py",
    }
    missing = [script for script in sorted(scripts_run()) if not (REPO_ROOT / script).is_file()]
    assert missing == []
