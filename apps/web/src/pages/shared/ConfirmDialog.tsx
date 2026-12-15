import { useEffect, useId, useRef } from "react";
import type { ReactNode } from "react";

/**
 * Modal dialog on the native <dialog> element (focus trap, Escape and inert background come
 * from the browser). `onCancel` runs on Escape and on the cancel button. Rendering the
 * component opens the dialog; unmounting it closes it. `footer` holds the button row
 * (bottom right, primary button last).
 */
export function Dialog({
  title,
  onCancel,
  children,
  footer,
  describedBy,
}: {
  title: string;
  onCancel: () => void;
  children: ReactNode;
  footer?: ReactNode;
  describedBy?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (dialog === null) {
      return undefined;
    }
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else {
      dialog.setAttribute("open", "");
    }
    return () => {
      if (typeof dialog.close === "function") {
        dialog.close();
      } else {
        dialog.removeAttribute("open");
      }
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      aria-describedby={describedBy}
      onCancel={(event) => {
        event.preventDefault();
        onCancel();
      }}
    >
      <h2 className="dialog__title" id={titleId}>
        {title}
      </h2>
      <div className="dialog__content">{children}</div>
      {footer !== undefined && <div className="dialog__footer">{footer}</div>}
    </dialog>
  );
}

/** Confirmation of a single action; the primary button runs `onConfirm`. */
export function ConfirmDialog({
  title,
  body,
  confirmLabel,
  cancelLabel,
  busy = false,
  danger = false,
  error,
  onConfirm,
  onCancel,
}: {
  title: string;
  body: string;
  confirmLabel: string;
  cancelLabel: string;
  busy?: boolean;
  danger?: boolean;
  error?: ReactNode;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const bodyId = useId();
  return (
    <Dialog
      title={title}
      onCancel={onCancel}
      describedBy={bodyId}
      footer={
        <>
          <button type="button" className="btn" onClick={onCancel}>
            {cancelLabel}
          </button>
          <button
            type="button"
            className={danger ? "btn btn--danger" : "btn btn--primary"}
            aria-busy={busy}
            onClick={() => {
              if (!busy) {
                onConfirm();
              }
            }}
          >
            {confirmLabel}
          </button>
        </>
      }
    >
      <p id={bodyId}>{body}</p>
      {error}
    </Dialog>
  );
}
