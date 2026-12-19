# 17. Scripting with R

The **Script editor** also runs R. You write R code against the active
dataset, build tables and figures, and save new datasets — all inside the
app's bundled R runtime, with no system R installation needed.

## Before you start

- The app ships a fixed R runtime and library. If the runtime is missing, R
  scripts and R-backed analyses report that; reinstall the app or rebuild the
  runtime (developers: `scripts\build_r_bundle.ps1` / `.sh`, see
  [DEVELOPER.md](../DEVELOPER.md#9-scripting-and-automation)).
- To write your own R code, choose **Language: R** on the Script editor. To
  run an R-backed catalogue method, use **Analyze** instead (many methods
  carry an **R** badge in Test finder).

## The Script editor page (R mode)

The toolbar is shared with Python:

| Control | What it does |
|---|---|
| **Language** | Choose **R**. |
| **Dataset** | The dataset passed to your script as `data` (a `data.frame`). |
| **Timeout (s)** | Maximum run time, 1–900 seconds. |
| **Seed** | Optional integer; when set, R's `set.seed()` is applied before your code runs, making random output reproducible. **Run history** records the seed. |
| **Examples…** | Searchable gallery of bundled Python and R scripts; pick one to load it. |
| **Run ▶ / Stop** | Runs the script (**Ctrl+Enter** / ⌘+Enter in the editor) or stops a running job. |
| **Export / Save / Load** | **Export** downloads the script as an `.R` file with a short header of `#` comments on top; outside the app, load the data yourself (for example `data <- read.csv("your_data.csv")`). **Save** / **Load** keep and restore the current script locally. |

The right side has **Result** (the tables and images your script produced),
**Console** (R output, warnings, errors and traceback), and **Saved** (new
datasets created with `sd_save`, with **Open in Data**).

## What is in the R namespace

When the script starts, the app creates an R environment with:

| Name | What it is |
|---|---|
| `data` | The selected dataset as a `data.frame` read from CSV; numeric columns are numeric, others character. |
| `datasets` | A named list of any extra datasets supplied to the run (usually empty on the Script editor page). |
| `dataset_name` | The dataset id/name. |
| `case_settings` | The dataset's Select Cases, Weight Cases, Split File and imputation settings: a list with `select`, `weight`, `split`, `imputation` and `selected` (one `TRUE`/`FALSE` per row of `data` when Select Cases is on, otherwise `NULL`). `data` holds every row, so apply them yourself, e.g. `data[unlist(case_settings$selected), ]`. |
| `params` | A list of parameters passed by a caller (for example a pipeline/recipe). |
| `sd_*` functions | The scripting helpers listed below. |

You can call any function from the bundled R packages with `library(...)`.
The runtime includes a fixed set of commonly used statistics and graphing
packages (for example `ggplot2`) — see `engine/r/manifest.json` for the exact
pinned list in your version. Packages outside the bundle can't be installed
into the app runtime; use **Script editor** in Python or contact the
maintainer if a method needs a new package.

## The R SDK functions

| Function | What it does |
|---|---|
| `sd_text(x)`, `sd_info(x)`, `sd_success(x)`, `sd_warning(x)`, `sd_error(x)` | Add a text block or coloured callout. `x` is collapsed with newlines. |
| `sd_table(obj, title = "Table")` | Add a table from a `data.frame`, matrix, named list or vector. Numeric columns are formatted; p-value-like names get p formatting. |
| `sd_figure(plot, title = "Figure", width = 800, height = 500)` | Add a **ggplot** object as an image. It needs `ggplot2`; width and height are pixels (rendered at 110 dpi). |
| `sd_plot({ code }, title = "Figure", width = 800, height = 500)` | Draw base R graphics from `code` on a PNG device. Use this for `plot()`, `boxplot()`, `hist()`, `barplot()` and similar. |
| `sd_show(x)` | Print an object with `capture.output(print(x))` into a text block. |
| `sd_save(name, df = NULL)` | Save a `data.frame` as a new dataset in the app. If `df` is omitted, `data` is saved. Returns the data frame invisibly. |

Table blocks from `sd_table` and image blocks from `sd_figure`/`sd_plot` are
displayed in order on the **Result** tab. Unlike Python's `figure()`, R
figures are PNG images (not interactive Plotly charts).

## How a run works

- R code runs in a child process through the bundled `Rscript` runtime, with
  the timeout and **Stop** cancellation from the toolbar.
- The active dataset is transferred as CSV, so column types are inferred from
  the values; variable labels and value-label metadata are not carried into
  the R data frame. If you need labelled output, rename values or add labels
  in the script.
- All console output, warnings and errors go to the **Console** tab. A failed
  script shows the traceback and adds an error block to Result.
- Datasets saved with `sd_save` are written as CSV and imported back into the
  app; they appear on **Saved** and can be opened in **Data**.
- The footer records the R version used.

## Worked examples

### 1. Summary table

```r
# Mean and SD of score by group
means <- aggregate(score ~ group, data = data, FUN = mean)
sds <- aggregate(score ~ group, data = data, FUN = sd)
out <- data.frame(
  Group = means$group,
  N = as.numeric(table(data$group)[as.character(means$group)]),
  Mean = round(means$score, 2),
  SD = round(sds$score, 2)
)
sd_table(out, title = "Score by group")
```

### 2. Base R figure

```r
sd_plot({
  boxplot(score ~ group, data = data,
          main = "Score by group", xlab = "Group", ylab = "Score")
}, title = "Score distribution")
```

### 3. ggplot2 figure

```r
library(ggplot2)
p <- ggplot(data, aes(x = group, y = score, fill = group)) +
  geom_boxplot(outlier.size = 0.8) +
  labs(x = "Group", y = "Score", title = "Score by group") +
  theme_minimal()
sd_figure(p, title = "Score by group", width = 700, height = 450)
```

### 4. Save a cleaned dataset

```r
clean <- data[!is.na(data$score) & !is.na(data$group), ]
clean$score_z <- as.numeric(scale(clean$score))
sd_save("study_clean", clean)
sd_info(paste("Saved", nrow(clean), "complete cases."))
```

`clean` appears on the **Saved** tab with **Open in Data**; the `sd_info`
message appears as a blue information block in Result.

### 5. Text output check

```r
sd_show(summary(data))
```

`sd_show` adds the printed summary as a text block. Normal R output from
`print()` is captured in the **Console** tab instead.

## Differences from the Python editor

| Topic | Python | R |
|---|---|---|
| Data transfer | Parquet, pandas DataFrame | CSV, base `data.frame` |
| Interactive Plotly chart | `figure(px/plotly/matplotlib)` | `sd_figure()` (ggplot) and `sd_plot()` (base) render PNG images |
| Run a catalogue analysis | `analyze("test_id", ...)` | Not provided — use Analyze or an R package directly |
| SQL | `sql("SELECT …")` | Not provided in the R SDK; use R data manipulation or Python |
| Call other R actions | `r_call(action, params)` | Already in R |
| Steps | `step(...)` | Not provided in the R SDK |
| Save dataset | `save_dataset(name, df)` | `sd_save(name, df)` |

Both editors share the same toolbar, timeout, seed, history and export
controls.

## Tips

- Use `str(data)` or `head(data)` when you first use a dataset to check
  column names and types.
- Wrap long output in a summary or `sd_table()`; raw `print()` goes to the
  console, not Result.
- R's default `stringsAsFactors = FALSE` is used, so text stays character;
  convert factors as needed.
- Set **Seed** when doing random draws (permutation tests, bootstrap, random
  samples) so the run is repeatable.
- The bundled runtime is fixed; avoid `install.packages()` — it cannot modify
  the app's R library.
- R scripts can also be used as **Pipeline** script steps (`language: "r"`)
  and are listed in **Run history**.

Next article: [18. Meta-analysis in depth](18-meta-analysis-in-depth.md).
