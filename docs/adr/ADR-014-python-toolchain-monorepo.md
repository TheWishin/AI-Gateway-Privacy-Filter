# ADR-014: Python-Toolchain, Monorepo-Struktur und Datenschutz-Kern als reine Bibliothek mit Ports

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 (Stack-Vorschlag, ADRs), §03 (Detector-Port, Verarbeitungsstrategie, Fail closed), §04 (Supply Chain), §08 (CI/CD, Environments), §12 (Arbeitsweise 2, Erster Sprint); Charter H1, H2, H3, §13 (Demo D1); INV-13, INV-14, INV-39; `architekturvalidierung.md` 6.1 bis 6.3, `tech-stack-und-lizenzen.md` 3, 4.2, 8.1; ADR-001

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | 15.12.2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | ARCH-01 (Master v0.2 §11); ARCH-03 und SUP-01 (Umsetzung) |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Monolith), ADR-003 (lokale Inferenz), ADR-005 (RLS), ADR-009 (Fundstellen), ADR-010 (Frontend), ADR-011 (Zähler), ADR-012 (Anbieter-Adapter), ADR-013 (Platzhalter), ADR-015 (Regel-Engine) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt (Rolle Software-Architekt) |
| Beteiligte Fachrollen | Supply-Chain/Lizenz-Analyst, Security Engineer, Privacy Engineer, QA/Test Engineer, DevOps/Platform Engineer |
| Annahme durch | Chefarchitekt/PO; kein Entscheid des Auftraggebers nötig (Technologie ist laut Master v0.2 «Entscheidungen, die der Auftraggeber noch bestätigen muss» ein Vorschlag des Teams) |

## Kontext

Drei verbundene Fragen sind vor dem ersten Commit des Demo-Schnitts D1 zu entscheiden (Charter §13: Gate 1 heute Nacht, Demo am Abend des 15.12.2026):

1. **Toolchain (H1):** Laufzeitversion, Abhängigkeitsverwaltung mit Lockfile und Hashes, Lint, Typprüfung, Tests, Schemabibliothek.
2. **Monorepo (H2):** Verzeichnisstruktur gemäss Master v0.2 §12 Arbeitsweise 2 und wie die Python-Pakete darin gebunden werden.
3. **Kernschnitt (H3):** Wird der Datenschutz-Kern `packages/privacy` als eigenständige Bibliothek ohne Netz-, Datenbank- und Log-Seiteneffekte mit Ports gebaut (Master v0.2 §03 Detector-Port) oder als Modul innerhalb von `apps/gateway`?

Randbedingungen:

- ADR-001 legt den modularen Monolithen fest (ein Image, Rollen `data`/`control`/`jobs`, Profil `all-in-one` für D1) und übernimmt die Importregeln IR-01 bis IR-09 aus `architekturvalidierung.md` 6.3 samt IR-10 bis IR-12. Dieses ADR legt fest, **mit welchen Werkzeugen und in welcher Paketform** diese Grenzen gebaut und erzwungen werden.
- D1 verlangt: ein Prozess, FastAPI liefert API und gebaute Weboberfläche, Start mit einem Befehl, Python 3.12, SQLite, Demo-Anbieter ohne Netzwerk als Standard (Charter §13).
- Master v0.2 §04 nennt Lieferkettenangriffe als Bedrohung; `tech-stack-und-lizenzen.md` Kernaussage 2 belegt reale Vorfälle 2026 im selben Umfeld. Hash-Pinning ist damit Pflicht.
- ANNAHME: Das Team umfasst wenige Entwickler und KI-Agenten, die parallel an getrennten Paketen arbeiten; harte, maschinell geprüfte Grenzen sind wichtiger als Bequemlichkeit.

## Entscheidungstreiber

1. Sicherheitsinvarianten: kein Rohtext in Logs (INV-13, INV-14), kein Egress ausserhalb der Adapter (INV-01, INV-07), gepinnte und verifizierte Artefakte (INV-39).
2. Durchsetzbarkeit der Grenzen durch CI statt Konvention (RISK-ARCH-09 Erosion unter Zeitdruck).
3. Tragfähigkeit für D1 bis zum 15.12.2026 abends, ohne Umbau für den MVP.
4. Testbarkeit des Kerns ohne GPU, Netz und Datenbank (skriptbarer Classifier, Fake Provider).
5. Lizenz- und Lieferkettenlage gemäss `tech-stack-und-lizenzen.md` (nur geprüfte Werkzeuge, Lizenzklasse A).
6. Betrieb SaaS und On-Prem/offline, Umkehrbarkeit.

## Optionen

### Teilfrage 1: Abhängigkeitsverwaltung

**Option 1A: uv mit Workspace und einem Lockfile.** Ein Wurzel-`pyproject.toml` deklariert die Python-Pakete als Workspace-Mitglieder (`tool.uv.workspace`, Quelle 2). `uv.lock` enthält alle Mitglieder mit Artefakt-Hashes; CI und Image-Build nutzen ausschliesslich `uv sync --locked`, ein CI-Job `uv lock --check`; Cooldown über `exclude-newer = "7 days"` (Quelle 1, Abschnitt 8.1). uv verwaltet auch die venv.

**Option 1B: Poetry.** Lockfile mit Hashes je Projekt, verbreitet und ausgereift. Mehrere Pakete im Monorepo über Pfadabhängigkeiten; ein natives Workspace-Konzept mit einem gemeinsamen Lockfile ist mir nicht belegt (UNVERIFIZIERT (Modellwissen)). Version, Lizenz und Schwachstellenlage von Poetry sind in `tech-stack-und-lizenzen.md` nicht geprüft.

**Option 1C: pip-tools mit pip `--require-hashes`.** `pip-compile --generate-hashes` erzeugt `requirements*.txt`, installiert wird mit pip 26.3.1 (MIT) und `--require-hashes` (pip als Alternative in Quelle 1, Abschnitt 4.2). Universelles Format, wenig Magie. pip-tools selbst ist in Quelle 1 nicht geprüft (Version, Lizenz UNVERIFIZIERT (Modellwissen)); lokale, editierbare Pakete und Hash-Pflicht vertragen sich schlecht (UNVERIFIZIERT (Modellwissen)); kein Workspace, kein eingebauter Cooldown.

### Teilfrage 2: Kernschnitt

**Option 2A: Kern als eigene Bibliothek `packages/privacy` mit Ports.** Eigenes Workspace-Mitglied (Distribution `gw-privacy`, Importpaket `gw_privacy`) mit eigenem `pyproject.toml`, eigener Abhängigkeits-Allowlist und eigenen Tests. Der Kern definiert den Port `LocalClassifier` und konsumiert nur injizierte Adapter. Er importiert weder `gateway` noch I/O-Bibliotheken.

**Option 2B: Kern als Modul `gateway.privacy` innerhalb von `apps/gateway`.** Ein Python-Paket, Reinheit nur über import-linter-Verträge und Review. Weniger Konfiguration; die Gateway-Abhängigkeiten (httpx, SQLAlchemy, FastAPI) sind in derselben Umgebung installiert und damit versehentlich importierbar.

**Option 2C: Kern als eigener Dienst.** Privacy Engine als separater Prozess mit eigener API. Widerspricht ADR-001 und Master v0.2 §02 («erst bei gemessenem Bedarf aufteilen»), schafft eine zusätzliche Netzgrenze, über die Rohtext läuft. Bleibt Evolutionsoption (ADR-001, Auslöser S-02).

### Teilfrage 3: Repo-Struktur

**Option 3A: Master v0.2 §12 wörtlich.** **Option 3B: §12 mit den Ergänzungen aus `architekturvalidierung.md` 6.1** (`packages/inference`, `tests/architecture`, `tools/fake_provider`, `spikes/`) **plus Startartefakte für D1** (`compose.yaml`, `Dockerfile` an der Wurzel). **Option 3C: Polyrepo** (Kern, Gateway, Web getrennt).

## Trade-offs

**Teilfrage 1**

| Kriterium | 1A uv | 1B Poetry | 1C pip-tools + pip |
|---|---|---|---|
| Sicherheit (Hash-Pinning, Cooldown) | Lockfile mit Hashes, `--locked`, relativer Cooldown belegt (Quelle 1, 8.1); Verifikationssemantik im Skeleton zu bestätigen | Hashes im Lockfile (UNVERIFIZIERT (Modellwissen)); Cooldown nicht belegt | `--require-hashes` ausgereift; kein Cooldown |
| Monorepo mit mehreren Paketen | nativer Workspace, ein Lockfile (Quelle 2) | Pfadabhängigkeiten, je Paket eigenes Lock (UNVERIFIZIERT (Modellwissen)) | je Paket eigene Requirements; editierbare Pakete umständlich |
| Prüfstand Lieferkette | geprüft: 0.13.15, MIT OR Apache-2.0, OSV 7 (2026: 4, eine kritisch, behoben 0.13.4), 0.x, keine PyPI-Attestierung (Quelle 1, 4.2, 8.3) | nicht geprüft | pip geprüft, pip-tools nicht |
| Aufwand für D1 | gering, ein Werkzeug für Python-Laufzeit, venv, Lock, Sync | mittel, zusätzliches Lieferketten-Review vor Nutzung | mittel, mehrere Dateien, Hash-Pflege für lokale Pakete |
| Umkehrbarkeit | Export nach `requirements.txt` mit Hashes und Installation mit pip möglich (UNVERIFIZIERT (Modellwissen), im Skeleton prüfen) | mittel | hoch (Standardformat) |
| Risiko | hohe Release-Frequenz (101 Releases in 12 Monaten), proprietäres Lockformat | geringe Teamvertrautheit im Monorepo-Fall (ANNAHME) | Wartungsaufwand, kein Workspace |

**Teilfrage 2**

| Kriterium | 2A Bibliothek mit Ports | 2B Modul im Gateway | 2C eigener Dienst |
|---|---|---|---|
| Sicherheit und Invarianten | Reinheit strukturell: Gateway-Abhängigkeiten fehlen in der Kern-Testumgebung, Import scheitert; zusätzlich Importverträge | Reinheit nur per Vertrag; I/O-Bibliotheken zur Laufzeit importierbar | neue Netzgrenze mit Rohtext, eigene Logging-Disziplin nötig |
| Datenschutz | Kern ohne Logger, kann keinen Rohtext protokollieren | gleich, aber nur so lange der Vertrag hält | zweiter Ort mit Rohtext im Speicher und auf der Leitung |
| Testbarkeit | eigenständig, ohne GPU, Netz, DB; deterministisch | gut, aber Tests laufen in der vollen Gateway-Umgebung | Integrationstests über Netz nötig |
| Aufwand D1 | ein zusätzliches `pyproject.toml` und Workspace-Eintrag | minimal | nicht erreichbar bis Demo |
| Wiederverwendung (Benchmark, Datei-Pipeline, MCP; `architekturvalidierung.md` 10.2) | direkt einbindbar | spätere Extraktion nötig | über API |
| Review-Grenze (H8: Pflicht-Security-Review) | Pfad `packages/privacy/` eindeutig (CODEOWNERS) | Pfad im Gateway, leichter vermischt | eigenes Repo-Verzeichnis |
| Umkehrbarkeit | 2A → 2C ist eine dünne Dienst-Hülle (ADR-001) | 2B → 2A erfordert Umzug und Importänderungen | Rückbau aufwendig |

**Teilfrage 3:** 3A fehlt ein Ort für Inferenz-Adapter ausserhalb des Kerns, für Architekturtests und für den Fake Provider (GAP-STK-08 ergänzend: kein Ort für Lizenzhinweise und `models.lock`). 3C verdoppelt CI, Versionierung und Lockfiles und bricht die atomare Änderung von Vertrag, Kern und Gateway in einem Pull Request. 3B übernimmt §12 und ergänzt nur, was ADR-001 und die Durchsetzung brauchen.

## Entscheid

**1A uv, 2A Bibliothek mit Ports, 3B Struktur nach §12 mit Ergänzungen.** Begründung: Nur 1A liefert Workspace, ein gemeinsames Lockfile mit Hashes und Cooldown aus einem Werkzeug, das der Supply-Chain-Track bereits geprüft hat; 1B und 1C bräuchten vor D1 ein zusätzliches Review oder Handarbeit bei Hashes. 2A macht die wichtigste Invariante des Kerns (keine Seiteneffekte) zu einer Eigenschaft der Paketierung statt einer Konvention; der Mehraufwand gegenüber 2B ist eine Datei. 2C ist ohne gemessenen Bedarf nicht zulässig.

### Toolchain

| Werkzeug | Festlegung | Version am 14.12.2026 (Quelle 1) | Lizenz |
|---|---|---|---|
| Python | D1: genau **3.12** (`.python-version`, `requires-python = ">=3.12"`); Code ohne Sprachmerkmale ab 3.13; zusätzlicher CI-Job auf 3.14 (in D1 nicht blockierend) | 3.12 nur Sicherheitskorrekturen bis 10/2028 (Quelle 3); Patchstand 3.12.x UNVERIFIZIERT (Modellwissen) | PSF |
| uv | Workspace, `uv.lock` mit Hashes, `uv sync --locked`, `uv lock --check`, `exclude-newer = "7 days"`; uv-Version in CI fest per Checksumme oder Image-Digest | 0.13.15 | MIT OR Apache-2.0 |
| Ruff | Lint und Format; `flake8-tidy-imports.banned-api` für `logging`, `print`, `importlib` ausserhalb erlaubter Module (Quelle 2) | 0.17.7 | MIT |
| mypy | `strict = true` für alle Pakete; Kern ohne `type: ignore` ausser mit Ticket | 2.4.1 | MIT |
| import-linter | Importverträge IR-01 bis IR-12 (ADR-001) | 2.17 | BSD-2-Clause |
| pytest, pytest-asyncio, hypothesis | Unit-, Property- und Integrationstests; hypothesis für Offsets und Unicode (ADR-015) | 9.2.0, 1.5.0, 6.173.3 | MIT, Apache-2.0, MPL-2.0 (nur Dev) |
| Pydantic v2 | Schemas an Systemgrenzen mit `strict`, `extra="forbid"`, `frozen`, `hide_input_in_errors=True` (letzteres belegt, Quelle 2; übrige Schlüssel UNVERIFIZIERT (Modellwissen)) | 2.14.4 | MIT |
| FastAPI, Uvicorn | nur in `apps/gateway`; ohne Extra `[standard]` | 0.168.1, 0.57.0 | MIT, BSD-3-Clause |
| SQLAlchemy, Alembic | nur in `gateway.adapters.persistence` und `migrations/` | 2.1.10, 1.20.1 | MIT |
| httpx | nur in `gw_inference` und `gateway.adapters.{providers,oidc,secrets}` (IR-08) | 0.29.0 | BSD-3-Clause |
| Node, pnpm, Vite | nur zur Build-Zeit für `apps/web` (Multi-Stage-Build), Lockfile eingefroren | 26.15.0, 12.29.0, 8.4.3 | MIT |

Versionen sind Startwerte; massgeblich ist das Lockfile. Die exakten Pins entstehen beim ersten `uv lock` mit Cooldown und können deshalb von dieser Tabelle abweichen.

### Zielstruktur

```text
.
├── pyproject.toml          # uv workspace root: members, ruff, mypy, pytest, importlinter; no runtime code
├── uv.lock                 # one lockfile with hashes for all Python members
├── .python-version         # 3.12 (D1)
├── compose.yaml            # D1: service "gateway"; optional profile "ollama"
├── Dockerfile              # stage 1 web build (pnpm, frozen lockfile), stage 2 uv sync --locked --no-dev, stage 3 runtime
├── apps/
│   ├── gateway/            # distribution gw-gateway, import package gateway
│   │   ├── pyproject.toml
│   │   └── src/gateway/    # bootstrap/ api/ application/ domain/ adapters/ platform/ jobs/ (ADR-001)
│   │       └── adapters/persistence/sqlite/   # D1 only; postgres/ follows for MVP
│   └── web/                # Vite SPA (React, TypeScript), pnpm-lock.yaml, build output dist/
├── packages/
│   ├── privacy/            # distribution gw-privacy, import package gw_privacy (pure core)
│   │   ├── pyproject.toml  # runtime dependencies from allowlist R-07 only
│   │   ├── src/gw_privacy/ # types.py ports.py errors.py normalize/ rules/ classifier_contract/
│   │   │                   # heuristics/ resolve/ policy/ transform/ egress/ output/ pipeline.py
│   │   └── tests/          # runs with gw-privacy installed alone
│   ├── inference/          # distribution gw-inference: Ollama and OpenAI-compatible classifier adapters
│   └── contracts/openapi/gateway-v1.yaml   # exists; not a Python package
├── tools/fake_provider/    # test double as separate process; never in an image
├── migrations/             # Alembic; D1 SQLite baseline, MVP new PostgreSQL baseline with RLS
├── infra/                  # MVP: compose profiles split/all-in-one, IaC
├── scripts/                # existing repo hygiene check; demo start script
├── spikes/                 # existing; not a workspace member, not in any image
├── tests/{unit,integration,e2e,security,architecture,fixtures}/
└── docs/
```

Auszug Wurzel-`pyproject.toml` (illustrativ, Syntax im Skeleton zu prüfen):

```toml
[tool.uv.workspace]
members = ["packages/privacy", "packages/inference", "apps/gateway"]

[tool.uv]
exclude-newer = "7 days"
```

### Regeln

1. **R-01 Ein Lockfile:** Jede Python-Abhängigkeit steht in `uv.lock`; Installation in CI und Image nur mit `--locked`. Änderung am Lockfile nur mit Review; kein Auto-Merge für Laufzeitabhängigkeiten (Quelle 1, 8.4).
2. **R-02 Interne Pakete nur aus dem Workspace:** `gw-privacy`, `gw-inference`, `gw-gateway` werden ausschliesslich als Workspace-Quellen aufgelöst, nie aus einem öffentlichen Index (RISK-STK-11). Namenskollision auf PyPI vor dem ersten Lock prüfen.
3. **R-03 Kern ohne Seiteneffekte:** `gw_privacy` liest und schreibt weder Netz, Datenbank, Dateisystem noch Logs, liest weder Uhrzeit noch Umgebungsvariablen und erzeugt keinen Zufall. Was es braucht (Deadline, Request-ID, Policy-Snapshot, Konfiguration), kommt als Parameter.
4. **R-04 Kern ohne Logger:** Der Kern liefert Ergebnisse als Werte (Entscheidung, Kategorienzählung, Grundcodes als Enum). Protokolliert wird nur im Gateway über `platform.observability` mit Allowlist (IR-09).
5. **R-05 Fehler ohne Freitext:** Ausnahmen des Kerns tragen nur Enum-Grundcodes; Pydantic-Validierungsfehler werden im Kern gefangen und in Grundcodes übersetzt, nie weitergereicht (Pydantic-Fehler können Eingaben enthalten; Gegenmittel `hide_input_in_errors`).
6. **R-06 Eine asynchrone Grenze:** Kernfunktionen sind synchron und deterministisch. Einzige asynchrone Stelle ist der Aufruf von `LocalClassifier.classify` (async gemäss Master v0.2 §03). Zeitlimits setzt der Aufrufer im Gateway; der Kern startet keine Threads, Tasks oder Prozesse.
7. **R-07 Abhängigkeits-Allowlist des Kerns:** Laufzeitabhängigkeiten von `gw-privacy` nur: Standardbibliothek ohne I/O-Module, `pydantic` (Schema-Validierung des Classifier-Resultats und der Policy), `phonenumbers` (keine Abhängigkeiten, kein Netzverkehr laut Quelle 1, 4.1). Jede Erweiterung, etwa eine Regex-Engine aus ADR-015, braucht dieses ADR oder einen Nachfolger und eine Lizenzprüfung.
8. **R-08 Abhängigkeitsverbot:** `packages/privacy` importiert nichts aus `apps/*` und nichts aus `packages/inference` (IR-01). Richtung nur Gateway → Kern und Inferenz → Kern.
9. **R-09 Spikes bleiben draussen:** `spikes/` ist kein Workspace-Mitglied; Übernahme von Spike-Code nur per Pull Request mit Review nach dem Phasentor (Charter §10 Regel 6).

### Ports

| Port | Art | Definiert in | Signatur (illustrativ) | Adapter D1 | Adapter MVP |
|---|---|---|---|---|---|
| `LocalClassifier` | ausgehend, async | `gw_privacy.ports` | `classify(text: SensitiveText, ctx: ClassificationContext) -> ClassifierResponse` (Rohresultat, AE-21) | Namensheuristik im Kern (rein, im Resultat als Heuristik gekennzeichnet); Ollama in `gw_inference` (optional) | Runtime nach ADR-003 |
| `Normalizer` | interne Komponente | `gw_privacy.normalize` | `normalize(text) -> NormalizedView` mit Offset-Abbildung (ADR-015) | Kern | Kern |
| `RuleScanner` | interne Komponente | `gw_privacy.rules` | `scan(view, rule_pack) -> list[Detection]` | Kern (Regeln aus D1-Umfang) | Kern, optional weiterer Detektor (Presidio) hinter derselben Schnittstelle |
| `ClassifierContract` | interne Komponente | `gw_privacy.classifier_contract` | `validate(response, view) -> ValidatedResult \| Rejection` (ADR-009) | Kern | Kern |
| `PolicyEngine` | interne Komponente | `gw_privacy.policy` | `decide(detections, snapshot) -> Decision` (BLOCK > REDACT > PSEUDONYMIZE > ALLOW) | Kern | Kern |
| `Transformer` | interne Komponente | `gw_privacy.transform` | `apply(original, decision) -> TransformedText` (Platzhalter nach ADR-013) | Kern | Kern |
| `EgressRecheck` | interne Komponente | `gw_privacy.egress` | `recheck(transformed, ...) -> ApprovedEgressPayload \| Block`; einzige Quelle von `ApprovedEgressPayload` mit `CanonicalRequest` | Kern | Kern |
| `OutputFilter` | interne Komponente | `gw_privacy.output` | `check(response_text, issued_placeholders) -> ReleasableResponse \| Block` | Kern | Kern |
| `ProviderPort` | ausgehend | `gateway.domain` | `complete(payload: ApprovedEgressPayload, auth: EgressAuthorization, deadline) -> CanonicalResponse` (Zuschnitt ADR-012) | Demo-Anbieter ohne Netz; OpenAI, Anthropic, Gemini nur mit Kundenschlüssel | wie D1, weitere nach ADR |
| `CounterPort` | ausgehend | `gateway.domain` | `admit(tenant, actor, estimate) -> AdmissionLease`; `settle(lease, usage)` | prozesslokal oder SQLite (Wahl in ADR-011) | PostgreSQL, optional Valkey (ADR-011) |
| `AuditPort`, `PolicySnapshotPort`, `IdentityPort`, `SecretPort` | ausgehend | `gateway.domain` | gemäss `architekturvalidierung.md` 6.2 | SQLite; lokaler Demo-Administrator; Schlüssel aus Konfiguration | PostgreSQL mit RLS; OIDC (ADR-002); Secret Store (ADR-007) |

«Interne Komponente» heisst: als `Protocol` typisiert, austauschbar und einzeln testbar, aber ohne I/O und deshalb im Kern implementiert. Ausgehende Ports des Gateways liegen in `gateway.domain`, nicht im Kern; der Kern kennt weder Anbieter noch Zähler noch Datenbank.

### Durchsetzung des Abhängigkeitsverbots

| Nr. | Mechanismus | Prüft | Lücke, die der nächste Mechanismus schliesst |
|---|---|---|---|
| D-1 | Paketierung: Kern-Tests laufen in einer Umgebung, in der nur `gw-privacy` und seine Allowlist installiert sind (uv-Option für ein einzelnes Mitglied, UNVERIFIZIERT (Modellwissen)) | Import von `gateway`, httpx, SQLAlchemy scheitert zur Laufzeit | Standardbibliothek ist immer vorhanden |
| D-2 | import-linter `forbidden`: IR-01 (Kern), IR-03 (Inferenz), IR-08, IR-09 | statische Importe, auch externe Pakete auf Wurzelebene (Quelle 2) | Wirksamkeit für Standardbibliothek unbelegt (IR-02) |
| D-3 | AST-Fitnesstest `tests/architecture/test_privacy_core_purity.py`: verbietet in `gw_privacy` u. a. `socket`, `http`, `urllib`, `subprocess`, `logging`, `sqlite3`, `os.environ`, `time`, `random`, `importlib`, `open`, `print` | Standardbibliothek, dynamische Importe, Aufrufe | statische Analyse sieht keine Laufzeitumgehung |
| D-4 | Laufzeittest: Kern-Tests mit blockiertem Socket-Modul und einem Log-Handler, der bei jedem Eintrag fehlschlägt (`architekturvalidierung.md` 6.3) | tatsächliche Seiteneffekte im Testpfad | nur getestete Pfade |
| D-5 | Allowlist-Test: liest `packages/privacy/pyproject.toml` und schlägt bei jeder Abhängigkeit ausserhalb R-07 fehl | schleichende Erweiterung | – |
| D-6 | CODEOWNERS und Pflicht-Security-Review für `packages/privacy/` (H8) | Review-Grenze | – |

Alle sechs sind ab dem ersten Commit Merge-Gate. Für IR-01, IR-02, IR-03 und R-07 gibt es keine Ausnahmen; für andere Verträge nur befristete, im Repo begründete Ausnahmen mit Ticket. Die Mechanismen sind Entwicklungsleitplanken, keine Sicherheitsgrenze gegen böswilligen Code (ADR-001).

### Demo D1 gegenüber MVP

| Aspekt | Demo D1 (Charter §13) | MVP (Master v0.2) |
|---|---|---|
| Laufzeit | ein Prozess, Profil `all-in-one`; Uvicorn liefert API und `apps/web/dist` | Profile `split` und `all-in-one` (ADR-001) |
| Start | `docker compose up` an der Wurzel; alternativ Startskript mit `uv sync --locked` und gebauter Weboberfläche | Compose bzw. IaC, signierte Images per Digest (Quelle 1, 8.3) |
| Persistenz | SQLite über SQLAlchemy mit Standardbibliothekstreiber `sqlite3`, synchron in einem Threadpool hinter asynchronen Ports (kein zusätzliches Paket); Alembic-Baseline für SQLite | PostgreSQL mit RLS, asyncpg als einziger Treiber (Quelle 1, D-STK-05); neue Alembic-Baseline; keine Datenübernahme aus dem Demo (nur synthetische Daten) |
| Mandanten, DB-Rollen | ein Mandant; RLS und Rollentrennung nicht nachgewiesen, im Demo als Grenze ausgewiesen | RLS `ENABLE`/`FORCE`, Rollen je Prozessrolle (ADR-005) |
| Classifier | Namensheuristik im Kern; Ollama optional als eigener Prozess | Runtime nach ADR-003, Digest gepinnt |
| Anbieter | Demo-Anbieter ohne Netz als Standard; echte Adapter nur mit Kundenschlüssel und synthetischen Daten | Allowlist-Routen, Egress-Proxy |
| Python | 3.12 | Basisversion per eigenem ADR (siehe Widersprüche) |
| Unverändert ab D1 | Kern `gw_privacy`, Ports, Importverträge, Lockfile mit Hashes, Kern ohne Logger | – |

Der Übergang D1 → MVP tauscht Adapter und Bootstrap-Konfiguration; Kern, Ports und Workspace bleiben.

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Lockfile-Gate | CI bricht ab bei veraltetem Lock (`uv lock --check`) und bei manipuliertem Hash in `uv.lock` | DevOps/Platform Engineer | SUP-01 | offen |
| Importverträge | je Vertrag IR-01 bis IR-12 ein absichtlich verletzendes Testmodul lässt die CI fehlschlagen | Software-Architekt | ARCH-03 | offen |
| Kernreinheit | D-1 bis D-5 grün; Negativbeispiel mit `import logging` im Kern wird erkannt | QA/Test Engineer | ARCH-03 | offen |
| Wirksamkeit IR-02 | Spike klärt, ob import-linter Standardbibliotheksmodule verbieten kann; sonst ist D-3 massgeblich | Software-Architekt | SPIKE-ARCH-01 | offen |
| Hash-Verifikation | Installation mit verändertem Artefakt scheitert (Semantik aus Quelle 1, 8.1 bestätigen) | Supply-Chain/Lizenz-Analyst | SUP-01 | offen |
| D1-Startpfad | auf sauberem Rechner führt ein Befehl zu `/health/ready` positiv und erreichbarer Oberfläche; keine Netzverbindung ausser optional zu Ollama | DevOps/Platform Engineer | ARCH-13 (Vorschlag) | offen |
| Typprüfung | `mypy --strict` ohne Fehler für alle Workspace-Mitglieder | Reviewer | ARCH-03 | offen |
| Vorwärtskompatibilität | CI-Job Python 3.14 grün vor MVP-Gate | Software-Architekt | ARCH-14 (Vorschlag) | offen |

Neubeurteilung, wenn (a) uv die Hash-Verifikation nicht wie angenommen durchsetzt (dann Export und pip `--require-hashes` als Installationsweg), (b) eine Kernanforderung zwingend I/O braucht (dann Port statt Ausnahme), (c) uv eine kompromittierte Version ausliefert (dann Wechsel auf Option 1C, vorbereitet durch den Exportweg).

## Konsequenzen

**Positiv:** Der Kern ist ohne GPU, Netz und Datenbank vollständig testbar; die Kernanteile von T01, T02, T16 und T17 laufen als schnelle Unit-Tests mit skriptbarem Classifier; die Prüfung am Fake Provider bleibt Integrationstest. Rohtext kann den Kern nicht über Logs verlassen, weil der Kern keinen Logger hat. Ein Lockfile für alle Python-Pakete vereinfacht SCA, SBOM (Quelle 1, 8.2) und Updates. D1 und MVP teilen Kern und Struktur.

**Negativ und Restrisiken:** uv ist 0.x mit hoher Release-Frequenz und eigener Schwachstellenhistorie (RISK-STK-09); proprietäres Lockformat. Python 3.12 ist bereits im Security-only-Modus (RISK-STK-06 sinngemäss). Statische Prüfungen sehen keine dynamischen Umgehungen; Python erzwingt Reinheit nicht zur Laufzeit. Synchrone, CPU-lastige Kernfunktionen können die Ereignisschleife blockieren (RISK-ARCH-06), solange der Aufrufer sie nicht auslagert (ADR-015). SQLite in D1 zeigt weder RLS noch Rollentrennung.

**Folgearbeiten:** Repo-Skeleton (ARCH-03), Lockfile-Gate (SUP-01), Fitnesstests in `tests/architecture`, CODEOWNERS, Dockerfile und `compose.yaml` für D1, Renovate-Regeln für `uv.lock` und uv-Version (SUP-06), Allowlist-Test R-07.

**Auswirkungen auf Sicherheit und Datenschutz:**

| Folge | Mechanismus | Invariante |
|---|---|---|
| keine Rohtexte in Logs durch den Kern | Kern ohne Logger (R-04), Fehler ohne Freitext (R-05), D-3, D-4 | INV-13, INV-14 |
| kein Egress aus dem Kern | kein Netzmodul im Kern (R-03, D-1 bis D-4); Egress nur in Adaptern hinter `ProviderPort` mit `ApprovedEgressPayload` | INV-01, INV-06, INV-07 |
| Schutz gegen kompromittierte Releases | Hashes im Lockfile, `--locked`, Cooldown 7 Tage, uv-Version per Checksumme, Image per Digest | INV-39, RISK-STK-01, RISK-STK-09 |
| keine Abhängigkeitsverwechslung | Workspace-Quellen ohne Index-Fallback (R-02) | RISK-STK-11 |
| keine Lizenzrisiken im Auslieferungsumfang | alle Laufzeitwerkzeuge Klasse A; hypothesis (MPL-2.0) nur Dev; LGPL vermieden (asyncpg, eigene Prüfziffern) | SEC-STK-01 |

**Betriebs- und Kostenfolgen:** D1 braucht keinen Zusatzdienst (SQLite, Demo-Anbieter, Ollama optional). Node läuft nur im Build. Keine Lizenzkosten für die Werkzeuge (alle permissiv laut Quelle 1); laufende Kosten entstehen als Wartungsaufwand: Updates der uv-Version zweiwöchentlich, Laufzeitabhängigkeiten wöchentlich gebündelt (Quelle 1, 8.4), Pflege der Importverträge. Ein zusätzlicher CI-Job (Python 3.14) verlängert die CI-Laufzeit. Zahlen siehe internes Dokument, nicht im Repo.

### Widersprüche zu vorhandenen Konzeptdokumenten

| Nr. | Stelle | Widerspruch | Auflösung in diesem ADR |
|---|---|---|---|
| W-1 | `tech-stack-und-lizenzen.md` 3, B-11, D-STK-01; `architekturvalidierung.md` 8 (H1) und 13 Punkt 8 | empfehlen Python 3.14 statt 3.12 | D1 bleibt bei 3.12 (Charter §13 ist verbindlicher Rahmen). Basisversion für den MVP entscheidet ein eigenes ADR; Vorbereitung durch 3.14-CI-Job und `requires-python = ">=3.12"`. Widerspruch bleibt offen, nicht aufgelöst |
| W-2 | `architekturvalidierung.md` 11 | abweichende Nummern: dort ADR-014 = Policy-Snapshot, ADR-015 = Modulgrenzen, ADR-012 = Zähler, ADR-011 = Provider, ADR-010 = Span, ADR-009 = Frontend, ADR-021 = Basisversionen | Massgeblich ist die Nummerierung dieses ADR-Satzes (ADR-009 Fundstellen, 010 Frontend, 011 Zähler, 012 Anbieter-Adapter, 013 Platzhalter, 014 dieses ADR, 015 Regel-Engine). Der dortige Kandidat «ADR-015 Modulgrenzen» ist durch ADR-001 und dieses ADR abgedeckt; «Policy-Snapshot» und «Basisversionen» brauchen neue Nummern durch den Integrator |
| W-3 | `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` ÄV-1 | Port heisst dort `ProviderAdapter` mit drei Methoden, in ADR-001 und `architekturvalidierung.md` `ProviderPort` | Name und Zuschnitt entscheidet ADR-012; dieses ADR legt nur den Ort fest (`gateway.domain`, nicht im Kern) |
| W-4 | Master v0.2 §03 Detector-Port | liefert `DetectionResult`; hier `ClassifierResponse` (Rohresultat, AE-21) | Änderungsvorschlag aus `architekturvalidierung.md` übernommen; Validierung im Kern, Endform mit ADR-009 und ADR-003 |
| W-5 | `architekturvalidierung.md` 6.1 | `tools/fake_provider` nie in einem Image; D1 verlangt einen Demo-Anbieter im Produkt | getrennt: Demo-Anbieter ist ein Adapter in `gateway.adapters.providers` ohne Netz; Fake Provider bleibt Testprozess. Demo-Anbieter darf nie stille Ausweichroute sein (INV-08) |
| W-6 | Charter H1 | SQLAlchemy async mit PostgreSQL; D1 nutzt SQLite synchron im Threadpool | nur D1-Adapter; Ports bleiben asynchron |
| W-7 | `architekturvalidierung.md` H5, Auflage 5 | Sicherheits-Header setzt der Ingress; D1 hat keinen Ingress | Gateway setzt die Header in D1; Festlegung in ADR-010 |
| W-8 | Master v0.2 §12 | Struktur ohne `packages/inference`, `tests/architecture`, `tools/`, Startartefakte | Änderungsvorschlag zu H2, deckungsgleich mit ADR-001 W-07 |

### Verträglichkeit mit anderen ADRs

| ADR | Verträglich, weil |
|---|---|
| ADR-001 Monolith | gleiche Pakete und Importregeln; dieses ADR liefert Werkzeug und Paketform. Ein Image, D1 = Profil `all-in-one` |
| ADR-012 Anbieter-Adapter | Adapter in `gateway.adapters.providers` hinter `ProviderPort`; anbieterneutrale Typen (`CanonicalRequest` in `ApprovedEgressPayload`) liegen im Kern, weil sie dort im Egress-Recheck entstehen (IR-11); Anbieterformate nur im Adapter; httpx nur dort (IR-08) |
| ADR-015 Regel-Engine | `Normalizer` und `RuleScanner` sind reine Kernkomponenten; Laufzeitgrenzen über Eingabelimits und Musterdisziplin im Kern, Zeitlimit und Auslagerung beim Aufrufer (R-06). Eine zusätzliche Regex-Bibliothek erweitert R-07 nur per ADR und Lizenzprüfung |
| ADR-009, ADR-013 | Validierung der Fundstellen und Platzhaltervergabe sind reine Funktionen im Kern, deterministisch testbar |
| ADR-011 Zähler | `CounterPort` im Gateway; Adapterwahl ändert den Kern nicht |

## Quellen

Abruf jeweils 14.12.2026, übernommen aus den genannten Konzeptdokumenten; in diesem Arbeitspaket nicht erneut abgerufen.

1. `docs/architecture/tech-stack-und-lizenzen.md`, Abschnitte 3, 4.1, 4.2, 4.4, 6, 7, 8.1 bis 8.4 (Versionen und Lizenzen über `https://pypi.org/pypi/<paket>/json`, uv-Auflösung `https://docs.astral.sh/uv/concepts/resolution/`, `https://docs.astral.sh/uv/concepts/projects/sync/`).
2. `docs/architecture/architekturvalidierung.md`, Abschnitt 12: import-linter (`https://import-linter.readthedocs.io/en/stable/contract_types/`), Pydantic `hide_input_in_errors` (`https://docs.pydantic.dev/latest/api/config/`), uv-Workspaces (`https://docs.astral.sh/uv/concepts/projects/workspaces/`), Ruff `banned-api` (`https://docs.astral.sh/ruff/settings/`).
3. Python-Lebenszyklus: `https://endoflife.date/api/python.json` (über Quelle 1 und 2).
4. UNVERIFIZIERT (Modellwissen): Poetry- und pip-tools-Eigenschaften, uv-Export nach `requirements.txt`, uv-Option zum Ausführen einzelner Workspace-Mitglieder, Pydantic-Schlüssel ausser `hide_input_in_errors`, aktueller Patchstand von Python 3.12 und Digest des passenden Basis-Images.

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ARCH-03 | Repo-Skeleton als uv-Workspace gemäss Zielstruktur; Importverträge IR-01 bis IR-12; Fitnesstests D-3 bis D-5; CODEOWNERS | dieses ADR, ADR-001 | jede Regel hat ein Negativbeispiel, das die CI fehlschlagen lässt |
| SUP-01 | `uv.lock` mit Hashes, `--locked`, `uv lock --check`, Cooldown, uv-Version per Checksumme | ARCH-03 | manipulierter Hash und veraltetes Lock brechen den Build |
| SPIKE-ARCH-01 | ergänzt um: import-linter gegen Standardbibliothek, uv-Hash-Verifikation, Export-Weg | – | Kurzbericht; unverifizierte Punkte aus Quelle 4 geklärt |
| ARCH-13 (Vorschlag) | D1-Startpfad: Multi-Stage-`Dockerfile`, `compose.yaml`, Startskript, statische Auslieferung von `apps/web/dist`, SQLite-Adapter | ARCH-03 | ein Befehl startet das Demo auf sauberem Rechner |
| ARCH-14 (Vorschlag) | CI-Job Python 3.14; Vorlage für das ADR zur Basisversion | ARCH-03 | Job grün; ADR-Entwurf liegt vor MVP-Gate vor |
| SUP-06 | Renovate-Regeln für `uv.lock`, uv-Version, Basis-Image-Digest | SUP-01 | erste Update-PRs gemäss Kadenz |

## Offene Punkte

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Python-Basisversion für den MVP (W-1) | (a) 3.14 nach Kompatibilitätsprüfung; (b) 3.12 beibehalten | (a), eigenes ADR mit neuer Nummer vor dem MVP-Gate; D1 bleibt 3.12 |
| 2 | Paketnamen auf Kollision prüfen (R-02) | (a) `gw-*` beibehalten; (b) längeres, eindeutiges Präfix | Prüfung vor dem ersten Lock; bei Kollision (b) |
| 3 | Hash-Verifikation von uv und Exportweg belegen | Spike oder Annahme | Spike (SPIKE-ARCH-01) vor Merge des Skeletons |
| 4 | Wirksamkeit von IR-02 mit import-linter | (a) import-linter; (b) nur AST-Test D-3 | D-3 ist ab sofort massgeblich, (a) ergänzend bei positivem Spike |
| 5 | Verbleib des Demo-Anbieters im MVP-Image (W-5) | (a) im Image, nur per Konfiguration aktivierbar; (b) nur im Demo-Build | (b), Entscheid mit ADR-012 |
