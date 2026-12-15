# Querschnittskonzepte: Konfiguration, Fehler, Mandantenkontext, Protokollierung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 Leitplanken, §02 (Request Lifecycle, Stack), §03 Fail closed, §04 (Auth und Schlüssel, Audit und Fehler), §05 Tenant Enforcement, §06 Fehlervertrag, §08 (Baseline, Beobachtbarkeit, Local AI Deployment); T03, T05, T08, T14, T18, T19; INV-13 bis INV-16, INV-21, INV-22, INV-28, INV-29, INV-33; Team-Charter §3 und §13

## 1. Zweck und Geltung

Dieses Dokument fasst die vier schichtübergreifenden Konzepte der Zielarchitektur in nummerierten, prüfbaren Regeln zusammen. Es legt nichts fest, was ein Detaildokument bereits regelt, sondern verweist darauf. Es dient anstelle der Abschnitte 7.1 bis 7.4 von `architekturvalidierung.md` als Einstieg, ohne diese zu ändern; dort, wo sich die Quellen widersprechen, nennt Abschnitt 7 den Widerspruch und einen Korrekturvorschlag.

| Kennzeichen | Bedeutung |
|---|---|
| QK-R, QK-K, QK-F, QK-M, QK-P | Regel zu Rohtext, Konfiguration, Fehler, Mandantenkontext, Protokollierung |
| Annahme | nicht durch Spezifikation, Charter oder Detaildokument festgelegt, hier gesetzt |
| Änderungsvorschlag (ÄV) | Abweichung von einer Quelle, mit Begründung; braucht Bestätigung |
| MVP / D1 | Ziel-MVP nach Master v0.2 / Demo-Schnitt D1 nach Charter §13 |

Jede Regel nennt einen Nachweis. «Review» heisst Prüfung im Pull Request anhand der Review-Checks C-01 bis C-07 aus `docs/security/sicherheitsinvarianten.md`.

## 2. Grundregel: kein Rohtext ausserhalb des flüchtigen Anfragespeichers

Gilt für alle vier Kapitel und hat Vorrang vor jeder Einzelregel (Charter §3 Punkt 3, Master v0.2 Leitplanken, §04 Audit und Fehler).

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-R1 | Rohtext, Treffertexte, Platzhalter-Zuordnungen, Modellantworten des Klassifizierers und Prompt-Hashes erscheinen in keinem Log, Trace, keiner Metrik, keiner Fehlerantwort, keinem Exception-Text, Cache, Zählerschlüssel, Audit-Ereignis und keiner Datenbankzeile. | T08, T19 (Kanarien über alle Senken) | INV-13, INV-14, INV-15 |
| QK-R2 | Verboten sind auch abgeleitete Werte: Hashes, Prüfsummen, Kürzungen, Kodierungen und Positionen von Text. Erlaubt sind Längen in Bytes (`request_bytes`) und Kategorienzählungen ohne Werte. | AK-21 Log-Regeln; Review C-05 | Log-Regeln LR-16; §03 Transformation |
| QK-R3 | Rohtext liegt im Prozess nur in `SensitiveText`, Geheimnisse nur in `SecretValue`. Beide maskieren `__repr__`/`__str__`; `reveal()` ist nur in einer Allowlist von Modulen erlaubt. | Fitnesstest `tests/architecture` | `architekturvalidierung.md` 6.3, 7.3 |
| QK-R4 | Es gibt keinen Schalter, der QK-R1 bis QK-R3 aufhebt, auch nicht in `local`, `ci` oder für Support. | AK-20 Log-Regeln; Review C-02 | INV-16; Log-Regeln LR-03 |
| QK-R5 | Die Grenze der Aussage bleibt: Kanarien belegen die Abwesenheit nur für eingespeiste Pfade und registrierte Senken. Physisches Löschen des Arbeitsspeichers ist in Python nicht garantiert (§02 Schritt 8). | Testbericht nennt geprüfte Senken | Log-Regeln Abschnitt 10 |

## 3. Konfiguration

Massgebliche Detaildokumente: `architekturvalidierung.md` 7.1 (Ebenen), `docs/infrastructure/infrastrukturplanung.md` 9 (Secret-Klassen), `docs/design/platform/ops/container-haertung.md` B-08, `docs/design/providers/anbieter-schluesselverwaltung.md` S-03 und S-07, `docs/design/platform/auth/api-schluessel-format-und-speicherung.md` PE1 bis PE6, `docs/design/platform/ops/compose-aufbau.md`. Spezifikation: §02 Stack, §04 Auth und Schlüssel, §08 Baseline und Initiale Ziele («keine Fail-open-Option»).

### 3.1 Quellen und Vorrang

| Ebene | Inhalt (Beispiele) | Quelle | Änderung |
|---|---|---|---|
| E1 Plattformvorgaben | Plattform-Minimum-Policy, Regelpakete, Klassifizierer-Prompt und -Schema, Fehlerkatalog-Texte | im Code, versioniert mit Digest | nur mit Release |
| E2 Statische Deployment-Konfiguration | Umgebung, Rolle, Klassifizierer-Adresse und Modell-Digest, Limits, Timeouts, Egress-Proxy | gemountete Konfigurationsdatei und Umgebungsvariablen `GATEWAY_*` | nur mit neuem Deployment |
| E3 Geheimnisse | DB-Passwörter, API-Key-Pepper, Session- und CSRF-Schlüssel, Provider-Schlüssel | Secret Store; in E2 nur Referenzen | Rotation nach Runbook |
| E4 Mandantenkonfiguration | Policies, Aktivierungen, Modellrouten, Provider-Konfigurationen, Mandantenlimits | Datenbank, versioniert, nur über Control Plane | zur Laufzeit, als neue Version |

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-K1 | Vorrang innerhalb von E2: Codewert, darüber Konfigurationsdatei, darüber Umgebungsvariable. **Annahme**; keine Quelle legt den Vorrang fest. | Unit-Test der Ladefunktion | – |
| QK-K2 | Codewerte (Defaults) sind immer die sichere Variante: Klassifizierer gemäss Profil, Startlimits aus §06, `env` ohne Debug. Ein fehlender Pflichtwert hat keinen Default. | Unit-Test «leere Konfiguration startet nicht» | §08; INV-16 |
| QK-K3 | Keine Ebene kann eine höhere Schutzebene lockern: E4 kann das Plattform-Minimum aus E1 nicht abschwächen; E2 kann Limits nur innerhalb der Obergrenzen aus E1 setzen. | T09; Property-Test INV-31 | §03 Policy-Format |
| QK-K4 | Es existieren keine Konfigurationsschlüssel, die Egress-Recheck, Output-Filter, Audit, Fail closed, Erlaubnisliste oder Schwärzungsfilter abschalten oder Bodies loggen. Ein solcher Schlüssel ist unbekannt und damit QK-K6. | Review C-02; Suche im Konfigurationsmodell | `architekturvalidierung.md` 7.1; Log-Regeln SF-10 |
| QK-K5 | Kein Hot-Reload von E2 und E3-Referenzen. Die Log-Stufe ist zur Laufzeit nicht änderbar. E4 wirkt je Anfrage über eine unveränderliche Momentaufnahme. | AK-20 Log-Regeln; T09 | Log-Regeln LR-04; §02 Schritt 3 |

### 3.2 Validierung beim Start und unsichere Konfiguration

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-K6 | E2 wird beim Start in ein typisiertes, unveränderliches Objekt geladen (strict, unbekannte Schlüssel verboten). Unbekannter Schlüssel, falscher Typ oder fehlender Pflichtwert: kein Start. | T-SEC-10 | `architekturvalidierung.md` 7.1; INV-16 |
| QK-K7 | Die Startmeldung nennt nur Schlüsselname und Fehlerart, nie den Wert. Für Geheimnisse wird auch die Länge nicht ausgegeben. | Kanarie als Konfigurationswert, Scan der Startausgabe | QK-R1; Log-Regeln `service.selftest_failed` |
| QK-K8 | Der Selbsttest läuft vor dem Öffnen des HTTP-Ports. Bis zu seinem Erfolg ist `/health/ready` negativ und die Data Plane nimmt keine Anfrage an. | T-SEC-10 | AE-27 in `architekturvalidierung.md` |

Entscheidungstabelle «unsichere Konfiguration»:

| Befund | Wirkung | Quelle |
|---|---|---|
| Log-Stufe unter `INFO` oder Debug-Variable gesetzt in `staging`/`prod` | kein Start | Log-Regeln LR-02; INV-16 |
| Schwärzungsfilter besteht eine Selbsttest-Probe nicht; fremder Log-Handler vorhanden | kein Start | Log-Regeln SF-09, LR-19 |
| DB-Login-Rolle mit `rolsuper`, `rolbypassrls` oder Objekteigentum im Schema `app` | kein Start | Mandantenkontext MK-44 |
| Core-Dump-Limit nicht null, Prozess dumpbar | kein Start (Annahme: wie Selbsttest INV-16) | INV-20; `architekturvalidierung.md` 7.1 |
| Fake-Provider-Host ausserhalb `dev`/`ci` konfiguriert | kein Start | `docs/design/platform/ops/netzwerkgrenzen-und-egress.md` |
| Geheimnis als Wert statt als Referenz in E2 (MVP) | kein Start | infrastrukturplanung 9.1; S-03 |
| Pepper-Version fehlt oder nicht 32 Byte | Readiness negativ, keine Schlüsselprüfung | API-Schlüssel PE3 |
| Modell-Digest des Inferenzdienstes weicht ab | Readiness negativ der Rolle `data` | `architekturvalidierung.md` 7.1 |
| D1: Admin-Passwort oder Pepper fehlt | kein Start mit klarer Meldung | `release-d1-demo.md` D1-01 |
| D1: Cookie ohne `Secure` bei nicht lokaler Bindeadresse | kein Start (Annahme zu D1-10 «abschaltbar nur für localhost») | `release-d1-demo.md` D1-10 |

### 3.3 Geheimnisse

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-K9 | MVP: Geheimnisse kommen aus dem Secret Store und gelangen zur Laufzeit als Dateien in ein tmpfs (`/run/secrets/`). Keine Geheimnisse in Umgebungsvariablen, Images, Compose-Dateien, Build-Argumenten oder im Repository. | Secret-Scan in CI; T-SEC-05 | infrastrukturplanung 9.1; B-08; S-03; INV-28 |
| QK-K10 | Provider-Schlüssel sind über die API nur schreibbar und werden nur im Router-Prozess bei Bedarf entpackt. Die Datenbank hält nur `secret_ref`. | T-SEC-17 | INV-29; §06 Control Plane |
| QK-K11 | Secret Store oder KMS nicht erreichbar: keine Verbindung zum Anbieter, kein Ausweichen auf anderen Schlüssel, Route oder Anbieter; Antwort 502 `PROVIDER_ERROR` (`ProviderConfigError`, `credential_unavailable`). | T10; T03 sinngemäss | S-07; Port-Dokument 5.2 |
| QK-K12 | D1-Ausnahme: Pepper und Admin-Passwort aus einer Datei ausserhalb des Repositorys oder aus einer Umgebungsvariable; Provider-Schlüssel aus Umgebungsvariable oder nur im Prozessspeicher, nie in SQLite. Nur synthetische Daten, nicht pilotfähig. | D1-01, D1-09, D1-10 Tests | PE6; `release-d1-demo.md` A2 |

## 4. Fehlerbehandlung

Massgebliche Detaildokumente: `docs/design/api/fehlerkatalog.md` (verbindlich für Codes, Texte, Wiederholbarkeit), `docs/architecture/anfrage-lebenszyklus-und-fehlerpfade.md` 3 (FP-01 bis FP-32), `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` 5 und 6, `docs/design/observability/audit-ereignisse.md` 4 und 7, `architekturvalidierung.md` 7.2. Spezifikation: §06 Fehlervertrag, §03 Fail closed, §02 Schritt 7.

### 4.1 Interne Fehlerklassen und Abbildung auf §06

Öffentlich verbindlich sind nur die zehn Codes aus §06. Zusatzcodes sind nicht entschieden (Fehlerkatalog 7.1, OP-FK-02); die Spalte «Code offen» bleibt bis zum Entscheid offen.

| Interne Klasse (Familie `GatewayError`) | Öffentlicher Code | HTTP | Lifecycle-Schritt | Auditstatus (`completed`) |
|---|---|---|---|---|
| `RequestRejected` | `INVALID_REQUEST`, `PAYLOAD_TOO_LARGE` | 400, 413 | 1, 2 | `rejected` |
| `AuthenticationFailed` | `UNAUTHENTICATED` | 401 | 1 | kein Ereignis (Audit Regel 3) |
| `AuthorizationDenied` | `FORBIDDEN`; fremde Ressource `NOT_FOUND` | 403, 404 | 1, 3 | `rejected` |
| `AdmissionDenied` | `RATE_LIMITED` mit `Retry-After` | 429 | 1 | `rejected` |
| `PolicyBlocked` (Anfrage und Antwort) | `POLICY_BLOCKED`, Text je Stufe (ÄV-FK-02) | 403 | 3 bis 5, 7 | `blocked_input` bzw. `blocked_output` |
| `PrivacyUnavailable` | `PRIVACY_UNAVAILABLE` | 503 | 4, 7 | `privacy_unavailable`; Ausgabefilterfehler `blocked_output` (FP-29) |
| `ProviderFailed` (Port-Dokument 5.2) | `PROVIDER_ERROR` | 502 | 6, 7 | `provider_error` |
| `ProviderTimedOut` | `PROVIDER_TIMEOUT` | 504 | 6, 7 | `provider_timeout` |
| `PolicyUnavailable`, `AuditUnavailable`, `InternalError`, Kontextbildung gescheitert | Code offen (OP-LZ-01) | offen | 3, 1/5/8, beliebig | `internal_error` bzw. `privacy_unavailable` |

### 4.2 Regeln

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-F1 | Fehlerobjekte nehmen nur aufzählbare Werte an (`code`, `reason_code`, Sendezustand, Ganzzahlen). Freitext beim Erzeugen wird abgewiesen; f-Strings und Verkettungen in `raise` sind per Lint verboten. | Unit-Test; Lint | `architekturvalidierung.md` 7.2; Log-Regeln LR-09; Port-Dokument 6 |
| QK-F2 | Ein zentraler Handler bildet `GatewayError` auf den Fehlervertrag ab. Jede andere Ausnahme wird zu `InternalError` und führt zur Sperre; vor dem Egress-Gate wird keine Providerverbindung geöffnet, danach die Antwort zurückgehalten. | T03, T14; FP-32 | INV-02; §03 Fail closed |
| QK-F3 | Fehlerantwort: genau `{error: {code, message, request_id}}`, `message` aus dem Katalog, höchstens 200 Zeichen, mit `X-Request-Id` und `Cache-Control: no-store`. Clients verzweigen nur über `code`. | Prüfung 2 des Fehlerkatalogs; T-SEC-09 | Fehlerkatalog 2 |
| QK-F4 | Keine Rohpayload, keine Feldwerte, keine Feldnamen, keine Treffer, Positionen, Konfidenzen, Regelkennungen, Stacktraces, Hostnamen, Anbieter- oder Modellkennungen in Fehlerantworten. | T-SEC-09 (Kanarie als Wert und als Schlüsselname) | Fehlerkatalog 2 Regeln 1 und 3; Log-Regeln LR-10, LR-11 |
| QK-F5 | Fehlertexte, Antwortkörper, Header und Adressen des Anbieters gelangen in keine Fehlerantwort, kein Log, keine Metrik, kein Audit. Der Fehlerkörper des Anbieters wird nicht gelesen; Ausnahmen der HTTP-Bibliothek werden nicht verkettet. | T08 mit Kanarie im Fehlerkörper und `Location`-Header | Port-Dokument R-1, R-2; §06 |
| QK-F6 | `str(exc)`, `repr(exc)` und `exc.args` werden nirgends gelesen, auch nicht für Logs. Geloggt werden nur Klassenname, Ursachenkette und Rahmen (Modul:Funktion:Zeile). | AK-05 Log-Regeln | Log-Regeln LR-05 bis LR-08 |
| QK-F7 | 401 unterscheidet nicht zwischen fehlend, ungültig, abgelaufen, widerrufen. Fremde und nicht vorhandene Ressourcen ergeben dieselbe 404-Antwort. | MK-T04, MK-T20 | Fehlerkatalog R1; Mandantenkontext MK-07, MK-22 |
| QK-F8 | Nach möglichem oder sicherem Versand keine automatische Wiederholung, keine Ausweichroute. Vor dem Versand höchstens eine Wiederholung bei Sendezustand `not_sent`. | T10 | Fehlerkatalog R2 bis R4; Port-Dokument 5.1 |
| QK-F9 | Jede Fehlerantwort ab Schritt 3 hat ein Audit-Ereignis mit derselben `request_id`. Auditstart nicht schreibbar: kein Provideraufruf; Auditabschluss nach Versand nicht schreibbar: Antwort verwerfen, Alarm. | T03, T14 | Fehlerkatalog R7; Audit-Ereignisse 7; INV-33 |

## 5. Mandantenkontext

Massgebliche Detaildokumente: `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (MK-01 bis MK-67, MK-T01 bis MK-T36), `docs/architecture/datenmodell-und-mandantentrennung.md` 5 bis 7, `docs/security/vertiefungen/02-mandantenbruch.md`, ADR-005. Spezifikation: §01 P02, §02 Schritt 1, §04 Tenant Escape/IDOR, §05 Tenant Enforcement, §06 Control Plane.

### 5.1 Regeln

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-M1 | Der Mandant stammt nur aus einer Datenbankzeile, die über ein geprüftes Geheimnis erreicht wurde (API-Schlüssel nach Digest-Vergleich oder gültige Sitzung). | MK-T01 bis MK-T08 | MK-01; INV-21 |
| QK-M2 | Kein Client-Header, Pfadsegment, Body-Feld oder Query-Parameter bestimmt den Mandanten. Header wie `X-Tenant-Id` werden ignoriert und nicht protokolliert; `tenant_id` in Body oder Query ergibt 400 (unbekanntes Feld). Einzige Ausnahme: `PUT /api/v1/me/tenant` als serverseitig geprüfter Wunsch. | MK-T01 bis MK-T03 | MK-02, MK-03, MK-20 |
| QK-M3 | Der Kontext ist ein unveränderliches Objekt (`TenantContext`, `PreTenantContext`, `PlatformContext`), wird je Anfrage einmal vor Body-Validierung und Fachlogik gebildet und explizit als Abhängigkeit weitergereicht. Eine `ContextVar` dient nur den Logfeldern `request_id` und `tenant_id`. | MK-T10, MK-T15; Review C-07 | MK-08, MK-13; Mandantenkontext A1 |
| QK-M4 | Ohne `TenantContext` kein Zugriff auf Mandantendaten. Gescheiterte Kontextbildung führt nie zu einer leeren Erfolgsantwort (Code offen, siehe 4.1). | MK-T10, MK-T11 | MK-08, MK-10 |
| QK-M5 | Weitergabe durch die Schichten gemäss Tabelle 5.2. Die Privacy Engine und der Klassifizierer erhalten keine Mandantenkennung als Steuerwert; mandantenbezogen ist nur die übergebene Policy-Momentaufnahme. | Importregeln; T18 | `architekturvalidierung.md` 6; §03 Detector-Port |
| QK-M6 | Prozessinterne Zwischenspeicher und Zählerschlüssel tragen `tenant_id` als ersten Schlüsselteil. Keine Wiederverwendung von Verlauf oder Cache zwischen Mandanten oder Akteuren. | MK-T17; T18 | MK-16; §10 T18 |
| QK-M7 | MVP: Einziger Datenbankzugang zu Mandantendaten ist `tenant_tx(pool, ctx)`; erste Anweisung `set_config('app.tenant_id', $1, true)` mit Bindewert; RLS `ENABLE` und `FORCE`; App-Rollen ohne `BYPASSRLS`. | MK-T24 bis MK-T28; T05 | MK-30 bis MK-44; §05 |
| QK-M8 | Hintergrundjobs und Exporte arbeiten je Mandant in eigener Transaktion mit eigenem Kontext; Plattformvorgänge laufen als `PlatformContext` ohne Zugang zu `tenant_tx()`. | MK-T29 bis MK-T36 | MK-50 bis MK-67 |

### 5.2 Weitergabe durch die Schichten

| Schicht | Erhält | Darf nicht |
|---|---|---|
| Auth-Schicht (`gateway.api`) | Geheimnis aus `Authorization` oder Sitzungs-Cookie | Mandant aus Claims, Headern oder Schlüsseltext lesen (MK-04, MK-05) |
| Route und Anwendungsdienst | `TenantContext` | Kontext ändern oder neu bauen (MK-13) |
| Policy-Laden, Admission, Zähler | `ctx.tenant_id` als Schlüssel | Schlüssel ohne Mandantenteil bilden (MK-16) |
| Privacy Engine (`packages/privacy`) | Text als `SensitiveText`, Policy-Momentaufnahme | auf Datenbank, Netz oder Log zugreifen (Charter H3) |
| Provider-Adapter | kanonische Anfrage, aufgelöste Route und `secret_ref` | Client-Authorization weitergeben (INV-28) |
| Repository / Store-Port | `TenantContext` | rohe UUID als Kontext annehmen (Mandantenkontext ÄV-2) |
| Datenbank | `app.tenant_id` transaktionslokal (MVP) | Kontext sitzungsweit oder im SQL-Text tragen (MK-32, MK-33) |
| Audit und Betriebslog | `tenant_id` als UUID | Mandantenname oder -slug führen (infrastrukturplanung 11.2) |

### 5.3 Demo D1 gegenüber Ziel-MVP

| Aspekt | Ziel-MVP | Demo D1 |
|---|---|---|
| Mandanten | mehrere, Auswahl nach MK-20 bis MK-26 | genau einer, beim ersten Start angelegt; keine Auswahl |
| Identität | OIDC-Sitzung oder API-Schlüssel eines Dienstkontos | lokaler Demo-Administrator mit Sitzung und CSRF, Gateway-API-Schlüssel |
| Aktive Regeln | MK-01 bis MK-67 | MK-01 bis MK-03, MK-08, MK-13 in der App (Mandantenkontext A6) |
| Durchsetzung in der Datenbank | PostgreSQL RLS mit `FORCE`, getrennte DB-Rollen und Pools | SQLite ohne RLS; Store-Ports filtern auf `ctx.tenant_id` |
| `tenant_id`-Spalte | Pflicht auf allen Mandantentabellen | ebenfalls vorhanden, damit der Wechsel nur Adapter tauscht (**Annahme**, README A2) |
| Herkunft des Mandanten | Zeile `api_keys` oder `web_sessions` | ebenso; nie Konstante aus Konfiguration oder Header |
| Nachweis | MK-T01 bis MK-T36, T05 gegen PostgreSQL | MK-T01 bis MK-T03, MK-T10; T05 entfällt |
| Einordnung | pilotfähig nach Release Gates | nicht pilotfähig; Ausnahme ÄV-1 der Architekturübersicht, Bestätigung am Phasentor 1 |

## 6. Protokollierung ohne Rohtext

Massgebliche Detaildokumente: `docs/design/observability/log-regeln-und-schwaerzungsfilter.md` (F01 bis F34, LR-01 bis LR-22, SF-01 bis SF-12, Q-1 bis Q-10), `docs/design/observability/audit-ereignisse.md` mit `audit-event.schema.json`, `docs/infrastructure/infrastrukturplanung.md` 11 und 12, `architekturvalidierung.md` 7.4. Spezifikation: §02 Schritt 1 und Stack, §04 Audit und Fehler, §08 Beobachtbarkeit und Local AI Deployment.

### 6.1 Getrennte Kanäle

| Kanal | Zweck | Inhalt | Speicher und Zugriff | Verhalten bei Ausfall |
|---|---|---|---|---|
| Audit | Nachweis je Anfrage und Mutation | Allowlist §04: `request_id`, `tenant_id`, pseudonymer `actor_ref`, Zeit, `policy_version`, Entscheid, Kategorienzählung, Route, Status, Latenz, Tokens | Datenbank, Schreibrolle nur `INSERT`, Lesen nur `audit:read`; D1: SQLite | fail closed (QK-F9) |
| Betriebslog | Betrieb und Fehlersuche | Felder F01 bis F34, kein Akteur, kein Freitext | Log-Speicher, nur Betriebsrolle; D1: Standardausgabe | Anfrage läuft weiter, Verlust wird gezählt (Log-Regeln Grundsatz 6, Annahme dort) |
| Metriken | Alarmierung, Kapazität | Labels nur aus Enums, kein Mandanten-Label | Monitoring, intern | Totmann-Alarm |
| Traces | im MVP nicht exportiert | – | – | – |

### 6.2 Regeln

| Nr. | Regel | Nachweis | Quelle |
|---|---|---|---|
| QK-P1 | Audit und Betriebslog sind getrennte Kanäle mit getrennten Schemas, Rollen und Aufbewahrungen. Das Betriebslog ist kein Nachweisspeicher; der pseudonyme `actor_ref` steht nur im Audit. | Review C-05 | Log-Regeln 1; infrastrukturplanung 11.1; §05 |
| QK-P2 | Einziger Log-Kanal ist der typisierte Event-Logger mit Ereigniskatalog. Ein Eintrag besteht nur aus Feldern der Erlaubnisliste F01 bis F34; unbekannte oder ungültige Felder werden verworfen und gezählt, nie gekürzt oder geschwärzt weitergegeben. | AK-01 bis AK-03 | Log-Regeln E-1 bis E-6 |
| QK-P3 | Zweite Linie: Schwärzungsfilter auf der serialisierten Zeile (Instanz A im Prozess, Instanz B in der Weiterleitung). Einheit ist die ganze Zeile; Filterfehler verwirft die Zeile. Ohne Filter ist Schreiben nicht möglich (Typ `FilteredLine`). | AK-11 bis AK-14 | Log-Regeln SF-01 bis SF-11 |
| QK-P4 | Exceptions nur als Klassenname, Ursachenkette und Rahmen; Validierungsfehler nur als Anzahl und Fehlertyp; Zugriffslog nur mit Routen-Vorlage; Bibliotheks-Logger über die Brücke ohne Meldungstext; SQL-Logging aus. | AK-05, AK-06, AK-08 bis AK-10, AK-22 | Log-Regeln LR-05 bis LR-21 |
| QK-P5 | Audit-Felder nur aus der Allowlist §04 und dem geschlossenen Schema; neue Felder oder `reason_code` sind eine Schemaänderung mit Security-Review. Audit-Lesezugriffe werden selbst protokolliert. | Schema-Test; Review C-05 | INV-34; Audit-Ereignisse 4 Regel 11 |
| QK-P6 | Metrik-Labels nur aus Enums; verboten sind Akteur, Mandantenname, IP, User-Agent, API-Key-Präfix, frei benannte Aliase, Pfade, Header, Fehlertexte. | Metrik-Katalogtest | infrastrukturplanung 11.2 |
| QK-P7 | Keine externe Log-, Fehler-, APM- oder Telemetrie-Senke. Inferenzdienst ohne Prompt- und Antwort-Logs; sonst Log-Treiber «keine Ausgabe». | T15, T19; AK-18 | INV-19; Log-Regeln Q-5, Q-10 |
| QK-P8 | Verluste sind sichtbar: Zähler je verworfenem Feld, verworfener Zeile, Filtertreffer und Filterfehler; Treffer in `prod` ist ein Sicherheitsbefund. | AK-19, AK-25 | Log-Regeln 8, SF-12 |
| QK-P9 | D1: Linie 1, LR-05 bis LR-17, LR-20, Instanz A mit SF-03, SF-04, SF-07, SF-08 und die Zähler (lesbar im Health-Endpunkt); Instanz B und Fremdquellen Q-1 bis Q-4, Q-9, Q-10 entfallen. Abnahme AK-01, AK-05, AK-08, AK-09, AK-11, AK-13, AK-19 in der CI. | CI | Log-Regeln 11 |

## 7. Widersprüche zwischen den Quellen

| Nr. | Befund | Fundstellen | Korrekturvorschlag |
|---|---|---|---|
| W-QK-01 | Zusatzcodes uneinheitlich: `OUTPUT_BLOCKED`, `POLICY_UNAVAILABLE`, `AUDIT_UNAVAILABLE` gegenüber `INTERNAL_ERROR`, `SERVICE_UNAVAILABLE` (API-ABW-01); Antwortsperre einmal eigener Code, einmal `POLICY_BLOCKED` mit eigenem Text | `architekturvalidierung.md` 7.2; Fehlerkatalog 4.4, 7.1; Lebenszyklus FP-28 | 7.2 an den Fehlerkatalog angleichen: Antwortsperre = `POLICY_BLOCKED` (ÄV-FK-02); Zusatzcodes nur über OP-FK-02 |
| W-QK-02 | Sendezustand mit drei Wertelisten: `none`/`authorized`/`attempted`, `not_sent`/`unknown`/`sent`, `details.provider_dispatched` | `architekturvalidierung.md` 7.2; Port-Dokument 5.1, 5.2 Regel 3; `api-vertrag.md` (API-ABW-02) | intern `send_state` aus dem Port-Dokument; nach aussen nur `provider_dispatched`, falls API-ABW-02 angenommen wird |
| W-QK-03 | Umgebungskennungen: `local`/`ci`/`staging`/`prod` (Log-Feld F06), `dev`/`pilot` (`GATEWAY_ENV`), `demo` (Schlüsselformat) | Log-Regeln 4; `compose.reference.yaml`; API-Schlüssel PE6 | eine Liste festlegen und in F06, Compose und Schlüsselformat verwenden (OP-QK-2) |
| W-QK-04 | D1-Pepper: «beim ersten Start erzeugt, wenn nicht vorhanden» gegenüber «ohne Pepper bricht der Start ab» | API-Schlüssel PE6; `release-d1-demo.md` D1-01 | D1-01 folgen (OP-QK-3) |
| W-QK-05 | Geheimnisse in Umgebungsvariablen im MVP verboten, in D1 erlaubt | infrastrukturplanung 9.1, B-08, S-03; PE6; `release-d1-demo.md` A2 | als befristete D1-Ausnahme QK-K12 führen; am Phasentor 1 bestätigen |

## 8. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| D1-01, SEC-01 | Konfigurationsmodell nach QK-K1 bis QK-K8, Selbsttest-Tabelle 3.2 als Testfälle |
| D1-02, API-01 | zentraler Fehlerhandler, Fehlerklassen nach 4.1, Tests QK-F3, QK-F4 mit Kanarie als Schlüsselname |
| D1-09, DB-01, IAM-01 | Store-Ports mit `TenantContext`, `tenant_id`-Spalte auch in SQLite (5.3), MK-Tests gemäss D1-Umfang |
| SECX-02, SECX-03, AUD-01 | Event-Logger, Filter Instanz A, Audit-Schreibpfad nach 6.2 |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-QK-1 | Vorrang der Quellen in E2 (QK-K1) ist eine Annahme | A: Umgebungsvariable vor Datei. B: nur eine Quelle je Schlüssel, doppelte Angabe ergibt Startfehler | B; vermeidet unbemerktes Übersteuern, vor D1-01 entscheiden |
| OP-QK-2 | Einheitliche Umgebungskennungen (W-QK-03) | A: `local`, `ci`, `staging`, `prod` plus `demo`. B: `dev`, `pilot` | A; F06 ist bereits Teil der Filter-Selbsttests |
| OP-QK-3 | D1-Pepper automatisch erzeugen oder Start verweigern (W-QK-04) | A: Start verweigern, Erzeugung per Startskript vor dem Start. B: Erzeugung im Prozess | A; entspricht QK-K2 und D1-01 |
| OP-QK-4 | Code für gescheiterte Kontextbildung, Policy- und Auditausfall (4.1) | siehe OP-FK-02 und OP-LZ-01 | Zusatzcodes `INTERNAL_ERROR` und `SERVICE_UNAVAILABLE`; Entscheid des Auftraggebers, da §06 erweitert wird |
| OP-QK-5 | `tenant_id`-Spalte in D1-SQLite (5.3) ist eine Annahme | A: Spalte führen. B: weglassen, da ein Mandant | A; hält die Store-Ports gleich und macht MK-T01 bis MK-T03 sinnvoll prüfbar |
