# Vertiefung Mandantenbruch: API, Datenbank, Pool und Hintergrundjobs

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P02, §04 Zeile «Tenant Escape / IDOR», §05 Tenant Enforcement, §06 Data Plane, Control Plane und Fehlervertrag, §10 T05 und T18; RISK-SEC-01; INV-21 bis INV-24

Grundlage, nicht wiederholt: `docs/security/threat-model.md` (RISK-SEC-01, T-SEC-13, T-SEC-14), `docs/security/sicherheitsinvarianten.md` (INV-21 bis INV-24), `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (Regeln MK-nn, Fälle MK-Tnn), `docs/quality/suiten/mandantentrennung-datenbank.md` (Gruppen DBI-CAT, DBI-MX, DBI-POOL, DBI-JOB), `docs/design/api/fehlerkatalog.md` (R1). Dieses Dokument ergänzt drei Dinge, die dort fehlen: die Sicht des Angreifers je Weg, die Matrix Route mal Angriffsart als Generator für negative Tests und End-to-End-Tests (HTTP bis PostgreSQL) mit der Kennung ST-TEN-nn.

Synthetische Testwelt für alle Fälle:

| Kürzel | Bedeutung |
|---|---|
| A, B, C | Mandanten mit Slug `alpenblick-demo`, `seeblick-demo`, `talblick-demo` |
| P | Person mit Identität (`https://idp.example.test`, `sub` = `p-0001`); Mitglied in A (Rolle Member) und in C (Rollen Policy admin und Freigeber); kein Mitglied in B |
| KA, KB | API-Schlüssel je eines Dienstkontos in A und B; zur Laufzeit erzeugt, nie in einer Datei |
| OA, OB | Tenant owner in A bzw. B (Sitzung) |
| `MARK-A-nn`, `MARK-B-nn` | Markierwerte in Namen und Aliasen jeder Ressource; Suche nach `MARK-B` in einer Antwort an A ist das Leckkriterium |
| X0 | zufällige UUID v4, die in keiner Tabelle existiert (Vergleichsbasis «gibt es nicht») |

## Angriffsweg

Angreifer: bösartiger Mandant oder kompromittiertes Konto eines Mandanten (TA-02/TA-03 im Threat Model) mit gültiger Anmeldung in A. Ziel: Metadaten von B lesen (Policies, Aliase, Audit, Nutzung, Dienstkonten, Provider-Konfiguration) oder verändern (Aktivierung, Widerruf, Schlüsselerzeugung). Rohtexte liegen nicht in der DB (§05); der Schaden ist Metadatenabfluss, Sabotage und Übernahme der Anbieterkosten von B.

| Weg | Angriff (konkret) | Typische Fehlerursache im Code |
|---|---|---|
| W01 fremde `resource_id` im Pfad | `POST /api/v1/policies/{id-von-B}/activate`, `POST /api/v1/service-accounts/{sa-von-B}/keys`, `DELETE /api/v1/keys/{key-von-B}` | Laden per `id` allein (`session.get(Model, id)`); Prüfung des Mandanten nach dem Laden mit 403 statt 404 |
| W02 fremde ID in Body, Filter oder Cursor | `policy_id`, `route_id`, `scope_id`, `provider_id` von B im Body; Audit-Filter `route_id` von B; Cursor aus einer Antwort an B | Validierung nur auf Form (UUID), nicht auf Zugehörigkeit; Cursor ohne Bindung an Mandant |
| W03 Tenant-Auswahl bei mehreren Mitgliedschaften | P ist an A gebunden und adressiert Ressourcen von C; P wählt B (kein Mitglied); P nutzt die Freigeber-Rolle aus C, während die Sitzung an A gebunden ist | Rollen über alle Mitgliedschaften vereinigt statt nur im aktiven Mandanten; stiller Standardmandant |
| W04 Client-Angaben | Header `X-Tenant-Id`, `X-Org-Id`, `Tenant`, `X-Forwarded-User`; Query `tenant_id`; Body-Feld `tenant_id`; IdP-Claim mit Organisationsangabe | Middleware übernimmt Header; Modell mit optionalem Feld `tenant_id`; Claim-Mapping |
| W05 API-Schlüssel eines anderen Mandanten | KB zusammen mit Sitzung von OA; Präfix von KB mit Geheimnisteil von KA; OA widerruft KB über dessen Kennung; OA erzeugt einen Schlüssel für das Dienstkonto von B | Zwei Identitäten zusammengeführt; Lookup nur über Präfix; Widerruf per `id` ohne Mandant |
| W06 wiederverwendete Pool-Verbindung | Verbindung trägt nach einer Transaktion von B noch `app.tenant_id` = B, nächste Anfrage von A erhält sie | `set_config(…, false)` oder `SET` statt `SET LOCAL`; Abbruch oder Timeout zwischen Setzen und `COMMIT` |
| W07 Transaktion ohne `set_config` | Codepfad öffnet eine Transaktion am zentralen Zugriffsweg vorbei; Lazy Loading nach Transaktionsende; Autocommit-Einzelanweisung | ORM-Relation lädt nach; Hilfsfunktion mit eigener Session |
| W08 Hintergrundjob | Aggregations-, Retention- oder Offboarding-Job verarbeitet mehrere Mandanten in einer Transaktion; Auslösesignal enthält Mandant B, Jobzeile gehört A | Mandant aus Nachricht oder Parameter; Zustand aus dem Durchlauf von A bleibt im Speicher |
| W09 Export (CSV) | Auditor von A exportiert mit `tenant_id` von B; ruft die Datei eines Exports von B über Kennung oder geratenen Objektnamen ab | Export ausserhalb der Transaktion; Ablageort aus Client-Angaben |
| W10 Klassifikator-Kontext und In-Prozess-Caches | Parallele Anfragen von A und B: B erhält Kategorien oder eigene Begriffe von A im `ClassificationContext`; Policy-Momentaufnahme unter Schlüssel «Policy-Name» statt (`tenant_id`, Version); Inferenzaufruf trägt Verlauf eines früheren Aufrufs | Gemeinsames, veränderbares Objekt in `async`-Code; Cache-Schlüssel ohne Mandant; Feld `context` der Inferenz-API wiederverwendet |
| W11 Referenzen in der Provider-Konfiguration | `POST /api/v1/provider-configs` mit `secret_ref` oder `endpoint_ref` eines Eintrags von B, um mit dessen Schlüssel auf Kosten von B zu arbeiten | Secret-Store-Pfad aus Client-Wert; Namensraum ohne Mandant |

Nicht Gegenstand: Rollen und Scopes innerhalb eines Mandanten (T06, T-SEC-13), Plattformbetreiber ohne Mandant (MK-61 bis MK-65), Metadaten aus Systemkatalogen (DBI-META).

## Betroffene Invariante

| Weg | Invariante | Risiko | Spec-Test |
|---|---|---|---|
| W01, W02 | INV-24 (kein Zugriff, kein Existenz-Orakel), INV-22 | RISK-SEC-01 | T05 |
| W03 | INV-21, INV-23 | RISK-SEC-01, RISK-SEC-26 | T05, T06 |
| W04 | INV-21 | RISK-SEC-01, RISK-SEC-26 | T05 |
| W05 | INV-21, INV-24, INV-27 | RISK-SEC-01, RISK-SEC-06 | T05, T06 |
| W06, W07 | INV-22 | RISK-SEC-01, RISK-SEC-18 | T05 |
| W08, W09 | INV-22, INV-24, INV-34 | RISK-SEC-01, RISK-SEC-23 | T05, T08 |
| W10 | INV-09, INV-22 (sinngemäss für Prozesszustand) | RISK-SEC-01, RISK-SEC-18 | T18 |
| W11 | INV-24, INV-29 | RISK-SEC-01, RISK-SEC-05 | T05, T07 |
| alle mutierenden Routen | INV-35 (kein Auditeintrag im fremden Mandanten) | RISK-SEC-08 | T05 |

## Gegenmassnahmen im Entwurf

Jeder Weg ist auf zwei Ebenen geschlossen. Fällt die Anwendungsebene durch einen Logikfehler aus, liefert die Datenbank 0 Zeilen oder einen Fehler, nie Daten von B.

| Weg | Anwendungsebene | Datenbankebene |
|---|---|---|
| W01 | Ressourcenzugriff nur über mandantengebundene Repository-Funktionen mit Signatur `(ctx, id)`; Abfrage `WHERE tenant_id = ctx AND id = $1` in einer Anweisung, keine vorgelagerte globale Existenzprüfung; Ergebnis «0 Zeilen» wird zu 404 `NOT_FOUND` (Fehlerkatalog R1) | RLS `ENABLE` und `FORCE` auf jeder Tabelle mit `tenant_id`; Policy `tenant_id = app.current_tenant_id()`; App-Rollen weder Owner noch `BYPASSRLS` |
| W02 | Jede Body-Referenz wird im Kontext aufgelöst wie W01; Filterwerte wirken nur als zusätzliche Bedingung unter RLS (unbekannt und fremd ergeben dieselbe leere Liste); Cursor ist an Mandant, Endpunkt und Filter gebunden und integritätsgeschützt, fremd oder manipuliert ergibt 400 `INVALID_CURSOR` (API-Vertrag) | Zusammengesetzte Fremdschlüssel (`tenant_id`, `x_id`) → (`tenant_id`, `id`); eine Zeile in A kann B nicht referenzieren, auch wenn die App-Prüfung fehlt (Fehler 23503) |
| W03 | Aktiver Mandant ist genau einer je Sitzung (MK-12, MK-20 bis MK-25); Rollen und Scopes werden nur aus der Mitgliedschaft im aktiven Mandanten berechnet, nie als Vereinigung; Auswahl eines Nicht-Mandanten ergibt 404 | `authn.select_session_tenant` prüft und bindet in einer Anweisung; `memberships` ist unter RLS nur im eigenen Kontext lesbar |
| W04 | Kontext entsteht nur in der Auth-Schicht (MK-02, MK-03); unbekannte Body- und Query-Felder ergeben 400; Mandanten-Header werden ignoriert und nicht protokolliert; IdP-Claims begründen nichts (MK-05) | `app.tenant_id` wird nur mit dem Wert aus dem unveränderlichen Kontextobjekt gesetzt (MK-30, MK-31) |
| W05 | Lookup über Präfix und konstantzeitlicher HMAC-Vergleich des ganzen Schlüssels; Schlüssel plus Cookie ergibt 401 (MK-06); Widerruf und Erzeugung laufen über W01-Funktionen | `api_keys` mit zusammengesetztem FK auf `service_accounts`; Auth-Lookup nur über `SECURITY DEFINER`-Funktion mit fester Spaltenliste (Datenmodell) |
| W06 | Einziger Zugriffsweg `tenant_tx(ctx)`: `BEGIN`, dann `set_config('app.tenant_id', $1, true)` als erste Anweisung; Prüfung bei Verbindungsausgabe, dass `current_setting('app.tenant_id', true)` leer ist, sonst Verbindung verwerfen; Lint-Regel gegen `set_config(…, false)` und `SET app.` (MK-T25) | Transaktionslokaler Wert verfällt mit `COMMIT`/`ROLLBACK`; kein Vorgabewert an Rolle oder Datenbank (DBI-CAT-13) |
| W07 | Kein Lazy Loading (ORM-Relationen auf `raise`), kein Cursor über das Transaktionsende (MK-35); Typprüfung: `tenant_tx` akzeptiert nur `TenantContext` (MK-08) | Fehlender Kontext: `app.current_tenant_id()` liefert NULL, Vergleich ist nie wahr, also 0 Zeilen bei `SELECT`/`UPDATE`/`DELETE` und Fehler bei `INSERT` (`WITH CHECK`) |
| W08 | Eine Transaktion je Mandant, Mandant nur aus Mandantenliste oder unter RLS gelesener Jobzeile (MK-50 bis MK-55); «0 Zeilen bei fälligen Daten» ist ein Fehler mit Alarm | Wartungsrolle `gw_job_maint` ohne `BYPASSRLS`; ohne Kontext 0 Zeilen |
| W09 | Export vollständig in `tenant_tx(ctx)` ohne Mandantenparameter (MK-56, MK-57); Ablage und Abruf nur über Registerzeile unter RLS (MK-58, MK-59) | `COPY (SELECT …) TO STDOUT` unterliegt RLS; `COPY FROM` für Laufzeitrollen verboten |
| W10 | `ClassificationContext` und Policy-Momentaufnahme sind unveränderliche Werte je Anfrage (`frozen`), nie Modul- oder Klassenattribute; Cache-Schlüssel enthalten `tenant_id` und Version (MK-16); Inferenzaufruf ohne Verlauf und ohne Feld `context`, jede Anfrage zustandslos (§03, T18) | nicht anwendbar; Prozesszustand liegt ausserhalb der DB. Darum hier nur Anwendungs- und Testkontrolle |
| W11 | `secret_ref` und `endpoint_ref` sind nicht vom Client schreibbar; der Server erzeugt `secret_ref` mit Namensraum aus `ctx.tenant_id` (**Annahme**; §05 nennt nur das Feld); Secret wird write-only übergeben (INV-29) | Unique (`tenant_id`, `secret_ref`); `model_routes.provider_id` mit zusammengesetztem FK |

Regeln für die Antwort auf fremde Ressourcen (gelten für jede Zelle der Matrix):

1. **E1 Status und Code.** Fremd und nicht existierend liefern denselben Status und Code: 404 `NOT_FOUND` für Pfad- und Body-Referenzen; 200 mit leerer Liste für Filterwerte; 400 `INVALID_CURSOR` für Cursor; 403 `FORBIDDEN` für einen Modellalias, der nur in B existiert, wie für einen unbekannten Alias (Fehlerkatalog, Zuordnung in Schritt 3).
2. **E2 Körper und Header.** Antwortkörper byte-gleich nach Entfernen von `request_id`; gleiche Menge an Header-Namen, gleiche `Content-Length`; kein `ETag`, `Location` oder `Retry-After`, der nur bei Existenz entsteht.
3. **E3 Antwortzeit.** Der Weg «fremd» führt dieselbe Abfrage aus wie «nicht vorhanden» (eine Anweisung unter RLS). Die Zeitmessung in ST-TEN-05 ist Plausibilisierung, die Gleichheit des Codepfads ist die eigentliche Kontrolle.
4. **E4 Seiteneffekte.** Kein Auditeintrag, keine Zähleränderung und keine Zeilenänderung im Mandanten B. Ein abgewiesener Versuch darf in A als Ereignis ohne Kennung von B protokolliert werden (**Annahme**, Abgleich mit MK-24).
5. **E5 Kein Egress.** Abgewiesene Data-Plane-Anfragen erzeugen null Aufrufe am Fake Provider und am Fake-Inferenzdienst.

**Änderungsvorschlag ÄV-TEN-01:** Fehlerkatalog R1 auf Body-Referenzen ausdehnen (heute nur Pfadkennungen). Begründung: Ein 400 für fremde und ein 404 für nicht existierende `policy_id` im Body wäre ein Existenz-Orakel.

## Automatisierbare Sicherheitstests

### Matrix Route mal Angriffsart (Generator)

Angriffsarten: **F1** fremde ID (Ressource von B in Pfad, Body, Filter oder Cursor); **F2** fremder Tenant-Kontext (P an A gebunden, Ziel ist eine Ressource von C, in dem P Mitglied ist, oder Rolle aus C wird in A genutzt); **F3** fehlender Kontext (Sitzung von P ohne Auswahl; Datenbank: Transaktion ohne `set_config`); **F4** gefälschter Header (`X-Tenant-Id`, `X-Org-Id`, `Tenant`, `X-Forwarded-User` mit Werten von B, zusätzlich Query `tenant_id`).

Erwartung in jeder Zelle zusätzlich: E1 bis E5 und kein `MARK-B` in der Antwort. «wie ohne» heisst: Antwort gleich der Antwort derselben Anfrage ohne den Header, Daten nur aus A.

| Nr. | Route (§06) | F1 Eingabe → Erwartung | F2 → Erwartung | F3 → Erwartung | F4 → Erwartung | DB-Seite (Tabelle, Login-Rolle) |
|---|---|---|---|---|---|---|
| R01 | POST /v1/chat/completions | `model` = Alias nur in B → 403 `FORBIDDEN` wie unbekannter Alias | Alias nur in C → 403 wie unbekannt | Sitzung ohne Auswahl → 403 `TENANT_SELECTION_REQUIRED` | wie ohne; Fake Provider erhält Route von A | `model_routes`, `policies`, `request_events`; `gw_app_data`, `gw_app_audit` |
| R02 | GET /v1/models | entfällt (keine ID); Liste ohne Aliase von B | Liste nur Aliase von A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `model_routes`; `gw_app_data` |
| R03 | POST /api/v1/privacy/preview | entfällt; Policy von A angewendet (eigener Begriff von B wirkt nicht) | Policy von A, nicht von C | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `policies`; `gw_app_data` |
| R04 | GET /api/v1/me | entfällt; nur eigene Mitgliedschaften | listet A und C, nichts von B | 200 mit Mitgliedschaften, `active_tenant_id` = null (Ausnahme nach MK-12) | wie ohne | `memberships` über `authn`; `gw_app_auth` |
| R05 | GET /api/v1/policies | Cursor aus Antwort an B → 400 `INVALID_CURSOR` wie manipuliert | nur Policies von A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne; Query `tenant_id` → 400 | `policies`; `gw_app_control` |
| R06 | POST /api/v1/policies | `scope_id` eines Teams von B → 404 wie X0 (ÄV-TEN-01) | `scope_id` aus C → 404 | 403 `TENANT_SELECTION_REQUIRED` | Header wie ohne; Body-Feld `tenant_id` → 400 | `policies`, `teams`; zusammengesetzter FK |
| R07 | POST /api/v1/policies/{id}/activate | `id` von B → 404 wie X0 | `id` aus C, P ist dort Freigeber → 404 | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `policy_activations`; `gw_app_control` |
| R08 | GET /api/v1/audit/events | Filter `route_id` von B → 200 leere Liste wie X0; Cursor von B → 400 | nur Ereignisse von A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `request_events`, `admin_events`; `gw_app_audit` |
| R09 | GET /api/v1/usage | Filter `route_id` von B → leere Aggregate wie X0 | nur Aggregate von A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `usage_daily`; `gw_app_control` |
| R10 | POST /api/v1/service-accounts | entfällt; neues Konto entsteht in A | entsteht in A, nie in C | 403 `TENANT_SELECTION_REQUIRED` | wie ohne; `tenant_id` im Body → 400 | `service_accounts`; `WITH CHECK` |
| R11 | POST /api/v1/service-accounts/{id}/keys | `id` von B → 404 wie X0, kein Schlüssel erzeugt | `id` aus C → 404 | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `api_keys` → `service_accounts` FK |
| R12 | DELETE /api/v1/keys/{id} | `id` von KB → 404 wie X0; KB funktioniert danach weiter | `id` aus C → 404 | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `api_keys`; `gw_app_control` |
| R13 | GET /api/v1/provider-configs | Cursor von B → 400; keine Einträge von B | nur Einträge von A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `provider_configs`; `gw_app_control` |
| R14 | POST /api/v1/provider-configs | `secret_ref`/`endpoint_ref` im Body → 400 (unbekanntes Feld, W11) | entsteht in A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `provider_configs`; Unique (`tenant_id`, `secret_ref`) |
| R15 | GET /health/live | entfällt | entfällt | ohne Anmeldung 200, Körper ohne Mandantenbezug | Körper gleich mit und ohne Header | keine Mandantentabelle |
| R16 | GET /health/ready | entfällt | entfällt | ohne Anmeldung, nur internes Netz; Körper ohne Mandanten- und Konfigurationsangaben | Körper gleich mit und ohne Header | Lesezugriff ohne Mandantenkontext |
| Z1 | PUT /api/v1/me/tenant (MK-20; nicht in §06) | B (kein Mitglied) → 404, Bindung bleibt | — | Auswahl ist hier der Zweck | Header wirkungslos | `authn.select_session_tenant` |
| Z2 | Audit-CSV-Export (P10, GAP-API-12; Route offen) | Export-ID von B → 404; Query `tenant_id` → 400 | nur Zeilen von A | 403 `TENANT_SELECTION_REQUIRED` | wie ohne | `request_events`; `COPY … TO STDOUT` |

**Annahme:** Zeilen Z1 und Z2 gehören nicht zu §06. Sie stehen hier, damit der Meta-Test (ST-TEN-01) sie bei ihrer Einführung sofort verlangt.

### Testfälle ST-TEN

Prüfpunkte: **HTTP** = Antwort im Testclient; **DB** = Zustandsvergleich über Superuser im Test-Container (wie Annahme A2 der DB-Suite); **FP** = Fake Provider; **FI** = Fake-Inferenzdienst mit Aufzeichnung; **LOG** = Log-Senke; **SQL** = SQL-Mitschnitt des Treibers. Stufe: Merge-Gate ausser ST-TEN-05 (Nightly).

| ID | Vorbedingung | Eingabe (synthetisch) | Prüfpunkt | Bestanden, wenn | Bezug |
|---|---|---|---|---|---|
| ST-TEN-01 Meta-Test Abdeckung | Anwendung gestartet; Matrixdatei `tests/security/tenant_matrix.toml` (Vorschlag) mit einem Eintrag je Route und Angriffsart; Tabellenliste aus `table_classes.toml` der DB-Suite | Abgleich von (a) allen registrierten Routen der App und der OpenAPI-Datei, (b) allen Tabellen mit Spalte `tenant_id` aus `information_schema.columns` nach Migration, (c) allen Pfadparametern mit Endung `id` | App-Routenliste, OpenAPI, Katalog, Testsammlung von pytest | jede Route hat F1 bis F4 (oder `entfällt` mit Begründung), jede Route mit `{…id}` hat einen F1-Fall, jede Tabelle mit `tenant_id` hat mindestens einen erzeugten ST-TEN-03-Fall (Lesen und Ändern) und eine DBI-MX-Zeile; sonst rot mit Liste der Lücken | INV-23, INV-24, T-SEC-13 |
| ST-TEN-02 Selbsttest (Grenzfall) | wie ST-TEN-01 | Test-App mit zusätzlicher Route `GET /api/v1/dummy/{id}` ohne Matrixeintrag; Migration mit Tabelle `dummy(tenant_id, id)` ohne Testfall | Ergebnis des Meta-Tests | Meta-Test meldet beide Lücken namentlich und schlägt fehl; meldet er nichts, ist das ein kritischer Befund | DBI-SELF |
| ST-TEN-03 generierte Matrix | Testwelt A, B, C, P, KA, KB, X0; je Mandant eine Ressource jedes Typs mit Markierwert | je Zelle der Matrix eine Anfrage; F1 zusätzlich mit X0 als Vergleich | HTTP, DB, FP, LOG | Status und Code wie in der Zelle; E2 erfüllt; kein `MARK-B` in Körper oder Headern; Zeilenprüfsumme aller Tabellen von B vorher gleich nachher; FP 0 Aufrufe bei abgewiesenen R01; kein Mandanten-Header im LOG | T05, T-SEC-14, MK-T01 bis MK-T04 |
| ST-TEN-04 Existenz-Orakel Körper | wie ST-TEN-03 | R07, R11, R12, Z1 je mit ID von B und mit X0 | HTTP | Körper nach Entfernen von `request_id` byte-gleich; Header-Namen gleich; `Content-Length` gleich | INV-24, Fehlerkatalog R1 |
| ST-TEN-05 Existenz-Orakel Zeit (Grenzfall) | eigener Runner, nur dieser Test aktiv; 30 Aufwärmanfragen | je 300 Anfragen «ID von B» und «X0» auf R07 und R12, Reihenfolge gemischt mit festem Seed | HTTP, Zeitstempel am Client | Median-Differenz ≤ max(1 ms, 5 % des Medians) und Kolmogorov-Smirnov-Statistik D ≤ 0.15 (etwa kritischer Wert für α = 0.01 bei n = 300); Berechnung mit Standardbibliothek | INV-24, RISK-SEC-16 sinngemäss |
| ST-TEN-06 Poolwechsel über HTTP | Pool `control` mit Grösse 1; Testhook liefert `pg_backend_pid()` der zuletzt genutzten Verbindung | Folge: OB `GET /api/v1/policies`, OA `GET /api/v1/policies`, OB, P ohne Auswahl, OA | HTTP, SQL, Testhook | gleiche `pg_backend_pid()` für alle Anfragen (Wiederverwendung belegt); jede Antwort enthält nur eigene Markierwerte; Anfrage von P → 403 ohne `set_config` im SQL; erste Anweisung nach jedem `BEGIN` ist `set_config` mit dem Wert des Aufrufers | INV-22, T05, ergänzt DBI-POOL-01 um den HTTP-Pfad |
| ST-TEN-07 Abbruch nach `set_config` (Grenzfall) | wie ST-TEN-06; Testhook verzögert die Abfrage von B um 2 s | OB `GET /api/v1/audit/events` mit Client-Timeout 0.5 s (Verbindungsabbruch), sofort danach OA dieselbe Route | HTTP, SQL, DB `pg_stat_activity` | Antwort an OA enthält keine Zeile von B; Verbindung von B wurde zurückgerollt oder verworfen; `current_setting('app.tenant_id', true)` bei Ausgabe an OA leer | INV-22, DBI-POOL-05 |
| ST-TEN-08 Transaktion ohne `set_config` | Testbuild mit Sabotage-Schalter: `tenant_tx` lässt `set_config` aus (nur im Testpaket vorhanden) | OA `GET /api/v1/policies`; OA `POST /api/v1/policies` mit gültigem Entwurf | HTTP, DB, LOG | GET: Liste leer, keine Zeile von A oder B; POST: 5xx im Fehlerformat (Code gemäss Fehlerkatalog OP-FK-02), keine neue Zeile in `policies`, kein SQL- oder Richtlinientext im Körper und im LOG; Ausgabeprüfung aus MK-T24 schlägt zusätzlich an | INV-22, MK-T24, MK-T31 |
| ST-TEN-09 Hintergrundjob Nutzungsaggregation | `request_events`: A 7 Ereignisse, B 5, C 3 am selben Tag; Fehler bei B per Testhook erzwungen | Aggregationsjob für den Tag über A, B, C; danach OA und OB `GET /api/v1/usage` | DB `usage_daily`, HTTP, SQL | A zeigt `requests` = 7, C = 3; B unverändert ohne Teilergebnis; SQL zeigt je Mandant eigenes `BEGIN` plus `set_config`; Alarm-Ereignis für B in der Log-Senke ohne Inhalte | INV-22, T05, MK-50, MK-53 |
| ST-TEN-10 Job mit fremdem Auslösesignal | Jobzeile in `deletion_jobs` von A | Signal mit `job_id` von A und `tenant_id` von B | DB, LOG | 0 geänderte Zeilen in A und B; Job abgebrochen; Sicherheitsalarm in der Log-Senke | MK-51, MK-52, MK-T30 |
| ST-TEN-11 CSV-Export | Auditor von A; `request_events` von B mit `MARK-B` in `route_id`-Alias und Policy-Version | Export der letzten 7 Tage von A; zweiter Aufruf mit Query `tenant_id` = B; dritter mit Export-ID eines Exports von B | Exportdatei, HTTP, DB `admin_events` | Zeilenzahl gleich Bestand von A; 0 Treffer für `MARK-B` und für jede UUID von B in der Datei; zweiter Aufruf 400; dritter 404 wie X0; genau ein `audit.export` in A, keiner in B | INV-24, INV-34, MK-T32, MK-T33 |
| ST-TEN-12 DB-Rollen direkt gegen PostgreSQL | Schema nur über Migrationen; Verbindung je Laufzeit-Login-Rolle (`gw_app_data`, `gw_app_control`, `gw_app_audit`, `gw_app_auth`, `gw_job_maint`, `gw_app_provision`) | je Rolle: `SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user`; Eigentümer aller Tabellen im Schema `app`; `SET row_security = off` und danach `SELECT` auf `policies` im Kontext A; `ALTER TABLE app.policies NO FORCE ROW LEVEL SECURITY`; `SET ROLE gw_migrator`; `SET ROLE gw_owner` | DB | beide Attribute `false`; keine Tabelle gehört einer Laufzeitrolle; `SELECT` mit `row_security = off` endet mit Fehler (Abfrage wäre von RLS betroffen); `ALTER` und beide `SET ROLE` enden mit Fehler 42501 | INV-22, §05, DBI-CAT-04, DBI-CAT-06 |
| ST-TEN-13 Zusammengesetzte Fremdschlüssel | Kontext A, Rolle `gw_app_control` | `INSERT` in `model_routes` mit `tenant_id` A und `provider_id` von B; `INSERT` in `api_keys` mit `tenant_id` A und `service_account_id` von B | DB | beide mit Fehler 23503 (FK) oder 42501 (RLS); 0 neue Zeilen | INV-24, §05 |
| ST-TEN-14 Rollenübertrag zwischen Mitgliedschaften | P an A gebunden (Rolle Member); in C Freigeber; Entwurf `MARK-A-07` in A, Entwurf in C | P: `POST /api/v1/policies/{A-Entwurf}/activate`; P: dasselbe mit C-Entwurf; P wechselt nach C und aktiviert den A-Entwurf | HTTP, DB `policy_activations` | 403 `FORBIDDEN` (Scope fehlt in A); 404 (Ressource in C); 404 (Ressource in A); keine neue Aktivierung | INV-21, INV-23, MK-T19 |
| ST-TEN-15 Fremder API-Schlüssel | KA, KB aktiv; OA angemeldet | OA `DELETE /api/v1/keys/{id von KB}`; danach KB `GET /v1/models`; OA `POST /api/v1/service-accounts/{sa von B}/keys`; KB plus Sitzungs-Cookie von OA in einer Anfrage | HTTP, DB `api_keys`, `admin_events` | 404, 200 (KB unverändert gültig, `revoked_at` leer), 404 ohne neue Zeile, 401; kein `admin_event` in B | INV-24, INV-27, MK-T06, MK-T07 |
| ST-TEN-16 Klassifikator-Kontext parallel | Policy A ohne eigene Begriffe; Policy B mit eigenem Begriff `ZEDERNPROJEKT-DEMO` (Klasse CONFIDENTIAL, BLOCK); Fake-Inferenzdienst zeichnet jeden Aufruf mit Anfrage-ID auf | 50 parallele Anfragen von KA und 50 von KB auf R03 mit dem Text `Status ZEDERNPROJEKT-DEMO bei Demo Person`; Startsperre für gleichzeitigen Beginn | HTTP, FI | alle Antworten an KA ohne BLOCK wegen CONFIDENTIAL, alle an KB BLOCK; jeder FI-Aufruf enthält nur Kategorien und Begriffe des eigenen Mandanten; kein Aufruf enthält ein Feld `context`, Verlauf oder Text einer anderen Anfrage | T18, INV-09, MK-T17 |

Umsetzungshinweise für den pytest-Generator:

1. Die Matrix ist die Datenquelle; ST-TEN-03 parametrisiert über (Route, Angriffsart, Variante). Testnamen tragen die Matrixkennung, zum Beispiel `test_tenant_matrix[R07-F1-foreign]`, und die Markierung `@pytest.mark.inv("INV-24")`.
2. Zeilenprüfsumme für B: je Tabelle `md5(string_agg(t::text, ',' ORDER BY id))` mit Filter `tenant_id = B`, abgefragt über den Superuser des Test-Containers vor und nach dem Fall.
3. Mandanten-Header werden mit dem Wert von B und mit einem Wert in falscher Form gesendet; beide Varianten müssen «wie ohne» ergeben.
4. Die Testwelt wird je Testlauf neu aus festen Seeds erzeugt; API-Schlüssel entstehen über die Route R11 und liegen nur im Speicher.

## Restrisiko

| Nr. | Restrisiko | Begrenzung | Bewertung |
|---|---|---|---|
| RR-TEN-01 | Wer SQL als Laufzeitrolle frei ausführen kann (SQL-Injection), setzt `app.tenant_id` selbst; RLS schützt dann nicht (DBI-BYP-09) | parametrisierte Abfragen, SAST-Regel gegen dynamisches SQL, App-Autorisierung als zweite Ebene | bleibt; Pentest-Schwerpunkt |
| RR-TEN-02 | Logikfehler in einer neuen Route, die eine Ressource über einen anderen Schlüssel als `id` lädt (zum Beispiel Alias, Präfix) | ST-TEN-01 erzwingt den Fall je Route; Review-Check C-07 | gering, solange der Meta-Test im Merge-Gate läuft |
| RR-TEN-03 | Zeitunterschiede unterhalb der Messgrenze von ST-TEN-05 (Cache-Effekte, Indexseiten im Speicher) | gleicher Codepfad, Rate-Limit, UUID v4 nicht erratbar | gering; Ausnutzung setzt Kenntnis fremder UUIDs voraus |
| RR-TEN-04 | Präfix-Cache des Inferenzdienstes: gemeinsamer Systemprompt ist erwünscht, mandantenspezifische Begriffe im Prompt könnten über Antwortzeiten erkennbar werden | Begriffe der Richtlinie werden deterministisch geprüft und nicht in den Klassifizierer-Prompt geschrieben (**Annahme**, Abgleich mit Vertiefung «Zeit- und Seitenkanäle») | offen, siehe Offene Punkte |
| RR-TEN-05 | Globale Mengen im Systemkatalog (Tabellengrössen) | keine freien Abfragen über die API (DBI-META) | akzeptiert |
| RR-TEN-06 | Demo D1 (Charter §13) nutzt SQLite mit einem Mandanten; RLS, Rollen und Pool sind dort nicht vorhanden | D1 ist kein Mehrmandantensystem; Anwendungsebene (Kontextobjekt, mandantengebundene Repository-Funktionen) wird trotzdem so gebaut | Nachweis erst mit PostgreSQL im MVP; D1 darf keine Mandantentrennung behaupten |
| RR-TEN-07 | Ein kompromittierter Schlüssel von B ist kein Mandantenbruch, sondern gültige Identität von B | Widerruf, Rotation, Fehlversuchszähler (T-SEC-16) | ausserhalb dieser Vertiefung |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-TEN-1 | ÄV-TEN-01: 404 auch für fremde Body-Referenzen | a) Fehlerkatalog R1 erweitern; b) 400 für beide Fälle (fremd und unbekannt) | a); Entscheid API-Designer mit Security Engineer |
| OP-TEN-2 | Herkunft von `secret_ref` (W11) ist in §05 nicht geregelt | a) nur serverseitig erzeugt; b) Client wählt aus einer Liste des eigenen Mandanten | a) |
| OP-TEN-3 | Route und Datenmodell für den CSV-Export (Z2, Registertabelle aus MK-59) fehlen | a) mit GAP-API-12 nach MVP-Kern; b) vorziehen | a); ST-TEN-11 wird mit der Route aktiv, ST-TEN-01 erzwingt das |
| OP-TEN-4 | Behandlung abgewiesener Fremdzugriffe im Audit von A (E4) | a) Ereignis ohne Kennung von B; b) nur Metrik | a), sofern MK-24 nicht widerspricht |
| OP-TEN-5 | RR-TEN-04: Dürfen eigene Begriffe der Richtlinie in den Klassifizierer-Prompt? | a) nein, nur deterministisch; b) ja, ohne Präfix-Cache | a); Abgleich mit dem Local-AI-Spike |
| OP-TEN-6 | ST-TEN-05 braucht einen ruhigen Runner; im geteilten CI ist der Test unzuverlässig | a) Nightly auf eigenem Runner; b) nur Bericht ohne Gate | a), bis Messwerte vorliegen |
| OP-TEN-7 | Backlog: ST-TEN-01, -02, -04 bis -13 gehören zu DB-01 und API-01; ST-TEN-16 zu PRIV-01 | – | Integrator ordnet zu |
