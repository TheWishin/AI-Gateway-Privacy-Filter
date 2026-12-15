"""Mandatory D1 cases of the canary leak suite (section 12 rule 1): CL-01, CL-02, CL-03, CL-04,
CL-06, CL-10, CL-13, CL-16 and the positive control PK-2 for the present sinks. CL-07 (browser
storage) is covered by the E2E suite. Assertion messages name cases, sinks and canary ids only,
never values.
"""

from __future__ import annotations

import json

import pytest

from tests.security.canary_leak_d1.run import COVERED_ELSEWHERE, NOT_IN_D1, SINKS, RunResult

SKIP_REASON = "Regel-Scanner (D1-03) oder Pipeline (D1-05) noch nicht integriert"


def _leaks(run: RunResult, case_id: str) -> list[str]:
    """Ids, classes, sinks and masked locators of findings outside registered places."""
    return sorted(
        {
            f"{f.canary_id}/{f.cls} in {f.sink} ({run.safe(f.locator)}, {f.form})"
            for f in run.disallowed_for(case_id)
        }
    )


def _assert_case(run: RunResult, case_id: str) -> None:
    """Leak findings always count (fail closed must be leak-free too). Without the real privacy
    core, the checks that need it are not evaluated and the test skips after asserting the rest,
    so a partly verified case never shows as passed."""
    leaks = _leaks(run, case_id)
    assert not leaks, f"{case_id}: Funde ausserhalb registrierter Fundorte: {leaks}"
    checks = run.checks_for(case_id)
    failed = [check.description for check in checks if not check.passed and run.evaluated(check)]
    assert not failed, f"{case_id}: fachlich fehlgeschlagen: {failed}"
    missing = run.missing_for(case_id)
    assert not missing, f"{case_id}: Lebendnachweis fehlt: {missing}"
    if case_id in run.report["skipped_cases"]:
        deferred = sum(1 for check in checks if not run.evaluated(check))
        pytest.skip(f"{case_id}: {SKIP_REASON}: {deferred} Prüfungen nicht ausgewertet")


def test_baseline_has_no_findings(canary_run: RunResult) -> None:
    rows = sorted({f"{f.canary_id} in {f.sink}" for f in canary_run.baseline_findings})
    assert not rows, f"Baseline-Fund (INVALID): {rows}"


def test_collectors_ran_on_every_present_sink(canary_run: RunResult) -> None:
    assert not canary_run.collector_errors, f"Kollektor-Fehler: {canary_run.collector_errors}"
    empty = [sink for sink in SINKS if canary_run.sink_bytes[sink] == 0]
    assert not empty, f"Senken ohne durchsuchte Bytes: {empty}"


def test_cl01_success_with_transformation(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-01")


def test_cl02_policy_block(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-02")


def test_cl03_provider_answer_with_new_values(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-03")


def test_cl04_preview(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-04")


def test_cl06_gateway_key_lifecycle(canary_run: RunResult) -> None:
    """Issue, show once, use, wrong and malformed key, control plane refusal, revoke, logout;
    admin password and pepper nowhere; key prefix only in the key table and key responses;
    session id and CSRF token only in the login response."""
    _assert_case(canary_run, "CL-06")


def test_cl06_provider_keys(canary_run: RunResult) -> None:
    """Provider keys (environment and write-only admin input) only in the auth header of SK-14."""
    _assert_case(canary_run, "CL-06-P")


def test_cl10_validation_errors(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-10")


def test_cl13_exceptions_with_input(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-13")


def test_cl16_provider_failures(canary_run: RunResult) -> None:
    _assert_case(canary_run, "CL-16")


def test_pk2_control_found_in_every_sink(canary_run: RunResult) -> None:
    """Each present sink holds its own control value, found by the checker, and the control
    values stay in their sink and its registered follow-up sinks."""
    missing = [
        f"{canary_id} in {sink}" for canary_id, case, sink in canary_run.missing if case == "PK-2"
    ]
    assert not missing, f"Kontrollwert fehlt (INVALID): {missing}"
    misplaced = _leaks(canary_run, "PK-2")
    assert not misplaced, f"Kontrollwert fehlplatziert (INVALID): {misplaced}"
    failed = [check.description for check in canary_run.checks_for("PK-2") if not check.passed]
    assert not failed, f"PK-2 fehlgeschlagen: {failed}"
    for sink in SINKS:
        assert canary_run.report["sinks"][sink]["control_found"], f"{sink}: kein Kontrollfund"


def test_no_unexpected_files(canary_run: RunResult) -> None:
    names = [canary_run.safe(name) for name in canary_run.unexpected_files]
    assert not names, f"Datei ausserhalb der Allowlist: {names}"


def test_report_without_values(canary_run: RunResult) -> None:
    """The report carries ids, sinks and counts only; absent sinks are not reported as clean."""
    text = canary_run.report_path.read_text(encoding="utf-8")
    report = json.loads(text)
    leaked = [
        c.canary_id for c in canary_run.register.canaries if not c.hash_only and c.nonce in text
    ]
    assert not leaked, f"Bericht enthält Werte: {leaked}"
    assert report["not_present_in_d1"] == NOT_IN_D1
    assert report["covered_elsewhere"] == COVERED_ELSEWHERE
    for sink in [*NOT_IN_D1, *COVERED_ELSEWHERE]:
        assert sink not in report["sinks"], f"{sink} darf nicht als «kein Fund» erscheinen"
    assert report["status"] in {"GREEN", "RED", "INVALID"}


def test_run_status(canary_run: RunResult) -> None:
    status = canary_run.report["status"]
    assert status == "GREEN", f"Status {status}, Bericht: {canary_run.report_path.name}"
    if not canary_run.report["complete"]:
        pytest.skip(f"{SKIP_REASON}: {canary_run.report['skipped_cases']}")
