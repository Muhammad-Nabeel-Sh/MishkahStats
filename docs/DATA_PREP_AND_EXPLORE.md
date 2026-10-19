# Data Preparation & Explore / Describe

**Status:** implemented and registered (`prep_*` 23, `explore_*` 13). This is the
operation reference; the original design draft is retired.

Both sections live in the **Analyze** workflow and in the **Test Catalog**. They
are `kind: "prep"` / `kind: "dataset"` entries in `TEST_REGISTRY`, so they share
the dialog, job, result-contract, step and scripting paths with every other
analysis.

## Data Preparation (23)

Prep operations mutate the active dataset. Each run is recorded in the
preparation log; **Undo last** rolls back (checkpoint depth 5). The filter
operation supports a dry-run preview; the others apply directly.

### Clean & Filter (5)

| id | Operation |
|---|---|
| `prep_filter` | Filter cases (condition builder / SQL `WHERE`, with preview) |
| `prep_select_vars` | Keep variables |
| `prep_drop_vars` | Delete variables |
| `prep_rename` | Rename variable(s) |
| `prep_type_convert` | Change type (numeric / text / date; reports failed casts) |

### Transform Variables (9)

| id | Operation |
|---|---|
| `prep_compute` | Compute a new variable (SQL expression + function picker) |
| `prep_recode` | Recode into the same or a new variable |
| `prep_bin` | Bin numeric values (cut points or equal-width/equal-count) |
| `prep_standardize` | Z-score (optional by-group) |
| `prep_scale_range` | Rescale to [0,1] / [−1,1] |
| `prep_math_transform` | log / sqrt / square / reciprocal / ln / rank / winsorize |
| `prep_rank` | Rank cases (direction, ties method) |
| `prep_dummy_code` | Indicator variables (k−1, chosen reference) |
| `prep_aggregate` | Group summary (mean/sum/count/SD/median/min/max) |

### Missing Data (3)

| id | Operation |
|---|---|
| `prep_drop_missing` | Drop cases (any / all selected variables missing) |
| `prep_fill_missing` | Fill with mean / median / mode / constant / LOCF |
| `prep_missing_indicator` | Create 1/0 missingness indicators |

### Restructure (6)

| id | Operation |
|---|---|
| `prep_sort` | Sort cases (multiple keys, direction) |
| `prep_merge` | Merge / append datasets (append or join; keys) |
| `prep_split_file` | Split-file metadata (per-group processing) |
| `prep_weight` | Weight-cases metadata (frequency weights) |
| `prep_pivot_wider` | **Long → Wide** (tidyr) |
| `prep_pivot_longer` | **Wide → Long** (tidyr) |

**Long ↔ Wide semantics** (`engine/r_scripts/reshape.R`):

- **Wider** *unstacks* the key column: each distinct value of the key becomes its
  own column, filled with that group's values **in order** (aligned by position
  within the group). Nothing is aggregated; unequal groups are padded.
  `(Values, Groups)` → `(C1, C2)`.
- **Longer** *stacks* the selected columns into a value column + a name column,
  with rows grouped by name. `(C1, C2)` → `(Values, Groups)`.
- Output: **replace** the dataset, **add as a new dataset**, or **paste the
  reshaped columns to the right** (row-aligned, Excel-style; clashes get `_2`).

## Explore & Describe (13)

Read-only; never mutates the dataset. All support an optional **split-by group**
(from `prep_split_file`) and honour `prep_weight` when present.

| Sub | id | Output |
|---|---|---|
| Descriptives | `explore_summary` | N, missing, mean, SD, SE, min/Q1/median/Q3/max, skew, kurtosis |
| Descriptives | `explore_summary_by_group` | The same, per group |
| Frequencies | `explore_frequencies` | Value, N, %, valid %, cumulative %; optional bar |
| Frequencies | `explore_numeric_bins` | Binned frequency table + histogram |
| Graphs | `explore_histogram` | Histogram, optional normal overlay / facet |
| Graphs | `explore_boxplot` | Boxplot with outlier callout |
| Graphs | `explore_violin` | Violin plot |
| Graphs | `explore_qq` | Normal Q-Q plot + reference line |
| Graphs | `explore_scatter` | Scatter or scatter matrix (optional colour-by) |
| Graphs | `explore_corr_matrix` | Pearson/Spearman matrix + heatmap |
| Crosstabs | `explore_crosstab` | Observed/expected counts and row/column/total % |
| Missing | `explore_missing` | Per-variable missingness, patterns, optional heatmap |
| Overview | `explore_variable_overview` | Data dictionary grouped by measurement level |

## Result conventions

- Tables use the shared `table()` block (3-decimal stats, 1-decimal percentages,
  integer counts, footnote for missing handling).
- Figures use `figure()` with `plotly_dark` and transparent backgrounds.
- Prep results are `previewable: false` (the dialog applies directly); explore
  results are ordinary analysis results and appear in the Output log.
- The analysis result no longer carries a `syntax` string; only the preparation
  log records operations (`GET /api/datasets/{id}/syntax`).

## Implementation

| Concern | Location |
|---|---|
| Preparation ops | `engine/tests/preparation.py` (wrappers over `DatasetManager.transform`) |
| Reshape (R) | `engine/r_scripts/reshape.R`, `prep_pivot_wider/longer` |
| Explore ops | `engine/tests/explore.py` |
| Registry / grouping | `engine/analyzer.py`, `engine/finder.py` |
| Tests | `engine/tests_auto/test_prep_reshape.py`, `test_steps_source.py`, registry specs |

## Out of scope

Statistical modelling beyond the registry; interactive brushing/dashboarding;
undo beyond the checkpoint depth; migrating the Data page's transform UI into
Analyze.
