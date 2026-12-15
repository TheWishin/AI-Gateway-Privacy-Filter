import type { ProviderConfig } from "../../api/types";
import { de } from "../../texts/de";
import { providerName, providerStatusLabel } from "../shared/providers";

export function ProviderStatus({ configs }: { configs: ProviderConfig[] }) {
  if (configs.length === 0) {
    return <p>{de.overview.providersEmpty}</p>;
  }
  return (
    <div className="table-wrap" role="region" tabIndex={0} aria-label={de.overview.providersTitle}>
      <table>
        <thead>
          <tr>
            <th scope="col">{de.providers.column.provider}</th>
            <th scope="col">{de.providers.column.status}</th>
            <th scope="col">{de.providers.column.key}</th>
          </tr>
        </thead>
        <tbody>
          {configs.map((config) => (
            <tr key={config.id}>
              <th scope="row">{providerName(config.name)}</th>
              <td>
                <span className={config.status === "approved" ? "badge badge--active" : "badge"}>
                  {providerStatusLabel(config.status)}
                </span>
              </td>
              <td>
                {config.name === "demo"
                  ? de.providers.demo.keyNotNeeded
                  : config.secret_set
                    ? de.providers.key.statusSet
                    : de.providers.key.statusNotSet}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
