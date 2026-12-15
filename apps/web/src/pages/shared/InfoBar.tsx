import type { AriaRole, ReactNode } from "react";
import { de } from "../../texts/de";

type Severity = "info" | "success" | "warning" | "danger";

/**
 * Info bar (Windows InfoBar, macOS banner, D1-15): 16px status icon, one message with an
 * optional bold title, an optional action at the end and optional details behind
 * «Details anzeigen». Longer explanations belong in `details`, never in the message.
 */
export function InfoBar({
  severity = "info",
  title,
  titleId,
  children,
  action,
  details,
  as: Element = "div",
  role,
  label,
  labelledBy,
}: {
  severity?: Severity;
  title?: string;
  titleId?: string;
  children?: ReactNode;
  action?: ReactNode;
  details?: ReactNode;
  as?: "div" | "section";
  role?: AriaRole;
  label?: string;
  labelledBy?: string;
}) {
  return (
    <Element
      className={`banner banner--${severity}`}
      role={role}
      aria-label={label}
      aria-labelledby={labelledBy}
    >
      <p className="banner__text">
        {title !== undefined && (
          <strong className="banner__title" id={titleId}>
            {title}
          </strong>
        )}
        {title !== undefined && children !== undefined && " "}
        {children}
      </p>
      {action !== undefined && <div className="banner__action">{action}</div>}
      {details !== undefined && (
        <details className="banner__details">
          <summary>{de.common.button.showDetails}</summary>
          {details}
        </details>
      )}
    </Element>
  );
}
