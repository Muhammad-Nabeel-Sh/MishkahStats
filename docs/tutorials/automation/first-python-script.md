# First Python script: data, table, figure

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Scripting with Python — The Script editor](../../manual/16-scripting-python.md) · [Projects and automation — Script editor](../../manual/08-projects-and-automation.md)

## Goal

Run your first Python script on `clinical_example`, print to the Console, build a table and a Plotly figure, and save a derived dataset.

## Steps

1. On **Data**, choose **clinical_example** (240 rows). Open **Automation → Script editor**.
2. Set **Language** = **Python**, **Dataset** = `clinical_example`, **Timeout (s)** = 60 (leave Seed blank).
3. Enter this script and press **Run ▶** (or **Ctrl+Enter**):

   ```python
   print("Rows:", len(data))
   summary = (data.groupby("group")["score"]
                  .agg(["count", "mean", "std"])
                  .round(2)
                  .reset_index())
   table(summary, title="Score by group")
   figure({"data": [{"x": summary["group"].tolist(),
                      "y": summary["mean"].tolist(),
                      "type": "bar", "name": "Mean score"}],
           "layout": {"title": "Mean score by group"}},
          title="Mean score by group")
   save_dataset("clinical_summary", summary)
   ```

4. Read the right panel tabs: **Result** (table + interactive figure), **Console** (printed text), **Saved** (`clinical_summary`). Confirm the footer shows **Completed** with duration and Python version.
5. Optional: press **Examples…** to browse the script gallery and load an example; **Export** downloads your script `.py`, **Save** stores it locally.

## What you should see

- **Console:** `Rows: 240` and no error.
- **Result table “Score by group”**: A **73 / 30.06 / 6.85**, B **57 / 42.18 / 7.29**, C **55 / 53.30 / 6.50**, D **55 / 66.17 / 7.97** (n / mean / SD).
- **Result figure**: Plotly bar chart “Mean score by group” with four group bars (the script uses `.tolist()` so Plotly gets plain lists, not pandas Series); **Saved** lists `clinical_summary` (**4 rows × 4 columns**: `group`, `count`, `mean`, `std`), which can be opened in Data.
- `data` is the active dataset as a pandas DataFrame; `table()` renders tables, `figure()` renders Plotly figures, `save_dataset()` writes/imports a dataset. Runs are recorded in **Run history**.

## Common pitfalls

- Variable names are case-sensitive: use `score`/`group` exactly as in the dataset; check **Data → Variable View** or `data.columns`.
- Passing pandas Series straight into a Plotly dict: convert them with `.tolist()` first, as the script above does.
- Calling `table()` on non-tabular/unsupported objects. The script starts with `data`, `pd`, `np` and the helpers already defined, but importing other libraries yourself is still needed.
- Expecting `print` to create a Result block: it goes to **Console**; use `table()`/`figure()` for rendered output.

## Next steps

- [`analyze()` every catalogue test from Python](analyze-catalogue-python.md)
- [DuckDB SQL inside a script](duckdb-sql-script.md)
