<script lang="ts">
  import "@finos/perspective-viewer-datagrid";
  import "@finos/perspective-viewer/dist/css/themes.css";
  import { init_client } from "@finos/perspective-viewer";
  import viewerWasmUrl from "@finos/perspective-viewer/dist/wasm/perspective-viewer.wasm?url";
  import { onDestroy, onMount, tick } from "svelte";
  import {
    deleteDataset,
    downloadDatasetCsv,
    getCount,
    getData,
    getDatasets,
    getGridState,
    getMeta,
    getReadiness,
    getSummary,
    getSyntax,
    importFile,
    fileSheets,
    downloadDataset,
    EXPORT_FORMATS,
    type ImportOptions,
    mergeDatasets,
    resetDataset,
    setGridState,
    transform,
    type Readiness,
  } from "../api";
  import {
    activeDatasetId,
    datasetEdited,
    spreadsheetReload,
    variablesUpdated,
    openDatasetPicker,
    dataFloatOpen,
    selectedRows,
  } from "../stores";
  import { analyze } from "../api";
  import { engineOnline } from "../health";
  import { defaultDatasetId } from "../datasetSelect";
  import { endImport, openSpreadsheet, pendingImportFile } from "../launch";
  import type {
    DatasetInfo,
    DatasetMeta,
    DatasetSummary,
    SyntaxEntry,
  } from "../types";
  import VariableView from "./VariableView.svelte";
  import SpreadsheetView from "./SpreadsheetView.svelte";
  import DatasetSummaryPanel from "./DatasetSummaryPanel.svelte";
  import { trapFocus } from "../focus-trap";
  import "../../app.css";

  let datasets = $state<DatasetInfo[]>([]);
  const activeInfo = $derived(
    datasets.find((d) => d.id === $activeDatasetId) ?? null,
  );
  let meta = $state<DatasetMeta | null>(null);
  let syntax = $state<SyntaxEntry[]>([]);
  let tab = $state<"data" | "sheet" | "variables">("data");
  let sheetMounted = $state(false);
  let loading = $state(false);
  let error = $state("");
  // What an import could not keep (for example a multiple-response set it had to skip).
  let importNotes = $state<string[]>([]);
  let importNotesFor = $state("");
  // Shown only for the dataset the import made; gone when another one is opened or it is dismissed.
  const shownNotes = $derived(importNotesFor === $activeDatasetId ? importNotes : []);
  // Going to another dataset ends the notes for good: they do not come back on return.
  $effect(() => {
    if (importNotesFor && importNotesFor !== $activeDatasetId) {
      importNotes = [];
      importNotesFor = "";
    }
  });
  let status = $state("");
  let importBusy = $state(false);
  let showTransforms = $state(false);
  let viewerEl = $state<HTMLElement | undefined>(undefined);
  let loadGeneration = 0;

  // column summary modal
  let summary = $state<DatasetSummary | null>(null);
  let summaryLoading = $state(false);
  let showColumns = $state(false);
  let toolbarBusy = $state("");

  // readiness scan modal
  let readiness = $state<Readiness | null>(null);
  let readinessLoading = $state(false);
  let readinessError = $state<string | null>(null);
  let showReadiness = $state(false);

  async function openReadiness() {
    if (!$activeDatasetId) return;
    showReadiness = true;
    readinessLoading = true;
    readinessError = null;
    try {
      readiness = await getReadiness($activeDatasetId);
    } catch (e) {
      readinessError = String(e);
    } finally {
      readinessLoading = false;
    }
  }

  // grid paging / search / column visibility / persisted view state
  const PAGE_SIZES = [1000, 5000, 10000, 50000];
  let pageSize = $state(10000);
  let pageOffset = $state(0);
  let totalRows = $state(0);
  let matchedRows = $state(0);
  let searchInput = $state("");
  let searchTerm = $state("");
  let hiddenCols = $state<Set<string>>(new Set());
  let viewConfig = $state<Record<string, unknown> | null>(null);
  let configSaveTimer: ReturnType<typeof setTimeout> | undefined;
  let searchTimer: ReturnType<typeof setTimeout> | undefined;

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

  // Perspective theming lives in the global stylesheet (app.css): CSS custom
  // properties penetrate the viewer's shadow DOM, so no runtime injection.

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

  let initialLoadFailed = $state(false);

  async function loadInitialData() {
    error = "";
    try {
      await refreshDatasets();
      if (!$activeDatasetId) {
        const fallback = defaultDatasetId(datasets);
        if (fallback) $activeDatasetId = fallback;
      }
      if ($activeDatasetId) await selectDataset($activeDatasetId);
      initialLoadFailed = false;
    } catch (e) {
      initialLoadFailed = true;
      error = String(e);
    }
  }

  onMount(() => {
    void loadInitialData();
  });

  // The splash gives the engine time to start, but if it is slower than the
  // forced-ready timeout the page mounts offline. Retry as soon as health
  // polling sees the engine instead of leaving an empty grid.
  $effect(() => {
    if ($engineOnline === true && initialLoadFailed) {
      void loadInitialData();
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
    searchInput = "";
    searchTerm = "";
    pageOffset = 0;
    try {
      meta = await getMeta(id);
      syntax = await getSyntax(id);
      void loadSummary(id);
      await loadViewState(id);
      await loadPage();
    } finally {
      loadingId = null;
    }
  }

  let brushNote = $state("");
  // Graph selections carry table row positions (DuckDB rowid), so Select Cases can keep exactly those rows.
  async function useBrushSelection() {
    const sel = $selectedRows;
    if (!sel) return;
    brushNote = "";
    try {
      const rows = [...new Set(sel.rows)].sort((a, b) => a - b);
      await analyze({ test_id: "prep_select_cases", dataset_id: sel.datasetId,
        params: { expr: `rowid IN (${rows.join(",")})` } });
      brushNote = "Select Cases is on for these rows.";
      $datasetEdited = $datasetEdited + 1;
    } catch (e) {
      brushNote = e instanceof Error ? e.message : String(e);
    }
  }

  async function loadViewState(id: string) {
    pageSize = 10000;
    pageOffset = 0;
    hiddenCols = new Set();
    viewConfig = null;
    try {
      const raw = await getGridState(id, "grid_view");
      if (!raw) return;
      const s = JSON.parse(raw);
      if (PAGE_SIZES.includes(s.pageSize)) pageSize = s.pageSize;
      hiddenCols = new Set<string>(Array.isArray(s.hidden) ? s.hidden : []);
      viewConfig = s.config && typeof s.config === "object" ? s.config : null;
    } catch {
      /* ignore malformed persisted state */
    }
  }

  function saveViewState() {
    if (!$activeDatasetId) return;
    clearTimeout(configSaveTimer);
    configSaveTimer = setTimeout(() => {
      const id = $activeDatasetId;
      if (!id) return;
      let cfg: unknown = null;
      try {
        cfg = (viewerEl as any)?.save?.() ?? null;
      } catch {
        cfg = null;
      }
      const payload = JSON.stringify({
        pageSize,
        hidden: [...hiddenCols],
        config: cfg,
      });
      void setGridState(id, "grid_view", payload).catch(() => {});
    }, 500);
  }

  async function loadSummary(id: string) {
    summaryLoading = true;
    try {
      summary = await getSummary(id);
    } catch {
      summary = null;
    } finally {
      summaryLoading = false;
    }
  }

  async function exportCsv() {
    if (!$activeDatasetId) return;
    toolbarBusy = "export";
    error = "";
    try {
      const notes = exportFormat === "csv"
        ? ((await downloadDatasetCsv($activeDatasetId)) ? "" : null)
        : await downloadDataset($activeDatasetId, exportFormat);
      if (notes === null) return; // save dialog cancelled
      const label = EXPORT_FORMATS.find((f) => f.value === exportFormat)?.label ?? exportFormat;
      status = `Dataset exported as ${label}.${notes ? " " + notes : ""}`;
    } catch (e) {
      error = String(e);
    } finally {
      toolbarBusy = "";
    }
  }

  function copyView() {
    try {
      (viewerEl as any)?.copy?.();
      status = "Copied selection to clipboard.";
    } catch {
      /* copy unsupported in this Perspective build */
    }
  }

  function resetView() {
    viewConfig = null;
    pageSize = 10000;
    pageOffset = 0;
    hiddenCols = new Set();
    try {
      (viewerEl as any)?.restore?.({ plugin: "Datagrid" });
    } catch {
      /* ignore */
    }
    saveViewState();
    void loadPage();
  }

  let loadingId = $state<string | null>(null);

  // Reload when the active dataset is changed externally (e.g. the picker modal).
  // A failed load is not retried for the same dataset: selectDataset clears
  // loadingId when it fails, which re-runs this effect, and with the engine
  // unreachable that looped thousands of requests a second. Choosing a
  // dataset again (or another one) still loads it.
  let autoLoadFailed: string | null = null;
  let autoLoadSeen: string | null = null;
  $effect(() => {
    const id = $activeDatasetId;
    if (id !== autoLoadSeen) {
      autoLoadSeen = id;
      autoLoadFailed = null;
    }
    if (id && meta?.id !== id && loadingId !== id && autoLoadFailed !== id) {
      autoLoadFailed = id;
      void selectDataset(id).then(
        () => {
          if (autoLoadFailed === id) autoLoadFailed = null;
        },
        (e) => (error = String(e)),
      );
    }
  });

  // ── columns / paging helpers ──
  const columnMeta = $derived(meta?.variables ?? []);
  const allColumns = $derived(columnMeta.map((v) => v.name));
  const visibleColumns = $derived(allColumns.filter((c) => !hiddenCols.has(c)));

  const pageStart = $derived(
    matchedRows === 0 ? 0 : Math.min(pageOffset + 1, matchedRows),
  );
  const pageEnd = $derived(Math.min(pageOffset + pageSize, matchedRows));
  const canPrev = $derived(pageOffset > 0);
  const canNext = $derived(pageOffset + pageSize < matchedRows);

  function firstPage() {
    if (!canPrev) return;
    pageOffset = 0;
    void loadPage();
  }
  function prevPage() {
    if (!canPrev) return;
    pageOffset = Math.max(0, pageOffset - pageSize);
    void loadPage();
  }
  function nextPage() {
    if (!canNext) return;
    pageOffset += pageSize;
    void loadPage();
  }
  function onPageSize(e: Event) {
    pageSize = Number((e.currentTarget as HTMLSelectElement).value);
    pageOffset = 0;
    saveViewState();
    void loadPage();
  }
  function onSearchInput(e: Event) {
    searchInput = (e.currentTarget as HTMLInputElement).value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      searchTerm = searchInput.trim();
      pageOffset = 0;
      void loadPage();
    }, 350);
  }
  function toggleColumn(name: string) {
    const next = new Set(hiddenCols);
    if (next.has(name)) next.delete(name);
    else {
      if (visibleColumns.length <= 1) return; // never hide every column
      next.add(name);
    }
    hiddenCols = next;
    saveViewState();
    void loadPage();
  }
  function showAllColumns() {
    hiddenCols = new Set();
    saveViewState();
    void loadPage();
  }

  async function loadPage() {
    const id = $activeDatasetId;
    if (!id) return;
    const gen = ++loadGeneration;
    loading = true;
    error = "";
    try {
      status = "Counting rows…";
      const counts = await withTimeout(
        getCount(id, searchTerm || undefined),
        15000,
        "count",
      );
      if (gen !== loadGeneration) return;
      totalRows = counts.total;
      matchedRows = counts.matched;
      if (matchedRows > 0 && pageOffset >= matchedRows) {
        pageOffset =
          Math.max(0, Math.ceil(matchedRows / pageSize) - 1) * pageSize;
      }

      status = "Fetching data…";
      const buf = await withTimeout(
        getData(id, {
          labels: true,
          offset: pageOffset,
          limit: pageSize,
          search: searchTerm || undefined,
          columns: visibleColumns.length ? visibleColumns : undefined,
        }),
        20000,
        "data fetch",
      );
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
        try {
          await worker.delete_table(table);
        } catch {
          /* gone */
        }
        return;
      }
      currentTable = table;

      status = "Loading grid…";
      await withTimeout((viewerEl as any).load(table), 20000, "viewer load");
      if (gen !== loadGeneration) return;
      const cfg =
        viewConfig && Object.keys(viewConfig).length
          ? viewConfig
          : { plugin: "Datagrid" };
      await (viewerEl as any).restore(cfg);

      status = "";
    } catch (e) {
      if (gen !== loadGeneration) return;
      error = `[${status}] ${e}`;
    } finally {
      if (gen === loadGeneration) loading = false;
    }
  }

  // Persist the grid's grouping/sort/column-order config when it changes.
  $effect(() => {
    const el = viewerEl as any;
    if (!el?.addEventListener) return;
    const onCfg = () => saveViewState();
    el.addEventListener("perspective-config-update", onCfg);
    return () => el.removeEventListener("perspective-config-update", onCfg);
  });

  // Spreadsheets and text files get options (sheet, range, locale) before importing.
  let pendingFile = $state<File | null>(null);
  let pendingKind = $state<"sheet" | "text" | null>(null);
  let sheetNames = $state<string[]>([]);
  let importOpts = $state<ImportOptions>({});

  async function onImport(e: Event) {
    const input = e.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    await startImport(file);
  }

  // Also used for a file chosen on the launch prompt.
  async function startImport(file: File) {
    const ext = file.name.toLowerCase().split(".").pop() ?? "";
    error = "";
    importOpts = {};
    if (["xlsx", "xlsm", "ods"].includes(ext)) {
      try {
        sheetNames = await fileSheets(file);
      } catch (err) {
        error = String(err);
        endImport(false);
        return;
      }
      if (sheetNames.length > 1 || ext !== "ods") {
        pendingFile = file;
        pendingKind = "sheet";
        importOpts = { sheet: sheetNames[0] };
        return;
      }
    } else if (["csv", "tsv", "txt"].includes(ext)) {
      pendingFile = file;
      pendingKind = "text";
      return;
    }
    await runImport(file, {});
  }

  async function runImport(file: File, options: ImportOptions) {
    importBusy = true;
    error = "";
    importNotes = [];
    try {
      const clean = Object.fromEntries(Object.entries(options).filter(([, v]) => v !== "" && v !== undefined));
      const m = await importFile(file, clean);
      pendingFile = null;
      pendingKind = null;
      await refreshDatasets();
      await selectDataset(m.id);
      importNotes = m.import_notes ?? [];
      importNotesFor = m.id;
      endImport(false);
    } catch (err) {
      error = String(err);
      endImport(false);
    } finally {
      importBusy = false;
    }
  }

  // A file chosen on the launch prompt arrives here.
  $effect(() => {
    const file = $pendingImportFile;
    if (!file) return;
    pendingImportFile.set(null);
    void startImport(file);
  });

  // The launch prompt's "define variables" flow asks for the spreadsheet view.
  // Skip the value seen on mount: DataPage may remount after a create.
  let lastOpenSpreadsheet = $openSpreadsheet;
  $effect(() => {
    const n = $openSpreadsheet;
    if (n === lastOpenSpreadsheet) return;
    lastOpenSpreadsheet = n;
    const id = $activeDatasetId;
    if (!id) return;
    void (async () => {
      try {
        await refreshDatasets();
        await selectDataset(id);
        switchTab("sheet");
      } catch (e) {
        error = String(e);
      }
    })();
  });

  let exportFormat = $state("csv");

  async function onDelete() {
    if (!$activeDatasetId) return;
    deleteBusy = true;
    deleteError = "";
    try {
      await deleteDataset($activeDatasetId);
      $activeDatasetId = null;
      meta = null;
      summary = null;
      await refreshDatasets();
      const next = defaultDatasetId(datasets);
      if (next) await selectDataset(next);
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
    if (!deleteArmed && !showColumns && !resetArmed) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (resetArmed) {
        e.stopPropagation();
        resetArmed = false;
      } else if (deleteArmed) closeDeleteConfirm();
      else if (showColumns) showColumns = false;
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  // Reset clears everything typed, so confirm first.
  let resetArmed = $state(false);
  let resetEl = $state<HTMLButtonElement | null>(null);

  function onReset() {
    if (!$activeDatasetId) return;
    if (activeInfo?.hand_made) {
      resetArmed = true;
      tick().then(() => resetEl?.focus());
      return;
    }
    void doReset();
  }

  async function doReset() {
    resetArmed = false;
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
      void loadSummary($activeDatasetId);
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
      void loadSummary($activeDatasetId);
      await loadPage();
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
    <div style="flex: 1; min-width: 340px">
      <label for="ds-select">Dataset</label>
      <button
        id="ds-select"
        class="dataset-btn"
        onclick={() => openDatasetPicker()}
      >
        <span class="db-label">{activeInfo?.label ?? "Select a dataset"}</span>
        <span class="db-meta">
          {#if activeInfo}{activeInfo.n.toLocaleString()} rows{#if activeInfo.n_vars}
              · {activeInfo.n_vars} vars{/if}{/if}
        </span>
        <span class="db-browse">Browse datasets ▾</span>
      </button>
    </div>
    <div>
      <label for="import-file">Import data (CSV, Excel, ODS, SPSS, Stata, SAS, R, Parquet)</label>
      <input
        id="import-file"
        type="file"
        accept=".csv,.tsv,.txt,.xlsx,.xlsm,.ods,.sav,.zsav,.por,.dta,.sas7bdat,.xpt,.rds,.parquet"
        onchange={onImport}
        disabled={importBusy}
      />
      {#if pendingFile}
        <div class="import-options">
          <strong>{pendingFile.name}</strong>
          {#if pendingKind === "sheet"}
            <label>Sheet
              <select bind:value={importOpts.sheet}>
                {#each sheetNames as s}<option value={s}>{s}</option>{/each}
              </select>
            </label>
            {#if !pendingFile.name.toLowerCase().endsWith(".ods")}
              <label>Cell range (optional)
                <input type="text" bind:value={importOpts.range} placeholder="A1:F200, first row = names" />
              </label>
            {/if}
          {:else}
            <label>Delimiter
              <select bind:value={importOpts.delimiter}>
                <option value="">Detect (comma)</option><option value="semicolon">Semicolon</option>
                <option value="tab">Tab</option><option value="pipe">Pipe</option><option value="space">Spaces</option>
              </select>
            </label>
            <label>Decimal mark
              <select bind:value={importOpts.decimal}><option value="">Point (1.5)</option><option value=",">Comma (1,5)</option></select>
            </label>
            <label>Thousands separator
              <select bind:value={importOpts.thousands}>
                <option value="">None</option><option value=",">Comma</option><option value=".">Point</option>
                <option value=" ">Space</option>
              </select>
            </label>
            <label>Encoding
              <select bind:value={importOpts.encoding}>
                <option value="">UTF-8</option><option value="latin-1">Latin-1 (ISO-8859-1)</option>
                <option value="cp1252">Windows-1252</option><option value="utf-16">UTF-16</option>
              </select>
            </label>
            <label>Missing-value codes
              <input type="text" bind:value={importOpts.missing} placeholder="e.g. -99, NA" />
            </label>
          {/if}
          <div style="display: flex; gap: 8px">
            <button onclick={() => pendingFile && runImport(pendingFile, importOpts)} disabled={importBusy}>Import</button>
            <button class="secondary" onclick={() => { pendingFile = null; pendingKind = null; endImport(true); }}>Cancel</button>
          </div>
        </div>
      {/if}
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

  {#if $selectedRows && $selectedRows.datasetId === $activeDatasetId}
    <div class="brush-banner" role="status">
      <span>{$selectedRows.rows.length.toLocaleString()} rows selected in a graph.</span>
      <button class="btn" onclick={useBrushSelection}>Use as Select Cases</button>
      <button class="btn ghost" onclick={() => selectedRows.set(null)}>Clear</button>
      {#if brushNote}<span class="muted">{brushNote}</span>{/if}
    </div>
  {/if}

  {#if activeInfo && (activeInfo.description || activeInfo.license || activeInfo.origin || activeInfo.tags?.length)}
    <div class="ds-provenance">
      {#if activeInfo.description}<span>{activeInfo.description}</span>{/if}
      {#if activeInfo.origin}<span class="muted"
          >Source: {activeInfo.origin}</span
        >{/if}
      {#if activeInfo.license}<span class="ds-license"
          >{activeInfo.license}</span
        >{/if}
      {#if activeInfo.tags?.length}
        {#each activeInfo.tags as tag (tag)}<span class="ds-tag">{tag}</span
          >{/each}
      {/if}
    </div>
  {/if}

  <div
    style="display: flex; gap: 8px; margin: 14px 0 0"
    role="tablist"
    aria-label="Dataset views"
  >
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
  {#if shownNotes.length}
    <div class="sec sec-blue" role="status" style="display:flex;gap:10px;align-items:flex-start">
      <div style="flex:1">{#each shownNotes as note}<div>{note}</div>{/each}</div>
      <button class="ghost small" aria-label="Dismiss import notes" onclick={() => (importNotes = [])}>Dismiss</button>
    </div>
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
  <div class="grid-toolbar">
    <input
      class="grid-search"
      type="search"
      placeholder="Search all columns…"
      value={searchInput}
      oninput={onSearchInput}
      aria-label="Search all columns"
    />
    <span class="muted">
      {#if searchTerm}
        {matchedRows.toLocaleString()} of {totalRows.toLocaleString()} matched
      {:else}
        {totalRows.toLocaleString()} rows
      {/if}
      · {visibleColumns.length}/{allColumns.length} cols
    </span>
    <span
      class="ro-badge secondary danger"
      title="The grid is read-only — edit values in the Spreadsheet tab"
      >Read-only</span
    >
    <span class="grow"></span>
    <select
      class="page-size"
      value={pageSize}
      onchange={onPageSize}
      title="Rows per page"
      aria-label="Rows per page"
    >
      {#each PAGE_SIZES as ps (ps)}
        <option value={ps}>{ps.toLocaleString()}/page</option>
      {/each}
    </select>
    <div class="pager">
      <button
        class="secondary small"
        onclick={firstPage}
        disabled={!canPrev}
        title="First page">«</button
      >
      <button
        class="secondary small"
        onclick={prevPage}
        disabled={!canPrev}
        title="Previous page">‹</button
      >
      <span class="range"
        >{pageStart.toLocaleString()}–{pageEnd.toLocaleString()}</span
      >
      <button
        class="secondary small"
        onclick={nextPage}
        disabled={!canNext}
        title="Next page">›</button
      >
    </div>
    <details class="col-picker">
      <summary class="secondary small">Columns</summary>
      <div class="col-picker-menu">
        <button class="ghost small" onclick={showAllColumns}>Show all</button>
        {#each columnMeta as v (v.name)}
          <label class="col-opt">
            <input
              type="checkbox"
              checked={!hiddenCols.has(v.name)}
              onchange={() => toggleColumn(v.name)}
            />
            <span>{v.label ?? v.name}</span>
          </label>
        {/each}
      </div>
    </details>
    <button class="secondary small" onclick={copyView}>Copy</button>
    <button class="secondary small" onclick={resetView}>Reset view</button>
    <select class="small" style="width: auto; flex: 0 0 auto" bind:value={exportFormat} aria-label="Export format">
      {#each EXPORT_FORMATS as f}<option value={f.value}>{f.label}</option>{/each}
    </select>
    <button
      class="secondary small"
      onclick={exportCsv}
      disabled={!$activeDatasetId || toolbarBusy === "export"}
    >
      {toolbarBusy === "export" ? "Exporting…" : "Export"}
    </button>
    <button
      class="secondary small"
      class:active-tab={showColumns}
      aria-expanded={showColumns}
      onclick={() => (showColumns = !showColumns)}
    >
      Summary
    </button>
    <button
      class="secondary small"
      onclick={() => dataFloatOpen.set(true)}
      title="Open a floating, resizable data viewer that stays open across pages"
    >
      ⧉ Float data
    </button>
    <button
      class="secondary small"
      onclick={openReadiness}
      disabled={!$activeDatasetId}
      title="Scan the dataset for missingness, collinearity, tiny groups and skew"
    >
      Check data
    </button>
    <button class="secondary small edit" onclick={() => switchTab("sheet")}>
      Edit in Spreadsheet
    </button>
  </div>
  <perspective-viewer
    bind:this={viewerEl}
    theme="Pro Dark"
    style="height: 60vh; width: 100%"
  ></perspective-viewer>
  {#if loading && tab === "data"}
    <div class="sec sec-blue">{status || "Loading…"}</div>
  {/if}
</div>

{#if showColumns}
  <div class="cols-root" use:trapFocus>
    <button
      class="cols-backdrop"
      aria-label="Close column summary"
      onclick={() => (showColumns = false)}
    ></button>
    <div
      class="cols-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="cols-title"
      tabindex="-1"
    >
      <div class="cols-head">
        <h3 id="cols-title" style="margin: 0">Column summary</h3>
        <button class="ghost small" onclick={() => (showColumns = false)}
          >Close</button
        >
      </div>
      <DatasetSummaryPanel
        {summary}
        variables={meta?.variables ?? []}
        loading={summaryLoading}
      />
    </div>
  </div>
{/if}
{#if showReadiness}
  <div class="cols-root" use:trapFocus>
    <button
      class="cols-backdrop"
      aria-label="Close readiness scan"
      onclick={() => (showReadiness = false)}
    ></button>
    <div
      class="cols-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="rd-title"
      tabindex="-1"
    >
      <div class="cols-head">
        <h3 id="rd-title" style="margin: 0">Analysis readiness</h3>
        <button class="ghost small" onclick={() => (showReadiness = false)}>Close</button>
      </div>
      {#if readinessLoading}
        <p class="hint">Scanning…</p>
      {:else if readinessError}
        <div class="sec sec-error">{readinessError}</div>
      {:else if readiness}
        <p class="hint">
          {$activeDatasetId} · {readiness.rows} rows × {readiness.cols} columns ·
          {readiness.n_issues} issue{readiness.n_issues === 1 ? "" : "s"}
        </p>
        {#if readiness.issues.length === 0}
          <div class="sec sec-green">No issues detected — this dataset looks analysis-ready.</div>
        {:else}
          <ul class="rd-list">
            {#each readiness.issues as iss, i (i)}
              <li class={iss.level === "warning" ? "rd-warn" : "rd-info"}>
                <div class="rd-msg">{iss.message}</div>
                {#if iss.hint}<div class="hint">{iss.hint}</div>{/if}
              </li>
            {/each}
          </ul>
        {/if}
      {/if}
    </div>
  </div>
{/if}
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

{#if resetArmed}
  <div class="del-root" use:trapFocus>
    <button
      class="del-backdrop"
      aria-label="Cancel reset"
      onclick={() => (resetArmed = false)}
    ></button>
    <div
      class="del-modal"
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="reset-title"
      tabindex="-1"
    >
      <h3 id="reset-title">Reset this dataset?</h3>
      <p>
        This removes every value typed into
        <strong>{activeInfo?.label ?? $activeDatasetId}</strong>
        and leaves its variables empty.
      </p>
      <div class="del-actions">
        <button class="secondary" onclick={() => (resetArmed = false)}>Cancel</button>
        <button bind:this={resetEl} class="danger" onclick={doReset}>
          Reset dataset
        </button>
      </div>
    </div>
  </div>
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
        <strong
          >{datasets.find((d) => d.id === $activeDatasetId)?.label ??
            $activeDatasetId}</strong
        >. Type the dataset name to confirm:
      </p>
      <input
        type="text"
        bind:value={deleteConfirm}
        placeholder={datasets.find((d) => d.id === $activeDatasetId)?.label ??
          ""}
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
          disabled={deleteBusy ||
            deleteConfirm !==
              (datasets.find((d) => d.id === $activeDatasetId)?.label ?? "")}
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
    padding-top: calc(var(--chrome-top, 0px) + 24px);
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
  .dataset-btn:hover {
    border-color: var(--accent);
  }
  .db-label {
    font-weight: 600;
  }
  .db-meta {
    color: var(--muted);
    font-size: 12px;
    white-space: nowrap;
  }
  .db-browse {
    margin-left: auto;
    color: var(--accent);
    font-size: 12px;
    white-space: nowrap;
  }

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

  .grid-toolbar {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }
  .grid-toolbar .grow {
    flex: 1;
  }
  .grid-toolbar .muted {
    color: var(--muted);
    font-size: 12.5px;
  }
  .ro-badge {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    background: var(--danger-strong);
    border: 1px solid var(--border-soft);
    border-radius: 999px;
    padding: 2px 9px;
  }
  .small {
    padding: 4px 12px;
    font-size: 13px;
  }
  .edit {
    background: var(--accent-strong);
    color: var(--text);
  }
  .edit:hover {
    background: var(--accent-hover);
  }
  .grid-search {
    width: 220px;
    max-width: 100%;
    font-size: 13px;
  }
  .page-size {
    width: auto;
    padding: 5px 10px;
    font-size: 13px;
  }
  .pager {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .pager .range {
    font-size: 12.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    min-width: 84px;
    text-align: center;
  }
  .col-picker {
    position: relative;
  }
  .col-picker > summary {
    list-style: none;
    cursor: pointer;
    display: inline-block;
  }
  .col-picker > summary::-webkit-details-marker {
    display: none;
  }
  .col-picker-menu {
    position: absolute;
    right: 0;
    top: calc(100% + 6px);
    z-index: 40;
    width: 240px;
    max-height: 320px;
    overflow: auto;
    background: rgba(24, 27, 36, 0.98);
    border: 1px solid var(--border-soft);
    border-radius: 10px;
    padding: 10px 12px;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);
  }
  .col-opt {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 6px 0 0;
    font-size: 13px;
    color: var(--text);
    text-transform: none;
    letter-spacing: 0;
    cursor: pointer;
  }
  .col-opt input {
    width: auto;
    margin: 0;
  }

  .cols-root {
    position: fixed;
    inset: 0;
    z-index: 2000;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }
  .cols-backdrop {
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
  .cols-modal {
    position: relative;
    width: min(960px, 100%);
    max-height: 86vh;
    overflow: auto;
    background: rgba(24, 27, 36, 0.97);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    padding: 20px 22px;
    box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
  }
  .cols-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }
  .rd-list {
    list-style: none;
    margin: 8px 0 0;
    padding: 0;
  }
  .rd-list li {
    border-left: 3px solid var(--muted);
    padding: 6px 0 6px 10px;
    margin: 8px 0;
  }
  .rd-list li.rd-warn {
    border-left-color: #ffa421;
  }
  .rd-list li.rd-info {
    border-left-color: #4da3ff;
  }
  .rd-msg {
    font-size: 13px;
  }
  .import-options { display: grid; gap: 6px; margin-top: 8px; padding: 8px; border: 1px solid var(--border, #444);
    border-radius: 6px; max-width: 26rem; }
  .import-options label { display: grid; gap: 2px; font-size: 0.85rem; }
  .brush-banner { display: flex; gap: 10px; align-items: center; padding: 6px 10px; margin: 6px 0;
    border: 1px solid var(--accent, #4da3ff); border-radius: 6px; font-size: 0.9rem; }
</style>
