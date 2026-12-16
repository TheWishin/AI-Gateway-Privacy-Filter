# Faktenblatt Qwen3 4B und 8B (Spezifikationskandidaten)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag, §03 «Lokaler KI-Classifier» und «Modellvergleich vor Pilot», §10 T20; ADR-003

Rolle: ML-Rechercheur (Prüffokus Quellen, Lizenzangaben, Aktualität). Grundlage: `docs/architecture/lokale-ki-architektur.md` (im Folgenden «Grundlagendokument»), Abschnitte 4.1, 5, 10 und 13. Dieses Faktenblatt wiederholt dessen Inhalt nicht, sondern prüft ihn nach und ergänzt ihn.

Konventionen:

1. Alle Fremdangaben stammen aus den Quellen `[F1]` bis `[F12]` (Abschnitt 8). Abruf jeweils am 14.12.2026 zwischen 23:40 und 23:50 UTC (15.12.2026 Ortszeit Zürich).
2. Was nicht prüfbar war, ist als **UNVERIFIZIERT (Modellwissen)** markiert.
3. Es gibt keine eigenen Messungen. Es wurden keine Modelle aufgerufen, keine Gewichte heruntergeladen und nichts unter `spikes/local-ai/` oder an Ollama verändert. Gelesen wurden nur Metadaten: Model Cards, `config.json`, Registry-Manifeste sowie Lizenz-, Parameter- und Template-Layer.
4. Werte mit dem Vermerk «vom Spike zu liefern» sind offen.
5. «GB» bedeutet 10^9 Bytes, so wie Hugging Face und Ollama Grössen anzeigen.

## 1. Kurzfassung

| Nr. | Befund | Quelle |
|---|---|---|
| 1 | Alle Qwen3-Angaben aus Abschnitt 4.1 des Grundlagendokuments, die geprüft werden konnten, stimmen weiterhin (Abschnitt 4). Seit dem 14.12.2026 wurde keine der betroffenen Quellen geändert. | [F1]–[F6] |
| 2 | **Lücke im Grundlagendokument:** Für Qwen3-4B-Instruct-2507 und -Thinking-2507 gibt es **kein offizielles GGUF-Repository** des Herstellers. Offizielle GGUF-Dateien gibt es nur für die hybriden Ursprungsmodelle 4B und 8B. Der empfohlene 4B-Kandidat stammt damit als quantisiertes Artefakt immer aus einer Drittkonvertierung (Ollama-Library oder Community-Repos). | [F3][F4] |
| 3 | Von 8B gibt es **keine 2507-Variante**, weder auf Hugging Face noch in der Ollama-Library. | [F3][F5] |
| 4 | Den einzigen unabhängigen, öffentlichen NER-Vergleich für DE, FR und IT liefert EuroEval: Few-Shot-NER auf allgemeinen Korpora, nicht PII und nicht schweizerisch. Ohne Thinking liegt 8B dort 3 bis 9 Punkte Micro-F1 vor 4B. Instruct-2507 liegt auf dem Niveau des hybriden 4B ohne Thinking. Thinking-2507 liegt deutlich darüber (Abschnitt 3). | [F9] |
| 5 | Belege für Schweizer Texte gibt es nicht, weder für Schweizer Hochdeutsch noch für Mundart, Rätoromanisch oder Schweizer Formate. Das ist eine ausdrückliche Lücke (Abschnitt 3.3). | [F7][F9] |
| 6 | Empfehlung (Abschnitt 6): K4 = `qwen3:4b-instruct-2507-q4_K_M`, K5 = `qwen3:8b-q4_K_M` mit `think: false`, jeweils Q8_0 als Qualitätsreferenz, gepinnt per Digest. Thinking-2507 nur als **Änderungsvorschlag**, und zwar als diagnostische Referenz im Spike, nicht für den produktiven Pfad. | eigene Bewertung |
| 7 | In vergleichbarer Grösse gibt es neuere Modelle derselben Familie, nämlich Qwen3.5-4B und -9B (Februar 2026). Die Familien Qwen3.6, Qwen3.8 und Qwen4 sind bisher nur in grösseren Varianten veröffentlicht. Sie werden hier nicht bewertet (Abschnitt 5). | [F10] |

## 2. Variantentabellen

### 2.1 Grösse 4B

| Merkmal | Qwen3-4B (hybrid) | Qwen3-4B-Instruct-2507 | Qwen3-4B-Thinking-2507 |
|---|---|---|---|
| Model Card | https://huggingface.co/Qwen/Qwen3-4B | https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 | https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507 |
| Lizenztext | https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE | https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/main/LICENSE | https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507/blob/main/LICENSE |
| Lizenz | Apache-2.0 | Apache-2.0 | Apache-2.0 |
| Parameter (Card) | 4.0 Mrd., davon 3.6 Mrd. ohne Embedding | 4.0 Mrd. / 3.6 Mrd. | 4.0 Mrd. / 3.6 Mrd. |
| Parameter (Safetensors, exakt) | 4'022'468'096 | 4'022'468'096 | 4'022'468'096 |
| Kontext (Card) | 32'768 nativ, 131'072 mit YaRN | 262'144 nativ | 262'144 nativ |
| `max_position_embeddings` | 40'960 | 262'144 | 262'144 |
| Veröffentlicht / letzte Änderung (HF) | 27.04.2025 / 26.07.2025 | 05.08.2025 / 17.09.2025 | 05.08.2025 / 06.08.2025 |
| Commit (HF, Stand Abruf) | `1cfa9a72…` | `cdbee75f…` | `768f209d…` |
| Thinking | umschaltbar; Default an; hart `enable_thinking=False`, weich `/no_think` | nie; erzeugt keine `<think>`-Blöcke | immer; das Template setzt `<think>` selbst, die Ausgabe enthält oft nur `</think>` |
| Offizielles GGUF (Qwen) | `Qwen/Qwen3-4B-GGUF`: Q4_K_M 2'497'280'256 B · Q5_0 2'823'710'976 · Q5_K_M 2'889'513'184 · Q6_K 3'306'260'704 · Q8_0 4'280'404'704 | **keines** | **keines** |
| Ollama-Tags (ID · Grösse · Kontext) | `4b-q4_K_M` 2bfd38a7daaf · 2.6 GB · 40K; `4b-q8_0` 6461746fd6b5 · 4.4 GB; `4b-fp16` c2a4b6294479 · 8.1 GB | `4b-instruct-2507-q4_K_M` = `4b-instruct` 0edcdef34593 · 2.5 GB · 256K; `-q8_0` aa7252f68dda · 4.3 GB; `-fp16` 259cbeb0f33b · 8.1 GB | `4b-thinking-2507-q4_K_M` = `4b-thinking` = **`4b`** 359d7dd4bcda · 2.5 GB · 256K; `-q8_0` 446474631042 · 4.3 GB; `-fp16` c0b9500a47bb · 8.1 GB |
| Weitere offizielle Quantisierungen | `Qwen3-4B-AWQ`, `Qwen3-4B-FP8`, MLX 4/6/8 Bit (alle Apache-2.0 bzw. ohne Prüfung der MLX-Lizenz) | `Qwen3-4B-Instruct-2507-FP8` | `Qwen3-4B-Thinking-2507-FP8` |

Quellen: [F1] Model Cards und `config.json`, [F2] HF-API (Safetensors-Summe, Daten, Commit), [F3] GGUF-Repos mit Dateigrössen in Bytes, [F4] Repo-Liste des Herstellers, [F5] Ollama-Tags. Die Lizenz der MLX-Repos wurde nicht einzeln geprüft (**UNVERIFIZIERT (Modellwissen)**). Für den Spike ist sie ohne Bedeutung.

### 2.2 Grösse 8B

| Merkmal | Qwen3-8B (hybrid) | 8B-Instruct-2507 | 8B-Thinking-2507 |
|---|---|---|---|
| Model Card | https://huggingface.co/Qwen/Qwen3-8B | existiert nicht | existiert nicht |
| Lizenztext | https://huggingface.co/Qwen/Qwen3-8B/blob/main/LICENSE | – | – |
| Lizenz | Apache-2.0 | – | – |
| Parameter (Card) | 8.2 Mrd., davon 6.95 Mrd. ohne Embedding | – | – |
| Parameter (Safetensors, exakt) | 8'190'735'360 | – | – |
| Kontext (Card) | 32'768 nativ, 131'072 mit YaRN; `max_position_embeddings` 40'960 | – | – |
| Veröffentlicht / letzte Änderung (HF) | 27.04.2025 / 26.07.2025; Commit `b968826d…` | – | – |
| Thinking | umschaltbar, wie bei 4B hybrid | – | – |
| Offizielles GGUF (Qwen) | `Qwen/Qwen3-8B-GGUF`: Q4_K_M 5'027'783'488 B (`sha256:d98cdcbd03e1…`) · Q5_0 5'720'761'152 · Q5_K_M 5'851'112'224 · Q6_K 6'725'899'040 · Q8_0 8'709'518'112 (`sha256:408b955510e1…`) | – | – |
| Ollama-Tags | `8b-q4_K_M` = **`8b`** = **`latest`** 500a1f067a9f · 5.2 GB · 40K; `8b-q8_0` e56358ca25dd · 8.9 GB; `8b-fp16` 0b358e6e9d8c · 16 GB | – | – |
| Weitere offizielle Quantisierungen | `Qwen3-8B-AWQ` (Apache-2.0), `Qwen3-8B-FP8`, MLX 4/6/8 Bit | – | – |

Die HF-Abfragen nach `Qwen/Qwen3-8B-Instruct-2507`, `Qwen/Qwen3-4B-Instruct-2507-GGUF` und `Qwen/Qwen3-4B-Thinking-2507-GGUF` lieferten HTTP 401. Die Suche in der Repo-Liste des Herstellers bestätigt, dass es diese Repos nicht gibt [F4].

### 2.3 Artefakte der empfohlenen Tags (Registry-Manifeste)

| Ollama-Tag | Modell-Blob (Bytes) | Modell-Digest (gekürzt) | Lizenz-Layer | Sampling-Defaults (Params-Layer) |
|---|---|---|---|---|
| `qwen3:4b-instruct-2507-q4_K_M` | 2'497'280'480 | `sha256:85e4a5b7b8ef…` | `sha256:d18a5cc71b84…`, Apache License 2.0 | temperature 0.7, top_p 0.8, top_k 20, repeat_penalty 1 |
| `qwen3:4b-instruct-2507-q8_0` | 4'280'404'960 | `sha256:af6e43ab1361…` | wie oben | wie oben |
| `qwen3:8b-q4_K_M` | 5'225'374'496 | `sha256:a3de86cd1c13…` | wie oben | temperature 0.6, top_p 0.95, top_k 20, repeat_penalty 1 |
| `qwen3:8b-q8_0` | 8'851'075'872 | `sha256:d87f4a5a2f1a…` | wie oben | wie oben |

Quelle: [F6]. Die Library zeigt das Veröffentlichungsdatum nur als «1 year ago» an. Ein genaues Datum der Ollama-Artefakte war nicht abrufbar.

### 2.4 Ergänzende Herstellerhinweise (neu gegenüber dem Grundlagendokument)

1. Die GGUF-Cards empfehlen für **quantisierte Modelle `presence_penalty` 1.5** gegen Wiederholungen. Höhere Werte können laut Card zu Sprachmischung und leichtem Qualitätsverlust führen [F3]. Für einen Klassifizierer mit Zitat-Ausgabe ist das ein eigener Messfaktor (vom Spike zu liefern).
2. Die Card von Instruct-2507 empfiehlt bei Speicherproblemen, den Kontext auf 32'768 zu reduzieren. Die Card von Thinking-2507 empfiehlt dagegen ausdrücklich mehr als 131'072 Tokens Kontext und 32'768 Ausgabetokens für die meisten Anfragen [F1].
3. Laut Technical Report wurde die Sprachabdeckung von Qwen3 gegenüber Qwen2.5 «from 29 to 119 languages and dialects» erweitert. Die Model Cards nennen «100+» [F7][F1].

## 3. Sprachen DE, FR und IT: dokumentierte Stärken und Schwächen

### 3.1 Herstellerangaben (keine NER-Werte)

| Quelle | Aussage | Einordnung |
|---|---|---|
| Model Cards [F1] | «Support of 100+ languages and dialects», mehrsprachige Instruktionsbefolgung und Übersetzung | keine sprachspezifischen Kennzahlen |
| Technical Report, Tabellen 25, 27 und 34 [F7] | Werte je Sprache für Wissen, Instruktionsbefolgung und Mathematik (Multi-IF, INCLUDE, MMMLU, MT-AIME24, PolyMath) | DE ohne Multi-IF-Wert; die INCLUDE-Werte für DE sind Vielfache von 1/14, die Stichprobe ist also sehr klein (Schluss aus den Zahlen) |
| Technical Report, Tabelle 37 (Belebele) [F7] | Leseverständnis nach Sprachfamilie; Qwen3-4B indoeuropäisch 82.2 (Thinking) bzw. 76.0 (Non-Thinking) | `deu_Latn`, `fra_Latn` und `ita_Latn` sind enthalten, aber nur aggregiert ausgewiesen |
| Card Instruct-2507 [F1] | gegenüber Qwen3-4B Non-Thinking: MultiIF 61.3 → 69.0, MMLU-ProX 49.6 → 61.6, INCLUDE 53.8 → 60.1 | über alle Sprachen gemittelt, nicht nach DE, FR und IT aufgeschlüsselt |

Auszug Technical Report, Mittelwert der Spalte «Average» [F7]:

| Sprache | 4B Thinking | 4B Non-Thinking | 8B Thinking | 8B Non-Thinking |
|---|---|---|---|---|
| DE (Tab. 34) | 61.9 | 43.4 | 63.2 | 43.8 |
| FR (Tab. 25) | 64.6 | 46.7 | 69.8 | 51.5 |
| IT (Tab. 27) | 69.8 | 50.3 | 72.8 | 53.5 |

Die Mittelwerte werden stark von Mathematikaufgaben geprägt (MT-AIME24, PolyMath). Sie sagen nichts über die Erkennung von Entitäten aus.

### 3.2 Unabhängiger Benchmark: EuroEval, Aufgabe NER

EuroEval prüft generative Modelle mit Few-Shot-Prompts. Die NER-Metrik lautet «Micro-average F1-score without MISC tags / Micro-average F1-score» [F9]. Datensätze: DE `germeval`, FR `eltec`, IT `multinerd_it`.

| Variante (EuroEval-Bezeichnung) | DE germeval | FR eltec | IT multinerd_it |
|---|---|---|---|
| Qwen3-4B#no-thinking | 58.58 ± 2.41 / 40.66 | 51.73 ± 8.75 / 44.76 | 61.43 ± 9.39 / 39.48 |
| Qwen3-4B-Instruct-2507 | 58.74 ± 3.44 / 36.52 | 50.62 ± 7.64 / 42.80 | 58.03 ± 6.75 / 36.02 |
| Qwen3-4B-Thinking-2507 | 78.27 ± 3.37 / 67.65 | 73.38 ± 5.90 / 70.37 | 87.46 ± 2.82 / 62.71 |
| Qwen3-8B#no-thinking | 62.02 ± 2.87 / 47.96 | 56.08 ± 8.65 / 51.87 | 70.23 ± 3.23 / 48.83 |
| Qwen3-8B (Thinking) | 71.42 ± 4.79 / 50.42 | 39.21 ± 6.94 / 35.53 | 76.98 ± 3.94 / 46.16 |

Lesart:

1. **Stärke:** 8B ohne Thinking schlägt 4B ohne Thinking in allen drei Sprachen. Die Intervalle überlappen bei FR.
2. **Kein Gewinn durch 2507 im Non-Thinking-Betrieb:** Instruct-2507 liegt bei NER gleichauf mit dem hybriden 4B ohne Thinking oder leicht darunter.
3. **Thinking hilft meistens, aber nicht immer:** Thinking-2507 liegt bei 4B mit 20 bis 26 Punkten deutlich vorn. Beim hybriden 8B mit Thinking fällt FR dagegen auf 39.21. Das deckt sich in der Richtung mit dem Grundlagendokument (Abschnitt 4.1, `[Q18]`).
4. **Schwäche:** Kein Wert erreicht die Zielgrösse der Spezifikation für NER (≥ 90 % Recall, ≥ 85 % Precision; Master v0.2 §10). Die Metriken sind allerdings nicht direkt vergleichbar (F1 statt Recall/Precision, allgemeine Entitätstypen statt PII, Few-Shot statt Systemprompt mit Schema).
5. EuroEval führt Thinking-2507 und Qwen3-8B (Thinking) als Modelle mit Reasoning-Ausgabe. Für den produktiven Pfad gilt die Einschränkung aus Abschnitt 6, Regel 4.

### 3.3 Lücken (ausdrücklich)

| Nr. | Lücke | Begründung |
|---|---|---|
| L1 | Keine Quelle zu Schweizer Hochdeutsch («ss» statt Eszett U+00DF, Helvetismen, Zahlformat `1'234.50`) | weder Card, Report noch EuroEval weisen Schweizer Texte aus [F1][F7][F9] |
| L2 | Keine Quelle zu Schweizerdeutsch (Mundart) | in Belebele-Tabelle 36 des Reports ist kein Code `gsw` aufgeführt [F7]; EuroEval hat keine Rangliste für Schweizerdeutsch [F9] |
| L3 | Keine Quelle zu Rätoromanisch | wie L2 (kein `roh` im Report) |
| L4 | Keine Quelle zu Schweizer Französisch und Italienisch (Tessin, Graubünden) als Varietät | nicht ausgewiesen |
| L5 | Keine Quelle zu PII-Kategorien (Adresse, Telefon, AHV im Fliesstext) für DE, FR und IT | EuroEval-NER deckt PER/LOC/ORG/MISC ab (Typen **UNVERIFIZIERT (Modellwissen)**), keine PII-Klassen |
| L6 | Keine Quelle zu Sprachmischung innerhalb eines Textes | Master v0.2 §03 verlangt einen separaten Test |
| L7 | Kein Wert für quantisierte Varianten | EuroEval und Report messen ungequantisierte Gewichte (für EuroEval **UNVERIFIZIERT (Modellwissen)**); der Effekt von Q4_K_M gegenüber Q8_0 auf DE, FR und IT ist vom Spike zu liefern |

Alle Lücken schliesst nur der Spike mit dem synthetischen Holdout aus Master v0.2 §10 (DE/EN/FR, IT als Ausbau). Schweizer Formen müssen dort als eigene Tags vorkommen (Abschnitt 7, Backlog).

## 4. Nachprüfung vorhandener Angaben (Grundlagendokument, Abschnitt 4.1)

Einstufung: **bestätigt** = mit heutiger Primärquelle identisch; **geändert** = Korrektur oder wesentliche Präzisierung nötig; **nicht prüfbar** = in diesem Paket nicht nachprüfbar oder ausserhalb des Auftrags.

| Nr. | Aussage in 4.1 | Einstufung | Beleg und Bemerkung |
|---|---|---|---|
| N1 | Parameter 4.0 / 4.0 / 8.2 Mrd. | bestätigt | [F1][F2]; ergänzt um exakte Zahlen (Abschnitt 2) |
| N2 | Kontext hybrid 32'768 nativ, 131'072 mit YaRN; Instruct-2507 262'144 nativ | bestätigt | [F1] |
| N3 | Thinking: hybrid umschaltbar, Instruct-2507 nie | bestätigt | [F1] |
| N4 | Ollama-Tags Q4_K_M: 2.6 GB/40K, 2.5 GB/256K, 5.2 GB/40K | bestätigt | [F5] |
| N5 | Lizenz Apache-2.0 für alle drei | bestätigt | [F1][F2][F6] (Lizenz-Layer der Registry ebenfalls Apache 2.0) |
| N6 | Ollama-Library: Grössen 0.6b bis 235b, 58 Tags | bestätigt | [F5]: 58 verschiedene `qwen3:`-Tags gezählt |
| N7 | Für 8B kein 2507-Tag | bestätigt, **erweitert** | gilt auch für Hugging Face: Es gibt überhaupt kein 8B-2507-Modell [F4] |
| N8 | Ollama-Quantisierungen q4_K_M/q8_0/fp16 mit 2.6/4.4/8.1 GB bzw. 5.2/8.9/16 GB | bestätigt | [F5] |
| N9 | Offizielle GGUF-Repos mit Q4_K_M bis Q8_0, Grössen 2.50 bis 4.28 GB bzw. 5.03 bis 8.71 GB, SHA-256 je Datei | bestätigt, **präzisiert** | [F3]; die Angabe gilt **nur für die hybriden Modelle**. Für Instruct-2507 gibt es kein offizielles GGUF (siehe Abschnitt 6, Regel 3) |
| N10 | AWQ-Repos für 4B und 8B, Apache-2.0 | bestätigt | [F2] |
| N11 | `qwen3:4b` = `4b-thinking-2507-q4_K_M` (359d7dd4bcda); `qwen3:8b` = `latest` = `8b-q4_K_M` (500a1f067a9f) | bestätigt | [F5]; zusätzlich ist `qwen3:4b-instruct` ein Alias von `4b-instruct-2507-q4_K_M` (0edcdef34593) |
| N12 | Thinking-Schalter Transformers `enable_thinking=False`, weich `/no_think` | bestätigt | [F1] |
| N13 | Ollama `think: false` hängt `/no_think` an und füllt einen leeren `<think>`-Block vor | bestätigt | [F6] Template-Layer von `8b-q4_K_M` enthält genau diese Logik |
| N14 | Schalter in llama.cpp und vLLM | nicht prüfbar | Runtime-Thema (Grundlagendokument Abschnitt 5), ausserhalb dieses Pakets nicht erneut geprüft |
| N15 | Ollama-Blob `8b-q4_K_M` (5'225'374'496 B, `a3de86cd…`) ist nicht die offizielle GGUF-Datei (5.03 GB, `d98cdcbd…`) | bestätigt | [F3][F6] |
| N16 | Thinking verbessert bei 8B die führenden Formate um 0.058 bis 0.079 F1 (`[Q18]`) | nicht prüfbar | Seite der Studie erreichbar, Zahlenwerte nicht erneut nachgelesen. Die Richtung wird durch EuroEval gestützt, mit der Ausnahme FR (Abschnitt 3.2) |
| N17 | Sampling-Defaults hybrid 0.6/0.95/20, Instruct-2507 0.7/0.8/20; Card warnt vor Greedy Decoding im Thinking-Modus | bestätigt, **ergänzt** | [F6][F1]; zusätzlich empfehlen die GGUF-Cards `presence_penalty` 1.5 für quantisierte Modelle [F3] |
| N18 | Sprachen «100+ languages and dialects», ohne NER-Kennzahlen | bestätigt, **ergänzt** | [F1]; Report nennt 119 [F7]; unabhängige NER-Werte siehe Abschnitt 3.2 |
| N19 | `qwen3.5` in der Ollama-Library (u. a. 4b, 9b; multimodal; Apache-2.0) | bestätigt | [F10]; HF-Pipeline `image-text-to-text`, Lizenz Apache-2.0 |
| N20 | Empfehlung `4b-instruct-2507` und `8b` ohne Thinking, Q4_K_M plus Q8_0 | bestätigt mit Auflage | übernommen in Abschnitt 6, mit Herkunftsvorbehalt für das 4B-Artefakt |

Ergebnis: 17 bestätigt (davon 4 erweitert, präzisiert oder ergänzt: N7, N9, N17, N18), 1 bestätigt mit Auflage (N20, die Empfehlung selbst), 0 geändert, 2 nicht prüfbar (N14, N16). Keine Korrektur im Grundlagendokument ist zwingend. Der **Änderungsvorschlag** lautet, in 4.1 den Satz zu den offiziellen GGUF-Repos um «nur hybride Modelle; für 2507 kein offizielles GGUF» zu ergänzen.

## 5. Neuere Modelle derselben Familie (nur Bestandsaufnahme, ohne Bewertung)

| Modell | Grösse (Parameter laut HF) | Veröffentlicht (HF) | Lizenz (HF) | Art |
|---|---|---|---|---|
| `Qwen/Qwen3.5-4B` | 4'659'865'088 | 27.02.2026 | Apache-2.0 | Bild und Text zu Text |
| `Qwen/Qwen3.5-9B` | 9'653'104'368 | 27.02.2026 | Apache-2.0 | Bild und Text zu Text |
| `Qwen/Qwen3-VL-4B-Instruct` / `-8B-Instruct` (und `-Thinking`) | 4B / 8B | 11.10.2025 | Apache-2.0 | Bild und Text zu Text |
| `Qwen/Qwen3Guard-Gen-4B` / `-8B` | 4B / 8B | 23.09.2025 | Apache-2.0 | Sicherheitsklassifikation (Moderation) |
| `Qwen/Qwen3-4B-SafeRL` | 4B | 30.09.2025 | Apache-2.0 | Textgenerierung |
| Qwen3.6, Qwen3.8, Qwen4 | nur 27B, 35B-A3B und grösser (Qwen4-35B-A3B vom 03.12.2026) | 04.2026 bis 12.2026 | Apache-2.0 (Qwen4) | keine Variante in 4B- oder 8B-Grösse gefunden |

Quelle: [F10] (HF-API, Modelle des Herstellers nach Erstellungsdatum, Suche nach `Qwen4`, `Qwen3.6`, `Qwen3.8`). Ein Datum, an dem Qwen3.5-4B und -9B in der Ollama-Library erschienen sind, war nicht abrufbar. EuroEval führt Qwen3.5-4B und -9B mit Werten auf dem Validierungssplit [F9]. Diese Werte werden hier nicht verwendet.

## 6. Empfehlung für den Modellvergleich (Master v0.2 §03, T20)

| ID (Grundlagendokument Abschnitt 13) | Exakter Tag (Spike, Ollama) | ID / Modell-Digest | Qualitätsreferenz | Request-Einstellung |
|---|---|---|---|---|
| K4 | `qwen3:4b-instruct-2507-q4_K_M` | 0edcdef34593 / `sha256:85e4a5b7b8ef…` | `qwen3:4b-instruct-2507-q8_0` (aa7252f68dda) | Schema-Ausgabe, `think` nicht setzen (Modell kennt kein Thinking), Sampling explizit überschreiben |
| K5 | `qwen3:8b-q4_K_M` | 500a1f067a9f / `sha256:a3de86cd1c13…` | `qwen3:8b-q8_0` (e56358ca25dd) | `think: false`, Schema-Ausgabe, Sampling explizit überschreiben |

Regeln:

1. **Nie bewegliche Tags** (`qwen3:4b`, `qwen3:8b`, `qwen3:latest`, `qwen3:4b-instruct`). `qwen3:4b` zeigt auf die reine Thinking-Variante. Gepinnt wird der Modell-Digest des Manifests, nicht nur der Tag (Master v0.2 §03 «Digest pinnen»).
2. **Begründung K4 mit Instruct-2507 statt hybridem 4B:** Das Modell kann laut Card keine `<think>`-Blöcke erzeugen [F1]. Damit entfällt eine Quelle freier Textausgabe vollständig, wie es Master v0.2 §03 verlangt («Keine freie Textantwort»). Der Schalter kann also weder falsch konfiguriert werden noch durch einen Prompt umgangen werden (der weiche Schalter `/think` des hybriden Modells ist eine Prompt-Fläche). Bei NER ist es laut EuroEval gleichwertig [F9]. Ausserdem bietet es den grösseren nativen Kontext.
3. **Herkunftsvorbehalt K4:** Für Instruct-2507 gibt es kein offizielles GGUF. Das Ollama-Artefakt ist eine Konvertierung der Library. Für das T20-Freigabemanifest ist zu entscheiden, ob dieses Artefakt per Digest akzeptiert wird oder ob eine eigene, reproduzierbare Konvertierung aus `Qwen/Qwen3-4B-Instruct-2507` (Commit `cdbee75f…`) erfolgen soll (Offener Punkt 1). Für K5 steht mit `Qwen3-8B-Q4_K_M.gguf` (`d98cdcbd…`) eine Herstellerdatei zur Verfügung. **Annahme:** Ollama-Modell-Blobs sind GGUF-Dateien und lassen sich in `llama-server` laden. Das ist ungeprüft und vom Spike zu bestätigen.
4. **Thinking-2507 nicht als Kandidat** für den produktiven Pfad: Das Modell erzeugt immer Reasoning-Text, also freie Textausgabe des Modells, die nicht Teil des Schemas ist. Die Card empfiehlt 32'768 Ausgabetokens und mehr als 131'072 Tokens Kontext [F1]. Beides widerspricht dem Ziel p95 ≤ 5 s (Master v0.2 §08) und der Ausgabegrenze aus §03. **Änderungsvorschlag:** Den Kandidaten `qwen3:4b-thinking-2507-q4_K_M` (359d7dd4bcda) nur im Spike als diagnostische Obergrenze messen (K4t), weil EuroEval einen Abstand von 20 bis 26 Punkten zeigt [F9]. Der Reasoning-Text wird dabei nur im Arbeitsspeicher verarbeitet und nie protokolliert. Eine Zulassung für den produktiven Pfad setzt einen ADR voraus, der klärt, ob ein verworfener Reasoning-Text mit «keine freie Textantwort» vereinbar ist.
5. **K5 mit `think: false`:** Das Template erzeugt dann einen leeren `<think>`-Block [F6]. Der Adapter muss prüfen, dass der Reasoning-Anteil leer ist, und andernfalls fail-closed reagieren (T16, Schemafehler).
6. **Sampling:** Die Defaults der Library (Abschnitt 2.3) sind nicht deterministisch. `presence_penalty` 1.5 laut GGUF-Card [F3] gegen `0` als Messfaktor aufnehmen. Wiederholungsschleifen und Sprachmischung zählt der Spike.
7. **Gleiches Artefakt je Runtime:** Ein Vergleich zwischen Ollama und `llama-server` ist nur mit identischer Datei aussagekräftig (Grundlagendokument N15, HYP-LAI-15).
8. Alle Qualitäts-, Latenz- und VRAM-Werte für K4 und K5 sind **vom Spike zu liefern**. Dieses Faktenblatt stellt keine eigenen Messwerte auf.

## 7. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Herkunft des K4-Artefakts (kein offizielles GGUF für Instruct-2507) | a) Ollama-Artefakt per Digest akzeptieren; b) eigene Konvertierung aus dem HF-Commit mit dokumentiertem Werkzeug und SHA-256; c) hybrides 4B mit offiziellem GGUF und `think: false` | a) für den Spike; b) vor Pilot für T20; c) als Rückfall, falls b) nicht reproduzierbar ist |
| 2 | Thinking-2507 als diagnostische Referenz K4t | a) messen; b) nicht messen | a), nur im Spike und ohne Protokollierung des Reasoning-Texts; Entscheid Tech Lead |
| 3 | Schweizer Varietäten im Holdout (Lücken L1 bis L4) | a) eigene Tags `ch-de`, `ch-fr`, `ch-it` im synthetischen Korpus; b) nicht separat ausweisen | a) |
| 4 | Nachfolgemodelle (Qwen3.5-4B/-9B) in den Vergleich aufnehmen | a) jetzt; b) erst nach K4/K5-Ergebnis | b); vorher Lizenz- und Card-Prüfung als eigenes Faktenblatt |
| 5 | Präzisierung im Grundlagendokument, Abschnitt 4.1 (N9) | Änderungsvorschlag durch den Owner des Grundlagendokuments | übernehmen |

Auswirkungen auf das Backlog: PRIV-01 (T20) erhält drei Aufgaben. Erstens wird das Freigabemanifest um den Modell-Digest und die Herkunftsart ergänzt («Hersteller-GGUF» oder «Drittkonvertierung»). Zweitens kommt der Messfaktor `presence_penalty` hinzu. Drittens erhält das Holdout-Korpus Schweizer Varietäts-Tags.

## 8. Quellen (Abruf 14.12.2026, 23:40 bis 23:50 UTC)

- `[F1]` Model Cards und `config.json` (Rohdateien `README.md`, `config.json` im Branch `main`): https://huggingface.co/Qwen/Qwen3-4B, https://huggingface.co/Qwen/Qwen3-8B, https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507, https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507
- `[F2]` Hugging-Face-API (Safetensors-Parameterzahl, `createdAt`, `lastModified`, Commit, Lizenz-Tag): https://huggingface.co/api/models/Qwen/Qwen3-4B (analog für alle genannten Repos, inkl. `Qwen3-4B-AWQ`, `Qwen3-8B-AWQ`)
- `[F3]` Offizielle GGUF-Repos mit Dateigrössen und SHA-256 (API mit `blobs=true`) und deren Cards: https://huggingface.co/Qwen/Qwen3-4B-GGUF, https://huggingface.co/Qwen/Qwen3-8B-GGUF (Repo-Stand vom 21.05.2025)
- `[F4]` Repo-Liste des Herstellers: https://huggingface.co/api/models?author=Qwen&search=Qwen3-4B und …&search=Qwen3-8B; HTTP 401 für `Qwen/Qwen3-8B-Instruct-2507`, `Qwen/Qwen3-4B-Instruct-2507-GGUF`, `Qwen/Qwen3-4B-Thinking-2507-GGUF`
- `[F5]` Ollama-Library, Tags: https://ollama.com/library/qwen3/tags
- `[F6]` Ollama-Registry, Manifeste sowie Lizenz-, Params- und Template-Layer: https://registry.ollama.ai/v2/library/qwen3/manifests/4b-instruct-2507-q4_K_M (analog `4b-instruct-2507-q8_0`, `8b-q4_K_M`, `8b-q8_0`, `4b-q4_K_M`)
- `[F7]` Qwen3 Technical Report, arXiv 2505.09388 (v1 vom 14.05.2025), Tabellen 25, 27, 34, 36, 37: https://arxiv.org/abs/2505.09388, https://arxiv.org/html/2505.09388v1
- `[F8]` Studie `[Q18]` des Grundlagendokuments, nur Erreichbarkeit geprüft: https://aclanthology.org/2026.findings-emnlp.1398/
- `[F9]` EuroEval, Ranglisten für generative Modelle DE/FR/IT (Rohdaten der Ranglisten-CSV, Metrikbezeichnungen aus dem Seiten-Bundle): https://euroeval.com/leaderboards/german, …/french, …/italian, https://euroeval.com/llms.txt, https://euroeval.com/leaderboards-csv/german_generative.csv
- `[F10]` Neuere Modelle des Herstellers: https://huggingface.co/api/models?author=Qwen&sort=createdAt&direction=-1&limit=120; https://huggingface.co/api/models/Qwen/Qwen3.5-4B, …/Qwen3.5-9B, …/Qwen3Guard-Gen-4B, …/Qwen3Guard-Gen-8B, …/Qwen3-4B-SafeRL, …/Qwen3-VL-4B-Instruct, …/Qwen3-VL-8B-Instruct, …/Qwen4-35B-A3B; https://ollama.com/library/qwen3.5
- `[F11]` Grundlagendokument: `docs/architecture/lokale-ki-architektur.md`, Abschnitte 4.1, 5, 10, 13, 17
- `[F12]` Master-Spezifikation v0.2, §02, §03, §08, §10 (nicht im Repo)

Nicht verifiziert und im Text markiert: Lizenz der MLX-Repos; Entitätstypen der EuroEval-NER-Datensätze; Quantisierung der EuroEval-Läufe; Ladbarkeit von Ollama-Blobs in `llama-server`; genaue Veröffentlichungsdaten der Ollama-Artefakte.
