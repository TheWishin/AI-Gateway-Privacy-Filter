# Local-AI-Spike — Setup der Messumgebung (Inferenzdienst, Modelle, NER-Alternative)

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Platform/ML Engineer · Bezug: Master-Spezifikation v0.2

> **Wichtig:** Diese Messumgebung ist ein **CPU-only Cloud-Container (4 vCPU, 15.7 GiB RAM, keine GPU)** und **NICHT die Ziel-Hardware (RTX 3090, 24 GB VRAM)**. Alle Latenz-, Durchsatz- und Speicherwerte in diesem Dokument gelten nur für diese Umgebung. Sie taugen für relative Vergleiche zwischen Modellen und für Funktions-/Verhaltensprüfungen, nicht als Aussage über die Zielplattform (Master v0.2 §03 «Modellvergleich vor Pilot», §08 «Initiale technische Ziele»).

Alles hier ist Wegwerf-/Validierungsaufbau (Charter §2). Ausschliesslich synthetische Daten. Alle Messungen: 14.12.2026 23:45 bis 15.12.2026 00:10 MEZ; Abrufdatum aller Quellen: 14.12.2026.

## 1. Kurzfazit

- Ollama **0.40.22** läuft ohne systemd unter `/opt/ollama`, gebunden an `127.0.0.1:11434`. Vier Modelle sind geladen: `qwen3:1.7b`, `qwen3:4b`, `qwen3:8b` und zusätzlich `qwen3:4b-instruct` (Begründung in §5).
- Strukturierte Ausgabe (`format` = JSON-Schema) funktionierte im Rauchtest bei allen vier Modellen schemakonform.
- **Befund 1 (Modellwahl):** Der Tag `qwen3:4b` zeigt heute auf *Qwen3 4B Thinking 2507*. Bei diesem Modell lässt sich das Thinking **nicht** abschalten; `think:false` wirkt nur in Kombination mit `format` (Grammatik erzwingt sofortiges JSON). Details §5.
- **Befund 2 (Trunkierung):** Ohne `"truncate": false` kürzt Ollama überlange Prompts je nach Modell **stillschweigend** (HTTP 200). Details §6.4.
- **Befund 3 (Egress):** In der Standardkonfiguration verbindet sich der Dienst beim Start mit `ollama.com:443` und plant eine Wiederholung alle rund 4 Stunden. Mit `OLLAMA_NO_CLOUD=1` wurde beim Start keine Verbindung beobachtet. Details §6.3.
- **Befund 4 (Cache):** Der Runner hält KV-Zustände früherer Requests in einem In-Memory-Prompt-Cache (Limit 8192 MiB). Details §6.5.
- **Befund 5 (Logs):** In keinem getesteten Log-Level stand Prompt-Inhalt im Server-Log. `OLLAMA_DEBUG_LOG_REQUESTS=1` schreibt dagegen vollständige Request-Bodies auf die Platte. Details §6.1.
- GLiNER-Alternative (`urchade/gliner_multi_pii-v1`, Apache-2.0) ist im venv `/opt/spike-venv` lauffähig, auch offline. Details §7.

## 2. Messumgebung

| Merkmal | Wert (gemessen) |
|---|---|
| Typ | Cloud-Container (`systemd-detect-virt`: docker), Ubuntu 24.04.5 LTS, Kernel 6.18.44 |
| CPU | 4 vCPU, «Intel(R) Xeon(R) Processor @ 2.10GHz», 1 Thread/Core; AVX2, AVX-512 (inkl. VNNI), AMX vorhanden |
| RAM | 15.7 GiB total, kein Swap |
| GPU | keine (`nvidia-smi` nicht vorhanden, kein `/dev/nvidia*`); Ollama meldet `library=cpu`, `total_vram="0 B"` |
| Disk | 252 GB Volume, rund 42 GB frei nach Setup |
| Python | 3.13.18 |
| Netz | Ausgehender HTTPS-Verkehr nur über einen lokalen Proxy (`HTTPS_PROXY=http://127.0.0.1:<port>`); Ziel-Hosts wurden über die `CONNECT`-Zeilen per `strace` beobachtet |
| CPU-Backend des Runners | `libggml-cpu-sapphirerapids.so` (laut Server-Log), 4 Threads |

Werkzeuge: `ss` ist im Container nicht installiert. Socket-Beobachtungen erfolgten mit `lsof -nP -i -a -p <pid>` und `strace -f -e trace=connect,write`.

## 3. Installation Ollama (ohne systemd, ohne Installationsskript)

Das Installationsskript `https://ollama.com/install.sh` wurde nur gelesen, nicht ausgeführt. Es prüft zuerst `ollama-linux-amd64.tar.zst` und fällt sonst auf `.tgz` zurück. Stand 14.12.2026: `.tar.zst` liefert HTTP 200 (1 681 162 041 Bytes), `.tgz` liefert HTTP 404 — es wird also nur noch **Zstandard** angeboten.

Im Container fehlt das CLI `zstd`. Statt ein Systempaket zu installieren, wurde das Python-Paket `zstandard` im Spike-venv verwendet.

```bash
# 1) venv (wird auch für Schritt 7 gebraucht)
python3 -m venv /opt/spike-venv
/opt/spike-venv/bin/python -m pip install --upgrade pip
/opt/spike-venv/bin/pip install httpx pytest zstandard

# 2) Archiv laden (Weiterleitung: ollama.com -> github.com -> release-assets.githubusercontent.com)
mkdir -p /tmp/ollama-dl && cd /tmp/ollama-dl
curl -fSL --retry 3 -o ollama-linux-amd64.tar.zst https://ollama.com/download/ollama-linux-amd64.tar.zst

# 3) Prüfsumme gegen die Release-Datei sha256sum.txt vergleichen
curl -sSL https://github.com/ollama/ollama/releases/download/v0.40.22/sha256sum.txt | grep 'ollama-linux-amd64.tar.zst'
sha256sum ollama-linux-amd64.tar.zst
# erwartet und gemessen: 6145ff43ff5238ad5ff4ddec271f45ab87e6f068dd6be8c288b95417e78c4bc2

# 4) Entpacken nach /opt/ollama (Stream-Dekompression mit zstandard)
cat > /tmp/unzst.py <<'EOF'
import sys
import zstandard
with open(sys.argv[1], "rb") as src:
    zstandard.ZstdDecompressor().copy_stream(src, sys.stdout.buffer)
EOF
mkdir -p /opt/ollama
/opt/spike-venv/bin/python -I /tmp/unzst.py /tmp/ollama-dl/ollama-linux-amd64.tar.zst \
  | tar -xf - --no-same-owner -C /opt/ollama
/opt/ollama/bin/ollama --version
```

Hinweis: Im Spike lagen Archiv und Hilfsskript in einem sitzungseigenen temporären Verzeichnis; die Pfade unter `/tmp` stehen stellvertretend. Alle übrigen Pfade sind die tatsächlich verwendeten.

Ergebnis:

| Punkt | Wert |
|---|---|
| Version | `0.40.22` (Client und `/api/version`) |
| Downloaddauer | 49 s für 1.6 GB (rund 32 MB/s) |
| Archiv-SHA-256 | `6145ff43…8c4bc2` (stimmt mit `sha256sum.txt` des Releases überein) |
| `bin/ollama` SHA-256 | `7928c23f29a3e121de99d6d7eec1d1aad675284471cb2fa77e467fd89c593228` |
| Entpackte Grösse | 2.6 GB; der Grossteil sind CUDA-Bibliotheken (`lib/ollama/cuda_v12`, `cuda_v13`), dazu `vulkan` — in dieser CPU-Umgebung ungenutzt |
| Runner | Ollama startet pro geladenem Modell einen Unterprozess `lib/ollama/llama-server` (llama.cpp, Build `aa16847d7` laut Log) |
| Lizenz Ollama | MIT (Quelle: `https://raw.githubusercontent.com/ollama/ollama/v0.40.22/LICENSE`); mitgelieferte Drittlizenzen liegen unter `/opt/ollama/lib/ollama/*_LICENSE` (llama.cpp, Go, MLX, xgrammar u. a.) |

Der llama.cpp-Fallback (Schritt 1 des Auftrags) wurde nicht benötigt und nicht geprüft.

## 4. Serverstart

```bash
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_KEEP_ALIVE=30m \
  setsid nohup /opt/ollama/bin/ollama serve > /var/log/ollama-spike.log 2>&1 &
curl -sS http://127.0.0.1:11434/api/version      # {"version":"0.40.22"}
```

- Der Dienst läuft (gestartet 14.12.2026 23:47:47 MEZ, PID zum Messzeitpunkt 5853) und bleibt für die nachfolgenden Spike-Schritte bestehen. Er wurde **exakt mit dem obigen Befehl** gestartet, also **ohne** `OLLAMA_NO_CLOUD=1` (siehe §6.3).
- Lauschende Sockets (`lsof`): `127.0.0.1:11434` (Ollama) und pro geladenem Modell ein zufälliger Port auf `127.0.0.1` (Runner `llama-server`, siehe §6.6).
- Beim ersten Start erzeugt Ollama ein Schlüsselpaar `~/.ollama/id_ed25519(.pub)` und schreibt den öffentlichen Schlüssel ins Log.
- Stoppen: `kill <PID von "ollama serve">` (nur den selbst gestarteten Prozess).

## 5. Modelle

Bezug: `ollama pull <tag>` gegen den laufenden Dienst. Downloadzeiten: `qwen3:1.7b` 10 s, `qwen3:4b` 10 s, `qwen3:8b` 15 s, `qwen3:4b-instruct` 15 s. Weil der Download zügig lief, wurde `qwen3:8b` mitgeladen. Modellverzeichnis `~/.ollama/models`: 11 GB.

| Tag | Name laut GGUF-Metadaten | Digest (Manifest, `ollama list`/`/api/tags`) | SHA-256 der GGUF-Datei (Layer `image.model`) | Grösse | Quant. | Kontextlänge (Modell) | Lizenz |
|---|---|---|---|---|---|---|---|
| `qwen3:1.7b` | Qwen3 1.7B | `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7` | `3d0b790534fe4b79525fc3692950408dca41171676ed7e21db57af5c65ef6ab6` | 1.4 GB (1 359 293 444 B) | Q4_K_M | 40 960 | Apache-2.0 |
| `qwen3:4b` | Qwen3 4B **Thinking** 2507 | `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` | `3e4cb14174460404e7a233e531675303b2fbf7749c02f91864fe311ab6344e4f` | 2.5 GB (2 497 293 931 B) | Q4_K_M | 262 144 | Apache-2.0 |
| `qwen3:4b-instruct` | Qwen3 4B **Instruct** 2507 | `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0` | `85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9` | 2.5 GB (2 497 293 803 B) | Q4_K_M | 262 144 | Apache-2.0 |
| `qwen3:8b` | Qwen3 8B | `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` | `a3de86cd1c132c822487ededd47a324c50491393e6565cd14bafa40d0b8e686f` | 5.2 GB (5 225 388 164 B) | Q4_K_M | 40 960 | Apache-2.0 |

Angaben zur Lizenz: `ollama show <tag>` zeigt bei allen vier Modellen «Apache License, Version 2.0, January 2004». Alle vier Manifeste referenzieren denselben Lizenz-Layer `sha256:d18a5cc71b84bc4af394a31116bd3932b42241de70c77d2b76d69a314ec8aa12` (Apache-2.0-Text, «Copyright 2024 Alibaba Cloud»). Die GGUF-Metadaten der beiden 2507-Varianten verweisen zusätzlich auf `https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507/blob/main/LICENSE` bzw. `…/Qwen3-4B-Instruct-2507/blob/main/LICENSE`. Die Model Cards auf Hugging Face wurden in diesem Schritt **nicht** separat gelesen.

Weitere Angaben aus `ollama show`:

| Tag | Parameter | Capabilities | Thinking-Stufen laut `ollama show` | Template-Quelle | Standard-Sampling |
|---|---|---|---|---|---|
| `qwen3:1.7b` | 2.0B | completion, tools, thinking | false, true (Default true) | go_template | temperature 0.6, top_k 20, top_p 0.95 |
| `qwen3:4b` | 4.0B | completion, tools, thinking | **nur true** (Default true) | go_template | temperature 0.6, top_k 20, top_p 0.95 |
| `qwen3:4b-instruct` | 4.0B | tools, thinking, completion | keine Angabe | gguf_chat_template | temperature 0.7, top_k 20, top_p 0.8 |
| `qwen3:8b` | 8.2B | completion, tools, thinking | false, true (Default true) | go_template | temperature 0.6, top_k 20, top_p 0.95 |

### Befund: `qwen3:4b` ist eine reine Thinking-Variante

Das Template von `qwen3:4b` hängt an jeden Prompt fest `<think>` an; es enthält keinen `/no_think`-Zweig (anders als das Template von `qwen3:1.7b` und `qwen3:8b`). Gemessen mit einem kurzen synthetischen Prompt:

| Request an `qwen3:4b` | Ergebnis |
|---|---|
| `think:false`, **ohne** `format` | 300 Tokens Denktext («Okay, let's see. The user wants me to …») landen im Feld `content`; `thinking` ist leer; Abbruch mit `done_reason: "length"` |
| `think:false`, **mit** `format` (Schema) | gültiges JSON, kein Denktext — die Grammatik erzwingt die sofortige JSON-Ausgabe, obwohl der Prompt mit `<think>` endet |
| `think` weggelassen, mit `format` | 300 Tokens im Feld `thinking`, `content` leer, `done_reason: "length"` (bei `num_predict` 300) |
| `think:true`, mit `format` | 572 Tokens, 68.6 s; `thinking` 2364 Zeichen, danach gültiges JSON |

Folgerung: `think:false` schaltet bei `qwen3:4b` das Thinking nicht ab. Die Kombination mit `format` liefert zwar JSON, das Modell arbeitet dabei aber ausserhalb seines vorgesehenen Ablaufs; ob die Erkennungsqualität darunter leidet, ist **nicht gemessen** und Aufgabe des Benchmarks. Deshalb wurde zusätzlich `qwen3:4b-instruct` (Nicht-Thinking-Variante gleicher Grösse) geladen. Dort liefert derselbe Prompt mit `think:false` wie auch ohne `think` direkt JSON (8 Tokens, kein Denktext).

Der Tag `qwen3:4b` ist ein beweglicher Zeiger. Für reproduzierbare Messungen sind die Digests aus der Tabelle massgebend, nicht die Tag-Namen (Master v0.2 §03 «Digest … pinnen»).

## 6. Rauchtest und Betriebseigenschaften

### 6.0 Rauchtest gegen `/api/chat`

Skript: `spikes/local-ai/setup/smoke_ollama.py`. Request: `stream:false`, `think:false`, `format` = kleines JSON-Schema (`schema_version`, `status`, `entities[{type,value}]`), `options {temperature:0, seed:42, num_ctx:4096, num_predict:512}`, System-Prompt plus ein synthetischer deutscher Satz mit einem Namen und einer `@example.test`-Adresse.

```bash
cd /home/user/ai-gateway-privacy-filter/spikes/local-ai/setup
/opt/spike-venv/bin/python smoke_ollama.py qwen3:1.7b qwen3:4b qwen3:4b-instruct qwen3:8b
```

Erster Aufruf je Modell (inkl. Laden), Werte aus den Antwortfeldern von Ollama:

| Modell | load_duration | prompt_eval_count / -duration | eval_count / -duration | Tokens/s (Ausgabe) | total | `thinking` leer, kein `<think>` | Schema erfüllt | Werte wörtlich im Text |
|---|---|---|---|---|---|---|---|---|
| `qwen3:1.7b` | 2.30 s | 83 / 0.58 s | 69 / 3.86 s | 17.9 | 6.74 s | ja | ja | ja |
| `qwen3:4b` | 2.87 s | 77 / 1.23 s | 64 / 7.28 s | 8.8 | 11.39 s | ja (siehe §5) | ja | ja |
| `qwen3:4b-instruct` | 2.94 s | 75 / 1.04 s | 65 / 8.30 s | 7.8 | 12.29 s | ja | ja | ja |
| `qwen3:8b` | 6.45 s | 83 / 3.08 s | 70 / 17.72 s | 4.0 | 27.26 s | ja | ja | ja |

Zweiter, identischer Aufruf (Modell bereits geladen): total 7.16 s (`qwen3:4b`), 8.15 s (`qwen3:4b-instruct`), 14.03 s (`qwen3:8b`); Ausgabe 9.1 / 8.1 / 5.1 Tokens/s. Beim zweiten Aufruf wurde der Prompt nicht neu ausgewertet (Prompt-Cache, §6.5), die Zeiten sind deshalb nicht mit einem neuen Text vergleichbar.

Einordnung: Das sind Einzelmessungen (n = 1 bis 2) mit einem einzigen Satz auf CPU. Sie belegen Funktion und Grössenordnung, keine Erkennungsqualität. Rund 65 Ausgabetokens für zwei Entitäten kosten auf dieser CPU 4 bis 18 s. Das Schema wurde im Skript von Hand geprüft (kein `jsonschema`-Paket). Bei `qwen3:4b-instruct` ist die Schlüsselreihenfolge im JSON anders (alphabetisch), inhaltlich identisch.

### 6.1 Logging: Was steht im Server-Log?

Beobachtet in `/var/log/ollama-spike.log` (Log-Level INFO, Standard):

- Pro HTTP-Request eine GIN-Zeile: Zeit, Status, Dauer, Client-IP, Methode, Pfad. Kein Body.
- Beim Start die vollständige Server-Konfiguration inkl. Proxy-Variablen der Umgebung.
- Pro Modell-Ladevorgang rund 240 Zeilen llama.cpp-Ausgabe (GGUF-Metadaten, Speicherplanung, Kommandozeile des Runners).
- Pro Request Slot-Zeilen des Runners: Sampler-Parameter, Tokenzahlen, Zeiten, Cache-Zustand.
- **Kein Prompt- oder Antworttext:** `grep` nach den synthetischen Namen, nach `example.test` und nach dem System-Prompt ergab nach allen Requests 0 Treffer.

Canary-Test mit einer zweiten, temporären Instanz auf `127.0.0.1:11435` (eigenes `HOME`, danach beendet):

| Einstellung | Canary im Server-Log | Canary in Dateien |
|---|---|---|
| Standard (INFO) | 0 Treffer | 0 |
| `OLLAMA_DEBUG=1` | 0 Treffer (protokolliert wird nur `prompt_len`) | 0 |
| `OLLAMA_DEBUG=2` (TRACE) | 0 Treffer | 0 |
| `OLLAMA_DEBUG_LOG_REQUESTS=1` | 0 Treffer im Log | **Ja:** Verzeichnis `/tmp/ollama-request-logs-<zufall>/` mit `…_api_chat_body.json` (kompletter Request inkl. Prompt) und `…_api_chat_request.sh` (curl-Replay). Die Dateien blieben nach dem Beenden des Dienstes liegen. |

Ollama meldet dies beim Start selbst: «request debug logging enabled; inference request logs will be stored in … and include request bodies and replay curl commands». Das Testverzeichnis wurde wieder gelöscht.

Weitere Beobachtungen:

- `OLLAMA_DEBUG=1` schreibt zusätzlich Umgebungsdetails des Unterprozesses ins Log (z. B. `PATH`).
- Das Log wächst schnell: rund 200 KB nach 23 Chat-Requests und 9 Ladevorgängen. Es gibt keine Rotation.
- `/api/chat`-Antworten enthalten bei `think:true` den Denktext im Feld `thinking` — ein zusätzlicher Rohtext-Träger, den der Adapter nicht loggen darf.

Grenze der Aussage: Geprüft wurden erfolgreiche Requests und HTTP-400-Fälle. Was bei Abstürzen, OOM oder Panics im Log landet, wurde **nicht** getestet.

### 6.2 Umgebungsvariablen (Logging, Parallelität, Keep-Alive)

Quelle: `ollama serve --help` und die Zeile `msg="server config"` im Server-Log von 0.40.22.

| Variable | Wirkung | Wert im Spike | Quelle |
|---|---|---|---|
| `OLLAMA_HOST` | Bind-Adresse | `127.0.0.1:11434` | `--help` |
| `OLLAMA_NUM_PARALLEL` | max. parallele Requests pro Modell (Runner `-np`) | 1 | `--help` |
| `OLLAMA_MAX_LOADED_MODELS` | max. gleichzeitig geladene Modelle | 1 | `--help` |
| `OLLAMA_MAX_QUEUE` | max. wartende Requests | 512 (Default) | `--help` |
| `OLLAMA_KEEP_ALIVE` | Verweildauer des Modells im Speicher | 30m (Default 5m) | `--help` |
| `OLLAMA_LOAD_TIMEOUT` | Abbruch bei hängendem Laden | 5m (Default) | `--help` |
| `OLLAMA_CONTEXT_LENGTH` | Default-Kontextlänge, wenn der Request keine setzt | 0 = automatisch; hier 4096 («vram-based default context») | `--help` |
| `OLLAMA_DEBUG` | Log-Level (INFO; 1 = DEBUG; 2 = TRACE) | INFO | `--help`, gemessen |
| `OLLAMA_DEBUG_LOG_REQUESTS` | schreibt Request-Bodies auf die Platte | false | nur in `server config`, gemessen |
| `OLLAMA_NO_CLOUD` | schaltet Cloud-Funktionen ab | false (Default) | `--help`, gemessen |
| `OLLAMA_REMOTES` | erlaubte Remote-Hosts | `[ollama.com]` (Default) | nur in `server config` |
| `OLLAMA_NOPRUNE` | kein automatisches Aufräumen von Blobs «und KV-Cache» | false | `--help` |
| `OLLAMA_KV_CACHE_DIR`, `_DISK_SIZE`, `_DISK_TTL`, `_POLICY` | deuten auf einen optionalen **KV-Cache auf Disk** hin | leer (Default) | nur in `server config`; Wirkung **nicht getestet** |
| `OLLAMA_KV_CACHE_TYPE` | Quantisierung des KV-Cache (Default f16) | leer | `--help` |
| `OLLAMA_NOHISTORY` | CLI-Verlauf abschalten (betrifft `ollama run`) | false | nur in `server config`; UNVERIFIZIERT (Modellwissen) zur genauen Wirkung |
| `OLLAMA_ORIGINS` | erlaubte CORS-Origins | Default: localhost-Varianten sowie `app://*`, `file://*`, `vscode-webview://*` u. a. | `--help`, `server config` |
| `OLLAMA_MODELS` | Modellverzeichnis | `/root/.ollama/models` | `--help` |
| `HTTPS_PROXY`, `NO_PROXY` | werden vom Dienst übernommen und geloggt | aus der Containerumgebung | `server config` |

Weitere Beobachtung: Ein Wechsel von `num_ctx` zwischen zwei Requests an dasselbe Modell führt zum **Neustart des Runners** (Modell wird neu geladen). Der Adapter sollte deshalb mit festem `num_ctx` arbeiten.

### 6.3 Ausgehende Verbindungen

Methode: `strace -f -e trace=connect,write` auf Dienst und Runner; ausgehender Verkehr ist hier nur über den lokalen Proxy möglich, das Ziel steht in der `CONNECT`-Zeile. Gegenprobe: Dieselbe Methode zeigt bei einem Request die Loopback-Verbindungen Dienst → Runner (29 `connect()`-Aufrufe bei 5 Requests), sie erfasst Verbindungen also tatsächlich.

| Situation | Beobachtung |
|---|---|
| Start, Standardkonfiguration (zweite Instanz, 25 s beobachtet) | **2 Verbindungen zu `ollama.com:443`.** Laut DEBUG-Log: `GET https://ollama.com/api/experimental/model-recommendations`. Ergebnis wird in `~/.ollama/cache/model-recommendations.json` abgelegt (Liste von Cloud-Modellen). Log: «model recommendations cache sleep scheduled wait=4h3m…», `refresh_interval=4h0m0s`. |
| Start mit `OLLAMA_NO_CLOUD=1` (25 s beobachtet) | **keine** ausgehende Verbindung; Log: «skipping model recommendations refresh because cloud is disabled». Es wird trotzdem ein Timer geplant; ob nach rund 4 Stunden eine Verbindung folgt, wurde **nicht** beobachtet. |
| Start mit unerreichbarem Proxy (Simulation «kein Internet») | Abruf scheitert mit WARN, Wiederholung nach rund 5 Minuten geplant (`consecutive_failures=1`); lokale Inferenz funktionierte normal. |
| Leerlauf des Spike-Dienstes mit geladenem Modell, 5 Minuten (23:57:29–00:02:29 MEZ) | **0** `connect()`-Aufrufe von Dienst und Runner. |
| Inferenz-Requests | nur Loopback Dienst → Runner. |
| `ollama pull` | `registry.ollama.ai:443` (Manifest, 2 Verbindungen) und `dd20bb891979d25aebc8bec07b2b3bbc.r2.cloudflarestorage.com:443` (Blobs, 18 Verbindungen beim Pull von `qwen3:1.7b`). |

Der Runner wird von Ollama mit `--offline` gestartet. Der laufende Spike-Dienst wurde ohne `OLLAMA_NO_CLOUD=1` gestartet; er hat sich beim Start also einmal mit `ollama.com` verbunden und wird es voraussichtlich rund alle 4 Stunden erneut versuchen. Übertragen wurde dabei, soweit im `strace` sichtbar, nur der TLS-Tunnel zu `ollama.com`; der Inhalt des Requests ist verschlüsselt und wurde nicht untersucht.

Grenze der Aussage: 25 Sekunden bzw. 5 Minuten Beobachtung sind kein Nachweis für «kein Egress». Der verbindliche Nachweis (T15, T19) braucht eine Netzwerksperre auf Container-/Host-Ebene und eine längere Beobachtung.

### 6.4 Überlänge und Trunkierung

Test: `num_ctx` 512, Prompt mit rund 1170 Tokens (synthetischer Fülltext, Name am Ende).

| Modell | Request | Ergebnis |
|---|---|---|
| `qwen3:1.7b` (go_template) | Standard | **HTTP 200**, `done_reason: "stop"`, `prompt_eval_count: 258`. Im Server-Log nur `WARN msg="truncating input prompt" limit=258 prompt=1177 keep=4 new=258`. Der Client erhält **keinen** Hinweis ausser der zu kleinen Tokenzahl. |
| `qwen3:4b-instruct` (gguf_chat_template) | Standard | HTTP 400: «request (1169 tokens) exceeds the available context size (512 tokens) …» |
| `qwen3:1.7b` | `"truncate": false` | HTTP 400 (gleiche Meldung) |
| `qwen3:1.7b` | `"shift": false` | HTTP 400: «the prompt is longer than the context length currently available to the model …» |

Das Verhalten hängt also vom Modell bzw. Template-Pfad ab. Für die Spec-Anforderung «bei Überlänge oder Trunkierung blockieren statt stillschweigend abschneiden» (Master v0.2 §03) muss der Adapter `"truncate": false` (und `"shift": false`) setzen und zusätzlich `prompt_eval_count`, `done_reason` und `eval_count` gegen `num_predict` prüfen. Nicht getestet: Überlänge der **Ausgabe** bei grossem Schema (ausser dass `done_reason: "length"` bei erreichtem `num_predict` korrekt gemeldet wird) und das Verhalten von `qwen3:4b` und `qwen3:8b` im Standardfall.

Der Runner wird mit `--context-shift --keep 4` gestartet; die Fehlermeldungen wurden in den Tests ohne Inhalt des Prompts ausgegeben.

### 6.5 Prompt-Cache im Arbeitsspeicher

Laut Server-Log: «prompt cache is enabled, size limit: 8192 MiB» und «idle slots will be saved to prompt cache upon starting a new task».

- Nach vier unterschiedlichen Requests meldet der Runner `cache state: 4 prompts, 88.168 MiB` (rund 22 MiB pro Prompt mit 200 Tokens bei `qwen3:1.7b`). Die KV-Zustände früherer Requests bleiben also im RAM des Runners, bis das Limit erreicht ist oder der Runner endet.
- Bei identischer Wiederholung wurde der Prompt nicht neu ausgewertet (Beispiel `qwen3:8b`: `f_sim_best = 1.000`, `cached n_tokens = 82` von 83; Prompt-Auswertung 0.21 s statt 3.08 s).
- Persistenz auf Disk wurde **nicht** beobachtet: unter `~/.ollama` liegen nur Schlüssel, `cache/model-recommendations.json`, Manifeste, Metadaten und Blobs; `grep` nach den Testtexten: 0 Treffer.

Relevanz: Master v0.2 §08 verlangt «keine persistenten Prompt-/KV-Caches» und behandelt Speicherresiduen als Restrisiko; T18 verlangt «keine Wiederverwendung von History/Cache zwischen Actor- oder Tenant-Kontexten». Der Cache ist nicht persistent, aber er wird requestübergreifend wiederverwendet und erzeugt messbare Zeitunterschiede. Ollama 0.40.22 bietet in `--help` **keinen** Schalter dafür; der Runner selbst kennt `--cache-ram 0` und `--no-cache-prompt`. Ob und wie sich diese Optionen über Ollama setzen lassen, ist **offen**. Ein RAM-Limit für den Container muss die bis zu 8 GiB Cache einrechnen.

### 6.6 Runner-Port ohne Authentisierung

Pro geladenem Modell lauscht `llama-server` auf einem zufälligen Port an `127.0.0.1`. Das Log meldet «security: no API key is set and CORS allows all origins». Geprüft: `/health`, `/props` und `/slots` antworten ohne Authentisierung mit HTTP 200; `/slots` zeigte im Leerlauf Parameter und Tokenzähler, keinen Prompt-Text. Jeder Prozess im selben Netzwerk-Namespace kann den Runner direkt ansprechen, an Ollama (und dessen Parallelitätsgrenze) vorbei. Auch Ollama selbst hat keine Authentisierung. Die Isolation muss deshalb über Netzwerk-Namespace bzw. Container-Netz erfolgen (Master v0.2 §08 «Zugriff nur für autorisierte Gateway-Workloads»).

## 7. Alternative ohne General-Purpose-LLM: GLiNER

Zeitbedarf: rund 2 Minuten (innerhalb der Time-box von 15 Minuten).

```bash
/opt/spike-venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu   # torch 2.15.0+cpu, Wheel 209.5 MB
/opt/spike-venv/bin/pip install gliner protobuf
HF_HOME=/opt/spike-venv/hf-cache HF_HUB_DISABLE_TELEMETRY=1 \
  /opt/spike-venv/bin/python /home/user/ai-gateway-privacy-filter/spikes/local-ai/setup/smoke_gliner.py
# danach offline:
HF_HOME=/opt/spike-venv/hf-cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  /opt/spike-venv/bin/python /home/user/ai-gateway-privacy-filter/spikes/local-ai/setup/smoke_gliner.py
```

`download.pytorch.org` war erreichbar. `protobuf` ist nötig: Ohne dieses Paket scheitert das Laden des Tokenizers mit «`tiktoken` is required …» (irreführende Meldung; Ursache ist die fehlende SentencePiece-Konvertierung).

| Punkt | Wert |
|---|---|
| Modell | `urchade/gliner_multi_pii-v1`, Revision `1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d` (zuletzt geändert 20.04.2024) |
| Lizenz laut Model Card | Apache-2.0 |
| Sprachen laut Model Card | en, fr, de, es, pt, it |
| Herkunft laut Model Card | Fine-Tuning von `urchade/gliner_multi-v2.1` auf dem Datensatz `urchade/synthetic-pii-ner-mistral-v1` |
| Quelle | `https://huggingface.co/urchade/gliner_multi_pii-v1` |
| Gewichte | `pytorch_model.bin`, 1 155 900 362 B, SHA-256 `3003753fba99e40645cf088c7367a2c6211fc174897dc64f1f9c147c29d18d2d` (lokal nachgerechnet, stimmt mit der Hub-Angabe überein) |
| Backbone | `microsoft/mdeberta-v3-base` (Lizenz laut Hub-Metadaten: MIT), Revision `a0484667b22365f84929a935b5e50a51f71f159d`; daraus werden `config.json`, `spm.model`, `tokenizer_config.json` nachgeladen |
| Grenzen laut `gliner_config.json` | `max_len` 384, `max_width` 12 (vermutlich Wort-Tokens pro Durchlauf bzw. pro Span — Bedeutung UNVERIFIZIERT; Verhalten bei längeren Texten nicht getestet) |
| Pakete | gliner 0.2.30 (Apache-2.0), torch 2.15.0+cpu, transformers 5.22.2, huggingface_hub 2.7.0, protobuf 7.37.0; vollständige Liste in `setup/requirements-spike.freeze.txt` |

Rauchtest (ein synthetischer deutscher Satz, 184 Zeichen, Labels `person`, `email`, `phone number`, `address`, `iban`, Schwelle 0.5), Offline-Lauf:

| Erkannt | Label | Score | `text[start:end] == value` |
|---|---|---|---|
| `Frau Jana Beispiel` | person | 0.970 | ja |
| `jana.beispiel@example.test` | email | 0.992 | ja |
| `+41 00 123 45 67` | phone number | 1.000 | ja |
| `Musterstrasse 12, 8000 Zürich` | address | 0.997 | ja |
| `CH93 0076 2011 6238 5295 7` | iban | 0.997 | ja |

- Zeiten: Import 2.7 s, Laden 5.4 s, erste Vorhersage 0.19 s, danach 0.11 bis 0.14 s pro Satz (5 Wiederholungen, 4 Threads).
- Peak-RSS des Python-Prozesses: 2764 MiB.
- Die Offsets sind Python-Zeichenindizes und stimmten in diesem Satz (inkl. Umlaut) mit dem Datenformat des Spike-Datensatzes überein.
- Der Personen-Span enthält die Anrede «Frau»; das ist für die Span-Bewertung im Benchmark relevant.
- Offline-Betrieb: Mit `HF_HUB_OFFLINE=1` und unerreichbarem Proxy lief der Test vollständig. **Ohne** diese Variable öffnet die Bibliothek trotz gefülltem Cache eine Verbindung zu `huggingface.co`.

Einordnung: ein einzelner Satz, keine Qualitätsaussage. Offene Punkte zur Lieferkette: Die Gewichte liegen nur als `pytorch_model.bin` (Pickle-Format) vor, nicht als safetensors; das Modell ist seit April 2024 unverändert. Zusätzlich angesehen, aber nicht geladen: `knowledgator/gliner-pii-base-v1.0` (Apache-2.0, Hub-Metadaten nennen als Sprache nur `en`, liefert auch ONNX-Dateien).

## 8. Beobachtete Download-Hosts (für Offline-/Allowlist-Planung)

| Zweck | Hosts |
|---|---|
| Ollama-Archiv und Prüfsummen | `ollama.com` → `github.com` → `release-assets.githubusercontent.com` |
| Ollama-Modelle (`ollama pull`) | `registry.ollama.ai`, `dd20bb891979d25aebc8bec07b2b3bbc.r2.cloudflarestorage.com` |
| Ollama zur Laufzeit (Standardkonfiguration) | `ollama.com` (Modellempfehlungen, §6.3) |
| Python-Pakete | `pypi.org`, `files.pythonhosted.org` (hier vom Proxy ausgenommen, nicht einzeln beobachtet), `download.pytorch.org` |
| GLiNER-Modell und Backbone | `huggingface.co`, `cas-server.xethub.hf.co`, `us.aws.cdn.hf.co` |

Der Hostname des Blob-Speichers und die CDN-Hosts von Hugging Face können sich ändern (UNVERIFIZIERT, ob sie stabil sind). Für den Zielbetrieb gilt ohnehin: Modelle vorab beschaffen, Digests prüfen, in einer eigenen Registry ablegen; zur Laufzeit kein Download (Master v0.2 §03, §08).

## 9. Speicherbedarf (RSS) bei geladenem Modell

Gemessen mit `ps`/`/proc/<pid>/status` direkt nach dem Rauchtest, `num_ctx` 4096, `OLLAMA_NUM_PARALLEL=1`, CPU-only, ohne mmap (Ollama deaktiviert mmap auf CPU: «disabling mmap for llama-server load by default … reason=cpu»).

| Modell | RSS Runner `llama-server` | Angabe `size` in `/api/ps` |
|---|---|---|
| `qwen3:1.7b` | 1861 MiB (1 906 044 kB) | 1 904 979 475 B |
| `qwen3:4b` | 3415 MiB (3 496 452 kB) | 3 554 200 779 B |
| `qwen3:4b-instruct` | 3413 MiB (3 495 336 kB) | nicht notiert |
| `qwen3:8b` | 5755 MiB (5 893 592 kB) | 6 037 679 635 B |

- Der Prozess `ollama serve` selbst: 36 bis 47 MiB RSS.
- Mit vier Einträgen im Prompt-Cache stieg der RSS von `qwen3:1.7b` auf 1943 MiB (1 989 752 kB); der Cache darf laut Log bis 8192 MiB wachsen (§6.5).
- Diese Werte sind **RAM auf CPU**. Der VRAM-Bedarf auf der RTX 3090 wurde nicht gemessen und lässt sich daraus nicht ableiten.

Plattenbedarf: `/opt/ollama` 2.6 GB, `~/.ollama/models` 11 GB, `/opt/spike-venv` 2.2 GB (davon 1.1 GB `hf-cache`).

## 10. Bekannte Einschränkungen

1. CPU-only Cloud-Container, nicht die Ziel-Hardware. Keine Aussage zu GPU-Latenz, VRAM, Durchsatz oder Parallelität auf der RTX 3090.
2. Alle Zeiten sind Einzelmessungen mit sehr kurzen Texten; keine p50/p95, keine Parallelität > 1, kein 2-KiB-Text (Master v0.2 §08).
3. Egress-Beobachtung nur über kurze Fenster und über die Proxy-`CONNECT`-Zeilen. DNS- oder UDP-Verkehr wurde nicht betrachtet. Kein Ersatz für T15/T19.
4. Der laufende Spike-Dienst hat Cloud-Funktionen aktiv (`OLLAMA_NO_CLOUD` nicht gesetzt), weil der Startbefehl so vorgegeben war.
5. Log-Prüfung nur für Erfolgs- und HTTP-400-Pfade, nicht für Absturz/OOM.
6. Der Disk-KV-Cache (`OLLAMA_KV_CACHE_*`) und die Abschaltung des In-Memory-Prompt-Cache wurden nicht getestet.
7. `qwen3:4b` verhält sich nur zusammen mit `format` wie ein Nicht-Thinking-Modell; Qualitätseffekt unbekannt.
8. Ollama läuft als root, ohne eigens gesetzte CPU-/RAM-Limits und ohne Log-Rotation — in Ordnung für den Spike, nicht für den Betrieb.
9. Das venv enthält ungepinnte, zum Installationszeitpunkt aktuelle Pakete ohne Hash-Prüfung; `requirements-spike.freeze.txt` dokumentiert den Stand, ist aber kein Lockfile im Sinne von Charter H1.
10. Die Model Cards der Qwen3-Modelle auf Hugging Face wurden nicht gelesen; Lizenzangaben stammen aus `ollama show`, den Manifest-Layern und den GGUF-Metadaten.
11. Der llama.cpp-Server als eigenständige Alternative zu Ollama wurde nicht aufgebaut.

## 11. Aufräumen

```bash
kill <PID "ollama serve">            # beendet auch den Runner
rm -r /opt/ollama /opt/spike-venv ~/.ollama /var/log/ollama-spike.log
```

## Offene Punkte und Entscheidungen für den Auftraggeber

1. **4B-Kandidat festlegen.** Optionen: (a) `qwen3:4b` (Thinking-2507) mit erzwungenem JSON, (b) `qwen3:4b-instruct` (Instruct-2507), (c) beide im Benchmark vergleichen. Empfehlung: (c) im Spike, danach nur die Variante weiterführen, die die Kriterien erfüllt; `qwen3:4b-instruct` ist die naheliegende Wahl, weil sie ohne Thinking-Sonderfall auskommt. Die Spec nennt nur «Qwen3 4B» und sollte die Variante samt Digest benennen.
2. **Inferenz-Runtime.** Optionen: (a) Ollama mit `OLLAMA_NO_CLOUD=1` und Netzwerksperre, (b) `llama-server` (llama.cpp) direkt, mit `--offline`, `--cache-ram 0` und API-Key, (c) andere Runtime. Empfehlung: per ADR entscheiden; (b) ernsthaft prüfen, weil dort Prompt-Cache, Authentisierung und Egress direkt steuerbar sind und Ollama ohnehin `llama-server` als Unterprozess startet. Nicht gemessen: Aufwand und Verhalten von (b).
3. **Umgang mit dem In-Memory-Prompt-Cache.** Optionen: abschalten (Latenzkosten unbekannt), akzeptieren und als Restrisiko dokumentieren, oder Runner pro Tenant trennen. Empfehlung: abschalten, sofern die Runtime es erlaubt; sonst Restrisiko ausdrücklich freigeben lassen (T18).
4. **Rolle von GLiNER.** Optionen: (a) nur Vergleichsbasis im Benchmark, (b) zusätzlicher Detektor neben dem LLM, (c) Ersatz für das LLM bei NER-Kategorien. Empfehlung: (a) im Spike messen und erst mit Zahlen entscheiden; die Latenz auf CPU (rund 0.1 s pro Satz) ist ein starkes Argument, die Erkennungsqualität ist offen.
5. **Messung auf der Ziel-Hardware.** Die RTX 3090 stand nicht zur Verfügung. Empfehlung: denselben Aufbau dort wiederholen, bevor Latenz- oder Kapazitätsaussagen in die Konzeption einfliessen.

## Auswirkungen auf das Backlog

- **Inferenz-Adapter:** `think:false`, `"truncate": false`, `"shift": false`, fester `num_ctx`, `num_predict` als Obergrenze; Prüfung von `done_reason`, `prompt_eval_count` und Schema; `thinking`-Feld verwerfen und nie loggen. Fail-closed bei jeder Abweichung (T16, T18).
- **Deployment-Härtung des Modelldienstes:** `OLLAMA_NO_CLOUD=1`, `OLLAMA_DEBUG_LOG_REQUESTS` verboten (Start-Check), kein `HTTPS_PROXY` im Inferenzcontainer, Egress-Sperre auf Netzwerkebene, Runner-Port nicht erreichbar für andere Workloads, RAM-Limit inkl. Prompt-Cache, Log-Rotation, Betrieb als non-root (Master v0.2 §08).
- **Tests T15/T19:** Canary-Tests für Logs und Dateisystem des Modelldienstes sowie Langzeit-Egress-Beobachtung (mindestens über das 4-Stunden-Intervall) als eigene Aufgaben einplanen.
- **Modellbeschaffung:** Modelle per Digest pinnen, Lizenz-Layer und GGUF-Hash archivieren, eigene Registry bzw. Offline-Bundle; bewegliche Tags (`qwen3:4b`) nicht in Konfigurationen verwenden (T20).
- **ADR Runtime-Wahl** (Ollama vs. llama.cpp-Server direkt) und **ADR NER-Ergänzung** (GLiNER/Presidio) aufnehmen.
- **Lieferkette:** Bewertung von Pickle-Gewichten (`pytorch_model.bin`) und der Python-Abhängigkeiten für die NER-Alternative; Lockfile mit Hashes, falls GLiNER über den Spike hinaus verwendet wird.
- **Benchmark auf Ziel-Hardware** (RTX 3090) als Voraussetzung für SLO- und Kapazitätsaussagen.
