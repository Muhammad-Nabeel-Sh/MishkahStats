# 10. Preparing and cleaning data

Real datasets need work before analysis: renamed variables, corrected types,
missing values, derived columns, filters, reshaped tables and merges. Mishkah
Stats offers two levels of tools:

- **Transform Tools on the Data page** — the quickest way to filter, compute
  a column, recode, drop columns, sort, fill missing values and merge. See
  [Data entry and editing](02-data-entry.md#transform-tools).
- **Data Preparation steps in Analyze** — 29 repeatable steps that share the
  dialog, preview, history, undo, logging and scripting paths. Use these for
  work you want to document, repeat or put in a pipeline.

This article is a practical guide to the Data Preparation steps. Open
**Analyze** and expand **Data Preparation** (section 1). The **Dataset
preview**, **Preparation history**, **Undo last prep** and **SQL console**
panels sit above the steps (described in
[Running analyses](03-running-analyses.md)).

## The steps at a glance

The 29 preparation steps (plus the read-only **Missing Values Report** shown
in the same section) are grouped by purpose:

| Group | Steps | What they do |
|---|---|---|
| **Clean and filter** | Filter Cases, Select / Keep Variables, Delete Variables, Rename Variable(s), Change Variable Type | Subset rows, keep/drop/rename columns, convert storage types and report failed conversions |
| **Transform** | Compute New Variable, Recode Values, Bin / Group into Intervals, Z-Score Standardize, Rescale Range, Math Transform, Rank Cases, Dummy-Code Indicator Variables, Aggregate (Group Summary) | Create or change columns |
| **Missing data** | Missing Values Report, Drop Cases with Missing, Replace Missing Values, Create Missing-Value Indicators, Define Missing Values, Multiple Imputation (new dataset) | Inspect, mark, fill, drop or impute missing values |
| **Restructure** | Sort Cases, Merge / Append Datasets, Restructure: Long → Wide, Restructure: Wide → Long | Sort, combine and reshape |
| **Sampling** | Draw a Sample (new dataset) | Draw simple, stratified, systematic or cluster samples into a new dataset |
| **Case settings** | Select Cases, Split File / Group Processing, Weight Cases | Session-wide analysis settings |
| **Data quality** | Validate Data, CDISC Check (SDTM / ADaM) | Check values and rules without changing data |

Most steps ask you to confirm. A step that supports preview shows
**Preview changes…** first, with rows/columns before → after and the first
rows of the result, then **Apply changes** or **Cancel**. Steps without
preview apply with **Apply to dataset** after a check. Every applied step is
recorded in **Preparation history** as a command line, and a checkpoint is
saved first, so **Undo last prep** can roll it back (up to five checkpoints).

## Cleaning and filtering

### Rename variables

**Rename Variable(s)** takes one `old = new` pair per line, for example:

```text
sbp = systolic_bp
sex = gender
```

Renaming in **Variable View** (the label, not the name) is a presentation
change. Renaming here changes the column name used by analyses, formulas and
the saved dataset, so update any analyses made earlier that refer to the old
name.

### Change variable type

**Change Variable Type** converts one column to **numeric**, **text**,
**date**, **datetime**, **integer** or **boolean**. For text dates, give the
format (for example `%d/%m/%Y` or `%m/%d/%Y %H:%M`; leave blank for ISO
`2024-01-15`). Values that cannot be converted are reported, so check the
result when text numbers fail to convert (often a comma decimal or stray
text).

### Filter and select cases

- **Filter Cases** removes rows that do not satisfy a SQL `WHERE`
  expression, for example `age >= 18 AND group = 'a'`. It has a preview.
  Filtering is destructive to the working dataset, so keep a backup via a
  project or export.
- **Select Cases** is an analysis setting rather than a permanent filter: the
  condition stays on for later analyses (and every result records it) until
  you turn it off by leaving the condition empty. Use it while you want to
  analyse a subgroup repeatedly without deleting the other rows.
- On the **Data** page, when you brush-select rows in a graph, a banner lets
  you **Use as Select Cases**, so a visual selection becomes a condition.

**Split File / Group Processing** runs later analyses separately for each
level of a grouping variable (or several variables). **Weight Cases** sets a
frequency weight column for analyses; clear the column to switch it off.
These three settings are shared across analyses and are shown on every result.

### Keep or delete variables

**Select / Keep Variables** keeps only the chosen columns; **Delete
Variables** removes chosen columns. Both act on the working dataset. The
**Drop columns** quick tool on the Data page does the same for a
comma-separated list.

## Creating and transforming variables

### Compute New Variable

**Compute New Variable** adds a column from a SQL expression. Enter the new
variable name and the expression; the **Function library** in the dialog lists
41 functions you can click to insert, covering row statistics that skip
missing values, text, dates, conditional logic and window functions. Typical
examples:

- `sepal_length / sepal_width` — column arithmetic
- `list_avg([a, b, c])` — row mean that skips missing values
- `date_diff('day', born, seen)` — days between two dates
- `LAG(x) OVER (ORDER BY visit)` — value from the previous row

If the expression is invalid, the message appears before the step is applied.

### Recode, bin and dummy-code

- **Recode Values** maps old values to new ones with a JSON mapping, for
  example `{"1": "Control", "2": "Treatment"}`. You can write the result into
  a new variable so the source remains unchanged.
- **Bin / Group into Intervals** turns a numeric variable into categories
  with one of three methods: **Equal-width**, **Equal-count** or **Custom
  cut-points**. Set the number of bins (for equal-width/count), the
  comma-separated cut-points when using custom, and optional comma-separated
  **Labels**.
- **Dummy-Code Indicator Variables** creates one 0/1 column per level of a
  categorical variable, with an optional variable prefix and reference
  category.

### Standardise, rescale, transform and rank

- **Z-Score Standardize** standardises numeric variables to mean 0, SD 1.
  Choose **Within groups of** to centre inside a grouping variable.
- **Rescale Range** maps variables to **[0, 1]** or **[-1, 1]**.
- **Math Transform** applies **log**, **ln**, **sqrt**, **square**,
  **reciprocal** or **winsorize** (with a winsorize % per tail) to one or
  more numeric columns.
- **Rank Cases** creates a new ranked variable from a numeric column:
  direction ascending or descending, ties assigned **mean**, **low** or
  **high**.
- **Aggregate (Group Summary)** summarises a numeric target variable by one
  or more break variables (mean, sum, count, SD, median, min or max) and
  writes a new dataset (optional name).

## Missing values

Missing values deserve their own plan, because how you handle them changes
the answer.

1. **Inspect.** Run **Missing Values Report** for the chosen variables (all
   if none selected). It shows, for each variable, the number valid, number
   missing and percentage missing, without changing the data. The
   **Create Missing-Value Indicators** step adds a 0/1 column for each
   selected variable flagging whether the value was missing, so you can
   include missingness as a predictor.
2. **Mark user-missing codes.** **Define Missing Values** takes codes such as
   `99, -9, 90-99` (separated by commas; a range uses a hyphen or a colon,
   `90:99`; a text code such as `NA` is refused for a numeric variable) for the chosen
   variables. The step blanks those values in the dataset and keeps the
   definition, so it shows in **Variable View** and is written back on SPSS
   export; **Undo last prep** restores the original codes. Entering codes in
   the **Missing** column of **Variable View** works differently: the values
   stay in the grid and in exports, and analyses treat them as missing.
3. **Choose a strategy for analysis data:**
   - **Drop Cases with Missing** — removes cases with missing values in the
     chosen variables, either **any variable missing** or **all variables
     missing**. Simple and transparent, but can lose many cases and bias
     results if missingness is not random.
   - **Replace Missing Values** — fills missing values in a single variable
     with **mean**, **median**, **mode**, a **constant**, or **LOCF** (last
     observation carried forward, for ordered repeated measures). Quick, but
     single-value fills understate uncertainty; keep them as sensitivity
     analyses or for simple summaries.
   - **Multiple Imputation (new dataset)** — a principled alternative
     described next.

   The model-builder dialogs also handle missing data on their own, including
   a pooled multiple-imputation option; see
   [Building regression models](11-model-builder.md).

### Multiple Imputation (new dataset)

Use this when you want the uncertainty of the missing values reflected in the
analysis.

1. In **Analyze → Data Preparation**, choose **Multiple Imputation (new
   dataset)**. Select at least **two variables**: the ones to impute and the
   ones that predict them. **Include the outcome** of later analyses among
   the selected variables, so the imputation model knows it.
2. Set **Imputations (m)** (default 5, between 2 and 100), **Iterations**
   (default 10) and **Seed** (default 1). Give a new dataset name if you
   want one; the default is `<dataset>_imputed`.
3. The result message confirms the new dataset. It has every original row
   `m` times, numbered by an **`Imputation_`** column containing 1..m, with
   the selected variables filled in by chained equations (`mice`). The
   original dataset is not changed. The new dataset keeps the variables'
   labels, measurement levels, value labels, user-missing codes and
   multiple-response sets; `Imputation_` is labelled *Imputation number*.
   - With **Select Cases** on, only the selected cases are imputed, and the
     condition is not set on the new dataset.
   - **Weight Cases** is set on the new dataset too, so its analyses count each
     case by its weight. The imputation model itself counts each row once.
   - **Split File** is set on the new dataset too. Its analyses run within each
     group, and each group is pooled over the imputations on its own. The
     imputation model itself uses all the cases together.
4. **Analyse the new dataset normally.** Any analysis of an imputed dataset
   runs once per imputation and is pooled: Rubin's rules where a table gives
   an estimate with its standard error, otherwise the median and range over
   the imputations. The result states how it was pooled. Draw a sample from the
   original dataset before imputing — sampling an imputed dataset is refused —
   and it cannot be imputed again (a dataset that already has `Imputation_`
   is refused).

This method needs the bundled R runtime (package `mice`); without it the step
reports that R is unavailable. The line **R runtime unavailable: multiple
imputation needs mice** tells you to reinstall or rebuild the runtime.

## Reshaping, sorting and merging

- **Sort Cases** orders rows by one or more variables, ascending or
  descending.
- **Merge / Append Datasets** combines with another saved dataset (give its
  id):
  - **Append (union rows)** stacks the datasets by column name;
  - **Join (by keys)** pairs rows matching the left and right key columns.

  Give a left key, a right key and an optional new dataset name. Key
  diagnostics are reported with a warning when a many-to-many join would
  multiply rows; read them before continuing.
- **Restructure: Long → Wide** un-stacks a key/value pair: choose **Names
  from** (whose values become column headers) and **Values from**. **Output**
  can replace the dataset, add a new dataset, or add the new columns to the
  right. It does not aggregate; the data should be one row per key combination
  within each case.
- **Restructure: Wide → Long** stacks columns into rows. Use **Columns to
  stack** for one set of repeated columns (name and value columns can be
  renamed); for **several** measures per time point use **Variable groups**,
  which creates one column per group with a shared index column. Tick **Drop
  rows where every group value is missing** to remove empty rows. Output can
  replace, create a new dataset, or append columns to the right.

Step-by-step reproductions of the restructure and grouped examples, including
the nested one-way ANOVA in Data Tables, are in the
[data guide](../guide/data.md).

## Drawing a sample

**Draw a Sample (new dataset)** writes the chosen cases to a new dataset.

- Choose the **Method**: **Simple random**, **Stratified**, **Systematic
  (every k-th case)** or **Cluster (whole clusters)**.
- Give a **Sample size** or a **Fraction**, and depending on the method a
  **Strata** variable, **Cluster** variable, **Clusters to draw**, **Systematic
  interval k** or a stratified **allocation** (proportional, equal or fixed
  cases per stratum).
- Tick **Draw with replacement** for simple or stratified samples. Leave the
  **Seed** empty and the app draws one, reports it and saves it in history so
  a replay gives the same sample.
- The new dataset carries `sample_prob`, `sample_weight` (1/probability),
  `sample_population`, `sample_stratum` and `sample_cluster` for use in
  **Complex Samples** analyses. Labels, types, value labels, missing codes
  and multiple-response sets are copied. Cases missing a stratum or cluster
  are left out and counted in the result; a stratum smaller than its
  requested sample is an error naming the stratum.

Survey sample-size planning is the **Power & Sample Size** calculator, not
this step.

## Data quality checks

- **Validate Data** checks values without changing anything. Give optional
  case identifiers and rules in the form `variable: rule`, separated by
  semicolons, for example `age: 0-120; sex: F, M; id: required`. The result
  reports how many problem cases were found and shows the first ten row
  numbers.
- **CDISC Check (SDTM / ADaM)** checks CDISC-style datasets: required
  variables, date formats and XPT limits, with a table of what it found.
- **Check data** on the Data page (Analysis readiness) is the quick scan for
  missingness, collinearity, tiny groups and skew described earlier.

## Adjusting case settings

Three settings from **Data Preparation** persist across analyses until
changed:

- **Select Cases** — restrict later analyses to a condition.
- **Split File / Group Processing** — run later analyses separately by group.
- **Weight Cases** — use a column as frequency weights.

Each result records which were active. If a weight or selection changes, re-run
the analysis to update it.

## A full cleaning example

Suppose you imported a trial CSV with `id`, `sex` (1/2), `sbp`, `age`,
`visit`, and a treatment group `trt` (1/2), plus some `-99` values in `sbp`
and a `sex` column stored as text.

1. **Change Variable Type** on `sex` to integer (or recode it first) and
   check for failed conversions.
2. **Rename Variable(s)**: `trt = treatment`, `sbp = systolic_bp` (one per
   line).
3. **Define Missing Values** for `systolic_bp` with code `-99`.
4. **Missing Values Report** to see how much is missing per variable.
5. **Recode Values** on `sex` with `{"1": "Male", "2": "Female"}` into a new
   variable `sex_label` if you want readable labels.
6. **Filter Cases** with `age >= 18` (preview first).
7. **Compute New Variable** `map = sbp - 70` or whatever derived quantity
   your question needs; use the function library for row statistics.
8. **Bin** age into groups if the analysis needs categories, and **Dummy-Code**
   `treatment` for use in a regression.
9. For the analysis dataset, either **Drop Cases with Missing** on the model
   variables or run **Multiple Imputation (new dataset)** including `sbp`,
   `age`, `sex` and `treatment`.
10. Check the history, and use **Undo last prep** if a step went wrong.

From there, continue with [Choosing the right analysis](09-choosing-an-analysis.md)
and [Building regression models](11-model-builder.md). Detailed walkthroughs
of the individual data tools are also in
[Data, cases and formats](../guide/data.md).

Next article: [11. Building regression models](11-model-builder.md).
