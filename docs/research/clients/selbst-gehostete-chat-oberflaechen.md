# Selbst gehostete Chat-Oberflächen mit frei wählbarer Basis-URL

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Data Plane, §06 Fehlervertrag, §07 User Journey, §03 Output/Fail closed; `docs/architecture/api-vertrag.md` Abschnitt 6.4; `docs/design/api/chat-completions.md`

## 1. Zweck und Massstab

Dieses Dokument prüft, ob verbreitete Chat-Oberflächen, die ein Unternehmen selbst betreibt oder lokal installiert, auf das Gateway umgestellt werden können. Für KMU ist das der naheliegendste Ersatz für die Endkunden-Chats der Anbieter, die sich nicht durch das Gateway leiten lassen (Charter §9).

Massstab ist die MVP-Schnittstelle aus Master v0.2 §06, präzisiert in `api-vertrag.md` 6.4:

| Nr. | Anforderung des Gateways | Folge für eine Oberfläche |
|---|---|---|
| M1 | `POST /v1/chat/completions`, `GET /v1/models` unter einer Basis-URL | Basis-URL frei einstellbar, Pfad `/chat/completions` angehängt |
| M2 | `Authorization: Bearer <gateway-token>` | Schlüsselfeld nimmt das Gateway-Token auf, nie einen Anbieter-Schlüssel |
| M3 | nur Rollen `user` und `assistant` | jede `system`-Nachricht führt zu 400 `INVALID_REQUEST` |
| M4 | `stream` nur `false` oder weggelassen | eine Oberfläche, die immer streamt, erhält nur 400 |
| M5 | keine `tools`, keine Bilder, keine Dateien, keine Content-Part-Arrays | Werkzeuge, Websuche, Bild- und Datei-Upload müssen aus sein |
| M6 | unbekannte Felder werden abgelehnt (auch `temperature`, `top_p`, `user`, `stop`, `stream_options`, `max_completion_tokens`) | jedes zusätzlich gesendete Feld führt zu 400 |
| M7 | `max_tokens` ≤ 2048, ≤ 30 Nachrichten, Body ≤ 64 KiB | lange Verläufe scheitern; Oberfläche muss Verlauf begrenzen |
| M8 | Hintergrundanfragen (Titel, Tags, Folgefragen) sind normale Anfragen | sie müssen M3 bis M7 ebenfalls einhalten oder abgeschaltet sein |

Einstufung:

| Stufe | Bedeutung |
|---|---|
| abgedeckt | Standardkonfiguration hält M1 bis M8 ein |
| mit Zusatzmassnahme abgedeckt | M1 bis M8 lassen sich durch dokumentierte Einstellungen einhalten |
| im MVP nicht abdeckbar | mindestens eine Unverträglichkeit ist nicht abschaltbar oder nicht belegt abschaltbar; erst mit einem Änderungsvorschlag (Abschnitt 6) abdeckbar |

Methode: offizielle Dokumentation und, wo die Dokumentation schweigt, Quelltext des Haupt-Branches (nur gelesen, nichts ausgeführt). Ein Mitschnitt echter Anfragen gegen einen Test-Endpunkt war im Feinkonzept nicht zulässig (Charter §10 Regel 2: keine Netzwerkdienste starten). Jede Einstufung «mit Zusatzmassnahme abgedeckt» ist deshalb eine **Annahme bis zur Messung** (OP-SH-01). Versionsnummern konnten nicht ermittelt werden (Release-Schnittstelle des Code-Hosters aus der Arbeitsumgebung nicht erreichbar); Quelltextaussagen beziehen sich auf den Haupt-Branch am Abrufdatum.

## 2. Übersicht

| Werkzeug | Lizenz | Ort der Basis-URL | Schlüsselfeld | Streaming abschaltbar | `system` vermeidbar | Einstufung |
|---|---|---|---|---|---|---|
| Open WebUI | Open WebUI License: BSD-3-Clause-Text mit Zusatzklausel zur Marke [Q5] | Umgebungsvariable `OPENAI_API_BASE_URL` [Q1]; im Admin-Bereich unter Verbindungen (Menüpfad UNVERIFIZIERT (Modellwissen)) | `OPENAI_API_KEY` [Q1] | ja, Modellparameter `stream_response` [Q2] | ja, mit Einstellungen (Abschnitt 3.1) [Q1][Q4] | mit Zusatzmassnahme abgedeckt (Annahme bis Messung) |
| LibreChat | MIT [Q9] | `librechat.yaml`, `endpoints.custom[].baseURL` [Q6] | `endpoints.custom[].apiKey` [Q6] | nein, nicht dokumentiert [Q6][Q8] | teilweise: Titelanfrage per `titleMessageRole` [Q6]; sonst UNVERIFIZIERT | im MVP nicht abdeckbar |
| AnythingLLM | MIT [Q13] | Settings, Anbieter «Generic OpenAI», Feld Base URL [Q10]; Variable `GENERIC_OPEN_AI_BASE_PATH` [Q12] | Variable `GENERIC_OPEN_AI_API_KEY` [Q12] | ja, `GENERIC_OPENAI_STREAMING_DISABLED="true"` [Q11][Q12] | nein, `system` wird immer gesendet [Q12] | im MVP nicht abdeckbar; mit ÄV-SH-01 abdeckbar |
| LobeChat (LobeHub) | LobeHub Community License, auf Apache 2.0 aufbauend mit Zusatzbedingungen [Q16] | Variable `OPENAI_PROXY_URL` [Q14]; Settings → Model Providers → «+», Feld Proxy URL [Q15] | `OPENAI_API_KEY` [Q14]; Feld API Key [Q15] | nicht dokumentiert [Q14][Q15] | UNVERIFIZIERT (Modellwissen) | im MVP nicht abdeckbar |
| Jan (Desktop) | Apache 2.0 [Q19] | Settings → Model Providers → Add Provider, Feld Base URL [Q18] | Feld API key (Pflicht) [Q18] | nicht dokumentiert [Q18] | UNVERIFIZIERT (Modellwissen) | im MVP nicht abdeckbar |
| Chatbox (Desktop) | GPL-3.0 (Community-Repository) [Q21] | Settings → Model Provider → Add, Felder API Host und API Path [Q20] | Feld API Key [Q20] | nicht dokumentiert [Q20] | UNVERIFIZIERT (Modellwissen) | im MVP nicht abdeckbar |

Lesehilfe: «nicht dokumentiert» heisst, dass die geprüften Quellen keine Einstellung nennen. Es heisst nicht, dass es sie sicher nicht gibt. Bis zum Beleg gilt sie als nicht vorhanden (fail closed).

Gemeinsame Beobachtungen:

1. Alle sechs Werkzeuge erlauben eine frei wählbare Basis-URL und ein frei wählbares Schlüsselfeld. M1 und M2 sind kein Hindernis.
2. Alle sechs lesen eine Modellliste unter `{Basis-URL}/models` oder bieten einen Abruf dafür an [Q1][Q6][Q15][Q18][Q20]. `GET /v1/models` liefert nur freigegebene Aliasse; das passt. Das Token braucht dafür den Scope `models:read` (`api-vertrag.md`, API-ABW-04).
3. Das grösste Hindernis ist Streaming (M4), das zweitgrösste die `system`-Rolle (M3). Beides deckt sich mit `api-vertrag.md` 6.4, Folgerung 2.
4. Sampling-Felder wie `temperature` (M6) senden mehrere Oberflächen standardmässig oder sobald eine Voreinstellung gesetzt ist. `api-vertrag.md` 6.4, Folgerung 4, schlägt bereits vor, `temperature`, `top_p` und `n` zuzulassen. Dieses Dokument stützt den Vorschlag, wiederholt ihn aber nicht als eigenen.

## 3. Unverträglichkeiten und Zusatzmassnahmen je Werkzeug

### 3.1 Open WebUI

| Unverträglichkeit | Beleg | Zusatzmassnahme |
|---|---|---|
| Streaming ist Standard: `stream` wird aus Modellparameter, Chat-Parameter oder Benutzereinstellung `stream_response` gelesen, sonst `true` | [Q2] Chat.svelte | Im Admin-Bereich je freigegebenem Modell den erweiterten Parameter für gestreamte Antworten auf aus setzen (Parametername `stream_response`; UI-Bezeichnung UNVERIFIZIERT (Modellwissen)) |
| `system`-Nachricht, sobald eine Systemvorlage am Modell oder in den Benutzereinstellungen gesetzt ist | [Q2], [Q4] payload.py `apply_system_prompt_to_body` | Keine Systemvorlage am Modell; `USER_PERMISSIONS_CHAT_CONTROLS=False` oder `USER_PERMISSIONS_CHAT_SYSTEM_PROMPT=False`, damit Nutzende keine eigene setzen [Q1] |
| Erinnerungen werden in den System-Kontext eingefügt (`ENABLE_MEMORIES` und `ENABLE_MEMORY_SYSTEM_CONTEXT` standardmässig `True`) | [Q1] | `ENABLE_MEMORIES=False` |
| Hintergrundanfragen: Titel, Tags und Folgefragen standardmässig an (`True`), Abfrage-Erzeugung für Dokumentsuche an | [Q1] | `ENABLE_TITLE_GENERATION=False`, `ENABLE_TAGS_GENERATION=False`, `ENABLE_FOLLOW_UP_GENERATION=False`, `ENABLE_RETRIEVAL_QUERY_GENERATION=False`; `ENABLE_AUTOCOMPLETE_GENERATION` bleibt `False` (Standard) |
| Werkzeuge: im nativen Modus wird `tools` gesendet, sobald Werkzeuge ausgewählt sind; Code-Interpreter standardmässig an | [Q4] middleware.py; [Q1] `ENABLE_CODE_INTERPRETER` `True` | `ENABLE_CODE_INTERPRETER=False`; keine Werkzeuge oder Funktionen installieren; `ENABLE_WEB_SEARCH` bleibt `False` (Standard) [Q1] |
| Bilder und Dateien: Bilder gehen als Content-Part-Array (`image_url`); Datei-Upload standardmässig erlaubt | [Q2]; [Q1] `USER_PERMISSIONS_CHAT_FILE_UPLOAD` `True` | `USER_PERMISSIONS_CHAT_FILE_UPLOAD=False`, `USER_PERMISSIONS_CHAT_WEB_UPLOAD=False`; `ENABLE_IMAGE_GENERATION` bleibt `False` (Standard) |
| Sampling-Felder (`temperature`, `top_p`, `seed`, `stop` usw.) werden aus Modellparametern übernommen | [Q4] payload.py `apply_model_params_to_body_openai` | Keine erweiterten Parameter am Modell setzen; `USER_PERMISSIONS_CHAT_PARAMS=False` [Q1]. Ob ohne gesetzte Parameter trotzdem `stop` gesendet wird: UNVERIFIZIERT, Messung OP-SH-01 |
| `stream_options` bei nicht streamender Anfrage | [Q3]: wird entfernt, wenn `stream` nicht `true` ist | keine nötig |
| `max_tokens` wird nicht begrenzt | UNVERIFIZIERT (Modellwissen) | Am Modell `max_tokens` höchstens 2048 setzen oder leer lassen (Standardwert der Route gilt) |
| Ollama-Anbindung standardmässig an (`ENABLE_OLLAMA_API` `True`) | [Q1] | `ENABLE_OLLAMA_API=False`, damit keine zweite, ungeprüfte Modellquelle sichtbar ist |
| Umgebungsvariablen wirken nach dem ersten Start nicht mehr, weil gespeicherte Einstellungen Vorrang haben (`ENABLE_PERSISTENT_CONFIG` `True`) | [Q1] | Werte im Admin-Bereich prüfen oder `ENABLE_PERSISTENT_CONFIG=False` setzen |
| Weitergabe von Name und E-Mail der angemeldeten Person an den Endpunkt möglich (`ENABLE_FORWARD_USER_INFO_HEADERS`) | [Q1], Standard `False` | auf `False` lassen; das Gateway wertet solche Header nicht aus |
| Lange Verläufe überschreiten 30 Nachrichten oder 64 KiB | §06 | Nutzende auf neue Unterhaltung hinweisen; Antwort 400 bzw. 413 ist erwartetes Verhalten |

Restrisiko: Open WebUI hat viele Zusatzfunktionen (Wissensdatenbanken, Pipelines, Filterfunktionen), die eigene Systemtexte oder Felder einfügen können. Die Liste oben ist nicht abschliessend. Die Einstufung gilt nur für eine Installation, die nach Abschnitt 5.1 eingerichtet und nach OP-SH-01 gemessen wurde.

### 3.2 LibreChat

| Unverträglichkeit | Beleg | Zusatzmassnahme |
|---|---|---|
| Standard-Body enthält `"stream": true` und `"user"` | [Q7] | `user` lässt sich mit `dropParams: ["user"]` entfernen [Q6]. Für `stream` nennt die Dokumentation keine Abschaltung; `streamRate: 0` schaltet nur die Glättung ab [Q8]. Ob `dropParams: ["stream"]` wirkt: UNVERIFIZIERT |
| Titelanfrage standardmässig an, Rolle standardmässig `system` | [Q6] `titleConvo`, `titleMessageRole` (Standard `"system"`) | `titleConvo: false` oder `titleMessageRole: "user"` |
| `system`-Nachricht bei gesetzten Anweisungen oder Voreinstellungen | [Q7] erwähnt `system`-Rolle im Zusammenhang mit Voreinstellungen; Standardverhalten UNVERIFIZIERT | keine Voreinstellungen mit Anweisungen anbieten |
| Bilder werden gesendet, solange `vision` nicht gesetzt ist | [Q6] `vision`: «Not set (images are sent)» | `vision: false` |
| Modellliste | [Q6] `models.fetch` | `fetch: true` oder Aliasse unter `models.default` fest eintragen |

Einstufung: im MVP nicht abdeckbar, weil Streaming nicht belegt abschaltbar ist. Mit ÄV-SH-02 (Abschnitt 6) wäre LibreChat voraussichtlich mit Zusatzmassnahme abdeckbar.

### 3.3 AnythingLLM

| Unverträglichkeit | Beleg | Zusatzmassnahme |
|---|---|---|
| `system`-Nachricht wird bei jeder Chat-Anfrage als erste Nachricht gesendet (Systemvorlage plus Kontext aus Dokumenten) | [Q12] `constructPrompt` | keine im MVP; erst mit ÄV-SH-01 |
| Streaming Standard | [Q12] `streamingEnabled` | `GENERIC_OPENAI_STREAMING_DISABLED="true"` [Q11] |
| `temperature` wird mitgesendet | [Q12] `temperatureParam(temperature)` in beiden Aufrufpfaden; ob bei leerem Wert weggelassen: UNVERIFIZIERT | erst mit dem Vorschlag aus `api-vertrag.md` 6.4, Folgerung 4 |
| `max_tokens` Standard 1024 | [Q10] `GENERIC_OPEN_AI_MAX_TOKENS` | Wert ≤ 2048 lassen |
| `stream_options` nur bei `GENERIC_OPEN_AI_REPORT_USAGE="true"` | [Q12] | Variable nicht setzen |
| Dokument-Upload und Agentenfunktionen | UNVERIFIZIERT (Modellwissen) | in den Arbeitsbereichen nicht verwenden; Dateien sind nicht im MVP (Charter §3 Nr. 6) |

### 3.4 LobeChat (LobeHub)

| Unverträglichkeit | Beleg | Zusatzmassnahme |
|---|---|---|
| Streaming | keine Einstellung dokumentiert [Q14][Q15] | keine belegte |
| Automatische Themenbenennung über ein eigenes «System-Agent»-Modell | Sekundärquelle [Q17] | abschalten oder auf einen Gateway-Alias setzen (Menü UNVERIFIZIERT) |
| `system`-Nachricht bei Agenten mit Rollenbeschreibung | UNVERIFIZIERT (Modellwissen) | Agenten ohne Rollenbeschreibung |
| «Use client-side request mode»: Browser sendet direkt an die Basis-URL | [Q15] | aus lassen; sonst muss das Gateway aus jedem Browser erreichbar sein und das Token liegt im Browser |
| Lizenz mit Zusatzbedingungen zu kommerzieller Nutzung | [Q16] | vor Empfehlung an Kunden prüfen (OP-SH-04) |

### 3.5 Jan und 3.6 Chatbox (Desktop-Anwendungen)

| Unverträglichkeit | Jan | Chatbox |
|---|---|---|
| Streaming | nicht dokumentiert [Q18] | nicht dokumentiert [Q20] |
| `system`-Nachricht aus Assistenten- bzw. Standardvorlage | UNVERIFIZIERT (Modellwissen) | UNVERIFIZIERT (Modellwissen) |
| Werkzeuge | je Modell unter Capabilities einschaltbar; aus lassen [Q18] | UNVERIFIZIERT |
| Titel-Erzeugung | UNVERIFIZIERT | UNVERIFIZIERT |
| Modellliste | beim Speichern Abruf von `{base_url}/models` [Q18] | Abruf per «Fetch» bzw. manuelle Eingabe, danach «Check» [Q20] |
| Pfad | Basis-URL mit `/v1` [Q18] | API Host plus API Path, Standard `/v1/chat/completions` [Q20] |

Besonderheit beider: Sie laufen auf dem Endgerät, nicht auf einem Server. Jede Person braucht ein eigenes Gateway-Token, das auf dem Gerät gespeichert ist (Speicherort UNVERIFIZIERT). Das erlaubt eine Zuordnung je Person, vergrössert aber die Zahl der Stellen, an denen ein Token abfliessen kann.

## 4. Pflichthinweise für Kunden

1. **Verläufe und Protokolle liegen ausserhalb des Gateways.** Das Gateway speichert keine Prompts und Antworten, und der Gateway-Webchat hält den Verlauf nur im Browser-RAM (Master v0.2 §07 User Journey Schritt 2). Diese Zusage gilt für fremde Oberflächen nicht. Sie speichern Unterhaltungen in eigenen Datenbanken oder auf dem Gerät, zum Beispiel Open WebUI standardmässig in SQLite (`DATABASE_URL` Standard `sqlite:///${DATA_DIR}/webui.db`) [Q1]. Für die übrigen Werkzeuge ist der Speicherort UNVERIFIZIERT (Modellwissen: LibreChat in MongoDB, AnythingLLM in einer eigenen Datenbank, LobeChat im Browser oder in PostgreSQL, Jan und Chatbox lokal auf dem Gerät). Diese Verläufe enthalten die **Originaltexte vor der Pseudonymisierung**. Aufbewahrung, Zugriffsschutz, Löschung und Sicherung verantwortet der Betreiber der Oberfläche, nicht das Gateway.
2. Open WebUI bietet temporäre Chats (`USER_PERMISSIONS_CHAT_TEMPORARY`, Standard `True`) [Q1]. Ob temporäre Chats nirgends gespeichert werden, ist nicht belegt; sie ersetzen den Hinweis in Punkt 1 nicht.
3. Anwendungsprotokolle der Oberflächen (Fehler-, Zugriffs-, Debug-Logs) können Prompt-Inhalte enthalten. Das ist pro Werkzeug UNVERIFIZIERT und vom Betreiber zu prüfen.
4. **Direkte Anbieter-Schlüssel umgehen das Gateway.** Ist in der Oberfläche zusätzlich ein Schlüssel eines KI-Anbieters oder eine zweite Verbindung (zum Beispiel Ollama, eigene Verbindungen der Nutzenden, «user_provided»-Schlüssel in LibreChat [Q6]) eingetragen, laufen Anfragen an diesem Modell ohne Prüfung direkt zum Anbieter. Regel: In der Oberfläche ist ausschliesslich die Gateway-Verbindung eingetragen; Nutzende dürfen keine eigenen Verbindungen anlegen. Das Gateway kann diese Umgehung nicht erkennen.
5. Eine serverseitige Oberfläche mit einem einzigen Gateway-Token erscheint im Gateway als **ein Servicekonto**. Protokoll und Nutzungszahlen des Gateways unterscheiden dann keine Personen.
6. Platzhalter wie `[PERSON_1]` bleiben in der Antwort stehen (§03, keine Wiederherstellung). Fremde Oberflächen erklären das nicht. Die Kundendokumentation muss es tun.
7. Abgelehnte Anfragen (400, 403 `POLICY_BLOCKED`) zeigen fremde Oberflächen oft nur als allgemeinen Fehler an. Die Meldungstexte des Gateways sind deshalb so zu formulieren, dass sie auch roh angezeigt verständlich sind.

## 5. Kurzanleitungen

Platzhalter: Basis-URL `https://gateway.example/v1`, Token `<gateway-token>`, Modell-Alias `approved-general`. Werte sind synthetisch.

### 5.1 Open WebUI (geeignetste Variante)

Voraussetzung: Gateway-Token mit Scopes `chat:invoke` und `models:read`.

1. Vor dem ersten Start diese Umgebungsvariablen setzen [Q1]:
   - `OPENAI_API_BASE_URL=https://gateway.example/v1`
   - `OPENAI_API_KEY=<gateway-token>`
   - `ENABLE_OLLAMA_API=False`
   - `ENABLE_TITLE_GENERATION=False`, `ENABLE_TAGS_GENERATION=False`, `ENABLE_FOLLOW_UP_GENERATION=False`, `ENABLE_RETRIEVAL_QUERY_GENERATION=False`
   - `ENABLE_MEMORIES=False`, `ENABLE_CODE_INTERPRETER=False`
   - `USER_PERMISSIONS_CHAT_FILE_UPLOAD=False`, `USER_PERMISSIONS_CHAT_WEB_UPLOAD=False`
   - `USER_PERMISSIONS_CHAT_CONTROLS=False`
2. Starten und als Administrator anmelden.
3. Im Admin-Bereich unter den Verbindungen prüfen, dass nur die Verbindung `https://gateway.example/v1` aktiv ist (bei `ENABLE_PERSISTENT_CONFIG=True` gelten sonst ältere gespeicherte Werte) [Q1].
4. Prüfen, dass die Modellliste nur `approved-general` zeigt (kommt aus `GET /v1/models`).
5. Am Modell `approved-general`: keine Systemvorlage, keine erweiterten Parameter, gestreamte Antwort aus (`stream_response` = aus) [Q2][Q4].
6. Keine Werkzeuge, Funktionen, Pipelines oder Wissensdatenbanken installieren.
7. Test mit synthetischem Text, zum Beispiel «Schreibe eine kurze Nachricht an Demo Person, demo@example.test». Erwartet: Antwort mit `[PERSON_1]` und `[EMAIL_1]`.
8. Gegenprobe: im Gateway-Protokoll erscheint die Anfrage mit Entscheid `pseudonymize`; keine 400-Einträge für Hintergrundanfragen.

### 5.2 AnythingLLM (zweitbeste Variante, nur mit ÄV-SH-01)

Ohne Annahme von ÄV-SH-01 lehnt das Gateway jede Anfrage wegen der `system`-Rolle ab. Die Anleitung gilt deshalb erst nach einem entsprechenden Entscheid.

1. Umgebungsvariablen setzen [Q10][Q11][Q12]:
   - `LLM_PROVIDER=generic-openai` (Variablenname UNVERIFIZIERT (Modellwissen))
   - `GENERIC_OPEN_AI_BASE_PATH=https://gateway.example/v1`
   - `GENERIC_OPEN_AI_API_KEY=<gateway-token>`
   - `GENERIC_OPEN_AI_MODEL_PREF=approved-general` (Variablenname UNVERIFIZIERT (Modellwissen))
   - `GENERIC_OPEN_AI_MAX_TOKENS=1024` (≤ 2048)
   - `GENERIC_OPENAI_STREAMING_DISABLED="true"`
   - `GENERIC_OPEN_AI_REPORT_USAGE` nicht setzen
2. Alternativ in Settings den Anbieter «Generic OpenAI» wählen und Base URL, Modellname und Max Tokens eintragen [Q10]; die Streaming-Abschaltung geht nur über die Umgebungsvariable [Q11].
3. AnythingLLM neu starten.
4. Arbeitsbereich anlegen, keine Dokumente hochladen, keine Agentenfunktionen einschalten.
5. Systemvorlage des Arbeitsbereichs kurz halten; sie wird mitgeprüft und kann selbst Treffer auslösen.
6. Test wie in 5.1, Schritt 7 und 8.

## 6. Änderungsvorschläge an die Spezifikation

Die folgenden Punkte sind **Änderungsvorschläge**, nicht gegeben. Bis zu einem Entscheid gilt Master v0.2 §06 unverändert.

| Nr. | Änderungsvorschlag | Begründung | Wirkung auf Tabelle 2 | Risiko und Gegenmassnahme |
|---|---|---|---|---|
| ÄV-SH-01 | Clientseitige `system`-Nachricht zulassen, höchstens eine, nur als erste Nachricht, als geprüfter Text wie `user` (entspricht OP-API-01 Option C in `api-vertrag.md`). Die serverseitige Systemvorlage der Route bleibt vorrangig und wird davor gesetzt. | AnythingLLM sendet `system` ohne Abschaltmöglichkeit [Q12]; LibreChat sendet sie für Titel [Q6]; `api-vertrag.md` 6.4 nennt `system` als grösste Hürde. | AnythingLLM wird «mit Zusatzmassnahme abgedeckt»; Jan, Chatbox, LobeChat werden einfacher. | Clientseitige Anweisungen können Schutzvorgaben der Vorlage aufweichen (Prompt-Injection). Gegenmassnahme: Vorlage zuletzt wirksam formulieren, Ausgabeprüfung bleibt; je Route abschaltbar. |
| ÄV-SH-02 | `stream: true` annehmen, intern **nicht streamend** beim Anbieter anfragen, Ausgabe vollständig prüfen und erst danach die geprüfte Antwort als Server-Sent Events in einem einzigen Inhaltsblock plus Abschlussmarke senden («Pseudo-Streaming»). `stream_options.include_usage` als einziges Zusatzfeld zulassen. | Streaming ist die häufigste nicht abschaltbare Unverträglichkeit (LibreChat [Q7][Q8], LobeChat, Jan, Chatbox nicht belegt). Echtes Streaming widerspricht der Ausgabeprüfung vor Auslieferung (§03 Output); Pseudo-Streaming nicht, weil der Anbieteraufruf unverändert bleibt. | LibreChat voraussichtlich «mit Zusatzmassnahme abgedeckt»; weitere Werkzeuge prüfbar. | Keine Zeitersparnis für Nutzende; manche Oberflächen erwarten mehrere Blöcke (UNVERIFIZIERT). Fehler nach Beginn der Ereignisfolge sind nicht mehr als HTTP-Status darstellbar; deshalb erst nach abgeschlossener Prüfung mit dem Senden beginnen. Kein Bezug zu D1 (Charter §13: Streaming nicht im Demo). |
| ÄV-SH-03 | Je Route eine Liste bekannter, nicht texttragender Felder führen, die **verworfen statt abgelehnt** werden (zum Beispiel `stream_options` bei `stream: false`), ohne Weiterleitung an den Anbieter. Texttragende Felder (`user`, `stop`, `name`) bleiben abgelehnt. | Senkt Integrationsaufwand, ohne ungeprüften Text durchzulassen. | indirekt | Weicht vom Grundsatz «unbekannte Felder ablehnen» (§06) ab. Gegenmassnahme: abschliessende Liste im Vertrag, nicht konfigurierbar durch Kunden. |

Nicht vorgeschlagen: Tools, Bilder, Dateien und Content-Part-Arrays. Sie bleiben nach Charter §3 Nr. 6 ausserhalb des MVP.

## 7. Quellen

Alle Abrufe am 15.12.2026. Quelltext: Haupt-Branch des jeweiligen Repositorys am Abrufdatum, nur gelesen.

| Nr. | Inhalt | URL |
|---|---|---|
| Q1 | Open WebUI, Referenz der Umgebungsvariablen | https://docs.openwebui.com/reference/env-configuration |
| Q2 | Open WebUI, Quelltext Chat-Komponente (Streaming-Standard, `system`, Bilder) | https://github.com/open-webui/open-webui/blob/main/src/lib/components/chat/Chat.svelte |
| Q3 | Open WebUI, Quelltext Weiterleitung an OpenAI-kompatible Endpunkte | https://github.com/open-webui/open-webui/blob/main/backend/open_webui/routers/openai.py |
| Q4 | Open WebUI, Quelltext Parameter- und Werkzeugbehandlung | https://github.com/open-webui/open-webui/blob/main/backend/open_webui/utils/payload.py und https://github.com/open-webui/open-webui/blob/main/backend/open_webui/utils/middleware.py |
| Q5 | Open WebUI, Lizenz | https://github.com/open-webui/open-webui/blob/main/LICENSE |
| Q6 | LibreChat, Custom Endpoint | https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/custom_endpoint |
| Q7 | LibreChat, Default Parameters | https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/default_params |
| Q8 | LibreChat, Shared Endpoint Settings (`streamRate`, `titleConvo`) | https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/shared_endpoint_settings |
| Q9 | LibreChat, Lizenz | https://github.com/danny-avila/LibreChat/blob/main/LICENSE |
| Q10 | AnythingLLM, Generic OpenAI | https://docs.anythingllm.com/setup/llm-configuration/cloud/openai-generic |
| Q11 | AnythingLLM, Konfiguration (Streaming abschalten) | https://docs.anythingllm.com/configuration |
| Q12 | AnythingLLM, Quelltext Generic-OpenAI-Anbieter | https://github.com/Mintplex-Labs/anything-llm/blob/master/server/utils/AiProviders/genericOpenAi/index.js |
| Q13 | AnythingLLM, Lizenz | https://github.com/Mintplex-Labs/anything-llm/blob/master/LICENSE |
| Q14 | LobeHub, Umgebungsvariablen Modellanbieter | https://lobehub.com/docs/self-hosting/environment-variables/model-provider |
| Q15 | Anleitung eines Drittanbieters zu eigenen Anbietern in LobeHub (Sekundärquelle) | https://docs.apiyi.com/en/scenarios/chat/lobehub.md |
| Q16 | LobeHub, Lizenz | https://github.com/lobehub/lobe-chat/blob/main/LICENSE |
| Q17 | LobeHub, Einstellungsseite System-Agent (Sekundärquelle, nur über Suchergebnis gesehen) | https://chat-preview.lobehub.com/settings/system-agent |
| Q18 | Jan, Custom Endpoint | https://docs.jan.ai/desktop/remote-models/custom-endpoint |
| Q19 | Jan, Lizenz | https://github.com/janhq/jan/blob/dev/LICENSE |
| Q20 | Chatbox, Modellanbieter | https://docs.chatboxai.app/en/guides/providers |
| Q21 | Chatbox, Lizenz Community-Repository (ob vertriebene Builds abweichen: UNVERIFIZIERT) | https://github.com/chatboxai/chatbox/blob/main/LICENSE |

Lizenzaussagen sind ein technischer Sachstand, keine Rechtsberatung; rechtliche Prüfung erforderlich, bevor eine Oberfläche Kunden empfohlen oder mitgeliefert wird.

## 8. Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-SH-01 | Einstufungen sind aus Dokumentation und Quelltext abgeleitet, nicht gemessen. | A: Mitschnitt gegen einen Test-Endpunkt mit synthetischen Daten je Werkzeug nach Gate 1. B: ohne Messung kommunizieren. | **A**, zuerst Open WebUI nach 5.1; Felder je Anfrage (inklusive Hintergrundanfragen) protokollieren, nicht die Inhalte. Bis dahin «Annahme» im Kundentext. |
| OP-SH-02 | Entscheid zu ÄV-SH-01 (`system`) | annehmen, je Route, ablehnen | gemeinsam mit OP-API-01 entscheiden; ohne Annahme ist nur Open WebUI abdeckbar. |
| OP-SH-03 | Entscheid zu ÄV-SH-02 (Pseudo-Streaming) | nach MVP, im MVP, nie | nach MVP prüfen; grösster Hebel für weitere Oberflächen. |
| OP-SH-04 | Lizenzbedingungen von Open WebUI (Marke) und LobeHub (Zusatzbedingungen) für Kundeninstallationen durch LeLu | prüfen lassen, nur Kunden selbst installieren lassen | rechtliche Prüfung vor jeder Empfehlung oder Installation durch LeLu. |
| OP-SH-05 | Versionsstand der Werkzeuge nicht ermittelt | Release-Seiten nachtragen | bei der Messung OP-SH-01 Version je Werkzeug festhalten. |
