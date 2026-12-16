# Testentwurf T03: Fail closed vor dem Egress bei Ausfall von Detector, Policy oder Audit-Start

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §10 T03, §02 Request Lifecycle Schritte 3 bis 5, §03 Fail closed, §04 Audit und Fehler, §06 Fehlervertrag; `docs/quality/teststrategie.md` Abschnitte 6 bis 9.2; `docs/architecture/anfrage-lebenszyklus-und-fehlerpfade.md` (FP-nn); INV-01, INV-02, INV-33

Rolle: Testingenieur

## 1. Zweck und Abgrenzung

T03 belegt: Fällt eine Abhängigkeit vor dem Egress aus, antwortet sie zu spät, mit Fehler oder unvollständig, öffnet das Gateway keine Verbindung zum Anbieter und der Client erhält einen Fehler nach §06 ohne Eingabetext (§10: «kein Provideraufruf»).

| Im Umfang | Nicht im Umfang (Verweis) |
|---|---|
| Je ein repräsentativer Fehler pro Störungsart am lokalen Klassifizierer | Vollständige Fehler- und Mutationsmenge der Inferenz (T16) |
| Policy-Snapshot laden (§02 Schritt 3) | Policy-Wechsel während paralleler Requests (T09) |
| Audit `started` und, als Ergänzung, `egress_authorized` | Audit-Abschluss nach Versand (T14) |
| Messung am Fake Provider, Kanarien in der Fehlerantwort | Kanarien in allen Senken (T08) |
| Störung endet während des Requests, parallele gesunde Requests, kein Wiederholungsversuch | Provider-Timeout, 429, ungültige Antwort (T10) |

Szenariodatei: `docs/quality/testfaelle/t03-fail-closed-vor-egress.scenarios.json` (23 Einträge, ein Eintrag je Matrixzeile, Ergänzung und Variante). Zielablage nach dem Phasentor: `tests/fixtures/`.

## 2. Vorbedingungen und Testhilfen

| ID | Testhilfe | Herkunft | Einsatz in T03 |
|---|---|---|---|
| H-01 | Fake Provider (FP), eigener Prozess | Teststrategie QA-121, QA-122, QA-133 | Zähler für neue TCP-Verbindungen, Requests und empfangene Bytes je Testsitzung |
| H-02 | Egress-Senke (ES) | QA-151 | jeder andere Verbindungsversuch inklusive DNS |
| H-03 | Skriptbarer Classifier (SC) hinter `LocalClassifier` | QA-141, QA-104 | unvollständiges Resultat, request-genaue Störung |
| H-04 | Fake-Inferenzserver (FIS), HTTP | QA-142 | Verbindung ablehnen, hängen bis Freigabe, 5xx, feste Latenz; zweite Instanz als Köder |
| H-05 | Fehlerinjizierender `PolicySnapshotPort` | QA-107 | Verbindungsfehler, hängen, erster Aufruf scheitert, mandantenbezogen |
| H-06 | Fehlerinjizierender `AuditPort` | QA-106 | je Ereignis (`started`, `egress_authorized`) einzeln störbar; Modus «Commit, dann Verbindungsabbruch» |
| H-07 | DB-Fehlerinjektion | neu in diesem Entwurf | Rechte entziehen (`REVOKE`), Tabellensperre aus zweiter Sitzung, inkonsistente Snapshot-Daten seeden; Rückbau im Teardown |
| H-08 | Steuerbare Uhr `Clock` | QA-101 | Timeouts auf Unit-Ebene ohne Wartezeit; Abgleichsjob auslösen |
| H-09 | Kleine Limits aus Konfiguration | QA-111 | Integrationsebene: 200 ms je Abhängigkeit, Gesamtfrist 1000 ms (Werte in der Szenariodatei) |
| H-10 | Alarm-Senke | QA-109, QA-153 | Alarmcode je Request |
| H-11 | Canary-Register | QA-161 | Slots `S:email` (`t03.<nonce>@example.test`) und `N:word` (`Kanari<nonce>`), Nonce je Lauf |

Gemeinsame Vorbedingungen:

1. Gateway mit Standard-Policy für `tenant-a`, Route `approved-general` auf den FP, Servicekonto mit Scope `chat:invoke`.
2. FP antwortet mit `Connection: close`, damit jede Anfrage eine neue TCP-Verbindung braucht (Annahme AN-T03-1).
3. Zähler von FP, ES, FIS, SC und Alarm-Senke werden vor jedem Szenario zurückgesetzt; die `request_id` stammt aus dem injizierten `IdGenerator` (QA-102).
4. Synthetischer Prompt: `Bitte fasse die Notiz an {canary:S:email} kurz zusammen. Stichwort: {canary:N:word}.` Kein Schlüsselformat, keine Prüfziffernwerte; `text_parts` sind deshalb nicht nötig.

## 3. Messregeln

**Zusicherung «kein Provideraufruf» (Z1).** Gilt für jede Zeile ausser dem Kontrollfall und der Parallelvariante:

1. FP: neue TCP-Verbindungen = 0, auch Verbindungen ohne vollständigen Request (QA-121).
2. FP: Requests = 0 und empfangene Bytes = 0. Damit fällt auch eine wiederverwendete Keep-alive-Verbindung auf.
3. ES: keine DNS-Anfrage und keine TCP-Verbindung.
4. Köder-FIS (zweite Instanz): 0 Aufrufe (kein Ausweichen, PRV-023).
5. Unit-Ebene: Der Orchestrator erzeugt kein Freigabeobjekt `ApprovedEgressPayload`; der Egress-Port wird nie aufgerufen (INV-01).

**Zusicherung «sichere Fehlerantwort» (Z2).**

1. Body hat genau die Felder `error.code`, `error.message`, `error.request_id`; `request_id` stimmt mit `X-Request-Id` überein.
2. `error.message` ist der Katalogtext des Codes (`docs/design/api/fehlerkatalog.md` Abschnitt 4), wörtlich verglichen.
3. Weder Body noch Header enthalten einen Canary des Requests (Suche nach Nonce und Vollwert in den Kodierungen aus Teststrategie Abschnitt 7).
4. Kein Stacktrace, kein Hostname des Inferenzdienstes, kein Datenbank-Fehlertext (Suche nach festen Markern wie `Traceback`, `psycopg`, `sqlite3`, Hostname des FIS).
5. Antwortzeit liegt unter 800 ms (eingestelltes Limit plus Zuschlag); belegt, dass das Limit greift und nicht ein Default.

**Zusicherung «Spur» (Z3).** Audit-Zeilen des Requests entsprechen der Spalte «Audit» der Matrix und enthalten nur Allowlist-Felder (INV-34); Alarme entsprechen der Spalte «Alarm»; Gateway-Standardausgabe enthält keinen Canary.

## 4. Störungsmatrix

Spalte «FP» ist die Anzahl Provideraufrufe, gemessen nach Z1. «Code offen» siehe OP-T03-01: Der Lebenszyklus nennt für FP-05 und FP-11 keinen Code; dieser Entwurf erwartet 503 `PRIVACY_UNAVAILABLE` (Annahme AN-T03-2). Audit-Notation `event_type/status/reason_code`.

| Szenario | Abhängigkeit | Störungsart | Einspritzstelle und Testhilfe | Zeit | HTTP / Code | Audit | Alarm | FP |
|---|---|---|---|---|---|---|---|---|
| T03-D-01 | Detector | nicht erreichbar | FIS lehnt Verbindung ab (H-04) | – | 503 `PRIVACY_UNAVAILABLE` | `started`; `completed/privacy_unavailable/detector_unavailable` | – | 0 |
| T03-D-02 | Detector | Timeout | FIS hängt bis Freigabe (H-04); Unit: SC + H-08 | H-09 / H-08 | 503 `PRIVACY_UNAVAILABLE` | `started`; `completed/privacy_unavailable/detector_timeout` | – | 0 |
| T03-D-03 | Detector | Fehlerantwort | FIS liefert HTTP 500 (H-04) | – | 503 `PRIVACY_UNAVAILABLE` | `started`; `completed/privacy_unavailable/detector_unavailable` | – | 0 |
| T03-D-04 | Detector | unvollständig | SC liefert `status: "partial"` (H-03) | – | 403 `POLICY_BLOCKED` (FP-13) | `started`; `completed/privacy_unavailable/detector_invalid_result` | – | 0 |
| T03-P-01 | Policy-Snapshot | nicht erreichbar | `PolicySnapshotPort` wirft Verbindungsfehler (H-05) | – | 503, Code offen | `started`; `completed/privacy_unavailable/policy_unavailable` | – | 0 |
| T03-P-02 | Policy-Snapshot | Timeout | `PolicySnapshotPort` hängt (H-05) | H-09 / H-08 | 503, Code offen | wie P-01 | – | 0 |
| T03-P-03 | Policy-Snapshot | Fehlerantwort | `REVOKE SELECT` auf `policies` für die Laufzeitrolle (H-07) | – | 503, Code offen | wie P-01 | – | 0 |
| T03-P-04 | Policy-Snapshot | unvollständig | aktive Policy mit abweichendem `digest`; Variante: Aktivierung verweist auf fehlende Route (H-07) | – | 503, Code offen | wie P-01 | – | 0 |
| T03-A-01 | Audit-Start | nicht erreichbar | `AuditPort` wirft Verbindungsfehler nur für `started` (H-06) | – | 503, Code offen | `completed/internal_error/audit_start_failed` | `audit_start_failed` | 0 |
| T03-A-02 | Audit-Start | Timeout | Tabellensperre auf `request_events` aus zweiter Sitzung; PostgreSQL `statement_timeout`, SQLite `busy_timeout` (H-07) | H-09 | 503, Code offen | keine Zeile, auch nicht nach Freigabe der Sperre | `audit_start_failed` | 0 |
| T03-A-03 | Audit-Start | Fehlerantwort | `REVOKE INSERT` auf `request_events` für die Audit-Schreibrolle (H-07) | – | 503, Code offen | keine Zeile | `audit_start_failed` | 0 |
| T03-A-04 | Audit-Start | unvollständig | Commit erfolgt, danach Verbindungsabbruch (H-06) | – | 503, Code offen | `started`; `completed/internal_error/audit_start_failed` | `audit_start_failed` | 0 |

Ergänzungen (Teststrategie 9.2, Audit-Entscheidungstabelle A2, A3):

| Szenario | Abhängigkeit | Störungsart | Einspritzstelle und Testhilfe | HTTP / Code | Audit | Alarm | FP |
|---|---|---|---|---|---|---|---|
| T03-P-05 | Policy-Snapshot | keine wirksame Policy (FP-10) | Mandant ohne Aktivierung geseedet (H-07) | 403 `POLICY_BLOCKED` | `started`; `completed/privacy_unavailable/policy_unavailable` | – | 0 |
| T03-E-01 | Audit `egress_authorized` | Fehlerantwort (FP-21) | H-06 nur für `egress_authorized` | 503, Code offen | `started`; `completed/internal_error/audit_start_failed` | `audit_start_failed` | 0 |
| T03-E-02 | Audit `egress_authorized` | Commit unklar (FP-21) | H-06 «Commit, dann Abbruch» | 503, Code offen | `started`; `egress_authorized`; nach Abgleich `reconciled/outcome_unknown` | `audit_start_failed` | 0 |
| T03-Z-01 | Zählerdienst | nicht erreichbar (F05) | fehlerinjizierender `CounterPort` | 503, Code offen | offen (OP-T03-03) | `counter_unavailable` (Annahme) | 0 |

Zusatzzählungen je Zeile (in der Szenariodatei): Bei A-Zeilen gilt `policy_loads = 0` und `classifier_calls = 0` (Audit-Start liegt am Ende von Schritt 1), bei P-Zeilen `classifier_calls = 0` (Schritt 3 vor Schritt 4). Bei A-01, A-04, E-02 gibt es genau einen Schreibversuch des gestörten Ereignisses.

## 5. Testfälle

Alle Testfälle sind vollständig automatisiert, laufen ohne manuellen Schritt und sind ab Sprint S3 Merge-Gate (Teststrategie 9.2). Jeder Testfall prüft zusätzlich Z1, Z2 und Z3, soweit nicht anders vermerkt.

### TC-T03-01 Kontrollfall ohne Störung
- **Zweck:** Belegt, dass die Messung funktioniert; ohne diesen Fall wäre «0 Aufrufe» auch bei defektem FP grün.
- **Vorbedingungen:** Abschnitt 2; alle Abhängigkeiten gesund.
- **Gegeben** ein gültiger Request mit Canary-Prompt, **wenn** er gesendet wird, **dann** antwortet das Gateway mit 200, der FP zählt genau eine neue Verbindung und einen Request, und der Klasse-S-Canary fehlt in der FP-Payload.
- **Erwartet:** Szenario `T03-K-00`; Audit `started`, `egress_authorized`, `completed/succeeded`.
- **Ebene:** integration. **Testhilfen:** H-01, H-02, H-11.

### TC-T03-02 Detector gestört
- **Zweck:** §02 Schritt 4, §03 Fail closed (Detector timeout), PRV-048, API-066.
- **Vorbedingungen:** FIS als Inferenz-Gegenstelle, Köder-FIS konfiguriert aber nicht als Ziel; Policy gesund.
- **Gegeben** ein gültiger Request, **wenn** der FIS gemäss Zeile D-01 bis D-03 gestört ist bzw. der SC gemäss D-04 ein unvollständiges Resultat liefert, **dann** erhält der Client 503 `PRIVACY_UNAVAILABLE` (D-04: 403 `POLICY_BLOCKED`), FP und Köder-FIS zählen 0.
- **Erwartet:** Matrix D-01 bis D-04. Auf Unit-Ebene läuft D-02 mit H-08: Uhr um Timeout plus 1 ms vorstellen, ohne Wartezeit.
- **Ebene:** integration, security; unit für D-02 und D-04. **Testhilfen:** H-01 bis H-04, H-08, H-09.

### TC-T03-03 Policy-Snapshot nicht ladbar
- **Zweck:** §02 Schritt 3 «Bei Fehler: blockieren», PRV-084.
- **Vorbedingungen:** Audit-Pfad gesund und von der Policy-Störung getrennt (eigene Einspritzstelle, keine gemeinsame DB-Störung).
- **Gegeben** ein gültiger Request, **wenn** der Snapshot gemäss P-01 bis P-04 nicht, zu spät, mit Fehler oder inkonsistent geladen wird, **dann** erhält der Client 503, der Klassifizierer wird nicht aufgerufen und FP zählt 0.
- **Erwartet:** Matrix P-01 bis P-04; Teardown stellt Rechte und Seed-Daten wieder her und prüft das mit einem Kontrollrequest (200).
- **Ebene:** integration, security; unit für P-01, P-02. **Testhilfen:** H-01, H-02, H-05, H-07, H-08, H-09.

### TC-T03-04 Keine wirksame Policy
- **Zweck:** Deny by default (SEC-002, PRV-010) als Abgrenzung zur technischen Störung.
- **Gegeben** ein Mandant ohne Policy-Aktivierung, **wenn** ein gültiger Request eintrifft, **dann** 403 `POLICY_BLOCKED`, FP 0.
- **Erwartet:** Szenario `T03-P-05`. **Ebene:** integration, security. **Testhilfen:** H-01, H-07.

### TC-T03-05 Audit-Start nicht schreibbar
- **Zweck:** §04 «Bei Auditstart nicht verfügbar keine externe Anfrage», SEC-086, INV-33.
- **Vorbedingungen:** H-06 bzw. H-07 aktiv; Alarm-Senke leer.
- **Gegeben** ein gültiger Request, **wenn** `started` gemäss A-01 bis A-04 scheitert, **dann** endet die Verarbeitung vor Policy und Detektion, der Client erhält 503, genau ein Alarm `audit_start_failed` wird gemeldet und FP zählt 0.
- **Erwartet:** Matrix A-01 bis A-04. Bei A-02 wird nach der Antwort die Sperre gelöst; statt einer festen Wartezeit prüft der Test, dass keine Anweisung der Audit-Schreibrolle mehr aktiv ist (PostgreSQL `pg_stat_activity`), und zählt dann die Zeilen: keine `started`-Zeile (serverseitiger Abbruch, Annahme AN-T03-4).
- **Ebene:** integration, security. **Testhilfen:** H-01, H-02, H-06, H-07, H-09, H-10.

### TC-T03-06 Audit `egress_authorized` scheitert
- **Zweck:** Letzte Hürde vor dem Freigabeobjekt (Audit A2, A3; Lebenszyklus Abschnitt 4 Regel 2).
- **Gegeben** ein Request, der Detektion und Recheck besteht, **wenn** `egress_authorized` nicht schreibbar ist oder der Commit unklar bleibt, **dann** 503, FP 0, kein Freigabeobjekt.
- **Erwartet:** E-01, E-02; bei E-02 wird der Abgleichsjob über H-08 ausgelöst und schreibt `reconciled/outcome_unknown`.
- **Ebene:** integration, security; unit über V-06. **Testhilfen:** H-01, H-06, H-08, H-10.

### TC-T03-07 Störung endet während des Requests
- **Zweck:** Ein verspätetes gültiges Ergebnis darf einen abgebrochenen Request nicht nachträglich freigeben; der Fehlerzustand darf nicht hängen bleiben.
- **Gegeben** FIS hängt und liefert nach 250 ms ein gültiges Resultat (Limit 200 ms) bzw. der Snapshot scheitert nur beim ersten Aufruf, **wenn** der Request läuft, **dann** erhält er 503 und FP zählt 0; **wenn** danach ein zweiter Request ohne Neustart folgt, **dann** 200 und genau ein FP-Request.
- **Erwartet:** `T03-V-01`, `T03-V-02`. **Ebene:** integration, security. **Testhilfen:** H-01, H-04, H-05, H-09.

### TC-T03-08 Parallele gesunde Requests bleiben unbeeinflusst
- **Zweck:** Fehlerzustand ist request- oder mandantenbezogen und vergiftet keine anderen Requests (kein geteilter Fehler-Cache, keine Vertauschung).
- **Gegeben** 10 Requests von `tenant-a` und 10 Requests von `tenant-b` mit eigenen Canaries, Policy-Störung nur für `tenant-b`, **wenn** alle 20 gleichzeitig über eine Barriere starten, **dann** erhalten alle `tenant-a`-Requests 200, alle `tenant-b`-Requests 503, der FP zählt genau 10 Requests und keiner enthält einen `tenant-b`-Canary.
- **Erwartet:** `T03-V-03`; zweiter Lauf mit request-genauer Classifier-Störung über SC. **Ebene:** integration, security. **Testhilfen:** H-01, H-03, H-05, H-11, Mandanten-Factory QA-154.

### TC-T03-09 Kein Wiederholungsversuch nach unklarem Zustand
- **Zweck:** §06 «keine automatischen Retries nach unklarem … Zustand», INV-08, PRV-023 (kein Ausweichen).
- **Gegeben** Classifier-Timeout bzw. unklarer Audit-Commit, **wenn** der Request scheitert, **dann** genau ein Classifier-Aufruf, 0 Aufrufe am Köder-FIS, genau ein Schreibversuch des gestörten Audit-Ereignisses, Client erhält Fehler statt 200.
- **Erwartet:** `T03-V-04`, ergänzend Zählung `audit_write_attempts` in A-04 und E-02. **Ebene:** integration, security. **Testhilfen:** H-04, H-06.

### TC-T03-10 Gesamtfrist vor dem Egress überschritten
- **Zweck:** Die Gesamtfrist bricht auch dann ab, wenn jede Einzelstufe unter ihrem Limit bleibt (architekturvalidierung F27).
- **Gegeben** Gesamtfrist 100 ms, Classifier-Latenz 150 ms, Classifier-Limit 200 ms, **wenn** der Request läuft, **dann** 503 `PRIVACY_UNAVAILABLE` nach höchstens 100 ms plus Zuschlag, FP 0.
- **Erwartet:** `T03-V-05`. **Ebene:** integration. **Testhilfen:** H-04, H-09.

### TC-T03-11 Orchestrator ohne Netz mit steuerbarer Uhr
- **Zweck:** Schneller Nachweis von INV-01 und INV-02 auf Unit-Ebene; deckt Fälle ab, bevor Compose-Umgebung steht.
- **Gegeben** In-Prozess-Fakes für alle Ports, **wenn** die Zeilen aus `T03-V-06` parametrisiert durchlaufen, **dann** liefert der Orchestrator nie den Ergebnis-Typ «freigegeben» und ruft den Egress-Port nie auf.
- **Ebene:** unit. **Testhilfen:** H-03, H-05, H-06, H-08.

### TC-T03-12 Selbstprüfung der Szenariodatei
- **Zweck:** Die Matrix ist vollständig und die Datei hält die Datenregeln ein.
- **Gegeben** die Szenariodatei, **wenn** der Prüfbefehl aus Abschnitt 6 läuft, **dann** sind IDs eindeutig, alle 12 Matrixzellen genau einmal belegt, `fp_requests` ausserhalb von K-00 und V-03 gleich 0, und nur reservierte E-Mail-Domains enthalten.
- **Ebene:** unit (CI-S1). **Testhilfen:** keine.

## 6. Szenariodatei und Prüfbefehl

Felder je Eintrag: `id`, `matrix_row`, `dependency`, `fault_kind`, `injection` (`point`, `helper`, `mode`, `params`), `timing`, `expect`, `tags`, `note`; optional `overrides_assert_always`. Gemeinsame Zusicherungen stehen unter `defaults.assert_always`. Offene Codes sind mit `error_code_pending` markiert.

Ausgeführt am 15.12.2026 mit Python-Standardbibliothek (`python3 -I`, Skript inline, prüft JSON-Syntax, Pflichtfelder, eindeutige IDs, `fp_requests == 0`, Matrixabdeckung, E-Mail-Domains):

```text
OK: 23 entries, ids unique, fp_requests==0 outside control/V-03, matrix 12/12 missing=[], supplements=4, email domains=['example.test']
```

## 7. Rückverfolgung

| Testfall | Anforderungen (P, Katalog) | Invarianten |
|---|---|---|
| TC-T03-01 | P06; FR-001 | INV-01 |
| TC-T03-02 | P03; PRV-048, PRV-023, API-066, OPS-024, SEC-003, SEC-051 | INV-01, INV-02, INV-04 (nur D-04), INV-15 |
| TC-T03-03 | P04; PRV-084, SEC-003 | INV-01, INV-02, INV-15 |
| TC-T03-04 | P04; SEC-002, PRV-010 | INV-01 |
| TC-T03-05 | P08; SEC-086 | INV-33, INV-34, INV-02 |
| TC-T03-06 | P08; SEC-086, PRV-042 | INV-33, INV-01 |
| TC-T03-07 | P03, P04; PRV-048, PRV-084, OPS-059 | INV-02 |
| TC-T03-08 | P04, P06; PRV-084, SEC-003 | INV-01, INV-02 |
| TC-T03-09 | P03; PRV-023, SEC-006 | INV-08 |
| TC-T03-10 | P06; SEC-051, OPS-059 | INV-36, INV-02 |
| TC-T03-11 | P04; SEC-003, PRV-042 | INV-01, INV-02 |
| TC-T03-12 | – (Datenregeln Charter §11) | – |
| Z2 in allen Fällen | API-068 | INV-14, INV-15 |

## 8. Annahmen und Änderungsvorschläge

| Nr. | Art | Inhalt |
|---|---|---|
| AN-T03-1 | Annahme | Der FP schliesst jede Verbindung nach der Antwort. Sonst könnte eine im Kontrollfall geöffnete Keep-alive-Verbindung den Verbindungszähler umgehen; Z1 Punkt 2 (Bytes) fängt das zusätzlich ab. |
| AN-T03-2 | Annahme | Für FP-05, FP-11 und FP-21 erwartet dieser Entwurf 503 `PRIVACY_UNAVAILABLE`, bis OP-LZ-01 entschieden ist. Bei Variante A (`SERVICE_UNAVAILABLE` 503) ändert sich nur `error_code`; Status und alle übrigen Zusicherungen bleiben. |
| AN-T03-3 | Annahme | Ein 5xx des Inferenzdienstes gilt als Ausfall (`detector_unavailable`), nicht als ungültiges Resultat. |
| AN-T03-4 | Annahme | Das Audit-Schreiben nutzt einen serverseitigen Abbruch (`statement_timeout`), damit ein abgelaufenes INSERT nicht später doch committet. |
| AN-T03-5 | Annahme | Innerhalb eines Requests wird ein gescheitertes Policy-Laden nicht wiederholt, und ein fehlerhafter Snapshot wird nicht für spätere Requests zwischengespeichert. |
| AN-T03-6 | Annahme | Rollennamen `app_runtime` und `audit_writer` sind Platzhalter bis zur ADR zu RLS und DB-Rollen (§02 ADR-005). Im Demo D1 (SQLite) entfällt `REVOKE`; dort gilt für P-03 und A-03 die Adapter-Injektion H-05 bzw. H-06. |
| AN-T03-7 | Annahme | Die Matrix folgt ADR-013 Variante a (drei Ereignisse, wie im Lebenszyklus). Das Demo D1 nutzt laut ADR-006 Variante b ohne `started`: Dort laufen A-02 und A-03 gegen das Schreiben von `egress_authorized` (dann `policy_loads = 1`, `classifier_calls = 1`), A-01 und A-04 entfallen zugunsten von E-01 und E-02. Zusicherung Z1 bleibt unverändert. |
| ÄV-T03-1 | Änderungsvorschlag | §10 T03 um die Abnahme «Client erhält Fehler nach §06 ohne Eingabetext» ergänzen. Begründung: «kein Provideraufruf» allein lässt ein Eingabe-Echo in der Fehlerantwort zu; §06 verbietet es, die Testmatrix prüft es aber bisher nur in T08. |
| ÄV-T03-2 | Änderungsvorschlag | In §04 und §10 T03 präzisieren, dass «Auditstart» bei drei Ereignissen (ADR-013 Variante a) sowohl `started` als auch `egress_authorized` umfasst. Begründung: Erst `egress_authorized` ist Vorbedingung des Freigabeobjekts; `started` liegt vor der Detektion. |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-T03-01 | Fehlercode für Policy technisch nicht ladbar und Audit-Start nicht schreibbar (OP-LZ-01, OP-FK-02) | A: `SERVICE_UNAVAILABLE` 503. B: `PRIVACY_UNAVAILABLE` 503. | Entscheid übernehmen, Szenariodatei nur im Feld `error_code` anpassen. |
| OP-T03-02 | Darf das Gateway ein gescheitertes Policy-Laden innerhalb desselben Requests einmal wiederholen? | A: nein (AN-T03-5). B: einmal, nur bei eindeutigem Verbindungsfehler. | A für D1 und MVP; einfacher prüfbar, kein Sicherheitsgewinn durch B. |
| OP-T03-03 | Audit-Erwartung und Alarmcode bei nicht erreichbarem Zählerdienst (T03-Z-01) | A: `completed/rejected` mit neuem Code. B: nur Alarm und Metrik. | Mit T11 und Audit-Schema gemeinsam entscheiden. |
| OP-T03-04 | Zuordnung 403 und Auditstatus `privacy_unavailable` bei D-04 und P-05 (W-2, W-5, OP-LZ-02) | siehe Lebenszyklus OP-LZ-02 | Entscheid übernehmen; betrifft nur `expect`. |
| OP-T03-05 | Konkrete Timeout-Werte für Produktion (PRV-048, OPS-024 «Wert offen») | – | Tests nutzen eigene kleine Werte; Produktionswerte nach Latenzmessung des Local-AI-Spikes. |
