# Faktenblatt Testwerkzeuge: pytest, Hypothesis, Schemathesis und Testcontainers

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 API Contract, §08 CI/CD («integration (echte Postgres RLS, Fake Provider)»), §10 Testmatrix T01–T20; Charter H1 und §13 (Demo-Schnitt D1)

Rolle: Technologie-Rechercheur. Grundlage ist `docs/architecture/tech-stack-und-lizenzen.md` (im Folgenden «Basisdokument», Abschnitt 4.2). Dieses Faktenblatt bestätigt dessen Angaben, ergänzt fehlende Pakete und Fallstricke und weist Abweichungen als **Delta** aus.

## 1. Quellen und Methode

Alle Abrufe am 14.12.2026 (UTC), neutrale Anfragen ohne Projekt- oder Firmennamen. Nichts installiert, kein Drittcode ausgeführt. «R12» = Anzahl Releases vom 15.12.2025 bis 14.12.2026 laut PyPI (wie im Basisdokument).

| ID | Quelle | URL |
|---|---|---|
| Q1 | PyPI-JSON-API je Paket (Version, `license_expression`/`license`, Klassifikatoren, `requires_python`, `requires_dist`, Upload-Daten, Yank-Status, gemeldete Schwachstellen) | `https://pypi.org/pypi/<paket>/json` |
| Q2 | Hypothesis-Settings-Quelltext (Profil `ci`, `_CI_VARS`, Standard-Datenbank) | https://hypothesis.readthedocs.io/en/latest/_modules/hypothesis/_settings.html |
| Q3 | Hypothesis-API-Referenz (Datenbankklassen) | https://hypothesis.readthedocs.io/en/latest/reference/api.html |
| Q4 | Hypothesis Observability | https://hypothesis.readthedocs.io/en/latest/observability.html |
| Q5 | Hypothesis-Lizenzdatei | https://raw.githubusercontent.com/HypothesisWorks/hypothesis/master/LICENSE.txt |
| Q6 | Schemathesis CLI-Referenz | https://schemathesis.readthedocs.io/en/stable/reference/cli/ |
| Q7 | Schemathesis Konfigurationsreferenz | https://schemathesis.readthedocs.io/en/stable/reference/configuration/ |
| Q8 | Schemathesis Migrationsleitfaden v4 | https://schemathesis.readthedocs.io/en/stable/migration/ |
| Q9 | Schemathesis Python-API (`from_asgi`) | https://schemathesis.readthedocs.io/en/stable/reference/python/ |
| Q10 | Schemathesis-Lizenzdatei | https://raw.githubusercontent.com/schemathesis/schemathesis/master/LICENSE |
| Q11 | AnyIO, Testen mit pytest | https://anyio.readthedocs.io/en/stable/testing.html |
| Q12 | pytest-asyncio Konfiguration | https://pytest-asyncio.readthedocs.io/en/stable/reference/configuration.html |
| Q13 | FastAPI «Async Tests» | https://fastapi.tiangolo.com/advanced/async-tests/ |
| Q14 | pytest-Quelltext Pastebin-Plugin (Branch `main`) | https://raw.githubusercontent.com/pytest-dev/pytest/main/src/_pytest/pastebin.py |
| Q15 | Testcontainers-Python Doku | https://testcontainers-python.readthedocs.io/en/latest/ |
| Q16 | PostgreSQL, Row Security Policies | https://www.postgresql.org/docs/current/ddl-rowsecurity.html |
| Q17 | Offizielles Postgres-Image, `POSTGRES_USER` | https://hub.docker.com/_/postgres |
| Q18 | MPL 2.0 FAQ | https://www.mozilla.org/en-US/MPL/2.0/FAQ/ |

Supportfenster: In den geprüften Quellen nennt keines der Projekte ein formales Supportfenster (nicht gezielt gesucht); Aussagen zur Pflege stützen sich auf den Release-Takt (R12). Nicht erreichbar bzw. nicht geprüft: Lizenzdatei von testcontainers-python (beide Branch-Pfade 404; Lizenz nur aus Q1), GitHub-Release-Notes und Issue-Lage, formale Supportfenster der Projekte.

## 2. Gesamttabelle Testwerkzeuge

| Werkzeug | Zweck | Version | Lizenz (SPDX) | Letztes Release | R12 | Python laut Paket | Delta zum Basisdokument |
|---|---|---|---|---|---|---|---|
| pytest | Testlauf | 9.2.0 | MIT | 27.10.2026 | 4 | `>=3.10`, Klassifikatoren 3.10–3.15 | bestätigt |
| anyio (Plugin enthalten) | Async-Tests | 4.16.0 | MIT | 01.11.2026 | 8 | `>=3.10`, 3.10–3.15 | **Empfehlung statt pytest-asyncio** (Abschnitt 5) |
| pytest-asyncio | Async-Tests (Alternative) | 1.5.0 | Apache-2.0 | 12.11.2026 | 4 | `>=3.10`, 3.10–3.15 | neu: Vorabversion 2.0.0a1 vom 13.11.2026 |
| pytest-cov | Coverage-Anbindung | 7.1.0 | MIT | 21.03.2026 | 1 | `>=3.9`, 3.9–3.14 | bestätigt |
| coverage | Coverage-Messung (von pytest-cov gezogen) | 7.18.0 | Apache-2.0 (Feld `license`, kein `license_expression`) | 29.11.2026 | 24 | `>=3.11`, 3.11–3.16 | **neu** |
| pytest-xdist | Parallelisierung | 3.9.0 | MIT | 11.12.2026 | 1 | `>=3.10`, 3.10–3.15 | **neu** |
| execnet | Transport für pytest-xdist | 2.1.2 | MIT | 12.11.2025 | 0 | `>=3.8` | **neu** (transitiv) |
| hypothesis | Eigenschaftsbasierte Tests | 6.173.3 | MPL-2.0 | 14.12.2026 | 164 | `>=3.11`, 3.11–3.15 | bestätigt; Lizenzfolge Abschnitt 6 |
| schemathesis | Vertragstests gegen OpenAPI | 4.36.1 | MIT | 14.12.2026 | 109 | `>=3.11`, 3.11–3.15 | bestätigt; transitive Pakete ergänzt |
| hypothesis-graphql | transitiv über schemathesis | 0.13.7 | MIT | 21.11.2026 | 9 | `>=3.10` | **neu** (transitiv) |
| jsonschema-rs | transitiv über schemathesis | 0.66.1 | MIT (Feld `license`) | – | – | – | **neu** (transitiv) |
| Werkzeug | transitiv über schemathesis | 3.1.9 | BSD-3-Clause | – | – | – | **neu** (transitiv) |
| testcontainers (Extra `postgres`) | Echte PostgreSQL in Integrationstests | 4.15.0 | Apache-2.0 | 24.07.2026 | 4 (davon 3 Vorabversionen) | `>=3.10`, 3.10–3.14 | bestätigt; Auflagen Abschnitt 4.7 |
| docker | transitiv über testcontainers | 7.2.0 | Apache-2.0 | – | – | – | **neu** (transitiv) |
| respx | httpx-Mocking für Adaptertests | 0.23.1 | BSD-3-Clause (Feld `license`) | 08.04.2026 | 2 | `>=3.8`, bis 3.14 | bestätigt |
| pytest-timeout | Zeitlimit pro Test (optional) | 2.4.0 | MIT (Feld `license`) | 05.05.2025 | – | `>=3.7`, Klassifikatoren bis 3.13 | **neu, optional**; 2.5.0 (16.08.2026) zurückgezogen |

Quelle aller Zeilen: Q1. Für keine Version meldet PyPI offene Schwachstellen (Feld `vulnerabilities` leer). «–» = nicht erhoben.

**Kompatibilität:** Alle Pakete erlauben Python 3.12 (D1) und 3.14 (Empfehlung MVP laut Basisdokument). Höchste Untergrenze ist `>=3.11` (hypothesis, schemathesis, coverage). pytest-timeout führt 3.14 nicht als Klassifikator; das ist kein harter Ausschluss, aber vor Aufnahme zu prüfen.

**Lizenzdatei geprüft:** hypothesis (Q5: «released under the Mozilla Public License v 2.0», mit Hinweis auf Fremdcode unter Originallizenz) und schemathesis (Q10: «MIT License»). Übrige Lizenzangaben nur aus der Registry (Q1).

## 3. Zuordnung zur Testmatrix

| Test | Werkzeuge | Bemerkung |
|---|---|---|
| T01, T02 | pytest, hypothesis | Hypothesis-Strategien für Unicode, Zero-width, Trennzeichen, Überlappungen; Eigenschaft «Offsets nach Normalisierung zeigen auf denselben Originaltext oder Block» |
| T03, T10, T16 | pytest, anyio-Plugin, respx, Fake Provider | Ausfall/Timeout simulieren; Assertion «kein Provideraufruf» über respx-Routen und deren Aufrufzähler |
| T04, T13, T17 | pytest, hypothesis | Generierte Modell- und Providerantworten (ungültiges JSON, erfundene Spans) |
| T05, T09 | pytest, testcontainers + PostgreSQL | RLS nur gegen echte Datenbank aussagekräftig (Abschnitt 4.7); D1 nutzt SQLite → erst ab MVP |
| T06, T07, T11 | schemathesis, pytest | Vertragstests: unbekannte Felder, Grenzen aus §06, Fehlercodes |
| T08, T19 | pytest, schemathesis | Canary-Prüfung über alle Ausgaben inkl. Testberichte (Abschnitt 7) |
| T12, T14, T15, T18, T20 | pytest | keine speziellen Werkzeuge; T15 in Umgebung ohne Netz |

## 4. Faktenblätter

### 4.1 pytest

| Merkmal | Befund |
|---|---|
| Version, Lizenz | 9.2.0, MIT (Q1) |
| Reife, Pflege | Klassifikator «6 - Mature»; 4 Releases in 12 Monaten; Supportfenster nicht geprüft (UNVERIFIZIERT (Modellwissen): kein formales LTS) |
| Fallstricke | (1) Eingebautes Pastebin-Plugin sendet mit `--pastebin=failed|all` Testausgaben an `https://bpa.st` (Q14). Opt-in, aber ein einziger CLI-Parameter genügt. (2) `.pytest_cache` speichert Test-IDs, keine Payloads. (3) Assertion-Rewriting zeigt bei Fehlschlag vollständige Werte im Log → nur synthetische Daten (Charter §11). |
| Empfehlung | **Übernehmen mit Auflage:** `addopts = "-p no:pastebin"` in `pyproject.toml` |

### 4.2 anyio-Plugin und pytest-asyncio

| Merkmal | anyio 4.16.0 | pytest-asyncio 1.5.0 |
|---|---|---|
| Lizenz | MIT | Apache-2.0 |
| Zusatzpaket nötig | nein: anyio ist bereits Pflichtabhängigkeit von Starlette 1.10.0 (`anyio<5,>=4.0.0`) und schemathesis (`anyio<5,>=4.5`) (Q1) | ja, plus `pytest>=8.4` |
| Aktivierung | Marker `pytest.mark.anyio`, Fixture `anyio_backend` oder `anyio_mode = "auto"` (Q11) | Standardmodus `strict` (Q12) |
| Async-Fixtures | Kontextvariablen bleiben erhalten; höhere Scopes brauchen eigenes `anyio_backend` mit passendem Scope (Q11) | Setup und Teardown jeder Async-Fixture laufen in je eigener Task; Kontextvariablen und Task-Gruppen funktionieren darin nicht korrekt (Q11) |
| Konflikt | anyio-`auto` und pytest-asyncio-`auto` zusammen funktionieren nicht (Q11) | dito |
| Pflege | 8 Releases in 12 Monaten | 4 Releases; Vorabversion 2.0.0a1 kündigt Hauptversion an |
| Empfehlung | **Übernehmen** (Abschnitt 5) | **Ersetzen** durch anyio-Plugin |

### 4.3 pytest-cov und coverage

| Merkmal | Befund |
|---|---|
| Version, Lizenz | pytest-cov 7.1.0 (MIT), verlangt `coverage[toml]>=7.10.6`; coverage 7.18.0 (Apache-2.0) (Q1) |
| Reife, Pflege | coverage: 24 Releases in 12 Monaten; pytest-cov: 1 Release (21.03.2026), funktional stabil |
| Fallstricke | (1) Coverage-Daten (`.coverage`, HTML) enthalten Quelltextzeilen, keine Laufzeitdaten. (2) Kein Upload an Coverage-Dienste in CI ohne Entscheid; ein externer Coverage-Dienst ist Datenabfluss von Quelltext-Metadaten, nicht von Prompts. |
| Empfehlung | **Übernehmen**; coverage als direkte Dev-Abhängigkeit pinnen (Delta) |

### 4.4 pytest-xdist

| Merkmal | Befund |
|---|---|
| Version, Lizenz | 3.9.0 (MIT), zieht execnet 2.1.2 (MIT) (Q1) |
| Reife, Pflege | Release am 11.12.2026 nach 17 Monaten Pause (3.8.0 vom 01.07.2025) |
| Fallstricke | (1) Tests mit gemeinsamer Datenbank brauchen eine Datenbank oder ein Schema pro Worker (`worker_id`). (2) Sitzungs-Fixtures laufen pro Worker; ein PostgreSQL-Container pro Worker kostet RAM. (3) Neue Version drei Tage alt: Cooldown-Regel des Basisdokuments beachten. |
| Empfehlung | **Mit Auflage:** nur für Unit- und Property-Tests; Integrationstests zunächst seriell |

### 4.5 Hypothesis

| Merkmal | Befund |
|---|---|
| Version, Lizenz | 6.173.3, MPL-2.0 (Q1, Q5); einzige Abhängigkeit `sortedcontainers` (Apache-2.0) |
| Reife, Pflege | «5 - Production/Stable»; 164 Releases in 12 Monaten (kontinuierliche Auslieferung, mehrere Releases pro Tag möglich) |
| Standard-Datenbank | `DirectoryBasedExampleDatabase` unter `.hypothesis/examples` im Arbeitsverzeichnis; bei unbrauchbarem Pfad Fallback auf In-Memory (Q2, Q3) |
| Netzwerk-Datenbanken | `GitHubArtifactDatabase` (braucht `GITHUB_TOKEN`) und `RedisExampleDatabase`; beide nur bei expliziter Konfiguration (Q3) |
| CI-Verhalten | Ist eine der Variablen aus `_CI_VARS` gesetzt (z. B. `CI`, `GITHUB_ACTIONS=true`), lädt Hypothesis automatisch das Profil `ci`: `derandomize=True`, `deadline=None`, `database=None`, `print_blob=True` (Q2) |
| Observability | Opt-in über `HYPOTHESIS_EXPERIMENTAL_OBSERVABILITY`; schreibt JSON Lines nach `.hypothesis/observed/`, lokal (Q4) |
| Fallstricke | (1) `.hypothesis/examples` speichert fehlschlagende Eingaben dauerhaft auf dem Entwicklerrechner. (2) `print_blob=True` gibt im CI-Log einen Reproduktions-Blob der Eingabe aus. (3) `derandomize=True` in CI erkundet bei jedem Lauf dieselben Beispiele; neue Fehler findet nur ein zusätzlicher Lauf mit zufälligem Seed. (4) Hohe Release-Frequenz kollidiert mit Hash-Pinning: Updates bündeln (wie Basisdokument). |
| Empfehlung | **Mit Auflage** (Regeln in Abschnitt 7) |

### 4.6 Schemathesis

| Merkmal | Befund |
|---|---|
| Version, Lizenz | 4.36.1, MIT (Q1, Q10) |
| Reife, Pflege | «5 - Production/Stable»; 109 Releases in 12 Monaten |
| Abhängigkeiten | u. a. hypothesis (MPL-2.0), hypothesis-graphql (MIT), jsonschema-rs (MIT), werkzeug (BSD-3-Clause), requests, pyrate-limiter (MIT), harfile (MIT), pytest `<10,>=8.4` (Q1). `hypothesis-jsonschema` (MPL-2.0) ist **keine** Abhängigkeit mehr. |
| Externe Dienste | Seit v4 entfernt: `schemathesis auth`, `schemathesis upload`, `--schemathesis-io-{token,url,telemetry}`, weil der Dienst eingestellt wurde (Q8). Die CLI-Referenz nennt keine Upload- oder Telemetrie-Option (Q6). |
| Berichte | Standardmässig aus; Formate `junit`, `vcr`, `har`, `ndjson`, `json`, `wfc`, `pytest`, `gitlab`, `allure`, `html`; lokal unter `schemathesis-report` (Q6, Q7) |
| Maskierung | `output.sanitization.enabled` standardmässig `true`; maskiert Header, Query, Body-Felder nach Schlüsseln (Marker u. a. `token`, `key`, `secret`, `auth`); **Antwortkörper werden unverändert in alle Berichte geschrieben** (Q7) |
| Datenbank | `generation.database` Standard `.hypothesis/examples`, abschaltbar mit `none` (Q6, Q7) |
| Ohne Netz | `schemathesis.openapi.from_asgi(path, app)` lädt Schema und testet im Prozess (Q9) |
| Fallstricke | (1) Antwortkörper in Berichten: zeigt das Gateway bei einem Fehler Rohtext, landet er im Bericht (T08). (2) `auth.auto-signup` Standard `true` (Q7): nur relevant, falls die OpenAPI-Beschreibung Registrierungsoperationen enthält. (3) Gegen eine laufende Instanz testen heisst: diese Instanz muss den Fake Provider verwenden, sonst gehen generierte Anfragen an einen echten Anbieter. |
| Empfehlung | **Mit Auflage** (Abschnitt 7) |

### 4.7 Testcontainers für PostgreSQL

| Merkmal | Befund |
|---|---|
| Version, Lizenz | 4.15.0, Apache-2.0 (Q1; Lizenzdatei nicht abrufbar) |
| Reife, Pflege | 4 Releases in 12 Monaten, davon 3 Vorabversionen; letzte stabile 24.07.2026; kein Development-Status-Klassifikator |
| Treiber | Extra `postgres` bringt **keinen** Treiber mehr mit; `get_connection_url()` liefert standardmässig eine URL für `psycopg2`, mit `driver=None` ohne Treiberangabe (Q15). Laut Basisdokument ist asyncpg der Laufzeittreiber; psycopg ist LGPL-3.0-only (Q1) → URL selbst für asyncpg bilden. |
| Ryuk | Hilfscontainer zum Aufräumen, Image `testcontainers/ryuk`, braucht Docker-Socket; abschaltbar mit `TESTCONTAINERS_RYUK_DISABLED` (Q15) |
| RLS-Falle | Superuser und Rollen mit `BYPASSRLS` umgehen RLS immer, Tabelleneigentümer ebenfalls, ausser bei `FORCE ROW LEVEL SECURITY` (Q16). Das offizielle Image legt `POSTGRES_USER` als Superuser an (Q17). Ein RLS-Test mit dem Standardnutzer besteht daher immer, auch bei fehlender Policy. |
| Fallstricke weiter | Images (Postgres, Ryuk) werden aus öffentlicher Registry gezogen → per Digest pinnen; Docker-Socket in CI ist ein privilegierter Zugriff (betrifft CI-Runner, nicht die Laufzeit-Baseline aus §08) |
| Empfehlung | **Mit Auflage**; Alternative: PostgreSQL als Dienstcontainer der CI ohne Docker-Socket im Testprozess (wie Basisdokument) |

### 4.8 respx und pytest-timeout

| Werkzeug | Befund | Empfehlung |
|---|---|---|
| respx 0.23.1 | Nach 15 Monaten ohne Release zwei Releases im April 2026; `httpx>=0.25.0`. Basisdokument meldet httpx-Pflegelage als Risiko; respx hängt daran. | **Übernehmen**, Abhängigkeit an Entscheid D-STK-16 (httpx) koppeln |
| pytest-timeout 2.4.0 | 2.5.0 am 16.08.2026 mit Begründung «accidental breaking change (probably)» zurückgezogen (Q1). Klassifikatoren nur bis 3.13. | **Optional**; für T03/T10 genügen Timeouts im Code unter Test. Nicht aufnehmen, bis ein Bedarf belegt ist. |

## 5. Empfehlung: anyio-Plugin statt pytest-asyncio

Delta zum Basisdokument (dort pytest-asyncio gewählt, anyio als Alternative). Kein Widerspruch zur Spezifikation; Master v0.2 nennt kein Async-Testplugin.

| Nr. | Begründung | Quelle |
|---|---|---|
| 1 | Kein zusätzliches Paket: anyio ist über Starlette und schemathesis ohnehin im Lockfile; das pytest-Plugin wird mit anyio ausgeliefert. Eine Abhängigkeit weniger in der Lieferkette. | Q1, Q11 |
| 2 | FastAPI dokumentiert Async-Tests mit `@pytest.mark.anyio` und `httpx.AsyncClient` mit `ASGITransport`. | Q13 |
| 3 | Kontextvariablen in Fixtures: pytest-asyncio führt Setup und Teardown in eigenen Tasks aus. Wenn Tenant- oder Request-Kontext über `contextvars` läuft, prüfen T05 und T18 sonst einen anderen Zustand als den produktiven. | Q11 |
| 4 | pytest-asyncio steht vor einer Hauptversion (2.0.0a1); Umstellungsaufwand ist absehbar. | Q1 |

Regeln bei Übernahme:

1. pytest-asyncio **nicht** zusätzlich installieren (Modus-Konflikt, Q11).
2. In `conftest.py` eine sitzungsweite Fixture `anyio_backend` mit Rückgabe `"asyncio"` definieren; Trio wird nicht getestet (UNVERIFIZIERT (Modellwissen): ohne diese Fixture laufen Tests auf allen installierten Backends; ohne installiertes Trio betrifft das nur asyncio).
3. Async-Tests explizit mit `pytest.mark.anyio` markieren, kein `anyio_mode = "auto"`.

Falls das Team pytest-asyncio behält: Modus `strict`, `asyncio_default_fixture_loop_scope` explizit setzen (sonst Fixture-Scope, künftig `function`, Q12), Version unter 2.0 pinnen.

## 6. MPL-2.0 bei reiner Testnutzung (Sachstand, keine Rechtsberatung)

| Nr. | Sachstand | Quelle |
|---|---|---|
| 1 | «The MPL only creates obligations for you if you want to distribute the software outside your organization.» | Q18, FAQ Q5 |
| 2 | «Distribute» meint die Übergabe einer Kopie an eine andere Person oder Organisation. | Q18, FAQ Q17 |
| 3 | Neue Dateien ohne MPL-Code sind keine «Modifications» und müssen nicht unter MPL stehen. | Q18, FAQ Q11 |
| 4 | Bei Weitergabe unveränderter Binärfassungen ist anzugeben, wo der MPL-Quelltext erhältlich ist. | Q18, FAQ Q8 |

Folgerung für Hypothesis (Entwurf):

1. Hypothesis läuft nur in Entwicklung und CI. Es ist nicht im Laufzeit-Image und nicht im ausgelieferten Paket. Damit findet keine Weitergabe statt; Pflichten entstehen nach FAQ Q5 nicht.
2. Unsere Testdateien importieren Hypothesis, enthalten aber keinen MPL-Code; sie sind nach FAQ Q11 keine Modifications.
3. Pflichten könnten entstehen, wenn (a) Hypothesis-Dateien kopiert oder gepatcht ins Repository gelangen (das Repository ist öffentlich, also Weitergabe), oder (b) für Variante B (On-Prem) ein Paket mit Dev-Abhängigkeiten oder ein CI-Image an Kunden geht.
4. Ein Eintrag im Lockfile ist keine Kopie des Codes (Annahme).
5. Regel: Hypothesis nicht vendoren, nicht patchen, nur als Dev-Gruppe; SBOM-Prüfung bestätigt, dass Laufzeit-Images kein MPL-Paket enthalten.

**rechtliche Prüfung erforderlich** (insbesondere Punkt 3b und die Frage, ob ein öffentliches Lockfile oder CI-Image als Weitergabe gilt).

## 7. Fallstrick Datenabfluss: Standardverhalten geprüft

| Werkzeug | Funktion | Standard | Sendet extern? | Regel |
|---|---|---|---|---|
| Hypothesis | Beispieldatenbank | lokal `.hypothesis/examples`; in CI `database=None` durch Profil `ci` (Q2) | nein | R1, R2 |
| Hypothesis | `GitHubArtifactDatabase`, `RedisExampleDatabase` | aus (Q3) | ja, wenn konfiguriert | R3 |
| Hypothesis | Observability | aus (Q4) | nein (lokale Dateien) | R2 |
| Hypothesis | `print_blob` | in CI an (Q2) | nein, aber CI-Log | R4 |
| Schemathesis | Upload, Telemetrie | entfernt seit v4 (Q8) | nein | R5 |
| Schemathesis | Berichte | aus; lokal (Q6, Q7) | nein, aber Antwortkörper unmaskiert | R6 |
| Schemathesis | Ziel der Anfragen | konfigurierte Basis-URL bzw. ASGI-App | nur an das Testziel | R7 |
| pytest | `--pastebin` | aus (Q14) | ja, an bpa.st, wenn gesetzt | R8 |
| Testcontainers | Image-Pull | bei Bedarf (Q15) | nur Registry-Abruf, keine Testdaten | R9 |

Regeln:

- **R1** `.hypothesis/`, `schemathesis-report/` und `.coverage*` in `.gitignore`; nicht als CI-Cache oder Artefakt mit langer Aufbewahrung speichern.
- **R2** Lokale Datenbank und Observability-Dateien enthalten nur generierte bzw. synthetische Eingaben (Charter §11). Hypothesis-Strategien beziehen Saatwerte nur aus `tests/fixtures`.
- **R3** Keine Netzwerk-Beispieldatenbank. Ein Test prüft, dass `settings().database` lokal oder `None` ist.
- **R4** CI-Logs gelten als Testartefakt; Aufbewahrung kurz, nur synthetische Daten.
- **R5** Schemathesis auf `>=4.0` pinnen (erfüllt mit 4.36.1).
- **R6** Berichte nur bei Fehlschlag erzeugen; Canary-Prüfung (T08) läuft auch über `schemathesis-report/`.
- **R7** Vertragstests standardmässig im Prozess mit `from_asgi` gegen die App mit Fake Provider; gegen laufende Instanzen nur in CI-Umgebungen ohne Provider-Schlüssel.
- **R8** `-p no:pastebin` in `addopts`.
- **R9** Postgres- und Ryuk-Image per `@sha256:`-Digest; Registry-Spiegel, falls CI ohne Docker-Hub-Zugriff laufen muss.

## 8. Auflagen für RLS-Integrationstests (Master §08)

1. Migrationen laufen als Eigentümerrolle; Tests verbinden sich als eigene Anwendungsrolle ohne `SUPERUSER` und ohne `BYPASSRLS`.
2. Alle mandantenbezogenen Tabellen mit `FORCE ROW LEVEL SECURITY`, damit auch der Eigentümer geprüft wird (Q16).
3. Pflicht-Negativtest: Abfrage von Tenant B mit Kontext Tenant A liefert null Zeilen; zusätzlich ein Test, der die fehlende Policy erkennt (Policy entfernen → Test muss scheitern).
4. Datenbankversion im Test = Zielversion (Basisdokument: PostgreSQL 18).
5. Gilt ab MVP. D1 verwendet SQLite ohne RLS (Charter §13); Testcontainers ist für D1 nicht nötig.

## 9. Delta-Übersicht und Änderungsvorschläge

| Nr. | Delta zum Basisdokument | Art |
|---|---|---|
| D1 | anyio-Plugin statt pytest-asyncio | Änderungsvorschlag (Basisdokument 4.2) |
| D2 | coverage, pytest-xdist, execnet als Einträge ergänzt | Ergänzung |
| D3 | Transitive Pakete von schemathesis benannt; `hypothesis-jsonschema` entfällt | Ergänzung |
| D4 | testcontainers: kein Treiber im Extra, Superuser-Falle bei RLS, Ryuk-Image | Ergänzung |
| D5 | pytest-asyncio 2.0.0a1 und pytest-timeout 2.5.0 (zurückgezogen) | Ergänzung Pflegelage |
| D6 | Datenabfluss-Regeln R1–R9 als Review-Checkliste für die Testkonfiguration | Ergänzung |

Keine Abweichung von Master v0.2.

## 10. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung | Entscheid |
|---|---|---|---|---|
| OP-1 | Async-Testplugin | anyio-Plugin · pytest-asyncio | anyio-Plugin | Tech Lead |
| OP-2 | PostgreSQL in Integrationstests | Testcontainers · CI-Dienstcontainer · beides | CI-Dienstcontainer in CI, Testcontainers lokal optional | DevOps/Platform Engineer |
| OP-3 | MPL-2.0 bei On-Prem-Lieferung mit Dev-Abhängigkeiten | rechtliche Prüfung · Dev-Abhängigkeiten nie ausliefern | beides; rechtliche Prüfung erforderlich | Owner LeLu KLG |
| OP-4 | Zufälliger Hypothesis-Lauf zusätzlich zum deterministischen CI-Profil | nächtlicher Lauf · keiner | nächtlicher Lauf mit protokolliertem Seed | QA/Test Engineer |
| OP-5 | Lizenzdatei testcontainers-python nicht abrufbar | erneut prüfen · Registry-Angabe akzeptieren | vor Aufnahme ins Lockfile erneut prüfen | Supply-Chain/Lizenz-Analyst |
