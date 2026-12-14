-- rls-policies.sql
-- Row-level security policies for the 15 tables of master spec v0.2 section 05.
-- Target: PostgreSQL 16. Draft only: NOT executed against a database (see rls-regeln-je-tabelle.md, section 8).
--
-- Preconditions (applied before this file):
--   * roles from docs/architecture/datenmodell-und-mandantentrennung.md section 5.2
--   * schemas, tables, triggers and app.current_tenant_id() from section 5.3
--     (or the platform/data DDL and tenant-context files that refine them)
-- Replaces the policy block of section 6.2 for the 15 tables below. The seven additional tables
-- (membership_roles, invitations, web_sessions, route_grants, tenant_actor_keys, platform_events,
-- audit_checkpoints) keep their section 6.2 policies; this file only enforces ENABLE + FORCE on them.
-- GRANTs are not part of this file (column and command rights: roles-and-grants.sql / section 6.4).
--
-- Abbreviations in comments: P = tenant predicate, OB = offboarding job running.
-- Run as gw_migrator with SET ROLE gw_owner, inside one transaction.

BEGIN;

-- ===== 0. preconditions =====
DO $$
DECLARE src text;
BEGIN
  SELECT pg_catalog.pg_get_functiondef(p.oid) INTO src   -- deparsed, covers string and BEGIN ATOMIC bodies
  FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
  WHERE n.nspname = 'app' AND p.proname = 'current_tenant_id' AND p.pronargs = 0;
  IF src IS NULL THEN
    RAISE EXCEPTION 'precondition failed: app.current_tenant_id() is missing';
  END IF;
  -- the context must be read with missing_ok = true and an empty value must map to NULL
  IF src !~ 'current_setting\(\s*''app\.tenant_id''(::text)?\s*,\s*true\s*\)' OR src !~* 'nullif' THEN
    RAISE EXCEPTION 'precondition failed: app.current_tenant_id() must use current_setting(''app.tenant_id'', true) and nullif';
  END IF;
END $$;

-- ===== 1. helper functions used by policies (SECURITY INVOKER: evaluated under the caller's own policies) =====
CREATE OR REPLACE FUNCTION app.offboarding_running() RETURNS boolean
LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
  SELECT EXISTS (SELECT 1 FROM app.deletion_jobs j
                 WHERE j.tenant_id = app.current_tenant_id()
                   AND j.scope = 'tenant_offboarding' AND j.status = 'running') $$;

-- NULL (no context, unknown tenant, legal hold) means: nothing is deletable
CREATE OR REPLACE FUNCTION app.audit_delete_cutoff() RETURNS timestamptz
LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
  SELECT CASE WHEN t.legal_hold THEN NULL
              WHEN app.offboarding_running() THEN 'infinity'::timestamptz
              ELSE now() - make_interval(days => t.audit_retention_days) END
  FROM app.tenants t WHERE t.id = app.current_tenant_id() $$;

CREATE OR REPLACE FUNCTION app.usage_delete_cutoff() RETURNS date
LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
  SELECT CASE WHEN t.legal_hold THEN NULL
              WHEN app.offboarding_running() THEN 'infinity'::date
              ELSE (current_date - make_interval(months => t.usage_retention_months))::date END
  FROM app.tenants t WHERE t.id = app.current_tenant_id() $$;

REVOKE ALL ON FUNCTION app.offboarding_running(), app.audit_delete_cutoff(), app.usage_delete_cutoff() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.current_tenant_id()
  TO gw_data_plane, gw_control_plane, gw_audit_writer, gw_maintenance, gw_provisioner;
GRANT EXECUTE ON FUNCTION app.offboarding_running(), app.audit_delete_cutoff(), app.usage_delete_cutoff()
  TO gw_maintenance;

-- ===== 2. remove section 6.2 policies on the 15 tables (idempotent; no-op on a fresh database) =====
DO $$
DECLARE t text; p text;
BEGIN
  FOREACH t IN ARRAY ARRAY['tenants','identities','memberships','teams','team_members','service_accounts',
      'api_keys','provider_configs','model_routes','policies','policy_activations','request_events',
      'usage_daily','admin_events','deletion_jobs'] LOOP
    FOREACH p IN ARRAY ARRAY['tenant_guard','tenant_access','offboarding_only','tenants_self','tenants_self_update',
        'tenants_list','tenants_provision','tenants_operate','identities_authn','authn_lookup','authn_redeem_add',
        'audit_append','audit_read','audit_retention','usage_upsert','usage_read','usage_retention'] LOOP
      EXECUTE format('DROP POLICY IF EXISTS %I ON app.%I', p, t);
    END LOOP;
  END LOOP;
END $$;

-- ===== 3. ENABLE + FORCE =====
-- 3a) the 15 tables of section 05, explicitly
ALTER TABLE app.tenants            ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.tenants            FORCE ROW LEVEL SECURITY;
ALTER TABLE app.identities         ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.identities         FORCE ROW LEVEL SECURITY;
ALTER TABLE app.memberships        ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.memberships        FORCE ROW LEVEL SECURITY;
ALTER TABLE app.teams              ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.teams              FORCE ROW LEVEL SECURITY;
ALTER TABLE app.team_members       ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.team_members       FORCE ROW LEVEL SECURITY;
ALTER TABLE app.service_accounts   ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.service_accounts   FORCE ROW LEVEL SECURITY;
ALTER TABLE app.api_keys           ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.api_keys           FORCE ROW LEVEL SECURITY;
ALTER TABLE app.provider_configs   ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.provider_configs   FORCE ROW LEVEL SECURITY;
ALTER TABLE app.model_routes       ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.model_routes       FORCE ROW LEVEL SECURITY;
ALTER TABLE app.policies           ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.policies           FORCE ROW LEVEL SECURITY;
ALTER TABLE app.policy_activations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.policy_activations FORCE ROW LEVEL SECURITY;
ALTER TABLE app.request_events     ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.request_events     FORCE ROW LEVEL SECURITY;
ALTER TABLE app.usage_daily        ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.usage_daily        FORCE ROW LEVEL SECURITY;
ALTER TABLE app.admin_events       ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.admin_events       FORCE ROW LEVEL SECURITY;
ALTER TABLE app.deletion_jobs      ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.deletion_jobs      FORCE ROW LEVEL SECURITY;

-- 3b) platform minimum: every other table and every existing partition in schema app
--     (new partitions get ENABLE + FORCE in maint.ensure_event_partitions; partitions carry no policies)
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT c.oid::regclass AS tbl
           FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'app' AND c.relkind IN ('r', 'p') LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', r.tbl);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', r.tbl);
  END LOOP;
END $$;

-- ===== 4. restrictive guards: P for every runtime role, one policy per command =====
-- Restrictive policies are ANDed with the permissive ones; a too-wide permissive policy added later
-- still cannot cross the tenant boundary. P is NULL without context, so the guard is never true.

-- tenants is keyed by id; platform roles (maintenance, provisioner, authn definer) are not guarded here (section 5.3)
CREATE POLICY rls_guard_sel ON app.tenants AS RESTRICTIVE FOR SELECT TO gw_data_plane, gw_control_plane
  USING (id = (SELECT app.current_tenant_id()));
CREATE POLICY rls_guard_ins ON app.tenants AS RESTRICTIVE FOR INSERT TO gw_data_plane, gw_control_plane
  WITH CHECK (id = (SELECT app.current_tenant_id()));
CREATE POLICY rls_guard_upd ON app.tenants AS RESTRICTIVE FOR UPDATE TO gw_data_plane, gw_control_plane
  USING (id = (SELECT app.current_tenant_id())) WITH CHECK (id = (SELECT app.current_tenant_id()));
CREATE POLICY rls_guard_del ON app.tenants AS RESTRICTIVE FOR DELETE TO gw_data_plane, gw_control_plane
  USING (id = (SELECT app.current_tenant_id()));

-- identities is global: only the authn definer role (inside authn functions) may ever see a row
CREATE POLICY rls_authn_only_sel ON app.identities AS RESTRICTIVE FOR SELECT TO PUBLIC
  USING (current_user = 'gw_authn_definer');
CREATE POLICY rls_authn_only_ins ON app.identities AS RESTRICTIVE FOR INSERT TO PUBLIC
  WITH CHECK (current_user = 'gw_authn_definer');
CREATE POLICY rls_authn_only_upd ON app.identities AS RESTRICTIVE FOR UPDATE TO PUBLIC
  USING (current_user = 'gw_authn_definer') WITH CHECK (current_user = 'gw_authn_definer');
CREATE POLICY rls_authn_only_del ON app.identities AS RESTRICTIVE FOR DELETE TO PUBLIC
  USING (current_user = 'gw_authn_definer');

-- the 13 tenant-scoped tables
DO $$
DECLARE t text;
  runtime constant text := 'gw_data_plane, gw_control_plane, gw_audit_writer, gw_maintenance, gw_provisioner';
  pred    constant text := 'tenant_id = (SELECT app.current_tenant_id())';
BEGIN
  FOREACH t IN ARRAY ARRAY['memberships','teams','team_members','service_accounts','api_keys',
      'provider_configs','model_routes','policies','policy_activations','request_events',
      'usage_daily','admin_events','deletion_jobs'] LOOP
    EXECUTE format('CREATE POLICY rls_guard_sel ON app.%I AS RESTRICTIVE FOR SELECT TO %s USING (%s)', t, runtime, pred);
    EXECUTE format('CREATE POLICY rls_guard_ins ON app.%I AS RESTRICTIVE FOR INSERT TO %s WITH CHECK (%s)', t, runtime, pred);
    EXECUTE format('CREATE POLICY rls_guard_upd ON app.%I AS RESTRICTIVE FOR UPDATE TO %s USING (%s) WITH CHECK (%s)', t, runtime, pred, pred);
    EXECUTE format('CREATE POLICY rls_guard_del ON app.%I AS RESTRICTIVE FOR DELETE TO %s USING (%s)', t, runtime, pred);
  END LOOP;
END $$;

-- audit tables: no UPDATE for anybody, DELETE only for members of gw_maintenance (retention)
CREATE POLICY rls_no_update ON app.request_events AS RESTRICTIVE FOR UPDATE TO PUBLIC
  USING (false) WITH CHECK (false);
CREATE POLICY rls_delete_maint_only ON app.request_events AS RESTRICTIVE FOR DELETE TO PUBLIC
  USING ((SELECT pg_catalog.pg_has_role('gw_maintenance', 'MEMBER')));
CREATE POLICY rls_no_update ON app.admin_events AS RESTRICTIVE FOR UPDATE TO PUBLIC
  USING (false) WITH CHECK (false);
CREATE POLICY rls_delete_maint_only ON app.admin_events AS RESTRICTIVE FOR DELETE TO PUBLIC
  USING ((SELECT pg_catalog.pg_has_role('gw_maintenance', 'MEMBER')));

-- ===== 5. permissive policies, one per table x command x role =====

-- ---------- tenants ----------
CREATE POLICY dp_select ON app.tenants FOR SELECT TO gw_data_plane
  USING (id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.tenants FOR SELECT TO gw_control_plane
  USING (id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_update ON app.tenants FOR UPDATE TO gw_control_plane
  USING (id = (SELECT app.current_tenant_id())) WITH CHECK (id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.tenants FOR SELECT TO gw_maintenance USING (true);       -- tenant list for jobs
CREATE POLICY mt_update ON app.tenants FOR UPDATE TO gw_maintenance                      -- tombstone in offboarding
  USING (id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()))
  WITH CHECK (id = (SELECT app.current_tenant_id()) AND status IN ('offboarding', 'deleted'));
CREATE POLICY pv_select ON app.tenants FOR SELECT TO gw_provisioner USING (true);
CREATE POLICY pv_insert ON app.tenants FOR INSERT TO gw_provisioner
  WITH CHECK (status IN ('provisioning', 'active') AND deleted_at IS NULL AND NOT legal_hold);
CREATE POLICY pv_update ON app.tenants FOR UPDATE TO gw_provisioner
  USING (status <> 'deleted') WITH CHECK (status <> 'deleted');
CREATE POLICY ad_select ON app.tenants FOR SELECT TO gw_authn_definer USING (true);    -- inside authn functions only

-- ---------- identities (global, auth path only) ----------
CREATE POLICY ad_select ON app.identities FOR SELECT TO gw_authn_definer USING (true);
CREATE POLICY ad_insert ON app.identities FOR INSERT TO gw_authn_definer WITH CHECK (true);
CREATE POLICY ad_update ON app.identities FOR UPDATE TO gw_authn_definer USING (true) WITH CHECK (true);
CREATE POLICY ad_delete ON app.identities FOR DELETE TO gw_authn_definer USING (true);

-- ---------- memberships ----------
CREATE POLICY dp_select ON app.memberships FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.memberships FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_update ON app.memberships FOR UPDATE TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.memberships FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.memberships FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));
CREATE POLICY ad_select ON app.memberships FOR SELECT TO gw_authn_definer USING (true);
CREATE POLICY ad_insert ON app.memberships FOR INSERT TO gw_authn_definer           -- invitation redemption only
  WITH CHECK (status = 'active' AND EXISTS (
    SELECT 1 FROM app.invitations i
    WHERE i.tenant_id = memberships.tenant_id AND i.redeemed_at IS NULL
      AND i.revoked_at IS NULL AND i.expires_at > now()));

-- ---------- teams ----------
CREATE POLICY dp_select ON app.teams FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.teams FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.teams FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_update ON app.teams FOR UPDATE TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.teams FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.teams FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));

-- ---------- team_members ----------
CREATE POLICY dp_select ON app.team_members FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.team_members FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.team_members FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_delete ON app.team_members FOR DELETE TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.team_members FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.team_members FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));

-- ---------- service_accounts ----------
CREATE POLICY dp_select ON app.service_accounts FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.service_accounts FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.service_accounts FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_update ON app.service_accounts FOR UPDATE TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.service_accounts FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.service_accounts FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));
CREATE POLICY ad_select ON app.service_accounts FOR SELECT TO gw_authn_definer USING (true);

-- ---------- api_keys ----------
CREATE POLICY dp_select ON app.api_keys FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY dp_update ON app.api_keys FOR UPDATE TO gw_data_plane                 -- last_used_on only (column grant)
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.api_keys FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.api_keys FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND revoked_at IS NULL);
CREATE POLICY cp_update ON app.api_keys FOR UPDATE TO gw_control_plane              -- revoke once, never un-revoke
  USING (tenant_id = (SELECT app.current_tenant_id()) AND revoked_at IS NULL)
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND revoked_at IS NOT NULL);
CREATE POLICY mt_select ON app.api_keys FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.api_keys FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));
CREATE POLICY ad_select ON app.api_keys FOR SELECT TO gw_authn_definer USING (true);

-- ---------- provider_configs ----------
CREATE POLICY dp_select ON app.provider_configs FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.provider_configs FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.provider_configs FOR INSERT TO gw_control_plane      -- approval is a separate UPDATE
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND status = 'draft');
CREATE POLICY cp_update ON app.provider_configs FOR UPDATE TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.provider_configs FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.provider_configs FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));

-- ---------- model_routes ----------
CREATE POLICY dp_select ON app.model_routes FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.model_routes FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.model_routes FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_update ON app.model_routes FOR UPDATE TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.model_routes FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.model_routes FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));

-- ---------- policies (immutable versions: no UPDATE policy) ----------
CREATE POLICY dp_select ON app.policies FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.policies FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.policies FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.policies FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.policies FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));

-- ---------- policy_activations ----------
CREATE POLICY dp_select ON app.policy_activations FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.policy_activations FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.policy_activations FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND revoked_at IS NULL);
CREATE POLICY cp_update ON app.policy_activations FOR UPDATE TO gw_control_plane    -- approve or revoke, not after revocation
  USING (tenant_id = (SELECT app.current_tenant_id()) AND revoked_at IS NULL)
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.policy_activations FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.policy_activations FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND (SELECT app.offboarding_running()));

-- ---------- request_events (audit, append-only) ----------
CREATE POLICY cp_select ON app.request_events FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY aw_insert ON app.request_events FOR INSERT TO gw_audit_writer
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND event_type <> 'reconciled');
CREATE POLICY mt_select ON app.request_events FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_insert ON app.request_events FOR INSERT TO gw_maintenance
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND event_type = 'reconciled');
CREATE POLICY mt_delete ON app.request_events FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND created_at < (SELECT app.audit_delete_cutoff()));

-- ---------- usage_daily ----------
CREATE POLICY dp_select ON app.usage_daily FOR SELECT TO gw_data_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_select ON app.usage_daily FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY aw_select ON app.usage_daily FOR SELECT TO gw_audit_writer             -- needed by INSERT ... ON CONFLICT DO UPDATE
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY aw_insert ON app.usage_daily FOR INSERT TO gw_audit_writer
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY aw_update ON app.usage_daily FOR UPDATE TO gw_audit_writer
  USING (tenant_id = (SELECT app.current_tenant_id())) WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.usage_daily FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.usage_daily FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND day < (SELECT app.usage_delete_cutoff()));

-- ---------- admin_events (audit, append-only) ----------
CREATE POLICY cp_select ON app.admin_events FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.admin_events FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY aw_insert ON app.admin_events FOR INSERT TO gw_audit_writer
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY pv_insert ON app.admin_events FOR INSERT TO gw_provisioner
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_select ON app.admin_events FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_insert ON app.admin_events FOR INSERT TO gw_maintenance
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_delete ON app.admin_events FOR DELETE TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()) AND created_at < (SELECT app.audit_delete_cutoff()));

-- ---------- deletion_jobs (record survives offboarding: no DELETE policy) ----------
CREATE POLICY cp_select ON app.deletion_jobs FOR SELECT TO gw_control_plane
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY cp_insert ON app.deletion_jobs FOR INSERT TO gw_control_plane
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND status = 'requested');
CREATE POLICY mt_select ON app.deletion_jobs FOR SELECT TO gw_maintenance
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY mt_update ON app.deletion_jobs FOR UPDATE TO gw_maintenance            -- progress only: approved -> running -> completed|failed
  USING (tenant_id = (SELECT app.current_tenant_id()) AND status IN ('approved', 'running'))
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND status IN ('running', 'completed', 'failed')
              AND not_before <= now());                                              -- grace period is respected
CREATE POLICY pv_select ON app.deletion_jobs FOR SELECT TO gw_provisioner
  USING (tenant_id = (SELECT app.current_tenant_id()));
CREATE POLICY pv_insert ON app.deletion_jobs FOR INSERT TO gw_provisioner
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id()) AND status = 'requested');
CREATE POLICY pv_update ON app.deletion_jobs FOR UPDATE TO gw_provisioner            -- approve, cancel, legal hold
  USING (tenant_id = (SELECT app.current_tenant_id()) AND status NOT IN ('running', 'completed'))
  WITH CHECK (tenant_id = (SELECT app.current_tenant_id())                           -- never 'running': that would open
              AND status IN ('requested', 'approved', 'cancelled', 'blocked_legal_hold'));  -- OB deletes and audit cutoff 'infinity'

COMMIT;

-- ===== 6. verification queries (run separately in CI after migration; kept as comments) =====
-- a) every table and partition in app has RLS enabled and forced (expect 0 rows):
--    SELECT c.oid::regclass FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
--     WHERE n.nspname = 'app' AND c.relkind IN ('r','p') AND NOT (c.relrowsecurity AND c.relforcerowsecurity);
-- b) no FOR ALL policy and no permissive policy for PUBLIC on the 15 tables (expect 0 rows):
--    SELECT tablename, policyname FROM pg_catalog.pg_policies
--     WHERE schemaname = 'app' AND (cmd = 'ALL' OR (permissive = 'PERMISSIVE' AND 'public' = ANY (roles)));
-- c) every INSERT/UPDATE policy has WITH CHECK (expect 0 rows):
--    SELECT tablename, policyname FROM pg_catalog.pg_policies
--     WHERE schemaname = 'app' AND cmd IN ('INSERT','UPDATE') AND with_check IS NULL;
-- d) every tenant-scoped table has four restrictive guards (expect 13 rows with count 4):
--    SELECT tablename, count(*) FROM pg_catalog.pg_policies
--     WHERE schemaname = 'app' AND policyname LIKE 'rls_guard_%' AND tablename <> 'tenants' GROUP BY tablename;
-- e) the guards only cover the five runtime roles: every role with a permissive policy on a tenant-scoped
--    table must be one of them or gw_authn_definer (expect 0 rows):
--    SELECT tablename, policyname, r FROM pg_catalog.pg_policies, unnest(roles) AS r
--     WHERE schemaname = 'app' AND permissive = 'PERMISSIVE' AND tablename NOT IN ('tenants', 'identities')
--       AND r NOT IN ('gw_data_plane', 'gw_control_plane', 'gw_audit_writer', 'gw_maintenance',
--                     'gw_provisioner', 'gw_authn_definer');
-- f) no session default for the context parameter (role, database or role-in-database; expect 0 rows):
--    SELECT setrole, setdatabase FROM pg_catalog.pg_db_role_setting
--     WHERE EXISTS (SELECT 1 FROM unnest(setconfig) AS s WHERE s LIKE 'app.tenant_id=%');
