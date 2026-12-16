# Skalierbarkeit und Kapazität: Lastmodell, Engpassanalyse und Kapazitätsmodell

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Performance/Capacity Engineer · Bezug: Master-Spezifikation v0.2

Geprüfter Umfang: Master v0.2 §02 (Architektur, Request Lifecycle), §03 (lokaler Klassifizierer), §06 (Limits, Fehlervertrag), §08 (Local AI Deployment, initiale technische Ziele), §10 (T11, T18). Abgrenzung: Modell- und Runtimewahl liegt beim Track local-ai (`lokale-ki-architektur.md`), Stufen-Timeouts und Lastabwurf-Grundsätze beim Track arch (`architekturvalidierung.md`, Abschnitte 7.5/7.6), Hosting beim Track infra. Preise und Kosten stehen in einem internen Dokument (nicht im Repo).

**Lesehilfe.** Dieses Dokument enthält **keine Inferenzmessung**. Jede Zahl trägt eine Kennzeichnung: **[Q]** belegte Quelle (Abschnitt 14, Abruf 14.12.2026), **[M]** eigene Messung dieses Tracks (nur Tokenzählung und CPU-Mikromessung, keine Referenzhardware), **[R]** Rechnung aus den Parametern in Abschnitt 2, **[A]** ANNAHME. Alle Resultate sind Funktionen der Parameter; wer einen Parameter ändert, kann jede Tabelle nachrechnen. Beispiele sind synthetisch.

**Geltungsbereich.** Das Modell beschreibt den MVP und den Pilot. Für den Demo-Schnitt D1 (Charter Abschnitt 13: ein Prozess, SQLite, lokaler Klassifizierer über Ollama optional, kein Lasttest) gilt nur: Ein Prozess entspricht Option WS-1 aus Abschnitt 6.4; mit Ollama-Defaults arbeitet die Inferenz seriell (η = 1, Abschnitt 5.4), parallele Demo-Anfragen warten also hintereinander. Messungen im Demo sind kein Kapazitätsnachweis.

## 1. Kurzfassung

1. **Der lokale Klassifizierer ist der Engpass, und dort die Ausgabe.** Für die einzige belegte Konfiguration (Qwen3 8B Q4_K auf RTX 3090: rund 4'050 Tokens/s Eingabe, 115 Tokens/s Ausgabe `[S1]`) kostet eine Prüfung von 2 KiB mit 10 Entitäten rechnerisch 2.1 GPU-Sekunden, davon 87 % für die Ausgabe **[R]**. Gateway-CPU, PostgreSQL und Zähler liegen um Grössenordnungen unter ihrer Grenze.
2. **Kapazitätsformel:** Durchsatz je GPU = η(c) / (P/v_pp + φ·O/v_gen). Die drei unbekannten Grössen sind die Batching-Effizienz η(c), die Entitätsdichte (bestimmt O) und der Geschwindigkeitsfaktor der Ziel-GPU. Alle drei muss der Spike messen; ohne sie schwankt der GPU-Bedarf für 100 Mandanten zwischen 1 und 47 Referenz-GPUs **[R]**.
3. **Serielle Verarbeitung reicht schon im Pilot nicht für das p95-Ziel.** Mit dem Ollama-Default von einer parallelen Anfrage je Modell `[S2]` liegt die Auslastung in der Spitzenstunde des Pilot-Basisszenarios bei 33 %, und rund 13 % der Klassifikationsaufrufe warten länger als 3 s **[R]**. Parallel-Slots mit Continuous Batching sind Voraussetzung, nicht Optimierung.
4. **Zehn parallele 2-KiB-Anfragen:** seriell ist die letzte nach 20.7 s fertig; mit 10 Slots nach 4.9 s (konservative Batching-Annahme) bzw. 2.6 s (optimistische) **[R]**. Das Ziel p95 ≤ 5 s hält unter 10 parallelen Anfragen nur, wenn der gemessene Batching-Verlust α höchstens 0.14 beträgt oder die Ausgabe kürzer wird (Kaskade).
5. **Die Limits 64 KiB, 30 Nachrichten und 2'048 Tokens schützen zu wenig.** Eine maximale Anfrage kostet das 31- bis 86-Fache der Referenzprüfung (65 bis 177 GPU-Sekunden) **[R]** und passt nicht in das Stufenbudget von 20 s. 7 % der Anfragen (über 16 KiB) verursachen im Lastmodell 47 % der GPU-Arbeit **[R]**. Empfehlung: Klassifikationslimit 8 KiB für den Pilot, nur zusammen mit einem Verlaufsfenster im Webchat (sonst endet ein Gespräch nach rund vier Runden), und Quoten in Arbeitseinheiten statt in Anfragen.
6. **Das Caching-Verbot kostet vor allem beim Chat-Verlauf.** Weil jede Anfrage den ganzen Verlauf enthält und nichts wiederverwendet werden darf, wird in einem Gespräch mit 10 Runden das 4.8-Fache des tatsächlich neuen Textes geprüft **[R]**.
7. **Wirksamste Hebel in dieser Reihenfolge:** Batching (Faktor 3.9 bis 11), Kaskade mit kurzer LLM-Ausgabe (Faktor 3.3), Klassifikationslimit (minus 40 % Arbeit), kleineres Modell (Faktor 1.5, Annahme). Gateway-Replikas erhöhen die Verfügbarkeit, nicht den Durchsatz.
8. **Eine prozesslokale Warteschlange ist nicht global.** Mit mehreren Worker-Prozessen oder Replikas überbucht eine Semaphore je Prozess den Inferenzdienst (GAP-SCL-04). Für den Pilot genügt ein einzelner Data-Plane-Worker als Eigentümer der Warteschlange; danach braucht es einen Dispatcher.
9. **Single-Tenant/On-Prem ist ein Latenz-, kein Durchsatzproblem.** Selbst 250 Mitarbeitende erzeugen im Basisszenario nur 234 Anfragen in der Spitzenstunde **[R]**; massgebend sind Einzelanfrage-Latenz und Redundanz (Hardwareklassen S/M/L in Abschnitt 9).
10. **Verfügbarkeit:** 99.5 % und fail closed sind mit einer einzigen GPU nicht zusagbar. N+1 verdoppelt den GPU-Bedarf im Pilot und ist ein Entscheid des Auftraggebers.

## 2. Parameter- und Annahmenregister

| ID | Symbol | Bedeutung | Startwert | Status |
|---|---|---|---|---|
| ANN-01 | M | Mitarbeitende je Mandant (Mittel) | 75 | [A]; Spanne 20–250 aus Master v0.2 §01, geometrisches Mittel 71 |
| ANN-02 | a | Anteil aktiver Nutzender je Arbeitstag | 0.40 (tief 0.20, hoch 0.60) | [A] |
| ANN-03 | r | Chat-Anfragen je aktive Person und Tag | 12 (tief 6, hoch 20) | [A]; Einordnung in 3.1 |
| ANN-04 | f_api | Zuschlag für API-Verkehr von Servicekonten | 1.3 | [A] |
| ANN-05 | p_h | Anteil der Spitzenstunde am Tagesvolumen | 0.15 | [A]; Gleichverteilung über 9 h ergäbe 0.11 |
| ANN-06 | – | Grössenverteilung der Eingabetexte | Tabelle 3.3 | [A] |
| ANN-07 | τ | Tokens je KiB Text | 300 (Worst Case 1'024) | [M] 190–251 eigene Zählung; 252–334 laut Track local-ai; Planungswert konservativ |
| ANN-08 | P_sys | Tokens für Systemprompt, Schema, Begrenzer je Aufruf | 500 | [A]; Schätzung 400–600 aus Track local-ai |
| ANN-09 | O_0, o_e | Ausgabetokens: Hülle je Aufruf, je eindeutige Entität | 17, 19 | [M] 13 und 16.4 eigene Zählung; 17 und 19 laut Track local-ai; Planungswert konservativ |
| ANN-10 | ρ | eindeutige Entitäten je KiB | 5 (spärlich 2, dicht 15) | [A] |
| ANN-11 | C, ü | Chunk-Kern, Überlappung | 4 KiB, 0.25 KiB | [A]; Hypothese 1'000–1'500 Tokens bzw. 256 Zeichen aus Track local-ai |
| ANN-12 | v_pp, v_gen | Eingabe- und Ausgabegeschwindigkeit, ein Strom | 4'050 und 115 Tokens/s | [Q] `[S1]`: Qwen3 8B Q4_K, RTX 3090, 4k Kontext |
| ANN-13 | φ | Aufschlag für grammatikgeführte Ausgabe | 1.0 (Sensitivität 1.2) | [A]; HYP-LAI-05 |
| ANN-14 | α | Batching-Verlust je zusätzlichem Slot | 0.15 konservativ, 0.03 optimistisch | [A]; HYP-SCL-01 |
| ANN-15 | c | Parallel-Slots je GPU | 8 (konservativ), 16 (optimistisch) | [A]; VRAM-Rechnung 5.6 |
| ANN-16 | U_max | Zielauslastung in der Spitzenstunde | 0.6 | [A] |
| ANN-17 | g | Geschwindigkeit der Ziel-GPU relativ zur RTX 3090 | 1.0 | [A]; Relativwerte einzelner Karten in `[S1]`, für L4/A30/L40S kein Beleg gefunden |
| ANN-18 | s_4B | Geschwindigkeitsfaktor 4B gegenüber 8B | 1.5 | [A]; HYP-LAI-02, kein öffentlicher Messwert |
| ANN-19 | O_K | LLM-Ausgabe je Aufruf in der Kaskade | 40 Tokens | [A]; leere Hülle mit einem Risikoflag = 15 Tokens [M] |
| ANN-20 | B_out, ρ_out | Antwortgrösse und Entitätsdichte der Antwort | 2 KiB (rund 500 Tokens), 2 je KiB | [A]; 2'048 Tokens entsprechen 6.9–8.0 KiB [M] |
| ANN-21 | – | DB-Transaktionen und Audit-Zeilen je Anfrage | 8 und 3 | [A]; abgeleitet aus dem Lifecycle L1–L12 des Tracks arch |
| ANN-22 | – | Provider-Ausgabegeschwindigkeit | 50 Tokens/s | [A]; UNVERIFIZIERT (Modellwissen), je Route zu messen |

## 3. Lastmodell

### 3.1 Mengengerüst je Mandant

Die Spec enthält kein Mengengerüst (GAP-SCL-01); Master v0.2 §01 verlangt, das «Datenvolumen» in der Discovery zu erheben. Bis dahin gilt folgendes parametrisierte Modell:

```
Anfragen_pro_Tag  = N_Mandanten · M · a · r · f_api
Anfragen_Spitzenstunde = Anfragen_pro_Tag · p_h
λ_peak [1/s] = Anfragen_Spitzenstunde / 3600
```

Basiswert je Mandant: 75 · 0.40 · 12 · 1.3 = **468 Anfragen je Arbeitstag**, rund 9'800 je Monat bei 21 Arbeitstagen **[R]**. Der Basiswert ist mit dem internen Mengenmodell (nicht im Repo) abgestimmt, damit beide Dokumente abgleichbar bleiben. Tief: 117, hoch: 1'170 Anfragen je Tag **[R]**.

Einordnung von ANN-03: Für die berufliche Nutzung in einem KMU-Gateway wurde keine öffentliche Kennzahl gefunden. Als Kontext: OpenAI nennt für das Konsumentenprodukt über 2.5 Milliarden Nachrichten pro Tag (22.07.2025, dort bei «über einer halben Milliarde» Nutzenden) und am 15.09.2025 700 Millionen wöchentlich aktive Nutzende `[S12]`; das ergibt eine Grössenordnung von 4 bis 5 Nachrichten je **wöchentlich** aktiver Person und Kalendertag **[R]**, aus zwei Publikationen mit unterschiedlichem Stichtag und nicht auf einen Arbeitskontext übertragbar. Je täglich aktiver Person liegt der Wert höher; das Verhältnis wurde nicht veröffentlicht gefunden. Vergleichbar ist deshalb nicht r, sondern a · r: Im Basisfall sind das 4.8 Anfragen je mitarbeitender Person und Arbeitstag (rund 3.4 je Kalendertag) **[R]**, also dieselbe Grössenordnung wie der Konsumentenwert, nicht deutlich darüber. Die Vorsicht der Dimensionierung liegt im hohen Band (a · r = 12), nicht im Basisfall.

Arbeitshypothese zur Gleichzeitigkeit **[A]**: Alle Mandanten arbeiten in derselben Zeitzone; die Spitzenstunden fallen zusammen, es gibt keinen Ausgleich über Zeitzonen. Ankünfte innerhalb der Spitzenstunde werden als Poisson-Prozess modelliert.

### 3.2 Drei Szenarien

| Szenario | Band | Anfragen je Tag | Spitzenstunde (Anfragen/h) | λ_peak (1/s) |
|---|---|---|---|---|
| Pilot, 3 Mandanten | tief / Basis / hoch | 351 / 1'404 / 3'510 | 53 / 211 / 526 | 0.015 / 0.058 / 0.146 |
| 25 Mandanten | tief / Basis / hoch | 2'925 / 11'700 / 29'250 | 439 / 1'755 / 4'388 | 0.12 / 0.49 / 1.22 |
| 100 Mandanten | tief / Basis / hoch | 11'700 / 46'800 / 117'000 | 1'755 / 7'020 / 17'550 | 0.49 / 1.95 / 4.88 |

Alle Werte **[R]** aus ANN-01 bis ANN-05. Die Spanne zwischen tief und hoch beträgt Faktor 10; das Modell ist deshalb als Rechenwerk zu lesen, nicht als Prognose. Folge der Spitzenstunden-Dimensionierung: Über 24 Stunden beträgt die mittlere Last eines Arbeitstags nur 28 % der Spitzenstundenlast (1 / (0.15 · 24)) **[R]**; eine auf U_max = 0.6 ausgelegte GPU ist im Tagesmittel zu rund 17 % ausgelastet, inklusive Wochenenden zu rund 12 % **[R]**.

### 3.3 Verteilung der Textgrössen

Gemeint ist die Summe aller texttragenden Felder einer Anfrage inklusive Verlauf (Master v0.2 §06: «Alle Texte inkl. Verlauf werden geprüft»).

| Klasse | Bereich | Rechenwert | Anteil Anfragen [A] | GPU-Sekunden je Eingabeprüfung [R] | Anteil an der GPU-Arbeit [R] |
|---|---|---|---|---|---|
| XS | bis 1 KiB | 0.5 KiB | 40 % | 0.7 | 6 % |
| S | 1–4 KiB | 2 KiB | 35 % | 2.1 | 16 % |
| M | 4–16 KiB | 8 KiB | 18 % | 8.0 | 31 % |
| L | 16–32 KiB | 24 KiB | 5 % | 24.4 | 26 % |
| XL | 32–64 KiB | 48 KiB | 2 % | 48.9 | 21 % |

Mittelwert 4.5 KiB, Median unter 2 KiB **[R]**. Die Verteilung ist endlastig: 7 % der Anfragen (L und XL) tragen 48 % der Bytes und 47 % der GPU-Arbeit; ein Viertel der Anfragen (M bis XL) trägt 78 % **[R]**. Die quadrierte Variation der Bedienzeit beträgt 3.2 **[R]**; ohne Chunking und Prioritäten blockieren wenige grosse Anfragen viele kleine.

**Verlaufseffekt.** Der Webchat hält den Verlauf nur im Browser (Master v0.2 §07) und sendet ihn mit jeder Runde vollständig mit; serverseitig wird nichts wiederverwendet: keine Rohtexte in Caches (Master v0.2 «Verbindliche Leitplanken»), keine persistenten Prompt-/KV-Caches (§08), keine Prompt-Hashes (§04), keine Wiederverwendung zwischen Actor- oder Tenant-Kontexten (§10 T18). T18 allein verbietet nur die kontextübergreifende Wiederverwendung; das Verbot eines Resultat-Caches für denselben Actor folgt aus den übrigen Stellen. Mit u KiB je Nutzernachricht und w KiB je Antwort enthält Runde k den Umfang (k − 1)(u + w) + u. Über n Runden wird geprüft:

```
Σ_Eingabe(n) = n·u + (u + w) · n·(n − 1) / 2
```

Für u = 0.5 und w = 1.5 KiB **[A]**: Nach 10 Runden ist die letzte Anfrage 18.5 KiB gross, insgesamt wurden 95 KiB Eingabe geprüft gegenüber 20 KiB tatsächlich neuem Text (Faktor 4.8); nach 15 Runden (Limit 30 Nachrichten) 217.5 KiB gegenüber 30 KiB (Faktor 7.2) **[R]**. Der Aufwand wächst quadratisch mit der Gesprächslänge. Wechselwirkung mit dem empfohlenen Klassifikationslimit von 8 KiB (ST-4): Mit denselben Werten überschreitet bereits die 5. Runde 8 KiB (8.5 KiB), mit der Antwortgrösse aus ANN-20 (w = 2 KiB) die 5. Runde (10.5 KiB) **[R]**. Ohne Verlaufsfenster (ST-6) endet ein Webchat-Gespräch im Pilot also nach rund vier Runden mit einer Ablehnung; Limit und Verlaufsfenster sind gemeinsam zu entscheiden.

## 4. Kapazitätskette und Engpassanalyse je Komponente

```mermaid
flowchart LR
  CL["Clients: Webchat, API"] --> IN["Ingress: TLS, Bodylimit"]
  IN --> GW["Gateway-Worker: async, Regel-Scanner"]
  GW --> ADM{"Admission: Tenant-Quote in Arbeitseinheiten"}
  ADM -->|"über Quote"| R429["429 RATE_LIMITED"]
  ADM --> Q["Klassifizierer-Warteschlange: begrenzt, Klassen P0 bis P3, fair je Tenant"]
  Q -->|"Frist nicht haltbar"| R503["503 PRIVACY_UNAVAILABLE mit Retry-After"]
  Q --> POOL["Inferenz-Pool: N GPUs mit je c Slots"]
  POOL --> GW
  GW --> DB[("PostgreSQL: Audit, Policy, Zähler")]
  GW --> PR["Provider: externe Latenz"]
  PR --> GW
```

| Komponente | Arbeit je Anfrage | Kapazitätsgrenze | Bedarf bei 100 Mandanten (Basis / hoch) | Urteil |
|---|---|---|---|---|
| Gateway (CPU/async) | 0.5–14 ms CPU im Privacy-Kern [M], plus Framework 5–20 ms [A] | rund 50 Anfragen/s je Kern bei 2 KiB, rund 29 bei 64 KiB [R] | 2 / 5 Anfragen/s | kein Engpass; Risiko ist Blockieren der Ereignisschleife |
| Regel-Scanner | 0.4 ms (2 KiB) bis 11 ms (64 KiB) bei 20 Mustern [M] | linear in Textgrösse und Musterzahl | im Gateway-Wert enthalten | kein Engpass; ReDoS-Risiko |
| Lokaler Klassifizierer | 5.7 GPU-Sekunden (LLM-only 8B) [R] | bei U = 0.6: 377 Anfragen/h je GPU seriell, 1'472 mit 8 Slots [R] | 7'020 / 17'550 Anfragen/h | **dominanter Engpass** |
| Output-Filter | 1.1 GPU-Sekunden typisch, bis 21.6 im Worst Case [R] | teilt den Pool des Klassifizierers | im Klassifizierer-Wert enthalten | Worst Case sprengt das Stufenbudget |
| PostgreSQL | 8 Transaktionen, 3 Audit-Zeilen [A] | mehrere hundert Transaktionen/s auf kleiner Instanz [A] | 16 / 39 Transaktionen/s | kein Engpass; Commit-Latenz zählt |
| Zähler-Dienst | rund 5 atomare Operationen [A] | Beispielwert 74'000 SET/s in der Valkey-Doku `[S8]` | 10 / 25 Operationen/s | kein Engpass; Atomarität zählt |
| Provider | 10 s für 500 Ausgabetokens [A] | Rate-Limits des Providers (nicht geprüft) | 33 / 83 Anfragen gleichzeitig offen [R] | bestimmt die wahrgenommene Latenz |

### 4.1 Gateway (CPU, asynchron)

- **CPU.** Eigene Mikromessung des Privacy-Kerns ohne Framework (Python 3.13, ein Thread, virtuelle CPU Intel Xeon 2.1 GHz, synthetischer Text, 20 Regex-Muster; nur Grössenordnung, keine Referenzhardware) `[S14]`: JSON-Parsing, NFKC, Offset-Abbildung und Regel-Scan zusammen 0.5 ms bei 2 KiB, 2.0 ms bei 8 KiB, 13.8 ms bei 64 KiB; HMAC-Vergleich eines API-Keys rund 0.001 ms **[M]**. Selbst mit 20 ms Framework-Anteil **[A]** verarbeitet ein Kern rund 50 Anfragen/s **[R]**, das Zehnfache des hohen 100-Mandanten-Szenarios (4.9 Anfragen/s).
- **Ereignisschleife.** Ein Regel-Scan über 64 KiB blockiert den Worker für 11–13 ms bei 20 Mustern **[M]**; bei 100 Mustern (mandantenspezifische Regeln) wären es bei linearer Skalierung 55–65 ms **[A]**. Ein Auslagern in Threads hilft voraussichtlich nicht, weil der Regex-Aufruf den Interpreter-Lock hält (**UNVERIFIZIERT (Modellwissen)**, auch im Track arch so markiert). Gegenmittel: Musterbudget je Policy, Laufzeittest je Muster, mehrere Worker.
- **Nebenläufigkeit.** Offene Anfragen = λ · Gesamtdauer. Bei rund 17 s Gesamtdauer (Prüfung, Provider, Output-Filter) **[A]** sind es 33 (Basis) bis 83 (hoch) gleichzeitig offene Anfragen bei 100 Mandanten **[R]**; für eine asynchrone Schleife unkritisch.
- **Speicher.** Je offene Anfrage höchstens einige MB **[A]**: Ein Text mit 64'000 Zeichen belegt als Python-String je nach Zeichenbreite 64–256 KiB je Kopie, eine Offset-Abbildung als Liste von Ganzzahlen rund 2 MB, als kompaktes Array 256 KiB (**UNVERIFIZIERT (Modellwissen)**, im ersten Slice zu messen). Empfehlung: kompakte Arrays, Kopien zählen.
- **Skalierung.** Die Data Plane ist zustandslos (Sitzungen in PostgreSQL, Zähler im `CounterPort`); Replikas dienen der Verfügbarkeit. Einschränkung: Die Klassifizierer-Warteschlange ist prozesslokal (Abschnitt 6.4).

### 4.2 Lokaler Klassifizierer (GPU)

Details in Abschnitt 5. Kernpunkte: (1) Die Ausgabe ist 35-mal langsamer als die Eingabe (115 gegenüber 4'050 Tokens/s `[S1]`), deshalb bestimmt die Zahl gemeldeter Entitäten die Bedienzeit. (2) Die Geschwindigkeit hängt vom gefüllten Kontext ab: dieselbe Quelle nennt bei 16k Kontext 87.5 und bei 32k 67.9 Tokens/s Ausgabe `[S1]`; kleine Chunks sind also auch aus Durchsatzsicht richtig. (3) Ohne Parallel-Slots ist die GPU ein Ein-Bediener-System.

### 4.3 PostgreSQL

- **Schreiblast.** Je Anfrage drei Audit-Ereignisse (`request.started`, `egress.authorized`, `request.completed` gemäss Track arch), dazu Usage- und Zählerbuchungen; zusammen rund 8 kurze Transaktionen **[A]**. Bei 100 Mandanten: 16 Transaktionen/s in der Spitzenstunde, 140'400 Audit-Zeilen je Arbeitstag, rund 9 Millionen Zeilen bei 90 Tagen Retention (64 Arbeitstage), geschätzt 4–5 GiB mit Indizes bei 0.5 KiB je Zeile **[R]** aus ANN-21. Das ist für PostgreSQL wenig.
- **Commit-Latenz statt Durchsatz.** Audit-Start und Egress-Freigabe müssen dauerhaft geschrieben sein, bevor Daten das System verlassen (Master v0.2 §04). `synchronous_commit` bleibt deshalb auf dem Default `on`; die Doku beschreibt, dass alle Modi ausser `off` auf das lokale Schreiben des WAL warten `[S6]`. Je Anfrage fallen 4–5 Commits im kritischen Pfad an; budgetiert sind je 30 ms p95 **[A]**.
- **RLS-Overhead.** Der Policy-Ausdruck wird laut Doku für jede Zeile ausgewertet, bevor Bedingungen der Abfrage greifen; nur als `LEAKPROOF` markierte Funktionen darf der Optimierer vorziehen `[S6]`. Für Einzelzeilen-Schreibzugriffe und Lesezugriffe über Indizes mit führender `tenant_id` (Master v0.2 §05) ist der Aufwand klein **[A]**. Teuer werden können Audit-Listen und Exporte über grosse Zeiträume mit Filtern, die nicht leakproof sind. Messung mit `EXPLAIN (ANALYZE, BUFFERS)` im DB-Spike (HYP-SCL-06). Die oft empfohlene Kapselung von `current_setting` in einer skalaren Unterabfrage ist **UNVERIFIZIERT (Modellwissen)** und dort zu prüfen.
- **Pooling.** Der mittlere Verbindungsbedarf ist Transaktionsrate mal Transaktionsdauer: 16/s · 5 ms = 0.08 Verbindungen **[R]**. Die Poolgrösse wird also von der Zahl der Prozesse bestimmt, nicht von der Last. Der Default von `max_connections` liegt laut Doku typischerweise bei 100 `[S6]`. Startwert **[A]**: je Worker 5 Verbindungen für die App-Rolle und 3 für die Audit-Schreibrolle. Ein vorgeschalteter Pooler wird erst nötig, wenn die Summe aller Pools 70 % von `max_connections` übersteigt. Falls PgBouncer im Transaktionsmodus eingesetzt wird: Sitzungsweites `SET` ist dort laut Feature-Tabelle nie nutzbar, protokollseitig vorbereitete Statements nur mit `max_prepared_statements` grösser null `[S7]`. Das von der Spec verlangte transaktionslokale `SET LOCAL` endet mit der Transaktion und ist damit konzeptionell verträglich; Master v0.2 §05 verlangt trotzdem einen expliziten Test.
- **Regel aus Track arch, hier bestätigt:** keine DB-Transaktion über Inferenz- oder Provider-Aufrufe. Andernfalls würde jede offene Anfrage (bis 83) eine Verbindung für Sekunden bis Minuten halten und der Pool wäre der Engpass.
- **Wachstum.** Partitionierung der Audit-Tabelle nach Zeit erlaubt Retention über das Entfernen ganzer Partitionen statt Massenlöschung; die Doku nennt als Faustregel, dass sich Partitionierung lohnt, wenn die Tabelle den Arbeitsspeicher des Servers übersteigt `[S6]`. Bei 4–5 GiB nach 90 Tagen ist das im 100-Mandanten-Szenario noch nicht zwingend; mandantenindividuelle Retention (`retention_days`) bleibt ohnehin ein zeilenweises Löschen.

### 4.4 Zähler-Dienst

Je Anfrage rund 5 Operationen (Rate prüfen, Concurrency-Lease nehmen und freigeben, Budget reservieren und abrechnen) **[A]**, also 10 bis 25 Operationen/s bei 100 Mandanten **[R]**. Die Kapazität entscheidet die Technologiewahl nicht; massgebend sind Atomarität über Instanzen (T11), das Verhalten bei Ausfall und der Betriebsaufwand. Aus Kapazitätssicht ist die Empfehlung des Tracks arch tragfähig («`CounterPort`, PostgreSQL zuerst»): Die zusätzlichen Zählertransaktionen sind in den 8 Transaktionen je Anfrage enthalten. Zu beobachten ist die Sperrkonkurrenz auf der Zählerzeile eines Mandanten bei hoher Parallelität desselben Mandanten (Auslöser in Abschnitt 11).

### 4.5 Provider-Latenz

Der Provider belastet keine Gateway-Ressource ausser offenen Verbindungen, bestimmt aber die Wartezeit der Nutzenden: Ohne Streaming (Master v0.2 §06) wartet der Client auf Eingabeprüfung, vollständige Generierung, Output-Prüfung und Audit-Abschluss. Typisch **[R]** aus ANN-12, ANN-20, ANN-22: 2.5 s + 10 s + 1.3 s, also rund 14 s für eine 2-KiB-Anfrage mit 500 Antworttokens; bei 2'048 Antworttokens rund 47 s (41 s Provider, 3.9 s Output-Prüfung). Das ist ein Produktrisiko (RISK-SCL-10), kein Kapazitätsproblem. Rate-Limits des Providers (Anfragen und Tokens je Minute) können bei gemeinsam genutztem Schlüssel zur äusseren Grenze werden: Das 100-Mandanten-Basisszenario erzeugt 117 Anfragen je Minute **[R]**; die Limits sind je Route in der Providerfreigabe zu erheben (nicht geprüft).

### 4.6 Output-Filter (zweiter Klassifiziererlauf)

Der Output-Filter nutzt denselben Pool mit Richtung «output» (Master v0.2 §03 Verarbeitungsstrategie, Schritt 6). Typisch ist er günstiger als die Eingabeprüfung, weil Antworten Platzhalter statt Entitäten enthalten: 2 KiB mit 2 Entitäten je KiB ergeben 1.1 GPU-Sekunden, 19 % der Arbeit je Anfrage **[R]**. Der Worst Case ist eine Antwort mit 2'048 Tokens (rund 8 KiB) und vielen neuen Entitäten (etwa eine generierte Kontaktliste): 21.6 GPU-Sekunden **[R]**, mehr als das Stufenbudget von 15 s für L11 (Track arch). Die Antwort würde gesperrt, nachdem Providerkosten entstanden sind. Gegenmittel: Vorrang in der Warteschlange (P0), Encoder-NER statt LLM für die Antwortprüfung (Kaskade), `max_tokens` je Route tiefer ansetzen.

## 5. Kapazitätsformel des Klassifizierers

### 5.1 Tokenumrechnung

Die Limits der Spec sind in Bytes (64 KiB) und Provider-Tokens (2'048) angegeben, die Bedienzeit hängt aber an Tokens des Klassifizierermodells. Eigene Zählung mit dem Qwen3-Tokenizer auf synthetischem Geschäftstext `[S13]`: Deutsch 251, Englisch 190, Französisch 245 Tokens je KiB; Ziffernfolgen 1'024, Base64-ähnlich 762 **[M]**. Der Track local-ai misst auf anderem synthetischem Text 298 (DE), 252 (EN), 293 (FR), 334 (IT). Die Streuung zwischen zwei Textsammlungen derselben Sprache beträgt also rund 20 %.

- **Planungswert τ = 300 Tokens je KiB** für natürlichen Text (oberer Bereich beider Zählungen für DE/FR).
- **Obergrenze 1 Token je Byte** (1'024 je KiB) für die Admission, weil Ziffern und kodierte Inhalte diesen Wert erreichen. Der Chunk-Planer muss in Tokens rechnen, nicht in Bytes.
- Umlaute belegen in UTF-8 zwei Bytes; ein 2-KiB-Text hat rund 2'000 Zeichen **[M]**.
- Rückrichtung: Deutscher Text hat 3.4–4.0 Bytes je Token; 2'048 Tokens entsprechen 6.9–8.0 KiB, 500 Tokens rund 1.7–2.0 KiB **[M]**. Provider zählen mit eigenem Tokenizer; die Umrechnung ist eine Näherung.

### 5.2 Formel

Für einen zu prüfenden Text der Grösse B (KiB), aufgeteilt in n Chunks:

```
n      = ⌈B / C⌉
B_eff  = B + (n − 1) · ü                      (Überlappung wird doppelt verarbeitet)
P      = n · P_sys + τ · B_eff                (Eingabetokens)
O      = n · O_0 + o_e · ρ · B_eff            (Ausgabetokens, Zitatformat)
S_1    = ( P / v_pp + φ · O / v_gen ) / g     (GPU-Sekunden bei einem Strom)

η(c)   = c / (1 + α · (c − 1))                (Batching-Effizienz, 1 ≤ η ≤ c)
X_GPU  = η(c) / S̄_1                           (Prüfungen je Sekunde und GPU)
T(c)   = S_1 · (1 + α · (c − 1))              (Dauer einer Prüfung bei c belegten Slots)

W_req  = E[S_1(B_in)] + E[S_1(B_out)]         (GPU-Sekunden je Anfrage; plus k_re · E[S_1(B_in)],
                                               falls der Egress-Recheck das LLM erneut aufruft)
N_GPU  = ⌈ λ_peak · W_req / (η(c) · U_max) ⌉  (+ 1 bei N+1-Redundanz)
```

Erläuterungen: (1) ρ zählt **eindeutige** Entitäten, weil das Zitatformat jede Oberflächenform je Chunk nur einmal meldet. (2) η(c) beschreibt, wie viel Gesamtdurchsatz c gleichzeitig bediente Ströme gegenüber einem Strom liefern; α = 0 hiesse perfekte Skalierung, α = 1 gar keine. Die Form ist eine Modellannahme (HYP-SCL-01); der Spike passt α an Messpunkte bei 1, 2, 4, 8 und 16 Slots an. (3) Der Egress-Recheck ist im Basisfall deterministisch (Empfehlung Track arch), also k_re = 0.

### 5.3 Rechenbeispiele (LLM-only, Qwen3 8B Q4_K, RTX 3090, ein Strom)

| Text | Chunks | Eingabetokens | Ausgabetokens | Eingabe (s) | Ausgabe (s) | S_1 (s) | Vielfaches der Referenz |
|---|---|---|---|---|---|---|---|
| 2 KiB, typisch (10 Entitäten) | 1 | 1'100 | 207 | 0.27 | 1.80 | **2.07** | 1.0 |
| 2 KiB, dicht (30 Entitäten) | 1 | 1'100 | 587 | 0.27 | 5.10 | 5.38 | 2.6 |
| 8 KiB, typisch | 2 | 3'475 | 818 | 0.86 | 7.11 | **7.97** | 3.8 |
| 8 KiB, dicht | 2 | 3'475 | 2'385 | 0.86 | 20.74 | 21.60 | 10.4 |
| 64 KiB, spärlich | 16 | 28'325 | 2'846 | 6.99 | 24.75 | 31.75 | 15.3 |
| 64 KiB, typisch | 16 | 28'325 | 6'708 | 6.99 | 58.33 | **65.33** | 31.5 |
| 64 KiB, dicht | 16 | 28'325 | 19'581 | 6.99 | 170.27 | 177.26 | 85.6 |

Alle Werte **[R]**. Rechenweg für 2 KiB typisch: P = 500 + 300 · 2 = 1'100; O = 17 + 19 · 5 · 2 = 207; S_1 = 1'100 / 4'050 + 207 / 115 = 0.27 + 1.80 = 2.07 s. Für 8 KiB: n = 2, B_eff = 8.25; P = 1'000 + 300 · 8.25 = 3'475; O = 34 + 19 · 5 · 8.25 = 818. Für 64 KiB: n = 16, B_eff = 67.75.

Lesarten:

- **Wanduhrzeit bei Parallelisierung der Chunks.** 8 KiB typisch auf zwei Slots: 7.97 · (1 + α) / 2 = 4.6 s (α = 0.15) bzw. 4.1 s (α = 0.03). 64 KiB typisch auf einer sonst leeren GPU: 65.33 / η = 16.7 s mit 8 Slots konservativ, 5.9 s mit 16 Slots optimistisch **[R]**.
- **64 KiB und das Stufenbudget.** Das Budget für Analyse und Transformation beträgt 20 s (Startwert Track arch). Eine typische 64-KiB-Anfrage passt nur auf einer exklusiv verfügbaren GPU und nur dann knapp hinein, wenn sie alle 8 Slots belegen darf; mit der in 6.2 vorgeschlagenen Chunk-Parallelität von höchstens c / 2 = 4 Slots dauert sie 65.33 / η(4) = 65.33 / 2.76 = 23.7 s und reisst das Budget **[R]**. Eine dichte (177 s Arbeit, 45 s Wanduhrzeit bei η = 3.9) nie **[R]**. Das Body-Limit der Spec und das Zeitbudget sind für die LLM-only-Variante unvereinbar (GAP-SCL-03).
- **Worst Case Tokenisierung.** 64 KiB Ziffern ergeben 65'536 Tokens, bei 1'200 Tokens je Chunk 55 Chunks und mit Systemprompt (55 · 500) und Überlappung (54 · 256 Tokens, weil 0.25 KiB Ziffern hier 256 Tokens sind) rund 107'000 Eingabetokens: 26 s allein für die Eingabe **[R]**, falls die Regeln solche Inhalte nicht vorher sperren.
- **Varianten.** 4B mit Faktor 1.5 **[A]**: 1.38 s (2 KiB), 5.3 s (8 KiB), 43.6 s (64 KiB). Kaskade mit 40 Ausgabetokens je Aufruf **[A]**: 0.62 s, 1.55 s, 12.6 s GPU-Zeit **[R]**, zuzüglich Encoder-NER (Hypothese HYP-LAI-09: unter 0.5 s CPU für 2 KiB).

### 5.4 Batching-Effizienz

| Slots c | 1 | 2 | 4 | 8 | 10 | 16 |
|---|---|---|---|---|---|---|
| η(c) konservativ, α = 0.15 | 1.00 | 1.74 | 2.76 | 3.90 | 4.26 | 4.92 |
| η(c) optimistisch, α = 0.03 | 1.00 | 1.94 | 3.67 | 6.61 | 7.87 | 11.03 |

Werte **[R]** aus ANN-14. Belegte Anhaltspunkte, warum α klein sein kann, aber nicht als gegeben gelten darf:

- Ein veröffentlichter Vergleich auf einer A100 mit 40 GB (Llama 3.1 8B, vLLM 0.9.1 gegen Ollama 0.9.2) nennt als Spitzendurchsatz 793 gegenüber 41 Ausgabetokens pro Sekunde über alle Anfragen und beschreibt, dass der Durchsatz von vLLM mit der Parallelität nahezu linear skaliert, während Ollama auch mit `OLLAMA_NUM_PARALLEL=32` auf tiefem Niveau stagniert `[S5]`. Andere Hardware, anderes Modell, andere Präzision; als Richtung brauchbar, nicht als Wert für α.
- Ollama: Default eine parallele Anfrage je Modell (ausser MLX), Warteschlange 512, danach HTTP 503 `[S2]`. Mit Defaults gilt η = 1.
- llama.cpp `llama-server`: Continuous Batching per Default aktiv, Slotzahl per Default automatisch, Metriken `requests_processing`, `requests_deferred` und `n_busy_slots_per_decode` nur mit `--metrics` `[S3]`. Für den Durchsatz über der Slotzahl wurde kein belegter Messwert gefunden (Suche am 14.12.2026).
- vLLM: Klassen-Default 128 für `max_num_seqs` im Scheduler-Quelltext (der effektive Serverwert kann abweichen), Scheduling `fcfs` oder `priority`, optionale Obergrenze `max_num_queued_reqs` mit HTTP 503 `[S4]`.

### 5.5 Arbeit je Anfrage und GPU-Bedarf je Szenario

Arbeit je Anfrage W_req **[R]** aus Tabelle 3.3 und ANN-20:

| Variante | Eingabeprüfung (GPU-s) | Output-Prüfung (GPU-s) | W_req (GPU-s) | Anfragen je GPU-Stunde bei U = 0.6: seriell / α 0.15, c 8 / α 0.03, c 16 |
|---|---|---|---|---|
| V1 LLM-only 8B (Spec-Vorschlag) | 4.64 | 1.08 | 5.72 | 377 / 1'472 / 4'163 |
| V1 mit Klassifikationslimit 8 KiB | 2.45 | 1.00 | 3.45 | 626 / 2'441 / 6'903 |
| V2 LLM-only 4B (Faktor 1.5 [A]) | 3.10 | 0.72 | 3.82 | 566 / 2'209 / 6'245 |
| V3 Kaskade (40 Ausgabetokens je Aufruf [A]) | 1.12 | 0.62 | 1.74 | 1'240 / 4'838 / 13'679 |

Beim Klassifikationslimit ist angenommen, dass die Klassen L und XL (7 % gemäss Tabelle 3.3) abgewiesen werden und keine GPU-Arbeit verursachen. Das ist eine Modellvereinfachung: Klasse M (4–16 KiB) ist mit 8 KiB gerechnet und passiert das Limit im Modell vollständig; real liegt ein Teil von M über 8 KiB. Bei Gleichverteilung im logarithmischen Mass wäre die Hälfte von M betroffen, also rund 9 Prozentpunkte zusätzlich und insgesamt bis rund 16 % abgewiesene Anfragen **[A]**. Die Zeile beschreibt deshalb genau genommen ein Limit an der Obergrenze von M; bei einem strikten 8-KiB-Limit sinkt W_req weiter, die Ablehnungsquote steigt. Im Mittel entstehen 2.65 Klassifikationsaufrufe je Anfrage (Chunks der Eingabe plus Output-Prüfung) **[R]**.

Benötigte Referenz-GPUs (g = 1) für die Last, **ohne** Redundanz **[R]**:

| Variante, Betriebsart | Pilot Basis / hoch | 25 Mandanten Basis / hoch | 100 Mandanten Basis / hoch |
|---|---|---|---|
| V1, seriell (η = 1) | 1 / 2 | 5 / 12 | 19 / 47 |
| V1, 8 Slots konservativ (η = 3.9) | 1 / 1 | 2 / 3 | 5 / 12 |
| V1, 16 Slots optimistisch (η = 11.0) | 1 / 1 | 1 / 2 | 2 / 5 |
| V2, 8 Slots konservativ | 1 / 1 | 1 / 2 | 4 / 8 |
| V3, 8 Slots konservativ | 1 / 1 | 1 / 1 | 2 / 4 |
| V3, 16 Slots optimistisch | 1 / 1 | 1 / 1 | 1 / 2 |

Aussagen, die unabhängig von den unsicheren Parametern gelten:

1. Im Pilot genügt für die Last in jeder Variante eine GPU, sofern Slots genutzt werden. Die Frage ist dort Latenz und Verfügbarkeit, nicht Durchsatz.
2. Ab 25 Mandanten entscheidet die Batching-Effizienz über Faktor 2 bis 5 beim GPU-Bedarf, die Variante (LLM-only gegen Kaskade) über Faktor 3.
3. Das interne Kostenmodell (nicht im Repo) verwendet GPU-Sekunden je Anfrage in derselben Grössenordnung wie W_req. Beide Modelle sind damit konsistent, aber gleichermassen ungemessen.
4. Mit einer langsameren Ziel-GPU skaliert alles mit 1/g. `[S1]` nennt Relativwerte der Token-Generierung gegenüber der RTX 3090 (zum Beispiel RTX 4090 151 %, RTX Pro 6000 Blackwell 186 %, RTX 4060 Ti 16 GB 43 %); für die bei Schweizer Hostern angebotenen Rechenzentrumskarten L4, A30 und L40S wurde kein belegter Wert gefunden (RISK-SCL-04).

### 5.6 VRAM als Grenze der Slotzahl

Untergrenze aus Gewichtsdatei plus KV-Cache (147'456 Bytes je Token, gerechnet aus `config.json`: 36 Layer, 8 KV-Köpfe, Kopfdimension 128, f16 `[S11]`; `Qwen/Qwen3-4B` hat laut seiner `config.json` dieselbe KV-Geometrie, daher gleicher KV-Bedarf je Token; Gewichte 2.3 bzw. 4.7 GiB laut Track local-ai), ohne Rechenpuffer **[R]**:

| Modell | 4 Slots × 4'096 | 8 Slots × 4'096 | 16 Slots × 4'096 |
|---|---|---|---|
| 4B Q4_K_M | 4.5 GiB | 6.8 GiB | 11.3 GiB |
| 8B Q4_K_M | 7.0 GiB | 9.2 GiB | 13.7 GiB |

Ein Kontext von 4'096 Tokens je Slot genügt für P_sys plus einen Chunk von 1'200 Tokens plus Ausgabe; in der Worst-Case-Tokenisierung muss der Chunk-Planer entsprechend kleiner schneiden. 8 Slots passen rechnerisch auf 16 GB, 16 Slots auf 24 GB. Reale Spitzenwerte misst der Spike (HYP-LAI-07).

## 6. Warteschlangenmodell und Fairness

### 6.1 Wartezeiten

Näherung als M/M/c-System (Erlang C) mit Klassifikationsaufrufen als Aufträgen; mittlere Bedienzeit je Aufruf 5.72 / 2.65 = 2.16 s bei einem Strom, 4.43 s bei 8 belegten Slots und α = 0.15 **[R]**.

| Szenario (V1) | Betriebsart | Auslastung | P(Warten) | mittlere Wartezeit | P(Warten > 3 s) |
|---|---|---|---|---|---|
| Pilot Basis | 1 GPU seriell | 0.33 | 0.34 | 1.1 s | 13 % |
| Pilot hoch | 1 GPU seriell | 0.84 | 0.84 | 11.1 s | 67 % |
| Pilot Basis / hoch | 1 GPU, 8 Slots | 0.09 / 0.21 | unter 0.001 | unter 0.01 s | unter 0.1 % |
| 25 Mandanten Basis | 1 GPU, 8 Slots | 0.72 | 0.30 | 0.6 s | 6 % |
| 25 Mandanten hoch | 1 GPU, 8 Slots | 1.79 | – | instabil | – |

Werte **[R]**. Grenzen der Näherung: Die Bedienzeiten sind nicht exponentialverteilt, Chunks einer Anfrage treffen gebündelt ein, und die Bedienzeit je Slot ist hier pessimistisch mit voller Slot-Belegung gerechnet. Reale Wartezeiten bei hoher Auslastung liegen wegen der gebündelten Ankünfte eher höher; daher U_max = 0.6 als Planungsgrenze. Zwei robuste Folgerungen: serielle Verarbeitung verfehlt das p95-Ziel schon bei 33 % Auslastung, und eine GPU bei 72 % Auslastung liegt an der Grenze.

### 6.2 Begrenzte Warteschlange mit Fristprüfung

Master v0.2 §08 verlangt «Parallelität deckeln, bounded queue und Timeouts»; Werte nennt die Spec nicht (GAP-SCL-04). Vorschlag:

```mermaid
flowchart TD
  A["Auftrag: Chunk mit geschätzter Arbeit w"] --> B{"Tenant unter Slot- und Arbeitsquote?"}
  B -->|"nein"| X["429 RATE_LIMITED mit Retry-After"]
  B -->|"ja"| C{"Rückstand / η + w innerhalb der Restfrist?"}
  C -->|"nein"| Y["503 PRIVACY_UNAVAILABLE mit Retry-After"]
  C -->|"ja"| D["Einreihen in Klasse P0 bis P3"]
  D --> E["Faire Auswahl je Tenant"]
  E --> F["Slot im Inferenz-Pool, Deadline läuft"]
  F -->|"Deadline erreicht"| Z["Abbruch an die Runtime, 503, kein Egress"]
  F -->|"Resultat vollständig"| G["Validierung in der Engine"]
```

- **Arbeitseinheit statt Stückzahl.** Jeder Auftrag erhält vor dem Einreihen eine Schätzung w = P / v_pp + O_erwartet / v_gen aus der bekannten Tokenzahl der Eingabe und einer erwarteten Ausgabe. Die Warteschlange ist in GPU-Sekunden begrenzt, nicht in Aufträgen: ein 16-Chunk-Auftrag ist kein «ein Eintrag».
- **Grösse.** Q_max = T_warte · η(c) · N_GPU. Mit T_warte = 2 s und η = 3.9 sind das rund 8 GPU-Sekunden Rückstand je GPU **[R]**, etwa vier typische 2-KiB-Prüfungen. Eine grössere Warteschlange erzeugt nur Anfragen, die ihre Frist reissen.
- **Fristprüfung bei der Annahme.** Abgewiesen wird sofort, wenn Rückstand / η + w die Restfrist der Anfrage übersteigt. Früh abweisen ist besser als spät abbrechen: Eine Anfrage, die nach 15 s in der Inferenz abbricht, hat GPU-Zeit verbraucht und nichts geliefert.
- **Ausgabedeckel je Aufruf.** Die Eingabearbeit ist vorab bekannt, die Ausgabearbeit nicht. Das Ausgabelimit je Chunk (aus der Eingabelänge abgeleitet, Track local-ai) begrenzt die Arbeit nach oben; Erreichen des Limits gilt als unvollständige Abdeckung und sperrt. Die Deadline je Auftrag folgt aus diesem Deckel, die Annahmeprüfung aus dem Erwartungswert.
- **Abbruch.** Timeout oder Client-Abbruch beendet auch die Anfrage an die Runtime (INV-LAI-10). Ob die Runtime den Slot dann sofort freigibt, ist zu messen (HYP-SCL-05); andernfalls sinkt die nutzbare Kapazität unter Last.
- **Keine Wiederholung nach Timeout** (Track arch): Wiederholungen unter Überlast verstärken die Last.
- **Fehlerbild.** Tenant über eigener Quote: `429 RATE_LIMITED` mit `Retry-After` (Master v0.2 §06). Gesamtsystem überlastet oder Frist nicht haltbar: `503 PRIVACY_UNAVAILABLE`, ebenfalls mit `Retry-After` = aufgerundet Rückstand / η plus Zufallsanteil. Text über dem Klassifikationslimit: deterministische Ablehnung (`413` oder ein eigener Code, Festlegung im Track api), kein 503, weil Wiederholen nichts ändert. In keinem Fall eine Ausweichroute (Master v0.2 §08).

Startwerte **[A]**, nach dem Lasttest zu fixieren (ADR-017):

| Parameter | Startwert |
|---|---|
| Slots je GPU, Kontext je Slot | 8, 4'096 Tokens |
| Maximale Wartezeit P0 / P1 / P2 / P3 | 5 s / 2 s / 5 s / 1 s |
| Rückstandsgrenze je GPU | 8 GPU-Sekunden für P1; insgesamt 20 |
| Chunk-Parallelität je Anfrage | höchstens c / 2 Slots |
| Slot-Anteil je Tenant | höchstens 50 % (bis 7 Mandanten), 25 % (ab 8) |
| Deadline je Auftrag | 3 · w_Deckel + 2 s, begrenzt durch das Stufenbudget |

### 6.3 Prioritäten und Fairness zwischen Mandanten

| Klasse | Inhalt | Begründung |
|---|---|---|
| P0 | Output-Prüfung | Providerkosten sind bereits entstanden (Track arch, Abschnitt 7.6) |
| P1 | Eingabeprüfung mit einem Chunk | interaktiv, trägt das p95-Ziel |
| P2 | Eingabeprüfung mit mehreren Chunks | lang laufend; darf P1 nicht verdrängen |
| P3 | Vorschau (`/api/v1/privacy/preview`), Dry-run, Policy-Simulation, Verbindungstest | kein Nutzerpfad mit Provideraufruf; eigenes Kontingent (GAP-SCL-08) |

Regeln: (1) Strikte Priorität nur für P0; zwischen P1 und P2 gilt ein garantierter Mindestanteil für P2 (Startwert 25 % der Slots **[A]**), damit grosse Anfragen nicht verhungern. (2) Innerhalb jeder Klasse Deficit Round Robin über Tenant-Warteschlangen mit Quantum in Arbeitseinheiten: Ein Mandant mit vielen grossen Anfragen erhält denselben GPU-Anteil wie einer mit vielen kleinen, nicht dieselbe Stückzahl. (3) Obergrenze gleichzeitig belegter Slots je Tenant und je Anfrage. (4) Tenant-Quote als Token-Bucket in Arbeitseinheiten je Minute im `CounterPort`, zusätzlich zu den Anfrage- und Budgetlimits aus Master v0.2 §01 P08. (5) Fairness-Metriken ohne Mandanten-Label (Vorgabe Track infra): exportiert werden Verteilungsgrössen wie «grösster Tenant-Anteil an belegten Slots»; die mandantenbezogene Auswertung erfolgt über Usage-Daten in PostgreSQL.

Schutzwirkung, gerechnet: Ohne Arbeitsquote belegt ein einzelner Mandant mit zehn gleichzeitigen 64-KiB-Anfragen (160 Chunks, 653 GPU-Sekunden) eine Referenz-GPU mit 8 Slots für fast drei Minuten **[R]**. Mit 25 % Slot-Anteil und Chunk-Parallelität c / 2 bleiben sechs von acht Slots für andere verfügbar.

### 6.4 Wo die Warteschlange lebt

Eine Semaphore im Gateway-Prozess ist nur global, solange genau ein Prozess existiert. Der Track arch sieht «mehrere Worker je Instanz» und horizontale Replikas vor; W Prozesse mit je c zugelassenen Aufrufen schicken bis zu W · c Aufrufe an eine GPU mit c Slots. Die Runtime reiht den Überschuss in eine eigene Warteschlange ein, die keine Mandanten, Klassen oder Fristen kennt (Ollama: 512 Einträge `[S2]`; `llama-server`: in der geprüften README kein Parameter für eine Obergrenze gefunden `[S3]`; vLLM: laut Quelltext ohne `max_num_queued_reqs` unbegrenzt `[S4]`).

| Option | Beschreibung | Bewertung |
|---|---|---|
| WS-1 Ein Data-Plane-Worker besitzt die Warteschlange | genau ein asynchroner Prozess für die Rolle `data`; zweiter Prozess nur als kaltes Ersatzsystem | korrekt und einfach; CPU-Bedarf im Pilot unter 1 % eines Kerns [R]; **Empfehlung Pilot** |
| WS-2 Statische Aufteilung | jeder Worker erhält c / W Slots | einfach; verschenkt Kapazität, Fairness nur je Worker |
| WS-3 Dispatcher | kleiner eigener Prozess (Rolle im selben Image) besitzt Warteschlange, Fairness und die Verbindungen zum Pool; Worker rufen ihn intern auf | global korrekt, Voraussetzung für mehrere Worker und für den Pool; Rohtext durchläuft einen weiteren Prozess derselben Zone; **Empfehlung ab mehr als einem Worker** |
| WS-4 Verteilte Leases im Zähler-Store | Slots als Leases | begrenzt die Parallelität global, kann aber keine faire Reihenfolge herstellen; zusätzliche Latenz je Chunk |
| WS-5 Runtime-eigene Steuerung | vLLM mit `policy=priority`, `max_num_queued_reqs` und `max_num_queued_tokens` (Prefill-Rückstand in Tokens, Ablehnung mit HTTP 503) `[S4]` | nur bei vLLM; keine Mandantenfairness |

## 7. Latenzbudget für p95 ≤ 5 s

### 7.1 Aufteilung (2 KiB, eine Anfrage gleichzeitig, V1 auf Referenz-GPU)

Master v0.2 §08: «≤ 5 s für vollständige lokale Privacy-Prüfung bei 2 KiB Text und geringer Parallelität, exkl. externer Modellzeit». Budget für den Eingabepfad; alle Werte sind Budgets **[A]**, keine Messwerte, ausser wo vermerkt.

| Stufe (Track arch) | Inhalt | Budget p95 | Grundlage |
|---|---|---|---|
| L1 | TLS, Body lesen | 30 ms | [A] |
| L2 | Authentisierung | 20 ms | HMAC-Vergleich 0.001 ms [M]; ein DB-Lesezugriff [A] |
| L3 | Admission, Zähler | 20 ms | [A] |
| L4 | Parsing, Schema, Normalisierung | 10 ms | Kern unter 0.1 ms [M] |
| L5 | Policy-Snapshot | 20 ms | [A] |
| L6 | Audit-Start, Commit | 30 ms | [A] |
| L7 | Regel-Scanner | 10 ms | 0.4 ms bei 20 Mustern [M] |
| L7 | Wartezeit Klassifizierer | 500 ms | [A]; Abschnitt 6.1 |
| L7 | Inferenz | 3'600 ms | [R] siehe unten |
| L7 | Validierung, Span-Auflösung, Vereinigung, Policy | 20 ms | [A] |
| L8 | Transformation, deterministischer Recheck | 20 ms | [A] |
| L9 | Egress-Gate, Commit | 30 ms | [A] |
| L12 | Audit-Abschluss, Commit | 30 ms | [A] |
| – | Reserve | 660 ms | – |
| | **Summe** | **5'000 ms** | |

Was das Inferenzbudget bedeutet: 3.6 s abzüglich 0.27 s Eingabe ergeben 3.33 s Ausgabe, also 383 Tokens und damit höchstens **rund 19 eindeutige Entitäten** in 2 KiB; mit 20 % Aufschlag für grammatikgeführte Ausgabe rund 15 **[R]**. Das p95 der Latenz ist damit im Wesentlichen das p95 der Entitätszahl im Testkorpus. Die Messvorschrift muss die Entitätsdichte des 2-KiB-Texts festlegen, sonst ist das Ziel nicht prüfbar (GAP-SCL-02).

**Output-Filter.** Ob das Ziel ihn einschliesst, lässt die Spec offen (auch GAP-LAI-13). Rechnung für eine Antwort von 2 KiB: 0.3 s Warten, 1.1 s Inferenz, 0.05 s Regeln und Validierung, zusammen rund 1.5 s **[R]**. Wäre das im 5-s-Ziel enthalten, blieben für die Eingabeinferenz 2.1 s (Reserve unangetastet: 3.6 − 1.45) bis 2.8 s (Reserve von 0.66 s vollständig verbraucht) und damit 10–14 Entitäten **[R]**: für V1 mit 8B nicht robust erreichbar, für V2 und V3 voraussichtlich schon. Vorschlag NFR-SCL-01/02 in Abschnitt 13.

### 7.2 Zehn parallele Anfragen

Zehn gleichzeitig eintreffende, typische 2-KiB-Anfragen (S_1 = 2.07 s), nur Inferenzanteil **[R]**; Median als Mittel der 5. und 6. Fertigstellung:

| Betriebsart | erste fertig | Median | letzte fertig | Durchsatz |
|---|---|---|---|---|
| 1 Slot (Ollama-Default) | 2.1 s | 11.4 s | 20.7 s | 0.48 /s |
| 4 Slots, α = 0.15 | 3.0 s | 6.0 s | 8.4 s | 1.19 /s |
| 10 Slots, α = 0.15 | 4.9 s | 4.9 s | 4.9 s | 2.05 /s |
| 10 Slots, α = 0.03 | 2.6 s | 2.6 s | 2.6 s | 3.80 /s |
| Kaskade, 1 Slot | 0.6 s | 3.4 s | 6.2 s | 1.61 /s |
| Kaskade, 10 Slots, α = 0.15 | 1.5 s | 1.5 s | 1.5 s | 6.9 /s |

Was passiert: (1) Seriell überschreiten acht von zehn Anfragen 5 s, obwohl jede einzeln nur 2.1 s braucht. (2) Mit Slots wird jede einzelne Anfrage langsamer (Faktor 1 + α · (c − 1)), der Gesamtdurchsatz steigt. (3) Das Ziel p95 ≤ 5 s unter 10 parallelen Anfragen ist für V1 genau dann erreichbar, wenn S_1 · (1 + 9α) plus 0.3 s Nebenzeiten höchstens 5 s ergibt, also **α ≤ 0.14** **[R]**. Das ist die Messgrösse, die der Spike für die Entscheidung «LLM-only tragfähig?» liefern muss (präzisiert HYP-LAI-03). (4) Zusätzlich braucht jede dieser Anfragen später eine Output-Prüfung; im eingeschwungenen Zustand konkurrieren Eingabe- und Output-Prüfungen um dieselben Slots.

## 8. Skalierungsstrategien

| Nr. | Strategie | Wirkung im Modell [R] | Voraussetzung | Grenze oder Risiko |
|---|---|---|---|---|
| ST-1 | Parallel-Slots mit Continuous Batching | Kapazität je GPU mal 3.9 (α 0.15, c 8) bis 11 (α 0.03, c 16) | Runtime mit Batching (`llama-server` Default aktiv `[S3]`, vLLM `[S4]`); Ollama nur mit gesetztem `OLLAMA_NUM_PARALLEL` `[S2]` | Determinismus unter Batching nicht zugesichert (RISK-LAI-08); VRAM wächst mit Slots |
| ST-2 | Kaskade Regeln → Encoder-NER → LLM mit kurzer Ausgabe | W_req 5.72 → 1.74 GPU-s (Faktor 3.3) | Qualitätskriterien im Benchmark erfüllt (Track local-ai) | zwei Dienste; NER braucht CPU: rund 3 Kerne Dauerlast bei 100 Mandanten Basis, falls 0.25 CPU-s je KiB [A] |
| ST-3 | Kleineres Modell (4B) | Faktor 1.5 [A] | Erkennungsqualität ausreichend | Faktor ungemessen |
| ST-4 | Klassifikationslimit 8 KiB im Pilot | W_req 5.72 → 3.45 (minus 40 %); Worst Case je Eingabeprüfung 21.6 statt 177 GPU-s | Produktentscheid; Limit unter dem Body-Limit | 7 % der Anfragen im Modell abgewiesen, bei strikter Grenze bis rund 16 % (5.5); Webchat-Gespräche ohne Verlaufsfenster enden nach rund vier Runden (3.3) |
| ST-5 | Frühe Sperre | bei Regeltreffer einer BLOCK-Kategorie kein LLM-Aufruf | zulässig, weil nur verschärfend (Track local-ai) | spart nur im Umfang der Sperrquote |
| ST-6 | Verlaufsfenster im Webchat | begrenzt das quadratische Wachstum aus 3.3 | UX-Entscheid: nur die letzten k Runden oder B KiB senden, sichtbar anzeigen | Antwortqualität bei langen Gesprächen |
| ST-7 | Klassifizierer-Pool (mehrere GPUs) | linear in N_GPU | Dispatcher (6.4); identisch gepinnte Modelle; Lastverteilung nach geringster ausstehender Arbeit, nicht reihum | jede Instanz muss dieselbe freigegebene Kombination tragen (Readiness-Prüfung) |
| ST-8 | Zustandslose Gateway-Replikas | Verfügbarkeit; Durchsatz irrelevant (4.1) | keine Sticky Sessions, Sitzungen in PostgreSQL, globale Warteschlange | ohne Dispatcher Überbuchung der Inferenz |
| ST-9 | Zeitgesteuerte Pool-Grösse | mittlere Auslastung nur 12–17 % (3.2); Spitzen-GPUs nur zu Bürozeiten | Modell lokal vorgehalten, kein Download zur Laufzeit (Master v0.2 §03); Ladezeit gemessen | Kaltstart; erst sinnvoll ab mehreren GPUs |
| ST-10 | Wechsel auf vLLM | höchste Batching-Effizienz erwartet `[S5]` | gemessener Bedarf über eine Karte (Empfehlung Track local-ai) | Prefix-Cache und Nutzungsstatistik per Default aktiv, höherer VRAM-Bedarf (Track local-ai) |

**Continuous Batching (vLLM) gegen Ollama.** Der Unterschied ist kein Tuning-Detail, sondern Faktor 4 bis 11 in der Kapazität. Ollama mit Defaults verarbeitet seriell und stellt bis zu 512 Anfragen an `[S2]`; für eine Fail-closed-Kette mit Fristen ist das die ungünstigste Kombination (lange unsichtbare Wartezeiten statt früher Ablehnung). `llama-server` und vLLM batchen laufend `[S3][S4]`. Aus Kapazitätssicht stützt das die Empfehlung des Tracks local-ai (Ollama nur für Entwicklung); zwischen `llama-server` und vLLM entscheidet das gemessene α.

**Kosten des Caching-Verbots** (Master v0.2 «Verbindliche Leitplanken», §08, §10 T18), in Kapazität ausgedrückt:

| Verzicht | Mehraufwand [R] | Zulässige Milderung |
|---|---|---|
| Kein Prefix-Cache für den statischen Systemprompt | 500 Tokens je Aufruf = 0.12 s; bei 2.65 Aufrufen je Anfrage 0.33 s: 6 % von W_req in V1, 19 % in V3 | Prüfen, ob sich ein Cache technisch auf den inhaltsfreien statischen Präfix beschränken lässt (Entscheid Track local-ai); sonst hinnehmen |
| Kein Resultat-Cache für bereits geprüfte Texte | Verlaufsfaktor 4.8 nach 10 Runden (3.3) | Verlaufsfenster (ST-6); Deduplikation identischer Felder **innerhalb** einer Anfrage (kein requestübergreifender Zustand) |
| Kein Idempotenz-Cache (§06) | jeder Client-Retry kostet die volle Arbeit erneut | `Retry-After`, Backoff im Webchat |
| Kein inhaltsabhängiger Cache für wiederkehrende Bausteine | Signaturen und Vorlagen werden jedes Mal neu geprüft | keine im MVP |

Eine weitergehende Option wäre ein zustandsloser, vom Gateway signierter Prüfnachweis je Nachricht, den der Client mit dem Verlauf zurücksendet. Das wäre ein schlüsselgebundener Hash über Inhalte und berührt die Invariante «keine Prompt-Hashes» (Master v0.2 §04) zumindest dem Sinn nach. Nicht für den MVP empfohlen; nur mit eigenem Security-Review und ADR.

**Limits als Schutz** (Master v0.2 §06: «konfigurierbare Startlimits»):

| Limit | Begrenzt | Worst Case trotz Limit [R] | Bewertung |
|---|---|---|---|
| Payload 64 KiB | Eingabetokens auf höchstens 65'536 | 65–177 GPU-s je Anfrage, das 31- bis 86-Fache der Referenz | schützt Speicher und Parser, nicht die GPU |
| 30 Nachrichten | Zahl der Felder | wenn Chunks keine Feldgrenze überschreiten: bis 30 Aufrufe, fixer Sockel 30 · (500 / 4'050 + 17 / 115) = 8.1 GPU-s auch für kurze Nachrichten | Bündeln kurzer Nachrichten in einen Aufruf prüfen (HYP-SCL-04) |
| `max_tokens` ≤ 2'048 | Grösse der zu prüfenden Antwort auf rund 8 KiB | Output-Prüfung bis 21.6 GPU-s, über dem L11-Budget | je Route tiefer ansetzen |
| fehlt: Klassifikationslimit | Arbeit je Anfrage | – | 8 KiB für den Pilot (ST-4) |
| fehlt: Quote in Arbeitseinheiten | Arbeit je Tenant und Minute | – | Abschnitt 6.3 |
| fehlt: Ausgabedeckel je Klassifikationsaufruf | Dauer je Aufruf | – | Abschnitt 6.2 |

## 9. Dimensionierung Single-Tenant und On-Prem

Last eines einzelnen Mandanten **[R]** und Auslastung einer Referenz-GPU in der Spitzenstunde bei serieller Verarbeitung, Variante V1:

| Mitarbeitende | Anfragen je Tag (Basis / hoch) | Spitzenstunde (Basis / hoch) | Auslastung seriell (Basis / hoch) |
|---|---|---|---|
| 20 | 125 / 312 | 19 / 47 | 0.03 / 0.07 |
| 50 | 312 / 780 | 47 / 117 | 0.07 / 0.19 |
| 100 | 624 / 1'560 | 94 / 234 | 0.15 / 0.37 |
| 250 | 1'560 / 3'900 | 234 / 585 | 0.37 / 0.93 |

Serielle Verarbeitung hält P(Warten > 3 s) unter 5 % nur bis etwa 15 % Auslastung **[R]** (Ein-Bediener-Näherung). Daraus folgen Hardwareklassen, beschrieben über Fähigkeiten statt Produkte; Preise stehen im internen Dokument (nicht im Repo).

| Klasse | Zielgrösse | GPU für die Klassifikation | CPU / RAM / Platte [A] | Topologie (Track infra) | Betriebsart | Redundanz |
|---|---|---|---|---|---|---|
| S | bis rund 50 Mitarbeitende; Pilot- und Testinstallationen | 1 GPU, mindestens 16 GB VRAM, g ≥ 0.6; alternativ ohne GPU in einer NER-only-Variante mit eingeschränkter externer Route (Option Track local-ai) | 8 Kerne / 32 GB / 250 GB NVMe | Einzelhost | 4B oder Kaskade; 2–4 Slots | keine; Wiederanlauf über Restore (RTO ≤ 4 h, Master v0.2 §08) |
| M | 50 bis 250 Mitarbeitende | 1 GPU, 24 GB VRAM, g ≥ 1.0 | 16 Kerne / 64 GB / 500 GB NVMe | Einzelhost oder App und Inferenz getrennt | jede Variante; 8 Slots | zweiter Host als warmes Ersatzsystem, falls 99.5 % zugesagt werden |
| L | 250 Mitarbeitende mit hoher Nutzung, zugesagte Verfügbarkeit oder zusätzliches lokales Generationsmodell | 2 Inferenzknoten (N+1) mit je 24–48 GB VRAM; Generationsmodell auf eigener GPU | je Knoten 16 Kerne / 64 GB; Datenbank getrennt; 1 TB | getrennte Zonen | jede Variante; 8–16 Slots; Dispatcher | N+1 für Inferenz, Datenbank mit Replikat |

Begründungen und Hinweise:

- **g ≥ 0.6 für Klasse S:** Mit g = 0.6 dauert die 2-KiB-Referenzprüfung in V1 2.07 / 0.6 = 3.45 s **[R]** und liegt damit knapp unter dem Inferenzbudget von 3.6 s aus 7.1, ohne Spielraum: schon bei zwei belegten Slots (α = 0.15) sind es 4.0 s, bei höherer Entitätsdichte mehr. Mit 4B (Faktor 1.5 **[A]**) 2.3 s. Die in `[S1]` ausdrücklich als 16-GB-Varianten bezeichneten Karten liegen bei 43 % (RTX 4060 Ti 16GB) und 63 % (RTX 5060 Ti 16GB) der RTX 3090; andere Karten der Liste mit 16 GB VRAM (zum Beispiel RTX 4080 mit 98 %; VRAM-Angabe UNVERIFIZIERT (Modellwissen)) sind deutlich schneller. VRAM allein bestimmt g also nicht. Klasse S setzt 4B oder Kaskade voraus, weil am unteren Rand (g = 0.6) V1 das Budget nur ohne Parallelität hält.
- **RAM:** Modell im Dateicache, NER-Modell (bis 3 GB laut Track local-ai), PostgreSQL und Gateway; 32 GB sind eine Annahme mit Reserve, keine Messung.
- **Lokales Generationsmodell** (Variante B der Spec, lokale Route): eigene GPU, eigene Dimensionierung (Master v0.2 §08: Trennung von Klassifikation und Generierung). Dieselbe Formel mit O = Antworttokens: 500 Tokens bei 115 Tokens/s (8B) sind 4.3 s, bei 70 Tokens/s (Qwen3 14B Q4_K auf RTX 3090 `[S1]`) 7.1 s je Antwort im Einzelstrom **[R]**. Der Generationsserver ist dann der grössere GPU-Verbraucher als der Klassifizierer; ein Latenzziel dafür fehlt in der Spec (GAP-SCL-10).
- **Referenz gegen Ziel:** Alle Zahlen beziehen sich auf die RTX 3090 als Entwicklungsmaschine (Master v0.2 §03). Vor einer Hardwareempfehlung an Kunden ist g auf der Zielkarte zu messen (SCL-10); die Anforderung CON-046 verlangt genau das.

## 10. Messplan

### 10.1 Referenzhardware und Protokoll

Zwei Referenzkonfigurationen: **R-DEV** (RTX 3090, 24 GB, Entwicklungsmaschine gemäss Master v0.2 §03) und **R-PROD** (GPU-Klasse der Pilotumgebung, offen bis ADR-004). Jeder Messbericht dokumentiert: GPU-Modell und VRAM, Treiber- und CUDA-Version, Leistungsbegrenzung, CPU, RAM, Betriebssystem und Kernel, Runtime mit Version und Image-Digest, Modell-Digest und Quantisierung, Kontext, Slotzahl, Batch-Parameter, Prompt- und Schema-Version, Korpus-Version, Lastprofil und Lastgenerator mit Version. GPU-Läufe finden ausserhalb der PR-Pipeline statt (GAP-INF-11).

Werkzeuge (Lizenzabklärung im Track stack): Locust 2.48.0, MIT `[S9]`, für Lasttests gegen das Gateway; es bietet Wartezeitfunktionen für konstante Rate und Poisson-Ankünfte `[S10]`. GuideLLM 0.9.0, Apache-2.0 `[S9]`, für Messungen direkt am Inferenzdienst mit den Profilen `synchronous`, `concurrent`, `constant`, `poisson` und `sweep` `[S10]`. Das Server-Benchmark von llama.cpp verwendet k6 `[S10]` (AGPL-3.0); als reines Testwerkzeug denkbar, hier nicht nötig.

Korpus: ausschliesslich synthetische Texte (Master v0.2 §10) in den Grössenklassen 0.5, 2, 8, 24 und 64 KiB, je Klasse mit spärlicher, typischer und dichter Entitätsbelegung, DE/EN/FR, dazu Worst-Case-Texte (Ziffern, Base64-ähnlich, 30 kurze Nachrichten). Fake Provider mit einstellbarer Latenz und Antwortgrösse.

### 10.2 Lastprofile

| ID | Profil | Zweck | Bezug |
|---|---|---|---|
| LP-1 | ein Strom, je Grössen- und Dichteklasse mindestens 200 Anfragen | v_pp, v_gen, φ, S_1; Abgleich mit Tabelle 5.3 | NFR-002, M-02 |
| LP-2 | geschlossene Last mit 1, 2, 4, 8, 10, 16 gleichzeitigen 2-KiB-Anfragen; Slotzahl variiert | α und η(c); p95 bei 10 parallelen Anfragen | NFR-003, M-03, HYP-SCL-01 |
| LP-3 | offene Last (Poisson) mit λ der Szenarien aus 3.2, Faktoren 0.5, 1, 2; Grössenmix aus 3.3; 30 Minuten | Wartezeiten, Auslastung, Abgleich mit 6.1 | T11 |
| LP-4 | zwei bis fünf Mandanten, einer mit 10-facher Last und Maximalgrössen | Fairness, Quoten, keine Vermischung zwischen Mandanten | T11, T18 |
| LP-5 | Überlast: 2- und 3-faches der gemessenen Kapazität, danach Entlastung | kontrollierte Degradation, Erholung | T11 |
| LP-6 | Dauerlast 4 h bei U = 0.6 | Speicherwachstum, VRAM-Stabilität, Drift der Latenz | T11 |
| LP-7 | Störungen unter Last: Inferenzdienst beenden, Datenbank trennen, Provider verzögern | fail closed, Circuit Breaker, keine verwaisten Anfragen | T03, T16 |
| LP-8 | Datenbank isoliert: Transaktionsmix des Lifecycle mit RLS, 10- bis 100-fache Szenariolast | Commit-Latenz, RLS-Overhead, Poolgrösse | HYP-SCL-06 |
| LP-9 | Regel-Scanner isoliert: 2, 8, 64 KiB, adversariale Eingaben je Muster | ms je Scan, Blockierdauer der Ereignisschleife | RISK-ARCH-06 |

Offene Last ist für LP-3 und LP-5 zwingend: Ein geschlossener Lastgenerator wartet auf Antworten und unterschätzt Wartezeiten bei Überlast systematisch.

### 10.3 Metriken (nur Metadaten, keine Inhalte, kein Mandanten-Label)

- **Gateway:** Latenz-Histogramm je Stufe L1–L12, Verzögerung der Ereignisschleife, offene Anfragen, CPU und Speicher je Worker, Antwortcodes (200, 403, 413, 429, 503, 504).
- **Warteschlange:** Rückstand in Arbeitseinheiten je Klasse, Wartezeit je Klasse, Ablehnungen nach Grund (Quote, Frist, Rückstand), abgebrochene Aufträge, grösster Tenant-Anteil.
- **Inferenz:** Eingabe- und Ausgabetokens je Aufruf, Tokens/s je Phase, belegte Slots je Decode-Schritt, zurückgestellte Anfragen (`llama-server` liefert diese Zähler über `/metrics` `[S3]`), VRAM-Spitze, GPU-Auslastung und Temperatur. Daraus abgeleitet: η, α, Chunks je Anfrage, Entitäten je KiB (als Zählwert).
- **Datenbank:** Transaktionen/s, Commit-Latenz, Pool belegt und Pool-Wartezeit je Rolle, Sperrwartezeiten.
- **Geschäftsnah:** Goodput (erfolgreich geprüfte Anfragen je Sekunde), Anteil gesperrter Anfragen nach Grund, Anteil Antworten, die nach Providerkosten verworfen wurden.

### 10.4 Abnahme- und Abbruchkriterien

Abnahme «kontrollierte Degradation» für T11 (Vorschlag **[A]**, vor dem Lauf festzulegen): (1) Bei zweifacher Überlast bleibt das p95 angenommener Anfragen unter dem 1.5-Fachen des Ziels. (2) Abgewiesene Anfragen erhalten innerhalb von 200 ms `429` oder `503` mit `Retry-After`. (3) Der Goodput beträgt mindestens 80 % der gemessenen Maximalkapazität. (4) Erholung auf Normalwerte innerhalb von 30 s nach Entlastung. (5) Kein Kontingent wird überzogen (Limits atomar). (6) Jede angenommene Anfrage hat ein Abschlussereignis im Audit.

Ein Lauf wird abgebrochen und nicht gewertet, wenn: (a) ein Canary oder Rohtext in Logs, Metriken oder im Fake Provider ausserhalb des erlaubten transformierten Inhalts auftaucht (Sicherheit vor Leistung); (b) eine Anfrage den Fake Provider ohne vollständige Prüfung erreicht (Release-Blocker); (c) andere Fehler als 429/503/504 mehr als 1 % ausmachen; (d) LP-1 das Ziel um mehr als Faktor 2 verfehlt (höhere Profile sind dann sinnlos); (e) OOM, thermische Drosselung oder ein Runner-Absturz auftritt; (f) identische Eingaben unter Last zu unterschiedlichen Entscheiden führen (Batching-Variante gestoppt, RISK-LAI-08); (g) der Lastgenerator selbst gesättigt ist; (h) Rückstand oder Speicher ohne Grenze wachsen.

### 10.5 Hypothesen dieses Tracks

| ID | Hypothese | Messung |
|---|---|---|
| HYP-SCL-01 | α ≤ 0.15 bei 8 Slots auf `llama-server` (8B Q4_K_M, R-DEV); η(c) folgt der Form aus 5.2 | LP-2 |
| HYP-SCL-02 | Mittlere Entitätsdichte in typischen Geschäftstexten ≤ 5 je KiB, p95 ≤ 10 je KiB | Zählung am synthetischen Korpus; später Metadaten aus dem Pilot |
| HYP-SCL-03 | Die Ziel-GPU erreicht g ≥ 1.0 gegenüber R-DEV | LP-1 auf R-PROD |
| HYP-SCL-04 | Bündeln mehrerer kurzer Nachrichten in einen Aufruf senkt die Arbeit, ohne Recall zu kosten | LP-1 mit 30 kurzen Nachrichten, Qualitätsvergleich |
| HYP-SCL-05 | Ein Abbruch durch das Gateway gibt den Slot in der Runtime innerhalb von 100 ms frei | LP-7, Slot-Metriken |
| HYP-SCL-06 | RLS erhöht die Latenz der Lifecycle-Transaktionen um weniger als 10 %; Commit p95 ≤ 10 ms auf der Zielplattform | LP-8 |
| HYP-SCL-07 | Die Wartezeiten aus LP-3 liegen höchstens 50 % über der Erlang-Näherung aus 6.1 | LP-3 |
| HYP-SCL-08 | Privacy-Kern-CPU je Anfrage bleibt unter 5 ms bei 8 KiB und 50 Mustern | LP-9 |

## 11. Wann eine Aufteilung des Monolithen angezeigt ist

Master v0.2 §02: «Erst bei gemessenem Bedarf aufteilen». Der Track arch nennt Auslöser (dort Abschnitt 10.1); hier die Kapazitätssicht mit Schwellen **[A]**. Massgebend ist jeweils eine Überschreitung in der Spitzenstunde an mindestens fünf Arbeitstagen.

| Auslöser (Messgrösse) | Erste Reaktion ohne Aufteilung | Aufteilung angezeigt, wenn |
|---|---|---|
| Mehr als ein Data-Plane-Worker nötig (CPU eines Workers über 60 %, oder aktiv/aktiv verlangt) | – | sofort: Dispatcher als eigene Prozessrolle (6.4, WS-3) |
| Verzögerung der Ereignisschleife p95 über 50 ms bei Klassifizierer-Auslastung unter 50 % | Musterbudget, weitere Worker | Regel-Scan über 50 % der Worker-CPU: Privacy Engine als eigener Dienst (Übereinstimmung mit Track arch) |
| Klassifizierer-Auslastung über 60 % oder Wartezeit P1 p95 über 2 s | Slots, Limits, weitere GPU im Pool | nie: der Inferenzdienst ist bereits getrennt |
| NER-Stufe der Kaskade belegt über 50 % der Gateway-Host-CPU | NER auf eigenen Host | NER als eigener Dienst mit eigener Skalierung |
| Zählertransaktionen über 30 % der DB-Transaktionszeit oder Sperrwartezeit auf Zählerzeilen p95 über 10 ms | Zeilen je Tenant und Fenster feiner schneiden | Zähler-Adapter auf Valkey (ADR-012) |
| Summe der Verbindungspools über 70 % von `max_connections` | Poolgrössen senken | Pooler vorschalten |
| Admin-Abfragen (Audit-Liste, Export) erhöhen Commit-p95 der Data Plane über 20 ms | Indizes, Zeitfenster begrenzen | Lesereplikat für Control Plane und Exporte |
| Audit-Tabelle grösser als der Arbeitsspeicher der Datenbank | – | Zeitpartitionierung (Master v0.2 §05; Faustregel `[S6]`) |
| Mehr als drei Inferenzknoten oder zeitgesteuerte Skalierung im Betrieb | Skripte | Orchestrierung prüfen (Master v0.2 §08: Kubernetes erst bei Bedarf) |

Rechnerisch tritt im Lastmodell bis 100 Mandanten keiner der Gateway- oder Datenbank-Auslöser ein; realistisch sind der Dispatcher (sobald Verfügbarkeit zwei aktive Worker verlangt) und der Pool.

## 12. Befunde zur Spezifikation

| ID | Befund | Spec-Stelle | Schwere |
|---|---|---|---|
| GAP-SCL-01 | Kein Mengengerüst: Nutzende, Anfragen, Textgrössen und Spitzenlast je Mandant fehlen; Kapazität und Quoten sind nicht ableitbar | §01, §08 Ziele | hoch |
| GAP-SCL-02 | Latenzziel unterbestimmt: Entitätsdichte des Testtexts, «geringe Parallelität», Einschluss des Output-Filters und Hardware fehlen; für 10 parallele Anfragen nur Messpflicht, für 8 und 64 KiB kein Ziel | §08 Ziele | hoch |
| GAP-SCL-03 | Limits und Zeitbudget unvereinbar: Eine Anfrage am Limit kostet das 31- bis 86-Fache der Referenz und passt in kein interaktives Budget; es fehlt ein Klassifikationslimit | §06 Data Plane, §08 Ziele | hoch |
| GAP-SCL-04 | «Bounded queue» ohne Ort, Grösse, Einheit, Prioritäten und Fairness; prozesslokale Begrenzung ist bei mehreren Workern nicht global | §08 Local AI Deployment, §02 | hoch |
| GAP-SCL-05 | Rate- und Budgetlimits sind in Anfragen, Tokens und Kosten des Providers gedacht; die knappe Ressource (GPU-Arbeit des Klassifizierers) hat keine Quote. «Concurrencylimits» ohne Werte | §01 P08, §04 DoS/Kosten | hoch |
| GAP-SCL-06 | 99.5 % Verfügbarkeit bei fail closed ohne Redundanzvorgabe für den Inferenzdienst; unklar, ob das Ziel die Inferenz einschliesst | §08 Ziele, §03 Fail closed | hoch |
| GAP-SCL-07 | Verlaufsprüfung ohne Wiederverwendung führt zu quadratisch wachsender Last; keine Vorgabe für Verlaufsfenster | §06 Data Plane, §07, §10 T18 | mittel |
| GAP-SCL-08 | Vorschau, Dry-run, Policy-Simulation und Verbindungstest verbrauchen Klassifiziererkapazität ohne Priorität und Kontingent | §06, §07 | mittel |
| GAP-SCL-09 | «Dokumentierte Referenzhardware» nicht benannt; Entwicklungs-GPU und Produktions-GPU können sich um Faktoren unterscheiden | §03, §08 Ziele | mittel |
| GAP-SCL-10 | Lokaler Generationsserver (lokale Route) ohne Kapazitäts- und Latenzziel | §01 P05, §08 | mittel |
| GAP-SCL-11 | `503 PRIVACY_UNAVAILABLE` ohne `Retry-After`; Überlast, Störung und «zu gross» nicht unterscheidbar (ergänzt GAP-LAI-09, GAP-ARCH-02) | §06 Fehlervertrag | mittel |
| GAP-SCL-12 | Kein Streaming plus zwei Prüfungen ergibt 14 s und mehr wahrgenommene Latenz; die UX-Anforderung «möglichst wenig Reibung» hat kein Gesamtlatenzziel | §01 Personas, §06, §07 | mittel |

## 13. Skalierungsrisiken und Empfehlungen

| ID | Risiko | Stufe | Gegenmassnahme |
|---|---|---|---|
| RISK-SCL-01 | Batching-Effizienz schlechter als angenommen: GPU-Bedarf mal 3 bis 4 | hoch | LP-2 vor jeder Hardwarebestellung; Kaskade als zweiter Hebel |
| RISK-SCL-02 | Entitätsdichte höher als angenommen: Ausgabe dominiert, p95 verfehlt | hoch | Dichte im Korpus und im Pilot zählen; Ausgabedeckel; Kaskade |
| RISK-SCL-03 | Endlastige Grössen und Verlauf: wenige Anfragen binden die halbe Kapazität | hoch | Klassifikationslimit, Klassen P1/P2, Chunk-Parallelitätsgrenze, Verlaufsfenster |
| RISK-SCL-04 | Ziel-GPU deutlich langsamer als die Referenz (g unter 1) | hoch | g auf R-PROD messen; Auswahl nach Generationsleistung, nicht nach VRAM |
| RISK-SCL-05 | Einzelne GPU als Ausfallpunkt bei fail closed | hoch | N+1 ab zugesagter Verfügbarkeit; dokumentierter Ersatzhost im Pilot |
| RISK-SCL-06 | Überbuchung durch prozesslokale Warteschlangen: Zeitüberschreitungen, verschwendete GPU-Zeit | hoch | WS-1 im Pilot, WS-3 ab zwei Workern; Runtime-Warteschlange klein halten |
| RISK-SCL-07 | Retry-Stürme nach 503 oder Timeout halten das System in Überlast | mittel | `Retry-After` mit Zufallsanteil, Backoff im Webchat, keine Gateway-Retries nach Timeout, LP-5 |
| RISK-SCL-08 | Ein Mandant monopolisiert die Inferenz | mittel | Slot-Anteil, Arbeitsquote, DRR (6.3), LP-4 |
| RISK-SCL-09 | Determinismus-Anforderung und Batching schliessen sich aus | mittel | Wiederholstabilität unter Last messen; sonst mehrere GPUs statt Slots, mit entsprechendem Mehrbedarf |
| RISK-SCL-10 | Wahrgenommene Latenz ohne Streaming verleitet zum Umgehen des Gateways | mittel | Zustandsanzeigen (Master v0.2 §07), Gesamtlatenzziel, Kaskade, kürzere `max_tokens` |
| RISK-SCL-11 | Lastannahmen weichen vom Basisfall ab: das tiefe Band liegt Faktor 4 darunter, das hohe Faktor 2.5 darüber (Spanne Faktor 10, 3.2) | mittel | Metadaten-Messung ab erstem Pilottag, Kontingente im Pilotvertrag, Modell neu rechnen |
| RISK-SCL-12 | Blockierte Ereignisschleife durch teure oder bösartige Muster | mittel | Musterbudget, LP-9 als CI-Gate; Engine mit linearer Laufzeit als Option (`google-re2` 1.1.20261208, BSD `[S9]`; Eignung ungeprüft) |
| RISK-SCL-13 | Output-Prüfung reisst ihr Budget; bezahlte Antworten werden verworfen | mittel | P0-Vorrang, Budget vor dem Provideraufruf reservieren (Track arch), Encoder-NER für Antworten |
| RISK-SCL-14 | VRAM-Erschöpfung durch Slots mal Kontext; Ausfall bei fail closed | mittel | VRAM fest verplanen (5.6), Start verweigern bei Überplanung, LP-6 |

Empfehlungen in Reihenfolge der Wirkung:

1. **Spike erweitern** um LP-1 und LP-2 (v_pp, v_gen, φ, α) für 4B, 8B und Kaskade auf `llama-server`; ohne diese vier Zahlen ist keine Dimensionierung belastbar.
2. **Slots von Anfang an**; die Adapter-Entwicklung nicht gegen Ollama-Defaults auslegen.
3. **Klassifikationslimit 8 KiB für den Pilot** und Quoten in Arbeitseinheiten; 64 KiB erst nach bestandenem LP-3/LP-4.
4. **Warteschlange mit Fristprüfung, Klassen P0–P3 und DRR** als Teil von ADR-017; im Pilot ein Data-Plane-Worker (WS-1).
5. **Latenzziele je Grössenklasse** und getrennt für den Output-Filter (Vorschläge unten); Entitätsdichte in der Messvorschrift festlegen.
6. **Kaskade bevorzugen**, wenn sie die Qualitätskriterien erfüllt: grösster Hebel neben Batching und zugleich der Weg zu Klasse S.
7. **Verfügbarkeit ehrlich ausweisen:** Pilot mit einer GPU ohne Zusage, N+1 vor der ersten Zusage.
8. **Kapazitätsmetriken ab dem ersten vertikalen Slice** und Nachrechnung dieses Modells nach acht Wochen Pilot.

Vorschläge für messbare Anforderungen (Nummern vergibt der Requirements-Track):

| ID | Vorschlag |
|---|---|
| NFR-SCL-01 | Eingabepfad (L1–L9, L12) p95 ≤ 5 s für 2 KiB mit 10 eindeutigen Entitäten, eine Anfrage gleichzeitig, auf R-PROD |
| NFR-SCL-02 | Output-Prüfung p95 ≤ 2.5 s für eine Antwort von 2 KiB; getrennt ausgewiesen |
| NFR-SCL-03 | Bei 10 gleichzeitigen 2-KiB-Anfragen p95 ≤ 8 s (Startziel) und Durchsatz ≥ 1 Anfrage/s je GPU |
| NFR-SCL-04 | 8 KiB: p95 ≤ 12 s Eingabepfad; über dem Klassifikationslimit deterministische Ablehnung in unter 200 ms |
| NFR-SCL-05 | Unter zweifacher Überlast gelten die Kriterien aus 10.4 |
| NFR-SCL-06 | Kein Mandant belegt mehr als den konfigurierten Slot-Anteil; P1-Wartezeit anderer Mandanten p95 ≤ 2 s während LP-4 |

## 14. Quellen (Abruf jeweils 14.12.2026)

- `[S1]` Hardware Corner, RTX-3090-Benchmarks (Stand laut Seite März 2026; Tabellen «Prompt Processing» und «Token Generation», Liste «Relative Performance (Token Generation)»): https://www.hardware-corner.net/gpu-llm-benchmarks/rtx-3090/
- `[S2]` Ollama FAQ (`OLLAMA_NUM_PARALLEL`, `OLLAMA_MAX_QUEUE`, HTTP 503): https://docs.ollama.com/faq und Quellcode https://raw.githubusercontent.com/ollama/ollama/main/envconfig/config.go
- `[S3]` llama.cpp, Server-README (`--parallel`, `--cont-batching`, `--metrics`, Metrikliste): https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md
- `[S4]` vLLM, Scheduler-Konfiguration im Quellcode (`DEFAULT_MAX_NUM_SEQS`, `max_num_queued_reqs`, `policy`) und Optimierungsdoku (Preemption): https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/config/scheduler.py und https://raw.githubusercontent.com/vllm-project/vllm/main/docs/configuration/optimization.md
- `[S5]` Red Hat Developer, «Ollama vs. vLLM: A deep dive into performance benchmarking» (08.08.2025; A100-PCIE-40GB, GuideLLM 0.2.1): https://developers.redhat.com/articles/2025/08/08/ollama-vs-vllm-deep-dive-performance-benchmarking
- `[S6]` PostgreSQL-Dokumentation (Version 19): Row Security Policies https://www.postgresql.org/docs/current/ddl-rowsecurity.html; `max_connections` https://www.postgresql.org/docs/current/runtime-config-connection.html; `synchronous_commit` https://www.postgresql.org/docs/current/runtime-config-wal.html; Partitionierung https://www.postgresql.org/docs/current/ddl-partitioning.html
- `[S7]` PgBouncer, Feature-Tabelle der Pooling-Modi und Konfiguration: https://www.pgbouncer.org/features.html und https://www.pgbouncer.org/config.html
- `[S8]` Valkey, Dokumentation zu `valkey-benchmark` (Beispielausgabe, Hardware nicht genannt): https://valkey.io/topics/benchmark/
- `[S9]` PyPI-Metadaten: https://pypi.org/pypi/locust/json (2.48.0, 02.12.2026, MIT), https://pypi.org/pypi/guidellm/json (0.9.0, 08.12.2026, Apache-2.0), https://pypi.org/pypi/google-re2/json (1.1.20261208, BSD)
- `[S10]` Locust, Wartezeitfunktionen: https://docs.locust.io/en/stable/writing-a-locustfile.html; GuideLLM-README: https://raw.githubusercontent.com/vllm-project/guidellm/main/README.md; llama.cpp Server-Benchmark: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/bench/README.md; k6-Lizenz: https://raw.githubusercontent.com/grafana/k6/master/LICENSE.md
- `[S11]` Hugging Face, `Qwen/Qwen3-8B`: `config.json` und `tokenizer.json` (SHA-256 `aeb13307…4492dae4`): https://huggingface.co/Qwen/Qwen3-8B
- `[S12]` OpenAI, «How people are using ChatGPT» (15.09.2025; 700 Millionen wöchentlich aktive Nutzende): https://openai.com/index/how-people-are-using-chatgpt/ und «New economic analysis» (22.07.2025; über 2.5 Milliarden Nachrichten pro Tag): https://openai.com/global-affairs/new-economic-analysis/
- `[S13]` Eigene Tokenzählung am 14.12.2026 mit `tokenizers` 0.23.3 und der Datei aus `[S11]` auf synthetischem Geschäftstext DE/EN/FR, Zufallsfolgen und synthetischen Resultat-JSON; Wegwerfskript, nicht im Repo.
- `[S14]` Eigene CPU-Mikromessung am 14.12.2026 (Python 3.13.18, virtuelle CPU Intel Xeon 2.1 GHz, ein Thread, 20 Regex-Muster, synthetischer Text; Median aus 40–200 Läufen); Wegwerfskript, nicht im Repo.
- `[S15]` Rechenmodell dieses Dokuments (alle mit [R] markierten Werte) als Wegwerfskript; Überführung nach `spikes/` mit Ticket SCL-01.
- Projektinterne Bezüge: `docs/architecture/lokale-ki-architektur.md` (Tokenmengen, KV-Geometrie, Hypothesen HYP-LAI), `docs/architecture/architekturvalidierung.md` (Lifecycle L1–L12, Abschnitte 7.5, 7.6, 10.1), `docs/infrastructure/infrastrukturplanung.md` (Topologien, Metrik-Labels).

Nicht verifiziert und im Text markiert: Batching-Effizienz jeder Runtime; Geschwindigkeit von 4B; Aufschlag für grammatikgeführte Ausgabe; Relativgeschwindigkeit von L4, A30 und L40S; Verhalten des Interpreter-Locks bei Regex-Aufrufen; Speicherbedarf der Offset-Abbildung; Wirkung der Unterabfrage-Kapselung bei RLS; Slot-Freigabe bei Abbruch; Ausgabegeschwindigkeit und Rate-Limits der Provider. Die Seite der Studie hinter `[S12]` (NBER) nennt die Nachrichtenzahl im Abstract nicht; verwendet wurden nur die beiden OpenAI-Seiten.

## 15. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheidung | Optionen | Empfehlung |
|---|---|---|---|
| E1 | Mengengerüst für die Planung | (a) Basiswerte aus Abschnitt 3 übernehmen; (b) erst nach Discovery festlegen; (c) Kontingente vertraglich vorgeben | (a) als Planungsgrundlage, (c) für den Pilot (Nutzende und Anfragen je Monat begrenzen), (b) zur Validierung |
| E2 | Definition des Latenzziels | (a) 5 s nur Eingabepfad; (b) 5 s inklusive Output-Filter; (c) Ziele je Grössenklasse und getrennt für den Output-Filter | (c) gemäss NFR-SCL-01 bis -04; deckt sich mit E7 des Tracks local-ai |
| E3 | Klassifikationslimit beim Pilotstart | (a) 64 KiB wie Body-Limit; (b) 8 KiB; (c) 16 KiB | (b), nur zusammen mit E7 (b), weil die 5. Chat-Runde im Modell 8 KiB überschreitet; Erhöhung nach bestandenem Lasttest |
| E4 | Redundanz der Inferenz | (a) eine GPU, keine Verfügbarkeitszusage im Pilot; (b) N+1 ab Pilotstart; (c) N+1 ab erster vertraglicher Zusage | (a) für den Pilot mit dokumentiertem Ersatzhost, (c) danach |
| E5 | Referenzhardware für die Abnahme | (a) RTX 3090 der Entwicklung; (b) GPU-Klasse der Produktionsumgebung; (c) beide | (c): Spike auf R-DEV, Abnahme der Ziele auf R-PROD |
| E6 | Einheit der Quoten | (a) Anfragen je Zeit; (b) Arbeitseinheiten (Textmenge) je Zeit; (c) beides | (c): Anfragen als sichtbares Kontingent, Arbeitseinheiten als technischer Schutz |
| E7 | Verlauf im Webchat | (a) immer vollständig senden; (b) Fenster nach Grösse mit sichtbarem Hinweis; (c) Nutzende wählen | (b) |
| E8 | Vorschau und Dry-run | (a) gleiche Priorität wie Nutzerverkehr; (b) tiefste Klasse mit eigenem Kontingent | (b) |
| E9 | Gewicht der Kapazität bei der Variantenwahl (ADR-003) | (a) nur Qualität entscheidet; (b) bei erfüllten Qualitätskriterien entscheidet der Ressourcenbedarf | (b), entspricht der Entscheidungsregel des Tracks local-ai |

Nicht geklärt in diesem Track: sämtliche Inferenzleistungswerte ausser den zitierten Einzelstromzahlen für 8B auf der RTX 3090; die reale Nutzung je Mandant; die Leistungsfähigkeit der in der Schweiz mietbaren GPU-Klassen; das Verhalten der Runtimes bei Abbruch und Überlast. Keine dieser Fragen lässt sich ohne Messung beantworten.

## 16. Auswirkungen auf das Backlog

Neue Tickets im Epic `SCL`; Abhängigkeiten zu Spec-Tickets und zu Tickets anderer Tracks in Klammern.

| Ticket | Inhalt | Abhängigkeit | Abnahme | Grösse | Release-Hinweis |
|---|---|---|---|---|---|
| SCL-01 | Kapazitätsmodell als parametrisiertes Skript unter `spikes/`; Nachrechnung mit Messwerten | LAI-02 | alle [R]-Tabellen reproduzierbar; Abweichung Modell gegen Messung dokumentiert | S | S0 |
| SCL-02 | Inferenz-Mikrobenchmark LP-1/LP-2: v_pp, v_gen, φ, α für 4B, 8B, Kaskade; R-DEV und R-PROD | LAI-02, INFRA-02 | Messbericht gemäss 10.1; HYP-SCL-01/-03 entschieden | M | S0–S2 |
| SCL-03 | Lasttest-Harness (Locust), synthetischer Korpus nach Grösse und Dichte, Fake Provider mit Latenzprofil | API-01, QA-01 | LP-3 bis LP-7 automatisiert ausführbar | M | S3 |
| SCL-04 | Klassifizierer-Warteschlange: Arbeitsschätzung, Fristprüfung, Klassen P0–P3, DRR je Tenant, Chunk-Parallelitätsgrenze, Abbruchweitergabe | LAI-10, ARCH-06 | LP-4, LP-5; NFR-SCL-05/-06 | L | S3 |
| SCL-05 | ADR und Umsetzung «globale Warteschlange»: WS-1 für den Pilot, Dispatcher (WS-3) als Ausbaupfad | SCL-04, ADR-001, ADR-017 | kein Überbuchen der Slots bei zwei Workern im Test | M | S3 (ADR), nach Pilot (WS-3) |
| SCL-06 | Quoten in Arbeitseinheiten und Slot-Anteile im `CounterPort` | COST-01, ADR-012 | T11: Limits atomar, auch für Arbeitseinheiten | M | S3 |
| SCL-07 | Klassifikationslimit und deterministischer Fehlercode für «zu gross» | API-01, LAI-06, ADR-020 | Ablehnung in unter 200 ms, kein Klassifikationsaufruf | S | S2 |
| SCL-08 | Kapazitätsmetriken aus 10.3 und Alarme (Auslastung, Wartezeit, Ablehnungen, verworfene Antworten) | LAI-12, OPS-01 | Dashboard ohne Inhalte und ohne Mandanten-Label | M | S5 |
| SCL-09 | Datenbank-Lastprofil LP-8: Transaktionsmix, RLS-Overhead, Commit-Latenz, Poolgrössen, Partitionierungsentscheid | DB-01 | HYP-SCL-06 entschieden; Startwerte der Pools festgelegt | S | S1–S3 |
| SCL-10 | Leistungs-Gate für den Regel-Scanner (LP-9) in der CI; Musterbudget je Policy | PRIV-01 | Scan über 64 KiB unter Grenzwert; adversariale Eingaben ohne Laufzeitexplosion | S | S2 |
| SCL-11 | Dimensionierungsleitfaden S/M/L mit Messwerten und Kompatibilitätsliste für On-Prem | SCL-02, OPS-01 | CON-046 erfüllt; Leitfaden verweist auf Messberichte | S | S5 |
| SCL-12 | Webchat: Verlaufsfenster, Hinweis bei Kürzung, Backoff nach 429/503 | UI-01 | E2E-Test; Last je Gespräch begrenzt | S | S4 |
| SCL-13 | Überlast- und Erholungstest als Release-Gate, Runbook «Kapazität» | SCL-03, SCL-04 | Kriterien aus 10.4 erfüllt | S | S5 |

Auswirkungen auf bestehende Tickets: **PRIV-01** erhält Slots, Ausgabedeckel und Abbruchweitergabe als Adapteranforderung und misst gegen `llama-server`, nicht nur gegen Ollama. **COST-01** (Quoten) wird um Arbeitseinheiten erweitert und hängt für T11 von SCL-03 ab. **API-01** braucht `Retry-After` für 503 und einen Code für «zu gross». **PRIV-03** (Output-Filter) braucht die Prioritätsklasse P0 und die Budgetreservation vor dem Provideraufruf. **OPS-01** nimmt die Kapazitätsmetriken und den Ersatzhost für die Inferenz auf. **DISC-01** erhebt die Parameter ANN-01 bis ANN-06. Die Messpflicht NFR-003 erhält mit NFR-SCL-03 einen Zielwert.
