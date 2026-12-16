# Faktenblatt llama.cpp-Server: Slots, Grammatik-Ausgabe, Betrieb mit CPU und GPU

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag, §03 Lokaler KI-Classifier, §08 Local AI Deployment, §10 T16, T18, T19, T20

Rolle: Infrastruktur-Rechercheur für ML-Betrieb. Grundlage und nicht wiederholt: `docs/architecture/lokale-ki-architektur.md` (Runtime-Vergleich Abschnitt 5, Deployment-Sicherheit Abschnitt 12, VRAM-Rechnung Abschnitt 10) und `docs/architecture/skalierbarkeit-und-kapazitaet.md` (Slot-Modell, α, Messplan LP-2). Parallel dazu: `docs/research/inferenz/vllm-faktenblatt.md`.

Abrufdatum aller Quellen: 15.12.2026 (Zürcher Zeit). Quellenkürzel `[L…]` siehe Abschnitt 9. Dokumentation und Quelltext wurden vom Branch `master` gelesen, nicht von einem Release-Tag. Es wurden keine eigenen Messungen durchgeführt und kein Server gestartet (Charter §10 Regel 2).

## 1. Kurzfassung

1. **Lizenz und Version:** MIT `[L2]`. Seit 2026 zwei Spuren: semantisch versionierte Releases `vX.Y.Z` und nächtliche Builds `b<Nummer>` `[L11]`. Homebrew führt am Abrufdatum `v1.1.1` (Commit `1579b025…`) als stabile Version `[L10]`.
2. **Parallelität:** `--parallel` Default `-1` = automatisch. Der Server setzt dann **4 Slots und einen gemeinsamen KV-Puffer** (`kv_unified = true`) `[L6]`. Mit gemeinsamem Puffer darf jeder Slot den ganzen Kontext belegen; eine feste Obergrenze je Slot entsteht erst mit `--no-kv-unified` oder `--kv-unified-per-slot` `[L1][L7][L8]`.
3. **Strukturierte Ausgabe:** JSON-Schema wird in eine GBNF-Grammatik übersetzt und beim Sampling erzwungen. Nicht unterstützte Schema-Merkmale werden **stillschweigend ignoriert** `[L3]`. Das Gateway muss deshalb jede Antwort selbst gegen das Schema prüfen (T16, siehe lokale-ki-architektur.md Abschnitte 6 und 9).
4. **Caches sind per Default aktiv:** In-Slot-Prompt-Cache (`--cache-prompt`, Default an) und ein RAM-Prompt-Cache (`--cache-ram`, Default 8192 MiB) `[L1][L5]`. **Neu gegenüber lokale-ki-architektur.md:** `--no-cache-prompt` setzt nur den Default; ein Request mit `"cache_prompt": true` schaltet die Wiederverwendung für diese Anfrage wieder ein `[L9]`. Für T18 genügt der Startschalter allein deshalb nicht (Abschnitt 5).
5. **Fail-closed-tauglich:** Überlange Prompts lehnt der Server mit Fehler ab, statt zu kürzen; Context Shift ist per Default aus `[L1][L8]`.
6. **Empfehlung:** Die Einordnung aus lokale-ki-architektur.md bleibt: `llama-server` als Zielruntime für Pilot und On-Prem. Bedingung ist das Startprofil in Abschnitt 6 und ein Konfigurationstest im Entrypoint. Für das Demo D1 bleibt Ollama (Charter §13).

## 2. Steckbrief

| Merkmal | Befund | Quelle |
|---|---|---|
| Lizenz | MIT, «Copyright (c) 2023-2026 The ggml authors» | `[L2]` |
| Stabile Version (Homebrew) | `v1.1.1`, Git-Revision `1579b02545274244eb159d204218d8dfab37baf0` | `[L10]` |
| Versionsschema | Releases `vX.Y.Z` (Build mit `-DLLAMA_BUILD_IS_DEV=OFF`), Nightlies `b<NUM>` vom Branch `master`; jedes Release zeigt auf einen Nightly-Build | `[L11]` |
| Veröffentlichungsrhythmus | Releases: wöchentlich vorgeschlagen, zusätzlich ausserplanmässig (Fehler, neue Modelle); laut Diskussion Vorschlag, keine bestätigte Regel. Nightlies: rund 10 bis 20 Merges pro Tag | `[L11]` |
| v1.0.0 | 13.11.2026 gemeinsam mit ggml v1.0.0, laut Sekundärquellen; Release-Seite nicht geprüft (Zugriff gesperrt) | `[L13]` UNVERIFIZIERT (Primärquelle) |
| Programm | `llama-server`, C/C++, HTTP über cpp-httplib | `[L1]` |
| Standard-Bind / Port | `127.0.0.1`, Port 9931 | `[L1]` |
| Backends (Container) | CPU, CUDA 12, CUDA 13, ROCm, MUSA, SYCL, Vulkan, OpenVINO | `[L4]` |
| Container-Images | `ghcr.io/ggml-org/llama.cpp:server`, `:server-cuda`, `:server-cuda13` usw.; GPU-Images laut Doku in CI nur gebaut, nicht getestet | `[L4]` |
| Modellformat | GGUF; Laden einer lokalen Datei mit `-m` | `[L1]` |
| Zugriffsschutz | `--api-key` / `--api-key-file`; `/health` ist ohne Schlüssel erreichbar | `[L1]` |

## 3. Serverparameter für Parallelität, Kontext, Stapel und Zeitgrenzen

| Parameter (Umgebungsvariable) | Default | Bedeutung | Quelle |
|---|---|---|---|
| `-np, --parallel` (`LLAMA_ARG_N_PARALLEL`) | `-1` = auto → 4 Slots und `kv_unified = true` | Zahl gleichzeitig bearbeiteter Anfragen | `[L1][L5][L6]` |
| `-cb, --cont-batching` | an | Kontinuierliche Stapelbildung über alle Slots | `[L1]` |
| `-c, --ctx-size` | `0` = aus dem Modell | Gesamtkontext des Servers (KV-Pool) | `[L1]` |
| `-kvu, --kv-unified` / `--no-kv-unified` | an, wenn Slotzahl automatisch | Ein gemeinsamer KV-Puffer für alle Sequenzen | `[L1]` |
| Kontext je Slot (abgeleitet) | mit `kv_unified`: `n_ctx`; sonst `n_ctx / n_parallel`, auf ein Vielfaches von 256 gerundet; immer höchstens der Trainingskontext | Feste Obergrenze je Slot nur ohne gemeinsamen Puffer | `[L7][L8]` |
| `--kv-unified-per-slot N` | nicht gesetzt | Obergrenze je Slot im gemeinsamen Puffer; ohne `-c` wird der Pool auf `n_parallel · N` gesetzt | `[L1][L6]` |
| `-b, --batch-size` | 2048 | Logische maximale Stapelgrösse (Tokens je Schritt) | `[L1]` |
| `-ub, --ubatch-size` | 512 | Physische maximale Stapelgrösse | `[L1]` |
| `-n, --n-predict` | `-1` = unbegrenzt | Maximale Ausgabetokens; muss gesetzt werden | `[L1]` |
| `-to, --timeout` | 3600 s | Lese-/Schreib-Timeout der HTTP-Verbindung | `[L1]` |
| `t_max_predict_ms` (Request) | 0 = aus | Zeitgrenze der Generierung; greift erst nach dem ersten Zeilenumbruch, gedacht für Code-Ergänzung | `[L1]` |
| `--threads-http` | `-1` | Threads für HTTP-Anfragen | `[L1]` |
| `-t, --threads` / `-tb` | `-1` / wie `-t` | CPU-Threads für Generierung bzw. Prompt-Verarbeitung | `[L1]` |
| `-ngl, --n-gpu-layers` | `auto` | Schichten im VRAM (Zahl, `auto`, `all`); `-dev none` = keine Auslagerung | `[L1]` |
| `-fit, --fit` | `on` | Passt **nicht gesetzte** Argumente an den Gerätespeicher an; Mindestkontext `--fit-ctx` 4096 | `[L1]` |
| `-fa, --flash-attn` | `auto` | Flash Attention | `[L1]` |
| `-ctk` / `-ctv` | `f16` | Datentyp des KV-Cache (u. a. `q8_0`, `q4_0`, `f8_e4m3`) | `[L1]` |
| `--context-shift` | aus | Verwerfen alter Tokens bei unendlicher Generierung | `[L1]` |
| `-sps, --slot-prompt-similarity` | 0.10 | Mindestübereinstimmung des Prompts mit dem Inhalt eines Slots für dessen Auswahl; 0.0 = aus | `[L1]` |
| `--sleep-idle-seconds` | `-1` = aus | Ruhezustand nach Leerlauf | `[L1]` |
| `--metrics` | aus | Prometheus-Endpunkt | `[L1]` |

Folgerungen für den Betrieb:

1. **Kein Default verwenden, der von der Umgebung abhängt.** `--parallel` auto, `-c 0`, `-ngl auto` und `--fit on` ergeben je nach Modell und Gerät andere Werte. Für reproduzierbare Freigaben (T20) alle vier explizit setzen und `--fit off`.
2. **Gemeinsamer KV-Puffer ist eine Verfügbarkeitsfrage.** Mit `kv_unified` darf ein einzelner Slot den ganzen Pool belegen; der Quelltext leert dann ruhende Slots («purging slot») `[L8]`. Für eine feste Bedienzeit je Slot (Slot-Modell in skalierbarkeit-und-kapazitaet.md) ist `--no-kv-unified` mit `-c = Slots · Kontext je Slot` die einfachere Wahl. Beispiel: `-np 8 -c 32768` ergibt 4096 Tokens je Slot (entspricht ANN-15 und Abschnitt 5.6 dort).
3. **Überlänge:** Ist der Prompt grösser als der Slot-Kontext, antwortet der Server mit einem Fehler vom Typ `EXCEED_CONTEXT_SIZE` `[L8]`. Das passt zu «bei Überlänge blockieren» (T18). Wird während der Generierung der Kontext voll, meldet `/completion` `truncated: true` `[L1]`; das Gateway behandelt beides als unvollständige Prüfung.
4. **Zeitgrenzen gehören ins Gateway.** Der Server-Timeout von 3600 s und `t_max_predict_ms` (Zeilenumbruch nötig) taugen nicht als Frist. Die Frist je Chunk, `n_predict` als harte Tokengrenze und die begrenzte Warteschlange setzt das Gateway (Master v0.2 §08). Eine eigene begrenzte Warteschlange des Servers ist in der gelesenen Doku nicht beschrieben; `/slots?fail_on_no_slot=1` liefert HTTP 503, wenn kein Slot frei ist `[L1]`.
5. **Betrieb nur mit CPU:** möglich (Image `:server`, `-dev none` oder `-ngl 0`). Leistungswerte für Qwen3 auf CPU wurden nicht gefunden; Durchsatz bestimmt der Messplan LP-2.

## 4. Grammatik- und JSON-Schema-Ausgabe

### 4.1 Mechanismus

| Weg | Feld | Wirkung | Quelle |
|---|---|---|---|
| Startparameter | `--grammar`, `--grammar-file` | GBNF-Grammatik für alle Anfragen | `[L1]` |
| `/completion` | `grammar` oder `json_schema` | Grammatikgestütztes Sampling je Anfrage | `[L1][L3]` |
| `/v1/chat/completions` | `response_format` mit `{"type":"json_object","schema":…}`, `{"type":"json_schema","schema":…}` oder OpenAI-Form `{"type":"json_schema","json_schema":{"schema":…}}` | dasselbe, OpenAI-kompatibel | `[L1][L3]` |
| Übersetzung | JSON-Schema → GBNF (Teilmenge von JSON Schema) | Tokens, die die Grammatik verletzen, sind beim Sampling ausgeschlossen | `[L3]` |
| Sichtbarkeit für das Modell | Schema wird **nicht** in den Prompt eingefügt (ausser bei Tool-Calls) | Format muss im Systemprompt beschrieben werden | `[L3]` |

### 4.2 Grenzen (laut Doku, Stand `master`)

| Nr. | Grenze | Folge für den Klassifikator | Quelle |
|---|---|---|---|
| G1 | Nicht unterstützte Merkmale werden **stillschweigend übersprungen** | Schema-Gültigkeit der Antwort ist nicht garantiert; Gateway validiert strikt (Pydantic `extra="forbid"`) | `[L3]` |
| G2 | `additionalProperties` Default `false` (abweichend vom JSON-Schema-Standard) | passt zu unserem strikten Vertrag | `[L3]` |
| G3 | `properties` nicht mit `anyOf`/`oneOf` im selben Typ kombinierbar; `prefixItems` defekt; verschachtelte `$ref` defekt | Schema flach halten, keine Diskriminator-Unions | `[L3]` |
| G4 | `minimum`/`maximum` nur für `integer`; `pattern` muss mit `^` beginnen und mit `$` enden | Konfidenz als Ganzzahl oder Enum statt Fliesskomma | `[L3]` |
| G5 | Nicht geplant: `uniqueItems`, `contains`, `not`, `if/then/else` | Dubletten- und Logikprüfung im Gateway | `[L3]` |
| G6 | Die Grammatik erzwingt Syntax, nicht Wahrheit: erfundene Zitate oder Spans bleiben möglich | T17 unverändert nötig | Schlussfolgerung |

### 4.3 Wirkung auf die Geschwindigkeit

| Aussage | Quelle |
|---|---|
| «Grammars currently have performance gotchas» (Verweis auf Issue 4218) | `[L3]` |
| `x? x? x? …` (N-fach optional) kann «extremely slow sampling» verursachen; stattdessen `x{0,N}` | `[L3]` |
| `additionalProperties: false` erzeugt schnellere Grammatiken | `[L3]` |
| Bezifferter Overhead der Grammatik je Token für Qwen3 | nicht gefunden; **im Spike messen** (Faktor «mit/ohne Schema» in LP-2) |
| Grammatik kürzt die Ausgabe nicht; die Ausgabelänge (rund 19 Tokens je Entität, lokale-ki-architektur.md) bleibt der Haupttreiber | Schlussfolgerung |

Regel: `maxItems` im Schema setzen und zusätzlich `n_predict` begrenzen; das Gateway prüft, ob die Grenze erreicht wurde (`IncompleteCoverage`, lokale-ki-architektur.md Abschnitt 7).

## 5. Prompt- und KV-Cache zwischen Anfragen (Bezug §08, T18)

### 5.1 Cache-Ebenen

| Ebene | Default | Verhalten | Abschalten | Quelle |
|---|---|---|---|---|
| C1 In-Slot-Prefix-Wiederverwendung | an (`--cache-prompt`; Request-Feld `cache_prompt` Default = Serverwert) | Neuer Prompt wird mit den Tokens im Slot verglichen; nur der abweichende Rest wird gerechnet | `--no-cache-prompt` **und** jede Anfrage mit `"cache_prompt": false` | `[L1][L8][L9]` |
| C2 Slot-Auswahl nach Ähnlichkeit | `-sps 0.10` | Anfrage geht bevorzugt an den Slot mit ähnlichstem Vorinhalt | `-sps 0.0` | `[L1]` |
| C3 RAM-Prompt-Cache | `--cache-ram 8192` MiB | Slot-Zustände werden im Hauptspeicher abgelegt und für neue Anfragen geladen | `--cache-ram 0` | `[L1][L5][L8]` |
| C4 Ruhende Slots in C3 sichern | an, braucht C3 | Beim Start einer neuen Aufgabe werden ruhende Slots in den RAM-Cache kopiert | `--no-cache-idle-slots` (fällt mit `--cache-ram 0` automatisch weg) | `[L1][L8]` |
| C5 KV-Wiederverwendung mit Verschiebung | `--cache-reuse 0` = aus | Teilstücke ab N Tokens per KV-Shift wiederverwenden; braucht C1 | Default belassen | `[L1]` |
| C6 Slot-Speicherung auf Platte | aus | `/slots/{id}?action=save|restore|erase` nur mit `--slot-save-path` | Parameter nie setzen | `[L1]` |
| C7 Kontext-Checkpoints | 32 je Slot | Für Modelle mit Sliding-Window-Attention | Wirkung für Qwen3 nicht geprüft | `[L1]` |

### 5.2 Befund aus dem Quelltext

1. Pro Anfrage wird `cache_prompt` mit dem Serverwert vorbelegt; das Request-Feld überschreibt ihn: `params.cache_prompt = params_base.cache_prompt;` und `field_bool("cache_prompt", …)` in `server-schema.cpp` `[L9]`.
2. Die Wiederverwendung greift, wenn `slot.task->params.cache_prompt` wahr ist: `n_past = slot.prompt.tokens.get_common_prefix(input_tokens)` `[L8]`.
3. Folge: Wer den Server direkt erreicht, kann C1 trotz `--no-cache-prompt` einschalten. Schutz entsteht nur durch Netztrennung (nur das Gateway spricht mit dem Server, Master v0.2 §08) plus Adapter, der `cache_prompt: false` fest setzt und das Feld nie aus Kundendaten übernimmt.

### 5.3 Risikobewertung Mandanten-Wiederverwendung (T18)

| Nr. | Risiko | Mechanismus | Bewertung mit Defaults | Bewertung mit Profil (Abschnitt 6) |
|---|---|---|---|---|
| R1 | Timing-Seitenkanal über gemeinsamen Präfix | Kürzere Zeit bis zum ersten Token, wenn ein anderer Mandant denselben Präfix gesendet hat. Für llama.cpp auf Apple Metal repliziert (Verhältnis kalt/gecacht 0.093) `[L12]` | **hoch**: C1 bis C3 an, C2 lenkt ähnliche Prompts gezielt auf denselben Slot | gering: C1 bis C4 aus; Restrisiko Batch-Effekte |
| R2 | Inhalt eines Mandanten in der Antwort eines anderen | Wiederverwendeter KV-Zustand ist bei identischem Präfix rechnerisch gleichwertig; ein direkter Inhaltsabfluss ist dafür nicht dokumentiert | mittel (UNVERIFIZIERT (Modellwissen): Trennung der Sequenzen im gemeinsamen KV-Puffer über Sequenz-IDs) | gering |
| R3 | Nichtdeterministische Resultate | Doku: `cache_prompt` kann nichtdeterministische Ergebnisse verursachen, weil Logits je Stapelgrösse nicht bitgleich sind `[L1]` | mittel (T20 Reproduzierbarkeit) | gering; Batch-Effekte aus kontinuierlicher Stapelbildung bleiben |
| R4 | Rohtext im Hauptspeicher über die Anfrage hinaus | C3 hält bis 8 GiB Prompt-Zustände; auch ohne Caches bleiben Tokens und KV eines Slots bis zum Überschreiben im Speicher `[L8]` | hoch | Restrisiko gemäss §08 («laufzeitbedingte Speicherresiduen»); kein Swap, kein Core-Dump |
| R5 | Persistenz auf Platte | C6, `--log-prompts-dir`, Ausführlichkeit > 9 schreibt Debug-Daten in HTTP-Antworten `[L1][L9]` | gering (alles Default aus) | Entrypoint verweigert Start, wenn gesetzt |
| R6 | Einsicht über Monitoring | `/slots` per Default an; zeigt Slot-Zustand und Sampling-Parameter `[L1]` | mittel | `--no-slots` |

Fazit: Mit Defaults ist T18 **nicht** erfüllt. Mit Profil P1 und den Regeln aus 5.2 ist «keine Wiederverwendung von Cache zwischen Actor- oder Tenant-Kontexten» konfigurativ erreichbar. Nachweis über einen T18-Testfall: zweimal derselbe Präfix aus zwei Tenant-Kontexten, `tokens_cached` bzw. `timings.cache_n` muss 0 sein (Feldname vor dem Test gegen den gepinnten Build prüfen) und `/metrics` ohne Cache-Treffer.

Kosten: Ohne C1 wird der Systemprompt je Anfrage neu gerechnet; Schätzung in lokale-ki-architektur.md Abschnitt 12 (0.1 bis 0.2 s). Die salzbasierte Alternative aus `[L12]` (Cache je Prinzipal getrennt) bietet llama.cpp laut gelesener Doku nicht.

## 6. Startprofil P1 (Pilot, ein Klassifikator je Karte)

| Nr. | Einstellung | Zweck |
|---|---|---|
| 1 | `-m /models/<datei>.gguf` mit geprüftem SHA-256; nie `-hf`, `-hfr`, `-hfd` | kein Download, festes Artefakt (§08) |
| 2 | `--offline` | verhindert Netzzugriff des Programms `[L1]`; Egress-Sperre zusätzlich auf Netzebene (T19) |
| 3 | `-np <c> --no-kv-unified -c <c · ctx_slot> --fit off -ngl all -n <max>` | gedeckelte Parallelität, feste Slot-Grösse, reproduzierbar |
| 4 | `--no-cache-prompt --cache-ram 0 -sps 0.0`, kein `--cache-reuse`, kein `--slot-save-path` | Abschnitt 5 |
| 5 | Adapter sendet immer `"cache_prompt": false` und `"chat_template_kwargs": {"enable_thinking": false}` | 5.2; Thinking aus `[L1]` |
| 6 | `--no-webui --no-slots`, kein `--props`, kein `--ui-mcp-proxy` | Angriffsfläche |
| 7 | `--api-key-file`, Bind nur internes Netz | §08 |
| 8 | Logstufe ≤ 3 (`-lv 3` ist Default), kein `-v`, kein `--log-prompts-dir`, kein `--log-file` mit Inhalten | keine Rohtexte in Logs; Log-Canary T19 |
| 9 | `--metrics` nur im internen Netz | technische Metriken ohne Inhalte |
| 10 | Image per Digest pinnen oder aus Tag mit fester Commit-ID bauen, `LLAMA_BUILD_UI=OFF` `[L11]` | T20, kleinere Angriffsfläche |

Der Entrypoint prüft die effektive Konfiguration (Startlog `n_slots`, `n_ctx_slot`, `kv_unified` `[L8]`) und bricht bei Abweichung ab.

## 7. Lizenz, Pinning und Bezugsweg

| Thema | Befund | Quelle |
|---|---|---|
| Lizenz | MIT; bei Weitergabe von Binärdateien Lizenztext beilegen (SBOM für On-Prem, §08) | `[L2]` |
| Abhängigkeiten im Build | Homebrew-Formel: `ggml`, `openssl@4`; Build: `cmake`, `node` (für die Web-Oberfläche) | `[L10]` |
| Pinning Release | Tag `vX.Y.Z` plus Commit-ID; Release-Tags entstehen nur, wenn die interne ggml-Kopie dem freigegebenen ggml entspricht | `[L11]` |
| Pinning Nightly | Tag `b<NUM>`; für Pilot nicht empfohlen (täglich viele Merges) | `[L11]` |
| Container | `ghcr.io/ggml-org/llama.cpp:server-cuda` bzw. `:server-cuda13`; Release-Tags `vX.Y.Z` für Images sind angekündigt («in the future»), deshalb immer per `@sha256:`-Digest pinnen | `[L4][L11]` |
| Bezug ohne automatischen Download | (a) Quellcode am Tag, Build in eigener CI, Artefakt in freigegebener Registry; (b) Image per Digest spiegeln. Modell als lokale GGUF-Datei mit `-m`. `-hf` lädt von Hugging Face und holt mit `--mmproj-auto` (Default an) zusätzlich Projektordateien `[L1]` | `[L1][L4]` |
| Änderungsfrequenz | Optionen und Defaults ändern sich zwischen Builds (Beispiel: Port, Auto-Slots, `--fit`); jede Build-Aktualisierung durchläuft T16 bis T20 | `[L1][L6]`; Beispiele aus Abgleich mit Modellwissen: UNVERIFIZIERT (Modellwissen) |

## 8. Einordnung gegenüber Ollama

| Kriterium | `llama-server` direkt | Ollama | Quelle |
|---|---|---|---|
| Technische Basis | llama.cpp | im Spike-Setup läuft der Runner als `llama-server`-Unterprozess; ob alle Modelle diesen Pfad nutzen, ist offen | lokale-ki-architektur.md Abschnitt 5; UNVERIFIZIERT (Modellwissen) für den Engine-Anteil |
| Parallelität | `-np`, auto = 4 Slots | `OLLAMA_NUM_PARALLEL`, Default 1 | `[L6]`; lokale-ki-architektur.md |
| Cache-Steuerung | C1 bis C6 einzeln schaltbar | kein dokumentierter Schalter für den flüchtigen Cache des GPU-Runners | `[L1]`; lokale-ki-architektur.md |
| Überlänge | Fehler statt Kürzung | `truncate`/`shift` per Default aktiv | `[L8]`; lokale-ki-architektur.md |
| Modellbezug | nur lokale Datei, `--offline` | Registry-Pull, Tags beweglich | `[L1]`; lokale-ki-architektur.md |
| Strukturierte Ausgabe | GBNF/JSON-Schema mit Grenzen G1 bis G5 | `format` mit JSON-Schema | `[L3]`; Grenzen bei Ollama nicht geprüft |
| Chat-Template, Thinking | selbst verantworten (`--jinja` Default an, `chat_template_kwargs`) | im Modellpaket enthalten, Feld `think` | `[L1]`; lokale-ki-architektur.md |

Was man gewinnt:

1. Explizite, prüfbare Schalter für alle §08-Forderungen (Caches, Persistenz, Netz, Logs).
2. Echte Parallel-Slots mit kontinuierlicher Stapelbildung; Ollama-Default ist seriell.
3. Fail-closed bei Überlänge; ein einzelnes Programm ohne Registry- oder Cloud-Funktion.

Was man selbst betreiben muss:

1. Build oder Image-Pinning, Lizenz- und SBOM-Pflege, Prüfung jeder neuen Version (hoher Rhythmus).
2. Chat-Template und Thinking-Steuerung je Modell, Modelldatei mit SHA-256 und Ablage.
3. Health und Neustart (`/health`), Slot- und VRAM-Planung, Konfigurationsprüfung im Entrypoint.
4. Warteschlange und Fristen im Gateway (der Server bietet dafür nur `fail_on_no_slot`).
5. Abschalten der Komfortfunktionen (Web-Oberfläche, `/slots`, MCP-Proxy).

## 9. Quellen (abgerufen am 15.12.2026)

- `[L1]` Server-README: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md
- `[L2]` Lizenz: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/LICENSE
- `[L3]` GBNF-Leitfaden und JSON-Schema-Grenzen: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/grammars/README.md
- `[L4]` Docker: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/docs/docker.md
- `[L5]` Parameter und Defaults: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/common/arg.cpp und …/common/common.h
- `[L6]` Serverstart (Auto-Slots, Pool-Grösse): https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/server.cpp
- `[L7]` Kontext je Sequenz: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/src/llama-context.cpp
- `[L8]` Slot- und Cache-Logik: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/server-context.cpp
- `[L9]` Request-Parameter: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/server-schema.cpp
- `[L10]` Homebrew-Formel (Version, Lizenz, Revision): https://formulae.brew.sh/api/formula/llama.cpp.json
- `[L11]` Diskussion «releases and versioning of ggml-org projects»: https://github.com/ggml-org/ggml/discussions/1579
- `[L12]` Addagada, «Governing the KV Cache: Preventing Timing Side-Channel Leakage in Multi-Tenant LLM Inference», arXiv 2608.09225 (10.08.2026): https://arxiv.org/abs/2608.09225
- `[L13]` Sekundärquellen zu v1.0.0: https://dev.to/delimitter/llamacpp-and-ggml-ship-v100-semantic-versioning-comes-to-the-local-ai-stack-1ag4 und https://computingforgeeks.com/llama-cpp-1-0-whats-new/ (nicht gegen die Release-Seite geprüft)

Einschränkungen: GitHub-API und Release-Seite waren aus der Arbeitsumgebung gesperrt; die Liste der Release-Tags, ihre Daten und ein offizielles Sicherheitsadvisory zu Prompt-Caches wurden deshalb nicht direkt geprüft. Eine Websuche fand kein llama.cpp-Advisory zu diesem Seitenkanal.

## 10. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-LCPP-1 | Angaben vom Branch `master` statt vom Tag `v1.1.1` | gegen Tag nachprüfen / mit `master` weiterarbeiten | vor ADR gegen den gepinnten Tag prüfen |
| OP-LCPP-2 | Request-Feld `cache_prompt` überschreibt `--no-cache-prompt` | Adapter-Regel plus Netztrennung / Patch oder Upstream-Vorschlag für harte Sperre | Adapter-Regel und T18-Testfall; Upstream-Vorschlag prüfen |
| OP-LCPP-3 | Overhead der Grammatik und Verhalten von `maxItems` bei Qwen3 nicht gemessen | Faktor in LP-2 / nicht messen | in LP-2 aufnehmen |
| OP-LCPP-4 | Release-Rhythmus und Docker-Release-Tags nur aus Diskussion belegt | Release-Seite prüfen, sobald erreichbar | vor Pilot klären; bis dahin Digest-Pinning |
| OP-LCPP-5 | Speicherresiduen (KV, RAM) nach Anfrageende | Restrisiko akzeptieren / Slot nach jeder Anfrage leeren (`erase` braucht `--slot-save-path`, daher nein) | als Restrisiko gemäss §08 dokumentieren; kein Swap, keine Core-Dumps |
