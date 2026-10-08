<script lang="ts">
  import "@finos/perspective-viewer-datagrid";
  import "@finos/perspective-viewer/dist/css/themes.css";
  import { init_client } from "@finos/perspective-viewer";
  import viewerWasmUrl from "@finos/perspective-viewer/dist/wasm/perspective-viewer.wasm?url";
  import { onDestroy, onMount, tick } from "svelte";
  import {
    deleteDataset,
    getData,
    getDatasets,
    getMeta,
    getSyntax,
    importFile,
    mergeDatasets,
    resetDataset,
    transform,
  } from "../api";
  import { activeDatasetId, datasetEdited, spreadsheetReload,
    variablesUpdated, openDatasetPicker } from "../stores";
  import type { DatasetInfo, DatasetMeta, SyntaxEntry } from "../types";
  import VariableView from "./VariableView.svelte";
  import SpreadsheetView from "./SpreadsheetView.svelte";
  import { trapFocus } from "../focus-trap";

  let datasets = $state<DatasetInfo[]>([]);
  const activeInfo = $derived(datasets.find((d) => d.id === $activeDatasetId) ?? null);
  let meta = $state<DatasetMeta | null>(null);
  let syntax = $state<SyntaxEntry[]>([]);
  let tab = $state<"data" | "sheet" | "variables">("data");
  let sheetMounted = $state(false);
  let loading = $state(false);
  let error = $state("");
  let status = $state("");
  let importBusy = $state(false);
  let showTransforms = $state(false);
  let viewerEl = $state<HTMLElement | undefined>(undefined);
  let loadGeneration = 0;

  // delete confirmation state (typed-name guard)
  let deleteArmed = $state(false);
  let deleteConfirm = $state("");
  let deleteBusy = $state(false);
  let deleteError = $state("");
  let deleteEl = $state<HTMLButtonElement | null>(null);

  // transform form state
  let filterExpr = $state("");
  let computeName = $state("");
  let computeExpr = $state("");
  let recodeColumn = $state("");
  let recodeMapping = $state("");
  const recodePlaceholder = '{"setosa": "group_a"}';
  let dropColumns = $state("");
  let sortColumn = $state("");
  let sortDir = $state("asc");

  // missing values form state
  let mvColumn = $state("");
  let mvStrategy = $state("drop_rows");
  let mvConstant = $state("");

  // merge form state
  let mergeRight = $state("");
  let mergeHow = $state("append");
  let mergeLeftOn = $state("");
  let mergeRightOn = $state("");
  let mergeName = $state("");
  let mergeRightMeta = $state<DatasetMeta | null>(null);

  function withTimeout<T>(
    p: Promise<T>,
    ms: number,
    label: string,
  ): Promise<T> {
    let timer: ReturnType<typeof setTimeout>;
    const timeout = new Promise<never>((_, rej) => {
      timer = setTimeout(
        () => rej(new Error(`${label} timed out after ${ms} ms`)),
        ms,
      );
    });
    return Promise.race([p, timeout]).finally(() => clearTimeout(timer));
  }

  function injectViewerStyles() {
    if (!viewerEl?.shadowRoot) return;
    if (viewerEl.shadowRoot.querySelector("#pv-glass")) return;
    const s = document.createElement("style");
    s.id = "pv-glass";
    s.textContent = `
      :host {
        --plugin--background: rgba(38,39,48,0.35) !important;
        --inactive--color: #a3a8b8 !important;
        --inactive--border-color: rgba(255,255,255,0.06) !important;
        --active--color: #4da3ff !important;
        --group--background: rgba(38,39,48,0.5) !important;
        --group--border-color: rgba(255,255,255,0.08) !important;
        --group--color: #fafafa !important;
        --positional--background: rgba(38,39,48,0.5) !important;
        --positional--border-color: rgba(255,255,255,0.08) !important;
        --positional--color: #fafafa !important;
        --overflow--background: rgba(38,39,48,0.5) !important;
        --overflow--border-color: rgba(255,255,255,0.08) !important;
        --overflow--color: #fafafa !important;
        --sort--background: rgba(38,39,48,0.5) !important;
        --sort--border-color: rgba(255,255,255,0.08) !important;
        --sort--color: #fafafa !important;
        --filter--background: rgba(38,39,48,0.5) !important;
        --filter--border-color: rgba(255,255,255,0.08) !important;
        --filter--color: #fafafa !important;
        --hilite--background: rgba(38,39,48,0.5) !important;
        --hilite--border-color: rgba(255,255,255,0.08) !important;
        --hilite--color: #fafafa !important;
        --select--background: rgba(77,163,255,0.12) !important;
        --select--border-color: rgba(77,163,255,0.3) !important;
        --input--background: rgba(38,39,48,0.6) !important;
        --input--border-color: rgba(255,255,255,0.09) !important;
        --input--color: #fafafa !important;
        background: transparent !important;
      }
      regular-table {
        --table-bgcolor: transparent !important;
        --table-color: #fafafa !important;
        font-family: "Source Sans 3","Source Sans Pro",-apple-system,"Segoe UI",sans-serif !important;
        font-size: 14px !important;
        color: #fafafa !important;
      }
      regular-table thead tr {
        background: rgba(30,32,42,0.85) !important;
      }
      regular-table th {
        font-weight: 600 !important;
        color: #fafafa !important;
        border-right: 1px solid rgba(255,255,255,0.06) !important;
        border-bottom: 1px solid rgba(255,255,255,0.08) !important;
      }
      regular-table th:hover {
        background: rgba(255,255,255,0.04) !important;
      }
      regular-table tbody tr {
        border-bottom: 1px solid rgba(255,255,255,0.04) !important;
      }
      regular-table tbody tr:hover {
        background: rgba(77,163,255,0.06) !important;
      }
      regular-table tbody td {
        border-right: 1px solid rgba(255,255,255,0.04) !important;
        color: #fafafa !important;
      }
      regular-table tbody td:hover {
        background: rgba(77,163,255,0.10) !important;
      }
    `;
    viewerEl.shadowRoot.appendChild(s);
  }

  // Idempotent viewer bootstrap: loads the raw .wasm explicitly and registers
  // the custom elements (deterministic — no self-extracting wasm machinery).
  // If a hot-reload re-runs the module while the element is still registered
  // from the previous copy, reuse the existing element instead of throwing.
  let viewerInit: Promise<void> | null = null;
  let pWorker: any = null;
  let currentTable: any = null;
  function ensureViewer(): Promise<void> {
    if (!viewerInit) {
      viewerInit = init_client(fetch(viewerWasmUrl)).catch((e) => {
        if (customElements.get("perspective-viewer")) {
          console.warn(
            "[viewer] perspective-viewer already registered — reusing existing instance.",
            e,
          );
          return;
        }
        throw e;
      });
    }
    return viewerInit;
  }

  onMount(async () => {
    try {
      await refreshDatasets();
      if (datasets.length > 0 && !$activeDatasetId) {
        $activeDatasetId = datasets[0].id;
      }
      if ($activeDatasetId) await selectDataset($activeDatasetId);
    } catch (e) {
      error = String(e);
    }
  });

  onDestroy(() => {
    loadGeneration++;
    const worker = pWorker;
    pWorker = null;
    currentTable = null;
    if (worker) {
      try {
        void worker.terminate().catch(() => {});
      } catch {
        /* already stopped */
      }
    }
  });

  async function refreshDatasets() {
    datasets = await getDatasets();
    if ($activeDatasetId && !datasets.some((d) => d.id === $activeDatasetId)) {
      $activeDatasetId = null;
    }
  }

  async function selectDataset(id: string) {
    loadingId = id;
    $activeDatasetId = id;
    try {
      meta = await getMeta(id);
      syntax = await getSyntax(id);
      await loadTable(id);
    } finally {
      loadingId = null;
    }
  }

  let loadingId = $state<string | null>(null);

  // Reload when the active dataset is changed externally (e.g. the picker modal).
  $effect(() => {
    const id = $activeDatasetId;
    if (id && meta?.id !== id && loadingId !== id) {
      void selectDataset(id).catch((e) => (error = String(e)));
    }
  });

  async function loadTable(id: string) {
    const gen = ++loadGeneration;
    loading = true;
    error = "";
    try {
      status = "Fetching data…";
      const buf = await withTimeout(getData(id, {}), 15000, "data fetch");
      if (gen !== loadGeneration) return;

      status = "Initializing viewer…";
      await withTimeout(ensureViewer(), 20000, "viewer init");
      if (gen !== loadGeneration) return;

      status = "Starting engine worker…";
      const perspective = (await import("@finos/perspective")).default;
      if (!pWorker) {
        pWorker = await withTimeout(
          perspective.worker(),
          15000,
          "engine worker",
        );
      }
      const worker = pWorker;
      if (gen !== loadGeneration) return;

      status = "Building table…";
      if (currentTable) {
        try {
          await worker.delete_table(currentTable);
        } catch {
          /* table already gone */
        }
        currentTable = null;
      }
      const table = await withTimeout(
        worker.table(new Uint8Array(buf) as unknown as ArrayBuffer),
        20000,
        "table init",
      );
      if (gen !== loadGeneration) {
        try { await worker.delete_table(table); } catch { /* gone */ }
        return;
      }
      currentTable = table;

      status = "Loading grid…";
      await withTimeout((viewerEl as any).load(table), 20000, "viewer load");
      if (gen !== loadGeneration) return;
      await (viewerEl as any).restore({ plugin: "Datagrid" });

      injectViewerStyles();
      status = "";
    } catch (e) {
      if (gen !== loadGeneration) return;
      error = `[${status}] ${e}`;
    } finally {
      if (gen === loadGeneration) loading = false;
    }
  }

  async function onImport(e: Event) {
    const input = e.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    importBusy = true;
    error = "";
    try {
      const m = await importFile(file);
      await refreshDatasets();
      await selectDataset(m.id);
    } catch (err) {
      error = String(err);
    } finally {
      importBusy = false;
      input.value = "";
    }
  }

  async function onDelete() {
    if (!$activeDatasetId) return;
    deleteBusy = true;
    deleteError = "";
    try {
      await deleteDataset($activeDatasetId);
      $activeDatasetId = null;
      meta = null;
      await refreshDatasets();
      deleteArmed = false;
      deleteConfirm = "";
    } catch (err) {
      deleteError = String(err);
    } finally {
      deleteBusy = false;
    }
  }

  function openDeleteConfirm() {
    deleteConfirm = "";
    deleteError = "";
    deleteArmed = true;
    tick().then(() => deleteEl?.focus());
  }

  function closeDeleteConfirm() {
    deleteArmed = false;
    deleteConfirm = "";
    deleteError = "";
  }

  $effect(() => {
    if (deleteArmed) {
      const onKey = (e: KeyboardEvent) => {
        if (e.key === "Escape") closeDeleteConfirm();
      };
      window.addEventListener("keydown", onKey, true);
      return () => window.removeEventListener("keydown", onKey, true);
    }
  });

  async function onReset() {
    if (!$activeDatasetId) return;
    try {
      await resetDataset($activeDatasetId);
      await refreshDatasets();
      await selectDataset($activeDatasetId);
      spreadsheetReload.update((n) => n + 1);
      status = "Dataset reset to original state.";
    } catch (err) {
      error = String(err);
    }
  }

  async function runTransform(ops: unknown[], label: string) {
    if (!$activeDatasetId) return;
    try {
      await transform($activeDatasetId, ops);
      await refreshDatasets();
      await selectDataset($activeDatasetId);
      spreadsheetReload.update((n) => n + 1);
      status = `${label} applied.`;
    } catch (err) {
      error = String(err);
    }
  }

  async function onFilter() {
    if (!filterExpr.trim()) return;
    await runTransform([{ op: "filter", expr: filterExpr.trim() }], "Filter");
    filterExpr = "";
  }

  async function onCompute() {
    if (!computeName.trim() || !computeExpr.trim()) return;
    await runTransform(
      [{ op: "compute", column: computeName.trim(), expr: computeExpr.trim() }],
      "Compute",
    );
    computeName = "";
    computeExpr = "";
  }

  async function onRecode() {
    if (!recodeColumn || !recodeMapping.trim()) return;
    try {
      const mapping = JSON.parse(recodeMapping);
      await runTransform(
        [{ op: "recode", column: recodeColumn, mapping }],
        "Recode",
      );
      recodeMapping = "";
    } catch (err) {
      error = `Recode mapping must be JSON like {"old": "new"}: ${err}`;
    }
  }

  async function onDrop() {
    if (!dropColumns.trim()) return;
    const cols = dropColumns
      .split(",")
      .map((c) => c.trim())
      .filter(Boolean);
    await runTransform([{ op: "drop_columns", columns: cols }], "Drop columns");
    dropColumns = "";
  }

  async function onSort() {
    if (!sortColumn) return;
    await runTransform(
      [{ op: "sort", columns: [{ col: sortColumn, dir: sortDir }] }],
      "Sort",
    );
  }

  async function onMissingValues() {
    if (!mvColumn) return;
    if (mvStrategy === "drop_rows") {
      await runTransform(
        [{ op: "drop_na", columns: [mvColumn] }],
        "Drop missing",
      );
    } else if (mvStrategy === "constant") {
      if (mvConstant === "") return;
      await runTransform(
        [
          {
            op: "fill_na",
            column: mvColumn,
            strategy: "constant",
            value: mvConstant,
          },
        ],
        "Fill missing",
      );
    } else {
      await runTransform(
        [{ op: "fill_na", column: mvColumn, strategy: mvStrategy }],
        "Fill missing",
      );
    }
  }

  async function onMergeRightChange(e: Event) {
    mergeRight = (e.target as HTMLSelectElement).value;
    mergeRightMeta = mergeRight ? await getMeta(mergeRight) : null;
  }

  async function onMerge() {
    if (!$activeDatasetId || !mergeRight) return;
    try {
      const m = await mergeDatasets({
        left: $activeDatasetId,
        right: mergeRight,
        how: mergeHow as "append" | "join",
        name: mergeName || undefined,
        left_on: mergeLeftOn || undefined,
        right_on: mergeRightOn || undefined,
      });
      await refreshDatasets();
      await selectDataset(m.id);
      status = `Merged into ${m.id}.`;
      mergeRight = "";
      mergeName = "";
      mergeRightMeta = null;
    } catch (err) {
      error = String(err);
    }
  }

  function switchTab(t: "data" | "sheet" | "variables") {
    tab = t;
    if (t === "sheet") sheetMounted = true; // mount lazily so Univer gets a real width
    if (t === "data") {
      // The viewer stays mounted (hidden via display:none) so its table
      // survives tab switches; nudge it to recompute its layout.
      tick().then(() => (viewerEl as any)?.notifyResize?.());
    }
  }

  function onVariablesUpdated() {
    if ($activeDatasetId) {
      getMeta($activeDatasetId)
        .then((m) => (meta = m))
        .catch((e) => (error = String(e)));
    }
  }

  async function onDatasetEdited() {
    if (!$activeDatasetId) return;
    try {
      await refreshDatasets();
      meta = await getMeta($activeDatasetId);
      console.log(
        "[datapage] meta refreshed:",
        meta.variables.map((v) => v.name),
      );
      await loadTable($activeDatasetId);
      console.log("[datapage] perspective table reloaded");
    } catch (e) {
      console.error("[datapage] refresh failed", e);
      error = String(e);
    }
  }

  $effect(() => {
    if ($variablesUpdated === 0) return;
    onVariablesUpdated();
  });

  $effect(() => {
    if ($datasetEdited === 0) return;
    onDatasetEdited();
  });

  const numericVars = $derived(
    (meta?.variables ?? []).filter((v) =>
      [
        "DOUBLE",
        "FLOAT",
        "REAL",
        "DECIMAL",
        "BIGINT",
        "INTEGER",
        "INT",
        "SMALLINT",
        "TINYINT",
        "HUGEINT",
        "UTINYINT",
        "UINTEGER",
        "UBIGINT",
        "USMALLINT",
      ].includes(v.type.toUpperCase()),
    ),
  );
</script>

<div class="card">
  <div style="display: flex; gap: 10px; align-items: flex-end; flex-wrap: wrap">
    <div style="flex: 1; min-width: 220px">
      <label for="ds-select">Dataset</label>
      <button id="ds-select" class="dataset-btn" onclick={() => openDatasetPicker()}>
        <span class="db-label">{activeInfo?.label ?? "Select a dataset"}</span>
        <span class="db-meta">
          {#if activeInfo}{activeInfo.n.toLocaleString()} rows{#if activeInfo.n_vars} · {activeInfo.n_vars} vars{/if}{/if}
        </span>
        <span class="db-browse">Browse datasets ▾</span>
      </button>
    </div>
    <div>
      <label for="import-file">Import CSV / XLSX / SAV</label>
      <input
        id="import-file"
        type="file"
        accept=".csv,.xlsx,.xlsm,.sav"
        onchange={onImport}
        disabled={importBusy}
      />
    </div>
    <div>
      <label id="actions-label">Dataset actions</label>
      <div style="display: flex; gap: 8px" aria-labelledby="actions-label">
        <button class="secondary" onclick={onReset} disabled={!$activeDatasetId}
          >Reset to original</button
        >
        <button
          class="secondary danger"
          onclick={openDeleteConfirm}
          disabled={!$activeDatasetId}>Delete</button
        >
      </div>
    </div>
    <div>
      <label id="transforms-label">Transforms</label>
      <button
        class="secondary"
        aria-labelledby="transforms-label"
        onclick={() => (showTransforms = !showTransforms)}
      >
        {showTransforms ? "Hide" : "Show"} transform tools
      </button>
    </div>
  </div>

  {#if activeInfo && (activeInfo.description || activeInfo.license || activeInfo.origin || activeInfo.tags?.length)}
    <div class="ds-provenance">
      {#if activeInfo.description}<span>{activeInfo.description}</span>{/if}
      {#if activeInfo.origin}<span class="muted">Source: {activeInfo.origin}</span>{/if}
      {#if activeInfo.license}<span class="ds-license">{activeInfo.license}</span>{/if}
      {#if activeInfo.tags?.length}
        {#each activeInfo.tags as tag (tag)}<span class="ds-tag">{tag}</span>{/each}
      {/if}
    </div>
  {/if}

  <div style="display: flex; gap: 8px; margin: 14px 0 0" role="tablist" aria-label="Dataset views">
    <button
      class="secondary"
      class:active-tab={tab === "data"}
      role="tab"
      id="data-tab"
      aria-selected={tab === "data"}
      aria-controls="data-panel"
      onclick={() => switchTab("data")}
    >
      Data View
    </button>
    <button
      class="secondary"
      class:active-tab={tab === "sheet"}
      role="tab"
      id="sheet-tab"
      aria-selected={tab === "sheet"}
      aria-controls="sheet-panel"
      onclick={() => switchTab("sheet")}
    >
      Spreadsheet
    </button>
    <button
      class="secondary"
      class:active-tab={tab === "variables"}
      role="tab"
      id="variables-tab"
      aria-selected={tab === "variables"}
      aria-controls="variables-panel"
      onclick={() => switchTab("variables")}
    >
      Variable View
    </button>
  </div>

  {#if error}
    <div class="sec sec-error">{error}</div>
  {/if}
  {#if loading && tab === "data"}
    <div class="sec sec-blue">{status}</div>
  {/if}
</div>

{#if showTransforms}
  <div class="card">
    <h3>Transform Tools</h3>
    <div
      style="display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px"
    >
      <div>
        <label for="tf-filter">Filter cases (SQL WHERE expression)</label>
        <input
          id="tf-filter"
          type="text"
          bind:value={filterExpr}
          placeholder="species = 'setosa'"
        />
        <div style="margin-top: 8px">
          <button onclick={onFilter}>Apply filter</button>
        </div>
      </div>
      <div>
        <label for="tf-cname">Compute variable — name</label>
        <input
          id="tf-cname"
          type="text"
          bind:value={computeName}
          placeholder="sepal_ratio"
        />
        <label for="tf-cexpr">Expression</label>
        <input
          id="tf-cexpr"
          type="text"
          bind:value={computeExpr}
          placeholder="sepal_length / sepal_width"
        />
        <div style="margin-top: 8px">
          <button onclick={onCompute}>Compute</button>
        </div>
      </div>
      <div>
        <label for="tf-rcol">Recode — column</label>
        <select id="tf-rcol" bind:value={recodeColumn}>
          <option value="">Select…</option>
          {#each meta?.variables ?? [] as v (v.name)}
            <option value={v.name}>{v.name}</option>
          {/each}
        </select>
        <label for="tf-rmap">Mapping (JSON)</label>
        <input
          id="tf-rmap"
          type="text"
          bind:value={recodeMapping}
          placeholder={recodePlaceholder}
        />
        <div style="margin-top: 8px">
          <button onclick={onRecode}>Recode</button>
        </div>
      </div>
      <div>
        <label for="tf-drop">Drop columns (comma-separated)</label>
        <input
          id="tf-drop"
          type="text"
          bind:value={dropColumns}
          placeholder="col_a, col_b"
        />
        <div style="margin-top: 8px">
          <button onclick={onDrop}>Drop</button>
        </div>
      </div>
      <div>
        <label for="tf-sort">Sort by column</label>
        <div style="display: flex; gap: 8px">
          <select id="tf-sort" bind:value={sortColumn} style="flex: 1">
            <option value="">Select…</option>
            {#each numericVars as v (v.name)}
              <option value={v.name}>{v.name}</option>
            {/each}
          </select>
          <select bind:value={sortDir} style="width: 90px">
            <option value="asc">Asc</option>
            <option value="desc">Desc</option>
          </select>
        </div>
        <div style="margin-top: 8px">
          <button onclick={onSort}>Sort</button>
        </div>
      </div>
      <div>
        <label for="tf-mvcol">Missing values — column</label>
        <select id="tf-mvcol" bind:value={mvColumn}>
          <option value="">Select…</option>
          {#each meta?.variables ?? [] as v (v.name)}
            <option value={v.name}>{v.name}</option>
          {/each}
        </select>
        <label for="tf-mvstrat">Action</label>
        <select id="tf-mvstrat" bind:value={mvStrategy}>
          <option value="drop_rows">Drop rows with missing</option>
          <option value="mean">Fill with mean</option>
          <option value="median">Fill with median</option>
          <option value="constant">Fill with constant</option>
        </select>
        {#if mvStrategy === "constant"}
          <label for="tf-mvconst">Constant</label>
          <input
            id="tf-mvconst"
            type="text"
            bind:value={mvConstant}
            placeholder="0 or NA"
          />
        {/if}
        <div style="margin-top: 8px">
          <button onclick={onMissingValues}>Apply</button>
        </div>
      </div>
      <div>
        <label for="tf-mright">Merge with dataset</label>
        <select id="tf-mright" value={mergeRight} onchange={onMergeRightChange}>
          <option value="">Select…</option>
          {#each datasets.filter((d) => d.id !== $activeDatasetId) as d (d.id)}
            <option value={d.id}>{d.label}</option>
          {/each}
        </select>
        <label for="tf-mhow">Mode</label>
        <select id="tf-mhow" bind:value={mergeHow}>
          <option value="append">Append rows (union by name)</option>
          <option value="join">Inner join</option>
        </select>
        {#if mergeHow === "join"}
          <div style="display: flex; gap: 8px">
            <div style="flex: 1">
              <label for="tf-mlo">This dataset column</label>
              <select id="tf-mlo" bind:value={mergeLeftOn}>
                <option value="">Select…</option>
                {#each meta?.variables ?? [] as v (v.name)}
                  <option value={v.name}>{v.name}</option>
                {/each}
              </select>
            </div>
            <div style="flex: 1">
              <label for="tf-mro">Other dataset column</label>
              <select id="tf-mro" bind:value={mergeRightOn}>
                <option value="">Select…</option>
                {#each mergeRightMeta?.variables ?? [] as v (v.name)}
                  <option value={v.name}>{v.name}</option>
                {/each}
</select>
</div>
    </div>
{/if}
        <label for="tf-mname">New dataset name (optional)</label>
        <input
          id="tf-mname"
          type="text"
          bind:value={mergeName}
          placeholder="merged_dataset"
        />
        <div style="margin-top: 8px">
          <button onclick={onMerge}>Merge</button>
        </div>
      </div>
    </div>
  </div>
{/if}

<div
  role="tabpanel"
  id="data-panel"
  aria-labelledby="data-tab"
  style="display: {tab === 'data' ? 'block' : 'none'}"
>
  <perspective-viewer
    bind:this={viewerEl}
    theme="Pro Dark"
    style="height: 60vh; width: 100%"
  ></perspective-viewer>
  {#if meta && meta.n > 500000}
    <div class="sec sec-amber">
      Showing first 500,000 rows. Server-side paging for larger datasets lands
      in Phase 1 grid spike.
    </div>
  {/if}
</div>
{#if $activeDatasetId && sheetMounted}
  <div
    role="tabpanel"
    id="sheet-panel"
    aria-labelledby="sheet-tab"
    style="display: {tab === 'sheet' ? 'block' : 'none'}"
  >
    <SpreadsheetView datasetId={$activeDatasetId} />
  </div>
{/if}
{#if tab === "variables" && meta}
  <div role="tabpanel" id="variables-panel" aria-labelledby="variables-tab">
    <VariableView datasetId={meta.id} variables={meta.variables} />
  </div>
{/if}

{#if syntax.length > 0}
  <details class="card">
    <summary>Syntax log ({syntax.length} commands)</summary>
    <pre>{syntax.map((s) => s.syntax).join("\n")}</pre>
  </details>
{/if}

{#if deleteArmed}
  <div class="del-root" use:trapFocus>
    <button
      class="del-backdrop"
      aria-label="Cancel delete"
      onclick={closeDeleteConfirm}
    ></button>
    <div
      class="del-modal"
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="del-title"
      tabindex="-1"
    >
      <h3 id="del-title">Delete dataset</h3>
      <p>
        This permanently deletes
        <strong>{datasets.find((d) => d.id === $activeDatasetId)?.label ?? $activeDatasetId}</strong>.
        Type the dataset name to confirm:
      </p>
      <input
        type="text"
        bind:value={deleteConfirm}
        placeholder={datasets.find((d) => d.id === $activeDatasetId)?.label ?? ""}
        aria-label="Dataset name to confirm deletion"
      />
      {#if deleteError}
        <div class="sec sec-error">{deleteError}</div>
      {/if}
      <div class="del-actions">
        <button class="secondary" onclick={closeDeleteConfirm}>Cancel</button>
        <button
          bind:this={deleteEl}
          class="danger"
          disabled={deleteBusy || deleteConfirm !== (datasets.find((d) => d.id === $activeDatasetId)?.label ?? "")}
          onclick={onDelete}
        >
          {deleteBusy ? "Deleting…" : "Delete dataset"}
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  .active-tab {
    border-color: var(--accent);
    color: var(--text);
    background: rgba(62, 64, 78, 0.6);
    -webkit-backdrop-filter: blur(8px);
    backdrop-filter: blur(8px);
  }

  .del-root {
    position: fixed;
    inset: 0;
    z-index: 2000;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }

  .del-backdrop {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    background: rgba(10, 11, 15, 0.72);
    border: 0;
    border-radius: 0;
    padding: 0;
    box-shadow: none;
    filter: none;
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
  }

  .del-modal {
    position: relative;
    width: min(440px, 100%);
    background: rgba(24, 27, 36, 0.96);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
  }

  .del-modal h3 {
    margin: 0 0 8px;
  }

  .del-modal input {
    width: 100%;
    box-sizing: border-box;
    margin-top: 4px;
  }

  .del-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 14px;
  }

  pre {
    font-family: Consolas, monospace;
    font-size: 13px;
    white-space: pre-wrap;
  }

  .dataset-btn {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 10px;
    text-align: left;
    background: rgba(20, 21, 28, 0.7);
    border: 1px solid var(--border-soft);
    border-radius: 10px;
    padding: 9px 12px;
    color: var(--text);
    cursor: pointer;
  }
  .dataset-btn:hover { border-color: var(--accent); }
  .db-label { font-weight: 600; }
  .db-meta { color: var(--muted); font-size: 12px; }
  .db-browse { margin-left: auto; color: var(--accent); font-size: 12px; white-space: nowrap; }

  .ds-provenance {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 14px;
    align-items: center;
    margin-top: 10px;
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  .ds-license {
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11px;
  }
  .ds-tag {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 11px;
  }
</style>
