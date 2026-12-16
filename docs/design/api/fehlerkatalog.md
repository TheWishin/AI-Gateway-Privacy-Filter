# Fehlerkatalog Gateway AI: Fehlerformat, Fehlercodes, Beispiele

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Fehlervertrag, §03 Fail closed, §02 Request Lifecycle, §04 Audit und Fehler; T03, T06, T08, T10, T11, T14

## 1. Zweck und Grundlagen

Dieses Dokument legt für die zehn Fehlercodes aus Master v0.2 §06 fest: Auslöser, HTTP-Status, Meldungstext, Wiederholbarkeit und Empfehlung für Clients. Es ist die Vorlage für den Meldungskatalog (Backlog API-04) und für die Fehlertexte im Webchat.

Grundlagen, die hier nicht wiederholt werden:

| Grundlage | Inhalt, auf den dieses Dokument aufbaut |
|---|---|
| `docs/architecture/api-vertrag.md` | Abschnitt 6.5 (Zuordnung Lifecycle → HTTP), 6.6 (`Retry-After`), 6.7 (Idempotenz), 4.3 (Antwort-Header), 6.1 (`X-Privacy-Decision`) |
| `packages/contracts/openapi/gateway-v1.yaml` | Schemas `ErrorResponse`, `Error`, `ErrorCode`, `ErrorDetails`; Antwortbausteine je Status. Die Datei gehört einem anderen Team und bleibt unverändert. |
| `docs/design/api/examples/errors.json` | Fehlerbeispiele zu diesem Katalog (Abschnitt 6) |

Abgrenzung: Die sieben Zusatzcodes und das Objekt `error.details` aus dem bestehenden Entwurf sind Vorschläge (API-ABW-01, API-ABW-02). Sie werden hier nur referenziert (Abschnitt 7) und sind nicht Teil des Katalogs.

## 2. Fehlerformat

Form gemäss §06:

```json
{"error": {"code": "POLICY_BLOCKED", "message": "…", "request_id": "req_example04"}}
```

| Feld | Regel |
|---|---|
| `code` | Einer der zehn Codes aus Abschnitt 3. Clients verzweigen ausschliesslich über `code`, nie über `message`. |
| `message` | Statischer Katalogtext aus Abschnitt 4. Keine Platzhalter für Eingabewerte, höchstens 200 Zeichen (Grenze aus dem Schema `Error`). |
| `request_id` | Vom Server erzeugt, identisch mit dem Header `X-Request-Id` und der Kennung im Audit. Vom Client gesendete Kennungen werden ignoriert. |

Verbindliche Regeln für jede Fehlerantwort:

1. Die Antwort enthält keine Rohpayload, keine Feldwerte, keine unbekannten Feldnamen, keine Treffertexte, keine Positionen, keine Konfidenzen und keine Regelkennungen (§06, §03 Transformation, §04).
2. Fehlertexte des KI-Anbieters werden nie weitergereicht, auch nicht gekürzt oder umformuliert (§02 Schritt 7, §06).
3. Die Antwort enthält keine internen Details: keine Stacktraces, Hostnamen, Anbieternamen, Modellkennungen des Anbieters, Versionsstände oder Angaben zur Infrastruktur.
4. Jede Fehlerantwort trägt `X-Request-Id` und `Cache-Control: no-store`.
5. 401 unterscheidet nicht zwischen fehlend, ungültig, abgelaufen und widerrufen.
6. Fremde und nicht vorhandene Ressourcen sind nicht unterscheidbar (Abschnitt 5, Regel R1).

## 3. Katalog: Code × Status × Auslöser × Wiederholbarkeit

Die Spalte «Schritt» bezieht sich auf den Request Lifecycle in Master v0.2 §02 (Schritte 1 bis 8). Anfragen an die Steuerungs-API durchlaufen nur die Schritte 1 und 2 sowie die fachliche Verarbeitung; die Schritte 4 bis 7 gelten für `POST /v1/chat/completions`, Schritt 4 und 5 auch für `POST /api/v1/privacy/preview`.

«Wiederholbar» meint: Dieselbe Anfrage unverändert erneut zu senden kann zum Erfolg führen und ist ohne Risiko einer doppelten Übermittlung.

| Code | HTTP | Schritt | Auslöser | Wiederholbar | `Retry-After` |
|---|---|---|---|---|---|
| `INVALID_REQUEST` | 400 | 2 | JSON fehlerhaft, doppelter Schlüssel, unbekanntes Feld, nicht unterstützte Funktion (`stream: true`, Tools, Bilder, Dateien, Rolle system/developer), ungültiger Wert, Limit überschritten (`max_tokens` > 2048, mehr als 30 Nachrichten) | nein | nein |
| `UNAUTHENTICATED` | 401 | 1 | Anmeldedaten fehlen, sind ungültig, abgelaufen oder widerrufen | nein (erst mit gültigen Anmeldedaten) | nein |
| `FORBIDDEN` | 403 | 1, 3 | Scope oder Rolle fehlt; Modellalias für den Actor nicht freigegeben (Schritt 3, Zuordnung laut bestehendem Entwurf) | nein | nein |
| `POLICY_BLOCKED` | 403 | 3, 4, 5, 7 | Keine wirksame Policy; Regel verlangt Sperre; Sprache unbekannt; Inhalt nicht sicher analysierbar; Offset- oder Mappingfehler; erneute Prüfung findet Resttreffer; Antwort des Anbieters enthält neue sensible Daten | nein | nein |
| `NOT_FOUND` | 404 | 1 (Pfad), nach 2 (Ressource) | Unbekannter Pfad (Annahme A1); Ressource existiert nicht oder gehört zu einem anderen Mandanten (Prüfung der Kennung in der fachlichen Verarbeitung nach Schritt 2) | nein | nein |
| `PAYLOAD_TOO_LARGE` | 413 | 1 | Body grösser als das Bodylimit (Startwert 64 KiB), gemessen an den gelesenen Bytes | nein | nein |
| `RATE_LIMITED` | 429 | 1 | Raten-, Parallelitäts- oder Budgetlimit erreicht | ja, nach Ablauf von `Retry-After` | ja, immer |
| `PROVIDER_ERROR` | 502 | 6, 7 | Anbieter nicht erreichbar; Anbieter antwortet mit Fehler; Antwort mit ungültigem Schema, Toolcall oder nicht unterstütztem Typ; nach der Antwortprüfung kein sichtbarer Text, also leer oder nur Leerraum (ADR-017 R-17-11; kein Anbieterfehler, im Log `output_empty_after_check`) | nein, nicht automatisch (Abschnitt 5, R2 bis R5) | nein (im Vertrag als optional vorgeschlagen) |
| `PRIVACY_UNAVAILABLE` | 503 | 4, 7 | Lokale Prüfung nicht verfügbar: Zeitüberschreitung, Ausfall oder Überlast des Detektors; technischer Ausfall der Ausgabeprüfung (Schritt 7, Zuordnung laut bestehendem Entwurf) | Schritt 4: ja, mit Wartezeit. Schritt 7: nein, nicht automatisch | nein (im Vertrag als optional vorgeschlagen) |
| `PROVIDER_TIMEOUT` | 504 | 6, 7 | Keine vollständige Antwort des Anbieters innert Frist | nein, nicht automatisch (Abschnitt 5, R2 bis R5) | nein |

Lesehilfe zu den Schritten:

| Schritt | Mögliche Codes | Verbindung zum Anbieter geöffnet |
|---|---|---|
| 1 Ingress, Authentisierung, Mandant | `PAYLOAD_TOO_LARGE`, `UNAUTHENTICATED`, `FORBIDDEN`, `RATE_LIMITED`, `NOT_FOUND` | nein |
| 2 Schema, Normalisierung, Limits | `INVALID_REQUEST` | nein |
| Steuerungs-API nach Schritt 2 (Kennung im Pfad auflösen) | `NOT_FOUND` | nein |
| 3 Policy und Modellfreigabe | `FORBIDDEN`, `POLICY_BLOCKED` | nein |
| 4 Analyse | `POLICY_BLOCKED`, `PRIVACY_UNAVAILABLE` | nein |
| 5 Transformation und erneute Prüfung | `POLICY_BLOCKED` | nein |
| 6 Aufruf des Anbieters | `PROVIDER_ERROR`, `PROVIDER_TIMEOUT` | möglich |
| 7 Antwort puffern und prüfen | `PROVIDER_ERROR`, `PROVIDER_TIMEOUT`, `POLICY_BLOCKED`, `PRIVACY_UNAVAILABLE` | ja |
| 8 Auditabschluss | kein Code aus §06 (Lücke, siehe Abschnitt 7 und OP-FK-02) | ja |

Fail closed (§03): Jeder Fehler in den Schritten 1 bis 5 beendet die Anfrage, bevor eine Verbindung zum Anbieter geöffnet wird. Jeder Fehler in Schritt 7 oder 8 hält die Antwort zurück; der bereits erfolgte Versand ist nicht rückholbar und wird im Audit festgehalten.

Eingangsprüfungen der Demo D1 (Schritt 1; ADR-023 AB-2 und AB-10; Vertrag `packages/contracts/openapi/gateway-d1.yaml`). Sie verwenden die Codes dieses Katalogs, unterscheiden die Fälle über `details.reason` und senden wie jede Fehlerantwort der Demo `X-Should-Retry: false`:

| Prüfung | Antwort | Auslöser |
|---|---|---|
| Host-Header | 400 `INVALID_REQUEST`, `details.reason: INVALID_VALUE` | Vor dem Routing, auf jedem Pfad: `Host` fehlt, ist mehrfach gesetzt oder ist kein erlaubter Name. Erlaubt sind `127.0.0.1`, `localhost` und `[::1]` mit beliebigem Port sowie die Namen aus `GATEWAY_ALLOWED_HOSTS`. |
| Zwei Anmeldedaten | 401 `UNAUTHENTICATED` | `Authorization` und Sitzungs-Cookie in derselben Anfrage (CK-03). |
| Herkunft (CS-05) | 403 `FORBIDDEN`, `details.reason: CSRF_CHECK_FAILED` | Ändernde Anfrage mit Sitzungs-Cookie: `Sec-Fetch-Site` nicht `same-origin`, `Origin` nicht von einem erlaubten Host oder `null`, ohne `Sec-Fetch-Site` ein `Origin`, das nicht genau die Origin der Anfrage ist (Schema, Host und Port aus `Host`), oder beide Header fehlen. Beim Login gilt dieselbe Prüfung, dort dürfen beide Header fehlen (Client ohne Browser). |
| Inhaltstyp beim Login | 415 `INVALID_REQUEST`, `details.reason: UNSUPPORTED_FEATURE` | Body nicht als `application/json` deklariert (CS-06). Diese Antwort und die Herkunftsprüfung kommen vor der Login-Drossel und zählen nicht als Versuch; jeder wohlgeformte Versuch zählt. |

## 4. Meldungstexte und Client-Empfehlung

Muster nach Hausstil (Charter Abschnitt 12): erster Satz sagt, was passiert ist; zweiter Satz, was es bedeutet; dritter Satz, was die Person tun kann. Anrede «Sie», keine Schuldzuweisung, keine Ausrufezeichen. Die Texte sind wörtlich identisch mit `examples/errors.json`.

### 4.1 `INVALID_REQUEST` (400)

- Meldung: «Die Anfrage ist ungültig und wurde nicht verarbeitet. Es wurde nichts an einen KI-Anbieter gesendet. Prüfen Sie Aufbau und Felder der Anfrage und senden Sie sie erneut.»
- Client: Nicht wiederholen. Anfrage gegen den Vertrag prüfen. Die Meldung nennt bewusst weder Feldname noch Wert.

### 4.2 `UNAUTHENTICATED` (401)

- Meldung: «Die Anmeldung fehlt oder ist nicht mehr gültig. Die Anfrage wurde nicht verarbeitet. Melden Sie sich neu an oder verwenden Sie ein gültiges Gateway-Token.»
- Client: Nicht mit denselben Anmeldedaten wiederholen. Webchat: neu anmelden. API: Token prüfen (`Authorization: Bearer <gateway-token>`), bei Widerruf neuen Schlüssel ausstellen lassen.

### 4.3 `FORBIDDEN` (403)

- Meldung: «Für diese Aktion fehlt die Berechtigung. Die Anfrage wurde nicht ausgeführt. Wenden Sie sich an die Administration Ihrer Organisation.»
- Client: Nicht wiederholen. Scope, Rolle oder Modellfreigabe durch die Administration des Mandanten klären lassen.
- Der bestehende Entwurf ordnet auch eine gescheiterte CSRF-Prüfung und eine fehlende Mandantenauswahl `FORBIDDEN` zu (`api-vertrag.md` 6.5). Für diese Fälle passt der dritte Satz nicht; die Person müsste die Seite neu laden oder einen Mandanten wählen. Siehe OP-FK-07.

### 4.4 `POLICY_BLOCKED` (403)

- Meldung (Sperre der Anfrage, Schritte 3 bis 5): «Die Anfrage wurde gemäss Organisationsrichtlinie gesperrt. Es wurde nichts an einen KI-Anbieter gesendet. Entfernen Sie vertrauliche Angaben und senden Sie die Anfrage erneut.»
- Client: Nicht unverändert wiederholen. Der Text wird nicht angepasst zurückgegeben; die Person überarbeitet ihn selbst. Die Meldung nennt nicht, welche Stelle die Sperre ausgelöst hat.
- Sperre der Antwort (Schritt 7): Der zweite Satz trifft dort nicht zu, weil die Anfrage bereits übermittelt wurde. Dafür ist ein eigener Katalogtext nötig, siehe ÄV-FK-02.
- Nicht analysierbarer Inhalt (`details.reason` = `NOT_ANALYZABLE`, ADR-015 E6), zum Beispiel unsichtbare Zeichen, die Text verbergen: derselbe Code und dieselbe Meldung, keine Kategorien (`category_counts` leer). Unverändert wiederholt ergibt die Anfrage dieselbe Sperre; es ist kein Ausfall. Die Konsole zeigt anhand des Grundes einen eigenen Text («Nicht gesendet: Der Text enthält Zeichen, die sich nicht prüfen lassen.»). Der dritte Satz der Meldung passt für diesen Grund nur bedingt: Es gibt keine erkannte Angabe, die die Person entfernen könnte. Ein eigener Katalogtext ist als ÄV-FK-08 vorgeschlagen (offen); bis zum Entscheid gilt der Text oben.

### 4.5 `NOT_FOUND` (404)

- Meldung: «Die Ressource wurde nicht gefunden. Es wurde nichts geändert. Prüfen Sie die Kennung und den gewählten Mandanten.»
- Client: Nicht wiederholen. Kennung und Mandantenauswahl prüfen. Die Antwort lässt nicht erkennen, ob die Ressource bei einem anderen Mandanten existiert.

### 4.6 `PAYLOAD_TOO_LARGE` (413)

- Meldung: «Die Anfrage ist zu gross und wurde nicht verarbeitet. Es wurde nichts an einen KI-Anbieter gesendet. Kürzen Sie den Text oder den Verlauf und senden Sie die Anfrage erneut.»
- Client: Nicht unverändert wiederholen. Verlauf kürzen oder Text aufteilen. Der Text nennt keine Zahl, weil das Limit konfigurierbar ist (§06: Startlimit).

### 4.7 `RATE_LIMITED` (429)

- Meldung: «Das Limit für Anfragen ist erreicht. Die Anfrage wurde nicht verarbeitet. Warten Sie die im Header Retry-After genannte Zeit ab und senden Sie die Anfrage dann erneut.»
- Client: Frühestens nach Ablauf von `Retry-After` (ganze Sekunden) wiederholen. Keine parallelen Wiederholungen. Bei sehr langen Wartezeiten (Budget aufgebraucht) die Administration informieren, statt zu warten. Der Webchat zeigt die Wartezeit aus `Retry-After` neben der Meldung an, weil Personen im Webchat keine Header sehen.

### 4.8 `PROVIDER_ERROR` (502)

- Meldung: «Der KI-Anbieter hat keine verwertbare Antwort geliefert. Die Anfrage kann bereits übermittelt worden sein. Wiederholen Sie nur bei Bedarf: Eine Wiederholung kann doppelt abgerechnet werden.»
- Client: Keine automatische Wiederholung. Wiederholung nur als bewusster Entscheid der Person oder der aufrufenden Anwendung. SDK-Einstellung siehe Abschnitt 5, R5.

### 4.9 `PRIVACY_UNAVAILABLE` (503)

- Meldung: «Die Datenschutzprüfung ist vorübergehend nicht verfügbar. Ohne abgeschlossene Prüfung gibt das Gateway keine Inhalte weiter. Versuchen Sie es in einigen Minuten erneut.»
- Client: Bei Ausfall vor dem Versand (Schritt 4) Wiederholung mit wachsender Wartezeit zulässig, höchstens zwei Versuche (Annahme A2). Der Code allein zeigt nicht, ob der Ausfall vor oder nach dem Versand lag; ohne dieses Wissen gilt die Regel für unklaren Zustand (R2, R3).
- Ausfall der Ausgabeprüfung (Schritt 7): Der dritte Satz lädt dort zu einer Wiederholung ein, obwohl die Anfrage bereits übermittelt wurde und eine Wiederholung doppelt abgerechnet werden kann. Dafür ist ein eigener Katalogtext nötig, siehe ÄV-FK-07.

### 4.10 `PROVIDER_TIMEOUT` (504)

- Meldung: «Der KI-Anbieter hat nicht rechtzeitig geantwortet. Die Anfrage kann bereits übermittelt worden sein. Wiederholen Sie nur bei Bedarf: Eine Wiederholung kann doppelt abgerechnet werden.»
- Client: Keine automatische Wiederholung. Wie 4.8.

## 5. Regeln zu Wiederholung, Abrechnung und fremden Ressourcen

- **R1 (404 statt 403 für fremde Ressourcen).** Verweist eine Kennung im Pfad auf eine Ressource eines anderen Mandanten, antwortet das Gateway mit 404 `NOT_FOUND`, nie mit 403. Status, Code, Meldung und Header sind identisch mit der Antwort auf eine nicht vorhandene Kennung (§06; T05). 403 `FORBIDDEN` bleibt dem Fall vorbehalten, dass die Ressource zum eigenen Mandanten gehört oder gar keine Ressource adressiert wird und der Scope fehlt. Antwortzeiten dürfen den Unterschied nicht verraten; das ist ein Prüfpunkt für die Sicherheitstests, kein Vertragsinhalt.
- **R2 (keine automatische Wiederholung durch das Gateway nach unklarem Zustand).** Sobald in Schritt 6 Daten an den Anbieter gesendet wurden oder gesendet worden sein könnten, wiederholt das Gateway den Aufruf nicht. Das gilt für 502 und 504 sowie für jeden Fehler in Schritt 7 und 8 (§06).
- **R3 (begrenzte Wiederholung vor dem Versand).** Das Gateway darf nur wiederholen, wenn eindeutig nichts gesendet wurde, zum Beispiel bei gescheitertem Verbindungsaufbau. Die Zahl der Versuche ist begrenzt (Annahme A3: höchstens eine Wiederholung). Ist der Zustand nicht eindeutig, gilt R2.
- **R4 (kein Wechsel der Route).** Eine Wiederholung geht nie an einen anderen Anbieter, ein anderes Modell oder eine andere Region (§02 Schritt 6; T10).
- **R5 (Doppelabrechnung bei Wiederholung durch den Client).** Das Gateway führt im MVP keinen Zwischenspeicher für Antworten (§06); `POST /v1/chat/completions` ist nicht idempotent. Wiederholt ein Client nach 502, 504 oder nach einer eigenen Zeitüberschreitung, kann dieselbe Anfrage ein zweites Mal übermittelt und vom Anbieter ein zweites Mal abgerechnet werden. Dieser Hinweis gehört in die Entwicklerdokumentation und steht in den Meldungen 4.8 und 4.10. Gängige SDKs wiederholen 5xx-Antworten von sich aus; Integrationen stellen automatische Wiederholungen für diesen Endpunkt ab oder begrenzen sie auf 429. Messwerte dazu stehen in `docs/architecture/api-vertrag.md` Abschnitt 6.4 und 6.7; dort ist auch der Vorschlag `X-Should-Retry: false` beschrieben (API-ABW-09), den die offiziellen OpenAI-SDKs befolgen. Quelle für das Python-SDK: Standardwert zwei Wiederholungen, Wiederholung bei 408, 409, 429 und ab 500, Vorrang von `x-should-retry` (https://github.com/openai/openai-python, Dateien `src/openai/_constants.py` und `src/openai/_base_client.py`, Zweig `main`, abgerufen am 15.12.2026).
- **R6 (Wiederholung ohne Risiko).** Ohne Risiko einer doppelten Übermittlung wiederholbar sind 429 (nach `Retry-After`) und 503 aus Schritt 4. Alle 4xx-Codes ausser 429 sind erst nach einer Änderung der Anfrage, der Anmeldedaten oder der Berechtigung sinnvoll zu wiederholen.
- **R7 (Audit).** Jede Fehlerantwort ab Schritt 3 hat ein Audit-Ereignis mit derselben `request_id`, sofern der Auditspeicher schreibbar ist; 403 `FORBIDDEN` aus Schritt 1 erzeugt `authz.denied`, 401 gehört ins Plattform-Sicherheitsprotokoll (Annahme A7, Zuordnung laut bestehendem Entwurf Abschnitt 5). Scheitert der Auditstart, wird keine Anfrage an den Anbieter gestellt (§04; T03); scheitert der Auditabschluss nach dem Versand, wird die Antwort nicht freigegeben, ein Alarm ausgelöst und das Start-Ereignis bleibt erhalten (§04; T14).

Entscheidungstabelle für Clients:

| Antwort | Automatisch wiederholen | Wartezeit | Hinweis an die Person |
|---|---|---|---|
| 400, 413 | nein | – | Anfrage anpassen |
| 401 | nein | – | neu anmelden oder Token ersetzen |
| 403 `FORBIDDEN` | nein | – | Administration ansprechen |
| 403 `POLICY_BLOCKED` | nein | – | vertrauliche Angaben entfernen |
| 404 | nein | – | Kennung und Mandant prüfen |
| 429 | ja | `Retry-After` | bei langer Wartezeit Administration ansprechen |
| 502, 504 | nein | – | Wiederholung kann doppelt abgerechnet werden |
| 503 | nur, wenn sicher nichts gesendet wurde | wachsend, höchstens zwei Versuche | später erneut versuchen |
| Zeitüberschreitung im Client, keine Antwort | nein | – | Zustand unklar; Wiederholung kann doppelt abgerechnet werden |

## 6. Beispiele und Prüfung

Datei: `docs/design/api/examples/errors.json`.

| Schlüssel | Inhalt |
|---|---|
| `errors` | Zehn Einträge, je Code einer, in der Reihenfolge aus Abschnitt 3. `body` hat genau die Form `{error: {code, message, request_id}}`; `http_status` und `headers` zeigen die zugehörige Antwort. |
| `proposed_variants` | Drei Einträge mit dem vorgeschlagenen Objekt `details` und den Texten aus ÄV-FK-02 und ÄV-FK-03. Kein Bestandteil des Katalogs. |

Alle Werte sind synthetisch. Die Datei enthält keine Namen, keine E-Mail-Adressen, keine Tokens und keine Inhalte von Anfragen oder Antworten. Kennungen der Form `req_example01` sind Beispielwerte; die Policy-Version `12` ist der Beispielwert aus der OpenAPI-Datei.

Prüfung 1, gültiges JSON (ausgeführt am 15.12.2026):

```text
$ cd docs/design/api/examples && python3 -m json.tool errors.json > /dev/null; echo "exit=$?"
exit=0
```

Prüfung 2, Inhalt (Einmalprüfung mit der Python-Standardbibliothek, als Aufruf `python3 -c '…' errors.json`; kein Produktcode, nicht im Repository abgelegt). Geprüfte Zusicherungen:

1. `errors` enthält genau die zehn Codes aus §06 in der Reihenfolge aus Abschnitt 3.
2. In `errors` hat jedes `error`-Objekt genau die Schlüssel `code`, `message`, `request_id`.
3. `error.code` stimmt mit dem Eintrag überein; `error.request_id` stimmt mit dem Header `X-Request-Id` überein und entspricht dem Muster `^req_[A-Za-z0-9]{1,40}$` aus der OpenAPI-Datei.
4. Jede Meldung hat höchstens 200 Zeichen und kein Ausrufezeichen.
5. `Retry-After` steht genau bei den Einträgen mit Status 429.
6. Jeder Eintrag trägt `Cache-Control: no-store`.

```text
ok 10 3 189
```

Bedeutung: 10 Katalogeinträge, 3 Vorschlagsvarianten, längste Meldung 189 Zeichen. Alle Zusicherungen erfüllt.

Nicht geprüft: Validierung der Beispiele gegen die Schemas der OpenAPI-Datei. Dafür wäre ein Fremdpaket nötig; die Prüfung gehört in die CI (siehe ÄV-FK-04).

## 7. Zusatzcodes und Änderungsvorschläge

### 7.1 Zusatzcodes aus dem bestehenden Entwurf (nur Verweis)

Der bestehende Entwurf schlägt sieben Codes vor, die §06 nicht nennt (API-ABW-01, GAP-API-07): `METHOD_NOT_ALLOWED` (405), `CONFLICT` (409), `PRECONDITION_FAILED` (412), `UNSUPPORTED_MEDIA_TYPE` (415), `PRECONDITION_REQUIRED` (428), `INTERNAL_ERROR` (500), `SERVICE_UNAVAILABLE` (503). Sie sind nicht entschieden und haben in diesem Katalog weder Meldungstext noch Beispiel. Werden sie angenommen, erhalten sie Texte nach dem Muster aus Abschnitt 4.

Folge für diesen Katalog, solange sie nicht angenommen sind: Für einen Fehler beim Auditabschluss (Schritt 8, T14), für einen technischen Ausfall beim Laden der Policy (Schritt 3) und für einen nicht schreibbaren Auditstart (T03) nennt §06 keinen passenden Code. Siehe OP-FK-02.

### 7.2 Änderungsvorschläge an `packages/contracts/openapi/gateway-v1.yaml`

| Nr. | Vorschlag | Begründung |
|---|---|---|
| ÄV-FK-01 | Die Kurztexte in den Fehlerbeispielen («Ungültige Anfrage.», «Anfrage zu gross.» usw.) durch die Katalogtexte aus Abschnitt 4 ersetzen. | Der Hausstil verlangt drei Aussagen: was ist passiert, was bedeutet es, was kann die Person tun. Alle Texte halten die Grenze `maxLength: 200` ein; das Schema bleibt unverändert. |
| ÄV-FK-02 | Für `POLICY_BLOCKED` zwei Katalogtexte führen: Sperre der Anfrage (4.4) und Sperre der Antwort. Text für die Antwort: «Die Antwort wurde gemäss Organisationsrichtlinie gesperrt. Die Anfrage wurde an den KI-Anbieter übermittelt, die Antwort wird nicht ausgeliefert. Formulieren Sie die Anfrage anders.» | Der Satz «Es wurde nichts an einen KI-Anbieter gesendet» wäre nach Schritt 7 falsch. Die OpenAPI-Datei kennt die Unterscheidung bereits als zwei Beispiele; der Vorschlag macht die Auswahl zur Regel (Schlüssel: Code plus Stufe). |
| ÄV-FK-03 | Für `PROVIDER_ERROR` einen zweiten Katalogtext für den Fall führen, dass eindeutig nichts übermittelt wurde: «Der KI-Anbieter ist nicht erreichbar. Es wurde nichts übermittelt und nichts abgerechnet. Senden Sie die Anfrage später erneut.» | Der Standardtext warnt vor Doppelabrechnung, auch wenn kein Risiko besteht. Der zweite Text setzt voraus, dass das Gateway den Zustand sicher kennt (im Entwurf: `details.provider_dispatched = false`, API-ABW-02). Ohne diese Sicherheit gilt der Standardtext. |
| ÄV-FK-04 | Lint-Regel in der CI: Jede `message` in einem Fehlerbeispiel der OpenAPI-Datei muss wörtlich einem Katalogtext entsprechen; `examples/errors.json` wird gegen das Schema `ErrorResponse` validiert. | Verhindert, dass Vertrag, Katalog und Implementierung auseinanderlaufen. |
| ÄV-FK-05 | In der Beschreibung des Schemas `ErrorCode` und der Antwortbausteine 502 und 504 den Satz zur Doppelabrechnung aus R5 aufnehmen, nicht nur bei `POST /v1/chat/completions`. | §06 verlangt die Dokumentation der möglichen Doppelabrechnung; Entwickler lesen die Bausteine häufig isoliert. |
| ÄV-FK-06 | Für 503 `PRIVACY_UNAVAILABLE` festlegen, wann `Retry-After` gesetzt wird (Vorschlag: bei voller Warteschlange ja, bei Ausfall nein). | §06 verlangt `Retry-After` nur für 429. Der Vertrag führt den Header bei 502 und 503 als optional, ohne Regel, wann er erscheint. |
| ÄV-FK-07 | Für `PRIVACY_UNAVAILABLE` einen zweiten Katalogtext für den Ausfall der Ausgabeprüfung (Schritt 7) führen: «Die Antwort konnte nicht geprüft werden und wird nicht ausgeliefert. Die Anfrage wurde bereits übermittelt. Wiederholen Sie nur bei Bedarf: Eine Wiederholung kann doppelt abgerechnet werden.» | Der Standardtext (4.9) empfiehlt eine Wiederholung; nach dem Versand widerspricht das R2 und R5. Die OpenAPI-Datei sendet in diesem Fall bereits `X-Should-Retry: false` (Baustein `UnavailableDataPlane`). |
| ÄV-FK-08 | Für `POLICY_BLOCKED` mit `details.reason` = `NOT_ANALYZABLE` einen eigenen Katalogtext führen: «Die Anfrage wurde gesperrt, weil sie Zeichen enthält, die sich nicht prüfen lassen. Es wurde nichts an einen KI-Anbieter gesendet. Entfernen Sie unsichtbare Zeichen und senden Sie die Anfrage erneut.» | Der Text aus 4.4 rät, vertrauliche Angaben zu entfernen; bei diesem Grund gibt es keine erkannte Kategorie (`category_counts` leer), und die Person sucht vergeblich. Die Konsole zeigt bereits einen eigenen Text (UX-Konzept, `blocked.not_analyzable`); API-Clients sehen nur `message`. Auswahl über Code plus `details.reason`, wie ÄV-FK-02 über die Stufe; der Text hält `maxLength: 200` ein. |

## 8. Annahmen

| Nr. | Annahme |
|---|---|
| A1 | Ein unbekannter Pfad liefert 404 `NOT_FOUND` im Fehlerformat aus Abschnitt 2. §06 nennt 404 nur für fremde Ressourcen. |
| A2 | Clients wiederholen 503 höchstens zweimal mit wachsender Wartezeit. Die Spezifikation nennt keine Zahl. |
| A3 | Das Gateway wiederholt vor dem Versand höchstens einmal. §06 sagt «begrenzte Wiederholung» ohne Zahl. |
| A4 | Meldungen sind im MVP deutsch. Die Sprachwahl ist im bestehenden Entwurf offen (OP-API-06). |
| A5 | Die Prüfung von Scope und Rolle zählt zu Schritt 1, die Prüfung der Modellfreigabe zu Schritt 3 (Zuordnung aus dem bestehenden Entwurf, Abschnitt 6.5). |
| A6 | «KI-Anbieter» ist der Begriff in Kundentexten; die OpenAPI-Datei schreibt in den Beispielen «Modellanbieter». Die Vereinheitlichung ist Teil von ÄV-FK-01. |
| A7 | Audit-Ereignisse für Fehlerantworten folgen der Zuordnung im bestehenden Entwurf (`api-vertrag.md` Abschnitt 5). §04 regelt nur Auditstart und Auditabschluss, nicht jeden Fehlerfall. |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-FK-01 | Meldungstexte: drei Sätze nach Hausstil oder Kurztexte wie in der OpenAPI-Datei | A: Katalogtexte aus Abschnitt 4 überall. B: Kurztext in der API, ausführlicher Text nur im Webchat. | A. Ein Text je Fall, eine Quelle; der Webchat zeigt `message` unverändert an. |
| OP-FK-02 | Code für Fehler ohne Entsprechung in §06 (Auditabschluss nach Versand, Policy technisch nicht ladbar, Auditstart nicht schreibbar) | A: Zusatzcodes `INTERNAL_ERROR` und `SERVICE_UNAVAILABLE` annehmen (API-ABW-01). B: auf `PRIVACY_UNAVAILABLE` abbilden. | A. Bei B würde ein Fehler nach dem Versand als wiederholbar erscheinen. Entscheid durch den Auftraggeber, weil §06 erweitert wird. |
| OP-FK-03 | Zwei Texte für `POLICY_BLOCKED`, `PROVIDER_ERROR` und `PRIVACY_UNAVAILABLE` (ÄV-FK-02, ÄV-FK-03, ÄV-FK-07), für `POLICY_BLOCKED` ein dritter bei `NOT_ANALYZABLE` (ÄV-FK-08) | A: annehmen. B: je Code ein Text, der beide Fälle abdeckt. | A. Bei B müsste der Text für die Sperre der Anfrage offenlassen, ob etwas gesendet wurde. |
| OP-FK-04 | Englische Fassung der Katalogtexte | A: erst nach Entscheid zu OP-API-06. B: sofort mitführen. | A. |
| OP-FK-05 | Zahl der Wiederholungen vor dem Versand (A3) und Empfehlung an Clients für 503 (A2) | Werte festlegen nach Messung der lokalen Prüfung unter Last. | Offen bis zum Ergebnis der Lastmessung. |
| OP-FK-06 | Sprachliche Abnahme der Texte | Durchsicht durch die für Kundentexte verantwortliche Rolle. | Vor dem Pilot. |
| OP-FK-07 | `FORBIDDEN` bei gescheiterter CSRF-Prüfung und fehlender Mandantenauswahl (4.3) | A: eigene Katalogtexte, ausgewählt über `details.reason` (setzt API-ABW-02 voraus). B: ein Text für alle `FORBIDDEN`-Fälle, der dritte Satz allgemein («Laden Sie die Seite neu oder wenden Sie sich an die Administration»). | A, sobald `details` entschieden ist; bis dahin B. |
