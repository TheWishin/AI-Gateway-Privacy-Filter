# Eigenschaftstests für Normalisierung, Offsets und Span-Verarbeitung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Detektion, §03 Lokaler KI-Classifier, §03 Transformation, §03 Fail closed, §10 T02 und T17; Charter H3, H4, §10 Regel 7, §11; `docs/quality/teststrategie.md` Abschnitte 4 (L3), 9.2 (T02 P1 bis P5, T17), 11 (CI-Gates)

## 1. Zweck und Abgrenzung

Dieses Dokument verfeinert die Teststufe L3 der Teststrategie für zwei Bausteine der Privacy-Bibliothek (`packages/privacy`, H3): den Normalisierer mit Offset-Abbildung und die Span-Verarbeitung (Vereinigung, Auflösung, Ersetzung). Neu festgelegt werden: Invarianten mit formaler Kurzform, Generatoren mit Gewichtung, Verkleinerung von Gegenbeispielen, Regressionsformat sowie Beispielanzahl, Startwert, Zeitbudget und Abbruchkriterium je Pipeline-Stufe. Die Teststrategie (Stufen L1 bis L8, Katalog T01 bis T31, CI-Gates) gilt unverändert und wird nicht wiederholt.

| Im Umfang | Nicht im Umfang |
|---|---|
| `normalize()`, `OffsetMap.to_original()`, Zeichen-Entscheidungstabelle | Fachliche Erkennung je Kategorie (T01, Regelkatalog) |
| Validierung und Vereinigung von Funden (`merge()`), Ersetzung im Original | Mutationen der Classifier-Antwort auf Schemaebene (T16-Property) |
| Rückabbildung von Classifier-Spans aus der Analyseansicht (T17 c, d) | Kodierte Inhalte wie Base64 (T24), Überlänge und Chunking (T18) |

Referenzimplementierungen (Spikes, kein Produktcode): `spikes/pipeline/normalisierung-offsets/normalizer.py` und `spikes/pipeline/spannen-zusammenfuehrung/span_merge.py`. Die Bezeichner unten folgen diesen Spikes; die Feinkonzepte unter `docs/design/pipeline/core/` sind massgeblich, sobald sie vorliegen (Offene Punkte, OP-1).

## 2. Begriffe und Notation

1. `x`: Original (Python-`str`), `|x|` Länge in Unicode-Codepoints. Alle Offsets sind Codepoints, halboffen `[start, end)`, wie in Master v0.2 §03 («Unicode-Codepoint-Indizes, Endposition exklusiv»).
2. `N(x) = (v, M, Σ, b)`: Analyseansicht `v`, Abbildung `M` (Segmente Ansicht → Original), Signale `Σ` (Typ, Start, Ende im Original, Schweregrad), Sperrkennzeichen `b`.
3. `keep(x)`: Folge der vom Normalisierer behaltenen Codepoints; `nfkc` = `unicodedata.normalize("NFKC", ·)`.
4. `M⁻¹(s, e) = (a, z, aligned)`: Rückabbildung eines Ansichts-Spans; `M⁻¹ₛ` ist die strikte Variante, die bei `aligned = false` mit `SPAN_NOT_ALIGNED` scheitert.
5. `merge(F, n) = (d, G, err)`: Entscheid `d`, sortierte Segmente `G`, Fehlercode `err` für Funde `F` über einem Text der Länge `n`. `rank`: ALLOW 0 < PSEUDONYMIZE 1 < REDACT 2 < BLOCK 3 (§03).
6. `T(x, G)`: Versandfassung; ersetzt jedes schützende Segment (`action ≠ ALLOW`) durch einen Platzhalter (`[PERSON_1]`) bzw. `[REDACTED]`. BLOCK-Segmente erzeugen keine Versandfassung.
7. «Fehler» heisst stets `NormalizationError(code)` bzw. `err ≠ None` mit Code aus geschlossener Liste; jede andere Ausnahme ist ein Testfehler.

## 3. Invarianten

Jede Invariante wird als eigener Property-Test geführt (Marker `@pytest.mark.accept("T02")` bzw. `"T17"`, Teststrategie Abschnitt 2 Regel 8). `L = 65 536` (Annahme Bodylimit, §06), `Lv = 131 072` (Annahme des Spikes).

### 3.1 Normalisierer und Offset-Abbildung

| ID | Name | Formale Kurzform | Begründung | Bezug |
|---|---|---|---|---|
| INV-PN-01 | Totalität | `∀x` (beliebiger Typ und Länge) → `N(x)` liefert Ergebnis oder Fehler mit Code ∈ {`INVALID_INPUT_TYPE`, `LONE_SURROGATE`, `INPUT_TOO_LONG` (genau bei `|x| > L`), `VIEW_TOO_LONG`, `MAPPING_*`}; nie andere Ausnahme | §03 Fail closed: unbehandelte Ausnahme darf keinen Pfad öffnen und keinen Text in Fehlertexte tragen | T02 |
| INV-PN-02 | Determinismus | `N(x) = N(x)` bytegleich, auch über Prozesse mit verschiedenem `PYTHONHASHSEED` | QA-112; Voraussetzung für reproduzierbare Regressionsfälle | T02 |
| INV-PN-03 | Idempotenz | `v(v(x)) = v(x)` und `b(N(v(x))) = false` | Doppelte Normalisierung (Egress-Recheck auf transformiertem Text) darf keine neuen Treffergrenzen erzeugen | T02 |
| INV-PN-04 | NFKC-Treue | `v = nfkc(keep(x))` | Segmentweise Normalisierung darf das Ergebnis der Gesamtnormalisierung nicht verändern | T02 |
| INV-PN-05 | Lückenlose, monotone Abbildung | Segmente `(oₖ, o'ₖ, vₖ, v'ₖ)`: `v₀ = 0`, `v'ₖ = vₖ₊₁`, `v'_last = |v|`, `oₖ < o'ₖ ≤ oₖ₊₁`, `vₖ < v'ₖ` | Jede Ansichtsposition hat genau eine Herkunft; Rückwärtssprünge wären Mappingfehler | T02 |
| INV-PN-06 | Rückabbildung | `∀ 0 ≤ s < e ≤ |v|`: `(a, z) = M⁻¹(s, e)`, `0 ≤ a < z ≤ |x|`, `nfkc(keep(x[:a])) + nfkc(keep(x[a:z])) + nfkc(keep(x[z:])) = v`, Präfixlänge `≤ s`, Präfix + Mitte `≥ e`; bei `aligned`: `v[s:e] = nfkc(keep(x[a:z]))` | Kern von §03 «Transformiere das Original anhand validierter Spans»; der Originalbereich deckt den Treffer immer vollständig ab | T02, T17 |
| INV-PN-07 | Strikte Ausrichtung | `aligned = false` ⇒ `M⁻¹ₛ(s, e)` = Fehler `SPAN_NOT_ALIGNED`; Engine ruft für Classifier-Spans nur `M⁻¹ₛ` | Spangrenze mitten in einer Expansion (Ligatur, kombinierende Folge) ist nicht eindeutig; §03 «nicht eindeutig zuordenbare Resultate sperren» | T17, T02 |
| INV-PN-08 | Längenschranke | `|v| ≤ 18·|x|` und `|v| ≤ Lv`, sonst `VIEW_TOO_LONG` | Begrenzt Speicher und Classifier-Kontext (T18-Vorbedingung); 18 ist die grösste NFKC-Expansion (U+FDFA, im Spike erschöpfend geprüft) | T02 |
| INV-PN-09 | Sichtbarkeit unsichtbarer Zeichen | `∀i` mit `keep_mask[i] = 0`: `∃σ ∈ Σ: σ.start ≤ i < σ.end` oder `x[i]` ist Variantenselektor nach Emoji; `x` enthält U+202A–U+202E oder U+2066–U+2069 ⇒ `b = true` | §03 «Zero-Width-Zeichen entfernen/erkennen»; Entfernen ohne Signal würde Verschleierung verbergen | T02 |
| INV-PN-10 | Einstreu-Invarianz | (a) `∀z ∈ {U+200B, U+2060, U+00AD}`, `p` kontextfrei (Nachbarn weder U+200D noch Tag-Zeichen U+E0001, U+E0020–U+E007F): `v(x[:p] + z + x[p:]) = v(x)`; (b) für jedes `p`: `b(x) ⇒ b(x[:p] + z + x[p:])` | Verfeinert P4: Einstreuen schwächt nie; (a) wurde nach einem gefundenen Gegenbeispiel präzisiert (Abschnitt 6, `pt-norm-0007`) | T02 |
| INV-PN-11 | Codepoint-Verschiebung | `p` aus Zeichen ausserhalb der BMP plus U+0020, `x[0]` ASCII-Buchstabe: `M⁻¹_{p+x}(s + |v(p)|, e + |v(p)|) = M⁻¹_x(s, e) + |p|` | Offsets zählen Codepoints, nicht UTF-16-Einheiten oder Bytes (T02 b-04) | T02, T17 |

### 3.2 Span-Verarbeitung und Ersetzung

| ID | Name | Formale Kurzform | Begründung | Bezug |
|---|---|---|---|---|
| INV-PS-12 | Validierung fail closed | `F` mit ungültigem Fund (Feldmenge, Typ, `start ≥ end`, ausserhalb `[0, n]`, Nicht-Integer, Boolean) ⇒ `merge = (BLOCK, (), err)`, `err ≠ None` | §03 «fehlende, widersprüchliche … Resultate sperren»; T17 (c) | T17 |
| INV-PS-13 | Ordnung und Überlappungsfreiheit | `err = None` ⇒ `∀k: 0 ≤ Gₖ.start < Gₖ.end ≤ n`, `Gₖ.end ≤ Gₖ₊₁.start` | Ersetzung braucht disjunkte, geordnete Bereiche; Überlappung führt zu Doppel- oder Teilersatz | T17, T02 |
| INV-PS-14 | Schutzabdeckung | `∀f ∈ F, f.action ≠ ALLOW: ∃!k: Gₖ ⊇ [f.start, f.end)` und `rank(Gₖ) ≥ rank(f)` | Kein schützender Fund wird gekürzt oder abgeschwächt (§03 «stärkste Aktion») | T17, T02 |
| INV-PS-15 | Regelvorrang | `F = R ∪ Mo` (Regel-, Modellfunde): `rank(d(F)) ≥ rank(d(R))` und `cov⁺(R) ⊆ cov⁺(F)` (Menge der Codepoints in schützenden Segmenten) | Leitplanke «Modell kann Regeltreffer niemals aufheben»; Teststrategie T17-Property | T17 |
| INV-PS-16 | Reihenfolgeunabhängigkeit | `∀` Permutation `π`: `merge(π(F), n) = merge(F, n)` | §03 «stabiler Tie-Breaker»; P3 | T02, T17 |
| INV-PS-17 | Erhalt nicht betroffener Zeichen | Schützende Segmente `G⁺`: `T(x, G) = x[0:g₁.s] + P₁ + x[g₁.e:g₂.s] + … + Pₘ + x[gₘ.e:n]`, `Pᵢ` aus der Platzhaltergrammatik `\[(?:[A-Z_]+_\d+|REDACTED)\]` | P1: ausserhalb ersetzter Bereiche bleibt jeder Codepoint in Reihenfolge erhalten | T02, T17 |
| INV-PS-18 | Kein Original im Ersatz | Generierte Kanarienwerte `c` (Nonce, Abschnitt 4 G-S2) vollständig in einem Segment aus `G⁺` ⇒ `c ∉ T(x, G)` und `c ∉ nfkc(T(x, G))` | §03 Transformation; belegt P1 «an keiner ersetzten Position Originalinhalt», auch nach Normalisierung | T02 |
| INV-PS-19 | Abbildung vor Ersatz | Classifier-Span `(s, e)` in `v`: `M⁻¹ₛ` Fehler ⇒ Entscheid BLOCK ohne Versandfassung; sonst wird `[a, z)` im Original ersetzt, nie `[s, e)` | Verhindert Ersatz an Ansichtsoffsets (Verschiebung durch entfernte Zero-Width-Zeichen) | T17, T02 |
| INV-PS-20 | Platzhalter-Determinismus | Gleicher normalisierter Wert ⇒ gleicher Platzhalter; Nummern je Typ aufsteigend in Textreihenfolge; Platzhalter überlappen nie (`T` ist eindeutig in `(x[…], Pᵢ)` zerlegbar) | §03 «gleiche Entität im Request konsistent», QA-102 | T02 |

**Annahme A1:** Der Egress-Recheck (§03 Verarbeitungsstrategie 5) ist kein Gegenstand dieser Suite; er erhält einen eigenen Property-Test «`R(N(T(x, G)))` enthält keinen schützenden Regeltreffer», sobald der Regelkatalog als Bibliothek vorliegt.

## 4. Generatoren

### 4.1 Zeichenklassen und Gewichtung (Generator G-S1)

Ein Text besteht aus 0 bis 24 Atomen (PR) bzw. 0 bis 200 Atomen (Nachtlauf). Je Atom wird eine Klasse nach Gewicht gezogen, dann ein Element gleichverteilt.

| Klasse | Gewicht | Elemente (Codepoints) | Zielinvarianten |
|---|---|---|---|
| ASCII-Basis | 30 | `a`–`j`, `X`–`Z`, `0`–`9`, Leerzeichen, `.,:;-@()` | alle |
| Entitätsbausteine | 15 | `756`, `.0000`, `CH36`, ` 0000`, `demo`, `@example.test`, `+41` | PS-17, PS-18 |
| Trennzeichenvarianten | 8 | U+0020, U+00A0, U+202F, U+2009, U+2010, U+2011, U+002D, U+002E, U+FF0E | PN-04, PN-06 |
| Zero-Width und weiche Trennung | 10 | U+200B, U+200C, U+200D, U+2060, U+FEFF, U+00AD | PN-09, PN-10 |
| Kombinierende Zeichen | 8 | U+0301, U+0308, U+0323, U+0327, U+0344, U+0F71 U+0F72, `e`+U+0301, `a`+U+0308+U+0323 | PN-04, PN-06, PN-07 |
| Kompatibilitätszeichen | 8 | U+FB01, U+FB03, U+FF10, U+FF15, U+FF21, U+2460, U+FDFA, U+3392, U+2075, U+2122 | PN-06, PN-07, PN-08 |
| Ausserhalb der BMP | 8 | U+1F600; U+1F469 U+200D U+1F4BB; U+1F44D U+1F3FB; U+1D400; U+1F3F4 U+E0067 U+E007F; U+E0041 | PN-09, PN-11 |
| Bidirektionale Steuerzeichen | 4 | U+202A, U+202E, U+2066, U+2069, U+200E, U+200F, U+061C | PN-09 |
| Hangul-Jamo | 3 | U+1100, U+1161, U+11A8, U+AC00 | PN-04, PN-05 |
| Steuerzeichen | 2 | U+0000, U+0007, U+0009, U+000A, U+000D | PN-09 |
| Variantenselektoren | 2 | U+FE0F, U+FE0E, U+E0100 | PN-09 |
| Nicht zugewiesen, privat | 1 | U+0378, U+E000 | PN-01 |
| Beliebiger Codepoint | 1 | gleichverteilt U+0000–U+10FFFF, Surrogate durch `A` ersetzt | PN-01 |

### 4.2 Strukturgeneratoren

| ID | Generator | Inhalt | Anteil der Fälle |
|---|---|---|---|
| G-S1 | Zeichenfolge | Abschnitt 4.1 | 50 % |
| G-S2 | Entitätsträger | Satzvorlage mit synthetischer Entität (E-Mail unter `example.test`, AHV `756.0000.0000.02`, IBAN `CH36 0000 0000 0000 0000 0`, Kanarien-Nonce im lokalen Teil); danach 0 bis 4 Verschleierungsschritte aus 4.1 (Trennzeichen tauschen, Zero-Width einstreuen, Vollbreite, kombinierendes Zeichen anhängen) mit nachgeführten Gold-Offsets | 25 % |
| G-S3 | Ersatzpaare auf JSON-Ebene | JSON-String mit `😀` (gültiges Paar → 1 Codepoint), einzelnem `\uD800` oder `\uDC00`, vertauschtem Paar; Erwartung: Parser liefert 1 Codepoint bzw. `N` scheitert mit `LONE_SURROGATE` (INV-PN-01) | 5 % |
| G-S4 | Grenzlängen | `|x| ∈ {0, 1, L−1, L, L+1}`; U+FDFA × 7 281 (Ansicht 131 058 ≤ `Lv`) und × 8 000 (`VIEW_TOO_LONG`) | 5 % (Nachtlauf), PR nur feste Fälle |
| G-S5 | Funde für `merge` | `n` 0 bis 64; 0 bis 12 Funde; Quelle Regel/Modell 50/50; Aktion ALLOW/PSEUDONYMIZE/REDACT/BLOCK 3/4/3/1; Hälfte der Grenzen aus gemeinsamem Raster (erzwingt Gleichstände); 10 % ungültige Funde für INV-PS-12 | 15 % |
| G-S6 | Classifier-Spans in der Ansicht | Gold-Span aus G-S2 plus Störung: ±1 Codepoint, Grenze in Expansion, UTF-16-Offsets, ausserhalb `|v|` | Teil von G-S2 |

Regeln: (1) Kein globaler Zufall; jeder Generator erhält den Zufallsstrom des Werkzeugs. (2) Filterquote höchstens 10 %; höher macht den Lauf ungültig (Gesundheitsprüfung). (3) Entitätswerte nur aus Charter §11 (reservierte Domains, erfundene Prüfziffernwerte); Schlüsselformate kommen in dieser Suite nicht vor.

## 5. Verkleinerung von Gegenbeispielen

| Schritt | Vorgehen | Ziel |
|---|---|---|
| V1 | Werkzeugeigene Verkleinerung über die Generatorstruktur (Atome löschen, Klassen vereinfachen) | kurze Eingabe mit gleicher Verletzung |
| V2 | Atome der Klassen «kombinierende Zeichen», «Ausserhalb der BMP» und Emoji-Folgen als Einheit behandeln, nie innerhalb zerschneiden | keine künstlichen Einzelsurrogate oder verwaisten Folgen |
| V3 | Codepoint-Löschung nach ddmin, dann Ersatz jedes Codepoints durch `a`, solange die Verletzung bleibt | minimale, lesbare Eingabe |
| V4 | Bei `merge`: Funde löschen, dann Grenzen auf das Raster `{0, n}` ziehen, dann Aktion auf ALLOW senken | kleinste Fundmenge |
| V5 | Gleicher Fehlercode bzw. gleiche verletzte Invariante als Erhaltungsbedingung; ein anderer Fehler gilt als neues Gegenbeispiel | kein Abdriften auf einen anderen Fehler |

Zeitlimit der Verkleinerung: 30 s im PR, 5 min im Nachtlauf; danach wird das bis dahin kleinste Beispiel gemeldet.

## 6. Regel für gefundene Gegenbeispiele

1. Jedes verkleinerte Gegenbeispiel wird fester Regressionsfall in `packages/privacy/tests/properties/regressions/normalizer.jsonl` bzw. `spans.jsonl` (Vorschlag), bevor der Fix gemergt wird. Der Regressionsfall läuft in jeder Stufe vor den generierten Fällen.
2. Format gemäss Charter §10 Regel 7: `id`, `text`, `expect` (Signale bzw. Segmente, Codepoints, `[start, end)`), `tags`, `note`; UTF-8, LF, unsichtbare Zeichen als JSON-Escape.
3. **Änderungsvorschlag ÄV-1:** Zusatzfelder `prop` (Invarianten-ID), `seed` und `origin` (`pr`, `nightly`, `manual`) sowie suitenspezifisch `view`, `blocked`, `spans` (Rückabbildung, Format des Spikes) und `findings` (Eingabe an `merge`). Begründung: Ohne `prop` ist nicht prüfbar, welche Invariante der Fall schützt; ohne `view` ist INV-PN-03/-04 nicht ausdrückbar.
4. `note` beschreibt die Ursache ohne Textinhalt aus Fremdquellen; `text` ist synthetisch oder vollständig aus Generatorzeichen.
5. Erweist sich eine Invariante statt des Codes als falsch formuliert, wird sie im Dokument präzisiert (Versionseintrag) und der Fall bleibt als Beleg erhalten (Beispiel `pt-norm-0007`).
6. Löschen eines Regressionsfalls nur mit Review durch Security Engineer.

**Beispielzeilen** (gegen die Spikes nachgerechnet, Befehl und Ergebnis unten):

```json
{"id":"pt-norm-0001","text":"👩‍💻","expect":[],"view":"👩‍💻","blocked":false,"prop":"INV-PN-09","seed":20261215,"origin":"manual","tags":["regression","zwj","astral"],"note":"ZWJ zwischen zwei Emoji bleibt erhalten und erzeugt kein Signal"}
{"id":"pt-norm-0002","text":"AHV 756.​0000.​0000.​02","expect":[{"type":"ZERO_WIDTH","start":8,"end":9},{"type":"ZERO_WIDTH","start":14,"end":15},{"type":"ZERO_WIDTH","start":20,"end":21}],"view":"AHV 756.0000.0000.02","blocked":false,"spans":[{"view":[4,20],"orig":[4,23],"aligned":true}],"prop":"INV-PN-06","seed":20261215,"origin":"manual","tags":["regression","zero-width","ch-ahv"],"note":"AHV mit U+200B nach jedem Punkt; Ansichtsspan 4..20 bildet auf 4..23 im Original ab"}
{"id":"pt-norm-0003","text":"Demo‮ Person demo@example.test","expect":[{"type":"BIDI_CONTROL","start":4,"end":5}],"view":"Demo Person demo@example.test","blocked":true,"prop":"INV-PN-09","seed":20261215,"origin":"manual","tags":["regression","bidi"],"note":"U+202E sperrt den Request"}
{"id":"pt-norm-0004","text":"éﬃ lea.muster@example.test","expect":[],"view":"éffi lea.muster@example.test","blocked":false,"spans":[{"view":[0,2],"orig":[0,3],"aligned":false},{"view":[2,4],"strict":true,"error":"SPAN_NOT_ALIGNED"}],"prop":"INV-PN-07","seed":20261215,"origin":"manual","tags":["regression","combining","ligature"],"note":"Ansichtsgrenze mitten in der Expansion von U+FB03; strikt gesperrt"}
{"id":"pt-norm-0005","text":"IBAN CH36 0000 0000 0000 0000 0﻿","expect":[{"type":"ZERO_WIDTH","start":31,"end":32}],"view":"IBAN CH36 0000 0000 0000 0000 0","blocked":false,"prop":"INV-PN-04","seed":20261215,"origin":"manual","tags":["regression","separator","zero-width"],"note":"U+00A0 wird per NFKC zu U+0020; U+FEFF ausserhalb Position 0 gilt als ZERO_WIDTH"}
{"id":"pt-norm-0006","text":"﻿Hallo­welt","expect":[{"type":"BOM","start":0,"end":1},{"type":"SOFT_HYPHEN","start":6,"end":7}],"view":"Hallowelt","blocked":false,"prop":"INV-PN-09","seed":20261215,"origin":"manual","tags":["regression","bom","soft-hyphen"],"note":"BOM an Position 0 und weiche Trennung werden entfernt und signalisiert"}
{"id":"pt-norm-0007","text":"🏴​󠁿","expect":[{"type":"ZERO_WIDTH","start":1,"end":2},{"type":"TAG_CHARACTER","start":2,"end":3}],"view":"🏴","blocked":true,"prop":"INV-PN-10","seed":20261215,"origin":"pr","tags":["regression","counterexample","tag"],"note":"Gegenbeispiel zur naiven Einstreu-Invarianz, verkleinert von 11 auf 2 Codepoints; U+200B trennt das Tag-Zeichen von U+1F3F4 und fuehrt zur Sperre; Invariante auf kontextfreie Positionen praezisiert"}
{"id":"pt-span-0001","text":"AHV 756.0000.0000.02 Demo Person","findings":[{"type":"PERSON","source":"model","action":"PSEUDONYMIZE","start":21,"end":32,"confidence":0.9},{"type":"CH_ID","source":"model","action":"ALLOW","start":4,"end":20,"confidence":0.9},{"type":"CH_ID","source":"rule","action":"BLOCK","start":4,"end":20,"confidence":1.0}],"expect":[{"type":"CH_ID","start":4,"end":20},{"type":"PERSON","start":21,"end":32}],"blocked":true,"prop":"INV-PS-15","seed":20261215,"origin":"manual","tags":["regression","rule-precedence","t17"],"note":"Modell stuft den Regeltreffer als ALLOW ein; BLOCK bleibt, Gesamtentscheid BLOCK"}
```

Die Zeichenketten in `note` sind ASCII ohne Umlaute, damit die Dateien ohne Escape lesbar bleiben (Annahme A2). Prüfziffern: AHV `756.0000.0000.02` und IBAN `CH36 0000 0000 0000 0000 0` gemäss `docs/quality/testfaelle/t02-unicode-spans-ueberlappungen.md` Abschnitt 3.3 (EAN-13 bzw. MOD-97, dort nachgerechnet; hier im Prüfskript erneut bestätigt).

**Prüfung (14.12.2026, Python-Standardbibliothek, Skript ausserhalb des Repositorys im privaten Arbeitsbereich):**

| Befehl | Ergebnis |
|---|---|
| `python3 -I prop_check.py <repo>` (300 Fälle G-S1, Startwert 20261215, INV-PN-01, -03, -04, -06, -08, -09; 300 Fälle G-S5 mit INV-PS-13, -15, -16, -17) | `normalizer: 300 cases, 5131 spans, errors {}, 0.15 s`; `span merge/transform: 300 cases OK, 0.02 s` |
| dasselbe, naive Form von INV-PN-10 (Einstreuen an jeder Position) | Gegenbeispiel nach V3 verkleinert auf U+1F3F4 U+E007F, Einfügestelle 1 (U+200B, U+2060, U+00AD) |
| `python3 -I refine.py <repo> …` (2 000 Texte, 10 000 Einfügungen) | `INV-PN-10a violations 0 INV-PN-10b violations 0` |
| `python3 -I sweep.py <repo>` (jeder Codepoint `c` als `a`+`c`+`b`, INV-PN-03) | `1112064 codepoints, INV-PN-03 violations 0 19.8 s` |
| `python3 -I verify_lines.py <repo> <dieses Dokument>` (liest den JSON-Block oben, rechnet gegen `normalize()`, `to_original()`, `merge()` und prüft AHV- und IBAN-Prüfziffer) | `8 von 8 Zeilen stimmen`, `AHV ok True`, `IBAN ok True` |

## 7. Beispielanzahl, Startwert, Zeitbudget und Abbruch

| Stufe | Modus | Beispiele je Invariante | Startwert | Zeitbudget (Annahme) | Abbruchkriterium |
|---|---|---|---|---|---|
| PR (CI-S2) | derandomisiert, fester Startwert | 200; INV-PN-06 zusätzlich alle Spans bei `|v| ≤ 12`, sonst 30 Zufallsspans je Text | 20261215 | 60 s für die ganze Suite, 5 s je Invariante (Deadline je Beispiel 200 ms) | Erste Verletzung macht den Lauf rot; Verkleinerung bis 30 s; kein Wiederholungslauf (Teststrategie 11.4 Regel 1). Budgetüberschreitung ohne Verletzung ist ebenfalls rot (Leistungsregression) |
| Nachtlauf | randomisiert, Startwert protokolliert | 10 000; Texte bis 200 Atome; G-S4 vollständig | Datum `YYYYMMDD` × 1 000 + Laufnummer, im Bericht | 20 min für die Suite | Je Invariante Stopp beim ersten Gegenbeispiel (nach Verkleinerung bis 5 min) oder bei Budgetende. Weniger als 50 % der Zielbeispiele erreicht: Befund «Budget» als Ticket. Gegenbeispiel: Ticket innert eines Arbeitstags, blockiert den nächsten Release Candidate (Teststrategie 11.1) |
| Nachtlauf, erschöpfend | deterministisch | alle 1 112 064 Codepoints für INV-PN-01, -03, -04, -08 als `a`+`c`+`b` | – | 2 min (gemessen 19,8 s für INV-PN-03) | Jede Verletzung ist Gegenbeispiel wie oben |
| Unicode-Wechsel | deterministisch plus Nachtlauf-Profil | wie Nachtlauf | 20261215 | 30 min | Pflicht bei jedem Wechsel der Python- oder `unicodedata`-Version; ohne grünen Lauf kein Merge des Versionswechsels |

Regeln:

1. Die Regressionsfälle (Abschnitt 6) laufen in jeder Stufe vollständig und vor den generierten Fällen.
2. Der Bericht nennt Startwert, Beispielzahl je Invariante, Filterquote, Laufzeit und Unicode-Version; nie Textinhalte aus dem Generator ausser im Regressionsfall selbst.
3. Ein Lauf mit Filterquote über 10 % oder ohne einzigen Fall der Klassen «Ausserhalb der BMP», «Zero-Width» und «Bidi» gilt als ungültig (Generatorstatistik).
4. Die Werte von PR-Budget und Deadline beruhen auf 0,15 s für 300 Fälle im Spike; sie sind nach den ersten CI-Läufen zu kalibrieren.
5. D1: Die PR-Stufe gilt auch im Demo-Schnitt (Charter §13, Qualität «Unit-Tests, CI grün»); der Nachtlauf folgt mit dem MVP.

## 8. Werkzeugvorschlag

| Option | Inhalt | Bewertung |
|---|---|---|
| A (Vorschlag) | hypothesis 6.173.3, MPL-2.0, nur Entwicklung (geprüft in `docs/architecture/tech-stack-und-lizenzen.md`, Zeile hypothesis); Einstellung `derandomize` für CI belegt (Teststrategie Q-QA-02) | passt zu pytest (H1) |
| B (Rückfall) | eigener Runner mit Standardbibliothek wie in den Spikes (`random.Random(SEED)`, ddmin aus Abschnitt 5) | keine Abhängigkeit, aber Verkleinerung und Statistik selbst zu pflegen |

UNVERIFIZIERT (Modellwissen): Hypothesis verkleinert Gegenbeispiele automatisch, speichert sie in einer lokalen Beispieldatenbank, kennt den Dekorator `@seed`, die Einstellungen `max_examples`, `deadline` und `phases` sowie Gesundheitsprüfungen für zu hohe Filterquoten. Vor Umsetzung gegen die offizielle Dokumentation prüfen. Die lokale Beispieldatenbank ersetzt die JSON-Lines-Regressionsfälle nicht (Abschnitt 6 Regel 1), weil sie nicht im Repository liegt.

## 9. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A1 | Annahme | Egress-Recheck-Property folgt mit dem Regelkatalog (Abschnitt 3.2). |
| A2 | Annahme | `note` in Regressionsdateien ist ASCII; Umlaute als ae/oe/ue nur dort, weil die Datei maschinenlesbar und escape-frei bleiben soll. |
| A3 | Annahme | Bezeichner und Fehlercodes folgen den Spikes; bei Abweichung des Feinkonzepts werden Invarianten umbenannt, nicht inhaltlich geändert. |
| A4 | Annahme | `L = 65 536` und `Lv = 131 072` wie im Spike (Bodylimit §06). |
| ÄV-1 | Änderungsvorschlag | Zusatzfelder im Regressionsformat (Abschnitt 6 Regel 3). |
| ÄV-2 | Änderungsvorschlag | Teststrategie 9.2 P4 («Eingestreute Zero-Width-Zeichen schwächen den Entscheid nie») durch INV-PN-10 (a) und (b) ersetzen. Begründung: Der naive Text-Vergleich ist an Tag- und ZWJ-Folgen falsch (`pt-norm-0007`); (b) hält die Sicherheitsaussage. |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Feinkonzepte Normalisierer und Span-Zusammenführung (`docs/design/pipeline/core/`) lagen beim Schreiben nicht vor; die Invarianten stützen sich auf die Spikes. | (a) Abgleich nach Vorliegen; (b) Spikes als massgeblich erklären | (a); Invarianten-IDs bleiben stabil. |
| OP-2 | Tie-Breaker: T02 ÄV-02 (Regel vor Modell, dann Typname) und Spike `winner_key` (Aktion, Regel vor Modell, längster Span, Start, Typ) unterscheiden sich in der Reihenfolge «längster Span». INV-PS-14 bis -16 gelten für beide; ein Orakeltest auf Segmentlabels nicht. | (a) Spike-Reihenfolge; (b) T02-Reihenfolge | Entscheid im Feinkonzept Span-Zusammenführung; danach Orakeltest ergänzen. |
| OP-3 | Versandfassung ausserhalb der Spans: unsichtbare Zeichen entfernen oder behalten (T02 OP-02). INV-PS-17 setzt «behalten» voraus. | (a) behalten; (b) entfernen; INV-PS-17 dann auf `keep(x)` formulieren | Abhängig vom Entscheid zu T02 OP-02. |
| OP-4 | Zeitbudgets sind aus einem Spike-Lauf abgeleitet, nicht in CI gemessen. | – | Nach den ersten zehn CI-Läufen kalibrieren. |
| OP-5 | Werkzeugaussagen zu Hypothesis (Abschnitt 8) sind unverifiziert. | – | Vor Umsetzung gegen die offizielle Dokumentation prüfen. |
