<script lang="ts">
  // Window controls for the frameless desktop window (tauri.conf.json sets
  // `decorations: false`). There is no title bar: minimise, maximise/restore
  // and close sit as small icons in the top-right corner of the app, and the
  // window is dragged by a thin strip along the top edge or by the empty part
  // of the sidebar (`data-tauri-drag-region`). Double-clicking either toggles
  // maximise. Nothing renders in a plain browser.
  import { onMount } from "svelte";
  import type { Window as TauriWindow } from "@tauri-apps/api/window";

  const inDesktop = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

  let win: TauriWindow | null = null;
  let maximized = $state(false);

  onMount(() => {
    if (!inDesktop) return;
    // Extra top padding for the page content so headers clear the controls.
    document.documentElement.style.setProperty("--chrome-top", "14px");
    const unlisten: (() => void)[] = [];
    let disposed = false;
    (async () => {
      const { getCurrentWindow } = await import("@tauri-apps/api/window");
      if (disposed) return;
      win = getCurrentWindow();
      const sync = async () => {
        maximized = await win!.isMaximized();
      };
      await sync();
      unlisten.push(await win.onResized(sync));
    })().catch(() => {});
    return () => {
      disposed = true;
      unlisten.forEach((u) => u());
      document.documentElement.style.removeProperty("--chrome-top");
    };
  });
</script>

{#if inDesktop}
  <div class="drag-strip" data-tauri-drag-region aria-hidden="true"></div>
  <div class="win-controls" role="group" aria-label="Window">
    <button class="ctl" onclick={() => win?.minimize()} aria-label="Minimize" title="Minimize">
      <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 6h7" /></svg>
    </button>
    <button
      class="ctl"
      onclick={() => win?.toggleMaximize()}
      aria-label={maximized ? "Restore" : "Maximize"}
      title={maximized ? "Restore" : "Maximize"}
    >
      {#if maximized}
        <svg viewBox="0 0 12 12" aria-hidden="true">
          <path d="M4.5 2.5h5v5" /><rect x="2.5" y="4.5" width="5" height="5" rx="1" />
        </svg>
      {:else}
        <svg viewBox="0 0 12 12" aria-hidden="true"><rect x="2.5" y="2.5" width="7" height="7" rx="1.2" /></svg>
      {/if}
    </button>
    <button class="ctl close" onclick={() => win?.close()} aria-label="Close" title="Close">
      <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M3 3l6 6M9 3l-6 6" /></svg>
    </button>
  </div>
{/if}

<style>
  /* Invisible grab handle along the top edge, between the sidebar and the controls. */
  .drag-strip {
    position: fixed;
    top: 0;
    left: 74px;
    right: 110px;
    height: 12px;
    z-index: 9999;
  }

  .win-controls {
    position: fixed;
    top: 7px;
    right: 10px;
    z-index: 10000;
    display: flex;
    gap: 2px;
    padding: 2px;
    border-radius: 9px;
    background: rgba(30, 32, 42, 0.55);
    border: 1px solid rgba(255, 255, 255, 0.07);
    -webkit-backdrop-filter: blur(12px) saturate(140%);
    backdrop-filter: blur(12px) saturate(140%);
  }

  .ctl {
    width: 28px;
    height: 22px;
    display: grid;
    place-items: center;
    padding: 0;
    margin: 0;
    border: none;
    border-radius: 7px;
    background: transparent;
    color: var(--muted, #a3a8b8);
    box-shadow: none;
    cursor: default;
    transition:
      background 0.12s ease,
      color 0.12s ease;
  }

  .ctl svg {
    width: 12px;
    height: 12px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.3;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .ctl:hover {
    background: rgba(255, 255, 255, 0.1);
    color: var(--text, #fafafa);
  }

  .ctl:active {
    background: rgba(255, 255, 255, 0.16);
  }

  .ctl.close:hover {
    background: #c42b1c;
    color: #fff;
  }

  .ctl:focus-visible {
    outline: 2px solid var(--accent, #4da3ff);
    outline-offset: -2px;
  }
</style>
