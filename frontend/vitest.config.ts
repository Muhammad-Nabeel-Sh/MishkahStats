import { svelte } from "@sveltejs/vite-plugin-svelte";
import { svelteTesting } from "@testing-library/svelte/vite";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // svelteTesting: browser builds of components and cleanup between tests
  // for files that opt into jsdom (`// @vitest-environment jsdom`).
  plugins: [svelte(), svelteTesting()],
  test: {
    // Playwright specs live under e2e/ and must not be collected by Vitest.
    exclude: ["**/node_modules/**", "**/dist/**", "e2e/**"],
  },
});
