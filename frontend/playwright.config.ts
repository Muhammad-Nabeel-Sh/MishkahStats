import os from "node:os";
import path from "node:path";
import { defineConfig } from "@playwright/test";

/**
 * End-to-end smoke tests for the data-table workspace.
 *
 * The dev server also starts the engine. Tests get their own DuckDB store so
 * they never touch the user's workspace, and the runner refuses to reuse an
 * already-running server (which could be the user's store). Stop `npm run dev`
 * before `npm run test:e2e`. Set PW_NO_SERVER=1 only when you deliberately want
 * to drive a running app, and PW_CHANNEL=msedge if Chrome is not installed.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: process.env.PW_BASE_URL ?? "http://127.0.0.1:1420",
    channel: process.env.PW_CHANNEL ?? "chrome",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: process.env.PW_NO_SERVER
    ? undefined
    : {
        command: "npm run dev",
        url: "http://127.0.0.1:1420",
        reuseExistingServer: false,
        timeout: 120_000,
        env: {
          ...process.env,
          // Keep the throwaway DuckDB store outside the Vite workspace: a
          // watched, locked .duckdb file crashes the file watcher on Windows.
          STATSDESKTOP_DATA_DIR: path.resolve(
            process.env.PW_DATA_DIR ??
              path.join(os.tmpdir(), "statistics-desktop-e2e"),
          ),
        },
      },
});
