# Kommandozeilen-Assistenten mit einstellbarer Basis-URL

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P06, §04 Grenzen, §06 Data Plane und Fehlervertrag, §11 R3; `docs/architecture/api-vertrag.md` Abschnitt 6.4; `docs/research/clients/native-protokolle-als-fassade.md`; `docs/research/clients/entwicklerwerkzeuge-und-editoren.md`

Rolle: Integrations-Rechercheur · Arbeitspaket cli-assistants (Teilbereich res-clients)

## 1. Zweck und Massstab

Dieses Dokument prüft, welche Kommandozeilen-Assistenten sich auf das Gateway umstellen lassen, welches Protokoll sie dabei sprechen und ob sie mit der MVP-Schnittstelle auskommen.

Massstab ist Master v0.2 §06, präzisiert in `api-vertrag.md` 6.4:

| Nr. | Anforderung des Gateways | Folge für ein Kommandozeilenwerkzeug |
|---|---|---|
| M1 | `POST /v1/chat/completions` und `GET /v1/models` unter einer Basis-URL (OpenAI Chat Completions) | Werkzeug muss Chat Completions sprechen; Responses, Anthropic Messages und Gemini scheitern |
| M2 | `Authorization: Bearer <gateway-token>` | Schlüsselvariable nimmt das Gateway-Token auf, nie einen Anbieter-Schlüssel |
| M3 | nur Rollen `user` und `assistant` | jede `system`-Nachricht führt zu 400 `INVALID_REQUEST` |
| M4 | `stream` nur `false` oder weggelassen | ein Werkzeug, das immer streamt, erhält nur 400 |
| M5 | keine `tools`, keine Bilder, keine Dateien, keine Content-Part-Arrays | Agentenmodus und Anhänge müssen aus sein |
| M6 | unbekannte Felder abgelehnt, auch `temperature`, `top_p`, `stream_options` | jedes zusätzlich gesendete Feld führt zu 400 |
| M7 | `max_tokens` ≤ 2048, ≤ 30 Nachrichten, Body ≤ 64 KiB | lange Sitzungen und grosse Kontexte scheitern |

Einstufung (gleiche Skala wie `selbst-gehostete-chat-oberflaechen.md`):

| Stufe | Bedeutung |
|---|---|
| abgedeckt | Standardkonfiguration hält M1 bis M7 ein |
| mit Zusatzmassnahme abgedeckt | M1 bis M7 lassen sich durch dokumentierte Einstellungen einhalten |
| im MVP nicht abdeckbar | mindestens eine Unverträglichkeit ist nicht abschaltbar; bei nativem Protokoll erst mit einer Protokollfassade erreichbar |

Methode: offizielle Dokumentation; wo sie schweigt, Quelltext des veröffentlichten Pakets aus der Registry (heruntergeladen, entpackt und nur gelesen, nichts installiert oder ausgeführt). Ein Mitschnitt echter Anfragen war nicht zulässig (Charter §10 Regel 2). Jede Einstufung «mit Zusatzmassnahme abgedeckt» ist deshalb eine **Annahme bis zur Messung** (OP-CLI-01). Versionen sind die am Abrufdatum aktuellen Registry-Stände [Q20].

## 2. Übersicht

| Werkzeug (Version) | Basis-URL | Schlüssel | Protokoll | Streaming abschaltbar | Tool-Aufrufe zwingend | Einstufung |
|---|---|---|---|---|---|---|
| llm (0.38, Apache-2.0) [Q20] | `api_base` in `extra-openai-models.yaml` [Q4] | `api_key_name` verweist auf `llm keys set`; Schlüssel in `keys.json` [Q4][Q6] | OpenAI Chat Completions [Q7] | ja, `can_stream: false` bzw. `--no-stream` [Q4][Q7] | nein, nur mit Option für Werkzeuge [Q7] | mit Zusatzmassnahme abgedeckt (Annahme bis Messung) |
| aider (0.86.2, Apache-2.0) [Q20] | `OPENAI_API_BASE` bzw. `--openai-api-base` [Q1][Q2] | `OPENAI_API_KEY` bzw. `--openai-api-key` [Q1][Q2] | OpenAI Chat Completions über Präfix `openai/` [Q1] | ja, `--no-stream` bzw. `streaming: false` [Q2][Q3] | nein; nur Bearbeitungsformate mit Funktionsaufruf senden `tools` [Q8] | mit Zusatzmassnahme abgedeckt (Annahme bis Messung) |
| Shell-GPT (1.5.1, MIT) [Q20] | `API_BASE_URL` in `~/.config/shell_gpt/.sgptrc` oder Umgebung [Q9][Q10] | `OPENAI_API_KEY`, beim ersten Start in `.sgptrc` gespeichert [Q9] | OpenAI Chat Completions [Q10] | nein: `DISABLE_STREAMING` wirkt nur auf die Anzeige, die Anfrage setzt fest `stream=True` [Q10] | nein, aber Standard `OPENAI_USE_FUNCTIONS=true`, abschaltbar mit `--no-functions` [Q9][Q10] | im MVP nicht abdeckbar |
| OpenCode (1.19.6, MIT) [Q20] | `settings.baseURL` eines Anbieters in `opencode.jsonc` [Q11] | Umgebungsvariable je Anbieter (`env`) oder `/connect` [Q11] | OpenAI Chat Completions über Paket `openai-compatible` [Q11] | nicht dokumentiert; Doku nennt Zeitlimits für gestreamte Antworten [Q11] | ja, Agentenwerkzeug; UNVERIFIZIERT (Modellwissen) | im MVP nicht abdeckbar |
| Codex CLI (0.177.4, Apache-2.0) [Q20] | `model_providers.<id>.base_url` oder `openai_base_url` in `config.toml` [Q12] | `model_providers.<id>.env_key` [Q12] | **OpenAI Responses**; `wire_api = "responses"` ist der einzige unterstützte Wert [Q12] | nein, nur Zeitlimit und Wiederholungen für SSE-Ströme dokumentiert [Q12] | ja, Befehlsausführung in Sandbox [Q12] | im MVP nicht abdeckbar |
| Claude Code (2.1.347, proprietär) [Q20] | `ANTHROPIC_BASE_URL` [Q13][Q14] | `ANTHROPIC_AUTH_TOKEN` (Bearer), `ANTHROPIC_API_KEY` (`x-api-key`) oder `apiKeyHelper` [Q14] | **Anthropic Messages** (`/v1/messages`), alternativ Bedrock- oder Vertex-Format [Q15] | nein; ein Gateway, das Antworten puffert, lässt das Werkzeug stocken [Q15] | ja, Werkzeugschemata in jeder Anfrage [Q15] | im MVP nicht abdeckbar |
| Gemini CLI (0.73.0, Apache-2.0) [Q20] | `GOOGLE_GEMINI_BASE_URL` (nur bei Schlüssel-Anmeldung; HTTPS Pflicht ausser localhost) [Q16][Q18] | `GEMINI_API_KEY` [Q16] | **Gemini** (Google GenAI) [Q17] | nein; Chat nutzt `generateContentStream` [Q17] | ja, Agentenwerkzeug; UNVERIFIZIERT (Modellwissen) | im MVP nicht abdeckbar |

Lizenzangaben stammen aus den Registry-Metadaten [Q20]; Claude Code verweist dort auf «SEE LICENSE IN README.md». Lizenzaussagen sind ein technischer Sachstand, keine Rechtsberatung.

## 3. Trennung nach Protokoll

| Gruppe | Werkzeuge | Weg zum Gateway |
|---|---|---|
| A: OpenAI Chat Completions | llm, aider, Shell-GPT, OpenCode | direkt an `/v1/chat/completions`; Erfolg hängt nur von M3 bis M7 ab |
| B: OpenAI Responses | Codex CLI | im MVP nicht erreichbar; benötigt einen Responses-Endpunkt mit Streaming (OP-CLI-03) |
| C: Anthropic Messages | Claude Code | erst mit Anthropic-Fassade erreichbar |
| D: Gemini | Gemini CLI | erst mit Gemini-Fassade erreichbar |

Regeln:

1. Gruppe C und D werden in diesem Dokument nicht weiter bewertet. Aufbau, Grenzen und Aufwand einer Protokollfassade beschreibt `native-protokolle-als-fassade.md`.
2. Die Werkzeuge aus C und D verlangen ausserdem Streaming und Tool-Aufrufe [Q15][Q17]. Eine Fassade, die nur das Protokoll übersetzt, reicht deshalb nicht. Sie müsste zusätzlich die Ausschlüsse aus Master §06 (P06) aufheben. Das ist ein Scope-Entscheid und kein Adapterdetail.
3. Gruppe B betrifft ein OpenAI-Protokoll. Ob die Fassade auch Responses abdecken soll, ist offen (OP-CLI-03).
4. Claude Code akzeptiert nur Claude-Modelle hinter einem Gateway: Der Hersteller unterstützt das Routing zu anderen Modellen nicht [Q13].

## 4. Unverträglichkeiten je Werkzeug der Gruppe A

### 4.1 llm

| Merkmal | Befund | Massnahme |
|---|---|---|
| Anfragekörper ohne Streaming | `model`, `messages`, `stream: false` plus nur explizit gesetzte Optionen [Q7] | `can_stream: false` im Modelleintrag |
| `stream_options` | nur beim Streaming gesetzt [Q7] | entfällt mit `can_stream: false` |
| `system` | nur bei Systemprompt (`-s`, Vorlagen) [Q7] | ohne `-s` und ohne Vorlagen mit Systemprompt arbeiten |
| `tools`, `response_format` | nur bei Werkzeug- oder Schema-Optionen [Q7] | nicht verwenden |
| Anhänge | erzeugen Content-Part-Arrays [Q7] | keine Anhänge |
| `max_tokens` | nur wenn gesetzt oder als Modellstandard hinterlegt [Q7] | Wert ≤ 2048 |
| Protokollierung | speichert standardmässig alle Prompts und Antworten in `logs.db` [Q5] | `llm logs off` (Abschnitt 6) |
| Sitzungen (`llm chat`, `-c`) | Verlauf wird pro Anfrage erneut gesendet | nach etwa 15 Wechseln greift die Grenze von 30 Nachrichten |

### 4.2 aider

| Merkmal | Befund | Massnahme |
|---|---|---|
| `system` | Standard `use_system_prompt: true` [Q3]; bei `false` sendet aider den Systemtext als `user`-Nachricht gefolgt von `assistant: "Ok."` [Q8] | `use_system_prompt: false` in `.aider.model.settings.yml` |
| `temperature` | Standard `use_temperature: true`, Wert 0 [Q3][Q8] | `use_temperature: false` |
| Streaming | Standard an [Q2] | `--no-stream` und `streaming: false` |
| `tools` | nur bei Bearbeitungsformaten mit Funktionsaufruf (`editblock_func` u. a.) [Q8] | Standardformat behalten, zum Beispiel `whole` |
| `extra_params` | werden unverändert mitgesendet [Q3][Q8] | nicht setzen |
| Kontextgrösse | Systemtext, Beispiele, Repository-Übersicht und Dateiinhalte gehen in jede Anfrage; Grösse UNVERIFIZIERT (Modellwissen) | wenige, kleine Dateien; 64 KiB wird mit Quelltext schnell erreicht |
| Zusatzanfragen | ein schwächeres Modell erzeugt Commit-Texte und Zusammenfassungen; Standardwahl UNVERIFIZIERT (Modellwissen) | Commits mit `--no-auto-commits` abschalten [Q2]; schwaches Modell auf denselben Alias setzen |
| Datenklasse | Quelltext kann als CONFIDENTIAL oder SECRET zu `POLICY_BLOCKED` führen | siehe `entwicklerwerkzeuge-und-editoren.md` Abschnitt 5 |

aider spricht über eine Vermittlungsbibliothek mit dem Endpunkt. Ob diese Bibliothek weitere Felder oder Header ergänzt, ist UNVERIFIZIERT und Teil der Messung OP-CLI-01.

### 4.3 Shell-GPT und OpenCode

| Werkzeug | Unverträglichkeit | abschaltbar |
|---|---|---|
| Shell-GPT | Anfrage immer mit `stream=True` [Q10] | nein |
| Shell-GPT | `temperature` und `top_p` in jeder Anfrage [Q10] | nein |
| Shell-GPT | Rollentext als `system`-Nachricht in jeder Anfrage [Q10] | nein |
| Shell-GPT | `tools`, `tool_choice`, `parallel_tool_calls` bei aktivierten Funktionen [Q10] | ja, `--no-functions` [Q9] |
| OpenCode | Agent mit Werkzeugen, Systemprompt und Streaming | nicht belegt; UNVERIFIZIERT (Modellwissen) |

## 5. Konfigurationsbeispiele für die zwei geeignetsten Werkzeuge

Platzhalter: Host `gateway.example`, Modellalias `approved-general`, Token `<gateway-token>`. Beide Beispiele sind ungetestet (OP-CLI-01).

### 5.1 llm

```yaml
# extra-openai-models.yaml
# Find the file location with: llm openai endpoint path
- model_id: gateway-general
  model_name: approved-general
  api_base: https://gateway.example/v1
  api_key_name: gateway
  can_stream: false
```

```bash
# Store the gateway token without putting it on the command line.
# The command prompts for the value; paste <gateway-token> there.
llm keys set gateway

# Disable local prompt/response logging (stored in logs.db by default).
llm logs off

# Single prompt: no system prompt, no attachments, no tools.
llm -m gateway-general --no-log "Summarize the following text in three sentences: ..."
```

### 5.2 aider

```yaml
# .aider.model.settings.yml (in the repository root or home directory)
- name: openai/approved-general
  edit_format: whole
  use_system_prompt: false
  use_temperature: false
  streaming: false
```

```bash
# Read the token without echo so it does not end up in shell history.
read -rs OPENAI_API_KEY && export OPENAI_API_KEY   # paste <gateway-token>
export OPENAI_API_BASE=https://gateway.example/v1

aider --model openai/approved-general \
      --no-stream \
      --no-auto-commits \
      --no-suggest-shell-commands
```

Die Option `--weak-model openai/approved-general` hält Zusatzanfragen auf demselben Alias; ihr Name ist UNVERIFIZIERT (Modellwissen) und vor Verwendung mit `aider --help` zu prüfen.

## 6. Risiken ausserhalb des Gateway-Schutzes

| Nr. | Risiko | Beleg | Massnahme beim Kunden |
|---|---|---|---|
| R-CLI-01 | Schlüssel im Klartext auf dem Gerät: `keys.json` (llm), `.sgptrc` (Shell-GPT), `env`-Block in `~/.claude/settings.json` (Claude Code) | [Q6][Q9][Q14] | nur Gateway-Token mit engem Scope ablegen, nie Anbieter-Schlüssel; Dateirechte auf den Benutzer beschränken; Token rotieren |
| R-CLI-02 | Schlüssel in einer versionierten Projektdatei: der Hersteller von Claude Code warnt ausdrücklich vor dem Token in `.claude/settings.json` | [Q14] | Konfiguration mit Token nie ins Repository; `.gitignore` prüfen |
| R-CLI-03 | Token im Shell-Verlauf durch `export VAR=wert` oder Optionen wie `--openai-api-key` | [Q2]; Verhalten der Shell UNVERIFIZIERT (Modellwissen) | Token per verdeckter Eingabe oder Schlüsselspeicher setzen (Abschnitt 5) |
| R-CLI-04 | Lokale Verläufe mit **Originaltexten vor der Pseudonymisierung**: `logs.db` (llm), `.aider.chat.history.md` und `.aider.input.history` (aider), `history.jsonl` (Codex CLI), `/tmp/shell_gpt/chat_cache` (Shell-GPT) | [Q2][Q5][Q9][Q12] | Protokollierung abschalten (`llm logs off`, `history.persistence = "none"`); Verlaufsdateien vom Repository ausschliessen |
| R-CLI-05 | Direkter Anbieterzugang bleibt möglich: dieselben Werkzeuge laufen mit einem Anbieter-Schlüssel ohne Gateway | Werkzeugdesign [Q1][Q12][Q14] | Netzwerk- und Geräteverwaltung (`netzwerk-und-geraeteverwaltung.md`); bei Claude Code `allowedProviders` in verwalteten Einstellungen [Q13] |
| R-CLI-06 | Verkehr neben dem Gateway: Claude Code sendet Versionsprüfung, Telemetrie und weitere Anfragen direkt an Hersteller und Dritte | [Q14] | nur relevant mit Fassade; `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` [Q14] |

**Agentenfunktionen liegen ausserhalb des Gateway-Schutzes.** Das Gateway prüft nur Text, der als Anfrage durch `/v1/chat/completions` läuft (Master §01 «kontrolliert nur den Verkehr, der tatsächlich durch das Gateway läuft»). Was ein Werkzeug lokal tut, sieht es nicht:

1. Dateizugriff: Das Werkzeug liest Dateien und entscheidet selbst, welche Inhalte in die Anfrage gehen. Geprüft wird nur, was ankommt.
2. Befehlsausführung: Shell-Befehle (aider-Vorschläge, Codex-Sandbox, Shell-GPT-Funktionen) laufen lokal mit den Rechten der Person. Das Gateway kann sie weder sehen noch sperren.
3. Git-Aktionen: aider committet standardmässig automatisch [Q2]. Diese Commits enthalten Modellantworten mit Platzhaltern wie `[PERSON_1]`.
4. Werkzeugaufrufe sind im MVP gesperrt (Master §01 P06). Eine kontrollierte Freigabe ist erst mit dem MCP-Gateway aus Roadmap R3 vorgesehen (Master §11: Tool-Allowlist, unabhängige Autorisierung, Freigaben für Nebenwirkungen). Bis dahin gilt: Agentenmodus aus.

## 7. Fazit für den Pilot

1. Im MVP sind nur llm und aider realistisch nutzbar, beide mit Zusatzmassnahmen und bis zur Messung nur als Annahme.
2. llm passt am besten, weil es ohne Optionen nur `model`, `messages` und `stream: false` sendet.
3. aider braucht vier Modelleinstellungen und scheitert bei grösseren Dateien an der 64-KiB-Grenze oder an der Datenklasse von Quelltext.
4. Shell-GPT und OpenCode sprechen zwar das OpenAI-Protokoll, senden aber nicht abschaltbares Streaming, `system` und Sampling-Felder oder setzen Werkzeuge voraus.
5. Codex CLI, Claude Code und Gemini CLI sind erst mit einer Protokollfassade und einer Aufhebung der Ausschlüsse für Streaming und Werkzeuge erreichbar und gehören nicht in den Pilot.

## 8. Quellen

Alle Quellen abgerufen am 15.12.2026 (Zeitzone Europe/Zurich).

| Nr. | Inhalt | URL |
|---|---|---|
| Q1 | aider, OpenAI-kompatible Endpunkte | https://aider.chat/docs/llms/openai-compat.html |
| Q2 | aider, Optionsreferenz (Streaming, Schlüssel, Verlauf, Auto-Commits, Shell-Befehle) | https://aider.chat/docs/config/options.html |
| Q3 | aider, erweiterte Modelleinstellungen (Standardwerte) | https://aider.chat/docs/config/adv-model-settings.html |
| Q4 | llm, OpenAI-kompatible Modelle | https://llm.datasette.io/en/stable/other-models.html |
| Q5 | llm, Protokollierung | https://llm.datasette.io/en/stable/logging.html |
| Q6 | llm, Einrichtung und Schlüsselablage | https://llm.datasette.io/en/stable/setup.html |
| Q7 | llm 0.38, Quelltext `llm/default_plugins/openai_models.py` (Funktionen `build_kwargs`, Nachrichtenaufbau, Aufruf ohne Streaming), aus dem Wheel der Registry gelesen | https://pypi.org/project/llm/0.38/ |
| Q8 | aider 0.86.2, Quelltext `aider/models.py` (`send_completion`) und `aider/coders/base_coder.py` (Systemtext, Streaming), aus dem Wheel der Registry gelesen | https://pypi.org/project/aider-chat/0.86.2/ |
| Q9 | Shell-GPT, README (Konfigurationsdatei, Standardwerte, Funktionen) | https://raw.githubusercontent.com/TheR1D/shell_gpt/main/README.md |
| Q10 | Shell-GPT 1.5.1, Quelltext `sgpt/handlers/handler.py`, `default_handler.py`, `chat_handler.py`, `config.py`, aus dem Wheel der Registry gelesen | https://pypi.org/project/shell-gpt/1.5.1/ |
| Q11 | OpenCode, Anbieter und eigene OpenAI-kompatible Anbieter | https://opencode.ai/docs/providers/ |
| Q12 | Codex CLI, Konfigurationsreferenz (`model_providers`, `wire_api`, `history.persistence`, `sandbox_mode`); Weiterleitung von developers.openai.com/codex/config-reference | https://learn.chatgpt.com/docs/config-file/config-reference |
| Q13 | Claude Code, LLM-Gateways (Übersicht, `allowedProviders`, nur Claude-Modelle) | https://code.claude.com/docs/en/llm-gateway |
| Q14 | Claude Code, Verbindung zu einem Gateway (Variablen, Header, Einstellungsdateien, Verkehr neben dem Gateway) | https://code.claude.com/docs/en/llm-gateway-connect.md |
| Q15 | Claude Code, Kompatibilitätsleitfaden für Gateways (API-Formate, Streaming, Werkzeugfelder) | https://code.claude.com/docs/en/llm-gateway-protocol.md |
| Q16 | Gemini CLI 0.73.0, Konfigurationsreferenz `docs/reference/configuration.md` im npm-Paket `@google/gemini-cli-core` | https://www.npmjs.com/package/@google/gemini-cli-core/v/0.73.0 |
| Q17 | Gemini CLI 0.73.0, Quelltext `dist/src/core/contentGenerator.js` (Basis-URL) und `dist/src/core/geminiChat.js` (`generateContentStream`) im selben Paket | https://www.npmjs.com/package/@google/gemini-cli-core/v/0.73.0 |
| Q18 | Sekundärquellen von Gateway-Anbietern zu `GOOGLE_GEMINI_BASE_URL` (nur Suchergebnis, nicht massgeblich) | https://docs.litellm.ai/docs/tutorials/litellm_gemini_cli |
| Q19 | Codex CLI, Hinweis im Repository auf die Konfigurationsdokumentation | https://raw.githubusercontent.com/openai/codex/main/docs/config.md |
| Q20 | Registry-Metadaten (Version, Lizenz): PyPI `aider-chat`, `llm`, `shell-gpt`; npm `@openai/codex`, `@anthropic-ai/claude-code`, `@google/gemini-cli`, `opencode-ai` | https://pypi.org/pypi/llm/json, https://pypi.org/pypi/aider-chat/json, https://pypi.org/pypi/shell-gpt/json, https://registry.npmjs.org/@openai/codex/latest, https://registry.npmjs.org/@anthropic-ai/claude-code/latest, https://registry.npmjs.org/@google/gemini-cli/latest, https://registry.npmjs.org/opencode-ai/latest |

Befehl für Q20 (nur Lesen der Registry-Metadaten): `curl -s https://pypi.org/pypi/<paket>/json` bzw. `curl -s https://registry.npmjs.org/<paket>/latest`. Ergebnis: aider-chat 0.86.2, llm 0.38, shell-gpt 1.5.1, @openai/codex 0.177.4, @anthropic-ai/claude-code 2.1.347, @google/gemini-cli 0.73.0, opencode-ai 1.19.6.

## 9. Annahmen

| Nr. | Annahme |
|---|---|
| A-CLI-01 | Die Quelltextstände der Registry-Pakete entsprechen dem Verhalten der installierten Werkzeuge beim Kunden. |
| A-CLI-02 | Die Vermittlungsbibliothek von aider ergänzt ohne Streaming keine weiteren Anfragefelder. Zu messen. |
| A-CLI-03 | OpenCode und Gemini CLI setzen Werkzeugaufrufe im normalen Betrieb voraus (Modellwissen, nicht belegt). |
| A-CLI-04 | Der Gateway-Webchat und die Text-API bleiben für Fachmitarbeitende der Hauptweg; Kommandozeilenwerkzeuge betreffen nur die Persona Entwickler (Master §01). |

## Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-CLI-01 | Einstufungen für llm und aider sind aus Doku und Quelltext abgeleitet, nicht gemessen. | A: Mitschnitt gegen einen Test-Endpunkt mit synthetischen Daten nach Gate 1. B: ohne Messung kommunizieren. | **A**, zuerst llm, dann aider; nur Feldnamen protokollieren, keine Inhalte. Bis dahin «Annahme» in Kundentexten. |
| OP-CLI-02 | Sollen llm und aider im Pilot als unterstützte Werkzeuge genannt werden? | unterstützt, «erprobt mit Einschränkungen», nicht nennen | «erprobt mit Einschränkungen» nach erfolgreicher Messung, mit Verweis auf Abschnitt 6. |
| OP-CLI-03 | Soll eine spätere Fassade neben Anthropic Messages und Gemini auch OpenAI Responses abdecken (Codex CLI)? | ja, nein, später | gemeinsam mit `native-protokolle-als-fassade.md` entscheiden; ohne Streaming und Werkzeuge bleibt Codex CLI ohnehin ausgeschlossen. |
| OP-CLI-04 | Kundenleitfaden zur sicheren Schlüsselablage und Verlaufsabschaltung (R-CLI-01 bis R-CLI-04) | eigener Runbook-Abschnitt, Teil der Pilotunterlagen, keiner | Abschnitt in den Pilotunterlagen; Inhalt aus Abschnitt 5 und 6. |
| OP-CLI-05 | Name und Verhalten der aider-Option für das schwache Modell sowie die Kontextgrösse je Anfrage | bei Messung prüfen | in OP-CLI-01 mitmessen. |
