# Erkenner IBAN der Nachbarländer DE, AT, FR, IT

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Detektion, §03 Datenklassen (FINANCIAL), P03, §10 T01/T02 und Erkennungsbenchmark

Rolle: Entwickler für regelbasierte Erkennung · Paket `iban-neighbours` (Teilbereich rec-finance)

Dateien dieses Pakets:

- Entwurf: `docs/design/recognizers/finance/iban-neighbours.md` (dieses Dokument)
- Testvektoren: `tests/fixtures/recognizers/finance/iban-neighbours.jsonl` (48 Zeilen)
- Referenzprüfer: `spikes/recognizers/finance/iban-neighbours/reference.py` (nur Standardbibliothek)

## 1. Definition

| Merkmal | Festlegung |
|---|---|
| Gegenstand | IBAN nach ISO 13616 mit Ländercode DE, AT, FR, IT (Stufe A); Länge und MOD-97 für 23 weitere Länder (Stufe B); Rückfallregel für nicht tabellierte Ländercodes (Stufe C) |
| Nicht Gegenstand | CH und LI (Paket `iban-ch-li`, keine Doppelmeldung), QR-IBAN, BIC, alte nationale Kontonummern ohne IBAN-Rahmen |
| Entitätstyp | `IBAN` (**Annahme A1**, gleicher Bezeichner wie `iban-ch-li`) |
| Datenklasse | FINANCIAL (Master v0.2 §03 Datenklassen) |
| Eigenständigkeit | Der Referenzprüfer enthält seine eigene MOD-97-Rechnung und setzt das CH/LI-Paket nicht voraus |
| Grundsatz | Ungültige, aber ähnlich aussehende Werte werden nicht freigegeben, sondern als heuristischer Treffer mit eigener Konfidenz gemeldet (§03 Detektion) |

## 2. Formate und Schreibvarianten

### 2.1 Aufbau DE, AT, FR, IT

Notation des IBAN-Registers: `n` Ziffer, `a` Grossbuchstabe, `c` Ziffer oder Grossbuchstabe, `!` feste Länge.

| Land | IBAN-Länge | BBAN-Format | Zeichenklassen je BBAN-Position (1-basiert) | Nationale Prüfung |
|---|---|---|---|---|
| DE | 22 | `8!n10!n` | 1–8 Bankleitzahl `n`; 9–18 Kontonummer `n` | keine eigene im BBAN |
| AT | 20 | `5!n11!n` | 1–5 Bankleitzahl `n`; 6–16 Kontonummer `n` | keine eigene im BBAN |
| FR | 27 | `5!n5!n11!c2!n` | 1–5 Code banque `n`; 6–10 Code guichet `n`; 11–21 Numéro de compte `c`; 22–23 Clé RIB `n` | Clé RIB (Abschnitt 3.3) |
| IT | 27 | `1!a5!n5!n12!c` | 1 CIN `a`; 2–6 ABI `n`; 7–11 CAB `n`; 12–23 Conto `c` | CIN (Abschnitt 3.4) |

Quelle: IBAN-Register (SWIFT, Registrierungsstelle ISO 13616) in der maschinenlesbaren Ableitung `stdnum/iban.dat` aus python-stdnum 2.2, Kopfzeile «generated from iban-registry-v101.txt»; übereinstimmend mit der Formattabelle der englischen Wikipedia. Abruf 15.12.2026. Die Primärquelle (PDF auf swift.com) antwortete beim Abruf mit HTTP 403; der Abgleich mit der aktuellen Registerfassung ist offen (OP-1). URLs in Abschnitt 11.

### 2.2 Längentabelle weiterer Länder (Stufe B, Grundlage der Rückfallregel)

| Land | Länge | BBAN-Format | Status |
|---|---|---|---|
| BE | 16 | `3!n7!n2!n` | belegt (Q1, Q2) |
| BG | 22 | `4!a4!n2!n8!c` | belegt (Q1, Q2) |
| CZ | 24 | `4!n16!n` | belegt (Q1, Q2) |
| DK | 18 | `4!n9!n1!n` | belegt (Q1, Q2) |
| ES | 24 | `4!n4!n1!n1!n10!n` | belegt (Q1, Q2) |
| FI | 18 | `3!n11!n` | belegt (Q1, Q2) |
| GB | 22 | `4!a6!n8!n` | belegt (Q1, Q2) |
| GR | 27 | `3!n4!n16!c` | belegt (Q1, Q2) |
| HR | 21 | `7!n10!n` | belegt (Q1, Q2) |
| HU | 28 | `3!n4!n1!n15!n1!n` | belegt (Q1, Q2) |
| IE | 22 | `4!a6!n8!n` | belegt (Q1, Q2) |
| LU | 20 | `3!n13!c` | belegt (Q1, Q2) |
| MC | 27 | `5!n5!n11!c2!n` | belegt (Q1, Q2) |
| MT | 31 | `4!a5!n18!c` | belegt (Q1, Q2) |
| NL | 18 | `4!a10!n` | belegt (Q1, Q2) |
| NO | 15 | `4!n6!n1!n` | belegt (Q1, Q2) |
| PL | 28 | `8!n16!n` | belegt (Q1, Q2) |
| PT | 25 | `4!n4!n11!n2!n` | belegt (Q1, Q2) |
| RO | 24 | `4!a16!c` | belegt (Q1, Q2) |
| SE | 24 | `3!n16!n1!n` | belegt (Q1, Q2) |
| SI | 19 | `5!n8!n2!n` | belegt (Q1, Q2) |
| SK | 24 | `4!n6!n10!n` | belegt (Q1, Q2) |
| SM | 27 | `1!a5!n5!n12!c` | belegt (Q1, Q2) |
| CH, LI | 21 | `5!n12!c` | belegt (Q1, Q2); an `iban-ch-li` delegiert |

«Belegt» heisst hier: zwei Sekundärquellen (Q1 Registerableitung, Q2 Wikipedia) stimmen in der Länge überein; der Abgleich mit der Primärquelle steht aus (OP-1). Q1 enthält 89 Länder. Bewusst nicht tabelliert sind alle übrigen, darunter SA (Länge 24 laut Q1), das in den Vektoren die Rückfallregel belegt. Die Angabe, dass bereits eine neuere Registerfassung (Release 103, September 2026) existiert, stammt nur aus einem Suchergebnis-Auszug: UNVERIFIZIERT (Modellwissen).

### 2.3 Schreibvarianten (durch Vektoren abgedeckt)

| Variante | Beispiel (synthetisch) | Vektor |
|---|---|---|
| Papierformat, Vierergruppen | `DE52 0000 0000 0012 3456 78` | de-pos-01 |
| Kompakt, «IBAN:» ohne Leerzeichen | `IBAN:DE45000000000098765432` | de-pos-02 |
| Kleinschreibung | `de45 0000 …`, `fr58 … 00ab c123 458`, `it22l…abc12345` | de-pos-03, fr-pos-03, it-pos-02 |
| Zero-Width-Zeichen als Trenner | `DE52`U+200B`0000…` | de-pos-04, it-pos-04 |
| Vollbreiten-Zeichen | `ＤＥ５２…`, `ＩＴ５０Ｍ…` | de-pos-05, it-pos-04 |
| Zeilenumbruch in der IBAN | `DE52 0000 0000⏎0012 3456 78` | de-pos-06 |
| Bindestrich, geschütztes Leerzeichen | `AT72-0000-0000-2468-1357`, U+00A0 | at-pos-03, at-pos-04 |
| Zwei IBAN nur durch Leerzeichen getrennt | `DE52 … 78 AT34 …` | multi-01 |

## 3. Prüfziffernverfahren

### 3.1 MOD-97 (ISO 7064 MOD 97-10), eigene Rechnung

1. Trennzeichen entfernen, in Grossbuchstaben wandeln.
2. Die ersten vier Zeichen (Ländercode, Prüfziffern) ans Ende stellen.
3. Buchstaben ersetzen: A=10, B=11, …, Z=35.
4. Die Ziffernfolge als Zahl modulo 97 rechnen (stückweise: Rest voranstellen, nächste Ziffern anhängen).
5. Gültig genau dann, wenn der Rest 1 ist. Prüfziffern erzeugen: BBAN + Ländercode + `00` modulo 97 = r, Prüfziffern = 98 − r.

### 3.2 Von Hand nachgerechnete, erfundene Beispiele

Alle Bank-, Filial- und Kontoteile bestehen aus Nullen und Musterfolgen und sind erfunden (Charter §11).

| Land | IBAN (Papierformat) | BBAN + Land + 00 mod 97 | Prüfziffern | National |
|---|---|---|---|---|
| DE | DE52 0000 0000 0012 3456 78 | 46 | 98−46 = 52 | – |
| DE | DE45 0000 0000 0098 7654 32 | 53 | 98−53 = 45 | – |
| AT | AT34 0000 0000 1234 5678 | 64 | 98−64 = 34 | – |
| AT | AT72 0000 0000 2468 1357 | 26 | 98−26 = 72 | – |
| FR | FR76 0000 0000 0000 0123 4567 888 | 22 | 98−22 = 76 | Clé RIB 88 gültig |
| FR | FR58 0000 0000 0000 00AB C123 458 | 40 | 98−40 = 58 | Clé RIB 58 gültig |
| FR | FR27 0000 0000 0000 0123 4567 800 | 71 | 98−71 = 27 | Clé RIB 00 ungültig (richtig 88) |
| IT | IT50 M000 0000 0000 0001 2345 678 | 48 | 98−48 = 50 | CIN M gültig |
| IT | IT22 L000 0000 0000 00AB C123 45 | 76 | 98−76 = 22 | CIN L gültig |
| IT | IT92 A000 0000 0000 0009 8765 432 | 6 | 98−6 = 92 | CIN A ungültig (richtig H) |

Stückweise Kontrolle (umgestellt, Buchstaben ersetzt, je höchstens 9 Stellen):

| IBAN | Ziffernfolge nach Schritt 2–3 | Schritte (Rest mod 97) | Ergebnis |
|---|---|---|---|
| DE52…78 | `000000000012345678131452` | 000000000→0; 000123456→72; 727813145→29; 292→1 | 1 |
| AT34…5678 | `0000000012345678102934` | 000000001→1; 012345678→3; 03102934→1 | 1 |
| FR76…888 | `00000000000001234567888152776` | 000000000→0; 000000123→26; 264567888→0; 00152776→1 | 1 |
| FR58…458 | `00000000000000101112123458152758` | 000000000→0; 000000010→10; 101112123→2; 024581527→78; 7858→1 | 1 |
| IT50M…678 | `220000000000000012345678182950` | 220000000→23; 230000000→2; 021234567→6; 068182950→1 | 1 |
| IT22L…345 | `210000000000000010111212345182922` | 210000000→44; 440000000→46; 461011121→94; 942345182→76; 76922→1 | 1 |

Kontrollrechnung 292 = 3 × 97 + 1. Die Notizfelder aller Vektoren enthalten die Rechnung je Wert; der Referenzprüfer rechnet sie unabhängig nach.

### 3.3 Frankreich: Clé RIB

1. Buchstaben im Kontoteil ersetzen: A, J → 1; B, K, S → 2; C, L, T → 3; D, M, U → 4; E, N, V → 5; F, O, W → 6; G, P, X → 7; H, Q, Y → 8; I, R, Z → 9.
2. Clé = 97 − ((Banque · Guichet · Compte als Zahl × 100) mod 97); gleichwertig Gewichte 89 / 15 / 3 für Banque / Guichet / Compte.
3. Prüfung: die ganze 23-stellige Ziffernfolge (mit Clé) ist durch 97 teilbar.

Handrechnung FR76: 3 × 12'345'678 = 37'037'034; 37'037'034 mod 97 = 9; Clé = 97 − 9 = 88. FR58: Kontoteil `0000ABC1234` → `00001231234`; Ziffernfolge `00000000000000123123458` mod 97 = 0. Quelle Q3.

### 3.4 Italien: CIN

1. Eingabe: ABI + CAB + Conto (22 Zeichen), Positionen 1-basiert.
2. Ungerade Positionen über Tabelle «dispari», gerade über Tabelle «pari» in Werte wandeln; Ziffer und gleichrangiger Buchstabe (0/A, 1/B, …, 9/J) haben denselben Wert.
   - dispari 0–9: 1, 0, 5, 7, 9, 13, 15, 17, 19, 21; K–Z: 2, 4, 18, 20, 11, 3, 6, 8, 12, 14, 16, 10, 22, 25, 24, 23
   - pari 0–9: 0–9; K–Z: 10–25
3. Summe mod 26 → Buchstabe (0 = A … 25 = Z).

Handrechnung IT50M: Positionen 1–14 sind Nullen: 7 × 1 (dispari) + 7 × 0 (pari) = 7; Positionen 15–22 `12345678`: 0 + 2 + 7 + 4 + 13 + 6 + 17 + 8 = 57; Summe 64; 64 mod 26 = 12 → M. Quelle Q4; die Implementierung reproduziert die dort durchgerechneten Lösungen (gerechnet im Spike, nicht im Repo abgelegt).

## 4. Erkennungsverfahren

### 4.1 Regeln

| Nr. | Regel |
|---|---|
| R1 | Analyse auf der Normalisierungsansicht (Abschnitt 6), Kandidatenmuster `CAND`: Ländercode `[A-Z]{2}`, zwei Ziffern, danach 10 bis 30 BBAN-Zeichen `[A-Z0-9]`, zwischen zwei Zeichen höchstens ein Trenner. Linker Rand: kein Buchstabe/keine Ziffer davor oder direkt nach «IBAN». Rechter Rand: kein Buchstabe/keine Ziffer danach. |
| R2 | CH und LI werden übersprungen (Paket `iban-ch-li`). |
| R3 | Stufe A/B: Endet nach genau Länge − 4 BBAN-Zeichen eine Zeichengruppe, gilt dies als vollständige IBAN. Ausnahme «unregelmässiges Ende»: letzte Gruppe kürzer als 4 und direkt gefolgt von einer reinen Zifferngruppe → weiter mit R5. |
| R4 | Vollständige IBAN Stufe A: BBAN-Struktur nach 2.1 erfüllt und MOD-97 = 1 → `valid`; Struktur erfüllt, MOD-97 ≠ 1 → `heuristic-checksum`; Struktur verletzt und (MOD-97 = 1 oder ≥ 60 % Ziffern) → `heuristic-structure`. Stufe B: MOD-97 = 1 → `valid-length-only`; sonst mit ≥ 8 Ziffern → `heuristic-checksum`. |
| R5 | Länge falsch (Stufe A/B): Kandidat endet vor einer Gruppe der Form `[A-Z]{2}[0-9]{2}` (Beginn einer weiteren IBAN) und nach der letzten Gruppe mit Ziffer; liegt die BBAN-Länge höchstens 3 neben dem Sollwert und enthält ≥ 8 Ziffern → `heuristic-length`. |
| R6 | Stufe C (Ländercode nicht tabelliert oder nicht vergeben): längstes an Gruppengrenzen endendes Präfix mit 11 bis 30 BBAN-Zeichen und MOD-97 = 1 → `heuristic-unknown-country`. **Annahme A2.** |
| R7 | Stufe C ohne MOD-97-Treffer: nur mit Kontextwort (Abschnitt 5) in den 40 Zeichen davor und ≥ 8 Ziffern → `heuristic-unknown-context`. |
| R8 | Alle heuristischen Arten (R4 ausser `valid*`, R5–R7) verlangen einen im Original gross geschriebenen Ländercode oder ein Kontextwort. **Annahme A3.** |
| R9 | Nach einem Treffer setzt die Suche am Trefferende fort, sonst ein Zeichen nach dem Kandidatenbeginn. Offsets werden über die Abbildung der Normalisierungsansicht auf das Original zurückgerechnet. |

### 4.2 Entscheidungstabelle

| Länge zum Ländercode | Struktur (nur Stufe A) | MOD-97 | Ergebnis | Konfidenz (Startwert) | Begründung |
|---|---|---|---|---|---|
| passt | passt | 1 | Treffer `valid` | 0.95 | Standardfall |
| passt (Stufe B) | nicht geprüft | 1 | Treffer `valid-length-only` | 0.90 | Struktur nicht modelliert |
| passt | passt | ≠ 1 | heuristisch `heuristic-checksum` | 0.60 | §03: nicht freigeben, z. B. Tippfehler |
| passt | verletzt | beliebig | heuristisch `heuristic-structure` | 0.50 | IBAN-ähnlich, ≥ 60 % Ziffern |
| ±1 bis ±3 | – | – | heuristisch `heuristic-length` | 0.45 | fehlende oder zusätzliche Stelle |
| > ±3 | – | – | kein Treffer | – | keine IBAN-Form mehr |
| unbekannt | – | 1 | heuristisch `heuristic-unknown-country` | 0.55 | Rückfallregel R6 |
| unbekannt | – | ≠ 1, Kontextwort | heuristisch `heuristic-unknown-context` | 0.40 | Rückfallregel R7 |
| unbekannt | – | ≠ 1, kein Kontextwort | kein Treffer | – | Annahme A4, Grenze G4 |

Konfidenzwerte sind Startwerte (Master v0.2 §03 Policy-Format) und werden mit dem Benchmark (§10) festgelegt.

### 4.3 Nationale Zusatzprüfung im MVP: Empfehlung «nein, nur dokumentieren»

| Kriterium | Bewertung |
|---|---|
| Wirkung auf die Aktion | Keine: Jeder MOD-97-gültige Wert wird ohnehin redigiert (REDACT). Eine nationale Prüfung dürfte einen MOD-97-gültigen Wert nach §03 nicht freigeben. |
| Möglicher Nutzen | Nur Konfidenz feiner abstufen (1/97 zufällige MOD-97-Treffer). Für die Aktion unerheblich. |
| Risiko | Abweichende Buchstabenumsetzung oder Bankbesonderheiten könnten echte IBAN herabstufen; zusätzlicher Testaufwand. |
| Vektoren | fr-pos-04 und it-pos-03 sind MOD-97-gültig, national ungültig und bleiben `valid`. |

Empfehlung: Im MVP keine nationale Prüfung als Filter. Der Referenzprüfer rechnet Clé RIB und CIN als Diagnose und prüft die Kennzeichnung `national:ok` bzw. `national:fail` der Vektoren. Übernahme als Konfidenzsignal erst nach Benchmark (OP-3).

### 4.4 Laufzeitverhalten

- Ein einziges Kandidatenmuster mit fester Obergrenze (höchstens 30 BBAN-Zeichen, je ein optionaler Trenner); keine verschachtelten unbegrenzten Quantoren.
- Pro Startposition ist die Arbeit durch die Obergrenze beschränkt; die Gesamtlaufzeit wächst linear mit der Textlänge.
- Nachweis: long-01 (5004 Zeichen), long-02 (8000 Zeichen), long-03 (8005 Zeichen) laufen in 0.8 bis 8.2 ms (Abschnitt 10).

## 5. Kontextwörter

Kontextwörter erhöhen die Konfidenz nicht über `valid`; sie werden nur für R7 und R8 verwendet (Fenster 40 Zeichen vor dem Kandidaten, Wortgrenzen, Analyseansicht in Grossbuchstaben).

| Sprache | Kontextwörter |
|---|---|
| DE | IBAN, Konto, Kontonummer, Bankverbindung |
| FR | IBAN, compte, RIB, virement |
| IT | IBAN, conto, coordinate bancarie, bonifico |
| EN | IBAN, account, bank details |

Weitere Kandidaten (nicht im Referenzprüfer, OP-4): Zahlungsverbindung, Überweisung, Empfängerkonto, coordonnées bancaires, relevé d'identité bancaire, conto corrente, beneficiario, beneficiary, wire transfer.

## 6. Normalisierung

1. Unsichtbare Zeichen entfernen (U+00AD, U+180E, U+200B–U+200F, U+2060, U+FEFF, Bidi-Steuerzeichen U+202A–U+202E, U+2066–U+2069).
2. NFKC je Codepoint (Vollbreiten-Ziffern und -Buchstaben, U+00A0 → Leerzeichen), danach Grossschreibung.
3. Abbildung jeder Position der Analyseansicht auf den Original-Codepoint; Spans werden im Original gemeldet, halboffen `[start, end)`. Fehler der Abbildung → Block (§03 Detektion).
4. Zulässige Trenner zwischen zwei IBAN-Zeichen: Leerzeichen, Tab, Zeilenumbruch (`\n`, `\r\n`), U+00A0, U+202F, Punkt, Schrägstrich, Bindestrich; höchstens einer.
5. Normalisierung ist Teil des gemeinsamen Normalizers (Charter H3); dieser Erkenner definiert nur die für IBAN nötige Teilmenge.

## 7. Fehlalarm-Risiken

| Nr. | Quelle | Beispiel | Gegenmassnahme |
|---|---|---|---|
| F1 | Ländercodes als Wörter (`no`, `es`, `it`, `de`, `at`) vor Ziffernfolgen | no-neg-01 `no 12 345 678 901` | R8: Heuristik nur bei Grossschreibung oder Kontextwort |
| F2 | Postleitzahlen mit Länderkennzeichen | fr-neg-01 `FR-75001` | Mindestlänge 10 BBAN-Zeichen |
| F3 | Artikel- und Referenznummern `XX12…` | unk-neg-01 | R6 nur bei MOD-97 = 1; Restquote ca. 1/97 je Kandidat |
| F4 | Datums- und Betragsangaben | de-neg-01, neg-01 | Ziffernmindestzahl 8 für Heuristiken |
| F5 | Folgewörter werden angehängt | de-hln-01, it-hln-01 | Reine Buchstabengruppen am Ende werden abgeschnitten (R5) |
| F6 | Zwei IBAN direkt hintereinander | multi-01, long-03 | Gruppengrenze bei Länge (R3), Stopp vor `[A-Z]{2}[0-9]{2}` (R5) |

Fehlalarme führen zu REDACT eines harmlosen Werts; sie werden im Benchmark (§10) getrennt gezählt.

## 8. Standard-Policy-Aktion

| Trefferart | Datenklasse | Standardaktion | Bezug |
|---|---|---|---|
| alle `valid*` und `heuristic-*` | FINANCIAL | REDACT → `[REDACTED]` | Master v0.2 §03 Datenklassen, Policy-Beispiel `{entity: IBAN, action: redact, threshold: 0.40}` |

Hinweis: Mit der Beispielschwelle 0.40 erreichen alle Trefferarten dieses Erkenners die Aktion; `heuristic-unknown-context` liegt genau auf der Schwelle. Schwellen werden nach Benchmark festgelegt; bei Unsicherheit gilt `uncertain: block`.

## 9. Bekannte Grenzen

| Nr. | Grenze |
|---|---|
| G1 | Nach einer vollständigen Vierergruppen-IBAN folgende, getrennte Ziffern bleiben stehen (at-edge-01: «9 Stück»). |
| G2 | Heuristiken bei klein geschriebenem Ländercode ohne Kontextwort werden unterdrückt (de-neg-02). Folge: ein bewusst klein geschriebener Wert mit falscher Prüfziffer wird nicht gemeldet. |
| G3 | IBAN mit mehr als einem Trenner zwischen zwei Zeichen (`DE52  0000`), mit anderen Trennern (Unterstrich, Komma) oder in Wörtern ausgeschrieben werden nicht erkannt (Paket `evasion`, LLM-Klassifizierer). |
| G4 | Nicht tabellierte Ländercodes ohne MOD-97-Treffer und ohne Kontextwort werden nicht gemeldet (unk-neg-01). |
| G5 | Ein direkt angeklebter Buchstabe vor dem Ländercode (`XDE52…`) verhindert den Treffer; das CH/LI-Paket hat dafür eine Sonderregel, die hier nicht übernommen ist (OP-5). |
| G6 | Längentabelle stammt aus Sekundärquellen und kann einer neueren Registerfassung nachhinken (OP-1). |
| G7 | Keine Aussage über reale Vollständigkeit (Master v0.2 §10); Recall erst im Holdout messbar. |

## 10. Referenzprüfer: Ausführung

Befehl (Repository-Wurzel, Python 3, nur Standardbibliothek):

```text
python3 spikes/recognizers/finance/iban-neighbours/reference.py
```

Ergebnis vom 15.12.2026:

```text
ok   iban-nb-long-01 len=5004 runtime=0.8ms
ok   iban-nb-long-02 len=8000 runtime=1.6ms
ok   iban-nb-long-03 len=8005 runtime=8.2ms
vectors per country: AT=8, CH=1, DE=15, ES=1, FR=8, IT=8, NL=2, NO=1, QQ=3, SA=1
48 vectors, 38 expected spans, 0 failures
```

Exit-Code 0. Geprüft werden je Vektor: Typ, Start, Ende, Trefferart (`kind:`-Tags) sowie unabhängig nachgerechnet MOD-97, Länge und Struktur und für FR/IT die nationale Prüfung gegen die Tags `national:ok`/`national:fail`. Laufzeitgrenze für `long`-Vektoren: 1 s.

Zusammensetzung der Vektoren: 22 positive Zeilen (23 Spans, inkl. 2 national ungültiger Werte), 15 heuristische Treffer, 11 Negativfälle (davon 3 lange Laufzeitvektoren); Umgehungsvarianten nach 2.3; je Land DE, AT, FR, IT mindestens 8 Zeilen; falsche Länge (de-hln-01/02, at-hln-01, it-hln-01, nl-hln-01), unbekannter Ländercode (unk-01 bis unk-03, unk-neg-01), alphanumerischer Kontoteil in Kleinbuchstaben (fr-pos-03, it-pos-02).

## 11. Quellen

| Nr. | Quelle | URL | Abruf |
|---|---|---|---|
| Q1 | python-stdnum 2.2, Datei `stdnum/iban.dat` («generated from iban-registry-v101.txt») | https://pypi.org/project/python-stdnum/2.2/ | 15.12.2026 |
| Q2 | Wikipedia, International Bank Account Number, Tabelle «IBAN formats by country» | https://en.wikipedia.org/wiki/International_Bank_Account_Number | 15.12.2026 |
| Q3 | Wikipedia FR, Relevé d'identité bancaire, Abschnitt Clé RIB | https://fr.wikipedia.org/wiki/Relev%C3%A9_d%27identit%C3%A9_bancaire | 15.12.2026 |
| Q4 | ITT «G. Fauser» Novara, Algoritmi per il calcolo e la verifica del codice IBAN (CIN-Tabellen) | https://netlab.fauser.edu/risorse/classi3/tp/iban.pdf | 15.12.2026 |
| Q5 | SWIFT, IBAN-Register (Primärquelle; Abruf HTTP 403) | https://www.swift.com/standards/data-standards/iban | 15.12.2026, nicht gelesen |

Dass ISO 13616 die Registrierungsstelle SWIFT benennt und die maximale IBAN-Länge 34 beträgt, steht in Suchergebnis-Auszügen von swift.com; der Volltext war nicht abrufbar: UNVERIFIZIERT (Modellwissen). Ein offizielles Dokument der italienischen Bankenvereinigung zum CIN wurde nicht gefunden; Q4 ist eine Lehrunterlage.

## 12. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Längentabelle gegen aktuelle Registerfassung abgleichen | (a) Register-TXT beim Build einlesen, (b) Tabelle von Hand pflegen | (a) mit gepinnter Fassung und Prüfsumme; Tabelle 2.2 bis dahin als Sekundärbeleg |
| OP-2 | Stufe B auf alle 89 Registerländer ausweiten | (a) ja, nur Länge, (b) bei 23 bleiben | (a), weil damit Stufe C fast nur noch bei Tippfehlern greift |
| OP-3 | Nationale Prüfung FR/IT | (a) nur dokumentieren, (b) Konfidenzsignal, (c) Filter | (a) im MVP; (b) nach Benchmark; (c) widerspricht §03 |
| OP-4 | Kontextwortliste, gemeinsam mit anderen Finanz-Erkennern | (a) je Erkenner, (b) zentrale Liste | (b) |
| OP-5 | Angeklebte Präfixe (G5) und gemeinsame Regel mit `iban-ch-li` | (a) Sonderregel wie CH/LI (nur bei gültiger Prüfziffer), (b) keine | (a), beim Zusammenführen beider Pakete |

Annahmen: A1 Entitätstyp `IBAN`; A2 Rückfallregel R6 meldet unbekannte Ländercodes nur bei MOD-97 = 1 oder Kontextwort; A3 Heuristiken nur bei grossem Ländercode oder Kontextwort; A4 unbekannter Ländercode ohne MOD-97 und ohne Kontext wird nicht gemeldet; Konfidenzwerte sind Startwerte.

Auswirkungen auf das Backlog: PRIV-01 (Recognizer) übernimmt Regeln R1 bis R9 und die Vektordatei als Regressionstest; T01/T02 verwenden die Umgehungsvektoren; OP-1 als eigenes Ticket «IBAN-Register einlesen und pinnen».
