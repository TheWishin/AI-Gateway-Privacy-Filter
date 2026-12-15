# Adapter-Spezifikation Anthropic (Claude)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 (Request Lifecycle Schritt 6 und 7, Stack), §03 Output, §04 (SSRF, Auth und Schlüssel), §05 (`provider_configs`, `model_routes`), §06 Data Plane; H7; ADR-011

Rolle: Integrationsarchitekt für KI-Anbieter-APIs. Dieses Dokument legt fest, wie der Direktadapter das kanonische Gateway-Modell auf die Anthropic-API abbildet und die Antwort zurückführt. Fehlerabbildung, Zeitlimits, Wiederholungen und Ratenlimits stehen in `fehler-limits-wiederholungen.md`, API-Grundlagen in `api-faktenblatt.md`, Datenverwendung und Regionen in `datenschutz-faktenblatt.md` (alle im selben Verzeichnis).

Abrufdatum aller Quellen: 14.12.2026. Quellenkürzel Q1 bis Q8 siehe Abschnitt 10. Aussagen ohne Quelle sind als «UNVERIFIZIERT (Modellwissen)» markiert.

## 1. Geltungsbereich und Grundentscheid

| Punkt | Festlegung |
|---|---|
| Eingang | Kanonische Anfrage nach bestandener Policy-Prüfung und Transformation (§02 Schritt 5). Der Adapter erhält nur den freigegebenen Typ `ApprovedEgressPayload` (Architekturvalidierung, typisierte Belege). |
| Ziel-API | Native Messages API, `POST /v1/messages` (Q1, Q2). |
| Nicht verwendet | OpenAI-Kompatibilitätsschicht des Anbieters (`/v1/chat/completions` unter derselben Basis-URL), Begründung in Abschnitt 7. |
| Ausgang | Kanonische Antwort `chat.completion` gemäss §06 und `packages/contracts/openapi/gateway-v1.yaml`. |
| Nicht Aufgabe des Adapters | Erkennung, Transformation, Output-Filter, Audit, Quoten. Der Adapter liefert nur ein typisiertes Zwischenergebnis an den Output-Filter. |

**Änderungsvorschlag AV-1 (zu §01 P05 und H7/AE-14):** Die Spezifikation nennt zwei OpenAI-kompatible Adapter, die Architekturvalidierung «ein Wire-Format, ein Adapter mit zwei Profilen». Für Anthropic wird ein eigener, nativer Adapter hinter dem `ProviderPort` vorgeschlagen. Begründung: Der Anbieter bezeichnet seine OpenAI-Kompatibilitätsschicht als «not considered a long-term or production-ready solution for most use cases» (Q3). Das Mehranbieter-Ziel (Charter Abschnitt 9) verlangt ohnehin schmale Adapter je Anbieter. Entscheid in ADR-011.

## 2. Feste Verbindungsparameter

Alle Werte stammen aus der Serverkonfiguration (`provider_configs.endpoint_ref`, `secret_ref`). Kein Wert stammt aus der Client-Anfrage.

| Nr. | Parameter | Wert | Quelle / Bezug |
|---|---|---|---|
| V1 | Methode und URL | `POST https://api.anthropic.com/v1/messages`, als Konstante je Adapter-Typ; `endpoint_ref` wählt nur zwischen freigegebenen Konstanten | Q1, Q2; §02 Schritt 6 |
| V2 | Egress | nur Host `api.anthropic.com`, Port 443, TLS mit Zertifikatsprüfung | §02 Schritt 6, §04 SSRF |
| V3 | Redirects | werden nie verfolgt (`follow_redirects=False`); jede 3xx-Antwort gilt als Anbieterfehler | §04 SSRF, T07 |
| V4 | Proxy-Umgebung | `trust_env=False`; ein Proxy nur bei ausdrücklicher Konfiguration | Architekturvalidierung H7 |
| V5 | Client-URL | es gibt kein Feld, über das ein Client Host, Pfad oder Query beeinflusst | §02 Schritt 6 |
| V6 | HTTP-Client | direkter HTTP-Aufruf mit `httpx`, kein Anbieter-SDK im Adapter (Annahme A-1) | H7 |

**Annahme A-1:** Das offizielle SDK wiederholt Anfragen standardmässig zweimal und setzt ein Zeitlimit von 10 Minuten (Angabe aus dem Skill `claude-api`, Stand 03.11.2026; UNVERIFIZIERT gegen eine Doku-URL). Automatische Wiederholungen nach Sendebeginn widersprechen §06 Fehlervertrag. Der Adapter spricht die API deshalb direkt an und steuert Zeitlimits und Wiederholungen selbst (siehe `fehler-limits-wiederholungen.md`).

## 3. Kopfzeilen der Anfrage (vollständige Allowlist)

Der Adapter baut die Kopfzeilen neu auf. Kopfzeilen der Client-Anfrage werden nie übernommen, auch nicht `Authorization`, `User-Agent`, `traceparent`, `baggage` oder `X-*`.

| Nr. | Kopfzeile | Wert | Pflicht laut Anbieter | Bemerkung |
|---|---|---|---|---|
| H1 | `content-type` | `application/json` | ja (Q2) | Body als UTF-8 |
| H2 | `anthropic-version` | `2026-10-21`, fest im Adapter-Release gepinnt | ja (Q2, Q4) | Versionswechsel nur per Release mit Vertragstests |
| H3 | `x-api-key` | Anbieter-Schlüssel aus dem Secret Store (`secret_ref`), zur Laufzeit geladen | eine der beiden Auth-Kopfzeilen (Q2) | siehe OP-1 |
| H4 | `anthropic-workspace-id` | nur wenn der Schlüssel organisationsweit gilt | bedingt (Q2) | Wert aus `provider_configs`, kein Geheimnis |
| H5 | `accept` | `application/json` | nicht dokumentiert | Annahme A-2, unschädlich |
| H6 | `user-agent` | fester Produkt-String ohne Mandanten-, Personen- oder Versionsdetails des Kunden | nicht dokumentiert | Annahme A-2 |

Regeln:

1. Nie gesendet werden: `anthropic-beta` (keine Beta-Funktionen im MVP), `anthropic-user-profile-id` (Q1), `Authorization` mit dem Gateway-Token, Trace- und Baggage-Kopfzeilen.
2. Der Gateway-Token des Clients und der Anbieter-Schlüssel liegen in getrennten Typen. Ein Test prüft, dass der Wert der Auth-Kopfzeile am Fake Provider nie dem Client-Token entspricht (§04 «Keine Pass-through-Authorization»).
3. Der Schlüssel erscheint in keinem Log, Trace oder Fehlertext. Format und Rotation: siehe `api-faktenblatt.md`.

## 4. Abbildung der Anfrage (kanonisch → Messages API)

Der Body wird als neues Objekt aus genau den folgenden Feldern erzeugt. Es gibt keine Kopie und kein Zusammenführen mit dem Client-Body.

| Nr. | Kanonisches Feld | Anbieterfeld | Regel | Quelle |
|---|---|---|---|---|
| R1 | `model` (Alias, z. B. `approved-general`) | `model` | Auflösung über `model_routes` (Mandant, Alias, Status aktiv) auf `model_id`; zugehörige `provider_configs` muss aktiv und freigegeben sein (`status`, `approved_at`, §02 Schritt 6). Gesendet wird nur die `model_id`. Der Alias verlässt das Gateway nicht. Keine aktive Route → kein Aufruf. | §05; Q5 |
| R2 | `max_tokens` (1 bis 2048) | `max_tokens` | Pflichtfeld des Anbieters. Wert unverändert übernehmen. Fehlt er kanonisch, setzt das Gateway vor dem Adapter einen serverseitigen Standardwert (Annahme A-3). | Q1; §06 |
| R3 | `messages[].role` = `user` \| `assistant` | `messages[].role` | 1:1. Andere Rollen erreichen den Adapter nicht (§06); trifft dennoch eine ein, bricht der Adapter vor dem Versand ab. | Q1 |
| R4 | `messages[].content` (Text, transformiert) | `messages[].content` als String | 1:1 als String. Keine Inhaltsblöcke, keine Bilder, keine Dokumente. | Q1 |
| R5 | Reihenfolge und Anzahl (≤ 30) | `messages` | Reihenfolge unverändert. Aufeinanderfolgende Nachrichten gleicher Rolle führt der Anbieter selbst zusammen (Q1); der Adapter verändert sie nicht. | Q1 |
| R6 | letzte Nachricht | – | Muss Rolle `user` haben. Endet die Liste auf `assistant`, wertet der Anbieter das als Vorbefüllung der Antwort und weist es bei Modellen ohne diese Funktion mit 400 ab (Q1). Der Adapter bricht vor dem Versand ab (Änderungsvorschlag AV-2). | Q1 |
| R7 | serverseitige Systemvorlage (optional) | `system` (String, oberste Ebene) | Text der Vorlage aus der Serverkonfiguration der Route. Ohne Vorlage wird das Feld weggelassen. Nie aus Client-Daten, nie als Nachricht mit Rolle `system` in `messages`. | Q1; §06 |
| R8 | `stream: false` | `stream` | Konstante `false`, vom Adapter gesetzt, nicht aus der Anfrage übernommen. | Q1; §02 Schritt 7 |
| R9 | – (Routenprofil) | `thinking` | Nur aus dem Routenprofil, nie vom Client: weglassen, `{"type":"disabled"}` oder `{"type":"between_tools"}`, je nach Modell. Siehe Abschnitt 4.1. | Q6 |
| R10 | – (Routenprofil) | `output_config.effort` | Optional aus dem Routenprofil (`low` bis `max`). Kein `output_config.format`. | Q1 |
| R11 | – (Routenprofil) | `inference_geo` | Optional aus dem Routenprofil, passend zum `region_claim` der Route. Ohne Angabe gilt der Standard des Workspace; fehlt auch dieser, antwortet der Anbieter mit 400 `inference_geo_required` (Q1). Zulässige Werte und ihre Bedeutung: siehe `datenschutz-faktenblatt.md`. | Q1; §02 Schritt 6 |

Regeln zum Aufbau:

1. Serialisierung mit festem Feldsatz; ein Test vergleicht den am Fake Provider empfangenen Body gegen die Menge {`model`, `max_tokens`, `messages`, `system`, `stream`, `thinking`, `output_config`, `inference_geo`}. Jedes weitere Feld lässt den Test scheitern.
2. Der Systemtext der Vorlage wird wie jeder andere ausgehende Text der unabhängigen Nachprüfung unterzogen, bevor der Adapter ihn erhält (offen in GAP-A11/GAP-B08; hier nur als Voraussetzung festgehalten).
3. `model_id` wird in `model_routes` so gespeichert, wie der Anbieter sie für die Claude API ausweist. Laut Anbieter ist jede Modell-ID ein fester Stand, auch die IDs ohne Datum ab Generation 4.6 (Q5). Welche Modelle freigegeben werden, ist kein Entscheid dieses Dokuments.

### 4.1 `max_tokens` und Denkphase («Thinking»)

Sachstand laut Anbieter:

- Bei den Modellen ab Generation 5 ist die Denkphase ohne Angabe von `thinking` eingeschaltet; bei Opus 4.8, 4.7, 4.6 und Sonnet 4.6 ist sie ohne Angabe aus (Q6, Tabelle je Modell).
- Tokens der Denkphase zählen zu `max_tokens` und werden als Ausgabe-Tokens abgerechnet, auch wenn ihr Text nicht zurückgegeben wird (Q6).
- `thinking: {"type":"disabled"}` wird je nach Modell akzeptiert oder mit 400 abgewiesen. Bei Opus 5.5 und den Fable-Modellen lässt sich die Denkphase gar nicht abschalten. Sonnet 5.5 kennt stattdessen `{"type":"between_tools"}` (schaltet die vorgelagerte Denkphase ab; ohne Werkzeuge enthält die Antwort nur Text). Bei Opus 5 und Haiku 5.5 (`disabled`) sowie Sonnet 5.5 (`between_tools`) gilt das nur bei `effort` `high` oder tiefer; bei `xhigh` oder `max` folgt 400 (Q6). Die Models API zeigt die Unterstützung unter `capabilities.thinking.types.disabled.supported` bzw. `…between_tools.supported`; auch bei `true` kann eine unzulässige `effort`-Kombination abgewiesen werden (Q5).

Folge: Mit der Obergrenze 2048 aus §06 kann die sichtbare Antwort deutlich kürzer ausfallen als vom Client erwartet oder ganz fehlen (`stop_reason: "max_tokens"` ohne Textblock). Fehlt sie ganz, meldet der Adapter einen Fehler (6.3, Sonderfall 2).

| Option | Beschreibung | Bewertung |
|---|---|---|
| A | Routenprofil schaltet die Denkphase ab, wo das Modell es zulässt (`disabled` bzw. `between_tools`); nur solche Modelle werden für den MVP freigegeben | `max_tokens` des Clients begrenzt die sichtbare Antwort wie erwartet; Kosten planbar. **Empfehlung.** |
| B | Adapter sendet `max_tokens` = Client-Wert plus feste Reserve für die Denkphase | Weicht von §06 ab (Client-Limit wäre nicht mehr das Anbieter-Limit), höhere Kosten je Anfrage, sichtbare Länge nicht mehr hart begrenzt |
| C | Nichts tun, niedriges `effort` setzen | Einfach, aber abgeschnittene oder leere Antworten bleiben möglich |

**Änderungsvorschlag AV-3:** Das Routenprofil (`model_routes`) erhält die serverseitigen Felder `thinking_mode` und `effort`. Bei abgeschalteter Denkphase ist `effort` auf `high` oder tiefer begrenzt (siehe oben). Vor Freigabe einer Route prüft der Verbindungstest (§07 Model Routes) mit synthetischem Text, dass das Modell die Kombination annimmt. Option B nur per ADR.

## 5. Nie gesendete und nicht unterstützte Felder

Der Client kann diese Felder nicht auslösen: Das Gateway lehnt sie am Eingang ab (§06), und der Adapter kennt sie nicht.

| Gruppe | Anbieterfelder, die der Adapter nie sendet | Grund |
|---|---|---|
| Streaming | `stream: true` | §02 Schritt 7, §03 Output |
| Werkzeuge | `tools`, `tool_choice`, `mcp_servers`, `container` | Nicht im MVP (§06); der Anbieter kann sonst serverseitig Websuche, Webabruf oder Code ausführen |
| Bilder, Dateien | Inhaltsblöcke `image`, `document`, Datei-Referenzen | §06 |
| Ausgabeformat | `output_config.format` (strukturierte Ausgabe) | §06: `response_format` ausser Text wird abgelehnt |
| Sampling | `temperature`, `top_p`, `top_k` | In API-Version `2026-10-21` entfernt; eine Anfrage damit erhält 400 (Q4). Betrifft OP-API-01 Option B im API-Vertrag: Diese Werte könnten angenommen, aber für diese Route nicht weitergegeben werden. |
| Stopp-Sequenzen | `stop_sequences` | Kein kanonisches Feld im MVP |
| Zuordnung | `metadata.user_id` | Keine Benutzer- oder Mandantenkennung an den Anbieter (Annahme A-4) |
| Zwischenspeicher, Verlauf | `cache_control`, `thread`, `context_management` | Keine anbieterseitige Zustandshaltung über die Anfrage hinaus; Aufbewahrungsfragen im Datenschutz-Faktenblatt |
| Modellwechsel | `fallbacks` | Kein stiller Wechsel des Modells (Charter Abschnitt 9, §02 Schritt 6) |
| Dienstklasse | `service_tier`, `speed` | Nicht benötigt; Kostenwirkung ungeklärt |
| Vorbefüllung | letzte Nachricht mit Rolle `assistant` | siehe R6 |

**Annahme A-4:** Der Anbieter beschreibt `metadata.user_id` als undurchsichtige Kennung zur Missbrauchserkennung und rät von Namen, E-Mail-Adressen und Telefonnummern darin ab (Q1). Der MVP sendet das Feld nicht. Ob eine pseudonyme Kennung vertraglich erwartet wird, klärt die Anbieterfreigabe (rechtliche Prüfung erforderlich).

## 6. Abbildung der Antwort (Messages API → kanonisch)

### 6.1 Vorbedingungen (sonst blockieren)

Die Antwort wird vollständig im Speicher gepuffert und erst dann ausgewertet (§02 Schritt 7). Jede Verletzung führt zu `502 PROVIDER_ERROR` ohne Antwortinhalt und ohne Anbietertext; der Versand ist dann bereits erfolgt und wird im Audit vermerkt (§03 Fail closed).

1. HTTP-Status 200. Andere Status: siehe `fehler-limits-wiederholungen.md`.
2. `content-type` beginnt mit `application/json`; Body ist gültiges JSON ohne doppelte Schlüssel und innerhalb der konfigurierten Maximalgrösse.
3. `type` = `"message"` und `role` = `"assistant"` (Q1).
4. `stop_reason` ist ein bekannter Wert aus Tabelle 6.3. Laut Anbieter ist das Feld ohne Streaming nie `null` (Q1).
5. `content` ist eine Liste; jeder Block hat einen Typ aus Tabelle 6.2.

Zusätzliche, dem Adapter unbekannte Felder auf oberster Ebene oder in `usage` werden ignoriert und nie weitergegeben. Der Anbieter behält sich vor, innerhalb einer API-Version Ausgabefelder und neue Werte aufzählungsartiger Felder zu ergänzen (Q4). Unbekannte Werte in `stop_reason` oder unbekannte Blocktypen führen deshalb zum Blockieren, nicht zum Durchreichen.

### 6.2 Inhaltsblöcke

| Blocktyp des Anbieters | Verhalten | Begründung |
|---|---|---|
| `text` | Feld `text` übernehmen. Mehrere Textblöcke werden in Reihenfolge ohne Trennzeichen verkettet. | Q1 |
| `text` mit nicht leerem `citations` | blockieren | Ohne Dokumente nicht erwartbar (Q1); unerwarteter Antwortteil |
| `thinking`, `redacted_thinking` | verwerfen: nicht weitergeben, nicht protokollieren, nicht prüfen | Bei eingeschalteter Denkphase regulärer Bestandteil; mit Standardanzeige ist das Textfeld leer (Q6). Siehe AV-4. |
| `tool_use`, `server_tool_use`, `web_search_tool_result`, `web_fetch_tool_result`, `code_execution_tool_result`, `bash_code_execution_tool_result`, `text_editor_code_execution_tool_result`, `tool_search_tool_result`, `container_upload` | blockieren | §03 Output: Toolcalls und nicht unterstützte Outputtypen blockieren |
| jeder andere oder fehlende Typ | blockieren | §03 Output |

**Änderungsvorschlag AV-4 (Präzisierung zu §03 Output):** «Nicht unterstützte Outputtypen blockieren» würde wörtlich auch `thinking`-Blöcke treffen und jede Antwort eines Modells mit Denkphase sperren. Vorschlag: Denkblöcke gelten nicht als Output, sie werden im Adapter verworfen und verlassen ihn nie. Ein Denkblock mit nicht leerem Textfeld wird ebenfalls verworfen, zusätzlich als Metrik gezählt (der Adapter fordert nie eine Zusammenfassung an). Mit Option A aus 4.1 treten Denkblöcke im Normalfall nicht auf.

### 6.3 Stop-Gründe → `finish_reason`

Zulässige kanonische Werte laut Vertrag: `stop`, `length`, `content_filter`.

| `stop_reason` (Q1, Q7) | Kanonisch | Verhalten |
|---|---|---|
| `end_turn` | `stop` | Text an Output-Filter übergeben |
| `max_tokens` | `length` | Text an Output-Filter übergeben; Antwort ist abgeschnitten |
| `model_context_window_exceeded` | `length` | wie `max_tokens`; laut Anbieter als abgeschnitten zu behandeln (Q7) |
| `refusal` | `content_filter` | Vorhandenen Text an Output-Filter übergeben, sonst `content` = leerer String. `stop_details` (Kategorie, Erläuterung) nicht an den Client; nur die Kategorie als Metrik-Label aus fester Werteliste, unbekannte Kategorie als `other`. HTTP-Status der Gateway-Antwort bleibt 200 (Annahme A-5). |
| `stop_sequence` | – | blockieren: der Adapter sendet keine Stopp-Sequenzen, der Wert ist unerwartet |
| `tool_use` | – | blockieren (§03 Output) |
| `pause_turn` | – | blockieren: tritt nur bei serverseitigen Werkzeugen auf (Q7) |
| unbekannt oder `null` | – | blockieren |

Sonderfälle:

1. Kein Textblock oder leerer Gesamttext bei `end_turn`: siehe OP-3.
2. Kein Textblock oder leerer Gesamttext bei `max_tokens` oder `model_context_window_exceeded`: ebenfalls blockieren, Grundcode `response_schema` (502 `PROVIDER_ERROR`). Das tritt vor allem auf, wenn ein Modell mit Denkphase das Limit schon beim Denken aufbraucht (4.1). Ein leerer Text mit `finish_reason` = `length` erschiene im Client als leere Antwort ohne Hinweis. Der OpenAI-Adapter verfährt gleich (dort 5.3, Fall F7).
3. Abgeschnittene Antworten können angeschnittene Werte enthalten, die Prüfziffernregeln nicht mehr erkennen. Das ist Sache des Output-Filters (Gap-Analyse B, Szenario S6), nicht des Adapters.

### 6.4 Übrige Felder und Token-Nutzung

| Anbieterfeld | Kanonisches Feld | Regel |
|---|---|---|
| `id` | – | Nicht an den Client. Kanonisches `id` ist die `request_id` des Gateways (§06). |
| Antwort-Kopfzeile `request-id` (Q2) | – | Als technische Referenz im Audit zulässig (kein Inhalt); nicht an den Client |
| `model` | `model` = Alias | Der Client erhält den Alias der Anfrage. Der Anbieterwert wird mit der `model_id` der Route verglichen; bei Abweichung blockieren (Annahme A-6). |
| `role` | `choices[0].message.role` = `assistant` | Konstante |
| verketteter Text | `choices[0].message.content` | erst nach Output-Filter (§03) |
| – | `choices[0].index` = 0, `object` = `chat.completion`, `created` | vom Gateway gesetzt; genau eine Auswahl |
| `usage.input_tokens` + `usage.cache_creation_input_tokens` + `usage.cache_read_input_tokens` | `usage.prompt_tokens` | Summe; `null` zählt als 0. Laut Anbieter ist die gesamte Eingabe die Summe dieser drei Felder (Q1). Ohne `cache_control` sind die Cache-Felder erwartungsgemäss 0. |
| `usage.output_tokens` | `usage.completion_tokens` | 1:1. Enthält die Tokens der Denkphase (Q6) und ist laut Anbieter auch bei leerer Antwort grösser als 0 (Q1). |
| – | `usage.total_tokens` | Summe der beiden Werte |
| `usage.output_tokens_details.thinking_tokens` | – | Nicht an den Client; optional als interne Kennzahl |
| `usage.inference_geo` | – | Nicht an den Client. Vergleich mit dem `region_claim` der Route; bei Abweichung Antwort sperren und Alarm «unerwartete Region» (Annahme A-7). |
| `stop_sequence`, `stop_details`, `diagnostics`, weitere | – | verworfen |

Regel zu `usage` (§06 «Usage nur wenn Provider liefert, sonst weglassen»): Fehlt `usage`, oder sind `input_tokens` bzw. `output_tokens` keine nicht negativen Ganzzahlen, lässt der Adapter das kanonische `usage` ganz weg und erhöht eine Metrik. Es werden keine Werte geschätzt. Dieselben Zahlen gehen an `usage_daily.tokens_in` und `tokens_out` (§05); fehlen sie, wird nur die Anfrage gezählt.

## 7. Abgrenzung: OpenAI-Kompatibilitätsschicht des Anbieters

Der Anbieter bietet `POST /v1/chat/completions` unter der Basis-URL `https://api.anthropic.com/v1/` an (Q3). Die Abbildung wäre fast 1:1, der Adapter nutzt sie trotzdem nicht.

| Kanonisch | Kompatibilitätsschicht (Q3) | Bewertung |
|---|---|---|
| Systemvorlage | Nachricht mit Rolle `system`; wird vom Anbieter in das Feld `system` gehoben und verkettet | gleichwertig |
| `max_tokens` | `max_tokens` oder `max_completion_tokens`, beide unterstützt | gleichwertig |
| `stream: false` | unterstützt | gleichwertig |
| Textausgabe | `response_format: text` wird mit 400 abgewiesen; Feld muss fehlen | Stolperfalle |
| `finish_reason`, `usage.*` | unterstützt; `choices` hat immer Länge 1 | Zuordnung der Stop-Gründe zu `finish_reason` ist dort nicht tabelliert (UNVERIFIZIERT) |
| Ablehnung durch das Modell | `choices[].message.refusal` ist «always empty» | Ablehnungen nicht sauber erkennbar |
| `metadata`, `user`, `store`, `seed` u. a. | werden stillschweigend ignoriert | Stille Toleranz passt schlecht zu einer Allowlist-Prüfung |
| Fehler | OpenAI-Format; Meldungstexte laut Anbieter nur für Protokoll und Fehlersuche | – |

Gründe gegen die Nutzung: (1) Einstufung durch den Anbieter als Test- und Vergleichsschicht, nicht als dauerhafte Produktionslösung (Q3); (2) Stop-Gründe, Ablehnungen und `inference_geo` sind dort nicht oder nur verkürzt sichtbar; (3) die Steuerung der Denkphase weicht ab (`adaptive` wird mit 400 abgewiesen, Q3). Die Schicht bleibt eine Rückfalloption für ADR-011, falls nur ein OpenAI-förmiger Adapter gebaut werden soll.

## 8. Beispielpaar (synthetisch)

Route des Beispiels: Alias `approved-general` → `model_id` `claude-haiku-5-5` (Beispielwert aus Q5, keine Modellempfehlung), Systemvorlage vorhanden, `thinking_mode` = `disabled`.

**8.1 Kanonische Anfrage des Clients** (vor Prüfung; Kopfzeile `Authorization: Bearer <gateway-token>`):

```json
{"model":"approved-general","messages":[{"role":"user","content":"Formuliere eine kurze Terminbestätigung an Demo Person, demo@example.test."}],"max_tokens":500,"stream":false}
```

**8.2 Anfrage an den Anbieter** (nach Transformation; Kopfzeilen `content-type: application/json`, `anthropic-version: 2026-10-21`, `x-api-key: <Anbieter-Schlüssel aus Secret Store>`):

```json
{"model":"claude-haiku-5-5","max_tokens":500,"stream":false,"thinking":{"type":"disabled"},"system":"Du formulierst geschäftliche Kurztexte auf Deutsch. Zeichenfolgen in eckigen Klammern wie [PERSON_1] sind Platzhalter und werden unverändert übernommen.","messages":[{"role":"user","content":"Formuliere eine kurze Terminbestätigung an [PERSON_1], [EMAIL_1]."}]}
```

**8.3 Antwort des Anbieters** (gekürzt auf die ausgewerteten Felder; Kennung erfunden):

```json
{"id":"msg_synthetic_0001","type":"message","role":"assistant","model":"claude-haiku-5-5","content":[{"type":"text","text":"Guten Tag [PERSON_1]\n\nGerne bestätigen wir Ihren Termin. Die Einladung senden wir an [EMAIL_1]."}],"stop_reason":"end_turn","stop_sequence":null,"stop_details":null,"usage":{"input_tokens":61,"output_tokens":27,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}
```

**8.4 Kanonische Antwort an den Client** (nach Output-Filter; Kopfzeilen gemäss §06):

```json
{"id":"req_example","object":"chat.completion","created":1797249600,"model":"approved-general","choices":[{"index":0,"message":{"role":"assistant","content":"Guten Tag [PERSON_1]\n\nGerne bestätigen wir Ihren Termin. Die Einladung senden wir an [EMAIL_1]."},"finish_reason":"stop"}],"usage":{"prompt_tokens":61,"completion_tokens":27,"total_tokens":88}}
```

Die Platzhalter bleiben in der Antwort stehen; eine Rückersetzung gibt es im MVP nicht (§03 Transformation). Die vier JSON-Beispiele wurden mit `python3 -c "import json,re,sys; [json.loads(b) for b in re.findall(r'\x60{3}json\n(.*?)\n\x60{3}', open(sys.argv[1]).read(), re.S)]"` auf gültige Syntax geprüft (Ergebnis: vier Blöcke, kein Fehler).

## 9. Annahmen und Änderungsvorschläge im Überblick

| ID | Art | Inhalt |
|---|---|---|
| AV-1 | Änderungsvorschlag | Nativer Anthropic-Adapter statt nur ein OpenAI-förmiger Adapter (Abschnitt 1) |
| AV-2 | Änderungsvorschlag | Letzte Nachricht muss Rolle `user` haben; sonst `400 INVALID_REQUEST` bereits im Eingangsschema, damit die Regel anbieterunabhängig gilt (R6). §06 regelt die Reihenfolge der Rollen nicht. |
| AV-3 | Änderungsvorschlag | Routenprofil um `thinking_mode` und `effort` erweitern (4.1) |
| AV-4 | Änderungsvorschlag | Denkblöcke verwerfen statt blockieren (6.2) |
| A-1 | Annahme | Direkter HTTP-Aufruf ohne Anbieter-SDK (Abschnitt 2) |
| A-2 | Annahme | `accept` und neutraler `user-agent` werden gesendet; vom Anbieter nicht verlangt |
| A-3 | Annahme | Das Gateway setzt bei fehlendem `max_tokens` einen serverseitigen Standardwert innerhalb 1 bis 2048, bevor der Adapter aufgerufen wird. Der Wert ist im API-Vertrag festzulegen (GAP-B06). D1: 2048, die Obergrenze, weil die Denkphase mitzählt (4.1). |
| A-4 | Annahme | `metadata.user_id` wird nicht gesendet (Abschnitt 5) |
| A-5 | Annahme | Eine Ablehnung des Modells ist eine gültige Antwort mit `finish_reason: content_filter`, kein `POLICY_BLOCKED` und kein Anbieterfehler |
| A-6 | Annahme | Das Antwortfeld `model` entspricht bei festen Modell-IDs der gesendeten ID. Nicht ausdrücklich dokumentiert (UNVERIFIZIERT); im Verbindungstest der Route zu prüfen. |
| A-7 | Annahme | `usage.inference_geo` ist für jede Route befüllt und mit `region_claim` vergleichbar. Das Feld ist als «string or null» dokumentiert (Q1); bei `null` siehe OP-4. |

## 10. Quellen

| Kürzel | Quelle (offizielle Anbieterdokumentation), abgerufen am 14.12.2026 |
|---|---|
| Q1 | Messages API, Referenz «Create a Message»: https://platform.claude.com/docs/en/api/messages/create |
| Q2 | API-Übersicht (Basis-URL, Kopfzeilen, Antwort-Kopfzeilen, Grössenlimits): https://platform.claude.com/docs/en/api/overview |
| Q3 | OpenAI SDK compatibility: https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk (frühere Adresse `…/docs/en/api/openai-sdk` leitet dorthin weiter) |
| Q4 | API-Versionen: https://platform.claude.com/docs/en/api/versioning |
| Q5 | Modellübersicht und Models API: https://platform.claude.com/docs/en/models/overview (frühere Adresse `…/docs/en/about-claude/models/overview` leitet dorthin weiter) |
| Q6 | Thinking: https://platform.claude.com/docs/en/build-with-claude/thinking |
| Q7 | Stop-Gründe: https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons |
| Q8 | Skill `claude-api` (lokale Referenz des Anbieters, Stand laut Skill 03.11.2026); nur für A-1 verwendet und dort als unverifiziert markiert |

Hinweis zur Prüftiefe: Q1 und Q7 sind sehr lange Seiten und wurden abschnittsweise ausgewertet (Anfrageparameter, Antwortschema, Stop-Gründe, `usage`). Die Liste der Blocktypen in 6.2 stammt aus dem Antwortschema von Q1. Es wurde kein echter Aufruf gegen die Anbieter-API ausgeführt; alle Aussagen beruhen auf der Dokumentation.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Welche Auth-Kopfzeile nutzt der Adapter? | A: `x-api-key`. B: `Authorization: Bearer <Anbieter-Schlüssel>`. Der Anbieter nennt B als reguläre Form und A als «Legacy fallback» (Q2). | A für den MVP, weil die Kopfzeile `Authorization` damit im Adapter gar nicht vorkommt und eine Verwechslung mit dem Client-Token ausgeschlossen ist. Bei Abkündigung von A Wechsel auf B per Release; im Faktenblatt beobachten. |
| OP-2 | Umgang mit der Denkphase bei `max_tokens` ≤ 2048 | Optionen A bis C in 4.1 | A, zusammen mit AV-3 |
| OP-3 | Leere Antwort bei `end_turn` | A: als leeren Text mit `finish_reason: stop` zurückgeben. B: `502 PROVIDER_ERROR`. | B: Für den Client ist ein leerer Erfolg nicht von einem Filterergebnis unterscheidbar. Die Nutzung wird in beiden Fällen gezählt. |
| OP-4 | `usage.inference_geo` fehlt oder ist `null` | A: Antwort sperren. B: zulassen und Metrik erhöhen. | Vor Entscheid im Verbindungstest messen, ob das Feld für die freigegebenen Modelle immer geliefert wird. Bis dahin B mit Alarm; Routen mit Regionszusage erst nach Klärung freigeben (rechtliche Prüfung erforderlich). |
| OP-5 | Pseudonyme Kennung in `metadata.user_id` | A: nie senden. B: zufällige Kennung je Mandant. | A bis zur Anbieterfreigabe (LEG-01); rechtliche Prüfung erforderlich. |
| OP-6 | AV-1 bis AV-4 | annehmen, ändern oder ablehnen | Entscheid in ADR-011 und im API-Vertrag; AV-4 zusätzlich mit dem Security-Track abstimmen |
| OP-7 | Vertragstest gegen die echte API | Der Adapter ist bisher nur gegen die Dokumentation spezifiziert. | Nach Anbieterfreigabe ein manuell ausgelöster Verbindungstest mit synthetischem Text; in der CI ausschliesslich Fake Provider (§08). |
