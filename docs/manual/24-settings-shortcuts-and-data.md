# 24. Settings, shortcuts and your data

This article collects the preferences that persist, the keyboard shortcuts
that speed up work, accessibility features and where your files live on disk.

## The About screen

Click the **Mishkah Stats** logo at the top of the navigation rail to open
**About**. It shows:

- **Version**;
- **Revision** (a short commit id, when available);
- **R** version (from the bundled runtime);
- **Python** version;
- **Licence** — AGPL-3.0 (link to the licence);
- **Links** — **Source code** and **How to cite (CITATION.cff)**;
- developer credit;
- **Check for updates** button and the **Check for updates when the app
  starts** switch;
- the privacy note: *"Mishkah Stats only goes online to check for and download
  updates. Your data never leaves this computer."*

Press **Esc** or click outside the About dialog to close it.

## Settings and preferences

| Preference | Where to set it | Persistence |
|---|---|---|
| **Number style** (APA 7, AMA (JAMA), NEJM, Exact) | Number style selector on the **Output** page project bar and in the **Report** toolbar | Remembered on this computer; applies to all results |
| **Spreadsheet look** (dark / Cool Light) | Sun/moon button in the **Spreadsheet** toolbar | Remembered on this computer |
| **Script saved locally** | **Script editor → Save** / **Load** | One saved script slot in local storage; use **Export** for multiple files |
| **Glossary favourites and recently viewed** | Star/favourites and term views in **Glossary** | Remembered locally |
| **Update checks at start** | **About** switch **Check for updates when the app starts** | Remembered locally; affects only automatic checks |
| **Publication figure settings** | Size, dpi, text size, typeface and title in the **Publication figure** dialog | Remembered for the next figure |
| **Report template, page setup and contents** | **Report** toolbar and canvas | Report auto-saved with the app; included in saved projects |
| **Data View page size, hidden columns, grouping/sort** | Controls in **Data View** | Remembered per dataset |
| **Data Tables** | Selected table, values, formats, and analyses | Tables autosave in your workspace; last selected table is remembered |
| **Graph Builder** | Dataset, chart, roles and options | Restored when you return to the page |
| **Floating data window** | Drag/resize the **Float data** window | Position and size remembered |
| **Saved calculator scenarios** | **Power & Sample Size → Save scenario** | Stored in the calculator on this computer |
| **Select Cases / Weight Cases / Split File** | **Analyze → Data Preparation** (or selected from a graph) | Kept with the dataset and applied to results until changed |
| **Autosave file** | **Output → Project notes, autosave and reproducibility** | Active once set; **Stop autosave** turns it off |

There is no account and no cloud sync. If you reinstall or move to another
computer, carry over your **`.mishkah` projects** and your data files;
preferences such as number style are local to the installation.

## Keyboard shortcuts

These are the shortcuts wired into the app. Standard field editing
(arrows, Home/End, Shift+arrows to select text, Ctrl+C/V/X in text inputs)
works as usual.

### General

| Key | Action |
|---|---|
| **Tab** / **Shift+Tab** | Move focus between controls; the first Tab stop in the app is **Skip to main content** |
| **Enter** / **Space** | Activate the focused button/link; in tables and lists it selects the focused item |
| **Esc** | Close the current dialog, menu, pop-up or expanded figure; cancel a confirmation; in the Glossary clear and blur the search box |
| **Ctrl+Z** / **Ctrl+Y** (or **Ctrl+Shift+Z**) | Undo / redo where the page keeps history (Spreadsheet, Data Tables, Report) |

On macOS use **⌘ (Cmd)** in place of Ctrl in the shortcuts below where the
page is a web-style editor (Ctrl+Enter in the script editor also follows
**Mod-Enter**).

### Script editor

| Key | Action |
|---|---|
| **Ctrl+Enter** | Run the script |

### Data → Spreadsheet

| Key | Action |
|---|---|
| **Ctrl+S** | Save (sync) pending edits now |
| **Ctrl+Z** | Undo |
| **Ctrl+Y** or **Ctrl+Shift+Z** | Redo |
| **Esc** | Exit fullscreen |

### Data Tables grid

| Key | Action |
|---|---|
| **Enter** / **Shift+Enter** | Move down (adds a row at the grid's end) / move up |
| **Arrow keys** | Move between cells; with **Shift** extend the selection. **←** / **→** move to the next cell only while the whole cell text is selected; otherwise they move the text cursor |
| **Ctrl+C** / **Ctrl+X** / **Ctrl+V** | Copy, cut and paste cell/block selection; **Ctrl+V** pastes tabular text from the clipboard |
| **Ctrl+D** / **Ctrl+R** | Fill the selected cell(s) down / right |
| **Ctrl+Z** / **Ctrl+Y** (or **Ctrl+Shift+Z**) | Undo / redo table edits |
| Drag the fill handle | Extend a series; hold **Ctrl** while dragging to toggle series/copy behaviour (see [Data Tables](12-data-tables.md)) |
| **←** / **→** with the column resize grip focused | Resize a column |

### Report canvas

| Key | Action |
|---|---|
| **Ctrl+Z** / **Ctrl+Y** or **Ctrl+Shift+Z** | Undo / redo report edits (outside text fields) |
| **Alt+↑** / **Alt+↓** | Move the focused block up / down |
| **Esc** | Close the Page setup/Export menu or leave editing |

### Glossary

| Key | Action |
|---|---|
| **/** | Focus the glossary search box |
| **↑** / **↓** | Move through matching terms while the search has results |
| **Esc** | Clear the search and leave it |

### Figures and Output

| Key | Action |
|---|---|
| **Esc** | Close the figure export menu, leave the expanded figure, close the Publication figure dialog or cancel a pending **Remove** confirmation |

Dialogs trap focus while open, so Tab stays within the dialog until you close
it; Esc is the standard way to cancel.

## Accessibility

Built-in accessibility features:

- **Skip to main content** link for keyboard and screen-reader users;
- semantic landmarks and navigation (`<nav>`, `<main>`), headings per page and
  ARIA labels on icon-only buttons;
- keyboard-operable menus, dialogs, tabs and data grids, with focus trapping
  in modal dialogs and a visible focus ring;
- figures include accessible labels and a screen-reader text table of the
  plotted data where the chart provides it;
- result and dialog messages use live regions/roles so they can be announced;
- contrast is checked in the test suite for the app's colour scheme.

Limitations to be aware of: the interface is **English only**, and a full
screen-reader pass and audit of every dialog are still on the roadmap. If you
rely on a screen reader and find a control that does not announce correctly,
report it with the control and page name.

## Where your data lives

By default the engine stores its data in a **`.mishkah-stats`** folder in your
user profile:

```text
C:\Users\<you>\.mishkah-stats\      (Windows)
~/.mishkah-stats/                  (macOS / Linux)
```

If you used the earlier **Statistics Desktop** version, its
`~/.statistics-desktop` folder is used when it contains data and the new
folder does not, so old datasets stay available.

Inside the data folder:

- the DuckDB store (`datasets.duckdb`, plus a transaction log while in use)
  holds datasets, dataset metadata, run history and related state;
- the `modules` folder holds installed analysis modules (folders with a
  `module.json` and a Python file).

The location can be overridden for advanced setups with the `MISHKAH_DATA_DIR`
environment variable (the older `STATSDESKTOP_DATA_DIR` is also read) or the
engine's `--data-dir` option. Projects (`.mishkah`) and exported files are
saved wherever you choose them.

### What is in which file

| File / folder | Contents |
|---|---|
| `~/.mishkah-stats/` | Working datasets, run history, installed modules, app-level engine state |
| `project.mishkah` | Saved work: results, data tables, reports, notes, and the datasets they use with their settings |
| `*.csv`, `*.sav`, `*.dta`, `*.xlsx`, `*.parquet`, `*.xpt` | Exported datasets in the chosen format |
| `*.docx`, `*.pptx`, `*.html`, `*.md`, `*.tex`, and CSV files of the tables | Exported reports (PDF is made from the print dialog) |
| `*.py` | Scripts exported from the Script editor (even R scripts download with a `.py` name; rename to `.R` if you need to) |
| `module.zip` | Analysis module package you install on the **Modules** page |

Preferences (number style, spreadsheet look, update switch, glossary
favourites, saved script, chart builder settings and table selection) are
stored locally by the app on this computer.

## Backups and moving to another computer

**Recommended: projects.**

1. On **Output**, press **Save project…**. Choose the datasets the project
   should include; the `.mishkah` file holds results, tables, report, notes
   and those datasets.
2. Keep the file in a location you back up. Optionally set an **Autosave
   file** path on the Output page and press **Autosave here**.
3. To move: copy the `.mishkah` file to the other computer and open it with
   **Open project…**. Press **Verify: re-run every result** to confirm the
   saved numbers reproduce there. It may ask to replace the current output if
   one is open.

Projects contain your data — handle them according to your data governance
rules.

**Whole data folder (advanced).** If you want to copy all datasets, history
and modules, close Mishkah Stats first (so DuckDB is not in use), copy the
whole `.mishkah-stats` folder (and restore it when the app is closed). Do not
copy `datasets.duckdb` while the app is running; the engine refuses to open
a database locked by another process.

**Exports.** For individual datasets, export CSV, Excel (`.xlsx`), Parquet, `.sav`,
`.dta` or `.xpt` from **Data View** (choose the format, then **Export**), and
export the report from **Report → Export ▾** or the Output log with
**Export HTML**.

## Privacy and network use

- **Your data stays local.** Analyses, figures and reports are computed by
  the local engine, and no dataset, result or project is uploaded.
- **Network use is limited to updates**: checking for and downloading app
  updates. Links to the licence/source/citation or "What's new" open in your
  browser when you click them.
- **Modules** run with the app's permissions. Install only modules from
  sources you trust (see [Reference pages](07-reference-pages.md#modules)).
- **Scripts** run with your user permissions in a child process. Only run
  code you trust.

## Resetting and defaults

- To return a modified dataset to its imported state: **Data → Reset to
  original** (asks for confirmation).
- To undo the last preparation step without resetting everything: **Analyze →
  Data Preparation → Undo last prep**.
- To remove a dataset: **Data → Delete** (type its name to confirm).
- To clear a Data Table's values: **Clear values**; to restore the layout
  template: **Reset template**; to remove the table: **Delete**.
- To clear the report: **Report → Clear** (confirm; **Undo** restores it).
- To clear run history: **Run history → Clear all**.
- To stop updating a schedule: **Scheduler**; disable the **Enabled** checkbox
  and save, or delete the schedule.
- To remove an analysis module: **Modules → Remove**.
- For an update-checking pause: switch off **Check for updates when the app
  starts** on the About screen.

## Still stuck?

See [Troubleshooting and FAQ](15-troubleshooting-and-faq.md) and the
[developer guide](../DEVELOPER.md) for source/development details. For a
possible wrong result, follow [CONTRIBUTING.md](../../CONTRIBUTING.md) and
include the provenance line, analysis code and a small dataset.

Next article: [25. Extending with modules](25-extending-with-modules.md).
