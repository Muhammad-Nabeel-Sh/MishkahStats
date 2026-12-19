<script lang="ts">
  import { downloadBase64, saveText } from "../download";
  import { onMount } from "svelte";
  import type { Block, FigureBlock as FigureBlockType, ImageBlock, TableBlock } from "../types";
  import { numberStyle } from "../stores";
  import { cellFormat, formatCell } from "../tableUtils";
  import type { Result } from "../types";
  import {
    getDatasetWindow,
    getMetaMethods,
    getRHealth,
    metaCompute,
    metaRevmanExport,
    metaRevmanParse,
    metaRScript,
    rFile,
    type MetaComputeRequest,
    type MetaInputMode,
    type MetaMethodsCatalog,
    type RHealth,
  } from "../api";
  import FigureBlock from "./FigureBlock.svelte";
  import InlineText from "./InlineText.svelte";
  import RichText from "./RichText.svelte";
  import StepByStepPanel from "./StepByStepPanel.svelte";

  type Cell = string;
  type Row = Record<string, Cell>;

  const DEMO: Record<string, Row[]> = {
    effect_ci: [
      { label: "Fekete 2021", effect: "1.20", ci_low: "1.05", ci_high: "1.38" },
      { label: "Gyorffy 2020", effect: "0.85", ci_low: "0.70", ci_high: "1.04" },
      { label: "Menyhart 2022", effect: "1.45", ci_low: "1.15", ci_high: "1.83" },
      { label: "Kothalawala 2023", effect: "0.95", ci_low: "0.80", ci_high: "1.13" },
      { label: "Pongor 2019", effect: "1.10", ci_low: "0.98", ci_high: "1.24" },
    ],
    events_total: [
      { label: "Trial A", ai: "15", n1i: "50", ci: "10", n2i: "50" },
      { label: "Trial B", ai: "18", n1i: "55", ci: "12", n2i: "55" },
      { label: "Trial C", ai: "21", n1i: "60", ci: "14", n2i: "60" },
      { label: "Trial D", ai: "10", n1i: "45", ci: "8", n2i: "45" },
      { label: "Trial E", ai: "25", n1i: "65", ci: "18", n2i: "65" },
    ],
    mean_sd_2: [
      { label: "Study 1", m1i: "5.2", sd1i: "1.5", n1i: "40", m2i: "6.1", sd2i: "1.8", n2i: "42" },
      { label: "Study 2", m1i: "10.5", sd1i: "2.0", n1i: "35", m2i: "11.0", sd2i: "2.1", n2i: "33" },
      { label: "Study 3", m1i: "7.8", sd1i: "1.2", n1i: "50", m2i: "8.4", sd2i: "1.6", n2i: "48" },
      { label: "Study 4", m1i: "3.4", sd1i: "0.9", n1i: "28", m2i: "4.0", sd2i: "1.1", n2i: "30" },
    ],
    mean_sd_1: [
      { label: "Study 1", mi: "12.4", sdi: "3.1", ni: "60" },
      { label: "Study 2", mi: "11.9", sdi: "2.8", ni: "55" },
      { label: "Study 3", mi: "13.2", sdi: "3.4", ni: "70" },
    ],
    proportion: [
      { label: "Study 1", xi: "12", ni: "100" },
      { label: "Study 2", xi: "18", ni: "120" },
      { label: "Study 3", xi: "7", ni: "80" },
      { label: "Study 4", xi: "22", ni: "150" },
    ],
    rate: [
      { label: "Study 1", xi: "8", ti: "500" },
      { label: "Study 2", xi: "15", ti: "750" },
      { label: "Study 3", xi: "5", ti: "300" },
    ],
    rate_compare: [
      { label: "Study 1", x1i: "8", t1i: "500", x2i: "14", t2i: "520" },
      { label: "Study 2", x1i: "15", t1i: "750", x2i: "19", t2i: "760" },
      { label: "Study 3", x1i: "5", t1i: "300", x2i: "11", t2i: "310" },
    ],
    generic: [
      { label: "Study 1", yi: "0.18", se: "0.08" },
      { label: "Study 2", yi: "-0.05", se: "0.11" },
      { label: "Study 3", yi: "0.31", se: "0.14" },
      { label: "Study 4", yi: "0.09", se: "0.10" },
    ],
    nma_contrast: [
      { label: "Trial A", treat1: "Placebo", treat2: "DrugA", TE: "-0.22", seTE: "0.08" },
      { label: "Trial B", treat1: "Placebo", treat2: "DrugB", TE: "-0.35", seTE: "0.10" },
      { label: "Trial C", treat1: "DrugA", treat2: "DrugB", TE: "-0.10", seTE: "0.09" },
      { label: "Trial D", treat1: "Placebo", treat2: "DrugC", TE: "-0.15", seTE: "0.11" },
      { label: "Trial E", treat1: "DrugA", treat2: "DrugC", TE: "0.05", seTE: "0.12" },
    ],
    diagnostic_2x2: [
      { label: "Center 1", tp: "45", fp: "10", fn: "5", tn: "90" },
      { label: "Center 2", tp: "40", fp: "15", fn: "10", tn: "85" },
      { label: "Center 3", tp: "50", fp: "8", fn: "3", tn: "95" },
      { label: "Center 4", tp: "35", fp: "12", fn: "8", tn: "80" },
    ],
    dose_response: [
      { label: "Cohort A", dose: "0", yi: "0.00", se: "0.10" },
      { label: "Cohort A", dose: "10", yi: "0.20", se: "0.11" },
      { label: "Cohort A", dose: "20", yi: "0.45", se: "0.12" },
      { label: "Cohort B", dose: "0", yi: "-0.10", se: "0.09" },
      { label: "Cohort B", dose: "10", yi: "0.10", se: "0.10" },
      { label: "Cohort B", dose: "20", yi: "0.30", se: "0.11" },
      { label: "Cohort C", dose: "0", yi: "0.05", se: "0.10" },
      { label: "Cohort C", dose: "10", yi: "0.15", se: "0.11" },
      { label: "Cohort C", dose: "20", yi: "0.35", se: "0.12" },
    ],
    rob_matrix: [
      { label: "S1", d1: "Low", d2: "Low", d3: "Some concerns", d4: "Low", d5: "Low" },
      { label: "S2", d1: "High", d2: "Low", d3: "High", d4: "Some concerns", d5: "Low" },
      { label: "S3", d1: "Some concerns", d2: "High", d3: "Low", d4: "Low", d5: "Some concerns" },
      { label: "S4", d1: "Low", d2: "Some concerns", d3: "Low", d4: "High", d5: "Low" },
    ],
    grade_sor: [
      { label: "All-cause mortality", effect: "RR 0.85", ci: "0.72-1.00", k: "5", certainty: "Moderate" },
      { label: "Myocardial infarction", effect: "RR 0.92", ci: "0.80-1.06", k: "4", certainty: "Low" },
      { label: "Serious adverse events", effect: "RR 1.02", ci: "0.90-1.16", k: "6", certainty: "High" },
    ],
  };

  const NUMERIC_EXCLUDE = new Set(["label", "study", "group"]);

  let catalog = $state<MetaMethodsCatalog | null>(null);
  let health = $state<RHealth | null>(null);
  let healthError = $state("");
  let modeId = $state("effect_ci");
  let measure = $state("HR");
  let analysis = $state("pool");
  let model = $state("random");
  let method = $state("REML");
  let knha = $state(false);
  let level = $state(95);
  let smallValues = $state<"good" | "bad">("bad");
  let addCorrection = $state(0);
  let extraRaw = $state("");
  let rows = $state<Row[]>([]);

  let result = $state<Result | null>(null);
  let rResult = $state<Record<string, unknown> | null>(null);
  let busy = $state(false);
  let error = $state("");
  let scriptCopied = $state(false);
  let showScript = $state(false);
  let scriptText = $state("");

  let importOpen = $state(false);
  let importText = $state("");
  let importError = $state("");
  let robTool = $state("ROB2");
  let robBusy = $state(false);

  const mode = $derived(
    catalog?.input_modes.find((m) => m.id === modeId) ?? null,
  );

  const extraCols = $derived(
    extraRaw
      .split(/[,\s]+/)
      .map((s) => s.trim())
      .filter((s) => /^[A-Za-z][A-Za-z0-9_]*$/.test(s)),
  );

  const columns = $derived(
    mode ? [...mode.columns.filter((c) => c !== "label"), ...extraCols] : [],
  );

  const rReady = $derived(!!health?.r_available && (health?.missing_packages?.length ?? 1) === 0);

  function isNumeric(col: string): boolean {
    return !NUMERIC_EXCLUDE.has(col);
  }

  function emptyRow(): Row {
    const r: Row = { label: "" };
    for (const c of columns) r[c] = "";
    return r;
  }

  function loadDemo() {
    const demo = DEMO[modeId] ?? [];
    rows = demo.map((r) => ({ ...r }));
    result = null;
    rResult = null;
  }

  function addRow() {
    rows = [...rows, emptyRow()];
  }

  // Load the bundled BCG meta-analysis example into the study table
  // (events/totals per arm, OR, random effects).
  async function loadMetaExample() {
    error = "";
    try {
      const win = await getDatasetWindow("bcg_meta", 100);
      const ci = (n: string) => win.columns.indexOf(n);
      modeId = "events_total";
      measure = "OR";
      extraRaw = "";
      rows = win.rows.map((r) => {
        const ai = Number(r[ci("ai")] ?? 0);
        const bi = Number(r[ci("bi")] ?? 0);
        const c = Number(r[ci("ci")] ?? 0);
        const d = Number(r[ci("di")] ?? 0);
        return {
          label: `${r[ci("study")] ?? "Study"} ${r[ci("year")] ?? ""}`.trim(),
          ai: String(ai),
          n1i: String(ai + bi),
          ci: String(c),
          n2i: String(c + d),
        };
      });
      result = null;
      rResult = null;
    } catch (e) {
      error = `Could not load example: ${e}`;
    }
  }

  function removeRow(i: number) {
    rows = rows.filter((_, idx) => idx !== i);
  }

  function onModeChange() {
    const m = catalog?.input_modes.find((x) => x.id === modeId);
    if (m) {
      measure = m.default_measure;
      if (m.default_analysis) analysis = m.default_analysis;
    }
    extraRaw = analysis === "subgroup" ? "group" : "";
    loadDemo();
  }

  function onAnalysisChange() {
    const a = catalog?.analyses.find((x) => x.id === analysis);
    if (a?.mode && a.mode !== modeId) {
      modeId = a.mode;
      const m = catalog?.input_modes.find((x) => x.id === modeId);
      if (m) measure = m.default_measure;
      extraRaw = "";
      loadDemo();
      return;
    }
    if (analysis === "subgroup" && !extraCols.includes("group")) {
      extraRaw = extraCols.length ? `${extraRaw}, group` : "group";
    }
    if (analysis === "rve" && !extraCols.includes("cluster")) {
      extraRaw = extraCols.length ? `${extraRaw}, cluster` : "cluster";
    }
  }

  function coerce(col: string, raw: Cell): string | number | null {
    if (raw === "" || raw == null) return null;
    if (!isNumeric(col)) return raw;
    const n = Number(raw);
    return Number.isFinite(n) ? n : raw;
  }

  function buildData(includeGroup: boolean): Record<string, (string | number | null)[]> {
    const cols = ["label", ...columns];
    const data: Record<string, (string | number | null)[]> = {};
    for (const c of cols) {
      if (!includeGroup && c === "group") continue;
      data[c] = rows.map((r) => coerce(c, r[c] ?? ""));
    }
    return data;
  }

  function buildRequest(): MetaComputeRequest {
    const isSub = analysis === "subgroup";
    const data = buildData(isSub);
    const req: MetaComputeRequest = {
      analysis,
      measure,
      data,
      model,
      method,
      knha,
      level,
      add: addCorrection,
      title: `${mode?.label ?? "Meta-analysis"} · ${analysis}`,
    };
    if (analysis === "rob") {
      req.tool = robTool;
    }
    if (analysis === "nma") {
      req.small_values = smallValues;
    }
    if (analysis === "tsa") {
      const n = rows.map((r) => (r["n"] ? Number(r["n"]) : null));
      req.n = n.every((v) => v == null) ? null : (n as number[]);
      req.alpha = Number(rResult?.alpha ?? 0.05);
    }
    if (analysis === "metareg") {
      const mods: Record<string, (string | number | null)[]> = {};
      for (const c of extraCols) {
        if (c === "group") continue;
        mods[c] = rows.map((r) => coerce(c, r[c] ?? ""));
      }
      req.mods = mods;
    }
    return req;
  }

  function validate(): string {
    if (!mode) return "No input mode selected.";
    if (!rows.length) return "Add at least one study.";
    if (rows.length < 2) return "Meta-analysis requires at least two studies.";
    if (analysis === "subgroup" && !columns.includes("group")) {
      return "Subgroup analysis needs a 'group' column (add it under extra columns).";
    }
    if (analysis === "metareg" && extraCols.filter((c) => c !== "group").length === 0) {
      return "Meta-regression needs at least one moderator column (add under extra columns).";
    }
    if (analysis === "rve" && !extraCols.includes("cluster")) {
      return "Robust variance estimation needs a 'cluster' column (add it under extra columns).";
    }
    const missing = rows.some((r) =>
      columns.some((c) => (r[c] ?? "") === ""),
    );
    if (missing) return "Every cell must be filled (or remove incomplete rows).";
    return "";
  }

  async function run() {
    error = "";
    const v = validate();
    if (v) {
      error = v;
      return;
    }
    busy = true;
    try {
      const res = await metaCompute(buildRequest());
      result = res.result;
      rResult = res.r_result ?? null;
    } catch (e) {
      error = String(e);
      result = null;
      rResult = null;
    } finally {
      busy = false;
    }
  }



  async function exportRevman() {
    error = "";
    try {
      const res = await metaRevmanExport(buildRequest());
      await saveText(res.filename, res.csv, "text/csv");
    } catch (e) {
      error = String(e);
    }
  }

  async function doImport() {
    importError = "";
    try {
      const res = await metaRevmanParse(importText);
      const cols = Object.keys(res.data);
      modeId = res.mode;
      measure = (catalog?.input_modes.find((m) => m.id === res.mode)?.default_measure)
        ?? measure;
      extraRaw = "";
      rows = Array.from({ length: res.n }, (_, i) => {
        const row: Row = { label: "" };
        for (const c of cols) row[c] = String(res.data[c][i] ?? "");
        return row;
      });
      result = null;
      rResult = null;
      importOpen = false;
      importText = "";
    } catch (e) {
      importError = String(e);
    }
  }

  async function downloadRobvis() {
    error = "";
    robBusy = true;
    try {
      const req = buildRequest();
      const f = await rFile("rob_plot", { tool: robTool, data: req.data });
      await downloadBase64(f.filename, f.mime, f.base64);
    } catch (e) {
      error = String(e);
    } finally {
      robBusy = false;
    }
  }

  async function copyScript() {
    try {
      const res = await metaRScript(buildRequest());
      scriptText = res.script;
      showScript = true;
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(res.script);
        scriptCopied = true;
        setTimeout(() => (scriptCopied = false), 1600);
      }
    } catch (e) {
      error = String(e);
    }
  }

  function isTable(b: Block): b is TableBlock {
    return b.type === "table";
  }
  function isFigure(b: Block): b is FigureBlockType {
    return b.type === "figure";
  }
  function isImage(b: Block): b is ImageBlock {
    return b.type === "image";
  }
  function isCallout(b: Block): boolean {
    return ["text", "info", "success", "warning", "error"].includes(b.type);
  }
  function calloutClass(t: string): string {
    return t === "success" ? "ok" : t === "warning" ? "warn" : t === "error" ? "err" : "info";
  }

  onMount(async () => {
    try {
      catalog = await getMetaMethods();
      const first = catalog.input_modes[0];
      if (first) {
        modeId = first.id;
        measure = first.default_measure;
      }
      loadDemo();
    } catch (e) {
      error = `Failed to load method catalog: ${e}`;
    }
    try {
      health = await getRHealth();
    } catch (e) {
      healthError = String(e);
    }
  });
</script>

<div class="meta">
  <header class="head">
    <div>
      <h2>Meta-Analysis</h2>
      <p class="muted">
        R-backed evidence synthesis powered by <code>metafor</code>. Enter
        study-level data, choose a model, and export a reproducible R script.
      </p>
    </div>
    <div class="head-right">
      <button class="ghost small" onclick={loadMetaExample}>
        Load example (BCG)
      </button>
      <div class="status-chip {rReady ? 'ok' : health ? 'warn' : 'muted'}">
      {#if health}
        {rReady ? `R ${health.r_version ?? ""} ready` : "R runtime unavailable"}
      {:else if healthError}
        R status unknown
      {:else}
        Checking R…
      {/if}
      </div>
    </div>
  </header>

  {#if health && !rReady}
    <div class="banner warn">
      <strong>R runtime not available.</strong>
      Meta-analysis runs in R. The app ships a bundled runtime
      (<code>engine/r/&lt;platform&gt;</code>); if it is missing, reinstall or run
      <code>scripts/build_r_bundle.ps1</code>.
      {#if health.missing_packages?.length}
        Missing packages: <code>{health.missing_packages.join(", ")}</code>.
      {/if}
      {#if health.error}<span class="muted"> ({health.error})</span>{/if}
    </div>
  {:else if healthError}
    <div class="banner err">Could not read R status: {healthError}</div>
  {/if}

  <div class="layout">
    <aside class="panel controls">
      <label class="field">
        <span>Input mode</span>
        <select bind:value={modeId} onchange={onModeChange}>
          {#each catalog?.input_modes ?? [] as m (m.id)}
            <option value={m.id}>{m.label}</option>
          {/each}
        </select>
      </label>
      {#if mode}
        <p class="hint"><RichText text={mode.help} /></p>
      {/if}

      <label class="field">
        <span>Effect measure</span>
        <select bind:value={measure}>
          {#each mode?.measures ?? [] as m (m)}
            <option value={m}>{m}</option>
          {/each}
        </select>
      </label>

      <label class="field">
        <span>Analysis</span>
        <select bind:value={analysis} onchange={onAnalysisChange}>
          {#each catalog?.analyses ?? [] as a (a.id)}
            <option value={a.id}>{a.label}</option>
          {/each}
        </select>
      </label>

      <div class="two stacked">
        <label class="field">
          <span>Model</span>
          <select bind:value={model}>
            {#each catalog?.models ?? [] as m (m.id)}
              <option value={m.id}>{m.label}</option>
            {/each}
          </select>
        </label>
        <label class="field">
          <span>Estimator</span>
          <select bind:value={method}>
            {#each catalog?.estimators ?? [] as e (e.id)}
              <option value={e.id}>{e.label}</option>
            {/each}
          </select>
        </label>
      </div>

      <div class="two">
        <label class="field">
          <span>Confidence level</span>
          <input type="number" min="50" max="99.9" step="0.1" bind:value={level} />
        </label>
        <label class="field">
          <span>Continuity correction</span>
          <input type="number" min="0" max="1" step="0.1" bind:value={addCorrection} />
        </label>
      </div>

      <label class="check">
        <input type="checkbox" bind:checked={knha} />
        <span>Knapp–Hartung adjustment</span>
      </label>

      {#if analysis === "nma"}
        <label class="field">
          <span>Smaller effects are</span>
          <select bind:value={smallValues}>
            <option value="bad">Worse (rank larger effects first)</option>
            <option value="good">Better (rank smaller effects first)</option>
          </select>
        </label>
      {/if}

      <label class="field">
        <span>Extra columns (comma separated)</span>
        <input
          type="text"
          placeholder="e.g. group, year, dose"
          bind:value={extraRaw}
        />
      </label>
      <p class="hint">
        Add <code>group</code> for subgroup analysis, or numeric columns for
        meta-regression.
      </p>
    </aside>

    <div class="main-col">
      <section class="panel data">
        <div class="data-head">
          <strong>Study data</strong>
          <div class="actions">
            <button class="ghost small" onclick={loadDemo}>Load demo data</button>
            <button class="ghost small" onclick={addRow}>Add study</button>
            <button class="ghost small" onclick={exportRevman}>Export RevMan</button>
            <button
              class="ghost small"
              onclick={() => (importOpen = !importOpen)}
            >Import RevMan</button>
            <button
              class="primary small"
              onclick={run}
              disabled={busy || !rReady}
            >{busy ? "Computing…" : "Run analysis"}</button>
          </div>
        </div>

        {#if importOpen}
          <div class="revman-import">
            <p class="hint">
              Paste a RevMan 5 Data &amp; Analyses CSV (Study / events / totals, or
              mean / SD / totals, or Effect + SE).
            </p>
            <textarea
              bind:value={importText}
              rows="5"
              placeholder="Study,Experimental events,Experimental total,Control events,Control total"
            ></textarea>
            {#if importError}<p class="revman-err">{importError}</p>{/if}
            <div class="actions">
              <button class="primary small" onclick={doImport}>Import</button>
              <button class="ghost small" onclick={() => (importOpen = false)}>Cancel</button>
            </div>
          </div>
        {/if}

        <div class="table-scroll">
          <table class="study-table">
            <thead>
              <tr>
                <th>#</th>
                <th>label</th>
                {#each columns as c (c)}
                  <th>{c}</th>
                {/each}
                <th></th>
              </tr>
            </thead>
            <tbody>
              {#each rows as row, i (i)}
                <tr>
                  <td class="idx">{i + 1}</td>
                  <td><input class="cell label-cell" aria-label="Study {i + 1} label" bind:value={row.label} /></td>
                  {#each columns as c (c)}
                    <td>
                      <input
                        class="cell"
                        inputmode={isNumeric(c) ? "decimal" : "text"}
                        bind:value={row[c]}
                      />
                    </td>
                  {/each}
                  <td>
                    <button
                      class="ghost tiny"
                      title="Remove study"
                      onclick={() => removeRow(i)}
                    >×</button>
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>

        {#if error}
          <div class="banner err">{error}</div>
        {/if}
      </section>

    {#if result}
      <section class="results">
        <div class="results-head">
          <h3>{result.title}</h3>
          <div class="actions">
            {#if analysis === "rob"}
              <select class="rob-tool" bind:value={robTool} title="RoB assessment tool">
                <option value="ROB2">RoB 2 (5 domains)</option>
                <option value="ROBINS-I">ROBINS-I (7 domains)</option>
                <option value="QUADAS-2">QUADAS-2 (4 domains)</option>
              </select>
              <button class="ghost small" onclick={downloadRobvis} disabled={robBusy}>
                {robBusy ? "Rendering…" : "Download robvis figure"}
              </button>
            {/if}
            <button class="ghost small" onclick={copyScript}>
              {scriptCopied ? "Copied ✓" : "Copy reproducible R script"}
            </button>
          </div>
        </div>

        {#each result.blocks as b, j (`blk-${j}`)}
          {#if isCallout(b)}
            <div class="callout {calloutClass(b.type)}"><RichText text={b.content} /></div>
          {:else if isTable(b)}
            <div class="card">
              <div class="card-head"><h4><InlineText text={b.title} /></h4></div>
              <div class="table-scroll">
                <table class="block-table">
                  <thead>
                    <tr>
                      {#each b.columns as c, ci (ci)}
                        <th scope="col"><InlineText text={c.name} /></th>
                      {/each}
                    </tr>
                  </thead>
                  <tbody>
                    {#each b.data as row, ri}
                      <tr>
                        {#each row as cell, ci (ci)}
                          <td>
                            <InlineText
                              text={cell == null
                                ? "—"
                                : formatCell(cell, b.columns[ci], cellFormat(b, ri, ci), $numberStyle)}
                            />
                          </td>
                        {/each}
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
              {#if b.footnote}<p class="muted">{b.footnote}</p>{/if}
            </div>
          {:else if isFigure(b)}
            <FigureBlock block={b} cacheKey={`meta-${j}-${b.title}`} />
          {:else if isImage(b)}
            <div class="card">
              <div class="card-head"><h4><InlineText text={b.title} /></h4></div>
              <div class="image-wrap">
                <img
                  src={`data:${b.mime ?? "image/png"};base64,${b.base64}`}
                  alt={b.title}
                />
              </div>
              {#if b.caption}<p class="muted">{b.caption}</p>{/if}
            </div>
          {/if}
        {/each}

        {#if result.steps?.length}
          <StepByStepPanel steps={result.steps} />
        {/if}

        {#if result.citations?.length}
          <details class="citations">
            <summary>References</summary>
            <ul>
              {#each result.citations as c (c)}
                <li><RichText text={c} /></li>
              {/each}
            </ul>
          </details>
        {/if}
      </section>
    {/if}

    {#if showScript}
      <section class="results">
        <div class="results-head">
          <h3>Reproducible R script</h3>
          <button class="ghost small" onclick={() => (showScript = false)}>Close</button>
        </div>
        <pre class="script">{scriptText}</pre>
      </section>
    {/if}
    </div>
  </div>
</div>

<style>
  .meta {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 4px 2px 40px;
  }
  .head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
  }
  .head h2 {
    margin: 0 0 4px;
  }
  .head-right {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .status-chip {
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    border: 1px solid var(--border-soft);
    white-space: nowrap;
  }
  .status-chip.ok { color: #7bd88f; border-color: rgba(123, 216, 143, 0.4); }
  .status-chip.warn { color: #f0c04a; border-color: rgba(240, 192, 74, 0.4); }
  .status-chip.muted { color: var(--muted); }

  .banner {
    padding: 10px 14px;
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
    font-size: 13px;
    line-height: 1.5;
  }
  .banner.warn { background: rgba(240, 192, 74, 0.08); border-color: rgba(240, 192, 74, 0.35); }
  .banner.err { background: rgba(228, 87, 86, 0.1); border-color: rgba(228, 87, 86, 0.4); }

  .layout {
    display: grid;
    grid-template-columns: 300px 1fr;
    gap: 16px;
    align-items: start;
  }
  @media (max-width: 900px) {
    .layout { grid-template-columns: 1fr; }
  }

  .panel {
    background: rgba(38, 39, 48, 0.45);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 14px;
  }
  .controls {
    display: flex;
    flex-direction: column;
    gap: 10px;
    position: sticky;
    top: 0;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
  }
  .field > span { color: var(--muted); }
  .field select,
  .field input {
    background: rgba(20, 21, 28, 0.7);
    border: 1px solid var(--border-soft);
    border-radius: 8px;
    padding: 7px 9px;
    color: var(--text);
    font-size: 13px;
  }
  .two {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  /* Estimator names ("Restricted maximum likelihood") need the full width. */
  .two.stacked {
    grid-template-columns: 1fr;
  }
  .check {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
  }
  .hint {
    margin: 0;
    font-size: 11.5px;
    color: var(--muted);
    line-height: 1.45;
  }

  .data-head,
  .results-head,
  .card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
  }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; }
  .data-head { flex-wrap: wrap; }
  .data-head > strong { white-space: nowrap; }
  .small { font-size: 12px; padding: 5px 10px; }
  .tiny { padding: 2px 8px; }

  .table-scroll { overflow-x: auto; }
  .study-table,
  .block-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  .study-table th,
  .block-table th {
    text-align: left;
    color: var(--muted);
    font-weight: 600;
    padding: 6px 8px;
    border-bottom: 1px solid var(--border-soft);
    white-space: nowrap;
  }
  .block-table td {
    padding: 6px 8px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
  }
  .study-table td { padding: 3px 4px; }
  .idx { color: var(--muted); text-align: right; padding-right: 8px; }
  .cell {
    width: 100%;
    min-width: 72px;
    background: rgba(20, 21, 28, 0.6);
    border: 1px solid var(--border-soft);
    border-radius: 6px;
    padding: 5px 7px;
    color: var(--text);
    font-size: 12.5px;
  }
  /* Study names ("Kothalawala 2023") stay readable; the table scrolls
     sideways when the columns no longer fit. */
  .label-cell {
    min-width: 150px;
  }

  .main-col {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
  }
  .results {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .results-head { border-bottom: 1px solid var(--border-soft); padding-bottom: 8px; }
  .results-head h3 { margin: 0; }

  .card {
    background: rgba(38, 39, 48, 0.45);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    padding: 12px 14px;
  }
  .card-head h4 { margin: 0; font-size: 14px; }

  .callout {
    padding: 10px 14px;
    border-radius: var(--radius);
    border: 1px solid var(--border-soft);
    font-size: 13px;
    line-height: 1.5;
  }
  .callout.info { background: rgba(76, 120, 168, 0.1); border-color: rgba(76, 120, 168, 0.35); }
  .callout.ok { background: rgba(84, 162, 75, 0.1); border-color: rgba(84, 162, 75, 0.35); }
  .callout.warn { background: rgba(240, 192, 74, 0.08); border-color: rgba(240, 192, 74, 0.35); }
  .callout.err { background: rgba(228, 87, 86, 0.1); border-color: rgba(228, 87, 86, 0.4); }

  .citations {
    padding: 10px 14px;
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    font-size: 12.5px;
  }
  .citations ul { margin: 8px 0 0; padding-left: 18px; }

  .script {
    margin: 0;
    padding: 14px;
    background: rgba(12, 13, 18, 0.8);
    border: 1px solid var(--border-soft);
    border-radius: var(--radius);
    overflow-x: auto;
    font-size: 12px;
    line-height: 1.5;
    white-space: pre;
  }

  .revman-import {
    padding: 8px 0 4px;
  }
  .revman-import textarea {
    width: 100%;
    font-family: var(--mono, monospace);
    font-size: 12px;
    background: var(--surface, #14161d);
    color: var(--text, #e6e8ee);
    border: 1px solid var(--border, #2e303b);
    border-radius: 6px;
    padding: 8px;
    resize: vertical;
  }
  .revman-err {
    color: var(--danger, #e45756);
    font-size: 13px;
    margin: 4px 0;
  }
  .rob-tool {
    font-size: 12px;
    padding: 3px 8px;
    border-radius: var(--radius, 6px);
  }
  .image-wrap {
    padding: 8px 12px 12px;
  }
  .image-wrap img {
    max-width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
    border-radius: 6px;
    background: #fff;
  }
</style>
