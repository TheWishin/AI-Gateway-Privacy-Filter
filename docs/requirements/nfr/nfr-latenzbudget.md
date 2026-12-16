# Nichtfunktionale Anforderungen: Latenzbudget je Verarbeitungsstufe

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 Request Lifecycle, §03 Fail closed, §06 Fehlervertrag, §08 Initiale technische Ziele; NFR-002 bis NFR-004, NFR-SCL-01 bis -03

Rolle: Requirements Engineer. Dieses Dokument enthält **keine Messwerte**. Es legt Budgets, Messpunkte, Timeouts und Abnahmeregeln fest, gegen die der Modellbenchmark (T20) und die Lastprofile LP-1 und LP-2 messen.

## 1. Zweck, Abgrenzung und Kennzeichnung

1. Master v0.2 §08 nennt genau ein Latenzziel: «p95 zusätzlicher Gateway-Latenz … zunächst ≤ 5 s für vollständige lokale Privacy-Prüfung bei 2 KiB Text und geringer Parallelität, exkl. externer Modellzeit». Dieses Dokument teilt das Ziel auf die Stufen des Request Lifecycle (§02, Schritte 1 bis 8) auf.
2. Die Einzelwerte stammen aus `docs/architecture/skalierbarkeit-und-kapazitaet.md` Abschnitt 7.1 (Budgets) und `docs/architecture/architekturvalidierung.md` Abschnitt 7.5 (Timeouts). Sie werden hier je Spezifikationsschritt zusammengefasst und referenziert. Herleitung, Rechenmodell und Parameter stehen dort und werden nicht wiederholt.
3. Kennzeichnung jedes Zielwerts: **[S]** wörtlich aus der Spezifikation; **[V]** Vorschlag dieses Teams mit Begründung; **[A]** Annahme. Die Spezifikation nennt keine Stufenbudgets und keine Timeout-Werte; alle Stufenwerte sind deshalb [V].
4. Budget und Timeout sind zwei verschiedene Grössen. Das **Budget** ist der p95-Zielwert einer Stufe im Referenzfall. Der **Timeout** ist die harte Obergrenze, nach der die Stufe abbricht und die Anfrage gesperrt wird.
5. Nicht Gegenstand: Latenz des externen Modells (Schritt 6, Provideraufruf), Kapazitätsplanung, Hardwarewahl, Produktions-SLO (NFR-004: erst nach dem Modellbenchmark).
6. **Demo-Schnitt D1** (Charter Abschnitt 13: ein Prozess, SQLite, lokaler Klassifizierer optional, ohne Modell eine gekennzeichnete Namensheuristik): Messungen im Demo sind kein Nachweis für NFR-LAT-01 bis -06 und -10, weil Datenbank, Klassifizierer und Hardware vom Referenzfall abweichen. Die Fail-closed-Regeln NFR-LAT-07 und -12 sowie die Label-Regel NFR-LAT-09 gelten im Demo unverändert. Ist der Klassifizierer im Demo zugeschaltet, gelten seine Timeouts aus 5.2 (B6, B7, B11) [V].

## 2. Referenzfall

| Parameter | Festlegung | Status |
|---|---|---|
| Textgrösse | eine `user`-Nachricht mit 2'048 Bytes UTF-8 (2 KiB), kein Verlauf | [S] Grösse; [A] Einheit Bytes UTF-8 und «eine Nachricht, kein Verlauf» |
| Entitätsbelegung | 10 eindeutige Entitäten, gemischte Kategorien; nur Kategorien, die nach den Standardregeln (§03) pseudonymisiert oder redigiert werden (z. B. PERSON, EMAIL, IBAN), damit jede Anfrage den vollständigen Pfad bis B12 durchläuft | [V] Anzahl aus NFR-SCL-01; ohne diese Festlegung ist das Ziel nicht prüfbar (GAP-SCL-02). [A] Kategorienwahl: Texte mit SECRET, CH_AHV oder HIGH_RISK werden gesperrt und messen nur einen Teilpfad |
| Sprachen | je ein Drittel DE, EN, FR; ausschliesslich synthetische Texte | [V]; Sprachen aus §03, Testdaten aus §10 |
| Parallelität «gering» | genau 1 Anfrage gleichzeitig | [A]; die Spezifikation beziffert «gering» nicht (AMB-16) |
| Parallelität Zusatzmessung | 10 gleichzeitig offene Anfragen | [S] §08 |
| Externe Modellzeit | Fake Provider mit fester, gemessener Antwortzeit; wird abgezogen | [S] «exkl. externer Modellzeit»; Verfahren M-02 |
| Antwort für die Output-Prüfung | 2 KiB Text, 2 Entitäten je KiB | [A] aus ANN-20 |
| Referenzhardware | R-DEV und R-PROD gemäss Messplan 10.1; je Lauf zu dokumentieren | [S] «dokumentierter Referenzhardware»; Benennung offen (GAP-SCL-09) |
| Variante des Klassifizierers | je Kandidat aus dem Modellvergleich ein eigener Lauf | [S] §03 Modellvergleich vor Pilot |

## 3. Budgettabelle

Zuordnung: Spalte «§02» nennt den Schritt des Request Lifecycle, Spalte «L» die Stufe des Tracks arch (`architekturvalidierung.md`, Stufen L1 bis L12). Werte in Millisekunden, p95, Referenzfall mit Parallelität 1.

| ID | Stufe | §02 | L | Budget p95 | Im 5-s-Ziel | Quelle des Werts |
|---|---|---|---|---|---|---|
| B1 | Ingress, Authentisierung, Admission | 1 | L1–L3 | 70 | ja | 7.1: 30 + 20 + 20 |
| B2 | Schema und Normalisierung | 2 | L4 | 10 | ja | 7.1 |
| B3 | Policy-Momentaufnahme laden | 3 | L5 | 20 | ja | 7.1 |
| B4 | Audit-Start (committet) | §04 | L6 | 30 | ja | 7.1 |
| B5 | Regel-Scanner | 4 | L7 | 10 | ja | 7.1 |
| B6 | Wartezeit auf den lokalen Klassifizierer | 4 | L7 | 500 | ja | 7.1 |
| B7 | Inferenz des lokalen Klassifizierers | 4 | L7 | 3'600 | ja | 7.1 |
| B8 | Validierung, Span-Auflösung, Vereinigung, Policy-Entscheid | 4 | L7 | 20 | ja | 7.1 |
| B9 | Transformation und Egress-Recheck (deterministisch) | 5 | L8 | 20 | ja | 7.1 |
| B10 | Egress-Gate, Aufbau der Allowlist-Payload | 6 | L9 | 30 | ja | 7.1 |
| – | Provideraufruf | 6 | L10 | – | nein, externe Modellzeit | [S] §08 |
| B11 | Output-Filter (zweiter Klassifiziererlauf) | 7 | L11 | 2'500 | **nein**, eigenes Budget | NFR-SCL-02; siehe Abschnitt 4 |
| B12 | Audit-Abschluss (committet) | 8 | L12 | 30 | ja | 7.1 |
| – | Reserve | – | – | 660 | ja | 7.1 |

**Nachrechnung.** B1 bis B10 und B12: 70 + 10 + 20 + 30 + 10 + 500 + 3'600 + 20 + 20 + 30 + 30 = 4'340 ms. Mit Reserve 660 ms ergibt das 5'000 ms. Die Summe hält das Ziel ≤ 5 s ein.

Teilsummen: deterministische Stufen (B1 bis B5, B8 bis B10, B12) 240 ms; Klassifizierer (B6 + B7) 4'100 ms, das sind 82 % des Ziels.

Regeln zur Tabelle:

1. **Summe von p95-Werten.** Die Summe der Stufen-p95 ist eine konservative Schranke: Halten alle Stufen ihr Budget, liegt das p95 der Gesamtzeit in der Regel darunter. Verbindlich für die Abnahme ist das **Gesamt-p95** (NFR-LAT-01). Die Stufenbudgets dienen der Diagnose und als Schwelle für Regressionen.
2. **Verschiebung.** Eine Stufe darf ihr Budget überschreiten, solange das Gesamt-p95 hält und die Überschreitung im Messbericht ausgewiesen ist. Ausnahme: Die deterministischen Stufen haben eine eigene Obergrenze (NFR-LAT-02), damit Inferenzzeit nicht stillschweigend auf Kosten der Datenbank- und Auditpfade «eingespart» wird.
3. **B4 und B10** stehen nicht wörtlich in §02. B4 folgt aus §04 («Bei Auditstart nicht verfügbar keine externe Anfrage»), B10 aus Schritt 6 («Providervertrag und Modellroute aktiv prüfen»). Beide zählen zur zusätzlichen Gateway-Latenz. **B2** enthält die Normalisierung wie Abschnitt 7.1 (L4); `architekturvalidierung.md` 5.1 ordnet die Normalisierung dagegen L7 zu. Für die Summe ist das unerheblich; massgebend sind die Messpunkte in 5.2.
4. **B9 ist deterministisch.** Verlangt ein Architekturentscheid für den Egress-Recheck einen zweiten Klassifiziererlauf (GAP-ARCH-03), ist das Budget nicht mehr einhaltbar und dieses Dokument wird neu aufgeteilt (offener Punkt OP-3).
5. **Die Reserve** gehört keiner Stufe. Sie deckt Netzlaufzeit zum Inferenzdienst, Scheduling und Messunschärfe.

## 4. Output-Prüfung und Auslegung des 5-s-Ziels

Die Spezifikation sagt «vollständige lokale Privacy-Prüfung», ohne festzulegen, ob die Prüfung der Modellantwort (§03 Output, §02 Schritt 7) dazugehört (GAP-SCL-02, GAP-LAI-13, AMB-16). Dieses Dokument weist das als offenen Punkt aus und arbeitet bis zum Entscheid mit Auslegung A.

| Auslegung | Inhalt | Folge für das Budget | Bewertung |
|---|---|---|---|
| A | 5 s gelten für den Eingabepfad (B1 bis B10, B12). Die Output-Prüfung hat ein eigenes Budget B11 = 2'500 ms. | Tabelle in Abschnitt 3 unverändert. Zusätzliche Gateway-Latenz je erfolgreicher Anfrage im Referenzfall bis 7'500 ms. | Arbeitsannahme; entspricht Empfehlung E2 (c) in `skalierbarkeit-und-kapazitaet.md` Abschnitt 15 |
| B | 5 s gelten für Eingabe- und Output-Prüfung zusammen. | Für B7 bleiben 5'000 − 740 − 1'500 = 2'760 ms ohne Reserve, mit unveränderter Reserve 2'100 ms. Die 1'500 ms sind der Rechenwert für die Output-Prüfung aus Abschnitt 7.1. | Für die Variante «nur LLM, 8B» laut Abschnitt 7.1 nicht robust erreichbar |

Hinweis zur Nachrechnung: Abschnitt 7.1 des Kapazitätsdokuments nennt für Auslegung B «2.4–2.8 s (mit bzw. ohne Reserve)». Der obere Wert deckt sich mit der Rechnung hier, der untere nicht (2'100 ms bei voller Reserve von 660 ms). Die Differenz ist zu klären (OP-2).

Begründung für B11 = 2'500 ms [V]: Rechenwert 1'500 ms für eine Antwort von 2 KiB plus Zuschlag für die Streuung der Antwortgrösse um den Referenzwert, die das Gateway nicht steuert. Der Wert ist NFR-SCL-02 entnommen und kein Spezifikationswert. Das Budget gilt nur für die Referenzantwort von 2 KiB: Antworten bis zur Obergrenze von 2'048 Tokens (§06; rund 6.9 bis 8.0 KiB laut ANN-20) brauchen nach `skalierbarkeit-und-kapazitaet.md` Abschnitt 4.5 rechnerisch rund 3.9 s Output-Prüfung. Sie liegen ausserhalb von B11, aber innerhalb des Timeouts von 15 s.

## 5. Messpunkte, Metriken, Timeouts und Verhalten bei Überschreitung

### 5.1 Regeln

1. Zeitmessung serverseitig mit monotoner Uhr im Gateway-Prozess. Jede Stufe hat genau einen Start- und einen Endpunkt. Die Stufen des kritischen Pfads überlappen nicht, und ihre Summe plus Providerzeit ergibt die Gesamtzeit der Anfrage (Abweichung höchstens 1 %, sonst ist die Instrumentierung fehlerhaft). Ausnahme: Läuft der Regel-Scanner (B5) parallel zur Klassifizierung (`architekturvalidierung.md` 5.1, L7), wird B5 gemessen und ausgewiesen, zählt für diese Summenprüfung aber nicht. Die Budgetsumme in Abschnitt 3 bleibt dann eine konservative Schranke.
2. Jede Anfrage erhält eine Gesamt-Deadline; jede Stufe erhält `min(Stufenlimit, Restzeit − Reserve)` (`architekturvalidierung.md` 7.5). Die Timeout-Werte unten sind die dort genannten Startwerte [A]; sie werden hier referenziert, nicht neu festgelegt.
3. **Nie Fail-open** (§08: «Hard limits und Timeouts, keine Fail-open-Option»; §03 Fail closed). Eine Überschreitung vor dem Egress führt zu keiner Providerverbindung. Eine Überschreitung nach dem Egress führt dazu, dass die Antwort nicht freigegeben wird.
4. Ein Timeout ist konfigurierbar, aber nicht abschaltbar. Der Wert 0, «unbegrenzt» oder ein fehlender Wert ist ein Konfigurationsfehler; der Dienst startet damit nicht.
5. Rechenlastige Stufen ohne Ein-/Ausgabe (B2, B5, B8, B9) lassen sich in einer asynchronen Ein-Thread-Schleife nicht von aussen unterbrechen. Für sie gilt: Begrenzung über die Eingabelimits (§06), Deadline-Prüfung an der Stufengrenze, Laufzeittests der Muster mit adversarialen Eingaben (RISK-ARCH-06).
6. Keine Wiederholung nach einem Timeout. Eine einzige Wiederholung ist nur bei Transportfehlern zum Klassifizierer und innerhalb der Deadline zulässig (`lokale-ki-architektur.md` Abschnitt 9).
7. Fehlerantworten folgen dem Fehlervertrag §06 und enthalten keine Stufenzeiten, keine Inhalte und keine internen Namen. Codes, die §06 nicht kennt, sind als Vorschlag markiert.

### 5.2 Tabelle je Stufe

| ID | Messpunkt Start | Messpunkt Ende | Wert des Labels `stage` | Timeout (Startwert) | Bei Überschreitung | Egress |
|---|---|---|---|---|---|---|
| B1 | erstes Byte der Anfrage am Gateway-Prozess | `Principal` und `TenantContext` bestimmt, Admission entschieden | `ingress_auth` | Lesen 10 s; L2 bis L6 zusammen 2 s, je DB-Operation 1 s | Lesen: Verbindung schliessen (HTTP-Code offen, OP-5). Zähler oder Auth-Datenbank nicht innert Frist: 503 `SERVICE_UNAVAILABLE` [V] | nein |
| B2 | Beginn des Parsens | normalisierte Analyseansicht mit Offset-Mapping liegt vor | `schema_normalize` | Anteil an 2 s (L2 bis L6) | 503 `SERVICE_UNAVAILABLE` [V] | nein |
| B3 | Beginn der Read-Transaktion | `PolicySnapshot` vollständig und geprüft | `policy_load` | 1 s | 503, Code offen (OP-5); §02 Schritt 3: «Bei Fehler: blockieren» | nein |
| B4 | Beginn des Schreibens von `request.started` | Commit bestätigt | `audit_start` | 1 s | 503, Code offen (OP-5); §04: keine externe Anfrage | nein |
| B5 | Aufruf des Regel-Scanners | Trefferliste liegt vor | `rule_scan` | Anteil an 20 s (L7 und L8) | 503 `PRIVACY_UNAVAILABLE` [S] | nein |
| B6 | Einreihen des Klassifikationsauftrags | Slot zugeteilt | `classifier_wait` | 2 s Wartezeit für interaktive Anfragen (Klasse P1) | 503 `PRIVACY_UNAVAILABLE` [S] mit `Retry-After` | nein |
| B7 | Absenden an den Inferenzdienst | vollständiges Resultat empfangen | `classifier_infer` | 10 s je Klassifikation einschliesslich B6; 20 s hart für L7 und L8 | 503 `PRIVACY_UNAVAILABLE` [S]; Abbruch wird an die Runtime weitergegeben | nein |
| B8 | Resultat empfangen | Policy-Entscheid liegt vor | `merge_decide` | Anteil an 20 s | 503 `PRIVACY_UNAVAILABLE` [S] | nein |
| B9 | Beginn der Transformation | Recheck abgeschlossen, Payload freigegeben oder gesperrt | `transform_recheck` | Anteil an 20 s | 503 `PRIVACY_UNAVAILABLE` [S]; §02 Schritt 5: keine Providerverbindung | nein |
| B10 | Beginn der Prüfung von Route und Provider | `egress.authorized` committet | `egress_gate` | 1 s | 503, Code offen (OP-5) | nein |
| B11 | Antwort vollständig gepuffert | Output-Entscheid liegt vor | `output_filter` | 15 s | 503 `PRIVACY_UNAVAILABLE` [S]; Antwort wird nicht freigegeben, Ereignis im Audit (§03 Fail closed) | bereits erfolgt |
| B12 | Beginn des Schreibens von `request.completed` | Commit bestätigt | `audit_complete` | 3 s einschliesslich höchstens zwei Wiederholungen | Antwort wird nicht freigegeben, Alarm, Start-Ereignis bleibt (§04, T14); HTTP-Code offen (OP-5) | bereits erfolgt |

Der Provideraufruf wird mit denselben Regeln gemessen (`stage` = `provider`), zählt aber nicht zum Budget. Sein Timeout führt zu 504 `PROVIDER_TIMEOUT` [S].

### 5.3 Metriken

| Metrik | Typ | Labels (abschliessend) | Zweck |
|---|---|---|---|
| `gateway_stage_duration_seconds` | Histogramm | `stage` (13 feste Werte aus 5.2), `outcome` (`ok`, `timeout`, `error`, `blocked`) | Stufenzeit im Betrieb |
| `gateway_stage_timeouts_total` | Zähler | `stage` | Alarmierung, Nachweis NFR-LAT-07 |
| `gateway_privacy_overhead_seconds` | Histogramm | `path` (`input`, `output`) | Summe B1 bis B10 und B12 bzw. B11; Betriebsnähe zu NFR-LAT-01 und -05 |

1. Keine weiteren Labels. Insbesondere kein Mandant, kein Akteur, kein Modellalias, keine Sprache, keine Textlänge als freier Wert, keine Kategorie, keine `request_id`. Das umfasst die Liste verbotener Labels in `docs/infrastructure/infrastrukturplanung.md` Abschnitt 11.2 und geht darüber hinaus: Kategorie und Sprache sind dort für andere Metriken zulässig, hier aber zur Begrenzung der Kardinalität ausgeschlossen [V].
2. **Änderungsvorschlag zum Metrikkatalog 11.2:** Dort trägt `gateway_request_duration_seconds` ein Label `phase` mit sechs Werten (auth, detect, transform, provider, output, audit). Diese Auflösung trennt Wartezeit und Inferenz nicht und reicht für die Budgetprüfung nicht aus. Vorschlag: `gateway_request_duration_seconds` bleibt als Gesamtzeit ohne `phase`; die Stufen wandern in `gateway_stage_duration_seconds`. `gateway_detector_duration_seconds` bleibt bestehen und entspricht B7.
3. Histogrammgrenzen [V], so gewählt, dass jedes Budget auf einer Grenze liegt: 0.005, 0.01, 0.02, 0.03, 0.07, 0.25, 0.5, 1, 2.5, 3.6, 5, 8, 10, 20 Sekunden.
4. Für die Abnahme zählen die Einzelzeiten je Anfrage aus dem Messprotokoll (nur Metadaten), nicht die aus Histogrammen interpolierten Quantile.

## 6. Messverfahren

### 6.1 Aufbau

1. Zielsystem: vollständiger Stack (Gateway, PostgreSQL, Zähler-Dienst, Inferenzdienst) auf der dokumentierten Referenzhardware; Fake Provider mit fester Antwortzeit und fester Antwort von 2 KiB.
2. Messgrösse «zusätzliche Gateway-Latenz»: serverseitige Zeit vom Start B1 bis zum Ende B12 abzüglich der gemessenen Zeit der Stufe `provider` (deckt sich mit M-02). Für NFR-LAT-01 wird zusätzlich B11 abgezogen (Auslegung A).
3. Korpus: synthetische Texte gemäss Abschnitt 2, versioniert; keine Wiederholung desselben Texts innerhalb eines Laufs in direkter Folge.
4. Jeder Messbericht nennt die Parameter aus dem Messplan 10.1 des Kapazitätsdokuments (GPU, VRAM, Treiber, CPU, RAM, Runtime mit Digest, Modell-Digest, Quantisierung, Kontext, Slotzahl, Prompt-, Schema- und Korpus-Version, Lastgenerator). Fehlt ein Parameter, gilt der Lauf als nicht gewertet.
5. Abbruchkriterien des Messplans 10.4 gelten unverändert. Ein Lauf mit einem Canary-Fund oder einer ungeprüften Anfrage am Fake Provider wird nie als Latenznachweis gewertet.

### 6.2 Läufe

| Lauf | Parallelität | Zustand | Stichprobe | Ausgewiesen | Bezug |
|---|---|---|---|---|---|
| M-LAT-1 | 1 | warm | mindestens 200 gewertete Anfragen | p50, p95, Maximum gesamt und je Stufe | NFR-LAT-01 bis -05; LP-1, M-02 |
| M-LAT-2 | 10 gleichzeitig offene Anfragen (geschlossene Last) | warm | mindestens 500 gewertete Anfragen, mindestens 50 je Verbindung | Durchsatz, p50, p95, Fehler- und Blockrate, Anteil 503 | NFR-LAT-06; LP-2, M-03 |
| M-LAT-3 | 1 | kalt | mindestens 5 Neustarts des Inferenzdienstes | Zeit bis Bereitschaft; Zeit der ersten Anfrage nach Bereitschaft | NFR-LAT-10 |
| M-LAT-4 | 1 | warm, mit Fehlerinjektion je Stufe | mindestens 20 Injektionen je Stufe | Provideraufrufe, Antwortcode, Zeit bis zur Fehlerantwort | NFR-LAT-07, -08; T03, T16 |

### 6.3 Warm- und Kaltstart

1. **Warm** heisst: Modell geladen, mindestens 20 Aufwärmanfragen verarbeitet und verworfen, Datenbankpools aufgebaut. Nur warme Anfragen zählen für M-LAT-1 und M-LAT-2.
2. **Kalt** heisst: erste Anfrage nach Neustart des Inferenzdienstes oder nach Entladen des Modells. Kaltwerte werden getrennt ausgewiesen und nie mit warmen Werten gemischt.
3. Die Bereitschaftsprüfung (`/health/ready`) meldet erst nach geladenem Modell und einer erfolgreichen synthetischen Aufwärmklassifikation «bereit». Davor erhalten Anfragen 503 `PRIVACY_UNAVAILABLE`. So trifft ein Kaltstart keine Nutzeranfrage.
4. Der Inferenzdienst entlädt das Modell im Betrieb nicht nach Leerlauf. Ob die gewählte Runtime das zulässt, prüft der Spike [A].

### 6.4 Stichprobengrösse und Entscheidregel für p95

Punktschätzung: p95 ist der Wert mit Rang ⌈0.95 · n⌉ der aufsteigend sortierten Zeiten. Für die Abnahme genügt die Punktschätzung nicht, weil sie bei kleinem n stark streut. Entscheidregel [V]: Das Ziel gilt als erfüllt, wenn die verteilungsfreie einseitige obere 95-%-Vertrauensgrenze des p95 den Zielwert nicht überschreitet. Das ist gleichbedeutend mit einer Höchstzahl von Anfragen über dem Zielwert.

| n gewertete Anfragen | Rang der Punktschätzung | Rang der oberen Vertrauensgrenze | Höchstens so viele Anfragen über dem Zielwert |
|---|---|---|---|
| 59 | 57 | 59 | 0 |
| 100 | 95 | 99 | 1 |
| 200 | 190 | 196 | 4 |
| 500 | 475 | 484 | 16 |
| 1'000 | 950 | 962 | 38 |

Nachgerechnet mit der Binomialverteilung (kleinster Rang r mit P(X ≤ r − 1) ≥ 0.95 für X ~ Bin(n, 0.95)); Befehl: `python3 -I` mit `math.comb`, Ergebnis wie Tabelle. Unter n = 59 ist kein Nachweis möglich. n = 200 ist die Mindestgrösse (deckt sich mit M-02 und LP-1). Anfragen mit Fehlerantwort zählen als Überschreitung, nicht als Ausfall der Stichprobe; planmässige Sperren (403 `POLICY_BLOCKED`) kommen im Referenzkorpus wegen der Kategorienwahl in Abschnitt 2 nicht vor.

Die Voraussetzung unabhängiger Messwerte ist bei M-LAT-2 nur näherungsweise erfüllt; deshalb dort die grössere Stichprobe.

## 7. Anforderungen

Zielwert Pilot gilt für die Pilotfreigabe auf R-PROD. Zielwert Ausbau gilt nach der Pilotphase; soweit die Spezifikation das Produktions-SLO erst nach dem Modellbenchmark vorsieht (§08, NFR-004), steht dort «nach T20», und der genannte Wert ist eine Mindestvorgabe.

| ID | Anforderung | Erfüllungskriterium | Messverfahren | Zielwert Pilot | Zielwert Ausbau | Bezug Master v0.2 |
|---|---|---|---|---|---|---|
| NFR-LAT-01 | Die zusätzliche Gateway-Latenz des Eingabepfads (B1 bis B10, B12) hält das Ziel im Referenzfall. | Obere Vertrauensgrenze des p95 ≤ Zielwert | M-LAT-1, Regel 6.4 | ≤ 5 s [S]; Auslegung A ist [A] | nach T20; nicht über 5 s [V] | §08 Initiale technische Ziele; §02 Schritte 1–6, 8 |
| NFR-LAT-02 | Die deterministischen Stufen (B1 bis B5, B8 bis B10, B12) bleiben zusammen klein. | p95 der Summe je Anfrage ≤ Zielwert | M-LAT-1 | ≤ 240 ms [V]: Summe der Budgets aus Abschnitt 3 | ≤ 240 ms [V] | §02 Schritte 1–6, 8; §04 Audit |
| NFR-LAT-03 | Die Wartezeit auf den Klassifizierer (B6) ist begrenzt. | p95 ≤ Zielwert; Maximum ≤ Timeout | M-LAT-1 | ≤ 500 ms [V]: Budget 7.1 | nach T20 [V] | §08 Local AI Deployment («bounded queue und Timeouts») |
| NFR-LAT-04 | Die Inferenz der Eingabeprüfung (B7) hält ihr Budget. | p95 ≤ Zielwert | M-LAT-1, je Modellkandidat | ≤ 3'600 ms [V]: Budget 7.1; entspricht rund 19 Entitäten in 2 KiB | nach T20 [V] | §03 Modellvergleich vor Pilot; §08 |
| NFR-LAT-05 | Die Output-Prüfung (B11) wird getrennt gemessen und hält ein eigenes Budget. | p95 ≤ Zielwert für eine Antwort von 2 KiB | M-LAT-1 | ≤ 2'500 ms [V]: NFR-SCL-02; unter Vorbehalt OP-1 | nach T20 [V] | §02 Schritt 7; §03 Output |
| NFR-LAT-06 | Durchsatz und p95 werden mit 10 parallelen Anfragen erhoben. | Messbericht mit Durchsatz, p50, p95, Fehler- und Blockrate liegt vor | M-LAT-2 | Messpflicht [S]. Startziel p95 ≤ 8 s und ≥ 1 Anfrage/s je GPU [V]: NFR-SCL-03 | nach T20 [S] | §08 Initiale technische Ziele |
| NFR-LAT-07 | Jede Stufe hat einen wirksamen Timeout; eine Überschreitung öffnet nie den Weg zum Provider und gibt nie eine Antwort frei. | Anzahl Provideraufrufe (Injektion vor Egress) und Anzahl freigegebener Antworten (Injektion nach Egress) | M-LAT-4; Auswertung der Fake-Provider-Aufzeichnung | 0 von allen Injektionen [S] | 0 [S] | §08 («Hard limits und Timeouts, keine Fail-open-Option»); §03 Fail closed; T03, T16 |
| NFR-LAT-08 | Nach Ablauf eines Stufen-Timeouts erhält der Client rasch die Fehlerantwort. | Zeit vom Ablauf bis zum Versand der Fehlerantwort, Maximum | M-LAT-4 | ≤ 200 ms [V]: gleiche Schwelle wie Messplan 10.4 für Ablehnungen | ≤ 200 ms [V] | §06 Fehlervertrag |
| NFR-LAT-09 | Stufenmetriken tragen ausschliesslich die Labels aus 5.3. | Anzahl Zeitreihen mit einem anderen Label; Canary-Suche im Metrik-Endpunkt | statische Prüfung der Registrierung in der CI; T08 | fremde Labels 0 [V]; Canary-Funde 0 [S] (T08) | wie Pilot | §08 Beobachtbarkeit («Labels begrenzen; keine Inhalte oder Namen»); §04 Audit und Fehler |
| NFR-LAT-10 | Kalt- und Warmstart werden getrennt ausgewiesen; ein Kaltstart trifft keine Nutzeranfrage. | (a) Zeit bis Bereitschaft dokumentiert; (b) erste Anfrage nach «bereit» ≤ Zielwert NFR-LAT-01 | M-LAT-3 | (a) Messpflicht, kein Zielwert [V]; (b) 5 von 5 Neustarts [V] | (a) nach T20; (b) wie Pilot [V] | §08 Local AI Deployment; §03 («Kein automatischer Modelldownload … zur Laufzeit») |
| NFR-LAT-11 | Jeder Latenznachweis nennt Referenzhardware und Konfiguration vollständig. | Anteil der Pflichtparameter aus 6.1 Ziffer 4 im Messbericht | Prüfliste im Review | 100 % [V]; Pflicht zur Dokumentation [S] | 100 % [V] | §08 («auf dokumentierter Referenzhardware»); T20 |
| NFR-LAT-12 | Kein Timeout ist abschaltbar. | Anzahl erfolgreicher Starts bei Timeout 0, negativ oder fehlend | Konfigurationstest: jeder konfigurierbare Timeout aus 5.2 und `architekturvalidierung.md` 7.5 (einschliesslich Provider und Gesamt-Deadline) je mit den drei Varianten | 0 Starts [V] | wie Pilot | §08 («Hard limits und Timeouts») |

Begründungen der Vorschläge in Kurzform:

1. NFR-LAT-02 bis -04 übernehmen die Budgets aus Abschnitt 7.1 des Kapazitätsdokuments als Zielwerte. Sie sind Rechenwerte auf Basis eines fremden Messwerts und werden nach dem Benchmark durch gemessene Werte ersetzt.
2. NFR-LAT-01 Ausbau «nicht über 5 s»: Ein Ausbauziel, das schlechter ist als das Startziel der Spezifikation, bräuchte einen Änderungsentscheid des Auftraggebers.
3. NFR-LAT-08 und -12 leiten sich aus «Hard limits und Timeouts» ab; die Zahlenwerte sind Vorschläge.

## 8. Verhältnis zu bestehenden Anforderungen

| Bestehende ID | Verhältnis |
|---|---|
| NFR-002 (p95 ≤ 5 s) | NFR-LAT-01 präzisiert Referenzfall, Messpunkte und Entscheidregel. Kein Widerspruch. |
| NFR-003 (10 parallele Anfragen) | NFR-LAT-06 ergänzt Stichprobe und Startziel. Kein Widerspruch. |
| NFR-004 (SLO erst nach Benchmark) | Bleibt massgebend; alle Ausbauwerte hier stehen unter diesem Vorbehalt. |
| NFR-SCL-01 bis -03 | NFR-LAT-01, -05, -06 übernehmen deren Zielwerte und ergänzen Stufenaufteilung und Messregeln. NFR-SCL-04 bis -06 (8 KiB, Überlast, Fairness) bleiben dort. |
| M-02, M-03 | M-LAT-1 und M-LAT-2 sind deren Ausführungsvorschrift. **Änderungsvorschlag:** M-02 nennt «mindestens 200 Requests (Annahme)» ohne Entscheidregel; die Regel aus 6.4 ergänzen. **Abweichung:** M-02 misst bis zur Rückgabe und schliesst damit die Output-Prüfung ein (entspricht Auslegung B). Unter Auslegung A zieht NFR-LAT-01 die Stufe B11 ab und weist sie getrennt aus (6.1 Ziffer 2). M-02 ist nach dem Entscheid zu OP-1 anzugleichen. |
| Metrikkatalog 11.2 | Änderungsvorschlag in 5.3 Ziffer 2. |

## 9. Auswirkungen auf das Backlog

| Thema | Betroffen | Inhalt |
|---|---|---|
| Stufeninstrumentierung | Ticket OBS (Metriken), PRIV-01 | Messpunkte 5.2, Metriken 5.3, Label-Prüfung in der CI |
| Deadline-Weitergabe | Ticket ARCH (Lifecycle), LAI-04 | Regeln 5.1 Ziffer 2, 4, 5 |
| Mess-Harness | QA-03, SCL-04 | Läufe M-LAT-1 bis -4, Auswertung gemäss 6.4 |
| Bereitschaftsprüfung | Ticket OPS | Aufwärmklassifikation vor «bereit» (6.3 Ziffer 3) |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Schliesst das 5-s-Ziel aus §08 die Output-Prüfung ein? | A: nur Eingabepfad, Output getrennt mit 2.5 s. B: beides zusammen in 5 s. | A; Entscheid des Auftraggebers nötig, weil B die Modellwahl einschränkt (Abschnitt 4) |
| OP-2 | Abweichung in der Nachrechnung zu Auslegung B (2'100 ms hier gegenüber 2.4 s im Kapazitätsdokument 7.1) | Kapazitätsdokument oder dieses Dokument korrigieren | durch Performance/Capacity Engineer klären; ändert Auslegung A nicht |
| OP-3 | Ist der Egress-Recheck (B9) rein deterministisch oder ein zweiter Klassifiziererlauf (GAP-ARCH-03)? | deterministisch; mit Klassifizierer | deterministisch; sonst Neuaufteilung des Budgets |
| OP-4 | Zwei Startwerte für die Frist der Klassifikation: 10 s (`lokale-ki-architektur.md` Abschnitt 9) und 20 s hart für L7 und L8 (`architekturvalidierung.md` 7.5) | 10 s je Klassifikationsaufruf innerhalb von 20 s je Stufe; ein einziger Wert | beide Werte mit klarer Bedeutung in einem ADR zum Lifecycle-Timeout festhalten (Nummer noch nicht vergeben); Wert nach gemessenem p99 |
| OP-5 | Fehlercodes ausserhalb von §06: Für Policy-Laden, Audit-Start, Egress-Gate und Audit-Abschluss nennen `api-vertrag.md` (503 `SERVICE_UNAVAILABLE`, 500 `INTERNAL_ERROR`) und `architekturvalidierung.md` (503 `POLICY_UNAVAILABLE`, `AUDIT_UNAVAILABLE`) unterschiedliche Vorschläge; für den Lese-Timeout am Ingress fehlt ein Code. | Codes des API-Vertrags; Codes der Architekturvalidierung | API-Vertrag als führend erklären; Entscheid im Track api |
| OP-6 | «Geringe Parallelität» ist hier als 1 angenommen; Entitätsbelegung des Referenztexts als 10. | 1 und 10; andere Werte | bestätigen, sonst ist NFR-002 nicht prüfbar |
| OP-7 | Benennung von R-PROD (GAP-SCL-09, ADR-004). Bis dahin sind Nachweise nur auf R-DEV möglich und gelten nicht als Pilotfreigabe. | – | mit ADR-004 festlegen |
| OP-8 | Alle Stufenbudgets und Timeouts sind Rechen- oder Annahmewerte ohne Messung. | – | nach T20 dieses Dokument mit Messwerten überarbeiten |
