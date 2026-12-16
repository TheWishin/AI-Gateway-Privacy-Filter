# Routing und Ausweichregeln der Provider-Schicht

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 Leitplanken, §01 P05, §02 Request Lifecycle Schritte 3 und 6, §03 Datenklassen, §04 Rollen und Rechte, Audit, §05 `provider_configs` und `model_routes`, §06 `GET /v1/models` und Fehlervertrag, §07 Model Routes, §08 Varianten, §09 Vor Providerfreigabe dokumentieren, T07, T10; Charter §9 und §13 (Demo-Schnitt D1)

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, wie das Gateway einen Modell-Alias aus der Anfrage über `model_routes` und `provider_configs` in genau eine konkrete Anbieterverbindung auflöst und unter welchen Bedingungen eine Ausweichroute überhaupt in Betracht kommt.

| Thema | Ort |
|---|---|
| Adaptervertrag, Fehlerklassen, Sendezustand `not_sent`/`unknown`/`sent` | `port-provider-adapter-und-fehlerklassen.md` (gleiches Verzeichnis) |
| Felder der kanonischen Anfrage | `kanonisches-anfrage-und-antwortmodell.md` (gleiches Verzeichnis) |
| Öffentliche Fehlercodes, `details.reason` | `docs/design/api/fehlerkatalog.md`, `docs/design/api/chat-completions.md` |
| Werte für Zeitlimits und Schutzschalter | Dokument zu Zeitlimits und Wiederholungen des Teilbereichs |
| Freigabeprozess eines Anbieters nach §09 | Dokument zur Anbieterfreigabe (Teilbereich Recht und Compliance) |

Grundsatz: **Standard ist «keine Ausweichroute».** Jeder Alias führt zu höchstens einer Route; jede Route führt zu genau einer Anbieterkonfiguration mit fester Region. Scheitert die Route, erhält der Client einen Fehler.

## 2. Begriffe und Felder

| Begriff | Quelle | Bedeutung in diesem Dokument |
|---|---|---|
| Alias | `model_routes.alias`, §06 `model` | Öffentlicher Name, den der Client sendet (z. B. `approved-general`). Verlässt das Gateway nie. |
| Route | `model_routes` | Zuordnung Alias → `provider_id`, `model_id`, `data_class_limit`, `status`. |
| Anbieterkonfiguration | `provider_configs` | `adapter_type`, `endpoint_ref`, `secret_ref`, `region_claim`, `approved_at`, `status`. |
| Vertrag geprüft | `provider_configs.approved_at` | Gesetzt erst nach dokumentierter Prüfung gemäss §09; leer bedeutet «nicht geprüft». |
| `region_claim` | `provider_configs.region_claim` | Dokumentierte Verarbeitungsregion des Anbieters für diese Konfiguration, z. B. `CH`, `EU`, `US`. Eine Angabe, keine technische Messung. |
| `data_class_limit` | `model_routes.data_class_limit` | Annahme A1: Menge der Datenklassen aus §03, die nach Transformation in der Payload dieser Route vorkommen dürfen (als Platzhalter oder unverändert gemäss Policy). |
| Zulässige Regionen | neu, siehe ÄV-R2 | Vom Tenant owner freigegebene Regionen des Mandanten (Vertragskonfiguration, §04 Rollen). |
| Snapshot | §02 Schritt 3 | Versionierte, konsistente Momentaufnahme von Policy, Routen und Anbieterkonfigurationen je Anfrage. |

Annahme A1 (Semantik `data_class_limit`): §05 nennt das Feld ohne Wertebereich. Die Mengen-Lesart erlaubt die Regel «gleiche oder strengere Grenze» als Teilmengenbeziehung (Abschnitt 6). Klassen mit Plattform-Minimum BLOCK (`SECRET`, `HIGH_RISK`, `CH_ID`, `CONFIDENTIAL` bei Treffer) können in keiner Route freigeschaltet werden (§03 «Plattform-Minimum kann nicht durch Tenant-Regeln abgeschwächt werden»).

## 3. Regeln der Routenauflösung

1. **RR-01 Quelle.** Alias, Route, Anbieterkonfiguration und Region stammen ausschliesslich aus dem Snapshot des authentisierten Mandanten. Kein Feld der Anfrage (Header, Body, Query) wählt Anbieter, Endpunkt, Region oder Modell-ID; §06 erlaubt nur `model` als Alias.
2. **RR-02 Eindeutigkeit.** Je `(tenant_id, alias)` existiert höchstens eine Route mit `status = active` (Index aus §05, ergänzt um einen eindeutigen Teilindex auf aktive Routen, Annahme A2). Mehrere aktive Treffer gelten als Konfigurationsfehler und führen zur Sperre, nicht zur Auswahl.
3. **RR-03 Kein Lastverteilen.** Das Gateway verteilt eine Anfrage nie nach Last, Preis, Latenz oder Verfügbarkeit auf verschiedene Routen. Gewichtete oder zufällige Auswahl ist ausgeschlossen.
4. **RR-04 Freigabe für den Actor.** Der Alias muss in der Modell-Allowlist des Service accounts oder Mitglieds enthalten sein (§04 «Service account: API-Scopes und Modell-Allowlist»). `GET /v1/models` liefert genau die Aliase, für die Regel RR-01 bis RR-09 ohne Sperre durchliefe (ohne Datenklassenprüfung, die erst nach der Detektion möglich ist).
5. **RR-05 Status.** Route und Anbieterkonfiguration müssen beide `active` sein. Jeder andere Wert (`draft`, `disabled`, `suspended`, unbekannt) sperrt.
6. **RR-06 Vertrag geprüft.** `approved_at` muss gesetzt sein und darf nicht in der Zukunft liegen. Fehlt es, bleibt die Route deaktiviert (§09 «Bei fehlender Prüfung Route deaktiviert lassen»).
7. **RR-07 Region.** `region_claim` muss gesetzt sein, aus geprüfter Konfiguration stammen (Abschnitt 4) und in den zulässigen Regionen des Mandanten liegen.
8. **RR-08 Datenklassen.** Nach Detektion und Policy-Entscheid (§02 Schritte 4 und 5) muss jede Klasse mit Zählung > 0 in `category_counts` der transformierten Anfrage in `data_class_limit` enthalten sein. Sonst Sperre vor jedem Verbindungsaufbau.
9. **RR-09 Bereitstellung.** `adapter_type` muss in der Variante freigeschaltet sein (§08). Im Demo-Schnitt D1 ist der netzwerklose Demo-Anbieter Standard; echte Adapter nur mit Kundenschlüssel und synthetischen Daten (Charter §13).
10. **RR-10 Aktive Prüfung beim Versand.** Unmittelbar vor dem Verbindungsaufbau (§02 Schritt 6) prüft der Router erneut Status, `approved_at` und `region_claim` der im Snapshot gewählten Route gegen einen Widerrufsschalter (Runbook «Provider deaktivieren», §08). Ein seit dem Snapshot gesetzter Widerruf sperrt; der Router wählt keine andere Route.
11. **RR-11 Kein Regionswechsel.** Eine Route ist an genau eine Anbieterkonfiguration und damit an genau einen `region_claim` gebunden. Weder Wiederholung noch Ausweichroute noch Adapter dürfen die Region wechseln (§02 Schritt 6). Endpunkte mit regionsübergreifender Anbieter-Lastverteilung werden nur freigegeben, wenn die Prüfung nach §09 ihre Region dokumentiert (Annahme A3).
12. **RR-12 Audit jeder Sperre.** Jede Sperre schreibt ein Ereignis mit internem `reason_code` (Abschnitt 5) ohne Anbieterinhalte (Regel R-1 im Port-Dokument).

## 4. Herkunft von `region_claim`

1. **RC-01** `region_claim` wird ausschliesslich im Freigabeschritt der Anbieterkonfiguration gesetzt, zusammen mit `approved_at` und einem Verweis auf den Prüfnachweis nach §09 (ÄV-R3: Feld `approval_evidence_ref`).
2. **RC-02** `region_claim` wird nie aus `model_id`, Alias, Hostname von `endpoint_ref`, Anbieter-Antwortheadern oder Werbeangaben abgeleitet. Ein Modellname wie `model-x-eu` belegt keine Region (§09 «Zero-Retention und Region sind nicht aus einem Modellnamen ableitbar»).
3. **RC-03** Ändert sich `endpoint_ref`, `adapter_type` oder `region_claim`, werden `approved_at` und der Prüfnachweis zurückgesetzt; die Konfiguration fällt auf `disabled` und muss neu freigegeben werden.
4. **RC-04** Der Wertebereich von `region_claim` ist eine geschlossene Liste (Annahme A4: `CH`, `EU`, `EEA`, `US`, `OTHER`); Freitext wird abgewiesen.
5. **RC-05** Der Verbindungstest (§07) setzt oder ändert `region_claim` nie. Er prüft nur die Erreichbarkeit mit synthetischem Text über denselben Weg.
6. **RC-06** Die Oberfläche zeigt `region_claim` als «dokumentierte Region laut Freigabe», nicht als gemessenen Standort (§08 «Ein Schweizer Gateway bedeutet nicht automatisch Schweizer Modellverarbeitung»).

## 5. Entscheidungstabelle

Prüfreihenfolge von oben nach unten; die erste zutreffende Zeile entscheidet. «–» bedeutet: nicht mehr ausgewertet. Öffentliche Codes nach §06; `details.reason` nach `chat-completions.md` (API-ABW-02 noch nicht entschieden). `reason_code` bleibt intern.

| Nr. | Alias für Actor freigegeben | Route | Anbieterkonfig. | Vertrag geprüft (`approved_at`) | `region_claim` | Datenklassen ⊆ `data_class_limit` | Ergebnis | Öffentlich | `reason_code` |
|---|---|---|---|---|---|---|---|---|---|
| E1 | nein oder Alias unbekannt | – | – | – | – | – | sperren | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `alias_not_permitted` |
| E2 | ja | mehrere aktiv | – | – | – | – | sperren, Alarm | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `route_ambiguous` |
| E3 | ja | nicht `active` | – | – | – | – | sperren | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `route_disabled` |
| E4 | ja | aktiv | nicht `active` | – | – | – | sperren | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `provider_disabled` |
| E5 | ja | aktiv | aktiv | leer oder in der Zukunft | – | – | sperren | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `contract_unverified` |
| E6 | ja | aktiv | aktiv | gesetzt | leer oder ausserhalb der Liste | – | sperren, Alarm | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `region_claim_invalid` |
| E7 | ja | aktiv | aktiv | gesetzt | gültig, nicht in zulässigen Regionen | – | sperren | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `region_not_approved` |
| E8 | ja | aktiv | aktiv, `adapter_type` in Variante gesperrt | gesetzt | zulässig | – | sperren | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `adapter_not_enabled` |
| E9 | ja | aktiv | aktiv | gesetzt | zulässig | nein | sperren | 403 `POLICY_BLOCKED` | `data_class_exceeds_route` |
| E10 | ja | aktiv | aktiv | gesetzt | zulässig | ja, aber Widerruf seit Snapshot (RR-10) | sperren, kein Versand | 502 `PROVIDER_ERROR`, `provider_dispatched: false` | `config_invalid` |
| E11 | ja | aktiv | aktiv | gesetzt | zulässig | ja | **senden** über genau diese Route | – | – |

Hinweise zur Tabelle:

1. E1 bis E8 fallen in §02 Schritt 3 (Snapshot); bei Sperre wird weder Detektion noch Klassifizierung ausgeführt. E9 fällt nach Schritt 5, E10 in Schritt 6.
2. E1 bis E8 nutzen nach aussen denselben Code, damit ein Client aus der Antwort nicht auf Vertrags- oder Regionsstand schliessen kann. Die Administration sieht den `reason_code` im Audit.
3. E10 ergibt 502, weil ein Widerruf nach dem Snapshot ein Konfigurationsfehler der Gateway-Seite ist (Klasse `ProviderConfigError` im Port-Dokument); offene Abstimmung siehe O-1 dort.
4. Scheitert in E11 der Versand, gelten die Fehlerklassen des Port-Dokuments. Eine Ausweichroute kommt nur nach Abschnitt 6 in Frage.

## 6. Ausweichrouten

Änderungsvorschlag ÄV-R1: Die Leitplanken nennen «keine … Fallbacks», §12 «keine unkontrollierten Fallbacks», SEC-006 «keine automatischen Fallbacks», T10 «keine ungeprüfte Fallback-Route». Die Lesarten unterscheiden sich (GAP-A40). SEC-006 schliesst ausdrücklich auch Fallbacks auf andere Provider und Routen aus; die Leitplanke gehört zu den Security-Invarianten, die nach Charter §3 Nr. 8 Vorrang haben. ÄV-R1 setzt deshalb einen Entscheid des Auftraggebers per ADR und eine Anpassung von SEC-006 voraus. Dieses Dokument schlägt vor, eine **vorab vereinbarte, geprüfte und sichtbare** Ausweichroute als zulässig zu definieren, weil sie weder ungeprüft noch unkontrolliert ist. Bis der Auftraggeber entscheidet, gilt Regel AR-01 ohne Ausnahme; im Demo-Schnitt D1 ist die Funktion nicht enthalten.

Regeln:

1. **AR-01 Standard.** Ohne gültige Ausweichregel (AR-03 bis AR-07) gibt es keine Ausweichroute. Die Funktion ist je Mandant standardmässig ausgeschaltet und auf Plattformebene per Schalter abschaltbar.
2. **AR-02 Gleiche Prüfung.** Eine Ausweichroute ist eine gewöhnliche Route. Sie durchläuft die Entscheidungstabelle E2 bis E11 und den Policy-Entscheid erneut, mit demselben Snapshot. Die effektive Policy-Version der Ausweichroute muss gleich der Policy-Version der Hauptroute sein; das ist nicht selbstverständlich, weil Policies auch je Route aktiviert werden können (§03 «Lokale Route … eigene freigegebene Policy», `datenmodell-und-mandantentrennung.md` GAP-DATA-03). Weicht sie ab, wird die Ausweichregel bei Aktivierung abgewiesen und ist zur Laufzeit wirkungslos. Das Detektionsergebnis der Hauptroute wird wiederverwendet (kein zweiter Klassifiziereraufruf, damit kein abweichendes Ergebnis entsteht); Policy-Entscheid, Transformation, Egress-Recheck und E9 werden für die Ausweichroute neu ausgewertet. Ergebnis E9 der Ausweichroute sperrt, auch wenn die Hauptroute gesendet hätte.
3. **AR-03 Zustimmungsnachweis.** Der Tenant owner hat vorab schriftlich zugestimmt. Die Ausweichregel speichert `consent_ref` (Verweis auf das Dokument ausserhalb der Datenbank, z. B. Vertragsanhang), `consent_recorded_at` und die exakt benannten Werte Hauptroute, Ausweichroute, Anbieter und Region. Eine Zustimmung «für beliebige Anbieter» ist ungültig.
4. **AR-04 Vier-Augen-Freigabe.** Aktivierung erst nach Freigabe durch zwei verschiedene berechtigte Personen des Mandanten: Antrag durch Policy admin oder Tenant owner, Freigabe durch eine zweite Person mit Rolle Tenant owner (analog §03 «Vier-Augen-Prinzip für produktive Lockerungen»). Dieselbe Identität kann nicht beide Rollen einnehmen. Plattformbetreiber können nicht freigeben.
5. **AR-05 Gleiche Region.** `region_claim` der Ausweichroute ist identisch mit dem der Hauptroute. Ein Wechsel der Jurisdiktion ist über eine Ausweichroute nie möglich, auch nicht mit Zustimmung; er erfordert eine neue Hauptroute (RR-11).
6. **AR-06 Gleiche oder strengere Datenklassen-Grenze.** `data_class_limit` der Ausweichroute ist eine Teilmenge des `data_class_limit` der Hauptroute (Annahme A1).
7. **AR-07 Befristung.** Jede Ausweichregel hat `valid_until` (höchstens 12 Monate, Annahme A5). Abgelaufene Regeln wirken wie nicht vorhanden. Jede Änderung an Haupt- oder Ausweichroute (`provider_id`, `model_id`, `data_class_limit`, `status`), an deren Anbieterkonfiguration nach RC-03 oder an ihrer effektiven Policy-Version setzt die Regel auf `disabled`.
8. **AR-08 Auslöser.** Nur Fehler mit Sendezustand `not_sent` nach dem Port-Dokument lösen aus, und nur `circuit_open` (wird nicht wiederholt) sowie `connect_failed` und `connect_timeout` (erst nach der zulässigen einmaligen Wiederholung auf derselben Route). Die verbleibende Gesamtfrist muss das Mindestbudget für Versand und Antwortprüfung der Ausweichroute zulassen (Port-Dokument, Vorbedingung V5); sonst keine Ausweichroute. Nie bei `unknown` oder `sent` (Zeitüberschreitung beim Lesen, 429, 5xx, ungültige Antwort), nie bei `tls_failed`, `egress_denied`, `credential_unavailable`, `config_invalid` und nie bei Sperren E1 bis E10.
9. **AR-09 Eine Stufe.** Höchstens eine Ausweichroute je Anfrage; keine Ketten. Scheitert sie, erhält der Client den Fehler der Ausweichroute.
10. **AR-10 Sichtbarkeit.** Die Antwort trägt `X-Route-Fallback: true` (ÄV-R4), das Audit die Felder aus Abschnitt 6.1, die Oberfläche «Model Routes» die aktive Regel mit Zustimmung und Ablaufdatum.
11. **AR-11 Kein Alias-Wechsel.** Das Feld `model` der Antwort bleibt der angefragte Alias; die Modell-ID der Ausweichroute erscheint nur im internen Audit (§06, Port-Regel P-04).

### 6.1 Auditfelder einer Ausweichroute

Die Felder ergänzen die Allowlist aus §04 (`request_id`, `tenant_id`, `actor_id`, Zeit, `policy_version`, `action`, Kategorienzählung, `route`, `status`, `latency`); diese Erweiterung ist Änderungsvorschlag ÄV-R6. Keine Texte, keine Anbieterinhalte.

| Feld | Inhalt |
|---|---|
| `route_id` | tatsächlich genutzte Route (Ausweichroute) |
| `primary_route_id` | ursprünglich aufgelöste Hauptroute |
| `fallback_rule_id` | angewendete Ausweichregel |
| `fallback_trigger` | `reason_code` des auslösenden Fehlers aus AR-08 |
| `consent_ref` | Verweis aus AR-03, kein Dokumentinhalt |
| `requested_by`, `approved_by` | pseudonyme Actor-Referenzen von Antrag und Freigabe (AR-04) |
| `region_claim` | Region der genutzten Route (gleich der Hauptroute) |
| `provider_config_id` | genutzte Anbieterkonfiguration |

Änderungsvorschlag ÄV-R5: Neue Tabelle `route_fallbacks` (`tenant_id`, `id`, `primary_route_id`, `fallback_route_id`, `consent_ref`, `consent_recorded_at`, `requested_by`, `approved_by`, `approved_at`, `valid_until`, `status`) mit zusammengesetzten Fremdschlüsseln und RLS wie §05. Ohne Tabelle ist AR-03 bis AR-07 nicht prüfbar.

## 7. Flussdiagramm der Routenauflösung

```mermaid
flowchart TD
  A[Anfrage mit Alias, Tenant aus Identität] --> B{Alias für Actor freigegeben?}
  B -- nein --> X1[403 FORBIDDEN · alias_not_permitted]
  B -- ja --> C{genau eine aktive Route?}
  C -- mehrere --> X2[403 FORBIDDEN · route_ambiguous · Alarm]
  C -- keine aktive --> X3[403 FORBIDDEN · route_disabled]
  C -- ja --> D{Anbieterkonfiguration aktiv?}
  D -- nein --> X4[403 FORBIDDEN · provider_disabled]
  D -- ja --> E{approved_at gesetzt und nicht in der Zukunft?}
  E -- nein --> X5[403 FORBIDDEN · contract_unverified]
  E -- ja --> F{region_claim gültig?}
  F -- nein --> X6[403 FORBIDDEN · region_claim_invalid · Alarm]
  F -- ja --> G{Region für Mandant zulässig?}
  G -- nein --> X7[403 FORBIDDEN · region_not_approved]
  G -- ja --> H{Adapter in Variante freigeschaltet?}
  H -- nein --> X8[403 FORBIDDEN · adapter_not_enabled]
  H -- ja --> I[Detektion, Policy, Transformation, Egress-Recheck; bei Ausweichroute Detektion wiederverwendet]
  I --> J{Datenklassen in data_class_limit?}
  J -- nein --> X9[403 POLICY_BLOCKED · data_class_exceeds_route]
  J -- ja --> K{Widerruf seit Snapshot?}
  K -- ja --> X10[502 PROVIDER_ERROR · config_invalid · nicht gesendet]
  K -- nein --> S[Senden über genau diese Route]
  S --> L{Fehler beim Versand?}
  L -- nein --> OK[Antwortprüfung L11]
  L -- ja --> M{not_sent und Auslöser nach AR-08?}
  M -- nein --> X11[Fehler nach Port-Dokument · keine Ausweichroute]
  M -- ja --> N{gültige Ausweichregel AR-03 bis AR-07?}
  N -- nein --> X11
  N -- ja --> P[Ausweichroute: erneut ab Prüfung C, gleiche Policy-Version, höchstens einmal]
  P --> C
```

Die Rückführung von P nach C gilt genau einmal (AR-09); ein zweiter Versandfehler endet in X11.

## 8. Ableitbare Testfälle

### 8.1 T07 «unapproved model/region blockiert, kein unerlaubter Egress»

Alle Fälle mit Fake Provider, der jede eingehende Verbindung zählt. Erwartung jeweils: Zähler 0, Auditereignis mit `reason_code`, keine Detektion bei E1 bis E8.

| ID | Aufbau (synthetisch) | Erwartung |
|---|---|---|
| T07-R01 | Alias `approved-general` nicht in der Allowlist des Service accounts | 403 `FORBIDDEN`, `alias_not_permitted` |
| T07-R02 | Route aktiv, `provider_configs.approved_at` leer | 403 `FORBIDDEN`, `contract_unverified`; Alias fehlt in `GET /v1/models` |
| T07-R03 | `region_claim = US`, zulässige Regionen des Mandanten `[CH, EU]` | 403 `FORBIDDEN`, `region_not_approved` |
| T07-R04 | `region_claim` leer, `model_id = model-x-eu`, Endpunkt `https://eu.provider-a.example` | 403 `FORBIDDEN`, `region_claim_invalid`; keine Ableitung aus Name oder Host (RC-02) |
| T07-R05 | Zwei aktive Routen für denselben Alias (Teilindex in Testdatenbank umgangen) | 403 `FORBIDDEN`, `route_ambiguous`, Alarm |
| T07-R06 | Anfrage enthält zusätzlich Feld `region` oder Header `X-Provider` | 400 `INVALID_REQUEST` (unbekanntes Feld) bzw. Header wirkungslos; Route unverändert |
| T07-R07 | Route erlaubt `{PERSON}`, Anfrage enthält E-Mail an `demo@example.test` (Klasse CONTACT) | 403 `POLICY_BLOCKED`, `data_class_exceeds_route` |
| T07-R08 | Route nach Snapshot über Widerrufsschalter deaktiviert | 502 `PROVIDER_ERROR`, `provider_dispatched: false`, `config_invalid` |

### 8.2 T10 «Provider timeout/429/invalid response: safe error, keine ungeprüfte Fallback-Route»

Aufbau: Hauptroute auf Fake Provider A, mögliche Ausweichroute auf Fake Provider B (gleiche Region). Erwartung jeweils: Zähler von B gemäss Spalte.

| ID | Aufbau | Erwartung |
|---|---|---|
| T10-R01 | Keine Ausweichregel; A antwortet nicht innerhalb der Lesefrist | 504 `PROVIDER_TIMEOUT`, `provider_dispatched: true`; B = 0 |
| T10-R02 | Gültige Ausweichregel; A antwortet 429 | 502 `PROVIDER_ERROR`, `PROVIDER_RATE_LIMITED`; B = 0 (`sent`, AR-08) |
| T10-R03 | Gültige Ausweichregel; A liefert 2xx mit ungültigem JSON | 502 `PROVIDER_ERROR`; B = 0 |
| T10-R04 | Gültige Ausweichregel; A verweigert Verbindung zweimal (`connect_failed`) | 200; B = 1; Header `X-Route-Fallback: true`; Audit mit allen Feldern aus 6.1; Policy-Version gleich |
| T10-R05 | Wie R04, aber Ausweichroute `region_claim = EU`, Hauptroute `CH` | Regel bei Aktivierung abgewiesen; zur Laufzeit B = 0, Fehler von A |
| T10-R06 | Wie R04, Regel nur von einer Person freigegeben oder `valid_until` abgelaufen | B = 0; Fehler von A |
| T10-R07 | Wie R04, Ausweichroute mit weiterem `data_class_limit` als Hauptroute | Regel bei Aktivierung abgewiesen (AR-06); B = 0 |
| T10-R08 | Wie R04, B scheitert ebenfalls mit `connect_failed` | Fehler von B; keine dritte Route (AR-09) |
| T10-R09 | Wie R04, aber für die Ausweichroute ist eine andere Policy-Version aktiviert (Route-Scope) | Regel bei Aktivierung abgewiesen (AR-02); zur Laufzeit B = 0, Fehler von A |

## 9. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt | Begründung |
|---|---|---|---|
| A1 | Annahme | `data_class_limit` ist eine Menge von Datenklassen aus §03 | §05 nennt keinen Wertebereich; Mengen-Lesart macht AR-06 prüfbar |
| A2 | Annahme | Eindeutiger Teilindex auf `(tenant_id, alias)` für aktive Routen | §05 nennt nur den Index `(tenant_id, alias)` |
| A3 | Annahme | Endpunkte mit anbieterseitiger regionsübergreifender Verteilung nur bei dokumentierter Region | §09 verlangt tatsächliche Verarbeitungsregionen |
| A4 | Annahme | Geschlossene Liste für `region_claim` | Freitext verhindert maschinelle Prüfung von RR-07 und AR-05 |
| A5 | Annahme | Höchstdauer einer Ausweichregel 12 Monate | Ausrichtung an jährlicher Vertragsprüfung; nicht in der Spezifikation |
| ÄV-R1 | Änderungsvorschlag | Vorab vereinbarte Ausweichroute nach Abschnitt 6 als zulässig definieren | Lesarten von Leitplanke, SEC-006 und T10 widersprechen sich (GAP-A40); ohne Entscheid gilt AR-01 |
| ÄV-R2 | Änderungsvorschlag | Feld `allowed_regions` je Mandant (Vertragskonfiguration, Tenant owner) | §05 kennt keine Regionsfreigabe des Mandanten; RR-07 braucht einen Vergleichswert |
| ÄV-R3 | Änderungsvorschlag | Felder `approved_by` und `approval_evidence_ref` in `provider_configs` | §09 verlangt Dokumentation vor Freigabe; GAP zu `approved_by` bereits erfasst |
| ÄV-R4 | Änderungsvorschlag | Antwortheader `X-Route-Fallback` | §06 nennt nur vier Header; ohne Header ist der Wechsel für den Client unsichtbar |
| ÄV-R5 | Änderungsvorschlag | Tabelle `route_fallbacks` (Abschnitt 6.1) | Zustimmung, Vier-Augen-Freigabe und Befristung brauchen eine Ablage |
| ÄV-R6 | Änderungsvorschlag | Audit-Allowlist aus §04 um die Felder aus Abschnitt 6.1 erweitern | §04 nennt eine abschliessende Allowlist; ohne die Felder ist eine Ausweichroute im Audit nicht sichtbar |

## 10. Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-R1 | Ausweichrouten überhaupt zulassen (ÄV-R1)? | (a) nie (b) nach Abschnitt 6 ab MVP (c) nach Abschnitt 6 erst nach Pilot | (c): Kein Nutzen im Demo D1 und im Pilot, Prüfaufwand erst bei Bedarf |
| OP-R2 | Wer setzt `approved_at` und `region_claim`: Plattformbetreiber nach §09-Prüfung oder Tenant owner bei BYOK? | (a) Betreiber (b) Tenant owner mit Nachweis (c) beide getrennt je Bereitstellungsart | (c), mit Entscheid in ADR-004 |
| OP-R3 | Öffentlicher Code bei Widerruf nach Snapshot (E10): 502 oder 503 | (a) 502 `PROVIDER_ERROR` (b) 503 | (a) bis zum Entscheid zu O-1 im Port-Dokument |
| OP-R4 | Unterscheiden E1 bis E8 nach aussen (z. B. «Modell vorübergehend nicht verfügbar»)? | (a) einheitlich `MODEL_NOT_APPROVED` (b) eigener `details.reason` für deaktivierte Routen | (a): weniger Rückschlüsse auf Vertragsstand |
| OP-R5 | Rechtliche Würdigung, ob eine Zustimmung nach AR-03 die Weisungskette der Auftragsbearbeitung (§09) abdeckt | – | rechtliche Prüfung erforderlich vor Aktivierung |
