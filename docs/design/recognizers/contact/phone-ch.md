# Erkennungstyp PHONE: Telefonnummern Schweiz

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P03, §03 «Datenklassen» (CONTACT → PSEUDONYMIZE), §03 «Detektion» («Telefonnummern lokal mit Länderkontext», Normalisierung mit Offset-Mapping, Überlappungen), §03 «Transformation», §10 T01/T02; Story ST-RULE-08 (`docs/backlog/stories/epic-02-erkennung-regeln.md`)

Rolle: Entwickler für regelbasierte Erkennung · Dateien: Entwurf (dieses Dokument), Testvektoren `tests/fixtures/recognizers/contact/phone-ch.jsonl`, Referenzprüfer `spikes/recognizers/contact/phone-ch/reference.py`

## 1. Definition

| Punkt | Festlegung |
|---|---|
| Typname | `PHONE`. **Annahme:** Der Name steht nicht in der Spezifikation; er stammt aus der Port-Skizze in `docs/architecture/lokale-ki-architektur.md` §14 und wird in ST-RULE-08 verwendet. |
| Datenklasse | CONTACT (Master v0.2 §03: «E-Mail, Telefon, Adresse») |
| Gegenstand | Schweizer Rufnummern im nationalen Format (führende `0`) und im internationalen Format (`+41`, `0041`, `+41 (0)`) |
| Nicht Gegenstand | Ausländische Nummern und allgemeines E.164 (Paket `phone-intl`), Liechtenstein `+423` (Paket `phone-intl`), Kurznummern (Abschnitt 3.3) |
| Spanne | Nur die Nummer selbst: vom ersten Zeichen (`+`, `0`, `(`) bis zur letzten Ziffer. Kontextwörter (Tel., Natel, Mobile, tél., cell.), Doppelpunkt und abschliessende Satzzeichen gehören nie dazu. Zero-Width-Zeichen innerhalb der Nummer gehören dazu, weil die Spanne im Originaltext liegt. |
| Offsets | Unicode-Codepoints, halboffen `[start, end)`, bezogen auf den Originaltext |
| Kandidatenfelder | `type`, `start`, `end`, `e164`, `class` (`fixed`, `mobile`, `corporate`, `special`, `unknown`), `validity`, `confidence`. **Annahme:** `validity = plan_match` ergänzt die in ST-RULE-08 genannten Werte `checksum_valid` und `heuristic`, weil Telefonnummern keine Prüfziffer haben. |

## 2. Formate und Schreibvarianten

### 2.1 Nummernplan (Vorwahlklassen)

Die nationale Nummer (ohne Verkehrsausscheidungsziffer `0`) hat in allen hier erkannten Klassen 9 Ziffern; mit `0` sind es 10 Ziffern, in E.164 `+41` plus 9 Ziffern.

| Klasse | Präfix national | Beispiele (fiktiv) | Erkennung | Grundkonfidenz |
|---|---|---|---|---|
| Festnetz (`fixed`) | 021, 022, 024, 026, 027, 031, 032, 033, 034, 041, 043, 044, 052, 055, 056, 061, 062, 071, 081, 091 | `044 123 45 67` | ja | 0.80 |
| Mobil (`mobile`) | 075, 076, 077, 078, 079 | `079 000 00 00` | ja | 0.80 |
| Unternehmensnummern (`corporate`) | 051, 058 | `058 000 00 00` | ja | 0.80 |
| Sondernummern (`special`) | 0800 (gebührenfrei), 0840, 0842, 0844, 0848 (geteilte Kosten), 0878 (persönliche Nummern), 0900, 0901, 0906 (Mehrwertdienste) | `0800 000 000` | ja, Entscheid 3.2 | 0.70 |
| Nicht zugeteilt (`unknown`) | jede andere Folge `0` + 9 Ziffern | `012 345 67 89` | nur gegliedert, international oder mit Kontextwort, `validity = heuristic` | 0.40 |
| Kurznummern | 1xx, 1xxx, 18xx | `144`, `1818` | nein, Entscheid 3.3 | – |

**Quellenstand:** Die Präfixlisten wurden mit einer Sekundärquelle abgeglichen: https://en.wikipedia.org/wiki/Telephone_numbers_in_Switzerland (Abruf 15.12.2026). Sie nennt dieselben Festnetz-, Mobil-, Unternehmens- und Sondervorwahlen, zusätzlich 074 (Paging, hier Klasse `unknown`), 086 (Combox-Zugang) und 0878 (persönliche Nummern, ergänzt). Sie bestätigt auch, dass die nationale Nummer ohne `0` in der Regel 9 Ziffern hat, mit Ausnahmen (Kurznummern, 086, VPN-Codes). Der Abgleich mit dem amtlichen Nummerierungsplan der Regulierungsbehörde (BAKOM) ist offen (OP-1); bis dahin gilt die Liste als nicht amtlich geprüft. Ein falsches Präfix verschiebt einen Treffer nur in die Klasse `unknown`; ein gegliederter Treffer geht dadurch nicht verloren (Regel E4).

### 2.2 Unterstützte Schreibweisen

| ID | Schreibweise | Beispiel (fiktiv) | Ziffern | Muster im Referenzprüfer |
|---|---|---|---|---|
| F1 | national 3-3-2-2 | `079 000 00 00`, `079.000.00.00`, `079-000-00-00` | 10 | `nat-3322` |
| F2 | national 3-3-4 | `079 000 0000` | 10 | `nat-334` |
| F3 | national 3-7 | `044 1234567` | 10 | `nat-37` |
| F4 | Schrägstrich nach Vorwahl | `044/123 45 67`, `044 / 123 45 67` | 10 | `nat-3322` (Trenner `A`) |
| F5 | Vorwahl in Klammern | `(044) 123 45 67` | 10 | `nat-3322` (`NAT` mit Klammer) |
| F6 | ohne Trenner | `0790000000` | 10 | `nat-10` (Regeln E2, E3) |
| F7 | Sondernummer 4-3-3, 4-2-2-2, 4-6 | `0800 000 000`, `0848 00 00 00` | 10 | `nat-433`, `nat-4222`, `nat-46` |
| F8 | international `+41` 2-3-2-2 | `+41 79 000 00 00`, `+41-79-000-00-00` | 11 | `intl-2322` |
| F9 | international `0041` | `0041 44 123 45 67` | 13 | `intl-*` |
| F10 | international mit `(0)` | `+41 (0)79 000 00 00`, `+41 (0) 44 123 45 67` | 12 | `intl-*` (Präfix `INTL`) |
| F11 | international ohne Trenner | `+41790000000` | 11 | `intl-9` |
| F12 | international mit überzähliger `0` | `+41 079 000 00 00` | 12 | `intl-*`, `0` wird verworfen |
| F13 | internationale Sondernummer | `+41 800 000 000` | 11 | `intl-333`, `intl-3222`, `intl-36` |
| F14 | international 2-3-4 und 2-7 | `+41 79 000 0000` | 11 | `intl-234`, `intl-27` |

Trenner: Leerzeichen, Punkt, Bindestrich; Schrägstrich nur nach der Vorwahl. Innerhalb einer Nummer muss der Gruppentrenner gleich bleiben (Rückverweis `(?P=s)`), damit Mischfolgen wie `079 000.00-00` keinen Treffer bilden.

## 3. Entscheide

### 3.1 Prüfziffernverfahren

Keines. Schweizer Rufnummern haben keine Prüfziffer. Ersatz für die Plausibilisierung sind (1) die feste Länge von 9 nationalen Ziffern, (2) die Vorwahlklasse aus 2.1, (3) die Schreibweise und (4) Kontextwörter. Der Referenzprüfer rechnet Prüfziffern nur für die synthetischen Abgrenzungswerte nach (AHV13 mit EAN-13, IBAN mit MOD-97), damit die Negativvektoren realistische, rechnerisch gültige Werte enthalten.

### 3.2 Sondernummern

Entscheid: 0800, 084x und 090x werden als `PHONE` mit `class = special` erkannt, Konfidenz 0.10 tiefer. Begründung: Diese Nummern gehören meist Firmen, können aber auf Einzelpersonen registriert sein; PSEUDONYMIZE ersetzt sie durch `[PHONE_n]`, was für eine Zusammenfassung oder Übersetzung kaum Nutzen kostet. Ob eine Mandanten-Policy Sondernummern freigibt, ist ein Policy-Entscheid (Offener Punkt OP-3), nicht einer des Scanners.

### 3.3 Kurznummern

Entscheid: Kurznummern (Notrufe wie 112, 117, 118, 144, Auskunftsdienste 18xx, weitere 1xx) werden nicht erkannt. Begründung: Sie sind öffentlich, beziehen sich nicht auf eine Person, und drei- bis vierstellige Zahlen ergäben sehr viele Fehlalarme (Beträge, Mengen, Hausnummern). Vektor `phone-ch-n14`.

## 4. Erkennungsverfahren

### 4.1 Ablauf

1. Analyseansicht bilden (Abschnitt 6.1) mit Abbildung jedes Ansichtszeichens auf seinen Original-Offset.
2. Zahlencluster suchen: `\+?\(?[0-9][0-9 ./()\-]*` (eine Zeichenklasse mit einem Stern, linear).
3. Abschliessende Trenner des Clusters abschneiden; eine öffnende Klammer, die nicht zu `(0dd)` gehört, ignorieren.
4. An jedem Gruppenanfang im Cluster (Clusterbeginn oder nach Leerzeichen, `/`, `(`) alle 14 verankerten Muster aus 2.2 versuchen; der längste Treffer gewinnt.
5. Grenzen prüfen: links kein Buchstabe, keine Ziffer, kein `_ + @`; kein `-_/=` direkt nach einem Buchstaben oder einer Ziffer; kein `,` oder `'` nach einer Ziffer (Betrag). Rechts dasselbe spiegelbildlich. Folgt innerhalb des Clusters noch etwas, ist ` /` (Nummernliste), `. ` (Satzende) oder eine weitere dreistellige Gruppe erlaubt. Endet der Cluster mit einer ein- oder zweistelligen Gruppe (` 89`) oder einer Bindestrich-Durchwahl (`-89`, höchstens 4 Ziffern), gilt Regel E7. Sonst kein Treffer (Vektoren `phone-ch-n15`, `phone-ch-g01`, `phone-ch-g04`).
6. Nationale Nummer extrahieren und auf 9 Ziffern prüfen (Abschnitt 6.2).
7. Entscheidregeln E1 bis E7 anwenden, Treffer auf Original-Offsets abbilden.
8. Beginnt ein Cluster mit einer Ländervorwahl (`+` oder `00`, dann Ziffer 1 bis 9) und passt an Position 0 kein CH-Muster, wird der Cluster bis zum nächsten `/` übersprungen: Dieser Teil gehört dem Paket `phone-intl` (Vektor `phone-ch-n16`, `+39 041 …`). Nach dem `/` wird wieder nach CH-Nummern gesucht (`phone-ch-g03`). Ein blosses `00 ` ohne Ländervorwahl verdeckt die folgende Nummer nicht (`phone-ch-u08`).

### 4.2 Entscheidregeln

| Regel | Bedingung | Ergebnis |
|---|---|---|
| E1 | internationale Schreibweise (`+41`, `0041`), Klasse bekannt | Treffer, Konfidenz 0.90 |
| E2 | Klasse `unknown`, national, ohne Trenner (`nat-10`), kein Kontextwort | kein Treffer |
| E3 | `nat-10` (ohne Trenner), Klasse bekannt, negatives Kontextwort im Fenster, kein positives | kein Treffer |
| E4 | Klasse `unknown`, aber gegliedert, international oder mit Kontextwort | Treffer, `validity = heuristic`, Konfidenz 0.40 (ST-RULE-08 Kriterium 5) |
| E5 | Klasse `special` | Konfidenz −0.10 |
| E6 | positives Kontextwort im Fenster | Konfidenz +0.10, höchstens 0.95 |
| E7 | gültige Nummer, danach am Clusterende eine ein- oder zweistellige Gruppe oder eine Bindestrich-Durchwahl | Treffer nur über die Nummer, `validity = heuristic`, Konfidenz höchstens 0.40 vor E5/E6; keine stille Freigabe (Master v0.2 §03 Detektion: ähnlich aussehende Werte nicht automatisch freigeben) |

Grundkonfidenz national gegliedert 0.80, national ohne Trenner 0.60. Die Werte sind Startwerte für den Benchmark (Master v0.2 §03: Schwellen erst anhand Benchmark festlegen) und keine Wahrscheinlichkeit einer korrekten Erkennung.

### 4.3 Laufzeit und Längenobergrenzen

| Grösse | Wert | Wirkung |
|---|---|---|
| Längste Nummer in der Analyseansicht | längste mögliche Form 23 Codepoints (`0041-(0) 800 / 00 00 00`), Obergrenze `MAX_SPAN` = 26, im Code explizit geprüft (auch unter `python -O`) | jeder Musterversuch liest höchstens 26 Zeichen; die Endprüfung (E7) liest höchstens 5 weitere |
| Kontextfenster | 32 Codepoints vor dem Kandidaten | konstante Arbeit pro Kandidat |
| Muster | 14, alle verankert, nur feste Wiederholungen und optionale Einzelzeichen | kein verschachtelter oder unbeschränkter Quantor, kein katastrophales Backtracking |
| Clustersuche | eine Zeichenklasse mit `*` | linear in der Textlänge |
| Gesamtaufwand | höchstens 14 × 26 Schritte pro Clusterzeichen | O(n) |

Messung im Referenzprüfer (je drei Läufe, Minimum; Verdopplung der Eingabe darf die Zeit höchstens verdreifachen):

| Feindliche Eingabe | 20 000 Codepoints | 40 000 Codepoints | Verhältnis |
|---|---|---|---|
| `near-miss` (endloser Cluster aus Beinahe-Treffern) | 16 ms | 32 ms | 1.96 |
| `all-hits` (endloser Cluster gültiger Nummern) | 14 ms | 28 ms | 2.00 |
| `intl-prefix` (`+41 (0)` ohne Nummer) | 5 ms | 10 ms | 2.09 |

Die Werte schwanken zwischen Läufen (ein zweiter Lauf ergab die Verhältnisse 1.49, 2.16 und 1.98). Die Millisekunden gelten nur für die Entwicklungsumgebung dieses Spikes; sie sind kein Leistungsziel. Annahme: Produktcode erbt die Grenze von 64 KiB pro Anfrage (Master v0.2 §02 Request Lifecycle 1).

## 5. Kontextwörter

Kontextwörter stehen im Fenster von 32 Codepoints vor dem Kandidaten, Vergleich in Kleinschreibung. Positive Wörter gelten nur mit Wortgrenze (`Hotel` ist kein `tel`); negative Wörter wirken als Wortteil (`Kontoauszug`, `Bestellung`, auch `Start.` enthält `art.`), was im Zweifel einen Treffer verhindert (Restrisiko in Abschnitt 7). Kontextwörter gehören nie zur Spanne. Allgemeine Wörter wie `numéro` oder `numero` sind bewusst kein positives Kontextwort, weil sie ebenso vor Rechnungs- oder Bestellnummern stehen (`phone-ch-n22`).

| Sprache | Positiv (Telefon) | Negativ (Nummernart) |
|---|---|---|
| DE | Tel, Telefon, Telefonnummer, Telefonnr, Natel, Handy, Handynummer, Mobil, Mobilnummer, Mobiltelefon, Fax, Direktwahl, Hotline, anrufen | Rechnung, Artikel, Art., Bestell…, Referenz, Kunden…, Konto, AHV, Dossier, Police, Vertrag, Beleg, Ticket |
| FR | tél, téléphone, portable, fax | facture, article, commande, référence, client, compte, AVS, dossier, police, contrat |
| IT | telefono, cellulare, chiamare, fax | fattura, articolo, ordine, riferimento, cliente, conto, AVS, contratto |
| EN | phone, telephone, mobile, cell, call, fax, hotline | invoice, article, item, SKU, order, reference, customer, account, IBAN, contract, ticket |

Negative Kontextwörter wirken nur auf ungegliederte zehnstellige Folgen (E3). Eine gegliederte Nummer nach «Rechnung» bleibt ein Treffer, weil die Gliederung typisch für Telefonnummern ist und ein verpasster Treffer schwerer wiegt als ein überflüssiger Platzhalter.

## 6. Normalisierung

### 6.1 Analyseansicht

| Schritt | Behandlung | Vektor |
|---|---|---|
| Zero-Width-Zeichen U+200B, U+200C, U+200D, U+2060, U+FEFF, weiches Trennzeichen U+00AD | entfernt, Original-Offset bleibt erhalten | `phone-ch-u01`, `phone-ch-u05` |
| Striche U+2010 bis U+2014, U+2212 | auf `-` abgebildet | `phone-ch-u04` |
| übrige Zeichen | NFKC je Codepoint (Vollbreitenziffern, geschütztes Leerzeichen) | `phone-ch-u02`, `phone-ch-u03` |

**Annahme:** Produktcode verwendet dafür den gemeinsamen Normalizer mit Offset-Mapping (ST-RULE-01, ST-RULE-02). Der Referenzprüfer bildet ihn vereinfacht nach. Ein Mappingfehler führt im Produkt zur Sperre (ST-RULE-03).

### 6.2 Normalisierung auf E.164

1. Alle Ziffern der Spanne in der Analyseansicht sammeln; Trenner, Klammern und `+` verwerfen.
2. International: führendes `0041` bzw. `41` (nach `+`) entfernen. Bleiben 10 Ziffern mit führender `0` (Fall `(0)` oder `+41 0…`), die `0` entfernen.
3. National: die führende Verkehrsausscheidungsziffer `0` entfernen.
4. Es müssen genau 9 Ziffern bleiben, die erste ungleich `0`; sonst kein Treffer.
5. Ergebnis: `+41` und die 9 Ziffern.

| Eingabe | E.164 |
|---|---|
| `079 000 00 00` | `+41790000000` |
| `0041 44 123 45 67` | `+41441234567` |
| `+41 (0)79 000 00 00` | `+41790000000` |
| `+41 079 000 00 00` | `+41790000000` |
| `0800 000 000` | `+41800000000` |

Verwendung von `e164`: Gleichheitsschlüssel im Arbeitsspeicher, damit dieselbe Nummer in verschiedenen Schreibweisen innerhalb einer Anfrage denselben Platzhalter erhält (Master v0.2 §03 «Transformation»: gleiche Entität im Request konsistent). Der Wert wird nie geloggt, gehasht oder persistiert.

## 7. Fehlalarm-Risiken

| Zahlenfolge | Warum harmlos | Abgrenzung | Vektor |
|---|---|---|---|
| Beträge CHF | Tausendertrenner `'`, Dezimalpunkt mit 2 Stellen | Gruppenlänge passt nicht; `'` und `,` nach Ziffer sperren die Grenze | `n01`, `n02` |
| PLZ und Ort | 4 Ziffern, CH-PLZ beginnen nie mit `0` | Muster verlangen `0` und 10 Ziffern | `n03` |
| Datum | 2-2-4 mit Punkt oder ISO-Format | Gruppenlängen passen nicht | `n04`, `g02` |
| Uhrzeit | 2-2 mit Punkt oder Doppelpunkt | zu kurz | `n04`, `n09` |
| Rechnungs-, Artikel-, Bestell-, Kontonummer | oft 10 Ziffern ohne Trenner oder mit Jahr und Bindestrich | E3 mit negativem Kontextwort; angehängt an Buchstaben sperrt die Grenze; `2026-000123` passt keiner Schreibweise | `n05`, `n11`, `n12`, `n18`, `n20`, `n21`, `n22` |
| AHV-Nummer | beginnt mit `756`, 3-4-4-2 | keine führende `0`, Gruppen passen nicht; gehört zu CH_ID | `n06` |
| IBAN-Teile | Vierergruppen | Muster verlangen nach `0dd` bzw. `0[89]dd` einen Trenner und dann 3er- oder 2er-Gruppen | `n07`, `n08` |
| Versionsnummer | Punktgruppen, nicht an Gruppenanfang | Gruppenanfang nur nach Leerzeichen, `/`, `(` | `n10` |
| URL-Pfad | `/` nach Buchstabe | linke Grenze | `n17` |
| Mengen | `0.79 kg` | zu kurz | `n19` |

Restrisiko Fehlalarm: Eine zehnstellige Referenznummer mit gültigem Präfix ohne negatives Kontextwort (`Nr. 0441234567`) und jede gegliederte Folge in Telefonform (`Konto 079 000 00 00`) wird als `PHONE` erkannt. Folge ist ein überflüssiger Platzhalter, kein Datenabfluss.

Restrisiko verpasster Treffer: Eine ungegliederte Telefonnummer ohne positives Kontextwort, vor der innerhalb von 32 Codepoints ein negatives Kontextwort steht, wird verworfen (E3), auch wenn das Wort zufällig ist (`Ab Start. 0790000000`). Die Grösse dieses Effekts misst erst der Benchmark.

## 8. Standard-Policy-Aktion

Gemäss Master v0.2 §03 gilt für die Datenklasse CONTACT auf der externen Route **PSEUDONYMIZE**: `079 000 00 00` → `[PHONE_1]`. Dieser Entwurf weicht nicht ab. Das illustrative Policy-Format nennt `PHONE` nicht; die Ergänzung ist bereits als Änderungsvorschlag Ä-2 in `docs/backlog/stories/epic-02-erkennung-regeln.md` erfasst. Treffer mit `validity = heuristic` behandelt die Policy Engine; der Scanner gibt sie nie still frei.

Ein Startwert für die Schwelle wird hier nicht festgelegt (Master v0.2 §03: erst nach Benchmark).

## 9. Bekannte Grenzen

1. Einzeln gesperrte Ziffern (`0 7 9 0 0 …`) werden nicht erkannt (`u06`).
2. Ausgeschriebene Ziffern («null sieben neun …») werden nicht erkannt (`u07`); Aufgabe des lokalen Klassifizierers.
3. Eine Nummer, auf die eine ein- oder zweistellige Gruppe oder eine Bindestrich-Durchwahl folgt (`+41 44 123 45 67 89`, `044 123 45 67-89`), wird nur heuristisch und nur ohne den Anhang erkannt (E7, `g01`, `g04`). Die Durchwahl selbst bleibt im Text stehen.
4. Falsche Länge (9 oder 11 Ziffern) ergibt keinen Treffer (`n15`). Abweichung von ST-RULE-08 Kriterium 5, siehe Änderungsvorschlag Ä-P1.
5. Combox-Zugang (086 + Mobilnummer) und Nummern in Bildern, Dateien oder Base64 sind nicht abgedeckt.
6. Ein Cluster, der mit einer ausländischen Ländervorwahl beginnt, wird bis zum nächsten `/` an `phone-intl` übergeben. Eine CH-Nummer, die ohne `/` direkt auf eine fremde Ländervorwahl folgt (`+1 079 000 00 00`), findet dieses Paket nicht (`u09`); die Folge ist mehrdeutig, weil Italien die `0` beibehält (`+39 041 …`). Die Abdeckung hängt dann von `phone-intl` ab (OP-2).
7. Die Präfixlisten sind nicht amtlich geprüft (2.1). Ob eine Nummer vergeben ist oder einer bestimmten Person gehört, wird nicht geprüft.
8. Die Erkennung ist nicht lückenlos. Die Vektoren belegen nur die beschriebenen Fälle, nicht die Erkennungsrate auf echten Texten (Master v0.2 §10 Erkennungsbenchmark).

## 10. Testvektoren und Referenzprüfer

Vektordatei: 63 Zeilen im Charter-Format (`id`, `text`, `expect` mit `type`/`start`/`end`, `tags`, `note`). Optionale Zusatzfelder: in `expect` die Werte `e164`, `class`, `validity` (werden geprüft, wenn vorhanden); auf Zeilenebene `checksum` für die synthetischen AHV- und IBAN-Werte (wird nachgerechnet).

| Gruppe | IDs | Anzahl |
|---|---|---|
| Positiv | `phone-ch-p01` bis `p28` | 28 (davon `p27` heuristischer Grenzfall) |
| Umgehung | `phone-ch-u01` bis `u09` | 9 (davon 3 bekannte Grenzen ohne Treffer) |
| Grenzfall | `phone-ch-g01` bis `g04` | 4 |
| Negativ | `phone-ch-n01` bis `n22` | 22 |

Offset-Kontrolle mit Nicht-ASCII-Zeichen vor dem Treffer: `p13` (ü, Gedankenstrich), `p15` (è), `p28` (ö), `g03` (ü), `u01` bis `u05` (unsichtbare oder Vollbreitenzeichen in der Spanne). Alle Rufnummern sind erkennbar fiktiv (`000 00 00`, `123 45 67`); AHV-Wert `756.1234.5678.97` (verbreitete Beispielnummer, EAN-13-Prüfziffer 7 im Review nachgerechnet) und IBAN `CH74 0800 0848 0000 0000 0` (MOD-97 = 1 nachgerechnet) sind keine Werte realer Personen und rechnerisch gültig.

Der Referenzprüfer prüft zusätzlich: Pflichtfelder je Zeile, eindeutige IDs, Offsets im Textbereich, Prüfziffern der synthetischen Werte und das lineare Laufzeitverhalten (4.3). Ausgaben enthalten nur IDs und Offsets, keine Vektortexte.

Ausgeführt am 15.12.2026 mit Python 3.13.18 (Lauf nach den Korrekturen des unabhängigen Reviews):

```text
$ python3 -I spikes/recognizers/contact/phone-ch/reference.py
runtime near-miss: 19992 cp in 17 ms, 39984 cp in 30 ms, ratio 1.84
runtime all-hits: 19992 cp in 13 ms, 39998 cp in 21 ms, ratio 1.68
runtime intl-prefix: 19988 cp in 5 ms, 39995 cp in 10 ms, ratio 1.98
vectors: 63 (with hits: 38, without: 25)
tags: … (gekürzt)
RESULT: OK
$ echo $?
0
```

Gegenprobe (im Review wiederholt): Eine Kopie der Vektordatei mit absichtlich um eins verschobenem Start in `p13` meldet `FAIL phone-ch-p13: expected [('PHONE', 27, 41)], got [('PHONE', 28, 41)]` und Exit-Code 1.

## 11. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A-P1 | Annahme | Typname `PHONE` (nicht wörtlich in Master v0.2) |
| A-P2 | Annahme | Kandidatenwert `validity = plan_match` für Nummern mit bekannter Vorwahlklasse |
| A-P3 | Annahme | Standardland CH; ausländische Nummern behandelt `phone-intl`; beide liefern Typ `PHONE`, Überlappungen löst die Engine nach Master v0.2 §03 (stärkste Aktion, längster Span) |
| A-P4 | Annahme | Gemeinsamer Normalizer mit Offset-Mapping (ST-RULE-01/02) ersetzt im Produkt die Analyseansicht des Spikes |
| Ä-P1 | Änderungsvorschlag zu ST-RULE-08 Kriterium 5 | Heuristischer Treffer nur bei richtiger Länge und unbekannter Vorwahl (E4), nicht bei falscher Länge. Begründung: Neun- und elfstellige Folgen mit führender `0` sind häufig Referenz- oder Kontonummern; ein Treffer für jede solche Folge würde die Fehlalarmrate deutlich erhöhen, ohne dass eine echte CH-Nummer diese Länge hat. Entscheid durch Tech Lead und Privacy Engineer. |

## 12. Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Präfixlisten nur mit Sekundärquelle abgeglichen | (a) gegen den amtlichen BAKOM-Nummerierungsplan abgleichen; (b) Bibliothek `phonenumbers` (siehe `docs/architecture/tech-stack-und-lizenzen.md`) als Klassifikationsquelle | (a) für D1, (b) per ADR prüfen (ST-RULE-08 O-4) |
| OP-2 | Abstimmung mit `phone-intl` | (a) CH-Paket bleibt allein zuständig für `+41`; (b) beide melden, Engine dedupliziert | (a), um doppelte Kandidaten zu vermeiden; zusätzlich muss `phone-intl` Cluster mit fremder Ländervorwahl vollständig abdecken (Grenze 6, `u09`) |
| OP-3 | Sondernummern in der Policy | (a) wie CONTACT pseudonymisieren; (b) mandantenseitig freigeben | (a) als Standard, Lockerung nur über Policy-Freigabe |
| OP-4 | Ä-P1 (falsche Länge) | (a) kein Treffer; (b) heuristischer Treffer | (a), Messung im Benchmark |
| OP-5 | Durchwahlen und Combox-Nummern | (a) später ergänzen; (b) dem Klassifizierer überlassen | (a) nach Goldset-Messung |

## Auswirkungen auf das Backlog

- ST-RULE-08: Kriterien 1 bis 4 sind durch Vektoren belegt (`p03`, `p02`, `p04`, `p08`, `n04`, `n21`); Kriterium 6 (kein Netzwerkaufruf) ist durch den Referenzprüfer nur indirekt belegt (Standardbibliothek, keine Netzwerkfunktion); Kriterium 5 abhängig von Ä-P1.
- ST-RULE-02: Zero-Width-, Vollbreiten- und Strichvarianten als gemeinsame Vektoren übernehmen (`u01` bis `u05`).
- Ä-2 (Policy-Format um `PHONE` ergänzen) bleibt Voraussetzung für die Policy-Regel.
