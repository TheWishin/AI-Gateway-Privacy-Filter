"""SAST gate (SEC-01): suppression check, the rule selection of the SAST job and the ruff
settings that can switch the security rules off.

The Python snippets are synthetic and only parsed, never run.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from tests.unit.supply_chain.support import REPO_ROOT, load_script

suppressions = load_script("check_sast_suppressions")
selftest = load_script("supply_chain_selftest")

WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PYPROJECT = REPO_ROOT / "pyproject.toml"
# The per-file ignores of security rules ([tool.ruff.lint.per-file-ignores] in
# pyproject.toml, as ruff resolves them) and the paths that ruff skips. The command line
# selection of the SAST job replaces "select" and "ignore" of the configuration, but not
# these: an entry such as "apps/gateway/src/gateway/api/**" = ["S"], or ["PGH001"], which
# ruff redirects to S307, would switch rules off there, and the self-test plants findings
# under one path per area only. A change here is a sensitive change (engineering handbook
# 9.3).
SECURITY_PER_FILE_IGNORES = {
    "**/tests/**": ["S101", "S105", "S106"],
    "tests/**": ["S101", "S105", "S106"],
    "scripts/**": ["S603", "S607"],
}
EXTEND_EXCLUDE = ["spikes", "apps/web", "docs"]
# Settings that would exclude, restrict or tune what ruff checks; none is set. "extension"
# maps file types to languages: { ipynb = "markdown" } leaves every notebook unchecked.
ABSENT_RUFF_SETTINGS = (
    "exclude",
    "include",
    "extend",
    "extension",
    "per-file-ignores",
    "extend-per-file-ignores",
    "flake8-bandit",
)
ABSENT_LINT_SETTINGS = ("exclude", "extend-per-file-ignores", "flake8-bandit")


def problems(source: str) -> list[str]:
    return list(suppressions.check_text("probe.py", source))


class TestLineSuppressions:
    @pytest.mark.parametrize(
        "comment",
        [
            "# noqa: S324 - cache key only, no security use",
            "# noqa: S324: cache key only, no security use",
            "# NOQA:S324 - cache key only, no security use",
            "# noqa: E501, S324 - cache key only, no security use",
            "# noqa: S105 S106 - recognizer ids, not secrets",
            "# type: ignore[misc]  # noqa: S324 - cache key only, no security use",
        ],
    )
    def test_security_suppression_with_reason_passes(self, comment: str) -> None:
        assert problems(f"digest = make_digest(data)  {comment}\n") == []

    @pytest.mark.parametrize(
        "comment",
        [
            "# noqa: S324",
            "# noqa: S324 -",
            "# noqa: S324 - md5",
            "# noqa: S324 cache key only, no security use",
            "# noqa: E501, S324",
            "# noqa: S105 S106",
        ],
    )
    def test_security_suppression_without_reason_fails(self, comment: str) -> None:
        (problem,) = problems(f"digest = make_digest(data)  {comment}\n")
        assert problem.startswith("probe.py:1: suppression of S")
        assert "without a reason" in problem

    @pytest.mark.parametrize("comment", ["# noqa: E501", "# noqa: SIM102, PLR0913", "# noqa"])
    def test_other_rules_are_not_checked(self, comment: str) -> None:
        # A blanket noqa is refused by ruff itself (PGH004 in the SAST job).
        assert problems(f"value = compute(data)  {comment}\n") == []

    def test_text_in_strings_does_not_count(self) -> None:
        source = 'HELP = "write # noqa: S324 to silence the rule"\nOTHER = "# ruff: noqa"\n'
        assert problems(source) == []

    def test_the_problem_names_line_and_rule_but_not_the_comment(self) -> None:
        source = "a = 1\nb = run(cmd)  # noqa: S602 x\n"
        assert problems(source) == [
            'probe.py:2: suppression of S602 without a reason; write "# noqa: S602 - '
            '<reason of at least 10 characters>"'
        ]

    @pytest.mark.parametrize(
        ("comment", "rules"),
        [
            # ruff honours the codes it redirects to a security rule.
            ("# noqa: PGH001", "PGH001 (S307)"),
            ("# noqa: E501, RUF035", "RUF035 (S704)"),
            # ruff honours a line suppression after a misplaced file-level one.
            ("# ruff: noqa: E501 # noqa: S307", "S307"),
            ("# see notes # noqa: S307", "S307"),
        ],
    )
    def test_every_honoured_suppression_needs_a_reason(self, comment: str, rules: str) -> None:
        (problem,) = problems(f"value = compute(data)  {comment}\n")
        assert problem.startswith(f"probe.py:1: suppression of {rules} without a reason;")

    def test_redirected_code_with_reason_passes(self) -> None:
        assert problems("value = eval(e)  # noqa: PGH001 - literal from the test table\n") == []


class TestFileSuppressions:
    @pytest.mark.parametrize(
        ("comment", "rules"),
        [
            ("# ruff: noqa: S101", "S101"),
            ("# ruff: noqa: E501, S603", "S603"),
            ("# ruff: noqa", "all rules"),
            ("# flake8: noqa", "all rules"),
            ("# ruff: noqa: PGH001", "PGH001 (S307)"),
        ],
    )
    def test_file_level_security_or_blanket_suppression_fails(
        self, comment: str, rules: str
    ) -> None:
        (problem,) = problems(f"{comment}\nvalue = 1\n")
        assert problem.startswith(f"probe.py:1: file-level suppression of {rules};")

    @pytest.mark.parametrize("comment", ["# ruff: noqa: E501", "# flake8: noqa: E501, F401"])
    def test_file_level_suppression_of_other_rules_passes(self, comment: str) -> None:
        assert problems(f"{comment}\nvalue = 1\n") == []


class TestFiles:
    def test_unreadable_source_is_a_problem(self) -> None:
        (problem,) = problems('text = """not closed\n')
        assert problem.startswith("probe.py: cannot read the comments")

    def test_explicit_paths_replace_the_default_scope(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        clean = tmp_path / "clean.py"
        clean.write_text("value = compute()  # noqa: S311 - jitter only, not a secret\n")
        planted = tmp_path / "planted.py"
        planted.write_text("value = compute()  # noqa: S311\n")
        assert suppressions.main([str(clean)]) == 0
        assert suppressions.main([str(clean), str(planted)]) == 1
        output = capsys.readouterr().out
        assert "planted.py:1: suppression of S311 without a reason" in output
        assert "clean.py:" not in output

    def test_repository_passes(self) -> None:
        assert suppressions.main([]) == 0

    def test_stubs_and_notebooks_are_in_scope_like_for_ruff(self) -> None:
        assert suppressions.PATTERNS == ("*.py", "*.pyi", "*.ipynb")
        assert suppressions.check_file("stub.pyi", "def f() -> int: ...  # noqa: S307\n") == [
            'stub.pyi:1: suppression of S307 without a reason; write "# noqa: S307 - '
            '<reason of at least 10 characters>"'
        ]


def notebook(*cells: tuple[str, list[str] | str]) -> str:
    return json.dumps(
        {
            "cells": [{"cell_type": kind, "metadata": {}, "source": src} for kind, src in cells],
            "metadata": {},
            "nbformat": 4,
            "nbformat_minor": 5,
        }
    )


class TestNotebooks:
    def test_code_cells_are_checked_with_cell_and_line(self) -> None:
        text = notebook(
            ("markdown", ["Text with # noqa: S307 is no code\n"]),
            ("code", ["%matplotlib inline\n", "!pip list\n", "value = eval(e)  # noqa: S307\n"]),
            ("code", "token = 'name'  # noqa: S105 - field name, not a secret\n"),
            ("code", ["# ruff: noqa: S602\n"]),
        )
        assert [
            problem.split(": ", 1)[0] for problem in suppressions.check_file("n.ipynb", text)
        ] == [
            "n.ipynb[code cell 1]:3",
            "n.ipynb[code cell 3]:1",
        ]

    def test_ipython_lines_do_not_break_the_check(self) -> None:
        text = notebook(("code", ["!ls -la\n", "%%time\n", "value = 1\n"]))
        assert suppressions.check_file("n.ipynb", text) == []

    @pytest.mark.parametrize(
        ("lines", "line"),
        [
            # A % operator or != at the start of a continuation line is Python for IPython
            # and ruff, and ruff honours the noqa there.
            (["value = (\n", "    '%s'\n", "    % eval(e)  # noqa: S307\n", ")\n"], 3),
            (["same = (\n", "    left\n", "    != eval(e)  # noqa: S307\n", ")\n"], 3),
            (["value = text \\\n", "    % eval(e)  # noqa: S307\n"], 2),
            (
                [
                    "if ready:\n",
                    "    !echo start\n",
                    "    value = (1\n",
                    "    % eval(e))  # noqa: S307\n",
                ],
                4,
            ),
        ],
    )
    def test_continuation_lines_are_python(self, lines: list[str], line: int) -> None:
        (problem,) = suppressions.check_file("n.ipynb", notebook(("code", lines)))
        assert problem.startswith(f"n.ipynb[code cell 1]:{line}: suppression of S307 without")

    @pytest.mark.parametrize(
        ("source", "line"),
        [
            # str.splitlines() splits at a form feed, U+2028 and U+0085; ruff does not, so
            # the text after one belongs to the line with the noqa comment.
            ("value = eval(e)\x0c% 1  # noqa: S307\n", 1),
            ("value = eval(e)  # see %# noqa: S307\n", 1),
            ("value = eval(e)  # see\u0085!# noqa: S307\n", 1),
            ("x = 1\rvalue = eval(e)  # noqa: S307\r", 2),
            # After '=' or as an autocall, IPython syntax opens a string for Python's
            # tokenizer, not for ruff, which honours the noqa comment on the next line.
            (['x = %time """\n', "value = eval(e)  # noqa: S307\n", 'y = %time """\n'], 2),
            (["x = !echo '''\n", "value = eval(e)  # noqa: S307\n", "y = !echo '''\n"], 2),
            (['/print """\n', "value = eval(e)  # noqa: S307\n", '/print """\n'], 2),
        ],
    )
    def test_ipython_syntax_and_line_separators_hide_no_suppression(
        self, source: list[str] | str, line: int
    ) -> None:
        (problem,) = suppressions.check_file("n.ipynb", notebook(("code", source)))
        assert problem.startswith(f"n.ipynb[code cell 1]:{line}: suppression of S307 without")

    def test_every_line_of_a_cell_counts_also_magics_and_strings(self) -> None:
        # More than ruff honours: ruff leaves a magic line out, and a string is no comment.
        text = notebook(
            (
                "code",
                [
                    "%time total = sum(value)  # noqa: S307\n",
                    'HELP = "write # noqa: S324 to silence the rule"\n',
                    "value = 1\n",
                ],
            )
        )
        assert [
            problem.split(": ", 1)[0] for problem in suppressions.check_file("n.ipynb", text)
        ] == ["n.ipynb[code cell 1]:1", "n.ipynb[code cell 1]:2"]

    @pytest.mark.parametrize("text", ["not json", "[]", '{"cells": {}}'])
    def test_unreadable_notebook_is_a_problem(self, text: str) -> None:
        (problem,) = suppressions.check_file("n.ipynb", text)
        assert problem.startswith("n.ipynb: cannot read the notebook")


class TestWorkflow:
    def test_sast_job_runs_ruff_with_the_selection_of_the_selftest(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        assert f"ruff check --select {selftest.RUFF_SELECT} ." in workflow
        assert "python3 scripts/check_sast_suppressions.py" in workflow
        assert "scripts/supply_chain_selftest.py sast" in workflow

    def test_probe_paths_cover_every_python_source_root(self) -> None:
        roots = {Path(path).parts[0] for path in selftest.RUFF_PROBE_PATHS}
        assert roots == {"apps", "packages", "tools", "scripts", "tests"}
        for path in selftest.RUFF_PROBE_PATHS:
            assert (REPO_ROOT / path).parent.is_dir(), path
            assert not (REPO_ROOT / path).exists(), path


def ruff_settings() -> dict[str, Any]:
    settings = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["ruff"]
    assert isinstance(settings, dict)
    return settings


def run_ruff(*arguments: str) -> str:
    """The output of the repository's ruff for ``arguments``, run in the repository root."""
    return subprocess.run(  # noqa: S603 - fixed ruff command of the dev environment, no shell
        [sys.executable, "-m", "ruff", *arguments],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def resolved_settings(*selection: str) -> str:
    """The settings that ruff resolves for the repository's files (``--show-settings``).

    Rule codes appear as ruff resolves them: a redirected code such as PGH001 shows as the
    security rule it names (S307), and ALL as every rule.
    """
    return run_ruff("check", *selection, "--show-settings", "scripts/check_sast_suppressions.py")


def _section(settings: str, name: str, closing: str) -> str:
    start = settings.index(f"\n{name} = ") + len(name) + 4
    return settings[start : settings.index(f"\n{closing}\n", start)]


def _codes(text: str) -> list[str]:
    """The rule codes in ruff's notation "name (CODE)"."""
    return re.findall(r"\(([A-Z]+[0-9]+)\)", text)


def enabled_rules(settings: str) -> set[str]:
    return set(_codes(_section(settings, "linter.rules.enabled", "]")))


def per_file_ignores(settings: str) -> dict[tuple[str, bool], list[str]]:
    """The resolved per-file ignores by (pattern, negated)."""
    entries: dict[tuple[str, bool], list[str]] = {}
    if "\nlinter.per_file_ignores = {}\n" in settings:
        return entries
    for entry in _section(settings, "linter.per_file_ignores", "}").split("absolute_matcher = ")[
        1:
    ]:
        pattern = re.search(r'^basename_matcher = "(.*)"$', entry, re.M)
        negated = re.search(r"^negated = (true|false)$", entry, re.M)
        assert pattern is not None and negated is not None, entry
        entries[(pattern[1], negated[1] == "true")] = _codes(entry)
    return entries


def stable_security_rules() -> set[str]:
    """Every stable rule of the group S in the pinned ruff."""
    rules = json.loads(run_ruff("rule", "--all", "--output-format", "json"))
    return {
        rule["code"]
        for rule in rules
        if rule["linter"] == "flake8-bandit" and "Stable" in rule["status"]
    }


def documented_exclusion(name: str) -> bool:
    """Whether an entry of EXTEND_EXCLUDE covers the file ``name`` (relative, POSIX).

    As for ruff, an entry without a slash names a directory at any depth, one with a slash
    a path from the repository root.
    """
    directories = PurePosixPath(name).parts[:-1]
    return any(
        name.startswith(f"{entry}/") if "/" in entry else entry in directories
        for entry in EXTEND_EXCLUDE
    )


# The ruff runs that apply the security rules: the SAST job (its own selection) and the
# project lint of the python job (the selection of pyproject.toml).
RUFF_RUNS = {"SAST job": ("--select", selftest.RUFF_SELECT), "project lint": ()}


class TestRuffConfiguration:
    """Ask ruff for the settings it resolves; a pattern over the configured codes would miss
    a redirected code ("PGH001" switches S307 off) or a selector such as "ALL"."""

    def test_security_rules_are_ignored_only_where_documented(self) -> None:
        expected = {
            (pattern, False): sorted(codes) for pattern, codes in SECURITY_PER_FILE_IGNORES.items()
        }
        for run, selection in RUFF_RUNS.items():
            ignored = {
                key: sorted(code for code in codes if suppressions.SECURITY_CODE.fullmatch(code))
                for key, codes in per_file_ignores(resolved_settings(*selection)).items()
            }
            assert {key: codes for key, codes in ignored.items() if codes} == expected, run

    def test_every_security_rule_is_enabled(self) -> None:
        stable = stable_security_rules()
        assert len(stable) > 50
        for run, selection in RUFF_RUNS.items():
            missing = stable - enabled_rules(resolved_settings(*selection))
            assert missing == set(), run
        assert "PGH004" in enabled_rules(resolved_settings(*RUFF_RUNS["SAST job"]))

    def test_ruff_maps_no_file_type_to_another_language(self) -> None:
        for run, selection in RUFF_RUNS.items():
            assert "\nlinter.extension = ExtensionMapping({})\n" in resolved_settings(*selection), (
                run
            )

    def test_security_aliases_are_the_redirects_of_ruff(self) -> None:
        # The codes that check_sast_suppressions.py treats as their security rule: in ruff
        # 0.17.6 the only selectors outside the group S that enable an S rule (checked once
        # against every code in ruff's redirect table, 16.12.2026).
        assert suppressions.SECURITY_ALIASES == {"PGH001": "S307", "RUF035": "S704"}
        for alias, rule in suppressions.SECURITY_ALIASES.items():
            assert enabled_rules(resolved_settings("--isolated", "--select", alias)) == {rule}

    def test_project_lint_reports_redirected_codes_in_noqa_comments(self) -> None:
        # RUF101 reports a redirected code such as PGH001 in a noqa comment, also one that
        # the suppression check does not know (for example after a ruff update).
        settings = resolved_settings(*RUFF_RUNS["project lint"])
        assert "RUF101" in enabled_rules(settings)
        assert all("RUF101" not in codes for codes in per_file_ignores(settings).values())

    def test_ruff_settings_exclude_only_the_documented_paths(self) -> None:
        ruff = ruff_settings()
        assert ruff["extend-exclude"] == EXTEND_EXCLUDE
        for key in ABSENT_RUFF_SETTINGS:
            assert key not in ruff, key
        for key in ABSENT_LINT_SETTINGS:
            assert key not in ruff["lint"], key

    def test_ruff_lists_every_python_file_outside_the_documented_exclusions(self) -> None:
        # Besides its configuration, ruff skips files that a .gitignore, an .ignore file or
        # .git/info/exclude matches, tracked files too. Ask ruff which files the command of
        # the SAST job checks.
        command = [sys.executable, "-m", "ruff", "check", "--select", selftest.RUFF_SELECT]
        listed = subprocess.run(  # noqa: S603 - fixed ruff command of the SAST job, no shell
            [*command, "--show-files", "."],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        checked = {
            Path(line).resolve().relative_to(REPO_ROOT).as_posix() for line in listed if line
        }
        # The file types of ruff's default "include".
        suffixes = tuple(pattern.removeprefix("*") for pattern in suppressions.PATTERNS)
        python = [
            name
            for name in load_script("secret_scan").worktree_files(REPO_ROOT)
            if name.endswith(suffixes) and (REPO_ROOT / name).is_file()
        ]
        skipped = [name for name in python if name not in checked]
        assert [name for name in skipped if not documented_exclusion(name)] == []

    def test_pyproject_is_the_only_ruff_configuration(self) -> None:
        # ruff uses the closest configuration of each file: a ruff.toml, a .ruff.toml or a
        # pyproject.toml with [tool.ruff] in a subdirectory would replace these settings.
        for name in load_script("secret_scan").worktree_files(REPO_ROOT):
            path = Path(name)
            assert path.name not in ("ruff.toml", ".ruff.toml"), name
            if path.name == "pyproject.toml" and name != "pyproject.toml":
                data = tomllib.loads((REPO_ROOT / name).read_text(encoding="utf-8"))
                assert "ruff" not in data.get("tool", {}), name
