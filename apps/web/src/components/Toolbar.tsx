import { createContext, useContext } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";

/**
 * Element in the window toolbar that holds the page actions (D1-15). `undefined` means the
 * page is rendered outside the window frame (component tests), `null` that the toolbar is
 * not mounted yet.
 */
export const ToolbarSlot = createContext<HTMLElement | null | undefined>(undefined);

/**
 * Page actions shown at the right end of the toolbar, primary action last. Outside the
 * window frame they stay inline. Submit buttons in here need the `form` attribute.
 */
export function ToolbarActions({ children }: { children: ReactNode }) {
  const slot = useContext(ToolbarSlot);
  if (slot === undefined) {
    return <div className="actions">{children}</div>;
  }
  if (slot === null) {
    return null;
  }
  return createPortal(children, slot);
}
