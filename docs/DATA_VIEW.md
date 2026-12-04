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

Edit each column's **label**, **measure** (nominal / ordinal / scale), **value
labels** and **user-missing rules**, and add or remove columns. Labels flow
through to the Data View headers, the summary, and analysis dialogs. Declared
user-missing codes are masked for analyses but remain visible in the data grid
and exports.

## Notes

- The grid shows raw column names in the Spreadsheet tab (renaming there is a
  deliberate structural edit); the Data View shows labels.
- Spreadsheet formula cells are evaluated by the grid and the **result value** is
  what gets saved. Formulas are not persisted as live formulas; use **Compute
  New Variable** (Data page transform tools) for a derived column whose
  expression can be reproduced and exported.
- Choosing a table on **Data Tables** does not change the dataset selected here.
  Use that page's **Open in Data** button when you want the table's dataset to
  become the active one. See [the data tables audit](DATA_TABLES_AUDIT.md) for
  the full comparison with Prism and other packages.
- Very large datasets: the Data View stays responsive through paging; the
  Spreadsheet loads a window at a time and virtualises rows.
