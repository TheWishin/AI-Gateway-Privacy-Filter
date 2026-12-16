"""scripts/check_vulnerabilities.py (SEC-01): ignore list, report parsing, threshold, exits.

The reports are trimmed copies of the pip-audit and npm audit JSON formats; no scanner runs.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest

from tests.unit.supply_chain.support import REPO_ROOT, load_script

sca = load_script("check_vulnerabilities")

IGNORES = REPO_ROOT / ".github" / "supply-chain" / "vulnerability-ignores.toml"
TODAY = dt.date(2026, 12, 16)
REASON = "Only reachable through a parser feature the gateway never enables."

ENTRY = f"""
[[ignore]]
ecosystem = "pypi"
package = "Example_Package"
id = "pysec-2099-1"
reason = "{REASON}"
ticket = "SEC-999"
expires = 2027-01-10
"""

PYYAML_REPORT = {
    "dependencies": [
        {
            "name": "PyYAML",
            "version": "5.3",
            "vulns": [
                {
                    "id": "PYSEC-2020-96",
                    "aliases": ["CVE-2020-1747", "GHSA-6757-jp84-gxfx"],
                    "fix_versions": ["5.3.1"],
                },
                # OSV can return the same advisory twice; it must be reported once.
                {"id": "PYSEC-2020-96", "aliases": ["CVE-2020-1747"], "fix_versions": ["5.3.1"]},
            ],
        },
        {"name": "idna", "version": "3.10", "vulns": []},
    ]
}

MINIMIST = {
    "minimist": {
        "name": "minimist",
        "severity": "critical",
        "via": [
            {
                "source": 1097678,
                "name": "minimist",
                "title": "Prototype Pollution in minimist",
                "url": "https://github.com/advisories/GHSA-xvch-5gv4-984h",
                "severity": "critical",
                "range": "<1.2.6",
            }
        ],
        "fixAvailable": {"name": "minimist", "version": "1.2.8", "isSemVerMajor": False},
    },
    # A dependent package lists the vulnerable dependency by name only.
    "mkdirp": {"name": "mkdirp", "severity": "critical", "via": ["minimist"], "fixAvailable": True},
}

MODERATE = {
    "postcss-like": {
        "name": "postcss-like",
        "severity": "moderate",
        "via": [
            {
                "source": 1000001,
                "name": "postcss-like",
                "url": "https://github.com/advisories/GHSA-7fh5-64p2-3v2j",
                "severity": "moderate",
            }
        ],
        "fixAvailable": False,
    }
}


# Stand-in for pip-audit: like the real tool it refuses a package listed twice, and it
# reports one synthetic advisory for numpy 2.2.6.
FAKE_PIP_AUDIT = """\
import json
import sys
import tomllib

args = sys.argv[1:]
requirements = args[args.index("--requirement") + 1]
output = args[args.index("--output") + 1]
dependencies = []
with open(requirements, encoding="utf-8") as handle:
    for line in handle.read().split():
        name, version = line.split("==")
        if any(item["name"] == name for item in dependencies):
            sys.exit(f"package {name} has duplicate requirements")
        vulns = []
        if (name, version) == ("numpy", "2.2.6"):
            vulns = [{"id": "PYSEC-2099-7", "aliases": [], "fix_versions": ["2.3.5"]}]
        dependencies.append({"name": name, "version": version, "vulns": vulns})
with open(output, "w", encoding="utf-8") as handle:
    json.dump({"dependencies": dependencies}, handle)
"""
MARKER_SPLIT = (
    "numpy==2.3.5 ; python_full_version >= '3.12'\n"
    "numpy==2.2.6 ; python_full_version < '3.12'\n"
    "Idna==3.10\n"
)


def npm_report(vulnerabilities: dict[str, Any], total: int = 12) -> dict[str, Any]:
    return {
        "auditReportVersion": 2,
        "vulnerabilities": vulnerabilities,
        "metadata": {"dependencies": {"total": total}},
    }


def write(tmp_path: Path, name: str, content: str) -> Path:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def finding(
    package: str = "minimist",
    advisory: str = "GHSA-xvch-5gv4-984h",
    severity: str = "critical",
    aliases: tuple[str, ...] = ("1097678",),
) -> Any:
    return sca.Finding("npm", package, "", advisory, frozenset(aliases), severity, "fix available")


def entry(package: str = "minimist", advisory: str = "1097678", expires: str = "2027-01-10") -> Any:
    return sca.IgnoreEntry(
        "npm", package, advisory.upper(), REASON, "SEC-999", dt.date.fromisoformat(expires)
    )


class TestIgnoreList:
    def test_repository_ignore_list_is_valid(self) -> None:
        assert isinstance(sca.load_ignores(IGNORES, TODAY), list)

    def test_valid_entry_is_normalised(self, tmp_path: Path) -> None:
        (loaded,) = sca.load_ignores(write(tmp_path, "ignores.toml", ENTRY), TODAY)
        assert loaded == sca.IgnoreEntry(
            "pypi", "example-package", "PYSEC-2099-1", REASON, "SEC-999", dt.date(2027, 1, 10)
        )

    @pytest.mark.parametrize(
        ("old", "new", "message"),
        [
            ('ecosystem = "pypi"', 'ecosystem = "cargo"', "ecosystem"),
            ('ticket = "SEC-999"', "", "ticket"),
            ('id = "pysec-2099-1"', 'id = ""', "'id'"),
            (f'reason = "{REASON}"', 'reason = "known issue"', "reason"),
            ("expires = 2027-01-10", "expires = 2027-01-16", "at most 30 days"),
            ("expires = 2027-01-10", 'expires = "2027-01-31"', "TOML date"),
            ("expires = 2027-01-10", "expires = 2027-01-10T00:00:00Z", "TOML date"),
            ("expires = 2027-01-10", "", "TOML date"),
            ('id = "pysec-2099-1"', 'id = "MAL-2026-1234"', "never be ignored"),
        ],
    )
    def test_invalid_entries_are_rejected(
        self, tmp_path: Path, old: str, new: str, message: str
    ) -> None:
        assert old in ENTRY
        path = write(tmp_path, "ignores.toml", ENTRY.replace(old, new))
        with pytest.raises(sca.InputError, match=message):
            sca.load_ignores(path, TODAY)


class TestRequirements:
    def test_markers_are_removed_so_platform_packages_count(self) -> None:
        text = 'colorama==0.4.6 ; sys_platform == "win32"\n# comment\n\nidna==3.10\n'
        assert sca.pinned_requirements(text) == [("colorama", "0.4.6"), ("idna", "3.10")]

    def test_every_version_of_a_marker_split_package_counts(self) -> None:
        pins = sca.pinned_requirements(MARKER_SPLIT)
        assert pins == [("numpy", "2.3.5"), ("numpy", "2.2.6"), ("idna", "3.10")]
        assert sca.requirement_files(pins) == [
            {"numpy": "2.3.5", "idna": "3.10"},
            {"numpy": "2.2.6"},
        ]

    def test_one_version_under_two_markers_counts_once(self) -> None:
        text = "tzdata==2026.1 ; sys_platform == 'win32'\ntzdata==2026.1 ; os_name == 'nt'\n"
        assert sca.pinned_requirements(text) == [("tzdata", "2026.1")]

    @pytest.mark.parametrize(
        "text",
        ["requests>=2\n", "-e ./packages/privacy\n", "demo @ https://example.test/demo.whl\n"],
    )
    def test_lines_without_a_pin_are_rejected(self, text: str) -> None:
        with pytest.raises(sca.InputError, match="expected name==version"):
            sca.pinned_requirements(text)

    def test_requirements_without_pins_are_rejected(self) -> None:
        with pytest.raises(sca.InputError, match="no pinned requirements"):
            sca.pinned_requirements("# only a comment\n\n")

    def test_export_covers_every_third_party_package_of_the_lock(self) -> None:
        """The audit sees every locked package: members, extras, groups, all platforms."""
        assert {"--all-packages", "--all-extras", "--all-groups"} <= set(sca.UV_EXPORT)
        lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
        # Workspace members are editable (the root is virtual) and not audited.
        locked = {
            (sca.normalize("pypi", package["name"]), package["version"])
            for package in lock["package"]
            if not {"editable", "virtual"} & set(package["source"])
        }
        assert len(locked) > 50
        assert set(sca.pinned_requirements(sca.export_requirements())) == locked


class TestPipAudit:
    def test_advisories_are_reported_once_with_aliases_and_fix(self) -> None:
        findings = sca.parse_pip_audit(PYYAML_REPORT, {"pyyaml": "5.3", "idna": "3.10"})
        assert [(item.package, item.version, item.advisory, item.fix) for item in findings] == [
            ("pyyaml", "5.3", "PYSEC-2020-96", "fixed in 5.3.1")
        ]
        assert "GHSA-6757-JP84-GXFX" in findings[0].ids

    def test_skipped_package_fails_closed(self) -> None:
        report = {"dependencies": [{"name": "colorama", "skip_reason": "marker not satisfied"}]}
        with pytest.raises(sca.InputError, match="skipped colorama"):
            sca.parse_pip_audit(report, {"colorama": "0.4.6"})

    def test_package_missing_from_report_fails_closed(self) -> None:
        with pytest.raises(sca.InputError, match="did not audit: colorama"):
            sca.parse_pip_audit(PYYAML_REPORT, {"pyyaml": "5.3", "idna": "3.10", "colorama": "1"})

    def test_empty_report_fails_closed(self) -> None:
        with pytest.raises(sca.InputError, match="no dependencies"):
            sca.parse_pip_audit({"dependencies": []}, {"idna": "3.10"})


class TestNpmAudit:
    def test_advisories_come_from_via_objects(self) -> None:
        (only,) = sca.parse_npm_audit(npm_report(MINIMIST))
        assert (only.package, only.advisory, only.severity, only.fix) == (
            "minimist",
            "GHSA-xvch-5gv4-984h",
            "critical",
            "fix: minimist 1.2.8",
        )
        assert only.aliases == frozenset({"1097678"})

    @pytest.mark.parametrize(
        ("report", "message"),
        [
            ({"error": {"code": "ENOLOCK"}}, "error"),
            ({"auditReportVersion": 1}, "version 2"),
            (npm_report({}, total=0), "covers no dependencies"),
            (
                npm_report({"x": {"via": [{"source": 1, "name": "x", "severity": "severe"}]}}),
                "unknown severity",
            ),
        ],
    )
    def test_unusable_reports_fail_closed(self, report: dict[str, Any], message: str) -> None:
        with pytest.raises(sca.InputError, match=message):
            sca.parse_npm_audit(report)


class TestDecide:
    def test_threshold_separates_blocking_findings(self) -> None:
        moderate = finding(
            package="postcss-like", advisory="GHSA-7fh5-64p2-3v2j", severity="moderate"
        )
        decision = sca.decide([finding(), moderate], [], "high", TODAY)
        assert [item.package for item in decision.blocking] == ["minimist"]
        assert [item.package for item in decision.below_threshold] == ["postcss-like"]

    def test_without_threshold_every_finding_blocks(self) -> None:
        decision = sca.decide([finding(severity="unknown")], [], None, TODAY)
        assert len(decision.blocking) == 1

    def test_ignore_entry_matches_an_alias(self) -> None:
        decision = sca.decide([finding()], [entry(advisory="1097678")], "high", TODAY)
        assert not decision.blocking
        assert [item.package for item, _ in decision.ignored] == ["minimist"]

    def test_ignore_entry_for_another_package_does_not_apply(self) -> None:
        decision = sca.decide([finding()], [entry(package="other")], "high", TODAY)
        assert len(decision.blocking) == 1
        assert len(decision.unused) == 1

    def test_malicious_package_always_blocks(self) -> None:
        malicious = finding(
            package="planted-lookalike",
            advisory="GHSA-xxxx-xxxx-xxxx",
            severity="low",
            aliases=("MAL-2026-1234",),
        )
        ignore = entry(package="planted-lookalike", advisory="GHSA-xxxx-xxxx-xxxx")
        decision = sca.decide([malicious], [ignore], "high", TODAY)
        assert decision.blocking == [malicious]
        assert not decision.ignored and not decision.below_threshold

    def test_expired_ignore_entry_no_longer_applies(self) -> None:
        decision = sca.decide([finding()], [entry(expires="2026-12-15")], "high", TODAY)
        assert len(decision.blocking) == 1
        assert len(decision.expired) == 1


class TestMain:
    def _python(self, tmp_path: Path, report: dict[str, Any], ignores: Path = IGNORES) -> int:
        requirements = write(tmp_path, "requirements.txt", "pyyaml==5.3\nidna==3.10\n")
        report_path = write(tmp_path, "pip-audit.json", json.dumps(report))
        return int(
            sca.main(
                [
                    "python",
                    "--requirements",
                    str(requirements),
                    "--report",
                    str(report_path),
                    "--ignores",
                    str(ignores),
                    "--today",
                    TODAY.isoformat(),
                ]
            )
        )

    def _npm(self, tmp_path: Path, report: dict[str, Any], *options: str) -> int:
        report_path = write(tmp_path, "npm-audit.json", json.dumps(report))
        arguments = ["npm", "--report", str(report_path), "--ignores", str(IGNORES), *options]
        return int(sca.main([*arguments, "--today", TODAY.isoformat()]))

    def test_python_advisory_blocks(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert self._python(tmp_path, PYYAML_REPORT) == 1
        assert "  - pypi pyyaml 5.3: PYSEC-2020-96" in capsys.readouterr().out

    def test_python_ignore_entry_with_alias_unblocks(self, tmp_path: Path) -> None:
        ignores = write(
            tmp_path,
            "ignores.toml",
            ENTRY.replace("Example_Package", "pyyaml").replace("pysec-2099-1", "CVE-2020-1747"),
        )
        assert self._python(tmp_path, PYYAML_REPORT, ignores) == 0

    def test_npm_critical_blocks(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert self._npm(tmp_path, npm_report(MINIMIST)) == 1
        assert "  - npm minimist: GHSA-xvch-5gv4-984h" in capsys.readouterr().out

    def test_npm_moderate_passes_at_default_threshold(self, tmp_path: Path) -> None:
        assert self._npm(tmp_path, npm_report(MODERATE)) == 0
        assert self._npm(tmp_path, npm_report(MODERATE), "--min-severity", "moderate") == 1

    def test_malicious_package_is_flagged_as_incident(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = {
            "dependencies": [
                {
                    "name": "pyyaml",
                    "version": "5.3",
                    "vulns": [{"id": "MAL-2026-1234", "aliases": [], "fix_versions": []}],
                },
                {"name": "idna", "version": "3.10", "vulns": []},
            ]
        }
        assert self._python(tmp_path, report) == 1
        assert "MALICIOUS PACKAGE (MAL-)" in capsys.readouterr().out

    def test_unusable_report_exits_with_2(self, tmp_path: Path) -> None:
        report_path = write(tmp_path, "npm-audit.json", "not json")
        arguments = ["npm", "--report", str(report_path), "--ignores", str(IGNORES)]
        assert sca.main(arguments) == 2

    def test_marker_split_versions_are_audited_in_separate_runs(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        script = write(tmp_path, "fake_pip_audit.py", FAKE_PIP_AUDIT)
        wrapper = write(
            tmp_path, "pip-audit", f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n'
        )
        wrapper.chmod(0o755)
        requirements = write(tmp_path, "requirements.txt", MARKER_SPLIT)
        arguments = ["python", "--requirements", str(requirements), "--pip-audit", str(wrapper)]
        code = sca.main([*arguments, "--ignores", str(IGNORES), "--today", TODAY.isoformat()])
        output = capsys.readouterr().out
        assert code == 1
        assert "packages audited: 3" in output
        assert "  - pypi numpy 2.2.6: PYSEC-2099-7" in output

    def test_saved_report_cannot_cover_marker_split_versions(self, tmp_path: Path) -> None:
        requirements = write(tmp_path, "requirements.txt", MARKER_SPLIT)
        report_path = write(tmp_path, "pip-audit.json", json.dumps(PYYAML_REPORT))
        arguments = ["python", "--requirements", str(requirements), "--report", str(report_path)]
        assert sca.main([*arguments, "--ignores", str(IGNORES)]) == 2

    def test_missing_scanner_exits_with_2(self, tmp_path: Path) -> None:
        requirements = write(tmp_path, "requirements.txt", "idna==3.10\n")
        arguments = ["python", "--requirements", str(requirements), "--ignores", str(IGNORES)]
        assert sca.main([*arguments, "--pip-audit", str(tmp_path / "no-pip-audit")]) == 2
