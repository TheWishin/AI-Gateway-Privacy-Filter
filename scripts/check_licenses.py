#!/usr/bin/env python3
"""Licence policy check over CycloneDX SBOMs (SEC-01).

The CI generates CycloneDX SBOMs for the Python and the web dependencies. This script
compares every third-party component with the policy file:

* a licence expression that the allowlist satisfies passes;
* every other licence fails unless a documented exception covers exactly this package,
  licence and scope;
* only a licence that the policy marks as needing a review (``review_required_prefixes``,
  for example MPL-2.0) can be excepted for shipped (runtime) code. A missing or unknown
  licence, any other licence outside the allowlist and a denied licence (copyleft and
  similar) can be excepted for development tools only.

Every component of a ``--runtime-sbom`` has the scope ``runtime`` unless npm marks it as
a development dependency; components that appear only in a ``--dev-sbom`` have the scope
``dev``. Workspace packages of this repository are skipped when the SBOM shows a local
source (their licence decision is pending, see README). The policy names them in
``first_party.names``, which must equal the members of the uv workspace, so the list
cannot exempt any other package.

The output names ecosystem, package, version, scope and licence only. Exit codes: 0 all
components comply, 1 at least one violation, 2 unusable input (missing, invalid or empty
SBOM, invalid policy).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import IntEnum
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCOPES = ("runtime", "dev")
ECOSYSTEMS = ("pypi", "npm")
NPM_DEV_PROPERTY = "cdx:npm:package:development"
NO_ASSERTION = "NOASSERTION"
MIN_REASON_LENGTH = 20


class InputError(Exception):
    """Unusable input or policy; the check exits with code 2."""


class Verdict(IntEnum):
    """Result of a licence expression against the policy, ordered from best to worst."""

    ALLOWED = 0
    REVIEW_REQUIRED = 1
    NOT_LISTED = 2
    DENIED = 3


# --- SPDX licence expressions --------------------------------------------------------


@dataclass(frozen=True)
class Leaf:
    """A single licence: an SPDX id, a LicenseRef or an unrecognised licence name."""

    license: str
    recognised: bool = True


@dataclass(frozen=True)
class With:
    """A licence with an SPDX licence exception, for example ``Apache-2.0 WITH LLVM-exception``."""

    license: str
    exception: str


@dataclass(frozen=True)
class Op:
    """A conjunction (``AND``) or disjunction (``OR``) of two or more expressions."""

    operator: str
    operands: tuple[Expr, ...]


Expr = Leaf | With | Op

_TOKEN = re.compile(r"\s*(\(|\)|[A-Za-z0-9][A-Za-z0-9.:+-]*)")
_OPERATORS = {"AND", "OR", "WITH"}


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    position = 0
    stripped = text.strip()
    while position < len(stripped):
        match = _TOKEN.match(stripped, position)
        if match is None:
            raise ValueError(f"unexpected character at position {position}")
        tokens.append(match.group(1))
        position = match.end()
    return tokens


class _Parser:
    """Recursive descent parser for SPDX expressions (WITH binds tighter than AND, AND than OR)."""

    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._index = 0

    def parse(self) -> Expr:
        if not self._tokens:
            raise ValueError("empty expression")
        expression = self._disjunction()
        if self._index != len(self._tokens):
            raise ValueError(f"unexpected token {self._tokens[self._index]!r}")
        return expression

    def _peek_operator(self) -> str | None:
        if self._index < len(self._tokens):
            token = self._tokens[self._index].upper()
            if token in _OPERATORS:
                return token
        return None

    def _disjunction(self) -> Expr:
        operands = [self._conjunction()]
        while self._peek_operator() == "OR":
            self._index += 1
            operands.append(self._conjunction())
        return operands[0] if len(operands) == 1 else Op("OR", tuple(operands))

    def _conjunction(self) -> Expr:
        operands = [self._with()]
        while self._peek_operator() == "AND":
            self._index += 1
            operands.append(self._with())
        return operands[0] if len(operands) == 1 else Op("AND", tuple(operands))

    def _with(self) -> Expr:
        atom = self._atom()
        if self._peek_operator() != "WITH":
            return atom
        self._index += 1
        if not isinstance(atom, Leaf):
            raise ValueError("WITH must follow a single licence")
        return With(atom.license, self._identifier())

    def _atom(self) -> Expr:
        if self._index >= len(self._tokens):
            raise ValueError("expression ends early")
        if self._tokens[self._index] == "(":
            self._index += 1
            inner = self._disjunction()
            if self._index >= len(self._tokens) or self._tokens[self._index] != ")":
                raise ValueError("missing closing parenthesis")
            self._index += 1
            return inner
        return Leaf(self._identifier())

    def _identifier(self) -> str:
        if self._index >= len(self._tokens):
            raise ValueError("expression ends early")
        token = self._tokens[self._index]
        if token in {"(", ")"} or token.upper() in _OPERATORS:
            raise ValueError(f"expected a licence identifier, got {token!r}")
        self._index += 1
        return token


def parse_expression(text: str) -> Expr:
    """Parse an SPDX licence expression; raises ValueError if it is not one."""
    return _Parser(_tokenize(text)).parse()


def _flatten(expression: Op) -> list[Expr]:
    operands: list[Expr] = []
    for operand in expression.operands:
        if isinstance(operand, Op) and operand.operator == expression.operator:
            operands.extend(_flatten(operand))
        else:
            operands.append(operand)
    return operands


def canonical(expression: Expr) -> str:
    """Order-independent text form, used to compare an SBOM licence with an exception."""
    if isinstance(expression, Leaf):
        return expression.license if expression.recognised else f'"{expression.license}"'
    if isinstance(expression, With):
        return f"{expression.license} WITH {expression.exception}"
    parts: dict[str, str] = {}
    for operand in _flatten(expression):
        text = canonical(operand)
        if isinstance(operand, Op) and " " in text:
            text = f"({text})"
        parts.setdefault(text.casefold(), text)
    ordered = sorted(parts.values(), key=str.casefold)
    return ordered[0] if len(ordered) == 1 else f" {expression.operator} ".join(ordered)


# --- Policy -------------------------------------------------------------------------


@dataclass(frozen=True)
class LicenseException:
    """A documented exception for packages whose licence the allowlist does not cover."""

    ecosystem: str
    packages: frozenset[str]
    license: str
    scopes: frozenset[str]
    reason: str
    expires: dt.date | None


@dataclass(frozen=True)
class Policy:
    allowed: frozenset[str]
    allowed_exceptions: frozenset[str]
    denied_prefixes: tuple[str, ...]
    review_prefixes: tuple[str, ...]
    license_names: Mapping[str, str]
    first_party: frozenset[str]
    exceptions: tuple[LicenseException, ...]

    def classify(self, license_id: str) -> Verdict:
        key = license_id.casefold()
        if key in self.allowed:
            return Verdict.ALLOWED
        if key.startswith(self.denied_prefixes):
            return Verdict.DENIED
        if key.startswith(self.review_prefixes):
            return Verdict.REVIEW_REQUIRED
        return Verdict.NOT_LISTED

    def evaluate(self, expression: Expr | None) -> Verdict:
        if expression is None:
            return Verdict.NOT_LISTED
        if isinstance(expression, Leaf):
            return (
                self.classify(expression.license) if expression.recognised else Verdict.NOT_LISTED
            )
        if isinstance(expression, With):
            exception_ok = expression.exception.casefold() in self.allowed_exceptions
            base = self.classify(expression.license)
            return base if exception_ok else max(base, Verdict.NOT_LISTED)
        verdicts = [self.evaluate(operand) for operand in expression.operands]
        return max(verdicts) if expression.operator == "AND" else min(verdicts)


def normalize_name(ecosystem: str, name: str) -> str:
    """PyPI names are compared after PEP 503 normalization, npm names as written."""
    if ecosystem == "pypi":
        return re.sub(r"[-_.]+", "-", name).lower()
    return name


def _string_list(table: Mapping[str, Any], key: str, where: str) -> list[str]:
    value = table.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise InputError(f"{where}: '{key}' must be a list of non-empty strings")
    return value


def _exception_license(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{where}: 'license' must be a non-empty string")
    if value.strip() == NO_ASSERTION:
        return NO_ASSERTION
    try:
        return canonical(parse_expression(value))
    except ValueError as error:
        raise InputError(f"{where}: 'license' is not an SPDX expression ({error})") from error


def _load_exception(raw: object, index: int, policy: Policy) -> LicenseException:
    where = f"exceptions[{index}]"
    if not isinstance(raw, Mapping):
        raise InputError(f"{where}: expected a table")
    ecosystem = raw.get("ecosystem")
    if ecosystem not in ECOSYSTEMS:
        raise InputError(f"{where}: 'ecosystem' must be one of {', '.join(ECOSYSTEMS)}")
    packages = _string_list(raw, "packages", where)
    scopes = _string_list(raw, "scopes", where)
    if not packages or not scopes or not set(scopes) <= set(SCOPES):
        raise InputError(f"{where}: needs packages and scopes out of {', '.join(SCOPES)}")
    reason = raw.get("reason")
    if not isinstance(reason, str) or len(reason.strip()) < MIN_REASON_LENGTH:
        raise InputError(f"{where}: 'reason' must explain the exception")
    expires = raw.get("expires")
    if expires is not None and (
        not isinstance(expires, dt.date) or isinstance(expires, dt.datetime)
    ):
        raise InputError(f"{where}: 'expires' must be a TOML date (YYYY-MM-DD)")
    license_text = _exception_license(raw.get("license"), where)
    verdict = (
        Verdict.NOT_LISTED
        if license_text == NO_ASSERTION
        else policy.evaluate(parse_expression(license_text))
    )
    if verdict is Verdict.ALLOWED:
        raise InputError(f"{where}: licence {license_text} is allowed, no exception needed")
    if verdict is Verdict.DENIED and "runtime" in scopes:
        raise InputError(f"{where}: a denied licence can never be excepted for runtime code")
    if verdict is Verdict.NOT_LISTED and "runtime" in scopes:
        raise InputError(
            f"{where}: a missing, unknown or unlisted licence can never be excepted for "
            "runtime code; only licences in review_required_prefixes can"
        )
    return LicenseException(
        ecosystem=ecosystem,
        packages=frozenset(normalize_name(ecosystem, name) for name in packages),
        license=license_text,
        scopes=frozenset(scopes),
        reason=reason.strip(),
        expires=expires,
    )


def workspace_members(root: Path) -> frozenset[str]:
    """Normalized names of the uv workspace members ([tool.uv.workspace] in pyproject.toml)."""
    pyproject = root / "pyproject.toml"
    try:
        workspace = tomllib.loads(pyproject.read_text(encoding="utf-8"))["tool"]["uv"]["workspace"]
        excluded = {path for pattern in workspace.get("exclude", []) for path in root.glob(pattern)}
        names: set[str] = set()
        for pattern in workspace["members"]:
            for member in sorted(set(root.glob(pattern)) - excluded):
                if member.is_dir():
                    project = tomllib.loads((member / "pyproject.toml").read_text(encoding="utf-8"))
                    names.add(normalize_name("pypi", project["project"]["name"]))
    except (OSError, KeyError, TypeError, tomllib.TOMLDecodeError) as error:
        raise InputError(f"workspace {pyproject}: cannot read the members ({error!r})") from error
    if not names:
        raise InputError(f"workspace {pyproject}: no members")
    return frozenset(names)


def _first_party(first_party: Mapping[str, Any], workspace: Path) -> frozenset[str]:
    """The first-party names: exactly the workspace members, never another package."""
    names = frozenset(
        normalize_name("pypi", name) for name in _string_list(first_party, "names", "first_party")
    )
    members = workspace_members(workspace)
    if names != members:
        extra = ", ".join(sorted(names - members)) or "none"
        missing = ", ".join(sorted(members - names)) or "none"
        raise InputError(
            "first_party.names must equal the uv workspace members (not members: "
            f"{extra}; members missing: {missing}); other packages are checked like any "
            "dependency"
        )
    return names


def load_policy(path: Path, workspace: Path = REPO_ROOT) -> Policy:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise InputError(f"policy {path}: {error}") from error
    licenses = data.get("licenses", {})
    names = data.get("license_names", {})
    if not isinstance(licenses, dict) or not isinstance(names, dict):
        raise InputError(f"policy {path}: 'licenses' and 'license_names' must be tables")
    if not all(isinstance(value, str) for value in names.values()):
        raise InputError(f"policy {path}: 'license_names' values must be strings")
    allowed = _string_list(licenses, "allowed", "licenses")
    if not allowed:
        raise InputError(f"policy {path}: the allowlist is empty")
    first_party = data.get("first_party", {})
    if not isinstance(first_party, dict):
        raise InputError(f"policy {path}: 'first_party' must be a table")
    policy = Policy(
        allowed=frozenset(item.casefold() for item in allowed),
        allowed_exceptions=frozenset(
            item.casefold() for item in _string_list(licenses, "allowed_exceptions", "licenses")
        ),
        denied_prefixes=tuple(
            item.casefold() for item in _string_list(licenses, "denied_prefixes", "licenses")
        ),
        review_prefixes=tuple(
            item.casefold()
            for item in _string_list(licenses, "review_required_prefixes", "licenses")
        ),
        license_names={key.strip(): value for key, value in names.items()},
        first_party=_first_party(first_party, workspace),
        exceptions=(),
    )
    raw_exceptions = data.get("exceptions", [])
    if not isinstance(raw_exceptions, list):
        raise InputError(f"policy {path}: 'exceptions' must be an array of tables")
    exceptions = tuple(
        _load_exception(raw, index, policy) for index, raw in enumerate(raw_exceptions)
    )
    return replace(policy, exceptions=exceptions)


# --- SBOM components ----------------------------------------------------------------


@dataclass(frozen=True)
class Component:
    ecosystem: str
    name: str
    version: str
    scope: str
    expression: Expr | None

    @property
    def license_text(self) -> str:
        return NO_ASSERTION if self.expression is None else canonical(self.expression)

    @property
    def label(self) -> str:
        return f"{self.ecosystem} {self.name} {self.version} [{self.scope}]"


def _ecosystem(purl: object) -> str:
    if isinstance(purl, str):
        match = re.match(r"pkg:([a-z]+)/", purl)
        if match:
            return match.group(1)
    return "unknown"


def _entry_expression(entry: Mapping[str, Any], names: Mapping[str, str]) -> Expr:
    if isinstance(entry.get("expression"), str):
        text = entry["expression"]
    else:
        licence = entry.get("license")
        if not isinstance(licence, Mapping):
            return Leaf(json.dumps(entry, sort_keys=True), recognised=False)
        if isinstance(licence.get("id"), str):
            text = licence["id"]
        elif isinstance(licence.get("name"), str):
            mapped = names.get(licence["name"].strip())
            if mapped is None:
                return Leaf(licence["name"].strip(), recognised=False)
            text = mapped
        else:
            return Leaf(json.dumps(dict(licence), sort_keys=True), recognised=False)
    try:
        return parse_expression(text)
    except ValueError:
        return Leaf(text.strip(), recognised=False)


def component_expression(raw: Mapping[str, Any], names: Mapping[str, str]) -> Expr | None:
    """Combine all licence entries of a component (AND).

    cyclonedx-py already applies PEP 639: for a package with a ``License-Expression`` it
    writes that expression alone and ignores the deprecated ``License`` field and the trove
    classifiers. Several entries therefore come from the deprecated metadata, where an SPDX
    id from the ``License`` field and a classifier are equally binding: ``License: MIT``
    next to a GPL classifier is a conflict and must not pass as MIT. A classifier name
    counts as the licence that ``license_names`` maps it to, so a classifier that names the
    licence of another entry adds nothing; an unmapped name stays unrecognised and fails.
    """
    entries = [entry for entry in raw.get("licenses") or [] if isinstance(entry, Mapping)]
    expressions: dict[str, Expr] = {}
    for entry in entries:
        expression = _entry_expression(entry, names)
        expressions.setdefault(canonical(expression).casefold(), expression)
    if not expressions:
        return None
    if len(expressions) == 1:
        return next(iter(expressions.values()))
    return Op("AND", tuple(expressions.values()))


def _walk(components: object) -> Iterator[Mapping[str, Any]]:
    if not isinstance(components, list):
        return
    for item in components:
        if isinstance(item, Mapping):
            yield item
            yield from _walk(item.get("components"))


def _is_npm_dev(raw: Mapping[str, Any]) -> bool:
    for prop in raw.get("properties") or []:
        if isinstance(prop, Mapping) and prop.get("name") == NPM_DEV_PROPERTY:
            return str(prop.get("value")).lower() == "true"
    return False


def _is_local(raw: Mapping[str, Any]) -> bool:
    if raw.get("purl"):
        return False
    references = raw.get("externalReferences") or []
    return any(
        isinstance(ref, Mapping) and str(ref.get("url", "")).startswith("file:")
        for ref in references
    )


def read_sbom(path: Path) -> list[Mapping[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise InputError(f"SBOM {path}: {error}") from error
    if not isinstance(data, Mapping) or data.get("bomFormat") != "CycloneDX":
        raise InputError(f"SBOM {path}: not a CycloneDX document")
    components = list(_walk(data.get("components")))
    if not components:
        raise InputError(f"SBOM {path}: no components, refusing to pass an empty SBOM")
    return components


def collect_components(
    runtime_sboms: Sequence[Path], dev_sboms: Sequence[Path], policy: Policy
) -> tuple[list[Component], list[str]]:
    """Return third-party components (one per package, version and licence) and skipped names."""
    found: dict[tuple[str, str, str, str], Component] = {}
    skipped: set[str] = set()
    sources = [(path, "runtime") for path in runtime_sboms] + [(path, "dev") for path in dev_sboms]
    for path, sbom_scope in sources:
        for raw in read_sbom(path):
            name = str(raw.get("name", ""))
            version = str(raw.get("version", ""))
            if normalize_name("pypi", name) in policy.first_party and _is_local(raw):
                skipped.add(f"{name} {version}")
                continue
            ecosystem = _ecosystem(raw.get("purl"))
            scope = "dev" if sbom_scope == "dev" or _is_npm_dev(raw) else "runtime"
            component = Component(
                ecosystem=ecosystem,
                name=normalize_name(ecosystem, name),
                version=version,
                scope=scope,
                expression=component_expression(raw, policy.license_names),
            )
            key = (
                component.ecosystem,
                component.name,
                component.version,
                component.license_text.casefold(),
            )
            current = found.get(key)
            if current is None or (current.scope == "dev" and scope == "runtime"):
                found[key] = component
    ordered = sorted(found.values(), key=lambda item: (item.ecosystem, item.name, item.version))
    return ordered, sorted(skipped)


# --- Evaluation ---------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    component: Component
    ok: bool
    note: str
    exception: LicenseException | None = None


def _verdict_note(component: Component, verdict: Verdict) -> str:
    if component.expression is None:
        return "no licence information"
    if verdict is Verdict.REVIEW_REQUIRED:
        return "licence needs a review, allowed only with a documented exception"
    if verdict is Verdict.NOT_LISTED:
        return "licence not on the allowlist"
    if component.scope == "runtime":
        return "denied licence (copyleft or similar), never allowed in shipped code"
    return "denied licence (copyleft or similar); a dev-only tool needs a reviewed exception"


def evaluate_component(component: Component, policy: Policy, today: dt.date) -> Outcome:
    verdict = policy.evaluate(component.expression)
    if verdict is Verdict.ALLOWED:
        return Outcome(component, ok=True, note="allowed")
    note = _verdict_note(component, verdict)
    candidates = [
        exception
        for exception in policy.exceptions
        if exception.ecosystem == component.ecosystem and component.name in exception.packages
    ]
    problems: list[str] = []
    for exception in candidates:
        if exception.license.casefold() != component.license_text.casefold():
            problems.append(f"exception covers {exception.license}, SBOM declares another licence")
        elif component.scope not in exception.scopes:
            problems.append(f"exception does not cover the scope {component.scope}")
        elif exception.expires is not None and exception.expires < today:
            problems.append(f"exception expired on {exception.expires.isoformat()}")
        else:
            return Outcome(component, ok=True, note="covered by exception", exception=exception)
    if problems:
        note = f"{note}; {'; '.join(problems)}"
    return Outcome(component, ok=False, note=note)


def run_check(
    policy: Policy,
    runtime_sboms: Sequence[Path],
    dev_sboms: Sequence[Path],
    today: dt.date,
) -> tuple[list[Outcome], list[str]]:
    components, skipped = collect_components(runtime_sboms, dev_sboms, policy)
    return [evaluate_component(component, policy, today) for component in components], skipped


def report(outcomes: Sequence[Outcome], skipped: Sequence[str], policy: Policy) -> int:
    violations = [outcome for outcome in outcomes if not outcome.ok]
    excepted = [outcome for outcome in outcomes if outcome.ok and outcome.exception]
    runtime = sum(1 for outcome in outcomes if outcome.component.scope == "runtime")
    print(
        f"Licence check: {len(outcomes)} third-party components "
        f"({runtime} runtime, {len(outcomes) - runtime} dev); "
        f"{len(skipped)} local workspace packages skipped."
    )
    print(f"  allowed by the allowlist: {len(outcomes) - len(violations) - len(excepted)}")
    print(f"  covered by an exception:  {len(excepted)}")
    print(f"  violations:               {len(violations)}")
    for outcome in excepted:
        print(f"  exception: {outcome.component.label} {outcome.component.license_text}")
    used = {id(outcome.exception) for outcome in excepted}
    for exception in policy.exceptions:
        if id(exception) not in used:
            names = ", ".join(sorted(exception.packages))
            print(f"  warning: unused exception for {exception.ecosystem} {names}, remove it")
    if violations:
        print("Licence violations:")
        for outcome in violations:
            component = outcome.component
            print(f"  - {component.label}: {component.license_text} ({outcome.note})")
        print(
            "Fix: replace the dependency, or document a reviewed exception in the policy "
            "(docs/infrastructure/lieferketten-gate.md)."
        )
        return 1
    print("Licence check passed.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--policy", type=Path, required=True, help="licence policy (TOML)")
    parser.add_argument(
        "--runtime-sbom", type=Path, action="append", default=[], help="SBOM of shipped code"
    )
    parser.add_argument(
        "--dev-sbom", type=Path, action="append", default=[], help="SBOM of dev and CI tools"
    )
    parser.add_argument("--today", type=dt.date.fromisoformat, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not args.runtime_sbom and not args.dev_sbom:
        parser.error("at least one --runtime-sbom or --dev-sbom is required")
    today = args.today or dt.datetime.now(tz=dt.UTC).date()
    try:
        policy = load_policy(args.policy)
        outcomes, skipped = run_check(policy, args.runtime_sbom, args.dev_sbom, today)
    except InputError as error:
        print(f"Licence check could not run: {error}")
        return 2
    return report(outcomes, skipped, policy)


if __name__ == "__main__":
    sys.exit(main())
