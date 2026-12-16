# Metrik-Katalog mit begrenzter Kardinalität

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §08 «Beobachtbarkeit und Betrieb», §08 «Local AI Deployment», §08 «Initiale technische Ziele», §04 «Audit und Fehler», §05, §06 «Fehlervertrag»; OPS-INF-07; INFRA-10

Rolle: Plattform-Ingenieur für Beobachtbarkeit. Dieses Dokument ist die verbindliche Liste der Metriken (Allowlist). Es ersetzt die Vorschlagstabelle in `docs/infrastructure/infrastrukturplanung.md` Abschnitt 11.2 und übernimmt die Metriknamen aus `docs/requirements/nfr/nfr-latenzbudget.md` Abschnitt 5.3 und `log-regeln-und-schwaerzungsfilter.md` Abschnitt 8. Zwei Labels sind umbenannt, damit kein Labelname zwei Bedeutungen hat (`outcome` → `stage_outcome`, `stage` des Schwärzungsfilters → `filter_stage`; ÄV-MK-6). Nicht Gegenstand: Alarmschwellen, Servicelevel-Ziele, Aufbewahrung, Tracing. Diese liegen in den Nachbardokumenten dieses Teilbereichs.

## 1. Regeln

1. **MK-01 Allowlist.** Es gibt nur Metriken aus Abschnitt 3 und 4. Eine neue Metrik, ein neues Label oder ein neuer Labelwert ist eine Katalogänderung mit Review (Code und Security).
2. **MK-02 Labelwerte nur aus Aufzählungen.** Jeder Labelwert stammt aus einem im Code definierten Enum des Label-Registers (Abschnitt 2). Die Metrik-Schnittstelle nimmt Enum-Objekte an, keine Zeichenketten. Ein Wert ausserhalb des Registers wird durch `other` ersetzt und erhöht `gateway_metric_label_rejected_total` (M47). Der abgelehnte Wert erscheint nirgends.
3. **MK-03 Kein Inhalt, keine Kennung.** Kein Label und kein Messwert trägt Rohtext, Treffertext, Platzhalterwerte, Prompt- oder Antwort-Hash, Header, Querystring, `request_id`, `tenant_id`, `actor_ref` oder Fehlertext (§04 Audit, Abschnitt 5).
4. **MK-04 Keine Exemplars.** Exemplars (Anhängen von Trace- oder Anfrage-Kennungen an Histogrammwerte) sind abgeschaltet. Sie würden `request_id` am Label-Register vorbei in die Zeitreihendatenbank bringen.
5. **MK-05 Vorbelegung mit null.** Beim Start werden alle gültigen Labelkombinationen der Zähler aus Abschnitt 4 mit 0 angelegt. Ein fehlender Wert ist damit von «kein Ereignis» unterscheidbar, und Alarme auf `increase() > 0` greifen ab dem ersten Ereignis.
6. **MK-06 Kardinalitätsbudget.** Obergrenze je Gateway-Instanz: 2'500 Zeitreihen (**Annahme**, Abschnitt 8). Ein Test in CI berechnet die Obergrenze aus dem Register und scheitert bei Überschreitung.
7. **MK-07 Ziel-Labels.** Der Scraper fügt nur `job`, `instance` und `env` (`local`, `ci`, `staging`, `prod`) hinzu. `instance` ist eine Dienstadresse aus der Konfiguration, kein Kunden- oder Mandantenname. Weitere Ziel-Labels sind verboten.
8. **MK-08 Endpunkt.** `/metrics` ist nur im internen Netz der Management-Zone erreichbar (Infrastrukturplanung F11), nicht über den Ingress und nicht in `/health/*` (§06: Health ohne Konfigdetails).
9. **MK-09 Fremde Exporter.** Metriken fremder Komponenten (Container, GPU, Proxy, Datenbank) werden beim Scrape per Relabeling auf die Namen und Labels aus Abschnitt 6 reduziert. Alle übrigen Labels werden verworfen (`labeldrop`), alle übrigen Metriken ebenfalls (`keep`-Liste).
10. **MK-10 Werte statt Labels.** Mengen (Tokens, Kosten, Bytes, Treffer) sind Messwerte, nie Labelwerte.

## 2. Label-Register

| Label | Werte (abschliessend) | Anzahl | Obergrenze | Begründung der Obergrenze |
|---|---|---|---|---|
| `route_template` | registrierte Routen-Vorlagen aus dem Router, z. B. `/v1/chat/completions`, `/api/v1/keys/{id}`; sonst `unmatched` | §06: 3 Data Plane, 9 Control Plane (11 Paare aus Methode und Pfad), 2 Health; dazu Demo-Routen (Anmeldung, Oberfläche) | 32 | Vorlagen statt Pfade; die Grundmenge ist durch §06 festgelegt. Gezählt wird die Kombination mit `method`: höchstens 40 gültige Paare (**Annahme**: 16 Paare aus §06, 8 mit `unmatched`, Rest für Demo- und Health-Varianten). |
| `method` | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`, `other` | 8 | 8 | wie Log-Feld F12 |
| `status_class` | `1xx`, `2xx`, `3xx`, `4xx`, `5xx` | 5 | 5 | Klasse statt Code; Einzelcodes liefert M07 |
| `plane` | `data`, `control`, `health` | 3 | 3 | §02 Trennung Daten- und Admin-Ebene |
| `auth_reason` | `missing`, `malformed`, `unknown_key`, `revoked`, `expired`, `scope_denied` | 6 | 8 | feste Prüfschritte der Authentisierung (§04) |
| `limit_kind` | `body`, `tokens`, `messages`, `rate`, `budget`, `concurrency` | 6 | 6 | wie Log-Feld F23; Limits aus §06 und §04 |
| `decision` | `block`, `redact`, `pseudonymize`, `allow` | 4 | 4 | Aktionen aus §03 |
| `route_kind` | `external`, `local` | 2 | 2 | §03 «Lokale Route ist keine pauschale Ausnahme» |
| `status`, `reason_code` | nur die gültigen Paare aus `audit-ereignisse.md` Abschnitt 4 für `completed` | 30 Paare | 30 | Pflege am Audit-Schema; neue Codes sind dort bereits eine Schemaänderung |
| `category` | `SECRET`, `HIGH_RISK`, `CH_AHV`, `CH_ID`, `IBAN`, `CARD`, `ACCOUNT`, `EMAIL`, `PHONE`, `ADDRESS`, `PERSON`, `CONFIDENTIAL`, `UNKNOWN` | 13 | 16 | Typliste aus `audit-ereignisse.md` Abschnitt 5 (Annahme bis zur verbindlichen Taxonomie); Reserve 3 |
| `path` | `input`, `output` | 2 | 2 | Eingabe- und Antwortprüfung (§03 Output) |
| `stage` | `ingress_auth`, `schema_normalize`, `policy_load`, `audit_start`, `rule_scan`, `classifier_wait`, `classifier_infer`, `merge_decide`, `transform_recheck`, `egress_gate`, `provider`, `output_filter`, `audit_complete` | 13 | 13 | Stufen B1 bis B12 plus Provider aus `nfr-latenzbudget.md` 5.2 |
| `stage_outcome` | `ok`, `timeout`, `error`, `blocked` | 4 | 4 | wie `nfr-latenzbudget.md` 5.3 |
| `detector_outcome` | `ok`, `timeout`, `schema_error`, `truncated`, `unavailable`, `rejected`, `error` | 7 | 7 | wie Log-Feld F21; Fail-closed-Gründe aus §03 |
| `queue_reason` | `queue_full`, `wait_timeout` | 2 | 2 | bounded queue (§08 Local AI Deployment) |
| `result_reason` | `schema_invalid`, `offset_mismatch`, `truncated`, `conflicting`, `unknown_category` | 5 | 6 | Prüfungen des Modellresultats (§03 Detector-Port) |
| `model_release` | Kennung aus dem Register freigegebener Klassifizierer-Modelle, Muster `^m[0-9]{2}$`; sonst `unregistered` | ≤ 4 gleichzeitig | 4 | §03: Modellwechsel nur nach Freigabe; höchstens aktiv, Kandidat, Rückfall plus `unregistered` |
| `adapter_type` | Register der Adapter, im Demo D1: `demo`, `openai`, `anthropic`, `gemini`; dazu `openai_compatible_external`, `openai_compatible_local` | 6 | 12 | Adapter sind Code, nicht Konfiguration (Charter Abschnitt 9: schmale Adapter je Anbieter). Werte sind **Annahme**, bis das Adapter-Register festgelegt ist. |
| `provider_outcome` | `ok` und die 12 Klassen aus `port-provider-adapter-und-fehlerklassen.md` 5.2 (`ProviderConfigError` … `ProviderInvalidResponse`) | 13 | 13 | Klassen statt `reason_code` (24 Werte) und statt Upstream-Text |
| `direction` | `in`, `out` | 2 | 2 | Tokens Eingabe/Ausgabe |
| `budget_level` | `warn`, `exhausted` | 2 | 2 | Stufen aus Infrastrukturplanung 11.4 |
| `pool` | `app`, `audit`, `auth` | 3 | 4 | getrennte DB-Rollen (§05 Audit-Schreibrolle) |
| `pool_state` | `in_use`, `idle` | 2 | 2 | |
| `event_type` | `started`, `egress_authorized`, `completed`, `reconciled` | 4 | 4 | Audit-Ereignistypen (§05 `request_events.event_type`) |
| `write_result` | `ok`, `failed` | 2 | 2 | |
| `error_kind` | `timeout`, `unavailable`, `constraint_violation`, `serialization`, `other` | 5 | 5 | Fehlerklassen der DB-Schicht, kein Fehlertext |
| `reconciled_status` | `abandoned`, `outcome_unknown` | 2 | 2 | `audit-ereignisse.md` Regel 10 |
| `withheld_reason` | `audit_complete_failed`, `output_blocked`, `output_filter_failed`, `client_gone` | 4 | 4 | §02 Schritt 8, §03 Fail closed |
| `service` | `gateway`, `control-plane`, `inference`, `ingress`, `db`, `counter`, `runtime`, `log-filter` | 8 | 8 | wie Log-Feld F03 |
| `level` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | 5 | 5 | wie Log-Feld F02 |
| `drop_reason` | 10 Werte aus Log-Feld F31 | 10 | 10 | |
| `redaction_rule` | `R01` bis `R10` | 10 | 10 | wie Log-Feld F32 |
| `filter_stage` | `inproc`, `forwarder` | 2 | 2 | Instanz A und B des Schwärzungsfilters |
| `label_name` | Namen der Labels dieser Tabelle | 44 | 48 | Register ist diese Tabelle |
| `counter_op` | `rate_check`, `budget_check` | 2 | 2 | Zählerdienst (Charter H6) |
| `snapshot_reason` | `missing`, `digest_mismatch`, `db_error`, `timeout` | 4 | 4 | §02 Schritt 3: bei Fehler blockieren |
| `component` | `gateway`, `classifier`, `db`, `counter`, `egress_proxy`, `ingress`, `log_forwarder`, `monitoring` | 8 | 8 | Container der Referenztopologie (Infrastrukturplanung) |
| `gpu` | `0` bis `3` | ≤ 4 | 4 | Index statt Seriennummer oder UUID |
| `mount` | `data`, `logs`, `models`, `root` | 4 | 4 | feste Datenträger je Host |
| `backup_job` | `backup_dump`, `wal_archive`, `restore_test` | 3 | 4 | Infrastrukturplanung Abschnitt 10. Nicht `job`: der Name ist das Ziel-Label des Scrapers (MK-07) und würde beim Scrape zu `exported_job` umbenannt (Prometheus-Konfiguration, `honor_labels`, https://prometheus.io/docs/prometheus/latest/configuration/configuration/, abgerufen 14.12.2026) |
| `cert` | `ingress`, `internal` | 2 | 4 | feste Zertifikatsrollen |
| `source_zone` | `z1` bis `z7` | 7 | 8 | Netzwerkzonen Z1 bis Z7 (Infrastrukturplanung 3.1) |
| `version` | SemVer des Builds, Muster wie Log-Feld F07 | ≤ 2 gleichzeitig | 2 | nur während eines Rollouts zwei Werte; alte Reihen veralten |

## 3. Katalog: Anfragen, Entscheide, Provider, Datenbank, Budget

Spalte «Max.» nennt die Obergrenze der Zeitreihen je Instanz, gerechnet mit der Spalte «Obergrenze» des Label-Registers (nicht mit der aktuellen Anzahl). Histogramme zählen Buckets plus `_sum` und `_count` (15 + 2 = 17 bei Latenzgrenzen L, 11 + 2 = 13 bei Providergrenzen P, 9 + 2 = 11 bei Poolgrenzen W; Abschnitt 7).

| ID | Name | Typ | Einheit | Labels | Max. | Zweck | Bezug |
|---|---|---|---|---|---|---|---|
| M01 | `gateway_http_requests_total` | Zähler | Anfragen | `route_template`, `method`, `status_class` | 200 | RPS als `rate()`; Fehlerquote | §08 RPS |
| M02 | `gateway_request_duration_seconds` | Histogramm L | s | `plane` | 51 | Gesamtzeit je Ebene, ohne Stufen (ÄV-MK-1) | §08 p95 |
| M03 | `gateway_http_inflight_requests` | Gauge | Anfragen | `plane` | 3 | gleichzeitig offene Anfragen | §08 Kapazität |
| M04 | `gateway_auth_failures_total` | Zähler | Anfragen | `auth_reason` | 8 | abgewiesene Authentisierung und Berechtigung; `missing` bis `expired` haben keinen verifizierten Mandanten und kein Audit-Ereignis (`audit-ereignisse.md` Regel 3), `scope_denied` erscheint zusätzlich in M07 (`rejected`, `scope_denied`) | §04 Auth |
| M05 | `gateway_limit_rejections_total` | Zähler | Anfragen | `limit_kind` | 6 | Ablehnungen durch Limits und Quoten | §04 DoS/Kosten, §08 Budget |
| M06 | `gateway_privacy_decisions_total` | Zähler | Anfragen | `decision`, `route_kind` | 8 | Blockrate Eingabe = `block` / Summe | §08 Blockrate |
| M07 | `gateway_requests_completed_total` | Zähler | Anfragen | `status`, `reason_code` | 30 | jeder Abschluss mit Grund; macht Fail-closed-Fälle sichtbar | §04, §03 Fail closed |
| M08 | `gateway_privacy_category_hits_total` | Zähler | Treffer | `category`, `path` | 32 | Summe der Kategorienzählung, keine Inhalte | §07 Dashboard, §04 Kategorienzählung |
| M09 | `gateway_egress_recheck_hits_total` | Zähler | Treffer | `category` | 16 | Resttreffer nach Transformation; Erwartung 0 | §03 Verarbeitungsstrategie 5 |
| M10 | `gateway_privacy_overhead_seconds` | Histogramm L | s | `path` | 34 | Nähe zum Ziel p95 ≤ 5 s | §08 Initiale Ziele |
| M11 | `gateway_stage_duration_seconds` | Histogramm L | s | `stage`, `stage_outcome` | 884 | Stufenzeiten B1 bis B12 und Provider | §08 p95, NFR-LAT-01 bis -07 |
| M12 | `gateway_stage_timeouts_total` | Zähler | Ereignisse | `stage` | 13 | Timeouts je Stufe | §08 Hard limits |
| M13 | `gateway_detector_requests_total` | Zähler | Aufrufe | `detector_outcome`, `path` | 14 | Detector-Timeouts und Fehlerquote | §08 Detector-Timeouts |
| M14 | `gateway_detector_duration_seconds` | Histogramm L | s | `path` | 34 | reine Inferenzzeit (B7) | §03 Modellvergleich p50/p95 |
| M15 | `gateway_detector_queue_depth` | Gauge | Aufträge | – | 1 | Länge der Warteschlange | §08 bounded queue |
| M16 | `gateway_detector_inflight` | Gauge | Aufträge | – | 1 | laufende Klassifikationen | §08 Parallelität deckeln |
| M17 | `gateway_detector_concurrency_limit` | Gauge | Aufträge | – | 1 | konfigurierte Obergrenze | §08 |
| M18 | `gateway_detector_queue_rejections_total` | Zähler | Aufträge | `queue_reason` | 2 | volle Warteschlange, Wartezeit überschritten | §08 |
| M19 | `gateway_detector_result_rejected_total` | Zähler | Resultate | `result_reason` | 6 | verworfene Modellresultate | §03 Detector-Port |
| M20 | `gateway_offset_mapping_failures_total` | Zähler | Ereignisse | `path` | 2 | Mappingfehler der Normalisierung | §03 Detektion |
| M21 | `gateway_detector_model_info` | Gauge (1) | – | `model_release` | 4 | welches freigegebene Modell aktiv ist | §03 Version pinnen |
| M22 | `gateway_detector_ready` | Gauge (0/1) | – | – | 1 | Bereitschaft der Privacy Engine | §08 Alarm Ausfall Privacy Engine |
| M23 | `gateway_provider_requests_total` | Zähler | Aufrufe | `adapter_type`, `provider_outcome` | 156 | Providerstatus, Fehlerklassen | §08 Providerstatus |
| M24 | `gateway_provider_duration_seconds` | Histogramm P | s | `adapter_type` | 156 | externe Modellzeit (nicht im 5-s-Ziel) | §08 «exkl. externer Modellzeit» |
| M25 | `gateway_provider_circuits_open` | Gauge | Routen | `adapter_type` | 12 | Anzahl offener Schutzschalter, ohne Routenkennung | §04 circuit breaker |
| M26 | `gateway_provider_routes_active` | Gauge | Routen | `adapter_type` | 12 | freigegebene, aktive Routen | §08 Providerstatus |
| M27 | `gateway_provider_tokens_total` | Zähler | Tokens | `adapter_type`, `direction` | 24 | Verbrauch, nur wenn der Provider Tokens liefert | §04 Tokens/Kosten, §08 Kosten |
| M28 | `gateway_provider_estimated_cost_micros_total` | Zähler | Millionstel CHF (**Annahme**) | `adapter_type` | 12 | Schätzwert, kein Rechnungsbetrag | §08 ungewöhnliche Kosten |
| M29 | `gateway_budget_threshold_crossings_total` | Zähler | Ereignisse | `budget_level` | 2 | Budgetstufe erreicht, Mandant nur in DB (`admin_events`) | §08 Budget |
| M30 | `gateway_budget_tenants_at_level` | Gauge | Mandanten | `budget_level` | 2 | Anzahl Mandanten über Stufe, periodisch aus DB berechnet | §08 Budget |
| M31 | `gateway_db_pool_connections` | Gauge | Verbindungen | `pool`, `pool_state` | 8 | Poolauslastung | §08 DB-Pool |
| M32 | `gateway_db_pool_max` | Gauge | Verbindungen | `pool` | 4 | konfigurierte Grösse | §08 DB-Pool |
| M33 | `gateway_db_pool_wait_seconds` | Histogramm W | s | `pool` | 44 | Wartezeit auf Verbindung | §08 DB-Pool |
| M34 | `gateway_db_pool_timeouts_total` | Zähler | Ereignisse | `pool` | 4 | Pool erschöpft | §08 DB-Pool |
| M35 | `gateway_db_tenant_context_missing_total` | Zähler | Abfragen | – | 1 | Abfrage ohne gesetzten Mandantenkontext abgewiesen | §05 Tenant Enforcement |
| M36 | `gateway_audit_writes_total` | Zähler | Schreibvorgänge | `event_type`, `write_result` | 8 | Nenner für die Auditfehlerquote | §08 Auditfehler |
| M50 | `gateway_build_info` | Gauge (1) | – | `version` | 2 | Rollout sichtbar | §08 Upgrade |

## 4. Katalog: Zähler für stille Fehler

Erwartungswert in `prod` ist 0, ausser wo vermerkt. Jeder dieser Zähler ist vorbelegt (MK-05).

| ID | Name | Typ | Einheit | Labels | Max. | Macht sichtbar | Bezug |
|---|---|---|---|---|---|---|---|
| M37 | `gateway_audit_write_failures_total` | Zähler | Schreibvorgänge | `event_type`, `error_kind` | 20 | Audit-Schreibfehler je Phase; Alarm ohne DB-Abhängigkeit (`audit-ereignisse.md` Regel 23) | §08 Auditfehler, §04, T14 |
| M38 | `gateway_audit_reconciled_total` | Zähler | Ereignisse | `reconciled_status` | 2 | Anfragen ohne Abschluss; `outcome_unknown` heisst möglicher Versand ohne Nachweis | §04 Rekonstruktion |
| M39 | `gateway_responses_withheld_total` | Zähler | Antworten | `withheld_reason` | 4 | zurückgehaltene Antworten nach Versand | §02 Schritt 8, §03 Fail closed |
| M40 | `gateway_audit_last_success_timestamp_seconds` | Gauge | Unix-Zeit s | `event_type` | 4 | Audit schreibt nicht mehr, obwohl Verkehr läuft | §08 Alarm Audit |
| M41 | `gateway_usage_write_failures_total` | Zähler | Schreibvorgänge | – | 1 | Verlust in `usage_daily` (Abrechnung) | §05 usage_daily |
| M42 | `gateway_log_events_total` | Zähler | Zeilen | `service`, `level` | 40 | Nenner für Logverluste; Erwartung > 0 | Log-Regeln 8 |
| M43 | `gateway_log_fields_dropped_total` | Zähler | Felder | `service`, `drop_reason` | 80 | verworfene Log-Felder (E-2 bis E-4) | Log-Regeln 8 |
| M44 | `gateway_log_lines_dropped_total` | Zähler | Zeilen | `service`, `drop_reason` | 80 | verworfene Log-Zeilen; `unparsed_foreign` bei Fremdquellen > 0 möglich | Log-Regeln 8 |
| M45 | `gateway_log_redaction_hits_total` | Zähler | Treffer | `service`, `redaction_rule`, `filter_stage` | 160 | Linie 1 hat etwas durchgelassen, Schwärzungsfilter griff | Log-Regeln 8 |
| M46 | `gateway_log_filter_errors_total` | Zähler | Ereignisse | `service`, `filter_stage` | 16 | Schwärzungsfilter selbst fehlerhaft (SF-07) | Log-Regeln 8 |
| M47 | `gateway_metric_label_rejected_total` | Zähler | Ereignisse | `label_name` | 48 | Labelwert ausserhalb des Registers (MK-02) | dieses Dokument |
| M48 | `gateway_counter_backend_errors_total` | Zähler | Ereignisse | `counter_op` | 2 | Zählerdienst nicht erreichbar, Anfrage mit 503 gesperrt | Charter H6, §04 |
| M49 | `gateway_policy_snapshot_failures_total` | Zähler | Ereignisse | `snapshot_reason` | 4 | Policy fehlt oder Digest passt nicht | §02 Schritt 3, §03 Fail closed |

Zusätzlich gelten M09, M19, M20, M35 aus Abschnitt 3 als Zähler stiller Fehler (Erwartung 0 bzw. selten).

## 5. Verbotene Labels

| Verbotenes Label oder Feld | Begründung | Ersatz |
|---|---|---|
| Nutzer-, Akteur- oder Servicekonto-Kennung, auch pseudonym (`actor_ref`) | Personenbezug; individuelle Profile sind ausgeschlossen (§07 Dashboard); Kardinalität wächst mit Nutzerzahl | nur im Audit (§04) |
| `tenant_id`, Mandantenname, Slug | siehe Abschnitt 6 | DB über Control Plane |
| Modell-Rohname vom Client (`model` aus der Anfrage) | freie Zeichenkette des Clients, beliebige Kardinalität, kann Inhalt tragen | `adapter_type`, `route_kind` |
| Modell-Alias, Routenname, Routen-ID (`route_id`) | vom Mandanten frei benannt bzw. wächst mit Mandanten; Alias kann Projektnamen enthalten | `adapter_type` (ÄV-MK-2) |
| Roher URL-Pfad, Pfad mit IDs (`/api/v1/keys/3f…`) | Ressourcen-IDs erzeugen eine Reihe je Ressource und verraten Objektbestand | `route_template` |
| Querystring, Header, User-Agent, Cookie | §04 verbietet Header und Querystrings; können Tokens tragen | keiner |
| Client-IP, Hostname des Clients | Personenbezug, unbegrenzt | keiner (GAP-INF-17) |
| API-Key-Präfix | wächst mit Schlüsseln, erlaubt Zuordnung zu Servicekonten | keiner |
| Fehlertexte, Exception-Meldungen, Provider-Fehlertexte, Upstream-Body | können Payload-Teile enthalten (§06: keine Provider-Fehlertexte) | `provider_outcome`, `error_kind`, `reason_code` |
| `request_id`, Trace- oder Span-Kennung | eine Reihe je Anfrage; Verknüpfung zum Audit am Zugriffsschutz vorbei | Logs (F09), Audit |
| Policy-Name, Policy-Version, Teamname | frei benannt bzw. stetig wachsend | `policy_version` nur in Audit und Log |
| Sprache, Textlänge, Tokenanzahl als Label | Kardinalität; Länge als Label kann Inhalte nahelegen | Messwerte (MK-10) |
| Rohtext, Treffertext, Platzhalterwert, Prompt- oder Antwort-Hash | Leitplanke §04, Charter Abschnitt 3 Nr. 3 | keiner |
| Jede freie Zeichenkette | nicht prüfbar begrenzt | Enum aus Abschnitt 2 |

## 6. Entscheidung: `tenant_id` als Label

| Option | Beschreibung | Kardinalität | Datenschutz und Zugriff | Bewertung |
|---|---|---|---|---|
| A | `tenant_id` auf allen Metriken | Katalog × Mandanten; bei 100 Mandanten rund 226'000 Reihen | Monitoring wird zweiter Auditspeicher mit schwächeren Rollen; Löschaufträge (§05 deletion_jobs) erreichen die Zeitreihendatenbank nicht | abgelehnt |
| B | `tenant_id` nur auf M01, M06, M27 | 232 × Mandanten | wie A, kleiner im Umfang; Nutzungsprofile je Mandant ausserhalb RLS | abgelehnt |
| C | kein Mandanten-Label; mandantenbezogene Werte nur aus `usage_daily` und `request_events` über die Control Plane; mandantenfreie Aggregate aus der DB (M30) | unabhängig von Mandanten | RLS und Rollen aus §05 gelten; Aufbewahrung und Löschung an einem Ort | **empfohlen** |
| D | gehashte oder pseudonyme Mandantenkennung | wie A | Hash ist ein Pseudonym, bleibt verknüpfbar, nicht löschbar | abgelehnt |
| E | Top-N-Mandanten benannt, Rest `other` | begrenzt | App kennt und exportiert Mandantenbezug trotzdem; Zuordnung wechselt, Reihen springen | abgelehnt |

Single-Tenant-Betrieb (Variante B, on-prem):

| Option | Bewertung |
|---|---|
| B1: `tenant_id` als Label, weil nur ein Wert | abgelehnt: kein Erkenntnisgewinn, zweiter Codepfad, Gefahr der Übernahme in Variante A |
| B2: konstantes Ziel-Label `deployment` mit Kundennamen | abgelehnt: Kundenname im Monitoring; MK-07 |
| B3: kein Mandanten-Label; die Instanz ist der Mandant | **empfohlen**: gleiche Topologie und gleicher Code wie Variante A |

Empfehlung: Option C und B3. Folge: Alarme sind plattformweit. Ein Alarm mit Mandantenbezug (Budget) entsteht aus einer Abfrage der Control Plane gegen die DB; der Alarmtext nennt nur Alarmname, Umgebung und Zähler (Infrastrukturplanung 11.4). **Annahme**, Bestätigung durch den Privacy-Track offen (OP-1).

## 7. Histogramm-Grenzen

**Annahme** bis zur Messung im Modellbenchmark (T20). Grenzen in Sekunden, `+Inf` kommt hinzu.

| Satz | Grenzen | Verwendet von | Begründung |
|---|---|---|---|
| L | 0.005, 0.01, 0.02, 0.03, 0.07, 0.25, 0.5, 1, 2.5, 3.6, 5, 8, 10, 20 | M02, M10, M11, M14 | übernommen aus `nfr-latenzbudget.md` 5.3 Nr. 3; jedes Stufenbudget (B1 bis B12) und das Ziel 5 s liegen auf einer Grenze; 20 s ist der harte Timeout L7/L8 |
| P | 0.25, 0.5, 1, 2, 5, 10, 20, 30, 60, 120 | M24 | Providerzeit ist extern und streut stark; Obergrenze an möglichen Provider-Timeouts orientiert (Werte offen, OP-3) |
| W | 0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 1 | M33 | 1 s ist der Timeout je DB-Operation (`nfr-latenzbudget.md` 5.2, B1) |

Regeln:

1. Weil 5 s eine Grenze von L ist, wird der Anteil der Anfragen innerhalb des Ziels ohne Interpolation gelesen: `bucket{le="5.0"} / count` für M10 mit `path="input"`. Abfragen schreiben Grenzen immer in Gleitkommaform (`5.0`, nicht `5`): Prometheus 3 normalisiert `le` beim Einlesen so (https://prometheus.io/docs/prometheus/latest/migration/, abgerufen 14.12.2026). Betriebsziel: Anteil ≥ 0.95. `histogram_quantile()` dient nur der Anzeige.
2. Für die Abnahme zählen die Einzelzeiten aus dem Messprotokoll, nicht Histogrammwerte (`nfr-latenzbudget.md` 5.3 Nr. 4).
3. Eine Änderung der Grenzen ist eine Katalogänderung (MK-01). Grenzen werden nicht pro Instanz konfiguriert, damit Instanzen aggregierbar bleiben.

## 8. Kardinalitätsbudget

Summe der Spalte «Max.» aus Abschnitt 3 und 4 je Gateway-Instanz: **2'259 Reihen**. Nachgerechnet im Review mit `python3 -I` über die Spalte «Max.» der Tabellen in Abschnitt 3 und 4 (Ergebnis 2259). Grösster Posten ist M11 mit 884 Reihen (39 %). Die Systemmetriken aus Abschnitt 9 stammen aus fremden Exportern und zählen nicht zu diesem Budget. Budget nach MK-06: 2'500 (**Annahme**: rund 10 % Reserve für neue Labelwerte). Die tatsächliche Zahl liegt tiefer, weil nicht jede Kombination auftritt (z. B. `stage_outcome=blocked` nur bei wenigen Stufen); vorbelegt (MK-05) werden nur gültige Kombinationen.

## 9. Systemmetriken (Local AI Deployment)

§08: «Systemmetriken ausschliesslich technisch, keine Inhalte». Quelle sind Container- und GPU-Exporter; deren Originalnamen sind je Produkt verschieden und **UNVERIFIZIERT (Modellwissen)**. Verbindlich sind die Zielnamen nach Relabeling (MK-09).

| ID | Zielname | Typ | Einheit | Labels | Max. | Zweck |
|---|---|---|---|---|---|---|
| S01 | `system_container_cpu_seconds_total` | Zähler | s | `component` | 8 | CPU je Dienst |
| S02 | `system_container_memory_bytes` | Gauge | Byte | `component` | 8 | Arbeitsspeicher |
| S03 | `system_container_memory_limit_bytes` | Gauge | Byte | `component` | 8 | gesetzte Grenze (§08 Limits) |
| S04 | `system_container_oom_kills_total` | Zähler | Ereignisse | `component` | 8 | OOM, beim Klassifizierer fail closed (§03) |
| S05 | `system_container_restarts_total` | Zähler | Ereignisse | `component` | 8 | Neustarts |
| S06 | `system_gpu_utilization_ratio` | Gauge | 0 bis 1 | `gpu` | 4 | Auslastung |
| S07 | `system_gpu_memory_used_bytes`, `system_gpu_memory_total_bytes` | Gauge | Byte | `gpu` | 8 | Peak-VRAM (§03 Modellvergleich) |
| S08 | `system_gpu_temperature_celsius` | Gauge | °C | `gpu` | 4 | Drosselung |
| S09 | `system_disk_used_ratio` | Gauge | 0 bis 1 | `mount` | 4 | Platte > 80 % (Infrastrukturplanung 11.4) |
| S10 | `ops_backup_last_success_timestamp_seconds` | Gauge | Unix-Zeit s | `backup_job` | 4 | Backup-Alter |
| S11 | `ops_certificate_expiry_timestamp_seconds` | Gauge | Unix-Zeit s | `cert` (`ingress`, `internal`) | 4 | Zertifikatsablauf |
| S12 | `ops_clock_offset_seconds`, `ops_swap_active`, `ops_core_dumps_found_total` | Gauge, Gauge, Zähler | s, 0/1, Ereignisse | – | 3 | Härtung (Infrastrukturplanung 12) |
| S13 | `egress_proxy_denied_total` | Zähler | Verbindungen | `component` | 8 | unerwarteter Egress (ÄV-MK-6) |
| S14 | `system_firewall_drops_total` | Zähler | Pakete | `source_zone` | 8 | Firewall-Drop aus Z2 bis Z5 (Infrastrukturplanung 11.4) |

Regeln: Prozesslisten, Kommandozeilen, Umgebungsvariablen, Containernamen mit Image-Tags, GPU-Seriennummern und -UUIDs werden verworfen. Eigene Metrik-Endpunkte der Inferenz-Laufzeit werden erst nach Kanarien-Prüfung (T19, AK-18) zugelassen; bis dahin wird der Klassifizierer nur von aussen (S01 bis S08) und gateway-seitig (M13 bis M22) beobachtet.

## 10. Zuordnung der Kenngrössen aus §08

| Kenngrösse §08 | Metriken |
|---|---|
| RPS | M01, M03 |
| Blockrate | M06 (Eingabe), M07 (`blocked_input`, `blocked_output`) |
| Detector-Timeouts | M13 (`timeout`), M12 (`classifier_wait`, `classifier_infer`), M18 |
| Providerstatus | M23, M25, M26, M24 |
| p95 | M10 (Ziel ≤ 5 s), M11, M02, M14 |
| DB-Pool | M31, M32, M33, M34 |
| Budget | M29, M30, M05 (`budget`), M27, M28 |
| Auditfehler | M37, M36, M38, M40 |
| Systemmetriken Local AI | S01 bis S09, M15 bis M17, M21, M22 |
| Alarm Ausfall Privacy Engine | M22, M13, M49 |
| Alarm Audit | M37, M40 |
| Alarm unerwarteter Egress | S13, S14, M23 (`ProviderEgressDenied`) |
| Alarm ungewöhnliche Kosten | M27, M28, M29 |
| Verfügbarkeit 99.5 % (§08 Initiale Ziele) | M01 (Anteil `5xx`); massgebend ist die synthetische Prüfung von aussen (Infrastrukturplanung 11.4), kein Teil dieses Katalogs |
| Durchsatz und p95 bei 10 parallelen Anfragen (§08 Initiale Ziele) | M01, M10, M15, M16; Abnahme über Messprotokoll (Abschnitt 7 Regel 2) |
| RPO ≤ 24 h (§08 Initiale Ziele) | S10 |
| Kosten NLP-RAM, DB, Backup, Egress (§08 Initiale Ziele) | S02, S03, S07, S09, M31, S10 |

## 11. Synthetisches Beispiel der Ausgabe

```text
gateway_privacy_decisions_total{decision="pseudonymize",route_kind="external"} 42
gateway_requests_completed_total{status="privacy_unavailable",reason_code="detector_timeout"} 3
gateway_privacy_overhead_seconds_bucket{path="input",le="5.0"} 197
gateway_privacy_overhead_seconds_count{path="input"} 200
gateway_audit_write_failures_total{event_type="completed",error_kind="timeout"} 0
gateway_metric_label_rejected_total{label_name="adapter_type"} 0
```

## 12. Demo D1

**Annahme:** Das Demo (Charter Abschnitt 13, ein Prozess, SQLite) implementiert M01, M06, M07, M08, M10, M11, M13, M22, M23, M27, M37, M39, M42 bis M47 mit denselben Namen und Labels. `pool` entfällt mangels Pool. `/metrics` lauscht nur auf `127.0.0.1`; die Übersicht der Oberfläche liest Werte serverseitig. Ohne Ollama ist `gateway_detector_ready` 0 und `detector_outcome` bleibt unbenutzt.

## 13. Änderungsvorschläge

| ID | Gegenstand | Vorschlag | Begründung |
|---|---|---|---|
| ÄV-MK-1 | Infrastrukturplanung 11.2, `gateway_request_duration_seconds{route_template, phase}` | nur `plane`; Stufen in M11 | übernimmt `nfr-latenzbudget.md` 5.3 Nr. 2; senkt Reihen von über 3'000 auf 51 |
| ÄV-MK-2 | `port-provider-adapter-und-fehlerklassen.md` R-2: `route` als Metrik «ja» | auf «nein» setzen | Widerspruch zur Verbotsliste in Infrastrukturplanung 11.2 (frei benannte Aliase); Ersatz `adapter_type` |
| ÄV-MK-3 | Infrastrukturplanung 11.2, `gateway_audit_write_failures_total{stage}` | Labels `event_type`, `error_kind` | vier Audit-Phasen statt zwei; Fehlerklasse für Diagnose |
| ÄV-MK-4 | `gateway_ratelimit_rejections_total`, `gateway_budget_alerts_total` | ersetzt durch M05, M29 | ein Zähler je Sachverhalt |
| ÄV-MK-5 | Master §08 | Klarstellung «keine Mandanten- und Nutzerkennungen in Metriken» | präzisiert «Labels begrenzen; keine Inhalte oder Namen» |
| ÄV-MK-6 | Umbenennungen gegenüber Nachbardokumenten | `nfr-latenzbudget.md` 5.3: `outcome` → `stage_outcome`; Log-Regeln 8: `stage` → `filter_stage`; Infrastrukturplanung 11.2: `gateway_privacy_category_total{category, action}` → M08, `gateway_provider_circuit_open` → M25, `gateway_db_pool_in_use` → M31, `egress_proxy_denied_total{source_zone}` → S13 mit `component` (Zone bleibt in S14) | ein Labelname, eine Bedeutung (`stage` ist schon die Pipeline-Stufe); `action` doppelt `decision`; Nachbardokumente bei der nächsten Revision angleichen |
| ÄV-MK-7 | Log-Regeln 11 Nr. 1: Zähler «im Health-Endpunkt als Zahlen lesbar» | Zähler im Demo über `/metrics` auf `127.0.0.1` und die Übersicht der Control Plane, nicht über `/health/*` | Widerspruch zu MK-08 und §06 («Health … keine Konfigdetails»); Health bleibt reine Bereitschaftsanzeige |

## 14. Prüfungen

| Nr. | Prüfung | Erwartung | Test |
|---|---|---|---|
| P1 | CI berechnet Reihen-Obergrenze aus dem Register | ≤ 2'500 | Unit |
| P2 | Kanarien-Lauf (alle Pfade), danach Scan von `/metrics` | null Funde | T08 |
| P3 | Labelwert ausserhalb des Registers per Testhaken | `other`, M47 +1, Wert nicht in Ausgabe | Unit |
| P4 | Audit-Datenbank angehalten | M37 steigt, Antwort zurückgehalten, M39 +1 | T14 |
| P5 | Ausgabe enthält kein Label aus Abschnitt 5 und kein Exemplar | Statische Prüfung der Ausgabe | Unit |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | `tenant_id` nicht in Metriken: Bestätigung Privacy-Track | (a) Option C; (b) Option B | (a) |
| OP-2 | Abrechnungswährung von M28 | (a) CHF fest; (b) Währung als Label `currency` (2 Werte) | (a) für Pilot |
| OP-3 | Provider-Timeouts noch offen; Grenzsatz P prüfen | nach Adapter-Spezifikation anpassen | anpassen |
| OP-4 | Adapter-Register und Werte `adapter_type` | Register im Code festlegen | mit Provider-Track |
| OP-5 | Exporter-Produkte und Originalnamen (S01 bis S14) | Auswahl mit INFRA-10 | Kanarien-Prüfung vor Einsatz |
| OP-6 | Zähler im Demo: Health-Endpunkt (Log-Regeln 11) oder `/metrics` lokal (Abschnitt 12) | (a) ÄV-MK-7 annehmen; (b) Health erweitern | (a) |

## Auswirkungen auf das Backlog

- INFRA-10: Katalog, Relabeling-Regeln, Budgettest P1 umsetzen.
- AUD-01: M36 bis M41 mit Vorbelegung.
- SECX-03: M42 bis M47 im Schwärzungsfilter.
- Demo D1: Teilmenge Abschnitt 12.
