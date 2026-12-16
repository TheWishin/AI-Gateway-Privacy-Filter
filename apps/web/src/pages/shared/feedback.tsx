import type { ReactNode } from "react";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { describeError } from "./errors";
import { InfoBar } from "./InfoBar";

/** Loading state: spinner plus words, announced politely. */
export function LoadingState({ text }: { text: string }) {
  return (
    <p className="status-line" role="status">
      <span className="spinner" aria-hidden="true" />
      {text}
    </p>
  );
}

/**
 * Error state as an info bar: title and what failed, retry at the end; catalogue text,
 * next step and reference behind «Details anzeigen».
 */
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
    <InfoBar
      severity="danger"
      role="alert"
      title={text.title}
      action={
        onRetry !== undefined ? (
          <button type="button" className="btn" onClick={onRetry}>
            {de.common.button.retry}
          </button>
        ) : undefined
      }
      details={
        <>
          <p>{text.body}</p>
          <p>{text.action}</p>
          {text.requestId !== null && (
            <p className="mono">{fmt(de.errors.reference, { request_id: text.requestId })}</p>
          )}
        </>
      }
    >
      {intro}
    </InfoBar>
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
