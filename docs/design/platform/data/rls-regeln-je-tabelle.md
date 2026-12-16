# Row-Level-Security-Regeln je Tabelle

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §05 (Tabellenentwurf, Tenant Enforcement), §04 (Risiko «Tenant Escape / IDOR», Rollen und Rechte, Audit), T05; ADR-005

## 1. Zweck und Grundlage

Dieses Dokument legt für die 15 Tabellen aus Master v0.2 §05 die Row-Level-Security-Regeln (RLS) je Tabelle, Operation und Datenbankrolle fest. Der ausführbare Entwurf steht in [`rls-policies.sql`](rls-policies.sql) (PostgreSQL 16).

Grundlage ist `docs/architecture/datenmodell-und-mandantentrennung.md` (im Folgenden «Datenmodell»): Tabellen, Spalten und Rollen aus Abschnitt 5, Rollen aus 6.3, Rechte-Matrix aus 6.4. Der Kontext wird gemäss `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (MK-30 bis MK-36) pro Transaktion gesetzt.

Abgrenzung: GRANTs (welche Befehle und Spalten eine Rolle überhaupt nutzen darf) regelt das Paket Rollen und Rechte bzw. Datenmodell 6.4. RLS regelt nur, **welche Zeilen** ein erlaubter Befehl sieht oder schreiben darf. Beide Ebenen sind nötig. Die sieben Zusatztabellen des Datenmodells (`membership_roles`, `invitations`, `web_sessions`, `route_grants`, `tenant_actor_keys`, `platform_events`, `audit_checkpoints`) behalten ihre Regeln aus Datenmodell 6.2; die SQL-Datei setzt für sie nur `ENABLE` und `FORCE`.

## 2. Grundregeln

| Nr. | Regel |
|---|---|
| RLS-01 | Jede Tabelle und jede Partition im Schema `app` hat `ENABLE ROW LEVEL SECURITY` **und** `FORCE ROW LEVEL SECURITY`. Damit gilt RLS auch für den Tabelleneigentümer `gw_owner`. |
| RLS-02 | Der Mandantenkontext wird ausschliesslich über `app.current_tenant_id()` gelesen. Die Funktion liest `current_setting('app.tenant_id', true)` und wandelt den leeren String mit `nullif(…, '')` in NULL. Die SQL-Datei prüft das vor dem Anlegen der Regeln (Vorbedingung, Abschnitt 0). |
| RLS-03 | Mandantenprädikat **P** = `tenant_id = (SELECT app.current_tenant_id())`. Fehlt der Kontext, ist P NULL und damit nie wahr: SELECT, UPDATE und DELETE treffen null Zeilen, INSERT scheitert an `WITH CHECK`. Ein ungültiger Wert bricht mit Typfehler ab; es gibt keinen Fehlerpfad, der Zeilen freigibt. |
| RLS-04 | Zwei Ebenen: je Mandantentabelle vier **restriktive** Wächter `rls_guard_sel/ins/upd/del` mit P für alle Laufzeitrollen (UND-verknüpft) und **permissive** Regeln je Tabelle × Operation × Rolle. Eine später zu weit gefasste permissive Regel für eine dieser fünf Rollen kann den Mandanten so nicht verlassen. Die Wächter gelten nicht für neue Rollen: Jede neue Laufzeitrolle muss in die Wächterliste aufgenommen werden (Katalogabfrage e). |
| RLS-05 | Keine Regel mit `FOR ALL`. Jede Operation hat eine eigene Regel; SELECT und DELETE nur mit `USING`, INSERT nur mit `WITH CHECK`, UPDATE mit beiden. |
| RLS-06 | Jede INSERT- und UPDATE-Regel einer Mandantentabelle prüft P im `WITH CHECK`. Eine Zeile kann deshalb weder in einen fremden Mandanten geschrieben noch dorthin verschoben werden (zusätzlich fehlt das Spaltenrecht auf `tenant_id` für UPDATE). |
| RLS-07 | Fehlt für Rolle und Operation eine permissive Regel, gilt: kein Zugriff (SELECT/UPDATE/DELETE: null Zeilen, INSERT: Fehler). Für `gw_owner` und PUBLIC gibt es keine permissive Regel. |
| RLS-08 | Das Prädikat steht als Unterabfrage `(SELECT …)`, damit PostgreSQL es einmal je Anweisung auswertet (InitPlan, Datenmodell 6.5 Nr. 18). |
| RLS-09 | Hilfsfunktionen in Regeln sind `SECURITY INVOKER` mit festem `search_path` und werden unter den Regeln des Aufrufers ausgewertet. Sie lesen nie die Tabelle, deren Regel sie aufruft (keine Rekursion). |
| RLS-10 | RLS ersetzt keine App-Autorisierung (Master v0.2 §05). Scopes, Rollen der Mitglieder und das Vier-Augen-Prinzip prüft die Anwendung; die DB-Regeln sind die zweite Linie. |

Rollenkürzel: DP `gw_data_plane`, CP `gw_control_plane`, AW `gw_audit_writer`, MT `gw_maintenance`, PV `gw_provisioner`, AD `gw_authn_definer` (wirkt nur innerhalb der `authn`-Funktionen). Weitere Kürzel: OB = `(SELECT app.offboarding_running())`, ctx = `(SELECT app.current_tenant_id())`, CUT_A = `(SELECT app.audit_delete_cutoff())`, CUT_U = `(SELECT app.usage_delete_cutoff())`.

## 3. Restriktive Wächter

| Tabelle | Rollen | SELECT / DELETE (USING) | INSERT (WITH CHECK) | UPDATE (USING / WITH CHECK) |
|---|---|---|---|---|
| 13 Mandantentabellen (alle ausser `tenants`, `identities`) | DP, CP, AW, MT, PV | P | P | P / P |
| `tenants` | DP, CP | `id = ctx` | `id = ctx` | `id = ctx` / `id = ctx` |
| `identities` | PUBLIC | `current_user = 'gw_authn_definer'` | dito | dito / dito |
| `request_events`, `admin_events` | PUBLIC | DELETE: `pg_has_role('gw_maintenance','MEMBER')` | – | `false` / `false` |

## 4. Entscheidungstabelle (permissive Regeln)

Jede Zeile entspricht genau einer `CREATE POLICY`-Anweisung. Die Wächter aus Abschnitt 3 gelten zusätzlich.

| Tabelle | Operation | Rolle | USING | WITH CHECK |
|---|---|---|---|---|
| `tenants` | SELECT | DP | `id = ctx` | – |
| `tenants` | SELECT | CP | `id = ctx` | – |
| `tenants` | UPDATE | CP | `id = ctx` | `id = ctx` |
| `tenants` | SELECT | MT | `true` (Mandantenliste für Jobs, MK-50) | – |
| `tenants` | UPDATE | MT | `id = ctx AND OB` | `id = ctx AND status IN ('offboarding','deleted')` |
| `tenants` | SELECT | PV | `true` | – |
| `tenants` | INSERT | PV | – | `status IN ('provisioning','active') AND deleted_at IS NULL AND NOT legal_hold` |
| `tenants` | UPDATE | PV | `status <> 'deleted'` | `status <> 'deleted'` |
| `tenants` | SELECT | AD | `true` | – |
| `identities` | SELECT | AD | `true` | – |
| `identities` | INSERT | AD | – | `true` |
| `identities` | UPDATE | AD | `true` | `true` |
| `identities` | DELETE | AD | `true` | – |
| `memberships` | SELECT | DP | P | – |
| `memberships` | SELECT | CP | P | – |
| `memberships` | UPDATE | CP | P | P |
| `memberships` | SELECT | MT | P | – |
| `memberships` | DELETE | MT | `P AND OB` | – |
| `memberships` | SELECT | AD | `true` | – |
| `memberships` | INSERT | AD | – | `status = 'active' AND EXISTS` (offene Einladung desselben Mandanten) |
| `teams` | SELECT | DP | P | – |
| `teams` | SELECT | CP | P | – |
| `teams` | INSERT | CP | – | P |
| `teams` | UPDATE | CP | P | P |
| `teams` | SELECT | MT | P | – |
| `teams` | DELETE | MT | `P AND OB` | – |
| `team_members` | SELECT | DP | P | – |
| `team_members` | SELECT | CP | P | – |
| `team_members` | INSERT | CP | – | P |
| `team_members` | DELETE | CP | P | – |
| `team_members` | SELECT | MT | P | – |
| `team_members` | DELETE | MT | `P AND OB` | – |
| `service_accounts` | SELECT | DP | P | – |
| `service_accounts` | SELECT | CP | P | – |
| `service_accounts` | INSERT | CP | – | P |
| `service_accounts` | UPDATE | CP | P | P |
| `service_accounts` | SELECT | MT | P | – |
| `service_accounts` | DELETE | MT | `P AND OB` | – |
| `service_accounts` | SELECT | AD | `true` | – |
| `api_keys` | SELECT | DP | P | – |
| `api_keys` | UPDATE | DP | P (Spaltenrecht nur `last_used_on`) | P |
| `api_keys` | SELECT | CP | P | – |
| `api_keys` | INSERT | CP | – | `P AND revoked_at IS NULL` |
| `api_keys` | UPDATE | CP | `P AND revoked_at IS NULL` | `P AND revoked_at IS NOT NULL` |
| `api_keys` | SELECT | MT | P | – |
| `api_keys` | DELETE | MT | `P AND OB` | – |
| `api_keys` | SELECT | AD | `true` | – |
| `provider_configs` | SELECT | DP | P | – |
| `provider_configs` | SELECT | CP | P | – |
| `provider_configs` | INSERT | CP | – | `P AND status = 'draft'` |
| `provider_configs` | UPDATE | CP | P | P |
| `provider_configs` | SELECT | MT | P | – |
| `provider_configs` | DELETE | MT | `P AND OB` | – |
| `model_routes` | SELECT | DP | P | – |
| `model_routes` | SELECT | CP | P | – |
| `model_routes` | INSERT | CP | – | P |
| `model_routes` | UPDATE | CP | P | P |
| `model_routes` | SELECT | MT | P | – |
| `model_routes` | DELETE | MT | `P AND OB` | – |
| `policies` | SELECT | DP | P | – |
| `policies` | SELECT | CP | P | – |
| `policies` | INSERT | CP | – | P |
| `policies` | SELECT | MT | P | – |
| `policies` | DELETE | MT | `P AND OB` | – |
| `policy_activations` | SELECT | DP | P | – |
| `policy_activations` | SELECT | CP | P | – |
| `policy_activations` | INSERT | CP | – | `P AND revoked_at IS NULL` |
| `policy_activations` | UPDATE | CP | `P AND revoked_at IS NULL` | P |
| `policy_activations` | SELECT | MT | P | – |
| `policy_activations` | DELETE | MT | `P AND OB` | – |
| `request_events` | SELECT | CP | P | – |
| `request_events` | INSERT | AW | – | `P AND event_type <> 'reconciled'` |
| `request_events` | SELECT | MT | P | – |
| `request_events` | INSERT | MT | – | `P AND event_type = 'reconciled'` |
| `request_events` | DELETE | MT | `P AND created_at < CUT_A` | – |
| `usage_daily` | SELECT | DP | P | – |
| `usage_daily` | SELECT | CP | P | – |
| `usage_daily` | SELECT | AW | P (für `ON CONFLICT DO UPDATE`) | – |
| `usage_daily` | INSERT | AW | – | P |
| `usage_daily` | UPDATE | AW | P | P |
| `usage_daily` | SELECT | MT | P | – |
| `usage_daily` | DELETE | MT | `P AND day < CUT_U` | – |
| `admin_events` | SELECT | CP | P | – |
| `admin_events` | INSERT | CP | – | P |
| `admin_events` | INSERT | AW | – | P |
| `admin_events` | INSERT | PV | – | P (Kontext = Zielmandant, MK-63) |
| `admin_events` | SELECT | MT | P | – |
| `admin_events` | INSERT | MT | – | P |
| `admin_events` | DELETE | MT | `P AND created_at < CUT_A` | – |
| `deletion_jobs` | SELECT | CP | P | – |
| `deletion_jobs` | INSERT | CP | – | `P AND status = 'requested'` |
| `deletion_jobs` | SELECT | MT | P | – |
| `deletion_jobs` | UPDATE | MT | `P AND status IN ('approved','running')` | `P AND status IN ('running','completed','failed') AND not_before <= now()` |
| `deletion_jobs` | SELECT | PV | P (Kontext = Zielmandant, MK-63) | – |
| `deletion_jobs` | INSERT | PV | – | `P AND status = 'requested'` |
| `deletion_jobs` | UPDATE | PV | `P AND status NOT IN ('running','completed')` | `P AND status IN ('requested','approved','cancelled','blocked_legal_hold')` |

Operationen ohne permissive Regel (Ergebnis: null Zeilen bzw. Ablehnung): `tenants` DELETE (Grabstein statt Löschen); `memberships` INSERT ausser AD; `team_members` UPDATE; `policies` UPDATE; `request_events` und `admin_events` UPDATE; `deletion_jobs` DELETE (Nachweis überlebt das Offboarding); alle Operationen von DP ausser den aufgeführten; jede Operation von `gw_owner`, `gw_auth_lookup` und PUBLIC.

## 5. Sonderfälle

1. **`identities` global, nur Auth-Pfad.** Die Tabelle hat keine `tenant_id`. Sichtbar ist sie nur für AD, also nur innerhalb der `authn`-Funktionen (Datenmodell 7, Option A). Der restriktive Wächter `current_user = 'gw_authn_definer'` gilt für PUBLIC und damit auch für künftige Rollen; eine versehentlich angelegte permissive Regel für DP oder CP öffnet keine Zeile. `gw_auth_lookup` hat keine Tabellenrechte und keine Regel.
2. **Audit ohne UPDATE und DELETE.** `request_events` und `admin_events` haben keine UPDATE-Regel und zusätzlich den restriktiven Wächter `rls_no_update` (`false`). DELETE ist nur für Mitglieder von `gw_maintenance` und nur jenseits der Aufbewahrungsfrist möglich; `audit_delete_cutoff()` liefert bei Legal Hold oder fehlendem Kontext NULL, damit null Zeilen. Die Audit-Schreibrolle AW hat nur INSERT. Der UPDATE-Trigger `reject_mutation` und das fehlende Recht bleiben als dritte Ebene.
3. **Plattform-Mindestregeln.** (a) RLS-01 für alle Tabellen und Partitionen, auch für Tabellen ohne Mandantenbezug. (b) MT und PV lesen `tenants` ohne Kontext (Mandantenliste); die Spaltenrechte schliessen `display_name` für MT aus. (c) PV darf keinen Grabstein setzen und keinen gelöschten Mandanten ändern. (d) Mandantenzeilen schreibt PV nur mit Kontext des Zielmandanten (`admin_events`, `deletion_jobs`, MK-63). (e) Es gibt keinen Weg für den Plattformbetrieb, ohne Kontext Mandantenzeilen zu lesen (MK-65).
4. **Konfiguration löschen nur im Offboarding.** MT löscht Konfigurationszeilen nur, solange für den Mandanten ein Job `tenant_offboarding` im Status `running` existiert (OB).
5. **`usage_daily`-Upsert.** `INSERT … ON CONFLICT DO UPDATE` braucht INSERT-, UPDATE- und SELECT-Regel für AW; alle drei prüfen P.

## 6. Änderungsvorschläge gegenüber Datenmodell 6.2

| Nr. | Änderungsvorschlag | Begründung |
|---|---|---|
| ÄV-01 | Regeln je Operation statt `FOR ALL` (`tenant_guard`, `tenant_access`, `checkpoint_rw`, `usage_upsert`); neue Namen `rls_guard_*`, `<rolle>_<operation>`. Die SQL-Datei entfernt die alten Namen auf den 15 Tabellen. | Ein zu weit gefasster GRANT öffnet nicht automatisch Zeilen für weitere Befehle; Regeln sind einzeln prüfbar (Abnahme dieses Pakets). |
| ÄV-02 | Restriktiver Wächter auf `identities` für PUBLIC | Schutz gegen künftige Fehlregeln; Master v0.2 §05 «Global identity nur für Auth-Service sichtbar». |
| ÄV-03 | Restriktive Wächter `rls_no_update` und `rls_delete_maint_only` auf beiden Audit-Tabellen | §04 «Audit Tampering», §05 «Audit-Schreibrolle ohne UPDATE/DELETE». |
| ÄV-04 | `tenants`: MT ändert nur im Offboarding (Status `offboarding`/`deleted`); PV kann `deleted` weder setzen noch ändern | Grabstein ist Teil des Offboardings, nicht des Plattformbetriebs. |
| ÄV-05 | `api_keys`: CP legt nur unwiderrufene Schlüssel an und widerruft genau einmal | Sofortiger, nicht umkehrbarer Widerruf (§04 Auth und Schlüssel). |
| ÄV-06 | `provider_configs`: INSERT nur als `draft` | Freigabe ist ein eigener Schritt mit `approved_by`. |
| ÄV-07 | `request_events`: `reconciled` nur durch MT, nicht durch AW | Abgleichzeilen stammen vom Reconciler (Datenmodell 8.1). |
| ÄV-08 | `deletion_jobs`: INSERT nur `requested`; MT ändert nur `approved`/`running` und setzt nur `running`/`completed`/`failed`, und erst ab `not_before`; PV ändert keine Aufträge in `running`/`completed` und setzt nie `running` | Freigabe vor Ausführung; Annahme A3. Ein von PV gesetztes `running` würde OB öffnen und `audit_delete_cutoff()` auf `infinity` stellen, also die Frist `not_before` umgehen und den nächsten Retention-Lauf das ganze Audit des Mandanten löschen lassen. |
| ÄV-09 | `memberships`: INSERT durch AD nur bei offener Einladung desselben Mandanten | Begrenzt die Definer-Rolle auf den Einlöseweg. |
| ÄV-10 | `policy_activations`: keine Änderung nach Widerruf | Ergänzt den Trigger `policy_activation_guard`. |
| ÄV-11 | Hilfsfunktionen mit `SET search_path = pg_catalog, pg_temp`; Vorbedingungsprüfung von `app.current_tenant_id()` | Schutz gegen Suchpfad-Manipulation; erzwingt RLS-02. |

## 7. RLS-Fallstricke und Gegenmassnahmen

| Nr. | Fallstrick | Gegenmassnahme |
|---|---|---|
| F-01 | **Tabelleneigentümer** umgeht RLS ohne `FORCE` | `FORCE` überall (RLS-01); Laufzeitrollen besitzen keine Objekte; Start-Selbsttest MK-44; Katalogabfrage a) in der SQL-Datei. |
| F-02 | **Superuser und `BYPASSRLS`** umgehen RLS immer; `SET row_security = off` | Keine Laufzeitrolle mit diesen Attributen (Datenmodell 5.2); CI-Katalogtest T05-15; `row_security = off` führt zu Fehler statt ungefilterter Daten (T05-37). |
| F-03 | **`SECURITY DEFINER`** läuft mit Rechten des Eigentümers | Nur in `authn`/`maint`, Eigentümer `gw_authn_definer` mit eigenen Regeln, fester `search_path`, kein EXECUTE für PUBLIC (T05-18). Regel-Hilfsfunktionen sind `SECURITY INVOKER`. |
| F-04 | **Views ohne `security_invoker`** laufen mit Rechten des View-Eigentümers | Views nur `WITH (security_invoker = true)`; Materialized Views für Mandantendaten verboten; CI-Katalogtest T05-17. |
| F-05 | **Fremdschlüssel- und Unique-Prüfungen** laufen ohne RLS und können die Existenz fremder Zeilen verraten | Zusammengesetzte FKs `(tenant_id, …)`: ein Verweis auf eine Zeile von B scheitert wie «existiert nicht» (T05-07). Global eindeutig sind nur Zufallswerte (`prefix`, `token_digest`, `session_digest`) und `slug` (nur PV). |
| F-06 | **Leck über Fehlermeldungen**: `DETAIL` einer Unique- oder FK-Verletzung nennt Schlüsselwerte | DB-Fehler nie an Clients (Fehlervertrag §06, T05-39); `log_error_verbosity = terse`, Parameter nicht loggen (Datenmodell 6.5 Nr. 17); Prefix-Kollision serverseitig neu erzeugen, nie melden (T05-35). |
| F-07 | **Sequenzen** sind mandantenübergreifend und verraten Aktivität | Keine Sequenzen, `serial` oder `identity`; UUIDs und Versionen je `(tenant_id, policy_key)`. |
| F-08 | **`COPY`**: `COPY FROM` ist mit RLS nicht möglich, `COPY TO` wendet nur SELECT-Regeln an | Schreiben als Multi-Row-INSERT; Export nur als `COPY (SELECT …) TO` in `tenant_tx` (MK-57, T05-25). |
| F-09 | **`RETURNING` und `ON CONFLICT`** verlangen SELECT-Recht und SELECT-Regel; neue Zeilen, die sie verletzen, ergeben einen Fehler [Q1]. AW hat auf Audit, PV auf `admin_events` keine SELECT-Regel | ORM für diese Inserts ohne `RETURNING` konfigurieren (Server-Defaults nicht zurücklesen); Fehler würde sonst jeden Audit-Insert und damit den Egress blockieren (fail closed, aber Ausfall). Für den Upsert auf `usage_daily` hat AW deshalb eine SELECT-Regel. |
| F-10 | **UPDATE/DELETE ohne passende Regel** meldet null Zeilen statt Fehler | App prüft die Anzahl betroffener Zeilen; 0 bei erwarteter Änderung ergibt Fehler und bei Ressourcen 404 (MK-54, T05-05). |
| F-11 | **Permissive Regeln werden ODER-verknüpft**; eine zu weite Regel öffnet alles | Restriktive Wächter je Operation (RLS-04); Katalogabfrage b) verbietet `FOR ALL` und permissive Regeln für PUBLIC. |
| F-12 | **Partitionen** haben eigene RLS-Einstellungen; Direktzugriff umgeht die Regeln der Elterntabelle | Keine GRANTs auf Partitionen; jede Partition `ENABLE` + `FORCE` ohne Regeln (T05-16). |
| F-13 | **`TRUNCATE` und `REFERENCES`** sind nicht von RLS erfasst | Keine solchen Rechte für Laufzeitrollen; TRUNCATE-Trigger auf Policies und Audit. |
| F-14 | **Sitzungsweiter Kontext** (`set_config(…, false)`, `SET` ohne `LOCAL`) wandert mit der Verbindung | Nur `set_config('app.tenant_id', $1, true)` in expliziter Transaktion (MK-30 bis MK-32, T05-08, T05-11). |
| F-15 | **Voreinstellung des Kontextparameters** (`ALTER ROLE/DATABASE … SET app.tenant_id`, Verbindungsoption `-c app.tenant_id=…`): «fehlender Kontext» ist dann nie mehr leer, jede Transaktion ohne `set_config` arbeitet im voreingestellten Mandanten | Verboten nach MK-32; Katalogabfrage f) auf `pg_db_role_setting` in der CI; Pool prüft bei Ausgabe einer Verbindung, dass der Kontext leer ist (MK-41). |
| F-16 | **Restriktive Wächter gelten nur für die genannten Rollen**; eine neue Rolle mit eigener permissiver Regel ist nicht begrenzt | Neue Laufzeitrollen nur mit Eintrag in der Wächterliste; Katalogabfrage e). |

## 8. Prüfvorgehen und Ergebnis

Die SQL-Datei wurde **nicht** gegen eine Datenbank ausgeführt (Vorgabe des Teilbereichs). In der Arbeitsumgebung ist nur der Client `psql` vorhanden, kein Server. Geprüft wurde statisch in drei Schritten:

1. **Maschinelle Prüfung** mit einem Prüfskript (nur Python-Standardbibliothek, nicht im Repository, liegt im privaten Arbeitsbereich). Es zerlegt die Datei unter Beachtung von Kommentaren, einfachen und Dollar-Quotes in Anweisungen und prüft: jede Anweisung endet mit Semikolon und beginnt mit einem erwarteten Schlüsselwort; Klammern sind ausgeglichen (auch in `DO`-Blöcken); jede `CREATE POLICY` folgt dem Muster `ON app.<tabelle> [AS RESTRICTIVE] FOR <op> TO <rollen> [USING (…)] [WITH CHECK (…)]`; SELECT/DELETE ohne `WITH CHECK`, INSERT nur mit `WITH CHECK`, UPDATE mit beidem; kein `FOR ALL`; nur bekannte Rollen; keine doppelten Regelnamen je Tabelle; explizites `ENABLE` und `FORCE` für alle 15 Tabellen; Wächter-Schleife deckt genau die 13 Mandantentabellen ab; jede permissive Regel einer Mandantentabelle enthält P; Hilfsfunktionen sind vor ihrer ersten Verwendung definiert; die Entscheidungstabelle in Abschnitt 4 stimmt Zeile für Zeile mit den permissiven Regeln der SQL-Datei überein.
2. **Manuelle Durchsicht** gegen die PostgreSQL-16-Syntax von `CREATE POLICY` und `ALTER TABLE` [Q1]: `USING` nur für SELECT/UPDATE/DELETE, `WITH CHECK` nur für INSERT/UPDATE; `TO PUBLIC` zulässig; Funktionen vor Regeln; Vorbedingung vor allem anderen; alles in einer Transaktion.
3. **Rekursionsprüfung**: Keine Regel ruft eine Funktion auf, die die eigene Tabelle liest. `offboarding_running()` liest `deletion_jobs`, dessen Regeln keine Funktion aufrufen; `audit_delete_cutoff()` liest `tenants` (MT: `true`).

Befehl und Ergebnis (15.12.2026):

```
$ python3 -I check_rls_sql.py rls-policies.sql rls-regeln-je-tabelle.md
statements=150 explicit_policies=108 permissive=96 restrictive_explicit=12 restrictive_loop=52 tables_enable_force=15 decision_rows=96
OK
```

Der erste Lauf meldete einen Befund: `memberships.ad_insert` enthält P nicht. Das ist der dokumentierte Sonderfall der Definer-Rolle (Abschnitt 5, ÄV-09); das Skript nimmt AD-Regeln seither von der P-Prüfung aus. Gegenprobe des Skripts mit vier absichtlich verfälschten Kopien der SQL-Datei (fehlendes Semikolon, INSERT mit `USING` statt `WITH CHECK`, fehlende Klammer, fehlendes `FORCE` auf `usage_daily`): alle vier ergeben `FAIL` mit dem passenden Befund.

Unabhängige Prüfung (15.12.2026): Prüfskript erneut ausgeführt, nach den Korrekturen an `deletion_jobs` (ÄV-08) und den Katalogabfragen e) und f) wieder `statements=150 … decision_rows=96`, `OK`. Zusätzlich manuell geprüft: Regelausdrücke gegen die Spaltenrechte aus Datenmodell 6.4, Rekursionsfreiheit, Zusammenspiel der UPDATE-/DELETE-Regeln mit den SELECT-Regeln derselben Rolle [Q1].

Erst mit einer Datenbank prüfbar (offen, Backlog DB-04): die Negativfälle T05-01 bis T05-44 des Datenmodells und zusätzlich

| ID | Fall | Erwartung |
|---|---|---|
| RLS-T01 | CP widerruft einen bereits widerrufenen Schlüssel oder setzt `revoked_at` zurück | 0 Zeilen bzw. RLS-Fehler |
| RLS-T02 | CP legt `provider_configs` mit `status = 'approved'` an | RLS-Fehler |
| RLS-T03 | AW schreibt `reconciled`; MT schreibt `request_events` mit `completed`; PV setzt einen Löschauftrag auf `running`; MT setzt `running` vor `not_before` | RLS-Fehler |
| RLS-T04 | PV setzt `tenants.status = 'deleted'`; MT ohne laufendes Offboarding | RLS-Fehler bzw. 0 Zeilen |
| RLS-T05 | Neue Testrolle mit permissiver Regel `USING (true)` auf `identities`; zusätzliche permissive Regel `USING (true)` für DP auf `memberships` | 0 Zeilen bzw. nur Zeilen des Kontextmandanten (Wächter); für eine neue Rolle auf `memberships` greift nur Katalogabfrage e) |
| RLS-T06 | UPDATE auf `request_events` als `gw_owner` mit gesetztem Kontext | 0 Zeilen; Trigger und fehlendes Recht zusätzlich |
| RLS-T07 | AD legt Membership ohne offene Einladung an | RLS-Fehler |
| RLS-T08 | Vorbedingung: `app.current_tenant_id()` ohne `nullif` | Migration bricht ab |

## 9. Annahmen

- **Annahme A1:** Tabellen, Rollen und `app.current_tenant_id()` entsprechen Datenmodell 5.2/5.3 bzw. den verfeinerten DDL-Dateien dieses Teilbereichs; Spaltenrechte gemäss Datenmodell 6.4.
- **Annahme A2:** Die Policies der sieben Zusatztabellen aus Datenmodell 6.2 bleiben gültig, bis sie in einem eigenen Paket auf Regeln je Operation umgestellt sind.
- **Annahme A3:** Zustandsfolge der Löschaufträge `requested → approved → running → completed|failed`, Abbruch und Legal Hold durch PV; die endgültige Zustandsmaschine liefert das Paket Löschung und Aufbewahrung.
- **Annahme A4:** PV arbeitet in Mandantentabellen nur mit Kontext des Zielmandanten (MK-63); ohne diesen Kontext sieht PV dort null Zeilen.
- **Annahme A5:** Das Demo D1 nutzt SQLite (Charter §13); diese Regeln gelten für das MVP mit PostgreSQL und sind für das Demo nicht wirksam.

## Quellen (Abruf 15.12.2026)

- [Q1] PostgreSQL 16: `CREATE POLICY`, Row Security Policies, `ALTER TABLE` — https://www.postgresql.org/docs/16/sql-createpolicy.html, https://www.postgresql.org/docs/16/ddl-rowsecurity.html, https://www.postgresql.org/docs/16/sql-altertable.html (übernommen aus Datenmodell [Q5]). Am 15.12.2026 durch den Prüfer nachgelesen: `RETURNING` und `ON CONFLICT DO UPDATE` verlangen SELECT-Recht und prüfen die SELECT-Regeln, Verstösse ergeben einen Fehler; ein fehlschlagendes UPDATE-`USING` im `ON CONFLICT`-Pfad ergibt ebenfalls einen Fehler; UPDATE und DELETE mit `WHERE` wenden zusätzlich die SELECT-Regeln an; ohne permissive Regel kein Zugriff; Integritätsprüfungen, `TRUNCATE` und `REFERENCES` umgehen RLS; `row_security = off` erzeugt einen Fehler statt Filterung.
- [Q2] PostgreSQL 16: `pg_has_role` (`MEMBER` = direkte oder indirekte Mitgliedschaft; ohne Benutzerargument gilt `current_user`) — https://www.postgresql.org/docs/16/functions-info.html

## Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Ausführung gegen PostgreSQL | (a) mit DB-04 in CI; (b) vorher im Spike | (a); Regeln laden, T05 und RLS-T01 bis RLS-T08 als Merge-Gate |
| 2 | Zusatztabellen auf Regeln je Operation umstellen | (a) jetzt; (b) mit DB-01 | (b), gleiche Muster wie hier |
| 3 | Zustandsmaschine der Löschaufträge in RLS abbilden | (a) nur grob wie hier; (b) vollständig per Trigger | (a) in RLS, (b) im DDL-Paket |
| 4 | Lesender Zugriff von DP auf `memberships` | (a) wie Datenmodell; (b) nur über Snapshot-Funktion | (a) im MVP; prüfen, ob DP die Tabelle wirklich braucht |
| 5 | Datenmodell 6.2 an ÄV-01 bis ÄV-11 angleichen | Integrator entscheidet | übernehmen nach Review |
| 6 | Migrationsrolle erreicht `identities`: `gw_migrator` erbt `gw_owner`, und `gw_owner` hat `gw_authn_definer` mit `SET TRUE` (Datenmodell 5.2). Nach `SET ROLE gw_authn_definer` ist der Wächter `current_user = 'gw_authn_definer'` erfüllt | (a) Mitgliedschaft nach der Eigentumsübergabe der `authn`-Funktionen wieder entziehen; (b) akzeptieren, nur Deploy-Pipeline | (a); im Paket Rollen und Rechte entscheiden, Test analog T05-36 |
