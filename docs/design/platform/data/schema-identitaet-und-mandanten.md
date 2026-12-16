# Schema: Mandanten, Identitäten, Mitgliedschaften, Servicekonten und API-Schlüssel

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §05 (Tabellenentwurf, Tenant Enforcement, Retention), §04 (Auth und Schlüssel, Rollen und Rechte), P01, P02, IAM-01, DB-01

SQL-Datei: [`schema-identity-tenancy.sql`](schema-identity-tenancy.sql) (PostgreSQL 16, nicht gegen eine Datenbank ausgeführt).

## 1. Zweck und Abgrenzung

Feinentwurf des DDL für `tenants`, `identities`, `memberships`, `teams`, `team_members`, `service_accounts` und `api_keys` sowie die Hilfstabelle `membership_roles`. Grundlage ist `docs/architecture/datenmodell-und-mandantentrennung.md` (im Folgenden «Datenmodell»), Abschnitte 5.3, 7 und 10.1. Tabellen-, Spalten- und Rollennamen sind von dort übernommen. Abweichungen stehen als Änderungsvorschlag in Abschnitt 9.

Nicht Gegenstand: RLS-Policies und GRANTs (eigenes Arbeitspaket; die SQL-Datei setzt nur `ENABLE` und `FORCE`), `authn.*`-Funktionen (Datenmodell 7), `invitations` und `web_sessions`, Demo-Speicher SQLite (Charter §13, D1).

## 2. Zuordnung Spezifikation → Entwurf

| Quelle | Name dort | Name hier | Grund |
|---|---|---|---|
| Themenhinweis plat-data | `users` | `identities` | Spezifikationsname aus Master v0.2 §05; eine Identität ist eine OIDC-Kennung, kein Benutzerprofil |
| §05 `tenants.retention_days` | eine Frist | `audit_retention_days`, `usage_retention_months` | §05 Retention nennt getrennte Fristen (Audit 90 Tage, Usage 12 Monate); Datenmodell 3 |
| §05 `memberships.role` | ein Feld | Tabelle `membership_roles` | mehrere Rollen je Mitglied; Datenmodell 3 |
| §05 `memberships` | ohne `id` | PK `(tenant_id, id)` | andere Tabellen verweisen auf Mitglieder |
| §05 `team_members.identity_id` | globale Referenz | `membership_id` | nur so ist der FK mandantensicher (GAP-DATA-01) |
| §05 `api_keys` | ohne Pepper-Version | `pepper_version` | Pepper-Rotation (Datenmodell 10.1) |

## 3. Entwurfsregeln

1. **Schlüssel:** `uuid` mit `gen_random_uuid()`. Keine Sequenzen, damit sich aus Zählern keine fremde Aktivität ablesen lässt.
2. **Zeit:** ausschliesslich `timestamptz` (intern UTC); die Umrechnung in Zürcher Zeit erfolgt nur in der Anzeige. `last_used_on` ist ein UTC-Tag (`date`), berechnet als `(now() AT TIME ZONE 'UTC')::date`.
3. **Mandantenbezug:** Jede mandantenbezogene Tabelle trägt `tenant_id NOT NULL` als erste Schlüsselspalte, PK `(tenant_id, id)` bzw. `(tenant_id, …)`. Ausnahmen: `tenants` (Wurzel) und `identities` (global, Abschnitt 6).
4. **Fremdschlüssel:** zwischen Mandantentabellen nur zusammengesetzt `(tenant_id, x_id) → (tenant_id, id)`. Eine Zeile kann damit nie auf ein Objekt eines anderen Mandanten zeigen, auch nicht bei einem Fehler in der Anwendung.
5. **Optionale Verweise** (`team_id`, `created_by`, `revoked_by`, `granted_by`): Bei `MATCH SIMPLE` wird der FK nicht geprüft, sobald eine Spalte NULL ist. `tenant_id` ist nie NULL, also greift die Prüfung, sobald der Verweis gesetzt ist.
6. **Statuswerte und Rollen:** `text` mit benanntem CHECK statt ENUM. Ein neuer Wert ist ein Austausch des CHECK (erweitern, dann bereinigen, Master v0.2 §08).
7. **Löschen:** `ON DELETE CASCADE` nur für reine Verknüpfungen (`membership_roles`, `team_members`). Sonst blockiert der FK; das Offboarding löscht in fester Reihenfolge (Datenmodell 11).
8. **Grabsteine:** Entfernte Mitgliedschaften behalten ihre Zeile ohne `identity_id`, damit `created_by`, `revoked_by` und Audit-Verweise gültig bleiben. Gelöschte Mandanten behalten eine Zeile ohne Anzeigename.
9. **Inhaltsausschluss:** Keine Spalte nimmt Prompt-, Antwort- oder Treffertexte, Prompt-Hashes oder Mappings auf (Master v0.2 Leitplanken, §05 «Keine Textpayloads»). Je Tabelle ausgewiesen in Abschnitt 5.
10. **Benennung:** Alle PK-, Unique-, FK- und CHECK-Constraints tragen Namen `<tabelle>_<zweck>_{pk|uq|fk|ck}`, damit Migrationen sie gezielt ersetzen können.

## 4. Objekte und Reihenfolge

```mermaid
erDiagram
  tenants ||--o{ memberships : "hat"
  identities ||--o{ memberships : "global, nur Auth-Pfad"
  memberships ||--o{ membership_roles : "hat"
  tenants ||--o{ teams : "hat"
  teams ||--o{ team_members : "umfasst"
  memberships ||--o{ team_members : "gehört zu"
  tenants ||--o{ service_accounts : "hat"
  teams ||--o{ service_accounts : "optional"
  service_accounts ||--o{ api_keys : "besitzt"
```

Reihenfolge in der SQL-Datei: Schema `app`, Funktion `app.touch_row()`, Tabellen in Abhängigkeitsreihenfolge (`tenants`, `identities`, `memberships`, `membership_roles`, `teams`, `team_members`, `service_accounts`, `api_keys`), Indizes, Trigger, `ENABLE`/`FORCE ROW LEVEL SECURITY`, Kommentare. Jede Referenz zeigt auf ein bereits angelegtes Objekt.

## 5. Datenwörterbuch

Legende Personenbezug: **ja** = bezeichnet eine natürliche Person direkt oder über eine stabile Kennung; **indirekt** = über Verknüpfung auf eine Person beziehbar; **nein** = kein Personenbezug. Aufbewahrung gilt zusätzlich bis zu 30 Tage in Backups (Master v0.2 §05).

### 5.1 tenants

Inhaltsausschluss: einzige Freitextspalte ist `display_name` (Name der Organisation). Keine Prompt-, Antwort- oder Treffertexte, keine Prompt-Hashes, keine Mappings.

| Spalte | Typ | Pflicht | Bedeutung | Personenbezug | Aufbewahrung |
|---|---|---|---|---|---|
| id | uuid | ja | Mandanten-ID, Wurzel aller FKs | nein | dauerhaft (Grabstein) |
| slug | text | ja | technischer Kurzname, global eindeutig | indirekt (Einzelfirma) | bis Offboarding, dann neutralisiert |
| display_name | text | nein | Anzeigename der Organisation | indirekt (Einzelfirma trägt oft einen Personennamen) | bis Offboarding, dann NULL |
| status | text | ja | `provisioning`, `active`, `suspended`, `offboarding`, `deleted` | nein | dauerhaft |
| audit_retention_days | integer | ja | Frist Audit, Standard 90 | nein | wie Zeile |
| usage_retention_months | integer | ja | Frist Usage-Aggregate, Standard 12 | nein | wie Zeile |
| legal_hold | boolean | ja | sperrt Löschungen | nein | wie Zeile |
| created_at, updated_at | timestamptz | ja | Anlage, letzte Änderung | nein | wie Zeile |
| row_version | integer | ja | Version für `If-Match` | nein | wie Zeile |
| deleted_at | timestamptz | nein | Abschluss des Offboardings | nein | dauerhaft |

### 5.2 identities (global)

Inhaltsausschluss: keine Freitextspalte; weder Name noch E-Mail (GAP-DATA-12). Keine Prompt-, Antwort- oder Treffertexte, keine Prompt-Hashes, keine Mappings.

| Spalte | Typ | Pflicht | Bedeutung | Personenbezug | Aufbewahrung |
|---|---|---|---|---|---|
| id | uuid | ja | interne Identitäts-ID | indirekt | bis keine Mitgliedschaft mehr besteht (`authn.purge_orphan_identities`) |
| oidc_issuer | text | ja | Issuer-URL des IdP (`https://…`) | indirekt | wie Zeile |
| oidc_subject | text | ja | `sub`-Claim, höchstens 255 Zeichen | ja | wie Zeile |
| status | text | ja | `active`, `disabled` | indirekt | wie Zeile |
| created_at | timestamptz | ja | erste Einlösung einer Einladung | indirekt | wie Zeile |

### 5.3 memberships und membership_roles

Inhaltsausschluss: keine Freitextspalten. Keine Prompt-, Antwort- oder Treffertexte, keine Prompt-Hashes, keine Mappings.

| Spalte | Typ | Pflicht | Bedeutung | Personenbezug | Aufbewahrung |
|---|---|---|---|---|---|
| memberships.tenant_id | uuid | ja | Mandant | nein | bis Offboarding |
| memberships.id | uuid | ja | Mitgliedschafts-ID, Ziel von `created_by` usw. | indirekt | bis Offboarding (Grabstein) |
| memberships.identity_id | uuid | nein | Identität; NULL nach Entfernen | indirekt | bis Entfernen |
| memberships.status | text | ja | `active`, `suspended`, `removed` | indirekt | bis Offboarding |
| memberships.created_at, updated_at | timestamptz | ja | Eintritt, letzte Änderung | indirekt | bis Offboarding |
| memberships.row_version | integer | ja | Version für `If-Match` | nein | bis Offboarding |
| memberships.removed_at | timestamptz | nein | Zeitpunkt des Entfernens | indirekt | bis Offboarding |
| membership_roles.tenant_id, membership_id | uuid | ja | Mitgliedschaft | indirekt | bis Rollenentzug |
| membership_roles.role | text | ja | `tenant_owner`, `policy_admin`, `auditor`, `member` | indirekt | bis Rollenentzug |
| membership_roles.granted_by | uuid | nein | erteilende Mitgliedschaft | indirekt | bis Rollenentzug |
| membership_roles.granted_at | timestamptz | ja | Zeitpunkt der Erteilung | indirekt | bis Rollenentzug |

### 5.4 teams und team_members

Inhaltsausschluss: einzige Freitextspalte ist `teams.name` (Bezeichnung, kein Personenname). Keine Prompt-, Antwort- oder Treffertexte, keine Prompt-Hashes, keine Mappings.

| Spalte | Typ | Pflicht | Bedeutung | Personenbezug | Aufbewahrung |
|---|---|---|---|---|---|
| teams.tenant_id, id | uuid | ja | Schlüssel | nein | bis Offboarding |
| teams.name | text | ja | Bezeichnung, je Mandant eindeutig (ohne Gross-/Kleinschreibung) | nein (Annahme: Oberfläche weist auf «keine Personennamen» hin) | bis Offboarding |
| teams.status | text | ja | `active`, `archived` | nein | bis Offboarding |
| teams.created_at, updated_at, row_version | timestamptz, integer | ja | Verwaltung | nein | bis Offboarding |
| team_members.tenant_id, team_id | uuid | ja | Team | nein | bis Austritt |
| team_members.membership_id | uuid | ja | Mitglied (Spezifikation: `identity_id`) | indirekt | bis Austritt |
| team_members.created_at | timestamptz | ja | Beitritt | indirekt | bis Austritt |

### 5.5 service_accounts

Inhaltsausschluss: einzige Freitextspalte ist `name` (Anwendungsbezeichnung). Keine Prompt-, Antwort- oder Treffertexte, keine Prompt-Hashes, keine Mappings.

| Spalte | Typ | Pflicht | Bedeutung | Personenbezug | Aufbewahrung |
|---|---|---|---|---|---|
| tenant_id, id | uuid | ja | Schlüssel | nein | bis Offboarding |
| name | text | ja | Bezeichnung, eindeutig unter nicht gelöschten Konten | nein | bis Offboarding |
| team_id | uuid | nein | Teamzuordnung (P02) | nein | bis Offboarding |
| scopes | text[] | ja | API-Scopes, höchstens 32 | nein | bis Offboarding |
| status | text | ja | `active`, `disabled`, `deleted` (Soft-Delete) | nein | bis Offboarding |
| created_by | uuid | nein | anlegende Mitgliedschaft | indirekt | bis Offboarding |
| created_at, updated_at, row_version | timestamptz, integer | ja | Verwaltung | nein | bis Offboarding |

### 5.6 api_keys

Inhaltsausschluss: keine Freitextspalte. `digest` ist ein HMAC des Schlüssels, kein Prompt-Hash. Keine Prompt-, Antwort- oder Treffertexte, keine Mappings.

| Spalte | Typ | Pflicht | Bedeutung | Personenbezug | Aufbewahrung |
|---|---|---|---|---|---|
| tenant_id, id | uuid | ja | Schlüssel | nein | Annahme: bis Offboarding (Offener Punkt 2) |
| service_account_id | uuid | ja | besitzendes Servicekonto | nein | wie Zeile |
| prefix | text | ja | öffentlicher Suchschlüssel, 8 Zeichen `a–z2–7`, global eindeutig | nein | wie Zeile |
| digest | bytea | ja | `HMAC-SHA-256(pepper[pepper_version], Token)`, 32 Byte | nein | wie Zeile |
| pepper_version | smallint | ja | Version des Peppers im Secret Store | nein | wie Zeile |
| created_by | uuid | nein | anlegende Mitgliedschaft | indirekt | wie Zeile |
| created_at | timestamptz | ja | Ausgabe | nein | wie Zeile |
| expires_at | timestamptz | ja | Ablauf, Pflicht; Obergrenze 365 Tage prüft die Anwendung | nein | wie Zeile |
| revoked_at | timestamptz | nein | Widerruf, wirkt beim nächsten Lookup | nein | wie Zeile |
| revoked_by | uuid | nein | widerrufende Mitgliedschaft | indirekt | wie Zeile |
| last_used_on | date | nein | letzter Nutzungstag (UTC), keine Uhrzeit | indirekt | wie Zeile |

## 6. identities ist global

**Begründung:**

1. Eine Person meldet sich einmal beim IdP an und kann Mitglied mehrerer Mandanten sein (Treuhand-Mitarbeitende mit mehreren Kundenmandaten). Vor dem Login ist kein Mandant bekannt; `(oidc_issuer, oidc_subject)` muss ohne Mandantenkontext auflösbar sein.
2. Eine `tenant_id` an der Identität würde eine Kopie je Mandant erzwingen; Sperren (`status = 'disabled'`) müsste dann in allen Kopien gleichzeitig wirken.
3. Die Tabelle enthält nur die Kennung des IdP und den Status, keine Profildaten. Der globale Teil ist damit so klein wie möglich.

**Sichtbarkeitsgrenze (Master v0.2 §05 «Global identity nur für Auth-Service sichtbar»):**

1. RLS mit `FORCE`; eine permissive Policy erhält nur `gw_authn_definer` (Datenmodell 6.2).
2. Zugriff nur über `authn.resolve_identity`, `authn.redeem_invitation` und `authn.purge_orphan_identities` (`SECURITY DEFINER`, Punkt-Lookups, keine Aufzählung). Ausführen darf sie nur `gw_auth_lookup` bzw. `gw_maintenance`.
3. `gw_data_plane` und `gw_control_plane` haben kein Recht auf `identities` (Datenmodell 6.4; Test T05-19). Die Control Plane sieht Mitglieder nur als `memberships.id`.
4. Fremdschlüssel von `memberships.identity_id` auf `identities.id` werden von PostgreSQL ohne RLS geprüft; das öffnet keinen Lesepfad.

## 7. API-Schlüssel

1. Gespeichert werden ausschliesslich `prefix`, `digest`, `pepper_version`, Ablauf, Widerruf und Verwaltungsangaben. Es gibt keine Spalte für den Klartext und keine umkehrbar verschlüsselte Form (Master v0.2 §04 Auth und Schlüssel, P01).
2. Der Klartext erscheint einmal in der Antwort auf die Erstellung. Format gemäss API-ABW-21: `gwk_<prefix>_<43 Zeichen base64url>` (32 Zufallsbytes, 256 Bit). In Dokumenten nur gekürzt zeigen (`gwk_<präfix>_…`).
3. **Eindeutigkeit des Präfixes:** `api_keys_prefix_uq` ist global, nicht je Mandant, weil der Lookup vor dem Mandantenkontext läuft (`authn.find_api_key`). Kollisionen (40 Bit) löst der Server durch neues Würfeln bei Unique-Verletzung, ohne Rückmeldung an den Client.
4. Ein Präfix wird nicht wiederverwendet, solange die Zeile existiert, auch nach Widerruf oder Ablauf. Erst das Offboarding entfernt Zeilen.
5. `digest` ist für die Control Plane nur schreibbar, nicht lesbar (Datenmodell 6.4, T05-22).
6. Widerruf ist sofort wirksam, weil jeder Request den Lookup ausführt; `revoked_by` ist nur mit `revoked_at` zulässig.

## 8. Indizes und Zugriffspfade

| Zugriffspfad | Abfrage | Index | Begründung |
|---|---|---|---|
| Login | `identities WHERE oidc_issuer = $1 AND oidc_subject = $2` | `identities_issuer_subject_uq` | Unique-Index deckt den Punkt-Lookup und verhindert doppelte Identitäten |
| Login, Schritt 2 | `memberships WHERE identity_id = $1 AND status = 'active'` | `memberships_identity_idx` (partiell, ohne Grabsteine) | mandantenübergreifend in `authn.resolve_identity`; `(tenant_id, identity_id)` hilft hier nicht |
| Key-Prüfung | `api_keys WHERE prefix = $1` | `api_keys_prefix_uq` | höchstens eine Zeile, vor dem Mandantenkontext |
| Mitgliederliste | `memberships WHERE tenant_id = $1 AND status <> 'removed' ORDER BY created_at, id` mit Cursor | `memberships_list_idx` (Änderungsvorschlag ÄV-02) | Cursor-Paginierung ohne Sortierung im Speicher; Grabsteine ausgeschlossen |
| Mitglieder eines Teams | `team_members WHERE tenant_id = $1 AND team_id = $2` | `team_members_pk` | Präfix des PK |
| Teams eines Mitglieds, Entfernen | `team_members WHERE tenant_id = $1 AND membership_id = $2` | `team_members_membership_idx` | auch für FK-Prüfung bei Löschung der Mitgliedschaft |
| Schlüssel eines Servicekontos | `api_keys WHERE tenant_id = $1 AND service_account_id = $2` | `api_keys_service_account_idx` | Liste und FK-Prüfung |
| Namenseindeutigkeit | `lower(name)` je Mandant | `teams_name_uq`, `service_accounts_name_uq` | gleichnamige Objekte verhindern |

## 9. Änderungsvorschläge gegenüber dem Datenmodell

| ID | Änderung | Begründung |
|---|---|---|
| ÄV-01 | Alle Constraints explizit benannt | Migrationen ersetzen CHECKs gezielt (Regel 6); keine Änderung der Semantik |
| ÄV-02 | Index `memberships_list_idx (tenant_id, created_at, id) WHERE status <> 'removed'` | Zugriffspfad Mitgliederliste war im Datenmodell nicht indiziert |
| ÄV-03 | `tenants_tombstone_ck`: Status `deleted` nur mit `display_name IS NULL` | Datenmodell 11 verlangt das Löschen des Anzeigenamens; der CHECK macht es prüfbar |
| ÄV-04 | `api_keys_revoked_ck` und `api_keys_revoked_by_ck` | Widerruf vor Ausgabe und `revoked_by` ohne `revoked_at` sind unzulässige Zustände |

## 10. Prüfvorgehen

Die SQL-Datei wurde **nicht** gegen eine Datenbank ausgeführt. Geprüft wurde statisch:

1. **Referenzprüfer** (Python-Standardbibliothek, im privaten Arbeitsbereich, nicht im Repository): trennt Anweisungen ausserhalb von Strings, Kommentaren und `$$`-Körpern; prüft Klammerbilanz je Anweisung, Abschluss mit `;`, bekannte Anfangsschlüsselwörter, fehlende Kommas zwischen Spaltendefinitionen, doppelte Namen, Bezeichnerlänge ≤ 63 und dass jede Tabelle, jede `REFERENCES`-Angabe und jede Triggerfunktion vor ihrer Verwendung angelegt ist.
   - Befehl: `python3 -I sqlcheck.py docs/design/platform/data/schema-identity-tenancy.sql`
   - Ergebnis: `statements: 40, tables: 8, functions: 1, named constraints/indexes: 58` · `RESULT: OK`
2. **Gegenprobe des Prüfers** mit vier absichtlich beschädigten Kopien: fehlende Klammer → «unbalanced parentheses»; falscher Tabellenname → «references app.tenant before creation»; fehlendes Komma → «missing ',' before: removed_at»; fehlendes Semikolon → «second statement start without ';'». Alle vier erkannt.
3. **Manuelle Durchsicht** gegen die PostgreSQL-16-Syntax: `EXECUTE FUNCTION` (ab 11), `gen_random_uuid()` ohne Extension (ab 13), Regex-CHECKs mit `~`, partielle und Ausdrucks-Unique-Indizes, `array_position(scopes, NULL)` erkennt NULL-Elemente, `UNIQUE (tenant_id, identity_id)` lässt mehrere Grabsteine zu (NULLs gelten als verschieden).

Nicht geprüft: Ausführung auf einem Server, Planer-Verhalten der Indizes, Zusammenspiel mit den RLS-Policies. Nachholen im Datenbank-Spike bzw. in der CI (Backlog DB-08, DB-01).

## 11. Annahmen

1. **Annahme:** Die Migration läuft als `gw_owner`; Rollen und Datenbank existieren aus dem Bootstrap (Datenmodell 5.2).
2. **Annahme:** Beim Entfernen einer Mitgliedschaft löscht die Control Plane in derselben Transaktion deren Rollen und Teamzuordnungen; die Zeile bleibt als Grabstein.
3. **Annahme:** Der Grabstein eines gelöschten Mandanten bleibt dauerhaft als Nachweis der Löschung (ohne Anzeigename, Slug neutralisiert).
4. **Annahme:** Wertebereiche für Fristen (1–730 Tage, 1–36 Monate) aus dem Datenmodell gelten unverändert.
5. **Annahme:** Das Demo D1 nutzt SQLite (Charter §13); dieser Entwurf gilt für den MVP mit PostgreSQL. Namen und Constraints sollen im Demo-Schema gleich lauten, soweit SQLite sie abbildet.

## 12. Offene Punkte

1. **Rollenliste:** API-ABW-23 im API-Vertrag führt zusätzlich `policy_approver`; Datenmodell und dieser Entwurf kennen vier Rollen. Optionen: (a) Rolle ergänzen (CHECK erweitern), (b) Freigabe über `policy_admin` mit Vier-Augen-Regel. Empfehlung: (a), Entscheid mit der Rechtematrix im Auth-Arbeitspaket.
2. **Aufbewahrung widerrufener oder abgelaufener Schlüssel:** heute bis Offboarding. Optionen: (a) so belassen, (b) Löschung 90 Tage nach Ablauf oder Widerruf durch `gw_maintenance`. Empfehlung: (b), weil Verweise in `admin_events` nur die ID brauchen; Präfix-Wiederverwendung bleibt bei 40 Bit vernachlässigbar.
3. **Scopes:** Werteliste für `service_accounts.scopes` ist nicht durch einen CHECK begrenzt; §05 führt Scopes am Konto, §07 zeigt sie je Schlüssel (GAP-DATA-17).
4. **Präfix-Alphabet:** `a–z2–7` ist mit dem API-Vertrag abzustimmen; betrifft nur `api_keys_prefix_ck`.
5. **Anzeige von Mitgliedern:** `identities` enthält weder Name noch E-Mail; wie die Mitgliederliste Personen erkennbar anzeigt, ist offen (GAP-DATA-12).

## 13. Auswirkungen auf das Backlog

- DB-01: Migration aus `schema-identity-tenancy.sql` ableiten; ÄV-01 bis ÄV-04 übernehmen oder verwerfen.
- DB-08: SQL-Datei im Datenbank-Spike laden und Mandantentrennungstests T05-19, T05-21, T05-22 wiederholen.
- IAM-01: Entscheid zu Offenem Punkt 1 vor der Rechtematrix.
