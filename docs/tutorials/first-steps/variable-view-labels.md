# Variable View: labels, value labels, types and missing codes

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Data entry and editing — Variable View](../../manual/02-data-entry.md)

## Goal

Edit variable metadata in **Variable View** without changing the data, and see the labels appear in outputs and the spreadsheet.

## Steps

1. On **Data**, choose **Clinical Example (synthetic)** (`clinical_example`, 240 rows × 21 columns).
2. Switch from **Data View** to **Variable View**. Find `group` (Treatment Group), `score` (Outcome Score), `age` (Age (years)) and `response` (Treatment Response) in the **Label** column.
3. Click the **Label** box for `site`, which reads `Study Site`, and change it to `Study site`. Click the **Value Labels** box for `sex` and enter `F = Female; M = Male`.
4. In the **Missing** box for `age`, type an unused code such as `999` (the placeholder shows the format: `-99, 999 or 90:99`). Do not declare a code that real rows use, because those rows would be left out of analyses.
5. Press **Save changes** (it appears once you edit something); the page says `Variables saved.`
6. Switch to **Spreadsheet** and then **Data View → Summary**: the row count is still 240, the values are unchanged and the Missing percentage of `age` is still 0%.

## What you should see

- **Variable View** columns: **Name**, **Storage**, **Label**, **Type** (Nominal, Ordinal, Discrete, Continuous, Binary, Date, Text or ID), **Value Labels** and **Missing**, plus a **Remove** button.
- The labels include `Treatment Group`, `Outcome Score`, `Age (years)` and `Treatment Response`.
- Changing labels or adding an unused user-missing code does not alter the stored values; **Summary** still shows 240 rows, and the labels appear in summaries and analyses. The `sex` value labels show as `F = Female; M = Male`.
- User-missing codes are excluded from analyses; the missing count rises if you declare a code that some rows contain.

## Common pitfalls

- The **Name** column is not editable here; to rename a variable use **Analyze → Data Preparation → Rename Variable(s)**. Use **Label** for display text.
- Declaring a real code (for example `1`) as missing removes those rows from analyses.
- Value labels are written as `code = label` pairs separated by semicolons, with no quotes (`1 = Male; 2 = Female` for a numeric column).

## Next steps

- [Fixing a wrong column type](fix-column-type.md)
- [Finding missing values with Missing Values Report](missing-values-report.md)
