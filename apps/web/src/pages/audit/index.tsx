import "./audit.css";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import type { AuditEvent, AuditEventList } from "../../api/types";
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

type Filter = "" | (typeof DECISIONS)[number];

interface Page {
  events: AuditEvent[];
  next: string | null;
}

/** Audit log: metadata only, newest first, cursor pagination, filter by decision. */
export default function AuditPage() {
  const guard = useAuthGuard();
  const [filter, setFilter] = useState<Filter>("");
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [more, setMore] = useState(false);
  const [tick, setTick] = useState(0);
  // Bumped on every filter change or reload; a stale loadMore result is ignored.
  const generation = useRef(0);

  const fetchPage = useCallback(
    async (cursor: string | null): Promise<Page> => {
      const query = new URLSearchParams({ limit: String(PAGE_SIZE), stream: "request" });
      if (filter !== "") {
        query.set("decision", filter);
      }
      if (cursor !== null) {
        query.set("cursor", cursor);
      }
      const { data } = await api<AuditEventList>("GET", `/api/v1/audit/events?${query.toString()}`);
      return { events: data.data, next: data.next_cursor };
    },
    [filter],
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
  return (
    <div className="page audit">
      <header className="page-header">
        <h1>{de.audit.title}</h1>
        <p className="lead">{de.audit.intro}</p>
        <p className="muted">{de.audit.metadataOnly}</p>
      </header>

      <div className="field audit__filter">
        <label htmlFor="audit-decision">{de.audit.filter.decision}</label>
        <select
          id="audit-decision"
          className="select"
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

      {loading && <LoadingState text={de.audit.loading} />}
      {!loading && error !== null && page === null && (
        <ErrorState
          error={error}
          intro={de.audit.loadFailed}
          onRetry={() => setTick((value) => value + 1)}
        />
      )}
      {!loading && page !== null && events.length === 0 && filter === "" && (
        <EmptyState title={de.audit.emptyTitle} body={de.audit.emptyBody}>
          <button type="button" className="btn btn--primary" onClick={() => navigate("/")}>
            {de.audit.emptyAction}
          </button>
        </EmptyState>
      )}
      {!loading && page !== null && events.length === 0 && filter !== "" && (
        <EmptyState title={de.states.emptyFilter.title} body={de.audit.emptyFilter}>
          <button type="button" className="btn btn--secondary" onClick={() => setFilter("")}>
            {de.common.button.resetFilters}
          </button>
        </EmptyState>
      )}
      {!loading && events.length > 0 && (
        <>
          <p className="field__hint">{fmt(de.audit.timezone, { timezone: localTimeZone() })}</p>
          <AuditTable events={events} />
          {error !== null && <ErrorState error={error} onRetry={() => void loadMore()} />}
          {page?.next != null ? (
            <div className="actions">
              <button
                type="button"
                className="btn btn--secondary"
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
