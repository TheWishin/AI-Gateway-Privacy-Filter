import type { PolicySummary } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { formatDateTime } from "../shared/format";

export function VersionList({
  versions,
  onActivate,
}: {
  versions: PolicySummary[];
  onActivate: (version: PolicySummary) => void;
}) {
  const v = de.policy.versions;
  if (versions.length === 0) {
    return <p>{v.empty}</p>;
  }
  return (
    <div className="table-wrap" role="region" tabIndex={0} aria-label={v.title}>
      <table>
        <caption>{v.title}</caption>
        <thead>
          <tr>
            <th scope="col">{v.column.version}</th>
            <th scope="col">{v.column.status}</th>
            <th scope="col">{v.column.created}</th>
            <th scope="col">{v.column.actions}</th>
          </tr>
        </thead>
        <tbody>
          {versions.map((version) => (
            <tr key={version.id}>
              <th scope="row">{fmt(v.versionLabel, { version: version.version })}</th>
              <td>
                <span className={version.status === "active" ? "badge badge--active" : "badge"}>
                  {v.status[version.status]}
                </span>
              </td>
              <td>{formatDateTime(version.created_at)}</td>
              <td>
                {version.status === "active" ? (
                  <span className="muted">–</span>
                ) : (
                  <button
                    type="button"
                    className="btn btn--secondary"
                    aria-label={fmt(v.activateLabel, { version: version.version })}
                    onClick={() => onActivate(version)}
                  >
                    {version.status === "superseded" ? v.reactivate : v.activate}
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
