# Kandidatenliste lokaler Modelle für den Klassifizierer-Spike

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag, §03 «Lokaler KI-Classifier» und «Modellvergleich vor Pilot», §08 «Local AI Deployment», §10 T15/T20, §12 «Erster Sprint»

Rolle: ML-Rechercheur, Team Gateway AI. Arbeitspaket `kandidatenliste` im Teilbereich «Recherche: kleine lokale Modelle».

## 1. Zweck und Grenzen

1. Dieses Dokument leitet einen Kriterienkatalog für lokale Modelle ab, wendet ihn auf 22 bekannte Kandidaten an und schlägt höchstens fünf Kandidaten für den Spike vor.
2. **Es ist eine Vorauswahl nach Papierlage.** Grundlage sind Model Cards, Registry-Metadaten und Lizenzangaben. Es gibt in diesem Dokument keine eigene Messung. Qualität, Latenz und Speicherbedarf liefert ausschliesslich der Spike.
3. **Die Entscheidung fällt erst nach Messung** (Master v0.2 §12: «benchmarke, bevor ein Modell festgelegt wird»; §03: «Wähle das kleinste Modell, das die definierten Abnahmekriterien erfüllt»). Die Aufnahme in die kurze Liste ist kein Qualitätsversprechen.
4. Architektur, Runtime-Vergleich, Span-Verfahren, Benchmark-Matrix K0–K7 und Entscheidungsregel stehen in [`docs/architecture/lokale-ki-architektur.md`](../../architecture/lokale-ki-architektur.md) (im Folgenden «LKA»), Lizenzklassen A/B/X in [`docs/architecture/tech-stack-und-lizenzen.md`](../../architecture/tech-stack-und-lizenzen.md) (im Folgenden «TSL»). Beides wird hier nicht wiederholt, nur ergänzt (Abschnitt 6).
5. Bezug zum Demo-Schnitt D1 (Charter §13): Im Demo ist der lokale Klassifizierer über Ollama optional. D1 braucht keine Modellentscheidung; diese Liste betrifft den Spike und ADR-003.

Konventionen: «ja» = Kriterium nach Quelle erfüllt, «nein» = nach Quelle nicht erfüllt, «offen» = nicht belegbar oder vom Spike zu klären. Quellen `[Sn]` in Abschnitt 8, Abruf jeweils 15.12.2026 (Zürcher Zeit). «Rechnung» = eigene Arithmetik aus belegten Werten, keine Messung.

## 2. Kriterienkatalog

### 2.1 Muss-Kriterien (Ausschluss bei «nein»)

| ID | Kriterium | Prüfregel | Spezifikationsbezug |
|---|---|---|---|
| M1 | Lizenz erlaubt kommerzielle Nutzung | OSI-Lizenz ohne NC/ND (Klasse A oder B nach TSL). Sonderlizenzen mit Nutzungsrichtlinie, Nutzerschwelle oder Zustimmungspflicht gelten als «offen» bis zur juristischen Prüfung | §02 «Endgültige Modellwahl nach … Lizenzprüfung»; §08 «Lizenzen … dokumentieren»; §10 T20 «dokumentierte Lizenz»; §12 «Liste aller Libraries/Modelle inkl. Lizenz» |
| M2 | Lokal und offline betreibbar | Gewichte herunterladbar; Betrieb ohne API, Lizenz-Heartbeat oder Telemetrie; lauffähig ohne Netz | §02 «Keine Cloud-Klassifizierung»; §03 «kein Internet»; §08 Variante B «offline-tauglich»; §10 T15 |
| M3 | Geprüfte Quelle und pinnbarer Digest | Offizielles Repository des Herausgebers mit Commit-Hash bzw. Datei-SHA-256; kein Zwang zu beweglichen Tags | §03 «Modell- und Runtime-Version, Digest … pinnen»; §08 «aus geprüfter Quelle beschaffen … Digests dokumentieren» |
| M4 | DE, EN und FR vom Herausgeber deklariert | Sprache in Model Card oder Registry-Metadaten ausdrücklich genannt; «multilingual» allein genügt nicht | §01 P03 «DE/EN/FR Erkennung»; §03 «Lokaler LLM-Classifier für DE/EN/FR» |
| M5 | Passt auf eine 24-GB-Grafikkarte | Gewichte bei 8 Bit (Rechnung: rund 1 Byte je Parameter) höchstens 16 GB, damit mindestens 8 GB für KV-Cache und Laufzeit bleiben | §03 «RTX 3090 (24 GB VRAM) … Entwicklungsmaschine, sofern Benchmarks dies bestätigen» |

### 2.2 Soll-Kriterien (Rangfolge, kein Ausschluss)

| ID | Kriterium | Prüfregel | Spezifikationsbezug |
|---|---|---|---|
| S1 | IT deklariert | wie M4 | §03 «IT als zusätzliche Ausbauvalidierung» |
| S2 | Eingabefenster reicht für den Chunk-Plan | LLM: ≥ 32'768 Tokens nativ; Encoder: ≥ 512 Tokens bzw. Wörter (Chunk 1'000–1'500 Tokens laut LKA §7 bei Encodern entsprechend kleiner) | §03 «bei Überlänge oder Trunkierung blockieren»; LKA §7 |
| S3 | Ausgabe ohne Freitext | LLM: Betrieb ohne Thinking-Ausgabe möglich; Encoder: Token-Offsets aus dem Tokenizer | §03 «Keine freie Textantwort … Ausgabe strikt als begrenztes Schema»; LKA GAP-LAI-01 |
| S4 | Standardarchitektur ohne Fremdcode | Lädt ohne `trust_remote_code`; für LLM GGUF-Weg über llama.cpp/Ollama vorhanden | §04 Supply Chain; §08 «freigegebenes Registry» |
| S5 | CPU-fähig | ≤ 1 Mrd. Parameter (Encoder) | §03 «kleinstes Modell»; LKA §13 Entscheidungsregel «keine GPU vor GPU» |
| S6 | Aktualität und Pflege | letzte Änderung im Repository innerhalb von 18 Monaten vor Dezember 2026 | §12 «Securitystatus und Update-Strategie» |
| S7 | In der Spezifikation genannt | Qwen3 4B/8B, «kleineres spezialisiertes NER-Modell», Presidio | §02, §03 |

**Annahme:** Die Schwelle «16 GB Gewichte» in M5 und «18 Monate» in S6 sind Arbeitswerte dieses Pakets, keine Vorgaben der Spezifikation.

## 3. Kandidaten und Fakten

### 3.1 Kleine Sprachmodelle (generativ)

| Nr. | Kandidat (Repo) | Lizenz | Sprachen laut Herausgeber | Parameter | Kontext nativ | Letzte Änderung | Quelle |
|---|---|---|---|---|---|---|---|
| L1 | `Qwen/Qwen3-4B-Instruct-2507` | Apache-2.0 | Card: Mehrsprachigkeit allgemein, keine Liste; Familie «100+ languages» | 4.02 Mrd. | 262'144 | 17.09.2025 | [S1][S2] |
| L2 | `Qwen/Qwen3-8B` | Apache-2.0 | «100+ languages and dialects», keine Liste | 8.19 Mrd. | 32'768 (131'072 mit YaRN) | 26.07.2025 | [S1][S3] |
| L3 | `Qwen/Qwen3.5-4B` | Apache-2.0 | «201 languages and dialects», keine Liste | 4.66 Mrd. | 262'144 | 02.03.2026 | [S1][S4] |
| L4 | `swiss-ai/Apertus-8B-Instruct-2509` | Apache-2.0 plus «Acceptable Use Policy» im Gate-Text | «1811 natively supported languages», keine Liste im Tag | 8.05 Mrd. | 65'536 | 17.07.2026 | [S1][S5] |
| L5 | `HuggingFaceTB/SmolLM3-3B` | Apache-2.0 | Card: en, fr, es, de, it, pt; Registry-Tag ohne `de` | 3.08 Mrd. | 65'536 (128k mit YaRN) | 10.09.2025 | [S1][S6] |
| L6 | `microsoft/Phi-4-mini-instruct` | MIT | u. a. en, de, fr, it (23 Sprachen im Tag) | 3.84 Mrd. | 131'072 | 10.12.2025 | [S1][S7] |
| L7 | `ibm-granite/granite-3.3-8b-instruct` | Apache-2.0 | 12 Sprachen inkl. en, de, fr, it | 8.17 Mrd. | 131'072 | 12.05.2025 | [S1][S8] |
| L8 | `google/gemma-3-4b-it` | Sonderlizenz `gemma`, Zugang nach Freigabe | im Tag nicht angegeben | 4.30 Mrd. | offen | 21.03.2025 | [S1] |
| L9 | `meta-llama/Llama-3.2-3B-Instruct` | Sonderlizenz `llama3.2`, Zugang nach Freigabe | en, de, fr, it, pt, hi, es, th | 3.21 Mrd. | offen | 24.10.2024 | [S1] |
| L10 | `mistralai/Ministral-8B-Instruct-2410` | Mistral AI Research License (MRL-0.1) | en, fr, de, es, it, pt, zh, ja, ru, ko | 8.02 Mrd. | 32'768 | 31.07.2025 | [S1][S9] |
| L11 | `utter-project/EuroLLM-9B-Instruct` | Apache-2.0, Zugang nach Registrierung | 35 Sprachen inkl. en, de, fr, it | 9.15 Mrd. | offen (Card nicht abrufbar) | 06.12.2026 | [S1] |

### 3.2 GLiNER-artige Modelle (Span-Extraktion mit frei wählbaren Labels)

| Nr. | Kandidat | Lizenz | Sprachen | Grösse | Eingabe / Spanbreite | Letzte Änderung | Quelle |
|---|---|---|---|---|---|---|---|
| G1 | `urchade/gliner_multi_pii-v1` | Apache-2.0 | en, fr, de, es, pt, it | mDeBERTa-v3-base | `max_len` 384, `max_width` 12, `max_types` 25 | 20.04.2024 | [S1][S10] |
| G2 | `knowledgator/gliner-x-base` | Apache-2.0 | 22 Sprachen inkl. en, de, fr, it | 494 Mio. | `max_len` 1'024, `max_width` 12 | 29.04.2026 | [S1][S10] |
| G3 | `fastino/gliner2-privacy-filter-PII-multi` | Apache-2.0 | en, fr, es, de, it, pt, nl | 307 Mio. (Safetensors; Card: 205 Mio.) | `max_len` nicht gesetzt, `max_width` 8; 42 PII-Labels | 08.12.2026 | [S1][S10][S11] |
| G4 | `nvidia/gliner-PII` | NVIDIA-Sonderlizenz (`other`) | en | offen | offen | 07.12.2025 | [S1], LKA [Q13] |

### 3.3 Token-Klassifikatoren für PII

| Nr. | Kandidat | Lizenz | Sprachen | Grösse | Eingabefenster | Letzte Änderung | Quelle |
|---|---|---|---|---|---|---|---|
| T1 | `bardsai/eu-pii-anonimization-multilang-v3` | Apache-2.0 | 24 EU-Sprachen inkl. en, de, fr, it | 308 Mio. (ModernBERT) | 8'192 Tokens | 27.10.2026 | [S1][S12] |
| T2 | `OpenMed/privacy-filter-multilingual-v2` | Apache-2.0 | 16 inkl. en, de, fr, it | 1.40 Mrd. | 128'000 (Basis); `initial_context_length` 4'096 | 03.07.2026 | [S1][S12] |
| T3 | `openai/privacy-filter` | Apache-2.0 | Tag leer; Card: Training englisch (LKA: «Primarily English») | 1.40 Mrd. | 128'000 | 22.04.2026 | [S1][S12] |
| T4 | `iiiorg/piiranha-v1-detect-personal-information` | CC BY-NC-ND 4.0 | en, it, fr, de, nl, es | 278 Mio. | offen | 01.11.2025 | [S1] |

### 3.4 Presidio mit spaCy

| Nr. | Kandidat | Version | Lizenz | Sprache | Grösse | Stand | Quelle |
|---|---|---|---|---|---|---|---|
| P1 | `presidio-analyzer` + `de_core_news_lg` + `fr_core_news_lg` + `en_core_web_lg` | 2.2.366 / Modelle 3.8.0 | MIT (Presidio, DE, EN); FR: LGPL-LR | de, fr, en | DE 541 MB, FR 545 MB | Presidio 27.10.2026, spaCy 3.8.21 vom 09.12.2026 | [S13][S14] |
| P2 | `it_core_news_lg` | 3.8.0 | CC BY-NC-SA 3.0 | it | offen | Modellgeneration 3.8.0 | [S14] |
| P3 | `xx_ent_wiki_sm` | 3.8.0 | MIT | mehrsprachig (WikiNER) | 11 MB (LKA [Q15]) | HF-Spiegel 10.10.2023 | [S1], LKA [Q15] |

## 4. Bewertungstabelle

Lesart: ja / nein / offen; Quellen wie in Abschnitt 3, M5 als Rechnung aus der Parameterzahl. «–» = Kriterium für die Klasse nicht anwendbar.

| Nr. | M1 Lizenz | M2 offline | M3 Digest | M4 DE/EN/FR | M5 24 GB | S1 IT | S2 Fenster | S3 kein Freitext | S4 Standard | S5 CPU | S6 aktuell | Ergebnis |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L1 | ja | ja | ja | offen (keine Liste) | ja (≈4 GB) | offen | ja | ja (nur Non-Thinking) | ja | – | ja | kurze Liste (S7) |
| L2 | ja | ja | ja | offen (keine Liste) | ja (≈8.2 GB) | offen | ja | ja (abschaltbar, LKA §4.1) | ja | – | ja | kurze Liste (S7) |
| L3 | ja | ja | ja | offen | ja (≈4.7 GB) | offen | ja | offen (Thinking-Steuerung nicht geprüft) | offen (multimodal) | – | ja | zurückgestellt |
| L4 | offen (AUP) | ja | ja | offen | ja (≈8.1 GB) | offen | ja | offen | offen (neue Aktivierung xIELU; llama.cpp-Unterstützung UNVERIFIZIERT) | – | ja | zurückgestellt |
| L5 | ja | ja | ja | ja (Card), Tag widersprüchlich | ja (≈3.1 GB) | ja | ja | ja (Thinking per Default an, abschaltbar mit `enable_thinking`/`/no_think` [S6]) | ja | – | ja | Nachrücker |
| L6 | ja | ja | ja | ja | ja (≈3.8 GB) | ja | ja | ja (Card nennt keinen Thinking-Modus [S7]) | ja | – | ja | Nachrücker |
| L7 | ja | ja | ja | ja | ja (≈8.2 GB) | ja | ja | ja (Thinking nur über Template-Schalter `thinking=True` [S8]) | ja | – | ja | Nachrücker |
| L8 | offen (Sonderlizenz) | ja | ja | offen | ja (≈4.3 GB) | offen | offen | offen | offen (multimodal) | – | ja | zurückgestellt |
| L9 | offen (Sonderlizenz) | ja | ja | ja | ja (≈3.2 GB) | ja | offen | ja | ja | – | nein | zurückgestellt |
| L10 | **nein** (Research License) | ja | ja | ja | ja (≈8 GB) | ja | ja | ja | ja | – | ja | ausgeschlossen |
| L11 | ja | ja | ja | ja | ja (≈9.2 GB) | ja | offen | offen | offen | – | ja | zurückgestellt |
| G1 | ja | ja | ja | ja | ja | ja | nein (384) | ja | ja | ja | nein | Nachrücker |
| G2 | ja | ja | ja | ja | ja | ja | ja | ja | ja | ja | ja | zurückgestellt |
| G3 | ja | ja | ja | ja | ja | ja | offen | ja | ja (Paket `gliner2`) | ja | ja | kurze Liste |
| G4 | offen (Sonderlizenz) | ja | ja | **nein** (nur en) | ja | nein | offen | ja | ja | offen | ja | ausgeschlossen |
| T1 | ja | ja | ja | ja | ja | ja | ja | ja | ja | ja | ja | kurze Liste |
| T2 | ja | ja | ja | ja | ja (≈1.4 GB) | ja | ja | ja | **nein** (`trust_remote_code`) | nein | ja | Nachrücker |
| T3 | ja | ja | ja | **nein** (Training englisch) | ja | nein | ja | ja | offen | nein | ja | ausgeschlossen |
| T4 | **nein** (NC-ND) | ja | ja | ja | ja | ja | offen | ja | ja | ja | ja | ausgeschlossen |
| P1 | ja (FR: Klasse B) | ja | ja (Wheel-Hash) | ja (je Sprache ein Modell) | ja | – (P2) | ja | ja | ja | ja | ja | kurze Liste (S7) |
| P2 | **nein** (NC-SA) | ja | ja | – | ja | ja | ja | ja | ja | ja | nein | ausgeschlossen |
| P3 | ja | ja | ja | offen (nur «multilingual») | ja | offen | ja | ja | ja | ja | nein | zurückgestellt |

Zur Einstufung von L1 und L2 bei M4: Die Qwen-Cards nennen keine Sprachliste, nur «100+ languages». Nach der Prüfregel ist M4 damit «offen», nicht «ja». Beide bleiben auf der kurzen Liste, weil die Spezifikation sie ausdrücklich vorschlägt (§02, §03) und der Spike die Sprachtauglichkeit je Sprache misst. **Änderungsvorschlag:** In ADR-003 festhalten, dass die Spec-Kandidaten von M4 ausgenommen sind und M4 durch Messung je Sprache ersetzt wird.

## 5. Ergebnis

### 5.1 Kurze Liste für den Spike (5 Kandidaten)

| Rang | Kandidat | Klasse | Rolle im Spike (LKA §13) | Begründung | Vom Spike zu liefern |
|---|---|---|---|---|---|
| 1 | L1 Qwen3-4B-Instruct-2507 | kleines LLM | K4, K6 | Spec-Kandidat; kein Thinking-Modus, damit eine Fehlerquelle weniger (LKA §4.1) | Recall/Precision je Sprache, p50/p95, Spitzen-VRAM |
| 2 | L2 Qwen3-8B, Thinking aus | kleines LLM | K5, K7 | Spec-Kandidat; grössere Referenz | wie oben; Abstand zu L1 |
| 3 | G3 gliner2-privacy-filter-PII-multi | GLiNER-artig | K2 | einziger GLiNER-Kandidat mit PII-Finetune, DE/FR/IT deklariert, Pflege 12/2026, CPU-tauglich | Eingabegrenze (`max_len` nicht gesetzt), Recall für Adressen bei `max_width` 8 |
| 4 | T1 eu-pii-anonimization-multilang-v3 | Token-Klassifikator | K3 | Standardarchitektur ohne Fremdcode, 8'192 Tokens, DE/FR/IT deklariert, CPU-tauglich | Qualität auf Schweizer Formaten; Herstellerbenchmarks sind nicht unabhängig bestätigt |
| 5 | P1 Presidio + spaCy DE/EN/FR | Presidio/spaCy | K1 | in §02 genannt; klassische Baseline; MIT bzw. LGPL-LR | DE/FR-Recall gegenüber Encodern |

Pflicht unabhängig von dieser Liste: **K0 «nur Regeln»** (Master v0.2 §02 «Python-Regeln … obligatorisch»; LKA §13).

### 5.2 Ausdrückliche Alternative ohne General-Purpose-LLM (Master v0.2 §12)

| Variante | Zusammensetzung | Hardware | Einschränkung |
|---|---|---|---|
| A-NER | K0 Regeln + G3 oder T1 (besserer Messwert) | CPU (zu messen, LKA HYP-LAI-09) | keine Kontext- und Risikoklassifikation (`HIGH_RISK`, `CONFIDENTIAL`); externe Route nur, wenn die Policy unklassifizierten Inhalt sperrt bzw. auf freigegebene Low-Risk-Workflows begrenzt (LKA §13) |
| A-Presidio | K0 Regeln + P1 | CPU | wie A-NER; zusätzlich LGPL-LR-Auflage für FR klären |

### 5.3 Nachrücker (in dieser Reihenfolge, falls ein Kandidat der kurzen Liste ausfällt)

| Nachrücker | Ersetzt | Grund für Nachrang |
|---|---|---|
| L6 Phi-4-mini-instruct | L1 oder L2 | erfüllt alle Muss-Kriterien mit MIT-Lizenz und deklarierten Sprachen; nicht in der Spec genannt, deshalb nur als zweite LLM-Familie, wenn Qwen an M4-Messung scheitert |
| L7 Granite-3.3-8B-Instruct | L2 | Muss-Kriterien erfüllt; letzte Änderung 05/2025; nicht in der Spec |
| L5 SmolLM3-3B | L1 | Thinking per Default an (abschaltbar); Widerspruch zwischen Card (de) und Registry-Tag (ohne de) |
| T2 privacy-filter-multilingual-v2 | T1 | `trust_remote_code` und 1.4 Mrd. Parameter; nur nach Code-Review des Wrappers |
| G1 gliner_multi_pii-v1 | G3 | Eingabe 384 Wörter, Stand 04/2024 |

### 5.4 Zurückgestellt und ausgeschlossen

| Kandidat | Status | Grund |
|---|---|---|
| L3 Qwen3.5-4B | zurückgestellt | multimodal (Bildeingang vergrössert die Angriffsfläche ohne Nutzen), Thinking-Steuerung nicht geprüft; erst nach dem Qwen3-Vergleich |
| L4 Apertus-8B-Instruct-2509 | zurückgestellt | Acceptable Use Policy zusätzlich zur Apache-Lizenz juristisch prüfen; neue Architektur, GGUF-Unterstützung UNVERIFIZIERT (Modellwissen); für Schweizer Sprachen fachlich interessant, deshalb als Kandidat für eine zweite Runde vormerken |
| L8 gemma-3-4b-it | zurückgestellt | Sonderlizenz mit Nutzungsrichtlinie (Inhalt UNVERIFIZIERT (Modellwissen)), Zugang nach Freigabe, multimodal |
| L9 Llama-3.2-3B-Instruct | zurückgestellt | Sonderlizenz mit Bedingungen (Inhalt UNVERIFIZIERT (Modellwissen)), letzte Änderung 10/2024 |
| L11 EuroLLM-9B-Instruct | zurückgestellt | Model Card ohne Registrierung nicht abrufbar; Kontextfenster und Ausgabeverhalten offen |
| G2 gliner-x-base | zurückgestellt | generisches NER ohne PII-Finetune; G3 deckt die Klasse ab |
| P3 xx_ent_wiki_sm | zurückgestellt | Sprachen nicht einzeln deklariert; nur als Notlösung für Sprachmischung |
| L10 Ministral-8B-Instruct-2410 | ausgeschlossen | M1: Research License, kommerzielle Nutzung nur mit gesonderter Lizenz [S9] |
| G4 nvidia/gliner-PII | ausgeschlossen | M4: nur Englisch; Sonderlizenz |
| T3 openai/privacy-filter | ausgeschlossen | M4: englisches Training; mehrsprachige Ableitung T2 bleibt Nachrücker |
| T4 piiranha-v1 | ausgeschlossen | M1: CC BY-NC-ND 4.0 |
| P2 it_core_news_lg | ausgeschlossen | M1: CC BY-NC-SA 3.0 (deckt sich mit LKA E8, TSL Klasse X) |

## 6. Ergänzungen und Korrekturen zu LKA

| Nr. | LKA-Stelle | Befund dieses Pakets | Art |
|---|---|---|---|
| 1 | §13 K2 nennt zwei GLiNER-, K3 zwei Token-Kandidaten | auf je einen reduzieren (G3, T1), die anderen als Nachrücker; spart zwei Spike-Läufe | Änderungsvorschlag |
| 2 | §4.2 `fastino/…-PII-multi`: «Eingabelänge nicht geprüft» | `gliner_config.json`: `max_len` nicht gesetzt, `max_width` 8, Encoder `microsoft/mdeberta-v3-base` [S10]; wirksame Grenze offen | Ergänzung |
| 3 | §4.3 spaCy-Lizenzen «im Track stack zu bestätigen» | Generation 3.8.0 bestätigt: DE MIT, FR LGPL-LR, IT CC BY-NC-SA 3.0; DE-Trainingskorpus TIGER «commercial (licensed by Explosion)» [S14]. Grössen 3.8.0: DE 541 MB, FR 545 MB (LKA nennt 3.7.0-Werte) | Korrektur/Ergänzung |
| 4 | §4.1 Sprachen | Qwen3-4B-Instruct-2507-Card enthält keine eigene Sprachliste [S2]; M4 nach Papierlage offen | Ergänzung |
| 5 | §4.2 fehlt | weitere kleine LLM mit offener Lizenz (L4–L7, L11) und deren Einstufung | Ergänzung |

## 7. Aktualität

Stand der Recherche: 15.12.2026. Die Spalte «Letzte Änderung» ist das Feld `lastModified` der Hugging-Face-API [S1]; sie zeigt Repository-Änderungen (auch reine Card-Änderungen), nicht zwingend neue Gewichte. Vor dem Spike wird für jeden Kandidaten der Commit-Hash festgehalten (Kurzform aus [S1]):

| Kandidat | Commit | Kandidat | Commit |
|---|---|---|---|
| L1 | `cdbee75f17c0` | G3 | `bb79244e189b` |
| L2 | `b968826d9c46` | T1 | `091984b5fbce` |
| L6 | `cfbefacb9925` | T2 | `0d0c0430fa38` |
| L7 | `51dd4bc2ade4` | G1 | `1fcf13e85f4e` |

Hinweis: Repositories ändern sich laufend (G3 zuletzt am 08.12.2026). Massgebend für den Spike ist der beim Bezug gepinnte Commit, nicht diese Tabelle.

## 8. Quellen (Abruf 15.12.2026)

- [S1] Hugging-Face-Model-API, Felder `cardData.license`, `cardData.language`, `safetensors.total`, `lastModified`, `gated`, `sha`: `https://huggingface.co/api/models/<repo>` für alle Repos aus Abschnitt 3
- [S2] `https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507` (README, `config.json`: `max_position_embeddings` 262144)
- [S3] `https://huggingface.co/Qwen/Qwen3-8B` (README: «32,768 natively and 131,072 tokens with YaRN», «100+ languages and dialects»)
- [S4] `https://huggingface.co/Qwen/Qwen3.5-4B` (README: «201 languages and dialects», Kontext 262'144)
- [S5] `https://huggingface.co/swiss-ai/Apertus-8B-Instruct-2509` (README inkl. `extra_gated_prompt` «Apertus LLM Acceptable Use Policy 1.0», Kontext 65'536)
- [S6] `https://huggingface.co/HuggingFaceTB/SmolLM3-3B` (README: «6 natively supported (English, French, Spanish, German, Italian, and Portuguese)»)
- [S7] `https://huggingface.co/microsoft/Phi-4-mini-instruct` (README, MIT, 128K Kontext, «broad multilingual commercial and research use»)
- [S8] `https://huggingface.co/ibm-granite/granite-3.3-8b-instruct` (README: 12 Sprachen, 128K)
- [S9] `https://huggingface.co/mistralai/Ministral-8B-Instruct-2410` (README: `license_name: mrl`, Lizenztext «Mistral AI Research License»), Lizenz `https://mistral.ai/licenses/MRL-0.1.md`
- [S10] `gliner_config.json` der Repos G1, G2, G3: `https://huggingface.co/<repo>/raw/main/gliner_config.json`
- [S11] `https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi` (README: «42 entity types and 7 languages», «205M parameters»)
- [S12] Model Cards und `config.json`: `https://huggingface.co/bardsai/eu-pii-anonimization-multilang-v3`, `https://huggingface.co/OpenMed/privacy-filter-multilingual-v2`, `https://huggingface.co/openai/privacy-filter`
- [S13] PyPI: `https://pypi.org/pypi/presidio-analyzer/json` (2.2.366, MIT, 27.10.2026), `https://pypi.org/pypi/spacy/json` (3.8.21, 09.12.2026), `https://pypi.org/pypi/gliner2/json` (2.2.0, Apache-2.0, 20.11.2026)
- [S14] spaCy-Modellmetadaten: `https://raw.githubusercontent.com/explosion/spacy-models/master/meta/de_core_news_lg-3.8.0.json`, `…/fr_core_news_lg-3.8.0.json`, `…/it_core_news_lg-3.8.0.json`

Nicht geprüft und markiert: Inhalt der Gemma- und Llama-Sonderlizenzen; GGUF-Unterstützung für Apertus; Thinking-Steuerung von Qwen3.5; wirksame Eingabegrenze von G3; Kontextfenster von L8, L9 und L11.

## 9. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| O1 | M4 für Spec-Kandidaten ohne Sprachliste | (a) ausnehmen und durch Messung ersetzen; (b) streng anwenden und Qwen ausschliessen | (a) per ADR-003 |
| O2 | Sonderlizenzen (Gemma, Llama, Apertus-AUP) | (a) juristisch prüfen und ggf. zweite Runde; (b) grundsätzlich nur OSI-Lizenzen | (b) für den MVP; (a) nur bei Nichterfüllung aller Apache/MIT-Kandidaten. Rechtliche Prüfung erforderlich |
| O3 | Zweite LLM-Familie im Spike | (a) nur Qwen; (b) zusätzlich L6 Phi-4-mini | (a) im ersten Lauf, (b) wenn L1/L2 eine Sprache verfehlen |
| O4 | Eingabegrenze von G3 | im Spike mit Überlängen-Fixture bestimmen | Pflichtmessung vor K2-Bewertung |
| O5 | FR über spaCy (LGPL-LR) | (a) als Baseline zulassen; (b) nur Encoder | (a) nur für den Benchmark, keine Weitergabe an On-Prem-Kunden vor Prüfung |

Auswirkungen auf das Backlog: LAI-01 (ADR-003) übernimmt O1–O3; LAI-02 (Benchmark-Harness) misst die fünf Kandidaten der kurzen Liste plus K0; LAI-09 (Modellbeschaffung) pinnt die Commits aus Abschnitt 7; LIC-03 (juristische Prüfung, TSL) erhält O2 und O5.
