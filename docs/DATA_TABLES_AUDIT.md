# Data Tables Audit

**Status:** 2026-11-25 · scope: the **Data Tables** workspace, the Data page grids
(Data View, Spreadsheet, Variable View), and their hand-off to analyses and
reports.

This audit was written after two user-visible regressions:

1. opening **Data Tables** silently changed the app-wide active dataset to a
   generated table (`my_table`, `my_table_2`, …), and
2. the table cells rendered white text on a white browser-default input
   background.

Both are fixed. The rest of this page records what the system does now, how it
compares with GraphPad Prism and the main general-purpose packages, and which
gaps remain.

### Phase status

| Phase | Outcome |
|---|---|
| 0 · Protect the fixes | **Done**: model, migration and engine regression tests plus Playwright E2E coverage for active-dataset stability, contrast, paste, validation, replicates and configuration. |
| 1 · Engine/project persistence | **Done**: `typed_tables` store, CRUD endpoints, `.sdproj` round-trip, browser-cache fallback, legacy import/cleanup banner. |
| 2 · Replicate subcolumns and analysis choice | **Done**: 1–10 replicate subcolumns for grouped and XY tables with mean/SD/SEM/n summary; analysis picker with persisted per-test parameter dialogs; custom analyses via Analyze. |
| 3 · Grid mechanics and formatting | **Done**: arrows/Shift selection, marquee drag, copy/cut, fill down/right and drag-fill handle, table-local undo/redo, per-column formats, resizable widths and per-cell bold/italic/underline/alignment. |
| 4 · More layouts and metadata | **Done**: eight layouts including Nested; editable value labels and user-missing rules; formulas documented. Formal nested inference is delegated to Analyze/mixed models. |
| 5 · Graph hand-off, accessibility, scale | **Done**: Graph Builder opens with the table dataset preselected; labelled controls, keyboard movement/resizing and live regions; definitions no longer depend on localStorage size. |

## 1. What was wrong

### 1.1 The active dataset switched by itself

**Root cause.** `TablesPage` called `/api/tables/save` on every mount and then
ran `activeDatasetId.set(out.dataset.id)`. The table page therefore selected its
own generated dataset for the whole application. Because `datasetId` was reset
on every visit, each visit also registered a new dataset (`my_table`,
`my_table_2`, …), so the Data page, Analyze page and dataset picker all appeared
to jump to a random table.

**Fix.**

- Data Tables no longer writes `activeDatasetId` implicitly. The working dataset
  is local to the table page.
- The table definitions are kept in a small browser library
  (`statsdesk.dataTables.v1`) with a stable local id and engine dataset id, so
  revisiting the page edits the same table instead of creating another one.
- **Open in Data** is now the explicit action that selects the table's dataset
  for the rest of the app.
- The active dataset itself is remembered in the browser profile
  (`statsdesk.activeDatasetId`) and validated against the engine list on load,
  so a restart no longer selects the alphabetically first example.
- When no dataset is remembered, pages prefer the engine's marked default
  (`clinical_example`) rather than whatever table happens to sort first.
- The engine now exposes a `default` flag in `/api/datasets` for this purpose.

**Related engine bug found while testing.** Dataset names were deduplicated
case-sensitively (`my_table` vs `My_table`), but DuckDB identifiers are
case-insensitive. A table named “My table” against an existing `my_table`
returned HTTP 500. Name and column deduplication now compare casefolded names;
a regression test covers this.

### 1.2 White cells with white text

**Root cause.** The typed-table grid used `<input>` elements without a `type`
attribute. `app.css` styled `input[type="text"]`, `input[type="number"]`, etc.,
but not an input with no type attribute. The browser therefore used its default
white field background, while `color: inherit` gave the text the app's light
`#fafafa` colour.

**Fix.**

- The global form styles now cover `input:not([type])` (and the common text-like
  types), and `color-scheme: dark` is set on the document.
- The typed-table grid has its own high-contrast cell, header, focus and
  invalid-cell styles, so it does not depend on the generic form style.
- This also fixes the same latent problem in other untyped inputs (for example
  meta-analysis cells and report titles).

## 2. What the Data Tables workspace does now

- Eight Prism-style layouts: **Column**, **XY**, **Grouped**, **Contingency**,
  **Survival**, **Parts of whole**, **Multiple variables** and **Nested**.
- The named table library is stored in the **engine**, so definitions survive
  restarts, travel in `.sdproj` project files, and are not limited by browser
  localStorage. The browser keeps an offline cache only.
- Existing browser-local tables are migrated to the engine once; legacy
  `my_table_*` datasets are surfaced in a banner where they can be imported into
  a named table or deleted after confirmation.
- Multiple named tables: **New**, **Duplicate**, **Delete**, rename, and switch
  without reloading the page. Deleting a table also deletes its generated
  dataset after the second-click confirmation.
- Live recomputation (debounced) or manual **Analyze now**.
- The table type proposes analyses; a checkbox picker selects which run.
  **More analyses…** opens the full Analyze page on the table's dataset for
  custom test parameters.
- Grouped tables have configurable **replicate subcolumns** (1–10) with a
  replicate summary table showing mean, SD, SEM and n per row-factor level and
  group.
- Per-column **display formats** (auto, integer, decimals, scientific, percent)
  and draggable/keyboard-resizable column widths. Formatting affects display and
  copy; raw entry precision is preserved.
- Multi-cell **paste from Excel, Google Sheets or Prism** (tab- or CSV-separated,
  including quoted fields); the grid grows to fit the pasted block. A column of
  decimal-comma values is treated as one column, not as a CSV.
- Keyboard entry and range work: arrows, Shift+arrows, **Ctrl+C/X**,
  **Ctrl+D/R** fill down/right, **Ctrl+Z/Y** undo/redo, Enter/Shift+Enter.
- Add/remove rows and columns, with structural columns (X, row labels, survival
  time/event/group) protected.
- In-cell validation that mirrors the engine: numeric cells, decimal commas,
  grouped replicate lists, whole-number counts, 1/0 event codes, required X and
  event/time fields.
- Header statistics: n, mean ± SD for continuous columns, N for contingency and
  parts-of-whole columns, event counts for survival.
- Stale-request protection: edits invalidate in-flight analyses, so old results
  cannot overwrite newer ones.
- Explicit **Open in Data**, **Graph Builder**, **Copy table**, **Export CSV**,
  and **Add tables to report** actions.
- **Variable View** now edits value labels (e.g. `1 = male; 2 = female`) in
  addition to labels and measurement levels.
- Spreadsheet formula behaviour is documented: formulas are evaluated by Univer
  and their result values are saved; use **Compute New Variable** for a
  reproducible derived column.

## 3. Comparison with other statistics software

Legend: ● strong · ◐ partial · ○ missing.

| Capability | Statistics Desktop | GraphPad Prism | SPSS | Minitab | jamovi / JASP |
|---|---|---|---|---|---|
| Prism-style typed data table layouts | ● 8 (column, XY, grouped, contingency, survival, parts of whole, multiple variables, nested) | ● 8 | ○ (Data Editor is a flat sheet) | ◐ (worksheet columns; layouts are user-made) | ○ (flat spreadsheet) |
| Replicate subcolumns / automatic mean, SD, SEM, N per group | ● grouped and XY tables have 1–10 replicate subcolumns; grouped has a mean/SD/SEM/n summary | ● | ○ | ◐ | ○ |
| Multi-table workspace | ● named engine-backed library; one working dataset per table | ● data tables and sheets in a project | ● multiple data files | ● multiple worksheets | ● multiple data sets |
| Table definitions survive app restart | ● engine store and `.sdproj`; browser cache is a fallback | ● project file | ● data file/project | ● project | ● project |
| Cell paste from Excel | ● tab/CSV blocks, grows grid, decimal-comma-safe | ● | ● | ● | ● |
| Keyboard grid navigation | ● arrows, Shift+arrows, marquee drag, fill handle, Ctrl+C/X, Ctrl+D/R, Ctrl+Z/Y | ● | ● | ● | ● |
| Formula / computed columns that stay live | ◐ Compute creates a reproducible variable; Univer formulas save their result value, not the formula | ◐ (analysis transforms, not sheet formulas) | ◐ | ● column formulas | ● computed variables |
| Inline data validation | ● numeric/count/event checks with cell highlighting | ◐ | ◐ | ◐ | ◐ |
| Analysis choice per table | ● toggle suggested analyses, edit their parameters per table, and open Analyze for arbitrary tests | ● full analysis dialogs and multiple analyses per table | ● | ● | ● |
| Live-updating analyses | ● | ○ (re-run) | ○ | ◐ | ● |
| Number formatting in the data table | ● per-column formats, display/copy formatting, resizable widths and per-cell bold/italic/underline/alignment | ● decimals, scientific, column widths | ● | ● | ● |
| Value labels / variable metadata editor | ● Variable View edits labels, measure, value labels and user-missing rules | ◐ | ● | ◐ | ● |
| Missing-value handling | ● blank cells and SPSS user-missing codes; analyses exclude them | ● | ● | ● | ● |
| Large-data grid | ● Data View paged; Spreadsheet windowed | ◐ | ● | ● | ◐ |
| Import from files | ● CSV, Excel, ODS, SPSS, Stata, SAS, R, Parquet | ● | ● | ● | ● |
| Export | ● CSV, SPSS, Stata, Excel, Parquet, XPT from the dataset | ● | ● | ● | ● |
| Graphs from a table | ● one-click Graph Builder hand-off with the table's dataset preselected | ● | ◐ | ● | ◐ |
| Publication table hand-off | ● Add tables to report, native Word/PowerPoint/HTML/LaTeX/PDF export | ● | ◐ | ◐ | ◐ |
| Project persistence of table definitions | ● definitions and analysis datasets are included in `.sdproj` | ● | ● | ● | ● |
| Accessibility | ● labelled grid, focus ring, invalid-cell aria state, keyboard move/resize, live regions | ◐ | ◐ | ◐ | ◐ |

### 3.1 Interpretation

- **Where the app is competitive:** typed layouts, live analyses, paste-in data,
  validation, publication hand-off, and large-data exploration. This is more
  Prism-like than the flat SPSS/jamovi/JASP editors.
- **Where Prism still leads:** formal nested-design analysis, richer per-cell
  styling and spreadsheet-style fill-series detection.
- **Where spreadsheet-first tools lead:** persisted formulas and the most
  polished series/fill/format interactions (Minitab, Excel/Univer).
- **Where SPSS still leads:** very-large-file Data Editor workflows; value-label
  and user-missing editing are now available here as well.

## 4. Remaining gaps, prioritised

1. **Formal nested inference.** The Nested layout now stores outer/inner/value
   observations and runs descriptive summaries by outer/inner level. A dedicated
   nested/mixed ANOVA entry point in the table picker is still to add; the
   Analyze page already has mixed-model support.
2. **Per-cell visual range.** Bold, italic, underline and alignment are stored
   per cell. Background colours, borders, fonts and number formats per cell are
   not.
3. **Live formulas.** Decision recorded: Univer evaluates formula cells and the
   result value is saved; **Compute New Variable** is the reproducible path.
   Persisting formulas and recalculating derived cells remains a future feature.
4. **More precise drag-fill patterns.** Drag-fill copies the first row/column;
   series detection (dates, arithmetic sequences) and fill-series options are
   not implemented.
5. **Analysis addition inside the table.** Suggested analyses can be configured
   and filtered; arbitrary catalogue tests are launched from Analyze rather than
   embedded in the table panel.

## 5. Regression checks

- Frontend unit tests: `frontend/src/lib/__tests__/dataTables.test.ts` covers the
  library, clipboard parsing/paste expansion, validation, summaries, grouped/XY
  replicates, formatting, cell styles, analysis parameters, definitions and TSV
  copy.
- `frontend/src/lib/__tests__/tableWorkspace.test.ts` covers legacy detection
  and rebuilding adopted datasets.
- `frontend/src/lib/__tests__/datasetSelect.test.ts` covers default-dataset
  selection.
- Engine tests: `tests_auto/test_typed_tables_store.py`,
  `test_typed_tables_types.py`, `test_variable_labels.py` and
  `test_datasets_presets.py` cover table persistence/project round-trip, all
  eight layouts, XY flattening, value labels, user-missing masking, the default
  flag and case-insensitive name deduplication.
- Playwright: `frontend/e2e/data-tables.spec.ts` covers active-dataset
  stability, cell contrast, block paste, validation, grouped replicate
  subcolumns, analysis configuration, XY replicates, nested layout and cell
  styling, plus the Parts-of-whole/Multiple-variables analyses. Run with
  `npm run test:e2e` after stopping the normal dev server.
- Final verification on 2026-11-26: 96 frontend unit tests, 30 targeted engine
  tests, 5 Playwright E2E tests, and a production `npm run build` all passed.
