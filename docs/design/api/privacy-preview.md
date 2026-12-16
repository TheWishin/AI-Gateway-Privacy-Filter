# Vertragsnotiz POST /api/v1/privacy/preview

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Data Plane, §06 Fehlervertrag, §03 Policy-Format («Dry-run nie als externe Bypass-Route»), §03 Transformation, §04 Audit und Fehler, §07 User Journey 2; P10; API-ABW-04, -05, -16, -18, -26; RISK-API-02; OP-API-03

## 1. Zweck und Grundlage

Diese Notiz macht den Preview-Endpunkt testbar: Felder, Verarbeitungsregeln, Berechtigung, Begrenzung, Schutz gegen Missbrauch und synthetische Beispiele. Sie ergänzt die folgenden Dokumente und wiederholt sie nicht.

| Grundlage | Rolle |
|---|---|
| `packages/contracts/openapi/gateway-v1.yaml` | Vertragskandidat (`previewPrivacy`, `PrivacyPreviewRequest`, `PrivacyPreviewResponse`, `CategoryCounts`, `ErrorResponse`). Gehört einem anderen Team und bleibt unverändert. |
| `docs/architecture/api-vertrag.md` | Designentscheide: Scope `privacy:preview` (API-ABW-04), Block als HTTP 200 (API-ABW-16), Datenklassen als Zählschlüssel (API-ABW-18), Orakel-Risiko (Abschnitt 6.8). |
| `docs/design/api/fehlerkatalog.md` | Katalogtexte der Fehlermeldungen; hier unverändert übernommen. |
| `docs/design/api/examples/privacy-preview.json` | 13 synthetische Beispielpaare `PV-01` bis `PV-05` und `PV-E01` bis `PV-E08`. |

Leseregel: «§nn» bezeichnet eine Vorgabe der Spezifikation, «V» einen Vorschlag aus dem OpenAPI-Entwurf oder dieser Notiz. Nichts davon ist implementiert.

## 2. Aufruf

| Merkmal | Wert | Herkunft |
|---|---|---|
| Methode und Pfad | `POST /api/v1/privacy/preview` | §06 (Verschiebung nach `/v1/privacy/preview` offen, OP-API-09) |
| Authentisierung | Session-Cookie mit `X-CSRF-Token` (Webchat) oder `Authorization: Bearer <gateway-token>` (Servicekonto) | §06; V |
| Berechtigung | Scope `privacy:preview`, getrennt von `chat:invoke` | §06 «separater Scope»; V (API-ABW-04) |
| Mandant | serverseitig aus der Identität | §06, §02 Schritt 1 |
| Medientyp | `application/json`, UTF-8 | V |
| Antwort-Header | `X-Request-Id`, `Cache-Control: no-store`, `X-Privacy-Decision`, `X-Policy-Version` | §06; V |
| Seiteneffekte | keine ausser Audit-Metadaten und Limitzähler | §06 «keine Persistenz» |
| Wiederholbarkeit | wiederholbar; Retry bei 503 zulässig | V (`api-vertrag.md` 6.7) |

## 3. Felder

### 3.1 Anfrage

Das Schema ist geschlossen. Jedes weitere Feld und jeder doppelte JSON-Schlüssel führt zu 400 `INVALID_REQUEST` (§06).

| Feld | Typ | Pflicht | Grenze | Herkunft |
|---|---|---|---|---|
| `model` | String | ja | Alias einer für den Akteur freigegebenen Route; bestimmt die effektive Policy | V (API-ABW-16) |
| `text` | String | ja | mindestens 1 Zeichen; faktisch durch das Body-Limit von 65536 Bytes begrenzt (ÄV-PV-02) | §06, §02 Schritt 1 |

Nicht vorhanden und damit abgelehnt: Policy-ID, Policy-Entwurf, Modus (`dry_run`, `mode`), Weiterleitungsschalter, Verlauf (`messages`), Stapel mehrerer Texte, Rückgabeoptionen für Details.

### 3.2 Antwort (HTTP 200)

| Feld | Typ | Wann vorhanden | Inhalt | Herkunft |
|---|---|---|---|---|
| `decision` | `allow` \| `pseudonymize` \| `redact` \| `block` | immer | stärkste Aktion über alle Treffer (BLOCK > REDACT > PSEUDONYMIZE > ALLOW) | §06, §03 |
| `category_counts` | Objekt, Schlüssel = acht Datenklassen aus §03, Werte ≥ 0 | immer, auch bei `block` | Anzahl Treffer je Klasse; fehlende Klasse = 0; `{}` = keine Treffer | §06; V (API-ABW-18) |
| `transformed_text` | String | nur bei `decision` ≠ `block` | Text mit Platzhaltern (`[PERSON_1]`, `[EMAIL_1]`) und `[REDACTED]`; bei `allow` unverändert | §06, §03 Transformation |

**Ausdrücklich nicht Teil der Antwort** (§06 «keine Treffer-Rohwerte», §03 «Keine Offenlegung des Originals»):

1. keine Spans und keine Offsets (weder Zeichen- noch Byte-Positionen);
2. keine Rohwerte und keine Treffertexte, auch nicht gekürzt, maskiert oder gehasht;
3. kein `transformed_text` bei `block`, auch nicht teilweise;
4. keine Konfidenzen, Schwellen, Regel-IDs, Entitätstypen unterhalb der Datenklasse, kein Blockgrund;
5. keine Zuordnung Platzhalter → Original (kein Mapping, §03).

## 4. Verarbeitungsregeln

1. **Gleicher Prüfpfad:** Normalisierung, Regelscanner, lokaler Klassifizierer, Policy-Entscheid, Transformation und Egress-Recheck laufen wie in der Data Plane (§02 Schritte 2 bis 5), mit derselben Policy-Version und demselben Plattform-Minimum der Route aus `model`.
2. **Kein Anbieteraufruf:** Schritt 6 und 7 entfallen. Der Preview-Pfad hat keinen Zugriff auf Router, Anbieter-Adapter oder Anbieter-Secrets (Nachweis: Fake Provider zählt 0 Aufrufe, analog T03/T08).
3. **Keine Persistenz:** kein Text, kein Ergebnis, kein Hash in Datenbank, Cache, Log, Trace oder Fehler. `Cache-Control: no-store`.
4. **Audit:** je Aufruf `preview.completed` (Entscheid, Kategorienzählung, Policy-Version, Route, Latenz) oder `preview.failed` (Code), nie Text (§04 Allowlist).
5. **Audit nicht schreibbar:** 503 `SERVICE_UNAVAILABLE`, keine Prüfung (Annahme A-PV-05). Das Audit trägt die Orakel-Erkennung (Abschnitt 7); ohne Audit wäre die Vorschau unbeobachtet.
6. **Fail closed:** Ausfall oder Zeitüberschreitung des Klassifizierers → 503 `PRIVACY_UNAVAILABLE` mit `details.provider_dispatched: false`. Nie ein Ergebnis aus einer unvollständigen Prüfung.
7. **Block ist ein Ergebnis, kein Fehler:** Regel-Block, nicht unterstützte Sprache, nicht analysierbarer Inhalt und fehlende aktive Policy liefern HTTP 200 mit `decision: block` (V, API-ABW-16; Annahme A-PV-03/A-PV-04). Der Preview-Endpunkt liefert nie 403 `POLICY_BLOCKED`.
8. **Reihenfolge der Prüfungen** (wie `chat-completions.md` Regel 5): 413/415 → 401 → 403 Scope/CSRF → 429 → 400 Schema → 403 `MODEL_NOT_APPROVED` → Policy-Snapshot → Prüfung. Der früheste Verstoss bestimmt die Antwort.

## 5. Keine Umgehung der externen Route

§03: «Dry-run nie als externe Bypass-Route.» Daraus folgen diese Regeln:

| Nr. | Regel | Prüfung |
|---|---|---|
| B-01 | Die Vorschau öffnet nie eine Verbindung zu einem Anbieter, auch nicht für «allow». | Fake Provider: 0 Aufrufe über alle Beispiele |
| B-02 | Kein Vorschau-Ergebnis wirkt als Freigabe. Es gibt keine Preview-ID, kein Token, keine Signatur, die `POST /v1/chat/completions` akzeptiert. | Schema beider Endpunkte enthält kein solches Feld |
| B-03 | Jeder Versand wird vollständig neu geprüft, auch wenn derselbe Text zuvor als `allow` angezeigt wurde. «So senden» im Webchat ruft die volle Prüfung auf (`docs/ux/ux-konzept.md`). | E2E: Policy zwischen Vorschau und Versand verschärfen → Versand blockiert |
| B-04 | Ein aus der Vorschau übernommener `transformed_text` ist beim Versand gewöhnlicher Eingabetext; enthaltene Platzhalter gelten als nutzereigene Platzhalter (§03 Kollisionen). | Testfall Platzhalter im Eingabetext |
| B-05 | Die Vorschau prüft nur die aktive Policy der Route. Simulation von Entwürfen (P10 Policy-Vergleich) gehört in die Steuerungs-API, nicht hierher. | Feld `policy_id` → 400 (`PV-E02` analog) |
| B-06 | Kein Beobachtungs- oder Dry-run-Modus in der Data Plane; `mode` bleibt `enforce` (`docs/design/pipeline/policy/policy-schema.md` A-02). | Policy-Validierung |
| B-07 | Ein `allow` in der Vorschau ist keine Zusage für den Versand (Ausgabeprüfung, Policy-Wechsel, Limits). Die Oberfläche sagt das. | UX-Text |

## 6. Wer darf welchen Text prüfen

§06 nennt zwei zulässige Texte: «synthetische Testtexte» und «explizit erlaubte lokale Low-Risk-Textvorschau». Das Gateway kann technisch nicht unterscheiden, ob ein Text synthetisch ist. Die Unterscheidung ist deshalb organisatorisch (Nutzungsregel, Mandanteneinstellung, Hinweis in der Oberfläche) und wird über Akteur, Kanal und Mandanteneinstellung `preview_mode` gesteuert (V, ÄV-PV-06).

| Akteur | Kanal | Scope `privacy:preview` | Synthetischer Testtext | Low-Risk-Vorschau mit echtem Arbeitstext | Limitklasse (Abschnitt 6.1) |
|---|---|---|---|---|---|
| member | Webchat-Session | nur wenn `preview_mode` ≠ `off` | ja | nur bei `preview_mode = low_risk_allowed` und Route mit freigegebenem Low-Risk-Anwendungsfall | L-S |
| policy_admin, tenant_owner | Webchat-Session | ja, solange `preview_mode` ≠ `off` | ja (Regelabstimmung) | wie member | L-S |
| policy_approver, auditor ohne Zusatzrolle | – | nein | nein | nein | – |
| Servicekonto | API-Key | nur auf ausdrückliche Zuweisung (API-ABW-05) | ja (z. B. CI mit synthetischen Fixtures) | nein (Annahme A-PV-06) | L-K |
| Platform operator, Support | – | nein (§04: keine Wildcard-Rolle im Kundenpfad) | nein | nein | – |
| nicht authentisiert | – | – | 401 | 401 | – |

Mandanteneinstellung `preview_mode` (V): `off` (Endpunkt liefert 403 `INSUFFICIENT_SCOPE` für alle), `synthetic_only` (Standard; Oberfläche zeigt vor jeder Vorschau «Nur erfundene Testdaten verwenden»), `low_risk_allowed` (nur Routen mit freigegebenem Low-Risk-Anwendungsfall). Standard entspricht OP-API-03 Empfehlung C. Die Zeilen für policy_admin und tenant_owner folgen den Standardrollen in `api-vertrag.md` Abschnitt 5; die Rollenmatrix in `docs/ux/ux-konzept.md` 3.3 zeigt die Vorschau diesen Rollen nur mit zusätzlicher Member-Rolle (OP-PV-06).

### 6.1 Begrenzung der Aufrufrate

Eigene Zähler, getrennt vom Chat-Limit (§06 «Rate-limited»). Preview verbraucht kein Anbieterbudget; `BUDGET_EXHAUSTED` tritt hier nicht auf.

| Klasse | Je Akteur | Je Mandant | Parallel je Akteur | Herkunft |
|---|---|---|---|---|
| L-S Session | 10 pro Minute, 100 pro Tag | 1000 pro Tag (gemeinsam mit L-K) | 2 | Annahme A-PV-07, Werte legt COST-01 fest |
| L-K Servicekonto | 60 pro Stunde | wie oben | 2 | Annahme A-PV-07 |

Überschreitung: 429 `RATE_LIMITED`, `details.reason` = `RATE_LIMIT` oder `CONCURRENCY_LIMIT`, `Retry-After` in Sekunden (`PV-E07`). Der Webchat löst keine Vorschau beim Tippen aus (`ux-konzept.md`, Zustand idle).

## 7. Massnahmen gegen den Missbrauch als Detektions-Orakel

Risiko RISK-API-02 (`api-vertrag.md` 6.8): Wer die Vorschau nutzt, kann ohne Anbieterkosten Schreibweisen suchen, die der Erkennung entgehen. Die Erkennung ist nicht lückenlos (§04 Grenzen).

| Nr. | Massnahme | Wirkung | Grenze |
|---|---|---|---|
| M-01 | Eigener Scope, Servicekonten nur auf Zuweisung, Mandant kann abschalten | kleiner Kreis von Berechtigten | Insider mit Scope bleiben |
| M-02 | Nur drei Antwortfelder (Abschnitt 3.2) | kein Positions-, Konfidenz- oder Regelkanal | `transformed_text` zeigt dennoch, was ersetzt wurde (§06 so gewollt) |
| M-03 | Kein Blockgrund, Block ohne Teiltext | Block verrät nur Klassen und Anzahl | Klassenzählung bleibt ein grobes Signal |
| M-04 | Strengeres, eigenes Rate-Limit (6.1) | begrenzt systematisches Sondieren | langsames Sondieren über Tage bleibt möglich |
| M-05 | Ein Text pro Aufruf, kein Stapel, gleiches Längenlimit wie Data Plane | kein Massentest in einem Aufruf | – |
| M-06 | Audit jeder Abfrage mit Entscheid und Zählung | nachträgliche Auswertung je Akteur | ohne Text keine Erkennung ähnlicher Varianten (§04 verbietet Prompt-Hashes) |
| M-07 | Alarm, wenn ein Akteur sein Tageslimit (L-S) bzw. sein Stundenlimit (L-K) erreicht oder ein Mandant 80 % seines Tageslimits (Annahme A-PV-08) | Sicherheitsmeldung an Mandanten-Owner | nur Sicherheitszweck, keine Leistungsauswertung von Mitarbeitenden (§01, §07) |
| M-08 | Gleiche Policy und gleiche Modellversion wie die Data Plane | Vorschau ist nicht schwächer und nicht strenger als der Versand | – |
| M-09 | Keine Zusage konstanter Antwortzeit | – | Antwortzeit kann Klassifizierer-Aufwand verraten; Restrisiko (OP-PV-05) |

Restrisiko: Für berechtigte Akteure bleibt die Vorschau ein Orakel. Es ist zu akzeptieren oder über `preview_mode = off` bzw. Einschränkung auf Policy-Rollen zu reduzieren (OP-API-03).

## 8. Antworten und Fehler

| HTTP | Code | `details.reason` | Auslöser | Beispiel |
|---|---|---|---|---|
| 200 | – | – | Entscheid `allow` | PV-01 |
| 200 | – | – | Entscheid `pseudonymize` | PV-02 |
| 200 | – | – | Entscheid `redact` (stärkste Aktion bei PERSON + FINANCIAL) | PV-03 |
| 200 | – | – | Entscheid `block` durch Regel (CH_ID), ohne `transformed_text` | PV-04 |
| 200 | – | – | Entscheid `block` ohne Kategorientreffer (Sprache nicht unterstützt) | PV-05 |
| 400 | `INVALID_REQUEST` | `UNKNOWN_FIELD` | Zusatzfeld, hier `forward`; Feldname erscheint nicht in der Meldung | PV-E02 |
| 400 | `INVALID_REQUEST` | `DUPLICATE_KEY` | doppelter Schlüssel `text` (als `body_raw`, weil JSON-Dateien Duplikate nicht abbilden) | PV-E03 |
| 401 | `UNAUTHENTICATED` | – | keine Anmeldung | PV-E04 |
| 403 | `FORBIDDEN` | `INSUFFICIENT_SCOPE` | Scope fehlt oder `preview_mode = off` | PV-E01 |
| 403 | `FORBIDDEN` | `MODEL_NOT_APPROVED` | Alias unbekannt oder nicht freigegeben | PV-E05 |
| 403 | `FORBIDDEN` | `CSRF_CHECK_FAILED`, `TENANT_SELECTION_REQUIRED` | Session ohne gültiges CSRF-Token bzw. ohne Mandant | – |
| 413 | `PAYLOAD_TOO_LARGE` | – | Body > 65536 Bytes | PV-E06 |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | – | kein JSON in UTF-8 | – |
| 429 | `RATE_LIMITED` | `RATE_LIMIT`, `CONCURRENCY_LIMIT` | Preview-Limit (6.1) | PV-E07 |
| 503 | `PRIVACY_UNAVAILABLE` | – | Klassifizierer nicht verfügbar; `provider_dispatched: false` | PV-E08 |
| 503 | `SERVICE_UNAVAILABLE` | – | Policy-Snapshot oder Audit nicht verfügbar | – |

Fehlerantworten tragen kein `X-Privacy-Decision`. Keine Fehlermeldung enthält Text, Feldwerte oder unbekannte Feldnamen (§06, `fehlerkatalog.md`).

## 9. Beispiele und Prüfung

Datei: `docs/design/api/examples/privacy-preview.json`. Jedes Paar enthält `request` (Methode, Pfad, Header, Body) und `response` (Status, Header, Body). Token und Cookies erscheinen nur als Auslassung (`<gateway-token>`, `<session-cookie>`, `<csrf-token>`).

Synthetische Werte: Namen frei erfunden; E-Mail nur `example.test`; AHV-Nummer `756.1234.5678.97` ist eine verbreitet verwendete Beispielnummer (Herkunft als amtliches Muster UNVERIFIZIERT (Modellwissen); EAN-13-Prüfziffer 7 nachgerechnet); IBAN `CH52 0000 0000 0123 4567 8` mit erfundenem Clearing 00000, MOD-97-Rest 1 nachgerechnet. Kein Schlüssel- oder Tokenformat in der Datei.

Prüfung am 15.12.2026, ausgeführt im Verzeichnis `docs/design/api`:

```text
$ python3 -m json.tool examples/privacy-preview.json > /dev/null && echo "privacy-preview.json: OK"
privacy-preview.json: OK
```

Zusätzliche Konsistenzprüfung mit einem Wegwerfskript (Standardbibliothek, nicht im Repo), Ergebnis `13 pairs; 0 findings`. Geprüft wurde:

1. `X-Request-Id` entspricht `^req_[A-Za-z0-9]{1,40}$` und `error.request_id`; jede Antwort hat `Cache-Control: no-store`.
2. Antworten 200 haben nur `decision`, `category_counts`, `transformed_text`; Schlüssel von `category_counts` gehören zu den acht Datenklassen; `X-Privacy-Decision` = `decision`.
3. `block` ohne `transformed_text`; jeder andere Entscheid mit `transformed_text`.
4. Bei nicht blockierten Ergebnissen: Anzahl verschiedener `[PERSON_n]` = `PERSON`, verschiedener `[EMAIL_n]` = `CONTACT`, `[REDACTED]` = `FINANCIAL`; Entscheid folgt aus der Zählung.
5. Kein Rohwert der Anfragen (Namen, E-Mail, IBAN, AHV) in einem Antwortbody; keine Schlüssel `start`, `end`, `offset`, `span`, `value`, `confidence`.
6. Fehlerantworten ohne `X-Privacy-Decision`; alle E-Mail-Domains reserviert.

Unabhängige Nachprüfung (Review, 15.12.2026): `json.tool` erneut ausgeführt, Ergebnis `privacy-preview.json: OK`; AHV-Prüfziffer (EAN-13) = 7 und IBAN-Rest MOD-97 = 1 bei 21 Zeichen nachgerechnet; alle Meldungen ≤ 200 Zeichen (`Error.message.maxLength`); kein Rohwert in einem Antwortbody.

Für die Blockfälle wurde die Zählung von Hand gegen den Text geprüft: PV-04 enthält einen Namen und eine AHV-Nummer (`PERSON: 1`, `CH_ID: 1`), PV-05 keinen Treffer (`{}`).

## 10. Annahmen

| Nr. | Annahme |
|---|---|
| A-PV-01 | Route `approved-general` hat die Standardwerte aus §03 und einen freigegebenen Low-Risk-Anwendungsfall; sonst wäre PV-01 wegen `unknown_content` ein Block. |
| A-PV-02 | `category_counts` zählt Treffer nach Überlappungsauflösung; dieselbe Entität zweimal erwähnt ergibt 2. Die Beispiele vermeiden Wiederholungen, damit sie von dieser Annahme unabhängig sind (ÄV-PV-03). |
| A-PV-03 | Nicht unterstützte Sprache (Italienisch, §03 «Italienisch als späterer Ausbau») ergibt `block` mit `{}`; die Spracherkennung erkennt den Satz in PV-05 sicher. |
| A-PV-04 | Fehlende aktive Policy ergibt in der Vorschau 200 `block` (in der Data Plane 403 `NO_ACTIVE_POLICY`). |
| A-PV-05 | Ist das Audit nicht schreibbar, verweigert die Vorschau mit 503 `SERVICE_UNAVAILABLE`. |
| A-PV-06 | Servicekonten prüfen nur synthetische Texte; echte Arbeitstexte laufen nur über die Session mit Hinweis in der Oberfläche. |
| A-PV-07 | Limitwerte in 6.1 sind Startvorschläge ohne Messung. |
| A-PV-08 | Alarmschwelle 80 % des Mandanten-Tageslimits ist ein Startvorschlag. |
| A-PV-09 | Namen werden im Demo D1 über den lokalen Klassifizierer oder die gekennzeichnete Namensheuristik erkannt (Charter §13); ohne diese Erkennung entfiele `PERSON` in PV-02 bis PV-04. |

## 11. Änderungsvorschläge

Die OpenAPI-Datei wurde nicht verändert. Vorschläge an das zuständige Team:

| Nr. | Vorschlag | Begründung | Betrifft |
|---|---|---|---|
| ÄV-PV-01 | Die Regel «`transformed_text` genau dann, wenn `decision` ≠ `block`» maschinell prüfbar machen. Die OpenAPI-Datei verzichtet bewusst auf `if`/`then`/`else` (Kompatibilität mit Codegeneratoren) und verweist auf Vertragstests (API-05). Vorschlag: die Paare aus `privacy-preview.json` in der Beschreibung als verbindliche Testfälle dieser Vertragstests nennen oder ein separates Prüfschema nur für Tests mit der Bedingung führen. | Heute validiert ein Block mit Text gegen das Schema; die §06-Invariante hängt allein an den Tests. | `PrivacyPreviewResponse` |
| ÄV-PV-02 | `PrivacyPreviewRequest.text.maxLength` (65536 Zeichen) als «durch das Body-Limit von 65536 Bytes begrenzt» kennzeichnen oder entfernen. | Wert ist wegen der JSON-Hülle und Mehrbyte-Zeichen nie erreichbar; gleiche Lage wie ÄV-CC-01. | `PrivacyPreviewRequest` |
| ÄV-PV-03 | In `CategoryCounts` festlegen, ob Treffer oder verschiedene Entitäten gezählt werden. | Audit, Dashboard und Tests brauchen eine Zählregel; heute «number of detected entities» mehrdeutig. | `CategoryCounts` |
| ÄV-PV-04 | In der Beschreibung von `previewPrivacy` festhalten: nie 403 `POLICY_BLOCKED`; 403 nur mit `INSUFFICIENT_SCOPE`, `MODEL_NOT_APPROVED`, `CSRF_CHECK_FAILED`, `TENANT_SELECTION_REQUIRED`; Sprache, Nicht-Analysierbarkeit und fehlende Policy als 200 `block`. | Sonst zwei Darstellungen desselben Ergebnisses; Clients müssten beide behandeln. | `previewPrivacy` |
| ÄV-PV-05 | Für 503 der Vorschau einen eigenen Baustein statt `UnavailableDataPlane` verwenden: `provider_dispatched` immer `false`, kein `X-Should-Retry: false`. | `UnavailableDataPlane` beschreibt auch den Ausfall der Ausgabeprüfung nach Versand, den es hier nicht gibt. | `responses` |
| ÄV-PV-06 | Mandanteneinstellung `preview_mode` (`off`, `synthetic_only`, `low_risk_allowed`) in der Steuerungs-API vorsehen und eine Erweiterung `x-rate-limit-class: preview` an der Operation führen. | §06 «explizit erlaubte» Vorschau braucht einen Ort der Erlaubnis; das getrennte Limit wird im Vertrag sichtbar. | Steuerungs-API, `previewPrivacy` |
| ÄV-PV-07 | In der Beschreibung von `previewPrivacy` ergänzen: «Audit nicht schreibbar → 503 `SERVICE_UNAVAILABLE`». | Audit ist Teil der Orakel-Massnahmen (M-06). | `previewPrivacy` |

## 12. Auswirkungen auf das Backlog

- **API-01:** Schema-Tests mit allen Paaren aus `privacy-preview.json`; negative Tests B-01 bis B-06.
- **COST-01:** getrennte Zähler L-S und L-K, Werte festlegen (A-PV-07).
- **AUD-01:** Ereignisse `preview.completed` und `preview.failed`; Alarm M-07.
- **UI-01:** Hinweis «Nur erfundene Testdaten verwenden» bei `synthetic_only`; Erklärung, dass `allow` keine Zusage ist (B-07).

## 13. Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-PV-01 | Block ohne Kategorientreffer (PV-05) ist für Nutzende nicht erklärbar: Sprache, nicht analysierbar oder keine Policy sehen gleich aus. | A: so lassen (Orakel klein). B: grober Hinweis `block_reason` mit drei Werten. | **A** im Demo; B wäre eine Erweiterung von §06 und braucht Entscheid des Auftraggebers. |
| OP-PV-02 | Limitwerte für L-S und L-K. | Werte aus COST-01 nach Last- und Nutzungstest | Startwerte aus 6.1 bis zur Messung. |
| OP-PV-03 | Dürfen Servicekonten echte Low-Risk-Texte prüfen? | A: nein (A-PV-06). B: je Mandant erlaubbar. | **A** im MVP. |
| OP-PV-04 | Zählregel für `category_counts` (ÄV-PV-03). | A: Treffer. B: verschiedene Entitäten. | **A**, weil sie ohne Entitätsauflösung deterministisch ist; Entscheid durch Teilbereich Privacy. |
| OP-PV-05 | Antwortzeit als Seitenkanal (M-09). | A: Restrisiko dokumentieren. B: Mindestantwortzeit. | **A**; B kostet Latenz und schliesst den Kanal nicht sicher. |
| OP-PV-06 | Erhalten policy_admin und tenant_owner den Scope `privacy:preview` als Standardrolle (`api-vertrag.md` 5) oder nur mit zusätzlicher Member-Rolle (`ux-konzept.md` 3.3)? | A: Standardrolle. B: nur mit Member-Rolle. | **A**, weil die Regelabstimmung synthetische Prüfungen braucht; Abgleich mit dem Teilbereich UX. |
