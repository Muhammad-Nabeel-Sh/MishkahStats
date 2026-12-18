# Importing SPSS, Stata and SAS files and checking labels

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `ucb_admissions` ·
> **Manual links:** [Data entry and editing](../../manual/02-data-entry.md) · [Coming from SPSS, Stata, R or SAS](../../manual/23-migrating-from-spss-stata-sas-r.md)

## Goal

Round-trip a labelled dataset through SPSS, Stata and SAS formats and confirm that labels and types survive — or note what the format cannot store.

## Steps

1. Open **Data** and choose **UC Berkeley admissions 1973 (counts)** (`ucb_admissions`, 24 rows: `admit`, `gender`, `dept`, `count`).
2. Open **Variable View** and note the names, storage types and labels. The variables already carry labels (`Admission`, `Gender`, `Department`, `Number of applicants`); no variable has value labels.
3. Back in **Data View**, pick **SPSS (.sav)** in the format selector, press **Export** and save the file as `admissions.sav`. Repeat for **Stata (.dta)** and **SAS transport (.xpt)**, saving one file per format.
4. Use **Import data** to choose `admissions.sav` and press **Import** in the options panel. Inspect **Variable View** and **Summary** for names, labels and the row count.
5. Repeat the import for the `.dta` and `.xpt` files. Compare each imported dataset's labels and the `count` values with the original. Delete the practice datasets afterwards with **Delete**.

## What you should see

- Each round trip keeps **24 rows × 4 columns** and the case counts (sum of `count` = **4,526**). The names `admit`, `gender`, `dept` and `count` are all valid in each format, so none is renamed.
- All three formats keep the variable labels and the measure level (nominal, scale). `count` comes back as a decimal (`DOUBLE`) number.
- SPSS and Stata also keep value labels when a dataset has them. SAS transport drops value labels (the export message says so), limits names to 8 characters and labels to 40.
- Importing an SPSS file that defines multiple-response sets brings those sets in (see the import notes). The app does not write sets when it exports.
- Import notes appear under the tabs if something could not be carried across; the data still load.

## Common pitfalls

- Looking for labels in **Data View**: switch to **Variable View**.
- Expecting `.xpt` to preserve everything: SAS transport v5 shortens long names and labels and has no value labels.
- Importing a round-tripped file with the name of an existing dataset: the copy gets a numbered name (`admissions_2` and so on); use **Delete** for throwaway copies.

## Next steps

- [Exporting CSV, Excel, SPSS, Stata, SAS XPT and Parquet](export-formats.md)
- [Split File and Weight Cases](split-file-weight-cases.md)
