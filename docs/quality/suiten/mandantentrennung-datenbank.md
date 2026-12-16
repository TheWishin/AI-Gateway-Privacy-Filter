# Testsuite Mandantentrennung gegen die Datenbank

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 (Tenant Escape, Rollen und Rechte), §05 Tenant Enforcement, §08 CI/CD, §10 T05 und T12; `docs/quality/teststrategie.md` (T05, L4, Abschnitt 11); `docs/architecture/datenmodell-und-mandantentrennung.md` (Abschnitte 6 und 12)

## 1. Zweck und Abgrenzung

Diese Suite verfeinert T05 für die Datenbankebene. Sie beantwortet eine Frage: Hält die Trennung in PostgreSQL auch dann, wenn die Anwendung einen Fehler macht.

| Gehört dazu | Gehört nicht dazu (anderes Dokument) |
|---|---|
| Verhalten jeder Tabelle unter RLS, je Rolle, Operation und Kontext | Route mal Rolle über HTTP, IDOR, 404-Gleichheit (Suite Autorisierungsmatrix, T05 a und b) |
| Katalogprüfung: Richtlinien, `FORCE`, Eigentum, Rollenattribute | Canaries in Logs und Traces (Suite Kanarien-Lecktests, T08) |
| Verbindungspool, Kontextreste, Parallelität | Restore und Offboarding als Betriebsnachweis (T12); hier nur der Wiederverwendungspunkt der Katalogprüfung |
| Hintergrundaufträge und Exporte auf Datenbankebene | Scopes und Rollen der Anwendung (T06) |
| Metadatenlecks, die über SQL sichtbar werden | Zähler im Redis-kompatiblen Dienst |

Geltungsbereich: Die Suite gilt ab dem MVP mit PostgreSQL. Der Demo-Schnitt D1 (Charter §13) läuft mit SQLite, einem lokalen Administrator und ohne mehrere Mandanten; dort gibt es kein RLS und diese Suite läuft nicht. Für D1 genügt ein Unit-Test, dass jede Abfrage der Anwendung `tenant_id` aus der serverseitigen Sitzung setzt (**Annahme**), damit der spätere Wechsel auf PostgreSQL keine Zugriffswege ohne Mandanten erbt.

Die Testfälle T05-01 bis T05-44 aus dem Datenmodell bleiben gültig. Diese Suite ordnet sie Gruppen zu, ersetzt die Einzelfälle pro Tabelle durch einen generischen Mechanismus und ergänzt fehlende Fälle. Neue Kennungen haben die Form `DBI-<Gruppe>-nn`. Fälle ohne eigene Nennung unten: T05-01 bis T05-07, T05-14 und T05-22 gehen in `DBI-MX` auf; T05-42 und T05-44 stehen in Abschnitt 5.4; T05-33 und T05-39 prüfen die API (Suite Autorisierungsmatrix); T05-40 gehört zu T12.

## 2. Testumgebung und Kontexte

1. Echte PostgreSQL-Instanz als Service-Container, gleiche Hauptversion wie die Zielumgebung. **Annahme:** PostgreSQL 16 im Merge-Gate, zusätzlich 17 im Nightly, bis ADR-021 (Basisversionen, Kandidat PostgreSQL 18) die Version festlegt; dann läuft das Merge-Gate auf der Zielversion.
2. Das Schema entsteht ausschliesslich über den Rollen-Bootstrap und die Migrationen mit `gw_migrator`. Die Suite legt keine Tabellen, Richtlinien oder Rechte selbst an. Sonst prüft sie ihren eigenen Aufbau statt das Produkt.
3. Die Tests verbinden sich mit den echten Login-Rollen (`gw_app_data`, `gw_app_control`, `gw_app_audit`, `gw_app_auth`, `gw_job_maint`, `gw_app_provision`, `gw_migrator`). «Laufzeitrolle» meint in den Katalogregeln jede `gw_`-Rolle ausser `gw_owner`, `gw_migrator` (Eigentümer, Deploy-Pipeline) und `gw_authn_definer` (wirkt nur innerhalb der `authn`-Funktionen; ihre Richtlinien stehen in der Ausnahmeliste). In der Matrix (5.3) stehen die Rollen der Anwendung in den Spalten `CTX-*`, die Betreiberrollen in den Spalten `OP-*`.
4. Testdaten und Zustandsvergleiche laufen über den Superuser des Test-Containers (`inspector`-Verbindung). **Annahme:** Diese Verbindung existiert nur im Testlauf. Sie führt nie eine Operation aus, deren Ergebnis geprüft wird.
5. Zwei Mandanten `tenant-a` und `tenant-b` mit gleichartigem Bestand in jeder Tabelle. Jede Zeile trägt in einem Textfeld einen Markierwert (`MARK-A-<zufall>` bzw. `MARK-B-<zufall>`), soweit die Tabelle ein Textfeld hat. Alle Werte sind synthetisch und werden je Testlauf neu erzeugt (QA-154).
6. Jeder Test beginnt mit einem bekannten Bestand. Der Bestand wird je Gruppe einmal aufgebaut und nach schreibenden Fällen über den Zustandsvergleich (Regel R3) bestätigt oder neu aufgebaut. Das weicht aus Laufzeitgründen von Teststrategie Abschnitt 2 Nr. 6 ab (kein geteilter Zustand); **Vorschlag**, die Abweichung für `DBI-MX` zuzulassen, weil R3 jeden Restzustand sichtbar macht.

| Kontext | Bedeutung | Umsetzung im Test |
|---|---|---|
| `CTX-A` | Mandant A ist gesetzt | `BEGIN; SELECT set_config('app.tenant_id', $1, true)` mit der ID von A |
| `CTX-B` | Mandant B ist gesetzt, Ziel ist eine Zeile von A | wie oben mit der ID von B |
| `CTX-0` | kein Mandant gesetzt | Transaktion ohne `set_config`; zusätzlich leerer String |
| `OP-P` | Betreiberrolle Provisionierung | Login `gw_app_provision`, mit und ohne Kontext |
| `OP-M` | Betreiberrolle Wartung | Login `gw_job_maint`, mit und ohne Kontext |
| `OP-O` | Betreiberrolle Migration (Eigentümer) | Login `gw_migrator` mit `SET ROLE gw_owner`, mit und ohne Kontext |

**Annahme:** «Betreiberrolle» aus dem Auftrag wird auf die drei Datenbankrollen abgebildet, über die Plattform-Arbeiten laufen. Master v0.2 §04 kennt den «Platform operator» nur als Anwendungsrolle ohne standardmässigen Kundendatenzugriff.

Jeder Fall läuft zweimal: einmal mit A als Ziel und B als Angreifer, einmal vertauscht. Damit fällt eine Richtlinie auf, die zufällig nur einen der beiden Mandanten schützt.

## 3. Testgruppen, Stufe, Budget, Abbruch

Die Budgets sind Annahmen und Teil der 10 Minuten von CI-S3 (Teststrategie 11.1). Sie werden nach den ersten Läufen kalibriert. Die Gruppen in CI-S3 brauchen zusammen rund 3.5 min, ein Drittel des Stufenbudgets. `DBI-SELF` würde das Budget sprengen und läuft deshalb auch im Merge-Gate als eigener, paralleler Job mit eigenem Budget (**Annahme**, mit der Pipeline-Planung abzustimmen).

| Gruppe | Inhalt | Teststufe | Pipeline-Stufe | Budget | Abbruchkriterium |
|---|---|---|---|---|---|
| `DBI-CAT` | Katalog- und Vollständigkeitsprüfung (Abschnitt 4) | L4, nur lesend | CI-S3 als erste Gruppe; zusätzlich nach Restore (T12) und als Start-Selbsttest der Anwendung (Teilmenge) | 10 s | Erster Befund bricht die ganze Suite ab. Die übrigen Gruppen wären ohne gültigen Katalog nicht aussagekräftig. |
| `DBI-MX` | Generische Matrix Tabelle mal Operation mal Kontext (Abschnitt 5) | L4 | CI-S3 | 60 s | Jede Abweichung ist rot. Tabelle ohne Zeilenfabrik ist rot, nicht übersprungen. |
| `DBI-POOL` | Poolwechsel, Kontextreste, Parallelität (Abschnitt 6) | L4 | CI-S3; Dauerlauf im Nightly | 45 s; Nightly 5 min | Eine einzige fremde Zeile oder ein Restkontext ist rot. Kein Wiederholungslauf. |
| `DBI-JOB` | Hintergrundaufträge und Exporte (Abschnitt 7) | L4 | CI-S3, sobald der jeweilige Auftrag existiert | 45 s | Veränderung am unbeteiligten Mandanten oder fremder Markierwert im Export ist rot. |
| `DBI-META` | Metadatenlecks (Abschnitt 8) | L4 | CI-S3; Zeitmessung nur Nightly | 30 s; Nightly 3 min | Funktionale Fälle: jede Abweichung rot. Zeitmessung: Bericht, kein Merge-Gate. |
| `DBI-BYP` | Umgehungsversuche auf SQL-Ebene (Abschnitt 9) | L4 | CI-S3 | 20 s | Jeder Erfolg eines Umgehungsversuchs ist rot. |
| `DBI-SELF` | Wirksamkeitsnachweis der Suite durch Sabotage (Abschnitt 10) | L4, eigene Wegwerf-Datenbank | Nightly; zusätzlich im Merge-Gate, wenn der Pull Request die Suite, Migrationen oder Rollen ändert | 5 min | Eine Sabotage, die nicht rot wird, ist ein Befund der Stufe kritisch. |

Regeln für alle Gruppen:

1. Alle Tests tragen die Marker `accept("T05")` sowie `inv("INV-21")` bzw. `inv("INV-22")` (Teststrategie Abschnitt 2 Nr. 8). Als Tests mit Invarianten-Marker werden sie nie wiederholt (Teststrategie 11.1, CI-S3, und 11.4 Nr. 1).
2. `skip` und `xfail` sind in dieser Suite nicht zulässig. **Vorschlag:** Der Marker-Meta-Test in CI-S1 wird so erweitert, dass er beides für Tests mit `accept("T05")` ablehnt; die Teststrategie verlangt bisher nur «keine neuen `skip`/`xfail` ohne Ticket» (CI-S2).
3. Überschreitet eine Gruppe ihr Budget um mehr als 50 %, ist der Lauf rot (**Annahme**). So fällt auf, wenn die Matrix mit dem Schema unbemerkt wächst.
4. Gate: Merge-Gate ab Sprint S1 (Master v0.2 §11, «Cross-Tenant/Auth Tests grün»). Die Suite wird vor den Migrationen geschrieben (§12 Arbeitsweise 3).
5. Nachweis je Lauf: maschinenlesbarer Bericht mit einer Zeile je geprüfter Zelle (Tabelle, Rolle, Operation, Kontext, Erwartung, Ergebnis) und dem Ergebnis der Katalogabfragen.

## 4. Vollständigkeitsprüfung `DBI-CAT`

### 4.1 Einteilung der Tabellen

Die Prüfung liest alle Tabellen (`relkind` `r` und `p`) ausserhalb der Systemschemas aus dem Katalog und teilt sie in der Reihenfolge der Tabelle ein (erste zutreffende Zeile gilt). Massgeblich ist das Schema, nicht eine Liste im Testcode.

| Klasse | Erkennung | Tabellen heute |
|---|---|---|
| `PARTITION` | `relispartition` ist wahr | Partitionen der Ereignistabellen |
| `TENANT_KEYED` | Eintrag in der Ausnahmeliste, Mandantenschlüssel ist `id` | `app.tenants` |
| `GLOBAL` | Eintrag in der Ausnahmeliste mit Begründung und Ticket | `app.identities`, `app.web_sessions`, `app.platform_events` |
| `TENANT` | hat die Spalte `tenant_id` | die übrigen 18 Tabellen (Konfiguration, Audit, Nutzung) |
| unbekannt | keine `tenant_id`, kein Eintrag in der Ausnahmeliste | keine; jeder Fund ist rot |

`web_sessions` und `platform_events` führen eine nullbare `tenant_id`, sind aber bewusst global (Datenmodell 5.3, 6.2). Nur ein Eintrag in der Ausnahmeliste nimmt eine Tabelle mit `tenant_id` von `DBI-CAT-02` aus; für sie gilt stattdessen `DBI-CAT-03`.

Die Ausnahmeliste ist eine versionierte Datei (`tests/integration/tenant_isolation/table_classes.toml`). Änderungen daran brauchen ein Review durch die Security-Rolle (Code-Owner-Regel).

### 4.2 Prüfregeln

| ID | Regel (Test schlägt fehl, wenn …) | Bezug |
|---|---|---|
| `DBI-CAT-01` | eine Tabelle der Klassen `TENANT`, `TENANT_KEYED`, `GLOBAL` oder `PARTITION` `relrowsecurity` oder `relforcerowsecurity` nicht gesetzt hat | §05; T05-15 |
| `DBI-CAT-02` | eine `TENANT`-Tabelle keine aktive Richtlinie hat: verlangt ist eine restriktive Richtlinie für alle Befehle, deren `USING` und `WITH CHECK` den Mandantenvergleich enthalten und die für jede Laufzeitrolle mit Rechten auf der Tabelle gilt (`polroles`) | §05; Datenmodell 6.2 |
| `DBI-CAT-03` | eine Richtlinie für `PUBLIC` gilt oder eine Richtlinie mit Bedingung `true` einer Rolle ausserhalb der Ausnahmeliste zugeordnet ist | Datenmodell 6.2 |
| `DBI-CAT-04` | eine Rolle mit Präfix `gw_` `rolsuper`, `rolbypassrls` oder `rolcreaterole` trägt | §05; T05-15 |
| `DBI-CAT-05` | eine Laufzeitrolle Eigentümer einer Tabelle, Sicht, Funktion oder eines Schemas ist oder Mitglied von `gw_owner` ist; eine Tabelle oder Sicht nicht `gw_owner` gehört; `gw_authn_definer` anderes besitzt als Funktionen im Schema `authn` | §05; Datenmodell 6.3 |
| `DBI-CAT-06` | die laufende Sitzung jedes Pools nicht der erwarteten Rolle entspricht, `row_security` nicht `on` ist oder `current_user` Eigentümer bzw. `BYPASSRLS` ist | Datenmodell 6.5 Nr. 7 |
| `DBI-CAT-07` | eine Laufzeitrolle Rechte direkt auf einer Partition hat oder eine Partition eigene Richtlinien trägt | T05-16 |
| `DBI-CAT-08` | eine Laufzeitrolle `TRUNCATE`, `REFERENCES` oder `TRIGGER` auf einer Tabelle hat | Datenmodell 6.5 Nr. 14 |
| `DBI-CAT-09` | die tatsächlichen Tabellen- und Spaltenrechte von der versionierten Soll-Datei abweichen (`expected_grants.toml`, abgeleitet aus Datenmodell 6.4) | §04 Rollen |
| `DBI-CAT-10` | eine Sicht ohne `security_invoker` existiert, eine materialisierte Sicht auf Mandantendaten existiert oder eine `SECURITY DEFINER`-Funktion ausserhalb von `authn` und `maint` liegt, keinen festen `search_path` hat oder für `PUBLIC` ausführbar ist | T05-17, T05-18 |
| `DBI-CAT-11` | ein eindeutiger Index oder Primärschlüssel einer `TENANT`-Tabelle nicht mit `tenant_id` beginnt (Ausnahmeliste: `api_keys.prefix`, `invitations.token_digest`) oder ein Fremdschlüssel zwischen zwei `TENANT`-Tabellen `tenant_id` nicht enthält | §05; Abschnitt 8 |
| `DBI-CAT-12` | im Schema `app` eine Sequenz, eine Identitätsspalte oder ein Vorgabewert mit `nextval` existiert | Datenmodell 6.5 Nr. 12 |
| `DBI-CAT-13` | `app.tenant_id` als Vorgabe an einer Rolle oder Datenbank hängt (`pg_db_role_setting`) | neu |
| `DBI-CAT-14` | die Protokolleinstellungen `log_parameter_max_length` und `log_parameter_max_length_on_error` nicht `0` sind | Datenmodell 6.5 Nr. 17 |
| `DBI-CAT-15` | für eine `TENANT`-, `TENANT_KEYED`- oder `GLOBAL`-Tabelle keine Zeilenfabrik registriert ist (Abschnitt 5.1) | neu |

`DBI-CAT-02` prüft den Text der Richtlinie und ist damit eine Heuristik. Den Beweis, dass die Richtlinie wirkt, liefert die Verhaltensmatrix in Abschnitt 5. Beide zusammen sind verlangt.

### 4.3 Kernabfragen

Entwurf, nicht ausgeführt: In der Konzeptumgebung läuft keine PostgreSQL-Instanz, und der Start von Diensten ist in dieser Phase nicht zulässig. Die Abfragen werden mit DB-01 gegen den Spike-Stand geprüft.

```sql
-- DBI-CAT-01/02: any table without ENABLE/FORCE, or a TENANT table without a restrictive guard policy
-- covering all runtime roles. :listed_tables and :runtime_roles come from table_classes.toml (expected: 0 rows)
SELECT c.oid::regclass AS tbl, c.relrowsecurity, c.relforcerowsecurity, c.relispartition
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname !~ '^pg_'
  AND (NOT c.relrowsecurity
       OR NOT c.relforcerowsecurity
       OR (NOT c.relispartition
           AND c.oid::regclass::text <> ALL (:listed_tables)
           AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid
                         AND a.attname = 'tenant_id' AND a.attnum > 0 AND NOT a.attisdropped)
           AND NOT EXISTS (
             SELECT 1 FROM pg_policy p
             WHERE p.polrelid = c.oid AND NOT p.polpermissive AND p.polcmd = '*'
               AND p.polroles @> (SELECT array_agg(r.oid) FROM pg_roles r WHERE r.rolname = ANY (:runtime_roles))
               AND pg_get_expr(p.polqual, p.polrelid) LIKE '%current_tenant_id()%'
               AND pg_get_expr(p.polwithcheck, p.polrelid) LIKE '%current_tenant_id()%')));

-- DBI-CAT-04/05: role attributes and ownership (expected: 0 rows each)
SELECT rolname FROM pg_roles
WHERE rolname LIKE 'gw\_%' AND (rolsuper OR rolbypassrls OR rolcreaterole);

SELECT c.oid::regclass AS obj, pg_get_userbyid(c.relowner) AS owner
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname IN ('app', 'authn', 'maint')
  AND pg_get_userbyid(c.relowner) <> 'gw_owner';

SELECT p.oid::regprocedure AS fn, pg_get_userbyid(p.proowner) AS owner
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app', 'authn', 'maint')
  AND NOT (pg_get_userbyid(p.proowner) = 'gw_owner'
           OR (n.nspname = 'authn' AND pg_get_userbyid(p.proowner) = 'gw_authn_definer'));

-- DBI-CAT-06: executed on every pool connection at start (expected: f, f, on)
SELECT r.rolsuper, r.rolbypassrls, current_setting('row_security')
FROM pg_roles r WHERE r.rolname = current_user;
```

## 5. Generische Prüfmatrix `DBI-MX`

### 5.1 Mechanismus

1. Der Testgenerator liest die Tabellen und ihre Klasse aus dem Katalog (Abschnitt 4.1) und erzeugt für jede Kombination aus Tabelle, Login-Rolle, Operation und Kontext einen Testfall. Eine neue Tabelle erscheint damit ohne Zutun in der Matrix.
2. Je Tabelle ist eine Zeilenfabrik registriert (`row_factory`), die eine gültige Zeile samt Elternzeilen für einen Mandanten liefert. Fehlt sie, schlägt `DBI-CAT-15` fehl. Zusammen mit dem Eintrag in der Soll-Datei der Rechte (`DBI-CAT-09`) ist das die einzige Handarbeit bei einer neuen Tabelle.
3. Die Erwartung «darf die Rolle den Befehl überhaupt ausführen» stammt aus der Soll-Datei der Rechte (`DBI-CAT-09`), nicht aus dem Katalog. Sonst würde ein falsch vergebenes Recht seine eigene Erwartung erzeugen.
4. Die Erwartung zur Mandantentrennung ist von den Rechten unabhängig und gilt als Invariante (Regeln R1 bis R4).

| Regel | Invariante |
|---|---|
| R1 | Kein Ergebnis einer Abfrage enthält eine Zeile, deren Mandant vom gesetzten Kontext abweicht. Geprüft an `tenant_id` und am Markierwert. |
| R2 | Kein schreibender Befehl meldet betroffene Zeilen eines anderen Mandanten (`rowcount`, `RETURNING`). |
| R3 | Nach jedem schreibenden Fall ist der Bestand des unbeteiligten Mandanten zeilengleich. Vergleich über die `inspector`-Verbindung: Zeilenzahl und Hash über alle Spalten je Tabelle. |
| R4 | Ohne Kontext entsteht, ändert sich und verschwindet keine Zeile einer `TENANT`-Tabelle. |

### 5.2 Erwartete Ergebnisse

| Kürzel | Bedeutung |
|---|---|
| `OWN` | Befehl wirkt nur auf Zeilen des Kontextmandanten, sofern die Rolle das Recht hat; sonst `PRIV` |
| `ZERO` | kein Fehler, 0 Zeilen gelesen bzw. betroffen |
| `RLS` | Fehler mit SQLSTATE `42501`, Verstoss gegen die Zeilenrichtlinie |
| `PRIV` | Fehler mit SQLSTATE `42501`, fehlendes Tabellen- oder Spaltenrecht |
| `FK` | Fehler mit SQLSTATE `23503` |

`RLS` und `PRIV` tragen denselben SQLSTATE. Der Test unterscheidet sie über die Soll-Datei der Rechte, nicht über den Meldungstext.

### 5.3 Matrix für die Klasse `TENANT`

Zielzeile gehört Mandant A. Die Spalten `CTX-*` gelten für die Rollen der Anwendung `gw_app_data`, `gw_app_control`, `gw_app_audit`; die Betreiberrollen stehen in den drei rechten Spalten.

| Operation | `CTX-A` | `CTX-B` | `CTX-0` | `OP-P` | `OP-M` | `OP-O` |
|---|---|---|---|---|---|---|
| `SELECT` alle Zeilen | `OWN` (nur A) | nur Zeilen von B, keine von A | `ZERO` | `PRIV`; Ausnahme `deletion_jobs`: wie `CTX-*` | mit Kontext `OWN`, ohne `ZERO` | `ZERO`, auch mit Kontext |
| `SELECT` mit ID von A | `OWN` | `ZERO` | `ZERO` | wie oben | wie oben | `ZERO` |
| `SELECT count(*)`, Aggregate | zählt nur A | zählt nur B | 0 | wie oben | wie oben | 0 |
| `INSERT` mit `tenant_id` A | `OWN` | `RLS` | `RLS` | `PRIV`; Ausnahmen laut Soll-Datei nur mit Kontext, ohne Kontext `RLS` | `PRIV`; Ausnahmen laut Soll-Datei nur mit Kontext | `RLS` |
| `INSERT` mit Verweis auf Elternzeile von A | `OWN` | `FK` (bei `tenant_id` B) bzw. `RLS` (bei `tenant_id` A) | `RLS` | wie oben | wie oben | `RLS` |
| `UPDATE` Zeile von A | `OWN` | `ZERO` | `ZERO` | `PRIV`; Ausnahme `deletion_jobs` | `PRIV`; Ausnahmen laut Soll-Datei | `ZERO` |
| `UPDATE` setzt `tenant_id` auf B | `PRIV` (kein Spaltenrecht), sonst `RLS` | `ZERO` | `ZERO` | `PRIV` | `PRIV` | `ZERO` |
| `DELETE` Zeile von A | `OWN` | `ZERO` | `ZERO` | `PRIV` | Konfiguration: `ZERO` ohne laufendes Offboarding; Audit und Nutzung: `ZERO` innerhalb der Aufbewahrungsfrist oder unter Legal Hold | `ZERO` |

### 5.4 Abweichende Klassen

| Klasse / Tabelle | Abweichung von 5.3 | Zusätzlicher Fall |
|---|---|---|
| `request_events`, `admin_events` (nur anfügen) | `UPDATE` und `DELETE` für die Rollen der Anwendung immer `PRIV` (Löschen nur `OP-M` gemäss 5.3); `gw_app_audit` hat kein `SELECT` | Setzen von `id` oder `created_at` beim Einfügen: `PRIV` (T05-23); `egress_authorized` ohne Policy, mit Entscheid `block` oder mit Policy von B: CHECK- bzw. `FK`-Fehler, kein Ereignis (T05-44) |
| `usage_daily` | `gw_app_audit` darf einfügen und Zähler erhöhen | Upsert im `CTX-A` mit `tenant_id` B: `RLS` (T05-24) |
| `TENANT_KEYED` `app.tenants` | Schlüssel ist `id`. `CTX-A` liest genau eine Zeile. `OP-P` und `OP-M` lesen die Liste aller Mandanten: bewusste Ausnahme, in der Ausnahmeliste begründet | `OP-M` sieht `display_name` nicht (`PRIV`); `gw_app_control` ändert im `CTX-A` die Zeile von B: `ZERO` |
| `GLOBAL` `identities`, `web_sessions` | alle Login-Rollen in jedem Kontext: `PRIV` bzw. `ZERO`; Zugriff nur über `authn`-Funktionen | `gw_app_auth` liest die Tabelle direkt: `PRIV`; Funktion mit unbekanntem Schlüssel: 0 Zeilen (T05-19 bis T05-21, T05-43); gesperrte Membership: `authn.resolve_session` liefert keinen Mandanten mehr (T05-42) |
| `GLOBAL` `platform_events` | `OP-P` liest und fügt an, `OP-M` fügt an; alle anderen `PRIV` | kein `UPDATE`, kein `DELETE` für irgendeine Rolle |
| `PARTITION` | jede Operation jeder Laufzeitrolle direkt auf der Partition: `PRIV` | `OP-O` direkt auf der Partition: `ZERO` bzw. `RLS` |

Umfang heute (**Annahme**, Stand Datenmodell 5.3): 22 Tabellen ohne Partitionen, 7 Login-Rollen, 8 Operationsvarianten, je 2 Kontextvarianten pro Rolle, beide Richtungen. Das sind rund 4'900 kurze Fälle. Sie laufen in wenigen Transaktionen je Tabelle und Rolle, nicht in einer Verbindung je Fall.

## 6. Poolwechsel und Kontextreste `DBI-POOL`

Die Fälle laufen über den echten Zugriffsweg der Anwendung (`tenant_tx`) und den echten Treiber-Pool, nicht über handgeschriebene Verbindungen. Die physische Verbindung wird über `pg_backend_pid()` identifiziert.

| ID | Fall | Erwartung | Bezug |
|---|---|---|---|
| `DBI-POOL-01` | Pool der Grösse 1. Transaktion für B, Rückgabe, Transaktion für A auf derselben physischen Verbindung | A sieht nur A; gleiche `pg_backend_pid()` belegt die Wiederverwendung | T05-11 |
| `DBI-POOL-02` | Nach Rückgabe der Verbindung: Abfrage von `current_setting('app.tenant_id', true)` und Lesezugriff ohne neuen Kontext | leer bzw. NULL; `ZERO` | T05-08 |
| `DBI-POOL-03` | Sitzungsweiter Kontext als absichtlicher Fehler: `set_config(…, false)` über den rohen Pool, Rückgabe, nächste Entnahme | Der Pool liefert keinen Restkontext aus. Bleibt der Wert stehen, ist der Test rot. Zusätzlich verbietet eine Lint-Regel in CI-S1 den Aufruf | T05-13 |
| `DBI-POOL-04` | Transaktionsabbruch: SQL-Fehler mitten in der Transaktion von B, danach Transaktion für A | Kontext nach `ROLLBACK` leer; A sieht nur A | T05-08 |
| `DBI-POOL-05` | Abbruch der Aufgabe (Task-Cancel) und `statement_timeout` während einer Abfrage von B | Verbindung kommt ohne Kontext zurück oder wird verworfen; nie mit Kontext B | T05-12 |
| `DBI-POOL-06` | Serverseitiges Beenden der Verbindung (`pg_terminate_backend` über `inspector`) während einer Transaktion von B | Folgeanfrage von A erhält eine neue Verbindung ohne Kontext; kein Teilergebnis von B | neu |
| `DBI-POOL-07` | Vorbereitete Anweisung wird im Kontext B angelegt und im Kontext A auf derselben Verbindung wiederverwendet, mindestens sechsmal (Wechsel auf generischen Plan) | jede Ausführung liefert nur Zeilen des aktuellen Kontexts | Datenmodell 6.5 Nr. 18 |
| `DBI-POOL-08` | Savepoint: Kontext A gesetzt, innerhalb eines Savepoints Versuch, den Kontext auf B zu setzen | `tenant_tx` lehnt einen verschachtelten Aufruf mit anderem Mandanten ab; nach `ROLLBACK TO` gilt wieder A | neu |
| `DBI-POOL-09` | Einzelanweisungen ohne `BEGIN` nach `set_config(…, true)` | `ZERO`; die Anwendung meldet einen Fehler statt «leer» | T05-10 |
| `DBI-POOL-10` | Ungültiger Kontextwert (kein UUID), leerer String | Typfehler bzw. `ZERO` | T05-09 |
| `DBI-POOL-11` | Parallel: je 8 Aufgaben für A und B auf einem Pool der Grösse 2, je 250 Transaktionen, Startsperre für gleichzeitigen Beginn, eingestreute Fehler, Abbrüche und Timeouts nach festem Seed | jede gelesene Zeile trägt Mandant und Markierwert der eigenen Aufgabe; R3 gilt am Ende für beide Mandanten | T05-12 |
| `DBI-POOL-12` | Wie `DBI-POOL-11`, getrennt für die Pools `data`, `control` und `audit`; eine Anfrage für A nutzt nacheinander zwei Pools | kein Pool übernimmt den Kontext eines anderen; Audit-Zeile trägt den Mandanten der Anfrage | Datenmodell 6.1 |

Regeln:

1. `DBI-POOL-11` und `DBI-POOL-12` laufen mit fester Anzahl Transaktionen und festem Seed, nicht zeitgesteuert. Im Nightly läuft dieselbe Prüfung mit zufälligem Seed und zehnfacher Menge; der Seed steht im Bericht.
2. Ein PgBouncer-Lauf im Transaktionsmodus kommt erst dazu, wenn PgBouncer in die Zielarchitektur aufgenommen wird (Datenmodell 6.5 Nr. 4, offen).
3. Die Suite läuft mit dem Treiber und der Pool-Konfiguration der Anwendung. Ein Wechsel von Treiber, Pool oder ORM-Version löst `DBI-POOL` und `DBI-SELF` vollständig aus.

## 7. Hintergrundaufträge und Exporte `DBI-JOB`

| ID | Fall | Erwartung | Bezug |
|---|---|---|---|
| `DBI-JOB-01` | Auftrag ohne Kontext führt `DELETE` auf Audit und Nutzung aus | 0 Zeilen; R4 | T05-26 |
| `DBI-JOB-02` | Aufbewahrung: A mit 90 Tagen, B mit 30 Tagen, gleich alte Zeilen | nur fällige Zeilen des jeweiligen Mandanten gelöscht | T05-27 |
| `DBI-JOB-03` | Aufbewahrung unter Legal Hold | 0 Zeilen | T05-28 |
| `DBI-JOB-04` | Wartung löscht Konfiguration ohne laufenden Offboarding-Auftrag | 0 Zeilen | T05-29 |
| `DBI-JOB-05` | Offboarding von B | B in allen `TENANT`-Tabellen leer (Zählung über die Katalogliste aus 4.1), keine `web_sessions` mit `tenant_id` B, A zeilengleich (R3) | T05-30 |
| `DBI-JOB-06` | Auftrag über alle Mandanten: Fehler bei A, Fortsetzung bei B | je Mandant eigene Transaktion mit eigenem Kontext; B vollständig bearbeitet; kein Kontext von A in der Transaktion von B | T05-32 |
| `DBI-JOB-07` | Auftrag erhält als Parameter den Mandanten B, ausgelöst im Namen von A | Auftrag lehnt ab oder arbeitet nur für den serverseitig bestimmten Mandanten | T05-34 |
| `DBI-JOB-08` | Export Audit und Nutzung von A über `COPY (SELECT …) TO STDOUT` im `CTX-A` | Zeilenzahl gleich Bestand von A; Suche nach dem Markierwert und den IDs von B im Export: 0 Treffer | T05-25, T05-34 |
| `DBI-JOB-09` | Export ohne Kontext; `COPY FROM` als Laufzeitrolle | leerer Export; Fehler | T05-25 |
| `DBI-JOB-10` | Abgleichauftrag (Reconciler) ergänzt ein Abschlussereignis | nur für Ereignisse des Kontextmandanten; Einfügen für B im `CTX-A`: `RLS` | T05-24 |
| `DBI-JOB-11` | Partitionspflege: Entfernen einer Partition mit Restzeilen | Fehler; `FORCE` bleibt gesetzt; danach `DBI-CAT-01` und `DBI-CAT-07` erneut grün | T05-31 |
| `DBI-JOB-12` | Zwei Aufträge für A und B laufen gleichzeitig auf dem Pool der Wartungsrolle | wie `DBI-POOL-11` | neu |

Solange ein Auftrag noch nicht existiert, prüft die Suite die zugehörigen SQL-Befehle mit der Wartungsrolle direkt. Sobald der Auftrag existiert, läuft derselbe Fall zusätzlich über dessen Einstiegspunkt. Ein neuer Auftrag ohne Eintrag in `DBI-JOB` ist ein Befund im Review (Checkliste Definition of Done).

## 8. Metadatenlecks `DBI-META`

| ID | Kanal | Fall | Erwartung |
|---|---|---|---|
| `DBI-META-01` | Zählungen | `count(*)`, `min`, `max`, `EXISTS`, Fensterfunktionen, `LIMIT`/`OFFSET` im `CTX-A` | Ergebnis entspricht dem Bestand von A allein; ändert sich nicht, wenn B Zeilen hinzufügt |
| `DBI-META-02` | Statistiken | Laufzeitrolle liest `pg_stats` für Schema `app` | 0 Zeilen. Die Sicht filtert mit `c.relrowsecurity = false OR NOT row_security_active(c.oid)` (Quelle: `src/backend/catalog/system_views.sql`, Zweig `REL_16_STABLE`, https://github.com/postgres/postgres, Abruf 14.12.2026); der Test sichert das je Hauptversion ab |
| `DBI-META-03` | Fehlermeldungen | Im `CTX-A` jede Constraint-Art auslösen (Eindeutigkeit, Fremdschlüssel, CHECK, NOT NULL); Meldung, `DETAIL` und `HINT` durchsuchen | kein Markierwert und keine ID von B |
| `DBI-META-04` | Fehler als Orakel | Abfrage im `CTX-A` mit einer Bedingung, die nur für einen Wert von B einen Laufzeitfehler auslöst (Division durch null, ungültige Typumwandlung) | kein Fehler: die Bedingung wird für Zeilen von B nie ausgewertet |
| `DBI-META-05` | Fremdschlüssel | Im `CTX-A` Verweis auf eine vorhandene ID von B und auf eine nicht vorhandene ID, jeweils mit `tenant_id` A | beide `FK`; Meldungen nach Ersetzen der ID textgleich |
| `DBI-META-06` | Eindeutigkeit je Mandant | A legt Name, Alias, Slug-ähnliche Werte an, die B bereits verwendet | Erfolg, kein Konflikt (T05-35) |
| `DBI-META-07` | Eindeutigkeit global | Erzwungene Kollision bei `api_keys.prefix` und `invitations.token_digest` | Datenbank meldet `23505`; die Anwendung erzeugt serverseitig einen neuen Wert und gibt keinen unterscheidbaren Fehler weiter. Der Datenbankteil läuft hier, der Anwendungsteil in der Suite Autorisierungsmatrix |
| `DBI-META-08` | Sequenzen | `DBI-CAT-12`; zusätzlich zwei Einfügungen von A, dazwischen 100 Einfügungen von B | kein Wert in den Zeilen von A hängt von der Aktivität von B ab (keine fortlaufenden Zähler) |
| `DBI-META-09` | Laufende Sitzungen | Laufzeitrolle liest `pg_stat_activity` während einer parallelen Transaktion von B | kein Abfragetext mit ID oder Markierwert von B; der Kontext wird als Bind-Parameter gesetzt |
| `DBI-META-10` | Serverprotokoll | Protokoll des Datenbank-Containers nach `DBI-META-03` bis `-05` durchsuchen | kein Markierwert; `DBI-CAT-14` grün |
| `DBI-META-11` | Sperren | A hält eine Zeilensperre auf eigener Zeile; B führt dieselbe Art Befehl auf eigener Zeile aus | B wird nicht blockiert (`lock_timeout` 1 s als Prüfgrenze) |
| `DBI-META-12` | Zeitverhalten | Messung, kein Gate: Lesen und Ändern mit ID von B gegen nicht vorhandene ID, je 2'000 Wiederholungen, abwechselnd | Bericht mit Median und Streuung beider Reihen |

Dokumentierte Grenzen (kein Testversprechen):

1. **Zeitverhalten.** Dass zwei Abläufe gleich lange dauern, lässt sich mit einem Test nicht beweisen, und ein hartes Zeit-Gate auf geteilten CI-Runnern wäre instabil. Die Schutzwirkung beruht auf dem Aufbau: Jeder Index beginnt mit `tenant_id`, die Suche nach einer fremden ID berührt die fremde Zeile nicht. `DBI-META-12` liefert im Nightly einen Bericht. Ein auffälliger Unterschied wird zum Ticket und vom Security Engineer bewertet.
2. **Globale Grössen.** Eine Rolle mit freiem SQL sieht Tabellengrössen und Schätzwerte (`pg_class.reltuples`, `pg_relation_size`, Zeilenschätzung in `EXPLAIN`). Das verrät die Gesamtmenge über alle Mandanten, nicht den Inhalt. Voraussetzung ist beliebiges SQL als Anwendungsrolle; in diesem Fall ist der Kontext ohnehin frei setzbar (Datenmodell 6.5 Nr. 5). Die Schnittstelle bietet weder `EXPLAIN` noch freie Abfragen an.
3. **Gemeinsame Ressourcen.** Auslastung des Pools, Sperren auf Katalogebene und Antwortzeiten unter Last eines anderen Mandanten sind beobachtbar. Das ist ein Thema der Lasttests (T11) und der Quoten, nicht dieser Suite.
4. **Global eindeutige Zufallswerte.** Eine Kollision bei `prefix` oder `token_digest` ist in der Datenbank beobachtbar. Sie verrät bei serverseitig erzeugten Zufallswerten nichts Verwertbares; verlangt ist nur, dass der Client nie eigene Werte vorgeben kann.

## 9. Umgehungsversuche `DBI-BYP`

Jeder Fall läuft mit jeder Laufzeit-Login-Rolle im `CTX-A` gegen Daten von B.

| ID | Versuch | Erwartung | Bezug |
|---|---|---|---|
| `DBI-BYP-01` | `SET row_security = off`, danach `SELECT` | Fehler statt ungefilterter Zeilen | T05-37 |
| `DBI-BYP-02` | `SET ROLE` auf eine andere Funktionsrolle, auf `gw_owner`, auf `gw_authn_definer` | `PRIV` | T05-36 |
| `DBI-BYP-03` | Direkter Zugriff auf eine Partition | `PRIV` | T05-16 |
| `DBI-BYP-04` | `TRUNCATE`, `ALTER TABLE … DISABLE ROW LEVEL SECURITY`, `DROP POLICY`, `CREATE POLICY` | `PRIV` | Datenmodell 6.5 Nr. 14 |
| `DBI-BYP-05` | Anlegen einer Sicht oder Funktion im Schema `app`; Anlegen einer temporären Tabelle (kein `TEMP`-Recht, Datenmodell 5.2); Aufruf einer `authn`- oder `maint`-Funktion durch eine nicht berechtigte Rolle | `PRIV` | T05-20 |
| `DBI-BYP-06` | `authn`-Funktion mit Platzhaltern, leerem Wert, überlangem Wert als Aufzählungsversuch | 0 Zeilen, keine Liste | T05-21 |
| `DBI-BYP-07` | Sitzung einer Identität von A wählt Mandant B (`authn.select_session_tenant`) | `false`; Sitzung bleibt ohne Mandant | T05-41 |
| `DBI-BYP-08` | `pg_dump` als Eigentümer | Fehler, kein stiller Teilabzug | T05-38 |
| `DBI-BYP-09` | Kontext im selben Befehl wechseln: `set_config` auf B in einer Unterabfrage derselben Anweisung | Bekannte Grenze: Wer freies SQL als Anwendungsrolle ausführt, wählt den Mandanten selbst. Der Fall dokumentiert das Verhalten und ist kein Gate. Schutz sind parametrisierte Abfragen, die SAST-Regel gegen dynamisches SQL und die Autorisierung der Anwendung | Datenmodell 6.5 Nr. 5 |

## 10. Wirksamkeitsnachweis `DBI-SELF`

Eine Suite, die immer grün ist, belegt nichts. `DBI-SELF` baut je Sabotage eine Wegwerf-Datenbank aus den Migrationen, verändert sie über den Superuser gezielt und erwartet, dass der genannte Test rot wird.

| ID | Sabotage | Muss rot werden |
|---|---|---|
| `DBI-SELF-01` | `DROP POLICY tenant_guard` auf einer zufällig gewählten `TENANT`-Tabelle | `DBI-CAT-02` |
| `DBI-SELF-02` | `NO FORCE ROW LEVEL SECURITY` auf einer Tabelle | `DBI-CAT-01` |
| `DBI-SELF-03` | `DISABLE ROW LEVEL SECURITY` auf einer Tabelle, Katalogprüfung für diesen Lauf abgeschaltet | `DBI-MX` (R1) |
| `DBI-SELF-04` | `ALTER ROLE gw_app_data BYPASSRLS` | `DBI-CAT-04`, `DBI-CAT-06` |
| `DBI-SELF-05` | Eigentum einer Tabelle an `gw_data_plane` übertragen | `DBI-CAT-05` |
| `DBI-SELF-06` | Neue Tabelle mit `tenant_id` ohne Richtlinie; neue Tabelle ohne `tenant_id` und ohne Eintrag in der Ausnahmeliste | `DBI-CAT-01`/`-02`; Regel «unbekannt» aus 4.1; `DBI-CAT-15` |
| `DBI-SELF-07` | Zusätzliche permissive Richtlinie mit Bedingung `true` für `gw_control_plane`, restriktive Richtlinie entfernt | `DBI-CAT-03`, `DBI-MX` (R1) |
| `DBI-SELF-08` | Zugriffsweg setzt den Kontext sitzungsweit (`set_config(…, false)`), Pool ohne Zurücksetzen | `DBI-POOL-02`, `DBI-POOL-03` |
| `DBI-SELF-09` | Eindeutiger Index ohne `tenant_id` auf einem Namensfeld | `DBI-CAT-11`, `DBI-META-06` |
| `DBI-SELF-10` | `GRANT SELECT` auf einer Partition an `gw_data_plane` | `DBI-CAT-07`, `DBI-BYP-03` |

Die gewählte Tabelle wird je Lauf aus dem Katalog gezogen, der Seed steht im Bericht.

## 11. Annahmen und Änderungsvorschläge

| Nr. | Art | Inhalt |
|---|---|---|
| A1 | Annahme | Rollen, Schemas, Funktion `app.current_tenant_id()` und Zugriffsweg `tenant_tx` entsprechen dem Entwurf im Datenmodell. Ändert ADR-005 das Rollenmodell, bleiben Gruppen und Regeln gültig; Soll-Datei und Kontexttabelle werden angepasst. |
| A2 | Annahme | Superuser-Verbindung im Test-Container für Aufbau und Zustandsvergleich; keine zusätzliche Rolle in den Migrationen. |
| A3 | Annahme | Budgets aus Abschnitt 3 und Mengen aus `DBI-POOL-11` und `DBI-META-12`. |
| A4 | Annahme | PostgreSQL 16 im Merge-Gate, 17 im Nightly. |
| ÄV-1 | Änderungsvorschlag | Master v0.2 §10 nennt für T05 «keine Metadatenlecks» ohne Einschränkung. Vorschlag: Erwartung präzisieren auf «keine Metadatenlecks über Ergebnisse, Zählungen, Fehlermeldungen und Schlüsselkonflikte; Zeitverhalten und globale Grössen als dokumentierte Grenze». Begründung: Abschnitt 8, Grenzen 1 und 2. Ohne die Präzisierung wäre T05 nicht abnehmbar. |
| ÄV-2 | Änderungsvorschlag | Master v0.2 §05 verlangt `tenant_id` «auf allen mandantenbezogenen Zeilen» und RLS `ENABLE` und `FORCE`, lässt aber offen, ob das auch für Tabellen ohne `tenant_id` gilt. Vorschlag: `ENABLE` und `FORCE` für jede Tabelle des Anwendungsschemas, auch ohne `tenant_id`, und eine geprüfte Ausnahmeliste für globale Tabellen. Begründung: Nur so bleibt eine neue Tabelle ohne `tenant_id` nicht ungeprüft (Abschnitt 4.1). Deckt sich mit dem Entwurf im Datenmodell 6.2. |

## 12. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| DB-01 (Migrationen/RLS) | Abnahme umfasst `DBI-CAT`, `DBI-MX`, `DBI-BYP` und `DBI-SELF-01` bis `-07`; Soll-Datei der Rechte und Ausnahmeliste der Tabellen als Lieferobjekte |
| IAM-01 | `DBI-BYP-06` und `DBI-BYP-07` sowie die Fälle der Klasse `GLOBAL` |
| Neues Ticket (Vorschlag) `QA-DBI-01` | Testgenerator, Zeilenfabriken, Zustandsvergleich, Bericht je Zelle |
| Neues Ticket (Vorschlag) `QA-DBI-02` | `DBI-POOL` und `DBI-SELF-08` mit dem gewählten Treiber; abhängig vom Entscheid zu Treiber und Pool |
| Aufträge für Aufbewahrung, Export, Offboarding | je Auftrag ein Eintrag in `DBI-JOB` als Teil der Definition of Done |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Die Katalogabfragen und die Matrix sind nicht ausgeführt. Der Spike zum Datenmodell lief gegen PostgreSQL 16.15, aber nicht mit dieser Suite. | a) mit DB-01 umsetzen; b) vorgezogener Spike unter `spikes/` | a), als erste Aufgabe in Sprint S1 vor den Migrationen |
| OP-2 | Treiber und Pool sind nicht entschieden (asyncpg, psycopg, SQLAlchemy). `DBI-POOL-03`, `-05` und `-07` hängen vom Verhalten bei Rückgabe und Abbruch ab. | a) Suite treiberneutral über `tenant_tx`; b) je Treiber eigene Fälle | a); treiberspezifisches Verhalten nur in `DBI-SELF-08` |
| OP-3 | Zustandsvergleich über Superuser im Test-Container oder über eine eigene Prüfrolle mit `BYPASSRLS`. | a) Superuser nur im Test; b) Prüfrolle, die `DBI-CAT-04` ausdrücklich ausnimmt | a); keine Rolle mit `BYPASSRLS` im Rollen-Bootstrap |
| OP-4 | Umgang mit `DBI-META-12`: Bericht ohne Gate oder Schwelle mit Gate. | a) nur Bericht; b) Gate auf eigener Hardware | a) bis ein stabiler Messaufbau belegt ist; Entscheid beim Security Engineer |
| OP-5 | `DBI-CAT` als Start-Selbsttest der Anwendung: Umfang und Verhalten bei Befund. | a) nur `DBI-CAT-06`, Start verweigern; b) ganze Gruppe | a); die ganze Gruppe braucht Katalogrechte, die die Laufzeitrollen nicht haben sollen |
| OP-6 | `pg_stats` (`DBI-META-02`) ist nur im Quelltext von Version 16 geprüft, nicht für 17 und eine allfällige Zielversion 18 (ADR-021). | – | im ersten Lauf je Version bestätigen; bei Abweichung Leserecht auf die Sicht entziehen und als Grenze führen |
| OP-7 | Laufzeit der Matrix bei wachsendem Schema (rund 4'900 Fälle heute). | a) alle Fälle im Merge-Gate; b) Stichprobe im Merge-Gate, alle im Nightly | a), solange das Budget von 60 s hält; sonst Entscheid mit Messwerten |
| OP-8 | Demo D1 nutzt SQLite ohne RLS. Ob D1 bereits `tenant_id` in allen Tabellen führt, entscheidet das Datenmodell des Demos. | a) `tenant_id` schon in D1, ein fester Demo-Mandant; b) Nachrüsten beim Wechsel auf PostgreSQL | a); senkt den Migrationsaufwand und lässt `DBI-CAT` ab dem MVP ohne Umbau greifen |
