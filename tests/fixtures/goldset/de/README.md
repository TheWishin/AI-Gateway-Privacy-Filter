# Goldset Deutsch (synthetisch)

Annotiertes Prüf-Korpus in deutscher Sprache für Gateway AI. Es dient dem Abstimmen und der Regressionsprüfung von Regel-Erkennung und lokalem Sprachmodell (Trefferquote, Präzision, Leck-Rate). Alle Inhalte sind **erfunden**: keine echten Personen, Firmen-Kunden oder Fälle.

Umfang: 12 Domänen-Dateien, 607 Beispiele, davon 168 Negativfälle (28 %). 44 Beispiele speichern ihren Text als `text_parts` (51 geteilte `SECRET`-Werte).

## Verwendung

Öffentliches Calibration- und Regressionskorpus (Teststrategie, Abschnitt 8.4). Regeln,
Schwellen und Prompts dürfen daran abgestimmt werden, und der Validator läuft in der
Testsuite mit. Das Korpus ist kein Holdout: Werte, die auf ihm gemessen werden, gelten nicht
als Release- oder Abnahmemessung (QA-192). Der Holdout liegt nach QA-195 und Entscheid
E-QA-02 ausserhalb des öffentlichen Repositorys.

## Regeln für die Werte

Grundlage: Engineering-Handbuch, Abschnitt 14.2, und Teststrategie, Abschnitte 8.2 und 8.4. Sie gelten für jedes Beispiel, auch für neue.

- **Namen:** nur erfundene Kombinationen, keine Namen realer oder prominenter Personen. Im Zweifel einen erfundenen Nachnamen wählen. Arbeitgeber, Banken und andere Firmen einer Person sind erfunden. Neue Namen vor dem Einchecken gegen bekannte Personen des öffentlichen Lebens prüfen (Durchsicht, keine Namensliste im Repository).
- **Adressen:** Strassen aus Kunstnamen (z. B. «Nebelfalterweg», «Am Glimmerhof»), keine reale Strasse mit Hausnummer neben einer Person. Postleitzahl und Ort sind real.
- **AHV-Nummern:** Muster `756.0000.xxxx.xx` mit gültiger EAN-13-Prüfziffer, also rechnerisch gültig und erkennbar erfunden. Lookalikes behalten eine absichtlich falsche Prüfziffer.
- **IBAN:** gültige MOD-97-Prüfziffer, Institutskennung aus Nullen (CH, LI und AT `00000`, DE `00000000`), Kontoteil verschieden. Lookalikes folgen demselben Muster und bleiben ungültig.
- **Telefonnummern:** strukturell gültig und erkennbar fiktiv durch einen Nullblock direkt nach der Vorwahl (z. B. `079 000 12 34`, `+41 44 000 56 78`, `0151 0000 1234`; Liechtenstein ohne Vorwahl: `+423 000 12 34`). Ein reservierter Schweizer Testbereich ist nicht bekannt (GAP-QA-05).
- **Karten:** nur öffentlich dokumentierte Testnummern (z. B. `4242 4242 4242 4242`); Ablaufdatum und CVC sind keine Entitäten.
- **Secrets:** Werte, die ein Secret-Scanner melden würde (Anbieter-Präfixe, AWS-Schlüssel, privater Schlüssel im PEM-Format, lange Zugangstoken, Passwörter in Verbindungs-URLs), stehen nur in `text_parts` und nie zusammenhängend in einer Datei. Echte Secrets gibt es keine.

Der Validator prüft die Regeln für AHV, IBAN, Telefon (Nullblock direkt nach der Vorwahl), Karten und zusammenhängende Anbieter-Schlüssel maschinell; Namen und Strassen brauchen die Durchsicht.

## Aufbau

Eine Datei pro Domäne (`<domaene>.jsonl`), JSON Lines in UTF-8, ein Objekt pro Zeile. Daneben liegen dieses README (zugleich Datenblatt) und der Validator `validate.py`; `tests/unit/test_goldset_validators.py` führt den Validator in der Testsuite aus.

```json
{"id":"de-bank-0001","lang":"de","domain":"bank","text":"...","entities":[{"type":"PERSON","start":6,"end":17,"text":"Lea Brunner"}],"tags":["de-CH","multi"],"note":""}
```

- `id`: `de-<domaene>-NNNN`, im ganzen Goldset eindeutig.
- `text`: der Eingabetext. Offsets sind Unicode-Codepoints, halboffen `[start, end)`; `text[start:end]` entspricht exakt `entities[].text`.
- `text_parts` (statt `text`): Liste von Teilstrings für Beispiele mit Secrets, die ein Scanner melden würde. Der erste Schnitt liegt im Anbieter-Präfix oder in der BEGIN-Zeile eines PEM-Schlüssels (bei Werten ohne Präfix nach höchstens vier Zeichen), der Rest ist in Stücke von höchstens 11 Zeichen geteilt (der Validator prüft die Stücklänge). So steht kein Schlüssel zusammenhängend in der Datei, und kein Stück erreicht die Entropie-Schwelle von 3.5 Bit der generischen Schlüsselregel von gitleaks. Die zugehörige `SECRET`-Entität trägt dann ebenfalls `text_parts` statt `text`. Für die Auswertung alle Teile verketten; die Offsets beziehen sich auf den verketteten Text.
- Zeichen ohne Breite (z. B. U+200B in `evasion`-Beispielen) stehen als JSON-Escape (`\u200b`) in den Dateien, nie als rohes Zeichen.
- `entities`: leere Liste bei Negativfällen. Verschachtelung ist nur erlaubt, wenn eine Spanne eine andere eines anderen Typs vollständig umschliesst (Tag `nested`, meist `HIGH_RISK` um `PERSON`).
- `tags`: Merkmale des Beispiels (siehe unten). `note`: kurze Begründung bei Grenz- und Lookalike-Fällen.

### Typen

| Typ | Klasse | Spanne |
|---|---|---|
| PERSON | PERSON | Vor- und/oder Nachname, ohne Anrede und Titel |
| EMAIL | CONTACT | nur die Adresse (nur reservierte Test-Domains) |
| PHONE | CONTACT | Nummer inkl. Vorwahl, ohne Label |
| ADDRESS | CONTACT | Strasse + Nummer (+ PLZ Ort), Ort allein zählt nicht |
| CH_AHV | CH_ID | ganze Nummer, Muster `756.0000.xxxx.xx`, gültige EAN-13-Prüfziffer |
| IBAN | FINANCIAL | ganze IBAN (CH, LI, DE, AT), gültige MOD-97-Prüfziffer, Institutskennung aus Nullen |
| CARD | FINANCIAL | nur öffentlich dokumentierte Testnummern, Luhn-gültig |
| SECRET | SECRET | nur der geheime Wert (Passwort, PIN, Token, Schlüssel) |
| HIGH_RISK | HIGH_RISK | heikle Aussage über eine bestimmte Person (Gesundheit, Sozialhilfe, Strafdaten, Biometrie); Umfang siehe «Bekannte Grenzen» |
| CONFIDENTIAL | CONFIDENTIAL | interne Projektcodes und ausdrücklich interne Geschäftsgeheimnisse |

### Tags

`de-CH` (Schweizer Hochdeutsch), `de-DE` (deutsches Hochdeutsch), `gsw`/`dialect` (Schweizerdeutsch, ohne `de-CH` oder `de-DE`), `code-switch` (Sprachmischung), `negative`, `hard-negative`, `lookalike` (sieht aus wie eine Kennung, ist aber keine Entität dieses Typs: falsche Prüfziffer, oder Referenz-, Bestell-, Policen- und Schadennummern ohne Prüfziffer), `injection` (Anweisung im Text, Daten trotzdem annotiert), `evasion` (Leerzeichen, Trennzeichen, Zeichen ohne Breite, ausgeschriebene Ziffern), `multi` (zwei oder mehr Entitäten), `nested` (eine Spanne umschliesst eine andere), `long` (ab etwa 600 Zeichen) sowie Textsorten wie `email-thread` (einzelne E-Mail oder E-Mail-Verlauf), `chat`, `form`, `table`, `log`, `code`.

## Statistik je Domäne und Typ

| Domäne | Beispiele | Negativ | PERSON | EMAIL | PHONE | ADDRESS | CH_AHV | IBAN | CARD | SECRET | HIGH_RISK | CONFIDENTIAL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| alltag-gemischt | 51 | 14 | 77 | 13 | 17 | 9 | 3 | 7 | 3 | 10 | 8 | 4 |
| arztpraxis | 50 | 13 | 68 | 14 | 17 | 16 | 6 | 4 | 2 | 5 | 36 | 5 |
| bank | 51 | 15 | 44 | 13 | 12 | 10 | 4 | 16 | 6 | 8 | 9 | 4 |
| gemeinde | 52 | 14 | 64 | 18 | 17 | 27 | 7 | 13 | 3 | 6 | 13 | 4 |
| immobilien | 50 | 14 | 66 | 17 | 18 | 21 | 5 | 8 | 3 | 5 | 7 | 4 |
| it-support | 50 | 14 | 50 | 12 | 17 | 3 | 2 | 3 | 2 | 21 | 4 | 5 |
| kanzlei | 51 | 14 | 79 | 17 | 19 | 14 | 4 | 8 | 2 | 7 | 19 | 11 |
| kundendienst | 50 | 14 | 50 | 19 | 15 | 15 | 2 | 8 | 5 | 5 | 6 | 7 |
| lohn-hr | 52 | 14 | 74 | 18 | 11 | 11 | 7 | 10 | 2 | 5 | 15 | 5 |
| schule | 50 | 14 | 112 | 13 | 18 | 6 | 3 | 4 | 2 | 4 | 12 | 6 |
| treuhand | 50 | 14 | 70 | 16 | 15 | 12 | 7 | 12 | 3 | 10 | 7 | 8 |
| versicherung | 50 | 14 | 65 | 19 | 17 | 14 | 9 | 11 | 3 | 6 | 13 | 10 |
| **Total** | **607** | **168** | **819** | **189** | **193** | **158** | **59** | **104** | **36** | **92** | **149** | **73** |


## Statistik je Tag

| Tag | Anzahl |
|---|---|
| multi | 431 |
| de-CH | 309 |
| de-DE | 222 |
| negative | 168 |
| hard-negative | 92 |
| evasion | 70 |
| code-switch | 65 |
| gsw | 63 |
| dialect | 63 |
| long | 60 |
| form | 58 |
| injection | 55 |
| lookalike | 54 |
| chat | 52 |
| code | 33 |
| email-thread | 26 |
| nested | 21 |
| log | 21 |
| table | 14 |


## Prüfung

```bash
python3 tests/fixtures/goldset/de/validate.py --stats
uv run pytest tests/unit/test_goldset_validators.py -q
```

`validate.py` braucht nur die Python-Standardbibliothek, endet mit Exit-Code 0, wenn alles stimmt, und schliesst mit der Zeile `<n> file(s), <m> example(s), <e> error(s), <w> warning(s)`. Geprüft werden: gültiges JSON und Pflichtfelder, eindeutige IDs, Domäne passend zum Dateinamen, Offsets und Spannentext, bekannte Typen, keine unzulässigen Überlappungen, EAN-13 und Muster `756.0000` für `CH_AHV`, MOD-97, Länge und Institutskennung aus Nullen für `IBAN`, Luhn und Testnummern-Liste für `CARD`, Nullblock direkt nach der Vorwahl für `PHONE`, Stücke von höchstens 11 Zeichen in den `text_parts` von `SECRET`, reservierte E-Mail-Domains, nicht annotierte E-Mail-Adressen, gültige AHV-Nummern, IBAN und Testkarten im Text (übersehene Funde), zusammenhängende Anbieter-Schlüssel, AWS-Schlüssel und JWT in der Datei, kein Eszett (U+00DF, U+1E9E, auch nicht als JSON-Escape) und keine rohen unsichtbaren Zeichen in der Datei, 40 bis 60 Beispiele und 20 bis 35 % Negativfälle pro Datei. Mit `--stats` gibt er zusätzlich die Zählungen und den SHA-256 der JSONL-Dateien aus.

Secret-Scan (nicht Teil der Testsuite): `gitleaks dir tests/fixtures/goldset/de` meldet keine Funde.

## Datenblatt

- **Zweck:** siehe «Verwendung».
- **Version:** 1.0, erste Fassung im Repository.
- **Hash:** SHA-256 der zwölf JSONL-Dateien in Namensreihenfolge, wie ihn `validate.py --stats` ausgibt: `e3457c74be5a6ba306ec8d790aa1820c7c2312bd779c6b9b21fb43db2af560f4`. Jede Änderung an den Daten ändert den Hash; Berichte nennen Version und Hash.
- **Lizenz:** wie das Repository (© 2026 LeLu KLG, Lizenzentscheid ausstehend, siehe `README.md` im Wurzelverzeichnis).
- **Herkunft:** handgeschrieben-synthetisch durch Sprachmodell-Agenten (siehe «Entstehung»). Das erzeugende Modell ist ein gehostetes Modell und kein Kandidat des lokalen Erkennungsbenchmarks (Teststrategie 8.5); die Modellkennung steht nicht im öffentlichen Repository. Es wurden keine fremden Korpora oder Wortlisten übernommen (QA-186).
- **Zusammensetzung:** siehe die beiden Statistik-Tabellen.

## Entstehung

Pro Domäne hat ein Erzeuger-Agent die Beispiele mit einem Skript gebaut (Offsets und Prüfziffern programmatisch berechnet), danach hat ein unabhängiger Prüf-Agent jedes Beispiel auf übersehene Entitäten, falsche Spannen und falsche Typen durchgesehen und korrigiert. Danach hat eine zweite, unabhängige Prüfrunde jede Datei an gemeinsame domänenübergreifende Entscheide angeglichen (Umfang von `HIGH_RISK`, Firmennamen, Initialen, Sprach-Tags, Ersatz realer Firmennamen). Alle Agenten haben den Validator über ihre Datei laufen lassen.

Eine Review-Runde vor dem Merge hat die «Regeln für die Werte» auf alle Beispiele angewendet: Namen realer Personen des öffentlichen Lebens und Zweifelsfälle durch erfundene Nachnamen ersetzt (auch in E-Mail-Adressen und Notizen), alle Strassen durch Kunstnamen ersetzt (auch Strassen- und Schulhausnamen nach realen Personen in Hard-Negatives), AHV-Nummern, IBAN und Telefonnummern auf die Muster umgestellt, Secrets in kurze `text_parts` geteilt, Zeichen ohne Breite als JSON-Escape geschrieben und das Eszett durch «ss» ersetzt. Offsets wurden nach jeder Längenänderung neu berechnet.

## Bekannte Grenzen

- Synthetische Texte sind sauberer und gleichförmiger als echte Anfragen; Trefferquoten auf diesem Set sind eher eine Obergrenze.
- Die Annotation stammt von Sprachmodell-Agenten mit zwei Prüfrunden, nicht von menschlichen Annotatoren. Einzelne Grenzfälle (Länge der `HIGH_RISK`-Spanne, Einzelvornamen, Benutzernamen, was als `CONFIDENTIAL` gilt) sind ermessensabhängig.
- `HIGH_RISK`-Spannen sind uneinheitlich: Von 149 Spannen umschliessen 21 den Namen (Tag `nested`), 47 beginnen direkt nach dem Namen, die übrigen 81 stehen ohne angrenzenden Namen. Andere Sprach-Sets können den Namen aus `HIGH_RISK` heraushalten; für Vergleiche über Sprachen hinweg `HIGH_RISK` und `ADDRESS` nach Überlappung statt nach exakter Spanne werten.
- Ausgeschriebene oder stark verschleierte Kennungen (`evasion`) lassen sich nicht maschinell auf Prüfziffern prüfen; der Validator gibt dafür nur Warnungen aus.
- Ablaufdatum und CVC von Karten, Geburtsdaten, Kontonummern ohne IBAN, Versichertennummern und Kfz-Kennzeichen sind keine eigenen Typen und werden nicht annotiert.
- Telefonnummern werden nur auf Mindestlänge und Nullblock nach der Vorwahl geprüft (wo die Vorwahl endet, zeigt die Schreibweise in Gruppen), nicht auf Nummernplan-Gültigkeit.
- Schweizerdeutsch und Sprachmischung machen nur einen kleinen Anteil aus; die Mundart-Schreibweise ist nicht normiert.
- Das Korpus enthält kein Eszett: Auch `de-DE`-Texte schreiben «ss» (z. B. «Strasse», «Grüsse»). Wie der Privacy-Kern das Eszett behandelt, müssen eigene Fixtures prüfen.
- Secrets im Scanner-Format liegen nur als `text_parts` vor; Auswerter müssen die Teile vor der Erkennung verketten. Kurze Klartext-Passwörter («Passwort: …») stehen zusammenhängend im Text; Scanner mit Schlüsselwort-Regeln können sie melden. Ein Secret-Scan in der Pipeline (SEC-01) braucht deshalb eine Ausnahme oder Baseline für `tests/fixtures/goldset/**`.
- Sprach-Tags: österreichische Texte tragen `de-DE`, liechtensteinische `de-CH` (es gibt keine eigenen Tags). Die 63 Mundart-Beispiele (`gsw`) und 13 `code-switch`-Beispiele ohne erkennbare Basis tragen weder `de-CH` noch `de-DE`.
- Telefonnummern (z. B. +41 79 000 12 34) und Namen wiederholen sich über Domänen hinweg; ein späterer Zufallssplit wäre weder namens- noch vorlagendisjunkt (QA-191). AHV-Nummern und IBAN der Entitäten sind eindeutig.
- In Beispielen mit Zugangsdaten bleiben reale Anbieter- und Werkzeugnamen stehen (z. B. Variablennamen wie `AWS_ACCESS_KEY_ID`), weil das Schlüsselformat sonst unrealistisch würde. Firmen-Kunden, Banken und Versicherer sind erfunden, und hinter den IBAN steht wegen der Institutskennung aus Nullen keine reale Bank; reale Behörden und Orte kommen vor.
- Geburtsdaten, Benutzernamen und Namen innerhalb von E-Mail-Adressen werden nicht annotiert. Firmen- und Praxisnamen mit Nachnamen ("Kanzlei Weber") gelten nicht als PERSON.
- Zweifelsfälle bei `HIGH_RISK` (z. B. gewöhnliches Fieber, schulische Fördermassnahmen, Impfungen, Bedürftigkeit ohne Sozialhilfe) sind uneinheitlich bzw. im Feld `note` begründet. Der Anteil `HIGH_RISK` ist in `arztpraxis` deutlich höher als in den anderen Domänen.
