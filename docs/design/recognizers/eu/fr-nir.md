# Erkennungstyp FR_NIR: Französische Sozialversicherungsnummer (NIR) mit Schlüssel 97

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Datenklassen (CH_ID «andere behördliche Identifikatoren», Default BLOCK), §03 Detektion (Regex plus Prüfziffer, heuristischer Treffer), §03 Fail closed; P03 Pflichtsprache FR

Rolle: Entwickler für regelbasierte Erkennung

## 1. Zweck und Dateien

Westschweizer KMU beschäftigen viele Grenzgängerinnen und Grenzgänger aus Frankreich. Deren NIR (numéro d'inscription au répertoire, umgangssprachlich «numéro de sécurité sociale» oder «numéro de sécu») steht in Lohnabrechnungen, Quellensteuer-Unterlagen und Korrespondenz. Der Rule Scanner muss sie vor dem Egress erkennen.

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/eu/fr-nir.md` | dieses Dokument |
| `tests/fixtures/recognizers/eu/fr-nir.jsonl` | 36 synthetische Vektoren |
| `spikes/recognizers/eu/fr-nir/reference.py` | Referenzprüfer (nur Standardbibliothek) |

Typen: `FR_NIR` (Schlüssel korrekt, Struktur plausibel) und `FR_NIR_SUSPECT` (heuristischer Treffer nach Master §03 «ungültige, aber ähnlich aussehende Werte nicht automatisch freigeben»).

## 2. Definition

Die NIR identifiziert eine in Frankreich registrierte Person. Sie besteht aus 13 Zeichen plus 2-stelligem Kontrollschlüssel (15 Zeichen). Das Departement kann für Korsika die Buchstaben `2A` oder `2B` enthalten; sonst nur Ziffern.

| Pos. | Länge | Feld | Wertebereich (siehe Abschnitt 3) |
|---|---|---|---|
| 1 | 1 | Geschlecht / Status | 1, 2, 3, 4, 7, 8 |
| 2–3 | 2 | Geburtsjahr (zwei letzte Ziffern) | 00–99 |
| 4–5 | 2 | Geburtsmonat | 01–13, 20–42, 50–99 |
| 6–7 | 2 | Departement | 01–99, 2A, 2B (nicht 00) |
| 8–10 | 3 | Gemeinde (INSEE-Code) bzw. Land | 001–999 |
| 11–13 | 3 | Ordnungsnummer | 001–999 |
| 14–15 | 2 | Kontrollschlüssel | 01–97 |

Übersee-Departemente belegen die Positionen 6–8 (970–989); die Gemeinde hat dann nur zwei Stellen (Pos. 9–10). Geburt im Ausland: Departement 99, Pos. 8–10 = Ländercode.

Quellen:
- INSEE, Definition «Numéro d'inscription au répertoire (NIR)»: https://www.insee.fr/fr/metadonnees/definition/c1409 (abgerufen 14.12.2026). Belegt: 13 Ziffern, Geschlecht (1), Jahr (2), Monat (2), Geburtsort (5), Ordnungsnummer (3), Kontrollschlüssel (2).
- Wikipedia FR, «Numéro de sécurité sociale en France»: https://fr.wikipedia.org/wiki/Num%C3%A9ro_de_s%C3%A9curit%C3%A9_sociale_en_France (abgerufen 14.12.2026). Sekundärquelle für Sonderwerte (Geschlecht 3/4/7/8, Monate 13, 20–42, 50+, Departemente 96–99, 970–989) und für die Ersetzung 2A → 19, 2B → 18.
- AMUE, Veille réglementaire 2023 (PDF): https://testamuehttps.amue.fr/fileadmin/amue/ressources-humaines/veille-reglementaire/2023/JANV/3.pdf (nur Suchtreffer-Auszug ausgewertet, 14.12.2026): Departement 01–96, 2A/2B für Korsika.

Eine amtliche Primärquelle (INSEE- oder CNAV-Spezifikation, Décret n° 82-103) mit den Sonderwerten und der Korsika-Ersetzung wurde in der Recherche nicht gefunden. Diese Details gelten deshalb als **UNVERIFIZIERT (Modellwissen)**, gestützt durch Sekundärquellen.

## 3. Wertebereiche (Plausibilitätsprüfung)

| Feld | Zulässig | Bedeutung | Beleg |
|---|---|---|---|
| Geschlecht | 1 | Mann | INSEE c1409 |
| | 2 | Frau | INSEE c1409 |
| | 3, 4 | Person in Registrierung (Ausland geboren) | Wikipedia FR, UNVERIFIZIERT |
| | 7, 8 | vorläufige Registrierung (numéro provisoire) | Wikipedia FR, UNVERIFIZIERT |
| | 0, 5, 6, 9 | unzulässig | – |
| Monat | 01–12 | Kalendermonat | INSEE c1409 |
| | 13 | Monat unbekannt | Wikipedia FR, UNVERIFIZIERT |
| | 20–30, 50–99 | fiktiver Monat (Personenstand ohne Monat) | Wikipedia FR, UNVERIFIZIERT |
| | 31–42 | pseudo-fiktiver Monat (31 = Januar … 42 = Dezember) | Wikipedia FR, UNVERIFIZIERT |
| | 00, 14–19, 43–49 | unzulässig | – |
| Departement | 01–95 | Metropole | Wikipedia FR, AMUE |
| | 2A, 2B | Korsika (Geburt ab 1.1.1976) | Wikipedia FR, AMUE |
| | 20 | Korsika vor 1976 (Altbestand) | UNVERIFIZIERT (Modellwissen), daher zugelassen |
| | 96 | Geburt ausserhalb der Metropole (Altbestand) | Wikipedia FR, UNVERIFIZIERT |
| | 97, 98 | Übersee (Pos. 6–8: 970–989) | Wikipedia FR, UNVERIFIZIERT |
| | 99 | Geburt im Ausland, Pos. 8–10 = Ländercode | Wikipedia FR |
| | 00 | unzulässig | – |
| Gemeinde / Land | 001–999 | 000 unzulässig | Wikipedia FR |
| Ordnungsnummer | 001–999 | 000 unzulässig | Wikipedia FR |
| Schlüssel | 01–97 | 00 und 98–99 nie berechenbar | Abschnitt 4 |

Annahme: Die Plausibilitätsprüfung ist bewusst grob (keine Liste der Gemeinde- oder Ländercodes, keine Prüfung der Übersee-Untercodes). Sie dient nur der Fehlalarmsenkung; der Schlüssel trägt die Hauptlast.

## 4. Prüfziffernverfahren (Schlüssel 97)

Regeln:

1. Bilde aus den ersten 13 Zeichen die Zahl N. Steht an Pos. 6–7 `2A`, ersetze durch `19`; steht dort `2B`, ersetze durch `18`. Die Ersetzung gilt nur an dieser Position und nur für die Rechnung.
2. Schlüssel = 97 − (N mod 97). Ergebnis liegt immer in 1–97; zweistellig mit führender Null geschrieben.

Nachgerechnete Beispiele (synthetisch):

| Wert (13 Zeichen) | N | ⌊N/97⌋ | 97 × ⌊N/97⌋ | N mod 97 | Schlüssel |
|---|---|---|---|---|---|
| 1 85 05 78 006 084 | 1850578006084 | 19078123774 | 1850578006078 | 6 | 97 − 6 = **91** |
| 2 92 11 **2A** 123 045 | 2921119123045 | 30114630134 | 2921119122998 | 47 | 97 − 47 = **50** |
| 1 70 03 **2B** 045 210 | 1700318045210 | 17529052012 | 1700318045164 | 46 | 97 − 46 = **51** |

Alle Schlüssel der positiven Vektoren wurden zweimal berechnet: vom Generator (eigene Funktion) und unabhängig davon vom Referenzprüfer. Der Schlüssel steht jeweils im Feld `note`.

## 5. Formate und Schreibvarianten

| Form | Beispiel (synthetisch) | Behandlung |
|---|---|---|
| gruppiert 1-2-2-2-3-3-2 mit Leerzeichen | `1 85 05 78 006 084 91` | erkannt |
| zusammengeschrieben (15) | `185057800608491` | erkannt |
| Schlüssel abgesetzt | `1850578006084 91` | erkannt |
| Punkte, Bindestriche, Schrägstrich, U+00A0, U+202F | `4.01.13.31.022.007.07` | erkannt |
| Halbgeviert- und andere Striche (U+2010–U+2015, U+2212) | `2–92–02–19–006–084–79` | auf `-` abgebildet, erkannt |
| ohne Schlüssel (13) | `1 85 05 78 006 084` | nur mit Kontext, `FR_NIR_SUSPECT` |
| Korsika in Kleinbuchstaben | `185112b06712335` | wie `2B` behandelt |
| Vollbreite-Ziffern, Zero-Width-Zeichen | – | über Analyseansicht erkannt |
| andere Gruppierungen (3-3-3-3-3, Ziffer für Ziffer) | `185 057 800 608 491` | nicht erkannt, siehe Abschnitt 11 |

## 6. Normalisierung

1. Analyseansicht je Codepoint: Zero-Width- und unsichtbare Zeichen (U+00AD, U+034F, U+180E, U+200B–U+200D, U+2060–U+2064, U+FEFF) entfernen; Strichvarianten auf `-`; sonst NFKC (Vollbreite → ASCII, U+00A0/U+202F → Leerzeichen).
2. Offset-Map: jeder Codepoint der Ansicht zeigt auf seinen Originalindex. Span im Original = `[map[start], map[end−1] + 1)`. Eingebettete Zero-Width-Zeichen liegen damit innerhalb des Spans und werden mit ersetzt.
3. Kanonischer Wert für Platzhalter-Konsistenz innerhalb einer Anfrage: Trennzeichen entfernt, Grossbuchstaben (`2b` → `2B`), 13er-Form ohne Schlüssel bleibt 13-stellig. Annahme: Die Konsistenzregel (gleiche Entität, gleicher Platzhalter) gilt bei BLOCK nur für Protokoll-Metadaten.
4. Die Ansicht dient nur der Analyse; transformiert wird das Original (Master §03 Detektion). Mappingfehler → BLOCK.

## 7. Erkennungsverfahren

Muster (auf der Analyseansicht, Python-`re`):

```
(?<![0-9A-Za-z])
([1-9]) S ([0-9]{2}) S ([0-9]{2}) S ([0-9]{2}|2[ABab]) S ([0-9]{3}) S ([0-9]{3})
(?: (?: S ([0-9]{2}) (?![0-9A-Za-z]) )            # 15er-Form
  | (?![0-9A-Za-z]) (?![ .\-/][0-9]) )             # 13er-Form
mit S = [ .\-/]?
```

Laufzeit: nur feste Zählquantoren und optionale Einzelzeichen, keine geschachtelten oder unbeschränkten Quantoren. Je Startposition höchstens 2⁷ Pfade über konstant viele Zeichen; Gesamtaufwand linear in der Textlänge. Gemessen (Abschnitt 12): 360 021 Zeichen gegnerische Eingabe in 0,071 s, 400 000 Ziffern in 0,077 s. Für die Produktimplementierung ist eine Engine ohne Backtracking (z. B. RE2) vorzuziehen; das Muster enthält keine Rückverweise und ist dafür geeignet. Die Lookarounds müssten dann durch explizite Randprüfungen ersetzt werden (Annahme).

Entscheidungsregeln:

| Nr. | Bedingung | Ergebnis |
|---|---|---|
| R1 | Kandidat am Wortrand: davor kein Buchstabe/keine Ziffer | sonst verworfen |
| R2 | Gruppen 1-2-2-2-3-3(-2) | Grundmuster |
| R3 | je Lücke höchstens ein Trennzeichen aus `[ .-/]`; gemischte Trenner zulässig | – |
| R4 | 15er-Form: nach dem Schlüssel kein Buchstabe/keine Ziffer; ein Leerzeichen gefolgt von Ziffer ist zulässig | – |
| R5 | 13er-Form: danach weder Buchstabe/Ziffer noch Trenner plus Ziffer | sonst verworfen |
| R6 | Plausibilität nach Abschnitt 3 | `ok_struct` |
| R7 | Schlüssel korrekt und `ok_struct` | `FR_NIR`, unabhängig vom Kontext |
| R8 | 15er-Form, Schlüssel falsch oder Struktur unplausibel | mit Kontext `FR_NIR_SUSPECT`, sonst kein Treffer |
| R9 | 13er-Form und `ok_struct` | mit Kontext `FR_NIR_SUSPECT`, sonst kein Treffer |
| R10 | Kontext: Kontextwort in den 60 Codepoints vor dem Kandidaten (Ansicht, casefold, Akzente entfernt) | – |
| R11 | Überlappung mit anderen Erkennern | Master §03: stärkste Aktion, dann längster Span |
| R12 | Kandidat über Mappinggrenze nicht eindeutig zuordenbar | BLOCK der Anfrage (fail closed) |

Begründung R7 ohne Kontext: Zufällige 15-stellige Zahlen bestehen den Schlüssel mit Wahrscheinlichkeit 1/97 und die Plausibilität mit grob 0,6 × 0,7 ≈ 0,4; erwartete Fehlalarmquote also rund 0,4 % aller freien 15er-Ziffernfolgen. Bei Default BLOCK ist ein Fehlalarm störend, aber sicherheitsneutral; eine verpasste NIR ist ein Egress-Leck.

## 8. Kontextwörter

| Sprache | Wörter (Vergleich nach casefold und Akzententfernung) |
|---|---|
| FR | numéro de sécurité sociale, n° / no de sécurité sociale, sécurité sociale, numéro de sécu, numéro sécu, n° sécu, n° SS, matricule sécu, numéro d'inscription au répertoire, numéro d'immatriculation, carte Vitale, numéro INSEE, n° INSEE; Einzelwörter NIR, NSS, sécu |
| DE | Sozialversicherungsnummer, Versicherungsnummer, SV-Nummer, SV-Nr, französische Sozialversicherung, NIR-Nummer; Einzelwort NIR |
| IT | numero di sicurezza sociale, numero di previdenza sociale, previdenza sociale francese, codice NIR |
| EN | social security number, French social security, INSEE number, SSN |

Einzelwörter (NIR, NSS, sécu) nur als ganzes Wort, damit z. B. «nirgends» nicht zählt.

## 9. Fehlalarm-Risiken

| Quelle | Beispiel | Massnahme |
|---|---|---|
| EAN-13-Strichcodes, Artikelnummern | `1850578006084` | 13er-Form nur mit Kontext (R9) |
| 15-stellige Auftrags-/Referenznummern | `185057800608492` | Schlüssel + Plausibilität; ohne Kontext nur gültige Werte (R7/R8) |
| Schweizer AHV-Nummer kompakt (13 Ziffern, beginnt mit 7) | `7561234567897` | ohne NIR-Kontext kein Treffer; mit «Versicherungsnummer» möglicher Doppeltreffer → R11, beide BLOCK |
| Kartennummern (16), IBAN-Teile | `1850578006084915` | Zifferngrenzen R1/R4 |
| Telefonnummern FR | `01 23 45 67 89` | Gruppenlängen passen nicht |
| Beträge mit Tausender-Leerzeichen | `1 850 578,00` | Gruppenlängen passen nicht |
| Kontextwort «Versicherungsnummer» gilt auch für DE-SVNR | – | DE-SVNR enthält einen Buchstaben an Pos. 9, keine Kollision |

## 10. Standard-Policy-Aktion

| Typ | Datenklasse | Default externe Route | Begründung |
|---|---|---|---|
| `FR_NIR` | CH_ID (behördlicher Identifikator) | BLOCK | Master v0.2 §03 Datenklassen |
| `FR_NIR_SUSPECT` | CH_ID | BLOCK | §03 «ungültige, aber ähnlich aussehende Werte nicht automatisch freigeben»; Policy `uncertain: block` |

Änderungsvorschlag: Die Klasse heisst in §03 `CH_ID`, umfasst aber ausdrücklich «andere behördliche Identifikatoren». Für EU-Kennungen wird ein neutraler Klassenname (z. B. `GOV_ID`) mit Untertyp `FR_NIR` vorgeschlagen; Entscheid gehört in ein ADR. Bis dahin: Einordnung unter `CH_ID`, Untertyp `FR_NIR`.

Hinweis: Die NIR enthält Geschlecht, Geburtsjahr, -monat und -ort. Auch ein Teilwert ist personenbezogen. Eine REDACT-Lockerung durch Mandanten ist durch das Plattform-Minimum ausgeschlossen (§03 Policy-Format). Rechtliche Einordnung: technischer Entwurf, rechtliche Prüfung erforderlich.

## 11. Bekannte Grenzen

1. Andere Gruppierungen (3-3-3-3-3, Ziffer für Ziffer mit Leerzeichen, mehrere Trenner pro Lücke) werden nicht erkannt; Abdeckung über das Arbeitspaket «Trennzeichen und Leerraum» (evasion) vorgesehen.
2. NIR in Wörtern ausgeschrieben, in Bildern, in Base64 oder über mehrere Nachrichten verteilt: nicht erkannt (Base64 nach §03 eigener Prüfpfad).
3. 13er-Form gefolgt von Trenner plus Ziffer (z. B. `… 084 367`) ergibt keinen Treffer (Vektor 034). Mit Kontext wäre ein Suspect-Treffer sicherer; offen.
4. Die Plausibilitätsprüfung kennt keine Gemeinde- und Ländercode-Listen und keine Sonderfälle der Übersee-Kollektivitäten (975, 977, 978, 986–988).
5. NIA (numéro d'identification d'attente) und Ersatznummern der Krankenkassen sind nicht spezifiziert; Format UNVERIFIZIERT.
6. Gültiger Schlüssel ohne Kontext erzeugt rund 0,4 % Fehlalarme auf freien 15er-Ziffernfolgen (Schätzung, nicht gemessen).
7. Sonderwerte und Korsika-Ersetzung nur über Sekundärquellen belegt (Abschnitt 2).

## 12. Testvektoren und Referenzprüfer

Vektoren: 36 Zeilen, `kind:positive` 15, `kind:heuristic` 4, `kind:negative` 9, `kind:edge` 5, `kind:evasion` 3. Abgedeckt: gruppiert, zusammengeschrieben, Schlüssel abgesetzt, 13er-Form mit und ohne Kontext, 2A/2B (auch klein), Übersee 971, Ausland 99, Monate 13/20/33/62, Geschlecht 3/4/7/8, Trenner Leerzeichen/Punkt/Bindestrich/U+00A0/U+2013/gemischt, Zero-Width, Vollbreite, zwei Treffer im Fliesstext, Wortgrenzen, falscher Schlüssel, unzulässige Geschlechtsziffer, Monat 15, Departement 00, 16 Ziffern, AHV, Telefonnummer, Betrag. Alle Daten synthetisch; die AHV-Nummer ist die öffentlich verbreitete Beispielnummer mit korrekter Prüfziffer.

Aufruf (Repo-Wurzel `/home/user/ai-gateway-privacy-filter`):

```
python3 spikes/recognizers/eu/fr-nir/reference.py
```

Tatsächliches Ergebnis am 15.12.2026 (Python 3, Standardbibliothek):

```
vectors=36 failures=0
```

Exit-Code 0. Selbsttests im Prüfer: drei Rechenbeispiele aus Abschnitt 4, Schlüssel nie 0, 2A-Ersetzung nur an Pos. 6–7, Laufzeit gegnerischer Eingabe unter 5 s. Zusätzliche Laufzeitmessung: 360 021 Zeichen (`"1 85 05 78 006 08 "` × 20 000 plus gültiger Wert) 0,071 s; 400 000 × `1` 0,077 s.

## 13. Offene Punkte

1. Amtliche Primärquelle (INSEE/CNAV, Décret n° 82-103) für Sonderwerte und Korsika-Ersetzung beschaffen. Empfehlung: vor Gate 2 durch Privacy Engineer; bis dahin Plausibilität grosszügig lassen (Abweisung nur bei klar unzulässigen Werten).
2. Klassenname für EU-Kennungen (`CH_ID` vs. `GOV_ID`): Optionen a) `CH_ID` beibehalten, b) `GOV_ID` mit Untertypen. Empfehlung b) per ADR.
3. Grenzfall 13er-Form gefolgt von Trenner plus Ziffer (Abschnitt 11 Nr. 3): Option a) so lassen, b) mit Kontext als Suspect melden. Empfehlung b) nach Messung im Goldset.
4. Fehlalarmquote von R7 ohne Kontext auf einem synthetischen Korpus messen (Richtwert unter 1 %).
5. NIA-Format und Übersee-Sonderfälle klären oder als Grenze in die Kundendokumentation aufnehmen.
