# Data View & Spreadsheet

A short guide to the two ways the **Data** page lets you look at a dataset.
The Data page has three tabs: **Data View** (read-only grid), **Spreadsheet**
(editable), and **Variable View** (column metadata).

## Data View (read-only)

A paged, read-only grid for exploring a dataset without the risk of editing it.

- **Paging** — only one window of rows is loaded at a time. Choose a page size
  (1,000 / 5,000 / 10,000 / 50,000 rows) and move with the `« ‹ ›` controls. The
  range indicator shows which rows are on screen.
- **Search** — the search box filters across *every* column (case-insensitive)
  and the header shows `matched of total` rows. Clearing it restores the full
  set.
- **Columns** — the `Columns` dropdown shows/hides individual columns (by
  label). At least one column always stays visible. `Show all` resets it.
- **Friendly headers** — column headers use each variable's **label** (set in
  Variable View), not the raw name.
- **Toolbar** — `Copy` (selected cells), `Reset view` (clears grouping/sort and
  the saved view), `Export CSV` (whole dataset), `Summary` (per-column profile
  modal), and `Edit in Spreadsheet`.
- **Summary modal** — a sortable profile per column: type, missing %, distinct
  count, min/max/mean/std and quartiles (computed by the engine with DuckDB
  `SUMMARIZE`).
- **Persistent view** — page size, hidden columns and the grid's grouping/sort
  configuration are remembered **per dataset** and restored next time.

## Spreadsheet (editable)

An editable grid (Univer) that writes changes back to the dataset.

- **Auto-save** — cell edits save automatically (debounced). The engine coerces
  values to the column's type; values that cannot be represented (e.g. text in a
  numeric column) are rejected, the cell is tinted red, and the reason is listed
  above the grid.
- **Structural edits are non-destructive** — adding/removing/renaming columns or
  inserting/deleting rows is translated into targeted operations on the dataset
  (it never rewrites or truncates the whole table).
- **Full load required for structure** — structural edits need the whole dataset
  loaded. If only a window is loaded, use **Load more** first; cell edits in the
  loaded rows still save normally.
- **Undo / redo** — every edit batch and structural change is snapshotted.
  Use the toolbar buttons or **Ctrl+Z** / **Ctrl+Y** (Ctrl+Shift+Z).
- **Paging** — loads the first window of rows; **Load more** appends the next
  window without discarding what is already there.
- **Export CSV** — download the whole dataset at any time.
- **Ctrl+S** — sync pending structural changes immediately.

## Variable View

Edit each column's **label** and **measure** (nominal / ordinal / scale), and
add or remove columns. Labels flow through to the Data View headers, the
summary, and analysis dialogs.

## Notes

- The grid shows raw column names in the Spreadsheet tab (renaming there is a
  deliberate structural edit); the Data View shows labels.
- Very large datasets: the Data View stays responsive through paging; the
  Spreadsheet loads a window at a time and virtualises rows.
