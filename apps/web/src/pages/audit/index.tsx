import "./audit.css";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import type { AuditEvent, AuditEventList } from "../../api/types";
import { ToolbarActions } from "../../components/Toolbar";
import { navigate } from "../../router";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { decisionStatus } from "../shared/DecisionBadge";
import { EmptyState, ErrorState, LoadingState } from "../shared/feedback";
import { localTimeZone } from "../shared/format";
import { useAuthGuard } from "../shared/useLoad";
import { AuditTable } from "./AuditTable";

const PAGE_SIZE = 50;
const DECISIONS = ["block", "redact", "pseudonymize", "allow"] as const;
const STREAMS = ["request", "admin"] as const;
/** Admin event types with a German label; the filter offers these (open catalogue). */
const ADMIN_EVENT_TYPES = Object.keys(de.audit.eventType) as Array<
  keyof typeof de.audit.eventType
>;

type Filter = "" | (typeof DECISIONS)[number];
type Stream = (typeof STREAMS)[number];
type EventFilter = "" | (typeof ADMIN_EVENT_TYPES)[number];

interface Page {
  events: AuditEvent[];
  next: string | null;
}

/**
 * Audit log: metadata only, newest first, cursor pagination. Requests filter by decision; the
 * admin stream (login, logout, changes, reads of the log) filters by event type.
 */
export default function AuditPage() {
  const guard = useAuthGuard();
  const [stream, setStream] = useState<Stream>("request");
  const [filter, setFilter] = useState<Filter>("");
  const [eventFilter, setEventFilter] = useState<EventFilter>("");
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [more, setMore] = useState(false);
  const [tick, setTick] = useState(0);
  // Bumped on every filter change or reload; a stale loadMore result is ignored.
  const generation = useRef(0);

  const fetchPage = useCallback(
    async (cursor: string | null): Promise<Page> => {
      const query = new URLSearchParams({ limit: String(PAGE_SIZE), stream });
      if (stream === "request" && filter !== "") {
        query.set("decision", filter);
      }
      if (stream === "admin" && eventFilter !== "") {
        query.set("event_type", eventFilter);
      }
      if (cursor !== null) {
        query.set("cursor", cursor);
      }
      const { data } = await api<AuditEventList>("GET", `/api/v1/audit/events?${query.toString()}`);
      return { events: data.data, next: data.next_cursor };
    },
    [stream, filter, eventFilter],
  );

  useEffect(() => {
    let cancelled = false;
    generation.current += 1;
    setMore(false);
    setLoading(true);
    setError(null);
    fetchPage(null)
      .then((first) => {
        if (!cancelled) {
          setPage(first);
          setLoading(false);
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          guard(caught);
          setError(caught);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [fetchPage, guard, tick]);

  async function loadMore() {
    if (page === null || page.next === null || more) {
      return;
    }
    setMore(true);
    const started = generation.current;
    try {
      const next = await fetchPage(page.next);
      if (started !== generation.current) {
        return;
      }
      setPage({ events: [...page.events, ...next.events], next: next.next });
      setError(null);
    } catch (caught) {
      if (started === generation.current && !guard(caught)) {
        setError(caught);
      }
    } finally {
      if (started === generation.current) {
        setMore(false);
      }
    }
  }

  const events = page?.events ?? [];
  const filtered = stream === "request" ? filter !== "" : eventFilter !== "";
  // The server scans the log in parts: a page without rows can still have a next cursor, and
  // older entries may match. Only a page without rows and without a cursor is really empty.
  const empty = page !== null && events.length === 0 && page.next === null;
  const keepSearching = page !== null && events.length === 0 && page.next !== null;
  function changeStream(next: Stream) {
    // Drop the rows of the other stream at once, so that they never show in the new layout.
    setPage(null);
    setLoading(true);
    setFilter("");
    setEventFilter("");
    setStream(next);
  }
  return (
    <div className="page audit">
      <p className="page-intro">{de.audit.metadataOnly}</p>

      <ToolbarActions>
        <div className="toolbar-field">
          <label htmlFor="audit-stream">{de.audit.filter.stream}</label>
          <select
            id="audit-stream"
            value={stream}
            onChange={(event) => changeStream(event.target.value as Stream)}
          >
            {STREAMS.map((key) => (
              <option key={key} value={key}>
                {de.audit.streams[key]}
              </option>
            ))}
          </select>
        </div>
        {stream === "request" ? (
          <div className="toolbar-field">
            <label htmlFor="audit-decision">{de.audit.filter.decision}</label>
            <select
              id="audit-decision"
              value={filter}
              onChange={(event) => setFilter(event.target.value as Filter)}
            >
              <option value="">{de.audit.filter.allDecisions}</option>
              {DECISIONS.map((key) => (
                <option key={key} value={key}>
                  {decisionStatus(key)}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <div className="toolbar-field">
            <label htmlFor="audit-event">{de.audit.filter.event}</label>
            <select
              id="audit-event"
              value={eventFilter}
              onChange={(event) => setEventFilter(event.target.value as EventFilter)}
            >
              <option value="">{de.audit.filter.allEvents}</option>
              {ADMIN_EVENT_TYPES.map((key) => (
                <option key={key} value={key}>
                  {de.audit.eventType[key]}
                </option>
              ))}
            </select>
          </div>
        )}
      </ToolbarActions>

      {loading && <LoadingState text={de.audit.loading} />}
      {!loading && error !== null && page === null && (
        <ErrorState
          error={error}
          intro={de.audit.loadFailed}
          onRetry={() => setTick((value) => value + 1)}
        />
      )}
      {!loading && empty && !filtered && stream === "request" && (
        <EmptyState title={de.audit.emptyTitle} body={de.audit.emptyBody}>
          <button type="button" className="btn btn--primary" onClick={() => navigate("/")}>
            {de.audit.emptyAction}
          </button>
        </EmptyState>
      )}
      {!loading && empty && !filtered && stream === "admin" && (
        <EmptyState title={de.audit.emptyTitle} body={de.audit.emptyAdminBody} />
      )}
      {!loading && empty && filtered && (
        <EmptyState
          title={de.states.emptyFilter.title}
          body={stream === "request" ? de.audit.emptyFilter : de.audit.emptyEventFilter}
        >
          <button
            type="button"
            className="btn"
            onClick={() => (stream === "request" ? setFilter("") : setEventFilter(""))}
          >
            {de.common.button.resetFilters}
          </button>
        </EmptyState>
      )}
      {!loading && keepSearching && (
        <EmptyState title={de.audit.searchMoreTitle} body={de.audit.searchMoreBody}>
          {error !== null && <ErrorState error={error} onRetry={() => void loadMore()} />}
          <div className="actions">
            <button
              type="button"
              className="btn btn--primary"
              aria-busy={more}
              onClick={() => void loadMore()}
            >
              {de.audit.searchMore}
            </button>
          </div>
        </EmptyState>
      )}
      {!loading && events.length > 0 && (
        <>
          <p className="field__hint">{fmt(de.audit.timezone, { timezone: localTimeZone() })}</p>
          <AuditTable events={events} stream={stream} />
          {error !== null && <ErrorState error={error} onRetry={() => void loadMore()} />}
          {page?.next != null ? (
            <div className="actions">
              <button
                type="button"
                className="btn"
                aria-busy={more}
                onClick={() => void loadMore()}
              >
                {fmt(de.audit.loadMore, { count: PAGE_SIZE })}
              </button>
            </div>
          ) : (
            <p className="muted">{de.audit.allLoaded}</p>
          )}
        </>
      )}
    </div>
  );
}
