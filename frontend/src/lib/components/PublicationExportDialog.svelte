<script lang="ts">
  import { saveBlob } from "../download";
  /**
   * "Publication figure" export: a print-styled copy of any figure (white
   * page, serif type) laid out at the physical size the user asks for, with a
   * live preview. See ../publicationFigure.ts for the restyling rules.
   */
  import Plotly from "plotly.js-dist-min";
  import { withoutWebGL } from "../webglFallback";
  import { createFocusTrap } from "../focus-trap";
  import AddToReportButton from "./AddToReportButton.svelte";
  import { figureBlock } from "../report/blocks";
  import type { ReportBlock, SourceRef } from "../report/model";
  import {
    DEFAULT_PUBLICATION_SETTINGS,
    PUBLICATION_FONTS,
    PUBLICATION_PRESETS,
    publicationFigure,
    publicationGeometry,
    setPngDpi,
    setSvgPhysicalSize,
    type LengthUnit,
    type PublicationSettings,
  } from "../publicationFigure";

  let {
    data,
    layout,
    title = "figure",
    reportSource,
    onclose,
  }: {
    data: unknown;
    layout: unknown;
    title?: string;
    /** Where the figure came from, recorded on the report block. */
    reportSource?: SourceRef;
    onclose: () => void;
  } = $props();

  const STORE_KEY = "publication-export-settings";

  function loadSettings(): PublicationSettings {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) return { ...DEFAULT_PUBLICATION_SETTINGS, ...(JSON.parse(raw) as Partial<PublicationSettings>) };
    } catch {
      /* storage unavailable: use the defaults */
    }
    return { ...DEFAULT_PUBLICATION_SETTINGS };
  }

  const s = $state<PublicationSettings>(loadSettings());
  let busy = $state<"" | "png" | "svg" | "jpeg">("");
  let error = $state("");
  let previewEl = $state<HTMLDivElement | undefined>(undefined);
  let stageEl = $state<HTMLDivElement | undefined>(undefined);
  let stageSize = $state({ w: 560, h: 420 });
  let dialogEl = $state<HTMLDivElement | undefined>(undefined);

  const LIMITS: Record<LengthUnit, { min: number; max: number; step: number }> = {
    mm: { min: 20, max: 1000, step: 1 },
    cm: { min: 2, max: 100, step: 0.1 },
    in: { min: 1, max: 40, step: 0.05 },
    px: { min: 200, max: 12000, step: 10 },
  };

  const valid = $derived(
    Number.isFinite(s.width) && Number.isFinite(s.height) && s.width > 0 && s.height > 0 &&
    s.width >= LIMITS[s.unit].min && s.width <= LIMITS[s.unit].max &&
    s.height >= LIMITS[s.unit].min && s.height <= LIMITS[s.unit].max,
  );
  const geometry = $derived(publicationGeometry(s));
  const megapixels = $derived((geometry.pixelWidth * geometry.pixelHeight) / 1e6);
  // Browsers refuse very large canvases; keep raster output inside that.
  const tooLarge = $derived(megapixels > 80 || geometry.pixelWidth > 16000 || geometry.pixelHeight > 16000);

  // Scale the true-size preview down (never up past 2x) to fit the stage.
  const previewScale = $derived(
    Math.min(2, (stageSize.w - 24) / geometry.cssWidth, (stageSize.h - 24) / geometry.cssHeight),
  );

  function changeUnit(next: LengthUnit) {
    if (next === s.unit) return;
    const inches = (v: number) =>
      s.unit === "mm" ? v / 25.4 : s.unit === "cm" ? v / 2.54 : s.unit === "in" ? v : v / s.dpi;
    const from = (inch: number) =>
      next === "mm" ? Math.round(inch * 25.4) :
      next === "cm" ? Math.round(inch * 25.4) / 10 :
      next === "in" ? Math.round(inch * 100) / 100 :
      Math.round(inch * s.dpi);
    const w = from(inches(s.width));
    const h = from(inches(s.height));
    s.unit = next;
    s.width = w;
    s.height = h;
  }

  function applyPreset(index: number) {
    const p = PUBLICATION_PRESETS[index];
    if (!p) return;
    s.unit = p.unit;
    s.width = p.width;
    s.height = p.height;
  }

  function num(e: Event): number {
    return Number((e.target as HTMLInputElement).value);
  }

  // Remember the last-used settings for the next figure.
  $effect(() => {
    const snapshot = JSON.stringify(s);
    try {
      localStorage.setItem(STORE_KEY, snapshot);
    } catch {
      /* ignore */
    }
  });

  // Live preview at the figure's real layout size.
  $effect(() => {
    if (!previewEl || !valid) return;
    const fig = publicationFigure(data, layout, s);
    try {
      const svg = withoutWebGL(fig.data, fig.layout);
      Plotly.react(previewEl, svg.data, svg.layout, { staticPlot: true, displayModeBar: false });
      error = "";
    } catch (e) {
      error = `Preview failed: ${e instanceof Error ? e.message : String(e)}`;
    }
  });

  $effect(() => {
    const node = previewEl;
    return () => {
      if (node) Plotly.purge(node);
    };
  });

  $effect(() => {
    if (!stageEl) return;
    const ro = new ResizeObserver(([entry]) => {
      stageSize = { w: entry.contentRect.width, h: entry.contentRect.height };
    });
    ro.observe(stageEl);
    return () => ro.disconnect();
  });

  $effect(() => {
    if (!dialogEl) return;
    const trap = createFocusTrap(dialogEl);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onclose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      trap.detach();
      window.removeEventListener("keydown", onKey);
    };
  });

  // Rendering on <body> escapes transformed/filtered ancestors that would
  // otherwise confine a position:fixed dialog to the figure's card.
  function portal(node: HTMLElement) {
    document.body.appendChild(node);
    return { destroy: () => node.remove() };
  }

  function fileBase(): string {
    const name = (title || "figure").replace(/<[^>]*>/g, "").replace(/[^\w-]+/g, "_").replace(/^_+|_+$/g, "");
    return `${name || "figure"}_${Math.round(s.width * 100) / 100}x${Math.round(s.height * 100) / 100}${s.unit}`;
  }

  function download(blob: Blob, filename: string): Promise<boolean> {
    return saveBlob(blob, filename);
  }

  function dataUrlBytes(dataUrl: string): Uint8Array {
    const b64 = dataUrl.slice(dataUrl.indexOf(",") + 1);
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  // A report section: the same print-sized figure as a 300-dpi PNG.
  async function buildReportBlocks(): Promise<ReportBlock[]> {
    const holder = document.createElement("div");
    holder.style.cssText = "position:fixed;left:-100000px;top:0;";
    document.body.appendChild(holder);
    try {
      const fig = publicationFigure(data, layout, s);
      const g = fig.geometry;
      const svg = withoutWebGL(fig.data, fig.layout);
      await Plotly.newPlot(holder, svg.data, svg.layout, { staticPlot: true });
      const url = await Plotly.toImage(holder, { format: "png", width: g.cssWidth, height: g.cssHeight, scale: g.scale });
      const bytes = setPngDpi(dataUrlBytes(url), s.dpi);
      let bin = "";
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      const caption = (title || "Figure").replace(/<[^>]*>/g, "");
      return [
        figureBlock({
          caption,
          png: btoa(bin),
          widthIn: g.widthIn,
          heightIn: g.heightIn,
          source: reportSource ?? { kind: "figure", label: caption },
        }),
      ];
    } finally {
      try {
        Plotly.purge(holder);
      } catch {
        /* ignore */
      }
      holder.remove();
    }
  }

  async function exportAs(format: "png" | "svg" | "jpeg") {
    if (!valid || busy) return;
    busy = format;
    error = "";
    // Draw off-screen at the exact layout size so the export never depends on
    // how the preview happens to be scaled.
    const holder = document.createElement("div");
    holder.style.cssText = "position:fixed;left:-100000px;top:0;";
    document.body.appendChild(holder);
    try {
      const fig = publicationFigure(data, layout, s);
      const g = fig.geometry;
      const svg = withoutWebGL(fig.data, fig.layout);
      await Plotly.newPlot(holder, svg.data, svg.layout, { staticPlot: true });
      const url = await Plotly.toImage(holder, {
        format,
        width: g.cssWidth,
        height: g.cssHeight,
        scale: format === "svg" ? 1 : g.scale,
      });
      if (format === "svg") {
        const raw = url.startsWith("data:image/svg+xml,")
          ? decodeURIComponent(url.slice("data:image/svg+xml,".length))
          : new TextDecoder().decode(dataUrlBytes(url));
        await download(
          new Blob([setSvgPhysicalSize(raw, g.widthIn, g.heightIn)], { type: "image/svg+xml" }),
          `${fileBase()}.svg`,
        );
      } else if (format === "png") {
        const bytes = setPngDpi(dataUrlBytes(url), s.dpi);
        await download(new Blob([bytes as BlobPart], { type: "image/png" }), `${fileBase()}_${s.dpi}dpi.png`);
      } else {
        await download(new Blob([dataUrlBytes(url) as BlobPart], { type: "image/jpeg" }), `${fileBase()}_${s.dpi}dpi.jpg`);
      }
    } catch (e) {
      error = `Export failed: ${e instanceof Error ? e.message : String(e)}`;
    } finally {
      try {
        Plotly.purge(holder);
      } catch {
        /* ignore */
      }
      holder.remove();
      busy = "";
    }
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="pub-overlay" use:portal onclick={(e) => { if (e.target === e.currentTarget) onclose(); }}>
  <div class="pub-dialog" role="dialog" aria-modal="true" aria-label="Publication figure export" bind:this={dialogEl}>
    <div class="pub-head">
      <h4>Publication figure</h4>
      <button class="pub-ghost" onclick={onclose}>Close</button>
    </div>

    <div class="pub-body">
      <div class="pub-form">
        <label class="pub-field">
          <span>Preset</span>
          <select onchange={(e) => { applyPreset(Number((e.target as HTMLSelectElement).value)); (e.target as HTMLSelectElement).value = ""; }}>
            <option value="">Choose a size…</option>
            {#each PUBLICATION_PRESETS as p, i (p.label)}
              <option value={i}>{p.label}</option>
            {/each}
          </select>
        </label>

        <div class="pub-pair">
          <label class="pub-field">
            <span>Width</span>
            <input type="number" min={LIMITS[s.unit].min} max={LIMITS[s.unit].max} step={LIMITS[s.unit].step}
              value={s.width} oninput={(e) => (s.width = num(e))} />
          </label>
          <label class="pub-field">
            <span>Height</span>
            <input type="number" min={LIMITS[s.unit].min} max={LIMITS[s.unit].max} step={LIMITS[s.unit].step}
              value={s.height} oninput={(e) => (s.height = num(e))} />
          </label>
          <label class="pub-field narrow">
            <span>Unit</span>
            <select value={s.unit} onchange={(e) => changeUnit((e.target as HTMLSelectElement).value as LengthUnit)}>
              <option value="mm">mm</option>
              <option value="cm">cm</option>
              <option value="in">in</option>
              <option value="px">px</option>
            </select>
          </label>
        </div>

        <div class="pub-pair">
          <label class="pub-field">
            <span>Resolution</span>
            <select value={String(s.dpi)} onchange={(e) => (s.dpi = Number((e.target as HTMLSelectElement).value))}>
              <option value="150">150 dpi (draft)</option>
              <option value="300">300 dpi (print)</option>
              <option value="600">600 dpi (line art)</option>
              <option value="1200">1200 dpi</option>
            </select>
          </label>
          <label class="pub-field">
            <span>Text size</span>
            <select
              value={s.fontPt === null ? "auto" : String(s.fontPt)}
              onchange={(e) => {
                const v = (e.target as HTMLSelectElement).value;
                s.fontPt = v === "auto" ? null : Number(v);
              }}
            >
              <option value="auto">Auto ({publicationGeometry({ ...s, fontPt: null }).fontPt} pt)</option>
              {#each [6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 24] as pt (pt)}
                <option value={String(pt)}>{pt} pt</option>
              {/each}
            </select>
          </label>
        </div>

        <label class="pub-field">
          <span>Typeface</span>
          <select value={s.fontFamily} onchange={(e) => (s.fontFamily = (e.target as HTMLSelectElement).value)}>
            {#each PUBLICATION_FONTS as f (f.label)}
              <option value={f.family}>{f.label}</option>
            {/each}
          </select>
        </label>

        <label class="pub-check">
          <input type="checkbox" checked={s.includeTitle}
            onchange={(e) => (s.includeTitle = (e.target as HTMLInputElement).checked)} />
          <span>Include the title <small>(leave off if the caption carries it)</small></span>
        </label>

        <div class="pub-summary">
          {#if !valid}
            <span class="pub-warn">
              Enter a width and height between {LIMITS[s.unit].min} and {LIMITS[s.unit].max} {s.unit}.
            </span>
          {:else}
            <div>
              Prints at <b>{(geometry.widthIn * 25.4).toFixed(0)} × {(geometry.heightIn * 25.4).toFixed(0)} mm</b>
              with <b>{geometry.fontPt} pt</b> text.
            </div>
            <div>PNG / JPEG: {geometry.pixelWidth.toLocaleString()} × {geometry.pixelHeight.toLocaleString()} px at {s.dpi} dpi.</div>
            {#if tooLarge}
              <span class="pub-warn">Too large for an image file. Lower the resolution, or export SVG (vector, any size).</span>
            {/if}
          {/if}
        </div>

        {#if error}<div class="pub-warn">{error}</div>{/if}

        <div class="pub-actions">
          <button class="pub-primary" disabled={!valid || !!busy || tooLarge} onclick={() => exportAs("png")}>
            {busy === "png" ? "Saving…" : "Save PNG"}
          </button>
          <button class="pub-primary alt" disabled={!valid || !!busy} onclick={() => exportAs("svg")}>
            {busy === "svg" ? "Saving…" : "Save SVG"}
          </button>
          <button class="pub-ghost" disabled={!valid || !!busy || tooLarge} onclick={() => exportAs("jpeg")}>
            {busy === "jpeg" ? "Saving…" : "JPEG"}
          </button>
          <AddToReportButton small={false} build={buildReportBlocks} disabled={!valid || !!busy || tooLarge} />
        </div>
        <p class="pub-note">
          SVG is vector: it stays sharp at any size and its text remains editable.
          The app's own colours are kept; only what was styled for the dark screen is changed.
        </p>
      </div>

      <div class="pub-stage" bind:this={stageEl}>
        {#if valid}
          <div
            class="pub-sheet"
            style={`width:${geometry.cssWidth * previewScale}px;height:${geometry.cssHeight * previewScale}px;`}
          >
            <div
              bind:this={previewEl}
              style={`width:${geometry.cssWidth}px;height:${geometry.cssHeight}px;transform:scale(${previewScale});transform-origin:0 0;`}
            ></div>
          </div>
          <div class="pub-zoom">Preview at {Math.round(previewScale * 100)}% of print size</div>
        {/if}
      </div>
    </div>
  </div>
</div>

<style>
  .pub-overlay {
    position: fixed;
    inset: 0;
    z-index: 2100;
    display: grid;
    place-items: center;
    background: rgba(10, 11, 15, 0.72);
    -webkit-backdrop-filter: blur(14px);
    backdrop-filter: blur(14px);
    padding-top: var(--chrome-top, 0px);
  }
  .pub-dialog {
    width: min(1080px, 94vw);
    height: min(680px, 90vh);
    display: flex;
    flex-direction: column;
    border-radius: 12px;
    background: rgba(24, 27, 36, 0.97);
    border: 1px solid var(--border-soft);
    box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
    color: var(--text);
    overflow: hidden;
  }
  .pub-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 14px;
    border-bottom: 1px solid var(--border-soft);
  }
  .pub-head h4 {
    margin: 0;
    font-size: 14px;
  }
  .pub-body {
    flex: 1;
    min-height: 0;
    display: flex;
  }
  .pub-form {
    width: 320px;
    flex-shrink: 0;
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    overflow-y: auto;
    border-right: 1px solid var(--border-soft);
  }
  .pub-pair .pub-field {
    flex: 1;
  }
  .pub-field {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .pub-field.narrow {
    flex: 0 0 64px;
  }
  .pub-field > span {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--muted);
  }
  .pub-field input,
  .pub-field select {
    width: 100%;
    box-sizing: border-box;
    padding: 6px 8px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 13px;
  }
  .pub-pair {
    display: flex;
    gap: 8px;
  }
  .pub-check {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-size: 13px;
  }
  .pub-check input {
    margin-top: 3px;
    accent-color: #4da3ff;
  }
  .pub-check small {
    color: var(--muted);
  }
  .pub-summary {
    padding: 9px 11px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid var(--border-soft);
    font-size: 12px;
    line-height: 1.5;
  }
  .pub-warn {
    color: #ffb86b;
    font-size: 12px;
  }
  /* Buttons keep their labels on one line; when the panel is narrow the
     extra ones move to a second row. */
  .pub-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .pub-actions :global(button) {
    white-space: nowrap;
  }
  .pub-primary {
    flex: 1;
    padding: 8px 10px;
    border: none;
    border-radius: 8px;
    background: linear-gradient(135deg, #4da3ff, #7a6bff);
    color: #fff;
    font-weight: 600;
    font-size: 13px;
    cursor: pointer;
  }
  .pub-primary.alt {
    background: rgba(77, 163, 255, 0.18);
    border: 1px solid rgba(77, 163, 255, 0.45);
  }
  .pub-ghost {
    padding: 6px 12px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    color: var(--text);
    font-size: 12px;
    cursor: pointer;
  }
  .pub-primary:disabled,
  .pub-ghost:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
  .pub-note {
    margin: 0;
    font-size: 11px;
    line-height: 1.45;
    color: var(--muted);
  }
  .pub-stage {
    flex: 1;
    min-width: 0;
    position: relative;
    display: grid;
    place-items: center;
    overflow: hidden;
    background:
      repeating-conic-gradient(rgba(255, 255, 255, 0.035) 0% 25%, transparent 0% 50%) 0 0 / 22px 22px;
  }
  .pub-sheet {
    background: #fff;
    box-shadow: 0 6px 30px rgba(0, 0, 0, 0.5);
    overflow: hidden;
  }
  .pub-zoom {
    position: absolute;
    bottom: 8px;
    right: 12px;
    font-size: 11px;
    color: var(--muted);
  }
  @media (max-width: 760px) {
    .pub-body {
      flex-direction: column;
    }
    .pub-form {
      width: auto;
      border-right: none;
      border-bottom: 1px solid var(--border-soft);
      max-height: 55%;
    }
  }
</style>
