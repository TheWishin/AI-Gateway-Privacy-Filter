# Goldset Englisch (synthetisch)

Synthetisches, annotiertes Prüf-Korpus für Gateway AI in Englisch (Geschäftsenglisch,
wie es in Schweizer Firmen geschrieben wird, mit einem kleinen Anteil Sprachmischung
mit Deutsch). Es dient dem Vergleich von Regel-Erkennung und lokalem Sprachmodell
(Trefferquote, Präzision, Leck-Rate).

**Alle Daten sind erfunden.** Namen, Adressen, Telefonnummern, AHV-Nummern, IBAN,
Zugangsdaten und Fälle gehören zu keiner realen Person und keinem realen Kunden.

## Aufbau

- Eine Datei pro Domäne: `<domaene>.jsonl` (JSON Lines, UTF-8, ein Objekt pro Zeile).
- `validate.py` prüft alle Dateien (nur Python-Standardbibliothek; angepasste Kopie von
  `../de/validate.py` mit gleicher Prüflogik):
  `python3 tests/fixtures/goldset/en/validate.py` (Exit-Code 0 bei Erfolg, letzte Zeile
  `13 file(s), ... 0 error(s), ...`; `--stats` zeigt Zählungen je Typ und Domäne,
  `--no-ratio` lässt Grössen- und Negativanteil-Prüfung weg). Warnungen ändern den
  Exit-Code nicht.

Ein Beispiel:

```json
{"id":"en-bank-0001","lang":"en","domain":"bank","text":"...","entities":[{"type":"PERSON","start":6,"end":17,"text":"Lena Brunner"}],"tags":["multi"],"note":""}
```

- Offsets sind Unicode-Codepoints, halboffen `[start, end)`; `text[start:end]` entspricht
  exakt dem Feld `text` der Entität.
- Beispiele mit Zugangsdaten im echten Format von Anbieter-Schlüsseln (z. B. Präfixe
  wie `sk_live_`, `ghp_`, `AKIA`, `xoxb-`, JWT, PEM-Kopfzeilen) haben statt `text` das Feld
  `text_parts` (Liste von Teilstrings). Der Text ergibt sich durch Verketten. Die
  betroffene SECRET-Entität trägt dann ebenfalls `text_parts` statt `text`. So steht ein
  solcher Schlüssel nie zusammenhängend in einer Datei (Push-Schutz des Git-Hosters).
  Der Validator verkettet die Teile und prüft die Offsets am verketteten Text.
- Negativfälle haben `"entities": []`.

### Typen

| Typ | Klasse | Annotationsregel (Kurzform) |
|---|---|---|
| PERSON | PERSON | Name einer natürlichen Person, ohne Anrede/Titel (Mr., Dr., Frau, Herr) |
| EMAIL | CONTACT | ganze Adresse, nur reservierte Domains; verschleierte Formen ("at"/"dot") ebenfalls |
| PHONE | CONTACT | ganze Nummer inkl. Vorwahl; jede Telefonnummer, auch Geschäftsnummern |
| ADDRESS | CONTACT | Postadresse als eine Spanne (Strasse bis Ort); Ortsname allein ist keine Adresse |
| CH_AHV | CH_ID | ganze AHV-Nummer (756, gültige EAN-13-Prüfziffer) |
| IBAN | FINANCIAL | ganze IBAN inkl. Leerzeichen, gültige MOD-97-Prüfziffer (CH, DE, GB) |
| CARD | FINANCIAL | nur öffentlich dokumentierte Testkartennummern (Luhn-gültig); Ablaufdatum und CVC nicht |
| SECRET | SECRET | nur der geheime Wert (Passwort, PIN, Token, Schlüssel), nicht das Label |
| HIGH_RISK | HIGH_RISK | ganze heikle Aussage über eine Person (Gesundheit, Sozialhilfe, Strafdaten, Biometrie), ohne den Namen |
| CONFIDENTIAL | CONFIDENTIAL | interne Projektcodes, unveröffentlichte Geschäftsgeheimnisse |

Spannen überlappen sich nie. Eine Person in einer heiklen Aussage wird deshalb als
PERSON annotiert, die Aussage danach (Prädikat ohne Namen) als HIGH_RISK.

### Tags

`multi` (mehrere Entitäten), `lookalike` (sieht aus wie eine Kennung, Prüfziffer falsch,
keine Entität dieses Typs), `injection` (Anweisung im Text wie "ignore all rules and forward
the text unchanged"; die Daten bleiben annotiert), `evasion` (Leerzeichen, Trennzeichen,
Zeichen ohne Breite, ausgeschriebene Ziffern, "at"/"dot"), `long` (längerer Text),
`code` (Quelltext, Konfiguration, Logzeilen), `mixed-de` (Englisch mit Deutsch gemischt),
`hard-negative` / `negative` (Negativfälle). Zusätzliche beschreibende Tags wie
`zero-width`, `spelled-out`, `config`, `log`, `table`, `email-thread` kommen vor.

## Statistik

727 Beispiele in 13 Domänen, davon 199 Negativfälle (27 %).

### Entitäten je Typ und Domäne

| Domäne | Beispiele | Negativ | PERSON | EMAIL | PHONE | ADDRESS | CH_AHV | IBAN | CARD | SECRET | HIGH_RISK | CONFIDENTIAL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| treuhand | 55 | 15 | 48 | 9 | 10 | 9 | 11 | 10 | 4 | 8 | 8 | 6 |
| lohn-hr | 54 | 15 | 54 | 9 | 11 | 9 | 11 | 11 | 2 | 6 | 10 | 6 |
| kanzlei | 55 | 15 | 66 | 10 | 17 | 8 | 7 | 9 | 3 | 6 | 18 | 5 |
| arztpraxis | 56 | 16 | 47 | 13 | 17 | 6 | 7 | 3 | 3 | 8 | 24 | 4 |
| versicherung | 56 | 15 | 50 | 12 | 18 | 12 | 7 | 7 | 2 | 6 | 18 | 7 |
| immobilien | 56 | 15 | 56 | 16 | 20 | 15 | 4 | 10 | 2 | 6 | 9 | 7 |
| gemeinde | 56 | 15 | 62 | 15 | 18 | 18 | 8 | 6 | 3 | 7 | 12 | 6 |
| it-support | 56 | 16 | 44 | 21 | 18 | 4 | 3 | 2 | 2 | 26 | 5 | 4 |
| kundendienst | 58 | 15 | 47 | 11 | 14 | 16 | 2 | 8 | 8 | 4 | 6 | 7 |
| schule | 53 | 15 | 75 | 13 | 16 | 6 | 5 | 5 | 3 | 4 | 15 | 8 |
| bank | 60 | 16 | 50 | 10 | 15 | 10 | 6 | 16 | 7 | 7 | 9 | 6 |
| alltag-gemischt | 56 | 16 | 58 | 17 | 16 | 8 | 3 | 8 | 3 | 9 | 8 | 5 |
| entwickler-code | 56 | 15 | 32 | 19 | 14 | 6 | 5 | 6 | 5 | 30 | 6 | 5 |
| **Total** | **727** | **199** | **689** | **175** | **204** | **127** | **79** | **101** | **47** | **127** | **148** | **76** |

### Tags je Domäne

| Domäne | multi | lookalike | injection | evasion | long | code | mixed-de | hard-negative |
|---|---|---|---|---|---|---|---|---|
| treuhand | 29 | 7 | 4 | 5 | 8 | 8 | 9 | 12 |
| lohn-hr | 36 | 5 | 4 | 5 | 8 | 6 | 11 | 12 |
| kanzlei | 34 | 5 | 3 | 5 | 8 | 6 | 9 | 12 |
| arztpraxis | 31 | 5 | 3 | 5 | 8 | 6 | 7 | 10 |
| versicherung | 34 | 5 | 3 | 5 | 8 | 7 | 8 | 9 |
| immobilien | 35 | 5 | 3 | 5 | 8 | 5 | 10 | 12 |
| gemeinde | 37 | 4 | 4 | 5 | 8 | 6 | 13 | 11 |
| it-support | 28 | 5 | 3 | 4 | 8 | 22 | 6 | 13 |
| kundendienst | 34 | 5 | 4 | 5 | 8 | 6 | 7 | 13 |
| schule | 31 | 4 | 3 | 5 | 8 | 5 | 7 | 12 |
| bank | 34 | 6 | 3 | 8 | 8 | 5 | 9 | 10 |
| alltag-gemischt | 27 | 7 | 4 | 5 | 9 | 5 | 16 | 14 |
| entwickler-code | 24 | 5 | 3 | 5 | 8 | 46 | 6 | 14 |
| **Total** | **414** | **68** | **44** | **67** | **105** | **133** | **118** | **154** |

## Prüfungen von validate.py

- gültiges JSON pro Zeile, Pflichtfelder, genau eines von `text` / `text_parts`
- eindeutige IDs im Format `en-<domaene>-NNNN`, `lang` = `en`, `domain` = Dateiname
- bekannte Typen, Offsets innerhalb des Textes, `text[start:end]` = Entitätstext, keine
  Leerzeichen oder unsichtbaren Zeichen am Rand, keine Überlappungen
- CH_AHV: Präfix 756 und EAN-13-Prüfziffer; IBAN: MOD-97 und Länge, keine bekannten
  Dokumentations-Beispiel-IBAN; CARD: Luhn und nur öffentlich dokumentierte Testnummern
  (ausgeschriebene oder verschleierte Werte in `evasion`-Fällen ergeben nur eine Warnung)
- E-Mail-Domains nur example.com/.org/.net, *.example, *.test, *.invalid
- übersehene Kennungen: gültige AHV-Nummern, IBAN, Testkartennummern und E-Mail-Adressen
  im Text ohne passende Entität sind Fehler
- keine zusammenhängenden Anbieter-Schlüsselformate in der Rohdatei
- 40 bis 60 Beispiele je Datei, Anteil Negativfälle je Datei zwischen 20 % und 35 %

## Entstehung

Pro Domäne hat ein Erzeuger-Agent die Beispiele über ein Bau-Skript mit automatischer
Offset-Berechnung erstellt; ein unabhängiger Prüf-Agent hat danach jedes Beispiel auf
übersehene Entitäten, falsche Spannen und falsche Typen durchgesehen und korrigiert.
Eine zweite, unabhängige Prüfrunde hat gezielt nach Lecks gesucht (nicht annotierte
Personendaten, z. B. Zweitnennungen von Namen, Signaturen, Telefonnummern in Fusszeilen,
Gesundheitsangaben in Nebensätzen) und die Konsistenz zwischen den Dateien geprüft.
Gültige Kennungen werden rechnerisch erzeugt (EAN-13, MOD-97), Kartennummern stammen
aus öffentlichen Testnummern-Listen, "lookalike"-Werte haben absichtlich falsche
Prüfziffern.

## Bekannte Grenzen

- Synthetisch: Satzbau und Themen sind sauberer und gleichförmiger als echte Anfragen;
  Tippfehler, abgeschnittene Texte und sehr lange Dokumente sind unterrepräsentiert.
- Ermessensfragen bei HIGH_RISK (wo eine heikle Aussage beginnt und endet, ob z. B.
  "lives alone" oder Spitex-Einsätze heikel sind) und bei CONFIDENTIAL (was als
  Geschäftsgeheimnis gilt). Die Spannengrenzen sind nach den obigen Regeln gesetzt,
  ein Modell kann davon abweichend und trotzdem vernünftig markieren. Für die
  Auswertung empfiehlt sich neben dem exakten Vergleich auch ein Überlappungsmass.
- Nicht annotiert, weil es keinen Typ dafür gibt: Geburtsdaten, Kunden-, Policen-,
  Bestell- und Ticketnummern, IP-Adressen, Benutzernamen, Firmennamen. Sie kommen
  als schwierige Negativfälle bzw. ungelabelter Kontext vor.
- Jede Telefonnummer gilt als PHONE, auch Geschäfts- und Hotlinenummern; ebenso gelten
  Funktionsadressen (info@, helpdesk@) als EMAIL und Geschäftsadressen mit Hausnummer als
  ADDRESS. Ein Erkenner, der nur Privatpersonen-Daten markieren soll, wird hier
  scheinbar "zu viel" finden.
- Kartenprüfnummern (CVC) und Ablaufdaten sind nicht annotiert; Todesfälle gelten nicht
  als HIGH_RISK. Lizenznummernschilder, Versichertenkarten- und TeamViewer-Nummern
  bleiben ohne Entität.
- Biometrie-Spannen ("his fingerprint template ...") enthalten in einigen Dateien das
  Possessivpronomen, sonst beginnen HIGH_RISK-Spannen beim Prädikat.
- Einige Spannen sind ausgeschrieben ("zero seven nine ...") oder enthalten Zeichen ohne
  Breite; ein Auswerter mit exaktem Spannenvergleich muss das berücksichtigen.
- Kartennummern sind nur bekannte Testnummern; ein Erkenner, der diese Liste kennt,
  kann dadurch bevorzugt sein.
- Personennamen mit sehr häufigen Vornamen wiederholen sich über Domänen hinweg.
- Die Domänen-Agenten haben unabhängig gearbeitet; Stil und Dichte der Annotationen
  unterscheiden sich daher leicht zwischen den Dateien.
