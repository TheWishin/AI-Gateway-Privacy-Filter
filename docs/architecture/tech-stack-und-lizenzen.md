# Tech-Stack, Lizenzen und Supply Chain

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Supply-Chain- und Lizenz-Analyst · Bezug: Master-Spezifikation v0.2

> Technischer Entwurf, **keine Rechtsberatung**. Lizenz- und Regulierungsaussagen sind vor dem Pilot juristisch zu prüfen. Alle Versions-, Lizenz- und Sicherheitsangaben sind eine Momentaufnahme vom 14.12.2026 und veralten schnell.

## 1. Zweck, Abgrenzung und Methodik

Dieses Dokument liefert die in Master v0.2 §12 «Erster Sprint» geforderte «Liste aller Libraries/Modelle inkl. Lizenz, Version, Securitystatus und Update-Strategie» für den Stack-Vorschlag aus Master v0.2 §02 und die Arbeitshypothesen H1–H8 der Team Charter. Es bewertet die Lieferkettenrisiken gemäss Master v0.2 §04 (Risiko «Supply Chain») und §08 (CI/CD, Release Gate).

**Abgrenzung:** Architekturentscheide (Framework-Wahl Frontend, Inferenz-Runtime, Modellwahl, IdP) treffen die Tracks Architektur, Local AI und UX. Hier stehen Version, Lizenz, Wartung und Lieferkette im Vordergrund; Empfehlungen sind aus dieser Sicht formuliert.

**Methodik (alle Abrufe am 14.12.2026):**

| Angabe | Quelle |
|---|---|
| Python-Pakete: Version, Lizenz, Upload-Datum, `requires_python`, Abhängigkeiten, bekannte Schwachstellen der aktuellen Version | PyPI-JSON-API `https://pypi.org/pypi/<paket>/json` |
| npm-Pakete: Version, Lizenz, `engines`, `peerDependencies`, Publikationsdaten | `https://registry.npmjs.org/<paket>` bzw. `/<paket>/latest` |
| Schwachstellenhistorie | OSV-API `https://api.osv.dev/v1/query` (Ökosysteme PyPI, npm, Go, GitHub Actions) |
| Werkzeuge ohne Paket-Registry (Go-/Rust-Binaries, Server) | Homebrew-Formula-API `https://formulae.brew.sh/api/formula/<name>.json`, Go-Modul-Proxy `https://proxy.golang.org/<modul>/@latest` |
| Lebenszyklen | `https://endoflife.date/api/<produkt>.json`, `https://peps.python.org/api/release-cycle.json`, `https://raw.githubusercontent.com/nodejs/Release/main/schedule.json` |
| Lizenztexte | `LICENSE`/`COPYING` der Upstream-Repositories über `raw.githubusercontent.com` |
| Modelle | Hugging-Face-API `https://huggingface.co/api/models/<id>`, spaCy-Modell-Metadaten, Ollama-Bibliothek und Registry-Manifest |
| Container-Images | Docker-Hub-API `https://hub.docker.com/v2/repositories/<repo>/tags/<tag>` |
| OpenSSF Scorecard | `https://api.deps.dev/v3/projects/<repo>` (Scorecard-Stand 24.08.2026) |

**Legende der Tabellen:**

- **R12** = Anzahl stabiler Releases vom 15.12.2025 bis 14.12.2026 (ohne Vorabversionen); dahinter Datum des letzten Releases.
- **SC** = OpenSSF-Scorecard-Gesamtwert (0–10) laut deps.dev; «–» = kein Wert verfügbar.
- **OSV n (2026: m)** = eindeutige OSV-Einträge über die gesamte Projektgeschichte, davon m im Jahr 2026 publiziert. **«aktuell: 0»** = für die genannte Version meldet die Registry/OSV keinen offenen Eintrag.
- **Lizenzklasse:** **A** permissiv (MIT, BSD, Apache-2.0, ISC, PostgreSQL, PSF, AFL) · **B** schwaches Copyleft, nutzbar mit Auflagen (MPL-2.0, LGPL) · **C** nur als Werkzeug zulässig, nicht im Auslieferungsumfang (GPL/AGPL-Tools) · **X** im Produkt nicht verwenden (Details Abschnitt 6).
- **UNVERIFIZIERT (Modellwissen)** = nicht gegen eine Quelle geprüft; vor Verwendung nachprüfen.

**Nicht geprüft werden konnte:** GitHub-API und `github.com` waren über den Proxy nicht erreichbar (Release-Notes, Issue-Lage, Maintainer-Zahl). Transitive Abhängigkeiten sind erst mit einem echten Lockfile vollständig bestimmbar; diese Liste deckt direkte Abhängigkeiten und wesentliche transitive Pakete ab. Es wurde kein Code installiert oder ausgeführt.

## 2. Kernaussagen

1. **Der vorgeschlagene Kern-Stack ist lizenzseitig unkritisch** (MIT, BSD, Apache-2.0, PostgreSQL License). Auflagen entstehen an fünf Stellen: `psycopg` (LGPL-3.0), `python-stdnum` (LGPL-2.1+), Redis ab 8.0 (RSALv2/SSPLv1/AGPLv3), Terraform ab 1.6.0 (BSL 1.1; Master v0.2 §08 nennt «Terraform/OpenTofu») und einzelne Modell-/Datenlizenzen (spaCy FR: LGPL-LR, spaCy IT: CC BY-NC-SA 3.0).
2. **2026 gab es reale Lieferkettenangriffe auf Komponenten aus genau diesem Umfeld:** Trivy samt GitHub Actions (19.–23.03.2026, GHSA-69fq-xp46-6x23), LiteLLM auf PyPI (Versionen 1.82.7, 1.82.8 und 1.107.0 mit Schadcode, MAL-2026-2144) und `@tanstack/react-router` auf npm (1.169.5, 1.169.8, MAL-2026-3465). Hash-Pinning, Cooldown und Digest-Referenzen sind deshalb Pflicht, nicht Kür.
3. **LiteLLM wird für den MVP nicht empfohlen** (bestätigt H7): 45 OSV-Einträge (31 davon 2026), drei kompromittierte Releases, 246 Releases in 12 Monaten und ein Funktionsumfang (Callbacks, Fallbacks, Pass-through), der den Leitplanken widerspricht (Abschnitt 9).
4. **Versionsempfehlung:** Python **3.14** (EOL 10/2030), Node.js **26 LTS** (EOL 30.04.2029), PostgreSQL **18** (EOL 14.11.2030; Charter-Hypothese «16/17» sollte angehoben werden), Valkey **9.x** statt Redis.
5. **Mehrere Kompatibilitätsbefunde verlangen Entscheidungen vor dem Repo-Skeleton** (Abschnitt 5): TypeScript 7 wird vom Lint-Werkzeug noch nicht unterstützt, `eslint-plugin-jsx-a11y` unterstützt ESLint 10 nicht, `orjson` 3.13.0 hat vier offene Einträge ohne Fix, `gliner` blockiert aktuelle `transformers`-Versionen.
6. **Lokale KI ist die grösste Lieferketten-Angriffsfläche:** vLLM zählt 113 OSV-Einträge (81 davon 2026), Ollama hat keine eingebaute Authentisierung und standardmässig aktive Cloud-Funktionen, bewegliche Modell-Tags zeigen auf wechselnde Artefakte. Der Inferenzdienst gehört strikt isoliert und per Digest gepinnt (Master v0.2 §03, §08).
7. **Demo-Schnitt D1 (Charter §13) legt Python 3.12 und SQLite fest.** Das ist für ein Demo ohne Produktivbetrieb vertretbar (Python 3.12 erhält Sicherheitsupdates bis 10/2028; alle gelisteten Kernpakete verlangen höchstens Python ≥ 3.11). Die Empfehlung Python 3.14 gilt für den MVP; der Wechsel ist ein eigener, getesteter Change (CON-STK-01, Abschnitt 3.1).
8. **Der HTTP-Client ist im Umbruch:** Neben `httpx` (ein Release in zwei Jahren) gibt es seit 05/2026 den Fork `httpx2` (BSD-3-Clause, Pflege durch das Pydantic-Team laut Projektbeschreibung), den die offiziellen SDKs von OpenAI, Anthropic und Google bereits verwenden. Die Client-Wahl ist vor dem ersten Adapter zu entscheiden (D-STK-16).

## 3. Laufzeit-Plattformen und Supportzeiträume

| Plattform | Empfehlung | Aktuelle Version | Lizenz | Support laut Quelle | Begründung |
|---|---|---|---|---|---|
| Python | **3.14** (`requires-python = ">=3.14,<3.15"`) | 3.14.11 (08.12.2026) | PSF (SPDX `Python-2.0`), A | Bugfix-Phase bis ca. 10/2027, Security bis 10/2030 | 3.12 und 3.13 sind bereits im Security-only-Modus (EOL 10/2028 bzw. 10/2029). 3.15 (seit 09.10.2026, aktuell 3.15.3) scheidet vorerst aus: Presidio und vLLM verlangen `<3.15`. Wheels für `cp314` sind für asyncpg, pydantic-core, cryptography, uvloop, httptools, spaCy, onnxruntime und torch vorhanden. |
| Node.js | **26 LTS** («Lithium») | 26.15.0 (09.12.2026) | MIT, A | Active LTS seit 28.10.2026, Maintenance ab 20.10.2027, EOL 30.04.2029 | Node 24 ist seit 20.10.2026 im Maintenance-Modus (EOL 30.04.2028), Node 22 endet am 30.04.2027. Alle geprüften Frontend-Werkzeuge erlauben Node 26 (`engines`). Bei Vite-SPA wird Node nur zur Build-Zeit benötigt. |
| PostgreSQL | **18** (Minimum 17) | 18.7 (09.11.2026) | PostgreSQL License, A | 18: EOL 14.11.2030 · 17: 08.11.2029 · 16: 09.11.2028 | 19.0 ist erst am 19.11.2026 erschienen und für einen Pilot zu frisch. 16 hätte beim Pilotstart nur noch rund zwei Jahre Support. Verfügbarkeit von 18 beim gewählten CH-Hoster ist zu prüfen (ADR-004). |
| Valkey | **9.x** | 9.2.2 (08.12.2026); 9.1.5 als konservative Wahl | BSD-3-Clause, A | 9.2: EOL 19.11.2031 · 9.1: 19.05.2031 · 8.1: 31.03.2030 | Ersetzt Redis lizenzbedingt (Abschnitt 6). 9.2 ist seit 19.11.2026 verfügbar; Start mit 9.1.x, Wechsel auf 9.2 nach einigen Patch-Releases. |

Quellen: endoflife.date (python, nodejs, postgresql, valkey), peps.python.org Release-Cycle, nodejs/Release `schedule.json`.

**Regel CON-STK-01:** Pro Release genau eine Python- und eine Node-Version (kein Versions-Matrix-Betrieb in Produktion). Ein Wechsel der Laufzeitversion ist ein eigener, getesteter Change. Spätestens sechs Monate vor EOL einer Laufzeit muss der Nachfolger in CI grün sein.

### 3.1 Abweichungen im Demo-Schnitt D1 (Charter §13)

Der Demo-Schnitt D1 legt einen kleineren Stack fest. Er ist kein Produktivsystem; die Tabellen in Abschnitt 4 gelten für den MVP. Abweichung gegenüber der Empfehlung oben, nicht stillschweigend aufgelöst:

| Bereich | D1 (verbindlich laut Charter §13) | Geprüfte Angabe | Bewertung aus Lieferkettensicht |
|---|---|---|---|
| Python | 3.12 | 3.12.16 (25.10.2026), Security-only, EOL 10/2028; Image `python:3.12.16-slim-trixie` (Digest-Präfix `5b5fe805d367`, 28.11.2026) | Für das Demo vertretbar. Alle Pakete aus 4.1/4.2 erlauben 3.12 (höchste Untergrenze `>=3.11`). Wechsel auf 3.14 vor dem MVP als eigener Change (CON-STK-01, D-STK-01). |
| Datenbank | SQLite | Bibliothek in der Python-Standardbibliothek (`sqlite3`); SQLite selbst ist Public Domain | Kein Zusatzdienst. Für async SQLAlchemy das Extra `sqlalchemy[aiosqlite]`: `aiosqlite` 0.22.1 (MIT, letztes Release 23.12.2025) und `greenlet` 3.5.6 (MIT AND PSF-2.0). Keine RLS: Mandantentrennung ist im D1 ohnehin nicht im Umfang. |
| Zähler/Rate-Limits | im Prozess | – | Kein Valkey/Redis im D1. |
| Anmeldung | lokaler Demo-Administrator, Session-Cookie, CSRF | `argon2-cffi` 25.1.0 (MIT) für den Passwort-Hash oder `hashlib.scrypt` aus der Standardbibliothek; API-Schlüssel mit `secrets`/`hmac` aus der Standardbibliothek | Login als JSON-Request aus der SPA, nicht als HTML-Formular: Formular-Parsing in FastAPI braucht `python-multipart`, das bewusst nicht aufgenommen wird (4.1). |
| Anbieter | schmale Adapter für OpenAI, Anthropic, Gemini, Demo-Anbieter ohne Netzwerk | siehe Zeile «Anbieter-SDKs» in 4.1 | Adapter direkt auf dem gewählten HTTP-Client (D-STK-16), keine Anbieter-SDKs im Gateway-Prozess. |
| Frontend | gebaute Weboberfläche, vom Gateway ausgeliefert (Annahme: Vite-SPA gemäss H5) | wie 4.3 | Node nur zur Build-Zeit. |

## 4. Komponentenliste

Spalten: Zweck · geprüfte aktuelle stabile Version · Lizenz (Klasse) · Wartungsstatus · Sicherheitshinweise · Pinning/Update · Alternative.

### 4.1 Backend — Laufzeitabhängigkeiten

| Komponente | Zweck | Version | Lizenz | Wartung | Sicherheit | Pinning / Update | Alternative |
|---|---|---|---|---|---|---|---|
| FastAPI | HTTP-API, OpenAPI | 0.168.1 | MIT (A) | R12 116, 14.12.2026; weiterhin 0.x, Classifier «Beta»; SC – | OSV 2 (keine 2026), aktuell: 0. Hängt direkt von `starlette>=1.6.0`, `pydantic>=2.9.0` und neu `opentelemetry-api>=1.44.0` ab | Exakt im Lockfile; wegen hoher Frequenz wöchentlich gebündelt. Ohne Extra `[standard]` installieren | Starlette direkt (weniger Abhängigkeiten, mehr Eigencode) |
| Starlette | ASGI-Toolkit unter FastAPI | 1.10.0 | BSD-3-Clause (A) | R12 19, 24.10.2026 | OSV 10 (2026: 5, u. a. Host-Header- und Formular-Limit-Themen; behoben bis 1.3.1), aktuell: 0 | Transitiv über FastAPI; Security-Fixes sofort | – |
| Uvicorn | ASGI-Server | 0.57.0 | BSD-3-Clause (A) | R12 25, 14.12.2026; 0.x | OSV 2 (keine 2026), aktuell: 0 | Exakt; `uvloop` 0.24.0 und `httptools` 0.9.0 (beide MIT) nur bei gemessenem Bedarf | Granian 2.8.10 (BSD-3-Clause) |
| Pydantic / pydantic-core | Strikte Schemas (`extra="forbid"`) | 2.14.4 / 2.50.5 | MIT (A) | R12 14, 19.11.2026; SC 6.8 | OSV 2 (keine 2026), aktuell: 0 | Exakt; Minor-Updates mit Schema-Regressionstests | – |
| pydantic-settings | Konfiguration | 2.16.4 | MIT (A) | R12 11, 03.12.2026 | OSV 1 (2026, Secrets-Verzeichnis-Quelle folgt Symlinks; behoben 2.14.2), aktuell: 0. Zieht `python-dotenv` nach | Exakt; `.env`-Dateien in Produktion nicht verwenden | Eigene kleine Settings-Klasse |
| SQLAlchemy | DB-Zugriff (async) | 2.1.10 | MIT (A) | R12 25, 04.12.2026; SC 5.2 | OSV 3 (alle vor 1.3), aktuell: 0 | Exakt; Minor nach Integrationstests (RLS) | – |
| Alembic | Migrationen | 1.20.1 | MIT (A) | R12 11, 22.10.2026 | OSV 0 | Exakt | – |
| asyncpg | PostgreSQL-Treiber (async) | 0.32.0 | Apache-2.0 (A) | R12 1, 06.10.2026 (davor 24.11.2025); SC 4.1 | OSV 1 (2021), aktuell: 0 | Exakt; **empfohlener einziger Laufzeit-Treiber** | psycopg 3 |
| psycopg | PostgreSQL-Treiber (sync/async) | 3.3.10 | **LGPL-3.0-only (B)** | R12 8, 08.12.2026; SC 4.1 | OSV 0 | Nur verwenden, wenn asyncpg nicht genügt; Auflagen Abschnitt 6 | asyncpg |
| httpx | Provider- und Inferenz-Client | 0.29.0 | BSD-3-Clause (A) | R12 1, 26.11.2026 (davor 06.12.2024, also fast zwei Jahre ohne Release); `httpcore` 1.0.9 und `h11` 0.16.0 zuletzt 24.04.2025; SC 4.9 | OSV 1 (2022), aktuell: 0. Für den Fork `httpx2` wurden 2026 fünf Einträge publiziert (u. a. unbegrenzte Dekompression, Content-Length/Transfer-Encoding-Konflikt; behoben bis 2.12.0); ob `httpx` dieselben Schwächen ohne eigenen Eintrag enthält, ist nicht geprüft → «aktuell: 0» nicht als Entwarnung lesen. Starlette deklariert im Extra `full` `httpx <0.29.0` (TestClient-Kompatibilität mit 0.29.0 im Repo-Spike prüfen) | Exakt; Redirects und Proxy-Umgebungsvariablen explizit deaktivieren (Master v0.2 §04 SSRF); Wartungslage halbjährlich neu bewerten; Entscheid D-STK-16 | `httpx2` 2.18.1 (BSD-3-Clause, 29 Versionen auf PyPI seit 11.05.2026, Pflege durch das Pydantic-Team laut Projektbeschreibung), aiohttp 3.14.5 (Apache-2.0 AND MIT), niquests 3.21.5 (Apache-2.0) |
| joserfc | JWT/JWS-Validierung | 1.8.0 | BSD-3-Clause (A) | R12 17, 03.11.2026; SC – | OSV 6 (2026: 5; behoben bis 1.7.6), aktuell: 0 | Exakt; Algorithmen-Allowlist nur asymmetrisch | PyJWT |
| Authlib | OIDC-Client (Code + PKCE) | 1.9.11 | BSD-3-Clause (A) | R12 22, 02.12.2026; SC – | OSV 21 (2026: 17; behoben bis 1.9.1), viele Einträge betreffen Server-Rollen, die hier nicht genutzt würden; aktuell: 0. Abhängigkeiten nur `cryptography`, `joserfc` | Exakt; nur Client-Teile importieren | Schmaler eigener OIDC-Client auf httpx + joserfc |
| PyJWT | JWT-Validierung | 2.15.1 | MIT (A) | R12 7, 28.09.2026; SC 6.9 | OSV 25 (2026: 21, darunter Algorithmus-Verwechslung und leere HMAC-Schlüssel; behoben bis 2.15.0), aktuell: 0 | Exakt | joserfc |
| python-jose | JWT | 3.5.0 | MIT | R12 0, 28.05.2025 | **Zwei offene Einträge ohne Fix** (GHSA-3qf3-8w2g-rqmx, kritisch) | **Nicht verwenden** (Denylist) | joserfc, PyJWT |
| cryptography | Krypto-Primitive (HMAC, TLS-Hilfen) | 51.0.1 | Apache-2.0 OR BSD-3-Clause (A) | R12 13, 04.12.2026; SC 8.3 | OSV 24 (2026: 7, u. a. gebündeltes OpenSSL in Wheels), aktuell: 0 | Exakt; Security-Updates innert SLA, da OpenSSL statisch enthalten | – |
| structlog | Strukturiertes Logging mit Allowlist | 26.1.0 | MIT OR Apache-2.0 (A) | R12 1, 06.06.2026; SC 8.1; ausgereift | OSV 0 | Exakt | Standard-`logging` mit eigenem Formatter |
| OpenTelemetry API/SDK, OTLP-Exporter | Metriken/Traces mit Metadaten-Allowlist | 1.46.1 | Apache-2.0 (A) | R12 13, 04.12.2026; SC 8.2 | OSV 0. Auto-Instrumentierung `opentelemetry-instrumentation-fastapi` ist 0.67b1 (**Beta**) und erfasst HTTP-Attribute | Exakt; **manuelle Instrumentierung statt Auto-Instrumentierung** (Master v0.2 §08 «HTTP auto-instrumentation prüfen») | `prometheus-client` 0.26.0 (Apache-2.0 AND BSD-2-Clause) nur für Metriken |
| phonenumbers | Telefonnummern mit Länderkontext | 9.0.45 | Apache-2.0 (A) | R12 25 (laufende Metadaten-Updates), 04.12.2026; SC 5.3 | OSV 0; keine Abhängigkeiten, kein Netzverkehr | Exakt; monatlich | Eigene Regex für CH/DE/FR/AT (weniger genau) |
| python-stdnum | Prüfziffern (AHV, IBAN, Luhn) | 2.2 | **LGPL-2.1-or-later (B)** | R12 1, 04.01.2026; SC 4.5 | OSV 0 | **Nur als Test-Orakel (Dev-Abhängigkeit)**; Prüfziffern selbst implementieren | Eigenimplementierung EAN-13, MOD-97, Luhn |
| valkey (valkey-py) | Zähler/Rate-Limits | 6.2.0 | MIT (A) | R12 1, 12.10.2026 (davor 11.08.2025); SC – | OSV 0 | Exakt | valkey-glide 2.6.0 (Apache-2.0, R12 16), redis-py 8.2.1 (MIT, R12 13, SC 7.9) |
| Anbieter-SDKs `openai` / `anthropic` / `google-genai` | Referenz für die Anbieterformate (Charter §9, D1) | 3.69.1 / 2.21.0 / 3.9.0 | Apache-2.0 laut PyPI (A) | Sehr hohe Release-Frequenz (alle drei mit Upload im Dezember 2026) | aktuell: 0. Alle drei hängen von `httpx2` ab; `anthropic` zusätzlich von `opentelemetry-api`, `google-genai` von `google-auth`, `requests`, `tenacity` und `websockets`. Eingebaute automatische Wiederholungen der SDKs (UNVERIFIZIERT (Modellwissen)) widersprechen Master v0.2 §06 «keine automatischen Retries» | **Nicht im Gateway-Prozess** verwenden; nur als Dokumentation der Formate und ggf. in Vertragstests | Direkte Adapter auf dem HTTP-Client (H7, D-STK-16) |

**Bewusst nicht aufnehmen:**

- `python-multipart` 0.0.34 (Apache-2.0): OSV 9, davon 7 im Jahr 2026 (DoS, Parameter-Smuggling). Der MVP hat weder Formulare noch Uploads (Master v0.2 §06); auch der Demo-Login in D1 läuft als JSON-Request (Abschnitt 3.1). Nicht installieren; deshalb auch kein `fastapi[standard]`.
- `orjson` 3.13.0 (MPL-2.0 AND (Apache-2.0 OR MIT)): Die Registry meldet für die aktuelle Version **vier Einträge ohne Fix-Version** (publiziert 08.–10.12.2026: Heap-Overflow in `dumps()`, Use-after-free und Schlüsselverwechslung durch Hash-Kollision in `loads()`). Nicht direkt verwenden; JSON-Verarbeitung über Standardbibliothek bzw. pydantic-core. Hinweis: vLLM zieht `orjson` transitiv nach (betrifft den getrennten Inferenz-Container). Master v0.2 §06 verlangt die Ablehnung doppelter JSON-Schlüssel; das leistet weder das Standard-Parsing von pydantic noch `json.loads` ohne Zusatz (UNVERIFIZIERT (Modellwissen)) → eigener Parse-Schritt mit `object_pairs_hook` und Negativtest.

### 4.2 Backend — Entwicklung und Qualitätssicherung

| Komponente | Zweck | Version | Lizenz | Wartung | Sicherheit | Pinning / Update | Alternative |
|---|---|---|---|---|---|---|---|
| uv | Abhängigkeiten, Lockfile, venv | 0.13.15 | MIT OR Apache-2.0 (A) | R12 101, 12.12.2026; 0.x | OSV 7 (2026: 4; kritisch: gebündelter CA-Store vertraute kompromittierter Zwischen-CA, behoben 0.13.4), aktuell: 0 | uv-Version in CI fest und per Image-Digest bzw. Checksumme; Updates zweiwöchentlich | pip 26.3.1 (MIT) mit `--require-hashes` |
| Ruff | Lint und Format | 0.17.7 | MIT (A) | R12 47, 10.12.2026 | OSV 0 | Exakt; Regelsatz versioniert | – |
| mypy | Typprüfung (strict) | 2.4.1 | MIT (A) | R12 11, 28.10.2026 | OSV 0 | Exakt | pyright 1.1.414 (MIT), ty 1.4.0 (MIT) |
| import-linter | Architekturgrenzen (`packages/privacy` ohne Netz/DB) | 2.17 | BSD-2-Clause (A) | R12 8, 18.11.2026 | – | Exakt | Eigene AST-Prüfung |
| pytest | Tests | 9.2.0 | MIT (A) | R12 4, 27.10.2026 | OSV 1 (2026, tmpdir; behoben 9.0.3), aktuell: 0 | Exakt | – |
| pytest-asyncio | Async-Tests | 1.5.0 | Apache-2.0 (A) | R12 4, 12.11.2026 | – | Exakt | anyio-Plugin (anyio 4.16.0, MIT) |
| hypothesis | Property-Tests (Offsets, Unicode) | 6.173.3 | MPL-2.0 (B, nur Dev) | R12 164, 14.12.2026 | OSV 0 | Exakt; monatlich gebündelt | – |
| pytest-cov | Coverage | 7.1.0 | MIT (A) | 21.03.2026 | – | Exakt | – |
| schemathesis | OpenAPI-Vertrags- und Fuzz-Tests | 4.36.1 | MIT (A) | 14.12.2026 | aktuell: 0 | Exakt | – |
| respx | httpx-Mocking für Adaptertests | 0.23.1 | BSD-3-Clause (A) | 08.04.2026 | – | Exakt | Fake Provider als Prozess (ohnehin Pflicht) |
| testcontainers | Echte PostgreSQL für RLS-Tests | 4.15.0 | Apache-2.0 (A) | 24.07.2026 | – | Exakt | Compose-Dienst in CI |
| pre-commit | Lokale Hooks | 4.7.0 | MIT (A) | – | – | Hook-Revisionen per Commit-SHA | prek 0.6.1 (MIT) |

### 4.3 Frontend

| Komponente | Zweck | Version | Lizenz | Wartung | Sicherheit | Pinning / Update | Alternative |
|---|---|---|---|---|---|---|---|
| React / react-dom | UI | 19.3.1 | MIT (A) | R12 20 (inkl. Backports), 14.10.2026; SC 7.0 | OSV 2 (alt), aktuell: 0 | Exakt | – |
| TypeScript | Typen | **6.0.3 empfohlen**; npm-`latest` ist 7.0.2 (08.07.2026) | Apache-2.0 (A) | 6.0.3 vom 16.04.2026; 7.1 im RC | OSV 0 | Exakt; Wechsel auf 7.x erst, wenn `typescript-eslint` es zulässt (Abschnitt 5, B-01) | – |
| Vite + @vitejs/plugin-react | Build, Dev-Server | 8.4.3 / 6.3.1 | MIT (A) | R12 56, 14.12.2026; SC 6.8 | OSV 30 (2026: 14, überwiegend Dev-Server-Dateizugriff), aktuell: 0 | Exakt; Dev-Server nie exponieren | Next.js |
| Next.js | In der Spec genannte Alternative (SSR/Server) | 16.5.1 | MIT (A) | R12 64, 07.12.2026; SC 6.2 | OSV 84 (2026: 51; 7 kritische insgesamt; jüngste Welle 19.11.2026 zu Cache- und Cookie-Themen), aktuell: 0. Telemetrie ist Opt-out (`NEXT_TELEMETRY_DISABLED=1`) | Exakt; Security-Fixes sofort, da Server-Laufzeit | Vite-SPA + BFF (H5) |
| react-router | Routing | 8.5.4 | MIT (A) | R12 36, 09.12.2026; SC 5.3; verlangt React ≥ 19.2.7, Node ≥ 22.22 | OSV 26 (2026: 24, mehrere betreffen SSR/Framework-Modus), aktuell: 0 | Exakt; nur Bibliotheksmodus ohne SSR | @tanstack/react-router |
| @tanstack/react-router | Routing (typsicher) | 1.171.0 | MIT (A) | R12 182, 05.12.2026 | **MAL-2026-3465: bösartige Versionen 1.169.5 und 1.169.8** (Mai 2026); aktuell: 0 | Exakt, Cooldown ≥ 7 Tage | react-router |
| @tanstack/react-query | Server-State, Caching im RAM | 5.108.7 | MIT (A) | R12 85, 08.12.2026 | OSV 0. Persistenz-Plugins nicht verwenden (Master v0.2 §07: kein localStorage/IndexedDB) | Exakt | Eigene Fetch-Hooks |
| react-aria-components | Zugängliche UI-Primitive | 1.23.0 | Apache-2.0 (A) | R12 13, 02.12.2026; SC 7.8 | OSV 0; ohne npm-Provenance-Attestierung | Exakt | radix-ui 1.8.4 (MIT, SC 4.2, 55 direkte Abhängigkeiten), @base-ui/react 1.9.0 (MIT, erstes Release 12/2025), @headlessui/react 2.2.10 (MIT) |
| Vitest | Unit-/Komponententests | 5.1.2 | MIT (A) | R12 28, 25.11.2026 | OSV 3 (kritische Einträge betreffen offenen UI-/API-Server), aktuell: 0 | Exakt; UI-/API-Server nicht in CI öffnen | – |
| @playwright/test | E2E | 1.66.0 | Apache-2.0 (A) | R12 17, 10.12.2026; SC 5.6 | OSV 1 (2025), aktuell: 0. Lädt Browser-Binaries nach | Exakt; Browser im CI-Image vorinstalliert | – |
| @axe-core/playwright, axe-core | Automatisierte WCAG-Prüfung | 4.14.1 | MPL-2.0 (B, nur Dev) | – | OSV 0 | Exakt | – |
| ESLint + typescript-eslint | Lint | 10.17.0 / 8.76.0 | MIT (A) | R12 28 / 46; ESLint 9.x ist als «no longer supported» markiert | OSV 0. typescript-eslint verlangt `typescript >=4.8.4 <6.1.0` | Exakt | Biome 2.6.11 (MIT OR Apache-2.0) |
| eslint-plugin-jsx-a11y | A11y-Lint | 6.10.2 | MIT (A) | **R12 0, letztes Release 26.10.2024**; Peer-Bereich endet bei ESLint 9 | – | Siehe Befund B-02 | Biome-A11y-Regeln (Abdeckung UNVERIFIZIERT (Modellwissen)), axe-Tests |
| eslint-plugin-react-hooks | Hook-Regeln | 7.1.1 | MIT (A) | – | – | Exakt | – |
| @hey-api/openapi-ts | OpenAPI-generierter Client (Master v0.2 §02) | 0.99.0 | MIT (A) | R12 39, 22.06.2026; 0.x; Node ≥ 22.18; Peer `typescript >=5.5.3 \|\| >=6.0.0` (lässt auch 6.x und 7.x zu) | aktuell: 0 | Exakt; generierter Code wird eingecheckt und in CI auf Drift geprüft | openapi-typescript 7.13.0 + openapi-fetch 0.17.0 (MIT; Peer `typescript ^5.x`, passt weder zu 6.0.3 noch zu 7.x), orval 8.53.0 (MIT) |
| pnpm | Paketmanager | 12.29.0 | MIT (A) | R12 144, 10.12.2026 | OSV 32 (2026: 28, u. a. Pfad-Traversal beim Installieren), aktuell: 0. Standard: Lifecycle-Skripte von Abhängigkeiten blockiert, `minimumReleaseAge` 1440 Minuten | Version über `packageManager`-Feld in `package.json` fest (Verhalten im Repo-Spike bestätigen) | npm 12.2.3 (Artistic-2.0, mit Node gebündelt) |
| @testing-library/react, msw, jsdom | Komponententests, API-Mocks | 16.3.3 / 3.0.10 / 31.3.0 | MIT (A) | – | – | Exakt | happy-dom 21.0.4 (MIT) |
| react-i18next + i18next | UI-Texte DE/EN | 18.0.3 / 27.2.12 | MIT (A) | Node ≥ 22 | Keine Nachlade-Backends über Netz | Exakt | @lingui/core 6.13.0 (MIT) |
| tailwindcss (optional) | Styling ohne externe Fonts | 4.3.5 | MIT (A) | – | aktuell: 0 | Exakt | Reines CSS |

### 4.4 Datenhaltung und Infrastruktur

| Komponente | Zweck | Version | Lizenz | Wartung | Sicherheit | Pinning / Update | Alternative |
|---|---|---|---|---|---|---|---|
| PostgreSQL | Metadaten, RLS | 18.7 (Image `postgres:18.7`, 26.11.2026) | PostgreSQL License (A) | EOL 14.11.2030 | Minor-Releases enthalten Security-Fixes | Image per Digest; Minor zeitnah, Major jährlich bewerten | 17.12 |
| Valkey | Zähler, Rate-Limits (keine Promptdaten) | 9.2.2 (Image `valkey/valkey:9.2.2`, 09.12.2026) | BSD-3-Clause (A) | Linux-Foundation-Projekt (Trägerschaft UNVERIFIZIERT (Modellwissen)); EOL 9.2: 19.11.2031 | Ohne Persistenz betreiben (RDB und AOF aus), nur internes Netz, Zugriff per ACL | Image per Digest | PostgreSQL-basierte Zähler (kein Zusatzdienst, H6), Garnet 2.2.15 (MIT) |
| Redis | Im Stack-Vorschlag «Redis-kompatibler Dienst» | 8.12.2 | **RSALv2 / SSPLv1 / AGPLv3 (X)** ab 8.0; bis 7.2 BSD-3-Clause | – | – | **Nicht ausliefern, nicht als Dienst betreiben** | Valkey |
| PgBouncer (optional) | Connection-Pooling | 1.26.1 | ISC (A) | – | RLS-Kontext mit Transaction-Pooling explizit testen (Master v0.2 §05) | Image per Digest | Pool in SQLAlchemy |
| Docker Engine / Compose | Lokale Umgebung, einfache Deployments | 29.10.2 / 5.8.1 | Apache-2.0 (A) | – | Kein Docker-Socket-Mount (Master v0.2 §08) | Version in Doku fest | Podman 6.2.1 (Apache-2.0 AND GPL-3.0-or-later, Werkzeug) |
| OpenTofu | IaC | 1.13.11 (30.11.2026) | MPL-2.0 (B, Werkzeug) | – | aktuell: 0 | Provider-Lockfile mit Hashes einchecken | Terraform: **BSL 1.1** ab 1.6.0 (X für eingebettete/gehostete Konkurrenzangebote) |
| TLS-Ingress | Reverse Proxy | Caddy 2.11.9 · Traefik 3.8.2 · nginx 1.31.11 | Apache-2.0 · MIT · BSD-2-Clause (A) | – | Wahl durch Infrastruktur-Track | Image per Digest | – |
| Secret Store | Provider-Schlüssel (ADR-007) | OpenBao 2.7.3 · SOPS 3.13.3 + age 1.4.0 | MPL-2.0 · MPL-2.0 + BSD-3-Clause (B/A) | – | HashiCorp Vault: BSL 1.1 ab Version 1.15.0 (LICENSE-Datei geprüft) | Image per Digest | KMS des Hosters |
| Basis-Images | Container | `python:3.14.11-slim-trixie` (Digest-Präfix `03d49e06b761`, 11.12.2026) · `node:26.15.0-slim` (`d1bc497dd8ce`, 09.12.2026) | diverse Distributionslizenzen | Monatliche Neubauten upstream | Non-root, read-only Root-FS | **Immer `@sha256:`-Digest**, Renovate aktualisiert | Distroless/gehärtete Images (nicht geprüft) |

Das IdP-Produkt (ADR-002) ist nicht Teil dieser Liste; Version und Lizenz sind nach dem Entscheid nachzutragen.

### 4.5 Lokale KI — Laufzeiten und Bibliotheken

| Komponente | Zweck | Version | Lizenz | Wartung | Sicherheit | Pinning / Update | Alternative |
|---|---|---|---|---|---|---|---|
| Ollama | Entwicklungsadapter (Master v0.2 §02) | 0.40.22 (10.12.2026; Image `ollama/ollama:0.40.22`) | MIT (A) | Sehr hohe Release-Frequenz; 0.x | OSV (Go) 31 Einträge inkl. GO-/GHSA-Dubletten, 5 davon 2026; für 0.40.22 listet OSV neun Einträge ohne erfasste Fix-Version (u. a. fehlende Authentisierung der Modellverwaltung, Path Traversal) — Status upstream im Spike klären. **Keine eingebaute Authentisierung.** Cloud-Funktionen standardmässig aktiv → `OLLAMA_NO_CLOUD=1`. Auf MLX-Backends Konversations-Cache auf Disk → `OLLAMA_KV_CACHE_DISK_SIZE=0` | Image per Digest; kein `ollama pull` zur Laufzeit; Updates nur mit Benchmark-Regression (T20) | llama.cpp-Server |
| llama.cpp (`llama-server`) | Schlanke Produktions-Runtime | 1.1.1 (Homebrew); SemVer seit 1.0.0 vom 13.11.2026 (Sekundärquellen) | MIT (A) | Bis 11/2026 nur Build-Nummern | Nicht über OSV abgefragt (C/C++-Projekt ohne Paket-Ökosystem); GGUF-Parser ist Angriffsfläche → nur geprüfte Modelle laden | Eigenes Image aus fixiertem Tag bauen, Digest pinnen | Ollama, vLLM |
| llama-cpp-python | Python-Bindung | 0.3.38 | MIT (A) | R12 22, 23.11.2026 | OSV 1. **Auf PyPI nur als sdist** → Kompilation bei Installation, Build-Toolchain im Image | Nicht empfohlen; HTTP-Adapter gegen `llama-server` bevorzugen | – |
| vLLM | GPU-Serving für spätere Deployments | 0.35.0 (08.12.2026) | Apache-2.0 (A) | R12 33; 78 direkte Abhängigkeiten; Python `<3.15` | **OSV 113 (2026: 81; 9 kritische insgesamt)**, aktuell: 0. Usage-Statistik standardmässig aktiv → `VLLM_NO_USAGE_STATS=1` oder `DO_NOT_TRACK=1`. Verlangt `fastapi[standard] <0.137` (Befund B-06) | Nur als getrennter Container, Image per Digest, kein Internet | llama.cpp-Server |
| GLiNER (`gliner`) | Spezialisiertes NER als Vergleich | 0.2.30 | Apache-2.0 (A) | R12 6, 31.10.2026; 0.x | Zieht torch 2.15.0 und transformers nach; verlangt `transformers <5.23.0` (aktuell 5.27.1; Befund B-03). transformers: OSV 32 (2026: 5), torch: OSV 31 (2026: 2) | Eigene Umgebung; nur `safetensors`, lokaler Pfad, `HF_HUB_OFFLINE=1` (laut Hugging-Face-Hub-Doku) | onnxruntime 1.32.0 (MIT) mit exportiertem Modell |
| Presidio Analyzer / Anonymizer | Optionale, austauschbare Ergänzung | 2.2.366 (27.10.2026) | MIT (A) | R12 6; SC 8.4; Python `<3.15` | OSV 0. Transitiv `tldextract` 5.4.0 (BSD-3-Clause): **lädt standardmässig eine Suffix-Liste per HTTP** → `TLDEXTRACT_PUBLIC_SUFFIX_LIST_URLS=""` setzen | Als optionales Extra, nicht im Kern (`packages/privacy`) | Eigene Recognizer (Pflicht gemäss Master v0.2 §02) |
| spaCy | NLP-Basis für Presidio/NER-Vergleich | 3.8.21 (09.12.2026) | MIT (A) | R12 7; SC 5.0 | OSV 0 | Exakt; Modelle separat (4.6) | – |

### 4.6 Lokale KI — Modelle

Lizenz der Gewichte laut Model Card bzw. Modell-Metadaten. Die Lizenz der Gewichte klärt nicht abschliessend die Herkunft der Trainingsdaten; das bleibt ein juristisch zu prüfendes Restrisiko (Master v0.2 §10 «Herkunft und Lizenz von NLP-Modellen» dokumentieren).

| Modell | Zweck | Revision / Artefakt | Lizenz | Stand | Hinweise | Pinning | Alternative |
|---|---|---|---|---|---|---|---|
| Qwen/Qwen3-4B | Klassifikator-Kandidat | HF-Commit `1cfa9a720891`; GGUF-Repo `Qwen/Qwen3-4B-GGUF` `bc640142c66e`; Ollama `qwen3:4b-q4_K_M` ID `2bfd38a7daaf` (2,6 GB) | Apache-2.0 (A), LICENSE-Datei geprüft | Zuletzt geändert 26.07.2025 | Nicht zugangsbeschränkt. **Der Ollama-Tag `qwen3:4b` zeigt aktuell auf `359d7dd4bcda` (= `4b-thinking-2507-q4_K_M`), nicht auf `4b-q4_K_M`** (Befund B-08) | Registry-Manifest-Digest (`sha256:…`) plus Datei-Hash in `models.lock` | Qwen3-4B-Instruct-2507 (Apache-2.0, `cdbee75f17c0`) |
| Qwen/Qwen3-8B | Klassifikator-Kandidat | HF-Commit `b968826d9c46`; GGUF `7c41481f57cb`; Ollama `qwen3:8b-q4_K_M` ID `500a1f067a9f` (5,2 GB) | Apache-2.0 (A) | 26.07.2025 | Wie oben | Wie oben | – |
| Qwen3.5-4B / Qwen3.5-9B | Nachfolgegeneration (Hinweis an Local-AI-Track) | `851bf6e806ef` / `c20223623576` | Apache-2.0 (A) | Erstellt 27.02.2026 | Seit Qwen3 (04/2025) sind weitere Generationen erschienen; Wahl nur über Benchmark (T20) | Wie oben | – |
| urchade/gliner_multi_pii-v1 | PII-NER (en, fr, de, es, pt, it) | `1fcf13e85f4e` | Apache-2.0 (A) | 20.04.2024 | Trainingsdatensatz `urchade/synthetic-pii-ner-mistral-v1` (Datenlizenz nicht geprüft) | HF-Commit + Datei-Hash | urchade/gliner_multi-v2.1 (Apache-2.0, `443d26d654e0`), knowledgator/gliner-x-large (Apache-2.0, 29.04.2026) |
| openai/privacy-filter | Spezialisiertes Token-Klassifikationsmodell | `7ffa9a043d54` | Apache-2.0 (A) | 22.04.2026 | Sprachabdeckung in den Metadaten nicht angegeben → im Benchmark prüfen | HF-Commit + Datei-Hash | – |
| spaCy `de_core_news_md`/`lg`, `en_core_web_lg`, `xx_ent_wiki_sm` | NER-Vergleich DE/EN | 3.8.0 (für spaCy ≥ 3.8, < 3.9) | MIT (A); Trainingsdaten teils «commercial (licensed by Explosion)», WikiNER CC BY 4.0 | Modellgeneration 3.8.0 | Wheels kommen aus GitHub-Releases, nicht von PyPI → interner Mirror nötig | Wheel-Hash im Lockfile | – |
| spaCy `fr_core_news_*` | NER FR | 3.8.0 | **LGPL-LR (B)** | – | Share-alike-Auflage für die Sprachressource; Weitergabe an On-Prem-Kunden juristisch prüfen | – | GLiNER multilingual |
| spaCy `it_core_news_*` | NER IT (späterer Ausbau) | 3.8.0 | **CC BY-NC-SA 3.0 (X)** | – | Nicht kommerziell nutzbar | – | GLiNER multilingual |
| iiiorg/piiranha-v1-detect-personal-information | Negativbeispiel | `255acde67a2f` | **CC BY-NC-ND 4.0 (X)** | – | Verbreitetes PII-Modell, kommerziell nicht nutzbar | – | – |
| google/gemma-3-4b-it | Negativbeispiel | `093f9f388b31` | **Eigene «gemma»-Bedingungen, Zugang `manual` (X bis juristisch geprüft)** | – | Nutzungsbedingungen mit Einschränkungen statt Standardlizenz | – | – |

### 4.7 CI-, Security- und Lieferketten-Werkzeuge

Alle Werkzeuge dieser Tabelle laufen in CI oder lokal und werden **nicht** mit dem Produkt ausgeliefert.

| Werkzeug | Zweck | Version | Lizenz | Wartung | Sicherheit | Pinning / Update | Alternative |
|---|---|---|---|---|---|---|---|
| Gitleaks | Secret-Scan (Commits, PRs) | 8.30.1 | MIT (A) | Letztes Release 21.02.2026 | OSV 0 | Binary per Checksumme oder Image-Digest | Betterleaks 1.10.1 (MIT, 06.11.2026, vom ursprünglichen Gitleaks-Autor), TruffleHog 3.100.1 (AGPL-3.0, C) |
| Semgrep Community Edition | SAST | 1.189.0 | Engine LGPL-2.1 (LICENSE-Datei; PyPI: `LGPL-2.1-or-later`) (B, nur Werkzeug); **Regeln: Semgrep Rules License v1.0** (nur interne Nutzung, keine Weitergabe, kein Einsatz in Konkurrenzangeboten) | R12 50, 09.12.2026 | aktuell: 0; 29 direkte Abhängigkeiten. Metrik-Übertragung per `--metrics off` bzw. `SEMGREP_SEND_METRICS` abschalten (laut Semgrep-Doku) | Image-Digest; eigene Regeln im Repo | Opengrep (LGPL-2.1-Fork, Version nicht geprüft) |
| Bandit | Python-SAST | 1.9.4 | Apache-2.0 (A) | R12 2, 25.02.2026; SC 6.1 | OSV 0 | Exakt (Dev-Gruppe) | Ruff-Regelgruppe `S` (UNVERIFIZIERT (Modellwissen)) |
| OSV-Scanner | SCA über Lockfiles | 2.7.1 (09.11.2026) | Apache-2.0 (A) | SC 8.3 | OSV 0 | Image-Digest | pip-audit |
| pip-audit | SCA Python | 2.10.1 | Apache-2.0 (A) | R12 1, 10.06.2026 | OSV 0 | Exakt (Dev-Gruppe) | OSV-Scanner |
| Syft | SBOM für Images | 1.57.2 (16.11.2026) | Apache-2.0 (A) | SC 8.0 | OSV 4 (2026: 2), aktuell: 0 | Image-Digest | cdxgen 13.9.0 (Apache-2.0) |
| cyclonedx-bom (cyclonedx-py), @cyclonedx/cyclonedx-npm | SBOM aus Lockfiles | 9.0.2 / 7.0.1 | Apache-2.0 (A) | 01.12.2026 | – | Exakt | Syft |
| Grype | Schwachstellenscan Images/SBOM | 0.122.1 (18.11.2026) | Apache-2.0 (A) | SC 8.2 | OSV 2 (2025), aktuell: 0 | Image-Digest; DB-Stand protokollieren | Trivy |
| Trivy | Schwachstellen-, Config-Scan | 0.77.0 (01.12.2026) | Apache-2.0 (A) | – | **Lieferkettenkompromittierung 19.–23.03.2026** (Release 0.69.4, Docker-Hub-Images 0.69.5/0.69.6, 76 von 77 Tags von `trivy-action`, alle Tags von `setup-trivy`); weitere 2026er-Einträge (Path Traversal über DB-Artefakte, OOM), aktuell: 0 | Falls eingesetzt: nur per Digest/Commit-SHA, nie Tag | Grype + OSV-Scanner (empfohlen) |
| Cosign | Signatur, Attestierung | 3.1.6 (25.11.2026) | Apache-2.0 (A) | SC 8.1 | OSV 5 im Jahr 2026 (Verifikationslogik), aktuell: 0 → Verifikation nie mit übersprungenem Transparenz-Log | Image-Digest | – |
| Renovate | Abhängigkeits-Updates | 45.35.2 | AGPL-3.0-only (C) | Tägliche Releases; SC 6.9 | OSV 11 (2026: 8, RCE über einzelne Manager), aktuell: 0 | Gehostete App oder eigener Runner; nicht modifizieren, nicht ausliefern | Dependabot (dependabot-core MIT, GitHub-gehostet) |
| zizmor, actionlint | Statische Prüfung der GitHub-Workflows | 1.33.1 / 1.7.12 | MIT (A) | – | – | Image-Digest | – |
| hadolint | Dockerfile-Lint | 2.16.1 | GPL-3.0-only (C) | – | – | Image-Digest | – |
| pip-licenses, license-checker-rseidelsohn | Lizenzinventar | 6.0.2 / 5.0.1 | MIT / BSD-3-Clause (A) | – | – | Exakt | Lizenzfelder aus CycloneDX-SBOM |
| OWASP ZAP | DAST im Staging (Master v0.2 §08) | 2.17.1 | Apache-2.0 (A) | – | – | Image-Digest | schemathesis für API-Ebene |

## 5. Befunde mit Handlungsbedarf

| ID | Befund (Quelle: Registry-Metadaten vom 14.12.2026) | Konsequenz |
|---|---|---|
| B-01 | TypeScript `latest` ist 7.0.2, aber `typescript-eslint` 8.76.0 erlaubt nur `<6.1.0`. Der empfohlene Generator `@hey-api/openapi-ts` erlaubt 6.x und 7.x; die Alternative `openapi-typescript` 7.13.0 deklariert nur `^5.x` und passt damit auch nicht zu 6.0.3. | TypeScript **6.0.3** (höchste 6.x-Version) pinnen; Renovate-Regel, die TS-Major-Updates blockiert, bis die Peer-Bereiche passen. `openapi-typescript` nur mit dokumentierter Peer-Abweichung oder gar nicht verwenden. |
| B-02 | `eslint-plugin-jsx-a11y` 6.10.2 (letztes Release 26.10.2024) deklariert nur ESLint ≤ 9; ESLint 9.x ist als nicht mehr unterstützt markiert. | A11y-Lint über Alternative lösen (Entscheid D-STK-09); automatisierte axe-Tests bleiben unabhängig davon Pflicht (WCAG 2.2 AA, Master v0.2 §07). |
| B-03 | `gliner` 0.2.30 verlangt `transformers <5.23.0`; aktuell ist 5.27.1. | GLiNER in eigener, vom Gateway getrennter Umgebung; Security-Fixes von transformers können blockiert sein → Risiko im Modellvergleich dokumentieren. |
| B-04 | Presidio 2.2.366 und vLLM 0.35.0 verlangen Python `<3.15`. | Python 3.14 ist die höchste gemeinsam nutzbare Version. |
| B-05 | `orjson` 3.13.0: vier Einträge ohne Fix-Version. | Nicht als direkte Abhängigkeit; Denylist-Eintrag bis Fix. |
| B-06 | vLLM 0.35.0 verlangt `fastapi[standard] >=0.133,<0.137`; aktuell ist 0.168.1. | vLLM nie in derselben Python-Umgebung wie das Gateway; passt zur Isolationsvorgabe (Master v0.2 §02). |
| B-07 | FastAPI 0.168.1 hängt direkt von `opentelemetry-api` ab. | Im Canary-Test T08 prüfen, welche Spans/Attribute FastAPI selbst erzeugt, bevor ein Exporter konfiguriert wird. |
| B-08 | Ollama-Tags sind beweglich: `qwen3:4b` verweist auf einen anderen Build (`thinking-2507`) als `qwen3:4b-q4_K_M`. | Modelle ausschliesslich per Digest referenzieren; die Spec-Formulierung «Qwen3 4B/8B» ist für Reproduzierbarkeit zu unscharf (GAP-STK-03). |
| B-09 | Presidio zieht `tldextract`, das standardmässig per HTTP eine Suffix-Liste lädt. | Umgebungsvariable setzen **und** Netzwerk-Canary (T15/T19) auf Bibliotheksebene. |
| B-10 | httpx hatte zwischen 06.12.2024 und 26.11.2026 kein Release. Seit 11.05.2026 existiert der Fork `httpx2` (BSD-3-Clause), auf den `openai`, `anthropic` und `google-genai` bereits umgestellt haben; FastAPI und Starlette führen in ihren Extras beide Clients. | Wartungsrisiko; Adapter hinter eigenem Port kapseln (H3/H7), damit ein Client-Wechsel lokal bleibt; Client-Wahl per D-STK-16. |
| B-11 | Charter H1 nennt «PostgreSQL 16/17» und «Python ≥ 3.12». | Anheben auf PostgreSQL 18 (Minimum 17) und Python 3.14 (Abschnitt 3). |
| B-12 | Das Repo pinnt GitHub Actions bereits per Commit-SHA (`.github/workflows/ci.yml`). | Beibehalten und per `zizmor` erzwingen. |
| B-13 | Charter §13 (Demo D1) legt Python 3.12 und SQLite fest; dieses Dokument empfiehlt für den MVP Python 3.14 und PostgreSQL 18. | Kein Konflikt für das Demo (Abschnitt 3.1); Laufzeitwechsel vor dem MVP als eigener Change mit grüner CI (CON-STK-01); als GAP-STK-13 dokumentiert. |
| B-14 | Die offiziellen Anbieter-SDKs bringen eigene HTTP-Clients, Wiederholungslogik und weitere Abhängigkeiten (u. a. `opentelemetry-api`, `google-auth`, `requests`, `websockets`) mit. | Nicht im Gateway-Prozess verwenden; direkte Adapter (H7). |

## 6. Lizenzkompatibilität für ein kommerzielles B2B-Produkt (SaaS und On-Prem)

Annahme: Das Produkt wird proprietär vertrieben, als SaaS betrieben **und** als Container-Bundle an On-Prem-Kunden ausgeliefert (Master v0.2 §08 Variante B). Auslieferung ist lizenzrechtlich «Distribution» und löst Pflichten aus, die im reinen SaaS-Betrieb nicht entstehen. Das Repo-README hält fest, dass der Lizenzentscheid für den eigenen Code aussteht.

| Lizenz(-familie) | Betroffene Komponenten | SaaS | On-Prem-Auslieferung | Einstufung |
|---|---|---|---|---|
| MIT, BSD-2/3, ISC, Apache-2.0, PostgreSQL, PSF, Unlicense, AFL-3.0 | Kern-Stack, Frontend, Valkey, Ollama, llama.cpp, vLLM, Qwen3, GLiNER | Frei | Copyright-/Lizenzhinweise und (Apache) NOTICE-Dateien mitliefern | **A** — zulässig |
| MPL-2.0 | hypothesis, axe-core (nur Dev); OpenTofu, OpenBao, SOPS (Werkzeuge/Dienste) | Frei | Bei Auslieferung: Quelltext geänderter MPL-Dateien bereitstellen; unveränderte Nutzung unkritisch | **B** — zulässig, Änderungen vermeiden |
| LGPL-2.1+/LGPL-3.0 | python-stdnum, psycopg, Semgrep-Engine (nur Werkzeug, nicht ausgeliefert) | Frei (keine Netzwerkklausel) | Lizenztext mitliefern, Austausch der Bibliothek ermöglichen, Reverse Engineering zur Fehlersuche nicht vertraglich ausschliessen | **B** — im Auslieferungsumfang vermeiden: asyncpg statt psycopg, eigene Prüfziffern statt python-stdnum |
| GPL-3.0 | hadolint, Teile von Podman | Frei als Werkzeug | Nicht ausliefern | **C** — nur Tooling |
| AGPL-3.0 | Renovate, TruffleHog, Redis ≥ 8 (eine der drei Optionen) | Als unverändertes internes Werkzeug unkritisch; als Produktbestandteil mit Netzwerkzugriff Offenlegungspflicht | Nicht ausliefern | **C** für Werkzeuge, **X** im Produkt |
| SSPLv1, RSALv2 | Redis ≥ 8 (übrige Optionen); Redis 7.4 (RSALv2/SSPLv1: UNVERIFIZIERT (Modellwissen); geprüft ist nur, dass 7.2 und älter BSD-3-Clause bleiben) | Betrieb als Dienst für Dritte eingeschränkt | Einbettung eingeschränkt | **X** — Valkey verwenden |
| BSL 1.1 | Terraform ≥ 1.6.0; HashiCorp Vault ≥ 1.15.0 (beide LICENSE-Dateien geprüft) | Eingeschränkt für gehostete/eingebettete Konkurrenzangebote | Nicht einbetten | **X** — OpenTofu/OpenBao |
| Semgrep Rules License v1.0 | Semgrep-Registry-Regeln | Interne Nutzung zulässig | Regeln nicht weitergeben, nicht Teil eines Kundenangebots | **C** — nur intern |
| CC BY-NC / NC-SA / NC-ND | spaCy IT-Modelle, piiranha | Kommerzielle Nutzung ausgeschlossen | Ausgeschlossen | **X** |
| LGPL-LR, CC BY-SA | spaCy FR-Modelle; ggf. Testkorpora | Nutzung möglich | Weitergabe mit Share-alike-Auflage | **B** — juristisch prüfen, bevorzugt meiden |
| Modell-Lizenzen mit Nutzungsbedingungen | Gemma («gemma», Zugang nach Freigabe) und vergleichbare | Einzelfallprüfung | Einzelfallprüfung, Weitergabe oft an Bedingungen geknüpft | **X** bis juristisch freigegeben |

**Lizenz-Policy (Vorschlag SEC-STK-01, in CI durchgesetzt):**

- **Allowlist** für ausgelieferte Artefakte: MIT, BSD-2-Clause, BSD-3-Clause, ISC, Apache-2.0, PostgreSQL, Python-2.0, PSF-2.0 (z. B. `greenlet`), Unlicense, 0BSD, CC0-1.0, AFL-3.0, blessing (SQLite, Public Domain).
- **Review-pflichtig** (Ausnahme mit Begründung im Repo): MPL-2.0, LGPL-*, CC BY-4.0 (Daten/Modelle).
- **Denylist** für ausgelieferte Artefakte: GPL-*, AGPL-*, SSPL-*, RSAL, BUSL-1.1, Commons Clause, CC BY-NC-*, CC BY-ND-*, CC BY-SA-* (für Code), unbekannte oder fehlende Lizenz.
- Dev- und CI-Werkzeuge werden getrennt bewertet (eigene Dependency-Gruppen), weil sie nicht ausgeliefert werden.
- Jedes Release enthält `THIRD_PARTY_NOTICES` (generiert aus der SBOM) und die Lizenztexte; Modelle zusätzlich mit Model-Card-Verweis, Digest und Lizenzdatei.

## 7. Supply-Chain-Risikobewertung

Bezug: Master v0.2 §04 (Angreifer «Lieferkettenangriffe», Kontrollen «SBOM, SCA, signierte Images, gepinnte Abhängigkeiten, Build provenance, Lizenzreview») und §08 (CI/CD-Kette).

| ID | Risiko | Beleg / Auslöser | Einstufung | Kontrollen |
|---|---|---|---|---|
| RISK-STK-01 | Kompromittiertes Release einer Abhängigkeit wird automatisch übernommen | LiteLLM 1.82.7/1.82.8/1.107.0, `@tanstack/react-router` 1.169.5/1.169.8 | Hoch | Lockfile mit Hashes, Cooldown ≥ 7 Tage, kein Auto-Merge für Laufzeitabhängigkeiten, pnpm-Skriptsperre, Installation in CI ohne Secrets |
| RISK-STK-02 | Kompromittiertes CI-Werkzeug oder GitHub Action exfiltriert Secrets | Trivy-Vorfall: 76 von 77 Tags umgeschrieben; Folgeschaden bei LiteLLM laut PYSEC-2026-2 | Hoch | Actions per Commit-SHA, Werkzeuge per Digest, `permissions: contents: read` als Standard, Scanner-Jobs ohne Zugriff auf Signier-/Deploy-Credentials, kurzlebige OIDC-Tokens |
| RISK-STK-03 | Modellartefakt wird ausgetauscht oder Tag zeigt auf anderes Modell | Befund B-08; Modellformate mit Parser-Schwachstellen (Ollama GGUF-Loader, GHSA-x8qc-fggm-mpqg) | Hoch | `models.lock` mit SHA-256, interne Modell-Registry, nur GGUF/safetensors, kein Download zur Laufzeit (Master v0.2 §03), Signatur der Modell-Bundles |
| RISK-STK-04 | Inferenz-Runtime als Einfallstor | vLLM OSV 113, Ollama ohne Authentisierung und mit offenen OSV-Einträgen | Hoch | Eigener Container ohne Egress, nur vom Gateway erreichbar, kein Zugriff auf Secrets/DB, Ressourcengrenzen, schlanke Runtime bevorzugen |
| RISK-STK-05 | Versteckter Netzverkehr von Bibliotheken/Werkzeugen (Telemetrie, Nachladen) | Ollama-Cloud-Funktionen, vLLM-Usage-Statistik, Next.js-Telemetrie, `tldextract`, Hugging-Face-Hub | Mittel–Hoch (verletzt Leitplanke «keine Telemetrie») | Opt-out-Baseline als Code, Egress-Sperre auf Netzwerkebene, Canary-Tests T15/T19 auch für Build- und Testumgebung |
| RISK-STK-06 | Wartungsabbruch einer Kernbibliothek | httpx-Lücke 2024–2026, asyncpg und valkey-py mit je einem Release in 12 Monaten, `eslint-plugin-jsx-a11y` ohne Release seit 10/2024 | Mittel | Adapter-Kapselung, halbjährliche Wartungsprüfung, dokumentierte Alternative je Komponente |
| RISK-STK-07 | Hohe Schwachstellendichte in JWT/OIDC-Bibliotheken | PyJWT 21, Authlib 17, joserfc 5 Einträge allein 2026 | Mittel–Hoch | Nur asymmetrische Algorithmen per Allowlist, Schlüsseltyp prüfen, eigene Negativtests (T06), Patches innert SLA |
| RISK-STK-08 | Lizenzverstoss bei On-Prem-Auslieferung | LGPL-/NC-/Share-alike-Komponenten, fehlende Notices | Mittel | Lizenz-Policy in CI, `THIRD_PARTY_NOTICES`, juristische Prüfung vor erstem On-Prem-Release |
| RISK-STK-09 | Paketmanager selbst verwundbar | uv OSV 7 (1 kritisch 2026), pnpm OSV 32 (28 im Jahr 2026) | Mittel | Paketmanager-Version pinnen und wie eine Abhängigkeit aktualisieren; Installation nur aus Lockfile |
| RISK-STK-10 | Kunde kann Integrität offline nicht prüfen | Sigstore-Keyless braucht Online-Dienste oder vorbereitete Offline-Bundles | Mittel | Entscheid D-STK-07; Verifikationsanleitung im Offline-Install-Test (T15, Release Gate On-Prem) |
| RISK-STK-11 | Abhängigkeitsverwechslung interner Paketnamen | Monorepo-Pakete `privacy`, `contracts` könnten gleichnamig öffentlich existieren | Mittel | Workspace-Quellen explizit, eindeutiges Namenspräfix, kein Fallback auf öffentliche Indizes für interne Namen |

```mermaid
flowchart LR
  UP["Upstream: PyPI, npm, Docker Hub, Hugging Face, Ollama"] -->|"Cooldown, Hash-Pinning"| LOCK["Lockfiles im Repo"]
  DEV["Commit / Pull Request"] --> G1{"Prüfstufe 1: Lint, Typen, Tests"}
  LOCK --> G1
  G1 --> G2{"Prüfstufe 2: Secrets, SAST, SCA, Lizenzen"}
  G2 --> BUILD["Image-Build nur aus Lockfiles, Basis per Digest"]
  BUILD --> SBOM["SBOM je Artefakt"]
  SBOM --> SIGN["Signatur und Provenance"]
  SIGN --> REG[("Interne Registry")]
  MOD["Modellquelle"] -->|"Digest, Lizenz, Benchmark T20"| MREG[("Modell-Registry")]
  REG --> VER{"Verifikation: Signatur, Provenance, Digest"}
  MREG --> VER
  VER --> STG["Staging: E2E, DAST"]
  STG --> REL["Freigabe: Produktion oder On-Prem-Bundle"]
  RESCAN["Täglicher Re-Scan der Release-SBOMs"] --> REG
```

## 8. Konzept: Pinning, SBOM, Signierung, Provenance, Updates, CVEs

### 8.1 Lockfile- und Hash-Pinning

| Ebene | Regel | Durchsetzung |
|---|---|---|
| Python | `pyproject.toml` mit Bereichsangaben, `uv.lock` im Repo. CI und Image-Build ausschliesslich `uv sync --locked` (bricht ab, wenn das Lockfile nicht aktuell ist). Artefakt-Hashes aus dem Lockfile; Verifikationssemantik im Repo-Spike bestätigen (UNVERIFIZIERT (Modellwissen)). | CI-Job `uv lock --check`; Build ohne Netz-Fallback |
| Python-Cooldown | `exclude-newer = "7 days"` in der uv-Konfiguration (relative Dauer wird unterstützt, der Zeitstempel steht im Lockfile). Ausnahme pro Paket nur für Security-Fixes mit Review. | Review-Regel für Änderungen an `exclude-newer-package` |
| Python-Builds | Nur Wheels, keine sdist-Builds zur Installationszeit (Option `--no-build` laut uv-CLI-Referenz; Workspace-Pakete und editierbare Installationen werden trotzdem gebaut, deren Build-Backends also mitprüfen). | Build schlägt fehl statt zu kompilieren |
| Node | `pnpm-lock.yaml` im Repo, Installation nur mit eingefrorenem Lockfile (`pnpm install --frozen-lockfile` laut pnpm-Doku). `minimumReleaseAge: 10080` (Standard 1440), `strictDepBuilds: true` (Standard), explizite `allowBuilds`-Liste, `blockExoticSubdeps: true` (Standard), `trustPolicy: no-downgrade` (Standard `off`). | CI; Review-Pflicht für `allowBuilds` |
| Container | Basis- und Dienst-Images nur als `name@sha256:…`. | Dockerfile-/Compose-Lint, Renovate pflegt Digests |
| GitHub Actions | Nur vollständige Commit-SHA mit Versionskommentar (bereits so im Repo). | `zizmor`, Branch-Protection |
| CI-Werkzeuge | Version fest, Bezug per Image-Digest oder Checksumme; keine `curl … \| sh`-Installationen. | Review |
| Modelle | `models.lock` (Name, Quelle, Revision, Datei-SHA-256, Lizenz-SPDX, Hash der Lizenzdatei, Benchmark-Bericht). Laden nur aus interner Registry. | Startprüfung im Inferenz-Adapter: Digest-Abgleich, sonst fail closed |
| Prompt/Schema | Prompt- und Schema-Version als Teil der gepinnten Konfiguration (Master v0.2 §03). | Versionsfeld im Audit-Metadatum |

### 8.2 SBOM

- Format CycloneDX (JSON), je Artefakt: Gateway-Image, Web-Bundle, Inferenz-Image, Modell-Bundle. Erzeugung aus Lockfiles (`cyclonedx-py`, `@cyclonedx/cyclonedx-npm`) und aus dem fertigen Image (Syft); beide werden verglichen.
- SBOM wird als signierte Attestierung am Image abgelegt und dem On-Prem-Kunden mitgeliefert (Master v0.2 §08 Release Gate «SBOM für Kunden»).
- Modelle werden als eigene Komponenten mit Digest und Lizenz geführt (CycloneDX-Komponententyp für ML-Modelle: UNVERIFIZIERT (Modellwissen)).
- Release-SBOMs werden archiviert und täglich gegen aktuelle Schwachstellendaten geprüft (nicht nur beim Build).

### 8.3 Signierung und Build-Provenance

- Images und Bundles werden mit Cosign signiert; Verifikation beim Deploy ist Pflicht (kein Deploy unsignierter oder nicht verifizierter Digests).
- Provenance: Ziel **SLSA Build Level 2** zum Pilot (signierte Provenance vom gehosteten Build-System), Level 3 als Ausbauziel. Die Attestierung nennt Quell-Commit, Workflow und Builder.
- SaaS: schlüssellose Signatur über die CI-Identität. On-Prem/offline: Entscheid D-STK-07 (Offline-Bundle der Signaturdaten oder schlüsselbasierte Signatur mit Schlüssel im KMS gemäss ADR-007).
- Signier- und Deploy-Berechtigungen liegen in einem getrennten Job mit Freigabe; Scanner- und Test-Jobs haben darauf keinen Zugriff (Lehre aus RISK-STK-02).
- Upstream-Provenance ist uneinheitlich: Eine Stichprobe der jeweils ersten Release-Datei auf PyPI zeigt Attestierungen u. a. bei starlette, uvicorn, pydantic, SQLAlchemy, asyncpg, PyJWT, joserfc, Authlib, cryptography, structlog, valkey und pytest, aber keine bei fastapi, httpx, alembic, psycopg, redis, uv, ruff und mypy. LiteLLM hat Attestierungen und wurde dennoch kompromittiert — Provenance ersetzt weder Hash-Pinning noch Cooldown.

### 8.4 Update-Kadenz

| Gegenstand | Kadenz | Regel |
|---|---|---|
| Security-Fixes (Laufzeit) | Sofort gemäss SLA in 8.5 | Cooldown darf mit dokumentiertem Review unterschritten werden |
| Laufzeitabhängigkeiten, nicht sicherheitsrelevant | Wöchentlich, gebündelt je Ökosystem | Cooldown 7 Tage, kein Auto-Merge |
| Dev-/Test-Abhängigkeiten | Wöchentlich, Auto-Merge bei grüner CI zulässig | Cooldown 7 Tage |
| Basis-Images, CI-Werkzeuge, Actions | Wöchentlich (Digest-Updates) | Neubau mindestens monatlich, auch ohne Codeänderung |
| Major-Versionen | Quartalsweise Bewertung | Eigenes Ticket mit Migrationsnotiz |
| Python-/Node-/PostgreSQL-Version | Jährlich bewerten; Wechsel spätestens 6 Monate vor EOL | CON-STK-01 |
| Inferenz-Runtime und Modelle | Nur über Benchmark-Gate (T20), nie automatisch | Rollback-fähig, Digest-Wechsel auditiert |
| Diese Liste | Quartalsweise und vor jedem Release | Abfragen automatisieren (SUP-11) |

### 8.5 Umgang mit CVEs (Vorschlag, als Annahme gekennzeichnet)

| Schweregrad (ausgenutzt bzw. im Produkt erreichbar) | Triage | Behebung oder dokumentierte Mitigation |
|---|---|---|
| Kritisch | 1 Arbeitstag | 3 Arbeitstage |
| Hoch | 2 Arbeitstage | 7 Kalendertage |
| Mittel | 5 Arbeitstage | 30 Kalendertage |
| Niedrig | Nächster Update-Zyklus | Nächstes reguläres Release |

- CI blockiert Merges bei kritischen/hohen Funden in Laufzeitabhängigkeiten ohne dokumentierte Ausnahme (konkretisiert «Pipeline blockiert Findings» aus Ticket SEC-01).
- Für Release-Gates gilt Master v0.2 §10 strenger: keine offenen kritischen/hohen Security-Findings ohne Behebung. Eine blosse Mitigation genügt dort nicht; zulässig ist nur eine begründete VEX-Aussage «nicht betroffen».
- Jede Ausnahme ist befristet, begründet (nicht erreichbar, nicht betroffen) und als VEX-Aussage zur SBOM abgelegt.
- Bösartige Pakete (OSV-Präfix `MAL-`) gelten als Sicherheitsvorfall: betroffene Build-Umgebung als kompromittiert behandeln, Secrets rotieren (Master v0.2 §04 Incident Response).
- On-Prem: Sicherheitsmitteilung und gepatchtes Bundle an Kunden; Supportzeitraum je Release vertraglich festlegen.
- Regulatorischer Hinweis (technisch, juristisch zu prüfen): Die Meldepflichten des EU Cyber Resilience Act gelten seit 11.09.2026, die Hauptpflichten ab 11.12.2027. Ob ein On-Prem-Vertrieb an EU-Kunden darunterfällt, ist zu klären (GAP-STK-09).

### 8.6 Telemetrie-Opt-out-Baseline (SEC-STK-02)

| Komponente | Einstellung | Beleg |
|---|---|---|
| Ollama | `OLLAMA_NO_CLOUD=1`, `OLLAMA_KV_CACHE_DISK_SIZE=0`, kein Debug-Logging in Produktion | Ollama-FAQ |
| vLLM | `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1` | vLLM-Dokumentation |
| Next.js (falls gewählt) | `NEXT_TELEMETRY_DISABLED=1` | nextjs.org/telemetry |
| tldextract (via Presidio) | `TLDEXTRACT_PUBLIC_SUFFIX_LIST_URLS=""` | PyPI-Projektbeschreibung |
| Hugging Face Hub | `HF_HUB_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1` | Hugging-Face-Hub-Doku (Umgebungsvariablen) |
| Semgrep | `--metrics off` bzw. `SEMGREP_SEND_METRICS` | semgrep.dev/docs/metrics |

Die Variablen sind eine zweite Verteidigungslinie. Massgeblich bleibt die Egress-Sperre auf Netzwerkebene und deren Nachweis durch T15/T19.

## 9. Bewertung LiteLLM

Master v0.2 §02 lässt LiteLLM nur «als Alternative per ADR … nach Review aller Logging-, Fallback- und Proxyfunktionen» zu; Charter H7 schliesst es für den MVP aus.

| Kriterium | Befund (Stand 14.12.2026) |
|---|---|
| Version / Lizenz | 1.113.4 (13.12.2026); MIT, Verzeichnis `enterprise/` unter separater Lizenz (LICENSE-Datei) |
| Release-Frequenz | 246 stabile Releases in 12 Monaten; ein 7-Tage-Cooldown liegt damit dauerhaft mehrere Versionen zurück |
| Abhängigkeiten | 26 direkte Kernabhängigkeiten, darunter `openai`, `aiohttp`, `boto3`, `tokenizers`, `huggingface-hub`, `jinja2`, `tiktoken`, `python-dotenv` |
| Schwachstellen | OSV 45 eindeutige Einträge, 31 davon 2026; GHSA-Schweregrade: 7 kritisch, 19 hoch. Themen: SSRF und Abfluss von Provider-Credentials über Request-Parameter, Auth-Bypass, Rechteausweitung, Template-Injection, Datei-Lese-/Schreibzugriff. 13 GHSA-Einträge ohne erfasste Fix-Version |
| Lieferkette | **Drei Releases mit Schadcode:** 1.82.7 und 1.82.8 (März 2026, Folge des Trivy-Vorfalls) sowie 1.107.0 (Upload 21.10.2026, Credential-Stealer und Backdoor, beim Build/Upload eingeschleust) |
| Logging | Callback-Listen sind standardmässig leer, aber `turn_off_message_logging` ist standardmässig `false`: Sobald ein Callback konfiguriert ist, werden Nachrichten und Antworten übergeben. `store_prompts_in_spend_logs` existiert (Standard `false`). Redaction ist per Request-Header übersteuerbar |
| Fallback / Retry | `fallbacks`, `default_fallbacks`, `context_window_fallbacks`, Retry-Policies — widerspricht «keine Fallbacks» und «keine automatischen Retries nach unklarem Providerzustand» (Master v0.2 §06), sobald konfiguriert |
| Proxy-Funktionen | `pass_through_endpoints`, `drop_params` (stilles Verwerfen von Parametern), Cache — widerspricht «kein generischer Proxy-Endpunkt» und Allowlist-Payload (Master v0.2 §02, §06) |
| Prüfaufwand | Die Konfigurationsreferenz umfasst rund 289 000 Zeichen; ein vollständiges Review aller Schalter wäre bei jeder Version zu wiederholen |

**Empfehlung:** LiteLLM im MVP **nicht** einsetzen — weder als Proxy noch als SDK im Gateway-Prozess. Ein direkter Adapter für eine begrenzte OpenAI-kompatible Chat-Schnittstelle ist klein, vollständig testbar und hält die Allowlist-Payload unter eigener Kontrolle. Falls später Provider-Breite gefragt ist: nur per ADR, nur als SDK (kein Proxy), in einem getrennten Egress-Prozess ohne Zugriff auf Policy, Audit und Secrets ausser dem jeweiligen Provider-Schlüssel, mit Hash-Pinning, verlängertem Cooldown und Netzwerk-Allowlist. In der Discovery (Master v0.2 §01) bleibt LiteLLM Vergleichsprodukt, nicht Baustein.

## 10. Lücken und Widersprüche der Spezifikation (Fachgebiet Lieferkette/Lizenzen)

| ID | Lücke / Widerspruch | Spec-Stelle | Vorschlag |
|---|---|---|---|
| GAP-STK-01 | «Signierte Images, Build provenance, SBOM» ohne Zielniveau, Format, Verifikationspunkt und ohne Signaturmodell für Offline-Betrieb | Master v0.2 §04 Supply Chain, §08 CI/CD und Variante B | Abschnitt 8.2/8.3; Entscheid D-STK-07 |
| GAP-STK-02 | Kein Schwachstellen-Prozess: keine Schwellen, Fristen, Ausnahmen, Kundenmitteilung; «Pipeline blockiert Findings» ist nicht operationalisiert | Master v0.2 §08 CI/CD, §11 SEC-01, §04 Incident Response | Abschnitt 8.5; Ticket SUP-07 |
| GAP-STK-03 | Modell-Lieferkette unterbestimmt: «Qwen3 4B/8B» und «Digest pinnen» ohne Festlegung von Variante, Quelle der Wahrheit, Signatur, Dateiformaten und Umgang mit beweglichen Tags | Master v0.2 §02 Stack-Vorschlag, §03 Detector-Port, §08 Local AI Deployment | `models.lock`, Format-Allowlist; Ticket SUP-08 |
| GAP-STK-04 | «Lizenzcheck» und «license scan» ohne Policy; Lizenzmodell des eigenen Produkts offen | Master v0.2 §02, §08 CI/CD | Abschnitt 6; Entscheid D-STK-14 |
| GAP-STK-05 | «Redis-kompatibler Dienst» ohne Hinweis auf die Lizenzlage von Redis ab 8.0 | Master v0.2 §02 Stack-Vorschlag | Valkey festschreiben (D-STK-04) |
| GAP-STK-06 | «Keine Telemetrie» ist für das Produkt formuliert; Telemetrie und Nachladeverhalten von Drittkomponenten, Build- und CI-Werkzeugen sind nicht adressiert | Leitplanken, Master v0.2 §07 UX Acceptance, §08 Local AI Deployment | Opt-out-Baseline 8.6; T15/T19 erweitern (SUP-09) |
| GAP-STK-07 | Presidio gilt als «optional, austauschbar», bringt aber eine Python-Obergrenze und einen HTTP-Abruf über `tldextract` mit | Master v0.2 §02, §03 | Nur als isoliertes Extra; Befund B-09 |
| GAP-STK-08 | Monorepo-Vorschlag ohne Ort für Drittlizenz-Hinweise, SBOM-Ablage und Modell-Lockfile | Master v0.2 §12 | `THIRD_PARTY_NOTICES`, `docs/licenses/`, `models.lock` ergänzen (LIC-02, SUP-08) |
| GAP-STK-09 | EU Cyber Resilience Act fehlt im Rechtsrahmen, obwohl On-Prem-Software an EU-Kunden betroffen sein kann | Master v0.2 §09 Rechtsrahmen | Juristische Prüfung (LIC-03) |
| GAP-STK-10 | Keine Support-/EOL-Policy für Laufzeitversionen und ausgelieferte Releases | Master v0.2 §08 Release Gate | CON-STK-01; Supportzeitraum je Release vertraglich regeln |
| GAP-STK-11 | Stack-Vorschlag nennt Next.js als Beispiel, Charter H5 eine Vite-SPA; die Spec verlangt zugleich «keine persistenten Chat-Serverlogs» ohne Aussage zur zusätzlichen Server-Laufzeit | Master v0.2 §02, Charter H5 | Per ADR entscheiden; Lieferkettensicht in D-STK-10 |
| GAP-STK-12 | Mehranbieter-Ziel (OpenAI, Anthropic, Google und weitere) ohne Festlegung, ob offizielle Anbieter-SDKs zulässig sind; die SDKs bringen eigene HTTP-Clients, Wiederholungslogik und zusätzliche Abhängigkeiten mit | Charter §9, §13 (D1 «Anbieter»); Master v0.2 §02 «Direkte Provideradapter», §06 Retries | Direkte Adapter ohne SDK im Gateway-Prozess (B-14); HTTP-Client per D-STK-16 |
| GAP-STK-13 | Demo D1 legt Python 3.12 und SQLite fest, Charter H1 nennt Python ≥ 3.12 und PostgreSQL 16/17, dieses Dokument empfiehlt 3.14 und PostgreSQL 18 | Charter §5 H1, §13; Master v0.2 §05 | D1 wie festgelegt; MVP-Versionen per D-STK-01/D-STK-03 entscheiden (B-13) |

## 11. Entscheid nötig

| ID | Frage | Optionen | Empfehlung | Entscheider |
|---|---|---|---|---|
| D-STK-01 | Python-Version (MVP) | 3.12 · 3.13 · **3.14** · 3.15 | 3.14, genau eine Version; Demo D1 bleibt bei 3.12 (Charter §13), Wechsel vor dem MVP als eigener Change | Chefarchitekt |
| D-STK-02 | Node-Version | 24 LTS (Maintenance) · **26 LTS** | 26 LTS | Chefarchitekt |
| D-STK-03 | PostgreSQL-Version | 16 · 17 · **18** · 19 | 18, Minimum 17; vom Hoster abhängig (ADR-004) | Chefarchitekt, DB-Architekt |
| D-STK-04 | Zähler-/Rate-Limit-Dienst | Redis · **Valkey** · PostgreSQL-Zähler · In-Process | Valkey für SaaS; PostgreSQL-Zähler für Single-Tenant/On-Prem prüfen (H6) | Architektur-Track |
| D-STK-05 | LGPL im Auslieferungsumfang | Zulassen mit Auflagen · **Vermeiden** | asyncpg als einziger Treiber, eigene Prüfziffern, python-stdnum nur als Test-Orakel | Chefarchitekt, juristische Prüfung |
| D-STK-06 | JWT/OIDC-Bibliothek | **joserfc (+ Authlib-Client)** · PyJWT · Eigenbau-Client | joserfc für Validierung; OIDC-Client-Entscheid mit ADR-002; python-jose verboten | Security Engineer |
| D-STK-07 | Signaturmodell für On-Prem/offline | Keyless mit Offline-Bundle · Schlüssel im KMS · beides | Keyless für SaaS, schlüsselbasiert für Offline-Bundles; mit ADR-007/ADR-008 abstimmen | Security Engineer, DevOps |
| D-STK-08 | TypeScript-Version | **6.0.3** · 7.0.2 | 6.0.3 bis die Werkzeuge 7.x unterstützen | UX/Frontend-Architekt |
| D-STK-09 | A11y-Lint | ESLint 10 ohne A11y-Plugin + axe-Tests · Biome · ESLint 9 (nicht mehr unterstützt) | ESLint 10 + typescript-eslint; A11y über axe/Playwright als Gate, Biome im UX-Spike evaluieren | UX/Frontend-Architekt |
| D-STK-10 | Frontend-Basis (Lieferkettensicht) | **Vite-SPA + BFF** · Next.js | Vite-SPA: keine Node-Laufzeit in Produktion, deutlich weniger Server-Advisories (stützt H5) | UX- und Architektur-Track |
| D-STK-11 | Update-Automatisierung | **Renovate** · Dependabot | Renovate (Digest-Pinning, Cooldown, Gruppierung, Custom-Manager für `models.lock`); Betriebsform gehostet oder eigener Runner klären | DevOps |
| D-STK-12 | Scanner-Satz | Trivy-zentriert · **OSV-Scanner + pip-audit + Syft + Grype + Gitleaks + Semgrep CE/Bandit** | Zweiter Satz; Trivy höchstens ergänzend und per Digest | Security Engineer |
| D-STK-13 | LiteLLM | Einsetzen · **Nicht im MVP** | Nicht im MVP; eigener ADR hält die Begründung fest | Chefarchitekt |
| D-STK-14 | Lizenz-Policy und Lizenz des eigenen Codes | Proprietär · Source-available · Open Source | Policy aus Abschnitt 6 beschliessen; Lizenzentscheid durch Owner | Owner LeLu KLG |
| D-STK-15 | Produktions-Inferenz-Runtime (Lieferkettensicht) | Ollama · **llama.cpp-Server** · vLLM | Ollama nur für Entwicklung; für Produktion die Runtime mit kleinster Angriffsfläche, die den Benchmark erfüllt | Local-AI-Track (ADR-003) |
| D-STK-16 | HTTP-Client der Anbieter- und Inferenzadapter | httpx 0.29 · **httpx2** · aiohttp · offizielle Anbieter-SDKs | Vorläufig `httpx2` (aktive Pflege, Security-Fixes 2026, laut Projektbeschreibung Fortführung von httpx; jung, erst seit 05/2026); Entscheid im Repo-Spike nach Prüfung von TestClient-Kompatibilität und Redirect-/Proxy-Abschaltung. SDKs nicht im Gateway-Prozess | Chefarchitekt, Security Engineer |

## 12. Quellen (Abruf jeweils 14.12.2026)

- PyPI-JSON-API: `https://pypi.org/pypi/<paket>/json` für alle genannten Python-Pakete; Provenance-Stichprobe über `https://pypi.org/integrity/<projekt>/<version>/<datei>/provenance`
- npm-Registry: `https://registry.npmjs.org/<paket>` und `https://registry.npmjs.org/<paket>/latest`
- OSV: `https://api.osv.dev/v1/query`, Einzelmeldungen `https://api.osv.dev/v1/vulns/GHSA-69fq-xp46-6x23` (Trivy), `MAL-2026-2144` und `PYSEC-2026-2` (LiteLLM), `MAL-2026-3465` (@tanstack/react-router), `GHSA-3qf3-8w2g-rqmx` (python-jose)
- Lebenszyklen: `https://endoflife.date/api/python.json`, `/nodejs.json`, `/postgresql.json`, `/valkey.json`, `/redis.json`; `https://peps.python.org/api/release-cycle.json`; `https://raw.githubusercontent.com/nodejs/Release/main/schedule.json`
- Werkzeugversionen: `https://formulae.brew.sh/api/formula/<name>.json`; `https://proxy.golang.org/<modul>/@latest` (gitleaks, syft, grype, trivy, cosign, osv-scanner, opentofu, ollama, betterleaks); `https://formulae.brew.sh/api/cask/zap.json`
- Lizenztexte: `https://raw.githubusercontent.com/valkey-io/valkey/unstable/COPYING`, `…/redis/redis/unstable/LICENSE.txt`, `…/hashicorp/terraform/main/LICENSE`, `…/BerriAI/litellm/main/LICENSE`, `…/renovatebot/renovate/main/license`, `…/dependabot/dependabot-core/main/LICENSE`, `…/semgrep/semgrep/develop/LICENSE`, `…/semgrep/semgrep-rules/develop/LICENSE`, `…/psycopg/psycopg/master/LICENSE.txt`, `…/arthurdejong/python-stdnum/master/COPYING`, `…/ollama/ollama/main/LICENSE`, `…/ggml-org/llama.cpp/master/LICENSE`, `…/vllm-project/vllm/main/LICENSE`, `…/postgres/postgres/master/COPYRIGHT`, `https://huggingface.co/Qwen/Qwen3-4B/raw/main/LICENSE`
- Semgrep-Regellizenz: `https://semgrep.dev/legal/rules-license`, `https://docs.semgrep.dev/licensing`; Semgrep-Metriken: `https://semgrep.dev/docs/metrics`
- HashiCorp Vault: `https://raw.githubusercontent.com/hashicorp/vault/main/LICENSE`
- Hugging-Face-Hub-Umgebungsvariablen: `https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables`
- uv-CLI und -Einstellungen: `https://docs.astral.sh/uv/reference/cli/`, `https://docs.astral.sh/uv/reference/settings/`; pnpm: `https://pnpm.io/cli/install`
- HTTP-Client-Fork und Anbieter-SDKs: `https://pypi.org/pypi/httpx2/json`, `https://pypi.org/pypi/openai/json`, `https://pypi.org/pypi/anthropic/json`, `https://pypi.org/pypi/google-genai/json`; OSV-Abfrage für `httpx2`
- Demo D1: `https://pypi.org/pypi/aiosqlite/json`, `https://pypi.org/pypi/greenlet/json`, `https://pypi.org/pypi/argon2-cffi/json`, `https://www.sqlite.org/copyright.html`, Docker Hub `python:3.12.16-slim-trixie`
- Modelle: `https://huggingface.co/api/models/<id>`; spaCy `https://raw.githubusercontent.com/explosion/spacy-models/master/compatibility.json` und `…/meta/<modell>-3.8.0.json`; Ollama `https://ollama.com/library/qwen3/tags`, `https://registry.ollama.ai/v2/library/qwen3/manifests/4b-q4_K_M`
- Ollama-Betrieb: `https://raw.githubusercontent.com/ollama/ollama/main/docs/faq.mdx`
- vLLM-Usage-Statistik: `https://docs.vllm.ai/en/latest/usage/usage_stats/`
- Next.js-Telemetrie: `https://nextjs.org/telemetry`
- LiteLLM-Konfiguration: `https://docs.litellm.ai/docs/proxy/config_settings` (erste 100 000 von rund 289 000 Zeichen ausgewertet), `https://docs.litellm.ai/docs/proxy/logging`
- uv: `https://docs.astral.sh/uv/concepts/resolution/`, `https://docs.astral.sh/uv/concepts/projects/sync/`
- pnpm: `https://pnpm.io/settings/dependency-resolution`, `https://pnpm.io/settings/build`
- llama.cpp 1.0.0 (Sekundärquellen): `https://neurohive.io/en/news/llama-cpp-v1-stable-release-semver/`, `https://letsdatascience.com/news/llamacpp-ships-v100-with-semantic-versioning-for-api-breaks-b200de7e`
- EU Cyber Resilience Act: `https://commission.europa.eu/news-and-media/news/safer-and-more-secure-digital-products-2026-09-11_en`, `https://www.pwc.ch/en/insights/regulation/eu-cyber-resilience-act.html`
- Container-Images: `https://hub.docker.com/v2/repositories/<repo>/tags/<tag>` (python, node, postgres, valkey/valkey, ollama/ollama, vllm/vllm-openai)
- OpenSSF Scorecard: `https://api.deps.dev/v3/projects/github.com%2F<owner>%2F<repo>`

## 13. Offene Punkte und Entscheidungen für den Auftraggeber

1. **Lizenzmodell des Produkts (D-STK-14).** Das Repo ist öffentlich, der Lizenzentscheid steht aus. Optionen: (a) proprietär, Repo nur zur Einsicht; (b) Source-available mit Nutzungseinschränkung; (c) Open-Source-Kern mit kommerziellen Zusätzen. Empfehlung aus Lieferkettensicht: Entscheid vor dem ersten Code-Merge, weil er die zulässigen Abhängigkeitslizenzen und externe Beiträge bestimmt.
2. **On-Prem-Auslieferung ja/nein im ersten Jahr.** Mit Auslieferung entstehen Pflichten (Notices, LGPL-Auflagen, SBOM für Kunden, Offline-Signaturprüfung, Sicherheitsmitteilungen). Optionen: (a) zunächst nur SaaS, On-Prem vorbereitet; (b) beides ab Pilot. Empfehlung: (a), aber von Beginn an so bauen, dass (b) ohne Lizenzbereinigung möglich ist.
3. **Juristische Prüfung** (vor Pilot, Ticket LIC-03): LGPL-Komponenten, Modell- und Trainingsdatenlizenzen (insbesondere spaCy FR/IT, GLiNER-Trainingsdaten), Semgrep-Regellizenz, Anwendbarkeit des EU Cyber Resilience Act.
4. **Verbindliche Reaktionszeiten für Schwachstellen (8.5).** Optionen: Vorschlag übernehmen oder an Teamgrösse anpassen. Empfehlung: Vorschlag als Startwert, nach drei Monaten überprüfen.
5. **Betriebsform von Renovate** (gehostete App mit Repo-Zugriff eines Drittanbieters oder eigener Runner). Empfehlung: Für das öffentliche Repo ist die gehostete App vertretbar; für private Folge-Repos eigener Runner.
6. **Laufzeit Demo D1 gegenüber MVP (D-STK-01, GAP-STK-13).** Optionen: (a) D1 mit Python 3.12 und SQLite wie festgelegt, Wechsel auf 3.14 und PostgreSQL vor dem MVP; (b) bereits D1 auf 3.14. Empfehlung: (a), weil der Demo-Termin Vorrang hat und alle Kernpakete 3.12 unterstützen.
7. **Nicht geklärt in diesem Track:** vollständige transitive Abhängigkeitsliste (erst mit Lockfile), Maintainer-Lage und Release-Notes der Projekte (GitHub nicht erreichbar), Lizenz und Version des IdP, Verfügbarkeit von PostgreSQL 18 beim CH-Hoster, Upstream-Status der neun für Ollama 0.40.22 gelisteten OSV-Einträge.

## 14. Auswirkungen auf das Backlog

Das Spec-Ticket **SEC-01** («Repo, CI, Secret/SBOM/SCA») wird in überprüfbare Teiltickets zerlegt; neue Epics `SUP` (Supply Chain) und `LIC` (Lizenzen).

| Ticket | Inhalt | Abhängigkeit | Done-Kriterium | Release |
|---|---|---|---|---|
| SUP-01 | uv- und pnpm-Lockfiles mit Hash-Pinning, Cooldown, `--locked`/`--frozen-lockfile` in CI | ARCH-01 | Build ohne Lockfile-Übereinstimmung schlägt fehl; Test mit manipuliertem Hash | S1 |
| SUP-02 | CI-Härtung: SHA-Pinning, minimale Token-Rechte, `zizmor`/`actionlint`, getrennte Signier-Jobs | SEC-01 | Workflow-Lint blockiert Tag-Referenzen | S1 |
| SUP-03 | Scanner-Gates (Gitleaks, Semgrep CE/Bandit, OSV-Scanner, pip-audit) mit Schwellen aus 8.5 | SUP-01 | Künstlicher Fund blockiert Merge; Ausnahmeprozess dokumentiert | S1 |
| SUP-04 | SBOM je Artefakt (CycloneDX), Archivierung, täglicher Re-Scan | SUP-01 | SBOM zu jedem Image-Digest abrufbar | S1–S5 |
| SUP-05 | Image-Build mit Digest-Basis, Cosign-Signatur, Provenance, Verifikation beim Deploy | SUP-04, ADR-007 | Unsigniertes Image wird im Staging abgelehnt | S5 |
| SUP-06 | Renovate-Konfiguration inkl. Kadenz, Gruppierung, Sperrregeln (TypeScript-Major, Modelle) | SUP-01 | Erste Update-PRs gemäss Kadenz | S1 |
| SUP-07 | Schwachstellen-Prozess: SLA, VEX, Kundenmitteilung, `MAL-`-Vorfallablauf | SUP-03 | Runbook vorhanden, Trockenübung protokolliert | S5 |
| SUP-08 | `models.lock`, interne Modell-Registry, Digest- und Lizenzprüfung beim Start, Format-Allowlist | PRIV-01, ADR-003 | Falscher Digest → Inferenz-Adapter startet nicht (Teil von T20) | S2 |
| SUP-09 | Telemetrie-Opt-out-Baseline und Egress-Canary für Drittkomponenten | PRIV-01 | T19 erweitert um Bibliotheks- und Build-Egress | S2–S3 |
| SUP-10 | Offline-/On-Prem-Bundle (Images, Modelle, SBOM, Signaturen, Lizenztexte) mit Offline-Verifikation | SUP-05, ADR-008 | T15 inklusive Integritätsprüfung ohne Internet | R1.1 |
| SUP-11 | Automatisierte Aktualisierung dieser Liste aus den Registry-Abfragen | SUP-04 | Quartalslauf erzeugt Diff | S5 |
| LIC-01 | Lizenz-Policy als CI-Gate (Allow-/Review-/Denylist, getrennt nach Laufzeit und Dev) | D-STK-14 | Paket mit Denylist-Lizenz blockiert Merge | S1 |
| LIC-02 | `THIRD_PARTY_NOTICES` und Lizenztexte aus SBOM generieren | SUP-04 | Bestandteil jedes Release-Artefakts | S5 |
| LIC-03 | Juristische Prüfung Lizenzen, Modell-/Datenlizenzen, CRA | LEG-01 | Schriftliche Freigabe vor Pilot | S6–7 |

Auswirkungen auf bestehende Tickets: **PRIV-01** erhält die Auflage «Prüfziffern als Eigenimplementierung, python-stdnum nur im Test»; **DB-01** «asyncpg als einziger Laufzeit-Treiber, PostgreSQL 18»; **UI-01** «TypeScript 6.0.x, kein Persistenz-Plugin, A11y-Gate über axe»; **ROUTE-01** «direkte Adapter, kein LiteLLM, keine Anbieter-SDKs im Gateway-Prozess, HTTP-Client gemäss D-STK-16»; **OPS-01** «Images per Digest, OpenTofu statt Terraform, Valkey statt Redis».

Auswirkungen auf die Umsetzung des Demo-Schnitts D1 (Charter §13): Python 3.12 im Lockfile und Basis-Image per Digest, SQLite über `sqlalchemy[aiosqlite]`, Login als JSON (kein `python-multipart`), keine Anbieter-SDKs, Lizenz-Allowlist aus Abschnitt 6 gilt auch für D1-Abhängigkeiten; SUP-01 (Lockfile mit Hashes) und SUP-02 (CI-Härtung) sind auch für das Demo-Repo sinnvoll, die übrigen SUP-/LIC-Tickets folgen dem MVP-Plan.
