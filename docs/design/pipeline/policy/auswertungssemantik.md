# Policy-Auswertung: Vorrangregel, Überlappung und Gesamtentscheid

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 (Datenklassen, Verarbeitungsstrategie Schritte 3 und 4, Detektion, Policy-Format, Fail closed), §06 (`X-Privacy-Decision`); INV-02, INV-03, INV-31; PRV-009, PRV-033, PRV-037, PRV-038, PRV-039; API-ABW-06

Dieses Dokument legt fest, wie die Policy Engine eine Liste validierter Treffer in eine Aktion je Textstelle und einen Gesamtentscheid übersetzt. Grundlage sind `docs/architecture/api-vertrag.md` (Abschnitt 6.1), `docs/security/sicherheitsinvarianten.md` (INV-02, INV-03, INV-31), `docs/requirements/anforderungskatalog-teil-a.md` (PRV-0xx) und `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md`. Prototyp und Testfälle liegen unter `spikes/policy/policy-evaluation/`.

## 1. Abgrenzung

| Im Paket | Nicht im Paket (nur als Schnittstelle benannt) |
|---|---|
| Aktion je Treffer aus Regel, Schwelle, `uncertain` und Plattform-Minimum | Validierung der Modellausgabe, Zitat- und Positionsauflösung (Paket Klassifikator) |
| Vorrangregel BLOCK > REDACT > PSEUDONYMIZE > ALLOW | Fehler, Timeout und Ausfall des Klassifikators (Paket Ausfallverhalten) |
| Auflösung überlappender Treffer, stabiler Tie-Breaker | Platzhalter-Nummerierung und Transformation (§03 Transformation) |
| Gesamtentscheid je Textfeld und je Anfrage, Wert von `X-Privacy-Decision` | Herleitung des Grundentscheids aus `unknown_content` (Schnittstelle U1, Abschnitt 6) |
| Vertragsprüfung der Eingabe (R12) | Policy-Schema, Kompilierung, Konfliktregeln im Editor (Pakete Schema und Editor) |

## 2. Eingabe und Ausgabe

**Treffer** (validiert, aus Regel-Scanner und Klassifikator vereinigt, §03 Verarbeitungsstrategie 3):

| Feld | Typ | Bedeutung |
|---|---|---|
| `type` | String | Entitätstyp im Vokabular der Policy (`EMAIL`, `IBAN`, `CH_AHV`, `PERSON`, …) |
| `start`, `end` | Ganzzahl | Unicode-Codepoints, halboffen `[start, end)`, `0 <= start < end` |
| `source` | `rule` oder `model` | Herkunft; beeinflusst nur den Tie-Breaker (R5, R7) |
| `confidence` | Zahl in `[0, 1]` | Regel mit Prüfziffer: 1.0; Heuristik: eigene Konfidenz (§03 Detektion) |

**Policy** (effektive, kompilierte Momentaufnahme einer Version, INV-30): `rules[] {entity, action, threshold}`, `uncertain`, optional `platform_minimum {entity: action}`.

**Grundentscheid** `baseline_decision` ∈ {`allow`, `block`}: Ergebnis der Schnittstelle U1 (Abschnitt 6).

**Ausgabe:** `decision` ∈ {`allow`, `pseudonymize`, `redact`, `block`} und `segments[] {start, end, action, type}`, sortiert, disjunkt. Segmente mit `allow` entstehen nicht.

- **Annahme A1:** Hit-Typen und `rules[].entity` verwenden dasselbe Vokabular. Die Zuordnung Typ → Datenklasse (z. B. `EMAIL` → CONTACT) leistet der Typkatalog bzw. der Policy-Compiler, nicht die Auswertung.
- **Annahme A2:** Das Modellschema hat kein Konfidenzfeld (Klassifikator-Dokument G5). Die Engine setzt für Modelltreffer einen festen Wert je Kategorie. Gegenüber der Regelaktion kann Konfidenz nur verschärfen, nie abschwächen (R3). Bei einer Regel mit ALLOW entscheidet die Schwelle allerdings zwischen ALLOW und `uncertain`. Weil der Wert von der Engine kommt und nicht vom Modell, ist die selbst gemeldete Modellkonfidenz keine Freigabebedingung (PRV-033); die Spannung zu den Schwellen bleibt als GAP-RA-05 offen.

## 3. Semantikregeln

| Nr. | Regel | Bezug |
|---|---|---|
| R1 | `evaluate(policy, hits, baseline_decision)` ist eine reine Funktion: keine Ein-/Ausgabe, keine Uhr, kein Zufall, keine Mutation der Eingabe. Gleiche Eingabe als Menge ergibt dieselbe Ausgabe, unabhängig von der Reihenfolge der Treffer. | §03 Verarbeitungsstrategie 4 («deterministisch»); PRV-038 |
| R2 | Aktion eines Treffers: Regel mit `entity == type`. Gibt es keine solche Regel, ist die Aktion BLOCK (deny by default). Das gilt auch für unbekannte Typen. | Leitplanken «Deny by default»; §03 Datenklassen (UNKNOWN sonst BLOCK) |
| R3 | `confidence >= threshold` → Regelaktion. `confidence < threshold` → stärkere von Regelaktion und `policy.uncertain`. Ein Treffer unter der Schwelle wird nie verworfen. | §03 Policy-Format (`threshold`, `uncertain: block`); §03 Detektion (heuristischer Treffer); Annahme A4 (Abschnitt 8) |
| R4 | Ordnung BLOCK > REDACT > PSEUDONYMIZE > ALLOW. Danach Untergrenze: Aktion = stärkere von Aktion und `platform_minimum[type]`. | §03 Policy-Format; INV-31 (abschliessende Begrenzung bei der Auswertung) |
| R5 | Die Quelle (`rule`/`model`) ändert die Aktion nicht. Modelltreffer fügen Kandidaten hinzu; sie entfernen, verkürzen oder entschärfen keinen Regeltreffer. | §03 Verarbeitungsstrategie 3; INV-03; PRV-037 |
| R6 | Treffer mit Aktion über ALLOW, die sich transitiv überlappen (`a.start < b.end` und `b.start < a.end`), bilden einen Cluster. Angrenzende Spans (`a.end == b.start`) überlappen nicht. ALLOW-Treffer nehmen an keinem Cluster teil. | §03 Detektion («Überlappende Treffer deterministisch lösen») |
| R7 | Gewinner eines Clusters ist das Minimum nach dem Schlüssel: (1) Aktion absteigend, (2) Spanlänge absteigend, (3) `rule` vor `model`, (4) `start` aufsteigend, (5) `type` aufsteigend nach Codepoint, (6) `confidence` absteigend. | §03 Detektion («stärkste Aktion, dann längster Span, stabiler Tie-Breaker») |
| R8 | Je Cluster ein Segment: Span = Vereinigung aller Cluster-Spans, `action` und `type` vom Gewinner. Jeder Treffer über ALLOW liegt in genau einem Segment mit mindestens seiner Aktion. | §03 Transformation («anhand geprüfter Spans»); INV-03 |
| R9 | Gesamtentscheid eines Textfelds = stärkste Aktion aus `baseline_decision` und allen Trefferaktionen, auch der Treffer, die im Cluster unterliegen. | §03 Verarbeitungsstrategie 4; INV-03 (Monotonie) |
| R10 | Der Grundentscheid kommt von aussen (Schnittstelle U1). Ohne Treffer oder mit nur ALLOW-Treffern ist er der Gesamtentscheid. Die Auswertung setzt nie selbst einen Standardwert. | §03 Datenklassen UNKNOWN, Policy-Format `unknown_content`; PRV-009, PRV-039 |
| R11 | Mehrere Textfelder einer Anfrage und Eingabe/Ausgabe werden mit derselben Ordnung kombiniert (stärkste gewinnt). `X-Privacy-Decision` trägt diesen einen Wert in Kleinbuchstaben; ohne erreichten Entscheid fehlt der Header; bei Fehler nach dem Entscheid (502, 504, 500 nach Versand) trägt er den Entscheid der Eingabeprüfung. | §06 Response-Headers; api-vertrag 6.1 (API-ABW-06) |
| R12 | Verletzt die Eingabe den Vertrag (Feldmenge, Span, Quelle, Konfidenz, fehlende Regelliste, doppelte Regel, Schwelle ausserhalb `[0, 1]`, unbekannte Aktion, Grundentscheid ausserhalb `allow`/`block`), wirft die Funktion `ContractError` statt eines Entscheids. Der Aufrufer sperrt. | §03 Fail closed; INV-02 |

**Präzisierung zu R6/R8 (Annahme A3):** §03 nennt nur die Auswahl des Gewinners. Würde der unterlegene Teil einer Teilüberlappung unverändert bleiben, gingen Zeichen eines erkannten Treffers ungeschützt an den Anbieter. Deshalb deckt das Segment die Vereinigung ab. Das kann mehr Text ersetzen als nötig, nie weniger.

## 4. Entscheidungstabellen

Maschinenlesbar: `spikes/policy/policy-evaluation/decision-table.json`. Der Prototyp prüft seine Funktionen gegen diese Datei.

### 4.1 Aktion eines Treffers (R2 bis R4)

| Regel für `type` | Konfidenz | Aktion vor Untergrenze |
|---|---|---|
| keine | beliebig | BLOCK |
| vorhanden | `>= threshold` | `rule.action` |
| vorhanden | `< threshold` | stärkere von `rule.action` und `uncertain` |

Danach gilt die Untergrenze `platform_minimum[type]`, falls gesetzt.

### 4.2 Überlappung: Aktion A × Aktion B → Segmentaktion (R6 bis R8)

| A \ B | BLOCK | REDACT | PSEUDONYMIZE | ALLOW |
|---|---|---|---|---|
| **BLOCK** | BLOCK | BLOCK | BLOCK | BLOCK |
| **REDACT** | BLOCK | REDACT | REDACT | REDACT |
| **PSEUDONYMIZE** | BLOCK | REDACT | PSEUDONYMIZE | PSEUDONYMIZE |
| **ALLOW** | BLOCK | REDACT | PSEUDONYMIZE | ALLOW (kein Segment) |

Bei gleicher Aktion entscheiden Spanlänge und Tie-Breaker (R7) über den `type` des Segments, nicht über die Aktion. Ein ALLOW-Treffer ändert ein Segment nie; die Zeile ALLOW zeigt, dass das andere Segment unverändert bleibt.

### 4.3 Menge der Trefferaktionen → Gesamtentscheid (R9, R10)

| Trefferaktionen | Grundentscheid `allow` | Grundentscheid `block` |
|---|---|---|
| {} (kein Treffer) | allow | block |
| {ALLOW} | allow | block |
| {PSEUDONYMIZE}, {PSEUDONYMIZE, ALLOW} | pseudonymize | block |
| {REDACT}, {REDACT, ALLOW}, {REDACT, PSEUDONYMIZE}, {REDACT, PSEUDONYMIZE, ALLOW} | redact | block |
| jede Menge mit BLOCK (8 Mengen) | block | block |

Die JSON-Datei listet alle 16 Teilmengen einzeln. Der Wert von `X-Privacy-Decision` für die Eingabeprüfung ist genau diese Spalte (R11); bei Erfolg kommt die Ausgabeprüfung hinzu (api-vertrag 6.1).

### 4.4 Stabiler Tie-Breaker als totale Ordnung

Der Schlüssel aus R7 ist ein Tupel aus Ganzzahlen, Strings und Zahlen. Tupelvergleich ist eine totale Ordnung. Zwei Treffer mit gleichem Schlüssel stimmen in Aktion, `start`, `end` (aus Länge und Start), Quelle, Typ und Konfidenz überein; sie sind für die Ausgabe ununterscheidbar (Fall pe-28 zeigt das Duplikat Regel/Modell, pe-31 die reine Konfidenzdifferenz). Die Clusterbildung sortiert vor dem Durchlauf nach `(start, end)` plus Schlüssel. Damit hängt das Ergebnis nicht von der Eingabereihenfolge ab. Belegt durch den Permutationstest (Abschnitt 7).

Jeder der Schlüssel 1 bis 5 entscheidet in mindestens einem Fall; ohne ihn ändert sich das Ergebnis (Prüfgruppe `tie-breaker`): Schlüssel 1 pe-16, Schlüssel 2 pe-34, Schlüssel 3 pe-19, Schlüssel 4 pe-29, Schlüssel 5 pe-13. Schlüssel 6 ist in der Ausgabe nicht sichtbar, weil Segmente keine Konfidenz tragen (pe-31); er macht die Ordnung nur total.

## 5. Regeltreffer werden durch Modelltreffer nie abgeschwächt

| Fall | Regeltreffer | Modelltreffer | Ergebnis |
|---|---|---|---|
| pe-14 | IBAN, REDACT | PERSON, identischer Span | ein Segment REDACT, Typ IBAN |
| pe-16 | IBAN, REDACT | PERSON, längerer Span umschliesst | Segment über Vereinigung, REDACT |
| pe-18 | IBAN, REDACT | PERSON, Teilüberlappung | Segment über Vereinigung, REDACT |
| pe-21 | IBAN, REDACT | ORG (Regel ALLOW), umschliesst | IBAN bleibt REDACT, ORG ohne Segment |
| pe-22 | CH_AHV, BLOCK | PERSON, Konfidenz 0.99 | BLOCK |
| pe-23 | EMAIL, PSEUDONYMIZE | ORG (ALLOW), identischer Span | PSEUDONYMIZE |

Zusätzlich prüft der Property-Test in 1000 Zufallsfällen: Der Gesamtentscheid aller Treffer ist nie schwächer als der Entscheid nur der Regeltreffer, und jeder Treffer über ALLOW liegt in genau einem Segment mit mindestens seiner Aktion.

## 6. Schnittstelle U1: Grundentscheid bei fehlenden Treffern und `unknown_content`

Die Spezifikation lässt offen, was «unklassifizierter Inhalt» und «freigegebener Low-Risk-Anwendungsfall» sind (PRV-009, PRV-039: GAP). Eine trefferlose Anfrage beweist keine Anonymität (§03 Verarbeitungsstrategie). Dieses Paket entscheidet die Frage nicht, sondern trennt sie ab:

| Element | Festlegung |
|---|---|
| Schnittstelle | `baseline_decision` ∈ {`allow`, `block`}, Pflichtparameter von `evaluate()` |
| Quelle | ausserhalb der Auswertung, aus `policy.unknown_content` und dem freigegebenen Anwendungsfall der Route bzw. des Servicekontos |
| Kein Default | fehlt der Parameter oder hat er einen anderen Wert, gilt R12 (`ContractError`, Sperre) |
| Wirkung | Untergrenze des Gesamtentscheids (R9); bei `block` sperren auch Anfragen mit nur PSEUDONYMIZE-Treffern (Fall pe-30) |
| Testfälle | pe-01 (kein Treffer, `allow`), pe-02 (kein Treffer, `block`), pe-27 (nur ALLOW-Treffer), pe-30 |

Siehe Offener Punkt OP-PE-01.

## 7. Prototyp und Ergebnis

| Datei | Inhalt |
|---|---|
| `spikes/policy/policy-evaluation/evaluate.py` | Referenzauswertung (R1 bis R12) und alle Prüfungen, nur Standardbibliothek |
| `spikes/policy/policy-evaluation/cases.jsonl` | 34 Fälle (JSON Lines, UTF-8): `id`, `text`, `policy`, `baseline_decision`, `hits`, `expect {decision, header, segments}`, `tags`, `note` |
| `spikes/policy/policy-evaluation/decision-table.json` | Tabellen 4.1 bis 4.3, Tie-Breaker-Schlüssel, Grundentscheid |

Abdeckung der Pflichtfälle: kein Treffer (pe-01, pe-02), Treffer ohne Regel (pe-08 PHONE, pe-09 ADDRESS), identische Spans mit verschiedenen Typen (pe-12, pe-13, pe-14, pe-22, pe-23), verschachtelt (pe-15, pe-16, pe-21, pe-34), teilüberlappend (pe-17, pe-18, pe-29), Kette (pe-19), angrenzend (pe-20), Schwelle (pe-24 bis pe-26), Plattform-Minimum (pe-33), acht Treffer (pe-32).

**Format der Testfälle:** Charter §10 Regel 7 beschreibt Erkennungsvektoren (`expect` als Liste von `{type, start, end}`). Die Auswertung prüft zusätzlich Entscheid und Header; `expect` ist hier deshalb ein Objekt, dessen `segments` die Felder `type`, `start`, `end` (Codepoints, halboffen) um `action` ergänzen. Die übrigen Pflichtfelder (`id`, `text`, `tags`, `note`) sind vorhanden.

Prüfumfang: Tabellen gegen Funktionen; jeder Fall gegen `expect`; Permutationstest (alle Reihenfolgen bei höchstens 6 Treffern, sonst 200 Zufallsreihenfolgen mit festem Seed); Wirksamkeit der Tie-Breaker-Schlüssel 1 bis 5 (Abschnitt 4.4); Property-Test mit 1000 Zufallsfällen (Monotonie Regel → alle Treffer, Abdeckung, Disjunktheit, Reihenfolge, keine Mutation); 14 Vertragsverletzungen müssen `ContractError` werfen.

Synthetische Daten: Namen erfunden, E-Mail nur `example.test`, Telefon `044 000 00 00`. Die IBAN `CH50 0000 0000 1234 5678 9` ergibt MOD-97 = 1, die AHV-Nummer `756.1234.5678.97` hat die EAN-13-Prüfziffer 7 (beides am 15.12.2026 nachgerechnet). Das «Kennwort» hat kein Schlüsselformat.

Befehl und Ergebnis (ausgeführt am 15.12.2026 nach der Prüfkorrektur, Python 3.13.18, Laufzeit rund 0.2 s):

```text
$ cd spikes/policy/policy-evaluation && python3 -B evaluate.py
cases: 34
permutations evaluated: 277
checks table: 99
checks case: 163
checks permutation: 277
checks tie-breaker: 5
checks property: 11262
checks contract: 14
failures: 0
RESULT: PASS
```

## 8. Verhältnis zur Spezifikation

| Punkt | Einordnung |
|---|---|
| Vereinigung der Spans im Cluster (R6, R8) | Annahme A3, präzisiert §03 Detektion; keine Abweichung |
| Schwelle als Grenze sicher/unsicher, nie Verwerfen (R3) | Annahme A4: Lesart von `threshold` zusammen mit `uncertain: block`; Wirkung auf falsch positive Sperren im Benchmark messen |
| Typ ohne Regel → BLOCK, auch wenn eine Klassenregel denkbar wäre (R2) | Annahme A1; ob Klassenregeln (`CONTACT`) Typen (`EMAIL`) abdecken, regelt der Compiler (OP-PE-02) |
| Grundentscheid als Pflichtparameter (R10) | keine Festlegung der offenen Frage, nur Schnittstelle |
| `X-Privacy-Decision` (R11) | übernommen aus api-vertrag 6.1, keine Änderung |
| Wertebereich der Policy | Die Auswertung ist für eine Obermenge von Schema v1 (`policy-schema.md`) definiert: alle vier Werte für `uncertain`, beliebige Typnamen, leere Regelliste. pe-21, pe-23, pe-27, pe-32 (Typ `ORG` mit ALLOW) und pe-25 (`uncertain: pseudonymize`) liegen ausserhalb von Schema v1 und belegen nur die Semantik. Im Betrieb erhält `evaluate()` nur schemagültige Policies (`policy-schema.md` OP-5, Option a) |

Änderungsvorschläge an der Master-Spezifikation: keine.

## 9. Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-PE-01 | Grundentscheid bei Anfrage ohne Treffer (bzw. nur ALLOW-Treffer) und `unknown_content: block_unless_approved_low_risk_use_case` | A: immer `block`, bis ein Low-Risk-Anwendungsfall modelliert ist. B: `allow` für Routen mit freigegebenem Anwendungsfall (Attribut an Route oder Servicekonto). C: `allow` generell (verworfen, widerspricht §03 UNKNOWN). | A für das Demo nicht praktikabel, weil jede harmlose Anfrage sperrt; daher B mit explizitem Freigabeattribut, Entscheid durch Owner LeLu KLG und Privacy Owner; bis dahin bleibt U1 Pflichtparameter ohne Default |
| OP-PE-02 | Decken Klassenregeln (`CONTACT`) Typen (`EMAIL`, `PHONE`) ab? | A: Compiler expandiert Klassenregeln in Typregeln (Auswertung bleibt R2). B: Auswertung sucht Typ, dann Klasse. | A; die Auswertung bleibt einfach und prüfbar. Schema v1 lehnt Klassennamen als Regelziel heute ab (`policy-schema.md` OP-3) |
| OP-PE-03 | Konfidenz für Modelltreffer ohne Konfidenzfeld (A2) | A: fester Wert 1.0. B: kalibrierter Wert je Kategorie aus dem Benchmark. | B nach Benchmark, bis dahin A |
| OP-PE-04 | Gilt `unknown_content` auch für den Resttext einer Anfrage mit Treffern? | A: nein; die Quelle von U1 liefert `block` nur, wenn kein Treffer über ALLOW vorliegt. B: ja; die Quelle von U1 liefert `block` unabhängig von Treffern. `evaluate()` rechnet in beiden Fällen gleich (R9: Grundentscheid ist Untergrenze); die Wahl liegt ausschliesslich bei der Quelle von U1. | Mit OP-PE-01 entscheiden |
| OP-PE-05 | Wirkung von R3 (Schwelle → `uncertain`) auf die Rate falsch positiver Sperren | Messung im Erkennungsbenchmark | vor Festlegung der Schwellen messen, nicht Schwellen lockern (§10 Erkennungsbenchmark) |

Auswirkung auf das Backlog: POL-01 übernimmt R1 bis R12 und die Fälle aus `cases.jsonl` als Unit- und Property-Tests (Markierung INV-03, INV-31); OP-PE-01 ist Voraussetzung für die Demo-Richtlinie.
