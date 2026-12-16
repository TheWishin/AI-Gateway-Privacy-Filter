# Vertragsnotiz POST /v1/chat/completions

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Data Plane, §06 Fehlervertrag, §02 Request Lifecycle, §03 Transformation/Output/Fail closed, §04 Audit und Fehler; API-ABW-02, -04, -06, -07, -08, -09, -14, -15, -20, -24

## 1. Zweck und Grundlage

Diese Notiz beschreibt den Endpunkt `POST /v1/chat/completions` so, dass Tests und Client-Dokumentation daraus abgeleitet werden können. Sie ergänzt zwei bestehende Dokumente und wiederholt sie nicht:

| Grundlage | Rolle |
|---|---|
| `packages/contracts/openapi/gateway-v1.yaml` | Vertragskandidat (Schemas `ChatCompletionRequest`, `ChatCompletionResponse`, `ErrorResponse`). Gehört einem anderen Team und bleibt unverändert. |
| `docs/architecture/api-vertrag.md` | Designentscheide und Abweichungen `API-ABW-nn`, Zuordnung Lifecycle → HTTP (Abschnitt 6.5), Kompatibilitätsgrenzen (6.4). |
| `docs/design/api/examples/chat-completions-requests.json` | 8 synthetische Anfragen `CC-REQ-01` bis `CC-REQ-08`. |
| `docs/design/api/examples/chat-completions-responses.json` | 8 zugehörige Antworten `CC-RES-01` bis `CC-RES-08`. |

Leseregel: Spalte «Herkunft» nennt `§nn` für Vorgaben der Spezifikation und `V` für Elemente, die im OpenAPI-Entwurf als Vorschlag (`x-spec-status: proposed`) geführt und noch nicht freigegeben sind. Nichts davon ist implementiert.

## 2. Aufruf

| Merkmal | Wert | Herkunft |
|---|---|---|
| Methode und Pfad | `POST /v1/chat/completions` | §06 |
| Authentisierung | `Authorization: Bearer <gateway-token>`; nie ein Schlüssel des Anbieters | §06 |
| Berechtigung | Scope `chat:invoke` | V (API-ABW-04) |
| Medientyp | `application/json`, UTF-8, ohne `Content-Encoding` | V (API-ABW-20) |
| Mandant | serverseitig aus der Identität; kein Header, kein Body-Feld | §06, §02 Schritt 1 |
| Request-ID | vom Server erzeugt; vom Client gesendete IDs werden ignoriert | §06 (Server erzeugt); V (Ignorieren, `api-vertrag.md` 4.3) |
| Streaming | nicht unterstützt | §06, §02 Schritt 7 |
| Idempotenz | keine; Wiederholung kann doppelt übermitteln und abrechnen | §06 Fehlervertrag |

## 3. Anfragefelder

Das Schema ist geschlossen. Jedes nicht aufgeführte Feld und jeder doppelte JSON-Schlüssel führt zu 400 `INVALID_REQUEST` (§06).

| Feld | Typ | Pflicht | Grenze | Herkunft |
|---|---|---|---|---|
| `model` | String | ja | Alias einer freigegebenen Route, Muster `^[a-z0-9][a-z0-9._-]{0,63}$`; nie die Modell-ID des Anbieters | §06; V (Muster) |
| `messages` | Array | ja | 1 bis 30 Einträge; letzter Eintrag hat `role: user` | §06 (30); V (API-ABW-15) |
| `messages[].role` | String | ja | nur `user` oder `assistant` | §06 |
| `messages[].content` | String | ja | 1 bis 65536 Zeichen laut Schema; faktisch durch das Body-Limit begrenzt (Abschnitt 6, Regel 3) | §06; V |
| `max_tokens` | Integer | nein | 1 bis 2048; ohne Angabe gilt der Standardwert der Route | §06 (2048); V (Standardwert) |
| `stream` | Boolean | nein | nur `false` | §06 |
| `response_format` | Objekt | nein | nur `{"type": "text"}` | §06; V (API-ABW-15) |

Regeln:

1. Alle `content`-Werte des gesamten Verlaufs werden bei jeder Anfrage neu geprüft, auch `assistant`-Nachrichten (§06 «Alle Texte inkl. Verlauf werden geprüft», §02 Schritt 4). Das Gateway führt keinen Verlauf zwischen Anfragen.
2. URLs im Text bleiben Text und werden nie abgerufen (§06).
3. Eine Systemvorlage wählt ausschliesslich der Server (§06). Die Anfrage hat dafür kein Feld.
4. Abgelehnte Felder und Rollen (`system`, `developer`, `tools`, `temperature` usw.) sind in `api-vertrag.md` Abschnitt 6.4 vollständig aufgeführt.

## 4. Antwortfelder (HTTP 200)

| Feld | Typ | Pflicht | Grenze | Herkunft |
|---|---|---|---|---|
| `id` | String | ja | gleich `X-Request-Id`, Muster `^req_[A-Za-z0-9]{1,40}$` | §06 (Beispiel `req_example`); V (Muster, Gleichheit mit Header) |
| `object` | String | ja | konstant `chat.completion` | §06 |
| `created` | Integer | ja | Unix-Zeit in Sekunden, ≥ 0 | §06 |
| `model` | String | ja | der angefragte Alias, nie die Modell-ID des Anbieters | §06 |
| `choices` | Array | ja | genau 1 Eintrag | §06 (Beispiel); V (Fixierung auf 1) |
| `choices[0].index` | Integer | ja | konstant 0 | §06 |
| `choices[0].message.role` | String | ja | konstant `assistant` | §06 |
| `choices[0].message.content` | String | ja | geprüfter Text; kann `[PERSON_1]`, `[EMAIL_1]`, `[REDACTED]` enthalten; nie Rohwerte der Anfrage | §06, §03 Output |
| `choices[0].finish_reason` | String | ja | `stop`, `length` oder `content_filter` | §06 (`stop`); V (übrige Werte) |
| `usage` | Objekt | **nein, optional** | nur vorhanden, wenn der Anbieter Zähler liefert; sonst fehlt das Feld ganz (kein `null`, keine Nullwerte) | §06 |
| `usage.prompt_tokens`, `.completion_tokens`, `.total_tokens` | Integer | ja, falls `usage` vorhanden | ≥ 0 | §06 |
| `privacy` | Objekt | nein | Entscheid und Kategorienzählung je Stufe `input` und `output`; nur Zählwerte | V (API-ABW-08) |

Regeln:

1. `usage` zählt die an den Anbieter gesendete, transformierte Anfrage, einschliesslich einer serverseitigen Systemvorlage. Die Werte lassen sich clientseitig nicht aus dem Originaltext nachrechnen.
2. Platzhalter werden nicht zurückübersetzt (§03: kein persistentes Mapping, keine Reidentifikation). Der Client erhält `[PERSON_1]`, nicht den Namen.
3. Platzhalternummern gelten nur innerhalb einer Anfrage (§03 «Platzhalter pro Request»). `[PERSON_1]` in zwei Anfragen kann zwei verschiedene Personen bezeichnen.
4. Die Platzhalter tragen den Entitätstyp (`EMAIL`), `category_counts` die Datenklasse (`CONTACT`). Die Abbildung ist offen (GAP-API-05 in `api-vertrag.md`).

## 5. Antwort-Header

| Header | 200 | 403 `POLICY_BLOCKED` | 400, 401, 403 `FORBIDDEN`, 413, 415, 429 | Herkunft |
|---|---|---|---|---|
| `X-Request-Id` | ja | ja | ja | §06 |
| `Cache-Control: no-store` | ja | ja | ja | §06 |
| `X-Privacy-Decision` | ja: stärkste Aktion über Eingabe und Ausgabe | ja: `block` | nein, es gibt keinen Entscheid | §06; V (API-ABW-06) |
| `X-Policy-Version` | ja: opake Kennung | ja | nein | §06; V (API-ABW-07) |
| `Retry-After` | nein | nein | nur 429, ganze Sekunden | §06 |
| `X-Should-Retry: false` | nein | nur bei `stage: output` | nein | V (API-ABW-09) |

`X-Privacy-Decision: allow` bedeutet: Keine Regel hat eine Transformation verlangt. Es ist keine Aussage, der Text sei frei von Personendaten (§03).

## 6. Grenzwerte

Startlimits aus §06, als Plattform-Obergrenzen im Schema. Mandanten- oder routenspezifische Limits dürfen tiefer liegen, nie höher (`api-vertrag.md` Abschnitt 4.4).

| Nr. | Limit | Fall am Limit (zulässig) | Fall darüber | Status und Code darüber | `details.reason` |
|---|---|---|---|---|---|
| G1 | `max_tokens` ≤ 2048 | `max_tokens: 2048` (`CC-REQ-08`) | `max_tokens: 2049` | 400 `INVALID_REQUEST` | `LIMIT_EXCEEDED` (Annahme, ÄV-CC-02) |
| G2 | `max_tokens` ≥ 1 | `max_tokens: 1` | `max_tokens: 0` | 400 `INVALID_REQUEST` | `INVALID_VALUE` (Annahme) |
| G3 | Nachrichten ≤ 30 | 30 Einträge, letzter `user` | 31 Einträge | 400 `INVALID_REQUEST` | `LIMIT_EXCEEDED` (Annahme) |
| G4 | Nachrichten ≥ 1 | 1 Eintrag (`CC-REQ-01`) | `messages: []` | 400 `INVALID_REQUEST` | `INVALID_VALUE` (Annahme) |
| G5 | Body ≤ 64 KiB | 65536 Bytes | 65537 Bytes | 413 `PAYLOAD_TOO_LARGE` | keiner |
| G6 | `content` ≥ 1 Zeichen | 1 Zeichen | leerer String | 400 `INVALID_REQUEST` | `INVALID_VALUE` (Annahme) |
| G7 | Rollen | `user`, `assistant` (`CC-REQ-04`) | `system` (`CC-REQ-07`) | 400 `INVALID_REQUEST` | `UNSUPPORTED_FEATURE` (Annahme) |
| G8 | letzte Nachricht | `role: user` | `role: assistant` | 400 `INVALID_REQUEST` | `INVALID_VALUE` (Annahme) |
| G9 | `stream` | `false` oder weggelassen | `true` | 400 `INVALID_REQUEST` | `UNSUPPORTED_FEATURE` |

In allen Fällen «darüber» wird keine Verbindung zum Anbieter geöffnet, und die Antwort enthält weder den abgelehnten Wert noch Teile des Textes.

Regeln zur Messung:

1. **G5 zählt Bytes des Bodys**, wie sie gelesen werden, nicht Zeichen und nicht `Content-Length` (`api-vertrag.md` 6.3). Die JSON-Hülle zählt mit.
2. **Konstruktion der G5-Fälle** (nachgerechnet, Abschnitt 9): Die kleinste Hülle `{"model":"a","messages":[{"role":"user","content":""}]}` hat 55 Bytes. Mit 65481 druckbaren ASCII-Zeichen ohne JSON-Escape (also ohne `"`, `\` und Steuerzeichen) in `content` hat der Body genau 65536 Bytes (zulässig), mit 65482 Zeichen 65537 Bytes (413).
3. **Das Schema-Maximum von 65536 Zeichen für `content` ist nie erreichbar.** Die Obergrenze liegt bei 65481 druckbaren ASCII-Zeichen; bei Zeichen mit 2 Bytes in UTF-8 (ä, ö, ü) bei 32740 Zeichen. Escapes zählen mit ihrer Länge im Body: `\n` belegt 2 Bytes, `\u00e4` 6 Bytes. Wirksam ist immer G5 (ÄV-CC-01).
4. **G3 und G8 zusammen:** Ein streng abwechselnder Verlauf, der mit `user` beginnt, endet bei 30 Einträgen auf `assistant` und ist damit unzulässig. Er umfasst höchstens 29 Einträge. 30 Einträge sind nur möglich, wenn der Verlauf mit `assistant` beginnt oder zwei gleiche Rollen aufeinander folgen. Ob das zulässig ist, legt der Vertrag nicht fest (OP-CC-02).
5. **Reihenfolge der Prüfungen** (Annahme, aus §02 Schritt 1 bis 3 und `api-vertrag.md` 6.5): Body-Limit (413) und Medientyp (415), dann Authentisierung (401), Scope (403 `FORBIDDEN`) und Rate-Limit (429), danach Schema (400), danach Modellfreigabe (403 `FORBIDDEN`, `MODEL_NOT_APPROVED`). Bei mehreren Verstössen gilt der früheste Schritt. Die Reihenfolge von 413 und 401 ist nicht ausdrücklich festgelegt (OP-CC-03).
6. Eine Grenze für die Eingabelänge in Tokens nennt §06 nicht. §02 Schritt 2 verlangt ein «Limit für Kontext und Tokens»; ein Text, der das Kontextlimit des lokalen Klassifikators übersteigt, wird gesperrt statt gekürzt (§03). Der Zahlenwert ist offen (OP-CC-04).

## 7. Entscheid, Status und Beispiele

| Entscheid | HTTP | `X-Privacy-Decision` | Versand an Anbieter | Antworttext | Beispiel |
|---|---|---|---|---|---|
| allow | 200 | `allow` | ja, unverändert | geprüfte Antwort | `CC-REQ-01` / `CC-RES-01`, `CC-REQ-08` / `CC-RES-08` |
| pseudonymize | 200 | `pseudonymize` | ja, mit `[PERSON_n]`, `[EMAIL_n]` | Platzhalter bleiben stehen | `CC-REQ-02` / `CC-RES-02`, `CC-REQ-04` / `CC-RES-04` |
| redact | 200 | `redact` | ja, mit `[REDACTED]` | `[REDACTED]` bleibt stehen | `CC-REQ-03` / `CC-RES-03` |
| block (Eingabe) | 403 `POLICY_BLOCKED` | `block` | nein | Fehlerobjekt, `stage: input` | `CC-REQ-05` / `CC-RES-05` |
| block (Ausgabe) | 403 `POLICY_BLOCKED` | `block` | ja, bereits erfolgt | Fehlerobjekt, `stage: output` | `CC-REQ-06` / `CC-RES-06` |
| kein Entscheid | 400 `INVALID_REQUEST` | fehlt | nein | Fehlerobjekt | `CC-REQ-07` / `CC-RES-07` |

Beispielkatalog:

| ID | Inhalt | Besonderheit |
|---|---|---|
| `CC-REQ-01` / `CC-RES-01` | minimale Anfrage ohne Treffer | nur Pflichtfelder; `max_tokens` fehlt |
| `CC-REQ-02` / `CC-RES-02` | Name und E-Mail-Adresse | `[PERSON_1]`, `[EMAIL_1]`; Zählung `PERSON: 1`, `CONTACT: 1` |
| `CC-REQ-03` / `CC-RES-03` | Name und IBAN | gemischte Aktionen; Header trägt die stärkste (`redact`) |
| `CC-REQ-04` / `CC-RES-04` | Verlauf mit 3 Nachrichten | Platzhalter aus früherer Antwort im Verlauf; neue Treffer als `[PERSON_2]`, `[PERSON_3]` (Empfehlung B, OP-CC-01); `usage` fehlt |
| `CC-REQ-05` / `CC-RES-05` | AHV-Nummer | Sperre vor Versand; `provider_dispatched: false` |
| `CC-REQ-06` / `CC-RES-06` | Modellantwort enthält neue sensible Daten | Sperre nach Versand; `provider_dispatched: true`, `X-Should-Retry: false` |
| `CC-REQ-07` / `CC-RES-07` | Rolle `system` | 400 ohne Entscheid-Header; abgelehnter Wert wird nicht zurückgegeben |
| `CC-REQ-08` / `CC-RES-08` | alle zulässigen Felder | `max_tokens` am Limit; `finish_reason: length` |

Regeln für die Beispiele:

1. Die IDs sind stabil. Neue Beispiele erhalten die nächste freie Nummer; bestehende Nummern werden nicht neu vergeben.
2. Jede Anfrage verweist mit `response_id` auf ihre Antwort, jede Antwort mit `request_id` zurück.
3. Antworten und Fehler enthalten keine Rohwerte der Anfrage (durch Skript geprüft, Abschnitt 9).
4. Das Token steht nur als Auslassung `<gateway-token>`.
5. Weitere Fehlerfälle (401, 429, 502, 503, 504) liegen im Fehlerkatalog des Teilbereichs (`examples/errors.json`) und werden hier nicht wiederholt.

## 8. Änderungsvorschläge

Die OpenAPI-Datei wurde nicht verändert. Vorschläge an das zuständige Team:

| Nr. | Vorschlag | Begründung | Betrifft |
|---|---|---|---|
| ÄV-CC-01 | `ChatMessage.content.maxLength` entfernen oder in der Beschreibung als «durch das Body-Limit von 65536 Bytes begrenzt» kennzeichnen. | Der Wert 65536 Zeichen ist wegen der Hülle (mindestens 55 Bytes) nie erreichbar. Ein Grenzwerttest «65536 Zeichen zulässig» würde mit 413 scheitern. | `gateway-v1.yaml`, `ChatMessage` |
| ÄV-CC-02 | Im Schema `ErrorReason` festlegen, welcher Wert bei welchem Schemaverstoss gilt: `LIMIT_EXCEEDED` für G1 und G3 (Überschreitung einer Obergrenze, auch der Plattformgrenze), `INVALID_VALUE` für G2, G4, G6, G8, `UNSUPPORTED_FEATURE` für G7 und G9. | Der Entwurf nennt die Werte, ordnet sie den Verstössen aber nicht eindeutig zu. Ohne Zuordnung sind Grenzwerttests nicht eindeutig. | `gateway-v1.yaml`, `ErrorReason`; `api-vertrag.md` 6.5 |
| ÄV-CC-03 | In der Beschreibung der Operation festhalten: Rollen müssen nicht abwechseln; ein Verlauf darf mit `assistant` beginnen. Alternative: Abwechslung verlangen und das faktische Maximum 29 dokumentieren. | Siehe Abschnitt 6, Regel 4. Betrifft Clients, die den Verlauf kürzen. | `gateway-v1.yaml`, Operation `createChatCompletion` |
| ÄV-CC-04 | Beispiele dieser Notiz als benannte `examples` in die Operation übernehmen (allow, redact, Verlauf ohne `usage`). | Der Entwurf enthält nur ein Erfolgsbeispiel (pseudonymize) und keines ohne `usage`. | `gateway-v1.yaml`, Operation `createChatCompletion` |
| ÄV-CC-05 | Beschreibung von `Usage` ergänzen: Zähler beziehen sich auf die transformierte Anfrage. | Vermeidet Rückfragen zu Abweichungen gegenüber einer clientseitigen Zählung. | `gateway-v1.yaml`, `Usage` |

Abweichungen von der Spezifikation enthält diese Notiz nicht. Die bereits geführten Abweichungen des Entwurfs (API-ABW-nn) sind in den Tabellen mit `V` gekennzeichnet.

## 9. Prüfung der Beispieldateien

Ausgeführt am 15.12.2026 im Verzeichnis `docs/design/api/`, Python-Standardbibliothek, kein Fremdpaket.

Syntaxprüfung:

```
$ python3 -m json.tool examples/chat-completions-requests.json > /dev/null && echo "requests: OK"
requests: OK
$ python3 -m json.tool examples/chat-completions-responses.json > /dev/null && echo "responses: OK"
responses: OK
```

Nach der Korrektur durch den unabhängigen Prüfer (`CC-RES-04`) am 15.12.2026 erneut ausgeführt: beide Dateien `OK`.

Zusätzliche Konsistenzprüfung (Wegwerfskript, nicht im Repo, ohne Befund):

| Prüfung | Ergebnis |
|---|---|
| IDs eindeutig; jede Anfrage hat genau eine Antwort und umgekehrt | 8 Anfragen, 8 Antworten |
| Jede Anfrage hält G1, G3, G5 ein | erfüllt |
| E-Mail-Domains nur reserviert | nur `example.test` |
| `X-Privacy-Decision` gleich erwartetem Entscheid; `privacy.decision` gleich stärkster Stufe | erfüllt |
| `id` bzw. `error.request_id` gleich `X-Request-Id`; Muster `req_…` | erfüllt |
| `usage.total_tokens` = Summe der Teilzähler | erfüllt; `usage` fehlt in `CC-RES-04` |
| Keine Rohwerte der Anfragen (Namen, Adresse, AHV-Nummer, IBAN) in der Antwortdatei | kein Treffer |
| Platzhalter in der Antwortdatei | `[EMAIL_1]`, `[PERSON_1]`, `[PERSON_2]`, `[PERSON_3]`, `[REDACTED]` |
| Hülle 55 Bytes; 65481 ASCII-Zeichen → 65536 Bytes; 65482 → 65537 Bytes | nachgerechnet |
| 32740 Zeichen «ä» → 65535 Bytes | nachgerechnet |
| 30 abwechselnde Rollen ab `user` enden auf `assistant`; 29 auf `user` | nachgerechnet |

Prüfziffern der synthetischen Kennzeichen: AHV-Nummer `756.0000.0000.19` (EAN-13, Prüfziffer 9) und IBAN `CH85 9999 9000 0123 4567 8` (MOD-97, Rest 1) sind nachgerechnet und erfunden.

Nicht geprüft: Validierung der Beispiele gegen die Schemas der OpenAPI-Datei. Dafür ist ein JSON-Schema-Validator nötig (Fremdpaket, im Feinkonzept nicht zulässig). Die Beispiele wurden von Hand gegen die Schemas gelesen.

## 10. Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-CC-01 | Wie behandelt das Gateway Platzhalter, die der Client im Verlauf zurücksendet (`CC-REQ-04`)? §03 verlangt, Kollisionen mit «nutzereigenen Platzhaltern» zu erkennen und zu neutralisieren. Im mehrteiligen Gespräch ist dieser Fall die Regel, nicht die Ausnahme. Ohne Mapping kann das Gateway `[PERSON_1]` aus der früheren Antwort keiner Person zuordnen; die neue Nummerierung kann davon abweichen. | A: mitgesendete Platzhalter neutral umschreiben und neu nummerieren. B: Platzhalter im Verlauf unverändert lassen und neue Nummern dahinter vergeben. C: Verlauf mit Platzhaltern ablehnen. | **B** prüfen im Feinkonzept der Transformation; Entscheid durch Teilbereich Privacy. Bis dahin sind Text und Zählung von `CC-RES-04` eine Annahme; sie folgen B. |
| OP-CC-02 | Müssen Rollen abwechseln, darf ein Verlauf mit `assistant` beginnen? | siehe ÄV-CC-03 | keine Abwechslung verlangen; geprüft wird ohnehin jeder Text. |
| OP-CC-03 | Reihenfolge von Body-Limit (413) und Authentisierung (401). | A: 413 zuerst (am Ingress). B: 401 zuerst. | **A**; unauthentisierte grosse Bodys werden nicht gelesen. Als Regel in den Fehlerkatalog aufnehmen. |
| OP-CC-04 | Zahlenwert für das Eingabelimit in Tokens bzw. das Kontextlimit des Klassifikators, und der Fehlercode bei Überschreitung. | A: 403 `POLICY_BLOCKED` mit `NOT_ANALYZABLE` (heutiger Entwurf). B: 400 mit `LIMIT_EXCEEDED`. | Wert aus der Messung des Teilbereichs lokale KI; Code **B**, falls die Grenze vor der Klassifikation deterministisch feststellbar ist. |
| OP-CC-05 | Zählt `category_counts` Vorkommen oder verschiedene Entitäten? Der Entwurf sagt «Number of detected entities». | A: Vorkommen. B: verschiedene Entitäten je Anfrage. | **B**, passend zur Platzhalternummerierung; im Schema präzisieren. |
| OP-CC-06 | Freigabe der Vorschläge `privacy`, `error.details`, `X-Should-Retry` (API-ABW-08, -02, -09). Die Beispiele verwenden sie bereits. | freigeben oder aus den Beispielen entfernen | Entscheid im Review des API-Vertrags (API-02). |
