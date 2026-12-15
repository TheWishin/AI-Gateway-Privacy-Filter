import { useId, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../../api/client";
import type { ApiKey, ApiKeyCreated, ServiceAccount } from "../../api/types";
import { ToolbarActions } from "../../components/Toolbar";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { describeError } from "../shared/errors";
import { formatDate } from "../shared/format";
import { useAuthGuard } from "../shared/useLoad";

export const EXPIRY_MIN = 1;
export const EXPIRY_MAX = 365;
const DEFAULT_EXPIRY = "90";

export type KeyStatus = "active" | "expired" | "revoked";

export function keyStatus(key: ApiKey, now: number = Date.now()): KeyStatus {
  if (key.revoked_at !== null) {
    return "revoked";
  }
  return new Date(key.expires_at).getTime() <= now ? "expired" : "active";
}

/** A whole number from 1 to 365, or null. */
export function parseExpiry(raw: string): number | null {
  if (!/^\d{1,3}$/.test(raw.trim())) {
    return null;
  }
  const days = Number.parseInt(raw.trim(), 10);
  return days >= EXPIRY_MIN && days <= EXPIRY_MAX ? days : null;
}

/**
 * One service account: validity setting, key table (metadata only) and the create action.
 * With `toolbarAction` the create button sits in the window toolbar (one account only).
 */
export function AccountKeys({
  account,
  keys,
  toolbarAction,
  onCreated,
  onRevoke,
}: {
  account: ServiceAccount;
  keys: ApiKey[];
  toolbarAction: boolean;
  onCreated: (created: ApiKeyCreated) => void;
  onRevoke: (key: ApiKey) => void;
}) {
  const guard = useAuthGuard();
  const ids = useId();
  const [days, setDays] = useState(DEFAULT_EXPIRY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const c = de.keys.create;

  async function create(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    const value = parseExpiry(days);
    if (value === null) {
      setError(fmt(c.expiresInvalid, { min: EXPIRY_MIN, max: EXPIRY_MAX }));
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const { data } = await api<ApiKeyCreated>(
        "POST",
        `/api/v1/service-accounts/${encodeURIComponent(account.id)}/keys`,
        { expires_in_days: value },
      );
      onCreated(data);
    } catch (caught) {
      if (!guard(caught)) {
        const text = describeError(caught);
        setError(`${text.title} ${text.action}`);
      }
    } finally {
      setBusy(false);
    }
  }

  const createButton = (
    <button type="submit" form={`${ids}-form`} className="btn btn--primary" aria-busy={busy}>
      {busy ? c.loading : c.button}
    </button>
  );

  return (
    <section className="section" aria-labelledby={`${ids}-title`}>
      <h2 id={`${ids}-title`}>{fmt(de.keys.serviceAccount, { name: account.name })}</h2>

      <form id={`${ids}-form`} className="group" onSubmit={(event) => void create(event)} noValidate>
        <div className="group__row">
          <div className="group__label">
            <label htmlFor={`${ids}-days`}>{c.expiresLabel}</label>
            <p className="field__hint" id={`${ids}-days-hint`}>
              {fmt(c.expiresHint, { min: EXPIRY_MIN, max: EXPIRY_MAX })}
            </p>
          </div>
          <div className="group__control">
            <input
              id={`${ids}-days`}
              type="text"
              inputMode="numeric"
              autoComplete="off"
              className="keys__days"
              value={days}
              aria-invalid={error !== null}
              aria-describedby={`${ids}-days-hint${error !== null ? ` ${ids}-days-error` : ""}`}
              onChange={(event) => setDays(event.target.value)}
            />
            {!toolbarAction && createButton}
          </div>
        </div>
        {error !== null && (
          <div className="group__row">
            <p className="field__error" id={`${ids}-days-error`} role="alert">
              {error}
            </p>
          </div>
        )}
      </form>
      {toolbarAction && <ToolbarActions>{createButton}</ToolbarActions>}

      {keys.length === 0 ? (
        <p className="muted">{de.keys.emptyBody}</p>
      ) : (
        <div className="table-wrap" role="region" tabIndex={0} aria-label={de.keys.title}>
          <table>
            <caption>{de.keys.title}</caption>
            <thead>
              <tr>
                <th scope="col">{de.keys.column.prefix}</th>
                <th scope="col">{de.keys.column.created}</th>
                <th scope="col">{de.keys.column.expires}</th>
                <th scope="col">{de.keys.column.status}</th>
                <th scope="col">{de.keys.column.actions}</th>
              </tr>
            </thead>
            <tbody>
              {keys.map((key) => {
                const status = keyStatus(key);
                return (
                  <tr key={key.id}>
                    <th scope="row" className="mono">
                      {key.prefix}
                    </th>
                    <td>{formatDate(key.created_at)}</td>
                    <td>{formatDate(key.expires_at)}</td>
                    <td>
                      <span className={status === "active" ? "badge badge--active" : "badge"}>
                        {de.keys.status[status]}
                      </span>
                      {status === "revoked" && (
                        <span className="field__hint">
                          {fmt(de.keys.revokedAt, { date: formatDate(key.revoked_at) })}
                        </span>
                      )}
                    </td>
                    <td>
                      {status === "revoked" ? (
                        <span className="muted">{de.keys.revoke.noAction}</span>
                      ) : (
                        <button
                          type="button"
                          className="btn btn--destructive"
                          aria-label={fmt(de.keys.revoke.buttonLabel, { prefix: key.prefix })}
                          onClick={() => onRevoke(key)}
                        >
                          {de.keys.revoke.button}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
