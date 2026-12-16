#!/usr/bin/env python3
"""Secret scan with gitleaks for the CI gate (SEC-01).

``scan --target history`` scans every commit reachable from HEAD (on a pull request the
merge commit, so the branch and main), merge commits included: for a merge, gitleaks sees
what it adds beyond an automatic merge (``git log --diff-merges=remerge``). git skips
octopus merges (three or more parents) there, so a second gitleaks run scans their diff
against each parent (``--diff-merges=separate``). Every diff is text (``--text``), so
neither a ``.gitattributes`` entry such as ``-diff`` or ``binary`` nor a NUL byte hides a
change. gitleaks scans patches only; the commit messages of the same commits are scanned
in a third gitleaks run (``gitleaks stdin``).
``scan --target worktree`` scans the files of the checkout that can reach the repository:
tracked files and new files that git does not ignore. Both run the pinned gitleaks binary
with the repository configuration ``.gitleaks.toml``. Secrets are redacted, inline
``gitleaks:allow`` comments are ignored and a ``.gitleaksignore`` file is refused, so
every exception is a reviewed entry in ``.gitleaks.toml``. A shallow checkout is refused
for the history scan, and both scans refuse a ``filter`` attribute in a ``.gitattributes``
file (Git LFS and other filters): git stores what the filter returns, a pointer file or
ciphertext, never the content. The worktree scan checks the files it scans, the history
scan every version of a ``.gitattributes`` file in its commits. Whatever the attributes
say, both scans also refuse a Git LFS pointer file with content: in the working tree, or as
any blob of the commits reachable from HEAD.

The rules are the default rules of the pinned gitleaks release, vendored in
``.github/supply-chain/gitleaks-default-rules.toml`` without the global path allowlist of
the embedded default, which skips lockfiles, SVG files, archives, vendored packages and
more. Only binary image and font formats stay skipped. Before every run the script checks
that the vendored rules file is exactly the generated one, that its upstream parts are
embedded in the gitleaks binary it runs, that ``.gitleaks.toml`` uses only the documented
keys, spelled exactly (gitleaks matches keys regardless of case and reads a key with a dot
as a nested key), that it extends that file without redefining one of its rules, and that
every exception is narrow: a few named rules for single tracked files, never a global or
rule-wide exception.

``selftest`` proves that the gate blocks: it plants fake secrets, generated at runtime,
in the working tree and in the history of temporary git repositories (also in a lockfile,
an SVG file, a merge commit, an octopus merge, a path marked ``-diff`` in
``.gitattributes``, a file with a NUL byte and a commit message) and requires gitleaks to
report each of them with the repository configuration. The cleaned working tree of the
second repository must pass.

``vendor-rules`` writes the vendored default rules from the upstream configuration of a
gitleaks release (``config/gitleaks.toml``); use it when the pinned version changes.

The output names rule, file, line and commit, never a secret value.
Exit codes: 0 no findings or self-test passed, 1 findings or self-test failed,
2 gitleaks missing or failing, unusable checkout or configuration.
"""

from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import secrets
import shutil
import string
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG = REPO_ROOT / ".gitleaks.toml"
DEFAULT_RULES = REPO_ROOT / ".github" / "supply-chain" / "gitleaks-default-rules.toml"
IGNORE_FILE = ".gitleaksignore"
# gitleaks exits with 1 on errors; a distinct code for findings keeps both apart.
LEAKS_EXIT_CODE = 42
# Commits reachable from HEAD; other branches of the clone are not part of the change.
# git log -p shows no diff for merge commits by default; remerge shows what a merge adds
# beyond the automatic merge (an "evil merge" or a conflict resolution). --text prints
# every change as text: without it, git prints only "Binary files differ" for a path that
# .gitattributes marks -diff or binary and for a file with a NUL byte, and gitleaks sees
# nothing. --no-textconv keeps a local diff driver from rewriting the patch.
HISTORY_LOG_OPTS = "--full-history --diff-merges=remerge --text --no-textconv HEAD"
# remerge skips octopus merges ("Skipping remerge-diff for octopus merges"); a second run
# shows only those, each as its diff against every parent. What such a merge adds beyond
# all its parents appears once per parent.
OCTOPUS_LOG_OPTS = "--full-history --min-parents=3 --diff-merges=separate --text --no-textconv HEAD"
# Every version of a .gitattributes file, at any depth, in the commits reachable from HEAD;
# a merge is compared with each parent, so a version that only a merge adds is listed too.
ATTRIBUTES = ".gitattributes"
ATTRIBUTES_LOG = (
    "log",
    "--format=",
    "--raw",
    "--no-abbrev",
    "--no-renames",
    "--full-history",
    "--diff-merges=separate",
    "HEAD",
    "--",
    f":(glob)**/{ATTRIBUTES}",
)
_NO_BLOB = re.compile(r"0+")
# The commit messages of the same commits; gitleaks reads patches only.
MESSAGE_LOG = ("log", "-z", "--format=%H%n%B", "HEAD")
# The "file" of a finding in a commit message.
MESSAGE_FILE = "(commit message)"
TARGETS = ("history", "worktree")
# The global path allowlist of the vendored default rules: binary images (SVG is text and
# is scanned) and fonts. Every other path of the upstream allowlist is scanned.
KEPT_GLOBAL_PATHS = (
    r"(?i)\.(?:bmp|gif|jpe?g|png|tiff?)$",
    r"(?i)\.(?:eot|[ot]tf|woff2?)$",
)
DEFAULT_RULES_HEADER = """\
# Default rules of gitleaks {version}, vendored for the CI secret scan (SEC-01).
#
# Source: config/gitleaks.toml of the gitleaks release v{version}, the configuration that
# the release binary embeds. .gitleaks.toml loads this file with [extend] path instead of
# [extend] useDefault: the embedded default also brings a global allowlist that skips
# lockfiles (package-lock.json, poetry.lock and others), SVG files, archives and document
# formats, vendored and installed packages (node_modules/, vendor/, virtual environments,
# *.dist-info/) and every path that contains "gitleaks.toml". Here the global allowlist
# keeps only binary image and font formats. Apart from this header and the global "paths"
# list, the file is the upstream text byte for byte; scripts/secret_scan.py refuses to run
# if that text is not embedded in the gitleaks binary it runs.
#
# Do not edit by hand. To update for another gitleaks release, run
#   python3 scripts/secret_scan.py vendor-rules --version <version> \\
#     --upstream <config/gitleaks.toml of that release>
# Documentation: docs/infrastructure/lieferketten-gate.md, section 3.
"""
_VERSION = re.compile(r"\A# Default rules of gitleaks (\d+\.\d+\.\d+),")
_EXTEND_PATH = re.compile(
    r"""^path\s*=\s*(?P<quote>['"])(?P<path>[^'"\n]*)(?P=quote)[ \t]*$""", re.M
)
# An exception names single files: "^dir/file\.txt$", only literal characters and "\.".
_LITERAL_PATH = re.compile(r"\^((?:[A-Za-z0-9_/-]|\\\.)+)\$")
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# An exception covers the rules that match one false positive or one revoked secret: a
# specific rule and the generic rules that match the same text.
MAX_TARGET_RULES = 3
# The keys that .gitleaks.toml may use, spelled exactly as gitleaks documents them, per
# table. gitleaks reads the file with viper and mapstructure: they match a key regardless
# of case (an exact spelling wins), and viper splits a key at "." into nested tables. A
# check that reads rule["id"] or data["extend"] would miss ID = "generic-api-key" next to
# id = "own-rule" (merged into the default rule), Paths = ['''.*'''] in an exception or a
# top-level "extend.disabledRules" = [...], although gitleaks applies each of them.
CONFIG_KEYS: Mapping[str, frozenset[str]] = {
    "the top level": frozenset({"title", "extend", "rules", "allowlists"}),
    "[extend]": frozenset({"path"}),
    "rules": frozenset(
        {"id", "description", "regex", "secretGroup", "entropy", "keywords", "path", "tags"}
    ),
    "allowlists": frozenset(
        {
            "description",
            "targetRules",
            "paths",
            "condition",
            "commits",
            "regexes",
            "regexTarget",
            "stopwords",
        }
    ),
}
EXTEND_ONLY_PATH = (
    "[extend] must hold only 'path' (the vendored default rules); 'useDefault' would bring "
    "back the global allowlist of the embedded default, 'disabledRules' would switch rules off"
)
# A Git LFS pointer, read as git-lfs reads it (lfs/pointer.go, decodeKVData): from the
# first 1024 bytes of a blob, white space stripped, as lines "<key> <value>". Empty lines
# are skipped, extension lines (ext-<digit>-<name> <value>) may come before any key, and
# the first key is "version" with one of the spec URLs below, compared exactly. The
# content lies on the LFS server, never in git.
LFS_POINTER_HEAD = 1024
LFS_SPEC_URLS = frozenset(
    {
        "https://git-lfs.github.com/spec/v1",
        "https://hawser.github.com/spec/v1",
        "http://git-media.io/v/2",
    }
)
_LFS_EXTENSION = re.compile(r"ext-[0-9]-[A-Za-z0-9_][^ ]* ")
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
    "-c",
    "merge.ff=false",
)


class SetupError(Exception):
    """gitleaks, the checkout or the configuration is unusable; the check exits with 2."""


# --- Vendored default rules ------------------------------------------------------------


def split_default_rules(text: str) -> tuple[str, str, str]:
    """Split a gitleaks default configuration around the global allowlist ``paths`` list.

    Returns the text from ``title`` up to the list, the list and the text after it. The
    first and the last part are the upstream text; the header before ``title`` and the
    list are not. Raises ValueError if the layout differs from the known one.
    """
    title = re.search(r"^title = ", text, re.M)
    allowlist = re.search(r"^\[allowlist\]\n", text, re.M)
    if title is None or allowlist is None or allowlist.start() < title.start():
        raise ValueError("expected 'title' followed by the global [allowlist] table")
    paths = re.compile(r"^paths = \[\n", re.M).search(text, allowlist.end())
    if paths is None:
        raise ValueError("the global [allowlist] has no 'paths' list")
    end = re.compile(r"^\]\n", re.M).search(text, paths.end())
    if end is None:
        raise ValueError("the global 'paths' list is not closed")
    if re.search(r"^\[", text[allowlist.end() : paths.start()], re.M):
        raise ValueError("the 'paths' list does not belong to the global [allowlist]")
    tail = text[end.end() :]
    if not tail.startswith("regexes = [\n") or "\n[[rules]]\n" not in tail:
        raise ValueError("expected the global 'regexes' list and the rules after 'paths'")
    return text[title.start() : paths.start()], text[paths.start() : end.end()], tail


def vendor_default_rules(upstream: str, version: str) -> str:
    """The vendored default rules: upstream text with only the kept global paths."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"version {version!r} is not of the form X.Y.Z")
    head, _, tail = split_default_rules(upstream)
    paths = "".join(f"    '''{pattern}''',\n" for pattern in KEPT_GLOBAL_PATHS)
    vendored = f"{DEFAULT_RULES_HEADER.format(version=version)}\n{head}paths = [\n{paths}]\n{tail}"
    original, result = tomllib.loads(upstream), tomllib.loads(vendored)
    if result["rules"] != original["rules"] or result["allowlist"]["paths"] != list(
        KEPT_GLOBAL_PATHS
    ):
        raise ValueError("the vendored rules differ from upstream beyond the global paths")
    return vendored


def vendored_version(text: str) -> str:
    match = _VERSION.match(text)
    if match is None:
        raise ValueError("the vendored default rules have no version header")
    return match.group(1)


def verify_default_rules(gitleaks: str, rules: Path = DEFAULT_RULES) -> None:
    """Require the vendored default rules to be the ones embedded in the gitleaks binary.

    The file must be exactly what ``vendor_default_rules`` writes (header and the kept
    global paths), and its upstream parts must occur byte for byte in the executable,
    which embeds its default configuration as text; the check needs no version output.
    """
    executable = shutil.which(gitleaks)
    if executable is None:
        raise SetupError(f"gitleaks executable not found: {gitleaks}")
    try:
        text = rules.read_text(encoding="utf-8")
        head, _, tail = split_default_rules(text)
        version = vendored_version(text)
        generated = vendor_default_rules(text, version)
        binary = Path(executable).read_bytes()
    except (OSError, ValueError) as error:
        raise SetupError(f"vendored default rules {rules.name}: {error}") from error
    if generated != text:
        raise SetupError(
            f"{rules.name}: the header or the global paths list differ from the generated "
            "file (only binary image and font formats may be skipped); regenerate it with "
            "'vendor-rules', never edit it by hand."
        )
    if head.encode() not in binary or tail.encode() not in binary:
        raise SetupError(
            f"{rules.name} does not hold the default rules embedded in {executable}. "
            f"The file names gitleaks {version}: run that version, or regenerate the file "
            "for the pinned version with 'vendor-rules'; never edit it by hand."
        )


# --- Repository configuration ---------------------------------------------------------


# Whether a file exists: tracked at HEAD, or for a commit-scoped exception in one of the
# commits it names (a revoked secret may live in a file that HEAD no longer has).
FileExists = Callable[[str, Sequence[str]], bool]


def literal_path(pattern: object) -> str | None:
    """The file that an anchored literal pattern (``^dir/file\\.txt$``) names, else None."""
    match = _LITERAL_PATH.fullmatch(pattern) if isinstance(pattern, str) else None
    return match.group(1).replace("\\.", ".") if match else None


def _allowlist_problem(allowlist: Mapping[str, Any], exists: FileExists) -> str | None:
    problem = _scope_problem(allowlist)
    if problem is not None:
        return problem
    commits = allowlist.get("commits") or []
    paths = allowlist["paths"]
    for pattern in paths if isinstance(paths, list) else [paths]:
        name = literal_path(pattern)
        if name is None:
            return f"path {pattern!r} is not an anchored literal path such as '^dir/file\\.txt$'"
        if not exists(name, commits):
            where = "in one of its commits" if commits else "at HEAD"
            return f"path {pattern!r} names no tracked file {where}"
    return None


def _scope_problem(allowlist: Mapping[str, Any]) -> str | None:
    """The rules, criteria and commits of an exception."""
    rules = allowlist.get("targetRules")
    if not rules:
        return "has no 'targetRules' (it would apply to every rule)"
    if not isinstance(rules, list) or len(rules) > MAX_TARGET_RULES:
        return f"names more than {MAX_TARGET_RULES} rules in 'targetRules'"
    if not allowlist.get("paths"):
        return "has no 'paths' (it would apply to every file)"
    criteria = [key for key in ("commits", "regexes", "stopwords") if allowlist.get(key)]
    if criteria and str(allowlist.get("condition", "OR")).upper() != "AND":
        # With the default condition OR, each criterion alone would allow a finding.
        return f"combines 'paths' with {', '.join(criteria)} without condition = \"AND\""
    commits = allowlist.get("commits") or []
    if not isinstance(commits, list) or not all(
        isinstance(commit, str) and _COMMIT.fullmatch(commit) for commit in commits
    ):
        return "'commits' must list full commit SHAs"
    return None


def repository_files(repository: Path) -> FileExists:
    """The file check of the exceptions for the repository that holds the configuration."""
    try:
        listing = subprocess.run(
            ["git", "-C", str(repository), "ls-files", "-z", "--cached"],
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise SetupError(f"cannot run git: {error}") from error
    if listing.returncode != 0:
        raise SetupError(f"{repository} is not a git checkout")
    tracked = {os.fsdecode(name) for name in listing.stdout.split(b"\0") if name}

    def exists(path: str, commits: Sequence[str]) -> bool:
        if not commits:
            return path in tracked
        for commit in commits:
            command = ["git", "-C", str(repository), "cat-file", "-e", f"{commit}:{path}"]
            if subprocess.run(command, capture_output=True, check=False).returncode == 0:
                return True
        return False

    return exists


def default_rule_ids(rules: Path = DEFAULT_RULES) -> frozenset[str]:
    """The ids of the rules in the vendored default rules file."""
    try:
        data = tomllib.loads(rules.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise SetupError(f"vendored default rules {rules.name}: {error}") from error
    return frozenset(
        str(rule.get("id")) for rule in data.get("rules", []) if isinstance(rule, Mapping)
    )


def _table_key_problems(table: Mapping[str, Any], where: str) -> list[str]:
    """Keys of one table that gitleaks could read differently from this script."""
    allowed = CONFIG_KEYS[where]
    by_case = {name.casefold(): name for name in allowed}
    problems: list[str] = []
    for key in table:
        if key in allowed:
            continue
        if "." in key:
            problems.append(
                f"key {key!r} in {where} contains '.'; gitleaks would read it as a nested key"
            )
        elif key.casefold() in by_case:
            problems.append(
                f"key {key!r} in {where} differs only in case from {by_case[key.casefold()]!r}; "
                "gitleaks would read it as that key"
            )
        elif where == "the top level" and key == "allowlist":
            problems.append("a global [allowlist] table is not allowed")
        elif where == "rules" and key in ("allowlist", "allowlists"):
            problems.append(
                f"rule {table.get('id', '?')} has its own allowlist; exceptions belong in "
                "[[allowlists]] with targetRules and paths"
            )
        elif where == "[extend]":
            problems.append(EXTEND_ONLY_PATH)
        else:
            problems.append(
                f"unknown key {key!r} in {where}; allowed: {', '.join(sorted(allowed))}"
            )
    return problems


def _key_problems(data: Mapping[str, Any]) -> list[str]:
    """Keys and table types that the other checks rely on; checked before anything else.

    Every key must be one of CONFIG_KEYS for its table, spelled exactly; ``rules`` and
    ``allowlists`` must be arrays of tables (``[[rules]]``, ``[[allowlists]]``).
    """
    problems = _table_key_problems(data, "the top level")
    extend = data.get("extend")
    if isinstance(extend, Mapping):
        problems += _table_key_problems(extend, "[extend]")
    for name in ("rules", "allowlists"):
        tables = data.get(name, [])
        if not isinstance(tables, list) or not all(isinstance(t, Mapping) for t in tables):
            problems.append(f"{name} must be an array of tables ([[{name}]])")
            continue
        for table in tables:
            problems += _table_key_problems(table, name)
    return problems


def _config_problems(
    data: Mapping[str, Any], exists: FileExists, default_ids: Collection[str]
) -> list[str]:
    """Settings that would weaken the scan beyond narrow, reviewed exceptions.

    First the keys (``_key_problems``): only the documented keys, spelled exactly, so that
    the checks below see what gitleaks applies. Every exception names at most
    MAX_TARGET_RULES rules and single files as anchored literal paths that exist in the
    repository; the vendored default rules are used in full, with no rule switched off. A
    rule of this file must have an id of its own: gitleaks merges a rule with the id of a
    default rule into that rule, so a single key (a higher ``entropy``, a ``path`` or a
    ``regex`` that matches nothing) would switch the default rule off, and a second rule
    with the same id replaces the first.
    """
    problems = _key_problems(data)
    if problems:
        return problems
    extend = data.get("extend")
    if not isinstance(extend, Mapping) or set(extend) != {"path"}:
        problems.append(EXTEND_ONLY_PATH)
    elif not isinstance(extend["path"], str) or Path(extend["path"]).is_absolute():
        problems.append("[extend] path must be relative to the repository root")
    for index, allowlist in enumerate(data.get("allowlists", [])):
        problem = _allowlist_problem(allowlist, exists)
        if problem:
            problems.append(f"allowlists[{index}] {problem}")
    seen: set[str] = set()
    for rule in data.get("rules", []):
        rule_id = str(rule.get("id", "?"))
        if rule_id in default_ids:
            problems.append(
                f"rule {rule_id} has the id of a vendored default rule; gitleaks would merge "
                "both and could switch the default rule off"
            )
        elif rule_id in seen:
            problems.append(f"rule {rule_id} is defined twice; the second would replace the first")
        seen.add(rule_id)
    return problems


def resolved_config(config: Path, workdir: Path, rules: Path = DEFAULT_RULES) -> Path:
    """Write ``config`` with an absolute [extend] path into ``workdir`` and return the copy.

    gitleaks resolves [extend] path against its working directory, and the scans run in
    other directories (a copy of the worktree, temporary self-test repositories). In the
    repository configuration the path is relative to the directory of the file, which is
    the root of the repository whose files the exceptions name. The copy is refused if the
    configuration would weaken the scan (see ``_config_problems``) or extends another file
    than ``rules``, the vendored default rules that ``verify_default_rules`` checks.
    """
    try:
        text = config.read_text(encoding="utf-8")
        data = tomllib.loads(text)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise SetupError(f"configuration {config.name}: {error}") from error
    problems = _config_problems(data, repository_files(config.parent), default_rule_ids(rules))
    if problems:
        raise SetupError(f"configuration {config.name}: {'; '.join(problems)}")
    relative = data["extend"]["path"]
    base = (config.parent / relative).resolve()
    if not base.is_file():
        raise SetupError(f"configuration {config.name}: [extend] path {relative} not found")
    if base != rules.resolve():
        raise SetupError(
            f"configuration {config.name}: [extend] path must name the vendored default "
            f"rules {rules.name}, not {relative}"
        )
    matches = [match for match in _EXTEND_PATH.finditer(text) if match["path"] == relative]
    if len(matches) != 1:
        raise SetupError(
            f'configuration {config.name}: write [extend] path as path = "..." on a line of '
            "its own, without a comment"
        )
    match = matches[0]
    resolved_text = f"{text[: match.start()]}path = {json.dumps(str(base))}{text[match.end() :]}"
    expected = {**data, "extend": {"path": str(base)}}
    if tomllib.loads(resolved_text) != expected:
        raise SetupError(f"configuration {config.name}: cannot resolve [extend] path")
    resolved = workdir / "gitleaks.toml"
    resolved.write_text(resolved_text, encoding="utf-8")
    return resolved


# --- Scans -----------------------------------------------------------------------------


def gitleaks_command(
    gitleaks: str, target: str, config: Path, report: Path, ignore_dir: Path
) -> list[str]:
    """The single place for the gitleaks options of the CI scan and the self-test.

    ``history``, ``octopus`` (the octopus merges of the history) and ``worktree`` scan the
    current directory, so reported paths are relative to it; ``messages`` scans standard
    input (the commit messages).
    """
    modes = {
        "history": ["git", f"--log-opts={HISTORY_LOG_OPTS}"],
        "octopus": ["git", f"--log-opts={OCTOPUS_LOG_OPTS}"],
        "worktree": ["dir"],
        "messages": ["stdin"],
    }
    source = [] if target == "messages" else ["."]
    return [
        gitleaks,
        *modes[target],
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
        *source,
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
    gitleaks: str,
    target: str,
    source: Path,
    config: Path,
    *,
    quiet: bool = False,
    stdin: str | None = None,
) -> list[Mapping[str, Any]]:
    """Run one scan and return its findings; any gitleaks error raises SetupError."""
    with tempfile.TemporaryDirectory(prefix="gitleaks-") as workdir:
        report = Path(workdir) / "report.json"
        ignore_dir = Path(workdir) / "no-ignore-file"
        ignore_dir.mkdir()
        resolved = resolved_config(config, Path(workdir))
        command = gitleaks_command(gitleaks, target, resolved, report, ignore_dir)
        try:
            result = subprocess.run(
                command, cwd=source, input=stdin, capture_output=quiet, text=True, check=False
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


def commit_messages(repository: Path) -> tuple[str, list[tuple[int, str]]]:
    """The messages of the commits reachable from HEAD as one text for ``gitleaks stdin``.

    Returns the text and, per commit, the number of its first line and its SHA, so that a
    finding can be traced back to its commit.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(repository), *MESSAGE_LOG], capture_output=True, check=False
        )
    except OSError as error:
        raise SetupError(f"cannot run git: {error}") from error
    if result.returncode != 0:
        raise SetupError(f"git log failed in {repository}")
    lines: list[str] = []
    starts: list[tuple[int, str]] = []
    for record in result.stdout.decode("utf-8", errors="replace").split("\0"):
        commit, _, message = record.strip("\n").partition("\n")
        if commit:
            starts.append((len(lines) + 1, commit))
            lines.extend(message.splitlines() or [""])
    if not starts:
        raise SetupError(f"no commits reachable from HEAD in {repository}")
    return "".join(f"{line}\n" for line in lines), starts


def scan_messages(
    gitleaks: str, repository: Path, config: Path, *, quiet: bool = False
) -> list[Mapping[str, Any]]:
    """Scan the commit messages; each finding names its commit and the line in the message."""
    text, starts = commit_messages(repository)
    findings = run_gitleaks(gitleaks, "messages", repository, config, quiet=quiet, stdin=text)
    located: list[Mapping[str, Any]] = []
    for finding in findings:
        line = finding.get("StartLine")
        if not isinstance(line, int) or line < 1:
            raise SetupError("gitleaks reported a commit message finding without a line")
        first, commit = starts[bisect.bisect_right([start for start, _ in starts], line) - 1]
        located.append(
            {**finding, "File": MESSAGE_FILE, "Commit": commit, "StartLine": line - first + 1}
        )
    return located


def scan_history(
    gitleaks: str, repository: Path, config: Path, *, quiet: bool = False
) -> list[Mapping[str, Any]]:
    """Scan the patches and the messages of every commit reachable from HEAD."""
    if is_shallow(repository):
        raise SetupError("the checkout is shallow; the history scan needs fetch-depth: 0")
    refuse_filters(history_attributes(repository))
    refuse_lfs_pointers(history_lfs_pointers(repository))
    findings = run_gitleaks(gitleaks, "history", repository, config, quiet=quiet)
    # An octopus merge shows once per parent: one finding per rule and place.
    octopus = run_gitleaks(gitleaks, "octopus", repository, config, quiet=quiet)
    findings += {describe(finding): finding for finding in octopus}.values()
    return findings + scan_messages(gitleaks, repository, config, quiet=quiet)


def sets_filter(text: bytes) -> bool:
    """Whether a .gitattributes text may set the ``filter`` attribute.

    Any ``filter=`` on a line that is not a comment counts, also inside a pattern; git
    splits lines at LF only and skips space, tab and CR before a comment's ``#``.
    """
    return any(
        b"filter=" in line
        for line in text.split(b"\n")
        if not line.lstrip(b" \t\r").startswith(b"#")
    )


def refuse_filters(attributes: Mapping[str, bytes]) -> None:
    """Refuse the scan if a .gitattributes file sets a filter (Git LFS and others).

    git stores what the filter's clean command returns: for Git LFS a pointer file (the
    CI checkout does not fetch LFS objects), for an encrypting filter ciphertext. The
    scan would never see the content.
    """
    names = sorted(name for name, text in attributes.items() if sets_filter(text))
    if names:
        raise SetupError(
            f"filter attribute in {', '.join(names)}: git stores what the filter returns (for "
            "Git LFS a pointer file), so the scan cannot see the content; the gate allows no "
            "filters (docs/infrastructure/lieferketten-gate.md, section 3)"
        )


def is_lfs_pointer(head: bytes) -> bool:
    """Whether a file or blob that begins with ``head`` is a Git LFS pointer.

    As git-lfs: in the first LFS_POINTER_HEAD bytes, leading white space stripped, empty
    lines and extension lines (``ext-<digit>-<name> <value>``) are skipped, and the next
    line must be ``version <spec URL>`` with one of the URLs that git-lfs accepts. This
    holds for every pointer that git-lfs reads (except the empty file, which git-lfs reads
    as the pointer of the empty object and which hides nothing), also one with extension
    lines before the version line, or one followed by white space up to byte
    LFS_POINTER_HEAD and any content after it. It is a little more: blank lines and trailing
    white space after the URL count too, and the oid and size lines are not needed. Any
    other first line, such as ``version 2.0: dropped git-lfs support`` at the top of a
    changelog, is no pointer.
    """
    text = head[:LFS_POINTER_HEAD].decode("utf-8", errors="replace").lstrip()
    for line in text.split("\n"):
        if not line.strip() or _LFS_EXTENSION.match(line):
            continue
        key, _, value = line.partition(" ")
        return key == "version" and value.rstrip() in LFS_SPEC_URLS
    return False


def refuse_lfs_pointers(names: Sequence[str]) -> None:
    """Refuse the scan if a file or blob is a Git LFS pointer, whatever the attributes say.

    The content of an LFS file lies on the LFS server, which the scan never sees. A
    pointer committed with a local attributes file (``.git/info/attributes``,
    ``core.attributesFile``) leaves no trace in a ``.gitattributes`` file.
    """
    if names:
        raise SetupError(
            f"Git LFS pointer in {', '.join(names)}: the content lies on the LFS server, which "
            "the scan cannot see; the gate allows no LFS "
            "(docs/infrastructure/lieferketten-gate.md, section 3)"
        )


def history_lfs_pointers(repository: Path) -> list[str]:
    """The blobs of the commits reachable from HEAD that are Git LFS pointers."""
    paths: dict[str, str] = {}
    listing = _git_output(repository, "rev-list", "--objects", "HEAD")
    for line in os.fsdecode(listing).split("\n"):
        name, _, path = line.partition(" ")
        # A line without an object name continues a path that holds a line feed.
        if _COMMIT.fullmatch(name):
            paths[name] = path
    kinds = _git_output(
        repository,
        "cat-file",
        "--batch-check=%(objectname) %(objecttype)",
        stdin="".join(f"{name}\n" for name in paths).encode(),
    )
    blobs = [
        name
        for name, _, kind in (line.partition(" ") for line in kinds.decode().split("\n"))
        if kind == "blob"
    ]
    batch = _git_output(
        repository, "cat-file", "--batch", stdin="".join(f"{blob}\n" for blob in blobs).encode()
    )
    pointers: list[str] = []
    position = 0
    for blob in blobs:
        end = batch.find(b"\n", position)
        header = batch[position:end].decode(errors="replace").split()
        if end < 0 or len(header) != 3 or header[:2] != [blob, "blob"]:
            raise SetupError(f"unexpected git cat-file output for blob {blob[:12]}")
        size = int(header[2])
        start = end + 1
        if is_lfs_pointer(batch[start : start + min(size, LFS_POINTER_HEAD)]):
            pointers.append(f"{paths[blob]} (blob {blob[:12]})")
        # The content is followed by a line feed.
        position = start + size + 1
    return pointers


def _git_output(repository: Path, *args: str, stdin: bytes | None = None) -> bytes:
    try:
        result = subprocess.run(
            ["git", "-C", str(repository), *args], input=stdin, capture_output=True, check=False
        )
    except OSError as error:
        raise SetupError(f"cannot run git: {error}") from error
    if result.returncode != 0:
        raise SetupError(f"git {args[0]} failed in {repository}")
    return result.stdout


def history_attributes(repository: Path) -> dict[str, bytes]:
    """Every version of a .gitattributes file in the history, by path and blob."""
    blobs: dict[str, str] = {}
    for line in os.fsdecode(_git_output(repository, *ATTRIBUTES_LOG)).splitlines():
        if not line.startswith(":"):
            continue
        status, _, path = line.partition("\t")
        fields = status.split()
        if len(fields) != 5:
            raise SetupError(f"unexpected git log output for {ATTRIBUTES} files")
        # ":<old mode> <new mode> <old blob> <new blob> <status>"; a deleted file has no
        # new blob, a submodule no file content.
        if not _NO_BLOB.fullmatch(fields[3]) and fields[1] != "160000":
            blobs.setdefault(fields[3], path)
    return {
        f"{path} (blob {blob[:12]})": _git_output(repository, "cat-file", "blob", blob)
        for blob, path in blobs.items()
    }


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


def _head(path: Path) -> bytes:
    """The first bytes of a file, as many as git-lfs reads to find a pointer."""
    try:
        with path.open("rb") as handle:
            return handle.read(LFS_POINTER_HEAD)
    except OSError as error:
        raise SetupError(f"cannot read {path.name} for the scan: {error}") from error


def scan_worktree(
    gitleaks: str, repository: Path, config: Path, *, quiet: bool = False
) -> list[Mapping[str, Any]]:
    """Scan a copy of the files that can reach the repository; paths stay relative."""
    with tempfile.TemporaryDirectory(prefix="secret-scan-worktree-") as workdir:
        copy = Path(workdir)
        count = copy_worktree(repository, copy)
        refuse_filters(
            {
                path.relative_to(copy).as_posix(): path.read_bytes()
                for path in copy.rglob(ATTRIBUTES)
                if path.is_file()
            }
        )
        refuse_lfs_pointers(
            [
                path.relative_to(copy).as_posix()
                for path in sorted(copy.rglob("*"))
                if path.is_file() and is_lfs_pointer(_head(path))
            ]
        )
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
        findings = scan_history(gitleaks, source, config)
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


def fake_lockfile(credential: str) -> str:
    """An npm lockfile whose ``resolved`` URL carries registry credentials."""
    package = "node_modules/left-pad"
    document = {
        "name": "selftest",
        "lockfileVersion": 3,
        "packages": {
            package: {
                "version": "1.3.0",
                "resolved": f"https://ci:{credential}@registry.example.test/left-pad-1.3.0.tgz",
            }
        },
    }
    return json.dumps(document, indent=2) + "\n"


def fake_svg(token: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg"><!-- deploy token {token} --></svg>\n'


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


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _found(findings: Sequence[Mapping[str, Any]]) -> set[tuple[str, str]]:
    return {(str(finding.get("RuleID")), str(finding.get("File"))) for finding in findings}


def _expect(
    label: str, findings: Sequence[Mapping[str, Any]], expected: set[tuple[str, str]]
) -> bool:
    found = _found(findings)
    missing = expected - found
    if not missing:
        print(f"  ok: {label}: reported ({len(expected)} planted)")
        return True
    names = ", ".join(f"{rule} in {path}" for rule, path in sorted(missing))
    print(f"  FAILED: {label}: not reported: {names} (reported: {sorted(found)})")
    return False


def _plant_worktree(repository: Path) -> set[tuple[str, str]]:
    """Fake secrets in the working tree; returns the expected (rule, file) findings."""
    repository.mkdir(parents=True)
    _git(repository, "init", "-q")
    # An ignore pattern must not hide a tracked file.
    _write(repository / ".gitignore", "*.env\n")
    _write(repository / "config/settings.env", f"GITHUB_TOKEN={fake_github_token()}\n")
    # Lockfiles and SVG files are skipped by the default allowlist of gitleaks, not here.
    _write(repository / "web/package-lock.json", fake_lockfile(fake_github_token()))
    _write(repository / "web/public/logo.svg", fake_svg(fake_github_token()))
    tracked = ["config/settings.env", "web/package-lock.json", "web/public/logo.svg"]
    _git(repository, "add", "--force", ".gitignore", *tracked)
    # A new file counts before it is added, and the inline allow comment must not hide
    # the key: the scan ignores such comments.
    _write(repository / "app/client.py", f'API_KEY = "{fake_gateway_key()}"  # gitleaks:allow\n')
    return {("github-pat", path) for path in tracked} | {("gateway-ai-api-key", "app/client.py")}


def _plant_history(repository: Path) -> set[tuple[str, str]]:
    """Fake secrets that later commits delete, one added by a merge commit only.

    Also one added by an octopus merge only (git log --diff-merges=remerge skips such a
    merge), a secret in a path that ``.gitattributes`` later marks ``-diff`` (git log then
    prints "Binary files differ" unless --text is given), one in a text file with a NUL
    byte (binary for git) and one in a commit message.
    """
    repository.mkdir(parents=True)
    _git(repository, "init", "-q")
    _write(repository / "README.txt", "Self-test repository.\n")
    _write(
        repository / "deploy.env",
        f"GITHUB_TOKEN={fake_github_token()}\nGATEWAY_KEY={fake_gateway_key()}\n",
    )
    _write(repository / "package-lock.json", fake_lockfile(fake_gateway_key()))
    _git(repository, "add", "README.txt", "deploy.env", "package-lock.json")
    _git(repository, "commit", "-q", "-m", "add deployment settings")
    _git(repository, "rm", "-q", "deploy.env", "package-lock.json")
    _git(repository, "commit", "-q", "-m", "remove deployment settings")
    # A merge that adds a file beyond the automatic merge ("evil merge").
    _git(repository, "checkout", "-q", "-b", "feature")
    _write(repository / "feature.txt", "Feature branch.\n")
    _git(repository, "add", "feature.txt")
    _git(repository, "commit", "-q", "-m", "add feature")
    _git(repository, "checkout", "-q", "main")
    _write(repository / "main.txt", "Main branch.\n")
    _git(repository, "add", "main.txt")
    _git(repository, "commit", "-q", "-m", "add main")
    _git(repository, "merge", "-q", "--no-commit", "feature")
    _write(repository / "merge-notes.txt", f"token: {fake_github_token()}\n")
    _git(repository, "add", "merge-notes.txt")
    _git(repository, "commit", "-q", "-m", "merge feature")
    _git(repository, "rm", "-q", "merge-notes.txt")
    _git(repository, "commit", "-q", "-m", "remove merge notes")
    # An octopus merge (three parents) that adds a file beyond the automatic merge.
    for branch in ("left", "right"):
        _git(repository, "checkout", "-q", "-b", branch, "main")
        _write(repository / f"{branch}.txt", f"Branch {branch}.\n")
        _git(repository, "add", f"{branch}.txt")
        _git(repository, "commit", "-q", "-m", f"add {branch}")
    _git(repository, "checkout", "-q", "main")
    _git(repository, "merge", "-q", "--no-commit", "left", "right")
    _write(repository / "octopus-notes.txt", f"token: {fake_github_token()}\n")
    _git(repository, "add", "octopus-notes.txt")
    _git(repository, "commit", "-q", "-m", "merge left and right")
    _git(repository, "rm", "-q", "octopus-notes.txt")
    _git(repository, "commit", "-q", "-m", "remove octopus notes")
    _write(repository / "ops/notes.txt", f"rotation token {fake_github_token()}\n")
    (repository / "data").mkdir()
    (repository / "data/sample.dat").write_bytes(
        b"header\0\n" + f"GITHUB_TOKEN={fake_github_token()}\n".encode()
    )
    _git(repository, "add", "ops/notes.txt", "data/sample.dat")
    _git(repository, "commit", "-q", "-m", "add operations notes and sample data")
    _git(repository, "rm", "-q", "ops/notes.txt", "data/sample.dat")
    _git(repository, "commit", "-q", "-m", "remove operations notes and sample data")
    # Attributes apply to the whole history: the notes would show as a binary diff.
    _write(repository / ".gitattributes", "ops/** -diff\n")
    _git(repository, "add", ".gitattributes")
    _git(repository, "commit", "-q", "-m", f"mark operations notes\n\ndeploy {fake_github_token()}")
    return {
        ("github-pat", "deploy.env"),
        ("gateway-ai-api-key", "deploy.env"),
        ("gateway-ai-api-key", "package-lock.json"),
        ("github-pat", "merge-notes.txt"),
        ("github-pat", "octopus-notes.txt"),
        ("github-pat", "ops/notes.txt"),
        ("github-pat", "data/sample.dat"),
        ("github-pat", MESSAGE_FILE),
    }


def selftest(gitleaks: str, config: Path = CONFIG) -> int:
    print("Secret scan self-test (fake secrets generated at runtime, values never printed):")
    ok = True
    with tempfile.TemporaryDirectory(prefix="secret-selftest-") as workdir:
        planted = Path(workdir) / "planted"
        expected = _plant_worktree(planted)
        findings = scan_worktree(gitleaks, planted, config, quiet=True)
        ok &= _expect(
            "working tree (tracked file under an ignore pattern, lockfile, SVG, new file)",
            findings,
            expected,
        )

        repository = Path(workdir) / "repository"
        expected = _plant_history(repository)
        findings = scan_history(gitleaks, repository, config, quiet=True)
        ok &= _expect(
            "history (secrets removed in later commits, lockfile, merge commit, octopus "
            "merge, path marked -diff in .gitattributes, file with a NUL byte, commit message)",
            findings,
            expected,
        )

        findings = scan_worktree(gitleaks, repository, config, quiet=True)
        if findings:
            print(
                f"  FAILED: cleaned working tree: unexpected findings: {sorted(_found(findings))}"
            )
            ok = False
        else:
            print("  ok: cleaned working tree: no findings")
    print("Secret scan self-test passed." if ok else "Secret scan self-test FAILED.")
    return 0 if ok else 1


# --- Command line ---------------------------------------------------------------------


def write_vendored_rules(upstream: Path, version: str, output: Path = DEFAULT_RULES) -> int:
    try:
        text = vendor_default_rules(upstream.read_text(encoding="utf-8"), version)
    except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
        print(f"Cannot vendor the default rules: {error}")
        return 2
    output.write_text(text, encoding="utf-8")
    print(f"Wrote {output.relative_to(REPO_ROOT) if output.is_relative_to(REPO_ROOT) else output}.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--gitleaks", default="gitleaks", help="gitleaks executable")
    sub = parser.add_subparsers(dest="command", required=True)
    scan_parser = sub.add_parser("scan", help="scan this repository")
    scan_parser.add_argument("--target", choices=TARGETS, required=True)
    sub.add_parser("selftest", help="prove that planted fake secrets are reported")
    vendor = sub.add_parser("vendor-rules", help="write the vendored default rules")
    vendor.add_argument("--upstream", type=Path, required=True, help="config/gitleaks.toml")
    vendor.add_argument("--version", required=True, help="gitleaks version, X.Y.Z")
    args = parser.parse_args(argv)
    if args.command == "vendor-rules":
        return write_vendored_rules(args.upstream, args.version)
    try:
        verify_default_rules(args.gitleaks)
        if args.command == "scan":
            return scan(args.gitleaks, args.target)
        return selftest(args.gitleaks)
    except SetupError as error:
        print(f"Secret scan could not run: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
