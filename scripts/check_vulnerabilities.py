#!/usr/bin/env python3
"""Dependency audit (SCA) with pip-audit and npm audit for the CI gate (SEC-01).

The script runs the scanners with fixed options (or reads a saved report) and decides
whether their findings block the merge:

* Python (pip-audit with the OSV database): every known advisory blocks. pip-audit reports
  no severity, so a threshold cannot be applied; blocking every advisory is stricter.
* Web (npm audit): advisories of severity high or critical block. Moderate and low ones
  are listed without blocking.
* An advisory is skipped only while the ignore list holds a matching entry (ecosystem,
  package and advisory id or alias) with a reason, a ticket and an expiry date at most
  30 days ahead (CI design, section 5). Expired entries no longer apply.
* Malicious packages (OSV ids with the prefix MAL-) always block and can never be ignored;
  they are a security incident (tech stack 8.5).

Python audits every package version of uv.lock (every workspace member with all its extras
and all dependency groups, environment markers removed so that platform-specific packages
count too; a unit test compares the export with the packages of uv.lock). A package that the lock resolves to
different versions for different environments is listed once per version; pip-audit
refuses a file that names a package twice, so the versions are split over several
requirement files and pip-audit runs once per file. npm audits apps/web/package-lock.json.
A scanner error or a missing, invalid or incomplete report fails the check (fail closed).
The output names package, version, advisory ids and fixed versions only.
Exit codes: 0 no blocking finding, 1 blocking findings, 2 unusable input or ignore list.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

ECOSYSTEMS = ("pypi", "npm")
SEVERITIES = ("info", "low", "moderate", "high", "critical")
MAX_IGNORE_DAYS = 30
MALICIOUS_PREFIX = "MAL-"
MIN_REASON_LENGTH = 20
_GHSA = re.compile(r"GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}", re.IGNORECASE)
_PIN = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;\\]+)")
# Every package of the lockfile, without hashes and editable workspace members: the
# dependencies, extras (optional dependencies) and dependency groups of every member.
UV_EXPORT = (
    "uv",
    "export",
    "--locked",
    "--format",
    "requirements-txt",
    "--all-packages",
    "--all-extras",
    "--all-groups",
    "--no-emit-workspace",
    "--no-hashes",
    "--no-header",
    "--no-annotate",
)
# OSV covers the PyPA advisory database, GitHub advisories and malicious-package reports.
# The versions are pinned already, so pip-audit neither resolves nor installs anything.
PIP_AUDIT_OPTIONS = (
    "--strict",
    "--disable-pip",
    "--no-deps",
    "--vulnerability-service",
    "osv",
    "--format",
    "json",
    "--progress-spinner",
    "off",
)
NPM_AUDIT = ("npm", "audit", "--package-lock-only", "--json")


class InputError(Exception):
    """Unusable report or ignore list; the check exits with code 2."""


def normalize(ecosystem: str, name: str) -> str:
    if ecosystem == "pypi":
        return re.sub(r"[-_.]+", "-", name).lower()
    return name


@dataclass(frozen=True)
class Finding:
    ecosystem: str
    package: str
    version: str
    advisory: str
    aliases: frozenset[str]
    severity: str
    fix: str

    @property
    def ids(self) -> frozenset[str]:
        return frozenset({self.advisory.upper(), *(alias.upper() for alias in self.aliases)})

    @property
    def malicious(self) -> bool:
        return any(advisory.startswith(MALICIOUS_PREFIX) for advisory in self.ids)

    def describe(self) -> str:
        aliases = f" (aliases {', '.join(sorted(self.aliases))})" if self.aliases else ""
        version = f" {self.version}" if self.version else ""
        return (
            f"{self.ecosystem} {self.package}{version}: {self.advisory}{aliases}, "
            f"severity {self.severity}, {self.fix}"
        )


@dataclass(frozen=True)
class IgnoreEntry:
    ecosystem: str
    package: str
    advisory: str
    reason: str
    ticket: str
    expires: dt.date


def _read_json(path: Path, what: str) -> Mapping[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise InputError(f"{what} report {path}: {error}") from error
    if not isinstance(data, Mapping):
        raise InputError(f"{what} report {path}: expected a JSON object")
    return data


def _required_text(raw: Mapping[str, Any], key: str, where: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{where}: '{key}' must be a non-empty string")
    return value.strip()


def load_ignores(path: Path, today: dt.date) -> list[IgnoreEntry]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise InputError(f"ignore list {path}: {error}") from error
    raw_entries = data.get("ignore", [])
    if not isinstance(raw_entries, list):
        raise InputError(f"ignore list {path}: 'ignore' must be an array of tables")
    entries: list[IgnoreEntry] = []
    for index, raw in enumerate(raw_entries):
        where = f"ignore[{index}]"
        if not isinstance(raw, Mapping):
            raise InputError(f"{where}: expected a table")
        ecosystem = _required_text(raw, "ecosystem", where)
        if ecosystem not in ECOSYSTEMS:
            raise InputError(f"{where}: 'ecosystem' must be one of {', '.join(ECOSYSTEMS)}")
        reason = _required_text(raw, "reason", where)
        if len(reason) < MIN_REASON_LENGTH:
            raise InputError(f"{where}: 'reason' must explain why the advisory is ignored")
        expires = raw.get("expires")
        if not isinstance(expires, dt.date) or isinstance(expires, dt.datetime):
            raise InputError(f"{where}: 'expires' must be a TOML date (YYYY-MM-DD)")
        if expires > today + dt.timedelta(days=MAX_IGNORE_DAYS):
            raise InputError(f"{where}: 'expires' may be at most {MAX_IGNORE_DAYS} days ahead")
        advisory = _required_text(raw, "id", where).upper()
        if advisory.startswith(MALICIOUS_PREFIX):
            raise InputError(f"{where}: malicious-package advisories can never be ignored")
        entries.append(
            IgnoreEntry(
                ecosystem=ecosystem,
                package=normalize(ecosystem, _required_text(raw, "package", where)),
                advisory=advisory,
                reason=reason,
                ticket=_required_text(raw, "ticket", where),
                expires=expires,
            )
        )
    return entries


def pinned_requirements(text: str) -> list[tuple[str, str]]:
    """Pinned packages (name, version) of a lockfile export, environment markers removed.

    Without the markers, packages of other platforms are audited too. A package can occur
    with several versions (one per environment); each version counts. Any line that is not
    ``name==version`` fails the check, so that no package escapes the audit unnoticed.
    """
    pins: dict[tuple[str, str], None] = {}
    for raw in text.splitlines():
        line = raw.split(";", 1)[0].strip()
        if not line or line.startswith("#"):
            continue
        match = _PIN.fullmatch(line)
        if match is None:
            raise InputError(f"requirements: expected name==version, got {line[:80]!r}")
        pins.setdefault((normalize("pypi", match.group(1)), match.group(2)), None)
    if not pins:
        raise InputError("requirements: no pinned requirements (name==version) found")
    return list(pins)


def requirement_files(pins: Sequence[tuple[str, str]]) -> list[dict[str, str]]:
    """Group the pins so that no group names a package twice (name to version).

    pip-audit refuses a requirements file with two versions of one package, so the second
    version of a package goes into the second group, and so on.
    """
    groups: list[dict[str, str]] = []
    for name, version in pins:
        group = next((group for group in groups if name not in group), None)
        if group is None:
            group = {}
            groups.append(group)
        group[name] = version
    return groups


def _last_line(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1][:300] if lines else "no output"


def _run(command: Sequence[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as error:
        raise InputError(f"cannot run {command[0]}: {error}") from error


def export_requirements() -> str:
    """Every package of uv.lock as requirement lines (``name==version ; marker``)."""
    result = _run(UV_EXPORT, cwd=REPO_ROOT)
    if result.returncode != 0:
        raise InputError(f"uv export failed: {_last_line(result.stderr)}")
    return result.stdout


def run_pip_audit(pip_audit: str, requirements: Path, report: Path) -> None:
    command = [pip_audit, *PIP_AUDIT_OPTIONS, "--requirement", str(requirements)]
    result = _run([*command, "--output", str(report)])
    # pip-audit exits with 1 for findings and for errors alike; the report decides.
    if result.returncode not in (0, 1) or not report.is_file():
        raise InputError(
            f"pip-audit failed (exit {result.returncode}): {_last_line(result.stderr)}"
        )


def run_npm_audit(project: Path) -> Mapping[str, Any]:
    result = _run(NPM_AUDIT, cwd=project)
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise InputError(
            f"npm audit returned no JSON (exit {result.returncode}): {_last_line(result.stderr)}"
        ) from error
    if not isinstance(data, Mapping):
        raise InputError("npm audit returned no JSON object")
    return data


def parse_pip_audit(data: Mapping[str, Any], requirements: Mapping[str, str]) -> list[Finding]:
    dependencies = data.get("dependencies")
    if not isinstance(dependencies, list) or not dependencies:
        raise InputError("pip-audit report lists no dependencies")
    audited: set[str] = set()
    findings: dict[tuple[str, str, str], Finding] = {}
    for dependency in dependencies:
        if not isinstance(dependency, Mapping) or not isinstance(dependency.get("name"), str):
            raise InputError("pip-audit report has a malformed dependency entry")
        name = normalize("pypi", dependency["name"])
        if "skip_reason" in dependency:
            raise InputError(f"pip-audit skipped {name}: {dependency['skip_reason']}")
        audited.add(name)
        version = str(dependency.get("version", ""))
        for vuln in dependency.get("vulns") or []:
            advisory = str(vuln.get("id", "")).strip()
            if not advisory:
                raise InputError(f"pip-audit report has an advisory without id for {name}")
            fixes = [str(item) for item in vuln.get("fix_versions") or []]
            finding = Finding(
                ecosystem="pypi",
                package=name,
                version=version,
                advisory=advisory,
                aliases=frozenset(str(alias) for alias in vuln.get("aliases") or []),
                severity="unknown",
                fix=f"fixed in {', '.join(fixes)}" if fixes else "no fixed version",
            )
            findings.setdefault((name, version, advisory.upper()), finding)
    missing = sorted(set(requirements) - audited)
    if missing:
        raise InputError(f"pip-audit did not audit: {', '.join(missing)}")
    return sorted(findings.values(), key=lambda item: (item.package, item.advisory))


def _npm_fix(entry: Mapping[str, Any]) -> str:
    fix = entry.get("fixAvailable")
    if fix is True:
        return "fix available"
    if isinstance(fix, Mapping):
        return f"fix: {fix.get('name')} {fix.get('version')}"
    return "no fix available"


def parse_npm_audit(data: Mapping[str, Any]) -> list[Finding]:
    if "error" in data:
        raise InputError("npm audit reported an error instead of results")
    if data.get("auditReportVersion") != 2:
        raise InputError("npm audit report is not version 2")
    metadata = data.get("metadata")
    dependencies = metadata.get("dependencies") if isinstance(metadata, Mapping) else None
    total = dependencies.get("total") if isinstance(dependencies, Mapping) else None
    if not isinstance(total, int) or total <= 0:
        raise InputError("npm audit report covers no dependencies")
    vulnerabilities = data.get("vulnerabilities")
    if not isinstance(vulnerabilities, Mapping):
        raise InputError("npm audit report has no vulnerabilities table")
    findings: dict[tuple[str, str], Finding] = {}
    for entry in vulnerabilities.values():
        if not isinstance(entry, Mapping):
            raise InputError("npm audit report has a malformed vulnerability entry")
        for via in entry.get("via") or []:
            if not isinstance(via, Mapping):
                continue  # a string names the vulnerable dependency, reported separately
            package = str(via.get("name") or entry.get("name") or "")
            ghsa = _GHSA.search(str(via.get("url", "")))
            source = str(via.get("source", "")).strip()
            advisory = ghsa.group(0) if ghsa else f"npm-{source}"
            severity = str(via.get("severity", "")).lower()
            if severity not in SEVERITIES:
                raise InputError(f"npm audit advisory {advisory} has an unknown severity")
            aliases = frozenset({source} if ghsa and source else set())
            target = vulnerabilities.get(package)
            fix = _npm_fix(target if isinstance(target, Mapping) else entry)
            finding = Finding("npm", package, "", advisory, aliases, severity, fix)
            findings.setdefault((package, advisory.upper()), finding)
    return sorted(findings.values(), key=lambda item: (item.package, item.advisory))


@dataclass(frozen=True)
class Decision:
    blocking: list[Finding]
    ignored: list[tuple[Finding, IgnoreEntry]]
    below_threshold: list[Finding]
    expired: list[IgnoreEntry]
    unused: list[IgnoreEntry]


def decide(
    findings: Sequence[Finding],
    ignores: Sequence[IgnoreEntry],
    min_severity: str | None,
    today: dt.date,
) -> Decision:
    """Split findings; ``min_severity=None`` means every finding counts (no severity known)."""
    active = [entry for entry in ignores if entry.expires >= today]
    blocking: list[Finding] = []
    ignored: list[tuple[Finding, IgnoreEntry]] = []
    below: list[Finding] = []
    used: set[int] = set()
    for finding in findings:
        if finding.malicious:
            blocking.append(finding)  # never below a threshold, never ignored
            continue
        if min_severity is not None and SEVERITIES.index(finding.severity) < SEVERITIES.index(
            min_severity
        ):
            below.append(finding)
            continue
        match = next(
            (
                entry
                for entry in active
                if entry.ecosystem == finding.ecosystem
                and entry.package == finding.package
                and entry.advisory in finding.ids
            ),
            None,
        )
        if match is None:
            blocking.append(finding)
        else:
            used.add(id(match))
            ignored.append((finding, match))
    expired = [entry for entry in ignores if entry.expires < today]
    unused = [entry for entry in active if id(entry) not in used]
    return Decision(blocking, ignored, below, expired, unused)


def report(ecosystem: str, audited: int, decision: Decision, threshold: str) -> int:
    print(
        f"SCA {ecosystem}: packages audited: {audited}; threshold: {threshold}; "
        f"{len(decision.blocking)} blocking, {len(decision.ignored)} ignored, "
        f"{len(decision.below_threshold)} below threshold."
    )
    for finding in decision.below_threshold:
        print(f"  below threshold (not blocking): {finding.describe()}")
    for finding, entry in decision.ignored:
        print(f"  ignored until {entry.expires.isoformat()} ({entry.ticket}): {finding.describe()}")
    for entry in decision.expired:
        print(
            f"  warning: ignore entry {entry.advisory} for {entry.package} expired on "
            f"{entry.expires.isoformat()} and no longer applies; remove or renew it"
        )
    for entry in decision.unused:
        print(f"  warning: ignore entry {entry.advisory} for {entry.package} matches nothing")
    if decision.blocking:
        print("Blocking advisories:")
        for finding in decision.blocking:
            print(f"  - {finding.describe()}")
        if any(finding.malicious for finding in decision.blocking):
            print(
                "MALICIOUS PACKAGE (MAL-): treat as a security incident, see tech stack 8.5: "
                "remove the version, treat the build environment as compromised, rotate secrets."
            )
        print(
            "Fix: update the dependency to a fixed version. Without a fix, replace it or "
            "document a temporary ignore entry (docs/infrastructure/lieferketten-gate.md)."
        )
        return 1
    print(f"SCA {ecosystem} passed.")
    return 0


def _check_python(args: argparse.Namespace, ignores: Sequence[IgnoreEntry], today: dt.date) -> int:
    if args.requirements is None:
        source = export_requirements()
    else:
        try:
            source = args.requirements.read_text(encoding="utf-8")
        except OSError as error:
            raise InputError(f"requirements {args.requirements}: {error}") from error
    pins = pinned_requirements(source)
    groups = requirement_files(pins)
    if args.report is not None and len(groups) > 1:
        raise InputError(
            "a saved pip-audit report covers one requirements file; these requirements list "
            "a package with several versions and need one pip-audit run per file"
        )
    findings: list[Finding] = []
    with tempfile.TemporaryDirectory(prefix="sca-") as workdir:
        for number, group in enumerate(groups, start=1):
            requirements_path = Path(workdir) / f"requirements-{number}.txt"
            lines = (f"{name}=={version}\n" for name, version in group.items())
            requirements_path.write_text("".join(lines), encoding="utf-8")
            report_path = args.report
            if report_path is None:
                report_path = Path(workdir) / f"pip-audit-{number}.json"
                run_pip_audit(args.pip_audit, requirements_path, report_path)
            findings += parse_pip_audit(_read_json(report_path, "pip-audit"), group)
    findings.sort(key=lambda item: (item.package, item.version, item.advisory))
    decision = decide(findings, ignores, None, today)
    return report("pypi", len(pins), decision, "every advisory")


def _check_npm(args: argparse.Namespace, ignores: Sequence[IgnoreEntry], today: dt.date) -> int:
    data = _read_json(args.report, "npm audit") if args.report else run_npm_audit(args.project)
    findings = parse_npm_audit(data)
    decision = decide(findings, ignores, args.min_severity, today)
    total = int(data["metadata"]["dependencies"]["total"])
    return report("npm", total, decision, f"{args.min_severity} and above")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="ecosystem", required=True)
    python = sub.add_parser("python", help="audit the Python lockfile with pip-audit")
    python.add_argument(
        "--requirements", type=Path, help="pinned requirements (default: export of uv.lock)"
    )
    python_source = python.add_mutually_exclusive_group(required=True)
    python_source.add_argument("--pip-audit", help="pip-audit executable to run")
    python_source.add_argument("--report", type=Path, help="saved pip-audit JSON report")
    npm = sub.add_parser("npm", help="audit an npm lockfile with npm audit")
    npm_source = npm.add_mutually_exclusive_group(required=True)
    npm_source.add_argument("--project", type=Path, help="directory with package-lock.json")
    npm_source.add_argument("--report", type=Path, help="saved npm audit JSON report")
    npm.add_argument("--min-severity", choices=SEVERITIES, default="high")
    for command in (python, npm):
        command.add_argument("--ignores", type=Path, required=True, help="ignore list (TOML)")
        command.add_argument("--today", type=dt.date.fromisoformat, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    today = args.today or dt.datetime.now(tz=dt.UTC).date()
    try:
        ignores = load_ignores(args.ignores, today)
        if args.ecosystem == "python":
            return _check_python(args, ignores, today)
        return _check_npm(args, ignores, today)
    except InputError as error:
        print(f"SCA check could not run: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
