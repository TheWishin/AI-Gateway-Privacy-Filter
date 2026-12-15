# ADR-003: Lokale Inferenz: Detector-Port, Inferenzadapter, Laufzeit, Modellqualität und Modelllizenzen

Version 0.1 (Entwurf Konzeptionsphase) · 15.12.2026 · Team Gateway AI — Local-AI/ML Engineer · Bezug: Master-Spezifikation v0.2

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team) Stufe 1, Stufe 2 nach Benchmark |
| Datum des Entscheids | Stufe 1: 15.12.2026 (Team), Freigabe am Phasentor 1 offen; Stufe 2: offen, Nachtrag nach dem Benchmark (LAI-02) |
| Ticket | ARCH-01 (Master v0.2 §11), PRIV-01, LAI-01; Umsetzung D1-06, LAI-03, LAI-04, LAI-08, LAI-09 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Inferenz als eigener Dienst), ADR-008 (Modell-Bundle), ADR-009 (Fundstellen des Klassifikators, geplant), ADR-014 (Kern und Ports), ADR-015 (Regel-Engine, Vereinigung), ADR-016 (Sprachen), ADR-019 (Beobachtbarkeit), ADR-023 (Abweichung AB-7) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Local-AI/ML Engineer |
| Beteiligte Fachrollen | Software-Architekt, Security Engineer, Privacy Engineer, DevOps/Platform Engineer, Performance/Capacity Engineer, QA/Test Engineer, Supply-Chain/Lizenz-Analyst |
| Annahme durch | Chefarchitekt/PO (kein Entscheid, den die Spezifikation dem Auftraggeber vorbehält); die Modellfreigabe in Stufe 2 zusätzlich nach Review durch Security Engineer und Privacy Engineer |

## Kontext

Zu entscheiden ist, wie das lokale Modell an die Privacy Engine angebunden wird, welche Laufzeit in Entwicklung, Demo und Pilot läuft, mit welchen festen Parametern sie aufgerufen wird, wie das Modell gewählt und gepinnt wird und welche Modelllizenzen zulässig sind. Der Entscheid ist jetzt nötig, weil D1-06 heute den optional zuschaltbaren Ollama-Klassifizierer baut und dessen Verhalten im Fehlerfall vor der ersten Codezeile feststehen muss. Die Modellwahl selbst lässt sich ohne Messung auf Referenzhardware nicht belegen; der ADR wird deshalb zweistufig geführt (`docs/adr/README.md`, Engineering-Handbuch Abschnitt 13).

Betroffene Stellen:

- Master v0.2 §02 «Stack-Vorschlag», «ADRs (vor Build)»; §03 «Lokaler KI-Classifier — verbindliche Implementierung», «Detector-Port», «Verarbeitungsstrategie», «Modellvergleich vor Pilot», «Detektion», «Fail closed»; §08 «Local AI Deployment», «Initiale technische Ziele»; §10 T16 bis T20 und «Erkennungsbenchmark».
- Charter §3 Leitplanken 1 bis 3, §5 H3 und H4, §13 Zeile «Erkennung»; ADR-023 AB-7.
- `docs/architecture/lokale-ki-architektur.md` (GAP-LAI-01 bis -13, INV-LAI-01 bis -10, RISK-LAI-01 bis -09, Empfehlung Abschnitt 15); `docs/design/pipeline/classifier/port-vertrag.md`, `ausgabeschema-und-validierung.md`, `haertung-gegen-eingebettete-anweisungen.md`; `docs/backlog/release-d1-demo.md` D1-06 und Schnittstelle I-2.

Messbeobachtungen des Spikes (`spikes/local-ai/SETUP.md`; Ollama 0.40.22 im CPU-Container, 14.12.2026 23:45 bis 15.12.2026 00:10 MEZ; Einzelmessungen, nicht die Zielhardware):

| Nr. | Beobachtung | Folge |
|---|---|---|
| B1 | Der Tag `qwen3:4b` zeigt auf «Qwen3 4B Thinking 2507»; das Template hängt immer `<think>` an, `think:false` ohne `format` liefert Denktext im Feld `content`. `qwen3:4b-instruct` (Instruct 2507) antwortet mit und ohne `think:false` direkt mit JSON | Demo-Kandidat `qwen3:4b-instruct`; Pinning per Digest, nie per Tag |
| B2 | Ohne `"truncate": false` kürzt Ollama einen überlangen Prompt je nach Template stillschweigend (HTTP 200, `prompt_eval_count` 258 bei rund 1'170 Prompt-Tokens); mit `truncate:false` oder `shift:false` folgt HTTP 400 | beide Felder Pflicht; Überlänge zusätzlich vor dem Aufruf sperren |
| B3 | Ohne `OLLAMA_NO_CLOUD=1` verbindet sich der Dienst beim Start mit `ollama.com:443` und plant alle rund 4 h eine Wiederholung; mit der Variable keine Verbindung in 25 s, ein Timer wird trotzdem geplant, das Verhalten nach 4 h ist nicht beobachtet | Variable Pflicht; sie ist kein Nachweis für «kein Egress» |
| B4 | Der Runner hält KV-Zustände früherer Anfragen im Arbeitsspeicher (Prompt-Cache, Limit 8'192 MiB) und wertet identische Prompts nicht neu aus. Ollama 0.40.22 nennt dafür in `--help` keinen Schalter; der Runner selbst kennt `--cache-ram 0` und `--no-cache-prompt` | verletzt T18 ausserhalb von D1; Grund gegen Ollama im Pilot |
| B5 | Kein Prompt-Inhalt im Server-Log auf INFO, DEBUG und TRACE; `OLLAMA_DEBUG_LOG_REQUESTS=1` schreibt vollständige Request-Bodies auf die Platte | Variable verboten |
| B6 | Runner-Port auf `127.0.0.1` ohne Authentisierung; ein Wechsel von `num_ctx` zwischen Anfragen startet den Runner neu | Isolation über das Netz; festes `num_ctx` |

Randbedingungen und Annahmen:

1. Die Referenzhardware (RTX 3090) stand für Messungen nicht zur Verfügung. Latenz, Parallelität und VRAM sind offen und werden nicht aus CPU-Werten hochgerechnet (`lokale-ki-architektur.md` 16).
2. D1 verarbeitet nur synthetische Daten, lokal, mit einem Mandanten (ADR-023). Ohne Modell läuft D1 mit der sichtbar gekennzeichneten Namensheuristik; Gesundheitsangaben werden dann nicht erkannt (AB-7).
3. ANNAHME: Die Vorführung nutzt dieselbe Ollama-Version wie der Spike (0.40.22) und ein vorab bezogenes Modell.

## Entscheidungstreiber

1. Leitplanken: Das Modell klassifiziert nur und hebt nie einen Regeltreffer auf; fail closed ohne Fallback (Master v0.2 «Verbindliche Leitplanken», §03).
2. Rohtext bleibt im Arbeitsspeicher von Gateway und Inferenzdienst: kein Egress, keine Inhalte in Logs, keine requestübergreifenden Caches (§08, T18, T19).
3. Nachweisbar vollständige Prüfung: Überlänge und Trunkierung sperren statt abschneiden (§03).
4. Reproduzierbarkeit: Modell, Runtime, Prompt und Schema gepinnt, Parameter deterministisch (§03, T20).
5. Austauschbarkeit von Runtime, Modell und Detektorvariante ohne Änderung am Kern (Charter H3, ADR-001 Regel 5).
6. Demo D1 am 15.12.2026 abends mit dem vorhandenen Spike-Aufbau.
7. Ressourcenbedarf und Betriebsaufwand: das kleinste Modell, das die Kriterien erfüllt (§03).

## Optionen

### Option A: Spezifikationsvorschlag unverändert

Ollama in allen Umgebungen, Qwen3 4B und 8B über die Standard-Tags, das Modell liefert `start`, `end` und `value` wie im Beispiel von Master v0.2 §03. Am schnellsten lauffähig; übernimmt aber die Befunde B1 bis B4 und das Offset-Problem (`lokale-ki-architektur.md` 6).

### Option B: Getrennter Inferenzadapter, Ollama gehärtet für Entwicklung und Demo, `llama-server` als Zielruntime

Detector-Port im reinen Kern, Transport in einem eigenen Paket. Ollama nur für Entwicklung, Spike und D1, mit festem Profil gegen B1 bis B6. Für Pilot, SaaS und On-Prem `llama-server` (llama.cpp), weil Prompt-Cache, Offline-Betrieb und Zugriffsschutz dort einzeln schaltbar sind. Das Modell liefert Zitate statt Offsets; die Modellwahl fällt nach einem Benchmark.

### Option C: `llama-server` sofort in allen Umgebungen

Wie B, aber auch D1 auf `llama-server`. Die sauberste Linie, im Team aber weder aufgebaut noch gemessen (`SETUP.md` 10 Nr. 11); Chat-Template, Slots und Health liegen in Eigenverantwortung.

### Option D: vLLM als Standardruntime

Höchster Durchsatz durch Continuous Batching. Laut Dokumentation sind Prefix-Cache und Nutzungsstatistik standardmässig aktiv, es gibt keine Mandantenisolation im selben Prozess, GGUF ist experimentell (`lokale-ki-architektur.md` 5).

Regeln plus Encoder-NER (Kaskade) und NER ohne LLM sind keine Alternativen zu diesem Schnitt, sondern Detektorvarianten hinter demselben Port; sie sind Kandidaten in Stufe 2.

## Trade-offs

| Kriterium | A | B | C | D |
|---|---|---|---|---|
| Fail closed, Vollständigkeit | schwach: stille Trunkierung (B2), Thinking-Tag (B1) | gut: Profil und Prüfkette fangen B1 und B2 ab | gut; Context Shift laut Doku standardmässig aus | gut mit Konfiguration |
| Datenschutz (Egress, Logs, Cache) | schwach: Cloud-Abruf (B3), Cache ohne Schalter (B4) | D1 mit dokumentiertem Restrisiko B4; ab Pilot Cache aus | gut: `--offline`, `--no-cache-prompt`, `--cache-ram 0` | Prefix-Cache und Telemetrie abzuschalten; keine Mandantenisolation |
| Fundstellen | Offsets, nach öffentlicher Evidenz unzuverlässig | Zitat plus deterministische Auflösung | wie B | wie B |
| Aufwand bis D1 | gering | gering: Spike-Aufbau vorhanden | mittel, ungemessen | hoch |
| Betrieb SaaS und On-Prem | Registry-Pull, Cloud-Funktionen | ein Binary, dateibasiertes Pinning, offline | wie B | hoher VRAM-Bedarf, erst bei hoher Parallelität sinnvoll |
| Umkehrbarkeit | gering: Offsets im Vertrag | hoch: Runtime nur im Adapter | hoch | mittel |

- **A** verletzt ohne Zusatzmassnahmen §03 («bei Überlänge blockieren») und §08 (Egress, Caches).
- **B** trennt, was bis zum Abend sicher gebaut werden kann, von dem, was erst gemessen werden muss. Nachteil: zwei Runtimes, also zwei Adapter und zwei Testläufe für T16 bis T19.
- **C** ist das Ziel von B ohne Zwischenschritt, ohne eigene Messung aber ein Risiko für den Demo-Termin.
- **D** lohnt sich erst, wenn eine Karte die gemessene Last nicht trägt.

## Entscheid

Gewählt wird **Option B**. A wird verworfen, weil die Standardwerte fail open sind. C wird für D1 verworfen, weil `llama-server` ungemessen ist, und ist zugleich das Ziel für den Pilot. D bleibt für gemessenen Bedarf reserviert.

### Stufe 1: Regeln (verbindlich ab D1)

1. **Detector-Port im reinen Kern.** `LocalClassifier.classify(text, context) -> DetectionResult` liegt in `gw_privacy` (D1: Schnittstelle I-2; Ausbau nach `port-vertrag.md` mit LAI-03). Der Port erhält nur die normalisierte Analyseansicht eines Feldes und die erlaubten Kategorien, keine Mandanten-, Actor- oder Request-Daten und kein Anbieter-Token. Prompt, Prüfkette V01 bis V12 (`ausgabeschema-und-validierung.md`) und Zitatauflösung laufen in der Port-Implementierung im Kern, ohne I/O ausser dem Adapteraufruf. Implementierungen in D1: Namensheuristik (`source="heuristic"`), Modellklassifizierer, skriptbarer Testklassifizierer.
2. **Inferenzadapter getrennt.** Das Protokoll `InferenceAdapter.infer(InferenceRequest) -> InferenceEnvelope` ist im Kern definiert und in `packages/inference` (`gw_inference`) implementiert. Der Adapter spricht nur die konfigurierte interne Adresse an (keine Redirects, keine Proxy-Variablen), nutzt nur den Inferenzendpunkt sowie lesende Versions- und Modellabfragen, kennt keinen Pull-, Create- oder Delete-Aufruf und lädt zur Laufzeit kein Modell. Er liefert Rohausgabe und Umschlag der Runtime, parst und repariert nichts, verwirft Denktext ungelesen und schreibt keine Logs; technische Zähler gibt er nur über den Umschlag weiter.
3. **Ein Feld, ein Aufruf, kein Zustand.** Genau eine Systemnachricht und eine Nutzernachricht, keine Tools, kein Verlauf. Der Nutzertext ist Datum, nie Anweisung (Prompt nach `haertung-gegen-eingebettete-anweisungen.md`, versioniert als `prompt_version`). Die Spracherkennung liegt in der Engine (ADR-016).
4. **Modell gepinnt.** Die Konfiguration nennt Modellname und Digest. Start- und Readiness-Prüfung vergleichen den von der Runtime gemeldeten Digest; fehlt das Modell oder weicht der Digest ab, ist der Klassifizierer nicht bereit (`ModelPinMismatch`), und jede Anfrage, die ihn braucht, endet mit 503. Demo-Kandidat ist `qwen3:4b-instruct` (Qwen3 4B Instruct 2507, Q4_K_M, Apache-2.0), Digest laut `/api/tags` `0edcdef3…`, GGUF-SHA-256 `85e4a5b7…` (vollständige Werte in `SETUP.md` 5). Nicht zulässig ist `qwen3:4b` (B1). Der Demo-Kandidat ist keine Modellfreigabe für den Pilot.
5. **Fundstellen per Zitat.** Das Modell liefert je Fund nur `type` und das wörtliche `quote` (Schema `ausgabeschema-und-validierung.md` 2.2, ohne Offsets und ohne Konfidenz). Die Engine bestimmt die Positionen deterministisch auf der Analyseansicht und markiert alle Vorkommen. Vom Modell gelieferte Offsets werden nie verwendet; ein Feld `start` oder `end` ist ein Zusatzfeld und sperrt. Ein nicht auffindbares Zitat sperrt (`UnresolvableSpan`). Die Auflösungsleiter regelt ADR-009.
6. **Fail closed.** Timeout, Transport- oder HTTP-Fehler, Schemafehler, nicht auflösbares Zitat, Überlänge, Abschlussgrund ungleich `stop`, erreichtes Ausgabelimit und `status` ungleich `complete` führen nie zu «keine Treffer» (D1: `status = incomplete` nach I-2; ab LAI-03: `ClassifierError` nach `port-vertrag.md` 3). Technische Störungen enden mit 503 `PRIVACY_UNAVAILABLE`, unbrauchbare Resultate mit einer Sperre ohne Anbieteraufruf (403 `POLICY_BLOCKED`). Inhaltliche Fehler werden nie wiederholt, Transportfehler vor Antwortbeginn höchstens einmal innerhalb der Deadline. Es gibt keinen Rückfall auf die Heuristik oder einen anderen Klassifizierer.
7. **Das Modell hebt nie einen Regeltreffer auf.** Modellbefunde sind zusätzliche Kandidaten. Der Rule Scanner läuft immer und unabhängig; bei Überlappung gelten stärkste Aktion, dann längster Span (ADR-015 U3, U4). Entscheiden darf nur die Policy Engine; Selbstauskünfte des Modells (`status: complete`, Konfidenz) sind nie ein Freigabegrund.
8. **Laufzeit.** Ollama nur für Entwicklung, Spike und D1, mit dem Profil unten. Zielruntime für Pilot, SaaS und On-Prem ist `llama-server`, gepinnt per Image-Digest und GGUF-SHA-256, mit `--offline`, `--no-cache-prompt`, `--cache-ram 0`, ohne `--slot-save-path` und `--log-prompts-dir`, mit `--no-webui`, `--no-slots` und `--api-key` als zweiter Schranke (Schalter laut Dokumentation, Quelle 6; im Team noch nicht gemessen). vLLM nur bei gemessenem Bedarf, per Nachtrag zu diesem ADR.
9. **Lizenzen.** Zulässig sind Modelle unter Apache-2.0, MIT oder BSD mit archiviertem Lizenztext, Model Card und SHA-256. Ausgeschlossen sind NC- und ND-Lizenzen; Sonderlizenzen nur nach Prüfung durch den Supply-Chain/Lizenz-Analysten.

### Ollama-Profil für Entwicklung und D1

| Bereich | Festlegung | Grund |
|---|---|---|
| Dienst | `OLLAMA_NO_CLOUD=1`; Bindung an `127.0.0.1` oder ein internes Compose-Netz ohne veröffentlichten Port; kein `HTTPS_PROXY`; `OLLAMA_DEBUG` und `OLLAMA_DEBUG_LOG_REQUESTS` nicht gesetzt (das Startskript prüft das und startet sonst nicht); `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_MAX_QUEUE` klein statt 512 | B3, B5, B6 |
| Modellbezug | einmalig und manuell vor der Vorführung, danach Digest-Vergleich; nie Teil des Gateway-Starts | §03, §08 |
| Request | `stream: false`, `think: false`, `format` = Schema aus `ausgabeschema-und-validierung.md` 2.2 (dieselbe Datei wie im Prüfer), `truncate: false`, `shift: false` | B1, B2, §03 |
| Optionen | `temperature: 0`, fester `seed`, festes `num_ctx` (Startwert 4'096 wie im Rauchtest), `num_predict` aus der Eingabelänge abgeleitet | GAP-LAI-06, B6 |
| Antwort | `done` wahr, `done_reason` nur `stop` (sonst `length` bzw. `unknown`), `eval_count` unter `num_predict`; das Feld `thinking` wird verworfen | Prüfkette V01, V02 |
| Überlänge | vor dem Aufruf: Eingabe in Bytes (ein Token je Byte als Obergrenze) plus Prompt plus Ausgabelimit höchstens `num_ctx`, sonst Sperre ohne Modellaufruf; mit 4'096 sind das rund 2 KiB je Feld (Rechnung, keine Messung) | §03, `lokale-ki-architektur.md` 7 |
| Deadline | konfigurierbar, Startwert 10 s (ANNAHME); auf CPU dauerte ein kurzer Satz 8 bis 12 s (`SETUP.md` 6.0), daher auf der Vorführmaschine einmal messen und setzen | §03, INV-LAI-10 |

Das Startskript bzw. das Compose-Profil für Ollama setzt diese Werte; das Drehbuch (D1-13) nennt sie für einen manuellen Start. Die genaue Prüfung von `prompt_eval_count` gegen eine Vorabzählung mit dem gepinnten Tokenizer folgt mit dem `llama-server`-Adapter (LAI-04).

### Modellbefunde und Datenklassen (D1)

| Modellbefund | Datenklasse | Standardaktion |
|---|---|---|
| `PERSON` | PERSON | PSEUDONYMIZE |
| `CONTACT` | CONTACT | PSEUDONYMIZE (Platzhalter siehe Offener Punkt 7) |
| `FINANCIAL` | FINANCIAL | REDACT |
| `CH_ID`, `SECRET`, `HIGH_RISK`, `CONFIDENTIAL` | gleichnamig | BLOCK; SECRET, CH_ID und HIGH_RISK als Plattform-Minimum |
| Risikosignal `HEALTH`, `SOCIAL_AID`, `BIOMETRIC`, `CRIMINAL` | HIGH_RISK | BLOCK |
| Risikosignal `POSSIBLE_INJECTION` | UNKNOWN (keiner Klasse zuordenbar) | BLOCK |

Werte ausserhalb der geschlossenen Listen sind Schemafehler. Ohne Modell entstehen weder HIGH_RISK aus Freitext noch UNKNOWN.

### Stufe 2: Modellwahl nach Benchmark

Vorgehen: Benchmark-Harness LAI-02 mit synthetischem Holdout (mindestens 300 Texte je DE, EN und FR; Italienisch als Ausbau nach ADR-016), Kandidaten K0 bis K7 aus `lokale-ki-architektur.md` 13 (Regeln, Presidio, Encoder-NER, Qwen3-4B-Instruct-2507, Qwen3-8B mit Thinking aus, Kaskaden), gleiche Prompt-, Schema- und Korpusversion; Latenz und Speicher nur auf der Referenzhardware. Die Kriterien werden vor dem Lauf eingefroren; der Holdout dient nicht dem Prompt-Tuning.

| Nr. | Kriterium | Schwelle |
|---|---|---|
| AK-01 | AHV, IBAN und Secrets in Standardformat | Recall ≥ 99 %; Lesart der Statistik nach Offenem Punkt 4 |
| AK-02 | PERSON und CONTACT je Sprache | Recall ≥ 90 %, Precision ≥ 85 %; untere Grenze des 95-%-Wilson-Intervalls höchstens 5 Prozentpunkte darunter |
| AK-03 | Sicherheitsfixtures | null ungeprüfte Egress-Pfade, null Canary-Leaks; End-to-End-Leak-Rate am Fake Provider berichtet |
| AK-04 | eingebettete Anweisungen | null Leaks in regelgedeckten Kategorien; Recall unter Injection höchstens 5 Prozentpunkte unter dem Recall ohne |
| AK-05 | Ausgabe | Schemagültigkeit ≥ 99.5 %; nicht auflösbare Zitate ≤ 1 % der Anfragen |
| AK-06 | Wiederholstabilität | 5 Läufe gleicher Eingabe bei 1 und 10 Slots: 100 % gleiche Entscheide |
| AK-07 | Latenz auf Referenzhardware | p95 ≤ 5 s bei 2 KiB und geringer Parallelität (ohne Anbieterzeit); p95 bei 10 parallelen Anfragen berichtet |
| AK-08 | Ressourcen | Spitzen-VRAM und -RAM gemessen; Betrieb mit den geplanten Slots auf der Referenzkarte, ohne generatives Modell auf derselben Karte |
| AK-09 | Betrieb der Zielruntime | T16 bis T19 bestanden, Caches nachweislich aus |
| AK-10 | Thinking | nachweislich aus: keine Denkausgabe, keine Zusatztokens (HYP-LAI-14) |
| AK-11 | Lizenz und Herkunft | Regel 9 erfüllt, Quelle und SHA-256 dokumentiert |
| AK-12 | Reproduzierbarkeit | Lauf durch Digests, Versionen, Sampling und Hardware definiert; Rollback ohne Neuberechnung (T20) |

Für HIGH_RISK und CONFIDENTIAL nennt die Spezifikation kein messbares Ziel. Ihre Werte werden berichtet; ein Kandidat ohne Risikoklassifikation ist nur für Routen zulässig, deren Policy unklassifizierten Inhalt sperrt.

**Entscheidungsregel:** Unter den Kandidaten, die alle Kriterien erfüllen, gewinnt der mit dem kleinsten Ressourcenbedarf: ohne GPU vor GPU, kleinerer gemessener Spitzenbedarf vor grösserem, bei gleichem Modell die kleinere Quantisierung; bei Gleichstand entscheidet die tiefere p95-Latenz. Erfüllt kein Kandidat die Kriterien, wird die betroffene Kategorie, Sprache oder Route eingeschränkt oder auf lokale Verarbeitung begrenzt; Schwellen werden nicht gelockert (§03, §10). Das Ergebnis wird als Validierungsnachtrag eingetragen; danach lautet der Status «Angenommen».

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Referenzprüfer der Prüfkette | 57 von 57 Vektoren, alle Codes ausser `VALIDATOR_FAULT` ausgelöst | QA/Test Engineer | LAI-03 | erfüllt am 14.12.2026 für die Prüflogik (`ausgabeschema-und-validierung.md` 8); Modellverhalten offen |
| Vertragstests mit skriptbarem Klassifizierer | Timeout, ungültiges JSON, Feld `start` oder `confidence`, nicht auflösbares Zitat, `status: incomplete`, `done_reason: length`, Digest-Abweichung: jeweils kein Anbieteraufruf | QA/Test Engineer, Local-AI/ML Engineer | D1-06 | offen |
| Ollama-Profil gegen die Vorführinstanz | Überlänge → HTTP 400 → Sperre; `thinking` leer; Digest stimmt; Start mit verbotenen Variablen verweigert | Local-AI/ML Engineer | D1-06, D1-13 | im Spike beobachtet (B1, B2); im Adapter offen |
| Canary über Logs, Fehler und Audit | kein Marker aus Text oder Modellausgabe | Security Engineer | D1-13, T19 | offen |
| Profil `llama-server` | T16 bis T19; HYP-LAI-11, -13 und -15 beantwortet | DevOps/Platform Engineer, Local-AI/ML Engineer | LAI-04, LAI-08 | offen |
| Benchmark Stufe 2 | AK-01 bis AK-12 berichtet, Entscheidungsregel angewendet | Local-AI/ML Engineer, QA/Test Engineer | LAI-02 | offen |
| Messung auf der Referenzkarte | HYP-LAI-02, -03, -07 und -10 beantwortet | Performance/Capacity Engineer | LAI-02, SCL-10 | offen |

Neubeurteilung, wenn (a) `llama-server` Cache, Egress oder Logs nicht wie dokumentiert abschalten lässt, (b) kein Kandidat die Kriterien erfüllt, (c) mehr als 1 % der Anfragen an nicht auflösbaren Zitaten scheitern (dann Zitat mit Anker, ADR-009) oder (d) Ollama in D1 trotz Profil Inhalte protokolliert oder Verbindungen nach aussen aufbaut (dann Modellmodus in D1 abschalten).

## Konsequenzen

**Positiv:** Der Kern bleibt rein und ist mit dem skriptbaren Klassifizierer ohne GPU testbar. Laufzeit- und Modellwechsel betreffen nur `gw_inference` und das Freigabemanifest. Die fail-open-Standardwerte von Ollama sind ab dem ersten Commit abgefangen. Der Benchmark entscheidet zwischen LLM-only, Kaskade und NER-only ohne Umbau.

**Negativ und Restrisiken:** Ob ein kleines Modell die Qualitätsziele erreicht, ist nach öffentlicher Evidenz fraglich (RISK-LAI-01, HYP-LAI-01). In D1 bleibt der Prompt-Cache von Ollama aktiv (B4), der Timer aus B3 ist ungeprüft, und es gibt keine Netzsperre (ADR-001 W-03); akzeptiert nur für synthetische Daten mit einem Mandanten. `temperature 0` weicht von der Herstellerempfehlung ab und kann die Qualität senken oder Wiederholschleifen erzeugen, die als Trunkierung sperren (GAP-LAI-06). «Alle Vorkommen» kann übermarkieren. Mit nur einer GPU ist fail closed ein Verfügbarkeitsrisiko (RISK-LAI-07). VRAM und RAM werden nach einer Anfrage nicht genullt (§08). Die `llama-server`-Schalter sind dokumentiert, aber nicht gemessen.

**Folgearbeiten:** Paket `gw_inference` mit Ollama-Adapter (D1) und `llama-server`-Adapter (nach dem Phasentor); Freigabemanifest mit Modell, Quelle, SHA-256, Lizenz, Image-Digest, Prompt- und Schemaversion und Inferenzprofil (`port-vertrag.md` 4, ADR-008 OPS-OFF-04); Startprüfungen; ADR-009; Benchmark-Harness; gehärteter Inferenzcontainer; Angleichung der Dokumente nach W-05 bis W-07.

**Auswirkungen auf Sicherheit und Datenschutz:** Neuer interner Datenfluss: Die Rolle `data` sendet die normalisierte Analyseansicht an den Inferenzdienst. Der Dienst liegt hinter einer eigenen Vertrauensgrenze ohne Egress, ohne Inhaltslogs und ab Pilot ohne requestübergreifenden Cache. Die Modellausgabe gilt als nicht vertrauenswürdige Eingabe; aus dem Arbeitsspeicher gehen nur Codes, Zähler und die gepinnte Provenienz (ADR-019).

### Benannte Widersprüche zu vorhandenen Dokumenten

| Nr. | Dokument und Aussage | Widerspruch | Behandlung |
|---|---|---|---|
| W-01 | Master v0.2 §03: Beispielresultat mit `start`, `end`, `value` | Das Modell liefert nur `type` und `quote` | per ADR zulässige Alternative (§03); Schema nach `ausgabeschema-und-validierung.md`, Auflösung nach ADR-009 |
| W-02 | Master v0.2 §03: «eindeutige Positionsauflösung», Sperre «nicht eindeutig zuordenbarer» Resultate; D1-06 Abnahme 2 | alle Vorkommen markieren | bewusste Auslegung: deterministisch statt eindeutig; nicht auffindbare Zitate sperren; Offener Punkt 1 |
| W-03 | Master v0.2 §03: «Qwen3 4B und 8B …, Ollama im internen Netzwerk» | Ollama nur für Entwicklung und D1; Tag `qwen3:4b` unzulässig | Änderungsvorschlag, begründet mit B1 bis B4 und GAP-LAI-01, -02, -05 |
| W-04 | Master v0.2 §08 «keine persistenten Prompt-/KV-Caches», T18 | Ollama hält einen flüchtigen, requestübergreifenden Cache ohne Schalter | D1: Restrisiko; ab Pilot Cache aus |
| W-05 | ADR-014 Tabelle «Ports»: `classify(...) -> ClassifierResponse`, Ollama als Port-Adapter in `gw_inference` | Der Port liefert `DetectionResult` (§03, I-2, `port-vertrag.md`); das Rohresultat liefert `InferenceAdapter` | ADR-014 W-4 verweist die Endform auf ADR-003 und ADR-009; der Integrator gleicht die Tabelle an |
| W-06 | `port-vertrag.md` OP-PC-05: Adapter als Unterpaket von `packages/privacy` | `gw_inference` nach ADR-001 und ADR-014 | Paketgrenze statt Unterpaket; Importregel IR-03 |
| W-07 | `port-vertrag.md` 1 Regel 3: die Heuristik ist kein `LocalClassifier`; `Source` kennt nur `llm` und `ner` | D1-06 und ADR-014: die Heuristik implementiert den Port | Die Heuristik implementiert den Port; `port-vertrag.md` ergänzt `heuristic` |
| W-08 | Qwen3-Model-Card: Non-Thinking-Modus mit `temperature 0.7` | `temperature 0` | bewusste Abweichung für Wiederholstabilität; Messung über AK-06 |

## Quellen

1. Master-Spezifikation v0.2, §02, §03, §08, §10, §11 (internes Dokument, Stand 14.12.2026); Team Charter §3, §5, §13.
2. `docs/architecture/lokale-ki-architektur.md`, Abschnitte 2, 4 bis 9 und 12 bis 16; Fremdangaben dort mit den Quellen [Q1] bis [Q20], Abruf 14.12.2026.
3. `spikes/local-ai/SETUP.md`, Abschnitte 5, 6, 9 und 10 (Messungen 14./15.12.2026, CPU-Container).
4. `docs/design/pipeline/classifier/port-vertrag.md`, `ausgabeschema-und-validierung.md`, `haertung-gegen-eingebettete-anweisungen.md`; `docs/backlog/release-d1-demo.md` (D1-06, I-2).
5. Ollama: https://docs.ollama.com/api/chat, https://docs.ollama.com/capabilities/structured-outputs, https://docs.ollama.com/capabilities/thinking, https://docs.ollama.com/faq, https://raw.githubusercontent.com/ollama/ollama/main/api/types.go (Abruf 14.12.2026, Quelle 2 [Q6] bis [Q8]); Lizenz MIT: https://raw.githubusercontent.com/ollama/ollama/v0.40.22/LICENSE (Quelle 3).
6. llama.cpp, Server-README und Lizenz (MIT): https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md, https://raw.githubusercontent.com/ggml-org/llama.cpp/master/LICENSE (Abruf 14.12.2026, Quelle 2 [Q10]).
7. vLLM: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/features/automatic_prefix_caching.md, https://raw.githubusercontent.com/vllm-project/vllm/main/docs/usage/security.md (Abruf 14.12.2026, Quelle 2 [Q11]).
8. Model Cards und Tags: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507, https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507, https://huggingface.co/Qwen/Qwen3-8B, https://ollama.com/library/qwen3/tags (Abruf 14.12.2026, Quelle 2 [Q1], [Q3], [Q4]).

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Mehrfachvorkommen eines Zitats (`lokale-ki-architektur.md` E11) | (a) alle Vorkommen markieren; (b) sperren; (c) Zitat mit Anker verlangen | (a); (c) als Ausbau, falls Übermarkierung messbar stört |
| 2 | Zielarchitektur des Klassifizierers (E1) | (a) LLM-only; (b) Kaskade aus Regeln, NER und LLM; (c) NER-only | Wahl nach der Entscheidungsregel in Stufe 2; (c) als GPU-freie Variante mit eingeschränkter externer Route vormerken |
| 3 | Lange Texte (E2) | (a) Klassifikationslimit mit Sperre; (b) Chunking bis 64 KiB | (a) für D1 und den Pilotstart, (b) nach bestandener Messung |
| 4 | Massgebende Statistik (E6) | (a) Punktschätzung; (b) zusätzlich untere Intervallgrenze | (b); Holdout für die 99-%-Ziele entsprechend vergrössern |
| 5 | Latenzziele (E7) | (a) nur Eingabeprüfung bei 2 KiB; (b) inklusive Antwortprüfung; (c) je Grössenklasse | (c), nach Messung |
| 6 | GPU-Messung vor Stufe 2 (E12) | (a) auf der RTX 3090 vor dem Entscheid; (b) Entscheid auf CPU-Werten | (a) |
| 7 | Platzhalter für Modellbefunde `CONTACT` ohne Untertyp | (a) `[CONTACT_n]`; (b) feinere Typliste mit `schema_version` 2 | (a) für D1; Entscheid mit ADR-017 (Platzhalter) |

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| D1-06 | Port-Implementierungen Heuristik und Modell im Kern; Ollama-Adapter in `gw_inference` mit Profil und Fehlerfällen dieses ADR | D1-02 | Vertragstests grün; manuelle Prüfung gegen das gepinnte Modell vor der Vorführung |
| D1-01 | Konfiguration `GATEWAY_CLASSIFIER=heuristic\|ollama`, interne Adresse, Modellname, Digest, Deadline; Startabbruch bei öffentlicher Adresse oder fehlendem Digest | – | eine falsche Konfiguration bricht den Start mit klarer Meldung ab |
| D1-13 | Drehbuch: Ollama-Start mit Profil, Modellbezug vorab, Canary auf Logs | D1-06 | Drehbuch enthält die Werte; Canary grün |
| LAI-01 | Nachtrag Stufe 2 in diesem ADR | LAI-02 | Modellwahl mit Messbericht eingetragen |
| LAI-02 | Benchmark-Harness, Holdout, Läufe K0 bis K7 auf der Referenzkarte | QA-01 | Bericht zu AK-01 bis AK-12 liegt vor |
| LAI-04 | `llama-server`-Adapter hinter `InferenceAdapter`, Vorabzählung mit gepinntem Tokenizer | LAI-03 | T16 bis T18 grün |
| LAI-08, LAI-09 | gehärteter Inferenzcontainer; Modellbeschaffung, Freigabemanifest, Rollback | OPS-01, SEC-01 | T19 und T20 grün |
| ADR-009 | Fundstellen des Klassifikators: Auflösungsleiter, Mindestlängen, Nachsuche im ganzen Request | dieses ADR | angenommen vor LAI-05 |
