# User Stories Epic 01: Gateway-API (Datenebene)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle (Schritte 1, 2, 7, 8), §06 API Contract, §01 P06 und P10, §10 T03/T07/T10/T14, §11 Spec-Ticket API-01

## 1. Zweck und Abgrenzung

Rohmaterial für den priorisierten Backlog. Das Epic deckt die drei Endpunkte der Datenebene ab: `POST /v1/chat/completions`, `GET /v1/models`, `POST /api/v1/privacy/preview`. Die Spezifikation wird nicht wiederholt; massgeblich sind Master v0.2 und `docs/architecture/api-vertrag.md`.

| Nicht in diesem Epic | Zuständiges Epic / Ticket |
|---|---|
| Erkennung, Textnormalisierung, Policy, Transformation (Lifecycle 3 bis 5) | Erkennung, Klassifikator, Policy (PRIV-01, POL-01, PRIV-02) |
| Provideradapter, Egress, Modellfreigabe (Lifecycle 6) | Anbieter-Adapter (ROUTE-01) |
| Ausstellung, Rotation, Widerruf von Schlüsseln; OIDC | Authentisierung und Mandanten (IAM-01, DB-01) |
| Inhaltliche Output-Prüfung, Auditmodell, Quotenzähler | PRIV-03, AUD-01, COST-01 |
| Control Plane (`/api/v1/policies`, `/audit`, `/usage`, Keys) | Verwaltungs-Epics |

Dieses Epic liefert jeweils nur den API-Rand: Vertrag, Prüfung der Eingabe, Statuscode, Fehlerform, Header. Wo eine Story eine fremde Komponente braucht, steht sie als Abhängigkeit; bis zur Lieferung wird gegen einen Test-Doppelgänger geprüft.

## 2. Konventionen

1. Story-ID `ST-API-nn`, Abnahmekriterium `AK-nn.m`. IDs bleiben stabil; gestrichene IDs werden nicht neu vergeben.
2. Kriterien im Format Gegeben / Wenn / Dann. **(N)** kennzeichnet einen Negativ- oder Fail-closed-Fall.
3. Schätzung als T-Shirt-Grösse. **Annahme** (Master §11: «Aufwände nach Discovery schätzen»): XS bis 0.5 Personentage, S bis 2, M bis 5, L bis 10, XL bis 15. Keine Story ist grösser als XL. Die Werte sind vorläufig und keine Zusage.
4. Stufe = Roadmap-Stufe S0 bis S7 gemäss Master §11.
5. «Fake Provider» ist der Test-Anbieter aus Spec-Ticket API-01. Er zeichnet auf, ob und mit welchem Inhalt er aufgerufen wurde.
6. Alle Beispiele sind synthetisch (`demo@example.test`, «Demo Person»). Gateway-Tokens erscheinen nur als `<gateway-token>`.
7. `details.reason`, `details.provider_dispatched`, die Scopes `chat:invoke`, `models:read`, `privacy:preview` und der Header `X-Should-Retry` stammen aus `api-vertrag.md` (API-ABW-02, -04, -09). Sie stehen nicht in Master §06 und gelten hier als **Änderungsvorschlag**, bis der Vertrag freigegeben ist. Kriterien, die davon abhängen, sind mit **(ÄV)** markiert.

## 3. Übersicht

| ID | Titel | Grösse | Stufe | D1 | Abhängig von |
|---|---|---|---|---|---|
| ST-API-01 | OpenAPI-3.1-Vertrag im Repo | M | S1 | ja | ARCH-01, SEC-01 |
| ST-API-02 | Fake Provider für Vertragstests | S | S1 | ja | SEC-01 |
| ST-API-03 | Einheitlicher Fehlervertrag | M | S1 | ja | ST-API-01 |
| ST-API-04 | Ingress: Bodylimit und Medientyp | S | S1 | ja | ST-API-03 |
| ST-API-05 | Authentisierung und Mandant am API-Rand | M | S1 | ja, ein Mandant | IAM-01, DB-01, ST-API-03 |
| ST-API-06 | Strikter JSON-Parser | M | S1 | ja | ST-API-03, ST-API-04 |
| ST-API-07 | Ablehnung nicht unterstützter Funktionen | S | S1 | ja | ST-API-06 |
| ST-API-08 | Startlimits für Nachrichten und Tokens | S | S1 | ja | ST-API-06 |
| ST-API-09 | Chat-Completion: Erfolgspfad | L | S1 (Gerüst), S3 (vollständig) | ja | ST-API-02, -05 bis -08, PRIV-02, ROUTE-01 |
| ST-API-10 | Response-Header | S | S1, S3 | ja | ST-API-03, ST-API-09, POL-01 |
| ST-API-11 | Policy-Sperre und Ausfall der lokalen Prüfung | M | S2, S3 | ja | ST-API-09, PRIV-01, POL-01, AUD-01 |
| ST-API-12 | Providerfehler sicher abbilden | M | S3 | ja | ST-API-09, ROUTE-01, PRIV-03 |
| ST-API-13 | Auditabschluss vor Antwortfreigabe | M | S3 | ja | AUD-01, ST-API-09 |
| ST-API-14 | Rate-Limit-Antwort mit Retry-After | S | S3 | offen | COST-01, ST-API-03 |
| ST-API-15 | Retry-Verhalten und Doppelabrechnung | S | S3 | ja | ST-API-12 |
| ST-API-16 | Modell-Aliasliste | S | S1 (Gerüst), S3 | ja | ST-API-05, ROUTE-01 |
| ST-API-17 | Privacy-Vorschau ohne Provideraufruf | L | S2 | ja | ST-API-05, -06, PRIV-01, POL-01, PRIV-02 |
| ST-API-18 | Vorschau gegen Missbrauch absichern | M | S2, S3 | teilweise | ST-API-17, COST-01, AUD-01 |

Spalte D1: Zuordnung zum Demo-Schnitt D1 des Teams (ein Prozess, SQLite, Gateway-API-Schlüssel statt OIDC, ein Mandant, Demo-Anbieter ohne Netzwerk). **Annahme:** D1 nennt Rate-Limits nicht ausdrücklich; ST-API-14 und das Limit aus AK-18.2 bleiben bis zum Entscheid offen (OP-09). Cross-Tenant-Kriterien (AK-05.4, AK-14.2, AK-16.3) sind erst mit mehreren Mandanten prüfbar.

## 4. Stories

### ST-API-01 OpenAPI-3.1-Vertrag im Repo

Als Entwicklerin einer Kundenanwendung möchte ich einen versionierten, geprüften API-Vertrag, damit ich meine Integration gegen eine verbindliche Beschreibung bauen kann.

Quelle: §06 Einleitung; API-01 · Test: Vertragstest (Done-Kriterium API-01) · Grösse M · Stufe S1 · Abhängig: ARCH-01, SEC-01

1. AK-01.1 Gegeben der Vertrag liegt als OpenAPI-3.1-Datei im Repo. Wenn die CI läuft. Dann wird die Datei validiert und ein ungültiger Vertrag verhindert den Merge.
2. AK-01.2 Gegeben die drei Endpunkte der Datenebene. Wenn eine Antwort der Implementierung gegen den Vertrag geprüft wird. Dann entspricht jede Antwort (Erfolg und Fehler) einem im Vertrag definierten Schema.
3. AK-01.3 **(N)** Gegeben eine Implementierung, die ein nicht im Vertrag stehendes Antwortfeld liefert. Wenn der Vertragstest läuft. Dann schlägt er fehl.
4. AK-01.4 **(N)** Gegeben die Beispiele im Vertrag. Wenn die CI sie prüft. Dann enthalten sie nur reservierte Testdomains und keine schlüsselförmigen Zeichenketten; andernfalls schlägt die Prüfung fehl.
5. AK-01.5 Gegeben eine Vertragsänderung. Wenn sie eingereicht wird. Dann ist ein Review vor der Implementierung dokumentiert (§06 «vor Implementation Review»).

### ST-API-02 Fake Provider für Vertragstests

Als Testingenieur möchte ich einen Fake Provider mit einstellbarem Verhalten, damit alle Tests der Datenebene ohne externen Anbieter laufen und jeder Aufruf nachweisbar ist.

Quelle: §11 API-01 («Fake Provider»), §11 Schlusssatz zum Backlog · Test: Grundlage für T01, T03, T07, T08, T10 · Grösse S · Stufe S1 · Abhängig: SEC-01

1. AK-02.1 Gegeben ein Testlauf. Wenn das Gateway den Fake Provider aufruft. Dann sind Anzahl der Aufrufe und empfangene Payload im Test abfragbar.
2. AK-02.2 Gegeben der Fake Provider ist auf «Timeout», «429», «5xx mit Fehlertext», «ungültige Antwort», «Antwort mit Toolcall», «Antwort ohne Usage» oder «Antwort mit neuer synthetischer Personenangabe» gestellt. Wenn das Gateway ihn aufruft. Dann verhält er sich reproduzierbar so.
3. AK-02.3 **(N)** Gegeben ein Test, der «kein Provideraufruf» erwartet. Wenn der Fake Provider trotzdem einen Aufruf verzeichnet. Dann schlägt der Test fehl.

Hinweis: Schnitt zum Epic Anbieter-Adapter klären (OP-01).

### ST-API-03 Einheitlicher Fehlervertrag

Als Entwicklerin möchte ich für jeden Fehler dieselbe Hülle mit festem Code, damit meine Anwendung zuverlässig verzweigen kann und nie Rohinhalte in Fehlermeldungen erscheinen.

Quelle: §06 Fehlervertrag; §04 Audit und Fehler; Leitplanke «keine Rohtexte in Fehlern»; API-01 · Test: T07, T08, T10 · Grösse M · Stufe S1 · Abhängig: ST-API-01

1. AK-03.1 Gegeben ein beliebiger Fehler auf der Datenebene. Wenn das Gateway antwortet. Dann hat der Body die Form `{"error":{"code","message","request_id"}}`, und `request_id` ist servergeneriert.
2. AK-03.2 Gegeben die Fehlerkatalog-Tabelle in Abschnitt 5. Wenn je Zeile der auslösende Fall getestet wird. Dann liefert das Gateway genau den Status und Code der Zeile.
3. AK-03.3 **(N)** Gegeben eine Anfrage mit einem Canary-Text in `content`, in einem unbekannten Feldnamen und in einem ungültigen Wert. Wenn die Anfrage abgelehnt wird. Dann kommt der Canary weder im Antwortbody noch in Headern noch in Logs vor (kein Framework-Standardfehler mit Eingabewert).
4. AK-03.4 **(N)** Gegeben ein unerwarteter interner Fehler. Wenn das Gateway antwortet. Dann enthält die Antwort keinen Stacktrace und keine Konfigurationsdetails. **Annahme/ÄV:** Status 500 `INTERNAL_ERROR` gemäss API-ABW-01, da §06 keinen Code dafür nennt.
5. AK-03.5 **(N)** Gegeben ein Aufruf eines nicht definierten Pfads, zum Beispiel `POST /v1/embeddings`. Wenn das Gateway antwortet. Dann 404 `NOT_FOUND` in der Fehlerhülle und kein Provideraufruf (§06 «Kein generischer Proxy-Endpunkt»). **Annahme:** §06 nennt 404 nur für fremde Ressourcen; die Anwendung auf nicht definierte Pfade ist eine Präzisierung.

### ST-API-04 Ingress: Bodylimit und Medientyp

Als Betreiber möchte ich zu grosse oder falsch kodierte Anfragen vor jeder Verarbeitung abweisen, damit das Gateway nicht überlastet wird und keine Anfragekörper in Logs gelangen.

Quelle: §02 Schritt 1; §06 «Payload ≤ 64 KiB»; API-01 · Test: T11 (grosse Bodies), T08 · Grösse S · Stufe S1 · Abhängig: ST-API-03

1. AK-04.1 Gegeben ein Body von genau 65'536 Bytes mit gültigem Inhalt. Wenn er gesendet wird. Dann wird er nicht wegen der Grösse abgelehnt.
2. AK-04.2 **(N)** Gegeben ein Body von 65'537 Bytes. Wenn er gesendet wird. Dann 413 `PAYLOAD_TOO_LARGE`, das Lesen bricht ab und der Fake Provider verzeichnet keinen Aufruf.
3. AK-04.3 **(N)** Gegeben ein zu grosser Body mit falscher oder fehlender `Content-Length`. Wenn er gesendet wird. Dann gilt das Limit für die tatsächlich gelesenen Bytes und die Antwort ist 413.
4. AK-04.4 **(N)** Gegeben eine Anfrage mit Canary im Body. Wenn sie verarbeitet oder abgelehnt wird. Dann enthält kein Zugriffs- oder Anwendungslog den Body (§02 «keine Requestbody-Logs»).
5. AK-04.5 **(N)** Gegeben ein anderer Medientyp als `application/json` oder ein gesetztes `Content-Encoding`. Wenn die Anfrage eintrifft. Dann wird sie abgelehnt. **ÄV:** 415 `UNSUPPORTED_MEDIA_TYPE` (API-ABW-20); nach §06 allein wäre es 400.
6. AK-04.6 Gegeben das Limit ist konfiguriert. Wenn der Betreiber einen tieferen Wert setzt. Dann gilt dieser ohne Codeänderung (§06 «konfigurierbare Startlimits»).

### ST-API-05 Authentisierung und Mandant am API-Rand

Als Sicherheitsverantwortliche des Kunden möchte ich, dass jeder Aufruf der Datenebene authentisiert ist und der Mandant serverseitig bestimmt wird, damit niemand über Header in einen fremden Mandanten wechseln kann.

Quelle: §02 Schritt 1; §06 Auth; §01 P01, P02; §04 Auth und Schlüssel; IAM-01, API-01 · Test: T06, T05 · Grösse M · Stufe S1 · Abhängig: IAM-01, DB-01, ST-API-03

1. AK-05.1 Gegeben ein gültiges Gateway-Token. Wenn ein Endpunkt der Datenebene aufgerufen wird. Dann sind actor und tenant aus der serverseitigen Identität bestimmt.
2. AK-05.2 **(N)** Gegeben ein fehlendes, ungültiges, abgelaufenes oder widerrufenes Token. Wenn die Anfrage eintrifft. Dann 401 `UNAUTHENTICATED`, ohne Unterscheidung des Grunds, und kein Provideraufruf.
3. AK-05.3 **(N)** Gegeben ein gültiges Token ohne den nötigen Scope. Wenn die Anfrage eintrifft. Dann 403 `FORBIDDEN` und kein Provideraufruf. **(ÄV)** Scope-Namen gemäss Konvention 7.
4. AK-05.4 **(N)** Gegeben ein gültiges Token von Mandant A und ein Header oder Body-Feld, das Mandant B nennt. Wenn die Anfrage eintrifft. Dann bleibt der Mandant A; ein Body-Feld führt nach ST-API-06 zu 400.
5. AK-05.5 **(N)** Gegeben ein Provider-Schlüssel im `Authorization`-Header. Wenn die Anfrage eintrifft. Dann 401, und der Wert wird weder weitergeleitet noch protokolliert (§04 «Keine Pass-through-Authorization»).

### ST-API-06 Strikter JSON-Parser

Als Sicherheitsverantwortliche möchte ich, dass unbekannte Felder und doppelte JSON-Schlüssel abgelehnt werden, damit kein ungeprüftes Feld am Schema vorbei zum Anbieter gelangt.

Quelle: §06 Einleitung; §02 Schritt 2; API-01 · Test: **T07 (unbekannte Felder)** · Grösse M · Stufe S1 · Abhängig: ST-API-03, ST-API-04

1. AK-06.1 Gegeben das Beispiel aus §06 (`model`, `messages`, `max_tokens`, `stream:false`). Wenn es gesendet wird. Dann besteht es die Schemaprüfung.
2. AK-06.2 **(N)** Gegeben ein Body mit einem unbekannten Feld auf oberster Ebene oder in einer Nachricht. Wenn er gesendet wird. Dann 400 `INVALID_REQUEST`, kein Provideraufruf.
3. AK-06.3 **(N)** Gegeben ein Body mit doppeltem Schlüssel (`"model"` zweimal), auch verschachtelt und auch über Unicode-Escape geschrieben. Wenn er gesendet wird. Dann 400 `INVALID_REQUEST`; es gewinnt weder der erste noch der letzte Wert.
4. AK-06.4 **(N)** Gegeben fehlerhaftes JSON, ungültiges UTF-8, `NaN` oder ein falscher Datentyp (Zahl statt Text in `content`). Wenn der Body gesendet wird. Dann 400 `INVALID_REQUEST`, ohne Typumwandlung.
5. AK-06.5 **(N)** Gegeben ein unbekannter Query-Parameter. Wenn die Anfrage eintrifft. Dann 400 `INVALID_REQUEST`. **ÄV** (API-ABW-20); §06 nennt nur Felder.
6. AK-06.6 Gegeben eine abgelehnte Anfrage. Wenn die Antwort gebildet wird. Dann nennt sie weder den unbekannten Feldnamen noch einen Eingabewert (siehe AK-03.3).

### ST-API-07 Ablehnung nicht unterstützter Funktionen

Als Produktverantwortliche möchte ich, dass alles ausserhalb des Text-MVP eindeutig abgelehnt wird, damit keine ungeprüften Inhaltsarten oder Werkzeugaufrufe das Gateway passieren.

Quelle: §06 Data Plane; §01 P06; §02 Schritt 2 («keine URL-/Datei-Auflösung»); API-01 · Test: **T07**, T13 · Grösse S · Stufe S1 · Abhängig: ST-API-06

| Nr. | Eingabe (je einzeln getestet) | Erwartung |
|---|---|---|
| a | `stream: true` | 400 |
| b | `tools`, `tool_choice`, `functions`, `function_call` | 400 |
| c | Nachricht mit `role` `system`, `developer`, `tool` oder `function` | 400 |
| d | `content` als Liste mit Bild-, Audio- oder Dateiteil | 400 |
| e | `response_format` ungleich Text | 400 |
| f | Feld, das eine URL als Abrufauftrag angibt | 400 |

1. AK-07.1 **(N)** Gegeben je eine Eingabe a bis f. Wenn sie gesendet wird. Dann 400 `INVALID_REQUEST` und der Fake Provider verzeichnet keinen Aufruf.
2. AK-07.2 Gegeben `stream: false` oder ein fehlendes `stream`. Wenn die Anfrage gesendet wird. Dann wird sie akzeptiert. **Annahme:** fehlendes `stream` gilt als `false`.
3. AK-07.3 **(N)** Gegeben ein Text, der `https://intranet.example.test/datei` enthält. Wenn die Anfrage verarbeitet wird. Dann bleibt die URL Text; das Gateway löst keine Verbindung zu diesem Host aus (Nachweis über Egress-Aufzeichnung im Test).
4. AK-07.4 Gegeben eine Anfrage nur mit `user`- und `assistant`-Nachrichten. Wenn sie gesendet wird. Dann wird sie akzeptiert; eine Systemvorlage kommt höchstens serverseitig dazu.

### ST-API-08 Startlimits für Nachrichten und Tokens

Als Betreiber möchte ich konfigurierbare Obergrenzen für Nachrichtenzahl und `max_tokens`, damit Kosten und Prüfaufwand je Anfrage begrenzt bleiben.

Quelle: §06 Data Plane (Startlimits); §02 Schritt 2; API-01 · Test: T11, **T07** (Negativtests) · Grösse S · Stufe S1 · Abhängig: ST-API-06

1. AK-08.1 Gegeben 30 Nachrichten und `max_tokens: 2048`. Wenn die Anfrage gesendet wird. Dann wird sie nicht wegen der Limits abgelehnt.
2. AK-08.2 **(N)** Gegeben 31 Nachrichten oder eine leere Nachrichtenliste. Wenn die Anfrage gesendet wird. Dann 400 `INVALID_REQUEST`, kein Provideraufruf. **Annahme** (api-vertrag 4.4): Untergrenzen 1 Nachricht und `max_tokens` 1 stehen nicht in §06.
3. AK-08.3 **(N)** Gegeben `max_tokens: 2049`, `0` oder ein negativer Wert. Wenn die Anfrage gesendet wird. Dann 400 `INVALID_REQUEST`; der Wert wird nicht stillschweigend gekürzt.
4. AK-08.4 Gegeben ein tiefer konfiguriertes Limit. Wenn eine Anfrage darüber liegt. Dann 400. **Annahme** (api-vertrag 4.4): Die Werte aus §06 sind Obergrenzen; Konfiguration darf nur senken.
5. AK-08.5 Gegeben eine Anfrage ohne `max_tokens`. Wenn sie verarbeitet wird. Dann setzt das Gateway serverseitig einen Wert von höchstens 2048. **Annahme**, in §06 nicht geregelt (OP-03).

### ST-API-09 Chat-Completion: Erfolgspfad

Als Entwicklerin möchte ich eine Textanfrage über `POST /v1/chat/completions` stellen und eine geprüfte Antwort in bekannter Form erhalten, damit ich bestehende Integrationen mit wenig Aufwand anbinden kann.

Quelle: §06 Data Plane; §01 P06; §02 Schritte 2 und 7; API-01, ROUTE-01 · Test: T01, T04, T08, **T07** (AK-09.6) · Grösse L · Stufe S1 (Gerüst gegen Fake Provider), S3 (mit Prüfung und Audit) · Abhängig: ST-API-02, -05 bis -08, PRIV-02, ROUTE-01

1. AK-09.1 Gegeben eine gültige Anfrage mit dem Text «Formuliere eine Nachricht an Demo Person, demo@example.test.» und eine pseudonymisierende Policy. Wenn sie gesendet wird. Dann 200 mit `id`, `object: "chat.completion"`, `created`, `model` (Alias), genau einer `choice` mit `role: "assistant"` und Text.
2. AK-09.2 **(N)** Gegeben dieselbe Anfrage. Wenn der Fake Provider die Payload aufzeichnet. Dann enthält sie weder «Demo Person» noch `demo@example.test`, und die Antwort an den Client enthält keine Rohwerte.
3. AK-09.3 Gegeben ein Verlauf mit mehreren Nachrichten. Wenn die Anfrage verarbeitet wird. Dann werden alle Nachrichten der Prüfung übergeben, nicht nur die letzte (§06 «Alle Texte inkl. Verlauf»).
4. AK-09.4 Gegeben der Provider liefert keine Usage-Angaben. Wenn die Antwort gebildet wird. Dann fehlt das Feld `usage`; es wird nicht geschätzt oder mit Null gefüllt.
5. AK-09.5 **(N)** Gegeben das Gateway. Wenn die Antwort des Providers eintrifft. Dann wird sie vollständig lokal gepuffert und erst nach bestandener Prüfung in einem Stück zurückgegeben; es gibt keine Teilantwort (§02 Schritt 7).
6. AK-09.6 **(N)** Gegeben `model` nennt die echte Modell-ID eines Anbieters statt eines Alias. Wenn die Anfrage gesendet wird. Dann wird sie abgelehnt, kein Provideraufruf (T07 «unapproved model»). **ÄV:** 403 `FORBIDDEN`, nicht unterscheidbar von «nicht freigegeben» (API-ABW-14).

### ST-API-10 Response-Header

Als Entwicklerin möchte ich in jeder Antwort Request-ID, Entscheid und Policy-Version sehen, damit ich Supportfälle ohne Rohinhalte nachvollziehen kann.

Quelle: §06 Response-Headers; §04 Audit-Allowlist; API-01, POL-01 · Test: T08, T09 · Grösse S · Stufe S1 (`X-Request-Id`, `Cache-Control`), S3 (übrige) · Abhängig: ST-API-03, ST-API-09, POL-01

1. AK-10.1 Gegeben eine erfolgreiche Chat-Anfrage. Wenn die Antwort eintrifft. Dann trägt sie `X-Request-Id`, `X-Privacy-Decision`, `X-Policy-Version` und `Cache-Control: no-store`.
2. AK-10.2 Gegeben eine Fehlerantwort. Wenn sie eintrifft. Dann trägt sie `X-Request-Id` (gleich `error.request_id`) und `Cache-Control: no-store`.
3. AK-10.3 **(N)** Gegeben der Client sendet einen eigenen `X-Request-Id`. Wenn das Gateway antwortet. Dann verwendet es eine servergenerierte ID und übernimmt den Clientwert nirgends (§06 «Server generiert request_id»).
4. AK-10.4 **(N)** Gegeben eine Anfrage, die vor dem Policy-Entscheid scheitert (400, 401, 413). Wenn das Gateway antwortet. Dann fehlt `X-Privacy-Decision`; es wird kein Scheinwert wie `allow` gesetzt. **Annahme/ÄV** (API-ABW-06).
5. AK-10.5 Gegeben die Policy-Version im Header. Wenn das zugehörige Audit-Ereignis gelesen wird. Dann stimmen `policy_version` und `request_id` überein.

### ST-API-11 Policy-Sperre und Ausfall der lokalen Prüfung

Als Fachmitarbeitende möchte ich bei einer Sperre eine verständliche Meldung ohne Rohwerte erhalten, damit ich weiss, dass nichts versendet wurde und was ich tun kann.

Quelle: §06 Fehlervertrag (403 POLICY_BLOCKED, 503 PRIVACY_UNAVAILABLE); §03 Fail closed; §02 Schritte 3 bis 5 und 7; PRIV-01, PRIV-02, PRIV-03 · Test: T01, T03, T04 · Grösse M · Stufe S2 (Sperre), S3 (Ausfallpfade) · Abhängig: ST-API-09, PRIV-01, POL-01, AUD-01

1. AK-11.1 **(N)** Gegeben eine Policy, die den Inhalt sperrt. Wenn die Anfrage gesendet wird. Dann 403 `POLICY_BLOCKED` mit der Meldung «Anfrage gemäss Organisationsrichtlinie gesperrt.», `X-Privacy-Decision: block`, kein Provideraufruf.
2. AK-11.2 **(N)** Gegeben der Detektor antwortet nicht innert der Frist oder ist nicht erreichbar. Wenn die Anfrage gesendet wird. Dann 503 `PRIVACY_UNAVAILABLE`, kein Provideraufruf, keine ungeprüfte Weiterleitung.
3. AK-11.3 **(N)** Gegeben Policy oder Auditstart sind nicht verfügbar. Wenn die Anfrage gesendet wird. Dann kein Provideraufruf (T03). **Annahme/ÄV:** 503 `SERVICE_UNAVAILABLE` bei technischem Ausfall (API-ABW-01); §06 nennt dafür keinen eigenen Code (OP-04).
4. AK-11.4 **(N)** Gegeben eine gesperrte Anfrage mit Canary. Wenn die Fehlerantwort gebildet wird. Dann enthält sie weder Treffertext noch Position des Treffers.
5. AK-11.5 Gegeben eine Konfiguration des Gateways. Wenn sie geprüft wird. Dann existiert keine Option, die bei Ausfall der Prüfung durchlässt (§08 «keine Fail-open-Option»).
6. AK-11.6 **(N)** Gegeben der Fake Provider hat geantwortet und die Output-Prüfung sperrt die Antwort oder fällt aus. Wenn das Gateway antwortet. Dann wird kein Teil der Modellantwort ausgeliefert und das Ereignis wird dokumentiert (§03 Fail closed, T04). **ÄV:** 403 `POLICY_BLOCKED` mit `details.stage: output` bzw. 503 `PRIVACY_UNAVAILABLE` (API-ABW-24).

### ST-API-12 Providerfehler sicher abbilden

Als Entwicklerin möchte ich bei Störungen des Anbieters einen festen Gateway-Fehler erhalten, damit keine fremden Fehlertexte oder ungeprüften Inhalte in meine Anwendung gelangen.

Quelle: §06 Fehlervertrag (502, 504); §02 Schritt 7; ROUTE-01, PRIV-03 · Test: **T10**, T04 · Grösse M · Stufe S3 · Abhängig: ST-API-09, ROUTE-01, PRIV-03

1. AK-12.1 **(N)** Gegeben der Fake Provider antwortet nicht innert der Frist. Wenn die Anfrage läuft. Dann 504 `PROVIDER_TIMEOUT`.
2. AK-12.2 **(N)** Gegeben der Fake Provider antwortet mit 429 oder 5xx und einem Fehlertext mit Canary. Wenn das Gateway antwortet. Dann 502 `PROVIDER_ERROR`; der Canary erscheint weder in der Antwort noch in Logs.
3. AK-12.3 **(N)** Gegeben der Fake Provider liefert ungültiges JSON, ein falsches Schema oder einen Toolcall. Wenn das Gateway antwortet. Dann 502 `PROVIDER_ERROR`; kein Teil der Provider-Antwort wird weitergereicht.
4. AK-12.4 **(N)** Gegeben eine zweite freigegebene Route. Wenn die erste Route scheitert. Dann ruft das Gateway die zweite nicht automatisch auf (T10 «keine ungeprüfte Fallback-Route», §02 «kein automatischer Regionswechsel»).
5. AK-12.5 **(N)** Gegeben ein Fehler nach begonnener Übermittlung. Wenn das Gateway reagiert. Dann wiederholt es den Aufruf nicht; eine begrenzte Wiederholung erfolgt nur, wenn die Anfrage eindeutig nicht gesendet wurde.
6. AK-12.6 Gegeben ein 502 oder 504. Wenn das Audit-Ereignis gelesen wird. Dann sind Status und Route festgehalten, ohne Fehlertext des Providers.

### ST-API-13 Auditabschluss vor Antwortfreigabe

Als Compliance-Verantwortliche möchte ich, dass eine Antwort erst nach geschriebenem Auditabschluss herausgeht, damit jede ausgelieferte Antwort ein Metadaten-Ereignis hat.

Quelle: §02 Schritt 8; §04 Audit und Fehler; AUD-01 · Test: T14, T03 · Grösse M · Stufe S3 · Abhängig: AUD-01, ST-API-09

1. AK-13.1 Gegeben eine erfolgreiche Anfrage. Wenn die Antwort beim Client eintrifft. Dann existiert das Abschluss-Ereignis mit derselben `request_id` bereits.
2. AK-13.2 **(N)** Gegeben der Auditabschluss scheitert nach erfolgtem Versand an den Fake Provider. Wenn das Gateway antwortet. Dann wird die Modellantwort nicht ausgeliefert, ein Alarm wird ausgelöst und das Start-Ereignis bleibt bestehen. **Annahme/ÄV:** Status 500 `INTERNAL_ERROR` (API-ABW-01).
3. AK-13.3 **(N)** Gegeben der Auditstart ist nicht schreibbar. Wenn die Anfrage eintrifft. Dann kein Provideraufruf (siehe AK-11.3).
4. AK-13.4 **(N)** Gegeben ein Canary in Anfrage und Antwort. Wenn die Audit-Ereignisse gelesen werden. Dann enthalten sie nur Felder der Allowlist aus §04, keinen Text und keinen Prompt-Hash.

### ST-API-14 Rate-Limit-Antwort mit Retry-After

Als Entwicklerin möchte ich bei überschrittenem Limit erfahren, wann ich es wieder versuchen kann, damit meine Anwendung kontrolliert wartet.

Quelle: §06 Fehlervertrag (429, Retry-After); §01 P08; COST-01 · Test: T11 · Grösse S · Stufe S3 · Abhängig: COST-01, ST-API-03

1. AK-14.1 **(N)** Gegeben ein ausgeschöpftes Limit. Wenn eine weitere Anfrage eintrifft. Dann 429 `RATE_LIMITED` mit Header `Retry-After` und kein Provideraufruf.
2. AK-14.2 **(N)** Gegeben ein ausgeschöpftes Limit von Mandant A. Wenn Mandant B anfragt. Dann ist B nicht betroffen, und die 429-Antwort an A enthält keine Angaben zu anderen Mandanten.
3. AK-14.3 Gegeben `Retry-After`. Wenn der Wert gelesen wird. Dann ist er eine ganze Sekundenzahl. **Annahme** (api-vertrag 6.6).

### ST-API-15 Retry-Verhalten und Doppelabrechnung

Als Entwicklerin möchte ich wissen, wann eine Wiederholung zu doppeltem Versand und doppelten Kosten führen kann, damit ich die Retry-Einstellungen meines Clients bewusst wähle.

Quelle: §06 Fehlervertrag (letzte drei Sätze); API-01, ROUTE-01 · Test: **T10** · Grösse S · Stufe S3 (Dokumentation spätestens S5) · Abhängig: ST-API-12

1. AK-15.1 Gegeben die Entwicklerdokumentation. Wenn sie geprüft wird. Dann steht dort: `POST /v1/chat/completions` ist nicht idempotent; es gibt keinen Antwort-Cache; ein Client-Retry nach Timeout, 502 oder 504 kann einen zweiten Provideraufruf und eine doppelte Abrechnung auslösen.
2. AK-15.2 **(N)** Gegeben zwei identische Anfragen kurz nacheinander. Wenn beide verarbeitet werden. Dann erhält jede eine eigene `request_id` und ein eigenes Audit-Ereignis; es wird keine gespeicherte Antwort wiederverwendet.
3. AK-15.3 **(N)** Gegeben ein Header `Idempotency-Key`. Wenn er gesendet wird. Dann hat er keine Wirkung und es wird nichts dazu gespeichert. **Annahme:** Header ignorieren statt ablehnen (OP-05).
4. AK-15.4 **(ÄV)** Gegeben ein Fehler nach Providerversand. Wenn das Gateway antwortet. Dann zeigen `details.provider_dispatched: true` und `X-Should-Retry: false` an, dass eine Wiederholung doppelt übermitteln kann (API-ABW-02, -09).

### ST-API-16 Modell-Aliasliste

Als Entwicklerin möchte ich die für mich freigegebenen Modell-Aliases abfragen, damit ich in `model` nur zulässige Werte verwende.

Quelle: §06 `GET /v1/models`; §01 P05 («explizit freigegeben»); §04 Rollen (Modell-Allowlist des Servicekontos); API-01, ROUTE-01 · Test: T05, T06, T07 · Grösse S · Stufe S1 (Gerüst mit festem Alias), S3 (aus Modellfreigabe) · Abhängig: ST-API-05, ROUTE-01

1. AK-16.1 Gegeben ein Akteur mit zwei freigegebenen Aliases. Wenn `GET /v1/models` aufgerufen wird. Dann enthält die Liste genau diese zwei, zum Beispiel `approved-general`.
2. AK-16.2 **(N)** Gegeben die Antwort. Wenn sie geprüft wird. Dann enthält sie weder die Modell-ID des Anbieters noch Endpunkt-URL, Host, Region als Adresse oder ein Secret.
3. AK-16.3 **(N)** Gegeben ein Alias, der nur für Mandant B freigegeben ist. Wenn ein Akteur von Mandant A die Liste abruft. Dann fehlt der Alias.
4. AK-16.4 **(N)** Gegeben kein oder ein ungültiges Token. Wenn die Liste abgerufen wird. Dann 401 `UNAUTHENTICATED`.
5. AK-16.5 Gegeben ein Akteur ohne freigegebene Aliases. Wenn die Liste abgerufen wird. Dann 200 mit leerer Liste. **Annahme**, in §06 nicht geregelt.
6. AK-16.6 **(N)** Gegeben ein Alias, der im Mandanten freigegeben, aber nicht in der Modell-Allowlist des aufrufenden Servicekontos ist (§04 Rollen). Wenn dieses Servicekonto die Liste abruft. Dann fehlt der Alias, und eine Chat-Anfrage mit diesem Alias wird wie in AK-09.6 abgelehnt.

### ST-API-17 Privacy-Vorschau ohne Provideraufruf

Als Policy-Verantwortliche möchte ich mit einem synthetischen Testtext sehen, wie die Policy entscheidet, damit ich eine Regel prüfen kann, ohne dass Text an einen Anbieter geht.

Quelle: §06 `POST /api/v1/privacy/preview`; §01 P10 (Dry-run); API-01, PRIV-01 · Test: T01, T03, T08 · Grösse L · Stufe S2 · Abhängig: ST-API-05, ST-API-06, PRIV-01, POL-01, PRIV-02

1. AK-17.1 Gegeben der Text «Bitte an demo@example.test senden» und eine pseudonymisierende Policy. Wenn die Vorschau aufgerufen wird. Dann 200 mit `decision`, `category_counts` und `transformed_text`; der transformierte Text enthält die Adresse nicht mehr.
2. AK-17.2 **(N)** Gegeben ein beliebiger Vorschau-Aufruf. Wenn er abgeschlossen ist. Dann verzeichnet der Fake Provider keinen Aufruf.
3. AK-17.3 **(N)** Gegeben ein Text, den die Policy sperrt. Wenn die Vorschau aufgerufen wird. Dann fehlt `transformed_text`; die Antwort enthält keine Treffer-Rohwerte und keine Positionen. **ÄV:** Status 200 mit `decision: block` (API-ABW-16).
4. AK-17.4 **(N)** Gegeben ein Vorschau-Aufruf mit Canary. Wenn Datenbank, Cache und Logs geprüft werden. Dann ist der Canary nirgends gespeichert; die Antwort trägt `Cache-Control: no-store`.
5. AK-17.5 **(N)** Gegeben der Detektor ist nicht verfügbar. Wenn die Vorschau aufgerufen wird. Dann 503 `PRIVACY_UNAVAILABLE`; es wird kein Ergebnis «ungeprüft erlaubt» geliefert.
6. AK-17.6 Gegeben derselbe Text, dieselbe Route und unveränderte Policy- und Modellversion. Wenn er über Vorschau und über den Chat-Endpunkt läuft. Dann stimmen Entscheid und Policy-Version überein (gleicher Prüfpfad). **ÄV:** `model` ist Pflichtfeld der Vorschau, damit die Policy der Route gilt (API-ABW-16).
7. AK-17.7 **(N)** Gegeben Body-Regeln aus ST-API-04, -06, -07. Wenn die Vorschau aufgerufen wird. Dann gelten dieselben Ablehnungen (64 KiB, unbekannte Felder, doppelte Schlüssel).

### ST-API-18 Vorschau gegen Missbrauch absichern

Als Sicherheitsverantwortliche möchte ich die Vorschau auf berechtigte Akteure und begrenzte Mengen einschränken, damit sie nicht zum Ausprobieren von Umgehungen dient.

Quelle: §06 Preview («Rate-limited, separater Scope, kein allgemeines Detektions-Orakel für Unberechtigte»); COST-01, AUD-01 · Test: T06, T11 · Grösse M · Stufe S2 (Scope), S3 (Limit, Audit) · Abhängig: ST-API-17, COST-01, AUD-01

1. AK-18.1 **(N)** Gegeben ein Token, das nur den Chat-Endpunkt nutzen darf. Wenn die Vorschau aufgerufen wird. Dann 403 `FORBIDDEN`. **(ÄV)** Scope-Name `privacy:preview`.
2. AK-18.2 **(N)** Gegeben das Vorschau-Limit ist ausgeschöpft. Wenn ein weiterer Aufruf eintrifft. Dann 429 `RATE_LIMITED` mit `Retry-After`; das Limit ist vom Chat-Limit getrennt.
3. AK-18.3 **(N)** Gegeben eine Vorschau-Antwort. Wenn sie geprüft wird. Dann enthält sie keine Konfidenzwerte, Schwellen, Regel-IDs oder Offsets.
4. AK-18.4 Gegeben ein Vorschau-Aufruf. Wenn er abgeschlossen ist. Dann existiert ein Audit-Ereignis mit Entscheid und Kategorienzählung, ohne Text. **Annahme** (api-vertrag 6.8); §06 verlangt nur «keine Persistenz» des Inhalts.

## 5. Fehlerkatalog als Abnahmetabelle (zu AK-03.2)

| Status | Code | Auslösender Testfall | Provideraufruf | Story |
|---|---|---|---|---|
| 400 | `INVALID_REQUEST` | unbekanntes Feld, doppelter Schlüssel, `stream:true`, 31 Nachrichten | nein | ST-API-06, -07, -08 |
| 401 | `UNAUTHENTICATED` | fehlendes oder widerrufenes Token | nein | ST-API-05 |
| 403 | `FORBIDDEN` | fehlender Scope; nicht freigegebener Modellalias (ÄV) | nein | ST-API-05, -09, -18 |
| 403 | `POLICY_BLOCKED` | Policy sperrt den Inhalt | nein | ST-API-11 |
| 404 | `NOT_FOUND` | nicht definierter Pfad; fremde Ressourcen betreffen die Control Plane | nein | ST-API-03 |
| 413 | `PAYLOAD_TOO_LARGE` | Body mit 65'537 Bytes | nein | ST-API-04 |
| 429 | `RATE_LIMITED` | Limit ausgeschöpft, mit `Retry-After` | nein | ST-API-14, -18 |
| 502 | `PROVIDER_ERROR` | Provider liefert Fehler, 429 oder ungültige Antwort | ja oder versucht | ST-API-12 |
| 503 | `PRIVACY_UNAVAILABLE` | Detektor-Timeout oder -Ausfall; Ausfall der Output-Prüfung (ÄV) | nein; ja bei Output-Prüfung | ST-API-11, -17 |
| 504 | `PROVIDER_TIMEOUT` | Provider antwortet nicht innert Frist | ja oder versucht | ST-API-12 |

Für alle Zeilen gilt: keine Rohpayloads, keine Provider-Fehlertexte (AK-03.3, AK-12.2). Bei 502, 504 und jedem Fehler nach Providerversand kann eine Wiederholung durch den Client doppelt abrechnen (ST-API-15).

## 6. Rückverfolgbarkeit Story → Quelle → Test

| Story | Quelle (Master v0.2) | Spec-Ticket | Test |
|---|---|---|---|
| ST-API-01 | §06 Einleitung | API-01 | Vertragstest (API-01 Done) |
| ST-API-02 | §11 Backlog | API-01 | Grundlage T01, T03, T07, T08, T10 |
| ST-API-03 | §06 Fehlervertrag; §04 Audit und Fehler | API-01 | T07, T08, T10 |
| ST-API-04 | §02 Schritt 1; §06 Limits | API-01 | T11, T08 |
| ST-API-05 | §02 Schritt 1; §06 Auth; P01, P02 | IAM-01, API-01 | T06, T05 |
| ST-API-06 | §06 Einleitung; §02 Schritt 2 | API-01 | T07 |
| ST-API-07 | §06 Data Plane; P06; §02 Schritt 2 | API-01 | T07, T13 |
| ST-API-08 | §06 Limits; §02 Schritt 2 | API-01 | T11, T07 |
| ST-API-09 | §06 Data Plane; P06; §02 Schritte 2, 7 | API-01, ROUTE-01 | T01, T04, T08, T07 |
| ST-API-10 | §06 Response-Headers | API-01, POL-01 | T08, T09 |
| ST-API-11 | §06 Fehlervertrag; §03 Fail closed; §02 Schritt 7 | PRIV-01, PRIV-02, PRIV-03 | T01, T03, T04 |
| ST-API-12 | §06 Fehlervertrag; §02 Schritt 7 | ROUTE-01, PRIV-03 | T10, T04 |
| ST-API-13 | §02 Schritt 8; §04 Audit und Fehler | AUD-01 | T14, T03 |
| ST-API-14 | §06 Fehlervertrag; P08 | COST-01 | T11 |
| ST-API-15 | §06 Fehlervertrag | API-01, ROUTE-01 | T10 |
| ST-API-16 | §06 `GET /v1/models`; P05; §04 Rollen | API-01, ROUTE-01 | T05, T06, T07 |
| ST-API-17 | §06 Preview; P10 | API-01, PRIV-01 | T01, T03, T08 |
| ST-API-18 | §06 Preview | COST-01, AUD-01 | T06, T11 |

Nicht einem Test T01 bis T20 zugeordnet sind die Kriterien AK-01.x (Vertragsprüfung) und AK-15.1 (Dokumentation). Sie brauchen eigene Prüfungen in der Teststrategie.

## 7. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Fake Provider gehört laut API-01 hierher, fachlich zum Epic Anbieter-Adapter | a) hier belassen, b) verschieben | a, da S1 ohne ihn keine Negativtests hat; im Adapter-Epic nur referenzieren |
| OP-02 | Zusatzfelder und Zusatzcodes aus `api-vertrag.md` (`details`, 415, 500, 503 `SERVICE_UNAVAILABLE`, `X-Should-Retry`) sind nicht in §06 | a) übernehmen, b) strikt bei §06 bleiben | a nach Freigabe des Vertrags; bis dahin gelten die (ÄV)-Kriterien als vorläufig |
| OP-03 | Verhalten bei fehlendem `max_tokens` ist in §06 nicht geregelt | a) Standardwert serverseitig, b) Pflichtfeld | a, weil gängige Clients das Feld oft weglassen (api-vertrag 6.4, M2) |
| OP-04 | Statuscode bei nicht verfügbarer Policy oder nicht schreibbarem Auditstart | a) 503 mit eigenem Code, b) 503 `PRIVACY_UNAVAILABLE` für alle | a; Entscheid mit Fehlervertrag in OP-02 |
| OP-05 | Umgang mit `Idempotency-Key` | a) ignorieren, b) mit 400 ablehnen | a; b wäre strenger, bricht aber Clients, die den Header immer senden |
| OP-06 | Dry-run (P10) und Preview (§06): dasselbe oder zwei Funktionen (Anforderungskatalog FR-044 nennt die Lücke) | a) Preview erfüllt P10, b) eigener Dry-run mit Policy-Vergleich | a für den MVP; Policy-Vergleich und CSV-Export gehören in die Verwaltungs-Epics |
| OP-07 | Systemnachrichten: Ablehnung gemäss §06 erschwert bestehende Integrationen (api-vertrag 6.4) | a) bei §06 bleiben, b) als geprüften Text zulassen | a für den MVP; b nur als Produktentscheid des Auftraggebers |
| OP-08 | Schätzungen sind vorläufig | Neuschätzung nach den Architekturentscheiden | vor Sprintplanung S1 gemeinsam schätzen |
| OP-09 | Rate-Limits im Demo-Schnitt D1 nicht ausdrücklich genannt | a) einfaches Limit je Schlüssel schon in D1, b) erst mit COST-01 | a für die Vorschau (§06 «Rate-limited»), sonst b |
| OP-10 | Providerantwort mit `finish_reason` ungleich `stop`, leerem Inhalt oder mehreren `choices` ist ungeregelt (GAP-RA-32) | a) als ungültige Antwort 502, b) durchreichen mit `finish_reason` | Entscheid im Vertragsreview; bis dahin keine Annahme in AK-09.1 über `finish_reason` |
