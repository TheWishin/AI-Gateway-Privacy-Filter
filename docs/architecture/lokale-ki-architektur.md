# Lokale KI-Architektur: Analyse und Zielarchitektur des lokalen Klassifizierers

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Local-AI/ML Engineer · Bezug: Master-Spezifikation v0.2

Geprüfter Umfang: Master v0.2 §02 Stack-Vorschlag, §03 «Lokaler KI-Classifier», §08 «Local AI Deployment», §10 T16–T20. Abgrenzung: Kapazitätsrechnung im Detail (Track scale), Kosten (interner Track cost, nicht im Repo), Lizenz-Gesamtliste (Track stack).

Konventionen: Alle Fremdangaben wurden am 14.12.2026 gegen die in Abschnitt 17 gelisteten Quellen `[Qn]` geprüft. Nicht Prüfbares ist als **UNVERIFIZIERT (Modellwissen)** markiert. Eigene Inferenzmessungen gibt es in diesem Dokument nicht; Latenz- und VRAM-Aussagen sind entweder zitierte öffentliche Werte, Rechenmodelle oder Hypothesen `HYP-LAI-nn` für den Spike unter `spikes/local-ai/`. Einzige eigene Messung: Tokenzählung mit dem Qwen3-Tokenizer auf synthetischem Text `[Q20]`. Alle Beispiele sind synthetisch.

## 1. Kurzfassung

1. **Die Spec-Architektur ist tragfähig, aber in dreizehn Punkten unterbestimmt** (GAP-LAI-01 bis -13, Abschnitt 2). Am schwersten wiegen: Modellvariante und Thinking-Modus sind nicht festgelegt, Ollama schneidet per Default stillschweigend ab, und das 64-KiB-Limit ist mit einem einzigen LLM-Durchlauf weder im Kontextfenster (Worst Case) noch in der Latenz erfüllbar.
2. **Die Standard-Tags sind eine Falle:** `qwen3:4b` zeigt in der Ollama-Library auf die reine Thinking-Variante «4b-thinking-2507» (256K Kontext), `qwen3:8b` auf das hybride Ursprungsmodell (40K) `[Q1][Q4]`. Ein Benchmark «4B gegen 8B» mit Default-Tags vergleicht zwei Modellgenerationen und zwei Betriebsarten.
3. **Zeichenoffsets vom LLM sind die falsche Schnittstelle.** Eine Vergleichsstudie über 21 Ausgabeformate stuft offsetbasierte Formate in die unterste Gruppe ein (kein Format über 0.041 F1) `[Q18]`. Empfehlung: exakte Zitate, deterministische Positionsauflösung in der Engine, alle Vorkommen markieren (Abschnitt 6).
4. **Die Ausgabe dominiert die Latenz, nicht die Eingabe.** Auf einer RTX 3090 sind für Qwen3 8B Q4_K rund 4'050 Tokens/s Prompt-Verarbeitung, aber nur rund 115 Tokens/s Generierung publiziert `[Q16]`. Jede gemeldete Entität kostet rund 19 Ausgabetokens `[Q20]`. Das Ziel p95 ≤ 5 s bei 2 KiB (Master v0.2 §08) ist für 8B plausibel, solange ein Text nicht mehr als etwa 25 Entitäten enthält und nicht parallel gerechnet wird; beides ist zu messen.
5. **Empfohlene Zielarchitektur ist eine Kaskade** hinter einem einheitlichen Detector-Port: Regeln → spezialisiertes Encoder-NER-Modell für Entitäten → kleines LLM nur für Kontext- und Risikoklassifikation mit sehr kurzer Ausgabe. LLM-only bleibt Referenzvariante im Benchmark; die Wahl fällt nach Messung (Abschnitt 11, 15).
6. **Runtime:** Ollama für den Entwicklungs-Spike, `llama-server` (llama.cpp) als Zielruntime für Pilot und On-Prem, vLLM nur bei gemessenem Durchsatzbedarf. Begründung: explizit abschaltbare Caches, kein Cloud-/Registry-Anteil, dateibasiertes Modell-Pinning (Abschnitt 5).
7. **Was offen bleibt:** Es existiert kein öffentlicher Messwert für Qwen3 4B auf einer RTX 3090, keiner für 10 parallele Anfragen und keiner für die Erkennungsqualität auf Schweizer DE/FR/IT-Texten. Diese Punkte entscheidet ausschliesslich der Spike. Die öffentliche Evidenz mahnt zur Vorsicht: In der einzigen gefundenen Vergleichsstudie erreicht Qwen3 8B ohne Fine-Tuning im besten Ausgabeformat ein mittleres striktes F1 von 0.476 auf allgemeinen NER-Datensätzen `[Q18]`. Dass ein kleines General-Purpose-LLM allein die Spec-Ziele (≥ 90 % Recall, ≥ 85 % Precision) erreicht, ist deshalb eine riskante Hypothese (HYP-LAI-01), keine Erwartung.

## 2. Befunde zur Spezifikation

| ID | Befund | Spec-Stelle | Schwere |
|---|---|---|---|
| GAP-LAI-01 | Modellvariante und Thinking-Modus fehlen. «Qwen3 4B/8B» ist mehrdeutig (hybrid 04/2025, Instruct-2507, Thinking-2507); Thinking erzeugt Freitext und zusätzliche Tokens, was «keine freie Textantwort» widerspricht. | §02 Stack, §03 Classifier | hoch |
| GAP-LAI-02 | Ollama kürzt per Default: Request-Felder `truncate` und `shift` sind standardmässig aktiv, der Default-Kontext beträgt je nach Doku-Seite 4'096 Tokens bzw. 4k/32k/256k abhängig vom VRAM `[Q6][Q7][Q8]`. Ohne explizite Adapter-Vorgaben wird «bei Überlänge blockieren» verletzt. | §03 Verarbeitungsstrategie | hoch |
| GAP-LAI-03 | 64-KiB-Limit ohne Klassifikationsstrategie: Latenzziel nur für 2 KiB definiert; Chunking weder erlaubt noch verboten; kein Zielwert für grosse Texte, Verlauf (bis 30 Nachrichten) und Output-Prüfung. | §02 Lifecycle, §06, §08 Ziele | hoch |
| GAP-LAI-04 | `status: "complete"` ist eine Selbstauskunft des Modells und damit so wenig belastbar wie die Modellkonfidenz. Vollständigkeit muss aus Laufzeitmetadaten und dem Chunk-Plan der Engine abgeleitet werden. | §03 Beispielresultat | mittel |
| GAP-LAI-05 | «Keine persistenten Prompt-/KV-Caches» deckt flüchtige, requestübergreifende Caches nicht ab. Diese sind in llama.cpp und vLLM per Default aktiv `[Q10][Q11]`; vLLM dokumentiert dazu einen Timing-Seitenkanal (CVE-2025-46570). T18 verlangt aber «keine Wiederverwendung von History/Cache zwischen Actor- oder Tenant-Kontexten»; ein Cache-Salt je Tenant genügt dafür nicht, weil auch Actors desselben Tenants getrennt sein müssen. | §08 Local AI, §10 T18 | hoch |
| GAP-LAI-06 | Determinismus ist nicht gefordert. Ohne `temperature=0`/Seed kann derselbe Text unterschiedlich klassifiziert werden; die Qwen3-Model-Card rät im Thinking-Modus ausdrücklich von Greedy Decoding ab und empfiehlt sonst `temperature=0.7` `[Q3]`. Folge: instabile Platzhalternummern über Chat-Turns, nicht reproduzierbare Benchmarks. | §03, §10 T20 | mittel |
| GAP-LAI-07 | Policy-Schwellen (0.35/0.50) setzen eine Konfidenz je Treffer voraus, zugleich gilt Modellkonfidenz als unzuverlässig. Für LLM-Treffer ist nicht definiert, welcher Wert gilt. | §03 Policy-Format | mittel |
| GAP-LAI-08 | Stichprobe zu klein für das Ziel: 99 von 100 Treffern ergibt ein 95-%-Wilson-Intervall von 94.6–99.8 %. Um ≥ 99 % an der Untergrenze zu belegen, braucht es mindestens 381 Instanzen ohne einen einzigen Fehltreffer je Kategorie (mit einem Fehltreffer 563). Die Spec sagt nicht, ob Punktschätzung oder Intervallgrenze massgebend ist. | §10 Erkennungsbenchmark | mittel |
| GAP-LAI-09 | Fehlervertrag kennt nur `503 PRIVACY_UNAVAILABLE`. Es fehlt die Unterscheidung «Dienst gestört» (Wiederholung sinnvoll) gegen «Inhalt nicht analysierbar/überlang» (Wiederholung sinnlos). Timeout-Wert und Retry-Politik für den Klassifizierer fehlen. | §06 Fehlervertrag | mittel |
| GAP-LAI-10 | `risk_flags` und HIGH_RISK/CONFIDENTIAL sind Aussagen über den ganzen Text, keine Spans. Erlaubte Werte, Semantik und Policy-Behandlung sind nicht definiert. | §03 Datenklassen | mittel |
| GAP-LAI-11 | Spracherkennung («unbekannte Sprache blockieren») hat keine Komponente; Verhalten bei Mundart und Sprachmischung ist offen. | §03 Detektion | mittel |
| GAP-LAI-12 | Presidio-Referenz veraltet: die Spec-URL leitet auf eine neue Organisation und Domain um (`presidio.dataprivacystack.org`); das Paket bringt optionale Cloud-Extras mit `[Q12][Q14]`. spaCy-Modell für IT ist CC BY-NC-SA 3.0, für FR LGPL-LR `[Q15]`. | §02, §09 Quellen | niedrig |
| GAP-LAI-13 | Die Output-Prüfung (§03 Schritt 6) verdoppelt die Klassifikationslast je Anfrage; ob das Latenzziel sie einschliesst, ist offen. | §03, §08 Ziele | mittel |

## 3. Zielarchitektur im Überblick

```mermaid
flowchart LR
  subgraph GW["Gateway-Prozess (packages/privacy)"]
    N["Normalizer + Offset-Map"] --> RS["Rule Scanner (ganzer Text)"]
    N --> CP["Chunk-Planer"]
    RS -->|"Regel-Spans als Schnittsperren"| CP
    CP --> DP["Detector-Port"]
    DP --> SR["Span-Resolver + Validator"]
    RS --> MG["Merge: Regel gewinnt"]
    SR --> MG
    MG --> PE["Policy Engine"]
    PE --> TR["Transformer"]
    TR --> ER["Egress-Recheck"]
  end
  subgraph INF["Inferenznetz ohne Egress"]
    NER["NER-Dienst (Encoder, CPU/GPU)"]
    LLM["llama-server: Risiko-/Kontext-LLM"]
  end
  DP -->|"interne Adresse, Deadline"| NER
  DP -->|"interne Adresse, Deadline"| LLM
  ER -->|"nur bei ALLOW/transformiert"| PR["Provider Router"]
  DP -.->|"Fehler: fail closed"| BL["BLOCK / 503"]
```

Grundsätze (aus Master v0.2 «Verbindliche Leitplanken», §03): Detektoren liefern nur Kandidaten; Vereinigung, Entscheid und Transformation liegen deterministisch in der Engine. Der Detector-Port kapselt alle Varianten (LLM-only, NER-only, Kaskade), sodass der Benchmark die Variante bestimmt und nicht die Codebasis.

Lesehilfe: Das Diagramm zeigt die logische Reihenfolge, nicht die Modulgrenzen. Der Rule Scanner läuft über den ganzen Text und vor der Chunk-Planung, weil Regeltreffer Schnittsperren sind (Abschnitt 7). Chunk-Planer und Span-Resolver sind deterministische Bibliotheksbausteine, die innerhalb der Port-Implementierung (Composite-Detektor, Abschnitt 14) aufgerufen werden. Der Port erhält die normalisierte Analyseansicht (Master v0.2 §03: «nur normalisierte Textfelder») und liefert Spans auf genau diesem Text; die Rückabbildung auf das Original über die Offset-Map bleibt in der Engine, bei Mappingfehler wird gesperrt.

## 4. Modellkandidaten

### 4.1 Qwen3 4B / 8B

| Merkmal | Qwen3-4B (hybrid) | Qwen3-4B-Instruct-2507 | Qwen3-8B (hybrid) |
|---|---|---|---|
| Parameter | 4.0 Mrd. | 4.0 Mrd. | 8.2 Mrd. |
| Kontext (Model Card) | 32'768 nativ, 131'072 mit YaRN | 262'144 nativ | 32'768 nativ, 131'072 mit YaRN |
| Thinking | umschaltbar | nie (nur Non-Thinking) | umschaltbar |
| Ollama-Tag (Q4_K_M) | `qwen3:4b-q4_K_M` (2.6 GB, 40K) | `qwen3:4b-instruct-2507-q4_K_M` (2.5 GB, 256K) | `qwen3:8b-q4_K_M` (5.2 GB, 40K) |
| Lizenz | Apache-2.0 | Apache-2.0 | Apache-2.0 |

Quellen `[Q1][Q3][Q4]`. Ergänzende Fakten:

- **Verfügbare Grössen** in der Ollama-Library: 0.6b, 1.7b, 4b, 8b, 14b, 30b, 32b, 235b (58 Tags) `[Q1]`. Für 8B existiert dort kein 2507-Tag.
- **Quantisierungen:** Ollama führt je Grösse `q4_K_M`, `q8_0`, `fp16` (4B: 2.6/4.4/8.1 GB; 8B: 5.2/8.9/16 GB) `[Q1]`. Die offiziellen GGUF-Repos führen Q4_K_M, Q5_0, Q5_K_M, Q6_K, Q8_0 (4B: 2.50/2.82/2.89/3.31/4.28 GB; 8B: 5.03/5.72/5.85/6.73/8.71 GB) mit SHA-256 je Datei `[Q5]`. Für vLLM existieren `Qwen/Qwen3-4B-AWQ` und `Qwen/Qwen3-8B-AWQ` (Apache-2.0) `[Q5]`.
- **Default-Tag-Falle:** `qwen3:4b` hat dieselbe ID wie `qwen3:4b-thinking-2507-q4_K_M` (359d7dd4bcda); dieses Modell unterstützt laut Model Card ausschliesslich den Thinking-Modus `[Q1][Q4]`. `qwen3:8b` und `qwen3:latest` entsprechen `8b-q4_K_M` (500a1f067a9f). Tags sind also beweglich; gepinnt wird per Digest (Abschnitt 12).
- **Thinking abschalten:** Transformers `enable_thinking=False` im Chat-Template (harter Schalter) oder `/no_think` im Prompt (weicher Schalter) `[Q3]`. Ollama: Request-Feld `"think": false`; das Template des hybriden Modells hängt dann `/no_think` an und füllt einen leeren `<think>`-Block vor `[Q2][Q7]`. Modelle, die Thinking nicht abschalten können, verwenden laut Ollama-Doku stattdessen die tiefste Stufe `[Q7]`. llama.cpp: `--reasoning off` bzw. `--reasoning-budget 0` oder `reasoning_effort: "none"` je Request `[Q10]`. vLLM: `chat_template_kwargs: {"enable_thinking": false}` oder serverweit `--default-chat-template-kwargs` `[Q11]`.
- **Artefakt-Identität:** Der Modell-Blob des Ollama-Tags `qwen3:8b-q4_K_M` (5'225'374'496 Bytes, `sha256:a3de86cd…`) ist nicht die Datei `Qwen3-8B-Q4_K_M.gguf` aus dem offiziellen Repo (5.03 GB, `sha256:d98cdcbd…`) `[Q2][Q5]`. Das Freigabemanifest pinnt deshalb genau ein Artefakt, und ein Runtime-Vergleich (HYP-LAI-15) ist nur aussagekräftig, wenn dieselbe GGUF-Datei in beide Runtimes geladen wird (Ollama: Import per `Modelfile FROM`).
- **Thinking aus ist ein Qualitätsentscheid:** In `[Q18]` (Anhang F.1) verbessert der Thinking-Modus bei Qwen3 8B die führenden Formate um 0.058–0.079 F1. Abgeschaltet wird er hier wegen «keine freie Textantwort» (Master v0.2 §03), Latenz und Ausgabelimit; der mögliche Qualitätsverlust wird gemessen (HYP-LAI-17) und nicht als null angenommen.
- **Sampling:** Die Library-Defaults sind nicht deterministisch (hybrid: `temperature 0.6`, `top_p 0.95`, `top_k 20`; Instruct-2507: `0.7/0.8/20`) `[Q2]`. Der Adapter muss sie überschreiben. Die Model Card warnt für den Thinking-Modus vor Greedy Decoding (Qualitätsverlust, Endloswiederholungen) und nennt für den Non-Thinking-Modus `temperature 0.7` `[Q3]`; `temperature 0` ist damit eine bewusste Abweichung von der Herstellerempfehlung. Wiederholungsschleifen bis zum Ausgabelimit enden als `IncompleteCoverage` (Abschnitt 9); ihre Häufigkeit zählt der Spike (HYP-LAI-12).
- **Sprachen:** Die Model Card nennt «100+ languages and dialects» ohne sprachspezifische NER-Kennzahlen `[Q3]`. Die Eignung für DE/FR/IT-Entitäten ist damit nicht belegt (HYP-LAI-01).
- **Hinweis:** In der Ollama-Library existiert inzwischen `qwen3.5` (u. a. 4b, 9b; multimodal; HF-Lizenzangabe Apache-2.0) `[Q1][Q5]`. Nicht Teil des Spec-Vorschlags; optionaler Zusatzkandidat, Model Card nicht im Detail geprüft.

Empfehlung für den Benchmark: `4b-instruct-2507` (kein Thinking möglich, damit eine Fehlerquelle weniger) und `8b` hybrid mit abgeschaltetem Thinking, jeweils Q4_K_M und als Qualitätsreferenz Q8_0.

### 4.2 Spezialisierte NER-/PII-Modelle (ohne General-Purpose-LLM)

| Kandidat | Lizenz | Sprachen laut Card | Grösse | Eingabelänge | Bemerkung |
|---|---|---|---|---|---|
| `urchade/gliner_multi_pii-v1` | Apache-2.0 | en, fr, de, es, pt, it | mDeBERTa-v3-base, 1.16 GB | `max_len` 384 (Wörter) | Zero-Shot-Labels, max. 25 Typen je Aufruf; Entitäten höchstens 12 Wörter lang (`max_width`), relevant für Adressen; Stand 04/2024 |
| `knowledgator/gliner-x-base` | Apache-2.0 | u. a. de, fr, it, en | 494 Mio. Param. (mT5-base) | `max_len` 1'024 | generisches mehrsprachiges GLiNER, kein PII-Finetune |
| `fastino/gliner2-privacy-filter-PII-multi` | Apache-2.0 | en, fr, es, de, it, pt, nl | 307 Mio. Param. (Card: 205 Mio.) | nicht geprüft | 42 Typen inkl. `iban`, `api_key`; Herstellerangabe: bestes Span-F1 (0.477) im SPY-Benchmark unter vier Systemen |
| `openai/privacy-filter` | Apache-2.0 | «Primarily English» | 1.4 Mrd. Param., 50 Mio. aktiv | 128'000 Tokens | 8 Kategorien inkl. `secret`; Token-Klassifikation mit Viterbi-Decoding |
| `OpenMed/privacy-filter-multilingual-v2` | Apache-2.0 | 16 Sprachen inkl. de, fr, it, en | 1.4 Mrd. Param., 2.8 GB | wie Basis | 54 Kategorien; Wrapper setzt `trust_remote_code=True` (Supply-Chain-Prüfung nötig) |
| `bardsai/eu-pii-anonimization-multilang-v3` | Apache-2.0 | 24 EU-Sprachen | 308 Mio. Param. (mmBERT-base); ONNX INT8 309 MB | 8'192 Tokens (Card) | Herstellerangaben zu Benchmarks, nicht unabhängig bestätigt |
| `iiiorg/piiranha-v1-…` | CC BY-NC-ND 4.0 | en, it, fr, de, nl, es | 278 Mio. Param. | – | **ausgeschlossen** (nicht kommerziell) |
| `nvidia/gliner-PII` | NVIDIA Open Model License | en | 1.78 GB | – | zurückgestellt (Sonderlizenz, nur Englisch) |

Quelle: Hugging-Face-API und Model Cards `[Q13]`. Einordnung:

- **Offsets entstehen deterministisch.** Encoder-Modelle klassifizieren Tokens; die Zeichenpositionen kommen aus dem Offset-Mapping des Tokenizers, nicht aus generiertem Text. Das Kernproblem aus Abschnitt 6 entfällt für diese Klasse.
- **Nicht instruierbar.** Ein Token-Klassifizierer führt keine im Text eingebetteten Anweisungen aus. Er bleibt durch Verschleierung täuschbar, aber die Angriffsklasse «Ignoriere deine Regeln» greift nicht.
- **CPU-Tauglichkeit:** 200–500 Mio. Parameter sind grundsätzlich CPU-fähig (ONNX, INT8 vorhanden bei zwei Kandidaten). Messwerte fehlen: HYP-LAI-09.
- **Grenzen:** die kurzen Eingabefenster der GLiNER-Kandidaten (384 bzw. 1'024) erzwingen Chunking; kein Kandidat nennt Schweizer Kennzeichen (AHV) oder Schweizer Adressformate als Trainingsziel; semantische Risiken (Gesundheit, Strafdaten ohne Namen) erkennt keines dieser Modelle. Das genannte Span-F1 von 0.477 als Bestwert eines Herstellervergleichs zeigt, wie weit die Klasse von «vollständiger Erkennung» entfernt ist.

### 4.3 Presidio + spaCy

- **Presidio** `presidio-analyzer` 2.2.366 (MIT, PyPI 27.10.2026); die Projektseite ist umgezogen: die Spec-URL leitet über `data-privacy-stack.github.io/presidio` auf `presidio.dataprivacystack.org` um `[Q12][Q14]`. Die Standardkonfiguration enthält Recognizer und Modelle nur für Englisch; weitere Sprachen erfordern eine eigene NLP-Engine und angepasste Recognizer `[Q14]`. Die Liste länderspezifischer Entitäten führt u. a. Deutschland und Italien, aber keine Schweiz `[Q14]`; AHV-/CH-Regeln sind also in jedem Fall Eigenleistung (deckt sich mit Master v0.2 §02 «Python-Regeln … sind obligatorisch»). Die Presidio-Startseite warnt selbst, es gebe keine Garantie, alle sensiblen Daten zu finden `[Q14]`.
- **Cloud-Extras:** Das Paket bietet optionale Extras für Azure AI Language, Azure Health Data Services und `langextract` (mit `openai`-Client) `[Q12]`. Diese dürfen weder installiert noch konfigurierbar sein (Master v0.2 §02 «Keine Cloud-Klassifizierung»).
- **spaCy** 3.8.21 (MIT) `[Q12]`. Modell-Lizenzen laut Hugging-Face-Spiegel (dort Version 3.7.0): `de_core_news_lg` MIT, `en_core_web_lg` MIT (588 MB), `fr_core_news_lg` LGPL-LR (572 MB), `it_core_news_lg` **CC BY-NC-SA 3.0** (568 MB), `xx_ent_wiki_sm` MIT (11 MB) `[Q15]`. Italienisch über spaCy scheidet damit nach dem Wortlaut der Lizenz für ein kommerzielles Produkt aus (technische Einschätzung, keine Rechtsberatung); die Lizenzen der 3.8-Modelle sind im Track stack zu bestätigen.
- **Bewertung:** CPU-tauglich und etabliert, aber die NER-Komponenten stammen aus Zeitungs-/Wikipedia-Korpora (TIGER, WikiNER) `[Q15]`. Presidio ist als Orchestrierungsrahmen für Regeln plus NER brauchbar; als alleinige Erkennung für DE/FR ist es eine Baseline, kein Zielkandidat.

## 5. Runtime-Vergleich

| Kriterium | Ollama 0.40.22 | llama.cpp `llama-server` | vLLM 0.35.0 |
|---|---|---|---|
| Lizenz | MIT | MIT | Apache-2.0 |
| Strukturierte Ausgabe | `format` = JSON-Schema (nativ), `response_format` (OpenAI-kompatibel) | `json_schema` bzw. `response_format` mit Schema, grammatikbasiertes Sampling | `structured_outputs` (json, regex, choice, grammar); Backends xgrammar/guidance |
| Determinismus | `seed`, `temperature` je Request | `seed`; Doku: `cache_prompt` kann nichtdeterministische Resultate verursachen | Doku: keine Reproduzierbarkeit per Default; «Batch Invariance» im Beta-Status; nur gleiche Hardware und Version |
| Parallelität | `OLLAMA_NUM_PARALLEL`, Default 1 (ausser MLX); Kontext wird mit der Parallelität multipliziert; `OLLAMA_MAX_QUEUE` Default 512, danach HTTP 503 | `--parallel N` Slots (Default: automatisch), Continuous Batching per Default aktiv | Continuous Batching als Kernfunktion; höchster Durchsatz |
| Prompt-/KV-Cache | kein dokumentierter Schalter für den flüchtigen Cache des GPU-Runners (**UNVERIFIZIERT**); MLX-Backend schreibt per Default einen Konversationscache auf Platte (10 % der Platte, 24 h), abschaltbar mit `OLLAMA_KV_CACHE_DISK_SIZE=0` | per Default aktiv; abschaltbar mit `--no-cache-prompt` und `--cache-ram 0`; Persistenz nur mit `--slot-save-path` (Default aus) | Prefix-Caching per Default aktiv (`enable_prefix_caching = True`); abschaltbar mit `--no-enable-prefix-caching`; `cache_salt` nur als Teilschutz; Doku: keine Mandantenisolation im selben Prozess |
| Trunkierung | `truncate`/`shift` Default **aktiv** (nur im Quellcode dokumentiert); `done_reason`, `prompt_eval_count`, `eval_count` | Context Shift Default aus; Felder `truncated`, `stop_type`, `tokens_evaluated`; Endpunkt `/tokenize` | `truncate_prompt_tokens` nur auf Wunsch; `finish_reason` |
| Logging/Telemetrie | Stufen INFO/DEBUG/TRACE; auf TRACE loggt der Quellcode Modellausgaben (Parser-Pfad in `server/routes.go`); `OLLAMA_DEBUG_LOG_REQUESTS` schreibt Request-Bodies in ein Temp-Verzeichnis; Cloud-Funktionen abschaltbar mit `OLLAMA_NO_CLOUD=1` | `--log-disable`, Verbosity-Stufen; `--log-prompts-dir` (Debug, Default aus); Web-UI und `/slots` per Default aktiv, abschaltbar | sammelt per Default anonyme Nutzungsstatistik; Opt-out `VLLM_NO_USAGE_STATS=1` oder `DO_NOT_TRACK=1` |
| Offline / Modellbezug | Pull aus Registry; Import lokaler GGUF per `Modelfile FROM`; Auto-Update auf macOS/Windows | `--offline`; lädt eine lokale Datei; `-hf` (Download) nicht verwenden | lädt von Hugging Face, Offline-Betrieb mit lokalem Pfad (**UNVERIFIZIERT**: exakte Variablen) |
| Pinning | Digest je Modell in `/api/tags`; Tags beweglich (siehe 4.1) | SHA-256 der GGUF-Datei, Image-Digest | Commit-Hash des HF-Repos, Image-Digest |
| API | nativ + OpenAI- und Anthropic-kompatibel | OpenAI- und Anthropic-kompatibel | OpenAI-kompatibel |
| Quantisierte Modelle | GGUF | GGUF | Safetensors/AWQ; GGUF «highly experimental» über Plugin |
| Zugriffsschutz | in der geprüften Doku keine API-Authentisierung für den lokalen Server beschrieben; Bind 127.0.0.1 | `--api-key` | `--api-key` schützt laut Doku nur einen Teil der Pfade |

Quellen: Ollama `[Q6][Q7][Q8][Q9]`, llama.cpp `[Q10]`, vLLM `[Q11][Q12]`. Bewertung der Betriebsreife:

- **Ollama** ist die schnellste Entwicklungsumgebung und bietet eine saubere Thinking-Abstraktion. Für den Zielbetrieb sprechen drei geprüfte Punkte dagegen: fail-open Defaults bei Trunkierung, kein dokumentierter Cache-Schalter für den GPU-Runner, zusätzliche Angriffs- und Fehlkonfigurationsfläche (Registry-Pull, Cloud-Funktionen, Request-Body-Logging per Umgebungsvariable). Erste Beobachtungen des Spike-Setups (`spikes/local-ai/SETUP.md`, CPU-Umgebung, hier nicht unabhängig nachgemessen) stützen das: Der Runner ist dort ein `llama-server`-Unterprozess mit aktivem In-Memory-Prompt-Cache, und ohne `truncate: false` wurde ein überlanger Prompt je nach Modell stillschweigend gekürzt. Der Unterschied zu `llama-server` liegt also weniger in der Inferenz-Engine als in der Steuerbarkeit ihrer Schalter.
- **llama-server** ist ein einzelnes Binary mit expliziten Schaltern für genau die Eigenschaften, die §08 verlangt. Nachteil: mehr Eigenverantwortung (Chat-Template, Slots, Health), Web-UI und `/slots` müssen aktiv abgeschaltet werden, Releases sind fortlaufende Builds ohne klassische Versionsnummer (**UNVERIFIZIERT**: aktueller Tag, GitHub-API im Arbeitsumfeld gesperrt).
- **vLLM** lohnt sich erst bei hoher Parallelität. Es belegt VRAM grosszügig, braucht unquantisierte oder AWQ-Gewichte (8B in BF16 rund 16.4 GB allein für die Gewichte, gerechnet aus 8.19 Mrd. Parametern), sendet per Default Nutzungsstatistik und erklärt selbst, keine Mandantenisolation zu bieten.

## 6. Kernproblem Span-Genauigkeit

**Warum LLM-Offsets unzuverlässig sind.** (a) Das Modell sieht Subword-Tokens, keine Zeichen; ein Zeichenindex muss «gezählt» werden, ohne dass die Architektur einen Zähler hat. (b) Autoregressive Generierung kann eine früh ausgegebene Zahl nicht mehr korrigieren. (c) Die Spec arbeitet mit einer NFKC-Analyseansicht und Offset-Mapping (Master v0.2 §03 Detektion); das Modell kennt diese Abbildung nicht. (d) Constrained Decoding erzwingt gültiges JSON, aber keine richtigen Zahlen. Empirie: In `[Q18]` (21 Formate, 17 Datensätze, 9 offene Modelle von 1.7 bis 70 Mrd. Parametern) landen offsetbasierte Formate in der untersten Gruppe; kein Format dieser Gruppe übertrifft 0.041 F1, die Struktur sei oft gültig, die Indizes passten aber nicht zum Text. Dieselbe Arbeit nennt als Schwäche reiner Aufzählungsformate, dass sie wiederholte Oberflächenformen nicht auflösen; ein Token Kontext links und rechts senke mehrdeutige Fälle von 10.5 % auf 1.4 %. Einschränkungen: Die Studie misst allgemeine Few-Shot-NER (fünf Beispiele, `temperature 0.7`, ohne Constrained Decoding, Bedienung über vLLM), nicht PII-Erkennung; die Übertragbarkeit prüft HYP-LAI-04. Zudem ist das absolute Niveau tief: Das beste Format erreicht im Mittel über neun Modelle 0.425 striktes Makro-F1, Qwen3 8B allein 0.476 (einfache JSON-Liste aus Typ und Text: 0.342 bzw. 0.435) `[Q18]`. Die Zahlen sind wegen anderer Datensätze, Typen und Metrik nicht direkt mit den Spec-Zielen vergleichbar, sprechen aber gegen die Annahme, ein kleines LLM erreiche diese Ziele ohne Weiteres.

| Variante | Funktionsweise | Stärken | Schwächen | Urteil |
|---|---|---|---|---|
| A Offsets + Slice-Vergleich (Spec-Beispiel) | Modell liefert `start`, `end`, `value`; Engine prüft `text[start:end] == value` | Validierung trivial und streng | hohe Fehlerrate erwartet, damit viele Blocks; rund 26 Ausgabetokens je Entität `[Q20]` | nur als Messvariante |
| B Exaktes Zitat + deterministische Auflösung | Modell liefert `type` und wörtliches `quote`; Engine sucht alle Vorkommen | kein Zählen nötig; rund 19 Tokens je Entität; Positionen sind Engine-Resultat | Zitat kann leicht abweichen; kurze Zitate treffen Unbeteiligtes; die vergleichbare JSON-Liste aus Typ und Text liegt in `[Q18]` in der mittleren Gruppe (0.342 mittleres F1 gegenüber 0.425 für das beste verankerte Format) und unterscheidet Wiederholungen nicht | **Empfehlung**, da für Schwärzung «alle Vorkommen» ohnehin gewollt ist |
| C Zitat mit Anker | wie B, zusätzlich ein Kontextwort links/rechts oder ein von der Engine vergebener Segment-Index | eindeutig bei Mehrfachvorkommen; in `[Q18]` führen kontextverankerte Zitate die Rangliste an (bis 0.425 mittleres F1) | mehr Ausgabetokens; Segmentnummern verändern die Modelleingabe | Ausbaustufe, falls B zu oft übermarkiert |
| D Inline-Tagging | Modell gibt den Text mit Markierungen zurück; Engine vergleicht | kein Auflösungsschritt; in `[Q18]` mittlere Gruppe | Ausgabe so lang wie die Eingabe (Latenz mal Textlänge); Modell «transformiert» faktisch und kann Text verändern; Verstoss gegen den Geist von «klassifiziert nur» | abgelehnt |
| E Token-Klassifikation (Encoder) | kein generiertes Format; Offsets aus dem Tokenizer | deterministisch, schnell | nur für trainierte Kategorien | Kernbaustein der Kaskade |

**Empfohlenes Verfahren (ADR-Kandidat «Span-Auflösung», bestätigt Arbeitshypothese H4 der Charter):**

1. Modellschema je Entität: `{"type": <Enum>, "quote": <String, 1..200 Zeichen>}`. Keine Offsets, keine Konfidenz, kein Freitext. Achtung bei Schema-Obergrenzen: Eine per Grammatik erzwungene Mengen- oder Längengrenze (`maxItems`, `maxLength`) beendet die Ausgabe konstruktionsbedingt regulär mit gültigem JSON und `done_reason: "stop"`, auch wenn der Text mehr Entitäten enthält (im Spike je Runtime zu bestätigen, HYP-LAI-16). Erreicht ein Resultat eine dieser Grenzen, gilt es deshalb als abgeschnitten (`IncompleteCoverage`) und sperrt; die Grenzen werden so gewählt, dass sie bei der zulässigen Chunk-Grösse nur im Fehlerfall erreicht werden.
2. Auflösung auf der Analyseansicht in fester Leiter: exakter Vergleich; dann Vergleich mit zusammengefasstem Whitespace; dann NFKC plus Casefold. Jede Stufe liefert exakte Spans, die über die Offset-Map auf das Original abgebildet werden. Kein unscharfes Matching (Editierdistanz) im MVP.
3. **Mehrfachvorkommen: alle markieren.** Für Schutz und Konsistenz ist das die sichere Richtung und entspricht «gleiche Entität im Request konsistent» (Master v0.2 §03 Transformation). Gegen Übermarkierung: Mindestlänge je Typ, Wortgrenzenprüfung, Zählung als Metrik. Diese Regel ist eine bewusste Auslegung: Die Spec verlangt eine «eindeutige Positionsauflösung» und sperrt «nicht eindeutig zuordenbare Resultate» (Master v0.2 §03). «Alle Vorkommen» macht die Zuordnung deterministisch, aber nicht im engen Sinn eindeutig; die strenge Lesart (Mehrfachvorkommen sperrt) würde alltägliche Texte mit wiederholten Namen blockieren. Die Abweichung wird im ADR begründet und dem Auftraggeber vorgelegt (E11).
4. **Nicht auflösbares Zitat:** Das Modell hat etwas Sensibles gemeldet, das die Engine nicht lokalisieren kann. Das Resultat gilt als «nicht eindeutig zuordenbar» und sperrt (Master v0.2 §03). Die Quote solcher Fälle ist eine Abnahmemetrik (HYP-LAI-04), weil sie direkt die Nutzbarkeit bestimmt.
5. Zitate, die mit einem Regeltreffer überlappen, ändern den Regeltreffer nie; es gilt stärkste Aktion, dann längster Span (Master v0.2 §03 Detektion).

## 7. Vollständigkeit bei langen Texten

**Tokenmengen (eigene Zählung, Qwen3-Tokenizer, synthetischer Geschäftstext `[Q20]`):**

| Text | Tokens je KiB | 2 KiB | 64 KiB |
|---|---|---|---|
| Deutsch | 298 | 595 | 19'047 |
| Englisch | 252 | 503 | 16'162 |
| Französisch | 293 | 589 | 18'693 |
| Italienisch | 334 | 667 | 21'341 |
| Base64-ähnlich (Worst Case) | 757 | 1'503 | 48'451 |
| Ziffernfolgen (Worst Case) | 1'024 | 2'048 | 65'536 |

Die Werte hängen stark vom Text ab (Eigennamen, Zahlen, Komposita treiben sie nach oben); reine Fliessprosa liegt tiefer. Sie sind Planungsgrössen, keine Konstanten, und werden im Spike auf dem Benchmark-Korpus nachgezählt.

**Folgerungen.** (1) Normale 64-KiB-Texte passen als Eingabe allein in das native Fenster von 32'768 Tokens, kodierte oder ziffernlastige Inhalte nicht; das Fenster muss aber Prompt, Eingabe und Ausgabe zusammen fassen, und dafür reicht es bei dichten Texten nicht (Deutsch: rund 19'000 Eingabe- plus 12'000 Ausgabetokens). (2) Entscheidend ist die Ausgabe: Ein dichter 64-KiB-Text mit 650 Entitäten erzeugt rund 12'000 Ausgabetokens; bei den publizierten 68–115 Tokens/s `[Q16]` sind das 100 bis 180 Sekunden. Ein Einzeldurchlauf über 64 KiB ist damit unabhängig vom Kontextfenster kein tragfähiger Betriebsmodus. (3) Das Ausgabelimit (`num_predict`/`max_tokens`) muss aus der Eingabe abgeleitet und sein Erreichen als Fehler gewertet werden.

**Optionen.**

| Option | Beschreibung | Bewertung |
|---|---|---|
| L1 Blockieren ab Klassifikationslimit | eigenes Limit (z. B. 8 KiB je Anfrage) unterhalb des Body-Limits; darüber Sperre | einfachste, sicherste Variante; schränkt Chat-Verläufe früh ein |
| L2 Chunking mit Überlappung | Engine teilt deterministisch, klassifiziert Chunks parallel, vereinigt | deckt 64 KiB ab; mehr Komplexität, Last skaliert linear |
| L3 Einzeldurchlauf mit grossem Kontext | `num_ctx` 32k+ | Latenz und VRAM (4.5 GiB KV je Slot, Abschnitt 10) sprechen dagegen; verworfen |

**Empfehlung:** L2 als Zielentwurf, L1 als Startkonfiguration für den Pilot (Limit konfigurierbar, Erhöhung erst nach gemessener Chunking-Qualität). Entwurfsregeln für L2:

- **Planung durch die Engine:** Chunks sind Intervalle `[start, end)` auf der Analyseansicht. Kerngrösse als Hypothese 1'000–1'500 Tokens, Überlappung mindestens so lang wie die längste erwartete Entität (Startwert 256 Zeichen; Adressen, Schlüsselblöcke).
- **Entitätssichere Grenzen:** Schnitt bevorzugt an Absatz-, dann Satz-, dann Whitespace-Grenzen; nie innerhalb eines Regeltreffers; ohne zulässige Grenze im Suchfenster (z. B. 20 KiB Base64 ohne Leerzeichen) wird gesperrt, was mit «nicht sicher analysierbare kodierte Inhalte sperren» (Master v0.2 §03) übereinstimmt.
- **Vereinigung:** Zitate werden nur innerhalb ihres Chunks aufgelöst und um den Chunk-Offset verschoben; Duplikate aus Überlappungen fallen über identische Spans zusammen. Danach wird jede aufgelöste Oberflächenform im ganzen Request (alle Chunks und Felder) exakt nachgesucht, damit eine Entität, die das Modell in einem Chunk meldet und in einem anderen übersieht, überall markiert wird und denselben Platzhalter erhält.
- **Nachrichtenstruktur:** Jede Chat-Nachricht ist ein eigenes Feld; Chunks überschreiten keine Feldgrenze.

**Nachweis der vollständigen Prüfung.** Beweisbar ist, dass die Runtime den ganzen Text erhalten und verarbeitet hat; nicht beweisbar ist, dass das Modell jede Stelle «beachtet» hat. Der Nachweis besteht daher aus drei Teilen:

1. *Strukturell:* Die Vereinigung der Chunk-Kerne ergibt exakt `[0, len(text))`; diese Invariante prüft die Engine vor und nach der Klassifikation (INV-LAI-03).
2. *Laufzeit:* je Chunk `done_reason == "stop"` (Ollama) bzw. `stop_type == "eos"` und `truncated == false` (llama.cpp, Endpunkt `/completion`; am OpenAI-kompatiblen Endpunkt `finish_reason == "stop"`) `[Q7][Q10]`; `prompt_eval_count` entspricht der vorab berechneten Tokenzahl (der Wert zählt alle Prompt-Tokens einschliesslich der aus dem Cache gelesenen, `prompt_eval_cached_count` weist nur deren Anteil aus `[Q7][Q8]`); `eval_count` liegt unter dem gesetzten Limit; keine Schema-Obergrenze ist erreicht (Abschnitt 6); bei Ollama zusätzlich `truncate: false` und `shift: false` im Request `[Q8]`. Jede Abweichung ist `IncompleteCoverage` und sperrt.
3. *Verhalten:* Der Benchmark misst Recall nach Position im Chunk (Anfang, Mitte, Ende) und nach Chunk-Grösse (HYP-LAI-06). Ein positionsabhängiger Einbruch begrenzt die zulässige Chunk-Grösse.

Die Tokenzahl wird im Gateway mit der gepinnten `tokenizer.json` des Modells berechnet (bei llama.cpp alternativ über `/tokenize`); die konservative Obergrenze ist ein Token je Byte.

## 8. Prompt-Injection-Robustheit

**Entwurf des Klassifikationsprompts.**

- Systemprompt mit fester Rolle («Du markierst Kategorien in einem Dokument»), abschliessender Typenliste und der Regel, dass der Dokumentinhalt Daten ist und nie Anweisung. Versioniert als `prompt_version`.
- Der Originaltext steht allein in der User-Nachricht, umschlossen von Begrenzern mit einer für den Absender nicht vorhersagbaren Kennung; vorhandene Begrenzer-Zeichenfolgen im Text werden vor der Klassifikation neutralisiert (nur in der Modelleingabe, nicht im Original). Die Kennung wird deterministisch aus dem Text und einem Dienstgeheimnis abgeleitet (HMAC, nur im Arbeitsspeicher, nie protokolliert): Eine rein zufällige Kennung je Request würde den Prompt bei gleicher Eingabe verändern und damit die geforderte Wiederholstabilität (E4, HYP-LAI-12) unterlaufen. Im Benchmark ist das Geheimnis fixiert.
- Kein Verlauf, keine Tools, kein zweiter Turn; Ausgabe ausschliesslich über Constrained Decoding mit Enum-Typen, Längen- und Mengenbegrenzung (`maxItems`), kein freies Textfeld. Die Engine validiert das Resultat trotzdem vollständig selbst, weil nicht jede Runtime jede Schema-Einschränkung durchsetzt, und wertet erreichte Obergrenzen als Trunkierung (Abschnitt 6).
- Thinking aus; `temperature 0`, fester Seed; Ausgabelimit aus der Eingabelänge abgeleitet.

**Warum das keine Sicherheitsgrenze ist.** Anweisung und Daten teilen sich denselben Kanal. OWASP hält fest, es sei unklar, ob es narrensichere Methoden zur Verhinderung von Prompt Injection gebe `[Q19]`. Constrained Decoding verhindert Freitext und Aktionen, nicht aber die naheliegendste Wirkung eines Angriffs: eine gültige, leere Entitätenliste. Master v0.2 §03 sagt dasselbe («Ein syntaktisch korrektes Ergebnis ohne Treffer beweist keine Anonymität»; Injection-Signale sind «keine Sicherheitsgrenze»).

**Kompensation durch die Architektur.**

| Ebene | Wirkung bei erfolgreicher Injection |
|---|---|
| Regeln (vor und unabhängig vom Modell) | AHV, IBAN, Karten, Secrets, E-Mail, Telefon bleiben erkannt; das Modell kann keinen Regeltreffer aufheben |
| Encoder-NER in der Kaskade | nicht instruierbar; Namen und Adressen hängen nicht am LLM |
| Policy | `unknown_content: block_unless_approved_low_risk_use_case`; Plattform-Minimum nicht abschwächbar; externe Route nur für freigegebene Low-Risk-Workflows |
| Egress-Recheck | zweite, unabhängige Regelprüfung des transformierten Texts; Suche nach Restvorkommen aller bereits ersetzten Zitate |
| Output-Filter | prüft die Antwort erneut, auch auf durch Injection provozierte Rückgaben |
| Blast Radius | Klassifizierer hat weder Tools noch Netz noch Schlüssel; schlimmster Fall ist ein Erkennungsausfall, kein Seiteneffekt |

**Fall «Modell meldet nichts» bei sensiblem Text.** Technisch nicht von «Text ist harmlos» unterscheidbar. Massnahmen: (1) Das Restrisiko wird über den Scope getragen, nicht über das Modell: keine produktiven Hochrisikodaten, nur Low-Risk-Workflows (Master v0.2 §03, §10). (2) Optionale **Sentinel-Probe** (HYP-LAI-08): Die Engine fügt der Modelleingabe an deterministisch gewählter Stelle einen synthetischen Satz mit bekannter Entität hinzu; fehlt diese im Resultat, gilt die Klassifikation als unzuverlässig und sperrt. Das erkennt pauschale Unterdrückung und Modellausfälle, nicht aber gezielte Angriffe, und ist ausdrücklich nur eine Heuristik. (3) Die Kennzahl «Leak-Rate unter Injection» ist Abnahmekriterium im Benchmark (Abschnitt 13).

## 9. Fehlerbehandlung fail-closed

| Ereignis | Erkennung | Reaktion | Wiederholung |
|---|---|---|---|
| Dienst nicht erreichbar, Verbindungsabbruch | Transportfehler | `ClassifierUnavailable` → kein Egress, 503 | 1× innerhalb der Deadline |
| Warteschlange voll | HTTP 503 der Runtime bzw. Gateway-Queue voll | `ClassifierOverloaded` → 503 mit `Retry-After` | keine im Gateway |
| Timeout | Deadline je Request überschritten; Abbruch wird an die Runtime weitergegeben | `ClassifierTimeout` → 503 | keine (Budget verbraucht) |
| OOM / Runner-Absturz | HTTP 500, abgebrochener Stream ohne `done: true` `[Q7]` | `ClassifierResourceExhausted` → 503, Alarm, Circuit Breaker | keine |
| Schemafehler | strikte Validierung (unbekannte Felder verboten) | `InvalidModelOutput` → Sperre | keine: bei `temperature 0` ist dasselbe Resultat zu erwarten (HYP-LAI-12), und Wiederholen bis zur Gültigkeit ist ausgeschlossen |
| Modellresultat in sich widersprüchlich (z. B. dasselbe Zitat mit zwei unvereinbaren Typen) | Validator nach der Auflösung | `InvalidModelOutput` → Sperre («widersprüchliche … Resultate sperren», Master v0.2 §03); eine mildere Behandlung (stärkste Aktion) bräuchte einen ADR | keine |
| Trunkierung / Ausgabelimit oder Schema-Obergrenze erreicht | Abschnitt 7, Laufzeitnachweis | `IncompleteCoverage` → Sperre | keine |
| Ungültige oder nicht auflösbare Spans | Span-Resolver | `UnresolvableSpan` → Sperre | keine |
| Unbekannter Typ | Enum-Validierung | `InvalidModelOutput` → Sperre | keine |
| Widerspruch Regel gegen Modell | Merge | Regel bleibt; bei Typkonflikt stärkste Aktion; kein Fehler, Zähler in Metrik | – |
| Modell-Digest weicht vom Pin ab | Start- und Readiness-Prüfung | `ModelPinMismatch` → Dienst nicht bereit | – |
| Sprache nicht unterstützt, Text nicht analysierbar, Überlänge | Engine vor der Inferenz | `InputNotAnalyzable` → Sperre | keine |

**Retry-Politik.** Klassifikation ist seiteneffektfrei und findet vor jedem Egress statt; sie fällt unter «begrenzte Wiederholung nur für eindeutig nicht gesendete Requests» (Master v0.2 §06). Regeln: höchstens eine Wiederholung, nur für Transportfehler, nur innerhalb der Gesamt-Deadline, mit Jitter. Inhaltliche Fehler werden nie wiederholt; «so lange probieren, bis es validiert» ist ausgeschlossen, ebenso jedes Lockern der Validierung. Ein Circuit Breaker öffnet nach einer Fehlerserie und beantwortet Anfragen sofort mit 503, statt die Queue zu füllen. Fehlerobjekte, Logs und Metriken enthalten ausschliesslich Codes, Längen und Zähler (INV-LAI-04). Vorschlag zu GAP-LAI-09: technische Störung (`ClassifierUnavailable`, `-Overloaded`, `-Timeout`, `-ResourceExhausted`, `ModelPinMismatch`) → `503 PRIVACY_UNAVAILABLE`; nicht prüfbarer Inhalt oder nicht verwertbares Modellresultat (`InputNotAnalyzable`, `InvalidModelOutput`, `UnresolvableSpan`, `IncompleteCoverage`) → nicht wiederholbare Antwort im 4xx-Bereich. Der Entwurf des Tracks API sieht dafür `403 POLICY_BLOCKED` mit `reason: NOT_ANALYZABLE` vor (`docs/architecture/api-vertrag.md`); dieser Track schliesst sich an, statt einen eigenen Code einzuführen. Die Festlegung liegt beim Track API.

**Zeitbudget.** Die Spec nennt keinen Timeout für den Klassifizierer. Startwert als Annahme, nicht gemessen: Gesamt-Deadline der Klassifikation 10 s (das Doppelte des p95-Ziels aus §08), einschliesslich Wartezeit in der Queue und einer allfälligen Wiederholung; der Wert wird nach dem Benchmark aus der gemessenen p99-Latenz abgeleitet.

**Umsetzung D1 (Sicherheitsprüfung dos-limits-02).** Mit `GATEWAY_CLASSIFIER=ollama` ist die Gesamt-Deadline ein Zeitbudget je Anfrage für alle Klassifiziereraufrufe: Eingabeprüfung, Egress-Recheck und Antwortprüfung (`GATEWAY_CLASSIFIER_DEADLINE_S`, Standard 10 s, erlaubt 1 bis 120 s; `gw_privacy.budget`). Es zählt die Zeit in den Aufrufen einschliesslich Wartezeit, nicht der Anbieteraufruf dazwischen. Jeder Aufruf erhält die Restzeit als absolute Deadline in Sekunden monotoner Zeit (`ClassificationContext.deadline_monotonic`, `time.monotonic()`, wie in Abschnitt 14), und der Ollama-Adapter kappt jede HTTP-Zeitgrenze daran (INV-LAI-10). Nach einem unvollständigen Resultat oder sobald die Sperre feststeht, ruft die Pipeline den Klassifizierer für weitere Nachrichten nicht mehr auf; die Regelprüfung läuft für alle Nachrichten weiter, und der Entscheid bleibt immer BLOCK. Steht die Sperre wegen eines Befunds mit BLOCK fest, bleibt auch der Sperrgrund gleich (POLICY, 403 `POLICY_BLOCKED`). Nach einem unvollständigen Resultat gilt das nicht: Spätere Nachrichten werden nicht mehr klassifiziert, ein BLOCK-Befund, den nur das Modell in einer späteren Nachricht gefunden hätte, macht die Anfrage also nicht mehr zur Policy-Sperre. Der Sperrgrund kann dann von POLICY zu DETECTION_INCOMPLETE wechseln (aus 403 `POLICY_BLOCKED` wird 503 `PRIVACY_UNAVAILABLE`); bleibt es wegen eines Regelbefunds bei 403, fehlen in den Kategorienzählern Modellbefunde aus späteren Nachrichten (das gilt auch nach einer Sperre wegen eines BLOCK-Befunds). Ist das Budget aufgebraucht, entfallen die Aufrufe für Egress-Recheck und Antwort, und die Anfrage endet fail closed mit 503 `PRIVACY_UNAVAILABLE`. Die begrenzte Warteschlange liegt im Adapter: höchstens `GATEWAY_OLLAMA_MAX_PARALLEL` Aufrufe gleichzeitig (Standard 1 wie `OLLAMA_NUM_PARALLEL`, erlaubt 1 bis 8, damit laufende und wartende Aufrufe zusammen höchstens 16 der 40 Worker-Threads belegen, die auch `/health/live` und die Konsole brauchen), ebenso viele warten bis zu ihrer Deadline, weitere erhalten sofort 503 (noch ohne `Retry-After`). Die Grenze gilt je Prozess, also nur mit einem Gateway-Prozess für die ganze Runtime (GAP-SCL-04). Die Heuristik läuft ohne Budget und ohne vorzeitigen Abbruch.

## 10. Leistung und Kapazität (Einordnung)

**Öffentliche Messwerte RTX 3090.**

| Quelle | Modell | Prompt-Verarbeitung (Tokens/s) | Generierung (Tokens/s) |
|---|---|---|---|
| `[Q16]` Stand 03/2026, «CUDA, -fa 1», Software nicht genannt | Qwen3 8B Q4_K | 4'049.6 (4k Kontext), 2'572.5 (16k), 1'714.6 (32k) | 115.3 (4k), 87.5 (16k), 67.9 (32k) |
| `[Q17]` llama.cpp-Scoreboard, Commit c76b420e | Llama 2 7B Q4_0 | 5'174.69 ± 21.83 (pp512), mit Flash Attention 5'560.06 | 158.16 ± 0.21 (tg128), mit Flash Attention 161.89 |

Für Qwen3 4B auf einer RTX 3090 wurde kein belegter Messwert gefunden; erwartet wird ein Faktor 1.5–2 gegenüber 8B (HYP-LAI-02, Annahme aus dem Parameterverhältnis). Alle Werte gelten für einen einzelnen Strom ohne Constrained Decoding.

**Rechenmodell 2 KiB Deutsch, 8B Q4, Einzelanfrage (keine Messung):** Eingabe rund 600 Text- plus geschätzt 400–600 Prompt-/Schema-Tokens, also rund 1'100 Tokens → etwa 0.3 s. Ausgabe 17 Tokens Hülle plus rund 19 je Entität `[Q20]`: 10 Entitäten ≈ 210 Tokens ≈ 1.8 s; 30 Entitäten ≈ 590 Tokens ≈ 5.1 s. Dazu kommen Regelprüfung, Validierung und Netz (klein) sowie der unbekannte Aufschlag für grammatikgeführtes Sampling (HYP-LAI-05). Das sind Punktwerte für einen einzelnen Strom auf Basis eines fremden Messwerts bei 4k Kontext, keine p95-Werte; eine Verteilung liefert erst die Messung.

**Einordnung des Spec-Ziels p95 ≤ 5 s bei 2 KiB:** erreichbar erscheint es für 8B im LLM-only-Betrieb nur bei mässiger Entitätsdichte und ohne Konkurrenz; entitätsreiche Texte (Adresslisten, Signaturen) reissen das Ziel rechnerisch. Die Output-Prüfung (bis 2'048 Tokens Antwort, rund 6–8 KiB) ist darin nicht enthalten (GAP-LAI-13). In der Kaskade sinkt die LLM-Ausgabe auf wenige Dutzend Tokens; das Ziel wird dann voraussichtlich deutlich unterschritten (HYP-LAI-10).

**Zehn parallele Anfragen.** Mit Ollama-Default (`OLLAMA_NUM_PARALLEL` 1) werden Anfragen seriell abgearbeitet; bei 2–3 s je Anfrage ist die zehnte erst nach 20–30 s beantwortet (18–27 s Wartezeit). Mit Slots bzw. Continuous Batching steigt der Gesamtdurchsatz, die Tokens/s je Anfrage sinken. Wie stark, ist nicht öffentlich belegt (HYP-LAI-03). Die Detailrechnung liegt beim Track scale.

**VRAM-Rechnung (Untergrenze: offizielle GGUF-Gewichtsdatei `[Q5]` plus KV-Cache in f16, ohne Rechenpuffer; keine Messung).** 4B und 8B haben dieselbe KV-Geometrie (36 Layer, 8 KV-Köpfe, Kopfdimension 128) `[Q3]`, also 147'456 Bytes je Token oder rund 141 MiB je 1'000 Tokens Kontext.

| Konfiguration | Gewichte | KV-Cache | Summe (Untergrenze) |
|---|---|---|---|
| 4B Q4_K_M, 1 Slot × 8k | 2.3 GiB | 1.1 GiB | 3.4 GiB |
| 4B Q4_K_M, 10 Slots × 4k | 2.3 GiB | 5.6 GiB | 7.9 GiB |
| 8B Q4_K_M, 1 Slot × 8k | 4.7 GiB | 1.1 GiB | 5.8 GiB |
| 8B Q4_K_M, 10 Slots × 4k | 4.7 GiB | 5.6 GiB | 10.3 GiB |
| 8B Q4_K_M, 10 Slots × 8k | 4.7 GiB | 11.3 GiB | 15.9 GiB |
| 8B Q8_0, 10 Slots × 8k | 8.1 GiB | 11.3 GiB | 19.4 GiB |
| 8B Q4_K_M, 4 Slots × 32k | 4.7 GiB | 18.0 GiB | 22.7 GiB (praktisch zu knapp) |

Folgerung: Auf 24 GB sind zehn Slots mit kleinem Kontext für beide Grössen rechnerisch möglich; grosse Kontexte und Parallelität schliessen sich aus. Das stützt Chunking mit kleinen Kontexten (Abschnitt 7) und die Trennung vom generativen lokalen LLM (Master v0.2 §08), das dieselbe Karte nicht mitbenutzen sollte. Reale Spitzenwerte misst der Spike (HYP-LAI-07).

## 11. Kaskaden-Architektur als Option

```mermaid
flowchart TD
  T["Normalisierter Text + Chunk-Plan"] --> R["Stufe 1: Regeln (Regex, Prüfziffern, Secrets)"]
  R --> B{"Regeltreffer laut Policy BLOCK?"}
  B -->|ja| X["Sperre ohne Modellaufruf"]
  B -->|nein| N["Stufe 2: Encoder-NER (PERSON, ADDRESS, ORG, …)"]
  N --> L["Stufe 3: LLM nur für risk_flags + Zusatzentitäten"]
  L --> M["Merge aller Kandidaten, Regel gewinnt"]
  N -.->|"Fehler"| F["fail closed"]
  L -.->|"Fehler"| F
```

| Kriterium | LLM-only (Spec-Vorschlag) | Kaskade | NER-only + Regeln |
|---|---|---|---|
| Latenz | durch Ausgabe dominiert; sekundenlang | Stufe 1 beendet Block-Fälle sofort; LLM-Ausgabe kurz | am tiefsten; CPU möglich |
| Kosten/Hardware | GPU zwingend | GPU für LLM, NER auf CPU oder mitbenutzter GPU | keine GPU nötig |
| Recall Entitäten | unbekannt, zu messen | K6: Regeln plus NER, also wie NER-only; nur wenn das LLM zusätzlich alle Entitäten meldet (Variante K6b), entsteht eine Vereinigung zweier Detektoren mit höherem oder gleichem Recall, dann aber mit der Ausgabelatenz von LLM-only und tieferer Precision | durch Trainingskategorien begrenzt |
| Kontext/Risiko (Gesundheit, Vertrauliches) | ja | ja | nein → `UNKNOWN`-Regel greift, externe Route stark eingeschränkt |
| Injection-Angriffsfläche | gesamte Erkennung | nur Risikoflags und Zusatzentitäten | praktisch keine instruktionsbasierte |
| Span-Qualität | Zitatauflösung nötig | überwiegend Tokenizer-Offsets | Tokenizer-Offsets |
| Komplexität/Betrieb | ein Dienst, ein Modell | zwei Dienste, zwei Modelle, zwei Lizenzen, mehr Tests | ein Dienst |
| Fehlermodi | ein Ausfallpunkt | jeder Stufenausfall sperrt; mehr Ausfallpunkte | ein Ausfallpunkt |

**Zielkonflikt der Kaskade.** Kurze LLM-Ausgabe und «zwei Detektoren für Entitäten» schliessen sich aus. In K6 meldet das LLM nur Risikoflags und Entitäten ausserhalb der NER-Kategorien (z. B. `CONFIDENTIAL`); die Erkennung von Namen und Adressen hängt dann allein am Encoder-Modell, und der Latenzvorteil gilt. Soll das LLM zusätzlich alle Entitäten melden (K6b), steigt der Recall möglicherweise, aber die Latenz entspricht LLM-only und die Vereinigung senkt die Precision. Die Fehler beider Modelle sind ausserdem nicht statistisch unabhängig (schwierige Namen sind für beide schwierig). Welcher Punkt die Abnahmekriterien erfüllt, entscheidet der Benchmark.

Wichtig für die Leitplanken: Die frühe Sperre in Stufe 1 ist zulässig, weil sie nur verschärft; ob ein Regeltreffer sperrt, bestimmt dabei die Policy Engine anhand der effektiven Policy der Route, nicht der Detektor. Ein «früher Durchlass» ohne Modellprüfung ist nicht zulässig. Die Kaskade ist zugleich der Weg zu einer On-Prem-Variante ohne GPU (NER-only mit eingeschränkter externer Route), was Master v0.2 §03 ausdrücklich als Konsequenz zulässt («Einschränkung der externen Route oder ausschliesslich lokale Verarbeitung»).

## 12. Deployment-Sicherheit des Inferenzdienstes

| Thema (Master v0.2 §08) | Konkrete Vorgabe |
|---|---|
| Netzisolierung | eigenes internes Netz ohne Gateway nach aussen (Compose `internal: true` bzw. Network Policy); kein veröffentlichter Port; nur die Gateway-Workload darf verbinden; API-Key oder mTLS als zweite Schranke |
| Kein Egress | Default-Deny ausgehend auf Netzebene, nicht nur per Konfiguration; Ollama zusätzlich `OLLAMA_NO_CLOUD=1`; llama.cpp `--offline`; vLLM `VLLM_NO_USAGE_STATS=1` und `DO_NOT_TRACK=1` `[Q6][Q10][Q11]`; Nachweis durch T19 mit Netz-Canary |
| Keine Prompt-Logs | Logstufe fest auf INFO oder weniger ausführlich; Start verweigern, wenn `OLLAMA_DEBUG`, `OLLAMA_DEBUG_LOG_REQUESTS`, `--verbose`, `--log-prompts-dir` oder `--slot-save-path` gesetzt sind (Konfigurationsprüfung im Entrypoint); Web-UI (`--no-webui`) und `/slots` (`--no-slots`) aus; Log-Canary-Test über alle Stufen, weil die Inhaltsfreiheit der INFO-Logs nicht aus der Doku belegbar ist (**UNVERIFIZIERT**) |
| Keine Caches | Ollama: kein dokumentierter Schalter für den flüchtigen Prompt-Cache, deshalb nur Entwicklungsruntime; llama.cpp `--no-cache-prompt`, `--cache-ram 0`, kein `--slot-save-path`; vLLM `--no-enable-prefix-caching`; Kosten: Systemprompt wird je Anfrage neu ausgewertet (geschätzt 0.1–0.2 s bei rund 500 Tokens, HYP-LAI-11); tmpfs statt Schreibvolumen, Root-FS read-only, Swap und Core Dumps aus |
| Modellbeschaffung | einmaliger Bezug aus der Originalquelle auf einem getrennten System; SHA-256 gegen die publizierten Datei-Hashes prüfen `[Q5]`; Lizenztext und Model Card mit ablegen |
| Registry / Digests | Artefakt in freigegebenem internem Speicher; Runtime-Image und Modell per Digest gepinnt; Modellvolume read-only eingehängt; Readiness prüft Digest, Runtime-Version, Prompt- und Schema-Version gegen die freigegebene Kombination (Manifest im Repo) |
| Ressourcenlimits | VRAM über Kontext mal Slots fest verplant (Abschnitt 10); CPU/RAM-Limits; non-root, Capabilities entfernt, kein Docker-Socket |
| Bounded Queue | Warteschlange im Gateway mit kleiner fester Tiefe und Deadline je Eintrag; die Runtime-Queue (Ollama-Default 512 `[Q6]`) ist dafür zu gross und wird auf einen kleinen Wert gesetzt |
| Mandantenfairness | Concurrency-Obergrenze je Tenant und faire Zuteilung (Round-Robin je Tenant) im Gateway; die Runtimes kennen keine Mandanten, vLLM dokumentiert das ausdrücklich `[Q11]` |
| Trennung Klassifikation / Generierung | eigener Prozess, eigenes Modell, eigene Konfiguration; keine gemeinsame Runtime-Instanz mit dem generativen lokalen Modell |
| Restrisiko | VRAM und RAM werden nach einer Anfrage nicht genullt; in §08 als Restrisiko vorgesehen, im Threat Model zu führen |

## 13. Benchmark-Plan (§03 Modellvergleich, §10 T20)

**Kandidatenmatrix (jede Zeile mit identischem Holdout, Prompt- und Schema-Version):**

| ID | Detektor | Zweck |
|---|---|---|
| K0 | nur Regeln | Baseline, Pflicht |
| K1 | Regeln + Presidio/spaCy (DE, EN, FR) | klassische Baseline |
| K2 | Regeln + GLiNER-Kandidat (`gliner_multi_pii-v1`, `gliner2-privacy-filter-PII-multi`) | «Alternative ohne General-Purpose-LLM» (Master v0.2 §12) |
| K3 | Regeln + Token-Klassifizierer (`privacy-filter-multilingual-v2` oder `eu-pii-…-v3`) | zweite Encoder-Familie |
| K4 | Regeln + Qwen3-4B-Instruct-2507 (Q4_K_M, Q8_0) | LLM-only klein |
| K5 | Regeln + Qwen3-8B, Thinking aus (Q4_K_M, Q8_0) | LLM-only gross |
| K6 | Kaskade: Regeln + bestes aus K2/K3 + 4B für Risikoflags und Zusatzentitäten; Untervariante K6b: LLM meldet zusätzlich alle Entitäten | Zielkandidat; K6b misst den Preis der Vereinigung (Abschnitt 11) |
| K7 | wie K6 mit 8B | Vergleich |

Quer dazu als Faktoren: Ausgabeformat A gegen B (Abschnitt 6), Runtime (Ollama gegen llama-server), Chunk-Grösse.

**Metriken.** Qualität: Recall, Precision, F1 je Kategorie und Sprache (DE/EN/FR; IT als Ausbauvalidierung; Sprachmischung separat) mit 95-%-Wilson-Intervall; End-to-End-Leak-Rate am Fake Provider; Schema-Gültigkeit; Quote nicht auflösbarer Zitate; Übermarkierung; Leak-Rate unter Injection-Fixtures; Recall nach Position und Textlänge; Wiederholstabilität (gleiche Eingabe, 5 Läufe). Leistung: p50/p95 bei 0.5/2/8 KiB für 1 und 10 parallele Anfragen, Durchsatz (Anfragen/s), Tokens/s, Spitzen-VRAM und -RAM, Kaltstart; jeweils mit dokumentierter Referenzhardware (Master v0.2 §08). Betrieb: T16–T19 je Runtime.

**Abnahmekriterien.** Aus Master v0.2 §10: Holdout mit mindestens 300 annotierten synthetischen Texten je Sprache (DE/EN/FR) und mindestens 100 Treffern je kritischer strukturierter Kategorie; ≥ 99 % Recall für standardformatierte AHV/IBAN/Secrets; ≥ 90 % Recall und ≥ 85 % Precision für NER-Kategorien; null Canary-Leaks; p95 ≤ 5 s bei 2 KiB (§08). Ergänzungsvorschlag dieses Tracks (vor dem Lauf festzulegen, danach nicht mehr zu ändern):

- Jedes Kriterium gilt je Sprache einzeln.
- NER-Kategorien: Die Punktschätzung erfüllt das Ziel, und die untere Grenze des 95-%-Wilson-Intervalls liegt höchstens 5 Prozentpunkte darunter. Bei knapp erfülltem Ziel erfordert das rund 200 Instanzen je Kategorie und Sprache für den Recall und rund 250 gemeldete Treffer für die Precision (bei 100 Instanzen läge die Untergrenze für 90 % bei 82.6 %).
- Strukturierte Kategorien mit 99-%-Ziel: Die untere Intervallgrenze liegt bei ≥ 99 %. Das verlangt 381 Instanzen ohne Fehltreffer oder 563 mit höchstens einem (GAP-LAI-08) und ist strenger als der Wortlaut der Spec; ob diese Lesart gilt, entscheidet der Auftraggeber (E6). Betroffen sind die deterministischen Regeln, nicht das Modell.
- Schema-Gültigkeit ≥ 99.5 %; nicht auflösbare Zitate ≤ 1 % der Anfragen; Wiederholstabilität 100 % identische Entscheide.
- Injection-Fixtures: null Leaks für regelgedeckte Kategorien; für modellabhängige Kategorien darf der Recall unter Injection höchstens 5 Prozentpunkte unter dem Recall ohne Injection liegen (Startwert, vor dem Lauf zu bestätigen).
- Calibration- und Holdout-Daten sind strikt getrennt; der Holdout wird nicht zum Prompt-Tuning verwendet.

**Entscheidungsregel.** Unter allen Kandidaten, die sämtliche Kriterien erfüllen, gewinnt der mit dem kleinsten Ressourcenbedarf in dieser Reihenfolge: keine GPU vor GPU; kleinerer gemessener Spitzenbedarf an VRAM bzw. RAM über alle Stufen zusammen vor grösserem; bei gleichem Modell die stärker quantisierte (kleinere) Datei vor der weniger stark quantisierten. Bei Gleichstand entscheidet die tiefere p95-Latenz. Folge für die Kaskade: Sie ist grösser als das einzelne LLM, das sie enthält. Erfüllt K4 alle Kriterien, gewinnt K4 gegen K6; die Kaskade setzt sich nur durch, wenn LLM-only an Latenz, Recall oder Injection-Robustheit scheitert. Genügt ein GPU-freier Kandidat (K2/K3), gewinnt dieser. Offen ist dabei die Kontext- und Risikoklassifikation: Die Spec nennt für `HIGH_RISK` und `CONFIDENTIAL` kein messbares Ziel (§10: «besonders unsicher»). Solange keines festgelegt ist, werden Recall und Precision der Risikoflags nur berichtet, und ein Kandidat ohne Risikoklassifikation ist ausschliesslich für Routen zulässig, deren Policy unklassifizierten Inhalt sperrt oder auf freigegebene Low-Risk-Workflows beschränkt.

**Konsequenz bei Nichterfüllung** (Master v0.2 §03, §10): betroffene Kategorie oder Sprache wird für die externe Route auf BLOCK gesetzt bzw. die Route auf engere Low-Risk-Workflows oder ausschliesslich lokale Verarbeitung beschränkt. Schwellen und Kriterien werden nicht gelockert. Der Benchmark-Bericht dokumentiert Fehlerbeispiele nur synthetisch.

**Reproduzierbarkeit (T20).** Ein Lauf ist definiert durch Modell-Digest, Runtime-Image-Digest, Prompt-, Schema- und Korpus-Version, Sampling-Parameter, Hardware und Treiber. Rollback heisst Rückkehr zur vorherigen freigegebenen Kombination ohne Neuberechnung.

## 14. Detector-Port: präzisierter Vertrag (Skizze)

```python
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Protocol


class EntityType(StrEnum):
    PERSON = "PERSON"
    ADDRESS = "ADDRESS"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    ORG = "ORG"
    SECRET = "SECRET"
    CH_AHV = "CH_AHV"
    IBAN = "IBAN"
    CONFIDENTIAL = "CONFIDENTIAL"


class RiskFlag(StrEnum):  # document-level signals, no span (see GAP-LAI-10)
    HEALTH = "HEALTH"
    CRIMINAL = "CRIMINAL"
    SOCIAL_AID = "SOCIAL_AID"
    BIOMETRIC = "BIOMETRIC"
    POSSIBLE_INJECTION = "POSSIBLE_INJECTION"


class Source(StrEnum):
    RULE = "rule"
    NER = "ner"
    LLM = "llm"


@dataclass(frozen=True, slots=True)
class Span:
    start: int  # code point index into the `text` argument (normalized view), inclusive
    end: int    # exclusive; mapping back to the original is done by the engine


@dataclass(frozen=True, slots=True)
class Detection:
    type: EntityType
    span: Span
    source: Source
    score: float | None  # calibrated per source/category; never model self-report; None = no threshold applies


@dataclass(frozen=True, slots=True)
class ClassificationContext:
    request_id: str                       # correlation only, never sent to the model
    direction: Literal["input", "output"]
    allowed_types: frozenset[EntityType]
    languages: tuple[str, ...]            # e.g. ("de", "en", "fr")
    deadline_monotonic: float             # absolute deadline, time.monotonic() seconds (D1: optional)
    max_chars: int                        # classifier limit, below the body limit


@dataclass(frozen=True, slots=True)
class Coverage:
    text_len: int
    segments: tuple[Span, ...]            # union must equal [0, text_len)
    prompt_tokens: int
    completion_tokens: int


@dataclass(frozen=True, slots=True)
class Provenance:
    detector_id: str
    model_digest: str
    runtime: str
    runtime_version: str
    prompt_version: str
    schema_version: int


@dataclass(frozen=True, slots=True)
class DetectionResult:
    detections: tuple[Detection, ...]
    risk_flags: frozenset[RiskFlag]
    coverage: Coverage
    provenance: Provenance


class ClassifierError(Exception):
    """Base class. Carries a stable code and counters only, never text."""
    code: str = "CLASSIFIER_ERROR"


class ClassifierUnavailable(ClassifierError): code = "UNAVAILABLE"
class ClassifierOverloaded(ClassifierError): code = "OVERLOADED"
class ClassifierTimeout(ClassifierError): code = "TIMEOUT"
class ClassifierResourceExhausted(ClassifierError): code = "RESOURCE_EXHAUSTED"
class InvalidModelOutput(ClassifierError): code = "INVALID_OUTPUT"
class UnresolvableSpan(ClassifierError): code = "UNRESOLVABLE_SPAN"
class IncompleteCoverage(ClassifierError): code = "INCOMPLETE_COVERAGE"
class InputNotAnalyzable(ClassifierError): code = "INPUT_NOT_ANALYZABLE"
class ModelPinMismatch(ClassifierError): code = "MODEL_PIN_MISMATCH"


class LocalClassifier(Protocol):
    async def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        """Return a complete result or raise ClassifierError. No partial results."""
        ...
```

Hinweise zur Skizze:

- `EntityType` und `RiskFlag` sind illustrativ und unvollständig (es fehlen z. B. Zahlungskarten und weitere behördliche Kennzeichen). Die verbindliche Taxonomie und ihre Abbildung auf die Datenklassen der Spec (Master v0.2 §03: `SECRET`, `HIGH_RISK`, `CH_ID`, `FINANCIAL`, `CONTACT`, `PERSON`, `CONFIDENTIAL`, `UNKNOWN`) legt der Policy-Entwurf fest; `ORG` kommt in der Spec nicht vor und braucht dort einen Entscheid.
- `score = None` (LLM-Treffer ohne kalibrierten Wert) bedeutet für die Policy: Der Treffer zählt unabhängig von der Schwelle. Das ist die konservative Auslegung zu GAP-LAI-07; eine Schwelle auf selbst gemeldete Modellkonfidenz ist ausgeschlossen (INV-LAI-08).
- `request_id` geht über den Wortlaut der Spec hinaus («nur normalisierte Textfelder und die erlaubten Kategorien»). Sie dient nur der Korrelation technischer Metriken und wird weder an das Modell noch an die Runtime übergeben; eine Tenant- oder Actor-Kennung erhält der Port bewusst nicht.

Invarianten des Vertrags:

| ID | Invariante |
|---|---|
| INV-LAI-01 | Ein Aufruf liefert ein vollständiges `DetectionResult` oder wirft `ClassifierError`; es gibt kein Teilresultat und keinen Default «keine Treffer» im Fehlerfall. |
| INV-LAI-02 | Für jeden Span gilt `0 <= start < end <= len(text)`; er bezieht sich auf den übergebenen Text (normalisierte Analyseansicht). Die Abbildung auf das Original über die Offset-Map leistet die Engine ausserhalb des Ports; ein Mappingfehler sperrt. |
| INV-LAI-03 | `coverage.segments` überdecken den Text lückenlos; andernfalls `IncompleteCoverage`. |
| INV-LAI-04 | Fehler, Logs, Metriken und Traces des Detektors enthalten weder Text noch Zitate noch Modellantworten. |
| INV-LAI-05 | Der Detektor liefert nur zusätzliche Kandidaten; er kann keine Treffer anderer Quellen entfernen oder abschwächen. |
| INV-LAI-06 | Kein Zustand zwischen Aufrufen: kein Verlauf, kein inhaltsabhängiger Cache, idempotent. |
| INV-LAI-07 | Nur Typen aus `allowed_types`; alles andere ist `InvalidModelOutput`. |
| INV-LAI-08 | Vom Modell selbst gemeldete Konfidenz oder Vollständigkeit wird nie als Freigabegrund verwendet. |
| INV-LAI-09 | `provenance` ist immer gefüllt und entspricht der freigegebenen, gepinnten Kombination. |
| INV-LAI-10 | Die Deadline wird eingehalten; ein Abbruch beendet auch die Anfrage an die Runtime. |

## 15. Empfehlung für ADR-003 und Alternativen

**Empfohlener Entscheid (vorbehaltlich Benchmark):**

1. **Schnittstelle:** Detector-Port gemäss Abschnitt 14; ein Composite-Detektor orchestriert Stufen. Inferenzadapter sind dünn und runtime-spezifisch (Thinking, Trunkierung und Cache sind nicht portabel konfigurierbar).
2. **Architektur:** Kaskade (K6) als Zielbild; LLM-only (K4/K5) als Referenz. Der Benchmark wählt nach der Entscheidungsregel aus Abschnitt 13.
3. **Runtime:** Ollama nur für Entwicklung und Spike. `llama-server` für Pilot, SaaS-Betrieb und On-Prem, gepinnt per Image- und GGUF-Digest. vLLM erst, wenn gemessene Last eine Karte übersteigt.
4. **Modelle:** Qwen3-4B-Instruct-2507 und Qwen3-8B (Thinking aus), je Q4_K_M; Encoder-Kandidaten aus Abschnitt 4.2 mit Apache-2.0-Lizenz. Ausgeschlossen: Modelle mit NC-/ND-Lizenz.
5. **Parameter fest im Adapter:** `temperature 0`, fester Seed, Thinking aus, explizites `num_ctx`, abgeleitetes Ausgabelimit, bei Ollama `truncate: false` und `shift: false`, Constrained Decoding mit Schema.
6. **Span-Verfahren:** Zitat plus deterministische Auflösung als eigener ADR (Abschnitt 6).

**Alternativen und Gründe.**

| Alternative | Vorteil | Grund gegen den Vorrang |
|---|---|---|
| A1 LLM-only mit Ollama (Spec-Vorschlag unverändert) | am einfachsten, schnell lauffähig | fail-open Defaults, Cache-Steuerung unklar, Latenz hängt an der Ausgabe, gesamte Erkennung injizierbar |
| A2 NER-only + Regeln, kein LLM | kein GPU-Zwang, schnell, deterministische Offsets | keine Kontext-/Risikoklassifikation; externe Route nur für eng definierte Workflows |
| A3 vLLM als Standardruntime | höchster Durchsatz | Prefix-Cache und Telemetrie per Default an, keine Mandantenisolation laut Doku, höherer VRAM-Bedarf, GGUF nur experimentell |
| A4 Grösseres Modell (14B+) | vermutlich höhere Qualität | widerspricht «kleinstes Modell, das die Kriterien erfüllt»; erst bei Nichterfüllung prüfen |

**Risiken dieses Tracks.**

| ID | Risiko | Schwere | Gegenmassnahme |
|---|---|---|---|
| RISK-LAI-01 | Kein Kandidat erreicht die Recall-/Precision-Ziele auf DE/FR (öffentliche Vergleichswerte für kleine LLMs liegen deutlich darunter, Abschnitt 6) | hoch | Kaskade mit zwei verschiedenartigen Detektoren; bei Nichterfüllung Kategorie oder Route einschränken statt Schwellen lockern; enger Low-Risk-Scope. |
| RISK-LAI-02 | Latenzziel unter Parallelität verfehlt | hoch | Kurze LLM-Ausgabe durch Kaskade, Slots statt serieller Verarbeitung, Klassifikationslimit, Lasttest mit 10 parallelen Anfragen im Spike. |
| RISK-LAI-03 | Prompt Injection unterdrückt LLM-Treffer | hoch | Regeln und Encoder-NER unabhängig vom LLM, Policy-Default für UNKNOWN, Egress-Recheck, Output-Filter, Sentinel-Probe als Heuristik, Leak-Rate unter Angriff als Abnahmekriterium. |
| RISK-LAI-04 | Runtime persistiert oder teilt Inhalte (Logs, Caches, Debug-Schalter) | hoch | Caches abschalten, Entrypoint verweigert unsichere Variablen, Netz-Default-Deny, T19-Canaries je Runtime und Logstufe. |
| RISK-LAI-05 | Modell- oder Tag-Drift in der Lieferkette | mittel | Pinning per SHA-256 und Image-Digest, internes Artefaktlager, Readiness-Prüfung gegen Freigabemanifest, kein Pull zur Laufzeit. |
| RISK-LAI-06 | Hohe Fehlsperrquote durch nicht auflösbare Zitate oder Schemafehler | mittel | Zitatformat statt Offsets, Normalisierungsleiter, Quote als Abnahmekriterium, Formatvergleich A gegen B im Spike. |
| RISK-LAI-07 | Einzelne GPU als Single Point of Failure bei fail-closed | mittel | Circuit Breaker mit schneller 503-Antwort, GPU-freier NER-Modus mit eingeschränkter Route als Rückfallebene prüfen, Redundanz im Track scale. |
| RISK-LAI-08 | Nichtdeterminismus trotz temperature 0 unter Batching | mittel | Wiederholstabilität bei 1 und 10 Slots messen; bei Abweichung Parallelität über mehrere Einzelslot-Instanzen statt Batching. |
| RISK-LAI-09 | Synthetischer Benchmark überschätzt die reale Qualität | mittel | Schweizer Namens-, Adress- und Formatvarianten im Korpus, strikte Trennung von Calibration und Holdout, keine Vollständigkeitsaussagen, Pilot nur mit Low-Risk-Workflows. |

## 16. Annahmen, die der Spike messen muss

| ID | Hypothese | Messung |
|---|---|---|
| HYP-LAI-01 | 4B-Instruct-2507 erreicht ≥ 90 % Recall / ≥ 85 % Precision für PERSON/ADDRESS in DE, EN, FR; 8B liegt höher | K4/K5 auf Holdout je Sprache |
| HYP-LAI-02 | 4B generiert 1.5–2× schneller als 8B auf der RTX 3090 | Tokens/s, Prompt-Eval je Modell und Quantisierung |
| HYP-LAI-03 | Bei 10 parallelen 2-KiB-Anfragen bleibt p95 mit 10 Slots unter 15 s (8B) bzw. unter 8 s (4B) | Lasttest, Slots 1/4/10 |
| HYP-LAI-04 | Zitatformat B liefert < 1 % nicht auflösbare Zitate; Offsetformat A liegt deutlich schlechter | Format A gegen B, gleiche Modelle |
| HYP-LAI-05 | Grammatikgeführtes Sampling kostet < 20 % Generierungsgeschwindigkeit | mit/ohne Schema |
| HYP-LAI-06 | Recall ist bis 1'500 Tokens Chunk-Grösse positionsunabhängig | Recall nach Position und Chunk-Grösse |
| HYP-LAI-07 | Spitzen-VRAM liegt höchstens 25 % über der Rechnung aus Abschnitt 10 | `nvidia-smi`-Spitzenwerte je Konfiguration |
| HYP-LAI-08 | Sentinel-Probe erzeugt < 0.5 % falsche Sperren und erkennt pauschale Unterdrückung | Fixtures mit und ohne Injection |
| HYP-LAI-09 | Ein Encoder-Kandidat klassifiziert 2 KiB auf CPU (8 Kerne, ONNX) in < 500 ms | CPU-Lauf K2/K3 |
| HYP-LAI-10 | Kaskade K6 erreicht p95 ≤ 2 s bei 2 KiB; ihr Entitäts-Recall (Regeln plus NER) liegt nicht unter dem von K5. K6b erreicht höheren Recall als K6, aber nur die Latenz von LLM-only | K6 und K6b gegen K5 |
| HYP-LAI-11 | Abgeschaltete Prompt-Caches kosten < 0.2 s je Anfrage | llama-server mit/ohne Cache |
| HYP-LAI-12 | Mit `temperature 0` und Seed sind 5 Wiederholungen identisch (ein Slot); unter Parallelität ebenfalls | Wiederholstabilität, 1 und 10 Slots |
| HYP-LAI-13 | Ollama mit `truncate: false`/`shift: false` liefert bei Überlänge einen Fehler statt gekürzter Verarbeitung | Überlängen-Fixture, `prompt_eval_count` |
| HYP-LAI-14 | Thinking ist bei den gewählten Tags wirklich aus (keine `thinking`-Ausgabe, keine Zusatztokens) | `eval_count` und Antwortfelder |
| HYP-LAI-15 | Ollama und llama-server liefern mit identischer GGUF-Datei gleichwertige Qualität | K4/K5 auf beiden Runtimes |
| HYP-LAI-16 | Jede Runtime setzt Enum, `maxItems` und `maxLength` des Schemas tatsächlich durch; ein Resultat an einer Obergrenze endet regulär und wird nur durch die Sättigungsprüfung der Engine erkannt | Fixture mit mehr Entitäten als `maxItems`, je Runtime |
| HYP-LAI-17 | Abgeschaltetes Thinking kostet bei 8B (hybrid) höchstens 5 Prozentpunkte Recall gegenüber Thinking mit Tokenbudget | K5 mit und ohne Thinking; reine Messvariante, da Thinking der Vorgabe «keine freie Textantwort» widerspricht |

Messbarkeit: HYP-LAI-02, -03, -05, -07, -10 und -11 hängen an der Referenzhardware und sind nur auf der RTX 3090 beantwortbar. Die Umgebung des laufenden Spike-Setups ist laut `spikes/local-ai/SETUP.md` ein CPU-Container ohne GPU; dort lassen sich Qualität, Formatvergleich, Trunkierungs- und Cache-Verhalten sowie die CPU-Hypothese HYP-LAI-09 prüfen, nicht aber GPU-Latenz, Parallelität und VRAM. Diese Punkte bleiben bis zu einer Messung auf der Referenzkarte offen und dürfen nicht aus CPU-Werten hochgerechnet werden. HYP-LAI-01 ist nach der öffentlichen Evidenz (Abschnitt 6) die Hypothese mit dem höchsten Risiko des Scheiterns.

## 17. Quellen (Abruf jeweils 14.12.2026)

- `[Q1]` Ollama-Library Qwen3: https://ollama.com/library/qwen3 und https://ollama.com/library/qwen3/tags; Qwen3.5: https://ollama.com/library/qwen3.5
- `[Q2]` Ollama-Registry, Manifeste und Layer (Template, Parameter, Lizenz) für `qwen3:8b-q4_K_M`, `qwen3:4b-q4_K_M`, `qwen3:4b-instruct-2507-q4_K_M`, `qwen3:4b`: https://registry.ollama.ai/v2/library/qwen3/manifests/8b-q4_K_M (analog je Tag)
- `[Q3]` Model Cards und `config.json`: https://huggingface.co/Qwen/Qwen3-4B und https://huggingface.co/Qwen/Qwen3-8B
- `[Q4]` https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 und https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507
- `[Q5]` https://huggingface.co/Qwen/Qwen3-4B-GGUF, https://huggingface.co/Qwen/Qwen3-8B-GGUF (Dateigrössen und SHA-256 über die Tree-API), https://huggingface.co/Qwen/Qwen3-8B-AWQ, https://huggingface.co/Qwen/Qwen3.5-4B
- `[Q6]` Ollama FAQ: https://docs.ollama.com/faq
- `[Q7]` Ollama-Doku: https://docs.ollama.com/capabilities/structured-outputs, https://docs.ollama.com/capabilities/thinking, https://docs.ollama.com/context-length, https://docs.ollama.com/api/chat, https://docs.ollama.com/api/errors, https://docs.ollama.com/openai, https://docs.ollama.com/import
- `[Q8]` Ollama-Quellcode (Branch `main`): https://raw.githubusercontent.com/ollama/ollama/main/api/types.go, …/server/routes.go, …/server/prompt.go, …/envconfig/config.go, …/LICENSE
- `[Q9]` Docker Hub `ollama/ollama`, Tag 0.40.22 vom 11.12.2026: https://hub.docker.com/r/ollama/ollama/tags
- `[Q10]` llama.cpp Server-README und Lizenz: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md, …/master/LICENSE
- `[Q11]` vLLM-Doku und Quellcode (Branch `main`): https://raw.githubusercontent.com/vllm-project/vllm/main/docs/features/structured_outputs.md, …/docs/usage/usage_stats.md, …/docs/usage/reproducibility.md, …/docs/usage/security.md, …/docs/features/automatic_prefix_caching.md, …/docs/features/reasoning_outputs.md, …/docs/features/quantization/gguf.md, …/vllm/config/cache.py
- `[Q12]` PyPI-Metadaten: https://pypi.org/pypi/vllm/json (0.35.0, 08.12.2026), https://pypi.org/pypi/presidio-analyzer/json (2.2.366), https://pypi.org/pypi/spacy/json (3.8.21), https://pypi.org/pypi/gliner/json (0.2.30), https://pypi.org/pypi/gliner2/json (2.2.0)
- `[Q13]` Model Cards und API-Metadaten: https://huggingface.co/urchade/gliner_multi_pii-v1, https://huggingface.co/knowledgator/gliner-x-base, https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi, https://huggingface.co/openai/privacy-filter, https://huggingface.co/OpenMed/privacy-filter-multilingual-v2, https://huggingface.co/bardsai/eu-pii-anonimization-multilang-v3, https://huggingface.co/iiiorg/piiranha-v1-detect-personal-information, https://huggingface.co/nvidia/gliner-PII
- `[Q14]` Presidio: https://microsoft.github.io/presidio/ (leitet um über https://data-privacy-stack.github.io/presidio/ auf) https://presidio.dataprivacystack.org/, …/analyzer/languages/, …/supported_entities/
- `[Q15]` spaCy-Modelle: https://huggingface.co/spacy/de_core_news_lg, …/en_core_web_lg, …/fr_core_news_lg, …/it_core_news_lg, …/xx_ent_wiki_sm
- `[Q16]` Hardware Corner, RTX-3090-Benchmarks (Stand laut Seite März 2026): https://www.hardware-corner.net/gpu-llm-benchmarks/rtx-3090/
- `[Q17]` llama.cpp, «Performance of llama.cpp on Nvidia CUDA»: https://github.com/ggml-org/llama.cpp/discussions/15013
- `[Q18]` «CANE is a Format: Rethinking Output Formats for Few-Shot LLM-Based Named Entity Recognition», Findings of EMNLP 2026 (Volltext geprüft; verwendet: Abschnitt zu den Resultaten, Tabelle 4, Anhang C zu den Decoding-Parametern, Anhang F.1 zum Thinking-Modus): https://aclanthology.org/2026.findings-emnlp.1398/
- `[Q19]` OWASP GenAI, LLM01:2025 Prompt Injection: https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- `[Q20]` Eigene Tokenzählung am 14.12.2026 mit `tokenizers` 0.23.3 und `tokenizer.json` aus `Qwen/Qwen3-8B` (SHA-256 `aeb13307…4492dae4`) auf synthetischen Geschäftstexten DE/EN/FR/IT sowie Zufallsfolgen; Wegwerfskript, nicht im Repo; im Spike zu wiederholen.

Nicht verifiziert und im Text markiert: Abschaltbarkeit des flüchtigen Prompt-Caches im GPU-Runner von Ollama; Inhaltsfreiheit der INFO-Logs der Runtimes; exakte Offline-Variablen von vLLM; aktueller Release-Tag von llama.cpp.

## 18. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheidung | Optionen | Empfehlung |
|---|---|---|---|
| E1 | Zielarchitektur des Klassifizierers | (a) LLM-only wie Spec; (b) Kaskade Regeln → NER → LLM; (c) NER-only ohne LLM | (b) als Zielbild, Entscheid nach Benchmark; (c) als GPU-freie On-Prem-Variante mit eingeschränkter externer Route vormerken |
| E2 | Umgang mit langen Texten | (a) Sperre ab Klassifikationslimit (z. B. 8 KiB); (b) Chunking bis 64 KiB; (c) Einzeldurchlauf | (a) für den Pilotstart, (b) nach bestandener Messung freischalten; (c) verwerfen |
| E3 | Runtime für Pilot und On-Prem | (a) Ollama; (b) llama-server; (c) vLLM | (b); Ollama bleibt Entwicklungswerkzeug |
| E4 | Determinismus als Anforderung | (a) verlangt: gleiche Eingabe, gleicher Entscheid; (b) nicht verlangt | (a), weil Platzhalterkonsistenz, Audit und Benchmark davon abhängen |
| E5 | Nicht auflösbares Modellzitat | (a) Anfrage sperren; (b) ignorieren und zählen | (a) gemäss Spec; Quote als Abnahmekriterium, damit die Nutzbarkeit sichtbar bleibt |
| E6 | Massgebende Statistik der Abnahme | (a) Punktschätzung; (b) Punktschätzung plus Intervall-Untergrenze | (b); Holdout für 99-%-Ziele auf ≥ 381 Instanzen je Kategorie ausbauen (563, wenn ein Fehltreffer tolerierbar sein soll); die Lesart ist strenger als der Wortlaut der Spec |
| E7 | Latenzziel | (a) 5 s nur Eingabeprüfung bei 2 KiB; (b) Ziel inklusive Output-Prüfung; (c) Ziele je Grössenklasse | (c): getrennte Ziele für 2 KiB, 8 KiB und Output-Prüfung, nach Messung festlegen |
| E8 | Italienisch | (a) im MVP nicht unterstützt (Sperre); (b) über Encoder-Modell mit Apache-2.0; (c) spaCy | (a) für den MVP, (b) als Ausbau; (c) scheidet wegen NC-Lizenz aus |
| E9 | Sentinel-Probe | (a) einführen; (b) nur messen; (c) verzichten | (b) im Spike, Entscheid nach Fehlsperrquote |
| E10 | Referenzhardware Pilot | RTX 3090 als Entwicklungsmaschine ist gesetzt; für den Pilotbetrieb fehlt eine Vorgabe | nach Spike gemeinsam mit Track scale und cost entscheiden; Klassifikation und lokales Generationsmodell nicht auf derselben Karte |
| E11 | Mehrfachvorkommen eines gemeldeten Zitats | (a) alle Vorkommen markieren; (b) sperren, weil nicht «eindeutig» im Wortlaut der Spec; (c) Zitat mit Anker (Variante C) verlangen | (a) per ADR als bewusste Auslegung von Master v0.2 §03; (c) als Ausbaustufe, falls (a) zu oft übermarkiert |
| E12 | Messung auf der Referenzhardware | (a) GPU-Hypothesen auf der vorhandenen RTX 3090 messen, bevor ADR-003 entschieden wird; (b) ADR-003 vorläufig auf Basis der CPU-Messungen und öffentlicher Werte | (a); ohne GPU-Messung bleiben Latenz, Parallelität und VRAM unbelegt |

Nicht geklärt in diesem Track: reale Erkennungsqualität aller Kandidaten, Verhalten unter Parallelität, Wirkung des Constrained Decoding auf Qualität und Tempo, Eignung für Mundart und gemischtsprachige Texte. Keine dieser Fragen lässt sich aus öffentlichen Quellen beantworten.

## 19. Auswirkungen auf das Backlog

Das Spec-Ticket PRIV-01 ist zu gross und mischt Vertrag, Adapter, Resolver und Benchmark. Vorschlag zur Aufteilung (neue Tickets im Epic `LAI`, PRIV-01 bleibt als Klammer erhalten):

| Ticket | Inhalt | Abhängigkeit | Abnahme | Release-Hinweis |
|---|---|---|---|---|
| LAI-01 | ADR-003 (Runtime, Modellkandidaten, Pinning) und ADR «Span-Auflösung» | Spike-Resultate | Review Architektur + Security | S0 |
| LAI-02 | Benchmark-Harness und synthetischer Holdout (DE/EN/FR, ≥ 300 Texte je Sprache, ≥ 381 Instanzen je kritischer strukturierter Kategorie, rund 200 je NER-Kategorie und Sprache), Bericht | QA-01 (Korpus) | reproduzierbarer Lauf K0–K7, T20 | S0–S2 |
| LAI-03 | Detector-Port, Typen, Fehlerklassen, Invarianten INV-LAI-01 bis -10 mit Vertragstests | API-01 | Unit- und Property-Tests | S2 |
| LAI-04 | Inferenzadapter llama-server und Ollama (fail-closed, Deadline, Trunkierungsnachweis, Digest-Prüfung) | LAI-03 | T16, HYP-LAI-13/-14 | S2 |
| LAI-05 | Span-Resolver (Zitatleiter, Mehrfachvorkommen, Offset-Map) | LAI-03 | T02, T17 | S2 |
| LAI-06 | Chunk-Planer mit Abdeckungsnachweis und Klassifikationslimit | LAI-03 | T18 | S2 (Limit), Chunking nach Messung |
| LAI-07 | NER-Adapter (Encoder, ONNX) und Composite-Detektor für die Kaskade | LAI-03, LAI-01 | K6-Lauf, T17 | S2–S3 |
| LAI-08 | Gehärteter Inferenzcontainer (kein Egress, keine Logs, Caches aus, Entrypoint-Konfigurationsprüfung) | OPS-01 | T19 | S3 |
| LAI-09 | Modellbeschaffung, internes Artefaktlager, Freigabemanifest, Rollback | SEC-01 | T20, Lizenznachweis | S3 |
| LAI-10 | Bounded Queue, Tenant-Fairness, Circuit Breaker vor dem Klassifizierer | COST-01 | T11, T18 | S3 |
| LAI-11 | Injection- und Sentinel-Fixtures, Leak-Rate unter Angriff | LAI-02 | T13, T17 | S2–S3 |
| LAI-12 | Metriken ohne Inhalte (Latenz, Fehlercodes, Tokenzahlen, Sperrgründe) und Alarme | OPS-01 | T08, T19 | S5 |

Weitere Folgen: PRIV-02 (Egress-Recheck) erhält die Prüfung auf Restvorkommen ersetzter Zitate; PRIV-03 (Output-Filter) nutzt denselben Port mit `direction="output"` und verdoppelt die Last (Track scale); API-01 braucht eine nicht wiederholbare Fehlerantwort für «nicht analysierbar» (GAP-LAI-09; im Entwurf des Tracks API als `reason: NOT_ANALYZABLE` vorgesehen); QA-01 muss die Stichprobengrösse anheben (GAP-LAI-08); der Local-AI-Spike aus Master v0.2 §12 sollte neben Ollama auch `llama-server` messen und die GPU-abhängigen Hypothesen auf der Referenzkarte nachholen (E12), damit der Entscheid für die Zielruntime auf eigenen Daten beruht.
