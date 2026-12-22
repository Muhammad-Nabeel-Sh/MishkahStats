# 16. Scripting with Python

The **Script editor** (first item in the **Automation** group) runs Python
against your datasets. You can inspect and reshape data, produce tables and
figures, call any registered analysis, run SQL, and save new datasets back to
the app.

## The Script editor page

The toolbar across the top sets the run:

| Control | What it does |
|---|---|
| **Language** | **Python** or **R** (this article is Python; see [Scripting with R](17-scripting-r.md)). |
| **Dataset** | The dataset passed to your script as `data` (or `— none —`). |
| **Timeout (s)** | Maximum run time, 1–900 seconds (default 60). |
| **Seed** | An optional integer. When set, Python's `random` module and NumPy's global random state (`np.random.*`) are seeded, making that random output repeatable. A generator you create yourself with `np.random.default_rng()` is not seeded; pass the seed to it explicitly. Leave the box blank for no seeding. The seed you enter is recorded in **Run history**. |
| **Examples…** | Opens the searchable gallery of bundled Python and R scripts. Pick one to load it into the editor. |
| **Run ▶** | Runs the script. **Ctrl+Enter** (⌘+Enter on macOS) also runs from the editor. |
| **Stop** | While running, stops the job and its child process. |
| **Export** | Downloads the script as a `.py` file (an `.R` file in R mode), with a short header comment added at the top. |
| **Save** / **Load** | Keeps the current script on this computer in the local one-slot store, and loads it again later. |

The page is split in two:

- on the left, a syntax-highlighted code editor with line numbers;
- on the right, three tabs:
  - **Result** — the tables, figures and text blocks your script produced,
    rendered like an Output result;
  - **Console** — everything written to standard output, plus errors and the
    traceback if the script failed;
  - **Saved** — datasets the script saved with `save_dataset(...)`, each with
    its name, row and column count and an **Open in Data** button.

At the bottom of the page the footer shows **Completed** or **Failed**, the
duration, and the Python (and R) version used.

## How a script runs

Your code executes in an **isolated child process**, not inside the app's
engine process, with:

- a timeout (above) and a Stop/cancel action that kills the process tree;
- `stdout`/`stderr` captured for the **Console** tab;
- a fresh Python interpreter containing the app's packages (NumPy, pandas,
  SciPy, statsmodels, scikit-learn, Plotly, matplotlib, DuckDB and others in
  the bundled environment).

The script runs with your user permissions, so only run code you trust.

### What is already in the namespace

You do not need to import these; they are provided before your code runs:

| Name | What it is |
|---|---|
| `data` | The active dataset as a pandas `DataFrame` (or `None` if no dataset is chosen), with every row: Select Cases does not remove rows from it. |
| `datasets` | A dictionary of any extra datasets supplied to the run (name → `DataFrame`). The Script editor page normally passes only the chosen dataset as `data`. |
| `dataset_name` | The dataset id/name, or `None`. |
| `case_settings` | The dataset's Select Cases, Weight Cases, Split File and imputation settings: a dictionary with `select`, `weight`, `split` (a list), `imputation` and `selected` (one `True`/`False` per row of `data` when Select Cases is on, otherwise `None`). |
| `params` | A dictionary of parameters passed by a caller (for example a recipe or pipeline step). |
| `np`, `pd`, `plt`, `px`, `go` | `numpy`, `pandas`, `matplotlib.pyplot` (headless Agg backend), `plotly.express`, `plotly.graph_objects`. |

You can `import` anything else installed in the engine's Python environment
(a standard-library module, `scipy.stats`, `statsmodels`, …).

### Building output

Output blocks are appended in the order you call the functions:

| Function | Output |
|---|---|
| `table(obj, title="Table", columns=None, footnote=None)` | A table block from a DataFrame, Series, dict, list of rows/records or list. Floats are formatted automatically; p-value-like columns get p formatting; pass `columns=[...]` to name columns for lists of rows. |
| `figure(plotly_or_matplotlib_fig, title="Figure")` | A figure block from a Plotly figure or dict, or a matplotlib figure or axes. matplotlib runs headless (Agg), so `plt.show()` is not needed. Open matplotlib figures are captured automatically at the end of the script. A matplotlib figure that can be converted becomes an interactive Plotly figure; otherwise it is shown as a PNG image. |
| `text(x)`, `info(x)`, `success(x)`, `warning(x)`, `error(x)` | Text blocks and coloured callouts. Each accepts any value (converted to string). |
| `step(num, title, formula=None, subresult=None, table=None)` | Adds an entry to the **Step-by-step explanation** of the result. `formula` can be LaTeX. |
| `show(obj)` | A notebook-style inspection block: DataFrames/Series print to monospaced text (longer ones show the first and last rows), other objects print as `repr`. |

All of these return `None` and render through the same Output renderers as a
normal analysis.

### Running analyses

`analyze(test_id, data=None, **kwargs)` runs any registered, non-mutating
analysis from the catalogue on `data` (or the current `data`) and appends its
blocks and steps to the script's output. It returns the analysis result
dictionary, so you can inspect values.

```python
# Run the app's independent-samples t-test on the active data
res = analyze("independent_ttest", data=data, dv="score", group="group")
```

Run on the active dataset (`data`, or no `data=` at all), `analyze()` applies the
dataset's Select Cases, Weight Cases, Split File and multiple-imputation settings
exactly as the Analyze page does, also when the script is a step of a pipeline. A
data frame the script made itself (for example `data[data.age > 30]`, or `data`
after `data = data.dropna()`) is analysed as given; if the dataset has settings, a
note at the top of the result says they were not applied.

The keyword arguments are the role and option names of that analysis. The
easiest way to see them is to run the analysis once in **Analyze**, then open
the run's **Recipe** or **Code** in **Run history**. Data-preparation steps
are refused (they raise an error) because scripts must not change the dataset
in place.

### SQL with DuckDB

`sql(query)` runs a DuckDB query over the loaded frames and returns a pandas
DataFrame. The active dataset is registered under its own (safe) name and as
`data`; entries in `datasets` are registered by name.

```python
high = sql("""
    SELECT "group", count(*) AS n
    FROM data
    WHERE score > 50
    GROUP BY "group"
    ORDER BY n DESC
""")
table(high, title="Participants with score > 50")
```

`group` is a reserved word in SQL, so a column with that name must be written
in double quotes, as above. Do the same for any column named `order`, `select`
and similar words.

This is useful for joins, aggregations and window functions without leaving
the script.

### Calling R

`r_call(action, params=None)` invokes a registered R action through the bundled
R runtime and returns its JSON-decoded result. This is for advanced use when
you need a package that only exists in the bundled R library; remember that it
runs as an R subprocess and needs a working runtime. Normally prefer
`analyze()` for a catalogue method and the R script editor for R work.

### Saving datasets

`save_dataset(name, df=None)` hands a DataFrame back to the app as a new saved
dataset. It:

- writes the frame to a Parquet file in the run's output area;
- registers it in the app so it appears on the **Saved** tab with **Open in
  Data**;
- adds it to the script's `datasets` dictionary under a sanitised name;
- returns the frame so you can continue working.

If `df` is omitted, the current `data` is saved. Names are sanitised to
letters, digits and underscores (and cannot start with a digit).

### Steps and session

`step(...)` entries show under **Step-by-step explanation** in the Result tab.
`session()` returns a dictionary of the Python and key package versions for
the run record; you rarely need to call it yourself.

## Worked examples

### 1. Describe and reshape

```python
import pandas as pd

missing = data.isna().mean().mul(100).round(1)
missing_df = missing.rename("Percent missing").reset_index()
missing_df.columns = ["Variable", "Percent missing"]
table(missing_df, title="Missingness", footnote="Percent of rows missing per column.")

# Group means and SDs
summary = (data.groupby("group")["score"]
              .agg(n="count", mean="mean", sd="std")
              .round(2)
              .reset_index())
table(summary, title="Score by group")

# Save a cleaned copy back to the app
clean = data.dropna(subset=["score", "group"]).copy()
save_dataset("study_clean", clean)
```

The table appears under **Result**; `study_clean` appears under **Saved** and
can be opened in **Data**.

### 2. Plot and run an analysis

```python
import plotly.express as px

fig = px.box(data, x="group", y="score", points="all",
             title="Score by group")
figure(fig, title="Score distribution")

analyze("independent_ttest", data=data, dv="score", group="group")
```

The script's output contains the Plotly figure, then the t-test's tables and
other result blocks, and its step-by-step derivation, as if the analysis had
been run from the Analyze page.

### 3. SQL aggregation and a saved summary

```python
by_site = sql("""
    SELECT site,
           count(*) AS n,
           avg(score) AS mean_score,
           stddev_samp(score) AS sd_score
    FROM data
    GROUP BY site
    ORDER BY mean_score DESC
""")
table(by_site, title="Mean score by site")

# Long format: average per group and visit
means = (data.groupby(["group", "visit"])["score"].mean()
             .reset_index())
save_dataset("means_by_visit", means)
```

## The example gallery

**Examples…** opens a searchable set of ready-made Python and R scripts
covering common tasks: summaries, hypothesis tests, regression, figures, data
cleaning, SQL, mixed models and more. Loading an example replaces the editor
content; adjust the dataset and variable names to match your data. Each
example is a normal script you can edit freely.

## Tips and limits

- **Check variable names first.** Column names must match exactly. In Python
  use `data.columns.tolist()` or `print(data.head())`; the **Console** tab
  shows output.
- **Keep output focused.** Every `table()` and `figure()` becomes a block on
  the Result tab; print debugging text to the Console instead.
- **One script, one process.** Local variables do not persist between runs,
  and each run starts from a fresh interpreter. Use `save_dataset()` to pass a
  DataFrame to later work.
- **Timeouts.** Long simulations or computations should stay within the
  timeout; raise it (up to 900 s) or reduce the work. Use **Stop** to cancel.
- **Randomness.** Set **Seed** for reproducible random draws from `random` and
  `np.random.*`; **Run history** records the seed you entered.
- **File paths.** The script runs on your machine; do not rely on a working
  directory. Build paths explicitly from `os.path` / `pathlib` if you read or
  write your own files. Saved datasets use the app's own handoff and should be
  created with `save_dataset()`.
- **Trust.** The code runs with your permissions. Only run scripts you
  understand.
- **R scripts** use the `sd_*` functions and produce PNG images rather than
  interactive Plotly charts; see the next article.

## Results, history and automation

Script runs are recorded in **Run history** with their source, console output,
duration, and **Code** / **Recipe** actions. A script can also be part of a
**Pipeline** step (language and source saved in the step) and can be scheduled
through the Scheduler. The **Pipelines** page's **+ Script step** accepts
Python or R code with the same SDK.

Next article: [17. Scripting with R](17-scripting-r.md).
