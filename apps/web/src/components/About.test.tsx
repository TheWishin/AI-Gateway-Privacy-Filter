import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { apiError, json, ME, mockApi, renderRoute } from "../pages/shared/testing";
import manifest from "../../package.json";
import { de } from "../texts/de";
import { AboutDialog, LELU_LINKS, LoginFooter, PRODUCT_VERSION } from "./About";

/**
 * Exactly these addresses, in this order. Both paths exist on the main branch of the lelu.one
 * repository (web/impressum.html, web/datenschutz.html, short addresses from paket.js and
 * .htaccess). /gateway-ai is not live yet and must not appear.
 */
const EXPECTED: readonly (readonly [string, string])[] = [
  ["lelu.one", "https://lelu.one/"],
  ["Impressum", "https://lelu.one/impressum"],
  ["Datenschutz", "https://lelu.one/datenschutz"],
];

const TENANT = "11111111-2222-4333-8444-555555555555";
/** Session with a tenant, so session data is on the page while the links render. */
const ME_WITH_TENANT = {
  ...ME,
  memberships: [{ tenant_id: TENANT, tenant_slug: "muster-treuhand", roles: ["tenant_owner"] }],
  active_tenant_id: TENANT,
};

/** The three links: text, fixed address, new window without opener and referrer. */
function expectLeluLinks(scope: HTMLElement): void {
  const links = within(scope).getAllByRole("link");
  expect(links.map((link) => [link.textContent, link.getAttribute("href")])).toEqual(EXPECTED);
  for (const link of links) {
    expect(link.getAttribute("target"), "target").toBe("_blank");
    expect(link.getAttribute("rel"), "rel").toBe("noopener noreferrer");
    expect(link.getAttribute("referrerpolicy"), "referrerpolicy").toBe("no-referrer");
    const url = new URL(link.getAttribute("href") ?? "");
    expect([url.protocol, url.host, url.search, url.hash]).toEqual(["https:", "lelu.one", "", ""]);
    // The note on the new window is the description of the link, not text of its own.
    const hint = document.getElementById(link.getAttribute("aria-describedby") ?? "");
    expect(hint?.textContent).toBe(de.about.newWindow);
    expect(hint?.hidden).toBe(true);
  }
  // The console stays closed to page translation (LP-11): nothing here opts back in.
  expect(scope.querySelectorAll('[translate]:not([translate="no"])')).toHaveLength(0);
}

/** Nothing is loaded from the website: lelu.one appears only in the href of the links. */
function expectNoExternalResources(): void {
  const addresses = Array.from(document.querySelectorAll("*")).flatMap((element) =>
    Array.from(element.attributes)
      .filter((attribute) => attribute.value.includes("lelu.one"))
      .map((attribute) => `${element.tagName} ${attribute.name}`),
  );
  expect(addresses.length).toBeGreaterThan(0);
  expect(new Set(addresses)).toEqual(new Set(["A href"]));
  // Requests go to the gateway only: same-origin paths such as /api/v1/me or /v1/models.
  const requested = vi.mocked(globalThis.fetch).mock.calls.map(([input]) => String(input));
  expect(requested.length).toBeGreaterThan(0);
  expect(requested.filter((input) => !/^\/(api\/|v1\/)/.test(input) || input.includes("lelu"))).toEqual([]);
}

describe("links to LeLu KLG and lelu.one", () => {
  it("uses fixed addresses only and leaves out the product page", () => {
    expect(LELU_LINKS.map((link) => [link.label, link.href])).toEqual(EXPECTED);
    expect(LELU_LINKS.some((link) => link.href.includes("gateway-ai"))).toBe(false);
  });

  it("has the texts in Swiss spelling", () => {
    expect(de.about.title).toBe("Über Gateway AI");
    expect(de.about.maker).toBe("Gateway AI von LeLu KLG");
    expect(de.about.newWindow).toBe("Öffnet in einem neuen Fenster.");
    expect(JSON.stringify(de.about)).not.toContain("ß");
  });

  it("shows the maker and the links in the footer line of the sign-in window", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(apiError(401, "UNAUTHENTICATED"));
    render(<App />);
    await screen.findByRole("heading", { level: 1, name: de.login.heading });
    const footer = screen.getByRole("contentinfo");
    expect(footer.classList.contains("login-footer")).toBe(true);
    expect(within(footer).getByText(de.about.maker)).toBeTruthy();
    expect(footer.textContent).toBe("Gateway AI von LeLu KLG·lelu.one·Impressum·Datenschutz" + de.about.newWindow);
    expectLeluLinks(footer);
    // The separators are decoration only.
    for (const separator of footer.querySelectorAll(".lelu-links__separator")) {
      expect(separator.getAttribute("aria-hidden")).toBe("true");
    }
    expectNoExternalResources();
  });

  it("keeps the addresses when the address bar and the password field hold other values", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockResolvedValue(apiError(401, "UNAUTHENTICATED"));
    window.history.pushState(null, "", "/?look=mac&next=%2Fkeys&name=Anna+Beispiel#Hans-Muster");
    try {
      render(<App />);
      await user.type(await screen.findByLabelText(de.login.passwordLabel), "Kontrollwert-123");
      expectLeluLinks(screen.getByRole("contentinfo"));
      expect(document.querySelector('a[href*="Kontrollwert"], a[href*="Anna"], a[href*="keys"]')).toBeNull();
    } finally {
      window.history.pushState(null, "", "/");
    }
  });

  it("opens «Über Gateway AI» from the bottom of the sidebar and closes it again", async () => {
    const user = userEvent.setup();
    mockApi({ "GET /api/v1/me": () => json(200, ME_WITH_TENANT) });
    renderRoute("/");
    const entry = await screen.findByRole("button", { name: de.about.title });
    expect(entry.closest(".app-sidebar__footer")).not.toBeNull();
    // Above sign-out, the last item of the sidebar.
    const footerButtons = Array.from(entry.closest(".app-sidebar__footer")?.querySelectorAll("button") ?? []);
    expect(footerButtons.map((button) => button.textContent)).toEqual([de.about.title, de.nav.signOut]);
    expect(screen.queryByRole("dialog")).toBeNull();

    await user.click(entry);
    const dialog = screen.getByRole("dialog", { name: de.about.title });
    const maker = within(dialog).getByText(de.about.maker);
    expect(dialog.getAttribute("aria-describedby")).toBe(maker.id);
    expectLeluLinks(dialog);
    expectNoExternalResources();
    // The focus starts on «Schliessen», not on a link to the website.
    const close = within(dialog).getByRole("button", { name: de.common.button.close });
    expect(document.activeElement).toBe(close);
    // The session stays out of the links: the tenant is on the page, not in an address.
    expect(screen.getByText("Mandant: muster-treuhand")).toBeTruthy();
    expect(document.querySelector('a[href*="muster"], a[href*="csrf"]')).toBeNull();

    await user.click(close);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(entry));
  });

  it("closes «Über Gateway AI» with Escape", async () => {
    const user = userEvent.setup();
    mockApi({});
    renderRoute("/");
    await user.click(await screen.findByRole("button", { name: de.about.title }));
    const dialog = screen.getByRole("dialog", { name: de.about.title });
    // jsdom has no showModal(); the browser fires "cancel" on Escape.
    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("shows the product version from package.json in «Über Gateway AI», below the maker", () => {
    render(<AboutDialog onClose={vi.fn()} />);
    const dialog = screen.getByRole("dialog", { name: de.about.title });
    // vite.config.ts reads package.json and sets the constant for build, dev server and tests.
    expect(PRODUCT_VERSION).toBe(manifest.version);
    expect(PRODUCT_VERSION).toMatch(/^\d+\.\d+\.\d+(-(alpha|beta|rc)\.\d+)?$/);
    const version = within(dialog).getByText(`Version ${manifest.version}`);
    expect(de.app.version).toBe("Version {version}");
    expect(version.tagName).toBe("P");
    expect(version.className).toBe("about__version");
    // Quiet: plain text after the maker, no badge, no link, nothing announced on its own.
    expect(version.previousElementSibling?.textContent).toBe(de.about.maker);
    expect(version.children).toHaveLength(0);
    expect(version.getAttribute("role")).toBeNull();
    expect(dialog.getAttribute("aria-describedby")).toBe(version.previousElementSibling?.id);
    // The login footer stays without the version.
    render(<LoginFooter />);
    expect(screen.getByRole("contentinfo").textContent).not.toContain(manifest.version);
  });

  it("renders the same links in both places", () => {
    const onClose = vi.fn();
    render(
      <>
        <LoginFooter />
        <AboutDialog onClose={onClose} />
      </>,
    );
    expectLeluLinks(screen.getByRole("contentinfo"));
    expectLeluLinks(screen.getByRole("dialog", { name: de.about.title }));
    // Each place has its own description element.
    const ids = screen.getAllByRole("link").map((link) => link.getAttribute("aria-describedby"));
    expect(new Set(ids).size).toBe(2);
    expect(onClose).not.toHaveBeenCalled();
  });
});
