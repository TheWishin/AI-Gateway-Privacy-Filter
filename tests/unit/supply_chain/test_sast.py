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
from collections.abc import Collection, Iterable
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from tests.unit.supply_chain.support import REPO_ROOT, load_script

suppressions = load_script("check_sast_suppressions")
selftest = load_script("supply_chain_selftest")
hygiene = load_script("check_repo_hygiene")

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
# Settings that change how a run behaves are not set either: "fix" (with "unsafe-fixes")
# makes the project lint rewrite findings such as RUF100 and RUF101 instead of failing,
# "fix-only" makes "ruff check" exit 0 despite findings,
# "preview" changes rules and their results, and "extend-include" adds file types whose
# suppression comments check_sast_suppressions.py does not read.
ABSENT_RUFF_SETTINGS = (
    "exclude",
    "include",
    "extend",
    "extension",
    "per-file-ignores",
    "extend-per-file-ignores",
    "flake8-bandit",
    "fix",
    "fix-only",
    "unsafe-fixes",
    "extend-include",
    "preview",
)
ABSENT_LINT_SETTINGS = ("exclude", "extend-per-file-ignores", "flake8-bandit", "preview")
# The same settings as ruff resolves them (--show-settings), one line each.
RESOLVED_RUN_SETTINGS = (
    "fix = false",
    "fix_only = false",
    "unsafe_fixes = hint",
    "file_resolver.extend_include = []",
    "linter.preview = disabled",
)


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
            "# noqa: S105,S106 - recognizer ids, not secrets",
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
            "# noqa: S105, S106",
        ],
    )
    def test_security_suppression_without_reason_fails(self, comment: str) -> None:
        (problem,) = problems(f"digest = make_digest(data)  {comment}\n")
        assert problem.startswith("probe.py:1: suppression of S")
        assert "without a reason" in problem

    @pytest.mark.parametrize("comment", ["# noqa: E501", "# noqa: SIM102, PLR0913"])
    def test_other_rules_are_not_checked(self, comment: str) -> None:
        assert problems(f"value = compute(data)  {comment}\n") == []

    @pytest.mark.parametrize(
        "comment",
        ["# noqa", "# NOQA", "#noqa", "# noqa see above", "# see notes # noqa", "# noqa:"],
    )
    def test_blanket_suppression_fails_whatever_the_configuration(self, comment: str) -> None:
        # ruff reports a blanket noqa only while PGH004 is on; a per-file ignore of PGH004
        # (third review of 8299e34) would let it silence every rule of the line.
        (problem,) = problems(f"value = compute(data)  {comment}\n")
        assert problem.startswith("probe.py:1: blanket suppression without rule codes;")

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
            # PGH004 off for the file lets a blanket noqa there silence the S rules.
            ("# ruff: noqa: PGH004", "PGH004"),
            ("# ruff: noqa: E501, PGH0", "PGH0"),
            ("# ruff: noqa: S6", "S6"),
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


# Code lists that ruff 0.17.6 reads past a space (a plain delimiter, no warning), an empty
# item or a joined code (the last two with a mere warning) and honours (fourth review of
# 67f5a4e); refused whatever the codes.
IRREGULAR_LISTS = [
    "T201,,S307",
    "T201S307",
    "E501S602",
    "E501 , , S307",
    "E501,\t,S307",
    "E501, ,S307",
    "E501 S307",
    "E501,,",
]


class TestIrregularCodeLists:
    @pytest.mark.parametrize("codes", IRREGULAR_LISTS[:-1])
    def test_line_level_list_that_is_not_canonical_fails(self, codes: str) -> None:
        for comment in (f"# noqa: {codes}", f"# noqa: {codes} - literal from the test table"):
            (problem,) = problems(f"value = eval(command)  {comment}\n")
            assert problem.startswith("probe.py:1: suppression with a code list that is not")

    @pytest.mark.parametrize("codes", IRREGULAR_LISTS[:-1])
    @pytest.mark.parametrize("tool", ["ruff", "flake8", "RUFF"])
    def test_file_level_list_that_is_not_canonical_fails(self, codes: str, tool: str) -> None:
        (problem,) = problems(f"# {tool}: noqa: {codes}\nvalue = 1\n")
        assert problem.startswith("probe.py:1: file-level suppression with a code list that")

    def test_list_in_a_notebook_cell_fails(self) -> None:
        text = notebook(
            ("code", ["value = eval(expression)  # noqa: E501,,S307\n"]),
            ("code", ["# ruff: noqa: E501S602\n", "run(command, shell=True)\n"]),
            ("code", ["# flake8: noqa: E501,,S307\n"]),
        )
        assert [
            problem.split(": ", 1)[0] for problem in suppressions.check_file("n.ipynb", text)
        ] == ["n.ipynb[code cell 1]:1", "n.ipynb[code cell 2]:1", "n.ipynb[code cell 3]:1"]

    @pytest.mark.parametrize("comment", ["# noqa: E501, F401", "# noqa: E501 ,F401", "# noqa:E501"])
    def test_canonical_list_of_other_rules_passes(self, comment: str) -> None:
        assert problems(f"value = compute(data)  {comment}\n") == []
        assert problems(f"{comment.replace('noqa', 'ruff: noqa')}\nvalue = 1\n") == []


# The suppressions in ruff's own syntax, as ruff 0.17.6 honours them (checked with the
# locked ruff, 16.12.2026): a range from a disable comment to an enable comment (an
# unmatched disable lasts to the end of the file), and an ignore comment for its line or,
# on a line of its own, for the next line. Built from parts, so that no line here is one.
def ruff_comment(kind: str, codes: str) -> str:
    return "# ruff" + f": {kind}[{codes}]"


class TestRuffSuppressions:
    def test_matched_range_of_security_rules_fails(self) -> None:
        # The probe of the third review of 8299e34: ruff, the project lint and the self-test
        # passed, S602 and S307 were silenced in the whole module.
        source = "\n".join(
            [
                ruff_comment("disable", "S602, S307"),
                "import subprocess",
                "subprocess.run(command, shell=True, check=True)",
                "value = eval(command)",
                ruff_comment("enable", "S602, S307"),
                "",
            ]
        )
        assert [problem.split(": ruff: ")[0] for problem in problems(source)] == [
            "probe.py:1",
            "probe.py:5",
        ]
        assert "disable suppression of S602, S307;" in problems(source)[0]

    @pytest.mark.parametrize(
        ("comment", "rules"),
        [
            # An unmatched disable lasts to the end of the file.
            (ruff_comment("disable", "S602"), "S602"),
            (ruff_comment("enable", "S307"), "S307"),
            (ruff_comment("disable", "PGH001, E501"), "PGH001 (S307)"),
            (ruff_comment("disable", "RUF035"), "RUF035 (S704)"),
            (ruff_comment("disable", "PGH004"), "PGH004"),
            # Prefixes and ALL: ruff 0.17.6 ignores them, a later version might not.
            (ruff_comment("disable", "S"), "S"),
            (ruff_comment("disable", "PGH"), "PGH"),
            (ruff_comment("disable", "ALL"), "ALL"),
            (ruff_comment("disable", ""), "all rules"),
            ("# ruff" + ": disable", "all rules"),
            # Spellings: ruff honours any spacing; the check also reads any case and
            # comments after other text.
            ("#ruff" + ":disable[S602,S307]", "S602, S307"),
            ("#  ruff" + " :  disable [ S602 ]", "S602"),
            ("# RUFF" + ": DISABLE[s602]", "S602"),
            ("# see notes " + ruff_comment("disable", "S602"), "S602"),
        ],
    )
    def test_range_suppression_of_a_protected_rule_fails(self, comment: str, rules: str) -> None:
        (problem,) = problems(f"{comment}\nvalue = compute(data)\n")
        assert problem.startswith("probe.py:1: ruff: ")
        assert f"suppression of {rules};" in problem

    @pytest.mark.parametrize(
        "source",
        [
            f"value = run(command)  {ruff_comment('ignore', 'S602')}\n",
            f"value = run(command)  {ruff_comment('ignore', 'S602')} - fixed command, no shell\n",
            f"{ruff_comment('ignore', 'S602')}\nvalue = run(command)\n",
            f"value = eval(command)  # see {ruff_comment('ignore', 'PGH001')}\n",
        ],
    )
    def test_ignore_comment_of_a_security_rule_fails(self, source: str) -> None:
        # ruff honours each of these; a security rule takes a noqa comment with a reason.
        (problem,) = problems(source)
        assert ": ruff: ignore suppression of " in problem

    @pytest.mark.parametrize(
        ("source", "line"),
        [
            # The probe of the fourth review of 67f5a4e: a whole module without S602 and
            # S307, from the top or the bottom of the module.
            (f"{ruff_comment('file-ignore', 'S602, S307')}\nvalue = eval(command)\n", 1),
            (f"value = eval(command)\n{ruff_comment('file-ignore', 'S602, S307')}\n", 2),
            ("#ruff" + ":file-ignore[S307]\nvalue = eval(command)\n", 1),
            (f"{ruff_comment('file-ignore', 'PGH001')}\nvalue = eval(command)\n", 1),
            ("# RUFF" + ": FILE-IGNORE[S307]\nvalue = eval(command)\n", 1),
        ],
    )
    def test_file_ignore_of_a_security_rule_fails(self, source: str, line: int) -> None:
        (problem,) = problems(source)
        assert problem.startswith(f"probe.py:{line}: ruff: file-ignore suppression of ")

    @pytest.mark.parametrize(
        "codes",
        ["suspicious-eval-usage", "E501, suspicious-eval-usage", "E501,,E502", "E501 E502", "x"],
    )
    @pytest.mark.parametrize("kind", ["ignore", "file-ignore", "disable", "enable"])
    def test_item_that_is_not_a_plain_code_fails(self, kind: str, codes: str) -> None:
        # Rule names (ruff honours them with preview), empty items and junk: fail closed.
        (problem,) = problems(f"{ruff_comment(kind, codes)}\nvalue = compute(data)\n")
        assert f"ruff: {kind} suppression with an item that is not a plain rule code;" in problem

    @pytest.mark.parametrize(
        "comment",
        [
            ruff_comment("file_ignore", "S307"),
            ruff_comment("ignore-file", "E501"),
            ruff_comment("", "S307"),
            "# ruff" + ": exempt S307",
            "# ruff" + ": silence: E501",
        ],
    )
    def test_unknown_keyword_with_codes_fails(self, comment: str) -> None:
        (problem,) = problems(f"{comment}\nvalue = compute(data)\n")
        assert problem.startswith("probe.py:1: ruff: directive with an unknown keyword")

    @pytest.mark.parametrize("comment", ["# ruff" + ": isort: skip_file", "# ruff" + ": see docs"])
    def test_unknown_keyword_without_codes_passes(self, comment: str) -> None:
        assert problems(f"{comment}\nvalue = compute(data)\n") == []

    def test_the_check_knows_every_directive_of_ruff(self) -> None:
        # RUF106 names ruff's directives with codes in brackets; a ruff update that adds
        # one fails here until the check reads it.
        text = run_ruff("rule", "RUF106")
        named = set(re.findall(r"`ruff: ([a-z-]+)`", text))
        assert named == {"ignore", "file-ignore", "disable", "enable"}
        assert named <= set(suppressions.RUFF_CODE_DIRECTIVES)

    @pytest.mark.parametrize(
        "comment",
        [
            ruff_comment("disable", "E501"),
            ruff_comment("enable", "E501, SIM102"),
            ruff_comment("ignore", "PLR0913"),
            ruff_comment("file-ignore", "E501, SIM102"),
        ],
    )
    def test_ruff_suppression_of_other_rules_passes(self, comment: str) -> None:
        assert problems(f"{comment}\nvalue = compute(data)\n") == []

    def test_ruff_suppression_in_a_notebook_cell_fails(self) -> None:
        text = notebook(
            (
                "code",
                [
                    ruff_comment("disable", "S307") + "\n",
                    "value = eval(expression)\n",
                    ruff_comment("enable", "S307") + "\n",
                ],
            ),
            ("code", ["value = eval(expression)\n", ruff_comment("file-ignore", "S307")]),
        )
        assert [
            problem.split(": ", 1)[0] for problem in suppressions.check_file("n.ipynb", text)
        ] == ["n.ipynb[code cell 1]:1", "n.ipynb[code cell 1]:3", "n.ipynb[code cell 2]:2"]

    def test_ruff_honours_the_range_and_ignore_comments(self, tmp_path: Path) -> None:
        # The premise of the tests above, asked from the locked ruff.
        planted = "import subprocess\nsubprocess.run(command, shell=True)\n"
        sources = {
            "plain.py": planted,
            "range.py": f"{ruff_comment('disable', 'S602')}\n{planted}",
            "ignore.py": planted.replace("True)", f"True)  {ruff_comment('ignore', 'S602')}"),
            "file_top.py": f"{ruff_comment('file-ignore', 'S602')}\n{planted}",
            "file_bottom.py": f"{planted}{ruff_comment('file-ignore', 'S602')}\n",
            "file_tight.py": "#ruff" + f":file-ignore[S602]\n{planted}",
        }
        # The irregular lists, on the line, for the file (ruff and flake8 spelling).
        for number, codes in enumerate(IRREGULAR_LISTS[:-2]):
            listed = codes.replace("S307", "S602").replace("T201S", "E501S")
            sources[f"line_{number}.py"] = planted.replace("True)", f"True)  # noqa: {listed}")
            sources[f"file_{number}.py"] = f"# ruff: noqa: {listed}\n{planted}"
            sources[f"flake8_{number}.py"] = f"# flake8: noqa: {listed}\n{planted}"
        for name, source in sources.items():
            (tmp_path / name).write_text(source, encoding="utf-8")
        command = [sys.executable, "-m", "ruff", "check", "--isolated", "--select", "S602"]
        result = subprocess.run(  # noqa: S603 - fixed ruff command of the dev environment
            [*command, "--output-format", "concise", *sources],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
        assert [line.split(":")[0] for line in result.stdout.splitlines() if " S602 " in line] == [
            "plain.py"
        ]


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
    """The text of the setting ``name`` up to the next line ``closing``.

    The setting must occur once: a free-text value (a path, a pattern) with a line feed
    could print a forged copy of it earlier in the text.
    """
    header = f"\n{name} = "
    assert settings.count(header) == 1, f"{name} must occur once in ruff's settings"
    start = settings.index(header) + len(header)
    return settings[start : settings.index(f"\n{closing}\n", start)]


def _codes(text: str) -> list[str]:
    """The rule codes in ruff's notation "name (CODE)"."""
    return re.findall(r"\(([A-Z]+[0-9]+)\)", text)


def enabled_rules(settings: str) -> set[str]:
    return set(_codes(_section(settings, "linter.rules.enabled", "]")))


# A key of [tool.ruff.lint.per-file-ignores] is a plain glob pattern. ruff prints it raw
# in --show-settings, so a line feed or a quote could forge or hide the entries that the
# tests read there, and a ".." segment names another directory than the pattern shows.
# No control character (category Cc: C0, DEL and C1 such as U+0085) and no line or
# paragraph separator. Braces only as a simple alternation such as {privacy,inference}.
_UNSAFE_KEY = re.compile(r'[\x00-\x1f\x7f-\x9f\u2028\u2029"\'\\]|(?:^|/)\.\.(?:/|$)')
_ALTERNATION = re.compile(r"\{[A-Za-z0-9_.*-]+(?:,[A-Za-z0-9_.*-]+)+\}")


def unsafe_per_file_ignore_keys(keys: Iterable[str]) -> list[str]:
    """The keys that are no plain glob pattern (see _UNSAFE_KEY)."""
    return [
        key
        for key in keys
        if _UNSAFE_KEY.search(key) or {"{", "}"} & set(_ALTERNATION.sub("", key))
    ]


def per_file_ignore_keys() -> list[str]:
    """The keys of [tool.ruff.lint.per-file-ignores] in pyproject.toml."""
    return list(ruff_settings()["lint"].get("per-file-ignores", {}))


def read_per_file_ignores(settings: str) -> dict[tuple[str, bool], list[str]]:
    """The per-file ignores in the text of --show-settings by (pattern, negated)."""
    entries: dict[tuple[str, bool], list[str]] = {}
    if "\nlinter.per_file_ignores = {}\n" in settings:
        assert settings.count("\nlinter.per_file_ignores = ") == 1
        return entries
    for entry in _section(settings, "linter.per_file_ignores", "}").split("absolute_matcher = ")[
        1:
    ]:
        pattern = re.search(r'^basename_matcher = "(.*)"$', entry, re.M)
        negated = re.search(r"^negated = (true|false)$", entry, re.M)
        assert pattern is not None and negated is not None, entry
        entries[(pattern[1], negated[1] == "true")] = _codes(entry)
    return entries


def per_file_ignores(settings: str, keys: Collection[str]) -> dict[tuple[str, bool], list[str]]:
    """The resolved per-file ignores by (pattern, negated), checked against ``keys``.

    ``keys`` are the keys of [tool.ruff.lint.per-file-ignores] ("!" negates). Each must be
    a plain pattern, and the entries read from ruff's text must be exactly these keys: a
    crafted key could otherwise close the block early and hide the entries after it.
    """
    assert unsafe_per_file_ignore_keys(keys) == [], unsafe_per_file_ignore_keys(keys)
    entries = read_per_file_ignores(settings)
    expected = {(key.removeprefix("!"), key.startswith("!")) for key in keys}
    assert len(entries) == len(keys)
    assert set(entries) == expected, sorted(set(entries) ^ expected)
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


# The crafted keys of the second review: a key with a quote and line feeds closes the
# block of per-file ignores early in the text of --show-settings, and the decoy sorts
# after it, so a parser that cuts at the first closing line misses it.
CRAFTED_KEYS = {
    '"\nnegated = false\ndata = [\n]\n\n{a,\n}\n/..': ["E501"],
    "zz/../apps/gateway/src/gateway/api/**": ["S307", "S602"],
}


def check_entries_are_the_keys(
    entries: dict[tuple[str, bool], list[str]], keys: Collection[str]
) -> None:
    expected = {(key.removeprefix("!"), key.startswith("!")) for key in keys}
    assert len(entries) == len(keys)
    assert set(entries) == expected


def extension_problems(settings: str) -> list[str]:
    """Problems of linter.extension in --show-settings: it occurs once and maps nothing."""
    if settings.count("\nlinter.extension = ") != 1:
        return ["linter.extension must occur once in ruff's settings"]
    if "\nlinter.extension = ExtensionMapping({})\n" not in settings:
        return ["linter.extension maps a file type to another language"]
    return []


def ruff_setting_problems(ruff: dict[str, Any]) -> list[str]:
    """What the ruff settings of pyproject.toml set beyond the documented exclusions."""
    problems = [f"extend-exclude = {ruff.get('extend-exclude')}"] * (
        ruff.get("extend-exclude") != EXTEND_EXCLUDE
    )
    problems += [key for key in ABSENT_RUFF_SETTINGS if key in ruff]
    problems += [f"lint.{key}" for key in ABSENT_LINT_SETTINGS if key in ruff.get("lint", {})]
    return problems


def run_setting_problems(settings: str) -> list[str]:
    """The settings of RESOLVED_RUN_SETTINGS that ruff does not resolve as listed there."""
    lines = settings.splitlines()
    problems = []
    for expected in RESOLVED_RUN_SETTINGS:
        name = expected.partition(" = ")[0]
        found = [line for line in lines if line.startswith(f"{name} = ")]
        if found != [expected]:
            problems.append(f"{name}: {found}")
    return problems


def project_settings(project: Path, pyproject: str) -> str:
    """The settings that ruff resolves in a throwaway project with ``pyproject``."""
    (project / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (project / "probe.py").write_text("value = 1\n", encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--show-settings", "probe.py"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


# The ruff runs that apply the security rules: the SAST job (its own selection) and the
# project lint of the python job (the selection of pyproject.toml).
RUFF_RUNS = {"SAST job": ("--select", selftest.RUFF_SELECT), "project lint": ()}
EXPECTED_IGNORES = {
    (pattern, False): sorted(codes) for pattern, codes in SECURITY_PER_FILE_IGNORES.items()
}


def sast_rules() -> set[str]:
    """Every rule that the SAST job enables (S and PGH004), as ruff resolves its selection."""
    return enabled_rules(resolved_settings(*RUFF_RUNS["SAST job"]))


def ignored_sast_rules(
    entries: dict[tuple[str, bool], list[str]], relevant: Collection[str]
) -> dict[tuple[str, bool], list[str]]:
    """The rules of the SAST job (and any S code) that each per-file ignore switches off.

    Entries that switch none of them off are left out; the result must be EXPECTED_IGNORES,
    so PGH004, which reports a blanket noqa, is off in no entry, the negated one included.
    """
    ignored = {
        key: sorted(
            code for code in codes if code in relevant or suppressions.SECURITY_CODE.fullmatch(code)
        )
        for key, codes in entries.items()
    }
    return {key: codes for key, codes in ignored.items() if codes}


class TestRuffConfiguration:
    """Ask ruff for the settings it resolves; a pattern over the configured codes would miss
    a redirected code ("PGH001" switches S307 off) or a selector such as "ALL"."""

    def test_security_rules_are_ignored_only_where_documented(self) -> None:
        relevant = sast_rules()
        assert "PGH004" in relevant
        for run, selection in RUFF_RUNS.items():
            entries = per_file_ignores(resolved_settings(*selection), per_file_ignore_keys())
            assert ignored_sast_rules(entries, relevant) == EXPECTED_IGNORES, run

    @pytest.mark.parametrize(
        ("key", "codes"),
        [
            # The per-file ignores of the third review of 8299e34: with PGH004 off, a
            # blanket noqa silences every security rule, and the S-only filter passed them.
            ("apps/gateway/src/gateway/api/**", ["PGH004"]),
            ("apps/gateway/src/gateway/api/**", ["PGH"]),
            ("scripts/**", ["PGH004"]),
            ("!packages/{privacy,inference}/src/**", ["PGH004"]),
            ("apps/gateway/src/gateway/api/**", ["PGH001"]),
            ("apps/gateway/src/gateway/api/**", ["S"]),
        ],
    )
    def test_a_per_file_ignore_of_a_sast_rule_fails(
        self, tmp_path: Path, key: str, codes: list[str]
    ) -> None:
        # Built in a throwaway project, never in pyproject.toml; codes are added to an entry.
        table = dict(ruff_settings()["lint"]["per-file-ignores"])
        table[key] = [*table.get(key, []), *codes]
        lines = [f"{json.dumps(name)} = {json.dumps(value)}" for name, value in table.items()]
        settings = project_settings(
            tmp_path, "[tool.ruff.lint.per-file-ignores]\n" + "\n".join(lines) + "\n"
        )
        entries = per_file_ignores(settings, list(table))
        assert ignored_sast_rules(entries, sast_rules()) != EXPECTED_IGNORES

    def test_every_security_rule_is_enabled(self) -> None:
        stable = stable_security_rules()
        assert len(stable) > 50
        for run, selection in RUFF_RUNS.items():
            missing = stable - enabled_rules(resolved_settings(*selection))
            assert missing == set(), run
        assert "PGH004" in enabled_rules(resolved_settings(*RUFF_RUNS["SAST job"]))

    def test_ruff_maps_no_file_type_to_another_language(self) -> None:
        for run, selection in RUFF_RUNS.items():
            assert extension_problems(resolved_settings(*selection)) == [], run

    def test_a_second_extension_line_fails(self) -> None:
        # A free-text value with a line feed could print a forged copy of the setting.
        settings = resolved_settings(*RUFF_RUNS["SAST job"])
        forged = settings.replace(
            "\nlinter.extension = ",
            "\nlinter.extension = ExtensionMapping({})\nlinter.extension = ",
            1,
        )
        assert forged.count("\nlinter.extension = ") == 2
        assert extension_problems(forged) != []

    @pytest.mark.parametrize("character", ["\x85", "\x9f", "\u2028", "\u2029", "\x7f", "\n"])
    def test_a_key_with_a_control_character_or_separator_fails(self, character: str) -> None:
        # U+0085 (C1) passed before; ruff splits nothing there, but the rule is "no Cc".
        key = f"apps/gateway/src/gateway/api{character}/**"
        assert unsafe_per_file_ignore_keys([key]) == [key]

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
        ignores = per_file_ignores(settings, per_file_ignore_keys())
        assert all("RUF101" not in codes for codes in ignores.values())

    def test_ruff_settings_exclude_only_the_documented_paths(self) -> None:
        assert ruff_setting_problems(ruff_settings()) == []

    @pytest.mark.parametrize(
        "change",
        [
            {"fix": True, "unsafe-fixes": True},
            {"fix": True},
            {"fix-only": True},
            {"unsafe-fixes": True},
            {"preview": True},
            {"extend-include": ["*.pyw"]},
            {"lint": {"preview": True}},
        ],
    )
    def test_settings_that_change_the_run_are_refused(self, change: dict[str, Any]) -> None:
        ruff = ruff_settings()
        changed = {**ruff, **change, "lint": {**ruff["lint"], **change.get("lint", {})}}
        assert ruff_setting_problems(changed) != []

    def test_ruff_runs_without_fixes_preview_or_other_file_types(self) -> None:
        for run, selection in RUFF_RUNS.items():
            assert run_setting_problems(resolved_settings(*selection)) == [], run

    @pytest.mark.parametrize(
        "setting",
        [
            "fix = true\nunsafe-fixes = true",
            "fix-only = true",
            "unsafe-fixes = true",
            "preview = true",
            'extend-include = ["*.pyw"]',
            "[tool.ruff.lint]\npreview = true",
        ],
    )
    def test_resolved_run_settings_notice_each_change(self, tmp_path: Path, setting: str) -> None:
        settings = project_settings(tmp_path, f"[tool.ruff]\n{setting}\n")
        assert run_setting_problems(settings) != []

    def test_per_file_ignore_keys_are_plain_patterns(self) -> None:
        assert unsafe_per_file_ignore_keys(per_file_ignore_keys()) == []
        assert "!packages/{privacy,inference}/src/**" in per_file_ignore_keys()

    def test_crafted_keys_cannot_hide_per_file_ignores(self, tmp_path: Path) -> None:
        # The keys of the second review of 087a5c0, built here, never in pyproject.toml.
        table = {**ruff_settings()["lint"]["per-file-ignores"], **CRAFTED_KEYS}
        lines = [f"{json.dumps(key)} = {json.dumps(codes)}" for key, codes in table.items()]
        pyproject = "[tool.ruff.lint.per-file-ignores]\n" + "\n".join(lines) + "\n"
        settings = project_settings(tmp_path, pyproject)
        # ruff resolves the decoy: S307 and S602 are off under the api directory ...
        assert "suspicious-eval-usage (S307)" in settings
        # ... but the text of the block ends early and hides that entry.
        decoy = ("zz/../apps/gateway/src/gateway/api/**", False)
        assert decoy not in read_per_file_ignores(settings)
        assert unsafe_per_file_ignore_keys(table) == list(CRAFTED_KEYS)
        with pytest.raises(AssertionError):
            per_file_ignores(settings, list(table))
        # Without the check of the keys, the comparison with pyproject.toml still fails.
        with pytest.raises(AssertionError):
            check_entries_are_the_keys(read_per_file_ignores(settings), list(table))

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

    def test_tracked_symlinks_are_refused(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # ruff does not follow a linked directory: a link under a source root to spikes/
        # would make that code importable without any S check (fourth review of 67f5a4e).
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        git = ["git", "-C", str(tmp_path)]
        subprocess.run([*git, "init", "-q"], check=True)  # noqa: S603 - fixed git command, no shell
        (tmp_path / "pkg").mkdir()
        (tmp_path / "pkg" / "evil").symlink_to("../spikes")
        subprocess.run([*git, "add", "pkg/evil"], check=True)  # noqa: S603 - fixed git command, no shell
        monkeypatch.setattr(hygiene, "REPO_ROOT", tmp_path)
        assert hygiene.tracked_symlinks() == ["pkg/evil"]
        assert hygiene.main() == 1
        monkeypatch.setattr(hygiene, "REPO_ROOT", REPO_ROOT)
        assert hygiene.tracked_symlinks() == []

    def test_pyproject_is_the_only_ruff_configuration(self) -> None:
        # ruff uses the closest configuration of each file: a ruff.toml, a .ruff.toml or a
        # pyproject.toml with [tool.ruff] in a subdirectory would replace these settings.
        for name in load_script("secret_scan").worktree_files(REPO_ROOT):
            path = Path(name)
            assert path.name not in ("ruff.toml", ".ruff.toml"), name
            if path.name == "pyproject.toml" and name != "pyproject.toml":
                data = tomllib.loads((REPO_ROOT / name).read_text(encoding="utf-8"))
                assert "ruff" not in data.get("tool", {}), name
