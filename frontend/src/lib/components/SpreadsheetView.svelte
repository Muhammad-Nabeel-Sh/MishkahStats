<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import { createUniver, LocaleType, mergeLocales } from "@univerjs/presets";
  import { UniverSheetsCorePreset } from "@univerjs/preset-sheets-core";
  import UniverPresetSheetsCoreEnUS from "@univerjs/preset-sheets-core/locales/en-US";
  import "@univerjs/preset-sheets-core/lib/index.css";
  import { getWindow, updateCells } from "../api";

  let { datasetId }: { datasetId: string } = $props();

  let containerEl = $state<HTMLDivElement | undefined>(undefined);
  let busy = $state(false);
  let error = $state("");
  let notice = $state("");
  let loadedRows = $state(0);
  let totalRows = $state(0);
  let savedCount = $state(0);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let univer: any = null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let univerAPI: any = null;

  let pendingEdits: {
    row: number;
    values: Record<number, string | number | boolean | null>;
  }[] = [];
  let saveTimer: ReturnType<typeof setTimeout> | null = null;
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
      window.addEventListener("spreadsheet-reload", onReloadEvent);
    } catch (e) {
      error = String(e);
    }
  });

  onDestroy(() => {
    if (saveTimer) clearTimeout(saveTimer);
    window.removeEventListener("spreadsheet-reload", onReloadEvent);
    univer?.dispose();
  });

  function onReloadEvent() {
    if (datasetId) loadDataset();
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

      sheet.setGridLinesColor("#33363f");
      sheet.setFrozenRows(1);
      sheet.setDefaultStyle({ ht: 2 }); // center-align cells by default
      if (win.columns.length > 0) {
        sheet.getRange(0, 0, 1, nCols).setValues([win.columns]);
        sheet.getRange(0, 0, 1, nCols).setFontWeight("bold");
        // sheet.getRange(0, 0, 1, nCols).setFontColor("#fafafa");
        sheet.getRange(0, 0, 1, nCols).setFontSize(13);
      }
      if (nRows > 0) {
        sheet.getRange(1, 0, nRows, nCols).setValues(win.rows);
        // sheet.getRange(1, 0, nRows, nCols).setFontColor("#fafafa");
      }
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
    univerAPI.addEvent(univerAPI.Event.SheetValueChanged, (params: any) => {
      const { effectedRanges, payload } = params;
      const matrix = payload?.value ?? {};
      for (const range of effectedRanges) {
        const { startRow, startColumn } = range.getRange();
        for (const [rowKey, rowVals] of Object.entries<Record<number, unknown>>(
          matrix,
        )) {
          const absRow = startRow + Number(rowKey);
          if (absRow < 1) continue; // header row
          const values: Record<number, string | number | boolean | null> = {};
          for (const [colKey, val] of Object.entries(rowVals)) {
            values[startColumn + Number(colKey)] = val as string | number | boolean | null;
          }
          const existing = pendingEdits.find((e) => e.row === absRow);
          if (existing) Object.assign(existing.values, values);
          else pendingEdits.push({ row: absRow, values });
        }
      }
      if (saveTimer) clearTimeout(saveTimer);
      saveTimer = setTimeout(saveEdits, 900);
    });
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
        window.dispatchEvent(new CustomEvent("dataset-edited"));
      }
    } catch (e) {
      error = String(e);
    }
  }
</script>

<div class="card" style="padding: 0; overflow: hidden">
  <div class="sheet-toolbar">
    <span class="sheet-title">{datasetId}</span>
    <span class="muted">
      {totalRows.toLocaleString()} rows · edits auto-save {savedCount > 0
        ? `· ${savedCount} cells saved`
        : ""}
    </span>
    <button class="secondary small" onclick={() => loadDataset()}
      >Reload from dataset</button
    >
  </div>
  {#if error}
    <div class="callout error" style="margin: 10px">{error}</div>
  {/if}
  {#if busy}
    <div class="callout" style="margin: 10px">Loading spreadsheet…</div>
  {/if}
  {#if notice && !busy}
    <div class="callout info" style="margin: 10px; font-size: 13px">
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

  .callout.info {
    border-left-color: var(--blue);
  }
</style>
