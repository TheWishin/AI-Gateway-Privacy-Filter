# Erkennungstyp PERSON: Personennamen mit Anreden, Titeln, Doppelnamen und Initialen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Datenklassen (PERSON, Default PSEUDONYMIZE), §03 Lokaler KI-Classifier, §03 Detektion, §03 Transformation, P03 «Namen», §10 Erkennungsbenchmark; Team-Charter §13 (Demo D1, Namensheuristik)

Rolle: Computerlinguistin für Annotation und Erkennung

## 1. Zweck und Dateien

Dieses Dokument legt fest, was ein PERSON-Span ist, wie Goldset-Kandidaten annotiert werden und was der regelbasierte Anteil (Anrede- und Titelauslöser) leisten soll. Der Grossteil der Namenserkennung ist Aufgabe des lokalen Klassifikators.

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/names/person-name.md` | dieses Dokument |
| `tests/fixtures/recognizers/names/person-name.jsonl` | 67 synthetische Vektoren (Goldset-Kandidaten) |
| `spikes/recognizers/names/person-name/reference.py` | Referenzprüfer: Schema, Offsets, Regelanteil, Laufzeit |

## 2. Definition

PERSON ist der **Eigenname einer natürlichen Person**, die im Text als reale Person behandelt wird: Vorname, Nachname, beide zusammen, Initialen oder abgekürzte Namen, einschliesslich Namenspartikeln und Doppelnamen.

Nicht PERSON: Anrede, akademischer Titel, Funktionsbezeichnung, Namen als Teil einer Adresse, Firma mit Rechtsform, Produkt- oder Markenbezeichnung, Gattungsname für «irgendwen», allgemein bekannte fiktive Figur, nutzereigener Platzhalter.

## 3. Annotationsrichtlinie (was gehört zum Span)

Offsets sind Unicode-Codepoints am **Originaltext**, halboffen `[start, end)`.

1. **Anrede ausserhalb.** Herr, Herrn, Frau, M., Mme, Mlle, Me, Monsieur, Madame, Sig., Sig.ra, Signora, Mr, Mrs, Ms, Miss gehören nie zum Span. «Frau Anna Keller» → `Anna Keller`.
2. **Titel und Funktion ausserhalb.** Dr., Prof., med., Dott., Avv., Ing., Doktor, Präsident usw. gehören nie zum Span, auch in Ketten: «Frau Prof. Dr. med. Luzia von Allmen» → `Luzia von Allmen`.
3. **Vor- und Nachname zusammenhängend = ein Span.** Mittelnamen und Mittelinitialen gehören dazu: «Oliver J. Smith».
4. **Doppelnamen mit Bindestrich = ein Span**, auch bei Vornamen: `Sabine Meier-Keller`, `Jean-Luc Favre`.
5. **Initialen samt Punkt gehören zum Span**: «A. Muster» → `A. Muster`; abgekürzter Name nach Anrede: «Frau K.» → `K.`.
6. **Genitiv-s und englisches 's gehören nicht zum Span**: «Kellers Bericht» → `Keller`; «Mr Baker's» → `Baker`. Apostroph im Namen selbst gehört dazu: `O'Connor`, `Dell'Orto`.
7. **Namenspartikel gehören zum Span**, wenn sie Teil des Namens sind: von, van, van der, de, du, del, della, di, De. «Élodie de Montvert», «Marco De Luca», «van der Berg-Meier». Eine Präposition, die nur zufällig folgt, gehört nicht dazu: «Herr Brunner von der Buchhaltung» → `Brunner`.
8. **Elidierte Präpositionen und Artikel ausserhalb**: «d'Élodie» → `Élodie …`; «l'Avv. Bernasconi» → `Bernasconi`.
9. **Koordination ergibt getrennte Spans**, ein geteilter Nachname wird nicht verdoppelt: «Anna und Peter Keller» → `Anna`, `Peter Keller`.
10. **Umgestellte Form «Nachname, Vorname»**: zwei Spans ohne Komma. Ohne Komma ein Span: «DUBOIS Claire».
11. **Einzelname zählt**: Vorname allein («Emma») und Nachname allein («Rossi») sind PERSON.
12. **Einzelfirma ohne Rechtsform**: Der Name der natürlichen Person wird annotiert («Malergeschäft Peter Brunner»). Mit Rechtsform (AG, GmbH, Sàrl, SA) ist es eine Organisation und kein PERSON-Span; Überlappung regelt das Paket `organisation-legal-form`.
13. **Anzeigename neben E-Mail-Adresse** ist PERSON; die Adresse selbst ist CONTACT und enthält **keinen** PERSON-Span, auch wenn der lokale Teil einen Namen bildet.
14. **Verschleierung**: Der Span umfasst den ganzen Namen im Original, einschliesslich Zero-Width-Zeichen, Homoglyphen, Vollbreite-Zeichen und Sperrschrift («K e l l e r»).
15. **Kein Span über Satzzeichen am Rand**: Komma, Punkt am Satzende, Doppelpunkt, Klammern und Anführungszeichen liegen ausserhalb. Ausnahme: Punkt einer Initiale (Regel 5).

### 3.1 Begründung zu Regel 1 und 2 (Anrede und Titel ausserhalb)

| Kriterium | Anrede/Titel ausserhalb (Empfehlung) | Anrede/Titel im Span |
|---|---|---|
| Ergebnis nach Pseudonymisierung | «Frau [PERSON_1]», «Dr. [PERSON_2]»: Höflichkeitsform und Grammatik bleiben, das externe Modell antwortet passend | «[PERSON_1]»: Anrede und Geschlecht gehen verloren, Antworten werden hölzern |
| Konsistenz gleicher Entität | «Herr Brunner» und «Brunner» ergeben denselben Platzhalter | zwei verschiedene Oberflächenformen, Zusammenführung schwieriger |
| Annotationsgenauigkeit | Grenze am Namen ist eindeutig | Titelketten (Prof. Dr. med.) führen zu uneinheitlichen Grenzen |
| Restrisiko | Anrede verrät Geschlecht, Titel verrät Beruf oder Bildung | geringer |

Das Restrisiko ist bewusst in Kauf genommen: Anrede und Titel allein identifizieren niemanden. Die Kombination mit weiteren Merkmalen behandelt das Paket «Kombination von Quasi-Identifikatoren». **Annahme:** Die Policy kann später eine Option «Titel mit pseudonymisieren» erhalten (siehe Offene Punkte).

## 4. Abgrenzungen (Negativ- und Grenzfälle)

| Fall | Beispiel (synthetisch) | Annotation | Vektor |
|---|---|---|---|
| Anrede ohne Namen | «Sehr geehrte Frau Doktor», «Bonjour Madame», «Dear Sir or Madam» | kein Span | 017, 035, 047, 060 |
| Anrede mit Funktion | «Herr Präsident» | kein Span | 018 |
| Strassenname mit Personennamen | «Hans-Muster-Weg 12», «via Marco Bernasconi 4» | CONTACT (Adresse), kein PERSON | 019, 036, 048, 062 |
| Gattungsname | «Otto Normalverbraucher», «Monsieur Tout-le-monde», «Pinco Pallino», «John Doe» | kein Span | 020, 037, 049, 061 |
| Allgemein bekannte fiktive Figur | «Frau Holle», «Le Petit Prince», «Pinocchio», «Sherlock Holmes» | kein Span | 021, 038, 050, 063 |
| Beruf gleich Familienname | «der Müller», «the baker» | kein Span; der Name «Baker» im selben Satz schon | 023, 058 |
| Marke/Produkt | «Modell Anna 300» | kein Span | 024 |
| Firma mit Rechtsform | «Bäckerei Brunner AG», «Boulangerie Favre Sàrl» | ORG, kein PERSON | 022, 040, 051 |
| Name nur in E-Mail-Adresse | «claire.dubois@example.net» | CONTACT, kein PERSON | 039 |
| Anzeigename + Adresse | «Emma Baker <emma.baker@example.org>» | PERSON für Anzeigenamen | 014, 059 |
| Nutzereigener Platzhalter | «[PERSON_1]» | kein Span; Kollision behandelt die Transformation (§03) | 016 |

Ortsnamen, die Personennamen enthalten (z. B. «Sankt …»), gelten als Ortsangabe, nicht als PERSON. Erfundene Figuren in einem Nutzertext (z. B. eine Romanfigur des Nutzers) sind nicht von realen Personen zu unterscheiden und werden als PERSON annotiert; nur allgemein bekannte Figuren sind ausgenommen.

## 5. Zuordnung zu Label, Datenklasse und Policy

| Punkt | Festlegung |
|---|---|
| Klassifikator-Label | `PERSON` (geschlossene Typliste gemäss `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md`, Annahme A2) |
| Datenklasse (Master v0.2 §03) | PERSON |
| Standard-Policy-Aktion | PSEUDONYMIZE → `[PERSON_n]`, gleiche Entität im Request gleicher Platzhalter |
| Schwelle | Startwert 0.50 gemäss §03 Policy-Format, erst nach Benchmark festlegen |
| Überlappung | §03: stärkste Aktion, dann längster Span. PERSON innerhalb CONTACT (E-Mail) tritt zurück, weil CONTACT den ganzen Span abdeckt |
| Regeltreffer gegen Modell | Ein Regelvorschlag ist ein Regeltreffer und kann vom Modell nicht aufgehoben werden (Leitplanke 1). Bekannte Fehlalarme des Regelanteils werden daher pseudonymisiert, nicht freigegeben |

## 6. Regelbasierter Anteil

Auslöser erkennen und den folgenden Namensspan vorschlagen. Alles ohne Auslöser bleibt beim Klassifikator. Im Demo D1 ohne lokales Modell ist dieser Anteil die «einfache, sichtbar gekennzeichnete Namensheuristik» (Charter §13).

### 6.1 Auslöser und Titel

| Sprache | Auslöser (Anrede, Titel am Anfang) | Zusätzlich verbrauchte Titel |
|---|---|---|
| DE | Herr, Herrn, Frau, Dr., Prof. | med., dent., vet., phil., iur., rer., nat., oec., h.c., lic., Dipl.-Ing., Doktor, Professor(in), Präsident(in), Direktor(in), Pfarrer(in) |
| FR | M., Mme, Mlle, Me, Dr, Pr, Monsieur, Madame, Mademoiselle | docteur, professeur |
| IT | Sig., Sig.ra, Sig.na, Signor, Signora, Signorina, Dott., Dott.ssa, Avv., Ing., Prof., Prof.ssa, Arch. | gleiche Liste |
| EN | Mr, Mrs, Ms, Miss, Dr, Prof (je mit und ohne Punkt) | gleiche Liste |

Auslöser gelten in der geschriebenen Form und in Versalien («HERR»), nicht kleingeschrieben («mme»). «M.» und «Me» sind nur im französischen Text Auslöser; die Sprache kommt aus der vorgelagerten Spracherkennung, gemischte Texte nutzen die Vereinigung aller Listen. Elision vor dem Auslöser wird abgetrennt («L'Avv.»).

### 6.2 Verfahren

1. Analyseansicht: Zero-Width-Zeichen entfernen, jedes Zeichen einzeln NFKC-normalisieren, Index-Abbildung auf das Original führen (§03 Detektion).
2. Ein Durchgang Leerraum-Tokenisierung.
3. Auslöser-Token gefunden und nicht von Komma, Semikolon, Doppelpunkt, Frage- oder Ausrufezeichen gefolgt: bis zu 4 Titel-Token verbrauchen.
4. Bis zu 5 Namens-Token sammeln. Namens-Token: Initiale (`K.`) oder Wort mit grossem Anfangsbuchstaben und mindestens 2 Zeichen; Bindestrich und Apostroph nur gefolgt von Grossbuchstaben. Bis zu 2 kleingeschriebene Partikel sind erlaubt, wenn ein Namens-Token folgt.
5. Endet ein Token mit Satzzeichen oder `'s`, endet der Span vor dem Satzzeichen und die Sammlung stoppt.
6. Span über die Index-Abbildung auf Original-Offsets zurückführen. Verbrauchte Token werden nicht erneut als Auslöser gelesen.

Laufzeit: keine regulären Ausdrücke, ein linearer Durchgang mit konstanter Vorausschau pro Auslöser. Katastrophales Backtracking ist dadurch ausgeschlossen. Der Prüfer misst das Verhältnis der Laufzeit bei verdoppelter gegnerischer Eingabe.

### 6.3 Einordnung des Regelanteils je Vektor (Tag `rule:*`)

| Tag | Bedeutung | Anzahl |
|---|---|---|
| `rule:exact` | Vorschläge entsprechen genau den Gold-Spans | 20 |
| `rule:subset` | Vorschläge sind richtig, weitere Namen bleiben beim Klassifikator | 2 |
| `rule:known-fp` | mindestens ein Vorschlag ist falsch oder zu lang (dokumentierter Fehlalarm) | 5 |
| `rule:none` | kein Vorschlag | 40 |

Auf der Vektordatei liefert der Regelanteil 23 richtige Spans, 5 falsche Vorschläge und 33 nicht gefundene Spans. Diese Zahlen beschreiben nur die bewusst schwierige Vektorauswahl und sind **keine** Messung im Sinne von §10.

## 7. Kontextwörter (Konfidenzerhöhung, keine eigenständigen Auslöser)

| Sprache | Kontextwörter |
|---|---|
| DE | Name, Vorname, Nachname, Ansprechperson, zuständig, Kontakt, Kundin, Mitarbeiter, unterzeichnet, gez., Grüsse, Rückruf an, z. Hd. |
| FR | nom, prénom, interlocuteur, interlocutrice, responsable, client, cliente, signé, à l'attention de, salutations |
| IT | nome, cognome, referente, responsabile, cliente, firmato, all'attenzione di, saluti, cordiali saluti |
| EN | name, first name, surname, contact person, attn., signed, regards, client, employee |

## 8. Normalisierung

| Schritt | Zweck | Offset-Folge |
|---|---|---|
| Zero-Width entfernen (U+200B, U+200C, U+200D, U+2060, U+FEFF, U+00AD) | «Kel​ler» wird «Keller» | Span am Original enthält das Zeichen |
| NFKC je Zeichen | Vollbreite «Ｍｓ» wird «Ms» | Abbildung bleibt exakt |
| Kein Kleinschreiben für die Regel | Grossschreibung ist das Namenssignal | – |
| Platzhalter-Vergleich | Gleiche Entität erkennen | Vergleichsschlüssel ohne Anrede, Titel, Genitiv-s; casefold und ohne Akzente. **Annahme:** «Herr Brunner» und «Peter Brunner» werden nicht automatisch zusammengeführt (Offener Punkt 3) |

Homoglyphen (kyrillisches «а» in «Giuliа») bleiben im Span; die Mischschrift-Erkennung liegt beim Evasion-Paket.

## 9. Fehlalarm-Risiken

| Risiko | Beispiel | Wirkung | Gegenmassnahme |
|---|---|---|---|
| Deutsches Substantiv nach Name | «Frau Keller Bescheid geben» | Span zu lang (`Keller Bescheid`) | Klassifikator korrigiert Länge; Regeltreffer bleibt, zu langer Platzhalter ist datenschutzseitig unkritisch |
| Deutsches Genitiv-s | «Herrn Brunners Stellvertreterin» | `Brunners Stellvertreterin` | gleiche Behandlung; Genitiv-Abtrennung im DE nur mit Lexikon möglich |
| Präposition als Partikel | «Herr Brunner von der Buchhaltung» | Span zu lang | Partikelliste je Sprache, Klassifikator |
| Fiktive und Gattungsnamen nach Anrede | «Frau Holle», «Monsieur Tout-le-monde» | Fehlalarm | hingenommen: Pseudonymisierung schadet wenig |
| «M.» im deutschen Text | «M. Keller hat visiert» | richtig wäre Initiale | Auslöser nur bei Sprache FR |
| «Dr»/«Me» als Abkürzung anderer Wörter | «Dr» in Adressen (EN «Drive») | Fehlalarm | nur vor grossgeschriebenem Namens-Token |

## 10. Bekannte Grenzen

1. Ohne Auslöser erkennt der Regelanteil nichts: Namen im Fliesstext, Unterschriften, Listen, Koordination.
2. Kleinschreibung («frau anna keller»), Sperrschrift («B a k e r») und Schweizerdeutsch («em Herr Brunner s Protokoll») sind nur über den Klassifikator abgedeckt.
3. Titel nach dem Namen («Anna Keller, lic. iur.») und Namenszusätze («jun.», «sen.») sind nicht geregelt.
4. Namen aus nicht lateinischen Schriften und Namen ohne Grossschreibung (z. B. einzelne Partikelnamen) sind nicht abgedeckt.
5. Italienisch ist laut §03 späterer Ausbau; die IT-Vektoren dienen der Ausbauvalidierung.
6. Das Benchmarkziel (Recall ≥ 90 %, Precision ≥ 85 %) bezieht sich auf den Holdout nach §10 (mindestens 300 Texte je Sprache) und ist mit 67 Vektoren nicht messbar.
7. Pseudonymisierte Texte können über Kontext weiterhin personenbezogen sein (§03, Leitplanke 5).

## 11. Testvektoren

Format gemäss Charter §10 Regel 7. Zusätzliche Konvention dieses Pakets: Jede Notiz mit Gold-Spans endet mit `|| spans=<Slice1>|<Slice2>`; der Prüfer vergleicht diese Angabe mit dem tatsächlichen Textausschnitt.

| Sprache | positiv | negativ | Grenzfall | Umgehung | Summe |
|---|---|---|---|---|---|
| DE | 6 | 8 | 11 | 4 | 29 |
| FR | 5 | 6 | 1 | 1 | 13 |
| IT | 5 | 5 | 0 | 2 | 12 |
| EN | 3 | 4 | 3 | 2 | 12 |
| gemischt (CH-DE/FR) | 0 | 0 | 1 | 0 | 1 |
| **Summe** | **19** | **23** | **16** | **9** | **67** |

Alle Namen sind frei erfunden und alltäglich; fiktive Figuren und Gattungsnamen stammen aus dem Allgemeingut. E-Mail-Domains nur `example.com`, `example.org`, `example.net`.

## 12. Ausführung des Referenzprüfers

Befehl (Python 3, nur Standardbibliothek):

```
python3 /home/user/ai-gateway-privacy-filter/spikes/recognizers/names/person-name/reference.py
```

Ergebnis am 15.12.2026:

```
linear smoke test: 2000 -> 4000 blocks, time ratio 2.50
vectors: 67, gold spans: 56
lang: {'de': 29, 'en': 12, 'fr': 13, 'it': 12, 'mixed': 1}
kind: {'boundary': 16, 'evasion': 9, 'negative': 23, 'positive': 19}
rule: {'exact': 20, 'known-fp': 5, 'none': 40, 'subset': 2}
RESULT: OK
```

Exit-Code 0. Gegenprobe: In einer Kopie wurde der Start von Vektor 001 um eins verschoben; der Prüfer meldet «surrounding whitespace» und «note spans … != slices» und endet mit `RESULT: FAIL`, Exit-Code 1. Das Laufzeitverhältnis schwankt je nach Last; die Schwelle liegt bei 3.5.

Geprüft werden: Schlüsselmenge je Zeile, eindeutige IDs, genau ein `lang:`, `kind:` und `rule:`-Tag, `kind:negative` genau bei leerem `expect`, Typ `PERSON`, Offsets im Bereich, sortiert und ohne Überlappung, kein Leerraum oder Randsatzzeichen im Span, Übereinstimmung mit der Notiz, reservierte E-Mail-Domains, Mindestumfang (30 Vektoren, je Sprache und je Art mindestens 5), Regelanteil gegen `rule:*`-Tag, lineare Laufzeit.

## Offene Punkte

1. **Titel mitpseudonymisieren?** Option A: Anrede und Titel bleiben (Empfehlung, Regel 1 und 2). Option B: Policy-Schalter, der akademische Titel und Funktionen in den Platzhalter einbezieht. Entscheid durch Privacy Engineer und Owner LeLu KLG.
2. **Fiktive und Gattungsnamen nach Anrede**: Regelanteil pseudonymisiert sie (Fehlalarm). Empfehlung: hinnehmen, weil die Aktion PSEUDONYMIZE geringen Schaden verursacht; keine Allowlist bekannter Figuren im MVP.
3. **Zusammenführung von Teilformen** («Peter Brunner» und später «Herr Brunner») zum selben Platzhalter: Empfehlung Nachnamen-Abgleich innerhalb eines Requests, zu entscheiden im Transformations-Feinkonzept.
4. **Genitiv-Abtrennung im Deutschen** per Lexikon oder nur über den Klassifikator; Messung im Local-AI-Spike.
5. **Goldset-Übernahme**: Die 67 Vektoren sind Kandidaten; Zweitannotation durch eine zweite Person und Übereinstimmungsmass vor Aufnahme in den Holdout. Calibration und Holdout getrennt halten (§10 Testdaten).
