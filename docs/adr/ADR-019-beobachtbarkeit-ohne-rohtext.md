# ADR-019: Beobachtbarkeit mit Metadaten-Erlaubnisliste und ohne Rohtext

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 «Verbindliche Leitplanken», §02 Stack und Request Lifecycle 1 und 8, §04 «Audit und Fehler», §05 Retention, §06 Fehlervertrag, §08 «Local AI Deployment» und «Beobachtbarkeit und Betrieb», §10 T03, T08, T14, T19; Charter §3 Leitplanke 3, §13 Demo-Schnitt D1; INV-13 bis INV-16, INV-19, INV-33, INV-34; SEC-015, OPS-053, IF-10; LP-01 bis LP-07, LP-12, LP-14

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | Dezember 2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | ARCH-01, SECX-02, SECX-03, INFRA-10, AUD-01, QA-01, D1-13 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-006 (Auditintegrität), ADR-008 (Offline-Deployment), ADR-013 (Ereignismodell, Kandidat), ADR-017 (Antwortfilter), ADR-018 (Mehranbieter-Routing), ADR-020 (Testarchitektur, Kanarien) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt; fachlich Security Engineer und DevOps/Platform Engineer |
| Beteiligte Fachrollen | Privacy Engineer, QA/Test Engineer, Software-Architekt |
| Annahme durch | Chefarchitekt/PO am Phasentor; kein Entscheid des Auftraggebers nötig (die Spezifikation behält ihm hier nichts vor) |

## Kontext

Die Spezifikation verlangt Beobachtbarkeit und verbietet zugleich jeden Inhalt darin:

| Stelle | Aussage |
|---|---|
| Leitplanken | keine Rohtexte in Logs, Traces, Fehlern, Analytics, Caches oder Supporttools; keine ungeprüfte Telemetrie |
| §02 Stack | «OpenTelemetry nur mit Metadaten-Allowlist» |
| §04 Audit und Fehler | Allowlist `request_id`, `tenant_id`, pseudonymer `actor_id`, Zeit, `policy_version`, `action`, Kategorienzählung, `route`, `status`, `latency`, Tokens/Kosten; keine Treffertexte, Prompt-Hashes, Header, Querystrings, Stacktraces mit Payload |
| §05 Retention | Request- und Admin-Audit 90 Tage; Rohprompt, Antwort, Mapping 0 Tage |
| §08 Beobachtbarkeit | Metadaten-Metriken, Labels begrenzen, «Trace baggage/HTTP auto-instrumentation prüfen», Alarme |
| §10 | T08 Canary in Logs, Traces, DB, Crash-Pfad; T19 Canaries an Inferenzserver und Observability |

Im Repository liegen dazu ausgearbeitete Feinkonzepte: `docs/design/observability/audit-ereignisse.md` mit `audit-event.schema.json`, `log-regeln-und-schwaerzungsfilter.md`, `metrik-katalog.md` und die Kanarien-Suite `docs/quality/suiten/kanarien-lecktests.md`. Offen und widersprüchlich sind: ob überhaupt Traces exportiert werden, das Format der `request_id`, der Ort der Zähler im Demo, die Typliste der Kategorien und die Aufbewahrung ausserhalb des Audits. Entschieden werden muss jetzt, weil der Demo-Schnitt D1 nach Gate 1 Logs, Protokoll und Nutzungszahlen umsetzt (Charter §13).

Dieser ADR legt die Architektur fest und verweist für Feldlisten auf die genannten Dokumente. Er wiederholt sie nicht.

Annahmen:

- **ANNAHME A1:** Betriebslogs sind kein Nachweisspeicher. Fail closed hängt allein am Audit (INV-33); ein Verlust im Log- oder Metrikkanal sperrt keine Anfrage (`log-regeln-und-schwaerzungsfilter.md` Grundsatz 6).
- **ANNAHME A2:** Mengengerüst für die Kostenschätzung: 10'000 Anfragen pro Tag und Instanz. Nicht gemessen.

## Entscheidungstreiber

1. Leitplanke 3 und INV-13/INV-14: Kein Signal trägt Inhalt oder einen aus Inhalt abgeleiteten Wert, auch keinen Hash.
2. Kontrolle am Entstehungsort: Was den Prozess verlässt, ist bereits gefiltert. Ein nachgelagerter Filter ist zweite Linie, nicht erste.
3. Nachweisbarkeit: Jede Regel ist durch Kanarientests mit Positivkontrolle prüfbar (T08, T19, ADR-020).
4. Keine externe Telemetrie (Leitplanke 2, P09, INV-19); On-Prem offline betreibbar (§08 Variante B).
5. Diagnosefähigkeit im Betrieb trotz fehlender Inhalte.
6. Machbar im D1 bis 15.12.2026 abends; umkehrbar.
7. Speicher- und Betriebsaufwand.

## Optionen

### Option A: Strukturierte Logs mit Erlaubnisliste und Schwärzungsfilter, Metriken mit Label-Register, Audit-Tabelle, kein Trace-Export

Ein typisierter Event-Logger schreibt nur Felder aus einer Erlaubnisliste; ein unabhängiger Schwärzungsfilter prüft die serialisierte Zeile und verwirft sie bei Treffer. Metriken entstehen nur aus Enum-Labels. Das Audit in der Datenbank ist der Nachweis je Anfrage. Korrelation über `request_id`. Es wird kein Tracer-Provider konfiguriert; die eingebaute Telemetrie von FastAPI ist abgeschaltet.

### Option B: OpenTelemetry mit Auto-Instrumentierung und Filter im Collector

Instrumentierung für ASGI/FastAPI, HTTP-Client und SQLAlchemy erzeugt Spans und Logs automatisch. Ein interner Collector entfernt unerwünschte Attribute. Geringer Eigenaufwand, viel Diagnose. Die Rohdaten verlassen den Prozess aber ungefiltert, und welche Attribute entstehen, bestimmt die jeweilige Bibliotheksversion.

### Option C: Ausschliesslich Audit-Tabelle, keine weitere Telemetrie

Nur `request_events` und `admin_events`. Keine Betriebslogs ausser Start und Absturz, keine Metriken. Kleinste Angriffsfläche.

### Option D: Externe Observability-SaaS (Logs, Traces, Fehlerreporting)

SDK eines Drittanbieters mit dessen Schwärzungsfunktionen, Dashboards und Alarmen. Geringer Betriebsaufwand für das Team.

### Option E: OpenTelemetry mit manuellen Spans und Attribut-Erlaubnisliste

Manuelle Spans je Pipeline-Stufe, ein Span-Prozessor verwirft alle Attribute ausserhalb einer Erlaubnisliste und reduziert Exceptions auf den Typ, Export nur an einen internen Collector, keine Propagation. Entspricht `architekturvalidierung.md` Abschnitt 7.4 Lage 5. Bringt Stufenzeiten je Anfrage, die Metriken nur als Verteilung zeigen.

### Risiken durch Auto-Instrumentierung und Trace-Baggage

| Nr. | Mechanismus | Risiko | Beleg |
|---|---|---|---|
| R-1 | ASGI-Instrumentierung | Span-Attribut mit vollständiger URL inklusive Querystring; geschwärzt wird nur eine feste Liste von Parameternamen | threat-model.md Q-07, LP-06 |
| R-2 | Header-Erfassung per Umgebungsvariable | `Authorization`, Cookies und Fremdheader landen als Attribute, sobald jemand die Variable setzt | Q-07 |
| R-3 | `record_exception` des SDK | schreibt `str(exception)` und den formatierten Stacktrace als Span-Ereignis | Q-08 |
| R-4 | SQLAlchemy-Instrumentierung | Statement-Attribute, SQL-Commenter | Q-09 |
| R-5 | eingebaute Telemetrie von FastAPI | aktiv, sobald ein globaler Provider gesetzt ist; Logs mit Exception-Meldung und Stacktrace; Rohbody bei Validierungsfehlern für Prozessoren verfügbar; Spans mit `url.query` | `fastapi-starlette-pydantic.md` Δ2, F-09 |
| R-6 | HTTP-Client-Instrumentierung | fügt `traceparent` und `baggage` in Anfragen an KI-Anbieter ein; verknüpfbare Kennung beim Dritten | Adapter-Spezifikationen (Anthropic, OpenAI-kompatibel) |
| R-7 | Baggage vom Client | eingehende `baggage`-Kopfzeile ist freier Clienttext; wird mit dem Kontext weitergereicht und kann von Prozessoren als Attribut übernommen werden | W3C-Baggage-Verhalten der Prozessoren: **UNVERIFIZIERT (Modellwissen)** |
| R-8 | Exemplars | hängen Trace- oder Anfrage-Kennungen an Histogrammwerte, am Label-Register vorbei | `metrik-katalog.md` MK-04 |
| R-9 | Filter erst im Collector (Option B) | Inhalt ist bereits über das Netz gegangen; Parserfehler des Collectors können die Rohzeile in dessen eigenes Log schreiben | `log-regeln-und-schwaerzungsfilter.md` Q-10 |

## Trade-offs

| Kriterium | A Logs + Metriken + Audit | B OTel auto | C nur Audit | D SaaS | E OTel manuell |
|---|---|---|---|---|---|
| Invarianten (INV-13, INV-14) | erfüllt, zwei Linien | verletzt ohne vollständige Abschaltung von R-1 bis R-7 | erfüllt | verletzt (INV-19, Leitplanke 2) | erfüllbar, ein Prozessor als einzige Linie |
| Kontrolle am Entstehungsort | ja | nein | ja | nein | ja |
| Datenschutz | Logs mit `tenant_id`, Metriken ohne | Inhalte möglich | minimal | Drittland- und Subprozessorfrage | wie A |
| Diagnose ohne Inhalte | mittel: Ereignis, Phase, Fehlerklasse, Stufenzeit als Verteilung | hoch, aber mit Inhalt | gering: keine Latenz, keine Alarme ausser über DB | hoch | hoch: Stufenzeit je Anfrage |
| Nachweis per Kanarien | Senken SK-01, SK-02, SK-07 | viele bibliotheksabhängige Senken | SK-04 | ausserhalb der eigenen Kontrolle (SK-19) | zusätzlich SK-06 |
| On-Prem offline | ja | ja, mit Collector | ja | nein | ja, mit Collector |
| Aufwand D1 | gering bis mittel | gering | sehr gering | gering | mittel |
| Umkehrbarkeit | hoch; E später ergänzbar | gering, Abhängigkeit von Bibliotheksverhalten | hoch | gering (Vertrag, Datenexport) | hoch |

A erfüllt alle Invarianten mit zwei unabhängigen Linien und ist im D1 umsetzbar. B bringt keine Diagnose, die nicht auch mit Inhaltsrisiko erkauft ist; die Abschaltung aller Mechanismen R-1 bis R-7 ergäbe faktisch E. C widerspricht §08 (Metriken, Alarme bei Ausfall Privacy Engine und Audit) und macht den Ausfall des Audits unsichtbar, weil der Alarm nicht an der Datenbank hängen darf (`audit-ereignisse.md` Regel 23). D verstösst gegen Leitplanke 2, P09 und INV-19. E ist sicher umsetzbar, aber für einen Monolithen ohne Dienstgrenzen (ADR-001) im MVP nicht nötig.

## Entscheid

**Option A für D1 und MVP. Option E ist eine zulässige Ausbaustufe mit eigenem Nachweis (Regel E5.7). Option B und D sind verworfen. Option C ist als alleinige Lösung verworfen; das Audit bleibt Bestandteil von A.**

### E1 Signalarten

| Signal | Zweck | Erlaubnisliste (massgeblich) | Speicher | Aufbewahrung | Demo D1 |
|---|---|---|---|---|---|
| Audit | Nachweis je Anfrage, Rekonstruktion, Kundenansicht «Protokoll» | `audit-event.schema.json` | `request_events` | 90 Tage (§05), konfigurierbar | SQLite, kein Löschjob (Charter §13); Daten enden mit Zurücksetzen des Demos |
| Admin- und Plattformereignisse, Audit-Lesezugriffe | Nachweis von Mutationen und Audit-Zugriffen (§04) | Datenmodell `admin_events` (`safe_metadata` typisiert, LP-15) | `admin_events` | 90 Tage (§05) | Mutationen ja; Lesezugriffe offen (OP-6) |
| Betriebslog | Diagnose, Alarmquelle ohne DB | `log-regeln-und-schwaerzungsfilter.md` Abschnitt 4 (F01 bis F34) und Ereigniskatalog Abschnitt 5 | Log-Speicher nach Filter-Instanz B | 30 Tage (**Annahme**, Infrastrukturplanung 11.3); Laufzeit-Log vor Instanz B höchstens 24 h (**Annahme**, Q-7) | Standardausgabe, Filter-Instanz A |
| Metriken | Betrieb, Alarme, Kapazität | `metrik-katalog.md` Abschnitte 2 bis 5 und 9 | interne Zeitreihendatenbank | 30 Tage (**Annahme**, OP-2) | Teilmenge Abschnitt 12 im Prozess, `/metrics` nur `127.0.0.1` |
| Traces | – | keine im MVP | – | – | keine |
| Fehlerantworten | Rückmeldung an Client | `docs/design/api/fehlerkatalog.md` | nicht gespeichert | – | wie MVP |

### E2 Erlaubnislisten: Verweis statt Duplikat

1. Die drei Dokumente aus E1 (Audit-Schema, Log-Feldliste, Metrik-Katalog) sind die einzigen Erlaubnislisten. Ein Feld, Label oder Labelwert ausserhalb davon existiert nicht.
2. Jede Erweiterung ist ein Pull Request mit Security-Review (Review-Check C-05, INV-34) und erhöht die jeweilige `schema_version` bzw. ändert den Katalog. Ein Schalter, der eine Liste zur Laufzeit erweitert oder abschaltet, ist verboten (LR-03).
3. Die Listen sind abgestuft: Das Audit ist die Obergrenze (§04). Logs führen keine Akteur-Kennung, keine Zählwerte und keine Token- oder Kostenwerte. Metriken führen zusätzlich weder `tenant_id` noch `request_id` (Infrastrukturplanung 11.1, `metrik-katalog.md` Abschnitt 6, Option C).
4. Schema, DB-CHECKs, Pydantic-Modelle und die Schlüsselliste des Schwärzungsfilters werden aus diesen Quellen erzeugt oder im Build gegen sie verglichen (AK-16, MK-06).

### E3 Verbote (gelten für Audit, Logs, Metriken, Traces, Fehlerantworten, Alarmtexte)

| Nr. | Verboten | Auch nicht als |
|---|---|---|
| V-01 | Rohtext: Prompt, Verlauf, Systemvorlage, Modellantwort, Antwort des Klassifizierers | Ausschnitt, Kürzung, Vorschau, Länge je Feld oder Treffer |
| V-02 | Treffertext, Platzhalter-Zeichenfolge (`[PERSON_1]`), Zuordnung Platzhalter zu Wert | Position, Offset, Konfidenz je Treffer |
| V-03 | Prompt-, Antwort- oder Treffer-Hash | Prüfsumme, HMAC, Fingerabdruck, Bloom-Filter |
| V-04 | Header, einschliesslich `Authorization`, `Cookie`, `User-Agent`, `traceparent`, `baggage`, vom Client gesendete `X-Request-Id` | Präfix oder Länge eines Tokens |
| V-05 | Querystring und konkreter Pfad | Pfad mit Ressourcen-ID (nur Routen-Vorlage, F11) |
| V-06 | Stacktrace mit Payload: `str(exc)`, `repr(exc)`, `exc.args`, lokale Variablen, Quelltextzeile, Dateipfad | Span-Ereignis `exception.message` oder `exception.stacktrace` |
| V-07 | Fehlertext oder Body eines KI-Anbieters, Datenbank-Fehlerdetail mit Werten | übersetzte oder gekürzte Fassung |
| V-08 | Secrets, API-Schlüssel, Anbieterschlüssel, Pepper | Schlüsselpräfix in Logs und Metriken |
| V-09 | Client-IP (bis GAP-INF-17 entschieden ist) | gekürzte IP |
| V-10 | `actor_ref` ausserhalb des Audits; `tenant_id`, `request_id`, Trace-Kennungen in Metriken | Exemplar, gehashte Mandantenkennung |
| V-11 | vom Client gewählter Modellname, Modell-Alias, Policy- oder Teamname als Label | – |
| V-12 | jede freie Zeichenkette | Meldungsfeld, Beschreibung, `safe_metadata` als Dict |

Erlaubt bleibt die Länge des gesamten Request-Bodys in Bytes (F15), weil sie ohne Inhalt der Felder entsteht und für Limits nötig ist (LR-16).

### E4 Fehlerpfade und Ausnahmen

1. **Keine Payload in Exceptions.** Domänen-Exceptions tragen einen Code aus dem Fehlerkatalog und keine dynamische Meldung. Lint verbietet f-Strings, Verkettung und Formatierung in `raise` und in Log-Aufrufen (LR-09).
2. Rohtext wird in Typen gehalten, deren `__str__` und `__repr__` maskieren (`architekturvalidierung.md` 7.3). Damit enthält auch eine versehentlich formatierte Exception keinen Wert.
3. Von einer Exception werden nur `exc_type`, `exc_chain` und Rahmen `Modul:Funktion:Zeile` erfasst (LR-05, LR-06). `logger.exception()` und `exc_info=True` sind verboten (LR-07).
4. `sys.excepthook`, `threading.excepthook`, `sys.unraisablehook`, der asyncio-Handler und `warnings.showwarning` gehen auf die Exception-Brücke (LR-08).
5. Validierungsfehler: nur Anzahl und Fehlertyp; `loc`, `msg`, `input`, `ctx`, `exc.body` werden nie gelesen (LR-10 bis LR-12). `loc` ist verboten, weil ein Client darüber beliebigen Text als Schlüsselnamen setzen kann (Beobachtung in `log-regeln-und-schwaerzungsfilter.md` 6.3).
6. Fehlerbody eines Anbieters wird nicht gelesen, um ihn zu loggen; Abbildung auf `provider_outcome` und `reason_code` (LR-21, LP-16).
7. `debug=False`, kein Traceback in Antworten, keine Core-Dumps (LP-03, LP-09); der Start-Selbsttest bricht sonst ab (INV-16).
8. Fehlerantworten nur aus dem Fehlerkatalog (INV-15).

Wirkung eines Fehlers im Beobachtbarkeitspfad auf die Anfrage:

| Fehler | Anfrage | Sichtbar über |
|---|---|---|
| Audit `egress_authorized` nicht bestätigt | kein Egress, Fehlerantwort (T03) | Log `audit.write_failed`, M37 |
| Audit `completed` nach Versand nicht bestätigt | Antwort verworfen (T14) | M37, M39, Alarm höchster Stufe |
| Log-Feld ungültig oder unbekannt | läuft weiter; Feld verworfen | M43, `log.field_dropped` |
| Schwärzungsfilter trifft oder wirft | läuft weiter; Zeile verworfen | M44 bis M46, konstante Zeile `log.filter_error` |
| Metrik-Labelwert ausserhalb Register | läuft weiter; Wert wird `other` | M47 |
| Log-Speicher oder Weiterleitung ausgefallen | läuft weiter | Totmann-Alarm (SF-11) |

### E5 Tracing, Propagation, Auto-Instrumentierung

1. Kein Tracer- und kein Logger-Provider von OpenTelemetry wird gesetzt; kein OTLP-Exporter im D1 und MVP.
2. FastAPI-Telemetrie explizit aus: `telemetry` mit `tracing`, `metrics`, `logs`, `operation_spans`, `auto_configure` auf `False` (R-07 in `fastapi-starlette-pydantic.md`). Grund: `opentelemetry-api` ist direkte Abhängigkeit von FastAPI (`tech-stack-und-lizenzen.md` B-07).
3. Auto-Instrumentierung für HTTP-Server, HTTP-Client und Datenbank ist dauerhaft ausgeschlossen, auch in Option E.
4. Eingehende `traceparent`- und `baggage`-Kopfzeilen werden verworfen; jede Anfrage beginnt ohne fremden Kontext (LP-06). Die Baggage-API wird nicht verwendet.
5. Ausgehend setzen Adapter keine Trace-Kopfzeilen; sie bauen Kopfzeilen neu auf (Adapter-Spezifikationen, ADR-018).
6. Start-Selbsttest: Umgebungsvariablen mit Präfix `OTEL_` und `FASTAPI_OTEL_AUTO_CONFIGURE` verhindern den Start, ausser einer leeren Erlaubnisliste. Ebenso `OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_*` (R-2).
7. Option E darf erst aktiviert werden, wenn (a) die Span-Attribut-Erlaubnisliste als Teil des Metrik-Katalogs oder als eigenes Dokument vorliegt, (b) `record_exception` nicht aufgerufen und Exception-Ereignisse auf den Typ reduziert werden, (c) Senke SK-06 im PR-Gate null Funde zeigt und (d) dieser ADR um einen Nachtrag ergänzt ist.

### E6 Korrelation über die `request_id`

1. Intern und im Audit: UUID (Schema). Nach aussen (Header `X-Request-Id`, `error.request_id`, Log-Feld F09): `req_` plus die 32 Hex-Zeichen derselben UUID in Kleinschreibung. Die Abbildung ist umkehrbar; Log und Audit lassen sich ohne Zusatztabelle korrelieren.
2. Geprüft (15.12.2026, Python 3.13.18, nur Standardbibliothek, synthetische UUID `00000000-0000-4000-8000-000000000101`): `python3 -I -c "… ext='req_'+u.hex …"` ergab `req_00000000000040008000000000000101` mit 36 Zeichen; Muster Log F09 `^req_[A-Za-z0-9]{16,32}$`: passt; Muster API `^req_[A-Za-z0-9]{1,40}$`: passt; Rückumwandlung ergibt eine UUID nach Audit-Schema; Hin- und Rückweg identisch.
3. Änderungsvorschlag: F09 und API-Muster auf `^req_[0-9a-f]{32}$` verengen. Das Beispiel `req_example` aus §06 bleibt reine Illustration.

### E7 Abgrenzung Demo D1 und MVP

| Element | Demo D1 | MVP |
|---|---|---|
| Event-Logger, Linie 1, Exception-Brücke, Lint | ja (`log-regeln-und-schwaerzungsfilter.md` §11 Nr. 1) | ja |
| Schwärzungsfilter | Instanz A | Instanz A und B |
| Metriken | Teilmenge `metrik-katalog.md` §12, `/metrics` nur `127.0.0.1` | Katalog vollständig, Scrape nur aus Management-Zone |
| Zähler für stille Fehler | in der Übersicht der Oberfläche, serverseitig gelesen, nur für den angemeldeten Administrator; nicht in `/health/*` | Alarmkatalog |
| Audit | SQLite, ADR-006 D1-Spalte | PostgreSQL, ADR-006 E1 bis E6 |
| Traces | keine | keine (E nur nach E5.7) |
| Selbsttest E5.6, `debug=False`, Access-Log des ASGI-Servers aus | ja | ja |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| T08 Kanarien über SK-01, SK-02, SK-03, SK-04, SK-07, SK-09, SK-11 (D1-Zuschnitt `kanarien-lecktests.md` §12) | null Funde, Positivkontrolle je Senke gefunden; Merge-Schranke gemäss ADR-020 | QA/Test Engineer | D1-13, QA-01 | offen |
| T19 Kanarien SK-16 bis SK-18 | null Funde in Logs, Dateisystem, Metriken des Inferenzdienstes | Local-AI/ML Engineer | PRIV-01, SECX-13 | offen |
| SK-06 ohne Trace-Export | kein Tracer-Provider gesetzt, keine Verbindung zu einem OTLP-Ziel während des Kanarienlaufs | QA/Test Engineer | QA-01 | offen |
| AK-01, AK-05, AK-08, AK-09, AK-11, AK-13, AK-19 (`log-regeln…` §11 Nr. 4) | automatisiert in CI grün | Security Engineer | SECX-02, SECX-03 | offen |
| Metrik-Prüfungen P1 bis P5 (`metrik-katalog.md` §14) | Kardinalität ≤ 2'500, kein verbotenes Label, kein Exemplar | DevOps/Platform Engineer | INFRA-10 | offen |
| Selbsttest E5.6 und INV-16 | Start bricht mit gesetzter `OTEL_*`-Variable, `DEBUG` oder `debug=True` ab | Security Engineer | SECX-02 | offen |
| T03, T14 | siehe ADR-006 | QA/Test Engineer | AUD-01 | offen |
| Abbildung `request_id` (E6) | Hin- und Rückweg, drei Muster | Chefarchitekt | ARCH-01 | erfüllt am 15.12.2026 (Einzelprüfung, kein Produktcode) |

Grenze: Kanarien belegen die Abwesenheit nur für eingespeiste Pfade, registrierte Senken und gesuchte Kodierungen (`log-regeln…` §10). Widerlegt wäre der Entscheid, wenn ein Kanarienfund in einer Senke auftritt, der sich nicht durch eine Regel der ersten Linie beheben lässt, oder wenn die Fehlersuche im Pilot ohne Stufenzeiten je Anfrage nachweislich scheitert (dann E nach E5.7).

## Verträglichkeit mit anderen ADRs

| ADR | Verhältnis |
|---|---|
| ADR-001 Monolith | ein Prozess, keine Dienstgrenzen; verteiltes Tracing nicht nötig |
| ADR-005 RLS, DB-Rollen | Audit über eigenen Pool und Schreibrolle; Pool-Label `pool` in Metriken |
| ADR-006 Auditintegrität | verträglich: dieser ADR fügt dem Audit kein Feld hinzu; Alarm ohne DB-Abhängigkeit über Log und M37 (ADR-006 E2 Regel 7); Digests nur über Metadaten (E6 dort). Abweichung: ADR-006 D1-Tabelle nennt «Zähler in Health/Übersicht»; hier nur Übersicht (W3) |
| ADR-013 Ereignismodell (Kandidat) | Metrik-Label `event_type` deckt beide Varianten |
| ADR-014 Toolchain | Ruff `banned-api` und import-linter IR-09 setzen LR-07, LR-09, LR-20 durch |
| ADR-016 Sprachen | Sprache ist kein Label (`metrik-katalog.md` §5); unbekannte Sprache erscheint nur als `reason_code=language_unsupported` |
| ADR-017 Antwortfilter | verträglich mit Regel 2 dort (keine Platzhalter-Zeichenfolgen, nur Zählwerte); die dort genannten Felder fehlen in den Erlaubnislisten (W5) |
| ADR-008 Offline-Deployment | Diagnosepaket nur mit Allowlist und ohne Logs mit Inhalt (OPS-OFF-12) entspricht E2 und E3; keine externe Telemetrie |
| ADR-018 Routing | verträglich: keine Telemetrie im Adapter (P-15 dort), `adapter_type` und `provider_outcome` als Labels, keine Aliase, Routen-IDs oder Regionen als Label, kein Fallback und daher keine Fallback-Metrik, keine Trace-Kopfzeilen zum Anbieter (E5.5). Abweichungen: R-18-14 verlangt `provider_dispatched: true` im Audit (W5) und den neuen `reason_code` `region_mismatch` (ÄV-18-02 dort), der nach E2.2 eine Schemaänderung ist; Adapter-Namen weichen vom Label-Register ab (W9) |
| ADR-020 Testarchitektur | Kanarien-Lecktests über die Senken aus «Validierung» als Merge-Schranke; Fake Provider liefert Fehlerbodys mit Kanarie (AK-22) |

ADR-020 lag beim Verfassen noch nicht vor; die Zeile beruht auf seinem Thema laut Teilbereichsdefinition und auf ADR-017 Abschnitt «Verträglichkeit».

## Widersprüche zu vorhandenen Konzeptdokumenten und Änderungsvorschläge

| Nr. | Dokument | Widerspruch | Auflösung durch diesen ADR |
|---|---|---|---|
| W1 | `infrastrukturplanung.md` 11.1 gegenüber `architekturvalidierung.md` 7.4 Lage 5 und AE-13, `tech-stack-und-lizenzen.md` (OTLP-Exporter), `kanarien-lecktests.md` SK-06 (Collector-Export in CI-S3), SEC-015 | 11.1: kein Trace-Export im MVP; die anderen setzen manuelle Spans und einen Collector voraus | kein Export (E5.1); 7.4 Lage 5 wird Ausbaustufe E; SK-06 prüft bis dahin die Abwesenheit. SEC-015 bleibt erfüllt, weil keine OpenTelemetry-Daten entstehen |
| W2 | `audit-event.schema.json` (UUID), `log-regeln…` F09 (`^req_[A-Za-z0-9]{16,32}$`), `api-vertrag.md` und `fehlerkatalog.md` (`^req_[A-Za-z0-9]{1,40}$`, «identisch mit der Request-ID im Audit») | drei Formate; «identisch» trifft nicht zu (`audit-ereignisse.md` OP-5) | Abbildung E6 |
| W3 | `log-regeln…` §11 Nr. 1 und ADR-006 D1-Tabelle (Zähler im Health-Endpunkt) gegenüber `metrik-katalog.md` MK-08 und §06 (Health ohne Konfigdetails) | Ort der Zähler im D1 | E7: Übersicht, nicht `/health/*` |
| W4 | `audit-event.schema.json` und `metrik-katalog.md` Label `category` gegenüber `canary-vectors.jsonl` und D1-Richtlinienschema v2 | Schema kennt `CARD`, aber weder `PAYMENT_CARD` noch `IP_ADDRESS`; die Testvektoren nutzen `PAYMENT_CARD` und `IP_ADDRESS`; D1 erkennt IP-Adressen | Änderungsvorschlag: eine Typliste als einzige Quelle (OP-1); bis dahin kann D1 IP-Treffer nicht schemakonform zählen |
| W5 | ADR-017, Zeile ADR-019 der Verträglichkeitstabelle und «Auswirkungen auf Sicherheit und Datenschutz» Nr. 4; ADR-018 R-18-14 | verlangt `placeholders_unknown`, `placeholders_inbound`, `provider_dispatched`, `output.decision`, `stage`, `reason` in der Erlaubnisliste; Audit-Schema (`additionalProperties=false`), Log-Liste und Metrik-Katalog enthalten sie nicht | `provider_dispatched` wird nicht gespeichert, sondern abgeleitet: Versand erfolgt, wenn `egress_authorized` existiert und `status` in `succeeded`, `blocked_output`, `provider_error`, `provider_timeout` liegt. `output.decision` entspricht `status` plus `output_category_counts`; `stage`/`reason` entsprechen F16 und `reason_code`. Platzhalter-Zählungen als Metrikzähler (Katalogänderung), nicht im Audit (OP-3) |
| W6 | `log-regeln…` F16 `phase` (9 Werte) gegenüber `metrik-katalog.md` Label `stage` (13 Werte) | zwei Wertelisten für denselben Begriff | Änderungsvorschlag: F16 als Gruppierung von `stage` mit fester Zuordnungstabelle in SECX-02 |
| W7 | Aufgabe und §05 (90 Tage) gegenüber `infrastrukturplanung.md` 11.3 (Logs 30 Tage, Annahme), `log-regeln…` Q-7 (24 h), `dateninventar.md` DI-80, DI-84 («nicht festgelegt», GAP-DATA-20), `metrik-katalog.md` (Aufbewahrung ausgeklammert) | §05 regelt nur Audit; für Logs, Metriken und Traces fehlt eine Festlegung | E1 setzt Werte als Annahme; Bestätigung OP-2 |
| W8 | `infrastrukturplanung.md` 11.4 | Alarmbedingungen nutzen alte Labels (`stage="end"`); das in mehreren Dokumenten genannte Dokument zu Alarmregeln fehlt | Alarmregeln auf M37 (`event_type`, `error_kind`) umstellen; Dokument nachliefern (Backlog) |
| W9 | ADR-018 (Adapter `demo_offline`, `google_gemini`, `openai_compatible` mit Profilen) gegenüber `metrik-katalog.md` Label `adapter_type` (`demo`, `gemini`, `openai_compatible_external`, `openai_compatible_local`) und Log-Feld F20 | zwei Namenslisten für dieselben Adapter | Änderungsvorschlag: das Adapter-Register im Code (ADR-018) ist die einzige Quelle; Katalog und F20 übernehmen dessen Werte (`metrik-katalog.md` OP-4) |

## Konsequenzen

**Positiv:** Ein Weg je Signal, am Entstehungsort gefiltert, mit zweiter Linie. Keine Abhängigkeit vom Attributverhalten fremder Instrumentierungen. Gleicher Code für SaaS, On-Prem offline und D1. Jede Regel ist durch einen benannten Kanarientest belegt.

**Negativ und Restrisiken:**

- Fehlersuche ohne Inhalte: Eine Fehlerkennung oder ein Fehltreffer im Betrieb lässt sich nicht aus Logs nachvollziehen. Reproduktion nur mit synthetischem Text über `POST /api/v1/privacy/preview` oder durch den Kunden selbst. Support erhält `request_id`, Phase, Fehlerklasse und Zählwerte, nie den Text.
- Ohne `loc` in Validierungsfehlern erfahren Entwickler nur Fehlertypen; die Client-Dokumentation muss das Schema genau beschreiben.
- Ohne Traces gibt es Stufenzeiten nur als Verteilung (M11), nicht je Anfrage.
- Der Schwärzungsfilter ist eine Formprüfung; Namen und Fliesstext ohne Leerzeichen erkennt er nicht. Die erste Linie bleibt massgeblich.
- Zählwerte im Audit bleiben Metadaten mit möglichem Personenbezug (`audit-ereignisse.md` Regel 16, OP-7 dort).
- Eine neue Bibliotheksversion kann Log- oder Telemetrieverhalten ändern (RISK-SEC-11); begrenzt durch Kanarien-Regression und Selbsttest E5.6.

**Folgearbeiten:** SECX-02, SECX-03 und INFRA-10 gemäss den Feinkonzepten; Selbsttest E5.6; FastAPI-Telemetrie-Konfiguration E5.2; Änderungsvorschläge W2, W4, W5, W6, W9 in Schema, Log-Liste, API-Vertrag und Katalog; Alarmregel-Dokument (W8).

**Auswirkungen auf Sicherheit und Datenschutz:** kein neuer Datenfluss. Der Fluss Gateway → Observability (TB-09) wird auf Logs und Metriken ohne Inhalte beschränkt; ein Trace-Fluss entfällt im MVP.

### Betriebs- und Kostenfolgen (qualitativ, ohne Preise)

Speicherbedarf als grobe Schätzung mit ANNAHME A2 und den genannten Zeilengrössen, berechnet mit `python3 -I -c` (15.12.2026); Zeilengrössen und Kompression nicht gemessen:

| Signal | Rechnung | Ergebnis |
|---|---|---|
| Audit, 3 Ereignisse je Anfrage (ADR-013 Variante a) | 10'000 × 3 × 90 Tage = 2'700'000 Zeilen × 600 Byte (**Annahme**, inkl. Index) | ca. 1.6 GB |
| Audit, 2 Ereignisse (Variante b, D1) | 1'800'000 Zeilen × 600 Byte | ca. 1.1 GB |
| Betriebslog | 10'000 × 5 Zeilen × 30 Tage × 400 Byte (**Annahme**; Obergrenze 2'048 Byte) | ca. 0.6 GB |
| Metriken | 2'241 Reihen × 5'760 Proben pro Tag (15-s-Intervall) × 30 Tage × 1.5 Byte je Probe (**UNVERIFIZIERT (Modellwissen)**) | ca. 0.6 GB |

| Bereich | Folge |
|---|---|
| Speicher | wächst linear mit Anfragen (Audit, Logs), nicht mit Textlänge; Metriken unabhängig von Anfragen und Mandanten |
| Betrieb | Zeitreihendatenbank, Log-Weiterleitung mit Filter-Instanz B und Log-Speicher sind eigene Komponenten mit Updates und Kanarienprüfung (INFRA-10) |
| Fehlersuche | höherer Personalaufwand je Vorfall, weil Reproduktion synthetisch erfolgt |
| Aufbewahrung | Audit 90 Tage (§05); Logs und Metriken 30 Tage als Annahme; kürzere Fristen senken Speicher, längere verlangen Datenschutzbewertung |
| On-Prem | Kunde betreibt Log-Speicher und Zeitreihendatenbank selbst oder verzichtet auf Instanz B (dann nur Laufzeit-Log mit 24 h) |
| Kosten im Detail | siehe internes Dokument, nicht im Repo |

## Quellen

1. Master-Spezifikation v0.2, Leitplanken, §02, §04, §05, §06, §08, §10 (Quelle der Wahrheit).
2. `docs/design/observability/audit-ereignisse.md`, `audit-event.schema.json`, `log-regeln-und-schwaerzungsfilter.md`, `metrik-katalog.md`, `canary-vectors.jsonl`.
3. `docs/quality/suiten/kanarien-lecktests.md`, Abschnitte 5 und 12.
4. `docs/security/threat-model.md` LP-01 bis LP-16 und Abschnitt 15: Q-07 https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/instrumentation/opentelemetry-instrumentation-asgi/src/opentelemetry/instrumentation/asgi/__init__.py, Q-08 https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py, Q-09 https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/instrumentation/opentelemetry-instrumentation-sqlalchemy/src/opentelemetry/instrumentation/sqlalchemy/engine.py; abgerufen 14.12.2026 durch den Security-Track, für diesen ADR nicht erneut geprüft.
5. `docs/research/stack/fastapi-starlette-pydantic.md` Δ2, F-09, R-07 (Quelltext der Wheels fastapi 0.168.1, abgerufen 14.12.2026), für diesen ADR nicht erneut geprüft.
6. `docs/infrastructure/infrastrukturplanung.md` 11.1 bis 11.4; `docs/architecture/architekturvalidierung.md` 7.3, 7.4; `docs/security/sicherheitsinvarianten.md` INV-13 bis INV-19; `docs/security/dateninventar.md` DI-80 bis DI-84.
7. ADR-006, ADR-017; `docs/architecture/api-vertrag.md`; `docs/design/api/fehlerkatalog.md`.
8. Prüfung der `request_id`-Abbildung mit Python 3.13.18, Standardbibliothek, 15.12.2026 (E6).

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Verbindliche Typliste der Kategorien (W4) | a) Liste des Audit-Schemas um `IP_ADDRESS` ergänzen, `PAYMENT_CARD` in den Testvektoren auf `CARD` umbenennen; b) Liste der Policy übernehmen und Schema anpassen | eine Quelle, vor D1-Umsetzung der Zählung; a) als kleinster Eingriff |
| OP-2 | Aufbewahrung Betriebslogs und Metriken (W7) | 7, 30 oder 90 Tage | 30 Tage für beide; Datenschutzbewertung, rechtliche Prüfung erforderlich |
| OP-3 | Platzhalter-Zählungen aus ADR-017 (W5) | a) zwei Metrikzähler ohne Mandant; b) Audit-Felder mit Schema-Version 2 | a) im D1 und MVP; b) nur bei nachgewiesenem Bedarf je Anfrage |
| OP-4 | Ausbaustufe E (manuelle Spans) | a) nie im MVP; b) nach Pilotstart bei Bedarf gemäss E5.7 | b) |
| OP-5 | Client-IP für Auth-Angriffe (GAP-INF-17, `log-regeln…` OP-1) | a) nirgends; b) nur am Ingress, kurz aufbewahrt; c) im Betriebslog | b) nach Datenschutzbewertung; bis dahin V-09 |
| OP-6 | Protokollierung der Audit-Lesezugriffe (§04) im D1 | a) `admin_events` je Abruf der Protokoll-Ansicht; b) erst im MVP | a), ein Insert je Abruf, kein Inhalt |

Kein Punkt verlangt einen Entscheid des Auftraggebers; OP-2 und OP-5 brauchen die Datenschutzbewertung vor dem Pilot.

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| SECX-02 | Event-Logger, Exception-Brücke, Lint, Selbsttest E5.6, FastAPI-Telemetrie aus (E5.2), Zuordnung `phase`/`stage` (W6) | API-01 | AK-01, AK-05, AK-08, AK-09 grün; Start bricht mit `OTEL_*` ab |
| SECX-03 | Schwärzungsfilter Instanz A, Zähler M42 bis M47 | SECX-02 | AK-11, AK-13, AK-19 grün |
| D1-13 | Kanarien-Pflichtfälle über die D1-Senken, SK-06 als Abwesenheitsprüfung | D1-08, D1-10 | Merge-Schranke aktiv (ADR-020) |
| API-01 | `request_id`-Abbildung E6, Muster `^req_[0-9a-f]{32}$` in OpenAPI und F09 | – | Contract-Lint prüft Muster |
| INFRA-10 | Instanz B, Metrik-Relabeling, Aufbewahrung gemäss OP-2, Alarmregel-Dokument mit M37-Labels (W8) | SECX-03, OP-2 | AK-15, AK-17, P1 bis P5 grün |
| POL-01 / AUD-01 | einheitliche Typliste der Kategorien (OP-1) in Schema, DB-CHECK, Label-Register, Testvektoren | OP-1 | Schema-Tests und Kanarien-Vektoren konsistent |
