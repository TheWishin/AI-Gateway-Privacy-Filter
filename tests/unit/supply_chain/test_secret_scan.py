"""scripts/secret_scan.py (SEC-01): gitleaks options, file selection, exit handling and
output hygiene.

gitleaks itself runs in the CI job (scan and self-test); here a stand-in executable
returns canned reports, and no finding contains a real secret. The file selection runs
real git commands in temporary repositories.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Sequence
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
    # Merge commits are scanned with what they add beyond the automatic merge, and every
    # diff is text: .gitattributes (-diff, binary) and NUL bytes must not hide a change.
    log_opts = "--log-opts=--full-history --diff-merges=remerge --text --no-textconv HEAD"
    assert command[:3] == ["gitleaks", "git", log_opts]
    for flag in ("--redact", "--ignore-gitleaks-allow", "--no-banner"):
        assert flag in command
    assert command[command.index("--exit-code") + 1] == str(scan.LEAKS_EXIT_CODE)
    assert command[command.index("--gitleaks-ignore-path") + 1] == "/empty"
    assert command[command.index("--config") + 1] == "/cfg.toml"
    assert command[-1] == "."
    # remerge skips octopus merges; a second run shows their diff against each parent.
    octopus = scan.gitleaks_command(
        "gitleaks", "octopus", Path("/cfg.toml"), Path("/report.json"), Path("/empty")
    )
    octopus_opts = (
        "--log-opts=--full-history --min-parents=3 --diff-merges=separate --text --no-textconv HEAD"
    )
    assert octopus[:3] == ["gitleaks", "git", octopus_opts]
    assert octopus[3:] == command[3:]
    worktree = scan.gitleaks_command(
        "gitleaks", "worktree", Path("/cfg.toml"), Path("/report.json"), Path("/empty")
    )
    assert worktree[1] == "dir"
    assert not any(argument.startswith("--log-opts") for argument in worktree)
    messages = scan.gitleaks_command(
        "gitleaks", "messages", Path("/cfg.toml"), Path("/report.json"), Path("/empty")
    )
    assert messages[1] == "stdin"
    assert messages[-2:] == ["--report-path", "/report.json"]
    assert {"--redact", "--ignore-gitleaks-allow"} <= set(messages)


MESSAGE_STAND_IN = """#!{python}
import json
import sys
arguments = sys.argv[1:]
lines = sys.stdin.read().splitlines()
findings = [
    {{"RuleID": "github-pat", "File": "", "Commit": "", "StartLine": number}}
    for number, line in enumerate(lines, start=1)
    if "PLANTED" in line
]
with open(arguments[arguments.index("--report-path") + 1], "w", encoding="utf-8") as handle:
    handle.write(json.dumps(findings))
sys.exit({exit_code} if findings else 0)
"""


def test_commit_message_findings_name_commit_and_line(tmp_path: Path, checkout: Path) -> None:
    scan._git(checkout, "commit", "-q", "-m", "first commit")
    scan._git(checkout, "commit", "-q", "--allow-empty", "-m", "subject\n\nbody\nPLANTED here")
    scan._git(checkout, "commit", "-q", "--allow-empty", "-m", "last commit")
    text, starts = scan.commit_messages(checkout)
    assert [start for start, _ in starts] == [1, 2, 6]
    assert text.splitlines()[:2] == ["last commit", "subject"]
    gitleaks = executable(
        tmp_path, MESSAGE_STAND_IN.format(python=sys.executable, exit_code=scan.LEAKS_EXIT_CODE)
    )
    (finding,) = scan.scan_messages(gitleaks, checkout, scan.CONFIG, quiet=True)
    assert finding["File"] == scan.MESSAGE_FILE
    assert finding["Commit"] == starts[1][1]
    assert finding["StartLine"] == 4
    assert scan.describe(finding).startswith("rule github-pat in (commit message):4 (commit ")


def commit_octopus_merge(checkout: Path, added: str) -> None:
    """Merge two branches into main at once; the merge adds ``added.txt`` beyond both."""
    scan._git(checkout, "commit", "-q", "-m", "first commit")
    for branch in ("left", "right"):
        scan._git(checkout, "checkout", "-q", "-b", branch, "main")
        (checkout / f"{branch}.txt").write_text(f"Branch {branch}.\n", encoding="utf-8")
        scan._git(checkout, "add", f"{branch}.txt")
        scan._git(checkout, "commit", "-q", "-m", f"add {branch}")
    scan._git(checkout, "checkout", "-q", "main")
    scan._git(checkout, "merge", "-q", "--no-commit", "left", "right")
    (checkout / "added.txt").write_text(f"{added}\n", encoding="utf-8")
    scan._git(checkout, "add", "added.txt")
    scan._git(checkout, "commit", "-q", "-m", "merge left and right")


def test_octopus_merges_need_their_own_log_options(checkout: Path) -> None:
    commit_octopus_merge(checkout, "added by the octopus merge only")

    def patches(log_opts: str) -> str:
        output: bytes = scan._git_output(checkout, "log", "-p", "-U0", *log_opts.split())
        return output.decode("utf-8")

    # remerge, which shows what a merge of two parents adds, skips an octopus merge.
    assert "+added by the octopus merge only" not in patches(scan.HISTORY_LOG_OPTS)
    octopus = patches(scan.OCTOPUS_LOG_OPTS)
    # Only the octopus merge, once against each of its three parents.
    assert len(re.findall(r"^commit ", octopus, re.M)) == 3
    assert octopus.count("+added by the octopus merge only") == 3


OCTOPUS_STAND_IN = """#!{python}
import json
import sys
arguments = sys.argv[1:]
with open({calls!r}, "a", encoding="utf-8") as handle:
    handle.write(arguments[1] + "\\n")
findings = []
if "--min-parents=3" in arguments[1]:
    # A value that an octopus merge adds, shown once per parent of the merge.
    finding = {{"RuleID": "github-pat", "File": "notes.txt", "StartLine": 1, "Commit": "{commit}"}}
    findings = [finding] * 3
with open(arguments[arguments.index("--report-path") + 1], "w", encoding="utf-8") as handle:
    handle.write(json.dumps(findings))
sys.exit({exit_code} if findings else 0)
"""


def test_history_scan_runs_a_second_scan_for_octopus_merges(tmp_path: Path, checkout: Path) -> None:
    scan._git(checkout, "commit", "-q", "-m", "first commit")
    calls = tmp_path / "calls.txt"
    commit = "89abcdef" * 5
    source = OCTOPUS_STAND_IN.format(
        python=sys.executable, calls=str(calls), commit=commit, exit_code=scan.LEAKS_EXIT_CODE
    )
    (finding,) = scan.scan_history(executable(tmp_path, source), checkout, scan.CONFIG, quiet=True)
    assert scan.describe(finding) == f"rule github-pat in notes.txt:1 (commit {commit[:12]})"
    assert calls.read_text(encoding="utf-8").splitlines() == [
        f"--log-opts={scan.HISTORY_LOG_OPTS}",
        f"--log-opts={scan.OCTOPUS_LOG_OPTS}",
        "--config",  # gitleaks stdin, the commit messages
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (b"*.psd filter=lfs diff=lfs merge=lfs -text\n", True),
        (b"[attr]large filter=lfs\n*.bin large\n", True),  # a macro
        (b'"a b"filter=crypt\n', True),  # git needs no space after a quoted pattern
        (b"\\#notes filter=lfs\n", True),  # an escaped hash starts a pattern
        (b"*.txt text eol=lf\r\nops/** -diff\n", False),
        (b"*.bin -filter\n*.dat !filter\n", False),  # unset and unspecified
        (b" \t# filter=lfs is not used\n", False),
        # git strips only space, tab and CR before a comment (fourth review of 67f5a4e).
        (b"\f#x filter=lfs\n", True),
        (b"\v#x filter=lfs\n", True),
        (b" \t\r# filter=lfs\n", False),
    ],
)
def test_filter_attribute_is_recognised(text: bytes, expected: bool) -> None:
    assert scan.sets_filter(text) is expected


def test_history_scan_refuses_a_shallow_clone(tmp_path: Path, checkout: Path) -> None:
    scan._git(checkout, "commit", "-q", "-m", "first commit")
    scan._git(checkout, "commit", "-q", "--allow-empty", "-m", "second commit")
    shallow = tmp_path / "shallow"
    scan._git(tmp_path, "clone", "-q", "--depth", "1", f"file://{checkout}", str(shallow))
    with pytest.raises(scan.SetupError, match="shallow"):
        scan.scan_history(stand_in(tmp_path, 0, "[]"), shallow, scan.CONFIG, quiet=True)


def test_worktree_scan_refuses_a_filter_attribute_at_any_depth(
    tmp_path: Path, checkout: Path
) -> None:
    attributes = checkout / "web" / "public" / ".gitattributes"
    attributes.parent.mkdir(parents=True)
    attributes.write_text("*.woff2 filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")
    with pytest.raises(scan.SetupError, match=r"filter attribute in web/public/\.gitattributes:"):
        scan.scan(str(tmp_path / "not-executed"), "worktree", source=checkout)


def test_history_scan_refuses_a_filter_attribute_in_any_version(
    tmp_path: Path, checkout: Path
) -> None:
    # Added by a merge commit only, in a subdirectory, and removed again.
    scan._git(checkout, "commit", "-q", "-m", "first commit")
    scan._git(checkout, "checkout", "-q", "-b", "side")
    (checkout / "side.txt").write_text("Side branch.\n", encoding="utf-8")
    scan._git(checkout, "add", "side.txt")
    scan._git(checkout, "commit", "-q", "-m", "add side")
    scan._git(checkout, "checkout", "-q", "main")
    scan._git(checkout, "merge", "-q", "--no-commit", "side")
    attributes = checkout / "assets" / "images" / ".gitattributes"
    attributes.parent.mkdir(parents=True)
    attributes.write_text("*.psd filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")
    scan._git(checkout, "add", "assets/images/.gitattributes")
    scan._git(checkout, "commit", "-q", "-m", "merge side")
    scan._git(checkout, "rm", "-q", "assets/images/.gitattributes")
    scan._git(checkout, "commit", "-q", "-m", "remove the attributes")
    with pytest.raises(scan.SetupError, match=r"in assets/images/\.gitattributes \(blob [0-9a-f]"):
        scan.scan_history(str(tmp_path / "not-executed"), checkout, scan.CONFIG)


def lfs_pointer(
    spec: str = "https://git-lfs.github.com/spec/v1",
    *,
    extensions: Sequence[str] = (),
    newline: str = "\n",
) -> bytes:
    """A Git LFS pointer file; the object ids are synthetic, not the hash of any content.

    ``extensions`` come before the version line, where git-lfs accepts them as well.
    """
    lines = [*extensions, f"version {spec}", f"oid sha256:{'4' * 64}", "size 104857600"]
    return "".join(f"{line}{newline}" for line in lines).encode()


EXTENSIONS = (f"ext-0-foo sha256:{'5' * 64}", f"ext-1-bar sha256:{'6' * 64}")
STANDARD = lfs_pointer()
CHANGELOG = b"version 2.0: dropped git-lfs support\n\n- The build no longer needs LFS.\n"
# A pointer, white space up to byte 1024 and other text: git-lfs reads the first 1024
# bytes only and takes the blob for a pointer (smudge downloads the object, drops the rest).
PADDED = STANDARD.ljust(1024) + b"Release notes of the design file.\n" * 51
# The same far past any plausible size cutoff (1 MiB + 1 byte), and a pointer whose last
# byte is byte 1024 (fourth review of 67f5a4e: a head of 900 bytes missed it).
HUGE = STANDARD.ljust(1024) + b"x" * (1024 * 1024 + 1 - 1024)
AT_THE_END = b" " * (1024 - len(STANDARD)) + STANDARD
# Each head: whether the scans refuse it, and whether git-lfs 3.4.1 reads it as a pointer
# ('git lfs pointer --check' exits 0). Every pointer of git-lfs with content is refused;
# the scans refuse a little more (trailing white space after the URL, no oid or size).
LFS_HEADS: dict[str, tuple[bytes, bool, bool]] = {
    "standard": (STANDARD, True, True),
    "leading white space": (b"\n \t" + STANDARD, True, True),
    "hawser": (lfs_pointer("https://hawser.github.com/spec/v1"), True, True),
    "git-media": (lfs_pointer("http://git-media.io/v/2"), True, True),
    "CRLF": (lfs_pointer(newline="\r\n"), True, True),
    "one extension first": (lfs_pointer(extensions=EXTENSIONS[:1]), True, True),
    "two extensions first": (lfs_pointer(extensions=EXTENSIONS), True, True),
    "extension first, CRLF": (lfs_pointer(extensions=EXTENSIONS, newline="\r\n"), True, True),
    "empty line after extension": (
        EXTENSIONS[0].encode() + b"\n\n" + STANDARD,
        True,
        True,
    ),
    "extension after version": (
        STANDARD.replace(b"\noid", f"\n{EXTENSIONS[0]}\noid".encode()),
        True,
        True,
    ),
    "trailing space after the URL": (
        STANDARD.replace(b"spec/v1\n", b"spec/v1 \n"),
        True,
        False,
    ),
    "version line only": (b"version https://git-lfs.github.com/spec/v1\n", True, False),
    # git-lfs reads the first 1024 bytes of every blob and file, whatever its size.
    "pointer after 850 bytes of white space": (b" " * 850 + STANDARD, True, True),
    "pointer padded past 1024 bytes, then text": (PADDED, True, True),
    "pointer padded past 1 MiB, then text": (HUGE, True, True),
    "pointer ending at byte 1024": (AT_THE_END, True, True),
    "changelog": (CHANGELOG, False, False),
    "other version": (b"version 1.2.3\n", False, False),
    "other spec URL": (STANDARD.replace(b"spec/v1", b"spec/v2"), False, False),
    "URL with suffix": (STANDARD.replace(b"spec/v1", b"spec/v1 extra"), False, False),
    "not the first line": (b"# Notes\n" + STANDARD, False, False),
    "extension with two digits": (
        b"ext-10-foo sha256:" + b"5" * 64 + b"\n" + STANDARD,
        False,
        False,
    ),
    "extension without value": (b"ext-0-foo\n" + STANDARD, False, False),
    "beyond the bytes git-lfs reads": (b" " * 1024 + STANDARD, False, False),
    # git-lfs reads an empty file as the pointer of the empty object; it hides no content.
    "empty": (b"", False, True),
}


def test_every_pointer_of_git_lfs_with_content_is_refused() -> None:
    # The rule behind the table: the scans refuse every non-empty head that git-lfs reads.
    assert [
        name
        for name, (head, refused, git_lfs) in LFS_HEADS.items()
        if head and git_lfs and not refused
    ] == []
    assert len(PADDED) > 2 * scan.LFS_POINTER_HEAD


@pytest.mark.parametrize(
    ("head", "expected"), [(h, r) for h, r, _ in LFS_HEADS.values()], ids=list(LFS_HEADS)
)
def test_lfs_pointer_is_recognised(head: bytes, expected: bool) -> None:
    assert scan.is_lfs_pointer(head) is expected


@pytest.mark.skipif(shutil.which("git-lfs") is None, reason="git-lfs is not installed")
@pytest.mark.parametrize(
    ("head", "git_lfs"), [(h, g) for h, _, g in LFS_HEADS.values()], ids=list(LFS_HEADS)
)
def test_lfs_heads_agree_with_git_lfs(head: bytes, git_lfs: bool) -> None:
    # Every head that git-lfs reads as a pointer is refused (checked in the table above).
    result = subprocess.run(
        ["git", "lfs", "pointer", "--check", "--stdin"],  # noqa: S607 - git from PATH in CI
        input=head,
        capture_output=True,
        check=False,
    )
    assert (result.returncode == 0) is git_lfs


def test_worktree_scan_refuses_an_lfs_pointer_whatever_the_attributes(
    tmp_path: Path, checkout: Path
) -> None:
    # Committed with a local attributes file only: no .gitattributes names a filter.
    pointer = checkout / "assets" / "design.psd"
    pointer.parent.mkdir()
    pointer.write_bytes(lfs_pointer())
    scan._git(checkout, "add", "assets/design.psd")
    with pytest.raises(scan.SetupError, match=r"Git LFS pointer in assets/design\.psd:"):
        scan.scan(str(tmp_path / "not-executed"), "worktree", source=checkout)


def test_history_scan_refuses_an_lfs_pointer_in_any_commit(tmp_path: Path, checkout: Path) -> None:
    scan._git(checkout, "commit", "-q", "-m", "first commit")
    pointer = checkout / "assets" / "design file.psd"
    pointer.parent.mkdir()
    pointer.write_bytes(lfs_pointer())
    scan._git(checkout, "add", "assets/design file.psd")
    scan._git(checkout, "commit", "-q", "-m", "add design")
    scan._git(checkout, "rm", "-q", "assets/design file.psd")
    scan._git(checkout, "commit", "-q", "-m", "remove design")
    with pytest.raises(
        scan.SetupError, match=r"Git LFS pointer in assets/design file\.psd \(blob [0-9a-f]{12}\):"
    ):
        scan.scan_history(str(tmp_path / "not-executed"), checkout, scan.CONFIG)


def run_cli(target: str, tmp_path: Path, checkout: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    """The command line entry point, 'scan --target <target>', on ``checkout``.

    The check that the vendored rules are those of the gitleaks release needs the release
    binary; a stand-in that reports no finding takes its place.
    """
    monkeypatch.setattr(scan, "verify_default_rules", lambda gitleaks: None)
    monkeypatch.setattr(scan.scan, "__defaults__", (checkout, scan.CONFIG))
    gitleaks = stand_in(tmp_path, 0, "[]")
    exit_code: int = scan.main(["--gitleaks", gitleaks, "scan", "--target", target])
    return exit_code


@pytest.mark.parametrize(
    "case",
    [
        (target, layout)
        for target in ("history", "worktree")
        for layout in (
            "standard",
            "one extension first",
            "two extensions first",
            "extension first, CRLF",
            "pointer after 850 bytes of white space",
            "pointer ending at byte 1024",
            "pointer padded past 1024 bytes, then text",
            "pointer padded past 1 MiB, then text",
        )
    ],
)
def test_cli_refuses_the_pointer_layouts_of_git_lfs(
    case: tuple[str, str],
    tmp_path: Path,
    checkout: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target, layout = case
    # No .gitattributes: committed with a local attributes file, or written by hand.
    (checkout / "design.psd").write_bytes(LFS_HEADS[layout][0])
    scan._git(checkout, "add", "design.psd")
    scan._git(checkout, "commit", "-q", "-m", "add design")
    assert run_cli(target, tmp_path, checkout, monkeypatch) == 2
    assert "Git LFS pointer in design.psd" in capsys.readouterr().out


def test_the_pointer_check_reads_the_first_1024_bytes_of_every_blob_and_file(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A spy on is_lfs_pointer (fourth review of 67f5a4e): one call per blob and per file,
    # each with a head of exactly min(size, 1024) bytes, compared with the literal 1024.
    contents = {"README.txt": (checkout / "README.txt").read_bytes()}
    for size in (0, 1, 1023, 1024, 1025, 5000, 1024 * 1024 + 1):
        contents[f"blob_{size}.bin"] = (f"{size}-".encode() * (size + 1))[:size]
        (checkout / f"blob_{size}.bin").write_bytes(contents[f"blob_{size}.bin"])
    scan._git(checkout, "add", ".")
    scan._git(checkout, "commit", "-q", "-m", "add blobs of every size")
    heads: list[bytes] = []
    real = scan.is_lfs_pointer

    def spy(head: bytes) -> bool:
        heads.append(bytes(head))
        return real(head)

    monkeypatch.setattr(scan, "is_lfs_pointer", spy)
    monkeypatch.setattr(scan, "run_gitleaks", lambda *args, **kwargs: [])
    expected = sorted(content[:1024] for content in contents.values())
    assert scan.history_lfs_pointers(checkout) == []
    assert sorted(heads) == expected
    heads.clear()
    assert scan.scan_worktree("not-executed", checkout, scan.CONFIG, quiet=True) == []
    assert sorted(heads) == expected


@pytest.mark.parametrize("target", ["history", "worktree"])
def test_cli_passes_a_changelog_that_names_git_lfs(
    target: str, tmp_path: Path, checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (checkout / "CHANGELOG.md").write_bytes(CHANGELOG)
    scan._git(checkout, "add", "CHANGELOG.md")
    scan._git(checkout, "commit", "-q", "-m", "add changelog")
    assert run_cli(target, tmp_path, checkout, monkeypatch) == 0


def test_attributes_without_a_filter_pass_both_scans(tmp_path: Path, checkout: Path) -> None:
    attributes = "*.txt text eol=lf\nops/** -diff\n# filter=lfs is not used\n"
    (checkout / ".gitattributes").write_text(attributes, encoding="utf-8")
    # A file that only mentions a pointer is no pointer.
    (checkout / "notes.txt").write_bytes(b"Git LFS is not used. A pointer reads:\n" + lfs_pointer())
    scan._git(checkout, "add", ".gitattributes", "notes.txt")
    scan._git(checkout, "commit", "-q", "-m", "add attributes")
    gitleaks = stand_in(tmp_path, 0, "[]")
    assert scan.scan_history(gitleaks, checkout, scan.CONFIG, quiet=True) == []
    assert scan.scan_worktree(gitleaks, checkout, scan.CONFIG, quiet=True) == []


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


# --- Vendored default rules -----------------------------------------------------------

UPSTREAM = r"""# upstream header
title = "gitleaks config"
minVersion = "v8.25.0"

[allowlist]
description = "global allow lists"
paths = [
    '''gitleaks\.toml''',
    '''(?:^|/)(?:package-lock\.json|yarn\.lock)$''',
    '''(?i)\.(?:bmp|gif|jpe?g|png|svg|tiff?)$''',
]
regexes = [
    '''^\$(?:[A-Z_]+|[a-z_]+)$''',
]

[[rules]]
id = "example-token"
regex = '''exmpl_[a-z0-9]{20}'''
keywords = ["exmpl_"]
"""


def test_vendored_rules_are_exactly_the_generator_output() -> None:
    text = scan.DEFAULT_RULES.read_text(encoding="utf-8")
    assert scan.vendor_default_rules(text, scan.vendored_version(text)) == text


def test_extra_global_path_fails_the_check_although_upstream_parts_are_embedded(
    tmp_path: Path,
) -> None:
    rules = tmp_path / "rules.toml"
    vendored = scan.vendor_default_rules(UPSTREAM, "8.30.1")
    weakened = vendored.replace("paths = [\n", "paths = [\n    '''^apps/''',\n", 1)
    rules.write_text(weakened, encoding="utf-8")
    binary = write_binary(tmp_path, UPSTREAM.encode())
    with pytest.raises(scan.SetupError, match="differ from the generated file"):
        scan.verify_default_rules(binary, rules)


def test_vendored_rules_skip_only_binary_images_and_fonts() -> None:
    data = tomllib.loads(scan.DEFAULT_RULES.read_text(encoding="utf-8"))
    patterns = data["allowlist"]["paths"]
    assert patterns == list(scan.KEPT_GLOBAL_PATHS)
    skipped = ("apps/web/public/logo.png", "assets/photo.JPEG", "fonts/inter.woff2")
    scanned = (
        "apps/web/package-lock.json",
        "apps/web/public/favicon.svg",
        "node_modules/pkg/index.js",
        "poetry.lock",
        ".gitleaks.toml",
        "docs/manual.pdf",
        ".venv/lib/python3.12/site-packages/pkg/config.py",
    )
    for path in skipped:
        assert any(re.search(pattern, path) for pattern in patterns), path
    for path in scanned:
        assert not any(re.search(pattern, path) for pattern in patterns), path
    assert len(data["rules"]) > 200


def test_vendoring_replaces_only_the_global_paths() -> None:
    vendored = scan.vendor_default_rules(UPSTREAM, "8.30.1")
    assert vendored.startswith("# Default rules of gitleaks 8.30.1,")
    assert scan.vendored_version(vendored) == "8.30.1"
    head, block, tail = scan.split_default_rules(vendored)
    upstream_head, _, upstream_tail = scan.split_default_rules(UPSTREAM)
    assert (head, tail) == (upstream_head, upstream_tail)
    assert tomllib.loads(block.replace("paths", "x", 1))["x"] == list(scan.KEPT_GLOBAL_PATHS)
    assert tomllib.loads(vendored)["rules"] == tomllib.loads(UPSTREAM)["rules"]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("[allowlist]\n", "[allowlists]\n", "global \\[allowlist\\]"),
        ("paths = [\n", "files = [\n", "no 'paths' list"),
        ("regexes = [", "stopwords = [", "'regexes' list"),
        ('description = "global allow lists"\n', "[other]\n", "does not belong"),
    ],
)
def test_unknown_layout_of_the_upstream_rules_is_rejected(old: str, new: str, message: str) -> None:
    assert old in UPSTREAM
    with pytest.raises(ValueError, match=message):
        scan.vendor_default_rules(UPSTREAM.replace(old, new), "8.30.1")


def test_version_must_be_exact() -> None:
    with pytest.raises(ValueError, match=r"X\.Y\.Z"):
        scan.vendor_default_rules(UPSTREAM, "8.30")


def write_binary(tmp_path: Path, content: bytes) -> str:
    path = tmp_path / "gitleaks-binary"
    path.write_bytes(content)
    path.chmod(0o755)
    return str(path)


def test_rules_embedded_in_the_binary_pass_the_check(tmp_path: Path) -> None:
    rules = tmp_path / "rules.toml"
    rules.write_text(scan.vendor_default_rules(UPSTREAM, "8.30.1"), encoding="utf-8")
    # The executable embeds the upstream file; the vendored header and paths differ.
    binary = write_binary(tmp_path, b"\x7fELF\x00" + UPSTREAM.encode() + b"\x00more")
    scan.verify_default_rules(binary, rules)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("exmpl_[a-z0-9]{20}", "exmpl_[a-z0-9]{40}"),  # a weakened rule
        ('minVersion = "v8.25.0"', 'minVersion = "v8.0.0"'),  # the upstream head
    ],
)
def test_edited_rules_fail_the_check(tmp_path: Path, old: str, new: str) -> None:
    rules = tmp_path / "rules.toml"
    rules.write_text(scan.vendor_default_rules(UPSTREAM, "8.30.1").replace(old, new), "utf-8")
    binary = write_binary(tmp_path, UPSTREAM.encode())
    with pytest.raises(scan.SetupError, match=r"names gitleaks 8\.30\.1"):
        scan.verify_default_rules(binary, rules)


def test_missing_executable_fails_the_check(tmp_path: Path) -> None:
    with pytest.raises(scan.SetupError, match="not found"):
        scan.verify_default_rules(str(tmp_path / "missing"))


# --- Repository configuration ---------------------------------------------------------

BASE_CONFIG = """
title = "test"

[extend]
path = "rules/base.toml"

[[rules]]
id = "local-rule"
regex = '''local_[a-z]{20}'''

[[allowlists]]
targetRules = ["local-rule"]
paths = ['''^fixtures/one\\.txt$''']
"""
EXCEPTION_PATHS = "paths = ['''^fixtures/one\\.txt$''']"
# The extended rules of the test configurations, with one rule.
BASE_RULES = "title = 'base'\n\n[[rules]]\nid = 'base-rule'\nregex = '''base_[a-z]{20}'''\n"

# The rules that .gitleaks.toml adds to the vendored default rules. A new rule is a
# sensitive change and must show up here; a rule with the id of a default rule is refused,
# because gitleaks would merge it into the default rule.
REPOSITORY_RULES = ["gateway-ai-api-key"]
# The keys of .gitleaks.toml, of [extend] and of each rule above. gitleaks matches keys
# regardless of case; the script refuses every other spelling and key.
REPOSITORY_CONFIG_KEYS = {"title", "extend", "rules", "allowlists"}
REPOSITORY_RULE_KEYS = [{"id", "description", "regex", "secretGroup", "entropy", "keywords"}]
# The exceptions of .gitleaks.toml (rules, files). A new or wider exception is a sensitive
# change (engineering handbook 9.3) and must show up in this list.
REPOSITORY_EXCEPTIONS = [
    (
        ["generic-api-key", "discord-client-id"],
        [r"^packages/privacy/tests/rules_scanner/test_recognizers\.py$"],
    ),
    (["generic-api-key"], [r"^tests/fixtures/recognizers/evasion/trennzeichen-leerraum\.jsonl$"]),
    (
        ["aws-amazon-bedrock-api-key-short-lived"],
        [r"^\.github/supply-chain/gitleaks-default-rules\.toml$"],
    ),
]


def write_config(tmp_path: Path, text: str = BASE_CONFIG) -> Path:
    """A configuration in a git repository that tracks the file of its exception."""
    if not (tmp_path / ".git").exists():
        scan._git(tmp_path, "init", "-q")
        (tmp_path / "fixtures").mkdir()
        (tmp_path / "fixtures" / "one.txt").write_text("synthetic fixture\n", encoding="utf-8")
        scan._git(tmp_path, "add", "fixtures/one.txt")
    (tmp_path / "rules").mkdir(exist_ok=True)
    (tmp_path / "rules" / "base.toml").write_text(BASE_RULES, encoding="utf-8")
    config = tmp_path / "config.toml"
    config.write_text(text, encoding="utf-8")
    return config


def resolve(config: Path, workdir: Path) -> Path:
    resolved: Path = scan.resolved_config(
        config, workdir, rules=config.parent / "rules" / "base.toml"
    )
    return resolved


def test_repository_config_holds_only_narrow_exceptions() -> None:
    data = tomllib.loads(scan.CONFIG.read_text(encoding="utf-8"))
    problems = scan._config_problems(
        data, scan.repository_files(REPO_ROOT), scan.default_rule_ids()
    )
    assert problems == []
    assert data["extend"]["path"] == scan.DEFAULT_RULES.relative_to(REPO_ROOT).as_posix()


def test_repository_rules_are_pinned() -> None:
    data = tomllib.loads(scan.CONFIG.read_text(encoding="utf-8"))
    assert set(data) == REPOSITORY_CONFIG_KEYS
    assert set(data["extend"]) == {"path"}
    assert [rule["id"] for rule in data["rules"]] == REPOSITORY_RULES
    assert [set(rule) for rule in data["rules"]] == REPOSITORY_RULE_KEYS
    defaults = scan.default_rule_ids()
    assert {"generic-api-key", "github-pat"} <= defaults
    assert not defaults & set(REPOSITORY_RULES)


def test_repository_exceptions_are_pinned() -> None:
    data = tomllib.loads(scan.CONFIG.read_text(encoding="utf-8"))
    exceptions = [(item["targetRules"], item["paths"]) for item in data["allowlists"]]
    assert exceptions == REPOSITORY_EXCEPTIONS
    for item in data["allowlists"]:
        assert set(item) == {"description", "targetRules", "paths"}
        assert len(item["description"]) > 80


def test_literal_path_accepts_only_anchored_literal_paths() -> None:
    assert scan.literal_path(r"^config/deploy\.env$") == "config/deploy.env"
    assert scan.literal_path(r"^\.github/a-b_c/x\.toml$") == ".github/a-b_c/x.toml"
    for pattern in (
        r"(?:^|/)config/deploy\.env$",  # the same path under any parent directory
        r"config/deploy\.env$",
        r"^config/deploy\.env",
        r"^config/deploy.env$",  # an unescaped dot matches any character
        r"^config/.*$",
        r"^config/(deploy|other)\.env$",
        r"^config/[a-z]+\.env$",
        r"^config/\w+\.env$",
        r".*",
        None,
    ):
        assert scan.literal_path(pattern) is None, pattern


def test_resolved_config_has_an_absolute_extend_path(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    workdir = tmp_path / "work"
    workdir.mkdir()
    resolved = tomllib.loads(resolve(config, workdir).read_text(encoding="utf-8"))
    original = tomllib.loads(BASE_CONFIG)
    assert resolved["extend"] == {"path": str(tmp_path / "rules" / "base.toml")}
    assert {**resolved, "extend": None} == {**original, "extend": None}


FULL_SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('path = "rules/base.toml"', "useDefault = true", "must hold only 'path'"),
        ('path = "rules/base.toml"', 'path = "rules/base.toml"\ndisabledRules = ["x"]', "only"),
        ('path = "rules/base.toml"', 'path = "/etc/base.toml"', "relative"),
        ('path = "rules/base.toml"', 'path = "rules/missing.toml"', "not found"),
        ('path = "rules/base.toml"', 'path = "rules/base.toml"  # rules', "line of its own"),
        ('path = "rules/base.toml"', 'path = "fixtures/one.txt"', "vendored default rules"),
        ("[[allowlists]]\n", '[allowlist]\npaths = ["x"]\n[[allowlists]]\n', "global"),
        ('targetRules = ["local-rule"]\n', "", "no 'targetRules'"),
        ('["local-rule"]', '["local-rule", "a", "b", "c"]', "more than 3 rules"),
        (EXCEPTION_PATHS, "regexes = ['''x''']", "no 'paths'"),
        (
            EXCEPTION_PATHS,
            "paths = ['''^fixtures/one\\.txt$''']\nregexes = ['''.+''']",
            'without condition = "AND"',
        ),
        (EXCEPTION_PATHS, "paths = ['''.*''']", "not an anchored literal path"),
        (EXCEPTION_PATHS, "paths = ['''(?:^|/)fixtures/one\\.txt$''']", "anchored literal"),
        (
            EXCEPTION_PATHS,
            "paths = ['''^fixtures/one\\.txt$''', '''^fixtures/.*$''']",
            "anchored literal",
        ),
        (EXCEPTION_PATHS, "paths = ['''^fixtures/two\\.txt$''']", "no tracked file at HEAD"),
        (
            EXCEPTION_PATHS,
            f'condition = "AND"\ncommits = ["0123abc"]\n{EXCEPTION_PATHS}',
            "full commit SHAs",
        ),
        (
            EXCEPTION_PATHS,
            f'condition = "AND"\ncommits = ["{FULL_SHA}"]\n{EXCEPTION_PATHS}',
            "no tracked file in one of its commits",
        ),
        (
            "regex = '''local_[a-z]{20}'''",
            "regex = '''local_[a-z]{20}'''\n[[rules.allowlists]]\npaths = ['''x''']",
            "its own allowlist",
        ),
        # gitleaks merges a rule with the id of a default rule into it; each of these keys
        # alone switches the default rule off.
        (
            "[[allowlists]]\n",
            "[[rules]]\nid = 'base-rule'\nentropy = 9.0\n\n[[allowlists]]\n",
            "rule base-rule has the id of a vendored default rule",
        ),
        (
            "[[allowlists]]\n",
            "[[rules]]\nid = 'base-rule'\npath = '''^matches/nothing$'''\n\n[[allowlists]]\n",
            "rule base-rule has the id of a vendored default rule",
        ),
        (
            "[[allowlists]]\n",
            "[[rules]]\nid = 'local-rule'\nregex = '''never_[0-9]{99}'''\n\n[[allowlists]]\n",
            "rule local-rule is defined twice",
        ),
        # gitleaks matches keys regardless of case and an exact spelling wins: ID names the
        # default rule (merged and switched off as above), Regexes and Paths widen the
        # exception to every file. Each was reproduced with gitleaks 8.30.1.
        (
            "[[allowlists]]\n",
            "[[rules]]\nid = 'own-rule'\nID = 'base-rule'\nregex = '''never_[0-9]{99}'''\n"
            "entropy = 9.0\n\n[[allowlists]]\n",
            "key 'ID' in rules differs only in case from 'id'",
        ),
        (
            "[[allowlists]]\n",
            "[[rules]]\nId = 'base-rule'\nentropy = 9.0\n\n[[allowlists]]\n",
            "key 'Id' in rules differs only in case from 'id'",
        ),
        (
            EXCEPTION_PATHS,
            f"{EXCEPTION_PATHS}\nRegexes = ['''.''']",
            "key 'Regexes' in allowlists differs only in case from 'regexes'",
        ),
        (
            EXCEPTION_PATHS,
            f"{EXCEPTION_PATHS}\nPaths = ['''.*''']",
            "key 'Paths' in allowlists differs only in case from 'paths'",
        ),
        ("[[rules]]\n", "[Extend]\nuseDefault = true\n\n[[rules]]\n", "key 'Extend' in the top"),
        # viper reads a key with a dot as a nested key: this one is [extend] disabledRules.
        (
            'title = "test"\n',
            'title = "test"\n"extend.disabledRules" = ["base-rule"]\n',
            r"key 'extend\.disabledRules' in the top level contains '\.'",
        ),
        (
            "regex = '''local_[a-z]{20}'''",
            "regex = '''local_[a-z]{20}'''\nskipReport = true",
            "unknown key 'skipReport' in rules",
        ),
        ('title = "test"\n', 'title = "test"\nminVersion = "v8.0.0"\n', "unknown key 'minVersion'"),
        ("[[rules]]\n", "[rules]\n", r"rules must be an array of tables \(\[\[rules\]\]\)"),
        ("[[allowlists]]\n", "[allowlists]\n", "allowlists must be an array of tables"),
    ],
)
def test_weakening_configuration_is_refused(
    tmp_path: Path, old: str, new: str, message: str
) -> None:
    assert old in BASE_CONFIG
    config = write_config(tmp_path, BASE_CONFIG.replace(old, new))
    with pytest.raises(scan.SetupError, match=message):
        resolve(config, tmp_path)


def test_commit_scoped_exception_may_name_a_file_that_head_no_longer_has(
    tmp_path: Path,
) -> None:
    config = write_config(tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "deploy.env").write_text("revoked value\n", encoding="utf-8")
    scan._git(tmp_path, "add", "config/deploy.env")
    scan._git(tmp_path, "commit", "-q", "-m", "add deployment file")
    # The newest commit reachable from HEAD, as the message scan lists it.
    commit = scan.commit_messages(tmp_path)[1][0][1]
    scan._git(tmp_path, "rm", "-q", "config/deploy.env")
    scan._git(tmp_path, "commit", "-q", "-m", "remove deployment file")
    deploy = "paths = ['''^config/deploy\\.env$''']"
    scoped = f'condition = "AND"\ncommits = ["{commit}"]\n{deploy}'
    config.write_text(BASE_CONFIG.replace(EXCEPTION_PATHS, scoped), encoding="utf-8")
    assert resolve(config, tmp_path).is_file()
    # Without the commit, the exception would name a file that HEAD does not track.
    config.write_text(BASE_CONFIG.replace(EXCEPTION_PATHS, deploy), encoding="utf-8")
    with pytest.raises(scan.SetupError, match="no tracked file at HEAD"):
        resolve(config, tmp_path)


def test_repository_scan_refuses_a_config_that_extends_other_rules(tmp_path: Path) -> None:
    # By default only the vendored default rules of the repository may be extended.
    config = write_config(tmp_path)
    with pytest.raises(scan.SetupError, match="must name the vendored default rules"):
        scan.resolved_config(config, tmp_path)
