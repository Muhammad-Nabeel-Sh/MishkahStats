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

// The app's code is loaded, so the start-up screen's logo animation can run
// smoothly (src/boot.css) while the engine starts.
const boot = document.getElementById("boot");
boot?.classList.add("play");

if ("__TAURI_INTERNALS__" in window) {
  const { invoke } = await import("@tauri-apps/api/core");
  // The shell starts the engine in the background; wait for it (index.html shows
  // a start-up screen meanwhile).
  while (await invoke<boolean>("engine_starting").catch(() => false)) {
    await new Promise((r) => setTimeout(r, 100));
  }
  window.__ENGINE__ = (await invoke<{ baseUrl: string; token?: string }>("engine_config").catch(() => null)) ?? undefined;
  if (!window.__ENGINE__) {
    window.__ENGINE_ERROR__ =
      (await invoke<string | null>("engine_error").catch(() => null)) ??
      "The desktop app could not start its analysis engine.";
  }
}

// The splash screen carries on the start-up screen's logo animation from here.
const played = Number(boot?.querySelector(".flame")?.getAnimations()[0]?.currentTime ?? 0);
document.documentElement.style.setProperty("--boot-elapsed", `${(played / 1000).toFixed(3)}s`);

mount(App, {
  target: document.getElementById("app")!,
});
boot?.remove();
