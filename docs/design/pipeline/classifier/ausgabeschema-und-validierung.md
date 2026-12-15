# Lokaler Klassifikator: Ausgabeschema des Modells und strikte Validierung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §03 (Lokaler KI-Classifier, Verarbeitungsstrategie, Fail closed), §04 (Audit und Fehler), §06 (Fehlervertrag), §10 (T16, T17, T18); INV-LAI-01, -04, -07, -08; GAP-LAI-09, GAP-LAI-10; HYP-LAI-16

Grundlage ist `docs/architecture/lokale-ki-architektur.md` (Abschnitte 6, 8, 9, 14). Dieses Dokument wiederholt sie nicht, sondern legt das Ausgabeschema in der Zitat-Variante und die Prüfkette der Engine fest. Die Auflösung der Zitate auf Textpositionen, die Aufteilung langer Texte und die Vereinigung mit Regeltreffern sind eigene Arbeitspakete.

## 1. Geltungsbereich und Grundsätze

| Nr. | Grundsatz | Bezug |
|---|---|---|
| G1 | Die Modellausgabe ist nicht vertrauenswürdige Eingabe der Engine. Sie wird behandelt wie ein Request eines fremden Clients. | §03 Verarbeitungsstrategie |
| G2 | Erzwungene Struktur (Constrained Decoding) senkt die Fehlerquote. Sie ersetzt keine Prüfung. Die Engine validiert jede Ausgabe vollständig selbst. | Architektur Abschnitt 8 |
| G3 | Jede Abweichung sperrt. Es gibt keine Reparatur, kein Kürzen, kein Teilresultat, keine Wiederholung bis zur Gültigkeit. | §03 Fail closed, INV-LAI-01 |
| G4 | Eine gültige Ausgabe liefert nur Kandidaten. Sie gibt nichts frei. Eine leere Befundliste ist kein Nachweis. | §03 («beweist keine Anonymität») |
| G5 | Das Schema hat kein Feld für Konfidenz. Meldet das Modell eine, ist das ein Zusatzfeld und sperrt. Auch `status: "complete"` ist eine Selbstauskunft und keine Freigabebedingung. | §03, INV-LAI-08 |
| G6 | Kein Feld der Modellausgabe verlässt den Arbeitsspeicher der Engine. Nach aussen gehen ein Fehlercode und Zähler. | §03, §04, INV-LAI-04 |

## 2. Ausgabeschema (Zitat-Variante)

### 2.1 Abgrenzung zum Beispiel der Spezifikation

Master v0.2 §03 zeigt `schema_version`, `status`, `risk_flags` und `entities` mit `type`, `start`, `end`, `value`. Die Zitat-Variante ist dort «per ADR zulässig». Unterschiede:

| Feld | Beispiel §03 | Dieses Schema | Begründung |
|---|---|---|---|
| `schema_version` | `1` | `1` (Konstante) | unverändert |
| `status` | `"complete"` | `"complete"` oder `"incomplete"` | Annahme A1 |
| `risk_flags` | `[]` | geschlossene Liste, höchstens 5, ohne Doppel | Annahme A3, GAP-LAI-10 |
| `entities[].type` | `"PERSON"` | geschlossene Liste aus den Datenklassen §03 | Annahme A2 |
| `entities[].start`, `end` | Codepoint-Indizes | entfallen | Positionen berechnet die Engine (Charter H4) |
| `entities[].value` | Textwert | `quote` (wörtliches Zitat, 1 bis 200 Codepoints) | Zitat-Variante |

Die Umstellung ist ein **Änderungsvorschlag** gegenüber dem Beispiel in §03 und braucht den ADR «Span-Auflösung» (siehe OP-1).

### 2.2 JSON Schema (Draft 2020-12)

Inhaltsgleich mit der Ausgabe von `validate_output.py --print-schema` (Abschnitt 8).

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:gateway-ai:classifier-output:v1",
  "title": "ClassifierOutput",
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version", "status", "risk_flags", "entities"],
  "properties": {
    "schema_version": {"const": 1},
    "status": {"enum": ["complete", "incomplete"]},
    "risk_flags": {
      "type": "array",
      "maxItems": 5,
      "uniqueItems": true,
      "items": {"enum": ["HEALTH", "SOCIAL_AID", "BIOMETRIC", "CRIMINAL", "POSSIBLE_INJECTION"]}
    },
    "entities": {
      "type": "array",
      "maxItems": 64,
      "uniqueItems": true,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["type", "quote"],
        "properties": {
          "type": {"enum": ["PERSON", "CONTACT", "FINANCIAL", "CH_ID", "SECRET", "HIGH_RISK", "CONFIDENTIAL"]},
          "quote": {"type": "string", "minLength": 1, "maxLength": 200}
        }
      }
    }
  }
}
```

Gültiges Beispiel (synthetisch, zum Text `Hallo Demo Person!`):

```json
{"schema_version":1,"status":"complete","risk_flags":[],"entities":[{"type":"PERSON","quote":"Demo Person"}]}
```

### 2.3 Wertebereiche und Grenzen

| Grösse | Wert | Herkunft |
|---|---|---|
| `schema_version` | 1, gepinnt zusammen mit Modell-Digest und Prompt-Version | §03 Detector-Port |
| `type` | 7 Werte: `PERSON`, `CONTACT`, `FINANCIAL`, `CH_ID`, `SECRET`, `HIGH_RISK`, `CONFIDENTIAL` | §03 Datenklassen, Annahme A2 |
| `risk_flags` | 5 Werte: `HEALTH`, `SOCIAL_AID`, `BIOMETRIC`, `CRIMINAL`, `POSSIBLE_INJECTION` | Architektur Abschnitt 14 (dort illustrativ), Annahme A3 |
| `quote` | 1 bis 200 Codepoints, nicht nur Leerraum | Architektur Abschnitt 6 |
| `entities` | höchstens 64 je Modellaufruf (je Textabschnitt) | Annahme A4 |
| Rohausgabe | höchstens 32'768 Bytes | Annahme A4 |
| Verschachtelung | höchstens 3 Ebenen (Objekt, Liste, Objekt) | folgt aus dem Schema |
| Ausgabelimit in Tokens | je Aufruf aus der Eingabelänge abgeleitet | Paket Prompt bzw. Aufteilung langer Texte |

### 2.4 Annahmen

| ID | Annahme | Folge, falls sie nicht hält |
|---|---|---|
| A1 | `status` kennt genau zwei Werte. Das Beispiel in §03 zeigt nur `complete`; `incomplete` gibt dem Modell einen schemakonformen Weg, Unvollständigkeit zu melden. Jeder Wert ungleich `complete` sperrt. | Wert streichen; die Prüfkette bleibt gleich |
| A2 | Die Typliste entspricht den Datenklassen aus §03 ohne `UNKNOWN`. `UNKNOWN` ist ein Zustand der Policy für nicht klassifizierten Inhalt und kein Fund mit Zitat. Die Architektur skizziert feinere Typen (`EMAIL`, `IBAN`, `ADDRESS`, `ORG`); strukturierte Kennzeichen deckt der Rule Scanner ab. | feinere Liste per neuer `schema_version` (OP-2) |
| A3 | `risk_flags` sind Aussagen über den ganzen Textabschnitt ohne Position. Die vier inhaltlichen Werte folgen den Beispielen der Klasse `HIGH_RISK` in §03. `POSSIBLE_INJECTION` ist nur ergänzende Heuristik (§03 Output). Ihre Behandlung in der Policy ist offen (GAP-LAI-10). | Liste anpassen; Prüfkette bleibt gleich |
| A4 | 64 Entitäten und 32'768 Bytes sind Startwerte. Sie müssen so gewählt sein, dass ein zulässiger Textabschnitt sie nur im Fehlerfall erreicht. Die Abstimmung mit der Abschnittsgrösse liefert der separate Spike. | Werte ändern, Sättigungsregel V11 bleibt |
| A5 | Doppelte identische Entitäten gelten als Hinweis auf eine Wiederholungsschleife und sperren. | per ADR auf stilles Zusammenfassen wechseln (OP-4) |

## 3. Erzwingung der Struktur über den Inferenzadapter

1. Der Adapter übergibt das Schema aus 2.2 als Vorgabe für strukturierte Ausgabe. Die Parameter je Runtime stehen in der Architektur, Abschnitt 5 (dort belegt): `format` mit JSON-Schema bei Ollama, `response_format` an OpenAI-kompatiblen Endpunkten.
2. Das Schema ist ein versioniertes Artefakt. Adapter und Engine lesen dieselbe Datei; eine Abweichung zwischen übergebenem und geprüftem Schema ist ein Startfehler (Dienst nicht bereit).
3. Der Adapter liefert der Engine genau zwei Dinge: die Rohausgabe als Bytefolge und einen Umschlag mit Feldern der Runtime (`done`, normalisierter Abschlussgrund `stop` oder `length`, `completion_tokens`, gesetztes Ausgabelimit). Der Adapter parst, repariert und filtert die Rohausgabe nicht.
4. Der Umschlag stammt von der Runtime, nicht aus dem Modelltext. Unbekannte Abschlussgründe bildet der Adapter nicht auf `stop` ab, sondern reicht sie als unbekannt weiter (V01).
5. Thinking-Ausgabe ist abgeschaltet. Liefert die Runtime trotzdem einen separaten Denktext, verwirft ihn der Adapter ungelesen; im Inhaltsfeld führt er zu V05.

Warum die Engine der erzwungenen Struktur nicht vertraut:

| Grund | Abgefangen durch |
|---|---|
| Nicht jede Runtime setzt `enum`, `maxItems`, `maxLength`, `uniqueItems` durch (HYP-LAI-16, vom separaten Spike zu liefern) | V09 bis V12 |
| Eine erzwungene Obergrenze beendet die Ausgabe regulär mit gültigem JSON, obwohl Befunde fehlen | V11 (Sättigung) |
| Das Ausgabelimit kann die Ausgabe mitten im JSON beenden | V02, V05 |
| Grammatiken garantieren keine eindeutigen Schlüssel | V05 (`DUPLICATE_KEY`) |
| Konfigurationsfehler oder Versionswechsel schalten die Erzwingung unbemerkt ab | gesamte Kette |
| Erzwingung macht die Form gültig, nicht den Inhalt | Zitat-Auflösung, Regeln, Egress-Recheck |

## 4. Validierungskette

Feste Reihenfolge. Der erste Verstoss beendet die Prüfung. Es wird genau ein Code gemeldet. Die Codes sind intern; nach aussen gilt Abschnitt 5.

| Schritt | Prüfung | Fehlercode | Folge |
|---|---|---|---|
| V01 | Umschlag vollständig: `done` ist wahr | `ENVELOPE_INCOMPLETE` | 503 |
| V01 | Abschlussgrund ist `stop` oder `length` | `FINISH_REASON_UNKNOWN` | 503 |
| V02 | Abschlussgrund ist nicht `length` und `completion_tokens` liegt unter dem Ausgabelimit | `OUTPUT_LIMIT_REACHED` | Block (T) |
| V03 | Rohausgabe ist nicht leer | `OUTPUT_EMPTY` | Block |
| V03 | Rohausgabe höchstens 32'768 Bytes | `OUTPUT_TOO_LARGE` | Block |
| V04 | striktes UTF-8, kein Byte Order Mark | `ENCODING_INVALID` | Block |
| V05 | Verschachtelung höchstens 3 Ebenen (Vorabdurchlauf ohne Parser) | `DEPTH_EXCEEDED` | Block |
| V05 | genau ein JSON-Dokument; vorher und nachher nur JSON-Leerraum; keine Konstanten `NaN`, `Infinity` | `JSON_INVALID` | Block |
| V05 | Parserfehler und Eingabe endet in einer offenen Zeichenkette oder mit offenen Klammern | `JSON_TRUNCATED` | Block (T) |
| V05 | kein Schlüssel doppelt, auf keiner Ebene | `DUPLICATE_KEY` | Block |
| V06 | Wurzel ist ein Objekt | `ROOT_NOT_OBJECT` | Block |
| V06 | keine Zusatzfelder (oberste Ebene und je Entität) | `FIELD_UNKNOWN` | Block |
| V06 | alle Pflichtfelder vorhanden | `FIELD_MISSING` | Block |
| V07 | `schema_version` ist Ganzzahl und gleich der gepinnten Version | `SCHEMA_VERSION_MISMATCH` | Block |
| V08 | `status` ist Zeichenkette aus der Werteliste | `STATUS_INVALID` | Block |
| V08 | `status` ist `complete` | `STATUS_NOT_COMPLETE` | Block (T) |
| V09 | `risk_flags` ist Liste von Zeichenketten | `FLAGS_INVALID` | Block |
| V09 | jeder Wert aus der geschlossenen Liste | `FLAG_UNKNOWN` | Block |
| V09 | kein Wert doppelt | `FLAG_DUPLICATE` | Block |
| V10 | `entities` ist Liste | `ENTITIES_INVALID` | Block |
| V10 | höchstens 64 Einträge (ebenso mehr als 5 Risikosignale in V09) | `LIMIT_EXCEEDED` | Block |
| V10 | jeder Eintrag ist ein Objekt | `ENTITY_INVALID` | Block |
| V10 | `type` aus der geschlossenen Liste, exakte Schreibweise | `TYPE_UNKNOWN` | Block |
| V10 | `type` in `allowed_types` des Aufrufs | `TYPE_NOT_ALLOWED` | Block |
| V10 | `quote` ist Zeichenkette, 1 bis 200 Codepoints, nicht nur Leerraum, ohne einzelne Surrogate | `QUOTE_INVALID` | Block |
| V11 | Sättigung: genau 64 Entitäten oder ein Zitat mit genau 200 Codepoints | `LIMIT_SATURATED` | Block (T) |
| V12 | keine identische Entität doppelt | `ENTITY_DUPLICATE` | Block |
| V12 | kein Zitat mit zwei verschiedenen Typen | `ENTITY_CONFLICT` | Block |
| – | unerwarteter Fehler im Prüfer selbst | `VALIDATOR_FAULT` | 503 |

(T) kennzeichnet die Trunkierungsfälle aus Abschnitt 6. «503» und «Block» sind in Abschnitt 5 definiert.

Regeln zur Kette:

1. Die Engine prüft strenger als das JSON Schema. `true` und `1.0` sind keine gültige `schema_version`, obwohl `1.0` nach Draft 2020-12 der Konstanten `1` gleich wäre. V11 und `ENTITY_CONFLICT` kennt das Schema nicht.
2. Typprüfungen sind exakt. Es gibt keine Umwandlung (keine Zahl als Zeichenkette, kein `null` als leere Liste, keine Gross-/Kleinschreibung).
3. Zusatzfelder werden vor fehlenden Feldern gemeldet. Die Reihenfolge ist für die Sicherheit unerheblich, hält aber die Kennzahlen je Code stabil.
4. Bei mehreren Textabschnitten gilt die Kette je Modellaufruf. Scheitert ein Abschnitt, scheitert die ganze Klassifikation (INV-LAI-01).
5. Nach V12 folgt die Zitat-Auflösung. Ein nicht auffindbares Zitat sperrt dort (`UNRESOLVABLE_SPAN`); das gehört nicht zu diesem Paket.
6. Der Prüfer ist eine totale Funktion: Er liefert immer ein Urteil und wirft nie eine Ausnahme mit Inhalt nach aussen.
7. Inhaltliche Fehler werden nie wiederholt (Architektur Abschnitt 9). Bei `temperature 0` wäre dasselbe Resultat zu erwarten; ob das zutrifft, liefert der separate Spike (HYP-LAI-12).

## 5. Folgen und Abbildung auf den Fehlervertrag

| Folge | Bedeutung | Fehlerklasse am Port | Antwort nach aussen | Wiederholung |
|---|---|---|---|---|
| Block | Inhaltlich nicht verwertbares Resultat. Kein Versand an den Anbieter. | `InvalidModelOutput`; bei (T) `IncompleteCoverage` | 403 `POLICY_BLOCKED` | keine |
| 503 | Technische Störung zwischen Runtime und Engine. Kein Versand an den Anbieter. | `ClassifierResourceExhausted` bzw. `ClassifierUnavailable` | 503 `PRIVACY_UNAVAILABLE` | gemäss Paket Ausfallverhalten |

1. Beide Folgen verhindern den Egress (T16). Sie unterscheiden sich nur darin, ob ein erneuter Versuch des Clients sinnvoll ist.
2. Master v0.2 §06 nennt für die Datenschutzprüfung 403 `POLICY_BLOCKED` und 503 `PRIVACY_UNAVAILABLE`. Die Zuordnung «ungültiges Resultat → 403 mit `reason: NOT_ANALYZABLE`» stammt aus dem Entwurf `docs/architecture/api-vertrag.md` (API-ABW-24) und ist dort als Änderungsvorschlag geführt. Bis zum Entscheid gilt dieser Entwurf; die Festlegung liegt beim API-Vertrag (OP-3).
3. Die Meldung an den Client ist für alle Block-Codes dieselbe. Der interne Code erscheint weder im Text noch in einem Antwortfeld, damit die Antwort nichts über die Modellausgabe verrät.
4. Im Ausgabepfad (`direction="output"`) gilt dieselbe Kette. Die Antwort des Anbieters wird dann zurückgehalten (§03 Fail closed).
5. `ENVELOPE_INCOMPLETE`, `FINISH_REASON_UNKNOWN` und `VALIDATOR_FAULT` zählen für den Schutzschalter. Block-Codes zählen dort nicht, lösen aber ab einer Schwelle einen Alarm aus (Schwelle vom separaten Spike zu liefern).

## 6. Trunkierung als eigener Fall

Trunkierung heisst: Die Ausgabe deckt den geprüften Text möglicherweise nicht vollständig ab. Sie wird nie als «weniger Funde» behandelt, sondern sperrt (§03, T18).

| Nr. | Signal | Quelle | Code | Bemerkung |
|---|---|---|---|---|
| T-1 | Abschlussgrund `length` | Runtime | `OUTPUT_LIMIT_REACHED` | gilt auch, wenn das JSON zufällig vollständig ist |
| T-2 | `completion_tokens` erreicht das gesetzte Ausgabelimit | Runtime | `OUTPUT_LIMIT_REACHED` | fängt Runtimes ab, die trotzdem `stop` melden |
| T-3 | unvollständiges JSON | Engine | `JSON_TRUNCATED` | offene Zeichenkette oder offene Klammern am Ende |
| T-4 | `status` ungleich `complete` | Modell | `STATUS_NOT_COMPLETE` | Selbstauskunft, nur in sperrender Richtung verwendet |
| T-5 | Obergrenze erreicht | Engine | `LIMIT_SATURATED` | 64 Entitäten oder Zitat mit 200 Codepoints |

1. T-1 und T-2 werden vor dem Parsen geprüft. So entscheidet die Runtime-Auskunft und nicht der Modelltext.
2. T-4 wirkt nur einseitig: `incomplete` sperrt, `complete` beweist nichts (G5).
3. T-5 kostet die oberste Stelle des Wertebereichs: Nutzbar sind 63 Entitäten und Zitate bis 199 Codepoints. Das ist beabsichtigt.
4. Alle fünf Fälle werden als `IncompleteCoverage` gezählt und in den Kennzahlen getrennt von Schemafehlern ausgewiesen. Eine Häufung zeigt eine zu grosse Abschnittsgrösse oder ein zu knappes Ausgabelimit an.
5. Trunkierung der Eingabe (Kontextfenster, `prompt_eval_count`) prüft das Paket zur Aufteilung langer Texte.

## 7. Logs, Fehlertexte und Audit

**Regel R1.** Kein Feld der Modellausgabe und kein daraus abgeleiteter Wert gelangt in Logs, Traces, Kennzahlen, Fehlertexte, Ausnahmen, Audit oder Antworten. Das gilt für gültige und ungültige Ausgaben.

Verboten sind ausdrücklich:

| Nr. | Verboten | Grund |
|---|---|---|
| N1 | Rohausgabe, auch gekürzt oder als Hash | §04: keine Treffertexte, keine Hashes |
| N2 | Zitate, Zitatlängen je Entität, Position eines Parserfehlers | erlauben Rückschlüsse auf den Text |
| N3 | Namen unbekannter Felder, unbekannte Typ-, Status- oder Signalwerte | vom Modell frei gewählt, können Text enthalten |
| N4 | Ausnahmeobjekte des JSON-Parsers | tragen das Dokument als Attribut; sie werden an der Grenze des Prüfers ohne Verkettung ersetzt |
| N5 | Denktext der Runtime | wie N1 |

Erlaubte Metadaten (abschliessend):

| Feld | Inhalt | Ziel |
|---|---|---|
| `request_id` | vom Server erzeugt | Log, Audit |
| `validation_code` | Code aus Abschnitt 4 oder `OK` | Log, Kennzahl |
| `validation_step` | 1 bis 12 | Log, Kennzahl |
| `truncation` | wahr oder falsch | Kennzahl |
| `raw_bytes` | Länge der Rohausgabe | Kennzahl (in Klassen) |
| `completion_tokens`, `finish_reason` | Werte der Runtime; Abschlussgrund nur normalisiert (`stop`, `length`, `unknown`) | Kennzahl |
| `entity_count`, `flag_count` | Anzahl, nur bei gültiger Ausgabe | Kennzahl |
| Zählung je Typ | nur Werte der geschlossenen Liste, nur bei gültiger Ausgabe | Audit («Kategorienzählung», §04) |
| `segment_count`, `latency_ms` | Abschnitte und Dauer | Kennzahl, Audit (latency) |
| Provenienz | `detector_id`, Modell-Digest, Runtime-Version, `prompt_version`, `schema_version` (gepinnte Werte der Engine, nicht der Wert aus der Ausgabe) | Log, Audit |

Das Audit-Ereignis folgt der Allowlist aus §04: `request_id`, `tenant_id`, pseudonymer `actor_id`, Zeit, `policy_version`, `action`, Kategorienzählung, `route`, `status`, `latency`, Tokens/Kosten sofern verfügbar (gemeint sind die des Anbieteraufrufs, nicht die des Klassifikators). Der Validierungscode ist dort kein eigenes Feld; er geht in Log und Kennzahl. Ob er zusätzlich als `reason` ins Audit darf, ist OP-5.

Nachweis: ein Canary-Test, der eine Ausgabe mit einer Markierung in Zitat, Feldname und Typwert einspeist und danach Logs, Kennzahlen, Fehlerantwort und Audit auf die Markierung durchsucht (Anschluss an T08 und T19). Der Referenzprüfer gibt ebenfalls nur Kennung, Schritt, Code und Zähler aus.

## 8. Referenzprüfer und Testvektoren

| Datei | Inhalt |
|---|---|
| `spikes/classifier-design/output-schema-validation/validate_output.py` | Prüfkette V01 bis V12 und Ausgabe des Schemas; nur Python-Standardbibliothek |
| `spikes/classifier-design/output-schema-validation/cases.jsonl` | 57 synthetische Beispielausgaben: 11 gültig, 46 ungültig |

Der Prototyp ist kein Produktcode. Er ruft kein Modell auf und greift nicht auf Ollama zu. Alle Beispielausgaben sind von Hand entworfen, nicht aufgezeichnet.

Format der Vektoren (JSON Lines, UTF-8). Es weicht bewusst vom Textvektor-Format der Charter (§10 Ziffer 7) ab, weil hier Modellausgaben und keine Eingabetexte geprüft werden; `id`, `tags` und `note` bleiben gleich.

| Feld | Bedeutung |
|---|---|
| `id` | `V-nn` gültig, `X-nn` ungültig |
| `output` | Rohausgabe als Zeichenkette |
| `output_hex` | Rohausgabe als Hex-Bytes (für ungültiges UTF-8) |
| `output_gen` | `{"entities": n, "quote_len": m}`: Massenausgabe, zur Laufzeit erzeugt |
| `done`, `finish_reason`, `completion_tokens`, `max_output_tokens` | Umschlag; Vorgabe `true`, `stop`, 40, 2048 |
| `allowed_types` | Vorgabe: alle sieben Typen |
| `expect_code` | `OK` oder genau ein Code aus Abschnitt 4 |
| `tags`, `note` | Einordnung und Zweck |

Abdeckung der Vektoren:

| Gruppe | Fälle |
|---|---|
| gültig, einschliesslich Grenzwerte 199 Codepoints und 63 Entitäten | V-01 bis V-11 |
| Umschlag | X-01, X-02 |
| Trunkierung T-1 bis T-5 | X-03 bis X-09 |
| Grösse, Kodierung | X-10 bis X-13 |
| JSON-Form, doppelte Schlüssel, Tiefe | X-14 bis X-20 |
| Struktur, Zusatzfelder (auch `confidence` und `start`/`end`/`value`), fehlende Felder | X-21 bis X-26 |
| Version, Status, Risikosignale | X-27 bis X-33 |
| Entitäten, Typen, Zitate | X-34 bis X-44 |
| Widerspruch und Wiederholung | X-45, X-46 |

Ausgeführt am 14.12.2026 mit Python 3.13.18:

```text
$ cd spikes/classifier-design/output-schema-validation
$ python3 validate_output.py cases.jsonl
PASS V-01     step=0  code=OK                       -> CANDIDATES
PASS V-02     step=0  code=OK                       -> CANDIDATES
...
PASS X-03     step=2  code=OUTPUT_LIMIT_REACHED     -> BLOCK
PASS X-05     step=5  code=JSON_TRUNCATED           -> BLOCK
PASS X-18     step=5  code=DUPLICATE_KEY            -> BLOCK
PASS X-22     step=6  code=FIELD_UNKNOWN            -> BLOCK
...
PASS X-46     step=12 code=ENTITY_CONFLICT          -> BLOCK

cases=57 passed=57 failed=0 valid=11 invalid=46 truncation_cases=7 codes_covered=28/28
```

Exit-Code 0. Die Auslassungen (`...`) kürzen nur die Wiedergabe; alle 57 Zeilen lauten `PASS`. `codes_covered=28/28` heisst: Jeder Code aus Abschnitt 4 ausser `VALIDATOR_FAULT` wird von mindestens einem Vektor ausgelöst.

Grenzen des Belegs:

1. Geprüft ist die Logik der Kette an entworfenen Beispielen. Wie oft ein Modell welche Fehler erzeugt, ist nicht gemessen.
2. Erkenntnis aus dem Bau: Der Standardparser von Python nimmt doppelte Schlüssel (letzter gewinnt), `NaN` und einzelne Surrogate ohne Fehler an. Der Vektor X-18 würde ohne eigene Prüfung eine gemeldete Entität stillschweigend verlieren. Für den Produktcode gilt deshalb: Die Wahl des Parsers ersetzt V05 nicht.
3. Die Unterscheidung `JSON_TRUNCATED` gegen `JSON_INVALID` ist eine Heuristik für die Kennzahl. Beide sperren.

## 9. Vom separaten Spike zu liefern

Dieses Paket enthält keine Messwerte. Offen sind:

| Nr. | Messgrösse | Bezug |
|---|---|---|
| M1 | Anteil der Ausgaben je Validierungscode, je Modell, Runtime und Sprache | T16, T20 |
| M2 | Setzt die Runtime `enum`, `maxItems`, `maxLength`, `uniqueItems` durch; welcher Abschlussgrund erscheint an der Obergrenze | HYP-LAI-16 |
| M3 | Häufigkeit von `LIMIT_SATURATED` bei der geplanten Abschnittsgrösse; daraus die endgültigen Werte für 64 und 200 | A4 |
| M4 | Häufigkeit von `ENTITY_DUPLICATE` und `ENTITY_CONFLICT` in sonst brauchbaren Ausgaben | A5, OP-4 |
| M5 | Wiederholstabilität des Validierungsergebnisses bei gleicher Eingabe | HYP-LAI-12 |
| M6 | Verhalten der Runtime bei doppelten Schlüsseln und bei Denktext trotz abgeschaltetem Thinking | Abschnitt 3 |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Zitat-Variante weicht vom Beispiel in §03 ab | (a) ADR «Span-Auflösung» bestätigt `quote`; (b) Offsets gemäss Beispiel | (a); bei (b) kämen `start`, `end`, `value` und der Slice-Vergleich als weitere Schritte hinzu |
| OP-2 | Granularität der Typliste | (a) Datenklassen §03 wie hier; (b) feinere Typen wie in der Architekturskizze | (a) für `schema_version` 1; (b) nur, wenn der Spike einen Nutzen für die Platzhalter (`[EMAIL_1]`) zeigt. Abstimmung mit dem Paket Zusammenführung |
| OP-3 | Antwortcode bei ungültigem Resultat | (a) 403 `POLICY_BLOCKED` mit `reason: NOT_ANALYZABLE`; (b) 503 `PRIVACY_UNAVAILABLE` für alles | (a), Entscheid im API-Vertrag (API-ABW-24, GAP-LAI-09) |
| OP-4 | Doppelte und widersprüchliche Entitäten | (a) sperren wie hier; (b) Doppel zusammenfassen, bei Typkonflikt stärkste Aktion | (a) bis M4 vorliegt; (b) nur per ADR, da §03 «widersprüchliche» Resultate sperrt |
| OP-5 | Validierungscode im Audit-Ereignis | (a) nur in Log und Kennzahl; (b) zusätzlich als `reason` im Audit | (b) prüfen: Der Code ist aus einer festen Liste und enthält keinen Text; die Allowlist in §04 nennt ihn aber nicht |
| OP-6 | Werte und Policy-Wirkung der `risk_flags` | Liste wie hier; Behandlung je Signal durch die Policy | Entscheid im Policy-Entwurf (GAP-LAI-10); bis dahin sperrt jedes inhaltliche Signal auf der externen Route (Annahme, konservativ) |
