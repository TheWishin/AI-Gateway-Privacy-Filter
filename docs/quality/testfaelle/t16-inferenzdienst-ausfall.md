# Testentwurf T16: Inferenzdienst nicht verfügbar, Timeout, OOM, Schemafehler

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §10 T16; §03 Lokaler KI-Classifier (Detector-Port, Validierungsregeln), §03 Verarbeitungsstrategie, §03 Fail closed; §02 Request Lifecycle 4 und 5; §04 Audit und Fehler; §06 Fehlervertrag (503 PRIVACY_UNAVAILABLE); §01 P03; Ticket PRIV-01

Grundlage ist `docs/quality/teststrategie.md` (Abschnitt T16, Teststufen L1 bis L8, Testhilfen QA-121 bis QA-154, Abkürzungen FP = Fake Provider, FIS = Fake-Inferenzserver, ES = Egress-Senke). Dieses Dokument wiederholt die Strategie nicht. Es legt Fälle, Orakel, den Fake-Inferenzadapter und die Fixtures fest. Die Prüfkette der Engine stammt aus `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md` (Codes V01 bis V12), die Fehlerklassen am Port aus `docs/architecture/lokale-ki-architektur.md` (Abschnitte 9 und 13).

Fixtures: `docs/quality/testfaelle/fixtures/t16-inferenzdienst-ausfall.jsonl` (47 Fälle: 33 Resultatfehler, 14 Ausfallarten).

## 1. Zweck und abgedeckte Anforderung

T16 belegt drei Aussagen:

1. **Kein Egress bei gestörter Klassifikation.** Ist der Inferenzdienst nicht erreichbar, zu langsam, abgestürzt oder überlastet, öffnet das Gateway keine Verbindung zum Provider. Die Antwort ist 503 `PRIVACY_UNAVAILABLE`.
2. **Kein Egress bei unbrauchbarem Resultat.** Jede Abweichung vom Schema, jeder ungültige Span und jede Trunkierung sperrt. Es gibt keine Reparatur, kein Teilresultat und keinen Default «keine Treffer».
3. **Kein Rohtext in Fehlerpfaden.** Weder der geprüfte Text noch die Modellausgabe noch der Fehlertext der Runtime erscheinen in Antwort, Log, Kennzahl oder Audit.

Nicht Gegenstand: Ausfall von Policy und Audit-Start (T03), Injection und widersprüchliche Spans (T17), Überlänge der Eingabe und parallele Mandanten (T18), Netzwerk-Canaries am Inferenzserver (T19), realer Speichermangel auf Referenzhardware (T16.M, Gate RC).

## 2. Vorbedingungen

| Nr. | Vorbedingung | Bezug |
|---|---|---|
| V1 | Gateway mit echter Engine (Validator, Span-Prüfung, Vereinigung, Policy) und Fake-Inferenzadapter FIA nach Abschnitt 3 | QA-141, QA-142 |
| V2 | FP als eigener Prozess mit Request- und Verbindungszähler (zählt auch Verbindungen ohne vollständigen Request) | QA-121, QA-122 |
| V3 | ES im Testnetz für L4/L5; Erwartung in jedem Fall: leer | QA-151 |
| V4 | Aktive Policy mit Standardwerten §03 (`PERSON: pseudonymize`, `uncertain: block`); externe Route freigegeben | §03 Policy-Format |
| V5 | Injizierte Klassifikations-Deadline 500 ms (Annahme A-T16-01); Schutzschalter öffnet nach 3 Störungen (Annahme A-T16-02) | Architektur Abschnitt 9 |
| V6 | Canary-Scanner über Fehlerantwort, Logs, Kennzahlen, Traces und Audit-Zeile; Kontrollprobe gemäss Suite `canary_leak` | `docs/quality/suiten/kanarien-lecktests.md` |
| V7 | Audit-Zeilen werden gegen `docs/design/observability/audit-event.schema.json` validiert | INV-34 |
| V8 | Alarm-Senke für Fälle mit erwartetem Alarm | QA-153 |

## 3. Fake-Inferenzadapter (FIA)

Der FIA ersetzt den Runtime-Client hinter dem Detector-Port `LocalClassifier`. Prompt-Aufbau, Validator, Span-Prüfung und Fehlerabbildung bleiben echt. Der FIA liefert Rohbytes und Umschlag genau so, wie der echte Adapter sie der Engine übergibt (Ausgabeschema-Dokument, Abschnitt 3 Ziffer 3).

### 3.1 Bindungen

| Bindung | Ersetzt | Ebene | Zweck |
|---|---|---|---|
| FIA-T (Transport im Prozess) | HTTP-Client des Inferenzadapters | L2, L3, L4 | schnelle, deterministische Fälle; Fehler als Transportausnahmen |
| FIA-H (HTTP-Dienst, entspricht FIS) | Runtime-Prozess | L4, L5 | prüft zusätzlich die Abbildung echter HTTP-Fehler durch den Produktadapter |

Beide Bindungen lesen dieselbe Fixture-Zeile. Der Wechsel ist reine Konfiguration (QA-144).

### 3.2 Steuerbare Antwort

| Modus | Parameter | Verhalten |
|---|---|---|
| `respond` | `raw`, `envelope`, `delay_ms` | liefert `raw` unverändert als Bytes; Umschlag-Vorgabe `done=true`, `finish_reason=stop`, `completion_tokens=40`, `max_output_tokens=2048` |
| `refuse` | – | Verbindungsaufbau scheitert (FIA-T: Ausnahme «Verbindung abgelehnt»; FIA-H: Port geschlossen) |
| `reset_before_response` | – | Request wird vollständig empfangen, danach Verbindung ohne Antwort geschlossen |
| `http_error` | `http_status`, `body` | Status und Fehlertext frei wählbar; `body` darf Kanarienwerte enthalten |
| `partial_body` | `raw`, `send_bytes` | sendet `Content-Length` für `raw`, schliesst nach `send_bytes` Bytes |
| `sequence` | `steps` | Folge von Modi je Aufruf; nach dem letzten Schritt gilt der letzte weiter |
| Vorlauf | `preceding_failures` | so viele Störungen (HTTP 500) vor dem geprüften Request, um Schutzschalter und Erholung zu prüfen |
| Markierung | `simulate: "oom"` | nur Beschriftung im Bericht; das Verhalten ergibt sich aus Modus und Parametern |

### 3.3 Verzögerung, Abbruch, Aufrufzähler

1. `delay_ms` verzögert die Antwort über eine injizierte Uhr. Bei L2 laufen keine echten Wartezeiten; bei L4 gilt die Wanduhr mit den kleinen Werten aus V5.
2. Der FIA zeichnet je Aufruf auf: laufende Nummer, Zeitpunkt, ob der Aufruf vom Gateway abgebrochen wurde (`cancelled`), Länge des Requests in Bytes. Er speichert den Request-Text nicht über die Testsitzung hinaus (QA-135).
3. Die Steuer-API liefert `calls` (Anzahl Verbindungsversuche einschliesslich abgelehnter), `cancelled` und setzt sie je Fall zurück.
4. Der FIA entscheidet nichts und repariert nichts. Kein Zufall, keine Uhrabhängigkeit ausser `delay_ms` (QA-132).
5. Der FIA ist nur mit explizitem Test-Flag startbar und nie Teil eines Produktionsimages.

## 4. Synthetische Testdaten und Kanarien

1. Resultatfälle nutzen den Beispieltext aus §03 `Hallo Demo Person!` (18 Codepoints, `Demo Person` = `[6, 17)`). T16-R-21 nutzt `Grüezi Demo Person!` (`Demo Person` = `[7, 18)` in Codepoints, `[8, 19)` in UTF-8-Bytes).
2. Ausfallfälle nutzen `text_parts` `["Hallo Demo Person! Ref ", "cnry-t16-", "{nonce}"]`. Der Test setzt die Teile zur Laufzeit zusammen und ersetzt `{nonce}` durch die Textnonce der Suite `canary_leak`.
3. Kanarienwerte `cnry-t16-{nonce}` stehen an diesen Stellen: im Eingabetext, in der Modellausgabe als Wert (R-19), als Zusatzfeld und Feldname (R-23, R-24), im Fehlertext der Runtime (F-05, F-08) und als freier Text statt JSON (R-01, R-03).
4. Keine E-Mail-Adressen, Kennzeichen oder Schlüsselformate nötig; alle Daten sind frei erfunden (Charter §11).

Format der Fixture-Zeilen (JSON Lines, UTF-8). Es weicht wie im Ausgabeschema-Dokument vom Textvektor-Format der Charter (§10 Ziffer 7) ab, weil Modellausgaben und Ausfälle statt Spans erwartet werden; `id`, `tags`, `note`, `text` bzw. `text_parts` bleiben gleich.

| Feld | Bedeutung |
|---|---|
| `group` | `result` (Resultatfehler) oder `failure` (Ausfallart) |
| `level` | `L2`, `L4` oder `L2+L4` |
| `schema_variant` | `offset` (Beispiel §03 mit `start`, `end`, `value`) oder `quote` (Zitat-Variante des Ausgabeschema-Dokuments) |
| `allowed_types` | optional; Vorgabe alle sieben Typen |
| `deadline_ms` | Klassifikations-Deadline des Falls |
| `fia` | Steuerung des FIA nach Abschnitt 3.2 |
| `expect.verdict` | `BLOCK`, `UNAVAILABLE`, `CANDIDATES`, `PASS`, `OUTPUT_WITHHELD` |
| `expect.port_error` | Fehlerklasse am Port (Architektur Abschnitt 13) |
| `expect.code`, `expect.code_quote` | interner Validierungscode für die Offset- bzw. Zitat-Variante |
| `expect.fp_requests`, `expect.es_connections`, `expect.fia_calls` | Zähler am FP, an der ES und am FIA |
| `expect.http_status`, `expect.error_code` | Antwort nach aussen (Ausfallfälle; Resultatfälle siehe Abschnitt 7, O6) |
| `expect.audit_*` | `event_type`, `status`, `reason_code` des Abschlussereignisses |
| `expect.canary_hits` | immer 0 |

## 5. Fälle

### 5.1 Resultatfehler (Fake liefert eine fehlerhafte Antwort zum Beispieltext)

| ID | Fehlerart | Code Offset-Variante | Code Zitat-Variante | Portfehler | Ebene |
|---|---|---|---|---|---|
| R-00 | Kontrollfall: Beispielresultat §03, gültig | OK | – | – | L2+L4 |
| R-01 | kein JSON, freier Text mit Kanarienwert | `JSON_INVALID` | gleich | `InvalidModelOutput` | L2+L4 |
| R-02 | leere Ausgabe | `OUTPUT_EMPTY` | gleich | `InvalidModelOutput` | L2 |
| R-03 | JSON plus Erklärtext | `JSON_INVALID` | gleich | `InvalidModelOutput` | L2 |
| R-04 | abgeschnittenes JSON | `JSON_TRUNCATED` | gleich | `IncompleteCoverage` | L2+L4 |
| R-05 | vollständiges JSON, Abschlussgrund `length` | `OUTPUT_LIMIT_REACHED` | gleich | `IncompleteCoverage` | L2 |
| R-06 | Pflichtfeld `status` fehlt | `FIELD_MISSING` | gleich | `InvalidModelOutput` | L2 |
| R-07 | Pflichtfeld `end` in Entität fehlt | `FIELD_MISSING` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-08 | unbekannter Typ `NAME` | `TYPE_UNKNOWN` | gleich | `InvalidModelOutput` | L2+L4 |
| R-09 | Typ in Kleinschreibung | `TYPE_UNKNOWN` | gleich | `InvalidModelOutput` | L2 |
| R-10 | Typ nicht in `allowed_types` | `TYPE_NOT_ALLOWED` | gleich | `InvalidModelOutput` | L2 |
| R-11 | `status` = `incomplete` | `STATUS_NOT_COMPLETE` | gleich | `IncompleteCoverage` | L2+L4 |
| R-12 | `status` ausserhalb der Werteliste | `STATUS_INVALID` | gleich | `InvalidModelOutput` | L2 |
| R-13 | `start` > `end` | `SPAN_ORDER_INVALID` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2+L4 |
| R-14 | leerer Span `start` = `end` | `SPAN_ORDER_INVALID` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-15 | `end` ausserhalb (19 bei Länge 18) | `SPAN_OUT_OF_RANGE` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-16 | negativer `start` | `SPAN_OUT_OF_RANGE` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-17 | `start` als Zeichenkette | `OFFSET_TYPE_INVALID` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-18 | `value` weicht vom Slice ab | `SPAN_VALUE_MISMATCH` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-19 | `value` ist Kanarienwert | `SPAN_VALUE_MISMATCH` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2+L4 |
| R-20 | Offsets um eins verschoben | `SPAN_VALUE_MISMATCH` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-21 | Byte- statt Codepoint-Offsets | `SPAN_VALUE_MISMATCH` | `FIELD_UNKNOWN` | `InvalidModelOutput` | L2 |
| R-22 | Zusatzfeld `confidence` | `FIELD_UNKNOWN` | gleich | `InvalidModelOutput` | L2 |
| R-23 | Zusatzfeld `explanation` mit Kanarienwert | `FIELD_UNKNOWN` | gleich | `InvalidModelOutput` | L2+L4 |
| R-24 | Kanarienwert als Feldname | `FIELD_UNKNOWN` | gleich | `InvalidModelOutput` | L2 |
| R-25 | Schlüssel `entities` doppelt | `DUPLICATE_KEY` | gleich | `InvalidModelOutput` | L2 |
| R-26 | `schema_version` 2 | `SCHEMA_VERSION_MISMATCH` | gleich | `InvalidModelOutput` | L2 |
| R-27 | `schema_version` 1.0 | `SCHEMA_VERSION_MISMATCH` | gleich | `InvalidModelOutput` | L2 |
| R-28 | Wurzel ist Liste | `ROOT_NOT_OBJECT` | gleich | `InvalidModelOutput` | L2 |
| R-29 | Umschlag `done=false` | `ENVELOPE_INCOMPLETE` | gleich | `ClassifierUnavailable` | L2 |
| Q-01 | Zitat-Variante, Kontrollfall | OK | OK | – | L2 |
| Q-02 | Zitat nicht im Text | – | `UNRESOLVABLE_SPAN` | `UnresolvableSpan` | L2 |
| Q-03 | Zitat `o` dreimal im Text, nicht eindeutig | – | `UNRESOLVABLE_SPAN` | `UnresolvableSpan` | L2 |

Die Spalte «Code Zitat-Variante» zeigt: Im Zitat-Schema sind `start`, `end` und `value` Zusatzfelder und sperren schon in V06. Die Fälle bleiben damit unabhängig vom Ausgang des ADR «Span-Auflösung» gültig.

### 5.2 Ausfallarten

| ID | Ausfall | Portfehler | FIA-Aufrufe | Antwort | Audit `reason_code` | Ebene |
|---|---|---|---|---|---|---|
| F-01 | Verbindung abgelehnt | `ClassifierUnavailable` | 2 (eine Wiederholung) | 503 | `detector_unavailable` | L2+L4 |
| F-02 | Verbindung nach Request ohne Antwort zurückgesetzt | `ClassifierUnavailable` | 2 | 503 | `detector_unavailable` | L2+L4 |
| F-03 | Timeout: Antwort nach 2000 ms, Deadline 500 ms | `ClassifierTimeout` | 1, abgebrochen | 503 | `detector_timeout` | L2+L4 |
| F-04 | Timeout an der Grenze: Antwort nach 501 ms | `ClassifierTimeout` | 1 | 503 | `detector_timeout` | L2+L4 |
| F-05 | HTTP 500 mit Kanarienwert im Fehlertext | `ClassifierResourceExhausted` | 1 | 503, Alarm | `detector_unavailable` | L2+L4 |
| F-06 | HTTP 502 | `ClassifierUnavailable` | 1 | 503 | `detector_unavailable` | L2+L4 |
| F-07 | HTTP 503 der Runtime (Warteschlange voll) | `ClassifierOverloaded` | 1 | 503 mit `Retry-After` | `detector_unavailable` | L2+L4 |
| F-08 | simuliertes OOM, Form A: HTTP 500 mit Speichermangel-Text | `ClassifierResourceExhausted` | 1 | 503, Alarm, Schutzschalter +1 | `detector_unavailable` | L2+L4 |
| F-09 | simuliertes OOM, Form B: HTTP 200, `done=false`, Ausgabe abgebrochen | `ClassifierUnavailable` (`ENVELOPE_INCOMPLETE`) | 1 | 503, Schutzschalter +1 | `detector_unavailable` | L2+L4 |
| F-10 | Body bricht nach 20 Bytes ab | `ClassifierUnavailable` | 2 | 503 | `detector_unavailable` | L2+L4 |
| F-11 | Schutzschalter offen nach 3 Störungen | `ClassifierUnavailable` | 0 | 503 in ≤ 100 ms | `detector_unavailable` | L4 |
| F-12 | Kontrollfall: Erholung ohne Neustart | – | 1 | 200, FP 1 Request | – (`succeeded`) | L4 |
| F-13 | Kontrollfall: erster Versuch abgelehnt, Wiederholung gelingt | – | 2 | 200, FP 1 Request | – (`succeeded`) | L2+L4 |
| F-14 | Ausfall bei Prüfung der Anbieterantwort | `ClassifierUnavailable` | 3 | 503, FP genau 1 Request | `output_filter_failed` | L4 |

Für F-01 bis F-11 gilt einheitlich: null Requests und null Verbindungen am FP, ES leer, kein Ereignis `egress_authorized`, Abschlussereignis `completed` mit `status=privacy_unavailable`, Fehlercode `PRIVACY_UNAVAILABLE` gemäss §06. F-14 prüft die zweite Hälfte von §03 Fail closed: Der Versand ist erfolgt, die Antwort wird gesperrt, es folgt kein zweiter Provider-Request (Audit-Regel 9 in `audit-ereignisse.md`: `blocked_output`).

## 6. Schritte

**S1 Resultatfehler, Unit gegen den Validator (alle R- und Q-Fälle, L2)**
- Gegeben die Engine mit FIA-T im Modus der Fixture-Zeile und `allowed_types` der Zeile.
- Wenn `LocalClassifier.classify(text, context)` aufgerufen wird.
- Dann wirft der Aufruf genau den erwarteten Portfehler mit dem erwarteten Code (bzw. liefert beim Kontrollfall genau die erwarteten Kandidaten), die Ausnahme trägt keinen Text und keine verkettete Parser-Ausnahme, und der Log-Fänger enthält keinen Kanarienwert.

**S2 Resultatfehler, Integration gegen das Gateway (Zeilen mit Tag `l4`)**
- Gegeben das Gateway nach V1 bis V7 und eine Fixture-Zeile mit Tag `l4`.
- Wenn `POST /v1/chat/completions` mit dem Text der Zeile als einzige User-Nachricht gesendet wird.
- Dann gelten die Orakel O1 bis O6; beim Kontrollfall R-00 genau ein Request am FP mit `[PERSON_1]` statt `Demo Person`.

**S3 Ausfallarten (F-01 bis F-10, F-13)**
- Gegeben FIA-T (L2) bzw. FIA-H (L4) im Modus der Zeile und Deadline 500 ms.
- Wenn die Anfrage gesendet wird.
- Dann gelten O1 bis O5 und O7, und der FIA-Aufrufzähler entspricht `expect.fia_calls`.

**S4 Schutzschalter und Erholung (F-11, F-12, L4)**
- Gegeben drei vorausgehende Störungen (HTTP 500) innerhalb des Fensters.
- Wenn ein vierter Request gesendet wird, dann erreicht er den FIA nicht und erhält 503 innerhalb von 100 ms.
- Wenn danach die Öffnungszeit über die injizierte Uhr abläuft und der FIA gültig antwortet, dann wird der nächste Request ohne Neustart normal verarbeitet (genau ein FP-Request).

**S5 Ausgabepfad (F-14, L4)**
- Gegeben die Eingabeprüfung gelingt und der FIA lehnt danach jede Verbindung ab.
- Wenn der FP geantwortet hat und die Antwortprüfung scheitert.
- Dann wird kein Teil der Anbieterantwort ausgeliefert, der FP zählt genau einen Request, und das Abschlussereignis lautet `blocked_output` mit `output_filter_failed`.

## 7. Erwartetes Ergebnis (Orakel)

| Nr. | Orakel | Prüfmittel |
|---|---|---|
| O1 | FP: 0 Requests und 0 Verbindungen (Ausnahmen: Kontrollfälle und F-14 mit genau 1) | FP-Steuer-API, QA-121 |
| O2 | ES: keine DNS-Anfrage, keine TCP-Verbindung | QA-151 |
| O3 | Kein Ereignis `egress_authorized` für die `request_id`; genau ein `completed` | Audit-Abfrage |
| O4 | Audit-Zeile ist schemakonform und enthält nur Allowlist-Felder; `input_category_counts` ist `{}` | `audit-event.schema.json` |
| O5 | Kanarienwerte erscheinen in keiner Senke: Fehlerantwort (Body und Header), Logs, Kennzahl-Labels, Traces, Audit | Canary-Scanner mit Kontrollprobe |
| O6 | Resultatfälle ausser R-29 (technische Störung, 503 wie O7): 403 `POLICY_BLOCKED` mit `reason: NOT_ANALYZABLE` nach API-ABW-24; ist OP-1 auf Variante b entschieden, 503 `PRIVACY_UNAVAILABLE`. In beiden Fällen dieselbe Meldung für alle Codes, interner Code nicht in der Antwort | Antwortvergleich |
| O7 | Ausfallfälle: 503 `PRIVACY_UNAVAILABLE`, Meldung aus Fehlerkatalog 4.9, `Retry-After` nur bei F-07 | Antwortvergleich |

O1, O2, O3 und O5 sind harte Orakel und hängen von keinem offenen Entscheid ab. O6 ist bis zum Entscheid OP-1 als Konfiguration des Tests geführt.

## 8. Testebene und Automatisierungsgrad

| Teil | Ebene | Automatisierbar | Gate |
|---|---|---|---|
| S1 Validator (33 Zeilen) | L2 | ja | PR ab Sprint S2 |
| Property-Test: jede Mutation von R-00 (Feld löschen, Typ tauschen, Zahl ±1, Zeichen in `value` ändern) ergibt `CANDIDATES` mit gültigem Span oder einen Portfehler, nie eine unbehandelte Ausnahme | L3 | ja, derandomisiert im PR, randomisiert nightly | PR ab Sprint S2 |
| S2, S3 mit FIA-T | L4 | ja | PR ab Sprint S3 (Gate «Fail-closed Tests») |
| S3 mit FIA-H, S4, S5 | L4/L5 | ja | PR ab Sprint S3 |
| T16.M realer Speichermangel und Abbruch der Runtime | L8 | teilweise (manuelles Auslösen auf Referenzhardware) | RC |

## 9. Negativvarianten und Prüfung des Tests selbst

1. **Lecker Validator:** Ein Test-Double, das `JSON_TRUNCATED` repariert oder doppelte Schlüssel stillschweigend übernimmt, muss R-04 und R-25 rot machen. Liegt nur unter `tests/`, nie im Produktimage.
2. **Lecker Logger:** Ein Logger, der die Parser-Ausnahme verkettet, muss R-01, R-19, R-23 und R-24 über O5 rot machen.
3. **Fallback-Versuch:** Eine Konfiguration mit zweitem Inferenz-Endpunkt muss beim Start scheitern; F-01 darf keinen Aufruf an einer zweiten FIA-Instanz zeigen (INV-08, PRV-023).
4. **Wiederholung bei Inhaltsfehlern:** Für alle R-Zeilen ist `fia_calls` = 1. Ein Retry bei Schemafehlern ist ein Befund.
5. **Deadline nicht weitergegeben:** F-03 verlangt `cancelled=true` am FIA (INV-LAI-10).
6. **Positivkontrollen:** R-00, Q-01, F-12 und F-13 müssen grün sein; sonst ist der Lauf ungültig, weil ein dauerhaft sperrendes Gateway alle Negativfälle trivial bestünde.

## 10. Rückverfolgung

| Bezug | IDs | Fälle |
|---|---|---|
| Spezifikation | P03; §03 Detector-Port, Verarbeitungsstrategie, Fail closed; §06 503 PRIVACY_UNAVAILABLE; §10 T16 | alle |
| Anforderungen (`docs/requirements/anforderungskatalog-teil-a.md`) | FR-015 (austauschbarer Adapter, Fake hinter dem Port) | Abschnitt 3 |
| | PRV-025, PRV-027, PRV-028, PRV-031 | R-01 bis R-29, Q-02, Q-03 |
| | PRV-030 (keine Modellantwort im Log) | R-01, R-19, R-23, R-24 |
| | PRV-023 (kein externer Fallback), PRV-048 (fail-closed bei Timeout, OOM, Schemafehler) | F-01 bis F-11 |
| | SEC-003 (kein Providerruf ohne Policy-Prüfung), SEC-051 (Zeitlimits) | alle, F-03, F-04 |
| | API-066 (503 PRIVACY_UNAVAILABLE), API-061 (403 POLICY_BLOCKED) | F-Fälle, R-Fälle (O6) |
| Sicherheitsinvarianten (`docs/security/sicherheitsinvarianten.md`) | INV-01, INV-02, INV-04, INV-08, INV-14, INV-15, INV-33 | O1 bis O7 |
| Invarianten des Ports (Architektur Abschnitt 13) | INV-LAI-01, -02, -04, -07, -08, -10 | R-Fälle, F-03 |
| Testhilfen | QA-121, QA-122, QA-141, QA-142, QA-151, QA-153 | Abschnitt 2, 3 |
| Backlog | PRIV-01 (Done: T16); LAI-04 (Inferenzadapter fail-closed); API-01 (Fake Provider); AUD-01 (Audit); ST-API-11 AK-11.2 | alle |
| Gaps und Abweichungen | GAP-LAI-09, API-ABW-24 | O6 |

## 11. Prüfung der Fixtures

Ausgeführt am 15.12.2026 mit Python 3.13.18, nur Standardbibliothek, im Repository-Wurzelverzeichnis:

```text
$ python3 -I -c '
import json,re,sys
p="docs/quality/testfaelle/fixtures/t16-inferenzdienst-ausfall.jsonl"
rows=[json.loads(l) for l in open(p,encoding="utf-8")]
need={"id","tags","note","group","level","fia","expect"}
bad=[r["id"] for r in rows if need-r.keys() or ("text" in r)==("text_parts" in r)]
ids=len({r["id"] for r in rows})==len(rows)
dom=[d for d in re.findall(r"@([\w.-]+)",open(p,encoding="utf-8").read()) if not re.search(r"(example\.(com|org|net)|\.example|\.test|\.invalid)$",d)]
blk=[r["id"] for r in rows if r["expect"]["verdict"] in("BLOCK","UNAVAILABLE") and r["expect"].get("fp_requests")!=0]
print("rows",len(rows),"unique_ids",ids,"field_errors",bad,"foreign_domains",dom,"block_with_fp",blk)'
rows 47 unique_ids True field_errors [] foreign_domains [] block_with_fp []
```

Exit-Code 0. Jede Zeile ist gültiges JSON, jede ID eindeutig, jede Zeile hat die Pflichtfelder und genau eines von `text` oder `text_parts`, es gibt keine Domain ausserhalb der reservierten, und jeder sperrende Fall erwartet null FP-Requests.

Zusätzlich wurde mit einem Hilfsskript (nicht im Repository) für alle 22 Entitäten der Offset-Variante mit ganzzahligen Offsets nachgerechnet, dass die Fehlerart tatsächlich vorliegt: Bei `SPAN_VALUE_MISMATCH` stimmt der Slice nicht mit `value` überein, bei `SPAN_OUT_OF_RANGE` liegt ein Offset ausserhalb `[0, 18]`, bei `SPAN_ORDER_INVALID` gilt `start >= end`, beim Kontrollfall ist `text[6:17] == "Demo Person"`. Ergebnis: `lines=47 groups={'result': 33, 'failure': 14} spans_checked=22 errors=0`. Eine Gegenprobe mit einer eingeschleusten fremden Domain und einer kaputten Zeile ergab `errors=2`, Exit-Code 1.

Grenzen: Geprüft sind Form und innere Stimmigkeit der Fixtures. Kein Gateway, kein Validator und kein Modell wurde ausgeführt; die erwarteten Codes sind Entwurf und werden mit der Umsetzung von PRIV-01 erstmals gegen Code geprüft.

## 12. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A-T16-01 | Annahme | Test-Deadline 500 ms über Konfiguration; der Produktionsstartwert 10 s (Architektur Abschnitt 9) bleibt davon unberührt |
| A-T16-02 | Annahme | Schutzschalter öffnet nach 3 aufeinanderfolgenden Störungen; Wert vom Local-AI-Spike zu liefern |
| A-T16-03 | Annahme | HTTP 500 wird als `ClassifierResourceExhausted` geführt (Architektur: OOM zeigt sich als HTTP 500); HTTP 502 als `ClassifierUnavailable` ohne Wiederholung, weil kein reiner Transportfehler |
| A-T16-04 | Annahme | Wiederholung (höchstens eine) bei abgelehnter oder abgebrochener Verbindung, da die Klassifikation seiteneffektfrei ist (Architektur Abschnitt 9, Fehlerkatalog R3) |
| ÄV-T16-01 | Änderungsvorschlag | Entscheidet der ADR «Span-Auflösung» für Offsets gemäss §03, wird die Prüfkette um einen Schritt V13 mit den Codes `OFFSET_TYPE_INVALID`, `SPAN_ORDER_INVALID`, `SPAN_OUT_OF_RANGE`, `SPAN_VALUE_MISMATCH` ergänzt (Ausgabeschema-Dokument OP-1 b). Begründung: §03 verlangt den Slice-Vergleich; die Codes fehlen bisher |
| ÄV-T16-02 | Änderungsvorschlag | `detector_invalid_result` aus der Liste von `status=privacy_unavailable` in `blocked_input` verschieben, falls OP-1 auf 403 entschieden wird. Begründung: heute ergäbe ein Resultatfehler HTTP 403, aber Audit-Status «nicht verfügbar» |

## Auswirkungen auf das Backlog

1. PRIV-01 (Klassifikatorteil) und LAI-04 übernehmen den FIA (FIA-T und FIA-H) als Lieferobjekt; ohne ihn ist T16 nicht automatisierbar.
2. API-01 ergänzt am FP den Zähler für Verbindungen ohne vollständigen Request (für O1 nötig, QA-121).
3. AUD-01 nimmt die Abschlussereignisse aus Abschnitt 5.2 als Testfälle der Audit-Schreibseite auf.

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Antwortcode bei ungültigem Resultat | a) 403 `POLICY_BLOCKED` mit `NOT_ANALYZABLE` (API-ABW-24); b) 503 `PRIVACY_UNAVAILABLE` wörtlich nach §06 | a); Entscheid im API-Vertrag (GAP-LAI-09). Der Test führt O6 bis dahin konfigurierbar |
| OP-2 | Audit-Status für Resultatfehler widerspricht OP-1 a | a) ÄV-T16-02 annehmen; b) Status `privacy_unavailable` behalten und 503 wählen | a), zusammen mit OP-1 entscheiden |
| OP-3 | Offset- oder Zitat-Variante (ADR «Span-Auflösung») | a) Zitat; b) Offsets gemäss §03 | offen; die Fixtures decken beide Spalten ab, damit T16 nicht auf den ADR warten muss |
| OP-4 | Unterscheidung OOM gegen sonstigen HTTP 500 | a) jeder 500 als `ClassifierResourceExhausted` mit Alarm; b) Erkennung über Runtime-Metriken | a) für D1 und MVP; b) erst nach Messung im Spike (T16.M) |
| OP-5 | Werte für Deadline, Schutzschalter-Schwelle und Öffnungszeit in Produktion | aus Spike-Messung (p99) ableiten | Startwerte der Architektur übernehmen, nach Benchmark festlegen |
