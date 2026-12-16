import type { UsageReport } from "../../api/types";

export interface UsageSummaryData {
  requests: number;
  /** Requests per decision (lower case API keys); null when the server reported none. */
  decisions: Record<string, number> | null;
  blockRate: number | null;
  tokensIn: number;
  tokensOut: number;
  categories: Record<string, number>;
  routes: Array<{ route: string; requests: number }>;
}

/** Sum the usage rows of the report. Aggregated values only; nothing per actor exists. */
export function summarize(report: UsageReport): UsageSummaryData {
  let requests = 0;
  let tokensIn = 0;
  let tokensOut = 0;
  let sawDecisions = false;
  const decisions: Record<string, number> = {};
  const categories: Record<string, number> = {};
  const routes = new Map<string, number>();
  for (const row of report.data) {
    requests += row.requests;
    tokensIn += row.tokens_in ?? 0;
    tokensOut += row.tokens_out ?? 0;
    routes.set(row.route, (routes.get(row.route) ?? 0) + row.requests);
    // Absent without a value (gateway-d1.yaml); `null` from an older gateway counts as absent.
    if (row.decision_counts != null) {
      sawDecisions = true;
      for (const [key, count] of Object.entries(row.decision_counts)) {
        decisions[key] = (decisions[key] ?? 0) + count;
      }
    }
    for (const [key, count] of Object.entries(row.category_counts ?? {})) {
      categories[key] = (categories[key] ?? 0) + count;
    }
  }
  const blocked = decisions["block"] ?? 0;
  return {
    requests,
    decisions: sawDecisions ? decisions : null,
    blockRate: sawDecisions && requests > 0 ? blocked / requests : null,
    tokensIn,
    tokensOut,
    categories,
    routes: [...routes.entries()]
      .map(([route, count]) => ({ route, requests: count }))
      .sort((a, b) => b.requests - a.requests),
  };
}
