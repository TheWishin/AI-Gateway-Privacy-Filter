import type { ReactNode } from "react";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { describeError } from "./errors";

/** Loading state: spinner plus words, announced politely. */
export function LoadingState({ text }: { text: string }) {
  return (
    <p className="status-line" role="status">
      <span className="spinner" aria-hidden="true" />
      {text}
    </p>
  );
}

/** Error state with the next step: catalogue text, reference and retry. */
export function ErrorState({
  error,
  intro,
  onRetry,
}: {
  error: unknown;
  intro?: string;
  onRetry?: () => void;
}) {
  const text = describeError(error);
  return (
    <div className="banner banner--danger" role="alert">
      <p className="banner__title">{text.title}</p>
      {intro !== undefined && <p>{intro}</p>}
      <p>{text.body}</p>
      <p>{text.action}</p>
      {text.requestId !== null && (
        <p className="muted">
          <span className="mono">{fmt(de.errors.reference, { request_id: text.requestId })}</span>
        </p>
      )}
      {onRetry !== undefined && (
        <div className="actions">
          <button type="button" className="btn btn--secondary" onClick={onRetry}>
            {de.common.button.retry}
          </button>
        </div>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  body,
  children,
}: {
  title: string;
  body: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <h2>{title}</h2>
      <p>{body}</p>
      {children}
    </div>
  );
}
