# Anfrage-Lebenszyklus und Fehlerpfade

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle, §03 Fail closed und Output, §04 Audit und Fehler, §06 Data Plane und Fehlervertrag; T03, T04, T06, T07, T10, T14, T16; INV-01, INV-02, INV-12, INV-33

Rolle: Chefarchitekt (Teilbereich Zielarchitektur: Gesamtbild und Konsistenz)

## 1. Zweck und Quellen

Dieses Dokument zeigt den Ablauf von `POST /v1/chat/completions` über die acht Schritte aus Master v0.2 §02 mit allen Fehlerpfaden und die Variante `POST /api/v1/privacy/preview` ohne Egress. Es führt vorhandene Festlegungen zusammen und erfindet keine Codes oder Ereignisse. Wo die Quellen nichts festlegen oder sich widersprechen, steht ein offener Punkt.

| Quelle | Massgeblich für |
|---|---|
| `docs/design/api/fehlerkatalog.md` | Fehlercodes, HTTP-Status, Wiederholbarkeit (R1 bis R7) |
| `docs/design/observability/audit-ereignisse.md` | `event_type`, `status`, `reason_code`, Entscheidungstabelle A1 bis A7 |
| `docs/architecture/api-vertrag.md` Abschnitt 6.2, 6.5, 6.8 | `stage`, `provider_dispatched`, vorgeschlagene Zusatzcodes (nur als Vorschlag zitiert) |
| `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` Abschnitt 5 | Sendezustand `not_sent`, `unknown`, `sent` |
| `docs/security/sicherheitsinvarianten.md` | INV-01, INV-02, INV-12, INV-33 |

Konventionen:

1. **Egress** heisst: Der Provider-Adapter öffnet eine Verbindung zum Anbieter (Namensauflösung, TCP, TLS). «Egress nein» heisst, dass der Adapter für diese Anfrage nicht aufgerufen wurde.
2. Audit-Ereignisse werden als `event_type` / `status` / `reason_code` geschrieben, z. B. `completed` / `blocked_input` / `policy_block`.
3. Annahme: ADR-013 Variante a (drei Ereignisse `started`, `egress_authorized`, `completed`), wie in `audit-ereignisse.md` OP-1 empfohlen. Bei Variante b entfällt `started`; alle übrigen Aussagen bleiben gleich.
4. «Code offen» heisst: Master v0.2 §06 und der Fehlerkatalog nennen keinen passenden Code (Fehlerkatalog OP-FK-02, Audit OP-3).

## 2. Sequenz `POST /v1/chat/completions`

Fehlernummern `FP-nn` verweisen auf die Tabelle in Abschnitt 3.

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant G as Ingress und Auth
  participant V as Schema
  participant PS as Policy-Snapshot
  participant AU as Audit
  participant RS as Regeln
  participant LC as Lokaler Klassifizierer
  participant PE as Policy Engine und Transformation
  participant PA as Provider-Adapter
  participant P as Anbieter
  participant OF as Output-Filter

  C->>G: POST /v1/chat/completions mit Gateway-Token
  Note over G: Schritt 1 Bodylimit, Auth, actor und tenant serverseitig, Limits
  alt Body zu gross, Auth ungültig, Scope fehlt, Limit erreicht
    G-->>C: 413, 401, 403 FORBIDDEN oder 429 (FP-01 bis FP-04)
  else angenommen
    G->>AU: started (received)
    alt started nicht schreibbar
      G-->>C: Fehlerantwort ohne Inhalt, Code offen (FP-05)
    else started geschrieben
      G->>V: Schritt 2 striktes Schema, Normalisierung, Limits
      alt ungültig oder nicht unterstützte Eingabe
        V->>AU: completed rejected
        V-->>C: 400 INVALID_REQUEST (FP-06 bis FP-08)
      else gültig
        V->>PS: Schritt 3 effektive Policy und Modellfreigabe laden
        alt Modellalias nicht freigegeben
          PS->>AU: completed rejected route_not_approved
          PS-->>C: 403 FORBIDDEN (FP-09)
        else Policy fehlt oder nicht ladbar
          PS->>AU: completed privacy_unavailable policy_unavailable
          PS-->>C: 403 POLICY_BLOCKED oder Code offen (FP-10, FP-11)
        else Snapshot konsistent
          Note over RS,LC: Schritt 4 alle texttragenden Felder inklusive Verlauf
          par deterministische Regeln
            PS->>RS: normalisierte Felder
            RS-->>PE: Regeltreffer
          and lokale Klassifizierung
            PS->>LC: normalisierte Felder, erlaubte Kategorien
            LC-->>PE: strukturiertes Resultat, strikt validiert
          end
          alt Detektor Timeout, Ausfall, Überlast
            PE->>AU: completed privacy_unavailable
            PE-->>C: 503 PRIVACY_UNAVAILABLE (FP-12)
          else Resultat ungültig, Sprache unbekannt, nicht analysierbar, Regel verlangt Sperre
            PE->>AU: completed blocked_input oder privacy_unavailable
            PE-->>C: 403 POLICY_BLOCKED, stage input (FP-13 bis FP-17)
          else allow, pseudonymize oder redact
            Note over PE: Schritt 5 Transformation und unabhängiger Egress-Recheck
            alt Offsetfehler, Transformation mehrdeutig, Resttreffer
              PE->>AU: completed blocked_input oder privacy_unavailable
              PE-->>C: 403 POLICY_BLOCKED, stage input (FP-18 bis FP-20)
            else eindeutig, Recheck ohne Befund
              PE->>AU: egress_authorized, Commit vor Verbindungsaufbau
              alt Commit fehlgeschlagen oder unklar
                PE-->>C: Fehlerantwort ohne Inhalt, Code offen (FP-21)
              else committet, Freigabeobjekt erzeugt
                PE->>PA: Schritt 6 Freigabeobjekt, Route, Frist
                alt Route, Schlüssel, Schutzschalter oder Verbindungsaufbau scheitert
                  PA->>AU: completed provider_error oder provider_timeout
                  PA-->>C: 502 oder 504, nichts gesendet (FP-22 bis FP-24)
                else Verbindung offen
                  PA->>P: neu aufgebaute Allowlist-Payload an festen Host und Port
                  alt Abbruch, Zeitlimit, Fehlerstatus, ungültige Antwort
                    PA->>AU: completed provider_error oder provider_timeout
                    PA-->>C: 502 PROVIDER_ERROR oder 504 PROVIDER_TIMEOUT (FP-25 bis FP-27)
                  else Status 2xx, vollständig gepuffert
                    P-->>PA: Antwort
                    PA->>OF: Schritt 7 kanonische Antwort prüfen
                    alt neue sensible Daten, Policy verlangt Sperre
                      OF->>AU: completed blocked_output output_sensitive_data
                      OF-->>C: 403 POLICY_BLOCKED, stage output (FP-28)
                    else Output-Filter technisch ausgefallen
                      OF->>AU: completed blocked_output output_filter_failed
                      OF-->>C: 503 PRIVACY_UNAVAILABLE, Antwort gesperrt (FP-29)
                    else geprüft, bei Bedarf redigiert
                      OF->>AU: Schritt 8 completed succeeded
                      alt Commit fehlgeschlagen oder unklar
                        OF-->>C: Antwort verworfen, Alarm, Code offen (FP-30)
                      else committet
                        OF-->>C: 200 gefilterte Antwort, X-Privacy-Decision, no-store
                      end
                    end
                  end
                end
              end
            end
          end
        end
      end
    end
  end
```

Lesehinweise:

1. Schritt 8 gilt für jede Antwort, auch für Fehlerantworten: `completed` wird vor der Antwort geschrieben (Audit-Ereignisse Abschnitt 2). Scheitert dieser Commit ohne Versand, greift FP-31.
2. Die Zeile «completed blocked_input oder privacy_unavailable» bündelt Fälle mit unterschiedlichem Auditstatus; die genaue Zuordnung steht je Fall in Abschnitt 3.
3. Eine Redaktion neuer sensibler Daten in der Antwort ist kein Fehlerpfad: Antwort 200 mit `[REDACTED]`, `completed` / `succeeded` mit `output_category_counts` (§03 Output «blockieren oder redigieren»).

## 3. Fehlerpfad-Tabelle

Spalte «Egress»: nein = Provider-Adapter nicht aufgerufen; «Versuch, nicht gesendet» = Sendezustand `not_sent`; ja = Sendezustand `unknown` oder `sent`. FC-1 bis FC-6 sind die sechs Fälle aus §03 Fail closed.

| Nr. | Schritt | Ursache | Reaktion | Egress | Fehlercode | Audit-Ereignis |
|---|---|---|---|---|---|---|
| FP-01 | 1 | Body grösser als 64 KiB (gelesene Bytes) | Lesen abbrechen | nein | 413 `PAYLOAD_TOO_LARGE` | vor Auth: keines (Audit Regel 3); nach Auth: `completed` / `rejected` / `payload_too_large` (OP-LZ-07) |
| FP-02 | 1 | Anmeldedaten fehlen, ungültig, abgelaufen, widerrufen | Abbruch ohne Unterscheidung der Ursache | nein | 401 `UNAUTHENTICATED` | keines, nur Metrik (Audit Regel 3) |
| FP-03 | 1 | Scope fehlt | Abbruch | nein | 403 `FORBIDDEN` | `completed` / `rejected` / `scope_denied` |
| FP-04 | 1 | Raten-, Parallelitäts- oder Budgetlimit | Abbruch mit `Retry-After` | nein | 429 `RATE_LIMITED` | `completed` / `rejected` / `rate_limited` bzw. `budget_exceeded` |
| FP-05 | 1 (Ende) | `started` nicht schreibbar (Audit A1, T03) | Abbruch vor Detektion, Alarm | nein | Code offen | `completed` / `internal_error` / `audit_start_failed`, soweit schreibbar |
| FP-06 | 2 | JSON fehlerhaft, doppelter Schlüssel, unbekanntes Feld, ungültiger Wert | Abbruch, Wert und Feldname nicht zurückgeben | nein | 400 `INVALID_REQUEST` | `completed` / `rejected` / `schema_invalid` |
| FP-07 | 2 | **FC-6** nicht unterstützte Eingabe: `stream: true`, Tools, Bilder, Dateien, Rolle system/developer, `response_format` ausser Text | Abbruch, keine URL- oder Dateiauflösung | nein | 400 `INVALID_REQUEST` | `completed` / `rejected` / `schema_invalid` (Annahme, OP-LZ-06) |
| FP-08 | 2 | `max_tokens` > 2048, mehr als 30 Nachrichten, Kontext- oder Tokenlimit | Abbruch | nein | 400 `INVALID_REQUEST` | `completed` / `rejected` / `limit_exceeded` |
| FP-09 | 3 | Modellalias unbekannt, nicht freigegeben, Route deaktiviert | Abbruch | nein | 403 `FORBIDDEN` | `completed` / `rejected` / `route_not_approved` |
| FP-10 | 3 | **FC-2** keine wirksame Policy für Mandant und Route | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `privacy_unavailable` / `policy_unavailable` (Zuordnung Annahme, W-5) |
| FP-11 | 3 | **FC-2** Policy-Snapshot technisch nicht ladbar oder inkonsistent | Sperre | nein | Code offen | `completed` / `privacy_unavailable` / `policy_unavailable` |
| FP-12 | 4 | **FC-1** Detector-Timeout; Ausfall, OOM, Warteschlange voll | Sperre | nein | 503 `PRIVACY_UNAVAILABLE` | `completed` / `privacy_unavailable` / `detector_timeout` bzw. `detector_unavailable` |
| FP-13 | 4 | Klassifizierer-Resultat fehlt, Schemafehler, widersprüchlich, abgeschnitten, Spans passen nicht zum Textslice | Sperre; Regeltreffer bleiben gültig | nein | 403 `POLICY_BLOCKED` | `completed` / `privacy_unavailable` / `detector_invalid_result` (W-2) |
| FP-14 | 4 | **FC-3** Sprache unbekannt oder nicht unterstützt | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `blocked_input` / `language_unsupported` |
| FP-15 | 4 | kodierter Inhalt nicht sicher analysierbar; Überlänge oder Trunkierung der Analyse | Sperre statt Abschneiden | nein | 403 `POLICY_BLOCKED` | kodiert: `completed` / `blocked_input` / `encoded_content_unanalyzable`; Überlänge: kein eigener `reason_code` (OP-LZ-06) |
| FP-16 | 4 | Regel verlangt BLOCK (SECRET, HIGH_RISK, CH_ID, CONFIDENTIAL, UNKNOWN ohne Freigabe) | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `blocked_input` / `policy_block` |
| FP-17 | 4 | unsichere Kategorie, Policy `uncertain: block` | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `blocked_input` / `uncertain_classification` |
| FP-18 | 4/5 | **FC-4** Offset- oder Mappingfehler zwischen Analyseansicht und Original | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `privacy_unavailable` / `offset_mapping_failed` (W-2) |
| FP-19 | 5 | Transformation nicht eindeutig (z. B. Platzhalterkollision nicht neutralisierbar) | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `blocked_input` / `transform_ambiguous` |
| FP-20 | 5 | Egress-Recheck findet Resttreffer | Sperre | nein | 403 `POLICY_BLOCKED` | `completed` / `blocked_input` / `egress_recheck_failed` |
| FP-21 | 5/6 | `egress_authorized` nicht schreibbar oder Commit unklar (Audit A2, A3) | kein Freigabeobjekt, Alarm | nein | Code offen | `completed` / `internal_error` / `audit_start_failed`, soweit schreibbar; sonst `reconciled` / `abandoned` bzw. `outcome_unknown` |
| FP-22 | 6 | Route oder Vertrag bei aktiver Prüfung ungültig, Schlüssel nicht beziehbar, Schutzschalter offen, Ziel nicht freigegeben | Abbruch vor Verbindungsaufbau | nein | 502 `PROVIDER_ERROR` | `completed` / `provider_error` / Code offen (W-3) |
| FP-23 | 6 | Namensauflösung, TCP oder TLS scheitert | höchstens ein weiterer Versuch, gleiche Route (Fehlerkatalog R3, R4) | Versuch, nicht gesendet | 502 `PROVIDER_ERROR` | `completed` / `provider_error` / `provider_connection_failed` |
| FP-24 | 6 | Zeitlimit beim Verbindungsaufbau | wie FP-23 | Versuch, nicht gesendet | 504 `PROVIDER_TIMEOUT` | `completed` / `provider_timeout` / `provider_timeout` |
| FP-25 | 6/7 | Abbruch oder Zeitlimit nach Sendebeginn | keine Wiederholung, keine Ausweichroute | ja | 504 `PROVIDER_TIMEOUT` bzw. 502 `PROVIDER_ERROR` | `completed` / `provider_timeout` / `provider_timeout`; Abbruch ohne Zeitlimit: Code offen (W-3) |
| FP-26 | 6/7 | Anbieter antwortet mit 3xx, 4xx, 5xx | Körper nicht lesen, nicht weiterreichen | ja | 502 `PROVIDER_ERROR` | `completed` / `provider_error` / `provider_http_error`; bei 429 `provider_rate_limited` |
| FP-27 | 7 | Antwort zu gross, abgeschnitten, Schemafehler, Toolcall, nicht unterstützter Typ | Antwort sperren | ja | 502 `PROVIDER_ERROR` | `completed` / `provider_error` / `provider_invalid_response` (W-4) |
| FP-28 | 7 | Antwort enthält neue sensible Daten, Policy verlangt Sperre | Antwort sperren | ja | 403 `POLICY_BLOCKED`, `stage: output` | `completed` / `blocked_output` / `output_sensitive_data` |
| FP-29 | 7 | **FC-5** Outputfilterfehler (Absturz, Zeitlimit) | Antwort sperren, nicht wiederholen | ja | 503 `PRIVACY_UNAVAILABLE` | `completed` / `blocked_output` / `output_filter_failed` |
| FP-30 | 8 | `completed` nach Versand nicht schreibbar oder unklar (Audit A5, A6, T14) | gepufferte Antwort verwerfen, Alarm höchster Stufe | ja | Code offen | `egress_authorized` bleibt; später `reconciled` / `outcome_unknown` / `egress_without_completion` |
| FP-31 | 8 | `completed` ohne Versand nicht schreibbar (Audit A4) | Fehlerantwort ohne Inhalt, Alarm | nein | Code der ursprünglichen Ablehnung oder generisch (Audit OP-4) | `started` bleibt; später `reconciled` / `abandoned` / `start_without_completion` |
| FP-32 | beliebig | unerwartete Ausnahme im Pipeline-Code | Sperre (INV-02), kein Fail-open | nein vor FP-21, ja danach | Code offen | `completed` / `internal_error` / `internal_failure` |

Zuordnung der Fail-closed-Fälle aus §03: FC-1 → FP-12; FC-2 → FP-10, FP-11; FC-3 → FP-14; FC-4 → FP-18; FC-5 → FP-29; FC-6 → FP-07.

## 4. Nachweis: keine Providerverbindung vor erfolgreicher Policy-Prüfung

Regeln:

1. Der Provider-Adapter nimmt ausschliesslich ein Freigabeobjekt an, das nur der Egress-Recheck erzeugt (INV-01). Ohne Freigabeobjekt gibt es keinen Aufruf von Schritt 6.
2. Das Freigabeobjekt entsteht erst nach bestätigtem Commit von `egress_authorized` (INV-33, Audit Regel 20). Ein unklarer Commit zählt als Fehler (FP-21).
3. Namensauflösung, Verbindungspool und HTTP-Client liegen nur im Egress-Modul (INV-01, Port-Dokument 5.1). Keine Stufe vor Schritt 6 löst einen Hostnamen des Anbieters auf.
4. Jeder Fehler in den Schritten 1 bis 5 beendet die Anfrage mit einem Ergebnis-Typ des Orchestrators; eine unbekannte Ausnahme wird zur Sperre (INV-02).

Nachweis je Fehlerpfad:

| Fehlerpfade | Letzter erreichter Baustein | Freigabeobjekt vorhanden | Providerverbindung | Prüfung |
|---|---|---|---|---|
| FP-01 bis FP-05 | Ingress und Auth | nein | nein | T03, T06, T11 |
| FP-06 bis FP-08 | Schema | nein | nein | T07 |
| FP-09 bis FP-11 | Policy-Snapshot | nein | nein | T03, T07, T09 |
| FP-12 bis FP-17 | Regeln und Klassifizierer | nein | nein | T01, T02, T03, T16, T17, T18 |
| FP-18 bis FP-20 | Transformation und Egress-Recheck | nein | nein | T01, T02, T08 |
| FP-21 | Audit (`egress_authorized`) | nein | nein | T03 |
| FP-22 | Provider-Adapter vor Verbindungsaufbau | ja | nein | T07, T10 |
| FP-32 vor FP-21 | beliebig vor Schritt 6 | nein | nein | T-SEC-01 (Matrix Stufe × Fehlerart) |

Prüfkriterium für alle Zeilen mit «nein»: Der Fake Provider verzeichnet null Verbindungen und null Anfragen für die betroffene `request_id` (T03, T16). FP-23 und FP-24 öffnen einen Verbindungsversuch nach erfolgreicher Policy-Prüfung, senden aber keine Nutzdaten (Sendezustand `not_sent`).

## 5. Fehler nach dem Modellaufruf

Gilt für FP-25 bis FP-30 sowie FP-32 nach FP-21. Der Versand des transformierten Texts ist erfolgt oder möglich und lässt sich nicht rückgängig machen (§03 Fail closed).

1. **Antwort sperren.** Die gepufferte Antwort wird nicht ausgeliefert, nur im Arbeitsspeicher gehalten und verworfen. Kein Zwischenspeichern zur späteren Nachlieferung (Audit Regel 21).
2. **Keine Wiederholung durch das Gateway**, keine Ausweichroute, kein Wechsel von Anbieter, Modell oder Region (Fehlerkatalog R2, R4; T10).
3. **Ereignis dokumentieren.** `egress_authorized` belegt den Versandzeitpunkt. `completed` hält den Ausgang fest; fehlt es, schreibt der Abgleichsjob `reconciled` / `outcome_unknown` (FP-30).
4. **Alarm** bei FP-30 auf höchster Stufe, unabhängig von der Erreichbarkeit der Datenbank (Audit Regel 23).
5. **Kennzeichnung nach aussen.** `provider_dispatched: true` bei `stage: output` (Vorschlag API-ABW-02); `X-Privacy-Decision` trägt den Entscheid der Eingabeprüfung (api-vertrag 6.1).
6. **Meldungstext.** Der Standardtext von `POLICY_BLOCKED` («Es wurde nichts an einen KI-Anbieter gesendet») ist nach Schritt 6 falsch. Für FP-28 gilt der Text aus ÄV-FK-02 (offen, OP-FK-03).
7. **Abrechnung.** Bei FP-30 fehlt `usage_daily`, der Anbieter kann trotzdem verrechnen (Audit Regel 24). Wiederholt der Client nach 502, 504 oder 503 aus Schritt 7, droht Doppelabrechnung (Fehlerkatalog R5).
8. **Tokens einer verworfenen Antwort (Stand D1).** Hat der Anbieter geantwortet und das Gateway gibt die Antwort nicht weiter, zählen die vom Anbieter gemeldeten Tokens trotzdem in `usage_daily` und im Auditabschluss (`tokens_in`, `tokens_out`): bei FP-27 (zum Beispiel leere, gefilterte oder abgelehnte Antwort, im Adapter `ProviderError` mit `usage`), FP-28, FP-29, bei einer nach der Antwortprüfung leeren Antwort und bei einem unerwarteten Fehler danach. Gezählt wird nur, was der Anbieter in einer lesbaren Antwort seiner Art gemeldet hat (Plausibilitätsgrenzen wie bei einer gültigen Antwort). Ohne gelesene Antwort (Zeitlimit, Verbindungsabbruch, HTTP-Fehler, dessen Körper nie gelesen wird, und immer vor dem Versand) bleibt es bei 0 Tokens. Meldet der Anbieter keine gültigen Zahlen (fehlend, keine ganze Zahl, negativ, über der Plausibilitätsgrenze von 10 000 000, A-CAN-07), zählt der Adapter 0 Tokens, und die Antwort wird deswegen nicht abgewiesen (Adapter-Spezifikation OpenAI R11, Anthropic 6.4). Übergibt ein Adapter dem Datenpfad Zahlen eines falschen Typs oder ausserhalb von 0 bis 10 000 000 (Programmfehler, keiner der mitgelieferten Adapter kann das), weist der Datenpfad die Antwort ab (502 `PROVIDER_ERROR`, Grund `response_schema`); hängen solche Zahlen an einer Ablehnung des Adapters, zählt der Datenpfad 0 Tokens. Start, Abschluss und Nutzungszeile werden in beiden Fällen geschrieben. Gezählt werden nur Zahlen, nie Text.

Auditspur nach Versand (synthetisch, nur Metadaten):

| Fall | `started` | `egress_authorized` | `completed` | `reconciled` |
|---|---|---|---|---|
| FP-28 Antwort gesperrt | `received` | `egress_authorized` | `blocked_output` / `output_sensitive_data` | – |
| FP-29 Outputfilterfehler | `received` | `egress_authorized` | `blocked_output` / `output_filter_failed` | – |
| FP-30 Auditabschluss scheitert | `received` | `egress_authorized` | fehlt | `outcome_unknown` / `egress_without_completion` |

## 6. Variante `POST /api/v1/privacy/preview` (ohne Egress)

```mermaid
sequenceDiagram
  autonumber
  participant C as Client oder Webchat
  participant G as Ingress und Auth
  participant V as Schema
  participant PS as Policy-Snapshot
  participant D as Regeln und lokaler Klassifizierer
  participant PE as Policy Engine und Transformation
  participant AU as Audit
  C->>G: POST /api/v1/privacy/preview, Scope privacy:preview
  alt Bodylimit, Auth, Scope oder Limit verletzt
    G-->>C: 413, 401, 403 FORBIDDEN oder 429
  else angenommen
    G->>V: striktes Schema
    alt ungültig oder nicht unterstützte Eingabe
      V-->>C: 400 INVALID_REQUEST
    else gültig
      V->>PS: Policy der angegebenen Route laden
      alt Policy fehlt oder nicht ladbar
        PS-->>C: 403 POLICY_BLOCKED oder Code offen
      else geladen
        PS->>D: Analyse wie Schritt 4
        alt Detektor Timeout oder Ausfall
          D-->>C: 503 PRIVACY_UNAVAILABLE
        else Resultat liegt vor
          D->>PE: Entscheid und Transformation wie Schritt 5
          PE->>AU: Ereignis ohne Text, Name offen
          PE-->>C: 200 decision, category_counts, transformed_text nur ohne Sperre
        end
      end
    end
  end
  Note over C,AU: Kein Provider-Adapter, kein Egress-Port erreichbar (INV-12)
```

| Merkmal | Chat Completions | Preview |
|---|---|---|
| Schritte | 1 bis 8 | 1 bis 5, danach Antwort; 6 und 7 entfallen |
| Scope | `chat:invoke` | `privacy:preview` (API-ABW-04) |
| Sperre durch Policy | 403 `POLICY_BLOCKED` | 200 mit `decision: block`, ohne `transformed_text` (API-ABW-16, Vorschlag; W-7) |
| Fail closed FC-1 bis FC-4, FC-6 | wie Abschnitt 3 | gleiche Codes; FC-5 entfällt |
| Egress | nach `egress_authorized` | nie; Fake Provider erhält null Aufrufe (INV-12, T-SEC-02) |
| Persistenz | keine Inhalte | keine Inhalte, kein Text im Audit |
| Audit | `started`, `egress_authorized`, `completed` | in `audit-ereignisse.md` nicht definiert; api-vertrag nennt `preview.completed`, `preview.failed` (OP-LZ-05) |

## 7. Widersprüche zwischen den Quellen

| Nr. | Befund | Fundstellen | Korrekturvorschlag |
|---|---|---|---|
| W-1 | Ereignisnamen `request.started`, `request.completed`, `request.blocked`, `request.failed` gegenüber `started`, `egress_authorized`, `completed`, `reconciled` | api-vertrag Abschnitt 5; audit-ereignisse Abschnitt 2 | api-vertrag auf die Namen aus audit-ereignisse umstellen |
| W-2 | FP-13 und FP-18: HTTP 403 `POLICY_BLOCKED`, Auditstatus aber `privacy_unavailable` | Fehlerkatalog Abschnitt 3; api-vertrag 6.5; audit-ereignisse Abschnitt 4 | eine Zuordnung festlegen (OP-LZ-02) |
| W-3 | Auditstatus der Provider-Schicht `failed_pre_egress`, `failed_post_egress` mit eigenen `reason_code` gegenüber `provider_error`, `provider_timeout` mit vier Codes | Port-Dokument 5.2 Regel 3; audit-ereignisse Abschnitt 4 | eine Liste festlegen (OP-LZ-04) |
| W-4 | Ungültige Antwort, Toolcall: 502 / `provider_invalid_response` oder `blocked_output` / `output_schema_invalid`, `output_unsupported_type` | Fehlerkatalog; Port-Dokument; audit-ereignisse | Grenze ziehen: Adapter-Parsing → `provider_error`; Inhaltsprüfung → `blocked_output` (OP-LZ-04) |
| W-5 | «keine wirksame Policy» hat im Audit keinen eigenen Code; `policy_unavailable` steht unter `privacy_unavailable` | Fehlerkatalog `POLICY_BLOCKED`; audit-ereignisse Abschnitt 4 | eigenen Code oder Zuordnung zu `blocked_input` prüfen (OP-LZ-02) |
| W-6 | Reihenfolge Bodylimit vor Authentisierung (api-vertrag 6.5) lässt bei 413 keinen Mandanten zu, audit-ereignisse führt `payload_too_large` als Auditcode | api-vertrag 6.5; audit-ereignisse Abschnitt 4 | OP-LZ-07 |
| W-7 | Preview: Fehlerkatalog nennt Schritte 4 und 5 mit `POLICY_BLOCKED`, api-vertrag liefert 200 mit `decision: block` | Fehlerkatalog Abschnitt 3; API-ABW-16 | Fehlerkatalog um den Hinweis «Preview: Sperre ist ein Ergebnis, kein Fehler» ergänzen |

## 8. Annahmen

| Nr. | Annahme |
|---|---|
| AN-LZ-1 | ADR-013 Variante a (drei Ereignisse). |
| AN-LZ-2 | Nicht unterstützte Funktionen (FC-6) werden im Audit als `schema_invalid` geführt, weil die geschlossene Liste keinen eigenen Code hat. |
| AN-LZ-3 | Eine erneute Prüfung von Route und Vertrag in Schritt 6 (§02 «aktiv prüfen») scheitert nach `egress_authorized` und wird wie im Port-Dokument als 502 ohne Versand geführt. |
| AN-LZ-4 | Der Demo-Anbieter ohne Netzwerk (Charter §13, D1) durchläuft dieselben Schritte 6 bis 8 und dieselben Fehlerpfade. |

## 9. Auswirkungen auf das Backlog

- API-01, PRIV-02, ROUTE-01, PRIV-03, AUD-01: Testmatrix je Zeile FP-01 bis FP-32 mit Erwartung an Code, Auditspur und Fake-Provider-Zähler.
- API-04 (Meldungskatalog): Texte für die mit «Code offen» markierten Pfade erst nach Entscheid OP-LZ-01.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-LZ-01 | Fehlercode für FP-05, FP-11, FP-21, FP-30, FP-32 (entspricht OP-FK-02, Audit OP-3) | A: Zusatzcodes `INTERNAL_ERROR` 500 und `SERVICE_UNAVAILABLE` 503 annehmen (API-ABW-01). B: auf `PRIVACY_UNAVAILABLE` abbilden. | A; bei B erschiene ein Fehler nach Versand als wiederholbar. Entscheid Auftraggeber, da §06 erweitert wird. |
| OP-LZ-02 | Auditstatus für FP-10, FP-13, FP-18 (W-2, W-5) | A: `blocked_input` mit neuen Codes. B: `privacy_unavailable` beibehalten und HTTP auf 503 ändern. | A; HTTP 403 und Auditstatus beschreiben dann denselben Zustand. |
| OP-LZ-03 | Ereignisnamen vereinheitlichen (W-1) | A: Namen aus audit-ereignisse. B: Namen aus api-vertrag. | A; das Schema ist geprüft und geschlossen. |
| OP-LZ-04 | `reason_code` der Provider-Schicht und Grenze ungültige Antwort / Output-Sperre (W-3, W-4) | A: Liste aus audit-ereignisse um Codes des Port-Dokuments erweitern. B: Port-Dokument auf vier Codes reduzieren. | A mit Review nach INV-34; sonst fehlen Codes für FP-22 und FP-25. |
| OP-LZ-05 | Audit-Ereignisse für Preview | A: eigener `event_type` im Schema. B: nur Metrik. | A; api-vertrag 6.8 verlangt Audit jeder Abfrage. |
| OP-LZ-06 | `reason_code` für FC-6 und für Überlänge der Analyse (FP-07, FP-15) | A: `unsupported_feature`, `analysis_truncated` ergänzen. B: Annahme AN-LZ-2 beibehalten. | A; sonst ist FC-6 im Audit nicht von Syntaxfehlern trennbar. |
| OP-LZ-07 | Reihenfolge Bodylimit und Authentisierung (W-6) | A: Bodylimit zuerst, 413 ohne Audit. B: Header-Auth zuerst, 413 mit Audit. | B prüfen; Kosten des Header-Checks vor dem Lesen des Body sind gering, nicht gemessen. |
