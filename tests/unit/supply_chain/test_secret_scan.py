"""scripts/secret_scan.py (SEC-01): gitleaks options, file selection, exit handling and
output hygiene.

gitleaks itself runs in the CI job (scan and self-test); here a stand-in executable
returns canned reports, and no finding contains a real secret. The file selection runs
real git commands in temporary repositories.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest

from tests.unit.supply_chain.support import REPO_ROOT, load_script

scan = load_script("secret_scan")

FINDING = {
    "RuleID": "github-pat",
    "File": "config/settings.env",
    "StartLine": 3,
    "Commit": "0123456789abcdef0123",
    "Secret": "REDACTED",
    "Match": "GITHUB_TOKEN=REDACTED",
}

STAND_IN = """#!{python}
import sys
arguments = sys.argv[1:]
with open(arguments[arguments.index("--report-path") + 1], "w", encoding="utf-8") as handle:
    handle.write({report!r})
sys.exit({exit_code})
"""


LISTING_STAND_IN = """#!{python}
import os
import sys
arguments = sys.argv[1:]
files = sorted(
    os.path.relpath(os.path.join(root, name), ".").replace(os.sep, "/")
    for root, _, names in os.walk(".")
    for name in names
)
with open({listing!r}, "w", encoding="utf-8") as handle:
    handle.write("\\n".join(files))
with open(arguments[arguments.index("--report-path") + 1], "w", encoding="utf-8") as handle:
    handle.write("[]")
"""


def executable(tmp_path: Path, source: str) -> str:
    path = tmp_path / "gitleaks-stand-in"
    path.write_text(source, encoding="utf-8")
    path.chmod(0o755)
    return str(path)


def stand_in(tmp_path: Path, exit_code: int, report: str) -> str:
    """An executable that writes ``report`` to --report-path and exits with ``exit_code``."""
    return executable(
        tmp_path, STAND_IN.format(python=sys.executable, report=report, exit_code=exit_code)
    )


def listing_stand_in(tmp_path: Path, listing: Path) -> str:
    """An executable that records the files of the directory it scans in ``listing``."""
    return executable(
        tmp_path, LISTING_STAND_IN.format(python=sys.executable, listing=str(listing))
    )


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A git repository with one tracked file; git never looks above ``tmp_path``."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    source = tmp_path / "source"
    source.mkdir()
    scan._git(source, "init", "-q")
    (source / "README.txt").write_text("Synthetic checkout.\n", encoding="utf-8")
    scan._git(source, "add", "README.txt")
    return source


def test_command_sets_the_gate_options() -> None:
    command = scan.gitleaks_command(
        "gitleaks", "history", Path("/cfg.toml"), Path("/report.json"), Path("/empty")
    )
    assert command[:3] == ["gitleaks", "git", "--log-opts=--full-history HEAD"]
    for flag in ("--redact", "--ignore-gitleaks-allow", "--no-banner"):
        assert flag in command
    assert command[command.index("--exit-code") + 1] == str(scan.LEAKS_EXIT_CODE)
    assert command[command.index("--gitleaks-ignore-path") + 1] == "/empty"
    assert command[command.index("--config") + 1] == "/cfg.toml"
    assert command[-1] == "."
    worktree = scan.gitleaks_command(
        "gitleaks", "worktree", Path("/cfg.toml"), Path("/report.json"), Path("/empty")
    )
    assert worktree[1] == "dir"
    assert not any(argument.startswith("--log-opts") for argument in worktree)


def test_gitleaksignore_file_is_refused_before_gitleaks_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".gitleaksignore").write_text("fingerprint\n", encoding="utf-8")
    assert scan.scan(str(tmp_path / "not-executed"), "worktree", source=tmp_path) == 1
    assert ".gitleaksignore found" in capsys.readouterr().out


def test_describe_names_rule_and_location_only() -> None:
    assert (
        scan.describe(FINDING) == "rule github-pat in config/settings.env:3 (commit 0123456789ab)"
    )


def test_worktree_lists_tracked_and_new_files_but_not_ignored_ones(checkout: Path) -> None:
    (checkout / ".gitignore").write_text("__pycache__/\n*.env\n", encoding="utf-8")
    (checkout / "pkg" / "__pycache__").mkdir(parents=True)
    (checkout / "pkg" / "__pycache__" / "mod.cpython-312.pyc").write_bytes(b"compiled")
    (checkout / "pkg" / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
    (checkout / "local.env").write_text("ignored and untracked\n", encoding="utf-8")
    (checkout / "deploy.env").write_text("tracked although ignored\n", encoding="utf-8")
    scan._git(checkout, "add", "--force", "deploy.env")
    assert scan.worktree_files(checkout) == [".gitignore", "README.txt", "deploy.env", "pkg/mod.py"]


def test_worktree_copy_skips_symlinks_and_deleted_files(tmp_path: Path, checkout: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("outside the checkout\n", encoding="utf-8")
    (checkout / "link.txt").symlink_to(outside)
    (checkout / "gone.txt").write_text("deleted after adding\n", encoding="utf-8")
    scan._git(checkout, "add", "link.txt", "gone.txt")
    (checkout / "gone.txt").unlink()
    destination = tmp_path / "copy"
    assert scan.copy_worktree(checkout, destination) == 1
    copied = [path.relative_to(destination).as_posix() for path in destination.rglob("*")]
    assert copied == ["README.txt"]


def test_worktree_without_files_is_an_error(tmp_path: Path, checkout: Path) -> None:
    scan._git(checkout, "rm", "-q", "--cached", "README.txt")
    (checkout / "README.txt").unlink()
    with pytest.raises(scan.SetupError, match="no files to scan"):
        scan.copy_worktree(checkout, tmp_path / "copy")


def test_worktree_scan_needs_a_git_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(scan.SetupError, match="not a git checkout"):
        scan.scan(str(tmp_path / "not-executed"), "worktree", source=tmp_path)


def test_worktree_scan_hands_gitleaks_only_files_that_can_reach_the_repository(
    tmp_path: Path, checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (checkout / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    (checkout / "pkg" / "__pycache__").mkdir(parents=True)
    (checkout / "pkg" / "__pycache__" / "mod.cpython-312.pyc").write_bytes(b"compiled")
    (checkout / "pkg" / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
    listing = tmp_path / "listing.txt"
    assert scan.scan(listing_stand_in(tmp_path, listing), "worktree", source=checkout) == 0
    assert listing.read_text(encoding="utf-8").splitlines() == [
        ".gitignore",
        "README.txt",
        "pkg/mod.py",
    ]
    assert "3 files, tracked or new and not ignored" in capsys.readouterr().out


def test_findings_fail_the_scan(
    tmp_path: Path, checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gitleaks = stand_in(tmp_path, scan.LEAKS_EXIT_CODE, json.dumps([FINDING]))
    assert scan.scan(gitleaks, "worktree", source=checkout) == 1
    output = capsys.readouterr().out
    assert "  - rule github-pat in config/settings.env:3" in output
    assert "GITHUB_TOKEN" not in output


def test_clean_report_passes(tmp_path: Path, checkout: Path) -> None:
    assert scan.scan(stand_in(tmp_path, 0, "[]"), "worktree", source=checkout) == 0


@pytest.mark.parametrize(
    ("exit_code", "report", "message"),
    [
        (1, "[]", "exit code 1"),
        (scan.LEAKS_EXIT_CODE, "[]", "disagree"),
        (0, json.dumps([FINDING]), "disagree"),
        (0, "not json", "report"),
        (0, json.dumps({"RuleID": "x"}), "list of findings"),
    ],
)
def test_gitleaks_errors_fail_closed(
    tmp_path: Path, checkout: Path, exit_code: int, report: str, message: str
) -> None:
    with pytest.raises(scan.SetupError, match=message):
        scan.scan(stand_in(tmp_path, exit_code, report), "worktree", source=checkout)


def test_missing_gitleaks_exits_with_2(tmp_path: Path) -> None:
    assert scan.main(["--gitleaks", str(tmp_path / "missing"), "selftest"]) == 2


def test_fake_secrets_match_the_rules_the_selftest_expects() -> None:
    config: dict[str, Any] = tomllib.loads((REPO_ROOT / ".gitleaks.toml").read_text("utf-8"))
    (rule,) = [item for item in config["rules"] if item["id"] == "gateway-ai-api-key"]
    assert re.fullmatch(rule["regex"], scan.fake_gateway_key())
    assert re.fullmatch("gh" + r"p_[0-9A-Za-z]{36}", scan.fake_github_token())
    assert scan.fake_gateway_key() != scan.fake_gateway_key()
    assert {"github-pat", rule["id"]} == scan.SELFTEST_RULES
