# Erkennungstyp ORG: Organisationen und Rechtsformen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Datenklassen, §03 Detektion (Überlappung, Normalisierung), §03 Transformation, P03; Architektur `lokale-ki-architektur.md` Abschnitt 14 (`EntityType.ORG` illustrativ); Klassifikator-Ausgabeschema A2/OP-2; Team-Charter §13 (Demo D1)

Rolle: Computerlinguistin für Annotation und Erkennung

## 1. Zweck und Dateien

Dieses Dokument legt fest, was ein ORG-Span ist, wie er annotiert wird, welcher Datenklasse er zugeordnet werden soll und was der regelbasierte Anteil (Rechtsformsuffix plus Namensspan) leistet. Die Master-Spezifikation v0.2 §03 kennt keine Datenklasse ORG; die Zuordnung ist deshalb ein Änderungsvorschlag (Abschnitt 3).

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/names/organisation-legal-form.md` | dieses Dokument |
| `tests/fixtures/recognizers/names/organisation-legal-form.jsonl` | 61 synthetische Vektoren (Goldset-Kandidaten) |
| `spikes/recognizers/names/organisation-legal-form/reference.py` | Referenzprüfer: Schema, Offsets, Regelanteil, Überlappung, Laufzeit |

## 2. Definition

ORG ist der **Eigenname einer bestimmten Organisation**: Handelsgesellschaft, Einzelunternehmen, Genossenschaft, Verein, Stiftung, Behörde oder öffentlich-rechtliche Anstalt, wenn der Text sie so benennt, dass sie identifizierbar ist.

Nicht ORG: Rechtsform als Gattungsbegriff («eine GmbH gründen»), Behörde ohne identifizierenden Zusatz («das Steueramt»), Produkt- und Markennamen, Abkürzungen in anderem Sinn (Kantonskürzel AG, Arbeitsgruppe AG, Samstag SA), Gremien ohne Eigennamen («der Vorstand»).

## 3. Änderungsvorschlag: Zuordnung zur Datenklasse

Ausgangslage: §03 führt `PERSON`, `CONFIDENTIAL` usw., aber kein ORG. Die Architektur führt `ORG` nur illustrativ und verlangt einen Entscheid; das Klassifikator-Schema v1 kennt kein ORG-Label (dort A2).

| Option | Datenklasse | Standardaktion externe Route | Vorteile | Nachteile |
|---|---|---|---|---|
| A | neue Klasse `ORG` | PSEUDONYMIZE (`[ORG_1]`) | Firmennamen von Mandanten verlassen das Haus nicht; Einzelfirma und KlG mit Personennamen sind mit abgedeckt; gleiche Platzhalterlogik wie PERSON | neue Klasse in §03 und Policy; neues Label (Schema v2); Übermaskierung öffentlich bekannter Namen mindert Antwortqualität |
| B | `CONFIDENTIAL` nach Mandantenregel | BLOCK bei Treffer auf Mandantenliste; sonst keine Erkennung | keine Spezifikationsänderung nötig (§03 «kundenspezifische Muster»); präzise | nur gepflegte Namen geschützt; Liste ist selbst vertraulich; BLOCK statt Weiterarbeit |
| C | nur Quasi-Identifikator | ALLOW, zählt für das Paket «Kombination von Quasi-Identifikatoren» | geringste Reibung; keine neue Aktion | Firmennamen gehen im Klartext hinaus; Einzelfirma verrät nur über den PERSON-Treffer weniger |

**Empfehlung:** Option A als Standard, kombiniert mit B als zusätzlicher Mandantenregel (bestimmte Namen auf CONFIDENTIAL/BLOCK hochstufen) und einer Mandanten-Ausnahmeliste für öffentlich bekannte Namen (eigene Firma, Behörden). Begründung: Zielkundschaft sind Treuhand- und KMU-Betriebe, deren Mandantennamen Geschäftsgeheimnisse sein können; Firmennamen von Einzelunternehmen und Kollektivgesellschaften enthalten Personennamen.

Sachstand: Das revidierte Schweizer Datenschutzgesetz schützt nur Daten natürlicher Personen; Daten juristischer Personen fallen nicht mehr darunter. UNVERIFIZIERT (Modellwissen), rechtliche Prüfung erforderlich. Daraus folgt: ORG ist kein Personendatum an sich, die Schutzwirkung von Option A ist Vertraulichkeitsschutz, kein Rechtsversprechen.

**Annahme für Demo D1** (bis zum Entscheid): Regelanteil aktiv, Aktion PSEUDONYMIZE mit `[ORG_1]`, in der Oberfläche als Heuristik gekennzeichnet.

## 4. Schweizer Rechtsformen und Schreibvarianten

Alle Angaben dieser Tabelle zu Rechtsformen und amtlichen Kürzeln: **UNVERIFIZIERT (Modellwissen)**; gegen Obligationenrecht und Handelsregisterverordnung zu prüfen (Offene Punkte). Geprüft ist nur die Spalte «Regel erkennt» (durch `reference.py` und die Vektoren).

| DE | FR | IT | EN (Übersetzung) | Übliche Kürzel und Varianten | Regel erkennt | Regel erkennt bewusst nicht |
|---|---|---|---|---|---|---|
| Aktiengesellschaft | société anonyme | società anonima | company limited by shares | AG, A.G.; SA, S.A. | `AG`, `A.G.`, `A. G.`, `Aktiengesellschaft`, `SA`, `S.A.`, `S. A.`; nur in Grossschreibung | `ag`, `Ag`, `sa`, `Sa`, `s.a.`, `A G`, `AG` mit Bindestrich |
| Gesellschaft mit beschränkter Haftung | société à responsabilité limitée | società a garanzia limitata | limited liability company | GmbH; Sàrl; Sagl | `GmbH` in jeder Gross-/Kleinschreibung, `G.m.b.H.`; `Sàrl`, `Sarl`, `SARL`, `sàrl`, `S.à r.l.`, `S.à.r.l.`; `Sagl`, `SAGL`, `sagl` | `G m b H`, `S.a.g.l.`, ausgeschriebene Langformen |
| Kollektivgesellschaft | société en nom collectif | società in nome collettivo | general partnership | KlG, KLG; SNC | `KlG`, `KLG`, `Klg`, `klg`, `Kollektivgesellschaft`; `SNC`, `S.N.C.` | `snc`, `Snc` |
| Kommanditgesellschaft | société en commandite | società in accomandita | limited partnership | KmG; Kürzel FR/IT uneinheitlich | nichts | alle (Kürzel unklar, Offene Punkte) |
| Kommanditaktiengesellschaft | société en commandite par actions | società in accomandita per azioni | partnership limited by shares | uneinheitlich | nichts | alle |
| Genossenschaft | société coopérative | società cooperativa | cooperative | keine Kürzel | `Genossenschaft` als Suffix und Präfix, Komposita auf `-genossenschaft` als Präfix; `Coopérative`, `Cooperativa` als Präfix | Kleinschreibung, `Coop.` |
| Verein | association | associazione | association | keine Kürzel | `Verein` als Suffix und Präfix, Komposita auf `-verein`; `Association`, `Associazione` als Präfix | `Association` als Suffix |
| Stiftung | fondation | fondazione | foundation | keine Kürzel | `Stiftung` als Suffix und Präfix, Komposita auf `-stiftung` ausser Ausschlussliste; `Fondation`, `Fondazione` als Präfix | `Foundation` |
| Einzelunternehmen | entreprise individuelle | ditta individuale | sole proprietorship | kein Rechtsformzusatz | nichts (nur Klassifikator) | alle |
| ausländische Formen | – | – | Ltd, Limited, Inc | Ltd, Ltd., LTD; Inc, Inc., INC | `Ltd`/`Ltd.` in jeder Schreibung, `Limited` nur so geschrieben; `Inc`/`Inc.` in jeder Schreibung | `LLC`, `Corp.`, `plc`, `limited` klein |
| Behörden, öffentliche Anstalten | – | – | – | kein Zusatz | nichts (nur Klassifikator) | alle |

Regel zur Gross-/Kleinschreibung: Kurze Kürzel mit Doppelbedeutung (`AG`, `SA`, `SNC`) nur in Grossbuchstaben oder mit Punkten; eindeutige Kürzel (`GmbH`, `Sàrl`, `Sagl`, `KlG`, `Ltd`, `Inc`) in jeder Schreibung. Grund: «sa société» (fr), «Sa.» (Samstag), «Ag» (Silber).

## 5. Annotationsrichtlinie (was gehört zum Span)

Offsets sind Unicode-Codepoints am **Originaltext**, halboffen `[start, end)`.

1. **Ganzer Name samt Rechtsform.** «Beispiel Treuhand AG» ist ein Span; das Rechtsformkürzel gehört dazu.
2. **Artikel, Präpositionen und Kontextwörter ausserhalb.** «die Firma Anna Muster GmbH» → `Anna Muster GmbH`; «la ditta …», «chez …», «our client …» ebenso.
3. **Vorangestellte Rechtsform gehört dazu**: «Verein Musikfreunde Seeberg», «Fondation Aurore», «Wohnbaugenossenschaft Talblick».
4. **Konnektoren im Namen gehören dazu**: `&`, `+`, «und», «et», «e», «and» zwischen Namensteilen («Gerber & Muster KLG», «Durand et Exemple SNC»).
5. **Punkt des Kürzels gehört dazu**, Satzpunkt nicht: «Ltd.», «Inc.», «A.G.», «S.à r.l.» mit Punkt; «… Muster AG.» ohne Satzpunkt. Am Satzende nach «Ltd.» zählt der eine Punkt zum Kürzel.
6. **Zusätze ausserhalb**: Zweigniederlassung, Sitz, Adresse, «in Liquidation», Genitiv-s («Example Holdings Ltd's» → ohne «'s»).
7. **Branchenwort der Einzelfirma gehört dazu**: «Schreinerei Peter Beispiel» ist ein ORG-Span.
8. **Vollständiger Personenname im Firmennamen wird zusätzlich als PERSON annotiert** (verschachtelt), wenn Vor- und Nachname vorkommen: «[ORG [PERSON Anna Muster] GmbH]». Ein blosser Nachname im Firmennamen («Gerber & Muster KLG») erhält keinen eigenen PERSON-Span.
9. **Behörde nur mit identifizierendem Zusatz**: «Gemeindeverwaltung Musterwil», «Office des impôts de Montvillars» sind ORG; «das Steueramt», «il Cantone» nicht.
10. **Elision ausserhalb**: «L'Office …» → Span ab `Office`.
11. **Kein Span über Satzzeichen am Rand**: Komma, Doppelpunkt, Klammern, Anführungszeichen am Rand liegen ausserhalb.
12. **Verschleierung**: Der Span umfasst den Namen im Original samt Zero-Width-Zeichen, weichem Trennzeichen, Vollbreite- und Homoglyph-Zeichen.
13. **Kurzformen ohne Rechtsform** («die Muster» für eine vorher genannte Firma) werden annotiert, wenn eindeutig eine Organisation gemeint ist; sie sind reine Klassifikator-Aufgabe.

Schichtannotation: Die ORG-Vektoren tragen ORG und darin verschachtelte PERSON-Spans. Die flache Sicht entsteht erst durch die Überlappungsregel (Abschnitt 7). Unter Option A ergibt die flache Sicht dasselbe wie `person-name.md` Regel 12 (mit Rechtsform kein PERSON-Span). Die Annotation selbst weicht ab: `person-name.md` annotiert in Firmen mit Rechtsform keinen PERSON-Span, dieses Dokument schon (Regel 8), weil Option C ihn braucht. Abgleich der beiden Richtlinien: Offene Punkte.

## 6. Abgrenzungen (Negativ- und Grenzfälle)

| Fall | Beispiel (synthetisch) | Annotation | Vektor |
|---|---|---|---|
| Kantonskürzel nach PLZ und Ort | «in 5000 Aarau AG» | kein Span | `org-de-neg-01` |
| Kantonskürzel in Klammern | «Baden (AG)» | kein Span | `org-de-neg-07` |
| AG als Arbeitsgruppe | «Die AG Datenschutz trifft sich» | kein Span | `org-de-neg-02` |
| AG als Wortbestandteil | «Theater-AG» | kein Span | `org-de-neg-03` |
| AG als Abkürzung (en) | «The AG field … account group» | kein Span | `org-en-neg-03` |
| SA als Samstag | «Lieferung SA/SO» | kein Span | `org-de-neg-08` |
| sa als Possessiv | «sa société» | kein Span | `org-fr-neg-02` |
| Rechtsform als Gattungsbegriff | «La SA est …», «La Sagl è …», «Eine Stiftung zu gründen …» | kein Span | `org-fr-neg-01`, `org-it-neg-01`, `org-de-neg-04` |
| Kompositum ohne Organisation | «Die Anstiftung Dritter …» | kein Span | `org-de-neg-09` |
| Wortbestandteil, Adjektiv | «Incoterms», «a limited time» | kein Span | `org-en-neg-02`, `org-en-neg-01` |
| Behörde ohne Namen | «Das Steueramt …», «Il Cantone …» | kein Span | `org-de-neg-05`, `org-it-neg-02` |
| Produktname | «Vela Office 5» | kein Span | `org-de-neg-06` |
| Behörde mit Ortsbezug | «Gemeindeverwaltung Musterwil» | ORG (Klassifikator) | `org-de-bnd-03`, `org-fr-bnd-02`, `org-it-bnd-03` |
| Einzelfirma ohne Rechtsform | «Schreinerei Peter Beispiel» | ORG mit PERSON | `org-de-bnd-02` |
| Einzelfirma mit Rechtsform | «Anna Muster GmbH», «Claire Exemple Sàrl» | ORG mit PERSON | `org-*-bnd-01` |
| Zweigniederlassung | «Muster Logistik AG, Zweigniederlassung Basel» | ORG ohne Zusatz | `org-de-bnd-05` |

## 7. Einzelfirma und Überlappungsregel

Master v0.2 §03 Detektion: Überlappende Treffer werden nach **stärkster Aktion, dann längstem Span, dann stabilem Tie-Breaker** gelöst. Den Tie-Breaker legt dieses Dokument nicht selbst fest; massgeblich ist der Entwurf `docs/design/pipeline/core/spannen-zusammenfuehrung.md` (Schlüssel K1 bis K6, dort mit Änderungsvorschlag CP-1 «Quelle vor Länge»). Dort bestimmt der Gewinner nur Aktion, Typ und Quelle; die Ausdehnung ist die Vereinigung aller schützenden Funde im Cluster (Aktion ≠ ALLOW). Für die verschachtelten Fälle hier ändert das am Ergebnis nichts, solange ORG und PERSON aus derselben Quelle stammen. Stammt PERSON aus einer Regel und ORG nur vom Modell, gewinnt nach CP-1 der Typ PERSON bei gleicher Ausdehnung (`[PERSON_1]` statt `[ORG_1]` für «Anna Muster GmbH»).

Beispiel `Die Firma Anna Muster GmbH liefert am Freitag.`: ORG `[10, 26)`, PERSON `[10, 21)`.

| Option | ORG-Aktion | PERSON-Aktion | Gewinner | Text an den Anbieter |
|---|---|---|---|---|
| A | PSEUDONYMIZE | PSEUDONYMIZE | ORG (gleiche Aktion, längerer Span) | `Die Firma [ORG_1] liefert am Freitag.` |
| B, Name auf Liste | BLOCK (CONFIDENTIAL) | PSEUDONYMIZE | CONFIDENTIAL | keine Anfrage (Block) |
| B, Name nicht auf Liste | keine Erkennung | PSEUDONYMIZE | PERSON | `Die Firma [PERSON_1] GmbH liefert am Freitag.` |
| C | ALLOW | PSEUDONYMIZE | PERSON (stärkere Aktion) | `Die Firma [PERSON_1] GmbH liefert am Freitag.` |

`reference.py` prüft die Zeilen A und C an allen fünf Vektoren mit verschachteltem PERSON (Tie-Breaker wie K3 bis K5 des Zusammenführungs-Entwurfs, Quelle nicht modelliert). Grenze der Regel: Gewinnt der innere Span, bleibt der Rest des äusseren Spans («GmbH») im Klartext; das ist bei C gewollt.

## 8. Kontextwörter

Kontextwörter stützen eine Erkennung (Klassifikator-Prompt, spätere Konfidenz), gehören aber nie zum Span.

| Sprache | Stützend | Schwächend (Doppelbedeutung wahrscheinlich) |
|---|---|---|
| DE | Firma, Unternehmen, Gesellschaft, Mandant/in, Kunde/Kundin, Lieferant/in, Arbeitgeber, Handelsregister, Geschäftsführer, Verwaltungsrat, Sitz, Offerte, Rechnung | Kanton, Kt., PLZ, Arbeitsgruppe, Schule, Samstag |
| FR | société, entreprise, fiduciaire, client/e, fournisseur, employeur, registre du commerce, siège, facture, devis | canton, forme juridique, samedi |
| IT | ditta, società, azienda, cliente, fornitore, datore di lavoro, registro di commercio, sede, fattura, offerta | cantone, forma giuridica, sabato |
| EN | company, firm, client, customer, supplier, employer, commercial register, registered office, invoice | canton, field, group, limited time |

## 9. Regelbasierter Anteil

Ablauf je Textfeld (auf der Analyseansicht, Abschnitt 10):

1. **Suffixsuche** mit einer Alternation aus Literalen (Abschnitt 4), linke Grenze kein Wortzeichen, Bindestrich, Punkt oder `&`; rechte Grenze kein Wortzeichen, Bindestrich oder `/`.
2. **Namensspan nach links**: höchstens 7 Token (Namensteile und Konnektoren zusammen, je höchstens 64 Zeichen), getrennt durch genau ein Leerzeichen. Namensteil = beginnt mit Grossbuchstabe oder Ziffer und steht nicht auf der Stoppliste (Artikel, Präpositionen, Pronomen, Anreden, Satzanfangswörter und eine Auswahl der Kontextwörter aus Abschnitt 8, z. B. Firma, Rechnung, société, ditta, company). Kontextwörter, die auch Namensbestandteil sein können (Treuhand, Fiduciaire), und mehrere Substantive (Offerte, facture, fattura, invoice) stehen nicht auf der Liste. Kleingeschriebene Konnektoren (`&`, und, et, e, and, de, di, von …) nur zwischen Namensteilen. Satzzeichen, Zeilenumbruch oder Stoppwort beenden den Span.
3. **Kein Namensteil gefunden → kein Vorschlag** («Die AG Datenschutz», «La SA est»).
4. **Postleitzahl-Sperre**: Steht links eine vierstellige Zahl als Namensteil, entfällt der Vorschlag («5000 Aarau AG»).
5. **Präfixregel** für Verein, Stiftung, Genossenschaft, Fondation, Association, Coopérative, Fondazione, Associazione, Cooperativa und deutsche Komposita: höchstens 5 Token nach rechts; nur wenn das Wort nicht schon als Suffix verwendet wurde und nicht auf der Ausschlussliste steht (Anstiftung, Brandstiftung u. a.).
6. **Rückabbildung** der Span-Grenzen auf das Original über die Offset-Tabelle.

Laufzeit: Die Muster enthalten nur Literale, Ein-Zeichen-Klassen und begrenzte Wiederholungen (`{1,30}`, `\s?`); keine verschachtelten oder unbegrenzten Quantoren. Die Erweiterung nach links und rechts ist auf 7 bzw. 5 Teile zu 64 Zeichen begrenzt. Damit ist der Aufwand linear in der Textlänge. `reference.py` misst sechs gegnerische Eingaben mit 20'000 und 40'000 Zeichen und verlangt ein Zeitverhältnis unter 3.5 und höchstens 2 s (Abschnitt 14).

Der Regelanteil liefert **Vorschläge**. Nach Leitplanke 1 kann der Klassifikator einen Regeltreffer nicht aufheben; deshalb ist die Regel bewusst eng gehalten (Abschnitt 11).

## 10. Normalisierung

| Schritt | Wirkung | Vektor |
|---|---|---|
| NFKC je Codepoint (Analyseansicht, §03) | Vollbreite `Ｇｍｂｈ` → `Gmbh`; geschütztes Leerzeichen → Leerzeichen | `org-de-eva-05` |
| Entfernen von U+200B, U+200C, U+200D, U+2060, U+FEFF, U+00AD | `A​G` → `AG`, `Gm­bH` → `GmbH` | `org-de-eva-02`, `org-de-eva-07` |
| Offset-Tabelle Analyseansicht → Original | Span umfasst die entfernten Zeichen im Original | alle |
| Kanonische Rechtsformkennung (`AG`, `SA`, `GMBH`, `SARL`, `SAGL`, `KLG`, `SNC`, `LTD`, `INC`, `COOP`, `ASSOC`, `FOUND`, `PREFIX`) | nur für Metriken und Kategorienzählung, nie für Logs mit Treffertext | – |

Gleiche Entität, gleicher Platzhalter: Vergleichsschlüssel für die Konsistenz im Request = Namensteile in Kleinschreibung ohne Akzente plus kanonische Rechtsform («Muster Bau A.G.» und «MUSTER BAU AG» → derselbe `[ORG_n]`). **Annahme**, im Transformationspaket festzulegen.

## 11. Fehlalarm-Risiken

| Risiko | Beispiel | Massnahme | Restrisiko |
|---|---|---|---|
| Kantonskürzel AG | «Baden AG» ohne PLZ und Klammern | PLZ-Sperre, Klammer-Grenze | «Baden AG» ohne PLZ bleibt Treffer, Vektor `org-de-neg-10` (`rule:fp`) |
| Überdehnung durch grossgeschriebene Substantive (de) und Satzanfang mit Konnektor (fr/it) | «Offerte Muster Bau AG», «Fattura di Modello Costruzioni Sagl» | Stoppliste (nur Auswahl, Offerte und Fattura fehlen) | bekannt, Vektoren `org-de-bnd-04`, `org-it-bnd-02` |
| Satzanfang | «Heute Muster AG anrufen» | Stoppliste mit Satzanfangswörtern | unvollständig |
| Gattungsbegriff mit Grossschreibung | «Der Verein Ende Jahr» (de) | keine | Präfixregel überdehnt |
| Produkt mit Rechtsform im Namen | fiktiv: «Muster AG Cloud» | keine | Produkt wird als ORG vorgeschlagen |
| Übermaskierung öffentlicher Namen | eigene Firma, Behörden | Mandanten-Ausnahmeliste (Offene Punkte) | Antwortqualität sinkt |

## 12. Klassifikator-Label, Datenklasse und Standardaktion

| Ebene | Wert | Status |
|---|---|---|
| Klassifikator-Label | `ORG` | Änderungsvorschlag: neues Label in Schema v2 (Ausgabeschema A2/OP-2); in Schema v1 nicht meldbar |
| Rule-Scanner-Typ | `ORG` mit Quelle `rule` und Rechtsformkennung | Vorschlag |
| Datenklasse | Option A: `ORG` (neu); Option B: `CONFIDENTIAL`; Option C: keine (Quasi-Identifikator) | Entscheid offen, Empfehlung A |
| Standardaktion externe Route | A: PSEUDONYMIZE; B: BLOCK bei Treffer; C: ALLOW | Empfehlung A |
| Platzhalter | `[ORG_1]`, `[ORG_2]` … je Request | analog §03 Transformation |
| Plattform-Minimum | Mandant darf ORG nicht unter PSEUDONYMIZE senken, ausser über eine freigegebene Ausnahmeliste | Vorschlag, Vier-Augen-Prinzip nach §03 |

## 13. Bekannte Grenzen

1. Ohne Rechtsformzusatz (Einzelunternehmen, Behörden, Kurzformen) erkennt die Regel nichts; das ist Klassifikator-Aufgabe.
2. Kleinschreibung zweibuchstabiger Kürzel (`muster bau ag`) und gesperrte Schreibung (`G m b H`) werden bewusst nicht erkannt (`org-de-eva-04`, `org-de-eva-06`).
3. Homoglyphen (kyrillisches `І` in `Іnc`) überstehen NFKC; eine Confusables-Abbildung fehlt (`org-en-eva-02`).
4. Kombinierende Akzente (`Sa` + U+0300 + `rl`) werden bei NFKC je Codepoint nicht zusammengesetzt.
5. Die linke Spangrenze ist heuristisch; deutsche Substantive vor dem Namen überdehnen den Span.
6. Namen mit kleingeschriebenen Artikeln im Namen («Boulangerie La Fontaine» mit «La» als Stoppwort) werden abgeschnitten.
7. Bindestrich-Formen («Muster-AG») werden nicht erkannt, um «Theater-AG» auszuschliessen.
8. Nur DE/FR/IT/EN; Rätoromanisch und weitere Sprachen nicht abgedeckt. Master v0.2 §03 sieht Italienisch erst als späteren Ausbau vor; die IT-Vektoren sind Goldset-Kandidaten für diesen Ausbau, keine Zusage für den MVP.

## 14. Testvektoren und Referenzprüfer

Vektordatei: 61 Zeilen im Charter-Format (56 vom Bearbeiter, 5 gegnerische Ergänzungen der Prüfung: `org-de-neg-10`, `org-fr-eva-03`, `org-it-eva-02`, `org-it-bnd-02`, `org-it-bnd-03`). Tags: genau eine Kategorie (`positive`, `negative`, `boundary`, `evasion`), eine Sprache (`lang:de|fr|it|en`) und eine Regelerwartung: `rule:exact` (Regel liefert genau die ORG-Spans), `rule:none` (Regel liefert nichts), `rule:partial` (bekannte Überdehnung, überlappend, aber ungleich), `rule:fp` (Negativfall, für den die Regel bekanntermassen einen Fehlalarm liefert).

| | DE | FR | IT | EN | Summe |
|---|---|---|---|---|---|
| positiv | 7 | 4 | 4 | 3 | 18 |
| negativ | 10 | 2 | 2 | 3 | 17 |
| Grenzfall | 5 | 2 | 3 | 2 | 12 |
| Umgehung | 7 | 3 | 2 | 2 | 14 |
| Summe | 29 | 11 | 11 | 10 | 61 |

Prüfungen in `reference.py`: JSON-Schema je Zeile; eindeutige IDs; `0 <= start < end <= len(text)` in Codepoints; kein Leerraum am Spanrand; kein Span zerschneidet ein Wort; PERSON nur verschachtelt in ORG; Negativfall hat `expect: []`; mindestens 30 Vektoren und 5 je Sprache; Regelerwartung je Tag; Überlappung Optionen A und C; Laufzeit (je Grösse bestes von 5 Durchläufen, damit Messrauschen die Verhältnisgrenze nicht reisst).

Ausgeführt am 15.12.2026 mit Python 3 (Standardbibliothek):

```text
$ cd /home/user/ai-gateway-privacy-filter
$ python3 -I spikes/recognizers/names/organisation-legal-form/reference.py; echo "exit=$?"
vectors: 61  spans: 49
categories: {'boundary': 12, 'evasion': 14, 'negative': 17, 'positive': 18}
languages: {'de': 29, 'en': 10, 'fr': 11, 'it': 11}
rule tags: {'exact': 35, 'fp': 1, 'none': 23, 'partial': 2}
overlap resolution (options A, C) checked on 5 nested ORG/PERSON vectors
linear runtime 20k/40k chars: names 3/6 ms, dots 3/6 ms, sarl 3/7 ms, letters 2/5 ms, prefix 21/42 ms, suffixes 18/27 ms
RESULT: OK
exit=0
```

Gegenprobe: Ein um ein Zeichen verkürzter Span in `org-de-bnd-01` führt zu zwei Fehlern («span splits a word», «rule:exact expected …») und `RESULT: 2 failure(s)`. Die Laufzeiten sind Messungen auf der Entwicklungsumgebung und kein Leistungsnachweis. Hinweis der Prüfung: Die erste Fassung mass jede Grösse nur einmal und scheiterte bei der Nachprüfung an Messrauschen (Verhältnis 3.95 bei 2 ms gegen 9 ms); seit «bestes von 5» drei Läufe in Folge mit `RESULT: OK`.

Synthetische Daten: Alle Firmen-, Personen- und Ortsnamen ausser den Ortsnamen Aarau, Baden, Basel und Zürich in Negativ- und Kontextfällen sowie dem Kantonsnamen Ticino (in `org-it-pos-03`) sind frei erfunden; «Seeberg» kommt auch als realer Ortsname vor und ist hier nur Namensbestandteil erfundener Organisationen (Stämme Muster, Beispiel, Exemple, Modello, Esempio, Example, Sample). Zufällige Übereinstimmungen mit eingetragenen Firmen sind möglich und vor der Goldset-Aufnahme zu prüfen. Keine E-Mail-Adressen.

## 15. Auswirkungen auf das Backlog

| Ticket (Vorschlag) | Inhalt |
|---|---|
| PRIV-ORG-01 | Entscheid Datenklasse ORG (Option A/B/C) im Policy-Entwurf und Nachtrag zu §03 |
| PRIV-ORG-02 | Rule Scanner: Rechtsformsuffix und Präfixregel gemäss Abschnitt 9, übernommen aus dem Spike per Pull Request |
| PRIV-ORG-03 | Klassifikator-Schema v2 mit Label `ORG`, Prompt-Anpassung, Messung im Local-AI-Spike |
| PRIV-ORG-04 | Mandanten-Ausnahmeliste und Hochstufungsliste (CONFIDENTIAL) in der Control Plane |
| QA-ORG-01 | Vektoren ins Goldset übernehmen, Handelsregister-Abgleich der erfundenen Namen |

## 16. Offene Punkte

1. **Datenklasse ORG** (Abschnitt 3): Optionen A, B, C; Empfehlung A plus B als Mandantenregel. Entscheid Auftraggeber und Privacy Engineer.
2. **Rechtsformen und Kürzel prüfen**: Tabelle Abschnitt 4 ist Modellwissen; Prüfung gegen Obligationenrecht und Handelsregisterverordnung, insbesondere Kürzel für Kommandit- und Kommanditaktiengesellschaft sowie die Schreibung «KlG»/«KLG».
3. **Tie-Breaker und Quelle**: Dieses Paket übernimmt K1 bis K6 aus `spannen-zusammenfuehrung.md`. Offen ist, ob bei Option A ein Modell-ORG über einer Regel-PERSON den Platzhaltertyp `[ORG_n]` oder `[PERSON_n]` erhalten soll (CP-1 ergibt `[PERSON_n]`).
6. **Abgleich mit `person-name.md` Regel 12**: verschachtelte PERSON-Spans in Firmen mit Rechtsform ins Goldset aufnehmen (dieses Dokument) oder weglassen (`person-name.md`). Empfehlung: Schichtannotation, weil sie alle drei Optionen auswertbar macht.
4. **Ausnahmeliste** für öffentlich bekannte Namen: wer pflegt sie, gilt sie je Mandant oder je Route, Vier-Augen-Prinzip.
5. **Rechtlicher Sachstand** zum Schutz von Daten juristischer Personen unter dem revidierten DSG: rechtliche Prüfung erforderlich.
