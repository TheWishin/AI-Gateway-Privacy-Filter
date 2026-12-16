#!/usr/bin/env python3
"""Secret scan with gitleaks for the CI gate (SEC-01).

``scan --target history`` scans every commit reachable from HEAD (on a pull request the
merge commit, so the branch and main); ``scan --target worktree`` scans the files of the
checkout that can reach the repository: tracked files and new files that git does not
ignore. Both run the pinned gitleaks binary with the repository configuration
``.gitleaks.toml``. Secrets are redacted, inline ``gitleaks:allow`` comments are ignored
and a ``.gitleaksignore`` file is refused, so every exception is a reviewed entry in
``.gitleaks.toml``. A shallow checkout is refused for the history scan.

``selftest`` proves that the gate blocks: it plants fake secrets, generated at runtime,
in the working tree and in the history of temporary git repositories, and requires
gitleaks to report them with the repository configuration. The cleaned working tree of
the second repository must pass.

The output names rule, file, line and commit, never a secret value.
Exit codes: 0 no findings or self-test passed, 1 findings or self-test failed,
2 gitleaks missing or failing, or unusable checkout.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import string
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG = REPO_ROOT / ".gitleaks.toml"
IGNORE_FILE = ".gitleaksignore"
# gitleaks exits with 1 on errors; a distinct code for findings keeps both apart.
LEAKS_EXIT_CODE = 42
# Commits reachable from HEAD; other branches of the clone are not part of the change.
HISTORY_LOG_OPTS = "--full-history HEAD"
TARGETS = ("history", "worktree")
# Rules the self-test must see: one default rule and the repository's own rule.
SELFTEST_RULES = frozenset({"github-pat", "gateway-ai-api-key"})
SELFTEST_GIT = (
    "git",
    "-c",
    "init.defaultBranch=main",
    "-c",
    "user.name=Secret scan self-test",
    "-c",
    "user.email=selftest@example.test",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "core.hooksPath=/dev/null",
)


class SetupError(Exception):
    """gitleaks or the checkout is unusable; the check exits with code 2."""


def gitleaks_command(
    gitleaks: str, target: str, config: Path, report: Path, ignore_dir: Path
) -> list[str]:
    """The single place for the gitleaks options of the CI scan and the self-test.

    The command scans the current directory, so reported paths are relative to it.
    """
    mode = ["git", f"--log-opts={HISTORY_LOG_OPTS}"] if target == "history" else ["dir"]
    return [
        gitleaks,
        *mode,
        "--config",
        str(config),
        # An empty directory: no .gitleaksignore from the current directory is read.
        "--gitleaks-ignore-path",
        str(ignore_dir),
        "--no-banner",
        "--redact",
        "--ignore-gitleaks-allow",
        "--exit-code",
        str(LEAKS_EXIT_CODE),
        "--report-format",
        "json",
        "--report-path",
        str(report),
        ".",
    ]


def read_report(path: Path) -> list[Mapping[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SetupError(f"gitleaks report {path.name}: {error}") from error
    if not isinstance(data, list) or not all(isinstance(item, Mapping) for item in data):
        raise SetupError("gitleaks report is not a list of findings")
    return data


def run_gitleaks(
    gitleaks: str, target: str, source: Path, config: Path, *, quiet: bool = False
) -> list[Mapping[str, Any]]:
    """Run one scan and return its findings; any gitleaks error raises SetupError."""
    with tempfile.TemporaryDirectory(prefix="gitleaks-") as workdir:
        report = Path(workdir) / "report.json"
        ignore_dir = Path(workdir) / "no-ignore-file"
        ignore_dir.mkdir()
        command = gitleaks_command(gitleaks, target, config, report, ignore_dir)
        try:
            result = subprocess.run(
                command, cwd=source, capture_output=quiet, text=True, check=False
            )
        except OSError as error:
            raise SetupError(f"cannot run gitleaks: {error}") from error
        if result.returncode not in (0, LEAKS_EXIT_CODE):
            details = f": {result.stderr.strip()[-500:]}" if quiet and result.stderr else ""
            raise SetupError(f"gitleaks failed with exit code {result.returncode}{details}")
        findings = read_report(report)
    if (result.returncode == LEAKS_EXIT_CODE) != bool(findings):
        raise SetupError("gitleaks exit code and report disagree")
    return findings


def describe(finding: Mapping[str, Any]) -> str:
    """Rule and location of a finding; the (redacted) match is never printed."""
    location = f"{finding.get('File', '?')}:{finding.get('StartLine', '?')}"
    commit = str(finding.get("Commit") or "")
    suffix = f" (commit {commit[:12]})" if commit else ""
    return f"rule {finding.get('RuleID', '?')} in {location}{suffix}"


def is_shallow(repository: Path) -> bool:
    try:
        result = subprocess.run(
            ["git", "-C", str(repository), "rev-parse", "--is-shallow-repository"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise SetupError(f"cannot run git: {error}") from error
    if result.returncode != 0:
        raise SetupError(f"{repository} is not a git checkout")
    return result.stdout.strip() == "true"


def worktree_files(repository: Path) -> list[str]:
    """Paths of the files that can reach the repository, relative to ``repository``.

    These are the tracked files and the new files that git does not ignore. Ignored files
    (virtual environments, caches, build output) are left out; a tracked file is listed
    even if an ignore pattern matches it.
    """
    try:
        result = subprocess.run(
            [
                "git",
                "-C",
                str(repository),
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
            ],
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise SetupError(f"cannot run git: {error}") from error
    if result.returncode != 0:
        raise SetupError(f"{repository} is not a git checkout")
    # A file with a merge conflict is listed once per stage.
    return sorted({os.fsdecode(name) for name in result.stdout.split(b"\0") if name})


def copy_worktree(repository: Path, destination: Path) -> int:
    """Copy the files of ``worktree_files`` to ``destination`` and return their number.

    Symbolic links are skipped, as gitleaks does not follow them either; a tracked file
    deleted in the checkout and a submodule have no content of their own to scan.
    """
    copied = 0
    for name in worktree_files(repository):
        source = repository / name
        if source.is_symlink() or not source.is_file():
            continue
        target = destination / name
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        except OSError as error:
            raise SetupError(f"cannot copy {name} for the scan: {error}") from error
        copied += 1
    if not copied:
        raise SetupError(f"no files to scan in {repository}")
    return copied


def scan_worktree(
    gitleaks: str, repository: Path, config: Path, *, quiet: bool = False
) -> list[Mapping[str, Any]]:
    """Scan a copy of the files that can reach the repository; paths stay relative."""
    with tempfile.TemporaryDirectory(prefix="secret-scan-worktree-") as workdir:
        copy = Path(workdir)
        count = copy_worktree(repository, copy)
        if not quiet:
            print(f"Secret scan (worktree): {count} files, tracked or new and not ignored.")
        return run_gitleaks(gitleaks, "worktree", copy, config, quiet=quiet)


def scan(gitleaks: str, target: str, source: Path = REPO_ROOT, config: Path = CONFIG) -> int:
    if (source / IGNORE_FILE).exists():
        print(
            f"Secret scan refused: {IGNORE_FILE} found. Exceptions belong in .gitleaks.toml, "
            "where they are reviewed (docs/infrastructure/lieferketten-gate.md)."
        )
        return 1
    if target == "history":
        if is_shallow(source):
            raise SetupError("the checkout is shallow; the history scan needs fetch-depth: 0")
        findings = run_gitleaks(gitleaks, target, source, config)
    else:
        findings = scan_worktree(gitleaks, source, config)
    if findings:
        print(f"Secret scan ({target}): {len(findings)} finding(s):")
        for finding in findings:
            print(f"  - {describe(finding)}")
        print(
            "Fix: remove the secret and revoke it; a secret in the history stays exposed "
            "until it is revoked. A false positive needs a documented exception in "
            ".gitleaks.toml (docs/infrastructure/lieferketten-gate.md)."
        )
        return 1
    print(f"Secret scan ({target}): no findings.")
    return 0


# --- Self-test ------------------------------------------------------------------------


def _random(alphabet: str, length: int) -> str:
    return "".join(secrets.choice(alphabet) for _ in range(length))


def fake_github_token() -> str:
    """A token in the format of a GitHub personal access token; random, never valid."""
    return "gh" + "p_" + _random(string.ascii_letters + string.digits, 36)


def fake_gateway_key() -> str:
    """A key in the Gateway AI API key format; random, never issued."""
    public = _random(string.ascii_lowercase + string.digits, 8)
    secret = _random(string.ascii_letters + string.digits + "-_", 43)
    return "gw" + "k_" + public + "_" + secret


def _git(repository: Path, *args: str) -> None:
    environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    try:
        result = subprocess.run(
            [*SELFTEST_GIT, "-C", str(repository), *args],
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )
    except OSError as error:
        raise SetupError(f"cannot run git: {error}") from error
    if result.returncode != 0:
        raise SetupError(f"git {args[0]} failed in the self-test repository")


def _rules(findings: Sequence[Mapping[str, Any]]) -> set[str]:
    return {str(finding.get("RuleID")) for finding in findings}


def _expect_rules(label: str, findings: Sequence[Mapping[str, Any]], rules: frozenset[str]) -> bool:
    found = _rules(findings)
    if rules <= found:
        print(f"  ok: {label}: reported ({', '.join(sorted(rules))})")
        return True
    missing = ", ".join(sorted(rules - found))
    print(f"  FAILED: {label}: not reported: {missing} (reported: {sorted(found)})")
    return False


def selftest(gitleaks: str, config: Path = CONFIG) -> int:
    print("Secret scan self-test (fake secrets generated at runtime, values never printed):")
    ok = True
    with tempfile.TemporaryDirectory(prefix="secret-selftest-") as workdir:
        planted = Path(workdir) / "planted"
        (planted / "config").mkdir(parents=True)
        (planted / "app").mkdir()
        _git(planted, "init", "-q")
        # An ignore pattern must not hide a tracked file.
        (planted / ".gitignore").write_text("*.env\n", encoding="utf-8")
        (planted / "config" / "settings.env").write_text(
            f"GITHUB_TOKEN={fake_github_token()}\n", encoding="utf-8"
        )
        _git(planted, "add", "--force", ".gitignore", "config/settings.env")
        # A new file counts before it is added, and the inline allow comment must not hide
        # the key: the scan ignores such comments.
        (planted / "app" / "client.py").write_text(
            f'API_KEY = "{fake_gateway_key()}"  # gitleaks:allow\n', encoding="utf-8"
        )
        findings = scan_worktree(gitleaks, planted, config, quiet=True)
        ok &= _expect_rules(
            "working tree (tracked file under an ignore pattern, new file)",
            findings,
            SELFTEST_RULES,
        )

        repository = Path(workdir) / "repository"
        repository.mkdir()
        _git(repository, "init", "-q")
        (repository / "README.txt").write_text("Self-test repository.\n", encoding="utf-8")
        leaked = repository / "deploy.env"
        leaked.write_text(
            f"GITHUB_TOKEN={fake_github_token()}\nGATEWAY_KEY={fake_gateway_key()}\n",
            encoding="utf-8",
        )
        _git(repository, "add", "README.txt", "deploy.env")
        _git(repository, "commit", "-q", "-m", "add deployment settings")
        _git(repository, "rm", "-q", "deploy.env")
        _git(repository, "commit", "-q", "-m", "remove deployment settings")
        findings = run_gitleaks(gitleaks, "history", repository, config, quiet=True)
        ok &= _expect_rules("secrets removed in a later commit (history)", findings, SELFTEST_RULES)

        findings = scan_worktree(gitleaks, repository, config, quiet=True)
        if findings:
            print(
                f"  FAILED: cleaned working tree: unexpected findings: {sorted(_rules(findings))}"
            )
            ok = False
        else:
            print("  ok: cleaned working tree: no findings")
    print("Secret scan self-test passed." if ok else "Secret scan self-test FAILED.")
    return 0 if ok else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--gitleaks", default="gitleaks", help="gitleaks executable")
    sub = parser.add_subparsers(dest="command", required=True)
    scan_parser = sub.add_parser("scan", help="scan this repository")
    scan_parser.add_argument("--target", choices=TARGETS, required=True)
    sub.add_parser("selftest", help="prove that planted fake secrets are reported")
    args = parser.parse_args(argv)
    try:
        if args.command == "scan":
            return scan(args.gitleaks, args.target)
        return selftest(args.gitleaks)
    except SetupError as error:
        print(f"Secret scan could not run: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
