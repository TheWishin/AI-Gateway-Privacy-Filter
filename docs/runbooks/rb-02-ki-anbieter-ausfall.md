# RB-02 Ausfall oder Deaktivierung eines KI-Anbieters

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle Schritt 6 und 7, §04 Audit und Fehler, §04 DoS/Kosten (Circuit Breaker), §05 `provider_configs`, `model_routes`, `admin_events`, §06 Fehlervertrag, §08 Beobachtbarkeit und Betrieb, §09 Vor Providerfreigabe dokumentieren, §10 T07, T10; Charter Abschnitt 9 (Mehranbieter-Ziel) · Runbook-ID: RB-02

Runbook-ID: **RB-02** · Führende Rolle: Betriebsverantwortlicher · Einstieg über [RB-00](rb-00-eskalation-und-bereitschaft.md) (Alarm A7) · Verzeichnis: [README.md](README.md)

Grundlagen im Repository: [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) Abschnitt 5, [fehlerkatalog.md](../design/api/fehlerkatalog.md) Abschnitte 4.8, 4.10 und 5, [audit-ereignisse.md](../design/observability/audit-ereignisse.md) Abschnitt 4, [anbieter-und-modellrouten.md](../ux/screens/admin/anbieter-und-modellrouten.md) Abschnitte 4.3 und 7, [infrastrukturplanung.md](../infrastructure/infrastrukturplanung.md) Abschnitt 11.2.

**Grundregeln (gelten in jedem Schritt)**

| Nr. | Regel | Quelle |
|---|---|---|
| G1 | Das Gateway reagiert auf jede Anbieterstörung selbst sicher: 502 `PROVIDER_ERROR` oder 504 `PROVIDER_TIMEOUT`, keine ungeprüfte Antwort, kein roher Anbieter-Fehlertext. Kein Mensch muss eingreifen, damit nichts Ungeprüftes hinausgeht. | §06, T10 |
| G2 | Keine automatische Wiederholung nach unklarem Zustand. Wiederholt wird nur, was eindeutig nicht gesendet wurde, höchstens einmal, auf derselben Route. Status 429 und 5xx des Anbieters werden nicht wiederholt. | §06; Fehlerklassen 5.2 Regeln 4 und 5 |
| G3 | Kein automatischer Wechsel von Anbieter, Modell oder Region. Es gibt keine Ausweichroute, die das System selbst wählt. | §02 Schritt 6, T10; Charter Abschnitt 9 |
| G4 | Eine andere Route wird nur nach Regel AR-1 bis AR-7 (Abschnitt 4.3) genutzt: bereits geprüft, für den Mandanten freigegeben, ausdrücklicher Entscheid des Tenant owner, offen mitgeteilt. | §09, Charter Abschnitt 9 |
| G5 | Abschalten darf jederzeit, wer dazu berechtigt ist (Tabelle 1.2). Einschalten nur nach Abschnitt 4.2 mit bestandenem Verbindungstest mit synthetischem Text. | RB-01 G2 für das Abschalten; das Einschalten ist hier kein S1-Fall und folgt 4.2 |
| G6 | Diagnose nur über Audit-Metadaten, technische Metriken und Logzeilen ohne Inhalt (Abschnitt 3). Rohtexte, Treffertexte, Prompt-Hashes und Modellantworten werden weder erhoben noch nachträglich gesammelt, auch nicht beim Anbieter angefordert. | §04 Audit und Fehler, §04 Incident Response |
| G7 | Alle Zeitziele sind Annahmen für den Pilot und keine Zusage an Kunden (RB-00 1.2). | RB-00 OP-07 |

Geltungsbereich (Annahme): Pilotbetrieb mit echten Anbieter-Routen. Im Demo D1 ist der Demo-Anbieter ohne Netzwerk Standard; echte Anbieter laufen dort nur mit dem Schlüssel des Kunden und synthetischen Daten. Ein Ausfall im Demo wird mit denselben Schritten als Übung behandelt, ohne Kundenmitteilung.

## 1. Auslöser

### 1.1 Auslöser und Schweregrad

| Nr. | Auslöser | Quelle (Metadaten) | Stufe nach RB-00 |
|---|---|---|---|
| P1 | Zeitüberschreitung beim Anbieter gehäuft | `gateway_provider_requests_total{outcome="timeout"}`; Audit `status=provider_timeout` | S3; S2, wenn Fehlerquote einer Route > 50 % über 15 min |
| P2 | Anbieter antwortet mit 429 (Kontingent des Anbieterkontos) | Audit `status=provider_error`, `reason_code=provider_rate_limited` | S3; S2, wenn > 50 % über 15 min |
| P3 | Ungültige Antworten (kein JSON, Schemafehler, abgeschnitten, Toolaufruf). Nicht dazu gehört `output_empty_after_check` (Hinweis zu P3 unter der Tabelle) | Audit `reason_code=provider_invalid_response`; ergänzend `status=blocked_output` mit `output_schema_invalid` oder `output_unsupported_type` (Abgrenzung offen, OP-04) | S3; S2, wenn > 20 % über 15 min |
| P4 | Totalausfall: Circuit Breaker offen oder 5xx bzw. Verbindungsfehler bei praktisch allen Anfragen | `gateway_provider_circuit_open=1` länger als 5 min; `reason_code` `provider_http_error`, `provider_connection_failed` | S2 |
| P5 | Anbieter meldet Störung auf seiner öffentlichen Statusseite, eigene Metriken noch unauffällig | öffentliche Statusseite | S3 (Beobachtung) |
| P6 | Bewusste Deaktivierung: Vertrag oder Region nicht mehr bestätigt, Anbieter ändert Bedingungen, Kundenwunsch, geplante Wartung | Entscheid Tenant owner oder Owner LeLu KLG | S4 (geplant) |
| P7 | Kundenmeldung «Modell antwortet nicht» mit `request_id` und Fehlercode | Kontaktkanal Support | nach Diagnose P1 bis P4 |

Startwerte für Schwellen sind Annahmen und werden im Pilot kalibriert (RB-00 OP-07). Die Metrik trägt nach Infrastrukturplanung 11.2 nur `adapter_type` und `outcome`, keinen Routenbezug; die Fehlerquote je Route stammt aus `request_events` (Abschnitt 3.2).

Hinweis zu P3: `output_empty_after_check` ist kein Anbieterfehler und zählt nicht zur Quote von P3. Der Anbieter hat gültig geantwortet, erst nach der Antwortprüfung blieb kein sichtbarer Text übrig: leer oder nur Leerraum, meist weil die Antwort am Längenlimit endete (`finish_reason: length`) und die Prüfung das einzige, unfertige Wort entfernt hat (ADR-017 R-17-11). Der Client erhält wie bei P3 502 `PROVIDER_ERROR`. Im Demo D1 ist der Fall am Auditabschluss erkennbar: `request.failed` mit `error_code` `PROVIDER_ERROR` und gesetztem `decision`, dem Entscheid der Antwortprüfung. Bei Anbieterfehlern fehlt `decision` (Abfrage für D1 in 3.2). Die Logzeile von `gateway.data` heisst `output_empty_after_check`, nicht `provider_failed`, und trägt keinen Grundcode (Quelle in 3.1). Im Auditkatalog des Zielzustands fehlt dafür noch ein Grundcode (OP-08). Häufen sich solche Fälle, ist das kein Grund, die Route zu deaktivieren (Tabelle 2.6). Ursache ist meist ein kleines `max_tokens` der aufrufenden Anwendung; der Betriebsverantwortliche weist den Tenant owner darauf hin. Ein Modell mit Denkphase führt nur dann zu diesem Fall, wenn sein sichtbarer Text vor dem Limit nur aus Leerraum oder aus einem einzigen unfertigen Wort (allenfalls nach Leerraum) bestand. Verbraucht die Denkphase das ganze Limit, ist der sichtbare Text exakt leer, und schon der Adapter verwirft die Antwort (Anthropic- und OpenAI-Adapter, Prüfung auf leeren Text). Dieser Fall wird weiterhin als `provider_failed` mit Grundcode `response_schema` protokolliert und zählt zu P3.

**Nicht Auslöser dieses Runbooks, sondern Übergabe:**

| Befund | Weiter mit |
|---|---|
| Egress-Ablehnung (`egress_proxy_denied_total` > 0, Fehlerklasse `egress_denied`) | [RB-01](rb-01-datenschutzvorfall.md), S1 |
| Anbieter lehnt Schlüssel ab (401/403, `upstream_auth_failed`), Verdacht auf offengelegten Schlüssel | RB-04 |
| Anbieter meldet Vorfall in seiner Verarbeitung (RB-00 M9) | [RB-01](rb-01-datenschutzvorfall.md), S1 |
| `reconciled`/`outcome_unknown` gehäuft (Versand ohne belegten Ausgang) | [RB-01](rb-01-datenschutzvorfall.md) A3 prüfen |
| Gateway-eigenes 429 `RATE_LIMITED` oder Budget erschöpft | RB-11 |
| `blocked_output` mit `output_sensitive_data` gehäuft | RB-12; bei Verdacht auf Abfluss RB-01 |

### 1.2 Rollen, Rechte und Stellvertretung

| Rolle | Darf in diesem Runbook | Stellvertretung |
|---|---|---|
| Betriebsverantwortlicher | Alarm annehmen, diagnostizieren; Route oder Anbieter eines Mandanten deaktivieren, wenn die Störung anhält (Schritt 2.4, Annahme, siehe unten); plattformweite Sperre eines Anbieters (Schritt 4.1.4); Reaktivierung eigener Sperren; Statusmitteilungen | Owner LeLu KLG |
| Owner LeLu KLG | Entscheid über plattformweite Sperre länger als 1 Arbeitstag, über bewusste Deaktivierung (P6) durch LeLu KLG, über Kundenmitteilung an alle Mandanten | Betriebsverantwortlicher (nur Sofortmassnahmen und S2-Wiederanlauf, RB-00 4.3) |
| Tenant owner | jederzeit eigene Routen und Anbieter deaktivieren und reaktivieren; als einzige Rolle eine andere freigegebene Route für den Mandanten nutzen (AR-3); Supportanfrage beim Anbieter bei eigenem Anbieterkonto (BYOK) | gemäss Kundenorganisation |
| Datenschutzverantwortliche des Kunden | vor Wechsel in eine andere Jurisdiktion informiert werden und diesen beurteilen (AR-5) | gemäss Kundenorganisation |
| Security Engineer | nur bei Übergabe an RB-01 oder RB-04 | RB-00 OP-03 |

Annahme zum Eingriff des Betriebs: Master v0.2 §04 gibt dem Platform operator keinen standardmässigen Zugriff auf Kundenkonfiguration, und der Entwurf anbieter-und-modellrouten.md (Regel 10) erlaubt Änderungen an Anbietern und Routen nur dem Tenant owner. Dass der Betriebsverantwortliche Routen eines Mandanten abschalten und eigene Sperren wieder aufheben darf, braucht deshalb eine vertragliche Grundlage und eine eigene, auditierte Berechtigung, die nur diese Statuswechsel erlaubt (OP-07). Bis dahin informiert der Betriebsverantwortliche den Tenant owner mit K1 und empfiehlt das Abschalten; die plattformweite Sperre (4.1.4) bleibt davon unberührt.

Ausserhalb der Bürozeiten (RB-00 2.2, Option A): Das Gateway antwortet weiter mit 502/504, der Circuit Breaker schützt den Anbieter vor Lastspitzen. Bearbeitung durch den Betriebsverantwortlichen ab dem nächsten Arbeitstag 08:00. Der Tenant owner kann selbst deaktivieren und, nach AR-1 bis AR-7, auf eine andere freigegebene Route wechseln. Ob P4 ausserhalb der Bürozeiten zugestellt wird (Option B), ist offen (OP-01).

## 2. Sofortmassnahmen

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 2.1 | Betriebsverantwortlicher | Alarm quittieren, Ereignisprotokoll nach RB-00 6.2 anlegen, Auslöser P1 bis P7 und Stufe festhalten | S2 ≤ 30 min, S3 nächster Arbeitstag |
| 2.2 | Betriebsverantwortlicher | Prüfen, dass das System sicher reagiert: Antworten sind 502/504, kein Anstieg von `egress_proxy_denied_total`, keine Häufung `outcome_unknown`. Abweichung → Übergabe nach Tabelle 1.1 | ≤ 10 min nach 2.1 |
| 2.3 | Betriebsverantwortlicher | Umfang bestimmen: betroffener `adapter_type`, betroffene `route_id` und Anzahl Mandanten aus `request_events` (Abfrage 3.2) | ≤ 30 min nach 2.1 |
| 2.4 | Betriebsverantwortlicher | Massnahme nach Entscheidungstabelle 2.6 wählen und ausführen; Deaktivierung nach Abschnitt 4.1 | ≤ 15 min nach 2.3 |
| 2.5 | Betriebsverantwortlicher | Bei S2 oder wenn Tabelle 2.6 es verlangt: Statusmitteilung K1 (Abschnitt 5.2) an die Tenant owner der betroffenen Mandanten | ≤ 2 h nach 2.1 in Bürozeiten |
| 2.7 | Betriebsverantwortlicher | Eskalation nach RB-00 1.2 und 4.6: Ist ein S2 nach 4 h nicht behoben oder ist mehr als ein Mandant betroffen, Owner LeLu KLG mit Optionen informieren (abwarten, Route dauerhaft deaktivieren, alle Mandanten informieren) | sofort bei Eintritt, in Bürozeiten |

### 2.6 Entscheidungstabelle Symptom → Massnahme

Es gilt die erste zutreffende Zeile von oben. Die Zeilen zu P2, P3, P4 und P6 gehen den allgemeinen Zeilen zur Fehlerquote vor.

| Symptom (Metadaten) | Dauer | Massnahme | Begründung |
|---|---|---|---|
| P6: bewusste Deaktivierung | geplant | **Route deaktivieren** nach Ankündigung (K3) | Vertrag oder Region nicht mehr bestätigt: Route bleibt aus (§09) |
| P4: Totalausfall, Circuit Breaker offen | < 30 min | **Circuit Breaker prüfen** (3.3.3), Statusseite lesen (3.3.4), K1 vorbereiten | Gateway lehnt bei offenem Breaker ohne Verbindungsaufbau ab (502); kurze Ausfälle erholen sich oft selbst |
| P4: Totalausfall, Circuit Breaker offen | ≥ 30 min | **Route deaktivieren** (4.1); bei allen Mandanten eines Anbieters: plattformweite Sperre (4.1.4); K1 senden | klare Meldung «deaktiviert» statt wiederholter Zeitüberschreitung |
| P3: ungültige Antworten > 20 %, ohne `output_empty_after_check` (Hinweis zu P3 in 1.1) | ≥ 15 min | **Route deaktivieren** (4.1) | Antworten werden ohnehin verworfen, Anfragen aber übermittelt und abgerechnet |
| P2: 429 des Anbieters bei einem Mandanten | ≥ 15 min | **abwarten**; Tenant owner informieren. Bei eigenem Anbieterkonto des Kunden (BYOK) liegt das Kontingent beim Kunden; bei einem Anbieterkonto der LeLu KLG prüft der Owner LeLu KLG Kontingent und Vertrag | 429 wird nicht wiederholt (G2); Lösung liegt beim Kontoinhaber |
| Circuit Breaker öffnet und schliesst wiederholt (Flattern) | ≥ 15 min | **Circuit Breaker prüfen**; Parameter nicht zur Laufzeit lockern; bei Fortdauer Route deaktivieren | jeder Halboffen-Versuch ist eine echte, bezahlte Anfrage |
| Einzelne 504 oder 502, Fehlerquote der Route < 10 % | beliebig | **abwarten**, beobachten; kein Eingriff | normale Schwankung; jede Wiederholung durch den Client kann doppelt abgerechnet werden |
| Fehlerquote ≥ 10 % (P1, P2, P5) | < 30 min | **abwarten**, Statusseite des Anbieters prüfen (3.3.4) | Störung beim Anbieter, Gateway reagiert sicher |
| Fehlerquote ≥ 10 % | ≥ 30 min | **Circuit Breaker prüfen** (3.3.3); K1 senden, Tenant owner auf Selbsthilfe hinweisen; bei > 50 % über 30 min Route deaktivieren (4.1) | Kosten und Wartezeiten der Nutzenden begrenzen |
Hinweis zur Doppelabrechnung (§06; Fehlerkatalog R5): `POST /v1/chat/completions` ist nicht idempotent, das Gateway hält im MVP keinen Antwortspeicher. Wiederholt ein Client nach 502, 504 oder eigener Zeitüberschreitung, kann dieselbe Anfrage erneut übermittelt und vom Anbieter erneut verrechnet werden. Während einer Störung steigt dieses Risiko, weil gängige SDKs 5xx von sich aus wiederholen. Die Mitteilungen K1 und K2 enthalten deshalb den Hinweis, automatische Wiederholungen für 502 und 504 auszuschalten.

## 3. Diagnose ohne Rohtext

### 3.1 Erlaubte Quellen und Verbote

| Erlaubt | Inhalt |
|---|---|
| `request_events` (Audit-Allowlist §04) | `request_id`, `tenant_id`, `route_id`, `created_at`, `event_type`, `status`, `reason_code`, `latency_ms`, `provider_latency_ms`, Tokens und Kosten sofern vorhanden |
| `request_events` des Demo-Stores (nur Demo D1, SQLite) | `request_id`, `event_type`, `occurred_at`, `route` (Alias), `decision`, `status`, `error_code`, `provider_dispatched`, `latency_ms`, Tokens sofern vom Anbieter gemeldet, auch bei verworfener Antwort (`request.failed`, `request.blocked` nach Versand); kein `reason_code` |
| Anwendungslog des Gateways, Logger `gateway.data` (nur Demo D1) | eine Zeile je Fehler mit dem Ereignisnamen, zum Beispiel `provider_failed` oder `output_empty_after_check`, nie Text (INV-14). Die Request-ID hängt als Feld am Logeintrag, bei `provider_failed` zusätzlich der Grundcode; `output_empty_after_check` trägt keinen Grundcode. Die Konsolenausgabe von `gateway-demo` zeigt nur Zeit, Stufe, Logger und Ereignisnamen |
| `admin_events` | Konfigurationsänderungen an `provider_configs`, `model_routes`, Schlüsseln im Zeitfenster |
| Technische Metriken (§08, Infrastrukturplanung 11.2) | `gateway_provider_requests_total{adapter_type,outcome}`, `gateway_provider_circuit_open`, `gateway_request_duration_seconds{phase="provider"}`, `gateway_build_info` |
| Konfiguration ohne Secret | `model_routes` (Alias, `model_id`, `status`), `provider_configs` (`adapter_type`, `endpoint_ref`, `region_claim`, `approved_at`, `status`) |
| Öffentliche Statusseite des Anbieters | nur lesen; keine Anmeldung mit Kundendaten |
| Nachstellung | Verbindungstest mit synthetischem Text (Admin-Oberfläche «Verbindung testen») |

Die Diagnose stützt sich ausschliesslich auf die Quellen dieser Tabelle. Verboten (G6, RB-00 3.2): Rohtexte, Treffertexte, Prompt-Hashes, Modellantworten, Anbieter-Fehlertexte und Antwort-Header zu erheben, anzufordern oder nachträglich zu sammeln; Body-Logging oder Debug-Level einzuschalten; den Anbieter um Herausgabe von Anfrageinhalten zu bitten; Kunden um Beispieltexte zu bitten. Von Kunden werden nur `request_id`, Zeit und Fehlercode erfragt.

### 3.2 Fehlerquote je Route (Abfragebeispiel)

Ausführung über eine dafür autorisierte Leserolle; der Zugriff selbst wird protokolliert (§04). Mandantenübergreifend nur aggregiert (§05 «Cross-Tenant Analytics nur aggregiert und autorisiert»). Annahme: Diese Rolle ist im Rollen- und RLS-Konzept noch festzulegen; die Maintenance-Rolle ist nach §05 auf Retention begrenzt (OP-07). Das Beispiel liest nur Allowlist-Felder.

```sql
-- error rate per route in a time window; metadata only
-- denominator: only completions that reached the provider step
SELECT route_id,
       count(*)                                            AS attempted,
       count(*) FILTER (WHERE status = 'provider_timeout') AS timeouts,
       count(*) FILTER (WHERE status = 'provider_error')   AS errors,
       round(100.0 * count(*) FILTER (WHERE status IN ('provider_timeout','provider_error'))
             / count(*), 1)                                AS error_pct
FROM request_events
WHERE event_type = 'completed'
  AND status IN ('succeeded','provider_error','provider_timeout','blocked_output')
  AND route_id IS NOT NULL
  AND created_at >= :window_start AND created_at < :window_end
GROUP BY route_id
ORDER BY error_pct DESC;
```

Der Nenner enthält nur Abschlüsse mit Anbieterbezug; `blocked_input`, `rejected` und `privacy_unavailable` würden die Quote verwässern, weil dort nichts gesendet wurde. Zusätzlich nach `reason_code` gruppieren, um P1 bis P4 zu unterscheiden. `route_id` ist mandantenbezogen (§05 `model_routes.tenant_id`); für die Sicht je Anbieter über alle Mandanten über `model_routes.provider_id` → `provider_configs.adapter_type` verbinden und nach `adapter_type` gruppieren. Die Anzahl Mandanten wird als Zahl (`count(DISTINCT tenant_id)`) ermittelt, nicht als Liste in Tickets übernommen. Syntaxprobe: Die Abfrage lief am 15.12.2026 gegen eine SQLite-Attrappe mit vier synthetischen Zeilen und ergab die erwartete Quote (2 von 3 Anbieterabschlüssen = 66.7 %, die `blocked_input`-Zeile zählt nicht); gegen PostgreSQL nicht ausgeführt.

**Demo D1.** Der Demo-Store (SQLite) kennt die Ereignisse `request.started` und als Abschluss `request.succeeded`, `request.blocked` oder `request.failed`, aber keinen `reason_code`; die Route steht als Alias in `route`, die Zeit in `occurred_at` (UTC, Form `2026-12-16T09:00:00.000000Z`). Den Anbieterbezug zeigt `provider_dispatched = 1`; Anbieterfehler vor dem Versand haben `0` und zählen über `error_code` mit. Anbieterfehler sind `request.failed` mit `PROVIDER_TIMEOUT` oder mit `PROVIDER_ERROR` ohne `decision`. `request.failed` mit `PROVIDER_ERROR` und gesetztem `decision` ist `output_empty_after_check` (Hinweis zu P3 in 1.1). Die Abfrage weist diesen Fall in einer eigenen Spalte aus und zählt ihn nicht als Fehler:

```sql
-- D1 demo store (SQLite): error rate per route alias; metadata only
-- output_empty_after_check: request.failed, PROVIDER_ERROR, decision set -> not an error
SELECT route,
       count(*)                                                     AS attempted,
       count(*) FILTER (WHERE error_code = 'PROVIDER_TIMEOUT')      AS timeouts,
       count(*) FILTER (WHERE error_code = 'PROVIDER_ERROR'
                          AND decision IS NULL)                     AS errors,
       count(*) FILTER (WHERE error_code = 'PROVIDER_ERROR'
                          AND decision IS NOT NULL)                 AS empty_after_check,
       round(100.0 * count(*) FILTER (WHERE error_code IN ('PROVIDER_TIMEOUT','PROVIDER_ERROR')
                                        AND decision IS NULL)
             / count(*), 1)                                         AS error_pct
FROM request_events
WHERE event_type IN ('request.succeeded','request.blocked','request.failed')
  AND (provider_dispatched = 1 OR error_code IN ('PROVIDER_TIMEOUT','PROVIDER_ERROR'))
  AND occurred_at >= :window_start AND occurred_at < :window_end
GROUP BY route
ORDER BY error_pct DESC;
```

Ohne `reason_code` trennt das Audit im Demo D1 die Anbieterfehler nicht nach P2, P3 und P4. Den Grundcode trägt nur die Logzeile `provider_failed` als Feld, und die Konsole gibt ihn nicht aus (3.1). Für P3 ist die Spalte `errors` deshalb nur eine obere Grenze. Syntaxprobe: Die Abfrage lief am 16.12.2026 gegen einen neu angelegten Demo-Store mit neun synthetischen Anfragen und ergab die erwarteten Werte: Route `demo` mit 6 Abschlüssen mit Anbieterbezug, 1 Zeitüberschreitung, 2 Anbieterfehlern (einer davon vor dem Versand), 1 Fall `output_empty_after_check` und 50.0 % Fehlerquote. Die Sperre bei der Eingabe und ein 503 vor dem Versand zählten nicht.

### 3.3 Diagnoseschritte

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 3.3.1 | Betriebsverantwortlicher | Zeitfenster festlegen: erster Anstieg in `gateway_provider_requests_total{outcome!="ok"}`, letzter guter Wert; Auslieferungen und Konfigurationsänderungen im Fenster (`gateway_build_info`, `admin_events`). Fällt der Beginn auf eine Auslieferung → RB-08 | ≤ 30 min |
| 3.3.2 | Betriebsverantwortlicher | Abfrage 3.2 ausführen; Ergebnis als Zahlen ins Ereignisprotokoll: Fehlerquote je `route_id`, `reason_code`-Verteilung, betroffene Mandanten (Anzahl), `provider_latency_ms` p95 | ≤ 30 min nach 3.3.1 |
| 3.3.3 | Betriebsverantwortlicher | Circuit Breaker prüfen: Zustand `gateway_provider_circuit_open` je `adapter_type` und Instanz, Häufigkeit des Öffnens. Die Metrik trägt keinen Routenbezug; welche Route betroffen ist, zeigt nur Abfrage 3.2. Startwert (Annahme, t11-Testfall A-T11-05): öffnet nach 3 Fehlern in Folge für 30 s, je Prozess und Route. Parameter werden im Störfall nicht verändert; eine Anpassung ist eine Konfigurationsänderung mit Review | ≤ 15 min |
| 3.3.4 | Betriebsverantwortlicher | Öffentliche Statusseite des Anbieters lesen und Ergebnis mit Zeitstempel protokollieren (gemeldete Störung ja/nein, betroffene Region und Dienst). Die Adresse steht im Anbieterdossier unter `docs/providers/<anbieter>/` (OP-03) | ≤ 15 min |
| 3.3.5 | Betriebsverantwortlicher | Verbindungstest mit synthetischem Text für die betroffene Route ausführen. Ergebnis: bestanden, `TEST_TIMEOUT` oder Fehlercode | ≤ 10 min |
| 3.3.6 | Betriebsverantwortlicher | Ursache einordnen: Anbieter (Statusseite bestätigt, alle Mandanten des Anbieters betroffen), Anbieterkonto des Kunden (nur ein Mandant, 429 oder 401/403), Gateway oder Netz (alle Anbieter betroffen → RB-08 oder Infrastruktur). Einordnung mit Begründung protokollieren | ≤ 1 h nach 2.1 |
| 3.3.7 | Betriebsverantwortlicher (bei eigenem Anbieterkonto des Kunden, BYOK: Tenant owner) | Supportanfrage beim Anbieter nur, wenn die Statusseite nichts meldet und die Störung länger als 2 h anhält (Annahme). Inhalt ausschliesslich: Zeitfenster in UTC, `model_id`, Endpunkt-Region, HTTP-Statusklasse und Anzahl Fehler. Keine Mandantennamen, keine Prompts, keine Antworten, keine Personendaten, keine Gateway-`request_id` mit Kundenbezug | ≤ 30 min nach Ablauf der 2 h, in Bürozeiten |

## 4. Behebung

### 4.1 Route oder Anbieter deaktivieren

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 4.1.1 | Tenant owner oder Betriebsverantwortlicher (nur mit Berechtigung nach 1.2, OP-07) | Route deaktivieren über Admin-Oberfläche «Route deaktivieren» bzw. Control Plane: `model_routes.status` von `active` auf `disabled`. Der Dialog nennt: «Es gibt keine automatische Ausweichroute.» | ≤ 5 min |
| 4.1.2 | Tenant owner oder Betriebsverantwortlicher (nur mit Berechtigung nach 1.2, OP-07) | Sind alle Routen eines Anbieters beim Mandanten betroffen: «Anbieter deaktivieren», `provider_configs.status` auf `disabled`; alle Routen dieses Anbieters werden deaktiviert, der Schlüssel bleibt hinterlegt | ≤ 5 min |
| 4.1.3 | Betriebsverantwortlicher | Admin-Audit prüfen: je Änderung ein `admin_events`-Eintrag mit `actor_ref`, `action`, `resource_id`, `created_at` und `safe_metadata` = {vorheriger Status, neuer Status, Grund aus geschlossener Liste: `provider_outage`, `provider_rate_limited`, `provider_invalid_response`, `planned_deactivation`, `contract_not_confirmed`, `customer_request`}. Fehlt der Eintrag: Änderung gilt als nicht nachgewiesen → Auditfehler nach RB-00 4.4 | ≤ 5 min nach 4.1.1 |
| 4.1.4 | Betriebsverantwortlicher | Betrifft der Totalausfall einen Anbieter bei allen Mandanten: plattformweite Sperre des `adapter_type` (Annahme: Plattformschalter, siehe OP-02). Eintrag im Plattform-Admin-Audit. Den Anbieter-Host nicht aus der Egress-Allowlist entfernen, solange noch Routen darauf aktiv sind: Jede Anfrage erzeugt dann `egress_denied` und einen Egress-Alarm, der nach Tabelle 1.1 an RB-01 (S1) geht | ≤ 15 min |
| 4.1.5 | Betriebsverantwortlicher | Wirkung prüfen: neue Anfragen auf der Route enden ohne Verbindungsaufbau (Audit `status=rejected`, `reason_code=route_not_approved`). Die Metrik `gateway_provider_requests_total` dieses `adapter_type` fällt nur bei plattformweiter Sperre auf 0, weil sie keinen Routen- oder Mandantenbezug hat | ≤ 5 min nach Schaltung |
| 4.1.6 | Owner LeLu KLG | Entscheid, ob eine plattformweite Sperre länger als 1 Arbeitstag bestehen bleibt und ob alle Mandanten informiert werden; Entscheid im Ereignisprotokoll | ≤ 1 Arbeitstag nach 4.1.4 |

Annahme zu den Statuswerten: `active`/`disabled` (Route) und `approved`/`disabled` (Anbieter) folgen den Entwürfen in anbieter-und-modellrouten.md 4.3 und der Adapter-Spezifikation; die Wertelisten sind in §05 nicht festgelegt (OP-04).

### 4.2 Route reaktivieren

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 4.2.1 | Betriebsverantwortlicher | Voraussetzungen prüfen: Statusseite meldet Behebung oder eigene Diagnose zeigt Ursache behoben; Fehlerquote anderer Mandanten auf dem Anbieter < 10 % über 30 min (falls vorhanden) | ≤ 1 h nach Behebungsmeldung in Bürozeiten, sonst nächster Arbeitstag |
| 4.2.2 | Betriebsverantwortlicher oder Tenant owner | Freigabe noch gültig: `provider_configs.approved_at` gesetzt, Vertrag und Region unverändert dokumentiert (§09). Hat sich am Vertrag oder an der Region etwas geändert: Route bleibt aus, neue Prüfung nach Anbieterdossier | ≤ 15 min |
| 4.2.3 | Betriebsverantwortlicher oder Tenant owner | Verbindungstest mit synthetischem Text bestanden | ≤ 10 min |
| 4.2.4 | Tenant owner oder Betriebsverantwortlicher (wer deaktiviert hat, Regel unten) | Reaktivieren: plattformweite Sperre aufheben (4.1.4 rückgängig), dann `provider_configs.status` auf `approved` und nur die Routen auf `active`, die laut `admin_events` vor der Störung aktiv waren; Admin-Audit-Eintrag wie 4.1.3 mit Grund `provider_recovered` | ≤ 5 min |
| 4.2.5 | Betriebsverantwortlicher | Erste 30 min beobachten: Fehlerquote der Route nach Abfrage 3.2; bei erneutem Anstieg zurück zu 4.1 | 30 min |

Regel zur Reaktivierung: Eine vom Tenant owner deaktivierte Route reaktiviert nur der Tenant owner. Eine vom Betriebsverantwortlichen deaktivierte Route reaktiviert der Betriebsverantwortliche nach S2-Regel (RB-00 4.3) und informiert den Tenant owner (K2). Eine bewusste Deaktivierung (P6) wird nur nach Entscheid der Stelle aufgehoben, die sie beschlossen hat.

### 4.3 Regel für Ausweichrouten

| Nr. | Regel |
|---|---|
| AR-1 | Das Gateway wechselt nie selbst auf eine andere Route, einen anderen Anbieter, ein anderes Modell oder eine andere Region (G3). |
| AR-2 | Als Ausweichroute kommt nur eine Route in Frage, die für diesen Mandanten bereits den Status «geprüft» oder «aktiv» hat: Vertrag und Auftragsbearbeitung geprüft, Region dokumentiert, Verbindungstest bestanden (§09). Eine Route wird nicht im Störfall erst geprüft. |
| AR-3 | Die Nutzung entscheidet ausdrücklich der Tenant owner. Der Betriebsverantwortliche darf frühestens mit K1 (S2 oder anhaltende Störung nach Tabelle 2.6) mitteilen, welche Routen beim Mandanten bereits geprüft sind; er aktiviert sie nicht für den Kunden. |
| AR-4 | Die Ausweichroute muss mindestens so streng sein wie die gestörte: `data_class_limit` nicht höher, gleiche oder strengere aktive Policy-Version. Policy-Lockerung für die Ausweichroute ist ausgeschlossen. |
| AR-5 | Führt die Ausweichroute zu einem anderen Anbieter oder in eine andere Region bzw. Jurisdiktion, informiert der Tenant owner vor der Nutzung die Datenschutzverantwortliche des Kunden. Sachstand: Eine Bekanntgabe ins Ausland richtet sich nach DSG Art. 16 ff.; rechtliche Prüfung erforderlich. |
| AR-6 | Bevorzugt nutzt der Client die Ausweichroute über ihren eigenen Alias (z. B. `approved-general-alt`, Beispielname), den er ausdrücklich wählt. Ein bestehender Alias wird nur auf Entscheid des Tenant owner auf eine andere Route umgestellt, mit vorheriger Mitteilung an die Nutzenden (Text K4); sonst wäre der Wechsel für sie unsichtbar. |
| AR-7 | Jede Aktivierung und Umstellung erzeugt einen Admin-Audit-Eintrag. Nach Behebung entscheidet der Tenant owner über die Rückkehr; auch diese wird mitgeteilt. |

Annahme: Das Umstellen eines Alias auf eine andere Route ist in der Control Plane noch nicht spezifiziert (OP-05).

## 5. Kommunikation

### 5.1 Wer informiert wen wann

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 5.1.1 | Betriebsverantwortlicher | S2 oder nach Tabelle 2.6: Text K1 an die Tenant owner der betroffenen Mandanten über den im Vertrag hinterlegten Kanal | ≤ 2 h nach 2.1 in Bürozeiten |
| 5.1.2 | Betriebsverantwortlicher | Bei jeder wesentlichen Änderung (Deaktivierung, neue Lage beim Anbieter) Folgemitteilung | spätestens alle 4 h in Bürozeiten |
| 5.1.3 | Betriebsverantwortlicher | Nach Reaktivierung Text K2 | ≤ 1 h nach 4.2.5 |
| 5.1.4 | Owner LeLu KLG | P6 durch LeLu KLG: Text K3 an alle betroffenen Tenant owner | ≥ 5 Arbeitstage vor Abschaltung, ausser bei sofortigem Handlungsbedarf aus §09 |
| 5.1.5 | Tenant owner | Bei Ausweichroute: Datenschutzverantwortliche des Kunden informieren (AR-5), Nutzende mit Text K4 | vor Nutzung |
| 5.1.6 | Betriebsverantwortlicher | S3 ohne Mitteilungspflicht nach Tabelle 2.6: keine Kundenmitteilung, nur Wochenbericht an Owner LeLu KLG | wöchentlich |

Inhalt jeder Mitteilung: was passiert ist, was gesperrt ist, was der Kunde tun kann, wann die nächste Mitteilung kommt. Keine Inhalte, keine Ursachenvermutung ohne Befund, keine Mandantennamen anderer Kunden.

### 5.2 Kundentexte (Hausstil)

Platzhalter in spitzen Klammern werden vor dem Versand ersetzt.

**K1 Störung**

> Betreff: Störung beim KI-Anbieter <Anbieter> – Route <Alias>
>
> Guten Tag
>
> Seit <Zeit> Uhr beantwortet <Anbieter> Anfragen über die Route <Alias> nicht zuverlässig. Gateway AI gibt in diesem Fall eine Fehlermeldung zurück (Code 502 oder 504). Unbeantwortete Anfragen leitet Gateway AI nicht an einen anderen Anbieter weiter.
>
> Was das für Sie bedeutet: Anfragen über diese Route können fehlschlagen. Eine Anfrage kann beim Anbieter angekommen sein, auch wenn Sie eine Fehlermeldung erhalten. Jede Wiederholung kann der Anbieter erneut verrechnen.
>
> Was Sie jetzt tun können:
> 1. Schalten Sie automatische Wiederholungen in Ihren Anwendungen für diese Route ab.
> 2. Wiederholen Sie nur Anfragen, die Sie wirklich brauchen.
> 3. Wenn Sie eine andere Route bereits geprüft und freigegeben haben, können Sie diese in der Verwaltung unter «Anbieter und Modelle» selbst nutzen. Ein Wechsel des Anbieters oder der Region ist Ihr Entscheid; bitte informieren Sie vorher Ihre Datenschutzverantwortliche.
>
> Die nächste Mitteilung erhalten Sie bis <Zeit> Uhr. Fragen beantworten wir unter <Kontaktkanal>; nennen Sie dabei nur die Kennung der Anfrage, die Uhrzeit und den Fehlercode.
>
> Freundliche Grüsse
> Betrieb Gateway AI, LeLu KLG

**K2 Entwarnung**

> Betreff: Behoben – Route <Alias> wieder verfügbar
>
> Guten Tag
>
> Die Route <Alias> zu <Anbieter> ist seit <Zeit> Uhr wieder in Betrieb. Die Störung dauerte von <Beginn> bis <Ende> Uhr. In dieser Zeit sind <Anzahl> Anfragen Ihrer Organisation mit einer Fehlermeldung beantwortet worden.
>
> Anfragen mit Fehlermeldung können beim Anbieter trotzdem verrechnet worden sein. Die Nutzungsübersicht von Gateway AI zeigt nur Kosten, die der Anbieter mit einer Antwort gemeldet hat. Massgeblich ist die Abrechnung des Anbieters.
>
> Wenn Sie während der Störung eine andere Route genutzt haben, entscheiden Sie selbst, ob und wann Sie zurückwechseln. Automatische Wiederholungen können Sie wieder einschalten, wenn Ihre Anwendung sie braucht; für 502 und 504 empfehlen wir weiterhin keine.
>
> Freundliche Grüsse
> Betrieb Gateway AI, LeLu KLG

**K3 Geplante Deaktivierung**

> Betreff: Route <Alias> wird am <Datum> deaktiviert
>
> Guten Tag
>
> Ab <Datum>, <Zeit> Uhr nimmt Gateway AI über die Route <Alias> zu <Anbieter> keine Anfragen mehr an. Grund: <Grund in einem Satz, z. B. «Die dokumentierte Verarbeitungsregion ist nicht mehr bestätigt.»>
>
> Anfragen über diese Route erhalten danach eine Fehlermeldung. Gateway AI leitet sie nicht automatisch an eine andere Route weiter.
>
> Was Sie bis dahin tun können: Prüfen Sie in der Verwaltung unter «Anbieter und Modelle», ob Sie eine andere Route geprüft und freigegeben haben, und stellen Sie Ihre Anwendungen auf deren Namen um. Beziehen Sie bei einem Wechsel des Anbieters oder der Region Ihre Datenschutzverantwortliche ein.
>
> Freundliche Grüsse
> Betrieb Gateway AI, LeLu KLG

**K4 Mitteilung des Tenant owner an Nutzende bei Ausweichroute (Vorlage)**

> Ab <Zeit> Uhr gehen Anfragen über <Alias> an <neuer Anbieter>, verarbeitet in <Region gemäss Vertrag>, statt an <bisheriger Anbieter>. Grund ist eine Störung beim bisherigen Anbieter. Die Datenschutzprüfung von Gateway AI gilt unverändert. Über die Rückkehr informieren wir Sie.

## 6. Nachbereitung

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 6.1 | Betriebsverantwortlicher | Auswertung über Metadaten: Dauer (erster Alarm bis Reaktivierung), Fehlerquote je `route_id` und `reason_code`, Anzahl betroffener Mandanten und Anfragen, Anzahl `outcome_unknown`, Tokens und Kosten der fehlgeschlagenen Anfragen soweit gemeldet, Zahl der Halboffen-Versuche des Circuit Breakers | ≤ 2 Arbeitstage nach Behebung |
| 6.2 | Betriebsverantwortlicher | Zeitziele dieses Runbooks gegen Ereignisprotokoll prüfen (erreicht/nicht erreicht, verstrichene Zeit ausserhalb der Bürozeiten ausweisen) | ≤ 2 Arbeitstage nach Behebung, zusammen mit 6.1 |
| 6.3 | Betriebsverantwortlicher, Owner LeLu KLG | Nachbesprechung ohne Schuldzuweisung bei S2; Fragen: Hat das Gateway sicher reagiert (G1 bis G3)? Gab es Wiederholungen durch Clients mit möglicher Doppelverrechnung (Anzahl Anfragen im Fenster gegenüber dem Vergleichszeitraum, nur als Zahl)? Waren Schwellen und Circuit-Breaker-Startwerte passend? | ≤ 10 Arbeitstage |
| 6.4 | Betriebsverantwortlicher | Folgetickets im Backlog (ROUTE-01, OPS-01); Schwellen in Tabelle 1.1 und 2.6 nachführen | ≤ 5 Arbeitstage nach 6.3 |
| 6.5 | Betriebsverantwortlicher | Ausweichrouten-Nutzung prüfen: Wurde jede nach AR-1 bis AR-7 entschieden und mitgeteilt? Admin-Audit-Einträge vollständig? | ≤ 10 Arbeitstage, zusammen mit 6.3 |
| 6.6 | Betriebsverantwortlicher | Vierteljährlich: Übung mit Fake Provider in Staging (Zeitüberschreitung, 429, ungültige Antwort, Totalausfall) entlang T10; Deaktivieren und Reaktivieren einer Route mit Prüfung des Admin-Audits | vierteljährlich |

Die Auswertung enthält nur Zahlen, IDs und Zeiten. Ablage im privaten Betriebsbereich, nicht im Repository.

## Offene Punkte

| Nr. | Thema | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Zustellung von P4 (Totalausfall, S2) ausserhalb der Bürozeiten | (a) Option A aus RB-00 5.1: Bearbeitung ab nächstem Arbeitstag; (b) Rufbereitschaft auch für S2 | (a): Das Gateway reagiert sicher, Selbsthilfe des Tenant owner genügt; Entscheid Owner LeLu KLG mit RB-00 OP-01 |
| OP-02 | Plattformweite Sperre eines Anbieters ist in der Spezifikation nicht vorgesehen (§05 kennt nur mandantenbezogene `provider_configs`) | (a) Plattformschalter je `adapter_type` mit eigenem Admin-Audit; (b) Egress-Allowlist anpassen; (c) je Mandant einzeln deaktivieren | Änderungsvorschlag (a); (c) bis (a) besteht; (b) nur zusätzlich, wenn keine aktive Route mehr auf den Host zeigt, weil sonst jede Anfrage einen Egress-Alarm (RB-01, S1) auslöst. Entscheid im Architektur-Track |
| OP-03 | Adressen der öffentlichen Statusseiten je Anbieter sind nicht geprüft hinterlegt | im jeweiligen Anbieterdossier `docs/providers/<anbieter>/` mit Quelle und Abrufdatum ergänzen | vor Pilot ergänzen |
| OP-04 | Wertelisten von `model_routes.status` und `provider_configs.status` sowie die `action`-Namen und Gründe im `admin_events` sind nicht festgelegt; `reason_code` für Anbieterfehler weicht zwischen audit-ereignisse.md (`provider_rate_limited` u. a.) und der Fehlerklassen-Tabelle (`upstream_rate_limited` u. a.) ab | eine geschlossene Liste im Datenmodell festlegen, Abbildung zwischen beiden dokumentieren | Abgleich durch Datenbank- und Provider-Track; dieses Runbook nutzt die Audit-Werte |
| OP-05 | Umstellen eines Alias auf eine andere Route und Kennzeichnung «Ausweichroute» fehlen in Control Plane und UX | (a) nur eigener Alias, Client wählt (AR-6); (b) Umstellung des Alias mit Pflichtbestätigung und Mitteilung | (a) für den Pilot, (b) erst nach UX-Konzept |
| OP-06 | Schwellen (10/20/50 %, 15/30 min) und Circuit-Breaker-Startwerte (3 Fehler, 30 s) sind Annahmen; Breaker je Prozess erzeugt bei mehreren Instanzen getrennte Zustände | im Pilot messen; Geltungsbereich Route oder Route und Mandant festlegen (GAP-B18) | Überprüfung nach drei Monaten Pilot |
| OP-07 | Eingriffsrecht des Betriebs in Mandantenkonfiguration und mandantenübergreifende Diagnose: §04 gibt dem Platform operator keinen standardmässigen Zugriff, der UX-Entwurf erlaubt Statuswechsel nur dem Tenant owner, eine Leserolle für aggregierte Cross-Tenant-Abfragen (3.2) ist nicht festgelegt | (a) eigene Berechtigung «nur deaktivieren und eigene Sperre aufheben» mit Admin-Audit und vertraglicher Grundlage, plus protokollierte aggregierte Leserolle; (b) Betrieb deaktiviert nie selbst, nur Plattformschalter (OP-02) und Empfehlung an den Tenant owner | (a) für den Pilot, im Pilotvertrag benennen; Entscheid Owner LeLu KLG mit Datenbank- und Security-Track |
| OP-08 | Der Auditkatalog (audit-ereignisse.md Abschnitt 4) hat für eine Antwort ohne sichtbaren Text nach der Antwortprüfung (`output_empty_after_check`, ADR-017 R-17-11) weder einen eigenen `status` noch einen `reason_code`. Im Zielzustand lässt sich die Ausnahme von P3 mit Abfrage 3.2 deshalb nicht anwenden; im Demo D1 dient der gesetzte `decision` als Ersatz (3.2) | (a) `blocked_output` mit neuem `reason_code`, zum Beispiel `output_empty_after_check`; (b) `provider_error` mit neuem `reason_code` | (a): Die Antwort wird wie bei den übrigen `blocked_output`-Fällen erst nach der Prüfung verworfen, und Abfrage 3.2 zählt `blocked_output` nur im Nenner. Ein neuer Code ist eine Schemaänderung mit Review (audit-ereignisse.md Regel 11); Entscheid durch den Plattform-Ingenieur für Beobachtbarkeit |
