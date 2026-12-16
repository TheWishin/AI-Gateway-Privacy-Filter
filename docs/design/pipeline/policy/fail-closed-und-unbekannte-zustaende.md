# Fail closed und unbekannte Zustände der Policy-Schicht

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle Schritte 3 und 4, §03 (Datenklassen UNKNOWN, Lokaler KI-Classifier, Verarbeitungsstrategie, Policy-Format, Fail closed), §06 Fehlervertrag, §10 T03, T16, T17, T18; INV-01, INV-02, INV-03; PRV-009, PRV-031, PRV-033, PRV-039, PRV-083; GAP-RA-02, GAP-RA-05

Rolle: Senior-Entwickler Policy-Engine

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, wie die Policy-Schicht auf jeden Zustand reagiert, der keine saubere, vollständige Trefferliste liefert. Jeder Zustand erhält genau einen Entscheid, genau einen Fehlercode aus §06 (`POLICY_BLOCKED` oder `PRIVACY_UNAVAILABLE`) und genau ein Audit-Merkmal ohne Inhaltsdaten.

| In diesem Dokument | Anderswo |
|---|---|
| Zustände der Schritte 3 und 4 (§02), ihr Entscheid, HTTP-Status, Audit-Merkmal | Prüfkette der Modellausgabe V01 bis V12: `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md` |
| Herleitung des Grundentscheids `baseline_decision` (Schnittstelle U1) aus `unknown_content` | Auswertung der Treffer R1 bis R12: `docs/design/pipeline/policy/auswertungssemantik.md` |
| Wertebereich von `uncertain`, `unknown_language`, `unknown_content` (Semantik) | JSON Schema der Policy: `docs/design/pipeline/policy/policy-schema.md` |
| Abgrenzung 403 gegen 503 für die Datenschutzprüfung | Schritte 1, 2, 5 bis 8 (Auth, Schema, Transformation, Provider, Output): `docs/architecture/anfrage-lebenszyklus-und-fehlerpfade.md` |

Die Zustände FS-01 bis FS-25 verweisen auf die Fehlerpfade FP-nn des Lebenszyklus-Dokuments. Fehler der Ausgabeprüfung (FC-5, FP-29) sind nicht Teil dieser Tabelle; dort gilt bereits `503` / `blocked_output` / `output_filter_failed`.

## 2. Felder der Policy und ihre Wertebereiche

| Feld | Zulässige Werte | Bedeutung | Quelle |
|---|---|---|---|
| `uncertain` | nur `block` | Aktion für einen Treffer unter der Schwelle seiner Regel und für unsichere Klassifikationssignale (FS-22, FS-23). Wirkt nur verschärfend (R3 der Auswertung). | §03 Policy-Format; §02 Schritt 4; PRV-083; Schema A-02 |
| `unknown_language` | nur `block` | Aktion, wenn eine Sprache eines Textfelds nicht bestimmbar ist oder nicht in `supported_languages` liegt (FS-20). | §03 Detektion «Unbekannte Sprache im externen MVP blockieren»; Schema A-02 |
| `unknown_content` | `block`, `block_unless_approved_low_risk_use_case` | Herleitung des Grundentscheids für unklassifizierten Inhalt (Abschnitt 6). | §03 Datenklasse UNKNOWN, Policy-Format; Schema A-02 |

Regeln zu den Wertebereichen:

1. Jeder andere Wert (z. B. `allow`, `warn`, `log`, `dry_run`) ist ungültig. Beim Speichern antwortet die API mit 400 `INVALID_REQUEST`; beim Laden im Anfragepfad entsteht FS-02.
2. Es gibt keinen Wert, der «weiterleiten ohne Prüfung» bedeutet. Ein Beobachtungsmodus bräuchte zuerst eine eigene Semantik (Schema OP-2) und darf nie Egress ohne Prüfung erlauben (§03 «Dry-run nie als externe Bypass-Route»).
3. **Annahme FC-A1:** Dass `uncertain` und `unknown_language` nur `block` kennen, ist eine Lesart von §03: Die Spezifikation zeigt nur diesen Wert und verlangt für unbekannte Sprache im externen MVP ausdrücklich die Sperre. Der Prüfer behandelt beide Felder als Dimension mit einem Wert, damit eine spätere Erweiterung als fehlende Tabellenzeile auffällt (Mutation «uncertain: allow in domain», Abschnitt 9).

## 3. Regeln

| Nr. | Regel | Bezug |
|---|---|---|
| RF-1 | Jeder Zustand ausser FS-25 ist ein Ausfallzustand. Sein Entscheid ist BLOCK, unabhängig von jeder Policy-Einstellung. Es wird kein Freigabeobjekt erzeugt und kein Provider-Adapter aufgerufen. | §03 Fail closed; INV-01, INV-02 |
| RF-2 | Ursachenklasse `platform_fault` (Abschnitt 4): 503 `PRIVACY_UNAVAILABLE`, Audit `completed` / `privacy_unavailable` / `<reason_code>`, `input_category_counts` = `{}`, kein `decision`, kein Header `X-Privacy-Decision`. | §06; Audit-Ereignisse Abschnitt 3 und Regel 12 |
| RF-3 | Ursachenklassen `config_absent`, `result_unusable`, `content_policy`: 403 `POLICY_BLOCKED`, Audit `completed` / `blocked_input` / `<reason_code>`, `decision` = `block`, Header `X-Privacy-Decision: block`. | §06; Auswertung R11 |
| RF-4 | Ein ungültiges oder unvollständiges Modellresultat wird als Ganzes verworfen. Es gibt kein Teilresultat. Regeltreffer bleiben gültig und werden gezählt (Annahme FC-A4); sie können den Entscheid nur verschärfen, er ist ohnehin BLOCK. | §03 Verarbeitungsstrategie 3; INV-03; PRV-031 |
| RF-5 | FS-25 (vollständige, gültige Klassifikation) ist kein Ausfallzustand. Der Grundentscheid ist `allow` genau dann, wenn alle Bedingungen U1-1 bis U1-5 (Abschnitt 6) erfüllt sind; dann CONTINUE. Sonst BLOCK mit 403 und `unknown_content_not_approved`. | §03 UNKNOWN; PRV-009, PRV-039 |
| RF-6 | CONTINUE ist keine Freigabe. Es übergibt `baseline_decision = allow` an `evaluate()`; Trefferaktionen, Plattform-Minimum, Transformation und Egress-Recheck gelten weiter. Der Wert ALLOW kommt in dieser Tabelle nicht vor. | §03 Verarbeitungsstrategie 4 und 5 |
| RF-7 | Treten mehrere Zustände gleichzeitig auf, gilt der erste in der festen Vorrangliste (Abschnitt 7). | §03 Detektion «deterministisch»; PRV-038 |
| RF-8 | Keine Eingabe dieser Tabelle ist eine vom Modell gemeldete Grösse, die freigeben kann: weder Konfidenz noch `status: "complete"` noch eine leere `entities`-Liste. Modellangaben wirken nur in sperrender Richtung (FS-10, FS-15, FS-21, FS-22). | §03 «Selbst gemeldete Modellkonfidenz ist keine verlässliche Freigabebedingung», «beweist keine Anonymität»; PRV-033 |
| RF-9 | Das Audit-Merkmal besteht nur aus `event_type`, `status`, `reason_code` aus geschlossener Liste und Zählwerten. Kein Validierungsdetail, kein Feldname des Modells, kein Text, kein Hash. | §04 Audit und Fehler; INV-34 |
| RF-10 | Vorschau (`/api/v1/privacy/preview`): Zustände mit 403 liefern dort 200 mit `decision: block` ohne `transformed_text` (API-ABW-16, Vorschlag); Zustände mit 503 bleiben 503. | §06 Preview; INV-12 |

### 3.1 Umsetzung von RF-8 (Konfidenz)

1. Das Modellschema hat kein Konfidenzfeld. Meldet das Modell eines, ist das ein Zusatzfeld und führt zu FS-10 (Klassifikator-Dokument G5).
2. Die Engine setzt für Modelltreffer eine eigene, feste Konfidenz je Kategorie (Auswertung A2, OP-PE-03). Liegt sie unter der Schwelle, wird die Aktion durch `uncertain` verschärft (FS-23); sie wird nie abgeschwächt und ein Treffer wird nie verworfen (Auswertung R3).
3. Prüfbar: Es gibt keinen Codepfad, auf dem ein Wert aus der Modellausgabe einen Ausfallzustand in CONTINUE überführt. Der Prüfer erzwingt das für die Tabelle (C3); im Produktcode ist es ein Property-Test (PRV-033, Abnahme «Kein Codepfad wandelt einen Treffer aufgrund Modellkonfidenz in ALLOW»).

## 4. Abgrenzung 403 `POLICY_BLOCKED` gegen 503 `PRIVACY_UNAVAILABLE`

**Regel RF-B:** 503 `PRIVACY_UNAVAILABLE` genau dann, wenn eine Komponente der Datenschutzprüfung (Policy-Speicher, Klassifizierer-Laufzeit, Regel-Scanner, Validator, Auswertung) ihre Funktion nicht erbracht hat und die Ursache in der Plattform liegt, nicht im Inhalt der Anfrage oder in einer gültigen Konfiguration. In allen anderen Ausfallzuständen 403 `POLICY_BLOCKED`.

Prüffrage für die Einordnung: «Würde dieselbe Anfrage mit derselben Policy-Version auf einer fehlerfreien Plattform zum selben Ergebnis führen?» Ja → 403. Nein oder unbestimmt wegen Plattformfehler → 503. «Fehlerfrei» heisst: alle Komponenten erreichbar und innerhalb ihrer Ressourcengrenzen, gespeicherte Policy integer und gültig, Modell- und Laufzeitversionen wie gepinnt, kein Programmfehler. Deshalb sind FS-02, FS-08 und FS-09 503, obwohl sie bei unveränderter Plattform reproduzierbar auftreten; FS-03 (keine Aktivierung) ist dagegen ein gültiger Konfigurationszustand des Mandanten und 403.

| Ursachenklasse | Zustände | Status | Was die Person tun kann |
|---|---|---|---|
| `platform_fault` | FS-01, FS-02, FS-04 bis FS-09 | 503 | später erneut versuchen; Betrieb wird alarmiert |
| `config_absent` | FS-03 | 403 | Administration muss eine Policy aktivieren |
| `result_unusable` | FS-10 bis FS-19 | 403 | Anfrage ändern (kürzen, anders formulieren) |
| `content_policy` | FS-20 bis FS-24 | 403 | vertrauliche Angaben entfernen oder Sprache wechseln |

Begründung:

1. **Wiederholbarkeit.** 503 signalisiert eine vorübergehende Störung; Fehlerkatalog R6 erklärt 503 aus Schritt 4 für wiederholbar. Ein inhaltlich bedingtes Ergebnis wäre bei Wiederholung gleich und würde nur Last erzeugen; gängige SDKs wiederholen 5xx automatisch (api-vertrag API-ABW-24; Beispiel: das offizielle OpenAI-Python-SDK wiederholt 408, 409, 429 und Status ab 500 standardmässig zweimal, https://github.com/openai/openai-python/blob/main/README.md, abgerufen 15.12.2026).
2. **Schutz vor Missbrauch.** Ein ungültiges Modellresultat kann durch Prompt Injection im Original ausgelöst sein (T17). Als 503 könnte ein Client durch Wiederholung die Laufzeit belasten oder Zustände der Laufzeit abtasten.
3. **Betrieb.** Nur 503-Zustände zählen für Schutzschalter und Verfügbarkeitsalarm (Klassifikator-Dokument Abschnitt 5 Regel 5). Ein Integritätsfehler der eigenen Policy (FS-02) ist ein Plattformfehler und muss alarmieren, auch wenn eine Wiederholung erst nach Behebung hilft.
4. **Eindeutigkeit im Audit.** HTTP-Status und Audit-Status beschreiben denselben Zustand: 403 ↔ `blocked_input`, 503 ↔ `privacy_unavailable`. Das löst den Widerspruch W-2 und W-5 des Lebenszyklus-Dokuments im Sinn von OP-LZ-02 Option A (Änderungsvorschlag ÄV-FC-01).
5. **Grenzfälle.** OOM (FS-06) kann durch eine lange Eingabe begünstigt sein, wird aber als Ressourcenzustand der Laufzeit geführt, weil die Eingabelänge vorher durch FS-18 begrenzt ist. Ein unvollständiger Antwortumschlag (FS-07) stammt von der Runtime, nicht aus dem Modelltext, und ist deshalb 503 (Klassifikator-Dokument V01).

## 5. Entscheidungstabelle

Maschinenlesbar mit allen 100 Kombinationen (25 Zustände × 4 Einstellungen): `spikes/policy/policy-fail-closed/failure-decision-table.json`. Einstellungen sind das Kreuzprodukt `uncertain` {block} × `unknown_language` {block} × `unknown_content` {block, block_unless_approved_low_risk_use_case} × `low_risk_use_case_approved` {false, true}. Für FS-01 bis FS-24 ist das Ergebnis in allen vier Spalten gleich (RF-1); die Tabelle zeigt es deshalb einmal.

Audit-Merkmal immer `event_type = completed`. Kürzel: PU = `privacy_unavailable`, BI = `blocked_input`. «neu» und «verschoben» siehe ÄV-FC-01, ÄV-FC-02.

| Zustand | Beschreibung | Entscheid | HTTP / Code | Audit `status` / `reason_code` | Test | FP |
|---|---|---|---|---|---|---|
| FS-01 | Policy-Snapshot nicht ladbar (Speicher nicht erreichbar, Zeitlimit) | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `policy_unavailable` | T03 | FP-11 |
| FS-02 | Policy geladen, Validierung beim Laden scheitert (Schema, Digest, Wert ausserhalb Wertebereich) | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `policy_unavailable` | T03 | FP-11 |
| FS-03 | Keine wirksame Policy-Aktivierung für Mandant und Route | BLOCK | 403 `POLICY_BLOCKED` | BI / `policy_missing` (neu) | T03 | FP-10 |
| FS-04 | Klassifizierer nicht erreichbar | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `detector_unavailable` | T03, T16 | FP-12 |
| FS-05 | Klassifizierer-Timeout | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `detector_timeout` | T03, T16 | FP-12 |
| FS-06 | OOM, Ressourcen erschöpft, Warteschlange voll | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `detector_unavailable` | T16 | FP-12 |
| FS-07 | Antwortumschlag unvollständig oder Abschlussgrund unbekannt | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `detector_unavailable` | T16 | FP-12 |
| FS-08 | Modell-, Runtime-, Schema- oder Prompt-Version weicht von der gepinnten ab | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `classifier_version_mismatch` (neu) | T18 | FP-12 |
| FS-09 | Ausnahme in Regel-Scanner, Validator oder `ContractError` der Auswertung (R12) | BLOCK | 503 `PRIVACY_UNAVAILABLE` | PU / `engine_fault` (neu) | T03 | FP-32 |
| FS-10 | Schemafehler der Modellausgabe (JSON ungültig, Zusatzfeld inkl. Konfidenz, Pflichtfeld fehlt, Typ, Version, unbekannter `risk_flag`) | BLOCK | 403 `POLICY_BLOCKED` | BI / `detector_invalid_result` (verschoben) | T16 | FP-13 |
| FS-11 | Unbekannter Entitätstyp im Modellresultat (`TYPE_UNKNOWN`, `TYPE_NOT_ALLOWED`) | BLOCK | 403 `POLICY_BLOCKED` | BI / `detector_invalid_result` (verschoben) | T17 | FP-13 |
| FS-12 | Widersprüchliches Resultat (Zitat mit zwei Typen, Duplikate) | BLOCK | 403 `POLICY_BLOCKED` | BI / `detector_invalid_result` (verschoben) | T17 | FP-13 |
| FS-13 | Span ungültig: `start`/`end` passen nicht zum Textslice, Zitat nicht auffindbar oder mehrdeutig | BLOCK | 403 `POLICY_BLOCKED` | BI / `detector_invalid_result` (verschoben) | T16, T17 | FP-13 |
| FS-14 | Offset-Mapping Analyseansicht → Original scheitert | BLOCK | 403 `POLICY_BLOCKED` | BI / `offset_mapping_failed` (verschoben) | T17 | FP-18 |
| FS-15 | `status` ungleich `complete` | BLOCK | 403 `POLICY_BLOCKED` | BI / `analysis_incomplete` (neu) | T18 | FP-13 |
| FS-16 | Resultat für einen von mehreren Textabschnitten fehlt | BLOCK | 403 `POLICY_BLOCKED` | BI / `analysis_incomplete` (neu) | T17 | FP-13 |
| FS-17 | Trunkierung der Ausgabe (Ausgabelimit erreicht, JSON abgeschnitten, Limit gesättigt) | BLOCK | 403 `POLICY_BLOCKED` | BI / `analysis_truncated` (neu) | T18 | FP-13 |
| FS-18 | Eingabe über Analyselimit oder Kontextfenster | BLOCK | 403 `POLICY_BLOCKED` | BI / `analysis_truncated` (neu) | T18 | FP-15 |
| FS-19 | Kodierter Inhalt nicht sicher analysierbar | BLOCK | 403 `POLICY_BLOCKED` | BI / `encoded_content_unanalyzable` | T18 | FP-15 |
| FS-20 | Sprache unbekannt, nicht bestimmbar oder nicht in `supported_languages`, auch als Teil eines gemischten Texts | BLOCK | 403 `POLICY_BLOCKED` | BI / `language_unsupported` | T18 | FP-14 |
| FS-21 | Inhaltlicher `risk_flag` gesetzt (`HEALTH`, `SOCIAL_AID`, `BIOMETRIC`, `CRIMINAL`) | BLOCK | 403 `POLICY_BLOCKED` | BI / `policy_block` | T17 | FP-16 |
| FS-22 | `risk_flag` `POSSIBLE_INJECTION` gesetzt | BLOCK | 403 `POLICY_BLOCKED` | BI / `uncertain_classification` | T17 | FP-17 |
| FS-23 | Treffer unter der Schwelle (unsichere Kategorie) | BLOCK | 403 `POLICY_BLOCKED` | BI / `uncertain_classification` | T17 | FP-17 |
| FS-24 | Bekannter Typ ohne Policy-Regel (deny by default, Auswertung R2) | BLOCK | 403 `POLICY_BLOCKED` | BI / `policy_block` | T17 | FP-16 |

FS-25 «Klassifikation vollständig und gültig, unklassifizierter Inhalt bleibt (mit oder ohne Treffer)», Test T17 (inhaltlich auch T01):

| `unknown_content` | `low_risk_use_case_approved` | Entscheid | HTTP / Code | Audit |
|---|---|---|---|---|
| `block` | false | BLOCK | 403 `POLICY_BLOCKED` | BI / `unknown_content_not_approved` (neu) |
| `block` | true | BLOCK | 403 `POLICY_BLOCKED` | BI / `unknown_content_not_approved` (neu) |
| `block_unless_approved_low_risk_use_case` | false | BLOCK | 403 `POLICY_BLOCKED` | BI / `unknown_content_not_approved` (neu) |
| `block_unless_approved_low_risk_use_case` | true | CONTINUE (`baseline_decision = allow`) | Ergebnis der Auswertung | Ergebnis der Auswertung (`succeeded` oder `blocked_input`) |

Hinweise:

1. FS-21: Die Signale entsprechen der Klasse HIGH_RISK (Default BLOCK, §03; im MVP für echte Kunden ausgeschlossen). Zählwert `HIGH_RISK` je Signal in `input_category_counts` (Annahme FC-A5).
2. FS-22: §03 nennt Injection-Signale nur als ergänzende Heuristik. Hier wird das Signal nicht als Sicherheitsgrenze genutzt, sondern als Hinweis, dass das Klassifikationsresultat manipuliert sein kann; deshalb `uncertain` (Annahme FC-A3, OP-FC-03).
3. FS-24 ist streng genommen kein Ausfall, sondern deny by default nach Auswertung R2. Er steht hier, weil «unbekannter Typ» im Auftrag liegt: Ein Typ, den das Modellschema kennt, die Policy aber nicht regelt, sperrt; ein Typ, den das Modellschema nicht kennt, macht das ganze Resultat ungültig (FS-11).
4. FS-11 sperrt unabhängig von `uncertain`. §02 Schritt 4 verlangt, unbekannte Kategorien «nach Policy» zu behandeln, und PRV-083 nennt als Abnahme «Aktion gemäss `uncertain`». Das Ergebnis ist identisch, solange `uncertain` nur `block` kennt (FC-A1); die Grundlage für die feste Sperre ist §03 «nicht eindeutig zuordenbare Resultate sperren». Wird `uncertain` je erweitert, darf FS-11 nicht mitgelockert werden; PRV-083 ist dann entsprechend zu präzisieren (OP-FC-06).

## 6. Semantik von `unknown_content` (Schnittstelle U1)

**Unklassifizierter Inhalt** ist jeder Teil eines geprüften Textfelds, der nicht in einem validierten Treffer-Span liegt. Er existiert praktisch in jeder Anfrage. Ein Resultat ohne Treffer beweist keine Anonymität (§03). Deshalb wirkt der Grundentscheid in jeder Anfrage als Untergrenze, mit und ohne Treffer (Auswertung R9; beantwortet OP-PE-04 mit Option B).

`baseline_decision = allow` genau dann, wenn alle Bedingungen erfüllt sind, sonst `block`:

| Nr. | Bedingung | Herkunft des Werts |
|---|---|---|
| U1-1 | `unknown_content == block_unless_approved_low_risk_use_case` | Policy-Version der Momentaufnahme |
| U1-2 | Die Route der Anfrage trägt eine aktive Freigabe eines Low-Risk-Anwendungsfalls, die in derselben Momentaufnahme liegt wie die Policy | Control Plane, serverseitig; nie aus Header oder Body des Clients |
| U1-3 | Die Freigabe ist nicht abgelaufen oder widerrufen; ist sie auf bestimmte Akteure (Servicekonto, Webchat-Mitglied) eingeschränkt, gehört der Akteur dazu | Control Plane |
| U1-4 | Kein Zustand FS-01 bis FS-24 liegt vor | diese Tabelle |
| U1-5 | Die Freigabe wurde als Lockerung mit zweiter berechtigter Identität aktiviert | §03 Policy-Format; §04 Rollen; INV-32 |

U1-2, U1-3 und U1-5 folgen aus Annahme FC-A2; nur U1-1 und U1-4 stehen so in der Spezifikation.

**Annahme FC-A2 (Low-Risk-Anwendungsfall):** Ein freigegebener Low-Risk-Anwendungsfall ist ein versionierter Datensatz der Control Plane mit Kennung, Zweckbeschreibung, zulässigen Datenklassen (Obergrenze wie `model_routes.data_class_limit`, §05), Gültigkeit und Freigabe. Er wird einer Route zugeordnet. Die Spezifikation definiert den Begriff nicht (GAP-RA-02, PRV-009, PRV-039); Datenmodell und Editor fehlen und sind ein offener Punkt (OP-FC-01).

Folgen:

1. Mit `unknown_content: block` sperrt jede Anfrage auf der Route. Das ist die strengste Einstellung, faktisch eine geschlossene Route. Sie bleibt zulässig, z. B. bis zur Freigabe eines Anwendungsfalls.
2. CONTINUE erlaubt nur die reguläre Auswertung. HIGH_RISK, SECRET, CH_ID, CONFIDENTIAL sperren weiterhin nach Regel und Plattform-Minimum.
3. Die Freigabe ändert nichts an FS-01 bis FS-24 (U1-4). Der Prüfer weist für diese Zustände in der Spalte «freigegeben» BLOCK nach.
4. **Demo D1 (Charter §13):** Der Demo-Schnitt nennt «Freigabe von UNKNOWN-Anwendungsfällen» ausdrücklich als «nicht im Demo D1»; das Vier-Augen-Prinzip ist ebenfalls nicht im Demo. Zusammen mit dieser Semantik (Grundentscheid als Untergrenze in jeder Anfrage) sperrt dann jede Demo-Anfrage auf der externen Route. **Annahme FC-A6:** Die Demo-Route trägt eine fest konfigurierte, nicht editierbare Freigabe «synthetische Demotexte»; die Oberfläche zeigt sie an. Das ist eine Abweichung vom Demo-Schnitt und erfüllt U1-5 nicht (keine zweite Identität); sie ist nur zulässig, weil das Demo ausschliesslich synthetische Daten verarbeitet und nicht produktiv betrieben wird. Der Widerspruch wird hier nicht aufgelöst, sondern zum Entscheid vorgelegt (OP-FC-02).

## 7. Vorrang bei Mehrfachzuständen (RF-7)

Feste Reihenfolge (erste Übereinstimmung gilt), maschinenlesbar im Feld `precedence`:

1. Plattformfehler: FS-01, FS-02, FS-09, FS-08, FS-04, FS-05, FS-06, FS-07
2. Konfiguration: FS-03
3. Abdeckung: FS-18, FS-17, FS-15, FS-16
4. Gültigkeit des Resultats: FS-10, FS-11, FS-12, FS-13, FS-14, FS-19
5. Inhalt und Policy: FS-20, FS-21, FS-22, FS-23, FS-24
6. FS-25

Begründung: Fällt eine Komponente aus, ist die Prüfung unvollständig; ein gleichzeitig vorhandener Regeltreffer ändert am Entscheid BLOCK nichts, das Audit soll aber den Ausfall zeigen (Teilresultate werden bei `privacy_unavailable` nicht gezählt, Audit Regel 12). Abdeckungsfehler stehen vor Einzelbefunden, weil sie alle weiteren Befunde entwerten. Beispiel (synthetisch): Regel-Scanner meldet eine IBAN, Klassifizierer läuft in den Timeout → FS-05, 503, `input_category_counts = {}`.

## 8. Ablauf

```mermaid
flowchart TD
  A[Schritt 3: Policy laden] -->|Fehler| B1[FS-01/02: 503]
  A -->|keine Aktivierung| B2[FS-03: 403]
  A --> C[Schritt 4: Regeln + Klassifizierer]
  C -->|Komponente ausgefallen| B1b[FS-04 bis FS-09: 503]
  C -->|Resultat unvollständig oder ungültig| B3[FS-10 bis FS-19: 403]
  C -->|Sprache, Risikosignal, unsicher, ohne Regel| B4[FS-20 bis FS-24: 403]
  C -->|vollständig und gültig| D{U1-1 bis U1-5 erfüllt?}
  D -->|nein| B5[FS-25: 403]
  D -->|ja| E[evaluate mit baseline allow, danach Transformation und Egress-Recheck]
```

## 9. Prototyp und Ergebnis

| Datei | Inhalt |
|---|---|
| `spikes/policy/policy-fail-closed/failure-decision-table.json` | Zustände, Einstellungsdimensionen, Ursachenklassen, Audit-Vokabular, Vorrangliste, 100 Zeilen |
| `spikes/policy/policy-fail-closed/check_table.py` | Prüfer, nur Python-Standardbibliothek |

Prüfungen: C1 Vollständigkeit (jede Kombination genau eine Zeile), C2 keine doppelte Zeile und kein Wert ausserhalb des Wertebereichs, C3 kein Ausfallzustand führt zu ALLOW oder CONTINUE, C4 jede Zeile entspricht der aus RF-1 bis RF-5 hergeleiteten Erwartung, C5 Konsistenz HTTP / Code / Audit-Status / Header und `reason_code` aus der Liste des Status, C6 Testzuordnung nur T03, T16, T17, T18, C7 Vorrangliste vollständig, Plattformfehler zuerst, FS-25 zuletzt, C8 Audit ohne Freitextfelder. C4 prüft zusätzlich, dass das Feld `failure` und die deklarierte Zuordnung `cause_classes` mit RF-2/RF-3 übereinstimmen. Ein Mutationstest prüft, dass dreizehn absichtlich fehlerhafte Kopien abgelehnt werden.

Befehl (ausgeführt am 15.12.2026 im Repository-Wurzelverzeichnis, nach der Prüfung erneut ausgeführt):

```
python3 -I spikes/policy/policy-fail-closed/check_table.py
```

Ergebnis (Exit-Code 0):

```
states=25 setting_combinations=4 expected_rows=100 rows=100
failure_rows=96 failure_rows_not_block=0
by_outcome: {('BLOCK', 403): 67, ('BLOCK', 503): 32, ('CONTINUE', None): 1}
ok   mutation: drop one row
ok   mutation: duplicate one row
ok   mutation: failure state to CONTINUE
ok   mutation: value ALLOW
ok   mutation: 403 with privacy_unavailable
ok   mutation: timeout mapped to 403
ok   mutation: clean state CONTINUE without approval
ok   mutation: uncertain: allow in domain
ok   mutation: state without test mapping
ok   mutation: free-text field in audit
ok   mutation: unknown reason code
ok   mutation: failure flag cleared
ok   mutation: cause class platform_fault declared as 403
checks=passed errors=0 mutations_caught=13/13
```

Grenze: Der Prüfer belegt Vollständigkeit und Widerspruchsfreiheit der Tabelle, nicht ihre Umsetzung. Für den Produktcode gehört je Zustand ein Test mit Fake-Klassifizierer und Fake Provider dazu (null Verbindungen für die `request_id`, T03, T16).

## 10. Änderungsvorschläge

| Nr. | Vorschlag | Begründung |
|---|---|---|
| ÄV-FC-01 | In `docs/design/observability/audit-ereignisse.md` `detector_invalid_result` und `offset_mapping_failed` von `privacy_unavailable` nach `blocked_input` verschieben. | 403 ↔ `blocked_input`, 503 ↔ `privacy_unavailable` (Abschnitt 4, Punkt 4); löst W-2 im Sinn von OP-LZ-02 Option A |
| ÄV-FC-02 | Neue `reason_code`: unter `blocked_input` `policy_missing`, `analysis_incomplete`, `analysis_truncated`, `unknown_content_not_approved`; unter `privacy_unavailable` `engine_fault`, `classifier_version_mismatch`. | ohne sie sind FS-03, FS-08, FS-09, FS-15 bis FS-18, FS-25 im Audit nicht unterscheidbar; `analysis_truncated` entspricht OP-LZ-06 Option A |
| ÄV-FC-03 | Bedingte Regel im Audit-Schema: `blocked_input` mit `reason_code = policy_missing` ohne `policy_id` und `policy_version`. | bei FS-03 gibt es keine Policy; heute verlangt `blocked_input` beide Felder |
| ÄV-FC-04 | Lebenszyklus FP-10 von `privacy_unavailable` auf `blocked_input` / `policy_missing` und FP-11 von «Code offen» auf 503 `PRIVACY_UNAVAILABLE` setzen; FP-32 in den Schritten 3 und 4 (vor dem Freigabeobjekt) von `internal_error` / `internal_failure` und «Code offen» auf 503 / `privacy_unavailable` / `engine_fault` (FS-09). | einheitliche Regel RF-B; FP-11 und FP-32 vor dem Versand sind Plattformfehler der Datenschutzprüfung. Falls OP-LZ-01 Option A (`SERVICE_UNAVAILABLE`, `INTERNAL_ERROR`) angenommen wird, sind FS-01, FS-02 und FS-09 neu zuzuordnen |
| ÄV-FC-05 | Klassifizierer-Portvertrag (`docs/design/pipeline/classifier/port-vertrag.md`) angleichen: Überlänge vor dem Adapteraufruf (`InputTooLong`) als 403 / `blocked_input` / `analysis_truncated` (FS-18) statt Vorschlag 413 / `rejected` / `limit_exceeded` (OP-PC-02); ungültige Modellausgabe als `detector_invalid_result` unter `blocked_input` statt `uncertain_classification` (OP-PC-01); Pin-Abweichung als `classifier_version_mismatch` statt `detector_unavailable`; Vertragsbruch (`VALIDATOR_FAULT`) als `engine_fault` statt `detector_invalid_result`. | §03 verlangt bei Überlänge «blockieren»; der Auftrag lässt für diese Zustände nur `POLICY_BLOCKED` oder `PRIVACY_UNAVAILABLE` zu. Ohne Angleichung trägt derselbe Zustand in zwei Dokumenten verschiedene Codes |

## 11. Annahmen

| Nr. | Annahme |
|---|---|
| FC-A1 | `uncertain` und `unknown_language` kennen nur `block` (Abschnitt 2). |
| FC-A2 | Low-Risk-Anwendungsfall als versionierter, routengebundener Datensatz mit Vier-Augen-Freigabe (Abschnitt 6). |
| FC-A3 | `POSSIBLE_INJECTION` wird als unsichere Klassifikation behandelt und sperrt (FS-22). |
| FC-A4 | Bei `result_unusable` und `content_policy` enthält `input_category_counts` die Treffer des Regel-Scanners und, falls gültig, des Modells; bei `privacy_unavailable` `{}`. |
| FC-A5 | Inhaltliche `risk_flags` zählen als `HIGH_RISK` in `input_category_counts`. |
| FC-A6 | Demo D1 nutzt eine fest konfigurierte Freigabe «synthetische Demotexte» für die Demo-Route; Abweichung vom Demo-Schnitt (Charter §13) und von U1-5, zum Entscheid vorgelegt (OP-FC-02). |

## 12. Auswirkungen auf das Backlog

- POL-01: `baseline_decision` nach U1-1 bis U1-5; Tabelle als Datendatei in die Testsuite übernehmen (nach Phasentor per Pull Request).
- PRIV-01: Fehlerklassen des Klassifizierer-Ports auf FS-04 bis FS-19 abbilden; Property-Test zu RF-8.
- AUD-01: ÄV-FC-01 bis ÄV-FC-03 im Schema und in den DB-CHECKs; ÄV-FC-05 mit dem Portvertrag abgleichen.
- QA-01: je Zustand ein Fixture mit Fake-Klassifizierer und Fake-Provider-Zähler (T03, T16, T17, T18).
- UI-01: Meldungstexte für 403 und 503 nach Ursachenklasse (Abschnitt 4, Spalte «Was die Person tun kann»).

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-FC-01 | Datenmodell und Freigabeprozess für Low-Risk-Anwendungsfälle (GAP-RA-02) | A: Datensatz an der Route (FC-A2). B: Attribut am Servicekonto. C: Feld in der Policy selbst. | A; die Freigabe gehört zur Route und ihrer Datenklassengrenze. Entscheid Owner LeLu KLG und Privacy Owner |
| OP-FC-02 | Freigabe «synthetische Demotexte» für Demo D1 (FC-A6); widerspricht dem Demo-Schnitt «Freigabe von UNKNOWN-Anwendungsfällen nicht im Demo D1» | A: fest konfiguriert, sichtbar, nur für die Demo-Route, ohne Vier-Augen-Freigabe. B: keine Freigabe, jede Anfrage auf der externen Route sperrt. C: im Demo `unknown_content` nur bei Anfragen ohne Treffer anwenden (OP-PE-04 Option A); lockert die Semantik dieses Dokuments und ist deshalb nicht empfohlen. | A, mit sichtbarem Hinweis «Demo, nur synthetische Daten»; B macht das Demo unbrauchbar. Entscheid Chefarchitekt/PO und Owner LeLu KLG vor Umsetzung D1 |
| OP-FC-03 | Behandlung von `POSSIBLE_INJECTION` (FC-A3, GAP-LAI-10) | A: sperren (wie hier). B: nur Kennzahl, keine Wirkung. | A bis zur Messung falsch positiver Sperren im Benchmark |
| OP-FC-04 | Neue und verschobene `reason_code` (ÄV-FC-01 bis ÄV-FC-03, ÄV-FC-05); konkurriert mit OP-PC-01 im Portvertrag | A: wie hier (`detector_invalid_result` unter `blocked_input`, neue Codes). B: OP-PC-01 (`uncertain_classification` für unbrauchbare Modellausgabe, `detector_invalid_result` nur für Vertragsbrüche unter `privacy_unavailable`). | A; B vermischt «Treffer unter der Schwelle» mit «Resultat unbrauchbar» und macht beide im Audit ununterscheidbar |
| OP-FC-06 | PRV-083 nennt für unbekannte Typen «Aktion gemäss `uncertain`», FS-11 sperrt fest (Hinweis 4 zu Abschnitt 5) | A: PRV-083 präzisieren (unbekannter Typ im Modellresultat macht das Resultat ungültig). B: FS-11 an `uncertain` koppeln. | A; B würde bei einer späteren Erweiterung von `uncertain` ein unzuordenbares Resultat lockern |
| OP-FC-05 | Verhältnis zu OP-LZ-01 (Zusatzcode `SERVICE_UNAVAILABLE`) für FS-01, FS-02, FS-09 | A: bei `PRIVACY_UNAVAILABLE` bleiben (wie hier). B: Zusatzcode nach Entscheid OP-LZ-01. | A, solange §06 nicht erweitert ist |
