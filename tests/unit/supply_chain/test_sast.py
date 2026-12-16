"""SAST gate (SEC-01): suppression check and the rule selection of the SAST job.

The Python snippets are synthetic and only parsed, never run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.unit.supply_chain.support import REPO_ROOT, load_script

suppressions = load_script("check_sast_suppressions")
selftest = load_script("supply_chain_selftest")

WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"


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


class TestFileSuppressions:
    @pytest.mark.parametrize(
        ("comment", "rules"),
        [
            ("# ruff: noqa: S101", "S101"),
            ("# ruff: noqa: E501, S603", "S603"),
            ("# ruff: noqa", "all rules"),
            ("# flake8: noqa", "all rules"),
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
