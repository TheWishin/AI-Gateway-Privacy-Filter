# OpenAI-Kompatibilität: Verhalten bei nicht unterstützten Parametern

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Data Plane und Fehlervertrag, §02 Request Lifecycle Schritt 2 und 4, §03 Output; P06; API-ABW-02, -09, -15, -29; OP-API-01

## 1. Zweck und Grundlage

Diese Notiz legt fest, wie `POST /v1/chat/completions` auf Felder reagiert, die OpenAI-kompatible Clients senden, der MVP aber nicht unterstützt. Leitsatz aus §06: ablehnen statt ignorieren, keine vollständige Kompatibilität behaupten.

| Grundlage | Verwendung hier |
|---|---|
| `docs/architecture/api-vertrag.md` | Abschnitt 6.3 (Durchsetzung, `param`-Regel), 6.4 (Kompatibilitätsgrenzen, Messungen M1 bis M8), 6.7 (Retry-Hinweise). Wird nicht wiederholt, nur referenziert. |
| `packages/contracts/openapi/gateway-v1.yaml` | Schemas `ChatCompletionRequest`, `ChatMessage`, `ResponseFormatText`, `ErrorDetails`, `ErrorReason`. Gehört einem anderen Team und bleibt unverändert; Wünsche stehen in Abschnitt 6. |
| `docs/design/api/chat-completions.md` | Grenzfälle G1 bis G9, Vorschlag ÄV-CC-02 zur Zuordnung von `reason`. |
| `docs/design/api/fehlerkatalog.md` | Meldungstext für `INVALID_REQUEST` (4.1). |
| `docs/design/api/examples/unsupported-parameters.json` | 20 Anfrage-Antwort-Paare `OC-EX-01` bis `OC-EX-20` zu dieser Notiz. |

Herkunftsangaben: `§nn` = Spezifikation, `V` = Vorschlag im OpenAPI-Entwurf (`x-spec-status: proposed`), `ÄV-OC-nn` = Änderungsvorschlag dieser Notiz, `M1` bis `M8` = Messungen in `api-vertrag.md` 6.3/6.4, `Q1` = Referenz der OpenAI-Schnittstelle «Create chat completion», https://developers.openai.com/api/reference/resources/chat, abgerufen am 15.12.2026 (nur für die Existenz von Feldern, nicht für SDK-Verhalten). Aussagen über Fremd-SDKs stammen nur aus M1 bis M8; alles andere ist als «UNVERIFIZIERT (Modellwissen)» markiert. Nichts davon ist implementiert.

## 2. Grundregeln

1. Das Anfrageschema ist geschlossen (§06, `additionalProperties: false` auf jeder Ebene). Jedes Feld ausserhalb des Vertrags führt zu 400 `INVALID_REQUEST`. Es gibt keinen Modus, der Felder still verwirft.
2. Ein Feld gilt als gesendet, sobald sein Schlüssel vorhanden ist, auch mit Wert `null`, leerem Objekt oder leerer Liste (ÄV-OC-04).
3. Abgelehnt wird im Schemaschritt, also nach Authentisierung, Scope und Rate-Limit und vor Modellfreigabe und jeder Erkennung (Reihenfolge nach `chat-completions.md` 6, Regel 5): kein Anbieterkontakt, kein `X-Privacy-Decision`, kein `X-Policy-Version`, `details.provider_dispatched: false` (V, API-ABW-02).
4. Die Antwort enthält weder Werte der Anfrage noch unbekannte Feldnamen. `details.param` ist ein JSON Pointer aus vertragsbekannten Namen und Array-Indizes; bei unbekanntem Feld zeigt er auf das umschliessende Objekt (`api-vertrag.md` 6.3 Regel 6). Für die oberste Ebene ist das der leere Pointer `""`.
5. Je Antwort wird genau ein Verstoss gemeldet. Welcher, regelt die Präzedenz in ÄV-OC-02 (heute nicht festgelegt).
6. HTTP-Header ausserhalb des Vertrags (`OpenAI-Organization`, `OpenAI-Project`, `x-stainless-*`, `User-Agent`) werden ignoriert, nicht weitergeleitet und nicht protokolliert (`api-vertrag.md` 6.3 Regel 7, 6.4 Folgerung 6). Die Ablehnungsregel gilt für den Body und für Query-Parameter.
7. Die Provider-Payload wird aus dem validierten Modell neu aufgebaut (§02 Schritt 6). Selbst ein Parserfehler am Ingress kann kein abgelehntes Feld zum Anbieter bringen.

## 3. Kompatibilitätsmatrix

Spalten: Entscheid `unterstützt` / `abgelehnt` / `abgelehnt, Vorschlag` (heute abgelehnt, Zulassung vorgeschlagen). Fehlercode ist bei jeder Ablehnung 400 `INVALID_REQUEST`; angegeben ist `details.reason` heute und, wo abweichend, nach ÄV-OC-01. «Beispiel» verweist auf `examples/unsupported-parameters.json`.

| Nr. | Parameter oder Inhaltsform | Entscheid | `reason` heute → mit ÄV-OC-01 | Begründung (Spezifikationsbezug) | Beispiel |
|---|---|---|---|---|---|
| K01 | `model` (Alias) | unterstützt | – | §06; Alias, nie Modell-ID des Anbieters | – |
| K02 | `messages` (1 bis 30) | unterstützt | – | §06 Startlimit 30 | – |
| K03 | `messages[].role` = `user`, `assistant` | unterstützt | – | §06 «Nur user/assistant-Nachrichten» | – |
| K04 | `messages[].content` als String | unterstützt | – | §06 Text-Schnittstelle; URLs bleiben Text und werden nie abgerufen | – |
| K05 | `max_tokens` (1 bis 2048) | unterstützt | – | §06 «max_tokens ≤ 2048» | – |
| K06 | `stream: false` | unterstützt | – | §06 «`stream: false`»; M7: LangChain sendet es immer | – |
| K07 | `response_format: {"type": "text"}` | unterstützt | – | §06 «response_format ausser Text … ablehnen» | – |
| K08 | `role: system` | abgelehnt | `UNSUPPORTED_FEATURE` (Annahme ÄV-CC-02) | §06 «kein clientseitiger system/developer-Role im MVP»; Ersatz ist die serverseitige Systemvorlage | OC-EX-01 |
| K09 | `role: developer` | abgelehnt | `UNSUPPORTED_FEATURE` (Annahme) | wie K08 | OC-EX-02 |
| K10 | `role: tool`, `role: function`, `tool_call_id` | abgelehnt | `UNSUPPORTED_FEATURE` (Annahme) | §06 tools, function_call; P06 keine Tool-Aufrufe | OC-EX-03 |
| K11 | `tools`, `tool_choice`, `parallel_tool_calls` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 «tools … ablehnen»; P06; §04 Schutzgut Excessive Agency | OC-EX-04, OC-EX-20 |
| K12 | `functions`, `function_call` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 nennt function_call ausdrücklich | OC-EX-05 |
| K13 | `messages[].tool_calls`, `messages[].function_call` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | wie K11; §03 Output «Toolcalls … blockieren» | OC-EX-06 |
| K14 | `stream: true` | abgelehnt | `UNSUPPORTED_FEATURE` | §06; §02 Schritt 7 vollständige Antwort puffern; §03 «Niemals ungeprüfte Antwortteile streamen» | OC-EX-07 |
| K15 | `stream_options` (auch bei `stream: false`) | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 «unbekannte Parameter ablehnen» | OC-EX-08 |
| K16 | `content` als Content-Part-Array, auch nur mit Text-Parts | abgelehnt | `UNSUPPORTED_FEATURE` (Annahme) | V API-ABW-15: Parts würden Nicht-Text-Typen öffnen | OC-EX-09 |
| K17 | Bild-Part (`image_url`) | abgelehnt | `UNSUPPORTED_FEATURE` (Annahme) | §06 «URLs als Abrufauftrag, Bilder … ablehnen» | OC-EX-10 |
| K18 | Datei-Part (`file`) | abgelehnt | `UNSUPPORTED_FEATURE` (Annahme) | §06 «Dateien … ablehnen»; Charter 3.6 | OC-EX-11 |
| K19 | Audio (`input_audio`-Part, `audio`, `modalities`) | abgelehnt | Part: `UNSUPPORTED_FEATURE`; Felder: `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 nur Text; `api-vertrag.md` 6.4 Gruppe Nicht-Text | wie OC-EX-10 |
| K20 | `response_format` mit `json_object` oder `json_schema` | abgelehnt | `UNSUPPORTED_FEATURE` | §06 «response_format ausser Text … ablehnen» | OC-EX-12 |
| K21 | `max_completion_tokens` | abgelehnt, Vorschlag | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 «unbekannte Parameter ablehnen»; Vorschlag Alias zu `max_tokens` (API-ABW-29, M8) | OC-EX-13 |
| K22 | `temperature` | abgelehnt, Vorschlag | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06; Vorschlag 0 bis 2 zulassen, nicht texttragend (API-ABW-29) | OC-EX-14 |
| K23 | `top_p` | abgelehnt, Vorschlag | wie K22 | wie K22, Bereich 0 bis 1 | OC-EX-14 |
| K24 | `n` | abgelehnt, Vorschlag nur `1` | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE`; mit API-ABW-29 bei `n ≠ 1`: `INVALID_VALUE` | §06; Antwort hat genau eine `choice` (`chat-completions.md` 4) | OC-EX-15 |
| K25 | `stop` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | texttragend, müsste geprüft werden (§02 Schritt 4) | wie OC-EX-16 |
| K26 | `user`, `metadata`, `safety_identifier`, `prompt_cache_key` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | texttragend (§02 Schritt 4); Zuordnung erfolgt über Gateway-Token und Serviceidentität (§06). `safety_identifier` und `prompt_cache_key` laut Q1 Nachfolger des veralteten `user` | OC-EX-16 |
| K27 | `messages[].name` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | texttragend; würde Namen am Erkennungsschritt vorbeiführen | OC-EX-17 |
| K28 | `prediction` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | texttragend (`api-vertrag.md` 6.4) | wie OC-EX-16 |
| K29 | `seed`, `presence_penalty`, `frequency_penalty`, `logit_bias` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 «unbekannte Parameter ablehnen»; kein Pilotbedarf belegt | wie OC-EX-14 |
| K30 | `logprobs`, `top_logprobs` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06; Antwort gibt nie `logprobs` aus (`api-vertrag.md` 6.4 Folgerung 7). `top_logprobs` laut Q1 vorhanden (nur zusammen mit `logprobs: true`), nicht in M1 bis M8 | wie OC-EX-14 |
| K31 | `store`, `service_tier`, `reasoning_effort` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06; `store` widerspräche zudem «kein persistenter Prompt-/Antwortspeicher» beim Anbieter | wie OC-EX-14 |
| K32 | `web_search_options` | abgelehnt | `UNKNOWN_FIELD` → `UNSUPPORTED_FEATURE` | §06 «URLs als Abrufauftrag … ablehnen»; P06, §04 SSRF/Exfiltration. Feld laut Q1 vorhanden | OC-EX-18 |
| K33 | Feld ausserhalb jedes Registers (z. B. `x_trace_label`) | abgelehnt | `UNKNOWN_FIELD` (bleibt) | §06 «unbekannte Parameter ablehnen» | OC-EX-19 |
| K34 | Nicht unterstütztes Feld mit Wert `null` | abgelehnt | wie das Feld selbst | Regel 2.2, ÄV-OC-04 | OC-EX-20 |
| K35 | Doppelter JSON-Schlüssel, `NaN`, ungültiges UTF-8 | abgelehnt | `DUPLICATE_KEY` bzw. `MALFORMED_JSON` | §06; Durchsetzung in `api-vertrag.md` 6.3 | keines hier (gültiges JSON kann Duplikate nicht abbilden); Muster `body_raw` in `privacy-preview.json`, PV-E03 |
| K36 | Header `OpenAI-Organization`, `OpenAI-Project`, `x-stainless-*` | ignoriert | – | `api-vertrag.md` 6.3 Regel 7; M2 | – |

Zählung: 7 unterstützte Formen, 28 abgelehnte (davon 4 mit Zulassungsvorschlag), 1 ignorierte Headergruppe.

## 4. Beispiele

Datei `examples/unsupported-parameters.json`, 20 Paare. Jedes Paar enthält Anfrage, erwartete Antwort nach heutigem OpenAPI-Entwurf und, wo abweichend, das Feld `details_with_proposal_av_oc_01`.

| Gruppe | Matrixzeilen | Beispiele |
|---|---|---|
| G-ROLLE | K08 bis K10 | OC-EX-01, -02, -03 |
| G-WERKZEUG | K11 bis K13 | OC-EX-04, -05, -06 |
| G-STREAM | K14, K15 | OC-EX-07, -08 |
| G-NICHTTEXT | K16 bis K19 | OC-EX-09, -10, -11 |
| G-FORMAT | K20 | OC-EX-12 |
| G-AUSGABELIMIT | K21 | OC-EX-13 |
| G-SAMPLING | K22 bis K24, K29 bis K31 | OC-EX-14, -15 |
| G-TEXTFELD | K25 bis K28 | OC-EX-16, -17 |
| G-ABRUF | K32 | OC-EX-18 |
| G-UNBEKANNT | K33 | OC-EX-19 |
| G-NULL | K34 | OC-EX-20 |

Regeln für die Beispiele:

1. Alle Antworten: 400, `Cache-Control: no-store`, `X-Request-Id` gleich `error.request_id`, kein Entscheid-Header, `provider_dispatched: false`.
2. Meldungstext wörtlich aus `fehlerkatalog.md` 4.1. `CC-RES-07` in `chat-completions-responses.json` verwendet noch den Kurztext «Ungültige Anfrage.» (siehe Offene Punkte).
3. Token nur als `<gateway-token>`. Namen erfunden, keine E-Mail-Adressen, keine Kennnummern, keine Schlüsselformate.
4. `reason`-Werte mit dem Vermerk «Annahme» in der Matrix hängen an ÄV-CC-02 und ÄV-OC-02.

### 4.1 Prüfung

Ausgeführt am 15.12.2026 im Verzeichnis `docs/design/api/`, nur Python-Standardbibliothek:

```
$ python3 -m json.tool examples/unsupported-parameters.json > /dev/null && echo "unsupported-parameters: OK"
unsupported-parameters: OK
```

Zusätzliche Konsistenzprüfung (Wegwerfskript, nicht im Repo, ohne Befund):

| Prüfung | Ergebnis |
|---|---|
| Doppelte Schlüssel auf jeder Ebene (`object_pairs_hook`) | keine |
| IDs eindeutig | 20 Beispiele, 11 Gruppen |
| Status 400, Code `INVALID_REQUEST`, `request_id` gleich `X-Request-Id`, Muster `^req_[A-Za-z0-9]{1,40}$` | erfüllt |
| Kein `X-Privacy-Decision`, `provider_dispatched` immer `false` | erfüllt |
| `param` (heute und Vorschlag) passt auf das Muster `^(/[a-z0-9_]+)*$` aus `ErrorDetails` | erfüllt |
| Kein String-Wert der Anfrage (länger als 3 Zeichen, ohne Rollen- und Typkonstanten) in der Antwort | 0 Treffer |
| E-Mail-Adressen in der Datei | keine |
| Letzte Nachricht jeder Anfrage hat `role: user` (API-ABW-15, G8), damit nur der beabsichtigte Verstoss vorliegt | erfüllt |
| `param` heute enthält nur vertragsbekannte Namen (`api-vertrag.md` 6.3 Regel 6) | erfüllt |

Unabhängige Nachprüfung im Review (15.12.2026, gleicher Befehl, eigenes Wegwerfskript mit denselben Prüfungen): `unsupported-parameters: OK`, 20 Beispiele, 20 eindeutige IDs, 11 Gruppen, keine Abweichung.

Nicht geprüft: Validierung gegen die Schemas der OpenAPI-Datei (JSON-Schema-Validator wäre ein Fremdpaket). Die Beispiele wurden von Hand gegen `ChatCompletionRequest` und `ErrorResponse` gelesen.

## 5. Was Integratoren umstellen müssen

Gilt für Anwendungen, die bisher direkt einen OpenAI-kompatiblen Endpunkt aufrufen und auf das Gateway umgestellt werden.

1. **Basis-URL und Schlüssel:** Basis-URL auf das Gateway setzen, als Schlüssel das Gateway-Token verwenden. Ein Schlüssel des Anbieters gehört nie in den Client (§06).
2. **Modellname:** Nur Aliase aus `GET /v1/models` verwenden, nie die Modell-ID des Anbieters (§06).
3. **Systemnachrichten entfernen:** Nachrichten mit `role: system` oder `developer` werden abgelehnt (K08, K09). Feste Anweisungen hinterlegt die Administration als serverseitige Systemvorlage der Route (§06). Nach `api-vertrag.md` 6.4 Folgerung 2 sendet praktisch jede bestehende Integration eine Systemnachricht; gemessen ist das nur für LangChain, das eine übergebene Systemnachricht als `role: "system"` sendet (M8). Wer Anweisungen in die erste `user`-Nachricht verschiebt, muss wissen: Der Text wird wie jeder andere geprüft und gegebenenfalls transformiert, und der Anbieter behandelt ihn als Nutzertext.
4. **Ausgabelimit über `max_tokens`:** Nur `max_tokens` (1 bis 2048) ist zulässig. `max_completion_tokens` wird heute abgelehnt (K21). LangChain sendet bei gesetztem Limit `max_completion_tokens` (M8). Bis zum Entscheid über API-ABW-29 im Client kein Limit setzen; dann gilt der Standardwert der Route. Ob und wie sich ein bestimmter Client auf `max_tokens` umstellen lässt: UNVERIFIZIERT (Modellwissen), je Client prüfen.
5. **Automatische Wiederholungen abschalten oder bewusst begrenzen:** Das offizielle Python-SDK wiederholt standardmässig zweimal bei 5xx (M5), das Node-SDK nach Quelltext gleich (M6). Das Gateway setzt nach Anbieterversand `X-Should-Retry: false` (V, API-ABW-09); beide SDKs beachten den Header (M5, M6). Andere Clients: UNVERIFIZIERT. Empfehlung: Wiederholungen im Client abschalten und nur wiederholen, wenn `details.provider_dispatched` `false` ist. Sonst sind doppelte Übermittlung und Doppelabrechnung möglich (§06, `api-vertrag.md` 6.7).
6. **400 nicht wiederholen:** Eine Ablehnung ändert sich bei gleicher Anfrage nicht. `details.reason` und `details.param` lesen und die Anfrage anpassen. Für das Node-SDK gehört 400 nicht zu den wiederholten Status (M6); für Python ist 400 nicht gemessen: UNVERIFIZIERT (Modellwissen).
7. **Nur Text als String:** `content` ist ein String. Content-Part-Arrays werden auch dann abgelehnt, wenn sie nur Text enthalten (K16). Bilder, Audio und Dateien sind nicht im MVP (K17 bis K19).
8. **Kein Streaming, keine Werkzeuge:** `stream` weglassen oder `false` senden; `stream_options`, `tools`, `functions` und verwandte Felder weglassen (K11 bis K15). Agenten-Frameworks, die auf Funktionsaufrufe angewiesen sind, funktionieren mit dem MVP nicht.
9. **Sampling- und Zusatzfelder weglassen:** `temperature`, `top_p`, `n`, `seed`, `stop`, `user`, `metadata`, `messages[].name` und Ähnliches nicht senden (K22 bis K31). Ob `temperature`, `top_p` und `n = 1` zugelassen werden, entscheidet OP-API-01.
10. **Antwort lesen wie bisher:** Die Antwort enthält je `choice` nur `role` und `content`; damit funktioniert der übliche Verlaufsaufbau (M4). Platzhalter wie `[PERSON_1]` bleiben in der Antwort stehen; Originalwerte werden nicht wiederhergestellt (§03, Charter 13). Zusätzliche Felder wie `privacy` sind für das Python-SDK lesbar (M3).
11. **Fehlerbehandlung:** Fehler haben die Form `{"error": {"code", "message", "request_id", "details"}}`. Das Python-SDK liest daraus `code` und `message`; 403 erscheint als `PermissionDeniedError` (M3). Die Abbildung von 400 auf eine SDK-Fehlerklasse ist nicht gemessen: UNVERIFIZIERT (Modellwissen).
12. **Vorab testen:** Jede Integration einmal mit dem Demo-Anbieter ohne Netzwerk (Charter 13) und synthetischen Texten durchspielen; abgelehnte Felder zeigen sich dort mit derselben 400-Antwort.

## 6. Änderungsvorschläge

Die OpenAPI-Datei wurde nicht verändert. Vorschläge an das zuständige Team:

| Nr. | Vorschlag | Begründung | Betrifft |
|---|---|---|---|
| ÄV-OC-01 | Register bekannter, nicht unterstützter OpenAI-Felder als Vertragserweiterung aufnehmen (z. B. `x-unsupported-fields` je Schema, Inhalt: Felder aus K10 bis K32). Für diese Felder `reason: UNSUPPORTED_FEATURE` und `param` mit dem Feldnamen; nur für Felder ausserhalb des Registers bleibt `UNKNOWN_FIELD` mit Pointer auf das umschliessende Objekt. | Heute erhält ein Integrator für `temperature` dieselbe Antwort wie für ein Tippfehlerfeld, mit `param: ""`. Der Feldname stammt aus einer serverseitigen Liste, nicht aus Clienttext; die Regel «keine unbekannten Feldnamen zurückgeben» bleibt gewahrt. | `ChatCompletionRequest`, `ChatMessage`, `ErrorDetails.param` (Beschreibung) |
| ÄV-OC-02 | Präzedenz bei mehreren Verstössen festlegen: (1) `MALFORMED_JSON`, `DUPLICATE_KEY`; (2) `UNSUPPORTED_FEATURE` in Dokumentreihenfolge, Felder einer Ebene in Registerreihenfolge; (3) `UNKNOWN_FIELD`; (4) `INVALID_VALUE`, `LIMIT_EXCEEDED`. | Ohne Regel sind Tests mit mehreren Verstössen (OC-EX-03, -04, -12) nicht eindeutig. Die nützlichste Meldung für Integratoren kommt zuerst. | `ErrorReason` (Beschreibung); `api-vertrag.md` 6.5 |
| ÄV-OC-03 | Beschreibung von `ChatCompletionRequest` vervollständigen: heute fehlen dort `parallel_tool_calls`, `modalities`, `audio`, `prediction`, `presence_penalty`, `frequency_penalty`, `logit_bias`, `top_logprobs`, `service_tier`, `reasoning_effort`, `web_search_options`, `safety_identifier` und `prompt_cache_key`. Rolle `developer`, Content-Parts und `response_format` ausser Text sind bereits in den Beschreibungen von `ChatMessage` und `ResponseFormatText` genannt. Alternativ auf diese Notiz verweisen. | Die Beschreibung zählt «including …» nur einen Teil auf; Leser könnten den Rest für zulässig halten. | `ChatCompletionRequest.description` |
| ÄV-OC-04 | Festhalten: Ein vorhandener Schlüssel gilt als gesendet, auch mit `null`. Für `stream: null` und `response_format: null` gilt `INVALID_VALUE`. | Ob Clients Felder mit `null` vorbelegen, ist nicht gemessen (UNVERIFIZIERT). Die Regel verhindert, dass ein Parser `null` als «nicht gesendet» behandelt und so ein Feld durchrutscht. | `ChatCompletionRequest.description` |
| ÄV-OC-05 | Entscheid zu API-ABW-29 (OP-API-01) in den Vertrag übernehmen, falls Option B gewählt wird: `max_completion_tokens` (1 bis 2048, nicht zusammen mit `max_tokens`, sonst `INVALID_VALUE`), `temperature` (0 bis 2), `top_p` (0 bis 1), `n` (nur 1). | Nach `api-vertrag.md` 6.10 sind neue optionale Request-Felder eine kompatible Änderung (Minor). OC-EX-13 bis -15 würden dann zu Erfolgs- bzw. `INVALID_VALUE`-Fällen. | `ChatCompletionRequest` |

Abweichungen von der Spezifikation enthält diese Notiz nicht. ÄV-OC-01 bis -04 präzisieren §06, ÄV-OC-05 setzt einen bereits geführten Vorschlag um.

## 7. Annahmen

1. Annahme: Die `reason`-Zuordnung für unzulässige Werte vertragsbekannter Felder (Rolle, Content-Typ, `response_format.type`) folgt ÄV-CC-02 (`UNSUPPORTED_FEATURE`).
2. Annahme: Die Schemaprüfung meldet einen Verstoss, nicht alle. Eine Liste aller Verstösse würde den Fehlervertrag erweitern und ist nicht vorgesehen.
3. Annahme: Für den Demo-Schnitt D1 (Charter 13) gilt dieselbe Matrix; D1 nennt «nicht streamend, ohne Tools, Grenzen aus §06».

## 8. Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit |
|---|---|---|
| API-06 (bestehend) | Kompatibilitäts-Testsuite: OC-EX-01 bis -20 als Negativtests; Messungen M2 bis M8 automatisiert | API-01 |
| API-03/04 (bestehend) | Register aus ÄV-OC-01 und Präzedenz ÄV-OC-02 im Fehler-Handler umsetzen | Entscheid ÄV-OC-01, -02 |
| neu (Vorschlag API-12) | Entwicklerdokumentation «Umstellung auf Gateway AI» aus Abschnitt 5, mit Matrix aus Abschnitt 3 | OP-API-01 |

## Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-OC-01 | Register bekannter Felder mit eigenem `reason` und `param` (ÄV-OC-01)? | A: ja. B: nein, alles `UNKNOWN_FIELD` mit Pointer auf das Objekt. | **A**; deutlich bessere Fehlersuche ohne Preisgabe von Clienttext. Entscheid im Review API-02. |
| OP-OC-02 | Umfang des Kompatibilitätsprofils (= OP-API-01). | A: strikt §06. B: plus `max_completion_tokens`, `temperature`, `top_p`, `n = 1`. C: plus geprüfte Systemnachrichten. | **B** wie in `api-vertrag.md`; C erst nach Pilotrückmeldung. |
| OP-OC-03 | Meldungstext für 400 vereinheitlichen: `CC-RES-07` nutzt «Ungültige Anfrage.», `fehlerkatalog.md` 4.1 den Dreisatz. | A: Katalogtext überall. B: Kurztext für die API, Katalogtext nur in der Oberfläche. | **A**; Korrektur in `chat-completions-responses.json` durch den zuständigen Bearbeiter. |
| OP-OC-04 | Verhalten weiterer Clients (Vercel AI SDK, LlamaIndex, Semantic Kernel, Low-Code-Werkzeuge) bei Systemnachrichten, `max_tokens` und Wiederholungen. | messen (API-06) oder als nicht unterstützt dokumentieren | messen, bevor ein Client in der Entwicklerdokumentation genannt wird; bis dahin UNVERIFIZIERT. |
| OP-OC-05 | Senden verbreitete Clients Felder mit Wert `null` vor (ÄV-OC-04)? | messen in API-06 | messen; Regel 2.2 bleibt unabhängig vom Ergebnis. |
