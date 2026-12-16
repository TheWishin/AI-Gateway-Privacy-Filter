import { useEffect } from "react";
import type { ComponentType } from "react";
import { Layout } from "./components/Layout";
import AuditPage from "./pages/audit";
import KeysPage from "./pages/keys";
import LoginPage from "./pages/login";
import OverviewPage from "./pages/overview";
import PlaygroundPage from "./pages/playground";
import PolicyPage from "./pages/policy";
import ProvidersPage from "./pages/providers";
import type { RouteId } from "./router";
import { useRoute } from "./router";
import { SessionProvider, useSession } from "./session";
import { de } from "./texts/de";
import { fmt } from "./texts/format";

const PAGES: Record<RouteId, { component: ComponentType; title: string }> = {
  playground: { component: PlaygroundPage, title: de.playground.title },
  overview: { component: OverviewPage, title: de.overview.title },
  policy: { component: PolicyPage, title: de.policy.title },
  providers: { component: ProvidersPage, title: de.providers.title },
  keys: { component: KeysPage, title: de.keys.title },
  audit: { component: AuditPage, title: de.audit.title },
};

function Shell() {
  const { status } = useSession();
  const route = useRoute();
  const page = PAGES[route];

  useEffect(() => {
    const title = status === "signed-in" ? page.title : de.login.title;
    document.title = fmt(de.app.documentTitle, { page: title });
  }, [status, page.title]);

  if (status === "loading") {
    return <div className="spinner" role="status" aria-label={de.states.loading.page} />;
  }
  if (status === "signed-out") {
    return <LoginPage />;
  }
  const Page = page.component;
  return (
    <Layout current={route} title={page.title}>
      <Page />
    </Layout>
  );
}

export function App() {
  return (
    <SessionProvider>
      <Shell />
    </SessionProvider>
  );
}
