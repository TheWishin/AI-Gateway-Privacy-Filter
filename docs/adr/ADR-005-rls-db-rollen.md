# ADR-005: Row-Level-Security und Datenbankrollen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 «Verbindliche Leitplanken», §02 «ADRs (vor Build)», §04 «Tenant Escape / IDOR», «Audit Tampering», «Rollen und Rechte», §05 «Tenant Enforcement», §08 «CI/CD», §10 T05, T12, T15; Charter §13 Demo-Schnitt D1

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | Dezember 2026 (Feinkonzept-Welle vor Gate 1) |
| Ticket | ARCH-01; Umsetzung DB-01, DB-02, DB-05, DB-06 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-004 (Hosting, PostgreSQL-Dienst), ADR-006 (Audit-Schreibrolle), ADR-007 (Zugangsdaten der DB-Rollen), ADR-008 (On-Prem-Datenbank); ADR-Kandidaten ADR-009 (Web-Session), ADR-021 (Basisversionen) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Datenbank-Architekt |
| Beteiligte Fachrollen | Chefarchitekt, Security Engineer, DevOps/Platform Engineer, QA/Test Engineer |
| Annahme durch | Chefarchitekt/PO; kein Entscheid des Auftraggebers nötig (Index `docs/adr/README.md`) |

## Kontext

Zu entscheiden ist, wie die Mandantentrennung in der Datenbank durchgesetzt wird und welche Datenbankrollen es gibt. Master v0.2 §05 macht dafür verbindliche Vorgaben (unten I-01 bis I-09). §04 nennt Tenant Escape als Risiko mit dem Nachweis «negative Cross-Tenant-Tests für jede Route», §10 T05 verlangt «kein Zugriff, keine Metadatenlecks» auch bei Poolwechsel, Jobs und Exporten.

Warum jetzt: Das Rollenmodell bestimmt Migrationen, Zugriffsschicht, CI und Installationspaket. Ausserdem setzt das Demo D1 (Charter §13) bis zum Abend des 15.12.2026 auf SQLite ohne RLS. Damit das Demo keine Zugriffswege ohne Mandant in das MVP vererbt, muss die Schnittstelle der Zugriffsschicht vorher feststehen.

Grundlagen, auf die dieser ADR sich stützt und die er nicht wiederholt:

| Dokument | Inhalt |
|---|---|
| `docs/architecture/datenmodell-und-mandantentrennung.md` (im Folgenden «Datenmodell») | DDL, Rollen-Bootstrap 5.2, Policies 6.2, Rollen 6.3, Rechtematrix 6.4, 19 Fallstricke 6.5, Testfälle T05-01 bis T05-44; Spike gegen PostgreSQL 16.15 mit gut 100 Prüfschritten |
| `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (im Folgenden «Mandantenkontext») | Regeln MK-01 bis MK-67, Kontexttypen, `tenant_tx()`, Pools, Jobs, Exporte, Testfälle MK-T01 bis MK-T36 |
| `docs/quality/suiten/mandantentrennung-datenbank.md` (im Folgenden «Suite») | Testgruppen `DBI-CAT`, `DBI-MX`, `DBI-POOL`, `DBI-JOB`, `DBI-META`, `DBI-BYP`, `DBI-SELF` |

Verpflichtende Invarianten aus Master v0.2 (Nummerierung nur in diesem ADR):

| Nr. | Invariante | Quelle |
|---|---|---|
| I-01 | RLS `ENABLE` und `FORCE` | §05 Tenant Enforcement |
| I-02 | App-DB-Rollen weder Owner noch `BYPASSRLS` | §05 |
| I-03 | Migration über getrennte Rolle | §05 |
| I-04 | Mandantenkontext innerhalb jeder Transaktion aus verifizierter Identität, nie Clientwert | §05, §01 P02, Leitplanken |
| I-05 | Fehlender Kontext → kein Zugriff | §05 |
| I-06 | Pooling und Background-Jobs explizit testen | §05, T05 |
| I-07 | Getrennte Audit-Schreibrolle ohne UPDATE/DELETE | §05, §04 Audit Tampering |
| I-08 | Retention über eng begrenzte Maintenance-Rolle | §05 |
| I-09 | App-Autorisierung zusätzlich zur DB; RLS ersetzt keine Scopes; zusammengesetzte Fremdschlüssel | §05, §04 |

Randbedingungen: modularer Monolith (§02, ADR-001), Python mit SQLAlchemy/Alembic (Hypothese H1), Betriebsvarianten `shared`, `dedicated`, `onprem` (`docs/design/platform/ops/bereitstellungsvarianten.md`). ANNAHME: Treiber und Pool (asyncpg oder psycopg, mit oder ohne SQLAlchemy-Pool) sind noch offen und werden in DB-06 entschieden.

## Entscheidungstreiber

1. Deckung der Invarianten I-01 bis I-09 ohne Ausnahme.
2. Verteidigung in der Tiefe: Ein einzelner Programmierfehler (vergessener Filter, falsche ID) darf keine fremden Zeilen liefern.
3. Prüfbarkeit in der CI gegen echtes PostgreSQL (§08 «integration (echte Postgres RLS)»).
4. Gleiches Modell in allen Betriebsvarianten, auch offline (ADR-008, T15).
5. Betriebsaufwand und Verbindungsbedarf für Schweizer KMU-Mengen (viele kleine Mandanten).
6. Demo D1 bis zum 15.12.2026 abends lauffähig, ohne spätere Umbauten der Zugriffsschicht.

## Optionen

### Option A: Gemeinsame Datenbank, RLS mit `FORCE` und getrennten Funktionsrollen

Eine PostgreSQL-Datenbank für alle Mandanten. Jede Tabelle im Schema `app` hat `ENABLE` und `FORCE ROW LEVEL SECURITY`, eine restriktive Policy `tenant_guard` und permissive Policies je Rolle (Datenmodell 6.2). Objekte gehören `gw_owner`; Migrationen laufen über die Login-Rolle `gw_migrator`. Laufzeitzugriff nur über eng geschnittene Funktionsrollen mit eigener Login-Rolle und eigenem Pool. Der Kontext wird je Transaktion mit `set_config('app.tenant_id', $1, true)` aus einem `TenantContext` gesetzt. Zusätzlich zusammengesetzte Schlüssel `(tenant_id, id)` und App-Autorisierung.

- Vorteile: deckt I-01 bis I-09 direkt; drei unabhängige Mechanismen (Schlüssel, RLS, Rechte); im Spike gegen PostgreSQL 16.15 belegt (Datenmodell 1); eine Migration für alle Mandanten; Katalogprüfung macht Lücken maschinell sichtbar (Suite `DBI-CAT`).
- Nachteile: keine Grenze gegen beliebig ausführbares SQL, weil die App-Rolle den Kontextwert selbst setzen kann (Datenmodell 6.5 Nr. 5, Spike); sieben Login-Rollen (davon sechs mit Laufzeit-Pool, `gw_migrator` nur in der Deploy-Pipeline) erhöhen Verbindungszahl und Geheimnisverwaltung; `FORCE` macht Datenmigrationen und Support-Abfragen aufwendiger (Owner sieht 0 Zeilen); Superuser und Admin eines Managed-Dienstes umgehen RLS immer [S1].

Untervariante A2 (verworfen): eine Login-Rolle, die per `SET LOCAL ROLE` die Funktionsrolle wechselt. Weniger Verbindungen, aber eine SQL-Injection könnte die Rolle selbst wechseln (Datenmodell 6.3).

### Option B: Reine Anwendungsfilterung

Eine Datenbank, eine Anwendungsrolle (in der Regel Owner der Tabellen), Mandantentrennung allein durch `WHERE tenant_id = :ctx` in Repository oder ORM-Filter.

- Vorteile: einfachste Umsetzung; funktioniert mit jeder Datenbank, auch SQLite; keine Pool- und Rollenkomplexität; Fehlerbild ist für Entwickler vertraut.
- Nachteile: ein vergessener oder falscher Filter ist sofort ein Tenant Escape, ohne zweite Linie; Hintergrundjobs und Exporte haben keine Absicherung; Audit-Schutz nur durch Disziplin; verletzt I-01, I-02, I-05 (DB-seitig), I-07 und I-08. Für das MVP nicht zulässig ohne Änderung der Spezifikation.

### Option C: Schema oder Datenbank je Mandant

Je Mandant ein eigenes Schema (Auswahl über `search_path`) oder eine eigene Datenbank im selben Cluster.

- Vorteile: Daten eines Mandanten sind als Objekte getrennt; Offboarding als `DROP SCHEMA` bzw. `DROP DATABASE`; mandantenbezogener Export und Restore einfacher; bei Datenbank je Mandant bindet die Verbindung den Mandanten fest.
- Nachteile: Schema je Mandant ohne Rolle je Mandant ist keine DB-Grenze, `search_path` kommt wie bei Option B aus der App; mit Rolle je Mandant braucht es Pools je Mandant und damit viele Verbindungen; Migrationen laufen N-mal, ein Abbruch hinterlässt gemischte Schemastände; Katalog wächst mit jedem Mandanten; mandantenübergreifende Aggregate (§05) brauchen eine eigene Sammelstrecke. Die Spezifikation verlangt RLS ausdrücklich; die Option wäre eine Abweichung.

### Option D: Eigene Instanz je Mandant als Standard

Jeder Kunde erhält einen vollständigen Stack mit eigener Datenbankinstanz (heute Variante `dedicated` bzw. `onprem`).

- Vorteile: stärkste Trennung (physisch), kein geteilter Datenbankprozess; Wartungsfenster, Versionen und Schlüssel je Kunde; entspricht §02 «optional dedizierte Datenebene je Kunde» und §08 Variante B.
- Nachteile: Infrastruktur- und Betriebsaufwand je Kunde steigen um ein Vielfaches (Kosten siehe internes Dokument, nicht im Repo); Upgrades, Backups und Überwachung skalieren mit der Kundenzahl; für Pilotkunden mit wenigen Nutzern unverhältnismässig. Ersetzt die Invarianten nicht: Innerhalb der Instanz braucht es weiterhin Rollen, Audit-Schreibrolle und Kontext, weil Tests und Code sonst je Variante verschieden wären (`bereitstellungsvarianten.md` R-08).

## Trade-offs

| Kriterium | A: RLS + Rollen | B: nur App-Filter | C: Schema/DB je Mandant | D: Instanz je Mandant |
|---|---|---|---|---|
| Sicherheit und Invarianten | I-01 bis I-09 erfüllt; Grenze gegen Logikfehler, nicht gegen freies SQL | I-01, I-02, I-05, I-07, I-08 verletzt | stark nur mit Rolle und Pool je Mandant; RLS-Vorgabe nicht erfüllt | physisch am stärksten; Invarianten innerhalb weiterhin nötig |
| Datenschutz | Admins und Betreiber sehen ohne Kontext 0 Zeilen | jeder Fehler legt fremde Metadaten offen | gut, Restore je Mandant möglich | sehr gut |
| Aufwand und Komplexität | mittel: Policies, Rechtematrix, Pools, Katalogtests | niedrig | hoch: Migrationen und Pools je Mandant | niedrig im Code, hoch im Betrieb |
| Betrieb (SaaS und On-Prem) | ein Schema, eine Migration; On-Prem identisch | einfach | wächst mit der Mandantenzahl | wächst mit der Kundenzahl |
| Umkehrbarkeit | gut: Wechsel nach D ändert den Code nicht | Nachrüsten von RLS später teuer (Rollen, Rechte, Tests) | Rückweg auf gemeinsames Schema aufwendig | jederzeit als Variante ergänzbar |
| Demo D1 bis 15.12.2026 | nicht mit SQLite möglich | sofort möglich | nicht sinnvoll | nicht sinnvoll |

## Entscheid

1. **MVP und alle späteren Releases: Option A** mit getrennten Pools je Login-Rolle (keine Untervariante A2). Option D bleibt als Betriebsvariante bestehen und enthält Option A unverändert (RLS aktiv auch bei einem Mandanten). Option B wird nur als Übergangslösung im Demo D1 genutzt (Punkt 4). Option C wird verworfen: Sie bringt gegenüber A nur mit Rolle und Pool je Mandant echten Zusatzschutz, und genau das skaliert für viele kleine Mandanten nicht.
2. **Rollenmodell** wie Datenmodell 5.2, 6.3 und 6.4; die Namen sind ab jetzt verbindlich:

| Funktionsrolle (NOLOGIN) | Login-Rolle / Pool | Zweck | Invariante |
|---|---|---|---|
| `gw_owner` | `gw_migrator` (nur Deploy-Pipeline, nie im Laufzeitprozess) | besitzt Schemas und Objekte, führt Migrationen aus; unter `FORCE` 0 Datenzeilen | I-02, I-03 |
| `gw_data_plane` | `gw_app_data` | liest Konfigurations-Momentaufnahme | I-02 |
| `gw_control_plane` | `gw_app_control` | Admin-API, Audit lesen, `admin_events` anfügen (ohne UPDATE/DELETE) | I-02 |
| `gw_audit_writer` | `gw_app_audit` | `request_events`, `admin_events` nur INSERT; kein SELECT, UPDATE, DELETE auf Ereignistabellen; Zähler in `usage_daily`. `admin_events` fügen gemäss Datenmodell 6.4 auch Control Plane, Provisioner und Maintenance an; keine Rolle hat UPDATE auf Ereignistabellen, DELETE nur `gw_maintenance` | I-07 |
| `gw_auth_lookup` | `gw_app_auth` | nur `authn`-Funktionen, keine Tabellenrechte | I-04 |
| `gw_authn_definer` | keine | Owner der `authn`-Funktionen | – |
| `gw_maintenance` | `gw_job_maint` | Retention, Export, Reconciler, Offboarding; Löschen nur gemäss Policy (Frist, Legal Hold, laufendes Offboarding) | I-08 |
| `gw_provisioner` | `gw_app_provision` | Plattform-Workflows ohne Zugriff auf Mandantenkonfiguration | – |

3. **Regeln** (prüfbar, Kürzel R5-nn):

| Nr. | Regel | Invariante | Nachweis |
|---|---|---|---|
| R5-01 | Jede Tabelle und Partition im Schema `app` hat `ENABLE` und `FORCE`, auch globale Tabellen; globale Ausnahmen nur über die versionierte Ausnahmeliste der Suite | I-01 | `DBI-CAT-01`, `-02`, `DBI-SELF-01`, `-02` |
| R5-02 | Keine Rolle `gw_*` hat `SUPERUSER`, `BYPASSRLS` oder `CREATEROLE`; keine Laufzeitrolle besitzt Objekte oder ist Mitglied von `gw_owner`. Es gibt im Rollen-Bootstrap keine Rolle mit `BYPASSRLS`, auch nicht für Dumps | I-02 | `DBI-CAT-04`, `-05`, T05-15 |
| R5-03 | Jeder Pool prüft beim Start Rolle, `rolsuper`, `rolbypassrls`, Objektbesitz und `row_security = on`; bei Befund startet der Dienst nicht | I-02 | MK-44, MK-T28, `DBI-CAT-06` |
| R5-04 | `gw_migrator` ist nur in der Deploy-Pipeline bzw. im Installer verfügbar. Datenmigrationen an Mandantenzeilen laufen je Mandant mit gesetztem Kontext | I-03 | T05-14, MK-67 |
| R5-05 | Einziger Weg zu Mandantendaten ist `tenant_tx(pool, ctx: TenantContext)`. Erste Anweisung jeder Transaktion ist `SELECT app.enter_tenant($1)`: Die Funktion bricht ab, wenn bereits ein Kontext gesetzt ist (Restkontext), ruft `set_config('app.tenant_id', $1, true)` auf und vergleicht den Rückgabewert. Die Funktion trägt keine `SET`-Klausel für `app.tenant_id`, sonst stellt PostgreSQL den alten Wert beim Verlassen der Funktion wieder her [S4] | I-04, I-06 | MK-30, MK-31, MK-41, MK-T24, MK-T27 |
| R5-06 | `tenant_id` stammt nur aus der DB-Zeile, die über ein geprüftes Geheimnis erreicht wurde (`api_keys`, `web_sessions`). Header, Pfad, Query und Body bestimmen den Mandanten nie | I-04 | MK-01 bis MK-04, MK-T01 bis MK-T06 |
| R5-07 | Verboten: `set_config(…, false)`, `SET` ohne `LOCAL`, `SET LOCAL app.tenant_id = '<wert>'` (Wert im SQL-Text), Vorgabewerte an Rolle oder Datenbank, direkter Pool-Zugriff ausserhalb der drei Helfer | I-04 | MK-32 bis MK-34, `DBI-CAT-13`, MK-T25 |
| R5-08 | Fehlender Kontext: App wirft vor dem ersten SQL einen Programmfehler (500 ohne Detail, Alarm); DB liefert unabhängig davon 0 Zeilen bzw. RLS-Fehler | I-05 | MK-08, MK-09, T05-01, T05-02, MK-T10 |
| R5-09 | Eine Transaktion, ein Mandant. Jobs iterieren die Mandantenliste und öffnen je Mandant eine eigene Transaktion; ein Job mit 0 betroffenen Zeilen bei fälligen Daten ist ein Fehler. Mandantenübergreifende Auswertungen entstehen nur aus Aggregaten, die je Mandant in eigener Transaktion gebildet wurden (§05 «Cross-Tenant Analytics nur aggregiert und autorisiert») | I-06, I-08 | MK-50 bis MK-54, MK-66, `DBI-JOB-01`, `-06` |
| R5-10 | Während Klassifikation und Provideraufruf ist keine Transaktion offen; Timeouts je Rolle | I-06 | MK-36, Datenmodell 6.5 Nr. 16 |
| R5-11 | Zusammengesetzte Schlüssel und Fremdschlüssel `(tenant_id, …)` zwischen Mandantentabellen; keine Sequenzen | I-09 | `DBI-CAT-11`, `-12`, T05-07 |
| R5-12 | App-Autorisierung (Scopes, Rollen) läuft vor jedem Zugriff und unabhängig von RLS | I-09 | Suite Autorisierungsmatrix, T06 |
| R5-13 | Serverprotokoll ohne Bind-Parameter (`log_parameter_max_length = 0`, auch bei Fehlern); DB-Fehlertexte erreichen den Client nie | T08, T05-39 | `DBI-CAT-14`, `DBI-META-10` |

4. **Demo D1 gegenüber MVP** (Entscheidungstabelle):

| Element | Demo D1 (SQLite, ein Demo-Administrator, ein Mandant) | MVP (PostgreSQL) | Restrisiko im Demo |
|---|---|---|---|
| Tabellen mit `tenant_id` | ja, in allen mandantenbezogenen Tabellen, PK `(tenant_id, id)` (Datenmodell 13.1); ein fester Demo-Mandant, ID aus der Server-Konfiguration, bei der Initialisierung angelegt | ja | keines zusätzlich |
| Zugriffsschicht | Repository-Klassen mit Pflichtparameter `ctx: TenantContext` in jeder Methode (nicht rohe `tenant_id`, siehe W3); jede Anweisung enthält `tenant_id = ?` als Bindewert aus `ctx`; gleiche Schnittstelle wie im MVP | gleiche Schnittstelle, Implementierung über `tenant_tx()` | ein vergessener Filter wird von keiner DB-Schicht abgefangen; mit einem Mandanten folgenlos, im MVP durch RLS abgedeckt |
| Kontextquelle | Sitzung des Demo-Administrators bzw. `api_keys.tenant_id` nach Digest-Vergleich (MK-01 bis MK-03, MK-08, MK-13) | MK-01 bis MK-67 | keines zusätzlich |
| Fehlender Kontext | Programmfehler vor dem ersten SQL (R5-08, App-Teil) | App und DB | nur App-Ebene |
| RLS `ENABLE`/`FORCE` | entfällt, SQLite bietet keine Zeilenrichtlinien (Dokumentation nennt kein solches Merkmal) [S3] | R5-01 | keine zweite Linie |
| Rollentrennung | entfällt; SQLite kennt kein GRANT/REVOKE, nur Dateirechte [S3] | R5-02 bis R5-04 | Prozess kann alle Tabellen lesen und ändern |
| Zusammengesetzte Fremdschlüssel | ja; `PRAGMA foreign_keys = ON` bei jeder Verbindung, weil der Vorgabewert 0 ist (Prüfung unten) | R5-11 | wird der PRAGMA vergessen, greifen FKs nicht; Unit-Test prüft ihn |
| Audit nur anfügen | Repository ohne Update-/Delete-Methode für Ereignisse; Trigger `BEFORE UPDATE/DELETE … RAISE(ABORT)` | Rolle `gw_audit_writer` (R5-02, ADR-006) | Trigger ist mit Dateizugriff entfernbar (Prüfung unten); kein Integritätsnachweis |
| Pool, Jobs, Exporte | ein Prozess, keine Retention-Jobs, kein Pool-Test | R5-05, R5-09, `DBI-POOL`, `DBI-JOB` | Pool- und Job-Fehler im Demo nicht prüfbar |
| Tests | Unit-Test: jede Repository-Methode verlangt `TenantContext`, jede SQL-Anweisung enthält den Mandantenfilter; Test für PRAGMA und Audit-Trigger | Suite vollständig, MK-T01 bis MK-T36 | T05 ist mit dem Demo nicht erfüllt |
| Daten | nur synthetisch, kein produktiver Betrieb (Charter §13) | Pilot nach Freigabe | gering, weil keine echten Daten |

Prüfung zum Demo am 15.12.2026 (Einmalskript, Python-Standardbibliothek, nicht im Repo; Befehl `python3 -I -` mit In-Memory-Datenbank, SQLite 3.53.1): Ereigniszeile in Mandant A mit Verweis auf eine Route, die nur in B existiert → `IntegrityError FOREIGN KEY constraint failed`; UPDATE und DELETE auf `request_events` mit Trigger → `IntegrityError append-only`; `DROP TRIGGER` auf derselben Verbindung → OK, danach DELETE → OK; `PRAGMA foreign_keys` auf neuer Verbindung → `0`.

5. **PostgreSQL-Version:** technische Untergrenze 16 (Datenmodell 5.1: `GRANT … WITH INHERIT FALSE, SET TRUE`). Die Zielversion legt nicht dieser ADR fest, sondern ADR-004 (Angebot des Hosters) zusammen mit dem Kandidaten ADR-021. Die CI prüft auf der Zielversion; bis dahin gilt die Annahme der Suite (16 im Merge-Gate, 17 im Nightly).

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Spike Datenmodell | T05-01 bis T05-10, T05-14 bis T05-31, T05-35 bis T05-38, T05-41 bis T05-44 gegen PostgreSQL 16.15 | Datenbank-Architekt | DB-08 | erfüllt am 14.12.2026 laut Datenmodell 1; Skripte nicht im Repo, Wiederholung auf Zielversion offen |
| Katalog und Matrix | `DBI-CAT`, `DBI-MX`, `DBI-BYP` grün, Merge-Gate ab S1 | QA/Test Engineer | DB-01, DB-05, QA-DBI-01 | offen |
| Pool und Restkontext (T05) | `DBI-POOL-01` bis `-12`, MK-T24, MK-T27 grün; `app.enter_tenant` erkennt absichtlich gesetzten Sitzungskontext | Datenbank-Architekt | DB-02, DB-06, QA-DBI-02 | offen |
| Jobs und Exporte (T05) | `DBI-JOB-01` bis `-12`, MK-T29 bis MK-T33 grün | QA/Test Engineer | DB-12, AUD-01 | offen |
| Kontext aus Identität (T05) | MK-T01 bis MK-T23 grün | Security Engineer | IAM-01 | offen |
| Wirksamkeit der Tests | `DBI-SELF-01` bis `-10`: jede Sabotage wird rot | Security Engineer | QA-DBI-01 | offen |
| Hosting | gewählter PostgreSQL-Dienst erlaubt Rollen-Bootstrap ohne Superuser-Laufzeitrolle und `log_parameter_max_length = 0` | DevOps/Platform Engineer | ADR-004, OPS-01 | offen |
| Demo D1 | Unit-Tests der Zugriffsschicht, PRAGMA und Audit-Trigger grün | QA/Test Engineer | D1-09 (Datenmodell 13) | offen; Grundverhalten SQLite geprüft am 15.12.2026 (oben) |

Neubeurteilung, wenn: (a) der Hoster nach ADR-004 das Rollenmodell nicht zulässt; (b) `DBI-POOL` Restkontext zeigt, der sich mit dem gewählten Treiber nicht beheben lässt; (c) die Verbindungszahl der sechs Laufzeit-Pools die Grenze des Dienstes überschreitet (dann neuer ADR zu A2 oder vorgeschaltetem Pooler im Transaktionsmodus, MK-43).

## Konsequenzen

**Positiv:** Ein vergessener Filter, eine fremde ID oder ein Job ohne Kontext führt zu 0 Zeilen statt zu einem Leck. Betreiber und Migrationsrolle sehen ohne Kontext keine Mandantendaten. Code und Tests sind in `shared`, `dedicated` und `onprem` gleich.

**Negativ und Restrisiken:** RLS schützt nicht gegen beliebiges SQL als App-Rolle (RISK-DATA-01) und nicht gegen Superuser oder Admin des Datenbankdienstes (RISK-DATA-02). Im Monolithen hält ein Prozess die Zugangsdaten mehrerer Rollen (RISK-DATA-07). Das Demo D1 hat keine DB-seitige Trennung (Tabelle oben).

**Folgearbeiten:** Rollen-Bootstrap getrennt von Alembic; `tenant_tx()`, `auth_call()`, `platform_tx()` in einem Modul; Funktion `app.enter_tenant`; Lint-Regeln; Soll-Datei der Rechte und Ausnahmeliste; Runbook «RLS-Incident» (§08); Anpassungen der Konzeptdokumente gemäss Abschnitt «Widersprüche».

### Sicherheits- und Datenschutzfolgen

| Thema | Folge |
|---|---|
| Vertrauensgrenze | Datenbank bleibt eigener Vertrauensbereich (§02); der Mandant überquert die Grenze nur als Bindewert aus einem geprüften Kontext |
| Datenflüsse | keine neuen; keine Textpayloads in der DB (§05), Audit nur Allowlist-Metadaten |
| Betreiberzugriff | ohne Kontext 0 Zeilen; Supportzugriff im MVP nicht angeboten (MK-65); Break-Glass nur über Cluster-Admin mit Protokoll |
| Logging | keine Bind-Parameter im Serverprotokoll (R5-13); Kontextwert nie im SQL-Text, damit nicht in `pg_stat_activity` (`DBI-META-09`) |
| Metadatenlecks | Zeitverhalten und globale Grössen bleiben dokumentierte Grenzen (Suite 8, ÄV-1 dort) |
| Demo | nur synthetische Daten, ein Mandant; kein Cross-Tenant-Risiko, aber kein Nachweis für T05 |

### Kosten- und Betriebsfolgen

Qualitativ; Zahlen siehe internes Dokument, nicht im Repo.

| Thema | Folge |
|---|---|
| Verbindungen | bis zu sechs Laufzeit-Pools statt einem (`gw_job_maint` nur im Job-Runner, `gw_migrator` nie im Laufzeitprozess); Mindestgrössen klein halten; Grenze des Dienstes in DB-06 prüfen |
| Geheimnisse | sieben Login-Zugangsdaten (sechs Laufzeitrollen und Migrator) im Secret Store mit Rotation (ADR-007) |
| CI | echtes PostgreSQL als Service-Container; Budget der Suite rund dreieinhalb Minuten im Merge-Gate, Summe der Gruppenbudgets ohne `DBI-SELF` (Suite 3, Annahme dort) |
| Migrationen | Datenmigrationen je Mandant mit Kontext; Owner-Prüfabfragen liefern unter `FORCE` 0 Zeilen |
| Betrieb und Support | Fehlersuche ohne Datensicht ist aufwendiger; Runbook «RLS-Incident» nötig |
| Backups | physische Backups bevorzugt; logischer Dump nur mit Cluster-Admin (keine `BYPASSRLS`-Rolle im Bootstrap) |
| On-Prem (ADR-008) | Installer führt den Rollen-Bootstrap als Cluster-Admin aus; danach verwaltet der Kunde die Admin-Zugangsdaten |
| Managed-Dienst (ADR-004) | Rollenattribute, Parameter und Erweiterungsrechte je Anbieter sind UNVERIFIZIERT (Modellwissen) und vor der Wahl zu prüfen |

## Verträglichkeit mit anderen ADRs

| ADR | Verträglichkeit |
|---|---|
| ADR-006 Auditintegrität | ADR-005 liefert die Schreibrolle `gw_audit_writer` (nur INSERT auf Ereignistabellen) und die Löschung nur über `gw_maintenance` innerhalb der Policy (Frist, Legal Hold). Export je Mandant unter Kontext (MK-56 bis MK-58). Den Integritätsmechanismus entscheidet ADR-006 (Rechte und Trigger plus signierte Checkpoints und Export, dort E1 bis E5). Abgleich mit `docs/adr/ADR-006-auditintegritaet.md` E1: Rollennamen stimmen überein. ADR-006 E1 Nr. 1 nennt für `gw_audit_writer` nur INSERT auf `request_events`; Datenmodell 6.4 und dieser ADR geben zusätzlich INSERT auf `admin_events` (kein Widerspruch zur Invariante, aber bei DB-01 zu bereinigen). ADR-006 E1 Nr. 3 engt `gw_maintenance` weiter ein (INSERT nur `reconciled`, DELETE nur versiegelte und exportierte Fenster); dieser ADR übernimmt diese Einengung. ADR-006 behandelt `usage_daily` ausdrücklich nicht als Audit und stützt damit die Auslegung zu W5. |
| ADR-008 Offline-Deployment | On-Prem nutzt den PostgreSQL-Container aus dem Bundle mit identischem Bootstrap, identischen Policies und Rollen; RLS bleibt bei einem Mandanten aktiv (`bereitstellungsvarianten.md` R-08). RLS braucht keinen externen Dienst und ist offline-tauglich (T15). Gegenüber dem Datenbank-Admin des Kunden schützt RLS nicht; das ist bei Daten des Kunden hinnehmbar, die Auditintegrität gegenüber diesem Admin regelt ADR-006. |
| ADR-004 Hosting | Validierungspunkt «Hosting» oben |
| ADR-007 Schlüsselmanagement | Zugangsdaten der sechs Laufzeit-Login-Rollen und des Migrators |
| ADR-009 (Kandidat) Web-Session | `web_sessions` nur über `authn`-Funktionen, falls PostgreSQL gewählt wird |

## Widersprüche zu vorhandenen Konzeptdokumenten

| Nr. | Dokument und Stelle | Widerspruch | Auflösung in diesem ADR |
|---|---|---|---|
| W1 | `docs/architecture/datenmodell-und-mandantentrennung.md` 6.1, Skizze `tenant_tx(pool, tenant_id: UUID)` | nimmt eine rohe UUID statt eines Kontextobjekts | ADR übernimmt ÄV-2 des Mandantenkontexts: `tenant_tx(pool, ctx: TenantContext)`; Skizze im Datenmodell anpassen |
| W2 | `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` MK-30, MK-41, Annahme A4 | erste Anweisung ist dort `set_config`; Restkontext-Prüfung in Produktion nur als Stichprobe | erste Anweisung ist `app.enter_tenant($1)` mit Restkontext-Prüfung bei jeder Transaktion ohne zusätzlichen Roundtrip; Kosten in DB-06 messen. MK-30, MK-T24 und A4 anpassen |
| W3 | `docs/architecture/datenmodell-und-mandantentrennung.md` 13.1 «Durchsetzung» und 13.3 Nr. 4 | Demo-Repository verlangt eine rohe `tenant_id` als Pflichtparameter | auch im Demo `ctx: TenantContext` (gleiche Schnittstelle wie MVP, MK-08); die Demo-Mandanten-ID bleibt Server-Konfiguration; Abschnitt 13 anpassen |
| W4 | `docs/architecture/architekturvalidierung.md` 4.2, Diagramm «Rolle gw_maint» und «Rolle gw_control» | Rollennamen weichen ab (dort als Platzhalter gekennzeichnet) | verbindlich `gw_job_maint`/`gw_maintenance` und `gw_app_control`/`gw_control_plane` |
| W5 | Datenmodell 6.4 (`gw_audit_writer` mit UPDATE auf `usage_daily`) gegenüber Master v0.2 §05 «Audit-Schreibrolle ohne UPDATE/DELETE» | Wortlaut der Spezifikation schliesst jedes UPDATE aus | Auslegung: Die Invariante gilt für Ereignistabellen (`request_events`, `admin_events`). `usage_daily` ist ein Aggregat; das Hochzählen in derselben Transaktion wie `completed` hält Ereignis und Zähler atomar. Änderungsvorschlag an §05: «ohne UPDATE/DELETE auf Audit-Ereignissen». Alternative siehe Offene Punkte |
| W6 | Master v0.2 §05 «`SET LOCAL` bzw. `set_config`» | `SET LOCAL` verlangt den Wert im SQL-Text | Änderungsvorschlag (deckt sich mit ÄV-1 im Mandantenkontext): nur `set_config(…, true)` mit Bindewert; durch das «bzw.» der Spezifikation gedeckt, daher keine Abweichung |

Keine Widersprüche bestehen zu `docs/design/platform/ops/bereitstellungsvarianten.md` (R-08, Demo ausdrücklich keine Variante), zur D1-Abgrenzung in Mandantenkontext (A6) und Suite (Abschnitt 1, OP-8 Option a) sowie zur Versionsannahme der Suite (Abschnitt 2 Nr. 1, A4: 16 im Merge-Gate, Zielversion über ADR-021).

## Quellen

1. [S1] PostgreSQL 16, Row Security Policies: Superuser und Rollen mit `BYPASSRLS` umgehen RLS immer; Owner umgehen RLS, ausser mit `FORCE ROW LEVEL SECURITY`; ohne Policy gilt Default-Deny. https://www.postgresql.org/docs/16/ddl-rowsecurity.html, Abruf 15.12.2026
2. [S2] PostgreSQL 16, `set_config(setting_name, new_value, is_local)`: bei `is_local = true` nur für die laufende Transaktion. https://www.postgresql.org/docs/16/functions-admin.html, Abruf 15.12.2026
3. [S3] SQLite, «SQL Features That SQLite Does Not Implement»: GRANT und REVOKE nicht implementiert, nur Dateirechte des Betriebssystems; Zeilenrichtlinien werden nirgends als Merkmal genannt (Fehlen von RLS: UNVERIFIZIERT (Modellwissen), durch die Seite nicht ausdrücklich belegt). https://www.sqlite.org/omitted.html, Abruf 15.12.2026
4. [S4] PostgreSQL 16, `CREATE FUNCTION`: Hat eine Funktion eine `SET`-Klausel, bleibt ein `SET LOCAL` derselben Variablen innerhalb der Funktion auf die Funktion beschränkt; der vorherige Wert wird beim Verlassen wiederhergestellt. https://www.postgresql.org/docs/16/sql-createfunction.html, Abruf 15.12.2026
5. Übernommen aus dem Datenmodell, hier nicht erneut geprüft: Quellen Q1 und Q3 bis Q9 (GRANT-Optionen ab 16, asyncpg, PgBouncer, `pg_dump`, `COPY`, Logging, Partitionen), Abruf 14.12.2026.
6. Verhalten von SQLite (FK-Vorgabewert, Trigger): eigene Prüfung vom 15.12.2026, siehe Entscheid Punkt 4.

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| D1-09 (Datenmodell 13, ergänzt) | SQLite-Schema mit `tenant_id`, Demo-Mandant, Repository mit Pflicht-`TenantContext`, PRAGMA, Audit-Trigger | Gate 1 | Unit-Tests der D1-Zeile «Tests» grün |
| DB-01 | Rollen-Bootstrap, Alembic-Baseline mit Policies und Rechten nach R5-01, R5-02 | IAM-01, ADR-004 | `DBI-CAT` grün auf Zielversion |
| DB-02 | `tenant_tx()`, `app.enter_tenant`, Pools je Login-Rolle, Start-Selbsttest, Lint-Regeln | DB-01 | MK-T24, MK-T25, MK-T27, MK-T28 grün |
| DB-05 | Katalog-Wächter in CI | DB-01 | `DBI-SELF-01` bis `-07` werden rot |
| DB-06 | Treiber, Pool, Verbindungsbudget, Kosten von `app.enter_tenant` | DB-02 | dokumentiertes Messergebnis |
| DOC-ADR005-01 (Vorschlag) | W1 bis W4 in den Konzeptdokumenten nachführen; Änderungsvorschläge W5, W6 an die Spezifikation | Gate 1 | Dokumente konsistent |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Zielversion von PostgreSQL | 16, 17 oder 18 je nach Hoster (Datenmodell 15 Nr. 10) | mit ADR-004/ADR-021 entscheiden; Spike auf Zielversion wiederholen |
| 2 | Zähler `usage_daily` unter `gw_audit_writer` (W5) | (a) beibehalten, Spezifikation präzisieren; (b) eigene Rolle mit eigener Transaktion, verliert Atomarität | (a) |
| 3 | `app.enter_tenant` gegenüber reinem `set_config` (W2) | (a) Funktion mit Restkontext-Prüfung; (b) `set_config` plus Stichprobe | (a), falls DB-06 keinen messbaren Nachteil zeigt |
| 4 | Rollenfähigkeiten des Managed-Dienstes | je Anbieter prüfen | vor dem Entscheid zu ADR-004 |
| 5 | Logischer Dump für Kundenexporte oder Migrationen zwischen Varianten | (a) nur physische Backups; (b) eng verwahrte Dump-Rolle mit `BYPASSRLS` ausserhalb des Bootstraps | (a); (b) nur mit eigenem ADR |

Kein Punkt erfordert einen Entscheid des Auftraggebers.
