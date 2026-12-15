import "./policy.css";
import { useState } from "react";
import { ApiError, api } from "../../api/client";
import type { Policy, PolicyActivation, PolicyList } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { describeError, errorReason } from "../shared/errors";
import { ErrorState, LoadingState } from "../shared/feedback";
import { InfoBar } from "../shared/InfoBar";
import { formatDateTime } from "../shared/format";
import { useAuthGuard, useLoad } from "../shared/useLoad";
import { PolicyEditor } from "./PolicyEditor";
import { VersionList } from "./VersionList";

interface Target {
  id: string;
  version: number;
  /** ETag captured when the confirm dialog was opened (If-Match for the activation). */
  etag: string | null;
}

/** Read the strong ETag of a policy version (required as If-Match when activating). */
async function readEtag(id: string): Promise<string | null> {
  const { headers } = await api<Policy>("GET", `/api/v1/policies/${encodeURIComponent(id)}`);
  return headers.get("etag");
}

/** Policy: active version, editor for a new version, version list, confirmed activation. */
export default function PolicyPage() {
  const guard = useAuthGuard();
  const { state, reload } = useLoad(async () => {
    const { data: list } = await api<PolicyList>("GET", "/api/v1/policies?limit=100");
    const activeSummary = list.data.find((item) => item.status === "active");
    let active: Policy | null = null;
    if (activeSummary !== undefined) {
      active = (await api<Policy>("GET", `/api/v1/policies/${encodeURIComponent(activeSummary.id)}`))
        .data;
    }
    return { versions: list.data, active };
  });
  const [target, setTarget] = useState<Target | null>(null);
  const [activating, setActivating] = useState(false);
  const [activateError, setActivateError] = useState<string | null>(null);
  const [activated, setActivated] = useState<number | null>(null);
  const p = de.policy;

  /** Open the confirm dialog with the ETag read now, so a later change yields 412. */
  async function openTarget(id: string, version: number) {
    setActivateError(null);
    setActivated(null);
    let etag: string | null = null;
    try {
      etag = await readEtag(id);
    } catch (error) {
      if (guard(error)) {
        return;
      }
    }
    setTarget({ id, version, etag });
  }

  async function activate() {
    if (target === null || activating) {
      return;
    }
    setActivating(true);
    setActivateError(null);
    try {
      const etag = target.etag;
      if (etag === null) {
        throw new ApiError(0, "UNEXPECTED_RESPONSE", null, null, null);
      }
      await api<PolicyActivation>("POST", `/api/v1/policies/${encodeURIComponent(target.id)}/activate`, undefined, {
        headers: { "If-Match": etag },
      });
      setActivated(target.version);
      setTarget(null);
      reload();
    } catch (error) {
      if (guard(error)) {
        return;
      }
      if (errorReason(error) === "FOUR_EYES_REQUIRED") {
        setActivateError(fmt(p.errors.fourEyes, { version: target.version }));
      } else if (error instanceof ApiError && (error.status === 403 || error.status === 404)) {
        const text = describeError(error);
        setActivateError(`${text.title} ${text.action}`);
      } else {
        setActivateError(fmt(p.errors.activateFailed, { version: target.version }));
      }
    } finally {
      setActivating(false);
    }
  }

  return (
    <div className="page policy">
      <p className="page-intro">{p.intro}</p>
      <InfoBar severity="warning">{p.demoNote}</InfoBar>

      {state.status === "loading" && <LoadingState text={p.loading} />}
      {state.status === "error" && (
        <ErrorState error={state.error} intro={p.loadFailed} onRetry={reload} />
      )}
      {state.status === "ready" && (
        <>
          {activated !== null && (
            <InfoBar severity="success" role="status">
              {fmt(p.versions.activated, { version: activated })}
            </InfoBar>
          )}
          {state.data.active === null ? (
            <InfoBar severity="danger" role="alert">
              {p.noActive}
            </InfoBar>
          ) : (
            <>
              <section className="section" aria-labelledby="policy-active">
                <h2 id="policy-active">{fmt(p.activeVersion, { version: state.data.active.version })}</h2>
                <p className="section-hint section-hint--top">
                  {state.data.active.activated_at != null &&
                    `${fmt(p.activeSince, { datetime: formatDateTime(state.data.active.activated_at) })}. `}
                  {`${fmt(p.draft.basedOn, { version: state.data.active.version })}.`}
                </p>
              </section>
              <PolicyEditor
                key={state.data.active.id}
                active={state.data.active}
                onSaved={reload}
                onActivate={(next) => void openTarget(next.id, next.version)}
              />
            </>
          )}
          <section className="section" aria-labelledby="policy-versions">
            <h2 id="policy-versions">{p.versions.title}</h2>
            <VersionList
              versions={state.data.versions}
              onActivate={(version) => void openTarget(version.id, version.version)}
            />
          </section>
        </>
      )}

      {target !== null && state.status === "ready" && (
        <ConfirmDialog
          title={fmt(p.versions.activateTitle, { version: target.version })}
          body={fmt(p.versions.activateBody, {
            version: target.version,
            active_version: state.data.active?.version ?? "–",
          })}
          confirmLabel={activating ? p.versions.activateLoading : p.versions.activate}
          cancelLabel={de.common.button.cancel}
          busy={activating}
          error={
            activateError !== null && (
              <p className="field__error" role="alert">
                {activateError}
              </p>
            )
          }
          onConfirm={() => void activate()}
          onCancel={() => setTarget(null)}
        />
      )}
    </div>
  );
}
