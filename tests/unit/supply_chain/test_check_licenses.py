"""scripts/check_licenses.py (SEC-01): SPDX expressions, policy, SBOM components, exit codes.

All packages and SBOMs are synthetic.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest

from tests.unit.supply_chain.support import REPO_ROOT, load_script

lic = load_script("check_licenses")
selftest = load_script("supply_chain_selftest")

POLICY = REPO_ROOT / ".github" / "supply-chain" / "license-policy.toml"
TODAY = dt.date(2026, 12, 16)
ALLOWED = lic.Verdict.ALLOWED
REVIEW_REQUIRED = lic.Verdict.REVIEW_REQUIRED
NOT_LISTED = lic.Verdict.NOT_LISTED
DENIED = lic.Verdict.DENIED
GPL_CLASSIFIER = "License :: OSI Approved :: GNU General Public License (GPL)"

MINIMAL_POLICY = """
[licenses]
allowed = ["MIT", "Apache-2.0", "BSD-3-Clause"]
allowed_exceptions = ["LLVM-exception"]
denied_prefixes = ["GPL-", "AGPL-"]
review_required_prefixes = ["MPL-2.0", "LGPL-"]

[license_names]
"License :: OSI Approved :: MIT License" = "MIT"
"License :: OSI Approved :: GNU General Public License v3 (GPLv3)" = "GPL-3.0-only"

[first_party]
names = ["gateway", "gw-privacy", "gw-inference", "fake-provider"]
"""

EXCEPTION = """
[[exceptions]]
ecosystem = "pypi"
packages = ["Example_Library"]
license = "MPL-2.0"
scopes = ["runtime"]
reason = "File-level copyleft, used unmodified as a library."
expires = 2027-01-31
"""


def write_policy(tmp_path: Path, extra: str = "") -> Path:
    path = tmp_path / "policy.toml"
    path.write_text(MINIMAL_POLICY + extra, encoding="utf-8")
    return path


def component(
    name: str,
    licence: str | None = None,
    *,
    ecosystem: str = "pypi",
    version: str = "1.0.0",
    dev: bool = False,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "type": "library",
        "name": name,
        "version": version,
        "purl": f"pkg:{ecosystem}/{name}@{version}",
    }
    if licence is not None:
        entry["licenses"] = [{"license": {"id": licence}}]
    if dev:
        entry["properties"] = [{"name": lic.NPM_DEV_PROPERTY, "value": "true"}]
    return entry


def write_sbom(tmp_path: Path, name: str, components: list[dict[str, Any]]) -> Path:
    path = tmp_path / f"{name}.cdx.json"
    document = {"bomFormat": "CycloneDX", "specVersion": "1.6", "components": components}
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def parse(text: str) -> Any:
    return lic.parse_expression(text)


@pytest.fixture
def policy(tmp_path: Path) -> Any:
    return lic.load_policy(write_policy(tmp_path, EXCEPTION))


class TestExpressions:
    def test_and_binds_tighter_than_or(self) -> None:
        assert parse("MIT OR Apache-2.0 AND GPL-3.0-only") == lic.Op(
            "OR",
            (lic.Leaf("MIT"), lic.Op("AND", (lic.Leaf("Apache-2.0"), lic.Leaf("GPL-3.0-only")))),
        )

    def test_with_binds_tightest_and_parentheses_group(self) -> None:
        assert parse("(Apache-2.0 WITH LLVM-exception OR MIT) AND ISC") == lic.Op(
            "AND",
            (
                lic.Op("OR", (lic.With("Apache-2.0", "LLVM-exception"), lic.Leaf("MIT"))),
                lic.Leaf("ISC"),
            ),
        )

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "MIT AND",
            "AND MIT",
            "(MIT",
            "MIT)",
            "MIT WITH",
            "(MIT OR ISC) WITH LLVM-exception",
            "MIT / Apache-2.0",
        ],
    )
    def test_invalid_expressions_raise(self, text: str) -> None:
        with pytest.raises(ValueError):
            parse(text)

    def test_canonical_form_is_order_independent(self) -> None:
        first = lic.canonical(parse("(MIT OR Apache-2.0) AND BSD-3-Clause"))
        second = lic.canonical(parse("BSD-3-Clause AND (Apache-2.0 OR MIT OR MIT)"))
        assert first == second == "(Apache-2.0 OR MIT) AND BSD-3-Clause"

    def test_unrecognised_licence_is_quoted(self) -> None:
        assert lic.canonical(lic.Leaf("Custom Licence", recognised=False)) == '"Custom Licence"'


class TestPolicy:
    @pytest.mark.parametrize(
        ("text", "verdict"),
        [
            ("MIT", ALLOWED),
            ("mit", ALLOWED),
            ("MIT OR GPL-3.0-only", ALLOWED),
            ("MIT AND GPL-3.0-only", DENIED),
            ("MIT AND MPL-2.0", REVIEW_REQUIRED),
            ("MPL-2.0 OR GPL-3.0-only", REVIEW_REQUIRED),
            ("MPL-2.0 AND EUPL-1.2", NOT_LISTED),
            ("EUPL-1.2", NOT_LISTED),
            ("GPL-3.0-or-later", DENIED),
            ("AGPL-3.0-only", DENIED),
            ("LGPL-3.0-only", REVIEW_REQUIRED),
            ("Apache-2.0 WITH LLVM-exception", ALLOWED),
            ("Apache-2.0 WITH Other-exception", NOT_LISTED),
            ("GPL-2.0-only WITH LLVM-exception", DENIED),
        ],
    )
    def test_evaluate(self, policy: Any, text: str, verdict: Any) -> None:
        assert policy.evaluate(parse(text)) is verdict

    def test_missing_or_unrecognised_licence_is_not_listed(self, policy: Any) -> None:
        assert policy.evaluate(None) is NOT_LISTED
        assert policy.evaluate(lic.Leaf("MIT", recognised=False)) is NOT_LISTED

    def test_exception_names_are_normalised(self, policy: Any) -> None:
        (exception,) = policy.exceptions
        assert exception.packages == frozenset({"example-library"})
        assert exception.expires == dt.date(2027, 1, 31)

    @pytest.mark.parametrize(
        ("old", "new", "message"),
        [
            ('ecosystem = "pypi"', 'ecosystem = "maven"', "ecosystem"),
            ("reason = ", 'reason = "short"\nignored = ', "reason"),
            ('license = "MPL-2.0"', 'license = "MIT"', "no exception needed"),
            ('license = "MPL-2.0"', 'license = "GPL-3.0-only"', "never be excepted for runtime"),
            ('license = "MPL-2.0"', 'license = "NOASSERTION"', "never be excepted for runtime"),
            ('license = "MPL-2.0"', 'license = "EUPL-1.2"', "never be excepted for runtime"),
            ('license = "MPL-2.0"', 'license = "LicenseRef-RSAL"', "never be excepted for runtime"),
            (
                'license = "MPL-2.0"',
                'license = "Apache-2.0 WITH Commons-Clause"',
                "never be excepted for runtime",
            ),
            ('license = "MPL-2.0"', 'license = "MPL-2.0 AND"', "not an SPDX expression"),
            ('scopes = ["runtime"]', 'scopes = ["test"]', "scopes"),
            ('scopes = ["runtime"]', "scopes = []", "scopes"),
            ("expires = 2027-01-31", "expires = 2027-01-31T00:00:00Z", "TOML date"),
            ("expires = 2027-01-31", 'expires = "2027-01-31"', "TOML date"),
        ],
    )
    def test_invalid_exceptions_are_rejected(
        self, tmp_path: Path, old: str, new: str, message: str
    ) -> None:
        assert old in EXCEPTION
        path = write_policy(tmp_path, EXCEPTION.replace(old, new))
        with pytest.raises(lic.InputError, match=message):
            lic.load_policy(path)

    @pytest.mark.parametrize(
        "licence", ["GPL-3.0-only", "NOASSERTION", "EUPL-1.2", "Apache-2.0 WITH Commons-Clause"]
    )
    def test_unshippable_licence_may_be_excepted_for_dev_tools_only(
        self, tmp_path: Path, licence: str
    ) -> None:
        text = EXCEPTION.replace('license = "MPL-2.0"', f'license = "{licence}"')
        policy = lic.load_policy(write_policy(tmp_path, text.replace('"runtime"', '"dev"')))
        assert policy.exceptions[0].scopes == frozenset({"dev"})

    def test_review_required_licence_may_be_excepted_for_runtime(self, policy: Any) -> None:
        assert policy.evaluate(parse(policy.exceptions[0].license)) is REVIEW_REQUIRED
        assert policy.exceptions[0].scopes == frozenset({"runtime"})

    def test_empty_allowlist_is_rejected(self, tmp_path: Path) -> None:
        path = tmp_path / "policy.toml"
        path.write_text("[licenses]\nallowed = []\n", encoding="utf-8")
        with pytest.raises(lic.InputError, match="allowlist is empty"):
            lic.load_policy(path)


class TestRepositoryPolicy:
    def test_policy_file_is_valid_and_denies_copyleft(self) -> None:
        policy = lic.load_policy(POLICY)
        assert policy.evaluate(parse("MIT")) is ALLOWED
        assert policy.evaluate(parse("Apache-2.0 OR GPL-2.0-or-later")) is ALLOWED
        for denied in ("GPL-3.0-only", "AGPL-3.0-or-later", "SSPL-1.0", "BUSL-1.1"):
            assert policy.evaluate(parse(denied)) is DENIED
        for review_required in ("MPL-2.0", "LGPL-2.1-only", "CC-BY-4.0"):
            assert policy.evaluate(parse(review_required)) is REVIEW_REQUIRED
        for unlisted in (
            "BlueOak-1.0.0",
            "EUPL-1.2",
            "OSL-3.0",
            "LicenseRef-RSAL",
            "Apache-2.0 WITH Commons-Clause",
        ):
            assert policy.evaluate(parse(unlisted)) is NOT_LISTED
        assert policy.evaluate(None) is NOT_LISTED

    def test_runtime_exceptions_cover_only_licences_that_need_a_review(self) -> None:
        policy = lic.load_policy(POLICY)
        runtime = [item for item in policy.exceptions if "runtime" in item.scopes]
        assert runtime
        for exception in runtime:
            assert policy.evaluate(parse(exception.license)) is REVIEW_REQUIRED

    def test_every_exception_is_scoped_and_explained(self) -> None:
        for exception in lic.load_policy(POLICY).exceptions:
            assert exception.packages
            assert exception.scopes <= {"runtime", "dev"}
            assert len(exception.reason) >= lic.MIN_REASON_LENGTH

    def test_licence_selftest_passes(self) -> None:
        assert selftest.selftest_licenses() is True

    def test_first_party_names_are_the_workspace_members(self) -> None:
        members = {"gateway", "gw-privacy", "gw-inference", "fake-provider"}
        assert lic.workspace_members(REPO_ROOT) == members
        assert lic.load_policy(POLICY).first_party == members


class TestFirstParty:
    @pytest.mark.parametrize(
        ("names", "message"),
        [
            # A package without licence information must not be exempted by name.
            ('["gateway", "gw-privacy", "gw-inference", "fake-provider", "nolic"]', "nolic"),
            ('["gateway", "gw-privacy", "gw-inference"]', "missing: fake-provider"),
            ("[]", "members missing: fake-provider, gateway"),
        ],
    )
    def test_names_outside_the_workspace_or_missing_members_are_rejected(
        self, tmp_path: Path, names: str, message: str
    ) -> None:
        path = tmp_path / "policy.toml"
        text = MINIMAL_POLICY.replace(
            'names = ["gateway", "gw-privacy", "gw-inference", "fake-provider"]',
            f"names = {names}",
        )
        path.write_text(text, encoding="utf-8")
        with pytest.raises(lic.InputError, match="must equal the uv workspace members") as error:
            lic.load_policy(path)
        assert message in str(error.value)

    def test_members_are_read_from_globs_with_excludes_and_normalised(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(
            '[tool.uv.workspace]\nmembers = ["libs/*"]\nexclude = ["libs/skipped"]\n',
            encoding="utf-8",
        )
        for directory, name in (("one", "Lib_One"), ("two", "lib.two"), ("skipped", "skip")):
            (tmp_path / "libs" / directory).mkdir(parents=True)
            (tmp_path / "libs" / directory / "pyproject.toml").write_text(
                f'[project]\nname = "{name}"\n', encoding="utf-8"
            )
        assert lic.workspace_members(tmp_path) == {"lib-one", "lib-two"}
        policy = write_policy(tmp_path).read_text(encoding="utf-8")
        path = tmp_path / "other.toml"
        path.write_text(
            policy.replace(
                '["gateway", "gw-privacy", "gw-inference", "fake-provider"]',
                '["lib_one", "Lib-Two"]',
            ),
            encoding="utf-8",
        )
        assert lic.load_policy(path, workspace=tmp_path).first_party == {"lib-one", "lib-two"}

    def test_unreadable_workspace_is_an_input_error(self, tmp_path: Path) -> None:
        with pytest.raises(lic.InputError, match="cannot read the members"):
            lic.workspace_members(tmp_path)


class TestComponents:
    def test_classifier_naming_the_same_licence_adds_nothing(self, policy: Any) -> None:
        raw = {
            "licenses": [
                {"license": {"id": "MIT"}},
                {"license": {"name": "License :: OSI Approved :: MIT License"}},
            ]
        }
        assert lic.canonical(lic.component_expression(raw, policy.license_names)) == "MIT"

    @pytest.mark.parametrize(
        ("classifier", "licence", "verdict"),
        [
            (
                "License :: OSI Approved :: GNU General Public License v3 (GPLv3)",
                "GPL-3.0-only AND MIT",
                DENIED,
            ),
            (GPL_CLASSIFIER, f'"{GPL_CLASSIFIER}" AND MIT', NOT_LISTED),
        ],
    )
    def test_conflicting_classifier_is_combined_with_the_spdx_entry(
        self, policy: Any, classifier: str, licence: str, verdict: Any
    ) -> None:
        # License: MIT in the deprecated metadata next to a GPL classifier is a conflict.
        raw = {"licenses": [{"license": {"id": "MIT"}}, {"license": {"name": classifier}}]}
        expression = lic.component_expression(raw, policy.license_names)
        assert lic.canonical(expression) == licence
        assert policy.evaluate(expression) is verdict

    def test_classifier_names_count_without_spdx_entries(self, policy: Any) -> None:
        raw = {"licenses": [{"license": {"name": "License :: OSI Approved :: MIT License"}}]}
        assert lic.canonical(lic.component_expression(raw, policy.license_names)) == "MIT"

    def test_unknown_licence_name_is_not_listed(self, policy: Any) -> None:
        raw = {"licenses": [{"license": {"name": "Custom Licence 1.0"}}]}
        expression = lic.component_expression(raw, policy.license_names)
        assert expression == lic.Leaf("Custom Licence 1.0", recognised=False)
        assert policy.evaluate(expression) is NOT_LISTED

    def test_several_spdx_entries_must_all_be_allowed(self, policy: Any) -> None:
        raw = {"licenses": [{"license": {"id": "MIT"}}, {"expression": "GPL-3.0-only"}]}
        assert policy.evaluate(lic.component_expression(raw, policy.license_names)) is DENIED

    def test_component_without_licence(self) -> None:
        assert lic.component_expression({}, {}) is None

    def test_scopes_runtime_wins_and_npm_dev_property_counts(
        self, tmp_path: Path, policy: Any
    ) -> None:
        runtime = write_sbom(
            tmp_path,
            "runtime",
            [
                component("shared-lib", "MIT"),
                component("bundler-plugin", "MIT", ecosystem="npm", dev=True),
                {"name": "parent", "components": [component("nested-lib", "MIT")]},
            ],
        )
        dev = write_sbom(
            tmp_path, "dev", [component("shared-lib", "MIT"), component("lint", "MIT")]
        )
        components, _ = lic.collect_components([runtime], [dev], policy)
        scopes = {item.name: item.scope for item in components if item.ecosystem != "unknown"}
        assert scopes == {
            "shared-lib": "runtime",
            "bundler-plugin": "dev",
            "nested-lib": "runtime",
            "lint": "dev",
        }

    def test_local_workspace_package_is_skipped_but_registry_namesake_is_not(
        self, tmp_path: Path, policy: Any
    ) -> None:
        local = {
            "type": "library",
            "name": "gateway",
            "version": "0.1.0",
            "externalReferences": [{"type": "distribution", "url": "file:///work/repo"}],
        }
        sbom = write_sbom(tmp_path, "runtime", [local, component("gateway", "GPL-3.0-only")])
        components, skipped = lic.collect_components([sbom], [], policy)
        assert skipped == ["gateway 0.1.0"]
        assert [(item.name, item.license_text) for item in components] == [
            ("gateway", "GPL-3.0-only")
        ]

    @pytest.mark.parametrize(
        ("document", "message"),
        [
            ({"bomFormat": "CycloneDX", "components": []}, "no components"),
            ({"spdxVersion": "SPDX-2.3", "packages": []}, "not a CycloneDX"),
        ],
    )
    def test_empty_or_foreign_sbom_is_rejected(
        self, tmp_path: Path, document: dict[str, Any], message: str
    ) -> None:
        path = tmp_path / "sbom.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        with pytest.raises(lic.InputError, match=message):
            lic.read_sbom(path)


class TestExceptions:
    def _component(self, name: str, licence: str, scope: str = "runtime") -> Any:
        return lic.Component("pypi", name, "1.0.0", scope, parse(licence))

    def test_exception_covers_exact_package_licence_and_scope(self, policy: Any) -> None:
        outcome = lic.evaluate_component(
            self._component("example-library", "MPL-2.0"), policy, TODAY
        )
        assert outcome.ok and outcome.exception is policy.exceptions[0]

    def test_exception_does_not_cover_another_licence(self, policy: Any) -> None:
        component = self._component("example-library", "MPL-2.0 AND LGPL-3.0-only")
        outcome = lic.evaluate_component(component, policy, TODAY)
        assert not outcome.ok
        assert "SBOM declares another licence" in outcome.note

    def test_exception_does_not_cover_another_package(self, policy: Any) -> None:
        outcome = lic.evaluate_component(self._component("other-library", "MPL-2.0"), policy, TODAY)
        assert not outcome.ok
        assert outcome.note == "licence needs a review, allowed only with a documented exception"

    def test_unlisted_licence_fails_without_exception(self, policy: Any) -> None:
        outcome = lic.evaluate_component(
            self._component("other-library", "EUPL-1.2"), policy, TODAY
        )
        assert not outcome.ok
        assert outcome.note == "licence not on the allowlist"

    def test_exception_does_not_cover_another_scope(self, policy: Any) -> None:
        component = self._component("example-library", "MPL-2.0", scope="dev")
        outcome = lic.evaluate_component(component, policy, TODAY)
        assert not outcome.ok
        assert "does not cover the scope dev" in outcome.note

    def test_expired_exception_no_longer_applies(self, policy: Any) -> None:
        component = self._component("example-library", "MPL-2.0")
        outcome = lic.evaluate_component(component, policy, dt.date(2027, 2, 1))
        assert not outcome.ok
        assert "expired on 2027-01-31" in outcome.note

    def test_denied_dev_licence_needs_an_exception(self, policy: Any) -> None:
        component = self._component("lint-tool", "GPL-3.0-only", scope="dev")
        outcome = lic.evaluate_component(component, policy, TODAY)
        assert not outcome.ok
        assert "dev-only tool needs a reviewed exception" in outcome.note


class TestMain:
    def _run(self, *args: str) -> int:
        return int(lic.main(["--policy", str(POLICY), *args, "--today", TODAY.isoformat()]))

    def test_compliant_sbom_passes(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        sbom = write_sbom(tmp_path, "runtime", [component("requests-like", "Apache-2.0")])
        assert self._run("--runtime-sbom", str(sbom)) == 0
        assert "Licence check passed." in capsys.readouterr().out

    def test_planted_copyleft_and_unlicensed_dependencies_fail(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        sbom = write_sbom(
            tmp_path,
            "runtime",
            [
                component("planted-copyleft", "GPL-3.0-only"),
                component("planted-unlicensed", ecosystem="npm"),
                component("permissive-lib", "MIT"),
            ],
        )
        assert self._run("--runtime-sbom", str(sbom)) == 1
        violations = capsys.readouterr().out.split("Licence violations:")[1]
        assert "pypi planted-copyleft 1.0.0 [runtime]: GPL-3.0-only (denied licence" in violations
        assert "npm planted-unlicensed 1.0.0 [runtime]: NOASSERTION" in violations
        assert "permissive-lib" not in violations

    def test_classifier_conflict_fails_the_check(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        planted = component("conflicting-lib", "MIT")
        planted["licenses"].append({"license": {"name": GPL_CLASSIFIER}})
        sbom = write_sbom(tmp_path, "runtime", [planted])
        assert self._run("--runtime-sbom", str(sbom)) == 1
        violations = capsys.readouterr().out.split("Licence violations:")[1]
        assert f'conflicting-lib 1.0.0 [runtime]: "{GPL_CLASSIFIER}" AND MIT' in violations

    def test_unusable_input_exits_with_2(self, tmp_path: Path) -> None:
        assert self._run("--runtime-sbom", str(tmp_path / "missing.json")) == 2

    def test_an_sbom_is_required(self) -> None:
        with pytest.raises(SystemExit) as exit_info:
            lic.main(["--policy", str(POLICY)])
        assert exit_info.value.code == 2
