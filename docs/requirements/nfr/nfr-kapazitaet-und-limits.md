# Nichtfunktionale Anforderungen: Kapazität, Limits und Lastverhalten

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §01 P08, §02 Request Lifecycle, §04 Threat Model (DoS/Kosten), §06 Data Plane und Fehlervertrag, §08 Local AI Deployment und Initiale technische Ziele, §10 T11 und T18; NFR-003, NFR-SCL-01 bis -06

Rolle: Requirements Engineer. Dieses Dokument enthält **keine Messwerte**. Es legt harte Limits, Warteschlangen- und Fairnessanforderungen, das Lastprofil für Tests und das sichtbare Verhalten unter Überlast fest.

## 1. Zweck, Abgrenzung und Kennzeichnung

1. Grundlage ist `docs/architecture/skalierbarkeit-und-kapazitaet.md` (im Folgenden «Kapazitätsdokument»): Lastmodell (Abschnitt 3), Warteschlange und Fairness (Abschnitt 6), Messplan mit LP-1 bis LP-9 (Abschnitt 10), NFR-SCL-01 bis -06 (Abschnitt 13). Herleitungen stehen dort und werden nicht wiederholt. Dieses Dokument widerspricht ihm nicht; wo es präzisiert, steht das in Abschnitt 8.
2. Fehlercodes und Header folgen `docs/architecture/api-vertrag.md` (4.4, 6.5, 6.6) und `docs/design/api/fehlerkatalog.md`. Latenzbudgets und Timeouts stehen in `nfr-latenzbudget.md` (NFR-LAT-01 bis -12) und werden hier nur referenziert.
3. Kennzeichnung jedes Zielwerts: **[S]** wörtlich aus der Spezifikation; **[V]** Vorschlag mit Begründung; **[A]** Annahme. Die Spezifikation nennt drei Zahlenlimits (64 KiB, 30 Nachrichten, 2048 `max_tokens`), verlangt «Parallelität deckeln, bounded queue und Timeouts» ohne Werte und verlangt Durchsatz und p95 bei 10 parallelen Anfragen als Messung **ohne Zielwert**. Jeder Durchsatz-, Warteschlangen- und Quotenwert hier ist deshalb [V].
4. Nicht Gegenstand: Hardwarewahl, Modellwahl, Kosten und Preise (internes Dokument, nicht im Repo). Budgetbeispiele verwenden synthetische Einheiten.
5. **Demo-Schnitt D1** (Charter Abschnitt 13: ein Prozess, SQLite, Klassifizierer optional, kein Lasttest): Es gelten NFR-CAP-01 bis -03 (Limits aus §06), NFR-CAP-05 (nicht abschaltbar), NFR-CAP-12 (kein Fail-open) und NFR-CAP-11 in vereinfachter Form (429 mit `Retry-After` bei Rate- und Parallelitätslimit des Demo-Administrators). Messungen im Demo sind kein Kapazitätsnachweis. Mit Ollama-Defaults arbeitet die Inferenz seriell (Kapazitätsdokument, Geltungsbereich).

## 2. Harte Limits

Regeln:

1. Ein Limit ist **hart**, wenn seine Überschreitung die Anfrage vor jedem Provideraufruf deterministisch ablehnt. Kein Limit schneidet still ab (§03 «bei Überlänge oder Trunkierung blockieren statt stillschweigend abschneiden»).
2. Die Werte der Spalte «Plattformgrenze» sind Obergrenzen des API-Vertrags v1. Mandanten- oder Routenwerte dürfen tiefer liegen, nie höher (api-vertrag.md 4.4). Eine Anhebung ist eine Vertragsänderung.
3. Kein Limit ist abschaltbar. Die Werte 0, negativ, leer oder «unbegrenzt» verhindern den Start (analog NFR-LAT-12).
4. Die Prüfreihenfolge folgt `privacy-preview.md` Regel 8 bzw. `chat-completions.md` Regel 5: 413/415 → 401 → 403 → 429 → 400 → Policy → Prüfung. Der früheste Verstoss bestimmt die Antwort.

| Nr. | Limit | Plattformgrenze | Beleg | Konfigurierbar | Bei Überschreitung |
|---|---|---|---|---|---|
| L1 | Request-Body, gemessen an den gelesenen Bytes | 65'536 Bytes (64 KiB) | [S] §02 Schritt 1, §06 «konfigurierbare Startlimits» | je Mandant/Route nur tiefer | 413 `PAYLOAD_TOO_LARGE` |
| L2 | Anzahl Nachrichten | 1 bis 30 | [S] §06 | nur tiefer | 400 `INVALID_REQUEST` (Schema); tieferer Mandantenwert: `details.reason: LIMIT_EXCEEDED` |
| L3 | `max_tokens` | 1 bis 2048 | [S] §06 | nur tiefer, je Route | 400 `INVALID_REQUEST` |
| L4 | Klassifikationslimit (Summe aller zu prüfenden Textfelder) | Pilot 8 KiB [V]; nach bestandenem LP-3/LP-4 bis 64 KiB | [V] Kapazitätsdokument ST-4, E3: Eine Maximalanfrage kostet das 31- bis 86-Fache der Referenzprüfung | nur tiefer als L1 | 413 `PAYLOAD_TOO_LARGE`, nie 503 (Wiederholen ändert nichts); Code endgültig gemäss OP-PC-02 |
| L5 | Länge je Textfeld | 65'536 Codepoints | [A] abgeleitet aus L1 (`tenant-term-lists.md` N8) | nein | BLOCK, nie abschneiden |
| L6 | Anfragerate je Mandant | Pilot 60 je Minute [V] | [V] rund 20-fache mittlere Spitzenstundenrate im hohen Band (1'170 · 0.15 / 60 ≈ 3 je Minute, Kapazitätsdokument 3.1) | ja, durch Tenant-Owner nur tiefer; höher nur Plattformbetrieb | 429 `RATE_LIMITED`, `reason: RATE_LIMIT`, `Retry-After` |
| L7 | Anfragerate je Akteur | Pilot 20 je Minute [V] | [V] verhindert, dass ein Servicekonto die Mandantenquote allein verbraucht | ja | wie L6 |
| L8 | Offene Data-Plane-Anfragen je Mandant | Pilot 10 [V] | [V] entspricht der Messgrösse «10 parallele Anfragen» (§08) | ja | 429, `reason: CONCURRENCY_LIMIT`, `Retry-After` |
| L9 | Offene Data-Plane-Anfragen je Akteur | Pilot 4 [V] | [V] Webchat braucht 1, Servicekonten wenige; Preview hat 2 (`privacy-preview.md` 6.1) | ja | wie L8 |
| L10 | Arbeitsquote je Mandant (Token-Bucket in GPU-Sekunden je Minute) | Startformel: Slot-Anteil (L13) · η(c) · 60 GPU-Sekunden je Minute und GPU; Wert nach LP-2 [V] | [V] Kapazitätsdokument 6.3 Regel 4 | ja | 429, `reason: RATE_LIMIT` |
| L11 | Budget je Mandant und Periode (synthetische Einheit, z. B. Tokens je Monat) | vertraglich je Mandant; kein Plattformwert | [S] §01 P08 «Rate-/Budgetlimits», §04 «tenantbezogene Quoten» | ja | 429, `reason: BUDGET_EXHAUSTED`, `Retry-After` bis Periodenwechsel, `X-Should-Retry: false` |
| L12 | Parallel-Slots je Inferenzinstanz | Pilot 8 [A] | [S] §08 «Parallelität deckeln»; Wert [A] ANN-15 | nur Plattformbetrieb | Einreihen in die Warteschlange (Abschnitt 3) |
| L13 | Slot-Anteil je Mandant | höchstens 50 % bis 7 Mandanten, 25 % ab 8 [A] | Kapazitätsdokument 6.2 | nur Plattformbetrieb | Auftrag wartet; bei verfehlter Frist 503 |
| L14 | Chunk-Parallelität je Anfrage | höchstens c / 2 Slots [A] | Kapazitätsdokument 6.2 | nur Plattformbetrieb | Auftrag wartet |
| L15 | Rückstand der Gateway-Warteschlange | P1: 8 GPU-Sekunden je GPU; gesamt 20 GPU-Sekunden [A] | [S] §08 «bounded queue»; Wert Kapazitätsdokument 6.2 | nur Plattformbetrieb | 503 `PRIVACY_UNAVAILABLE`, `Retry-After` (Änderungsvorschlag ÄV-CAP-01) |
| L16 | Warteschlange der Inferenz-Runtime | höchstens c Einträge [V] | [V] Ollama-Default 512 Einträge (Kapazitätsdokument [S2]) würde die Gateway-Warteschlange und ihre Fairness umgehen | nur Plattformbetrieb | Runtime-503 → Gateway 503, kein Egress |
| L17 | Preview-Aufrufe | 10 je Minute und 100 je Tag je Akteur; 1'000 je Tag je Mandant; 2 parallel [A] | `privacy-preview.md` 6.1 (A-PV-07); §06 «Rate-limited» | ja | 429, `RATE_LIMIT` oder `CONCURRENCY_LIMIT` |
| L18 | Offene Anfragen je Data-Plane-Worker (global) | 100 [V] | [V] Kapazitätsdokument 4.3 nennt bis 83 gleichzeitig offene Anfragen im Lastmodell; Reserve rund 20 % | nur Plattformbetrieb | 503 `PRIVACY_UNAVAILABLE`, `Retry-After` |

## 3. Warteschlange, Wartezeit und Mandanten-Fairness

### 3.1 Regeln

1. Im Pilot besitzt genau ein Data-Plane-Worker die Klassifizierer-Warteschlange (WS-1, Kapazitätsdokument 6.4). Ein zweiter aktiver Worker ist erst mit Dispatcher (WS-3) zulässig; sonst überbuchen prozesslokale Semaphoren den Inferenzdienst (GAP-SCL-04).
2. Die Warteschlange ist in Arbeitseinheiten (GPU-Sekunden) begrenzt, nicht in Stück (Kapazitätsdokument 6.2).
3. Annahmeprüfung vor dem Einreihen: Übersteigt Rückstand / η + w die Restfrist, wird sofort mit 503 abgelehnt. Spätes Abbrechen nach verbrauchter GPU-Zeit ist zu vermeiden.
4. Klassen P0 (Output-Prüfung) bis P3 (Vorschau, Dry-run) gemäss Kapazitätsdokument 6.3; strikte Priorität nur für P0; P2 erhält mindestens 25 % der Slots [A].
5. Fairness innerhalb jeder Klasse: Deficit Round Robin über Mandanten-Warteschlangen mit Quantum in Arbeitseinheiten.
6. Fairness-Metriken tragen kein Mandanten-Label; exportiert wird der grösste Mandantenanteil an belegten Slots. Mandantenbezogene Auswertung nur über Usage-Daten (§08 «Labels begrenzen»).

### 3.2 Zielwerte für Wartezeit

| Klasse | Maximale Wartezeit (Frist) | Wartezeit p95 unter Pilotlast | Status |
|---|---|---|---|
| P0 Output-Prüfung | 5 s | ≤ 1 s | Frist [A] Kapazitätsdokument 6.2; p95 [V] |
| P1 Eingabe, ein Chunk | 2 s | ≤ 0.5 s | Frist [A]; p95 [V] = Budget B6 aus NFR-LAT-03 |
| P2 Eingabe, mehrere Chunks | 5 s | ≤ 2 s | Frist [A]; p95 [V] |
| P3 Vorschau | 1 s | keiner | Frist [A]; P3 darf unter Last abgelehnt werden |

«Pilotlast» ist das Profil LP-3 mit λ des Pilot-Basisszenarios (Abschnitt 4). Die Frist ist die harte Obergrenze: Kein Auftrag wartet länger, ohne mit 503 beendet zu werden.

### 3.3 Messverfahren im Lasttest

| Messverfahren | Profil (Kapazitätsdokument 10.2) | Auswertung |
|---|---|---|
| M-CAP-1 Warteschlangengrenze | LP-5 mit 2- und 3-facher gemessener Kapazität, offene Last (Poisson) | Rückstand je Klasse (Maximum über den Lauf) ≤ L15; Speicher des Workers ohne Wachstum nach Entlastung |
| M-CAP-2 Wartezeit | LP-3 Faktor 1 und 2, 30 Minuten | Histogramm der Wartezeit je Klasse; p95 gegen 3.2; Maximum ≤ Frist + 100 ms Messtoleranz [V] |
| M-CAP-3 Fairness | LP-4: 3 Mandanten, einer mit 10-facher Last und Maximalgrössen bis L4 | (a) Slot-Anteil des lauten Mandanten je 10-s-Fenster ≤ L13; (b) P1-Wartezeit der übrigen p95 ≤ 2 s (NFR-SCL-06); (c) Anteil abgelehnter Anfragen der übrigen ≤ 1 % [V] |
| M-CAP-4 Abweisung | LP-5 | Zeit von Annahme der Verbindung bis zur 429/503-Antwort p99 ≤ 200 ms (Kapazitätsdokument 10.4 Kriterium 2) |
| M-CAP-5 Runtime-Warteschlange | LP-2 mit 16 gleichzeitigen Aufträgen bei c = 8 | Zahl der in der Runtime wartenden Aufträge ≤ L16 (Runtime-Metrik oder Zählung im Adapter) |

Gemeinsame Bedingungen: Lastgenerator mit offener Last für LP-3 und LP-5; Fake Provider mit fester Antwortzeit; ausschliesslich synthetische Texte; Abbruchkriterien (a) bis (h) aus Kapazitätsdokument 10.4 gelten unverändert.

## 4. Lastprofil für Pilot und Ausbau (Annahme)

Alle Werte sind **Annahmen** aus dem Lastmodell des Kapazitätsdokuments (3.1, 3.2; ANN-01 bis ANN-05). Die Spezifikation enthält kein Mengengerüst (GAP-SCL-01); Master v0.2 §01 verlangt, das Datenvolumen in der Discovery zu erheben.

| Profil | Mandanten | Band | Anfragen je Tag | λ Spitzenstunde | Testlast für Abnahme [V] |
|---|---|---|---|---|---|
| Pilot | 3 | tief / Basis / hoch | 351 / 1'404 / 3'510 | 0.015 / 0.058 / 0.146 je s | LP-3 mit 0.058 und 0.146 je s; LP-5 mit 2- und 3-facher **gemessener** Kapazität |
| Ausbau A | 25 | tief / Basis / hoch | 2'925 / 11'700 / 29'250 | 0.12 / 0.49 / 1.22 je s | LP-3 mit 0.49 und 1.22 je s |
| Ausbau B | 100 | tief / Basis / hoch | 11'700 / 46'800 / 117'000 | 0.49 / 1.95 / 4.88 je s | LP-3 mit 1.95 je s; 4.88 je s nur nach Entscheid über Pool (Kapazitätsdokument 5.5) |

Grössenmix: Tabelle 3.3 des Kapazitätsdokuments [A]; im Pilot gekappt bei L4 (8 KiB). Antwortgrösse 2 KiB [A] (ANN-20).

Abgleich mit dem Lastmodell:

1. Die Zahlen sind unverändert aus Kapazitätsdokument 3.2 übernommen; es gibt kein zweites Mengengerüst.
2. Der Pilot-Durchsatzbedarf im hohen Band (0.146 je s) liegt unter dem Startziel von NFR-SCL-03 (≥ 1 Anfrage je s und GPU) mit Faktor rund 7. Kapazität ist im Pilot keine Durchsatz-, sondern eine Latenz- und Verfügbarkeitsfrage (Kapazitätsdokument 5.5 Ziffer 1).
3. Die Spanne tief bis hoch beträgt Faktor 10 (RISK-SCL-11). Deshalb ist L6 an das hohe Band gebunden, nicht an den Basisfall.
4. Nach acht Wochen Pilot werden ANN-02, ANN-03 und ANN-05 aus Metadaten nachgerechnet; weicht λ um mehr als Faktor 2 vom Basisfall ab, werden L6 bis L10 neu festgelegt [V].

## 5. Atomare Quoten- und Budgetlimits (T11)

### 5.1 Regeln

1. Zähler laufen über einen `CounterPort` (Kapazitätsdokument 4.4; PostgreSQL zuerst, Redis-kompatibler Dienst nach §02 optional). Prüfen und Buchen ist eine atomare Operation; getrenntes «lesen, dann schreiben» ist unzulässig.
2. **Budget-Reservation vor dem Provideraufruf:** Reserviert wird die obere Schranke der Anfrage (geschätzte Eingabetokens plus `max_tokens` der Anfrage). Nach der Antwort wird auf den tatsächlichen Verbrauch abgerechnet und die Differenz freigegeben. Liefert der Provider keine Usage (§06), bleibt die Reservation als Verbrauch stehen [V].
3. Parallelitätslimits (L8, L9) als Lease mit Ablaufzeit; Ablaufzeit = Gesamt-Deadline der Anfrage plus 10 s [V], damit ein abgestürzter Worker keinen Platz dauerhaft belegt.
4. Die Atomarität gilt über alle Worker und Replikas; ein prozesslokaler Zähler erfüllt T11 nicht.
5. **Zählerdienst nicht verfügbar:** Ablehnung ohne Provideraufruf (fail closed). HTTP 503; Code gemäss OP-FK-02 des Fehlerkatalogs (offen). Kein Weiterarbeiten «ohne Limit».
6. Eine Policy- oder Limitänderung während paralleler Anfragen wirkt ab der nächsten Annahmeprüfung; bereits erteilte Reservationen bleiben gültig (konsistent mit T09).

### 5.2 Prüfbares Kriterium

| Prüfung | Aufbau | Erwartung |
|---|---|---|
| T11-A Budget | Restbudget eines Mandanten reicht für genau k = 5 Reservationen mit `max_tokens` = 2048; 50 gleichzeitige Anfragen über 2 Worker | genau 5 Anfragen erreichen den Fake Provider; 45 erhalten 429 `BUDGET_EXHAUSTED` mit `X-Should-Retry: false`; Summe der Buchungen ≤ Budget |
| T11-B Parallelität | L8 = 10; 40 gleichzeitige Anfragen eines Mandanten, Fake Provider hält jede 2 s | zu keinem Zeitpunkt mehr als 10 offene Anfragen dieses Mandanten am Fake Provider; übrige 429 `CONCURRENCY_LIMIT` |
| T11-C Rate | L6 = 60 je Minute; 120 Anfragen in 10 s | höchstens 60 angenommen innerhalb des Fensters; Rest 429 `RATE_LIMIT` mit `Retry-After` ≥ 1 |
| T11-D Lease-Ablauf | Worker während offener Anfrage beenden | Lease frei spätestens nach Ablaufzeit (5.1 Regel 3); kein dauerhaft verlorener Platz |
| T11-E Zählerausfall | Zählerdienst während Last trennen | 0 Provideraufrufe ohne erfolgreiche Zählerbuchung; nur 503 |

Wiederholung: je Prüfung 100 Läufe [V]. Abnahme: **0 Überziehungen in allen Läufen**. Eine einzige Überziehung ist ein Release-Blocker, kein statistischer Ausreisser.

## 6. Sichtbare Überlast und kontrollierte Degradation

### 6.1 Entscheidungstabelle

| Ursache | HTTP und Code | `details.reason` | `Retry-After` | Wiederholbar | Provider kontaktiert |
|---|---|---|---|---|---|
| Mandant über Rate oder Arbeitsquote (L6, L7, L10) | 429 `RATE_LIMITED` | `RATE_LIMIT` | immer [S] | ja | nein |
| Mandant über Parallelität (L8, L9) | 429 `RATE_LIMITED` | `CONCURRENCY_LIMIT` | immer [S] | ja | nein |
| Budget erschöpft (L11) | 429 `RATE_LIMITED` | `BUDGET_EXHAUSTED` | bis Periodenwechsel; plus `X-Should-Retry: false` | nein, Administration informieren | nein |
| Warteschlange voll oder Frist nicht haltbar (L15, L18, 3.1 Regel 3) | 503 `PRIVACY_UNAVAILABLE` | Überlast [V] | ja [V], ÄV-CAP-01 | ja | nein |
| Frist im Inferenz-Slot abgelaufen | 503 `PRIVACY_UNAVAILABLE` | Überlast [V] | ja [V] | ja | nein |
| Inferenzdienst ausgefallen | 503 `PRIVACY_UNAVAILABLE` | Ausfall [V] | nein (ÄV-FK-06) | erst nach Behebung | nein |
| Output-Prüfung nach Versand nicht möglich | 503 `PRIVACY_UNAVAILABLE` | – | nein; `X-Should-Retry: false` | nicht automatisch | ja (bereits erfolgt) |
| Text über Klassifikationslimit (L4) | 413 `PAYLOAD_TOO_LARGE` | `limit_exceeded` [V] | nein | nur gekürzt | nein |

Regeln:

1. `Retry-After` in ganzen Sekunden (api-vertrag.md 6.6). Bei Überlast-503: aufgerundet Rückstand / η plus Zufallsanteil 0 bis 2 s, mindestens 1 s, höchstens 60 s [V]; der Zufallsanteil verhindert Retry-Stürme (RISK-SCL-07).
2. Keine Ausweichroute, kein Umgehen der Prüfung, kein Herabsetzen der Prüftiefe unter Last (§08 «Keine automatische externe Ausweichroute», «keine Fail-open-Option»). «Kontrollierte Degradation» heisst ausschliesslich: weniger Anfragen annehmen, nicht weniger prüfen.
3. Das Gateway wiederholt nach Timeout nicht selbst (Kapazitätsdokument 6.2).
4. Der Webchat zeigt die Wartezeit aus `Retry-After` an und sendet nicht automatisch erneut (Fehlerkatalog 4.7, SCL-12).
5. Metriken: Antwortcodes 413, 429, 503 je Grund (Quote, Parallelität, Budget, Frist, Rückstand), ohne Mandanten-Label und ohne Inhalte (Kapazitätsdokument 10.3).

### 6.2 Abnahme «kontrollierte Degradation»

Es gelten die sechs Kriterien aus Kapazitätsdokument 10.4 (NFR-SCL-05), hier als NFR-CAP-13 bis -15 in die Anforderungstabelle übernommen, ohne Wertänderung.

## 7. Anforderungen

| ID | Anforderung | Erfüllungskriterium | Messverfahren | Zielwert Pilot | Zielwert Ausbau | Bezug Master v0.2 |
|---|---|---|---|---|---|---|
| NFR-CAP-01 | Bodylimit wird an den gelesenen Bytes durchgesetzt. | Anteil korrekt abgelehnter Bodies > Grenze; kein Lesen über Grenze + 1 Byte hinaus | API-Test mit 65'536, 65'537 Bytes und falschem `Content-Length` | 100 % 413 bei 65'537 [S Wert] | wie Pilot | §02 Schritt 1; §06 |
| NFR-CAP-02 | Nachrichten- und `max_tokens`-Limit werden im Schema durchgesetzt. | Anfragen mit 31 Nachrichten oder `max_tokens` 2049 abgelehnt, 30 und 2048 angenommen | Contract-Test (API-05) | 100 % [S Werte] | wie Pilot | §06 Data Plane |
| NFR-CAP-03 | Mandanten- und Routenlimits liegen nie über der Plattformgrenze. | Anzahl akzeptierter Konfigurationen mit Wert > Plattformgrenze | Konfigurationstest je Limit L1 bis L3 | 0 [V] | 0 | §06 «konfigurierbare Startlimits» |
| NFR-CAP-04 | Klassifikationslimit lehnt Überlänge deterministisch ab, ohne Abschneiden. | Antwortzeit und Code bei L4 + 1 Byte; Zahl gekürzter Prüfungen | API-Test; Prüfung der Klassifizierer-Aufrufe am Adapter | 413 in < 200 ms (NFR-SCL-04); 0 Kürzungen [S für «nicht abschneiden»] | Wert L4 nach LP-3/LP-4 [V] | §03 Verarbeitungsstrategie; §06 |
| NFR-CAP-05 | Kein Limit L1 bis L18 ist abschaltbar. | Anzahl erfolgreicher Starts mit 0, negativ, leer, «unbegrenzt» | Konfigurationstest je Limit, drei Varianten | 0 Starts [V] | 0 | §08 «Hard limits …, keine Fail-open-Option» |
| NFR-CAP-06 | Die Gateway-Warteschlange ist begrenzt. | Maximaler Rückstand je Klasse ≤ L15 | M-CAP-1 | ≤ 8 GPU-s (P1), ≤ 20 GPU-s gesamt je GPU [A] | nach Lasttest neu festlegen (ADR-017) [V] | §08 Local AI Deployment |
| NFR-CAP-07 | Kein Auftrag wartet länger als die Frist seiner Klasse. | Maximum der Wartezeit je Klasse | M-CAP-2 | Frist aus 3.2 + 100 ms [A/V] | wie Pilot | §08 «bounded queue und Timeouts» |
| NFR-CAP-08 | Wartezeit unter Pilotlast bleibt klein. | p95 der Wartezeit je Klasse | M-CAP-2 bei LP-3 Faktor 1 | P0 ≤ 1 s, P1 ≤ 0.5 s, P2 ≤ 2 s [V] | gleich, bei λ des Ausbauprofils [V] | §08; NFR-LAT-03 |
| NFR-CAP-09 | Ein Mandant verdrängt andere nicht. | (a) Slot-Anteil ≤ L13; (b) P1-Wartezeit der übrigen p95 ≤ 2 s; (c) Ablehnungen der übrigen ≤ 1 % | M-CAP-3 (LP-4) | (a) 50 % [A]; (b) 2 s [V] = NFR-SCL-06; (c) 1 % [V] | (a) 25 % ab 8 Mandanten [A]; (b), (c) wie Pilot | §04 «tenantbezogene Quoten»; §10 T11, T18 |
| NFR-CAP-10 | Die Runtime-Warteschlange umgeht die Gateway-Warteschlange nicht. | Aufträge in der Runtime-Warteschlange ≤ L16 | M-CAP-5 | ≤ c [V] | ≤ c je Instanz | §08 «Parallelität deckeln» |
| NFR-CAP-11 | Überlast und Quotenüberschreitung sind am Code unterscheidbar und tragen `Retry-After`. | Anteil der 429 mit `Retry-After` und `reason`; Anteil der Überlast-503 mit `Retry-After` | LP-5; API-Test API-11 | 429: 100 % [S]; Überlast-503: 100 % [V] (ÄV-CAP-01) | wie Pilot | §06 Fehlervertrag |
| NFR-CAP-12 | Unter Last erreicht keine ungeprüfte oder teilgeprüfte Anfrage den Provider. | Anzahl Fake-Provider-Aufrufe ohne vollständigen Prüfnachweis im Audit | LP-5, LP-7; Abgleich Fake-Provider-Aufzeichnung mit Audit | 0 [S] (NFR-014) | 0 | §02 Schritt 5; §08; §10 T03, T11 |
| NFR-CAP-13 | Angenommene Anfragen bleiben unter zweifacher Überlast schnell. | p95 angenommener Anfragen ≤ 1.5 · Ziel | LP-5, 2-fach | Faktor 1.5 [V] (Kapazitätsdokument 10.4 Nr. 1) | wie Pilot | §10 T11 |
| NFR-CAP-14 | Abweisung erfolgt früh und die Nutzleistung bleibt erhalten. | (a) Abweisungszeit p99; (b) Goodput | M-CAP-4; LP-5 | (a) ≤ 200 ms [V]; (b) ≥ 80 % der gemessenen Maximalkapazität [V] (10.4 Nr. 2, 3) | wie Pilot | §10 T11 |
| NFR-CAP-15 | Das System erholt sich nach Entlastung. | Zeit bis p95 und Rückstand wieder auf Normalwerten | LP-5, Entlastungsphase | ≤ 30 s [V] (10.4 Nr. 4) | wie Pilot | §10 T11 |
| NFR-CAP-16 | Quoten-, Budget- und Parallelitätslimits sind atomar. | Überziehungen in T11-A bis T11-D | Abschnitt 5.2, je 100 Läufe | 0 [S «Limits atomar»] | 0, mit ≥ 2 Workern bzw. Replikas | §10 T11; §01 P08 |
| NFR-CAP-17 | Ausfall des Zählerdienstes führt zu Ablehnung, nicht zu unbegrenztem Betrieb. | Provideraufrufe ohne Zählerbuchung | T11-E | 0 [S «keine Fail-open-Option»] | 0 | §08; §04 DoS/Kosten |
| NFR-CAP-18 | Durchsatz und p95 bei 10 parallelen Anfragen werden auf Referenzhardware erhoben. | Messbericht liegt vor | LP-2, M-LAT-2 | Messpflicht [S]; Startziel ≥ 1 Anfrage/s je GPU, p95 ≤ 8 s [V] (NFR-SCL-03) | Produktions-SLO erst nach T20 [S] (NFR-004) | §08 Initiale technische Ziele |
| NFR-CAP-19 | Jedes angenommene Lastprofil ist dokumentiert und nach Pilotbeginn nachgerechnet. | Lastannahmen mit Status [A] und Nachrechnung nach acht Wochen | Review des Messberichts; Usage-Metadaten | Nachrechnung vorhanden [V] | jährlich oder bei Faktor-2-Abweichung [V] | §01 Discovery («Datenvolumen»); §08 «Pilot mit kleinen Instanzen» |

## 8. Abgleich mit bestehenden Anforderungen

| Bestehende ID | Verhältnis |
|---|---|
| NFR-003 | NFR-CAP-18 übernimmt die Messpflicht unverändert; der Zielwert ist der Vorschlag aus NFR-SCL-03. Kein Widerspruch. |
| NFR-004 | Bleibt massgebend; alle Ausbauwerte stehen unter diesem Vorbehalt. |
| NFR-014 | NFR-CAP-12 wendet ihn auf Lastbedingungen an. |
| NFR-SCL-01, -02 | Latenz; gelten über NFR-LAT-01 und -05. Hier nicht geändert. |
| NFR-SCL-03 | = NFR-CAP-18 (Startziel), identisch zu NFR-LAT-06. |
| NFR-SCL-04 | Ablehnungszeit < 200 ms übernommen in NFR-CAP-04; das 8-KiB-Latenzziel (p95 ≤ 12 s) bleibt in NFR-SCL-04. |
| NFR-SCL-05 | Aufgeteilt in NFR-CAP-13 bis -16 (Kriterien 1 bis 5 aus 10.4); Kriterium 6 (Abschlussereignis im Audit) bleibt bei NFR-SCL-05 und den Audit-Anforderungen. Werte unverändert. |
| NFR-SCL-06 | = NFR-CAP-09 (a) und (b); NFR-CAP-09 (c) ergänzt eine Ablehnungsgrenze [V]. |
| NFR-LAT-03 | Budget B6 (≤ 500 ms) ist der P1-Zielwert in NFR-CAP-08. |

Präzisierungen gegenüber dem Kapazitätsdokument (kein Widerspruch, aber neue Werte): L6 bis L9 und L18 sind dort nicht beziffert; sie sind hier [V] und werden in COST-01 festgelegt. Die Runtime-Grenze L16 konkretisiert die Empfehlung «Runtime-Warteschlange klein halten» (RISK-SCL-06).

### Änderungsvorschläge

| ID | Vorschlag | Begründung |
|---|---|---|
| ÄV-CAP-01 | 503 `PRIVACY_UNAVAILABLE` trägt bei Überlast (Rückstand, Frist) immer `Retry-After`, bei Ausfall nicht. | §06 verlangt `Retry-After` nur für 429. Ohne Header kann der Client Überlast nicht von Ausfall unterscheiden (GAP-SCL-11, ÄV-FK-06). |
| ÄV-CAP-02 | `details.reason` für 503 mit den Werten «Überlast» und «Ausfall» (Bezeichner im Track api). | Gleiche Logik wie die Gründe bei 429 (API-ABW-19); erlaubt Webchat-Text und Metrik je Grund. |
| ÄV-CAP-03 | Klassifikationslimit L4 als eigenes, konfigurierbares Startlimit neben den drei Limits aus §06 aufnehmen. | §06 nennt nur das Bodylimit; die Maximalanfrage passt nicht ins Stufenbudget (Kapazitätsdokument Kurzfassung Ziffer 5). |

## 9. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| COST-01 | Festlegung L6 bis L11; atomare Reservation und Abrechnung; T11-A bis T11-E als Abnahme |
| SCL-04, SCL-05 | Umsetzung L12 bis L16, Fristprüfung, DRR; WS-1 im Pilot |
| API-11 | `Retry-After` und `reason` für 429 und Überlast-503 (ÄV-CAP-01, -02) |
| PRIV-01 | Runtime-Konfiguration mit Warteschlange ≤ c (L16), Abbruchweitergabe |
| SCL-12 | Webchat: Anzeige `Retry-After`, kein automatischer Neuversand |
| OPS-01 | Metriken 413/429/503 je Grund ohne Mandanten-Label; Startprüfung NFR-CAP-05 |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-CAP-1 | Klassifikationslimit beim Pilotstart (E3 Kapazitätsdokument) | (a) 64 KiB; (b) 8 KiB mit Verlaufsfenster im Webchat; (c) 16 KiB | (b); Erhöhung nach LP-3/LP-4 |
| OP-CAP-2 | Code bei Überlänge des Klassifikationslimits (OP-PC-02) | (a) 413 `PAYLOAD_TOO_LARGE`; (b) 403 `NOT_ANALYZABLE` | (a), weil der Client kürzen kann |
| OP-CAP-3 | Code bei Ausfall des Zählerdienstes (OP-FK-02) | (a) `SERVICE_UNAVAILABLE` als Zusatzcode; (b) `PRIVACY_UNAVAILABLE` | (a); Entscheid durch den Auftraggeber, da §06 erweitert wird |
| OP-CAP-4 | Mandanten-Rate- und Parallelitätswerte L6 bis L9 | (a) Vorschläge übernehmen; (b) nach Discovery; (c) vertraglich je Pilotmandant | (a) als Startwert, (c) im Pilotvertrag |
| OP-CAP-5 | Budgeteinheit (Tokens oder Geldbetrag) und Verhalten ohne Provider-Usage | (a) Tokens, Reservation bleibt stehen; (b) Geldbetrag je Route | (a) im Pilot; Kostenzuordnung im internen Dokument |
| OP-CAP-6 | Alle Werte [A]/[V] für Slots, Fristen und Rückstand sind ungemessen | – | Festlegung nach LP-2 bis LP-5 auf Referenzhardware (ADR-017) |
