import { useId, useState } from "react";
import type { FormEvent } from "react";
import { ApiError, api } from "../../api/client";
import type { ProviderConfig, ProviderConfigCreateRequest } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { describeError, errorReason } from "../shared/errors";
import { providerName, providerStatusLabel } from "../shared/providers";
import { useAuthGuard } from "../shared/useLoad";

export type RealProvider = "openai" | "anthropic" | "gemini";

const ADAPTER: Record<RealProvider, ProviderConfigCreateRequest["adapter_type"]> = {
  openai: "openai_compatible_external",
  anthropic: "anthropic",
  gemini: "google_gemini",
};

const SECRET_MIN = 8;
const SECRET_MAX = 4096;
const MODEL_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;
/** Name of the server setting that releases real providers (shown as text, not read). */
export const REAL_PROVIDERS_SETTING = "GATEWAY_ALLOW_REAL_PROVIDERS=true";

/**
 * One real provider: enable toggle, model id, write-only key. The key field is never
 * pre-filled and is cleared after every save attempt; the server never returns the key.
 */
export function ProviderCard({
  name,
  config,
  onSaved,
}: {
  name: RealProvider;
  config: ProviderConfig | undefined;
  onSaved: () => void;
}) {
  const guard = useAuthGuard();
  const ids = useId();
  const [enabled, setEnabled] = useState(config?.status === "approved");
  const [model, setModel] = useState(config?.model ?? "");
  const [secret, setSecret] = useState("");
  const [modelError, setModelError] = useState<string | null>(null);
  const [secretError, setSecretError] = useState<string | null>(null);
  const [failure, setFailure] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const display = providerName(name);
  const k = de.providers.key;
  const secretSet = config?.secret_set === true;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving) {
      return;
    }
    setNotice(null);
    setFailure(null);
    const trimmedModel = model.trim();
    let invalid = false;
    if (trimmedModel !== "" && !MODEL_PATTERN.test(trimmedModel)) {
      setModelError(de.providers.model.invalid);
      invalid = true;
    } else {
      setModelError(null);
    }
    if (secret !== "" && (secret.length < SECRET_MIN || secret.length > SECRET_MAX)) {
      setSecretError(fmt(k.errorLength, { min: SECRET_MIN, max: SECRET_MAX }));
      invalid = true;
    } else if (secret === "" && enabled && !secretSet) {
      setSecretError(k.errorEmpty);
      invalid = true;
    } else {
      setSecretError(null);
    }
    if (invalid) {
      return;
    }
    const body: ProviderConfigCreateRequest = {
      name,
      adapter_type: config?.adapter_type ?? ADAPTER[name],
      endpoint_ref: config?.endpoint_ref ?? name,
      region_claim: config?.region_claim ?? "US",
      enabled,
      ...(trimmedModel !== "" ? { model: trimmedModel } : {}),
      ...(secret !== "" ? { secret } : {}),
    };
    setSaving(true);
    try {
      await api<ProviderConfig>("POST", "/api/v1/provider-configs", body);
      setNotice(secret !== "" ? k.saved : de.common.notice.saved);
      onSaved();
    } catch (error) {
      if (!guard(error)) {
        setFailure(error);
      }
    } finally {
      // The key never stays in the form, whatever the outcome.
      setSecret("");
      setSaving(false);
    }
  }

  const conflict = failure instanceof ApiError && failure.status === 409;
  const disabledByServer = errorReason(failure) === "REAL_PROVIDERS_DISABLED";
  const failureText = failure === null ? null : describeError(failure);

  return (
    <form className="card stack provider-card" onSubmit={(event) => void submit(event)} noValidate>
      <div className="cluster">
        <h3>{display}</h3>
        <span className={config?.status === "approved" ? "badge badge--active" : "badge"}>
          {providerStatusLabel(config?.status ?? "pending_review")}
        </span>
      </div>
      <p>{de.providers.external.syntheticOnly}</p>
      <p className="field__hint">{de.providers.external.transmitted}</p>

      <label className="choice">
        <input
          type="checkbox"
          checked={enabled}
          onChange={(event) => setEnabled(event.target.checked)}
        />
        {fmt(de.providers.enabledLabel, { provider: display })}
      </label>

      <div className="field">
        <label htmlFor={`${ids}-model`}>{de.providers.model.label}</label>
        <p className="field__hint" id={`${ids}-model-hint`}>
          {de.providers.model.hint}{" "}
          {fmt(de.providers.model.envHint, { setting: `GATEWAY_${name.toUpperCase()}_MODEL` })}
        </p>
        <input
          id={`${ids}-model`}
          type="text"
          className="input--mono"
          autoComplete="off"
          spellCheck={false}
          value={model}
          aria-invalid={modelError !== null}
          aria-describedby={`${ids}-model-hint${modelError !== null ? ` ${ids}-model-error` : ""}`}
          onChange={(event) => setModel(event.target.value)}
        />
        {modelError !== null && (
          <p className="field__error" id={`${ids}-model-error`}>
            {modelError}
          </p>
        )}
      </div>

      <div className="field">
        <label htmlFor={`${ids}-secret`}>{fmt(k.label, { provider: display })}</label>
        <p className="field__hint" id={`${ids}-secret-hint`}>
          {secretSet ? de.providers.key.statusSet : de.providers.key.statusNotSet}
          {". "}
          {k.hint}
        </p>
        <input
          id={`${ids}-secret`}
          name={`provider-key-${name}`}
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={secret}
          aria-invalid={secretError !== null}
          aria-describedby={`${ids}-secret-hint${secretError !== null ? ` ${ids}-secret-error` : ""}`}
          onChange={(event) => setSecret(event.target.value)}
        />
        {secretError !== null && (
          <p className="field__error" id={`${ids}-secret-error`}>
            {secretError}
          </p>
        )}
        <p className="field__hint">{secretSet ? k.replaceHint : k.writeOnly}</p>
        <p className="field__hint">{k.memoryOnly}</p>
      </div>

      {failureText !== null && (
        <div className="banner banner--danger" role="alert">
          <p className="banner__title">
            {conflict ? de.providers.errors.conflictTitle : failureText.title}
          </p>
          <p>{conflict ? de.providers.errors.conflictBody : failureText.body}</p>
          {disabledByServer && (
            <p>
              {fmt(de.providers.enablement.setting, { setting: REAL_PROVIDERS_SETTING })}
              {". "}
              {de.providers.enablement.notEnabled}
            </p>
          )}
          {!conflict && <p>{failureText.action}</p>}
          {failureText.requestId !== null && (
            <p className="mono muted">{fmt(de.errors.reference, { request_id: failureText.requestId })}</p>
          )}
        </div>
      )}
      {notice !== null && (
        <p role="status" className="status-line">
          {notice}
        </p>
      )}

      <div className="actions">
        <button type="submit" className="btn btn--primary" aria-busy={saving}>
          {saving ? k.saveLoading : k.save}
        </button>
      </div>
    </form>
  );
}
