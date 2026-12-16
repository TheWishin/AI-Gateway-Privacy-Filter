# Demo-Release D1: Tickets für parallele Teams

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Charter §13 (Demo-Schnitt D1); Master v0.2 §02 Request Lifecycle, §03, §04, §05, §06, §07, §08, §10 (T01–T20), §11, §12; P01, P03–P08, P10; ST-API-01 bis ST-API-18; ST-RULE-01 bis ST-RULE-16; ADR-014, ADR-017; INV-01 bis INV-42

## 1. Zweck und Rahmen

1. Dieses Dokument schneidet den Demo-Schnitt D1 in 13 Tickets (D1-01 bis D1-13). Der Auftraggeber will D1 am 15.12.2026 abends lauffähig sehen. Umsetzung erst nach Phasentor 1, mit Branches, Pull Requests, Review und grüner CI.
2. D1 ist kein Produktivsystem: nur synthetische Daten, kein produktives Deployment, Grenzen sichtbar in der Oberfläche (Abschnitt 7).
3. Release-IDs: D1, R0, R1, R2, PILOT. Epics folgen den Spec-Tickets aus Master §11: API, PRIV, POL, ROUTE, AUD, IAM, DB, UI, OPS, SEC, COST, QA, LEG, PILOT.
4. Verzeichnisse gemäss Master §12, präzisiert durch `docs/architecture/architekturvalidierung.md` 6.1 und ADR-014 (Entwurf, Freigabe am Phasentor offen): `apps/gateway/src/gateway/{api,application,domain,adapters,platform}`, `apps/web`, `packages/privacy/src/gw_privacy` (reiner Kern), `packages/inference/src/gw_inference` (Ollama-Adapter), `packages/contracts` (OpenAPI und generierte TypeScript-Typen, kein Python-Paket), `tools/fake_provider`, `migrations`, `tests/{unit,integration,e2e,security,architecture,fixtures}`, `docs/runbooks`.

## 2. Konventionen

| Thema | Regel |
|---|---|
| Ticketgrösse | Ein Ticket = ein Pull Request. S ≤ 2 h, M 2–4 h, L 4–6 h Entwicklerzeit inkl. Tests. **Annahme**, nicht gemessen. Tickets über zwei Wellen (D1-05, D1-08, D1-11, D1-12, D1-13) bleiben ein PR: Entwicklung gegen Fakes oder Mocks als Draft-PR, Merge erst nach der Integration. |
| Branch | `feat/d1-<nn>-<kurzname>` ab `main`, kurzlebig (Charter H8). PR-Titel englisch, Conventional Commits. |
| PR-Inhalt | Ticket-ID, Bezug, Tests, Datenschutz-/Security-Auswirkung, Review-Checkliste aus Abschnitt 8 abgehakt (Master §12 Arbeitsweise 4). |
| Merge-Gate | CI grün (D1-01), ein unabhängiges Review; Tickets mit Rohtextpfad (D1-03 bis D1-08, D1-11) zusätzlich Security-Review. |
| Teststufen | Unit (`tests/unit`; Kern eigenständig in `packages/privacy/tests`), Architektur (`tests/architecture`, Reinheit des Kerns nach ADR-014 D-3), API (`tests/integration`, FastAPI-Testclient gegen Fake Provider), E2E (`tests/e2e`, Browser), Security (`tests/security`, Kanarien). |
| Testdaten | Nur synthetisch (Charter §11). Schlüsselformate als `text_parts`. Vorhandene Fixtures: `docs/quality/testfaelle/t01-kategorien-de-en-fr.fixtures.jsonl`, `t02-unicode-spans-ueberlappungen.fixtures.jsonl`, `tests/fixtures/recognizers/`. |
| T21–T31 | Vorschläge aus `docs/quality/teststrategie.md` 9.3, nicht Teil der Spec; hier als Testziele genutzt und so markiert. |

## 3. Ticketübersicht

| ID | Titel | Epic | Welle | Team | Abhängig von | Grösse | Branch |
|---|---|---|---|---|---|---|---|
| D1-01 | Repo-Skelett, uv-Lockfile, CI-Gate, Start mit einem Befehl | SEC, OPS | 0 | A Plattform | – | M (3 h) | `feat/d1-01-repo-skeleton` |
| D1-02 | Contracts: OpenAPI-Ausschnitt, Pydantic-Modelle, Port-Signaturen | API | 0 | D API | – (Merge nach D1-01) | M (3 h) | `feat/d1-02-contracts` |
| D1-03 | Normalizer mit Offset-Mapping und Regel-Scanner | PRIV | 1 | B Privacy | D1-02 | L (6 h) | `feat/d1-03-normalizer-rule-scanner` |
| D1-04 | Policy Engine | POL | 1 | B Privacy | D1-02 | M (3 h) | `feat/d1-04-policy-engine` |
| D1-05 | Transformer, Egress-Recheck, Antwortprüfung | PRIV | 1/2 | B Privacy | D1-02; Integration mit D1-03, D1-04 | M (4 h) | `feat/d1-05-transformer-egress-output` |
| D1-06 | Detector-Port: Ollama-Klassifizierer optional, Namensheuristik | PRIV | 1 | C Anbieter | D1-02 | M (3 h) | `feat/d1-06-detector-adapters` |
| D1-07 | Provider-Port: Demo-Anbieter, Adapter OpenAI, Anthropic, Gemini | ROUTE | 1 | C Anbieter | D1-02 | L (5 h) | `feat/d1-07-provider-adapters` |
| D1-08 | Data Plane: Chat, Modelle, Vorschau | API | 1/2 | D API | D1-02, D1-05, D1-07, D1-09 | L (5 h) | `feat/d1-08-data-plane` |
| D1-09 | Persistenz SQLite | DB, AUD | 1 | A Plattform | D1-01, D1-02 | M (4 h) | `feat/d1-09-sqlite-store` |
| D1-10 | Demo-Administrator-Anmeldung und Control Plane | IAM, API | 2 | A Plattform | D1-09 | M (3 h) | `feat/d1-10-admin-control-plane` |
| D1-11 | Weboberfläche Ausprobieren | UI | 1/3 | E Web | D1-02 (Mock), D1-08 (echt) | L (5 h) | `feat/d1-11-web-playground` |
| D1-12 | Weboberfläche Verwaltung | UI | 1/3 | E Web | D1-02 (Mock), D1-10 (echt) | L (6 h) | `feat/d1-12-web-admin` |
| D1-13 | E2E- und Kanarientests, Demo-Drehbuch, Startanleitung | QA | 1/3 | F QA | alle | L (5 h) | `feat/d1-13-e2e-canary-runbook` |

Summe rund 55 Entwicklerstunden (**Annahme**). Mit sechs Teams und zusammen rund elf Personen passt das in einen Arbeitstag nur, wenn Welle 0 nach rund 3 h fixiert ist und D1-03 mit zwei Personen in rund 4 h fertig wird; der kritische Pfad (Abschnitt 5) beträgt dann rund 12 h ab T0.

## 4. Fixierte Schnittstellen (Freeze am Ende von Welle 0)

Ab dem Merge von D1-02 gelten diese Signaturen. Änderungen nur per eigenem PR auf `packages/contracts` bzw. die Port-Datei, mit Review je eines Mitglieds aller betroffenen Teams. Dieser Freeze gehörte zum Wellenplan von D1 und endete mit der Abnahme von D1 am 15.12.2026; seither braucht eine Änderung an einem Port ein Review aus der Sicht jedes Nutzers dieses Ports (Spalte «Nutzer»), wie für I-5 in PR #35.

| ID | Schnittstelle | Ort (Vorschlag) | Inhalt | Nutzer |
|---|---|---|---|---|
| I-1 | API-Modelle | Pydantic in `apps/gateway/src/gateway/api/schemas/`; Fachtypen in `packages/privacy/src/gw_privacy/types.py` | Chat-Anfrage/-Antwort, Vorschau, Modelle, Fehlerhülle `{error:{code,message,request_id}}`, `ErrorCode` (10 Codes §06), `Decision` (BLOCK, REDACT, PSEUDONYMIZE, ALLOW), `DataClass` (8 Klassen §03), `EntityType` | alle |
| I-2 | Detector-Port | `packages/privacy/src/gw_privacy/ports.py` | `LocalClassifier.classify(text, context) -> DetectionResult` (§03; Rohresultat und Validierung im Kern gemäss AE-21), Resultat mit `status` (complete/incomplete), Entitäten mit `type`, `start`, `end`, `source` (rule/model/heuristic) | D1-03, D1-05, D1-06 |
| I-3 | Provider-Port | `apps/gateway/src/gateway/domain/` (Port), `.../adapters/providers/` (Adapter) | `ProviderPort.complete(payload, auth, deadline)`; Adapter nach `ProviderAdapter` mit `build_request`, `send`, `parse_response`; `CanonicalRequest`/`CanonicalResponse`; `ProviderError(reason_code)` gemäss `docs/design/providers/` | D1-07, D1-08 |
| I-4 | Pipeline-Fassade | `packages/privacy/src/gw_privacy/pipeline.py` | `inspect(texts, policy, detector) -> InspectionResult` (decision, category_counts, transformed_texts, placeholders); `recheck_egress(...)`; `check_output(text, placeholders, policy)` | D1-05, D1-08 |
| I-5 | Store-Ports | `apps/gateway/src/gateway/domain/` (`PolicySnapshotPort`, `AuditPort`, weitere Repositories) | Richtlinien, Protokoll, API-Schlüssel, Anbieter, Nutzung | D1-08, D1-09, D1-10 |
| I-6 | Web-Vertrag | `packages/contracts/openapi/gateway-d1.yaml` (Ausschnitt aus `gateway-v1.yaml`) | daraus generierte TypeScript-Typen und Mock-Antworten aus `docs/design/api/examples/` | D1-11, D1-12 |

## 5. Wellenplan

| Welle | Zeit (**Annahme**, T0 = Start nach Gate 1) | Tickets parallel | Voraussetzung |
|---|---|---|---|
| 0 | T0 bis T0+3 h | D1-01, D1-02 | keine; D1-02 merged unmittelbar nach D1-01 |
| 1 | T0+3 h bis T0+8 h | D1-03, D1-04, D1-05 (gegen Fake-Treffer), D1-06, D1-07, D1-08 (gegen Fakes von I-3, I-4, I-5: Limits, Schema, Header, Fehlerabbildung), D1-09, D1-11 und D1-12 gegen Mock, D1-13 (Fixtures, Drehbuch) | Freeze I-1 bis I-6 |
| 2 | T0+7 h bis T0+10 h | D1-05 Integration, D1-08 Integration, D1-10 | D1-03/-04 merged für D1-05; D1-05, D1-07, D1-09 merged für D1-08 |
| 3 | T0+9 h bis T0+12 h | D1-11 und D1-12 an echter API, D1-13 E2E und Kanarien | D1-08, D1-10 merged |
| Probe | T0+12 h | Feature-Freeze, Demo-Drehbuch einmal vollständig durchspielen | CI grün auf `main` |

Kritischer Pfad (**Annahme**, Zeiten nicht gemessen): D1-02 (Freeze, 3 h) → D1-03 (zwei Personen, rund 4 h) → D1-05 Integration (rund 1 h) → D1-08 Integration (rund 2 h) → D1-13 E2E (rund 2 h), zusammen rund 12 h. D1-03 ist das grösste Privacy-Ticket; Team B setzt dafür zwei Personen ein (ein PR, Aufteilung nach Erkennerfamilien). Verzögert sich D1-03, greift Abschnitt 11.

Personalbedarf Welle 1 (**Annahme**): elf Personen gleichzeitig, eine je Ticket und zwei auf D1-03 (Team B vier, Team C zwei, Team E zwei, Teams A, D und F je eine). Mit weniger Personen laufen Tickets eines Teams nacheinander; der Wellenplan verlängert sich dann um die Dauer der nachgelagerten Tickets, und Abschnitt 11 greift früher.

```mermaid
flowchart LR
  T01[D1-01 Skelett/CI] --> T02[D1-02 Contracts + Ports]
  T02 --> T03[D1-03 Normalizer/Regeln]
  T02 --> T04[D1-04 Policy]
  T02 --> T06[D1-06 Detector-Adapter]
  T02 --> T07[D1-07 Provider-Adapter]
  T01 --> T09[D1-09 SQLite]
  T02 --> T09
  T03 --> T05[D1-05 Transformer/Egress/Output]
  T04 --> T05
  T05 --> T08[D1-08 Data Plane]
  T07 --> T08
  T09 --> T08
  T09 --> T10[D1-10 Anmeldung/Control Plane]
  T02 -. Fakes .-> T08
  T02 -. Mock .-> T11[D1-11 Ausprobieren]
  T02 -. Mock .-> T12[D1-12 Verwaltung]
  T08 --> T11
  T10 --> T12
  T08 --> T13[D1-13 E2E/Kanarien/Drehbuch]
  T11 --> T13
  T12 --> T13
  T06 --> T13
```

## 6. Tickets

### D1-01 Repo-Skelett, uv-Lockfile, CI-Gate, Start mit einem Befehl
- **Ziel:** Monorepo-Gerüst nach §12 und ADR-014 (Python 3.12, uv-Workspace); Start der Demo mit `docker compose up` (oder Startskript unter `scripts/`); CI als Merge-Gate.
- **Bezug:** Charter §13 Laufzeit/Qualität; Master §12, §08 CI/CD; SEC-01; ADR-014.
- **Verzeichnisse:** Wurzel (`pyproject.toml`, `uv.lock`, `.python-version`, `compose.yaml`, `Dockerfile`), `apps/gateway`, `apps/web`, `packages/*`, `tests/*`, `.github/workflows/ci.yml` (bestehend, erweitern).
- **Schnittstellen:** liefert Paketstruktur und CI für alle Tickets; D1-11/-12 bauen in der Web-Stufe des Dockerfiles.
- **Abnahme:** 1. `uv sync --locked` und `uv run pytest` laufen lokal und in CI. 2. CI-Jobs: Ruff, mypy (strict), import-linter, pytest, Web-Typprüfung und -Build, `scripts/check_repo_hygiene.py`; jeder Fehler blockiert den Merge. 3. Ein Befehl startet einen Prozess, der API und gebaute Oberfläche ausliefert; ohne Pflichtkonfiguration (Admin-Passwort, Pepper) bricht der Start mit klarer Meldung ab. 4. Container non-root, keine Telemetrie, Abhängigkeiten gepinnt. 5. Minimaler Endpunkt `GET /health/live` als Gerüst; Ausbau mit `/health/ready` in D1-10.
- **Tests:** CI-Selbsttest (absichtlich fehlerhafter Commit wird rot, einmalig im PR dokumentiert); Smoke-Test `GET /health/live` im Container.
- **Abhängig:** – · **Grösse:** M (3 h) · **Branch:** `feat/d1-01-repo-skeleton`

### D1-02 Contracts: OpenAPI-3.1-Ausschnitt, Pydantic-Modelle, Port-Signaturen
- **Ziel:** Schnittstellen I-1 bis I-6 fixieren, damit alle Teams ab Welle 1 parallel arbeiten.
- **Bezug:** Master §06 (Einleitung, Data Plane, Fehlervertrag), §03 Detector-Port, §02 Schritte 2 und 6; ST-API-01, ST-API-03, ST-API-06; P06.
- **Verzeichnisse:** `packages/contracts/openapi/gateway-d1.yaml` und generierte TypeScript-Typen, `apps/gateway/src/gateway/api/schemas/` (Pydantic), `packages/privacy/src/gw_privacy/{types,ports}.py`, `apps/gateway/src/gateway/domain/` (Provider- und Store-Ports).
- **Schnittstellen:** I-1 bis I-6 (Abschnitt 4); Login-/Logout-Routen werden im Ausschnitt als Vorschlag ergänzt (GAP-API-03 in `docs/architecture/api-vertrag.md`); Richtlinienschema mit `IP_ADDRESS` und eigenen Begriffen (`schema_version` 2, ÄV-02 in `docs/design/pipeline/policy/policy-schema.md`).
- **Abnahme:** 1. Ausschnitt enthält genau die D1-Pfade (Abschnitt 6, D1-08 und D1-10) und ist Teilmenge von `gateway-v1.yaml`, ausgenommen die als Vorschlag markierten Anmelderouten. 2. Pydantic v2 strict, `extra="forbid"`, `hide_input_in_errors`; doppelte JSON-Schlüssel lehnt der strikte Parser ab (ST-API-06). 3. Fehlerhülle und 10 Codes wie §06. 4. Ports als `Protocol` mit Docstring zu Vor-/Nachbedingungen, ohne Implementierung. 5. Generierte TypeScript-Typen eingecheckt.
- **Tests:** Unit: Beispiele aus `docs/design/api/examples/*.json` validieren; unbekanntes Feld, doppelter Schlüssel, `stream:true` → Validierungsfehler (T07, T25 Vorschlag).
- **Abhängig:** – (Merge nach D1-01) · **Grösse:** M (3 h) · **Branch:** `feat/d1-02-contracts`

### D1-03 Normalizer mit Offset-Mapping und Regel-Scanner
- **Ziel:** Deterministische Erkennung aller D1-Kategorien als reine Bibliothek ohne Netz-, DB- und Log-Seiteneffekte.
- **Bezug:** Master §03 Detektion; P03; ST-RULE-01 bis -09, -11, -14 (Teil), -15, -16; Charter §13 Erkennung.
- **Verzeichnisse:** `packages/privacy/src/gw_privacy/{normalize,rules}/`, `packages/privacy/tests/`.
- **Schnittstellen:** liefert `scan(text) -> list[Finding]` mit Spans im Original (I-2-Typen); genutzt von D1-05 (Scan und Recheck) und D1-05 Antwortprüfung.
- **Abnahme:** 1. NFKC-Analyseansicht mit Offset-Mapping; Zero-Width-Zeichen erkannt; Mappingfehler → Fehlerstatus, der zur Sperre führt (ST-RULE-03). 2. Erkenner: E-Mail; Telefon CH und international; IBAN mit MOD-97; AHV13 (756, EAN-13-Prüfziffer); Karte mit Luhn; Schlüssel-/Tokenformate über bekannte Präfixe; IPv4/IPv6; Vertraulichkeitsmarker; eigene Begriffe aus der Richtlinie. 3. Ungültige Prüfziffer ergibt heuristischen Treffer, keine Freigabe (ST-RULE-11). 4. Offsets als Unicode-Codepoints, halboffen. 5. Kein Treffertext in Ausnahmen oder `repr`.
- **Tests:** Unit gegen T01- und T02-Fixtures (Regelanteil), `tests/fixtures/recognizers/`; positive, negative, Grenzfälle je Erkenner; Telefon CH und international (T22 Vorschlag); Property-Test Offset-Mapping (T02).
- **Abhängig:** D1-02 · **Grösse:** L (6 h) · **Branch:** `feat/d1-03-normalizer-rule-scanner`

### D1-04 Policy Engine
- **Ziel:** Deterministische Entscheidung je Datenklasse aus einer versionierten Richtlinie; Fail closed.
- **Bezug:** Master §03 Datenklassen, Policy-Format, Fail closed; P04; ST-RULE-14; T09 (Teil); T21, T26 (Vorschläge); `docs/design/pipeline/policy/auswertungssemantik.md`, `policy-schema.md`.
- **Verzeichnisse:** `packages/privacy/src/gw_privacy/{policy,resolve}/`, `packages/privacy/tests/`.
- **Schnittstellen:** `decide(findings, snapshot) -> Decision` und Auflösung überlappender Treffer; Richtlinien-Schema wird von D1-09 gespeichert und von D1-12 bearbeitet.
- **Abnahme:** 1. Standardwerte §03: SECRET, HIGH_RISK, CH_ID, CONFIDENTIAL → BLOCK; FINANCIAL → REDACT; CONTACT, PERSON → PSEUDONYMIZE; UNKNOWN → BLOCK (keine Freigabe von Low-Risk-Anwendungsfällen in D1). 2. Rangfolge BLOCK > REDACT > PSEUDONYMIZE > ALLOW; Überlappung: stärkste Aktion, dann längster Span, dann stabiler Tie-Breaker (Auswertungssemantik R7). 3. Treffer aus Modell oder Heuristik heben keinen Regeltreffer auf (INV-03). 4. Plattform-Minimum nicht abschwächbar, beim Speichern und bei der Auswertung geprüft (INV-31); Inhalt in D1 **Annahme**: BLOCK für SECRET und CH_ID. 5. Fehlende oder ungültige Richtlinie, unbekannte Klasse, `uncertain` → BLOCK. 6. Schema enthält `IP_ADDRESS` und eigene Begriffe (ÄV-02); eigene Begriffe erscheinen nie in Audit oder Fehlern.
- **Tests:** Unit: Entscheidungstabelle je Klasse; Kombinationen mehrerer Klassen; Richtlinie fehlt → BLOCK (T03-Anteil); Versuch, SECRET auf ALLOW zu setzen, wird abgelehnt.
- **Abhängig:** D1-02 · **Grösse:** M (3 h) · **Branch:** `feat/d1-04-policy-engine`

### D1-05 Transformer, Egress-Recheck und Antwortprüfung
- **Ziel:** Pipeline-Fassade I-4: Platzhalter je Anfrage, `[REDACTED]`, unabhängiger Recheck, Prüfung der Anbieterantwort.
- **Bezug:** Master §02 Schritte 4, 5, 7; §03 Transformation, Output, Fail closed; P04, P07; PRIV-02, PRIV-03; ADR-017; INV-42; T01, T04, T23 (Vorschlag).
- **Verzeichnisse:** `packages/privacy/src/gw_privacy/{transform,egress,output}/`, `.../pipeline.py`, `packages/privacy/tests/`.
- **Schnittstellen:** nutzt D1-03, D1-04, I-2 (Detector); liefert I-4 an D1-08.
- **Abnahme:** 1. Platzhalter `[PERSON_1]`, `[EMAIL_1]` usw., je Typ nummeriert nach erstem Auftreten; gleiche Entität gleicher Platzhalter (R-17-01). 2. Nutzereigene Platzhalter im Eingabetext werden erkannt, ihre Nummern reserviert (R-17-02). 3. Recheck scannt den transformierten Text erneut; jeder Treffer ausser vergebenen und eingehenden Platzhaltern → BLOCK. 4. Antwortprüfung nach R-17-06 bis R-17-12: bekannte Platzhalter zulässig, erfundene → `[UNBEKANNT]`, neue Treffer der BLOCK-Klassen sperren die Antwort, übrige → `[REDACTED]`; keine Rückübersetzung. 5. Jede Ausnahme in der Fassade ergibt BLOCK bzw. `PRIVACY_UNAVAILABLE`, nie Durchreichen. 6. Kein Mapping überlebt den Aufruf (INV-42).
- **Tests:** Unit: Beispiel §03 Transformation; Kollision mit `[PERSON_1]` im Eingabetext; Antwort mit neuer synthetischer IBAN wird redigiert (T04); Ausnahme im Scanner → BLOCK (T03).
- **Abhängig:** D1-02; Integration nach D1-03, D1-04 · **Grösse:** M (4 h) · **Branch:** `feat/d1-05-transformer-egress-output`

### D1-06 Detector-Port mit optionalem Ollama-Klassifizierer und Namensheuristik
- **Ziel:** Implementierungen von I-2: Namensheuristik (Standard), Ollama-Adapter (zuschaltbar), skriptbarer Klassifizierer für Tests.
- **Bezug:** Master §03 Lokaler KI-Classifier, Detector-Port; P03; PRIV-01; INV-04, INV-09; T16, T17 (Teil); `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md`.
- **Verzeichnisse:** `packages/privacy/src/gw_privacy/{heuristics,classifier_contract}/` (rein, ohne Netz), `packages/inference/src/gw_inference/` (Ollama-Adapter mit HTTP-Client, ADR-014), `tests/unit/`.
- **Schnittstellen:** I-2; Konfiguration über D1-01 (`GATEWAY_CLASSIFIER=heuristic|ollama`, interne Adresse, gepinnter Modellname und Digest).
- **Abnahme:** 1. Heuristik liefert `source="heuristic"`; die Oberfläche kann das anzeigen (D1-11). 2. Ollama-Adapter: nur konfigurierte interne Adresse, kein Modelldownload, strikte Schemaprüfung, Zitat mit eindeutiger Positionsauflösung (Charter H4), Text als untrusted data. 3. Timeout, Schemafehler, ungültige oder erfundene Spans, `status != complete` → `incomplete` → BLOCK bzw. 503. 4. Keine Modellantwort in Logs.
- **Tests:** Unit mit skriptbarem Klassifizierer (Teststrategie 6.2): Timeout, ungültiges JSON, Span ausserhalb des Textes, widersprüchliche Spans (T16, T17); Heuristik positiv/negativ. Ollama real nur manuell vor der Vorführung, nicht in CI.
- **Abhängig:** D1-02 · **Grösse:** M (3 h) · **Branch:** `feat/d1-06-detector-adapters`

### D1-07 Provider-Port: Demo-Anbieter und schmale Adapter
- **Ziel:** Implementierungen von I-3: Demo-Anbieter ohne Netzwerk (Standard), Adapter OpenAI, Anthropic, Google Gemini (httpx), Fake Provider als eigener Prozess für Tests.
- **Bezug:** Master §02 Schritte 6 und 7, §04 SSRF; P05; ROUTE-01; ST-API-02, ST-API-12, ST-API-15 (Teil); INV-07, INV-08; T07, T10; Charter §9, H7; `docs/providers/{openai,anthropic,google-gemini}/`.
- **Verzeichnisse:** `apps/gateway/src/gateway/adapters/providers/`, `tools/fake_provider/`, `tests/integration/providers/`.
- **Schnittstellen:** I-3; liest Anbieterkonfiguration über I-5 (D1-09); Anbieterschlüssel nur aus Umgebungsvariable oder Prozessspeicher (**Annahme**, Abschnitt 10; Abweichung von INV-28, Abschnitt 8).
- **Abnahme:** 1. Demo-Anbieter antwortet deterministisch im Prozess und gibt die empfangenen Platzhalter sichtbar zurück; keine Netzwerkverbindung. 2. Payload neu aus Allowlist aufgebaut; fester Endpunkt je Adapter, keine Redirects, kein Client-URL-Feld. 3. Antwort vollständig gepuffert, Schema geprüft; Toolcall oder ungültiges Schema → Fehler. 4. Anbieterfehler werden auf `PROVIDER_ERROR`/`PROVIDER_TIMEOUT` abgebildet, ohne Anbietertext; kein automatischer Retry, kein Fallback.
- **Tests:** API gegen Fake Provider: Timeout, 429, ungültiges JSON, Toolcall-Antwort (T10, T04); Redirect wird nicht verfolgt (T07); Adapter-Mapping je Anbieter mit aufgezeichneten synthetischen Antworten.
- **Abhängig:** D1-02 · **Grösse:** L (5 h) · **Branch:** `feat/d1-07-provider-adapters`

### D1-08 Data Plane: Chat, Modelle, Vorschau
- **Ziel:** `POST /v1/chat/completions`, `GET /v1/models`, `POST /api/v1/privacy/preview` gemäss §06, durchgehend durch die Pipeline.
- **Bezug:** Master §02 Request Lifecycle, §06 Data Plane und Fehlervertrag; P06, P10; ST-API-04 bis -11, -13, -14 (Teil, Vorschau), -16, -17, -18 (Teil).
- **Verzeichnisse:** `apps/gateway/src/gateway/api/data/`, `apps/gateway/src/gateway/application/data/`, `tests/integration/data_plane/`.
- **Schnittstellen:** nutzt I-1, I-3, I-4, I-5; Authentisierung über Gateway-API-Schlüssel (D1-09) oder Session mit CSRF (D1-10) für die Oberfläche. Welle 1 gegen Fakes der Ports, Integration in Welle 2.
- **Abnahme:** 1. Grenzen: Body ≤ 64 KiB (413), ≤ 30 Nachrichten, `max_tokens` ≤ 2048, nur user/assistant, `stream:false`; tools, `function_call`, Bilder, Dateien, `response_format` ausser Text, unbekannte Felder → 400. 2. Reihenfolge §02/§04: Authentisierung und Limits → striktes Schema → Richtlinien-Momentaufnahme → Prüfung → Transformation → Recheck → Audit-Start → Anbieter → Antwortprüfung → Audit-Ende → Antwort. 3. Header `X-Request-Id`, `X-Privacy-Decision`, `X-Policy-Version`, `Cache-Control: no-store`. 4. BLOCK → 403 `POLICY_BLOCKED` ohne Anbieteraufruf. 5. Vorschau: kein Anbieteraufruf, keine Persistenz, nur `decision`, `category_counts`, `transformed_text` (nicht bei BLOCK); prozesslokales Limit mit 429 und `Retry-After` (**Annahme**). 6. `/v1/models` zeigt nur freigegebene Aliase ohne Endpunkt.
- **Tests:** API: Fehlerkatalog-Tabelle aus `epic-01-gateway-api.md` Abschnitt 5 (T07, T25); Bodygrösse und Nachrichtenzahl aus `docs/quality/testfaelle/t11-last-quoten-limits.md` (T11 Teil); Fake Provider empfängt nur transformierten Text (T01); Audit-Start nicht schreibbar → kein Anbieteraufruf (T03); Audit-Ende scheitert → keine Antwort (T14); widerrufener Schlüssel → 401 (T06 Teil); Vorschau ruft nie den Provider-Port (T30 Vorschlag).
- **Abhängig:** D1-02, D1-05, D1-07, D1-09 · **Grösse:** L (5 h) · **Branch:** `feat/d1-08-data-plane`

### D1-09 Persistenz SQLite
- **Ziel:** Store-Ports I-5 mit SQLite: Richtlinienversionen, Protokoll nur Metadaten, Gateway-API-Schlüssel, Anbieter-Konfiguration, Nutzungszahlen.
- **Bezug:** Master §05 (Tabellenentwurf, reduziert), §04 Auth und Schlüssel, Audit und Fehler; P01 (Schlüssel), P08; DB-01, AUD-01 (Teil); T09 (Teil), T27 (Vorschlag).
- **Verzeichnisse:** `apps/gateway/src/gateway/adapters/persistence/sqlite/`, `migrations/`, `tests/integration/store/`.
- **Schnittstellen:** I-5 für D1-08 und D1-10; Spalte `tenant_id` mit festem Wert, damit der Wechsel zu PostgreSQL mit RLS (R2, ÄV-01 im Release-Plan; ADR-023 AB-1) ohne Modellbruch möglich ist (**Annahme**).
- **Abnahme:** 1. Tabellen: `policies` (unveränderlich, `version`, `digest`), `policy_activations`, `request_events` (nur Felder der §04-Allowlist), `api_keys` (Präfix, HMAC-SHA256-Digest mit Pepper aus Konfiguration, `revoked_at`), `provider_configs` (ohne Schlüssel, nur `secret_ref`), `usage_daily`, `admin_events`. 2. Schlüssel mit mindestens 256 Bit Zufall, Geheimnis nur einmal zurückgegeben, konstantzeitlicher Vergleich, Widerruf sofort wirksam. 3. Keine Spalte für Text, Treffer oder Prompt-Hash. 4. Migration per Alembic, Start legt Standardrichtlinie Version 1 an.
- **Tests:** Integration: Schema-Test «keine Textspalte»; Richtlinie ändern erzeugt neue Version, alte bleibt (T09 Teil); widerrufener Schlüssel wird abgelehnt; Digest ohne Pepper nicht reproduzierbar.
- **Abhängig:** D1-01, D1-02 · **Grösse:** M (4 h) · **Branch:** `feat/d1-09-sqlite-store`

### D1-10 Demo-Administrator-Anmeldung und Control-Plane-Endpunkte
- **Ziel:** Lokaler Demo-Administrator mit Session-Cookie und CSRF; Control Plane für Richtlinie, Protokoll, Anbieter, Schlüssel, Nutzung, Health.
- **Bezug:** Charter §13 Control Plane, Anmeldung; Master §06 Control Plane, §04 Auth; INV-26, INV-35; T06 (Teil), T28 (Vorschlag, ohne OIDC). Das lokale Passwort weicht bewusst von §02 («keine selbst entwickelte Passwortauthentisierung») und P01 (OIDC) ab; zulässig nur für D1 gemäss Charter §13.
- **Verzeichnisse:** `apps/gateway/src/gateway/api/{control,bff}/`, `apps/gateway/src/gateway/application/control/`, `tests/integration/control_plane/`.
- **Schnittstellen:** nutzt I-5; Endpunkte: Anmeldung/Abmeldung (Vorschlag aus D1-02), `GET /api/v1/me`, `GET/POST /api/v1/policies`, `POST /api/v1/policies/{id}/activate`, `GET /api/v1/audit/events`, `GET /api/v1/usage`, `POST /api/v1/service-accounts/{id}/keys` (ein vorab angelegtes Demo-Servicekonto), `DELETE /api/v1/keys/{id}`, `GET/POST /api/v1/provider-configs`, `GET /health/live`, `GET /health/ready`.
- **Abnahme:** 1. Passwort nur aus Konfiguration, konstantzeitlicher Vergleich, Anmeldeversuche begrenzt. 2. Cookie HttpOnly, SameSite=Strict, Secure (abschaltbar nur für `localhost`); CSRF-Header `X-CSRF-Token` bei jeder Mutation und jeder rohtexttragenden Session-Anfrage. 3. Verwaltungsendpunkte akzeptieren keinen API-Schlüssel (API-ABW-05). 4. Jede Mutation erzeugt einen `admin_events`-Eintrag ohne Inhalte. 5. Health ohne Konfigurationsdetails.
- **Tests:** API: ohne Session 401; ohne CSRF 403; API-Schlüssel auf Verwaltungsendpunkt 403; Schlüssel erstellen, einmal anzeigen, widerrufen, danach 401 auf Data Plane (T06 Teil); Passwort taucht in keiner Antwort auf.
- **Abhängig:** D1-09 · **Grösse:** M (3 h) · **Branch:** `feat/d1-10-admin-control-plane`

### D1-11 Weboberfläche Ausprobieren
- **Ziel:** Ansicht «Ausprobieren»: Eingabe, Vorschau «Das geht an den Anbieter», Entscheidung mit Kategorien, Antwort.
- **Bezug:** Charter §13 Oberfläche, §12 Hausstil; Master §07 User Journey 2–4, UX Acceptance; P06; T13 (Teil), T29 (Vorschlag); `docs/ux/screens/user/`, `docs/ux/designsystem/`.
- **Verzeichnisse:** `apps/web/src/{pages/playground,components}/`, `apps/web/src/i18n/`, Komponententests in `apps/web`.
- **Schnittstellen:** I-6; ruft Vorschau und Chat über D1-08 mit Session und CSRF; der Server prüft beim Senden erneut, die Oberfläche übermittelt nie den Vorschautext als geprüft.
- **Abnahme:** 1. Zustände prüft / verarbeitet / Antwort / gesperrt / Fehler, ohne Umgehungsschaltfläche. 2. Kategorien und Hinweis ohne Rohwerte; Platzhalter erklärt, keine Rückübersetzung. 3. Verlauf nur im Arbeitsspeicher, kein localStorage/IndexedDB; Neuladen löscht. 4. Antwort als escapter Text, kein HTML, keine Link-Vorschau. 5. Demo-Grenzen aus Abschnitt 7 sichtbar. 6. Tastaturbedienung, Fokusring 3px, 1280/768/390 px, hell/dunkel.
- **Tests:** Komponententests gegen Mock (I-6); E2E in D1-13; Prüfung «kein Browser-Speicher» (CL-07).
- **Abhängig:** D1-02 (Mock), D1-08 (echt) · **Grösse:** L (5 h) · **Branch:** `feat/d1-11-web-playground`

### D1-12 Weboberfläche Verwaltung
- **Ziel:** Ansichten Übersicht, Richtlinie, Anbieter, API-Schlüssel, Protokoll, Anmeldung.
- **Bezug:** Charter §13 Oberfläche; Master §07 Admin Screens; P08; UI-01; `docs/ux/screens/admin/`, `docs/ux/texte/`.
- **Verzeichnisse:** `apps/web/src/pages/{overview,policy,providers,keys,audit,login}/`.
- **Schnittstellen:** I-6; Control Plane aus D1-10.
- **Abnahme:** 1. Übersicht nur aggregiert (Anfragen, Sperrquote, Kategorien, Anbieterstatus). 2. Richtlinie: Aktion je Datenklasse und eigene Begriffe bearbeiten, neue Version anlegen und aktivieren, Plattform-Minimum nicht editierbar. 3. Anbieter: Demo-Anbieter aktiv; echte Anbieter mit Schlüssel write-only, Schlüssel nie wieder angezeigt. 4. API-Schlüssel: erstellen mit einmaliger Anzeige und Kopieren auf Klick, widerrufen. 5. Protokoll: Zeit, Entscheidung, Route, Richtlinienversion, Request-ID, keine Inhalte. 6. Leere, ladende und Fehlerzustände mit nächstem Schritt.
- **Tests:** Komponententests gegen Mock; E2E-Pfade in D1-13.
- **Abhängig:** D1-02 (Mock), D1-10 (echt) · **Grösse:** L (6 h) · **Branch:** `feat/d1-12-web-admin`

### D1-13 End-to-End- und Kanarientests, Demo-Drehbuch, Startanleitung
- **Ziel:** Nachweis des Durchstichs, Lecktests über die D1-Senken, reproduzierbare Vorführung.
- **Bezug:** Charter §13 Qualität; Master §04 PII-Leak, §10 T01, T08; QA-01; `docs/quality/suiten/kanarien-lecktests.md` Abschnitt 12; `docs/quality/teststrategie.md`.
- **Verzeichnisse:** `tests/e2e/`, `tests/security/canary_leak_d1/`, `docs/runbooks/demo-d1-drehbuch.md`, `docs/runbooks/demo-d1-start.md`.
- **Schnittstellen:** testet alle Tickets über die öffentliche API und die Oberfläche; Fake Provider aus D1-07 als eigener Prozess.
- **Abnahme:** 1. E2E: Anmelden → Ausprobieren mit Text aus E-Mail, Name, IBAN → Vorschau zeigt Platzhalter und `[REDACTED]` → Senden an Demo-Anbieter → Antwort; Text mit AHV wird gesperrt; Schlüssel erstellen und per API nutzen; Richtlinie ändern wirkt auf nächste Anfrage. 2. Kanarien `canary_leak_d1`: Pflichtfälle CL-01, -02, -03, -04, -06, -07, -10, -13, -16 und PK-1, PK-2 im PR-Gate, Laufzeit ≤ 3 min (**Annahme**). 3. Drehbuch mit synthetischen Beispieltexten, erwarteten Ergebnissen und den angesagten Grenzen. 4. Startanleitung für frischen Rechner, einmal von einer Person ausserhalb des Teams durchgespielt.
- **Tests:** E2E (Browser), Security (Kanarien), automatische Barrierefreiheitsprüfung der Hauptansichten (T29 Vorschlag).
- **Abhängig:** alle; Fixtures und Drehbuch ab Welle 1 · **Grösse:** L (5 h) · **Branch:** `feat/d1-13-e2e-canary-runbook`

## 7. Sichtbare Demo-Grenzen in der Oberfläche

Die Kopfzeilentexte stehen bereits in `docs/ux/texte/allgemein.de.json` (Schlüssel `allgemein.app.demo_label`, `allgemein.app.demo_notice`, SR-39); die übrigen Texte sind Vorschläge und dort zu ergänzen.

| Ort | Anzeige | Ticket |
|---|---|---|
| Kopfzeile jeder Ansicht | «Demo» und «Dies ist eine Demo, kein Produktivsystem. Verwenden Sie nur erfundene Testdaten. Die Erkennung ist nicht lückenlos.» | D1-11, D1-12 |
| Ausprobieren, Vorschau | «Platzhalter wie [PERSON_1] werden in der Antwort nicht zurückübersetzt.» | D1-11 |
| Ausprobieren, Erkennung | ohne lokales Modell: «Namen: einfache Heuristik. Lokales Modell nicht aktiv. Angaben zu Gesundheit und anderen besonders schützenswerten Themen werden nicht erkannt.»; mit Modell: Modellname | D1-06, D1-11 |
| Anbieter | Demo-Anbieter: «Simulation im Gateway. Es wird nichts versendet.» Echte Anbieter: «Nur mit synthetischen Daten verwenden.» | D1-07, D1-12 |
| Richtlinie | «Änderungen gelten ab der nächsten Anfrage. Eine zweite Freigabe gibt es im Demo nicht.» | D1-12 |
| Anmeldung | «Lokaler Demo-Zugang. Kein Single Sign-on.» | D1-12 |

## 8. Review-Checkliste Sicherheitsinvarianten (für jeden D1-PR)

1. Kein Rohtext, Treffertext oder Prompt-Hash in Datenbank, Logs, Fehlern, Ausnahmen, Audit (INV-13, INV-14, INV-15).
2. Fail closed: jeder Fehlerpfad vor dem Versand endet ohne Anbieteraufruf (INV-01, INV-02).
3. HTTP-Clients nur in den Anbieter-Adaptern und im Inferenz-Adapter (`gw_inference`); Kern `gw_privacy` ohne Netz, DB, Logs (ADR-014 R-03); feste Endpunkte, keine Redirects, keine Client-URLs, kein Fallback (INV-07, INV-08, INV-11).
4. Recheck auf der neu aufgebauten Payload (INV-06); Modell oder Heuristik heben keinen Regeltreffer auf (INV-03, INV-04); Platzhalter nur request-lokal (INV-42).
5. Antwort vollständig gepuffert und geprüft; Oberfläche zeigt Text, nie HTML (INV-10, INV-18).
6. Vorschau hat keinen Zugriff auf den Provider-Port (INV-12).
7. API-Schlüssel nur als Präfix und HMAC-Digest; Anbieterschlüssel nie in DB, Log oder Antwort (INV-27, INV-29). INV-28 (Secret Store) ist in D1 nicht erfüllt: Schlüssel aus Umgebungsvariable oder Prozessspeicher, dokumentierte Demo-Abweichung (A2).
8. Session und CSRF bei jeder Mutation und rohtexttragenden Session-Anfrage (INV-26).
9. Striktes Schema, Grenzen vor teurer Arbeit (INV-36, INV-37).
10. Eine Anfrage nutzt genau eine Richtlinienversion, sichtbar in Header und Protokoll (INV-30); Plattform-Minimum nicht unterschreitbar (INV-31); Audit-Start vor Versand, Audit-Ende vor Antwort (INV-33). INV-32 (zweite Identität für Lockerungen) ist in D1 mit einem einzigen Demo-Administrator nicht erfüllbar und als Grenze ausgewiesen (Abschnitte 7 und 9).
11. Browser hält Rohtext nur im Arbeitsspeicher; keine externen Skripte, Schriften, Telemetrie (INV-17, INV-19).
12. Nur synthetische Daten; Schlüsselformate nur als `text_parts`; Hygiene-Skript grün (INV-38).
13. Keine verbotenen Aussagen in Texten; Demo-Grenzen aus Abschnitt 7 vorhanden (INV-41; Charter §3.5, §12).

## 9. Nicht in D1

| Bereich | Nicht in D1 | Folge-Release (Vorschlag) |
|---|---|---|
| Laufzeit | mehrere Dienste, Hochverfügbarkeit, Kubernetes, Staging, IaC, Backups | Staging, IaC, Backups: PILOT Teil A (OPS-01); übrige im Release-Plan keinem Release zugeordnet |
| Data Plane | Streaming, Tools, Bilder, Dateien | nach MVP (P11) |
| Identität | OIDC/SSO, MFA, mehrere Mandanten, Rollenmodell, Vier-Augen-Freigabe (INV-32), Supportzugriff (P01, P02 nur teilweise) | R2 (IAM-01, DB-01, POL-02); Supportzugriff keinem Release zugeordnet (OP-07 im Release-Plan) |
| Entscheidung | Freigabe von UNKNOWN-Anwendungsfällen (UNKNOWN wird in D1 immer gesperrt) | R1 (POL-01) |
| Transformation | persistentes Mapping, Reidentifikation, Wiederherstellung der Originalwerte | nach MVP (P11; Master §11 «Nach MVP», eigene Bedrohungsanalyse) |
| Speicher | PostgreSQL mit RLS, Retention-Jobs, Löschaufträge, Secret Store/KMS | Secret Store: R1 (ROUTE-01, ADR-007); Retention: R1 (AUD-01); PostgreSQL mit RLS: R2 (DB-01); Löschaufträge: R2 (DB-03) |
| Erkennung | vollständige Mehrsprachigkeit, Sprach-Gate DE/EN/FR (T24), Entropieheuristik (ST-RULE-10), Base64-Prüfung (ST-RULE-12/-13), Adressen, trainierte NER, Kalibrierung, Goldset-Messung; HIGH_RISK nur mit zugeschaltetem Modell | R1 (PRIV-01) |
| Anbieter | Azure OpenAI, Bedrock, Vertex, Mistral, Routing nach Rechtsraum, lokale generative Route | R1/R2 (ROUTE-01) |
| Kosten | Quoten, Budgets, atomare Zähler (T11 nur Bodygrösse und Nachrichtenzahl) | R1 (COST-01) |
| Qualität | T05, T12, T15, T18–T20, Pentest, Lasttest, DAST | R1, PILOT (QA-01) |
| Oberfläche | englische Oberfläche, Self-Service-Onboarding, CSV-Export | R1 |

Sprach-Gate und Adresserkennung fehlen gegenüber §03 und P03. Das ist nur im Demo mit synthetischen Daten vertretbar und wird in der Vorführung angesagt. Für PILOT sind beide Pflicht.

## 10. Annahmen

| ID | Annahme | Begründung |
|---|---|---|
| A1 | Frontend React + TypeScript mit Vite, statisch vom Gateway ausgeliefert | Charter H5; ADR offen |
| A2 | Anbieterschlüssel in D1 nur aus Umgebungsvariable oder Prozessspeicher, nie in SQLite | §06 «Secret write-only»; kein Secret Store in D1; Abweichung von INV-28 nur für das Demo |
| A3 | IP-Adressen → CONTACT (PSEUDONYMIZE), Vertraulichkeitsmarker und eigene Begriffe → CONFIDENTIAL (BLOCK) | §03 nennt IP nicht; CONFIDENTIAL «BLOCK bei Treffer» |
| A4 | Oberfläche nutzt die Data Plane mit Session und CSRF statt API-Schlüssel | `docs/architecture/api-vertrag.md` (Sicherheitsschemata) |
| A5 | Schätzungen und Zeitfenster sind nicht gemessen | erster Durchlauf mit diesem Team |

## 11. Streichreihenfolge bei Verzug

> Ersetzt durch den Phasentor-1-Entscheid (`docs/konzeption/phasentor-1-entscheid.md`, Abschnitt 5 und 6 Punkt 5): zuerst Gemini-Adapter, dann die Ansichten Protokoll und Nutzung, dann Ollama-Adapter; der Anthropic-Adapter bleibt wegen OW-5 im Umfang. Die Liste unten ist nur noch Hintergrund.

1. Gemini-Adapter, danach Anthropic-Adapter (Demo-Anbieter und OpenAI-Adapter bleiben).
2. Ollama-Adapter aus D1-06 (Heuristik bleibt, Grenze wird angesagt).
3. Nutzungszahlen in der Übersicht (Protokoll bleibt).
4. Nicht streichbar: Fail closed, Recheck, Antwortprüfung, Kanarien-Pflichtfälle, Demo-Grenzen.

## Offene Punkte

> Die Punkte 1 bis 5 sind am Phasentor 1 behandelt; massgebend ist `docs/konzeption/phasentor-1-entscheid.md` (Abschnitt 5, Owner-Entscheide OW-1 bis OW-5). Der Wortlaut unten bleibt als Ausgangslage stehen.

1. Anbieterschlüssel (A2): Option A Umgebungsvariable, Option B Eingabe in der Oberfläche nur im Prozessspeicher, Option C verschlüsselt in SQLite. Empfehlung: A und B, C erst mit Secret Store.
2. Einordnung der IP-Adressen (A3) mit Privacy Engineer bestätigen; Klasse und Standardaktion von `IP_ADDRESS` sind auch in `policy-schema.md` offen (ÄV-02, OP-4) und müssen vor dem Freeze von D1-02 feststehen.
3. Plattform-Minimum für D1 (D1-04, Annahme SECRET und CH_ID) ist in der Spezifikation nicht aufgezählt; Bestätigung durch Security Engineer.
4. Login-, Logout- und CSRF-Ausgaberouten sind im OpenAPI-Vertrag nicht festgelegt (GAP-API-03); D1-02 setzt einen Vorschlag, ADR Frontend/BFF steht aus.
5. Echter Anbieter in der Vorführung: Auftraggeber entscheidet, ob ein eigener Schlüssel mit synthetischen Daten genutzt wird; Standard ist der Demo-Anbieter.
6. Teamgrösse und Startzeit nach Gate 1 sind nicht bestätigt; der Wellenplan setzt sechs parallele Teams mit zusammen rund elf Personen voraus (Abschnitt 5).
