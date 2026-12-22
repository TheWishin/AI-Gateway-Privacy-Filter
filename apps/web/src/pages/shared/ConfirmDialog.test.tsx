import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Dialog } from "./ConfirmDialog";

/**
 * jsdom has no showModal() and no close request of the browser. What only a real browser can
 * show (Escape again and again) is in tests/e2e/dialogs.spec.ts.
 */

/** False when the page has kept the key away from the browser. */
function pressEscape(target: Element = document.body, init: KeyboardEventInit = {}): boolean {
  return fireEvent.keyDown(target, { key: "Escape", ...init });
}

describe("Dialog", () => {
  it("never leaves Escape to the browser and stays open until its owner takes it away", () => {
    const onCancel = vi.fn();
    render(
      <Dialog title="Schlüssel erstellt" onCancel={onCancel} footer={<button type="button">Schliessen</button>}>
        <p>Inhalt</p>
      </Dialog>,
    );
    for (let press = 1; press <= 6; press += 1) {
      // Also with the focus outside the dialog, on the page body.
      const target = press % 2 === 0 ? document.body : screen.getByRole("button", { name: "Schliessen" });
      expect(pressEscape(target), `Escape ${press}`).toBe(false);
      expect(onCancel).toHaveBeenCalledTimes(press);
    }
    expect(screen.getByRole("dialog", { name: "Schlüssel erstellt" }).hasAttribute("open")).toBe(true);
  });

  it("asks once while Escape is held down, and not while a character is being composed", () => {
    const onCancel = vi.fn();
    render(
      <Dialog title="Titel" onCancel={onCancel}>
        <p>Inhalt</p>
      </Dialog>,
    );
    pressEscape();
    expect(pressEscape(document.body, { repeat: true })).toBe(false);
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(pressEscape(document.body, { isComposing: true })).toBe(true);
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("asks the owner as it is now, not as it was when the dialog opened", () => {
    const first = vi.fn();
    const second = vi.fn();
    const { rerender } = render(
      <Dialog title="Titel" onCancel={first}>
        <p>Inhalt</p>
      </Dialog>,
    );
    rerender(
      <Dialog title="Titel" onCancel={second}>
        <p>Inhalt</p>
      </Dialog>,
    );
    pressEscape();
    expect([first.mock.calls.length, second.mock.calls.length]).toEqual([0, 1]);
  });

  it("refuses a close request of the browser that does not come from the key, and asks its owner", () => {
    const onCancel = vi.fn();
    render(
      <Dialog title="Titel" onCancel={onCancel}>
        <p>Inhalt</p>
      </Dialog>,
    );
    const request = new Event("cancel", { cancelable: true });
    expect(fireEvent(screen.getByRole("dialog"), request)).toBe(false);
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("asks only the top one of two dialogs, and nobody once they are gone", () => {
    const lower = vi.fn();
    const upper = vi.fn();
    const calls = () => [lower.mock.calls.length, upper.mock.calls.length];
    function Two({ both }: { both: boolean }) {
      return (
        <>
          <Dialog title="Unten" onCancel={lower}>
            <p>Unten</p>
          </Dialog>
          {both && (
            <Dialog title="Oben" onCancel={upper}>
              <p>Oben</p>
            </Dialog>
          )}
        </>
      );
    }
    const { rerender, unmount } = render(<Two both />);
    pressEscape();
    expect(calls()).toEqual([0, 1]);
    rerender(<Two both={false} />);
    pressEscape();
    expect(calls()).toEqual([1, 1]);
    unmount();
    expect(pressEscape()).toBe(true);
    expect(calls()).toEqual([1, 1]);
  });
});
