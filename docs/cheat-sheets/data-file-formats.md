# Data file formats and import/export

Supported formats, key options and gotchas. Details: [Data entry and editing](../manual/02-data-entry.md), [Preparing and cleaning data](../manual/10-preparing-and-cleaning-data.md), [Settings, shortcuts and your data](../manual/24-settings-shortcuts-and-data.md). Try [Import CSV tutorial](../tutorials/first-steps/import-csv.md), [Labels tutorial](../tutorials/first-steps/import-spss-stata-sas.md), [Export formats](../tutorials/first-steps/export-formats.md).

## Import formats

| Format | Extensions | Options / behavior | What survives |
|---|---|---|---|
| **CSV / text** | `.csv`, `.txt`, `.tsv` | Choose **Delimiter** (comma, semicolon, tab, etc.), **Decimal mark** (`.` or `,`), **Thousands separator**, **Encoding** (UTF-8 etc.), **Missing value codes** (comma-separated, e.g. `-99, NA`); the first row is read as the variable names | Values, variable names; metadata limited to what you set in Variable View |
| **Excel** | `.xlsx`, `.xlsm` | Pick sheet; optional cell range e.g. `A1:F200`; first row = variable names | Values, column names, types; labels limited |
| **OpenDocument** | `.ods` | Pick the sheet (a cell range is for Excel files only) | Values/types |
| **SPSS** | `.sav`, `.zsav`, `.por` | Imports data, variable labels, value labels, user-missing codes and multiple-response sets (if readable; note shown if a set/label couldn't load) | Labels, value labels, missing definitions, multiple-response sets |
| **Stata** | `.dta` | Imports values, labels and storage types | Variable/value labels, types |
| **SAS** | `.sas7bdat`, `.xpt` | Imports data; `.xpt` is v5 transport (fixed name/string limits) | Types/values; limited labels (esp. `.xpt`) |
| **R** | `.rds` | Factor levels become value labels | Values, labels from factors; R-specific attributes may not carry |
| **Parquet** | `.parquet` | Imports labelled columns | Column types, and labels stored in metadata where supported |

**Import tips:** always inspect the **Import options** panel and the post-import note below the toolbar; preview the grid in Spreadsheet/Data View; check Summary for missing counts/types. If numbers import as text because of decimal commas/units, fix import options or use **Change Variable Type** after cleaning. Rows with codes like `-99`/`NA` should be listed as missing codes at import (or marked in **Variable View → Missing**) so they are excluded from analyses while staying visible.

## Export formats (Data View → Export / Spreadsheet)

| Export | Suitable for | Metadata note |
|---|---|---|
| **CSV** | Universal exchange, R/Python, sharing | Data/column names only (labels not embedded in plain CSV) |
| **Excel `.xlsx`** | Co-author editing, supplementary files | Data sheet plus a **Variables** sheet listing labels, measurement levels and value labels (not read back on import) |
| **SPSS `.sav`** | SPSS users, archive with labels/missing | Preserves variable/value labels and missing definitions |
| **Stata `.dta`** | Stata users | Preserves labels/types |
| **SAS transport `.xpt`** | SAS/regulatory exchange | SAS v5 transport: fixed/truncated names & strings; limited metadata |
| **Parquet** | Fast typed archive/big data | Preserves column types and supported labels |
| **Copy table** (Data Tables) | Paste into Word/Excel/text | Tab-separated formatted text with cell formatting applied |
| **Report exports** | Not dataset formats: Word/PDF/PPTX/HTML/MD/LaTeX/CSV tables | See [Report export matrix](report-export-matrix.md) |

**Important:** Select Cases, Weight Cases and Split File are analysis settings, not physical row changes; export the active dataset reflects the working data (not analysis settings). To export only a subset, apply **Filter Cases**/prepare a derived dataset first. **Reset to original** restores the imported state (asks confirmation); **Undo last prep** undoes the last prep step. **Save project** (`.mishkah`) preserves datasets + labels/settings/results for reproducibility.

## Quick troubleshooting

| Symptom | Cause / fix |
|---|---|
| All columns collapsed into one text column | Wrong delimiter; re-import with correct delimiter/semicolon |
| Decimals become text | Wrong decimal mark (comma vs dot); set Decimal mark `,` and delimiter `;` for decimal-comma files |
| Garbled accented text | Wrong encoding; choose UTF-8 or source encoding (e.g. Windows-1252) |
| Extreme outliers like −99 / 999 | Missing codes not listed at import/marked in Variable View → Missing |
| Labels missing after re-import | Plain CSV/Excel doesn't carry labels; use SPSS/Stata/Parquet or set Variable View labels |
| Long variable names truncated | SAS `.xpt` v5 limits; use another format or shorten names |
| Column numeric but categorical codes (1/2/3) | Type is number but measurement should be nominal/ordinal; set Type/Measure in Variable View and use value labels |

See also [Variable View tutorial](../tutorials/first-steps/variable-view-labels.md), [Fix column type](../tutorials/first-steps/fix-column-type.md), and [Where data lives / backup](data-folder-backup-restore.md).
