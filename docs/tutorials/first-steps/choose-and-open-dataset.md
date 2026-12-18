# Choose and open a dataset

> **Level:** Intro · **Time:** 5 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Data entry and editing](../../manual/02-data-entry.md) · [Introduction and interface](../../manual/01-introduction-and-interface.md)

## Goal

Open the bundled Cars dataset (`mtcars`) and confirm its size, variables and a few values in **Data View**.

## Steps

1. Open **Data** in the **Workflow** group.
2. Click the dataset button (it ends in **Browse datasets ▾**). In **Choose a dataset**, stay on **Example datasets**, find **Motor Trend Car Road Tests** (`mtcars`) and click its card. If it is not visible, type `Motor` in the search box (the search looks at titles, descriptions and tags, not at the id).
3. Look at the dataset button: confirm **32 rows · 12 vars**.
4. In **Data View**, scroll right to see all columns: `model`, `mpg`, `cyl`, `disp`, `hp`, `drat`, `wt`, `qsec`, `vs`, `am`, `gear`, `carb`.
5. Click the **Summary** button in the Data View toolbar. The **Column summary** window lists each column with its Type, Measure, Missing (a percentage), Distinct, Min, Max, Mean, Std, Q25, Median and Q75. Close it.

## What you should see

- Active dataset: **Motor Trend Car Road Tests** (id `mtcars`), shown as **32 rows · 12 vars**.
- First row: `Mazda RX4` with `mpg` 21.0, `cyl` 6, `wt` 2.620, `am` 1 (manual).
- **Column summary** shows 0% missing in every column. `am` runs from 0 to 1 with mean 0.406, which means 13 of the 32 cars are 1 (manual) and 19 are 0. `mpg` has mean 20.09 and SD 6.03.

## Common pitfalls

- Searching for the id `mtcars` in the picker finds nothing, because the search does not read ids. Search for the title or a tag such as `regression`.
- **Data View** is read-only (it is marked **Read-only**). To change values, use the **Spreadsheet** tab; see the [Data entry manual chapter](../../manual/02-data-entry.md).

## Next steps

- [Summary statistics in 60 seconds](../descriptives/summary-statistics.md)
- [Importing CSV with delimiters, decimals, encodings and missing codes](import-csv.md)
