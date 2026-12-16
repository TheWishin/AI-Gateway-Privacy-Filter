/**
 * Test helpers for LP-11 (threat model): browser features that can send page text or field
 * content to a cloud service of the browser vendor. Not shipped code.
 */
import { expect } from "vitest";

/**
 * The element opts out of the browser's page translation on its own, in addition to
 * <html translate="no"> (UX-112): the attribute for standard translators, the class for
 * Google Translate.
 */
export function expectNoTranslate(element: Element): void {
  expect(element.getAttribute("translate"), "translate attribute").toBe("no");
  expect(element.classList.contains("notranslate"), "class notranslate").toBe(true);
}

/**
 * A field for user text or tenant terms: no translation, spell check, writing suggestions,
 * autofill or name (F-37).
 */
export function expectGuardedField(field: Element): void {
  expectNoTranslate(field);
  expect(field.getAttribute("spellcheck"), "spellcheck").toBe("false");
  expect(field.getAttribute("writingsuggestions"), "writingsuggestions").toBe("false");
  expect(field.getAttribute("autocomplete"), "autocomplete").toBe("off");
  expect(field.getAttribute("autocorrect"), "autocorrect").toBe("off");
  expect(field.getAttribute("autocapitalize"), "autocapitalize").toBe("off");
  expect(field.hasAttribute("name"), "name attribute").toBe(false);
}
