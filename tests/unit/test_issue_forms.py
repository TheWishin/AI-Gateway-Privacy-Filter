"""The beta feedback form (.github/ISSUE_TEMPLATE) asks for invented data only.

The repository and its issues are public. The form asks for the version, the system, what
the tester did and what happened, and requires two confirmations: only invented data, and
no passwords, API keys or real personal data. Pasted terminal output must not contain the
password or an API key, and the user name in paths is replaced by NAME. Security problems
take the way that SECURITY.md describes, not a feedback issue; config.yml links the security
policy and keeps blank issues (the fallback of SECURITY.md is an issue without details). The
form sets no labels. German texts use Swiss spelling; the repository hygiene check reads
Markdown only, so this test reads the issue templates for the sharp s.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = REPO_ROOT / ".github" / "ISSUE_TEMPLATE"
FORM = TEMPLATES / "beta-rueckmeldung.yml"
CONFIG = TEMPLATES / "config.yml"
SHARP_S = "\N{LATIN SMALL LETTER SHARP S}"
# The fields of the form with an id, in order, and their types.
FIELDS = {
    "version": "input",
    "betriebssystem": "dropdown",
    "art": "dropdown",
    "schritte": "textarea",
    "ergebnis": "textarea",
    "ausgabe": "textarea",
    "bestaetigung": "checkboxes",
}


def load(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def fields() -> dict[str, dict[str, Any]]:
    body = load(FORM)["body"]
    ids = [element["id"] for element in body if "id" in element]
    assert len(ids) == len(set(ids)), ids
    return {element["id"]: element for element in body if "id" in element}


def test_form_has_the_beta_title_and_no_labels() -> None:
    form = load(FORM)
    assert set(form) == {"name", "description", "title", "body"}
    assert form["name"] == "Beta-Rückmeldung"
    assert form["title"] == "[Beta] "


def test_intro_asks_for_invented_data_and_names_the_security_policy() -> None:
    intro = load(FORM)["body"][0]
    assert intro["type"] == "markdown"
    text = intro["attributes"]["value"]
    for phrase in ("öffentlich", "erfundene Testdaten", "Passwörter", "API-Schlüssel"):
        assert phrase in text, phrase
    assert "SECURITY.md" in text
    assert "/security/policy" in text


def test_form_asks_for_version_system_kind_and_what_happened() -> None:
    form = fields()
    assert {key: element["type"] for key, element in form.items()} == FIELDS
    version = form["version"]["attributes"]
    assert version["label"] == "Version"
    assert version["placeholder"] == "0.1.0-beta.1"
    assert "«Über Gateway AI»" in version["description"]
    assert form["betriebssystem"]["attributes"]["label"] == "Betriebssystem"
    assert form["betriebssystem"]["attributes"]["options"] == [
        "macOS Apple Silicon",
        "macOS Intel",
        "Windows 11",
        "Windows 10",
        "Linux",
        "Anderes",
    ]
    assert form["art"]["attributes"]["label"] == "Art der Rückmeldung"
    assert form["art"]["attributes"]["options"] == ["Fehler", "Bedienung unklar", "Wunsch", "Lob"]
    assert form["schritte"]["attributes"]["label"] == "Was haben Sie gemacht?"
    assert form["ergebnis"]["attributes"]["label"] == "Was ist passiert, was haben Sie erwartet?"
    required = {
        key for key, element in form.items() if element.get("validations", {}).get("required")
    }
    assert required == {"version", "betriebssystem", "art", "schritte", "ergebnis"}


def test_terminal_output_is_optional_plain_text_without_the_password() -> None:
    output = fields()["ausgabe"]
    assert output["attributes"]["label"] == "Ausgabe im Terminal (optional)"
    assert output["attributes"]["render"] == "text"
    assert "validations" not in output
    description = output["attributes"]["description"]
    assert "Passwort" in description
    # Start output can hold a key typed as an argument and paths with the account name.
    assert "keine API-Schlüssel" in description
    assert (
        "Ersetzen Sie auch Ihren Benutzernamen in Pfaden "
        "(zum Beispiel C:\\Users\\Name oder /Users/name) durch NAME." in description
    )


def test_form_requires_both_confirmations() -> None:
    options = fields()["bestaetigung"]["attributes"]["options"]
    assert [option["required"] for option in options] == [True, True]
    invented, nothing_secret = (option["label"] for option in options)
    assert "nur erfundene Testdaten" in invented
    for phrase in ("keine Passwörter", "API-Schlüssel", "echten Personendaten"):
        assert phrase in nothing_secret, phrase


def test_config_keeps_blank_issues_and_links_the_security_policy() -> None:
    config = load(CONFIG)
    assert set(config) == {"blank_issues_enabled", "contact_links"}
    assert config["blank_issues_enabled"] is True
    (link,) = config["contact_links"]
    assert re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/security/policy", link["url"])
    assert "SECURITY.md" in link["about"]


def test_issue_templates_use_swiss_spelling() -> None:
    templates = sorted(TEMPLATES.iterdir())
    assert FORM in templates
    assert CONFIG in templates
    for path in templates:
        assert SHARP_S not in path.read_text(encoding="utf-8"), path.name
