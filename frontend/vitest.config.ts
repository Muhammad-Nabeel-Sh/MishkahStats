import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [svelte()],
  test: {
    // Playwright specs live under e2e/ and must not be collected by Vitest.
    exclude: ["**/node_modules/**", "**/dist/**", "e2e/**"],
  },
});
