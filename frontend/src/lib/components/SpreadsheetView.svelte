<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import { createUniver, LocaleType, mergeLocales } from "@univerjs/presets";
  import { UniverSheetsCorePreset } from "@univerjs/preset-sheets-core";
  import UniverPresetSheetsCoreEnUS from "@univerjs/preset-sheets-core/locales/en-US";
  import "@univerjs/preset-sheets-core/lib/index.css";
  import { getWindow, replaceDataset, updateCells } from "../api";
  import { datasetEdited, spreadsheetReload, variablesUpdated } from "../stores";

  let { datasetId }: { datasetId: string } = $props();

  let containerEl = $state<HTMLDivElement | undefined>(undefined);
  let busy = $state(false);
  let error = $state("");
  let notice = $state("");
  let loadedRows = $state(0);
  let totalRows = $state(0);
  let savedCount = $state(0);
  let dbg = $state("");
  let fullscreen = $state(false);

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
  let sheetCols = 0;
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
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      notice = "Saving & syncing structure…";
      fullSync();
    } else if (e.key === "Escape" && fullscreen) {
      fullscreen = false;
    }
  }

  $effect(() => {
    void datasetId;
    if (univerAPI) loadDataset();
  });

  async function loadDataset() {
    busy = true;
    error = "";
    try {
      const win = await getWindow(datasetId, WINDOW_LIMIT, OFFSET);
      totalRows = win.total;
      loadedRows = Math.min(win.rows.length, WINDOW_LIMIT);

      const existing = univerAPI.getActiveWorkbook();
      const workbook =
        existing ?? univerAPI.createWorkbook({ name: datasetId });
      if (existing) {
        // replace sheet content: clear then set
      }
      const sheet = workbook.getActiveSheet();
      const nCols = Math.max(win.columns.length, 1);
      const nRows = win.rows.length;

      sheet.setRowCount(nRows + 10);
      sheet.setColumnCount(nCols + 5);
      sheet.setGridLinesColor("#33363f");
      sheet.setFrozenRows(1);
      sheet.setDefaultStyle({ ht: 2 }); // center-align cells by default
      if (win.columns.length > 0) {
        sheet.getRange(0, 0, 1, nCols).setValues([win.columns]);
        sheet.getRange(0, 0, 1, nCols).setFontWeight("bold");
        sheet.getRange(0, 0, 1, nCols).setFontColor("#ff2b2b");
        sheet.getRange(0, 0, 1, nCols).setFontSize(13);
      }
      if (nRows > 0) {
        sheet.getRange(1, 0, nRows, nCols).setValues(win.rows);
        // sheet.getRange(1, 0, nRows, nCols).setFontColor("#fafafa");
      }
      sheetRows = nRows + 1;
      sheetCols = nCols;
      notice =
        totalRows > loadedRows
          ? `Loaded first ${loadedRows.toLocaleString()} of ${totalRows.toLocaleString()} rows. Edits save to the dataset automatically.`
          : `Loaded ${loadedRows.toLocaleString()} rows. Edits save to the dataset automatically.`;
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  function subscribeEdits() {
    dbg = "listeners attached";
    disposers.push(
      univerAPI.addEvent(univerAPI.Event.SheetValueChanged, (params: any) => {
      const { effectedRanges, payload } = params;
      const matrix = payload?.value ?? {};
      let structural = false;
      for (const range of effectedRanges) {
        const { startRow, startColumn } = range.getRange();
        for (const [rowKey, rowVals] of Object.entries<Record<number, unknown>>(
          matrix,
        )) {
          const absRow = startRow + Number(rowKey);
          const values: Record<number, string | number | boolean | null> = {};
          for (const [colKey, val] of Object.entries(rowVals)) {
            const absCol = startColumn + Number(colKey);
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
            values[absCol] = val as string | number | boolean | null;
          }
          if (absRow < 1) {
            structural = true; // header edited → full sync (column rename)
            continue;
          }
          const existing = pendingEdits.find((e) => e.row === absRow);
          if (existing) Object.assign(existing.values, values);
          else pendingEdits.push({ row: absRow, values });
        }
      }
      if (structural) {
        pendingEdits = [];
        scheduleFullSync();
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
        console.log("[sheet] structural:", id);
        sheetCols += 1;
        notice = "Structure changed — syncing…";
        scheduleFullSync();
      } else if (/delete-col/.test(id)) {
        console.log("[sheet] structural:", id);
        sheetCols = Math.max(1, sheetCols - 1);
        notice = "Structure changed — syncing…";
        scheduleFullSync();
      } else if (/insert-row/.test(id)) {
        console.log("[sheet] structural:", id);
        sheetRows += 1;
        notice = "Structure changed — syncing…";
        scheduleFullSync();
      } else if (/delete-row/.test(id)) {
        console.log("[sheet] structural:", id);
        sheetRows = Math.max(2, sheetRows - 1);
        notice = "Structure changed — syncing…";
        scheduleFullSync();
      }
      }),
    );
  }

  function scheduleFullSync() {
    if (structTimer) clearTimeout(structTimer);
    structTimer = setTimeout(fullSync, 900);
  }

  async function fullSync() {
    structTimer = null;
    console.log("[sheet] fullSync start", { sheetRows, sheetCols });
    try {
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      const maxRow = Math.max(sheetRows, 2);
      const maxCol = Math.max(sheetCols, 1);
      const values = sheet.getRange(0, 0, maxRow, maxCol).getValues();
      const columns = (values[0] ?? []).map((v: unknown) => String(v ?? "col"));
      console.log("[sheet] fullSync read", {
        maxRow,
        maxCol,
        headerRow: values[0],
        columns,
        dataRows: values.length - 1,
      });
      const rows = values.slice(1);
      const meta = await replaceDataset(datasetId, columns, rows);
      console.log(
        "[sheet] fullSync replaced -> dataset columns:",
        meta.variables.map((v) => v.name),
      );
      sheetRows = meta.n + 1;
      sheetCols = Math.max(meta.variables.length, 1);
      totalRows = meta.n;
      loadedRows = meta.n;
      dbg = `synced at ${new Date().toLocaleTimeString()}`;
      notice = `Structure synced to dataset (${meta.n} rows × ${meta.variables.length} columns).`;
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      await loadDataset();
    } catch (e) {
      console.error("[sheet] fullSync failed", e);
      error = String(e);
    }
  }

  async function saveEdits() {
    saveTimer = null;
    if (pendingEdits.length === 0) return;
    const edits = pendingEdits;
    pendingEdits = [];
    try {
      const res = await updateCells(datasetId, edits, OFFSET);
      savedCount += res.updated;
      if (res.errors.length > 0) {
        error = `Some edits failed:\n${res.errors.slice(0, 8).join("\n")}`;
      } else {
        notice = `${res.updated} cell(s) saved to dataset.`;
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      }
    } catch (e) {
      error = String(e);
    }
  }
</script>

<div
  class="card"
  class:fs-host={fullscreen}
  style="padding: 0; overflow: hidden"
>
  <div class="sheet-toolbar">
    <span class="sheet-title">{datasetId}</span>
    <span class="muted">
      {totalRows.toLocaleString()} rows · edits auto-save {savedCount > 0
        ? `· ${savedCount} cells saved`
        : ""}
      {dbg ? ` · ${dbg}` : ""}
    </span>
    <span class="muted hint">Ctrl+S = save & sync</span>
    <button class="secondary small" onclick={() => fullSync()}
      >Sync structure now</button
    >
    <button class="secondary small" onclick={() => loadDataset()}
      >Reload from dataset</button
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
  {#if busy}
    <div class="sec sec-blue" style="margin: 10px">Loading spreadsheet…</div>
  {/if}
  {#if notice && !busy}
    <div class="sec sec-blue" style="margin: 10px; font-size: 13px">
      {notice}
    </div>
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
