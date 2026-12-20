<script lang="ts">
  import katex from "katex";
  import { latexModal } from "../latexModal.svelte";
  import { trapFocus } from "../focus-trap";

  let copied = $state(false);

  // Drag state — 0 means "centered" (CSS only), px once dragged.
  let posX = $state(0);
  let posY = $state(0);
  let dragging = $state(false);
  let dragStart = { pointerX: 0, pointerY: 0, posX: 0, posY: 0 };
  let dialogEl = $state<HTMLDivElement | null>(null);

  const modalHtml = $derived(
    latexModal.tex === null ? "" : latex(latexModal.tex, true),
  );

  const positionStyle = $derived(
    posX && posY ? `left:${posX}px; top:${posY}px;` : "",
  );

  $effect(() => {
    if (latexModal.tex === null) return;
    copied = false;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeModal();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  function latex(tex: string, display: boolean): string {
    try {
      return katex.renderToString(tex, {
        displayMode: display,
        throwOnError: false,
        strict: false,
        output: "html",
      });
    } catch {
      return tex;
    }
  }

  function closeModal() {
    latexModal.close();
  }

  function onPointerDown(e: PointerEvent) {
    // Only drag from the header grip — never from interactive controls
    // (capturing the pointer onto the dialog swallows the close button's click).
    const t = e.target as HTMLElement;
    if (!t.closest(".latex-modal-header")) return;
    if (t.closest("button, a, input, textarea, select")) return;
    const el = dialogEl;
    const cx = posX || window.innerWidth / 2;
    const cy = posY || window.innerHeight / 2;
    dragStart = {
      pointerX: e.clientX,
      pointerY: e.clientY,
      posX: cx,
      posY: cy,
    };
    dragging = true;
    el?.setPointerCapture(e.pointerId);
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragging) return;
    const el = dialogEl;
    const halfW = el ? el.offsetWidth / 2 : 200;
    const halfH = el ? el.offsetHeight / 2 : 150;
    let nx = dragStart.posX + (e.clientX - dragStart.pointerX);
    let ny = dragStart.posY + (e.clientY - dragStart.pointerY);
    nx = Math.min(Math.max(nx, halfW), window.innerWidth - halfW);
    ny = Math.min(Math.max(ny, halfH), window.innerHeight - halfH);
    posX = nx;
    posY = ny;
  }

  function onPointerUp(e: PointerEvent) {
    dragging = false;
    dialogEl?.releasePointerCapture(e.pointerId);
  }

  async function copyTex() {
    if (latexModal.tex === null) return;
    try {
      await navigator.clipboard.writeText(latexModal.tex);
      copied = true;
      setTimeout(() => (copied = false), 1600);
    } catch {
      copied = false;
    }
  }
</script>

{#if latexModal.tex !== null}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div class="latex-backdrop" onclick={closeModal}>
    <div
      bind:this={dialogEl}
      class="latex-modal"
      class:dragging
      style={positionStyle}
      role="dialog"
      aria-modal="true"
      aria-label="LaTeX"
      tabindex="-1"
      onclick={(e) => e.stopPropagation()}
      onpointerdown={onPointerDown}
      onpointermove={onPointerMove}
      onpointerup={onPointerUp}
      onpointercancel={onPointerUp}
      use:trapFocus
    >
      <div class="latex-modal-header">
        <span class="latex-grip" aria-hidden="true">⠿</span>
        <span class="latex-title">LaTeX</span>
        <button
          class="latex-close"
          onclick={closeModal}
          title="Close (Esc)"
          aria-label="Close LaTeX modal"
        >✕</button>
      </div>
      <div class="latex-modal-body">{@html modalHtml}</div>
      <div class="latex-src-row">
        <pre class="latex-src">{latexModal.tex}</pre>
        <button class="secondary latex-copy" onclick={copyTex}>
          {copied ? "Copied ✓" : "Copy LaTeX"}
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  .latex-backdrop {
    position: fixed;
    inset: 0;
    z-index: 1000;
    background: rgba(0, 0, 0, 0.65);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }

  .latex-modal {
    position: fixed;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    background: rgba(38, 39, 48, 0.22);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    backdrop-filter: blur(20px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    padding: 0 32px 18px;
    max-width: min(1300px, 95vw);
    max-height: 86vh;
    box-shadow: 0 18px 60px rgba(0, 0, 0, 0.55);
  }

  .latex-modal-header {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px 0 6px;
    cursor: grab;
    user-select: none;
    border-bottom: 1px solid var(--border-soft);
    margin-bottom: 10px;
  }

  .latex-modal.dragging .latex-modal-header {
    cursor: grabbing;
  }

  .latex-grip {
    color: var(--muted);
    font-size: 14px;
  }

  .latex-title {
    flex: 1;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--muted);
  }

  .latex-close {
    background: transparent;
    border: none;
    color: var(--muted);
    font-size: 16px;
    cursor: pointer;
    padding: 4px 8px;
    border-radius: 6px;
  }

  .latex-close:hover {
    color: var(--text);
    background: rgba(255, 255, 255, 0.08);
  }

  .latex-modal-body {
    font-size: 26px;
    padding: 6px 0 4px;
  }

  .latex-modal-body :global(.katex-display) {
    margin: 0.35em 0;
  }

  .latex-src-row {
    margin-top: 14px;
    border-top: 1px solid var(--border-soft);
    padding-top: 10px;
    display: flex;
    gap: 12px;
    align-items: flex-start;
  }

  .latex-src {
    flex: 1;
    margin: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    white-space: pre-wrap;
    word-break: break-word;
    color: var(--muted);
    max-height: 120px;
  }

  .latex-copy {
    flex-shrink: 0;
    font-size: 13px;
    padding: 5px 12px;
  }
</style>
