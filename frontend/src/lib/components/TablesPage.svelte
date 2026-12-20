<script lang="ts">
  import { onDestroy, onMount, tick } from "svelte";
  // Typed data tables (Prism style): enter data in the layout its design
  // suggests; the table's type picks the analyses, which rerun whenever a
  // value changes. The table is backed by a normal engine dataset, but it is
  // never made the app-wide active dataset implicitly.
  import {
    analyze,
    deleteDataset,
    downloadDatasetCsv,
    getLevels,
    getTests,
    saveTypedTable,
  } from "../api";
  import { activeDatasetId, currentPage } from "../stores";
  import { extendSeries, type SeriesOptions } from "../seriesFill";
  import { tablesFromResult } from "../report/blocks";
  import AddToReportButton from "./AddToReportButton.svelte";
  import BlockRenderer from "./BlockRenderer.svelte";
  import TableAnalysisModal from "./TableAnalysisModal.svelte";
  import {
    canAddToTable,
    engineError,
    missingColumns,
    missingColumnsMessage,
    missingLevels,
    missingLevelsMessage,
    runnableParams,
  } from "../extraAnalyses";
  import type {
    DatasetInfo,
    DatasetMeta,
    Result,
    SpecField,
    TestInfo,
  } from "../types";
  import {
    FORMAT_OPTIONS,
    MAX_REPLICATES,
    TABLE_KINDS,
    TABLE_TEMPLATES,
    cloneTable,
    cloneTemplate,
    columnSummaries,
    copyExtraAnalyses,
    describeTable,
    formatTableText,
    groupedSummaries,
    hasAnyValue,
    kindLabel,
    makeAnalysisId,
    newTable,
    parseClipboardGrid,
    parseNumber,
    pasteMatrix,
    replicateAt,
    setReplicateAt,
    splitCellReplicates,
    splitReplicates,
    tableDefinition,
    tableIsAnalyzable,
    tableIssues,
    tableToClipboard,
    type CellStyle,
    type ExtraAnalysis,
    type StoredTable,
    type TableKind,
  } from "../dataTables";
  import {
    cacheWorkspace,
    dismissLegacy,
    findLegacyDatasets,
    importLegacyTable,
    linkedDatasetIds,
    offeredLegacyDatasets,
    lastSelectedTable,
    loadTableWorkspace,
    rememberSelectedTable,
  } from "../tableWorkspace";
  import {
    deleteSavedTable,
    queueTableSave,
    saveTableDefinition,
    tableSaveFailures,
  } from "../tableSaves";

  interface SuggestedAnalysis {
    test_id: string;
    params: Record<string, unknown>;
    title: string;
  }

  let library = $state<StoredTable[]>([]);
  let current = $state<StoredTable>(newTable("column"));
  let analyses = $state<SuggestedAnalysis[]>([]);
  let results = $state<Record<string, Result>>({});
  // Added analyses, by their own id: the result, or why there is none.
  // Suggested analyses that did not run because a configured group is gone, by test id.
  let suggestedProblems = $state<Record<string, string>>({});
  let extraOutcomes = $state<Record<string, { result?: Result; error?: string }>>({});
  // The computeGeneration each card was last run for; any other value means its result is old.
  let cardGeneration = $state<Record<string, number>>({});
  let live = $state(true);
  let busy = $state(false);
  let error = $state("");
  let status = $state("");
  let workspaceWarning = $state("");
  // Nothing can be edited before the saved tables are here: it would belong to no table.
  let loadState = $state<"loading" | "ready" | "failed">("loading");
  let destroyed = false;
  let lastUpdated = $state<Date | null>(null);
  let deleteArmed = $state(false);
  let exporting = $state(false);
  let gridEl = $state<HTMLDivElement | undefined>(undefined);
  let legacy = $state<DatasetInfo[]>([]);
  let legacyBusy = $state(false);
  let legacyNote = $state("");
  let legacyPick = $state("");
  let editingCell = $state<string | null>(null);
  let testCatalog = $state<TestInfo[]>([]);
  let testCatalogError = $state("");
  let analysisModal = $state<{ editing: ExtraAnalysis | null } | null>(null);
  // The engine dataset holds exactly what the table shows now.
  let datasetReady = $state(false);
  let configOpen = $state(false);
  let configAnalysis = $state<SuggestedAnalysis | null>(null);
  let configDraft = $state<Record<string, unknown>>({});
  let configLevels = $state<Record<string, unknown[]>>({});
  let configBusy = $state(false);
  let configError = $state("");

  // Grid selection and table-local undo/redo.
  type Cell = { r: number; c: number };
  type CellRange = { r0: number; c0: number; r1: number; c1: number };
  let activeCell = $state<Cell | null>(null);
  let selection = $state<CellRange | null>(null);
  let anchor = $state<Cell | null>(null);
  let undoStack = $state<string[]>([]);
  let redoStack = $state<string[]>([]);
  let lastUndoTs = 0;
  let selectionDragging = $state(false);
  let fillDragging = $state(false);
  let fillToggle = false;
  let fillTarget = $state<Cell | null>(null);

  let computeTimer = $state<ReturnType<typeof setTimeout> | null>(null);
  let definitionTimer: ReturnType<typeof setTimeout> | null = null;
  let deleteTimer: ReturnType<typeof setTimeout> | null = null;
  let computeGeneration = $state(0);
  // The table has changes that no save request carries yet.
  let definitionDirty = false;

  const kindInfo = $derived(
    TABLE_KINDS.find((k) => k.value === current.kind) ?? TABLE_KINDS[0],
  );
  const issues = $derived(tableIssues(current));
  const issueMap = $derived(
    new Map(issues.map((issue) => [`${issue.row}:${issue.col}`, issue.message])),
  );
  const summaries = $derived(columnSummaries(current));
  const summaryText = $derived(describeTable(current));
  const edited = $derived(!isUntouchedTemplate(current));
  const usesReplicates = $derived(
    current.kind === "grouped" || current.kind === "xy",
  );
  const groupSummary = $derived(
    current.kind === "grouped" ? groupedSummaries(current) : [],
  );
  const visibleAnalyses = $derived(
    current.enabledAnalyses === null
      ? analyses
      : analyses.filter((a) => current.enabledAnalyses!.includes(a.test_id)),
  );
  const addBlockedReason = $derived(
    !tableIsAnalyzable(current)
      ? "Enter more data in the table first"
      : !current.datasetId
        ? "The table is not saved yet: choose “Analyze now” first"
        : "",
  );
  const configTest = $derived(
    testCatalog.find((test) => test.id === configAnalysis?.test_id) ?? null,
  );
  const configFields = $derived<SpecField[]>([
    ...(configTest?.spec?.options ?? []),
    ...(configTest?.spec?.levels ?? []).map((f) => ({ ...f, kind: f.kind ?? ("levels" as const) })),
  ]);
  const selectionKeys = $derived.by(() => {
    const keys = new Set<string>();
    const sel = selection;
    if (!sel) return keys;
    for (let r = sel.r0; r <= sel.r1; r += 1) {
      for (let c = sel.c0; c <= sel.c1; c += 1) keys.add(`${r}:${c}`);
    }
    return keys;
  });

  onMount(() => {
    void initWorkspace();
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
  });

  async function initWorkspace() {
    loadState = "loading";
    try {
      const loaded = await loadTableWorkspace();
      if (destroyed) return;
      workspaceWarning = loaded.warning ?? "";
      if (loaded.source === "unavailable") {
        loadState = "failed";
        return;
      }
      if (loaded.tables.length) {
        library = loaded.tables;
        const last = lastSelectedTable();
        current =
          library.find((t) => t.id === last) ??
          library.reduce((a, b) => (b.updatedAt > a.updatedAt ? b : a));
      } else {
        current = newTable("column", "My table");
        library = [current];
        definitionDirty = true;
        void persistDefinition();
      }
      rememberSelectedTable(current.id);
      syncLibraryCache();
      loadState = "ready";
      void offeredLegacyDatasets().then((found) => {
        const links = new Set(knownLinks().map((id) => id?.toLowerCase()));
        legacy = found.filter((d) => !links.has(d.id.toLowerCase()));
        legacyPick = legacy[0]?.id ?? "";
      });
    } catch (e) {
      workspaceWarning = e instanceof Error ? e.message : String(e);
      loadState = "failed";
      return;
    }
    void tick().then(() => {
      if (tableIsAnalyzable(current)) void recompute();
    });
  }

  $effect(() => {
    if (!configOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") configOpen = false;
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  onDestroy(() => {
    destroyed = true;
    if (loadState !== "ready") return unlisten(); // no table was shown, so there is nothing to keep
    leaveTable();
    if (deleteTimer) clearTimeout(deleteTimer);
    unlisten();
    syncLibraryCache();
  });

  function unlisten() {
    window.removeEventListener("pointermove", onPointerMove);
    window.removeEventListener("pointerup", onPointerUp);
  }

  /** Before another table (or page) takes over: save what is not saved, and drop everything in flight. */
  function leaveTable(save = true) {
    // A data save on its way may still be refused, so it does not count as saved.
    if (save && (definitionDirty || (busy && !datasetReady))) void saveTableDefinition(current);
    if (computeTimer) clearTimeout(computeTimer);
    if (definitionTimer) clearTimeout(definitionTimer);
    computeTimer = null;
    definitionTimer = null;
    definitionDirty = false;
    computeGeneration += 1;
    busy = false;
    datasetReady = false;
    analysisModal = null;
    // Undo steps hold one table's cells and analyses; they must not reach another table.
    undoStack = [];
    redoStack = [];
    lastUndoTs = 0;
  }

  /** Local cache only; the engine copy is written by persistDefinition(). */
  function syncLibraryCache() {
    current.updatedAt = Date.now();
    const snapshot: StoredTable = {
      ...current,
      columns: [...current.columns],
      rows: current.rows.map((row) => [...row]),
      formats: [...current.formats],
      widths: [...current.widths],
      enabledAnalyses: current.enabledAnalyses
        ? [...current.enabledAnalyses]
        : null,
      extraAnalyses: copyExtraAnalyses(current.extraAnalyses),
    };
    if (library.some((t) => t.id === current.id)) {
      library = library.map((t) => (t.id === current.id ? snapshot : t));
    } else {
      library = [...library, snapshot];
    }
    cacheWorkspace(library);
  }

  function scheduleDefinitionSave() {
    definitionDirty = true;
    if (definitionTimer) clearTimeout(definitionTimer);
    definitionTimer = setTimeout(() => {
      definitionTimer = null;
      void persistDefinition();
    }, 500);
  }

  async function persistDefinition() {
    // The scheduled run saves the whole definition too.
    if (computeTimer || !definitionDirty) return;
    definitionDirty = false;
    const rec = await saveTableDefinition(current);
    if (!rec || destroyed) return; // a failure is shown, and tried again until it is saved
    if (rec.id === current.id) {
      current.datasetId = rec.datasetId;
      current.serverUpdatedAt = rec.serverUpdatedAt ?? null;
      syncLibraryCache();
    }
    workspaceWarning = "";
  }

  function knownDatasetId(tableId: string): string | null {
    if (current.id === tableId) return current.datasetId;
    return library.find((t) => t.id === tableId)?.datasetId ?? null;
  }

  /** Save the cells to the table's dataset, after any save of this table still on its way. */
  function saveTableData() {
    const table = current;
    const id = table.id;
    const body = {
      kind: current.kind,
      name: current.name.trim() || "data_table",
      columns: [...current.columns],
      rows: current.rows.map((row) => [...row]),
      table_id: id,
      table: tableDefinition(current),
    };
    return queueTableSave(id, table, async (signal) => {
      // An earlier save may have made the dataset by now; a second one must not be made.
      const out = await saveTypedTable({ ...body, dataset_id: knownDatasetId(id) ?? table.datasetId }, signal);
      table.datasetId = out.dataset.id; // also when it is no longer shown: deleting it needs this
      if (current.id === id) current.datasetId = out.dataset.id;
      library = library.map((t) => (t.id === id ? { ...t, datasetId: out.dataset.id } : t));
      return out;
    });
  }

  function changed() {
    // Invalidate any request that started before this edit; its finally block
    // will not clear busy because it is no longer the current generation.
    computeGeneration += 1;
    busy = false;
    datasetReady = false;
    syncLibraryCache();
    scheduleDefinitionSave();
    scheduleCompute();
  }

  /** View-only changes (formats, widths) do not warrant recomputing analyses. */
  function metadataChanged() {
    syncLibraryCache();
    scheduleDefinitionSave();
  }

  function scheduleCompute() {
    if (!live) return;
    if (computeTimer) clearTimeout(computeTimer);
    computeTimer = setTimeout(() => {
      computeTimer = null;
      void recompute();
    }, 650);
  }

  function resetResults() {
    analyses = [];
    results = {};
    suggestedProblems = {};
    extraOutcomes = {};
    cardGeneration = {};
    error = "";
    status = "";
    lastUpdated = null;
  }

  async function recompute() {
    if (computeTimer) {
      clearTimeout(computeTimer);
      computeTimer = null;
    }
    const gen = ++computeGeneration;
    if (!tableIsAnalyzable(current)) {
      resetResults();
      busy = false;
      if (definitionDirty) scheduleDefinitionSave();
      return;
    }
    busy = true;
    error = "";
    let saved = false;
    definitionDirty = false;
    try {
      const out = await saveTableData();
      saved = true;
      if (gen !== computeGeneration) return;

      datasetReady = true;
      current.datasetId = out.dataset.id;
      current.serverUpdatedAt = out.table?.updatedAt ?? null;
      syncLibraryCache();
      analyses = Array.isArray(out.analyses) ? out.analyses : [];

      const failures: string[] = [];
      const picked =
        current.enabledAnalyses === null
          ? analyses
          : analyses.filter((a) => current.enabledAnalyses!.includes(a.test_id));
      for (const a of picked) {
        if (gen !== computeGeneration) return;
        let result: Result | null = null;
        let problem = "";
        try {
          problem = await configuredGroupProblem(a, out.dataset);
          if (!problem) {
            result = await analyze({
              test_id: a.test_id,
              dataset_id: out.dataset.id,
              params: analysisParamsFor(a),
            });
          }
        } catch (e) {
          failures.push(`${a.title}: ${e instanceof Error ? e.message : String(e)}`);
        }
        if (gen !== computeGeneration) return;
        if (result) results[a.test_id] = result;
        else delete results[a.test_id];
        suggestedProblems[a.test_id] = problem;
        cardGeneration[a.test_id] = gen;
      }
      for (const extra of copyExtraAnalyses(current.extraAnalyses)) {
        const outcome = await runExtra(extra, out.dataset);
        if (gen !== computeGeneration) return;
        extraOutcomes[extra.id] = outcome;
        cardGeneration[extraCard(extra.id)] = gen;
      }
      lastUpdated = new Date();
      if (failures.length) error = failures.join("\n");
    } catch (e) {
      if (gen !== computeGeneration) return;
      error = e instanceof Error ? e.message : String(e);
      // The engine refused the cells; the table itself must still be saved.
      if (!saved) scheduleDefinitionSave();
    } finally {
      if (gen === computeGeneration) busy = false;
    }
  }

  // -------------------------------------------------------------------
  // Analyses the user added to the table
  // -------------------------------------------------------------------

  async function loadTestCatalog() {
    if (testCatalog.length) return;
    testCatalogError = "";
    try {
      testCatalog = await getTests();
    } catch (e) {
      testCatalogError = e instanceof Error ? e.message : String(e);
    }
  }

  /** The dataset's own columns and groups, read now: it was saved for this very run. */
  function groupsGone(test: TestInfo | undefined, params: Record<string, unknown>, dataset: DatasetMeta) {
    return missingLevels(test?.spec, params, async (column) => {
      // the engine names a column that is gone
      if (!dataset.variables.some((v) => v.name === column)) return [];
      return (await getLevels(dataset.id, column)).levels;
    });
  }

  /** Why a configured suggested analysis cannot run as configured, or "". */
  async function configuredGroupProblem(a: SuggestedAnalysis, dataset: DatasetMeta): Promise<string> {
    if (!current.analysisParams[a.test_id]) return "";
    const params = analysisParamsFor(a);
    await loadTestCatalog();
    if (testCatalogError) throw new Error(testCatalogError);
    const gone = await groupsGone(testCatalog.find((t) => t.id === a.test_id), params, dataset);
    return gone.length ? `${missingLevelsMessage(gone)} Choose Configure to use another group.` : "";
  }

  /** Never throws: one failing analysis must not stop the others. */
  async function runExtra(
    extra: ExtraAnalysis,
    dataset: DatasetMeta,
  ): Promise<{ result?: Result; error?: string }> {
    try {
      await loadTestCatalog();
      if (testCatalogError) return { error: testCatalogError };
      const test = testCatalog.find((t) => t.id === extra.test_id);
      if (!test) return { error: `This app has no analysis “${extra.test_id}”.` };
      // A project file could name one, and a rerun would repeat its effect on every edit.
      if (!canAddToTable(test)) {
        return { error: "This step changes data, so it cannot run inside a table." };
      }
      const missing = missingColumns(
        test.spec,
        extra.params,
        dataset.variables.map((v) => v.name),
      );
      if (missing.length) {
        return { error: `${missingColumnsMessage(missing)} Choose Edit to use another column.` };
      }
      const gone = await groupsGone(test, extra.params, dataset);
      if (gone.length) {
        return { error: `${missingLevelsMessage(gone)} Choose Edit to use another group.` };
      }
      const result = await analyze({
        test_id: extra.test_id,
        dataset_id: dataset.id,
        params: runnableParams(extra.params),
      });
      const failure = engineError(result);
      return failure ? { error: failure } : { result };
    } catch (e) {
      return { error: e instanceof Error ? e.message : String(e) };
    }
  }

  function extraCard(id: string): string {
    return `extra:${id}`;
  }

  /** What to say about a card whose result is not from the current table, or "". */
  function cardNote(card: string): string {
    if (cardGeneration[card] === computeGeneration) return "";
    if (busy || computeTimer) return "Updating…";
    return cardGeneration[card] === undefined ? "" : "Out of date";
  }

  function openAnalysisModal(editing: ExtraAnalysis | null) {
    if (addBlockedReason) return;
    analysisModal = { editing };
    void loadTestCatalog();
    // The dialog offers the dataset's columns, so the dataset must match the table.
    if (!datasetReady && !busy) void recompute();
  }

  function setExtraAnalyses(next: ExtraAnalysis[]) {
    lastUndoTs = 0; // a step of its own, not part of the typing before or after it
    pushUndo();
    lastUndoTs = 0;
    current.extraAnalyses = next;
  }

  function saveExtra(test: TestInfo, params: Record<string, unknown>) {
    const editing = analysisModal?.editing;
    analysisModal = null;
    setExtraAnalyses(
      editing
        ? current.extraAnalyses.map((a) => (a.id === editing.id ? { ...a, params } : a))
        : [...current.extraAnalyses, { id: makeAnalysisId(), test_id: test.id, params, title: test.name }],
    );
    changed();
    if (!live) void recompute(); // asked for explicitly, so it runs without live updates too
  }

  function removeExtra(id: string) {
    setExtraAnalyses(current.extraAnalyses.filter((a) => a.id !== id));
    delete extraOutcomes[id];
    metadataChanged();
  }

  function isUntouchedTemplate(table: StoredTable): boolean {
    const tpl = TABLE_TEMPLATES[table.kind];
    return (
      JSON.stringify(table.columns) === JSON.stringify(tpl.columns) &&
      JSON.stringify(table.rows) === JSON.stringify(tpl.rows)
    );
  }

  function uniqueName(base: string): string {
    let name = base;
    let n = 2;
    const names = new Set(library.map((t) => t.name));
    while (names.has(name)) {
      name = `${base} ${n}`;
      n += 1;
    }
    return name;
  }

  function createTable(kind: TableKind = current.kind) {
    syncLibraryCache();
    leaveTable();
    const table = newTable(kind, uniqueName(`${kindLabel(kind)} table`));
    library = [...library, table];
    current = table;
    deleteArmed = false;
    resetResults();
    rememberSelectedTable(current.id);
    scheduleDefinitionSave();
    void tick().then(() => recompute());
  }

  function duplicateTable() {
    syncLibraryCache();
    leaveTable();
    const copy = cloneTable(current, uniqueName(`${current.name} copy`));
    library = [...library, copy];
    current = copy;
    deleteArmed = false;
    resetResults();
    rememberSelectedTable(current.id);
    scheduleDefinitionSave();
    void tick().then(() => recompute());
  }

  function deleteTable() {
    if (!deleteArmed) {
      deleteArmed = true;
      if (deleteTimer) clearTimeout(deleteTimer);
      deleteTimer = setTimeout(() => {
        deleteArmed = false;
        deleteTimer = null;
      }, 5000);
      return;
    }
    if (deleteTimer) {
      clearTimeout(deleteTimer);
      deleteTimer = null;
    }
    const doomed = current;
    deleteArmed = false;
    leaveTable(false);
    // Put away at once: an edit made while the delete waits would save the table again.
    void finishDelete(doomed);
    library = library.filter((t) => t.id !== doomed.id);
    if (library.length === 0) {
      const table = newTable("column", "My table");
      library = [table];
      scheduleDefinitionSave();
    }
    current = library[0];
    resetResults();
    rememberSelectedTable(current.id);
    syncLibraryCache();
    void tick().then(() => {
      if (tableIsAnalyzable(current)) void recompute();
    });
  }

  async function finishDelete(doomed: StoredTable) {
    const outcome = await deleteSavedTable(doomed);
    if (outcome === "kept" && !destroyed) {
      library = [...library, doomed];
      syncLibraryCache();
    }
    if (outcome !== "deleted" || !doomed.datasetId) return;
    if ($activeDatasetId === doomed.datasetId) activeDatasetId.set(null);
    await deleteDataset(doomed.datasetId).catch(() => {});
  }

  function selectTable(id: string) {
    if (id === current.id) return;
    syncLibraryCache();
    const found = library.find((t) => t.id === id);
    if (!found) return;
    leaveTable();
    current = found;
    deleteArmed = false;
    resetResults();
    rememberSelectedTable(current.id);
    void tick().then(() => {
      if (tableIsAnalyzable(current)) void recompute();
    });
  }

  function onTableSelect(e: Event) {
    selectTable((e.currentTarget as HTMLSelectElement).value);
  }

  function setKind(kind: TableKind) {
    if (kind === current.kind) return;
    if (edited && !window.confirm(
      "Changing the table type replaces this table's layout with a fresh template. Continue?",
    )) {
      return;
    }
    lastUndoTs = 0; // a step of its own: undo must bring back the type with its settings
    pushUndo();
    const tpl = cloneTemplate(kind);
    current.kind = kind;
    current.columns = tpl.columns;
    current.rows = tpl.rows;
    current.replicates = 1;
    current.formats = tpl.columns.map(() => "auto");
    current.widths = tpl.columns.map(() => 160);
    current.enabledAnalyses = null;
    current.analysisParams = {};
    current.cellStyles = {};
    resetResults();
    changed();
  }

  function ensureName() {
    if (!current.name.trim()) {
      current.name = `${kindLabel(current.kind)} table`;
    }
    metadataChanged();
  }

  function addRow() {
    pushUndo();
    current.rows = [...current.rows, current.columns.map(() => "")];
    changed();
  }

  function removeRow(index: number) {
    if (current.rows.length <= 1) return;
    pushUndo();
    current.rows = current.rows.filter((_, i) => i !== index);
    const styles: Record<string, CellStyle> = {};
    for (const [key, style] of Object.entries(current.cellStyles)) {
      const [r, c] = key.split(":").map(Number);
      if (r === index) continue;
      styles[`${r > index ? r - 1 : r}:${c}`] = style;
    }
    current.cellStyles = styles;
    changed();
  }

  function addColumn() {
    if (!kindInfo.flexibleColumns) return;
    pushUndo();
    const name =
      current.kind === "xy"
        ? `Y${current.columns.length}`
        : `Column ${current.columns.length + 1}`;
    current.columns = [...current.columns, name];
    current.rows = current.rows.map((row) => [...row, ""]);
    current.formats = [...current.formats, "auto"];
    current.widths = [...current.widths, 160];
    changed();
  }

  function canRemoveColumn(index: number): boolean {
    if (!kindInfo.flexibleColumns) return false;
    const minimum = current.kind === "column" ? 1 : 2;
    if (current.columns.length <= minimum) return false;
    // X, row labels and the survival columns are structural.
    return current.kind === "column" || index > 0;
  }

  function removeColumn(index: number) {
    if (!canRemoveColumn(index)) return;
    pushUndo();
    current.columns = current.columns.filter((_, i) => i !== index);
    current.rows = current.rows.map((row) => row.filter((_, i) => i !== index));
    current.formats = current.formats.filter((_, i) => i !== index);
    current.widths = current.widths.filter((_, i) => i !== index);
    const styles: Record<string, CellStyle> = {};
    for (const [key, style] of Object.entries(current.cellStyles)) {
      const [r, c] = key.split(":").map(Number);
      if (c === index) continue;
      styles[`${r}:${c > index ? c - 1 : c}`] = style;
    }
    current.cellStyles = styles;
    changed();
  }

  function clearValues() {
    if (hasAnyValue(current) && !window.confirm("Clear every value in this table?")) return;
    pushUndo();
    current.rows = current.rows.map((row) => row.map(() => ""));
    resetResults();
    changed();
  }

  function resetTemplate() {
    if (edited && !window.confirm("Replace this table's values with the starter template?")) return;
    pushUndo();
    const tpl = cloneTemplate(current.kind);
    current.columns = tpl.columns;
    current.rows = tpl.rows;
    current.replicates = 1;
    current.formats = tpl.columns.map(() => "auto");
    current.widths = tpl.columns.map(() => 160);
    current.cellStyles = {};
    resetResults();
    changed();
  }

  // -------------------------------------------------------------------
  // Undo / redo (table-local; engine datasets are rebuilt on the next save)
  // -------------------------------------------------------------------

  function snapshotState(): string {
    return JSON.stringify({
      kind: current.kind,
      enabledAnalyses: current.enabledAnalyses,
      analysisParams: current.analysisParams,
      columns: current.columns,
      rows: current.rows,
      replicates: current.replicates,
      formats: current.formats,
      widths: current.widths,
      cellStyles: current.cellStyles,
      extraAnalyses: current.extraAnalyses,
    });
  }

  function restoreState(raw: string) {
    const s = JSON.parse(raw) as Pick<StoredTable, "kind" | "enabledAnalyses" | "analysisParams"> & {
      columns: string[];
      rows: string[][];
      replicates: number;
      formats: string[];
      widths: number[];
      cellStyles?: Record<string, CellStyle>;
      extraAnalyses: ExtraAnalysis[];
    };
    // These settings go with the type. Within one type they are not undo steps of their own, so an
    // undone cell edit must not take back what was configured after it.
    if (s.kind !== current.kind) {
      current.kind = s.kind;
      current.enabledAnalyses = s.enabledAnalyses;
      current.analysisParams = s.analysisParams;
    }
    current.columns = [...s.columns];
    current.rows = s.rows.map((row) => [...row]);
    current.replicates = s.replicates;
    current.formats = [...s.formats];
    current.widths = [...s.widths];
    current.cellStyles = JSON.parse(JSON.stringify(s.cellStyles ?? {}));
    current.extraAnalyses = s.extraAnalyses;
    resetResults();
    changed();
  }

  function pushUndo() {
    const now = Date.now();
    // Coalesce keystrokes within a short burst into one undo step.
    if (now - lastUndoTs < 700 && undoStack.length > 0) {
      lastUndoTs = now;
      return;
    }
    undoStack = [...undoStack, snapshotState()].slice(-60);
    redoStack = [];
    lastUndoTs = now;
  }

  function undo() {
    const prev = undoStack[undoStack.length - 1];
    if (!prev) return;
    redoStack = [...redoStack, snapshotState()].slice(-60);
    undoStack = undoStack.slice(0, -1);
    lastUndoTs = 0;
    restoreState(prev);
  }

  function redo() {
    const next = redoStack[redoStack.length - 1];
    if (!next) return;
    undoStack = [...undoStack, snapshotState()].slice(-60);
    redoStack = redoStack.slice(0, -1);
    lastUndoTs = 0;
    restoreState(next);
  }

  // -------------------------------------------------------------------
  // Selection and keyboard movement
  // -------------------------------------------------------------------

  function selectSingle(r: number, c: number) {
    activeCell = { r, c };
    anchor = { r, c };
    selection = { r0: r, c0: c, r1: r, c1: c };
  }

  function extendTo(r: number, c: number) {
    if (!anchor) {
      selectSingle(r, c);
      return;
    }
    activeCell = { r, c };
    selection = {
      r0: Math.min(anchor.r, r),
      c0: Math.min(anchor.c, c),
      r1: Math.max(anchor.r, r),
      c1: Math.max(anchor.c, c),
    };
  }

  function onCellMouseDown(e: MouseEvent, r: number, c: number) {
    if (e.button !== 0) return;
    if (e.shiftKey) {
      extendTo(r, c);
      return;
    }
    selectSingle(r, c);
    anchor = { r, c };
    selectionDragging = true;
  }

  function cellAtPointer(e: PointerEvent): Cell | null {
    const el = document.elementFromPoint(e.clientX, e.clientY);
    const input = el?.closest<HTMLInputElement>("input[data-r][data-c]");
    if (!input || !gridEl?.contains(input)) return null;
    const r = Number(input.dataset.r);
    const c = Number(input.dataset.c);
    return Number.isFinite(r) && Number.isFinite(c) ? { r, c } : null;
  }

  function onPointerMove(e: PointerEvent) {
    if (fillDragging) {
      const cell = cellAtPointer(e);
      if (cell) fillTarget = cell;
      return;
    }
    if (!selectionDragging) return;
    const cell = cellAtPointer(e);
    if (!cell || !anchor) return;
    if (cell.r !== anchor.r || cell.c !== anchor.c) extendTo(cell.r, cell.c);
  }

  function onPointerUp() {
    if (fillDragging) {
      const source = selectedRange();
      const target = fillTarget;
      const fillOpts: SeriesOptions = fillToggle ? { toggle: true } : {};
      if (source && target) {
        if (target.r > source.r1) {
          fillRange(
            { r0: source.r0, c0: source.c0, r1: target.r, c1: source.c1 },
            "down",
            source.r1 - source.r0 + 1,
            fillOpts,
          );
        } else if (target.c > source.c1) {
          fillRange(
            { r0: source.r0, c0: source.c0, r1: source.r1, c1: target.c },
            "right",
            source.c1 - source.c0 + 1,
            fillOpts,
          );
        }
      }
      fillDragging = false;
      fillTarget = null;
    }
    selectionDragging = false;
  }

  function startFill(e: PointerEvent) {
    e.preventDefault();
    e.stopPropagation();
    if (!selectedRange()) return;
    fillDragging = true;
    fillToggle = e.ctrlKey || e.metaKey;
    fillTarget = activeCell;
  }

  function isSelectionEnd(row: number, col: number): boolean {
    const range = selectedRange();
    return Boolean(range && row === range.r1 && col === range.c1);
  }

  function onCellFocus(r: number, c: number) {
    activeCell = { r, c };
    if (!selection) selectSingle(r, c);
  }

  function focusCell(r: number, c: number) {
    void tick().then(() => {
      const input = gridEl?.querySelector<HTMLInputElement>(
        `input[data-r="${r}"][data-c="${c}"]`,
      );
      input?.focus();
      input?.select();
    });
  }

  function moveActive(dr: number, dc: number, extend: boolean) {
    const base = activeCell ?? { r: 0, c: 0 };
    const r = Math.max(0, Math.min(current.rows.length - 1, base.r + dr));
    const c = Math.max(0, Math.min(current.columns.length - 1, base.c + dc));
    if (extend) extendTo(r, c);
    else {
      selectSingle(r, c);
      anchor = { r, c };
    }
    focusCell(r, c);
  }

  function selectedRange(): CellRange | null {
    if (selection) return selection;
    if (!activeCell) return null;
    return {
      r0: activeCell.r,
      c0: activeCell.c,
      r1: activeCell.r,
      c1: activeCell.c,
    };
  }

  function selectionTsv(): string {
    const range = selectedRange();
    if (!range) return "";
    const lines: string[] = [];
    for (let r = range.r0; r <= range.r1; r += 1) {
      const cells: string[] = [];
      for (let c = range.c0; c <= range.c1; c += 1) {
        const raw = current.rows[r]?.[c] ?? "";
        cells.push(
          current.kind === "grouped"
            ? raw
            : formatTableText(raw, current.formats[c] ?? "auto"),
        );
      }
      lines.push(cells.join("\t"));
    }
    return lines.join("\n");
  }

  async function copySelection() {
    const text = selectionTsv();
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      status = "Selection copied.";
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  async function cutSelection() {
    await copySelection();
    const range = selectedRange();
    if (!range) return;
    pushUndo();
    for (let r = range.r0; r <= range.r1; r += 1) {
      for (let c = range.c0; c <= range.c1; c += 1) {
        if (current.rows[r]) current.rows[r][c] = "";
      }
    }
    changed();
  }

  function fillRange(
    range: CellRange,
    direction: "down" | "right",
    sourceLen: number,
    opts: SeriesOptions = {},
  ) {
    pushUndo();
    if (direction === "down") {
      const count = range.r1 - range.r0 + 1 - sourceLen;
      for (let c = range.c0; c <= range.c1; c += 1) {
        const source: string[] = [];
        for (let r = range.r0; r < range.r0 + sourceLen; r += 1) {
          source.push(current.rows[r]?.[c] ?? "");
        }
        const values = extendSeries(source, count, opts);
        values.forEach((v, i) => {
          const row = current.rows[range.r0 + sourceLen + i];
          if (row) row[c] = v;
        });
      }
    } else {
      const count = range.c1 - range.c0 + 1 - sourceLen;
      for (let r = range.r0; r <= range.r1; r += 1) {
        const row = current.rows[r];
        if (!row) continue;
        const source: string[] = [];
        for (let c = range.c0; c < range.c0 + sourceLen; c += 1) {
          source.push(row[c] ?? "");
        }
        extendSeries(source, count, opts).forEach((v, i) => {
          row[range.c0 + sourceLen + i] = v;
        });
      }
    }
    changed();
  }

  function fillSelection(direction: "down" | "right") {
    const range = selectedRange();
    if (!range) return;
    fillRange(range, direction, 1, { repeat: true });
  }

  function onCellKey(e: KeyboardEvent, row: number, col: number) {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "z" && !e.shiftKey) {
      e.preventDefault();
      undo();
      return;
    }
    if (
      mod &&
      (e.key.toLowerCase() === "y" ||
        (e.key.toLowerCase() === "z" && e.shiftKey))
    ) {
      e.preventDefault();
      redo();
      return;
    }
    if (mod && e.key.toLowerCase() === "c") {
      const range = selectedRange();
      if (range && (range.r0 !== range.r1 || range.c0 !== range.c1)) {
        e.preventDefault();
        void copySelection();
      }
      return;
    }
    if (mod && e.key.toLowerCase() === "x") {
      e.preventDefault();
      void cutSelection();
      return;
    }
    if (mod && e.key.toLowerCase() === "d") {
      e.preventDefault();
      fillSelection("down");
      return;
    }
    if (mod && e.key.toLowerCase() === "r") {
      e.preventDefault();
      fillSelection("right");
      return;
    }
    if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Enter"].includes(e.key)) {
      if (e.key === "Enter") {
        e.preventDefault();
        if (e.shiftKey) moveActive(-1, 0, false);
        else {
          if (row === current.rows.length - 1) addRow();
          moveActive(1, 0, false);
        }
        return;
      }
      const input = e.currentTarget as HTMLInputElement;
      const allSelected =
        input.selectionStart === 0 && input.selectionEnd === input.value.length;
      // Horizontal arrows navigate only while the cell text is fully selected
      // (the state after focusing a cell). Otherwise they move the caret, so
      // typing and correcting a value still feels like a normal input.
      if (
        (e.key === "ArrowLeft" || e.key === "ArrowRight") &&
        !allSelected
      ) {
        return;
      }
      e.preventDefault();
      if (e.key === "ArrowUp") moveActive(-1, 0, e.shiftKey);
      if (e.key === "ArrowDown") moveActive(1, 0, e.shiftKey);
      if (e.key === "ArrowLeft") moveActive(0, -1, e.shiftKey);
      if (e.key === "ArrowRight") moveActive(0, 1, e.shiftKey);
    }
  }

  function onPaste(e: ClipboardEvent, row: number, col: number) {
    const text = e.clipboardData?.getData("text/plain") ?? "";
    if (!text) return;
    const matrix = parseClipboardGrid(text);
    const cells = matrix.reduce((n, r) => n + r.length, 0);
    if (matrix.length <= 1 && cells <= 1) return;
    e.preventDefault();
    pushUndo();
    const out = pasteMatrix(current, row, col, matrix);
    current.columns = out.columns;
    current.rows = out.rows;
    current.formats = current.columns.map(
      (_, c) => current.formats[c] ?? "auto",
    );
    current.widths = current.columns.map((_, c) => current.widths[c] ?? 160);
    changed();
    status = `Pasted ${matrix.length} × ${Math.max(...matrix.map((r) => r.length))} cells.`;
  }

  // -------------------------------------------------------------------
  // Replicates, formats and column widths
  // -------------------------------------------------------------------

  function setReplicateCount(value: number) {
    const next = Math.min(MAX_REPLICATES, Math.max(1, Math.trunc(value) || 1));
    if (next === current.replicates) return;
    if (
      next < current.replicates &&
      current.rows.some((row) =>
        row.slice(1).some((cell) => splitReplicateCount(cell) > next),
      ) &&
      !window.confirm(
        `Reducing replicates to ${next} will discard values in the extra subcolumns. Continue?`,
      )
    ) {
      return;
    }
    pushUndo();
    current.replicates = next;
    const mode = current.kind === "xy" ? "xy" : "grouped";
    current.rows = current.rows.map((row) =>
      row.map((cell, c) =>
        c === 0
          ? cell
          : joinReplicateValues(
              Array.from({ length: next }, (_, i) => replicateAt(cell, i, mode)),
            ),
      ),
    );
    changed();
  }

  function splitReplicateCount(cell: string): number {
    const mode = current.kind === "xy" ? "xy" : "grouped";
    return splitCellReplicates(cell, mode).filter((v) => v !== "").length;
  }

  function joinReplicateValues(values: string[]): string {
    return values.join("; ");
  }

  function setReplicateInput(
    row: number,
    col: number,
    replicate: number,
    value: string,
  ) {
    pushUndo();
    current.rows[row][col] = setReplicateAt(
      current.rows[row][col],
      replicate,
      value,
      current.replicates,
      current.kind === "xy" ? "xy" : "grouped",
    );
    changed();
  }

  function onFormatChange(col: number, value: string) {
    current.formats[col] = value;
    metadataChanged();
  }

  function resizeByKeyboard(e: KeyboardEvent, col: number) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const delta = e.key === "ArrowLeft" ? -16 : 16;
    current.widths[col] = Math.min(
      600,
      Math.max(60, (current.widths[col] ?? 160) + delta),
    );
    metadataChanged();
  }

  function startResize(e: PointerEvent, col: number) {
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const startWidth = current.widths[col] ?? 160;
    const move = (ev: PointerEvent) => {
      current.widths[col] = Math.min(
        600,
        Math.max(60, startWidth + ev.clientX - startX),
      );
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      metadataChanged();
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }

  function cellKey(row: number, col: number, sub = 0): string {
    return `${row}:${col}:${sub}`;
  }

  function displayCell(value: string, col: number): string {
    return formatTableText(value, current.formats[col] ?? "auto");
  }

  function cellStyle(row: number, col: number): CellStyle {
    return current.cellStyles[`${row}:${col}`] ?? {};
  }

  function toggleCellStyle(key: "bold" | "italic" | "underline") {
    const range = selectedRange();
    if (!range) return;
    pushUndo();
    const at = activeCell ?? { r: range.r0, c: range.c0 };
    const active = cellStyle(at.r, at.c) as Record<string, unknown>;
    const nextValue = !active[key];
    for (let r = range.r0; r <= range.r1; r += 1) {
      for (let c = range.c0; c <= range.c1; c += 1) {
        const cell = `${r}:${c}`;
        const style = { ...(current.cellStyles[cell] ?? {}), [key]: nextValue };
        current.cellStyles[cell] = style;
      }
    }
    metadataChanged();
  }

  function activeStyle(): CellStyle {
    return activeCell ? cellStyle(activeCell.r, activeCell.c) : {};
  }

  function setCellAlign(align: "left" | "center" | "right") {
    const range = selectedRange();
    if (!range) return;
    pushUndo();
    for (let r = range.r0; r <= range.r1; r += 1) {
      for (let c = range.c0; c <= range.c1; c += 1) {
        current.cellStyles[`${r}:${c}`] = {
          ...(current.cellStyles[`${r}:${c}`] ?? {}),
          align,
        };
      }
    }
    metadataChanged();
  }

  function toggleAnalysis(id: string) {
    const all = analyses.map((a) => a.test_id);
    const enabled =
      current.enabledAnalyses === null
        ? new Set(all)
        : new Set(current.enabledAnalyses);
    if (enabled.has(id)) enabled.delete(id);
    else enabled.add(id);
    current.enabledAnalyses = all.filter((testId) => enabled.has(testId));
    if (!enabled.has(id)) {
      const next = { ...results };
      delete next[id];
      results = next;
    }
    changed();
  }

  function analysisEnabled(id: string): boolean {
    return current.enabledAnalyses === null || current.enabledAnalyses.includes(id);
  }

  function analysisParamsFor(analysis: SuggestedAnalysis): Record<string, unknown> {
    return {
      ...analysis.params,
      ...(current.analysisParams[analysis.test_id] ?? {}),
    };
  }

  function showConfigValue(value: unknown): string {
    if (value == null) return "auto";
    if (Array.isArray(value)) return value.map((v) => String(v)).join(", ");
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
  }

  async function openConfig(analysis: SuggestedAnalysis) {
    configAnalysis = analysis;
    configDraft = analysisParamsFor(analysis);
    configError = "";
    configLevels = {};
    configOpen = true;
    if (!datasetReady && !busy) void recompute(); // its groups are offered below
    if (testCatalog.length === 0) {
      configBusy = true;
      try {
        testCatalog = await getTests();
      } catch (e) {
        configError = e instanceof Error ? e.message : String(e);
      } finally {
        configBusy = false;
      }
    }
  }

  // Level field -> the column its groups come from, as text so that other edits do not reload them.
  const configLevelColumns = $derived(
    JSON.stringify(
      configFields
        .filter((f) => f.kind === "levels" && typeof f.from === "string")
        .map((f) => [f.name, configDraft[f.from as string] ?? null]),
    ),
  );

  $effect(() => {
    const id = current.datasetId;
    if (!configOpen || !datasetReady || !id) return;
    for (const [name, column] of JSON.parse(configLevelColumns) as [string, string | null][]) {
      if (!column) continue;
      getLevels(id, column)
        .then((res) => (configLevels[name] = res.levels))
        .catch((e) => (configError = e instanceof Error ? e.message : String(e)));
    }
  });

  /** The choices of a level field: the engine's own choice, the groups, and a saved one that is gone. */
  function levelChoices(field: SpecField): { label: string; value: unknown }[] {
    const levels = configLevels[field.name];
    const saved = configValue(field) ?? null;
    const choices = [
      { label: "Automatic", value: null as unknown },
      ...(levels ?? []).map((l) => ({ label: String(l), value: l })),
    ];
    if (saved !== null && saved !== "" && !levels?.includes(saved)) {
      choices.push({ label: levels ? `${saved} (no longer in the table)` : String(saved), value: saved });
    }
    return choices;
  }

  function configValue(field: SpecField): unknown {
    if (field.name in configDraft) return configDraft[field.name];
    return field.default;
  }

  function setConfigValue(field: SpecField, value: unknown) {
    configDraft = { ...configDraft, [field.name]: value };
  }

  function fieldStep(field: SpecField): string | number {
    return (field.step as unknown) === "any" ? "any" : (field.step ?? "any");
  }

  function saveConfig() {
    if (!configAnalysis) return;
    current.analysisParams = {
      ...current.analysisParams,
      [configAnalysis.test_id]: { ...configDraft },
    };
    configOpen = false;
    changed();
  }

  function resetConfig() {
    if (!configAnalysis) return;
    configDraft = { ...configAnalysis.params };
  }

  function openInAnalyze() {
    if (!current.datasetId) return;
    activeDatasetId.set(current.datasetId);
    currentPage.set("analyze");
  }

  async function adoptLegacy(id: string) {
    legacyBusy = true;
    error = "";
    try {
      const table = await importLegacyTable(id);
      if (!table) return;
      syncLibraryCache();
      leaveTable();
      library = [...library, table];
      current = table;
      rememberSelectedTable(current.id);
      resetResults();
      scheduleDefinitionSave();
      legacy = legacy.filter((d) => d.id !== id);
      legacyPick = legacy[0]?.id ?? "";
      legacyNote = `Adopted ${id}; the old dataset was left untouched.`;
      void tick().then(() => recompute());
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      legacyBusy = false;
    }
  }

  function knownLinks(): (string | null)[] {
    return [current.datasetId, ...library.map((t) => t.datasetId)];
  }

  async function removeLegacy() {
    legacyBusy = true;
    legacyNote = "";
    const gone: string[] = [];
    const problems: string[] = [];
    try {
      // A table may use one of them by now, so look again instead of trusting the list on screen.
      const offered = new Set(legacy.map((d) => d.id));
      const found = (await findLegacyDatasets(knownLinks())).filter((d) => offered.has(d.id));
      legacy = found;
      legacyPick = legacy[0]?.id ?? "";
      if (!found.length) {
        legacyNote = "None of these datasets is left over any more: saved tables use them, or they were changed.";
        return;
      }
      const names = found.map((d) => `${d.id} (${d.n} row${d.n === 1 ? "" : "s"})`).join("\n");
      if (!window.confirm(`Delete these datasets? This cannot be undone.\n\n${names}`)) return;
      for (const d of found) {
        const linked = await linkedDatasetIds();
        if (linked.has(d.id.toLowerCase()) || knownLinks().some((id) => id?.toLowerCase() === d.id.toLowerCase())) {
          problems.push(`${d.id}: a table uses it now`);
          legacy = legacy.filter((x) => x.id !== d.id);
          continue;
        }
        try {
          await deleteDataset(d.id);
          gone.push(d.id);
          legacy = legacy.filter((x) => x.id !== d.id);
        } catch (e) {
          problems.push(`${d.id}: ${e instanceof Error ? e.message : String(e)}`);
        }
      }
    } catch (e) {
      problems.push(`the saved tables could not be read (${e instanceof Error ? e.message : String(e)})`);
    } finally {
      legacyPick = legacy[0]?.id ?? "";
      if (gone.length || problems.length) {
        legacyNote =
          (gone.length ? `Deleted ${gone.length} old dataset${gone.length === 1 ? "" : "s"}.` : "Nothing was deleted.") +
          (problems.length ? ` Not deleted: ${problems.join("; ")}.` : "");
      }
      legacyBusy = false;
    }
  }

  function hideLegacy() {
    legacy = [];
    legacyPick = "";
    dismissLegacy();
  }

  function issueMessage(row: number, col: number): string {
    return issueMap.get(`${row}:${col}`) ?? "";
  }

  function invalidCell(row: number, col: number): boolean {
    return issueMap.has(`${row}:${col}`);
  }

  function fmt(value: number | null): string {
    if (value == null || !Number.isFinite(value)) return "—";
    return value.toLocaleString(undefined, { maximumFractionDigits: 3 });
  }

  function columnStatText(index: number): string {
    const s = summaries[index];
    if (!s) return "";
    if (current.kind === "contingency" || current.kind === "parts") {
      return index === 0 ? "" : `N = ${s.total ?? 0}`;
    }
    if (current.kind === "survival") {
      if (index === 0) return `n = ${s.n}`;
      if (index === 1) {
        const events = current.rows.filter(
          (row) =>
            parseNumber(row[0]) !== null && parseNumber(row[1]) === 1,
        ).length;
        return `${events} events`;
      }
      return "";
    }
    if (current.kind === "xy") {
      if (!s.n) return index === 0 ? "no X values" : "no pairs";
      return index === 0 ? `n = ${s.n}` : `n = ${s.n} pairs`;
    }
    if (
      (current.kind === "grouped" || current.kind === "multiple") &&
      index === 0
    ) {
      return "";
    }
    if (current.kind === "nested" && index < 2) return "";
    if (!s.n) return "no values";
    if (s.mean == null) return `n = ${s.n}`;
    return `n = ${s.n} · ${fmt(s.mean)}${s.sd == null ? "" : ` ± ${fmt(s.sd)}`}`;
  }

  function cellLabel(row: number, col: number): string {
    const title = current.columns[col]?.trim();
    return `Row ${row + 1}, ${title || `column ${col + 1}`}`;
  }

  function onLiveChange() {
    if (live) scheduleCompute();
  }

  function openInData() {
    if (!current.datasetId) return;
    syncLibraryCache();
    activeDatasetId.set(current.datasetId);
    currentPage.set("data");
  }

  function openInGraph() {
    if (!current.datasetId) return;
    syncLibraryCache();
    activeDatasetId.set(current.datasetId);
    currentPage.set("graph_builder");
  }

  async function copyTable() {
    try {
      await navigator.clipboard.writeText(
        tableToClipboard(current, current.formats),
      );
      status = "Table copied to the clipboard.";
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  async function exportCsv() {
    if (!current.datasetId) await recompute();
    if (!current.datasetId) return;
    exporting = true;
    error = "";
    try {
      if (await downloadDatasetCsv(current.datasetId)) status = "Table exported as CSV.";
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      exporting = false;
    }
  }

  function tablesForReport(result: Result) {
    return tablesFromResult(
      result,
      { kind: "datatable", label: `Data table: ${current.name}`, datasetId: current.datasetId ?? null },
      kindInfo.label,
    );
  }

  function analyzeNow() {
    if (computeTimer) clearTimeout(computeTimer);
    computeTimer = null;
    void recompute();
  }
</script>

<h2>Data Tables</h2>
<p class="muted">
  Pick the table that matches your experiment; its type chooses the analyses and
  reruns them as you type. Tables are saved in this workspace — choosing one
  here never changes the dataset selected on the Data page.
</p>

{#if workspaceWarning}
  <div class="sec sec-amber">{workspaceWarning}</div>
{/if}

{#each Object.entries($tableSaveFailures) as [id, text] (id)}
  <div class="sec sec-amber" role="alert">{text}</div>
{/each}

{#if loadState === "loading"}
  <p class="hint" role="status">Loading your tables…</p>
{:else if loadState === "failed"}
  <button class="secondary small" onclick={initWorkspace}>Try again</button>
{:else}

{#if legacy.length > 0}
  <div class="card legacy-banner">
    <div>
      <strong>{legacy.length} old generated data-table dataset{legacy.length === 1 ? "" : "s"} found.</strong>
      <div class="muted">
        Earlier versions created one dataset per Data Tables visit. No saved table uses
        these. Import one as a saved table, or delete them all. Nothing is deleted
        without your confirmation.
      </div>
    </div>
    <div class="legacy-controls">
      <select bind:value={legacyPick} aria-label="Legacy dataset to import">
        {#each legacy as d (d.id)}
          <option value={d.id}>{d.label} ({d.id}, {d.n} rows)</option>
        {/each}
      </select>
      <button
        class="secondary small"
        disabled={legacyBusy || !legacyPick}
        onclick={() => adoptLegacy(legacyPick)}
      >{legacyBusy ? "Working…" : "Import as table"}</button>
      <button class="secondary small danger" disabled={legacyBusy} onclick={removeLegacy}>
        Delete old datasets
      </button>
      <button class="ghost small" disabled={legacyBusy} onclick={hideLegacy}>Dismiss</button>
    </div>
  </div>
{/if}
{#if legacyNote}<div class="sec sec-teal">{legacyNote}</div>{/if}

<div class="card table-toolbar">
  <div class="toolbar-row">
    <label class="field">
      <span>Table</span>
      <select value={current.id} onchange={onTableSelect} aria-label="Saved data table">
        {#each library as table (table.id)}
          <option value={table.id}>{table.name}</option>
        {/each}
      </select>
    </label>
    <button class="secondary small" onclick={() => createTable(current.kind)}>New</button>
    <button class="secondary small" onclick={duplicateTable}>Duplicate</button>
    <button
      class="secondary small"
      class:confirm={deleteArmed}
      onclick={deleteTable}
      title={deleteArmed ? "Click again to delete this table" : "Delete this table"}
    >
      {deleteArmed ? "Confirm delete" : "Delete"}
    </button>
    <span class="grow"></span>
    <label class="field name-field">
      <span>Name</span>
      <input
        type="text"
        bind:value={current.name}
        oninput={metadataChanged}
        onblur={ensureName}
        placeholder="my_table"
      />
    </label>
    {#if usesReplicates}
      <label class="field reps-field">
        <span>Replicates</span>
        <input
          type="number"
          min="1"
          max={MAX_REPLICATES}
          value={current.replicates}
          onchange={(e) => setReplicateCount(Number(e.currentTarget.value))}
        />
      </label>
    {/if}
  </div>

  <div class="kinds" role="group" aria-label="Data table type">
    {#each TABLE_KINDS as k (k.value)}
      <button
        class="secondary small"
        class:active={current.kind === k.value}
        aria-pressed={current.kind === k.value}
        onclick={() => setKind(k.value)}
      >
        {k.label}
      </button>
    {/each}
    <span class="grow"></span>
    <label class="live">
      <input type="checkbox" bind:checked={live} onchange={onLiveChange} />
      Recompute as I type
    </label>
  </div>

  <p class="hint">{kindInfo.hint}</p>

  <div class="toolbar-row actions">
    <button onclick={analyzeNow} disabled={busy}>Analyze now</button>
    <button class="secondary small" onclick={undo} disabled={!undoStack.length} title="Undo (Ctrl+Z)">
      Undo
    </button>
    <button class="secondary small" onclick={redo} disabled={!redoStack.length} title="Redo (Ctrl+Y)">
      Redo
    </button>
    <span class="format-tools" role="group" aria-label="Cell formatting">
      <button
        class="ghost tiny"
        class:active-format={activeStyle().bold}
        onclick={() => toggleCellStyle("bold")}
        title="Bold selected cells"
        aria-label="Bold selected cells"
      ><strong>B</strong></button>
      <button
        class="ghost tiny"
        class:active-format={activeStyle().italic}
        onclick={() => toggleCellStyle("italic")}
        title="Italicise selected cells"
        aria-label="Italicise selected cells"
      ><em>I</em></button>
      <button
        class="ghost tiny"
        class:active-format={activeStyle().underline}
        onclick={() => toggleCellStyle("underline")}
        title="Underline selected cells"
        aria-label="Underline selected cells"
      ><u>U</u></button>
      <select
        class="align-select"
        value={activeStyle().align ?? "left"}
        aria-label="Cell alignment"
        onchange={(e) => setCellAlign((e.currentTarget as HTMLSelectElement).value as "left" | "center" | "right")}
      >
        <option value="left">Left</option>
        <option value="center">Centre</option>
        <option value="right">Right</option>
      </select>
    </span>
    <button
      class="secondary small"
      onclick={openInData}
      disabled={!current.datasetId}
      title="Open the table's dataset on the Data page"
    >
      Open in Data
    </button>
    <button
      class="secondary small"
      onclick={() => openAnalysisModal(null)}
      disabled={Boolean(addBlockedReason)}
      title={addBlockedReason || "Add any analysis to this table; it reruns when a value changes"}
    >
      Add analysis
    </button>
    <button
      class="secondary small"
      onclick={openInAnalyze}
      disabled={!current.datasetId}
      title="Run any catalogue analysis on this table's dataset"
    >
      Open in Analyze
    </button>
    <button
      class="secondary small"
      onclick={openInGraph}
      disabled={!current.datasetId}
      title="Open this table's dataset in the Graph Builder"
    >
      Graph Builder
    </button>
    <button class="secondary small" onclick={copyTable}>Copy table</button>
    <button
      class="secondary small"
      onclick={exportCsv}
      disabled={exporting || (!current.datasetId && !tableIsAnalyzable(current))}
    >
      {exporting ? "Exporting…" : "Export CSV"}
    </button>
    <span class="grow"></span>
    <button class="ghost small" onclick={clearValues}>Clear values</button>
    <button class="ghost small" onclick={resetTemplate}>Reset template</button>
  </div>

  <div class="meta-line" aria-live="polite">
    <span>{summaryText}</span>
    {#if issues.length}
      <span class="warn">
        {issues.length} cell {issues.length === 1 ? "issue" : "issues"}
      </span>
    {:else}
      <span class="ok">No cell issues</span>
    {/if}
    {#if busy}
      <span class="muted">Updating analyses…</span>
    {:else if lastUpdated}
      <span class="muted">Updated {lastUpdated.toLocaleTimeString()}</span>
    {/if}
    {#if current.datasetId}
      <span class="muted dataset-note">Analysis dataset: {current.datasetId}</span>
    {/if}
  </div>
</div>

{#if error}<div class="sec sec-error" role="alert">{error}</div>{/if}
{#if status}<div class="sec sec-teal" role="status">{status}</div>{/if}

<div class="card grid-card">
  <div class="grid-wrap" bind:this={gridEl}>
    <table class="data-grid">
      <caption class="sr-only">{current.name} data table</caption>
      <thead>
        <tr>
          <th class="row-head" scope="col" rowspan={usesReplicates ? 2 : 1}>
            <span class="sr-only">Row</span>
          </th>
          {#each current.columns as column, j (j)}
            <th
              scope="col"
              colspan={usesReplicates && j > 0 ? current.replicates : 1}
              style:width={`${current.widths[j] ?? 160}px`}
            >
              <div class="col-head">
                <input
                  type="text"
                  value={column}
                  placeholder={j === 0 ? kindInfo.firstColumn : `Column ${j + 1}`}
                  aria-label={`Column ${j + 1} title`}
                  oninput={(e) => {
                    current.columns[j] = (e.currentTarget as HTMLInputElement).value;
                    changed();
                  }}
                  onfocus={(e) => e.currentTarget.select()}
                />
                {#if canRemoveColumn(j)}
                  <button
                    type="button"
                    class="col-remove"
                    onclick={() => removeColumn(j)}
                    title="Remove column"
                    aria-label={`Remove column ${j + 1}`}
                  >×</button>
                {/if}
                <button
                  type="button"
                  class="col-resize"
                  aria-label={`Resize column ${j + 1}`}
                  title="Drag or use the arrow keys to resize"
                  onpointerdown={(e) => startResize(e, j)}
                  onkeydown={(e) => resizeByKeyboard(e, j)}
                ></button>
              </div>
              <div class="col-stat-row">
                <span class="col-stat">{columnStatText(j)}</span>
                <select
                  class="format-select"
                  value={current.formats[j] ?? "auto"}
                  title="Display and copy format"
                  aria-label={`Format column ${j + 1}`}
                  onchange={(e) => onFormatChange(j, e.currentTarget.value)}
                >
                  {#each FORMAT_OPTIONS as f (f.value)}
                    <option value={f.value}>{f.label}</option>
                  {/each}
                </select>
              </div>
            </th>
          {/each}
          {#if kindInfo.flexibleColumns}
            <th class="add-col" rowspan={usesReplicates ? 2 : 1}>
              <button
                type="button"
                class="ghost tiny"
                onclick={addColumn}
                title="Add a column"
                aria-label="Add a column"
              >+</button>
            </th>
          {/if}
        </tr>
        {#if usesReplicates}
          <tr class="subhead">
            {#each current.columns as _, j (j)}
              {#if j === 0}
                <th class="subhead-cell" scope="col">{current.kind === "xy" ? "X" : "Row"}</th>
              {:else}
                {#each Array(current.replicates) as _, k}
                  <th class="subhead-cell" scope="col">Rep {k + 1}</th>
                {/each}
              {/if}
            {/each}
            {#if kindInfo.flexibleColumns}<th class="add-col"></th>{/if}
          </tr>
        {/if}
      </thead>
      <tbody>
        {#each current.rows as row, i (i)}
          <tr>
            <th class="row-num" scope="row">{i + 1}</th>
            {#each current.columns as _, j (j)}
              {#if usesReplicates && j > 0}
                {#each Array(current.replicates) as _, k}
                  <td
                    class:selected={selectionKeys.has(`${i}:${j}`)}
                    style:width={`${Math.max(72, (current.widths[j] ?? 160) / current.replicates)}px`}
                  >
                    <input
                      type="text"
                      class:invalid={invalidCell(i, j)}
                      value={editingCell === cellKey(i, j, k)
                        ? replicateAt(row[j], k, current.kind === "xy" ? "xy" : "grouped")
                        : displayCell(
                            replicateAt(row[j], k, current.kind === "xy" ? "xy" : "grouped"),
                            j,
                          )}
                      style:font-weight={cellStyle(i, j).bold ? "700" : undefined}
                      style:font-style={cellStyle(i, j).italic ? "italic" : undefined}
                      style:text-decoration={cellStyle(i, j).underline ? "underline" : undefined}
                      style:text-align={cellStyle(i, j).align ?? undefined}
                      data-r={i}
                      data-c={j}
                      data-k={k}
                      aria-label={`${cellLabel(i, j)}, replicate ${k + 1}`}
                      aria-invalid={invalidCell(i, j) ? "true" : undefined}
                      title={issueMessage(i, j) || undefined}
                      onfocus={(e) => {
                        editingCell = cellKey(i, j, k);
                        onCellFocus(i, j);
                        e.currentTarget.select();
                      }}
                      onblur={() => {
                        if (editingCell === cellKey(i, j, k)) editingCell = null;
                      }}
                      onmousedown={(e) => onCellMouseDown(e, i, j)}
                      oninput={(e) =>
                        setReplicateInput(
                          i,
                          j,
                          k,
                          (e.currentTarget as HTMLInputElement).value,
                        )}
                      onpaste={(e) => onPaste(e as ClipboardEvent, i, j)}
                      onkeydown={(e) => onCellKey(e, i, j)}
                    />
                    {#if k === 0 && isSelectionEnd(i, j)}
                      <button
                        type="button"
                        class="fill-handle"
                        tabindex="-1"
                        aria-label={`Drag to fill from row ${i + 1}, column ${j + 1}`}
                        onpointerdown={startFill}
                      ></button>
                    {/if}
                  </td>
                {/each}
              {:else}
                <td
                  class:selected={selectionKeys.has(`${i}:${j}`)}
                  style:width={`${current.widths[j] ?? 160}px`}
                >
                  <input
                    type="text"
                    class:invalid={invalidCell(i, j)}
                    value={editingCell === cellKey(i, j)
                      ? row[j]
                      : displayCell(row[j] ?? "", j)}
                    style:font-weight={cellStyle(i, j).bold ? "700" : undefined}
                    style:font-style={cellStyle(i, j).italic ? "italic" : undefined}
                    style:text-decoration={cellStyle(i, j).underline ? "underline" : undefined}
                    style:text-align={cellStyle(i, j).align ?? undefined}
                    data-r={i}
                    data-c={j}
                    aria-label={cellLabel(i, j)}
                    aria-invalid={invalidCell(i, j) ? "true" : undefined}
                    title={issueMessage(i, j) || undefined}
                    onfocus={(e) => {
                      editingCell = cellKey(i, j);
                      onCellFocus(i, j);
                      e.currentTarget.select();
                    }}
                    onblur={() => {
                      if (editingCell === cellKey(i, j)) editingCell = null;
                    }}
                    onmousedown={(e) => onCellMouseDown(e, i, j)}
                    oninput={(e) => {
                      pushUndo();
                      current.rows[i][j] = (e.currentTarget as HTMLInputElement).value;
                      changed();
                    }}
                    onpaste={(e) => onPaste(e as ClipboardEvent, i, j)}
                    onkeydown={(e) => onCellKey(e, i, j)}
                  />
                  {#if isSelectionEnd(i, j)}
                    <button
                      type="button"
                      class="fill-handle"
                      tabindex="-1"
                      aria-label={`Drag to fill from row ${i + 1}, column ${j + 1}`}
                      onpointerdown={startFill}
                    ></button>
                  {/if}
                </td>
              {/if}
            {/each}
            <td class="row-actions">
              <button
                type="button"
                class="ghost tiny"
                onclick={() => removeRow(i)}
                disabled={current.rows.length <= 1}
                title="Remove this row"
                aria-label={`Remove row ${i + 1}`}
              >×</button>
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
  <div class="grid-footer">
    <button class="ghost small" onclick={addRow}>+ Add row</button>
    {#if kindInfo.flexibleColumns}
      <button class="ghost small" onclick={addColumn}>+ Add column</button>
    {/if}
    <span class="muted">
      Ctrl+V pastes blocks · Enter/arrows move · Shift+arrows select · Ctrl+C/X copy/cut ·
      Ctrl+D/R fill down/right · Ctrl+Z/Y undo/redo
    </span>
  </div>
</div>

{#if groupSummary.length > 0}
  <div class="card summary-card">
    <h3>Replicate summary</h3>
    <div class="table-scroll">
      <table class="block-table summary-table">
        <thead>
          <tr>
            <th>Row factor</th>
            {#each current.columns.slice(1) as column (column)}
              <th>{column || "Group"}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each groupSummary as row (row.label)}
            <tr>
              <th scope="row">{row.label}</th>
              {#each row.groups as cell (cell)}
                <td>
                  {#if cell.n}
                    {fmt(cell.mean)} ± {fmt(cell.sd)}
                    <span class="muted">(n = {cell.n}; SEM {fmt(cell.sem)})</span>
                  {:else}
                    <span class="muted">—</span>
                  {/if}
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>
{/if}

{#if analyses.length > 0}
  <div class="results-head">
    <h3>Analyses for this table</h3>
    <span class="muted">{visibleAnalyses.length} of {analyses.length} selected</span>
  </div>
  <div class="card analysis-picker">
    {#each analyses as a (a.test_id)}
      <div class="analysis-item">
        <label class="analysis-option">
          <input
            type="checkbox"
            checked={analysisEnabled(a.test_id)}
            onchange={() => toggleAnalysis(a.test_id)}
          />
          <span>{a.title}</span>
        </label>
        <button
          class="ghost tiny config-btn"
          class:configured={Boolean(current.analysisParams[a.test_id])}
          onclick={() => openConfig(a)}
          title="Edit analysis parameters"
        >Configure</button>
      </div>
    {/each}
    <span class="grow"></span>
    <button
      class="ghost small"
      onclick={() => openAnalysisModal(null)}
      disabled={Boolean(addBlockedReason)}
      title={addBlockedReason || undefined}
    >
      Add analysis
    </button>
    <button class="ghost small" onclick={openInAnalyze} disabled={!current.datasetId}>
      Open in Analyze
    </button>
  </div>
  {#each visibleAnalyses as a (a.test_id)}
    {@const note = cardNote(a.test_id)}
    {#if results[a.test_id] || suggestedProblems[a.test_id] || note}
      <section class="card result">
        <div class="result-head">
          <h4>{a.title}</h4>
          {#if note}<span class="muted">{note}</span>{/if}
          <span class="grow"></span>
          {#if results[a.test_id]}
            <AddToReportButton
              build={() => tablesForReport(results[a.test_id])}
              label="Add tables to report"
            />
          {/if}
          {#if suggestedProblems[a.test_id]}
            <button class="ghost small" onclick={() => openConfig(a)} aria-label={`Configure ${a.title}`}
              >Configure</button
            >
          {/if}
        </div>
        {#if suggestedProblems[a.test_id]}
          <div class="sec sec-error">{suggestedProblems[a.test_id]}</div>
        {:else if results[a.test_id]}
          <BlockRenderer
            blocks={results[a.test_id].blocks}
            cacheKey={`table-${current.id}-${a.test_id}`}
          />
        {/if}
      </section>
    {/if}
  {/each}
{:else if !busy}
  <p class="hint">
    Enter at least one numeric value to run the analyses suggested by this table type.
  </p>
{/if}

{#each current.extraAnalyses as a (a.id)}
  {@const note = cardNote(extraCard(a.id))}
  {@const outcome = extraOutcomes[a.id]}
  <section class="card result">
    <div class="result-head">
      <h4>{a.title}</h4>
      {#if note}<span class="muted">{note}</span>{/if}
      <span class="grow"></span>
      {#if outcome?.result && !note}
        {@const result = outcome.result}
        <AddToReportButton build={() => tablesForReport(result)} label="Add tables to report" />
      {/if}
      <button
        class="ghost small"
        onclick={() => openAnalysisModal(a)}
        disabled={Boolean(addBlockedReason)}
        title={addBlockedReason || undefined}
        aria-label={`Edit ${a.title}`}>Edit</button
      >
      <button class="ghost small" onclick={() => removeExtra(a.id)} aria-label={`Remove ${a.title}`}
        >Remove</button
      >
    </div>
    {#if outcome?.error}
      <div class="sec sec-error">{outcome.error}</div>
    {:else if outcome?.result}
      <BlockRenderer
        blocks={outcome.result.blocks}
        cacheKey={`table-${current.id}-extra-${a.id}`}
      />
    {:else if !note}
      <p class="hint">
        {addBlockedReason ? `${addBlockedReason}.` : "Not run yet: choose “Analyze now”."}
      </p>
    {/if}
  </section>
{/each}

{#if analysisModal}
  <TableAnalysisModal
    tests={testCatalog}
    catalogError={testCatalogError}
    datasetId={current.datasetId}
    {datasetReady}
    tableError={!datasetReady && !busy ? error : ""}
    editing={analysisModal.editing}
    onsave={saveExtra}
    onclose={() => (analysisModal = null)}
  />
{/if}

{#if configOpen && configAnalysis}
  <div class="dt-modal-root">
    <button
      class="dt-backdrop"
      aria-label="Close analysis configuration"
      onclick={() => (configOpen = false)}
    ></button>
    <div
      class="dt-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="config-title"
      tabindex="-1"
    >
      <div class="dt-modal-head">
        <h3 id="config-title">Configure {configAnalysis.title}</h3>
        <button class="ghost small" onclick={() => (configOpen = false)}>Close</button>
      </div>
      {#if configBusy}
        <p class="hint">Loading the test specification…</p>
      {:else if configError}
        <div class="sec sec-error">{configError}</div>
      {:else}
        {#if configTest?.spec?.roles?.length}
          <div class="config-section">
            <h4>Data mapping</h4>
            {#each configTest.spec.roles as role (role.name)}
              <div class="config-map-row">
                <span>{role.label ?? role.name}</span>
                <code>{showConfigValue(
                  configDraft[role.name] ?? configAnalysis.params[role.name],
                )}</code>
              </div>
            {/each}
          </div>
        {/if}
        {#if configFields.length > 0}
          <div class="config-section">
            <h4>Options</h4>
            <div class="config-grid">
              {#each configFields as field (field.name)}
                <label class="config-field">
                  <span>{field.label ?? field.name}</span>
                  {#if field.kind === "number"}
                    <input
                      type="number"
                      value={configValue(field) == null ? "" : String(configValue(field))}
                      min={field.min}
                      max={field.max}
                      step={fieldStep(field)}
                      oninput={(e) =>
                        setConfigValue(
                          field,
                          (e.currentTarget as HTMLInputElement).value === ""
                            ? null
                            : Number((e.currentTarget as HTMLInputElement).value),
                        )}
                    />
                  {:else if field.kind === "levels"}
                    {@const choices = levelChoices(field)}
                    <select
                      value={String(Math.max(0, choices.findIndex((c) => c.value === configValue(field))))}
                      onchange={(e) =>
                        setConfigValue(
                          field,
                          choices[Number((e.currentTarget as HTMLSelectElement).value)].value,
                        )}
                    >
                      {#each choices as choice, i (i)}
                        <option value={String(i)}>{choice.label}</option>
                      {/each}
                    </select>
                  {:else if field.kind === "select" || field.kind === "radio"}
                    <select
                      value={showConfigValue(configValue(field))}
                      onchange={(e) =>
                        setConfigValue(field, (e.currentTarget as HTMLSelectElement).value)}
                    >
                      {#each field.options ?? [] as option (option.value)}
                        <option value={option.value}>{option.label}</option>
                      {/each}
                    </select>
                  {:else if field.kind === "checkbox"}
                    <input
                      type="checkbox"
                      checked={Boolean(configValue(field))}
                      onchange={(e) =>
                        setConfigValue(field, (e.currentTarget as HTMLInputElement).checked)}
                    />
                  {:else}
                    <input
                      type="text"
                      value={showConfigValue(configValue(field))}
                      oninput={(e) =>
                        setConfigValue(field, (e.currentTarget as HTMLInputElement).value)}
                    />
                  {/if}
                  {#if field.help}<span class="config-help">{field.help}</span>{/if}
                </label>
              {/each}
            </div>
          </div>
        {:else}
          <p class="hint">This analysis has no configurable options.</p>
        {/if}
      {/if}
      <div class="dt-modal-actions">
        <button class="secondary small" onclick={resetConfig}>Reset to suggested</button>
        <span class="grow"></span>
        <button class="secondary small" onclick={() => (configOpen = false)}>Cancel</button>
        <button onclick={saveConfig} disabled={configBusy}>Save and rerun</button>
      </div>
    </div>
  </div>
{/if}
{/if}

<style>
  .muted {
    color: var(--muted);
  }

  .table-toolbar {
    display: grid;
    gap: 10px;
  }

  .toolbar-row {
    display: flex;
    align-items: flex-end;
    gap: 8px;
    flex-wrap: wrap;
  }

  .toolbar-row.actions {
    align-items: center;
  }

  .toolbar-row .grow {
    flex: 1;
  }

  .field {
    display: grid;
    gap: 3px;
    margin: 0;
    min-width: 180px;
  }

  .field > span {
    font-size: 12px;
    color: var(--muted);
  }

  .field select,
  .field input {
    width: 100%;
  }

  .name-field {
    min-width: 220px;
  }

  .small {
    padding: 5px 12px;
    font-size: 13px;
  }

  .kinds {
    display: flex;
    gap: 6px;
    align-items: center;
    flex-wrap: wrap;
  }

  .kinds .active {
    border-color: var(--accent);
    color: var(--text);
    background: rgba(62, 64, 78, 0.6);
  }

  .hint {
    margin: 0;
    font-size: 0.85rem;
    color: var(--muted);
  }

  .live {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0;
    font-size: 13px;
    color: var(--muted);
    text-transform: none;
    letter-spacing: 0;
  }

  .live input {
    width: auto;
    margin: 0;
  }

  .meta-line {
    display: flex;
    gap: 14px;
    flex-wrap: wrap;
    align-items: center;
    font-size: 12.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .meta-line .warn {
    color: #ffb15c;
  }

  .meta-line .ok {
    color: #6fd88a;
  }

  .dataset-note {
    margin-left: auto;
  }

  .grid-card {
    padding: 0;
    overflow: hidden;
  }

  .grid-wrap {
    overflow-x: auto;
    max-width: 100%;
  }

  .data-grid {
    border-collapse: separate;
    border-spacing: 0;
    table-layout: fixed;
    width: max-content;
    min-width: 100%;
    font-size: 13px;
  }

  .data-grid th,
  .data-grid td {
    padding: 0;
    border-right: 1px solid rgba(255, 255, 255, 0.07);
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    vertical-align: top;
  }

  .data-grid thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: #252832;
    text-align: left;
    font-weight: 600;
  }

  .data-grid .row-head,
  .data-grid .row-num {
    width: 46px;
    min-width: 46px;
    text-align: center;
    color: var(--muted);
    background: #20232b;
    font-size: 11.5px;
    vertical-align: middle;
    padding: 0 6px;
  }

  .data-grid .row-num {
    font-variant-numeric: tabular-nums;
  }

  .col-head {
    display: flex;
    align-items: center;
    gap: 2px;
    padding: 4px 5px 2px;
  }

  .col-head input {
    width: 100%;
    min-width: 0;
    padding: 5px 7px;
    border: 1px solid transparent;
    border-radius: 5px;
    background: rgba(15, 17, 23, 0.62);
    color: var(--text);
    font-weight: 600;
  }

  .col-head input:hover {
    border-color: var(--border-soft);
  }

  .col-head input:focus {
    outline: none;
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent);
  }

  .col-stat {
    padding: 0 12px 5px;
    min-height: 17px;
    color: var(--muted);
    font-size: 11px;
    font-weight: 400;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .data-grid tbody input {
    display: block;
    width: 100%;
    min-width: 0;
    padding: 6px 9px;
    border: 1px solid transparent;
    border-radius: 0;
    background: rgba(20, 22, 29, 0.6);
    color: var(--text);
    font-variant-numeric: tabular-nums;
  }

  .data-grid tbody input:hover {
    background: rgba(32, 35, 44, 0.82);
  }

  .data-grid tbody input:focus {
    outline: none;
    border-color: transparent;
    box-shadow: inset 0 0 0 2px var(--accent);
    background: rgba(25, 29, 38, 0.95);
  }

  .data-grid tbody input.invalid {
    background: rgba(255, 75, 75, 0.13);
    box-shadow: inset 0 0 0 1px rgba(255, 75, 75, 0.55);
    color: #ffd7d7;
  }

  .data-grid td {
    position: relative;
  }

  .data-grid td.selected {
    box-shadow: inset 0 0 0 2px rgba(77, 163, 255, 0.55);
  }

  .fill-handle {
    position: absolute;
    right: 0;
    bottom: 0;
    z-index: 4;
    width: 9px;
    height: 9px;
    padding: 0;
    border: 1px solid #111;
    border-radius: 1px;
    background: var(--accent);
    box-shadow: 0 0 5px var(--accent-glow, rgba(77, 163, 255, 0.5));
    cursor: crosshair;
  }

  .subhead th {
    top: 68px;
    z-index: 1;
    background: #20232b;
  }

  .subhead-cell {
    padding: 3px 8px 4px;
    color: var(--muted);
    font-size: 10.5px;
    font-weight: 500;
    letter-spacing: 0.03em;
    text-transform: uppercase;
  }

  .col-stat-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 0 6px 4px 10px;
  }

  .col-stat-row .col-stat {
    padding: 0;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .format-select {
    width: auto;
    max-width: 86px;
    padding: 1px 4px;
    border-radius: 4px;
    border-color: rgba(255, 255, 255, 0.08);
    background: rgba(20, 22, 29, 0.65);
    color: var(--muted);
    font-size: 10.5px;
  }

  .col-resize {
    flex: 0 0 auto;
    width: 8px;
    align-self: stretch;
    cursor: col-resize;
    border: 0;
    padding: 0;
    border-radius: 2px;
    box-shadow: none;
    background: linear-gradient(
      90deg,
      transparent 3px,
      rgba(255, 255, 255, 0.16) 3px,
      rgba(255, 255, 255, 0.16) 5px,
      transparent 5px
    );
  }

  .col-resize:hover {
    background: var(--accent);
  }

  .reps-field {
    min-width: 110px;
    width: 110px;
  }

  .legacy-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
    border-color: rgba(255, 164, 33, 0.35);
    background: rgba(255, 164, 33, 0.07);
  }

  .legacy-controls {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .legacy-controls select {
    min-width: 240px;
  }

  .analysis-picker {
    display: flex;
    align-items: center;
    gap: 8px 18px;
    flex-wrap: wrap;
    padding: 12px 16px;
  }

  .analysis-option {
    display: flex;
    align-items: center;
    gap: 7px;
    margin: 0;
    color: var(--text);
    font-size: 13px;
    text-transform: none;
    letter-spacing: 0;
  }

  .analysis-option input {
    width: auto;
    margin: 0;
  }

  .summary-card h3 {
    margin-top: 0;
  }

  .table-scroll {
    overflow-x: auto;
  }

  .summary-table {
    font-size: 13px;
  }

  .summary-table th,
  .summary-table td {
    white-space: nowrap;
  }

  .analysis-item {
    display: inline-flex;
    align-items: center;
    gap: 7px;
  }

  .config-btn {
    padding: 2px 8px;
    font-size: 11px;
  }

  .config-btn.configured {
    border-color: var(--accent);
    color: var(--accent);
  }

  .format-tools {
    display: inline-flex;
    align-items: center;
    gap: 3px;
  }

  .format-tools .tiny {
    min-width: 28px;
    padding: 2px 6px;
    font-size: 13px;
  }

  .active-format {
    border-color: var(--accent) !important;
    color: var(--accent) !important;
    background: rgba(77, 163, 255, 0.12) !important;
  }

  .align-select {
    width: auto;
    padding: 3px 6px;
    font-size: 12px;
  }

  .dt-modal-root {
    position: fixed;
    inset: 0;
    z-index: 2200;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    padding-top: calc(var(--chrome-top, 0px) + 24px);
  }

  .dt-backdrop {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    padding: 0;
    border: 0;
    border-radius: 0;
    background: rgba(10, 11, 15, 0.72);
    box-shadow: none;
    -webkit-backdrop-filter: blur(16px);
    backdrop-filter: blur(16px);
  }

  .dt-modal {
    position: relative;
    width: min(620px, 100%);
    max-height: 86vh;
    overflow: auto;
    background: rgba(24, 27, 36, 0.98);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    padding: 18px 20px;
    box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
  }

  .dt-modal-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 12px;
  }

  .dt-modal-head h3 {
    margin: 0;
  }

  .config-section {
    margin: 14px 0;
  }

  .config-section h4 {
    margin: 0 0 8px;
    color: var(--text);
  }

  .config-map-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding: 4px 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
    font-size: 13px;
  }

  .config-map-row span {
    color: var(--muted);
  }

  .config-map-row code {
    max-width: 60%;
    overflow-wrap: anywhere;
    text-align: right;
  }

  .config-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px 14px;
  }

  .config-field {
    display: grid;
    gap: 4px;
    margin: 0;
    font-size: 13px;
    color: var(--muted);
    text-transform: none;
    letter-spacing: 0;
  }

  .config-field input[type="checkbox"] {
    width: auto;
    justify-self: start;
  }

  .config-help {
    font-size: 11px;
    color: var(--muted);
    font-weight: 400;
  }

  .dt-modal-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 16px;
    padding-top: 12px;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
  }

  .dt-modal-actions .grow {
    flex: 1;
  }

  .col-remove,
  .row-actions button {
    flex: 0 0 auto;
    padding: 1px 6px;
    font-size: 14px;
    line-height: 1.2;
    opacity: 0;
    transition: opacity 0.12s ease;
  }

  .data-grid thead th:hover .col-remove,
  .data-grid thead th:focus-within .col-remove,
  .data-grid tbody tr:hover .row-actions button,
  .data-grid tbody tr:focus-within .row-actions button {
    opacity: 1;
  }

  .add-col {
    width: 44px;
    text-align: center;
    vertical-align: middle;
  }

  .add-col .tiny {
    margin: 6px auto;
  }

  .data-grid .row-actions {
    width: 40px;
    text-align: center;
    vertical-align: middle;
    background: rgba(20, 22, 29, 0.35);
  }

  .tiny {
    padding: 2px 8px;
    font-size: 14px;
    line-height: 1.3;
  }

  .grid-footer {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 10px 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.07);
  }

  .grid-footer .muted {
    font-size: 12px;
  }

  .results-head {
    display: flex;
    align-items: baseline;
    gap: 12px;
    margin: 18px 0 8px;
  }

  .results-head h3 {
    margin: 0;
  }

  .result {
    margin-top: 12px;
  }

  .result-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 6px;
  }

  .result-head .grow {
    flex: 1;
  }

  .result-head h4 {
    margin: 0;
  }

  .confirm {
    background: var(--danger-strong);
    border-color: rgba(244, 129, 129, 0.4);
    color: #fff;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
    border: 0;
  }
</style>
