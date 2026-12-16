# Audit-Ereignisse der Datenebene: Feinschema

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 «Audit und Fehler», §05 `request_events`, §02 Lifecycle 5 bis 8, §03 «Fail closed», §10 T03/T08/T14, INV-33, INV-34, ADR-Kandidat ADR-013

Rolle: Plattform-Ingenieur für Beobachtbarkeit. Maschinenlesbares Schema: [`audit-event.schema.json`](audit-event.schema.json).

## 1. Zweck und Abgrenzung

Dieses Dokument legt Feldtypen, Wertebereiche, Ereignistypen und die Zustandsfolge der Audit-Ereignisse einer Anfrage fest. Es verfeinert die Tabelle `app.request_events` aus `docs/architecture/datenmodell-und-mandantentrennung.md` (Abschnitte 5.3, 6.1 und 8.1) und die Invarianten INV-33/INV-34 aus `docs/security/sicherheitsinvarianten.md`. DDL, Rollen, RLS, Partitionierung, Aufbewahrung und das Verfahren für `actor_ref` stehen dort und werden hier nicht wiederholt.

Nicht Gegenstand: `admin_events`, Protokollierung der Audit-Lesezugriffe (§04), Metriken, Logs, Fehlertexte, `usage_daily`. Diese liegen in anderen Arbeitspaketen dieses Teilbereichs. Ausnahme: Abschnitt 10 führt die Sitzungs- und Anmeldeereignisse des Demo-Schnitts D1 (ZU-08, AUD-01), Abschnitt 7 ihre Fehlerbehandlung (A8 bis A10).

## 2. Ereignistypen

| `event_type` | Bedeutung | Schreibzeitpunkt | Pflicht | Schreiber |
|---|---|---|---|---|
| `started` | Anfrage angenommen, Akteur und Mandant serverseitig bestimmt | nach Authentisierung, vor Detektion | nur bei ADR-013 Variante a | Datenebene über Audit-Pool |
| `egress_authorized` | Start-Ereignis im Sinn von §04: Freigabe des Versands | nach Transformation und Egress-Recheck, committet vor dem Öffnen der Provider-Verbindung | immer, wenn ein Modellziel angesprochen wird (auch lokale Route, §03) | Datenebene über Audit-Pool |
| `completed` | Abschluss-Ereignis im Sinn von §04 | vor Freigabe der Antwort oder der Fehlerantwort | für jede Anfrage mit Mandantenkontext | Datenebene über Audit-Pool |
| `reconciled` | Abgleichszeile für verwaiste Anfragen ohne `completed` | periodisch durch den Abgleichsjob | bei jedem Waisen | Maintenance-Rolle |

Regeln:

1. Je `request_id` höchstens ein Ereignis pro Typ. Die Reihenfolge ist `started` → `egress_authorized` → `completed`; `reconciled` nur, wenn `completed` fehlt.
2. Ereignisse sind unveränderlich. Ein Zustand wird nie überschrieben, sondern durch ein weiteres Ereignis ergänzt.
3. Anfragen ohne verifizierten Mandanten (401, ungültiger Schlüssel) erzeugen kein `request_events`-Ereignis, weil `tenant_id` nicht vertrauenswürdig bestimmbar ist. Sie erscheinen nur in Metriken.
4. Annahme: Die Aussage «jede Anfrage erzeugt ein Start-Ereignis» wird mit ADR-013 Variante a (drei Ereignisse) wörtlich erfüllt. Bei Variante b (zwei Ereignisse) haben vor dem Versand abgelehnte oder gesperrte Anfragen nur ein `completed`. Das Schema trägt beide Varianten. Empfehlung dieses Pakets: Variante a, siehe Offene Punkte OP-1.

## 3. Feldtabelle

Legende: P = Pflicht, O = optional, – = nicht zulässig (Schema lehnt das Feld ab). Spalten S = `started`, E = `egress_authorized`, C = `completed`, R = `reconciled`. Optionale Felder ohne Wert werden weggelassen; `null` ist nicht zulässig.

| Feld | Typ und Wertebereich | S | E | C | R | Herkunft |
|---|---|---|---|---|---|---|
| `schema_version` | Ganzzahl, fest `1` | P | P | P | P | neu (Annahme): Version des Export- und Schreibvertrags, keine DB-Spalte |
| `id` | UUID, Kleinbuchstaben | P | P | P | P | §05 `id`; DB-Default |
| `created_at` | Zeitstempel UTC, RFC 3339 mit `Z`, höchstens Mikrosekunden | P | P | P | P | §04 «Zeit», §05 `created_at`; DB-Default, vom Schreiber nicht setzbar |
| `tenant_id` | UUID | P | P | P | P | §04, §05; aus verifizierter Identität |
| `request_id` | UUID, vom Gateway erzeugt | P | P | P | P | §04, §05, §06 «Server generiert request_id» |
| `event_type` | `started`, `egress_authorized`, `completed`, `reconciled` | P | P | P | P | §05 `event_type` |
| `actor_type` | `user`, `service_account` | P | P | P | P | Datenmodell (Ergänzung zu §05) |
| `actor_ref` | 32 Hex-Zeichen (16 Byte, gekürzter HMAC-SHA-256 mit Mandantenschlüssel) | P | P | P | P | §04 «pseudonymer actor_id», §05 `actor_ref` |
| `actor_key_version` | Ganzzahl 1 bis 32767 | P | P | P | P | Datenmodell Abschnitt 9 |
| `policy_id` | UUID | – | P | O | O | §05 `policy_id` |
| `policy_version` | Ganzzahl ≥ 1 | – | P | O | O | §04 «policy_version»; im Export aus `policies.version` abgeleitet (Annahme) |
| `route_id` | UUID | – | P | O | O | §04 «route», §05 `route_id` |
| `decision` | `allow`, `pseudonymize`, `redact`, `block` | – | P (ohne `block`) | O | – | §04 «action», §05 `decision`; Entscheid der Policy Engine zur Eingabe |
| `status` | siehe Abschnitt 4 | P | P | P | P | §04, §05 `status` |
| `reason_code` | geschlossene Liste, siehe Abschnitt 4 | – | – | P ausser bei `succeeded` | P | Datenmodell (Ergänzung); hier von Muster auf Liste verengt |
| `input_category_counts` | Objekt, siehe Abschnitt 5 | – | P | P | – | §04 «Kategorienzählung», §05 `category_counts` |
| `output_category_counts` | Objekt, siehe Abschnitt 5 | – | – | O | – | Datenmodell (Trennung Eingabe/Ausgabe) |
| `latency_ms` | Ganzzahl 0 bis 600000 | – | O | P | – | §04 «latency», §05 `latency_ms`; Zeit ab Annahme der Anfrage |
| `provider_latency_ms` | Ganzzahl 0 bis 600000 | – | – | O | – | Datenmodell; Dauer des Provider-Aufrufs |
| `tokens_in`, `tokens_out` | Ganzzahl 0 bis 10000000 | – | – | O | – | §04 «Tokens sofern verfügbar»; nur wenn der Provider sie liefert (§06) |
| `estimated_cost_micros` | Ganzzahl 0 bis 10^12, Millionstel der Währungseinheit | – | – | O | – | §04 «Kosten sofern verfügbar»; Schätzwert, kein Rechnungsbetrag |
| `currency` | drei Grossbuchstaben (ISO 4217) | – | – | O | – | Datenmodell; nur zusammen mit `estimated_cost_micros` |
| `engine_release` | 1 bis 64 Zeichen aus `A-Z a-z 0-9 . _ + -` | P | P | P | P | Datenmodell; Version von Engine und Regelwerk |

Bedingte Regeln für `completed` (im Schema als `if/then` umgesetzt):

| `status` | `decision` | Pflichtfelder zusätzlich | Nicht zulässig |
|---|---|---|---|
| `succeeded` | `allow`, `pseudonymize`, `redact` | `policy_id`, `policy_version`, `route_id`, `output_category_counts`, `provider_latency_ms` | `reason_code` |
| `blocked_input` | `block` | `policy_id`, `policy_version`, `reason_code` | Provider- und Ausgabefelder |
| `rejected`, `privacy_unavailable` | kein Entscheid | `reason_code`; `input_category_counts` nur als `{}` | `decision`, Provider- und Ausgabefelder |
| `provider_error`, `provider_timeout` | `allow`, `pseudonymize`, `redact` | `policy_id`, `policy_version`, `route_id`, `reason_code` | `output_category_counts` |
| `blocked_output` | `allow`, `pseudonymize`, `redact` | `policy_id`, `policy_version`, `route_id`, `reason_code`; bei `output_sensitive_data` auch `output_category_counts` (mindestens ein Typ) | bei `output_filter_failed`: `output_category_counts` |
| `internal_error` | optional | `reason_code` | – |

«Provider- und Ausgabefelder» sind `output_category_counts`, `provider_latency_ms`, `tokens_in`, `tokens_out`, `estimated_cost_micros`, `currency`.

Regeln zu den Feldern:

5. `decision` beschreibt den Entscheid zur Eingabe. Das Ergebnis der Ausgabeprüfung steht in `status` (`succeeded` oder `blocked_output`) und in `output_category_counts`. Der Demo-Schnitt D1 weicht davon ab (Hinweis nach Regel 8).
6. `output_category_counts` bei `succeeded` ist Pflicht und darf leer sein (`{}`). Bei `blocked_output` mit `reason_code=output_sensitive_data` ist das Feld Pflicht und enthält mindestens einen Typ. Bei `output_filter_failed` fehlt das Feld, weil kein vollständiges Prüfergebnis vorliegt; bei `output_unsupported_type` und `output_schema_invalid` ist es optional. Das Schema erzwingt diese Fälle. Annahme zur Abbildung aus der Datenbank: Die Spalten `input_category_counts` und `output_category_counts` sind dort `NOT NULL DEFAULT '{}'`. Der Export entscheidet deshalb anhand von `event_type` und `status`, ob ein Zählobjekt ausgegeben oder weggelassen wird, nicht anhand des Spaltenwerts. Ein `{}` bedeutet im Export immer «geprüft, kein Treffer» oder bei `rejected`/`privacy_unavailable` «nicht ermittelt» (Regel 12).
7. Kein Feld nimmt freie Zeichenketten auf. Zeichenkettenfelder sind entweder Aufzählungen, UUIDs, Zeitstempel oder durch ein enges Muster begrenzt (`engine_release`, `currency`, `actor_ref`).
8. Nicht vorgesehen und durch `additionalProperties=false` abgelehnt: Rohtext, Treffertext, Platzhalterwerte, Prompt- oder Antwort-Hash, Header, Querystring, Client-IP, User-Agent, Modellname des Clients, Fehlertext des Providers, Stacktrace, Team- oder Gruppenangabe.

**Abweichung im Demo-Schnitt D1 (zu Regel 5).** Der Demo-Store (SQLite) kennt die Ereignisse `request.started` und als Abschluss `request.succeeded`, `request.blocked` oder `request.failed`. Im Start ist `decision` der Entscheid der Eingabeprüfung. Im Abschluss steht der Entscheid der Ausgabeprüfung, wenn der Datenpfad den Abschluss in der Ausgabeprüfung oder auf dem Erfolgspfad schreibt: bei `request.succeeded`, bei `request.blocked` nach Sperre der Antwort und in drei Fällen von `request.failed`. Bleibt nach der Prüfung kein sichtbarer Text übrig (502 `PROVIDER_ERROR`, ADR-017 R-17-11), trägt `request.failed` deren Entscheid, zum Beispiel `allow`. Sperrt die Prüfung ohne Policy-Grund (503 `PRIVACY_UNAVAILABLE`), trägt `request.failed` `block`. Scheitert nach der Prüfung das Schreiben der Nutzung (503 `PRIVACY_UNAVAILABLE`), trägt `request.failed` ebenfalls den Entscheid der Prüfung. Ohne `decision` bleibt der Abschluss nach einer Sperre der Eingabe, nach Anbieterfehlern, nach einem Ausfall der Ausgabeprüfung und nach einem unerwarteten Fehler im Datenpfad (Logzeile `chat_failed`, 503 `PRIVACY_UNAVAILABLE`), auch wenn dieser erst nach abgeschlossener Ausgabeprüfung auftritt, etwa beim Aufbau der Antwort. Tokens: Nach dem Versand tragen auch `request.failed` und `request.blocked` die vom Anbieter gemeldeten `tokens_in` und `tokens_out`, wenn er welche gemeldet hat, obwohl das Gateway die Antwort nicht weitergibt. Das gilt auch für `request.failed` mit `error_code` `PRIVACY_UNAVAILABLE` nach dem Versand (Ausfall oder unvollständige Ausgabeprüfung, unerwarteter Fehler danach); die Tabelle oben schliesst Provider-Felder bei `privacy_unavailable` aus, weil dieser Status im Zielmodell immer vor dem Versand liegt (Regel 9). Ein Abschluss vor dem Versand trägt nie Tokens.

Die Lese-API `GET /api/v1/audit/events` gibt das Feld unter demselben Namen aus, und ihr Filter `decision` wirkt darauf: `decision=allow` liefert auch die Fehlerzeile zur Antwort ohne sichtbaren Text. Im «Protokoll» der Konsole steht `decision` in der Spalte «Entscheidung» und der Ausgang in der Spalte «Status». Diese Fehlerzeile zeigt also «Unverändert» und «Fehlgeschlagen». Entscheid des Product Owners (Dezember 2026): Das bleibt so. Trägt eine Fehlerzeile den Entscheid der Ausgabeprüfung (Fälle oben), zeigt «Entscheidung» diesen Privacy-Entscheid und «Status» den Ausgang. Tests: `tests/integration/store/test_store.py`, für die einzelnen Abschlüsse `tests/integration/data_plane/test_chat.py`. Abschlüsse ohne `decision` zeigen in «Entscheidung» bei `request.failed` die Markierung «Fehler» und bei `request.blocked` «–». Die Lese-API lässt Felder ohne Wert weg und gibt sie nicht als `null` aus, wie es der Vertrag (`packages/contracts/openapi/gateway-d1.yaml`, gleich in `gateway-v1.yaml`) für optionale Felder ohne `null` verlangt; ein Start trägt deshalb kein `provider_dispatched` und zeigt keinen Versandhinweis. Die Konsole behandelt ein `null` wie ein fehlendes Feld. Tests: `tests/integration/store/test_audit_read_payload.py` (Antwort der Lese-API auf dem SQLite-Store, festgehalten in `apps/web/src/pages/audit/audit-events.fixture.json`, die auch der Konsolentest `apps/web/src/pages/audit/audit.test.tsx` anzeigt; die Datei liegt im Web-Baum, weil die Web-Stufe des Dockerfiles ohne `tests/` baut), `tests/integration/control_plane/test_contract_shapes.py` (Erfolgsantworten aller Routen der Control Plane gegen den Vertrag) und der Browsertest in `tests/e2e/demo-flow.spec.ts` (Schritt 8).

## 4. Status und Grundcodes

`status` übernimmt die Werteliste des Datenmodells unverändert. `reason_code` wird hier auf eine geschlossene Liste festgelegt (Änderungsvorschlag AV-1). Die Zuordnung zu HTTP-Status und Nutzertext liefert der Fehlerkatalog dieses Teilbereichs.

| `event_type` | `status` | Zulässige `reason_code` |
|---|---|---|
| `started` | `received` | – |
| `egress_authorized` | `egress_authorized` | – |
| `completed` | `succeeded` | – |
| `completed` | `rejected` | `schema_invalid`, `payload_too_large`, `limit_exceeded`, `rate_limited`, `budget_exceeded`, `route_not_approved`, `scope_denied` |
| `completed` | `blocked_input` | `policy_block`, `language_unsupported`, `uncertain_classification`, `encoded_content_unanalyzable`, `transform_ambiguous`, `egress_recheck_failed` |
| `completed` | `privacy_unavailable` | `policy_unavailable`, `detector_timeout`, `detector_unavailable`, `detector_invalid_result`, `offset_mapping_failed` |
| `completed` | `provider_error` | `provider_http_error`, `provider_rate_limited`, `provider_invalid_response`, `provider_connection_failed` |
| `completed` | `provider_timeout` | `provider_timeout` |
| `completed` | `blocked_output` | `output_sensitive_data`, `output_unsupported_type`, `output_schema_invalid`, `output_filter_failed` |
| `completed` | `internal_error` | `audit_start_failed`, `internal_failure` |
| `reconciled` | `abandoned` | `start_without_completion` |
| `reconciled` | `outcome_unknown` | `egress_without_completion` |

9. Ein Fehler des Ausgabefilters (Absturz, Timeout) wird als `blocked_output` mit `output_filter_failed` geführt, nicht als `privacy_unavailable`. Begründung: `privacy_unavailable` bleibt damit eindeutig ein Zustand vor dem Versand; bei `blocked_output` wurde immer bereits gesendet.
10. `abandoned` heisst: `started` ohne `egress_authorized` und ohne `completed`; es wurde nichts gesendet. `outcome_unknown` heisst: `egress_authorized` ohne `completed`; ein Versand ist möglich oder sicher, der Ausgang ist nicht belegt.
11. Neue Codes sind eine Schemaänderung mit Review (INV-34, Review-Check C-05). Die Liste ist bewusst kurz, damit sie als Metrik-Label taugt.

## 5. `category_counts`

Form: flaches JSON-Objekt, Schlüssel = Entitätstyp aus der geschlossenen Liste, Wert = Anzahl der Treffer dieses Typs in der Anfrage.

Geschlossene Typliste (identisch mit `app.category_counts_valid` im Datenmodell; Annahme, bis die verbindliche Taxonomie des Teilbereichs Policy vorliegt):

`SECRET`, `HIGH_RISK`, `CH_AHV`, `CH_ID`, `IBAN`, `CARD`, `ACCOUNT`, `EMAIL`, `PHONE`, `ADDRESS`, `PERSON`, `CONFIDENTIAL`, `UNKNOWN`

Regeln:

12. Wert: Ganzzahl 1 bis 999999. Typen ohne Treffer werden weggelassen; kein Treffer ergibt `{}`. Das JSON-Schema ist hier strenger als der DB-CHECK, der auch `0` annimmt. Bei `rejected` und `privacy_unavailable` ist `input_category_counts` immer `{}`: Teilergebnisse einer abgebrochenen Detektion werden nicht geschrieben (im Schema mit `maxProperties: 0` erzwungen).
13. Gezählt werden die nach der Überlappungsauflösung (§03) verbleibenden Treffer über alle geprüften Textfelder der Anfrage, einschliesslich Verlauf. `input_category_counts` zählt die Eingabe, `output_category_counts` die Antwort des Modells. Annahme: Gezählt werden Vorkommen (Spans), nicht verschiedene Entitäten; zweimal derselbe Name mit demselben Platzhalter ergibt `PERSON: 2`.
14. Mandantenspezifische Regeln und Wörterbücher zählen unter `CONFIDENTIAL`. Der Name einer Kundenregel erscheint nie als Schlüssel.
15. Nicht enthalten: Positionen, Offsets, Längen einzelner Treffer, Feld- oder Nachrichtenindex, Konfidenzwerte, Detektorquelle je Treffer, Platzhalternamen, Trefferwerte oder deren Hash.
16. Restrisiko: Auch Zählwerte sind Metadaten mit möglichem Personenbezug (§09). In kleinen Mandanten lässt `HIGH_RISK: 1` zusammen mit `actor_ref` und Zeit Rückschlüsse zu. Zugriff nur mit `audit:read`; Dashboards zeigen ausschliesslich Aggregate.

## 6. Zustandsfolge

Darstellung für ADR-013 Variante a. Bei Variante b entfällt der Zustand `Gestartet`; der Rest bleibt gleich.

```mermaid
stateDiagram-v2
  [*] --> Angenommen: Auth ok, tenant und actor bestimmt
  Angenommen --> Gestartet: started geschrieben
  Angenommen --> OhneEgress: Auditstart nicht schreibbar (T03)
  Gestartet --> Abgelehnt: Schema, Limit, Route, Scope
  Gestartet --> PrivacyFehler: Detektor oder Policy nicht verfügbar
  Gestartet --> Gesperrt: Policy BLOCK oder Recheck negativ
  Gestartet --> Freigegeben: egress_authorized committet
  Gestartet --> OhneEgress: egress_authorized nicht schreibbar (T03)
  Freigegeben --> Gesendet: Provider-Verbindung geöffnet
  Gesendet --> ProviderFehler: Fehler, Timeout, ungültige Antwort
  Gesendet --> OutputGesperrt: Outputfilter findet Daten oder schlägt fehl
  Gesendet --> Geprüft: Antwort vollständig geprüft
  Abgelehnt --> Abschluss: completed rejected
  PrivacyFehler --> Abschluss: completed privacy_unavailable
  Gesperrt --> Abschluss: completed blocked_input
  ProviderFehler --> Abschluss: completed provider_error oder provider_timeout
  OutputGesperrt --> Abschluss: completed blocked_output
  Geprüft --> Abschluss: completed succeeded
  OhneEgress --> Abschluss: completed internal_error, soweit schreibbar
  Abschluss --> Geliefert: Commit bestätigt, Antwort oder Fehlerantwort frei
  Abschluss --> AntwortGesperrt: Commit fehlgeschlagen oder unklar (T14)
  AntwortGesperrt --> Abgeglichen: reconciled outcome_unknown oder abandoned
  Geliefert --> [*]
  Abgeglichen --> [*]
```

17. Zwischen `Freigegeben` und `Abschluss` ist keine DB-Transaktion offen (Datenmodell 6.1).
18. `AntwortGesperrt` gilt auch, wenn der Prozess zwischen `Freigegeben` und `Abschluss` abstürzt. Der Abgleichsjob erkennt den Fall am fehlenden `completed`.
19. Annahme: Der Abgleichsjob schreibt `reconciled`, sobald ein `started` oder `egress_authorized` älter ist als die maximale Anfragedauer plus Sicherheitszuschlag (Startwert 15 Minuten) und kein `completed` existiert.

## 7. Entscheidungstabelle bei Audit-Fehlern

«Fehler» umfasst Verbindungsfehler, Timeout, Constraint-Verletzung und unklaren Commit-Ausgang. Ein unklarer Ausgang zählt immer als Fehler.

| Nr. | Fehlerstelle | Provider-Aufruf | Antwort an Client | Audit-Spur | Alarm | Test |
|---|---|---|---|---|---|---|
| A1 | `started` nicht schreibbar (Variante a) | nein; Verarbeitung endet vor der Detektion | Fehlerantwort ohne Inhalt | keine oder `completed internal_error / audit_start_failed`, soweit schreibbar | ja | T03 |
| A2 | `egress_authorized` nicht schreibbar | nein; keine Verbindung wird geöffnet | Fehlerantwort ohne Inhalt | `started` bleibt; `completed internal_error / audit_start_failed`, soweit schreibbar; sonst später `reconciled abandoned` | ja | T03 |
| A3 | `egress_authorized` mit unklarem Commit | nein | Fehlerantwort ohne Inhalt | falls die Zeile doch besteht: später `reconciled outcome_unknown`, obwohl nichts gesendet wurde (bewusst konservativ) | ja | T03 |
| A4 | `completed` nicht schreibbar, kein Versand erfolgt (Sperre, Ablehnung) | nein | Fehlerantwort ohne Inhalt (Annahme: zulässig, da keine Modellantwort existiert) | Variante a: `started` bleibt, später `reconciled abandoned`; Variante b: keine Zeile, nur Metrik und Log | ja | kein Spec-Test (Vorschlag: Variante von T14 ohne Versand) |
| A5 | `completed` nicht schreibbar nach genehmigtem Versand | bereits erfolgt, nicht rückholbar; keine Wiederholung | gepufferte Antwort verwerfen, Fehlerantwort ohne Inhalt | `egress_authorized` bleibt und dient der Rekonstruktion; später `reconciled outcome_unknown` | ja, höchste Stufe | T14 |
| A6 | `completed` mit unklarem Commit nach Versand | bereits erfolgt | wie A5 | möglich: `completed succeeded` besteht, obwohl der Client einen Fehler erhielt | ja | T14 |
| A7 | Abgleichsjob läuft nicht oder schreibt nicht | – | – | Waisen bleiben ohne Abschlusszeile | ja, über Alter des ältesten Waisen | – |
| A8 | D1-Anmeldung: `session.created` (mit `session.revoked`/`replaced`) nicht schreibbar | – | 503 `PRIVACY_UNAVAILABLE`, kein Cookie, kein CSRF-Token; die neue Sitzung wird sofort wieder widerrufen, eine ersetzte Sitzung bleibt widerrufen (fail closed) | keine Zeile; Logzeilen `admin_event_failed` und `admin_login_refused_audit_failed` ohne Inhalt | Logzeile; Alarm in D1 nicht eingerichtet | `tests/unit/gateway/test_login_events.py`, `tests/integration/control_plane/test_login_audit.py` |
| A9 | D1-Abmeldung: `session.revoked`/`logout` nicht schreibbar | – | 204 wie sonst: Sitzung beendet, Cookie gelöscht (Sicherheit zuerst, eine Sitzung wird nie wiederhergestellt) | keine Zeile; Logzeile `admin_event_failed` ohne Inhalt | Logzeile; Alarm in D1 nicht eingerichtet | wie A8 |
| A10 | D1-Anmeldung: `auth.login_failed` nicht schreibbar | – | 401 `UNAUTHENTICATED` wie sonst (generisch, keine Sitzung) | keine Zeile; Logzeilen `admin_login_failed` und `admin_event_failed` ohne Inhalt | Logzeile; Alarm in D1 nicht eingerichtet | wie A8 |

Regeln:

20. A1 bis A3 setzen T03 um («Auditstart down → kein Provideraufruf»): Ohne bestätigten Commit von `egress_authorized` gibt es kein Freigabeobjekt und damit keinen Egress (INV-33, INV-01). Es gibt keinen Betriebsmodus, der das abschaltet.
21. A5 und A6 setzen T14 um: Die Antwort wird nicht freigegeben, ein Alarm wird ausgelöst, das Start-Ereignis bleibt bestehen. Die Antwort wird nur im Arbeitsspeicher gehalten und danach verworfen; sie wird nicht zwischengespeichert, um sie später nachzuliefern.
22. Annahme: Der Schreibversuch für `egress_authorized` und `completed` wird innerhalb des Zeitbudgets der Anfrage höchstens einmal wiederholt. Der Provider-Aufruf wird nie wiederholt (§06 «keine automatischen Retries nach unklarem Providerzustand»).
23. Der Alarm entsteht aus einer Metrik (Zähler der Audit-Schreibfehler je Phase) und einem Log-Eintrag mit `request_id`, Phase und Fehlerklasse. Er darf nicht davon abhängen, dass die Datenbank erreichbar ist. Namen und Schwellen stehen im Metrik- und Alarmkatalog.
24. Folge von A5: `usage_daily` wird in derselben Transaktion wie `completed` geschrieben und fehlt dann ebenfalls. Der Provider kann die Anfrage trotzdem verrechnen. Die Differenz ist über `reconciled outcome_unknown` zählbar, aber nicht in Tokens bezifferbar.
25. Folge von A6: `completed succeeded` belegt die Freigabe durch das Gateway, nicht die Zustellung beim Client. Das ist in der Audit-Ansicht und in der Kundendokumentation so zu benennen.
26. Der HTTP-Status der Fehlerantwort in A1 bis A6 ist in §06 nicht festgelegt (siehe OP-3).
27. A8 bis A10 betreffen die Demo-Anmeldung (Abschnitt 10). Bei A9 antwortet die Abmeldung bewusst mit 204 und nicht mit 503: Die Sitzung ist auf dem Server bereits beendet und das Cookie gelöscht, ein Fehlerstatus würde der Konsole eine noch gültige Sitzung vortäuschen. Die Lücke in der Audit-Spur zeigt nur das Log. Regel 23 ist im Demo-Schnitt nicht umgesetzt: D1 hat weder eine Metrik noch einen Alarm auf `admin_event_failed`, die Fehler sind nur in den Logzeilen sichtbar.

## 8. Schema, Beispiele und Prüfung

Das Schema nutzt JSON Schema 2020-12. Jedes Objekt, auch `category_counts`, hat `additionalProperties=false`. Vier synthetische Beispiele (eines je Ereignistyp) stehen im Schema unter `examples`. Beispiel für `completed`:

```json
{
  "schema_version": 1,
  "id": "00000000-0000-4000-8000-0000000000a3",
  "created_at": "2026-12-14T09:15:03.900000Z",
  "tenant_id": "00000000-0000-4000-8000-000000000001",
  "request_id": "00000000-0000-4000-8000-000000000101",
  "event_type": "completed",
  "actor_type": "user",
  "actor_ref": "00112233445566778899aabbccddeeff",
  "actor_key_version": 1,
  "policy_id": "00000000-0000-4000-8000-000000000201",
  "policy_version": 3,
  "route_id": "00000000-0000-4000-8000-000000000301",
  "decision": "pseudonymize",
  "status": "succeeded",
  "input_category_counts": { "PERSON": 1, "EMAIL": 1 },
  "output_category_counts": {},
  "latency_ms": 3780,
  "provider_latency_ms": 2290,
  "tokens_in": 28,
  "tokens_out": 12,
  "estimated_cost_micros": 420,
  "currency": "CHF",
  "engine_release": "0.1.0-synthetic"
}
```

Alle Kennungen, Zeiten, Token- und Kostenwerte sind frei erfunden und stehen für keinen Tarif.

Ausgeführte Prüfung (einmalig, Dezember 2026, als Inline-Skript ohne abgelegte Datei):

- Werkzeug: `python3` mit der in der Arbeitsumgebung bereits vorhandenen Bibliothek `jsonschema` 4.26.0 (`Draft202012Validator`). Nichts wurde installiert. Die Bibliothek gehört nicht zur Standardbibliothek; für einen Referenzprüfer unter `spikes/` wäre ein eigener Entscheid nötig.
- Ablauf: `Draft202012Validator.check_schema(schema)`, danach Validierung der vier `examples`, von 13 Negativfällen und 5 weiteren Positivfällen, die aus den Beispielen abgeleitet wurden.

| Prüfung | Ergebnis |
|---|---|
| Schema selbst gültig | ja |
| 4 Beispiele (`started`, `egress_authorized`, `completed`, `reconciled`) | 4 von 4 gültig |
| Objekte ohne `additionalProperties=false` | keine |
| Negativfälle: Feld `prompt_hash`; Feld `headers`; unbekannter Typ in den Zählwerten; Zählwert als Zeichenkette; Zählwert als Objekt mit Position; `egress_authorized` mit `block`; `succeeded` mit `reason_code`; `blocked_input` mit Tokens; Fehlerstatus ohne `reason_code`; Freitext als `reason_code`; `started` mit Zählwerten; `abandoned` mit Route; Zeit mit Offset statt `Z` | 13 von 13 abgelehnt |
| Positivfälle: `blocked_input`, `rejected`, `provider_timeout`, `blocked_output` mit `output_filter_failed`, `abandoned` | 5 von 5 gültig |

Nachprüfung durch den unabhängigen Prüfer (gleiches Werkzeug, Inline-Skript im privaten Arbeitsbereich, nicht im Repo). Der Erstentwurf nahm `blocked_output` mit `output_filter_failed` und gleichzeitig `output_category_counts` an, entgegen Regel 6; das Schema wurde korrigiert und um die Regeln zu `output_sensitive_data` und zu Teilergebnissen (Regel 12) ergänzt. Ergebnis nach der Korrektur:

| Prüfung | Ergebnis |
|---|---|
| Schema gültig, 4 Beispiele gültig, kein offenes Objekt | ja |
| Positivfälle: `blocked_input`, `rejected`, `blocked_output` mit `output_filter_failed`, mit `output_sensitive_data` und Zählwert, mit `output_unsupported_type` ohne Zählwert, `privacy_unavailable` mit `{}`, `internal_error / audit_start_failed` ohne Entscheid, `abandoned` | 8 von 8 gültig |
| Negativfälle: u. a. `prompt_hash`, `headers`, `query_string`, Zählwert `0`, als Zeichenkette oder als Objekt mit Position, unbekannter Typ, Freitext als `reason_code`, `null` als Wert, `output_filter_failed` mit Zählwerten, `output_sensitive_data` ohne oder mit leeren Zählwerten, Teilzählung bei `privacy_unavailable` und `rejected`, `rejected` mit Provider-Feldern, `currency` ohne Betrag | 21 von 21 abgelehnt |

Nicht geprüft: Übereinstimmung mit einer laufenden Datenbank, Verhalten des Abgleichsjobs, die Fehlerpfade A1 bis A7. Diese gehören in die Tests T03 und T14 nach dem Phasentor.

## 9. Annahmen und Änderungsvorschläge

| Nr. | Art | Inhalt | Begründung |
|---|---|---|---|
| AN-1 | Annahme | Export und Lese-API liefern `policy_version` zusätzlich zu `policy_id` | §04 nennt `policy_version`, §05 speichert `policy_id` |
| AN-2 | Annahme | `actor_ref` wird im Export als 32 Hex-Zeichen dargestellt | DB-Typ ist `bytea` mit 16 Byte |
| AN-3 | Annahme | Obergrenzen 600000 ms, 10000000 Tokens, 10^12 Mikroeinheiten | technische Plausibilitätsgrenzen, in §04/§05 nicht festgelegt |
| AN-4 | Annahme | Typliste der Zählwerte wie im Datenmodell | verbindliche Taxonomie steht aus |
| AN-5 | Annahme | Frist des Abgleichsjobs 15 Minuten, ein Wiederholungsversuch je Audit-Schreibvorgang | Startwerte, nicht gemessen |
| AN-6 | Annahme | Zählwerte zählen Vorkommen, nicht verschiedene Entitäten; der Export leitet das Weglassen von Zählobjekten aus `event_type` und `status` ab (Regeln 6 und 13) | §04 sagt nur «Kategorienzählung»; die DB-Spalten haben den Default `{}` |
| AV-1 | Änderungsvorschlag | `reason_code` als geschlossene Liste statt Muster `^[a-z][a-z0-9_]{1,47}$`; DB-CHECK je `status` ergänzen | ein Muster lässt frei gewählte Zeichenketten zu und widerspricht dem Ziel von INV-34 (keine freien Zeichenketten) |
| AV-2 | Änderungsvorschlag | DB-CHECK für Zählwerte auf 1 bis 999999 anheben oder Nullwerte beim Schreiben entfernen | eine einzige Darstellung für «kein Treffer» |
| AV-3 | Änderungsvorschlag | DB-CHECKs für die bedingten Regeln aus Abschnitt 3 ergänzen (z. B. keine Provider-Felder bei `blocked_input`) | Schema und Datenbank sollen dieselben Zustände ausschliessen |
| AV-4 | Änderungsvorschlag | `started` in §05 als eigener Ereignistyp neben dem Start-Ereignis vor dem Egress benennen | §04 spricht von einem Start-Ereignis; für die Rekonstruktion «wurde gesendet oder nicht» braucht es den Zeitpunkt unmittelbar vor dem Versand |

## 10. Sitzungs- und Anmeldeereignisse im Demo-Schnitt D1

Stream `admin` der Lese-API, geschrieben vom Login der Demo (D1-10). Namen nach ZU-08 in `docs/design/platform/auth/oidc-anmeldung-pkce-und-csrf.md` (AUD-01). Mit OIDC (R2, IAM-01) wird der Passwort-Login ersetzt; die Ereignisnamen bleiben.

| `event_type` | Auslöser | `actor_ref` | `resource_type` | `reason` |
|---|---|---|---|---|
| `session.created` | erfolgreiche Anmeldung | Demo-Administrator (`act_demoadmin01`) | `session` | – |
| `session.revoked` | Anmeldung, die eine gültige Sitzung desselben Browsers ersetzt (Schutz vor Session-Fixation, ZU-04) | Akteur der ersetzten Sitzung | `session` | `replaced` |
| `session.revoked` | Abmeldung | Akteur der Sitzung | `session` | `logout` |
| `auth.login_failed` | wohlgeformter Versuch mit falschem, leerem oder zu langem Passwort (mehr als 256 Zeichen) | fester Platzhalter `act_anonymous`, keine Identität | `session` | Fehlerklasse `invalid_credentials` |

Regeln:

28. Kein Ereignis trägt Sitzungskennung, CSRF-Token, Passwort, Passwortlänge oder Client-Adresse. `resource_id` bleibt leer, es gibt keine Sitzungsreferenz. `request_id` ist die Referenz der Anfrage.
29. `reason` ist eine geschlossene Liste (`replaced`, `logout`, `invalid_credentials`) und kommt nur bei Admin-Ereignissen vor. Der SQLite-Store nimmt nur bezeichnerartige Werte an, die Lese-API gibt nur die bekannten Werte aus (Vertrag: `AuditEvent.reason`, Vorschlag D1-10 in `gateway-d1.yaml`). Version 2 des Demo-Schemas ergänzt die Spalte `admin_events.reason`; eine Datenbank der Version 1 wird beim Start in derselben Transaktion erweitert. Diese Erweiterung ist eine Einbahnstrasse: Ein älterer Stand des Gateways weist eine Datenbank der Version 2 beim Start mit `STORE_SCHEMA_MISMATCH` ab (fail closed) und startet nicht. Für den Weg zurück muss die Demo-Datenbank gelöscht werden (Daten in `var/`, Startanleitung `docs/runbooks/demo-d1-start.md` Abschnitt 8); Protokoll, Richtlinien und Schlüssel der Demo gehen dabei verloren.
30. `session.revoked` mit `replaced` und `session.created` derselben Anmeldung werden in einer Transaktion geschrieben, ganz oder gar nicht.
31. Kein Ereignis, nur eine Logzeile ohne Inhalt: gedrosselte Versuche (429, `admin_login_rate_limited`) und Anfragen, die vor dem Zählen abgelehnt werden (403 bei fremder Herkunft, 415 bei falschem Inhaltstyp), sowie fehlerhafte Körper (400 bei fehlendem Feld, falschem JSON-Typ oder ungültigem JSON, 413 bei mehr als 4 KiB). Sonst liesse sich das Protokoll mit solchen Anfragen fluten. Fehlerhafte Körper zählen weiterhin gegen die Drosselung.
32. Ein leeres oder zu langes Passwort erhält dieselbe generische 401 wie ein falsches und zählt gegen die Drosselung; die Grenzen von Passwort (256 Zeichen) und Körper (4 KiB) bleiben.
33. Fehlerbehandlung: A8 bis A10 in Abschnitt 7.
34. Konsole: Das «Protokoll» zeigt die Ereignisse unter «Bereich: Anmeldung und Verwaltung» mit deutschen Namen: «Angemeldet», «Sitzung beendet» mit dem Hinweis «Abmeldung» oder «Ersetzt durch neue Anmeldung», «Anmeldung fehlgeschlagen» mit «Passwort ungültig». Der Filter «Ereignis» bietet alle drei Typen an. Ein unbekannter Typ erscheint mit seinem technischen Namen (offener Katalog). Die Lese-API durchsucht das Protokoll mit einem Budget je Abruf: Nach vielen anderen Einträgen, zum Beispiel vielen fehlgeschlagenen Anmeldungen, kann eine Seite ohne Zeile, aber mit Cursor zurückkommen. Die Konsole zeigt dann in beiden Bereichen «Bisher keine Treffer» mit «Weiter suchen» und erst ohne Cursor «Für diesen Filter gibt es keine Einträge».

Tests: `tests/unit/gateway/test_login_events.py`, `tests/integration/control_plane/test_login_audit.py`, `tests/integration/store/test_store.py` (Spalte und Erweiterung von Version 1), `apps/web/src/pages/audit/audit.test.tsx`.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | ADR-013: zwei oder drei Ereignisse | a) `started`, `egress_authorized`, `completed`; b) nur `egress_authorized`, `completed` | a). Jede Anfrage hat dann eine Spur, auch bei Absturz während der Detektion. Kosten: ein zusätzlicher Insert je Anfrage, nicht gemessen |
| OP-2 | Verbindliche Entitätstypen für die Zählwerte | Liste des Datenmodells übernehmen; Liste des Teilbereichs Policy übernehmen | eine einzige Quelle festlegen; Schema, DB-Funktion und Policy-Compiler daraus erzeugen. Lücke: Der Demo-Schnitt D1 (Charter Abschnitt 13) erkennt IP-Adressen; dafür gibt es in der Liste keinen Typ. Bis zum Entscheid ist offen, ob ein eigener Typ (z. B. `IP_ADDRESS`) aufgenommen oder der Treffer einem bestehenden Typ zugeordnet wird |
| OP-3 | HTTP-Status und Fehlercode für A1 bis A6 und für `blocked_output` | 503 mit eigenem Code; 500 | im Fehlerkatalog entscheiden; §06 kennt keinen passenden Code |
| OP-4 | A4: Darf die Sperrmeldung ohne bestätigtes `completed` zurückgegeben werden | a) Fehlerantwort immer zurückgeben; b) bei Audit-Fehler nur generischer Fehler statt Sperrgrund | b). Der Client erfährt den Sperrgrund dann nicht, die Auditlücke bleibt aber sichtbar |
| OP-5 | Darstellung der `request_id` nach aussen | UUID; Präfixform wie `req_…` im Beispiel von §06 | im API-Vertrag festlegen; intern bleibt die UUID. Widerspruch im Teilbereich: `log-regeln-und-schwaerzungsfilter.md` (Feld F09) setzt die Präfixform voraus, dieses Schema die UUID. Eine eindeutige Abbildung zwischen beiden ist festzulegen, sonst lassen sich Log und Audit nicht korrelieren |
| OP-6 | A6: `completed succeeded` ohne Zustellung | hinnehmen und dokumentieren; zusätzliches Zustell-Ereignis | hinnehmen und dokumentieren; ein viertes Ereignis je Anfrage ist im MVP nicht begründet |
| OP-7 | Zählwerte als Seitenkanal in kleinen Mandanten | exakte Werte; Deckelung ab einem Schwellenwert | exakte Werte im MVP, Beurteilung durch den Datenschutz vor dem Pilot (rechtliche Prüfung erforderlich) |
