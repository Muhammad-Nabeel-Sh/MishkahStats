# Launch prompt: design

Date: 2026-12-08. Part of 0.9.0-beta.3 (the first public release).

## Why

New users open Mishkah Stats and land on a full Data page with a dataset already
loaded, and nothing tells them how to start their own work. The launch prompt asks
one question at start-up: how do you want to start? It offers the three ways in:
a built-in dataset, importing a file, or typing data in by hand after saying what
the variables are. Typing data in by hand is new: today there is no way to create
an empty dataset at all.

## Goals

- At every start-up, once the engine is ready, a prompt opens over the Data page
  asking "How would you like to start?" with three equal choices.
- A new user can go from a fresh install to typing their own data into the
  spreadsheet without leaving that flow.
- A dataset made by hand behaves exactly like an imported one everywhere else
  (Variable View, analyses, export, undo, the operation log).

## Non-goals

- No "don't show again" setting yet. The user chose "every launch for now"; an
  off switch can come later.
- No first-run tour, no tutorial text beyond one-line hints.
- No new variable-role system. ID and Text are distinguished only when created.
- No changes to the existing dataset picker, import, or sheet chooser beyond what
  is needed to open them from the prompt.

## Anti-goals (a failure even if it works)

- Getting in the way of returning users: closing the prompt must be one key (Esc)
  and must leave them exactly where they were.
- A hand-made dataset that is second-class: missing from the dataset list, losing
  its labels, or failing in analyses that work on imported data.
- Losing what the user typed in the variables form by pressing Back.

## Approaches considered

1. **Engine endpoint that creates an empty dataset from a variable list, plus two
   new frontend components (chosen).** The engine already has one path for storing
   a dataset with its variable details (`register_dataframe` /
   `_sync_var_metadata` in `engine/datasets.py`); a new endpoint builds an empty
   table with the right column types and reuses it. The only sensible way: only
   the engine can create a dataset.
2. Frontend only, by "importing" a generated CSV. Rejected: loses types (dates,
   integer codes), cannot carry value labels or measures cleanly, and leaves an
   import entry in the log that the user never did.
3. Reusing the spreadsheet's add-column on an existing dataset. Rejected: there is
   no empty dataset to add columns to, and it would edit the user's current data.

## What the user decided

### The launch prompt (mockup layout A, "Three equal choices")

- A modal over the Data page, about 560 px wide, title "How would you like to
  start?", subtitle "You can switch data at any time from the Data page."
- Three cards side by side, each with an icon, a bold title and one line:
  - **Use a built-in dataset**: "66 ready-made datasets for learning and trying
    out tests" (the count comes from the engine's dataset list, not hard-coded).
    Opens the existing dataset picker (`openDatasetPicker()` in
    `frontend/src/lib/stores.ts`). Picking a dataset loads it and closes both.
  - **Import your data**: "CSV, Excel, SPSS, Stata, SAS, R or Parquet". Opens the
    file chooser straight away, using the Data page's existing import (the
    `type="file"` input in `DataPage.svelte`), including its multi-sheet chooser.
  - **Enter data by hand**: "Define your variables, then type values into the
    spreadsheet". Opens "Define your variables".
- Footer: "Last time: ‹dataset name›" on the left, "Press Esc to keep it" on the
  right. When there is no remembered dataset, the footer is omitted.
- ✕ or Esc closes the prompt and keeps the current dataset.
- Shown every launch, after the splash screen has gone and the engine answered.
  Not shown if the engine failed to start (the existing error screen wins).

### Define your variables (mockup layout B, "One variable at a time")

- A modal about 680 px wide, title "Define your variables", subtitle "Add each
  thing you measured. You can change any of this later in Variable View."
- **Dataset name** field at the top.
- Left: the list of variables, each showing its name and type, plus
  "+ Add variable". Right: a form for the selected variable:
  - **Name**
  - **Label (optional)**
  - **Type**, eight buttons in two rows: Nominal, Ordinal, Discrete, Continuous,
    Binary, Date, Text, ID. One line under them explains the selected type.
  - **Categories** (Nominal, Ordinal, Binary only): chips "code = label" with
    "+ Add". For Ordinal the order of the chips is the order of the categories.
- Footer: the variable count, then **Back** and **Create and open spreadsheet**.

### Types and how they are stored

| Type | Column type | Measure | Categories |
|---|---|---|---|
| Nominal | BIGINT codes | nominal | value labels, at least 2 |
| Ordinal | BIGINT codes | ordinal | value labels in order, at least 2 |
| Discrete | BIGINT | scale | none |
| Continuous | DOUBLE | scale | none |
| Binary | BIGINT codes | nominal | exactly 2, start as 0 = No, 1 = Yes, renamable |
| Date | DATE | (engine default for DATE) | none |
| Text | VARCHAR | nominal | none |
| ID | VARCHAR | nominal | none |

## Calls made by Claude (correct any of these)

- Binary always has exactly two categories; the user can rename them but not add
  a third.
- ID is stored as text, so it is never offered as a number to average.
- Checks before Create, shown next to the field: names unique and valid as column
  names; at least one variable; Nominal and Ordinal have at least two categories;
  category codes unique within a variable; a dataset name is required and gets a
  free name if taken (the engine's existing de-duplication).
- The new dataset is stored with **no rows**. The spreadsheet shows blank rows to
  type into (about 20, as spare rows in the view), and a row is stored only once
  something is typed in it, using the spreadsheet's existing row growth
  (`insert_rows` in `SpreadsheetView.svelte`). So a new dataset never reports 20
  cases of missing data. If the grid cannot show spare rows for an empty table,
  the view adds them; the engine still stores none.
- After Create: the new dataset becomes the active dataset, the Data page switches
  to its Spreadsheet view, and both modals close.
- Back returns to the launch prompt and keeps the form's contents for this session.
- The creation is logged as its own operation, op `create`, syntax
  `* Created dataset ‹name› by hand (‹k› variables)`.
- The empty dataset is snapshotted as its "original", like other datasets, so
  Reset and Undo work as usual. Because Reset would then clear everything typed,
  Reset asks for confirmation first on a hand-made dataset if it does not already
  confirm.
- Type is a creation-time choice only. After Create, Variable View shows the stored
  column type and measure; ID and Text look the same there, and Binary looks like
  Nominal. ID is still never averaged, because it is stored as text.
- Category codes are whole numbers; the form rejects anything else.

## Start-up behaviour (from the code)

- The "Last time" footer names the dataset in `activeDatasetId`
  (`frontend/src/lib/stores.ts`, remembered in localStorage), checked against the
  engine's dataset list. If that id is missing or deleted, it names the dataset
  the Data page falls back to, which is what Esc leaves on screen.
- The built-in datasets are always registered, so the list is never empty, even
  on a fresh install.
- The prompt always opens over the Data page; the app starts on it.
- Cancelling the file chooser or the multi-sheet chooser, or closing the dataset
  picker without choosing, returns to the launch prompt (the user has not chosen
  yet). Choosing a dataset, finishing an import or creating a dataset closes
  everything.
- The update notice (a small non-modal card, bottom right) may appear while the
  prompt is open; it stays visible and usable above the prompt's backdrop. The
  About screen only opens from the logo, which the prompt covers.
- If the engine failed to start, the existing error screen shows and the prompt
  does not.

## Left to the builder

- The endpoint's exact path and request shape (one call with the dataset name and
  the variable list).
- How the prompt asks the Data page to open its file chooser (a store or event,
  following the existing `datasetPickerOpen` pattern).
- Icons, exact spacing, focus order and keyboard handling, following the existing
  modals (`frontend/src/lib/focus-trap.ts`, `SplashScreen.svelte` About mode).
- Tests: engine tests for the endpoint (types, measures, value labels, zero rows,
  the original snapshot, the `create` log entry, name clashes, bad input) and component tests for both modals (vitest +
  @testing-library/svelte, already set up).
