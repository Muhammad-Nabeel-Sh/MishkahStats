# DuckDB SQL inside a script

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `nhanes` ·
> **Manual links:** [Scripting with Python — SQL with DuckDB](../../manual/16-scripting-python.md) · [Preparing and cleaning data](../../manual/10-preparing-and-cleaning-data.md)

## Goal

Use the `sql()` helper to query the active pandas DataFrame with DuckDB SQL, including GROUP BY aggregation, and render the result as a table.

## Steps

1. On **Data**, choose **nhanes** (25 rows; `age` batch 1/2/3, `bmi` with 9 missing, `hyp`, `chl`). Open **Script editor**, Python, Dataset `nhanes`.
2. Enter and run:

   ```python
   q = sql("""
       SELECT age,
              COUNT(*) AS n,
              ROUND(AVG(bmi), 2) AS mean_bmi
       FROM data
       GROUP BY age
       ORDER BY age
   """)
   table(q, title="BMI by age group")
   ```

3. Read the Result table and Console/footer. Optional: add a filter (e.g., `WHERE bmi IS NOT NULL`) or compute a new column; use `table()` on the returned DataFrame. Only the datasets loaded for the run are visible to `sql()`: the active dataset is available as `data` and under its own name (`nhanes`), not a DataFrame you build in the script.
4. Optional: check row-level details with `print(sql("SELECT * FROM data WHERE bmi IS NULL"))` in Console.

## What you should see

- Table **BMI by age group** with columns `age`, `n`, `mean_bmi`:
  - age 1: **n=12**, mean_bmi **28.37**
  - age 2: **n=7**, mean_bmi **25.42**
  - age 3: **n=6**, mean_bmi **24.83**
  - The table may display `mean_bmi` with three decimals (28.370); the value is rounded to two by `ROUND(AVG(bmi), 2)`.
- `AVG(bmi)` in DuckDB ignores NULL/missing values, so means use the non-missing BMI observations; `COUNT(*)` counts rows (including missing). Use `COUNT(bmi)` if you want the valid BMI count (16 of the 25 rows).
- `sql()` queries the in-memory DataFrame named `data` (no external database setup needed; each call opens a fresh DuckDB connection); it returns a pandas DataFrame that `table()` can display or `save_dataset()` can store.
- Invalid SQL shows a Python error in Console/Result and the script is marked failed; the active dataset is not modified.

## Common pitfalls

- Using pandas syntax inside SQL or referencing a table name that is not loaded (use `data` or the dataset's own name).
- Forgetting SQL NULL handling: `AVG`/`SUM` skip NULLs, but `COUNT(*)` includes rows with NULL columns; compare `COUNT(bmi)` vs `COUNT(*)`.
- Assuming `sql()` modifies `data`; it returns a result set. Use Data Preparation tools or `save_dataset()` for changes.

## Next steps

- [First R script with sd_table, sd_figure, sd_plot](first-r-script.md)
- [Scripting with Python](../../manual/16-scripting-python.md)
