# Where data lives and backup/restore

What is stored where, what to back up, and how to move safely. Full details: [Settings, shortcuts and your data — Where your data lives](../manual/24-settings-shortcuts-and-data.md#where-your-data-lives), [Troubleshooting and FAQ](../manual/15-troubleshooting-and-faq.md), [Projects and automation](../manual/08-projects-and-automation.md). Try [Save and Verify tutorial](../tutorials/reporting/save-verify-project.md).

## Locations

| Item | Default location / how saved |
|---|---|
| **Working data store** | `C:\Users\<you>\.mishkah-stats\` (Windows) or `~/.mishkah-stats/` (macOS/Linux). Legacy `~/.statistics-desktop` is used automatically when it has data and the new folder does not |
| **DuckDB store** | Inside data folder: `datasets.duckdb` (+ transaction log while app in use) — datasets, metadata, run history, related engine state |
| **Installed modules** | `~/.mishkah-stats/modules/` (folders with `module.json` + Python file); bundled modules live inside the app installation (`engine/modules/`) |
| **Custom data location (advanced)** | `MISHKAH_DATA_DIR` (or old `STATSDESKTOP_DATA_DIR`) env var, or engine `--data-dir` |
| **Projects (`.mishkah`)** | Anywhere you choose via **Output → Save project…** |
| **Autosave file** | Path you type in **Output → Project notes, autosave and reproducibility** then **Autosave here**; **Stop autosave** disables |
| **Exports** | Anywhere you choose: datasets (`*.csv`, `.xlsx`, `.sav`, `.dta`, `.xpt`, `.parquet`) and reports (`*.docx`, `.pptx`, `.html`, `.md`, `.tex`, table CSVs; PDF through the print dialog) |
| **Scripts** | Exported from Script editor (`*.py`; R scripts also download with a `.py` name); one saved local slot in browser/app storage via **Save/Load** |
| **Preferences** | Local to this installation/computer: number style, spreadsheet look, update switch, glossary favourites, saved script, Graph Builder/Data Tables state, calculator scenarios |
| **Data Tables workspace** | Tables autosave in your workspace; last selected table remembered; do not become active dataset until **Open in Data** |

**No account/cloud sync:** analyses/reports run locally; network used only for update checks/downloads. Modules and scripts run with app/user permissions (not sandboxed) — install/run only trusted code.

## What to back up (recommended approach)

| Goal | Method | Why |
|---|---|---|
| Preserve a complete analysis | **Output → Save project…** to `.mishkah`; keep in a backed-up folder | Holds results, report blocks, data tables, notes, datasets used and their settings; recipient can **Verify** |
| Keep work continuously saved | Set **Autosave file** path + **Autosave here** | Updates project file as you work; stops when app closes; Stop autosave when done |
| Share a self-contained report | **Report → Export** Word/PDF/HTML (+ `.mishkah` project) | Static report readable anywhere; project needed for reproducibility |
| Preserve a dataset with labels | Export SPSS `.sav` / Stata `.dta` / Parquet or save project | CSV/Excel lose labels/value labels |
| Keep code/reproducibility | **Copy code**, save scripts, **Copy reproducible R script** in Meta-Analysis, Run history **Code/Recipe** | Scripts + data + engine versions needed to reproduce |

## Restore / move to another computer

1. Copy the `.mishkah` project file (and any exported files you need) to the new computer (keep data governance rules in mind — projects contain data).
2. Open Mishkah Stats → **Output → Open project…** → choose the `.mishkah` file. If asked to replace current output, confirm only if that output is disposable.
3. Press **Verify: re-run every result**. The summary reads "N identical, N equal to 9 digits, N differ, N failed, N skipped". An unchanged project in the same app version should show 0 differ and 0 failed; some results may be skipped when they cannot be re-run. Investigate any that differ (version/data/seed/module changes) before trusting numbers.
4. If a module is needed, install the same module `.zip` on the new computer (**Modules → Install a module (.zip)**), then Verify again.
5. To move the **whole data folder** (all working datasets, history, modules): close the app first (DuckDB lock), copy the whole `.mishkah-stats` folder, and restore it while closed. **Never copy `datasets.duckdb` while the app is running** (engine refuses locked DB; copy could be inconsistent).
6. Re-set local preferences (template, number style, spreadsheet look) as needed; they are not carried by projects.

## Privacy, resets and safety

- **Local-only:** no datasets/results/projects uploaded; online only for updates/licence/source links. If a project or module is sensitive, protect the file accordingly.
- **Reset dataset:** Data → **Reset to original** (confirm) returns to imported state; **Analyze → Data Preparation → Undo last prep** undoes last prep step; **Delete** removes dataset after typing name.
- **Undo/redo:** Spreadsheet/Data Tables/Report support Ctrl+Z/Ctrl+Y; **Report → Clear** (confirm; Undo restores).
- **Filters vs settings:** **Filter Cases** physically changes working dataset; **Select/Weight/Split** are session settings persisted with dataset and recorded in provenance until cleared.
- **Run history:** Run history → **Code/Recipe** recovers reproducible commands; **Clear all** after confirmation.
- **Modules/scripts:** untrusted modules/scripts can access your files with your permissions; back up before experimenting; verify module source/author/license.

See [Data files/formats](data-file-formats.md), [Shortcut sheet](shortcuts-by-page.md), and [Desktop installation and updating](desktop-install-update.md).
