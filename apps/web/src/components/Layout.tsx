import type { MouseEvent, ReactNode } from "react";
import type { Me } from "../api/types";
import { ROUTES, navigate, pathFor } from "../router";
import type { RouteId } from "../router";
import { useSession } from "../session";
import { de } from "../texts/de";
import { fmt, plural } from "../texts/format";
import { DemoBanner } from "./DemoBanner";
import { AppMark, NavIcon } from "./Icon";

const NAV_LABEL: Record<RouteId, string> = {
  playground: de.nav.playground,
  overview: de.nav.overview,
  policy: de.nav.policy,
  providers: de.nav.providers,
  keys: de.nav.keys,
  audit: de.nav.audit,
};

type Membership = Me["memberships"][number];

function onNavigate(event: MouseEvent<HTMLAnchorElement>, id: RouteId): void {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) {
    return;
  }
  event.preventDefault();
  navigate(pathFor(id));
}

/** The membership of the active tenant, taken from the server-side session (`/me`). */
function activeMembership(me: Me | null): Membership | undefined {
  if (me === null || me.active_tenant_id === null) {
    return undefined;
  }
  return me.memberships.find((membership) => membership.tenant_id === me.active_tenant_id);
}

/**
 * Desktop window frame (D1-15): sidebar with app identity and navigation, toolbar with
 * the page title (the only h1) and sign-out, demo info bar, content, status bar.
 */
export function Layout({
  current,
  title,
  children,
}: {
  current: RouteId;
  title: string;
  children: ReactNode;
}) {
  const { me, signOut } = useSession();
  const membership = activeMembership(me);
  const roles = membership?.roles.map((role) => de.nav.roleLabels[role]) ?? [];
  return (
    <div className="app">
      <a className="skip-link" href="#main">
        {de.app.skipToContent}
      </a>
      <div className="app-sidebar">
        <div className="app-identity">
          <AppMark className="app-mark" />
          <div className="app-identity__text">
            <span className="app-identity__name">{de.app.name}</span>
            {membership !== undefined && (
              <span className="app-identity__tenant">
                {fmt(de.nav.tenant, { tenant: membership.tenant_slug })}
              </span>
            )}
          </div>
        </div>
        <nav className="app-nav" aria-label={de.nav.label}>
          <ul>
            {ROUTES.map((route) => (
              <li key={route.id}>
                <a
                  href={route.path}
                  aria-current={route.id === current ? "page" : undefined}
                  onClick={(event) => onNavigate(event, route.id)}
                >
                  <NavIcon id={route.id} />
                  <span>{NAV_LABEL[route.id]}</span>
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      <div className="app-window">
        <header className="app-toolbar">
          <h1>{title}</h1>
          <div className="app-toolbar__end">
            <button
              type="button"
              className="btn"
              onClick={() => {
                signOut().catch(() => undefined);
              }}
            >
              {de.nav.signOut}
            </button>
          </div>
        </header>
        <DemoBanner />
        <main className="app-main" id="main" tabIndex={-1}>
          {children}
        </main>
        <footer className="app-statusbar" aria-label={de.nav.statusLabel}>
          <p>{fmt(de.nav.signedInAs, { name: de.nav.demoAdmin })}</p>
          {roles.length > 0 && <p>{plural(de.nav.roles, roles.length, { roles: roles.join(", ") })}</p>}
          <p className="app-statusbar__end">{de.nav.access}</p>
        </footer>
      </div>
    </div>
  );
}
