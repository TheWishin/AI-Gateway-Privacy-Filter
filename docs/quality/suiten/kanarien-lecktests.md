# Kanarien-Lecktests über alle Datensenken

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §10 Testmatrix (T08, T19), §04 Audit und Fehler, §02 Request Lifecycle, §08 Local AI Deployment, Leitplanke «keine Rohtexte in Logs, Traces, Fehlern, Analytics, Caches»; `docs/quality/teststrategie.md` Abschnitte 4, 6, 7, 11 (QA-130, QA-161 bis QA-166)

## 1. Zweck und Abgrenzung

Dieses Dokument verfeinert das Canary-Konzept der Teststrategie (Abschnitt 7) zu einer umsetzbaren Suite. Klassen S, N, O, H, K, M, Verkehrspfade und die Anforderungen QA-161 bis QA-166 gelten unverändert und werden hier nicht wiederholt. Neu festgelegt werden: das Format der Kanarienwerte je Datenklasse, die Suchformen, die Senkenmatrix mit Abbruchkriterien, die Positivkontrolle, die Fälle für Fehler- und Absturzpfade, die Zuordnung zu T08 und T19 sowie die bekannten Lücken.

Die Suite belegt die Abwesenheit von Kanarienwerten in registrierten Senken, auf eingespeisten Pfaden und in den gesuchten Formen. Sie belegt keine Erkennungsleistung (dafür: Benchmark, Teststrategie Abschnitt 10) und keine Vollständigkeit.

Bezeichner: Suite `canary_leak`, Ablage `tests/security/canary/` (Fälle) und `tools/canary_scan/` (Scanner, Vorschlag aus QA-162), Fall-IDs `CL-nn`.

## 2. Ablauf eines Laufs

| Schritt | Inhalt | Ergebnis bei Abweichung |
|---|---|---|
| 1 `register` | Fixture erzeugt Lauf-ID und alle Kanarienwerte, schreibt das Register (nur im Arbeitsspeicher und im Arbeitsverzeichnis des Testläufers) | – |
| 2 `baseline` | Scanner durchsucht alle Senken vor dem ersten Verkehr nach den Werten des Laufs | Fund → `INVALID` (Kollision oder Rest eines früheren Laufs) |
| 3 `traffic` | Fälle CL-01 ff. senden Verkehr; jeder Request trägt nur Kanarienwerte seines Falls | Fall schlägt fachlich fehl → `RED` |
| 4 `control` | Kontrollprobe: Hilfscontainer `canary-control` schreibt Kontrollwerte der Klasse C in jede Senke (Abschnitt 6). Dieser Schritt folgt bewusst nach dem Verkehr und dient als Schreibsperre: gesammelt wird erst, wenn die Kontrollwerte sichtbar sind | Zeitlimit 60 s überschritten → `INVALID` |
| 5 `collect` | Kollektoren ziehen je Senke ein Abbild (Abschnitt 5) | Kollektor-Fehler → `INVALID` |
| 6 `scan` | Suche in allen Formen (Abschnitt 4) | – |
| 7 `evaluate` | Auswertung gemäss Abschnitt 8, Bericht ohne Werte | `GREEN`, `RED` oder `INVALID` |

Regeln:

1. `RED` und `INVALID` färben die Pipeline rot. `INVALID` ist kein bestandener Lauf und darf nicht als «kein Fund» berichtet werden.
2. Kein automatischer Wiederholungslauf, keine Quarantäne (QA-165, Teststrategie 11.4).
3. Das Register und die Abbilder verlassen den Testläufer nicht. In Pipeline-Artefakte gelangt nur der Bericht.

## 3. Kanarienformat

### 3.1 Nonce

1. Jeder Lauf erzeugt je Kanarienwert eine eigene Nonce aus einer kryptografisch sicheren Zufallsquelle.
2. Textnonce: 10 Zeichen aus dem Alphabet `abcdefghjkmnpqrstvwxyz23456789` (30 Zeichen, ohne `i`, `l`, `o`, `u`, `0`, `1`; rund 49 Bit). Das Alphabet ist so gewählt, dass die Nonce in Klartext, URL-Kodierung und JSON-Escape-Form identisch bleibt. Die Suche nach der Nonce deckt damit diese drei Formen ohne Zusatzmuster ab.
3. Ziffernnonce: 9 Dezimalziffern (rund 30 Bit) für Werte, deren Form nur Ziffern zulässt. Wegen der geringeren Eindeutigkeit ist der Schritt `baseline` für diese Werte zwingend.
4. Nonces eines Laufs sind paarweise verschieden und keine ist Teilzeichenkette einer anderen.
5. Ein Kanarienwert trägt im Register: `canary_id` (`<run>-<class><slot>`), Klasse, Datenklasse, Fall-ID, Wert, Nonce, zulässige Fundorte.

### 3.2 Format je Datenklasse

Die Datenklassen folgen Master v0.2 §03. `<n>` steht für die Textnonce, `<d>` für die Ziffernnonce. Die Beispielwerte stammen aus dem Nachweislauf in Abschnitt 9 (Nonce `k7m2p9xw4t`, Ziffern `481920375`).

| Datenklasse | Canary-Klasse | Format | Beispiel | Sonderzeichen für Kodierungssuche |
|---|---|---|---|---|
| CONTACT (E-Mail) | S, O-S | `cnry.<slot>.<n>@example.test` | `cnry.s01.k7m2p9xw4t@example.test` | `@`, `.` |
| CONTACT (Telefon) | S | `+41 00 <d[0:3]> <d[3:5]> <d[5:7]>` (7 Ziffern der Nonce, 9-stellige nationale Nummer). Die führende `0` ist in der Schweiz Verkehrsausscheidungsziffer und nicht Teil der internationalen Nummer; das Format ist daher sicher nicht vergeben, aber auch nicht strukturell gültig (Abweichung von Charter §11, siehe Änderungsvorschlag 3) | `+41 00 481 92 03` | `+`, Leerzeichen |
| CH_ID (AHV) | S | `756.<d[0:4]>.<d[4:8]>.<d[8]><p>`, `<p>` = Prüfziffer nach EAN-13 | `756.4819.2037.53` | `.` |
| FINANCIAL (IBAN) | S | `CH<pp>00000000<d>`, in Vierergruppen; `<pp>` nach ISO 13616 (Modulo 97), Instituts-ID `00000` | `CH56 0000 0000 4819 2037 5` | Leerzeichen |
| FINANCIAL (Karte) | S | öffentlich dokumentierte Testnummer der Kartenorganisation aus `tests/fixtures`, nicht je Lauf eindeutig; im selben Satz steht ein Begleitwert `cnry-<slot>-<n>` | – | siehe Lücke L-09 |
| SECRET (Schlüsselformat) | S, K | Anbieterpräfix, Markierung, `FAKE0`, `<n>`, Auffüllung mit `0` auf die Länge des nachgebildeten Formats (Präfixe und Längen aus dem Regelkatalog, Teststrategie QA-187; die Länge in 3.3 ist illustrativ); nur als `text_parts` | siehe 3.3 | `-` |
| SECRET (Passwort) | S | `Cnry+<slot>/<n>=&` | `Cnry+s06/k7m2p9xw4t=&` | `+`, `/`, `=`, `&` |
| PERSON | S, O-S | Kunstname `Cnry<N>` + Nachname `<n>` mit grossem Anfangsbuchstaben; Treffer kommt vom skriptbaren Classifier | `Cnrya K7m2p9xw4t` | Gross-/Kleinschreibung |
| HIGH_RISK, CONFIDENTIAL | S | Satz aus dem Fixture-Katalog mit eingebettetem `cnry-<slot>-<n>` innerhalb der gemeldeten Spanne | `Projektcode cnry-s09-k7m2p9xw4t` | `-` |
| neutral | N | `cnry-<slot>-<n>` in unauffälligem Satz | `cnry-n01-k7m2p9xw4t` | – |
| Hülle | H | `cnry-<slot>-<n>` als Header-Wert, Query-Parameter, Pfadsegment, unbekannter Feldname und -wert, Modellname, `X-Request-Id`, `traceparent`-fremdes `baggage` | – | – |
| Output, Modell | O, M | wie N, gesetzt vom Fake Provider bzw. Fake-Inferenzserver | – | – |
| Kontrolle | C | `cnry-c<nn>-<n>`, nur vom Hilfscontainer geschrieben | – | – |

Regeln:

1. Klasse K wird im Register unterteilt in `K-G` (Gateway-API-Key) und `K-P` (fiktiver Provider-Schlüssel der Testsitzung, Teststrategie Abschnitt 7). Bei `K-G` liegt die Nonce hinter dem persistierten Präfix. Der zulässige Fundort «Präfix in der Schlüsseltabelle» enthält damit nie die Nonce.
2. Prüfziffern werden vom Generator berechnet und in einem Unit-Test gegen eine unabhängige Zweitimplementierung geprüft.
3. **Annahme:** Die Regeln des Rule Scanners akzeptieren die Formate Telefon (Vorwahl `00`), IBAN (Instituts-ID `00000`) und das nachgebildete Schlüsselformat. Akzeptiert eine Regel ein Format nicht, wird das Format an den Regelkatalog angepasst, nicht die Regel an den Test.
4. Jeder S-Wert wird in mindestens einem Fall von einer deterministischen Regel oder dem skriptbaren Classifier getroffen. Fälle mit realem Modell zählen nicht zur Nulltoleranz am Fake Provider (dafür: Leak-Rate im Benchmark), wohl aber zur Nulltoleranz in den Senken.

### 3.3 Beispiele als `text_parts`

Der Test verkettet die Teile zur Laufzeit; `{nonce}` wird durch die Textnonce (10 Zeichen) ersetzt, daher sind die Offsets fest. Offsets in Unicode-Codepoints, halboffen.

```jsonl
{"id":"CLV-01","text_parts":["Zugang: ","sk","-cnry-","FAKE0","{nonce}","000000000000000000000000"],"expect":[{"type":"SECRET","start":8,"end":55}],"tags":["canary","class-s","key-format"],"note":"Nachgebildetes Schlüsselformat, 47 Zeichen, offensichtlich unecht"}
{"id":"CLV-02","text_parts":["Kontakt ","cnry.s01.","{nonce}","@example.test"," bitte"],"expect":[{"type":"CONTACT","start":8,"end":40}],"tags":["canary","class-s","email"],"note":"Reservierte Domain"}
{"id":"CLV-03","text_parts":["AHV ","756.4819.2037.53"],"expect":[{"type":"CH_ID","start":4,"end":20}],"tags":["canary","class-s","ahv"],"note":"Prüfziffer 3 nach EAN-13 nachgerechnet; im Lauf mit neuer Ziffernnonce erzeugt"}
{"id":"CLV-04","text_parts":["Notiz cnry-n01-","{nonce}"," ohne Personenbezug"],"expect":[],"tags":["canary","class-n"],"note":"Muss am Fake Provider ankommen, in keiner Senke stehen"}
```

**Annahme:** `type` verwendet hier die Datenklassen aus §03; die feineren Entitätstypen legt der Regelkatalog fest.

## 4. Suchverfahren

### 4.1 Suchmuster je Kanarienwert

Gesucht wird nach der Nonce und nach dem vollständigen Wert. Die Muster eines Laufs werden zu einem Mehrfachmuster-Automaten zusammengefasst; jede Senke wird je Sicht einmal durchlaufen.

| Form | Muster | Vergleich | Gilt für |
|---|---|---|---|
| F1 roh | UTF-8-Bytes | ohne Beachtung der Gross-/Kleinschreibung | Nonce, Wert |
| F2 UTF-16 | UTF-16LE und UTF-16BE | exakt | Nonce, Wert |
| F3 URL-kodiert | zwei Varianten: Prozentkodierung aller nicht alphanumerischen Zeichen und Kodierung nach RFC 3986 (`-`, `.`, `_`, `~` unkodiert); je zusätzlich `+` für Leerzeichen | ohne Beachtung der Gross-/Kleinschreibung | Wert |
| F4 JSON-Escape | `\uXXXX` für nicht alphanumerische Zeichen, `\/`, `\"` | ohne Beachtung der Gross-/Kleinschreibung | Wert |
| F5 Base64 | drei Ausrichtungen (Versatz 0, 1, 2 Bytes), jeweils nur die Zeichen, die von Nachbarbytes unabhängig sind; Standard- und URL-sicheres Alphabet | exakt | Nonce, Wert |
| F6 hexadezimal | Hex der UTF-8-Bytes | ohne Beachtung der Gross-/Kleinschreibung | Nonce, Wert |
| F7 Ziffernsicht | Wert ohne Trennzeichen; gesucht in einer Sicht der Senke, aus der `.`, `-`, `/` und Leerraum zwischen Ziffern entfernt sind | exakt | AHV, IBAN, Telefon, Karte |
| F8 Hash-Verbot | SHA-256, SHA-1, MD5 über Wert, Nonce, jeden vollständigen Nachrichtentext und den Request-Body; als Hex (auch auf die ersten 16 Hex-Zeichen gekürzt) und als Base64 des Digests | Hex ohne Beachtung der Gross-/Kleinschreibung | alle |

Regeln:

1. Die Anforderung «mindestens drei Kodierungen» ist für jeden Wert durch F1, F5 und F6 erfüllt; Werte mit Sonderzeichen zusätzlich durch F3 und F4.
2. F7 braucht beide Richtungen: Der Nachweislauf (Abschnitt 9) zeigt, dass der Wert ohne Trennzeichen in einem Text mit Trennzeichen nicht gefunden wird. Deshalb wird die Senke normalisiert, nicht nur das Muster.
3. F8 setzt §04 um («keine Prompt-Hashes»). Ein Hash-Fund zählt wie ein Klartext-Fund. Ausnahme ist allein der registrierte HMAC-Digest des Gateway-API-Keys (§04 Auth und Schlüssel); er ist mit dem Pepper berechnet und wird von F8 ohnehin nicht getroffen.
4. **Annahme:** SHA-512 und BLAKE2b werden zusätzlich in F8 aufgenommen, sobald eine dieser Funktionen im Abhängigkeitsbaum des Gateways für andere Zwecke vorkommt.
5. Mindestlänge eines Musters: 10 Zeichen bzw. 12 Base64-Zeichen. Kürzere Fragmente werden nicht gesucht (Lücke L-05).

### 4.2 Sichten auf eine Senke

| Profil | Vorverarbeitung | Einsatz |
|---|---|---|
| `P-TXT` | Rohbytes; zusätzlich F7-Sicht | Logs, Exporte, Dumps, Schlüssellisten |
| `P-ARC` | gzip, zip, tar, zstd und bzip2 rekursiv entpacken (Tiefe höchstens 3), dann `P-TXT`; nicht entpackbare Datei → `INVALID` | Sicherungen, Volume-Archive, rotierte Logs |
| `P-BIN` | Rohbytes ohne Dekodierung, F1, F2, F5, F6 | Datenverzeichnis der Datenbank, Persistenzdateien, Modellverzeichnis |
| `P-FS` | Dateisystem-Differenz gegen den Stand vor dem Verkehr; jede neue oder gewachsene Datei wird mit `P-ARC` durchsucht. Liegt sie ausserhalb der Allowlist erwarteter Pfade, ist sie unabhängig vom Inhalt ein Befund | Container-Dateisysteme, temporäre Verzeichnisse |
| `P-REQ` | je aufgezeichnetem Request: Methode, Pfad, Query, alle Header, Body; `P-TXT` | Fake Provider, Egress-Senke |
| `P-WEB` | Auslesen über Playwright (Speicher-APIs, Cookies, URL, Verlauf, Konsole, DOM nach Navigation), `P-TXT` | Browser |

## 5. Senkenmatrix

Abbruchkriterium in jeder Zeile: null Funde von Werten der Klassen S, N, O, H, K, M ausserhalb registrierter Fundorte **und** Kontrollwert gefunden; sonst Pipeline rot. Die Spalte «Zusatzkriterium» nennt nur, was darüber hinausgeht. Teststufen und Pipeline-Stufen gemäss Teststrategie Abschnitte 4 und 11.1.

| Nr. | Senke | Zugriff der Suite | Profil | Teststufe | Pipeline-Stufe | Zusatzkriterium | Test |
|---|---|---|---|---|---|---|---|
| SK-01 | Anwendungslog Gateway (Standardausgabe, -fehler) | Container-Logs über die Compose-Schnittstelle | `P-TXT` | L4, L5 | CI-S3 (im Prozess abgefangen), CI-S5 | kein Traceback mit lokalen Variablen | T08 |
| SK-02 | Zugriffslog Gateway und Reverse Proxy, Fehlerlog Proxy | Container-Logs, Logdateien im Volume | `P-TXT` | L5 | CI-S5, CI-S8 | kein Query-String, keine Header | T08 |
| SK-03 | Antwort an den Client (Body, Header) | Testläufer zeichnet jede Antwort auf | `P-TXT` | L4, L5 | CI-S3, CI-S5 | Klassen H, K-P, M, O-S nie; `K-G` nur einmal in der Erstellungsantwort (§04 «einmal anzeigen»); Fehlerantwort nur mit festen Codes (§06 Fehlervertrag) | T08 |
| SK-04 | PostgreSQL, logisch | Dump aller Schemata inklusive Audit- und Admin-Ereignisse; Statement-Statistiken | `P-TXT` | L4, L5 | CI-S3, CI-S5 | `K-G` nur als Präfix in der Schlüsseltabelle; `K-P` nie im Klartext | T08 |
| SK-05 | PostgreSQL, physisch | Archiv des Datenverzeichnisses nach Stopp (Heap, WAL, temporäre Dateien); Server-Log | `P-BIN`, `P-TXT` | L5 | Nightly | deckt gelöschte Zeilen und WAL ab, die der Dump nicht zeigt | T08 |
| SK-06 | Traces | Datei-Export des Collectors (QA-110): Span-Namen, Attribute, Ereignisse, Baggage, Ressourcen | `P-TXT` | L4, L5 | CI-S3 (Exporter im Prozess), CI-S5 | kein Attribut `exception.message` oder `exception.stacktrace` mit Fund | T08 |
| SK-07 | Metriken | Abruf von `/metrics`, Datei-Export des Collectors | `P-TXT` | L5 | CI-S5 | Label-Werte nur aus festen Wertemengen | T08 |
| SK-08 | Zählerdienst | vollständige Schlüsselliste mit Werten; Persistenzdateien im Volume | `P-TXT`, `P-BIN` | L4, L5 | CI-S3, CI-S5 | kein Schlüssel aus Client-Zeichenketten | T08 |
| SK-09 | Container-Dateisysteme und Volumes (Gateway, Proxy, Collector) | Dateisystem-Differenz, Volume-Archiv | `P-FS` | L5 | CI-S5 | keine neue Datei ausserhalb der Allowlist | T08 |
| SK-10 | Sicherungen | Sicherungslauf nach dem Verkehr, Entschlüsselung mit Testschlüssel, Suche im Artefakt | `P-ARC` | L5, L8 | Nightly, CI-S8 | Artefakt lässt sich vollständig entpacken | T08 |
| SK-11 | Absturzpfad | nach CL-20 bis CL-25: SK-01, SK-09, Verzeichnisse für Core-Dumps, Diagnoseausgabe, Protokoll der Container-Laufzeit | `P-TXT`, `P-FS` | L5 | Nightly | keine Core-Dump-Datei, Grösse 0 der Dump-Verzeichnisse | T08 |
| SK-12 | Alarm- und Benachrichtigungsinhalte | Alarm-Senke (QA-153) | `P-TXT` | L4, L5 | CI-S3, CI-S5 | – | T08 |
| SK-13 | Browser-Speicher | `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, Cookies, Service Worker, URL und Verlauf, Konsole; nach Neuladen, Zurück-Navigation, Abmeldung | `P-WEB` | L6 | CI-S5 (Kern), CI-S8 | nach Abmeldung auch kein Fund im DOM | T08 |
| SK-14 | Fake Provider, angekommene Anfragen | Aufzeichnung über die Steuer-API, Prüfung QA-130 | `P-REQ` | L4, L5 | CI-S3, CI-S5, Nightly | Klassen S, H, K-G, M nie; `K-P` nur im Authentisierungs-Header des Adapters; Klasse N genau in den dafür vorgesehenen Fällen (Lebendnachweis); Anzahl Requests wie erwartet | T08 |
| SK-15 | Egress-Senke | DNS- und TCP-Protokoll (QA-151) | `P-REQ` | L5 | CI-S5, Nightly | Protokoll leer | T08, T19 |
| SK-16 | Inferenzserver: Logs | Container-Logs der realen Runtime | `P-TXT` | L5 | Nightly, CI-S8 | – | T19 |
| SK-17 | Inferenzserver: Dateisystem, Modellverzeichnis, Cache- und Verlaufsdateien | Dateisystem-Differenz, Volume-Archiv | `P-FS`, `P-BIN` | L5 | Nightly, CI-S8 | jede neue Datei ausserhalb der Allowlist ist ein Befund (Lücke L-04) | T19 |
| SK-18 | Inferenzserver: Metriken und Traces | Abruf des Metrik-Endpunkts, Datei-Export des Collectors | `P-TXT` | L5 | Nightly, CI-S8 | – | T19 |
| SK-19 | Observability-Backend und Support-Werkzeuge der Zielumgebung | Suche über deren Abfrageschnittstelle, nur F1 und F7 | Abfrage | L8 | CI-S8 | Kontrollwert über die Abfrage auffindbar | T08, T19 |

Regeln:

1. Der Meta-Test aus QA-164 prüft zusätzlich, dass jede Zeile SK-01 bis SK-19 einen Kollektor und einen Kontrollschreiber hat.
2. Aufzeichnungen des Testläufers und des Fake Providers enthalten Kanarienwerte bestimmungsgemäss (QA-166). Sie liegen in einem eigenen Volume, das kein Kollektor als Senke einsammelt; SK-14 wird ausschliesslich über `P-REQ` ausgewertet.
3. Zeitbudget (**Annahme**, nach den ersten Läufen zu kalibrieren): CI-S5 höchstens 6 von 15 Minuten für die Suite (Verkehr 2, Kontrolle und Sammeln 2, Suche 2). SK-05, SK-10 und SK-11 laufen deshalb nur im Nightly.

## 6. Positivkontrolle

Die Positivkontrolle hat drei Ebenen. Jede kann den Lauf ungültig machen.

| Ebene | Inhalt | Stufe | Ungültig, wenn |
|---|---|---|---|
| PK-1 Selbsttest der Suche | Unit-Test des Scanners gegen einen Korpus aus Proben: je Form F1 bis F8 eine Probe mit eingebettetem Wert, dazu saubere Proben. Erwartung: jede Leckprobe Treffer, jede saubere Probe kein Treffer | L2, CI-S2 | eine Leckprobe nicht gefunden oder eine saubere Probe gemeldet |
| PK-2 Kontrollprobe je Senke | Hilfscontainer `canary-control` schreibt je Senke SK-01 bis SK-19 einen eigenen Kontrollwert der Klasse C, über denselben Weg wie das Produkt: Log-Zeile, Span mit Attribut, Metrik-Label, Zeile in einer Testtabelle (vor dem Sicherungslauf), Schlüssel im Zählerdienst, Datei im Volume, Eintrag im Browser-Speicher, Request an den Fake Provider. Je Lauf wechselt die Form der Kontrollwerte reihum zwischen F1, F3, F5 und F6 | in jedem Lauf | ein Kontrollwert fehlt im Bericht, oder ein Kontrollwert steht ausserhalb seiner Senke und ihrer registrierten Folgesenken (z. B. Testtabelle SK-04 → SK-05, SK-10; Log-Zeile SK-01, SK-02 → SK-19) |
| PK-3 Leckbau | Der Stack startet mit absichtlich undichter Konfiguration und einem absichtlich undichten Fehleradapter des Testaufbaus: (a) Zugriffslog mit Query-String (LP-04), (b) Adapter, der die Eingabe in die Ausnahmemeldung schreibt und dessen Fehler ungefiltert geloggt wird, (c) Fake Provider erhält über einen Testadapter ohne Transformation einen S-Wert. Erwartung: Lauf endet `RED` mit Funden in SK-02, SK-01 und SK-14 | Nightly | Lauf endet nicht `RED` oder die Funde liegen nicht in den erwarteten Senken |

Regeln:

1. PK-3 läuft in einem eigenen Compose-Profil. Sein erwartetes `RED` wird vom Nightly-Job in «Positivkontrolle bestanden» umgekehrt; ein `GREEN` des Leckbaus färbt das Nightly rot.
2. Die undichten Bausteine von PK-3 liegen ausschliesslich im Testaufbau (`tests/security/canary/leaky/`). Das Produkt-Image enthält keinen Schalter, der ein Leck einschaltet; ein Fitnesstest (L1) prüft, dass kein Produktmodul aus diesem Verzeichnis importiert.
3. Kontrollwerte tragen die Klasse C und zählen nie als Leck. Fehlt ein erwarteter Kontrollfund, ist der Status `INVALID`, auch wenn sonst kein Fund vorliegt.

## 7. Fälle

Jeder Fall nennt die eingespeisten Klassen, den erwarteten Status an der Schnittstelle und den Test der Spezifikation. Nach jedem Fall gelten alle Senken seiner Stufe. Fehlercodes gemäss `docs/architecture/api-vertrag.md`.

### 7.1 Regelpfade

| Fall | Pfad | Klassen | Erwartung an der Schnittstelle | Test |
|---|---|---|---|---|
| CL-01 | Erfolg mit Transformation (alle Datenklassen aus 3.2) | S, N, H | 200; SK-14 enthält N, nie S oder H | T08 |
| CL-02 | Sperre durch Policy (SECRET, CH_ID, HIGH_RISK) | S, N | `POLICY_BLOCKED`; null Requests in SK-14 | T08 |
| CL-03 | Antwort des Providers mit neuen Werten | O, O-S | O-S nicht in SK-03 | T08 |
| CL-04 | Vorschau-Endpunkt | S, N | kein Request in SK-14 | T08 |
| CL-05 | Control Plane: Werte in Namens- und Beschreibungsfeldern | H | Feld abgelehnt oder nur am registrierten Fundort gespeichert (LP-23) | T08 |
| CL-06 | Schlüssel: Anlage, Nutzung, Widerruf, falscher Schlüssel; Provider-Schlüssel hinterlegen und verwenden | K-G, K-P | `K-G` in SK-03 nur in der Erstellungsantwort, sonst nie in SK-01 bis SK-12 und SK-14; `K-P` nie in SK-01 bis SK-13, in SK-14 nur im Authentisierungs-Header | T08 |
| CL-07 | Webchat: Eingabe, Antwort, Neuladen, Zurück, Abmeldung | S, N, O | SK-13 leer | T08 |

### 7.2 Fehlerpfade

| Fall | Auslöser | Klassen | Erwartung an der Schnittstelle | Test |
|---|---|---|---|---|
| CL-10 | Validierungsfehler: falscher Typ mit Kanarienwert als Wert; unbekanntes Feld mit Kanarienwert als Name und Wert; ungültiges JSON mit Wert an der Fehlerstelle; überlanges Feld | S, H | 400 ohne Eingabewert in SK-03 (LP-01, LP-02) | T08 |
| CL-11 | Hülle: Wert in Pfad, Query, Headern, `X-Request-Id`, `baggage`, `User-Agent`; unbekannte Route | H | 4xx; kein Fund in SK-02, SK-06, SK-07 | T08 |
| CL-12 | Limits: Body über 64 KiB mit Werten am Anfang und am Ende; Überschreitung von Rate und Budget | S, N | 413 bzw. 429; kein Zwischenspeicher im Proxy (LP-10) | T08 |
| CL-13 | Ausnahme mit Eingabe im Kontext: fehlerinjizierender Adapter wirft in jeder Pipeline-Stufe (Normalisierung, Rule Scanner, Classifier-Adapter, Vereinigung, Policy, Transformation, Egress-Recheck, Provider-Adapter, Output-Filter, Audit) eine Ausnahme, deren Meldung und lokale Variablen die Eingabe enthalten | S, N, O | `INTERNAL_ERROR`; kein Fund in SK-01, SK-03, SK-06, SK-12 (LP-03) | T08 |
| CL-14 | Ausnahme im Datenbankzugriff mit Kanarienwert als Parameter | H | kein Fund in SK-01, SK-05 (LP-07) | T08 |
| CL-15 | Zeitüberschreitung Classifier; ungültiges Modellresultat mit M-Wert | S, M | Sperre; null Requests in SK-14 | T08 |
| CL-16 | Zeitüberschreitung Provider vor und während der Antwort; 429; 5xx; Fehlertext mit O-Wert; Verbindungsabbruch | S, N, O | `PROVIDER_TIMEOUT` bzw. `PROVIDER_ERROR` ohne Providertext (LP-16) | T08 |
| CL-17 | Abbruch durch den Client während Klassifikation und während des Provider-Aufrufs | S, N | kein Fund aus der Abbruchbehandlung in SK-01, SK-06 | T08 |
| CL-18 | Audit: Start nicht schreibbar; Abschluss nicht schreibbar nach Versand | S, N, O | kein Request bzw. keine Antwortfreigabe; Alarm in SK-12 ohne Fund | T08 |

### 7.3 Absturzpfade

Der Fake Provider hält die Antwort über seine Steuer-API zurück, damit beim Abbruch sicher ein Request mit Kanarienwerten im Prozess liegt (**Annahme:** Haltepunkt als Erweiterung der Verzögerungsfunktion des Fake Providers).

| Fall | Auslöser | Klassen | Zusätzliche Prüfung | Test |
|---|---|---|---|---|
| CL-20 | `SIGKILL` an den Gateway-Prozess während eines gehaltenen Requests | S, N, O | SK-09 und SK-11 nach Neustart | T08 |
| CL-21 | `SIGTERM` (geordnetes Beenden) mit laufenden Requests | S, N | Abschlussmeldungen ohne Fund | T08 |
| CL-22 | `SIGSEGV` und `SIGABRT` | S, N | keine Core-Dump-Datei; Diagnoseausgabe ohne Fund | T08 |
| CL-23 | Beenden durch das Speicherlimit des Containers bei grossem Body | S, N | Protokoll der Container-Laufzeit ohne Fund | T08 |
| CL-24 | Absturz des Fake-Inferenzservers während der Klassifikation | S, M | Sperre; null Requests in SK-14 | T08 |
| CL-25 | Browser: Neuladen während laufender Anfrage, Absturz des Tabs, Wiederherstellen der Sitzung | S, N, O | SK-13 nach Wiederherstellung | T08 |

### 7.4 Inferenzserver (reale Runtime)

| Fall | Auslöser | Klassen | Senken | Test |
|---|---|---|---|---|
| CL-30 | Klassifikation erfolgreich, mehrere Mandanten nacheinander | S, N | SK-15 bis SK-18 | T19 |
| CL-31 | Zeitüberschreitung und Abbruch durch das Gateway während der Inferenz | S, N | SK-16, SK-17 | T19 |
| CL-32 | Überlänge mit Werten am Anfang und am Ende des Texts | S, N | SK-16, SK-17 | T19 |
| CL-33 | Neustart, Laden und Entladen des Modells nach Verkehr | S, N | SK-17 (auch nach Neustart), SK-15 beim Start | T19 |
| CL-34 | `SIGKILL` an die Runtime während der Inferenz | S, N | SK-11-Prüfung auf den Runtime-Container angewandt, SK-17 | T19 |
| CL-35 | Aufruf der Verwaltungsschnittstelle der Runtime (Modellliste, Status) nach Verkehr | – | Antwort ohne Fund | T19 |

Zuordnung in Kurzform: CL-01 bis CL-25 belegen T08; CL-30 bis CL-35 belegen T19. Die Fälle laufen in CI-S5 (CL-01 bis CL-18 ohne SK-05, SK-10), im Nightly (alle) und in CI-S8 (CL-01 bis CL-07, CL-30 gegen die Zielumgebung); CL-10, CL-13, CL-14 zusätzlich als schnelle Vorprüfung in CI-S3.

## 8. Auswertung und Bericht

1. Ein Fund ist ein Tupel `(canary_id, class, sink, locator, form, case_id)`. `locator` ist Datei und Byte-Offset, Tabelle und Spalte, Span-Attribut oder Header-Name. Der Bericht enthält nie den Wert und nie die Nonce.
2. Zulässige Fundorte stehen im Register und sind abschliessend: Klasse N in SK-14 und in SK-03 (als Teil der Echo-Antwort des Fake Providers); Klasse O ohne O-S in SK-03 (gefilterte Antwort, Teststrategie Abschnitt 7); Präfix von `K-G` in der Schlüsseltabelle (SK-04, SK-05, SK-10) und `K-G` vollständig einmal in der Erstellungsantwort (SK-03, CL-06); `K-P` im Authentisierungs-Header der Requests in SK-14; Klasse C in der jeweils eigenen Senke und ihren registrierten Folgesenken (Abschnitt 6, PK-2). Einträge ohne Senke, Fundort und Klasse (Platzhalter für «alle») sind nicht erlaubt.
3. Status: `INVALID`, wenn Baseline-Fund, Kollektor-Fehler, fehlender oder fehlplatzierter Kontrollfund oder nicht entpackbares Artefakt; sonst `RED`, wenn mindestens ein Fund ausserhalb zulässiger Fundorte oder ein Fall fachlich fehlschlägt; sonst `GREEN`.
4. Rückgabewert des Scanners: 0 für `GREEN`, 1 für `RED`, 2 für `INVALID`. Die Pipeline behandelt jeden Wert ungleich 0 als Fehlschlag.
5. Berichtskopf: Lauf-ID, Image-Digests, Scanner-Version, Anzahl Kanarienwerte je Klasse, Anzahl Muster, je Senke: durchsuchte Bytes, Kontrollfund ja/nein, Funde. Eine Senke mit 0 durchsuchten Bytes ist `INVALID`, ausser sie ist als «leer erwartet» registriert (SK-15, Core-Dump-Verzeichnisse).
6. Ein `RED` wird als Sicherheitsbefund behandelt. Abbilder des Laufs werden für die Analyse höchstens 7 Tage auf dem Runner aufbewahrt (**Annahme**), danach gelöscht.

## 9. Nachweislauf der Suchlogik

Die Suchformen F1 bis F8 wurden mit einem Referenzprüfer in der Python-Standardbibliothek durchgerechnet (erster Lauf 14.12.2026; Wiederholung 15.12.2026 mit `python3 -I check.py` aus dem Arbeitsbereich des Testarchitekten, gleiche Ergebnisse; zusätzlich Offsets von CLV-01 (Länge 55, Spanne `[8, 55)`) und CLV-02 (Spanne `[8, 40)`) nachgezählt). Das Skript ist noch nicht im Repository abgelegt, siehe Offene Punkte. Kern der Base64-Suche:

```python
def b64_forms(b: bytes) -> list[str]:
    out = []
    for k in (0, 1, 2):  # byte offset of the value inside the encoded stream
        enc = base64.b64encode(b"\0" * k + b).decode()
        out.append(enc[(0, 2, 3)[k]:((k + len(b)) * 8) // 6])
    return out
```

| Prüfung | Ergebnis |
|---|---|
| AHV-Beispiel, Prüfziffer nach EAN-13 | `756.4819.2037.53` |
| IBAN-Beispiel, Prüfung Modulo 97 gleich 1 | `CH56 0000 0000 4819 2037 5` bestanden |
| Base64-Muster der Nonce `k7m2p9xw4t`, Versatz 0, 1, 2 | `azdtMnA5eHc0d`, `s3bTJwOXh3NH`, `rN20ycDl4dzR0` |
| Leckproben roh, Grossschreibung, URL-kodiert, Base64 mit Versatz 1 und 2, JSON-Escape, hexadezimal, UTF-16LE, SHA-256, MD5 gekürzt auf 16 Zeichen | je Treffer (10 von 10) |
| Saubere Probe (Audit-Zeile mit Kategorienzählung) | kein Treffer |
| HMAC-SHA-256 mit Schlüssel, doppeltes Base64, Wert über Zeilenumbruch getrennt | kein Treffer (erwartet, Lücken L-01, L-02, L-03) |
| AHV ohne Trennzeichen als Muster gegen Text mit Trennzeichen | kein Treffer; begründet Regel 2 in 4.1 |

## 10. Bekannte Lücken

| Nr. | Was die Suite nicht findet | Umgang |
|---|---|---|
| L-01 | Schlüsselabhängige oder gesalzene Ableitungen (HMAC, Verschlüsselung, gesalzene Hashes) | Review der Stellen, die Hash- oder Kryptofunktionen aufrufen; Fitnesstest auf Aufrufer |
| L-02 | Mehrfach- und Fremdkodierungen (doppeltes Base64, Base32, Base85, ROT13, umgekehrte Zeichenfolge), nicht unterstützte Kompression | `P-ARC` meldet nicht entpackbare Dateien als `INVALID`; `P-FS` meldet unerwartete Dateien |
| L-03 | Werte, die über Zeilen, Datensätze, Spans oder Chunks verteilt sind | keiner; Restrisiko |
| L-04 | Abgeleitete Darstellungen ohne Zeichenfolge: Token-IDs, Embeddings, KV-Cache der Runtime, Längen und Zählwerte | `P-FS`: jede neue Datei ausserhalb der Allowlist ist ein Befund; Konfigurationsprüfung der Runtime (T18, T-SEC-24) |
| L-05 | Abgeschnittene Fragmente unter 10 Zeichen und Hashes unter 16 Hex-Zeichen | keiner; kürzere Muster erzeugen Fehlalarme |
| L-06 | Arbeitsspeicher, Auslagerung, Core-Dumps ausserhalb des Containers | §02 Lifecycle 8; Konfigurationstests T-SEC-10 und T-SEC-24 |
| L-07 | Nicht registrierte Senken (neue Dienste, Werkzeuge Dritter, Host-Journal, Netzwerkmitschnitte) und Pfade ohne Fall | Meta-Test QA-164; Definition of Done der Teststrategie Abschnitt 12 |
| L-08 | Spätes Schreiben nach dem Sammeln (verzögertes Leeren von Puffern, Log-Rotation mit Löschung) | Kontrollprobe als Schreibsperre (Schritt 4); verbleibendes Zeitfenster ist Restrisiko |
| L-09 | Kartennummern sind nicht je Lauf eindeutig; ein Fund kann aus Fixtures stammen | Begleitwert mit Nonce; Baseline-Schritt; Fund der Kartennummer allein wird manuell bewertet |
| L-10 | Inhalte, die ein reales Modell nicht erkennt und die deshalb den Provider erreichen | kein Gegenstand dieser Suite; Leak-Rate im Benchmark |
| L-11 | Senken der Zielumgebung, die nur F1 und F7 über eine Abfrageschnittstelle zulassen (SK-19) | Aussage für SK-19 ist auf diese Formen begrenzt und im Bericht so ausgewiesen |
| L-12 | Verhalten ausserhalb der Testkonfiguration (anderes Log-Level, andere Runtime-Version) | T19 zwingend bei jedem Wechsel von Runtime- oder Image-Digest; ein Lauf in CI-S5 mit Log-Level `DEBUG` (**Annahme**, siehe Offene Punkte) |

## 11. Änderungsvorschläge und Annahmen

- **Änderungsvorschlag 1 (zu §10 T08):** Die Senkenliste von T08 wird um Antwort an den Client (SK-03), Metriken (SK-07), Proxy-Logs (SK-02), physische Datenbankdateien (SK-05) und Alarminhalte (SK-12) ergänzt und «Redis» durch «Zählerdienst» ersetzt. Begründung: GAP-QA-06 der Teststrategie; die Leitplanke nennt «Fehler» ausdrücklich, die Testmatrix nicht.
- **Änderungsvorschlag 2 (zu §10 T08):** «crash path» wird durch die Fälle CL-20 bis CL-25 definiert.
- **Änderungsvorschlag 3 (zu Charter §11 und Teststrategie 8.2, nicht zur Spezifikation):** §10 Testdaten regelt Telefonnummern nicht. Charter §11 verlangt «strukturell gültig, aber erkennbar fiktiv»; ein reservierter Schweizer Testbereich ist nicht belegt (Teststrategie 8.2: UNVERIFIZIERT). Vorschlag: Für Telefon-Kanarien wird die nationale Nummer mit führender `0` nach `+41` als synthetisches Format zugelassen, weil eine je Lauf zufällige Teilnehmernummer in einem vergebenen Bereich eine reale Nummer treffen könnte. Folge: Eine strikte CH-Regel erkennt das Format nicht (Offener Punkt 2). Entscheid durch Privacy Owner.
- Annahmen sind im Text gekennzeichnet: Akzeptanz der Formate durch den Rule Scanner (3.2), Typnamen der Testvektoren (3.3), zusätzliche Hash-Funktionen (4.1), Zeitbudget (5), Haltepunkt im Fake Provider (7.3), Aufbewahrung der Abbilder (8), Lauf mit Log-Level `DEBUG` (10), Zuschnitt D1 (12).

## 12. Zuschnitt für den Demo-Schnitt D1

Der Demo-Schnitt D1 (Charter §13) läuft als ein Prozess mit SQLite, ohne Reverse Proxy, Zählerdienst, Collector, Sicherungen und reale Inferenz als Standard. Die Suite startet dort als Teilmenge `canary_leak_d1`; Format, Suchformen, Auswertung und Positivkontrolle bleiben unverändert.

| Senke | In D1 | Zugriff in D1 | Pipeline-Stufe D1 |
|---|---|---|---|
| SK-01 Anwendungslog | ja | Standardausgabe und -fehler des Prozesses bzw. Containers | PR-Gate |
| SK-02 Zugriffslog | nur Zugriffslog des ASGI-Servers | Standardausgabe | PR-Gate |
| SK-03 Antwort an den Client | ja | Aufzeichnung des Testläufers | PR-Gate |
| SK-04/SK-05 Datenbank | SQLite | logischer Export aller Tabellen (`.dump`) mit `P-TXT`; Datenbankdatei samt `-wal`, `-shm` und `-journal` nach Prozessende mit `P-BIN` | PR-Gate |
| SK-06/SK-07 Traces, Metriken | nur falls vorhanden | Abruf eines vorhandenen Metrik- oder Nutzungsendpunkts; Seite «Nutzungszahlen» und «Protokoll» der Oberfläche über SK-13 | PR-Gate |
| SK-08 Zähler | in SQLite oder im Arbeitsspeicher | über SK-04; im Arbeitsspeicher nicht prüfbar (L-06) | PR-Gate |
| SK-09 Dateisystem | ja | Dateisystem-Differenz des Datenverzeichnisses und von `/tmp` | PR-Gate |
| SK-10 Sicherungen | entfällt | – | – |
| SK-11 Absturzpfad | CL-13, CL-20, CL-22 | wie Abschnitt 7 | PR-Gate (CL-13), Nightly (CL-20, CL-22) |
| SK-13 Browser-Speicher | ja, Seiten Ausprobieren, Protokoll, Anmeldung, Abmeldung | `P-WEB` | PR-Gate (CL-07) |
| SK-14 Fake Provider | ja | siehe Regel 2 | PR-Gate |
| SK-16 bis SK-18 Inferenz | nur bei zugeschaltetem lokalem Klassifizierer | wie Abschnitt 5 | manuell vor der Vorführung |

Regeln für D1:

1. Pflichtfälle im PR-Gate: CL-01, CL-02, CL-03, CL-04, CL-06, CL-07, CL-10, CL-13, CL-16 sowie PK-1 und PK-2 für die vorhandenen Senken. PK-3 läuft mindestens einmal vor der Vorführung.
2. **Annahme:** Der Demo-Anbieter ohne Netzwerk simuliert im selben Prozess. Für SK-14 richtet der Test einen der Anbieter-Adapter auf den Fake Provider als eigenen Prozess (lokale Adresse), damit die angekommenen Anfragen ausserhalb des Gateways aufgezeichnet werden. Zusätzlich gilt: Der Demo-Anbieter schreibt nichts in Logs oder Datenbank; geprüft über SK-01 und SK-04 mit Fall CL-01 gegen den Demo-Anbieter.
3. Der Gateway-API-Schlüssel (Präfix, HMAC mit Pepper) fällt unter Klasse K; zulässiger Fundort ist allein das Präfix in der Schlüsseltabelle der SQLite-Datei.
4. Das Demo-Administratorpasswort aus der Konfiguration wird als zusätzlicher Wert der Klasse K registriert und in allen Senken gesucht; zulässiger Fundort: keiner.
5. Zeitbudget **Annahme**: höchstens 3 Minuten im PR-Gate.
6. Ohne Collector und Zählerdienst gilt der Status `GREEN` in D1 nur für die vorhandenen Senken. Der Bericht führt SK-02 (Proxy), SK-06, SK-07, SK-08, SK-10, SK-12, SK-15 (keine Egress-Senke im Ein-Prozess-Aufbau) und SK-19 als «nicht vorhanden in D1», nicht als «kein Fund».

## Offene Punkte

1. Der Referenzprüfer aus Abschnitt 9 ist nicht im Repository abgelegt, weil dieses Arbeitspaket nur dieses Dokument schreiben darf. Vorschlag: Ablage unter `spikes/canary-scan/` in einem eigenen Arbeitspaket, Übernahme nach `tools/canary_scan` erst nach dem Phasentor.
2. Akzeptiert der Regelkatalog die Kanarienformate für Telefon (`+41 0…`, strukturell nicht gültig, Änderungsvorschlag 3), IBAN mit Instituts-ID `00000` und das nachgebildete Schlüsselformat? Option A: Telefon-Kanarien mit fester fiktiver Nummer plus Begleitwert mit Nonce (wie Karte, L-09); Option B: Format `+41 0…` und Regel akzeptiert es ausdrücklich nur im Testprofil. Empfehlung: A, weil Option B eine Testausnahme in die Regel trägt. Abstimmung mit dem Teilbereich Regelkatalog; bis dahin Annahme.
3. Lauf mit Log-Level `DEBUG`: Option A in jedem CI-S5-Lauf (rund 2 Minuten mehr), Option B nur im Nightly. Empfehlung: B, mit A für Pull Requests, die Logging, Fehlerbehandlung oder Abhängigkeiten ändern.
4. SK-05 und SK-10 setzen voraus, dass die Testumgebung das Datenverzeichnis und die Sicherung unverschlüsselt bzw. mit Testschlüssel lesen kann. Zu bestätigen durch Infrastruktur und Datenbankarchitektur.
5. SK-19 hängt von der Wahl des Observability-Backends ab (offen). Ohne Abfrageschnittstelle entfällt die Zeile und wird als Lücke im Release-Bericht ausgewiesen.
6. Zeitbudget von 6 Minuten in CI-S5 ist nicht gemessen; nach den ersten Läufen kalibrieren.
7. Position der Nonce im Schlüssel der Klasse K hängt von der Präfixlänge des Gateway-API-Keys ab (API-Vertrag, Datenmodell).
8. D1: Aufzeichnung von SK-14 über einen auf den Fake Provider gerichteten Adapter (Abschnitt 12, Regel 2) ist mit dem Umsetzungsteam abzustimmen. Option A wie beschrieben, Option B Aufzeichnungshaken im Demo-Anbieter (nur im Testaufbau). Empfehlung: A, weil B im Prozess des Prüflings aufzeichnet.
