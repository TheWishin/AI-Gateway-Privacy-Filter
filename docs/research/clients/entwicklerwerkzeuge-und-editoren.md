# Entwicklerwerkzeuge und Editor-Erweiterungen am Gateway

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P05/P06, §02 Request Lifecycle, §03 Datenklassen, §04 Grenzen, §06 Data Plane und Fehlervertrag; `docs/architecture/api-vertrag.md` (GAP-API-13, OP-API-01); `docs/design/api/fehlerkatalog.md`

Rolle: Integrations-Rechercheur · Arbeitspaket dev-tools-editors (Teilbereich res-clients)

## 1. Zweck und Massstab

Dieses Dokument stuft KI-Programmierhilfen in Editoren danach ein, ob sie sich über eine eigene OpenAI-kompatible Basis-URL an das Gateway anbinden lassen. Massstab ist ausschliesslich die MVP-Schnittstelle aus Master v0.2 §06, nicht eine allgemeine OpenAI-Kompatibilität.

| Nr. | MVP-Grenze (§06, präzisiert in `api-vertrag.md` 4.4 und 6.4) | Folge bei Verstoss |
|---|---|---|
| G1 | Nur `POST /v1/chat/completions` und `GET /v1/models` | andere Pfade (z. B. `/v1/completions`, `/v1/embeddings`, `/v1/responses`) existieren nicht |
| G2 | `Authorization: Bearer <gateway-token>` | 401 `UNAUTHENTICATED` |
| G3 | Rollen nur `user` und `assistant`; kein `system`, `developer`, `tool` | 400 `INVALID_REQUEST` |
| G4 | `stream` nur `false`; kein `stream_options` | 400 `INVALID_REQUEST` |
| G5 | Keine `tools`, `tool_choice`, `functions`, `parallel_tool_calls` | 400 `INVALID_REQUEST` |
| G6 | `content` nur als String; keine Bilder, Dateien, Content-Part-Arrays | 400 `INVALID_REQUEST` |
| G7 | Unbekannte Felder werden abgelehnt (u. a. `temperature`, `max_completion_tokens`, `user`, `stop`) | 400 `INVALID_REQUEST` |
| G8 | `max_tokens` ≤ 2048, höchstens 30 Nachrichten | 400 `INVALID_REQUEST` |
| G9 | Request-Body ≤ 64 KiB (65'536 Byte) | 413 `PAYLOAD_TOO_LARGE` |
| G10 | Datenklassen SECRET und CONFIDENTIAL → BLOCK (§03) | 403 `POLICY_BLOCKED` |

Reihenfolge der Prüfung (§02): Schema und Limits (Schritt 2) vor Analyse (Schritt 4). Eine Anfrage mit `system`-Nachricht oder `stream: true` scheitert also mit 400, bevor die Datenklassen überhaupt geprüft werden.

Annahme A1: 64 KiB entsprechen bei Quellcode grob 16'000 Tokens (Faustregel etwa 4 Byte pro Token bei ASCII-Text). UNVERIFIZIERT (Modellwissen); hängt vom Tokenizer des Modells ab.

## 2. Einstufungsskala

| Stufe | Bedeutung |
|---|---|
| abgedeckt | Werkzeug funktioniert mit dem MVP-Vertrag ohne Änderung am Gateway |
| mit Zusatzmassnahme abgedeckt | funktioniert nach Konfiguration beim Kunden oder nach einem gekennzeichneten Änderungsvorschlag (Abschnitt 6) |
| nicht abdeckbar | Grundfunktion verletzt den Vertrag oder Inhalte erreichen den Hersteller, bevor sie das Gateway sehen |

## 3. Werkzeugtabelle

Alle Quellen in Abschnitt 8, Abrufdatum 14.12.2026. «UV» steht für UNVERIFIZIERT (Modellwissen).

| Werkzeug | Eigene Basis-URL, wo einstellbar | Benötigt Streaming | Benötigt Tool-Aufrufe | Typische Kontextgrösse vs. 64 KiB | Einstufung MVP |
|---|---|---|---|---|---|
| Continue (VS Code, JetBrains) | ja: `apiBase` je Modell mit `provider: openai` in der Konfigurationsdatei [Q1, Q2] | ja für Chat (UV); in der aktuellen Referenz kein Schalter dokumentiert [Q2]; die veraltete `config.json` nennt `completionOptions.stream` [Q18], Wirkung in der aktuellen Konfiguration UV | nur Agentenmodus (`tool_use`, «required for Agent mode») [Q2, Q3]; Chat ohne Tools | konfigurierbar über `defaultCompletionOptions.contextLength` [Q2]; Kontext aus Dateien und Codebasis überschreitet 64 KiB häufig (UV) | nicht abdeckbar |
| Cline (VS Code) | ja: «API Provider» = «OpenAI Compatible», Feld «Base URL» [Q4] | ja (UV) | ja; Agent ist Kernfunktion. Seit v3.35 natives Tool-Calling für bestimmte Modelle, sonst textbasiertes Tool-Format im Prompt [Q5] | Feld «Context Window size» [Q4]; Systemprompt allein umfangreich (UV) | nicht abdeckbar |
| Roo Code (VS Code) | ja: «API Provider» = «OpenAI Compatible», Feld «Base URL» [Q6] | ja; Tool-Argumente werden inkrementell gestreamt [Q6] | ja; «native tool calling only», kein Fallback [Q6] | Feld «Context Window» [Q6]; Systemprompt umfangreich (UV) | nicht abdeckbar |
| Cursor (Doku-URL leitet auf «Grok Build» weiter, siehe 4.1) | Einstellung «Override OpenAI Base URL» laut Community-Quellen [Q8, Q9]; offizielle Seite nennt keine Basis-URL [Q7] | UV | Agentenmodus ja (UV) | UV | nicht abdeckbar |
| JetBrains AI Assistant | ja: Settings → Tools → AI Assistant → Providers & API keys → «OpenAI-compatible», Feld «URL» [Q10] | UV | optional; Schalter «Tool calling» nur für MCP-Werkzeuge [Q10] | UV | nicht abdeckbar |
| Zed | ja: `language_models.openai_compatible.<name>.api_url` [Q12] | UV; kein Schalter dokumentiert [Q12] | Standard `capabilities.tools: true`, abschaltbar [Q12]; Agent benötigt Tools (UV) | `available_models[].max_tokens` (Kontextfenster) [Q12] | nicht abdeckbar |
| VS Code Chat (GitHub Copilot) mit eigenem Modellanbieter | ja: Anbieter «Custom Endpoint» (`vendor: customendpoint`, `apiType: chat-completions`, `url`) [Q14]; älteres `customOAIModels` gilt als veraltet [Q14] | Standard ja, aber `streaming` ist als Fähigkeit abschaltbar (Standard `true`) [Q14] | nur für Agenten (`toolCalling`); ohne Tool-Calling nicht im Agent-Picker [Q14] | `maxInputTokens` + `maxOutputTokens` [Q14]; Arbeitsbereich-Kontext überschreitet 64 KiB häufig (UV) | nicht abdeckbar |

Gemeinsamer Befund für alle sieben: Jedes Werkzeug sendet nach unserem Kenntnisstand eine eigene Systemanweisung als `system`-Nachricht (UV für jedes einzelne Werkzeug; nicht gemessen). Das verletzt G3, unabhängig von Streaming und Tools. Gemessen ist bisher nur, dass LangChain eine vom Aufrufer gesetzte Systemnachricht als `role: "system"` weitergibt (`api-vertrag.md` M8); für die Editor-Werkzeuge fehlt eine Messung (OP-DT-01).

## 4. Teilfunktionen, die weiterhin direkt zum Hersteller laufen

Auch wenn der Chat auf das Gateway zeigt, nutzen mehrere Teilfunktionen eigene Endpunkte oder eigene Modelle. Diese Datenflüsse sieht das Gateway nicht (§04 Grenzen).

| Werkzeug | Teilfunktion | Weg nach Umstellung des Chats | Quelle |
|---|---|---|---|
| Continue | Autovervollständigung | eigene Rolle `autocomplete` mit eigenem Modell; nutzt Fill-in-the-Middle, das G1 nicht anbietet | [Q2]; Endpunkt UV |
| Continue | Einbettungen (@Codebase, @Docs), Rerank | eigene Rollen `embed`, `rerank`; Gateway hat keinen `/v1/embeddings` | [Q2, Q17] |
| Continue | Agentenmodus | gleiches Chat-Modell plus Tools; scheitert an G5 | [Q3] |
| Cline, Roo Code | alle Funktionen | ein Anbieter für alles; keine separate Autovervollständigung bekannt (UV) | [Q4, Q6] |
| Cursor | Tab-Vervollständigung | bleibt auf eingebauten Modellen des Herstellers: «Tab completion continues using … built-in models» | [Q7, Q8] |
| Cursor | Chat und Agent mit eigenem Schlüssel | «all requests are routed through [vendor] servers for final prompt building»; Basis-URL-Aufrufe erfolgen laut Community vom Cloud-Backend des Herstellers aus; `localhost` und interne Adressen sind von dort nicht erreichbar, das Gateway müsste öffentlich erreichbar sein | [Q7, Q9] |
| JetBrains AI Assistant | Code-Vervollständigung, Next Edit Suggestions | Standard eigene Herstellermodelle; separat im Bereich «AI Completion» auf OpenAI-kompatibel umstellbar, braucht aber ein Vervollständigungsmodell | [Q10] |
| JetBrains AI Assistant | Funktionen ohne zugewiesenes Modell | Custom-Modelle werden Funktionen nicht automatisch zugewiesen; mit Abo nutzt der Assistent Herstellermodelle für nicht unterstützte Funktionen | [Q10] |
| Zed | Edit Prediction | eigener Anbieter unter `edit_predictions.provider`; Standard ist das Herstellermodell Zeta mit Anmeldung (Hosting nicht ausdrücklich beschrieben); Wert `open_ai_compatible_api` ist möglich, braucht aber ein Vorhersagemodell, das der MVP-Vertrag nicht bedient | [Q11, Q13] |
| VS Code Chat | Inline-Vorschläge, semantische Suche, Einbettungen | hängen weiter von GitHub Copilot und GitHub-Konto ab | [Q14] |
| VS Code Chat | Hilfsaufgaben (Titel, Commit-Text, Absichtserkennung) | standardmässig eingebaute Copilot-Hilfsmodelle; auf eigenes Modell umstellbar (`chat.utilityModel`, `chat.utilitySmallModel`) | [Q15] |
| GitHub Copilot, Organisations-BYOK | Chat in IDE und CLI | Anfragen laufen über die Copilot-API von GitHub; nur nutzerseitig konfiguriertes BYOK geht direkt vom Client zum Endpunkt | [Q16] |

### 4.1 Hinweis zu Cursor

Am 14.12.2026 leitete die bisherige Dokumentations-URL `cursor.com/docs/settings/api-keys` per HTTP 308 auf eine Seite unter `docs.grok.com` weiter, die das Produkt «Grok Build» nennt [Q7]. Die Hintergründe sind nicht geprüft. Die Einstellung «Override OpenAI Base URL» ist dort nicht mehr beschrieben; Aussagen dazu stammen aus Forumsbeiträgen [Q8, Q9] und sind nicht offiziell. Unabhängig davon gilt: Wenn der Herstellerserver den Prompt zusammenbaut, sieht der Hersteller Code und Kontext vor dem Gateway. Das Gateway kann diesen Datenfluss nicht schützen.

## 5. Wirkung der Datenklassen SECRET und CONFIDENTIAL auf Code-Anfragen

### 5.1 Regeln

| Nr. | Regel | Grundlage |
|---|---|---|
| R1 | Zugangsdaten im Code (Passwörter, API-Token, private Schlüssel) fallen unter SECRET, Default BLOCK | §03 Datenklassen |
| R2 | Interne Projektcodes, Vertraulichkeitsmarker und kundenspezifische Muster fallen unter CONFIDENTIAL, Default BLOCK bei Treffer | §03 Datenklassen |
| R3 | Die ganze Anfrage wird gesperrt; es gibt keine Teilfreigabe der übrigen Datei | §03 BLOCK > REDACT > PSEUDONYMIZE > ALLOW |
| R4 | Der gesamte Verlauf wird geprüft; ein Geheimnis aus einer früheren Nachricht sperrt auch die Folgeanfrage | §06 «Alle Texte inkl. Verlauf werden geprüft» |
| R5 | Kodierte Inhalte, die nicht sicher analysierbar sind (z. B. Base64-Blöcke in Konfigurationsdateien), werden gesperrt | §03 Detektion |
| R6 | Die Fehlermeldung nennt weder Fundstelle noch Wert | §03 Transformation; `fehlerkatalog.md` 4.4 |
| R7 | Tenant-Regeln können das Plattform-Minimum nicht abschwächen | §03 Policy-Format |

Folge für die Praxis: Programmierhilfen senden typischerweise ganze Dateien, `.env`-Ausschnitte, Konfigurationen und Logs als Kontext (UV). Schon ein einzelnes Testpasswort oder ein Projektkürzel in diesem Kontext führt zu BLOCK. Bei realem Firmencode ist BLOCK eher die Regel als die Ausnahme (Annahme A2, im Pilot zu messen).

### 5.2 Synthetisches Beispiel

Annahme A3: Die aktive Policy enthält als eigenen Begriff (CONFIDENTIAL) das erfundene Projektkürzel `PRJ-DEMO-0042`. Die Passwortzuweisung wird vom Secret-Scanner als SECRET erkannt (Erkennungsregel für Zuweisungen an Variablen wie `password` ist eine Annahme, keine zugesicherte Abdeckung).

Anfrage (vertragskonform: nur `user`, kein Streaming, keine Tools):

```http
POST /v1/chat/completions HTTP/1.1
Host: gateway.example
Authorization: Bearer <gateway-token>
Content-Type: application/json

{"model":"approved-general","messages":[{"role":"user","content":"Warum schlägt die Verbindung fehl?\n\n# Projekt PRJ-DEMO-0042\nDB_HOST = \"db.demo.test\"\nDB_USER = \"demo_user\"\nDB_PASSWORD = \"Nicht-Echt-Demo-123\"\nconnect(DB_HOST, DB_USER, DB_PASSWORD)"}],"max_tokens":500,"stream":false}
```

Erwartete Analyse und Antwort:

| Fundstelle (nur zur Erklärung, nie in Antwort oder Log) | Klasse | Aktion |
|---|---|---|
| `PRJ-DEMO-0042` | CONFIDENTIAL | BLOCK |
| `DB_PASSWORD = "…"` | SECRET | BLOCK |
| `db.demo.test` | keine Sperrklasse nach §03 (Annahme) | – |

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req_example
X-Privacy-Decision: block
X-Policy-Version: <policy-version>

{"error":{"code":"POLICY_BLOCKED","message":"Die Anfrage wurde gemäss Organisationsrichtlinie gesperrt. Es wurde nichts an einen KI-Anbieter gesendet. Entfernen Sie vertrauliche Angaben und senden Sie die Anfrage erneut.","request_id":"req_example"}}
```

Meldungstext aus `docs/design/api/fehlerkatalog.md` 4.4; die Header `X-Privacy-Decision: block` und `X-Policy-Version` folgen §06 und `docs/architecture/api-vertrag.md` 6.1. Audit (§04): nur Kategorienzählung (`SECRET: 1`, `CONFIDENTIAL: 1`), keine Treffertexte, keine Prompt-Hashes.

Gegenprobe: Dieselbe Anfrage aus einer Editor-Erweiterung mit zusätzlicher `system`-Nachricht oder `stream: true` endet bereits in Schritt 2 mit 400 `INVALID_REQUEST`, nicht mit 403.

### 5.3 Wirkung auf die Nutzung

| Situation | Erwartetes Ergebnis | Bewertung |
|---|---|---|
| Frage zu öffentlichem Beispielcode ohne Geheimnisse und Marker | ALLOW (sofern Sprache und UNKNOWN-Regel passen) | nützlich |
| Frage mit eingefügter Konfigurationsdatei | häufig BLOCK (SECRET) | korrekt, aber reibungsreich |
| Agent liest automatisch mehrere Dateien des Repositorys | im MVP ohnehin unmöglich (G5); nach MVP hohe Blockrate zu erwarten (A2) | nicht pilotgeeignet |
| Code mit Personendaten in Testfixtures | PSEUDONYMIZE (PERSON, CONTACT); Code-Semantik kann sich ändern | Grenzfall, im Pilot dokumentieren |

## 6. Voraussetzungen für eine Abdeckung nach dem MVP

Alle Punkte sind **Änderungsvorschläge** zu Master v0.2 §06 und P06. Sie sind nicht beschlossen und berühren Sicherheitsinvarianten; jeder braucht ein ADR und eine Security-Prüfung.

| ID | Änderungsvorschlag | Begründung | Sicherheitsbedingung | Betroffene Werkzeuge |
|---|---|---|---|---|
| ÄV-DT-01 | `stream: true` annehmen, aber vollständig puffern: Antwort komplett beim Anbieter abholen, prüfen, dann als Server-Sent Events in einem oder wenigen Blöcken ausliefern | Fast alle Werkzeuge erwarten SSE-Antworten | §03 Output «niemals ungeprüfte Antwortteile streamen» bleibt erfüllt; keine Zeitersparnis für Nutzer; Timeouts der Clients prüfen | alle sieben |
| ÄV-DT-02 | `system`-Rolle als geprüfter, texttragender Input zulassen (entspricht OP-API-01 Option C) | Jede Editor-Erweiterung sendet eine Systemanweisung | Systemtext durchläuft dieselbe Analyse; serverseitige Vorlage bleibt vorrangig; Prompt-Injection bleibt Restrisiko | alle sieben |
| ÄV-DT-03 | Tool-Aufrufe: `tools`-Definitionen und `tool`-Nachrichten annehmen, Argumente und Ergebnisse als Text prüfen, Tool-Calls in der Antwort gegen Allowlist prüfen | Agentenmodi (Cline, Roo Code, Continue, Zed, VS Code) setzen Tools voraus | gehört zu R3 «MCP-Gateway mit Tool-Allowlist» (§11 Nach MVP; §01 P11 Later); eigenes Threat Model; Werkzeugausführung bleibt beim Client | Cline, Roo Code, Agentenmodi |
| ÄV-DT-04 | Grössere Grenzen je Route: Body und Nachrichtenzahl über 64 KiB und 30 anheben | Agenten senden lange Verläufe und viele Dateien | Messung der lokalen Klassifizierung (Latenz, Speicher) vorher; Plattform-Obergrenze im Vertrag | alle sieben |
| ÄV-DT-05 | Content-Part-Arrays nur mit Teilen vom Typ Text annehmen | Mehrere Clients senden `content` als Array (UV) | Bilder und Dateien bleiben abgelehnt | VS Code, Cline, Roo Code (UV) |
| ÄV-DT-06 | Numerische Parameter (`temperature`, `top_p`) und `max_completion_tokens` als Alias zulassen | entspricht Vorschlägen 3 und 4 in `api-vertrag.md` 6.4 | nicht texttragend | alle sieben |
| ÄV-DT-07 | Eigener Endpunkt für Einbettungen und Fill-in-the-Middle | Autovervollständigung und Codebasis-Suche | eigener Prüfpfad; sehr hohe Anfragerate, Kostenmodell offen | Continue, JetBrains, Zed |

Selbst mit allen Vorschlägen bleiben nicht abdeckbar: Cursor (Prompt-Aufbau auf Herstellerservern, Tab auf Herstellermodellen) und alle Teilfunktionen aus Abschnitt 4, die der Kunde nicht separat umstellt oder per Netzwerkkontrolle unterbindet.

## 7. Fazit für den Pilot

1. Keines der sieben Werkzeuge ist nach heutigem Kenntnisstand mit dem MVP-Vertrag nutzbar, weil sie voraussichtlich eine `system`-Nachricht senden (nicht gemessen, OP-DT-01) und die meisten Streaming oder Tools voraussetzen; bei Cursor baut zudem der Herstellerserver den Prompt.
2. Selbst bei umgestelltem Chat laufen Autovervollständigung, Einbettungen und je nach Werkzeug Hilfsaufgaben weiter direkt zum Hersteller.
3. Quellcode trifft häufig die Klassen SECRET oder CONFIDENTIAL und wird dann vollständig gesperrt; das ist gewollt, macht aber Programmierhilfen am Gateway reibungsreich.
4. Für den Pilot sollten Editor-Erweiterungen deshalb ausdrücklich als «nicht abgedeckt» kommuniziert werden; abgedeckt sind die Text-API und der Webchat.
5. Eine spätere Abdeckung setzt mindestens die Änderungsvorschläge ÄV-DT-01 und ÄV-DT-02 voraus, für Agentenmodi zusätzlich ÄV-DT-03.

## 8. Quellen

Alle abgerufen am 14.12.2026. Suchanfragen neutral formuliert.

| ID | Quelle | URL |
|---|---|---|
| Q1 | Continue, OpenAI-Anbieter (`apiBase`) | https://docs.continue.dev/customize/model-providers/top-level/openai |
| Q2 | Continue, Konfigurationsreferenz (Rollen, `capabilities`, `defaultCompletionOptions`) | https://docs.continue.dev/reference |
| Q3 | Continue, Model Capabilities (`tool_use` für Agentenmodus) | https://docs.continue.dev/customize/deep-dives/model-capabilities |
| Q4 | Cline, OpenAI Compatible | https://docs.cline.bot/provider-config/openai-compatible |
| Q5 | Cline, Blog v3.35 (natives Tool-Calling) | https://cline.bot/blog/cline-v3-35 |
| Q6 | Roo Code, OpenAI Compatible (Weiterleitung von docs.roocode.com) | https://roocodeinc.github.io/Roo-Code/providers/openai-compatible |
| Q7 | Cursor-Doku, Weiterleitung von https://cursor.com/docs/settings/api-keys | https://docs.grok.com/build/agents-window/help/models-and-usage/api-keys |
| Q8 | Cursor-Forum, Community-Beitrag (nicht offiziell) | https://forum.cursor.com/t/how-to-use-a-custom-openai-compatible-api-in-cursor-setup-limits-and-tips/171497 |
| Q9 | DEV Community, Beitrag zu localhost als Basis-URL (nicht offiziell) | https://dev.to/orchidfiles/why-localhost-doesnt-work-as-openai-base-url-in-cursor-and-how-to-fix-it-589e |
| Q10 | JetBrains AI Assistant, Use custom models | https://www.jetbrains.com/help/ai-assistant/use-custom-models.html |
| Q11 | Zed, LLM Providers | https://zed.dev/docs/ai/llm-providers |
| Q12 | Zed, Use API Access (OpenAI-kompatibel, `capabilities`) | https://zed.dev/docs/ai/use-api-access |
| Q13 | Zed, Edit Prediction | https://zed.dev/docs/ai/edit-prediction |
| Q14 | VS Code, Add model providers and local models | https://code.visualstudio.com/docs/agent-customization/model-providers |
| Q15 | VS Code, AI language models | https://code.visualstudio.com/docs/copilot/customization/language-models |
| Q16 | GitHub Docs, Bring your own key | https://docs.github.com/en/copilot/concepts/models/bring-your-own-key |
| Q17 | Continue, Intro to Roles (nur Suchergebnis-Auszug, Seite nicht vollständig abgerufen) | https://docs.continue.dev/customize/model-roles/intro |
| Q18 | Continue, config.json Reference (Deprecated), `completionOptions.stream` | https://docs.continue.dev/reference/json-reference |

Nicht geprüft: tatsächliche Request-Bodies der Werkzeuge (Systemnachricht, `stream`, Content-Arrays, Zusatzfelder). Diese Aussagen sind als UV markiert und sollten mit einem Mitschnitt gegen einen lokalen Mock-Endpunkt gemessen werden (OP-DT-01).

## 9. Annahmen

| ID | Annahme |
|---|---|
| A1 | 64 KiB ≈ 16'000 Tokens Quellcode (Faustregel, UV) |
| A2 | Realer Firmencode führt häufig zu BLOCK (SECRET/CONFIDENTIAL); im Pilot nur mit synthetischem Code zu messen |
| A3 | Projektkürzel als eigener CONFIDENTIAL-Begriff in der Policy; Passwortzuweisungen werden als SECRET erkannt |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-DT-01 | Request-Bodies der sieben Werkzeuge sind nicht gemessen | A: Mitschnitt gegen lokalen Mock mit synthetischem Code nach Gate 1; B: bei UV belassen | A, vor jeder Kompatibilitätsaussage im Verkauf |
| OP-DT-02 | Kommunikation im Pilotangebot | A: Editor-Erweiterungen ausdrücklich «nicht abgedeckt»; B: nicht erwähnen | A (ehrliches Abdeckungsmodell, Charter §9) |
| OP-DT-03 | Reihenfolge der Änderungsvorschläge nach MVP | A: ÄV-DT-06 zuerst (nicht texttragend, entspricht OP-API-01 Option B), dann ÄV-DT-02 nach eigener Risikobetrachtung (OP-API-01 Option C), dann ÄV-DT-01; B: nichts für Editoren | A, mit ADR und Security-Prüfung |
| OP-DT-04 | Umgang mit Herstellerpfaden (Tab, Inline-Vorschläge, Einbettungen) | A: Kundenrichtlinie und Netzwerkkontrolle (Teilbereich «Netzwerk- und Geräteverwaltung»); B: hinnehmen und dokumentieren | A, mit klarem Hinweis, dass das Gateway diese Pfade nicht sieht |
| OP-DT-05 | Status der Cursor-Dokumentation (Weiterleitung auf «Grok Build») | erneut prüfen vor Veröffentlichung von Kundentexten | erneut prüfen |
