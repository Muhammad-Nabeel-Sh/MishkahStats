# 12. Data Tables: typed tables

**Data Tables** (second item in the **Workflow** group) is a Prism-style
typed grid. Instead of importing a dataset first, you choose the table layout
that matches your experiment, type or paste the values in, and the app
suggests the analyses that suit that layout. Those analyses **rerun
automatically as you type**.

Tables are saved in your workspace independently of the active dataset on the
**Data** page; choosing or editing a table here never changes the dataset
selected there. To work with a table's dataset in the rest of the app, use
**Open in Data** (or **Open in Analyze** / **Graph Builder**).

## The Data Tables page

The toolbar starts with the table controls:

- **Table** — pick one of your saved tables;
- **New** — start a new table of the current type; **Duplicate** — copy the
  current table; **Delete** — remove it (the button changes to **Confirm delete**);
- **Name** — gives the table its display name (shown in the picker and the
  saved list);
- **Replicates** — shown for the **XY** and **Grouped** layouts: the number
  of replicate subcolumns per group (1 to 10). Reducing replicates discards extra subcolumns after a confirmation.

Below, the **type** row switches the layout:

| Layout | What it is for | Columns you fill |
|---|---|---|
| **Column** | One column per group, one value per cell | Group names in the header, values below |
| **XY** | X in the first column, Y values in the others | X, then Y columns (with replicate subcolumns) |
| **Grouped** | Two factors: rows and columns, replicates inside each cell | Row factor, column groups; enter replicates in a cell separated by commas or semicolons (use semicolons when decimal commas are used) |
| **Contingency** | Row labels, column labels and whole-number counts | Row label column, group columns and counts |
| **Survival** | One row per subject: time, event status and group | Time, Event (1 = event, 0 = censored), Group |
| **Parts of whole** | One row per category and its count | Category, Count |
| **Multiple variables** | One row per variable, one column per subject | Variable, Subject columns (rows are correlated) |
| **Nested** | Outer factor, inner factor and one value per observation | Outer factor, Inner factor, Value |

The hint line under the type buttons explains the active layout in one
sentence. Changing the table type replaces the current values with a fresh
template after confirmation.

The **Recompute as I type** checkbox controls whether the analyses below the
table rerun after each edit. Leave it on for instant feedback; switch it off
while entering a large block of data, then press **Analyze now** when done.
**Undo** and **Redo** (**Ctrl+Z**, **Ctrl+Y**) cover the table edits.

## Entering data

- Click a cell and type; press **Enter** or the arrow keys to move. Click and
  drag (or Shift+arrow) to select a block of cells; **Ctrl+C**, **Ctrl+X** and
  **Ctrl+V** copy, cut and paste blocks. You can paste blocks copied from
  Excel, Google Sheets or Prism.
- **Ctrl+D** copies the selected cell(s) down; **Ctrl+R** copies to the right.
- A small **fill handle** appears at the lower-right corner of a selection.
  Drag it down or right to continue a series:
  - two or more numbers with a fixed step extend the sequence (`1, 3` gives
    `5, 7`);
  - dates (`2026-01-15`) continue by day or month according to the selected
    cells;
  - text ending in a whole number continues too (`Day 1` → `Day 2`); leading
    zeros keep their width;
  - a single plain number is copied; hold **Ctrl** while dragging to swap
    behaviour (a single number counts up instead of copying). The app never
    guesses a step: irregular selections (`1, 2, 4`), mixed text/number
    selections or selections with blanks are copied in a cycle.
- Use **+ Add row** at the bottom of the grid (and **+ Add column** where the
  layout offers it) to add cases; the row number and × buttons remove rows,
  and column headers have a × to remove a column where the layout allows it.
- **Clear values** empties all data cells; **Reset template** restores the
  example values of the current layout.

When a value does not fit the layout (for example a non-numeric value in a
numeric column of Column layout, or a decimal where Contingency expects whole
counts), the cell is marked invalid with a tooltip explaining the problem. The
line below the toolbar shows either **No cell issues** or the number of
issues, plus a summary such as row/column counts. Fix the marked cells and
the analyses update.

### Formatting cells

Select cells and use the formatting controls in the toolbar:

- **B**, *I*, **U** toggle bold, italic and underline;
- the alignment list sets **Left**, **Centre** or **Right**;
- each column header has a **format** drop-down: **Auto**, **0**, **0.0**,
  **0.00**, **0.000**, **Scientific** or **Percent**. The format controls
  display and **Copy table** output.

Formatting is saved with the table.

### Replicate summary

For **Grouped** tables, a **Replicate summary** card shows each cell's
mean ± SD, n and SEM, so you can see the data behind the grouped analyses
before you run them.

## Table-specific analyses

Once the table has enough values, an **Analyses for this table** section
appears under the grid. The table type determines which analyses are
suggested. In the card's **analysis picker** you can:

- tick or untick **each suggested analysis** to include or exclude it;
- press **Configure** on one to open its dialog with the suggested settings;
  change options and press **Save and rerun** (or **Reset to suggested** to
  go back to the defaults; **Cancel** closes the dialog);
- press **Add analysis** to add **any** analysis from the catalogue that can
  run on a table.

Each selected analysis gets its own result card, with:

- the **Updating…** or **Out of date** note while a newer table value is
  waiting for the analysis to rerun;
- **Add tables to report** to send its tables to the **Report** page;
- for an added analysis, **Edit** to reopen its dialog with your choices and
  **Remove** to delete the card.

If a column or group that an analysis uses is no longer in the table (for
example you renamed a column), its card shows an error naming what is missing
with a **Configure** / **Edit** button; the other analyses keep running. Fix
the selection and save.

### Adding an analysis to a table

1. Press **Add analysis**. (It is disabled until the table has enough data
   and has been saved to its dataset — press **Analyze now** first if the
   tooltip says the table is not saved yet.)
2. In the **Add analysis to this table** dialog, search the list and choose
   an analysis. The list is grouped like the catalogue and excludes steps
   that change the dataset; analyses that save columns back to the dataset
   (residuals, fitted values) are not offered either.
3. Fill in the analysis dialog. The table's columns are offered as variables.
   Press **Add to table**.
4. The new card runs on the table and reruns whenever values change, just
   like the suggested analyses. Use **Edit** and **Remove** on its card to
   change it.

**Open in Analyze** opens the table's dataset on the Analyze page for
one-off catalog analyses; **Open in Data** makes it the active dataset on the
Data page; **Graph Builder** opens it for charting. **Copy table** puts a
tab-separated copy of the visible table on the clipboard, and **Export CSV**
downloads the table's dataset as CSV.

## Saving and workspace

Tables are saved automatically in your workspace (the app keeps the library
between visits and remembers the last selected table). A warning banner
appears if the table library cannot be read or if a save fails (for example
when storage is full); the table remains in memory for the session. The
**Open in Data** action creates or uses the table's engine dataset, so the
rest of the app can analyse it; tables themselves do not become the active
dataset unless you press that button.

If earlier versions of the app left behind generated data-table datasets,
a banner reports how many were found and offers **Import as table**,
**Delete old datasets** (after confirmation) or **Dismiss**.

## Examples

**Compare three treatments (Column layout)**
1. Press **New**; choose **Column**; name the table (for example
   `Recovery time`).
2. Replace the header names with `Drug A`, `Drug B`, `Placebo` and enter
   the values under each column.
3. With **Recompute as I type** on, the suggested analyses appear below;
   open the one-way ANOVA card (or its non-parametric alternative) and read
   the result. Change a value to see it update.
4. Press **Add tables to report** for the result, or **Graph Builder** to
   chart the three groups.

**Grouped two-way layout**
1. Choose **Grouped**; enter the row factor levels (`Young`, `Old`) and the
   column factor levels (`Male`, `Female`).
2. Enter replicates in each cell separated by commas: `5.1, 4.8` (or
   `5,1; 4,8` when the decimal mark is a comma).
3. Check the **Replicate summary** card, then run the suggested two-way
   analysis. (A nested ANOVA is suggested in the separate **Nested** layout,
   once an outer level has two inner levels and an inner level has two
   values.)

**A survival table**
1. Choose **Survival**; fill **Time**, **Event** (1 event, 0 censored) and
   **Group** per subject.
2. The suggested survival analyses (Kaplan–Meier, log-rank and related) run
   on the table; add them to the report or open the table in Analyze for a
   Cox model.

## Limits worth knowing

- A table's suggested analyses and added analyses read the table's dataset;
  they never modify it. Add analysis excludes data-preparation steps and
  save-back options for that reason.
- **Add analysis** is unavailable until the table has enough values and has
  been saved by **Analyze now** (or automatic saving); wait for the current
  save if it says "Saving the table…".
- Re-run behaviour is sequential: a run already started is not cancelled
  when the table changes again; its result is discarded if a newer run
  arrives.
- Changing the table type discards the current layout; duplicate the table
  first if you want to keep the original.
- For relationships between rows and columns in a data table, and further
  layout examples, see the [data guide](../guide/data.md).

Next article: [13. Interpreting statistics](13-interpreting-statistics.md).
