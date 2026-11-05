<script lang="ts">
  import { onMount } from "svelte";
  import {
    activeDatasetId,
    clearReport,
    currentPage,
    moveReportSection,
    removeReportSection,
    reportSections,
    runs,
    updateReportSection,
    addReportSection,
    openDatasetPicker,
    numberStyle,
  } from "../stores";
  import type { ReportSection } from "../stores";
  import type { DatasetMeta, TestInfo } from "../types";
  import { analyze, getMeta, getTests, rFile } from "../api";
  import { downloadBase64 } from "../download";
  import {
    addResultTablesToReport,
    downloadText,
    formatCell,
    tableText,
    tableToCsv,
    type TableLike,
  } from "../tableUtils";
  import InlineText from "./InlineText.svelte";
  import NumberStyleSelect from "./NumberStyleSelect.svelte";
  import GenericDialog from "./dialogs/GenericDialog.svelte";

  /** A report section as a table (its cells are raw values). */
  function sectionTable(s: ReportSection): TableLike {
    return { title: s.title, columns: s.columns, data: s.rows, cells: s.cells };
  }

  type SourceTab = "curated" | "analysis" | "output";
  type CuratedMode =
    | "summary_table"
    | "cross_table"
    | "continuous_table"
    | "univariate_regression"
    | "regression_table"
    | "survival_table";

  let sourceTab = $state<SourceTab>("curated");
  let meta = $state<DatasetMeta | null>(null);
  let loadError = $state("");
  let reportTitle = $state("Report");
  let status = $state("");
  let error = $state("");
  let busy = $state(false);

  // Curated table controls
  let curatedMode = $state<CuratedMode>("summary_table");
  let selectedVars = $state<string[]>([]);
  let groupVar = $state("");
  let rowVar = $state("");
  let colVar = $state("");
  let byVar = $state("");
  let percent = $state("column");
  let modelType = $state("logistic");
  let outcomeVar = $state("");
  let timeVar = $state("");
  let statusVar = $state("");
  // summary_table options
  let optAddP = $state(true);
  let optOverall = $state(false);
  let optN = $state(false);
  let optCi = $state(false);
  let optDifference = $state(false);
  let optQ = $state(false);
  let testKind = $state("auto");
  let missingKind = $state("ifany");

  // Analysis picker
  let tests = $state<TestInfo[]>([]);
  let testQuery = $state("");
  let activeTest = $state<TestInfo | null>(null);

  const variables = $derived(meta?.variables ?? []);
  const groupedTests = $derived.by(() => {
    const q = testQuery.trim().toLowerCase();
    const filtered = tests.filter(
      (t) => !q || t.name.toLowerCase().includes(q) || t.id.toLowerCase().includes(q),
    );
    const byGroup: Record<string, TestInfo[]> = {};
    for (const t of filtered) (byGroup[t.group] ??= []).push(t);
    return Object.entries(byGroup).sort((a, b) => a[0].localeCompare(b[0]));
  });

  async function loadMeta(id: string | null) {
    meta = null;
    loadError = "";
    selectedVars = [];
    if (!id) return;
    try {
      meta = await getMeta(id);
    } catch (e) {
      loadError = String(e);
    }
  }

  $effect(() => {
    void loadMeta($activeDatasetId);
  });

  function toggleVar(name: string) {
    selectedVars = selectedVars.includes(name)
      ? selectedVars.filter((n) => n !== name)
      : [...selectedVars, name];
  }

  function curatedParams(): Record<string, unknown> | null {
    if (curatedMode === "summary_table") {
      if (!selectedVars.length) {
        error = "Select at least one variable.";
        return null;
      }
      const p: Record<string, unknown> = {
        variables: selectedVars,
        add_p: optAddP,
        add_overall: optOverall,
        add_n: optN,
        add_ci: optCi,
        add_difference: optDifference,
        add_q: optQ,
        test: testKind,
        missing: missingKind,
      };
      if (groupVar) p.strata = groupVar;
      return p;
    }
    if (curatedMode === "cross_table") {
      if (!rowVar || !colVar) {
        error = "Select a row and a column variable.";
        return null;
      }
      return { row: rowVar, column: colVar, percent, add_p: optAddP };
    }
    if (curatedMode === "continuous_table") {
      if (!outcomeVar || !byVar) {
        error = "Select a continuous outcome and a grouping variable.";
        return null;
      }
      return { outcome: outcomeVar, by: byVar, add_p: optAddP };
    }
    if (curatedMode === "survival_table") {
      if (!timeVar || !statusVar) {
        error = "Survival tables need a time and an event-status variable.";
        return null;
      }
      const p: Record<string, unknown> = { time: timeVar, status: statusVar };
      if (groupVar) p.group = groupVar;
      return p;
    }
    // regression / univariate
    if (!selectedVars.length) {
      error = "Select at least one predictor.";
      return null;
    }
    if (modelType === "cox") {
      if (!timeVar || !statusVar) {
        error = "Cox models need a time and an event-status variable.";
        return null;
      }
      return { model_type: modelType, predictors: selectedVars, time: timeVar, status: statusVar };
    }
    if (!outcomeVar) {
      error = "Select an outcome variable.";
      return null;
    }
    return { model_type: modelType, predictors: selectedVars, outcome: outcomeVar };
  }

  async function generateCurated() {
    error = "";
    status = "";
    if (!meta) {
      error = "Load a dataset on the Data page first.";
      return;
    }
    const params = curatedParams();
    if (!params) return;
    busy = true;
    try {
      const result = await analyze({
        test_id: `r_${curatedMode}`,
        dataset_id: meta.id,
        params,
      });
      const n = addResultTablesToReport(result, `curated:${curatedMode}`);
      status = n ? `Added ${n} table${n === 1 ? "" : "s"} to the report.` : "No tables produced.";
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  function addRunTables(run: (typeof $runs)[number]) {
    const n = addResultTablesToReport(run.result, `output:${run.testId}`);
    status = n ? `Added ${n} table${n === 1 ? "" : "s"} from "${run.title}".` : "No tables in that run.";
  }

  function buildReportPayload() {
    return {
      title: reportTitle,
      // Word/PowerPoint get the cells as displayed, in the chosen number style.
      sections: $reportSections.map((s) => {
        const [columns, ...rows] = tableText(sectionTable(s), $numberStyle);
        return { title: s.title, text: s.note ?? "", table: { columns, rows } };
      }),
    };
  }

  async function exportReport(format: "docx" | "pptx") {
    if (!$reportSections.length) {
      error = "Add at least one table to the report first.";
      return;
    }
    error = "";
    busy = true;
    try {
      const res = await rFile("export_report", {
        format,
        ...buildReportPayload(),
        filename: `${reportTitle.replace(/[^\w-]+/g, "_") || "report"}.${format}`,
      });
      downloadBase64(res.filename, res.mime, res.base64);
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  function saveToOutput() {
    if (!$reportSections.length) {
      error = "Add at least one table to the report first.";
      return;
    }
    const blocks: unknown[] = [];
    for (const s of $reportSections) {
      if (s.note) blocks.push({ type: "text", content: `**${s.title}** — ${s.note}` });
      blocks.push({
        type: "table",
        title: s.title,
        columns: s.columns,
        data: s.rows,
        ...(s.cells ? { cells: s.cells } : {}),
        footnote: null,
        style: "apa",
      });
    }
    const result = {
      test_id: "publication_report",
      title: reportTitle,
      dataset_id: $activeDatasetId,
      blocks,
      citations: [],
      steps: [],
    };
    runs.update((r) => [
      ...r,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        ts: Date.now(),
        title: reportTitle,
        datasetId: $activeDatasetId ?? "",
        testId: "publication_report",
        params: {},
        result,
      },
    ]);
    currentPage.set("output");
  }

  function exportReportHtml() {
    if (!$reportSections.length) {
      error = "Add at least one table to the report first.";
      return;
    }
    const esc = (s: string) =>
      s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const parts = [
      "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>" +
        esc(reportTitle) +
        "</title><style>",
      "body{font-family:sans-serif;background:#0e1117;color:#fafafa;padding:28px;font-size:14px}",
      "h1{margin:0 0 6px}h2{margin:26px 0 6px;font-size:16px}",
      ".note{color:#a3a8b8;font-size:13px;margin:0 0 10px}",
      "table{border-collapse:collapse;margin:8px 0 18px}",
      "th{text-align:left;border-bottom:2px solid #fafafa;padding:6px 14px 6px 0}",
      "td{border-bottom:1px solid #3c3f4a;padding:6px 14px 6px 0}",
      "</style></head><body>",
      `<h1>${esc(reportTitle)}</h1>`,
    ];
    for (const s of $reportSections) {
      parts.push(`<h2>${esc(s.title)}</h2>`);
      if (s.note) parts.push(`<p class="note">${esc(s.note)}</p>`);
      const [header, ...rows] = tableText(sectionTable(s), $numberStyle);
      parts.push("<table><tr>" + header.map((h) => `<th>${esc(h)}</th>`).join("") + "</tr>");
      for (const row of rows) {
        parts.push("<tr>" + row.map((cell) => `<td>${esc(cell)}</td>`).join("") + "</tr>");
      }
      parts.push("</table>");
    }
    parts.push("</body></html>");
    downloadText(`${reportTitle.replace(/[^\w-]+/g, "_") || "report"}.html`, parts.join(""), "text/html");
  }

  function exportAllCsv() {
    $reportSections.forEach((s, i) => {
      downloadText(
        `${String(i + 1).padStart(2, "0")}_${s.title.replace(/[^\w-]+/g, "_")}.csv`,
        tableToCsv(sectionTable(s)),
      );
    });
  }

  onMount(async () => {
    try {
      tests = await getTests();
    } catch (e) {
      error = String(e);
    }
  });
</script>

<div class="reporting">
  <header class="head">
    <div class="title-block">
      <h2>Publication Tables</h2>
      <input class="report-title" bind:value={reportTitle} aria-label="Report title" />
    </div>
    <div class="actions">
      <NumberStyleSelect />
      <button class="ghost small" onclick={() => openDatasetPicker("r_summary_table")}>Choose dataset</button>
      <button class="ghost small" onclick={exportAllCsv} disabled={!$reportSections.length}>Export CSVs</button>
      <button class="ghost small" onclick={exportReportHtml} disabled={!$reportSections.length}>Export HTML</button>
      <button class="ghost small" onclick={() => exportReport("pptx")} disabled={busy || !$reportSections.length}>Export PowerPoint</button>
      <button class="primary small" onclick={() => exportReport("docx")} disabled={busy || !$reportSections.length}>Export Word</button>
      <button class="ghost small" onclick={saveToOutput} disabled={!$reportSections.length}>Save to Output</button>
      <button class="ghost small" onclick={clearReport} disabled={!$reportSections.length}>Clear</button>
    </div>
  </header>

  {#if !$activeDatasetId}
    <div class="banner info">Select a dataset on the <strong>Data</strong> page to generate tables.</div>
  {:else if loadError}
    <div class="banner err">{loadError}</div>
  {/if}

  {#if error}<div class="banner err">{error}</div>{/if}
  {#if status}<div class="banner ok">{status}</div>{/if}

  <div class="layout">
    <aside class="sources panel">
      <div class="tabs">
        <button class:active={sourceTab === "curated"} onclick={() => (sourceTab = "curated")}>Curated</button>
        <button class:active={sourceTab === "analysis"} onclick={() => (sourceTab = "analysis")}>From analysis</button>
        <button class:active={sourceTab === "output"} onclick={() => (sourceTab = "output")}>From output</button>
      </div>

      {#if sourceTab === "curated"}
        {#if meta}
          <label class="field">
            <span>Table type</span>
            <select bind:value={curatedMode}>
              <option value="summary_table">Table 1 — Baseline characteristics</option>
              <option value="cross_table">Cross-tabulation</option>
              <option value="continuous_table">Continuous outcome by group</option>
              <option value="univariate_regression">Univariate regression (screening)</option>
              <option value="regression_table">Regression table</option>
              <option value="survival_table">Survival summary (median by group)</option>
            </select>
          </label>

          {#if curatedMode === "summary_table"}
            <label class="field">
              <span>Group / strata (optional)</span>
              <select bind:value={groupVar}>
                <option value="">None (overall)</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
            <div class="field">
              <span>Variables</span>
              <div class="var-list">
                {#each variables as v (v.name)}
                  <label class="var"><input type="checkbox" checked={selectedVars.includes(v.name)} onchange={() => toggleVar(v.name)} /><span>{v.label || v.name}</span></label>
                {/each}
              </div>
            </div>
            <div class="opts">
              <label class="opt"><input type="checkbox" bind:checked={optAddP} /><span>p-value</span></label>
              <label class="opt"><input type="checkbox" bind:checked={optOverall} /><span>Overall</span></label>
              <label class="opt"><input type="checkbox" bind:checked={optN} /><span>N</span></label>
              <label class="opt"><input type="checkbox" bind:checked={optCi} /><span>95% CI</span></label>
              <label class="opt"><input type="checkbox" bind:checked={optDifference} /><span>Difference</span></label>
              <label class="opt"><input type="checkbox" bind:checked={optQ} /><span>FDR p</span></label>
            </div>
            <div class="two">
              <label class="field"><span>Group test</span>
                <select bind:value={testKind}>
                  <option value="auto">Automatic</option>
                  <option value="parametric">Parametric</option>
                  <option value="nonparametric">Non-parametric</option>
                </select>
              </label>
              <label class="field"><span>Missing</span>
                <select bind:value={missingKind}>
                  <option value="ifany">If any</option>
                  <option value="always">Always</option>
                  <option value="no">None</option>
                </select>
              </label>
            </div>
          {:else if curatedMode === "cross_table"}
            <div class="two">
              <label class="field"><span>Row variable</span>
                <select bind:value={rowVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
              <label class="field"><span>Column variable</span>
                <select bind:value={colVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
            </div>
            <label class="field"><span>Percentages</span>
              <select bind:value={percent}>
                <option value="column">Column %</option>
                <option value="row">Row %</option>
                <option value="cell">Cell %</option>
              </select>
            </label>
            <label class="opt"><input type="checkbox" bind:checked={optAddP} /><span>p-value</span></label>
          {:else if curatedMode === "continuous_table"}
            <div class="two">
              <label class="field"><span>Outcome</span>
                <select bind:value={outcomeVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
              <label class="field"><span>Group by</span>
                <select bind:value={byVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
            </div>
            <label class="opt"><input type="checkbox" bind:checked={optAddP} /><span>p-value</span></label>
          {:else if curatedMode === "survival_table"}
            <div class="two">
              <label class="field"><span>Time</span>
                <select bind:value={timeVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
              <label class="field"><span>Event status</span>
                <select bind:value={statusVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
            </div>
            <label class="field"><span>Group (optional)</span>
              <select bind:value={groupVar}><option value="">None</option>
                {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
              </select>
            </label>
          {:else}
            <label class="field">
              <span>Model type</span>
              <select bind:value={modelType}>
                <option value="linear">Linear</option>
                <option value="logistic">Logistic</option>
                <option value="cox">Cox proportional hazards</option>
              </select>
            </label>
            {#if modelType === "cox"}
              <div class="two">
                <label class="field"><span>Time</span>
                  <select bind:value={timeVar}><option value="">—</option>
                    {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                  </select>
                </label>
                <label class="field"><span>Event status</span>
                  <select bind:value={statusVar}><option value="">—</option>
                    {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                  </select>
                </label>
              </div>
            {:else}
              <label class="field"><span>Outcome</span>
                <select bind:value={outcomeVar}><option value="">—</option>
                  {#each variables as v (v.name)}<option value={v.name}>{v.label || v.name}</option>{/each}
                </select>
              </label>
            {/if}
            <div class="field">
              <span>Predictors</span>
              <div class="var-list">
                {#each variables as v (v.name)}
                  <label class="var"><input type="checkbox" checked={selectedVars.includes(v.name)} onchange={() => toggleVar(v.name)} /><span>{v.label || v.name}</span></label>
                {/each}
              </div>
            </div>
          {/if}

          <button class="primary" onclick={generateCurated} disabled={busy}>{busy ? "Building…" : "Generate & add"}</button>
        {:else}
          <p class="muted">No dataset loaded.</p>
        {/if}
      {:else if sourceTab === "analysis"}
        <input type="search" class="search" placeholder="Search analyses…" bind:value={testQuery} />
        <div class="test-list">
          {#each groupedTests as [group, items] (group)}
            <div class="test-group">
              <div class="test-group-head">{group}</div>
              {#each items as t (t.id)}
                <button class="test-item" onclick={() => (activeTest = t)}>{t.name}</button>
              {/each}
            </div>
          {/each}
        </div>
      {:else}
        {#if $runs.length === 0}
          <p class="muted">No analyses in the Output log yet.</p>
        {:else}
          <div class="test-list">
            {#each $runs as run (run.id)}
              <div class="run-row">
                <div class="run-meta">
                  <strong><InlineText text={run.title} /></strong>
                  <span class="muted">{run.datasetId}</span>
                </div>
                <button class="ghost small" onclick={() => addRunTables(run)}>Add tables</button>
              </div>
            {/each}
          </div>
        {/if}
      {/if}
    </aside>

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

      {#if $reportSections.length === 0}
        <div class="empty">
          <p>Your report is empty.</p>
          <p class="muted">
            Add tables from <strong>Curated</strong> (R tables), <strong>From analysis</strong>
            (any of the 179 tests), <strong>From output</strong>, or the
            <strong>Add to report</strong> buttons on the Tabulation and Output pages.
          </p>
        </div>
      {:else}
        {#each $reportSections as s, i (s.id)}
          <div class="section card">
            <div class="section-head">
              <input
                class="section-title"
                value={s.title}
                oninput={(e) => updateReportSection(s.id, { title: e.currentTarget.value })}
                aria-label="Section title"
              />
              <div class="section-actions">
                <button class="ghost tiny" title="Move up" disabled={i === 0} onclick={() => moveReportSection(s.id, -1)}>↑</button>
                <button class="ghost tiny" title="Move down" disabled={i === $reportSections.length - 1} onclick={() => moveReportSection(s.id, 1)}>↓</button>
                <button class="ghost tiny" title="Remove" onclick={() => removeReportSection(s.id)}>×</button>
              </div>
            </div>
            <input
              class="section-note"
              placeholder="Optional note / footnote…"
              value={s.note ?? ""}
              oninput={(e) => updateReportSection(s.id, { note: e.currentTarget.value })}
            />
            <div class="table-scroll">
              <table class="block-table">
                <thead>
                  <tr>{#each s.columns as c, ci (ci)}<th><InlineText text={c.name} /></th>{/each}</tr>
                </thead>
                <tbody>
                  {#each s.rows as row, ri}
                    <tr>
                      {#each row as cell, ci (ci)}
                        <td>
                          <InlineText
                            text={formatCell(cell, s.columns[ci], s.cells?.[`${ri},${ci}`], $numberStyle)}
                          />
                        </td>
                      {/each}
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
            <div class="section-foot muted">source: {s.source}</div>
          </div>
        {/each}
      {/if}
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
  .actions { display: flex; gap: 8px; flex-wrap: wrap; }
  .small { font-size: 12px; padding: 5px 10px; }
  .tiny { padding: 2px 8px; }
  .layout { display: grid; grid-template-columns: 340px 1fr; gap: 16px; align-items: start; }
  @media (max-width: 980px) { .layout { grid-template-columns: 1fr; } }
  .panel {
    background: rgba(38, 39, 48, 0.45);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 12px; position: sticky; top: 0;
    display: flex; flex-direction: column; gap: 10px;
  }
  .tabs { display: flex; gap: 4px; }
  .tabs button {
    flex: 1; font-size: 12px; padding: 6px 8px; border-radius: 8px;
    background: rgba(255,255,255,0.05); border: 1px solid var(--border-soft); color: var(--muted);
  }
  .tabs button.active { color: var(--text); border-color: var(--accent); background: rgba(76,120,168,0.15); }
  .field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
  .field > span { color: var(--muted); }
  .field select {
    background: rgba(20,21,28,0.7); border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 7px 9px; color: var(--text); font-size: 13px;
  }
  .search { width: 100%; font-size: 13px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .var-list {
    max-height: 220px; overflow-y: auto; border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 6px; background: rgba(20,21,28,0.5);
    display: flex; flex-direction: column; gap: 2px;
  }
  .var { display: flex; align-items: center; gap: 8px; font-size: 12.5px; padding: 2px 4px; }
  .opts { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 8px; }
  .opt { display: flex; align-items: center; gap: 6px; font-size: 12.5px; }
  .test-list { max-height: 460px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; }
  .test-group-head { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin: 6px 0 2px; }
  .test-item {
    text-align: left; font-size: 12.5px; padding: 5px 8px; border-radius: 6px;
    background: rgba(255,255,255,0.04); border: 1px solid var(--border-soft); color: var(--text);
  }
  .test-item:hover { background: rgba(255,255,255,0.1); }
  .run-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 8px; border: 1px solid var(--border-soft); border-radius: 8px; }
  .run-meta { display: flex; flex-direction: column; gap: 2px; font-size: 12.5px; min-width: 0; }
  .workspace { display: flex; flex-direction: column; gap: 12px; }
  .empty { padding: 40px 20px; text-align: center; border: 1px dashed var(--border-soft); border-radius: var(--radius); }
  .card { background: rgba(38,39,48,0.45); border: 1px solid var(--border-soft); border-radius: var(--radius); padding: 12px 14px; }
  .section-head { display: flex; align-items: center; gap: 10px; }
  .section-title {
    flex: 1; background: rgba(20,21,28,0.7); border: 1px solid var(--border-soft);
    border-radius: 8px; padding: 6px 9px; color: var(--text); font-size: 13px; font-weight: 600;
  }
  .section-actions { display: flex; gap: 4px; }
  .section-note {
    width: 100%; margin-top: 8px; background: rgba(20,21,28,0.5);
    border: 1px solid var(--border-soft); border-radius: 8px; padding: 6px 9px;
    color: var(--text); font-size: 12.5px;
  }
  .table-scroll { overflow-x: auto; margin-top: 10px; }
  .block-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  .block-table th { text-align: left; color: var(--muted); font-weight: 600; padding: 6px 8px; border-bottom: 1px solid var(--border-soft); }
  .block-table td { padding: 6px 8px; border-bottom: 1px solid rgba(255,255,255,0.05); }
  .section-foot { margin-top: 6px; font-size: 11px; }
  .dialog-wrap { border: 1px solid var(--accent); border-radius: var(--radius); padding: 12px; }
  .dialog-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
  .banner { padding: 10px 14px; border-radius: var(--radius); border: 1px solid var(--border-soft); font-size: 13px; }
  .banner.info { background: rgba(76,120,168,0.1); border-color: rgba(76,120,168,0.35); }
  .banner.err { background: rgba(228,87,86,0.1); border-color: rgba(228,87,86,0.4); }
  .banner.ok { background: rgba(84,162,75,0.1); border-color: rgba(84,162,75,0.35); }
</style>
