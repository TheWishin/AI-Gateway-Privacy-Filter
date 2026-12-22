import "./keys.css";
import { useState } from "react";
import { api } from "../../api/client";
import type {
  ApiKey,
  ApiKeyCreated,
  ApiKeyList,
  ServiceAccount,
  ServiceAccountList,
} from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { describeError } from "../shared/errors";
import { EmptyState, ErrorState, LoadingState } from "../shared/feedback";
import { InfoBar } from "../shared/InfoBar";
import { useAuthGuard, useLoad } from "../shared/useLoad";
import { AccountKeys } from "./AccountKeys";
import { RevealDialog } from "./RevealDialog";

interface Loaded {
  account: ServiceAccount;
  keys: ApiKey[];
}

/** API keys: service accounts, key metadata, one-time display, confirmed revocation. */
export default function KeysPage() {
  const guard = useAuthGuard();
  const { state, reload } = useLoad<Loaded[]>(async () => {
    const { data: accounts } = await api<ServiceAccountList>("GET", "/api/v1/service-accounts?limit=100");
    return Promise.all(
      accounts.data.map(async (account) => {
        const { data } = await api<ApiKeyList>(
          "GET",
          `/api/v1/service-accounts/${encodeURIComponent(account.id)}/keys?limit=100`,
        );
        return { account, keys: data.data };
      }),
    );
  });
  // The secret lives in this state only until the dialog is closed.
  const [revealed, setRevealed] = useState<ApiKeyCreated | null>(null);
  const [revoking, setRevoking] = useState<ApiKey | null>(null);
  const [busy, setBusy] = useState(false);
  const [revokeError, setRevokeError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function revoke() {
    if (revoking === null || busy) {
      return;
    }
    setBusy(true);
    setRevokeError(null);
    try {
      await api<void>("DELETE", `/api/v1/keys/${encodeURIComponent(revoking.id)}`);
      setRevoking(null);
      setNotice(de.keys.revoke.done);
      reload();
    } catch (error) {
      if (!guard(error)) {
        const text = describeError(error);
        setRevokeError(`${text.title} ${text.action}`);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page keys">
      <p className="page-intro">{de.keys.intro}</p>
      <InfoBar
        role="note"
        label={de.keys.noteLabel}
        details={
          <>
            <p>{de.keys.storageNote}</p>
            <p>{de.keys.prefixHint}</p>
            <p>{de.keys.usageHint}</p>
            <p>{de.keys.serviceAccountHint}</p>
          </>
        }
      >
        {de.keys.warning}
      </InfoBar>

      {notice !== null && (
        <InfoBar severity="success" role="status">
          {notice}
        </InfoBar>
      )}

      {state.status === "loading" && <LoadingState text={de.keys.loading} />}
      {state.status === "error" && (
        <ErrorState error={state.error} intro={de.keys.loadFailed} onRetry={reload} />
      )}
      {state.status === "ready" && state.data.length === 0 && (
        <EmptyState title={de.keys.emptyTitle} body={de.keys.emptyServiceAccounts} />
      )}
      {state.status === "ready" && state.data.length > 0 && (
        <div className="stack">
          {state.data.map(({ account, keys }) => (
            <AccountKeys
              key={account.id}
              account={account}
              keys={keys}
              toolbarAction={state.data.length === 1}
              onCreated={(created) => {
                setNotice(null);
                setRevealed(created);
                reload();
              }}
              onRevoke={(key) => {
                setNotice(null);
                setRevokeError(null);
                setRevoking(key);
              }}
            />
          ))}
        </div>
      )}

      {revealed !== null && (
        <RevealDialog key={revealed.id} created={revealed} onClose={() => setRevealed(null)} />
      )}
      {revoking !== null && (
        <ConfirmDialog
          danger
          title={fmt(de.keys.revoke.title, { prefix: revoking.prefix })}
          body={de.keys.revoke.body}
          confirmLabel={busy ? de.keys.revoke.loading : de.keys.revoke.confirm}
          cancelLabel={de.common.button.cancel}
          busy={busy}
          error={
            revokeError !== null && (
              <p className="field__error" role="alert">
                {revokeError}
              </p>
            )
          }
          onConfirm={() => void revoke()}
          onCancel={() => setRevoking(null)}
        />
      )}
    </div>
  );
}
