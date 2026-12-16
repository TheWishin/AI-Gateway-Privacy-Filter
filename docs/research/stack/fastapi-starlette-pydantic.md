# Faktenblatt Web-Framework: FastAPI, Starlette, Pydantic und ASGI-Server

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag und Request Lifecycle, §04 Audit und Fehler, §06 Fehlervertrag, §08 Beobachtbarkeit; Charter H1 und §13 (Demo-Schnitt D1)

Rolle: Technologie-Rechercheur. Grundlage ist `docs/architecture/tech-stack-und-lizenzen.md` (im Folgenden «Basisdokument»). Dieses Faktenblatt wiederholt dessen Angaben nicht, sondern bestätigt sie, ergänzt sie um Fallstricke für den Betrieb ohne Rohtexte und weist Abweichungen als **Delta** aus.

## 1. Quellen und Methode

Alle Abrufe am 14.12.2026 (UTC), neutrale Anfragen ohne Projekt- oder Firmennamen. Es wurde nichts installiert und kein Drittcode ausgeführt. Verhaltensaussagen zu Bibliotheken stammen aus dem **Lesen des Quelltexts der veröffentlichten Wheels** (heruntergeladen von PyPI, nur entpackt) und aus der offiziellen Dokumentation.

| ID | Quelle | URL |
|---|---|---|
| Q1 | PyPI-JSON-API je Paket (Version, `license_expression`, `requires_python`, `requires_dist`, Upload-Daten, Feld `vulnerabilities`) | `https://pypi.org/pypi/<paket>/json`, Versionen über `https://pypi.org/pypi/<paket>/<version>/json` |
| Q2 | Lizenzdateien in den Wheels (`*.dist-info/licenses/`) | Wheel-Dateien aus Q1 |
| Q3 | Quelltext der Wheels fastapi 0.168.1, starlette 1.10.0, pydantic 2.14.4, pydantic-core 2.50.5 (Typ-Stubs), pydantic-settings 2.16.4, uvicorn 0.57.0, granian 2.8.10 | Wheel-Dateien aus Q1 |
| Q4 | FastAPI Release Notes | `https://fastapi.tiangolo.com/release-notes/` |
| Q5 | FastAPI «Request Body Limits» | `https://fastapi.tiangolo.com/advanced/request-body-limits/` |
| Q6 | FastAPI «About FastAPI versions» | `https://fastapi.tiangolo.com/deployment/versions/` |
| Q7 | Starlette Release Notes | `https://starlette.dev/release-notes/` |
| Q8 | Pydantic Version Policy | `https://docs.pydantic.dev/latest/version-policy/` (leitet weiter auf `https://pydantic.dev/docs/validation/latest/get-started/version-policy/`) |
| Q9 | Uvicorn Settings | `https://uvicorn.dev/settings/` |
| Q10 | Python-Lebenszyklen | `https://endoflife.date/api/python.json` |
| Q11 | Pydantic «Strict Mode» und «Conversion Table» | `https://docs.pydantic.dev/latest/concepts/strict_mode/`, `https://docs.pydantic.dev/latest/concepts/conversion_table/` (leiten weiter auf `pydantic.dev/docs/validation/latest/concepts/…`) |

Nicht erreichbar: `uvicorn.dev/release-notes/` (leitet auf GitHub weiter, dort HTTP 403), GitHub (laut Basisdokument über den Proxy gesperrt). Release-Takt daher aus den Upload-Daten von PyPI berechnet (R12 = stabile Releases 15.12.2025 bis 14.12.2026).

Gültigkeit für die Pins (Prüfung 14.12.2026): Q3 wurde an fastapi 0.168.1 und uvicorn 0.57.0 gelesen, empfohlen werden 0.165.2 und 0.56.0 (Abschnitt 7). Ein Dateivergleich der beiden Wheels zeigt: `exception_handlers.py`, `exceptions.py`, `openapi/docs.py`, `_compat/v2.py` und `telemetry/*` sind identisch, der Body-Zweig in `routing.py` ebenso. Bei Uvicorn unterscheidet sich `config.py` nur um die neue Option `timeout_lame_duck`; alle Standardwerte aus F-10 gelten auch für 0.56.0.

## 2. Kompatibilitätsmatrix

| Baustein (Version) | `requires_python` | Python-Klassifikatoren | Wheels | Abhängigkeit zu den anderen Bausteinen | Quelle |
|---|---|---|---|---|---|
| FastAPI 0.168.1 | `>=3.11` | 3.11–3.15 | `py3-none-any` | `starlette>=1.6.0` (ohne Obergrenze), `pydantic>=2.9.0`, `opentelemetry-api>=1.44.0`, `anyio>=4.1.0` | Q1 |
| Starlette 1.10.0 | `>=3.11` | 3.11–3.15 | `py3-none-any` | nur `anyio>=4.0.0,<5` | Q1 |
| Pydantic 2.14.4 | `>=3.10` | 3.10–3.15 | `py3-none-any` | `pydantic-core==2.50.5` (exakt) | Q1 |
| pydantic-core 2.50.5 | `>=3.10` | 3.10–3.14 | `cp310` bis `cp315` (140 Dateien) | – | Q1 |
| pydantic-settings 2.16.4 | `>=3.11` | 3.11–3.15 | `py3-none-any` | `pydantic>=2.7.0`, `python-dotenv>=1.2.2` | Q1 |
| Uvicorn 0.57.0 | `>=3.11` | 3.11–3.15 | `py3-none-any` | `h11>=0.8`, `click>=7.0` | Q1 |
| Granian 2.8.10 | `>=3.10` | 3.10–3.15 | `cp310` bis `cp315` | `click>=8.1.0` | Q1 |
| Hypercorn 0.18.0 | `>=3.10` | 3.10–3.14 | `py3-none-any` | `h11`, `h2`, `wsproto` | Q1 |

| Python | Status laut Q10 | Alle sechs MVP-Bausteine lauffähig | Bemerkung |
|---|---|---|---|
| 3.11 | Security bis 31.10.2027 | ja | zu kurzes Supportfenster |
| 3.12 | Security bis 31.10.2028 | ja | im Demo-Schnitt D1 vorgegeben (Charter §13) |
| 3.13 | Security bis 31.10.2029 | ja | – |
| 3.14 | Bugfix bis 01.10.2027, Security bis 31.10.2030 | ja | Empfehlung des Basisdokuments (B-11), hier bestätigt |
| 3.15 | Bugfix bis 09.10.2028 | ja (pydantic-core hat `cp315`-Wheels, Klassifikator fehlt noch) | Presidio und vLLM verlangen `<3.15` (Basisdokument B-04) |

Schnittmenge: **Python 3.11 bis 3.15**. FastAPI hat Python 3.10 in 0.162.6 entfernt, Starlette in 1.8.0 (Q4, Q7).

## 3. Delta zum Basisdokument

| Nr. | Basisdokument | Neu festgestellt (Quelle) | Wirkung |
|---|---|---|---|
| Δ1 | Kein Mechanismus für das Bodylimit genannt | Starlette 1.6.0 (08.08.2026) führt `max_body_size` ein; FastAPI 0.164.0 (18.11.2026) übernimmt es auf App, Router und Route, 0.165.0 ergänzt `form_limits` (Q4, Q5, Q7). Standard: **unbegrenzt** | 64 KiB aus Master §02 lassen sich im Prozess durchsetzen, zusätzlich zum Ingress |
| Δ2 | B-07: FastAPI hängt von `opentelemetry-api` ab, «prüfen» | FastAPI hat **eingebaute Telemetrie**: `tracing`, `metrics`, `logs`, `operation_spans` standardmässig `True`; aktiv, sobald ein globaler Provider gesetzt ist. `logs` zeichnet laut Doku «exception messages and stack traces» auf. Exporter-Autokonfiguration aus `OTEL_*` ist seit 0.143.0 nur noch mit `FASTAPI_OTEL_AUTO_CONFIGURE=true` aktiv (Q3, Q4) | Telemetrie explizit abschalten, bis eine Metadaten-Allowlist steht (Regel R-07) |
| Δ3 | Pinning «exakt im Lockfile» | FastAPI 0.168.1 erschien am 14.12.2026 18:08 UTC, Uvicorn 0.57.0 am selben Tag. Mit der Cooldown-Regel des Basisdokuments (≥ 7 Tage) sind heute FastAPI **0.165.2** und Uvicorn **0.56.0** die jüngsten zulässigen Stände (Q1). Uvicorn 0.56.0 (07.12.2026 13:56 UTC) liegt nur knapp über der Grenze; ein Lockfile, das vor dem 14.12.2026 13:56 UTC erzeugt wird, löst auf 0.55.0 auf | Konkrete Pins in Abschnitt 7 |
| Δ4 | – | FastAPI verlangt `starlette>=1.6.0` **ohne Obergrenze**; frühere Linie hatte `<1.0.0` (Q1, Q4: 0.128.3) | Ein Starlette-2.x-Release würde ohne Lockfile ungeprüft nachgezogen |
| Δ5 | FastAPI «0.x, Beta» | Die Versionsdoku sagt, PATCH-Versionen seien nicht brechend (Q6). Trotzdem entfernte das **Patch-Release 0.162.6** die Unterstützung für Python 3.10 (Q4, als «Breaking Changes» markiert). 0.160.0 und 0.162.0 änderten Validierungsverhalten von Parametermodellen | Kein `~=`- oder Bereichs-Pin; jedes Update mit Vertragstests |
| Δ6 | Alternative nur Granian | Hypercorn 0.18.0: letztes Release 08.11.2025, **R12 = 0** (Q1) | Hypercorn verwerfen |
| Δ7 | – | Granian: Standard-Schnittstelle ist **RSGI**, nicht ASGI; Access-Log standardmässig aus; Wheel enthält eine CycloneDX-SBOM (Q3) | Für FastAPI `--interface asgi` zwingend |
| Δ8 | – | Uvicorn: Access-Log standardmässig an und schreibt **Pfad mit Querystring**; `Server`-Header an; Proxy-Header an (vertraut 127.0.0.1 und ::1) (Q3, Q9) | Widerspricht Master §04 («keine Querystrings») ohne Konfiguration |
| Δ9 | – | FastAPI prüft seit 0.132.0 standardmässig den JSON-`Content-Type` (`strict_content_type`), seit 0.128.0 kein Pydantic v1 mehr (Q4). Im Code steuert `strict_content_type` nur Anfragen **ohne** `Content-Type`; Anfragen mit fremdem `Content-Type` werden nie als JSON geparst und scheitern erst in der Validierung (Q3 `routing.py`) | Gewünschtes Verhalten; nicht abschalten. Die «Ablehnung» ist aber eine 422 mit dem Rohbody als `input` (F-02) und braucht R-01 || Δ10 | – | Pydantic V3 soll pydantic-core als internes Modul aufnehmen; das Paket entfällt dann (Q8). V1 erhält Sicherheitsfixes bis V3 (zuletzt 1.10.27 am 29.10.2026, Q1) | Pin-Regel für V3 vormerken; V1 ist für uns irrelevant |
| Δ11 | Doppelte JSON-Schlüssel: weder pydantic noch `json.loads` lehnen sie ab, «UNVERIFIZIERT (Modellwissen)» (Abschnitt 4.2) | FastAPI parst Bodies mit `json.loads` der Standardbibliothek, nicht mit dem JSON-Parser von pydantic-core (Q3 `starlette/requests.py`); das Verhalten von `json.loads` ist gemessen (Messung F-08) | Der für FastAPI relevante Teil ist damit belegt; Gegenmassnahme R-03 |

## 4. Faktenblätter

### 4.1 FastAPI

| Merkmal | Wert |
|---|---|
| Aktuelle stabile Version | 0.168.1 (14.12.2026); empfohlener Pin 0.165.2 (05.12.2026) (Q1) |
| Lizenz (SPDX) | `MIT` (Q1 `license_expression`, Q2 LICENSE) |
| Reifegrad | 0.x, Klassifikator «Development Status :: 4 - Beta» (Q1) |
| Pflegezustand | R12 = 116, letztes Release 14.12.2026; Release-Notes zeigen 0.162.x bis 0.168.x allein im Zeitraum 23.10. bis 14.12.2026 (Q1, Q4) |
| Supportfenster | Keine LTS-Linie dokumentiert; Q6 empfiehlt Pinning und Tests. Dass Fixes nur in die neueste Version fliessen: UNVERIFIZIERT (Modellwissen) |
| Bekannte Schwachstellen der Version | PyPI `vulnerabilities` leer für 0.168.1 und 0.165.2 (Q1); Historie siehe Basisdokument |
| Empfehlung | **Übernehmen mit Auflagen** R-01 bis R-07 |

### 4.2 Starlette

| Merkmal | Wert |
|---|---|
| Aktuelle stabile Version | 1.10.0 (24.10.2026) (Q1, Q7) |
| Lizenz (SPDX) | `BSD-3-Clause` (Q1, Q2 LICENSE.md) |
| Reifegrad | 1.0.0 seit 22.03.2026 (Q7); Klassifikator steht trotzdem auf «3 - Alpha» (Q1, vermutlich nicht gepflegt) |
| Pflegezustand | R12 = 19; Takt etwa monatlich, mehrere Minor-Releases mit Verhaltensänderungen (z. B. 1.10.0 Gleichheit von `QueryParams`, Q7) |
| Supportfenster | Nicht dokumentiert: UNVERIFIZIERT (Modellwissen) |
| Empfehlung | **Übernehmen** (nur transitiv über FastAPI, nicht direkt programmieren ausser Middleware) |

### 4.3 Pydantic, pydantic-core, pydantic-settings

| Merkmal | pydantic | pydantic-core | pydantic-settings |
|---|---|---|---|
| Version | 2.14.4 (19.11.2026) | 2.50.5 (19.11.2026) | 2.16.4 (03.12.2026) |
| Lizenz (SPDX) | `MIT` | `MIT` | `MIT` (Q1, Q2) |
| Reifegrad | «5 - Production/Stable» | «3 - Alpha» (Klassifikator), Rust-Erweiterung | «5 - Production/Stable» |
| Pflege R12 | 14 | 17 | 11 |
| Supportfenster | V2: keine absichtlich brechenden Änderungen in Minor-Releases; `msg`, `ctx`, `loc` von Fehlern dürfen sich ändern, `type` nicht (Q8). Python-Versionen werden nach EOL und unter 5 % Downloads entfernt (Q8) | an Pydantic gekoppelt (exakter Pin) | nicht dokumentiert: UNVERIFIZIERT (Modellwissen) |
| Fallstrick | `strict=True` wirkt unter FastAPI im Python-Modus (F-11) | – | Startfehler zeigen ungültige Werte (R-08) |
| Empfehlung | **Übernehmen mit Auflage** R-03 | mit Pydantic | **Übernehmen mit Auflage** R-08 |

### 4.4 ASGI-Server

| Kriterium | Uvicorn 0.57.0 | Granian 2.8.10 | Hypercorn 0.18.0 |
|---|---|---|---|
| Lizenz (SPDX) | `BSD-3-Clause` (Q1, Q2) | `BSD-3-Clause` (Q1 Feld `license`, Q2) | `MIT` (Q1 Feld `license`) |
| Implementierung | Python (`h11`), optional `httptools`/`uvloop`; HTTP/2 nur experimentell über das Zusatzpaket `zttp` (Q9) | Rust-Erweiterung | Python (`h11`, `h2`) |
| Reifegrad | 0.x, «4 - Beta» | «5 - Production/Stable» | «4 - Beta» |
| R12 / letztes Release | 25 / 14.12.2026 | 22 / 03.12.2026 | **0** / 08.11.2025 |
| Standard Access-Log | an, mit Querystring | aus | nicht geprüft |
| Fallstrick | Logs und Header (Δ8) | Standard-Schnittstelle RSGI (Δ7); nativer Code erschwert Review | Pflegezustand |
| Bodylimit eingebaut | nein; nur `h11_max_incomplete_event_size` (Standard 16 KB) für unvollständige Ereignisse (Q9) | keine Option gefunden, nur Puffer- und Header-Grössen (Q3 `http.py`) | nicht geprüft |
| Vorteil | in FastAPI-Doku und Tests der Referenzfall, wenig Abhängigkeiten ohne `[standard]` | SBOM im Wheel, mutmasslich höherer Durchsatz: UNVERIFIZIERT (Modellwissen) | HTTP/2 und HTTP/3 (für MVP nicht nötig) |
| Empfehlung | **MVP und D1: übernehmen mit Auflage R-09** | Alternative nach Lasttest (Master §08 Ziele) | **Ersetzen** (nicht verwenden) |

## 5. Fallstricke für ein Gateway ohne Rohtexte

Alle Befunde F-01 bis F-11 stammen aus Q3 (Codelesung, nicht ausgeführt), soweit nicht anders vermerkt.

| ID | Verhalten | Wirkung | Gegenmassnahme |
|---|---|---|---|
| F-01 | Der Standard-Handler für `RequestValidationError` antwortet mit **HTTP 422** und `{"detail": exc.errors()}` (`fastapi/exception_handlers.py`). `errors()` hat in pydantic-core `include_input=True` als Standard (Stub `_pydantic_core/__init__.pyi`). Jeder Fehler enthält damit `input`, also den beanstandeten Wert | Rohtext aus der Anfrage (z. B. eine zu lange Nachricht, ein unbekanntes Feld mit `extra="forbid"`) wird an den Client zurückgespiegelt und landet in jedem Log oder Proxy, der Antworten aufzeichnet. Status 422 steht nicht im Fehlervertrag (Master §06) | R-01 |
| F-02 | Sendet ein Client einen Body mit Nicht-JSON-`Content-Type` (z. B. `text/plain`), übergibt FastAPI die **rohen Bytes** an die Modellvalidierung (`routing.py`, Zweig `body = body_bytes`) | Die Validierung scheitert, und der Fehler trägt den gesamten Body als `input` | R-01 (gleiche Ursache), Test T-WF-02 |
| F-03 | `hide_input_in_errors=True` (Pydantic `ConfigDict`) wirkt laut Doku nur auf die **Darstellung** (`str(exc)`), nicht auf `errors()`; pydantic-core beschreibt die Option als «hide input data from ValidationError representation» | Allein diese Option schützt die 422-Antwort nicht | R-01 plus R-03 |
| F-04 | `str()` von `RequestValidationError`/`ResponseValidationError` listet alle Fehler inklusive `input` (`ValidationException.__str__`). `RequestValidationError.body` hält bei JSON-Fehlern das **Rohdokument** (`body=e.doc`) | Jedes `logger.exception(...)` oder `repr(exc)` schreibt Rohtext ins Log | R-02, R-06 |
| F-05 | `ResponseValidationError` (z. B. unerwartete Anbieterantwort) ist unbehandelt; Starlettes `ServerErrorMiddleware` sendet 500 und **wirft die Ausnahme immer weiter** («We always continue to raise the exception», `middleware/errors.py`); Uvicorn loggt sie mit `exc_info` als «Exception in ASGI application» | Traceback mit Fehlertext und gegebenenfalls Antwortinhalt im Server-Log | R-02 |
| F-06 | Standard-Routen `/openapi.json`, `/docs`, `/docs/oauth2-redirect`, `/redoc` sind aktiv (`applications.py`). Swagger UI lädt `https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/…` (bewegliches Major-Tag) und ein Favicon von `fastapi.tiangolo.com` (`openapi/docs.py`) | Öffentliche Schnittstellenbeschreibung, externe Skripte im Browser, widerspricht Hausstil (keine CDNs) und Pinning-Regeln | R-05 |
| F-07 | Bodylimit standardmässig **unbegrenzt**; bei Überschreitung sendet Starlette `PlainTextResponse("Content Too Large", 413)` bzw. FastAPI eine `HTTPException(413)` (Q3, Q5) | Ohne Konfiguration kein Schutz; mit Konfiguration ein Fehlerformat ausserhalb des Fehlervertrags | R-04 |
| F-08 | FastAPI liest JSON mit `json.loads` der Standardbibliothek (`starlette/requests.py`). Doppelte Schlüssel: der letzte gewinnt; `NaN`/`Infinity` werden akzeptiert. Pydantic `allow_inf_nan` steht standardmässig auf `True` (Q3 `config.py`) | Master §06 verlangt, doppelte JSON-Schlüssel abzulehnen; das Framework tut es nicht | R-03, Messung unten |
| F-09 | Eingebaute Telemetrie: bei unbehandelten Ausnahmen `logger.emit(exception=exc, …)`; `TelemetryData.body` erhält bei Validierungsfehlern den Rohbody für Prozessoren (`telemetry/_asgi.py`, `telemetry/_api.py`). Spans enthalten `url.query`, nur einzelne Parameter werden geschwärzt | Rohtext in Traces/Logs, sobald jemand einen OTel-Provider konfiguriert | R-07 |
| F-10 | Uvicorn: Access-Log mit Querystring, `Server: uvicorn`, Proxy-Header aktiv (Q3 `config.py`, Q9) | Querystring im Log (Master §04), Fingerprinting, falsche Client-IP hinter nicht gelistetem Proxy | R-09 |

**Messung zu F-08** (nur Python-Standardbibliothek, Python 3.13.18):

```text
$ python3 -I -c '<json.loads mit doppeltem Schlüssel und NaN; danach mit object_pairs_hook und parse_constant>'
{'model': 'b', 't': nan}            # Standard: doppelter Schlüssel still überschrieben, NaN akzeptiert
ValueError duplicate_key            # mit object_pairs_hook: abgelehnt
ValueError non_finite               # mit parse_constant: Infinity abgelehnt
{'a': 1}                            # gültiges JSON unverändert
```

F-01 bis F-05 und F-07 sind aus dem Code abgeleitet und **nicht ausgeführt** (keine Fremdpakete in der Konzeptionsphase). Sie werden mit den Tests T-WF-01 bis T-WF-06 (Abschnitt 6) im ersten Umsetzungs-PR belegt.

## 6. Regeln für die Umsetzung

| Nr. | Regel | Bezug |
|---|---|---|
| R-01 | Eigene Handler für `RequestValidationError` und `starlette.exceptions.HTTPException` registrieren. Antwort ausschliesslich im Format von Master §06: `{"error":{"code","message","request_id"}}`. Validierungsfehler → **400 `INVALID_REQUEST`**, fester deutscher Text, **kein** `input`, `ctx`, `msg`, `loc`, `url`. | Master §06, F-01, F-02 |
| R-02 | Eine innerste Middleware (innerhalb von `ServerErrorMiddleware`) fängt jede `Exception`, antwortet mit 500 im Fehlerformat und wirft **nicht** weiter. Geloggt werden nur `request_id`, Route-Vorlage, Ausnahmetyp (`type(exc).__qualname__`) und Fehleranzahl, nie `str(exc)`, `repr(exc)`, `exc.body` oder Tracebacks. | Master §04, F-04, F-05 |
| R-03 | Gemeinsame Basisklasse für alle Ein- und Ausgabemodelle: `ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True, allow_inf_nan=False, str_max_length=<Limit>)`. Verschachtelte Modelle erben davon. Doppelte Schlüssel und `NaN`/`Infinity` vor der Validierung ablehnen: eigene `APIRoute`-Unterklasse parst `await request.body()` mit `object_pairs_hook` und `parse_constant` (Messung F-08). | Charter H1, Master §06, F-03, F-08 |
| R-04 | `FastAPI(max_body_size=65536)` setzen (64 KiB, Master §02); kleinere Werte pro Route erlaubt. 413 über den Handler aus R-01 als `PAYLOAD_TOO_LARGE` ausgeben. Den Pfad, auf dem Starlette selbst Klartext sendet (`send_with_limit`), per Test prüfen. Ingress-Limit bleibt zusätzlich bestehen. | Master §02, §06, F-07 |
| R-05 | In jeder Umgebung ausser lokal: `docs_url=None`, `redoc_url=None`, `openapi_url=None`, `swagger_ui_oauth2_redirect_url=None`. Die OpenAPI-3.1-Datei im Repo (Master §06) wird in CI aus `app.openapi()` erzeugt und auf Drift geprüft. Falls lokal eine Doku-UI nötig ist: nur mit selbst gehosteten, gepinnten Assets. | Master §06, Charter §12, F-06 |
| R-06 | `debug=False` erzwingen (Konfiguration ohne Schalter für Produktion). Kein `logger.exception()` im Anfragepfad; Lint-Regel dafür im Code-Review prüfen. | F-04 |
| R-07 | `FastAPI(telemetry={"tracing": False, "metrics": False, "logs": False, "operation_spans": False, "auto_configure": False})`, bis die Metadaten-Allowlist (Master §08) als eigener Prozessor existiert. `FASTAPI_OTEL_AUTO_CONFIGURE` nie setzen. | Master §08, Leitplanke «keine Telemetrie», F-09 |
| R-08 | pydantic-settings: Geheimnisse als `SecretStr`, `SettingsConfigDict(hide_input_in_errors=True, extra="forbid")`, keine `.env`-Datei in Produktion (Basisdokument). Grund: Ein ungültiger Wert (z. B. zu kurzer Pepper) erscheint sonst beim Start in der Fehlermeldung (gleicher Mechanismus wie F-03/F-04). | Master §04 Secret Exposure |
| R-09 | Uvicorn-Start: `--no-access-log` (eigenes Zugriffsprotokoll mit Route-Vorlage statt Pfad), `--no-server-header`, `--forwarded-allow-ips` nur mit der Ingress-Adresse, `--limit-concurrency` und `--timeout-keep-alive` aus Kapazitätsplanung, `--h11-max-incomplete-event-size` explizit setzen. Ohne Extra `[standard]` installieren. Logging-Konfiguration mit Formatter, der `exc_info` verwirft (Rückfallebene zu R-02). | Master §04, §08, F-10 |

**Tests (Abnahme im ersten Umsetzungs-PR, synthetische Daten mit `example.test`):**

| Test | Erwartung |
|---|---|
| T-WF-01 | Unbekanntes Feld mit Canary-Wert → 400 `INVALID_REQUEST`; Canary weder in Antwort noch in erfassten Logs |
| T-WF-02 | Body mit `Content-Type: text/plain` und Canary → 400 (bzw. 415 nach Entscheid), Canary nicht in Antwort oder Log |
| T-WF-03 | Doppelter Schlüssel `model` → 400; `NaN` in numerischem Feld → 400 |
| T-WF-04 | Body 65 537 Byte, mit und ohne `Content-Length` (chunked) → 413 `PAYLOAD_TOO_LARGE` im Fehlerformat |
| T-WF-05 | Erzwungene `ResponseValidationError` mit Canary in der Fake-Provider-Antwort → 500 im Fehlerformat; Canary in keinem Log, kein Traceback |
| T-WF-06 | `GET /docs`, `/redoc`, `/openapi.json` → 404 in Staging-Konfiguration; keine Anfrage an externe Hosts beim Start (Netzwerk-Canary) |

## 7. Empfehlung und Pinning

| Baustein | Entscheid | Pin heute (Cooldown ≥ 7 Tage) | Später |
|---|---|---|---|
| FastAPI | übernehmen mit Auflagen R-01 bis R-07 | `fastapi==0.165.2` (enthält `max_body_size` ab 0.164.0) | nach Cooldown auf 0.168.x, nur mit grünen T-WF-Tests |
| Starlette | übernehmen (transitiv) | `starlette==1.10.0` explizit im Lockfile | Updates zusammen mit FastAPI in einer Renovate-Gruppe |
| Pydantic + pydantic-core | übernehmen mit Auflage R-03 | `pydantic==2.14.4`, `pydantic-core==2.50.5` | Wechsel auf V3 als eigener Change (pydantic-core entfällt, Q8) |
| pydantic-settings | übernehmen mit Auflage R-08 | `pydantic-settings==2.16.4` | – |
| Uvicorn | übernehmen mit Auflage R-09 | `uvicorn==0.56.0` ohne `[standard]` | `uvloop`/`httptools` nur nach Messung (Basisdokument) |
| Granian | Alternative, nicht im MVP | – | Vergleich im Lasttest; dann `--interface asgi` |
| Hypercorn | ersetzen (nicht verwenden) | – | – |

Pinning-Regeln (ergänzen CON-STK-01 und RISK-STK-01 des Basisdokuments):

1. Exakte Versionen mit Hashes im `uv`-Lockfile; keine Bereichsangaben für FastAPI, Starlette, Pydantic, pydantic-core und Uvicorn in `pyproject.toml` ausser einer Obergrenze `<1` für FastAPI und `<2` für Starlette (Schutz gegen Δ4).
2. Kein Auto-Merge für diese fünf Pakete, auch nicht für Patch-Releases (Δ5).
3. Jedes Update läuft durch T-WF-01 bis T-WF-06 und den OpenAPI-Drift-Check.
4. Python für D1: 3.12 laut Charter §13 ist kompatibel. **Änderungsvorschlag** für das MVP: Python 3.14 (übereinstimmend mit Basisdokument B-11), da 3.12 nur bis 31.10.2028 Sicherheitsfixes erhält.

**Änderungsvorschläge zur Spezifikation (Master §06 Fehlervertrag):**

| Nr. | Vorschlag | Begründung |
|---|---|---|
| ÄV-WF-01 | 500 `INTERNAL_ERROR` in den Fehlervertrag aufnehmen | R-02 braucht einen Code für unerwartete interne Fehler; §06 kennt keinen 500er |
| ÄV-WF-02 | 405 und 415 (Methode bzw. `Content-Type` nicht unterstützt) festlegen oder ausdrücklich auf 400 `INVALID_REQUEST` abbilden | Starlette/FastAPI erzeugen diese Status selbst; ohne Festlegung entsteht ein uneinheitliches Fehlerformat |

## 8. Auswirkungen auf das Backlog

| Ticketvorschlag | Inhalt |
|---|---|
| API-WF-01 | Fehler-Handler und innerste Fehler-Middleware (R-01, R-02) inklusive T-WF-01, T-WF-02, T-WF-05 |
| API-WF-02 | Strikte Basismodelle und JSON-Vorprüfung (R-03), T-WF-03 |
| API-WF-03 | Bodylimit und 413-Format (R-04), T-WF-04 |
| OPS-WF-01 | Startkonfiguration Uvicorn, Logging-Konfiguration, Telemetrie aus, Doku-Routen aus (R-05, R-07, R-09), T-WF-06 |
| SEC-WF-01 | Renovate-Gruppe und Cooldown für die fünf Kernpakete |

## Offene Punkte

1. F-01 bis F-05 und F-07 sind Codelese-Befunde; Bestätigung durch T-WF-01 bis T-WF-06 steht aus (erster Umsetzungs-PR nach Gate 1).
2. Entscheid über ÄV-WF-01 und ÄV-WF-02 (Owner: API-Designer, Freigabe Chefarchitekt).
3. Ob der 400-Fehler ein Feld `fields` mit Schema-Pfaden und Fehlertyp (ohne Werte) erhalten darf: wäre eine Erweiterung von §06 und damit ein weiterer Änderungsvorschlag. Empfehlung: im MVP weglassen.
4. Supportfenster von FastAPI, Starlette und Uvicorn sind nicht dokumentiert; Uvicorn-Release-Notes waren nicht abrufbar (HTTP 403).
5. Durchsatzvergleich Uvicorn gegenüber Granian ist nicht gemessen; erst im Lasttest gemäss Master §08.
