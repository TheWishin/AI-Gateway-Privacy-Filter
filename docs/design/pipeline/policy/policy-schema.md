# Policy-Datenmodell und JSON Schema

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 «Policy-Format» und «Datenklassen», §05 `policies.definition_json`, §06 «Unbekannte Felder und doppelte JSON-Schlüssel ablehnen»; PRV-074, PRV-077, PRV-083, SEC-002; INV-01, INV-02, INV-30, INV-31; API-ABW-18, GAP-API-05

Rolle: Senior-Entwickler Policy-Engine. Dieses Dokument legt die **Form** einer Policy-Version fest. Was die Felder bei der Auswertung bewirken, regeln die Nachbarpakete (Auswertungssemantik, Entitätstypen und Schwellen, effektive Policy, Versionierung).

## 1. Artefakte

| Datei | Inhalt |
|---|---|
| `spikes/policy/policy-schema/policy.schema.json` | JSON Schema Draft 2020-12, `$id` `urn:gateway-ai:schema:policy-definition:1` |
| `spikes/policy/policy-schema/validate_policy.py` | Referenzprüfer, nur Python-Standardbibliothek |
| `spikes/policy/policy-schema/examples.jsonl` | 8 gültige und 35 ungültige Beispiel-Policies mit erwartetem Ergebnis |

Das Schema stimmt Feld für Feld mit `PolicyDefinition`, `PolicyRule` und `PolicyEntity` in `packages/contracts/openapi/gateway-v1.yaml` überein (dort als provisorisch markiert, API-ABW-18). Einzige Abweichung: Das Schema begrenzt `supported_languages` zusätzlich auf höchstens 3 Einträge. Das folgt bereits aus `uniqueItems` und der Aufzählung und ändert die Menge der gültigen Dokumente nicht.

Speicherort in der Datenbank (gemäss `docs/architecture/datenmodell-und-mandantentrennung.md`): `app.policies.definition_canonical` (kanonischer JSON-Text, höchstens 65'536 Byte) mit abgeleiteter Spalte `definition`; die Formatversion steht zusätzlich in der Spalte `schema_version`. §05 nennt die Spalte `definition_json`. Gemeint ist in diesem Dokument immer dieser Inhalt.

## 2. Aufbau

```mermaid
classDiagram
  class PolicyDefinition {
    schema_version: 1
    mode: enforce
    route: string
    supported_languages: [de|en|fr] 1..3
    unknown_language: block
    rules: Rule[1..64]
    uncertain: block
    unknown_content: block | block_unless_approved_low_risk_use_case
    output_mode: enforce
  }
  class Rule {
    entity: Entity
    action: block | redact | pseudonymize | allow
    threshold: number 0..1
  }
  PolicyDefinition "1" *-- "1..64" Rule
```

Alle Objekte sind geschlossen (`additionalProperties: false`), alle Felder sind Pflicht, kein Feld hat einen Vorgabewert.

## 3. Feldtabelle

Kennzeichnung in Spalte «Bezug»: **§03** = Feld und Wert stehen im illustrativen Format; **Annahme** = vom Team festgelegt; **ÄV** = Änderungsvorschlag gegenüber der Spezifikation.

| Name | Typ | Pflicht | Wertebereich | Bedeutung | Bezug |
|---|---|---|---|---|---|
| `schema_version` | integer | ja | genau `1` | Formatversion des Dokuments, nicht die Versionsnummer der Policy | ÄV-01 (ersetzt `version` aus §03) |
| `mode` | string | ja | `enforce` | Durchsetzungsmodus im Anfragepfad | §03; Wertebereich: Annahme A-02 |
| `route` | string | ja | `^[a-z0-9][a-z0-9._-]{0,63}$` | Routenklasse oder Routen-Alias, für den die Policy geschrieben ist | §03 (`external-approved`); Muster: Annahme A-03 |
| `supported_languages` | array of string | ja | 1–3 eindeutige Werte aus `de`, `en`, `fr` | Sprachen, für die die Erkennung unter dieser Policy freigegeben ist | §03; Wertebereich: §03 «Detektion» (IT später), Annahme A-05 |
| `unknown_language` | string | ja | `block` | Behandlung von Text in unbekannter oder nicht gelisteter Sprache | §03; §03 «Detektion»: «Unbekannte Sprache im externen MVP blockieren» |
| `rules` | array of Rule | ja | 1–64 Regeln, `entity` je Policy eindeutig | Eine Regel je Entitätstyp | §03; Grenzen und Eindeutigkeit: Annahme A-04 |
| `rules[].entity` | string | ja | Aufzählung aus Abschnitt 4 | Entitätstyp, auf den die Regel greift | §03; Liste: Annahme A-01 |
| `rules[].action` | string | ja | `block`, `redact`, `pseudonymize`, `allow` | Aktion bei Treffer des Typs | §03, P04 |
| `rules[].threshold` | number | ja | geschlossenes Intervall [0, 1], Ganzzahl 0 und 1 zulässig | Schwelle; Startwert bis Benchmark. Bedeutung legt das Paket Entitätstypen und Schwellen fest | §03; Intervall: Annahme A-06 |
| `uncertain` | string | ja | `block` | Behandlung unsicherer oder unbekannter Kategorien | §03; PRV-083; Wertebereich: Annahme A-02 |
| `unknown_content` | string | ja | `block`, `block_unless_approved_low_risk_use_case` | Behandlung unklassifizierten Inhalts | §03 (Wert und Datenklasse UNKNOWN); `block` als strengere Alternative: Annahme A-02 |
| `output_mode` | string | ja | `enforce` | Durchsetzungsmodus der Antwortprüfung | §03 und §03 «Output»; Wertebereich: Annahme A-02 |

Nicht im Schema, weil kein Inhalt der Definition: Policy-Version, `policy_key`, Mandant, Autor, Zeitstempel, Digest, Aktivierung und Geltungsbereich. Diese stehen in den Spalten von `policies` und `policy_activations` (§05).

## 4. Entitätstypen (geschlossene Aufzählung)

**Annahme A-01:** Die Liste vereint die im YAML aus §03 genannten Typen mit den Beispielen der Datenklassentabelle aus §03. Sie ist geschlossen: ein unbekannter Typ führt zur Ablehnung. Erweitern heisst neue `schema_version` (Regel R9). Die verbindliche Zuordnung Typ → Klasse → Schwelle liefert das Paket «Entitätstypen, Datenklassen und Schwellenwerte»; die folgende Tabelle ist der Ausgangspunkt dafür.

| Entitätstyp | Datenklasse §03 | Standardaktion externe Route §03 | Herkunft des Typnamens |
|---|---|---|---|
| `SECRET` | SECRET | block | YAML §03 |
| `HIGH_RISK` | HIGH_RISK | block | YAML §03 |
| `CH_AHV` | CH_ID | block | YAML §03 |
| `IBAN` | FINANCIAL | redact | YAML §03 |
| `PAYMENT_CARD` | FINANCIAL | redact | Annahme (Tabelle: «Karten») |
| `EMAIL` | CONTACT | pseudonymize | YAML §03 |
| `PHONE` | CONTACT | pseudonymize | Annahme (Tabelle: «Telefon») |
| `ADDRESS` | CONTACT | pseudonymize | Annahme (Tabelle: «Adresse») |
| `PERSON` | PERSON | pseudonymize | YAML §03 |
| `CONFIDENTIAL` | CONFIDENTIAL | block | Annahme (Klassenname als Typ) |

Bewusst nicht in der Aufzählung:

- `UNKNOWN`: unklassifizierter Inhalt hat keinen Span-Typ; er wird über `unknown_content` geregelt (Annahme A-07).
- Klassennamen `CH_ID`, `FINANCIAL`, `CONTACT` als Regelziel: ob Regeln auch auf Klassen greifen, ist offen (OP-3). Beispiel `i-11` zeigt die heutige Ablehnung.
- «Andere behördliche Identifikatoren» und «Kontonummern» aus der Klassentabelle: kein Erkenner geplant, deshalb kein Typ (OP-3).
- `IP_ADDRESS` und eigene Begriffe der Richtlinie aus dem Demo-Schnitt D1: siehe ÄV-02 und OP-4.

## 5. Regeln: was das Schema prüft und was nicht

| Nr. | Regel | Durchgesetzt von | Bezug |
|---|---|---|---|
| R1 | Das Schema prüft nur die Form einer Policy-Version. Es enthält keine Auswertungslogik. | Schema | Abgrenzung |
| R2 | Ablehnung statt Vorgabe: Fehlende Pflichtfelder, unbekannte Felder, unbekannte Aktionen oder Typen führen zur Ablehnung. Es gibt keine Vorgabewerte, keine Typumwandlung (`"0.5"`, `true`), keine Gross-/Kleinschreibungs-Normalisierung (`BLOCK`). | Schema, Referenzprüfer | §06; SEC-002 |
| R3 | **Ein Typ ohne Regel bedeutet nie ALLOW.** Ein Treffer eines Typs, für den die Policy keine Regel hat, führt in der Auswertung zu BLOCK (deny by default). Das Schema verlangt deshalb nicht, dass alle Typen eine Regel haben; v-02 mit nur einer Regel ist gültig und sperrt alle übrigen Typen. | Auswertung (Paket Auswertungssemantik) | Leitplanke «Deny by default»; SEC-002; INV-01 |
| R4 | `rules[].entity` ist innerhalb einer Policy eindeutig (Z1). Zwei Regeln für denselben Typ werden abgelehnt, nicht nach «stärkste gewinnt» zusammengeführt: sonst wäre unklar, welche Schwelle gilt. | Referenzprüfer (JSON Schema kann es nicht ausdrücken) | Annahme A-04 |
| R5 | Parser-Ebene: doppelte JSON-Schlüssel (Z2), `NaN`/`Infinity` und Zahlen, die beim Einlesen überlaufen (Z3), sowie mehr als 65'536 Byte UTF-8 (Z4) werden abgelehnt, bevor das Schema greift. | Referenzprüfer | §06; Datenmodell `octet_length` |
| R6 | Plattform-Minimum und Lockerung prüft das Schema nicht. v-08 (`SECRET: allow`) ist formal gültig; die Ablehnung erfolgt beim Speichern und Aktivieren durch den Policy-Compiler und zusätzlich bei der Auswertung. | Compiler, Auswertung (Paket effektive Policy) | §03; PRV-077; INV-31 |
| R7 | Die Bedeutung von `threshold` (Vergleich `≥` oder `>`, Treffer unter der Schwelle, Regeltreffer mit Prüfziffer) legt das Schema nicht fest. Es prüft nur Typ und Intervall. Modell-Selbstkonfidenz ist nie Freigabebedingung. | Paket Entitätstypen und Schwellen | §03; PRV-033 |
| R8 | Die Reihenfolge der Regeln hat keine Bedeutung (Annahme). Kanonische Form und Digest regelt das Paket Versionierung. | Paket Versionierung | INV-30 |
| R9 | Jede Erweiterung einer Aufzählung (Typ, Sprache, Modus) erfordert eine neue `schema_version`. Ein Prüfer für Version 1 lehnt Version 2 ab (i-13). | Schema; Paket Migration | INV-30 |
| R10 | Validierung an jeder Grenze: beim Eingang `POST /api/v1/policies` (sonst 400 `INVALID_REQUEST`), vor dem Speichern und beim Laden der Momentaufnahme im Anfragepfad. Scheitert sie beim Laden, wird die Anfrage gesperrt. | API, Compiler, Snapshot-Loader | §02 Lifecycle 3; §03 «Fail closed»; INV-02 |

Der Referenzprüfer prüft zudem das Schema selbst und verweigert den Lauf, wenn es ein nicht implementiertes Schlüsselwort enthält oder ein Objekt nicht geschlossen ist. So kann eine spätere Schemaänderung nicht unbemerkt an der Prüfung vorbeigehen.

## 6. Annahmen

| ID | Annahme | Begründung |
|---|---|---|
| A-01 | Entitätstypen gemäss Abschnitt 4, geschlossen | §03 nennt zwei Taxonomien (GAP-API-05); offene Liste widerspräche R2 |
| A-02 | `mode`, `output_mode` nur `enforce`; `unknown_language`, `uncertain` nur `block`; `unknown_content` zusätzlich `block` | §03 nennt nur diese Werte. Andere Werte (etwa ein Beobachtungsmodus) brauchen erst eine festgelegte Semantik (OP-2). §03: «Dry-run nie als externe Bypass-Route» |
| A-03 | `route` als Kleinbuchstaben-Bezeichner, 1–64 Zeichen, Muster wie im API-Vertrag | Wert wird in Audit und Header verwendet; keine Freitexte |
| A-04 | 1 bis 64 Regeln, Typ eindeutig | Leere Policy ist nie gewollt; 64 deckt Erweiterungen ab |
| A-05 | Sprachen nur `de`, `en`, `fr` | §03 «Detektion»: Italienisch späterer Ausbau |
| A-06 | `threshold` im geschlossenen Intervall [0, 1] | YAML zeigt Werte in diesem Bereich; Randwerte sind zulässig (v-04) |
| A-07 | `UNKNOWN` ist kein Entitätstyp | Unklassifizierter Inhalt hat keinen Treffer mit Span |

## 7. Änderungsvorschläge

| ID | Vorschlag | Begründung | Folge bei Ablehnung |
|---|---|---|---|
| ÄV-01 | Feld `version` aus §03 heisst `schema_version` und bedeutet Formatversion. Die Policy-Versionsnummer steht nur in der Spalte `policies.version`. | `version: 1` im YAML ist mehrdeutig; zwei Versionsnummern in Spalte und Inhalt können auseinanderlaufen. Bereits so im API-Vertrag (API-ABW-18) und im Datenmodell. | §03-YAML unverändert als JSON wird heute abgelehnt (i-12). |
| ÄV-02 | Für den Demo-Schnitt D1 die Aufzählung um `IP_ADDRESS` erweitern (Klasse und Standardaktion noch festzulegen) und eigene Begriffe der Richtlinie als eigenes Feld aufnehmen, beides in `schema_version` 2. | D1 verlangt Erkennung von IP-Adressen und eigenen Begriffen; Version 1 kennt beides nicht. Eigene Begriffe sind vertrauliche Mandantendaten und dürfen weder im Audit noch in Fehlermeldungen erscheinen. | IP-Adressen und eigene Begriffe fallen als Typ ohne Regel unter R3 (BLOCK) oder bleiben unerkannt. |

## 8. Beispiele

Format je Zeile: `id`, `policy` (JSON-Objekt) oder `policy_raw` (Rohtext für Fälle auf Parser-Ebene), `expect` (`valid`, Liste von `{code, path}`), `tags`, `note`. Der Prüfer vergleicht Gültigkeit **und** die genaue Menge der Fehler (Code und JSON-Pointer). Alle Werte sind synthetisch; die Beispiele enthalten keine Personendaten, nur Policy-Konfiguration.

| Gruppe | IDs | Fälle |
|---|---|---|
| gültig | v-01 bis v-08 | §03-Policy als JSON, kleinste Policy, alle zehn Typen, Randwerte 0 und 1, `allow`, lokale Route, abweichende Schlüsselreihenfolge und `1.0`, formal gültig, aber fachlich unzulässig (R6) |
| Regeln | i-01 bis i-05, i-08 bis i-11, i-20 bis i-24 | doppelte `entity`, `threshold` über 1 und unter 0, unbekanntes Feld oben und in Regel, unbekannte Aktion, `BLOCK` in Grossbuchstaben, unbekannter Typ, Klassenname als Typ, leere Regelliste, `threshold` als Zeichenkette, Wahrheitswert oder fehlend, Regel kein Objekt |
| Pflichtfelder und Werte | i-06, i-07, i-12 bis i-19, i-25 bis i-31 | fehlende Pflichtfelder (alle werden gemeldet), §03-YAML unverändert, Formatversion unbekannt oder als Text, unzulässige Werte für jedes Aufzählungsfeld, Sprachen doppelt, `it`, leer, Routenmuster, `null`, Wurzel als Liste |
| Parser-Ebene | i-32 bis i-35, Selbsttest Z4 | doppelter Schlüssel `action` (`block` und `allow`), `NaN`, Überlauf `1e999`, abgeschnittenes JSON, mehr als 65'536 Byte |

## 9. Ausführung

Befehl (ausgeführt am 15.12.2026 mit Python 3.13.18, Laufzeit unter 0.1 s):

```
cd /home/user/ai-gateway-privacy-filter/spikes/policy/policy-schema
python3 validate_policy.py --examples examples.jsonl
```

Ergebnis (gekürzt, alle 44 Zeilen mit `ok`; Exit-Code 0):

```
ok   v-01: valid
...
ok   i-01: duplicate_entity@/rules/6/entity
ok   i-02: maximum@/rules/0/threshold
ok   i-04: unknown_field@/default_action
ok   i-07: required@/output_mode, required@/uncertain, required@/unknown_content
ok   i-08: enum@/rules/0/action
ok   i-12: required@/schema_version, unknown_field@/version
ok   i-29: pattern@/route
ok   i-32: duplicate_key@/
ok   i-33: non_finite_number@/
ok   i-35: invalid_json@/
ok   self-check-z4: too_large@/
examples: 8 valid, 35 invalid, 1 self-check; mismatches: 0
error codes covered (14): duplicate_entity, duplicate_key, enum, invalid_json, maximum, min_items, minimum, non_finite_number, pattern, required, too_large, type, unique_items, unknown_field
```

Einzelprüfung einer Datei: `python3 validate_policy.py <policy.json>` gibt `{"valid": …, "errors": […]}` aus, Exit-Code 0 oder 1; ein nicht unterstütztes Schema ergibt Exit-Code 2.

**Gegenprobe mit einer Bibliothek (nicht Teil des Spikes):** Ein Ad-hoc-Skript im privaten Arbeitsbereich hat Schema und Beispiele zusätzlich mit der in der Umgebung bereits vorhandenen Bibliothek `jsonschema` 4.26.0 (`Draft202012Validator`, Schema-Selbstprüfung bestanden) geprüft. Ergebnis: 38 übereinstimmend, 4 abweichend, 1 nicht einlesbar (i-35). Abweichungen:

| ID | Bibliothek | Ursache | Folge für die Umsetzung |
|---|---|---|---|
| i-01 | gültig | Eindeutigkeit von `entity` ist in JSON Schema nicht ausdrückbar | Z1 im Compiler zusätzlich prüfen |
| i-32 | gültig | Pythons `json.loads` behält bei doppeltem Schlüssel den letzten Wert (`allow`) | Parser mit Ablehnung doppelter Schlüssel verwenden (§06) |
| i-33 | gültig | `json.loads` akzeptiert `NaN`; Vergleiche mit `NaN` sind immer falsch | `NaN`/`Infinity` beim Einlesen ablehnen |
| i-29 | gültig | Die Bibliothek prüft `pattern` mit `re.search`; dort passt `$` auch vor einem abschliessenden Zeilenumbruch | Muster im Produktcode mit Vollabgleich prüfen oder `\Z` verwenden; Test i-29 übernehmen |

Folgerung: Eine Standardbibliothek für JSON Schema allein genügt nicht. Die Zusatzprüfungen Z1 bis Z4 und der Vollabgleich der Muster gehören in den Produktcode und in dessen Tests.

## 10. Auswirkungen auf das Backlog

- POL-01: Schema in `packages/contracts` übernehmen; Z1 bis Z4 und Vollabgleich der Muster als Pflichtprüfungen; `examples.jsonl` als Testdaten übernehmen.
- API-01: `POST /api/v1/policies` validiert mit demselben Prüfpfad (R10); OpenAPI `PolicyDefinition` nach Entscheid zu ÄV-01 von «provisorisch» auf verbindlich setzen.
- D1-Umsetzung: Entscheid zu ÄV-02 vor Bau des Richtlinien-Editors.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | ÄV-01 (`schema_version` statt `version`) bestätigen | a) annehmen; b) `version` beibehalten und als Formatversion umdeuten | a), ist in API-Vertrag und Datenmodell bereits so umgesetzt |
| OP-2 | Weitere Werte für `mode`/`output_mode` (zum Beispiel Beobachtung ohne Durchsetzung) | a) nur `enforce` in Version 1; b) Beobachtungsmodus nur für `/api/v1/privacy/preview` | a); ein Modus, der Egress ohne Durchsetzung erlaubt, widerspricht §03 |
| OP-3 | Regeln auf Klassenebene (`CH_ID`, `FINANCIAL`, `CONTACT`) und Typen ohne Erkenner (andere behördliche Identifikatoren, Kontonummern) | a) nur Typregeln; b) Typ- und Klassenregeln mit festgelegtem Vorrang | Entscheid im Paket Entitätstypen und Schwellen; bis dahin a) |
| OP-4 | Demo D1: `IP_ADDRESS` und eigene Begriffe (ÄV-02) | a) `schema_version` 2 vor D1; b) D1 ohne diese Typen, Treffer werden gesperrt | a), wenn der Editor eigene Begriffe zeigen soll; Feldform und Vertraulichkeit vorher festlegen |
| OP-5 | Abgleich mit dem Spike der Auswertung: `evaluate.py` akzeptiert für `uncertain` alle vier Aktionen und testet den Typ `ORG`, den dieses Schema nicht kennt | a) Auswertung prüft gegen dieses Schema; b) Schema öffnet `uncertain` | a); Auswertung setzt eine nach diesem Schema gültige Policy voraus |
