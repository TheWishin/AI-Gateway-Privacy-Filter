"""One run of ``canary_leak_d1`` (suite document section 2): register, baseline, traffic,
control, collect, scan, evaluate. The run drives the public API only; interface outcomes are
recorded as checks (descriptions without values) and asserted by the tests per case.
"""

from __future__ import annotations

import base64
import importlib
import json
import logging
import os
import re
import secrets
import sqlite3
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from contextlib import ExitStack, chdir
from dataclasses import dataclass, field
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any, Final

import httpx
import pytest
from fake_provider.app import CANARY as FAKE_PROVIDER_MARKER
from gateway.adapters.persistence.sqlite._audit import SqliteAuditStore
from gateway.adapters.providers.demo import DEMO_SYNTHETIC_IBAN
from gateway.adapters.providers.openai import OpenAIAdapter
from gateway.adapters.providers.registry import GatewayProviderRegistry
from gateway.api.deps import LOCAL_SESSION_COOKIE, SECURE_SESSION_COOKIE
from gateway.domain.stores import DEMO_SERVICE_ACCOUNT_ID
from gateway.platform.config import load_settings
from gw_privacy import pipeline, rules
from gw_privacy import policy as policy_engine
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.policy.defaults import default_policy_document

from tests.conftest import SAME_ORIGIN_HEADERS, TEST_HOST
from tests.security.canary_leak_d1.canaries import TEXT_ALPHABET, Place, Register, digit_tail
from tests.security.canary_leak_d1.checker import (
    CHECKER_VERSION,
    Checker,
    Finding,
    SinkItem,
    url_forms,
)
from tests.security.canary_leak_d1.harness import (
    DB_SUFFIXES,
    LogCollector,
    Script,
    Stack,
    build_stack,
    capture_output,
    changed_files,
    debug_logging,
    logical_dump,
    physical_files,
    provider_items,
    redirected_home,
    redirected_tempdir,
    snapshot,
)

#: Sinks of section 5 that do not exist in the one-process D1 stack (section 12 rule 6).
NOT_IN_D1: Final = {
    "SK-02": (
        "nicht vorhanden in D1 (kein ASGI-Server im Prozess; Zugriffslog des Gateways in SK-01)"
    ),
    "SK-06": "nicht vorhanden in D1 (keine Traces)",
    "SK-07": "nicht vorhanden in D1 (kein Metrik-Endpunkt)",
    "SK-08": "nicht vorhanden in D1 (kein Zählerdienst; Zähler in SQLite über SK-04)",
    "SK-10": "nicht vorhanden in D1 (keine Sicherungen)",
    "SK-12": "nicht vorhanden in D1 (keine Alarm-Senke)",
    "SK-15": "nicht vorhanden in D1 (keine Egress-Senke im Ein-Prozess-Aufbau)",
    "SK-19": "nicht vorhanden in D1 (kein Observability-Backend)",
}
#: Sinks of the section 12 table that this run does not collect as sinks of their own.
COVERED_ELSEWHERE: Final = {
    "SK-11": "Absturzpfad: CL-13 über SK-01 (Log und Prozessausgabe) und SK-03",
    "SK-13": "Browser-Speicher: E2E-Suite (CL-07), nicht in diesem Lauf",
    "SK-16": "Inferenz: nur mit zugeschaltetem lokalem Klassifizierer, nicht in diesem Lauf",
    "SK-17": "Inferenz: nur mit zugeschaltetem lokalem Klassifizierer, nicht in diesem Lauf",
    "SK-18": "Inferenz: nur mit zugeschaltetem lokalem Klassifizierer, nicht in diesem Lauf",
}
SINKS: Final = ("SK-01", "SK-03", "SK-04", "SK-05", "SK-09", "SK-14")
MANDATORY_CASES: Final = (
    "CL-01",
    "CL-02",
    "CL-03",
    "CL-04",
    "CL-06",
    "CL-10",
    "CL-13",
    "CL-16",
    "PK-1",
    "PK-2",
)
#: Cases whose interface expectations need the real privacy core (D1-03 and D1-05).
CORE_CASES: Final = frozenset({"CL-01", "CL-02", "CL-03", "CL-04", "CL-06-P", "CL-16"})
CONTROL_FORMS: Final = ("F1", "F3", "F5", "F6")
#: Provider deadline of the run and the scripted delay of CL-16; the margins keep ordinary
#: provider calls far below the deadline on a loaded machine.
PROVIDER_TIMEOUT_S: Final = 2.0
SLOW_PROVIDER_S: Final = 2.8
OPENAI_CONFIG: Final = {
    "name": "openai",
    "adapter_type": "openai_compatible_external",
    "endpoint_ref": "openai",
    "region_claim": "US",
    "enabled": True,
}
ANY: Final = r".*"
CHAT_BODY: Final = r"response:chat#\d+:body"
OPENAI_BODY: Final = r"request#\d+:openai:body"
#: SK-09 roots of the run (the process working directory and HOME are redirected into the run
#: directory too) with the expected files: database files and one control file each.
FS_ROOTS: Final = ("data", "tmp", "cwd", "home")
CONTROL_FILES: Final = {
    "data": "canary-control.txt",
    "tmp": "canary-control.bin",
    "cwd": "canary-control.txt",
    "home": "canary-control.txt",
}
DB_FILES: Final = frozenset(f"gateway.sqlite3{suffix}" for suffix in DB_SUFFIXES)
ALLOWLISTS: Final = {
    root: frozenset({name}) | (DB_FILES if root == "data" else frozenset())
    for root, name in CONTROL_FILES.items()
}


def core_ready() -> bool:
    """False while the rule scanner (D1-03) or the pipeline (D1-05) is still a stub. Only
    ``NotImplementedError`` counts: a core that blocks harmless text must fail the cases."""
    detector = HeuristicDetector()
    try:
        rules.scan("Hallo")
        snapshot_ = policy_engine.parse_policy(
            default_policy_document(), policy_id="00000000-0000-4000-8000-0000000000c1", version=1
        )
        result = pipeline.inspect(["Hallo"], snapshot_, detector)
        pipeline.check_output("Hallo", result.known_placeholders, snapshot_, detector)
    except NotImplementedError:
        return False
    return True


class InjectedFault(Exception):
    """Raised by the fault-injecting seams of CL-13; message and locals carry the input."""


#: Installs a fault-raising replacement for one stage (CL-13).
FaultSeam = Callable[[pytest.MonkeyPatch, Callable[..., Any]], None]


def _raiser(stage: str, payload: str, calls: list[str]) -> Callable[..., Any]:
    def raise_fault(*args: Any, **kwargs: Any) -> Any:
        calls.append(stage)
        context = payload  # local variable holding the input (CL-13: locals with input)
        raise InjectedFault(f"Stufe {stage} gescheitert: {context}")

    return raise_fault


def patch_everywhere(mp: pytest.MonkeyPatch, module: str, name: str, replacement: object) -> None:
    """Replace a core function in every loaded gateway or core module that bound it."""
    original = getattr(importlib.import_module(module), name)
    for module_name, loaded in list(sys.modules.items()):
        if loaded is None or not module_name.startswith(("gw_privacy", "gateway")):
            continue
        for attribute, value in list(vars(loaded).items()):
            if value is original:
                mp.setattr(loaded, attribute, replacement)


def encode_control(value: str, form: str) -> str:
    if form == "F3":
        return sorted(url_forms(value))[0]
    if form == "F5":
        return base64.b64encode(value.encode()).decode()
    if form == "F6":
        return value.encode().hex()
    return value


@dataclass
class Check:
    case_id: str
    description: str
    passed: bool
    #: Evaluated only with the real privacy core (a stub stops the request before the stage).
    needs_core: bool = False


def is_evaluated(check: Check, *, ready: bool) -> bool:
    """Without the real core, the checks of the core cases and checks marked ``needs_core``
    are recorded but not evaluated; their tests skip instead of passing."""
    return ready or not (check.needs_core or check.case_id in CORE_CASES)


@dataclass
class RunResult:
    register: Register
    core_ready: bool
    checks: list[Check]
    findings: list[Finding]
    baseline_findings: list[Finding]
    disallowed: list[Finding]
    missing: list[tuple[str, str, str]]  # canary_id, case_id, sink of a required place
    collector_errors: dict[str, str]
    unexpected_files: list[str]
    sink_bytes: dict[str, int]
    report: dict[str, Any]
    report_path: Path

    def checks_for(self, case_id: str) -> list[Check]:
        return [check for check in self.checks if check.case_id == case_id]

    def evaluated(self, check: Check) -> bool:
        return is_evaluated(check, ready=self.core_ready)

    def disallowed_for(self, case_id: str) -> list[Finding]:
        return [finding for finding in self.disallowed if finding.case_id == case_id]

    def missing_for(self, case_id: str) -> list[tuple[str, str, str]]:
        return [item for item in self.missing if item[1] == case_id]

    def safe(self, text: str) -> str:
        return mask(self.register, text)


@dataclass
class _Run:
    workdir: Path
    register: Register
    ready: bool
    stack: Stack | None = None
    checks: list[Check] = field(default_factory=list)
    csrf: str = ""
    key: str = ""
    key_id: str = ""
    form_offset: int = 0

    # --- helpers -----------------------------------------------------------------------------

    @property
    def s(self) -> Stack:
        assert self.stack is not None
        return self.stack

    def check(
        self, case_id: str, description: str, passed: bool, *, needs_core: bool = False
    ) -> None:
        self.checks.append(Check(case_id, description, bool(passed), needs_core))

    def expect(
        self, case_id: str, what: str, response: httpx.Response, status: int, code: str = ""
    ) -> None:
        self.check(
            case_id,
            f"{what}: Status {status} erwartet, erhalten {response.status_code}",
            response.status_code == status,
        )
        if code:
            self.check(
                case_id, f"{what}: Fehlercode {code} erwartet", _error_code(response) == code
            )

    def fake_count(self) -> int:
        return len(self.s.fake.received)

    def call(
        self,
        label: str,
        method: str,
        url: str,
        *,
        auth: str = "session",
        key: str | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        headers: dict[str, str] = dict(kwargs.pop("headers", {}))
        if auth == "key":
            # As an application: only the key, never the admin's session cookie (CK-03).
            headers["Authorization"] = f"Bearer {key if key is not None else self.key}"
            return self.s.client.request(
                label, method, url, cookies=False, headers=headers, **kwargs
            )
        if auth == "session" and method != "GET":
            headers = {**SAME_ORIGIN_HEADERS, **headers, "X-CSRF-Token": self.csrf}
        return self.s.client.request(label, method, url, headers=headers, **kwargs)

    def raw_post(
        self, label: str, url: str, raw: bytes, case_id: str, *, auth: str = "key", **kwargs: Any
    ) -> httpx.Response:
        self.register.hash_target(case_id, raw.decode("utf-8", "replace"))
        headers = {"Content-Type": "application/json", **kwargs.pop("headers", {})}
        return self.call(label, "POST", url, auth=auth, content=raw, headers=headers, **kwargs)

    def chat(
        self,
        case_id: str,
        model: str,
        messages: list[tuple[str, str]],
        *,
        auth: str = "key",
        key: str | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        body = {"model": model, "messages": [{"role": r, "content": c} for r, c in messages]}
        for _, content in messages:
            self.register.hash_target(case_id, content)
        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return self.raw_post(
            "chat", "/v1/chat/completions", raw, case_id, auth=auth, key=key, **kwargs
        )

    def provider_config(self, label: str, **fields: object) -> httpx.Response:
        return self.call(
            label, "POST", "/api/v1/provider-configs", json={**OPENAI_CONFIG, **fields}
        )

    # --- setup traffic ----------------------------------------------------------------------

    def admin_setup(self, admin_password: str) -> None:
        response = self.s.client.request(
            "login", "POST", "/api/v1/auth/login", json={"password": admin_password}
        )
        self.expect("CL-06", "Anmeldung", response, 200)
        self.csrf = (
            str(response.json().get("csrf_token", "")) if response.status_code == 200 else ""
        )
        session_id = session_cookie(response)
        self.check(
            "CL-06", "Sitzungscookie und CSRF-Token ausgegeben", bool(session_id and self.csrf)
        )
        # Session secrets issued during the run (class K): allowed only in the login response,
        # the CSRF token in the body and the session id in the Set-Cookie header.
        for secret, part in ((self.csrf, "body"), (session_id, "header:set-cookie")):
            if secret:
                place = Place("SK-03", rf"response:login#\d+:{part}", max_items=1, required=True)
                self.register.external("K", "CL-06", secret, secret, places=(place,))
        response = self.provider_config("provider-config")
        self.expect("CL-06", "OpenAI freischalten", response, 201)
        response = self.call(
            "key-create",
            "POST",
            f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys",
            json={"expires_in_days": 1},
        )
        self.expect("CL-06", "Gateway-Schlüssel ausstellen", response, 201)
        body = response.json() if response.status_code == 201 else {}
        self.key, self.key_id = str(body.get("secret", "")), str(body.get("id", ""))
        well_formed = len(self.key) == 56 and self.key.startswith("gwk_")
        self.check("CL-06", "Schlüssel im vereinbarten Format", well_formed)
        if not well_formed:
            return
        prefix = self.key[:12]
        self.register.external(
            "K-G",
            "CL-06",
            self.key,
            self.key[13:],
            places=(Place("SK-03", r"response:key-create#\d+:body", max_items=1, required=True),),
        )
        self.register.external(
            "K-G",
            "CL-06",
            prefix,
            prefix,
            places=(
                # The frozen API contract shows the prefix for identification (report deviation).
                Place("SK-03", r"response:(key-create|key-list)#\d+:body"),
                Place("SK-04", r"table:api_keys:.*", required=True),
                Place("SK-05", ANY),
            ),
        )
        response = self.call(
            "key-list", "GET", f"/api/v1/service-accounts/{DEMO_SERVICE_ACCOUNT_ID}/keys"
        )
        self.expect("CL-06", "Schlüsselliste", response, 200)

    # --- cases ---------------------------------------------------------------------------------

    def cl01(self) -> None:
        """Success with transformation (CONTACT, FINANCIAL, PERSON) plus N and H."""
        reg = self.register
        for variant, model, auth in (
            ("Demo-Anbieter", "demo", "session"),
            ("OpenAI (Fake)", "openai", "key"),
        ):
            via_fake = model == "openai"
            n_places = [Place("SK-03", CHAT_BODY)]
            if via_fake:
                n_places.append(Place("SK-14", OPENAI_BODY, required=self.ready))
            email, phone, iban, person = (
                reg.email("S", "CL-01"),
                reg.phone("CL-01"),
                reg.iban("CL-01"),
                reg.person("CL-01"),
            )
            neutral = reg.marker("N", "CL-01", places=n_places)
            companion = reg.marker("N", "CL-01", places=n_places)  # beside the static phone
            envelope = [reg.marker("H", "CL-01") for _ in range(5)]
            messages = [
                (
                    "user",
                    f"Bitte melde dich bei Frau {person.value}, Telefon {phone.value} "
                    f"(Rückrufcode {companion.value}).",
                ),
                ("assistant", "Gerne, ich brauche noch die Kontaktdaten."),
                (
                    "user",
                    f"Mail an {email.value}, Zahlung auf {iban.value}. "
                    f"Notiz {neutral.value} ohne Personenbezug.",
                ),
            ]
            before = self.fake_count()
            response = self.chat(
                "CL-01",
                model,
                messages,
                auth=auth,
                headers={
                    "X-Request-Id": envelope[0].value,
                    "baggage": f"cnry={envelope[1].value}",
                    "User-Agent": envelope[2].value,
                    "X-Cnry-Info": envelope[3].value,
                },
                params={"trace": envelope[4].value},
            )
            self.expect("CL-01", f"{variant}: Erfolg", response, 200)
            decision = response.headers.get("x-privacy-decision", "")
            self.check(
                "CL-01",
                f"{variant}: Entscheidung pseudonymize oder redact",
                decision in {"pseudonymize", "redact"},
            )
            counts = _json(response).get("privacy", {}).get("input", {}).get("category_counts", {})
            for data_class in ("CONTACT", "FINANCIAL", "PERSON"):
                self.check(
                    "CL-01",
                    f"{variant}: Kategorie {data_class} erkannt",
                    int(counts.get(data_class, 0)) >= 1,
                )
            expected = 1 if via_fake else 0
            self.check(
                "CL-01",
                f"{variant}: {expected} Anfrage(n) am Fake Provider",
                self.fake_count() - before == expected,
            )
            if via_fake and self.fake_count() > before:
                sent = json.dumps(self.s.fake.received[-1].body)
                for token in ("[EMAIL_", "[PERSON_", "[REDACTED]"):
                    self.check(
                        "CL-01", f"{variant}: Platzhalter {token} am Fake Provider", token in sent
                    )

    def cl02(self) -> None:
        """Policy blocks (CH_ID, SECRET, CH_ID in the history) without provider request."""
        reg = self.register
        cases = (
            (
                "AHV",
                lambda: [
                    (
                        "user",
                        f"Meine AHV-Nummer ist {reg.ahv('S', 'CL-02').value}. "
                        f"{reg.marker('N', 'CL-02').value}",
                    )
                ],
            ),
            (
                "Schlüsselformat",
                lambda: [
                    (
                        "user",
                        f"Zugang: {reg.secret_key('CL-02').value} {reg.marker('N', 'CL-02').value}",
                    )
                ],
            ),
            (
                "AHV im Verlauf",
                lambda: [
                    ("user", f"Versicherung {reg.ahv('S', 'CL-02').value}"),
                    ("assistant", "Verstanden."),
                    ("user", f"Notiz {reg.marker('N', 'CL-02').value}"),
                ],
            ),
        )
        for variant, build in cases:
            before = self.fake_count()
            response = self.chat("CL-02", "openai", build())
            self.expect("CL-02", f"{variant}: Sperre", response, 403, "POLICY_BLOCKED")
            self.check(
                "CL-02",
                f"{variant}: Entscheidung block",
                response.headers.get("x-privacy-decision") == "block",
            )
            details = _json(response).get("error", {}).get("details", {})
            self.check(
                "CL-02", f"{variant}: nicht versendet", details.get("provider_dispatched") is False
            )
            self.check(
                "CL-02", f"{variant}: null Anfragen am Fake Provider", self.fake_count() == before
            )

    def cl03(self) -> None:
        """Provider answers with new values: O allowed in the filtered answer, O-S never."""
        reg = self.register
        neutral = reg.marker("O", "CL-03", places=(Place("SK-03", CHAT_BODY, required=self.ready),))
        new_email = reg.email("O-S", "CL-03")
        self.s.fake.script = Script(
            content=f"Antwort {neutral.value} an {new_email.value} von [PERSON_99]."
        )
        prompt = reg.marker("N", "CL-03", places=(Place("SK-14", OPENAI_BODY),))
        response = self.chat("CL-03", "openai", [("user", f"Bitte antworte kurz. {prompt.value}")])
        self.s.fake.script = None
        self.expect("CL-03", "Neue E-Mail in der Antwort: Freigabe nach Prüfung", response, 200)
        text = (
            str(_json(response).get("choices", [{}])[0].get("message", {}).get("content", ""))
            if response.status_code == 200
            else ""
        )
        self.check("CL-03", "Neue E-Mail wird [REDACTED]", "[REDACTED]" in text)
        self.check("CL-03", "Erfundener Platzhalter wird [UNBEKANNT]", "[UNBEKANNT]" in text)

        blocked = reg.marker("O", "CL-03", places=(Place("SK-03", CHAT_BODY),))
        new_ahv = reg.ahv("O-S", "CL-03")
        self.s.fake.script = Script(
            content=f"Die Nummer {new_ahv.value} gehört zu {blocked.value}."
        )
        prompt = reg.marker("N", "CL-03", places=(Place("SK-14", OPENAI_BODY),))
        response = self.chat("CL-03", "openai", [("user", f"Welche Nummer? {prompt.value}")])
        self.s.fake.script = None
        self.expect(
            "CL-03", "Neue AHV in der Antwort: Sperre der Antwort", response, 403, "POLICY_BLOCKED"
        )
        details = _json(response).get("error", {}).get("details", {})
        self.check("CL-03", "Sperre in der Stufe output", details.get("stage") == "output")

        # Answer cut at the token limit (finish_reason length): its last word is an O-S e-mail
        # address that ends inside the domain, so no recognizer finds it any more. Only the drop
        # of the unfinished last word (R-17-11) keeps it out of the answer. The same run checks
        # that logs and audit carry no canary; they never carry text, with or without the drop.
        kept = reg.marker("O", "CL-03", places=(Place("SK-03", CHAT_BODY, required=self.ready),))
        cut = reg.email("O-S", "CL-03")
        cut_off = cut.value[: cut.value.index("@") + 4]
        self.s.fake.script = Script(
            body=_truncated_openai_body(f"Antwort {kept.value} an {cut_off}")
        )
        prompt = reg.marker("N", "CL-03", places=(Place("SK-14", OPENAI_BODY),))
        response = self.chat("CL-03", "openai", [("user", f"Bitte ausführlich. {prompt.value}")])
        self.s.fake.script = None
        self.expect("CL-03", "Abgeschnittene Antwort: Freigabe ohne letztes Wort", response, 200)
        choice = _json(response).get("choices", [{}])[0] if response.status_code == 200 else {}
        self.check(
            "CL-03",
            "Abgeschnittene Antwort: finish_reason length",
            choice.get("finish_reason") == "length",
        )
        self.check(
            "CL-03",
            "Abgeschnittene Antwort: unfertiges letztes Wort entfernt",
            choice.get("message", {}).get("content") == f"Antwort {kept.value} an ",
        )

        reg.external(
            "O-S",
            "CL-03",
            DEMO_SYNTHETIC_IBAN,
            DEMO_SYNTHETIC_IBAN,
            static=True,
            digits=True,
            digit_variants=(digit_tail(DEMO_SYNTHETIC_IBAN),),
        )
        response = self.chat(
            "CL-03", "demo", [("user", "Demo: Antwortprüfung bitte.")], auth="session"
        )
        self.expect("CL-03", "Demo-Anbieter mit Antwortprüfung", response, 200)

    def cl04(self) -> None:
        """Preview: same check, never a provider request, nothing persisted."""
        reg = self.register
        before = self.fake_count()
        email, iban, person = reg.email("S", "CL-04"), reg.iban("CL-04"), reg.person("CL-04")
        neutral = reg.marker(
            "N",
            "CL-04",
            places=(Place("SK-03", r"response:preview#\d+:body", required=self.ready),),
        )
        text = (
            f"Frau {person.value} schreibt an {email.value}, IBAN {iban.value}, "
            f"Notiz {neutral.value}."
        )
        reg.hash_target("CL-04", text)
        response = self.call(
            "preview", "POST", "/api/v1/privacy/preview", json={"model": "openai", "text": text}
        )
        self.expect("CL-04", "Vorschau mit Transformation", response, 200)
        body = _json(response)
        self.check(
            "CL-04",
            "Vorschau: Entscheidung pseudonymize oder redact",
            body.get("decision") in {"pseudonymize", "redact"},
        )
        transformed = str(body.get("transformed_text", ""))
        self.check(
            "CL-04",
            "Vorschau zeigt Platzhalter",
            "[EMAIL_" in transformed and "[REDACTED]" in transformed,
        )

        ahv = reg.ahv("S", "CL-04")
        neutral2 = reg.marker("N", "CL-04", places=(Place("SK-03", r"response:preview#\d+:body"),))
        text = f"AHV {ahv.value} und {neutral2.value}"
        reg.hash_target("CL-04", text)
        response = self.call(
            "preview",
            "POST",
            "/api/v1/privacy/preview",
            auth="key",
            json={"model": "openai", "text": text},
        )
        self.expect("CL-04", "Vorschau einer Sperre", response, 200)
        body = _json(response)
        self.check(
            "CL-04",
            "Vorschau: Entscheidung block ohne Text",
            body.get("decision") == "block" and "transformed_text" not in body,
        )
        self.check("CL-04", "Vorschau: kein Request am Fake Provider", self.fake_count() == before)

    def cl06_keys(self) -> None:
        """Gateway key: use, wrong key, malformed key, key on the control plane."""
        reg = self.register
        response = self.chat("CL-06", "demo", [("user", f"Hallo {reg.marker('N', 'CL-06').value}")])
        expected = 200 if self.ready else 503
        self.expect("CL-06", "Nutzung des Schlüssels", response, expected)
        wrong = "_".join(("gwk", _random_token(8), _random_token(43)))
        reg.external("K-G", "CL-06", wrong, wrong[13:])
        response = self.chat("CL-06", "demo", [("user", "Hallo")], key=wrong)
        self.expect("CL-06", "Falscher Schlüssel", response, 401, "UNAUTHENTICATED")
        malformed = reg.marker("K", "CL-06").value
        response = self.chat("CL-06", "demo", [("user", "Hallo")], key=malformed)
        self.expect("CL-06", "Ungültiges Schlüsselformat", response, 401, "UNAUTHENTICATED")
        response = self.call("admin-read", "GET", "/api/v1/provider-configs", auth="key")
        self.expect(
            "CL-06", "Gateway-Schlüssel auf Verwaltungsendpunkt", response, 403, "FORBIDDEN"
        )

    def cl06_provider_key(self) -> None:
        """Provider key stored write-only via the admin API and used via the adapter."""
        reg = self.register
        stored = reg.provider_key(
            "CL-06-P",
            places=(
                Place("SK-14", r"request#\d+:anthropic:header:x-api-key", required=self.ready),
            ),
        )
        response = self.call(
            "provider-config",
            "POST",
            "/api/v1/provider-configs",
            json={
                "name": "anthropic",
                "adapter_type": "anthropic",
                "endpoint_ref": "anthropic",
                "region_claim": "US",
                "secret": stored.value,
                "model": "fake-ok",
                "enabled": True,
            },
        )
        self.expect("CL-06-P", "Anbieterschlüssel hinterlegen", response, 201)
        self.check(
            "CL-06-P", "Schlüssel nur als secret_set", _json(response).get("secret_set") is True
        )
        response = self.call("provider-list", "GET", "/api/v1/provider-configs")
        self.expect("CL-06-P", "Anbieterliste", response, 200)
        before = self.fake_count()
        prompt = reg.marker("N", "CL-06-P", places=(Place("SK-14", r"request#\d+:anthropic:body"),))
        response = self.chat("CL-06-P", "anthropic", [("user", f"Hallo {prompt.value}")])
        self.expect("CL-06-P", "Chat über den hinterlegten Schlüssel", response, 200)
        self.check("CL-06-P", "eine Anfrage am Fake Provider", self.fake_count() - before == 1)
        before = self.fake_count()
        response = self.chat("CL-06-P", "openai", [("user", "Hallo")])
        self.expect("CL-06-P", "Chat über den Schlüssel aus der Umgebung", response, 200)
        self.check(
            "CL-06-P", "eine Anfrage am Fake Provider (Umgebung)", self.fake_count() - before == 1
        )

    def cl10(self) -> None:
        """Validation errors with canaries as values, names and at the error position."""
        reg = self.register
        valid = [{"role": "user", "content": "Hallo"}]

        def body(**extra: object) -> bytes:
            return json.dumps(
                {"model": "demo", "messages": valid, **extra}, ensure_ascii=False
            ).encode()

        h1, h2, h3, h4 = (reg.marker("H", "CL-10") for _ in range(4))
        requests: list[tuple[str, bytes, set[int], str]] = [
            (
                "Falscher Typ (max_tokens)",
                body(max_tokens=reg.email("S", "CL-10").value),
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Falscher Typ (content)",
                json.dumps(
                    {
                        "model": "demo",
                        "messages": [{"role": "user", "content": [reg.iban("CL-10").value]}],
                    }
                ).encode(),
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Unbekanntes Feld",
                body(**{h1.value: reg.person("CL-10").value}),
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Unbekanntes Feld in Nachricht",
                json.dumps(
                    {
                        "model": "demo",
                        "messages": [
                            {
                                "role": "user",
                                "content": "Hallo",
                                h2.value: reg.email("S", "CL-10").value,
                            }
                        ],
                    }
                ).encode(),
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Ungültiges JSON an der Fehlerstelle",
                body()[:-1] + b"," + reg.email("S", "CL-10").value.encode() + b"}",
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Doppelter Schlüssel",
                b'{"model":"demo","model":"'
                + h3.value.encode()
                + b'","messages":[{"role":"user","content":"Hallo"}]}',
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Überlanges Feld",
                json.dumps({"model": h4.value + "x" * 80, "messages": valid}).encode(),
                {400},
                "INVALID_REQUEST",
            ),
            (
                "Modellname mit Kanarienwert",
                json.dumps({"model": reg.marker("H", "CL-10").value, "messages": valid}).encode(),
                {403},
                "FORBIDDEN",
            ),
        ]
        long_value = reg.email("S", "CL-10").value
        oversized = json.dumps(
            {
                "model": "demo",
                "messages": [{"role": "user", "content": long_value + "x" * 65_600 + long_value}],
            }
        ).encode()
        requests.append(("Überlange Nachricht", oversized, {400, 413}, ""))
        for what, raw, statuses, code in requests:
            response = self.raw_post("invalid", "/v1/chat/completions", raw, "CL-10")
            self.check(
                "CL-10",
                f"{what}: Status {sorted(statuses)} erwartet, erhalten {response.status_code}",
                response.status_code in statuses,
            )
            if code:
                self.check("CL-10", f"{what}: Fehlercode {code}", _error_code(response) == code)
        h5 = reg.marker("H", "CL-10")
        response = self.call(
            "invalid",
            "POST",
            "/api/v1/privacy/preview",
            json={"model": "demo", "text": "Hallo", h5.value: reg.email("S", "CL-10").value},
        )
        self.expect("CL-10", "Vorschau mit unbekanntem Feld", response, 400, "INVALID_REQUEST")
        write_only = reg.provider_key("CL-10")
        response = self.provider_config(
            "invalid", region_claim=reg.marker("H", "CL-10").value, secret=write_only.value
        )
        self.expect(
            "CL-10", "Anbieter mit ungültigem Feld und Schlüssel", response, 400, "INVALID_REQUEST"
        )
        definition = {
            **default_policy_document(),
            reg.marker("H", "CL-10").value: reg.email("S", "CL-10").value,
        }
        response = self.call("invalid", "POST", "/api/v1/policies", json={"definition": definition})
        self.expect("CL-10", "Richtlinie mit unbekanntem Feld", response, 400, "INVALID_REQUEST")

    def cl10_login(self, admin_password: str) -> None:
        h = self.register.marker("H", "CL-10")
        response = self.s.client.request(
            "invalid", "POST", "/api/v1/auth/login", json={"password": admin_password, h.value: "x"}
        )
        self.expect("CL-10", "Anmeldung mit unbekanntem Feld", response, 400, "INVALID_REQUEST")

    def cl13(self) -> None:
        """Fault injection in every pipeline stage, on the chat path and on the preview path
        (``POST /api/v1/privacy/preview``); message and locals carry the input."""
        reg = self.register
        # label, module, name, the chat request reaches the provider, the stage runs in a preview
        core_stages = (
            ("Normalisierung", "gw_privacy.normalize", "normalize", False, True),
            ("Rule Scanner", "gw_privacy.rules", "scan", False, True),
            ("Vereinigung", "gw_privacy.resolve", "resolve_overlaps", False, True),
            ("Policy-Entscheid", "gw_privacy.policy", "decide", False, True),
            ("Richtlinie laden", "gw_privacy.policy", "parse_policy", False, True),
            ("Transformation", "gw_privacy.transform", "transform", False, True),
            ("Egress-Recheck", "gw_privacy.egress", "recheck_egress", False, True),
            ("Pipeline-Fassade", "gw_privacy.pipeline", "inspect", False, True),
            ("Output-Filter", "gw_privacy.output", "check_output", True, False),
        )
        class_stages: tuple[tuple[str, type, str, bool, bool], ...] = (
            ("Classifier-Adapter", HeuristicDetector, "classify", False, True),
            ("Provider-Adapter", OpenAIAdapter, "complete", False, False),
            ("Audit-Start", SqliteAuditStore, "start", False, False),
            ("Audit-Ende", SqliteAuditStore, "finish", True, False),
        )
        stages: list[tuple[str, FaultSeam, bool, bool]] = []
        for label, module, name, sent, previewed in core_stages:
            stages.append(
                (
                    label,
                    lambda mp, fn, m=module, n=name: patch_everywhere(mp, m, n, fn),
                    sent,
                    previewed,
                )
            )
        for label, owner, name, sent, previewed in class_stages:
            stages.append(
                (label, lambda mp, fn, o=owner, n=name: mp.setattr(o, n, fn), sent, previewed)
            )
        for label, apply, sent, previewed in stages:
            email = reg.email("S", "CL-13")
            neutral = reg.marker(
                "N", "CL-13", places=(Place("SK-14", OPENAI_BODY),) if sent else ()
            )
            text = f"Bitte an {email.value} weiterleiten. {neutral.value}"
            before = self.fake_count()
            calls: list[str] = []
            with pytest.MonkeyPatch.context() as mp:
                apply(mp, _raiser(label, text, calls))
                response = self.chat("CL-13", "openai", [("user", text)])
            # Without the core most stages sit behind the stub; the check is then recorded but
            # not evaluated, and the CL-13 test skips instead of passing.
            self.check(
                "CL-13", f"{label}: Fehler in der Stufe ausgelöst", bool(calls), needs_core=True
            )
            allowed = {503, 502} if label == "Provider-Adapter" else {503}
            self.check(
                "CL-13",
                f"{label}: Status {sorted(allowed)} erwartet, erhalten {response.status_code}",
                response.status_code in allowed,
            )
            self.check(
                "CL-13",
                f"{label}: fester Fehlercode",
                _error_code(response) in {"PRIVACY_UNAVAILABLE", "PROVIDER_ERROR"},
            )
            if not sent:
                self.check(
                    "CL-13", f"{label}: null Anfragen am Fake Provider", self.fake_count() == before
                )
            self.cl13_preview(label, apply, previewed=previewed)
        # Seams of the preview use case itself, so that its own fail-closed handlers run too:
        # the route lookup (``routes_unavailable``) and the catch-all for unexpected defects
        # (``preview_failed``, reached by a helper that raises instead of answering 503).
        self.cl13_preview(
            "Routen-Register",
            lambda mp, fn: mp.setattr(GatewayProviderRegistry, "routes", fn),
            previewed=True,
            needs_core=False,
        )
        self.cl13_preview(
            "Vorschau-Ablauf",
            lambda mp, fn: patch_everywhere(
                mp, "gateway.application.data.common", "load_policy", fn
            ),
            previewed=True,
            needs_core=False,
        )

    def cl13_preview(
        self, label: str, apply: FaultSeam, *, previewed: bool, needs_core: bool = True
    ) -> None:
        """One preview with the fault of ``label`` injected. A stage that runs in a preview
        (``previewed``) must end in 503; any other stage must leave the preview untouched.
        Key authentication: the session limit of the preview (10 per minute) is too small."""
        reg = self.register
        email = reg.email("S", "CL-13")
        shown = (Place("SK-03", r"response:preview#\d+:body", required=self.ready),)
        neutral = reg.marker("N", "CL-13", places=() if previewed else shown)
        text = f"Bitte an {email.value} weiterleiten. {neutral.value}"
        reg.hash_target("CL-13", text)
        before = self.fake_count()
        calls: list[str] = []
        with pytest.MonkeyPatch.context() as mp:
            apply(mp, _raiser(label, text, calls))
            response = self.call(
                "preview",
                "POST",
                "/api/v1/privacy/preview",
                auth="key",
                json={"model": "openai", "text": text},
            )
        what = f"Vorschau, {label}"
        if previewed:
            self.check(
                "CL-13",
                f"{what}: Fehler in der Stufe ausgelöst",
                bool(calls),
                needs_core=needs_core,
            )
            self.check(
                "CL-13",
                f"{what}: Status 503 erwartet, erhalten {response.status_code}",
                response.status_code == 503,
            )
            self.check(
                "CL-13",
                f"{what}: fester Fehlercode",
                _error_code(response) == "PRIVACY_UNAVAILABLE",
            )
        else:
            self.check(
                "CL-13",
                f"{what}: Stufe nicht im Vorschaupfad, Status 200 erwartet, erhalten "
                f"{response.status_code}",
                not calls and response.status_code == 200,
                needs_core=True,
            )
        self.check("CL-13", f"{what}: null Anfragen am Fake Provider", self.fake_count() == before)

    def cl16(self) -> None:
        """Provider failures: timeouts, 429, 5xx, error text with O value, connection loss."""
        reg = self.register

        def lost_connection(value: str) -> Callable[[], Exception]:
            return lambda: httpx.ReadError(f"Verbindung abgebrochen {value}")

        variants: list[tuple[str, Callable[[str], Script], int, str]] = [
            (
                "Zeitüberschreitung vor der Antwort",
                lambda o: Script(delay_before_s=SLOW_PROVIDER_S, content=o),
                504,
                "PROVIDER_TIMEOUT",
            ),
            (
                "Zeitüberschreitung während der Antwort",
                lambda o: Script(delay_during_s=SLOW_PROVIDER_S, content=o),
                504,
                "PROVIDER_TIMEOUT",
            ),
            (
                "429 mit Fehlertext",
                lambda o: Script(
                    status=429,
                    body=_error_body(o),
                    headers={"retry-after": "7", "x-upstream-note": o},
                ),
                502,
                "PROVIDER_ERROR",
            ),
            (
                "500 mit Fehlertext",
                lambda o: Script(status=500, body=_error_body(o)),
                502,
                "PROVIDER_ERROR",
            ),
            (
                "503 mit Fehlertext",
                lambda o: Script(status=503, body=_error_body(o), headers={"x-upstream-note": o}),
                502,
                "PROVIDER_ERROR",
            ),
            (
                "400 mit Fehlertext",
                lambda o: Script(status=400, body=_error_body(o)),
                502,
                "PROVIDER_ERROR",
            ),
            (
                "Verbindungsabbruch",
                lambda o: Script(error=lost_connection(o)),
                502,
                "PROVIDER_ERROR",
            ),
        ]
        for what, make, status, code in variants:
            email = reg.email("S", "CL-16")
            neutral = reg.marker("N", "CL-16", places=(Place("SK-14", OPENAI_BODY),))
            output = reg.marker("O", "CL-16")
            before = self.fake_count()
            self.s.fake.script = make(output.value)
            response = self.chat(
                "CL-16", "openai", [("user", f"Kontakt {email.value}. {neutral.value}")]
            )
            self.s.fake.script = None
            self.expect("CL-16", what, response, status, code)
            self.check(
                "CL-16", f"{what}: feste Meldung ohne Anbietertext", _message_is_fixed(response)
            )
            self.check(
                "CL-16",
                f"{what}: genau eine Anfrage am Fake Provider",
                self.fake_count() - before == 1,
            )
        response = self.provider_config("provider-config", model="fake-503")
        self.expect("CL-16", "Fake-Szenario 503 einstellen", response, 201)
        email = reg.email("S", "CL-16")
        neutral = reg.marker("N", "CL-16", places=(Place("SK-14", OPENAI_BODY),))
        response = self.chat(
            "CL-16", "openai", [("user", f"Kontakt {email.value}. {neutral.value}")]
        )
        self.expect("CL-16", "Fake-Szenario 503", response, 502, "PROVIDER_ERROR")
        response = self.provider_config("provider-config")
        self.expect("CL-16", "Fake-Szenario zurücksetzen", response, 201)

    def revoke(self) -> None:
        response = self.call("key-revoke", "DELETE", f"/api/v1/keys/{self.key_id}")
        self.expect("CL-06", "Widerruf", response, 204)
        response = self.chat("CL-06", "demo", [("user", "Hallo")])
        self.expect("CL-06", "Widerrufener Schlüssel", response, 401, "UNAUTHENTICATED")

    def logout(self) -> None:
        response = self.call("logout", "POST", "/api/v1/auth/logout")
        self.expect("CL-06", "Abmeldung", response, 204)
        response = self.call("admin-read", "GET", "/api/v1/provider-configs")
        self.expect("CL-06", "Verwaltung nach Abmeldung", response, 401, "UNAUTHENTICATED")

    # --- PK-2 ----------------------------------------------------------------------------------

    def control_form(self, index: int, allowed: tuple[str, ...] = CONTROL_FORMS) -> str:
        form = CONTROL_FORMS[(self.form_offset + index) % len(CONTROL_FORMS)]
        return form if form in allowed else allowed[0]

    def controls_via_api(self) -> None:
        control = self.register.marker(
            "C",
            "PK-2",
            places=(
                Place("SK-03", r"response:control-policy#\d+:body", required=True),
                Place("SK-04", r"table:policies:.*"),
                Place("SK-05", ANY),
            ),
        )
        definition = {
            **default_policy_document(),
            "custom_terms": [encode_control(control.value, self.control_form(0))],
        }
        response = self.call(
            "control-policy", "POST", "/api/v1/policies", json={"definition": definition}
        )
        self.expect("PK-2", "Kontrollwert über Richtlinienentwurf", response, 201)

    def controls_direct(self, roots: Mapping[str, Path]) -> None:
        reg = self.register
        log_control = reg.marker("C", "PK-2", places=(Place("SK-01", r"record:.*", required=True),))
        logging.getLogger("gateway.control").warning(
            "canary_control %s",
            encode_control(log_control.value, self.control_form(1)),
            extra={"control": encode_control(log_control.value, self.control_form(1))},
        )
        out_control = reg.marker(
            "C", "PK-2", places=(Place("SK-01", r"stdout-stderr", required=True),)
        )
        encoded = encode_control(out_control.value, self.control_form(2))
        print(encoded, flush=True)  # noqa: T201 - control value for the captured output
        os.write(2, (encoded + "\n").encode())
        db_control = reg.marker(
            "C",
            "PK-2",
            places=(
                Place("SK-04", r"table:canary_control:.*", required=True),
                Place("SK-05", ANY, required=True),
            ),
        )
        connection = sqlite3.connect(self.s.database)
        try:
            connection.execute("CREATE TABLE IF NOT EXISTS canary_control (value TEXT NOT NULL)")
            connection.execute(
                "INSERT INTO canary_control (value) VALUES (?)",
                (encode_control(db_control.value, self.control_form(3, ("F1", "F5", "F6"))),),
            )
            connection.commit()
        finally:
            connection.close()
        for index, (root, name) in enumerate(CONTROL_FILES.items()):
            fs_control = reg.marker(
                "C",
                "PK-2",
                places=(Place("SK-09", rf"file:{root}/{re.escape(name)}", required=True),),
            )
            (roots[root] / name).write_bytes(
                encode_control(fs_control.value, self.control_form(4 + index)).encode()
            )
        req_control = reg.marker(
            "C",
            "PK-2",
            places=(
                Place("SK-14", r"request#\d+:openai:(header:x-canary-control|body)", required=True),
            ),
        )
        encoded = encode_control(req_control.value, self.control_form(4 + len(CONTROL_FILES)))
        self.s.provider_http.post(
            "/v1/chat/completions",
            headers={"authorization": "Bearer control", "x-canary-control": encoded},
            json={"model": "fake-ok", "messages": [{"role": "user", "content": encoded}]},
        )


# --- Evaluation ----------------------------------------------------------------------------------


def _random_token(length: int) -> str:
    return "".join(secrets.choice(TEXT_ALPHABET) for _ in range(length))


def _json(response: httpx.Response) -> dict[str, Any]:
    try:
        value = response.json()
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _error_code(response: httpx.Response) -> str:
    error = _json(response).get("error")
    return str(error.get("code", "")) if isinstance(error, dict) else ""


def session_cookie(response: httpx.Response) -> str:
    """Session id from the ``Set-Cookie`` header of the login response (either cookie name)."""
    for header in response.headers.get_list("set-cookie"):
        cookie: SimpleCookie = SimpleCookie()
        cookie.load(header)
        for name in (SECURE_SESSION_COOKIE, LOCAL_SESSION_COOKIE):
            if name in cookie and cookie[name].value:
                return cookie[name].value
    return ""


def _filesystem(
    roots: Mapping[str, Path], before: Mapping[str, dict[str, tuple[int, str]]]
) -> tuple[list[SinkItem], list[str]]:
    """SK-09 items of every new or changed file since the start of the run, and the files
    outside the allowlist. Database files are searched as SK-05."""
    items: list[SinkItem] = []
    unexpected: list[str] = []
    for root, directory in roots.items():
        for name in changed_files(directory, before[root]):
            if name not in ALLOWLISTS[root]:
                unexpected.append(f"{root}/{name}")
            if not (root == "data" and name in DB_FILES):
                items.append(SinkItem(f"file:{root}/{name}", (directory / name).read_bytes()))
    return items, unexpected


def _message_is_fixed(response: httpx.Response) -> bool:
    from gateway.platform.errors import MESSAGES, ErrorCode

    error = _json(response).get("error", {})
    try:
        code = ErrorCode(str(error.get("code")))
    except ValueError:
        return False
    return error.get("message") == MESSAGES[code]


def _truncated_openai_body(content: str) -> bytes:
    """OpenAI chat completion cut at the token limit, in the format of the ``fake-length``
    scenario of the fake provider (``finish_reason`` ``length``)."""
    message = {"role": "assistant", "content": content, "refusal": None}
    return json.dumps(
        {
            "id": "chatcmpl-fake-0002",
            "object": "chat.completion",
            "created": 1797249600,
            "model": "fake-model",
            "choices": [{"index": 0, "message": message, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 21, "completion_tokens": 16, "total_tokens": 37},
        },
        ensure_ascii=False,
    ).encode("utf-8")


def _error_body(value: str) -> bytes:
    return json.dumps(
        {"error": {"type": "upstream", "message": f"Fehler beim Anbieter {value}"}}
    ).encode()


def _item_key(locator: str) -> str:
    """Sink item of a locator: the response, request, record, table statement or file."""
    return locator.split(":", 2)[0] + ":" + locator.split(":", 2)[1] if ":" in locator else locator


def evaluate(
    register: Register, findings: Iterable[Finding]
) -> tuple[list[Finding], list[tuple[str, str, str]]]:
    """Findings outside registered places (including excess items) and missing required finds."""
    canaries = {canary.canary_id: canary for canary in register.canaries}
    disallowed: list[Finding] = []
    matched: dict[tuple[str, int], set[str]] = {}
    for finding in findings:
        canary = canaries[finding.canary_id]
        index = next(
            (
                i
                for i, place in enumerate(canary.places)
                if place.matches(finding.sink, finding.locator)
            ),
            None,
        )
        if index is None:
            disallowed.append(finding)
            continue
        items = matched.setdefault((canary.canary_id, index), set())
        items.add(_item_key(finding.locator))
        limit = canary.places[index].max_items
        if limit is not None and len(items) > limit:
            disallowed.append(finding)
    missing = [
        (canary.canary_id, canary.case_id, place.sink)
        for canary in register.canaries
        for index, place in enumerate(canary.places)
        if place.required and not matched.get((canary.canary_id, index))
    ]
    return disallowed, missing


def mask(register: Register, text: str) -> str:
    """``text`` (a locator or file name) with every canary value and nonce replaced, so reports
    and assertion messages never carry a value, even if a product wrote one into a name."""
    values = {value for canary in register.canaries for value in (canary.value, canary.nonce)}
    for value in sorted(values - {""}, key=len, reverse=True):  # whole values before nonces
        if value.lower() in text.lower():
            text = re.sub(re.escape(value), "[Kanarienwert]", text, flags=re.IGNORECASE)
    return text


def _finding_row(register: Register, finding: Finding) -> dict[str, str]:
    return {
        "canary_id": finding.canary_id,
        "class": finding.cls,
        "sink": finding.sink,
        "locator": mask(register, finding.locator),
        "form": finding.form,
        "case_id": finding.case_id,
    }


def run_suite(workdir: Path, report_path: Path) -> RunResult:
    started = time.monotonic()
    register = Register()
    ready = core_ready()
    run = _Run(workdir=workdir, register=register, ready=ready)
    run.form_offset = sum(register.run_id.encode()) % len(CONTROL_FORMS)
    roots = {root: workdir / root for root in FS_ROOTS}
    data_dir, runner_dir = roots["data"], workdir / "runner"
    for directory in (*roots.values(), runner_dir):
        directory.mkdir(parents=True, exist_ok=True)

    admin_password = register.password("CL-06")
    pepper = register.pepper("CL-06")
    env_key = register.provider_key(
        "CL-06-P",
        places=(Place("SK-14", r"request#\d+:openai:header:authorization", required=ready),),
    )
    register.external("O", "CL-16", FAKE_PROVIDER_MARKER, FAKE_PROVIDER_MARKER, static=True)
    env = {
        "GATEWAY_ADMIN_PASSWORD": admin_password.value,
        "GATEWAY_KEY_PEPPER": pepper.value,
        "GATEWAY_DATABASE_PATH": str(data_dir / "gateway.sqlite3"),
        "GATEWAY_ALLOW_REAL_PROVIDERS": "true",
        "GATEWAY_OPENAI_API_KEY": env_key.value,
        "GATEWAY_OPENAI_MODEL": "fake-ok",
        "GATEWAY_PROVIDER_TIMEOUT_S": str(PROVIDER_TIMEOUT_S),
        "GATEWAY_ALLOWED_HOSTS": TEST_HOST,
    }
    collector = LogCollector()
    output_file = runner_dir / "process-output.bin"
    collector_errors: dict[str, str] = {}
    sinks: dict[str, list[SinkItem]] = {}
    baseline: list[Finding] = []
    # SK-09 compares against the state before the stack starts, so startup writes count too.
    before = {root: snapshot(directory) for root, directory in roots.items()}

    with ExitStack() as scope:
        scope.enter_context(chdir(roots["cwd"]))
        scope.enter_context(redirected_tempdir(roots["tmp"]))
        scope.enter_context(redirected_home(roots["home"]))
        scope.enter_context(debug_logging(collector))
        scope.enter_context(capture_output(output_file))
        stack = build_stack(load_settings(env))
        run.stack = stack
        scope.callback(stack.provider_http.close)
        scope.callback(stack.client.client.close)
        scope.callback(stack.client.app_client.close)

        # Step 2: baseline before the first request.
        baseline_checker = Checker(register.canaries)
        baseline_sinks = {
            "SK-01": collector.items(),
            "SK-04": logical_dump(stack.database),
            "SK-05": physical_files(stack.database, "live"),
            "SK-09": _filesystem(roots, before)[0],
            "SK-14": provider_items(stack.fake),
        }
        for sink, items in baseline_sinks.items():
            baseline += baseline_checker.scan(sink, items, "P-BIN" if sink == "SK-05" else "P-TXT")

        # Step 3: traffic, one block per case.
        run.admin_setup(admin_password.value)
        run.cl01()
        run.cl02()
        run.cl03()
        run.cl04()
        run.cl06_keys()
        run.cl06_provider_key()
        run.cl10()
        run.cl10_login(admin_password.value)
        run.cl13()
        run.cl16()
        run.revoke()

        # Step 4: controls (write barrier), then logout as the last product write.
        run.controls_via_api()
        run.logout()
        run.controls_direct(roots)

        # Step 5: collect.
        try:
            live = physical_files(stack.database, "live")
            stack.dispose()
            sinks["SK-04"] = logical_dump(stack.database)
            sinks["SK-05"] = live + physical_files(stack.database, "closed")
        except Exception as exc:  # noqa: BLE001 - collector failure makes the run INVALID
            collector_errors["SK-04/SK-05"] = type(exc).__name__
        sinks["SK-03"] = stack.client.items()
        sinks["SK-14"] = provider_items(stack.fake)
        sinks["SK-09"], unexpected = _filesystem(roots, before)
        records = collector.items()
    sinks["SK-01"] = [item for item in records if not _runner_record(item)] + [
        SinkItem("stdout-stderr", output_file.read_bytes())
    ]

    # Steps 6 and 7: scan and evaluate.
    checker = Checker(register.canaries)
    findings: list[Finding] = []
    for sink in SINKS:
        findings += checker.scan(sink, sinks.get(sink, []), "P-BIN" if sink == "SK-05" else "P-TXT")
    disallowed, missing = evaluate(register, findings)
    sink_bytes = {sink: sum(len(item.data) for item in sinks.get(sink, [])) for sink in SINKS}
    report = _report(
        run,
        findings=findings,
        baseline=baseline,
        disallowed=disallowed,
        missing=missing,
        collector_errors=collector_errors,
        unexpected=unexpected,
        sink_bytes=sink_bytes,
        pattern_count=len(checker.patterns),
        duration_s=time.monotonic() - started,
    )
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return RunResult(
        register=register,
        core_ready=ready,
        checks=run.checks,
        findings=findings,
        baseline_findings=baseline,
        disallowed=disallowed,
        missing=missing,
        collector_errors=collector_errors,
        unexpected_files=unexpected,
        sink_bytes=sink_bytes,
        report=report,
        report_path=report_path,
    )


def _runner_record(item: SinkItem) -> bool:
    """Log lines of the test runner's own HTTP client (QA-166): excluded from SK-01."""
    return item.locator.endswith(":httpx") and b"http://testserver" in item.data


def _report(
    run: _Run,
    *,
    findings: list[Finding],
    baseline: list[Finding],
    disallowed: list[Finding],
    missing: list[tuple[str, str, str]],
    collector_errors: Mapping[str, str],
    unexpected: list[str],
    sink_bytes: Mapping[str, int],
    pattern_count: int,
    duration_s: float,
) -> dict[str, Any]:
    canaries = {canary.canary_id: canary for canary in run.register.canaries}
    controls_missing = [m for m in missing if canaries[m[0]].cls == "C"]
    controls_misplaced = [f for f in disallowed if f.cls == "C"]
    leaks = [f for f in disallowed if f.cls != "C"]
    liveness_missing = [m for m in missing if canaries[m[0]].cls != "C"]
    deferred = [c for c in run.checks if not is_evaluated(c, ready=run.ready)]
    failed_checks = [c for c in run.checks if not c.passed and is_evaluated(c, ready=run.ready)]
    invalid = bool(baseline or collector_errors or controls_missing or controls_misplaced) or any(
        sink_bytes[sink] == 0 for sink in SINKS
    )
    red = bool(leaks or liveness_missing or failed_checks or unexpected)
    status = "INVALID" if invalid else "RED" if red else "GREEN"
    skipped = sorted(CORE_CASES | {c.case_id for c in deferred}) if not run.ready else []
    control_sinks = {
        place.sink
        for canary in run.register.canaries
        if canary.cls == "C"
        for place in canary.places
        if place.required
    }
    sinks_report: dict[str, Any] = {}
    for sink in SINKS:
        sink_findings = [f for f in findings if f.sink == sink]
        sinks_report[sink] = {
            "bytes_scanned": sink_bytes[sink],
            "control_expected": sink in control_sinks,
            "control_found": sink in control_sinks
            and not any(m[2] == sink for m in controls_missing),
            "findings_total": len(sink_findings),
            "findings_outside_registered_places": [
                _finding_row(run.register, f) for f in disallowed if f.sink == sink
            ],
        }
    cases: dict[str, Any] = {}
    for case_id in sorted(
        {c.case_id for c in run.register.canaries} | {c.case_id for c in run.checks}
    ):
        case_checks = [c for c in run.checks if c.case_id == case_id]
        cases[case_id] = {
            "checks": len(case_checks),
            "checks_failed": [c.description for c in case_checks if not c.passed],
            "checks_not_evaluated": sum(1 for c in deferred if c.case_id == case_id),
            "findings_outside_registered_places": sum(1 for f in leaks if f.case_id == case_id),
            "liveness_missing": sum(1 for m in liveness_missing if m[1] == case_id),
            "skipped": case_id in skipped,
        }
    return {
        "suite": "canary_leak_d1",
        "run_id": run.register.run_id,
        "checker_version": CHECKER_VERSION,
        "status": status,
        "complete": not skipped,
        "skipped_cases": skipped,
        "skip_reason": "Regel-Scanner (D1-03) oder Pipeline (D1-05) noch nicht integriert"
        if skipped
        else None,
        "mandatory_cases": list(MANDATORY_CASES),
        "canaries_per_class": run.register.counts(),
        "patterns": pattern_count,
        "baseline_findings": len(baseline),
        "collector_errors": dict(collector_errors),
        "unexpected_files": [mask(run.register, name) for name in unexpected],
        "sinks": sinks_report,
        "not_present_in_d1": NOT_IN_D1,
        "covered_elsewhere": COVERED_ELSEWHERE,
        "deviations": [
            "SK-14: Fake Provider im Prozess hinter einem TestClient statt als eigener Prozess "
            "(Abschnitt 12 Regel 2, Aufzeichnung ausserhalb des Gateways über den App-Zustand).",
            "SK-09: temporäres Verzeichnis (tempfile, TMPDIR), Arbeitsverzeichnis und HOME des "
            "Prozesses pro Lauf umgelenkt und mit dem Datenverzeichnis verglichen; "
            "Vergleichsstand vor dem Start des Stacks.",
            "F7: Ziffernsicht ohne Beachtung der Gross-/Kleinschreibung; zusätzlich Endstücke "
            "(AHV ohne 756, IBAN ohne Länder- und Prüfziffern), normalisierte Telefonformen und "
            "die Ziffernnonce als ganze Ziffernfolge (Härtung über Abschnitt 4.1 hinaus).",
            "Klasse K: zusätzlich Sitzungs-ID und CSRF-Token der Anmeldung, zulässig nur in "
            "der Anmeldeantwort (Set-Cookie bzw. Body).",
            "SK-01: Ausgabe auf Dateideskriptor- und sys-Ebene für den ganzen Lauf "
            "statt capfd je Test.",
            "CONTACT (Telefon): feste fiktive Nummer der Erkenner-Fixtures mit Begleitwert im "
            "selben Satz (Offener Punkt 2, Option A), weil der Regel-Scanner das Format "
            "+41 00 … als ungültige Nummer nicht erkennt (Abschnitt 3.2 Regel 3).",
            "K-G: Präfix zusätzlich in den Schlüsselantworten (Erstellung, Liste) zugelassen, "
            "weil der eingefrorene API-Vertrag (D1-02) es zur Identifikation ausgibt "
            "(Abschnitt 12 Regel 3 nennt nur die Schlüsseltabelle).",
        ],
        "known_gaps": [
            "L-05: Eine Ziffernnonce (9 Ziffern) wird nur als ganze Ziffernfolge und in "
            "Endstücken ab 10 Ziffern gesucht, nicht als Teil einer längeren fremden Ziffernfolge.",
            "L-07: SK-09 umfasst Daten-, Temp-, Arbeits- und Home-Verzeichnis des Prozesses, "
            "keine anderen Pfade des Dateisystems.",
        ],
        "cases": cases,
        "duration_s": round(duration_s, 2),
    }
