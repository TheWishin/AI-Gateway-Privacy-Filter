# Spannenmodell und Zusammenführung überlappender Funde

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §03 Detektion (letzter Punkt), §03 Policy-Format (Aktionsrangfolge), §03 Verarbeitungsstrategie Punkt 3, §03 Fail closed, §10 T02 und T17; Team-Charter §3 Leitplanke 1

Rolle: Senior-Entwickler für die Datenschutz-Pipeline. Prototyp: `spikes/pipeline/spannen-zusammenfuehrung/` (Wegwerfcode, kein Produktcode).

## 1. Zweck und Einordnung

Der Baustein nimmt die validierten Funde des Rule Scanners und des lokalen Klassifizierers entgegen, nachdem die Policy jedem Fund eine Aktion zugeordnet hat. Er liefert eine überlappungsfreie, sortierte Segmentliste für Platzhaltervergabe und Transformation oder einen Block.

```mermaid
flowchart LR
  R[Rule Scanner] --> V[Validierung Funde]
  M[Lokaler Klassifizierer] --> V
  V --> P[Policy: Aktion je Fund]
  P --> Z[Zusammenführung: dieser Baustein]
  Z -->|Segmente| T[Platzhalter + Transformation]
  Z -->|BLOCK oder Fehlercode| X[kein Egress]
```

Grundsätze:

1. Der Baustein sieht den Text nicht. Er erhält nur die Funde und die Textlänge in Unicode-Codepoints.
2. Er ist eine reine Funktion: keine Netz-, Datei- oder Log-Seiteneffekte, gleiche Eingabe ergibt gleiche Ausgabe.
3. Er entscheidet keine Aktion neu. Er löst nur Überlappungen auf und wählt dabei nie eine schwächere Aktion.

## 2. Eingabe: Spannenmodell

| Feld | Typ | Wertebereich | Bemerkung |
|---|---|---|---|
| `type` | Zeichenkette | `SECRET`, `HIGH_RISK`, `CH_ID`, `FINANCIAL`, `CONTACT`, `PERSON`, `CONFIDENTIAL` | Datenklassen §03 ohne `UNKNOWN` (Annahme A2) |
| `source` | Zeichenkette | `rule`, `model` | Herkunft des Fundes |
| `action` | Zeichenkette | `BLOCK`, `REDACT`, `PSEUDONYMIZE`, `ALLOW` | von der Policy zugeordnet (Annahme A1) |
| `start` | Ganzzahl | `0 ≤ start < end` | Codepoint-Offset im Originaltext, inklusiv |
| `end` | Ganzzahl | `end ≤ text_length` | exklusiv, halboffen `[start, end)` |
| `confidence` | Zahl | `[0, 1]` | nur als letzter Tie-Breaker K6; keine Freigabebedingung (§03) |

Zusätzlich: `text_length` (Ganzzahl, `0 ≤ text_length ≤ 65536`, Annahme A5). Ein Fund hat genau diese sechs Felder. Ein Feld mit Textwert (zum Beispiel `value`) ist verboten und sperrt (V4).

## 3. Ausgabe

| Feld | Inhalt |
|---|---|
| `decision` | stärkste Aktion über alle Funde; `ALLOW` bei leerer Fundmenge; `BLOCK` bei jedem Fehler |
| `segments` | Liste von `{start, end, action, type, source}`, aufsteigend sortiert, disjunkt; leer bei Fehler |
| `error` | `null` oder ein fester Fehlercode aus Abschnitt 8 |

Bei `decision = BLOCK` ohne Fehler bleiben die Segmente vollständig berechnet (für Kategorienzählung). Der Aufrufer darf dann weder transformieren noch senden.

## 4. Algorithmus

| Schritt | Regel |
|---|---|
| S1 | Eingabe nach Abschnitt 8 validieren. Erster Verstoss: Block mit Fehlercode, keine Teilergebnisse. |
| S2 | `decision` = Maximum der Aktionen nach Rang `BLOCK (3) > REDACT (2) > PSEUDONYMIZE (1) > ALLOW (0)`. |
| S3 | Schützende Funde (Aktion ≠ ALLOW) nach `(start, end, Schlüssel K1–K6)` sortieren und zu Clustern transitiv überlappender Spannen vereinigen. Überlappung heisst `b.start < a.end` (echte Schnittmenge; Berühren ist keine Überlappung). Je Cluster ein Segment: Ausdehnung = Vereinigung, Aktion, Typ und Quelle = Gewinner nach Tabelle 5. Da K1 die stärkste Aktion wählt, ist die Segmentaktion das Maximum im Cluster. |
| S4 | ALLOW-Funde unter sich genauso clustern, dann die schützenden Segmente aus S3 abziehen. Die Reste füllen nur Lücken. |
| S5 | Segmente aus S3 und S4 nach Start sortieren. Benachbarte Segmente mit `a.end = b.start`, gleicher Aktion und gleichem Typ zusammenfassen; Quelle `rule`, falls eines der beiden `rule` ist. |
| S6 | Laufzeit-Selbstprüfung (INV-SPM-12). Verstoss: Block mit `INTERNAL_INVARIANT`. |

Aufwand: Sortieren O(n log n), Selbstprüfung O(n log n) mit binärer Suche. Kein Schritt hängt von der Textlänge ab.

## 5. Tie-Breaker als Totalordnung

Der kleinste Schlüssel gewinnt die Beschriftung eines Clusters (Aktion, Typ, Quelle). Die Ausdehnung hängt nie vom Tie-Breaker ab.

| Rang | Schlüssel | Richtung | Quelle der Regel |
|---|---|---|---|
| K1 | Rang der Aktion | absteigend (stärkste zuerst) | §03 «stärkste Aktion» |
| K2 | Quelle | `rule` vor `model` | Leitplanke «Modell hebt Regeltreffer nie auf»; Änderungsvorschlag CP-1 |
| K3 | Länge `end − start` | absteigend | §03 «dann längster Span» |
| K4 | `start` | aufsteigend | stabiler Tie-Breaker |
| K5 | `type` | aufsteigend nach Codepoint | stabiler Tie-Breaker |
| K6 | `confidence` | absteigend | vervollständigt die Ordnung |

Begründung der Totalität: K3 und K4 legen `end` fest. Zwei Funde mit gleichen K1 bis K6 stimmen in allen sechs Feldern überein und sind damit identisch. Da K1 bis K5 bereits Aktion, Typ und Quelle bestimmen, beeinflusst die selbst gemeldete Konfidenz das Ergebnis nie.

## 6. Entscheidungstabelle für Überlappung und Angrenzung

| Nr. | Lage | Aktionen | Ausdehnung | Aktion | Typ / Quelle | Vektor |
|---|---|---|---|---|---|---|
| E1 | teilweise Überlappung | beide schützend, verschieden | vereinigen | stärkere | Gewinner K1 (Fund der stärkeren Aktion) | SPM-09 |
| E2 | teilweise Überlappung | beide schützend, gleich | vereinigen | gleich | K2, dann K3 bis K5 | SPM-08 |
| E3 | verschachtelt | beide schützend | äussere Spanne | stärkere | Gewinner K1 bis K5 | SPM-04, SPM-06 |
| E4 | gleiche Spanne, anderer Typ | gleich | unverändert | gleich | Regel vor Modell, sonst K5 | SPM-07, SPM-16 |
| E5 | Kette A–B–C, A und C disjunkt | schützend | ein Segment über alle | Maximum | Gewinner im Cluster | SPM-10 |
| E6 | Überlappung | schützend und ALLOW | teilen: schützender Teil unverändert, ALLOW nur im Rest | je Teil | je Teil | SPM-05 |
| E7 | Überlappung | beide ALLOW | vereinigen | ALLOW | Gewinner K2 bis K5 | SPM-17 |
| E8 | angrenzend (`a.end = b.start`) | gleich, gleicher Typ | zusammenfassen | gleich | gleich; Quelle `rule`, falls eine Regel beteiligt | SPM-11 |
| E9 | angrenzend | verschieden oder anderer Typ | getrennt lassen | je Segment | je Segment | SPM-12, SPM-13 |
| E10 | identische Duplikate | gleich | ein Segment | gleich | gleich | SPM-15 |

Begründete Wahl «vereinigen» statt «teilen» unter schützenden Funden (E1, E2, E5):

| Kriterium | Teilen an jeder Grenze | Vereinigen (gewählt) |
|---|---|---|
| Schutz je Codepoint | erfüllt | erfüllt, teils stärker als nötig |
| Teilstücke einer Entität | entstehen (`[REDACTED]` plus Rest eines Namens als eigener Platzhalter) | entstehen nicht |
| Platzhalterkonsistenz §03 | gebrochen: ein Namensfragment erhält einen anderen Platzhalter als der volle Name an anderer Stelle | ein Platzhalter je Segment |
| Grenzinformation an den Anbieter | Lage der inneren Grenze wird sichtbar | nicht sichtbar |
| Kosten | weniger Übermaskierung | mehr Übermaskierung (Fehler in sichere Richtung) |
| Konsistenz | weicht vom Policy-Spike ab | entspricht `spikes/policy/policy-evaluation/evaluate.py` (R6) |

ALLOW-Funde werden dagegen geteilt (E6): Ein ALLOW-Fund darf ein schützendes Segment weder erweitern noch abschwächen. Würde ein langer ALLOW-Modellfund mitvereinigt, könnte ein erfundener Fund grosse Textteile eskalieren, ohne dass ein Schutzgrund vorliegt.

Annahme A7 (Folgen für die Platzhalterzählung): Je Segment mit `PSEUDONYMIZE` entsteht genau ein Platzhalter mit dem Typ des Segments, je Segment mit `REDACT` genau ein `[REDACTED]`, ALLOW-Segmente bleiben unverändert. Vereinigung (E1, E2, E5) und Zusammenfassung (E8) können zwei Entitäten zu einem Platzhalter verschmelzen. Die Platzhalterzahl ist daher kleiner oder gleich der Zahl der Eingangsfunde und keine Entitätenzählung. Die Kategorienzählung im Audit (§04) zählt Segmente je Typ, nicht Eingangsfunde. Gleiche Entität, gleicher Platzhalter regelt das Paket Platzhaltervergabe.

## 7. Invarianten

| ID | Aussage | Nachweis im Selbsttest |
|---|---|---|
| INV-SPM-01 | Segmente sind nicht leer, aufsteigend sortiert, paarweise disjunkt, liegen in `[0, text_length]` und sind kanonisch (keine angrenzenden Nachbarn mit gleicher Aktion und gleichem Typ). | Eigenschaftstest, 5000 Mengen |
| INV-SPM-02 | Die Vereinigung der Segmente ist genau die Vereinigung aller Eingangsspannen: nichts fehlt, nichts kommt hinzu. | Eigenschaftstest je Codepoint |
| INV-SPM-03 | Jeder Codepoint, den ein Fund mit Aktion ≠ ALLOW bedeckt, ist von einem Segment mit Aktion ≠ ALLOW bedeckt. | folgt aus -04, je Codepoint geprüft |
| INV-SPM-04 | Die Aktion je Codepoint ist nie schwächer als die stärkste Eingangsaktion an dieser Stelle. | Eigenschaftstest je Codepoint |
| INV-SPM-05 | Modell hebt Regeltreffer nie auf: Jeder Regelfund mit Aktion ≠ ALLOW liegt vollständig in genau einem Segment, dessen Aktion mindestens so stark ist. Ist sie gleich stark, stammt die Beschriftung aus einem Regelfund (`source = rule`). | 10 benannte Gegenbeispielversuche, je in zwei Reihenfolgen; 2000 Zufallsmengen |
| INV-SPM-06 | `decision` ist das Maximum aller Eingangsaktionen; ein einziger BLOCK-Fund ergibt BLOCK. | Eigenschaftstest, Vektor SPM-14 |
| INV-SPM-07 | Schützende Segmente sind die Zusammenhangskomponenten des Überlappungsgraphen, beschriftet mit dem Gewinner nach Tabelle 5, danach nach S5 zusammengefasst. | Vergleich mit unabhängigem Referenzverfahren (Union-Find plus Codepoint-Beschriftung) |
| INV-SPM-08 | Das Ergebnis hängt nicht von der Reihenfolge der Eingangsfunde ab. | 3 Mischungen plus Umkehrung je Menge; alle Permutationen für 200 Mengen mit 2 bis 5 Funden |
| INV-SPM-09 | Monotonie: Zusätzliche Modellfunde senken die Aktion an keinem Codepoint. Reine ALLOW-Modellfunde verändern die schützenden Segmente nicht. | 2000 Paare «nur Regeln» gegen «Regeln plus Modell» |
| INV-SPM-10 | Inhaltsfreiheit: Der Baustein erhält keinen Text; Ausgabe und Fehlercodes enthalten nur Offsets, Aufzählungswerte und feste Codes. | Fehlercodes `[A-Z_]+`; Feld `value` sperrt (SPM-E11) |
| INV-SPM-11 | Fail closed: Jeder Validierungsfehler ergibt `BLOCK`, leere Segmentliste und genau einen Fehlercode. | 28 Fehlerfälle plus 12 Vektoren |
| INV-SPM-12 | Laufzeitprüfung von -01 (Sortierung, Bereich), -04 und -05 je Fund vor der Rückgabe; Verstoss sperrt mit `INTERNAL_INVARIANT`. | Gegenprobe mit Mutanten (Abschnitt 10) |

## 8. Validierung und Fehlerverhalten

Prüfreihenfolge V1 bis V10, der erste Verstoss gilt. Ein einziger ungültiger Fund sperrt die ganze Menge (SPM-E12): Es gibt kein Weglassen, Kürzen oder Reparieren.

| Nr. | Prüfung | Fehlercode |
|---|---|---|
| V1 | `text_length` ganzzahlig (kein Wahrheitswert), `0 ≤ text_length ≤ 65536` | `TEXT_LENGTH_INVALID` |
| V2 | Funde als Liste | `FINDINGS_NOT_LIST` |
| V3 | höchstens 10 000 Funde (Annahme A6) | `TOO_MANY_FINDINGS` |
| V4 | Fund ist ein Objekt mit genau den sechs Feldern | `FINDING_NOT_OBJECT`, `FINDING_FIELDS` |
| V5 | `type` bekannt, exakte Schreibweise | `TYPE_UNKNOWN` |
| V6 | `source` bekannt | `SOURCE_UNKNOWN` |
| V7 | `action` bekannt, exakte Schreibweise (Grossbuchstaben) | `ACTION_UNKNOWN` |
| V8 | `start`, `end` ganzzahlig (kein Wahrheitswert, keine Gleitkommazahl, keine Zeichenkette) | `OFFSET_NOT_INTEGER` |
| V9 | `start < end`; dann `start ≥ 0` und `end ≤ text_length` | `SPAN_EMPTY_OR_INVERTED`, `SPAN_OUT_OF_RANGE` |
| V10 | `confidence` Zahl in `[0, 1]`, kein NaN, kein Wahrheitswert | `CONFIDENCE_INVALID` |
| S6 | Laufzeitprüfung nach der Zusammenführung | `INTERNAL_INVARIANT` |

Der Aufrufer bildet jeden Code auf `503 PRIVACY_UNAVAILABLE` beziehungsweise einen Block nach §06 ab und schreibt nur den Code ins Audit, nie Offsets mit Textbezug oder Werte.

## 9. Randfälle

| Randfall | Verhalten | Vektor / Test |
|---|---|---|
| keine Funde | `segments = []`, `decision = ALLOW`; das ist keine Freigabe (Annahme A8) | SPM-01 |
| Text der Länge 0 mit Fund | jeder Fund liegt ausserhalb, Block | Fehlerfall `SPAN_OUT_OF_RANGE` |
| Fund über den ganzen Text | ein Segment `[0, text_length)` | SPM-05 (ALLOW) |
| Zeichen ausserhalb der BMP | zählt als ein Codepoint; UTF-16-Offsets wären falsch | SPM-19 |
| erfundene Spanne über das Textende | Block, keine Kürzung auf die Textlänge | SPM-E03 |
| widersprüchlicher Typ auf gleicher Spanne | Regeltyp bei gleicher Aktion; stärkere Aktion gewinnt immer | SPM-07, SPM-18 |
| stärkerer Modellfund über Regelfund | Eskalation erlaubt (BLOCK), Abschwächung nie | SPM-18 |
| viele kurze ALLOW-Stücke über einem Regelfund | Regelsegment unverändert | Gegenbeispielversuch im Selbsttest |
| feiner Typ (`EMAIL`) ohne Abbildung | Block `TYPE_UNKNOWN` | SPM-E06 |
| mehrere Textfelder einer Anfrage | je Feld getrennt zusammenführen; Gesamtentscheid als Maximum (Policy-Spike R11) | ausserhalb dieses Bausteins |

## 10. Prototyp und Selbsttest

Dateien: `spikes/pipeline/spannen-zusammenfuehrung/span_merge.py` (nur Standardbibliothek) und `vectors.jsonl` (31 Vektoren, Format nach Charter §10 Regel 7, erweitert um `findings`, `expect_decision`, `expect_error`; `expect` enthält zusätzlich `action` und `source`). Alle Daten sind synthetisch: Testdomain `example.test`, fiktive Telefonnummer `+41 79 000 00 00`, AHV-Nummer `756.1234.5678.97` mit nachgerechneter EAN-13-Prüfziffer, IBAN `CH52 0000 0000 0123 4567 8` mit Bankleitzahl `00000` und nachgerechnetem MOD-97. Der Selbsttest prüft beide Prüfziffern bei jedem Lauf erneut.

Inhalt des Selbsttests: Vektoren, 28 Fail-closed-Fälle, Gegenbeispielversuche zu INV-SPM-05, Tie-Breaker-Tabelle Zeile für Zeile, 5000 Zufallsmengen (Seed 20261214) mit INV-SPM-01 bis -08, 2000 Monotoniepaare (Seed 20261215), vollständige Permutationen für 200 Mengen (Seed 20261216). Die Zufallsmengen ziehen Grenzen teils aus einem kleinen gemeinsamen Raster, damit Gleichstände, Duplikate und Angrenzungen häufig vorkommen.

Befehl und tatsächliche Ausgabe (14.12.2026, Python 3.13.18 der Entwicklungsumgebung; Laufzeit schwankt zwischen Läufen um Hundertstelsekunden):

```text
$ cd spikes/pipeline/spannen-zusammenfuehrung && python3 span_merge.py; echo "exit=$?"
vectors: 31 rows
vectors              154 checks
fail_closed           29 checks
rule_precedence       21 checks
tie_breaker          442 checks
prop               45000 checks
perm               20000 checks
model_monotonic     8579 checks
perm_exhaustive      200 checks
budget                 1 checks
elapsed: 0.92 s (seeds 20261214, 20261215, 20261216)
RESULT: OK
exit=0
```

Gegenprobe (nicht im Repo): Fünf absichtlich eingebaute Fehler in einer Kopie ausserhalb des Repos wurden alle erkannt (Exit-Code 1): K2 hinter K3 verschoben (3055 Fehlschläge), Berühren als Überlappung gewertet (700), ALLOW-Reste weggelassen (9336), Gesamtentscheid als Minimum (6116), Zusammenfassen ohne Typvergleich (230).

## 11. Annahmen

| ID | Annahme | Folge bei Abweichung |
|---|---|---|
| A1 | Die Aktion je Fund ordnet die Policy vorher zu (Schwellen, `uncertain`, Deny by default, siehe Policy-Spike R2/R3). Der Baustein liest keine Schwellen. | Schnittstelle um Policy erweitern |
| A2 | Typen sind die sieben Datenklassen §03 ohne `UNKNOWN`, wie im Klassifizierer-Ausgabeschema (dort A2). Feine Typen (`EMAIL`, `IBAN`) bildet der Rule Scanner vorher auf die Klasse ab. | Typliste parametrierbar (`known_types`), siehe OP-2 |
| A3 | Offsets beziehen sich auf den Originaltext; die Rückrechnung aus der NFKC-Analyseansicht leistet das Paket Normalisierung. Mappingfehler sperren dort. | sonst falsche Transformation |
| A4 | Zusammenführung je Textfeld; Platzhalter über Nachrichten hinweg regelt das Paket Platzhaltervergabe. | keine |
| A5 | Obergrenze 65 536 Codepoints, abgeleitet vom Bodylimit 64 KiB (§02, §06). | Grenze konfigurierbar |
| A6 | Obergrenze 10 000 Funde je Feld als Schutz gegen Ressourcenerschöpfung; Wert ungemessen. | im Performance-Paket messen |
| A7 | Platzhalterzählung je Segment (Abschnitt 6). | Abstimmung mit Platzhaltervergabe |
| A8 | Eine leere Fundmenge ergibt hier `ALLOW`. Grundentscheid für nicht klassifizierten Inhalt (`UNKNOWN`) und Sprachprüfung trifft die Policy (Policy-Spike R9/R10). | keine |

## 12. Änderungsvorschläge

**CP-1 (Änderungsvorschlag): Quelle vor Länge im Tie-Breaker.** §03 nennt «stärkste Aktion, dann längster Span, stabiler Tie-Breaker». Der Policy-Spike setzt «Regel vor Modell» erst an dritte Stelle (R7). Dieser Entwurf setzt die Quelle an zweite Stelle (K2).

- Begründung: Mit der Reihenfolge der Spezifikation kann ein erfundener, längerer Modellfund gleicher Aktion den Typ und die Quelle eines Regeltreffers überschreiben (Beispiel SPM-08: Telefonnummer als `PERSON` beschriftet). Das widerspricht der Leitplanke «das Modell kann einen Regeltreffer niemals aufheben», die nach Charter §3 Punkt 8 vor Produktregeln gilt.
- Wirkung: Nur Typ und Quelle der Beschriftung ändern sich. Ausdehnung und Aktion sind nach Abschnitt 4 unabhängig vom Tie-Breaker. Die Mutantenprobe zeigt, dass die Reihenfolge der Spezifikation INV-SPM-05 verletzt.
- Bedarf: Abgleich mit dem Policy-Spike (R7) und Entscheid per ADR (OP-1).

## 13. Auswirkungen auf das Backlog

- PRIV-01 / PRIV-02: Baustein `merge_findings` mit INV-SPM-01 bis -12 als Eigenschaftstests in `tests/unit` übernehmen (nach Phasentor, per Pull Request).
- T02 und T17: Vektoren SPM-04 bis SPM-09, SPM-18, SPM-19 und SPM-E03 als Fixtures in die Testfälle aufnehmen.
- Demo D1 (Charter §13): Der Prototyp deckt die Zusammenführung für «BLOCK > REDACT > PSEUDONYMIZE > ALLOW» vollständig ab und ist ohne Fremdpakete übertragbar.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Reihenfolge Quelle und Länge im Tie-Breaker | (a) K2 Quelle vor Länge wie hier (CP-1); (b) Reihenfolge der Spezifikation wie Policy-Spike R7 | (a); Policy-Spike angleichen, ADR |
| OP-2 | Typgranularität | (a) sieben Datenklassen; (b) feine Typen (`EMAIL`, `IBAN`) für Platzhalter wie `[EMAIL_1]` in §03 | (a) für D1; (b) nur mit gemeinsamer Abbildungstabelle Klassifizierer, Rule Scanner und Policy |
| OP-3 | Angrenzende Funde gleichen Typs (E8) können zwei Personen zu einem Platzhalter verschmelzen | (a) zusammenfassen wie hier; (b) nur bei gleicher Quelle zusammenfassen | (a); Fehler in sichere Richtung, Wirkung auf Lesbarkeit im Demo beobachten |
| OP-4 | Übermaskierung durch lange erfundene Modellspannen in Vereinigungsketten | (a) hinnehmen; (b) Höchstlänge für Modellspannen in der Klassifizierer-Validierung, Überschreitung sperrt | (b) im Klassifizierer-Paket prüfen; Messung im Local-AI-Spike |
| OP-5 | Schreibweise der Aktionen an der Schnittstelle | (a) Grossbuchstaben wie hier; (b) Kleinbuchstaben wie Policy-Format §03 | eine Schreibweise im kanonischen Vertrag festlegen; Abbildung nur an der Policy-Grenze |
