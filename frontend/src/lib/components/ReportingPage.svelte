<script lang="ts">
  // The report builder: tables, figures, headings and text on pages, exported to
  // Word, PDF, HTML, Markdown, LaTeX and PowerPoint from one layout
  // (lib/report/render.ts). The report is saved in the project.
  import { activeDatasetId, currentPage, numberStyle, openDatasetPicker, runs } from "../stores";
  import type { Block, TestInfo } from "../types";
  import { rFile } from "../api";
  import { downloadBase64 } from "../download";
  import { downloadText, tableToCsv } from "../tableUtils";
  import { collectCitations, noteText, numbering, PAGE_SIZES, type PageSetup, type TemplateId } from "../report/model";
  import {
    reportHtml,
    reportLatex,
    reportMarkdown,
    reportPayload,
    reportTables,
    TEMPLATES,
  } from "../report/render";
  import {
    clearBlocks,
    history,
    redo,
    report,
    reportSyncError,
    setPage,
    setTemplate,
    setTitle,
    undo,
  } from "../report/store";
  import NumberStyleSelect from "./NumberStyleSelect.svelte";
  import GenericDialog from "./dialogs/GenericDialog.svelte";
  import ReportCanvas from "./report/ReportCanvas.svelte";
  import ReportSources from "./report/ReportSources.svelte";

  let status = $state<{ kind: "ok" | "err"; text: string } | null>(null);
  let busy = $state(false);
  let activeTest = $state<TestInfo | null>(null);
  let selectedId = $state<string | null>(null);
  let exportOpen = $state(false);
  let pageOpen = $state(false);
  let confirmClear = $state(false);

  const doc = $derived($report);
  const hasContent = $derived(doc.blocks.length > 0);
  const tableCount = $derived(doc.blocks.filter((b) => b.kind === "table").length);

  function say(kind: "ok" | "err", text: string) {
    status = { kind, text };
  }

  function fileBase(): string {
    return doc.title.trim().replace(/[^\w-]+/g, "_").replace(/^_+|_+$/g, "") || "report";
  }

  async function exportOffice(format: "docx" | "pptx") {
    exportOpen = false;
    busy = true;
    status = null;
    try {
      const res = await rFile("export_report", {
        format,
        filename: `${fileBase()}.${format}`,
        ...reportPayload(doc, $numberStyle),
      });
      await downloadBase64(res.filename, res.mime, res.base64);
    } catch (e) {
      say("err", String(e));
    } finally {
      busy = false;
    }
  }

  function exportHtml() {
    exportOpen = false;
    downloadText(`${fileBase()}.html`, reportHtml(doc, $numberStyle, "file"), "text/html").catch((e) => say("err", String(e)));
  }

  function exportMarkdown() {
    exportOpen = false;
    downloadText(`${fileBase()}.md`, reportMarkdown(doc, $numberStyle), "text/markdown").catch((e) => say("err", String(e)));
  }

  async function exportLatex() {
    exportOpen = false;
    // One save dialog at a time: the .tex, then each figure it refers to, to
    // be saved next to it. Cancelling any dialog stops the rest.
    try {
      const { tex, figures } = reportLatex(doc, $numberStyle);
      if (!(await downloadText(`${fileBase()}.tex`, tex, "application/x-tex"))) return;
      for (const f of figures) {
        if (!(await downloadBase64(f.name, "image/png", f.png))) return;
      }
    } catch (e) {
      say("err", String(e));
    }
  }

  async function exportCsvs() {
    exportOpen = false;
    // One save dialog per table, in order; cancelling one stops the rest.
    try {
      for (const { label, block } of reportTables(doc)) {
        const name = `${label.replace(/\s+/g, "_")}_${block.caption.replace(/[^\w-]+/g, "_")}.csv`.replace(/_+/g, "_");
        const csv = tableToCsv({ title: block.caption, columns: block.columns, data: block.rows, cells: block.cells });
        if (!(await downloadText(name, csv))) return;
      }
    } catch (e) {
      say("err", String(e));
    }
  }

  /** Print the paged report from a hidden frame (works in the desktop app and browsers): Save as PDF there. */
  function printPdf() {
    exportOpen = false;
    const frame = document.createElement("iframe");
    frame.setAttribute("aria-hidden", "true");
    frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden";
    frame.srcdoc = reportHtml(doc, $numberStyle, "print");
    frame.onload = () => {
      const w = frame.contentWindow;
      if (!w) {
        say("err", "Could not open the print view; export HTML and print it from a browser instead.");
        frame.remove();
        return;
      }
      w.addEventListener("afterprint", () => setTimeout(() => frame.remove(), 500));
      w.focus();
      w.print();
      // Some engines never fire afterprint; tidy up eventually either way.
      setTimeout(() => frame.remove(), 120_000);
    };
    document.body.appendChild(frame);
  }

  function saveToOutput() {
    exportOpen = false;
    const nums = numbering(doc.blocks);
    // Tables keep their raw values (the Output page formats them); figures their PNG.
    const blocks: Block[] = [];
    for (const b of doc.blocks) {
      if (b.kind === "heading" && b.text.trim()) blocks.push({ type: "text", content: `**${b.text.trim()}**` } as Block);
      else if (b.kind === "text" && b.text.trim()) blocks.push({ type: "text", content: b.text } as Block);
      else if (b.kind === "table") {
        blocks.push({
          type: "table", title: `${nums.get(b.id)}. ${b.caption}`, columns: b.columns, data: b.rows,
          ...(b.cells ? { cells: b.cells } : {}),
          footnote: noteText(b) || null,
        } as Block);
      } else if (b.kind === "figure") {
        blocks.push({ type: "image", title: `${nums.get(b.id)}. ${b.caption}`, base64: b.png, mime: "image/png", caption: noteText(b) || null } as Block);
      }
    }
    const title = doc.title.trim() || "Report";
    runs.update((r) => [
      ...r,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        ts: Date.now(), title, datasetId: $activeDatasetId ?? "", testId: "publication_report", params: {},
        result: { test_id: "publication_report", title, dataset_id: $activeDatasetId, blocks,
                  citations: collectCitations(doc.blocks), steps: [] },
      },
    ]);
    currentPage.set("output");
  }

  function doClear() {
    clearBlocks();
    selectedId = null;
    confirmClear = false;
    say("ok", "The report was cleared. Undo (Ctrl+Z) brings it back.");
  }

  function onKey(e: KeyboardEvent) {
    const t = e.target as HTMLElement | null;
    if (t?.closest("input, textarea, select, [contenteditable='true']")) return;
    const mod = e.ctrlKey || e.metaKey;
    if (!mod) return;
    const k = e.key.toLowerCase();
    if (k === "z" && !e.shiftKey) {
      e.preventDefault();
      undo();
    } else if ((k === "z" && e.shiftKey) || k === "y") {
      e.preventDefault();
      redo();
    }
  }

  function onMenuKey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      exportOpen = false;
      pageOpen = false;
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="reporting">
  <header class="head">
    <div class="title-block">
      <h2>Report</h2>
      <input class="report-title" value={doc.title} oninput={(e) => setTitle(e.currentTarget.value)}
        placeholder="Report title" aria-label="Report title" />
    </div>
    <div class="actions" role="toolbar" aria-label="Report" tabindex="-1" onkeydown={onMenuKey}>
      <button class="ghost small" onclick={undo} disabled={!$history.canUndo} title="Undo (Ctrl+Z)">Undo</button>
      <button class="ghost small" onclick={redo} disabled={!$history.canRedo} title="Redo (Ctrl+Y)">Redo</button>
      <label class="tpl" title={TEMPLATES[doc.templateId].hint}>
        <span>Template</span>
        <select value={doc.templateId} onchange={(e) => setTemplate(e.currentTarget.value as TemplateId)}>
          {#each Object.values(TEMPLATES) as t (t.id)}<option value={t.id}>{t.label}</option>{/each}
        </select>
      </label>
      <NumberStyleSelect />
      <div class="menu-wrap">
        <button class="ghost small" aria-expanded={pageOpen} onclick={() => { pageOpen = !pageOpen; exportOpen = false; }}>Page setup</button>
        {#if pageOpen}
          <div class="menu page-menu" role="dialog" aria-label="Page setup">
            <label><span>Paper</span>
              <select value={doc.page.size} onchange={(e) => setPage({ size: e.currentTarget.value as PageSetup["size"] })}>
                {#each Object.entries(PAGE_SIZES) as [v, s] (v)}<option value={v}>{s.label}</option>{/each}
              </select>
            </label>
            <label><span>Orientation</span>
              <select value={doc.page.orientation} onchange={(e) => setPage({ orientation: e.currentTarget.value as PageSetup["orientation"] })}>
                <option value="portrait">Portrait</option>
                <option value="landscape">Landscape</option>
              </select>
            </label>
            <label><span>Margins (in)</span>
              <input type="number" min="0.4" max="2" step="0.05" value={doc.page.marginIn}
                onchange={(e) => { const v = Number(e.currentTarget.value); if (v >= 0.4 && v <= 2) setPage({ marginIn: v }); }} />
            </label>
            <label class="check"><input type="checkbox" checked={doc.page.pageNumbers}
              onchange={(e) => setPage({ pageNumbers: e.currentTarget.checked })} /><span>Page numbers</span></label>
            <p class="menu-hint">Wide tables can also be printed on their own landscape page (select the table).</p>
          </div>
        {/if}
      </div>
      <button class="ghost small" onclick={() => openDatasetPicker("r_summary_table")}>Choose dataset</button>
      <div class="menu-wrap">
        <button class="primary small" aria-expanded={exportOpen} disabled={busy || !hasContent}
          onclick={() => { exportOpen = !exportOpen; pageOpen = false; }}>{busy ? "Exporting…" : "Export ▾"}</button>
        {#if exportOpen}
          <div class="menu" role="menu" aria-label="Export">
            <button role="menuitem" onclick={() => exportOffice("docx")}>Word (.docx)</button>
            <button role="menuitem" onclick={printPdf} title="Opens the print dialog with the paged report; choose Save as PDF">PDF (print)…</button>
            <button role="menuitem" onclick={exportHtml}>HTML</button>
            <button role="menuitem" onclick={exportMarkdown}>Markdown</button>
            <button role="menuitem" onclick={exportLatex}>LaTeX</button>
            <button role="menuitem" onclick={() => exportOffice("pptx")}>PowerPoint (a slide per table)</button>
            <button role="menuitem" onclick={exportCsvs} disabled={!tableCount}>Tables as CSV ({tableCount})</button>
            <hr />
            <button role="menuitem" onclick={saveToOutput}>Save to Output</button>
          </div>
        {/if}
      </div>
      {#if confirmClear}
        <span class="confirm">Remove every block?
          <button class="ghost small danger" onclick={doClear}>Clear</button>
          <button class="ghost small" onclick={() => (confirmClear = false)}>Keep</button>
        </span>
      {:else}
        <button class="ghost small" onclick={() => (confirmClear = true)} disabled={!hasContent}>Clear</button>
      {/if}
    </div>
  </header>

  {#if !$activeDatasetId}
    <div class="banner info">Select a dataset on the <strong>Data</strong> page to generate tables here.</div>
  {/if}
  {#if $reportSyncError}
    <div class="banner err">The report could not be saved: {$reportSyncError}. Changes are kept in this window and saved when the engine answers.</div>
  {/if}
  {#if status}
    <div class="banner {status.kind}" role="status">
      {status.text}
      <button class="ghost tiny" aria-label="Dismiss" onclick={() => (status = null)}>×</button>
    </div>
  {/if}

  <div class="layout">
    <ReportSources onConfigure={(t) => (activeTest = t)} onStatus={say} />

    <section class="workspace">
      {#if activeTest}
        <div class="dialog-wrap">
          <div class="dialog-head">
            <strong>Configure: {activeTest.name}</strong>
            <button class="ghost small" onclick={() => (activeTest = null)}>Close</button>
          </div>
          <GenericDialog test={activeTest} datasetId={$activeDatasetId ?? ""} captureTarget="report" />
        </div>
      {/if}
      <ReportCanvas bind:selectedId />
    </section>
  </div>
</div>

<style>
  .reporting { display: flex; flex-direction: column; gap: 14px; padding: 4px 2px 40px; }
  .head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
  .title-block { display: flex; flex-direction: column; gap: 6px; }
  .head h2 { margin: 0; }
  .report-title {
    background: rgba(20, 21, 28, 0.7);
    border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 7px 10px; color: var(--text); font-size: 14px; min-width: 280px;
  }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .small { font-size: 12px; padding: 5px 10px; }
  .tiny { padding: 0 6px; margin-left: 8px; }
  .tpl { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--muted); }
  .tpl select, .page-menu select, .page-menu input {
    background: rgba(20, 21, 28, 0.7); border: 1px solid var(--border-soft);
    border-radius: 7px; padding: 4px 7px; color: var(--text); font-size: 12.5px;
  }
  .menu-wrap { position: relative; }
  .menu {
    position: absolute; right: 0; top: calc(100% + 4px); z-index: 20; min-width: 220px;
    background: #20222b; border: 1px solid var(--border-soft); border-radius: 8px; padding: 4px;
    display: flex; flex-direction: column; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
  }
  .menu > button {
    text-align: left; background: none; border: 0; color: var(--text); padding: 7px 10px; border-radius: 6px; font-size: 13px;
  }
  .menu > button:hover:not(:disabled) { background: rgba(255, 255, 255, 0.08); }
  .menu > button:disabled { opacity: 0.45; }
  .menu hr { border: 0; border-top: 1px solid var(--border-soft); margin: 4px 0; width: 100%; }
  .page-menu { padding: 10px; gap: 8px; min-width: 240px; }
  .page-menu label { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-size: 12.5px; color: var(--muted); }
  .page-menu input[type="number"] { width: 80px; }
  .page-menu .check { justify-content: flex-start; color: var(--text); }
  .menu-hint { margin: 0; font-size: 11.5px; color: var(--muted); }
  .confirm { display: inline-flex; gap: 6px; align-items: center; font-size: 12.5px; }
  .danger { color: #ff8a80; }
  .layout { display: grid; grid-template-columns: 340px minmax(0, 1fr); gap: 16px; align-items: start; }
  @media (max-width: 1100px) { .layout { grid-template-columns: 1fr; } }
  .workspace { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .dialog-wrap { border: 1px solid var(--accent); border-radius: var(--radius); padding: 12px; }
  .dialog-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
  .banner { padding: 10px 14px; border-radius: var(--radius); border: 1px solid var(--border-soft); font-size: 13px; }
  .banner.info { background: rgba(76,120,168,0.1); border-color: rgba(76,120,168,0.35); }
  .banner.err { background: rgba(228,87,86,0.1); border-color: rgba(228,87,86,0.4); }
  .banner.ok { background: rgba(84,162,75,0.1); border-color: rgba(84,162,75,0.35); }
</style>
