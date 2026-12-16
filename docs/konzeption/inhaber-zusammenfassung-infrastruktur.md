# Infrastruktur, Skalierbarkeit und Betriebskosten: Zusammenfassung für den Inhaber

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P05/P09, §02 Architekturentscheidung und Stack-Vorschlag, §05 Retention, §08 Varianten, Environments, Local AI Deployment, Initiale technische Ziele; Team Charter §13 · Rolle: Qualitäts- und Freigabeverantwortlicher, Team Gateway AI

Diese Zusammenfassung erklärt, wie Gateway AI betrieben werden soll, wie es mit mehr Nutzung wächst und was die laufenden Kosten treibt. Sie nennt keine Preise und keine Margen. Diese stehen in einem internen Dokument, nicht im Repository. Die Kürzel in Klammern zeigen, wo eine Aussage belegt ist:

| Kürzel | Dokument |
|---|---|
| IP | `docs/infrastructure/infrastrukturplanung.md` |
| SK | `docs/architecture/skalierbarkeit-und-kapazitaet.md` |
| LK | `docs/architecture/lokale-ki-architektur.md` |
| BV | `docs/design/platform/ops/bereitstellungsvarianten.md` |
| RP | `docs/backlog/release-plan.md` |
| PT | `docs/konzeption/phasentor-1-kriterien.md` |

| Begriff | Bedeutung in diesem Dokument |
|---|---|
| Klassifizierer | Kleines lokales KI-Modell, das im Text nach Namen und Vertraulichem sucht. Es läuft ohne Internetzugang und entscheidet nichts |
| GPU | Grafikprozessor. Rechnet KI-Modelle um ein Vielfaches schneller als ein normaler Prozessor (CPU) |
| Anbieter | Firma, die das grosse KI-Modell betreibt, z. B. Anthropic (Claude), OpenAI (ChatGPT-Modelle), Google (Gemini) |
| Egress | Ausgehender Netzwerkverkehr, z. B. vom Gateway zum Anbieter |
| p95 | Wert, den 95 von 100 Anfragen einhalten |
| fix / nutzungsabhängig | fix: fällt an, auch wenn niemand das Gateway nutzt. nutzungsabhängig: wächst mit der Zahl und Grösse der Anfragen |

## 1. Was gemessen ist und was nicht

1. Es gibt keine Messung der Latenz, des Durchsatzes oder der Verfügbarkeit auf Referenzhardware. Der Local-AI-Spike lief nur auf einem CPU-Container; das Modell wurde nur in Rauchtests geprüft (PT 2, GP-05, GP-07).
2. Eigene Messungen gibt es nur für die Tokenzahl je Textmenge und für die Rechenzeit von Textvorverarbeitung und festen Regeln auf einer virtuellen CPU: rund 0.5 ms bei 2 KiB Text, keine Referenzhardware (SK 4.1, Quelle S14).
3. Alle übrigen Zahlen unten sind Rechnungen aus einem öffentlichen Fremdmesswert für ein Modell auf einer einzigen Grafikkarte (SK 1, Quelle S1) oder Annahmen. Sie sind als «Rechnung» oder «Annahme» gekennzeichnet und werden im Spike nachgemessen (SK 10).

## 2. Drei Ausbaustufen: Demo D1, MVP, Pilot

Annahme: «MVP» bezeichnet hier den Stand nach Release R2. Der Release-Plan verwendet den Begriff MVP nicht als eigenes Release (RP 2, 5.4).

| Merkmal | Demo D1 (15.12.2026) | MVP (Stand nach Release R2, Annahme) | Pilot (Release PILOT) |
|---|---|---|---|
| Zweck | Funktionsweise zeigen, nur erfundene Daten | Text-API und sicherer Webchat für mehrere Mandanten; Abnahmetests von R1 und R2 bestanden, noch ohne Pentest und Staging | begrenzter Betrieb mit freigegebenen Anwendungsfällen geringen Risikos |
| Laufzeit | ein Prozess: Gateway liefert API und Weboberfläche aus; Start mit einem Befehl (Charter §13) | modularer Monolith (Master §02); Provider-Router als eigener Prozess vorgeschlagen (IP 3.1, E-03) | wie MVP; Empfehlung: verteilt auf getrennte Server für Anwendung, GPU, Datenbank, Verwaltung (IP 6.3 Topologie T-2) |
| Speicher | SQLite, nur Metadaten; keine Sicherung (Charter §13; RP 6) | PostgreSQL mit Mandantentrennung auf Zeilenebene (RLS) (Master §05; RP 5.4) | PostgreSQL in der Schweiz, verschlüsselte Sicherung, Wiederherstellung geübt (IP 10; RP 5.5) |
| Zähler für Limits | Annahme: kein eigener Dienst (Charter §13 nennt keinen) | PostgreSQL zuerst oder Valkey; Entscheid offen (SK 4.4; IP 3.1) | wie MVP |
| Lokale KI | optional über Ollama; ohne Modell eine einfache, sichtbar gekennzeichnete Namensregel; Anfragen werden nacheinander bearbeitet (Charter §13; SK Geltungsbereich) | Zielruntime `llama-server` mit parallelen Plätzen; Ollama nur für Entwicklung; Modell nach Benchmark (LK 1 Nr. 6; SK ST-1) | eine GPU ohne Verfügbarkeitszusage, dokumentierter Ersatzserver (SK E4; IP E-11) |
| Hosting | lokal auf einem Rechner, kein produktives Deployment (RP 6) | lokal mit Docker Compose und in der CI; noch kein Staging (Master §08 Environments; IP 4; RP 5.4) | Schweizer Rechenzentrum als Ziel (Variante A); Anbieter nicht gewählt (Master §08 Varianten; IP E-01) |
| Anmeldung | lokaler Demo-Administrator mit Passwort (Charter §13) | Login über Identitätsanbieter (OIDC), MFA für Admins (RP 5.4) | wie MVP |
| Anbieter | simulierter Anbieter ohne Netzwerk; echte Anbieter nur mit Schlüssel des Kunden (Charter §13) | Adapter für mehrere Anbieter; jede Route bis zur Prüfung abgeschaltet (RP 5.4) | nur geprüfte und freigegebene Routen (RP 6) |
| Aussagekraft für Leistung | keine; Messungen im Demo sind kein Kapazitätsnachweis (SK Geltungsbereich) | Messung im Spike und Lasttest vorgesehen (SK 10) | Kapazitätsmetriken ab Tag 1, Nachrechnung nach acht Wochen (SK 13 Empfehlung 8) |

## 3. Bereitstellungsvarianten

| Variante | Wer betreibt | Wo liegen Daten und Klassifizierer | Stand |
|---|---|---|---|
| Gemeinsamer Dienst (`shared`, Master §08 Variante A) | LeLu KLG | Region Schweiz; ein GPU-Server für alle Mandanten | Zielbild für den Pilot (BV 2) |
| Dedizierte Instanz (`dedicated`) | LeLu KLG | eigener vollständiger Stack je Kunde beim selben Hoster | nicht MVP (BV 2, X-05) |
| Beim Kunden (`onprem`, Master §08 Variante B) | Kunde; LeLu liefert ein signiertes Paket | Hardware des Kunden, ohne Internetverbindung möglich | Zielbild; Betriebsmodell offen (BV 2, OP-03) |

Regeln, die für alle Varianten gelten:

1. Ein Gateway in der Schweiz heisst nicht, dass das KI-Modell in der Schweiz rechnet. Das hängt allein von der gewählten Anbieter-Route ab (Master §08 Varianten; BV R-02).
2. Fällt der Klassifizierer, die Datenbank oder ein anderes Glied der Kette aus, geht nichts an den Anbieter. Es gibt keine Ausweichroute (BV R-01).
3. Der Klassifizierer läuft nie in einer fremden Cloud, sondern beim selben Betreiber wie das Gateway (BV R-04).
4. Alle Varianten verwenden dieselben Software-Pakete. Sie unterscheiden sich nur in Konfiguration, Serveraufteilung und Betreiber (BV R-05).

## 4. Skalierbarkeit: was bei mehr Nutzung zuerst knapp wird

1. **Der lokale Klassifizierer ist der Engpass.** Gateway-Rechenleistung, Datenbank und Zähler liegen laut Rechnung um Grössenordnungen unter ihrer Grenze (SK 1 Nr. 1, Tabelle 4).
2. **Die Zahl der Funde bestimmt die Rechenzeit.** Das Modell liest schnell und schreibt langsam. Jeder gemeldete Fund kostet Schreibzeit. Rechnung für 2 KiB Text mit 10 Funden: rund 2.1 GPU-Sekunden (SK 1 Nr. 1; LK 10).
3. **Ohne parallele Bearbeitung verfehlt schon der Pilot das Latenzziel.** Mit den Grundeinstellungen von Ollama arbeitet die GPU eine Anfrage nach der anderen ab. Laut Rechnung warten dann in der Spitzenstunde rund 13 % der Prüfungen länger als 3 s (SK 1 Nr. 3). Rechnung für 10 gleichzeitige Anfragen: die letzte ist nach 20.7 s fertig, mit 10 parallelen Plätzen nach 2.6 bis 4.9 s (SK 7.2).
4. **Grosse Texte und lange Chats kosten überproportional.** Laut Rechnung verursachen 7 % der Anfragen (über 16 KiB) 47 % der GPU-Arbeit. Ein Chat sendet den ganzen Verlauf jedes Mal neu; nach 10 Runden wird rund das 4.8-Fache des neuen Textes geprüft. Grund ist das Verbot, Inhalte zwischenzuspeichern (SK 1 Nr. 5 und 6; SK 3.3).
5. **Die Unsicherheit ist gross.** Je nach Annahme braucht es für 100 Mandanten zwischen 1 und 47 GPUs der Referenzklasse. Erst die Messung von Parallelität, Fundhäufigkeit und Geschwindigkeit der Ziel-GPU engt das ein (SK 1 Nr. 2; SK 10.5).
6. **Ein einzelner Kunde ist eine Frage der Antwortzeit, nicht der Menge.** Auch 250 Mitarbeitende erzeugen laut Annahme nur rund 234 Anfragen in der Spitzenstunde (SK 1 Nr. 9; SK 9).
7. **Mehr Gateway-Server erhöhen die Ausfallsicherheit, nicht den Durchsatz.** Mehr Durchsatz kommt von mehr GPU-Plätzen, einer Kaskade mit kürzerer Modellausgabe, einem kleineren Modell oder einem Grössenlimit (SK 1 Nr. 7; SK 8).

Hebel in der Reihenfolge ihrer Wirkung (Rechnung, SK 8):

| Hebel | Wirkung laut Rechnung | Voraussetzung |
|---|---|---|
| Parallele Plätze je GPU | Faktor 3.9 bis 11 | Zielruntime statt Ollama-Grundeinstellung |
| Kaskade: Regeln, spezialisiertes Erkennungsmodell, kurze KI-Ausgabe | Faktor 3.3 | Erkennungsqualität im Benchmark erreicht (LK 11) |
| Prüflimit 8 KiB im Pilot | minus 40 % Arbeit | nur zusammen mit gekürztem Chat-Verlauf (SK E3, E7) |
| Kleineres Modell (4B) | Faktor 1.5, Annahme | Erkennungsqualität ausreichend |

## 5. Latenz- und Verfügbarkeitsziele aus Master §08

| Ziel laut Master §08 | Status | Bemerkung |
|---|---|---|
| p95 der zusätzlichen Gateway-Zeit ≤ 5 s für 2 KiB Text, geringe Parallelität, ohne Anbieterzeit | zu messen | Rechnung: haltbar bis rund 15 bis 19 Funde je 2 KiB; Fundhäufigkeit des Testtexts nicht festgelegt (SK 7.1; GAP-SCL-02) |
| Durchsatz und p95 bei 10 parallelen Anfragen auf dokumentierter Referenzhardware | zu messen | kein Zielwert in der Spezifikation; Vorschlag p95 ≤ 8 s (SK NFR-SCL-03) |
| 99.5 % Verfügbarkeit monatlich, Anbieter separat | zu messen | entspricht rund 3.6 h Ausfall je 30 Tage; mit einer einzigen GPU nicht zusagbar (IP 16; SK 1 Nr. 10) |
| Wiederherstellung: Datenverlust höchstens 24 h (RPO), Wiederanlauf höchstens 4 h (RTO) | zu messen | 4 h Wiederanlauf übersteigen das monatliche Ausfallbudget (IP 10; GAP-INF-06) |
| Produktions-Zusage (SLO) | erst nach Modellbenchmark | ausdrücklich so in Master §08 |

Für Nutzende zählt die Gesamtwartezeit. Ohne Streaming wartet der Webchat auf Prüfung, vollständige Antwort des Anbieters und Antwortprüfung. Rechnung mit einer nicht geprüften Annahme zur Anbietergeschwindigkeit: rund 14 s für 2 KiB Frage und eine Antwort von 500 Tokens (SK 4.5; RISK-SCL-10).

## 6. Treiber der Betriebskosten

Master §08 verlangt, die Kosten im Pilot anhand von Arbeitsspeicher für die Erkennung, Datenbank, Sicherung und Egress zu messen, ohne festes Infrastrukturversprechen. Beträge stehen im internen Dokument (nicht im Repository).

| Nr. | Kostentreiber | Richtung | Wovon er abhängt | Beleg |
|---|---|---|---|---|
| 1 | GPU-Server für den Klassifizierer | fix je Server; Anzahl wächst mit der Nutzung in Stufen | Spitzenlast, Fundhäufigkeit, Parallelität, Modellgrösse. Laut Rechnung ist eine auf die Spitzenstunde ausgelegte GPU über die Woche nur zu rund 12 % ausgelastet | SK 3.2, 5, 9; IP 7 |
| 2 | Redundanz der Inferenz (zweiter GPU-Server) | fix | Verfügbarkeitszusage; verdoppelt den GPU-Bedarf im Pilot | SK 1 Nr. 10; SK E4; IP E-11 |
| 3 | Betrieb ohne GPU (nur Regeln und spezialisiertes Erkennungsmodell auf CPU) | senkt Fixkosten | nur mit eingeschränkter externer Route; Qualität nicht gemessen | LK 11; SK 9 Klasse S |
| 4 | Anwendungsserver (Gateway, Router, Zähler, Egress-Proxy) | fix | Rechenbedarf laut Rechnung gering; Anzahl folgt der Ausfallsicherheit | SK 4.1; IP 6.3 |
| 5 | Datenbank | fix | verwalteter Dienst oder Selbstbetrieb (offen); Datenmenge laut Rechnung klein, rund 4 bis 5 GiB nach 90 Tagen bei 100 Mandanten | SK 4.3; IP E-04 |
| 6 | Sicherung | überwiegend fix, Speicher wächst leicht mit der Nutzung | zweiter Schweizer Standort, 30 Tage Aufbewahrung; Dump alle 12 h und monatlicher Wiederherstellungstest sind Annahmen | Master §05 Retention; IP 10 |
| 7 | Egress zum Anbieter | nutzungsabhängig | Textmenge je Anfrage und Antwort; ob der Hoster ausgehenden Verkehr verrechnet, ist nicht geprüft | Master §08 Ziele; IP 3.5 |
| 8 | Anbieterkosten (Tokens) beim Kunden | nutzungsabhängig | gewähltes Modell, Antwortlänge, Chat-Verlauf; separat oder mit eigenem Schlüssel des Kunden. Wird eine Antwort nach der Prüfung gesperrt, sind die Anbieterkosten trotzdem angefallen | Master §01 Kommerzielle Hypothese, §05 `usage_daily`; SK 4.6 |
| 9 | Dedizierte Instanz je Kunde | fix je Kunde | eigener vollständiger Stack inklusive GPU je Kunde | BV 3, AV-OPS-01 |
| 10 | Beim Kunden betrieben | Hardware und Betrieb trägt der Kunde | GPU-Klasse nach Grösse S/M/L; LeLu liefert Paket, Prüfnachweise und Anleitungen | BV 3; SK 9 |
| 11 | Betriebsaufwand des Teams | fix | Bereitschaft (Bürozeiten oder rund um die Uhr), GPU-Treiber, Patches, Nachweise, Wiederherstellungsübungen | IP 16; IP E-06 |
| 12 | Überwachung und Alarmzustellung | fix | selbst betrieben oder externer Dienst nur mit Metadaten | IP E-08 |
| 13 | Unabhängige Prüfungen vor dem Pilot | einmalig je Release | Pentest, rechtliche Prüfung; nicht durch das Team ersetzbar | RP 5.5, 6 |

Was die Kosten je Anfrage senkt, ohne Schutz aufzugeben (SK 8): parallele GPU-Plätze, Kaskade, Prüflimit, gekürzter Chat-Verlauf, frühe Sperre bei klarem Regeltreffer.

## 7. Einordnung

1. Das Demo D1 sagt nichts über Leistung oder Kosten im Betrieb aus. Es läuft auf einem Rechner mit SQLite und ohne Sicherung (Abschnitt 2).
2. Der grösste Fixkostenblock und die grösste Unsicherheit liegen beim GPU-Server für den Klassifizierer (Abschnitte 4 und 6).
3. Vor einer Hardwarebestellung oder einer Verfügbarkeitszusage braucht es die Messungen aus dem Spike: Parallelität, Fundhäufigkeit, Geschwindigkeit der Ziel-GPU (SK 13 Empfehlungen 1 und 7; RISK-SCL-01).

## Offene Punkte

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Hosting-Anbieter für den Pilot (ADR-004) | (a) Schweizer Cloud mit GPU; (b) gemietete GPU-Server; (c) eigene Hardware im Rechenzentrum; (d) Grossanbieter mit Region Zürich | (a), Kurzliste aus zwei Anbietern mit technischem Nachweis (IP E-01) |
| 2 | Redundanz der Inferenz im Pilot | (a) eine GPU ohne Zusage, Ersatzserver dokumentiert; (b) zwei GPUs ab Start | (a); zweite GPU vor der ersten Verfügbarkeitszusage (SK E4; IP E-11) |
| 3 | Supportzeiten und Verfügbarkeitsmessung | (a) Bürozeiten; (b) rund um die Uhr | (a) für den Pilot; 99.5 % als Messgrösse, nicht als Zusage (IP E-06) |
| 4 | Prüflimit und Chat-Verlauf beim Pilotstart | (a) 64 KiB wie heute; (b) 8 KiB mit gekürztem Verlauf | (b); Erhöhung nach bestandenem Lasttest (SK E3, E7) |
| 5 | Messungen vor Hardwareentscheid | Spike um Last- und Parallelitätsmessung auf Referenz- und Ziel-GPU erweitern | ja, vor jeder Bestellung (SK 13 Empfehlung 1; PT GP-07) |

Änderungsvorschläge zur Spezifikation: keine. Die Lücken zu Latenzziel, Verfügbarkeit und Mengengerüst sind in SK 12 und IP 17.2 erfasst.
