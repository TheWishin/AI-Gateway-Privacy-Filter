import type { MouseEvent, ReactNode } from "react";
import { ROUTES, navigate, pathFor } from "../router";
import type { RouteId } from "../router";
import { useSession } from "../session";
import { de } from "../texts/de";
import { DemoBanner } from "./DemoBanner";

const NAV_LABEL: Record<RouteId, string> = {
  playground: de.nav.playground,
  overview: de.nav.overview,
  policy: de.nav.policy,
  providers: de.nav.providers,
  keys: de.nav.keys,
  audit: de.nav.audit,
};

function onNavigate(event: MouseEvent<HTMLAnchorElement>, id: RouteId): void {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) {
    return;
  }
  event.preventDefault();
  navigate(pathFor(id));
}

export function Layout({ current, children }: { current: RouteId; children: ReactNode }) {
  const { signOut } = useSession();
  return (
    <div className="app">
      <a className="skip-link" href="#main">
        {de.app.skipToContent}
      </a>
      <header className="app-header">
        <span className="app-brand">{de.app.name}</span>
        <span className="demo-label">{de.demo.label}</span>
        <div className="app-header__end">
          <span className="app-header__user">{de.nav.demoAdmin}</span>
          <button
            type="button"
            className="btn btn--quiet btn--on-header"
            onClick={() => {
              signOut().catch(() => undefined);
            }}
          >
            {de.nav.signOut}
          </button>
        </div>
      </header>
      <DemoBanner />
      <nav className="app-nav" aria-label={de.nav.label}>
        <ul>
          {ROUTES.map((route) => (
            <li key={route.id}>
              <a
                href={route.path}
                aria-current={route.id === current ? "page" : undefined}
                onClick={(event) => onNavigate(event, route.id)}
              >
                {NAV_LABEL[route.id]}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <main className="app-main" id="main" tabIndex={-1}>
        {children}
      </main>
    </div>
  );
}
