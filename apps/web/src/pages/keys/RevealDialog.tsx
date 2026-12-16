import { useId, useState } from "react";
import type { ApiKeyCreated } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { Dialog } from "../shared/ConfirmDialog";
import { formatDate } from "../shared/format";

/**
 * One-time display of a new key. The secret exists only as a prop of this dialog (and the
 * parent state that holds it until `onClose`); it is never written to storage or the list.
 */
export function RevealDialog({
  created,
  onClose,
}: {
  created: ApiKeyCreated;
  onClose: () => void;
}) {
  const [confirmed, setConfirmed] = useState(false);
  const [needConfirm, setNeedConfirm] = useState(false);
  const [copy, setCopy] = useState<"idle" | "done" | "failed">("idle");
  const ids = useId();
  const r = de.keys.reveal;

  function tryClose() {
    if (!confirmed) {
      setNeedConfirm(true);
      return;
    }
    onClose();
  }

  async function copySecret() {
    try {
      await navigator.clipboard.writeText(created.secret);
      setCopy("done");
    } catch {
      setCopy("failed");
    }
  }

  return (
    <Dialog
      title={r.title}
      onCancel={tryClose}
      describedBy={`${ids}-once`}
      footer={
        <button type="button" className="btn btn--primary" onClick={tryClose}>
          {r.close}
        </button>
      }
    >
      <div className="stack">
        <p id={`${ids}-once`}>
          <strong>{r.lead}</strong> {r.body}
        </p>
        <div className="field">
          <label htmlFor={`${ids}-secret`}>{r.keyLabel}</label>
          {/* Read-only, monospace and wrapping: the whole key stays visible. Never translated (LP-11). */}
          <textarea
            id={`${ids}-secret`}
            className="input--mono input--wrap notranslate"
            translate="no"
            rows={2}
            readOnly
            autoComplete="off"
            spellCheck={false}
            value={created.secret}
            onFocus={(event) => event.currentTarget.select()}
          />
          <p className="field__hint">
            {r.prefixLabel}: <span className="mono">{created.prefix}</span>. {fmt(r.validUntil, { date: formatDate(created.expires_at) })}
          </p>
        </div>
        <div className="cluster">
          <button type="button" className="btn" onClick={() => void copySecret()}>
            {r.copy}
          </button>
          <p role="status" className="field__hint">
            {copy === "done" && `${r.copied} ${r.clipboardHint}`}
            {copy === "failed" && de.common.notice.copyFailed}
          </p>
        </div>
        <p className="field__hint">{r.lost}</p>
        <label className="choice">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => {
              setConfirmed(event.target.checked);
              if (event.target.checked) {
                setNeedConfirm(false);
              }
            }}
          />
          {r.confirm}
        </label>
        {needConfirm && (
          <p className="field__error" role="alert">
            {r.confirmRequired}
          </p>
        )}
      </div>
    </Dialog>
  );
}
