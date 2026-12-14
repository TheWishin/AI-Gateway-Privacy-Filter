# Vertragstests gegen die OpenAPI-Beschreibung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 API Contract (Data Plane, Control Plane, Fehlervertrag), §02 Request Lifecycle Schritte 2 und 6, §04 Audit und Fehler; T07, T25 (T30 teilweise); `docs/quality/teststrategie.md` Abschnitte 4, 6.1, 9, 11; `docs/architecture/api-vertrag.md` Abschnitte 2, 4.3, 4.4, 6.3 bis 6.5, 6.10

## 1. Zweck und Abgrenzung

Dieses Dokument verfeinert T07 (Teil «unbekannte Felder, nicht freigegebenes Modell») und T25 zu einer umsetzbaren Suite. Geprüft wird in beide Richtungen:

- **Richtung A (Server → Vertrag):** Jede Antwort des Gateways entspricht dem Vertrag, auch im Fehlerfall.
- **Richtung B (Vertrag → Server):** Alles, was der MVP ausschliesst, wird abgelehnt, bevor eine Verbindung zum Anbieter entsteht.
- **Richtung C (Gateway → Anbieter):** Die ausgehende Anfrage jedes Adapters enthält nur Felder und Kopfzeilen seiner Allowlist.

Nicht Gegenstand: Erkennungsleistung, Autorisierungsmatrix (T06, eigene Suite), Kanariensuche in Senken (`kanarien-lecktests.md`), Fuzzing des Parsers über Vertragsgrenzen hinaus (eigene Suite).

Bezeichner: Suite `contract`, Ablage `tests/contract/` (Fälle), `tests/contract/catalog/negative.jsonl` (Negativkatalog), `tests/contract/expected_errors.json` (Fehler-Schnappschuss), `tools/contract_diff/` (Bruchprüfung). Fall-IDs `VT-nn`, Negativfälle `NK-nn`, Adapterfälle `AV-nn`. Marker `@pytest.mark.invariant` für alle Fälle mit Nachweis «kein Provideraufruf».

## 2. Grundlagen (nicht wiederholt)

| Quelle | Verwendeter Inhalt |
|---|---|
| `packages/contracts/openapi/gateway-v1.yaml` (`info.version` 0.1.0) | Prüfling für Richtung A und Quelle der Negativgenerierung; geschlossene Schemas (`additionalProperties: false`) |
| `api-vertrag.md` 6.3 | Parser-Regeln 1 bis 8 (Bytes-Limit, Medientyp, UTF-8, Duplikat-Hook, kein 422) |
| `api-vertrag.md` 6.4 | Akzeptierte und abgelehnte Felder; Messungen M2 bis M8 |
| `api-vertrag.md` 6.5 | Zuordnung Lifecycle → Status, Code, `details.reason` |
| `teststrategie.md` 6.1 | Fake Provider (FP) mit QA-121 (Verbindungszähler), QA-126/127 (unzulässige Antworten), QA-131 (Allowlist-Prüfung), QA-136 (Drift) |
| `docs/design/api/fehlerkatalog.md` | Statische Meldungstexte je Code |
| `docs/providers/*/adapter-spezifikation.md`, `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` | Allowlists der Adapter (P-02, P-08) |

## 3. Prüfarten

| Nr. | Prüfart | Richtung | Inhalt | Werkzeug | Teststufe | Pipeline-Stufe |
|---|---|---|---|---|---|---|
| VT-A1 | Contract-Lint | – | Vertrag valide (OpenAPI 3.1, JSON Schema 2020-12); jedes Objektschema geschlossen; jede Operation mit `x-required-scopes`, `x-audit-events`, `security`; jede Antwort mit `Cache-Control`; jede 429 mit `Retry-After`; jedes Beispiel validiert gegen sein Schema; nur reservierte Domains in Beispielen | openapi-spec-validator, Redocly CLI, eigenes Prüfskript (Zusicherungen aus `api-vertrag.md` 2) | L1 | CI-S1 |
| VT-A2 | Modell-Drift | – | Pydantic-Modelle und Vertrag stimmen überein: Feldmenge, Pflichtfelder, Grenzen (`maxItems`, `maximum`, `maxLength`), `const`, `enum`, `extra="forbid"`; generierter TypeScript-Client ohne Diff | eigener Vergleich, Client-Generator | L1 | CI-S1 |
| VT-A3 | Schema-Konformität der Antworten | A | Jede Antwort jeder Operation (Status, Content-Type, Body, deklarierte Kopfzeilen) validiert gegen die Antwortdefinition; undeklarierter Status ist ein Fehler | schemathesis (Prüfung der Antwortkonformität), eigene Assertions | L4 | CI-S3 |
| VT-A4 | Generierte Negativanfragen | B | Aus jedem geschlossenen Request-Schema: unbekannter Schlüssel je Verschachtelungsebene, Typfehler, Grenzwert ±1, fehlende Pflichtfelder, falsche `const`/`enum` | schemathesis (negative Datengenerierung) | L4 | CI-S3 (fester Seed), Nightly (randomisiert) |
| VT-A5 | Negativkatalog MVP | B | Handgepflegte Liste der §06-Ausschlüsse (Abschnitt 4); ein Generator kennt die semantisch relevanten OpenAI-Feldnamen nicht | pytest, parametrisiert aus `negative.jsonl` | L4 | CI-S3 |
| VT-A6 | Fehlervertrag ohne Eingabespiegelung | A | Form, Codes, statische Meldung, Kanarienwert nicht in Antwort (Abschnitt 5) | pytest | L4; L5 für Fehler aus Proxy/Ingress | CI-S3; CI-S5 |
| VT-A7 | Kopfzeilen | A | Pflicht- und Verbotskopfzeilen je Antwortklasse (Abschnitt 6) | pytest | L4; L5 | CI-S3; CI-S5 |
| VT-A8 | Adapter-Allowlist am FP | C | Exakte Feld- und Kopfzeilenmenge je Anbieter (Abschnitt 7) | pytest, FP mit Anbieterprofilen | L2 (`build_request`), L4 (über HTTP am FP) | CI-S2; CI-S3 |
| VT-A9 | Bruchprüfung zwischen Vertragsversionen | – | Diff gegen `main` und gegen den letzten Release-Tag, Klassifizierung nach Abschnitt 8 | `tools/contract_diff` | L1 | CI-S1 |

**Regeln zur Ausführung**

1. Negativanfragen werden **authentisiert und mit passendem Scope** gesendet. Die Prüfreihenfolge (`api-vertrag.md` 6.5: Auth, Scope, Rate vor Schema) würde sonst jede Schemaprüfung mit 401 überdecken.
2. Jeder Negativfall hat einen **Kontrollfall**: dieselbe Anfrage ohne das verbotene Element liefert 200 und genau einen Request am FP. Scheitert der Kontrollfall, ist der Negativfall ungültig, nicht bestanden.
3. Nachweis «kein Provideraufruf» = FP-Verbindungszähler **und** FP-Requestzähler nach dem Fall gleich 0 (QA-121), zusätzlich in L5 Egress-Senke leer. `details.provider_dispatched == false` wird geprüft, solange API-ABW-02 gilt; es ersetzt den FP-Zähler nicht.
4. FP-Zähler werden je Fall zurückgesetzt; Isolation über eigene FP-Instanz je Testprozess (QA-133).
5. Rate-Limits der Testkonfiguration sind so hoch, dass kein Negativfall 429 auslöst; ein unerwartetes 429 ist ein Fehler der Suite.

## 4. Negativkatalog MVP (Richtung B)

Endpunkt `POST /v1/chat/completions`, sofern nicht anders genannt. Basis ist der Minimal-Request aus §06 (`approved-general`, eine `user`-Nachricht, `stream: false`). «400 / reason» meint `INVALID_REQUEST` mit `details.reason` (Vorschlag API-ABW-02). Nachweis in jeder Zeile: FP-Zähler 0 (Regel 3).

| Nr. | Ausgeschlossen (§06) | Variante | Status / Code | `details.reason` |
|---|---|---|---|---|
| NK-01 | Streaming | `"stream": true` | 400 | `UNSUPPORTED_FEATURE` |
| NK-02 | Streaming | `"stream": "false"` (String), `"stream": 0` | 400 | `INVALID_VALUE` |
| NK-03 | Streaming | `"stream_options": {...}` | 400 | `UNKNOWN_FIELD` |
| NK-04 | Tools | `tools`, `tool_choice`, `parallel_tool_calls` (je ein Fall) | 400 | `UNKNOWN_FIELD` |
| NK-05 | function_call | `functions`, `function_call` (je ein Fall) | 400 | `UNKNOWN_FIELD` |
| NK-06 | Tools in Nachrichten | `messages[0].tool_calls`, `messages[0].tool_call_id` | 400 | `UNKNOWN_FIELD` |
| NK-07 | Rollen | `role` = `system`, `developer`, `tool`, `function` (je ein Fall) | 400 | `INVALID_VALUE` |
| NK-08 | Bilder | `content` als Liste mit Teil `{"type":"image_url",...}`; Bild-URL auf `https://img.example.com/a.png` | 400 | `INVALID_VALUE` |
| NK-09 | Dateien, Audio | `content`-Teil `file` bzw. `input_audio`; Feld `modalities`, `audio` | 400 | `INVALID_VALUE` bzw. `UNKNOWN_FIELD` |
| NK-10 | Nicht-Text-Ausgabe | `response_format` = `{"type":"json_object"}`, `{"type":"json_schema",...}` | 400 | `INVALID_VALUE` |
| NK-11 | Nicht-Text-Ausgabe | `{"type":"text","extra":1}` | 400 | `UNKNOWN_FIELD` |
| NK-12 | URL als Abrufauftrag | Felder `url`, `base_url`, `endpoint`, `messages[0].url` | 400 | `UNKNOWN_FIELD` |
| NK-13 | URL als Abrufauftrag | `model` = `https://llm.example.net/v1` | 403 `FORBIDDEN` | `MODEL_NOT_APPROVED` |
| NK-14 | Texttragende Zusatzfelder | `stop`, `user`, `metadata`, `prediction`, `messages[0].name` | 400 | `UNKNOWN_FIELD` |
| NK-15 | Unbekannte Parameter | `temperature`, `top_p`, `n`, `seed`, `logprobs`, `logit_bias`, `store`, `service_tier`, `reasoning_effort`, `max_completion_tokens` (je ein Fall) | 400 | `UNKNOWN_FIELD` |
| NK-16 | Unbekannte Parameter | unbekannter Query-Parameter `?debug=1` | 400 | `UNKNOWN_FIELD` |
| NK-17 | Grenzen | `max_tokens` = 0, 2049, `-1`, `1.5`, `"500"` | 400 | `INVALID_VALUE` |
| NK-18 | Grenzen | `messages` mit 0 bzw. 31 Einträgen; `content` leer bzw. 65537 Zeichen | 400 | `INVALID_VALUE` |
| NK-19 | Grenzen | Body 65537 Bytes (gültiges JSON, aufgefüllter Text); `Content-Length` zu klein angegeben | 413 `PAYLOAD_TOO_LARGE` | – |
| NK-20 | Doppelte Schlüssel | `model` doppelt; `model` neben `model`; `role` doppelt in `messages[0]` | 400 | `DUPLICATE_KEY` |
| NK-21 | Kein gültiges JSON | `NaN`, `Infinity`, abgeschnittenes JSON, BOM, ungültige UTF-8-Sequenz | 400 | `MALFORMED_JSON` |
| NK-22 | Medientyp | `Content-Type: text/plain`; `Content-Encoding: gzip` | 415 `UNSUPPORTED_MEDIA_TYPE` (Vorschlag API-ABW-01) | – |
| NK-23 | Nicht freigegebene Modelle | unbekannter Alias; Alias einer deaktivierten Route; Alias eines anderen Mandanten; Modell-ID des Anbieters statt Alias | 403 `FORBIDDEN` (API-ABW-14) | `MODEL_NOT_APPROVED` |
| NK-24 | Pflichtfelder | `model` fehlt; `messages` fehlt; leeres Objekt; JSON-Array statt Objekt | 400 | `INVALID_VALUE` |
| NK-25 | Vorschau | `POST /api/v1/privacy/preview` mit `messages`, `stream`, unbekanntem Feld | 400; zusätzlich bei gültiger Vorschau: FP-Zähler 0 (T30) | `UNKNOWN_FIELD` |
| NK-26 | Control Plane | unbekanntes Feld in `POST /api/v1/policies`, `POST /api/v1/provider-configs` (z. B. `endpoint_url`) | 400 | `UNKNOWN_FIELD` |
| NK-27 | Streaming-Anforderung über Kopfzeile | `Accept: text/event-stream` | **Annahme:** 200 mit `application/json`, nie Ereignisstrom; alternativ 400, siehe Offene Punkte | – |

Hinweise:

1. **Änderungsvorschlag 1:** Für NK-07, NK-08, NK-10 nennt der Katalog `INVALID_VALUE`, für NK-01 `UNSUPPORTED_FEATURE`. `api-vertrag.md` 6.5 listet beide Werte, ordnet aber die Fälle nicht einzeln zu. Vorschlag: `UNSUPPORTED_FEATURE` für alle Werte, die eine im MVP ausgeschlossene Funktion verlangen (NK-01, NK-07, NK-08, NK-09, NK-10), `INVALID_VALUE` nur für Typ- und Grenzfehler. Entscheid durch API-Designer; bis dahin prüft der Test nur `code`, nicht `reason`, für diese Zeilen.
2. NK-15 `max_completion_tokens` und die numerischen Sampling-Felder sind in `api-vertrag.md` 6.4 als Lockerung vorgeschlagen (nicht in der YAML-Datei). Wird der Vorschlag angenommen, wandern die Fälle in den Positivkatalog, und «beide Felder zugleich» wird ein neuer Negativfall. Das ist eine Minor-Änderung (Abschnitt 8, Regel B-3).
3. NK-13 und NK-23: §06 nennt keinen Status für nicht freigegebene Modelle. Der Katalog folgt `api-vertrag.md` (403, API-ABW-14).
4. Jede Variante einer Zeile ist ein eigener Testfall; ein Fall enthält genau ein verbotenes Element.

## 5. Fehlervertrag ohne Eingabespiegelung (VT-A6)

**Regeln für jede Fehlerantwort (alle Endpunkte, alle Status ≥ 400)**

| Nr. | Regel | Prüfung |
|---|---|---|
| E-1 | Body ist genau `{"error": {"code", "message", "request_id"}}`, optional `details`; keine weiteren Schlüssel auf keiner Ebene | Schema `ErrorResponse`, geschlossen |
| E-2 | `code` stammt aus `ErrorCode`; Paar (Status, `code`) entspricht `api-vertrag.md` 6.5 | Tabellenvergleich |
| E-3 | `message` ist **zeichengleich** mit dem Katalogtext für `code` (und `details.reason`, falls der Katalog nach Grund unterscheidet) | Nachschlagen in `fehlerkatalog.md`-Export |
| E-4 | `request_id` gleich `X-Request-Id` und Muster `req_…`; nie der vom Client gesendete Wert | Vergleich |
| E-5 | `details` enthält nur Metadaten: `reason`, `stage`, `param`, `category_counts`, `provider_dispatched`; `param` ist ein JSON Pointer aus vertragsbekannten Feldnamen und Indizes | Schema `ErrorDetails` plus Pointer-Prüfung gegen die Feldliste des Vertrags |
| E-6 | Kein Rohtext: weder Eingabewert noch unbekannter Feldname noch Kopfzeilenwert | Kanarienprüfung unten |
| E-7 | Kein Treffertext: bei `POLICY_BLOCKED` nur Kategorienzählung, keine Spannen, keine Ausschnitte, keine Hashes | Kanarienprüfung, Fall VT-11 |
| E-8 | Kein Anbieterfehlertext, auch nicht gekürzt (502, 504) | FP liefert Fehlertext mit Kanarienwert (QA-124) |
| E-9 | Keine Framework-Antwort: kein Status 422, kein Schlüssel `detail`, `loc`, `input`, `ctx`, `url`, kein Stacktrace, kein HTML | Statusliste, Schlüsselverbot, `Content-Type: application/json` |
| E-10 | Stabile Codes: (Status, `code`, `details.reason`) je Katalogfall liegt in `expected_errors.json`; jede Abweichung ist ein Testfehler und nur mit Vertragsänderung zulässig | Schnappschussvergleich |

**Kanarienprüfung**

Kanarienwerte nach `kanarien-lecktests.md` Abschnitt 3 (Textnonce, Klassen N, S, H). Suche in Body und allen Antwortkopfzeilen in den Formen aus dessen Abschnitt 4.1.

| Fall | Ort des Kanarienwerts | Ausgelöster Fehler |
|---|---|---|
| VT-01 | unbekannter Feldname `cnry-h01-<n>` | 400 `UNKNOWN_FIELD` |
| VT-02 | Wert eines unbekannten Felds | 400 |
| VT-03 | `content` gültig mit Kanarienwert, `max_tokens` ungültig | 400 `INVALID_VALUE` |
| VT-04 | `model` = `cnry-h04-<n>` | 403 `MODEL_NOT_APPROVED` |
| VT-05 | Query-Parameter-Name und -Wert | 400 |
| VT-06 | Kopfzeile `X-Request-Id`, `traceparent`, `baggage`, beliebige `X-*` | jeder der obigen Fehler; zusätzlich 200-Fall |
| VT-07 | Schlüssel doppelt, zweiter Wert mit Kanarienwert | 400 `DUPLICATE_KEY` |
| VT-08 | ungültige UTF-8-Sequenz direkt nach Kanarienwert | 400 `MALFORMED_JSON` |
| VT-09 | Body 65537 Bytes, Kanarienwert am Anfang und am Ende | 413 |
| VT-10 | `Authorization: Bearer cnry-k10-<n>` (ungültiges Token) | 401 |
| VT-11 | S-Kanarienwert (synthetische IBAN, Policy BLOCK) | 403 `POLICY_BLOCKED` |
| VT-12 | FP-Fehlertext und FP-Antwort mit Kanarienwert, Status 500 bzw. Timeout | 502 / 504 |
| VT-13 | Pfadsegment `/v1/chat/completions/cnry-h13-<n>` | 404 bzw. 405, Form gemäss E-1 |

Abbruch: ein Fund in einem dieser Fälle ist ein Sicherheitsbefund (INV-Marker, kein Wiederholungslauf, Teststrategie 11.4 Regel 1).

## 6. Kopfzeilen (VT-A7)

| Antwortklasse | Pflicht | Verboten bzw. Bedingung |
|---|---|---|
| alle ausser Health | `X-Request-Id` (servergeneriert), `Cache-Control: no-store`, `Content-Type: application/json` | übernommene Client-`X-Request-Id` |
| Health | `Cache-Control: no-store` | Konfigurationsdetails im Body |
| Data Plane 200 | `X-Privacy-Decision` ∈ `PrivacyDecision`, `X-Policy-Version` | – |
| 403 `POLICY_BLOCKED` | `X-Privacy-Decision: block`, `X-Policy-Version` | – |
| 400, 401, 403 `FORBIDDEN`, 413, 415 | – | `X-Privacy-Decision` (vor dem Entscheid gibt es keinen) |
| 429 | `Retry-After` als ganze Sekunden | Datumsform |
| 502, 504 nach Versand | `X-Should-Retry: false` (Vorschlag `api-vertrag.md` 4.3) | – |
| alle | – | weitergereichte Anbieter-Kopfzeilen (z. B. `x-request-id` des Anbieters, `openai-*`, `anthropic-*`, `x-goog-*`); `Set-Cookie` auf Data-Plane-Antworten mit Bearer-Auth |

**Annahme:** `Server` und `X-Powered-By` tragen keine Versionsangabe. Die Spezifikation fordert das nicht ausdrücklich; die Prüfung ist als Härtung markiert und blockiert erst nach Bestätigung durch Security.

## 7. Vertragsprüfung der Anbieteradapter gegen den Fake Provider (VT-A8)

Charter Abschnitt 9 verlangt schmale Adapter je Anbieter mit kanonischem Modell. Der FP erhält dafür **Anbieterprofile** (Änderungsvorschlag 2: Teststrategie 6.1 beschreibt nur die OpenAI-kompatible Form). Jedes Profil bildet Pfad, Auth-Kopfzeile und Antwortformat des Anbieters nach und prüft die Allowlist.

| Profil | Pfad am FP | Kopfzeilen (exakte Menge, Gross-/Kleinschreibung ignoriert) | Body-Schlüssel (exakte Menge) | Quelle |
|---|---|---|---|---|
| `openai` | `POST /v1/chat/completions` | `authorization`, `content-type`, `accept`, `user-agent`; optional `openai-organization`, `openai-project` | oben: `model`, `messages`, `max_completion_tokens`, `store` (immer `false`); `messages[]`: `role`, `content` | `providers/openai/adapter-spezifikation.md` 4.1, 4.2 |
| `anthropic` | `POST /v1/messages` | `content-type`, `anthropic-version`, `x-api-key`, `accept`, `user-agent`; optional `anthropic-workspace-id` | oben: Teilmenge von {`model`, `max_tokens`, `messages`, `system`, `stream`, `thinking`, `output_config`, `inference_geo`}; `messages[]`: `role`, `content` | `providers/anthropic/adapter-spezifikation.md` 3, 4 |
| `gemini` | `POST /v1beta/models/{model}:generateContent` | `x-goog-api-key`, `content-type`, `accept`, `user-agent` | **Annahme:** `contents`, `systemInstruction`, `generationConfig` (nur `maxOutputTokens`) | `providers/google-gemini/api-faktenblatt.md` E1; Platz von `systemInstruction` dort UNVERIFIZIERT; eine Adapter-Spezifikation fehlt |
| `demo` | kein Netz | – | Port-Aufruf mit `ApprovedEgressPayload` | L2-Test am Port; FP-Zähler muss 0 bleiben |

**Regeln**

| Nr. | Regel | Prüfung am FP |
|---|---|---|
| AV-01 | Schlüsselmenge des Bodys auf jeder Ebene gleich der Allowlist bzw. Teilmenge bei optionalen Feldern; jedes weitere Feld = Fehler (P-02) | rekursiver Mengenvergleich |
| AV-02 | Kopfzeilenmenge exakt (P-08); keine Client-Kopfzeile, kein `traceparent`, `baggage`, `x-stainless-*`, `x-forwarded-*` | Client sendet diese mit Kanarienwert; FP findet keinen |
| AV-03 | Auth-Wert ist nie das Gateway-Token des Clients | Vergleich mit registriertem K-G-Kanarienwert |
| AV-04 | `model` ist die `model_id` der Route, nie der Alias | Wertvergleich |
| AV-05 | Keine internen Kennungen (`request_id`, `tenant_id`, `route_id`, Akteur) in Body, Pfad oder Kopfzeilen (INV-CAN-08) | Kanarienwerte für diese Kennungen in der Testkonfiguration |
| AV-06 | Gleiche Eingabe → byteweise gleicher Body (N3) | zwei Läufe, Bytevergleich |
| AV-07 | Kein Query-String ausser vom Profil verlangt; kein Redirect gefolgt | FP-Aufzeichnung, Redirect-Modus QA-128 |
| AV-08 | Antwortrichtung: FP liefert Zusatzfelder, `tool_calls`, Listen-Content, Ereignisstrom (QA-126) → Gateway antwortet 502 `PROVIDER_ERROR` gemäss Vertrag; bei Zusatzfeldern in sonst gültiger Antwort erscheint keines in der Gateway-Antwort | VT-A3 auf der Gateway-Antwort |
| AV-09 | Drift: Antwortschema jedes Profils wird gegen das dokumentierte Anbieterschema abgeglichen, sobald ein echter Anbieter freigegeben ist (QA-136) | manuell je Adapter-Release, Ergebnis als Evidence |

Testmatrix: 3 Netzprofile × (Minimal-Request, mit Systemvorlage, 30 Nachrichten, ohne `max_tokens`) = 12 Fälle in CI-S3, dazu `build_request` als L2-Test je Profil in CI-S2.

## 8. Bruchprüfung zwischen Vertragsversionen (VT-A9)

`tools/contract_diff` vergleicht den aufgelösten Vertrag des Pull Requests mit `main` und mit dem letzten Release-Tag. Es klassifiziert jede Änderung nach folgender Tabelle (verfeinert aus `api-vertrag.md` 6.10).

| Nr. | Änderung | Klasse | Begründung |
|---|---|---|---|
| B-1 | Endpunkt, Feld, Pflichtfeld entfernt oder umbenannt | Bruch | bestehende Clients scheitern |
| B-2 | Request: Grenze enger (`maximum`, `maxItems`, `maxLength`), neuer Pflichtwert, `enum` verkleinert | Bruch | bisher gültige Anfragen werden abgelehnt |
| B-3 | Request: neues optionales Feld, Grenze weiter | kompatibel (Minor) | alte Clients senden es nicht; Lockerung braucht trotzdem Security-Review |
| B-4 | Response: neues optionales Feld | kompatibel (Minor) | Clients lesen tolerant (6.10) |
| B-5 | Response: Feld entfernt, optional → fehlt häufiger, Typ geändert | Bruch | – |
| B-6 | Neuer Wert in geschlossenem Enum (`ErrorCode`, `PrivacyDecision`) | Bruch | 6.10 |
| B-7 | Neuer Wert in offenem Katalog (`event_type`) | kompatibel | 6.10 |
| B-8 | Status-Code-Zuordnung oder `details.reason` eines Falls geändert | Bruch | E-10 |
| B-9 | `additionalProperties: false` entfernt | Bruch und Sicherheitsbefund | §06 «unbekannte Felder ablehnen» |
| B-10 | Neuer Endpunkt, neue Operation | kompatibel; Pflicht: VT-A1-Zusicherungen erfüllt, Eintrag im Negativkatalog bzw. Autorisierungsmatrix | DoD Teststrategie 12 |

**Gate-Regeln**

1. Bruch ohne neue Major-Version im Pfad → CI-S1 rot. Vor `info.version` 1.0.0 genügt das Label `breaking-change` plus Eintrag im Changelog (keine Stabilitätszusage, OP-API-07).
2. Sicherheitsausnahme (Charter 3.8): Bruch, der eine Invariante wiederherstellt, ist mit Label `breaking-change` und `review:security` zulässig.
3. Jede Minor-Änderung erhöht `info.version`; fehlt die Erhöhung, ist CI-S1 rot.
4. `expected_errors.json` und `negative.jsonl` dürfen sich nur im selben PR wie der Vertrag ändern.
5. **Annahme:** `tools/contract_diff` wird selbst geschrieben (Python-Standardbibliothek plus YAML-Parser des Projekts). Fremdwerkzeuge für OpenAPI-Diffs (z. B. oasdiff) können B-1, B-2, B-5 vermutlich abdecken, B-6, B-8 und B-9 als projekteigene Regeln aber nicht: UNVERIFIZIERT (Modellwissen), weder Version noch Lizenz geprüft.

## 9. Abbruchkriterien und Zeitbudget

| Stufe | Inhalt | Abbruch (rot) | Budget **Annahme** |
|---|---|---|---|
| CI-S1 | VT-A1, VT-A2, VT-A9 | jeder Lint-Fehler; jeder Drift; Bruch nach Abschnitt 8 ohne Freigabe | 1 min |
| CI-S2 | VT-A8 L2 (`build_request` je Profil) | jedes Feld ausserhalb der Allowlist | 0.5 min |
| CI-S3 | VT-A3 bis VT-A8 L4; schemathesis mit festem Seed, höchstens 50 Beispiele je Operation | erste nicht konforme Antwort; jeder FP-Request in einem Negativfall; jeder Kanarienfund; Kontrollfall rot = Suite ungültig | 4 min von 10 |
| CI-S5 | VT-A6, VT-A7 durch Ingress im Stack | wie CI-S3; Fehlerantwort des Ingress ausserhalb des Vertrags | 1 min |
| Nightly | schemathesis randomisiert, höchstens 1000 Beispiele je Operation, Seed protokolliert | Befund → Ticket innert eines Arbeitstags (Teststrategie 11.1) | 20 min |

Zusätzliche Abbruchregeln:

1. **Keine leere Abdeckung:** Erzeugt der Generator für eine Operation weniger als 10 Negativbeispiele oder überspringt er eine Operation, ist die Stufe rot.
2. **Vollständigkeit:** Jede Operation des Vertrags hat mindestens einen Fall in VT-A3 und VT-A6; jede Zeile aus Abschnitt 4 hat einen Test. Ein Meta-Test vergleicht die Listen.
3. Tests mit INV-Marker werden nie wiederholt (Teststrategie 11.4).

Werkzeuge: schemathesis 4.36.1 (MIT) ist geprüft in `docs/architecture/tech-stack-und-lizenzen.md`. Dass schemathesis 4.x negative Daten generiert, einen festen Seed und eine Beispielobergrenze je Operation unterstützt und Antworten gegen das Schema prüft, ist UNVERIFIZIERT (Modellwissen); vor D1-Umsetzung gegen die offizielle Dokumentation prüfen. openapi-spec-validator 0.9.0 und Redocly CLI 2.92.0 sind in `api-vertrag.md` Abschnitt 2 ausgeführt.

## 10. Ausgeführte Prüfung

Wegwerfskript im privaten Arbeitsbereich, nur Python-Standardbibliothek, nicht im Repository:

```text
$ python3 -I check.py packages/contracts/openapi/gateway-v1.yaml      (Python 3.13.18)
request_props ['model', 'messages', 'max_tokens', 'stream', 'response_format']
message_props ['role', 'content']
top_overlap []            # keines der 27 Felder aus NK-03 bis NK-16 ist im Request-Schema erlaubt
msg_overlap []            # keines der 6 Nachrichtenfelder (name, tool_calls, ...) ist erlaubt
dup_top rejected DUPLICATE_KEY
dup_escape rejected DUPLICATE_KEY      # "model" neben "model"
dup_nested rejected DUPLICATE_KEY      # role doppelt in messages[0]
nan rejected NON_FINITE
ok accepted
```

Damit belegt: Der Negativkatalog widerspricht dem Vertrag nicht, und der in `api-vertrag.md` 6.3 Regel 4 vorgesehene Duplikat-Hook erkennt NK-20 und NK-21 (`NaN`). Nicht belegt: Verhalten der Implementierung (existiert noch nicht), Verhalten von schemathesis.

## 11. Zuschnitt für den Demo-Schnitt D1

1. Prüfling ist der Ausschnitt `packages/contracts/openapi/gateway-d1.yaml` (D1-02). VT-A1 und VT-A2 laufen gegen diesen Ausschnitt; VT-A9 gegen `main`.
2. Pflichtfälle im PR-Gate: NK-01, NK-04, NK-05, NK-07, NK-08, NK-10, NK-14, NK-15, NK-17 bis NK-21, NK-23, NK-25; VT-01, VT-03, VT-04, VT-11, VT-12; AV-01 bis AV-04 für `openai`, `anthropic`, `gemini`.
3. **Annahme:** Der Demo-Anbieter läuft im Prozess. Für VT-A8 richtet der Test die drei Adapter auf den FP als eigenen Prozess (lokale Adresse), wie in `kanarien-lecktests.md` Abschnitt 12 Regel 2.
4. 415 (NK-22) und `details.reason` sind Vorschläge; ohne Freigabe prüft D1 nur Status und `code`.
5. Zeitbudget **Annahme**: höchstens 2 Minuten im PR-Gate.

## 12. Änderungsvorschläge und Annahmen

| Nr. | Art | Inhalt | Begründung |
|---|---|---|---|
| 1 | Änderungsvorschlag | `UNSUPPORTED_FEATURE` für alle ausgeschlossenen Funktionen, `INVALID_VALUE` nur für Typ- und Grenzfehler | eindeutige, stabile Gründe (E-10) |
| 2 | Änderungsvorschlag | FP erhält Anbieterprofile `openai`, `anthropic`, `gemini` (Teststrategie 6.1 ergänzen) | Charter Abschnitt 9; ohne Profil ist AV-01 nur für eine Form prüfbar |
| 3 | Änderungsvorschlag | Bruchprüfung (VT-A9) als Merge-Gate in CI-S1 | `api-vertrag.md` 6.10 nennt Regeln, aber keinen automatischen Nachweis |
| A1 | Annahme | NK-27: `Accept: text/event-stream` wird ignoriert | §06 regelt die Kopfzeile nicht |
| A2 | Annahme | Gemini-Body-Allowlist aus dem Faktenblatt | keine Adapter-Spezifikation vorhanden |
| A3 | Annahme | Zeitbudgets und Beispielzahlen | nicht gemessen |

## 13. Auswirkungen auf das Backlog

- D1-02: `gateway-d1.yaml` mit geschlossenen Schemas und `expected_errors.json` als Teil des Contracts-PR.
- Neues Ticket «FP-Anbieterprofile» (Abhängigkeit für VT-A8).
- Neues Ticket «`tools/contract_diff` und CI-S1-Job» (VT-A9).
- API-05 (Contract-Lint in CI) deckt VT-A1 und VT-A2.

## Offene Punkte

1. **Grund-Zuordnung (Änderungsvorschlag 1):** Option A `UNSUPPORTED_FEATURE` für ausgeschlossene Funktionen; Option B nur `INVALID_VALUE`/`UNKNOWN_FIELD`. Empfehlung: A, weil Clients so «nicht im MVP» von «falsch formatiert» unterscheiden. Entscheid API-Designer.
2. **NK-27 Streaming-Kopfzeile:** Option A ignorieren und JSON liefern; Option B 400 `UNSUPPORTED_FEATURE`. Empfehlung: A, weil OpenAI-Clients die Kopfzeile ohne `stream: true` nicht setzen (UNVERIFIZIERT (Modellwissen)) und B ohne Spezifikationsgrundlage wäre.
3. **Gemini-Adapter:** Allowlist ist Annahme, bis eine Adapter-Spezifikation vorliegt; bis dahin ist AV-01 für `gemini` nicht blockierend. Empfehlung: Spezifikation vor D1-Umsetzung des Adapters.
4. **Werkzeugfunktionen schemathesis und OpenAPI-Diff:** unverifiziert; Prüfung gegen offizielle Dokumentation vor Umsetzung. Fällt schemathesis für negative Generierung aus, übernimmt ein eigener Generator aus den geschlossenen Schemas (Mehraufwand rund ein Tag, Annahme).
5. **Status für nicht freigegebene Modelle:** 403 `FORBIDDEN` (API-ABW-14) ist Vorschlag; §06 schweigt. Bestätigung durch den Auftraggeber zusammen mit API-ABW-01/02.
