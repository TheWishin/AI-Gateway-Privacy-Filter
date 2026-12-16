import { de } from "../../texts/de";
import { DecisionBadge } from "../shared/DecisionBadge";
import { formatNumber, formatPercent } from "../shared/format";
import type { UsageSummaryData } from "./summary";

const DECISION_ORDER = ["block", "redact", "pseudonymize", "allow"] as const;
const CATEGORY_ORDER = [
  "SECRET",
  "HIGH_RISK",
  "CH_ID",
  "FINANCIAL",
  "CONTACT",
  "PERSON",
  "CONFIDENTIAL",
  "UNKNOWN",
] as const;

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="metric">
      <dt>{label}</dt>
      <dd>{value}</dd>
      {hint !== undefined && <p className="field__hint">{hint}</p>}
    </div>
  );
}

export function UsageSummary({ summary }: { summary: UsageSummaryData }) {
  const blocked = summary.decisions?.["block"];
  const categoryRows = CATEGORY_ORDER.filter((key) => (summary.categories[key] ?? 0) > 0);
  return (
    <div className="stack">
      <dl className="metrics group">
        <Metric label={de.overview.metrics.requests} value={formatNumber(summary.requests)} />
        <Metric
          label={de.overview.metrics.blocked}
          value={blocked === undefined ? de.common.value.notAvailable : formatNumber(blocked)}
        />
        <Metric
          label={de.overview.metrics.blockRate}
          value={
            summary.blockRate === null
              ? de.common.value.notAvailable
              : formatPercent(summary.blockRate)
          }
          hint={de.overview.metrics.blockRateHint}
        />
        <Metric label={de.overview.metrics.tokensIn} value={formatNumber(summary.tokensIn)} />
        <Metric
          label={de.overview.metrics.tokensOut}
          value={formatNumber(summary.tokensOut)}
          hint={de.overview.metrics.tokensHint}
        />
      </dl>

      {summary.decisions !== null && (
        <div className="ov-block">
          <h3>{de.overview.metrics.byDecision}</h3>
          <div className="table-wrap" role="region" tabIndex={0} aria-label={de.overview.tableCaption}>
            <table>
              <caption>{de.overview.metrics.byDecision}</caption>
              <thead>
                <tr>
                  <th scope="col">{de.decisions.heading}</th>
                  <th scope="col" className="num">
                    {de.overview.metrics.requests}
                  </th>
                </tr>
              </thead>
              <tbody>
                {DECISION_ORDER.map((key) => (
                  <tr key={key}>
                    <th scope="row">
                      <DecisionBadge decision={key} />
                    </th>
                    <td className="num">{formatNumber(summary.decisions?.[key] ?? 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="ov-block">
        <h3>{de.overview.categoriesTitle}</h3>
        <p className="field__hint">{de.overview.categoriesHint}</p>
        <div className="table-wrap" role="region" tabIndex={0} aria-label={de.overview.categoriesTitle}>
          <table>
            <caption>{de.overview.categoriesTitle}</caption>
            <thead>
              <tr>
                <th scope="col">{de.categories.heading}</th>
                <th scope="col" className="num">
                  {de.overview.categoriesCount}
                </th>
              </tr>
            </thead>
            <tbody>
              {categoryRows.length === 0 && (
                <tr>
                  <td colSpan={2}>{de.overview.categoriesEmpty}</td>
                </tr>
              )}
              {categoryRows.map((key) => (
                <tr key={key}>
                  <th scope="row">{de.categories[key].label}</th>
                  <td className="num">{formatNumber(summary.categories[key] ?? 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {summary.routes.length > 0 && (
        <div className="ov-block">
          <h3>{de.overview.metrics.byRoute}</h3>
          <div className="table-wrap" role="region" tabIndex={0} aria-label={de.overview.metrics.byRoute}>
            <table>
              <caption>{de.overview.metrics.byRoute}</caption>
              <thead>
                <tr>
                  <th scope="col">{de.audit.column.route}</th>
                  <th scope="col" className="num">
                    {de.overview.metrics.requests}
                  </th>
                </tr>
              </thead>
              <tbody>
                {summary.routes.map((row) => (
                  <tr key={row.route}>
                    <th scope="row" className="mono">
                      {row.route}
                    </th>
                    <td className="num">{formatNumber(row.requests)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
