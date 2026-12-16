# Erkennungsbaustein Unternehmens-Identifikationsnummer (UID)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag (obligatorische Python-Regeln für Schweizer Kennzeichen), §03 Datenklassen (CH_ID), §03 Detektion, §03 Policy-Format; Charter §10, §11, §13

Rolle: Entwickler für regelbasierte Erkennung · Dateien: dieses Dokument, `tests/fixtures/recognizers/ch/uid-nummer.jsonl`, `spikes/recognizers/ch/uid-nummer/reference.py`

## 1. Definition

| Merkmal | Inhalt | Quelle |
|---|---|---|
| Bezeichnung | Unternehmens-Identifikationsnummer (UID); FR «numéro d'identification des entreprises (IDE)»; IT «numero d'identificazione delle imprese (IDI)»; EN «Unique Enterprise Identification Number (UID)» | Q1, Q3, Q5, Q6 |
| Aufbau | Präfix «CHE», eine nach dem Zufallsprinzip zugeteilte achtstellige Zahl, eine Prüfziffer | Q1 (UIDV Art. 5) |
| Vergabe | Bundesamt für Statistik (BFS), über UID-Stellen gemeldet | Q1 (UIDV Art. 2, 6), Q3 |
| Natürliche Personen | UID-Einheiten können natürliche Personen sein (z. B. Einzelunternehmen), sofern sie bei mindestens einer UID-Stelle registriert sind | Q1 (UIDV Art. 1 Abs. 1) |
| Öffentlichkeit | Kernmerkmale werden einzeln abfragbar publiziert, aber nur mit Einwilligung der UID-Einheit, sofern kein anderes Bundesgesetz die Veröffentlichung vorschreibt | Q4 (UIDG Art. 11 Abs. 1 und 3, nicht amtliche Fassung) |
| Zusätze | «HR/RC» (Handelsregister) und «MWST/TVA/IVA» (Mehrwertsteuer) werden der UID nachgestellt | Q1 (UIDV Art. 8) |
| Verwandte Präfixe | «ADM» für Administrativeinheiten | Q2 (eCH-0097 Abschnitt 2.4.1) |

Abgrenzung dieses Pakets: Erkannt wird nur der UID-Kern (`CHE` + 9 Ziffern). Die Zusätze «MWST/TVA/IVA» behandelt das Paket `mwst-nummer`, «HR/RC» das Paket Handelsregister-Nummer. Der Span endet nach der neunten Ziffer.

Rechtliche Aussagen in diesem Dokument sind ein technischer Sachstand mit Quelle. Rechtliche Prüfung erforderlich.

## 2. Formate und Schreibvarianten

| Nr. | Variante | Beispiel (synthetisch) | Erkannt |
|---|---|---|---|
| F1 | Standard | `CHE-123.456.788` | ja |
| F2 | Kompakt | `CHE123456788` | ja |
| F3 | Leerzeichen | `CHE 123 456 788` | ja |
| F4 | Kleinschreibung, gemischt | `che-123.456.788`, `Che-…` | ja |
| F5 | Mit Zusatz | `CHE-555.555.557 MWST` | ja, nur Kern |
| F6 | Ohne Präfix mit Kontextwort | `UID: 987.654.326` | ja, nur bei gültiger Prüfziffer |
| F7 | Andere Trennzeichen | Apostroph, Halbgeviertstrich, Schrägstrich, Zeilenumbruch, je Lücke höchstens 3 Zeichen | ja |
| F8 | Einzelziffern getrennt | `CHE 1 2 3 4 5 6 7 8 8` | ja |
| F9 | Präfix ADM | `ADM-123.456.788` | nein (Annahme A3) |

Die amtliche Schreibweise im Beispiel des BFS ist `CHE-123.456.789` (Q3). Diese Beispielnummer hat rechnerisch eine falsche Prüfziffer (richtig wäre 8, siehe Abschnitt 3) und wird deshalb als `CH_UID_INVALID` erkannt (Vektor `edge-01`).

## 3. Prüfziffernverfahren (Modulo 11)

Quelle: eCH-0097 V5.1, Abschnitt 2.4.2 (Q2). Die UIDV nennt nur «eine Prüfziffer» (Q1, Art. 5), nicht das Verfahren.

Regeln:

1. Ziffern 1 bis 8 einzeln mit den Gewichten **5, 4, 3, 2, 7, 6, 5, 4** multiplizieren und die Produkte addieren.
2. Die Summe durch 11 teilen; Rest `r = Summe mod 11`.
3. Prüfziffer `p = 11 − r`.
4. Ist `r = 0`, ist die Prüfziffer **0** (Q2: «Ergibt sich … eine ganze Zahl ohne Rest, wird als Prüfziffer die Null (0) eingesetzt»).
5. Ergibt sich `p = 10` (also `r = 1`), wird die Nummer **nicht vergeben, der Code ist ungültig** (Q2: «Falls sich als Prüfziffer eine "10" ergibt, so wird diese Nummer nicht vergeben. Der Code wäre also ungültig.»).
6. Die neunte Ziffer muss gleich `p` sein.

Status der Quelle: eCH-0097 V5.1 ist als «Abgelöst» gekennzeichnet, V5.2.0 als zurückgezogen («Annulé»); die Nachfolge eCH-0098 V6.0.0 enthält das Verfahren nicht (Volltextsuche nach «Prüfziffer», «Modulo» ohne Treffer, Q7). Ein aktuelles BFS-Dokument mit dem Verfahren wurde nicht gefunden. Das Verfahren selbst ist durch die Gesetzesnorm (Prüfziffer, Q1) nicht geändert worden; dies ist eine Annahme (A1) und offener Punkt OP-1.

### Nachrechnung (Schritt für Schritt)

Beispiel 1, `CHE-123.456.788` (gültig):

| Stelle | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Ziffer | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| Gewicht | 5 | 4 | 3 | 2 | 7 | 6 | 5 | 4 |
| Produkt | 5 | 8 | 9 | 8 | 35 | 36 | 35 | 32 |

Summe 168; 168 = 15 × 11 + 3, also r = 3; p = 11 − 3 = **8**. Die neunte Ziffer 8 stimmt. `CHE-123.456.789` ist damit ungültig.

Beispiel 2, Rest 0, `CHE-506.070.800`: Produkte 5×5 = 25, 0, 6×3 = 18, 0, 7×7 = 49, 0, 8×5 = 40, 0; Summe 132 = 12 × 11, r = 0 → p = **0** (gültig).

Beispiel 3, Sonderfall Rest 10, `CHE-444.444.44x`: 4 × (5+4+3+2+7+6+5+4) = 4 × 36 = 144; 144 = 13 × 11 + 1, r = 1 → p = 10 → **keine gültige Nummer**, unabhängig von der neunten Ziffer. Ebenso `CHE-123.456.72x` (Summe 144).

Beispiel 4, `CHE-777.777.771`: 7 × 36 = 252; 252 = 22 × 11 + 10, r = 10 → p = **1** (gültig; nicht mit dem Sonderfall p = 10 verwechseln).

Alle Prüfziffern der Vektordatei stehen mit Summe und Rest im Feld `note`; der Referenzprüfer rechnet die Beispiele 1 bis 4 im Selbsttest unabhängig nach.

## 4. Erkennungsverfahren

Ablauf je texttragendem Feld (Master v0.2 §03 Detektion):

1. Analyseansicht mit Offset-Abbildung bilden (Abschnitt 6).
2. Regel P (Präfix) auf der Analyseansicht ausführen.
3. Regel K (Kontext) ausführen; Treffer, die einen Treffer aus Regel P überlappen, verwerfen.
4. Prüfziffer nach Abschnitt 3 prüfen und Typ setzen.
5. Spans auf das Original zurückbilden; bei Abbildungsfehler sperren (fail closed).

| Regel | Muster (Analyseansicht) | Prüfziffer gültig | Prüfziffer falsch oder Rest 10 |
|---|---|---|---|
| P | `(?<!\w)CHE` (ohne Gross-/Kleinschreibung) + `SEP{0,3}` + `[0-9](?:SEP{0,3}[0-9]){8}` + Endbedingung | `CH_UID` | `CH_UID_INVALID` |
| K | Kontextwort (Abschnitt 5, nur Kurz- und Langformen) + `[^0-9\n]{0,16}` + dieselbe Ziffernfolge, nicht direkt an Buchstabe oder Ziffer | `CH_UID` | kein Treffer |

Definitionen:

- `SEP` = Leerzeichen, Tab, CR, LF, `.`, `-`, `'`, `/`, U+2010 bis U+2015, U+2212, U+2019. Geschützte Leerzeichen sind nach NFKC bereits Leerzeichen.
- Endbedingung: keine weitere Ziffer und kein `.`, `-` oder `/` gefolgt von einer Ziffer (sonst längere Nummer, Vektor `edge-07`).
- Span: Regel P vom ersten Präfixzeichen bis zur neunten Ziffer; Regel K nur die Ziffernfolge.

Laufzeit: Alle Wiederholungen sind begrenzt (`{0,3}`, `{8}`, `{0,16}`); die Trennzeichenklasse und die Ziffernklasse sind disjunkt, daher kein katastrophales Backtracking. Der Aufwand je Startposition ist konstant (höchstens 9 Ziffern + 27 Trennzeichen + 16 Füllzeichen), insgesamt linear in der Textlänge. Beleg: gegnerische Texte im Referenzprüfer (Abschnitt 11).

Konfidenz (Annahme A4, Startwerte, nach Benchmark festlegen): `CH_UID` aus Regel P 0.95, aus Regel K 0.85; `CH_UID_INVALID` 0.60.

## 5. Kontextwörter

| Sprache | Kontextwörter | in Regel K |
|---|---|---|
| DE | UID, UID-Nr., Unternehmens-Identifikationsnummer, Unternehmensidentifikationsnummer | ja (UID, Langform) |
| DE (nur Signal) | Firmennummer, Handelsregister, Firma, GmbH, AG, Einzelunternehmen | nein |
| FR | IDE, numéro IDE, numéro d'identification des entreprises | ja (IDE, Langform) |
| IT | IDI, numero IDI, numero d'identificazione delle imprese | ja (IDI, Langform) |
| EN | UID, enterprise identification number, business identification number, company ID | ja (ausser «company ID») |

Regeln:

1. Kurzformen UID, IDE, IDI nur in Grossschreibung und als ganzes Wort (`ide` in «Idee» oder «idea» löst nicht aus).
2. Kontextwörter erhöhen in Regel P nur die Konfidenz; sie sind keine Voraussetzung.
3. Die Kontextwörter der Zeile «nur Signal» sind zu unspezifisch für Regel K und gehen nur an den lokalen Klassifizierer.

## 6. Normalisierung

Konsistent mit den Paketen `evasion/zero-width-unsichtbare-zeichen` und `evasion/trennzeichen-leerraum` (deren Codepunkt-Tabelle hat Vorrang; hier ist nur der für die UID nötige Ausschnitt umgesetzt).

1. Jeden Codepunkt einzeln mit NFKC normalisieren (Vollbreite, geschützte Leerzeichen, Vollbreiten-Satzzeichen).
2. Unsichtbare Zeichen entfernen: U+00AD, U+034F, U+180E, U+200B bis U+200D, U+2060 bis U+2064, U+FEFF.
3. Jede Unicode-Dezimalziffer (Kategorie Nd, z. B. arabisch-indisch) auf ihre ASCII-Ziffer abbilden.
4. Für jedes Zeichen der Analyseansicht den Index im Original festhalten. Rückabbildung: `start = map[s]`, `end = map[e−1] + 1`. Entfernte Zeichen innerhalb eines Treffers liegen damit im Original-Span (Vektor `evas-03`).
5. Für den Prüfziffernvergleich alle Nicht-Ziffern aus der Treffer-Ziffernfolge entfernen.
6. Die Transformation wirkt immer auf das Original anhand des zurückgebildeten Spans (Master v0.2 §03).

## 7. Fehlalarm-Risiken

| Nr. | Risiko | Beispiel | Massnahme |
|---|---|---|---|
| R1 | Währung CHF statt Präfix CHE | `CHF 123.456.788` | Präfix exakt `CHE`; Vektor `neg-01` |
| R2 | ISO-Ländercode CHE ohne Nummer | `Land: CHE (Schweiz)` | Ziffernfolge zwingend; `neg-02` |
| R3 | Neunstellige Bestell-, Konto- oder Rechnungsnummern | `Bestellnummer 123.456.788` | ohne Präfix nur mit Kontextwort und gültiger Prüfziffer; `neg-03` |
| R4 | Wortbestandteil | `NICHE123456788` | `(?<!\w)` vor dem Präfix; `neg-06` |
| R5 | Längere Ziffernfolgen | `CHE-123.456.7881`, `CHE-123.456.788.5` | Endbedingung; `neg-05`, `edge-07` |
| R6 | BUR-Nummer (8 Ziffern) der Arbeitsstätte | `BUR-Nummer 12345678` | genau 9 Ziffern; `neg-09` |
| R7 | Zufällig gültige Prüfziffer ohne Präfix | etwa 1 von 11 neunstelligen Zahlen ist gültig | Regel K nur mit Kontextwort in höchstens 16 Zeichen Abstand |
| R8 | Offensichtliche Musternummern | `CHE-000.000.000` (rechnerisch gültig) | wird erkannt; keine Plausibilitätsprüfung über die Prüfziffer hinaus (Annahme A5) |

## 8. Standard-Policy-Aktion und Datenklasse

Die Master-Spezifikation v0.2 nennt die UID nicht. §03 führt in CH_ID «AHV-Nummer, andere behördliche Identifikatoren» mit Default BLOCK.

**Annahme A2:** Die UID ist ein «anderer behördlicher Identifikator» (vom BFS vergeben, gesetzlich geregelt) und gehört zur Klasse **CH_ID**. Entität in der Policy: `CH_UID` (analog `CH_AHV`).

| Option | Klasse / Aktion | Vorteil | Nachteil |
|---|---|---|---|
| O1 | CH_ID / **BLOCK** | spezifikationstreu; schützt Einzelunternehmen (natürliche Personen); Veröffentlichung nur mit Einwilligung (Q4) | hohe Sperrquote bei Treuhand- und Buchhaltungsanfragen, in denen UIDs von Firmen häufig vorkommen |
| O2 | CH_ID-Untertyp / **PSEUDONYMIZE** (`[CH_UID_1]`) | Bezug zwischen Firmen im Text bleibt erhalten; Anbieter sieht keine Nummer | weicht vom CH_ID-Default ab; Platzhalter verrät, dass eine UID vorkam |
| O3 | CH_ID-Untertyp / **REDACT** | einfach; keine Nummer beim Anbieter | Bezug geht verloren; kaum Vorteil gegenüber O2 |
| O4 | **ALLOW** wegen öffentlichem Register | keine Reibung | Register ist nur mit Einwilligung öffentlich; UID verknüpft Personendaten bei Einzelunternehmen; nicht empfohlen |

**Empfehlung:**

1. Default **BLOCK** als CH_ID (O1), spezifikationstreu, für D1 und MVP.
2. **Änderungsvorschlag ÄV-UID-1:** Eigene Entität `CH_UID` innerhalb CH_ID mit Plattform-Minimum **PSEUDONYMIZE** (O2), damit ein Mandant per Policy-Version mit Vier-Augen-Prinzip von BLOCK auf PSEUDONYMIZE lockern kann. Begründung: Firmen-UIDs sind in KMU-Anwendungsfällen häufig und oft für die Aufgabe nötig; PSEUDONYMIZE hält die Nummer trotzdem vom Anbieter fern. Entscheidung durch den Auftraggeber (OP-2).
3. `CH_UID_INVALID` erhält dieselbe Aktion wie `CH_UID` (Master v0.2 §03: «Ungültige, aber ähnlich aussehende Werte nicht automatisch freigeben»), mit eigener, tieferer Konfidenz.

Policy-Ausschnitt (illustrativ, Format nach Master v0.2 §03):

```yaml
rules:
  - {entity: CH_UID, action: block, threshold: 0.35}          # Annahme A2, Default O1
  - {entity: CH_UID_INVALID, action: block, threshold: 0.35}  # gleiche Aktion, tiefere Konfidenz
```

Hinweis D1: Die UID steht nicht in der Erkennungsliste des Demo-Schnitts D1 (Charter §13). Der Baustein ist für die Zeit nach D1 vorbereitet; eine frühere Aufnahme entscheidet der Product Owner.

## 9. Überlappung mit anderen Bausteinen

| Fall | Verhalten |
|---|---|
| `CHE-… MWST` | Dieses Paket liefert den Kern; `mwst-nummer` den längeren Span. Auflösung nach Master v0.2 §03: stärkste Aktion, dann längster Span. |
| `CHE-… HR` | wie oben mit dem Paket Handelsregister-Nummer |
| Firmenname davor | Name ist Aufgabe von `names/organisation-legal-form`; getrennte Spans |
| Kontextwort und Präfix (`UID: CHE-…`) | ein Treffer aus Regel P; Regel K verwirft den überlappenden Treffer |

## 10. Bekannte Grenzen

1. Präfix mit Trennzeichen zwischen den Buchstaben (`C H E 123…`, `C.H.E.`) wird nicht erkannt; ebenso ausgeschriebene Ziffern («eins zwei drei») und Homoglyphen im Präfix (kyrillisches «С», «Е»). Abhilfe: Konfusionstabelle im Paket `evasion` (OP-4).
2. Mehr als 3 Trennzeichen zwischen zwei Ziffern führen zu keinem Treffer (bewusste Grenze für lineare Laufzeit).
3. Regel K findet Kontextwörter nur in höchstens 16 Zeichen Abstand und nicht über einen Zeilenumbruch.
4. Ohne Präfix und ohne Kontextwort wird keine UID erkannt (R3, R7); der lokale Klassifizierer kann ergänzen, aber keinen Regeltreffer aufheben.
5. Die Erkennung prüft nicht, ob eine Nummer vergeben ist (keine Registerabfrage; keine Daten an externe Dienste, Master v0.2 §03).
6. NFKC wird je Codepunkt angewendet; Kombinationsfolgen über mehrere Codepunkte werden nicht zusammengefasst. Für Ziffern und das Präfix ohne Einfluss.
7. Präfix ADM wird nicht erkannt (A3).
8. In Base64 oder anderen Kodierungen versteckte UIDs werden nur über die allgemeine Verschleierungsprüfung (Master v0.2 §03) behandelt.

## 11. Testvektoren und Referenzprüfer

Vektordatei: `tests/fixtures/recognizers/ch/uid-nummer.jsonl`, 43 Zeilen, Charter-Format (`id`, `text`, `expect` mit `type`/`start`/`end` als Unicode-Codepoints, halboffen; `tags`; `note`).

| Gruppe | IDs | Anzahl |
|---|---|---|
| Positiv (DE/FR/IT/EN, Schreibvarianten F1 bis F6, Mehrfachtreffer) | `pos-01` bis `pos-12` | 12 |
| Negativ (CHF, ISO-Code, Bestellnummer, Länge, Wortgrenze, Kontext mit falscher Prüfziffer, ADM, BUR) | `neg-01` bis `neg-09` | 9 |
| Grenzfälle (falsche Prüfziffer, zwei Fälle Rest 10, Rest 0, Nullnummer, Fortsetzung, Klammern) | `edge-01` bis `edge-08` | 8 |
| Umgehung (NBSP, NNBSP, Zero-Width, weiches Trennzeichen, Vollbreite, Zeilenumbruch LF/CRLF, Apostroph, Halbgeviertstrich, Einzelziffern, arabisch-indische Ziffern, Schrägstrich) | `evas-01` bis `evas-14` | 14 |

Pflichtvarianten: `CHE-123.456.789` (`edge-01`, falsche Prüfziffer), `CHE123456788` (`pos-05`), `CHE 123 456 788` (`pos-06`), Kleinschreibung (`pos-07`), Rest 10 (`edge-02`, `edge-03`).

Synthetische Daten (Charter §11): Alle Nummern sind aus Musterziffernfolgen gebildet (`12345678`, `11111111`, `99999999` usw.) und mit der Prüfziffer ergänzt. Ob eine solche Nummer zufällig im Register vergeben ist, wurde bewusst nicht abgefragt (keine Daten an externe Dienste); Firmennamen sind erfunden («Muster Treuhand GmbH», «Exemple SA», «Esempio SA»).

Offsets wurden aus den Textsegmenten berechnet, nicht aus dem Erkenner. Der Referenzprüfer `spikes/recognizers/ch/uid-nummer/reference.py` (nur Standardbibliothek) liest die Vektordatei relativ zum eigenen Speicherort, vergleicht Typ, Start und Ende jedes Treffers, rechnet die Beispiele aus Abschnitt 3 im Selbsttest nach und misst sieben gegnerische Texte mit je mindestens 100'000 Zeichen gegen die Grenze von 2 Sekunden.

Ausführung (Python 3.13.18, 15.12.2026):

```text
$ python3 /home/user/ai-gateway-privacy-filter/spikes/recognizers/ch/uid-nummer/reference.py; echo "exit=$?"
vectors: 43, failures: 0
  adversarial che-dash         len= 120000 time=0.040s
  adversarial che-digits8      len= 120000 time=0.032s
  adversarial context-pad      len= 114000 time=0.030s
  adversarial context-digits8  len= 112000 time=0.029s
  adversarial dots-digits      len= 120000 time=0.025s
  adversarial sep-runs         len= 124000 time=0.032s
  adversarial zw-mix           len= 132000 time=0.017s
OK: all vectors, self-tests and adversarial timing passed
exit=0
```

Gegenprobe: Eine Kopie der Vektordatei mit absichtlich falschem Endoffset in `pos-01` führt zu `FAIL uid-nummer-pos-01 … want [('CH_UID', 15, 31)], got [('CH_UID', 15, 30)]` und `exit=1`.

## 12. Annahmen

| ID | Annahme |
|---|---|
| A1 | Das Prüfziffernverfahren aus eCH-0097 V5.1 (abgelöst) gilt unverändert für alle vergebenen UIDs. |
| A2 | Die UID gehört zur Klasse CH_ID («andere behördliche Identifikatoren»), Entität `CH_UID`. |
| A3 | Das Präfix ADM (Administrativeinheiten) identifiziert keine natürlichen Personen und wird hier nicht erkannt. |
| A4 | Konfidenz-Startwerte 0.95 / 0.85 / 0.60; Festlegung erst nach Benchmark. |
| A5 | Rechnerisch gültige Musternummern (z. B. `CHE-000.000.000`) werden wie echte UIDs behandelt. |

## 13. Quellen

| ID | Quelle | URL | Abruf |
|---|---|---|---|
| Q1 | Verordnung über die Unternehmens-Identifikationsnummer (UIDV), SR 431.031, Stand 1. September 2023, Art. 1, 2, 5, 6, 8 | https://www.lexfind.ch/tolv/232037/de | 14.12.2026 |
| Q2 | eCH-0097 Datenstandard Unternehmensidentifikation, V5.1, Status «Abgelöst», Abschnitte 2.4.1, 2.4.2 | https://www.ech.ch/sites/default/files/dosvers/hauptdokument/STAN_d_REP_2020-11-26_eCH-0097_V5.1_Datenstandard%20Unternehmensidentifikation.pdf | 14.12.2026 |
| Q3 | BFS, Unternehmensidentifikation (UID): Format `CHE-123.456.789`, öffentliche Abfrage | https://www.bfs.admin.ch/de/unternehmensidentifikation-uid | 14.12.2026 |
| Q4 | UIDG, SR 431.03, Art. 11 (zweisprachige, nicht amtliche Wiedergabe; massgebend ist die Fassung der Bundeskanzlei) | https://www.droit-bilingue.ch/de-en/4/43/431.03-11-18.html | 14.12.2026 |
| Q5 | eCH-0097 V5.2.0, französische Fassung, Status «Annulé»: «numéro d'identification des entreprises (IDE)» | https://ech.ch/sites/default/files/imce/eCH-Dossier/eCH-Dossier_PDF_Publikationen/Hauptdokument/STAND_f_NUL_2021-07-02_eCH-0097_V5.2.0_Norme%20concernant%20les%20donne%20es%20Identification%20des%20entreprises.pdf | 14.12.2026 |
| Q6 | BFS, italienische Seite «numero d'identificazione delle imprese (IDI)» (nur Suchergebnis, Seite nicht abgerufen) | https://www.bfs.admin.ch/it/numero-identificazione-imprese-idi | 14.12.2026 |
| Q7 | eCH-0098 Datenstandard Unternehmensdaten V6.0.0 (Nachfolger; enthält kein Prüfziffernverfahren) | https://www.ech.ch/sites/default/files/imce/eCH-Dossier/eCH-Dossier_PDF_Publikationen/Hauptdokument/STAN_d_REP_2023-12-12_eCH-0098_V6.0.0_Datenstandard%20Unternehmensdaten.pdf | 14.12.2026 |

UNVERIFIZIERT (Modellwissen): die englische Bezeichnung «business identification number» als verbreitete Variante; die Häufigkeit von UIDs in Treuhand-Anfragen (Begründung zu O2).

## 14. Auswirkungen auf das Backlog

- Ticket im Epic Erkennung (Regeln): Regel P und K für `CH_UID`/`CH_UID_INVALID` mit dieser Vektordatei als Abnahmetest; nach D1.
- Policy-Schema: Entitäten `CH_UID`, `CH_UID_INVALID`; bei Annahme von ÄV-UID-1 ein Plattform-Minimum je Entität statt je Klasse.
- Überlappungstest mit `mwst-nummer` und Handelsregister-Nummer in der Integrationssuite.

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Prüfziffernverfahren nur in abgelöstem eCH-Standard belegt | (a) beim BFS schriftlich bestätigen lassen; (b) Stand belassen | (a) vor Pilot |
| OP-2 | Default-Aktion für `CH_UID` | O1 BLOCK; O2 PSEUDONYMIZE als lockerbares Minimum (ÄV-UID-1) | O1 als Default, ÄV-UID-1 entscheiden |
| OP-3 | Präfix ADM | (a) nicht erkennen; (b) als eigener Typ mit milder Aktion | (a) bis Bedarf belegt |
| OP-4 | Homoglyphen und getrennte Präfixbuchstaben | (a) im Paket `evasion` lösen; (b) hier eigene Tabelle | (a) |
| OP-5 | Aufnahme in D1 | (a) nach D1; (b) in D1 | (a), D1-Liste nennt die UID nicht |
