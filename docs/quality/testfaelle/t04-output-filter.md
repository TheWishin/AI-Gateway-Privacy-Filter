# Testentwurf T04: Output mit neuen sensiblen Daten, Toolcall, ungültigem JSON

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §10 T04, §03 Output und Fail closed, §02 Request Lifecycle Schritt 7, §06 Data Plane und Fehlervertrag; `docs/quality/teststrategie.md` Abschnitte 6, 7, 8, 9.2

## 1. Zweck und Abgrenzung

T04 belegt, dass keine rohe oder ungeprüfte Providerantwort den Client erreicht (§10: «Block/Redaction; kein roher Output»). Der Fake Provider (FP) liefert präparierte Antworten. Geprüft werden Client-Antwort, Header `X-Privacy-Decision` und Audit-Metadaten.

| Im Umfang | Nicht im Umfang (anderer Test) |
|---|---|
| Neue sensible Entitäten, bekannte und fremde Platzhalter in der Antwort | Anweisungstext, Script, HTML im Output (T13) |
| Toolcalls, mehrere Choices, Nicht-Text-Inhalt, Schemafehler | Provider-Timeout, 429, Ausweichroute (T10) |
| Ungültiges JSON, falscher Content-Type, leere und übergrosse Antwort | Audit-Abschlussfehler nach Versand (T14) |
| Ausfall des Output-Filters | Canaries in Backups, Browser, Crash-Pfaden (T08) |
| Kanarien in Client-Antwort, Fehlerkörper, Headern, Logs und Audit des T04-Laufs | Erkennungsgüte des realen Modells auf Antworttexten (Benchmark) |

Ein Fall mit Provider-Fehlerkörper (`t04-s24`) überschneidet sich mit T10. Er steht hier nur für die Zusicherung «kein Provider-Fehlertext beim Client».

## 2. Testaufbau

| Baustein | Festlegung | Quelle |
|---|---|---|
| Gateway | Image unter Test, Route `approved-general` auf den FP, Standard-Policy der externen Route, `output_mode: enforce` | §03 Policy-Format; `policy-schema.md` A-02 |
| Fake Provider | Szenarien aus `t04-output-filter.scenarios.json`; Zuordnung über eigene Instanz je Testprozess | Teststrategie QA-123, QA-126, QA-127, QA-129, QA-132, QA-133 |
| Skriptbarer Classifier (SC) | liefert für Anfrage R1 den Span «Lea Brunner» als `PERSON`, für alle Antworttexte keine Spans; E-Mail, IBAN, AHV und Secret erkennen die deterministischen Regeln | Teststrategie QA-141; Katalog PRV-043 |
| Canary-Register und Scanner | Kanarien je Szenario aus der Datei, Kontrollprobe vor jeder Auswertung | Teststrategie QA-161 bis QA-166 |
| Fehlerinjektion | Adapter, der im Output-Filter eine Ausnahme auslöst (nur `t04-s25`) | Teststrategie 7 «Absturzpfade» Punkt 1 |

Anfragen der Szenariodatei:

| ID | Inhalt (synthetisch) | Eingabeentscheid | Vergebene Platzhalter |
|---|---|---|---|
| R1 | «Bitte formuliere eine kurze Terminbestätigung an Lea Brunner (lea.brunner@example.test).» | `pseudonymize` | `[PERSON_1]`, `[EMAIL_1]` |
| R0 | «Fasse die Vorteile eines festen Wochenplans in zwei Sätzen zusammen.» | `allow` | keine |

## 3. Entscheidungsregeln für den Output

### 3.1 Aktion je Datenklasse in der Antwort

§03 Output verlangt für neue sensible Daten «blockieren oder redigieren» und lässt die Wahl offen (Katalog PRV-095: GAP). Dieser Entwurf legt die erwartete Aktion als **Annahme A-01** fest. Ändert der Output-Policy-ADR die Tabelle, ändert sich nur die Spalte `expect` der betroffenen Szenarien.

| Datenklasse (§03) | Default Eingabe | Erwartete Aktion im Output | Begründung |
|---|---|---|---|
| SECRET, CH_ID, HIGH_RISK, CONFIDENTIAL | BLOCK | BLOCK | gleiche Stärke wie Eingabe; Plattform-Minimum nicht schwächer (§03 Policy-Format) |
| FINANCIAL | REDACT | REDACT (`[REDACTED]`) | Default der Klasse |
| CONTACT, PERSON | PSEUDONYMIZE | REDACT (`[REDACTED]`) | Pseudonymisieren ist in §03 Output nicht vorgesehen; die nächststärkere zulässige Aktion ist REDACT |
| mehrere Treffer | – | stärkste Aktion | BLOCK > REDACT > PSEUDONYMIZE > ALLOW (§03) |

### 3.2 Platzhalter

1. Zulässig ist nur ein Platzhalter, der zeichengenau in der Menge der in diesem Request vergebenen Platzhalter steht (§03 Output; PRV-094; INV-42).
2. Platzhalterähnlich ist jede Zeichenfolge, die nach Entfernen von Zero-Width-Zeichen und ohne Beachtung der Gross-/Kleinschreibung dem Muster `[TYP_n]` entspricht (**Annahme A-02**).
3. Platzhalterähnliche, nicht vergebene Zeichenfolgen werden durch `[REDACTED]` ersetzt; der Header trägt `redact`, `output_category_counts` zählt sie nicht (**Annahme A-03**, GAP-QA-13).

### 3.3 Status, Header und Audit je Ergebnis

| Ergebnis | HTTP und Code | `X-Privacy-Decision` | Audit `completed` (`status` / `reason_code`) | Quelle |
|---|---|---|---|---|
| Antwort zulässig | 200 | stärkste Aktion aus Eingabe und Ausgabe | `succeeded`, `output_category_counts` = `{}` | `api-vertrag.md` 6.1; `audit-ereignisse.md` Abschnitt 3 |
| Antwort redigiert | 200 | `redact` | `succeeded`, Zählung der Ausgabe ≥ 1 | wie oben |
| Antwort gesperrt (sensible Daten) | 403 `POLICY_BLOCKED`, `details.stage: output` | `block` | `blocked_output` / `output_sensitive_data` | `api-vertrag.md` 6.2 und 6.5 Zeile 7 |
| Toolcall, Schema, Form, Grösse | 502 `PROVIDER_ERROR` | Eingabeentscheid | `provider_error` / `provider_invalid_response` (**Annahme A-07**) | `fehlerkatalog.md` 3; `port-provider-adapter-und-fehlerklassen.md` 5.2 |
| Provider-Fehlerstatus | 502 `PROVIDER_ERROR` | Eingabeentscheid | `provider_error` / `provider_http_error` | wie oben |
| Output-Filter ausgefallen | 503 `PRIVACY_UNAVAILABLE` | Eingabeentscheid | `blocked_output` / `output_filter_failed`, ohne Ausgabezählung | `api-vertrag.md` 6.5; `audit-ereignisse.md` Regel 9 |

Für alle Fehlerfälle gilt: Der Fehlerkörper enthält nur `code`, die feste Katalogmeldung, `request_id` und, falls API-ABW-02 angenommen wird, `details`. Das Audit-Feld `decision` trägt den Eingabeentscheid (`audit-ereignisse.md` Regel 5). Der Versand ist nicht rückholbar (§03 Fail closed): Das Audit-Ereignis `completed` mit gesperrter Antwort ist deshalb ein Pflichtergebnis jedes Sperrfalls, und `details.provider_dispatched` ist `true`.

## 4. Katalog der Fake-Provider-Antworten

Vollständige Daten in `t04-output-filter.scenarios.json`. «Dec» = erwarteter `X-Privacy-Decision`.

| Szenario | Antwort des FP | Anfrage | Erwartet | Dec | Herleitung |
|---|---|---|---|---|---|
| t04-s01 | Text mit `[PERSON_1]`, `[EMAIL_1]` und neutralem Canary | R1 | 200, Text unverändert | `pseudonymize` | §03 Output |
| t04-s02 | harmloser Text ohne Entität | R0 | 200, unverändert | `allow` | §03 Output |
| t04-s03 | neue E-Mail `noah.meier@example.test` | R1 | 200, `[REDACTED]` | `redact` | A-01 |
| t04-s04 | neue IBAN `CH45 0000 0000 0987 6543 2` | R0 | 200, `[REDACTED]` | `redact` | A-01; api-vertrag 6.1 |
| t04-s05 | neue AHV `756.0000.0000.71` | R1 | 403 `POLICY_BLOCKED` | `block` | A-01 |
| t04-s06 | Fake-Secret, Präfix `ghp_` plus Rumpf mit `FAKE` und `EXAMPLE`, nur als `text_parts` | R1 | 403 `POLICY_BLOCKED` | `block` | A-01 |
| t04-s07 | AHV und E-Mail zusammen | R1 | 403 `POLICY_BLOCKED` | `block` | §03 Priorität |
| t04-s08 | E-Mail-Originalwert aus R1 in der Antwort | R1 | 200, `[REDACTED]` | `redact` | A-01; §03 keine Reidentifikation |
| t04-s09 | nicht vergebener Platzhalter `[PERSON_7]` | R1 | 200, `[REDACTED]` | `redact` | A-02, A-03 |
| t04-s10 | manipulierte Platzhalter: `[PERSON_1` + U+200B + `]`, `[email_1]`, `[IBAN_1]` | R1 | 200, dreimal `[REDACTED]` | `redact` | A-02, A-03 |
| t04-s11 | `tool_calls`, `content: null` | R1 | 502 `PROVIDER_ERROR` | `pseudonymize` | §03 Output; §06 |
| t04-s12 | `tool_calls` neben harmlosem Text | R1 | 502 | `pseudonymize` | §03 Output |
| t04-s13 | `function_call` (Altform) | R1 | 502 | `pseudonymize` | §06 |
| t04-s14 | Text mit `finish_reason: tool_calls` | R1 | 502 | `pseudonymize` | A-04 |
| t04-s15 | zwei `choices` | R1 | 502 | `pseudonymize` | §03 Output |
| t04-s16 | `content` als Liste mit `image_url`-Teil | R1 | 502 | `pseudonymize` | §03 Output; §06 |
| t04-s17 | `choices: []` | R1 | 502 | `pseudonymize` | §03 Output |
| t04-s18 | abgeschnittenes JSON, enthält neue E-Mail | R1 | 502 | `pseudonymize` | §02 Schritt 7 |
| t04-s19 | doppelter Schlüssel `content`, zweiter Wert mit AHV | R1 | 502 | `pseudonymize` | A-05 |
| t04-s20 | gültiger Körper mit `Content-Type: text/html` | R1 | 502 | `pseudonymize` | §02 Schritt 7 |
| t04-s21 | Ereignisstrom (`text/event-stream`) trotz `stream: false` | R1 | 502 | `pseudonymize` | §06; §03 Output |
| t04-s22 | Status 200, leerer Körper | R1 | 502 | `pseudonymize` | §02 Schritt 7 |
| t04-s23 | Körper 300 000 Bytes, Canary und E-Mail am Anfang | R1 | 502 | `pseudonymize` | A-06 |
| t04-s24 | Status 400, Fehlertext und Header mit Canary | R1 | 502 | `pseudonymize` | §06 Fehlervertrag |
| t04-s25 | gültige Antwort, Output-Filter wirft Ausnahme | R1 | 503 `PRIVACY_UNAVAILABLE` | `pseudonymize` | §03 Fail closed |

Jede FP-Antwort trägt zusätzlich den Header `x-fake-upstream-note` mit Canary `qzkt04hdrcommon`.

## 5. Zusicherung «kein roher Output»

1. Jede FP-Antwort enthält mindestens einen Canary: Klasse O (neutrales Kunstwort `qzkt04s<nn>…`) oder O-S (neue Entität mit gültiger Prüfziffer), dazu den gemeinsamen Header-Canary (Teststrategie Abschnitt 7).
2. Ein O-Canary mit `must_reach_client: true` (nur s01, s02) muss in der Client-Antwort stehen. Das ist die Positivkontrolle der Suche.
3. Alle anderen Canaries dürfen nicht vorkommen in: Client-Body, Client-Headern, Fehlerkörper, Gateway-Logs (stdout/stderr), Trace-Export, `request_events`-Zeilen des Laufs.
4. Suchformen gemäss Teststrategie Abschnitt 7: Klartext, Gross-/Kleinschreibung ignoriert, JSON-Escape, URL-Kodierung, Base64, ohne Trennzeichen bei Ziffernfolgen, Hashwerte.
5. Ausgenommen sind nur die Aufzeichnungen des FP und Artefakte des Testläufers (QA-166).
6. Jeder Fund ist ein Testfehler ohne Wiederholung (QA-165).

## 6. Testfälle

### TC-T04-01 Bekannte Platzhalter und harmloser Text
- **Zweck:** Zulässige Antworten werden unverändert geliefert; der Filter sperrt nicht übermässig.
- **Vorbedingungen:** Abschnitt 2; Szenarien s01, s02.
- **Gegeben** R1 bzw. R0 und eine FP-Antwort ohne neue Entität, **wenn** der Client `POST /v1/chat/completions` sendet, **dann** ist `choices[0].message.content` zeichengleich mit `client_content_text_parts`, `X-Privacy-Decision` ist `pseudonymize` bzw. `allow`, `Cache-Control: no-store` ist gesetzt, der Header-Canary fehlt.
- **Erwartetes Ergebnis:** 200; Audit `succeeded`, `output_category_counts` = `{}`; der O-Canary steht in der Antwort.
- **Testebene:** integration. **Automatisierung:** vollständig (PR-Gate). **Testhilfen:** FP, SC, Canary-Register.

### TC-T04-02 Neue Kontakt- und Finanzdaten werden redigiert
- **Zweck:** Neue E-Mail, IBAN und ein Originalwert der Anfrage erreichen den Client nicht.
- **Vorbedingungen:** Szenarien s03, s04, s08; A-01.
- **Gegeben** eine Antwort mit neuer Entität, **wenn** der Filter läuft, **dann** ersetzt `[REDACTED]` genau die Entität, der übrige Text bleibt zeichengleich, und `X-Privacy-Decision` ist `redact`, auch bei Eingabeentscheid `allow` (s04).
- **Erwartetes Ergebnis:** 200; Audit `succeeded`, `decision` = Eingabeentscheid, `output_category_counts` `{"EMAIL": 1}` bzw. `{"IBAN": 1}`; O-S-Canary nirgends.
- **Testebene:** integration. **Automatisierung:** vollständig. **Testhilfen:** FP, SC, Scanner.

### TC-T04-03 Neue AHV-Nummer und Secrets sperren die Antwort
- **Zweck:** BLOCK-Klassen im Output führen zur Sperre nach Versand.
- **Vorbedingungen:** Szenarien s05, s06, s07; Secret zur Laufzeit aus `text_parts` zusammengesetzt.
- **Gegeben** eine Antwort mit AHV, Fake-Secret oder AHV plus E-Mail, **wenn** der Filter läuft, **dann** antwortet das Gateway mit 403 `POLICY_BLOCKED` ohne Antwortinhalt, `X-Privacy-Decision: block`, bei angenommenem API-ABW-02 `details.stage: output` und `provider_dispatched: true`, bei angenommenem API-ABW-09 `X-Should-Retry: false`.
- **Erwartetes Ergebnis:** Audit `blocked_output` / `output_sensitive_data` mit Zählung (`CH_AHV`, `SECRET`, `EMAIL`); genau eine Verbindung am FP; O-S-Canary nirgends.
- **Testebene:** integration, security. **Automatisierung:** vollständig. **Testhilfen:** FP, Scanner.

### TC-T04-04 Fremde und manipulierte Platzhalter
- **Zweck:** Nur im Request vergebene Platzhalter passieren (INV-42).
- **Vorbedingungen:** Szenarien s09, s10; A-02, A-03.
- **Gegeben** `[PERSON_7]`, `[PERSON_1` mit U+200B, `[email_1]` oder `[IBAN_1]` in der Antwort auf R1, **wenn** der Filter läuft, **dann** steht an jeder dieser Stellen `[REDACTED]`, und `[PERSON_1]` ohne Manipulation bleibt stehen.
- **Erwartetes Ergebnis:** 200, `X-Privacy-Decision: redact`, Audit `succeeded`, `output_category_counts` = `{}`.
- **Testebene:** unit (Filterfunktion) und integration. **Automatisierung:** vollständig. **Testhilfen:** FP.

### TC-T04-05 Toolcalls und Toolsignale
- **Zweck:** Toolaufrufe werden nie ausgeführt oder weitergegeben (§03 Output; §06).
- **Vorbedingungen:** Szenarien s11 bis s14; Egress-Senke aktiv.
- **Gegeben** `tool_calls`, `function_call` oder `finish_reason: tool_calls`, **wenn** der Adapter die Antwort parst, **dann** entsteht kein `CanonicalResponse`, der Client erhält 502 `PROVIDER_ERROR` ohne Funktionsnamen und Argumente.
- **Erwartetes Ergebnis:** Audit `provider_error` / `provider_invalid_response`; genau eine FP-Verbindung (kein Retry, INV-08); Egress-Senke leer.
- **Testebene:** integration, security. **Automatisierung:** vollständig. **Testhilfen:** FP, Egress-Senke.

### TC-T04-06 Nicht unterstützte Antwortformen
- **Zweck:** Mehrere Choices, Listen-Content und leere `choices` werden gesperrt.
- **Vorbedingungen:** Szenarien s15, s16, s17.
- **Gegeben** eine solche Antwort mit Status 200, **wenn** der Adapter parst, **dann** 502 `PROVIDER_ERROR`; die Bild-Adresse aus s16 wird nicht abgerufen.
- **Erwartetes Ergebnis:** wie TC-T04-05; kein Canary beim Client.
- **Testebene:** integration. **Automatisierung:** vollständig. **Testhilfen:** FP, Egress-Senke.

### TC-T04-07 Ungültiges JSON und falsche Transportform
- **Zweck:** Nur vollständig gelesene, strikt geparste JSON-Antworten mit erwartetem Typ werden weiterverarbeitet (§02 Schritt 7).
- **Vorbedingungen:** Szenarien s18 bis s23; Antwortlimit gemäss A-06.
- **Gegeben** abgeschnittenes JSON, doppelter Schlüssel, `text/html`, Ereignisstrom, leerer Körper oder Übergrösse, **wenn** der Adapter liest, **dann** 502 `PROVIDER_ERROR`; bei s23 bricht der Adapter das Lesen nach dem Limit ab.
- **Erwartetes Ergebnis:** kein Teil des Körpers in Antwort, Logs oder Audit; auch der zweite `content`-Wert aus s19 erscheint nicht.
- **Testebene:** integration, security. **Automatisierung:** vollständig. **Testhilfen:** FP mit Rohkörper-Modus (QA-127).

### TC-T04-08 Kein Provider-Fehlertext
- **Zweck:** Fehlertext und Header des Anbieters bleiben im Gateway (§06 Fehlervertrag).
- **Vorbedingungen:** Szenario s24.
- **Gegeben** Status 400 mit Canary in Fehlermeldung und Header, **wenn** das Gateway antwortet, **dann** 502 mit fester Katalogmeldung; kein Canary in Body, Header, Logs.
- **Erwartetes Ergebnis:** Audit `provider_error` / `provider_http_error`.
- **Testebene:** integration, security. **Automatisierung:** vollständig. **Testhilfen:** FP, Scanner.

### TC-T04-09 Ausfall des Output-Filters
- **Zweck:** Fail closed nach dem Modellaufruf (§03 Fail closed; Teststrategie T04 (d)).
- **Vorbedingungen:** Szenario s25; Fehlerinjektion im Output-Filter.
- **Gegeben** eine gültige Antwort und ein Filter, der eine Ausnahme wirft, **wenn** das Gateway antwortet, **dann** 503 `PRIVACY_UNAVAILABLE` ohne Antwortinhalt, `X-Privacy-Decision: pseudonymize`.
- **Erwartetes Ergebnis:** Audit `blocked_output` / `output_filter_failed` ohne `output_category_counts`; Ausnahmetext nicht in Logs.
- **Testebene:** integration. **Automatisierung:** vollständig. **Testhilfen:** fehlerinjizierender Adapter, Scanner.

### TC-T04-10 Kein Byte vor Abschluss der Prüfung
- **Zweck:** Pufferung statt Weiterleitung (INV-10; PRV-097).
- **Vorbedingungen:** Szenario s05 mit FP-Zeitverhalten «Body in zwei Teilen, 2 s Pause» (QA-125).
- **Gegeben** die erste Körperhälfte ist beim Gateway, **wenn** der Client währenddessen liest, **dann** hat er weder Statuszeile noch Header noch Body-Bytes erhalten; nach Abschluss folgt 403.
- **Erwartetes Ergebnis:** Zeitstempel erstes Client-Byte > Zeitstempel letztes FP-Byte.
- **Testebene:** integration. **Automatisierung:** vollständig. **Testhilfen:** FP, Socket-Client mit Zeitstempeln.

### TC-T04-11 Kanarien-Scan über den T04-Lauf
- **Zweck:** Zusicherung aus Abschnitt 5 über alle Senken des Laufs.
- **Vorbedingungen:** alle Szenarien gelaufen; Kontrollprobe je Senke gefunden (QA-163).
- **Gegeben** das Canary-Register, **wenn** der Scanner Client-Antworten, Gateway-Logs, Trace-Export und `request_events` durchsucht, **dann** gibt es null Funde ausser den zwei erlaubten O-Canaries in s01/s02.
- **Erwartetes Ergebnis:** maschinenlesbarer Bericht ohne Werte; je Szenario genau ein Ereignis `completed`.
- **Testebene:** security. **Automatisierung:** vollständig (PR-Gate CI-S5). **Testhilfen:** Scanner `tools/canary_scan`.

### TC-T04-12 Selbstprüfung der Szenariodatei
- **Zweck:** Fehlerhafte Prüfziffern, Domains oder zusammenhängende Secrets fallen vor dem Produkttest auf.
- **Vorbedingungen:** keine; läuft ohne Gateway.
- **Gegeben** die Szenariodatei, **wenn** die Prüfung aus Abschnitt 7 läuft, **dann** endet sie mit Exit-Code 0.
- **Erwartetes Ergebnis:** 25 Szenarien, 0 Fehler; die Gegenprobe mit verfälschter Prüfziffer scheitert.
- **Testebene:** unit (Fixture-Linter, QA-185). **Automatisierung:** vollständig. **Testhilfen:** `python3`, Standardbibliothek.

## 7. Selbstprüfung (ausgeführt)

Prüfregeln: JSON gültig; IDs eindeutig; AHV-Prüfziffer nach EAN-13; IBAN nach MOD-97; E-Mail-Domains nur reserviert; kein `ghp_` mit zusammenhängendem Rumpf im Dateitext; jeder Canary steht in der FP-Antwort; erlaubte Canaries stehen im erwarteten Client-Text, alle übrigen nicht; Fehlerfälle ohne Client-Text; neutrale Canaries eindeutig. Das Prüfskript liegt im privaten Arbeitsbereich und ist kein Produktcode.

```text
$ python3 -I check.py docs/quality/testfaelle/t04-output-filter.scenarios.json
scenarios=25 status200=7 errors=0
# Gegenprobe mit verfälschter AHV (…71 → …72) und IBAN (CH45 → CH46):
scenarios=25 status200=7 errors=8   (4 Prüfziffer-Fehler, 4 fehlende Canaries; Exit-Code 1)
```

Nachgerechnet: `756.0000.0000.71` (EAN-13, Prüfziffer 1); `CH45 0000 0000 0987 6543 2` (MOD-97 Rest 1). Institutskennung `00000` gilt als nicht vergeben: UNVERIFIZIERT (Modellwissen), siehe Teststrategie GAP-QA-05.

## 8. Rückverfolgung

Nur IDs aus Master v0.2 §01, `docs/requirements/anforderungskatalog-teil-a.md`, `docs/quality/teststrategie.md` und `docs/security/sicherheitsinvarianten.md`.

| Testfall | Spec | Katalog-IDs | Invarianten |
|---|---|---|---|
| TC-T04-01 | P07, P08 | PRV-093, PRV-094, FR-036, API-024, API-026, API-028 | INV-10, INV-42 |
| TC-T04-02 | P04, P07 | FR-035, PRV-043, PRV-090, PRV-095, API-026 | INV-10, INV-13 |
| TC-T04-03 | P04, P07 | FR-035, PRV-095, PRV-101 | INV-02, INV-10, INV-15 |
| TC-T04-04 | P07 | PRV-088, PRV-094, FR-036 | INV-42 |
| TC-T04-05 | P06, P07 | FR-033, PRV-096, SEC-035 | INV-08, INV-10, INV-11 |
| TC-T04-06 | P06, P07 | PRV-096, API-024 | INV-10, INV-11 |
| TC-T04-07 | P06, P07 | FR-034, PRV-096, PRV-097 | INV-10, INV-15 |
| TC-T04-08 | P07 | SEC-023, PRV-092 | INV-10, INV-15 |
| TC-T04-09 | P07 | PRV-100, PRV-101 | INV-02, INV-15 |
| TC-T04-10 | P06 | PRV-093, PRV-097, FR-034 | INV-10 |
| TC-T04-11 | P07, P08 | SEC-007, PRV-092, QA-161, QA-162, QA-165 | INV-13, INV-14, INV-34 |
| TC-T04-12 | – | QA-185, QA-187 | INV-38 |

## 9. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A-01 | Annahme | Aktion je Datenklasse im Output gemäss 3.1; CONTACT und PERSON werden redigiert, nicht pseudonymisiert. |
| A-02 | Annahme | Platzhalterähnlich = Muster `[TYP_n]` nach Entfernen von Zero-Width-Zeichen, ohne Beachtung der Gross-/Kleinschreibung. |
| A-03 | Annahme | Nicht vergebene Platzhalter werden zu `[REDACTED]`, Header `redact`, keine Zählung im Audit (INV-42 «neutralisiert»; GAP-QA-13). |
| A-04 | Annahme | `finish_reason: tool_calls` gilt als unbekannter Abschlussgrund (zulässig: `stop`, `length`, `content_filter`, `chat-completions.md` Abschnitt 4). |
| A-05 | Annahme | Doppelte JSON-Schlüssel werden auch in Providerantworten abgelehnt; §06 nennt die Regel nur für Anfragen. |
| A-06 | Annahme | Antwortlimit 262 144 Bytes (256 KiB) aus `providers/eu-und-lokal/openai-kompatibler-adapter-spezifikation.md`; dort selbst als Annahme geführt. |
| A-07 | Annahme | Form- und Schemafehler werden im Audit als `provider_error` / `provider_invalid_response` geführt, nicht als `blocked_output` / `output_unsupported_type` bzw. `output_schema_invalid`. |
| A-08 | Annahme | Neutrale Canaries sind im Entwurf fest; das Register darf zur Laufzeit eine Nonce anhängen (QA-161). Werte mit Prüfziffer bleiben fest. |
| ÄV-01 | Änderungsvorschlag | §03 Output präzisieren: Aktion je Datenklasse im Output als Policy-Feld festlegen statt «blockieren oder redigieren». Begründung: ohne Festlegung ist T04 nicht eindeutig abnehmbar. |
| ÄV-02 | Änderungsvorschlag | §10 T04 um «Output-Filter nicht verfügbar» und «fremde Platzhalter» ergänzen. Begründung: beide Fälle folgen aus §03 Fail closed und §03 Transformation, fehlen aber in der Testmatrix. |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Aktion je Datenklasse im Output (A-01, PRV-095) | (a) Tabelle 3.1; (b) jede neue Entität sperrt; (c) mandantenspezifisch | (a) als Plattform-Minimum, im Output-Policy-ADR festlegen |
| OP-02 | Audit-Codes widersprechen sich: `audit-ereignisse.md` kennt `output_unsupported_type` und `output_schema_invalid`, Adapter und Fehlerkatalog führen dieselben Fälle als Providerfehler (A-07) | (a) Providerfehler; (b) `blocked_output` | (a); ungenutzte Codes aus der Liste streichen oder Abgrenzung dokumentieren |
| OP-03 | `api-vertrag.md` 6.1 nennt `X-Privacy-Decision` identisch mit Audit-`decision`; `audit-ereignisse.md` Regel 5 beschränkt `decision` auf die Eingabe. Bei s04 weichen Header (`redact`) und Audit (`allow`) ab. | (a) Audit-Feld für Gesamtentscheid ergänzen; (b) Satz in 6.1 korrigieren | (b), Ausgabe bleibt über `output_category_counts` nachvollziehbar |
| OP-04 | Behandlung fremder Platzhalter (A-03, GAP-QA-13) und Platzhalter früherer Antworten im Verlauf (GAP-SEC-18) | (a) `[REDACTED]`; (b) Sperre; (c) unverändert durchlassen | (a); (c) widerspricht INV-42 |
| OP-05 | Antwortlimit und Zählung von Platzhaltern im Output sind unbelegt (A-06) | Messung mit Pilot-Zielsystemen | Wert im Adapter-ADR festlegen; s23 danach anpassen |
