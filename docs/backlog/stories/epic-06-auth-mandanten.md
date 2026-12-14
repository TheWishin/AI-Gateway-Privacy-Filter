# User Stories Epic 06: Authentisierung und Mandanten

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P01 und P02, §02 Request Lifecycle Schritt 1, §04 «Auth-Angriff», «Rollen und Rechte», «Auth und Schlüssel», §05 Tenant Enforcement, §06 Control Plane (`me`, `service-accounts`, `keys`), §07 User Journey 1, §10 T05/T06/T12, §11 Spec-Tickets IAM-01 und DB-01

## 1. Zweck und Abgrenzung

Rohmaterial für den priorisierten Backlog. Das Epic deckt Anmeldung (OIDC, Session, MFA), Servicekonten mit API-Schlüsseln und die serverseitige Mandantentrennung bis in die Datenbank ab. Die Spezifikation wird nicht wiederholt. Fachliche Grundlage sind `docs/adr/ADR-002-identitaetsprovider.md` (Regeln SEC-IDP-nn), `docs/adr/ADR-005-rls-db-rollen.md`, `docs/architecture/datenmodell-und-mandantentrennung.md` (Testfälle T05-nn) und `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (Regeln MK-nn).

| Nicht in diesem Epic | Zuständiges Epic / Ticket |
|---|---|
| Authentisierung am Rand der Datenebene (Statuscodes, Fehlerhülle) | Gateway-API, ST-API-05 (API-01) |
| Vier-Augen-Freigabe von Policies, Policy-Versionen | Policy (POL-01) |
| Provider-Secrets, Modellrouten anlegen | Anbieter-Adapter (ROUTE-01) |
| Auditmodell, Retention-Job als Fachfunktion | Audit und Nutzung (AUD-01) |
| Bildschirme Anmeldung, API-Schlüssel, Organisation | Verwaltungsoberfläche (UI-01) |

## 2. Konventionen

1. Story-ID `ST-IAM-nn`, Abnahmekriterium `AK-nn.m`. IDs bleiben stabil; gestrichene IDs werden nicht neu vergeben.
2. Kriterien im Format Gegeben / Wenn / Dann. **(N)** kennzeichnet einen Negativ- oder Fail-closed-Fall, **(X)** ein negatives Cross-Tenant-Kriterium.
3. Schätzung als T-Shirt-Grösse. **Annahme** (Master §11 «Aufwände nach Discovery schätzen»): XS bis 0.5 Personentage, S bis 2, M bis 5, L bis 10, XL bis 15. Keine Story ist grösser als XL.
4. Stufe = Roadmap-Stufe S0 bis S7 gemäss Master §11. S1 trägt das Gate «Cross-Tenant/Auth Tests grün».
5. Mandanten A und B sind synthetisch. Personen heissen «Demo Person» oder `owner@a.example.test`. Schlüssel erscheinen nur als Format `gwk_<präfix>_…` oder als `<gateway-token>`.
6. **(ÄV)** markiert Kriterien, die auf Vorschlägen aus `api-vertrag.md` beruhen und nicht in Master §06 stehen: `PUT /api/v1/me/tenant` (API-ABW-11), Listen-Endpunkte für Servicekonten und Schlüssel (API-ABW-12), Scopes der Datenebene (API-ABW-04), Verwaltungs-Scopes nur per Session (API-ABW-05), Schlüsselformat mit Pflichtablauf (API-ABW-21), Rolle `policy_approver` (API-ABW-23), Zusatzcode 503 `SERVICE_UNAVAILABLE` (API-ABW-01). Sie gelten als **Änderungsvorschlag**, bis der Vertrag freigegeben ist.

## 3. Übersicht

| ID | Titel | Grösse | Stufe | D1 | Abhängig von |
|---|---|---|---|---|---|
| ST-IAM-01 | OIDC-Login mit Code und PKCE im Gateway | L | S1 | nein | ADR-002, SEC-01 |
| ST-IAM-02 | ID-Token-Validierung | M | S1 | nein | ST-IAM-01 |
| ST-IAM-03 | Session ohne Tokens im Browser, CSRF-Schutz | M | S1 | ja (Demo-Admin) | ST-IAM-01 |
| ST-IAM-04 | MFA und frische Anmeldung für Admin-Rollen | M | S1 | nein | ST-IAM-02, ST-IAM-20 |
| ST-IAM-05 | Organisationsauswahl bei mehreren Mandanten | M | S1 | nein | ST-IAM-03, ST-IAM-14 |
| ST-IAM-06 | Eigene Mitgliedschaften abfragen (`GET /api/v1/me`) | S | S1 | ja, ein Mandant | ST-IAM-14 |
| ST-IAM-07 | Servicekonto mit Scopes anlegen | M | S1 | offen | ST-IAM-04, ST-IAM-20 |
| ST-IAM-08 | API-Schlüssel erstellen, einmalige Anzeige | M | S1 | ja | ST-IAM-07, ADR-007 |
| ST-IAM-09 | API-Schlüssel bei jeder Anfrage prüfen | S | S1 | ja | ST-IAM-08, DB-01 |
| ST-IAM-10 | API-Schlüssel rotieren | M | S1 (Ablauf), S5 (Pepper) | nein | ST-IAM-08, ST-IAM-11 |
| ST-IAM-11 | API-Schlüssel sofort widerrufen | S | S1 | ja | ST-IAM-09 |
| ST-IAM-12 | Scopes für Servicekonten durchsetzen | S | S1 | offen | ST-IAM-07, ST-IAM-09 |
| ST-IAM-13 | Modell-Allowlist je Servicekonto | M | S3 | nein | ST-IAM-07, ROUTE-01 |
| ST-IAM-14 | Mandant nur aus verifizierter Identität | M | S1 | ja, ein Mandant | IAM-01, DB-01 |
| ST-IAM-15 | Fehlender Kontext ergibt keinen Zugriff | M | S1 | ja | ST-IAM-14, ST-IAM-16 |
| ST-IAM-16 | RLS mit FORCE und eingeschränkten DB-Rollen | L | S1 | nein (SQLite) | DB-01, ADR-005 |
| ST-IAM-17 | 404 für fremde Ressourcen auf jeder Route | M | S1, je Route fortlaufend | nein | ST-IAM-14, ST-IAM-16 |
| ST-IAM-18 | Verbindungspool ohne Restkontext | M | S1 | nein | ST-IAM-16 |
| ST-IAM-19 | Hintergrundjobs mit Kontext je Mandant | M | S3 | nein | ST-IAM-16, AUD-01 |
| ST-IAM-20 | Rollenmodell ohne Wildcard-Rolle | L | S1 (Backend), S4 (UI) | nein | IAM-01, DB-01 |
| ST-IAM-21 | Mitglieder einladen und entfernen | M | S4 | nein | ST-IAM-20, ST-IAM-04 |
| ST-IAM-22 | Plattformbetrieb ohne Kundendatenzugriff | S | S1 | nein | ST-IAM-16, ST-IAM-20 |
| ST-IAM-23 | Supportzugriff befristet mit Kundenfreigabe | L | S6–7 (Entscheid offen) | nein | ST-IAM-20, AUD-01 |
| ST-IAM-24 | Demo-Anmeldung befristen und entfernen | XS | S0 (D1), Pilot-Gate | ja | ADR-002 OP 6 |

Spalte D1: Demo-Schnitt D1 (Charter §13) mit lokalem Demo-Administrator, Gateway-Schlüsseln mit Präfix, HMAC und Pepper, einem Mandanten und SQLite. **Annahme:** D1 nennt Scopes nicht; ST-IAM-07 und -12 bleiben für D1 offen (OP-06). Cross-Tenant-Kriterien (X) sind erst mit mehreren Mandanten prüfbar.

## 4. Stories Authentisierung

### ST-IAM-01 OIDC-Login mit Code und PKCE im Gateway

Als Member möchte ich mich über den Identitätsanbieter meiner Organisation anmelden, damit das Gateway keine eigenen Passwörter verwaltet.\
Quelle: P01; §02 Stack «keine selbst entwickelte Passwortauthentisierung»; §04 «OIDC Code + PKCE»; §07 Journey 1; IAM-01; SEC-IDP-01 bis -05 · Test: T06 · Grösse L · Stufe S1 · Abhängig: ADR-002, SEC-01

1. AK-01.1 Gegeben ein Test-IdP mit registriertem Client. Wenn eine Person den Login startet. Dann leitet das Gateway mit `response_type=code`, PKCE `S256`, einmaligem `state` und `nonce` weiter, und nach dem Callback entsteht eine Gateway-Session.
2. AK-01.2 **(N)** Gegeben ein Callback mit fremdem oder bereits verwendetem `state`. Wenn er eintrifft. Dann keine Session, Fehlerseite ohne Rohwerte, kein Token in Logs.
3. AK-01.3 **(N)** Gegeben eine Anfrage mit Implicit- oder Password-Grant-Parametern. Wenn sie am Gateway eintrifft. Dann wird sie abgelehnt; es gibt keinen Passwortpfad im Kundenpfad.
4. AK-01.4 **(N)** Gegeben der IdP ist nicht erreichbar. Wenn der Login startet. Dann verständliche Fehlerseite, kein Rückgriff auf lokale Anmeldung (SEC-IDP-50).

### ST-IAM-02 ID-Token-Validierung

Als Security Engineer möchte ich, dass jedes ID-Token vollständig geprüft wird, damit gefälschte oder abgelaufene Tokens keine Session erzeugen.\
Quelle: §04 «OIDC issuer/audience/signature/expiry validieren»; IAM-01; SEC-IDP-10 bis -14 · Test: T06 · Grösse M · Stufe S1 · Abhängig: ST-IAM-01

1. AK-02.1 Gegeben ein korrekt signiertes Token mit passendem `iss`, `aud`, `nonce` und gültigem `exp`. Wenn der Callback es prüft. Dann wird die Identität als Paar (`iss`, `sub`) aufgelöst.
2. AK-02.2 **(N)** Gegeben je ein Token mit falschem `iss`, falschem `aud`, abgelaufenem `exp` (über 60 s Toleranz), ungültiger Signatur, `alg: none` oder HMAC-Algorithmus. Wenn der Callback es prüft. Dann keine Session und je Fall ein eigener Testfall in der Token-Matrix.
3. AK-02.3 **(N)** Gegeben ein Access-Token des IdP. Wenn es als Bearer an `/v1/*` oder `/api/v1/*` gesendet wird. Dann 401 `UNAUTHENTICATED` und kein Provideraufruf.
4. AK-02.4 **(N)** Gegeben ein erfolgreicher Callback. Wenn er abgeschlossen ist. Dann sind ID-, Access- und Refresh-Token verworfen; ein Canary-Claim findet sich weder in DB noch Logs.

### ST-IAM-03 Session ohne Tokens im Browser, CSRF-Schutz

Als Datenschutzverantwortliche möchte ich, dass der Browser nur eine opake Session-Kennung hält, damit ein Skriptfehler keine Tokens preisgibt.\
Quelle: §04 «keine Tokens im localStorage», «session CSRF-Schutz, sichere Cookies»; §07 UX Acceptance; SEC-IDP-40 bis -43 · Test: T06, T08 (browser storage) · Grösse M · Stufe S1 · Abhängig: ST-IAM-01

1. AK-03.1 Gegeben eine angemeldete Person. Wenn der Browser-Speicher geprüft wird. Dann enthalten `localStorage`, `sessionStorage`, IndexedDB und URL keine Tokens; das Cookie ist `__Host-`, `Secure`, `HttpOnly`, `SameSite`.
2. AK-03.2 **(N)** Gegeben eine zustandsändernde Anfrage ohne gültiges CSRF-Token oder mit fremdem `Origin`. Wenn sie eintrifft. Dann 403 `FORBIDDEN` und keine Änderung.
3. AK-03.3 **(N)** Gegeben eine Anfrage mit Bearer-Header und Session-Cookie zugleich. Wenn sie eintrifft. Dann 401 (MK-06).
4. AK-03.4 Gegeben Login oder Mandantenwechsel. Wenn er erfolgt. Dann wird die Session-Kennung erneuert; der alte Wert ergibt 401.

### ST-IAM-04 MFA und frische Anmeldung für Admin-Rollen

Als Tenant owner möchte ich, dass Verwaltungsrechte nur mit zweitem Faktor wirken, damit ein entwendetes Passwort keine Policy oder Schlüssel ändern kann.\
Quelle: §04 «MFA für Admins»; §09 TOM «MFA»; SEC-044; SEC-IDP-30 bis -32 · Test: T06 (Rollenmatrix) · Grösse M · Stufe S1 · Abhängig: ST-IAM-02, ST-IAM-20

1. AK-04.1 Gegeben eine Session mit zugelassenem `acr`/`amr`-Nachweis und Rolle Policy admin. Wenn sie `POST /api/v1/policies` aufruft. Dann ist der Aufruf erlaubt.
2. AK-04.2 **(N)** Gegeben dieselbe Rolle ohne MFA-Nachweis. Wenn sie eine Verwaltungsroute aufruft. Dann 403 mit Hinweis auf erneute Anmeldung, nie stilles Herabstufen.
3. AK-04.3 **(N)** Gegeben eine Session mit `auth_time` älter als die konfigurierte Frist (Vorschlag 15 min). Wenn sie Schlüssel erstellt oder eine Policy aktiviert. Dann wird eine frische Anmeldung verlangt.
4. AK-04.4 Gegeben eine Session ohne Admin-Rolle (Member). Wenn sie den Webchat nutzt. Dann wird kein MFA-Nachweis verlangt. **Annahme:** §04 verlangt MFA nur für Admins.

### ST-IAM-05 Organisationsauswahl bei mehreren Mandanten

Als Person mit Mitgliedschaft in zwei Organisationen möchte ich nach dem Login ausdrücklich eine Organisation wählen, damit ich nie unbemerkt im falschen Mandanten arbeite.\
Quelle: §06 «bei mehreren Tenants nur explizite Auswahl mit serverseitiger Prüfung»; §07 Journey 1; MK-20 bis MK-26 · Test: T05 · Grösse M · Stufe S1 · Abhängig: ST-IAM-03, ST-IAM-14

1. AK-05.1 Gegeben eine Session mit Mitgliedschaften in A und B ohne Auswahl. Wenn sie eine Mandantenroute aufruft. Dann 403 `FORBIDDEN` mit Grund «Auswahl erforderlich».
2. AK-05.2 **(ÄV)** Gegeben dieselbe Session. Wenn sie über `PUT /api/v1/me/tenant` Mandant A wählt. Dann prüft der Server die aktive Mitgliedschaft, bindet A, erneuert die Session und auditiert `session.tenant_selected` in A.
3. AK-05.3 **(N)(X)** Gegeben eine Session ohne Mitgliedschaft in B. Wenn sie B wählt. Dann 404 `NOT_FOUND`, gleich für «nicht Mitglied», «gesperrt», «unbekannt»; die bisherige Bindung bleibt.
4. AK-05.4 **(N)** Gegeben ein API-Schlüssel. Wenn er die Auswahlroute aufruft. Dann 403; ein Servicekonto gehört genau einem Mandanten.

### ST-IAM-06 Eigene Mitgliedschaften abfragen

Als Member möchte ich meine Mitgliedschaften und Berechtigungen sehen, damit die Oberfläche nur erlaubte Aktionen anbietet.\
Quelle: §06 `GET /api/v1/me`; §07 Navigation «rollenabhängig»; MK-25 · Test: T05 · Grösse S · Stufe S1 · Abhängig: ST-IAM-14

1. AK-06.1 Gegeben eine Session mit gewähltem Mandanten A. Wenn sie `GET /api/v1/me` aufruft. Dann enthält die Antwort die eigenen Mitgliedschaften, die aktive Organisation und die wirksamen Berechtigungen.
2. AK-06.2 **(N)(X)** Gegeben Mandant B ohne eigene Mitgliedschaft. Wenn die Antwort geprüft wird. Dann enthält sie keine Kennung, keinen Namen und keine Anzahl zu B.
3. AK-06.3 **(N)** Gegeben die Oberfläche blendet eine Aktion aus. Wenn die zugehörige Route direkt aufgerufen wird. Dann erzwingt das Backend 403 (§07 «Backend erzwingt Rechte»).

### ST-IAM-07 Servicekonto mit Scopes anlegen

Als Tenant owner möchte ich für eine interne Anwendung ein Servicekonto mit minimalen Scopes anlegen, damit die Anwendung nur das darf, was sie braucht.\
Quelle: P01 «API-Keys für Servicekonten, Scopes»; §04 Rollen «Service account: API-Scopes und Modell-Allowlist»; §05 `service_accounts`; §06 `POST /api/v1/service-accounts` (`service:manage`) · Test: T06 · Grösse M · Stufe S1 · Abhängig: ST-IAM-04, ST-IAM-20

1. AK-07.1 Gegeben eine MFA-Session mit `service:manage`. Wenn sie ein Servicekonto mit Scopes `chat:invoke` und `models:read` anlegt. Dann entsteht es im eigenen Mandanten, und `service_account.created` wird auditiert.
2. AK-07.2 **(N)(ÄV)** Gegeben eine Anfrage mit Verwaltungs-Scope (`policy:*`, `keys:manage`, `service:manage`, `provider:manage`) oder `*`. Wenn das Servicekonto angelegt wird. Dann 400; Servicekonten erhalten höchstens die Scopes aus API-ABW-05.
3. AK-07.3 **(N)** Gegeben ein Body mit Feld `tenant_id`. Wenn er gesendet wird. Dann 400 `INVALID_REQUEST` (unbekanntes Feld).

### ST-IAM-08 API-Schlüssel erstellen, einmalige Anzeige

Als Entwicklerin möchte ich einen Schlüssel für mein Servicekonto erhalten, damit meine Anwendung die Text-API aufrufen kann, ohne dass das Gateway den Klartext speichert.\
Quelle: §04 «API-Key zufällig mit mindestens 256 Bit, einmal anzeigen, nur Präfix und HMAC-Digest mit Pepper»; §06 `POST /api/v1/service-accounts/{id}/keys` (`keys:manage`); §07 API Keys; SEC-069 bis -071 · Test: T06 · Grösse M · Stufe S1 · Abhängig: ST-IAM-07, ADR-007

1. AK-08.1 Gegeben eine MFA-Session mit `keys:manage`. Wenn sie einen Schlüssel erstellt. Dann enthält nur diese eine Antwort den Klartext; er stammt aus mindestens 32 Zufallsbytes eines kryptografischen Generators.
2. AK-08.2 **(N)** Gegeben ein erstellter Schlüssel. Wenn Datenbank, Logs und alle Lese-Routen geprüft werden. Dann finden sich nur `prefix`, HMAC-Digest und Pepper-Version; der Pepper liegt nicht in der DB, der Klartext ist nirgends abrufbar.
3. AK-08.3 **(N)(ÄV)** Gegeben eine Anfrage ohne Ablaufdatum oder mit mehr als 365 Tagen. Wenn der Schlüssel erstellt wird. Dann Standardablauf bzw. 400 (API-ABW-21).
4. AK-08.4 **(N)(X)** Gegeben die ID eines Servicekontos von B. Wenn eine Session in A dafür einen Schlüssel erstellt. Dann 404 `NOT_FOUND`.

### ST-IAM-09 API-Schlüssel bei jeder Anfrage prüfen

Als Security Engineer möchte ich, dass jeder Schlüssel bei jeder Anfrage konstantzeitlich gegen den Digest geprüft wird, damit Widerruf und Ablauf sofort wirken.\
Quelle: §04 «konstantzeitlicher Vergleich»; §06 Auth; SEC-072; MK-11 · Test: T06 · Grösse S · Stufe S1 · Abhängig: ST-IAM-08, DB-01

1. AK-09.1 Gegeben ein gültiger Schlüssel. Wenn er `POST /v1/chat/completions` aufruft. Dann wird der Kandidat über das Präfix gefunden, der HMAC konstantzeitlich verglichen und erst danach gilt `tenant_id` als verifiziert.
2. AK-09.2 **(N)** Gegeben ein unbekanntes Präfix, ein falscher Restteil oder ein abgelaufener Schlüssel. Wenn er verwendet wird. Dann 401 `UNAUTHENTICATED`, gleicher Text, kein Provideraufruf.
3. AK-09.3 **(N)** Gegeben die Auth-Datenbank ist nicht erreichbar. Wenn ein Schlüssel geprüft wird. Dann Abbruch ohne Detail (**ÄV:** 503 `SERVICE_UNAVAILABLE`), kein zwischengespeicherter Erfolg.

### ST-IAM-10 API-Schlüssel rotieren

Als Tenant owner möchte ich einen Schlüssel ersetzen, ohne meine Anwendung zu unterbrechen, damit regelmässige Rotation praktikabel ist.\
Quelle: P01 «Rotation»; §04 «Rotation»; §04 Secret Exposure «Rotationstest»; FR-009; GAP-RA-29 · Test: T12 (key rotation), T06 · Grösse M · Stufe S1 (Schlüssel), S5 (Pepper-Rotation mit OPS-01) · Abhängig: ST-IAM-08, ST-IAM-11

1. AK-10.1 Gegeben ein aktiver Schlüssel K1. Wenn ein zweiter Schlüssel K2 für dasselbe Servicekonto erstellt wird. Dann funktionieren beide, bis K1 widerrufen wird oder abläuft. **Annahme:** Rotation als «neu erstellen plus widerrufen»; §06 nennt keinen eigenen Rotations-Endpunkt.
2. AK-10.2 **(N)** Gegeben K1 ist nach der Rotation widerrufen. Wenn K1 verwendet wird. Dann 401.
3. AK-10.3 **(N)** Gegeben eine neue Pepper-Version ist aktiv. Wenn ein Schlüssel mit alter Pepper-Version geprüft wird. Dann gelingt die Prüfung bis zu seinem Ablauf; eine vernichtete Pepper-Version führt zu 401, nie zu einem Vergleich ohne Pepper.

### ST-IAM-11 API-Schlüssel sofort widerrufen

Als Tenant owner möchte ich einen kompromittierten Schlüssel sofort sperren, damit keine weitere Anfrage damit möglich ist.\
Quelle: §04 «sofortiger Widerruf»; §04 Incident Response «Schlüssel widerrufen»; §06 `DELETE /api/v1/keys/{id}`; FR-010 · Test: T06 (revoked key) · Grösse S · Stufe S1 · Abhängig: ST-IAM-09

1. AK-11.1 Gegeben ein aktiver Schlüssel. Wenn eine MFA-Session mit `keys:manage` ihn widerruft. Dann ergibt die nächste Anfrage damit 401, und `api_key.revoked` wird auditiert.
2. AK-11.2 **(N)(X)** Gegeben die ID eines Schlüssels von B. Wenn eine Session in A `DELETE /api/v1/keys/{id}` aufruft. Dann 404 und der Schlüssel von B bleibt gültig.

### ST-IAM-12 Scopes für Servicekonten durchsetzen

Als Security Engineer möchte ich, dass ein Schlüssel nur Routen seiner Scopes erreicht, damit ein entwendeter Schlüssel begrenzten Schaden anrichtet.\
Quelle: P01 «Scopes»; §05 «RLS ersetzt keine Scopes»; §06 Control-Plane-Scopes; FR-008 · Test: T06 (falscher Scope) · Grösse S · Stufe S1 · Abhängig: ST-IAM-07, ST-IAM-09

1. AK-12.1 **(N)** Gegeben ein Schlüssel ohne `chat:invoke`. Wenn er `POST /v1/chat/completions` aufruft. Dann 403 `FORBIDDEN`, `authz.denied` im Audit und kein Provideraufruf.
2. AK-12.2 **(N)(ÄV)** Gegeben ein Schlüssel. Wenn er `POST /api/v1/policies`, `POST /api/v1/service-accounts` oder `DELETE /api/v1/keys/{id}` aufruft. Dann 403, weil Verwaltungs-Scopes nur per Session gelten.
3. AK-12.3 Gegeben eine Testmatrix Route × Scope. Wenn die CI läuft. Dann ist jede Route mit mindestens einem fehlenden Scope negativ getestet.

### ST-IAM-13 Modell-Allowlist je Servicekonto

Als Tenant owner möchte ich festlegen, welche Modellaliase ein Servicekonto nutzen darf, damit eine Anwendung nicht auf eine nicht freigegebene Route ausweicht.\
Quelle: §04 Rollen «Service account: API-Scopes und Modell-Allowlist»; §06 `GET /v1/models` «nur für Actor freigegebene Aliases»; ROUTE-01 · Test: T06, T07 (unapproved model) · Grösse M · Stufe S3 · Abhängig: ST-IAM-07, ROUTE-01

1. AK-13.1 Gegeben ein Servicekonto mit Allowlist `approved-general`. Wenn es `GET /v1/models` aufruft. Dann erscheint nur dieser Alias.
2. AK-13.2 **(N)** Gegeben ein freigegebener Alias ausserhalb der Allowlist. Wenn das Servicekonto ihn in `POST /v1/chat/completions` nutzt. Dann 403, ununterscheidbar von «unbekannt» (API-ABW-14), kein Provideraufruf.
3. AK-13.3 **(N)** Gegeben eine leere Allowlist. Wenn das Servicekonto eine Anfrage stellt. Dann kein Modell erlaubt (deny by default). **Annahme:** §05 hat kein Feld für die Allowlist; Speicherort legt DB-01 fest (OP-04).

## 5. Stories Mandantentrennung

### ST-IAM-14 Mandant nur aus verifizierter Identität

Als Sicherheitsverantwortliche des Kunden möchte ich, dass der Mandant ausschliesslich aus Schlüssel oder Mitgliedschaft folgt, damit niemand per Header in einen fremden Mandanten wechselt.\
Quelle: P02; §02 Schritt 1; §05 «aus verifizierter Identität, nie Clientwert»; §06 «Tenant aus validierter Membership/Serviceidentität»; FR-011, FR-013, SEC-010; MK-01 bis -05 · Test: T05 · Grösse M · Stufe S1 · Abhängig: IAM-01, DB-01

1. AK-14.1 Gegeben ein Schlüssel von A. Wenn er eine Anfrage stellt. Dann ist der wirksame Kontext A, gelesen aus `api_keys.tenant_id` nach erfolgreichem Digest-Vergleich.
2. AK-14.2 **(N)(X)** Gegeben ein Schlüssel von A und Header `X-Tenant-Id` mit der ID von B. Wenn die Anfrage verarbeitet wird. Dann bleibt der Kontext A; der Header wird weder ausgewertet noch protokolliert.
3. AK-14.3 **(N)(X)** Gegeben ein ID-Token mit Organisations- oder Gruppen-Claim, der B nennt. Wenn sich eine Person ohne Mitgliedschaft in B anmeldet. Dann entsteht kein Kontext B (MK-05).
4. AK-14.4 **(N)** Gegeben `tenant_id` als Query-Parameter oder Body-Feld (ausser Auswahlroute). Wenn die Anfrage eintrifft. Dann 400 `INVALID_REQUEST`.

### ST-IAM-15 Fehlender Kontext ergibt keinen Zugriff

Als Datenbank-Architekt möchte ich, dass ohne Mandantenkontext weder App noch Datenbank Daten liefern, damit ein Programmierfehler nicht zu einem Datenleck wird.\
Quelle: §05 «Fehlender Kontext → kein Zugriff»; MK-08, MK-09, MK-12 · Test: T05 (T05-01, T05-02, T05-10) · Grösse M · Stufe S1 · Abhängig: ST-IAM-14, ST-IAM-16

1. AK-15.1 **(N)** Gegeben eine Transaktion ohne gesetzten Kontext. Wenn sie eine Mandantentabelle liest oder schreibt. Dann 0 Zeilen bzw. RLS-Fehler.
2. AK-15.2 **(N)** Gegeben App-Code, der `tenant_tx()` ohne `TenantContext` aufruft. Wenn er läuft. Dann Programmfehler mit 500 ohne Detail und Alarm, nie eine leere Erfolgsantwort.
3. AK-15.3 **(N)** Gegeben eine Session ohne gewählten Mandanten. Wenn sie eine Mandantenroute aufruft. Dann 403, kein DB-Zugriff auf Mandantendaten.

### ST-IAM-16 RLS mit FORCE und eingeschränkten DB-Rollen

Als Security Engineer möchte ich, dass PostgreSQL die Mandantengrenze unabhängig von der App erzwingt, damit ein Fehler in einer Abfrage keine fremden Zeilen liefert.\
Quelle: §05 Tenant Enforcement «RLS ENABLE und FORCE; App-DB-Rollen weder Owner noch BYPASSRLS; Migration über getrennte Rolle; zusammengesetzte FKs»; §04 Tenant Escape; DB-01; ADR-005 · Test: T05 (T05-03 bis -07, -14 bis -18, -36, -37) · Grösse L · Stufe S1 · Abhängig: DB-01, ADR-005

1. AK-16.1 Gegeben das Schema nach Migration. Wenn der Katalog-Wächter in der CI läuft. Dann hat jede Tabelle in `app` `relrowsecurity` und `relforcerowsecurity`; keine Laufzeitrolle hat SUPERUSER, BYPASSRLS oder Objektbesitz. Sonst Abbruch.
2. AK-16.2 **(N)(X)** Gegeben Kontext A. Wenn eine Abfrage `tenant_id = B` oder eine bekannte ID von B verwendet. Dann 0 Zeilen; INSERT mit `tenant_id = B` scheitert.
3. AK-16.3 **(N)(X)** Gegeben Kontext A. Wenn eine Zeile auf eine Route oder Policy von B verweist. Dann FK-Fehler durch zusammengesetzten Schlüssel (`tenant_id`, `id`).
4. AK-16.4 **(N)** Gegeben die Laufzeitrolle. Wenn sie `SET row_security = off` oder `SET ROLE` versucht. Dann Fehler statt ungefilterter Daten.

### ST-IAM-17 404 für fremde Ressourcen auf jeder Route

Als Auditor eines Mandanten möchte ich, dass fremde Ressourcen-IDs wie nicht existierende behandelt werden, damit niemand die Existenz von Daten anderer Mandanten erkennen kann.\
Quelle: §06 «IDOR-Schutz bei jedem resource_id», Fehlervertrag «404 NOT_FOUND für fremde Ressourcen»; §04 «negative Cross-Tenant-Tests für jede Route»; MK-07 · Test: T05 (T05-33, T05-39) · Grösse M · Stufe S1, danach je neue Route · Abhängig: ST-IAM-14, ST-IAM-16

1. AK-17.1 **(N)(X)** Gegeben jede Route mit `resource_id` (`policies/{id}`, `service-accounts/{id}/keys`, `keys/{id}` und folgende). Wenn eine Identität aus A die ID von B nutzt. Dann 404 `NOT_FOUND`, gleicher Text wie bei unbekannter ID.
2. AK-17.2 **(N)(X)** Gegeben eine fremde und eine nicht existierende ID. Wenn je 100 Anfragen gemessen werden. Dann ist die Antwortzeit statistisch nicht unterscheidbar. **Annahme:** Messverfahren und Schwelle legt die Teststrategie fest.
3. AK-17.3 **(N)** Gegeben ein RLS- oder Constraint-Fehler der DB. Wenn er auftritt. Dann erreicht kein DB-Fehlertext den Client.
4. AK-17.4 Gegeben eine neue Route mit `resource_id`. Wenn sie gemergt werden soll. Dann muss ein Cross-Tenant-Negativtest existieren (Review-Checkliste).

### ST-IAM-18 Verbindungspool ohne Restkontext

Als Datenbank-Architekt möchte ich, dass eine Verbindung nach der Transaktion keinen Mandantenkontext mehr trägt, damit die nächste Anfrage auf derselben Verbindung keine fremden Daten sieht.\
Quelle: §05 «SET LOCAL bzw. set_config innerhalb jeder Transaktion … Pooling explizit testen»; MK-30 bis -34, MK-41 bis -43 · Test: T05 (Poolwechsel; T05-08, -11, -12, -13) · Grösse M · Stufe S1 · Abhängig: ST-IAM-16

1. AK-18.1 **(N)(X)** Gegeben Poolgrösse 1. Wenn Anfragen von A und B nacheinander dieselbe Verbindung nutzen. Dann sieht jede nur eigene Zeilen.
2. AK-18.2 **(N)(X)** Gegeben parallele Anfragen von A und B mit zufälligen Abbrüchen und Timeouts mitten in der Transaktion. Wenn der Lasttest läuft. Dann nie eine fremde Zeile; unklare Verbindungen werden geschlossen.
3. AK-18.3 **(N)** Gegeben Code mit `set_config(…, false)`, `SET` ohne `LOCAL` oder direktem Pool-Zugriff. Wenn die CI läuft. Dann schlägt die statische Prüfung fehl.

### ST-IAM-19 Hintergrundjobs mit Kontext je Mandant

Als Platform operator möchte ich, dass Retention-, Export- und Löschjobs je Mandant in eigener Transaktion laufen, damit ein Job nie Daten zweier Mandanten vermischt.\
Quelle: §05 «Pooling/Background-Jobs explizit testen», «Retention ohne tenantübergreifenden Datenverlust»; §05 `deletion_jobs`; MK-50 bis -54 · Test: T05 (Jobs, Exporte; T05-27, -32, -34), T12 (tenant deletion) · Grösse M · Stufe S3 · Abhängig: ST-IAM-16, AUD-01

1. AK-19.1 Gegeben die Mandanten A (90 Tage) und B (30 Tage). Wenn der Retention-Job läuft. Dann löscht er je Mandant nur dessen fällige Zeilen.
2. AK-19.2 **(N)(X)** Gegeben ein Fehler bei A. Wenn der Job fortfährt. Dann rollt er A zurück und bearbeitet B in neuer Transaktion mit neuem Kontext; Puffer aus A sind verworfen.
3. AK-19.3 **(N)(X)** Gegeben ein Exportauftrag von A mit manipuliertem Mandantenparameter. Wenn er läuft. Dann enthält der Export keine Zeile von B; der Kontext stammt nur aus der unter RLS gelesenen Jobzeile.
4. AK-19.4 **(N)** Gegeben ein Jobdurchlauf, der bei vorhandenen fälligen Daten 0 Zeilen meldet. Wenn er endet. Dann gilt er als Fehler mit Alarm.

## 6. Stories Rollen und Zugriff

### ST-IAM-20 Rollenmodell ohne Wildcard-Rolle

Als Tenant owner möchte ich feste Rollen mit klaren Rechten vergeben, damit jede Person nur die nötigen Funktionen erhält.\
Quelle: §04 «Rollen und Rechte», «Keine Wildcard-Rolle im Kundenpfad»; §05 `memberships.role`; §07 Navigation; SEC-IDP-21 · Test: T06 (Rollenmatrix) · Grösse L · Stufe S1 (Backend), S4 (UI) · Abhängig: IAM-01, DB-01

1. AK-20.1 Gegeben die Rollenmatrix in Abschnitt 7. Wenn die Testmatrix Rolle × Route läuft. Dann erhält jede Rolle genau die zugeordneten Scopes; alle übrigen Kombinationen ergeben 403.
2. AK-20.2 **(N)** Gegeben eine Konfiguration mit Rolle oder Scope `*`. Wenn sie geladen wird. Dann startet der Dienst nicht bzw. die Zuweisung wird abgelehnt.
3. AK-20.3 **(N)** Gegeben Rollen-Claims des IdP. Wenn sie im Token stehen. Dann begründen sie keine Berechtigung; massgeblich ist allein `memberships`.
4. AK-20.4 **(ÄV)** Gegeben die Vier-Augen-Regel aus §03/§04. Wenn das Rollenmodell umgesetzt wird. Dann trägt eine Mitgliedschaft eine Liste von Rollen inklusive `policy_approver` (API-ABW-23), weil §05 nur ein Feld `role` vorsieht.

### ST-IAM-21 Mitglieder einladen und entfernen

Als Tenant owner möchte ich Personen einladen und wieder entfernen, damit nur aktuelle Mitarbeitende Zugang haben.\
Quelle: §04 «Tenant owner: Mandant, Mitglieder»; §05 Retention «Widerruf von Zugang sofort»; §07 Journey 1 «Einladung»; SEC-IDP-23, -42; GAP-RA-12 · Test: T05, T06 · Grösse M · Stufe S4 · Abhängig: ST-IAM-20, ST-IAM-04

1. AK-21.1 **(ÄV)** Gegeben eine einmalige, kurzlebige Einladung. Wenn eine angemeldete Person sie einlöst. Dann entsteht eine Mitgliedschaft mit der eingeladenen Rolle. §06 nennt keinen Endpunkt dafür (GAP-RA-12).
2. AK-21.2 **(N)** Gegeben eine bereits eingelöste oder abgelaufene Einladung. Wenn sie erneut eingelöst wird. Dann keine Mitgliedschaft und kein Hinweis auf den Mandanten.
3. AK-21.3 **(N)** Gegeben eine entfernte Mitgliedschaft. Wenn die betroffene Session die nächste Anfrage stellt. Dann hat sie keinen Kontext mehr für diesen Mandanten (T05-42).

### ST-IAM-22 Plattformbetrieb ohne Kundendatenzugriff

Als Platform operator möchte ich die Infrastruktur betreiben, ohne standardmässig Mandantendaten lesen zu können, damit Kunden dem Betrieb nicht blind vertrauen müssen.\
Quelle: §04 «Platform operator: Infrastruktur, kein standardmässiger Kundendatenzugriff»; §05 «Migration über getrennte Rolle», «Cross-Tenant Analytics nur aggregiert und autorisiert» · Test: T05 (T05-14, -38) · Grösse S · Stufe S1 · Abhängig: ST-IAM-16, ST-IAM-20

1. AK-22.1 **(N)** Gegeben die Migrations-/Owner-Rolle. Wenn sie Mandantentabellen liest, auch mit gesetztem Kontext. Dann 0 Zeilen.
2. AK-22.2 **(N)** Gegeben eine Platform-operator-Session. Wenn sie eine Mandantenroute (`/api/v1/audit/events`, `/api/v1/policies`) aufruft. Dann 403 bzw. 404 ohne Mandantendaten.

### ST-IAM-23 Supportzugriff befristet mit Kundenfreigabe

Als Tenant owner möchte ich Support nur befristet und nach meiner Freigabe zulassen, damit Supportfälle nachvollziehbar und begrenzt bleiben.\
Quelle: §04 «Supportzugriff zeitlich begrenzt, mit Kundengenehmigung und Audit; keine Rohtexte»; §09 Kundendokumentation «Supportzugriff» · Test: T05, T08 · Grösse L · Stufe S6–7, Entscheid offen (OP-03) · Abhängig: ST-IAM-20, AUD-01

1. AK-23.1 Gegeben eine Freigabe des Tenant owners für 4 Stunden. Wenn Support zugreift. Dann nur Metadaten des Mandanten, jeder Zugriff auditiert. **Annahme:** Dauer ist Beispielwert.
2. AK-23.2 **(N)** Gegeben die Frist ist abgelaufen oder widerrufen. Wenn Support erneut zugreift. Dann 403.
3. AK-23.3 **(N)(X)** Gegeben eine Freigabe in A. Wenn Support Ressourcen von B anfragt. Dann 404.

### ST-IAM-24 Demo-Anmeldung befristen und entfernen

Als Owner LeLu KLG möchte ich im Demo eine einfache Administrator-Anmeldung nutzen, damit die Vorführung ohne IdP läuft und dieser Pfad vor dem Pilot verschwindet.\
Quelle: Charter §13 (D1 Anmeldung); ADR-002 W1, OP 6, IAM-07; Abweichung von §02 «keine selbst entwickelte Passwortauthentisierung» · Test: T06 (Teilmenge), T08 · Grösse XS · Stufe S0 (D1), Entfernung als Pilot-Gate · Abhängig: ADR-002 OP 6

1. AK-24.1 Gegeben D1. Wenn sich der Demo-Administrator mit dem Passwort aus der Konfiguration anmeldet. Dann entsteht eine Session mit HttpOnly-Cookie und CSRF-Schutz wie in ST-IAM-03; die Oberfläche zeigt «Demo».
2. AK-24.2 **(N)** Gegeben kein Passwort in der Konfiguration. Wenn der Dienst startet. Dann ist die Anmeldung gesperrt; es gibt kein Standardpasswort.
3. AK-24.3 **(N)** Gegeben ein Build für den Pilot. Wenn die CI läuft. Dann schlägt eine Suche nach dem Passwortpfad an (IAM-07).

**Änderungsvorschlag:** Die lokale Passwortanmeldung widerspricht §02. Sie ist nur für D1 mit synthetischen Daten zulässig und bis vor Pilot zu entfernen.

## 7. Rollenmatrix

Rollen aus Master §04. Zuordnung der Scopes ist eine **Annahme** auf Basis von `api-vertrag.md` Abschnitt 5; die verbindliche Matrix entsteht mit ST-IAM-20.

| Rolle | Rechte gemäss §04 | MFA | Betroffene Stories |
|---|---|---|---|
| Platform operator | Infrastruktur, kein standardmässiger Kundendatenzugriff | ja | ST-IAM-04, -16, -18, -19, -22 |
| Tenant owner | Mandant, Mitglieder, Vertragskonfiguration; Servicekonten und Schlüssel (Annahme) | ja | ST-IAM-04, -05, -07, -08, -10, -11, -13, -20, -21, -23 |
| Policy admin | Policy-Entwurf; Aktivierung von Lockerungen durch zweiten Freigeber | ja | ST-IAM-04, -12, -20 (Freigabe im Epic Policy) |
| Auditor | nur berechtigte Metadaten und Exporte | ja (SEC-IDP-30) | ST-IAM-04, -06, -17, -19, -20 |
| Member | Webchat | nein (Annahme) | ST-IAM-01, -02, -03, -05, -06 |
| Service account | API-Scopes und Modell-Allowlist; nur Gateway-Schlüssel | entfällt | ST-IAM-07, -08, -09, -10, -11, -12, -13, -14 |
| Support | befristet, mit Kundengenehmigung und Audit, keine Rohtexte | ja (Annahme) | ST-IAM-23, -17 |

## 8. Rückverfolgbarkeit Story → Quelle → Test

| Story | Quelle (Master v0.2) | Spec-Ticket | Test |
|---|---|---|---|
| ST-IAM-01 | P01; §02 Stack; §04 Auth und Schlüssel; §07 Journey 1 | IAM-01 | T06 |
| ST-IAM-02 | §04 Auth-Angriff | IAM-01 | T06 |
| ST-IAM-03 | §04 Auth und Schlüssel, Auth-Angriff; §07 UX Acceptance | IAM-01 | T06, T08 |
| ST-IAM-04 | §04 Auth-Angriff; §09 TOM | IAM-01 | T06 |
| ST-IAM-05 | §06 Control Plane (Tenant-Auswahl); §07 Journey 1 | IAM-01, DB-01 | T05 |
| ST-IAM-06 | §06 `GET /api/v1/me`; §07 Navigation | IAM-01 | T05 |
| ST-IAM-07 | P01; §04 Rollen; §05 `service_accounts`; §06 `service-accounts` | IAM-01 | T06 |
| ST-IAM-08 | P01; §04 Auth und Schlüssel; §06 `.../keys`; §07 API Keys | IAM-01 | T06 |
| ST-IAM-09 | §04 Auth und Schlüssel; §06 Auth | IAM-01 | T06 |
| ST-IAM-10 | P01; §04 Auth und Schlüssel, Secret Exposure | IAM-01, OPS-01 | T12, T06 |
| ST-IAM-11 | P01; §04 Auth und Schlüssel, Incident Response; §06 `DELETE /keys` | IAM-01 | T06 |
| ST-IAM-12 | P01; §05 Tenant Enforcement; §06 Control Plane | IAM-01 | T06 |
| ST-IAM-13 | §04 Rollen; §06 `GET /v1/models` | IAM-01, ROUTE-01 | T06, T07 |
| ST-IAM-14 | P02; §02 Schritt 1; §05; §06 | IAM-01, DB-01 | T05 |
| ST-IAM-15 | §05 Tenant Enforcement | DB-01 | T05 |
| ST-IAM-16 | §05 Tenant Enforcement; §04 Tenant Escape | DB-01 | T05 |
| ST-IAM-17 | §06 IDOR, Fehlervertrag; §04 Tenant Escape | DB-01, API-01 | T05 |
| ST-IAM-18 | §05 Tenant Enforcement (Pooling) | DB-01 | T05 |
| ST-IAM-19 | §05 Tenant Enforcement (Jobs), Retention | DB-01, AUD-01, OPS-01 | T05, T12 |
| ST-IAM-20 | §04 Rollen und Rechte; §05 `memberships`; §07 Navigation | IAM-01, DB-01 | T06 |
| ST-IAM-21 | §04 Rollen; §05 Retention; §07 Journey 1 | IAM-01, UI-01 | T05, T06 |
| ST-IAM-22 | §04 Rollen; §05 Tenant Enforcement | DB-01, OPS-01 | T05 |
| ST-IAM-23 | §04 Rollen; §09 Kundendokumentation | IAM-01, AUD-01 | T05, T08 |
| ST-IAM-24 | Charter §13; Abweichung zu §02 Stack | IAM-01 (D1-10) | T06, T08 |

Ohne Test aus T01 bis T20: AK-17.4 (Review-Checkliste) und AK-20.4 (Datenmodell). Sie brauchen eigene Prüfungen in der Teststrategie.

## 9. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Wahl des Identitätsanbieters (ADR-002 OP 1, 2) | a) selbst betriebener OSS-IdP, b) Cloud-IdP mit CH-Region, c) nur Kunden-IdPs | Empfehlung aus ADR-002; bis zum Entscheid gegen Test-IdP bauen |
| OP-02 | Endpunkte für Tenant-Auswahl, Listen, Einladungen fehlen in §06 (GAP-RA-12) | a) Vorschläge aus `api-vertrag.md` übernehmen, b) strikt bei §06 bleiben | a nach Vertragsreview; bis dahin gelten (ÄV)-Kriterien als vorläufig |
| OP-03 | Supportzugriff im MVP | a) keine Funktion im MVP, b) befristete Freigabe modellieren | a (Datenmodell OP 9); ST-IAM-23 bleibt im Backlog für S6–7 |
| OP-04 | Speicherort der Modell-Allowlist und Scopes: §05 führt Scopes am Servicekonto, §07 «Scope» je Schlüssel (GAP-DATA-17) | a) am Servicekonto, b) je Schlüssel | a für den MVP; Entscheid in DB-01 |
| OP-05 | Rotationsablauf (Überlappung, Pepper-Rotation) nicht beschrieben (GAP-RA-29) | a) «neu erstellen plus widerrufen», b) eigener Rotations-Endpunkt mit Frist | a im MVP |
| OP-06 | Scopes im Demo D1 | a) Scopes schon in D1, b) nur ein Schlüsseltyp ohne Scopes | a, mindestens `chat:invoke` und `privacy:preview` getrennt |
| OP-07 | MFA-Nachweis bei Brokering (ADR-002 OP 3) | a) eigener zweiter Faktor, b) Nachweis des Kunden-IdP übernehmen | b mit Rückfall auf a |
| OP-08 | Schätzungen sind vorläufig | Neuschätzung nach ADR-002 und ADR-005 | vor Sprintplanung S1 gemeinsam schätzen |
