# Command-line batch runs

> **Level:** Advanced · **Time:** 10 min ·
> **Datasets:** `iris`, `mtcars` ·
> **Manual links:** [Projects and automation — Batch and command line](../../manual/08-projects-and-automation.md) · [Scripting with Python](../../manual/16-scripting-python.md)

## Goal

Run a Python script, a recipe JSON and a batch JSON without opening the app, write HTML/JSON output, and interpret the exit code and summary counts.

## Steps

1. In a terminal, change to the `engine` folder of the source checkout (for example `D:\Projects\StatisticsDesktop\engine`). Use the bundled interpreter: `.venv\Scripts\python.exe main.py`.
2. **Script:** create `head.py` containing `table(data.head(), title="First rows")` and run:

   ```powershell
   .venv\Scripts\python.exe main.py --run-script head.py --dataset iris --out head.html
   ```

   Open `head.html` and check it contains the table with `Sepal.Length` etc. Exit status is `0` when the run succeeds.
3. **Recipe:** create `recipe.json`:

   ```json
   {"kind": "analysis", "test_id": "one_way_anova",
    "dataset_id": "iris",
    "params": {"dv": "Sepal.Length", "group": "Species"}}
   ```

   Run `.venv\Scripts\python.exe main.py --run-recipe recipe.json --out result.json`; inspect the JSON result envelope (a `results` list whose entries have `ok` and `blocks`, plus a `summary`).
4. **Batch:** create `batch.json`:

   ```json
   {"recipes": [
     {"kind": "analysis", "test_id": "one_way_anova", "dataset_id": "iris",
      "params": {"dv": "Sepal.Length", "group": "Species"}},
     {"kind": "script", "language": "python", "dataset_id": "iris",
      "source": "table(data.head(), title='H')"}
   ]}
   ```

   Run `.venv\Scripts\python.exe main.py --run-batch batch.json --out batch.json.out`. Check the summary: `total: 2, ran: 2, ok: 2, failed: 0, skipped: 0`; exit code 0. Try a batch whose first script is `1 / 0` with `--stop-on-error` and see exit code 1 and `ran: 1`.
5. Note options: `--dataset`, `--language python|r`, `--timeout`, `--out` (`.html` writes HTML; otherwise JSON printed/written), `--stop-on-error`, `--no-record`; use `--data-dir`/`--legacy-dir` to point at a specific data store.

## What you should see

- `--run-script head.py --dataset iris --out head.html` writes a self-contained HTML report containing a table titled “First rows” with iris columns/rows; terminal/exit code is 0 on success.
- `--run-recipe recipe.json --out result.json` writes JSON with analysis blocks (one-way ANOVA F/p, group stats) and ok status; `--run-batch` with two recipes writes JSON with summary **total 2, ran 2, ok 2, failed 0, skipped 0** and `--out` extension `.html` instead writes the HTML report.
- A failing script in a batch (e.g., `1 / 0`) marks that step failed; with `--stop-on-error` subsequent steps are skipped, `ran` is 1 and exit code is 1. Without `--stop-on-error`, later steps still run and summary failed > 0 still yields exit code 1.
- Batch forms are designed for cron/Task Scheduler/CI: run headless with the engine Python, check the exit code/output file.

## Common pitfalls

- Running `main.py` with the system Python instead of `engine\.venv\Scripts\python.exe`: missing pandas/statsmodels/R bridge packages.
- Writing `--out report.html` but expecting JSON (`.html` chooses HTML; use `.json` or no `--out` for JSON).
- Using a recipe/batch missing required fields (`kind`, `test_id`/`source`, `dataset_id`) or wrong role names in `params`; check fields/error details in the output JSON.

## Next steps

- [Automation capstone](../../course/lab29-automation-capstone.md)
- [Projects and automation](../../manual/08-projects-and-automation.md)
