# Erkennungstyp Vertraulichkeitsvermerk (Dokumentsignal der Klasse CONFIDENTIAL)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Datenklassen (CONFIDENTIAL, «BLOCK bei Treffer»), §03 Verarbeitungsstrategie, §03 Detektion (Normalisierung, Überlappungsregel), §03 Output, §03 Fail closed; Team-Charter §13 (Demo D1, «Vertraulichkeitsmarker»)

Rolle: Entwickler für regelbasierte Erkennung

## 1. Zweck und Dateien

Ein Vertraulichkeitsvermerk ist kein Personendatum. Er ist eine Aussage des Verfassers über das ganze Dokument. Dieses Dokument legt fest, wann ein Vermerk als Kennzeichnung gilt, wie er von Fliesstext und E-Mail-Disclaimern getrennt wird und welche Wirkung er auf den Request hat.

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/business/confidentiality-markings.md` | dieses Dokument |
| `tests/fixtures/recognizers/business/confidentiality-markings.jsonl` | 55 synthetische Testvektoren |
| `spikes/recognizers/business/confidentiality-markings/reference.py` | Referenzprüfer (nur Standardbibliothek, keine regulären Ausdrücke) |

## 2. Definition

1. **Vermerk:** ein Begriff aus dem Katalog (Abschnitt 3), der in einer Kennzeichnungsposition steht (Regeln K1–K6, Abschnitt 5).
2. **Span:** erster bis letzter Buchstabe des Katalogbegriffs im Originaltext, Unicode-Codepoints, halboffen `[start, end)`. Klammern, Dekoration, Bezeichner («Klassifizierung:») und Betreffpräfix gehören nicht dazu. Unsichtbare Zeichen und Trenner innerhalb des Begriffs gehören dazu.
3. **Typ:** `CONFIDENTIAL` (Entitätstyp gemäss `docs/design/pipeline/policy/policy-schema.md`, Abschnitt 4). Zusätzliches Merkmal `level` mit den Werten `internal`, `confidential`, `strictly_confidential`.
4. **Wirkung:** Der Treffer ist ein **Dokumentsignal**. Die Policy-Aktion gilt für den ganzen Request (alle Nachrichten), nicht nur für den Span (Abschnitt 9).
5. **Kein Vermerk:** derselbe Begriff im Satz («Bitte behandeln Sie das vertraulich»), flektierte Formen und Ableitungen («vertrauliches Gespräch», «Vertraulichkeit», «Vertrauen», «confidence»), E-Mail-Disclaimer (eigenes Flag `CONFIDENTIALITY_DISCLAIMER`, Regeln D1–D3).

## 3. Formate und Schreibvarianten

### 3.1 Vermerkkatalog

Schreibung im Katalog: kleingeschrieben, ohne Diakritika (Analyseansicht, Abschnitt 7). «schwach» = häufiges Einzelwort, gilt nur mit Bezeichner, in Klammern oder in Grossbuchstaben (Regel F4).

| Stufe (`level`) | DE | FR | IT | EN |
|---|---|---|---|---|
| intern (`internal`) | Nur für den internen Gebrauch, Nur fuer den internen Gebrauch, Nur zum internen Gebrauch, Zum internen Gebrauch, Interne Verwendung, Nur intern, Intern (schwach) | À usage interne (uniquement), Usage interne, Diffusion interne, Interne (schwach) | Uso interno, Ad uso interno, Solo per uso interno | Internal use only, For internal use only, Internal only, Internal (schwach) |
| vertraulich (`confidential`) | Vertraulich, Persönlich und vertraulich | Confidentiel, Confidentielle, Personnel et confidentiel | Riservato, Riservata, Confidenziale, Personale e riservato, Riservato e confidenziale | Confidential, Private and confidential, Privileged & Confidential, Privileged and confidential |
| streng vertraulich / geheim (`strictly_confidential`) | Streng vertraulich, Hochvertraulich, Geheim, Streng geheim | Strictement confidentiel, Très confidentiel, Secret (schwach) | Strettamente riservato, Strettamente confidenziale, Riservatissimo, Segreto (schwach) | Strictly confidential, Highly confidential, Top secret, Secret (schwach) |

**Annahme A1:** Der Katalog ist eine Startliste für Schweizer KMU-Dokumente. Mandanteneigene Stufenbezeichnungen («Kunde vertraulich», «C2») gehören in die Mandanten-Begriffslisten (`tenant-term-lists`), nicht in diesen Plattformkatalog.

### 3.2 Schreibvarianten

| Variante | Beispiel | Behandlung |
|---|---|---|
| Grossbuchstaben | `VERTRAULICH` | Katalogabgleich nach Faltung (N5); Grossschreibung ist zusätzlich Formmerkmal für K3, K5, K6 |
| Sperrschrift | `V E R T R A U L I C H`, `S T R E N G   V E R T R A U L I C H` | N6 verbindet ≥ 3 Einzelbuchstaben mit genau einem Trenner zu einem Wort; zwei oder mehr Leerzeichen trennen Wörter |
| Punkte, Bindestriche | `C.O.N.F.I.D.E.N.T.I.A.L`, `V-E-R-T-R-A-U-L-I-C-H` | wie Sperrschrift (N6), bei K1 über die Buchstabenfolge der Zeile |
| Eckige Klammern | `[VERTRAULICH]`, `[streng vertraulich]` | K2, jede Schreibung |
| Runde Klammern, Anführungszeichen | `(INTERNAL USE ONLY)`, `«VERTRAULICH»` | K3, nur Grossbuchstaben |
| Betreffpräfix | `Betreff: AW: WG: Vertraulich: Budget` | K4 |
| Bezeichner | `Klassifizierung: Intern`, `Classification: Strictly Confidential` | K1 mit Bezeichner |
| Dekoration | `*** VERTRAULICH ***`, `--- Confidentiel ---` | K1, Dekorationszeichen werden übergangen |
| Kaufmanns-Und | `PRIVILEGED & CONFIDENTIAL` | `&` ist zulässige Lücke zwischen Wörtern |

## 4. Prüfziffernverfahren

Keines. Ein Vermerk ist ein natürlichsprachlicher Begriff ohne Struktur oder Prüfsumme. Die Präzision kommt aus Katalog plus Positions- und Formregeln (Abschnitt 5). Es gibt deshalb keine `_INVALID`-Beinahetreffer wie bei IBAN oder AHV.

## 5. Erkennungsverfahren

Der Scanner arbeitet zeilenweise auf der Analyseansicht (Abschnitt 7). Zeilenenden: `\n`, `\r`, VT, FF, NEL, U+2028, U+2029. Jede Zeile wird einmal durchlaufen.

### 5.1 Kennzeichnungsregeln (ein Treffer genügt)

| Nr. | Regel | Beispiel → Span |
|---|---|---|
| K1 | **Alleinstehende Zeile:** Die Zeile enthält nur Buchstaben und Dekorationszeichen (Leerraum, `* _ - – — = # \| : . · • / \ [ ] ( ) { } < > « » ‹ › " ' „ " " ' ' ! + ~ &`), keine Ziffern. Die Buchstabenfolge ergibt genau einen Katalogbegriff, oder Bezeichner + `:` + Katalogbegriff. Jede Schreibung. Höchstens 80 Buchstaben. | `Streng vertraulich` (Fusszeile) → `Streng vertraulich` |
| K1b | Schwacher Begriff allein auf der Zeile nur in Grossbuchstaben. | `INTERN` → Treffer; `Intern` → kein Treffer |
| K2 | **Eckige, geschweifte, spitze Klammer** mit genau einem Katalogbegriff als Inhalt (nur Buchstaben, Lücken, `:`), höchstens 60 Zeichen bis zur schliessenden Klammer. Jede Schreibung, an jeder Position. | `Entwurf [streng vertraulich] zur Prüfung` |
| K3 | **Runde Klammer, Guillemets, Anführungszeichen** wie K2, aber nur wenn alle Buchstaben gross sind. | `(INTERNAL USE ONLY)` → Treffer; `«vertraulich»` → kein Treffer |
| K4 | **Betreffposition:** Zeile beginnt mit `Betreff`/`Betr`/`Subject`/`Objet`/`Oggetto` + `:`, danach bis zu 5 Antwortpräfixe (`Re`, `AW`, `WG`, `FW`, `Fwd`, `TR`, `R`, `RIF`, `I`) mit `:`, dann ein Katalogbegriff, gefolgt von Trenner (`: - – — \| /`), `]`, `)` oder Zeilenende. | `Objet : STRICTEMENT CONFIDENTIEL - offre` |
| K5 | **Zeilenanfang:** Nach optionaler Dekoration beginnt die Zeile mit einem Katalogbegriff in Grossbuchstaben oder mit grossem Anfangsbuchstaben, gefolgt von Trenner oder Zeilenende. Schwache Begriffe nur in Grossbuchstaben oder wenn Stufe streng vertraulich. | `Geheim – Verhandlungsstrategie` |
| K6 | **Grossbuchstaben im Satz:** nicht schwacher Katalogbegriff, alle Buchstaben gross, Einzelwort mindestens 4 Buchstaben. Ausgenommen F3 und F5. | `Dieses Dokument ist STRENG VERTRAULICH und …` |

### 5.2 Fliesstextregeln (kein Vermerk)

| Nr. | Regel | Negativbeispiel |
|---|---|---|
| F1 | Ein Katalogbegriff ausserhalb von K1–K6 ist Fliesstext. | `Bitte behandeln Sie das vertraulich.` |
| F2 | Abgleich nur auf ganze Wörter. Flexionen und Ableitungen sind keine Katalogbegriffe. | `Vertrauen`, `vertrauliches Gespräch`, `Vertraulichkeit`, `confidence`, `confidentiality` |
| F3 | K6 entfällt, wenn eines der zwei Wörter davor oder danach ein Behandlungsverb ist (`behandeln`, `behandelt`, `treat`, `treated`, `traiter`, `trattare`, `trattato`). | `BITTE VERTRAULICH BEHANDELN.` |
| F4 | Schwache Begriffe (`intern`, `interne`, `internal`, `secret`, `segreto`) zählen nur mit Bezeichner (K1), in Klammern (K2/K3), allein in Grossbuchstaben (K1b) oder an Zeilenanfang nach K5. | `Das Projekt ist intern bekannt.`, `Secret Santa am Freitag` |
| F5 | K6 entfällt in «Schreizeilen»: mehr als 8 Wörter und kein Kleinbuchstabe. | `WIR HABEN DAS ALLES VERTRAULICH BESPROCHEN …` |

### 5.3 Disclaimer-Regeln (Grenzfall, eigenes Flag)

| Nr. | Regel |
|---|---|
| D1 | Enthält die Zeile eines K-Treffers ein Disclaimer-Stichwort (Abschnitt 6), wird kein Vermerk gemeldet, sondern das Flag `CONFIDENTIALITY_DISCLAIMER`. |
| D2 | Bei K1 (alleinstehende Zeile) gilt D1 auch, wenn die nächste nicht leere Zeile (höchstens 3 Zeilen weiter, 400 Zeichen geprüft) ein Disclaimer-Stichwort enthält. |
| D3 | Eine Zeile mit Disclaimer-Stichwort und einem nicht schwachen Katalogbegriff im Fliesstext setzt ebenfalls das Flag. |

**Annahme A2:** Das Flag wird an die Policy Engine übergeben, nicht verworfen. Seine Standardaktion ist ein offener Punkt (OP-1).

### 5.4 Überlappung

Alle Stufen haben dieselbe Aktion (BLOCK, Abschnitt 9). Nach der Überlappungsregel aus Master v0.2 §03 («stärkste Aktion, dann längster Span, stabiler Tie-Breaker») gewinnt deshalb der längere Span; bei gleicher Länge der frühere Start. `STRENG VERTRAULICH` ergibt einen Span der Stufe `strictly_confidential`, nicht zusätzlich `VERTRAULICH`. Überlappt ein Vermerk einen Treffer eines anderen Typs (z. B. Mandantenbegriff), entscheidet die Engine nach derselben Regel; da beide BLOCK auslösen, ändert sich der Gesamtentscheid nicht.

### 5.5 Laufzeitverhalten je Muster

Der Referenzprüfer verwendet keine regulären Ausdrücke. Jede Regel ist ein Durchlauf mit fester Obergrenze. Katastrophales Backtracking ist damit ausgeschlossen. Für eine Produktivumsetzung mit regulären Ausdrücken gelten dieselben Grenzen als Quantoren (`{1,60}` statt `*`), keine verschachtelten Quantoren und keine Rückverweise.

| Muster | Grenze | Begründung linear |
|---|---|---|
| Analyseansicht (N1–N6) | ein Durchlauf, Cluster aus Basiszeichen + Kombinationszeichen | jedes Zeichen wird einmal gelesen |
| Zeilenaufteilung | ein Durchlauf | — |
| K1 | Abbruch nach 80 Buchstaben oder beim ersten unzulässigen Zeichen; 12 Bezeichner als Präfixvergleich | O(Zeilenlänge), Konstante 12 |
| K2/K3 | Fenster 60 Zeichen nach öffnender Klammer; neue öffnende Klammer beendet das Fenster | jedes Zeichen höchstens 60-mal betrachtet |
| K4 | höchstens 5 Antwortpräfixe, dann ein Katalogabgleich | konstante Zahl Schritte pro Zeile |
| Katalogabgleich (K4–K6) | Index nach erstem Wort; höchstens 6 Wörter je Begriff, Lücke höchstens 5 Zeichen | pro Wort konstante Arbeit (Katalog fest, 48 Einträge) |
| Disclaimer-Prüfung | einmal pro Zeile, Ergebnis zwischengespeichert; Folgezeile höchstens 400 Zeichen | keine Wiederholung pro Treffer |
| Überlappung | sortieren und ein Durchlauf mit Stapel | O(h log h) für h Treffer |

Der Referenzprüfer misst neun gegnerische Eingaben mit je mindestens 50'000 Zeichen und vergleicht die Laufzeit mit der doppelt so langen Eingabe (Schwelle: Verhältnis < 3.5, Einzellauf < 3 s).

## 6. Kontextwörter DE/FR/IT/EN

| Funktion | DE | FR | IT | EN |
|---|---|---|---|---|
| Bezeichner (K1) | Klassifizierung, Klassifikation, Vertraulichkeitsstufe, Schutzstufe, Einstufung | Classification, Niveau de confidentialité | Classificazione, Livello di riservatezza | Classification, Security classification, Sensitivity, Confidentiality level |
| Betreffpräfix (K4) | Betreff, Betr | Objet | Oggetto | Subject |
| Antwortpräfix (K4) | AW, WG | TR | R, RIF, I | Re, FW, Fwd |
| Behandlungsverb (F3, negativ) | behandeln, behandelt | traiter | trattare, trattato | treat, treated |
| Disclaimer-Stichwort (D1–D3) | ausschliesslich für den Adressaten, ausschliesslich für den Empfänger, nur für den Adressaten bestimmt, irrtümlich erhalten, nicht der richtige Adressat | exclusivement au destinataire, destinataire, par erreur | destinatario, per errore | intended solely, intended only, intended recipient, if you (have) received, received this e-mail/message in error |

Kontextwörter erhöhen keine Konfidenz. Sie sind Teil der Positionsregeln (Bezeichner, Betreff) oder schliessen einen Treffer aus (Verb, Disclaimer).

## 7. Normalisierung

Analyseansicht mit Offset-Mapping gemäss Master v0.2 §03 Detektion, gleiche Reihenfolge wie im Prototyp `spikes/local-ai/harness/rules.py` (`normalize_with_map`), ergänzt um N4–N6.

| Nr. | Schritt | Wirkung |
|---|---|---|
| N1 | Zero-Width- und Steuerzeichen entfernen (U+200B–U+200F, U+2060, U+FEFF, U+00AD, U+180E) | `Vertrau​lich` → `vertraulich`; das Zeichen bleibt im Original-Span, wenn es innerhalb liegt |
| N2 | NFKC je Cluster (Basiszeichen + Kombinationszeichen) | Vollbreite `ＶＥＲＴＲＡＵＬＩＣＨ`, zerlegtes `e` + U+0300 |
| N3 | Verwechslungszeichen falten (kyrillisch/griechisch → lateinisch, Tabelle aus dem Prototyp) | `VЕRTRAULICH` mit kyrillischem Е |
| N4 | Diakritika entfernen (NFKD, Kombinationszeichen weg) | `für` → `fur`, `Très` → `tres`; `fuer` steht separat im Katalog |
| N5 | Casefold; Grossschreibung des Originals wird je Zeichen gemerkt | `U+00DF` (Eszett) → `ss`; Formregeln K3/K5/K6 prüfen das gemerkte Merkmal |
| N6 | Sperrschrift verbinden: ≥ 3 Einzelbuchstaben mit genau einem Lückenzeichen (`␠ - & / . · +`) | `V E R T R A U L I C H` → ein Wort |

Jedes Zeichen der Ansicht trägt Start- und End-Offset im Original. Kann ein Span nicht zurückgeführt werden, bricht der Scanner ab (Fail closed, Master v0.2 §03).

## 8. Fehlalarm-Risiken

| Nr. | Risiko | Beispiel | Massnahme | Restrisiko |
|---|---|---|---|---|
| R1 | E-Mail-Signaturen mit Standard-Disclaimer | `This e-mail is confidential and intended solely …` | D1–D3: Flag statt Vermerk | hoch, siehe OP-1 |
| R2 | Spielerischer Gebrauch am Zeilenanfang | `Top Secret: Die Weihnachtsfeier …` | keiner (bewusst, Fail closed); Vektor 035 | mittel |
| R3 | Überschrift «Intern» in Handbüchern | `Intern` als Kapitel | F4/K1b: nur in Grossbuchstaben | gering |
| R4 | Vorlagen mit leerem Vermerkfeld | `Klassifizierung: Vertraulich / Intern / Öffentlich` als Auswahlliste | keine (Zeile ist kein einzelner Begriff → kein K1; K5 entfällt) | gering |
| R5 | Zitat eines Vermerks in einer Frage | `Was bedeutet [VERTRAULICH] im Kopf?` | keiner; Treffer K2 | mittel, Nutzerhinweis in der Oberfläche |
| R6 | Grossgeschriebene Überschrift, die den Begriff enthält | `VERTRAULICHE HINWEISE` | F2 (Flexion) | gering |
| R7 | Rechtsbegriffe | `Attorney-Client Privileged` ohne «confidential» | nicht im Katalog (Annahme A3) | Unterdetektion statt Fehlalarm |

**Annahme A3:** Vermerke ohne einen der Katalogbegriffe (z. B. «Anwaltsgeheimnis», «Attorney-Client Privileged») erkennt diese Regel nicht. Sie sind Kandidaten für die kontextuelle Erkennung durch den lokalen Klassifikator (Master v0.2 §03 Verarbeitungsstrategie, Schritt 2).

## 9. Standard-Policy-Aktion und Datenklasse

| Stufe | Datenklasse Master v0.2 §03 | Standardaktion externe Route | Begründung |
|---|---|---|---|
| `internal` | CONFIDENTIAL | BLOCK | §03: «BLOCK bei Treffer». Der Verfasser hat den Text als nicht für Dritte bestimmt gekennzeichnet; ein KI-Anbieter ist Dritter. |
| `confidential` | CONFIDENTIAL | BLOCK | wie oben |
| `strictly_confidential` | CONFIDENTIAL | BLOCK | wie oben; zusätzlich höchste Stufe, keine Lockerung ohne Vier-Augen-Prinzip |
| Flag `CONFIDENTIALITY_DISCLAIMER` | CONFIDENTIAL (Annahme A2) | BLOCK (vorläufig, OP-1) | Fail closed, bis der Auftraggeber über die Behandlung entschieden hat |

Wirkung auf den Request:

1. **Ganzer Request.** Ein Vermerk in irgendeiner Nachricht (System, Nutzer, Verlauf) sperrt den ganzen Request: 403 `POLICY_BLOCKED`, 0 Provideraufrufe (Fehlerpfad FP-16 in `docs/architecture/anfrage-lebenszyklus-und-fehlerpfade.md`).
2. **Warum nicht REDACT.** REDACT würde nur den Vermerk entfernen und den als vertraulich gekennzeichneten Inhalt senden. Das Signal ginge verloren und der Schutzzweck würde verfehlt.
3. **Warum nicht PSEUDONYMIZE.** Ein Vermerk hat keine Identität, die ein Platzhalter ersetzen könnte.
4. **Lokale Route.** Gleiche Erkennung; die Aktion richtet sich nach der Policy der lokalen Route (§03: «keine pauschale Ausnahme»).
5. **Antwortprüfung.** Enthält die Antwort des Anbieters einen Vermerk, gilt §03 Output: Antwort sperren.
6. **Audit.** Zählung unter `CONFIDENTIAL` gemäss `docs/design/observability/audit-ereignisse.md`; kein Treffertext, keine Stufe als Freitext.
7. **Oberfläche.** Die Ablehnung nennt die Ursache («Der Text enthält einen Vertraulichkeitsvermerk») und die Position, aber nicht den übrigen Inhalt.

**Änderungsvorschlag ÄV-1:** Das Treffermerkmal `level` wird in der Policy adressierbar (z. B. `{entity: CONFIDENTIAL, level: internal, action: …}`), damit ein Mandant die Stufe «intern» für freigegebene Low-Risk-Anwendungsfälle anders behandeln kann als «streng vertraulich». Begründung: Interne Arbeitsdokumente sind häufig und meist wenig sensibel; eine pauschale Sperre treibt Nutzer zu ungeschützten Kanälen. Erfordert eine Erweiterung des geschlossenen Policy-Schemas (neue `schema_version`). Bis zur Entscheidung gilt BLOCK für alle Stufen; eine Lockerung unter das Plattform-Minimum ist ausgeschlossen (§03).

**Änderungsvorschlag ÄV-2:** Ein eigener Signaltyp `CONFIDENTIALITY_DISCLAIMER` neben `CONFIDENTIAL`, damit Disclaimer getrennt von echten Vermerken konfiguriert werden können (siehe OP-1).

## 10. Bekannte Grenzen

1. Kein Vermerk in Bildern, PDF-Kopfzeilen oder Dateien: Dateien sind nicht im MVP (Master v0.2 Leitplanken).
2. Kopf- und Fusszeilen sind im eingefügten Text nicht als solche erkennbar; die Regeln stützen sich nur auf Zeile, Form und Position.
3. Vermerk mit Ziffern auf derselben Zeile ohne Trenner (`Vertraulich 2027`) wird nicht erkannt (Vektor 037).
4. Vermerk in Kleinschreibung mitten im Satz ohne Klammer bleibt unerkannt, auch wenn er gemeint ist.
5. Sprachen ausserhalb DE/FR/IT/EN sind nicht abgedeckt.
6. Verwechslungstabelle (N3) ist klein; eine geprüfte Confusables-Quelle ist vor dem Pilot nötig (wie im Prototyp vermerkt).
7. Sperrschrift mit Doppelleerzeichen zwischen jedem Buchstaben wird ausserhalb von K1/K2 nicht verbunden.
8. Kein Recall- oder Precision-Wert gemessen. Die Vektoren prüfen Regeln, sie sind kein Benchmark (Master v0.2 §10).

## 11. Testvektoren und Referenzprüfer

Format gemäss Team-Charter §10 Regel 7, ergänzt um `expect_level` (Stufe je Span), `expect_flags` (Disclaimer-Flag) und `expect_scope` (immer `request`). Unsichtbare und nicht lateinische Zeichen stehen als `\uXXXX`-Escape. Vektor 055 nutzt `text_parts`.

| Art (`kind:`) | Anzahl | Inhalt |
|---|---|---|
| positive | 21 | K1–K6 in DE/FR/IT/EN, alle drei Stufen, zwei Vermerke in einem Text |
| negative | 13 | «Vertrauen», «vertrauliches Gespräch», «confidence», Behandlungsverb, schwache Begriffe, Schreizeile |
| boundary | 3 | spielerischer Gebrauch, Guillemets klein, Ziffern auf der Zeile |
| disclaimer | 4 | EN inline, EN mit Grossbuchstaben, DE mit Kopfzeile, FR |
| evasion | 14 | Sperrschrift, Punkte, Bindestriche, Zero-Width (U+200B, U+200D, U+00AD), gemischte Schreibung, kyrillisch, griechisch, Vollbreite, zerlegte Diakritika, `text_parts` |

Befehl und Ergebnis (ausgeführt am 15.12.2026):

```
$ python3 /home/user/ai-gateway-privacy-filter/spikes/recognizers/business/confidentiality-markings/reference.py
vectors: 55  kinds: {'kind:boundary': 3, 'kind:disclaimer': 4, 'kind:evasion': 14, 'kind:negative': 13, 'kind:positive': 21}
runtime brackets-open            len= 50000 t=0.070s  ratio(2x)=1.47  ok
runtime brackets-unclosed-term   len= 50000 t=0.073s  ratio(2x)=1.78  ok
runtime letter-spaced-no-break   len= 50000 t=0.076s  ratio(2x)=2.02  ok
runtime reply-chain              len= 50009 t=0.060s  ratio(2x)=2.12  ok
runtime caps-terms-one-line      len= 50000 t=0.087s  ratio(2x)=2.04  ok
runtime standalone-lines         len= 50000 t=0.064s  ratio(2x)=2.15  ok
runtime zero-width-flood         len= 50011 t=0.003s  ratio(2x)=2.00  ok
runtime disclaimer-line          len= 50000 t=0.062s  ratio(2x)=1.98  ok
runtime long-letters             len= 50000 t=0.046s  ratio(2x)=2.08  ok
RESULT: PASS
```

Exit-Code 0. Die Laufzeiten schwanken mit der Last der Maschine. Gegenprobe: In einer Kopie der Vektordatei wurde der Start von Vektor 001 um eins verschoben; der Prüfer meldet `expected [('CONFIDENTIAL', 1, 11)], got [('CONFIDENTIAL', 0, 11)]` und endet mit `RESULT: FAIL (1 errors)`, Exit-Code 1.

Geprüft werden: Pflichtfelder, `text` oder `text_parts` (genau eines), eindeutige IDs, Typ `CONFIDENTIAL`, Offsets im Bereich und auf Buchstaben, Übereinstimmung der Treffer mit `expect`, Stufe, Flags, Scope, reservierte E-Mail-Domains, mindestens 25 Vektoren, jede Art und jede Umgehungsklasse (Zero-Width, Trenner, Schreibung, Homoglyph, NFKC) mindestens einmal, Laufzeit.

Der Referenzprüfer ist Wegwerfcode der Konzeptionsphase. Für Demo D1 ist er die Vorlage für den Erkenner in `packages/privacy`; die Übernahme erfolgt per Pull Request mit Review.

## 12. Auswirkungen auf das Backlog

| Thema | Vorschlag |
|---|---|
| Story Erkenner Vertraulichkeitsvermerk | eigene Story im Epic Mandantenregeln oder als ST-RULE-17 ff. (`docs/backlog/stories/epic-02-erkennung-regeln.md`, O-7); Abnahme: alle 55 Vektoren und Laufzeittest grün |
| Policy-Schema | ÄV-1 (`level` adressierbar) und ÄV-2 (Disclaimer-Signal) im Paket Policy-Schema entscheiden |
| Oberfläche | Ablehnungstext für Vertraulichkeitsvermerk mit Position und nächstem Schritt |
| Goldset | Vermerk- und Disclaimer-Fälle in den Erkennungsbenchmark aufnehmen; Fehlalarmrate R1 messen |

## Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Wie werden E-Mail-Disclaimer behandelt (Fehlalarm R1)? | a) wie Vermerk sperren (spezifikationsnah, viele Fehlalarme bei eingefügten E-Mails); b) Flag ohne Sperre (weniger Fehlalarme, aber echte Vermerke in Disclaimer-Nähe gehen durch); c) eigenes Signal mit Standard BLOCK, vom Mandanten auf ALLOW setzbar (ÄV-2); d) Disclaimer-Zeilen vor dem Versand entfernen (REDACT der Zeile) und den Rest normal prüfen | c) für das Demo mit Standard BLOCK; d) als Ausbau prüfen, da Disclaimer für die KI-Antwort wertlos sind |
| OP-2 | Gilt BLOCK auch für Stufe «intern»? | a) ja, alle Stufen (heute); b) Stufe adressierbar (ÄV-1) | a) für Demo D1, b) vor dem Pilot entscheiden |
| OP-3 | Gehören mandanteneigene Stufen («C1»–«C4», «Kunde vertraulich») in den Plattformkatalog? | a) nein, über Mandanten-Begriffslisten; b) Katalog pro Mandant erweiterbar | a) |
| OP-4 | Wie wird der Vermerk dem Nutzer angezeigt, ohne den restlichen Inhalt in Fehlermeldungen offenzulegen? | a) nur Ursache; b) Ursache + Position (Offset) | b), Position nur in der Vorschau der eigenen Sitzung |
| OP-5 | Katalog und Disclaimer-Stichwörter fachlich prüfen (Sprachen FR/IT, Behördenstufen) | a) Review durch Muttersprachige; b) Ausbau nach Goldset-Ergebnis | a) vor dem Pilot |
