import { useId, useRef } from "react";
import { Dialog } from "../pages/shared/ConfirmDialog";
import { de } from "../texts/de";
import { fmt } from "../texts/format";
import { AppMark } from "./Icon";

/** Product version from apps/web/package.json, set at build time (vite.config.ts, define). */
export const PRODUCT_VERSION: string = __GATEWAY_VERSION__;

/**
 * Website of LeLu KLG, the maker of Gateway AI. Fixed addresses: nothing from the session,
 * the address bar or an input is ever added (no query, no fragment). The product page
 * /gateway-ai is left out until it is live.
 */
export const LELU_LINKS = [
  { id: "site", href: "https://lelu.one/", label: de.about.links.site },
  { id: "imprint", href: "https://lelu.one/impressum", label: de.about.links.imprint },
  { id: "privacy", href: "https://lelu.one/datenschutz", label: de.about.links.privacy },
] as const;

/**
 * lelu.one · Impressum · Datenschutz. Each link opens a new window without an opener and
 * without a referrer, so the website gets neither a handle on the console window nor its
 * address. Nothing is loaded from the website (no icon, font or image). `lead` comes first,
 * as plain text. Each separator stays with the link after it when the line wraps.
 */
export function LeluLinks({ lead }: { lead?: string }) {
  const hintId = useId();
  return (
    <span className="lelu-links">
      {lead !== undefined && <span className="lelu-links__item lelu-links__item--lead">{lead}</span>}
      {LELU_LINKS.map((link, index) => (
        <span className="lelu-links__item" key={link.id}>
          {(lead !== undefined || index > 0) && (
            <span className="lelu-links__separator" aria-hidden="true">
              ·
            </span>
          )}
          <a
            href={link.href}
            target="_blank"
            rel="noopener noreferrer"
            referrerPolicy="no-referrer"
            aria-describedby={hintId}
          >
            {link.label}
          </a>
        </span>
      ))}
      {/* Read only as the description of the links, never as text of its own. */}
      <span id={hintId} hidden>
        {de.about.newWindow}
      </span>
    </span>
  );
}

/** Small footer line of the sign-in window: «Gateway AI von LeLu KLG · lelu.one · …». */
export function LoginFooter() {
  return (
    <footer className="login-footer">
      <p>
        <LeluLinks lead={de.about.maker} />
      </p>
    </footer>
  );
}

/**
 * «Über Gateway AI»: app mark, maker, product version and the links, opened from the sidebar.
 * The focus starts on «Schliessen», so Enter does not open the website by accident.
 */
export function AboutDialog({ onClose }: { onClose: () => void }) {
  const close = useRef<HTMLButtonElement>(null);
  const makerId = useId();
  return (
    <Dialog
      title={de.about.title}
      onCancel={onClose}
      describedBy={makerId}
      initialFocus={close}
      footer={
        <button ref={close} type="button" className="btn btn--primary" onClick={onClose}>
          {de.common.button.close}
        </button>
      }
    >
      <div className="about">
        <AppMark className="app-mark about__mark" />
        <div className="about__text">
          <p className="about__maker" id={makerId}>
            {de.about.maker}
          </p>
          <p className="about__version">{fmt(de.app.version, { version: PRODUCT_VERSION })}</p>
          <p>
            <LeluLinks />
          </p>
        </div>
      </div>
    </Dialog>
  );
}
