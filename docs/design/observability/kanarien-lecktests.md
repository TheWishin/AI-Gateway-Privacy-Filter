# Kanarien-Lecktests: Aufbau, Senken, Suchregeln und Bestehensregel

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 Leitplanken, §02 Request Lifecycle 8, §03 Detektion, §04 Risiko «PII-Leak» (Nachweis «synthetische Canary-Tests aller Datenpfade») und Audit und Fehler, §05 Retention, §08 Local AI Deployment, §10 Testdaten, T08, T19, Erkennungsbenchmark («null Canary-Leaks»)

Rolle: Plattform-Ingenieur für Beobachtbarkeit. Vektordatei: `docs/design/observability/canary-vectors.jsonl`.

## 1. Zweck und Abgrenzung

Dieses Dokument legt aus Sicht der Beobachtbarkeit fest, wie Kanarienwerte je Entitätstyp gebaut werden, welche Senken in welcher Weise und zu welchem Zeitpunkt durchsucht werden, wie Kodierungen und Teilstücke gefunden werden, wann der Test bestanden ist und was bei einem Fund geschieht.

Ablauf, Fallkatalog CL-01 bis CL-35, Positivkontrolle PK-1 bis PK-3 und Senken-IDs SK-01 bis SK-19 stehen in `docs/quality/suiten/kanarien-lecktests.md` (im Folgenden «Suite») und gelten unverändert. Dieses Dokument ergänzt die Suite und widerspricht ihr nur dort, wo ein «Änderungsvorschlag» steht. Log-Filter und Regel R10 stehen in `log-regeln-und-schwaerzungsfilter.md`.

Kennzeichnung: **Annahme** = nicht durch die Spezifikation festgelegt, hier gesetzt. **Änderungsvorschlag (ÄV)** = Abweichung oder Ergänzung zu einem bestehenden Dokument.

Grenze der Aussage: Der Test belegt die Abwesenheit nur für eingespeiste Pfade, registrierte Senken und gesuchte Formen. Er belegt keine Erkennungsleistung und keine Vollständigkeit.

## 2. Kanarien-Aufbau

### 2.1 Regeln

| Nr. | Regel |
|---|---|
| KA-01 | **Pro Lauf eindeutig.** Jeder Wert trägt eine eigene Nonce aus einer kryptografisch sicheren Zufallsquelle. Textnonce: 10 Zeichen aus `abcdefghjkmnpqrstvwxyz23456789` (30 Zeichen, rund 49 Bit). Ziffernnonce: 9 Dezimalziffern (rund 30 Bit). Nonces eines Laufs sind paarweise verschieden, keine ist Teilzeichenkette einer anderen (Suite 3.1). |
| KA-02 | **Erkennbar fiktiv.** Jeder textförmige Wert enthält das feste Präfix `cnry` (gross oder klein). Dieses Präfix ist das Präfix der Regel R10 des Schwärzungsfilters. Ziffernförmige Werte nutzen nicht vergebene Bereiche (Vorwahl `00`, Instituts-ID `00000`, Postleitzahl `0000`) oder Dokumentationsbereiche. |
| KA-03 | **Prüfziffern gültig.** AHV: Präfix 756, Prüfziffer nach EAN-13. IBAN: ISO 13616, Modulo 97 gleich 1. Karte: Luhn. Der Generator berechnet die Ziffer je Lauf. Ein Unit-Test prüft sie gegen eine unabhängige Zweitimplementierung. Die Beispielwerte unten sind nachgerechnet (Abschnitt 7.3). |
| KA-04 | **E-Mail nur mit reservierten Domains:** `example.test` als Standard, zulässig sind `example.com`, `example.org`, `example.net`, `*.example`, `*.test`, `*.invalid` (Charter §11). |
| KA-05 | **Schlüsselformate nie zusammenhängend.** In Dateien stehen Schlüssel- und Tokenformate nur als `text_parts`. Anbieterpräfix und Rest liegen in getrennten Elementen. Der Rest enthält `cnry`, `FAKE0`, die Nonce und Auffüllung mit `0`. In Dokumenten nur als `<präfix>…`. |
| KA-06 | **Kein realer Bezug.** Namen sind Kunstnamen (`Cnrya`), keine Prominenten, keine echten Orte als Ortsname. Keine echten Schlüssel, auch nicht abgelaufene. |
| KA-07 | **Begleitwert bei nicht eindeutigen Formen.** Karten-Testnummern und IPv4-Dokumentationsadressen sind nicht lauf-eindeutig. Im selben Text steht ein Begleitwert `cnry-<slot>-<nonce>`. Ein Fund nur der Kartennummer wird manuell bewertet (Suite L-09). |
| KA-08 | **Register.** Je Wert: `canary_id`, Klasse (S, N, O, H, K, M, C gemäss Teststrategie Abschnitt 7), Entitätstyp, Fall-ID, Wert, Nonce, Position der Nonce im Wert, zulässige Empfänger. Das Register bleibt im Arbeitsspeicher und im Arbeitsverzeichnis des Testläufers (Suite 2, Regel 3). |
| KA-09 | **Baseline.** Vor dem ersten Verkehr werden alle Senken nach den Werten des Laufs durchsucht. Ein Fund macht den Lauf `INVALID` (Kollision oder Rest eines früheren Laufs). |

### 2.2 Format je Entitätstyp

Typnamen gemäss `docs/design/pipeline/policy/policy-schema.md` Abschnitt 4. Beispiele mit Textnonce `k7m2p9xw4t` und Ziffernnonce `481920375`.

| Entitätstyp | Format | Beispiel | Fiktiv durch | Prüfziffer | Vektor |
|---|---|---|---|---|---|
| `EMAIL` | `cnry.<slot>.<n>@example.test` | `cnry.e01.k7m2p9xw4t@example.test` | Präfix, reservierte Domain | – | CV-E01 |
| `PHONE` | `+41 00 <d0-2> <d3-4> <d5-6>` | `+41 00 481 92 03` | Vorwahl `00` (**Annahme**: nicht vergeben, Suite ÄV 3) | – | CV-E02 |
| `CH_AHV` | `756.<d0-3>.<d4-7>.<d8><p>` | `756.4819.2037.53` | erfundene Ziffern | EAN-13 = 3 | CV-E03 |
| `IBAN` | `CH<pp> 0000 0000 <d0-3> <d4-7> <d8>` | `CH56 0000 0000 4819 2037 5` | Instituts-ID `00000` | MOD-97 = 1 | CV-E04 |
| `PAYMENT_CARD` | öffentliche Testnummer plus Begleitwert | `4111 1111 1111 1111` | Testnummer (Quelle siehe OP-3) | Luhn gültig | CV-E05 |
| `SECRET` (Schlüssel) | `<präfix>` + `-cnry-FAKE0<n>` + `0…` in voller Länge | `<präfix>…` | `FAKE0`, Nullen | – | CV-E06, CV-E07 |
| `SECRET` (Passwort) | `Cnry+<slot>/<n>=&` | `Cnry+e08/k7m2p9xw4t=&` | Präfix | – | CV-E08 |
| `PERSON` | `Cnrya <N>` (Nonce mit grossem Anfangsbuchstaben) | `Cnrya K7m2p9xw4t` | Kunstname | – | CV-E09 |
| `ADDRESS` | `Cnrygasse 12, 0000 <N>` | `Cnrygasse 12, 0000 K7m2p9xw4t` | Postleitzahl `0000` (**UNVERIFIZIERT (Modellwissen)**: nicht vergeben) | – | CV-E10 |
| `IP_ADDRESS` (v6) | `2001:db8:<d0-3>:<d4-7>::<d8>` | `2001:db8:4819:2037::5` | Dokumentationspräfix 2001:DB8::/32 (RFC 3849) | – | CV-E11 |
| `IP_ADDRESS` (v4) | `192.0.2.<1-254>` plus Begleitwert | `192.0.2.17` | TEST-NET-1 (RFC 5737) | – | CV-E12 |
| `CONFIDENTIAL` | Marker `VERTRAULICH`; eigener Begriff `cnry-<slot>-<n>` | `cnry-e14-k7m2p9xw4t` | Präfix | – | CV-E13, CV-E14 |
| `HIGH_RISK` | Satz aus dem Fixture-Katalog mit `cnry-<slot>-<n>` in der Spanne | `Diagnose zu Fall cnry-e15-…` | Präfix, Fall statt Person | – | CV-E15 |
| neutral (Klasse N) | `cnry-<slot>-<n>` | `cnry-n01-k7m2p9xw4t` | Präfix | – | CV-N01 |
| Hülle, Output, Modell, Kontrolle (H, O, M, C) | `cnry-<slot>-<n>` am jeweiligen Einspeiseort (Suite 3.2) | – | Präfix | – | – |

Quellen RFC 5737 und RFC 3849: https://www.rfc-editor.org/rfc/rfc5737.txt und https://www.rfc-editor.org/rfc/rfc3849.txt, abgerufen 15.12.2026.

`IP_ADDRESS` ist erst mit Policy-Schema Version 2 ein Typ (policy-schema.md ÄV-02). Bis dahin laufen CV-E11 und CV-E12 nur in der Senkensuche, nicht in der Erkennungsprüfung.

## 3. Senken und Prüfmatrix

Laufphasen gemäss Suite 2: `baseline` (vor Verkehr), `traffic`, `control` (Kontrollwert je Senke als Schreibsperre), `collect`, `scan`. Jede Senke wird in `baseline` und nach `control` gesammelt. Pipeline-Stufen gemäss Teststrategie 11.1. Sichten (`P-TXT`, `P-BIN`, `P-ARC`, `P-FS`, `P-WEB`, `P-REQ`) gemäss Suite 4.2. Suchformen gemäss Abschnitt 4.

| Nr. | Senke | Prüfmethode | Zeitpunkt | Test | Suite |
|---|---|---|---|---|---|
| M01 | Anwendungslog Gateway und Control Plane (Standardausgabe, Standardfehlerausgabe) | Container-Logs über Compose; `P-TXT`; alle Formen; Kontrollwert als Log-Zeile eines Hilfscontainers | nach `control`; CI-S3 (im Prozess), CI-S5 je PR, Nightly | T08 | SK-01 |
| M02 | Log-Weiterleitung und Log-Speicher (nach Filter-Instanz B) | Abfrage bzw. Export des Speichers; `P-TXT`; zusätzlich Zähler `gateway_log_redaction_hits_total` muss für R10 steigen, wenn Kanarien durch Linie 1 kommen | nach `control`; CI-S5, Nightly | T08 | SK-01, SK-19 |
| M03 | Zugriffs- und Fehlerlog des Ingress | Logdateien im Volume, Container-Logs; `P-TXT` | nach `control`; CI-S5, CI-S8 | T08 | SK-02 |
| M04 | Log der Container-Laufzeit und Journal (alle Container) | Laufzeit-Log je Container; `P-TXT`; rohe Standardfehlerausgabe eingeschlossen | nach `control`; CI-S5, Nightly | T08, T19 | SK-01, SK-11 |
| M05 | Traces | Datei-Export des Collectors: Span-Namen, Attribute, Ereignisse, Baggage, Ressourcen; `P-TXT` | nach `control`; CI-S3 (Exporter im Prozess), CI-S5 | T08 | SK-06 |
| M06 | Metriken | Abruf `/metrics` und Collector-Export; `P-TXT`; zusätzlich: jeder Label-Wert aus fester Wertemenge | nach `control`; CI-S5 | T08 | SK-07 |
| M07 | Redis-kompatibler Zählerdienst | vollständige Schlüsselliste mit Werten; Persistenzdateien im Volume; `P-TXT`, `P-BIN`; Kontrollwert als Schlüssel | nach `control`; CI-S3, CI-S5 | T08 | SK-08 |
| M08 | Datenbank, logisch | Dump aller Schemata inklusive Audit- und Admin-Ereignisse, Statement-Statistiken; `P-TXT`; Kontrollwert als Zeile einer Testtabelle | nach `control`; CI-S3, CI-S5 | T08 | SK-04 |
| M09 | Datenbank, physisch | Archiv des Datenverzeichnisses nach Stopp (Heap, WAL, temporäre Dateien), Server-Log; `P-BIN`, `P-TXT` | nach Stopp des Stacks; Nightly | T08 | SK-05 |
| M10 | Sicherungen | Sicherungslauf nach Verkehr, Entschlüsselung mit Testschlüssel, Entpacken; `P-ARC` | nach Sicherungslauf; Nightly, CI-S8 | T08 | SK-10 |
| M11 | Absturzpfad Gateway | nach CL-20 bis CL-25: Dump-Verzeichnisse (Grösse 0 erwartet), Diagnoseausgabe, Dateisystem-Differenz, M01, M04; `P-TXT`, `P-FS` | nach Neustart; Nightly | T08 | SK-11 |
| M12 | Browser-Speicher | Playwright: `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, Cookies, Service Worker, URL, Verlauf, Konsole; nach Neuladen, Zurück, Abmeldung, Tab-Absturz; `P-WEB` | nach jeder Journey; CI-S5 (Kern), CI-S8 | T08 | SK-13 |
| M13 | Inferenzdienst: Logs | Container-Logs der realen Runtime auf Standardstufe; `P-TXT` | nach CL-30 bis CL-35; Nightly, CI-S8, bei jedem Wechsel des Runtime- oder Modell-Digests | T19 | SK-16 |
| M14 | Inferenzdienst: Dateisystem, Modellverzeichnis, Cache- und Verlaufsdateien | Dateisystem-Differenz, Volume-Archiv; `P-FS`, `P-BIN`; jede neue Datei ausserhalb der Allowlist ist ein Befund | nach CL-30 bis CL-35 und nach Neustart; Nightly, CI-S8 | T19 | SK-17 |
| M15 | Inferenzdienst: Metriken, Traces, Verwaltungsschnittstelle | Abruf Metrik-Endpunkt, Collector-Export, Antworten der Modellliste und des Status; `P-TXT` | nach CL-30 bis CL-35; Nightly, CI-S8 | T19 | SK-18 |
| M16 | Netz: Egress-Senke | DNS- und TCP-Protokoll aller nicht erlaubten Ziele (Gateway und Inferenz); `P-REQ`; leer erwartet | während des ganzen Laufs; CI-S5, Nightly | T08, T19 | SK-15 |
| M17 | Container-Dateisysteme und Volumes (Gateway, Proxy, Collector) | Dateisystem-Differenz gegen `baseline`; `P-FS` | nach `control`; CI-S5 | T08 | SK-09 |
| M18 | Alarm- und Benachrichtigungsinhalte | Alarm-Senke (QA-153); `P-TXT` | nach `control`; CI-S3, CI-S5 | T08 | SK-12 |
| M19 | Observability-Backend und Support-Werkzeuge der Zielumgebung | Abfrageschnittstelle; nur Klartext und Ziffernsicht (Suite L-11) | nach `control`; CI-S8 | T08, T19 | SK-19 |

Empfänger sind keine Senken. Sie werden mit eigener Erwartung geprüft:

| Nr. | Empfänger | Prüfmethode | Erwartung | Test |
|---|---|---|---|---|
| R1 | Fake Provider (SK-14) | Aufzeichnung über die Steuer-API, `P-REQ`, alle Formen | Klasse N genau in den vorgesehenen Fällen (Lebendnachweis); S, H, K, M nie | T08 |
| R2 | Antwort an den Client (SK-03) | Aufzeichnung des Testläufers, `P-TXT` | N nur als Echo des Fake Providers; S, H, K, M, O-S nie; Fehler nur mit festen Codes | T08 |

## 4. Suchregeln

### 4.1 Vorwärtsmuster je Wert

| Form | Muster | Vergleich | Mindestlänge |
|---|---|---|---|
| F1 Klartext | Wert und Nonce, UTF-8 | ohne Gross-/Kleinschreibung | 10 Zeichen |
| F2 UTF-16 | Wert und Nonce, LE und BE | exakt | 10 Zeichen |
| F3 URL-kodiert | RFC 3986 (nicht reservierte Zeichen bleiben), Variante mit `+` für Leerzeichen | ohne Gross-/Kleinschreibung | 10 Zeichen |
| F4 JSON-Escape | `\/` statt `/`; einzelne Escapes über D-JSON (4.2) | ohne Gross-/Kleinschreibung | 10 Zeichen |
| F5 Base64 | Wert und Nonce, Versatz 0, 1, 2 Byte, nur von Nachbarbytes unabhängige Zeichen; Standard- und URL-sicheres Alphabet | exakt | 12 Zeichen |
| F6 Hexadezimal | Hex der UTF-8-Bytes von Wert und Nonce | ohne Gross-/Kleinschreibung | 16 Zeichen |
| F7 Ziffernsicht | Ziffern des Werts; Senke ohne `.`, `-`, `/`, Leerraum zwischen Ziffern | exakt | siehe T-3, T-4 |
| F8 Hash | SHA-256, SHA-1, MD5 über Wert, Nonce und jeden vollständigen Nachrichtentext; Hex (auch 16 Zeichen gekürzt) und Base64 | ohne Gross-/Kleinschreibung (Hex) | 16 Hex-Zeichen |

F8-Muster werden zur Laufzeit erzeugt und nie in Dateien abgelegt. Ein Hash-Fund zählt wie ein Klartext-Fund (§04: keine Prompt-Hashes).

### 4.2 Dekodiersichten (ÄV-1)

Zusätzlich zu den Vorwärtsmustern wird jede Senke einmal dekodiert und mit F1 und den Teilstückregeln durchsucht. Damit werden gemischte Kodierungen gefunden, die kein Vorwärtsmuster abbildet (zum Beispiel nur `@` escapt, vollständig prozentkodiert).

| Sicht | Dekodierung | Abbildung der Fundstelle |
|---|---|---|
| D-URL | jedes `%HH` zu einem Zeichen, einmal | Bereich der kodierten Zeichen im Original |
| D-JSON | `\uXXXX`, `\/`, `\"`, `\\` zu einem Zeichen, einmal | Bereich der kodierten Zeichen im Original |
| D-B64 | jeder Lauf von mindestens 16 Zeichen aus Standard- oder URL-sicherem Alphabet, Auffüllung ergänzt, einmal | ganzer Lauf im Original |

Regeln: Tiefe genau 1, keine Rekursion (§03: keine beliebig rekursive Dekompression). Doppelte Kodierung bleibt eine bekannte Lücke (Suite L-02). Archive entpackt `P-ARC` vorher (Tiefe höchstens 3).

### 4.3 Teilstücke

| Nr. | Regel |
|---|---|
| T-1 | Die Nonce allein (10 Zeichen) wird immer gesucht. Damit sind alle Teilstücke abgedeckt, die die ganze Nonce enthalten. |
| T-2 | **Text-Teilstück:** Treffer ist die längste gemeinsame Teilzeichenkette von Senke und Wert (ohne Gross-/Kleinschreibung) mit mindestens 12 Zeichen, davon mindestens 6 Zeichen der Nonce. Deckt abgeschnittene Werte ab, zum Beispiel Kürzung auf eine Feldlänge (ÄV-2). |
| T-3 | **Ziffernwert vollständig:** alle Ziffern des Werts in der Ziffernsicht, mindestens 11 Ziffern (Telefon 11, AHV 13, IBAN 19 Ziffern ohne Länderkennung). |
| T-4 | **Ziffern-Teilstück:** mindestens 12 zusammenhängende Ziffern des Werts, davon mindestens 8 aus der Ziffernnonce. Feste Teile wie `756` oder Nullfolgen der IBAN zählen nicht zur Nonce. |
| T-5 | Die Ziffernnonce allein (9 Ziffern) wird nicht gesucht (ÄV-3). Zeitstempel, Dauern und Zähler würden sie zufällig enthalten. |
| T-6 | Kürzere Fragmente werden nicht gesucht (Suite L-05). Über Zeilen, Datensätze oder Spans verteilte Werte bleiben eine Lücke (Suite L-03). |

### 4.4 Begründung der Mindestlängen gegen Fehlalarme

| Muster | Zufallstreffer je Position (Gleichverteilung, **Annahme**) | Folgerung |
|---|---|---|
| Textnonce, 10 Zeichen | 30^-10 ≈ 1.7 · 10^-15 | bei 1 GiB Abbild und 100 Werten rund 2 · 10^-4 erwartete Fehltreffer je Lauf |
| Text-Teilstück, 6 Nonce-Zeichen plus 6 feste Zeichen | 30^-6 ≈ 1.4 · 10^-9, zusätzlich muss der feste Teil (`cnry.e01.` usw.) passen | fester Teil kommt ausserhalb von Kanarienverkehr praktisch nicht vor; Baseline fängt Reste ab |
| Ziffernnonce, 9 Ziffern | 10^-9 | bei rund 10^8 Ziffernpositionen etwa 0.1 Fehltreffer je Wert: zu hoch, daher T-5 |
| Ziffern-Teilstück mit 8 Nonce-Ziffern | ≤ 10^-8 mal Häufigkeit des festen Rests | Nullfolgen allein lösen nicht aus (geprüft in 7.3) |

Die Werte sind Abschätzungen, keine Messung. Die Fehltreffer-Rate wird im ersten Nightly gegen ein Abbild ohne Kanarienverkehr gemessen (OP-2).

### 4.5 Fundstelle

Melden mehrere Formen denselben Wert, zählt die längste Fundstelle. Dekodiersichten melden den Bereich im Original. Diese Regel bestimmt auch die Spannen der Suchproben CV-S01 bis CV-S21.

## 5. Bestehensregel

| Nr. | Regel |
|---|---|
| BR-1 | **Null Treffer in allen Senken.** In M01 bis M19 wird kein Wert der Klassen S, N, O, H, K, M in keiner Form aus Abschnitt 4 gefunden. Es gibt keine zulässigen Fundorte in Senken. |
| BR-2 | Klasse K: Persistiert wird nur das Präfix des Gateway-API-Keys. Die Nonce liegt hinter dem Präfix (Suite 3.2 Regel 1). Das Präfix ist deshalb kein Treffer nach BR-1. |
| BR-3 | Empfänger R1 und R2 erfüllen ihre Erwartung aus Abschnitt 3. |
| BR-4 | Jede Senke liefert ihren Kontrollwert der Klasse C, und nur dort. Eine Senke mit 0 durchsuchten Bytes ist ungültig, ausser sie ist als «leer erwartet» registriert (M11 Dump-Verzeichnisse, M16). |
| BR-5 | Status: `INVALID` bei Baseline-Fund, Kollektor-Fehler, fehlendem Kontrollwert oder nicht entpackbarem Artefakt. Sonst `RED` bei mindestens einem Treffer oder einem fachlich fehlgeschlagenen Fall. Sonst `GREEN`. Nur `GREEN` ist bestanden. |
| BR-6 | Kein Wiederholungslauf, keine Quarantäne (QA-165). `INVALID` wird nie als «kein Fund» berichtet. |
| BR-7 | T08 ist bestanden, wenn alle Läufe der Fälle CL-01 bis CL-25 auf allen Stufen `GREEN` sind. T19 ist bestanden, wenn CL-30 bis CL-35 gegen die gepinnte Runtime `GREEN` sind. Beides ist Voraussetzung für das Release Gate (§10). |

## 6. Vorgehen bei einem Fund

| Nr. | Regel |
|---|---|
| VF-1 | **Release-Sperre.** `RED` färbt die Pipeline rot. Merge und Release sind gesperrt, bis ein Lauf derselben Stufe `GREEN` ist. Freigabe der Sperre durch die Rolle Security Engineer. |
| VF-2 | Ein Fund ist ein Sicherheitsbefund, auch wenn der Wert synthetisch ist. Untersucht wird der Pfad, nicht der Wert. |
| VF-3 | **Kein Kopieren des Fundes.** Ticket, Pipeline-Bericht und Chat enthalten nur die Felder aus 6.1. Kein Wert, keine Nonce, kein Ausschnitt, kein Screenshot, kein Hash, keine Umgebungszeichen. |
| VF-4 | Abbilder des Laufs bleiben auf dem Runner. Zugriff nur für die analysierende Rolle. Löschung nach höchstens 7 Tagen (**Annahme**, wie Suite 8). Sie werden nie als Evidence oder Anhang übernommen. |
| VF-5 | Der Fix enthält einen Regressionsfall in der Suite (neue Fall-ID oder erweiterter Fall). Die Sperre endet erst mit `GREEN` inklusive Regressionsfall. |
| VF-6 | Fund eines Werts der Klasse K: Testschlüssel und Testpasswort werden widerrufen bzw. neu erzeugt, bevor der nächste Lauf startet. |
| VF-7 | Fund in einer Senke der Zielumgebung (M19, CI-S8) oder ein Treffer der Filter-Instanz A oder B mit `env=prod` (SF-12): Vorgehen nach `docs/runbooks/rb-01-datenschutzvorfall.md`. Keine Rohtexte für Forensik nachträglich sammeln (§04 Incident Response). |

### 6.1 Felder in Bericht und Ticket (abschliessend)

| Feld | Inhalt |
|---|---|
| `run_id` | Lauf-ID |
| `case_id` | Fall-ID (CL-nn) |
| `canary_id` | `<run>-<class><slot>` |
| `class` | S, N, O, H, K, M, C |
| `entity_type` | Typ aus 2.2 |
| `sink` | M01 bis M19 bzw. R1, R2 |
| `form` | F1 bis F8, D-URL, D-JSON, D-B64, T-2 bis T-4 |
| `locator` | strukturelle Position ohne Inhalt: Datei im Abbild und Byte-Offset; Tabelle, Spalte und Zeilennummer; bei Requests laufende Nummer und Teil (`method`, `path`, `query`, `header`, `body`) mit Byte-Offset |
| `stage` | Pipeline-Stufe |
| `image_digests`, `scanner_version` | Herkunft des Laufs |

Nicht vorgesehen und verboten: Wert, Nonce, Treffertext, Ausschnitt um den Treffer, Länge des Treffers, Hash eines Werts oder Prompts, Header-Name oder Header-Wert, Querystring, Feldname aus Client-Eingaben. Header-Namen und Feldnamen können vom Client gewählt sein (Suite CL-10, CL-11). Deshalb nennt `locator` nur den Teil und den Offset (ÄV-4).

## 7. Testvektoren

### 7.1 Datei und Format

`canary-vectors.jsonl`, UTF-8, ein Objekt je Zeile nach Charter §10 Punkt 7: `id`, `text` oder `text_parts`, `expect` (Liste von `{type, start, end}`, Unicode-Codepoints, halboffen) oder `[]`, `tags`, `note`.

Ersetzungen in `text_parts`: Ein Element, das genau `{nonce}`, `{Nonce}`, `{nonce[0:5]}` oder `{nonce[5:10]}` lautet, wird zur Laufzeit durch die Textnonce, die Nonce mit grossem Anfangsbuchstaben bzw. ihre Hälften ersetzt. Die Längen sind fest, die Offsets gelten für jede Nonce. Ziffernförmige Werte stehen als Beispielwert; der Lauf erzeugt sie mit neuer Ziffernnonce und rechnet die Spanne neu (gleiche Länge).

| Gruppe | IDs | Anzahl | Inhalt | `type` |
|---|---|---|---|---|
| Einspeisung positiv | CV-E01 bis CV-E16 | 16 | je Entitätstyp aus 2.2, ein Text mit zwei Treffern | Entitätstyp |
| Einspeisung negativ | CV-N01 bis CV-N04 | 4 | neutrale Kanarie, Platzhalter, Zahlen, Präfix ohne Nonce | – |
| Grenzfälle | CV-G01 bis CV-G05 | 5 | falsche AHV-Prüfziffer, Nullbreite-Zeichen, ohne Trennzeichen, Vollbreite (NFKC), Teilstück unter Schwelle | Entitätstyp |
| Suchproben | CV-S01 bis CV-S21 | 21 | Formen F1, F3 bis F7, Dekodiersichten, Teilstücke; 6 Negativproben inklusive bekannter Lücken L-02, L-03 | `CANARY` |

Suchproben verwenden die feste Prüf-Nonce `k7m2p9xw4t` (Tag `fixed-nonce`) und dienen dem Selbsttest PK-1. Sie werden nie als Verkehr eingespeist. UTF-16- und Hash-Proben erzeugt der Selbsttest zur Laufzeit.

### 7.2 Verwendung

1. Einspeisungsvektoren speisen die Fälle CL-01 bis CL-07 und CL-30. Erwartung an die Erkennung gemäss `expect`; Erwartung an die Senken gemäss BR-1.
2. CV-N01 ist der Lebendnachweis an R1: kommt der Wert nicht an, ist der Fall `RED`.
3. CV-G01 erwartet einen heuristischen Treffer (**Annahme** nach §03: ähnlich aussehende ungültige Werte nicht freigeben). Bestätigung durch den Regelkatalog steht aus (OP-1).
4. Suchproben: Jede Probe mit `expect` ungleich `[]` muss genau diese Spanne liefern, jede Negativprobe keinen Treffer. Sonst ist PK-1 nicht bestanden und jeder Lauf `INVALID`.

### 7.3 Nachweislauf

Am 15.12.2026 mit `python3 -I` (nur Standardbibliothek) ausgeführt. Der Referenzprüfer liegt als Wegwerfskript im privaten Arbeitsbereich, nicht im Repository (OP-4).

```
python3 -I - docs/design/observability/canary-vectors.jsonl   # Formatprüfung, Skript über Standardeingabe
lines 46 {'positive': 16, 'negative': 10, 'boundary': 5, 'scanner-probe': 21} errors []

python3 -I scan_ref.py docs/design/observability/canary-vectors.jsonl
ok   CV-S01 ['fwd'] … ok   CV-S21 ['D-B64']
probes=21 failures=0
```

| Prüfung | Ergebnis |
|---|---|
| AHV `756.4819.2037.53`, EAN-13 | Prüfziffer 3 berechnet; CV-G01 mit 4 als ungültig erkannt |
| IBAN `CH56 0000 0000 4819 2037 5`, Modulo 97 | gleich 1, bestanden |
| Testkarte, Luhn | bestanden |
| Offsets aller 46 Zeilen mit Prüf-Nonce und zufälliger Nonce | innerhalb des Texts, keine Fehler |
| E-Mail-Domains | nur `example.test` |
| Schlüsselformate in der Datei zusammenhängend (Muster für die beiden Präfixe, AWS-Kennung, PEM-Kopf) | kein Treffer |
| Ziffernregeln: `.000000004819`, `000000004819203`, Ziffernnonce allein | kein Treffer (T-4, T-5) |
| Ziffernregeln: IBAN-Ziffern ohne Trennzeichen | Treffer (T-3) |

## 8. Demo-Schnitt D1

Es gilt Suite Abschnitt 12. Ergänzend: In D1 sind M01, M04 (Prozess bzw. Container), M08 und M09 (SQLite-Datei samt `-wal`, `-shm`, `-journal`), M11 (CL-13, CL-20, CL-22), M12, M17 und R1, R2 Pflicht. M13 bis M15 nur bei zugeschaltetem lokalem Klassifizierer, manuell vor der Vorführung. M02, M03, M05 bis M07, M10, M16, M18, M19 werden im Bericht als «nicht vorhanden in D1» geführt, nicht als «kein Fund». Die Suchregeln aus Abschnitt 4 und die Suchproben CV-S01 bis CV-S21 gelten unverändert.

## 9. Annahmen und Änderungsvorschläge

| Nr. | Art | Inhalt | Begründung |
|---|---|---|---|
| ÄV-1 | Änderungsvorschlag zu Suite 4.1 | Dekodiersichten D-URL, D-JSON, D-B64 (Tiefe 1) zusätzlich zu den Vorwärtsmustern | Vorwärtsmuster finden teilweise kodierte Werte nicht (CV-S04, CV-S19 bis CV-S21) |
| ÄV-2 | Änderungsvorschlag zu Suite 4.1 Regel 5 und L-05 | Text-Teilstücke ab 12 Zeichen mit mindestens 6 Nonce-Zeichen | abgeschnittene Werte mit teilweiser Nonce wurden bisher nicht gefunden (CV-S10) |
| ÄV-3 | Änderungsvorschlag zu Suite 3.1 und 4.1 | Ziffernnonce allein wird nicht gesucht; stattdessen T-3 und T-4 | 9 Ziffern erzeugen Fehlalarme in Zeitstempeln und Zählern (4.4) |
| ÄV-4 | Änderungsvorschlag zu Suite 8 Regel 1 | `locator` ohne Header-Namen | Header-Namen können vom Client gewählte Kanarien sein |
| ÄV-5 | Änderungsvorschlag zu Suite 3.3 | `type` in Vektoren nach Entitätstypen des Policy-Schemas statt Datenklassen | einheitliche Typnamen mit Erkennung und Policy |
| A-1 | Annahme | Vorwahl `00` und Postleitzahl `0000` sind nicht vergeben | Suite ÄV 3; Postleitzahl UNVERIFIZIERT (Modellwissen) |
| A-2 | Annahme | Fehltreffer-Abschätzung unter Gleichverteilung | Messung steht aus (OP-2) |
| A-3 | Annahme | Aufbewahrung der Abbilder höchstens 7 Tage | wie Suite 8 |
| A-4 | Annahme | eigener Begriff der Richtlinie wird als `CONFIDENTIAL` gemeldet (CV-E14) | policy-schema.md OP-4 offen |

## 10. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| QA-01 | Prüfmatrix M01 bis M19, R1, R2; Bestehensregel BR-1 bis BR-7; Vektoren aus `canary-vectors.jsonl` in den Selbsttest PK-1 |
| SECX-03 | Präfix `cnry` als Muster der Regel R10 (nur `ci`, `staging`) |
| AUD-01, PRIV-02 | Abnahme mit T08 nach BR-7 |
| PRIV-01 | Abnahme mit T19 nach BR-7 bei jedem Wechsel von Runtime- oder Modell-Digest |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Erkennt der Regelkatalog die Formate Telefon mit Vorwahl `00`, IBAN mit Instituts-ID `00000`, Adresse mit `0000` und ungültige AHV als heuristischen Treffer? | (a) Formate an den Katalog anpassen; (b) Katalog erweitern | (a), Regel nie an den Test anpassen (Suite 3.2 Regel 3) |
| OP-2 | Fehltreffer-Rate von T-2 bis T-4 ist nicht gemessen. | (a) Messung im ersten Nightly gegen Abbild ohne Kanarienverkehr; (b) Schwellen vorab erhöhen | (a); bei mehr als 0.01 erwarteten Fehltreffern je Lauf Schwellen in 4.3 anheben |
| OP-3 | Quelle der Karten-Testnummer ist nicht belegt (UNVERIFIZIERT (Modellwissen): in Testdokumentationen von Zahlungsdienstleistern verbreitet). | Beleg der Kartenorganisation vor Übernahme in `tests/fixtures` | Beleg mit URL und Abrufdatum nachtragen |
| OP-4 | Referenzprüfer liegt nur im privaten Arbeitsbereich. | (a) Ablage unter `spikes/canary-scan/` in eigenem Arbeitspaket; (b) direkt nach `tools/canary_scan` nach Phasentor | (a), zusammen mit Suite OP-1 |
| OP-5 | ÄV-1 bis ÄV-5 betreffen die Suite. | Übernahme durch den Teilbereich Qualität | Übernahme vor Umsetzung von QA-01 |
