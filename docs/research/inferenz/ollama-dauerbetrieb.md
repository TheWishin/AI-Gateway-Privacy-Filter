# Faktenblatt: Ollama im Dauerbetrieb des lokalen Klassifikators

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag, §03 Lokaler KI-Classifier und Fail closed, §08 Local AI Deployment, §10 T03, T15, T16, T18, T19; ADR-003

Rolle: Infrastruktur-Rechercheur für ML-Betrieb. Grundlage, nicht wiederholt: `docs/architecture/lokale-ki-architektur.md` (Runtime-Vergleich, GAP-LAI-02, Entscheid E3) und `docs/architecture/skalierbarkeit-und-kapazitaet.md` (Slots, Warteschlange, GAP-SCL-04).

## 1. Kurzfazit

| Einsatz | Urteil | Begründung (Details in den Abschnitten 3 bis 8) |
|---|---|---|
| Entwicklung und Spike | geeignet | Einfache Modellverwaltung, Schema-Ausgabe per `format`, Thinking-Schalter. Alle fail-open-Defaults sind per Request oder Umgebungsvariable abschaltbar. |
| Pilot (synthetische Daten, ein Gateway-Worker) | bedingt geeignet | Nur mit der Härtung aus Abschnitt 9 und mit eigener Warteschlange im Gateway. Zwei Punkte lassen sich in Ollama nicht abschalten: der Prompt-Cache im Arbeitsspeicher und die feste Log-Stufe `trace` des Unterprozesses `llama-server`. Beide lassen sich nur mit Tests (T19) eingrenzen. |
| Ausbau (On-Prem, mehrere Tenants, hohe Last) | nicht empfohlen | Kein abschaltbarer Prompt-Cache, Registry- und Cloud-Funktionen im selben Binärprogramm, Warteschlange nur teilweise begrenzt. Das stützt Entscheid E3 aus `lokale-ki-architektur.md` (Zielruntime `llama-server`). |

Wichtigster neuer Befund gegenüber den Grundlagendokumenten: `OLLAMA_MAX_QUEUE` begrenzt laut Quellcode nur die Anfragen, die auf den Scheduler warten. Anfragen an ein bereits geladenes Modell warten an einer Semaphore ohne Längengrenze (Abschnitt 4). Die begrenzte Warteschlange nach §08 muss deshalb im Gateway liegen.

## 2. Version, Lizenz und Quellenlage

| Punkt | Befund | Quelle |
|---|---|---|
| Aktuelle stabile Version | 0.40.22 (Docker-Tag `0.40.22` und `latest`, beide 11.12.2026). Neuer ist nur `0.40.23-rc0` vom 14.12.2026, ein Release Candidate. | [O17] |
| GitHub-Release-Seite | Abruf über den Proxy verweigert (HTTP 403). Die Version ist deshalb nur über Docker Hub geprüft. | eigener Abrufversuch |
| Lizenz | MIT, «Copyright (c) Ollama» | [O16] |
| Container-Image | Setzt `OLLAMA_HOST=0.0.0.0:11434`, keine `USER`-Anweisung, startet also als root. | [O15] |
| Architektur | Alle GGUF-Modelle laufen über `llama-server` (llama.cpp) als Unterprozess. Ollama ruft ihn mit `--offline` und `--no-webui` auf. | [O3] |

Vorbehalt: Die Quellcodebefunde wurden auf dem Branch `main` erhoben. Die tragenden Stellen (Warteschlange und 503, OOM-Kontextsenkung nur bei automatischem Kontext, Kürzung und HTTP 400, Semaphore, `cache_prompt: true`, `--log-verbosity 4`, `--offline`, Defaults von `OLLAMA_MAX_QUEUE` und `OLLAMA_NUM_PARALLEL`, Default `shift`, TRACE-Logs des Parsers, `gin.Default()`) sind im Prüfschritt zusätzlich im Quellcode des Tags `v0.40.22` gleichlautend gefunden worden [O20]. Das ist eine Codelesung, kein Laufzeittest. Jede Verhaltensaussage wird im Spike gegen die gepinnte Version bestätigt (siehe Offene Punkte).

## 3. Betriebsrelevante Einstellungen

Spalte «Empfehlung» gilt für den Klassifikator im Pilot. Werte mit «Annahme» stammen aus dem Rechenmodell in `skalierbarkeit-und-kapazitaet.md` und werden im Spike bestätigt.

### 3.1 Umgebungsvariablen des Servers

| Variable | Default | Empfehlung Klassifikator | Begründung | Quelle |
|---|---|---|---|---|
| `OLLAMA_NUM_PARALLEL` | 0, das heisst Backend-Default: 1 ausser MLX auf Metal | 4 als Startwert, Messreihe 1/2/4/8 (Annahme) | Parallel-Slots sind Voraussetzung für p95. Ollama multipliziert den Kontext mit der Slotzahl (`-c num_ctx × parallel`), der VRAM-Bedarf steigt entsprechend. | [O1] [O3] [O9] |
| `OLLAMA_MAX_QUEUE` | 512 | gleich `OLLAMA_NUM_PARALLEL` | Wirkt nur auf die Scheduler-Warteschlange (Abschnitt 4). Ein kleiner Wert macht Überlast früh sichtbar. Die eigentliche Begrenzung liegt im Gateway. | [O1] [O2] [O9] |
| `OLLAMA_KEEP_ALIVE` | 5m | `-1` (Modell bleibt geladen) und Aufwärmanfrage beim Start | Nach 5 Minuten ohne Anfrage wird entladen. Das erneute Laden verzögert die nächste Anfrage. Negative Werte bedeuten «unbegrenzt», 0 bedeutet «sofort entladen». | [O1] [O9] |
| `OLLAMA_MAX_LOADED_MODELS` | 0 (laut FAQ 3 × Anzahl GPUs, bei CPU 3) | 1 | Ein zweites Modell auf derselben Karte verdrängt den Klassifikator oder verkleinert dessen Kontext. | [O1] [O9] |
| `OLLAMA_CONTEXT_LENGTH` | 0, das heisst automatisch: 4k unter 24 GiB, 32k bei 24–48 GiB, 256k ab 48 GiB VRAM | nicht verwenden; `num_ctx` je Request fest setzen | Auf der Referenzkarte RTX 3090 (24 GB) ergäbe der Default 32k je Slot. Ein Kontext aus der Automatik kann bei Speichermangel stillschweigend sinken (Abschnitt 5.3). | [O1] [O10] [O2] |
| `OLLAMA_LOAD_TIMEOUT` | 5m | 2m | Begrenzt das Hängen beim Laden. Laden ist ein Start- oder Wartungsvorgang, kein Pfad pro Anfrage. | [O1] |
| `OLLAMA_HOST` | 127.0.0.1:11434, im Container 0.0.0.0:11434 | nur internes Netz, Port nicht veröffentlichen | Die lokale API hat keine Zugriffskontrolle für Gateway-Workloads, Abschnitt 8. | [O9] [O15] |
| `OLLAMA_NO_CLOUD` | aus | `1` | Schaltet Cloud-Modelle und Websuche ab, Log-Zeile `Ollama cloud disabled: true` | [O1] [O9] |
| `OLLAMA_DEBUG` | INFO (0) | nicht gesetzt oder 0; Start verweigern, wenn gesetzt | 1 = DEBUG, 2 = TRACE. Auf TRACE loggt der Parser Modellein- und Modellausgaben (`content`). | [O1] [O4] |
| `OLLAMA_DEBUG_LOG_REQUESTS` | aus | nicht gesetzt; Start verweigern, wenn gesetzt | Schreibt Request-Bodies und Replay-Befehle in ein Temp-Verzeichnis | [O1] [O7] |
| `OLLAMA_KV_CACHE_DISK_SIZE` | 10 % der Platte (nur MLX) | `0` | Plattencache für Konversationen, nur MLX-Backend; vorsorglich aus | [O1] |
| `OLLAMA_KV_CACHE_TYPE` | f16 | f16 | Quantisierter KV-Cache spart VRAM, die Wirkung auf die Erkennungsqualität ist nicht gemessen | [O1] |
| `OLLAMA_MODELS` | Benutzerverzeichnis | eigenes Volume, nur lesbar eingebunden | Unterbindet Laufzeitänderungen am Modellbestand (Abschnitt 8) | [O1] |

### 3.2 Request-Parameter (`/api/chat`)

| Parameter | Default | Empfehlung | Begründung | Quelle |
|---|---|---|---|---|
| `options.num_ctx` | aus `OLLAMA_CONTEXT_LENGTH` oder automatisch | fest, Startwert 4'096 (Annahme: Systemprompt rund 500, Chunk 1'000–1'500, Ausgabereserve) | Gilt je Slot. Werte über der Trainingslänge kappt Ollama mit einer Warnung im Log, ohne Fehler. Deshalb `num_ctx` ≤ `n_ctx_train` prüfen. | [O3] [O6] |
| `truncate` | `true` (nicht gesetzt) | `false` | Bei `true` werden ältere Nachrichten verworfen und der Prompt kann in der Mitte gekürzt werden (Abschnitt 5.2) | [O4] [O5] [O6] |
| `shift` | `true` (nicht gesetzt) | `false` | Bei `true` schiebt der Server den Kontext, statt mit einem Fehler abzubrechen | [O3] [O6] |
| `options.num_predict` | unbegrenzt | aus dem Chunk-Plan abgeleitetes Limit | Ein erreichtes Limit ergibt `done_reason: "length"`. Das ist ein Prüfsignal und kein Treffer. | [O3] |
| `format` | keins | JSON-Schema des Klassifikators | Abschnitt 6 | [O11] [O14] |
| `keep_alive` | Serverwert | weglassen | Ein gesetzter Wert überschreibt `OLLAMA_KEEP_ALIVE`. Eine einheitliche Steuerung über den Server vermeidet versehentliches Entladen. | [O9] |
| `think` | modellabhängig | `false` | Siehe `lokale-ki-architektur.md` Abschnitt 3 | [O6] |
| `options.temperature`, `options.seed` | modellabhängig | 0 und fester Seed | Die Doku empfiehlt Temperatur 0 für strukturierte Ausgaben | [O11] |
| `stream` | `true` | `false` | §03: keine Teilresultate verarbeiten. Bei Streaming bleibt der HTTP-Status 200, auch wenn mittendrin ein Fehler auftritt. | [O12] |

## 4. Parallelität und Warteschlange

| Nr. | Befund (Lesart des Quellcodes `main`) | Quelle |
|---|---|---|
| 1 | Eine Anfrage an ein geladenes Modell geht direkt an den Runner (`useLoadedRunner`). Nur Anfragen, die ein Laden oder Neuladen auslösen, gehen in den Kanal `pendingReqCh` mit der Kapazität `OLLAMA_MAX_QUEUE`. | [O2] |
| 2 | Ist der Kanal voll, antwortet der Server sofort mit HTTP 503 und `server busy, please try again.  maximum pending requests exceeded`. | [O2] [O4] [O12] |
| 3 | Im Runner wartet jede Anfrage an einer Semaphore mit `numParallel` Plätzen (`sem.Acquire(ctx, 1)`). Für diese Wartestelle ist keine Längengrenze definiert. Sie endet nur, wenn ein Platz frei wird oder der Client die Verbindung abbricht; dann bricht der Runner ab und loggt `aborting completion request due to client closing the connection`. Ein Abbruch schon in der Scheduler-Phase wird als Status 499 «request canceled» abgebildet. | [O3] [O4] |
| 4 | `llama-server` wird mit `-np <numParallel>` gestartet. Laut llama.cpp-README läuft er mit Continuous Batching. | [O3] [O19] |
| 5 | Ein Modell, das nicht ganz in den VRAM passt, kann auch teilweise auf der CPU geladen werden (Anzeige `PROCESSOR` in `ollama ps`). Das ergibt keinen Fehler, aber eine deutlich höhere Latenz. Fallen die GPUs bei der Erkennung aus, weicht Ollama auf die CPU aus (Troubleshooting-Doku). | [O2] [O10] [O13] |

Abbildung auf §08 «Parallelität deckeln, bounded queue und Timeouts»:

1. Das Gateway ist Eigentümer der Warteschlange: feste Tiefe, Deadline je Eintrag, höchstens `OLLAMA_NUM_PARALLEL` gleichzeitige Aufrufe je Ollama-Instanz. Für mehrere Worker gilt GAP-SCL-04.
2. Jeder Aufruf hat eine harte Deadline auf Clientseite. Bei Ablauf bricht das Gateway die Verbindung ab. Dadurch verlässt die Anfrage auch die Semaphore (Befund 3).
3. Die Bereitschaftsprüfung verlangt über `/api/ps`, dass genau das freigegebene Modell geladen ist und vollständig auf der GPU läuft. Sonst ist die Instanz nicht bereit.

## 5. Grenzfälle und Abbildung auf fail-closed (§03)

### 5.1 Entscheidungstabelle

| Situation | Verhalten von Ollama (belegt) | Erkennung im Adapter | Gateway-Reaktion |
|---|---|---|---|
| Scheduler-Warteschlange voll | HTTP 503, Fehlertext siehe Abschnitt 4 [O2][O4] | Status 503 | Block, `NOT_ANALYZABLE`; keine andere Route, kein Retry auf einen anderen Dienst |
| Wartestelle im Runner zu lang | keine Antwort, Wartezeit unbegrenzt [O3] | eigene Deadline läuft ab | Block (T03, T16) |
| Prompt länger als Kontext, `truncate:true`, `shift:true` (Default) | Ältere Nachrichten fallen weg. Danach kürzt der Runner den Prompt in der Mitte und schreibt nur eine Warnung ins Log (`truncating input prompt`). HTTP 200. [O3][O5] | nicht zuverlässig. Höchstens `prompt_eval_count` kleiner als die vorab gezählten Tokens | durch Request-Parameter ausschliessen (Abschnitt 3.2) |
| Prompt länger als Kontext, `truncate:false`, `shift:false` | HTTP 400 mit `promptTooLongMessage` [O3] | Status 400 | Block, `NOT_ANALYZABLE` (T18) |
| Prompt passt, Ausgabe stösst an den Kontext, `shift:false` | `num_predict` wird auf den Restkontext gekappt, die Antwort endet mit `done_reason: "length"` [O3] | `done_reason != "stop"` | Block |
| `num_ctx` grösser als die Trainingslänge | stillschweigend auf die Trainingslänge gekappt, nur eine Log-Warnung [O3] | Konfigurationsprüfung beim Start | Start verweigern |
| Speichermangel beim Laden, `num_ctx` automatisch | Ollama senkt den automatischen Kontext und versucht es einmal neu. Danach entlädt es die anderen Modelle und versucht es erneut. [O2] | geladener Kontext in `/api/ps` (Spalte `CONTEXT`) weicht vom Sollwert ab | `num_ctx` explizit setzen, Abweichung = nicht bereit |
| Speichermangel beim Laden, `num_ctx` explizit | keine Kontextsenkung; Fehler an den Client, HTTP 500 (Default-Zweig) [O2][O4] | Status 500 | Block, Alarm |
| Speichermangel oder Absturz während der Inferenz | Fehlerbild nicht dokumentiert. **UNVERIFIZIERT (Modellwissen):** HTTP 500 oder Verbindungsabbruch | Status ≠ 200 oder fehlendes `done: true` | Block (T16) |
| Modell nicht vorhanden | HTTP 404 `model "<name>" not found, try pulling it first`, kein automatischer Download [O4] | Status 404 | Block, Alarm (Konfigurationsfehler) |
| Antwort verletzt Schema oder Spans | siehe Abschnitt 6 | Engine-Validierung | Block (T16, T17) |

### 5.2 Stille Kürzung: Antwort ja

Ja, mit den Defaults kürzt Ollama stillschweigend. Belegt sind zwei Stufen: `chatPrompt` verwirft ältere Nachrichten, behält aber die System- und die letzte Nachricht [O5]. Danach kürzt der Runner den Token-Prompt: Er behält `num_keep` Tokens und verwirft rund die Hälfte des restlichen Kontexts [O3]. Der Client erhält HTTP 200. Das bestätigt GAP-LAI-02. Pflicht im Adapter:

1. `truncate:false` und `shift:false` in jedem Request.
2. Die Tokens werden vor dem Aufruf gezählt (Chunk-Plan). `prompt_eval_count` enthält laut Code auch die aus dem Prompt-Cache übernommenen Tokens (`cache_n + prompt_n`) [O3]. Ollama bietet aber keinen Tokenisierungs-Endpunkt (Routenliste in [O4]). Ein exakter Gleichheitsvergleich ist deshalb nur möglich, wenn das Gateway denselben Tokenizer und dasselbe Chat-Template nachbildet. Sonst gilt eine Plausibilitätsprüfung: `prompt_eval_count` nicht kleiner als die vorab geschätzte Untergrenze. Die eigentliche Sperre gegen Kürzung bleibt Punkt 1 (HTTP 400 statt Kürzung). Änderungsvorschlag für den Spike: Tokenzählung des Gateways gegen `prompt_eval_count` kalibrieren.
3. `done_reason == "stop"` und `done == true`, sonst Block.

### 5.3 Speichermangel

Die automatische Kontextsenkung (Tabelle 5.1) ist ein zweiter, weniger sichtbarer Kürzungsweg. Mit explizitem `num_ctx` entfällt sie [O2]. Der VRAM-Bedarf wächst mit `num_ctx × OLLAMA_NUM_PARALLEL` [O3][O9]. Die Slotzahl wird deshalb zusammen mit `num_ctx` gemessen und festgelegt, nicht einzeln.

## 6. Strukturierte Ausgaben

| Punkt | Befund | Quelle |
|---|---|---|
| Mechanismus | Feld `format`: `"json"` oder ein JSON-Schema. Ollama reicht das Schema als `json_schema` an `llama-server` weiter. Dieser übersetzt es in eine GBNF-Grammatik und beschränkt damit die Token-Auswahl (Constrained Decoding). Bei Thinking-Modellen gilt die Grammatik erst nach dem Thinking-Teil. | [O3] [O11] [O18] |
| Schema im Prompt | Das Schema wird nicht in den Prompt eingefügt. Die Doku empfiehlt, es zusätzlich im Prompt zu beschreiben. | [O11] [O18] |
| Unterstützt (Auswahl) | `type`, `properties`, `required`, `items`, `enum`, `minLength`/`maxLength`, `minItems`/`maxItems`, `minimum`/`maximum` für `integer`, `pattern` mit `^…$` | [O18] |
| Nicht oder fehlerhaft unterstützt | `prefixItems`, verschachtelte `$ref`, `properties` zusammen mit `anyOf`/`oneOf` im selben Typ, `patternProperties`, `uniqueItems`, `contains`, `not`, `if`/`then`/`else`, Zahlengrenzen für `number`, Formate `uri` und `email` | [O18] |
| Stilles Überspringen | «Unsupported features are skipped silently»: Ein nicht unterstütztes Schlüsselwort wird ohne Fehler ignoriert. | [O18] |
| `additionalProperties` | Die Grammatik setzt per Default `false`, weicht also von der JSON-Schema-Norm ab | [O18] |
| Mengen- und Längengrenzen | Ein erzwungenes `maxItems` oder `maxLength` beendet die Ausgabe regulär mit gültigem JSON (siehe `lokale-ki-architektur.md` Abschnitt 6). Das Ergebnis ist dann formal korrekt, aber unvollständig. | [O18], Grundlagendokument |
| Cloud | Strukturierte Ausgaben werden in der Ollama-Cloud nicht unterstützt (für uns irrelevant, Cloud ist aus) | [O11] |

Regeln für den Klassifikator:

1. Das Schema verwendet nur Schlüsselwörter aus der Zeile «Unterstützt». Jedes Schema wird im CI mit einem Schema-Linter gegen diese Liste geprüft (Annahme: eigener kleiner Prüfer im Spike).
2. Die Engine validiert jedes Resultat trotzdem strikt (Pydantic strict, `extra="forbid"`, Typen, Wertebereiche, Zitat- und Span-Auflösung) gemäss §03. Constrained Decoding verringert Formatfehler. Es ist keine Sicherheitsgrenze, weil nicht unterstützte Schlüsselwörter still entfallen und Grenzen zu formal gültigen, aber gekürzten Resultaten führen.
3. Wird eine Schema-Obergrenze erreicht, gilt das Resultat als unvollständig, und die Anfrage wird blockiert.

## 7. Prompt-Cache und Speicherresiduen

| Punkt | Befund | Quelle |
|---|---|---|
| Prompt-Cache im Runner | Ollama setzt `cache_prompt: true` fest im Code, sowohl im Completion- als auch im Chat-Pfad. Für den normalen Pfad gibt es keine Umgebungsvariable dagegen. | [O3] |
| Ausnahme | Nur für interne «decision requests» startet Ollama `llama-server` mit `--cache-ram 0` | [O3] |
| Plattencache | nur MLX, abschaltbar mit `OLLAMA_KV_CACHE_DISK_SIZE=0` | [O1] |

Damit ist der Punkt, den `lokale-ki-architektur.md` als UNVERIFIZIERT führt, aus dem Quellcode beantwortet: Der flüchtige Prompt-Cache ist in Ollama nicht abschaltbar. §08 verlangt «keine persistenten Prompt-/KV-Caches». Der Cache liegt nur im Arbeitsspeicher und ist deshalb ein laufzeitbedingtes Restrisiko gemäss §08. Für T18 (keine Wiederverwendung zwischen Tenants) bleibt er relevant.

## 8. Prüfliste Telemetrie, Logs, Aktualisierung, Modelldownload (§08, T19)

| Nr. | Prüfpunkt | Befund | Abschaltweg | Nachweis | Quelle |
|---|---|---|---|---|---|
| P1 | Telemetrie an den Hersteller | Laut FAQ sieht der Hersteller lokal keine Prompts. Erhoben werden Konto- und Nutzungsmetadaten nur bei Cloud-Nutzung. Im Servercode wurde keine Telemetrie-Variable gefunden (Suche nach «telemetry», «analytics»). Dass Ollama ohne Cloud keinerlei Verbindungen aufbaut: **UNVERIFIZIERT (Modellwissen)**. | `OLLAMA_NO_CLOUD=1` und ausgehender Verkehr auf Netzebene gesperrt (Default-Deny) | T19 Netz-Canary: Verbindungsversuche des Containers protokollieren | [O1] [O9] |
| P2 | Cloud-Modelle und Remote-Inferenz | Möglich über `OLLAMA_REMOTES` (Default `ollama.com`) und Cloud-Passthrough an `/v1/chat/completions` | `OLLAMA_NO_CLOUD=1`, Netzsperre, nur das freigegebene Modell im Manifest | Request mit Cloud-Modellnamen muss scheitern | [O1] [O4] |
| P3 | Prompt- und Antwort-Logs von Ollama | INFO loggt laut Code keine Inhalte. TRACE (`OLLAMA_DEBUG=2`) loggt Parser-Ein- und -Ausgaben. `OLLAMA_DEBUG_LOG_REQUESTS` schreibt Request-Bodies auf die Platte. | Beide Variablen im Entrypoint prüfen, Start verweigern, wenn gesetzt | Log-Canary über alle Stufen | [O1] [O4] [O7] |
| P4 | Logs des Unterprozesses `llama-server` | Ollama startet ihn fest mit `--log-verbosity 4`. Laut llama.cpp-README ist 4 = «trace», über dem Default 3. Seine Ausgabe geht ungefiltert auf stderr von Ollama. Ein Code-Kommentar von Ollama hält fest, dass `llama-server` auf trace seinen ganzen Prompt-Cache nach jeder Anfrage loggt. Ob dabei Textinhalte erscheinen: **UNVERIFIZIERT (Modellwissen)**. | kein Schalter in Ollama. Ersatzmassnahme: stderr des Containers nicht sammeln oder nur in ein flüchtiges, nicht exportiertes Ziel schreiben | Log-Canary mit synthetischem Markertext im Spike, Pflicht vor dem Pilot | [O3] [O8] [O19] |
| P5 | Aktualisierungsprüfung | Laut FAQ laden die Desktop-Apps für macOS und Windows Updates automatisch. Für den Linux-Server und das Container-Image ist keine Aktualisierung dokumentiert. | Container-Image per Digest pinnen, keine Desktop-App, Netzsperre | Netz-Canary (P1) | [O9] |
| P6 | Modelldownload zur Laufzeit | `/api/chat` lädt fehlende Modelle nicht nach (HTTP 404). `/api/pull`, `/api/create`, `/api/blobs/:digest`, `/api/copy`, `/api/delete` und `/api/push` sind aber über dieselbe API erreichbar. | Netzsperre (Pull scheitert). Modell-Volume nur lesbar, damit Create und Delete scheitern. Nur das Gateway darf den Port erreichen. Optional ein Reverse-Proxy, der nur `/api/chat`, `/api/ps` und `/api/version` durchlässt (Annahme). | Negativtest: Pull und Delete aus dem Gateway-Netz müssen scheitern | [O4] |
| P7 | Zugriffskontrolle der API | Im Container auf 0.0.0.0 gebunden. Eine Authentisierung lokaler Clients ist nicht dokumentiert. Die Wirkung von `OLLAMA_AUTH` ist nicht geprüft: **UNVERIFIZIERT**. | Netzwerkisolation: privates Netz, kein veröffentlichter Port | Portscan aus einem Fremdnetz | [O1] [O15] |
| P8 | HTTP-Zugriffslog | Der Server baut seinen Router mit `gin.Default()`, das die Logger-Middleware von Gin einschaltet. Zeilenformat (Status, Dauer, Client-IP, Methode, Pfad, ohne Body): **UNVERIFIZIERT (Modellwissen)** | keiner nötig, falls bestätigt; sonst wie P4 behandeln | Log-Canary | [O4] |
| P9 | Offline-Betrieb | `llama-server` läuft mit `--offline`. Modelle werden einmal aus geprüfter Quelle bezogen, Import per `Modelfile FROM` (siehe Grundlagendokument). Danach läuft Ollama ohne Internet. Ein Test mit Ollama ohne Netz ist nicht nachgemessen. | Netzsperre ab Inbetriebnahme | T15 | [O3] |

## 9. Härtungsprofil für Spike und Pilot

1. Image per Digest pinnen; Modell per Blob-Digest in einem Freigabemanifest; `OLLAMA_MODELS` als nur lesbares Volume.
2. Umgebung: `OLLAMA_NO_CLOUD=1`, `OLLAMA_NUM_PARALLEL=<gemessen>`, `OLLAMA_MAX_QUEUE=<gleich>`, `OLLAMA_KEEP_ALIVE=-1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_LOAD_TIMEOUT=2m`, `OLLAMA_KV_CACHE_DISK_SIZE=0`.
3. Der Entrypoint verweigert den Start, wenn `OLLAMA_DEBUG` ungleich 0 ist oder `OLLAMA_DEBUG_LOG_REQUESTS`, `OLLAMA_CONTEXT_LENGTH` oder `HTTP(S)_PROXY` gesetzt sind.
4. Jeder Request setzt `num_ctx`, `num_predict`, `truncate:false`, `shift:false`, `think:false`, `stream:false`, `temperature:0`, `seed` und `format` (Schema).
5. Prüfungen im Adapter: HTTP 200, `done:true`, `done_reason:"stop"`, `prompt_eval_count` passend zur vorab gezählten Zahl (Abschnitt 5.2, Punkt 2), Schema-Validierung; sonst Block.
6. Netz: kein ausgehender Verkehr, kein veröffentlichter Port, Zugriff nur aus dem Gateway-Netz. Container nicht als root, Root-Dateisystem nur lesbar, tmpfs für Temp-Verzeichnisse, Swap und Core Dumps aus (§02, §08).
7. Bereitschaft: Über `/api/ps` laufen genau das freigegebene Modell, 100 % GPU und der Soll-Kontext. Eine Aufwärmanfrage mit synthetischem Text geht vor der Freigabe des Datenverkehrs.
8. Container-Logs gelten als potenziell inhaltsführend (P4), bis der Log-Canary das Gegenteil zeigt. Keine Weiterleitung an zentrale Logsysteme.

## 10. Quellen

Alle abgerufen am 14.12.2026 (UTC). Quellcode vom Branch `main` über `raw.githubusercontent.com`.

- [O1] https://raw.githubusercontent.com/ollama/ollama/main/envconfig/config.go
- [O2] https://raw.githubusercontent.com/ollama/ollama/main/server/sched.go
- [O3] https://raw.githubusercontent.com/ollama/ollama/main/llm/llama_server.go und https://raw.githubusercontent.com/ollama/ollama/main/llm/server.go
- [O4] https://raw.githubusercontent.com/ollama/ollama/main/server/routes.go
- [O5] https://raw.githubusercontent.com/ollama/ollama/main/server/prompt.go
- [O6] https://raw.githubusercontent.com/ollama/ollama/main/api/types.go
- [O7] https://raw.githubusercontent.com/ollama/ollama/main/server/inference_request_log.go
- [O8] https://raw.githubusercontent.com/ollama/ollama/main/llm/status.go
- [O9] FAQ: https://docs.ollama.com/faq (Quelltext https://raw.githubusercontent.com/ollama/ollama/main/docs/faq.mdx)
- [O10] https://docs.ollama.com/context-length (Quelltext …/main/docs/context-length.mdx)
- [O11] https://docs.ollama.com/capabilities/structured-outputs (Quelltext …/main/docs/capabilities/structured-outputs.mdx)
- [O12] https://docs.ollama.com/api/errors (Quelltext …/main/docs/api/errors.mdx)
- [O13] https://raw.githubusercontent.com/ollama/ollama/main/docs/troubleshooting.mdx
- [O14] https://raw.githubusercontent.com/ollama/ollama/main/docs/api.md
- [O15] https://raw.githubusercontent.com/ollama/ollama/main/Dockerfile
- [O16] https://raw.githubusercontent.com/ollama/ollama/main/LICENSE
- [O17] Docker Hub, Tag-Liste: https://hub.docker.com/v2/repositories/ollama/ollama/tags?page_size=8&ordering=last_updated
- [O18] llama.cpp, «JSON Schemas → GBNF»: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/grammars/README.md
- [O19] llama.cpp, Server-README (`--log-verbosity`, `--offline`, `--cache-prompt`): https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md
- [O20] Quellcode des Tags `v0.40.22`: https://raw.githubusercontent.com/ollama/ollama/v0.40.22/server/sched.go, …/v0.40.22/llm/llama_server.go, …/v0.40.22/llm/server.go, …/v0.40.22/server/routes.go, …/v0.40.22/envconfig/config.go (Prüfschritt, abgerufen 14.12.2026)

## 11. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Die Quellcodebefunde sind im Tag `v0.40.22` nur gelesen, nicht im Betrieb getestet [O20] | (a) im Spike gegen 0.40.22 nachtesten; (b) bei jedem Versionswechsel die Codestellen erneut lesen | (a) und (b). Testfälle: Überlänge mit und ohne `truncate`/`shift`, Warteschlange, OOM |
| OP-2 | Unbegrenzte Wartestelle im Runner (Abschnitt 4, Befund 3) ist eine Lesart des Codes | Lasttest mit mehr gleichzeitigen Anfragen als `NUM_PARALLEL + MAX_QUEUE` | Lasttest im Spike, Ergebnis in ADR-003 |
| OP-3 | Inhalt der `llama-server`-Logs auf Stufe trace (P4) | (a) Log-Canary; (b) Ollama nur in der Entwicklung | (a) als Pilotvoraussetzung. Bei Fund gilt (b) und `llama-server` wird für den Pilot vorgezogen. |
| OP-4 | Nicht abschaltbarer Prompt-Cache gegenüber T18 | (a) eine Ollama-Instanz je Tenant; (b) Restrisiko nach §08 dokumentieren; (c) `llama-server` mit `--no-cache-prompt` | Pilot mit einem Tenant: (b). Ab mehreren Tenants (c). |
| OP-5 | Werte für `num_ctx` und `OLLAMA_NUM_PARALLEL` | Messreihe auf der Referenzkarte | Festlegung erst nach Spike-Messung (E12 im Grundlagendokument) |
