import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { engineAutostart } from "./engine-autostart";
import { learnPortal } from "./learn-portal";

const dir = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [
    svelte(),
    engineAutostart(path.resolve(dir, "../engine")),
    learnPortal(path.resolve(dir, "../website/learn")),
  ],
  clearScreen: false,
  resolve: {
    alias: [
      // Inline build for the engine: WASM comes from the perspective-viewer
      // element (__wasm_module__, provided by init_client with an explicitly
      // loaded .wasm — see DataPage.svelte). No .wasm asset fetching inside
      // the module graph — works in vite dev, production bundles and the
      // Tauri webview alike.
      // Exact-match only, so subpath imports (e.g. dist/css/themes.css)
      // still resolve normally.
      {
        find: /^@finos\/perspective$/,
        replacement: path.resolve(
          dir,
          "node_modules/@finos/perspective/dist/esm/perspective.inline.js"
        ),
      },
    ],
  },
  optimizeDeps: {
    exclude: [
      "@finos/perspective",
      "@finos/perspective-viewer",
      "pro_self_extracting_wasm",
    ],
  },
  server: {
    port: 1420,
    strictPort: true,
    host: "127.0.0.1",
  },
  build: {
    target: "esnext",
  },
});
