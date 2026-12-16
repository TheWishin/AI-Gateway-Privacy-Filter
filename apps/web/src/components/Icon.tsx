import type { RouteId } from "../router";

/**
 * Inline 16px outline icons (1.5px stroke, currentColor). Decorative only: the
 * text label next to each icon carries the meaning, so screen readers skip them.
 */
const NAV_PATHS: Record<RouteId, string> = {
  playground: "M2.75 3.25h10.5v7.5h-6l-3 2.5v-2.5h-1.5z",
  overview: "M2.75 2.75h4v4h-4zM9.25 2.75h4v4h-4zM2.75 9.25h4v4h-4zM9.25 9.25h4v4h-4z",
  policy: "M8 1.75l5.25 2v4c0 3.2-2.2 5.4-5.25 6.5-3.05-1.1-5.25-3.3-5.25-6.5v-4z",
  providers: "M2.75 2.75h10.5v4.5H2.75zM2.75 8.75h10.5v4.5H2.75zM5.25 5h.01M5.25 11h.01",
  keys: "M8.25 10.5a2.75 2.75 0 1 1-5.5 0 2.75 2.75 0 0 1 5.5 0zM7.5 8.5l5.75-5.75M11 5l1.75 1.75M9.25 6.75l1.25 1.25",
  audit: "M5.75 4h7.5M5.75 8h7.5M5.75 12h7.5M2.75 4h.01M2.75 8h.01M2.75 12h.01",
};

/** Door with an arrow: sign out. */
const SIGN_OUT_PATH = "M6.25 2.75h-3.5v10.5h3.5M10.25 5l3 3-3 3M13 8H6.25";

/** Letter i in a circle (same shape as --gw-icon-info): «Über Gateway AI». */
const INFO_PATH = "M14.25 8a6.25 6.25 0 1 1-12.5 0 6.25 6.25 0 0 1 12.5 0zM8 7.25v4M8 4.75v.01";

function OutlineIcon({ d }: { d: string }) {
  return (
    <svg
      className="icon"
      viewBox="0 0 16 16"
      width="16"
      height="16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={d} />
    </svg>
  );
}

export function NavIcon({ id }: { id: RouteId }) {
  return <OutlineIcon d={NAV_PATHS[id]} />;
}

export function SignOutIcon() {
  return <OutlineIcon d={SIGN_OUT_PATH} />;
}

export function InfoIcon() {
  return <OutlineIcon d={INFO_PATH} />;
}

/** Square app mark: an arch (gateway) on the brand colour. Colours come from base.css. */
export function AppMark({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <rect width="24" height="24" rx="5" />
      <path
        d="M7.5 17.5V10.5a4.5 4.5 0 0 1 9 0v7M7.5 13.5h9"
        fill="none"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
