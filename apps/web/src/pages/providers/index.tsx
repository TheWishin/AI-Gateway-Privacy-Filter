import "./providers.css";
import { api } from "../../api/client";
import type { ProviderConfig, ProviderConfigList } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { ErrorState, LoadingState } from "../shared/feedback";
import { providerStatusLabel } from "../shared/providers";
import { useLoad } from "../shared/useLoad";
import { ProviderCard, REAL_PROVIDERS_SETTING } from "./ProviderCard";
import type { RealProvider } from "./ProviderCard";

/** Real providers always offered; Gemini only when the server lists it. */
function realProviders(configs: ProviderConfig[]): RealProvider[] {
  const list: RealProvider[] = ["openai", "anthropic"];
  if (configs.some((config) => config.name === "gemini")) {
    list.push("gemini");
  }
  return list;
}

/** Providers: the demo provider (active) and real providers with write-only keys. */
export default function ProvidersPage() {
  const { state, reload } = useLoad(async () => {
    const { data } = await api<ProviderConfigList>("GET", "/api/v1/provider-configs?limit=100");
    return data.data;
  });
  const demo = state.status === "ready" ? state.data.find((c) => c.name === "demo") : undefined;

  return (
    <div className="page providers">
      <header className="page-header">
        <h1>{de.providers.title}</h1>
        <p className="lead">{de.providers.intro}</p>
        <p className="muted">{de.providers.coverage}</p>
      </header>

      {state.status === "loading" && <LoadingState text={de.providers.loading} />}
      {state.status === "error" && (
        <ErrorState error={state.error} intro={de.providers.loadFailed} onRetry={reload} />
      )}
      {state.status === "ready" && (
        <>
          <section className="section" aria-labelledby="prov-demo">
            <div className="card stack">
              <div className="cluster">
                <h2 id="prov-demo">{de.providers.demo.name}</h2>
                <span className="badge badge--active">
                  {providerStatusLabel(demo?.status ?? "approved")}
                </span>
              </div>
              <p>{de.providers.demo.description}</p>
              <p className="field__hint">{de.providers.demo.detail}</p>
            </div>
          </section>

          <section className="section" aria-labelledby="prov-real">
            <h2 id="prov-real">{de.providers.realTitle}</h2>
            <div className="banner banner--info">
              <p>{de.providers.enablement.byConfig}</p>
              <p>{fmt(de.providers.enablement.setting, { setting: REAL_PROVIDERS_SETTING })}</p>
              <p>{de.providers.external.syntheticExplain}</p>
            </div>
            <div className="grid providers__grid">
              {realProviders(state.data).map((name) => (
                <ProviderCard
                  key={name}
                  name={name}
                  config={state.data.find((config) => config.name === name)}
                  onSaved={reload}
                />
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
