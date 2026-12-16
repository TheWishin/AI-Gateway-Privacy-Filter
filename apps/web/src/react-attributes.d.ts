/**
 * HTML attributes the React typings do not list yet. React passes a lowercase attribute
 * with a string value to the DOM unchanged.
 */
import "react";

declare module "react" {
  interface HTMLAttributes<T> {
    /**
     * Browser-provided writing suggestions for editable text under this element (HTML
     * standard). "false" keeps them off fields with user text or tenant terms (LP-11, F-37).
     */
    writingsuggestions?: "true" | "false" | undefined;
  }
}
