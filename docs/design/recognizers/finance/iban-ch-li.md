# Erkenner IBAN Schweiz und Liechtenstein (MOD-97)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P03, §03 Datenklassen, §03 Detektion, §03 Policy-Format, §10 T01/T02, §10 Erkennungsbenchmark

Rolle: Entwickler für regelbasierte Erkennung · Arbeitspaket `iban-ch-li` · Teilbereich Erkennungsregeln Finanzdaten

Dateien dieses Pakets:

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/finance/iban-ch-li.md` | dieser Entwurf |
| `tests/fixtures/recognizers/finance/iban-ch-li.jsonl` | 42 Testvektoren (JSON Lines, Offsets in Unicode-Codepoints, halboffen) |
| `spikes/recognizers/finance/iban-ch-li/reference.py` | Referenzprüfer, nur Standardbibliothek |

## 1. Definition

| Merkmal | Festlegung |
|---|---|
| Gegenstand | IBAN mit Ländercode `CH` oder `LI`, 21 Stellen |
| Entitätstyp | `IBAN` (**Annahme**: Bezeichner aus dem Policy-Beispiel §03 «IBAN … redact» übernommen; endgültiger Name im Regelkatalog) |
| Datenklasse | FINANCIAL (§03 Datenklassen) |
| Standardaktion | REDACT, Ersatz durch `[REDACTED]` (§03 Policy-Format, §03 Transformation) |
| Prüfverfahren | ISO 13616 mit ISO/IEC 7064 MOD 97-10 (§03 Detektion «IBAN mit MOD-97») |
| Nicht Gegenstand | QR-IBAN als eigener Typ (IID 30000–31999), IBAN anderer Länder, BIC, alte Kontonummern, Clearing-Nummern allein: eigene Pakete |

Aufbau CH/LI (Quelle: SIX, «IBAN», https://www.six-group.com/en/products-services/banking-services/payment-standardization/standards/iban.html, abgerufen 14.12.2026):

| Position (1-basiert) | Länge | Inhalt | Zeichen | Beleg |
|---|---|---|---|---|
| 1–2 | 2 | Ländercode `CH` oder `LI` | Buchstaben | SIX: «The two-digit ISO country code for Switzerland is "CH," and for Liechtenstein it is "LI."» |
| 3–4 | 2 | Prüfziffern | Ziffern | SIX: «two-digit check digit», berechnet mit «the modulo 97-10 method according to ISO/IEC 7064» |
| 5–9 | 5 | Institutsidentifikation (IID) | Ziffern | SIX: «The bank identifier in the IBAN consists of five digits»; 3- und 4-stellige IID mit führenden Nullen |
| 10–21 | 12 | Kontonummer | alphanumerisch | SIX: «The Swiss IBAN defines the account number as a twelve-digit alphanumeric value» |
| gesamt | 21 | | | SIX: «In Switzerland and Liechtenstein, the IBAN is 21 digits long.» |

Ergänzend belegt dieselbe Quelle: «Values in the range of 30000-31999 are reserved exclusively for the QR-IID.» Das SWIFT-IBAN-Register (https://www.swift.com/sites/default/files/files/iban-registry_4.pdf) war am 14.12.2026 per Abruf nicht erreichbar (HTTP 403). Die Registerschreibweise `CHkk 5n 12c` ist daher **UNVERIFIZIERT (Modellwissen)**; der Aufbau oben stützt sich allein auf SIX. Dass LI denselben BBAN-Aufbau wie CH hat, folgt aus der SIX-Aussage zur Länge für beide Länder; die Feldaufteilung für LI ist im Register nicht nachgeprüft (**UNVERIFIZIERT (Modellwissen)**).

## 2. Formate und Schreibvarianten

| Nr. | Variante | Beispiel (synthetisch) | Behandlung | Vektor |
|---|---|---|---|---|
| F1 | Papierformat, Vierergruppen | `CH56 0000 0000 4819 2037 5` | Standardformat | pos-02 |
| F2 | kompakt | `CH5100000012345678901` | Standardformat | pos-01 |
| F3 | Schlüsselwort ohne Leerzeichen | `IBAN:CH51…` | Span ohne Schlüsselwort | pos-05 |
| F4 | Schlüsselwort angeklebt | `IBANCH51…` | Sonderregel Lookbehind | pos-22 |
| F5 | am Satzende | `… 2037 5.` | Punkt nicht im Span | pos-03, pos-06 |
| F6 | zwei IBAN hintereinander | `Alt: CH56… neu: LI65…`, `CH51…, LI65…` | zwei Spans | pos-07, pos-08 |
| F7 | Kleinschreibung | `ch56 0000 …` | Analyseansicht in Grossbuchstaben | pos-09 |
| F8 | Bindestrich, Punkt | `CH56-0000-…`, `CH56.0000.…` | als Trennzeichen | pos-10, pos-11 |
| F9 | Zeilenumbruch | `CH56 0000 0000⏎4819 2037 5` | als Trennzeichen | pos-12 |
| F10 | Zero-Width-Zeichen | `C<U+200B>H56 … 00<U+200D>00 …` | entfernt, Span umfasst sie | pos-13 |
| F11 | Vollbreiten-Zeichen | `ＣＨ５６ ００００ …` | NFKC-Analyseansicht | pos-14 |
| F12 | geschütztes Leerzeichen | `CH56<U+00A0>0000…` | als Trennzeichen | pos-15 |
| F13 | Buchstaben im Kontoteil | `CH17 0000 0000 0ABC 1234 5` | zulässig | pos-16 |
| F14 | Fünfergruppen, Leerzeichen nach Ländercode | `CH56 00000 0004 …`, `CH 56 …` | als Trennzeichen | pos-20, pos-23 |
| F15 | in URL | `?iban=CH51…&amount=10` | Span ohne Parameter | pos-21 |
| F16 | Buchstabe direkt davor | `XCH5600000000481920375` | nur mit gültiger Prüfziffer | pos-24, neg-10 |

## 3. Prüfziffernverfahren (ISO 13616, ISO/IEC 7064 MOD 97-10)

**Prüfen** einer IBAN der Länge 21:

1. Trennzeichen und unsichtbare Zeichen entfernen, Grossbuchstaben bilden.
2. Umstellen: die ersten vier Zeichen (Ländercode und Prüfziffern) ans Ende setzen.
3. Buchstaben zu Zahlen: A=10, B=11, …, Z=35; Ziffern bleiben.
4. Die entstehende Dezimalzahl modulo 97 rechnen; gültig genau dann, wenn der Rest 1 ist.
5. Die Zahl hat 23 bis 46 Stellen. Ohne Langzahlarithmetik stückweise rechnen: 9 Stellen nehmen, Rest bilden, Rest (2 Stellen) mit den nächsten 7 Stellen verbinden, wiederholen.

**Berechnen** der Prüfziffern: Schritte 2 und 3 mit `00` anstelle der Prüfziffern, Rest `r` bilden, Prüfziffern = 98 − r, zweistellig mit führender Null.

Buchstabenwerte für CH und LI: C=12, H=17, L=21, I=18. Die Quelle SIX nennt nur den Verfahrensnamen; die Schrittfolge oben ist **UNVERIFIZIERT (Modellwissen)** und durch die Handrechnungen unten und den Referenzprüfer gegengeprüft (Umkehrprobe: berechnete Prüfziffern ergeben beim Prüfen Rest 1).

### 3.1 Handrechnung CH-1: `CH56 0000 0000 4819 2037 5` (erfunden, IID 00000)

| Schritt | Wert |
|---|---|
| BBAN | `00000000481920375` |
| Berechnen: BBAN + `CH00` als Zahl | `00000000481920375` `12` `17` `00` → Rest 42 |
| Prüfziffern | 98 − 42 = **56** |
| Prüfen: umgestellt | `00000000481920375CH56` |
| Buchstaben zu Zahlen | `00000000481920375121756` (23 Stellen) |
| Stück 1 | `000000004` mod 97 = 4 |
| Stück 2 | `04` + `8192037` = `048192037` mod 97 = 12 (97 · 496'825 = 48'192'025) |
| Stück 3 | `12` + `5121756` = `125121756` mod 97 = **1** (97 · 1'289'915 = 125'121'755) |

### 3.2 Handrechnung CH-2: `CH5100000012345678901` (erfunden, IID 00000)

| Schritt | Wert |
|---|---|
| BBAN + `CH00` | `00000012345678901121700` → Rest 47; Prüfziffern 98 − 47 = **51** |
| Prüfen: Zahl | `00000012345678901121751` |
| Stück 1 | `000000123` mod 97 = 26 |
| Stück 2 | `264567890` mod 97 = 2 (97 · 2'727'504 = 264'567'888) |
| Stück 3 | `021121751` mod 97 = **1** (97 · 217'750 = 21'121'750) |

### 3.3 Handrechnung LI: `LI65 0000 0000 0123 4567 8` (erfunden, IID 00000)

| Schritt | Wert |
|---|---|
| BBAN + `LI00` | `00000000012345678211800` → Rest 33; Prüfziffern 98 − 33 = **65** |
| Prüfen: Zahl | `00000000012345678211865` (L=21, I=18) |
| Stück 1 | `000000000` mod 97 = 0 |
| Stück 2 | `001234567` mod 97 = 48 (97 · 12'727 = 1'234'519) |
| Stück 3 | `488211865` mod 97 = **1** (97 · 5'033'112 = 488'211'864) |

### 3.4 Handrechnung CH mit Buchstaben: `CH17 0000 0000 0ABC 1234 5`

Umgestellt `000000000ABC12345CH17` → `00000000010111212345121717` (26 Stellen, A=10, B=11, C=12). Stücke: `000000000` → 0; `001011121` → 90; `902345121` → 2; `02717` → **1**. Prüfziffern: BBAN + `CH00` ergibt Rest 81, 98 − 81 = **17**.

Alle Prüfziffern der Vektordatei sind im Feld `note` nachgerechnet (Rest, 98 − Rest, Kontrolle Rest 1 bzw. tatsächlicher Rest bei ungültigen Werten).

## 4. Erkennungsverfahren

Die Erkennung läuft auf einer Analyseansicht (Abschnitt 6) mit Offset-Abbildung auf das Original. Trennzeichen `SEP` = genau ein Zeichen aus Leerzeichen, Tabulator, Zeilenumbruch (`\n` oder `\r\n`), U+00A0, U+202F, `.`, `/`, `-`; höchstens eines zwischen zwei signifikanten Zeichen.

| Regel | Muster (vereinfacht, auf Analyseansicht) | Annahme |
|---|---|---|
| Linke Grenze | `(?:(?<![A-Z0-9])\|(?<=IBAN))` | |
| R1 Struktur | Grenze `(CH\|LI)` `SEP?[0-9]SEP?[0-9]` `(SEP?[0-9]){5}` `(SEP?[A-Z0-9]){12}` `(?![A-Z0-9])` | |
| R1G ohne linke Grenze | wie R1 ohne Grenze; nur mit Rest 1 | |
| R2 Länge falsch | Grenze `(CH\|LI)` `SEP?[0-9]SEP?[0-9]` `(SEP?[0-9]){15,19}` `(?![A-Z0-9])`, BBAN ≠ 17 Ziffern | nur numerisch |

Ziffernklassen sind ausdrücklich `[0-9]`, nicht `\d` (in Python würde `\d` auch andere Unicode-Ziffern erfassen, ohne dass `int()`-Werte und Offsets kontrolliert sind).

**Laufzeit.** Alle Quantoren haben feste Grenzen ({5}, {12}, {15,19}), keine verschachtelten unbegrenzten Quantoren. Pro Startposition (nur an `CH`/`LI`) ist der Aufwand durch eine Konstante begrenzt; die Gesamtlaufzeit ist linear in der Textlänge. Beleg: Vektoren neg-08 (50'004 Zeichen) und neg-09 (80'000 Zeichen) laufen in 14,5 ms bzw. 31,5 ms; der Prüfer verlangt unter 1 s.

### 4.1 Entscheidungstabelle (§03 «Ungültige, aber ähnlich aussehende Werte nicht automatisch freigeben; heuristischer Treffer mit eigener Konfidenz»)

| Nr. | Struktur (CC, 2 Ziffern, 5 Ziffern IID, 12 alnum) | Länge | Prüfziffer | Ergebnis | Konfidenz (Annahme) | Begründung | Vektoren |
|---|---|---|---|---|---|---|---|
| E1 | passt | 21 | Rest 1 | Treffer `valid` | 0,95 | Regex plus Checksumme bestätigt | pos-01 … pos-24 |
| E2 | passt, Kontoteil nur Ziffern oder Vierergruppen | 21 | Rest ≠ 1 | heuristischer Treffer `heuristic-checksum` | 0,60 | §03: nicht freigeben; Tippfehler und absichtlich veränderte Ziffern bleiben schutzwürdig | hcs-01 … hcs-06 |
| E3 | passt nur mit Buchstaben im Kontoteil und unregelmässigen Lücken | 21 | Rest ≠ 1 | kein Treffer | – | Prosa nach einer Ziffernfolge («ch12 00000 das ist mein k…») würde sonst Fehlalarme erzeugen; ohne Checksumme kein Beleg für eine IBAN | neg-05 |
| E4 | CC + 2 Ziffern + nur Ziffern | 20 oder 22 (BBAN 15–19 ohne 17) | nicht prüfbar | heuristischer Treffer `heuristic-length` | 0,45 | §03: ähnlich aussehend, nicht freigeben | hln-01, hln-02 |
| E5 | CC + 2 Ziffern + Buchstaben | ≠ 21 | nicht prüfbar | kein Treffer | – | Abgrenzung zu Fliesstext; bekannte Grenze (Abschnitt 9) | – |
| E6 | Buchstabe oder Ziffer direkt vor `CH`/`LI` | 21 | Rest 1 | Treffer `valid` (R1G) | 0,95 | gültige Checksumme genügt als Beleg | pos-24 |
| E7 | wie E6 | 21 | Rest ≠ 1 | kein Treffer | – | ohne Wortgrenze und ohne Checksumme zu unsicher | neg-10 |
| E8 | passt, IID 30000–31999 | 21 | Rest 1 | Treffer `valid`, Typ `IBAN` | 0,95 | QR-IBAN nicht verwerfen; Verfeinerung im Paket QR-IBAN | pos-17 |
| E9 | anderer Ländercode (z. B. `DE`) | – | – | kein Treffer dieses Erkenners | – | eigenes Paket; dieser Erkenner verwirft nichts, er meldet nur nicht | neg-03 |
| E10 | Überlappung mit anderem Treffer | – | – | Auflösung nach §03: stärkste Aktion, längster Span, stabiler Tie-Breaker | – | in der Engine, nicht im Erkenner | – |

Alle drei Konfidenzwerte liegen über der Startschwelle 0,40 aus dem Policy-Beispiel §03. Damit wird jeder heuristische Treffer mit der Standard-Policy ebenfalls redigiert. Die Werte sind Platzhalter bis zur Kalibrierung (§03 «Konfidenz pro Kategorie kalibrieren»).

## 5. Kontextwörter DE/FR/IT/EN

Kontextwörter erhöhen keine Prüfung und senken keine Schwelle; sie dienen nur als zusätzliches Signal für E4/E5 und für den Benchmark (**Annahme**: Kontextbonus im MVP nicht aktiv).

| Sprache | Kontextwörter (Kleinschreibung, Analyseansicht) |
|---|---|
| DE | iban, konto, kontonummer, bankverbindung, zahlungsverbindung, überweisung, überweisen, empfängerkonto, einzahlung, bank |
| FR | iban, compte, numéro de compte, coordonnées bancaires, virement, relevé d'identité bancaire, banque |
| IT | iban, conto, numero di conto, coordinate bancarie, bonifico, banca |
| EN | iban, account, account number, bank details, wire, transfer, payee, refund |

## 6. Normalisierung

1. Analyseansicht pro Codepoint: unsichtbare Zeichen entfernen (U+00AD, U+180E, U+200B–U+200F, U+202A–U+202E, U+2060, U+2066–U+2069, U+FEFF), dann NFKC je Codepoint, dann Grossbuchstaben (§03 «NFKC als separate Analyseansicht mit Offset-Mapping»).
2. Jedes Zeichen der Analyseansicht trägt den Index seines Ursprungs-Codepoints. Span im Original: `start = origin[erstes Zeichen]`, `end = origin[letztes Zeichen] + 1`. Unsichtbare Zeichen innerhalb des Treffers liegen damit im Span und werden mit ersetzt (pos-13).
3. Für die Checksumme werden Trennzeichen entfernt (kompakte Form, 21 Zeichen).
4. Ersetzt wird immer das Original anhand des Spans; die Analyseansicht verlässt den Erkenner nicht. Kann ein Span nicht eindeutig abgebildet werden: Sperre (§03 «bei Mappingfehler blockieren»).
5. Weder der Treffertext noch die kompakte Form gelangen in Logs, Audit oder Fehlermeldungen (Leitplanken, §03 Transformation).

## 7. Fehlalarm-Risiken

| Risiko | Beispiel | Massnahme | Vektor |
|---|---|---|---|
| Währungscode | `CHF 1'234.50` | nach `CH` müssen 2 Ziffern folgen | neg-01 |
| Postleitzahl mit Länderkennzeichen | `CH-8000 Zürich` | Struktur verlangt 2 + 5 + 12 Zeichen | neg-02 |
| Länderkürzel im Fliesstext | `Die Schweiz (CH) hat 26 Kantone` | Struktur | neg-04 |
| Prosa nach Ziffern | `ch12 00000 das ist mein konto` | E3: Buchstaben mit unregelmässigen Lücken nur mit Rest 1 | neg-05 |
| Telefonnummer | `CH +41 00 000 00 00` | `+` ist kein Trennzeichen | neg-07 |
| Zufällige Kollision Rest 1 | Bestell- oder Referenznummer mit `CH`-Präfix | Restrisiko etwa 1 zu 97 je strukturell passendem Kandidaten (eigene Rechnung); REDACT ist eine zurückhaltende Folge | – |
| Wortendung `ch` + Ziffern | `…ch56 0000 …` ohne Wortgrenze | R1G nur mit Rest 1 | pos-24 |
| Übergreifen auf Folgewort | `CH56 0000 0000 4819 2037 Ab` | R2 nur Ziffern; R1 exakt 12 Zeichen mit rechter Grenze | hln-01 |

## 8. Standard-Policy-Aktion

| Ergebnis | Aktion externe Route | Ersatz |
|---|---|---|
| `valid` | REDACT | `[REDACTED]` |
| `heuristic-checksum`, `heuristic-length` | REDACT (Konfidenz ≥ Schwelle 0,40) | `[REDACTED]` |

Ein Tenant kann die Aktion verschärfen (BLOCK), aber nicht unter das Plattform-Minimum senken (§03 Policy-Format). **Änderungsvorschlag:** Für FINANCIAL ein Plattform-Minimum festlegen, das heuristische IBAN-Treffer unabhängig von der Tenant-Schwelle redigiert. Begründung: Hebt ein Tenant die Schwelle über 0,45 bzw. 0,60, würden heuristische Treffer freigegeben; das widerspricht §03 «nicht automatisch freigeben».

## 9. Bekannte Grenzen

1. Andere Ziffernsysteme (arabisch-indische, devanagari Ziffern) werden durch NFKC nicht auf ASCII abgebildet und nicht erkannt. Das gehört zum Paket Umgehung (evasion) mit Sperrregel für gemischte Ziffernsysteme.
2. Mehr als ein Trennzeichen zwischen zwei Zeichen (`CH56  0000`, `CH56 - 0000`) und Trennzeichen ausserhalb der Liste (`_`, `,`, `|`) werden nicht überbrückt.
3. Homoglyphen (kyrillisch `С`, `Н`; Buchstabe `O` statt Ziffer `0`) werden nicht aufgelöst.
4. In Wörtern zerlegte oder buchstabierte IBAN («C H fünf sechs …») und Base64- oder anders kodierte Werte sind nicht abgedeckt (§03 Verschleierung: eigenes Paket).
5. E5 und E7: Werte mit falscher Länge und Buchstaben sowie angeklebte Werte mit falscher Prüfziffer werden nicht gemeldet.
6. Die Prüfziffer belegt nur die Form, nicht die Existenz eines Kontos. IID 00000 ist als nicht vergeben angenommen (**UNVERIFIZIERT (Modellwissen)**, vgl. GAP-QA-05 in `docs/quality/teststrategie.md`).
7. QR-IBAN wird als `IBAN` gemeldet; eine Unterscheidung (z. B. eigener Typ) liefert das Paket QR-IBAN.
8. Der Referenzprüfer ist Spike-Code; Produktcode entsteht erst nach dem Phasentor.

## 10. Testvektoren und Referenzprüfer

Vektordatei: 42 Zeilen, 34 erwartete Spans. Verteilung: 24 positiv (davon 9 Umgehungsvarianten), 6 mit ungültiger Prüfziffer, 2 mit falscher Länge, 10 negativ (davon 2 lange Laufzeitvektoren). Das Feld `tags` enthält zusätzlich `kind:valid`, `kind:heuristic-checksum` oder `kind:heuristic-length`; der Prüfer vergleicht die gemeldete Art mit diesem Tag. Das Format `{type, start, end}` bleibt unverändert.

Der Prüfer prüft je Vektor:

1. Spans exakt (Typ, Start, Ende) gegen `expect`.
2. Art des Treffers gegen das `kind:`-Tag.
3. Unabhängige Nachrechnung jedes erwarteten Spans: Slice normalisieren, Länge, Ländercode, MOD-97-Rest (1 bei `valid`, ≠ 1 bei `heuristic-checksum`).
4. Laufzeit unter 1 s für Vektoren mit Tag `long`.

Ausführung (14.12.2026, Python 3.13.18, im Repo-Wurzelverzeichnis):

```text
$ python3 spikes/recognizers/finance/iban-ch-li/reference.py tests/fixtures/recognizers/finance/iban-ch-li.jsonl
ok   iban-ch-li-neg-08 len=50004 runtime=14.5ms
ok   iban-ch-li-neg-09 len=80000 runtime=31.5ms
42 vectors, 34 expected spans, 0 failures
$ echo $?
0
```

Gegenprobe: In einer Kopie der Vektordatei wurden ein Span-Ende um 1 verschoben und das `kind:`-Tag von hcs-01 auf `valid` gesetzt. Der Prüfer meldete beide Zeilen als `FAIL` mit Exit-Code 1.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Entitätstyp-Bezeichner | `IBAN` (Policy-Beispiel §03) oder `FIN_IBAN` | `IBAN`, im Regelkatalog bestätigen |
| OP-2 | Plattform-Minimum für heuristische FINANCIAL-Treffer | a) Tenant-Schwelle gilt; b) Minimum REDACT unabhängig von Schwelle | b), siehe Änderungsvorschlag Abschnitt 8 |
| OP-3 | Konfidenzwerte 0,95 / 0,60 / 0,45 | Platzhalter bis Benchmark (§10) | im Benchmark kalibrieren |
| OP-4 | Aufbau laut SWIFT-Register | Register nicht abrufbar (HTTP 403) | Register-PDF manuell prüfen, Abschnitt 1 nachtragen |
| OP-5 | E3/E5 (Buchstaben bei falscher Prüfziffer oder Länge) | a) kein Treffer; b) heuristischer Treffer nur mit Kontextwort | a) im Demo D1, b) nach Benchmark prüfen |

## Auswirkungen auf das Backlog

- PRIV-01: Regel R1/R1G/R2 mit Entscheidungstabelle E1–E9 und Normalisierung nach Abschnitt 6 übernehmen; Vektordatei als Unit-Test-Fixture.
- T01/T02: die Vektoren pos-09 bis pos-15, pos-20 und pos-23 decken die IBAN-Fälle für Unicode, Zero-Width und Trennzeichen ab.
- Paket QR-IBAN und Paket IBAN weiterer Länder: Abgrenzung nach E8/E9.
