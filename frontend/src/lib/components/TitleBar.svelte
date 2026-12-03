<script lang="ts">
  // Custom window title bar for the desktop app (the native one is turned off
  // with `decorations: false` in tauri.conf.json). The bar is a drag region;
  // double-clicking it maximises/restores, as with a native title bar.
  // Not rendered in a plain browser, where the page has no window to control.
  import { onMount } from "svelte";
  import type { Window as TauriWindow } from "@tauri-apps/api/window";

  let { title = "" }: { title?: string } = $props();

  const inDesktop = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
  const HEIGHT = 36;

  let win: TauriWindow | null = null;
  let maximized = $state(false);
  let focused = $state(true);

  onMount(() => {
    if (!inDesktop) return;
    document.documentElement.style.setProperty("--titlebar-h", `${HEIGHT}px`);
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
      unlisten.push(await win.onFocusChanged(({ payload }) => (focused = payload)));
    })().catch(() => {});
    return () => {
      disposed = true;
      unlisten.forEach((u) => u());
      document.documentElement.style.removeProperty("--titlebar-h");
    };
  });

  const minimize = () => win?.minimize();
  const toggleMaximize = () => win?.toggleMaximize();
  const close = () => win?.close();
</script>

{#if inDesktop}
  <header class="titlebar" class:blurred={!focused} style="height: {HEIGHT}px" data-tauri-drag-region>
    <div class="caption" data-tauri-drag-region>
      <span class="app" data-tauri-drag-region>Statistics Desktop</span>
      {#if title}<span class="sep" data-tauri-drag-region>·</span><span class="page" data-tauri-drag-region>{title}</span>{/if}
    </div>
    <div class="controls">
      <button class="ctl" onclick={minimize} aria-label="Minimize" title="Minimize">
        <svg viewBox="0 0 10 10" aria-hidden="true"><path d="M0 5.5h10" /></svg>
      </button>
      <button
        class="ctl"
        onclick={toggleMaximize}
        aria-label={maximized ? "Restore" : "Maximize"}
        title={maximized ? "Restore" : "Maximize"}
      >
        {#if maximized}
          <svg viewBox="0 0 10 10" aria-hidden="true">
            <path d="M2.5 2.5V0.5h7v7h-2" /><rect x="0.5" y="2.5" width="7" height="7" />
          </svg>
        {:else}
          <svg viewBox="0 0 10 10" aria-hidden="true"><rect x="0.5" y="0.5" width="9" height="9" /></svg>
        {/if}
      </button>
      <button class="ctl close" onclick={close} aria-label="Close" title="Close">
        <svg viewBox="0 0 10 10" aria-hidden="true"><path d="M0.5 0.5l9 9M9.5 0.5l-9 9" /></svg>
      </button>
    </div>
  </header>
{/if}

<style>
  .titlebar {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    z-index: 10000;
    display: flex;
    align-items: stretch;
    justify-content: space-between;
    background: rgba(22, 23, 30, 0.86);
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    -webkit-backdrop-filter: blur(14px) saturate(140%);
    backdrop-filter: blur(14px) saturate(140%);
    user-select: none;
    -webkit-user-select: none;
    color: var(--muted, #a3a8b8);
  }

  .caption {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    flex: 1;
    /* Line the text up with the page content, past the 74px icon rail. */
    padding-left: 90px;
    font-size: 12.5px;
    white-space: nowrap;
    overflow: hidden;
  }

  .app {
    font-weight: 600;
    color: var(--text, #fafafa);
    opacity: 0.88;
  }

  .sep {
    opacity: 0.5;
  }

  .page {
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .blurred .caption {
    opacity: 0.55;
  }

  .controls {
    display: flex;
    flex-shrink: 0;
  }

  .ctl {
    width: 46px;
    height: 100%;
    display: grid;
    place-items: center;
    padding: 0;
    margin: 0;
    border: none;
    border-radius: 0;
    background: transparent;
    color: var(--text, #fafafa);
    box-shadow: none;
    cursor: default;
    transition: background 0.12s ease;
  }

  .blurred .ctl {
    color: var(--muted, #a3a8b8);
  }

  .ctl svg {
    width: 10px;
    height: 10px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1;
    shape-rendering: crispEdges;
  }

  .ctl.close svg {
    shape-rendering: geometricPrecision;
  }

  .ctl:hover {
    background: rgba(255, 255, 255, 0.09);
  }

  .ctl:active {
    background: rgba(255, 255, 255, 0.14);
  }

  .ctl.close:hover {
    background: #c42b1c;
    color: #fff;
  }

  .ctl.close:active {
    background: #b22a1b;
  }

  .ctl:focus-visible {
    outline: 2px solid var(--accent, #4da3ff);
    outline-offset: -2px;
  }
</style>
