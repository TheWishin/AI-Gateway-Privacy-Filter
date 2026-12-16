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
      <p className="page-intro">{de.providers.intro}</p>

      {state.status === "loading" && <LoadingState text={de.providers.loading} />}
      {state.status === "error" && (
        <ErrorState error={state.error} intro={de.providers.loadFailed} onRetry={reload} />
      )}
      {state.status === "ready" && (
        <>
          <section className="section" aria-labelledby="prov-demo">
            <div className="group">
              <div className="group__row">
                <div className="group__label">
                  <h2 id="prov-demo">{de.providers.demo.name}</h2>
                  <p className="field__hint">{de.providers.demo.description}</p>
                </div>
                <span className="badge badge--active">
                  {providerStatusLabel(demo?.status ?? "approved")}
                </span>
              </div>
              <div className="group__row">
                <details>
                  <summary>{de.common.button.showDetails}</summary>
                  <p>{de.providers.demo.detail}</p>
                </details>
              </div>
            </div>
          </section>

          <section className="section" aria-labelledby="prov-real">
            <h2 id="prov-real">{de.providers.realTitle}</h2>
            <div className="section-note">
              <p className="section-hint">{de.providers.enablement.byConfig}</p>
              <details>
                <summary>{de.common.button.showDetails}</summary>
                <p>{fmt(de.providers.enablement.setting, { setting: REAL_PROVIDERS_SETTING })}</p>
                <p>{de.providers.external.syntheticExplain}</p>
                <p>{de.providers.coverage}</p>
              </details>
            </div>
            {realProviders(state.data).map((name) => (
              <ProviderCard
                key={name}
                name={name}
                config={state.data.find((config) => config.name === name)}
                onSaved={reload}
              />
            ))}
          </section>
        </>
      )}
    </div>
  );
}
