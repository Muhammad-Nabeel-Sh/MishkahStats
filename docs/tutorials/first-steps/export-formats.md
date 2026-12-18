# Exporting CSV, Excel, SPSS, Stata, SAS XPT and Parquet

> **Level:** Intro · **Time:** 5–10 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Data entry and editing — Saving, exporting and deleting](../../manual/02-data-entry.md) · [Data file formats](../../manual/24-settings-shortcuts-and-data.md)

## Goal

Export `iris` in the supported formats and confirm that each file can be re-imported with the expected structure.

## Steps

1. On **Data**, choose **Iris** (`iris`, 150 rows × 5 columns: `Sepal.Length`, `Sepal.Width`, `Petal.Length`, `Petal.Width`, `Species`).
2. In the **Data View** toolbar pick a format in the format selector (**CSV**, **Excel (.xlsx)**, **SPSS (.sav)**, **Stata (.dta)**, **SAS transport (.xpt)** or **Parquet**) and press **Export**. Repeat for each format and save each file under a distinct folder or name, because the suggested file name is always `iris` plus the extension.
3. After SPSS, Stata and SAS exports, read the status message: it lists any variable that was renamed.
4. Re-import one format (for example `iris.xlsx` or `iris.sav`) with **Import data**. For Excel, the options panel offers **Sheet** and **Cell range**.
5. Check **Summary**: row count and column names; compare the `Species` counts (setosa, versicolor, virginica, 50 each).
6. **Export CSV** is also on the Spreadsheet toolbar.

## What you should see

- Each export produces a file; re-import gives **150 rows × 5 columns** and 50 observations per species.
- CSV, Excel and Parquet keep the names `Sepal.Length`, `Sepal.Width`, `Petal.Length`, `Petal.Width`. SPSS and Stata do not allow dots in names, so they are renamed `Sepal_Length` and so on, and SAS transport (names of at most 8 characters) gives `Sepal_Le`, `Sepal_Wi`, `Petal_Le`, `Petal_Wi`. The export message lists the renames.
- Numeric columns stay numeric and `Species` stays text.
- The Excel file has a `Data` sheet and a `Variables` sheet (labels, measure, value labels); re-importing Excel or CSV does not restore labels. SPSS, Stata, SAS and Parquet re-import keep variable labels. SAS transport drops value labels (the export says so).
- Exporting does **not** change the open dataset. Select Cases, Weight Cases and Split File are settings for analyses, not changes to the rows, so they do not change what is exported.

## Common pitfalls

- Forgetting that selected or weighted cases are analysis settings: to export only a subset, apply **Filter Cases** first (and keep a copy of the original, or use **Undo last prep**).
- Old `.xls` workbooks cannot be imported; save them as `.xlsx` first.
- Re-importing a file with the same name as an existing dataset: the new dataset gets a numbered name (for example `iris_2`); delete practice copies with **Delete** when you are done.

## Next steps

- [Importing SPSS, Stata and SAS files and checking labels](import-spss-stata-sas.md)
- [Building Table 1 from the Report page](../reporting/table1-report.md)
