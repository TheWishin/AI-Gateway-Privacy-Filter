# User Stories Epic 04: Policy Engine, Transformation und Egress-Recheck

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P04 und P10, §02 Request Lifecycle 3 bis 5, §03 «Datenklassen», «Verarbeitungsstrategie», «Policy-Format», «Transformation», «Fail closed», §04 Rollen und Policy Tampering, §07 Policy Editor, §10 T01, T03, T08, T09, §11 Spec-Tickets POL-01 und PRIV-02; Anforderungen FR-025 bis FR-027, FR-041, FR-044, FR-045, PRV-009, PRV-010, PRV-038, PRV-041, PRV-074 bis PRV-092; Invarianten INV-01 bis INV-03, INV-06, INV-12, INV-30 bis INV-32; Demo-Schnitt D1 (Team-Charter §13)

## 1. Zweck und Abgrenzung

Dieses Dokument enthält die User Stories für Policy-Entscheid, Policy-Lebenszyklus, Transformation und erneuten Egress-Check. Es ist Rohmaterial für den priorisierten Backlog und wiederholt die Spezifikation nicht.

| Im Epic | Nicht im Epic (anderes Epic) |
|---|---|
| Policy laden, validieren, entscheiden (POL-01) | Kandidaten aus Regeln (Epic 02, PRIV-01) und Klassifikator (Epic 03) |
| Versionen, Aktivierung, Vier-Augen-Prinzip, Rollback, Dry-run, Vergleich | Policy-Editor als Oberfläche (Epic Verwaltungsoberfläche, UI-01) |
| Platzhalter, `[REDACTED]`, Kollisionen, Egress-Recheck (PRIV-02) | Ergebnisfilter der Modellantwort (PRIV-03), Provider-Payload (ROUTE-01) |
| Entscheid-Metadaten für Audit und Header | Audit-Speicherung (AUD-01), Privacy-Vorschau als Endpunkt (ST-API-17) |

## 2. Konventionen

1. Kriterien in der Form Gegeben/Wenn/Dann. Kennzeichen: (P) Positivfall, (N) Negativfall, (G) Grenzfall, (F) Fail-closed-Fall.
2. «Sperre» heisst: Entscheid BLOCK, keine Verbindung zum Anbieter (Fake Provider zählt 0 Aufrufe), kein Originalwert in Fehlertext, Log oder Audit.
3. «Aktion» einer Entscheidung: Rangfolge BLOCK > REDACT > PSEUDONYMIZE > ALLOW. «Lockerung» heisst: Die neue Version ist gegenüber der aktiven in mindestens einer Dimension weniger streng (Aktion je Kategorie, Schwelle, `mode`, `uncertain`, `unknown_language`, `unknown_content`, `supported_languages`, `output_mode`, Regeln). Annahme gemäss threat-model.md Abschnitt 9.5 (Entscheid E-03 offen; dort gilt eine kleinere Schwelle als strenger); nicht vergleichbare Änderungen gelten als Lockerung (INV-32).
4. Grösse: XS (bis 1 Tag), S (bis 3 Tage), M (bis 1 Woche), L (bis 2 Wochen), XL (bis 1 Sprint). Annahme: Richtwerte für eine Person, nach Discovery zu bestätigen (Master v0.2 §11).
5. Stufe: Roadmap S0 bis S7 gemäss Master v0.2 §11. POL-01 und PRIV-02 liegen in S2 («Policy, Transformation»); Nachweis ohne ungeprüften Egress in S3; Oberflächenanteile in S4.
6. Spalte «D1»: Zuordnung zum Demo-Schnitt D1 (Team-Charter §13). D1 enthält «Richtlinie lesen und ändern (versioniert)», Entscheid gemäss §03 und Transformation; nicht enthalten sind Rollenmodell mit Vier-Augen-Prinzip und Freigabe von UNKNOWN-Anwendungsfällen.
7. Beispiele sind synthetisch: `Demo Person`, `demo@example.test`, AHV `756.1234.5678.97` (Prüfziffer 7), IBAN `CH36 0000 0000 0000 0000 0` (MOD-97 Rest 1); nachgerechnet mit `python3 -I` am 15.12.2026. Secret-Kandidaten werden nur beschrieben, nie ausgeschrieben.
8. Typnamen `CH_AHV`, `IBAN`, `EMAIL`, `PERSON`, `SECRET`, `HIGH_RISK` stammen aus dem Policy-Format; die Zuordnung Typ → Datenklasse ist offen (GAP-RA-01) und wird hier als Annahme verwendet.

## 3. Übersicht

| ID | Titel | Grösse | Stufe | D1 | Abhängig von |
|---|---|---|---|---|---|
| ST-POL-01 | Policy-Momentaufnahme je Request, bei Fehler Sperre | M | S2 | ja | API-01, DB-01 |
| ST-POL-02 | Policy-Definition strikt validieren und kompilieren | M | S2 | ja | ST-POL-07 |
| ST-POL-03 | Standardregeln je Datenklasse | M | S2 | ja | ST-POL-02, PRIV-01 |
| ST-POL-04 | Aktionsrangfolge und monotone Entscheidung | S | S2 | ja | ST-POL-03, ST-RULE-14 |
| ST-POL-05 | UNKNOWN, unsichere Treffer und unbekannte Sprache | M | S2 | ja (ohne Low-Risk-Freigabe) | ST-POL-03 |
| ST-POL-06 | Plattform-Minimum nicht abschwächbar | M | S2 | ja | ST-POL-02 |
| ST-POL-07 | Unveränderliche Policy-Versionen mit Digest | M | S2 | ja | DB-01 |
| ST-POL-08 | Aktivierung durch berechtigte Rolle | M | S2 | teilweise (Demo-Administrator) | ST-POL-07, IAM-01 |
| ST-POL-09 | Vier-Augen-Prinzip bei Lockerungen | L | S2 | nein | ST-POL-08, ST-POL-13 |
| ST-POL-10 | Rollback als neue Aktivierung | S | S2 | ja | ST-POL-08 |
| ST-POL-11 | Konsistente Version bei parallelen Requests | S | S2 | ja | ST-POL-01, ST-POL-08 |
| ST-POL-12 | Dry-run ohne Egress | M | S4 | teilweise (über ST-API-17) | ST-POL-03, ST-POL-20 |
| ST-POL-13 | Deterministischer Policy-Vergleich | M | S2 (Funktion), S4 (Anzeige) | nein | ST-POL-02 |
| ST-POL-14 | Eigene Policy für die lokale Route | S | S3 | nein | ST-POL-01, ROUTE-01 |
| ST-POL-15 | Platzhalter `[TYP_n]` je Request | M | S2 | ja | ST-POL-04, ST-RULE-01 |
| ST-POL-16 | REDACT durch `[REDACTED]` | XS | S2 | ja | ST-POL-15 |
| ST-POL-17 | Nutzereigene Platzhalter neutralisieren | M | S2 | ja | ST-POL-15 |
| ST-POL-18 | Transformation nur über validierte Spans | S | S2 | ja | ST-POL-15, ST-RULE-03 |
| ST-POL-19 | Kein Mapping-Speicher, keine Hashes, kein Original im Fehler | S | S2 | ja | ST-POL-15 |
| ST-POL-20 | Unabhängiger Egress-Recheck | L | S2 (Funktion), S3 (Gate) | ja | ST-POL-15 bis ST-POL-18, PRIV-01 |
| ST-POL-21 | Ende-zu-Ende-Nachweis am Fake Provider | M | S3 | ja | ST-POL-20, ST-API-02, AUD-01 |

## 4. Stories: Policy Engine (POL-01)

### ST-POL-01 Policy-Momentaufnahme je Request, bei Fehler Sperre

Als Datenschutzverantwortliche möchte ich, dass jeder Request genau eine konsistente Policy-Version samt Modellfreigabe verwendet, damit jede Entscheidung reproduzierbar ist und ohne gültige Policy nichts hinausgeht.

Quelle: P04; §02 Lifecycle 3; §03 Fail closed («Policy fehlt»); PRV-084, FR-027; INV-30; T03, T09; POL-01 · Abhängigkeiten: API-01, DB-01 · Grösse: M · Stufe: S2

1. (P) Gegeben eine aktive Version v3 für den Scope des Actors. Wenn ein Request verarbeitet wird. Dann wird die Momentaufnahme einmal geladen, und Audit-Ereignis sowie Header `X-Policy-Version` nennen beide v3.
2. (F) Gegeben für den Scope ist keine Version aktiv. Wenn ein Request eintrifft. Dann Sperre mit 503 `PRIVACY_UNAVAILABLE` oder 403 `POLICY_BLOCKED` (Code offen, GAP-RA-08) und 0 Provideraufrufe.
3. (F) Gegeben die Datenbank liefert beim Laden einen Fehler oder einen Digest, der nicht zur Definition passt. Wenn ein Request eintrifft. Dann Sperre, 0 Provideraufrufe, kein Rückgriff auf eine zwischengespeicherte ältere Version.

### ST-POL-02 Policy-Definition strikt validieren und kompilieren

Als Policy admin möchte ich, dass eine Policy beim Speichern gegen ein geschlossenes Schema geprüft und in eine ausführbare Form übersetzt wird, damit fehlerhafte Regeln nie zur Laufzeit wirken.

Quelle: §03 Policy-Format; PRV-074; POL-01 («Policy Compiler»); T09 · Abhängigkeiten: ST-POL-07 · Grösse: M · Stufe: S2

1. (P) Gegeben das illustrative Policy-Format aus §03 mit allen Pflichtangaben. Wenn gespeichert wird. Dann entsteht eine neue Entwurfsversion mit Digest.
2. (N) Gegeben eine Definition mit unbekanntem Feld, unbekannter Aktion (`allow_all`) oder Schwelle ausserhalb `[0, 1]`. Wenn gespeichert wird. Dann 400 `INVALID_REQUEST`, keine Version wird angelegt.
3. (F) Gegeben eine gespeicherte Version, deren Kompilierung zur Laufzeit scheitert. Wenn ein Request sie verwenden würde. Dann Sperre und 0 Provideraufrufe.

### ST-POL-03 Standardregeln je Datenklasse

Als IT-Leitung möchte ich, dass ohne eigene Anpassung die Standardaktionen der Spezifikation gelten, damit die externe Route ab dem ersten Request sicher eingestellt ist.

Quelle: P04; §03 Datenklassen und Standardregeln; FR-025, PRV-001 bis PRV-009; T01; POL-01 · Abhängigkeiten: ST-POL-02, PRIV-01 · Grösse: M · Stufe: S2

1. (P) Gegeben die Standardpolicy und der Text `Bitte schreibe an Demo Person (demo@example.test).` Wenn entschieden wird. Dann PSEUDONYMIZE für `PERSON` `[18, 29)` und `EMAIL` `[31, 48)`.
2. (P) Gegeben eine IBAN `CH36 0000 0000 0000 0000 0` ohne weitere Treffer. Wenn entschieden wird. Dann REDACT.
3. (F) Gegeben je ein Treffer `SECRET`, `HIGH_RISK`, `CH_AHV` (`756.1234.5678.97`) oder `CONFIDENTIAL`. Wenn entschieden wird. Dann BLOCK mit 403 `POLICY_BLOCKED` und 0 Provideraufrufe.

### ST-POL-04 Aktionsrangfolge und monotone Entscheidung

Als Security Engineer möchte ich eine monotone Entscheidungsfunktion mit fester Rangfolge, damit zusätzliche Treffer nie zu einer schwächeren Aktion führen und das Modell keinen Regeltreffer aufheben kann.

Quelle: Leitplanken; P04; §03 Verarbeitungsstrategie 3 und 4; §03 Policy-Format (Rangfolge); FR-026, PRV-038, PRV-076, PRV-033; INV-03; T01, T17; POL-01 · Abhängigkeiten: ST-POL-03, ST-RULE-14 · Grösse: S · Stufe: S2

1. (P) Gegeben Treffer `EMAIL` (PSEUDONYMIZE) und `IBAN` (REDACT) im selben Request. Wenn entschieden wird. Dann ist die Gesamtaktion REDACT, und jeder Span erhält seine eigene Transformation.
2. (F) Leitplanke «das Modell kann einen Regeltreffer nie aufheben»: Gegeben ein Regeltreffer `CH_AHV` mit `checksum_valid` und ein Klassifikatorresultat, das denselben Span nicht meldet, anders typisiert oder mit Konfidenz 0.01 meldet. Wenn entschieden wird. Dann bleibt BLOCK, und kein Codepfad entfernt, verkleinert oder entschärft den Regeltreffer.
3. (G) Gegeben ein Property-Test über generierte Treffermengen R (Regel) und M (Modell). Wenn für jede Kombination entschieden wird. Dann gilt stets Aktion(R ∪ M) ≥ Aktion(R) und gleiche Eingabe plus gleiche Version ergibt dieselbe Aktion (T-SEC-03).

### ST-POL-05 UNKNOWN, unsichere Treffer und unbekannte Sprache

Als Datenschutzverantwortliche möchte ich, dass unklassifizierter Inhalt, unsichere Treffer und nicht unterstützte Sprachen standardmässig gesperrt werden, damit Erkennungslücken nicht zu Freigaben führen.

Quelle: §02 Lifecycle 4; §03 Datenklassen (UNKNOWN); §03 Policy-Format (`uncertain: block`, `unknown_language: block`, `unknown_content`); §03 Fail closed; PRV-009, PRV-083; T17; POL-01 · Abhängigkeiten: ST-POL-03 · Grösse: M · Stufe: S2

1. (F) Gegeben ein Treffer mit unbekanntem Typ oder Status «unsicher» und `uncertain: block`. Wenn entschieden wird. Dann Sperre und 0 Provideraufrufe.
2. (F) Gegeben ein Text, dessen Sprache nicht in `supported_languages` liegt. Wenn entschieden wird. Dann Sperre.
3. (F) Gegeben Inhalt gilt als UNKNOWN und für Route und Anwendungsfall besteht keine Low-Risk-Freigabe. Wenn entschieden wird. Dann Sperre. Annahme: Wie «unklassifizierter Inhalt» und «Low-Risk-Anwendungsfall» erkannt werden, ist offen (GAP-RA-02); D1 kennt keine Low-Risk-Freigabe. Ob ein Text ganz ohne Treffer als UNKNOWN gilt (dann wäre in D1 jeder trefferfreie Text gesperrt), entscheidet O-3 vor der D1-Umsetzung.
4. (N) Gegeben eine Policy-Definition ohne Angabe `uncertain`. Wenn gespeichert wird. Dann 400 `INVALID_REQUEST` (Pflichtangabe nach PRV-074); es gibt keinen stillen Standardwert `allow`.

### ST-POL-06 Plattform-Minimum nicht abschwächbar

Als Plattformbetreiber möchte ich Mindestregeln, die keine Mandanten-Policy unterschreiten kann, damit kein Mandant SECRET oder CH_ID auf die externe Route freigibt.

Quelle: §03 Policy-Format («Plattform-Minimum»); §07 Policy Editor («Plattform-Mindestregeln nicht editierbar»); PRV-077; INV-31; T09; POL-01 · Abhängigkeiten: ST-POL-02 · Grösse: M · Stufe: S2

1. (N) Gegeben eine Mandanten-Policy mit `{entity: SECRET, action: allow}`. Wenn gespeichert oder aktiviert wird. Dann Ablehnung mit 400 und Hinweis auf die betroffene Mindestregel, ohne Inhaltswerte.
2. (F) Gegeben eine aktive Version, die das Minimum durch einen Fehler doch unterschreitet. Wenn ein `SECRET`-Treffer entschieden wird. Dann begrenzt die Auswertung auf mindestens BLOCK (zweite Sperre zur Laufzeit).
3. (P) Gegeben eine Mandanten-Policy, die `PERSON` von PSEUDONYMIZE auf BLOCK verschärft. Wenn aktiviert wird. Dann wird sie angenommen.

Annahme: Inhalt des Minimums = Zeilen SECRET, HIGH_RISK, CH_ID der Tabelle §03 auf der externen Route; Speicherort und Versionierung offen (GAP-RA-03).

### ST-POL-07 Unveränderliche Policy-Versionen mit Digest

Als Auditor möchte ich, dass jede Policy-Version nach dem Anlegen unveränderlich ist und einen Digest trägt, damit eine Entscheidung später auf genau eine Definition zurückgeführt werden kann.

Quelle: P04; Leitplanken («reproduzierbare Policy-Versionen»); §03 Policy-Format; §04 Policy Tampering; §05 `policies`; PRV-078, DAT-016, FR-041; INV-30; T09; POL-01 · Abhängigkeiten: DB-01 · Grösse: M · Stufe: S2

1. (P) Gegeben eine Änderung an der Definition. Wenn gespeichert wird. Dann entsteht eine neue Version mit neuem Digest; die alte bleibt unverändert abrufbar.
2. (N) Gegeben eine bestehende Version. Wenn die Anwendungsrolle ein UPDATE oder DELETE auf die Zeile versucht. Dann scheitert es auf Datenbankebene.
3. (G) Gegeben dieselbe Definition mit anderer Schlüsselreihenfolge. Wenn der Digest berechnet wird. Dann ist er identisch (kanonische Serialisierung, Annahme).

### ST-POL-08 Aktivierung durch berechtigte Rolle

Als Tenant owner möchte ich, dass nur Identitäten mit `policy:approve` eine Version aktivieren und je Scope höchstens eine Version aktiv ist, damit niemand die Policy unbemerkt wechselt.

Quelle: §03 Policy-Format («Aktivierung durch autorisierte Rolle», «Audit»); §04 Rollen; §05 `policy_activations`; §06 `POST /api/v1/policies/{id}/activate`; PRV-079, PRV-081, DAT-036; T09; POL-01 · Abhängigkeiten: ST-POL-07, IAM-01 · Grösse: M · Stufe: S2

1. (P) Gegeben eine Identität mit `policy:approve` und eine verschärfende Version. Wenn sie aktiviert. Dann ist die Version ab `active_from` wirksam, und ein `admin_events`-Eintrag ohne Inhaltswerte entsteht.
2. (N) Gegeben eine Identität ohne `policy:approve` oder ein Servicekonto. Wenn es aktivieren will. Dann 403 `FORBIDDEN`, keine Änderung.
3. (N) Gegeben zwei gleichzeitige Aktivierungen im selben Scope. Wenn beide schreiben. Dann scheitert eine am Unique-Constraint; genau eine Version ist aktiv.

### ST-POL-09 Vier-Augen-Prinzip bei Lockerungen

Als Datenschutzverantwortliche möchte ich, dass eine lockernde Version nur durch eine zweite berechtigte Identität aktiviert werden kann, damit keine einzelne Person den Schutz abschwächt.

Quelle: §03 Policy-Format («Vier-Augen-Prinzip für produktive Lockerungen»); §04 Rollen («zweiter berechtigter Freigeber»); §06 activate; PRV-080, SEC-063, API-042; INV-32; T09; POL-01 · Abhängigkeiten: ST-POL-08, ST-POL-13 · Grösse: L · Stufe: S2

1. (N) Gegeben eine Version, die gegenüber der aktiven `PERSON` von BLOCK auf PSEUDONYMIZE lockert. Wenn die Identität, die den Entwurf erstellt hat, aktiviert. Dann 403, keine Änderung.
2. (P) Gegeben dieselbe Version und eine zweite, verschiedene Identität mit `policy:approve`. Wenn sie freigibt. Dann wird aktiviert; Antragsteller und Freigeber stehen pseudonym im Audit.
3. (F) Gegeben die Vergleichsfunktion kann alt und neu nicht vergleichen. Wenn aktiviert wird. Dann gilt die Änderung als Lockerung und braucht die zweite Identität.
4. (N) Gegeben eine Freigabe für Digest A, Scope X und Vergleichsbasis v3. Wenn danach Digest B, ein anderer Scope oder nach einer Zwischenaktivierung eine andere Vergleichsbasis vorliegt. Dann gilt die Freigabe nicht (threat-model.md 9.5, Regeln 2 und 8).

Annahme: «produktiv» = jede aktive Version mit `mode: enforce`; D1 hat nur einen Demo-Administrator und enthält diese Story nicht (Charter §13).

### ST-POL-10 Rollback als neue Aktivierung

Als Policy admin möchte ich eine frühere Version erneut aktivieren können, damit eine fehlerhafte Policy schnell zurückgenommen wird und die Historie lückenlos bleibt.

Quelle: §03 Policy-Format («Audit + Rollback»); §07 Policy Editor («Rollback als neue Aktivierung»); PRV-081, FR-041; T09; POL-01 · Abhängigkeiten: ST-POL-08 · Grösse: S · Stufe: S2

1. (P) Gegeben aktiv v4, vorher v3. Wenn v3 erneut aktiviert wird. Dann entsteht ein neuer Eintrag in `policy_activations`; der bisherige Aktivierungseintrag von v4 erhält nur `revoked_at`; keine Policy-Version und kein früherer Aktivierungseintrag wird sonst geändert oder gelöscht.
2. (F) Gegeben der Rollback auf v3 ist gegenüber v4 eine Lockerung. Wenn aktiviert wird. Dann gilt ST-POL-09 unverändert; ein Rollback ist keine Abkürzung am Vier-Augen-Prinzip vorbei.

Annahme: Rollback nutzt `POST /api/v1/policies/{id}/activate`; ein eigener Endpunkt ist nicht nötig (zu GAP aus PRV-081).

### ST-POL-11 Konsistente Version bei parallelen Requests

Als Auditor möchte ich, dass ein Policy-Wechsel während laufender Requests keine Mischentscheidungen erzeugt, damit jede Entscheidung genau einer Version zugeordnet bleibt.

Quelle: §02 Lifecycle 3; PRV-084, FR-027; INV-30; T09; POL-01 · Abhängigkeiten: ST-POL-01, ST-POL-08 · Grösse: S · Stufe: S2

1. (G) Gegeben 50 parallele Requests und eine Aktivierung von v5 während der Verarbeitung. Wenn alle abgeschlossen sind. Dann nennt jedes Audit-Ereignis entweder v4 oder v5, und Header und Audit stimmen je Request überein.
2. (G) Gegeben die Momentaufnahme wird während eines Requests ungültig (Version widerrufen). Wenn der Request weiterläuft. Dann nutzt er unverändert die geladene Version; ein erneutes Nachladen im selben Request findet nicht statt.
3. (F) Gegeben Policy und Modellfreigabe lassen sich nicht aus derselben Momentaufnahme lesen (Teilergebnis, Wechsel während des Ladens). Wenn der Request eintrifft. Dann Sperre und 0 Provideraufrufe, keine Mischung zweier Versionen.

### ST-POL-12 Dry-run ohne Egress

Als Policy admin möchte ich einen Entwurf mit synthetischen Testtexten simulieren, damit ich die Wirkung vor der Aktivierung sehe, ohne dass Text an einen Anbieter geht.

Quelle: P10 («Dry-run mit synthetischen Testdaten»); §03 Policy-Format («Dry-run nie als externe Bypass-Route»); §07 Policy Editor; FR-044, PRV-082; INV-12; T07 · Abhängigkeiten: ST-POL-03, ST-POL-20 · Grösse: M · Stufe: S4

1. (P) Gegeben ein Entwurf und der Testtext aus ST-POL-03. Wenn simuliert wird. Dann liefert das System Entscheid, `category_counts` und transformierten Text, ohne Treffer-Rohwerte.
2. (F) Gegeben eine Version mit einem anderen Modus als `enforce`. Wenn ein Request über `POST /v1/chat/completions` eintrifft. Dann 0 Provideraufrufe; der Dry-run-Pfad hat keinen Zugriff auf den Egress-Port.
3. (N) Gegeben eine Simulation. Wenn sie abgeschlossen ist. Dann ist nichts gespeichert ausser Metadaten nach Audit-Allowlist, und die aktive Version ist unverändert.

Annahme: Die Werte von `mode` ausser `enforce` sind nicht definiert; vorgeschlagen ist `dry_run` (Ä-3).

### ST-POL-13 Deterministischer Policy-Vergleich

Als Datenschutzverantwortliche möchte ich zwei Versionen regelweise vergleichen, damit ich Lockerungen erkenne und das Vier-Augen-Prinzip zuverlässig ausgelöst wird.

Quelle: P10 («Policy-Vergleich»); §07 Policy Editor («Versionsvergleich»); FR-045; INV-32; T09 · Abhängigkeiten: ST-POL-02 · Grösse: M · Stufe: S2 (Funktion), S4 (Anzeige)

1. (P) Gegeben v3 mit `IBAN: redact` und v4 mit `IBAN: block`. Wenn verglichen wird. Dann meldet die Funktion «verschärft» für `IBAN` und keine Lockerung.
2. (N) Gegeben v4 erhöht die Schwelle für `PERSON` (0.50 → 0.70) oder ändert `uncertain` von `block` weg. Wenn verglichen wird. Dann meldet die Funktion «Lockerung».
3. (F) Gegeben eine neue, der Funktion unbekannte Policy-Dimension. Wenn verglichen wird. Dann «nicht vergleichbar», was als Lockerung zählt.

Annahme: Höhere Schwelle = weniger streng (threat-model.md 9.5); die Semantik der Schwelle ist offen (GAP-RA-05). Bis zum Entscheid O-2 kann jede Schwellenänderung konservativ als Lockerung gelten.

### ST-POL-14 Eigene Policy für die lokale Route

Als IT-Leitung möchte ich, dass die lokale Route eine eigene freigegebene Policy braucht, damit «lokal» keine pauschale Ausnahme vom Schutz wird.

Quelle: §03 Datenklassen («Lokale Route ist keine pauschale Ausnahme»); P05; PRV-010; T03 · Abhängigkeiten: ST-POL-01, ROUTE-01 · Grösse: S · Stufe: S3

1. (F) Gegeben eine lokale Route ohne aktive Policy. Wenn ein Request sie anspricht. Dann Sperre; die Policy der externen Route wird nicht stillschweigend übernommen.
2. (P) Gegeben eine aktive lokale Policy. Wenn ein Request verarbeitet wird. Dann gelten dieselbe Authentisierung und dasselbe Audit wie extern.

## 5. Stories: Transformation und Egress-Recheck (PRIV-02)

### ST-POL-15 Platzhalter `[TYP_n]` je Request

Als Fachmitarbeiterin möchte ich, dass Namen und Kontaktdaten durch nachvollziehbare Platzhalter ersetzt werden, damit die Antwort des Modells lesbar bleibt, ohne dass der Anbieter die Werte sieht.

Quelle: §03 Transformation; P04; PRV-086, PRV-087; T01; PRIV-02 · Abhängigkeiten: ST-POL-04, ST-RULE-01 · Grösse: M · Stufe: S2

1. (P) Gegeben `Bitte schreibe an Demo Person (demo@example.test).` Wenn transformiert wird. Dann lautet der Text `Bitte schreibe an [PERSON_1] ([EMAIL_1]).`
2. (P) Gegeben `Demo Person` kommt in zwei Nachrichten desselben Requests vor. Wenn transformiert wird. Dann erhalten beide Vorkommen `[PERSON_1]`.
3. (N) Gegeben zwei getrennte Requests mit demselben Namen. Wenn transformiert wird. Dann beginnt die Nummerierung in jedem Request bei 1; kein Zustand wird zwischen Requests geteilt.

Annahme: Gleichheit = identischer Originalausschnitt nach NFKC; Schreibvarianten sind offen (PRV-087).

### ST-POL-16 REDACT durch `[REDACTED]`

Als Datenschutzverantwortliche möchte ich, dass redigierte Werte einheitlich durch `[REDACTED]` ersetzt werden, damit keine Struktur des Originals erhalten bleibt.

Quelle: §03 Transformation; PRV-090; T01; PRIV-02 · Abhängigkeiten: ST-POL-15 · Grösse: XS · Stufe: S2

1. (P) Gegeben `IBAN: CH36 0000 0000 0000 0000 0`. Wenn transformiert wird. Dann lautet der Text `IBAN: [REDACTED]`; Länge, Präfix und Ziffern des Originals erscheinen nicht.
2. (N) Gegeben zwei verschiedene IBAN. Wenn transformiert wird. Dann erhalten beide `[REDACTED]` ohne Nummerierung.

### ST-POL-17 Nutzereigene Platzhalter neutralisieren

Als Security Engineer möchte ich, dass vom Nutzer eingegebene Zeichenfolgen in Platzhalterform neutralisiert werden, damit sie nicht mit Gateway-Platzhaltern verwechselt werden und den Ergebnisfilter nicht täuschen.

Quelle: §03 Transformation («Kollisionen … erkennen und neutralisieren»); PRV-088; T02; PRIV-02 · Abhängigkeiten: ST-POL-15 · Grösse: M · Stufe: S2

1. (G) Gegeben `[PERSON_1] trifft Demo Person`. Wenn transformiert wird. Dann ist die Nutzerzeichenfolge in neutraler Form ersetzt, `Demo Person` erhält einen Gateway-Platzhalter, und beide sind unterscheidbar.
2. (F) Gegeben ein Text mit literalem `[REDACTED]` oder `[EMAIL_7]`. Wenn der Ergebnisfilter die Antwort prüft. Dann gelten nur die vom Gateway in diesem Request vergebenen Platzhalter als zulässig.

Annahme: Neutralform und Umgang mit Platzhaltern früherer Antworten im Verlauf sind offen (GAP-RA-07, O-4).

### ST-POL-18 Transformation nur über validierte Spans

Als Security Engineer möchte ich, dass ausschliesslich geprüfte Spans im Original ersetzt werden, damit keine falschen Zeichen ersetzt und keine Reste übersehen werden.

Quelle: §02 Lifecycle 5 («fehlende eindeutige Transformation»); §03 Verarbeitungsstrategie 5; §03 Detektion («bei Mappingfehler blockieren»); PRV-058; T02; PRIV-02 · Abhängigkeiten: ST-POL-15, ST-RULE-03 · Grösse: S · Stufe: S2

1. (P) Gegeben überlappungsfrei aufgelöste Spans nach ST-RULE-14. Wenn transformiert wird. Dann ersetzt Python jeden Span genau einmal, von hinten nach vorn, ohne Verschiebungsfehler.
2. (F) Gegeben ein Span ausserhalb der Textlänge oder zwei sich überschneidende Spans nach der Auflösung. Wenn transformiert wird. Dann Sperre statt Teiltransformation.

### ST-POL-19 Kein Mapping-Speicher, keine Hashes, kein Original im Fehler

Als Datenschutzverantwortliche möchte ich, dass die Zuordnung Platzhalter → Original nur flüchtig im Request existiert, damit es weder Speicher noch Rückweg zum Original gibt.

Quelle: §03 Transformation («Kein persistentes Mapping», «Keine Hashes», «Keine Offenlegung des Originals im Fehlertext»); P07; §05 Retention; PRV-089, PRV-091, PRV-092, FR-036; T08; PRIV-02 · Abhängigkeiten: ST-POL-15 · Grösse: S · Stufe: S2

1. (F) Gegeben ein Canary-Name im Request. Wenn der Request beendet ist. Dann findet T08 den Canary weder in Datenbank, Logs, Traces, Zähler-Speicher noch Fehlerantworten.
2. (N) Gegeben ein Review und ein Test über Platzhalter und Audit-Felder. Wenn geprüft wird. Dann enthält kein Platzhalter und kein Feld einen aus Inhaltswerten abgeleiteten Hash.
3. (N) Gegeben eine Antwort mit `[PERSON_1]`. Wenn sie an den Client geht. Dann bleibt der Platzhalter stehen; es existiert kein Rückersetzungspfad.

### ST-POL-20 Unabhängiger Egress-Recheck

Als Security Engineer möchte ich, dass der transformierte Text vor dem Versand unabhängig erneut geprüft wird, damit ein Fehler in Erkennung oder Transformation keine Providerverbindung öffnet.

Quelle: §02 Lifecycle 5; §03 Verarbeitungsstrategie 5; §04 PII-Leak («zweite Egress-Prüfung»); PRV-041, SEC-003, SEC-004; INV-01, INV-06; T01, T03, T08; PRIV-02 · Abhängigkeiten: ST-POL-15 bis ST-POL-18, PRIV-01 · Grösse: L · Stufe: S2 (Funktion), S3 (Gate)

1. (P) Gegeben `Bitte schreibe an [PERSON_1] ([EMAIL_1]).` mit Platzhaltern aus diesem Request. Wenn der Recheck läuft. Dann erzeugt er das Freigabeobjekt; nur dieses akzeptiert der Provider-Adapter.
2. (F) Gegeben eine absichtlich fehlerhafte Transformation, die `demo@example.test` stehen lässt. Wenn der Recheck läuft. Dann Sperre, kein Freigabeobjekt, 0 Provideraufrufe, kein Originalwert im Fehlertext.
3. (F) Gegeben Timeout oder Ausnahme im Recheck. Wenn der Request weiterläuft. Dann Sperre; kein Schalter überspringt den Recheck.
4. (N) Gegeben ein Platzhalter, der nicht in diesem Request vergeben wurde. Wenn der Recheck läuft. Dann Sperre.

### ST-POL-21 Ende-zu-Ende-Nachweis am Fake Provider

Als QA Engineer möchte ich die Testfälle T01, T03 und T08 für Policy und Transformation automatisiert am Fake Provider nachweisen, damit das Gate «kein ungeprüfter Egress» belegbar ist.

Quelle: §10 T01, T03, T08; §11 S3-Gate; PRIV-02 (Done: T01/T03/T08) · Abhängigkeiten: ST-POL-20, ST-API-02, AUD-01 · Grösse: M · Stufe: S3

1. (P) Gegeben die Fixtures aus ST-POL-03 in DE, EN und FR. Wenn sie durch die Pipeline laufen. Dann empfängt der Fake Provider nur transformierten Text, und das Audit nennt Policy-Version und Kategorienzählung.
2. (F) Gegeben Policy-Laden, Detektor oder Audit-Start fallen aus (T03). Wenn ein Request eintrifft. Dann registriert der Fake Provider 0 Aufrufe.

## 6. Rückverfolgbarkeit

| Story | Quelle (Master v0.2) | Anforderung / Invariante | Spec-Ticket | Test |
|---|---|---|---|---|
| ST-POL-01 | P04; §02 LC3; §03 Fail closed | PRV-084, FR-027; INV-30 | POL-01 | T03, T09 |
| ST-POL-02 | §03 Policy-Format | PRV-074 | POL-01 | T09 |
| ST-POL-03 | P04; §03 Datenklassen | FR-025, PRV-001 bis PRV-009 | POL-01 | T01 |
| ST-POL-04 | Leitplanken; §03 Strategie 3/4; §03 Policy-Format | FR-026, PRV-033, PRV-038, PRV-076; INV-03 | POL-01 | T01, T17 |
| ST-POL-05 | §02 LC4; §03 Datenklassen; §03 Policy-Format | PRV-009, PRV-083 | POL-01 | T17 |
| ST-POL-06 | §03 Policy-Format; §07 Policy Editor | PRV-077; INV-31 | POL-01 | T09 (Ä-2) |
| ST-POL-07 | P04; §03 Policy-Format; §04; §05 | PRV-078, DAT-016, FR-041; INV-30 | POL-01 | T09 |
| ST-POL-08 | §03 Policy-Format; §04 Rollen; §06 | PRV-079, PRV-081, DAT-036 | POL-01 | T09 |
| ST-POL-09 | §03 Policy-Format; §04 Rollen; §06 | PRV-080, SEC-063, API-042; INV-32 | POL-01 | T09 |
| ST-POL-10 | §03 Policy-Format; §07 Policy Editor | PRV-081, FR-041 | POL-01 | T09 |
| ST-POL-11 | §02 LC3 | PRV-084, FR-027; INV-30 | POL-01 | T09 |
| ST-POL-12 | P10; §03 Policy-Format; §07 | FR-044, PRV-082; INV-12 | POL-01 | T07 |
| ST-POL-13 | P10; §07 Policy Editor | FR-045; INV-32 | POL-01 | T09 |
| ST-POL-14 | P05; §03 Datenklassen | PRV-010 | POL-01, ROUTE-01 | T03 |
| ST-POL-15 | §03 Transformation | PRV-086, PRV-087 | PRIV-02 | T01 |
| ST-POL-16 | §03 Transformation | PRV-090 | PRIV-02 | T01 |
| ST-POL-17 | §03 Transformation | PRV-088 | PRIV-02 | T02 |
| ST-POL-18 | §02 LC5; §03 Strategie 5; §03 Detektion | PRV-058 | PRIV-02 | T02 |
| ST-POL-19 | §03 Transformation; P07; §05 Retention | PRV-089, PRV-091, PRV-092, FR-036 | PRIV-02 | T08 |
| ST-POL-20 | §02 LC5; §03 Strategie 5; §04 | PRV-041, SEC-003, SEC-004; INV-01, INV-06 | PRIV-02 | T01, T03, T08 |
| ST-POL-21 | §10; §11 S3 | SEC-003 | PRIV-02 | T01, T03, T08 |

## 7. Änderungsvorschläge

| Nr. | Änderungsvorschlag | Begründung |
|---|---|---|
| Ä-1 | «Lockerung» und «produktiv» in §03 Policy-Format definieren, etwa über die Vergleichsfunktion aus threat-model.md Abschnitt 9.5. | Ohne Definition ist das Vier-Augen-Prinzip nicht prüfbar (GAP-RA-04, ST-POL-09). |
| Ä-2 | T09 um zwei Fälle ergänzen: Tenant-Regel unterschreitet Plattform-Minimum; Rollback mit Lockerung ohne zweite Identität. | Kein Test T01 bis T20 nennt das Plattform-Minimum ausdrücklich; INV-31 stützt sich nur auf einen Zusatztest. |
| Ä-3 | Wertebereich von `mode` festlegen (`enforce`, `dry_run`) und festhalten, dass nur `enforce` den Egress-Port erreicht. | §03 nennt nur `enforce`; «Dry-run nie als Bypass» braucht eine prüfbare Modusgrenze (PRV-082). |

## 8. Auswirkungen auf das Backlog

1. POL-01 wird in ST-POL-01 bis ST-POL-14 geschnitten, PRIV-02 in ST-POL-15 bis ST-POL-21; keine Story ist grösser als L.
2. Reihenfolge: ST-POL-07, -02, -01, -03, -04 vor allen Transformations-Stories; ST-POL-20 ist Voraussetzung für ROUTE-01 und jeden echten Provideraufruf.
3. D1 umfasst ST-POL-01 bis -08 (ohne Rollen), -10, -11, -15 bis -21 sowie -12 teilweise (über ST-API-17); ST-POL-09, -13 und -14 folgen nach dem Demo.
4. ST-POL-12 nutzt dieselbe Pipeline wie ST-API-17 (Vorschau) und darf keinen eigenen Egress-Pfad erhalten.

## Offene Punkte

| Nr. | Offener Punkt | Optionen | Empfehlung |
|---|---|---|---|
| O-1 | Inhalt, Speicherort und Versionierung des Plattform-Minimums (GAP-RA-03) | a) im Code fest, versioniert mit dem Release; b) eigene Plattform-Policy in der Datenbank | a) für MVP und D1; Änderung nur per Release mit Review |
| O-2 | Definition «Lockerung» und Behandlung von Schwellenänderungen (GAP-RA-04, GAP-RA-05) | a) Vergleichsfunktion nach threat-model.md 9.5 (kleinere Schwelle = strenger); b) jede Schwellenänderung als Lockerung | a), aber bis zur Benchmark-Festlegung (PRV-075) b) |
| O-3 | Erkennung von «unklassifiziertem Inhalt» und Modell der Low-Risk-Anwendungsfälle (GAP-RA-02) | a) Freigabe je Modellroute; b) Freigabe je Anwendungsfall-Vorlage | Für D1 vor der Umsetzung festlegen, ob trefferfreier Text als UNKNOWN gilt (auswertungssemantik.md OP-PE-01); Modell der Freigaben vor S3; bis dahin keine Low-Risk-Freigabe |
| O-4 | Neutralform nutzereigener Platzhalter und Platzhalter früherer Antworten im Verlauf (GAP-RA-07) | a) Klammern ersetzen, etwa `(PERSON_1)`; b) Gateway-Platzhalter mit request-eigenem Präfix | Entscheid in ADR zu PRIV-02 vor S2-Ende |
| O-5 | Fehlercode bei fehlender oder nicht ladbarer Policy (GAP-RA-08) | 403 `POLICY_BLOCKED`; 503 `PRIVACY_UNAVAILABLE` | 503, weil es ein Betriebszustand und kein Inhaltsentscheid ist; im API-Vertrag festlegen |
