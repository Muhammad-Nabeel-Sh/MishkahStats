# 2. Data entry and editing

Everything in Mishkah Stats starts from a dataset. You can bring one in from a
file, type it in by hand, or start from a bundled example. This article covers
all three, the three ways the Data page shows a dataset, and the tools for
cleaning and reshaping data.

The **Data** page is the first item in the navigation rail. Its header always
shows:

- the active dataset (press **Browse datasets ▾** to switch between the
  bundled **Example datasets** and **Your data**);
- **Import data** for CSV, Excel, OpenDocument, SPSS, Stata, SAS, R and
  Parquet files;
- **Dataset actions**: **Reset to original** (discard edits and return to the
  imported data) and **Delete** (removes the dataset after you type its name to
  confirm);
- a **Transforms** toggle that reveals the quick transform tools.

## Importing a file

Press **Import data** and choose a file. The formats you can import are:

| Format | Notes |
|---|---|
| CSV / text | Choose delimiter, decimal mark, thousands separator, encoding and missing-value codes before importing. |
| Excel `.xlsx` | Pick the sheet, and optionally a cell range such as `A1:F200` (first row = names). |
| OpenDocument `.ods` | Pick the sheet. |
| SPSS `.sav`, `.zsav`, `.por` | Brings variable labels, value labels, missing-value codes and multiple-response sets. |
| Stata `.dta` | Imports values, labels and types. |
| SAS `.sas7bdat`, `.xpt` | Imports data. |
| R `.rds` | Factor levels become value labels. |
| Parquet | Imports labelled columns. |

After you choose a file, the app shows an options panel when the format has
choices. Adjust them and press **Import**.

If an import could not keep something — for example an SPSS multiple-response
set it could not read safely — a note appears below the import area saying
what was skipped. Press **Dismiss** to clear it.

## Entering data by hand

Choose **Enter data by hand** on the start-up prompt (or create a new dataset
from the launch flow). You will see **Define your variables**:

1. Give the dataset a **Dataset name** (for example `My study`).
2. Press **+ Add variable** for each column and fill in:
   - **Name** — the column name used in formulas and code.
   - **Label (optional)** — the human-readable description.
   - **Type** — **Nominal**, **Ordinal**, **Discrete**, **Continuous**,
     **Binary**, **Date**, **Text** or **ID**. The type determines how the
     variable is treated in analyses and how its values are stored.
   - **Categories** — for nominal, ordinal and binary variables, list each code
     and its label (for example `0 = No`, `1 = Yes`). Binary starts with two
     categories; use **+ Add** for more.
3. Use **Remove variable** to delete one (the dialog always keeps at least
   one), or click a variable in the left list to switch between them.
4. Press **Create and open spreadsheet**. The new dataset opens in the
   **Spreadsheet** tab ready for typing.

A dataset typed in by hand behaves exactly like an imported one everywhere in
the app.

### Typing into the Spreadsheet

The **Spreadsheet** tab is an editable grid. Key behaviours:

- **Cell edits save automatically.** Each edit is coerced to the column's type.
  A value that does not fit the type is refused: its cell is highlighted and
  listed in an error panel below the grid.
- The **first row holds the variable names**. It cannot be removed or moved.
- **Insert, delete and move rows or columns** to reorganise the data. Structural
  edits reach the dataset at the same position.
- **Undo and redo** (**Ctrl+Z**, **Ctrl+Y**) cover cell edits and structural
  changes. The toolbar shows how many steps are available.
- **Ctrl+S** saves any pending changes immediately; **Sync structure** applies
  pending row and column changes.
- **Reload from dataset** discards local edits and reloads the grid.
- Large datasets load a window of rows at a time; press **Load more** to bring
  in the next window. Typing below the loaded rows is refused so unseen rows are
  never overwritten.
- **Export CSV** downloads the current dataset.
- **Maximize** switches to fullscreen; press **Esc** to leave it.
- The sun/moon button switches between the dark and light sheet look.
- **Formulas** are evaluated by the grid, and their result value is saved. For
  a derived column you can reproduce, use **Compute New Variable** instead
  (see the transforms section below).

## The three views of a dataset

The Data page shows the active dataset through three tabs.

### Data View (read-only)

A fast, paged viewer for inspecting data:

- **Paging**: choose rows per page (from 1,000 up to 50,000) and navigate with
  the first, previous, next controls. While a page loads, a status line shows
  progress.
- **Search all columns** filters matching rows live and shows the match count.
- **Columns** lets you show or hide individual columns; headers use variable
  labels. **Reset view** restores the default view, and **Copy** copies the
  visible grid to the clipboard.
- **Export** downloads the dataset in the chosen format: CSV, SPSS `.sav`,
  Stata `.dta`, Excel `.xlsx`, Parquet or SAS transport `.xpt`.
- **Summary** opens the **Column summary** dialog with per-variable type,
  measure, missingness, distinct count, min/max, mean, standard deviation and
  quartiles. Click column headers to sort.
- **Float data** opens a small floating, resizable viewer that stays open while
  you visit other pages.
- **Check data** runs the readiness scan (see below).
- **Edit in Spreadsheet** jumps to the editor.

The grid itself is marked **Read-only**; use the Spreadsheet tab to change
values.

### Spreadsheet

The editable grid described above.

### Variable View

**Variable View** edits the metadata of each variable:

| Column | What you can change |
|---|---|
| **Name** | Shows the column name. |
| **Storage** | Shows how values are stored in the database. |
| **Label** | The display label shown in dialogs and results. |
| **Type** | Nominal, ordinal, discrete, continuous, binary, date, text or ID. |
| **Value Labels** | Codes and labels written as `1 = male; 2 = female` (separate entries with `;` or new lines). |
| **Missing** | User-missing codes such as `-99, 999`, or numeric ranges such as `90:99`. These are masked in analyses but stay visible in the grid and exports. |

Press **Save changes** to apply your edits. To **Add variable**, enter a name
and storage type and confirm; the **Remove** button asks for a second click to
confirm. The **Multiple-response sets…** button opens the set editor described
below.

## Transform tools

Press **Show transform tools** under the header to reveal a card of quick
operations on the active dataset:

| Tool | What you provide |
|---|---|
| **Filter cases** | A SQL `WHERE` expression such as `species = 'setosa'`. Non-matching rows are removed. |
| **Compute variable** | A new variable name and a SQL expression such as `sepal_length / sepal_width`. The expression can use the built-in function library: row statistics that skip missing values (for example `list_avg([a, b, c])`), text, dates (`date_diff('day', d1, d2)`) and window functions across cases (`LAG(x) OVER ()`). |
| **Recode** | A column and a JSON mapping of old values to new values. |
| **Drop columns** | Comma-separated column names to remove. |
| **Sort** | A column and ascending/descending order. |
| **Missing values** | A column and an action: **Drop rows with missing**, **Fill with mean**, **Fill with median** or **Fill with constant** (plus the constant value). |
| **Merge with dataset** | Another dataset, the mode (**Append rows (union by name)** or **Inner join**), the join columns when joining, and an optional name for the new dataset. |

Transforms change the dataset. **Reset to original** restores the imported
data; **Delete** removes the dataset.

## Data preparation steps

For repeatable and more detailed data work, **Analyze** contains a **Data
Preparation** section of 29 steps (plus a read-only **Missing Values Report**).
These are full registry entries: each has a dialog, is logged in run history,
and can be scripted or used in a pipeline. Each run creates a checkpoint, and
**Undo last prep** rolls back (up to five checkpoints).

Commonly used steps include:

- **Select Cases**, **Weight Cases** (frequency weights) and **Split File** —
  session-wide settings that stay on until switched off, as in SPSS. Every
  result records which were active. You can also select cases directly from a
  brush selection in a graph: click **Use as Select Cases** in the banner on the
  Data page.
- **Compute New Variable**, **Recode Values**, **Bin / Group into Intervals**,
  **Z-Score Standardize**, **Rank Cases**, **Dummy-Code Indicator Variables**
  and **Aggregate (Group Summary)** for creating or transforming columns.
- **Restructure: Wide → Long** and **Long → Wide** for reshaping repeated
  measures, including several variable groups.
- **Draw a Sample (new dataset)** — simple, stratified, systematic and cluster
  samples written to a new dataset with `sample_prob`, `sample_weight`,
  `sample_population`, `sample_stratum` and `sample_cluster` columns.
- **Multiple Imputation (new dataset)** — writes several imputed copies of the
  data to a new dataset; analyses of it are pooled across the imputations.

Detailed walkthroughs for sampling, restructure and multiple-response sets are
in the [data guide](../guide/data.md).

## Multiple-response sets

When one question allows several answers, each answer is its own variable. A
**multiple-response set** groups those variables so the question can be
analysed as a whole.

1. Open **Variable View** and press **Multiple-response sets…**.
2. Press **New set**.
3. Give a **Set name** and optional **Label**.
4. Choose the **Type**:
   - **Dichotomy** — one yes/no variable per choice; enter the **Counted
     value** that means "chosen" (for example `1`).
   - **Category** — each variable holds one answer from the same list of
     categories.
5. Tick at least two **Variables** and choose **Save set**.

Afterwards, use **Multiple Response Frequencies** or **Multiple Response
Crosstabs** under **Analyze → Explore & Describe**. A rename of a variable
updates its sets automatically; deleting a variable removes it from the set,
and a set left with fewer than two variables is removed.

## Checking data quality

Before analysis, press **Check data** on the Data View toolbar. The **Analysis
readiness** dialog scans the dataset for:

- missing values,
- collinear or constant columns,
- very small groups,
- extreme skew,

and lists each issue with a message and, where useful, a hint for what to do.
When nothing is wrong it says **"No issues detected — this dataset looks
analysis-ready."**

Use **Summary** (the column summary dialog) for a full per-column overview of
types, missing percentages, distinct counts and summary statistics.

## Saving, exporting and deleting

- Your datasets live in the app's local data store and are included in
  `.mishkah` projects when an analysis uses them. To save a specific
  collection of work, use **Save project…** on the Output page.
- Export the active dataset from **Data View** using the format selector and
  **Export**, or as CSV from the Spreadsheet toolbar.
- **Reset to original** discards edits made since import (it asks for
  confirmation). **Delete** permanently removes the dataset; type its name to
  confirm.

## A short practice session

1. Choose **Enter data by hand** on the start-up prompt.
2. Name the dataset `Clinic`, then add four variables:
   - `id` — type **ID**
   - `group` — type **Binary**, categories `0 = Control`, `1 = Treatment`
   - `age` — type **Continuous**
   - `sbp` — type **Continuous**
3. Press **Create and open spreadsheet**, then type a few rows in the
   Spreadsheet. Notice that `age`
   rejects text values; the refused cell is highlighted below the grid.
4. Switch to **Variable View**, add a value label or a user-missing code (for
   example `-99`) to `sbp`, and press **Save changes**.
5. Return to **Data View**, press **Check data**, then take the dataset to
   **Analyze** to run your first test.

Next article (planned): **Running analyses**.
