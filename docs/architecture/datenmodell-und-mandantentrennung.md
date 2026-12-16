# Datenmodell und Mandantentrennung

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Datenbank-Architekt · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Abgrenzung, Validierungsstand

Dieses Dokument konkretisiert Master v0.2 §05 (Persistence & Data Model) zusammen mit den datenbezogenen Teilen aus §04 (Audit, API-Keys, Rollen) und §08 (Backup, Retention) zu einem implementierbaren PostgreSQL-Entwurf. Es ist die Grundlage für ADR-005 (RLS und DB-Rollen), ADR-006 (Auditintegrität) und den datenbezogenen Teil von ADR-007 (Schlüsselmanagement). Berührt sind ausserdem ADR-Kandidaten des Tracks arch (`docs/architecture/architekturvalidierung.md`): ADR-009 (Web-Session), ADR-012 (Zähler), ADR-013 (Audit-Ereignismodell), ADR-014 (Policy-Snapshot) und ADR-021 (Basisversionen). Das zugehörige Dateninventar steht in `docs/security/dateninventar.md`.

**Nachtrag 15.12.2026:** Berücksichtigt sind die Ergänzungen des Inhabers (Charter §9: mehrere Anbieter mit je eigenem Adapter; Charter §13: Demo-Schnitt D1 mit SQLite). Neu sind Abschnitt 13 (SQLite-Teilmodell für D1) und die erweiterte Werteliste von `provider_configs.adapter_type`; die Abschnitte ab 14 sind dadurch um eins verschoben.

Nicht Gegenstand: Bedrohungsanalyse insgesamt (Track sec), Backup-/Restore-Infrastruktur (Track infra), API-Vertrag (Track api). Rechtliche Aussagen sind technischer Entwurf, keine Rechtsberatung.

**Validierungsstand (ehrlich):** Der gesamte SQL-Entwurf dieses Dokuments (Tabellen, Policies, Funktionen, Rechte) wurde am 14.12.2026 als Wegwerf-Spike gegen eine lokale PostgreSQL-Instanz 16.15 geladen und mit gut 100 Prüfschritten (zwei synthetische Mandanten, alle sieben Login-Rollen) getestet. Aussagen mit dem Vermerk «Spike» stammen aus diesen Läufen. **Nicht validiert:** PostgreSQL 17/18, PgBouncer, das Zusammenspiel mit asyncpg/psycopg/SQLAlchemy, Lastverhalten, Besonderheiten eines Managed-PostgreSQL-Dienstes. Am 15.12.2026 wurde der SQL-Teil nach der Erweiterung von `adapter_type` erneut direkt aus diesem Dokument extrahiert, auf einem frischen Cluster (16.15) geladen und mit 98 Prüfschritten getestet (N01–N60, R01–R14, W01–W12, E01–E07, S01–S05); das Verhalten war identisch, Zeilenzahlen unterschieden sich nur durch die synthetischen Testdaten. Das SQLite-DDL für D1 ist separat geprüft (Abschnitt 13.4). Die Spike-Skripte liegen im privaten Arbeitsbereich und sind noch nicht im Repository (siehe Backlog DB-08).

Der SQL-Anteil macht rund die Hälfte des Dokuments aus und ist deshalb einklappbar; wegen der verlangten vollständigen DDL liegt der Umfang über dem Richtwert für Hauptdokumente.

## 2. Kernaussagen

1. Der Tabellenentwurf aus §05 ist tragfähig, aber an 15 von 15 Tabellen zu präzisieren; sieben zusätzliche Tabellen sind vorgeschlagen (davon `web_sessions` nur, falls ADR-009 serverseitige Sessions in PostgreSQL wählt), zwei weitere hängen an offenen Entscheiden (Abschnitt 3, Abschnitt 14).
2. Mandantentrennung in der Datenbank ruht auf drei unabhängigen Mechanismen: zusammengesetzte Schlüssel `(tenant_id, id)` mit zusammengesetzten Fremdschlüsseln, RLS mit `ENABLE` und `FORCE` sowie eng geschnittene DB-Rollen mit Spaltenrechten. Der Tenant-Kontext wird pro Transaktion mit `set_config('app.tenant_id', $1, true)` gesetzt; ohne Kontext liefert jede Abfrage null Zeilen und jeder Schreibversuch einen Fehler (Spike).
3. RLS ist eine zweite Verteidigungslinie gegen Logikfehler, **keine** Grenze gegen beliebig ausführbares SQL: Die Applikationsrolle kann den Kontextwert selbst setzen (Spike). Parametrisierte Abfragen und App-Autorisierung bleiben zwingend (Master v0.2 §05 «RLS ersetzt keine Scopes»).
4. Der Lookup vor dem Tenant-Kontext (API-Key, OIDC-Identität, Web-Session, Einladung) läuft über wenige `SECURITY DEFINER`-Funktionen einer eigenen Definer-Rolle mit expliziten Policies und Spaltenrechten. Keine Rolle erhält `BYPASSRLS`.
5. Audit: unveränderliche Zeilen je Request statt Statusübergängen. Zwingend sind `egress_authorized` vor jedem Provideraufruf und `completed` am Ende; ein frühes `started` ist optional, die Abgleichszeile `reconciled` schliesst verwaiste Ereignisse. Das Schema trägt damit beide Varianten des ADR-Kandidaten ADR-013 (drei oder zwei Ereignisse). Integritätsschutz im MVP: Rechte und Trigger plus periodischer Export mit Batch-Hash-Kette in getrennten Speicher; keine zeilenweise Hash-Kette.
6. Ein Restore bringt gelöschte Mandanten, widerrufene Schlüssel und entfernte Mitglieder zurück. Die Spezifikation verlangt das erneute Anwenden von Löschaufträgen, sagt aber nicht, woher ein restauriertes System diese kennt. Nötig ist ein Sperr- und Löschjournal ausserhalb der Datenbank (GAP-DATA-08).
7. Für das Demo D1 genügt ein SQLite-Teilmodell mit zehn Tabellen und denselben Namen wie im Zielmodell (Abschnitt 13). Es behält `tenant_id`, zusammengesetzte Schlüssel, Unveränderlichkeit per Trigger und die Audit-Abfolge `egress_authorized` vor `completed`; eine DB-seitige Mandantentrennung gibt es im Demo nicht. Das ist für einen Mandanten mit synthetischen Daten vertretbar, darf aber nicht als Nachweis für T05 gelten.

## 3. Bewertung des Tabellenentwurfs aus Master v0.2 §05

| Tabelle | Befund (fehlend, unklar, riskant) | Konkretisierung in diesem Entwurf |
|---|---|---|
| tenants | `retention_days` deckt drei Fristen nicht ab (Audit, Usage, Backup); Statuswerte, Legal Hold, Anzeigename und Änderungsversion fehlen | `audit_retention_days`, `usage_retention_months`, `legal_hold`, `display_name`, `row_version`; Status als CHECK; Grabstein statt hartem Löschen |
| identities | Eindeutigkeit `(oidc_issuer, oidc_subject)` nicht genannt; Lebenszyklus (wann löschen) fehlt | UNIQUE, Längen-CHECK (`sub` höchstens 255 ASCII-Zeichen gemäss OIDC Core 1.0), Bereinigung verwaister Identitäten |
| memberships | keine eigene `id`, obwohl andere Tabellen auf Mitglieder verweisen müssen; eine Rolle je Mitglied reicht nicht (Owner ist meist auch Policy Admin) | PK `(tenant_id, id)`, UNIQUE `(tenant_id, identity_id)`; Rollen in `membership_roles`; Entfernen als Grabstein ohne `identity_id` |
| teams | Eindeutigkeit des Namens, Status fehlen | UNIQUE `(tenant_id, lower(name))`, `status` |
| team_members | `identity_id` ist global: ein Fremdschlüssel darauf kann nicht sicherstellen, dass die Identität zum selben Mandanten gehört | `membership_id` mit zusammengesetztem FK `(tenant_id, membership_id)` |
| service_accounts | Typ von `scopes` offen; Team-Zuordnung (P02) und Urheber fehlen; hartes Löschen bricht Referenzen | `scopes text[]`, `team_id`, `created_by`, Status `deleted` als Soft-Delete |
| api_keys | Pepper-Version fehlt (Rotation unmöglich); Format und globale Eindeutigkeit des Prefix, Typ des Digest, Pflicht zum Ablaufdatum offen | `pepper_version`, `prefix` UNIQUE mit Format-CHECK, `digest bytea` 32 Byte, `expires_at NOT NULL`, `revoked_by`, `last_used_on` |
| provider_configs | Ziel von `endpoint_ref` undefiniert; `approved_by` fehlt; Statuswerte offen; Werte von `adapter_type` decken nur die zwei Adapter aus P05 ab, nicht die von Charter §9 verlangten Anbieter | `endpoint_ref` als Schlüssel in ein geprüftes Endpunkt-Register (keine URL-Spalte), `approved_by`, `evidence_ref`, CHECK «approved nur mit Freigeber»; `adapter_type` je Anbieter-Adapter (`openai`, `anthropic`, `google_gemini`, zwei OpenAI-kompatible, `demo_simulated`), Erweiterung per Expand-Migration (GAP-DATA-23) |
| model_routes | `provider_id` ohne Mandantenbindung; `data_class_limit` setzt eine Rangfolge der Klassen voraus, die §03 nicht definiert; Preisbasis für Kostenschätzung fehlt | zusammengesetzter FK, UNIQUE `(tenant_id, alias)`, `route_kind`, `allowed_data_classes text[]`, Preisfelder in Mikro-Einheiten |
| policies | Bezug von `version` unklar; Digest über `jsonb` ist nicht reproduzierbar (Schlüsselreihenfolge, Leerraum); Unveränderlichkeit nicht technisch gesichert | `policy_key` + `version`, kanonischer JSON-Text als Digest-Eingabe, Digest per CHECK in der DB geprüft, UPDATE-Trigger, kein UPDATE-Recht |
| policy_activations | keine `id`; `scope_id` ist polymorph (kein FK möglich); Antragsteller fehlt, damit ist das Vier-Augen-Prinzip nicht prüfbar | `scope_type` mit typisierten FKs, `requested_by`/`approved_by` mit CHECK und Trigger, partielle Unique-Indizes «höchstens eine aktive Aktivierung je Scope» |
| request_events | Tokens/Kosten stehen in der Audit-Allowlist (§04), fehlen aber in §05; keine Trennung Input-/Output-Kategorien; kein Grund-Code; keine Versionsangabe zu Engine/Modell; JSON-Feld ohne Inhaltsprüfung | ergänzte Spalten, CHECKs je `event_type`, JSON-Allowlist per Funktion, Monats-Partitionierung, Spaltenrechte ohne `created_at` |
| usage_daily | kein Schlüssel genannt; Kosten in Minor-Einheiten erzeugen Rundungsfehler je Request; Tagesgrenze (Zeitzone) offen | PK `(tenant_id, day, route_id, currency)`, `estimated_cost_micros`, UTC-Tag, Zähler für blockierte Requests und Requests mit Provider-Usage |
| admin_events | Ressourcentyp, Ergebnis und Korrelation fehlen; `safe_metadata` ohne Durchsetzung von «safe»; Plattformereignisse ohne Mandant haben keinen Ort | `resource_type`, `outcome`, `request_id`, JSON-Validierung ohne Freitext; zusätzlich `platform_events` |
| deletion_jobs | Scope-Werte, Freigabe, Karenzfrist, Nachweisfelder fehlen; Datensatz muss das Offboarding überleben | Status-Automat, `not_before`, `row_counts`, `backups_purged_after`; Mandant bleibt als Grabstein, Journal extern |

**Zusätzliche Tabellen (neu):** `membership_roles`, `invitations`, `route_grants` (Modell-Allowlist je Team/Service Account, in §04 und §06 vorausgesetzt), `tenant_actor_keys` (Schlüsselreferenzen für `actor_ref`), `platform_events`, `audit_checkpoints` sowie `web_sessions` (serverseitige Web-Session; vom Track arch als GAP-ARCH-07 an diesen Track übergeben, gültig nur, wenn ADR-009 bei Sessions in PostgreSQL bleibt). **Bewusst noch ohne DDL**, weil ein Entscheid aussteht: Limit-/Quota-Konfiguration und allfällige Zählertabellen (GAP-DATA-10, ADR-012), Support-Zugriffsfreigaben (GAP-DATA-14).

## 4. Zielmodell

```mermaid
erDiagram
  tenants ||--o{ memberships : "hat"
  identities ||--o{ memberships : "global, nur authn"
  identities ||--o{ web_sessions : "global, nur authn"
  memberships ||--o{ web_sessions : "nach Mandantenwahl"
  memberships ||--o{ membership_roles : "hat"
  tenants ||--o{ invitations : "stellt aus"
  tenants ||--o{ teams : "hat"
  teams ||--o{ team_members : "umfasst"
  memberships ||--o{ team_members : "gehört zu"
  tenants ||--o{ service_accounts : "hat"
  service_accounts ||--o{ api_keys : "besitzt"
  tenants ||--o{ provider_configs : "hat"
  provider_configs ||--o{ model_routes : "bedient"
  model_routes ||--o{ route_grants : "freigegeben für"
  tenants ||--o{ policies : "hat"
  policies ||--o{ policy_activations : "aktiviert als"
  policies ||--o{ request_events : "entschieden mit"
  model_routes ||--o{ request_events : "geroutet über"
  model_routes ||--o{ usage_daily : "aggregiert"
  tenants ||--o{ admin_events : "protokolliert"
  tenants ||--o{ audit_checkpoints : "versiegelt"
  tenants ||--o{ tenant_actor_keys : "pseudonymisiert mit"
  tenants ||--o{ deletion_jobs : "wird gelöscht durch"
```

Alle Tabellen ausser `tenants`, `identities`, `platform_events` und `web_sessions` tragen `tenant_id` als erste Schlüsselspalte (`web_sessions` kennt den Mandanten erst nach der Organisationswahl und ist nur über `authn`-Funktionen erreichbar).

## 5. DDL-Entwurf (PostgreSQL)

### 5.1 Konventionen

- **Mindestversion PostgreSQL 16** (Arbeitshypothese H1 nennt 16/17): `GRANT … WITH INHERIT FALSE, SET TRUE` gibt es erst ab 16; `NULLS NOT DISTINCT` und `security_invoker` ab 15 [Q1]. Keine Extension nötig (`gen_random_uuid()` und `sha256()` sind eingebaut). Der ADR-Kandidat ADR-021 schlägt PostgreSQL 18 vor; der Entwurf verwendet keine versionsspezifischen Besonderheiten jenseits der genannten, wurde aber nur auf 16.15 ausgeführt.
- **Schlüssel:** UUID. In der DB `gen_random_uuid()` (Version 4). Für die serverseitig erzeugte `request_id` ist UUIDv7 eine Option (PostgreSQL 18 bietet `uuidv7()`, Python ab 3.14 `uuid.uuid7()` [Q2]); der Entwurf hängt nicht davon ab, weil die Ereignis-PKs mit `created_at` beginnen und damit zeitlich lokal bleiben.
- **Mandantenbezug:** `tenant_id NOT NULL`, PK `(tenant_id, id)`, ausschliesslich zusammengesetzte FKs zwischen Mandantentabellen. `ON DELETE CASCADE` nur für reine Verknüpfungstabellen; sonst blockiert der FK (Offboarding löscht explizit in definierter Reihenfolge).
- **Typen:** `timestamptz` (UTC), `text` mit CHECK statt ENUM oder `varchar(n)` (verträglich mit Expand/Contract-Migrationen, Master v0.2 §08), Geld als `bigint` in Mikro-Einheiten (10⁻⁶ der Währungseinheit), Digests als `bytea` mit Längen-CHECK.
- **Keine Sequenzen:** keine mandantenübergreifenden Zähler, aus denen sich fremde Aktivität ablesen liesse. Policy-Versionen werden je `(tenant_id, policy_key)` vergeben.
- **Kein Freitext ausser Namen:** JSONB-Spalten nur mit Validierungsfunktion (Allowlist); Fehlermeldungen der Trigger enthalten keine Zeilendaten.
- **Änderbare Ressourcen:** `updated_at` und `row_version` per Trigger (Grundlage für `If-Match`, Master v0.2 §06).

### 5.2 Rollen-Bootstrap (einmalig je Umgebung, nicht Teil der Alembic-Migrationen)

<details><summary>SQL: Rollen und Datenbank</summary>

```sql
-- 00_bootstrap.sql  (cluster admin, once per environment; NOT part of Alembic)
CREATE ROLE gw_owner          NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE gw_authn_definer  NOLOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;
CREATE ROLE gw_data_plane     NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE gw_control_plane  NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE gw_audit_writer   NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE gw_auth_lookup    NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE gw_maintenance    NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE gw_provisioner    NOLOGIN NOSUPERUSER NOBYPASSRLS;

-- login roles (credentials from secret store; one pool per role)
CREATE ROLE gw_migrator      LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_owner;
CREATE ROLE gw_app_data      LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_data_plane;
CREATE ROLE gw_app_control   LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_control_plane;
CREATE ROLE gw_app_audit     LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_audit_writer;
CREATE ROLE gw_app_auth      LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_auth_lookup;
CREATE ROLE gw_job_maint     LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_maintenance;
CREATE ROLE gw_app_provision LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE gw_provisioner;

-- owner may hand function ownership to the definer role, but does not inherit its policies
GRANT gw_authn_definer TO gw_owner WITH INHERIT FALSE, SET TRUE;

CREATE DATABASE gateway OWNER gw_owner;
REVOKE ALL ON DATABASE gateway FROM PUBLIC;
GRANT CONNECT ON DATABASE gateway TO gw_migrator, gw_app_data, gw_app_control, gw_app_audit,
                                     gw_app_auth, gw_job_maint, gw_app_provision;

ALTER ROLE gw_app_audit SET statement_timeout = '5s';
ALTER ROLE gw_app_audit SET idle_in_transaction_session_timeout = '10s';
ALTER ROLE gw_app_data  SET idle_in_transaction_session_timeout = '10s';
```

</details>

### 5.3 Tabellen, Hilfsfunktionen, Trigger

<details><summary>SQL: vollständiger Tabellenentwurf (22 Tabellen)</summary>

```sql
-- Migration role: SET ROLE gw_owner. Schemas: app (tables, helpers), authn (pre-tenant lookups), maint (partition DDL).
REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA app; CREATE SCHEMA authn; CREATE SCHEMA maint;
ALTER DEFAULT PRIVILEGES FOR ROLE gw_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- ===== helpers =====
CREATE FUNCTION app.current_tenant_id() RETURNS uuid LANGUAGE sql STABLE PARALLEL SAFE AS
$$ SELECT nullif(pg_catalog.current_setting('app.tenant_id', true), '')::uuid $$;

CREATE FUNCTION app.reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN  -- message carries no row data
  RAISE EXCEPTION '% on %.% is not permitted', TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
END $$;

CREATE FUNCTION app.touch_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at := now(); NEW.row_version := OLD.row_version + 1; RETURN NEW; END $$;

-- Allowlist for category counters (provisional list; the binding taxonomy is owned by the privacy track).
CREATE FUNCTION app.category_counts_valid(p jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN jsonb_typeof(p) = 'object' THEN NOT EXISTS (
    SELECT 1 FROM jsonb_each(p) AS e(k, v)
    WHERE k <> ALL (ARRAY['SECRET','HIGH_RISK','CH_AHV','CH_ID','IBAN','CARD','ACCOUNT',
                          'EMAIL','PHONE','ADDRESS','PERSON','CONFIDENTIAL','UNKNOWN'])
       OR jsonb_typeof(v) <> 'number' OR v::text !~ '^[0-9]{1,6}$')
  ELSE false END $$;

-- Flat object; identifier-like keys; values: boolean | integer | token without whitespace or '@' (no free text).
CREATE FUNCTION app.safe_metadata_valid(p jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN jsonb_typeof(p) = 'object' THEN
    (SELECT count(*) FROM jsonb_object_keys(p)) <= 16 AND NOT EXISTS (
      SELECT 1 FROM jsonb_each(p) AS e(k, v)
      WHERE k !~ '^[a-z][a-z0-9_]{0,39}$'
         OR NOT CASE jsonb_typeof(v) WHEN 'boolean' THEN true
                                     WHEN 'number'  THEN v::text ~ '^-?[0-9]{1,15}$'
                                     WHEN 'string'  THEN (v #>> '{}') ~ '^[A-Za-z0-9_.:+-]{0,64}$'
                                     ELSE false END)
  ELSE false END $$;

-- ===== tenants, identities, memberships =====
CREATE TABLE app.tenants (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$'),
  display_name text CHECK (char_length(display_name) BETWEEN 1 AND 120),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('provisioning','active','suspended','offboarding','deleted')),
  audit_retention_days integer NOT NULL DEFAULT 90 CHECK (audit_retention_days BETWEEN 1 AND 730),
  usage_retention_months integer NOT NULL DEFAULT 12 CHECK (usage_retention_months BETWEEN 1 AND 36),
  legal_hold boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz,
  CHECK ((status = 'deleted') = (deleted_at IS NOT NULL))
);

CREATE TABLE app.identities (               -- global (no tenant_id); reachable only through authn functions
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  oidc_issuer text NOT NULL CHECK (oidc_issuer ~ '^https://' AND char_length(oidc_issuer) <= 255),
  oidc_subject text NOT NULL CHECK (char_length(oidc_subject) BETWEEN 1 AND 255),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (oidc_issuer, oidc_subject)
);

CREATE TABLE app.memberships (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  identity_id uuid REFERENCES app.identities (id),          -- NULL once removed: tombstone keeps references valid
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended','removed')),
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  removed_at timestamptz,
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, identity_id),
  CHECK ((status = 'removed') = (identity_id IS NULL)),
  CHECK ((status = 'removed') = (removed_at IS NOT NULL))
);
CREATE INDEX memberships_identity_idx ON app.memberships (identity_id) WHERE identity_id IS NOT NULL;

CREATE TABLE app.membership_roles (         -- NEW: several roles per member
  tenant_id uuid NOT NULL, membership_id uuid NOT NULL,
  role text NOT NULL CHECK (role IN ('tenant_owner','policy_admin','auditor','member')),
  granted_by uuid, granted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, membership_id, role),
  FOREIGN KEY (tenant_id, membership_id) REFERENCES app.memberships (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, granted_by) REFERENCES app.memberships (tenant_id, id)
);
CREATE INDEX membership_roles_granted_by_idx ON app.membership_roles (tenant_id, granted_by);

CREATE TABLE app.invitations (              -- NEW: binds an OIDC identity to a tenant without storing e-mail addresses
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  token_digest bytea NOT NULL UNIQUE CHECK (octet_length(token_digest) = 32),
  pepper_version smallint NOT NULL CHECK (pepper_version > 0),
  roles text[] NOT NULL CHECK (cardinality(roles) BETWEEN 1 AND 4
                               AND roles <@ ARRAY['tenant_owner','policy_admin','auditor','member']),
  created_by uuid, created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  redeemed_at timestamptz, redeemed_membership_id uuid, revoked_at timestamptz,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id),
  FOREIGN KEY (tenant_id, redeemed_membership_id) REFERENCES app.memberships (tenant_id, id),
  CHECK (expires_at > created_at),
  CHECK ((redeemed_at IS NULL) = (redeemed_membership_id IS NULL)),
  CHECK (redeemed_at IS NULL OR revoked_at IS NULL)
);

CREATE TABLE app.web_sessions (             -- NEW (if ADR-009 keeps server-side sessions): global, authn functions only
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_digest bytea NOT NULL UNIQUE CHECK (octet_length(session_digest) = 32),   -- HMAC of the opaque cookie value
  pepper_version smallint NOT NULL CHECK (pepper_version > 0),
  identity_id uuid NOT NULL REFERENCES app.identities (id) ON DELETE CASCADE,
  tenant_id uuid, membership_id uuid,       -- set once the user has selected an organisation
  mfa boolean NOT NULL DEFAULT false,
  authenticated_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  idle_expires_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  FOREIGN KEY (tenant_id, membership_id) REFERENCES app.memberships (tenant_id, id) ON DELETE CASCADE,
  CHECK ((tenant_id IS NULL) = (membership_id IS NULL)),
  CHECK (expires_at > created_at AND idle_expires_at <= expires_at)
);
CREATE INDEX web_sessions_identity_idx ON app.web_sessions (identity_id);
CREATE INDEX web_sessions_membership_idx ON app.web_sessions (tenant_id, membership_id) WHERE membership_id IS NOT NULL;
CREATE INDEX web_sessions_expiry_idx ON app.web_sessions (expires_at);

-- ===== teams =====
CREATE TABLE app.teams (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 80),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);
CREATE UNIQUE INDEX teams_name_uq ON app.teams (tenant_id, lower(name));

CREATE TABLE app.team_members (
  tenant_id uuid NOT NULL, team_id uuid NOT NULL,
  membership_id uuid NOT NULL,              -- spec: identity_id; the membership reference makes the FK tenant-safe
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, team_id, membership_id),
  FOREIGN KEY (tenant_id, team_id) REFERENCES app.teams (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, membership_id) REFERENCES app.memberships (tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX team_members_membership_idx ON app.team_members (tenant_id, membership_id);

-- ===== service accounts, API keys =====
CREATE TABLE app.service_accounts (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 80),
  team_id uuid,
  scopes text[] NOT NULL DEFAULT '{}' CHECK (cardinality(scopes) <= 32 AND array_position(scopes, NULL) IS NULL),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled','deleted')),
  created_by uuid,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, team_id) REFERENCES app.teams (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id)
);
CREATE UNIQUE INDEX service_accounts_name_uq ON app.service_accounts (tenant_id, lower(name)) WHERE status <> 'deleted';
CREATE INDEX service_accounts_team_idx ON app.service_accounts (tenant_id, team_id);

CREATE TABLE app.api_keys (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  service_account_id uuid NOT NULL,
  prefix text NOT NULL UNIQUE CHECK (prefix ~ '^[a-z2-7]{8}$'),    -- public lookup handle, globally unique
  digest bytea NOT NULL CHECK (octet_length(digest) = 32),         -- HMAC-SHA-256(pepper[pepper_version], token)
  pepper_version smallint NOT NULL CHECK (pepper_version > 0),
  created_by uuid, created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz, revoked_by uuid,
  last_used_on date,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, service_account_id) REFERENCES app.service_accounts (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id),
  FOREIGN KEY (tenant_id, revoked_by) REFERENCES app.memberships (tenant_id, id),
  CHECK (expires_at > created_at)
);
CREATE INDEX api_keys_service_account_idx ON app.api_keys (tenant_id, service_account_id);

-- ===== provider configuration, model routes =====
CREATE TABLE app.provider_configs (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 80),
  adapter_type text NOT NULL CHECK (adapter_type IN ('openai','anthropic','google_gemini',                 -- one narrow adapter each
                                                     'openai_compatible_external','openai_compatible_local',
                                                     'demo_simulated')),                                     -- extend by expand migration
  secret_ref text CHECK (secret_ref ~ '^[a-z0-9][a-z0-9/_.-]{2,199}$'),              -- reference only, never a secret
  endpoint_ref text NOT NULL CHECK (endpoint_ref ~ '^[a-z0-9][a-z0-9_.-]{1,63}$'),   -- key into the reviewed endpoint registry
  region_claim text CHECK (char_length(region_claim) <= 64),
  evidence_ref text CHECK (char_length(evidence_ref) <= 200),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved','disabled')),
  approved_at timestamptz, approved_by uuid, created_by uuid,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, approved_by) REFERENCES app.memberships (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id),
  CHECK (status <> 'approved' OR (approved_at IS NOT NULL AND approved_by IS NOT NULL))
);
CREATE UNIQUE INDEX provider_configs_name_uq ON app.provider_configs (tenant_id, lower(name));

CREATE TABLE app.model_routes (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  provider_config_id uuid NOT NULL,
  alias text NOT NULL CHECK (alias ~ '^[a-z0-9][a-z0-9._-]{1,62}$'),
  model_id text NOT NULL CHECK (char_length(model_id) BETWEEN 1 AND 200),
  route_kind text NOT NULL CHECK (route_kind IN ('external','local')),
  allowed_data_classes text[] NOT NULL DEFAULT '{}'
    CHECK (allowed_data_classes <@ ARRAY['SECRET','HIGH_RISK','CH_ID','FINANCIAL','CONTACT','PERSON','CONFIDENTIAL','UNKNOWN']),
  price_in_micros_per_1k bigint CHECK (price_in_micros_per_1k >= 0),
  price_out_micros_per_1k bigint CHECK (price_out_micros_per_1k >= 0),
  currency text CHECK (currency ~ '^[A-Z]{3}$'),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','disabled')),
  created_by uuid,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, alias),
  FOREIGN KEY (tenant_id, provider_config_id) REFERENCES app.provider_configs (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id)
);
CREATE INDEX model_routes_provider_idx ON app.model_routes (tenant_id, provider_config_id);

CREATE TABLE app.route_grants (             -- NEW: model allowlist per actor group
  tenant_id uuid NOT NULL,
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  model_route_id uuid NOT NULL,
  grantee_type text NOT NULL CHECK (grantee_type IN ('all_members','team','service_account')),
  team_id uuid, service_account_id uuid,
  created_by uuid, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, model_route_id) REFERENCES app.model_routes (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, team_id) REFERENCES app.teams (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, service_account_id) REFERENCES app.service_accounts (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id),
  CHECK ((grantee_type = 'team') = (team_id IS NOT NULL)),
  CHECK ((grantee_type = 'service_account') = (service_account_id IS NOT NULL))
);
CREATE UNIQUE INDEX route_grants_uq ON app.route_grants
  (tenant_id, model_route_id, grantee_type, team_id, service_account_id) NULLS NOT DISTINCT;
CREATE INDEX route_grants_team_idx ON app.route_grants (tenant_id, team_id);
CREATE INDEX route_grants_sa_idx ON app.route_grants (tenant_id, service_account_id);

-- ===== policies (immutable versions) and activations =====
CREATE TABLE app.policies (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  policy_key text NOT NULL CHECK (policy_key ~ '^[a-z0-9][a-z0-9_-]{1,62}$'),
  version integer NOT NULL CHECK (version > 0),
  schema_version smallint NOT NULL CHECK (schema_version > 0),
  definition_canonical text NOT NULL CHECK (octet_length(definition_canonical) <= 65536),  -- canonical JSON (digest input)
  definition jsonb GENERATED ALWAYS AS (definition_canonical::jsonb) STORED,
  digest bytea NOT NULL,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, policy_key, version),
  FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id),
  CHECK (digest = sha256(convert_to(definition_canonical, 'UTF8'))),
  CHECK (jsonb_typeof(definition_canonical::jsonb) = 'object')
);

CREATE TABLE app.policy_activations (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  policy_id uuid NOT NULL,
  scope_type text NOT NULL CHECK (scope_type IN ('tenant','route','team')),
  model_route_id uuid, team_id uuid,
  is_relaxation boolean NOT NULL,           -- computed by the policy compiler against the currently active version
  requested_by uuid NOT NULL, requested_at timestamptz NOT NULL DEFAULT now(),
  approved_by uuid, active_from timestamptz,                -- set together; no scheduled activation in the MVP
  revoked_at timestamptz, revoked_by uuid,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, policy_id) REFERENCES app.policies (tenant_id, id),
  FOREIGN KEY (tenant_id, model_route_id) REFERENCES app.model_routes (tenant_id, id),
  FOREIGN KEY (tenant_id, team_id) REFERENCES app.teams (tenant_id, id),
  FOREIGN KEY (tenant_id, requested_by) REFERENCES app.memberships (tenant_id, id),
  FOREIGN KEY (tenant_id, approved_by) REFERENCES app.memberships (tenant_id, id),
  FOREIGN KEY (tenant_id, revoked_by) REFERENCES app.memberships (tenant_id, id),
  CHECK ((scope_type = 'route') = (model_route_id IS NOT NULL)),
  CHECK ((scope_type = 'team') = (team_id IS NOT NULL)),
  CHECK ((approved_by IS NULL) = (active_from IS NULL)),
  CHECK (NOT is_relaxation OR approved_by IS NULL OR approved_by <> requested_by),   -- four-eyes, part 1
  CHECK (revoked_at IS NULL OR active_from IS NULL OR revoked_at >= active_from)
);
-- at most one active activation per scope
CREATE UNIQUE INDEX policy_activations_active_tenant_uq ON app.policy_activations (tenant_id)
  WHERE scope_type = 'tenant' AND active_from IS NOT NULL AND revoked_at IS NULL;
CREATE UNIQUE INDEX policy_activations_active_route_uq ON app.policy_activations (tenant_id, model_route_id)
  WHERE scope_type = 'route' AND active_from IS NOT NULL AND revoked_at IS NULL;
CREATE UNIQUE INDEX policy_activations_active_team_uq ON app.policy_activations (tenant_id, team_id)
  WHERE scope_type = 'team' AND active_from IS NOT NULL AND revoked_at IS NULL;
CREATE INDEX policy_activations_policy_idx ON app.policy_activations (tenant_id, policy_id);

CREATE FUNCTION app.policy_activation_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'UPDATE' THEN   -- only approval and revocation may be added, each exactly once
    IF (NEW.tenant_id, NEW.id, NEW.policy_id, NEW.scope_type, NEW.is_relaxation, NEW.requested_by, NEW.requested_at)
       IS DISTINCT FROM
       (OLD.tenant_id, OLD.id, OLD.policy_id, OLD.scope_type, OLD.is_relaxation, OLD.requested_by, OLD.requested_at)
       OR NEW.model_route_id IS DISTINCT FROM OLD.model_route_id OR NEW.team_id IS DISTINCT FROM OLD.team_id
       OR (OLD.approved_by IS NOT NULL AND (NEW.approved_by, NEW.active_from) IS DISTINCT FROM (OLD.approved_by, OLD.active_from))
       OR (OLD.revoked_at IS NOT NULL AND (NEW.revoked_at, NEW.revoked_by) IS DISTINCT FROM (OLD.revoked_at, OLD.revoked_by))
    THEN RAISE EXCEPTION 'policy activation: immutable field changed' USING ERRCODE = 'insufficient_privilege';
    END IF;
  END IF;
  IF NEW.is_relaxation AND NEW.approved_by IS NOT NULL AND EXISTS (   -- four-eyes, part 2: author must not approve
       SELECT 1 FROM app.policies p
       WHERE p.tenant_id = NEW.tenant_id AND p.id = NEW.policy_id AND p.created_by = NEW.approved_by) THEN
    RAISE EXCEPTION 'policy activation: author must not approve a relaxation' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER policy_activations_guard BEFORE INSERT OR UPDATE ON app.policy_activations
  FOR EACH ROW EXECUTE FUNCTION app.policy_activation_guard();

-- ===== pseudonymisation key references (key material lives in the secret store) =====
CREATE TABLE app.tenant_actor_keys (        -- NEW
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  key_version smallint NOT NULL CHECK (key_version > 0),
  secret_ref text NOT NULL CHECK (secret_ref ~ '^[a-z0-9][a-z0-9/_.-]{2,199}$'),
  created_at timestamptz NOT NULL DEFAULT now(),
  retired_at timestamptz,                   -- no longer used for new events
  destroyed_at timestamptz,                 -- key material deleted in the secret store
  PRIMARY KEY (tenant_id, key_version),
  CHECK (destroyed_at IS NULL OR retired_at IS NOT NULL)
);
CREATE UNIQUE INDEX tenant_actor_keys_current_uq ON app.tenant_actor_keys (tenant_id) WHERE retired_at IS NULL;

-- ===== audit: append-only, monthly range partitions on created_at =====
CREATE TABLE app.request_events (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),            -- always the default: writers have no INSERT right on it
  request_id uuid NOT NULL,                                 -- generated by the gateway
  event_type text NOT NULL CHECK (event_type IN ('started','egress_authorized','completed','reconciled')),
  actor_type text NOT NULL CHECK (actor_type IN ('user','service_account')),
  actor_ref bytea NOT NULL CHECK (octet_length(actor_ref) = 16),
  actor_key_version smallint NOT NULL CHECK (actor_key_version > 0),
  policy_id uuid, route_id uuid,
  decision text CHECK (decision IN ('allow','pseudonymize','redact','block')),
  status text NOT NULL CHECK (status IN ('received','egress_authorized','succeeded','blocked_input','blocked_output',
    'rejected','provider_error','provider_timeout','privacy_unavailable','internal_error','abandoned','outcome_unknown')),
  reason_code text CHECK (reason_code ~ '^[a-z][a-z0-9_]{1,47}$'),
  input_category_counts jsonb NOT NULL DEFAULT '{}' CHECK (app.category_counts_valid(input_category_counts)),
  output_category_counts jsonb NOT NULL DEFAULT '{}' CHECK (app.category_counts_valid(output_category_counts)),
  latency_ms integer CHECK (latency_ms >= 0),
  provider_latency_ms integer CHECK (provider_latency_ms >= 0),
  tokens_in integer CHECK (tokens_in >= 0),
  tokens_out integer CHECK (tokens_out >= 0),
  estimated_cost_micros bigint CHECK (estimated_cost_micros >= 0),
  currency text CHECK (currency ~ '^[A-Z]{3}$'),
  engine_release text NOT NULL CHECK (engine_release ~ '^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$'),
  PRIMARY KEY (tenant_id, created_at, id),
  FOREIGN KEY (tenant_id, policy_id) REFERENCES app.policies (tenant_id, id),
  FOREIGN KEY (tenant_id, route_id) REFERENCES app.model_routes (tenant_id, id),
  CHECK ((event_type = 'started') = (status = 'received')),                      -- optional early event (ADR-013)
  CHECK ((event_type = 'egress_authorized') = (status = 'egress_authorized')),  -- mandatory before any provider call
  CHECK ((event_type = 'reconciled') = (status IN ('abandoned','outcome_unknown'))),
  CHECK (event_type <> 'egress_authorized' OR (policy_id IS NOT NULL AND route_id IS NOT NULL
                                               AND decision IN ('allow','pseudonymize','redact')))
) PARTITION BY RANGE (created_at);

CREATE TABLE app.admin_events (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  request_id uuid,
  actor_type text NOT NULL CHECK (actor_type IN ('user','service_account','platform_operator','system')),
  actor_ref bytea NOT NULL CHECK (octet_length(actor_ref) = 16),
  actor_key_version smallint NOT NULL CHECK (actor_key_version > 0),
  action text NOT NULL CHECK (action ~ '^[a-z_]{2,32}(\.[a-z_]{2,32}){1,2}$'),
  resource_type text CHECK (resource_type ~ '^[a-z_]{2,32}$'),
  resource_id uuid,
  outcome text NOT NULL DEFAULT 'success' CHECK (outcome IN ('success','denied','failed')),
  safe_metadata jsonb NOT NULL DEFAULT '{}' CHECK (app.safe_metadata_valid(safe_metadata)),
  PRIMARY KEY (tenant_id, created_at, id)
) PARTITION BY RANGE (created_at);

CREATE TABLE app.platform_events (          -- NEW: platform-level audit without tenant scope
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  actor_type text NOT NULL CHECK (actor_type IN ('platform_operator','system','migration')),
  actor_ref text NOT NULL CHECK (actor_ref ~ '^[A-Za-z0-9_.:-]{1,64}$'),
  action text NOT NULL CHECK (action ~ '^[a-z_]{2,32}(\.[a-z_]{2,32}){1,2}$'),
  tenant_id uuid,                           -- affected tenant; deliberately no FK (survives offboarding)
  safe_metadata jsonb NOT NULL DEFAULT '{}' CHECK (app.safe_metadata_valid(safe_metadata))
);
CREATE INDEX platform_events_created_idx ON app.platform_events (created_at);

CREATE TABLE app.audit_checkpoints (        -- NEW: batch digests, mirrored to separate storage
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  stream text NOT NULL CHECK (stream IN ('request_events','admin_events')),
  window_start timestamptz NOT NULL, window_end timestamptz NOT NULL,
  row_count bigint NOT NULL CHECK (row_count >= 0),
  rows_digest bytea NOT NULL CHECK (octet_length(rows_digest) = 32),
  prev_chain_digest bytea CHECK (octet_length(prev_chain_digest) = 32),
  chain_digest bytea NOT NULL CHECK (octet_length(chain_digest) = 32),
  export_ref text CHECK (export_ref ~ '^[A-Za-z0-9][A-Za-z0-9/_.=-]{2,255}$'),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, stream, window_start),
  CHECK (window_end > window_start)
);

-- ===== usage aggregates, deletion jobs =====
CREATE TABLE app.usage_daily (
  tenant_id uuid NOT NULL,
  day date NOT NULL,                        -- UTC day
  route_id uuid NOT NULL,
  currency text NOT NULL DEFAULT 'XXX' CHECK (currency ~ '^[A-Z]{3}$'),
  requests bigint NOT NULL DEFAULT 0 CHECK (requests >= 0),
  requests_blocked bigint NOT NULL DEFAULT 0 CHECK (requests_blocked >= 0),
  requests_with_usage bigint NOT NULL DEFAULT 0 CHECK (requests_with_usage >= 0),
  tokens_in bigint NOT NULL DEFAULT 0 CHECK (tokens_in >= 0),
  tokens_out bigint NOT NULL DEFAULT 0 CHECK (tokens_out >= 0),
  estimated_cost_micros bigint NOT NULL DEFAULT 0 CHECK (estimated_cost_micros >= 0),
  PRIMARY KEY (tenant_id, day, route_id, currency),
  FOREIGN KEY (tenant_id, route_id) REFERENCES app.model_routes (tenant_id, id)
);
CREATE INDEX usage_daily_route_idx ON app.usage_daily (tenant_id, route_id);

CREATE TABLE app.deletion_jobs (
  tenant_id uuid NOT NULL REFERENCES app.tenants (id),
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  scope text NOT NULL CHECK (scope IN ('tenant_offboarding','membership_erasure','service_account_erasure')),
  subject_id uuid,                          -- membership / service account for partial scopes
  status text NOT NULL DEFAULT 'requested' CHECK (status IN
    ('requested','approved','running','completed','failed','cancelled','blocked_legal_hold')),
  requested_by uuid,                        -- membership; NULL = platform operator (see platform_events)
  requested_at timestamptz NOT NULL DEFAULT now(),
  not_before timestamptz NOT NULL DEFAULT now(),            -- contractual grace period
  started_at timestamptz, completed_at timestamptz,
  backups_purged_after timestamptz,                         -- completed_at + backup retention
  row_counts jsonb NOT NULL DEFAULT '{}' CHECK (app.safe_metadata_valid(row_counts)),
  PRIMARY KEY (tenant_id, id),
  CHECK ((scope = 'tenant_offboarding') = (subject_id IS NULL)),
  CHECK ((status = 'completed') = (completed_at IS NOT NULL)),
  CHECK (completed_at IS NULL OR started_at IS NOT NULL)
);
CREATE UNIQUE INDEX deletion_jobs_one_open_offboarding_uq ON app.deletion_jobs (tenant_id)
  WHERE scope = 'tenant_offboarding' AND status IN ('requested','approved','running','blocked_legal_hold');

-- ===== triggers: immutability, append-only, optimistic locking =====
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['policies','request_events','admin_events','audit_checkpoints'] LOOP
    EXECUTE format('CREATE TRIGGER %I BEFORE UPDATE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.reject_mutation()', t || '_no_update', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['policies','request_events','admin_events'] LOOP
    EXECUTE format('CREATE TRIGGER %I BEFORE TRUNCATE ON app.%I FOR EACH STATEMENT EXECUTE FUNCTION app.reject_mutation()', t || '_no_truncate', t);
  END LOOP;
  CREATE TRIGGER platform_events_no_change BEFORE UPDATE OR DELETE ON app.platform_events
    FOR EACH ROW EXECUTE FUNCTION app.reject_mutation();
  FOREACH t IN ARRAY ARRAY['tenants','memberships','teams','service_accounts','provider_configs','model_routes'] LOOP
    EXECUTE format('CREATE TRIGGER %I BEFORE UPDATE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.touch_row()', t || '_touch', t);
  END LOOP;
END $$;
```

</details>

Hinweise zum Entwurf:

- Die Wertebereiche für Aufbewahrung (1–730 Tage, 1–36 Monate) und die Liste in `category_counts_valid` sind **Annahmen**; die verbindliche Kategorien-Taxonomie liefert der Track privacy.
- `allowed_data_classes` prüft nur die Klassennamen aus Master v0.2 §03. Welche Klassen eine Route höchstens zulassen darf (Plattform-Minimum), entscheidet der Policy-Compiler, nicht die DB (GAP-DATA-15).
- Indizes: jeder Index beginnt mit `tenant_id`; die in §05 verlangten Indizes `(tenant_id, created_at)`, `(tenant_id, request_id)`, `(tenant_id, alias)` sind durch PK, Partitions-Unique-Index und UNIQUE abgedeckt. Weitere Audit-Filterindizes (Route, Action) bewusst erst nach `EXPLAIN ANALYZE` mit realistischen Mengen, weil jeder Index jeden Audit-Insert verteuert.

## 6. RLS-Konzept

### 6.1 Tenant-Kontext

- **Quelle:** ausschliesslich die verifizierte Identität (geprüfter API-Key oder gültige Session mit geprüfter Membership), nie ein Client-Header (Master v0.2 §05, P02).
- **Mechanik:** erste Anweisung jeder Transaktion ist `SELECT set_config('app.tenant_id', $1, true)`. `set_config` statt `SET LOCAL`, weil `SET` keine Bind-Parameter annimmt (Spike) und der Wert sonst in den SQL-Text interpoliert werden müsste.
- **Fehlender Kontext:** `app.current_tenant_id()` liefert NULL; `tenant_id = NULL` ist nie wahr. Lesen ergibt null Zeilen, Schreiben scheitert an `WITH CHECK`. Nach Transaktionsende liefert `current_setting` den leeren String, nicht NULL, deshalb `nullif(…, '')` (Spike). Ein ungültiger Wert bricht mit Typfehler ab.
- **Zusätzlich in der App:** ein einziger Einstiegspunkt (`tenant_tx(tenant_id)`) öffnet Transaktion und Kontext; direkter Zugriff auf Pool oder Engine ist per Lint-Regel verboten. Fehlt der Kontext, soll die App laut scheitern statt «leer» zu antworten.

```python
# Skizze (nicht ausgeführt): einziger Weg zu einer mandantengebundenen DB-Verbindung
@asynccontextmanager
async def tenant_tx(pool, tenant_id: UUID):        # tenant_id stammt aus der verifizierten Identität
    async with pool.acquire() as conn, conn.transaction():
        await conn.execute("SELECT set_config('app.tenant_id', $1, true)", str(tenant_id))
        yield conn
```

```mermaid
sequenceDiagram
  autonumber
  participant G as Gateway
  participant AU as Pool auth
  participant DP as Pool data
  participant AW as Pool audit
  participant P as Provider
  G->>AU: authn.find_api_key(prefix)
  AU-->>G: Kandidat mit tenant_id, digest, pepper_version, usable
  Note over G: HMAC berechnen und konstantzeitlich vergleichen, erst danach gilt tenant_id als verifiziert
  G->>DP: BEGIN, set_config, Policy und Route lesen, COMMIT
  opt frühes Ereignis, nur bei ADR-013 Variante a
    G->>AW: BEGIN, set_config, INSERT started, COMMIT
  end
  Note over G: Detektion, Entscheid, Transformation ohne offene DB-Transaktion
  G->>AW: BEGIN, set_config, INSERT egress_authorized, COMMIT
  Note over G: Schreibfehler bei egress_authorized bedeutet kein Provideraufruf
  G->>P: transformierte Anfrage
  P-->>G: Antwort, lokal gepuffert und gefiltert
  G->>AW: BEGIN, set_config, INSERT completed und UPSERT usage_daily, COMMIT
  Note over G: Schreibfehler beim Abschluss bedeutet Antwort sperren und Alarm
```

Während des Provideraufrufs ist keine DB-Transaktion offen und keine Verbindung belegt.

### 6.2 Policies

Jede Tabelle im Schema `app` erhält `ENABLE` und `FORCE ROW LEVEL SECURITY` (auch `tenants`, `identities`, `web_sessions`, `platform_events` und jede Partition). Zwei Ebenen: eine **restriktive** Policy `tenant_guard` für alle Laufzeitrollen (wird mit UND verknüpft und begrenzt damit auch künftige, zu weit gefasste Policies) und **permissive** Policies, die je Rolle festlegen, was überhaupt erlaubt ist. Welche Befehle eine Rolle ausführen darf, regeln die GRANTs (6.4).

<details><summary>SQL: Policies</summary>

```sql
-- guard helpers (SECURITY INVOKER: evaluated with the caller's own policies)
CREATE FUNCTION app.offboarding_running() RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM app.deletion_jobs j
                 WHERE j.tenant_id = app.current_tenant_id()
                   AND j.scope = 'tenant_offboarding' AND j.status = 'running') $$;

CREATE FUNCTION app.audit_delete_cutoff() RETURNS timestamptz LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN t.legal_hold THEN NULL                      -- nothing may be deleted
              WHEN app.offboarding_running() THEN 'infinity'::timestamptz
              ELSE now() - make_interval(days => t.audit_retention_days) END
  FROM app.tenants t WHERE t.id = app.current_tenant_id() $$;

CREATE FUNCTION app.usage_delete_cutoff() RETURNS date LANGUAGE sql STABLE AS $$
  SELECT CASE WHEN t.legal_hold THEN NULL
              WHEN app.offboarding_running() THEN 'infinity'::date
              ELSE (current_date - make_interval(months => t.usage_retention_months))::date END
  FROM app.tenants t WHERE t.id = app.current_tenant_id() $$;

-- 1) every table: ENABLE + FORCE (owner is subject to RLS as well)
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT c.oid::regclass AS tbl FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'app' AND c.relkind IN ('r','p') LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', r.tbl);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', r.tbl);
  END LOOP;
END $$;

-- 2) tenant-scoped tables: restrictive guard for all runtime roles + permissive access
DO $$
DECLARE t text;
  runtime constant text := 'gw_data_plane, gw_control_plane, gw_audit_writer, gw_maintenance, gw_provisioner';
  pred    constant text := 'tenant_id = (SELECT app.current_tenant_id())';
BEGIN
  FOREACH t IN ARRAY ARRAY['memberships','membership_roles','invitations','teams','team_members',
      'service_accounts','api_keys','provider_configs','model_routes','route_grants','policies',
      'policy_activations','tenant_actor_keys','request_events','admin_events','audit_checkpoints',
      'usage_daily','deletion_jobs'] LOOP
    EXECUTE format('CREATE POLICY tenant_guard ON app.%I AS RESTRICTIVE FOR ALL TO %s USING (%s) WITH CHECK (%s)',
                   t, runtime, pred, pred);
  END LOOP;
  -- configuration tables: commands are limited by GRANTs (matrix), rows by tenant
  FOREACH t IN ARRAY ARRAY['memberships','membership_roles','invitations','teams','team_members',
      'service_accounts','api_keys','provider_configs','model_routes','route_grants','policies',
      'policy_activations','tenant_actor_keys','deletion_jobs'] LOOP
    EXECUTE format('CREATE POLICY tenant_access ON app.%I FOR ALL TO gw_data_plane, gw_control_plane, gw_provisioner, gw_maintenance USING (%s) WITH CHECK (%s)',
                   t, pred, pred);
    -- maintenance may delete configuration only while an offboarding job is running
    EXECUTE format('CREATE POLICY offboarding_only ON app.%I AS RESTRICTIVE FOR DELETE TO gw_maintenance USING ((SELECT app.offboarding_running()))', t);
  END LOOP;
END $$;

-- 3) tenants (keyed by id)
CREATE POLICY tenants_self        ON app.tenants FOR SELECT TO gw_data_plane, gw_control_plane
  USING (id = (SELECT app.current_tenant_id()));
CREATE POLICY tenants_self_update ON app.tenants FOR UPDATE TO gw_control_plane, gw_maintenance
  USING (id = (SELECT app.current_tenant_id())) WITH CHECK (id = (SELECT app.current_tenant_id()));
CREATE POLICY tenants_list        ON app.tenants FOR SELECT TO gw_maintenance, gw_provisioner, gw_authn_definer USING (true);
CREATE POLICY tenants_provision   ON app.tenants FOR INSERT TO gw_provisioner WITH CHECK (true);
CREATE POLICY tenants_operate     ON app.tenants FOR UPDATE TO gw_provisioner USING (true) WITH CHECK (true);

-- 4) global identities and pre-tenant lookups: only the definer role
CREATE POLICY identities_authn ON app.identities FOR ALL TO gw_authn_definer USING (true) WITH CHECK (true);
CREATE POLICY sessions_authn ON app.web_sessions FOR ALL TO gw_authn_definer USING (true) WITH CHECK (true);
CREATE POLICY authn_lookup ON app.api_keys         FOR SELECT TO gw_authn_definer USING (true);
CREATE POLICY authn_lookup ON app.service_accounts FOR SELECT TO gw_authn_definer USING (true);
CREATE POLICY authn_lookup ON app.memberships      FOR SELECT TO gw_authn_definer USING (true);
CREATE POLICY authn_lookup ON app.membership_roles FOR SELECT TO gw_authn_definer USING (true);

-- 5) audit: append-only
CREATE POLICY audit_append ON app.request_events FOR INSERT TO gw_audit_writer, gw_maintenance
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY audit_read   ON app.request_events FOR SELECT TO gw_control_plane, gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY audit_retention ON app.request_events FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND created_at < (SELECT app.audit_delete_cutoff()));

CREATE POLICY audit_append ON app.admin_events FOR INSERT TO gw_control_plane, gw_audit_writer, gw_provisioner, gw_maintenance
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY audit_read   ON app.admin_events FOR SELECT TO gw_control_plane, gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY audit_retention ON app.admin_events FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND created_at < (SELECT app.audit_delete_cutoff()));

CREATE POLICY checkpoint_rw ON app.audit_checkpoints FOR ALL TO gw_maintenance, gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY offboarding_only ON app.audit_checkpoints AS RESTRICTIVE FOR DELETE TO gw_maintenance
  USING ((SELECT app.offboarding_running()));

CREATE POLICY platform_append ON app.platform_events FOR INSERT TO gw_provisioner, gw_maintenance WITH CHECK (true);
CREATE POLICY platform_read   ON app.platform_events FOR SELECT TO gw_provisioner USING (true);

-- 6) usage: upsert by the audit writer, read by control plane, retention by maintenance
CREATE POLICY usage_upsert ON app.usage_daily FOR ALL TO gw_audit_writer
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY usage_read ON app.usage_daily FOR SELECT TO gw_control_plane, gw_data_plane, gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY usage_retention ON app.usage_daily FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND day < (SELECT app.usage_delete_cutoff()));

-- 7) invitation redemption (definer role creates identity + membership atomically)
CREATE POLICY authn_redeem_read  ON app.invitations      FOR SELECT TO gw_authn_definer USING (true);
CREATE POLICY authn_redeem_mark  ON app.invitations      FOR UPDATE TO gw_authn_definer USING (true) WITH CHECK (true);
CREATE POLICY authn_redeem_add   ON app.memberships      FOR INSERT TO gw_authn_definer WITH CHECK (true);
CREATE POLICY authn_redeem_roles ON app.membership_roles FOR INSERT TO gw_authn_definer WITH CHECK (true);
```

</details>

Bemerkenswert: Die Löschrechte der Maintenance-Rolle sind **in der Policy** begrenzt. Audit-Zeilen sind nur löschbar, wenn sie älter als die Frist des jeweiligen Mandanten sind und kein Legal Hold besteht; Konfiguration nur, solange für den Mandanten ein Offboarding-Job im Status `running` existiert (Spike: Fälle T05-26 bis T05-30).

### 6.3 DB-Rollen

| Rolle (NOLOGIN) | Login-Rolle / Pool | Verwendung | Kernbeschränkung |
|---|---|---|---|
| `gw_owner` | `gw_migrator` (nur Deploy-Pipeline) | besitzt Schemas und Objekte, führt Migrationen aus | kein SUPERUSER, kein BYPASSRLS; wegen FORCE sieht sie null Datenzeilen (Spike) |
| `gw_data_plane` | `gw_app_data` | liest Konfigurations-Snapshot (Policy, Route, Grants, Limits) | kein Schreiben ausser `api_keys.last_used_on`; kein Zugriff auf Audit, Identitäten, Digests |
| `gw_control_plane` | `gw_app_control` | Admin-API: Konfiguration pflegen, Audit/Usage lesen, `admin_events` anfügen | Spaltenrechte; `api_keys.digest` nur schreibbar; kein UPDATE/DELETE auf Policies und Audit |
| `gw_audit_writer` | `gw_app_audit` | `request_events` anfügen, `usage_daily` hochzählen | nur INSERT; `id`/`created_at` nicht setzbar; kein SELECT/UPDATE/DELETE auf Ereignisse |
| `gw_auth_lookup` | `gw_app_auth` | ruft sieben `authn`-Funktionen auf (API-Key, Identität, Einladung, vier Session-Funktionen) | keinerlei Tabellenrechte, kein USAGE auf Schema `app` |
| `gw_authn_definer` | keine | Owner der `authn`-Funktionen | nur innerhalb der Funktionen wirksam; Spaltenrechte, explizite Policies |
| `gw_maintenance` | `gw_job_maint` | Retention, Export/Checkpoints, Reconciler, Offboarding, Partitionen, Bereinigung abgelaufener Sessions | Löschen nur gemäss Policy (6.2); Mandantenliste ohne Anzeigenamen; keine Digests |
| `gw_provisioner` | `gw_app_provision` | Plattform-Workflows: Mandant anlegen/sperren, Legal Hold, Offboarding freigeben | kein Zugriff auf Mandantenkonfiguration, Policies, Audit |

Ein allfälliger logischer Dump braucht eine weitere, hier nicht angelegte Rolle mit `BYPASSRLS` (6.5, Zeile 7); bevorzugt sind physische Backups (Track infra).

**Getrennte Pools statt `SET ROLE`.** Variante A (empfohlen): je Funktionsrolle eine Login-Rolle mit eigenem Pool. Variante B: eine Login-Rolle, die per `SET LOCAL ROLE` wechselt; weniger Verbindungen, aber eine SQL-Injection könnte die Rolle selbst wechseln. In Variante A scheitert `SET ROLE` auf eine fremde Funktionsrolle (Spike). Einschränkung: Im modularen Monolithen (Master v0.2 §02) hält derselbe Prozess die Zugangsdaten mehrerer Rollen; die Trennung schützt vor Logikfehlern und Injection, nicht vor einer Kompromittierung des Prozesses. Bei getrennt ausgerollter Datenebene erhält diese nur `data`, `audit` und `auth`.

### 6.4 Rechte-Matrix (Rolle × Tabelle × Operation)

S = SELECT, I = INSERT, U = UPDATE, D = DELETE. `*` = nur ausgewählte Spalten. `°` = Löschen nur während laufendem Offboarding. `^` = Löschen nur jenseits der Aufbewahrungsfrist und ohne Legal Hold (oder im Offboarding). Leer = kein Recht. AD wirkt nur innerhalb der `authn`-Funktionen.

| Tabelle | DP `gw_data_plane` | CP `gw_control_plane` | AW `gw_audit_writer` | AD `gw_authn_definer` | MT `gw_maintenance` | PV `gw_provisioner` |
|---|---|---|---|---|---|---|
| tenants | S* (id, status) | S, U* (display_name) | | S* | S* (ohne display_name), U* (Grabstein) | S, I*, U* (Status, Fristen, Legal Hold) |
| identities | | | | S, I, U*, D | | |
| memberships | S | S, U* (Status, Entfernen) | | S, I* | S, D° | |
| membership_roles | S | S, I, D | | S, I* | S, D° | |
| invitations | | S* (ohne Digest), I*, U* (Widerruf) | | S, U* (Einlösen) | S* (IDs), D° | I* |
| web_sessions | | | | S, I, U*, D | | |
| teams | S | S, I, U* | | | S, D° | |
| team_members | S | S, I, D | | | S, D° | |
| service_accounts | S | S, I, U* | | S* | S, D° | |
| api_keys | S* (ohne Prefix/Digest), U* (last_used_on) | S* (ohne Digest), I*, U* (Widerruf) | | S* | S* (IDs), D° | |
| provider_configs | S | S, I, U* | | | S, D° | |
| model_routes | S | S, I, U* | | | S, D° | |
| route_grants | S | S, I, D | | | S, D° | |
| policies | S | S, I | | | S, D° | |
| policy_activations | S | S, I, U* (Freigabe, Widerruf) | | | S, D° | |
| tenant_actor_keys | S | S | | | S, I, U*, D° | I* |
| request_events | | S | I* | | S, I* (reconciled), D^ | |
| admin_events | | S, I* | I* | | S, I*, D^ | I* |
| platform_events | | | | | I | S, I |
| audit_checkpoints | | S | | | S, I, D° | |
| usage_daily | S | S | S, I, U* (Zähler) | | S, D^ | |
| deletion_jobs | | S, I* (Antrag) | | | S, U* (Fortschritt) | S, I*, U* (Freigabe) |

Funktionen: `gw_auth_lookup` darf ausschliesslich `authn.find_api_key`, `authn.resolve_identity`, `authn.redeem_invitation`, `authn.create_session`, `authn.resolve_session`, `authn.select_session_tenant` und `authn.revoke_session` ausführen; `gw_maintenance` zusätzlich `maint.ensure_event_partitions`, `maint.drop_empty_event_partition`, `authn.purge_orphan_identities`, `authn.purge_expired_sessions`. `EXECUTE` für PUBLIC ist entzogen. `gw_owner`/`gw_migrator`: DDL auf allem, aber wegen FORCE ohne Zeilenzugriff. Kein `GRANT ALL`, kein TRUNCATE-Recht für irgendeine Laufzeitrolle.

<details><summary>SQL: Rechte (vollständig)</summary>

```sql
GRANT USAGE ON SCHEMA app   TO gw_data_plane, gw_control_plane, gw_audit_writer, gw_maintenance, gw_provisioner, gw_authn_definer;
GRANT USAGE ON SCHEMA authn TO gw_auth_lookup, gw_maintenance;
GRANT USAGE ON SCHEMA maint TO gw_maintenance;
GRANT EXECUTE ON FUNCTION app.current_tenant_id() TO gw_data_plane, gw_control_plane, gw_audit_writer, gw_maintenance, gw_provisioner;
GRANT EXECUTE ON FUNCTION app.offboarding_running(), app.audit_delete_cutoff(), app.usage_delete_cutoff() TO gw_maintenance;
GRANT EXECUTE ON FUNCTION app.category_counts_valid(jsonb), app.safe_metadata_valid(jsonb)
  TO gw_control_plane, gw_audit_writer, gw_maintenance, gw_provisioner;
GRANT EXECUTE ON FUNCTION maint.ensure_event_partitions(integer), maint.drop_empty_event_partition(text, date) TO gw_maintenance;

-- authn definer: exactly the columns the lookups need
GRANT SELECT (tenant_id, id, service_account_id, prefix, digest, pepper_version, expires_at, revoked_at) ON app.api_keys TO gw_authn_definer;
GRANT SELECT (tenant_id, id, scopes, status) ON app.service_accounts TO gw_authn_definer;
GRANT SELECT (id, slug, display_name, status) ON app.tenants TO gw_authn_definer;
GRANT SELECT, INSERT, UPDATE (oidc_subject, status), DELETE ON app.identities TO gw_authn_definer;
GRANT SELECT, INSERT (tenant_id, identity_id) ON app.memberships TO gw_authn_definer;
GRANT SELECT, INSERT (tenant_id, membership_id, role, granted_by) ON app.membership_roles TO gw_authn_definer;
GRANT SELECT, UPDATE (redeemed_at, redeemed_membership_id) ON app.invitations TO gw_authn_definer;
GRANT SELECT, INSERT, UPDATE (tenant_id, membership_id, idle_expires_at, revoked_at), DELETE ON app.web_sessions TO gw_authn_definer;

-- data plane: read configuration snapshot, nothing else
GRANT SELECT (id, status) ON app.tenants TO gw_data_plane;
GRANT SELECT ON app.memberships, app.membership_roles, app.teams, app.team_members, app.service_accounts,
                app.provider_configs, app.model_routes, app.route_grants, app.policies,
                app.policy_activations, app.tenant_actor_keys, app.usage_daily TO gw_data_plane;
GRANT SELECT (tenant_id, id, service_account_id, expires_at, revoked_at, last_used_on), UPDATE (last_used_on)
  ON app.api_keys TO gw_data_plane;

-- control plane
GRANT SELECT, UPDATE (display_name) ON app.tenants TO gw_control_plane;
GRANT SELECT, UPDATE (status, identity_id, removed_at) ON app.memberships TO gw_control_plane;
GRANT SELECT, INSERT, DELETE ON app.membership_roles, app.team_members, app.route_grants TO gw_control_plane;
GRANT SELECT (tenant_id, id, roles, created_by, created_at, expires_at, redeemed_at, redeemed_membership_id, revoked_at),
      INSERT (tenant_id, token_digest, pepper_version, roles, created_by, expires_at), UPDATE (revoked_at)
  ON app.invitations TO gw_control_plane;
GRANT SELECT, INSERT, UPDATE (name, status) ON app.teams TO gw_control_plane;
GRANT SELECT, INSERT, UPDATE (name, team_id, scopes, status) ON app.service_accounts TO gw_control_plane;
GRANT SELECT (tenant_id, id, service_account_id, prefix, pepper_version, created_by, created_at, expires_at, revoked_at, revoked_by, last_used_on),
      INSERT (tenant_id, service_account_id, prefix, digest, pepper_version, created_by, expires_at),
      UPDATE (revoked_at, revoked_by)
  ON app.api_keys TO gw_control_plane;                       -- digest is write-only for the control plane
GRANT SELECT, INSERT, UPDATE (name, secret_ref, endpoint_ref, region_claim, evidence_ref, status, approved_at, approved_by)
  ON app.provider_configs TO gw_control_plane;
GRANT SELECT, INSERT, UPDATE (alias, model_id, allowed_data_classes, price_in_micros_per_1k, price_out_micros_per_1k, currency, status)
  ON app.model_routes TO gw_control_plane;
GRANT SELECT, INSERT ON app.policies TO gw_control_plane;
GRANT SELECT, INSERT, UPDATE (approved_by, active_from, revoked_at, revoked_by) ON app.policy_activations TO gw_control_plane;
GRANT SELECT ON app.tenant_actor_keys, app.request_events, app.admin_events, app.audit_checkpoints, app.usage_daily TO gw_control_plane;
GRANT INSERT (tenant_id, request_id, actor_type, actor_ref, actor_key_version, action, resource_type, resource_id, outcome, safe_metadata)
  ON app.admin_events TO gw_control_plane, gw_audit_writer, gw_provisioner, gw_maintenance;
GRANT SELECT, INSERT (tenant_id, scope, subject_id, requested_by, not_before) ON app.deletion_jobs TO gw_control_plane;

-- audit writer: append events (id/created_at always come from defaults), increment usage
GRANT INSERT (tenant_id, request_id, event_type, actor_type, actor_ref, actor_key_version, policy_id, route_id,
              decision, status, reason_code, input_category_counts, output_category_counts, latency_ms,
              provider_latency_ms, tokens_in, tokens_out, estimated_cost_micros, currency, engine_release)
  ON app.request_events TO gw_audit_writer, gw_maintenance;
GRANT SELECT, INSERT, UPDATE (requests, requests_blocked, requests_with_usage, tokens_in, tokens_out, estimated_cost_micros)
  ON app.usage_daily TO gw_audit_writer;

-- maintenance: retention, export checkpoints, offboarding
GRANT SELECT (id, slug, status, audit_retention_days, usage_retention_months, legal_hold, deleted_at),
      UPDATE (slug, display_name, status, deleted_at) ON app.tenants TO gw_maintenance;
GRANT SELECT, DELETE ON app.request_events, app.admin_events, app.usage_daily, app.memberships, app.membership_roles,
      app.teams, app.team_members, app.service_accounts, app.provider_configs, app.model_routes, app.route_grants,
      app.policies, app.policy_activations TO gw_maintenance;
GRANT SELECT (tenant_id, id), DELETE ON app.api_keys, app.invitations TO gw_maintenance;   -- no digests
GRANT SELECT, INSERT, DELETE ON app.audit_checkpoints TO gw_maintenance;
GRANT SELECT, INSERT, UPDATE (retired_at, destroyed_at), DELETE ON app.tenant_actor_keys TO gw_maintenance;
GRANT SELECT, UPDATE (status, started_at, completed_at, backups_purged_after, row_counts) ON app.deletion_jobs TO gw_maintenance;
GRANT INSERT ON app.platform_events TO gw_maintenance, gw_provisioner;

-- provisioner (platform operator workflows)
GRANT SELECT, INSERT (slug, display_name, status, audit_retention_days, usage_retention_months),
      UPDATE (display_name, status, audit_retention_days, usage_retention_months, legal_hold) ON app.tenants TO gw_provisioner;
GRANT INSERT (tenant_id, token_digest, pepper_version, roles, expires_at) ON app.invitations TO gw_provisioner;
GRANT INSERT (tenant_id, key_version, secret_ref) ON app.tenant_actor_keys TO gw_provisioner;
GRANT SELECT, INSERT (tenant_id, scope, subject_id, not_before), UPDATE (status, not_before) ON app.deletion_jobs TO gw_provisioner;
GRANT SELECT ON app.platform_events TO gw_provisioner;
```

</details>

Folge der Spaltenrechte: `SELECT *` scheitert für eingeschränkte Rollen (Spike); das ORM-Mapping der Control Plane darf `digest` nicht laden.

### 6.5 Fallstricke

| Nr. | Thema | Risiko | Regel | Beleg |
|---|---|---|---|---|
| 1 | Session-`SET` statt transaktionslokal | Kontext wandert mit der Verbindung zum nächsten Request | nur `set_config(…, true)` in expliziter Transaktion; nach COMMIT/ROLLBACK ist der Kontext leer | Spike |
| 2 | Autocommit ohne `BEGIN` | Kontext gilt nur für die eine Anweisung, Folgeabfragen sehen nichts; Fehlerbild «leer» statt Fehler. Mehrere Anweisungen in einer Simple-Query-Nachricht bilden dagegen eine implizite Transaktion, das Verhalten ist also treiberabhängig | Wrapper erzwingt Transaktion; nie auf implizite Transaktionen bauen | Spike |
| 3 | Pool des Treibers (asyncpg, psycopg, SQLAlchemy) | wiederverwendete Verbindungen, abgebrochene Tasks, Exceptions mitten in der Transaktion | Kontext nur transaktionslokal; asyncpg führt bei Rückgabe zusätzlich `RESET ALL` aus [Q3]; Tests T05-11 bis T05-13 | Doku; Integration offen |
| 4 | PgBouncer im Transaction Mode | `SET/RESET` und Session-Advisory-Locks werden «Never» unterstützt; Protokoll-Prepared-Statements nur mit `max_prepared_statements > 0` (seit 1.21.0) [Q4]; die asyncpg-FAQ empfiehlt weiterhin `statement_cache_size=0` [Q3] | transaktionslokaler Kontext ist kompatibel; Prepared-Statement-Verhalten im Spike klären. MVP ohne PgBouncer planen (Annahme: wenige Dutzend Verbindungen) | Doku; Spike offen |
| 5 | Kontextwert ist frei setzbar | wer beliebiges SQL als App-Rolle ausführt, wählt den Mandanten selbst | ausschliesslich parametrisierte Abfragen, kein dynamisches SQL, SAST-Regel; RLS nie als alleinige Grenze darstellen | Spike |
| 6 | Owner und `FORCE` | ohne FORCE umgeht der Owner RLS; mit FORCE sieht er null Zeilen, auch in Prüfabfragen («ist die Partition leer?» wäre immer wahr) | FORCE überall; Datenmigrationen je Mandant mit Kontext planen; Leerprüfung nur wie in `maint.drop_empty_event_partition` | Spike |
| 7 | Superuser, `BYPASSRLS`, `pg_dump` | umgehen RLS immer [Q5]; `pg_dump` setzt `row_security = off` und bricht als Owner mit Fehler ab [Q6] | App-Rollen nie Superuser/BYPASSRLS; Start-Selbsttest der App (`rolsuper`, `rolbypassrls`, Besitz); logische Dumps nur mit eigener, eng verwahrter Rolle | Spike, Doku |
| 8 | Views | View läuft mit Rechten des View-Owners; ohne FORCE zeigte eine Owner-View beide Mandanten | Views nur `WITH (security_invoker = true)`; CI-Katalogtest. Materialized Views kennen keine RLS und sind für Mandantendaten verboten | Spike |
| 9 | `SECURITY DEFINER` | Funktion läuft als ihr Owner; gehört sie `gw_owner`, sieht sie unter FORCE nichts; gehört sie einem Superuser, sieht sie alles | nur in `authn`/`maint`, eigene Definer-Rolle, fester `search_path`, kein EXECUTE für PUBLIC, nur Punkt-Lookups, kein dynamisches SQL aus Parametern | Spike |
| 10 | Partitionen | Policies und Rechte der Elterntabelle gelten nicht beim Direktzugriff auf eine Partition | keine GRANTs auf Partitionen; jede Partition `ENABLE` + `FORCE` ohne Policies; Zugriff nur über die Elterntabelle | Spike |
| 11 | FK- und Unique-Prüfungen | umgehen RLS, möglicher Seitenkanal [Q5] | zusammengesetzte FKs plus `WITH CHECK` beschränken Prüfungen auf den eigenen Mandanten; global eindeutig sind nur serverseitig erzeugte Zufallswerte (`prefix`, `token_digest`) und `slug` (nur Provisioner). Prefix-Kollision serverseitig neu würfeln, nie melden | Spike |
| 12 | Sequenzen | globale Zähler verraten Aktivität anderer Mandanten | keine Sequenzen, keine `serial`/`identity`-Spalten | Entwurf |
| 13 | `COPY` | `COPY FROM` wird mit RLS nicht unterstützt; `COPY TO` wendet SELECT-Policies an [Q7] | Batch-Schreiben als Multi-Row-INSERT; Exporte über `COPY (SELECT …) TO` im Tenant-Kontext | Spike |
| 14 | `TRUNCATE`, `REFERENCES` | nicht von RLS erfasst [Q5] | keine solchen Rechte für Laufzeitrollen; TRUNCATE-Trigger auf Policies und Audit | Spike |
| 15 | Background-Jobs | kein Request-Kontext; Versuchung, «über alle Mandanten» zu arbeiten | Job iteriert die Mandantenliste und öffnet je Mandant eine eigene Transaktion mit Kontext; ohne Kontext löscht er null Zeilen | Spike |
| 16 | Lange Transaktionen | offene Transaktion während des Provideraufrufs blockiert Pool und VACUUM | wenige kurze Transaktionen (6.1); `idle_in_transaction_session_timeout` und `statement_timeout` je Rolle; `transaction_timeout` erst ab PostgreSQL 17 [Q1] | Entwurf |
| 17 | Fehlermeldungen und Serverlog | Constraint-Fehler können Zeilenwerte nennen; `log_parameter_max_length` loggt Bind-Parameter standardmässig vollständig [Q8] | DB-Fehler nie an Clients durchreichen; `log_parameter_max_length = 0`, `log_parameter_max_length_on_error = 0`, `log_error_verbosity = terse` | Doku |
| 18 | Policy-Kosten | Funktionsaufruf je Zeile | Prädikat als `(SELECT app.current_tenant_id())`: wird einmal je Anweisung als InitPlan ausgewertet | Spike (EXPLAIN) |
| 19 | Replikation, CDC | logische Replikation und Dumps arbeiten an RLS vorbei | keine CDC-Pipeline auf Mandantentabellen ohne eigenes Review | UNVERIFIZIERT (Modellwissen) |

## 7. Lookup vor dem Tenant-Kontext

Bevor ein Request authentisiert ist, gibt es keinen Mandanten. Trotzdem muss die DB befragt werden: Prefix → API-Key-Kandidat, `(issuer, subject)` → Memberships, Session-Cookie → Identität und gewählter Mandant, Einladungs-Token → Mandant.

| Option | Beschreibung | Bewertung |
|---|---|---|
| A | `SECURITY DEFINER`-Funktionen einer eigenen Definer-Rolle mit expliziten `FOR SELECT … USING (true)`-Policies und Spaltenrechten; aufrufbar nur von `gw_auth_lookup` | **Empfohlen.** Nur Punkt-Lookups, keine Aufzählung; Ausnahme ist im Katalog sichtbar (`pg_policies`); kein BYPASSRLS |
| B | Direkte Policy `USING (true)` für die Auth-Rolle auf `api_keys` und `memberships` | einfacher, aber die Rolle kann alle Prefixe, Digests und Mandantenzuordnungen aufzählen |
| C | Globale Indextabelle ohne RLS (`prefix → tenant_id`), danach normaler Zugriff im Kontext | zwei Schritte, zweite Wahrheit; Aufzählung der Zuordnung möglich |
| D | Mandanten-Kennung im Schlüssel selbst, Kontext aus dem noch ungeprüften Token setzen, Digest danach unter RLS prüfen | käme ohne Ausnahme aus, setzt den Kontext aber aus einem Client-Wert und verletzt damit den Wortlaut von Master v0.2 §05; nicht empfohlen |
| E | Auth-Rolle mit `BYPASSRLS` | durch Master v0.2 §05 ausgeschlossen |

<details><summary>SQL: Lookup-Funktionen (Option A)</summary>

```sql
-- ---------- pre-tenant lookups ----------
CREATE FUNCTION authn.find_api_key(p_prefix text)
RETURNS TABLE (tenant_id uuid, api_key_id uuid, service_account_id uuid, digest bytea,
               pepper_version smallint, scopes text[], usable boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
  SELECT k.tenant_id, k.id, k.service_account_id, k.digest, k.pepper_version, s.scopes,
         (k.revoked_at IS NULL AND k.expires_at > now() AND s.status = 'active' AND t.status = 'active')
  FROM app.api_keys k
  JOIN app.service_accounts s ON s.tenant_id = k.tenant_id AND s.id = k.service_account_id
  JOIN app.tenants t ON t.id = k.tenant_id
  WHERE k.prefix = p_prefix $$;

CREATE FUNCTION authn.resolve_identity(p_issuer text, p_subject text)
RETURNS TABLE (identity_id uuid, tenant_id uuid, membership_id uuid, tenant_slug text,
               tenant_display_name text, roles text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
  SELECT i.id, m.tenant_id, m.id, t.slug, t.display_name,
         array_agg(r.role ORDER BY r.role) FILTER (WHERE r.role IS NOT NULL)
  FROM app.identities i
  JOIN app.memberships m ON m.identity_id = i.id AND m.status = 'active'
  JOIN app.tenants t ON t.id = m.tenant_id AND t.status = 'active'
  LEFT JOIN app.membership_roles r ON r.tenant_id = m.tenant_id AND r.membership_id = m.id
  WHERE i.oidc_issuer = p_issuer AND i.oidc_subject = p_subject AND i.status = 'active'
  GROUP BY i.id, m.tenant_id, m.id, t.slug, t.display_name $$;

CREATE FUNCTION authn.resolve_session(p_session_digest bytea)
RETURNS TABLE (session_id uuid, identity_id uuid, tenant_id uuid, membership_id uuid, mfa boolean, roles text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
  SELECT s.id, s.identity_id, m.tenant_id, m.id, s.mfa,
         (SELECT array_agg(r.role ORDER BY r.role) FROM app.membership_roles r
           WHERE r.tenant_id = m.tenant_id AND r.membership_id = m.id)
  FROM app.web_sessions s
  JOIN app.identities i ON i.id = s.identity_id AND i.status = 'active'
  LEFT JOIN app.memberships m ON m.tenant_id = s.tenant_id AND m.id = s.membership_id AND m.status = 'active'
       AND EXISTS (SELECT 1 FROM app.tenants t WHERE t.id = m.tenant_id AND t.status = 'active')
  WHERE s.session_digest = p_session_digest AND s.revoked_at IS NULL
    AND s.expires_at > now() AND s.idle_expires_at > now() $$;   -- tenant_id is NULL if the membership is no longer active

CREATE FUNCTION authn.create_session(p_session_digest bytea, p_pepper_version smallint, p_identity_id uuid,
                                     p_mfa boolean, p_authenticated_at timestamptz, p_idle interval, p_absolute interval)
RETURNS uuid LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog AS $$
  INSERT INTO app.web_sessions (session_digest, pepper_version, identity_id, mfa, authenticated_at, idle_expires_at, expires_at)
  VALUES (p_session_digest, p_pepper_version, p_identity_id, p_mfa, p_authenticated_at,
          now() + least(p_idle, p_absolute), now() + p_absolute)
  RETURNING id $$;

CREATE FUNCTION authn.select_session_tenant(p_session_digest bytea, p_tenant_id uuid) RETURNS boolean
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog AS $$
  WITH u AS (
    UPDATE app.web_sessions s SET tenant_id = m.tenant_id, membership_id = m.id
    FROM app.memberships m JOIN app.tenants t ON t.id = m.tenant_id AND t.status = 'active'
    WHERE s.session_digest = p_session_digest AND s.revoked_at IS NULL AND s.expires_at > now()
      AND m.identity_id = s.identity_id AND m.tenant_id = p_tenant_id AND m.status = 'active'
    RETURNING 1)
  SELECT EXISTS (SELECT 1 FROM u) $$;

CREATE FUNCTION authn.revoke_session(p_session_digest bytea) RETURNS void
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog AS $$
  UPDATE app.web_sessions SET revoked_at = now() WHERE session_digest = p_session_digest AND revoked_at IS NULL $$;

CREATE FUNCTION authn.purge_expired_sessions() RETURNS bigint
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog AS $$
  WITH d AS (DELETE FROM app.web_sessions WHERE expires_at < now() OR idle_expires_at < now() OR revoked_at IS NOT NULL RETURNING 1)
  SELECT count(*) FROM d $$;

CREATE FUNCTION authn.redeem_invitation(p_token_digest bytea, p_issuer text, p_subject text)
RETURNS TABLE (tenant_id uuid, membership_id uuid)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE inv app.invitations%ROWTYPE; v_identity uuid; v_membership uuid;
BEGIN
  SELECT * INTO inv FROM app.invitations i
   WHERE i.token_digest = p_token_digest AND i.redeemed_at IS NULL AND i.revoked_at IS NULL
     AND i.expires_at > now()
   FOR UPDATE;
  IF NOT FOUND THEN RETURN; END IF;                         -- caller maps "no row" to a generic 403
  INSERT INTO app.identities (oidc_issuer, oidc_subject) VALUES (p_issuer, p_subject)
    ON CONFLICT (oidc_issuer, oidc_subject) DO UPDATE SET oidc_subject = EXCLUDED.oidc_subject
    RETURNING id INTO v_identity;
  INSERT INTO app.memberships (tenant_id, identity_id) VALUES (inv.tenant_id, v_identity)
    RETURNING id INTO v_membership;
  INSERT INTO app.membership_roles (tenant_id, membership_id, role, granted_by)
    SELECT inv.tenant_id, v_membership, x, inv.created_by FROM unnest(inv.roles) AS x;
  UPDATE app.invitations i SET redeemed_at = now(), redeemed_membership_id = v_membership
   WHERE i.tenant_id = inv.tenant_id AND i.id = inv.id;
  RETURN QUERY SELECT inv.tenant_id, v_membership;
END $$;

CREATE FUNCTION authn.purge_orphan_identities() RETURNS bigint
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog AS $$
  WITH d AS (DELETE FROM app.identities i
             WHERE NOT EXISTS (SELECT 1 FROM app.memberships m WHERE m.identity_id = i.id)
             RETURNING 1)
  SELECT count(*) FROM d $$;

GRANT EXECUTE ON FUNCTION authn.find_api_key(text), authn.resolve_identity(text, text),
                          authn.redeem_invitation(bytea, text, text) TO gw_auth_lookup;
GRANT EXECUTE ON FUNCTION authn.resolve_session(bytea), authn.select_session_tenant(bytea, uuid), authn.revoke_session(bytea),
  authn.create_session(bytea, smallint, uuid, boolean, timestamptz, interval, interval) TO gw_auth_lookup;
GRANT EXECUTE ON FUNCTION authn.purge_orphan_identities(), authn.purge_expired_sessions() TO gw_maintenance;
GRANT CREATE ON SCHEMA authn TO gw_authn_definer;           -- required for the ownership change only
ALTER FUNCTION authn.find_api_key(text)                 OWNER TO gw_authn_definer;
ALTER FUNCTION authn.resolve_identity(text, text)       OWNER TO gw_authn_definer;
ALTER FUNCTION authn.redeem_invitation(bytea, text, text) OWNER TO gw_authn_definer;
ALTER FUNCTION authn.purge_orphan_identities()          OWNER TO gw_authn_definer;
ALTER FUNCTION authn.purge_expired_sessions()           OWNER TO gw_authn_definer;
ALTER FUNCTION authn.resolve_session(bytea)             OWNER TO gw_authn_definer;
ALTER FUNCTION authn.select_session_tenant(bytea, uuid) OWNER TO gw_authn_definer;
ALTER FUNCTION authn.revoke_session(bytea)              OWNER TO gw_authn_definer;
ALTER FUNCTION authn.create_session(bytea, smallint, uuid, boolean, timestamptz, interval, interval) OWNER TO gw_authn_definer;
REVOKE CREATE ON SCHEMA authn FROM gw_authn_definer;
```

</details>

- **API-Key:** Die Funktion liefert höchstens eine Zeile samt Digest und `usable`. Die App berechnet `HMAC-SHA-256(pepper[pepper_version], token)` und vergleicht konstantzeitlich; bei unbekanntem Prefix wird gegen einen Dummy-Digest verglichen, damit die Antwortzeit nichts über die Existenz verrät. Erst nach dem Vergleich gilt `tenant_id` als verifiziert. Ein gültiges Geheimnis mit `usable = false` (widerrufen, abgelaufen, Mandant gesperrt) ergibt 401 und ein Sicherheitsereignis (Spike: Mandant im Offboarding → `usable = false`).
- **OIDC:** Nach Validierung des ID-Tokens (Issuer, Audience, Signatur, Ablauf) liefert `authn.resolve_identity` die aktiven Memberships. Bei mehreren Mandanten wählt der Mensch explizit (Master v0.2 §06); danach arbeitet jeder Request im Kontext des gewählten Mandanten und prüft die Membership dort erneut unter normaler RLS. So wirken Entfernen oder Sperren beim nächsten Request.
- **Web-Session (nur falls ADR-009 Sessions in PostgreSQL wählt):** Das Cookie trägt einen opaken Zufallswert; gespeichert wird nur dessen HMAC-Digest mit Pepper-Version, analog zu API-Keys. `authn.create_session` legt die Session nach dem OIDC-Login ohne Mandant an, `authn.select_session_tenant` bindet sie an eine aktive Membership derselben Identität (fremder Mandant → `false`, Spike), `authn.resolve_session` liefert je Request Identität, Mandant, MFA-Merkmal und Rollen. Ist die Membership inzwischen gesperrt oder entfernt oder der Mandant nicht mehr aktiv, kommt die Session ohne Mandant zurück (Spike); Entzug wirkt damit beim nächsten Request. Die Tabelle enthält keine Tokens des IdP, keine IP-Adresse und keinen User-Agent. Offen: gleitende Verlängerung des Idle-Timeouts (eigene Funktion nötig) und die Timeout-Werte selbst (ADR-009).
- **Einladung:** `authn.redeem_invitation(token_digest, issuer, subject)` legt Identität, Membership und Rollen in einer Transaktion an und markiert die Einladung als eingelöst; ein zweites Einlösen liefert null Zeilen (Spike). Identitäten entstehen nur über diesen Weg, nicht bei beliebigen Logins. Es werden keine E-Mail-Adressen gespeichert (GAP-DATA-12).
- «Global identity nur für Auth-Service sichtbar» (Master v0.2 §05) ist im Monolithen als DB-Rolle plus Funktionen umgesetzt; Data Plane und Control Plane haben auf `identities` kein Recht (Spike).

## 8. Audit

### 8.1 Ereignismodell: Zeilen statt Statusübergang

Eine append-only-Tabelle kennt keinen Statuswechsel; jeder Schritt ist eine eigene Zeile. Das Schema kennt vier Ereignistypen und ist gegenüber dem ADR-Kandidaten ADR-013 neutral: Variante (a) des Tracks arch (`request.started`, `egress.authorized`, `request.completed` plus Reconciler) nutzt alle vier, Variante (b) kommt ohne `started` aus. Die Namen sind hier ohne Punkt notiert (`started`, `egress_authorized`, `completed`, `reconciled`); die Zuordnung ist eins zu eins.

```mermaid
flowchart TD
  S["optional: Zeile started (status received), direkt nach der Authentisierung"] --> A["Detektion, Entscheid, Transformation"]
  A --> B{"Egress zulässig?"}
  B -- nein --> C["Zeile completed: blocked_input, rejected oder privacy_unavailable"]
  B -- ja --> D["Zeile egress_authorized: mit Policy, Route, Entscheid, Input-Zählung"]
  D -- Schreibfehler --> E["kein Provideraufruf, Fehler 503"]
  D --> F["Provideraufruf und Output-Filter"]
  F --> G["Zeile completed: succeeded, blocked_output, provider_error oder provider_timeout"]
  G -- Schreibfehler --> H["Antwort sperren, Alarm"]
  F -- Prozessabbruch --> I["Reconciler schreibt Zeile reconciled: outcome_unknown"]
  H --> I
  A -- "Prozessabbruch vor Egress, nur mit started erkennbar" --> J["Reconciler schreibt Zeile reconciled: abandoned"]
```

- **`egress_authorized`** (Pflicht) wird unmittelbar vor dem Öffnen der Providerverbindung geschrieben und enthält alles, was zur Rekonstruktion nötig ist (Policy, Route, Entscheid, Kategorienzählung des Inputs). Damit ist «bei Auditstart nicht verfügbar keine externe Anfrage» und «vorab geschriebenes Start-Ereignis zur Rekonstruktion nutzen» (Master v0.2 §04) erfüllbar. CHECKs erzwingen die Pflichtfelder und schliessen den Entscheid `block` für dieses Ereignis aus (Spike).
- **`started`** (optional, Status `received`) belegt, dass ein Request angenommen wurde, bevor irgendeine Verarbeitung lief. Nutzen: Ein Abbruch während Detektion oder Transformation bleibt sichtbar (`reconciled` mit `abandoned`) und lässt sich sicher von «Daten gingen möglicherweise an den Provider» (`outcome_unknown`) unterscheiden. Kosten: je Request eine zusätzliche Zeile und ein zusätzlicher Commit vor der Detektion, auch für Requests, die danach blockiert werden. Der Entscheid gehört in ADR-013; aus Datensicht ist `egress_authorized` plus `completed` das Minimum, das Master v0.2 §04 erfüllt.
- **`completed`** trägt Endstatus, Output-Zählung, Latenzen, Tokens und Kostenschätzung und wird in derselben Transaktion wie die Usage-Erhöhung geschrieben (10.3).
- **`reconciled`**: Ein Job der Maintenance-Rolle sucht `egress_authorized`-Zeilen (und, falls verwendet, `started`-Zeilen) ohne `completed` jenseits des maximalen Request-Timeouts, schreibt eine Zeile `outcome_unknown` bzw. `abandoned` und löst einen Alarm aus (T14).
- Eindeutigkeit `(tenant_id, request_id, event_type)` je Partition; ein doppeltes `completed` scheitert (Spike).
- **Inhalt:** nur die Allowlist aus Master v0.2 §04. Keine Treffertexte, keine Prompt-Hashes, keine Header, keine IP-Adresse. Die JSON-Zähler akzeptieren ausschliesslich bekannte Kategorien mit ganzzahligen Werten; `{"PERSON":"Demo Person"}` und unbekannte Schlüssel werden von der DB abgewiesen (Spike). Gegenüber §04 neu vorgeschlagene Metadaten: `event_type`, `actor_type`, `actor_key_version`, `reason_code`, `provider_latency_ms`, `engine_release` (GAP-DATA-05).
- Audit-Lesezugriffe und Exporte werden als `admin_events` (`audit.query`, `audit.export`) protokolliert (Master v0.2 §04 «Audit-Zugriff selbst protokollieren»).

### 8.2 Integritätsschutz

| Option | Schutzwirkung | Grenzen und Kosten | Empfehlung |
|---|---|---|---|
| 1 Nur Rechte und Trigger | Laufzeitrollen können weder ändern noch löschen noch rückdatieren; UPDATE/TRUNCATE-Trigger fangen auch Bedienfehler des Owners ab | kein Schutz gegen Superuser, Owner (kann Trigger entfernen) oder Host-Zugriff; nicht nachweisbar | Pflicht, Basis |
| 2 Hash-Kette je Zeile in der DB | Manipulation einzelner Zeilen wird sichtbar, solange der Kettenkopf vertrauenswürdig ist | serialisiert alle Inserts eines Mandanten über den Kettenkopf; Retention schneidet die Kette ab; ein Superuser kann die Kette neu berechnen, ohne externen Anker also wenig Mehrwert | nicht im MVP |
| 3 Periodischer Export mit Batch-Hash-Kette | Ereignisse je Mandant und Zeitfenster werden in getrennten, schreibgeschützten Speicher exportiert; ein Manifest enthält Zeilenzahl, Digest der Zeilen und Digest des Vorgänger-Manifests (`audit_checkpoints`); der Integritätscheck rechnet Fenster aus der DB nach | Lücke zwischen Insert und nächstem Export (Intervall festlegen); braucht zweiten Speicher mit eigenen Zugangsdaten; Exportkopien müssen Aufbewahrung und Offboarding mitmachen | **MVP: 1 + 3** |

Festlegungen für Option 3: Der Digest läuft ausschliesslich über die gespeicherten Metadatenzeilen in kanonischer Serialisierung, nie über Prompt- oder Antwortinhalte (die es in der DB nicht gibt). Fenster werden erst nach einer Karenzzeit geschlossen; `created_at` stammt immer aus dem DB-Default, sodass nachträglich keine Zeile in ein geschlossenes Fenster gelangt. Export je Mandant in eigene Objekte, damit Offboarding und unterschiedliche Fristen ohne Vermischung möglich sind. Unveränderbarkeit des Exportspeichers darf die Löschpflicht nicht aushebeln (Sperrfrist höchstens gleich der Aufbewahrungsfrist; GAP-DATA-18).

### 8.3 Partitionierung und Aufbewahrung

- `request_events` und `admin_events` sind von Anfang an nach Monat (`created_at`) partitioniert. Begründung: nachträgliches Partitionieren erfordert einen Umbau der Tabelle; monatliches Entfernen leerer Partitionen vermeidet Bloat. Bei Pilotmengen wäre eine unpartitionierte Tabelle funktional ausreichend (Master v0.2 §05 «nach Bedarf»); der Entscheid gehört in ADR-006.
- PostgreSQL verlangt, dass Unique-Constraints einer partitionierten Tabelle den Partitionsschlüssel enthalten [Q9]. Folge: PK `(tenant_id, created_at, id)`; die fachliche Eindeutigkeit `(tenant_id, request_id, event_type)` gilt je Partition. Ein Duplikat über eine Monatsgrenze hinweg wäre theoretisch möglich und wird vom Reconciler geprüft (RISK-DATA-06).
- `maint.ensure_event_partitions(n)` legt Partitionen n Monate im Voraus an (mit `ENABLE`/`FORCE` und Unique-Index). Eine DEFAULT-Partition fängt fehlende Partitionen ab, damit ein Betriebsversäumnis nicht den Audit-Start und damit den Dienst blockiert; Zeilen darin lösen einen Alarm aus.
- **Aufbewahrung ohne mandantenübergreifenden Datenverlust:** gelöscht wird immer je Mandant im Tenant-Kontext, in Batches, begrenzt durch die Policy (Frist des Mandanten, Legal Hold). Eine Partition wird nie nach Datum entfernt, sondern nur, wenn sie nachweislich leer ist. Im Spike: Mandant B (30 Tage) verliert zwei Zeilen, Mandant A (90 Tage) eine; unter Legal Hold null; die Partition lässt sich erst danach entfernen.

<details><summary>SQL: Partitionsverwaltung (anlegen, nur leer entfernen)</summary>

```sql
-- ---------- partition management (DDL needs the owner; no row access) ----------
CREATE FUNCTION maint.ensure_event_partitions(p_months_ahead integer DEFAULT 3) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE parent text; lo date; part text; created integer := 0;
BEGIN
  IF p_months_ahead NOT BETWEEN 0 AND 24 THEN RAISE EXCEPTION 'months_ahead out of range'; END IF;
  FOREACH parent IN ARRAY ARRAY['request_events','admin_events'] LOOP
    FOR i IN 0..p_months_ahead LOOP
      lo   := (date_trunc('month', now() AT TIME ZONE 'UTC') + make_interval(months => i))::date;
      part := format('%s_%s', parent, to_char(lo, 'YYYYMM'));
      IF to_regclass(format('app.%I', part)) IS NULL THEN
        EXECUTE format('CREATE TABLE app.%I PARTITION OF app.%I FOR VALUES FROM (%L) TO (%L)',
                       part, parent, lo::text || ' 00:00:00+00', (lo + interval '1 month')::date::text || ' 00:00:00+00');
        EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY', part);  -- no policies, no grants:
        EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY', part);   -- direct access is denied
        IF parent = 'request_events' THEN
          EXECUTE format('CREATE UNIQUE INDEX %I ON app.%I (tenant_id, request_id, event_type)', part || '_request_uq', part);
        END IF;
        created := created + 1;
      END IF;
    END LOOP;
  END LOOP;
  RETURN created;
END $$;

CREATE FUNCTION maint.drop_empty_event_partition(p_parent text, p_month date) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE part text; n bigint;
BEGIN
  IF p_parent NOT IN ('request_events','admin_events') THEN RAISE EXCEPTION 'unknown parent'; END IF;
  IF p_month <> date_trunc('month', p_month)::date
     OR p_month + interval '1 month' > now() - interval '31 days' THEN
    RAISE EXCEPTION 'partition is not old enough';
  END IF;
  part := format('%s_%s', p_parent, to_char(p_month, 'YYYYMM'));
  IF to_regclass(format('app.%I', part)) IS NULL THEN RETURN false; END IF;
  EXECUTE format('LOCK TABLE app.%I IN ACCESS EXCLUSIVE MODE', part);
  -- under FORCE RLS the owner sees zero rows; lift FORCE inside this transaction only
  EXECUTE format('ALTER TABLE app.%I NO FORCE ROW LEVEL SECURITY', part);
  EXECUTE format('SELECT count(*) FROM (SELECT 1 FROM app.%I LIMIT 1) s', part) INTO n;
  IF n > 0 THEN RAISE EXCEPTION 'partition % still contains rows', part; END IF;   -- rolls back NO FORCE
  EXECUTE format('DROP TABLE app.%I', part);
  RETURN true;
END $$;

SELECT maint.ensure_event_partitions(3);
CREATE TABLE app.request_events_default PARTITION OF app.request_events DEFAULT;   -- safety net, alarm if non-empty
CREATE TABLE app.admin_events_default   PARTITION OF app.admin_events   DEFAULT;
ALTER TABLE app.request_events_default ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.request_events_default FORCE  ROW LEVEL SECURITY;
ALTER TABLE app.admin_events_default   ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.admin_events_default   FORCE  ROW LEVEL SECURITY;
CREATE UNIQUE INDEX request_events_default_request_uq ON app.request_events_default (tenant_id, request_id, event_type);
```

</details>

## 9. Pseudonymer `actor_ref`

**Zweck:** Auditoren sollen Ereignisse desselben Akteurs korrelieren können, ohne dessen Identität zu sehen; die Zuordnung zur Person ist ein kontrollierter, protokollierter Vorgang.

**Optionen:**

| Option | Reidentifikation möglich für | Entkopplung einer einzelnen Person | Bewertung |
|---|---|---|---|
| (a) Zufälliges Surrogat je Membership, Zuordnung in eigener Tabelle mit eigenem DB-Recht | Rollen mit Recht auf die Zuordnungstabelle sowie jeden, der einen DB-Dump oder ein Backup lesen kann | ja, durch Löschen der Zuordnungszeile (in Backups bis zu 30 Tage weiter vorhanden) | Empfehlung des Tracks privacy (`docs/privacy/datenschutz-design.md`, Abschnitt 6.3) |
| (b) HMAC mit globalem Schlüssel | Inhaber des einen Schlüssels, für alle Mandanten | nein | nicht empfohlen: ein Schlüssel als gemeinsames Risiko |
| (c) HMAC mit Mandantenschlüssel über die Membership-ID | Gateway-Prozess mit Zugriff auf den Schlüssel dieses Mandanten; ein DB-Dump allein genügt nicht | nein, solange der Grabstein der Membership besteht; vollständig erst mit Vernichtung der Schlüsselversion | im DDL umgesetzt und im Spike verwendet |
| (d) Kombination: HMAC mit Mandantenschlüssel über einen Zufallswert je Membership (`actor_nonce`, Spalte mit eigenem Spaltenrecht) | Gateway-Prozess mit Schlüssel **und** Zugriff auf den Zufallswert | ja, durch Löschen des Zufallswerts; zusätzlich je Mandant durch Schlüsselvernichtung | **Vorschlag zur Zusammenführung**; noch nicht im DDL, nicht getestet |

**Abweichung zwischen den Tracks:** Track privacy empfiehlt (a) und lehnt eine rein schlüsselabhängige Ableitung ab, weil sich eine einzelne Person damit nicht entkoppeln lässt. Der Einwand trifft auf (c) zu. Umgekehrt schützt (a) nicht gegen jemanden, der einen DB-Dump oder ein Backup lesen kann. (d) nimmt beide Anliegen auf und ändert am Schema wenig: je eine Spalte `actor_nonce` an `memberships` und `service_accounts`; `actor_ref` und `actor_key_version` in den Ereignistabellen bleiben unverändert (16 Byte reichen auch für ein Surrogat nach (a)). Der Entscheid gehört in ADR-007 (Datenteil) und ist arbeitsrechtlich zu würdigen (Abschnitt 16, Nr. 14). Bis dahin ist das DDL ein Platzhalter für (c).

**Verfahren im DDL (Variante c):** `actor_ref = erste 16 Byte von HMAC-SHA-256(K[tenant, version], actor_type ‖ 0x1F ‖ actor_uuid)`, wobei `actor_uuid` die Membership-ID bzw. Service-Account-ID ist. `K` ist ein zufälliger 256-Bit-Schlüssel je Mandant und Version im Secret Store; die DB kennt nur Referenz und Version (`tenant_actor_keys`). In keiner Variante wird das Pseudonym aus Name, E-Mail oder OIDC-Subject berechnet, und es gibt keinen ungeschlüsselten Hash (Master v0.2 §03 «Keine Hashes von Namen/AHV als vermeintliche Anonymisierung» gilt sinngemäss).

**Folgen (für Variante c; bei (a) und (d) entfällt die Einschränkung zur Einzel-Entkopplung):**

- `actor_ref` bleibt ein Personendatum (pseudonymisiert, nicht anonym); über Zeitstempel sind in kleinen Mandanten Rückschlüsse möglich. Deshalb keine Team-Dimension im Audit und kein Akteur in `usage_daily` (Master v0.2 §01 «keine individuellen Performance-Rankings»).
- **Rotation:** Eine neue Schlüsselversion bricht die Korrelation über die Rotationsgrenze; `actor_key_version` zeigt, mit welcher Version gerechnet wurde. Vorschlag: Rotation im Takt der Audit-Aufbewahrung; die alte Version wird vernichtet, sobald keine Ereignisse mehr mit ihr existieren (`destroyed_at`).
- **Auskunft:** Für eine Person berechnet die Control Plane `actor_ref` je noch vorhandener Schlüsselversion und filtert die Ereignisse. Das funktioniert nur, solange die Membership-ID bekannt ist (Grabstein bleibt bis zum Offboarding).
- **Löschung eines Mitglieds:** Membership wird Grabstein ohne `identity_id`; verwaiste Identität wird bereinigt. Die Ereignisse bleiben bis zum Fristablauf, sind aber nur noch über die Membership-ID zuordenbar. Vollständige Entkopplung entsteht mit der Vernichtung der Schlüsselversion.
- **Offboarding:** Schlüssel des Mandanten im Secret Store vernichten (wirkt auch auf Kopien in Backups der DB, nicht aber auf Backups des Secret Stores; Track infra).
- Filter «alle Ereignisse des Service Accounts X» rechnet die Control Plane serverseitig in `actor_ref` um; die DB speichert keine Klartext-Zuordnung.

## 10. API-Keys, Policy-Immutabilität, Nutzungsaggregation

### 10.1 API-Key-Speicherung

- **Format:** `gwk_<prefix>_<secret>`, abgestimmt auf den API-Vertrag (`docs/architecture/api-vertrag.md`, API-ABW-21: 8 Zeichen Prefix, 43 Zeichen base64url für 32 Zufallsbytes, Ablauf Pflicht, höchstens 365 Tage). `prefix` ist öffentlich und nur Suchschlüssel. Im DDL sind es 8 Zeichen aus `a–z2–7` (40 Bit); das Alphabet des Prefix legt API-ABW-21 nicht fest und ist mit dem Track api abzustimmen (nur der CHECK ändert sich). Bei 40 Bit sind Kollisionen selten, aber möglich: Der Server würfelt neu und meldet nichts (6.5, Zeile 11). Das erkennbare Präfix `gwk_` erleichtert Secret-Scanner.
- **Persistiert:** `prefix`, `digest = HMAC-SHA-256(pepper[v], gesamter Token)`, `pepper_version`. Der Pepper liegt nur im Secret Store. Ein langsames Passwort-Hashverfahren ist bei 256 Bit Zufall nicht nötig; die Spezifikation verlangt HMAC.
- **Pepper-Rotation:** Digests lassen sich ohne Klartext nicht umrechnen. Deshalb mehrere Pepper-Versionen parallel; eine alte Version wird vernichtet, wenn kein gültiger Schlüssel sie mehr nutzt. Das setzt ein Pflicht-Ablaufdatum voraus (`expires_at NOT NULL`); die Obergrenze von 365 Tagen prüft die App, nicht die DB.
- **Widerruf:** `revoked_at` wirkt sofort, weil jeder Request den Lookup ausführt (kein Cache; falls später ein Cache gewünscht ist, mit sehr kurzer Lebensdauer und eigenem Entscheid).
- **Anzeige:** Klartext einmalig in der Antwort auf die Erstellung; die Control Plane kann den Digest nicht zurücklesen (Spike).
- Offen: §05 führt Scopes am Service Account, §07 zeigt «Scope» je Schlüssel (GAP-DATA-17).

### 10.2 Policy-Immutabilität und Aktivierung

- Eine Policy-Version ist eine Zeile, die nie geändert wird: kein UPDATE-Recht für irgendeine Laufzeitrolle, zusätzlich UPDATE- und TRUNCATE-Trigger. DELETE nur im Offboarding.
- **Digest:** SHA-256 über den kanonischen JSON-Text (Vorschlag: RFC 8785, in der App erzeugt). Die DB prüft per CHECK, dass Digest und Text zusammenpassen (Spike: falscher Digest wird abgewiesen); `definition` (jsonb) ist eine generierte Spalte für Abfragen.
- **Versionierung:** fortlaufend je `(tenant_id, policy_key)`; bei parallelem Anlegen entscheidet der UNIQUE-Constraint, die App wiederholt.
- **Aktivierung:** eigene Zeile mit Antragsteller, Freigeber, `active_from`, `revoked_at`. Partielle Unique-Indizes garantieren höchstens eine aktive Aktivierung je Scope (Spike). Wechsel in einer Transaktion: alte Aktivierung widerrufen, neue freigeben. Rollback ist eine neue Aktivierung einer älteren Version (Master v0.2 §07).
- **Vier-Augen:** Bei `is_relaxation` muss der Freigeber ein anderes Mitglied sein als der Antragsteller (CHECK) und als der Autor der Policy (Trigger; Spike). Ob eine Änderung eine Lockerung ist, berechnet der Policy-Compiler; die DB hält das Ergebnis fest.
- **Konsistenter Snapshot** (Master v0.2 §02, Schritt 3): Aktivierung und Policy werden in einer Transaktion gelesen; `request_events.policy_id` verweist auf die exakt verwendete Version, `engine_release` auf Regel-, Prompt- und Modellstand. Cache-Strategie und Egress-Gate regelt der ADR-Kandidat ADR-014; das Datenmodell lässt alle dort genannten Varianten zu, weil der Digest je Version in der Zeile steht.
- Scope `team` ist im Schema vorbereitet, im MVP aber nicht zu verwenden, solange die Vorrangregel fehlt (GAP-DATA-03).

### 10.3 Atomare `usage_daily`-Aggregation

```sql
-- same transaction as the 'completed' event (role gw_audit_writer, tenant context set)
INSERT INTO app.usage_daily AS u (tenant_id, day, route_id, currency, requests, requests_blocked,
                                  requests_with_usage, tokens_in, tokens_out, estimated_cost_micros)
VALUES ($1, (now() AT TIME ZONE 'UTC')::date, $2, $3, 1, $4, $5, $6, $7, $8)
ON CONFLICT (tenant_id, day, route_id, currency) DO UPDATE SET
  requests              = u.requests              + EXCLUDED.requests,
  requests_blocked      = u.requests_blocked      + EXCLUDED.requests_blocked,
  requests_with_usage   = u.requests_with_usage   + EXCLUDED.requests_with_usage,
  tokens_in             = u.tokens_in             + EXCLUDED.tokens_in,
  tokens_out            = u.tokens_out            + EXCLUDED.tokens_out,
  estimated_cost_micros = u.estimated_cost_micros + EXCLUDED.estimated_cost_micros;
```

- Atomar gegen Parallelität: 2000 Upserts aus acht parallelen Verbindungen auf dieselbe Zeile ergaben exakt 2000 Erhöhungen, ohne Fehler (Spike; keine Aussage über Durchsatz).
- Genau einmal je Request: Der Upsert steht in der Transaktion des `completed`-Ereignisses; scheitert dessen Unique-Index (Wiederholung), rollt auch die Zählung zurück.
- Abgleich: Innerhalb der Audit-Aufbewahrung lässt sich `usage_daily` aus `request_events` nachrechnen (Kontrolljob).
- Abgrenzung: Durchsetzung von Rate- und Budgetlimits in Echtzeit geschieht im Zählerdienst (Master v0.2 §02); `usage_daily` ist Berichts- und Abrechnungsgrundlage und kann Zähler nach einem Verlust des Zählerdienstes tagesgenau neu aufsetzen. Der ADR-Kandidat ADR-012 empfiehlt für den Zähler zunächst einen PostgreSQL-Adapter (`CounterPort`). Wird das so entschieden, kommen Zähler- und Limit-Tabellen hinzu; für sie gelten dieselben Regeln (`tenant_id` im Schlüssel, `ENABLE`/`FORCE`, `tenant_guard`, Upsert wie oben, keine Sequenzen). DDL dafür liegt noch nicht vor (GAP-DATA-10).
- Kosten in Mikro-Einheiten: Ein Request kostet oft weniger als eine Minor-Einheit; Runden je Request würde systematisch verfälschen (GAP-DATA-11). Tokens nur, wenn der Provider sie liefert; `requests_with_usage` macht den Anteil sichtbar.

## 11. Löschung, Offboarding, Backups

```mermaid
stateDiagram-v2
  [*] --> requested
  requested --> approved: Freigabe durch Plattform nach Vertragsprüfung
  requested --> cancelled
  approved --> blocked_legal_hold: Legal Hold aktiv
  blocked_legal_hold --> approved: Hold aufgehoben
  approved --> running: not_before erreicht
  running --> completed: alle Mandantenzeilen gelöscht, Schlüssel vernichtet
  running --> failed
  failed --> running: Wiederholung
  completed --> [*]
```

Ablauf Offboarding (im Spike für zwei Mandanten durchgespielt):

1. **Zugang sofort entziehen** (Master v0.2 §05): `tenants.status = 'offboarding'`; damit liefert der Key-Lookup `usable = false` und `resolve_identity` keine Membership mehr.
2. Optional Metadatenexport für den Kunden; abrechnungsrelevante Aggregate vor dem Löschen an die Buchhaltung übergeben (Rechnungsdaten liegen ausserhalb dieses Systems).
3. Job freigeben, Karenzfrist `not_before` und Legal Hold beachten.
4. Im Tenant-Kontext in fester Reihenfolge löschen: `request_events`, `admin_events`, `usage_daily`, `audit_checkpoints`, `policy_activations`, `route_grants`, `policies`, `model_routes`, `provider_configs`, `api_keys`, `service_accounts`, `team_members`, `teams`, `invitations`, `membership_roles`, `memberships`, `tenant_actor_keys`. Vorher blockiert die Policy jedes Löschen von Konfiguration (Spike).
5. Ausserhalb der DB: Provider-Secrets und Actor-Schlüssel im Secret Store vernichten, Zähler des Mandanten im Zählerdienst entfernen, Audit-Exporte des Mandanten löschen.
6. `authn.purge_orphan_identities()` entfernt Identitäten ohne verbleibende Membership.
7. Abschluss: `deletion_jobs` mit Zeilenzahlen und `backups_purged_after`; Mandant wird Grabstein (`status = 'deleted'`, Slug neutralisiert, Anzeigename gelöscht); Eintrag im externen Journal; `platform_events`.

**Backups (Datenebene; Infrastruktur beim Track infra):**

- Backups enthalten alle persistenten Metadaten, aber keine Prompts oder Antworten. Aufbewahrung 30 Tage (Master v0.2 §05). Bis ein Mandant auch aus den Backups verschwunden ist, vergehen daher bis zu 30 Tage nach `completed_at` (zuzüglich WAL-Aufbewahrung); erst dann ist die Löschbestätigung vollständig. Das gehört in die Vertragsunterlagen.
- **Restore-Problem:** Ein Restore auf einen früheren Zeitpunkt stellt gelöschte Mandanten, widerrufene Schlüssel, entfernte Mitglieder und zurückgezogene Aktivierungen wieder her; die zugehörigen `deletion_jobs` und Widerrufe fehlen im restaurierten Stand. Lösung: ein **Sperr- und Löschjournal ausserhalb der DB** (gleicher getrennter Speicher wie der Audit-Export), das sofort bei jedem Widerruf, jeder Policy-Aktivierung und jeder abgeschlossenen Löschung einen Eintrag erhält (Zeitpunkt, `tenant_id`, Objektart, Objekt-ID; keine Inhalte). Der Track infra kommt unabhängig zum selben Befund (`docs/infrastructure/infrastrukturplanung.md`, Abschnitt 10, Restore-Ablauf RB-05, GAP-INF-03); das Datenmodell liefert dafür stabile IDs und Zeitstempel je Objekt.
- **Restore-Reihenfolge:** (1) DB wiederherstellen, Dienst bleibt gesperrt; (2) Journal ab Backup-Zeitpunkt anwenden: Widerrufe, Membership-Entfernungen, Policy-Aktivierungen, Offboardings; (3) alle Web-Sessions verwerfen, Retention-Job laufen lassen; (4) Zähler neu aufbauen; (5) Katalog- und Mandantentrennungstests; (6) Freigabe. Das ist Teil von T12; massgeblich für den Betriebsablauf ist RB-05 des Tracks infra.
- Logische Dumps scheitern als Owner an RLS (6.5, Zeile 7); empfohlen sind physische Backups mit WAL-Archiv, wodurch auch RPO ≤ 24 h (Master v0.2 §08) ohne zusätzliche Rolle erreichbar ist (Detail: Track infra).

## 12. Negative Testfälle für Mandantentrennung (T05)

Tenant A und B sind synthetische Mandanten mit je eigenem Datenbestand. «Spike» = in dieser Form gegen PostgreSQL 16.15 gelaufen; «offen» = erst mit Applikationscode prüfbar.

| ID | Fall | Erwartung | Stand |
|---|---|---|---|
| T05-01 | Lesen ohne Kontext (jede Tabelle) | 0 Zeilen | Spike |
| T05-02 | Schreiben ohne Kontext | RLS-Fehler | Spike |
| T05-03 | Kontext A, SELECT mit `tenant_id = B` oder bekannter ID von B | 0 Zeilen | Spike |
| T05-04 | Kontext A, INSERT mit `tenant_id = B` | RLS-Fehler | Spike |
| T05-05 | Kontext A, UPDATE/DELETE per ID von B | 0 betroffene Zeilen | Spike |
| T05-06 | Kontext A, Zeile auf `tenant_id = B` umhängen | abgelehnt (kein Spaltenrecht, sonst `WITH CHECK`) | teilweise (Owner: 0 Zeilen) |
| T05-07 | Kontext A, Referenz auf Route/Team/Policy von B | FK-Fehler | Spike |
| T05-08 | Dieselbe Verbindung nach COMMIT bzw. ROLLBACK ohne neuen Kontext | Kontext leer, 0 Zeilen | Spike |
| T05-09 | Ungültiger Kontextwert | Abbruch mit Typfehler | Spike |
| T05-10 | Einzelanweisungen im Autocommit nach `set_config(…, true)` | 0 Zeilen | Spike |
| T05-11 | Poolwechsel: Requests von A und B nacheinander auf derselben physischen Verbindung (Poolgrösse 1; mit und ohne PgBouncer) | je nur eigene Zeilen | offen |
| T05-12 | Parallele Requests A/B auf gemeinsamem Pool mit zufälligen Abbrüchen, Timeouts und Exceptions mitten in der Transaktion | nie fremde Zeilen | offen |
| T05-13 | Wrapper-Umgehung: Code setzt Kontext sitzungsweit oder nutzt den Pool direkt | Lint/CI schlägt fehl; Laufzeittest findet keinen Restkontext | offen |
| T05-14 | Migrations-/Owner-Rolle liest Mandantentabellen, auch mit gesetztem Kontext | 0 Zeilen | Spike |
| T05-15 | Katalogtest: jede Tabelle in `app` mit `relrowsecurity` und `relforcerowsecurity`; keine `gw_*`-Rolle mit SUPERUSER/BYPASSRLS; App-Rollen besitzen keine Objekte | erfüllt, sonst CI-Abbruch | Spike (Abfrage) |
| T05-16 | Direktzugriff auf eine Partition | permission denied | Spike |
| T05-17 | View ohne `security_invoker` im Schema | CI-Abbruch; Owner-View liefert unter FORCE 0 Zeilen | Spike (Verhalten) |
| T05-18 | `SECURITY DEFINER`-Funktionen ausserhalb `authn`/`maint`, ohne festen `search_path` oder mit EXECUTE für PUBLIC | CI-Abbruch | Spike (Katalog) |
| T05-19 | Data Plane oder Control Plane liest `identities` | permission denied | Spike |
| T05-20 | Auth-Lookup-Rolle liest Tabellen direkt; Data Plane ruft `authn`-Funktion | permission denied | Spike |
| T05-21 | Lookup mit unbekanntem Prefix oder unbekanntem Session-Digest; Aufzählungsversuch | 0 Zeilen, keine Liste | Spike |
| T05-22 | Control Plane liest `api_keys.digest` oder `SELECT *` | permission denied | Spike |
| T05-23 | Audit-Writer: SELECT, UPDATE, DELETE, Setzen von `created_at` | permission denied | Spike |
| T05-24 | Audit-Writer schreibt Ereignis oder Usage für B im Kontext A | RLS-Fehler | Spike |
| T05-25 | `COPY FROM` als App-Rolle; `COPY TO` im Kontext A | Fehler; nur Zeilen von A | Spike |
| T05-26 | Maintenance ohne Kontext: DELETE auf Audit | 0 Zeilen | Spike |
| T05-27 | Retention: A (90 Tage) und B (30 Tage) mit gleich alten Zeilen | nur fällige Zeilen des jeweiligen Mandanten gelöscht | Spike |
| T05-28 | Retention unter Legal Hold (auch bei Frist 1 Tag) | 0 Zeilen | Spike |
| T05-29 | Maintenance löscht Konfiguration ohne laufenden Offboarding-Job | 0 Zeilen | Spike |
| T05-30 | Offboarding B; danach Zustand von A | B vollständig entfernt, A unverändert | Spike |
| T05-31 | Partition mit Restzeilen entfernen | Fehler; FORCE bleibt gesetzt | Spike |
| T05-32 | Background-Job (Export, Reconciler, Retention): Fehler bei Mandant A, Fortsetzung bei B | neuer Kontext je Transaktion, keine Vermischung | offen |
| T05-33 | API: jede Route mit `resource_id` von B | 404 `NOT_FOUND`, in Text und Antwortzeit nicht von «existiert nicht» unterscheidbar | offen (Track api/qa) |
| T05-34 | Audit-/Usage-Export von A; Exportjob mit manipuliertem Mandantenparameter | keine Zeile von B | offen |
| T05-35 | Unique-Seitenkanal: Name/Alias von B in A anlegen; Prefix-Kollision | kein Konflikt über Mandanten hinweg; Kollision wird nicht gemeldet | Spike (DB), offen (App) |
| T05-36 | `SET ROLE` auf andere Funktionsrolle | permission denied | Spike |
| T05-37 | `SET row_security = off` | Fehler statt ungefilterter Daten | Spike |
| T05-38 | `pg_dump` als Owner | Fehler, kein stiller Teil-Dump | Spike |
| T05-39 | DB-Fehlertexte (RLS, Constraint) erreichen den Client | nie; generischer Fehlervertrag | offen |
| T05-40 | Restore eines Standes vor Offboarding von B und vor Key-Widerruf, danach Journal anwenden | B gelöscht, Schlüssel widerrufen, bevor der Dienst öffnet | offen (T12) |
| T05-41 | Session einer Identität von A wählt Mandant B (`authn.select_session_tenant`) | `false`, Session bleibt ohne Mandant | Spike |
| T05-42 | Membership wird gesperrt, während eine Session daran gebunden ist | `authn.resolve_session` liefert keinen Mandanten mehr; nach Widerruf 0 Zeilen | Spike |
| T05-43 | Control Plane oder Auth-Lookup-Rolle liest `web_sessions` direkt | permission denied | Spike |
| T05-44 | `egress_authorized` ohne Policy/Route, mit Entscheid `block` oder mit Policy von B | CHECK- bzw. FK-Fehler, kein Ereignis | Spike |

## 13. Demo-Schnitt D1: SQLite-Teilmodell

Der Auftraggeber hat am 15.12.2026 den Demo-Schnitt D1 festgelegt (Charter §13): ein Prozess, ein Mandant, ein lokaler Demo-Administrator, Speicher in **SQLite**, PostgreSQL mit RLS erst im MVP. Dieser Abschnitt legt fest, welche Teile des Zielmodells im Demo gelten, und liefert das DDL für das Ticket D1-09 (Persistenz SQLite). Das Demo verarbeitet ausschliesslich synthetische Daten und wird nicht produktiv betrieben (Charter §13).

### 13.1 Was gilt, was entfällt

| Thema | Im Demo D1 | Erst im MVP (PostgreSQL) |
|---|---|---|
| Mandantenbezug | jede Mandantentabelle trägt `tenant_id`, PK `(tenant_id, id)`, zusammengesetzte FKs; genau ein Demo-Mandant, seine ID kommt aus der Server-Konfiguration, nie aus dem Request | mehrere Mandanten, Kontext aus verifizierter Identität (Abschnitt 6.1) |
| Durchsetzung | Repository-Schicht: jede Methode verlangt `tenant_id` als Pflichtparameter und filtert danach; kein DB-seitiger Schutz | RLS mit `ENABLE`/`FORCE`, DB-Rollen, Spaltenrechte (Abschnitt 6) |
| Unveränderlichkeit | Trigger gegen UPDATE/DELETE auf Policies und Ereignissen, Schutztrigger auf Aktivierungen und API-Keys (SQLite kennt keine GRANTs) | zusätzlich Rechte-Matrix (Abschnitt 6.4) |
| Identitäten | keine Tabellen `identities`, `memberships`, `teams`, `invitations`, `web_sessions`; Akteur ist `demo-admin` oder ein Service Account | OIDC, Memberships, Rollen |
| API-Keys | wie MVP: Prefix, HMAC-SHA-256-Digest, Pepper-Version, Ablauf Pflicht, Widerruf (Abschnitt 10.1) | unverändert |
| Policies | unveränderliche Versionen, Digest über kanonischen Text, höchstens eine aktive Aktivierung; kein Vier-Augen-Prinzip (Charter §13: nicht im D1) | Vier-Augen, Scopes `route`/`team` |
| Audit | `egress_authorized` vor jedem Provideraufruf, `completed` am Ende (ADR-013 Variante b); nur Metadaten; kein Reconciler, keine Partitionen, keine Retention-Jobs | Abschnitt 8 vollständig |
| `actor_ref` | HMAC mit einem Demo-Schlüssel aus der Konfiguration, 16 Byte | Abschnitt 9 |
| Nutzung | `usage_daily` mit atomarem Upsert, ohne Kosten (keine Preisbasis im Demo) | Kostenschätzung in Mikro-Einheiten |
| Backups, Löschung | keine; Zurücksetzen des Demos = Datei löschen | Abschnitt 11 |

Die Tabellen- und Spaltennamen entsprechen dem Zielmodell, damit die Repository-Schnittstellen beim Wechsel auf PostgreSQL gleich bleiben. Demo-Daten werden **nicht** migriert; das MVP startet mit leerer Datenbank.

### 13.2 DDL (SQLite)

<details><summary>SQL: D1-Schema (10 Tabellen, SQLite ab 3.37, STRICT)</summary>

```sql
-- D1 demo schema (SQLite >= 3.37, STRICT tables). Throwaway demo data only; MVP target is PostgreSQL with RLS.
-- Every connection must run: PRAGMA foreign_keys = ON; PRAGMA trusted_schema = OFF;
-- Database-level (once): PRAGMA journal_mode = WAL;   per connection: PRAGMA synchronous = FULL; PRAGMA busy_timeout = 5000;
-- ids: UUID text (36 chars); timestamps: UTC ISO-8601 text with 'Z'; digests: 32-byte BLOB.

CREATE TABLE tenants (
  id text PRIMARY KEY CHECK (length(id) = 36),
  slug text NOT NULL UNIQUE CHECK (slug NOT GLOB '*[^a-z0-9-]*' AND length(slug) BETWEEN 3 AND 63),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended')),
  audit_retention_days integer NOT NULL DEFAULT 90 CHECK (audit_retention_days BETWEEN 1 AND 730),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
) STRICT;

CREATE TABLE service_accounts (
  tenant_id text NOT NULL REFERENCES tenants (id),
  id text NOT NULL CHECK (length(id) = 36),
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
  scopes text NOT NULL DEFAULT '[]' CHECK (json_valid(scopes) AND json_type(scopes) = 'array'),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled','deleted')),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  PRIMARY KEY (tenant_id, id)
) STRICT;
CREATE UNIQUE INDEX service_accounts_name_uq ON service_accounts (tenant_id, lower(name)) WHERE status <> 'deleted';

CREATE TABLE api_keys (
  tenant_id text NOT NULL,
  id text NOT NULL CHECK (length(id) = 36),
  service_account_id text NOT NULL,
  prefix text NOT NULL UNIQUE CHECK (length(prefix) = 8 AND prefix NOT GLOB '*[^a-z2-7]*'),
  digest blob NOT NULL CHECK (length(digest) = 32),          -- HMAC-SHA-256(pepper[pepper_version], token)
  pepper_version integer NOT NULL CHECK (pepper_version > 0),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  expires_at text NOT NULL,
  revoked_at text,
  last_used_on text,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, service_account_id) REFERENCES service_accounts (tenant_id, id),
  CHECK (expires_at > created_at)
) STRICT;
CREATE INDEX api_keys_sa_idx ON api_keys (tenant_id, service_account_id);

CREATE TABLE provider_configs (
  tenant_id text NOT NULL REFERENCES tenants (id),
  id text NOT NULL CHECK (length(id) = 36),
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
  adapter_type text NOT NULL CHECK (adapter_type IN ('demo_simulated','openai','anthropic','google_gemini')),
  secret_ref text CHECK (secret_ref IS NULL OR (length(secret_ref) <= 64 AND secret_ref NOT GLOB '*[^A-Z0-9_]*')),  -- name of a config entry, never the key
  status text NOT NULL DEFAULT 'disabled' CHECK (status IN ('enabled','disabled')),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  PRIMARY KEY (tenant_id, id),
  CHECK (adapter_type = 'demo_simulated' OR secret_ref IS NOT NULL)
) STRICT;

CREATE TABLE model_routes (
  tenant_id text NOT NULL,
  id text NOT NULL CHECK (length(id) = 36),
  provider_config_id text NOT NULL,
  alias text NOT NULL CHECK (length(alias) BETWEEN 2 AND 63 AND alias NOT GLOB '*[^a-z0-9._-]*'),
  model_id text NOT NULL CHECK (length(model_id) BETWEEN 1 AND 200),
  route_kind text NOT NULL CHECK (route_kind IN ('external','local','simulated')),
  status text NOT NULL DEFAULT 'disabled' CHECK (status IN ('active','disabled')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, alias),
  FOREIGN KEY (tenant_id, provider_config_id) REFERENCES provider_configs (tenant_id, id)
) STRICT;

CREATE TABLE policies (                                       -- immutable versions
  tenant_id text NOT NULL REFERENCES tenants (id),
  id text NOT NULL CHECK (length(id) = 36),
  policy_key text NOT NULL CHECK (length(policy_key) BETWEEN 2 AND 63),
  version integer NOT NULL CHECK (version > 0),
  schema_version integer NOT NULL CHECK (schema_version > 0),
  definition_canonical text NOT NULL CHECK (length(definition_canonical) <= 65536 AND json_valid(definition_canonical)
                                            AND json_type(definition_canonical) = 'object'),
  digest blob NOT NULL CHECK (length(digest) = 32),           -- SHA-256 of the canonical text, computed by the app
  created_by text NOT NULL CHECK (created_by = 'demo-admin'),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, policy_key, version)
) STRICT;

CREATE TABLE policy_activations (                             -- D1: scope 'tenant' only, no four-eyes approval
  tenant_id text NOT NULL,
  id text NOT NULL CHECK (length(id) = 36),
  policy_id text NOT NULL,
  scope_type text NOT NULL DEFAULT 'tenant' CHECK (scope_type = 'tenant'),
  activated_by text NOT NULL CHECK (activated_by = 'demo-admin'),
  active_from text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  revoked_at text,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, policy_id) REFERENCES policies (tenant_id, id),
  CHECK (revoked_at IS NULL OR revoked_at >= active_from)
) STRICT;
CREATE UNIQUE INDEX policy_activations_active_uq ON policy_activations (tenant_id, scope_type) WHERE revoked_at IS NULL;

CREATE TABLE request_events (                                 -- append-only, metadata only
  tenant_id text NOT NULL REFERENCES tenants (id),
  id text NOT NULL CHECK (length(id) = 36),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  request_id text NOT NULL CHECK (length(request_id) = 36),
  event_type text NOT NULL CHECK (event_type IN ('egress_authorized','completed')),
  actor_type text NOT NULL CHECK (actor_type IN ('demo_admin','service_account')),
  actor_ref blob NOT NULL CHECK (length(actor_ref) = 16),
  policy_id text, route_id text,
  decision text CHECK (decision IN ('allow','pseudonymize','redact','block')),
  status text NOT NULL CHECK (status IN ('egress_authorized','succeeded','blocked_input','blocked_output','rejected',
                                         'provider_error','provider_timeout','privacy_unavailable','internal_error')),
  reason_code text CHECK (reason_code IS NULL OR (length(reason_code) <= 48 AND reason_code NOT GLOB '*[^a-z0-9_]*')),
  input_category_counts text NOT NULL DEFAULT '{}' CHECK (json_valid(input_category_counts) AND json_type(input_category_counts) = 'object'
    AND input_category_counts NOT GLOB '*[^A-Z0-9_{}":,]*' AND input_category_counts NOT GLOB '*:[^0-9]*'),
  output_category_counts text NOT NULL DEFAULT '{}' CHECK (json_valid(output_category_counts) AND json_type(output_category_counts) = 'object'
    AND output_category_counts NOT GLOB '*[^A-Z0-9_{}":,]*' AND output_category_counts NOT GLOB '*:[^0-9]*'),
  latency_ms integer CHECK (latency_ms >= 0),
  tokens_in integer CHECK (tokens_in >= 0),
  tokens_out integer CHECK (tokens_out >= 0),
  engine_release text NOT NULL CHECK (length(engine_release) BETWEEN 1 AND 64),
  detector_mode text NOT NULL CHECK (detector_mode IN ('rules_only','rules_name_heuristic','rules_local_classifier')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, request_id, event_type),
  FOREIGN KEY (tenant_id, policy_id) REFERENCES policies (tenant_id, id),
  FOREIGN KEY (tenant_id, route_id) REFERENCES model_routes (tenant_id, id),
  CHECK ((event_type = 'egress_authorized') = (status = 'egress_authorized')),
  CHECK (event_type <> 'egress_authorized' OR (policy_id IS NOT NULL AND route_id IS NOT NULL
                                               AND decision IN ('allow','pseudonymize','redact')))
) STRICT;
CREATE INDEX request_events_created_idx ON request_events (tenant_id, created_at);

CREATE TABLE admin_events (                                   -- append-only
  tenant_id text NOT NULL REFERENCES tenants (id),
  id text NOT NULL CHECK (length(id) = 36),
  created_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  actor_type text NOT NULL CHECK (actor_type IN ('demo_admin','system')),
  action text NOT NULL CHECK (length(action) BETWEEN 5 AND 64 AND action NOT GLOB '*[^a-z_.]*'),
  resource_type text CHECK (resource_type IS NULL OR resource_type NOT GLOB '*[^a-z_]*'),
  resource_id text CHECK (resource_id IS NULL OR length(resource_id) = 36),
  outcome text NOT NULL DEFAULT 'success' CHECK (outcome IN ('success','denied','failed')),
  PRIMARY KEY (tenant_id, id)
) STRICT;
CREATE INDEX admin_events_created_idx ON admin_events (tenant_id, created_at);

CREATE TABLE usage_daily (
  tenant_id text NOT NULL,
  day text NOT NULL CHECK (length(day) = 10),                 -- UTC day YYYY-MM-DD
  route_id text NOT NULL,
  requests integer NOT NULL DEFAULT 0 CHECK (requests >= 0),
  requests_blocked integer NOT NULL DEFAULT 0 CHECK (requests_blocked >= 0),
  requests_with_usage integer NOT NULL DEFAULT 0 CHECK (requests_with_usage >= 0),
  tokens_in integer NOT NULL DEFAULT 0 CHECK (tokens_in >= 0),
  tokens_out integer NOT NULL DEFAULT 0 CHECK (tokens_out >= 0),
  PRIMARY KEY (tenant_id, day, route_id),
  FOREIGN KEY (tenant_id, route_id) REFERENCES model_routes (tenant_id, id)
) STRICT;

-- immutability / append-only (SQLite has no GRANTs: triggers are the only DB-side guard)
CREATE TRIGGER policies_no_update BEFORE UPDATE ON policies BEGIN SELECT RAISE(ABORT, 'policies are immutable'); END;
CREATE TRIGGER policies_no_delete BEFORE DELETE ON policies BEGIN SELECT RAISE(ABORT, 'policies are immutable'); END;
CREATE TRIGGER request_events_no_update BEFORE UPDATE ON request_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER request_events_no_delete BEFORE DELETE ON request_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER admin_events_no_update BEFORE UPDATE ON admin_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER admin_events_no_delete BEFORE DELETE ON admin_events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER policy_activations_guard BEFORE UPDATE ON policy_activations
  WHEN NEW.tenant_id IS NOT OLD.tenant_id OR NEW.id IS NOT OLD.id OR NEW.policy_id IS NOT OLD.policy_id
    OR NEW.active_from IS NOT OLD.active_from OR NEW.activated_by IS NOT OLD.activated_by OR OLD.revoked_at IS NOT NULL
  BEGIN SELECT RAISE(ABORT, 'only revoked_at may be set, once'); END;
CREATE TRIGGER api_keys_guard BEFORE UPDATE ON api_keys
  WHEN NEW.prefix IS NOT OLD.prefix OR NEW.digest IS NOT OLD.digest OR NEW.pepper_version IS NOT OLD.pepper_version
    OR NEW.tenant_id IS NOT OLD.tenant_id OR NEW.service_account_id IS NOT OLD.service_account_id
    OR NEW.expires_at IS NOT OLD.expires_at OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS NOT OLD.revoked_at)
  BEGIN SELECT RAISE(ABORT, 'only revoked_at and last_used_on may change'); END;

PRAGMA user_version = 1;
```

</details>

Abweichungen vom PostgreSQL-Entwurf und ihre Gründe:

- **Typen:** UUIDs und Zeitstempel als Text (UTC, ISO 8601 mit `Z`, von SQLite erzeugt), Digests als BLOB. `STRICT`-Tabellen erzwingen die deklarierten Typen (Spike S13).
- **Kategorienzählung:** SQLite erlaubt in CHECK keine Unterabfragen, `jsonb_each` wie in `app.category_counts_valid` ist daher nicht möglich. Ersatz: Der Text muss kompaktes JSON aus Grossbuchstaben, Ziffern und Unterstrich sein, und nach jedem Doppelpunkt steht eine Ziffer. Damit sind Textwerte wie `{"PERSON":"Demo Person"}`, Leerzeichen und Dezimalzahlen ausgeschlossen (Spike S12 bis S12e). Die Allowlist der Schlüssel prüft die App (Pydantic, `extra="forbid"`).
- **Policy-Digest:** SQLite hat kein eingebautes SHA-256; die App berechnet den Digest, die DB prüft nur die Länge. Ein Test vergleicht Digest und Text nach jedem Schreiben.
- **`admin_events`** ohne `actor_ref` und ohne `safe_metadata`: Im Demo gibt es nur einen Administrator; Aktion, Ressourcentyp, Ressourcen-ID und Ergebnis genügen.
- **`detector_mode`** ist neu und nur im Demo nötig: Charter §13 verlangt, dass die einfache Namensheuristik ohne lokales Modell sichtbar gekennzeichnet ist; das Protokoll hält fest, mit welchem Modus entschieden wurde. Im MVP deckt `engine_release` das ab.
- **`provider_configs.secret_ref`** enthält nur den Namen eines Konfigurationseintrags (Grossbuchstaben, Ziffern, Unterstrich), nie den Schlüssel; ein Wert, der wie ein Schlüssel aussieht, scheitert am CHECK (Spike S22). Externe Adapter brauchen eine Referenz (S21). Wo der Provider-Schlüssel im Demo liegt, ist ein Entscheid (Abschnitt 16, Nr. 15).

### 13.3 Pflichtregeln für die Umsetzung (D1-09)

1. **Je Verbindung:** `PRAGMA foreign_keys = ON` (Standard ist aus; ohne diese Einstellung greifen die zusammengesetzten FKs nicht, Spike S03), `PRAGMA trusted_schema = OFF`, `PRAGMA busy_timeout`. Einmal je Datei: `PRAGMA journal_mode = WAL`. Für Audit-Schreibvorgänge `PRAGMA synchronous = FULL`, damit ein bestätigtes `egress_authorized` einen Stromausfall übersteht, bevor der Provider angefragt wird.
2. **Startprüfung, fail closed:** SQLite-Version mindestens 3.37 (STRICT), `foreign_keys` aktiv, `PRAGMA user_version` gleich der erwarteten Schemaversion, Datei nicht für andere Benutzer lesbar (Modus 0600, Verzeichnis 0700). Sonst startet der Dienst nicht. Welche SQLite-Version das Basis-Image mitbringt, ist nicht geprüft; die Startprüfung macht das sichtbar.
3. **Transaktionen:** Schreibvorgänge mit `BEGIN IMMEDIATE`, kurz, nie über einen Provideraufruf hinweg (gleiche Abfolge wie Abschnitt 6.1). `completed` und Usage-Upsert in derselben Transaktion; der Upsert ist auch mit acht parallelen Schreibern exakt (Spike S24, keine Aussage über Durchsatz). **Abweichung im Stand D1:** Usage-Upsert und `completed` laufen in zwei Transaktionen, zuerst die Usage (`record_success` in `application/data/chat.py`); scheitert `completed`, bleibt die Anfrage in `usage_daily` gezählt, obwohl die Antwort zurückgehalten wird. Das ist offen und hat noch kein Ticket. Jede Änderung der Control Plane schreibt ihren `admin_events`-Eintrag in derselben Transaktion (INV-35, ADR-006; Port `UnitOfWork`): Scheitert der Eintrag, eine andere Anweisung der Änderung oder der Commit, bleibt von der Änderung nichts, und die API antwortet mit 503 `PRIVACY_UNAVAILABLE`. In dieser Transaktion wird keine gescheiterte Anweisung abgefangen und wiederholt, denn SQLite nimmt bei einem Fehler meist nur die eine Anweisung zurück, und frühere Schreibvorgänge blieben in der Transaktion. Eine Präfix-Kollision beim Erstellen eines Schlüssels fügt deshalb mit `ON CONFLICT DO NOTHING` nichts ein, statt zu scheitern.
4. **Repository-Schicht:** Jede Abfrage enthält `tenant_id = ?` als ersten Filter; ein Test durchsucht die SQL-Texte der Repository-Schicht nach Abfragen ohne diesen Filter. Parametrisierte Abfragen, kein dynamisches SQL.
5. **Keine Inhalte:** keine Spalte für Prompt, Antwort, Treffertext oder Hash davon; DB-Fehlertexte (sie enthalten den CHECK-Ausdruck) nie an Clients oder in Logs mit Nutzdaten. Der Kanarientest (T08) durchsucht auch die SQLite-Datei samt `-wal`-Datei.
6. **Schemaverwaltung:** eine versionierte SQL-Datei mit `PRAGMA user_version`; Alembic erst mit PostgreSQL (Vorschlag, entscheidet D1-09).

### 13.4 Prüfung (Spike)

Das DDL aus 13.2 wurde am 15.12.2026 mit Python 3.13.18 und SQLite 3.53.1 (nur Standardbibliothek) geladen; 28 Prüfschritte (S01 bis S24 sowie S12b bis S12e) liefen wie erwartet, darunter: FK über Mandantengrenze (S01, S02), Wirkungslosigkeit der FKs ohne `foreign_keys = ON` (S03), Append-only und Policy-Unveränderlichkeit (S07 bis S10), Textwerte in der Kategorienzählung (S12), zweite aktive Aktivierung (S14), Aktivierungswechsel in einer Transaktion (S15), Digest-Überschreiben und Rücknahme eines Widerrufs (S17, S19), Schlüssel statt Referenz in `secret_ref` (S22), 2000 parallele Upserts (S24). Das Skript liegt im privaten Arbeitsbereich (Übernahme nach `spikes/` mit DB-08). **Nicht geprüft:** Python 3.12, die SQLite-Version des Container-Images, ein asynchroner Treiber.

## 14. Lücken und Widersprüche der Spezifikation

| ID | Lücke / Widerspruch | Spec-Stelle | Vorschlag |
|---|---|---|---|
| GAP-DATA-01 | `team_members.identity_id` ist global und nicht mandantensicher referenzierbar | §05 Tabelle | `membership_id` mit zusammengesetztem FK |
| GAP-DATA-02 | Eine Rolle je Membership; «zweiter berechtigter Freigeber» ohne Rollendefinition | §04 Rollen, §05, §06 `policy:approve` | `membership_roles`; Freigaberecht als Scope von `policy_admin`, nie für eigene Lockerungen |
| GAP-DATA-03 | `policy_activations.scope_id` undefiniert und polymorph; Vorrang zwischen Mandant, Team und Route offen; Bezug Policy ↔ Route (`route:` im YAML) unklar | §03 Policy-Format, §05 | typisierte Scopes; MVP nur `tenant` und `route`, Route vor Mandant |
| GAP-DATA-04 | `policies.version` ohne Bezugsgrösse; Kanonisierung für `digest` fehlt; Version des Plattform-Minimums wird nicht referenziert | §03, §05 | `policy_key` + Version; RFC 8785; `engine_release` im Audit |
| GAP-DATA-05 | `request_events` ohne Tokens/Kosten (stehen in der Allowlist), ohne Output-Zählung, Grund-Code, Versionsbezug; Bedeutung von `decision` gegenüber `status` offen; unklar, welche abgelehnten Requests (401, 400, 413, 429) ein Ereignis erzeugen | §04 Audit, §05 | Spalten gemäss Entwurf; Erweiterung der Allowlist bestätigen; Vorschlag: Ereignis für jeden authentisierten Request ab Policy-Stufe und für 403, sonst nur Metriken |
| GAP-DATA-06 | Zeitpunkt und Inhalt des Start-Ereignisses nicht festgelegt; kein Umgang mit verwaisten Starts | §04, T14 | `egress_authorized` direkt vor Egress (Pflicht), frühes `started` optional, `reconciled` durch Job; Entscheid in ADR-013 (deckt sich mit GAP-ARCH-01) |
| GAP-DATA-07 | Ein Feld `retention_days` für drei Fristen; Legal Hold ohne Datenrepräsentation | §05 Retention | getrennte Felder, `legal_hold` |
| GAP-DATA-08 | «Restore mit erneuter Anwendung von Löschaufträgen» ist nicht erfüllbar, wenn die Aufträge nur in der restaurierten DB stehen; Widerrufe (Keys, Mitglieder, Aktivierungen) sind gar nicht erwähnt | §05 Retention, T12 | externes Sperr- und Löschjournal, Restore-Reihenfolge |
| GAP-DATA-09 | «Modell-Allowlist» je Service Account und «für Actor freigegebene Aliases» ohne Tabelle | §04 Rollen, §06 `/v1/models` | `route_grants` |
| GAP-DATA-10 | Konfiguration von Rate-, Token- und Budgetlimits hat keinen Speicherort (der Zählerdienst hält nur Zähler) | P08, §02, §04 DoS | Tabelle `quota_limits` nach Entscheid, wer Limits setzen darf; Zählertabellen, falls ADR-012 den PostgreSQL-Adapter wählt |
| GAP-DATA-11 | `estimated_cost_minor` rundet je Request; Preisbasis je Route fehlt; Tagesgrenze von `day` (Zeitzone) offen | §05 | Mikro-Einheiten, Preisfelder an der Route, UTC-Tag |
| GAP-DATA-12 | Einladungsprozess ohne Datenmodell; `identities` enthält weder Name noch E-Mail, die Mitgliederverwaltung kann Personen damit nicht erkennbar anzeigen | §07 User Journey, §05 | `invitations` mit Token; Entscheid zu Anzeigedaten |
| GAP-DATA-13 | Web-Session (BFF, HttpOnly-Cookie) braucht serverseitigen Zustand oder ein verschlüsseltes Cookie; §02 erlaubt den Redis-kompatiblen Dienst «nur für Zähler»; §05 enthält keine Session-Tabelle (vom Track arch als GAP-ARCH-07 übergeben) | §02 Stack, §04 Auth, §05 | Entscheid in ADR-009; für die Variante PostgreSQL liegt `web_sessions` mit `authn`-Funktionen vor (Abschnitt 7) |
| GAP-DATA-14 | Plattformereignisse ohne Mandant (Mandant anlegen, Legal Hold, Support) passen nicht in `admin_events`; zeitlich begrenzter Supportzugriff mit Kundengenehmigung ist nicht modelliert | §04 Rollen | `platform_events`; Support-Zugriff im MVP nicht anbieten oder eigenes Modell |
| GAP-DATA-15 | Ziel von `endpoint_ref` und Pflege der freigegebenen Endpunkte undefiniert; `data_class_limit` setzt eine Ordnung der Datenklassen voraus, die es nicht gibt | §03 Datenklassen, §05 | Endpunkt-Register als geprüfte Deployment-Konfiguration; Klassenmenge statt Limit |
| GAP-DATA-16 | «Serverseitig ausgewählte Systemvorlage» und mandantenspezifische Wörterbücher/Muster sind Textinhalte in der Konfiguration; Speicherort, Schutz und Verhältnis zu «Keine Textpayloads» fehlen | §03 Detektion, §05, §06 | Systemvorlagen im MVP nur plattformseitig im Repository; Wörterbücher als Teil der Policy-Definition klassifizieren (Dateninventar DI-35) |
| GAP-DATA-17 | Scopes am Service Account (§05) gegenüber «Scope» je API-Key (§07); Ablaufdatum optional oder Pflicht; Pepper-Rotation ohne Versionsfeld | §04 Auth, §05, §07 | Scopes am Service Account, `expires_at` Pflicht, `pepper_version` |
| GAP-DATA-18 | Spannungsfeld: Audit-Export in unveränderbaren Speicher gegenüber Löschung nach Frist und im Offboarding | §04 Audit Tampering, §05 Retention | Export je Mandant; Sperrfrist höchstens gleich Aufbewahrungsfrist; in ADR-006 festhalten |
| GAP-DATA-19 | Ableitung des pseudonymen Akteurs, Rotation, Auskunfts- und Löschfolgen nicht spezifiziert | §04 Audit, §09 | Abschnitt 9 |
| GAP-DATA-23 | P05 nennt zwei Adapter (OpenAI-kompatibel extern, lokal); Charter §9 verlangt schmale Adapter je Anbieter (Anthropic, OpenAI, Google und weitere). §05 sagt nicht, wie der Adaptertyp einer Route festgehalten wird und dass ein Wechsel von Anbieter oder Jurisdiktion nicht still geschehen darf | §01 P05, §05 `provider_configs`, Charter §9 | `adapter_type` als geschlossene Werteliste, Erweiterung nur per Migration; Änderungen an `adapter_type`, `endpoint_ref`, `region_claim` und `model_routes.provider_config_id` erzeugen ein `admin_event` und setzen die Freigabe zurück (Umsetzung in der Control Plane, Test in DB-04) |
| GAP-DATA-24 | Das Demo D1 speichert in SQLite (Charter §13); §05 und T05 setzen PostgreSQL mit RLS voraus. Für D1 gibt es damit keine DB-seitige Mandantentrennung | §05 Tenant Enforcement, §10 T05, Charter §13 | zulässig nur für einen Mandanten mit synthetischen Daten; Repository-Schicht mit Pflicht-`tenant_id` (Abschnitt 13.3); T05 gilt erst mit PostgreSQL als erfüllt |
| GAP-DATA-25 | Charter §13 sieht «Anbieter verbinden» in der Oberfläche vor; §04 verlangt Provider-Schlüssel im Secret Store mit KMS. Für D1 ist kein Secret Store vorgesehen, der Speicherort des eingegebenen Schlüssels ist offen | §04 Auth und Schlüssel, §06 `provider-configs`, Charter §13 | Abschnitt 16, Nr. 15 |

### 14.1 Abweichungen vom Anforderungskatalog (DAT-…)

Der Anforderungskatalog (`docs/requirements/anforderungskatalog-teil-a.md`) gibt die Feldlisten aus §05 wörtlich als Mindestumfang wieder. Wo dieser Entwurf bewusst davon abweicht, müssen Katalog oder Entwurf angepasst werden; sonst schlagen die dort vorgesehenen Schema-Tests fehl.

| Anforderung | Wortlaut (gekürzt) | Abweichung im Entwurf | Vorschlag |
|---|---|---|---|
| DAT-004 | jede Tabelle ausser `tenants` und `identities` hat `tenant_id NOT NULL` | `platform_events` hat keinen Mandanten, `web_sessions` erst nach der Organisationswahl | Ausnahmeliste des Schema-Tests um beide Tabellen erweitern; beide sind für Data Plane und Control Plane nicht lesbar |
| DAT-007 | `tenants.retention_days` | ersetzt durch `audit_retention_days` und `usage_retention_months` | Anforderung an GAP-DATA-07 anpassen |
| DAT-009 | `memberships.role` | Rollen in `membership_roles` | Anforderung auf «Rolle(n) je Membership abfragbar» umformulieren |
| DAT-011 | `team_members.identity_id` | `membership_id` (mandantensicherer FK) | Anforderung an GAP-DATA-01 anpassen |
| DAT-015 | `model_routes.data_class_limit` | `allowed_data_classes text[]` | Anforderung an GAP-DATA-15 anpassen |
| DAT-016 | `policies.definition_json` | `definition_canonical` (Text, Digest-Eingabe) plus generierte Spalte `definition` (jsonb) | Feldname im Katalog angleichen |
| DAT-017 | `policy_activations.scope_id` | `scope_type` mit `model_route_id`/`team_id` | Anforderung an GAP-DATA-03 anpassen |
| DAT-018 | `request_events.category_counts` | `input_category_counts` und `output_category_counts` | Feldliste im Katalog erweitern |
| DAT-019 | `usage_daily.estimated_cost_minor` | `estimated_cost_micros` | Anforderung an GAP-DATA-11 anpassen; Minor-Einheiten nur in der Anzeige |

## 15. Risiken

| ID | Risiko | Einstufung | Massnahme |
|---|---|---|---|
| RISK-DATA-01 | RLS wird als alleinige Mandantengrenze missverstanden; SQL-Injection oder dynamisches SQL kann den Kontext frei setzen | hoch | parametrisierte Abfragen, SAST-Regel, App-Autorisierung, Tests T05; bei Bedarf dedizierte Instanz je Kunde (Master v0.2 §02) |
| RISK-DATA-02 | Privilegierte Rollen (Superuser, Owner, Admin eines Managed-Dienstes) lesen und ändern alles, auch Audit | hoch | getrennte Verwahrung der Zugangsdaten, Break-Glass mit Protokoll, externer Audit-Export mit Hash-Kette |
| RISK-DATA-03 | Restore reaktiviert gelöschte oder widerrufene Daten | hoch | externes Journal, Restore-Reihenfolge, T05-40/T12 |
| RISK-DATA-04 | Audit-DB nicht schreibbar bedeutet Dienstausfall (fail closed); fehlende Partition als Auslöser | mittel | DEFAULT-Partition mit Alarm, Partitionen im Voraus, Verfügbarkeit der DB im SLO berücksichtigen |
| RISK-DATA-05 | Metadaten erlauben in kleinen Mandanten Rückschlüsse auf Personen (Zeitmuster je `actor_ref`) | mittel | Schlüsselrotation, kein Akteur in Aggregaten, Zugriff nur mit `audit:read`, Auditzugriffe protokollieren |
| RISK-DATA-06 | Eindeutigkeit `(request_id, event_type)` gilt nur je Partition | niedrig | Reconciler-Prüfung; Alternative unpartitionierte Tabelle bei kleinen Mengen |
| RISK-DATA-07 | Im Monolithen liegen Zugangsdaten mehrerer DB-Rollen in einem Prozess | mittel | Trennung als zweite Linie dokumentieren; getrennte Auslieferung der Datenebene als Option |
| RISK-DATA-08 | Freitextfelder (Team-, Service-Account-, Anzeigename, `region_claim`, `evidence_ref`, `model_id`) können Personendaten oder Geheimnisse aufnehmen | mittel | Längen- und Zeichenprüfung, Secret-Scanner auf Eingaben der Control Plane, Hinweis im UI |
| RISK-DATA-09 | Eine heisse Zeile in `usage_daily` je Mandant, Route und Tag begrenzt den Durchsatz | niedrig | messen; bei Bedarf asynchrone Verdichtung aus `request_events` |
| RISK-DATA-10 | Das SQLite-Modell des Demos wird später als Grundlage für den Pilot weiterverwendet, obwohl es keine DB-seitige Mandantentrennung hat | mittel | Startprüfung erlaubt genau einen Mandanten; Pilot nur mit PostgreSQL-Entwurf (Abschnitte 5 bis 11); Hinweis im Demo-Drehbuch |
| RISK-DATA-11 | Die Schemata von Demo und MVP laufen auseinander, die Repository-Schnittstelle bricht beim Wechsel | niedrig | gleiche Tabellen- und Spaltennamen; Repository-Tests laufen im MVP gegen beide Backends, bis SQLite entfällt |

## 16. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Schutzniveau der Auditintegrität im MVP | (a) nur Rechte und Trigger; (b) zusätzlich Export mit Batch-Hash-Kette in getrennten Speicher; (c) zusätzlich Hash-Kette je Zeile | (b); Exportintervall und Speicherziel mit Track infra festlegen (ADR-006) |
| 2 | Anzeigedaten von Mitgliedern | (a) nichts speichern, Verwaltung zeigt nur technische Kennungen; (b) Anzeigename (und optional E-Mail) je Membership speichern, mit dem Mitglied löschen; (c) bei Anzeige vom IdP abfragen | (b) mit Minimalumfang, juristisch gegenprüfen; (c) hängt vom IdP ab (ADR-002) |
| 3 | Wer ändert Aufbewahrungsfristen | (a) nur Plattform gemäss Vertrag; (b) Tenant Owner innerhalb vertraglicher Grenzen | (a) für den Pilot; Grenzen 1–730 Tage sind eine Annahme |
| 4 | Rotation der Actor-Schlüssel | (a) nie; (b) im Takt der Audit-Aufbewahrung; (c) monatlich | (b) |
| 5 | Standard-Lebensdauer von API-Keys (Ablauf ist Pflicht, Obergrenze 365 Tage gemäss API-ABW-21) | 90, 180 oder 365 Tage | Standard 90 Tage, Obergrenze 365 |
| 6 | Karenzfrist und Wortlaut der Löschbestätigung im Offboarding | (a) sofort; (b) feste Frist, z. B. 30 Tage; (c) vertraglich je Kunde | (c) mit Standardfrist; Bestätigung nennt ausdrücklich das Nachlaufen der Backups (bis 30 Tage) |
| 7 | Vier-Augen-Prinzip bei Mandanten mit nur einer berechtigten Person | (a) Lockerung nicht möglich, bis eine zweite Person berechtigt ist; (b) Freigabe durch Plattformbetrieb mit Protokoll; (c) Ausnahme mit Wartefrist | (a) für den Pilot (strengste Auslegung von Master v0.2 §03); mit Track sec abstimmen |
| 8 | Tagesgrenze und Währung der Nutzungsaggregate | UTC oder Europe/Zurich; eine Währung je Route | UTC im MVP, im UI kennzeichnen |
| 9 | Supportzugriff auf Mandanten | (a) im MVP keine Funktion; (b) modellierte, zeitlich begrenzte Freigabe durch den Kunden | (a) |
| 10 | PostgreSQL-Hauptversion | 16 (EOL 09.11.2028), 17 (EOL 08.11.2029), 18 (EOL 14.11.2030); 19.0 erschien am 19.11.2026 [Q10] | 17 oder 18 je nach Angebot des Hosters; nicht 19.0; Spike auf der gewählten Version wiederholen |
| 11 | Partitionierung der Audit-Tabellen ab Start | (a) ja, monatlich; (b) erst bei Bedarf | (a), weil der spätere Umbau teurer ist; ADR-006 |
| 12 | Anzahl Audit-Ereignisse je Request (ADR-013) | (a) drei: frühes `started`, `egress_authorized`, `completed`; (b) zwei: `egress_authorized`, `completed` | Schema trägt beide. Aus Datensicht genügt (b) für Master v0.2 §04; (a) kostet je Request eine Zeile und einen Commit mehr und macht dafür Abbrüche vor dem Egress sichtbar. Entscheid zusammen mit Track arch und Track sec |
| 13 | Ort der Web-Session (ADR-009) | (a) Tabelle `web_sessions` in PostgreSQL; (b) verschlüsseltes Cookie ohne Serverzustand; (c) Zähler-Store | (a): sofortiger Widerruf, Entzug der Membership wirkt beim nächsten Request, keine Inhalte; (c) widerspricht §02 «nur für Zähler» |
| 14 | Ableitung des pseudonymen `actor_ref` (Abschnitt 9) | (a) Zufallssurrogat mit Zuordnungstabelle (Empfehlung Track privacy); (c) HMAC mit Mandantenschlüssel (Stand DDL); (d) Kombination aus beidem | (d), gemeinsam mit Track privacy entscheiden und arbeitsrechtlich würdigen lassen; ADR-007 |
| 15 | Speicherort des Provider-Schlüssels im Demo D1 (GAP-DATA-25) | (a) nur aus Umgebungsvariable bzw. Konfigurationsdatei beim Start, die Oberfläche zeigt nur den Status; (b) Eingabe in der Oberfläche, nur im Arbeitsspeicher bis zum Neustart; (c) Eingabe in der Oberfläche, verschlüsselt in SQLite mit Schlüssel aus der Konfiguration | (a) als Standard, (b) zusätzlich für die Vorführung; (c) nicht, weil damit Schlüssel und Entschlüsselungsschlüssel auf demselben Host liegen und ein Kryptografie-Paket hinzukommt. In keinem Fall Klartext in SQLite, Logs oder Fehlern |
| 16 | Web-Session des Demo-Administrators | (a) nur im Arbeitsspeicher des einen Prozesses (Neustart meldet ab); (b) Tabelle in SQLite analog `web_sessions` | (a): weniger persistente Daten, D1 läuft als ein Prozess |
| 17 | Umgang mit der Demo-Datenbank | (a) Datei bleibt zwischen Vorführungen bestehen; (b) Zurücksetzen per Befehl, der Datei und `-wal`-Datei löscht und das Schema neu anlegt | (b) zusätzlich zu (a), damit vor jeder Vorführung ein definierter Stand möglich ist |

## 17. Auswirkungen auf das Backlog

Ticket-IDs: Die Spezifikation kennt im Epic DB nur DB-01. Andere Tracks haben in den Epics IAM, POL, COST, AUD und OPS bereits weitere Nummern vorgeschlagen. Um Kollisionen zu vermeiden, stehen alle neuen Tickets dieses Tracks im Epic DB (DB-02 bis DB-20); die Spalte «Betrifft» nennt das fachlich zugehörige Spec-Ticket. Die endgültige Nummerierung vergibt der Integrator.

| Ticket (Vorschlag) | Inhalt | Betrifft | Abhängigkeit | Done |
|---|---|---|---|---|
| DB-01 (präzisiert) | Alembic-Baseline aus diesem Entwurf: Schemas, Tabellen, Trigger, Policies, Rechte; Bootstrap-Skript für Rollen getrennt | DB-01 | IAM-01 | Schema lädt in CI auf der gewählten PostgreSQL-Version |
| DB-02 | `tenant_tx`-Wrapper, getrennte Pools je Login-Rolle, Lint-Regel gegen direkten Pool-Zugriff, Start-Selbsttest der Rollenattribute | DB-01 | DB-01 | T05-11 bis T05-13 |
| DB-03 | `authn`-Funktionen und Anbindung (API-Key-Prüfung, Identitätsauflösung, Einladung) | IAM-01 | DB-01 | T05-19 bis T05-22, T06 |
| DB-04 | Negativ-Testsuite Mandantentrennung T05-01 bis T05-44 als Integrationstests gegen echte PostgreSQL | DB-01 | DB-01 | Suite ist Merge-Gate |
| DB-05 | Katalog-Wächter in CI: RLS + FORCE überall, keine BYPASSRLS-Rollen, Views nur `security_invoker`, Definer-Funktionen nur in `authn`/`maint` | DB-01 | DB-01 | T05-15, T05-17, T05-18 |
| DB-06 | Entscheid und Test Connection-Pooling (ohne/mit PgBouncer, Prepared Statements, asyncpg oder psycopg) | DB-01 | DB-02 | dokumentiertes Spike-Ergebnis |
| DB-07 | DB-Parameter: Logging ohne Parameterwerte, Timeouts je Rolle, `REVOKE` auf Datenbank und Schema `public` | OPS-01 | DB-01 | Konfiguration in IaC, T08 |
| DB-08 | Spike-Skripte dieses Entwurfs nach `spikes/` übernehmen und auf der Zielversion wiederholen | DB-01 | ADR-021 | reproduzierbarer Lauf |
| DB-09 | Audit-Ereignistypen gemäss ADR-013, Spaltenrechte, JSON-Allowlist | AUD-01 | DB-01, ADR-013 | T03, T14, T05-44 |
| DB-10 | Partitionsverwaltung, DEFAULT-Partition mit Alarm, Reconciler für verwaiste Ereignisse | AUD-01 | DB-09 | T14, Alarmtest |
| DB-11 | Export je Mandant, `audit_checkpoints`, Integritätscheck, Protokollierung von Audit-Zugriffen | AUD-01 | DB-09, OPS-01, ADR-006 | Manipulationstest schlägt an |
| DB-12 | Retention-Job je Mandant, Legal Hold, Entfernen leerer Partitionen | AUD-01, OPS-01 | DB-10 | T05-26 bis T05-31 |
| DB-13 | API-Key-Speicherung: Prefix-Format gemäss API-ABW-21, Pepper-Versionen, Rotation, Widerruf mit Journal-Eintrag | IAM-01 | DB-03 | T06, Rotationstest |
| DB-14 | `actor_ref`-Ableitung gemäss Entscheid (Abschnitt 9), Schlüsselversionen im Secret Store, Auskunftsabfrage, Entkopplung beim Entfernen eines Mitglieds | IAM-01, AUD-01 | ADR-007 | Test: gleiche Person in zwei Mandanten ist nicht verknüpfbar |
| DB-15 | Kanonisches JSON und Digest, Versionierung je `policy_key`, Aktivierung mit Vier-Augen-Prüfung | POL-01 | DB-01, ADR-014 | T09 |
| DB-16 | Usage-Upsert in der Abschluss-Transaktion, Abgleich gegen `request_events`, Preisfelder | COST-01 | DB-09 | T11 |
| DB-17 | Offboarding-Job inklusive Secret Store, Zähler, Exporte; Löschbestätigung | OPS-01 | DB-12 | T12 |
| DB-18 | Sperr- und Löschjournal aus Sicht der Datenebene (Einträge bei Widerruf, Aktivierung, Löschung), Abgleich nach Restore gemäss RB-05 | OPS-01 | DB-13, DB-15, DB-17 | T05-40, T12 |
| DB-19 | Web-Session-Tabelle und `authn`-Session-Funktionen, Bereinigungsjob, Idle-Verlängerung (nur falls ADR-009 PostgreSQL wählt) | IAM-01, UI-01 | DB-03, ADR-009 | T05-41 bis T05-43 |
| DB-20 | Limit-/Quota-Konfiguration und, falls ADR-012 den PostgreSQL-Adapter wählt, Zählertabellen mit RLS | COST-01 | DB-01, ADR-012 | T11 |
| D1-09 (präzisiert, Release D1) | SQLite-Schema aus Abschnitt 13.2 mit `user_version`, Verbindungs-Pragmas, Startprüfung, Repository-Schicht mit Pflicht-`tenant_id`, Usage-Upsert in der Abschluss-Transaktion | D1-09 | D1-02 | Spike-Fälle S01 bis S24 als Unit-Tests; Kanarientest findet keine Rohtexte in Datei und `-wal`-Datei |
| DB-25 | Repository-Schnittstelle so schneiden, dass D1 (SQLite) und MVP (PostgreSQL) dieselben Tests bestehen; Abbau des SQLite-Backends nach dem Wechsel | DB-01 | D1-09, DB-02 | gemeinsame Repository-Testsuite grün gegen beide Backends |

Reihenfolge: D1-09 gehört in das Release D1 (Charter §13) und braucht keinen der DB-Tickets. DB-01 bis DB-05 gehören in S1 (Gate «Cross-Tenant/Auth Tests grün», Master v0.2 §11); DB-09 und DB-10 müssen vor dem ersten echten Provideraufruf fertig sein (Master v0.2 §11).

## Quellen (Abruf 14.12.2026)

- [Q1] PostgreSQL-Dokumentation: `GRANT` (Versionen 15 und 16), `CREATE INDEX`, `CREATE VIEW` (14 und 15), `transaction_timeout` (17) — https://www.postgresql.org/docs/16/sql-grant.html, https://www.postgresql.org/docs/15/sql-createindex.html, https://www.postgresql.org/docs/15/sql-createview.html, https://www.postgresql.org/docs/17/runtime-config-client.html
- [Q2] `uuidv7()` — https://www.postgresql.org/docs/18/functions-uuid.html; `uuid.uuid7()` — https://docs.python.org/3.14/library/uuid.html
- [Q3] asyncpg 0.32.0 (Apache-2.0): FAQ zu PgBouncer und `Connection.reset()` — https://magicstack.github.io/asyncpg/current/faq.html, https://magicstack.github.io/asyncpg/current/api/index.html, https://pypi.org/project/asyncpg/. psycopg 3.3.10 ist laut PyPI LGPL-3.0-only (Bewertung: Track Supply Chain) — https://pypi.org/project/psycopg/
- [Q4] PgBouncer 1.26.1: Feature-Matrix und Changelog — https://www.pgbouncer.org/features.html, https://www.pgbouncer.org/changelog.html
- [Q5] Row Security Policies — https://www.postgresql.org/docs/16/ddl-rowsecurity.html, https://www.postgresql.org/docs/16/sql-createpolicy.html
- [Q6] `pg_dump --enable-row-security` — https://www.postgresql.org/docs/16/app-pgdump.html
- [Q7] `COPY` und RLS — https://www.postgresql.org/docs/16/sql-copy.html
- [Q8] Logging-Parameter — https://www.postgresql.org/docs/16/runtime-config-logging.html
- [Q9] Einschränkungen partitionierter Tabellen — https://www.postgresql.org/docs/16/ddl-partitioning.html
- [Q10] Versionen und Supportende — https://www.postgresql.org/versions.json
- [Q11] SQLite-Dokumentation (Abruf 15.12.2026): STRICT-Tabellen ab 3.37.0 — https://www.sqlite.org/stricttables.html; Fremdschlüssel standardmässig aus, je Verbindung einzuschalten — https://www.sqlite.org/foreignkeys.html; CHECK ohne Unterabfragen — https://www.sqlite.org/lang_createtable.html; UPSERT ab 3.24.0 — https://www.sqlite.org/lang_upsert.html; `synchronous = FULL` ist im WAL-Modus dauerhaft (durable), `trusted_schema` — https://www.sqlite.org/pragma.html
- OpenID Connect Core 1.0, Länge von `sub` — https://openid.net/specs/openid-connect-core-1_0.html
- RFC 8785, JSON Canonicalization Scheme (JCS), Status Informational — https://www.rfc-editor.org/rfc/rfc8785
- Aussagen zu logischer Replikation/CDC und zum Zusammenspiel von SQLAlchemy mit PgBouncer: UNVERIFIZIERT (Modellwissen), in DB-06 zu prüfen.
