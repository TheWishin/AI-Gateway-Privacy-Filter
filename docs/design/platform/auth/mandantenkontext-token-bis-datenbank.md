# Mandantenkontext vom Token bis zur Datenbank

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P02, §02 Request Lifecycle Schritt 1, §04 Tenant Escape/IDOR, §05 «Tenant Enforcement», §06 Control Plane und Fehlervertrag, T05, T18; INV-21, INV-22, INV-24; ADR-005, ADR-009; GAP-DATA-14

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, wie aus einer geprüften Identität der Mandantenkontext entsteht, wie er durch die Anfrage getragen wird und wie er in jede PostgreSQL-Transaktion gelangt. Es gilt für beide Zugangswege (API-Schlüssel eines Dienstkontos, Sitzung einer angemeldeten Person) sowie für Hintergrundjobs, Exporte und Plattformvorgänge ohne Mandant.

Nicht wiederholt, sondern vorausgesetzt:

| Thema | Quelle |
|---|---|
| Tabellen, RLS-Policies `tenant_guard`/`tenant_access`, DB-Rollen, `authn`-Funktionen, Fallstricke | `docs/architecture/datenmodell-und-mandantentrennung.md` Abschnitte 5 bis 7 (im Folgenden «Datenmodell») |
| Endpunkte, Fehlervertrag, Mandantenauswahl Option A | `docs/architecture/api-vertrag.md` Abschnitte 6.3 und 6.9 (im Folgenden «API-Vertrag») |
| Schlüsselformat und Digest, OIDC-Ablauf, Sitzungs-Cookie, Rechtematrix | Schwesterdokumente in `docs/design/platform/auth/` |

Geltung: Zielbild MVP mit PostgreSQL und RLS. Der Demo-Schnitt D1 (SQLite, ein lokaler Demo-Administrator, ein Mandant) setzt nur MK-01 bis MK-03, MK-08 und MK-13 in der App um; RLS-, Pool- und Mehrmandantenregeln greifen erst mit dem MVP (Annahme A6).

Validierungsstand: Dieses Dokument enthält keinen ausgeführten Code. Aussagen zum Datenbankverhalten stützen sich auf den Spike des Datenmodells (PostgreSQL 16.15) und auf die Quellen in Abschnitt 11. Das Zusammenspiel mit Treiberpool und Applikationscode ist nicht gemessen (Tests in Abschnitt 9, Stand «offen»).

## 2. Kontextobjekte

Es gibt genau drei Kontexttypen. Sie sind getrennte, unveränderliche Typen (`frozen`, keine Vererbung untereinander), damit ein Plattformkontext nie an einer Stelle akzeptiert wird, die einen Mandanten verlangt.

| Typ | Entsteht in | Trägt `tenant_id` | Verwendung |
|---|---|---|---|
| `TenantContext` | Auth-Schicht (Anfrage) oder Job-Runner (Job) | ja, Pflichtfeld, nie leer | einziger zulässiger Parameter von `tenant_tx()` |
| `PreTenantContext` | Auth-Schicht, solange keine Mandantenbindung besteht | nein | nur `GET /api/v1/me`, `PUT /api/v1/me/tenant`, Abmeldung |
| `PlatformContext` | Plattform-Authentisierung (Betreiberrolle) oder Job-Runner (Vorgänge ohne Mandant) | nein | nur `platform_tx()` auf dem Pool `gw_app_provision` (Gruppenrolle `gw_provisioner`) bzw. `gw_job_maint` (Gruppenrolle `gw_maintenance`) |

Felder von `TenantContext`:

| Feld | Typ | Herkunft API-Schlüssel | Herkunft Sitzung | Herkunft Job |
|---|---|---|---|---|
| `tenant_id` | UUID | Zeile `api_keys.tenant_id` aus `authn.find_api_key` | Mandant der aktiven, an die Sitzung gebundenen Mitgliedschaft aus `authn.resolve_session` | Mandantenliste der DB |
| `actor_kind` | `service_account` \| `member` \| `job` | fest | fest | fest |
| `actor_id` | UUID | `service_account_id` | `membership_id` | `job_run_id` (serverseitig erzeugt) |
| `credential_id` | UUID | `api_key_id` | `session_id` | leer |
| `scopes` | unveränderliche Menge | `service_accounts.scopes` | aus Rollen abgeleitet (Rechtematrix) | fest je Jobart |
| `roles` | unveränderliche Menge | leer | `membership_roles` | leer |
| `mfa` | bool | falsch | aus Sitzung | falsch |
| `request_id` | Text | serverseitig erzeugt | serverseitig erzeugt | serverseitig erzeugt |

Annahme A1: Das Objekt wird als Abhängigkeit der Route übergeben (FastAPI-Dependency) und explizit an Dienste und Repositories weitergereicht. Eine `ContextVar` dient höchstens dazu, `request_id` und `tenant_id` in strukturierte Logzeilen zu schreiben; sie ist nie Quelle für `tenant_tx()`.

## 3. Regeln

### 3.1 Herkunft des Mandanten

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-01 | `tenant_id` stammt ausschliesslich aus einer DB-Zeile, die über ein geprüftes Geheimnis erreicht wurde: `api_keys.tenant_id` nach erfolgreichem Digest-Vergleich oder `web_sessions.tenant_id` einer gültigen Sitzung. | MK-T01 bis MK-T08 |
| MK-02 | Kein Client-Header, kein Pfadsegment, kein Body-Feld und kein Query-Parameter bestimmt, wählt oder übersteuert den Mandanten. Die einzige Ausnahme ist die Auswahlanfrage nach MK-20; auch dort wirkt der Wert nur als Wunsch, der serverseitig geprüft wird. | MK-T01 bis MK-T04 |
| MK-03 | Anfragemodelle der API enthalten kein Feld `tenant_id` (ausser `PUT /api/v1/me/tenant`). Ein solches Feld im Body führt zu 400 `INVALID_REQUEST` (unbekanntes Feld), ein solcher Query-Parameter ebenfalls zu 400. Header wie `X-Tenant-Id` werden ignoriert, nicht weitergeleitet und nicht protokolliert (API-Vertrag 6.3). | MK-T01 bis MK-T03 |
| MK-04 | Bestandteile des Schlüsseltexts (Präfix, allfällige Kennungen) dienen nur dem Auffinden des Kandidaten. Der Mandant wird nie aus dem Schlüsseltext gelesen (Datenmodell 7, Option D verworfen). | MK-T05 |
| MK-05 | Angaben des Identitätsanbieters zu Organisation, Gruppe oder Mandant (Claims im ID-Token) begründen keine Mitgliedschaft und keinen Kontext. Massgeblich ist allein `memberships` für das Paar (`iss`, `sub`) (INV-21). | MK-T08 |
| MK-06 | Trägt eine Anfrage gleichzeitig einen `Authorization`-Header und ein Sitzungs-Cookie, wird sie mit 401 `UNAUTHENTICATED` abgelehnt. Es gibt keine Rangfolge und kein Zusammenführen zweier Identitäten. (Annahme A2) | MK-T07 |
| MK-07 | Ressourcen-IDs in Pfad und Body sind Suchschlüssel innerhalb des bereits feststehenden Mandanten. Jede Abfrage läuft unter RLS mit dem Kontext aus MK-01; eine ID eines anderen Mandanten ergibt 0 Zeilen und damit 404 `NOT_FOUND`. | MK-T04, MK-T09 |

### 3.2 Fail closed

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-08 | Ohne `TenantContext` gibt es keinen Zugriff auf Mandantendaten. `tenant_tx()` nimmt nur diesen Typ an; `None`, eine rohe UUID oder ein `PlatformContext` führen zu einem Programmfehler (500 `INTERNAL_ERROR` ohne Detail, Alarm), nie zu einer leeren Antwort. | MK-T10 |
| MK-09 | In der Datenbank gilt unabhängig davon: ohne gesetzten Kontext liefert Lesen 0 Zeilen und Schreiben einen RLS-Fehler (Datenmodell 6.1). Die App darf sich darauf nicht verlassen; MK-08 greift vorher. | T05-01, T05-02 |
| MK-10 | Schlägt die Kontextbildung technisch fehl (Pool `auth` nicht erreichbar, Zeitüberschreitung, unerwartete Antwortform), endet die Anfrage mit 503 `SERVICE_UNAVAILABLE` ohne Detail (API-Vertrag 6.5, Zusatzcode nach API-ABW-01). Kein Rückgriff auf zwischengespeicherte Identitäten ausserhalb von MK-11. | MK-T11 |
| MK-11 | Ein Zwischenspeicher für geprüfte Identitäten ist im MVP nicht vorgesehen: jede Anfrage prüft Schlüssel oder Sitzung gegen die DB. Damit wirken Widerruf, Sperrung des Mandanten und Entzug der Mitgliedschaft ab der nächsten Anfrage. (Annahme A3; Lastwirkung in DB-06 messen) | MK-T12 |
| MK-12 | Liefert `authn.resolve_session` eine gültige Sitzung ohne `tenant_id` (keine Auswahl getroffen oder Mitgliedschaft nicht mehr aktiv), entsteht ein `PreTenantContext`. Alle Routen ausser den in Abschnitt 2 genannten antworten mit 403 `FORBIDDEN`, `details.reason: TENANT_SELECTION_REQUIRED`. | MK-T13, MK-T14 |

### 3.3 Unveränderlichkeit

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-13 | Der Kontext wird je Anfrage genau einmal erzeugt, bevor Body-Validierung und Fachlogik laufen, und danach nicht mehr geändert. Es gibt keine Funktion, die ein Feld ersetzt oder einen abgeleiteten Kontext mit anderem `tenant_id` baut. | MK-T15, Review-Check C-07 |
| MK-14 | Alle Transaktionen einer Anfrage (Pools `data`, `control`, `audit`) setzen denselben `tenant_id` aus demselben Objekt. Ein verschachtelter Aufruf von `tenant_tx()` mit abweichendem `tenant_id` ist ein Programmfehler. | MK-T15 |
| MK-15 | Ein Mandantenwechsel wirkt frühestens ab der nächsten Anfrage. Die Anfrage `PUT /api/v1/me/tenant` selbst läuft als `PreTenantContext` bzw. mit dem bisherigen Kontext zu Ende. Für ihr Auditereignis (MK-24) ruft die Auth-Schicht nach erfolgreicher Auswahl und Erneuerung `authn.resolve_session` mit dem neuen Sitzungs-Digest auf und bildet daraus einen eigenständigen `TenantContext` nach MK-01, der nur für diese eine, nachfolgende Audit-Transaktion dient. Das ist die einzige Stelle mit zwei Kontexten in einer Anfrage; sie liegt im Auth-Modul, ist nicht verschachtelt und kein Ersetzen nach MK-13. | MK-T16, MK-T22 |
| MK-16 | Prozessinterne Zwischenspeicher (Policy-Momentaufnahme, Modellfreigaben) und Zählerschlüssel im Zählerdienst tragen `tenant_id` aus dem Kontext als ersten Schlüsselteil. Ein Eintrag wird nie ohne Mandantenteil abgelegt oder gelesen (T18). | MK-T17 |

## 4. Pfad A: API-Schlüssel eines Dienstkontos

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant I as Ingress
  participant A as Auth-Schicht
  participant PA as Pool auth
  participant R as Route und Dienst
  participant PD as Pool data
  participant DB as PostgreSQL RLS
  C->>I: POST /v1/chat/completions mit Bearer-Token
  I->>A: Header geprüft, Body noch ungelesen
  A->>A: Format und Prüfsumme prüfen, Präfix entnehmen
  A->>PA: authn.find_api_key(prefix)
  PA-->>A: Kandidat mit tenant_id, digest, pepper_version, scopes, usable
  A->>A: Digest berechnen und konstantzeitlich vergleichen
  Note over A: Erst jetzt gilt tenant_id als geprüft. Bei Fehlschlag oder usable=false Antwort 401
  A->>R: TenantContext, unveränderlich
  R->>R: Scope prüfen, sonst 403
  R->>PD: tenant_tx(ctx)
  PD->>DB: BEGIN
  PD->>DB: SELECT set_config('app.tenant_id', $1, true)
  PD->>DB: SELECT auf Policy, Route, Freigaben
  DB->>DB: tenant_guard prüft tenant_id = app.current_tenant_id()
  DB-->>PD: nur Zeilen des Mandanten
  PD->>DB: COMMIT, Kontext erlischt
  R-->>C: Antwort oder Fehler nach Vertrag
```

Festlegungen zu Pfad A:

1. Schritte 3 bis 6 liegen vor der Body-Validierung. Eine nicht authentisierte Anfrage löst keine Detektion und keine Auditzeile mit Mandantenbezug aus.
2. Unbekanntes Präfix: Die Auth-Schicht führt denselben Digest-Vergleich gegen einen festen Platzhalterwert aus, damit sich «Präfix unbekannt» und «Digest falsch» in der Antwortzeit nicht unterscheiden. Antwort in beiden Fällen 401 `UNAUTHENTICATED` mit identischem Text.
3. `usable=false` (Schlüssel widerrufen oder abgelaufen, Dienstkonto oder Mandant nicht aktiv) ergibt ebenfalls 401 mit identischem Text. Der Grund steht nur im internen Sicherheitsereignis, ohne Schlüsseltext.
4. Ein Dienstkonto gehört genau einem Mandanten. Eine Mandantenauswahl gibt es auf diesem Pfad nicht (API-Vertrag 6.9).
5. Die Aktualisierung von `api_keys.last_used_on` läuft in `tenant_tx(ctx)` auf dem Pool `data`, nicht im Lookup.

## 5. Pfad B: Sitzung einer angemeldeten Person

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser
  participant I as Ingress
  participant A as Auth-Schicht
  participant PA as Pool auth
  participant R as Route und Dienst
  participant PC as Pool control
  participant DB as PostgreSQL RLS
  B->>I: GET /api/v1/policies mit Sitzungs-Cookie
  I->>A: Header geprüft
  A->>A: Cookie-Wert in Sitzungs-Digest umrechnen
  A->>PA: authn.resolve_session(digest)
  PA-->>A: session_id, identity_id, tenant_id, membership_id, mfa, roles
  alt keine Zeile
    A-->>B: 401 UNAUTHENTICATED
  else tenant_id leer
    A->>R: PreTenantContext
    R-->>B: 403 TENANT_SELECTION_REQUIRED, ausser me-Routen
  else tenant_id gesetzt
    A->>A: bei zustandsändernder Methode CSRF-Token prüfen, sonst 403
    A->>R: TenantContext, unveränderlich
    R->>R: Rolle und Scope prüfen, sonst 403
    R->>PC: tenant_tx(ctx)
    PC->>DB: BEGIN
    PC->>DB: SELECT set_config('app.tenant_id', $1, true)
    PC->>DB: SELECT auf policies mit Cursor
    DB->>DB: tenant_guard prüft tenant_id = app.current_tenant_id()
    DB-->>PC: nur Zeilen des Mandanten
    PC->>DB: COMMIT, Kontext erlischt
    R-->>B: 200 mit Liste
  end
```

Festlegungen zu Pfad B:

1. `authn.resolve_session` prüft die Mitgliedschaft bei jeder Anfrage neu (Join auf aktive `memberships` und aktive `tenants`). Der Mandant in der Sitzung ist damit kein zwischengespeicherter Anspruch, sondern wird je Anfrage bestätigt.
2. Rollen und daraus abgeleitete Scopes stammen aus derselben Lookup-Antwort. Sie werden nicht im Cookie und nicht im Browser geführt.
3. Bei der Anmeldung mit genau einer aktiven Mitgliedschaft bindet der Server die Sitzung sofort an diesen Mandanten. Bei mehreren bleibt `tenant_id` leer, bis die Person auswählt. Es gibt keinen stillen Standardmandanten und keine Übernahme des «zuletzt gewählten» Mandanten aus einem Client-Speicher.

## 6. Mandantenauswahl bei mehreren Mitgliedschaften

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-20 | Die Auswahl erfolgt nur über `PUT /api/v1/me/tenant` mit Body `{"tenant_id": "<uuid>"}`, Sitzung und CSRF-Token. API-Schlüssel können diesen Endpunkt nicht aufrufen. | MK-T18 |
| MK-21 | Der Server prüft die Auswahl in der Datenbank mit `authn.select_session_tenant(digest, tenant_id)`: aktive Mitgliedschaft der Identität dieser Sitzung im gewünschten, aktiven Mandanten. Die Prüfung und das Binden sind eine einzige Anweisung. | MK-T19 |
| MK-22 | Scheitert die Prüfung (kein Mitglied, Mandant gesperrt, Mandant existiert nicht, Mitgliedschaft entfernt), lautet die Antwort 404 `NOT_FOUND`, in Text und Antwortzeit gleich für alle vier Gründe (§06 «404 NOT_FOUND für fremde Ressourcen»). Die bisherige Bindung der Sitzung bleibt unverändert. | MK-T19, MK-T20 |
| MK-23 | Nach erfolgreicher Auswahl wird die Sitzungskennung erneuert (neuer Cookie-Wert, alter Wert widerrufen). Jede danach eintreffende Anfrage mit dem alten Wert endet mit 401; bereits authentisierte, laufende Anfragen enden mit ihrem bisherigen Kontext (MK-13). | MK-T21 |
| MK-24 | Die Auswahl wird als `session.tenant_selected` im gewählten Mandanten auditiert, mit `actor_ref` und ohne den zuvor aktiven Mandanten (kein Querverweis zwischen Mandanten im Audit). | MK-T22 |
| MK-25 | `GET /api/v1/me` listet nur Mitgliedschaften der eigenen Identität (aus `authn.resolve_identity`) und `active_tenant_id`. Die Antwort enthält keine Angaben zu Mandanten ohne eigene Mitgliedschaft. | MK-T23 |
| MK-26 | Ein Wert in `PUT /api/v1/me/tenant`, der keine UUID ist, ergibt 400 `INVALID_REQUEST`. Eine syntaktisch gültige, aber unbekannte UUID ergibt 404 wie in MK-22. | MK-T20 |

Entscheidungstabelle der Kontextbildung:

| Nachweis | Lookup-Ergebnis | Kontext | Antwort bei Mandantenroute |
|---|---|---|---|
| keiner | – | keiner | 401 |
| Bearer und Cookie zugleich | nicht ausgeführt | keiner | 401 (MK-06) |
| Bearer, Format ungültig | nicht ausgeführt | keiner | 401 |
| Bearer, Präfix unbekannt oder Digest falsch | 0 Zeilen oder Vergleich falsch | keiner | 401 |
| Bearer, Digest richtig, `usable=false` | Zeile | keiner | 401 |
| Bearer, Digest richtig, `usable=true` | Zeile | `TenantContext` | Route läuft, Scope-Prüfung folgt |
| Cookie, Sitzung unbekannt, abgelaufen oder widerrufen | 0 Zeilen | keiner | 401 |
| Cookie, Sitzung gültig, `tenant_id` leer | Zeile | `PreTenantContext` | 403 `TENANT_SELECTION_REQUIRED` |
| Cookie, Sitzung gültig, `tenant_id` gesetzt | Zeile | `TenantContext` | Route läuft, Rollenprüfung folgt |
| Lookup technisch gescheitert | Fehler | keiner | 503 (MK-10) |

## 7. Bindung an die Datenbanktransaktion

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-30 | Einziger Weg zu Mandantendaten ist `tenant_tx(pool, ctx: TenantContext)`. Der Helfer holt eine Verbindung, öffnet eine explizite Transaktion und führt als erste Anweisung `SELECT set_config('app.tenant_id', $1, true)` mit `str(ctx.tenant_id)` als Bindewert aus. | T05-13, MK-T24 |
| MK-31 | Der Rückgabewert von `set_config` wird mit dem gesendeten Wert verglichen. Bei Abweichung bricht die Transaktion ab. | MK-T24 |
| MK-32 | Der Kontext ist ausschliesslich transaktionsgebunden. Verboten sind `set_config(…, false)`, `SET` ohne `LOCAL`, `ALTER ROLE … SET app.tenant_id` und jede Voreinstellung des Parameters in Verbindungsoptionen. Eine statische Prüfung in der CI sucht diese Muster im Applikations- und Migrationscode. | T05-08, MK-T25 |
| MK-33 | Der Mandant wird nie in den SQL-Text eingesetzt. `SET LOCAL app.tenant_id = '<wert>'` ist deshalb nicht zulässig, weil `SET` keine Bindewerte annimmt (Datenmodell 6.1). Die Formulierung «`SET LOCAL` bzw. `set_config`» in §05 wird durch die Variante `set_config` erfüllt. | Review |
| MK-34 | Direkter Zugriff auf Pool, Engine oder Verbindung ausserhalb der drei Helfer `tenant_tx()`, `auth_call()` und `platform_tx()` ist per Lint-Regel verboten. Die Helfer liegen in einem einzigen Modul. | T05-13 |
| MK-35 | Eine Verbindung verlässt den Helfer nie. Es werden keine Verbindungen, Cursor oder träge ladenden Ergebnisobjekte an Aufrufer zurückgegeben, die nach dem Transaktionsende weiterlesen könnten. Ergebnisse werden innerhalb der Transaktion vollständig gelesen oder als begrenzter Datenstrom innerhalb derselben Transaktion ausgeliefert (Abschnitt 8.2). | MK-T26 |
| MK-36 | Jede Transaktion ist kurz. Während des Provideraufrufs und während der lokalen Klassifikation ist keine Transaktion offen (Datenmodell 6.1, Fallstrick 16). | Review, Metrik Transaktionsdauer |

Verbindungspool:

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-40 | Je DB-Funktionsrolle ein eigener Pool (Datenmodell 6.3, Variante A). Ein Pool wechselt die Rolle nie mit `SET ROLE`. | T05-36 |
| MK-41 | Eine zurückgegebene Verbindung trägt keinen Kontext. Das folgt aus MK-32 (Kontext erlischt bei COMMIT und ROLLBACK) und wird zusätzlich geprüft: In Test und Staging liest der Pool bei jeder Ausgabe einer Verbindung `current_setting('app.tenant_id', true)` und bricht ab, wenn der Wert weder NULL noch leer ist. In Produktion läuft dieselbe Prüfung als Stichprobe mit Alarm. (Annahme A4: Stichprobenrate wird in DB-06 festgelegt) Hinweis: asyncpg setzt bei Rückgabe die Sitzungseinstellungen zurück, der SQLAlchemy-Pool ruft standardmässig nur `rollback()` auf; ein sitzungsweit gesetzter Wert überlebt also je nach Treiber. Die Prüfung ist deshalb treiberunabhängig Pflicht. | T05-11, MK-T27 |
| MK-42 | Bricht eine Anfrage ab (Zeitüberschreitung, abgebrochene Task, Ausnahme), wird die Transaktion zurückgerollt, bevor die Verbindung in den Pool zurückgeht. Eine Verbindung in unklarem Zustand wird geschlossen statt zurückgegeben. | T05-12 |
| MK-43 | Ein vorgeschalteter Pooler ist nur im Transaktionsmodus zulässig und nur, wenn T05-11 mit diesem Pooler bestanden ist. Sitzungsweite Einstellungen sind dort ohnehin nicht nutzbar; der transaktionslokale Kontext hängt nicht davon ab. Das MVP plant ohne vorgeschalteten Pooler (Datenmodell 6.5 Nr. 4). | T05-11 |
| MK-44 | Beim Start prüft jeder Pool, dass seine Rolle weder `rolsuper` noch `rolbypassrls` besitzt und keine Objekte im Schema `app` besitzt. Schlägt die Prüfung fehl, startet der Dienst nicht. | T05-15, MK-T28 |

Zuordnung der Helfer:

| Helfer | Pool (Login-Rolle) | Kontext in der Transaktion | Erlaubter Aufrufer |
|---|---|---|---|
| `auth_call()` | `gw_app_auth` | keiner; nur `authn`-Funktionen als Punktabfrage | Auth-Schicht |
| `tenant_tx(ctx)` | `gw_app_data`, `gw_app_control`, `gw_app_audit` | `app.tenant_id` aus `TenantContext` | Routen und Dienste |
| `tenant_tx(ctx)` | `gw_job_maint` | `app.tenant_id` aus Job-`TenantContext` | Job-Runner |
| `platform_tx(pctx)` | `gw_app_provision` | keiner, ausser Zielmandant nach MK-63 | Plattform-Workflows |
| `platform_tx(pctx)` | `gw_job_maint` | keiner; nur Mandantenliste lesen (MK-50), `authn.purge_expired_sessions`, `maint.*`-Partitionsfunktionen | Job-Runner |

## 8. Hintergrundjobs, Exporte, Plattformvorgänge

### 8.1 Hintergrundjobs

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-50 | Ein Job arbeitet nie «über alle Mandanten» in einer Transaktion. Der Runner liest die Mandantenliste (Rolle `gw_maintenance`, Policy `tenants_list`) und öffnet je Mandant eine eigene Transaktion mit eigenem Job-`TenantContext`. Eine Transaktion, ein Mandant. | T05-32, MK-T29 |
| MK-51 | Der `tenant_id` eines Jobs stammt aus der Mandantenliste oder aus einer Jobzeile, die unter RLS im Kontext dieses Mandanten gelesen wurde. Er stammt nie aus einem Aufrufparameter, einer Umgebungsvariable, einem Dateinamen oder einer Nachricht, deren Inhalt eine Anfrage bestimmen konnte. | MK-T30 |
| MK-52 | Löst eine Anfrage einen Job aus (zum Beispiel Löschauftrag), schreibt die Anfrage eine Jobzeile in `tenant_tx(ctx)`. Der Runner findet die Zeile beim Durchlauf des Mandanten. Trägt ein Auslösesignal zusätzlich `job_id` und `tenant_id`, liest der Runner die Zeile im genannten Kontext nach; 0 Zeilen bedeuten Abbruch und Sicherheitsalarm. (Annahme A5: Jobs liegen im MVP in PostgreSQL, keine externe Warteschlange) | MK-T30 |
| MK-53 | Fehler bei Mandant A: Transaktion zurückrollen, Fehler ohne Inhalt protokollieren, mit Mandant B in neuer Transaktion und neuem Kontext fortfahren. Zustände aus dem Durchlauf von A (Zähler, Puffer, Dateihandles) werden vor B verworfen. | T05-32 |
| MK-54 | Ohne Kontext löscht oder ändert ein Job 0 Zeilen (Datenmodell 6.2). Ein Jobdurchlauf, der bei vorhandenen fälligen Daten 0 Zeilen meldet, gilt als Fehler und löst einen Alarm aus, nicht als Erfolg. | T05-26, MK-T31 |
| MK-55 | Jobs laufen mit festen Scopes je Jobart und nie mit den Rechten der Person, die sie ausgelöst hat. Der Auslöser steht als `actor_ref` im Auditereignis. | Review |

### 8.2 Exporte

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-56 | Ein Export (Audit, Nutzung) läuft vollständig in `tenant_tx(ctx)` des anfragenden Kontexts. Er hat keinen Parameter für den Mandanten. | T05-34, MK-T32 |
| MK-57 | Zeilen werden als `COPY (SELECT …) TO STDOUT` oder über einen serverseitigen Cursor innerhalb derselben Transaktion gelesen; die SELECT-Policies gelten dabei (Datenmodell 6.5 Nr. 13). Nach Transaktionsende wird nichts nachgeladen (MK-35). | T05-25 |
| MK-58 | Wird ein Export als Datei abgelegt (periodischer Auditexport nach ADR-006), bildet der Server den Ablageort aus `tenant_id` des Kontexts. Objektname und Verzeichnis enthalten keine vom Client gelieferten Bestandteile. Je Mandant ein eigener Namensraum. | MK-T33 |
| MK-59 | Der Abruf eines abgelegten Exports prüft den Mandanten über eine Registerzeile unter RLS, nicht über den Objektnamen. Eine Export-ID eines anderen Mandanten ergibt 404. (Die Registertabelle fehlt im Datenmodell, siehe Offene Punkte) | MK-T33 |
| MK-60 | Jeder Export wird als `audit.export` im selben Mandanten auditiert (Datenmodell 8.1). | MK-T32 |

### 8.3 Plattformvorgänge ohne Mandant (GAP-DATA-14)

| Nr. | Regel | Prüfung |
|---|---|---|
| MK-61 | Vorgänge ohne Mandantenbezug (Mandant anlegen, sperren, Legal Hold, Offboarding freigeben, Bereinigung abgelaufener Sitzungen, Bereitschaftsprüfung) laufen als `PlatformContext` (Betreiber-Workflow oder Job-Runner ohne `tenant_id`). Sie setzen `app.tenant_id` nicht; einzige Ausnahme ist MK-63. | MK-T34 |
| MK-62 | Ein `PlatformContext` kann `tenant_tx()` nicht aufrufen (MK-08). Mandantentabellen sind für ihn damit auf zwei Ebenen unerreichbar: Typprüfung in der App, 0 Zeilen bzw. fehlende Rechte in der DB. Ausgenommen ist nur der eng begrenzte Schreibzugriff im Zielmandanten nach MK-63. | MK-T34 |
| MK-63 | Braucht ein Plattform-Workflow mandantenbezogene Zeilen im Zielmandanten (Beispiel: erste Einladung beim Anlegen), setzt `platform_tx()` den Kontext ausschliesslich auf den Mandanten, der Gegenstand des autorisierten Vorgangs ist, und schreibt in derselben Transaktion ein `platform_events`-Ereignis. Der Zielmandant ist hier Ressource des Vorgangs, nicht Identitätsmerkmal des Betreibers. | MK-T35 |
| MK-64 | Plattformereignisse stehen in `platform_events`, nicht in `admin_events` eines Mandanten. Sie enthalten keine Mandantenkonfiguration und keine Anzeigenamen. | Review |
| MK-65 | Ein Supportzugriff auf Mandantendaten wird im MVP nicht angeboten. Es gibt keinen Weg, als Plattformbetreiber einen `TenantContext` zu erhalten. Die spätere Einführung braucht ein eigenes Modell mit Kundengenehmigung, Frist und Audit (§04 Rollen) und einen eigenen Architekturentscheid. | MK-T36 |
| MK-66 | Mandantenübergreifende Auswertungen entstehen nur aus Aggregaten, die je Mandant in eigener Transaktion gebildet wurden (§05 «Cross-Tenant Analytics nur aggregiert und autorisiert»). Es gibt keine Abfrage, die Zeilen mehrerer Mandanten in einer Transaktion liest. | Review |
| MK-67 | Datenmigrationen an Mandantenzeilen laufen je Mandant mit gesetztem Kontext. Die Migrationsrolle sieht unter `FORCE` sonst 0 Zeilen (Datenmodell 6.5 Nr. 6). | T05-14 |

## 9. Testmatrix

Bezug: T05 (Master v0.2 §09), Unterfälle T05-01 bis T05-38 des Datenmodells, T18 und T-SEC-14 des Threat Model. A und B sind synthetische Mandanten; die Testperson «P» ist Mitglied in A und in einem dritten Mandanten C, nicht in B. Alle Fälle laufen gegen echtes PostgreSQL mit den Laufzeitrollen. Stand aller Fälle: offen (erst mit Applikationscode prüfbar).

| ID | Fall | Erwartung | Regel | Bezug |
|---|---|---|---|---|
| MK-T01 | Schlüssel von A, Header `X-Tenant-Id: <B>` (auch Varianten `X-Tenant`, `X-Org-Id`, `Tenant`) | Antwort wie ohne Header; nur Daten von A; Header in keinem Log | MK-02, MK-03 | T05, T-SEC-14 |
| MK-T02 | Schlüssel von A, Query `?tenant_id=<B>` auf jeder GET-Route | 400 `INVALID_REQUEST` | MK-03 | T05 |
| MK-T03 | Schlüssel von A, Body mit zusätzlichem Feld `tenant_id: <B>` (auch verschachtelt und als doppelter JSON-Schlüssel) | 400 `INVALID_REQUEST`; keine Detektion, kein Provideraufruf | MK-03 | T05, T07 |
| MK-T04 | Schlüssel von A, Pfad mit Ressourcen-ID von B, je Route mit `{id}` | 404 `NOT_FOUND`, in Text und Antwortzeit wie eine nicht existierende ID | MK-07 | T05-33 |
| MK-T05 | Gültiger Schlüssel von A, im Schlüsseltext ein Abschnitt durch den entsprechenden Abschnitt eines Schlüssels von B ersetzt; je einmal mit alter und mit passend neu berechneter Prüfsumme | 401; kein Kontext für B | MK-04 | T05 |
| MK-T06 | Präfix eines Schlüssels von B mit Geheimnisteil eines Schlüssels von A, Prüfsumme passend neu berechnet (damit der Digest-Vergleich erreicht wird) | 401; Antwortzeit wie bei unbekanntem Präfix | MK-01 | T05-21 |
| MK-T07 | Gültiger Schlüssel von A und gültiges Sitzungs-Cookie von P (Mandant C) in derselben Anfrage | 401 | MK-06 | T05 |
| MK-T08 | ID-Token mit Claim, der Mandant B oder eine Gruppe von B nennt; P hat keine Mitgliedschaft in B | keine Mitgliedschaft, `GET /api/v1/me` zeigt B nicht | MK-05 | T05 |
| MK-T09 | Sitzung von P in A, Body verweist auf `policy_id`, `route_id`, `team_id` von B (Mutation) | 404 oder 400 nach Vertrag, nie Erfolg; keine Zeile in B verändert | MK-07 | T05-07 |
| MK-T10 | Unit-Test: `tenant_tx()` mit `None`, roher UUID, `PreTenantContext`, `PlatformContext` | Ausnahme vor dem ersten SQL | MK-08 | T05 |
| MK-T11 | Pool `auth` nicht erreichbar oder Zeitüberschreitung im Lookup | 503 `SERVICE_UNAVAILABLE`; kein Zugriff auf Pools `data`/`control`; kein Provideraufruf | MK-10 | T03 (sinngemäss), T06 |
| MK-T12 | Schlüssel widerrufen, Mitgliedschaft entfernt, Mandant gesperrt, jeweils zwischen zwei Anfragen | nächste Anfrage 401 bzw. 403 `TENANT_SELECTION_REQUIRED` | MK-11, MK-12 | T05 |
| MK-T13 | Sitzung von P ohne Auswahl ruft jede Mandantenroute auf | 403 `TENANT_SELECTION_REQUIRED`; kein `set_config` ausgeführt | MK-12 | T05 |
| MK-T14 | Sitzung von P an A gebunden; Mitgliedschaft in A wird entfernt | nächste Anfrage ohne Kontext, 403; keine Daten von A | MK-12 | T05 |
| MK-T15 | Eine Anfrage mit drei Transaktionen (Pools `data`, `audit`, `audit`); SQL-Mitschnitt | dreimal derselbe `tenant_id`; verschachtelter Aufruf mit anderem Mandanten wirft Ausnahme | MK-13, MK-14 | T05 |
| MK-T16 | Zwei parallele Anfragen von P: Wechsel A nach C und Lesen in A | Lesen liefert Daten von A oder 401, nie Daten von C unter A-Antwort | MK-15, MK-23 | T05-12 |
| MK-T17 | Parallele Anfragen von A und B mit gleichem Modell-Alias und gleichem Policy-Namen | je eigene Momentaufnahme und eigene Zähler | MK-16 | T18 |
| MK-T18 | `PUT /api/v1/me/tenant` mit API-Schlüssel; ohne CSRF-Token | 401 bzw. 403; Bindung unverändert | MK-20 | T06 |
| MK-T19 | P wählt B (keine Mitgliedschaft) | 404; Sitzung bleibt an A; kein Auditereignis in B | MK-21, MK-22 | T05 |
| MK-T20 | P wählt Zufalls-UUID, gesperrten Mandanten, Mandanten mit entfernter Mitgliedschaft; Wert ohne UUID-Form | dreimal 404 mit gleichem Text, Zeitverteilung nicht unterscheidbar; einmal 400 | MK-22, MK-26 | T05 |
| MK-T21 | P wählt C; danach Anfrage mit altem Cookie-Wert | 401 | MK-23 | T06 |
| MK-T22 | P wählt C; Audit in A und C lesen | genau ein `session.tenant_selected` in C, geschrieben mit dem nach MK-15 neu gebildeten Kontext; in A kein Hinweis auf C | MK-15, MK-24 | T05 |
| MK-T23 | `GET /api/v1/me` von P | genau A und C; keine Zählwerte oder Namen anderer Mandanten | MK-25 | T05 |
| MK-T24 | Integrationstest: SQL-Mitschnitt je Transaktion | erste Anweisung nach BEGIN ist `set_config` mit Bindewert; bei manipuliertem Rückgabewert Abbruch | MK-30, MK-31 | T05 |
| MK-T25 | Statische Prüfung: Testdatei mit `set_config(…, false)`, `SET app.tenant_id`, direktem Poolzugriff | CI schlägt fehl | MK-32, MK-34 | T05-13 |
| MK-T26 | Helfer gibt Cursor zurück, Aufrufer liest nach Transaktionsende | Fehler, keine Zeilen | MK-35 | T05-08 |
| MK-T27 | Poolgrösse 1; Anfragen A, B, A, ohne Kontext, B nacheinander; dazwischen bewusst sitzungsweit gesetzter Kontext | je nur eigene Zeilen; der Restkontext wird entweder vom Treiber bei der Rückgabe entfernt (asyncpg) oder von der Prüfung bei Verbindungsausgabe erkannt und führt zum Abbruch (SQLAlchemy-Pool); beide Treibervarianten testen | MK-41 | T05-11 |
| MK-T28 | Dienststart mit Login-Rolle, die `BYPASSRLS` besitzt | Start scheitert | MK-44 | T05-15 |
| MK-T29 | Retention-Job über A, B, C; bei B wird ein Fehler erzwungen | A und C korrekt verarbeitet, B unverändert, je eigene Transaktion mit eigenem Kontext | MK-50, MK-53 | T05-32 |
| MK-T30 | Auslösesignal mit `job_id` von A und `tenant_id` von B; Jobzeile mit manipuliertem Mandantenparameter | 0 Zeilen, Abbruch, Sicherheitsalarm; keine Zeile von A oder B verändert | MK-51, MK-52 | T05-34 |
| MK-T31 | Job mit absichtlich entferntem `set_config` | 0 betroffene Zeilen und Alarm, kein «Erfolg» | MK-54 | T05-26 |
| MK-T32 | Auditor von A exportiert Audit und Nutzung; Aufruf mit Query `tenant_id=<B>` | Export enthält nur Zeilen von A; Variante mit Query 400; `audit.export` in A | MK-56, MK-60 | T05-34 |
| MK-T33 | Abruf eines abgelegten Exports von B mit Sitzung von A über Export-ID und über geratenen Objektnamen | 404; kein direkter Objektzugriff möglich | MK-58, MK-59 | T05-34 |
| MK-T34 | Plattform-Workflow liest `policies`, `request_events`, `memberships` ohne Zielmandant | 0 Zeilen bzw. permission denied | MK-61, MK-62 | T05-01 |
| MK-T35 | Mandant anlegen mit erster Einladung | Zeilen nur im neuen Mandanten; ein `platform_events`-Eintrag in derselben Transaktion | MK-63 | T05 |
| MK-T36 | Suche im Code und in der OpenAPI-Datei nach einem Weg, als Betreiber einen `TenantContext` zu erzeugen | keiner vorhanden | MK-65 | T05 |

Abnahme: T05 gilt für diesen Teil als bestanden, wenn alle Fälle MK-T01 bis MK-T36 sowie T05-11 bis T05-13, T05-32 bis T05-34 des Datenmodells grün sind und jeder Fall in der CI gegen PostgreSQL läuft.

## 10. Annahmen und Änderungsvorschläge

| Kennung | Art | Inhalt | Begründung |
|---|---|---|---|
| A1 | Annahme | Kontext als explizite Abhängigkeit, `ContextVar` nur für Logfelder | explizite Weitergabe ist im Review sichtbar; eine globale Quelle könnte in Jobs einen alten Wert tragen |
| A2 | Annahme | Bearer und Cookie zugleich ergeben 401 | §06 und API-Vertrag regeln den Fall nicht; zwei Identitäten in einer Anfrage sind nicht eindeutig einem Mandanten zuzuordnen |
| A3 | Annahme | Kein Zwischenspeicher geprüfter Identitäten im MVP | Widerruf soll sofort wirken (§05 «Widerruf von Zugang sofort»); Kosten ist ein Punkt-Lookup je Anfrage |
| A4 | Annahme | Restkontext-Prüfung bei Verbindungsausgabe in Produktion als Stichprobe | volle Prüfung kostet einen Roundtrip je Transaktion; Wert in DB-06 messen |
| A5 | Annahme | Jobs werden im MVP in PostgreSQL geführt | §02 nennt keinen Warteschlangendienst; der Redis-kompatible Dienst ist «nur für Zähler» vorgesehen |
| A6 | Annahme | Demo D1 setzt nur die app-seitigen Kernregeln um | Charter-Demoschnitt D1 sieht SQLite und einen Mandanten vor; RLS ist dort nicht verfügbar |
| ÄV-1 | Änderungsvorschlag zu §05 | Wortlaut «`SET LOCAL` bzw. `set_config`» auf «`set_config(…, true)` mit Bindewert» einengen | `SET LOCAL` verlangt den Wert im SQL-Text; das widerspricht dem Verbot von dynamischem SQL im Kontextpfad (MK-33) |
| ÄV-2 | Änderungsvorschlag zum Datenmodell 6.1 | `tenant_tx()` nimmt ein `TenantContext`-Objekt statt einer rohen `tenant_id` | verhindert, dass eine UUID aus Client-Daten versehentlich als Kontext dient (MK-08) |
| ÄV-3 | Änderungsvorschlag zum Datenmodell 7 | `authn.select_session_tenant` prüft zusätzlich `idle_expires_at > now()` und den Status der Identität, wie `authn.resolve_session` | sonst kann eine im Leerlauf abgelaufene Sitzung zwischen Lookup und Auswahl noch gebunden werden (kleines Zeitfenster) |
| ÄV-4 | Änderungsvorschlag zum Datenmodell 7 | Auswahl und Erneuerung der Sitzungskennung als eine Funktion (neuer Digest als Parameter) | MK-23 verlangt die Erneuerung; mit den heutigen Funktionen braucht es drei Aufrufe (`create_session`, `select_session_tenant`, `revoke_session`), und `create_session` verlangt `authenticated_at` und `mfa`, die `resolve_session` nicht vollständig liefert |

## 11. Quellen (Abruf 15.12.2026)

- PostgreSQL 16, Konfigurationsfunktionen: `set_config(setting_name, new_value, is_local)` gilt bei `is_local = true` nur für die laufende Transaktion; `current_setting(name, missing_ok)` liefert bei `missing_ok = true` NULL statt eines Fehlers. https://www.postgresql.org/docs/16/functions-admin.html
- PgBouncer, Funktionsübersicht: `SET/RESET` und sitzungsweite Advisory Locks im Transaktionsmodus «Never». Die Seite nennt transaktionslokale Einstellungen nicht ausdrücklich; die Verträglichkeit ist deshalb über T05-11 nachzuweisen. https://www.pgbouncer.org/features.html
- SQLAlchemy 2.0, Connection Pooling: bei Rückgabe einer Verbindung ruft der Pool standardmässig `rollback()` auf (`pool_reset_on_return="rollback"`). https://docs.sqlalchemy.org/en/20/core/pooling.html
- Python-Dokumentation, `contextvars`: Kontextvariablen werden von `asyncio` unterstützt. Das genaue Verhalten bei der Erzeugung von Tasks stand auf der abgerufenen Seite nicht; Aussagen dazu sind UNVERIFIZIERT (Modellwissen) und der Grund für Annahme A1. https://docs.python.org/3/library/contextvars.html
- asyncpg, API-Referenz: bei Rückgabe an den Pool wird die Verbindung zurückgesetzt (`Connection.reset()`, Sitzungseinstellungen auf Standard, offene Transaktionen beendet). https://magicstack.github.io/asyncpg/current/api/index.html
- Alle Spike-Aussagen: übernommen aus dem Datenmodell (dortige Quellen Q3 bis Q7), hier nicht erneut geprüft.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Bearer und Cookie in derselben Anfrage (A2) | (a) 401; (b) Bearer hat Vorrang; (c) Cookie hat Vorrang | (a); im API-Vertrag ergänzen |
| 2 | Registertabelle für abgelegte Exporte fehlt im Datenmodell (MK-59) | (a) nur synchroner Export als Antwortstrom im MVP, keine Ablage für Kundenabruf; (b) Tabelle `exports` mit RLS | (a) für das MVP; (b) mit ADR-006 klären |
| 3 | Authentisierung der Plattformbetreiber und Entstehung des `PlatformContext` | eigener IdP-Mandant, getrennte Admin-Oberfläche oder nur Kommandozeile im Betriebsnetz | im Paket «Ersteinrichtung und Notfallzugang» festlegen; MK-61 bis MK-65 gelten unabhängig davon |
| 4 | ÄV-3 und ÄV-4 an den Track Datenmodell übergeben | Funktion anpassen oder zweistufig mit dokumentiertem Zeitfenster belassen | anpassen, vor DB-02 |
| 5 | Restkontext-Prüfung in Produktion (A4) und Lookup je Anfrage ohne Zwischenspeicher (A3) | immer, Stichprobe oder nur Test; Zwischenspeicher mit kurzer Frist | Messung in DB-06, danach Entscheid in ADR-005 |
| 6 | Zwei Browser-Tabs teilen den aktiven Mandanten (RISK-API-06) | hinnehmen mit dauerhafter Anzeige; oder Sitzung je Mandant | hinnehmen im MVP; Oberfläche prüft `active_tenant_id` vor jeder Mutation |
| 7 | Alle Tests dieses Dokuments sind ungeprüft, das Zusammenspiel mit Treiber und Pool ist nicht gemessen | – | Umsetzung in IAM-01 und DB-01 mit den Negativfällen zuerst (§12 «negative Tests zuerst») |
