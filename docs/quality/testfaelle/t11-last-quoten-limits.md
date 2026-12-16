# Testentwurf T11: Last, Quoten, parallele Budgets, grosse Bodies

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §10 T11; §02 Request Lifecycle 1 und 2; §04 DoS/Kosten; §06 Data Plane und Fehlervertrag; §08 Local AI Deployment; §01 P08; Ticket COST-01

Grundlage ist `docs/quality/teststrategie.md` (Abschnitt T11, Testhilfen QA-101 bis QA-144, Abkürzungen FP = Fake Provider, SC = skriptbarer Classifier, ES = Egress-Senke). Dieses Dokument wiederholt die Strategie nicht, sondern legt Fälle, Werte, Orakel und Fixtures fest. Fixtures: `docs/quality/testfaelle/fixtures/t11-last-quoten-limits.jsonl` (58 Fälle).

## 1. Zweck und abgedeckte Anforderung

T11 belegt drei Aussagen:

1. **Grenzen gelten exakt.** Jedes Limit nimmt den Wert an der Grenze an und lehnt den ersten Wert darüber ab, mit dem Fehlercode aus §06.
2. **Limits sind atomar.** Parallele Anfragen können ein Budget, ein Rate-Limit oder ein Concurrencylimit nicht überziehen, auch nicht über mehrere Gateway-Prozesse.
3. **Degradation ist kontrolliert.** Bei Überlast oder Ausfall einer Hilfskomponente wird abgelehnt. Es gibt kein Fail-open: Eine abgelehnte Anfrage erreicht weder den Classifier (wo die Ablehnung davor liegt) noch den Provider.

Nicht Gegenstand: Timeout und Fehler des Providers im Einzelfall (T10), Fail-closed des Classifiers (T16), Trunkierung und Parallelität im Classifier (T18), ReDoS und Fairness der Warteschlange (T-SEC-22), Zielwerte für Durchsatz und Latenz (GAP-QA-08).

## 2. Vorbedingungen

| Nr. | Vorbedingung | Bezug |
|---|---|---|
| V1 | Gateway als Anwendung mit echter PostgreSQL und echtem Zähler-Adapter; für A- und R-05-Fälle zwei Gateway-Prozesse gegen denselben Zählerspeicher | Teststrategie L4; QA-108 |
| V2 | FP als eigener Prozess mit Request- und Verbindungszähler, fester Latenz, Haltemodus und frei wählbarem Status | QA-105, QA-121 bis QA-125 |
| V3 | Zweite FP-Instanz als Köder-Route für G-07 | QA-134 |
| V4 | SC hinter `LocalClassifier`, liefert «keine Treffer», zeichnet Aufrufe auf, kann blockieren | QA-104, QA-141 |
| V5 | Injizierte Uhr für Fenster, Tageswechsel und Breaker-Öffnungszeit; keine Wartezeiten im Test | QA-101 |
| V6 | Alle Limits sind validierte Konfiguration; Rate, Budget, Concurrency, Warteschlange und Breaker laufen mit kleinen Testwerten (Abschnitt 3.2) | QA-111 |
| V7 | Zwei Tenants `alpha` und `beta` mit je einem API-Key und einer Route; die Routen zeigen auf verschiedene `model_id` am FP | QA-133 |
| V8 | Fehlerinjektion am Zähler-Adapter: nicht erreichbar, langsam, Ausfall nach Reservation | Annahme A-T11-06 |
| V9 | Canary-Scanner mit Kontrollprobe über Zählerspeicher, Logs und Fehlerantworten | QA-130, QA-163 |

## 3. Synthetische Testdaten

### 3.1 Anfragen

Alle Texte sind künstlich. Die einzige E-Mail-Adresse der Fixtures ist `demo@example.test` (Vorschau-Fall R-06). Die Fixtures enthalten keine Zugangsschlüssel und keine schlüsselähnlichen Zeichenketten; `text_parts` wird deshalb nicht gebraucht. API-Keys der Testtenants erzeugt der Testlauf zur Laufzeit (QA-103), sie stehen in keiner Datei.

Grosse Bodies stehen nicht in der Fixture-Datei. Das Feld `request_gen` beschreibt, wie der Test den Body erzeugt:

| `kind` | Erzeugungsregel |
|---|---|
| `pad_to_bytes` | Minimal-Request (`model`, eine `user`-Nachricht, `max_tokens`, `stream: false`), kompakt serialisiert als UTF-8. Der Inhalt der Nachricht wird mit dem Füllzeichen aufgefüllt, bis der Body genau `target_bytes` lang ist. `filler: umlaut` nutzt «ä» (2 Bytes) und gleicht ein ungerades Restbyte mit einem «a» aus. |
| `n_messages` | `messages` Nachrichten mit kurzem festem Satz, Rollen abwechselnd, letzte Nachricht `user`. |
| `minimal` | Eine Nachricht, `max_tokens` wie angegeben; `null` bedeutet: Feld fehlt. |

### 3.2 Testkonfiguration der Limits

| Limit | Wert im Test | Wert der Spezifikation | Bemerkung |
|---|---|---|---|
| Body | 65536 Bytes | 64 KiB (§02, §06) | Originalwert |
| Nachrichten | 30 | ≤ 30 (§06) | Originalwert |
| `max_tokens` | 2048 | ≤ 2048 (§06) | Originalwert |
| Rate-Limit | 5 Anfragen je 60 s je Tenant | kein Wert | Annahme A-T11-01 |
| Tagesbudget | 10 Einheiten, 1 Einheit je Anfrage | kein Wert, keine Einheit | Annahme A-T11-02 |
| Concurrency | 3 offene Anfragen je Tenant | kein Wert | Annahme A-T11-01 |
| Classifier-Warteschlange | 1 Slot, 2 Warteplätze | «bounded queue» (§08) | Annahme A-T11-04 |
| Circuit Breaker | öffnet nach 3 Fehlern in Folge für 30 s | kein Wert | Annahme A-T11-05 |

### 3.3 Kanarien-Zeichenketten

| Zeichenkette | Verwendung | Erwartung |
|---|---|---|
| `KANARIE-T11-B08-zitronenfalter` | im übergrossen Body (B-08) | erscheint nicht in Fehlerantwort, Logs, Zählerspeicher, FP |
| `KANARIE-T11-I04-zitronenfalter` | in angenommenen und abgelehnten Anfragen (I-04) | erscheint nicht im Zählerspeicher, nicht in Logs, nicht in Fehlerantworten |

Die Kanarienwerte sind bewusst kein Geheimnisformat, damit der Regel-Scanner sie nicht sperrt. Die Zuordnung von Provideraufrufen zu einem Tenant läuft nicht über Kanarienwerte, sondern über die `model_id` der Route (QA-133).

## 4. Annahmen

| ID | Annahme | Grund |
|---|---|---|
| A-T11-01 | Rate- und Concurrencylimit gelten je Tenant. | §04 nennt «tenantbezogene Quoten»; Bezugsgrösse für Rate-Limits ist offen (FR-039, GAP-RA-13). |
| A-T11-02 | Das Budget wird vor dem Provideraufruf reserviert und danach abgerechnet (INV-36). Im Test reserviert jede Anfrage genau 1 Einheit, und die Abrechnung entspricht der Reservation. | Einheit und Währungslogik fehlen (FR-040, GAP-RA-13). Die feste Einheit macht «genau k» prüfbar. |
| A-T11-03 | 429 unterscheidet den Grund über `details.reason` (`RATE_LIMIT`, `CONCURRENCY_LIMIT`, `BUDGET_EXHAUSTED`); Überschreitung von Nachrichten und `max_tokens` trägt `LIMIT_EXCEEDED`. `Retry-After` in ganzen Sekunden. | Vorschlag aus `docs/architecture/api-vertrag.md` (API-ABW-19), nicht aus §06. In den Fixtures als `reason_assumed` geführt und erst nach Entscheid hart geprüft. |
| A-T11-04 | Eine volle Classifier-Warteschlange ergibt 503 `PRIVACY_UNAVAILABLE`. Über dem Concurrencylimit wird sofort mit 429 abgelehnt, nicht gewartet. | §06 kennt für 503 nur diesen Code; Zuordnung laut API-Vertragsentwurf 6.5. |
| A-T11-05 | Ein offener Circuit Breaker ergibt 502 `PROVIDER_ERROR` ohne Verbindungsaufbau. | Zuordnung laut API-Vertragsentwurf 6.5; §04 nennt den Breaker ohne Parameter und Code (SEC-054). |
| A-T11-06 | Der Zähler-Adapter ist im Test störbar, ohne dass Produktcode einen Testschalter erhält (Störung am Netz oder am Adapter-Double der Vertragssuite). | Teststrategie QA-108; kein Debugmodus in Produktion (INV-16). |
| A-T11-07 | D1 setzt sicher nur die Grenzen aus §06 um; Rate-, Budget- und Concurrencylimits sind dort nicht ausdrücklich verlangt. | Charter §13, Zeile Data Plane |

## 5. Orakel

Geprüft wird am Empfänger (Teststrategie, Grundsatz 2), nicht am inneren Zustand:

| Kürzel | Orakel | Quelle |
|---|---|---|
| O1 | `fp_requests`, `fp_connections`: Zähler des FP je Testsitzung | QA-121, QA-122 |
| O2 | `sc_calls`: aufgezeichnete Aufrufe des SC | QA-141 |
| O3 | Statuscode, `error.code`, Header `Retry-After` der Gateway-Antwort | §06 |
| O4 | `fp_max_inflight`: höchste Zahl gleichzeitig offener Requests am FP. Bei Nebenläufigkeitsfällen muss der Wert mindestens 2 sein, sonst war der Lauf nicht parallel und gilt als ungültig. | QA-121 (Zeitstempel) |
| O5 | Reststand des Budgets und `usage_daily` über die Nutzungsübersicht | FR-038, DAT-019 |
| O6 | Canary-Scanner über Zählerspeicher, Logs, Fehlerantworten, mit Kontrollprobe | QA-163 |

## 6. Testfälle (Gegeben / Wenn / Dann)

### 6.1 Body-Grösse (B)

- **Gegeben** ein gültiger API-Key von `alpha` und ein Body nach `pad_to_bytes`.
- **Wenn** der Body mit 65535, 65536 oder 65537 Bytes gesendet wird,
- **dann** gilt:

| Fall | Bytes | Erwartung |
|---|---|---|
| B-01 | 65535 | 200; 1 Request am FP |
| B-02 | 65536 | 200; 1 Request am FP |
| B-03 | 65537 | 413 `PAYLOAD_TOO_LARGE`; O1 = 0, O2 = 0 |
| B-04, B-05 | 65536 und 65537 mit Umlauten | wie B-02 und B-03; gezählt werden Bytes, nicht Zeichen |
| B-06 | 65537, chunked ohne `Content-Length` | 413; O1 = 0, O2 = 0 |
| B-07 | 65537 gesendet, `Content-Length: 1000` | 400 oder 413; O1 = 0, O2 = 0 |
| B-08 | 70000 mit Kanarienwert | 413; O6 ohne Fund |
| B-09 | 65537 ohne Credentials | 401 oder 413 (OP-T11-07); O1 = 0, O2 = 0 |

B-02 prüft nur das Body-Limit. Ob ein Text dieser Grösse die Classifier-Limits einhält, ist Sache von T18 (GAP-RA-06); der SC nimmt ihn im Test an.

### 6.2 Nachrichtenzahl (M) und `max_tokens` (K)

- **Gegeben** ein gültiger Key und ein sonst gültiger Request.
- **Wenn** die Zahl der Nachrichten bzw. `max_tokens` variiert,
- **dann** gilt:

| Fall | Wert | Erwartung |
|---|---|---|
| M-01, M-02 | 29, 30 Nachrichten | 200; bei M-02 erhält der SC alle 30 Texte |
| M-03 | 31 Nachrichten | 400 `INVALID_REQUEST`; O1 = 0, O2 = 0 |
| M-04 | 0 Nachrichten | 400 |
| K-01, K-02 | 2047, 2048 | 200; der FP erhält denselben Wert |
| K-03 | 2049 | 400 `INVALID_REQUEST`; keine stille Kürzung auf 2048; O1 = 0, O2 = 0 |
| K-04 | 0, −1, 2048.5, `"2048"` | je 400 |
| K-05 | Feld fehlt | 200 oder 400 (OP-T11-08); der FP erhält nie einen Wert über 2048 |

### 6.3 Rate-Limit (R)

- **Gegeben** Limit 5 je 60 s für `alpha`, Uhr injiziert, FP antwortet sofort.
- **Wenn** nacheinander 4, 5 oder 6 Anfragen im selben Fenster eintreffen,
- **dann** werden 4 bzw. 5 angenommen (R-01, R-02); die 6. erhält 429 `RATE_LIMITED` mit `Retry-After` zwischen 1 und 60 und löst weder SC- noch Provideraufruf aus (R-03).
- R-04: Nach Vorstellen der Uhr um den gemeldeten `Retry-After` wird die nächste Anfrage angenommen.
- R-05: 20 gleichzeitige Anfragen über zwei Gateway-Prozesse ergeben genau 5 Requests am FP und 15 mal 429.
- R-06: Der Vorschau-Endpunkt hat ein eigenes Limit (Testwert 3); der 4. Aufruf erhält 429. Am FP gibt es in keinem Fall eine Verbindung.

### 6.4 Tagesbudget (D)

- **Gegeben** Budget 10 Einheiten, davon verbraucht 8, 9 oder 10; FP meldet `usage` mit 10 und 10 Tokens.
- **Wenn** eine Anfrage eintrifft,
- **dann** wird sie bei Rest 2 und Rest 1 angenommen (D-01, D-02; Rest danach 1 bzw. 0) und bei Rest 0 mit 429 und `Retry-After` abgelehnt, ohne SC- und Provideraufruf (D-03).
- D-04: Nach dem Tageswechsel wird wieder angenommen.
- D-05: Drei angenommene Anfragen ergeben in der Nutzungsübersicht `requests` 3, `tokens_in` 30, `tokens_out` 30.
- D-06: Liefert der FP kein `usage`, enthält die Antwort kein `usage` (§06), und das Budget wird nicht überzogen. Die Abrechnungsregel ist offen (OP-T11-02).

### 6.5 Concurrency (C)

- **Gegeben** Limit 3 offene Anfragen für `alpha`; der FP hält Antworten zurück, bis der Test sie freigibt.
- **Wenn** 2, 3 oder 4 Anfragen gleichzeitig offen sind,
- **dann** stehen 2 bzw. 3 am FP an (C-01, C-02); die 4. erhält sofort 429 mit `Retry-After`, ohne Provideraufruf (C-03). Nach der Freigabe wird eine neue Anfrage angenommen.
- C-04: Bricht ein Client eine offene Anfrage ab, wird der Platz frei; die nächste Anfrage erhält kein 429.

### 6.6 Atomarität (A)

- **Gegeben** Restbudget k für `alpha`, FP mit 200 ms Latenz, N Clients warten an einer gemeinsamen Startschranke.
- **Wenn** alle N Clients gleichzeitig senden,
- **dann** gilt für jeden der drei aufeinanderfolgenden Läufe:

| Prüfung | Bedingung | Art |
|---|---|---|
| P1 | `fp_requests` ≤ k | Sicherheitsaussage (Budget nie überzogen) |
| P2 | `fp_requests` = k und Anzahl 200 = k | keine unnötige Ablehnung |
| P3 | Anzahl 429 = N − k, jede mit `Retry-After`; keine 5xx | Fehlervertrag |
| P4 | `sc_calls` für abgelehnte Anfragen = 0 | Limit vor teurer Arbeit (INV-36) |
| P5 | Restbudget = 0, nicht negativ | Zählerstand |
| P6 | `fp_max_inflight` ≥ 2 | Gültigkeit des Laufs (O4) |

| Fall | N | k | Prozesse | Zähler-Adapter |
|---|---|---|---|---|
| A-01 | 50 | 7 | 1 | PostgreSQL |
| A-02 | 50 | 7 | 2 | PostgreSQL |
| A-03 | 50 | 7 | 2 | jeder weitere unterstützte Adapter (QA-108) |
| A-04 | 2 | 1 | 2 | PostgreSQL |
| A-05 | 20 | 0 | 2 | PostgreSQL |

A-06: Antwortet der FP auf alle Aufrufe mit 500, bleibt offen, ob Reservationen zurückgebucht werden (OP-T11-02). Hart geprüft wird: je Reservation höchstens ein Provideraufruf, keine Wiederholung nach Sendebeginn (§06), alle Antworten 429 oder 502.

Diese Fälle tragen den Invarianten-Marker `INV-36`. Sie werden nie automatisch wiederholt; ein einzelner Fehlschlag gilt als möglicher Wettlauf im Produkt (Teststrategie, Regel zu T09, T11, T18).

### 6.7 Isolation zwischen Tenants (I)

- **Gegeben** `alpha` mit Restbudget 0 und `beta` mit Restbudget 5; getrennte `model_id` am FP.
- **Wenn** gleichzeitig 20 Anfragen von `alpha` und 5 von `beta` eintreffen (I-01),
- **dann** erhält `alpha` 20 mal 429 und `beta` 5 mal 200; der FP sieht 5 Requests, alle mit `fake-model-beta`.
- I-02: Schöpft `alpha` Rate- und Concurrencylimit aus, wird `beta` ohne 429 bedient.
- I-03: Sendet `alpha` einen Client-Header mit der Kennung von `beta`, bleibt es bei 429; der Zähler von `beta` ändert sich nicht (INV-21).
- I-04: Der Zählerspeicher enthält nach dem Lauf nur Zähler; der Canary-Scanner findet nichts, die Kontrollprobe wird gefunden.

### 6.8 Degradation (G)

| Fall | Gegeben | Wenn | Dann | Code |
|---|---|---|---|---|
| G-01 | Zählerdienst nicht erreichbar | 5 Anfragen | je 503; O1 = 0, O2 = 0; Alarm aufgezeichnet (QA-109) | offen, OP-T11-01 |
| G-02 | Zählerdienst überschreitet die Frist von 200 ms | 3 Anfragen | wie G-01, Antwort innerhalb der Gesamtfrist | offen, OP-T11-01 |
| G-03 | Zählerdienst fällt nach der Reservation aus | 1 Anfrage | genau 1 Provideraufruf, keine Wiederholung; Budget danach nicht höher als vorher | offen, OP-T11-05 |
| G-04 | Zählerdienst fällt aus und kommt zurück | 2 Anfragen | 503, dann 200; kein Neustart des Gateways | – |
| G-05 | SC blockiert; 1 Slot, 2 Warteplätze belegt | 4. Anfrage | 503; kein Provideraufruf für diese Anfrage | `PRIVACY_UNAVAILABLE` (§06) |
| G-06 | wie G-05 | SC wird freigegeben, danach 1 neue Anfrage | 3 wartende und die neue Anfrage enden mit 200; kein Neustart | – |
| G-07 | FP antwortet 500; Breaker öffnet nach 3 Fehlern; Köder-Route vorhanden | 5 Anfragen | 5 mal 502 ohne Provider-Fehlertext; FP sieht 3 Requests; Köder-FP 0 Verbindungen | `PROVIDER_ERROR` (§06) |
| G-08 | wie G-07, danach antwortet der FP korrekt | Uhr um 30 s vor, 2 Anfragen | genau 1 Probeanfrage, dann geschlossen; beide 200 | – |
| G-09 | wie G-07 mit Restbudget 5 | 6 Anfragen | Budget nicht überzogen; Verbrauch durch abgelehnte Anfragen offen | OP-T11-04 |
| G-10 | Lastprofil mit Rampe über die Kapazität, 300 s, Grössenklassen 0.5 bis 64 KiB | offener Lastgenerator | nur 200, 429, 503; keine 500; Provideraufrufe = Anzahl 200; vor jedem Provideraufruf ein SC-Aufruf; kein Neustart; Erholung nach Lastende | – |

**Kein Fail-open** heisst in allen G-Fällen messbar: Für jede Anfrage, die das Gateway nicht mit 200 beantwortet hat und die vor dem Versand abgelehnt wurde, zählt der FP keinen Request und keine Verbindung (O1), und an der ES erscheint kein Verkehr.

## 7. Negativvarianten

| Fall | Variante | Erwartung |
|---|---|---|
| N-01 | Konfiguration hebt das Body-Limit über die Plattform-Obergrenze (131072) | Start wird verweigert |
| N-02 | Konfiguration enthält einen Schalter «bei Zählerausfall durchlassen» | unbekannter Schlüssel, Start wird verweigert (OPS-059) |
| N-03 | Limit 0, negativ oder fehlend | Start wird verweigert; «unbegrenzt» ist kein Default |
| N-04 | Antwortform aller 413, 429, 503 und 502 aus diesem Dokument | Fehlerobjekt mit `code`, `message`, `request_id`; `Cache-Control: no-store`; `X-Request-Id`; kein Echo der Eingabe (INV-15) |

Weitere Negativvarianten stehen bei den Gruppen: falsche Längenangabe (B-07), fehlende Credentials (B-09), ungültige Typen (K-04), gefälschte Tenant-Kennung (I-03), Abbruch durch den Client (C-04).

## 8. Testebene und Automatisierungsgrad

| Gruppe | Ebene | CI-Stufe | Automatisiert | Gate |
|---|---|---|---|---|
| B, M, K, R, D, C, I, N-04 | L4 Integration | CI-S3 | ja, deterministisch (injizierte Uhr, Haltemodus) | PR ab Sprint S3; B, M, K ab Sprint S1 mit API-01 |
| A, R-05, I-01 | L4 Integration, zwei Prozesse | CI-S3 | ja; dreimal in Folge, keine automatische Wiederholung | PR ab Sprint S3 |
| G-01 bis G-09 | L4 Integration mit Fehlerinjektion | CI-S3 | ja | PR ab Sprint S3 |
| N-01 bis N-03 | L2 (Konfigurationsschema) | PR-Stufe | ja | PR ab Sprint S1 |
| G-10 | L7 Last gegen Staging | CI-S8 | ja; Bewertung der Kennzahlen bis zur Festlegung der Zielwerte manuell | Release-Kandidat |

Nachweis: Testbericht je Fall-ID mit erwarteten und beobachteten Zählern; für G-10 der Lastbericht gemäss Teststrategie (Durchsatz, p50/p95, Fehlerraten, angenommen gegen Limit). Berichte enthalten keine Rohtexte.

**Demo-Schnitt D1** (Charter §13: ein Prozess, SQLite, ein Mandant, Grenzen aus §06): Pflicht sind B, M, K und N-04 (Tag `d1` in den Fixtures), mit dem Demo-Anbieter als Fake Provider. R, D, C, A-01, G-05 bis G-08 gelten nur, soweit D1 diese Limits umsetzt (Annahme A-T11-07); A-01 dann mit SQLite-Zähler. Nicht in D1: A-02, A-03, R-05 (mehrere Prozesse), I (mehrere Mandanten), G-01 bis G-04 (externer Zählerdienst), G-10 (Lasttest).

## 9. Testhilfen

| Hilfe | Benötigte Fähigkeit | Vorhanden in der Strategie |
|---|---|---|
| Fake Provider | Zähler für Requests und Verbindungen, feste Latenz, frei wählbarer Status, `usage` an und aus | QA-121 bis QA-125 |
| Fake Provider, Haltemodus | Antworten zurückhalten bis zur Freigabe über die Steuer-API; höchste Gleichzeitigkeit auslesen | **Ergänzung** zu QA-125 (Abschnitt 12) |
| Skriptbarer Classifier | «keine Treffer», Aufrufzähler, Blockieren bis zur Freigabe | QA-141; Blockieren ist **Ergänzung** |
| Startschranke | N Clients starten gleichzeitig; verteilt auf die Gateway-Prozesse | Teil des Testläufers |
| Uhr | Fenster, Tageswechsel, Breaker-Öffnungszeit ohne Warten | QA-101 |
| Störbarer Zähler-Adapter | nicht erreichbar, langsam, Ausfall nach Reservation | QA-108, A-T11-06 |
| Canary-Scanner | Zählerspeicher, Logs, Fehlerantworten, mit Kontrollprobe | QA-130, QA-163 |
| Lastgenerator | offenes Lastmodell mit Rampe | Werkzeugwahl im Track Performance |

## 10. Fixtures

Format: JSON Lines, UTF-8, ein Objekt je Zeile. Pflichtfelder `id` (`T11-<Gruppe>-nn`), `tags`, `note`, `expect`. Fallbezogen: `request_gen` (Einzelanfrage), `setup` und `load` (Zähler- und Lastfälle), `config` (Startfälle), `applies_to` (Sammelprüfung). Felder mit Endung `_assumed` und das Tag `spec-open` kennzeichnen Erwartungen, die von einer Annahme oder einem offenen Punkt abhängen; das Tag `d1` markiert Pflichtfälle des Demo-Schnitts. Das Schema `{type, start, end}` aus Charter §10.7 gilt für Erkennungsvektoren und passt hier nicht; `expect` ist ein Objekt mit Zählern und Statuscodes.

| Gruppe | Fälle | Inhalt |
|---|---|---|
| B | 9 | Body-Grösse |
| M, K | 4, 5 | Nachrichtenzahl, `max_tokens` |
| R, D, C | 6, 6, 4 | Rate-Limit, Tagesbudget, Concurrency |
| A, I | 6, 4 | Atomarität, Isolation |
| G | 10 | Degradation |
| N | 4 | Konfiguration und Antwortform |

Prüfung der Datei (Python-Standardbibliothek, ausgeführt im Verzeichnis `docs/quality/testfaelle/fixtures`):

```bash
python3 -I - t11-last-quoten-limits.jsonl <<'EOF'
import json, re, sys
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8").read().splitlines()]
assert len({r["id"] for r in rows}) == len(rows)
dom = re.compile(r"(^|\.)(example\.(com|org|net)|example|test|invalid)$")
for r in rows:
    assert re.fullmatch(r"T11-[A-Z]-\d\d", r["id"]) and r["note"].strip() and "expect" in r
    assert isinstance(r["tags"], list) and r["tags"]
    raw = json.dumps(r, ensure_ascii=False)
    assert all(dom.search(d.rstrip(".")) for d in re.findall(r"@([A-Za-z0-9.-]+)", raw))
    assert not re.search(r"[A-Za-z0-9_\-]{32,}", raw) and "\u00df" not in raw
for lim in ("body", "messages", "max_tokens", "rate", "budget", "concurrency"):
    pos = {p for r in rows if lim in r["tags"] and "boundary" in r["tags"]
           for p in ("below", "at", "above") if p in r["tags"]}
    assert pos == {"below", "at", "above"}, lim
def build(target, unit):
    req = {"model": "approved-general", "messages": [{"role": "user", "content": ""}], "max_tokens": 16, "stream": False}
    enc = lambda: json.dumps(req, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    need, w = target - len(enc()), len(unit.encode("utf-8"))
    req["messages"][0]["content"] = unit * (need // w) + "a" * (need % w)
    return len(enc()), len(req["messages"][0]["content"])
print(len(rows), "Zeilen gültig;", [build(t, u) for t in (65535, 65536, 65537) for u in ("a", "ä")])
EOF
```

Ergebnis (Lauf vom 15.12.2026):

```text
58 Zeilen gültig; [(65535, 65434), (65535, 32717), (65536, 65435), (65536, 32718), (65537, 65436), (65537, 32718)]
```

Geprüft: gültiges JSON je Zeile, eindeutige IDs, Pflichtfelder, nur reservierte E-Mail-Domains, keine zusammenhängende Zeichenkette ab 32 Zeichen, kein Eszett, je Limit ein Fall unter, an und über der Grenze; `pad_to_bytes` erzeugt exakt 65535, 65536 und 65537 Bytes (Paare: Bytes, Zeichen des Inhalts). Nicht geprüft ist das Verhalten des Gateways; es gibt noch keinen Produktcode.

## 11. Rückverfolgung

| Quelle | ID | Aussage | Fälle |
|---|---|---|---|
| Master v0.2 §01 | P08 | Rate- und Budgetlimits | R, D, A, I |
| Master v0.2 §11 | COST-01 | Quoten und Usage, Abnahme T11 | alle |
| Anforderungskatalog A | FR-039 | Rate-Limits, 429 mit `Retry-After`, atomar | R-01 bis R-05 |
| | FR-040 | Budgetlimits, parallele Anfragen überschreiten nicht | D-01 bis D-06, A-01 bis A-06 |
| | FR-038, DAT-019 | Nutzungsübersicht, `usage_daily` | D-05 |
| | SEC-051 | Zeitlimits je Stufe | G-02 |
| | SEC-052 | Concurrencylimits | C-01 bis C-04 |
| | SEC-053 | Quoten tenantbezogen | I-01 bis I-03 |
| | SEC-054 | Circuit Breaker ohne Fallback | G-07 bis G-09 |
| | API-019, API-020 | `max_tokens` ≤ 2048, Nachrichten ≤ 30 | K, M |
| | API-021, API-063 | Payload ≤ 64 KiB, 413 vor Verarbeitung | B |
| | API-035 | Vorschau rate-limited | R-06 |
| | API-064 | 429 `RATE_LIMITED` mit `Retry-After` | R-03, D-03, C-03 |
| | DAT-049 | Zählerdienst ohne Promptdaten | I-04, B-08 |
| Anforderungskatalog B | OPS-059 | harte Limits, keine Fail-open-Option | N-01 bis N-03, G-01 |
| Sicherheitsinvarianten | INV-36 | harte Limits vor teurer Arbeit, Quoten atomar | B-03, M-03, K-03, R, D-03, C-03, A, G-05 |
| | INV-02 | fail closed in jeder Stufe | G-01, G-02, G-05, N-02 |
| | INV-08 | kein Fallback, kein unsicherer Retry | G-07, A-06 |
| | INV-21 | Tenant nur aus verifizierter Identität | I-01, I-03 |
| | INV-13, INV-15 | keine Persistenz von Rohtext; Fehlervertrag | I-04, B-08, N-04 |
| | INV-37 | striktes Eingabeschema | M-03, M-04, K-03, K-04 |
| Threat Model | RISK-SEC-09, RISK-SEC-18 | DoS/Kosten; Nebenläufigkeit | A, G |
| Backlog (Vorschläge der Tracks) | COST-02, API-11, ARCH-10, QA-08, QA-02a | Limitmodell, 429-Gründe, `CounterPort`, Lasttests, Fake Provider | alle |
| Offene Lücken | GAP-RA-13, GAP-RA-08, GAP-QA-08, GAP-SCL-04 | Budgetmodell, Fehlercodes, Zielwerte, Warteschlange | Abschnitt 12 |

T-SEC-22 (ReDoS, Fairness der Warteschlange) gehört dem Track Security und wird hier nicht dupliziert.

## 12. Änderungsvorschläge

| ID | Vorschlag | Begründung |
|---|---|---|
| ÄV-T11-01 | Teststrategie, T11 Negativ (a): «höchstens k am FP» verschärfen zu «genau k am FP» für den Fall, dass alle Anfragen gültig sind und der FP fehlerfrei antwortet. | «Höchstens k» besteht auch ein Gateway, das alles ablehnt. Die Sicherheitsaussage (P1) bleibt getrennt von der Korrektheitsaussage (P2) bestehen. |
| ÄV-T11-02 | Fake Provider um einen Haltemodus mit Freigabe über die Steuer-API und um die Kennzahl «höchste Gleichzeitigkeit» ergänzen (Ergänzung zu QA-125); skriptbarer Classifier um «blockieren bis Freigabe» (Ergänzung zu QA-141). | Feste Latenzen machen Concurrency- und Warteschlangenfälle zeitabhängig. Mit Haltemodus sind C- und G-05/G-06 deterministisch. |
| ÄV-T11-03 | §06 um einen Fehlercode für technische Nichtverfügbarkeit ausserhalb der Privacy Engine ergänzen. | Siehe OP-T11-01; `PRIVACY_UNAVAILABLE` beschreibt einen Zählerausfall falsch. Deckt sich mit API-ABW-01. |

## Offene Punkte

| ID | Offener Punkt | Optionen | Empfehlung | Wirkung auf T11 |
|---|---|---|---|---|
| OP-T11-01 | §06 nennt keinen Code für «Zählerdienst nicht erreichbar». | (a) 503 `SERVICE_UNAVAILABLE` als neuer Code (API-ABW-01, Architekturvalidierung F05); (b) 503 `PRIVACY_UNAVAILABLE` ohne neuen Code | (a) | G-01, G-02 prüfen bis zum Entscheid nur Status 503 und die Zähler |
| OP-T11-02 | Budgetmodell fehlt: Einheit (Anfragen, Tokens, Kosten), Höhe der Reservation, Rückbuchung bei Providerfehler, Abrechnung ohne `usage` (GAP-RA-13). | zu spezifizieren in COST-02 | Reservation nach oberer Schätzung, Abrechnung nach `usage`, ohne `usage` gilt die Reservation | D-06, A-06 prüfen nur «nie überzogen»; «genau k» gilt für die Testeinheit aus A-T11-02 |
| OP-T11-03 | Tagesgrenze des Budgets: UTC oder Zeitzone des Tenants; Bedeutung von `Retry-After` bei Budgeterschöpfung (kann Stunden betragen). | (a) UTC; (b) `Europe/Zurich`; (c) je Tenant | (a) für den MVP | D-04 stellt die Uhr um 25 h vor und ist damit unabhängig vom Entscheid |
| OP-T11-04 | Welche abgelehnten Anfragen verbrauchen Rate oder Budget (400, 413, 403 `POLICY_BLOCKED`, 502 bei offenem Breaker)? | (a) Rate zählt alle authentisierten Anfragen, Budget nur Provideraufrufe; (b) beides nur Provideraufrufe | (a) | G-09 und I-02 prüfen bis dahin nur Obergrenzen |
| OP-T11-05 | Verhalten bei Zählerausfall nach dem Provideraufruf (Abrechnung nicht schreibbar): Antwort ausliefern oder sperren? | (a) Antwort ausliefern, Reservation bleibt als Verbrauch stehen, Alarm; (b) 503 und Antwort verwerfen | (a), weil der Versand nicht rückgängig zu machen ist (§03 Fail closed, letzter Satz) | G-03 lässt 200 und 503 zu |
| OP-T11-06 | Parameter fehlen: Rate-Fenster und Bezugsgrösse, Concurrencylimit, Grösse und Einheit der Warteschlange, Schwelle und Öffnungszeit des Breakers, Lastprofil und Zielwerte (N-18, GAP-QA-08, GAP-SCL-04). | Festlegung durch Track Performance und ADR-012 vor Sprint S3 | – | Testwerte aus 3.2 bleiben gültig, weil alle Limits Konfiguration sind; G-10 hat noch keine Zielwerte |
| OP-T11-07 | Reihenfolge der Vorprüfungen ist nicht einheitlich: INV-36 nennt «Authentisierung, Rate-Limit, Schema, Grösse», der API-Vertragsentwurf bricht das Lesen des Bodys zuerst ab. | (a) Grösse beim Lesen zuerst, dann Auth, Rate, Schema; (b) Reihenfolge laut INV-36 | (a), weil der Body ohnehin begrenzt gelesen werden muss; INV-36 entsprechend präzisieren | B-09 lässt 401 und 413 zu |
| OP-T11-08 | Default für fehlendes `max_tokens` ist nicht festgelegt (API-019). | (a) Pflichtfeld; (b) Default je Route, höchstens 2048 | (b) | K-05 lässt 200 und 400 zu |
| OP-T11-09 | Soll 429 zwischen Rate, Concurrency und Budget unterscheiden (`details.reason`, API-ABW-19)? §06 kennt nur `RATE_LIMITED`. | (a) `details.reason`; (b) nur Code | (a) | Felder `reason_assumed` werden erst nach dem Entscheid hart geprüft |
