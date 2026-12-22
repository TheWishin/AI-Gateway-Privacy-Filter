/// <reference types="vitest/config" />
/// <reference path="./node-fs.d.ts" />
import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const gateway = "http://127.0.0.1:8080";

/** Semantic version with an optional pre-release part, as scripts/build_release.py accepts it. */
const PRODUCT_VERSION = /^\d+\.\d+\.\d+(-(alpha|beta|rc)\.\d+)?$/;

/**
 * Product version from package.json, shown in «Über Gateway AI». Read with node:fs next to this
 * file: the CI also builds from a copy of apps/web alone, and a JSON import of the config would
 * need import attributes.
 */
function productVersion(): string {
  const manifest: unknown = JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf8"));
  const version = typeof manifest === "object" && manifest !== null && "version" in manifest ? manifest.version : null;
  if (typeof version !== "string" || !PRODUCT_VERSION.test(version)) {
    throw new Error("apps/web/package.json: the version is missing or not a release version");
  }
  return version;
}

export default defineConfig({
  plugins: [react()],
  // Compile-time constants, declared in src/build-constants.d.ts.
  define: {
    __GATEWAY_VERSION__: JSON.stringify(productVersion()),
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    sourcemap: false,
    // No inline polyfill script: the CSP allows only same-origin scripts (ADR-010).
    modulePreload: { polyfill: false },
    assetsInlineLimit: 0,
    // Licence texts of the packages in the bundle; scripts/build_release.py requires this file.
    license: { fileName: "THIRD_PARTY_NOTICES.md" },
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": gateway, "/v1": gateway, "/health": gateway },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
    css: false,
  },
});
