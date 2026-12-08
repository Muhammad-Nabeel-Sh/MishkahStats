<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import { createUniver, LocaleType, mergeLocales } from "@univerjs/presets";
  import { UniverSheetsCorePreset } from "@univerjs/preset-sheets-core";
  import UniverPresetSheetsCoreEnUS from "@univerjs/preset-sheets-core/locales/en-US";
  import "@univerjs/preset-sheets-core/lib/index.css";
  import {
    downloadDatasetCsv,
    getHistory,
    getMeta,
    getWindow,
    markDataset,
    redoDataset,
    transform,
    undoDataset,
    updateCells,
  } from "../api";
  import type { CellEditError } from "../api";
  import {
    datasetEdited,
    spreadsheetReload,
    variablesUpdated,
  } from "../stores";
  import {
    newRowEdits,
    pendingAfterSync,
    sheetRowCount,
    structureRowCount,
    textColumnIndexes,
    typedCells,
  } from "../tableUtils";

  let { datasetId }: { datasetId: string } = $props();

  let containerEl = $state<HTMLDivElement | undefined>(undefined);
  let busy = $state(false);
  let loadingMore = $state(false);
  let error = $state("");
  let editErrors = $state<CellEditError[]>([]);
  let loadedRows = $state(0);
  let totalRows = $state(0);
  let savedCount = $state(0);
  let fullscreen = $state(false);
  let columns = $state<string[]>([]);
  // The dataset's display label (e.g. "My study"); the id until meta loads.
  let datasetLabel = $state("");
  let undoDepth = $state(0);
  let redoDepth = $state(0);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let univer: any = null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let univerAPI: any = null;

  let pendingEdits: {
    row: number;
    values: Record<number, string | number | boolean | null>;
  }[] = [];
  let saveTimer: ReturnType<typeof setTimeout> | null = null;
  let structTimer: ReturnType<typeof setTimeout> | null = null;
  let sheetRows = 0;
  // True while this component itself writes to the sheet; Univer fires its
  // mutation events synchronously, so the edit handler must ignore them.
  let applying = false;
  // True while applyStructure runs. Cell saves wait, and a second sync is
  // queued, so edits typed meanwhile are written back after the reload.
  let syncing = false;
  let syncQueued = false;
  let sheetCols = 0;
  // Grid columns holding VARCHAR variables; they carry the text format "@".
  let textCols: number[] = [];
  const TEXT_FORMAT = "@";
  const disposers: (() => void)[] = [];
  const OFFSET = 0;
  const WINDOW_LIMIT = 100000;

  onMount(() => {
    try {
      ({ univer, univerAPI } = createUniver({
        locale: LocaleType.EN_US,
        locales: {
          [LocaleType.EN_US]: mergeLocales(UniverPresetSheetsCoreEnUS),
        },
        darkMode: true,
        presets: [
          UniverSheetsCorePreset({
            container: containerEl,
          }),
        ],
      }));
      subscribeEdits();
      loadDataset();
      // Capture phase: fires even if the editor stops propagation on bubble.
      window.addEventListener("keydown", onKeydown, true);
    } catch (e) {
      error = String(e);
    }
  });

  onDestroy(() => {
    if (saveTimer) clearTimeout(saveTimer);
    if (structTimer) clearTimeout(structTimer);
    window.removeEventListener("keydown", onKeydown, true);
    for (const d of disposers) {
      try {
        d();
      } catch {
        /* ignore */
      }
    }
    univer?.dispose();
  });

  $effect(() => {
    if ($spreadsheetReload > 0) loadDataset();
  });

  function onKeydown(e: KeyboardEvent) {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "s") {
      e.preventDefault();
      syncAll();
    } else if (mod && e.key.toLowerCase() === "z" && !e.shiftKey) {
      e.preventDefault();
      doUndo();
    } else if (
      mod &&
      (e.key.toLowerCase() === "y" ||
        (e.key.toLowerCase() === "z" && e.shiftKey))
    ) {
      e.preventDefault();
      doRedo();
    } else if (e.key === "Escape" && fullscreen) {
      fullscreen = false;
    }
  }

  $effect(() => {
    void datasetId;
    datasetLabel = "";
    if (univerAPI) loadDataset();
  });

  async function loadDataset() {
    busy = true;
    error = "";
    try {
      const [win, meta] = await Promise.all([
        getWindow(datasetId, WINDOW_LIMIT, OFFSET),
        getMeta(datasetId),
      ]);
      textCols = textColumnIndexes(win.columns, meta.variables);
      datasetLabel = meta.label || datasetId;
      totalRows = win.total;
      loadedRows = Math.min(win.rows.length, WINDOW_LIMIT);

      const existing = univerAPI.getActiveWorkbook();
      const workbook =
        existing ?? univerAPI.createWorkbook({ name: datasetId });
      const sheet = workbook.getActiveSheet();
      const nCols = Math.max(win.columns.length, 1);
      const nRows = win.rows.length;

      // The clear fires set-range-values mutations; keep them away from the
      // SheetValueChanged handler so they are not recorded as typed blanks.
      applying = true;
      try {
        if (existing) {
          // Wipe the previous load (values and formatting) over the whole old
          // grid, before it is resized, so no stale cell survives a shrink.
          sheet
            .getRange(0, 0, sheet.getMaxRows(), sheet.getMaxColumns())
            .clear();
        }
        const rowCount = sheetRowCount(nRows);
        sheet.setRowCount(rowCount);
        // Like a normal spreadsheet: keep a generous runway of empty columns
        // beyond the data (A–CV by default) instead of just a few.
        sheet.setColumnCount(Math.max(nCols + 5, 100));
        sheet.setGridLinesColor("#33363f");
        sheet.setFrozenRows(1);
        sheet.setDefaultStyle({ ht: 2 }); // center-align cells by default
        if (win.columns.length > 0) {
          const head = sheet.getRange(0, 0, 1, nCols);
          head.setValues([win.columns]);
          head.setBackgroundColor("#2f3542");
          head.setFontWeight("bold");
          head.setFontColor("#ffffff");
          head.setFontSize(13);
        }
        // Text format before the values, over the spare rows too, so what
        // is typed into an ID or Text column (e.g. 007) stays a string.
        for (const c of textCols) {
          sheet.getRange(1, c, rowCount - 1, 1).setNumberFormat(TEXT_FORMAT);
        }
        if (nRows > 0) {
          sheet.getRange(1, 0, nRows, nCols).setValues(win.rows);
        }
      } finally {
        applying = false;
      }
      sheetRows = nRows + 1;
      sheetCols = nCols;
      columns = win.columns;
      void refreshHistory();
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  // Append the next window of rows without discarding what is already loaded
  // (and without triggering a structural full-replace).
  async function loadMore() {
    if (busy || loadingMore || loadedRows >= totalRows) return;
    loadingMore = true;
    error = "";
    try {
      const win = await getWindow(datasetId, WINDOW_LIMIT, loadedRows);
      const nRows = win.rows.length;
      const nCols = win.columns.length;
      if (nRows === 0) return;
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      sheet.setRowCount(sheetRows + nRows + 10);
      sheet.setColumnCount(Math.max(sheetCols, nCols, 100) + 5);
      applying = true;
      try {
        for (const c of textCols) {
          sheet.getRange(sheetRows, c, nRows + 10, 1).setNumberFormat(TEXT_FORMAT);
        }
        sheet.getRange(sheetRows, 0, nRows, nCols).setValues(win.rows);
      } finally {
        applying = false;
      }
      loadedRows += nRows;
      sheetRows += nRows;
    } catch (e) {
      error = String(e);
    } finally {
      loadingMore = false;
    }
  }

  // Univer cell payloads can be primitives or `{ v, f }` objects (formula
  // cells). Reduce to the plain value so DuckDB receives a bindable scalar.
  function normalizeCell(val: unknown): string | number | boolean | null {
    if (val === null || val === undefined) return null;
    if (typeof val === "object") {
      const o = val as { v?: unknown };
      return (o.v ?? null) as string | number | boolean | null;
    }
    return val as string | number | boolean | null;
  }

  function subscribeEdits() {
    disposers.push(
      univerAPI.addEvent(univerAPI.Event.SheetValueChanged, (params: any) => {
        if (applying) return;
        const cells = typedCells(params?.payload);
        if (cells.length === 0) return;
        let structural = false;
        const byRow = new Map<
          number,
          Record<number, string | number | boolean | null>
        >();
        for (const { row: absRow, col: absCol, value } of cells) {
          // Dimension checks must run for header edits too: a new column's
          // header lives in row 0 and must widen the synced range.
          if (absCol >= sheetCols) {
            sheetCols = absCol + 1;
            structural = true;
          }
          if (absRow >= sheetRows) {
            sheetRows = absRow + 1;
            structural = true;
          }
          if (absRow < 1) {
            structural = true; // header edited → full sync (column rename)
            continue;
          }
          let values = byRow.get(absRow);
          if (!values) byRow.set(absRow, (values = {}));
          // A text column keeps text even if the grid parsed a number.
          values[absCol] =
            typeof value === "number" && textCols.includes(absCol)
              ? String(value)
              : value;
        }
        for (const [absRow, values] of byRow) {
          const existing = pendingEdits.find((e) => e.row === absRow);
          if (existing) Object.assign(existing.values, values);
          else pendingEdits.push({ row: absRow, values });
        }
        if (structural) {
          // Edits stay pending: saveEdits writes existing rows, and
          // applyStructure drops what it reads from the sheet itself.
          scheduleStructure();
        } else {
          if (saveTimer) clearTimeout(saveTimer);
          saveTimer = setTimeout(saveEdits, 900);
        }
      }),
    );

    // Toolbar/context-menu structural commands (insert/delete column/row).
    disposers.push(
      univerAPI.onCommandExecuted((cmd: any) => {
        const id: string = cmd?.id ?? "";
        if (/insert-col/.test(id)) {
          sheetCols += 1;
          scheduleStructure();
        } else if (/delete-col/.test(id)) {
          sheetCols = Math.max(1, sheetCols - 1);
          scheduleStructure();
        } else if (/insert-row/.test(id)) {
          sheetRows += 1;
          scheduleStructure();
        } else if (/delete-row/.test(id)) {
          sheetRows = Math.max(2, sheetRows - 1);
          scheduleStructure();
        }
      }),
    );
  }

  function scheduleStructure() {
    if (structTimer) clearTimeout(structTimer);
    structTimer = setTimeout(applyStructure, 900);
  }

  async function refreshHistory() {
    try {
      const h = await getHistory(datasetId);
      undoDepth = h.undo;
      redoDepth = h.redo;
    } catch {
      /* history unavailable */
    }
  }

  // Apply structural changes as targeted, non-destructive operations instead
  // of replacing the whole dataset: column add/drop/rename and row insert/delete.
  async function applyStructure() {
    if (structTimer) {
      clearTimeout(structTimer);
      structTimer = null;
    }
    if (syncing) {
      syncQueued = true;
      return;
    }
    if (loadedRows < totalRows) {
      error =
        "Load the full dataset (Load more) before changing its structure — " +
        "cell edits in the loaded rows still save normally.";
      await saveEdits();
      return;
    }
    syncing = true;
    let transformed = false;
    let syncError = "";
    let newErrors: CellEditError[] = [];
    // Everything this sync writes, snapshotted as it is sent.
    const sent: { row: number; values: Record<number, string | number | boolean | null> }[] = [];
    try {
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      const maxRow = Math.max(sheetRows, 1);
      const maxCol = Math.max(sheetCols, 1);
      const values = sheet.getRange(0, 0, maxRow, maxCol).getValues();
      const rawHeader = (values[0] ?? []).map((v: unknown) =>
        String(v ?? "").trim(),
      );
      const header = rawHeader.map((h, i) => h || `col_${i + 1}`);
      const dataRows = values.slice(1);
      const fresh = newRowEdits(dataRows, totalRows);
      for (const e of fresh) sent.push({ row: e.row, values: { ...e.values } });
      const current = columns.length
        ? columns
        : (await getMeta(datasetId)).variables.map((v) => v.name);

      const ops: unknown[] = [];
      const headerSet = new Set(header);
      const currentSet = new Set(current);

      if (header.length === current.length) {
        // Same width → interpret positional differences as renames.
        for (let i = 0; i < current.length; i++) {
          if (header[i] !== current[i] && !currentSet.has(header[i])) {
            ops.push({
              op: "rename_column",
              column: current[i],
              to: header[i],
            });
          }
        }
      } else {
        const toAdd = header.filter((h) => !currentSet.has(h));
        const toDrop = current.filter((c) => !headerSet.has(c));
        if (toDrop.length) ops.push({ op: "drop_columns", columns: toDrop });
        for (const name of toAdd)
          ops.push({ op: "add_column", name, dtype: "VARCHAR" });
      }

      const targetRows = structureRowCount(dataRows, totalRows);
      if (targetRows > totalRows) {
        ops.push({ op: "insert_rows", count: targetRows - totalRows });
      } else if (targetRows < totalRows) {
        const rowids = Array.from(
          { length: totalRows - targetRows },
          (_, k) => targetRows + k,
        );
        ops.push({ op: "delete_rows", rowids });
      }

      if (ops.length === 0) {
        syncing = false;
        await saveEdits();
        return;
      }

      busy = true;
      for (const e of pendingEdits) {
        if (e.row <= totalRows) sent.push({ row: e.row, values: { ...e.values } });
      }
      await saveEdits(true);
      await markDataset(datasetId);
      await transform(datasetId, ops);
      transformed = true;
      editErrors = [];
      if (targetRows > totalRows && fresh.length > 0) {
        try {
          const res = await updateCells(datasetId, fresh, OFFSET);
          savedCount += res.updated;
          newErrors = res.errors ?? [];
        } catch (e) {
          console.error("[sheet] saving new rows failed", e);
          syncError = String(e);
        }
      }
    } catch (e) {
      console.error("[sheet] structure sync failed", e);
      syncError = String(e);
    } finally {
      try {
        if (transformed) {
          datasetEdited.update((n) => n + 1);
          variablesUpdated.update((n) => n + 1);
          await loadDataset();
        }
      } finally {
        if (syncError) error = syncError;
        if (newErrors.length > 0) {
          editErrors = newErrors;
          highlightErrors(newErrors);
        }
        syncing = false;
        busy = false;
        afterSync(sent);
      }
    }
  }

  // Keep what was typed while a sync ran: put it back into the reloaded grid,
  // then save it, or run another sync for rows the engine does not have yet.
  function afterSync(
    sent: { row: number; values: Record<number, string | number | boolean | null> }[],
  ) {
    const { keep, resync } = pendingAfterSync(pendingEdits, sent, totalRows);
    pendingEdits = keep;
    if (keep.length > 0) {
      applying = true;
      try {
        const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
        for (const e of keep) {
          for (const [k, v] of Object.entries(e.values)) {
            const c = Number(k);
            if (e.row >= sheet.getMaxRows()) sheet.setRowCount(e.row + 10);
            sheet.getRange(e.row, c, 1, 1).setValue(v ?? "");
            sheetCols = Math.max(sheetCols, c + 1);
          }
          sheetRows = Math.max(sheetRows, e.row + 1);
        }
      } catch (e) {
        console.error("[sheet] restoring typed cells failed", e);
      } finally {
        applying = false;
      }
    }
    if (resync || syncQueued) {
      syncQueued = false;
      scheduleStructure();
    } else if (keep.length > 0) {
      if (saveTimer) clearTimeout(saveTimer);
      saveTimer = setTimeout(saveEdits, 900);
    }
  }

  async function doUndo() {
    if (undoDepth <= 0) return;
    try {
      await undoDataset(datasetId);
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      await loadDataset();
    } catch (e) {
      error = String(e);
    }
  }

  async function doRedo() {
    if (redoDepth <= 0) return;
    try {
      await redoDataset(datasetId);
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      await loadDataset();
    } catch (e) {
      error = String(e);
    }
  }

  async function saveEdits(duringSync = false) {
    saveTimer = null;
    // A running structure sync saves the pending edits when it finishes.
    if (syncing && duringSync !== true) return;
    // Rows past the engine's last row do not exist yet: applyStructure
    // inserts them and writes their values, so they stay pending here.
    const edits = pendingEdits.filter((e) => e.row <= totalRows);
    if (edits.length === 0) return;
    pendingEdits = pendingEdits.filter((e) => e.row > totalRows);
    try {
      await markDataset(datasetId);
      const res = await updateCells(datasetId, edits, OFFSET);
      savedCount += res.updated;
      editErrors = res.errors ?? [];
      if (editErrors.length > 0) {
        highlightErrors(editErrors);
      }
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      void refreshHistory();
    } catch (e) {
      error = String(e);
    }
  }

  // Tint the cells that failed so the user can see them in the grid.
  function highlightErrors(errs: CellEditError[]) {
    applying = true;
    try {
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      for (const err of errs) {
        const colIdx = columns.indexOf(err.column);
        if (colIdx < 0) continue;
        sheet.getRange(err.row + 1, colIdx, 1, 1).setBackgroundColor("#5a1f1f");
      }
    } catch {
      /* styling best-effort */
    } finally {
      applying = false;
    }
  }

  // Persist every cell in the loaded range. Used by Ctrl+S / "Sync" so formula
  // results and any edits the change-event missed are written back reliably.
  async function flushAllCells() {
    const nRows = Math.max(sheetRows - 1, 0);
    const nCols = Math.max(sheetCols, 1);
    if (nRows === 0 || nRows > 20000) return;
    const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
    const values = sheet.getRange(1, 0, nRows, nCols).getValues();
    const edits: {
      row: number;
      values: Record<number, string | number | boolean | null>;
    }[] = [];
    for (let r = 0; r < nRows; r++) {
      const rowVals: Record<number, string | number | boolean | null> = {};
      let any = false;
      for (let c = 0; c < nCols; c++) {
        const norm = normalizeCell(values[r][c]);
        rowVals[c] = norm;
        if (norm !== null && norm !== "") any = true;
      }
      if (any) edits.push({ row: r + 1, values: rowVals });
    }
    if (edits.length === 0) return;
    await markDataset(datasetId);
    const res = await updateCells(datasetId, edits, OFFSET);
    savedCount += res.updated;
    editErrors = res.errors ?? [];
    if (editErrors.length > 0) highlightErrors(editErrors);
    datasetEdited.update((n) => n + 1);
    variablesUpdated.update((n) => n + 1);
    void refreshHistory();
  }

  // Ctrl+S / "Sync": flush cell values first, then apply structural changes.
  async function syncAll() {
    error = "";
    if (saveTimer) {
      clearTimeout(saveTimer);
      saveTimer = null;
    }
    pendingEdits = [];
    try {
      await flushAllCells();
    } catch (e) {
      error = String(e);
    }
    await applyStructure();
  }
</script>

<div
  class="card"
  class:fs-host={fullscreen}
  style="padding: 0; overflow: hidden"
>
  <div class="sheet-toolbar">
    <span class="sheet-title" title={datasetId}>{datasetLabel || datasetId}</span>
    <span class="muted">
      {totalRows.toLocaleString()} rows · edits auto-save {savedCount > 0
        ? `· ${savedCount} cells saved`
        : ""}
    </span>
    <span class="muted hint">Ctrl+S sync · Ctrl+Z undo · Ctrl+Y redo</span>
    {#if totalRows > loadedRows}
      <button class="secondary small" onclick={loadMore} disabled={loadingMore}>
        {loadingMore
          ? "Loading…"
          : `Load more (${loadedRows.toLocaleString()}/${totalRows.toLocaleString()})`}
      </button>
    {/if}
    <button
      class="secondary small"
      onclick={doUndo}
      disabled={undoDepth <= 0}
      title="Undo (Ctrl+Z)">Undo{undoDepth > 0 ? ` (${undoDepth})` : ""}</button
    >
    <button
      class="secondary small"
      onclick={doRedo}
      disabled={redoDepth <= 0}
      title="Redo (Ctrl+Y)">Redo{redoDepth > 0 ? ` (${redoDepth})` : ""}</button
    >
    <button class="secondary small" onclick={() => syncAll()}
      >Sync structure</button
    >
    <button class="secondary small" onclick={() => loadDataset()}
      >Reload from dataset</button
    >
    <button
      class="secondary small"
      onclick={() =>
        downloadDatasetCsv(datasetId).catch((e) => (error = String(e)))}
      >Export CSV</button
    >
    <button
      class="secondary small"
      onclick={() => (fullscreen = !fullscreen)}
      title={fullscreen ? "Exit fullscreen (Esc)" : "Fullscreen"}
      >{fullscreen ? "⤢ Minimize" : "⤡ Maximize"}</button
    >
  </div>
  {#if error}
    <div class="sec sec-error" style="margin: 10px">{error}</div>
  {/if}
  {#if editErrors.length > 0}
    <div class="sec sec-error" style="margin: 10px">
      <strong>{editErrors.length} cell edit(s) could not be applied:</strong>
      <ul>
        {#each editErrors.slice(0, 12) as err, i (i)}
          <li>Row {err.row + 1}, {err.column}: {err.message}</li>
        {/each}
      </ul>
      {#if editErrors.length > 12}
        <span class="muted">… and {editErrors.length - 12} more.</span>
      {/if}
    </div>
  {/if}
  {#if busy}
    <div class="sec sec-blue" style="margin: 10px">Loading spreadsheet…</div>
  {/if}
  <div class="univer-container" bind:this={containerEl}></div>
</div>

<style>
  .sheet-toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 16px;
    border-bottom: 1px solid var(--border-soft);
  }

  .sheet-title {
    font-weight: 600;
  }

  .muted {
    color: var(--muted);
    font-size: 13px;
  }

  .small {
    margin-left: auto;
    padding: 4px 12px;
    font-size: 13px;
  }

  .univer-container {
    height: 62vh;
    width: 100%;
  }

  .fs-host {
    position: fixed;
    inset: 0;
    z-index: 9999;
    background: var(--bg);
    border: none;
    border-radius: 0;
    margin: 0;
    display: flex;
    flex-direction: column;
  }

  .fs-host .univer-container {
    height: auto;
    flex: 1;
  }

  .hint {
    margin-left: auto;
  }
</style>
