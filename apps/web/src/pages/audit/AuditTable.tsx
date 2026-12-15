import type { AuditEvent } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { DecisionBadge } from "../shared/DecisionBadge";
import { formatDateTime } from "../shared/format";

/** Status words of the API; an unmapped status falls back to a dash (closed enum, no content). */
function statusLabel(status: AuditEvent["status"]): string {
  return (status === undefined ? undefined : de.audit.status[status]) ?? "–";
}

/**
 * Audit rows: only allowlisted metadata columns. Nothing else of the event is read, so a
 * field that should not be there can never reach the screen.
 */
export function AuditTable({ events }: { events: AuditEvent[] }) {
  return (
    <div className="table-wrap" role="region" tabIndex={0} aria-label={de.audit.tableCaption}>
      <table>
        <caption>{de.audit.tableCaption}</caption>
        <thead>
          <tr>
            <th scope="col">{de.audit.column.time}</th>
            <th scope="col">{de.audit.column.decision}</th>
            <th scope="col">{de.audit.column.route}</th>
            <th scope="col">{de.audit.column.policyVersion}</th>
            <th scope="col">{de.audit.column.requestId}</th>
            <th scope="col">{de.audit.column.status}</th>
          </tr>
        </thead>
        <tbody>
          {events.map((event) => (
            <tr key={event.id}>
              <td>{formatDateTime(event.occurred_at)}</td>
              <td>
                {event.decision !== undefined ? (
                  <DecisionBadge decision={event.decision} />
                ) : event.status === "failed" ? (
                  <span className="badge badge--error">{de.decisions.error}</span>
                ) : (
                  <span className="muted">–</span>
                )}
              </td>
              <td className="mono">{event.route ?? "–"}</td>
              <td>
                {event.policy_version === undefined
                  ? "–"
                  : fmt(de.audit.versionValue, { version: event.policy_version })}
              </td>
              <td className="mono">{event.request_id}</td>
              <td>
                {statusLabel(event.status)}
                {event.provider_dispatched !== undefined && (
                  <span className="field__hint">
                    {event.provider_dispatched ? de.audit.dispatched : de.audit.notTransmitted}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
