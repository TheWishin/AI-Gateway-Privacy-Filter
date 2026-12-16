# Faktenblatt vLLM: Durchsatz, kontinuierliche Stapelbildung, geführte Ausgabe

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag, §03 Lokaler KI-Classifier, §08 Local AI Deployment, §10 T15, T18, T19

Rolle: Infrastruktur-Rechercheur für ML-Betrieb. Grundlage und nicht wiederholt: `docs/architecture/lokale-ki-architektur.md` (Runtime-Vergleich, Abschnitt 5) und `docs/architecture/skalierbarkeit-und-kapazitaet.md` (Slot-Modell, α, Messplan LP-2). Dieses Blatt prüft die vLLM-Angaben dort nach, ergänzt sie und legt fest, ab wann vLLM in Frage kommt.

Abrufdatum aller Quellen: 15.12.2026 (Zürcher Zeit). Quellenkürzel `[V…]` siehe Abschnitt 9. Es wurden keine eigenen Messungen durchgeführt; alle Leistungsangaben stammen aus den genannten Quellen.

## 1. Kurzfassung

1. **Version und Lizenz:** vLLM 0.35.0 vom 08.12.2026, Apache-2.0 `[V1]`. Das Projekt veröffentlicht etwa alle zwei Wochen ein Minor-Release (0.28.0 am 26.08.2026 bis 0.35.0 am 08.12.2026: acht Releases) `[V1]`.
2. **Hardware:** nur Linux; NVIDIA ab Compute Capability 7.5. Die vorhandene RTX 3090 (Ampere, SM 8.6) erfüllt das. Die fertigen Pakete sind für CUDA 13.0 gebaut und brauchen deshalb einen NVIDIA-Treiber ab R580 `[V2][V3][V14]`.
3. **Durchsatz:** Kontinuierliche Stapelbildung (Continuous Batching) und PagedAttention sind Kernfunktionen. Publiziert sind Faktoren von 2 bis 4 gegenüber FasterTransformer und Orca `[V10]`. Gegenüber Hugging Face Transformers sind es bis zu 24, auf älterer Hardware und mit älteren Modellen `[V11]`. Für Qwen3 auf einer RTX 3090 gibt es keinen gefundenen Messwert.
4. **Strukturierte Ausgabe:** `json` (JSON-Schema), `regex`, `choice`, `grammar` und `structural_tag`, über die Backends xgrammar oder guidance. Der Standard `auto` kann sich laut Quelltext mit jedem Release ändern. Deshalb das Backend fest einstellen `[V4][V5]`.
5. **Telemetrie:** Nutzungsstatistik ist **per Default aktiv**. vLLM sendet sie beim Start und danach alle 10 Minuten an `https://stats.vllm.ai`. Abschalten mit `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1` oder einer Datei `do_not_track` `[V6][V7]`.
6. **Betriebsaufwand:** Für ein sehr kleines Team spürbar höher als bei `llama-server`. Gründe: eng gekoppelter PyTorch-/CUDA-/Treiber-Stapel, häufige Releases mit entfernten Optionen, zusätzliche Kernel-Downloads. **Empfehlung:** Nicht im Demo D1, nicht im Pilot. Prüfen erst, wenn der Messplan LP-2 zeigt, dass eine Karte mit `llama-server` die Ziellast nicht trägt (Abschnitt 7).

## 2. Steckbrief

| Merkmal | Befund | Quelle |
|---|---|---|
| Aktuelle Version | 0.35.0, hochgeladen 08.12.2026 | `[V1]` |
| Lizenz | Apache-2.0 (Feld `license_expression`) | `[V1]` |
| Python | `>=3.11, <3.15` | `[V1][V2]` |
| Betriebssystem | Linux; Windows nicht nativ (nur WSL oder Community-Forks) | `[V2]` |
| Paketformate | Wheels `manylinux_2_28` für x86_64 und aarch64; Wheel x86_64 rund 205 MiB, ohne PyTorch | `[V1]` |
| Gepinnte Kernabhängigkeiten 0.35.0 | `torch==2.14.0`, `xgrammar==0.2.9`, `llguidance>=1.7.0,<1.8.0`, `outlines_core==0.2.14`, `transformers>=5.16.1,<5.26.0` | `[V1]` |
| GPU NVIDIA | Compute Capability ≥ 7.5 (z. B. T4, RTX 20xx, A100, L4, H100) | `[V3]` |
| CUDA / Treiber | Release-Binaries mit CUDA 13.0; ab 0.33.0 nur noch `cu130`; CUDA 13.0 verlangt Linux-Treiber ≥ R580 | `[V3][V14]` |
| Weitere Hardware | AMD ROCm, Intel XPU, Apple Silicon (eigenes Projekt vLLM-Metal), CPU x86/ARM/IBM Z, weitere über Plugins | `[V2]` |
| Quantisierung (Auswahl) | AWQ, GPTQ, Marlin-Kernel, bitsandbytes, LLM Compressor (FP8, INT8, INT4), FP8-KV-Cache. Auf Ampere: AWQ, GPTQ, Marlin, INT8 W8A8; **FP8 W8A8 erst ab Ada (SM 8.9)** | `[V8]` |
| GGUF | nur über separates Plugin `vllm-gguf-plugin`; Doku: «highly experimental and under-optimized», möglicherweise inkompatibel mit anderen Funktionen | `[V9]` |
| Schnittstelle | OpenAI-kompatibel: `/v1/completions`, `/v1/chat/completions`, `/v1/responses`, `/v1/embeddings` u. a.; zusätzlich Anthropic-kompatibles `/v1/messages` | `[V12][V13]` |
| Container | `vllm/vllm-openai:{latest,v<version>,nightly}`, ab 0.33.0 auch unter `vllm/vllm` | `[V15]` |

## 3. Kontinuierliche Stapelbildung

### 3.1 Funktionsweise

| Verfahren | Wie der Stapel entsteht | Wirkung |
|---|---|---|
| Statische Stapel | Eine feste Gruppe von Anfragen startet gemeinsam und endet gemeinsam | Kurze Anfragen warten auf die längste; die GPU läuft leer, sobald einzelne Anfragen fertig sind |
| Kontinuierliche Stapelbildung (iterationsweise Planung, eingeführt mit Orca) | Nach jedem Vorwärtsdurchlauf verlassen fertige Anfragen den Stapel, wartende kommen hinzu | Höhere Auslastung; neue Anfragen warten nicht auf einen ganzen Stapel `[V16][V17]` |
| PagedAttention (vLLM) | KV-Cache in Blöcken statt zusammenhängend je Anfrage | laut Autoren «near-zero waste» im KV-Cache; dadurch mehr gleichzeitige Sequenzen im selben VRAM `[V10]` |
| Chunked Prefill (vLLM V1, Default) | Lange Eingaben werden in Teilstücke zerlegt und mit laufenden Decodes gemischt; Decodes haben Vorrang | Glättet die Latenz zwischen Tokens; Grenze über `max_num_batched_tokens` `[V18]` |

Wirkung auf unseren Anwendungsfall (Klassifikation mit kurzer JSON-Ausgabe, siehe lokale-ki-architektur.md Abschnitt 1, Punkt 4):

1. **Durchsatz steigt** mit der Zahl gleichzeitiger Anfragen, solange KV-Cache und Rechenleistung reichen.
2. **Die Latenz der einzelnen Anfrage steigt ebenfalls.** Jeder Schritt rechnet für alle Sequenzen im Stapel. Das ist der Faktor (1 + α · (c − 1)) aus skalierbarkeit-und-kapazitaet.md Abschnitt 7.2. Kontinuierliche Stapelbildung senkt die Wartezeit in der Warteschlange, nicht die reine Rechenzeit.
3. **Zielkonflikt:** Kleine `max_num_batched_tokens` (z. B. 2048) verbessern die Zeit zwischen Tokens. Grosse Werte verbessern die Zeit bis zum ersten Token und den Durchsatz. Die Doku empfiehlt für maximalen Durchsatz Werte über 8192 `[V18]`. Den Zielkonflikt Prefill gegen Decode beschreibt auch `[V17]`.
4. **Reicht der KV-Cache nicht, verdrängt vLLM Anfragen.** Sie werden später neu berechnet (Modus `RECOMPUTE`). Laut Doku kann das die Ende-zu-Ende-Latenz verschlechtern `[V18]`. Für eine Fail-closed-Kette mit Fristen ist das eine zusätzliche Quelle für Ausreisser.

### 3.2 Publizierte Leistungszahlen

| Aussage | Hardware / Modell | Vergleich | Quelle | Übertragbarkeit auf uns |
|---|---|---|---|---|
| bis 24× Durchsatz; 14× bis 24× bei einer Ausgabe je Anfrage | LLaMA-7B auf A10G; LLaMA-13B auf A100 40 GB; ShareGPT-Längen | HF Transformers | `[V11]` (Juni 2023) | gering: alte Version, anderes Modell, lange Chat-Ausgaben |
| bis 3.5× (2.2× bis 2.5× bei einer Ausgabe) | wie oben | HF TGI (Stand 2023) | `[V11]` | gering |
| 2× bis 4× bei gleicher Latenz | gängige LLMs laut Abstract, Details im Paper | FasterTransformer, Orca | `[V10]` | gering |
| 36.9× bei gleicher Latenz (Orca-Verfahren) | GPT-3 175B | FasterTransformer | `[V16]` | keine (andere Grössenklasse) |
| 2.6× Bedienkapazität unter Tail-Latenz-Vorgaben | Mistral-7B auf einer A100 | vLLM (damalige Version) | `[V17]` | zeigt: auch vLLM ist nicht das Optimum jeder Planung |
| Durchsatz Qwen3 4B/8B auf RTX 3090 mit 1 bis 16 parallelen Anfragen | — | — | keine gefunden | **UNVERIFIZIERT**, nur durch LP-2 zu klären |

Regel: Keine dieser Zahlen darf in eine Kapazitäts- oder Kostenrechnung des Projekts einfliessen. Verwendbar ist nur, was LP-2 auf der Referenzhardware misst.

### 3.3 Planungsparameter (Defaults laut Quelltext, Branch `main`)

| Parameter | Default | Bedeutung für uns | Quelle |
|---|---|---|---|
| `max_num_seqs` | 128 (Klassenwert) | Obergrenze gleichzeitiger Sequenzen je Rang; für uns weit über dem Bedarf, explizit setzen | `[V19]` |
| `max_num_batched_tokens` | 2048 (Klassenwert, kann je Umgebung abweichen) | Token-Budget je Schritt | `[V19]` |
| `max_num_queued_reqs` | `None` = **unbegrenzte Warteschlange** | Ohne Wert gibt es keine frühe Ablehnung; mit Wert HTTP 503 | `[V19]` |
| `max_num_queued_tokens` | `None` | Ablehnung mit HTTP 503, wenn der Prefill-Rückstand eine Grenze überschreitet | `[V19]` |
| `policy` | `fcfs` (Alternative `priority`) | keine Mandantenfairness | `[V19]` |
| `gpu_memory_utilization` | ungesetzt: 1.0 mit erweiterbarem KV-Cache (Default auf CUDA), sonst 0.92 | vLLM belegt den GPU-Speicher weitgehend selbst; teilt sich die Karte mit anderen Prozessen, muss der Wert gesetzt werden | `[V20]` |
| `enable_prefix_caching` | `True` | requestübergreifender Cache, siehe GAP-LAI-05; für T18 abschalten | `[V20][V13]` |

Hinweis zu skalierbarkeit-und-kapazitaet.md Abschnitt 5.4: Die dortige Angabe «Klassen-Default 128» bestätigt sich. `gpu_memory_utilization` hat inzwischen ein neues Default-Verhalten (oben). Lokale-ki-architektur.md nennt diesen Parameter nicht ausdrücklich.

## 4. Strukturierte Ausgabe

| Verfahren | Request-Feld | Bemerkung | Quelle |
|---|---|---|---|
| JSON-Schema | `response_format: {"type": "json_schema", …}` oder `structured_outputs.json` | für das Schema `{type, quote}` aus lokale-ki-architektur.md Abschnitt 6 | `[V4]` |
| Auswahl | `structured_outputs.choice` | Ausgabe exakt einer der Werte | `[V4]` |
| Regulärer Ausdruck | `structured_outputs.regex` | Rust-Syntax, nicht Python `re` | `[V4]` |
| Kontextfreie Grammatik | `structured_outputs.grammar` (EBNF) | | `[V4]` |
| Struktur-Tags | `structured_outputs.structural_tag` | JSON innerhalb festgelegter Tags | `[V4]` |

Backends und Einschränkungen:

1. Backend-Auswahl über `--structured-outputs-config.backend` mit den Werten `auto`, `xgrammar`, `guidance` und `outlines`. Zu `auto` steht im Quelltext: «behavior is subject to change in each release» `[V5]`. **Regel:** Backend fest einstellen und bei jedem Update neu testen.
2. xgrammar unterstützt laut Quelltext unter anderem nicht: `multipleOf` bei Zahlen; `uniqueItems`, `contains`, `minContains` und `maxContains` bei Arrays; nicht unterstützte `format`-Werte; **`pattern` oder `format` zusammen mit Längengrenzen bei Strings** `[V21]`. Unser Schema muss diese Kombinationen vermeiden, etwa `quote` mit `maxLength` und zugleich `pattern`. Sonst wechselt `auto` still das Backend.
3. Die alten Felder `guided_json`, `guided_regex` usw. wurden mit 0.12.0 entfernt. Das Backend `lm-format-enforcer` wurde mit 0.35.0 entfernt `[V4]`. Das zeigt die Änderungsrate der Schnittstelle.
4. Mit Reasoning-Modellen greift die Grammatik erst nach dem Ende des Denkblocks. Ein erneutes Öffnen des Denkblocks wird nicht unterstützt `[V4]`. Für uns gilt: Thinking abschalten, wie es lokale-ki-architektur.md Abschnitt 4.1 vorsieht.
5. `disable_any_whitespace` erzwingt kompaktes JSON und spart Ausgabetokens. Nur bei xgrammar und guidance `[V5]`.
6. Constrained Decoding garantiert gültige Syntax, nicht richtige Inhalte. Das Abschneiden durch `maxItems` oder `maxLength` bleibt wie in HYP-LAI-16 zu prüfen. Annahme: Das Verhalten entspricht dem der anderen Runtimes; im Spike zu bestätigen.
7. Reproduzierbarkeit ist laut Doku nicht garantiert. Im Online-Betrieb hilft nur «Batch Invariance» `[V22]`.

## 5. Telemetrie, Modellbezug, Offline-Betrieb (§08, T15, T19)

### 5.1 Ausgehende Verbindungen und Abschaltweg

| Kanal | Default | Abschaltung / Konfiguration | Quelle |
|---|---|---|---|
| vLLM-Nutzungsstatistik | **aktiv**; POST an `https://stats.vllm.ai` beim Start, danach alle 600 s; Fehler werden still ignoriert; Kopie lokal in `~/.config/vllm/usage_stats.json` | `VLLM_NO_USAGE_STATS=1` oder `VLLM_DO_NOT_TRACK=1` oder `DO_NOT_TRACK=1` oder Datei `$VLLM_CONFIG_ROOT/do_not_track`. **Wert muss exakt `1` sein**, `true` wirkt nicht | `[V6][V7]` |
| Inhalt der Statistik | Hardware (CPU, GPU-Typ, Speicher), Cloud-Anbieter, Modellarchitektur, Konfigurationswerte, UUID; laut Doku keine sensiblen Daten | — | `[V6]` |
| Hugging-Face-Hub (Modelldownload, Versionsprüfung) | aktiv, sobald ein Repo-Name statt eines Pfads angegeben ist | Modell als lokales Verzeichnis übergeben (`vllm serve <MODEL_DIR>`) und `HF_HUB_OFFLINE=1` setzen: dann keine HTTP-Aufrufe an den Hub | `[V23][V24]` |
| Hugging-Face-Telemetrie | durch HF-Bibliotheken möglich | `HF_HUB_DISABLE_TELEMETRY=1` | `[V24]` |
| ModelScope | aus (`VLLM_USE_MODELSCOPE=False`) | Default belassen | `[V7]` |
| FlashInfer-Kernel | fehlen sie, lädt vLLM sie beim Start herunter und kompiliert sie (vor allem ab Hopper) | `vllm download-kernels` beim Bau des Images ausführen, nach jedem Update erneut | `[V3]` |
| Request-Logging | aus (`enable_log_requests=False`); `VLLM_DEBUG_LOG_API_SERVER_RESPONSE=False` | Defaults belassen; per Konfigurationsprüfung erzwingen | `[V25][V7]` |
| Statistik-Logs | aktiv (`disable_log_stats=False`, Intervall 10 s); nur Kennzahlen | zulässig, sofern ohne Inhalte; im Spike prüfen | `[V25][V7]` |

### 5.2 Konfigurationsregeln für einen späteren vLLM-Betrieb

1. Umgebung im Container fest setzen: `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1`, `HF_HUB_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`. Zusätzlich die Datei `do_not_track` im Image anlegen. Drei unabhängige Schalter, weil ein Fehler im ersten still bliebe.
2. Ausgehender Verkehr auf Netzebene gesperrt (Default-Deny). Die Variablen sind nur die zweite Linie. Weil vLLM Sendefehler still ignoriert `[V7]`, fällt ein vergessener Schalter ohne Netz-Canary nicht auf. T19 muss deshalb DNS-Anfragen und Verbindungsversuche zu `stats.vllm.ai` und `huggingface.co` ausdrücklich als Fehler werten.
3. Modell nur als lokales Verzeichnis mit festgehaltenem Commit-Hash des Repos. Beispiel `Qwen/Qwen3-8B-AWQ` @ `4da05a8e…` `[V26]`. Kein Repo-Name in `vllm serve`.
4. Kernel und alle Abhängigkeiten zur Bauzeit laden; Image-Digest pinnen. T15 (offline) prüft einen Kaltstart ohne Netz, auch nach einem Update.
5. `--no-enable-prefix-caching` setzen (GAP-LAI-05, T18). Die Doku sagt ausdrücklich, dass vLLM innerhalb eines Prozesses keine Mandantentrennung bietet und `cache_salt` keine Isolationsgrenze ist `[V13]`.
6. `--api-key` schützt nur `/v1`, `/v2`, `/inference` und `/cohere`. Ungeschützt bleiben u. a. `/invocations`, `/classify`, `/pooling` und `/metrics` `[V13]`. vLLM darf deshalb nur im privaten Netz laufen und nur für den Gateway-Workload erreichbar sein (§08).
7. `max_num_queued_reqs` setzen. Sonst ist die Warteschlange unbegrenzt `[V19]`, und das widerspricht «bounded queue» (§08, GAP-SCL-04).

## 6. Speicherbedarf

| Posten | Wert | Quelle / Herleitung |
|---|---|---|
| Gewichte Qwen3-8B-AWQ | 6.1 GB (Summe der Safetensors-Dateien) | `[V26]` |
| Gewichte Qwen3-4B-AWQ | 2.67 GB | `[V26]` |
| Gewichte Qwen3 8B BF16 | rund 16.4 GB | lokale-ki-architektur.md Abschnitt 5 (gerechnet) |
| KV-Cache | belegt den Rest bis `gpu_memory_utilization`; ungesetzt bis 1.0 bei erweiterbarem KV-Cache | `[V20]` |
| CUDA-Graphen, Aktivierungen, Laufzeit | nicht beziffert | **UNVERIFIZIERT**, im Spike messen (Peak-VRAM nach §03) |

Folgerung: Auf 24 GB passt 8B-AWQ mit reichlich KV-Cache. Weil vLLM die Karte standardmässig fast vollständig belegt, kann kein zweiter Inferenzprozess (etwa ein Encoder-Modell der Kaskade) auf derselben GPU laufen, ohne dass `gpu_memory_utilization` oder `kv_cache_memory_bytes` gesetzt wird `[V20]`.

## 7. Betriebsaufwand und Einsatzschwelle

### 7.1 Aufwand für ein sehr kleines Team

| Thema | vLLM | Bewertung |
|---|---|---|
| Installation | Python-Umgebung oder Container; Doku empfiehlt eine **frische** Umgebung, weil die CUDA-Kernel binär an PyTorch- und CUDA-Version gebunden sind `[V3]` | mittel; Container verringert den Aufwand, Image ist gross (Wheel allein rund 205 MiB plus PyTorch) |
| GPU-Treiber | CUDA-13.0-Binaries verlangen Treiber ≥ R580 `[V3][V14]`; ein Update von vLLM kann ein Treiber-Update auf dem Host erzwingen | hoch für On-Prem beim Kunden: Der Host-Treiber liegt ausserhalb des Containers |
| Aktualisierung | Minor-Release etwa alle zwei Wochen `[V1]`; Optionen werden entfernt (`guided_*` in 0.12.0, `lm-format-enforcer` in 0.35.0) `[V4]`; Kernel nach jedem Update neu laden `[V3]` | hoch; jedes Update braucht einen Regressionslauf der Schema- und Offline-Tests |
| Konfiguration | viele sicherheitsrelevante Defaults, die gesetzt werden müssen (Abschnitt 5.2: Statistik, Prefix-Cache, Warteschlange, ungeschützte Endpunkte) | mittel; per Konfigurationsprüfung in CI abzusichern |
| Modellformat | AWQ/GPTQ statt GGUF; GGUF nur experimentell `[V9]` | getrennte Artefakte gegenüber `llama-server`/Ollama; doppelte Pinning- und Lizenzprüfung |
| Fehlersuche | grosser Stapel (PyTorch, Triton/FlashInfer, NCCL) | Einschätzung: deutlich aufwendiger als ein einzelnes Binary (**UNVERIFIZIERT (Modellwissen)**) |

### 7.2 Wann vLLM sinnvoll wird

Eigene Lastzahlen existieren nicht. Die Schwelle wird deshalb über Messgrössen aus skalierbarkeit-und-kapazitaet.md (α, η, LP-2) definiert, nicht über eine erfundene Anfragerate.

| Nr. | Bedingung (alle aus LP-2/LP-3 auf Referenzhardware) | Konsequenz |
|---|---|---|
| E1 | `llama-server` mit Slots erfüllt p95 ≤ 5 s bei 10 parallelen 2-KiB-Anfragen (α ≤ 0.14) und die prognostizierte Spitzenlast | **kein vLLM**; Aufwand ohne Nutzen |
| E2 | `llama-server` verfehlt das Ziel, eine zweite Karte oder Instanz löst es | zweite Instanz bevorzugen (gleiches Betriebsmodell) |
| E3 | `llama-server` verfehlt das Ziel bei hoher Slotzahl; vLLM erreicht im A/B-Lauf mit gleichem Modell (AWQ gegen GGUF, gleiche Qualität im Goldset) ein klar kleineres α oder mehr Durchsatz bei gleicher p95 | vLLM als Kandidat per ADR, mit den Regeln aus Abschnitt 5.2 |
| E4 | Gemanagte Variante A (§08) mit vielen Mandanten und dauerhaft hoher Parallelität auf grossen GPUs | vLLM wahrscheinlich im Vorteil (Einschätzung auf Basis von `[V10][V18]`, für unser Profil **UNVERIFIZIERT**) |
| E5 | On-Prem-Variante B beim Kunden mit kleiner Last | **kein vLLM**; Treiberabhängigkeit und Updaterate überwiegen |

Begründung: Unser Profil sind kurze Eingaben (2 KiB) mit kurzer strukturierter Ausgabe und geringer bis mittlerer Parallelität. Genau dort sind die publizierten Vorteile (lange Chat-Ausgaben, viele parallele Sequenzen, grosse GPUs) am wenigsten belegt. `llama-server` bietet ebenfalls kontinuierliche Stapelbildung (skalierbarkeit-und-kapazitaet.md, ST-1). Der Unterschied ist damit ein Effizienzfaktor, kein Wechsel des Verfahrens. Diesen Faktor muss der Messplan beziffern.

## 8. Abgleich mit bestehenden Dokumenten

| Angabe in lokale-ki-architektur.md Abschnitt 5 | Prüfergebnis |
|---|---|
| vLLM 0.35.0, Apache-2.0 | bestätigt `[V1]` |
| Strukturierte Ausgabe json, regex, choice, grammar; xgrammar/guidance | bestätigt, ergänzt um `structural_tag` und das Backend `outlines` im Konfigurationstyp `[V4][V5]` |
| Opt-out `VLLM_NO_USAGE_STATS=1` oder `DO_NOT_TRACK=1` | bestätigt, ergänzt um `VLLM_DO_NOT_TRACK`, die Datei `do_not_track` und das Sendeintervall `[V6][V7]` |
| Offline mit lokalem Pfad «UNVERIFIZIERT: exakte Variablen» | jetzt belegt: lokales Verzeichnis plus `HF_HUB_OFFLINE=1` `[V23][V24]`; zusätzlich Kernel-Download beachten `[V3]` |
| API «OpenAI-kompatibel» | ergänzen: auch Anthropic-kompatibles `/v1/messages` `[V13]` |
| GGUF «highly experimental» über Plugin | bestätigt `[V9]` |

## 9. Quellen (abgerufen am 15.12.2026)

- `[V1]` PyPI-Metadaten vLLM: https://pypi.org/pypi/vllm/json
- `[V2]` Installation, Hardware und Anforderungen: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/getting_started/installation/README.md und …/docs/getting_started/installation/gpu.md
- `[V3]` CUDA-Installation: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/getting_started/installation/gpu.cuda.inc.md
- `[V4]` Structured Outputs: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/features/structured_outputs.md
- `[V5]` Konfiguration Structured Outputs: https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/config/structured_outputs.py
- `[V6]` Usage Stats Collection: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/usage/usage_stats.md
- `[V7]` Quelltext: https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/usage/usage_lib.py und …/vllm/envs.py
- `[V8]` Quantisierung und Hardwaretabelle: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/features/quantization/README.md
- `[V9]` GGUF: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/features/quantization/gguf.md
- `[V10]` Kwon et al., «Efficient Memory Management for Large Language Model Serving with PagedAttention» (Abstract): https://arxiv.org/abs/2309.06180
- `[V11]` vLLM-Ankündigung vom 20.06.2023: https://raw.githubusercontent.com/vllm-project/vllm-project.github.io/main/_posts/2023-06-20-vllm.md
- `[V12]` OpenAI-kompatibler Server: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/serving/online_serving/openai_compatible_server.md
- `[V13]` Security (API-Key-Abdeckung, Mandanten, Prefix-Cache): https://raw.githubusercontent.com/vllm-project/vllm/main/docs/usage/security.md
- `[V14]` NVIDIA CUDA Toolkit Release Notes (Treiber R580 für CUDA 13.0): https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/index.html
- `[V15]` Docker-Deployment: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/deployment/docker.md
- `[V16]` Yu et al., «Orca: A Distributed Serving System for Transformer-Based Generative Models», OSDI 2022: https://www.usenix.org/conference/osdi22/presentation/yu
- `[V17]` Agrawal et al., «Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve»: https://arxiv.org/abs/2403.02310
- `[V18]` Optimization and Tuning (Preemption, Chunked Prefill): https://raw.githubusercontent.com/vllm-project/vllm/main/docs/configuration/optimization.md
- `[V19]` Scheduler-Konfiguration: https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/config/scheduler.py
- `[V20]` Cache-Konfiguration: https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/config/cache.py
- `[V21]` xgrammar-Backend, Prüfung nicht unterstützter Schema-Merkmale: https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/v1/structured_output/backend_xgrammar.py
- `[V22]` Reproducibility: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/usage/reproducibility.md
- `[V23]` Supported Models (lokales Verzeichnis): https://raw.githubusercontent.com/vllm-project/vllm/main/docs/models/supported_models.md
- `[V24]` Hugging Face Hub, Umgebungsvariablen: https://raw.githubusercontent.com/huggingface/huggingface_hub/main/docs/source/en/package_reference/environment_variables.md
- `[V25]` Engine-Argumente: https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/engine/arg_utils.py
- `[V26]` Hugging-Face-API, Modellmetadaten: https://huggingface.co/api/models/Qwen/Qwen3-8B-AWQ?blobs=true und https://huggingface.co/api/models/Qwen/Qwen3-4B-AWQ?blobs=true

Einschränkung: Dokumentation und Quelltext wurden vom Branch `main` gelesen, nicht vom Tag `v0.35.0`. Abweichungen zwischen `main` und dem Release sind möglich. Vor einem ADR sind die Angaben gegen den Tag zu prüfen.

## 10. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-VLLM-1 | Kein Messwert für Qwen3 4B/8B (AWQ) unter vLLM auf RTX 3090 | A/B-Lauf gegen `llama-server` in LP-2 / nicht messen | erst messen, wenn E1 verfehlt wird |
| OP-VLLM-2 | Angaben vom Branch `main` statt vom Release-Tag | gegen Tag `v0.35.0` (oder dann aktuelles Release) nachprüfen | vor einem ADR |
| OP-VLLM-3 | Verhalten von Grammatikgrenzen (`maxItems`, `maxLength`) bei vLLM | in HYP-LAI-16 mit aufnehmen | aufnehmen, falls vLLM Kandidat wird |
| OP-VLLM-4 | Treiber ≥ R580 auf Kunden-Hosts (On-Prem) | Treibervoraussetzung im Betriebshandbuch / ältere vLLM-Version pinnen | für On-Prem kein vLLM (E5) |
| OP-VLLM-5 | Inhalt der Statistik-Logs (`disable_log_stats=False`) ohne Prompt-Inhalte | per Log-Canary in T19 prüfen | mitprüfen |

Entscheidung für den Auftraggeber: keine im Demo D1. vLLM bleibt ein Ausbau-Kandidat ohne Termin.

## 11. Auswirkungen auf das Backlog

1. Messplan LP-2 um einen optionalen A/B-Lauf «`llama-server` gegen vLLM» ergänzen. Auslöser ist Bedingung E3.
2. Für einen allfälligen späteren vLLM-Betrieb eine Konfigurationsprüfung in CI vorsehen: Umgebungsvariablen nach 5.2 Regel 1, Prefix-Cache aus, `max_num_queued_reqs` gesetzt.
3. T19-Canary um die Ziele `stats.vllm.ai` und `huggingface.co` erweitern, sobald vLLM eingesetzt wird.
