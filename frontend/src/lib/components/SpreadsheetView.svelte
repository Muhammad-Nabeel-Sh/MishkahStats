<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import { createUniver, LocaleType, mergeLocales, ThemeService } from "@univerjs/presets";
  import { SHEET_LOOKS, loadLook, saveLook, type SheetLook } from "../spreadsheetLooks";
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
    NOTHING_SENT,
    latestWins,
    mergePending,
    newRowEdits,
    pendingAfterSync,
    sheetRowCount,
    structureRowCount,
    textColumnIndexes,
    typedCells,
  } from "../tableUtils";
  import type { StampedEdit, SyncStamps } from "../tableUtils";
  import {
    SheetStructure,
    pendingAfterInsert,
    pendingAfterRemove,
    type StructOp,
  } from "../sheetStructure";

  let { datasetId }: { datasetId: string } = $props();

  let containerEl = $state<HTMLDivElement | undefined>(undefined);
  // A load is running (only the latest load clears it) / a sync is writing.
  let loadBusy = $state(false);
  let syncBusy = $state(false);
  // An undo or redo is running: saves and syncs wait for it.
  let historyBusy = $state(false);
  const busy = $derived(loadBusy || syncBusy || historyBusy);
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
  // Mishkah dark / Cool light, switched by the sun/moon button.
  let look = $state.raw<SheetLook>(loadLook());
  function toggleLook() {
    const l = look.dark ? SHEET_LOOKS.light : SHEET_LOOKS.dark;
    look = l;
    saveLook(l.id);
    try {
      univer?.__getInjector().get(ThemeService).setTheme(l.theme);
      univerAPI?.toggleDarkMode(l.dark);
      const sheet = univerAPI?.getActiveWorkbook()?.getActiveSheet();
      if (sheet && sheetCols > 0) paintLook(sheet, sheetCols, l);
    } catch (e) {
      console.error("[sheet] look switch failed", e);
    }
  }
  // Lets app.css give the sheet and its popups (opened in <body>) the
  // light colour scheme while the light look is on.
  $effect(() => {
    document.body.dataset.sheetLook = look.id;
    return () => {
      delete document.body.dataset.sheetLook;
    };
  });
  // Grid lines and the header row, per look.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  function paintLook(sheet: any, nCols: number, l: SheetLook) {
    sheet.setGridLinesColor(l.grid);
    if (nCols <= 0) return;
    const head = sheet.getRange(0, 0, 1, nCols);
    head.setBackgroundColor(l.header.bg);
    head.setFontWeight("bold");
    head.setFontColor(l.header.fg);
    head.setFontSize(13);
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let univerAPI: any = null;

  // Typed cells not yet saved. Each cell carries an edit stamp from
  // `editSeq`, so a sync can tell what it sent by edit order. Row 0 holds
  // header edits, which only a structure sync applies.
  let pendingEdits: StampedEdit[] = [];
  // Cells taken out of pendingEdits by a save that has not settled yet, and
  // cells whose save landed while a load was running. A load may have read
  // the engine before they landed, so it paints them back over its data.
  let inflight: StampedEdit[] = [];
  let landed: StampedEdit[] = [];
  // Cell saves that have not settled; undo and redo wait for them.
  const saving = new Set<Promise<void>>();
  let editSeq = 0;
  // Loads overlap (reload, undo, sync, effects); only the latest may paint.
  const loads = latestWins();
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
  // Rows and columns inserted, removed or moved in the grid and not yet sent
  // to the engine, by position. Reset by every load.
  let structure = new SheetStructure(0, []);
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
        darkMode: look.dark,
        theme: look.theme,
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
      // Not passed on to the grid: its own undo history starts with the data
      // being loaded into it, so its undo would blank the sheet.
      e.preventDefault();
      e.stopPropagation();
      doUndo();
    } else if (
      mod &&
      (e.key.toLowerCase() === "y" ||
        (e.key.toLowerCase() === "z" && e.shiftKey))
    ) {
      e.preventDefault();
      e.stopPropagation();
      doRedo();
    } else if (e.key === "Escape" && fullscreen) {
      fullscreen = false;
    }
  }

  let shownDataset: string | null = null;
  $effect(() => {
    void datasetId;
    if (shownDataset !== null && shownDataset !== datasetId) {
      const old = shownDataset;
      const oldLabel = untrack(() => datasetLabel) || old;
      untrack(() => leaveDataset(old, oldLabel));
    }
    datasetLabel = "";
    shownDataset = datasetId;
    if (univerAPI) loadDataset();
  });

  // The dataset prop changed: save what was typed into the old dataset to
  // the old dataset, and keep nothing of it for the new one. The grid still
  // shows the old dataset here (the new one paints after its fetch), so
  // header edits, new rows and row/column changes are read from it now.
  function leaveDataset(old: string, oldLabel: string) {
    if (saveTimer) clearTimeout(saveTimer);
    if (structTimer) clearTimeout(structTimer);
    saveTimer = structTimer = null;
    const needsSync =
      structure.changed || pendingEdits.some((e) => e.row === 0 || e.row > structure.rows);
    if (!needsSync || syncing || !univerAPI) {
      // A sync still running finishes for the old dataset on its own.
      void saveEdits(true, old);
    } else {
      let plan: StructurePlan | null = null;
      try {
        plan = planStructure();
      } catch (e) {
        console.error("[sheet] reading the grid on dataset switch failed", e);
      }
      if (plan) {
        const edits = pendingEdits
          .filter((e) => e.row >= 1 && e.row <= plan!.base)
          .map(({ row, values }) => ({ row, values: { ...values } }));
        void sendLeftChanges(old, oldLabel, plan, edits);
      }
    }
    pendingEdits = [];
    // Old-dataset cells must not be painted into the new grid.
    inflight = [];
    landed = [];
  }

  async function sendLeftChanges(
    id: string,
    label: string,
    plan: StructurePlan,
    edits: { row: number; values: Record<number, string | number | boolean | null> }[],
  ) {
    try {
      await settleSaves();
      if (plan.ops.length > 0) {
        await markDataset(id);
        await transform(id, plan.ops);
      }
      const cells = [...edits, ...plan.fresh];
      if (cells.length > 0) {
        await markDataset(id);
        const res = await updateCells(id, cells, OFFSET);
        if (res.errors?.length)
          console.warn("[sheet] cells of the dataset left were refused", id, res.errors);
      }
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
    } catch (e) {
      console.error("[sheet] saving the dataset left failed", id, e);
      error = `Your last changes to "${label}" could not be saved: ${e}`;
    }
  }

  async function loadDataset() {
    const token = loads.start();
    loadBusy = true;
    error = "";
    // Saves that land from now on may be missing from what this load reads.
    landed = [];
    try {
      const [win, meta] = await Promise.all([
        getWindow(datasetId, WINDOW_LIMIT, OFFSET),
        // The grid loads from the window alone if meta fails: no text
        // columns, and the id as label.
        getMeta(datasetId).catch((e) => {
          console.error("[sheet] loading meta failed", e);
          return null;
        }),
      ]);
      // A later load was started meanwhile: it owns the sheet and the state.
      if (!loads.isCurrent(token)) return;
      textCols = meta ? textColumnIndexes(win.columns, meta.variables) : [];
      datasetLabel = meta?.label || datasetId;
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
        sheet.setFrozenRows(1);
        sheet.setDefaultStyle({ ht: 2 }); // center-align cells by default
        if (win.columns.length > 0) {
          const head = sheet.getRange(0, 0, 1, nCols);
          head.setValues([win.columns]);
        }
        paintLook(sheet, nCols, look);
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
      // The grid now shows the engine's layout; changes not yet sent are gone with the repaint.
      structure = new SheetStructure(totalRows, win.columns, loadedRows);
      // The repaint wiped what was typed and not saved yet, and maybe cells
      // saved after this load read the engine; put them back, oldest first.
      // A running sync restores its pending cells itself (afterSync).
      restorePending([...landed, ...inflight]);
      landed = [];
      if (!syncing) {
        // Header edits and cells in rows the engine does not have need a
        // structure sync; blanks in such rows have nothing to store.
        const { keep, resync } = pendingAfterSync(pendingEdits, NOTHING_SENT, totalRows);
        pendingEdits = keep;
        restorePending(keep);
        if (resync) scheduleStructure();
      }
      void refreshHistory();
    } catch (e) {
      if (loads.isCurrent(token)) error = String(e);
    } finally {
      if (loads.isCurrent(token)) loadBusy = false;
    }
  }

  // Append the next window of rows without discarding what is already loaded
  // (and without triggering a structural full-replace).
  async function loadMore() {
    // Grid changes are sent first: the rows fetched next are numbered as the engine has them.
    if (structure.changed && !busy) await applyStructure();
    if (busy || loadingMore || loadedRows >= totalRows) return;
    loadingMore = true;
    error = "";
    const token = loads.start();
    try {
      const win = await getWindow(datasetId, WINDOW_LIMIT, loadedRows);
      // A reload started meanwhile repaints the sheet; do not append to it.
      if (!loads.isCurrent(token)) return;
      const nRows = win.rows.length;
      const nCols = win.columns.length;
      if (nRows === 0) return;
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      applying = true;
      try {
        sheet.setRowCount(sheetRows + nRows + 10);
        sheet.setColumnCount(Math.max(sheetCols, nCols, 100) + 5);
        for (const c of textCols) {
          sheet.getRange(sheetRows, c, nRows + 10, 1).setNumberFormat(TEXT_FORMAT);
        }
        sheet.getRange(sheetRows, 0, nRows, nCols).setValues(win.rows);
      } finally {
        applying = false;
      }
      loadedRows += nRows;
      sheetRows += nRows;
      structure = new SheetStructure(totalRows, columns, loadedRows);
    } catch (e) {
      if (loads.isCurrent(token)) error = String(e);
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
    // The grid's own undo and redo (its toolbar arrows) would replay its history,
    // which starts with the data being loaded, and blank the sheet. They run the
    // dataset's undo and redo instead.
    for (const [ev, run] of [
      [univerAPI.Event.BeforeUndo, () => doUndo()],
      [univerAPI.Event.BeforeRedo, () => doRedo()],
    ] as const) {
      const sub = univerAPI.addEvent(ev, (e: { cancel?: boolean }) => {
        e.cancel = true;
        run();
      });
      disposers.push(() => sub.dispose());
    }
    disposers.push(
      univerAPI.addEvent(univerAPI.Event.SheetValueChanged, (params: any) => {
        if (applying) return;
        let cells = typedCells(params?.payload);
        if (cells.length === 0) return;
        // Partly loaded: rows below the shown ones are not the end of the
        // data, and the engine rows there are not on screen.
        if (!structure.complete) {
          const below = cells.filter((c) => c.row > structure.shown);
          if (below.length > 0) {
            cells = cells.filter((c) => c.row <= structure.shown);
            blankCells(below);
            error =
              "Load all rows (Load more) before typing below the loaded ones; " +
              "what was typed there was not kept.";
          }
          if (cells.length === 0) return;
        }
        let structural = false;
        const byRow = new Map<number, StampedEdit>();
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
          // A header edit needs a full sync (column rename). It stays pending
          // as row 0, so a repaint before that sync puts it back.
          if (absRow < 1) structural = true;
          let edit = byRow.get(absRow);
          if (!edit) byRow.set(absRow, (edit = { row: absRow, values: {}, stamps: {} }));
          // A text column keeps text even if the grid parsed a number.
          edit.values[absCol] =
            absRow >= 1 && typeof value === "number" && textCols.includes(absCol)
              ? String(value)
              : value;
          edit.stamps[absCol] = ++editSeq;
        }
        for (const [absRow, edit] of byRow) {
          const existing = pendingEdits.find((e) => e.row === absRow);
          if (existing) {
            Object.assign(existing.values, edit.values);
            Object.assign(existing.stamps, edit.stamps);
          } else pendingEdits.push(edit);
        }
        if (structural) {
          // Edits stay pending: saveEdits writes existing rows, and
          // afterSync drops what the sync sent, by edit stamp.
          scheduleStructure();
        } else {
          if (saveTimer) clearTimeout(saveTimer);
          saveTimer = setTimeout(saveEdits, 900);
        }
      }),
    );

    // Rows and columns inserted, removed or moved (toolbar, context menu,
    // dragging, Univer's own undo). The mutations carry the exact range; the
    // commands that issue them are not counted, so nothing counts twice.
    disposers.push(
      univerAPI.onCommandExecuted((cmd: any) => {
        if (applying) return;
        const p = cmd?.params ?? {};
        switch (cmd?.id) {
          case "sheet.mutation.remove-rows":
            gridRowsRemoved(p.range.startRow, p.range.endRow);
            break;
          case "sheet.mutation.insert-row":
            gridRowsInserted(p.range.startRow, p.range.endRow - p.range.startRow + 1);
            break;
          case "sheet.mutation.move-rows":
            gridRowsMoved(
              p.sourceRange.startRow,
              p.sourceRange.endRow - p.sourceRange.startRow + 1,
              p.targetRange.startRow,
            );
            break;
          case "sheet.mutation.remove-col": {
            const n = p.range.endColumn - p.range.startColumn + 1;
            structure.removeCols(p.range.startColumn, p.range.endColumn);
            sheetCols = Math.max(1, sheetCols - n);
            gridColumnsChanged();
            break;
          }
          case "sheet.mutation.insert-col": {
            const n = p.range.endColumn - p.range.startColumn + 1;
            structure.insertCols(p.range.startColumn, n);
            sheetCols += n;
            gridColumnsChanged();
            break;
          }
          case "sheet.mutation.move-columns":
            structure.moveCols(
              p.sourceRange.startColumn,
              p.sourceRange.endColumn - p.sourceRange.startColumn + 1,
              p.targetRange.startColumn,
            );
            gridColumnsChanged();
            break;
        }
      }),
    );
  }

  // The header row cannot be removed, moved or pushed down: the sheet goes
  // back to the dataset as stored.
  function headerRowMoved() {
    pendingEdits = [];
    void loadDataset().then(() => {
      error = "The first row holds the variable names; it cannot be removed or moved.";
    });
  }

  function gridRowsRemoved(start: number, end: number) {
    if (start === 0) return headerRowMoved();
    structure.removeRows(start, end);
    pendingEdits = pendingAfterRemove(pendingEdits, start, end);
    sheetRows = Math.max(1, sheetRows - (end - start + 1));
    scheduleStructure();
  }

  function gridRowsInserted(start: number, count: number) {
    if (start === 0) return headerRowMoved();
    structure.insertRows(start, count);
    pendingEdits = pendingAfterInsert(pendingEdits, start, count);
    sheetRows += count;
    scheduleStructure();
  }

  // A move only reorders the rows between source and target: their cells
  // are saved again as the grid now holds them.
  function gridRowsMoved(from: number, count: number, to: number) {
    if (from === 0 || to === 0) return headerRowMoved();
    const lo = Math.min(from, to);
    const hi = to > from ? to - 1 : from + count - 1;
    const rows = Array.from({ length: hi - lo + 1 }, (_, k) => lo + k);
    pendingEdits = pendingEdits.filter((e) => e.row < lo || e.row > hi);
    rereadRows(rows);
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(saveEdits, 900);
  }

  // Columns were inserted, removed or moved: pending cells sit at new
  // column positions, so their rows are read again, whole, from the grid.
  function gridColumnsChanged() {
    rereadRows(pendingEdits.filter((e) => e.row >= 1).map((e) => e.row));
    scheduleStructure();
  }

  // Make grid rows pending again with every cell as the grid shows it now.
  function rereadRows(rows: number[]) {
    if (rows.length === 0) return;
    const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
    const width = Math.max(sheetCols, 1);
    for (const row of rows) {
      const vals = sheet.getRange(row, 0, 1, width).getValues()[0] ?? [];
      const edit: StampedEdit = { row, values: {}, stamps: {} };
      vals.forEach((v: unknown, c: number) => {
        edit.values[c] = normalizeCell(v);
        edit.stamps[c] = ++editSeq;
      });
      pendingEdits = [...pendingEdits.filter((e) => e.row !== row), edit];
    }
  }

  // Clear grid cells without recording them as typed.
  function blankCells(cells: { row: number; col: number }[]) {
    applying = true;
    try {
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      for (const c of cells) sheet.getRange(c.row, c.col, 1, 1).setValue("");
    } catch (e) {
      console.error("[sheet] clearing cells failed", e);
    } finally {
      applying = false;
    }
  }

  function scheduleStructure() {
    if (structTimer) clearTimeout(structTimer);
    structTimer = setTimeout(applyStructure, 900);
  }

  async function refreshHistory() {
    const id = datasetId;
    try {
      const h = await getHistory(id);
      if (id !== datasetId) return;
      undoDepth = h.undo;
      redoDepth = h.redo;
    } catch {
      /* history unavailable */
    }
  }

  type StructurePlan = {
    ops: StructOp[];
    // New rows typed below the data, written after the transform.
    fresh: { row: number; values: Record<number, string | number | boolean | null> }[];
    // Engine rows once the ops are applied, before rows added at the end.
    base: number;
    readStamp: number;
    // Rows or columns were inserted, removed or moved in the grid.
    gridChanged: boolean;
  };

  // Read the grid and turn what changed into transform ops: the queued row
  // and column changes, header edits, and new rows typed below the data.
  // Takes the queued changes; later ones are numbered as after these.
  function planStructure(): StructurePlan {
    const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
    const values = sheet
      .getRange(0, 0, Math.max(sheetRows, 1), Math.max(sheetCols, 1))
      .getValues();
    // The read covers every edit typed so far, for new rows and header.
    const readStamp = editSeq;
    const header = (values[0] ?? []).map(
      (v: unknown, i: number) => String(v ?? "").trim() || `col_${i + 1}`,
    );
    const gridChanged = structure.changed;
    const { ops, cols } = structure.plan(header);
    const base = structure.rows;
    let fresh: StructurePlan["fresh"] = [];
    let added = 0;
    // New rows only when the grid shows every row: below a partly loaded
    // dataset are unseen rows, not its end.
    if (structure.complete) {
      const dataRows = values.slice(1);
      added = Math.max(0, structureRowCount(dataRows, base) - base);
      if (added > 0) {
        ops.push({ op: "insert_rows", count: added });
        fresh = newRowEdits(dataRows, base);
      }
    }
    structure = new SheetStructure(base + added, cols, structure.shown + added);
    return { ops, fresh, base, readStamp, gridChanged };
  }

  // Send the grid's structural changes to the engine as targeted operations
  // (rows by position, columns by name), then save the typed cells.
  async function applyStructure() {
    if (structTimer) {
      clearTimeout(structTimer);
      structTimer = null;
    }
    if (syncing) {
      syncQueued = true;
      return;
    }
    // A load in flight would repaint the sheet under this sync, and an undo
    // or redo would interleave with its writes; try again after them.
    if (loadBusy || historyBusy) {
      scheduleStructure();
      return;
    }
    syncing = true;
    // Every request goes to the dataset this sync read, even if the prop
    // changes under it; after a switch it stops before the transform.
    const id = datasetId;
    let transformed = false;
    let syncError = "";
    let newErrors: CellEditError[] = [];
    let plan: StructurePlan | null = null;
    // What this sync sent, by edit stamp; 0 means nothing was sent.
    const sent: SyncStamps = { ...NOTHING_SENT, baseRows: totalRows };
    try {
      // Saves already sent use the row numbers from before these changes:
      // they land before the rows move.
      await settleSaves();
      if (datasetId !== id) return;
      plan = planStructure();
      sent.baseRows = plan.base;

      if (plan.ops.length === 0) {
        // The header read matches the engine: nothing to apply for it.
        sent.headerStamp = plan.readStamp;
        // Still syncing until the save ends, so no second sync starts.
        sent.saveStamp = editSeq;
        if (!(await saveEdits(true, id))) sent.saveStamp = 0;
        return;
      }

      syncBusy = true;
      await markDataset(id);
      if (datasetId !== id) return;
      await transform(id, plan.ops);
      transformed = true;
      sent.headerStamp = plan.readStamp;
      editErrors = [];
      // The engine now numbers rows as the grid does: save typed cells by grid row.
      totalRows = plan.base;
      sent.saveStamp = editSeq;
      if (!(await saveEdits(true, id))) sent.saveStamp = 0;
      if (plan.fresh.length > 0) {
        try {
          const res = await updateCells(id, plan.fresh, OFFSET);
          sent.readStamp = plan.readStamp;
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
      // Rows or columns changed in the grid but not in the engine: the
      // typed cells' positions no longer match it, so the sheet goes back to
      // the dataset as stored.
      const lostLayout = !transformed && syncError !== "" && plan?.gridChanged === true;
      try {
        if ((transformed || lostLayout) && datasetId === id) {
          if (lostLayout) pendingEdits = [];
          if (transformed) {
            datasetEdited.update((n) => n + 1);
            variablesUpdated.update((n) => n + 1);
          }
          await loadDataset();
        }
      } finally {
        const here = datasetId === id;
        if (here && syncError)
          error = lostLayout
            ? `Inserting, removing or moving rows or columns could not be saved (${syncError}). The sheet shows the dataset as stored.`
            : syncError;
        if (here && newErrors.length > 0) {
          editErrors = newErrors;
          highlightErrors(newErrors);
        }
        syncing = false;
        syncBusy = false;
        // After a switch, the pending cells belong to the new dataset and
        // this sync sent none of them.
        afterSync(here ? sent : NOTHING_SENT, here && !transformed && syncError !== "");
      }
    }
  }

  // Keep what was typed while a sync ran: put it back into the reloaded grid,
  // then save it, or run another sync for rows the engine does not have yet.
  // After a failed transform the unsent new-row cells stay pending, but no
  // sync is re-armed for them, so a failing engine is not retried in a loop;
  // the next edit or Ctrl+S syncs again.
  function afterSync(sent: SyncStamps, failed = false) {
    const { keep, resync } = pendingAfterSync(pendingEdits, sent, totalRows);
    pendingEdits = keep;
    restorePending(keep);
    if ((resync && !failed) || syncQueued) {
      syncQueued = false;
      scheduleStructure();
    } else if (keep.length > 0) {
      if (saveTimer) clearTimeout(saveTimer);
      saveTimer = setTimeout(saveEdits, 900);
    }
  }

  // Write typed, unsaved cells back into the sheet after a repaint wiped them.
  function restorePending(edits: StampedEdit[]) {
    if (edits.length === 0) return;
    applying = true;
    try {
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      for (const e of edits) {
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

  const doUndo = () => runHistory(undoDataset, () => undoDepth > 0);
  const doRedo = () => runHistory(redoDataset, () => redoDepth > 0);

  // Undo or redo. Not while a load or sync runs (an undo landing inside a
  // sync would revert its insert before the new-row values are written).
  // Typed cells and grid changes not saved yet are saved first, so an undo
  // undoes the latest change; saves already sent settle, so the engine sees
  // them in order.
  async function runHistory(
    action: (id: string) => Promise<unknown>,
    can: () => boolean,
  ) {
    if (syncing || busy) return;
    const id = datasetId;
    if (structure.changed || pendingEdits.length > 0) {
      if (saveTimer) clearTimeout(saveTimer);
      saveTimer = null;
      await applyStructure();
      if (id !== datasetId) return;
      await refreshHistory();
    }
    if (!can() || syncing || busy) return;
    historyBusy = true;
    try {
      await settleSaves();
      if (id !== datasetId) return;
      await action(id);
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      if (id === datasetId) await loadDataset();
    } catch (e) {
      if (id === datasetId) error = String(e);
    } finally {
      historyBusy = false;
    }
  }

  function trackSave(p: Promise<unknown>) {
    const settled = p.then(
      () => {},
      () => {},
    );
    saving.add(settled);
    void settled.then(() => saving.delete(settled));
  }

  async function settleSaves() {
    while (saving.size > 0) await Promise.all([...saving]);
  }

  // Move pending cells matching `pick` into `inflight`, for a save.
  function takePending(pick: (e: StampedEdit) => boolean): StampedEdit[] {
    const taken = pendingEdits.filter(pick);
    pendingEdits = pendingEdits.filter((e) => !pick(e));
    inflight = [...inflight, ...taken];
    return taken;
  }

  // A save of `taken` settled. On success, cells that landed while a load
  // ran are kept for that load to paint back; on failure they are pending
  // again (unless typed over since).
  function settleTaken(taken: StampedEdit[], ok: boolean, id: string) {
    inflight = inflight.filter((e) => !taken.includes(e));
    if (id !== datasetId) {
      if (!ok && taken.length > 0)
        console.error("[sheet] cells of a dataset no longer shown were not saved", id, taken);
      return;
    }
    if (ok) {
      if (loadBusy) landed = [...landed, ...taken];
    } else {
      pendingEdits = mergePending(pendingEdits, taken);
    }
  }

  // Save pending cells of existing rows to dataset `id`. Returns false if
  // the save failed (the cells are pending again).
  async function saveEdits(duringSync = false, id = datasetId): Promise<boolean> {
    saveTimer = null;
    // A running structure sync saves the pending edits when it finishes.
    if (syncing && duringSync !== true) return true;
    // An undo or redo is running; save after it.
    if (historyBusy && duringSync !== true) {
      saveTimer = setTimeout(saveEdits, 900);
      return true;
    }
    // Rows moved in the grid and not yet in the engine: the sync saves the
    // cells once the engine numbers rows as the grid does.
    if (structure.changed && duringSync !== true) {
      scheduleStructure();
      return true;
    }
    // Rows past the engine's last row do not exist yet, and the header
    // (row 0) is not a data row: applyStructure handles both.
    const taken = takePending((e) => e.row >= 1 && e.row <= totalRows);
    if (taken.length === 0) return true;
    const edits = taken.map(({ row, values }) => ({ row, values: { ...values } }));
    const job = (async () => {
      await markDataset(id);
      return updateCells(id, edits, OFFSET);
    })();
    trackSave(job);
    let ok = false;
    try {
      const res = await job;
      ok = true;
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      if (id === datasetId) {
        savedCount += res.updated;
        editErrors = res.errors ?? [];
        if (editErrors.length > 0) highlightErrors(editErrors);
        void refreshHistory();
      }
    } catch (e) {
      if (id === datasetId) error = String(e);
      else console.error("[sheet] saving cells failed", id, e);
    } finally {
      settleTaken(taken, ok, id);
    }
    return ok;
  }

  // Tint the cells that failed so the user can see them in the grid.
  function highlightErrors(errs: CellEditError[]) {
    applying = true;
    try {
      const sheet = univerAPI.getActiveWorkbook().getActiveSheet();
      for (const err of errs) {
        const colIdx = columns.indexOf(err.column);
        if (colIdx < 0) continue;
        sheet.getRange(err.row + 1, colIdx, 1, 1).setBackgroundColor(look.errorBg);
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
    const id = datasetId;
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
      // Rows past the engine's last row do not exist yet; the structure
      // sync that follows inserts them and writes their values.
      if (any && r + 1 <= totalRows) edits.push({ row: r + 1, values: rowVals });
    }
    if (edits.length === 0) return;
    // Pending cells in the rows sent here are covered by this read; take
    // them so they are not saved twice, and restore them if this fails.
    const rows = new Set(edits.map((e) => e.row));
    const taken = takePending((e) => rows.has(e.row));
    const job = (async () => {
      await markDataset(id);
      return updateCells(id, edits, OFFSET);
    })();
    trackSave(job);
    let ok = false;
    try {
      const res = await job;
      ok = true;
      datasetEdited.update((n) => n + 1);
      variablesUpdated.update((n) => n + 1);
      if (id === datasetId) {
        savedCount += res.updated;
        editErrors = res.errors ?? [];
        if (editErrors.length > 0) highlightErrors(editErrors);
        void refreshHistory();
      }
    } finally {
      settleTaken(taken, ok, id);
    }
  }

  // Resolves once no load, undo/redo or sync runs. While one does, the grid
  // may not show the dataset as stored (an undo repaints it when done).
  async function whenIdle() {
    while (loadBusy || historyBusy || syncing) await new Promise((r) => setTimeout(r, 50));
  }

  // Ctrl+S / "Sync": flush cell values first, then apply structural changes.
  async function syncAll() {
    error = "";
    if (saveTimer) {
      clearTimeout(saveTimer);
      saveTimer = null;
    }
    const id = datasetId;
    // Reading the grid during an undo would write the undone values back.
    await whenIdle();
    if (id !== datasetId) return;
    // Pending cells stay pending: the flush takes only the rows it sends,
    // and the structure sync (now, or after a load) handles the rest. With
    // rows moved in the grid and not yet in the engine, the flush would
    // write them to the old row numbers; the sync saves the cells instead.
    if (!structure.changed) {
      try {
        await flushAllCells();
      } catch (e) {
        if (id === datasetId) error = String(e);
      }
    }
    if (id === datasetId) await applyStructure();
  }
</script>

<div
  class="card sheet-card"
  class:fs-host={fullscreen}
>
  <div class="sheet-toolbar">
    <div class="sheet-info">
      <span class="sheet-title" title={datasetId}>{datasetLabel || datasetId}</span>
      <span class="muted">
        {totalRows.toLocaleString()} rows · edits auto-save {savedCount > 0
          ? `· ${savedCount} cells saved`
          : ""}
      </span>
      <span class="muted hint">Ctrl+S sync · Ctrl+Z undo · Ctrl+Y redo</span>
    </div>
    <div class="sheet-actions">
      <button
        class="secondary small look-toggle"
        onclick={toggleLook}
        title={look.dark ? "Switch to light sheet" : "Switch to dark sheet"}
        aria-label={look.dark ? "Switch to light sheet" : "Switch to dark sheet"}
      >
        {#if look.dark}
          <!-- sun: go light -->
          <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
          </svg>
        {:else}
          <!-- moon: go dark -->
          <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
          </svg>
        {/if}
      </button>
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
        disabled={undoDepth <= 0 || busy}
        title="Undo (Ctrl+Z)">Undo{undoDepth > 0 ? ` (${undoDepth})` : ""}</button
      >
      <button
        class="secondary small"
        onclick={doRedo}
        disabled={redoDepth <= 0 || busy}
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
  </div>
  <div class="univer-container" bind:this={containerEl}></div>
  <!-- Below the grid: a message above it would push the grid down, and
       Univer keeps the old position, so clicks would land rows too low. -->
  {#if error}
    <div class="sec sec-error" role="alert" style="margin: 10px">{error}</div>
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
</div>

<style>
  /* Not an inline style: that would cancel .fs-host's room for the window controls. */
  .sheet-card {
    padding: 0;
    overflow: hidden;
  }

  .sheet-toolbar {
    container-type: inline-size;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
    padding: 10px 16px;
    border-bottom: 1px solid var(--border-soft);
  }

  .sheet-info {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 12px;
    min-width: 0;
  }

  .sheet-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .sheet-title {
    font-weight: 600;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .muted {
    color: var(--muted);
    font-size: 13px;
  }

  .small {
    padding: 4px 12px;
    font-size: 13px;
    white-space: nowrap;
  }

  .look-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 4px 8px;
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
    padding-top: var(--chrome-top, 0px);
  }

  .fs-host .univer-container {
    height: auto;
    flex: 1;
  }

  .muted {
    white-space: nowrap;
  }

  @container (max-width: 720px) {
    .hint {
      display: none;
    }
  }
</style>
