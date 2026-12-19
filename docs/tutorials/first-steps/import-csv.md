# Importing CSV with delimiters, decimals, encodings and missing codes

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Data entry and editing](../../manual/02-data-entry.md) · [Data file formats](../../manual/24-settings-shortcuts-and-data.md)

## Goal

Create a small CSV file, import it with the correct delimiter, decimal mark, encoding and missing-value codes, and confirm the values and missing cells.

## Steps

1. In a text editor, create a file named `pilot.csv` with this content (save as UTF-8):

   ```csv
   id;group;score;note
   1;Control;12,5;ok
   2;Control;-99;missing
   3;Treated;14,0;café
   4;Treated;NA;follow-up
   ```

2. Open **Data**. Under **Import data**, use the file chooser to pick `pilot.csv`. A small options panel opens.
3. In that panel set **Delimiter** = Semicolon, **Decimal mark** = Comma (1,5), **Encoding** = UTF-8 and **Missing-value codes** = `-99, NA`. Press **Import**.
4. In **Data View**, press **Summary** and check the types and values. Open the **Spreadsheet** tab to confirm `score` shows 12.5 and 14.0 and the missing cells are empty.
5. Read any import notes shown under the **Data View / Spreadsheet / Variable View** tabs (use **Dismiss** to close them).

## What you should see

- A new dataset named `pilot` with **4 rows** and 4 columns (`id`, `group`, `score`, `note`).
- `score` is numeric: 12.5, missing, 14.0, missing (two valid values), so **Summary** shows 50% missing for `score`; `-99` and `NA` were converted to missing rather than kept as numbers or text.
- `note` preserves `café` when UTF-8 is selected; wrong encoding shows garbled characters.
- With the decimal mark left at Point, `12,5` is not read as a number, so `score` would be imported as text. Fix the option and import again.

## Common pitfalls

- A wrong delimiter can collapse all columns into one text column. The default setting tries to detect the delimiter, but set it explicitly when the preview of the columns looks wrong.
- Confusing decimal comma and field separator: use Semicolon as delimiter and Comma as decimal mark for this file.
- Importing `-99` without listing it as a missing code makes it an extreme outlier.

## Next steps

- [Variable View: labels, value labels, types and missing codes](variable-view-labels.md)
- [Exporting CSV, Excel, SPSS, Stata, SAS XPT and Parquet](export-formats.md)
