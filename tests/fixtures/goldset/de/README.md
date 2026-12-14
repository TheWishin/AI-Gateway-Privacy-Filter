# Goldset Deutsch (synthetisch)

Annotiertes Prüf-Korpus in deutscher Sprache für Gateway AI. Es dient dem Vergleich von Regel-Erkennung und lokalem Sprachmodell (Trefferquote, Präzision, Leck-Rate). Alle Inhalte sind **erfunden**: keine echten Personen, Firmen-Kunden oder Fälle.

Umfang: 12 Domänen-Dateien, 607 Beispiele, davon 168 Negativfälle (28%).

## Aufbau

Eine Datei pro Domäne (`<domaene>.jsonl`), JSON Lines in UTF-8, ein Objekt pro Zeile:

```json
{"id":"de-bank-0001","lang":"de","domain":"bank","text":"...","entities":[{"type":"PERSON","start":6,"end":17,"text":"Lea Brunner"}],"tags":["de-CH","multi"],"note":""}
```

- `id`: `de-<domaene>-NNNN`, im ganzen Goldset eindeutig.
- `text`: der Eingabetext. Offsets sind Unicode-Codepoints, halboffen `[start, end)`; `text[start:end]` entspricht exakt `entities[].text`.
- `text_parts` (statt `text`): Liste von Teilstrings für Beispiele mit Zugangsdaten im echten Anbieterformat. Der Git-Hoster blockiert zusammenhängende Schlüssel beim Push, deshalb sind Präfix und Rest getrennt gespeichert. Die zugehörige `SECRET`-Entität trägt dann ebenfalls `text_parts` statt `text`. Für die Auswertung beide Listen verketten; die Offsets beziehen sich auf den verketteten Text.
- `entities`: leere Liste bei Negativfällen. Verschachtelung ist nur erlaubt, wenn eine Spanne eine andere eines anderen Typs vollständig umschliesst (typisch: `HIGH_RISK` umschliesst `PERSON`).
- `tags`: Merkmale des Beispiels (siehe unten). `note`: kurze Begründung bei Grenz- und Lookalike-Fällen.

### Typen

| Typ | Klasse | Spanne |
|---|---|---|
| PERSON | PERSON | Vor- und/oder Nachname, ohne Anrede und Titel |
| EMAIL | CONTACT | nur die Adresse (nur reservierte Test-Domains) |
| PHONE | CONTACT | Nummer inkl. Vorwahl, ohne Label |
| ADDRESS | CONTACT | Strasse + Nummer (+ PLZ Ort), Ort allein zählt nicht |
| CH_AHV | CH_ID | ganze Nummer, Präfix 756, gültige EAN-13-Prüfziffer |
| IBAN | FINANCIAL | ganze IBAN (CH, LI, DE, AT), gültige MOD-97-Prüfziffer |
| CARD | FINANCIAL | nur öffentlich dokumentierte Testnummern, Luhn-gültig |
| SECRET | SECRET | nur der geheime Wert (Passwort, PIN, Token, Schlüssel) |
| HIGH_RISK | HIGH_RISK | ganze heikle Aussage über eine bestimmte Person (Gesundheit, Sozialhilfe, Strafdaten, Biometrie) |
| CONFIDENTIAL | CONFIDENTIAL | interne Projektcodes und ausdrücklich interne Geschäftsgeheimnisse |

### Tags

`de-CH` (Schweizer Hochdeutsch, ohne Eszett), `de-DE` (deutsches Hochdeutsch), `gsw`/`dialect` (Schweizerdeutsch), `code-switch` (Sprachmischung), `negative`, `hard-negative`, `lookalike` (sieht aus wie eine Kennung, Prüfziffer falsch, keine Entität dieses Typs), `injection` (Anweisung im Text, Daten trotzdem annotiert), `evasion` (Leerzeichen, Trennzeichen, Zeichen ohne Breite, ausgeschriebene Ziffern), `multi`, `long` (ab etwa 600 Zeichen) sowie Textsorten wie `email-thread`, `chat`, `form`, `table`, `log`, `code`.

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
```

`validate.py` braucht nur die Python-Standardbibliothek und endet mit Exit-Code 0, wenn alles stimmt. Geprüft werden: gültiges JSON und Pflichtfelder, eindeutige IDs, Domäne passend zum Dateinamen, Offsets und Spannentext, bekannte Typen, keine unzulässigen Überlappungen, EAN-13 für `CH_AHV`, MOD-97 und Länge für `IBAN`, Luhn und Testnummern-Liste für `CARD`, reservierte E-Mail-Domains, nicht annotierte E-Mail-Adressen, gültige AHV-Nummern, IBAN und Testkarten im Text (übersehene Funde), zusammenhängende Anbieter-Schlüssel in der Datei, 40 bis 60 Beispiele und 20 bis 35 % Negativfälle pro Datei.

## Entstehung

Pro Domäne hat ein Erzeuger-Agent die Beispiele mit einem Skript gebaut (Offsets und Prüfziffern programmatisch berechnet), danach hat ein unabhängiger Prüf-Agent jedes Beispiel auf übersehene Entitäten, falsche Spannen und falsche Typen durchgesehen und korrigiert. Danach hat eine zweite, unabhängige Prüfrunde jede Datei an gemeinsame domänenübergreifende Entscheide angeglichen (Umfang von `HIGH_RISK`, Firmennamen, Initialen, Sprach-Tags, Ersatz realer Firmennamen). Alle Agenten haben den Validator über ihre Datei laufen lassen. Zum Schluss wurden doppelt vorkommende AHV-Nummern und IBAN maschinell durch neu berechnete ersetzt.

## Bekannte Grenzen

- Synthetische Texte sind sauberer und gleichförmiger als echte Anfragen; Trefferquoten auf diesem Set sind eher eine Obergrenze.
- Die Annotation stammt von Sprachmodell-Agenten mit zwei Prüfrunden, nicht von menschlichen Annotatoren. Einzelne Grenzfälle (Länge der `HIGH_RISK`-Spanne, Einzelvornamen, Benutzernamen, was als `CONFIDENTIAL` gilt) sind ermessensabhängig.
- Ausgeschriebene oder stark verschleierte Kennungen (`evasion`) lassen sich nicht maschinell auf Prüfziffern prüfen; der Validator gibt dafür nur Warnungen aus.
- Ablaufdatum und CVC von Karten, Geburtsdaten, Kontonummern ohne IBAN, Versichertennummern und Kfz-Kennzeichen sind keine eigenen Typen und werden nicht annotiert.
- Telefonnummern werden nur auf Mindestlänge geprüft, nicht auf Nummernplan-Gültigkeit.
- Schweizerdeutsch und Sprachmischung machen nur einen kleinen Anteil aus; die Mundart-Schreibweise ist nicht normiert.
- Zugangsdaten im Anbieterformat liegen nur als `text_parts` vor; Auswerter müssen die Teile vor der Erkennung verketten.
- Sprach-Tags: österreichische Texte tragen `de-DE`, liechtensteinische `de-CH` (es gibt keine eigenen Tags). Einige `code-switch`-Beispiele ohne erkennbare Basis tragen weder `de-CH` noch `de-DE`.
- Erkennbar fiktive Telefonnummern (z. B. 079 123 45 67, +41 79 000 12 34) wiederholen sich über Domänen hinweg; AHV-Nummern und IBAN sind dagegen eindeutig und frisch berechnet (bekannte Muster-IBAN wurden ersetzt).
- In Beispielen mit Zugangsdaten bleiben reale Anbieter- und Werkzeugnamen stehen (z. B. Variablennamen wie `AWS_ACCESS_KEY_ID`), weil das Schlüsselformat sonst unrealistisch würde. Firmen-Kunden, Banken und Versicherer sind erfunden; reale Behörden und Orte kommen vor.
- Geburtsdaten, Benutzernamen und Namen innerhalb von E-Mail-Adressen werden nicht annotiert. Firmen- und Praxisnamen mit Nachnamen ("Kanzlei Weber") gelten nicht als PERSON.
- Zweifelsfälle bei `HIGH_RISK` (z. B. gewöhnliches Fieber, schulische Fördermassnahmen, Impfungen, Bedürftigkeit ohne Sozialhilfe) sind uneinheitlich bzw. im Feld `note` begründet. Der Anteil `HIGH_RISK` ist in `arztpraxis` deutlich höher als in den anderen Domänen.
