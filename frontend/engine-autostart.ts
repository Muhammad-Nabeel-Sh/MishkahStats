// `npm run dev` also keeps the engine running, so the browser app connects
// without a second terminal. An engine already answering on the port is left
// alone, and one this plugin started stops with the dev server. Under
// `tauri dev` the desktop shell starts its own engine, and two engines cannot
// open the same dataset store, so this does nothing there.

import { spawn, type ChildProcess } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";

const HEALTH_URL = "http://127.0.0.1:8765/health";
const CHECK_EVERY_MS = 5_000;
const RETRY_AFTER_FAILURE_MS = 30_000;

async function engineAnswers(): Promise<boolean> {
  try {
    return (await fetch(HEALTH_URL, { signal: AbortSignal.timeout(2_000) })).ok;
  } catch {
    return false;
  }
}

export function engineAutostart(engineDir: string): Plugin {
  return {
    name: "statistics-desktop:engine-autostart",
    apply: "serve",
    configureServer(server) {
      if (process.env.VITEST || process.env.TAURI_ENV_PLATFORM) return;

      const log = server.config.logger;
      const python = [".venv/Scripts/python.exe", ".venv/bin/python"]
        .map((p) => path.join(engineDir, p))
        .find(existsSync);
      if (!python) {
        log.warn(`[engine] not started: no Python environment in ${engineDir}. See docs/RUNNING.md.`, { timestamp: true });
        return;
      }

      let child: ChildProcess | null = null;
      let stopped = false;
      let retryAt = 0;

      const start = () => {
        log.info("[engine] starting on port 8765…", { timestamp: true });
        const started = spawn(python, ["main.py", "--port", "8765"], { cwd: engineDir, stdio: "inherit" });
        child = started;
        started.once("error", (e) => log.error(`[engine] could not start: ${e.message}`, { timestamp: true }));
        started.once("close", (code) => {
          child = null;
          if (stopped) return;
          retryAt = Date.now() + RETRY_AFTER_FAILURE_MS;
          log.error(
            `[engine] stopped (exit code ${code}); trying again in 30 s. The reason is above. ` +
              '"being used by another process" means another engine has the dataset store open: close it.',
            { timestamp: true },
          );
        });
      };

      const check = async () => {
        if (stopped || child || Date.now() < retryAt) return;
        if (await engineAnswers()) return;
        if (!stopped && !child) start();
      };

      const stop = () => {
        stopped = true;
        clearInterval(timer);
        child?.kill();
      };

      const timer = setInterval(check, CHECK_EVERY_MS);
      void check();
      server.httpServer?.once("close", stop);
      process.once("exit", stop);
    },
  };
}
