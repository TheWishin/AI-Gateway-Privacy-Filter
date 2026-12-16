import type { AuditEvent } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { DecisionBadge } from "../shared/DecisionBadge";
import { formatDateTime } from "../shared/format";

/** Status words of the API; an unmapped status falls back to a dash (closed enum, no content). */
function statusLabel(status: AuditEvent["status"]): string {
  return (status == null ? undefined : de.audit.status[status]) ?? "–";
}

const EVENT_LABELS: Readonly<Record<string, string | undefined>> = de.audit.eventType;

/**
 * German name of an admin event type. The catalogue is open (gateway-d1.yaml): a type without a
 * label shows its technical name, which the API limits to a dotted pattern without content.
 */
export function eventLabel(eventType: string): string {
  return EVENT_LABELS[eventType] ?? eventType;
}

/** Reason of a session or login event (closed list); an unknown value shows nothing. */
function reasonLabel(reason: AuditEvent["reason"]): string | null {
  return (reason == null ? undefined : de.audit.reason[reason]) ?? null;
}

/** Admin stream: time, event with its reason, reference. Nothing else of the event is read. */
function AdminTable({ events }: { events: AuditEvent[] }) {
  return (
    <div className="table-wrap" role="region" tabIndex={0} aria-label={de.audit.adminTableCaption}>
      <table>
        <caption>{de.audit.adminTableCaption}</caption>
        <thead>
          <tr>
            <th scope="col">{de.audit.adminColumn.time}</th>
            <th scope="col">{de.audit.adminColumn.event}</th>
            <th scope="col">{de.audit.adminColumn.requestId}</th>
          </tr>
        </thead>
        <tbody>
          {events.map((event) => {
            const reason = reasonLabel(event.reason);
            return (
              <tr key={event.id}>
                <td>{formatDateTime(event.occurred_at)}</td>
                <td>
                  {eventLabel(event.event_type)}
                  {reason !== null && <span className="field__hint">{reason}</span>}
                </td>
                <td className="mono">{event.request_id}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Audit rows: only allowlisted metadata columns. Nothing else of the event is read, so a
 * field that should not be there can never reach the screen.
 *
 * The API leaves out fields without a value (gateway-d1.yaml: optional, never `null`). The
 * checks use `== null` so that a `null` from an older gateway shows the same as a missing
 * field. The contract types stay unchanged, and the API tests pin the shape on the server.
 */
export function AuditTable({
  events,
  stream = "request",
}: {
  events: AuditEvent[];
  stream?: AuditEvent["stream"];
}) {
  if (stream === "admin") {
    return <AdminTable events={events} />;
  }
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
                {event.decision != null ? (
                  <DecisionBadge decision={event.decision} />
                ) : event.status === "failed" ? (
                  <span className="badge badge--error">{de.decisions.error}</span>
                ) : (
                  <span className="muted">–</span>
                )}
              </td>
              <td className="mono">{event.route ?? "–"}</td>
              <td>
                {event.policy_version == null
                  ? "–"
                  : fmt(de.audit.versionValue, { version: event.policy_version })}
              </td>
              <td className="mono">{event.request_id}</td>
              <td>
                {statusLabel(event.status)}
                {event.provider_dispatched != null && (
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
