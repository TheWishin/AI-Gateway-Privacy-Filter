# Erkennungstyp CH_MWST: Schweizer MWST-Nummer (UID mit Zusatz MWST/TVA/IVA)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Datenklassen (CH_ID «andere behördliche Identifikatoren», Default BLOCK), §03 Detektion (Regex plus Prüfsummen, heuristischer Treffer, Überlappung), P03 (DE/EN/FR); Team-Charter §10, §11

Rolle: Entwickler für regelbasierte Erkennung

## 1. Zweck und Dateien

Der Baustein erkennt die Schweizer Mehrwertsteuernummer, wie sie auf Rechnungen, Offerten und Lieferscheinen steht. Er ist eigenständig: Die UID-Prüfziffer ist im Referenzprüfer selbst implementiert, es gibt keine Abhängigkeit vom UID-Baustein.

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/ch/mwst-nummer.md` | dieses Dokument |
| `tests/fixtures/recognizers/ch/mwst-nummer.jsonl` | 57 synthetische Testvektoren |
| `spikes/recognizers/ch/mwst-nummer/reference.py` | Referenzprüfer (nur Standardbibliothek) |

## 2. Definition

1. Die MWST-Nummer ist die Unternehmens-Identifikationsnummer (UID) eines MWST-pflichtigen Unternehmens mit dem Zusatz «MWST» (DE), «TVA» (FR) oder «IVA» (IT). Format laut ESTV: `CHE-123.456.789 MWST`. [Q1]
2. Die UID besteht aus dem Präfix `CHE` und einer neunstelligen Nummer; die neunte Ziffer ist eine Prüfziffer. [Q2]
3. Die englische Abkürzung «VAT» ist laut ESTV als Zusatz nicht erlaubt. [Q1] Sie kommt auf englischsprachigen Rechnungen trotzdem vor und wird deshalb erkannt (Annahme: Erkennung richtet sich nach tatsächlicher Schreibweise, nicht nach Zulässigkeit).
4. Ein **CH_MWST-Span** ist entweder (a) UID-Kern plus angrenzender Zusatz als ein Span oder (b) der UID-Kern allein, wenn ein MWST-Kontextwort davor steht.
5. Nicht CH_MWST: reine UID ohne Zusatz und ohne Kontextwort (Sache des UID-Bausteins), ausländische Umsatzsteuernummern, MWST-Beträge und -Sätze, die Liechtensteiner fünfstellige MWST-Nummer.

Typname `CH_MWST` ist eine **Annahme**; die Spezifikation nennt nur die Datenklasse CH_ID und im Policy-Beispiel den Typ `CH_AHV`.

## 3. Formate und Schreibvarianten

| Nr. | Form | Beispiel (synthetisch) | Erkannt | Regel |
|---|---|---|---|---|
| F1 | ESTV-Standard | `CHE-123.456.788 MWST` | ja | R1 |
| F2 | kompakt | `CHE123456788MWST` | ja | R1 |
| F3 | Leerzeichen | `CHE 808 080 805 TVA` | ja | R1 |
| F4 | Zusatz vorangestellt | `MWST CHE-121.212.123` | ja | R1 |
| F5 | Zusatz vor und nach | `MWST CHE-987.654.326 MWST` | ja, ein Span | R1 |
| F6 | Kontextwort, kein Zusatz | `MWST-Nr.: CHE-123.456.788` | ja, nur Kern | R1 |
| F7 | ohne `CHE`, gepunktet | `MWST-Nummer: 123.456.788` | ja, nur mit Kontextwort oder Zusatz und gültiger Prüfziffer | R2 |
| F7a | ohne `CHE`, Leerzeichen oder Apostroph | `MWST-Nr. 123 456 788` | wie F7 (einheitliches Trennzeichen) | R2 |
| F8 | Altformat sechsstellig | `MWST-Nr. 123 456` | heuristisch | R4 |
| F9 | ohne `CHE`, kompakt | `VAT number 123456788` | nein | Grenze |

Die ESTV führt F1, F2 (mit `MWST`, `TVA` oder `IVA`), F3, F6 (auch kompakt `CHE123456789`) und F7 ausdrücklich als Schreibweisen auf. [Q1] F7a ist keine ESTV-Schreibweise; sie wird erkannt, weil sie eine naheliegende Umgehung von F7 ist.

### 3.1 Altformat (bis Ende 2013)

| Punkt | Sachstand | Quelle |
|---|---|---|
| Ablösung | Die UID mit Zusatz «MWST» ersetzt die frühere sechsstellige MWST-Nummer. Bis Ende 2013 waren beide gültig, ab 01.01.2014 nur noch die UID. | [Q3] (nur über Suchindex-Auszug, Direktabruf leitet um) |
| Prüfziffer im Altformat | nicht bekannt | UNVERIFIZIERT (Modellwissen) |
| Liechtenstein | verwendet eine fünfstellige MWST-Nummer (Stand der Quelle 2010; heutiger Stand UNVERIFIZIERT (Modellwissen)) | [Q3] |

Entscheid: Das Altformat wird **heuristisch** erkannt (Regel R4), aber nur direkt nach einem ausdrücklichen Nummern-Kontextwort (`MWST-Nr.`, `N° TVA`, `No. IVA`, `VAT No.` usw.). Ohne Kontextwort sind sechs Ziffern nicht von Beträgen, Postfachnummern oder Artikelnummern zu unterscheiden. Begründung für die Erkennung: §03 verlangt, ähnlich aussehende Werte nicht automatisch freizugeben; Altnummern stehen noch in Archivdokumenten.

### 3.2 Abgrenzung zu ausländischen Umsatzsteuernummern

| Land | Typische Form | Verwechslungsgefahr | Verhalten |
|---|---|---|---|
| DE | `DE` + 9 Ziffern | gleiche Ziffernzahl | kein `CHE` → kein Treffer |
| FR | `FR` + 2 Zeichen + 9 Ziffern | Kontextwort «TVA» | kein `CHE` → kein Treffer |
| IT | `IT` + 11 Ziffern | Kontextwort «IVA» | kein `CHE` → kein Treffer |
| AT | `ATU` + 8 Ziffern | heisst in Österreich auch «UID» | kein `CHE` → kein Treffer |
| LI | fünfstellige MWST-Nummer | Kontextwort «MWST-Nr.» | 5 Ziffern ≠ 6 → kein Treffer |

Die Länderformate sind UNVERIFIZIERT (Modellwissen) und dienen hier nur als Negativbeispiele. Die Erkennung dieser Nummern ist nicht Teil dieses Pakets (siehe Offene Punkte).

## 4. Prüfziffernverfahren

Modulo 11 über die ersten acht Ziffern nach eCH-0097 V5.1, Abschnitt 2.4.2. [Q2]

1. Ziffern 1 bis 8 mit den Gewichten 5, 4, 3, 2, 7, 6, 5, 4 multiplizieren.
2. Produkte addieren, Summe durch 11 teilen, Rest bestimmen.
3. Prüfziffer = 11 − Rest.
4. Rest 0 (Ergebnis 11) → Prüfziffer 0.
5. Ergebnis 10 → Nummer wird nicht vergeben, ungültig.

### 4.1 Nachrechnung

**Beispiel A: CHE-123.456.788** (in mwst-pos-01, -05, -11, -13, -14)

| Stelle | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Ziffer | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| Gewicht | 5 | 4 | 3 | 2 | 7 | 6 | 5 | 4 |
| Produkt | 5 | 8 | 9 | 8 | 35 | 36 | 35 | 32 |

Summe 168; 168 = 15 × 11 + 3; Rest 3; 11 − 3 = **8**. Gültig.

**Beispiel B: CHE-110.011.000** (Rest 0, in mwst-pos-08, mwst-ev-lb-03)

Produkte: 1×5 + 1×4 + 0×3 + 0×2 + 1×7 + 1×6 + 0×5 + 0×4 = 5 + 4 + 7 + 6 = 22; 22 = 2 × 11 + 0; Rest 0 → Prüfziffer **0**.

**Beispiel C: CHE-456.456.450** (Ergebnis 10, in mwst-edge-02)

4×5 + 5×4 + 6×3 + 4×2 + 5×7 + 6×6 + 4×5 + 5×4 = 20 + 20 + 18 + 8 + 35 + 36 + 20 + 20 = 177; 177 = 16 × 11 + 1; 11 − 1 = 10 → nie vergeben, `checksum: impossible`.

**Beispiel D: CHE-123.456.789** (ESTV-Formatbeispiel, in mwst-edge-01): gleiche ersten acht Ziffern wie A, richtige Prüfziffer wäre 8 → `checksum: invalid`.

**Kontrolle gegen die Quelle:** eCH-0097 rechnet `10932255` → Summe 109, Rest 10, Prüfziffer 1. Der Referenzprüfer reproduziert diesen Wert als Selbsttest.

Weitere verwendete Nummern (vom Prüfer nachgerechnet): 987.654.32**6** (Summe 192, Rest 5), 555.666.77**7** (213, Rest 4), 202.020.20**4** (40, Rest 7), 808.080.80**5** (160, Rest 6), 121.212.12**3** (52, Rest 8).

Synthetik: Alle Nummern sind nach Mustern gebildet und rechnerisch gültig. Ob eine gültige Nummer real vergeben ist, wurde bewusst nicht im UID-Register abgefragt (keine externen Anfragen mit Kennungen). **Annahme:** Mustern wie 123.456.788 ist keine Firma zuzuordnen; nicht geprüft.

## 5. Erkennungsverfahren

### 5.1 Analyseansicht

Die Erkennung läuft auf einer Analyseansicht mit Offset-Abbildung auf das Original (§03 Detektion):

1. Zero-Width-Zeichen (U+200B, U+200C, U+200D, U+2060, U+FEFF), weiches Trennzeichen (U+00AD) sowie alle übrigen Formatzeichen (Unicode-Kategorie Cf, z. B. Bidi-Marken U+200E/U+200F, unsichtbare Operatoren U+2061 bis U+2064) und nicht-spacende Zeichen (Kategorie Mn, z. B. kombinierender Überstrich U+0336, Variantenselektoren) entfernen.
2. Strichvarianten (U+2010 bis U+2014, U+2212) → `-`; typografische Apostrophe → `'`; Zeilen- und Absatztrenner (U+2028, U+2029, U+0085, VT, FF) → Zeilenumbruch.
3. Jeden übrigen Codepoint einzeln NFKC-normalisieren (Vollbreite, geschützte Leerzeichen).
4. Spans werden über die Indexabbildung auf das Original zurückgerechnet; Start = Original des ersten, Ende = Original des letzten Ansichtszeichens plus 1.

### 5.2 Regeln

| Regel | Muster auf der Ansicht (vereinfacht) | Bedingung | Span | Prüfziffer-Zustand |
|---|---|---|---|---|
| R1 | `CHE` + `[ -]{0,3}` + `\d{3}` + SEP + `\d{3}` + SEP + `\d{3}` | Zusatz direkt danach oder davor | Zusatz + Kern (+ Zusatz) | valid / invalid / impossible |
| R1 | wie oben | kein Zusatz, Kontextwort in 40 Zeichen davor | nur Kern | valid / invalid / impossible |
| R2 | `\d{3}T\d{3}T\d{3}` ohne `CHE`, T einheitlich `.`, Leerzeichen oder `'` | gültige Prüfziffer, keine Währung davor oder danach, keine angrenzende Zifferngruppe, Zusatz danach oder Kontextwort davor | Kern (+ Zusatz) | nur valid |
| R4 | Nummern-Kontextwort + `\d{3}[ .]?\d{3}` | keine Folgeziffer und keine weitere Zifferngruppe (kein Teilspan längerer Nummern), kein `%` | nur die sechs Ziffern | legacy |

Details:

1. SEP = `[ .\-'\t\r\n]{0,3}`; Zusatz-Abstand danach `[ \-\t\r\n]{0,3}`, davor ebenso, aber **ohne Doppelpunkt**: `TVA CHE-…` ist Zusatz, `TVA : CHE-…` ist Kontextwort.
2. Zusatz = `MWST|TVA|IVA|VAT`, Gross-/Kleinschreibung egal, kein Buchstabe direkt davor oder danach (`PRIVAT`, `IVAN`, `MWSTX` scheiden aus).
3. Wortgrenze vor `CHE`: kein Buchstabe und keine Ziffer direkt davor.
4. Reihenfolge: R1, dann R2, dann R4; spätere Regeln überspringen Bereiche, die schon belegt sind.
5. Kontextfenster werden mit `pattern.search(view, pos, endpos)` geprüft, nicht auf einem Ausschnitt: so sehen Wortgrenzen auch das Zeichen vor dem Fensteranfang (`…PRIVAT` am Fensterrand ist kein Kontextwort).
6. CHE-Kern ohne Zusatz und ohne Kontextwort erzeugt **keinen** CH_MWST-Treffer.
7. Ungültige Prüfziffer mit Zusatz oder Kontextwort → heuristischer Treffer (§03: ähnlich aussehende Werte nicht automatisch freigeben). Konfidenz-Startwerte (Annahme, erst per Benchmark festzulegen): valid 0.99, invalid 0.70, impossible 0.60, legacy 0.50.

### 5.3 Laufzeit

Alle Muster haben nur begrenzte Wiederholungen (`{0,3}`, `{3}`) und keine verschachtelten Quantoren. Kontextfenster haben feste Länge (8 und 40 Zeichen). Der Aufwand ist damit linear in der Textlänge. Nachweis siehe Abschnitt 11.

## 6. Kontextwörter

| Sprache | Zusatz (Teil des Spans) | Kontextwort (nicht Teil des Spans) |
|---|---|---|
| DE | MWST, MWSt | MWST-Nr., MWST-Nummer, Mehrwertsteuernummer |
| FR | TVA | N° TVA, numéro TVA, no TVA |
| IT | IVA | N. IVA, numero IVA |
| EN | VAT (nicht zulässig, aber verbreitet) | VAT No., VAT number, VAT reg. |

Erkannt wird ein Kontextwort über das Vorkommen von `MWST`, `Mehrwertsteuer`, `TVA`, `IVA` oder `VAT` mit Wortanfang im Fenster vor dem Kern. «Partita IVA» ist die italienische Bezeichnung und steht meist vor `IT…`-Nummern; sie löst ohne `CHE` keinen Treffer aus.

## 7. Normalisierung

Für die Policy und den Platzhalter wird der Wert kanonisch geführt (nur im Arbeitsspeicher, §03):

1. Kern: `CHE-ddd.ddd.ddd`, Präfix gross.
2. Zusatz: gross, ein Leerzeichen Abstand (`CHE-123.456.788 MWST`).
3. Altformat: sechs Ziffern ohne Trenner.
4. Gleicher kanonischer Wert im selben Request → gleicher Platzhalter (relevant nur, falls eine Policy PSEUDONYMIZE statt BLOCK vorsieht).

## 8. Fehlalarm-Risiken

| Risiko | Beispiel | Massnahme | Vektor |
|---|---|---|---|
| MWST neben Satz oder Betrag | `8.1 % MWST` | ohne `CHE`-Kern oder gruppierte 9 Ziffern kein Treffer | neg-01, neg-02, neg-14 |
| Betrag mit Tausenderpunkten | `EUR 123.456.788,00`, `123.456.788 CHF` | Währung davor oder danach oder Dezimalteil danach schliessen R2 aus | neg-08, neg-13 |
| Lange Ziffernfolge in Dreiergruppen | `MWST-Nr. 123 456 789 012` | weder R2 noch R4 bei angrenzender Zifferngruppe | edge-09 |
| Ausländische USt-Nummern | `DE…`, `FR…`, `IT…`, `ATU…` | `CHE`-Präfix Pflicht in R1 | neg-03 bis neg-06 |
| Liechtensteiner Nummer | `MWST-Nr. 12345` | R4 verlangt genau sechs Ziffern | neg-07 |
| Wortteil | `PRIVAT`, `XCHE…MWSTX` | Wortgrenzen | neg-10, neg-11 |
| «inkl. MWST» vor einer UID | `inkl. MWST CHE-…` | als Zusatz gewertet; Kern ist ohnehin sensibel, Aktion gleich | edge-06 |
| Sechsstellige Zahlen nach `MWST-Nr.` | Artikelnummer | nur direkt nach Nummern-Kontextwort; heuristisch | edge-03, edge-04 |

## 9. Standard-Policy-Aktion und Überlappung

| Punkt | Festlegung |
|---|---|
| Datenklasse | CH_ID («andere behördliche Identifikatoren», Master v0.2 §03) |
| Default externe Route | **BLOCK** (§03) |
| Heuristische Treffer | gleiche Klasse, eigene Konfidenz; `uncertain: block` aus dem Policy-Beispiel |

**Überlappung mit dem UID-Baustein (§03: stärkste Aktion, dann längster Span, stabiler Tie-Breaker):**

1. UID-Treffer `CHE-123.456.788` und CH_MWST-Treffer `CHE-123.456.788 MWST` haben beide Klasse CH_ID und Aktion BLOCK. Gleiche Aktion → **längster Span** gewinnt → CH_MWST.
2. Bei Kontextwort ohne Zusatz sind beide Spans gleich lang. **Annahme** für den stabilen Tie-Breaker: der spezifischere Typ (CH_MWST vor CH_UID). Die Aktion ist dieselbe; der Unterschied betrifft nur Typzählung im Audit und den Platzhalternamen.
3. Senkt ein Mandant die Aktion für einen der Typen (siehe Änderungsvorschlag), entscheidet zuerst die stärkere Aktion; ein BLOCK des UID-Bausteins kann durch ein ALLOW für CH_MWST nicht aufgehoben werden.

**Änderungsvorschlag ÄV-MWST-1:** Die MWST-Nummer ist Pflichtangabe auf Rechnungen und im UID-Register öffentlich. Mit Default BLOCK wird jede Anfrage mit einer Rechnung gesperrt. Vorschlag: Default bleibt BLOCK (Spezifikationstreue), die Policy erlaubt aber pro Mandant eine freigegebene Lockerung auf REDACT oder PSEUDONYMIZE für CH_MWST, mit Vier-Augen-Freigabe nach §03. Entscheid durch Auftraggeber.

## 10. Bekannte Grenzen

1. Kompakte neun Ziffern ohne `CHE` (`123456788`) werden nicht erkannt (F9), auch mit Kontextwort; zu viele Fehlalarme mit Rechnungs- und Kundennummern.
2. Gruppierte Nummer ohne `CHE` mit falscher Prüfziffer wird nicht erkannt (edge-08); gemischte Trennzeichen ohne `CHE` (`123.456 788`) ebenfalls nicht.
3. Beliebige Gruppierung (`CHE 12 34 56 78 8`) wird nicht erkannt; Gruppen müssen 3-3-3 sein. Abhilfe über den Umgehungsbaustein (Trennzeichen und Leerraum).
4. Mehr als drei Trennzeichen hintereinander oder Zusatz in Klammern (`CHE-… (MWST)`) werden nicht als ein Span erkannt; der Kern allein nur mit Kontextwort.
5. Administrativeinheiten mit Präfix `ADM` [Q2] werden nicht erkannt.
6. Homoglyphen (kyrillisches `С`, `Е` in `CHE`) werden nicht aufgelöst; NFKC bildet sie nicht ab.
7. Ziffern anderer Schriften (z. B. arabisch-indisch) werden nicht als Ziffern gewertet.
8. Ob eine Nummer tatsächlich vergeben ist, prüft nur das UID-Register; der Baustein prüft nur die Form.
9. Das Altformat hat keine Prüfziffer im Baustein; Treffer sind rein kontextbasiert.

## 11. Testvektoren und Referenzprüfer

Verteilung der 57 Vektoren:

| Kategorie | Anzahl | IDs |
|---|---|---|
| positiv | 15 | mwst-pos-01 bis -15 |
| negativ | 14 | mwst-neg-01 bis -14 (davon 5 ausländisch/LI, 5 Betrag/Satz) |
| Grenzfall | 9 | mwst-edge-01 bis -09 |
| Umgehung Trennzeichen | 4 | mwst-ev-sep-01 bis -04 |
| Umgehung geschützte Leerzeichen | 3 | mwst-ev-nbsp-01 bis -03 |
| Umgehung Zero-Width, Format- und kombinierende Zeichen | 5 | mwst-ev-zw-01 bis -05 |
| Umgehung Vollbreite | 3 | mwst-ev-fw-01 bis -03 |
| Umgehung Zeilenumbruch | 4 | mwst-ev-lb-01 bis -04 |

Abdeckung Span-Varianten: Zusatz danach mit Leerzeichen (pos-01 bis -04), ohne Leerzeichen (pos-05), davor (pos-07 bis -10), beide (edge-07), Sprachen DE (pos-01), FR (pos-02), IT (pos-03), EN (pos-04). Der Tag `checksum:<zustand>` wird vom Prüfer mit dem gemeldeten Zustand verglichen. Die Offsets wurden unabhängig vom Erkenner aus Markierungen im Erzeugungsskript berechnet.

Ausführung nach Review-Korrekturen (15.12.2026):

```
$ python3 /home/user/ai-gateway-privacy-filter/spikes/recognizers/ch/mwst-nummer/reference.py
runtime: mixed 100104 cp in 0.034 s; digit run 100006 cp in 0.030 s
vectors: 57/57 passed
RESULT: OK
exit=0
```

Gegenprobe (Review): Mit einer verfälschten Kopie der Vektordatei (Ende von ev-sep-04 um 1 verkürzt, neg-13 mit erfundenem Span) meldet der Prüfer `55/57 passed`, `RESULT: FAILED`, Exit-Code 1.

Laufzeittest: gemischter gegnerischer Text aus Teilmustern (`CHE-123.456.7 `, `MWST `, `N° TVA 12 `, `123 456 78 `, `MWST-Nr. 123 45`, Zero-Width-, Bidi- und Kombinationszeichen, Ziffern- und Buchstabenläufe) mit über 100'000 Codepoints sowie `CHE` gefolgt von 100'000 Ziffern; Grenze je 2 Sekunden.

## 12. Quellen

| Nr. | Quelle | Abruf |
|---|---|---|
| Q1 | ESTV, Unternehmens-Identifikationsnummer UID: https://www.estv.admin.ch/de/unternehmens-identifikationsnummer-uid (Format `CHE-123.456.789 MWST`, Zusätze MWST/TVA/IVA, «Die englische Abkürzung (VAT) ist hingegen nicht erlaubt», Schreibweisen; im Review erneut abgerufen) | 14.12.2026, 15.12.2026 |
| Q2 | eCH-0097 V5.1 Datenstandard Unternehmensidentifikation, Abschnitte 2.4.1 und 2.4.2 (Status «Abgelöst»; Gewichte, Sonderfälle und Rechenbeispiel `10932255` → `CHE109322551` im Review gegen das PDF geprüft): https://www.ech.ch/sites/default/files/dosvers/hauptdokument/STAN_d_REP_2020-11-26_eCH-0097_V5.1_Datenstandard%20Unternehmensidentifikation.pdf | 14.12.2026 |
| Q3 | EZV, «MWST-Nummer in der Zollanmeldung ab 1. Januar 2014 nur noch im UID-Format» und «Erfassen der neuen MWST-Nummer in e-dec» (2010): https://www.ezv.admin.ch/dam/bazg/de/dokumente/archiv/a2/fracht/mwst-nummer_in_derzollanmeldungab1januar2014nurnochimuid-format.pdf.download.pdf/mwst-nummer_in_derzollanmeldungab1januar2014nurnochimuid-format.pdf — Direktabruf leitet auf die BAZG-Startseite um; Inhalt nur über Suchindex-Auszug gesehen | 14.12.2026 |

Hinweis: eCH-0097 V5.1 ist abgelöst; ob die Nachfolgeversion das Verfahren unverändert enthält, ist UNVERIFIZIERT (Modellwissen: Verfahren unverändert).

## Offene Punkte

1. **ÄV-MWST-1** (Abschnitt 9): Default BLOCK für öffentliche MWST-Nummern auf Rechnungen. Optionen: (a) BLOCK beibehalten, (b) mandantenweise Lockerung auf REDACT/PSEUDONYMIZE mit Vier-Augen-Freigabe, (c) Default PSEUDONYMIZE. Empfehlung: (b).
2. Typname `CH_MWST` und Tie-Breaker «spezifischerer Typ zuerst» mit dem UID-Baustein und der Policy-Auswertungssemantik abstimmen.
3. Ausländische Umsatzsteuernummern (DE, FR, IT, AT, LI) brauchen einen eigenen Baustein, falls sie geschützt werden sollen; Datenklasse dafür in §03 nicht festgelegt.
4. Altformat: Prüfziffer und genaue Schreibweise der sechsstelligen Nummer gegen eine Primärquelle prüfen; Quelle Q3 direkt abrufbar machen.
5. Konfidenz-Startwerte (0.99 / 0.70 / 0.60 / 0.50) im Erkennungsbenchmark festlegen.

## Auswirkungen auf das Backlog

- Erkennungsregel CH_MWST (R1, R2, R4) mit Analyseansicht in `packages/privacy` übernehmen, nach Phasentor per Pull Request; Vektordatei als Regressionstest.
- Policy-Schema: Eintrag für CH_MWST in Klasse CH_ID, Default BLOCK; Lockerung je nach Entscheid zu ÄV-MWST-1.
- Überlappungsauflösung: Tie-Breaker-Regel in der Auswertungssemantik dokumentieren.
