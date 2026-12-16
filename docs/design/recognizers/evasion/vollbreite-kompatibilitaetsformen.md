# Umgehung durch vollbreite Formen und Kompatibilitätszeichen (NFKC)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Detektion (NFKC als separate Analyseansicht mit Offset-Mapping, Blockieren bei Mappingfehler), §03 Fail closed, §03 Datenklassen; Team-Charter §10, §11

Rolle: Sicherheitsforscher für Erkennungsumgehung. Arbeitspaket `vollbreite-kompatibilitaetsformen` im Strom `rec-evasion`.

## 1. Technik

Eine Person schreibt einen Identifikator mit Zeichen, die für Menschen gleich aussehen oder gleich gelesen werden, aber andere Codepoints haben. Ein ASCII-Muster wie `756[.]?[0-9]{4}…` trifft dann nicht. Unicode definiert für viele dieser Zeichen eine Kompatibilitätszerlegung; NFKC führt sie auf die Grundform zurück.

Kritisch für die Offset-Rückrechnung sind Zeichen, deren NFKC-Form eine andere Länge hat:

- **Ausdehnung:** ein Original-Codepoint ergibt mehrere Codepoints (`ﬃ` → `ffi`).
- **Zusammenziehung:** mehrere Original-Codepoints ergeben einen (`e` + U+0301 → `é`).

Ziffern anderer Schriften (Kategorie Nd, z. B. arabisch-indisch) führt NFKC **nicht** in ASCII über. Dafür gelten die Zusatzregeln K5 und K6.

## 2. Varianten und Erkennungserwartung

| Nr. | Variante | Beispiel-Codepoints | NFKC-Wirkung | Erwartung |
|---|---|---|---|---|
| V1 | Vollbreite Ziffern | U+FF10–FF19 | 1:1 → `0`–`9` | muss erkannt werden |
| V2 | Vollbreite Buchstaben und Satzzeichen | U+FF21–FF3A, U+FF41–FF5A, U+FF20 `＠`, U+FF0E `．`, U+FF0B `＋`, U+FF0D `－` | 1:1 → ASCII | muss erkannt werden |
| V3 | Ideografisches Leerzeichen | U+3000 | 1:1 → U+0020 | muss erkannt werden |
| V4 | Kleine Formen | U+FE6B `﹫`, U+FE52 `﹒` | 1:1 → ASCII | muss erkannt werden |
| V5 | Halbbreite Formen (Katakana, Hangul) | U+FF65–FF9F, U+FFA0–FFDC | 1:1 oder 2 → 1 (mit U+FF9E/FF9F) | kein PII-Bezug; Mapping muss stimmen |
| V6 | Hoch- und tiefgestellte Ziffern | U+00B2, U+00B3, U+00B9, U+2070–2079, U+2080–2089 | 1:1 → Ziffer | muss erkannt werden |
| V7 | Eingekreiste Ziffern und Zahlen | U+2460–2473, U+24EA, U+3251–325F, U+32B1–32BF | 1:1 (`①`) oder 1 → 2 (`⑳` → `20`) | muss erkannt werden |
| V8 | Geklammerte Ziffern, Ziffer mit Punkt oder Komma | U+2474–2487 `⑴`, U+2488–249B `⒈`, U+1F101–1F10A | 1 → 2 bis 4, fügt `(`, `)`, `.` oder `,` ein | dokumentierte Grenze (siehe K8, Abschnitt 6) |
| V9 | Mathematische Ziffern und Buchstaben | U+1D7CE–1D7FF, U+1D400–1D6A5 | 1:1, aber ausserhalb der BMP | muss erkannt werden |
| V10 | Ligaturen | U+FB00–FB06 (`ﬀ ﬁ ﬂ ﬃ ﬄ ﬅ ﬆ`) | 1 → 2 oder 3 | muss erkannt werden |
| V11 | Brüche, Einheiten, Symbole | U+00BC `¼`, U+2105 `℅`, U+2121 `℡`, U+33A1 `㎡`, U+216B `Ⅻ` | 1 → 2 bis 4 | muss erkannt werden, Spanne nach K8 erweitert |
| V12 | Dezimalziffern anderer Schriften | Nd: U+0660, U+06F0, U+0966, U+09E6, U+0E50, … | **keine** Faltung | muss erkannt werden (K5) |
| V13 | Ziffern-Attrappen ohne Zerlegung | No mit Ziffernwert: U+2776–277F `❶`, U+2780–2789 `➀`, U+24FF `⓿`, U+1369–1371 | **keine** Faltung | muss erkannt werden (K6) |
| V14 | Kombinierende Zeichen, die komponieren | `e` + U+0301, Hangul-Jamo L+V+T | 2 → 1, 3 → 1 | muss erkannt werden |
| V15 | Kombinierende Zeichen ohne Komposition auf Ziffern | `1` + U+0302 | keine | dokumentierte Grenze (Homoglyphen-Paket) |
| V16 | Ideografischer Punkt | U+3002 `。`, U+FF61 `｡` → U+3002 | nicht zu `.` | dokumentierte Grenze |
| V17 | Regionalindikatoren, negative Quadratbuchstaben | U+1F1E6–1F1FF, U+1F170–1F189 | keine | dokumentierte Grenze (Homoglyphen-Paket) |
| V18 | Ausdehnungsbombe | U+FDFA (1 → 18) gehäuft | starke Ausdehnung | sperren (K10) |
| V19 | Überlange Folge kombinierender Zeichen | Basis + > 31 Nonstarter | ein Segment > 32 | sperren (K3) |

## 3. Längenverändernde NFKC-Fälle

Geprüft mit `unicodedata` (Unicode 15.1.0, Python 3.13.18); die Fälle stehen als `LENGTH_CASES` im Referenzprüfer.

| Fall | Original | Codepoints | NFKC | Länge |
|---|---|---|---|---|
| A1 | `ﬃ` | U+FB03 | `ffi` | 1 → 3 |
| A2 | `℅` | U+2105 | `c/o` | 1 → 3 |
| A3 | `¼` | U+00BC | `1⁄4` (U+0031 U+2044 U+0034) | 1 → 3 |
| A4 | `⒇` | U+2487 | `(20)` | 1 → 4 |
| A5 | `㉑` | U+3251 | `21` | 1 → 2 |
| A6 | `⒎` | U+248E | `7.` | 1 → 2 |
| A7 | `℡` | U+2121 | `TEL` | 1 → 3 |
| A8 | `ﷺ` | U+FDFA | 18 Codepoints | 1 → 18 |
| Z1 | `é` (zerlegt) | U+0065 U+0301 | U+00E9 | 2 → 1 |
| Z2 | Hangul-Jamo | U+1100 U+1161 U+11A8 | U+AC01 `각` | 3 → 1 |
| Z3 | Halbbreit `ｶﾞ` | U+FF76 U+FF9E | U+30AC `ガ` | 2 → 1 |

Z3 ist besonders: U+FF9E hat Kombinationsklasse 0, seine NFKC-Form U+3099 aber nicht. Eine Segmentierung nur nach `unicodedata.combining()` des Originals trennt die beiden Zeichen und erzeugt eine falsche Abbildung. K2 (b) und K2 (c) fangen das ab.

## 4. Normalisierungsregel

### 4.1 Aufbau der Abbildung pro Codepoint

1. **K1 Original unverändert.** Die Analyseansicht ist eine separate Zeichenkette. Transformiert wird nur das Original, anhand zurückgerechneter Spannen.
2. **K2 Segmentierung.** Der Text wird von links nach rechts in Normalisierungssegmente zerlegt. Ein Codepoint `c` erweitert das laufende Segment `seg`, wenn mindestens eines gilt: (a) `unicodedata.combining(c) != 0`; (b) das erste Zeichen von `NFKC(c)` hat eine Kombinationsklasse ungleich 0; (c) `NFKC(seg + c) != NFKC(seg) + NFKC(c)`. Sonst beginnt bei `c` ein neues Segment.
3. **K3 Segmentgrenze.** Ein Segment umfasst höchstens 32 Codepoints. Bei Überschreitung: Flag `NFKC_SEGMENT_LIMIT`, Entscheidung **sperren**. Orientierung am Stream-Safe-Format von UAX #15 (höchstens 30 Nonstarter in Folge) — UNVERIFIZIERT (Modellwissen).
4. **K4 Segmenttabelle.** Pro Segment wird `NFKC(Segment)` berechnet und ein Eintrag `(orig_start, orig_end, view_start, view_end)` angelegt. Jeder Codepoint der Ansicht erhält den Index seines Segments (`seg_of[view_index]`). Die Abbildung ist damit pro Ansichts-Codepoint eindeutig und monoton.
5. **K5 Dezimalziffern anderer Schriften.** Jeder Ansichts-Codepoint der Kategorie Nd ausserhalb `0`–`9` wird durch die ASCII-Ziffer `unicodedata.decimal(c)` ersetzt. Die Ersetzung ist 1:1 und lässt alle Offsets unverändert. Flag `FOREIGN_DIGIT`.
6. **K6 Ziffern-Attrappen.** Jeder Ansichts-Codepoint der Kategorie No, der nach NFKC noch vorhanden ist und einen Wert `unicodedata.digit(c)` hat (z. B. `❶`, `➀`, `⓿`, äthiopische Ziffern), wird durch diese ASCII-Ziffer ersetzt (1:1). Flag `DIGIT_LOOKALIKE`.
7. **K7 Konsistenzprüfung.** Die Verkettung aller Segment-Formen muss gleich `NFKC(gesamter Text)` sein, und die Summe der Segmentlängen muss gleich `len(NFKC(Text))` sein. Sonst Flag `NFKC_MAPPING_ERROR`, **sperren**.

### 4.2 Rückrechnung einer Spanne

8. **K8 Rückrechnung nach aussen.** Ein Treffer `[a, b)` in der Ansicht ergibt die Originalspanne `[orig_start(seg_of[a]), orig_end(seg_of[b−1]))`. Beginnt der Treffer nicht am Anfang seines Startsegments (`a != view_start`) oder endet er nicht am Ende seines Endsegments (`b != view_end`), liegt die Grenze mitten in einer Ausdehnung. Die Spanne wird dann auf das ganze Original-Segment erweitert, nie verkleinert. Flag `SPAN_WIDENED`.
9. **K9 Verifikation.** Die Ansicht des Originalausschnitts `orig[start:end]` (K2 bis K6 erneut angewendet) muss exakt die Ansicht der betroffenen Segmente ergeben und den Trefferwert enthalten. Sonst `NFKC_MAPPING_ERROR`, **sperren** (Master v0.2 §03: bei Mappingfehler blockieren).
10. **K10 Ausdehnungsgrenze.** Ist `len(NFKC(Text)) − len(Text) > max(256, len(Text))`, wird vor der Erkennung **gesperrt** (`NFKC_EXPANSION_LIMIT`). Annahme: Die Feldgrenzen aus §06 gelten zusätzlich für die Ansicht; die Schwelle 256 ist ein Startwert.
11. **K11 Ziffernsystem.** Jede ASCII-Ziffer der Ansicht trägt ihr Herkunftssystem: `ascii`, `nd-<Null-Codepoint>` (z. B. `nd-FF10` vollbreit, `nd-0660` arabisch-indisch, `nd-1D7CE` mathematisch fett), `compat` (No mit Zerlegung, Ausdehnungen) oder `lookalike` (K6). Enthält ein Treffer Ziffern aus mehr als einem System, wird `MIXED_DIGITS` gesetzt. Das Flag ist ein Signal an die Policy und keine eigene Sperre.
12. **K12 Datenhaltung.** Ansicht, Segmenttabelle und Trefferwerte bleiben im Arbeitsspeicher der Anfrage. Nach aussen gehen nur Typ, Originaloffsets und Flags; nie Rohwerte (Master v0.2 Leitplanken, §04).

### 4.3 Beispiele zur Rückrechnung

| Vektor | Original (Ausschnitt) | Treffer in der Ansicht | Originalspanne | Wirkung |
|---|---|---|---|---|
| `vk-email-careof` | `Brief ℅mara@example.org` | `omara@example.org`, beginnt beim `o` von `c/o` | `[6, 23)`, schliesst U+2105 ein | Start mitten in A2 → erweitert |
| `vk-card-quarter` | `Karte ¼242 4242 4242 4242` | `4242 …`, beginnt beim letzten Zeichen von `1⁄4` | `[6, 25)`, schliesst U+00BC ein | Start mitten in A3 → erweitert |
| `vk-phone-digit-stop` | `Tel 079 123 45 6⒎ Danke` | endet vor dem `.` von `7.` | `[4, 17)`, schliesst U+248E ein | Ende mitten in A6 → erweitert |
| `vk-phone-circled` | `079 123 45 ㉑` | endet nach `21` | Segmentende | keine Erweiterung |
| `vk-name-combining` | `Zoe` U+0308 ` Mu` U+0308 `ller` | `Zoë Müller` (10) | `[11, 23)` (12 Codepoints) | Zusammenziehung, Grenzen fallen auf Segmentgrenzen |

Die erweiterte Spanne kann Zeichen enthalten, die nicht zum Identifikator gehören (bei `vk-card-quarter` die Ziffer `1` aus `¼`). Das ist gewollt: Redaktion und Platzhalter decken lieber zu viel ab als zu wenig.

## 5. Erkennung in der Ansicht

Die Erkenner laufen unverändert auf der Ansicht (AHV mit EAN-13, IBAN mit MOD-97, Karte mit Luhn und Präfix/Länge, Telefon CH, E-Mail, Secret-Präfixe, Namensliste). Der Referenzprüfer enthält vereinfachte Fassungen; massgeblich sind die Typdokumente unter `docs/design/recognizers/<gruppe>/`. Überlappungen löst die Regel aus §03 (stärkste Aktion, dann längste Spanne, dann früherer Start).

Annahme zur Reihenfolge in der Pipeline: (1) unsichtbare Zeichen entfernen (Paket `zero-width-unsichtbare-zeichen`), (2) NFKC-Ansicht nach K1–K11, (3) Trennzeichen zusammenfassen (Paket `trennzeichen-leerraum`). Die Gesamtabbildung ist die Verkettung der drei Einzelabbildungen. U+3000 wird erst durch NFKC zu U+0020 und danach vom Trennzeichen-Paket behandelt.

## 6. Fehlalarm-Risiken und Grenzen

| Risiko | Beispiel | Bewertung |
|---|---|---|
| Japanische und chinesische Texte nutzen vollbreite Ziffern regulär | `会議は１０時に始まります。` | Faltung allein erzeugt keinen Treffer; Prüfziffern begrenzen Fehlalarme |
| Arabische, persische, indische Texte nutzen eigene Ziffern | Datum `٢٠٢٦/١٢/١٤` | Erwünschte Erkennung echter Nummern; kein Treffer ohne gültiges Format |
| K6 macht Aufzählungszeichen zu Ziffern | `❶ ❷ ❸` vor einer Zahl | Gering: Leerzeichen trennt, Prüfziffern filtern |
| Erweiterte Spannen redigieren Nachbarzeichen | `¼` vor einer Kartennummer | Akzeptiert (mehr statt weniger redigiert) |
| K10 sperrt Texte mit vielen Ligaturen | wiederholte U+FDFA | Selten; einzelne Vorkommen bleiben unter der Grenze (`vk-neg-salawat`) |
| `MIXED_DIGITS` bei Eingabemethoden, die vollbreit und ASCII mischen | japanische Tastatur | Nur Signal, keine Sperre |

Dokumentierte Grenzen (kein Treffer, Vektor mit `expect: []` und Tag `dokumentierte-grenze`):

- **V8:** `⒎⒌⒍…` ergibt `7.5.6.…`; das AHV-Muster greift nicht. Abhilfe nur über eine eigene Regel „Ziffer-mit-Interpunktion entfernen“ (Offene Punkte).
- **V15:** kombinierende Zeichen auf Ziffern brechen den Ziffernlauf.
- **V16:** `。` als Punkt in E-Mail-Adressen.
- **V17:** Regionalindikatoren `🇨🇭` als Ländercode einer IBAN.
- Kleinbuchstaben in IBAN (`ｃｈ…`) werden in der Referenz nicht erkannt; Fallfaltung ist nicht Teil von NFKC und gehört ins IBAN-Typdokument.

## 7. Laufzeitverhalten

1. Segmentierung: ein Durchlauf; pro Codepoint höchstens `SEGMENT_MAX` = 32 Zeichen NFKC-Arbeit (K2 c). Damit O(n).
2. NFKC pro Segment und Gesamt-NFKC für K7: je O(n).
3. Ziffernfaltung K5/K6: Tabellen-Lookup pro Codepoint, O(n).
4. Rückrechnung K8: O(1) pro Treffer über `seg_of`.
5. Muster ohne verschachtelte unbeschränkte Quantoren; jede Wiederholung ist begrenzt (`{1,64}`, `{12,18}`). Kein katastrophales Backtracking.
6. Messung im Referenzprüfer (adversarielle Mischung aus A1, A2, Z1, V1, V12): 5'000 Codepoints 0.010 s, 20'000 Codepoints 0.038 s, 80'000 Codepoints 0.177 s. Der Prüfer verlangt Faktor < 8 bei vierfacher Länge.

## 8. Testvektoren

Datei: `tests/fixtures/recognizers/evasion/vollbreite-kompatibilitaetsformen.jsonl` (45 Zeilen). Format nach Charter §10.7, Offsets als Codepoints, halboffen, bezogen auf das Original. Zusatzfelder: `technique`, `expect_decision` (`continue` oder `block`), `expect_flags` (Reihenfolge wie im Referenzprüfer).

| Entitätstyp | Positiv | Negativ / Grenze / Sperren |
|---|---|---|
| CH_AHV | 6 (vollbreit, gemischt, tiefgestellt, arabisch-indisch, erweitert arabisch-indisch gemischt, Dingbat) | falsche Prüfziffer, V8 |
| IBAN | 4 (vollbreit, mathematisch fett, LI gemischt, hochgestellt) | V17 |
| CARD | 5 (vollbreit, gemischt, Amex vollbreit, Devanagari, `¼`-Erweiterung) | Luhn ungültig |
| PHONE | 7 (vollbreit, hochgestellt, `㉑`, `⒎`-Erweiterung, arabisch-indisch, Thai, `℡`) | V15, Ausdehnungsbombe |
| EMAIL | 5 (vollbreit, `﹫`, Ligatur, `℅`-Erweiterung, Zusammenziehung) | V16, Segmentgrenze |
| SECRET | 2 (nur `text_parts`, vollbreites Präfix, Ligatur im Rest) | — |
| PERSON | 2 (Zusammenziehung, vollbreit) | — |
| ohne Typ | — | japanischer Satz, Halbbreit-Katakana, Hangul-Jamo, arabisches Datum, Einheiten/Bruch/römische Zahl, einzelne U+FDFA |

Synthetische Werte (Charter §11): AHV `756.1234.5678.97`, `756.0000.0000.02`, `756.9876.5432.17`, `756.1111.2222.39`; IBAN `CH52 0000 0000 0123 4567 8`, `CH45 0000 0000 0987 6543 2`, `LI89 0000 0000 0112 2334 4`; Karten nur öffentliche Testnummern (Visa 4242…4242, Mastercard 5555…4444, Amex 3782…0005); Telefon `+41 79 123 45 67`, `079 123 45 67`, `044 000 00 00`; E-Mail nur `example.com/.org/.net`. Schlüssel nur mit Auslassung: `sk-…`, `AKIA…`, in der Datei getrennt in `text_parts`.

Prüfziffern wurden zusätzlich unabhängig vom Prüfer nachgerechnet (Ziffern über `unicodedata` aus dem Original gewonnen): alle 6 AHV (EAN-13), 4 IBAN (MOD-97) und 5 Karten (Luhn) gültig; die beiden Negativfälle sind absichtlich ungültig (AHV Prüfziffer 8 statt 7, Karte Endziffer 3 statt 2).

## 9. Referenzprüfer

Datei: `spikes/recognizers/evasion/vollbreite-kompatibilitaetsformen/reference.py` (nur Standardbibliothek: `json`, `re`, `sys`, `time`, `unicodedata`, `pathlib`). Er implementiert K1–K11, liest die Vektordatei, vergleicht Spannen, Entscheidung und Flags und führt drei Eigenprüfungen aus: die Längenfälle aus Abschnitt 3 samt Rückrechnung mitten in einer Ausdehnung, einen eingeschleusten Mappingfehler (muss sperren) und die Linearitätsmessung.

Aufruf und tatsächliches Ergebnis (14.12.2026):

```
$ cd /home/user/ai-gateway-privacy-filter
$ python3 spikes/recognizers/evasion/vollbreite-kompatibilitaetsformen/reference.py
unicodedata.unidata_version=15.1.0 python=3.13.18
vectors=45 entity_types=CARD,CH_AHV,EMAIL,IBAN,PERSON,PHONE,SECRET
self_checks=length_cases:9 mapping_fault linearity
OK all expectations met
$ echo $?
0
```

**Unicode-Version:** `unicodedata.unidata_version` = 15.1.0 (Python 3.13.18). NFKC-Ergebnisse für bereits zugewiesene Zeichen ändern sich laut Normalisierungs-Stabilitätsregel nicht; neue Unicode-Versionen fügen aber Zeichen hinzu (z. B. weitere Nd-Ziffernblöcke) — UNVERIFIZIERT (Modellwissen). Produktiv ist die Python- und damit Unicode-Version zu pinnen und im Audit-Kontext der Policy-Version mitzuführen.

## 10. Änderungsvorschläge

- **ÄV-1 (Ziffernfaltung über NFKC hinaus):** §03 nennt nur NFKC. Vorschlag: K5 und K6 als verbindlichen Teil der Analyseansicht aufnehmen. Begründung: NFKC lässt Nd-Ziffern anderer Schriften und Dingbat-Ziffern stehen; ohne Faltung passieren AHV, IBAN und Karten in diesen Schreibweisen die Regeln (Vektoren `vk-ahv-arab`, `vk-ahv-dingbat`, `vk-card-deva`, `vk-phone-thai`).
- **ÄV-2 (Sperrgründe):** §03 Fail closed um „Segmentgrenze überschritten“ (K3) und „Ausdehnungsgrenze überschritten“ (K10) ergänzen.

## 11. Offene Punkte

1. V8 (Ziffer mit Punkt/Klammer, U+2474–249B): eigene Regel oder dokumentierte Grenze? Empfehlung: Folgen von mindestens drei solchen Zeichen als Verschleierungssignal behandeln und sperren; Entscheid durch Security Engineer.
2. Soll `MIXED_DIGITS` bei CH_ID/FINANCIAL-Treffern die Policy-Unsicherheit (`uncertain: block`) auslösen? Empfehlung: nein für MVP, nur Kennzahl im Audit (Metadaten), nach Goldset-Messung neu bewerten.
3. Schwelle K10 (256 / Textlänge) gegen die Feldgrenzen aus §06 abgleichen, sobald diese beziffert sind.
4. Überlappung nach Erweiterung (K8): zwei Treffer, die nach der Erweiterung dasselbe Original-Segment teilen, sind im Referenzprüfer nicht abgedeckt; Auflösung nach §03 im Pipeline-Feinkonzept festlegen.
5. Verkettung der Abbildungen der drei Normalisierungspakete (Abschnitt 5) als ein Normalizer-Port mit gemeinsamer Segmenttabelle spezifizieren (ADR-Kandidat zu H3).
