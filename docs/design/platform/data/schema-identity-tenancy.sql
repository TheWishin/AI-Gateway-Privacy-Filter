-- schema-identity-tenancy.sql
-- Draft DDL for PostgreSQL 16: tenants, identities, memberships (+ membership_roles), teams,
-- team_members, service_accounts, api_keys.
-- Basis: docs/architecture/datenmodell-und-mandantentrennung.md, section 5.3 (names kept).
-- Status: design draft, NOT executed against a database. Synthetic data only; this file holds none.
-- Executed by the migration role as gw_owner. RLS policies and GRANTs: see the RLS work package.
-- No column in this file stores prompt, response or match text, prompt hashes or mappings.

CREATE SCHEMA IF NOT EXISTS app;

-- Maintains updated_at / row_version for mutable resources (basis for If-Match, Master v0.2 §06).
CREATE OR REPLACE FUNCTION app.touch_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at := now();
  NEW.row_version := OLD.row_version + 1;
  RETURN NEW;
END $$;

-- memberships.identity_id may only be cleared (removal); it is never rebound to another identity,
-- and a tombstone never becomes active again (proposal ÄV-05). Message carries no row data.
CREATE OR REPLACE FUNCTION app.guard_membership_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.identity_id IS DISTINCT FROM OLD.identity_id AND NEW.identity_id IS NOT NULL THEN
    RAISE EXCEPTION 'identity_id on %.% may only be cleared', TG_TABLE_SCHEMA, TG_TABLE_NAME
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN NEW;
END $$;

-- A revoked API key stays revoked: revoked_at / revoked_by are write-once (proposal ÄV-05).
CREATE OR REPLACE FUNCTION app.guard_api_key_revocation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.revoked_at IS NOT NULL
     AND (NEW.revoked_at IS DISTINCT FROM OLD.revoked_at OR NEW.revoked_by IS DISTINCT FROM OLD.revoked_by) THEN
    RAISE EXCEPTION 'revocation on %.% cannot be changed', TG_TABLE_SCHEMA, TG_TABLE_NAME
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN NEW;
END $$;

-- ===== tenants: root of tenancy, keyed by id only =====
CREATE TABLE app.tenants (
  id                     uuid        NOT NULL DEFAULT gen_random_uuid(),
  slug                   text        NOT NULL,
  display_name           text,
  status                 text        NOT NULL DEFAULT 'active',
  audit_retention_days   integer     NOT NULL DEFAULT 90,
  usage_retention_months integer     NOT NULL DEFAULT 12,
  legal_hold             boolean     NOT NULL DEFAULT false,
  created_at             timestamptz NOT NULL DEFAULT now(),
  updated_at             timestamptz NOT NULL DEFAULT now(),
  row_version            integer     NOT NULL DEFAULT 1,
  deleted_at             timestamptz,
  CONSTRAINT tenants_pk PRIMARY KEY (id),
  CONSTRAINT tenants_slug_uq UNIQUE (slug),
  CONSTRAINT tenants_slug_ck CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$'),
  CONSTRAINT tenants_display_name_ck CHECK (char_length(display_name) BETWEEN 1 AND 120),
  CONSTRAINT tenants_status_ck CHECK (status IN ('provisioning', 'active', 'suspended', 'offboarding', 'deleted')),
  CONSTRAINT tenants_audit_retention_ck CHECK (audit_retention_days BETWEEN 1 AND 730),
  CONSTRAINT tenants_usage_retention_ck CHECK (usage_retention_months BETWEEN 1 AND 36),
  CONSTRAINT tenants_deleted_ck CHECK ((status = 'deleted') = (deleted_at IS NOT NULL)),
  CONSTRAINT tenants_tombstone_ck CHECK (status <> 'deleted' OR display_name IS NULL)        -- proposal ÄV-03
);

-- ===== identities: global (no tenant_id); reachable only through authn.* SECURITY DEFINER functions =====
CREATE TABLE app.identities (
  id           uuid        NOT NULL DEFAULT gen_random_uuid(),
  oidc_issuer  text        NOT NULL,
  oidc_subject text        NOT NULL,
  status       text        NOT NULL DEFAULT 'active',
  created_at   timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT identities_pk PRIMARY KEY (id),
  CONSTRAINT identities_issuer_subject_uq UNIQUE (oidc_issuer, oidc_subject),               -- login path
  CONSTRAINT identities_issuer_ck CHECK (oidc_issuer ~ '^https://' AND char_length(oidc_issuer) <= 255),
  CONSTRAINT identities_subject_ck CHECK (char_length(oidc_subject) BETWEEN 1 AND 255),
  CONSTRAINT identities_status_ck CHECK (status IN ('active', 'disabled'))
);

-- ===== memberships: identity <-> tenant; tombstone keeps references valid =====
CREATE TABLE app.memberships (
  tenant_id   uuid        NOT NULL,
  id          uuid        NOT NULL DEFAULT gen_random_uuid(),
  identity_id uuid,                                     -- NULL once removed (tombstone)
  status      text        NOT NULL DEFAULT 'active',
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  row_version integer     NOT NULL DEFAULT 1,
  removed_at  timestamptz,
  CONSTRAINT memberships_pk PRIMARY KEY (tenant_id, id),
  CONSTRAINT memberships_identity_uq UNIQUE (tenant_id, identity_id),  -- NULLs distinct: many tombstones allowed
  CONSTRAINT memberships_tenant_fk FOREIGN KEY (tenant_id) REFERENCES app.tenants (id),
  CONSTRAINT memberships_identity_fk FOREIGN KEY (identity_id) REFERENCES app.identities (id),
  CONSTRAINT memberships_status_ck CHECK (status IN ('active', 'suspended', 'removed')),
  CONSTRAINT memberships_removed_identity_ck CHECK ((status = 'removed') = (identity_id IS NULL)),
  CONSTRAINT memberships_removed_at_ck CHECK ((status = 'removed') = (removed_at IS NOT NULL))
);

-- ===== membership_roles: replaces memberships.role from §05 (several roles per member) =====
CREATE TABLE app.membership_roles (
  tenant_id     uuid        NOT NULL,
  membership_id uuid        NOT NULL,
  role          text        NOT NULL,
  granted_by    uuid,
  granted_at    timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT membership_roles_pk PRIMARY KEY (tenant_id, membership_id, role),
  CONSTRAINT membership_roles_membership_fk FOREIGN KEY (tenant_id, membership_id)
    REFERENCES app.memberships (tenant_id, id) ON DELETE CASCADE,
  CONSTRAINT membership_roles_granted_by_fk FOREIGN KEY (tenant_id, granted_by)
    REFERENCES app.memberships (tenant_id, id),
  CONSTRAINT membership_roles_role_ck CHECK (role IN ('tenant_owner', 'policy_admin', 'auditor', 'member'))
);

-- ===== teams =====
CREATE TABLE app.teams (
  tenant_id   uuid        NOT NULL,
  id          uuid        NOT NULL DEFAULT gen_random_uuid(),
  name        text        NOT NULL,
  status      text        NOT NULL DEFAULT 'active',
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  row_version integer     NOT NULL DEFAULT 1,
  CONSTRAINT teams_pk PRIMARY KEY (tenant_id, id),
  CONSTRAINT teams_tenant_fk FOREIGN KEY (tenant_id) REFERENCES app.tenants (id),
  CONSTRAINT teams_name_ck CHECK (char_length(name) BETWEEN 1 AND 80),
  CONSTRAINT teams_status_ck CHECK (status IN ('active', 'archived'))
);

-- ===== team_members: references the membership, not the global identity (GAP-DATA-01) =====
CREATE TABLE app.team_members (
  tenant_id     uuid        NOT NULL,
  team_id       uuid        NOT NULL,
  membership_id uuid        NOT NULL,                 -- spec §05: identity_id
  created_at    timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT team_members_pk PRIMARY KEY (tenant_id, team_id, membership_id),
  CONSTRAINT team_members_team_fk FOREIGN KEY (tenant_id, team_id)
    REFERENCES app.teams (tenant_id, id) ON DELETE CASCADE,
  CONSTRAINT team_members_membership_fk FOREIGN KEY (tenant_id, membership_id)
    REFERENCES app.memberships (tenant_id, id) ON DELETE CASCADE
);

-- ===== service_accounts =====
CREATE TABLE app.service_accounts (
  tenant_id   uuid        NOT NULL,
  id          uuid        NOT NULL DEFAULT gen_random_uuid(),
  name        text        NOT NULL,
  team_id     uuid,
  scopes      text[]      NOT NULL DEFAULT '{}',
  status      text        NOT NULL DEFAULT 'active',
  created_by  uuid,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  row_version integer     NOT NULL DEFAULT 1,
  CONSTRAINT service_accounts_pk PRIMARY KEY (tenant_id, id),
  CONSTRAINT service_accounts_tenant_fk FOREIGN KEY (tenant_id) REFERENCES app.tenants (id),
  CONSTRAINT service_accounts_team_fk FOREIGN KEY (tenant_id, team_id) REFERENCES app.teams (tenant_id, id),
  CONSTRAINT service_accounts_created_by_fk FOREIGN KEY (tenant_id, created_by)
    REFERENCES app.memberships (tenant_id, id),
  CONSTRAINT service_accounts_name_ck CHECK (char_length(name) BETWEEN 1 AND 80),
  CONSTRAINT service_accounts_scopes_ck CHECK (cardinality(scopes) <= 32 AND array_position(scopes, NULL) IS NULL),
  CONSTRAINT service_accounts_status_ck CHECK (status IN ('active', 'disabled', 'deleted'))
);

-- ===== api_keys: only public prefix + HMAC-SHA-256 digest; never the plaintext key =====
CREATE TABLE app.api_keys (
  tenant_id          uuid        NOT NULL,
  id                 uuid        NOT NULL DEFAULT gen_random_uuid(),
  service_account_id uuid        NOT NULL,
  prefix             text        NOT NULL,            -- public lookup handle
  digest             bytea       NOT NULL,            -- HMAC-SHA-256(pepper[pepper_version], full token)
  pepper_version     smallint    NOT NULL,            -- pepper itself lives in the secret store only
  created_by         uuid,
  created_at         timestamptz NOT NULL DEFAULT now(),
  expires_at         timestamptz NOT NULL,
  revoked_at         timestamptz,
  revoked_by         uuid,
  last_used_on       date,                            -- day granularity only
  CONSTRAINT api_keys_pk PRIMARY KEY (tenant_id, id),
  CONSTRAINT api_keys_prefix_uq UNIQUE (prefix),       -- global: lookup happens before tenant context exists
  CONSTRAINT api_keys_service_account_fk FOREIGN KEY (tenant_id, service_account_id)
    REFERENCES app.service_accounts (tenant_id, id),
  CONSTRAINT api_keys_created_by_fk FOREIGN KEY (tenant_id, created_by) REFERENCES app.memberships (tenant_id, id),
  CONSTRAINT api_keys_revoked_by_fk FOREIGN KEY (tenant_id, revoked_by) REFERENCES app.memberships (tenant_id, id),
  CONSTRAINT api_keys_prefix_ck CHECK (prefix ~ '^[a-z2-7]{8}$'),
  CONSTRAINT api_keys_digest_ck CHECK (octet_length(digest) = 32),
  CONSTRAINT api_keys_pepper_version_ck CHECK (pepper_version > 0),
  CONSTRAINT api_keys_expiry_ck CHECK (expires_at > created_at),
  CONSTRAINT api_keys_revoked_ck CHECK (revoked_at IS NULL OR revoked_at >= created_at),       -- proposal ÄV-04
  CONSTRAINT api_keys_revoked_by_ck CHECK (revoked_by IS NULL OR revoked_at IS NOT NULL)       -- proposal ÄV-04
);

-- ===== indexes =====
-- Every tenant-scoped index starts with tenant_id, except the two pre-tenant lookups
-- (memberships_identity_idx for login, api_keys_prefix_uq for the key check).
-- Login: (oidc_issuer, oidc_subject) is served by identities_issuer_subject_uq; then identity -> memberships:
CREATE INDEX memberships_identity_idx ON app.memberships (identity_id) WHERE identity_id IS NOT NULL;
-- Member list per tenant, cursor pagination on (created_at, id), tombstones excluded (proposal ÄV-02):
CREATE INDEX memberships_list_idx ON app.memberships (tenant_id, created_at, id) WHERE status <> 'removed';
CREATE INDEX membership_roles_granted_by_idx ON app.membership_roles (tenant_id, granted_by);
CREATE UNIQUE INDEX teams_name_uq ON app.teams (tenant_id, lower(name));
-- Team member list is served by team_members_pk; reverse path (teams of a member):
CREATE INDEX team_members_membership_idx ON app.team_members (tenant_id, membership_id);
CREATE UNIQUE INDEX service_accounts_name_uq ON app.service_accounts (tenant_id, lower(name)) WHERE status <> 'deleted';
CREATE INDEX service_accounts_team_idx ON app.service_accounts (tenant_id, team_id);
-- Key check: prefix lookup is served by api_keys_prefix_uq; key list per service account:
CREATE INDEX api_keys_service_account_idx ON app.api_keys (tenant_id, service_account_id);

-- ===== triggers =====
CREATE TRIGGER tenants_touch BEFORE UPDATE ON app.tenants
  FOR EACH ROW EXECUTE FUNCTION app.touch_row();
CREATE TRIGGER memberships_touch BEFORE UPDATE ON app.memberships
  FOR EACH ROW EXECUTE FUNCTION app.touch_row();
CREATE TRIGGER teams_touch BEFORE UPDATE ON app.teams
  FOR EACH ROW EXECUTE FUNCTION app.touch_row();
CREATE TRIGGER service_accounts_touch BEFORE UPDATE ON app.service_accounts
  FOR EACH ROW EXECUTE FUNCTION app.touch_row();
CREATE TRIGGER memberships_identity_guard BEFORE UPDATE OF identity_id ON app.memberships
  FOR EACH ROW EXECUTE FUNCTION app.guard_membership_identity();
CREATE TRIGGER api_keys_revocation_guard BEFORE UPDATE OF revoked_at, revoked_by ON app.api_keys
  FOR EACH ROW EXECUTE FUNCTION app.guard_api_key_revocation();

-- ===== row level security: ENABLE + FORCE; policies follow in the RLS work package =====
-- Until GRANTs and policies exist, no role (owner included, because of FORCE) can read or write
-- any row: without a GRANT the result is "permission denied", with a GRANT but no policy zero rows.
ALTER TABLE app.tenants          ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.tenants          FORCE ROW LEVEL SECURITY;
ALTER TABLE app.identities       ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.identities       FORCE ROW LEVEL SECURITY;
ALTER TABLE app.memberships      ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.memberships      FORCE ROW LEVEL SECURITY;
ALTER TABLE app.membership_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.membership_roles FORCE ROW LEVEL SECURITY;
ALTER TABLE app.teams            ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.teams            FORCE ROW LEVEL SECURITY;
ALTER TABLE app.team_members     ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.team_members     FORCE ROW LEVEL SECURITY;
ALTER TABLE app.service_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.service_accounts FORCE ROW LEVEL SECURITY;
ALTER TABLE app.api_keys         ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.api_keys         FORCE ROW LEVEL SECURITY;

COMMENT ON TABLE app.identities IS 'Global OIDC identity; no tenant_id; visible only via authn functions';
COMMENT ON COLUMN app.api_keys.digest IS 'HMAC-SHA-256 with pepper; plaintext key is shown once and never stored';
