import { mount } from "svelte";
import "@fontsource/source-sans-3/400.css";
import "@fontsource/source-sans-3/600.css";
import "@fontsource/source-sans-3/700.css";
import "@fontsource/source-code-pro/400.css";
import "katex/dist/katex.min.css";
import "./app.css";
import App from "./App.svelte";

declare global {
  interface Window {
    __ENGINE__?: { baseUrl: string; token?: string };
    /** Desktop shell only: why its engine did not start. */
    __ENGINE_ERROR__?: string;
  }
}

if ("__TAURI_INTERNALS__" in window) {
  const { invoke } = await import("@tauri-apps/api/core");
  window.__ENGINE__ = (await invoke<{ baseUrl: string; token?: string }>("engine_config").catch(() => null)) ?? undefined;
  if (!window.__ENGINE__) {
    window.__ENGINE_ERROR__ =
      (await invoke<string | null>("engine_error").catch(() => null)) ??
      "The desktop app could not start its analysis engine.";
  }
}

mount(App, {
  target: document.getElementById("app")!,
});
