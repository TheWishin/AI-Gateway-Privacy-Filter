# Erkennungsregel: Deutsche Steuer-Identifikationsnummer (IdNr)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 (Datenklassen: CH_ID «andere behördliche Identifikatoren»; Detektion), §10 (T01, T02, Erkennungsbenchmark)

Rolle: Entwickler für regelbasierte Erkennung · Arbeitspaket `de-steuer-id` (Strom rec-eu)

Dateien dieses Pakets:

| Zweck | Pfad |
|---|---|
| Entwurf (dieses Dokument) | `docs/design/recognizers/eu/de-steuer-id.md` |
| Testvektoren (59 Zeilen JSON Lines) | `tests/fixtures/recognizers/eu/de-steuer-id.jsonl` |
| Referenzprüfer (nur Standardbibliothek) | `spikes/recognizers/eu/de-steuer-id/reference.py` |

## 1. Definition

Die steuerliche Identifikationsnummer (IdNr, umgangssprachlich «Steuer-ID») ist die dauerhafte, bundeseinheitliche Kennung natürlicher Personen gegenüber den deutschen Finanzbehörden nach § 139b AO. Eine natürliche Person erhält höchstens eine IdNr, jede IdNr wird nur einmal vergeben (§ 139b Abs. 1 AO).

Relevanz für Gateway AI: Schweizer KMU beschäftigen Grenzgängerinnen und Grenzgänger aus Deutschland und betreuen deutsche Kundschaft (Lohnausweise, Quellensteuer, Treuhandmandate). Die IdNr identifiziert eine Person eindeutig und lebenslang.

| Merkmal | Festlegung |
|---|---|
| Erkennungstyp | `DE_TAX_ID` (gültig), `DE_TAX_ID_INVALID` (heuristischer Treffer) |
| Datenklasse | CH_ID, «andere behördliche Identifikatoren» (Master v0.2 §03) |
| Standardaktion externe Route | BLOCK (Abschnitt 9) |
| Detektionsart | Muster plus Prüfziffer, Kontextwörter (Master v0.2 §03 Detektion) |

Quellen (abgerufen 14.12.2026):

- [Q1] § 139b AO, https://www.gesetze-im-internet.de/ao_1977/__139b.html (Abs. 1: eine IdNr je Person, einmalige Vergabe; Aufbau steht nicht im Gesetzestext).
- [Q1a] § 139a Abs. 1 AO, https://www.gesetze-im-internet.de/ao_1977/__139a.html (Ziffernfolge, «die nicht aus anderen Daten über die betroffene Person gebildet oder abgeleitet werden darf»; letzte Stelle ist eine Prüfziffer).
- [Q2] ELSTER, «Prüfung der Steuer- und Steueridentifikationsnummer sowie der Ordnungskriterien bei der Grundsteuer», Stand 16. November 2026, Bayerisches Landesamt für Steuern, https://download.elster.de/download/schnittstellen/Pruefung_der_Steuer_und_Steueridentifikatsnummer.pdf, Kapitel 2.2 (Aufbau, Prüfziffer-Algorithmus, Beispiele), Kapitel 3 und 4 (Steuernummer).
- Die Verordnung zur Vergabe steuerlicher Identifikationsnummern (StIdV, https://www.gesetze-im-internet.de/stidv/) war am 14.12.2026 nicht abrufbar (HTTP 503). Ihr Wortlaut ist in diesem Entwurf nicht ausgewertet.

## 2. Aufbau

Nach [Q2] Kapitel 2.2:

| Nr. | Regel | Quelle |
|---|---|---|
| A1 | Elf Ziffern; Stellen 1–10 Grundnummer, Stelle 11 Prüfziffer. | [Q2] |
| A2 | Keine führende 0. Ausnahme: Test-Identifikationsnummern der Finanzverwaltung (Beispiel in [Q2]: `02476291358`, TestID). | [Q2] |
| A3 | In den Stellen 1–10 kommt genau eine Ziffer doppelt oder dreifach vor; alle anderen Ziffern höchstens einmal. | [Q2] |
| A4 | Kommt eine Ziffer dreifach vor, stehen nicht alle drei an direkt aufeinanderfolgenden Stellen. Zwei davon dürfen nebeneinander stehen (belegt durch das Beispiel `65929970489` in [Q2]: Ziffer 9 an Stelle 3, 5 und 6). | [Q2], Auslegung durch Beispiel |
| A5 | Für einen Übergangszeitraum bis Anfang 2014 wurden keine IdNr mit führender 0, 1, 2 oder 3 vergeben; im Laufe des Jahres 2014 wurden die ersten mit führender 1, 2 oder 3 erteilt. Erste Ziffer 1–9 ist daher zulässig. | [Q2] |
| A6 | Die Nummer darf nicht aus anderen Daten über die Person gebildet oder abgeleitet werden (kein Geburtsdatum, kein Geschlecht). | [Q1a] |

Ziffernhäufigkeitsregel alt und neu:

| Variante | Regel | Status |
|---|---|---|
| alt | Genau eine Ziffer doppelt, genau eine Ziffer fehlt, acht Ziffern einmal. | UNVERIFIZIERT (Modellwissen); als Teilmenge von «neu» in [Q2] enthalten |
| neu (ab 2016) | Zusätzlich: genau eine Ziffer dreifach, zwei Ziffern fehlen, nicht drei gleiche nebeneinander. | Regel belegt in [Q2]; Jahr 2016 UNVERIFIZIERT (Modellwissen) |

Folgerung: Der Erkenner prüft die Vereinigung beider Varianten (A3 + A4). Weil «alt» eine Teilmenge von «neu» ist, ist kein Datum nötig.

Grenzfälle der Häufigkeitsregel (Stellen 1–10, alle im Referenzprüfer getestet):

| Stellen 1–10 | Befund | Ergebnis |
|---|---|---|
| `5197042876` | 7 doppelt | zulässig |
| `7549631088` | 8 doppelt, nebeneinander | zulässig |
| `8763208485` | 8 dreifach, verteilt | zulässig |
| `5769485510` | 5 dreifach, zwei nebeneinander | zulässig |
| `4777801235` | 7 dreifach nebeneinander | unzulässig |
| `4411235678` | 4 und 1 je doppelt | unzulässig |
| `3816429057` | alle zehn Ziffern verschieden | unzulässig |
| `7172737480` | 7 vierfach | unzulässig |

## 3. Formate und Schreibvarianten

| Variante | Beispiel (synthetisch) | Behandlung |
|---|---|---|
| zusammenhängend | `51970428762` | Kandidat |
| Gruppen 2-3-3-3 mit Leerzeichen (Darstellung auf Schreiben; Gruppierung UNVERIFIZIERT (Modellwissen)) | `24 813 500 975` | Kandidat |
| andere Gruppierung, Bindestrich, Punkt, Halbgeviertstrich, Geviertstrich, Minuszeichen U+2212, Tabulator | `15-072-368-299`, `57.036.472.898` | Kandidat |
| geschütztes oder schmales Leerzeichen | `84 072 136 390` (U+00A0) | NFKC → Leerzeichen, Kandidat |
| bis zwei Trennzeichen hintereinander | `51  970  428  762` | Kandidat |
| Vollbreite- oder andere Unicode-Dezimalziffern | `５９５７６３２１５８３` | Ziffernwert, Kandidat |
| unsichtbare Zeichen in der Nummer | `570​36472898` (U+200B), U+200E | entfernt in der Analyseansicht, Kandidat |
| direkt an Kontextwort oder Buchstaben geklebt | `Steuer-ID51970428762` | Kandidat nur mit IdNr-Kontext |
| Schrägstrich | `143/280/51734` | kein Kandidat (Steuernummer-Schreibweise) |

## 4. Prüfziffernverfahren ISO 7064 MOD 11,10

[Q2] veröffentlicht den Algorithmus als Quellcode mit den Konstanten n = 11 und m = 10. Das entspricht dem Hybridverfahren MOD 11,10 der Norm ISO/IEC 7064. Die Zuordnung zur Norm ist UNVERIFIZIERT (Modellwissen), weil der Normtext nicht frei zugänglich ist; massgeblich ist der Algorithmus aus [Q2].

Regeln (Stellen 1–10, Ziffer d):

1. Setze P = 10.
2. Für jede Ziffer d von links nach rechts:
   1. S = (d + P) mod 10.
   2. Ist S = 0, setze S = 10.
   3. P = (2 × S) mod 11.
3. Prüfziffer = 11 − P. Ergibt das 10, ist die Prüfziffer 0.
4. Die Nummer ist gültig, wenn die Prüfziffer der Stelle 11 entspricht.

Handrechnung für die synthetische Nummer `51970428762`:

| Stelle | d | S = (d + P) mod 10 (0 → 10) | P neu = 2S mod 11 |
|---|---|---|---|
| Start | | | 10 |
| 1 | 5 | (5 + 10) mod 10 = 5 | 10 mod 11 = 10 |
| 2 | 1 | (1 + 10) mod 10 = 1 | 2 |
| 3 | 9 | (9 + 2) mod 10 = 1 | 2 |
| 4 | 7 | (7 + 2) mod 10 = 9 | 18 mod 11 = 7 |
| 5 | 0 | (0 + 7) mod 10 = 7 | 14 mod 11 = 3 |
| 6 | 4 | (4 + 3) mod 10 = 7 | 3 |
| 7 | 2 | (2 + 3) mod 10 = 5 | 10 |
| 8 | 8 | (8 + 10) mod 10 = 8 | 16 mod 11 = 5 |
| 9 | 7 | (7 + 5) mod 10 = 2 | 4 |
| 10 | 6 | (6 + 4) mod 10 = 0 → 10 | 20 mod 11 = 9 |

Prüfziffer = 11 − 9 = 2. Stelle 11 ist 2: gültig.

Kontrolle mit dem veröffentlichten Beispiel `86095742719` aus [Q2]: Produktkette 5, 2, 4, 6, 2, 7, 2, 8, 10, 2; Prüfziffer 11 − 2 = 9, stimmt. Der Referenzprüfer rechnet alle fünf ITZ-Bund-Beispiele und die Test-IdNr aus [Q2] nach (Selbsttest); in den Vektoren kommen sie nicht vor.

Nachgerechnete Prüfziffern aller positiven Vektornummern (die Produktkette steht zusätzlich im Feld `note` jeder Vektorzeile; der Referenzprüfer rechnet sie unabhängig nach):

| Nummer | Struktur | Produktkette P nach Stelle 1–10 | 11 − P | Prüfziffer |
|---|---|---|---|---|
| 51970428762 | 7 doppelt | 10,2,2,7,3,3,10,5,4,9 | 2 | 2 |
| 24813500975 | 5 doppelt | 4,5,6,3,1,1,2,4,6,6 | 5 | 5 |
| 15072368299 | 2 doppelt | 2,3,6,6,5,5,2,9,2,2 | 9 | 9 |
| 50478953264 | 5 doppelt | 10,9,6,6,8,3,5,5,3,7 | 4 | 4 |
| 98047761359 | 7 doppelt | 7,10,9,6,6,6,4,10,6,2 | 9 | 9 |
| 27096914858 | 9 doppelt | 4,2,4,6,4,6,3,3,2,3 | 8 | 8 |
| 57036472898 | 7 doppelt | 10,3,6,7,6,9,1,6,8,3 | 8 | 8 |
| 62890476317 | 6 doppelt | 1,6,8,3,6,9,1,3,1,4 | 7 | 7 |
| 87632084855 | 8 dreifach | 5,4,9,4,1,2,9,6,8,6 | 5 | 5 |
| 59576321583 | 5 dreifach | 10,7,4,2,5,5,3,8,6,8 | 3 | 3 |
| 56820742328 | 2 dreifach | 10,1,7,7,3,9,6,5,5,3 | 8 | 8 |
| 41267853950 | 5 doppelt | 8,7,7,6,6,8,6,7,1,1 | 10 | 0 |
| 84072136390 | 3 doppelt | 5,7,3,9,2,6,7,6,7,1 | 10 | 0 |
| 57694855108 | 5 dreifach, zwei nebeneinander | 10,3,7,1,10,5,9,8,7,3 | 8 | 8 |
| 75496310884 | 8 doppelt, nebeneinander | 3,5,7,1,3,1,4,8,1,7 | 4 | 4 |

Eigenschaften (UNVERIFIZIERT (Modellwissen), für diese Basisnummer im Selbsttest bestätigt): Jede Einzelziffernänderung in Stelle 1–10 ändert die Prüfziffer. Vertauschungen benachbarter Ziffern werden überwiegend erkannt (Vektor 025).

Hinweis aus [Q2]: Bei fehlgeschlagener Prüfung darf die korrekte Prüfziffer nicht nach aussen gemeldet werden. Für Gateway AI gilt das ohnehin (keine Treffertexte in Fehlern, Logs oder Audit, Master v0.2 §04).

## 5. Normalisierung

1. Die Analyseansicht entsteht pro Codepoint des Originals; jedes erzeugte Zeichen kennt seinen Original-Index (Offset-Map, Master v0.2 §03 Detektion).
2. Unsichtbare Codepoints werden entfernt: U+034F sowie alle Zeichen der Unicode-Kategorie Cf (darunter U+00AD, U+180E, U+200B–U+200F, U+202A–U+202E, U+2060–U+2064, U+2066–U+2069, U+FEFF). Die vollständige Tabelle gehört dem Arbeitspaket «Zero-Width und unsichtbare Zeichen» (Strom evasion); dieser Erkenner übernimmt sie nach Abschluss.
3. Jedes Zeichen der Unicode-Kategorie Nd wird durch seinen ASCII-Ziffernwert ersetzt (Vollbreite, Arabisch-Indisch, Devanagari usw.).
4. Alle übrigen Zeichen: NFKC pro Codepoint, danach Kleinschreibung nur, wenn sie 1:1 bleibt.
5. Rückabbildung eines Spans: Start = Map[erstes Zeichen], Ende = Map[letztes Zeichen] + 1. Unsichtbare Zeichen innerhalb der Nummer liegen damit im Span und werden mit ersetzt.
6. Mapping-Fehler führen zur Sperre (Master v0.2 §03, Fail closed).

## 6. Erkennungsverfahren

Muster für Ziffernläufe in der Analyseansicht (Python-Syntax, `SEP` = Leerzeichen, Tabulator, Punkt, Bindestrich, U+2010–U+2014, U+2212):

```text
[0-9](?:[SEP]{1,2}[0-9]|[0-9])*
```

Laufzeit: Beide Alternativen beginnen mit disjunkten Zeichenklassen, es gibt keinen verschachtelten Quantor über überlappende Klassen. Bei einem Fehlschlag gibt die Engine höchstens eine Iteration zurück. Der Aufwand ist linear in der Textlänge. Die Gruppensuche in Regel 3 prüft je Startgruppe höchstens elf Gruppen und bleibt damit linear. Der Selbsttest prüft vier gegnerische Eingaben mit 60 000 bis 100 010 Zeichen, eine davon mit IdNr-Kontext (Schranke 2 s).

Regeln:

1. Finde jeden maximalen Ziffernlauf (Muster oben). Ohne IdNr-Kontext kein Kandidat, wenn direkt davor `+` steht (Telefonnummer mit Ländervorwahl) oder wenn direkt davor oder danach ein Buchstabe, eine Ziffer oder ein Unterstrich steht. Mit IdNr-Kontext gilt dieser Ausschluss nicht (sonst liesse sich `Steuer-ID51970428762` durchschleusen).
2. Der Lauf hat genau elf Ziffern → prüfe Aufbau (A1–A4) und Prüfziffer, entscheide nach Abschnitt 7.
3. Der Lauf hat eine andere Ziffernzahl → nur mit IdNr-Kontext (sonst wäre `0049 51970428762` ein Treffer): (a) jeder zusammenhängende Block mit genau elf Ziffern ist Kandidat und wird nach Abschnitt 7 entschieden; (b) aufeinanderfolgende Gruppen, die zusammen genau elf Ziffern ergeben, zählen nur, wenn Aufbau und Prüfziffer gültig sind (`24 813 500 975 13 Kinder`). Span = nur diese Ziffern samt inneren Trennzeichen.
4. Hat der Lauf 10 oder 12 Ziffern, liegt IdNr-Kontext vor und hat Regel 3 nichts gefunden → `DE_TAX_ID_INVALID` über den ganzen Lauf.
5. Kontextfenster: 48 Codepoints vor und 40 nach dem Ziffernlauf in der Analyseansicht. Ausschlussphrasen (Abschnitt 8) werden vorher auf der ganzen Analyseansicht durch gleich viele Leerzeichen ersetzt, damit der Fensterrand aus «USt-IdNr» kein «IdNr» macht (Vektor 057).
6. Span = erste bis letzte Ziffer einschliesslich innerer Trennzeichen, ohne Satzzeichen, Klammern und Kontextwörter.

## 7. Entscheidungstabelle

| Aufbau und Prüfziffer gültig | IdNr-Kontext | Konkurrenzkontext | Ergebnis | Konfidenz (Annahme) |
|---|---|---|---|---|
| ja | ja | beliebig | `DE_TAX_ID` | 0.95 |
| ja | nein | nein | `DE_TAX_ID` | 0.80 |
| ja | nein | ja | `DE_TAX_ID` | 0.60 |
| nein (Prüfziffer, Häufigkeit, führende 0, Länge 10/12) | ja | beliebig | `DE_TAX_ID_INVALID` | 0.50 |
| nein | nein | beliebig | kein Treffer | – |
| `+`, Buchstabe oder Ziffer direkt angrenzend | nein | beliebig | kein Kandidat | – |
| `+`, Buchstabe oder Ziffer direkt angrenzend | ja | beliebig | wie Zeilen 1 und 4 | 0.95 bzw. 0.50 |
| Block oder Gruppenfolge in längerem Lauf | nein | beliebig | kein Treffer | – |
| Gruppenfolge (mehrere Gruppen) in längerem Lauf, ungültig | ja | beliebig | kein Treffer (Länge 10/12: Regel 4) | – |

Begründung:

- Eine gültige Nummer wird nie wegen Konkurrenzkontext verworfen. Sonst liesse sich eine echte IdNr mit dem Wort «Bestellnummer» davor durchschleusen. Der Preis sind seltene Fehlsperren (Abschnitt 10).
- Prüfziffernfalsche Werte werden nach Master v0.2 §03 nicht freigegeben, sondern mit IdNr-Kontext als heuristischer Treffer gemeldet. Ohne Kontext würde jede elfstellige Zahl gesperrt. **Annahme:** «ähnlich aussehend» im Sinn von §03 setzt bei einer reinen Ziffernfolge einen IdNr-Kontext voraus.
- Führende 0 mit gültiger Prüfziffer hat die Form einer Test-IdNr [Q2]. Ohne Kontext ist das fast immer eine Telefonnummer, daher nur mit Kontext ein Treffer.

Abgrenzung elfstelliger Fehlalarm-Kandidaten:

| Kandidat | Typisches Bild | Unterscheidung | Kontextwörter | Ergebnis |
|---|---|---|---|---|
| Telefon DE national | `0151 23456789`, `030 1234567` | führende 0 | Tel, Telefon, Mobil, Handy, Fax, phone, téléphone, telefono | kein Treffer ohne IdNr-Kontext |
| Telefon international | `+49 …`, `0049 …`, `+41 44 …` | `+` davor bzw. Block in längerem Lauf | wie oben | kein Kandidat bzw. kein Treffer |
| Telefon CH ohne Plus | `41 44 000 00 00` | Aufbau meist ungültig (Ziffer 0 mehrfach) | wie oben | kein Treffer; falls zufällig gültig: `DE_TAX_ID` 0.60 |
| Steuernummer Bescheidformat | `143/280/51734`, `FF/BBB/UUUUP` | Schrägstrich | Steuernummer, St.-Nr., StNr, Steuer-Nr. | kein Kandidat |
| Steuernummer ELSTER-Format | `FFFF0BBBUUUUP` (13 Ziffern [Q2]) | Länge 13 | wie oben | kein Kandidat |
| Steuernummer ohne Trenner, elfstellig (z. B. Länderformat FFF/BBB/UUUUP ohne Schrägstriche) | `14328051734` | Aufbau oder Prüfziffer ungültig (in ca. 99.6 % der Zufallswerte, Abschnitt 10) | wie oben | kein Treffer; falls zufällig gültig: `DE_TAX_ID` 0.60 |
| Bestell-, Kunden-, Rechnungsnummer | `47110815421` | wie oben | Bestell-, Auftrag, Order, Rechnung, Invoice, Facture, Fattura, Kunden-, Customer, Client, Artikel | wie oben |
| USt-IdNr, W-IdNr | `DE` + 9 Ziffern | Buchstabenpräfix, Länge | USt-IdNr, Umsatzsteuer-Identifikationsnummer, VAT ID, TVA, partita IVA, Wirtschafts-Identifikationsnummer | Phrasen gelten nicht als IdNr-Kontext |
| AHV-Nummer | `756.9217.0769.85` | 13 Ziffern | AHV | kein Kandidat |

## 8. Kontextwörter

Abgleich auf der kleingeschriebenen Analyseansicht.

| Sprache | IdNr-Kontext (erhöht Konfidenz, ermöglicht heuristische Treffer) |
|---|---|
| DE | Steuer-ID, Steuer-IdNr, Steueridentifikationsnummer, Steuer-Identifikationsnummer, steuerliche Identifikationsnummer, Identifikationsnummer, IdNr, Id-Nr, Steuer-Ident |
| FR | numéro d'identification fiscale, identifiant fiscal, NIF |
| IT | codice di identificazione fiscale, numero di identificazione fiscale, identificativo fiscale, codice fiscale tedesco |
| EN | tax ID, tax identification number, taxpayer identification, TIN |

| Typ | Wörter |
|---|---|
| Ausschluss (vor der Suche entfernt) | USt-IdNr, USt-ID, Umsatzsteuer-Identifikationsnummer, VAT ID/No/Number, TVA, partita IVA, Wirtschafts-Identifikationsnummer, W-IdNr |
| Konkurrenz (senkt Konfidenz gültiger Treffer) | Tel, Telefon, Mobil, Handy, Natel, Fax, phone, téléphone, tél, telefono, cellulare, Bestell-, Auftrag, Order, Rechnung, Invoice, Facture, Fattura, Kunden-, Customer, Client, Cliente, Artikel, Article, Steuernummer, Steuer-Nr, St.-Nr., StNr, Aktenzeichen, Konto |

«Codice fiscale» allein ist der italienische Codice Fiscale (eigenes Arbeitspaket) und zählt nicht als IdNr-Kontext. «NIF» und «TIN» sind auch in anderen Ländern gebräuchlich; sie heben nur die Konfidenz, eine ungültige elfstellige Zahl wird dadurch heuristisch gemeldet (gewollt: lieber sperren).

## 9. Standard-Policy-Aktion

| Treffer | Klasse | Aktion externe Route | Grundlage |
|---|---|---|---|
| `DE_TAX_ID` | CH_ID | BLOCK | Master v0.2 §03 Datenklassen |
| `DE_TAX_ID_INVALID` | CH_ID, unsicher | BLOCK | §03 «nicht automatisch freigeben», Policy `uncertain: block`; gleiche Annahme wie A-03 in `docs/quality/testfaelle/t01-kategorien-de-en-fr.md` |

Schwellen (Policy-Beispiel §03: CH_AHV 0.35) liegen unter allen Konfidenzen dieses Erkenners; jeder Treffer sperrt. Kein Hash der IdNr als Ersatz (§03 Transformation). Audit nur Kategorienzählung, nie der Wert.

## 10. Fehlalarm-Risiken

| Risiko | Schätzung | Massnahme |
|---|---|---|
| Zufällige elfstellige Zahl (erste Ziffer 1–9) erfüllt Aufbau und Prüfziffer | Aufbau: ca. 1.6 % (doppelt) + ca. 2.2 % (dreifach, vor Abzug A4) der Zehnerfolgen; mal 1/10 Prüfziffer: etwa 0.3–0.4 % (eigene Rechnung, Annahme Gleichverteilung) | Treffer mit 0.80 bzw. 0.60; Fehlsperre wird in Kauf genommen |
| Elfstellige CH-Telefonnummer ohne `+` | wie oben | Konkurrenzkontext senkt nur Konfidenz |
| Steuernummer ohne Trenner | wie oben | eigener Erkenner `de-steuernummer` (offener Punkt) |
| «TIN»/«NIF» anderer Länder als Kontext | ungültige Werte werden heuristisch gesperrt | gewollt (fail closed) |

Eine Messung gegen den Erkennungsbenchmark (§10, ≥ 100 Treffer je kritischer Kategorie) steht aus.

## 11. Bekannte Grenzen

1. Mehr als zwei Trennzeichen hintereinander, Zeilenumbrüche oder andere Zeichen (Komma, Schrägstrich, Unterstrich) zwischen den Ziffern trennen den Lauf: nicht erkannt (Vektor 045 dokumentiert das).
2. Buchstabe direkt vor oder nach der Nummer ohne IdNr-Kontext (`Artikel A51970428762`): kein Kandidat (Vektor 056). Ein Unterstrich zwischen Kontextwort und Nummer (`Steuer-ID_51970428762`) verhindert die Wortgrenze des Kontextworts: nicht erkannt (Vektor 058).
3. Eine gültige Nummer ohne Kontext, die über Satzende und Leerzeichen mit einer Folgezahl zu einem längeren Lauf verschmilzt (`50478953264. 3 Exemplare`), wird nicht erkannt (Vektor 059). Kombinierende Zeichen in der Nummer (z. B. U+0301) trennen den Lauf; mit Kontext entsteht höchstens ein heuristischer Treffer.
4. Ausgeschriebene Ziffern («fünf eins neun …»), Homoglyphen aus Buchstaben (`O` statt `0`, `l` statt `1`) und Base64 werden nicht erkannt; Teil der Arbeitspakete im Strom evasion bzw. des lokalen Klassifizierers.
5. Ungültige Werte ohne IdNr-Kontext werden nicht gemeldet (Annahme Abschnitt 7).
6. Über Feld- oder Nachrichtengrenzen verteilte Nummern werden nicht zusammengesetzt.
7. Kontextfenster fest (48/40 Codepoints); ein weiter entfernter Kontext hilft nicht (Vektor 042).
8. Konfidenzwerte sind Startwerte, nicht kalibriert (§03 verlangt Kalibrierung pro Kategorie).
9. Alle Vektornummern sind zufällig erzeugt. Jede strukturell gültige Nummer kann theoretisch einer realen Person zugeteilt sein; das lässt sich ohne Behördenregister nicht ausschliessen (Annahme: unkritisch, da kein Bezug zu einer Person besteht).

## 12. Testvektoren

Datei `tests/fixtures/recognizers/eu/de-steuer-id.jsonl`, Charter-Format (`id`, `text`, `expect` mit `type`/`start`/`end` als halboffene Codepoint-Offsets, `tags`, `note`).

| Gruppe | Anzahl | Beispiele (Vektor-ID) |
|---|---|---|
| positiv | 30 | DE/FR/IT/EN-Kontext (001, 005, 006, 007), ohne Kontext (004), Prüfziffer 0 (011, 012), dreifach (008, 009), mehrere Treffer (017), Buchstabe davor mit Kontext (037), Gruppenfolge in längerem Lauf (054) |
| heuristisch (`DE_TAX_ID_INVALID`) | 9 | Prüfziffer falsch (019), dreifach nebeneinander (021), zwei Doppelte (022), alle verschieden (023), Vertauschung (025), führende 0 (026), Länge 10/12 (035, 036), Kontext danach (041) |
| negativ | 20 | Telefon `+`/`0049` (028, 029, 055), Steuernummer (030, 031), Bestellnummer (032), USt-IdNr (033, 034, Fensterrand 057), AHV (047), CH-Telefon (048), Buchstabe davor ohne Kontext (056), bekannte Grenzen (045, 058, 059) |
| Umgehung | in obigen enthalten | NBSP (012), Zero-Width (013), weiches Trennzeichen und Word Joiner (014), Vollbreite (015), Arabisch-Indisch (016), Halbgeviertstrich (043), Doppelleerzeichen (044), vorangestellte Ziffer (038), angeklebt (049), Plus mit Kontext (050), Minuszeichen (051), Tabulator (052), Links-rechts-Marke (053) |

Die Datei enthält 59 Zeilen; ein Vektor (017) hat zwei Erwartungen. Die Vektoren 049 bis 059 und die Änderung an 037 stammen aus der unabhängigen Prüfung.

## 13. Referenzprüfer

Aufruf (aus dem Repository-Wurzelverzeichnis, Python 3.13.18, nur Standardbibliothek):

```text
python3 spikes/recognizers/eu/de-steuer-id/reference.py tests/fixtures/recognizers/eu/de-steuer-id.jsonl
```

Tatsächliches Ergebnis am 15.12.2026 (nach der unabhängigen Prüfung erneut ausgeführt):

```text
vectors: 59, errors: 0
```

Exit-Code 0. Ohne Argument liest der Prüfer dieselbe Datei über den Standardpfad (gleiches Ergebnis).

Der Prüfer vergleicht Typ, Start und Ende jeder Erwartung exakt, rechnet bei jedem `DE_TAX_ID`-Span Prüfziffer und Aufbau unabhängig aus dem Originaltext nach, prüft eindeutige IDs und führt Selbsttests aus (fünf veröffentlichte Beispiele und Test-IdNr aus [Q2], Einzelziffernänderungen, Häufigkeitsregel, Laufzeit). Ein vom Referenzprüfer unabhängiges Skript des Prüfers hat alle Prüfziffern der Vektoren und die Beispiele aus [Q2] nachgerechnet; Ergebnis übereinstimmend. Er ist Wegwerfcode der Konzeptionsphase.

## 14. Auswirkungen auf das Backlog

- PRIV-01 (Recognizer): Erkenner `DE_TAX_ID` nach diesem Entwurf, abhängig von der gemeinsamen Normalisierung mit Offset-Map (Strom evasion).
- QA-01 (Holdout): IdNr als strukturierte Kategorie in den Erkennungsbenchmark aufnehmen.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Klassenname CH_ID für ausländische Kennungen | (a) CH_ID beibehalten, IdNr dort einordnen; (b) Änderungsvorschlag: Klasse in GOV_ID umbenennen | (b), Entscheid mit dem Policy-Katalog; Aktion bleibt BLOCK |
| OP-2 | Aktion für `DE_TAX_ID_INVALID` | (a) immer BLOCK; (b) Aktion der Kategorie | hier ohne Unterschied, da beide BLOCK; Entscheid zusammen mit OP-01 aus T01 |
| OP-3 | Steuernummer der Finanzämter als eigener Erkenner (Länderformate, Prüfverfahren aus [Q2] Kapitel 6) | (a) eigenes Arbeitspaket; (b) nur über Kontext | (a) |
| OP-4 | Wortlaut StIdV und Jahr der Dreifach-Regel (StIdV am 15.12.2026 erneut nicht erreichbar, Verbindungsabbruch) | Quelle erneut abrufen | vor Gate prüfen; ändert die Regel nicht |
| OP-6 | Gültige Nummer ohne Kontext in längerem Lauf (`… 50478953264. 3 Exemplare`) | (a) bekannte Grenze; (b) gültige Gruppenfolgen auch ohne Kontext mit Konfidenz 0.60 melden, Fehlalarme bei Telefonnummern messen | (b) im Benchmark prüfen |
| OP-5 | Konfidenzwerte kalibrieren, Fehlalarmrate messen | Benchmark §10 | nach Aufbau des Holdouts |
