import { useId, useLayoutEffect, useRef } from "react";
import type { ReactNode, RefObject } from "react";

/**
 * Modal dialog on the native <dialog> element (focus trap, Escape and inert background come
 * from the browser). `onCancel` runs on Escape and on the cancel button. Rendering the
 * component opens the dialog; unmounting it closes it and returns the focus to the element
 * that had it before, or to the content area when that element is gone. `footer` holds the
 * button row (bottom right, primary button last). The browser focuses the first focusable
 * element; `initialFocus` names another one, for example the button of a dialog whose
 * content starts with links.
 */
export function Dialog({
  title,
  onCancel,
  children,
  footer,
  describedBy,
  initialFocus,
}: {
  title: string;
  onCancel: () => void;
  children: ReactNode;
  footer?: ReactNode;
  describedBy?: string;
  initialFocus?: RefObject<HTMLElement | null>;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  // Layout effect: its cleanup runs while the dialog is still in the document.
  useLayoutEffect(() => {
    const dialog = ref.current;
    if (dialog === null) {
      return undefined;
    }
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else {
      dialog.setAttribute("open", "");
    }
    // The ref of the first render: the effect runs once, when the dialog opens.
    initialFocus?.current?.focus();
    return () => {
      if (typeof dialog.close === "function") {
        if (dialog.open) {
          dialog.close();
        }
      } else {
        dialog.removeAttribute("open");
      }
      // After the commit: the opener may have been removed together with the dialog.
      queueMicrotask(() => {
        const target =
          opener !== null && opener !== document.body && opener.isConnected
            ? opener
            : document.querySelector<HTMLElement>("main[tabindex]");
        target?.focus();
      });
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
