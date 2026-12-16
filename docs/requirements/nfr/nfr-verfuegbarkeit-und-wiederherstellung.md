# Nichtfunktionale Anforderungen: Verfügbarkeit und Wiederherstellung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §03 «Fail closed», §04 «Audit und Fehler», §05 «Retention», §06 «Fehlervertrag» und Health-Endpunkte, §08 «Varianten» und «Initiale technische Ziele», §10 T03/T12/T14/T15/T16; NFR-001, NFR-005, NFR-006, NFR-SCL-01/-02, NFR-LAT-10, GAP-INF-06, OP-FK-02

## 1. Zweck und Abgrenzung

Dieses Dokument präzisiert drei Zielwerte aus Master v0.2 §08: 99.5 % Gateway-Verfügbarkeit monatlich (Provider separat), RPO ≤ 24 h und RTO ≤ 4 h für persistente Metadaten. Es legt fest, was als verfügbar zählt, wie gemessen wird und wie die Wiederherstellung nachgewiesen wird.

Es ersetzt NFR-001, NFR-005 und NFR-006 aus `docs/requirements/anforderungskatalog-teil-b.md` nicht, sondern verfeinert sie (Zuordnung in Abschnitt 8). Backup-Verfahren, Restore-Ablauf (RB-05) und Alarmierung stehen in `docs/infrastructure/infrastrukturplanung.md` Abschnitte 10 und 11 und werden hier nur referenziert.

Kennzeichnung der Zielwerte:

| Kürzel | Bedeutung |
|---|---|
| **[S]** | wörtlich aus der Master-Spezifikation v0.2 belegt (Kapitel angegeben) |
| **[V]** | Vorschlag dieses Dokuments mit Begründung; gilt erst nach Freigabe |
| **[A]** | Annahme, die ein anderes Konzeptdokument bereits getroffen hat (Quelle angegeben) |

Die Spezifikation nennt die drei Werte als «initiale technische Ziele (zu messen)». Sie sind Messgrössen für den Pilot und keine Zusage an Kunden, solange E-06 (Supportzeiten) nicht entschieden ist.

Geltung für den Demo-Schnitt D1 (Team-Charter Abschnitt 13: ein Prozess, SQLite, keine Backups, kein produktiver Betrieb) **[V]**:

| Anforderung | Im Demo D1 |
|---|---|
| NFR-AVL-01, -02, -04, -06, -07, -09 bis -14 | nicht anwendbar; kein Monatsbericht, keine Restore-Übung |
| NFR-AVL-03 | anwendbar als Test für Z1, Z2 und Z3: z. B. Klassifizierer zugeschaltet und gestoppt oder SQLite-Datei nicht lesbar → 503, kein Aufruf des Demo-Anbieters |
| NFR-AVL-05, -15 | anwendbar in vereinfachter Form: `ready` prüft Datenbank, Audit-Schreibpfad und, falls zugeschaltet, den Klassifizierer |
| NFR-AVL-08 | nicht anwendbar; Fehler erscheinen nur im Protokoll der Demo (ohne Rohtexte) |

## 2. Begriffe

| Begriff | Festlegung |
|---|---|
| Gateway | Data Plane vom TLS-Ingress bis zur Übergabe an den Provider-Router und von der Provider-Antwort bis zur Auslieferung, einschliesslich Authentisierung, Limits, Policy, Regelprüfung, lokalem Klassifizierer, Transformation, Output-Filter und Audit (§02 Request Lifecycle, Schritte 1 bis 8). **[V]**: Die Spezifikation definiert «Gateway-Verfügbarkeit» nicht; die Control Plane (Admin-Oberfläche, `/api/v1/…`) wird getrennt ausgewiesen (NFR-AVL-06). |
| Provider | Externer oder lokaler generativer Modellendpunkt hinter dem Router. Seine Verfügbarkeit wird getrennt gemessen (§08: «Provider separat»). |
| Prüfanfrage | Synthetische Anfrage eines eigenen Prüfmandanten in festem Intervall (Abschnitt 4.1). |
| Messminute | Eine Kalenderminute in UTC. Sie ist «gut», «Ausfall», «ausgeschlossen» oder «nicht gemessen». |
| Ausfallminute | Messminute, in der die Prüfanfrage scheitert (Kriterien in 4.1). |
| Wartungsfenster | Angekündigter Zeitraum, in dem die Data Plane gezielt gesperrt ist (Abschnitt 3.3). |
| RPO | Abstand zwischen Störungszeitpunkt und dem jüngsten Datensatz, der nach der Wiederherstellung vorhanden ist. |
| RTO | Dauer von der Störungserklärung bis zur ersten guten Prüfanfrage nach Freigabe der Data Plane (Abschnitt 6.2). |

## 3. Verfügbarkeitsdefinition

### 3.1 Formel

Für einen Kalendermonat (Monatsgrenzen in UTC, passend zu den UTC-Zeitstempeln aus §05):

```
T  = Anzahl Minuten des Monats
W  = ausgeschlossene Minuten (Abschnitt 3.3)
D  = Ausfallminuten ausserhalb von W
A  = (T − W − D) / (T − W)          Verfügbarkeit, Ziel A ≥ 0.995 [S, §08]
B  = 0.005 × (T − W)                zulässiges Ausfallbudget in Minuten
```

Regeln:

1. Messintervall 60 Sekunden; jede Messminute enthält genau eine Prüfanfrage je Messpunkt. **[V]** Begründung: Bei einem Budget von rund 216 Minuten löst eine Minute genügend fein auf; ein kürzeres Intervall belastet den Klassifizierer einer kleinen Pilotinstanz unnötig.
2. Es gibt keine Glättung: Eine einzelne gescheiterte Prüfanfrage ergibt eine Ausfallminute. **[V]**
3. Bei zwei Messpunkten zählt die Minute als Ausfall, wenn beide scheitern; scheitert nur einer, zählt sie als gut und wird als Teilstörung ausgewiesen. **[V]**
4. Minuten ohne Messung (Messsystem gestört) werden mit dem internen Bereitschaftssignal aus 4.2 bewertet. Fehlt auch dieses, zählt die Minute als Ausfall. Übersteigen die nicht gemessenen Minuten 1 % von T, gilt der Monatsbericht als nicht aussagekräftig und das Ziel als nicht nachgewiesen. **[V]**
5. Der Monatsbericht weist A immer zweimal aus: mit Ausschlüssen (W wie definiert) und ohne Ausschlüsse (W = 0). **[V]** Begründung: Die Spezifikation kennt keine Ausschlüsse; der zweite Wert zeigt die Erreichbarkeit aus Kundensicht ungeschönt.

### 3.2 Ausfallbudget für 99.5 %, nachgerechnet

Befehl: `python3 -c "for d in (28,29,30,31): m=d*1440; print(d, m, round(m*0.005,1), round(m*0.001,2))"`

Ergebnis (W = 0; Ausgabe `28 40320 201.6 40.32` usw.):

| Monatslänge | Minuten T | Budget bei 99.5 % **[S]** | Budget bei 99.9 % (nur Ausbauvorschlag) |
|---|---|---|---|
| 28 Tage | 40'320 | 201.6 min (3 h 21.6 min) | 40.32 min |
| 29 Tage | 41'760 | 208.8 min (3 h 28.8 min) | 41.76 min |
| 30 Tage | 43'200 | 216.0 min (3 h 36 min) | 43.20 min |
| 31 Tage | 44'640 | 223.2 min (3 h 43.2 min) | 44.64 min |

Da nur ganze Ausfallminuten gezählt werden, ist das Budget praktisch auf ganze Minuten abzurunden (z. B. 201 min bei 28 Tagen).

Der Wert für 30 Tage deckt sich mit den «rund 3.6 h» aus der Infrastrukturplanung, Abschnitt 16.

Folge für die Wiederherstellung: Ein RTO von 4 h entspricht 240 Minuten und übersteigt das Monatsbudget jeder Monatslänge. Ein einziger Schadenfall, der das RTO ausschöpft, verfehlt das Monatsziel (GAP-INF-06): In einem Monat mit 30 Tagen ergibt er ohne weitere Ausfälle höchstens A = 1 − 240 / 43'200 = 99.444 %, also mindestens 24 Minuten über dem Budget; die Erkennungszeit t1 − t0 (Abschnitt 6.2) zählt zusätzlich als Ausfall, weil das RTO erst ab der Störungserklärung läuft (Befehl: `python3 -c "print(round(1-240/43200,5), 240-216)"`, Ergebnis `0.99444 24`). Dieses Dokument löst den Widerspruch nicht auf, sondern legt ihn als offenen Punkt OP-01 vor.

### 3.3 Ausschlüsse

| Nr. | Zustand | Ausgeschlossen (zählt zu W)? | Begründung |
|---|---|---|---|
| X1 | Ausfall oder Fehler des Providers | Nicht Teil der Messung: Die Prüfanfrage läuft über eine Prüfroute ohne externen Provider (4.1). Providerwerte stehen getrennt im Bericht. | **[S]** §08 «Provider separat» |
| X2 | Angekündigtes Wartungsfenster | ja, höchstens 240 Minuten je Monat, Ankündigung mindestens 5 Arbeitstage vorher, ausserhalb der Supportzeiten | **[V]** Die Spezifikation regelt Wartung nicht. Migrationen nach dem Muster expand/contract (§08 CI/CD) sollen den Normalfall ohne Sperre ermöglichen; die Obergrenze verhindert, dass Ausschlüsse das Ziel aushöhlen. |
| X3 | Notfallwartung (z. B. Sicherheitsupdate) mit Ankündigung unter 5 Arbeitstagen | nein, zählt als Ausfall | **[V]** Aus Kundensicht ist der Dienst ungeplant gesperrt. |
| X4 | Gezielte Sperre wegen Sicherheits- oder Datenschutzvorfall (§04 Incident Response: «betroffene Route abschalten») | nein, zählt als Ausfall; im Bericht mit Vermerk «Schutzmassnahme» | **[V]** Die Sperre ist richtig, der Dienst ist trotzdem nicht nutzbar. Kein Anreiz, eine Sperre aus Rücksicht auf die Kennzahl zu verzögern: siehe Regel R3 in Abschnitt 5. |
| X5 | Sperre eines einzelnen Mandanten, einer einzelnen Route oder eines Schlüssels | nicht Teil der Messung, solange der Prüfmandant nicht betroffen ist | Mandantenbezogene Sperren sind Betriebsentscheide, kein Ausfall des Gateways. |
| X6 | Ausfälle beim Kunden (Netz, Endgerät, Kunden-IdP in Variante B, Kunden-Hardware in Variante B) | ja | Liegt ausserhalb des Einflussbereichs des Betreibers; für Variante B siehe Abschnitt 7. |
| X7 | Höhere Gewalt, Ausfall des gesamten Rechenzentrums | Entscheid offen (OP-02) | Vertragsfrage, keine technische Festlegung. |

## 4. Messverfahren

### 4.1 MV-1: Synthetische Prüfanfrage (führende Messgrösse)

| Merkmal | Festlegung |
|---|---|
| Endpunkt | `POST /v1/chat/completions` über den öffentlichen TLS-Ingress, mit API-Key eines Servicekontos des Prüfmandanten (§06) |
| Route | Prüfroute `probe-echo` auf einen Echo-Adapter innerhalb der Instanz; kein externer Provider, keine Providerkosten. **[V]**, braucht einen Architekturentscheid (OP-03). |
| Inhalt P1 | Fester synthetischer Text mit einem Namen und einer Adresse der Domain `example.test`; Erwartung: HTTP 200, Antwort enthält die Platzhalter `[PERSON_1]` und `[EMAIL_1]`, keinen Originalwert, Header `X-Privacy-Decision` und `X-Policy-Version` gesetzt |
| Inhalt P2 | Fester synthetischer Text mit rechnerisch gültiger, erfundener AHV-Nummer; Erwartung: HTTP 403 `POLICY_BLOCKED`. P2 läuft alle 5 Minuten. **[V]** P2 prüft, dass das Gateway nicht fälschlich durchlässt; ein 200 auf P2 ist ein Sicherheitsalarm und zählt als Ausfall. |
| Zeitlimit | 10 Sekunden bis zur vollständigen Antwort. **[V]** Begründung: Die Prüfroute hat keine Providerzeit. Eingabepfad p95 ≤ 5 s (§08, NFR-SCL-01) plus Output-Prüfung p95 ≤ 2.5 s (NFR-SCL-02, Vorschlag) ergeben 7.5 s; der Rest ist Reserve. Das Limit liegt bewusst weit unter der Gesamt-Deadline von 100 s (Architekturvalidierung 7.5, Startwert): Eine Prüfanfrage, die dauernd über 10 s braucht, gilt aus Kundensicht als nicht nutzbar. Wird nach dem Modellbenchmark überprüft (NFR-004). |
| Gescheitert | Verbindungs- oder TLS-Fehler, Zeitlimit überschritten, jeder Status 5xx, 401/403 auf P1, 429 auf P1 (das Limit des Prüfmandanten liegt über der Prüflast), Antwort ohne erwartete Platzhalter oder mit Originalwert |
| Messpunkt Variante A | ausserhalb des Rechenzentrums der Instanz; für den Pilot ein Messpunkt, im Ausbau zwei unabhängige **[V]** |
| Messpunkt Variante B | Prüfdienst im Kundennetz, Teil des Lieferpakets, ohne Verbindung nach aussen (Abschnitt 7) |
| Datenschutz | Nur der feste synthetische Text. Die Prüfanfrage durchläuft Audit und Zähler wie jede Anfrage; ihre Ereignisse tragen den Prüfmandanten und erscheinen in keiner Kundenauswertung. Ergebnis der Messung: Zeit, Status, Fehlercode, Dauer; kein Antworttext. |

Was MV-1 abdeckt: Ingress, Authentisierung, Zähler, Policy-Laden, Regelprüfung, Klassifizierer, Transformation, Egress-Recheck, Router, Output-Filter, Auditstart und Auditabschluss. Was MV-1 nicht abdeckt: Secret Store und Egress-Proxy für externe Routen, OIDC-Login, Admin-Oberfläche. Dafür gelten MV-3 und NFR-AVL-06.

Lässt der Architekturentscheid keine Prüfroute in Produktion zu, misst MV-1 ersatzweise über `POST /api/v1/privacy/preview` (§06: kein Provideraufruf, keine Persistenz). Dann fehlen Router und Auditabschluss in der Messung; das ist im Monatsbericht auszuweisen.

### 4.2 MV-2: Health-Endpunkte (interne Zweitmessung)

`GET /health/live` und `GET /health/ready` sind gemäss §06 intern und liefern keine Konfigurationsdetails. Sie sind deshalb nicht die führende Messgrösse, sondern dienen der Orchestrierung, der Alarmierung und als Ersatzsignal nach Regel 4 in Abschnitt 3.1.

| Endpunkt | Bedeutung | Abfrage |
|---|---|---|
| `/health/live` | Prozess läuft und antwortet | Container-Healthcheck |
| `/health/ready` | Die Data Plane kann Anfragen vollständig verarbeiten: Datenbank lesbar, Audit schreibbar, Klassifizierer mit gepinntem Digest erreichbar, Zählerdienst erreichbar **[A]** (Architekturvalidierung AE-27) | alle 15 Sekunden aus dem Managementnetz **[V]** |

Regel: `ready` ist entweder erfüllt oder nicht; es gibt keinen Zustand «eingeschränkt bereit», der Anfragen ohne Klassifizierer oder ohne Audit annimmt (§08: «keine Fail-open-Option»).

### 4.3 MV-3: Zähler aus dem Echtverkehr (Provider und Teilstörungen)

Aus den Metadaten-Metriken (§08 Beobachtbarkeit: Providerstatus, Detector-Timeouts, Auditfehler) werden je Monat ausgewiesen:

- Providerverfügbarkeit je Route: `1 − (Antworten 502 PROVIDER_ERROR + 504 PROVIDER_TIMEOUT) / (Anfragen mit Providerkontakt)`. Kein Zielwert, da die Spezifikation keinen nennt; reine Ausweisung.
- Anteil fail-closed-Antworten (Status 503 nach Fehlercode) an allen Anfragen.
- Labels nur `route`, `code`, `stage`; keine Inhalte, keine Namen (§08).

### 4.4 MV-4: Störungstest

Jeder Zustand aus Abschnitt 5 wird in der Integrationsumgebung gezielt herbeigeführt (Dienst stoppen, Verbindung trennen). Geprüft wird: erwarteter Fehlercode, keine Verbindung am Fake Provider, `ready` meldet nicht bereit, Alarm ausgelöst. Deckt T03, T10, T14 und T16 ab.

### 4.5 MV-5: Restore-Übung

Siehe Abschnitt 6.2 (T12).

## 5. Entscheidungstabelle: Zustand, Wertung, Fehlercode

Fehlercodes mit **[S]** stehen im Fehlervertrag §06. Codes mit **[A]** stammen aus `docs/architecture/architekturvalidierung.md` (Fehlermatrix F05, F07, F08, F16, F23) und sind dort als Vorschlag markiert; siehe Änderungsvorschlag ÄV-1. Der Fehlerkatalog (`docs/design/api/fehlerkatalog.md`, OP-FK-02) empfiehlt für dieselben Zustände stattdessen `SERVICE_UNAVAILABLE` und `INTERNAL_ERROR`. Dieser Widerspruch ist offen (OP-08); die Wertung «Ausfall ja/nein» hängt nicht davon ab.

| Nr. | Zustand | Verhalten | HTTP / Code | Provider kontaktiert | Zählt als Ausfall des Gateways? |
|---|---|---|---|---|---|
| Z1 | Klassifizierer nicht erreichbar, Timeout, OOM, Warteschlange voll, Resultat ungültig | fail closed (§03, T03, T16) | 503 `PRIVACY_UNAVAILABLE` **[S]** | nein | ja |
| Z2 | Datenbank nicht erreichbar: Policy oder Modellfreigabe nicht ladbar | blockieren (§02 Schritt 3) | 503 `POLICY_UNAVAILABLE` **[A]** | nein | ja |
| Z3 | Auditstart nicht schreibbar | keine externe Anfrage (§04) | 503 `AUDIT_UNAVAILABLE` **[A]** | nein | ja |
| Z4 | Auditabschluss nach Versand nicht schreibbar | Antwort nicht freigeben, Alarm, Start-Ereignis bleibt (§04, T14) | 503 `AUDIT_UNAVAILABLE` **[A]** | ja | ja |
| Z5 | Zählerdienst (Rate-Limit) nicht erreichbar | fail closed (§08 «keine Fail-open-Option») | 503 `SERVICE_UNAVAILABLE` **[A]** | nein | ja |
| Z6 | Output-Filter nicht verfügbar oder Resultat ungültig | Antwort sperren (§03) | 503 `PRIVACY_UNAVAILABLE` **[S]** | ja | ja |
| Z7 | Provider nicht erreichbar, Fehler oder ungültige Antwort | sicherer Fehler, keine Ausweichroute (T10) | 502 `PROVIDER_ERROR` **[S]** | ja oder Versuch | nein; Providerwert in MV-3 |
| Z8 | Provider antwortet nicht rechtzeitig | kein Retry (§06) | 504 `PROVIDER_TIMEOUT` **[S]** | ja | nein; Providerwert in MV-3 |
| Z9 | Secret Store oder KMS nicht erreichbar | externe Route nicht nutzbar, keine Anfrage ohne gültigen Schlüssel | 503, Code offen (OP-04) | nein | ja für externe Routen; von MV-1 nicht erfasst, Ausweisung über MV-3 und Alarm |
| Z10 | Ingress, TLS oder Gateway-Prozess nicht erreichbar | keine Antwort | Verbindungsfehler oder 502 des Ingress | nein | ja |
| Z11 | Wartungsmodus (auch während Restore, RB-05 Schritt 1) | alle Anfragen blockiert | 503 `SERVICE_UNAVAILABLE` **[V]** mit `Retry-After` (Code in der Architekturvalidierung nur für Überlast vorgeschlagen, Wartung dort nicht geregelt) | nein | angekündigt: ausgeschlossen (X2); sonst ja |
| Z12 | Limit des Mandanten erreicht | ablehnen | 429 `RATE_LIMITED` mit `Retry-After` **[S]** | nein | nein |
| Z13 | Policy sperrt die Anfrage, Sprache unbekannt, Text überschreitet das Prüflimit des Klassifizierers | sperren | 403 `POLICY_BLOCKED` **[S]**; Body über 64 KiB dagegen 413 `PAYLOAD_TOO_LARGE` **[S]** | nein | nein; bestimmungsgemässe Funktion |
| Z14 | Identitätsprovider nicht erreichbar | kein neuer Login im Webchat und in der Admin-Oberfläche; API-Keys funktionieren weiter | 401 bzw. Fehlerseite | – | nein für die Data-Plane-Kennzahl; zählt für NFR-AVL-06 |
| Z15 | Überlast: Gesamtkapazität erschöpft, Prüfanfrage scheitert | kontrollierte Ablehnung (T11) | 503 `SERVICE_UNAVAILABLE` **[A]** (Architekturvalidierung, Fehlerklasse `Overloaded`) bzw. bei Überlast des Detektors `PRIVACY_UNAVAILABLE` **[S]**, jeweils mit `Retry-After` | nein | ja |

Regeln zur Tabelle:

- R1: Ein fail-closed-Zustand ist sicherheitlich korrektes Verhalten und zugleich ein Ausfall. Beides wird ausgewiesen: Die Verfügbarkeitskennzahl sinkt, der Sicherheitsnachweis (null Anfragen am Provider in Z1 bis Z3, Z5) bleibt erfüllt.
- R2: Kein Zustand darf die Kennzahl verbessern, indem Prüfungen übersprungen werden. Eine Betriebsart ohne Klassifizierer, ohne Audit oder ohne Zähler existiert nicht (§08).
- R3: Sperren nach §04 Incident Response werden ohne Rücksicht auf das Ausfallbudget ausgelöst. Das Budget ist kein Entscheidungskriterium im Runbook.
- R4: Automatische Wiederholung durch das Gateway nur vor dem Versand und nur für eindeutig nicht gesendete Anfragen (§06). Clients dürfen 503 mit `Retry-After` wiederholen; nach Z4, Z6 und Z8 ist eine Wiederholung eine neue, möglicherweise doppelt verrechnete Anfrage (§06).

## 6. Wiederherstellung

### 6.1 RPO und RTO je Datenbestand

Die Spezifikation definiert «persistente Metadaten» nicht. Dieses Dokument versteht darunter alle Tabellen aus §05 (PostgreSQL, keine Textpayloads) **[V]**. Für sie gelten RPO ≤ 24 h und RTO ≤ 4 h **[S, §08]**. Für Bestände ausserhalb der Datenbank nennt die Spezifikation keine Werte; dort stehen Vorschläge.

| Nr. | Datenbestand | Ort | RPO Pilot | RTO Pilot | Ausbau (nur Vorschlag) | Nachweis |
|---|---|---|---|---|---|---|
| DB-1 | Metadaten-Audit: `request_events`, `admin_events` | PostgreSQL | ≤ 24 h **[S]** | ≤ 4 h **[S]** | RPO ≤ 1 h mit durchgehender WAL-Archivierung **[V]** | MV-5, Markierungsereignisse |
| DB-2 | Policies und Aktivierungen: `policies`, `policy_activations` | PostgreSQL | ≤ 24 h **[S]**; zusätzlich Regel W1 | ≤ 4 h **[S]** | wie DB-1 | MV-5, Abgleich nach RB-05 Schritt 4 |
| DB-3 | Mandanten, Identitäten, Servicekonten, `api_keys`, `provider_configs`, `model_routes` | PostgreSQL | ≤ 24 h **[S]**; zusätzlich Regel W1 | ≤ 4 h **[S]** | wie DB-1 | MV-5; widerrufener Schlüssel bleibt nach Restore ungültig |
| DB-4 | Nutzung und Löschaufträge: `usage_daily`, `deletion_jobs` | PostgreSQL | ≤ 24 h **[S]**; Löschaufträge zusätzlich Regel W2 | ≤ 4 h **[S]** | wie DB-1 | MV-5, Löschabgleich nach RB-05 Schritt 3 |
| K-1 | Konfiguration: IaC, Compose-Bundle, Policy-Mindestregeln der Plattform, Image- und Modell-Digests | Git und freigegebene Registry | 0 für freigegebenen Stand **[V]**: Es wird nur ausgerollt, was versioniert ist | im RTO von 4 h enthalten **[V]** | – | Neuaufbau der Instanz aus IaC in der Übung |
| K-2 | Modellartefakte und Images | Registry; in Variante B lokale Kopie beim Kunden | 0 (unveränderlich, über Digest reproduzierbar) **[V]** | im RTO von 4 h enthalten **[V]** | – | Digest-Vergleich nach Neuaufbau; T15 für Variante B |
| S-1 | Provider-Schlüssel | Secret Store / KMS (§04) | ≤ 24 h **[V]**, gleich wie Metadaten, damit ein Restore keinen jüngeren Verweis `secret_ref` ohne Geheimnis hinterlässt | ≤ 4 h **[V]** | – | Übung: Route nach Restore mit Verbindungstest (§07) geprüft |
| S-2 | Plattformgeheimnisse: API-Key-Pepper, DB-Passwörter, Sitzungsschlüssel, OIDC-Client-Secret | Secret Store | 0 **[V]**: Der Pepper ändert sich nur bei geplanter Rotation; sein Verlust macht alle API-Keys ungültig | ≤ 4 h **[V]** | – | Übung: bestehender Test-API-Key authentisiert nach Restore |
| S-3 | Backup-Schlüssel | KMS und zusätzlich offline hinterlegt **[A]** (Infrastrukturplanung Abschnitt 10) | 0 **[V]** | innerhalb RTO verfügbar **[V]** | – | Übung verwendet den hinterlegten Schlüssel |
| Z-1 | Zähler und Limits im Zählerdienst | flüchtig, nicht gesichert **[A]** | entfällt | Neuaufbau aus `usage_daily` im RTO enthalten | – | Übung: Budgets nach Restore nicht höher als vor dem Ausfall |
| R-1 | Rohprompts, Antworten, Mappings | nicht gespeichert (§05: 0 Tage) | entfällt | entfällt | – | T08 |

Regeln zur Wiederherstellung:

- W1: Der wiederhergestellte Stand darf nie freizügiger sein als der Stand vor dem Ausfall. Widerrufe von Schlüsseln, Deaktivierungen von Routen, Sperren von Mandanten und Policy-Aktivierungen nach dem Wiederherstellungszeitpunkt werden aus einem Journal ausserhalb der Datenbank erneut angewandt; bis zur Bestätigung durch eine berechtigte Person bleibt die externe Route betroffener Mandanten gesperrt **[A]** (Infrastrukturplanung Abschnitt 10, GAP-INF-03). Für diese Vorgänge gilt damit faktisch RPO 0 **[V]**.
- W2: Abgeschlossene Löschaufträge werden nach dem Restore erneut ausgeführt (§05: «restore mit erneuter Anwendung von Löschaufträgen»).
- W3: Die Lücke im Audit zwischen Wiederherstellungszeitpunkt und Ausfall wird mit Zeitraum im Restore-Protokoll und als Admin-Ereignis festgehalten **[A]**. Ob bis zu 24 h Audit-Verlust für den Pilot annehmbar sind, ist offen (OP-05).
- W4: Backups werden verschlüsselt und 30 Tage aufbewahrt (§04, §05).

### 6.2 MV-5: Restore-Übung (T12)

| Merkmal | Festlegung |
|---|---|
| Ausgangslage | leere Zielumgebung, verschlüsseltes Backup, Runbook RB-05, ausschliesslich synthetische Daten |
| Markierung | Vor der Übung schreibt ein Skript alle 10 Minuten ein synthetisches Admin-Ereignis mit bekanntem Zeitstempel. **[V]** |
| Störungszeitpunkt t0 | protokollierter Zeitpunkt, an dem die Quelle abgeschaltet wird |
| Störungserklärung t1 | Zeitpunkt des Eintrags im Störungsprotokoll (Beginn der RTO-Messung, wie M-04 im Anforderungskatalog) |
| Ende t2 | erste gute Prüfanfrage P1 und erwartete Sperre auf P2 nach Freigabe durch zwei Personen (RB-05 Schritt 7) |
| RTO gemessen | t2 − t1; zusätzlich ausgewiesen: Erkennungszeit t1 − t0 |
| RPO gemessen | t0 − Zeitstempel des jüngsten wiederhergestellten Markierungsereignisses |
| Bestanden | RTO ≤ 4 h, RPO ≤ 24 h, Regeln W1 und W2 an je einem Testfall nachgewiesen (widerrufener Schlüssel bleibt ungültig; gelöschter Testmandant bleibt gelöscht), RLS aktiv und erzwungen, Integritätsprüfung des Audits bestanden |
| Häufigkeit Pilot | einmal vor Pilotbeginn (§12 «Recovery-Übung») und vor jedem Release (§08 Release Gate «Restore-Protokoll») **[S]** |
| Häufigkeit Ausbau | zusätzlich vierteljährlich als vollständige Übung mit gemessenem RTO in der Produktionszone mit hinterlegtem Schlüssel **[V]**; die monatliche Test-Wiederherstellung der echten Backups aus der Infrastrukturplanung (Abschnitt 10, Annahme) bleibt davon unberührt |
| Protokoll | Datum, Variante (A oder B), Backup-Zeitpunkt, t0, t1, t2, gemessenes RPO und RTO, Abweichungen, Namen nur als Rollen; Ablage im Repo ohne Rohdaten (§10 Release Gates) |

Die Übung misst das Verfahren. Sie belegt nicht, dass ausserhalb der Supportzeiten innert 4 h wiederhergestellt wird; das hängt von E-06 ab (OP-01).

## 7. Varianten

| Aspekt | A: Managed SaaS | B: Single-Tenant On-Prem |
|---|---|---|
| Betreiber | LeLu KLG | Kunde; LeLu liefert Paket, Runbooks und Prüfdienst |
| Ziel 99.5 % | Messgrösse des Betreibers, Monatsbericht je Instanz **[S]** | Auslegungsziel des Pakets. LeLu kann es nicht messen, weil die Instanz ohne Telemetrie und ohne Lizenz-Heartbeat läuft (§08). Der Kunde misst mit dem mitgelieferten Prüfdienst. **[V]** |
| Messpunkt MV-1 | ausserhalb des Rechenzentrums | im Kundennetz, ohne Verbindung nach aussen; Ergebnisse bleiben beim Kunden |
| Provider | getrennt ausgewiesen | Standard ohne externe Route (§08); lokaler Generationsserver wird wie ein Provider getrennt ausgewiesen |
| Ausschlussregeln (3.3) | X1 bis X7; X6 betrifft nur Netz und Endgerät des Kunden und wird von MV-1 ohnehin nicht erfasst | X1 bis X7; X6 umfasst zusätzlich Hardware, Netz, Strom, Kunden-IdP und Kunden-Secret-Store, die beim Kunden liegen |
| Backup | Verfahren gemäss Infrastrukturplanung Abschnitt 10 | verschlüsselter Dump auf ein Kundenziel; Intervall mindestens alle 12 h **[A]**; ohne WAL-Archivierung entspricht der mögliche Datenverlust einem Dump-Intervall (GAP-INF-13) |
| RPO ≤ 24 h | Betreiber weist nach | erfüllt, wenn der Kunde das vorgegebene Intervall einhält; Paket alarmiert lokal bei ausbleibendem Dump |
| RTO ≤ 4 h | Betreiber weist in der Übung nach | gilt für das Verfahren auf bereitstehender Ersatzhardware; Beschaffung von Hardware ist nicht enthalten **[V]** |
| Nachweis | Restore-Protokoll vor Release | Restore-Übung bei Abnahme der Installation; zusätzlich Offline-Installations- und Upgrade-Test und T15 (§08 Release Gate, §10) |
| Wartung | Fenster nach X2 | Kunde bestimmt die Fenster; Upgrade offline nach Runbook |

## 8. Anforderungen

Verfahren: MV-1 bis MV-5 aus den Abschnitten 4 und 6.2. «Verfeinert» nennt die betroffene Katalog-Anforderung.

| ID | Anforderung | Erfüllungskriterium | Messverfahren | Zielwert Pilot | Zielwert Ausbau | Bezug Master v0.2 |
|---|---|---|---|---|---|---|
| NFR-AVL-01 | Die Data Plane erreicht die monatliche Verfügbarkeit A nach Abschnitt 3.1. Verfeinert NFR-001. | Monatsbericht weist A mit und ohne Ausschlüsse aus; A mit Ausschlüssen ≥ Zielwert | MV-1 | 99.5 % **[S]**; Budget 216 min je 30 Tage | 99.9 % **[V]**: erst mit zweiter Gateway-Instanz, Datenbank-Replikat, zweitem Inferenzhost und durchgehender Bereitschaft erreichbar; Entscheid nach Pilotmessung | §08 Ziele |
| NFR-AVL-02 | Die Verfügbarkeit wird mit einer synthetischen Prüfanfrage von aussen gemessen, die den ganzen Eingabe- und Ausgabepfad durchläuft. | Messreihe lückenlos; nicht gemessene Minuten ≤ 1 % des Monats | MV-1 | Intervall 60 s, ein Messpunkt **[V]** | Intervall 60 s, zwei unabhängige Messpunkte **[V]** | §08 Ziele («zu messen»), §06 |
| NFR-AVL-03 | Jeder fail-closed-Zustand der Tabelle in Abschnitt 5 liefert den dort genannten Fehlercode, kontaktiert vor dem Versand keinen Provider und zählt gemäss Tabelle. | Störungstest je Zustand Z1 bis Z6, Z9 bis Z11: Code stimmt, null Verbindungen am Fake Provider (ausser Z4, Z6), `ready` nicht erfüllt | MV-4 | 100 % der Zustände bestanden **[S]** (T03, T14, T16: «kein Provideraufruf») | unverändert | §03 Fail closed, §04 Audit, §06 Fehlervertrag, §10 |
| NFR-AVL-04 | Providerausfälle werden getrennt von der Gateway-Verfügbarkeit ausgewiesen und lösen keine Ausweichroute aus. | Monatsbericht enthält Providerverfügbarkeit je Route; Test T10 zeigt keinen Wechsel von Route oder Region | MV-3, MV-4 | Ausweisung je Route; kein Zielwert (Spezifikation nennt keinen) | Zielwert je Route erst nach Providervertrag **[V]** | §08 Ziele, §02 Schritt 6, §10 T10 |
| NFR-AVL-05 | `/health/ready` ist nur erfüllt, wenn Datenbank, Audit-Schreibpfad, Klassifizierer mit gepinntem Digest und Zählerdienst erreichbar sind; die Endpunkte sind nur intern erreichbar und geben keine Konfigurationsdetails aus. | Störungstest: `ready` wechselt nach Ausfall jeder Abhängigkeit innert 30 s auf nicht bereit **[V]**; Abruf von aussen scheitert; Antwort enthält nur den Status | MV-2, MV-4 | 30 s **[V]** (zwei Abfrageintervalle zu 15 s) | unverändert | §06 Control Plane, §08 Beobachtbarkeit |
| NFR-AVL-06 | Die Verfügbarkeit von Control Plane und Webchat-Login wird getrennt gemessen und ausgewiesen. | Monatsbericht enthält den Wert; Prüfung alle 5 Minuten über `GET /api/v1/me` mit Servicekonto des Prüfmandanten **[V]** | wie MV-1, eigener Zähler | Ausweisung ohne Zielwert **[V]**: Die Spezifikation nennt nur die Gateway-Verfügbarkeit | 99.5 % **[V]** | §02 (getrennte Daten- und Admin-Ebene), §06 |
| NFR-AVL-07 | Wartungsfenster werden angekündigt, begrenzt und im Bericht einzeln aufgeführt. | Je Fenster: Ankündigungsdatum, Beginn, Ende; Summe ≤ Obergrenze; Notfallwartung als Ausfall gezählt | Auswertung Störungs- und Wartungsprotokoll | ≤ 240 min je Monat, Ankündigung ≥ 5 Arbeitstage **[V]** | ≤ 60 min je Monat **[V]** (Deployments ohne Sperre vorausgesetzt) | §08 CI/CD (expand/contract, Rollback); keine Regel in der Spezifikation |
| NFR-AVL-08 | Der Ausfall von Privacy Engine oder Audit löst einen Alarm aus. | Störungstest: Alarm trifft innert Zielzeit beim Bereitschaftskanal ein | MV-4 | ≤ 5 min ab Beginn des Zustands **[V]** (höchstens rund 2 % des Monatsbudgets vergehen unbemerkt) | ≤ 2 min **[V]** | §08 Beobachtbarkeit («Alarm bei Ausfall Privacy Engine, Audit») |
| NFR-AVL-09 | Für alle Tabellen der Metadaten-Datenbank gilt RPO ≤ 24 h. Verfeinert NFR-005. | Restore-Übung: gemessenes RPO ≤ Zielwert; letzter gültiger Dump zu keinem Zeitpunkt älter als 24 h (Backup-Alarm gemäss Infrastrukturplanung 11.4) | MV-5, Backup-Metrik | ≤ 24 h **[S]** | ≤ 1 h **[V]** mit durchgehender WAL-Archivierung | §08 Ziele, §05 Retention |
| NFR-AVL-10 | Für die Metadaten-Datenbank einschliesslich Neuaufbau der Instanz gilt RTO ≤ 4 h, gemessen von der Störungserklärung bis zur ersten guten Prüfanfrage. Verfeinert NFR-006. | Restore-Übung: t2 − t1 ≤ Zielwert | MV-5 | ≤ 4 h **[S]**; Geltung ausserhalb der Supportzeiten offen (OP-01) | ≤ 1 h **[V]** mit betriebsbereitem Replikat | §08 Ziele |
| NFR-AVL-11 | Ein Restore macht den Stand nie freizügiger: Widerrufe, Sperren, Policy-Aktivierungen und Löschaufträge nach dem Wiederherstellungszeitpunkt werden erneut angewandt. | Restore-Übung: widerrufener Test-Schlüssel wird mit 401 abgelehnt; gelöschter Testmandant bleibt gelöscht; betroffene externe Route bis zur Bestätigung gesperrt | MV-5 | 100 % der Testfälle bestanden; Löschaufträge **[S]**, Widerrufe und Aktivierungen **[V]** | unverändert | §05 Retention, §04 Auth und Schlüssel («sofortiger Widerruf») |
| NFR-AVL-12 | Secrets und Backup-Schlüssel sind unabhängig vom Datenbank-Backup wiederherstellbar. | Restore-Übung mit hinterlegtem Backup-Schlüssel; bestehender Test-API-Key authentisiert danach; Verbindungstest der Prüfroute bestanden | MV-5 | RPO und RTO gemäss Zeilen S-1 bis S-3 in 6.1 **[V]** | unverändert | §04 Auth und Schlüssel, §10 T12 |
| NFR-AVL-13 | Die Restore-Übung wird vor dem Pilot und vor jedem Release durchgeführt und protokolliert. Verfeinert OPS-049, OPS-064. | Datiertes Restore-Protokoll mit den Feldern aus 6.2 liegt vor | Dokumentenprüfung | vor Pilot und vor jedem Release **[S]** | zusätzlich vierteljährlich in der Produktionszone **[V]** | §08 Release Gate, §10 T12, §12 Arbeitsweise 6 |
| NFR-AVL-14 | In Variante B misst ein mitgelieferter Prüfdienst die Verfügbarkeit lokal; es fliesst keine Messung nach aussen. | T15 bestanden (keine externe Verbindung); Prüfdienst liefert Monatswert nach Abschnitt 3.1 | MV-1 lokal, T15 | 99.5 % als Auslegungsziel, Messung durch den Kunden **[V]** | unverändert | §08 Varianten, §10 T15 |
| NFR-AVL-15 | Nach einem Neustart oder Restore nimmt die Data Plane erst Anfragen an, wenn `ready` erfüllt ist und Zähler und Budgets aufgebaut sind. | Störungstest: Anfragen vor `ready` erhalten 503; Budgets nach Neuaufbau nicht höher als vor dem Ausfall; Kaltstart trifft keine Nutzeranfrage (NFR-LAT-10) | MV-4, MV-5, M-LAT-3 | 100 % bestanden **[V]** (folgt aus «keine Fail-open-Option») | unverändert | §08 Ziele, §08 Local AI Deployment, §10 T11 |

## 9. Änderungsvorschläge

| Nr. | Betrifft | Vorschlag | Begründung |
|---|---|---|---|
| ÄV-1 | Master v0.2 §06 Fehlervertrag | Fehlercodes für Zustände ergänzen, die nicht den Klassifizierer betreffen: `POLICY_UNAVAILABLE`, `AUDIT_UNAVAILABLE`, `SERVICE_UNAVAILABLE` (alle 503). Alternative ohne Änderung: alle fail-closed-Zustände liefern `PRIVACY_UNAVAILABLE`. | Der Fehlervertrag kennt für 503 nur `PRIVACY_UNAVAILABLE`. Betrieb und Kunden brauchen die Ursache, um zwischen «später erneut versuchen» und «Betreiber informieren» zu unterscheiden. Die Codes verraten keine Inhalte. Abstimmung mit OP-FK-02 erforderlich (OP-08). |
| ÄV-2 | Master v0.2 §08 Ziele | Verhältnis von RTO 4 h (240 min) zu 99.5 % (216 min je 30 Tage) ausdrücklich regeln. | Rechnerischer Widerspruch, siehe 3.2 und OP-01. |
| ÄV-3 | Anforderungskatalog Teil B, M-01 und M-04 | Offene Parameter durch Verweis auf dieses Dokument schliessen (Intervall, Wertung von 503, Wartungsfenster, Start und Ende der RTO-Messung). | Die Messverfahren sind dort als offen markiert. |

## 10. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| OPS-01 / INFRA-09 | Restore-Übung nach 6.2 mit Markierungsereignissen und den Testfällen zu W1 und W2; Protokollvorlage |
| API-01 | Fehlercodes nach ÄV-1 im OpenAPI-Entwurf; `Retry-After` bei 503 |
| ROUTE-01 | Prüfroute `probe-echo` und Echo-Adapter, sofern OP-03 zustimmend entschieden wird |
| AUD-01 | Prüfmandant: Ereignisse aus Kundenauswertungen ausgeschlossen; Mengeneffekt von rund 43'200 Prüfanfragen je Monat auf `request_events` berücksichtigen |
| neu (Vorschlag) | Prüfdienst für MV-1 (Variante A extern, Variante B lokal) und Monatsbericht nach 3.1 |

## Offene Punkte

| Nr. | Offener Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | RTO 4 h übersteigt das Monatsbudget von 216 min; Geltung von RTO und Verfügbarkeit ausserhalb der Supportzeiten (E-06, GAP-INF-06) | (a) Ziel 99.5 % bleibt, ein Schadenfall mit Restore verfehlt den Monat und wird so berichtet; (b) erklärter Schadenfall mit Restore wird als eigene Kategorie aus W ausgeschlossen; (c) RTO auf einen Wert unter dem Budget senken | (a) für den Pilot: keine Zusage, ehrliche Ausweisung. (b) nur mit vertraglicher Regelung. |
| OP-02 | Behandlung von höherer Gewalt und Ausfall des gesamten Rechenzentrums (X7) | zählt als Ausfall; vertraglich ausgeschlossen | Vertragsentscheid; technisch wird immer auch der Wert ohne Ausschlüsse berichtet |
| OP-03 | Prüfroute mit Echo-Adapter in Produktion | (a) Prüfroute im Produktionspaket, nur für den Prüfmandanten freigegeben; (b) Messung nur über `/api/v1/privacy/preview`; (c) Prüfanfrage an einen echten Provider | (a), per ADR mit Security-Review, weil ein zusätzlicher Adapter im Produktionscode entsteht; (c) nicht, da Kosten entstehen und Providerausfälle die Kennzahl verfälschen |
| OP-04 | Fehlercode und Wertung bei Ausfall von Secret Store oder KMS (Z9); in der Fehlermatrix der Architekturvalidierung nicht enthalten | 503 `SERVICE_UNAVAILABLE`; 502 `PROVIDER_ERROR` | 503 `SERVICE_UNAVAILABLE`, da die Ursache im Gateway liegt; Entscheid zusammen mit ÄV-1 |
| OP-05 | Bis zu 24 h Verlust von Audit-Metadaten zulässig (NFR-005, Regel W3) | (a) annehmen und ausweisen; (b) Pilot bereits mit WAL-Archivierung und RPO ≤ 1 h | (b) für Variante A, da die Infrastrukturplanung WAL-Archivierung ohnehin vorsieht; Zusage bleibt bei ≤ 24 h |
| OP-06 | Obergrenze und Ankündigungsfrist für Wartungsfenster (X2) sowie Zeitlimit der Prüfanfrage (10 s) sind Vorschläge ohne Messgrundlage | nach Pilotmessung und Modellbenchmark festlegen | Werte nach den ersten drei Betriebsmonaten überprüfen |
| OP-07 | Verantwortung für Messung und Bericht in Variante B | Kunde misst allein; LeLu wertet auf Wunsch exportierte Messdaten aus | Kunde misst allein; im Betriebsmodell der Variante B festhalten |
| OP-08 | Widerspruch bei den 503-Codes: Architekturvalidierung (F07, F08, F23) schlägt `POLICY_UNAVAILABLE` und `AUDIT_UNAVAILABLE` vor, der Fehlerkatalog (OP-FK-02) `SERVICE_UNAVAILABLE` und für den Auditabschluss nach Versand `INTERNAL_ERROR` | (a) Codes der Architekturvalidierung; (b) Codes des Fehlerkatalogs; (c) alles auf `PRIVACY_UNAVAILABLE` | Entscheid im ADR zum Fehlervertrag. Bedingung aus Sicht der Verfügbarkeit: Z4 darf nicht als gefahrlos wiederholbar erscheinen, und jeder Code muss im Monatsbericht einer Zeile der Tabelle in Abschnitt 5 zugeordnet werden können |
