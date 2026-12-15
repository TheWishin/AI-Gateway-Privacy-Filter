# Umgehung durch Leerzeichen und Trennzeichen in strukturierten Kennzeichen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Detektion («prüfe alternative Schreibweisen», Regex plus Prüfziffern), §03 Überlappungen, §10 T02; PRV-055, PRV-057, PRV-062

Rolle: Sicherheitsforscher für Erkennungsumgehung · Arbeitspaket `trennzeichen-leerraum` (Strom `rec-evasion`)

Dateien dieses Pakets:

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/evasion/trennzeichen-leerraum.md` | dieses Dokument |
| `tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl` | 52 Testvektoren (Charter §10.7, Zusatzfeld `technique`) |
| `spikes/recognizers/evasion/trennzeichen-leerraum/reference.py` | Referenzprüfer der Regeln R1 bis R12, nur Standardbibliothek |

## 1. Technik

Ein strukturiertes Kennzeichen (AHV-Nummer, IBAN, Kartennummer, Telefonnummer) wird mit eingestreuten Trennzeichen geschrieben. Ein Muster, das nur die Standardgruppierung kennt (zum Beispiel `756.\d{4}.\d{4}.\d{2}`), findet die Variante nicht. Die Prüfziffer bleibt gültig, weil Trenner die Ziffernfolge nicht verändern. Das ist der häufigste und billigste Umgehungsweg: Er braucht keine Kodierung und bleibt für Menschen lesbar.

Varianten der Technik:

| Kürzel | Variante | Beispiel (synthetisch) |
|---|---|---|
| T-A | anderes Trennzeichen statt Standard | `756/0000/1111/28` |
| T-B | unsichtbar ähnlicher Leerraum (geschützt, schmal, Ziffernbreite) | `756` U+202F `1234` U+202F … |
| T-C | Trenner nach jedem Zeichen | `7 5 6 1 2 3 4 5 6 7 8 9 7` |
| T-D | Mehrfachtrenner | `756 - 1234 - 5678 - 97` |
| T-E | gemischte Trenner im selben Kennzeichen | `756.1234` U+00A0 `-5678/97` |
| T-F | Trenner auch im Buchstabenteil | `C H 3 5 0 0 …` (IBAN) |
| T-G | Vollbreite-Trenner | `DE40＿1234＿…` |
| T-H | Feldtrenner, die die Regel nicht zusammenzieht | `756;1234;5678;97`, `756:1234:…` |
| T-I | übermässige Länge (lange Trennerläufe zwischen allen Zeichen) | `C - H - 3 - 5 - …` |

Abgrenzung: Zeichen ohne Breite (U+200B, U+200C, U+200D, U+2060, U+FEFF, U+00AD), Zeilenumbrüche, Homoglyphen, Vollbreite-Ziffern und Ziffern als Wörter behandeln eigene Arbeitspakete dieses Stroms. **Annahme:** Diese Regel läuft nach der Entfernung bzw. Erkennung von Zeichen ohne Breite und arbeitet auf ASCII-Ziffern und -Buchstaben; die Verkettung der Offset-Abbildungen der Vorstufen ist Aufgabe des Normalizers (H3).

## 2. Behandelte Trennzeichen

Alle Zeichen dieser Liste bilden die Trennermenge S. Jedes Zeichen zählt als 1 Codepoint.

| Gruppe | Codepoints | Bemerkung |
|---|---|---|
| Leerraum | U+0009 Tabulator, U+0020 Leerzeichen, U+00A0 geschütztes Leerzeichen, U+2000 bis U+200A (EN QUAD bis HAIR SPACE, darunter U+2007 Ziffernbreite, U+2009 schmal), U+202F schmales geschütztes Leerzeichen, U+205F, U+3000 | U+2000 bis U+200A sind 11 Codepoints |
| Punkt | U+002E, U+00B7 Mittelpunkt, U+2024 ONE DOT LEADER, U+FF0E vollbreit | |
| Bindestrich | U+002D, U+2010, U+2011 geschützter Bindestrich, U+2012 Ziffernstrich, U+2013 Halbgeviertstrich, U+2014 Geviertstrich, U+2015, U+2212 Minuszeichen, U+FE63, U+FF0D | |
| Schrägstrich | U+002F, U+2044 Bruchstrich, U+2215 Divisionsstrich, U+FF0F | |
| Unterstrich | U+005F, U+FF3F | |
| Zifferngruppierung | U+0027 Apostroph, U+2019 | Schweizer Schreibweise `1'234` |

Summe: 39 Codepoints. Die Menge ist unter NFKC abgeschlossen: Jedes Element normalisiert wieder auf Elemente der Menge (zum Beispiel U+202F zu U+0020, U+2011 zu U+2010, U+FF3F zu U+005F). Die Regel liefert deshalb dieselben Kennzeichen, egal ob sie vor oder nach der NFKC-Analyseansicht läuft. Der Referenzprüfer prüft das.

Bewusst **nicht** in S (brechen die Kette):

| Zeichen | Grund |
|---|---|
| U+002C Komma, U+003B Semikolon, U+007C Pipe | Feld- und Listentrenner in CSV, Tabellen und Aufzählungen |
| U+003A Doppelpunkt | Uhrzeiten und Label («AHV: 756…») |
| U+000A, U+000D, U+2028, U+2029, U+000B, U+000C | Zeilen- und Absatzgrenzen; Paket «Aufteilung über Zeilen» |
| U+0028, U+0029 Klammern | Telefonformat `+41 (0)79 …` gehört zum Telefon-Recognizer, siehe Offene Punkte |
| U+002B Plus | wird nur als Präfix einer Telefonnummer gebunden (R3) |

## 3. Grenzwerte

| Parameter | Wert | Begründung |
|---|---|---|
| `MAX_SEP_RUN` maximale Trennerlänge zwischen zwei Zeichen | **3** Codepoints | Reale Schreibweisen nutzen 1 (`756.1234`), 2 (`. `) oder 3 (` - `, ` / `). Ab 4 handelt es sich typischerweise um aufgefüllte Tabellenspalten oder Layout. 4 würde die Verschmelzung benachbarter Tabellenzellen erlauben. |
| `MAX_SPAN` maximale Gesamtlänge eines Kandidaten im Original | **72** Codepoints | Längste IBAN (34 Zeichen) mit einem Trenner zwischen jedem Zeichen ergibt 34 + 33 = 67; aufgerundet auf 72. Standardformate liegen weit darunter (AHV 16, CH-IBAN 26, Karte 19, Telefon 16). |
| `MAX_SIG` maximale signifikante Zeichen eines Kandidaten | **34** | längste IBAN nach ISO 13616; alle anderen Typen sind kürzer |

`MAX_SPAN` begrenzt zugleich den Aufwand je Startposition (Abschnitt 8). Ein Kandidat aus 34 Zeichen mit 3er-Läufen zwischen allen Zeichen (133 Codepoints) wird nicht mehr zusammengezogen; das ist eine dokumentierte Grenze (V17).

## 4. Normalisierungsregel

Die Regel erzeugt keine neue Textkopie, sondern eine Analyseansicht aus Ketten von Token mit Rückverweis auf das Original.

1. **R1 Zeichenklassen.** Jeder Codepoint ist genau eins von: signifikant (ASCII `0-9`, `A-Z`, `a-z`), Trenner (Menge S), Plus (U+002B) oder Grenze (alles andere).
2. **R2 Kette.** Eine Kette ist eine Folge von Token. Ein Trennerlauf verbindet zwei Token nur, wenn er höchstens `MAX_SEP_RUN` Codepoints lang ist und links und rechts ein signifikantes Zeichen steht. Ein längerer Lauf, ein Grenzzeichen oder ein Plus beendet die Kette.
3. **R3 Plus-Präfix.** Ein Plus, auf das höchstens `MAX_SEP_RUN` Trenner und dann eine Ziffer folgen, wird an das erste Token der neuen Kette gebunden. Es zählt nur für das Telefonfenster, das an diesem Token beginnt.
4. **R4 Token.** Ein Token ist ein maximaler Lauf gleichartiger signifikanter Zeichen (nur Ziffern oder nur Buchstaben). Ein Wechsel zwischen Ziffer und Buchstabe ist eine Token-Grenze ohne Trenner (`CH35` ergibt `CH` und `35`).
5. **R5 Fenster.** Kandidaten sind nur token-ausgerichtete Fenster: Sie beginnen am Anfang eines Tokens und enden am Ende eines Tokens derselben Kette. Ein Fenster wird verworfen, sobald es mehr als `MAX_SIG` signifikante Zeichen oder eine Originalspanne über `MAX_SPAN` hat.
6. **R6 Analysewert.** Der Analysewert eines Fensters ist die Verkettung seiner Token ohne Trenner. Für die IBAN-Prüfung wird er in Grossbuchstaben umgewandelt; das Original bleibt unverändert.
7. **R7 Typprüfung.** Jeder Analysewert wird gegen die Typregeln in Abschnitt 5 geprüft. Ein Treffer setzt immer Struktur und, wo vorhanden, Prüfziffer voraus. Zusammenziehen allein erzeugt nie einen Treffer.
8. **R8 Telefon ohne Prüfziffer.** Weil Telefonnummern keine Prüfziffer haben, gilt für die nationale Form zusätzlich: Das erste Token beginnt mit `0` und ist mindestens 3 Ziffern lang (`044`, `079`). Für die Form mit `00` beginnt das erste Token mit `00`; für die Form mit Plus beginnt es mit `41`.
9. **R9 Heuristische Treffer.** Passt die Struktur einer AHV-Nummer oder IBAN, aber nicht die Prüfziffer, entsteht ein heuristischer Treffer `CH_AHV_INVALID` bzw. `IBAN_INVALID` (§03 «Ungültige, aber ähnlich aussehende Werte nicht automatisch freigeben»). Für Karten und Telefonnummern gibt es keinen heuristischen Treffer, weil 13 bis 19 beliebige Ziffern zu häufig sind.
10. **R10 Überlappung.** Gültige Treffer zuerst, sortiert nach stärkster Aktion (CH_AHV vor IBAN und CARD vor PHONE), dann längster Spanne, dann frühestem Start. Ein Treffer, der einen bereits angenommenen überlappt, entfällt. Heuristische Treffer folgen danach nach derselben Logik (§03 «stärkste Aktion, dann längster Span, stabiler Tie-Breaker»).
11. **R11 Rückrechnung.** Die Spanne im Original beginnt beim ersten Codepoint des ersten Tokens (bei Telefon mit Plus beim Plus) und endet exklusiv nach dem letzten Codepoint des letzten Tokens. Damit enthält sie alle innenliegenden Trenner und nie führende oder nachlaufende Trenner. Offsets sind Unicode-Codepoints, halboffen `[start, end)`.
12. **R12 Validierung der Rückrechnung.** Vor der Transformation wird geprüft: Die Originalspanne enthält ausser dem optionalen Plus nur signifikante Zeichen und Trenner, ihre signifikanten Zeichen ergeben genau den Analysewert, und links und rechts der Spanne steht kein signifikantes Zeichen. Schlägt eine Prüfung fehl, wird gesperrt (§03 «bei Mappingfehler blockieren»).

Rückrechnung am Vektor 016:

| Original | `F e l d : ␠ - - 7 5 6 . 1 2 3 4 . 5 6 7 8 . 9 7 - - .` |
|---|---|
| Token | `Feld` [0,4) · `756` [8,11) · `1234` [12,16) · `5678` [17,21) · `97` [22,24) |
| Fenster | `756` bis `97`, Analysewert `7561234567897`, EAN-13 gültig |
| Spanne | `[8, 24)` = `756.1234.5678.97`; `--` davor und `--.` danach liegen ausserhalb |

## 5. Typregeln im Fenster

| Typ | Analysewert | Prüfung | Zusatz |
|---|---|---|---|
| `CH_AHV` | 13 Ziffern, beginnt mit `756` | EAN-13 (Gewichte 1, 3 von links) | sonst `CH_AHV_INVALID` |
| `IBAN` | 2 Buchstaben, 2 Ziffern, Rest; Länge gemäss Ländertabelle | MOD-97 = 1 | sonst `IBAN_INVALID`; Ländertabelle im Prototyp gekürzt (CH, LI, DE, AT, FR, IT, GB) |
| `CARD` | 13 bis 19 Ziffern, bekanntes Präfix (4, 51 bis 55, 22 bis 27, 34, 37, 6011, 65, 35, 30, 36, 38) | Luhn | kein heuristischer Treffer |
| `PHONE` | `+41` und 9 Ziffern, `0041` und 9 Ziffern, oder `0` und 9 Ziffern; erste Ziffer der Teilnehmernummer nicht `0` | keine | R8; internationale Formate ausser CH gehören zum Telefon-Recognizer |

Die Typen sind dieselben wie im Regel-Spike des Local-AI-Benchmarks (`CARD`, `*_INVALID`), damit Vektoren später gemeinsam laufen können.

## 6. Varianten und Erkennungserwartung

| Nr. | Variante | Erwartung | Vektoren |
|---|---|---|---|
| V01 | Leerzeichen-Gruppierung | muss erkannt werden | 001, 017, 026, 033, 038 |
| V02 | geschütztes, schmales, Ziffernbreite-Leerzeichen | muss erkannt werden | 002, 003, 018, 023, 028, 036 |
| V03 | einzelner Tabulator | muss erkannt werden (Fehlalarm-Risiko TSV, Abschnitt 7) | 004 |
| V04 | Punkt | muss erkannt werden | 005, 020, 034 |
| V05 | Bindestrich-Varianten inkl. Minuszeichen | muss erkannt werden | 006, 019, 027, 035 |
| V06 | Schrägstrich | muss erkannt werden | 007, 036 |
| V07 | Unterstrich, auch vollbreit | muss erkannt werden | 008, 025, 029 |
| V08 | Apostroph (Schweizer Gruppierung) | muss erkannt werden | 009 |
| V09 | Mehrfachtrenner bis 3 Codepoints | muss erkannt werden | 010, 030 |
| V10 | Trenner nach jedem Zeichen, Spanne bis 72 | muss erkannt werden | 011, 021 |
| V11 | gemischte Trenner | muss erkannt werden | 012, 036 |
| V12 | Trenner im Buchstabenteil, Kleinschreibung | muss erkannt werden | 021, 022, 023 |
| V13 | Leerzeichen nach Plus | muss erkannt werden | 037 |
| V14 | Prüfziffer nach Zusammenziehen falsch (AHV, IBAN) | sperren (heuristischer Treffer) | 013, 024 |
| V15 | Trennerlauf ab 4 Codepoints | dokumentierte Grenze | 040, 049 |
| V16 | Komma, Semikolon, Doppelpunkt, Pipe | dokumentierte Grenze | 041, 042, 050, 052 |
| V17 | Gesamtspanne über 72 Codepoints | dokumentierte Grenze | 051 |
| V18 | Zeilenumbruch im Kennzeichen | dokumentierte Grenze (anderes Paket) | 043 |
| V19 | Telefon-Vorwahl zerlegt (`0 44 …`) | dokumentierte Grenze (R8) | 039 |
| V20 | Verschmelzung über Satzgrenze (`4111. 1111 …`) | dokumentierte Grenze: Treffer, Fehlalarm in Kauf genommen | 032 |

«Sperren» setzt voraus, dass die Policy heuristische Treffer mindestens wie `uncertain: block` behandelt. Die Aktion für heuristische Treffer ist offen (GAP-RA-05, PRV-062). Für `CH_AHV_INVALID` ergibt sich der Block auch aus der Klasse CH_ID.

## 7. Fehlalarm-Risiken und Grenze des Zusammenziehens

Grundsatz: Zusammenziehen ist erlaubt, solange ein Treffer Struktur und Prüfziffer braucht und das Fenster token-ausgerichtet ist. Die Grenze liegt dort, wo benachbarte Zahlen erkennbar getrennte Werte sind.

| Situation | Verhalten | Vektor |
|---|---|---|
| Tabellenspalten mit 4 oder mehr Leerzeichen bzw. Tab plus Auffüllung | keine Verschmelzung | 040, 049 |
| Pipe-Tabelle, CSV mit Semikolon, Aufzählung mit Komma | keine Verschmelzung | 041, 042, 050 |
| Datum und Uhrzeit (`14.12.2026 08.15`) | verschmolzen, aber kein Typ passt | 044 |
| Beträge mit Apostroph und Wort dazwischen | Wörter liegen im Fenster, nur reine Ziffernfenster zählen | 045, 048 |
| Ziffer direkt vor dem Kennzeichen (`1756.1234…`) | Fenster beginnt nicht an Token-Grenze | 047 |
| Zahl nach dem Kennzeichen (`… 97 2026`, `… 00 12`) | Treffer ohne die Folgezahl | 015, 038 |
| zwei AHV-Nummern hintereinander | zwei getrennte Treffer | 014 |
| Positionsliste `0 12 345 6789` | kein Telefon (R8) | 046 |

Verbleibende Risiken:

1. **Tabulator-getrennte Ziffernspalten.** Ein einzelner Tab verbindet. Eine Zeile `4111⇥1111⇥1111⇥1111` wird als Karte gemeldet. Zufallswahrscheinlichkeit bei gültigem Präfix etwa 1 zu 10 (Luhn), bei AHV-Struktur mit `756` am Token-Anfang 1 zu 10 (EAN-13). Bewertung: tragbar, weil Fehlalarm zu REDACT oder BLOCK führt und nicht zu Datenabfluss.
2. **Telefon ohne Prüfziffer.** Jede Folge `0xx` plus 7 Ziffern in Gruppen gilt als Telefonnummer. Folge: PSEUDONYMIZE einer harmlosen Zahl. Akzeptiert, weil die Aktion den Text nur gering verändert.
3. **Satzgrenzen.** Punkt plus Leerzeichen (Lauf 2) verbindet über Satzgrenzen (V20). Ein Ausschluss von `. ` würde die verbreitete Schreibweise `756. 1234. …` öffnen.
4. **Mehrfachmeldungen in Ziffernkolonnen.** In langen Zahlenreihen können mehrere zufällige gültige Fenster entstehen. R10 verhindert Überlappungen, nicht die Anzahl.

## 8. Laufzeitverhalten

1. Die Kettenbildung ist ein einziger Durchlauf über das Original ohne Rücksprünge: O(n).
2. Je Token-Start werden höchstens so viele Fenster geprüft, bis `MAX_SIG` (34) oder `MAX_SPAN` (72) überschritten ist. Der Aufwand ist O(n · 34), also linear mit fester Konstante.
3. Es wird kein regulärer Ausdruck mit Wiederholung über Trennerläufe verwendet. Katastrophales Backtracking ist damit ausgeschlossen. Wer die Regel als Regex umsetzt, muss eine Engine ohne Backtracking (RE2-Klasse) oder possessive Quantoren mit fester Obergrenze verwenden; das ist im Review zu prüfen.
4. Gemessen im Referenzprüfer mit Arbeitszähler auf der Worst-Case-Eingabe `1 1 1 …`: 18.2 Schritte je Codepoint bei 2'000 Zeichen, 18.5 bei 20'000 Zeichen. Der Zähler ist deterministisch und unabhängig von der Hardware.

## 9. Testvektoren

Datei `tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl`, 52 Zeilen, Format Charter §10.7 mit Zusatzfeld `technique`.

| Merkmal | Anzahl |
|---|---|
| positiv (`kind:positive`) | 30 |
| negativ (`kind:negative`, `expect: []`) | 12, davon 11 mit benachbarten Zahlen, die nicht verschmelzen dürfen |
| Grenzfall (`kind:boundary`) | 10 |
| Entitätstypen | CH_AHV, IBAN, CARD, PHONE (plus `CH_AHV_INVALID`, `IBAN_INVALID`) |
| Vektoren «muss erkannt werden» je Typ (verschiedene Trenner-Codepoints) | AHV 15 (12), IBAN 8 (7), Karte 5 (5), Telefon 6 (5) |

Synthetische Daten gemäss Charter §11:

- AHV: `756.1234.5678.97`, `756.9876.5432.17`, `756.0000.1111.28`, erfundene Folgen; Prüfziffern im Feld `note` je Vektor nachgerechnet.
- IBAN: Schweizer IBAN mit Institutsnummer `00000` (kein reales Institut), deutsche mit Bankleitzahl `12345678`, britische mit Bankcode `TEST`; MOD-97 je Vektor im `note`.
- Karten: nur öffentlich dokumentierte Testnummern (`4111 1111 1111 1111`, `5555 5555 5555 4444`, `4000 0566 5566 5556`, `3782 822463 10005`).
- Telefon: `+41 79 000 00 00`, `044 000 00 00`.
- Keine Schlüssel oder Tokens in diesem Paket; `text_parts` wird deshalb nicht benötigt.

Feld `tags` enthält zusätzlich `entity:<typ>`, `sep:U+XXXX` je verwendetem Trenner und `expect:muss | sperren | dokumentierte-grenze | keine-meldung`.

## 10. Referenzprüfer: Aufruf und Ergebnis

Der Prüfer bildet Ketten, wertet Fenster aus, rechnet Spannen zurück, vergleicht mit `expect`, rechnet für jede erwartete Spanne die Prüfziffer unabhängig nach (EAN-13, MOD-97, Luhn), prüft R11 (keine Trenner am Rand, kein angeschnittenes Token), die NFKC-Abgeschlossenheit der Trennermenge und den linearen Aufwand.

Aufruf im Repository-Wurzelverzeichnis (Python 3, ausgeführt am 15.12.2026):

```
python3 spikes/recognizers/evasion/trennzeichen-leerraum/reference.py
```

Tatsächliche Ausgabe, Exit-Code 0:

```
linearity: work per code point 18.2 (2k) / 18.5 (20k)
vectors: 52  boundary=10  negative=12  positive=30
entity tags: CARD, CH_AHV, IBAN, PHONE
techniques: 41
separators: 39  MAX_SEP_RUN=3  MAX_SPAN=72  MAX_SIG=34
RESULT: PASS
```

Der Prüfer ist Prototyp-Code. Übernahme in `packages/privacy` erst nach Gate 1 per Pull Request mit Review.

## 11. Änderungsvorschläge

1. **Änderungsvorschlag ÄV-TZ-01:** «Prüfe alternative Schreibweisen» (§03) für strukturierte Kennzeichen als die Regeln R1 bis R12 mit den Grenzwerten 3 / 72 / 34 konkretisieren. Begründung: PRV-057 hält den Umfang als offen fest; ohne Zahlen ist T02 nicht prüfbar.
2. **Änderungsvorschlag ÄV-TZ-02:** Heuristische Treffer (`*_INVALID`) auf der externen Route mindestens wie `uncertain: block` behandeln. Begründung: Ohne diese Festlegung ist die Erwartung «sperren» in V14 nicht durchsetzbar (GAP-RA-05).

## Offene Punkte

1. Aktion für heuristische Treffer festlegen (ÄV-TZ-02, GAP-RA-05); bis dahin ist «sperren» eine Annahme.
2. Komma, Semikolon und Doppelpunkt als Trenner: Umgehung bleibt offen (V16). Option: zweite Stufe, die Kommafolgen nur bei gültiger Prüfziffer und Standardgruppierung (4er bzw. AHV-Gruppen) meldet. Entscheid nach Messung der Fehlalarmrate im Goldset.
3. Telefonformat `+41 (0)79 …` und internationale Nummern ausserhalb CH gehören in den Telefon-Recognizer; Abstimmung mit dem Paket «contact».
4. Fehlalarmrate der Regel auf realistischen synthetischen Tabellen und Rechnungen messen (TSV, Beträge, Artikelnummern); bisher nur Einzelvektoren.
5. Verkettung der Offset-Abbildungen von Zero-Width-Entfernung, NFKC und dieser Regel im Normalizer festlegen (H3) und mit einem gemeinsamen Vektor testen.
