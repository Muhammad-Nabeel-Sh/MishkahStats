<script lang="ts">
  import { activeDatasetId, dataFloatOpen } from "../stores";
  import { getWindow, getVariables, type DatasetWindow } from "../api";

  let pos = $state({ x: 140, y: 120 });
  let size = $state({ w: 600, h: 400 });
  let win = $state<DatasetWindow | null>(null);
  let labels = $state<Record<string, string>>({});
  let loading = $state(false);
  let err = $state<string | null>(null);
  let limit = $state(300);

  // Restore the last position/size.
  $effect(() => {
    try {
      const saved = localStorage.getItem("statsdesk.datafloat");
      if (saved) {
        const p = JSON.parse(saved);
        if (p.pos) pos = p.pos;
        if (p.size) size = p.size;
      }
    } catch {
      /* ignore */
    }
  });

  function persist() {
    try {
      localStorage.setItem("statsdesk.datafloat", JSON.stringify({ pos, size }));
    } catch {
      /* ignore */
    }
  }

  async function load() {
    const id = $activeDatasetId;
    if (!id) {
      win = null;
      return;
    }
    loading = true;
    err = null;
    try {
      const [w, vars] = await Promise.all([
        getWindow(id, limit, 0),
        getVariables(id).catch(() => []),
      ]);
      win = w;
      labels = Object.fromEntries(vars.map((v) => [v.name, v.label || v.name]));
    } catch (e) {
      err = String(e);
    } finally {
      loading = false;
    }
  }

  // Reload whenever the window is shown, the dataset changes, or the row cap changes.
  $effect(() => {
    const open = $dataFloatOpen;
    const id = $activeDatasetId;
    limit; // tracked so changing the row cap reloads
    if (open && id) void load();
  });

  // ── drag ──────────────────────────────────────────────────────────────
  let drag: { dx: number; dy: number } | null = null;
  function startDrag(e: PointerEvent) {
    if ((e.target as HTMLElement).closest("button, select, input")) return;
    drag = { dx: e.clientX - pos.x, dy: e.clientY - pos.y };
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  }
  function onDrag(e: PointerEvent) {
    if (!drag) return;
    pos = {
      x: Math.max(0, Math.min(window.innerWidth - 80, e.clientX - drag.dx)),
      y: Math.max(0, Math.min(window.innerHeight - 40, e.clientY - drag.dy)),
    };
  }
  function endDrag() {
    if (drag) {
      drag = null;
      persist();
    }
  }

  // ── resize ────────────────────────────────────────────────────────────
  let rs: { x: number; y: number; w: number; h: number } | null = null;
  function startResize(e: PointerEvent) {
    e.stopPropagation();
    rs = { x: e.clientX, y: e.clientY, w: size.w, h: size.h };
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  }
  function onResize(e: PointerEvent) {
    if (!rs) return;
    size = {
      w: Math.max(320, rs.w + e.clientX - rs.x),
      h: Math.max(200, rs.h + e.clientY - rs.y),
    };
  }
  function endResize() {
    if (rs) {
      rs = null;
      persist();
    }
  }
</script>

<div
  class="float-win"
  style="left: {pos.x}px; top: {pos.y}px; width: {size.w}px; height: {size.h}px;"
  role="dialog"
  aria-label="Floating dataset viewer"
>
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="fw-head"
    onpointerdown={startDrag}
    onpointermove={onDrag}
    onpointerup={endDrag}
    onpointercancel={endDrag}
  >
    <span class="fw-title">Data: {$activeDatasetId ?? "none"}</span>
    <span class="muted">
      {win ? `${win.total} rows · ${win.columns.length} cols` : ""}
    </span>
    <div class="spacer"></div>
    <select class="fw-limit" bind:value={limit} onchange={load} aria-label="Rows to show">
      <option value={100}>100</option>
      <option value={300}>300</option>
      <option value={1000}>1000</option>
    </select>
    <button class="ghost small" onclick={load} title="Refresh">↻</button>
    <button class="ghost small" onclick={() => dataFloatOpen.set(false)} title="Close">✕</button>
  </div>

  <div class="fw-body">
    {#if err}
      <div class="sec sec-error">{err}</div>
    {:else if loading}
      <p class="muted">Loading…</p>
    {:else if !win}
      <p class="muted">No active dataset. Open one from the Data page.</p>
    {:else}
      <table class="fw-table">
        <thead>
          <tr>
            {#each win.columns as c (c)}
              <th title={c}>{labels[c] ?? c}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each win.rows as row, i (i)}
            <tr>
              {#each row as cell, j (j)}
                <td>{cell == null ? "∅" : String(cell)}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </div>

  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="fw-grip"
    title="Resize"
    onpointerdown={startResize}
    onpointermove={onResize}
    onpointerup={endResize}
    onpointercancel={endResize}
  ></div>
</div>

<style>
  .float-win {
    position: fixed;
    z-index: 900;
    display: flex;
    flex-direction: column;
    background: rgba(30, 32, 42, 0.92);
    -webkit-backdrop-filter: blur(18px) saturate(140%);
    backdrop-filter: blur(18px) saturate(140%);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.55);
    color: var(--text);
    color-scheme: dark;
    overflow: hidden;
    resize: none;
  }
  .fw-head {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 10px;
    cursor: move;
    border-bottom: 1px solid rgba(255, 255, 255, 0.09);
    user-select: none;
  }
  .fw-title {
    font-weight: 600;
    font-size: 13px;
  }
  .fw-limit {
    width: auto;
    padding: 2px 8px;
  }
  .spacer {
    flex: 1;
  }
  .fw-body {
    flex: 1;
    overflow: auto;
    min-height: 0;
  }
  .fw-table {
    border-collapse: collapse;
    font-size: 12.5px;
    white-space: nowrap;
  }
  .fw-table th {
    position: sticky;
    top: 0;
    z-index: 1;
    text-align: left;
    background: rgba(30, 32, 42, 0.98);
    border-bottom: 2px solid rgba(255, 255, 255, 0.18);
    padding: 5px 12px 5px 8px;
    font-weight: 600;
  }
  .fw-table td {
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
    padding: 4px 12px 4px 8px;
    max-width: 280px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fw-table tbody tr:hover td {
    background: rgba(255, 255, 255, 0.04);
  }
  .fw-grip {
    position: absolute;
    right: 0;
    bottom: 0;
    width: 18px;
    height: 18px;
    cursor: nwse-resize;
    background: linear-gradient(
      135deg,
      transparent 50%,
      rgba(255, 255, 255, 0.35) 50%
    );
    border-bottom-right-radius: 12px;
  }
  .muted {
    color: var(--muted);
    font-size: 11px;
  }
  .small {
    padding: 3px 8px;
    font-size: 12px;
  }
</style>
