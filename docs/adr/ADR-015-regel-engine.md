# ADR-015: Regel-Engine, Laufzeitsicherheit der Muster und Normalisierung mit Offset-Abbildung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle 2 und 4, §03 Detektion, §03 Fail closed, §04 Risiko DoS/Kosten, §10 T02; Charter §13 (Demo D1); PRV-055 bis PRV-063, PRV-072; INV-02, INV-03, INV-14, INV-15, INV-36; ST-RULE-01 bis ST-RULE-16

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | 15.12.2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | PRIV-01 (Regelteil), Stories ST-RULE-01 bis ST-RULE-16 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-009 (Fundstellen des Klassifikators), ADR-013 (Platzhalter), ADR-014 (Toolchain, Kern als Bibliothek), ADR-003 (lokale Inferenz) |

Nummer: `docs/architecture/architekturvalidierung.md` Abschnitt 11 führt unter ADR-015 «Modulgrenzen und ihre Durchsetzung». Dieser ADR folgt der Nummernvergabe des Teilbereichs; die endgültige Nummer vergibt der Integrator.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt |
| Beteiligte Fachrollen | Security Engineer, Privacy Engineer, QA/Test Engineer, Performance/Capacity Engineer |
| Annahme durch | Chefarchitekt/PO; kein Punkt ist dem Owner LeLu KLG vorbehalten |

## Kontext

Im Demo D1 trägt die deterministische Regel-Engine die Haupterkennung: E-Mail, Telefon CH und international, IBAN mit MOD-97, AHV-Nummer mit Prüfziffer, Kartennummer mit Luhn, Schlüssel- und Tokenformate, IP-Adressen, Vertraulichkeitsmarker und eigene Begriffe der Richtlinie (Charter §13). Der lokale Klassifikator ist optional; ohne ihn ist die Regel-Engine die einzige inhaltliche Prüfung neben der gekennzeichneten Namensheuristik.

Die Spezifikation verlangt: kontrollierte Normalisierung mit NFKC als separater Analyseansicht und Offset-Mapping, Erkennung von Zero-Width-Zeichen, Transformation des Originals anhand validierter Spans, Sperre bei Mappingfehler (Master v0.2 §03 Detektion, §03 Fail closed «Offsetfehler»); Regex plus Prüfziffern; deterministische Auflösung überlappender Treffer nach «stärkste Aktion, dann längster Span, stabiler Tie-Breaker»; Zeit- und Grössenlimits gegen DoS (§04). INV-36 fordert ein Zeitbudget für den Rule Scanner, RISK-ARCH-06, RISK-SCL-12 und T-SEC-22 nennen Regex mit katastrophalem Laufzeitverhalten (ReDoS).

Vier Teilfragen: (1) Wie laufen Muster laufzeitsicher? (2) Wie entstehen Analyseansicht und Offset-Abbildung? (3) Wie werden Überlappungen aufgelöst? (4) Wie werden eigene Begriffe der Richtlinie sicher zu Mustern?

Annahmen:

- ANNAHME A1: Textfelder sind gültiges Unicode; einzelne Surrogate lehnt das Eingabeschema ab (INV-37).
- ANNAHME A2: Laufzeit Python ab 3.12 (Charter H1). Alle Messungen dieses ADR stammen aus Python 3.13.18; 3.12 ist nicht gemessen.
- ANNAHME A3: Die Aktion je Typ kommt aus der Policy-Momentaufnahme; bis POL-01 gelten die Standardwerte aus Master v0.2 §03 Datenklassen.
- ANNAHME A4: Typnamen `PHONE`, `CARD`, `IP_ADDRESS` wie in `docs/backlog/stories/epic-02-erkennung-regeln.md` Konvention 6; `IP_ADDRESS` ist neu und braucht eine Klassenzuordnung im Policy-Feinkonzept.

Presidio ist laut Master v0.2 §02 eine optionale Ergänzung und nicht Gegenstand dieses ADR.

## Entscheidungstreiber

1. Fail closed und INV-03: Kein Fehlerpfad und kein Klassifikatorresultat schwächt einen Regeltreffer.
2. Beschränkte Laufzeit je Anfrage, unabhängig vom Inhalt (ReDoS, INV-36).
3. Exakte Original-Offsets: Die Transformation ersetzt nie falsche Zeichen (T02).
4. Lieferbar für D1 am 15.12.2026: keine neue native Abhängigkeit, prüfbar im Review.
5. Determinismus (QA-112) und Testbarkeit.
6. Weg zum MVP offen: kundeneigene Muster, On-Premises ohne Zusatzdienst (ADR-008).
7. Lizenz und Lieferkette (INV-39).

## Optionen

### Teilfrage 1: Ausführung der Muster

**Option A: Python `re` mit Mustervorgaben.** Standardbibliothek, geschlossener Musterkatalog, beschränkte Quantoren, atomare Gruppen und possessive Quantoren (ab Python 3.11 [Q4]), Linter und Linearitätstest als CI-Gate, Längenlimits, kooperative Frist. `re` kennt keinen Timeout-Parameter [Q4]; ein einzelner Aufruf ist nur über das Signal im Hauptthread abbrechbar (Messung unten). Keine zusätzliche Abhängigkeit.

**Option B: RE2 über `google-re2`.** Version 1.1.20261208 vom 08.12.2026, Lizenzklassifikator BSD, `requires_python ~=3.11`, Wheels für CPython 3.12 und 3.13 vorhanden [Q1]. RE2 garantiert eine in der Eingabelänge lineare Laufzeit [Q2]. Keine Rückverweise und kein Lookaround; `\Z` muss als `\z` geschrieben werden; ein Quellbau braucht `libre2-dev` und `pybind11` [Q1]. Folge: native Erweiterung im Lockfile, Wheel-Verfügbarkeit je Zielplattform, SBOM- und Lizenzeintrag. Ob die Treffer-Offsets bei `str` Codepoints sind und ob der Aufruf den Interpreter-Lock freigibt: UNVERIFIZIERT (Modellwissen).

**Option C: `regex` mit Timeout.** Version 2026.12.10, Lizenzangabe `Apache-2.0 AND CNRI-Python`, `requires_python >=3.11` [Q3]. Timeout je Aufruf, atomare Gruppen, possessive Quantoren, Freigabe des Interpreter-Locks bei unveränderlichen Zeichenketten [Q3]. Weiterhin eine Backtracking-Engine: Der Timeout begrenzt die Dauer, verhindert aber kein überlineares Verhalten. Folge: native Erweiterung, zweite Regex-Semantik neben `re`.

**Option D: Eigener Scanner ohne Regex.** Handgeschriebene Zustandsautomaten je Erkenner, linear durch Konstruktion, keine Abhängigkeit. Hoher Aufwand für neun Erkennerarten, grössere Fehler- und Reviewfläche, nicht bis D1 lieferbar.

### Teilfragen 2 bis 4

| Teilfrage | Gewählt | Verworfen und warum |
|---|---|---|
| 2 Normalisierung | (N-a) NFKC je Segment mit Segmenttabelle Original ↔ Ansicht | (N-b) NFKC über den ganzen Text und nachträgliche Ausrichtung per Textvergleich: heuristisch, nicht beweisbar. (N-c) keine Ansicht, Muster mit allen Unicode-Varianten direkt auf dem Original: Musterexplosion, Zero-Width-Zeichen in jedem Zwischenraum, ReDoS-Risiko |
| 3 Überlappung | (U-a) Vereinigung des Clusters unter dem Gewinner | (U-b) nur Gewinnerspan: überstehender Teil des Unterlegenen bliebe ungeschützt. (U-c) Sperre bei jeder Überlappung: Name in E-Mail-Adresse sperrt dauernd |
| 4 Begriffe | (B-a) nur wörtliche Begriffe, maskiert | (B-b) Kundenregex mit Linter: Linter deckt nicht jede Mehrdeutigkeit, Fehler trifft alle Anfragen des Mandanten. (B-c) Kundenregex nur über Option B: Kandidat für den MVP (Offene Punkte). (B-d) Aho-Corasick über `pyahocorasick` 2.3.1 (Lizenzangabe «BSD-3-Clause and Public-Domain» [Q5]): bei gemessenen 0.9 ms je 64 KiB nicht nötig |

## Trade-offs

| Kriterium | A: `re` + Vorgaben | B: RE2 | C: `regex` + Timeout | D: eigener Scanner |
|---|---|---|---|---|
| Sicherheit und Invarianten | linear nur bei eingehaltenen Vorgaben; Nachweis durch Linter und Test | linear durch Engine | Dauer begrenzt, Sperre bei Timeout | linear durch Konstruktion |
| Datenschutz | gleich (alles lokal, kein Netz) | gleich | gleich | gleich |
| Aufwand und Komplexität | gering; Linter im Prototyp rund 55 Zeilen | mittel; Syntaxunterschiede, Offset-Test | gering bis mittel | hoch |
| Betrieb (SaaS und On-Prem) | keine Abhängigkeit, offline | native Wheels je Plattform | native Wheels je Plattform | keine Abhängigkeit |
| Umkehrbarkeit | hoch; Katalog ist auf B portierbar, wenn er ohne Lookaround auskommt | mittel | mittel | gering |
| Lizenz und Lieferkette | keine neue Komponente | BSD, C++-Bibliothek im Image | Apache-2.0 und CNRI-Python | keine |
| Kundeneigene Muster | ungeeignet | geeignet | bedingt | ungeeignet |

A gewinnt bei Aufwand, Lieferkette und Lieferbarkeit; ihr Risiko ist ein unbemerkt mehrdeutiges Muster. B ist die einzige Option, die fremde Muster sicher ausführt. C verschiebt das Problem vom Muster auf die Verfügbarkeit. D ist für D1 zu teuer.

## Entscheid

**Option A** für Demo D1 und den Katalog des MVP, mit den Regeln E1 bis E6. Option B ist vorgemerkt für kundeneigene Muster, die es im D1 nicht gibt. Begründung: Der Katalog ist klein, vom Team geschrieben und reviewt; mit den Vorgaben M2 bis M4 und dem Linearitätstest M9 ist sein Laufzeitverhalten prüfbar, ohne eine native Abhängigkeit vor der Demo einzuführen.

### E1 Mustervorgaben

1. **M1 Katalog.** Muster stammen nur aus einem versionierten Katalog in `packages/privacy` (je Muster: ID, Typ, Version, Ausdruck, maximale Trefferlänge, Prüffunktion, Testvektoren). Keine Muster aus Datenbank, Policy oder Anfrage. Änderung nur per Pull Request mit Security-Review (Review-Check C-03).
2. **M2 Beschränkte Wiederholung.** Jeder Quantor ist `{m,n}` mit n ≤ 512. `*`, `+` und `{m,}` sind verboten. PEM-Blöcke werden über `str.find` auf feste Kopf- und Fusszeilen gefunden, ohne Regex über den Blockinhalt.
3. **M3 Verschachtelung.** Eine variable Wiederholung innerhalb einer Wiederholung ist nur zulässig, wenn ihr ein Pflichtelement mit disjunkter Zeichenmenge folgt, etwa `(?:S?[0-9]{4}){2}` oder `(?:\.K{1,63}){1,8}`; sonst possessiv oder verboten.
4. **M4 Konstrukte.** Keine Rückverweise, keine bedingten Gruppen. Lookaround nur als Grenzwächter mit genau einem Zeichen oder einer Zeichenklasse, etwa `(?<![0-9])`.
5. **M5 Zeichenklassen.** Ziffern als `[0-9]` (nach N6), Buchstaben als explizite Klassen. Kein `re.IGNORECASE` mit ASCII-Klassen im Katalog: `[a-z]` trifft damit vier zusätzliche Nicht-ASCII-Buchstaben [Q4].
6. **M6 Form und Prüfung getrennt.** Das Muster findet nur die Form. EAN-13 (AHV), MOD-97 mit Längentabelle je Land (IBAN), Luhn (Karte), IP-Validierung über `ipaddress` der Standardbibliothek und Entropie laufen als Python-Funktion über den Ausschnitt. Ergebnis `checksum_valid` oder `heuristic`; eine falsche Prüfziffer verwirft nie (ST-RULE-11). Schlüsselformate: bekanntes Präfix plus Rumpf mit beschränkter Länge und Zeichenklasse, in Dokumenten nur als `<präfix>…` dargestellt; die Präfixliste ist eine versionierte Datendatei ohne Beispielschlüssel (ST-RULE-09). Telefon im D1 mit eigenen Regeln für CH und die Form mit `+`/`00`; `phonenumbers` (laut `tech-stack-und-lizenzen.md` 9.0.45, Apache-2.0) bleibt Option nach epic-02 O-4.
7. **M7 Geltungsbereich.** Muster laufen je Feld auf der Analyseansicht, nie über verkettete Felder. Kandidaten mehrerer Muster werden erst in E3 aufgelöst.
8. **M8 Linter (CI-Gate).** Prüft M2 bis M5 am Syntaxbaum von `re._parser`. Das ist eine interne API; deshalb gepinnte Python-Version und ein eigener Test des Linters mit Negativmustern.
9. **M9 Linearitätstest (CI-Gate).** Je Muster adversariale Eingaben aus seinen Fast-Treffer-Alphabeten: Laufzeit(64 KiB) / Laufzeit(16 KiB) ≤ 6 und absolut ≤ 20 ms je Muster auf dem CI-Runner (Startwert, ANNAHME).
10. **M10 Kooperative Frist.** Nach jedem Paar (Muster, Feld) prüft der Scanner die verbrauchte Zeit gegen die Frist der Regelstufe (E5). Überschreitung bricht ohne Teilergebnis ab und sperrt. Einen einzelnen `re`-Aufruf unterbricht die Frist nicht; diese Schranke liefern M2 bis M4 und M9.
11. **M11 Kompilieren.** Katalog beim Start, Begriffe bei Validierung und Aktivierung der Policy; Cache je Policy-Digest im Arbeitsspeicher, nie je Anfrage.
12. **M12 Keine Inhalte nach aussen.** Fehler, Logs und Metriken des Scanners enthalten Code, Muster-ID, Feldindex und Zähler. Nie Ausschnitt, Offsets, Trefferlänge, Hash oder ein Muster mit Kundenbegriffen.

### E2 Normalisierung und Offset-Abbildung

1. **N1 Einheit und Offsets.** Jedes texttragende Feld einzeln, auch Verlauf und Rolle `assistant`. Offsets sind Unicode-Codepoints (Python-`str`-Indizes), halboffen `[start, end)`, bezogen auf das Original des Felds. UTF-16- oder Byte-Offsets gibt es intern nicht.
2. **N2 Unsichtbare Zeichen.** Klassen nach dem Referenzprüfer `spikes/recognizers/evasion/zero-width-unsichtbare-zeichen/reference.py`: `remove` (unter anderem U+00AD, U+200B bis U+200D, U+2060 bis U+2064, U+FEFF, ein einzelner Variantenselektor) entfällt in der Ansicht und erhöht `zero_width_count`; `report` (Leerzeichen-Doppelgänger wie U+3164) wird 1:1 zu U+0020; `block` (U+2065, U+206A bis U+206F, U+FFF0 bis U+FFFB, Tag-Zeichen ausserhalb zugelassener Flaggenfolgen, Variantenselektoren, die versteckte Bytes tragen können, unbekannte Zeichen der Kategorie Cf) sperrt. Bidi-Steuerzeichen im D1 wie `remove` mit Zähler (ANNAHME bis zum Feinkonzept Bidi). Umsetzung im D1 (`gw_privacy.normalize`, `gw_privacy.rules`, Namensheuristik):
   - **Trennzeichen (`report`).** Steuerzeichen ausser Tabulator, Zeilenvorschub und Wagenrücklauf sowie die Hangul-Füllzeichen, in zwei Arten. Unsichtbare Trennzeichen (U+0000 bis U+0008, U+000E bis U+001B, U+007F bis U+0084, U+0086 bis U+009F, U+115F, U+1160, U+3164, U+FFA0) entfernt die Ansicht. Trennzeichen mit Leerraum (U+000B, U+000C, U+001C bis U+001F, NEL U+0085) behält die Ansicht wie vor dieser Erweiterung als Zeilen- oder Feldgrenze. Ein Trennzeichen kann für nichts stehen (in einem Wort oder Wert versteckt), für ein Leerzeichen (ein Schlüsselwort an seinen Wert geklebt) oder für einen Zeilenumbruch. Der Text sagt nicht, welche Rolle gemeint ist, und jede Stelle kann eine andere spielen, auch zwei gleiche Zeichen im selben Feld. Der Scanner liest ein Feld mit Trennzeichen deshalb in mehreren Lesarten mit gleicher Länge und gleichen Offsets (`gw_privacy.normalize._readings`): den Text selbst; alle Stellen verbunden; alle als Leerzeichen; nach Schreibung (verbunden, wo Buchstaben oder Ziffern ohne Wechsel von klein zu gross aufeinandertreffen, sonst getrennt); dazu acht periodische Muster, die für je drei aufeinanderfolgende Stellen zwischen Buchstaben oder Ziffern jede Kombination von verbunden und getrennt einmal lesen, unabhängig von der Schreibung («Pass» U+000B «Wort lautet» U+000B «sommer2026!»). Die periodischen Muster gibt es nur, wenn die Zeilen um diese Stellen zusammen höchstens 16 KiB umfassen (`PERIODIC_BUDGET`). Eine weitere Lesart wird nur um die Stellen gescannt, die sie ändert (die betroffenen Zeilen mit Kontext); eine Lesart, die nur Zeilengrenzen entfernt, nur mit den Erkennern für Secrets, Marker und Listenbegriffe. Die verbundene, die Leerzeichen- und die Lesart nach Schreibung scannt der Scanner immer. Die periodischen Muster gibt es zudem nur, wenn ihre Ausschnitte zusammen mit denen der übrigen Lesarten höchstens dreimal 64 KiB umfassen (`SCAN_BUDGET`). Reicht ein Treffer an den Rand eines Ausschnitts, scannt der Scanner die Lesart ganz neu, eine periodische aber nur, soweit das Budget noch reicht; sonst zählen die Treffer ihrer Ausschnitte, auch ein am Rand abgeschnittener. So bleibt der Aufwand je Feld begrenzt, gleich wie die Trennzeichen verteilt sind.
   - **Vereinigung der Lesarten.** Die Treffer des Texts selbst bleiben immer erhalten; das Ergebnis ist also nie schwächer als ohne diese Erweiterung. Ein Treffer einer weiteren Lesart entfällt, wenn er einen Wert mit festem Format (E-Mail, Telefon, IBAN, AHV, Karte, IP-Adresse) über eine Zeilengrenze zieht, die diese Lesart entfernt hat, oder wenn er über eine solche Grenze reicht, an der kein Wort weitergeht, und der Text selbst dort schon einen Treffer derselben Art hat: Ein Wert endet an einer Zeilengrenze. Die Namensheuristik liest den Text selbst, die Leerzeichen-Lesart und die Lesart nach Schreibung mit derselben Regel. So teilt ein Trennzeichen weder ein Schlüsselwort noch einen Wert («Pass» U+0001 «wort», ein Schlüsselformat mit U+3164), es klebt kein Schlüsselwort an seinen Wert («lautet» U+000B «Sommer2026!»), auch wenn beide Rollen im selben Feld vorkommen; ein Wert neben einer Zeilengrenze bleibt erkannt und wird allein ersetzt («Karte 6238» U+000B «4242 4242 4242 4242»), und ein Marker vor oder nach U+000B, U+000C oder NEL steht auf einer eigenen Zeile.
   - **Variantenselektoren.** U+180B bis U+180D, U+180F, U+FE00 bis U+FE0F und U+E0100 bis U+E01EF. Ein Selektor zählt nur mit einem gültigen Grundzeichen direkt davor: U+FE0E und U+FE0F nach einem Emoji-Grundzeichen, U+FE00 bis U+FE0D nach einem Grundzeichen einer standardisierten Variante, U+E0100 bis U+E01EF nach einem CJK-Ideogramm, die mongolischen Selektoren nach einem mongolischen Buchstaben. Ein solcher Selektor entfällt. Mit `FORBIDDEN_CHARACTER` sperren zwei Selektoren hintereinander, auch wenn nur andere unsichtbare Zeichen dazwischen stehen, und mehr als ein Selektor ohne gültiges Grundzeichen im selben Feld, gleich was davor steht (Leerzeichen, Zeilenvorschub, Buchstaben, Kombinationszeichen). Zugelassen bleiben ein verdoppelter Darstellungsselektor direkt nach einem Emoji (manche Software schreibt U+FE0F zweimal; drei sperren) und ein einzelner Selektor ohne Grundzeichen, etwa der Rest eines gelöschten Emojis. Eine Variantenfolge hat genau einen Selektor; eine Folge oder Streuung von Selektoren trägt dagegen versteckten Text (ein Selektor je Byte). Dekodieren und Prüfen wurde verworfen, weil die Kodierung frei wählbar ist und ein dekodierter Text die Abbildung auf das Original verlöre. Ein Listenbegriff, den der Normalizer ablehnt, wird schon bei der Prüfung der Policy abgewiesen (`INVALID_CUSTOM_TERM`); sonst endete jede Prüfung mit dieser Policy als 503.
   - **Sperre als Entscheid.** `FORBIDDEN_CHARACTER` und die anderen Ablehnungen des Inhalts durch den Normalizer (`INPUT_TOO_LONG`, `LONE_SURROGATE`, `SEGMENT_TOO_LONG`, `EXPANSION_LIMIT`, `ANALYSIS_TOO_LONG`) sind Entscheide über den Inhalt und enden nach E6 als 403 `POLICY_BLOCKED` mit `reason: NOT_ANALYZABLE`, in der Vorschau als `decision: block`, auch in der Antwortprüfung (ADR-017 R-17-13).
3. **N3 Segmente.** Die verbleibenden Codepoints werden in Segmente geteilt. Ein Codepoint beginnt ein neues Segment, wenn er ASCII ist oder Kombinationsklasse 0 hat und NFKC(Vorgänger + Codepoint) gleich NFKC(Vorgänger) + NFKC(Codepoint) ist. Entfernte Codepoints innerhalb eines Segments gehören zu dessen Originalbereich.
4. **N4 Ansicht.** Analyseansicht = Verkettung von NFKC(Segment), danach N6. Die Segmenttabelle (o_start, o_end, v_start, v_end) ist monoton und deckt die Ansicht lückenlos.
5. **N5 Abbildung.** Ein Ansichtsspan `[vs, ve)` ist abbildbar genau dann, wenn 0 ≤ vs < ve ≤ Länge der Ansicht, vs Anfang und ve Ende eines nicht leeren Segments ist. Original = `[o_start(Segment an vs), o_end(Segment an ve−1))`. Entfernte Zeichen im Inneren gehören zum Span, an den Rändern nicht.
6. **N6 Ziffernfaltung.** Codepoints der Kategorie Nd ausserhalb ASCII werden 1:1 durch die ASCII-Ziffer gleichen Werts ersetzt; NFKC faltet zum Beispiel arabisch-indische Ziffern nicht. Änderungsvorschlag: geht über den Wortlaut «NFKC» hinaus, gedeckt durch «prüfe alternative Schreibweisen» (§03).
7. **N7 Trennzeichen.** Sie bleiben in der Ansicht; NFKC macht U+00A0 und U+202F zu U+0020 und U+2011 zu U+2010. Zwischen Zifferngruppen erlauben Muster höchstens ein Zeichen aus `[ .\-‐-―−]`. Mehrfachtrenner regelt das Feinkonzept Trennzeichen (heuristischer Treffer, ST-RULE-02 Kriterium 4).
8. **N8 Konsistenz.** Ansicht = Ziffernfaltung(NFKC(Original ohne entfernte Zeichen)) und Länge der Ansicht ≤ 2 × Länge des Originals. Sonst Sperre.
9. **N9 Schnellweg.** Ist das Feld NFKC-normal (`unicodedata.is_normalized`) und enthält es weder Zeichen aus N2 noch Nicht-ASCII-Ziffern, ist die Ansicht das Original und die Abbildung die Identität.
10. **N10 Fail closed.** Jeder nicht abbildbare Span, gleich ob von einer Regel oder vom Klassifikator, und jede Verletzung von N2 oder N8 sperrt die Anfrage ohne Teilergebnis. Ein Aufweiten auf Segmentgrenzen findet nicht statt («bei Mappingfehler blockieren», §03).
11. **N11 Lebensdauer.** Ansicht und Segmenttabelle existieren nur im Arbeitsspeicher der Anfrage. Sie gehen an Regeln und Klassifikator-Port, nie an Anbieter, Log oder Audit. Transformiert wird ausschliesslich das Original.

Beispiele (nachgerechnet mit dem Prototyp, siehe Validierung):

| Original | Ansicht | Treffer in der Ansicht | Original-Span | Bezug |
|---|---|---|---|---|
| `ﬁx: 756.1234.5678.97` (U+FB01, Länge 20) | `fix: 756.1234.5678.97` (Länge 21) | CH_AHV `[5, 21)` | `[4, 20)` | ST-RULE-01 Kriterium 1 |
| `Notiz für Steﬃ Muster.` (U+FB03) | `… Steffi Muster.` | PERSON `[10, 23)` | `[10, 21)` | t02-n-03 |
| derselbe Text, Klassifikator meldet `[14, 23)` | – | Start mitten in U+FB03 | Sperre `NOT_ANALYZABLE` | t02-m-01 |
| `Rückruf an Rene` + U+0301 + ` Muster.` | `… René Muster.` | PERSON `[11, 22)` | `[11, 23)` | t02-n-04 |
| `Konto CH36` + (U+200B + `0000`) × 4 + U+200B + `0.` | `Konto CH3600000000000000000.` | IBAN `[6, 27)` | `[6, 32)` | wie t02-z-03 |
| `AHV ７５６．００００．００００．０２ ok` | `AHV 756.0000.0000.02 ok` | CH_AHV `[4, 20)` | `[4, 20)` | t02-n-01 |

Prüfziffern: `756.0000.0000.02` und `756.1234.5678.97` EAN-13 gültig; `CH36 0000 0000 0000 0000 0` und `CH09 0000 0000 0000 0000 1` MOD-97 gültig, `CH37 …` ungültig; `4242 4242 4242 4242` Luhn gültig (öffentliche Testnummer).

### E3 Auflösung überlappender Treffer

| Nr. | Regel | Festlegung | Herkunft | T02-Fixture |
|---|---|---|---|---|
| U1 | Überlappung | a und b im selben Feld überlappen genau dann, wenn a.start < b.end und b.start < a.end; Angrenzen ist keine Überlappung | halboffene Spans | t02-o-07 |
| U2 | Cluster | transitive Hülle überlappender Kandidaten | ANNAHME | – |
| U3 | Rang 1 | stärkste Aktion BLOCK > REDACT > PSEUDONYMIZE > ALLOW (Aktion je Typ aus der Policy) | §03 | o-02, o-04, o-05, o-08 |
| U4 | Rang 2 | längster Span in Codepoints des Originals | §03 | o-01 |
| U5 | Rang 3 | Regel vor Klassifikator | INV-03; Änderungsvorschlag zu ST-RULE-14 | o-06 |
| U6 | Rang 4 bis 6 | kleinster `start`; feste Typrangfolge `SECRET, CH_AHV, IBAN, CARD, EMAIL, PHONE, IP_ADDRESS, CONFIDENTIAL, PERSON` (versionierte Liste); `rule_id` lexikografisch | ST-RULE-14 Rang 3 bis 5 | – |
| U7 | Ersetzter Bereich | Vereinigung `[min start, max end)` des Clusters unter Typ und Aktion des Gewinners | ST-RULE-14 Kriterium 6 | o-02, o-03, o-04, o-08 |
| U8 | BLOCK im Cluster | Sperre der ganzen Anfrage nach Policy | §03 | o-08 |
| U9 | Monotonie | Ein zusätzlicher Kandidat schwächt nie die Aktion und verkleinert nie den Bereich; Klassifikatorkandidaten entfernen oder kürzen keinen Regelkandidaten | INV-03, T02 Property P5 | – |
| U10 | Determinismus | Ergebnis unabhängig von der Eingabereihenfolge; Sortierschlüssel U3 bis U6 ist total | QA-112, T02 Property P3 | – |
| U11 | Heuristische Treffer | nehmen mit der Aktion ihres Typs teil; Behandlung unter der Schwelle entscheidet die Policy (epic-02 O-1) | ST-RULE-11 | – |

Beispiel U3/U7: `7561234000028` ist als AHV (EAN-13) und als Karte (Luhn) gültig; beide Kandidaten auf `[0, 13)` ergeben CH_AHV mit BLOCK.

### E4 Eigene Begriffe der Richtlinie

| Nr. | Frage | Festlegung D1 | Begründung |
|---|---|---|---|
| B1 | Was ist zulässig? | nur wörtliche Begriffe; das Policy-Schema hat kein Feld für reguläre Ausdrücke, unbekannte Felder lehnt die Validierung ab | keine Kundenregex im D1 |
| B2 | Normalisierung | jeder Begriff wie N2 bis N6, Leerraumfolgen zu einem Leerzeichen; Begriff mit Zeichen der Klasse `block` oder Steuerzeichen macht die Policy ungültig | gleiche Ansicht wie der Text |
| B3 | Länge | 2 bis 100 Codepoints nach Normalisierung | ANNAHME |
| B4 | Anzahl | höchstens 500 Begriffe je Policy, zusammen höchstens 20'000 Codepoints; Duplikate nach Normalisierung werden zusammengefasst | ANNAHME; Messung 500 Begriffe: Kompilieren 4.3 ms, Scan 64 KiB 0.9 ms |
| B5 | Maskierung | jedes Wort mit `re.escape`; Leerzeichen im Begriff wird `\s{1,3}`; Alternativen absteigend nach Länge, dann lexikografisch sortiert | `re` prüft Alternativen in Reihenfolge, so gewinnt der längste Begriff an derselben Stelle |
| B6 | Wortgrenzen | `(?<!\w)` und `(?!\w)`; keine Teilworttreffer im D1 | weniger Fehlalarme |
| B7 | Gross-/Kleinschreibung | `re.IGNORECASE` (einfache Unicode-Faltung); U+00DF gegen `SS` und andere Mehrzeichenfaltungen sind nicht abgedeckt | Offene Punkte Nr. 2 |
| B8 | Prüfung | der Linter M8 läuft auch über das erzeugte Begriffsmuster; Fehler verhindert die Aktivierung | gleiche Schranke wie der Katalog |
| B9 | Typ und Aktion | `CONFIDENTIAL`, Standard BLOCK | §03 Datenklassen |
| B10 | Vertraulichkeit | die Begriffsliste ist selbst vertraulich: nie in Log, Fehlertext, Audit oder Metrik; Treffer melden nur Typ und Anzahl, Validierungsfehler nur den Index | §04 Audit und Fehler |
| B11 | Vertraulichkeitsmarker | gleicher Mechanismus mit versionierter Plattformliste (DE/EN/FR); nicht durch Mandantenregeln abschwächbar | INV-31 |

### E5 Limits und Budget

| Grösse | Wert | Folge bei Überschreitung | Herkunft |
|---|---|---|---|
| Feldlänge | durch Bodylimit 64 KiB begrenzt | 413 vor der Regelstufe | §02, §06 |
| Länge der Ansicht | ≤ 2 × Original | Sperre `NOT_ANALYZABLE` | N8, ANNAHME |
| Kandidaten je Feld / je Anfrage | 1'000 / 5'000 | Sperre `NOT_ANALYZABLE` | ANNAHME |
| Trefferlänge je Muster | ≤ 512 Codepoints, deklariert im Katalog | Muster nicht zulässig | M2 |
| Frist der Regelstufe (Normalisierung, Scan, Auflösung, alle Felder) | 500 ms Wanduhr je Anfrage | Abbruch, 503 `PRIVACY_UNAVAILABLE` | M10, ANNAHME; Code nach `nfr-latenzbudget.md` B5 |
| Budget p95 im Referenzfall 2 KiB | B2 10 ms, B5 10 ms | Regression, keine Sperre | `nfr-latenzbudget.md` |

### E6 Fehlerbilder

| Fehlerbild | Folge | Antwort | Erlaubte Metadaten |
|---|---|---|---|
| nicht abbildbarer Span, N8 verletzt, verbotener Codepoint, Kandidatenlimit | Sperre, kein Anbieteraufruf | 403 `POLICY_BLOCKED`, `reason: NOT_ANALYZABLE` (API-ABW-24) | Code, Feldindex |
| Frist M10 überschritten | Sperre | 503 `PRIVACY_UNAVAILABLE` | Code, Dauer |
| Ausnahme in Scanner oder Prüffunktion | Sperre | 503 `PRIVACY_UNAVAILABLE` | Code, Muster-ID |
| ungültiger Begriff in einer Policy | Aktivierung abgelehnt | 400 in der Control Plane | Code, Begriffsindex |

Stand D1: Als `NOT_ANALYZABLE` gelten die Ablehnungen des Inhalts durch den Normalizer (N2, K3, K10, Länge), darunter Tag-Zeichen ausserhalb von Flaggen und Variantenselektoren, die versteckte Bytes tragen können; der Kern meldet sie als eigenen Sperrgrund (`BlockReason.NOT_ANALYZABLE`), nicht mehr als technischen Fehler (503). Abbildungsfehler des Normalizers (`MAPPING_INCONSISTENT`, `INVALID_SPAN`) und ungültige Klassifikatorspans gelten im D1 als Defekt und bleiben 503 `PRIVACY_UNAVAILABLE` (fail closed); die Zuordnung nach der ersten Zeile folgt mit dem Klassifikator (ADR-009).

### E7 Verträglichkeit mit anderen ADR

| ADR | Festlegung hier | Erwartung an das andere ADR |
|---|---|---|
| ADR-009 Fundstellen des Klassifikators | Der Port erhält die Ansicht (N11). Aufgelöste Fundstellen sind Ansichtsspans und laufen durch N5 und N10. Die Nachsuche gemeldeter Zitate im ganzen Request nutzt den Literal-Compiler aus B5. | Spans in Codepoints der Ansicht, halboffen; nicht auflösbar sperrt. Die Auflösungsstufe «NFKC plus Casefold» (`lokale-ki-architektur.md` Abschnitt 6) verändert Längen (U+00DF → `ss`) und braucht eine eigene Abbildung auf die Ansicht. Klassifikatortypen (Datenklassen) brauchen für U3 eine Aktion. |
| ADR-013 Platzhalter | E3 liefert je Feld nicht überlappende, nach `start` sortierte Bereiche mit Typ, Aktion und Vergleichsschlüssel = Ansichtsausschnitt (nur Arbeitsspeicher). | Vergabe nach Textposition; gleiche Entität über den Vergleichsschlüssel (Vollbreite und ASCII ergeben denselben Platzhalter). Ein Bereich nach U7 kann Name und Adresse unter einem Platzhalter vereinen. Platzhalter lösen keinen Katalogtreffer aus (Prototyp: kein Treffer in `[PERSON_1]`, `[EMAIL_1]`, `[REDACTED]`). Ein Muster für nutzereigene Platzhalter folgt M1 bis M5. |
| ADR-014 Toolchain | Normalizer und RuleScanner sind Ports im Kern `packages/privacy` ohne Netz, Datenbank und Logger. | Python-Version gepinnt (M8). |
| Egress-Recheck (Feinkonzept `egress-nachpruefung`) | Derselbe Katalog läuft erneut über den transformierten Text. | – |

## Validierung

Prototyp (Einmalskripte `proto.py` und `timing.py`, nur Standardbibliothek, im privaten Arbeitsbereich, nicht im Repo; kein Produktcode). Umgebung: Python 3.13.18, x86_64, virtuelle CPU Intel Xeon 2.1 GHz, 4 Kerne; bester Wert aus 1 bis 5 Läufen. Ausgeführt am 15.12.2026:

```text
$ python3 -I proto.py docs/quality/testfaelle/t02-unicode-spans-ueberlappungen.fixtures.jsonl
PASS t02-n-01   outcome=spans
...
PASS t02-m-01   outcome=block:SPAN_NOT_ON_BOUNDARY
PASS t02-m-02   outcome=block:SPAN_OUT_OF_RANGE
PASS t02-b-04   outcome=block:SLICE_MISMATCH
SKIP t02-u-01   language detection, not ADR-015
...
PASS t02-e-01   outcome=spans
fixtures: pass=37 fail=0 skip=3
lint CH_AHV  OK
lint IBAN    OK
lint EMAIL   OK
lint '(a+)+$'         ['AMBIGUOUS_NESTED_REPEAT', 'UNBOUNDED_REPEAT']
lint '(a{1,10}){1,10}$' ['AMBIGUOUS_NESTED_REPEAT']
lint '(x)\\1'         ['BACKREFERENCE']
```

Exit-Code 0. Die Auslassungen kürzen nur die Wiedergabe. Abgedeckt sind N1 bis N10 mit den Mustern CH_AHV, IBAN und EMAIL, die Auflösung U1 bis U8, der Slice-Vergleich für Klassifikator-Offsets und bei t02-e-01 die erwartete Transformation. Die drei Sprachfälle t02-u-01 bis t02-u-03 gehören zur Sprachprüfung, nicht zu diesem ADR.

| Messung (`timing.py`) | Ergebnis |
|---|---|
| verbotenes Muster `(a+)+$`, n = 14 / 18 / 22 | 0.6 / 11.4 / 144.8 ms, Faktor rund 3.5 je zwei Zeichen |
| Katalogmuster, adversariale Eingaben 16 KiB → 64 KiB | Faktor 3.9 bis 4.3, höchstens 1.4 ms bei 64 KiB |
| realistischer Text 64 KiB: Normalisierung (reines Python) / Scan mit 3 Mustern | 56.0 ms / 3.5 ms |
| Normalisierung 32'768 Codepoints Vollbreite / Ligatur / kombinierend / Zero-Width | 115.5 / 78.3 / 74.4 / 21.6 ms |
| Schnellweg-Prüfung N9 über 64 KiB NFKC-normalen Text | 0.95 ms |
| 500 Begriffe: Kompilieren / Scan 64 KiB | 4.3 / 0.9 ms |
| 1'000 × U+FDFA | Sperre durch N8 (Ausdehnung) |
| `re`-Aufruf von 300 ms in einem Nebenthread | Hauptthread pausiert höchstens 0.29 ms, Durchsatz rund 6 % des Alleinlaufs |
| SIGALRM nach 0.1 s während eines `re`-Aufrufs im Hauptthread | Aufruf nach 0.10 s abgebrochen |

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Prototyp gegen T02-Fixtures | 37 von 37 ADR-relevanten Fällen | Chefarchitekt | PRIV-01 | erfüllt am 15.12.2026 |
| T02-Fixture-Datei als Test in CI | alle 40 Fälle, Sprachfälle über die Sprachprüfung | QA/Test Engineer | ST-RULE-16 | offen |
| Linter M8 und Linearitätstest M9 als CI-Gate | Katalog ohne Befund, Negativmuster schlagen an, Faktor ≤ 6 | Security Engineer | ST-RULE-15, T-SEC-22 | Prototyp erfüllt; Produkt offen |
| Property-Tests P1 bis P5 aus `teststrategie.md` T02 | grün mit festem Seed | QA/Test Engineer | ST-RULE-14 | offen |
| Canary-Test | kein Treffertext, keine Offsets, kein Begriff in Log, Fehler, Audit | Security Engineer | T08 | offen |
| Messung auf D1-Hardware | Regelstufe bei 64 KiB unter der Frist; p95 bei 2 KiB im Budget B2 + B5 | Performance/Capacity Engineer | – | offen |

Widerlegung: Braucht ein Erkenner ein Konstrukt, das M2 bis M4 verbieten, oder greift die Frist M10 bei gewöhnlichen Texten, wird Option B für den Katalog neu beurteilt.

## Konsequenzen

**Positiv:** Keine neue Abhängigkeit für D1, offline lauffähig. Offsets sind nachweisbar exakt oder die Anfrage ist gesperrt. Gleiche Regeln für Regel- und Klassifikatorspans. Laufzeit des Katalogs durch CI-Gates belegt statt angenommen.

**Negativ und Restrisiken:** Ein einzelner `re`-Aufruf ist im Worker nicht abbrechbar; Schutz nur durch M2 bis M4 und M9 (RISK-ARCH-06, RISK-SCL-12). Die Messung zeigt, dass ein langer `re`-Aufruf andere Threads nicht anhält, aber stark verlangsamt; ein Thread bringt also keine Isolation. Der Linter stützt sich auf eine interne API. NFKC faltet keine Homoglyphen (kyrillisches С gegen lateinisches C); das bleibt ein Umgehungsweg bis zum Feinkonzept Homoglyphen. Unsichtbare Zeichen (N2): Ein einzelner Variantenselektor nach jedem von vielen sichtbaren Zeichen wird entfernt, nicht gesperrt; so bleibt ein versteckter Kanal von höchstens einem Byte je sichtbarem Zeichen. Ebenso werden Folgen von Zeichen der Klasse `remove` (zum Beispiel U+200B, U+200C, U+2062, U+2064 als Binärcode) entfernt, nicht gesperrt; Lauf- und Dichteregeln des Referenzprüfers sind im D1 nicht umgesetzt. Ein Zeichen ohne Breite zwischen Schlüsselwort und Wert («lautet» U+200B «Sommer2026!») klebt beide zusammen; der Text sieht dann aus wie ohne Leerzeichen geschrieben und wird wie dieser behandelt. Trennzeichen (N2): Die periodischen Lesarten decken jede Rollenkombination nur für drei aufeinanderfolgende Stellen zwischen Buchstaben oder Ziffern ab und nur innerhalb von `PERIODIC_BUDGET` und `SCAN_BUDGET`; mehr Stellen mit wechselnden Rollen in einem Feld, viele über einen langen Text verteilte Stellen oder viele weitere Trennzeichen im selben Feld decken nur die Lesart nach Schreibung, die verbundene und die Leerzeichen-Lesart ab. Einen Wert über mehrere Zeilen, den nur eine periodische Lesart zeigt und der über den Rand ihres Ausschnitts reicht, ersetzt der Scanner jenseits des Budgets nur bis zu diesem Rand. Einen Wert mit festem Format, den ein Trennzeichen mit Leerraum teilt («756» U+001F «1234» …), liest der Scanner wie einen Wert mit Zeilenumbruch und erkennt ihn wie vor der Erweiterung nicht oder nur in Teilen; eine Liste von Zahlen auf mehreren Zeilen sähe sonst wie ein Wert aus. U+001C bis U+001F gelten für Marker und Namen wie bisher als Feldtrenner (wie ein Leerzeichen), nicht als Zeilengrenze. Lateinische Kapitälchen (zum Beispiel U+1D18, U+1D00, U+1D21 in «ᴘᴀssᴡᴏʀᴛ») faltet NFKC nicht; die Vergleichsansicht der Erkenner (`match_view`) bildet sie wie ihre Kurztabelle kyrillischer und griechischer Buchstaben auf lateinische Grossbuchstaben ab. Weitere Homoglyphen bleiben ein Umgehungsweg. Ein Platzhalter kann einen Wert freilegen, den ein unsichtbares Trennzeichen an seinen Nachbarwert geklebt hatte, oder einem Variantenselektor sein Grundzeichen nehmen; die Nachprüfung der Ausgabe (INV-06) sperrt dann mit `EGRESS_RECHECK` (fail closed, keine Freigabe). Laufzeit der Lesarten, gemessen mit `inspect` (Eingabe, Ausgangsprüfung und Namensheuristik, bestes von drei Läufen, Entwicklungsrechner): Text ohne Trennzeichen wie bisher (64 KiB: 163 statt 162 ms); 16 KiB mit einem Trennzeichen in jedem Wort 150 bis 280 ms statt 17 bis 49 ms; 64 KiB mit dichten Trennzeichen 280 bis 830 ms statt 70 bis 430 ms, davon Regelscan 60 bis 210 ms statt 25 bis 85 ms. Der Aufwand ist begrenzt: Neben dem Text selbst lesen die weiteren Lesarten zuerst höchstens `SCAN_BUDGET`, dazu die verbundene, die Leerzeichen- und die Lesart nach Schreibung je höchstens einmal das ganze Feld neu. In gezielt gebauten Texten (64 KiB, dichte Trennzeichen mit wechselnden Rollen, Werte über mehrere Zeilen an den Grenzen der Ausschnitte) brauchte `inspect` bis rund 1.6 s statt bis 0.4 s und der Regelscan bis rund 0.52 s statt bis 0.1 s (ohne `SCAN_BUDGET` bis rund 1.2 s). Der Regelscan eines solchen Felds kann damit die Frist der Regelstufe von 500 ms (E5) knapp überschreiten; gewöhnliche Texte bleiben weit darunter. Die Frist M10 ist im D1 nicht umgesetzt; mit ihr endete ein solches Feld mit 503 (fail closed). U7 kann Text unter einem Platzhalter zusammenfassen, der mehr umfasst als die Entität (bewusst zugunsten des Schutzes). Die Normalisierung in reinem Python braucht für 32'768 Codepoints Vollbreite 115.5 ms; mehr Nicht-ASCII-Codepoints fasst das Bodylimit von 64 KiB nicht, weil jeder davon in UTF-8 mindestens zwei Bytes belegt. Der Schnellweg N9 hilft nur bei NFKC-normalem Text.

**Folgearbeiten:** Normalizer und Segmenttabelle, Katalog, Linter, Linearitätstest, Begriffscompiler, Auflösung (siehe Backlog). Feinkonzepte Zero-Width, Trennzeichen, Bidi und Homoglyphen auf N2 und N7 abstimmen. Policy-Schema: Begriffsfeld mit B1 bis B4, Typ `IP_ADDRESS`.

**Auswirkungen auf Sicherheit und Datenschutz:** Kein neuer Datenfluss nach aussen. Ansicht, Segmenttabelle, Kandidaten und Vergleichsschlüssel bleiben im Arbeitsspeicher der Anfrage (INV-13). Keine Treffertexte, Offsets, Hashes oder Begriffe in Logs, Fehlern oder Audit (M12, B10, INV-14, INV-15). Das Modell kann Regeltreffer nie aufheben (U5, U9, INV-03). Jede nicht eindeutige Abbildung sperrt (N10, INV-02).

**Betrieb und Kosten:** Kein Zusatzdienst und keine Lizenzkosten. CPU je Anfrage im Referenzfall 2 KiB im Bereich weniger Millisekunden (hochgerechnet aus den Messungen); der ungünstigste Fall bei 64 KiB ist durch die Frist von 500 ms gedeckelt. Mehr Muster und Begriffe erhöhen die Zeit linear (Messung `skalierbarkeit-und-kapazitaet.md`: 20 Muster, 11 bis 13 ms bei 64 KiB). CI-Zeit für Linter und Linearitätstest im Sekundenbereich (ANNAHME). Kosten nur qualitativ; Zahlen siehe internes Dokument, nicht im Repo.

### Widersprüche zu vorhandenen Konzeptdokumenten

| Dokument | Stelle | Widerspruch | Behandlung |
|---|---|---|---|
| `backlog/stories/epic-02-erkennung-regeln.md` | Konvention 7, Ä-3 | Kandidatenvertrag und Tie-Breaker sollen in ADR-003 festgelegt werden | Regelteil hier, Klassifikatorteil in ADR-009 |
| dasselbe | ST-RULE-14 | Rangfolge ohne «Quelle» | Änderungsvorschlag: Rang 3 «Regel vor Klassifikator» (U5), übrige Ränge verschoben |
| `architecture/architekturvalidierung.md` | Abschnitt 11 | ADR-015 = Modulgrenzen, ADR-010 = Span-Auflösung, ADR-013 = Audit-Ereignismodell | Nummernvergabe beim Integrator |
| `architekturvalidierung.md` Abschnitt 12, `skalierbarkeit-und-kapazitaet.md` | «Regex-Aufruf blockiert alle Threads», UNVERIFIZIERT | gemessen (3.13.18): andere Threads laufen weiter, stark verlangsamt | Präzisierung; Isolation nur über einen eigenen Prozess |
| `quality/testfaelle/t02-…fixtures.jsonl` | t02-o-05 | Klassifikatorkandidat mit Typ `PHONE`; das Ausgabeschema (`ausgabeschema-und-validierung.md` A2) kennt nur Datenklassen | Angleichung durch QA und ADR-009 |
| dieselbe Datei | Verweise auf Annahmen A2 bis A5 und Vorschläge AEV-1, AEV-2 | keine Begleitdatei T02 im Repo | QA ergänzt die Beschreibung |
| `requirements/nfr/nfr-latenzbudget.md` | B2 10 ms | gilt für 2 KiB; bei 64 KiB nicht haltbar in reinem Python | 64-KiB-Fall über die Frist M10; Optimierung nach Messung |
| `adr/ADR-000-vorlage.md` | Kopfzeile | Charter §10 Nr. 3 verlangt eine andere Kopfzeile | Kopfzeile nach Charter verwendet |

## Quellen

1. [Q1] PyPI `google-re2`, https://pypi.org/pypi/google-re2/json, abgerufen 15.12.2026: Version 1.1.20261208, Upload 08.12.2026, Klassifikator «License :: OSI Approved :: BSD License», `requires_python ~=3.11`, Wheels cp312 und cp313; Beschreibung zu Rückverweisen, Lookaround, `\Z`/`\z` und Quellbau.
2. [Q2] RE2 README, https://raw.githubusercontent.com/google/re2/main/README.md, abgerufen 15.12.2026: «match time is linear in the length of the input string».
3. [Q3] PyPI `regex`, https://pypi.org/pypi/regex/json, abgerufen 15.12.2026: Version 2026.12.10, `license_expression` «Apache-2.0 AND CNRI-Python», `requires_python >=3.11`; Beschreibung zu Timeout, atomaren Gruppen, possessiven Quantoren und Freigabe des Interpreter-Locks.
4. [Q4] Python-Dokumentation `re`, https://docs.python.org/3/library/re.html, abgerufen 15.12.2026: atomare Gruppen und possessive Quantoren «Added in version 3.11»; `re.escape`; Hinweis zu `[a-z]` mit `IGNORECASE`; kein Timeout-Parameter beschrieben.
5. [Q5] PyPI `pyahocorasick`, https://pypi.org/pypi/pyahocorasick/json, abgerufen 15.12.2026: Version 2.3.1, Lizenzangabe «BSD-3-Clause and Public-Domain».
6. Eigene Messung und Fixture-Prüfung am 15.12.2026 (Einmalskripte, nicht im Repo), Ergebnisse im Abschnitt Validierung.
7. Interne Dokumente: `docs/backlog/stories/epic-02-erkennung-regeln.md`, `docs/quality/teststrategie.md` (T02), `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md`, `docs/architecture/lokale-ki-architektur.md`, `docs/architecture/skalierbarkeit-und-kapazitaet.md`, `docs/architecture/tech-stack-und-lizenzen.md`, `docs/architecture/api-vertrag.md` (API-ABW-24), `docs/requirements/nfr/nfr-latenzbudget.md`, `docs/security/sicherheitsinvarianten.md`.

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ST-RULE-01 bis ST-RULE-03 | Normalizer mit Segmenttabelle nach N1 bis N11 | ADR-014 | T02-Fälle n, z, s, b, m grün |
| ST-RULE-04 bis ST-RULE-10 | Katalogmuster nach M1 bis M7, Prüffunktionen | ST-RULE-01 | Unit-Tests, T01, T02 |
| ST-RULE-14 | Auflösung U1 bis U11 | POL-01 (Typ → Aktion) | t02-o-01 bis t02-o-08, Property P3 und P5 |
| RULE-LINT (neu) | Linter M8 und Linearitätstest M9 als CI-Gate | SEC-01 | Negativmuster lassen den Build scheitern |
| RULE-TERMS (neu) | Begriffscompiler B1 bis B11, Validierung im Policy-Schema | Policy-Schema | Grenzen B3, B4 und Linter in der Validierung geprüft |
| T-SEC-22 | ReDoS-Test über Katalog und Begriffsmuster mit 64 KiB | RULE-LINT | Frist M10 nie erreicht |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Kundeneigene Muster im MVP | (a) nie; (b) nur über RE2 (Option B) nach Lizenz- und Lieferkettenprüfung, eigener ADR; (c) `re` mit Linter | (b), Prüfung von Offsets und Plattform-Wheels im Spike |
| 2 | Mehrzeichen-Kasusfaltung (U+00DF gegen `SS`) bei Begriffen und in der Zitatauflösung | (a) nicht im D1; (b) zweite Abbildungsebene für Casefold | (a) für D1, (b) gemeinsam mit ADR-009 |
| 3 | Homoglyphen in Kennzeichen | Feinkonzept Homoglyphen abwarten; vorläufig keine Faltung | Abstimmung mit N2 und N6 vor MVP |
| 4 | Antwortcode bei Fristüberschreitung | 503 `PRIVACY_UNAVAILABLE` (nach `nfr-latenzbudget.md`) oder 403 `NOT_ANALYZABLE` (inhaltsabhängig, Wiederholung zwecklos) | vorerst 503; Entscheid im API-Vertrag |
| 5 | Startwerte Frist 500 ms, Kandidaten 1'000/5'000, Ausdehnung 2×, Begriffe 500 und 2 bis 100 Codepoints | Messung auf D1-Hardware | nach erstem Lauf festschreiben |
| 6 | Isolation der Regelstufe im MVP | (a) im Worker; (b) Prozesspool mit hartem Abbruch; (c) Signal-Frist nur im Hauptthread | (a) für D1, (b) nach Lasttest prüfen |
| 7 | Interne API `re._parser` im Linter | (a) beibehalten mit gepinnter Version und Test; (b) eigener kleiner Parser | (a) |
