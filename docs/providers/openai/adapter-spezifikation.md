# Adapter-Spezifikation OpenAI: Abbildung kanonisches Modell auf Chat Completions

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle (Schritte 6 und 7), §03 Output, §04 Auth und Schlüssel, §05 `provider_configs`/`model_routes`, §06 Data Plane; P05, P06, ROUTE-01, T04, T07, T10

Rolle: Integrationsarchitekt für KI-Anbieter-APIs. Abrufdatum aller Quellen: 14.12.2026. Quellenkürzel `[Qn]` siehe Abschnitt 10.

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, wie der Direktadapter `openai` eine bereits geprüfte und transformierte Anfrage in eine Anfrage an die OpenAI-API umsetzt und wie er die Antwort in das Gateway-Antwortschema zurückführt.

| Im Dokument | Nicht im Dokument (Verweis) |
|---|---|
| Wahl der Anbieter-API, Feldabbildung Anfrage und Antwort, Kopfzeilen, nie gesendete Felder, Verhalten bei unerwarteten Antwortteilen, Beispiele | Fehlercodes, Zeitlimits, Wiederholungen, Rate-Limits: `docs/providers/openai/fehler-limits-wiederholungen.md` |
| | API-Fakten, Schlüsselarten, Modellfamilien: `docs/providers/openai/api-faktenblatt.md` |
| | Aufbewahrung, Training, Regionen, Vertragsgrundlagen: `docs/providers/openai/datenschutz-faktenblatt.md` |
| | Gateway-Vertrag gegenüber dem Client: `docs/architecture/api-vertrag.md`, `packages/contracts/openapi/gateway-v1.yaml` |

Der Adapter steht im Request Lifecycle nach Transformation und Egress-Recheck (Schritt 5) und vor dem Output-Filter (Schritt 7). Er prüft keine Inhalte auf Personendaten. Er sieht ausschliesslich transformierten Text.

## 2. Wahl der Anbieter-API: Chat Completions, nicht Responses

OpenAI bietet für Textgenerierung zwei Schnittstellen an. Der Anbieter empfiehlt für neue Projekte die Responses API; Chat Completions bleibt unterstützt [Q3].

| Kriterium | Chat Completions (`POST /v1/chat/completions`) | Responses (`POST /v1/responses`) | Bewertung für den Adapter |
|---|---|---|---|
| Gesprächszustand | Verlauf wird bei jedem Aufruf vollständig mitgesendet; Zustand liegt beim Aufrufer [Q3] | Verkettung über `previous_response_id` möglich; setzt beim Anbieter gespeicherte Antworten voraus [Q3] | Das kanonische Modell ist zustandslos (§06: alle Texte inkl. Verlauf werden bei jedem Aufruf geprüft). Chat Completions passt 1:1. |
| Speicherung beim Anbieter | Parameter `store`, in der Referenz mit Standard `false` [Q1]; der Migrationsleitfaden nennt «stored by default for new accounts» [Q3] | «Responses are stored by default» [Q3] | Beide Angaben zu Chat Completions widersprechen sich. Der Adapter sendet deshalb immer ausdrücklich `store: false` (Regel R6). |
| Werkzeuge | Laut [Q3] keine nativ nutzbaren, beim Anbieter gehosteten Werkzeuge; Funktionsaufrufe führt der Aufrufer selbst aus. Die Referenz dokumentiert aber eine Websuche über den Parameter `web_search_options` («This tool searches the web») mit Zitaten als `url_citation` [Q1]. | Eingebaute Werkzeuge (Websuche, Dateisuche, Computer Use, Code Interpreter, entfernte MCP-Server) [Q3] | §06 und P06 verbieten Tools. Chat Completions hat deutlich weniger anbieterseitige Werkzeuge; die einzige dokumentierte Websuche wird nur über ein Feld aktiviert, das der Adapter nie sendet (Abschnitt 6). Zitate in der Antwort werden blockiert (U3). Modelle mit eingebauter Suche werden nicht freigegeben (Annahme A15). |
| Form der Eingabe | `messages` (Rollen und Text) [Q1] | `input` (Text oder Nachrichtenliste) und `instructions` [Q3] | `messages` entspricht dem kanonischen Modell ohne Umformung. |
| Form der Ausgabe | `choices[].message` mit `finish_reason` [Q1] | Liste `output` aus typisierten Elementen (u. a. `message`, `function_call`, `web_search_call`, `file_search_call`, `computer_call`) [Q5] | Die Gateway-Antwort (§06) hat die Form von Chat Completions. Weniger Elementtypen bedeuten eine kleinere Prüffläche im Antwortpfad. |
| Missbrauchsüberwachung, Null-Aufbewahrung | Protokolle bis zu 30 Tage; für Null-Aufbewahrung zugelassen, mit Einschränkungen [Q6] | gleich [Q6] | Kein Unterschied. Details im Datenschutz-Faktenblatt. |

**Entscheid (Entwurf):** Der Adapter nutzt ausschliesslich `POST /v1/chat/completions`. Die Responses API wird im MVP nicht angesprochen; ihr Pfad steht nicht in der Egress-Konfiguration.

**Folgerisiko:** Die Anbieterempfehlung zeigt in Richtung Responses. Neue Modelle oder Funktionen könnten künftig nur dort erscheinen. Belegt ist bereits, dass einzelne neuere Modelle Tool-Aufrufe nur über Responses unterstützen; Textgenerierung über Chat Completions ist für sie weiterhin dokumentiert [Q3]. Für einen Adapter ohne Tools ist das ohne Belang. Ob und wann Chat Completions abgekündigt wird, ist nicht belegt: UNVERIFIZIERT (Modellwissen), kein Abkündigungsdatum in [Q1] bis [Q6] gefunden. Siehe OP-OAI-01.

Die Feldnamen `max_output_tokens` sowie `input_tokens`/`output_tokens` der Responses API konnten am Abrufdatum nicht in der Referenz nachgelesen werden (Seite zu gross für den Abruf): UNVERIFIZIERT (Modellwissen). Sie sind für diesen Adapter ohne Belang.

## 3. Eingaben des Adapters (kanonisches Modell)

Der Adapter erhält vom Router ein internes Objekt, kein Client-JSON. Client-Kopfzeilen und der Client-Body sind an dieser Stelle nicht mehr erreichbar.

| Kanonisches Feld | Herkunft | Zusicherung vor dem Adapter |
|---|---|---|
| `messages[]` mit `role` ∈ {`user`, `assistant`} und `content` (Text) | Client, nach Transformation | 1 bis 30 Nachrichten, nur Text, geprüft und transformiert (§06, Lifecycle 2 bis 5) |
| `system_template_text` (optional) | serverseitige Konfiguration des Modell-Alias | nie vom Client; Text stammt aus der freigegebenen Vorlage (§06, API-012) |
| `max_tokens` (optional) | Client | Ganzzahl 1 bis 2048 (§06, Startlimit) |
| `route.model_id` | `model_routes.model_id` (§05) | Route aktiv, für Actor freigegeben |
| `route.alias` | `model_routes.alias` (§05) | wird nur für die Antwort gebraucht |
| `provider.endpoint_ref`, `provider.secret_ref`, `provider.region_claim` | `provider_configs` (§05) | Anbieterkonfiguration geprüft und freigegeben (`approved_at`, `status`) |
| `request_id` | Server (§06) | nur für Audit und Korrelation im Gateway |

**Annahme A1:** Die Systemvorlage ist eine Eigenschaft des Modell-Alias (Empfehlung aus GAP-B08, Option a). Das Datenmodell dafür ist offen (GAP-RA-22).

## 4. Abbildung Anfrage (kanonisch → OpenAI)

### 4.1 Verbindung und Kopfzeilen

| Element | Wert | Regel / Beleg |
|---|---|---|
| Methode und Pfad | `POST /v1/chat/completions` | Pfad ist im Adapter-Code fest, nicht konfigurierbar [Q1] |
| Host | aus `endpoint_ref`, Allowlist: `api.openai.com` oder ein Regionalpräfix wie `eu.api.openai.com` | Regionalpräfixe gemäss [Q4]. Der Host wird beim Start gegen die Allowlist geprüft; kein Wert aus der Anfrage. Kein automatischer Wechsel zwischen Hosts (§02 Schritt 6). |
| Schema, Port | `https`, 443 | TLS mit Zertifikatsprüfung, mindestens TLS 1.2 (§04) |
| `Authorization` | `Bearer <Anbieter-Schlüssel>` aus dem Secret Store über `secret_ref` | [Q2]. Nie die `Authorization` des Clients (§04 «Keine Pass-through-Authorization»). |
| `Content-Type` | `application/json` | [Q1] |
| `Accept` | `application/json` | Annahme A2: defensiv gesetzt; in [Q1] nicht als Pflicht genannt |
| `OpenAI-Organization`, `OpenAI-Project` | optional, nur aus der Anbieterkonfiguration | [Q2]. Nie aus Client-Kopfzeilen. |
| `User-Agent` | fester, neutraler Wert ohne Mandanten-, Benutzer- oder Versionsdetails | Annahme A3 |
| API-Version | keine Kopfzeile | OpenAI kennt keine Versionskopfzeile für Anfragen. Die Version steckt im Pfad (`v1`); die Antwortkopfzeile `openai-version` nennt die REST-Version (derzeit `2020-10-01`) [Q2]. Verhaltensänderungen kommen über Modell-Snapshots, siehe 4.3. |
| `X-Client-Request-Id` | wird im MVP nicht gesendet | Von OpenAI als optionale Korrelationskopfzeile dokumentiert [Q2]. Siehe OP-OAI-04. |

Regeln zur Verbindung:

1. **R1 Fester Endpunkt.** URL = `https://` + freigegebener Host + fester Pfad. Kein Client-URL-Feld, kein Query-String.
2. **R2 Keine Redirects.** Der HTTP-Client folgt keiner Weiterleitung. Jede Antwort mit Status 3xx gilt als Anbieterfehler (§04 SSRF, T07).
3. **R3 Keine Umgebungs-Proxys.** Der HTTP-Client liest keine Proxy- oder Zertifikatseinstellungen aus Umgebungsvariablen (Annahme A4; betriebliche Egress-Regeln siehe Infrastrukturplanung).
4. **R4 Keine Kopfzeilen-Durchleitung.** Es werden nur die Kopfzeilen dieser Tabelle gesendet. Kein SDK des Anbieters; damit entfallen dessen Zusatzkopfzeilen (Messung M2 in `api-vertrag.md`: neun `x-stainless-*`-Kopfzeilen).
5. **R5 Kein Verbindungsaufbau ohne Freigabe.** Bei Block, fehlender Route oder fehlendem Schlüssel wird keine Verbindung geöffnet (§02 Schritt 5).

### 4.2 Body (Allowlist, neu aufgebaut)

Der Body wird aus den kanonischen Feldern neu erzeugt. Er enthält genau die folgenden Felder und keine weiteren.

| Kanonisch | OpenAI-Feld | Abbildung | Beleg |
|---|---|---|---|
| `route.model_id` | `model` | unverändert; nie der Alias, nie ein Client-Wert | [Q1] |
| `system_template_text` | erste Nachricht `{"role": "developer", "content": <Text>}` | nur wenn eine Vorlage konfiguriert ist; sonst entfällt die Nachricht | [Q1]: «With o1 models and newer, `developer` messages replace the previous `system` messages.» |
| `messages[i].role` = `user` | `messages[].role` = `user` | Reihenfolge unverändert | [Q1] |
| `messages[i].role` = `assistant` | `messages[].role` = `assistant` | Reihenfolge unverändert | [Q1] |
| `messages[i].content` | `messages[].content` | immer als Zeichenkette, nie als Liste von Inhaltsteilen | [Q1]: `content` darf Zeichenkette oder Liste sein |
| `max_tokens` | `max_completion_tokens` | Wert unverändert (1 bis 2048). Fehlt der Wert, setzt der Adapter den Routen-Standard, höchstens 2048 (Annahme A5). | [Q1]: `max_tokens` ist «deprecated in favor of `max_completion_tokens`, and is not compatible with o-series models» |
| (fest) | `store` | immer `false` | R6; [Q1], [Q3], [Q6] |

Regeln zum Body:

6. **R6 `store: false` immer ausdrücklich.** Grund: widersprüchliche Angaben zum Standardwert (Abschnitt 2). Bei aktivierter Null-Aufbewahrung behandelt der Anbieter `store` ohnehin als `false` [Q6]; bei Projekten mit Datenstandort ausserhalb der USA ist `store=true` für Chat Completions nicht zulässig [Q4]. Der ausdrückliche Wert schadet in beiden Fällen nicht.
7. **R7 Rolle der Systemvorlage.** Standard ist `developer`. Je Route ist `system` als Alternative konfigurierbar (`system_role` ∈ {`developer`, `system`}), falls ein freigegebenes Modell `developer` nicht annimmt (Annahme A6). Ob neuere Modelle `system` weiterhin annehmen, ist UNVERIFIZIERT (Modellwissen).
8. **R8 Keine Namensfelder.** Das optionale Feld `name` an Nachrichten [Q1] wird nie gesetzt.
9. **R9 Serialisierung.** UTF-8, keine doppelten Schlüssel, Feldreihenfolge fest. Die Grösse des erzeugten Bodys wird vor dem Versand gegen ein Limit geprüft (Annahme A7: 64 KiB Client-Limit plus Systemvorlage plus Hüllzeichen).
10. **R10 `max_completion_tokens` umfasst Denk-Tokens.** Bei Modellen mit internem Denkschritt zählt das Limit sichtbare Ausgabe und Denk-Tokens zusammen [Q1]. Die sichtbare Antwort kann dadurch kürzer ausfallen als `max_tokens` erwarten lässt, im Grenzfall leer mit `finish_reason: length`. Siehe 5.3 Fall F7 und OP-OAI-02.

### 4.3 Modell-Alias → Modell-ID

1. Der Client sendet einen Alias (z. B. `approved-general`). Die Zuordnung Alias → `model_id` kommt aus `model_routes` (§05) in der Momentaufnahme von Lifecycle-Schritt 3.
2. `model_id` ist eine datierte Snapshot-Kennung des Anbieters, kein gleitender Modellname. Begründung: «Model prompting behavior between snapshots is subject to change»; der Anbieter empfiehlt fixierte Modellversionen [Q2]. Das stützt reproduzierbare Routen (§02 Schritt 6).
3. Dieses Dokument nennt bewusst keine konkrete Modell-ID. Zulässige IDs stehen im API-Faktenblatt und werden je Route freigegeben.
4. Der Adapter ersetzt die Modell-ID nie selbst (kein Ersatzmodell, kein Wechsel bei Fehler).

## 5. Abbildung Antwort (OpenAI → kanonisch)

### 5.1 Vorprüfungen vor der Feldabbildung

| Nr. | Prüfung | Bei Verstoss |
|---|---|---|
| V1 | Status 200. Andere Status behandelt das Fehlerdokument. | Fehlerpfad |
| V2 | `Content-Type` beginnt mit `application/json` | blockieren |
| V3 | Antwort vollständig gepuffert, Grösse ≤ Antwortlimit (Annahme A8: 256 KiB) | blockieren |
| V4 | Gültiges JSON, UTF-8, keine doppelten Schlüssel, Wurzel ist ein Objekt | blockieren |
| V5 | `object` = `chat.completion` | blockieren |
| V6 | `choices` ist eine Liste mit genau einem Element | blockieren |

«Blockieren» heisst hier: keine Antwortteile an den Client, sicherer Fehler gemäss §06, Auditereignis. Welcher Code und welcher `details.reason` gilt, legt `fehler-limits-wiederholungen.md` fest (Annahme A9: 502 `PROVIDER_ERROR` gemäss T10 «invalid response»).

### 5.2 Feldabbildung

| OpenAI-Feld [Q1] | Kanonisches Feld | Abbildung |
|---|---|---|
| `id` | – | nicht weitergegeben. Die Gateway-`id` ist die serverseitige `request_id` (§06 Beispiel `req_example`). Ob die Anbieter-ID als Audit-Metadatum gespeichert wird: OP-OAI-05. |
| `object` | `object` | fest `chat.completion`, vom Gateway gesetzt |
| `created` | `created` | Gateway-Zeit (UTC, Sekunden), nicht der Anbieterwert (Annahme A10) |
| `model` | `model` | immer der Alias aus der Anfrage (API-024), nie die Anbieter-Modell-ID |
| `choices[0].index` | `choices[0].index` | fest `0` |
| `choices[0].message.role` | `choices[0].message.role` | muss `assistant` sein, sonst blockieren |
| `choices[0].message.content` | `choices[0].message.content` | muss nicht leere Zeichenkette sein; geht unverändert an den Output-Filter (§03 Output). Erst dessen Ergebnis geht an den Client. |
| `choices[0].finish_reason` | `choices[0].finish_reason` | siehe 5.3 |
| `usage.prompt_tokens` | `usage.prompt_tokens` | Ganzzahl ≥ 0, unverändert |
| `usage.completion_tokens` | `usage.completion_tokens` | Ganzzahl ≥ 0, unverändert |
| `usage.total_tokens` | `usage.total_tokens` | Ganzzahl ≥ 0, unverändert |
| `usage.prompt_tokens_details`, `usage.completion_tokens_details` | – | nicht weitergegeben |
| `system_fingerprint`, `service_tier`, `choices[0].logprobs` | – | nicht weitergegeben |
| Antwortkopfzeilen (`x-request-id`, `openai-processing-ms`, `openai-version`, Limit-Kopfzeilen) | – | nie an den Client. Verwendung als Betriebsmetadaten: Fehlerdokument und OP-OAI-05. |

Regeln zu `usage`:

11. **R11** `usage` ist beim Anbieter optional [Q1]. Fehlt das Objekt oder eines der drei Pflichtfelder, oder hat ein Feld den falschen Typ, lässt das Gateway `usage` ganz weg (§06 «Usage nur wenn Provider liefert, sonst weglassen»). Die Antwort wird deswegen nicht blockiert. Der Zähler für `usage_daily` bleibt für diese Anfrage ohne Tokenwerte; die Anfrage selbst wird gezählt.
12. **R12** Keine eigene Tokenschätzung und keine Korrektur der Anbieterwerte.
13. **R13** `completion_tokens` kann Denk-Tokens enthalten (Aufschlüsselung in `completion_tokens_details.reasoning_tokens` [Q1]). Der Wert wird trotzdem unverändert übernommen, weil er der Abrechnungsgrösse entspricht (Annahme A11).

### 5.3 Stop-Gründe → `finish_reason`

Kanonische Werte laut `gateway-v1.yaml`: `stop`, `length`, `content_filter`.

| Fall | OpenAI `finish_reason` [Q1] | Weitere Bedingung | Ergebnis |
|---|---|---|---|
| F1 | `stop` (natürliches Ende oder Stoppsequenz) | Inhalt nicht leer | `stop` |
| F2 | `length` (Tokenlimit erreicht) | Inhalt nicht leer | `length`. Der Text ist abgeschnitten; Behandlung am Output-Filter siehe GAP-RA-32. |
| F3 | `content_filter` (Inhalt wegen Anbieterfilter ausgelassen) | Inhalt nicht leer | `content_filter` |
| F4 | `content_filter` | Inhalt leer oder `null` | blockieren |
| F5 | `tool_calls` | – | blockieren (§03 Output, T04) |
| F6 | `function_call` (veraltet) | – | blockieren |
| F7 | `stop` oder `length` | Inhalt leer oder `null` | blockieren; Hinweis in der Betriebsmetrik (häufig bei Denk-Modellen mit kleinem Limit, R10) |
| F8 | fehlt, `null` oder unbekannter Wert | – | blockieren |

## 6. Nie gesendete Felder

Diese Felder der Chat Completions API [Q1] erzeugt der Adapter unter keinen Umständen. Der Client kann sie auch nicht auslösen: Das Gateway lehnt sie bereits in Lifecycle-Schritt 2 ab (§06 «unbekannte Parameter ablehnen»).

| Gruppe | Felder | Grund |
|---|---|---|
| Streaming | `stream`, `stream_options` | §06, P06. Der Anbieterstandard für `stream` ist `false` [Q1]; das Feld wird weggelassen. |
| Tools | `tools`, `tool_choice`, `parallel_tool_calls`, `functions`, `function_call`, `web_search_options`; Nachrichtenrollen `tool`, `function` | §06, P06, Leitplanke «keine Agententools» |
| Bilder, Audio, Dateien | Inhaltsteile `image_url`, `input_audio`, `file`; `modalities`, `audio` | §06; nur Text. `modalities` hat den Standard `["text"]` [Q1]. |
| Ausgabeformat | `response_format` (`json_object`, `json_schema`) | §06 «response_format ausser Text». Der Standard ist Text; das Feld wird weggelassen. |
| Speicherung, Kennungen | `metadata`, `user`, `safety_identifier`, `prompt_cache_key`, `prompt_cache_options`, `prompt_cache_retention` (veraltet [Q1]) | Keine Benutzer- oder Mandantenkennung an den Anbieter (Datenminimierung, §02 Trust Boundaries). `store` wird nur als `false` gesendet. Siehe OP-OAI-03. |
| Mehrfachantworten | `n` | Immer genau eine Antwort. [Q1]: «Newer models reject an explicit `n`, even `n=1`.» Das Feld wird deshalb weggelassen. |
| Steuerung der Erzeugung | `temperature`, `top_p`, `stop`, `seed`, `frequency_penalty`, `presence_penalty`, `logit_bias`, `logprobs`, `top_logprobs`, `prediction`, `verbosity`, `reasoning_effort` | Nicht Teil des kanonischen Modells im MVP. `reasoning_effort` siehe OP-OAI-02. |
| Dienststufe | `service_tier` | Ohne Angabe gilt `auto`, also die Projekteinstellung beim Anbieter [Q1]. Die Stufe ist eine Vertrags- und Kostenfrage und wird im Anbieterkonto festgelegt, nicht je Anfrage. |
| Veraltet | `max_tokens` | ersetzt durch `max_completion_tokens` (4.2) |

Randfall Kompatibilitätsprofil: `api-vertrag.md` schlägt vor, clientseitig zusätzlich `max_completion_tokens`, `temperature`, `top_p` und `n = 1` anzunehmen (API-ABW-29, OP-API-01). Wird das entschieden, gilt für den Adapter: `max_completion_tokens` läuft in dasselbe kanonische Feld wie `max_tokens`; `n` wird auch dann nie gesendet, weil neuere Modelle selbst `n=1` ablehnen [Q1]; `temperature` und `top_p` brauchen eine Erweiterung des kanonischen Modells und dieser Tabelle (Annahme A16: bis dahin nicht gesendet).

## 7. Unerwartete Antwortteile

Grundsatz gemäss §03 Output: «Nicht unterstützte Outputtypen, Toolcalls oder ungültiges Schema blockieren.» Der Adapter liest tolerant, wo ein Feld für die Sicherheit ohne Bedeutung ist, und streng, wo ein Feld Inhalt tragen kann.

| Nr. | Beobachtung in der Anbieterantwort | Verhalten |
|---|---|---|
| U1 | `message.tool_calls` vorhanden und nicht leer, oder `message.function_call` nicht `null` | blockieren |
| U2 | `message.audio` nicht `null` | blockieren |
| U3 | `message.annotations` nicht leer (z. B. `url_citation` [Q1]) | blockieren. Ohne Websuche dürfen keine Zitate entstehen. |
| U4 | `message.refusal` nicht `null` | blockieren (Annahme A12). Der Verweigerungstext ist ein eigener Ausgabetyp und wird im MVP nicht als `content` ausgegeben. Siehe OP-OAI-06. |
| U5 | `message.content` ist keine Zeichenkette (Liste, Objekt, Zahl) | blockieren |
| U6 | Unbekanntes Feld in `message` mit einem Wert ungleich `null`, leerer Liste oder leerer Zeichenkette | blockieren (Annahme A13, fail closed) |
| U7 | Unbekanntes Feld auf oberster Ebene, in `choices[0]` oder in `usage` | ignorieren, nicht weitergeben |
| U8 | Mehr als eine oder keine `choices` | blockieren (V6) |
| U9 | `Content-Type: text/event-stream` oder stückweise Ereignisdaten | blockieren (V2). Es wird nichts teilweise weitergereicht. |
| U10 | `model` in der Antwort weicht von der angefragten `model_id` ab | nicht blockieren; Abweichung als Betriebsmetrik zählen (Annahme A14). Ob der Anbieter hier immer exakt die angefragte Kennung zurückgibt, ist UNVERIFIZIERT (Modellwissen). |

Für U1 bis U6, U8 und U9 gilt zusätzlich §03 Fail closed: Der Versand ist bereits erfolgt und nicht rückholbar. Die Antwort wird gesperrt und das Ereignis im Audit dokumentiert, ohne Antworttext. Der Adapter protokolliert nie Inhalte, auch nicht im Fehlerfall (Leitplanke 3).

Ablauf im Antwortpfad:

```mermaid
flowchart TD
  A[Anbieterantwort vollständig gepuffert] --> B{V1 bis V6 erfüllt}
  B -- nein --> X[blockieren, sicherer Fehler, Audit]
  B -- ja --> C{U1 bis U6, F4 bis F8}
  C -- Treffer --> X
  C -- kein Treffer --> D[kanonisches Objekt aufbauen]
  D --> E[Output-Filter §03]
  E --> F[Auditabschluss, dann Antwort]
```

## 8. Beispielpaar (synthetisch)

Ausgangstext des Clients (§06): «Formuliere eine Nachricht an Demo Person, demo@example.test.» Nach der Transformation sieht der Adapter nur die Platzhalterform. Die Modell-ID `example-model-snapshot` ist ein erfundener Platzhalter, keine echte Kennung. Der Schlüssel ist bewusst ausgelassen.

**8.1 Kanonische Anfrage (intern, nach Transformation)**

```json
{"request_id":"req_example","route":{"alias":"approved-general","model_id":"example-model-snapshot"},"system_template_text":"Antworte sachlich und knapp. Platzhalter in eckigen Klammern unverändert übernehmen.","messages":[{"role":"user","content":"Formuliere eine Nachricht an [PERSON_1], [EMAIL_1]."}],"max_tokens":500}
```

**8.2 Anfrage an OpenAI**

```http
POST /v1/chat/completions HTTP/1.1
Host: api.openai.com
Authorization: Bearer <Anbieter-Schlüssel aus Secret Store>
Content-Type: application/json
Accept: application/json
User-Agent: <fester neutraler Wert>
```

```json
{"model":"example-model-snapshot","messages":[{"role":"developer","content":"Antworte sachlich und knapp. Platzhalter in eckigen Klammern unverändert übernehmen."},{"role":"user","content":"Formuliere eine Nachricht an [PERSON_1], [EMAIL_1]."}],"max_completion_tokens":500,"store":false}
```

**8.3 Antwort von OpenAI (Form gemäss [Q1], Werte erfunden)**

```json
{"id":"chatcmpl-example","object":"chat.completion","created":1797249600,"model":"example-model-snapshot","choices":[{"index":0,"message":{"role":"assistant","content":"Guten Tag [PERSON_1]\n\nGerne bestätige ich den Termin. Die Unterlagen sende ich an [EMAIL_1].","refusal":null,"annotations":[]},"logprobs":null,"finish_reason":"stop"}],"usage":{"prompt_tokens":41,"completion_tokens":24,"total_tokens":65,"completion_tokens_details":{"reasoning_tokens":0}},"service_tier":"default","system_fingerprint":"fp_example"}
```

**8.4 Kanonische Antwort (Gateway → Client, nach Output-Filter)**

```json
{"id":"req_example","object":"chat.completion","created":1797249601,"model":"approved-general","choices":[{"index":0,"message":{"role":"assistant","content":"Guten Tag [PERSON_1]\n\nGerne bestätige ich den Termin. Die Unterlagen sende ich an [EMAIL_1]."},"finish_reason":"stop"}],"usage":{"prompt_tokens":41,"completion_tokens":24,"total_tokens":65}}
```

Die Beispiele sind von Hand erstellt und wurden nicht gegen die Anbieter-API ausgeführt (kein Schlüssel, kein Anbieteraufruf in der Konzeptionsphase). Das Feld `privacy` der Gateway-Antwort aus `gateway-v1.yaml` ist hier weggelassen, weil es nicht aus dem Adapter stammt.

## 9. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A1 | Annahme | Systemvorlage ist Eigenschaft des Modell-Alias (GAP-B08). |
| A2, A3, A4 | Annahme | `Accept`-Kopfzeile, neutraler `User-Agent`, keine Umgebungs-Proxys. |
| A5 | Annahme | Fehlt `max_tokens`, gilt ein Routen-Standard, höchstens 2048. §06 nennt nur die Obergrenze. |
| A6 | Annahme | `system_role` je Route konfigurierbar; Standard `developer`. |
| A7, A8 | Annahme | Grössenlimits für erzeugten Body und gepufferte Antwort (256 KiB als Startwert, zu messen). |
| A9 | Annahme | Blockierte Anbieterantwort → 502 `PROVIDER_ERROR`; verbindlich im Fehlerdokument. |
| A10 | Annahme | `created` ist Gateway-Zeit. |
| A11 | Annahme | `completion_tokens` wird einschliesslich Denk-Tokens übernommen. |
| A12, A13, A14 | Annahme | Verweigerungstext blockieren; unbekannte Felder in `message` blockieren; abweichendes `model` nur zählen. |
| A15 | Annahme | Modelle mit eingebauter Websuche werden nicht als Route freigegeben. Ob solche Modelle auch ohne `web_search_options` suchen, ist UNVERIFIZIERT (Modellwissen). |
| A16 | Annahme | `temperature` und `top_p` werden auch bei Annahme von API-ABW-29 erst nach Erweiterung des kanonischen Modells gesendet; `n` nie. |
| ÄV-OAI-01 | Änderungsvorschlag | §06 nennt `max_tokens`. Gegenüber dem Anbieter sendet der Adapter `max_completion_tokens`, weil `max_tokens` dort veraltet ist und mit einem Teil der Modelle nicht funktioniert [Q1]. Der Client-Vertrag bleibt unverändert; die Umbenennung geschieht nur im Adapter. Passt zum Vorschlag in `api-vertrag.md`, `max_completion_tokens` clientseitig als Alias anzunehmen. |
| ÄV-OAI-02 | Änderungsvorschlag | §06 spricht von «Systemvorlage». Der Adapter sendet sie mit der Rolle `developer` statt `system`, weil der Anbieter `system` für Modelle ab o1 durch `developer` ersetzt hat [Q1]. Für den Client ändert sich nichts; er darf weiterhin keine der beiden Rollen senden. |
| ÄV-OAI-03 | Änderungsvorschlag | `model_routes` um die Spalten bzw. Konfigurationswerte `system_role`, `default_max_tokens` und (falls OP-OAI-02 so entschieden wird) `reasoning_effort` ergänzen. §05 kennt diese Felder nicht. |

## 10. Quellen

Alle abgerufen am 14.12.2026. Die früheren Adressen unter `platform.openai.com/docs/…` leiten auf `developers.openai.com` weiter.

| Kürzel | Quelle | Verwendet für |
|---|---|---|
| Q1 | https://developers.openai.com/api/reference/resources/chat | Endpunkt, Anfrage- und Antwortfelder, Rollen, `finish_reason`, `usage`, Standardwerte |
| Q2 | https://developers.openai.com/api/reference/overview | Authentisierung, Organisations- und Projektkopfzeilen, `openai-version`, `x-request-id`, `X-Client-Request-Id`, Versionierung und Modell-Snapshots |
| Q3 | https://developers.openai.com/api/docs/guides/migrate-to-responses | Unterschiede Chat Completions und Responses, Speicherstandard, Empfehlung des Anbieters |
| Q4 | https://developers.openai.com/api/docs/guides/data-residency | Regionalpräfixe der Hosts, Einschränkung `store=true` ausserhalb der USA |
| Q5 | https://developers.openai.com/api/reference/resources/responses | Elementtypen in `output` (nur der Anfang der Seite war abrufbar) |
| Q6 | https://developers.openai.com/api/docs/guides/your-data | Missbrauchsprotokolle bis zu 30 Tage, `store` bei Null-Aufbewahrung |

Aussagen zu Aufbewahrung und Regionen sind technischer Sachstand aus der Anbieterdokumentation, keine rechtliche Würdigung: rechtliche Prüfung erforderlich (§09 «Vor Providerfreigabe dokumentieren»).

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-OAI-01 | Bleibt der Adapter langfristig bei Chat Completions? | (a) Chat Completions, Abkündigungshinweise des Anbieters beobachten. (b) Zweiten Adapter für Responses vorbereiten, mit `store: false` und ohne Werkzeuge. | (a) für das MVP. (b) als Backlog-Eintrag nach dem MVP, ausgelöst durch eine Abkündigung oder ein nur dort verfügbares Modell. |
| OP-OAI-02 | Umgang mit Denk-Modellen: `max_completion_tokens` zählt Denk-Tokens mit; kleine Limits können leere Antworten erzeugen (R10, F7). | (a) Nur Modelle ohne Denkschritt freigeben. (b) `reasoning_effort` je Route serverseitig fest setzen. (c) Anbieterlimit = Client-`max_tokens` plus fester Zuschlag je Route. | (b), Wert je Route nach Messung mit dem freigegebenen Modell. (c) erhöht die Kosten je Anfrage und braucht eine Budgetregel. |
| OP-OAI-03 | Soll eine pseudonyme Kennung (`safety_identifier`) an den Anbieter gehen? Der Anbieter beschreibt sie als Hilfe zur Erkennung von Richtlinienverstössen [Q1]. | (a) Nie senden. (b) Pseudonyme, je Mandant gesalzene Kennung senden. | (a) im MVP. (b) nur nach rechtlicher Prüfung, weil eine stabile Kennung je Person ein zusätzliches Personendatum beim Anbieter wäre. |
| OP-OAI-04 | `X-Client-Request-Id` mit der Gateway-`request_id` senden? Erleichtert Supportfälle beim Anbieter. | (a) Nicht senden. (b) Senden; die `request_id` ist zufällig und enthält keine Inhalte. | (b), sofern der Security-Track zustimmt. Bis dahin (a). |
| OP-OAI-05 | Anbieter-`id` und Antwortkopfzeile `x-request-id` als Audit-Metadatum speichern? Die Audit-Allowlist (§04) nennt sie nicht. | (a) Nicht speichern. (b) Allowlist per ADR um eine Anbieter-Anfragekennung erweitern. | (b); ohne Kennung ist eine Rückfrage beim Anbieter kaum möglich. Braucht den Entscheid zu ADR-006. |
| OP-OAI-06 | Verweigerungstext (`refusal`) blockieren oder als Antworttext ausgeben? | (a) Blockieren (A12). (b) Nach Output-Filter als `content` mit `finish_reason: content_filter` ausgeben. | (a) im MVP; (b) nach Messung, wie oft der Fall bei reinen Textanfragen eintritt. |
| OP-OAI-07 | Nicht geprüft: tatsächliches Verhalten der API (kein Testaufruf). Offen sind insbesondere die Annahme von `developer` und `store: false` durch alle freizugebenden Modelle und das Verhalten des globalen Hosts bei einem Projekt mit Regionalbindung [Q4]. | Vertragstest gegen die echte API nach Providerfreigabe, mit synthetischem Text. | Als Abnahmeschritt in ROUTE-01 aufnehmen; bis dahin gilt die Route als nicht freigegeben. |
