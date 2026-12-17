"""One product version everywhere (beta release 0.1.0-beta.1).

The display version (``gateway.version.PRODUCT_VERSION``, ``apps/web/package.json`` and its
lockfile) is a semantic version with an optional pre-release part; the Python packages of the
workspace carry it in PEP 440 form. A release that bumps one place and forgets another would ship
a start banner, a console and a package name that disagree.
"""

from __future__ import annotations

import importlib.metadata
import json
import re
import tomllib

import pytest
from gateway.version import PRODUCT_VERSION

from tests.conftest import REPO_ROOT

#: The root project and the four members of the uv workspace.
PYPROJECTS = (
    "pyproject.toml",
    "apps/gateway/pyproject.toml",
    "packages/privacy/pyproject.toml",
    "packages/inference/pyproject.toml",
    "tools/fake_provider/pyproject.toml",
)
#: Distribution names of the workspace in uv.lock (the root project is virtual).
WORKSPACE_PACKAGES = {"gateway-ai", "gateway", "gw-privacy", "gw-inference", "fake-provider"}
DISPLAY_VERSION = re.compile(
    r"(?P<release>\d+\.\d+\.\d+)(?:-(?P<phase>alpha|beta|rc)\.(?P<number>\d+))?"
)
PEP440_PHASE = {"alpha": "a", "beta": "b", "rc": "rc"}


def pep440(version: str) -> str:
    """``0.1.0-beta.1`` -> ``0.1.0b1``; a final release stays as it is."""
    match = DISPLAY_VERSION.fullmatch(version)
    assert match is not None, f"not a display version: {version!r}"
    if match["phase"] is None:
        return match["release"]
    return f"{match['release']}{PEP440_PHASE[match['phase']]}{match['number']}"


@pytest.mark.parametrize(
    ("display", "expected"),
    [
        ("0.1.0-beta.1", "0.1.0b1"),
        ("0.2.0-alpha.3", "0.2.0a3"),
        ("1.0.0-rc.12", "1.0.0rc12"),
        ("1.0.0", "1.0.0"),
    ],
)
def test_display_version_maps_to_pep_440(display: str, expected: str) -> None:
    assert pep440(display) == expected


@pytest.mark.parametrize("version", ["0.1.0b1", "0.1.0-beta", "0.1.0-preview.1", "v0.1.0", "0.1"])
def test_other_version_forms_are_not_display_versions(version: str) -> None:
    assert DISPLAY_VERSION.fullmatch(version) is None


def test_product_version_is_the_beta_display_version() -> None:
    assert DISPLAY_VERSION.fullmatch(PRODUCT_VERSION) is not None
    assert PRODUCT_VERSION == "0.1.0-beta.1"


@pytest.mark.parametrize("path", PYPROJECTS)
def test_every_pyproject_carries_the_product_version(path: str) -> None:
    project = tomllib.loads((REPO_ROOT / path).read_text(encoding="utf-8"))["project"]
    assert project["version"] == pep440(PRODUCT_VERSION)


def test_web_package_and_its_lockfile_carry_the_product_version() -> None:
    web = REPO_ROOT / "apps" / "web"
    package = json.loads((web / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((web / "package-lock.json").read_text(encoding="utf-8"))
    assert package["version"] == PRODUCT_VERSION
    assert lock["version"] == PRODUCT_VERSION
    assert lock["packages"][""]["version"] == PRODUCT_VERSION


def test_uv_lock_records_the_product_version_for_the_workspace() -> None:
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
    versions = {
        package["name"]: package["version"]
        for package in lock["package"]
        if package["name"] in WORKSPACE_PACKAGES
    }
    assert versions == dict.fromkeys(WORKSPACE_PACKAGES, pep440(PRODUCT_VERSION))


def test_installed_gateway_distribution_has_the_product_version() -> None:
    assert importlib.metadata.version("gateway") == pep440(PRODUCT_VERSION)
