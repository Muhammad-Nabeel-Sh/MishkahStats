# Fixing a wrong column type

> **Level:** Intro · **Time:** 5–10 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Preparing and cleaning data — Change variable type](../../manual/10-preparing-and-cleaning-data.md)

## Goal

Convert a column stored as text to a numeric type with **Change Variable Type** and verify that valid numbers convert while bad text becomes missing and is reported.

## Steps

1. In a text editor create `weights.csv` with these lines and save it:

   ```csv
   id,weight_kg
   1,70
   2,65.5
   3,abc
   4,80
   5,
   ```

2. On **Data**, import it with **Import data** (default options). Open **Variable View**: `weight_kg` has Storage `VARCHAR` (text) because of the entry `abc`.
3. Open **Analyze → Data Preparation → Change Variable Type** (under **Clean & Filter**). Set **Variable** = `weight_kg` and **Convert to** = `numeric`, then press **Apply to dataset**.
4. Read the messages: `Variable 'weight_kg' converted.` and a warning that some values could not be converted and became missing. Open **Preparation history**: the entry reads `ALTER TYPE weight_kg (DOUBLE) — 1 VALUE(S) COULD NOT BE CONVERTED.`
5. Check **Variable View** (Storage is now `DOUBLE`) and **Summary** (Missing 40%). Delete the practice dataset when you are done.

## What you should see

- `weight_kg` becomes numeric with values 70, 65.5, missing, 80, missing. Two of the five cells are missing (40%): `abc` failed to convert, and the empty cell was already blank. The mean of the three valid values is 71.83.
- The warning and the history line count only the values that failed (1: `abc`). The conversion never invents a number.
- The conversion changes the column in place; **Undo last prep** brings the text column back.

## Common pitfalls

- Importing a numeric column as text because of decimal commas or stray units: fix the import options or clean the text first.
- Assuming a number-looking code is a measurement: the `age` column in `nhanes` holds the codes 1, 2 and 3 (age bands), so its mean is not meaningful. Describe it with **Variable View → Type** instead.
- Losing leading zeros when converting IDs to numeric; keep identifiers as text.

## Next steps

- [Finding missing values with Missing Values Report](missing-values-report.md)
- [Multiple imputation in 5 minutes](multiple-imputation.md)
