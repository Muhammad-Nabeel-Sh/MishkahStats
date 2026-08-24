import { mount } from "svelte";
import "./app.css";
import App from "./App.svelte";

declare global {
  interface Window {
    __ENGINE__?: { baseUrl: string; token?: string };
  }
}

if ("__TAURI_INTERNALS__" in window) {
  const { invoke } = await import("@tauri-apps/api/core");
  window.__ENGINE__ = (await invoke("engine_config").catch(() => null)) ?? undefined;
}

mount(App, {
  target: document.getElementById("app")!,
});
