import "./overview.css";
import { api } from "../../api/client";
import type { ProviderConfigList, UsageReport } from "../../api/types";
import { navigate } from "../../router";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { EmptyState, ErrorState, LoadingState } from "../shared/feedback";
import { useLoad } from "../shared/useLoad";
import { ProviderStatus } from "./ProviderStatus";
import { summarize } from "./summary";
import { UsageSummary } from "./UsageSummary";

const WINDOW_DAYS = 7;

function isoDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}

/** Overview: aggregated numbers only (usage report and provider status). */
export default function OverviewPage() {
  const usage = useLoad(async () => {
    const to = new Date();
    const from = new Date(to.getTime() - (WINDOW_DAYS - 1) * 86_400_000);
    const query = new URLSearchParams({ from: isoDay(from), to: isoDay(to) });
    const { data } = await api<UsageReport>("GET", `/api/v1/usage?${query.toString()}`);
    return summarize(data);
  });
  const providers = useLoad(async () => {
    const { data } = await api<ProviderConfigList>("GET", "/api/v1/provider-configs?limit=100");
    return data.data;
  });

  return (
    <div className="page overview">
      <header className="page-header">
        <h1>{de.overview.title}</h1>
        <p className="lead">{de.overview.intro}</p>
        <p className="muted">{de.overview.aggregateNote}</p>
      </header>

      <section className="section" aria-labelledby="ov-usage">
        <h2 id="ov-usage">{fmt(de.overview.period, { period: de.overview.periodLast7Days })}</h2>
        {usage.state.status === "loading" && <LoadingState text={de.overview.loading} />}
        {usage.state.status === "error" && (
          <ErrorState
            error={usage.state.error}
            intro={de.overview.loadFailed}
            onRetry={usage.reload}
          />
        )}
        {usage.state.status === "ready" && usage.state.data.requests === 0 && (
          <EmptyState title={de.overview.emptyTitle} body={de.overview.emptyBody}>
            <button type="button" className="btn btn--primary" onClick={() => navigate("/")}>
              {de.overview.emptyAction}
            </button>
          </EmptyState>
        )}
        {usage.state.status === "ready" && usage.state.data.requests > 0 && (
          <UsageSummary summary={usage.state.data} />
        )}
      </section>

      <section className="section" aria-labelledby="ov-providers">
        <h2 id="ov-providers">{de.overview.providersTitle}</h2>
        {providers.state.status === "loading" && <LoadingState text={de.states.loading.data} />}
        {providers.state.status === "error" && (
          <ErrorState
            error={providers.state.error}
            intro={de.providers.loadFailed}
            onRetry={providers.reload}
          />
        )}
        {providers.state.status === "ready" && <ProviderStatus configs={providers.state.data} />}
      </section>
    </div>
  );
}
