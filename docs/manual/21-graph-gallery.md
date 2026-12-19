# 21. Graph cookbook

**Graph Builder** has 87 distinct chart types arranged in eight groups:
**Distribution**, **Comparison**, **Relationship**, **Composition**,
**Multivariate**, **Time Series**, **Clinical / Diagnostic** and **Quality /
SPC**. This cookbook gives practical recipes for common charts: which roles to
fill and which options to use.

For the interface basics see [Reports and graphs](05-reports-and-graphs.md),
and for publication sizing see
[Publication tables and exports](20-publication-tables-and-exports.md).

## Common first steps

1. Open **Graph Builder** and choose a **Dataset**.
2. Press the chart button, search the picker (by name, description or
   keyword) or browse a category, choose a chart and press **Use this chart**.
3. Fill the roles. You can drag variables from the chip row onto role boxes
   or use each role's drop-down. Roles labelled `*` are required; optional
   roles include **Color by**, **Facet by** and **Size by** where the chart
   supports them.
4. Press **Render**. Changing most options refreshes the preview
   automatically.
5. Style and export the figure with the options (Titles & fonts, Legend &
   color, Axes) and the figure controls (**Publication figure**, **Export
   ▾**, **Expand**).

**Theme:** choose **light (print)** for a white figure with print-ready
colours (used by **Publication figure**), or **dark** for the screen.
**Palette** sets the discrete colours; **Colorscale** sets the continuous
scale where applicable. **Series colours** gives each series its own colour.
Axes can be scaled **linear**, **log**, **ln**, **square root** or
**reversed**, and ticks can be formatted (percent, decimal, comma, date,
scientific, etc.).

## Distributions (one or a few numeric variables)

| Goal | Chart | Roles | Good options |
|---|---|---|---|
| Shape of one numeric variable | **Histogram** | X = numeric variable; optional Color by | **Bins**, **Marginal** (none/box/violin/rug), **Bar mode** (overlay/stack/group), **Fitted curve** (none/normal/kde/both) |
| Compare distribution between groups | **Box Plot** | Y = numeric outcome; X = grouping variable; optional Color/Facet | **Notched**, **Points** (outliers/all/suspected outliers/none) |
| Full distribution shape per group | **Violin Plot** | Y = numeric; X = group; optional Color/Facet | **Points**, **Show box** |
| Density curves by group | **Density (KDE) Plot** | X = numeric; optional Color by | **Smoothing (×)** |
| 2D density surface | **Density Plot** | X and Y numeric | Colours, axes |
| Small samples with every point visible | **Individual Value Plot** | Y = numeric; X = group | Colours/facets |
| Check normality | **Q-Q Plot** | X = numeric variable | Axes/scale; a straight line indicates normality |
| Cumulative distribution | **ECDF Plot** | X = numeric; optional Color by | — |
| Compare many group distributions compactly | **Ridgeline Plot** | Y = numeric; X = group | — |
| Distribution + box + raw points | **Raincloud Plot** | Y = numeric; X = group | — |

## Comparing groups and categories

| Goal | Chart | Roles | Good options |
|---|---|---|---|
| Counts per category | **Bar Chart** | X = categorical variable; optional Color by | Counts are drawn per category; palette, value labels |
| Parts of a total per category | **Stacked Bar Chart** / **100% Stacked Bar** | X = category, Y = numeric value, Color by = stack group (100%: X = category, Color by = stack; optional Y = weight) | Label position, legend position |
| Group means with confidence intervals | **Interval Plot** | X = factor, Y = numeric outcome | Means and CIs per group |
| Means joined across a factor (interactions) | **Means Plot (CI)** | X = factor, Y = outcome; optional Color by = second factor | **Error bars**: 95% CI, SE or SD |
| Mean per category with a value dot | **Dot Plot** / **Lollipop Chart** | X = category, Y = numeric value | Sort (for lollipop), error bars (dot plot) |
| Before/after for the same subjects | **Paired (Before-After) Plot** | Y = first measurement, Y2 = second measurement; optional Color by | Pairs with no change can be hidden by colour groups |
| Change between two values per category | **Dumbbell Plot** | Y = category, X = first value, Y2 = second value | — |
| Change across 2–5 time points | **Slope Chart** | X = time point/stage, Y = value, Color by = line (subject/group) | — |
| Back-to-back comparison | **Population Pyramid** | X = age band, Color by = the two groups, optional Y = count/weight | — |
| Progress against a target | **Bullet Chart** | X = category, Y = actual value, Y2 = target | — |
| Survey Likert responses | **Likert Diverging Bar** | X = item/question, Y = response (ordered) | — |
| Stage drop-off | **Funnel Chart** | X = stage/category, Y = value | — |
| Ranking / cumulative share | **Pareto Chart** | X = category | Cumulative line and percentages |

## Relationships between numeric variables

| Goal | Chart | Roles | Good options |
|---|---|---|---|
| Two numeric variables | **Scatter Plot** | X and Y numeric; optional Color, Facet, Size | Under **Overlays**: **Regression** checkbox, **Trend line** (Polynomial with degree, Exponential, Logarithmic, Power; confidence band; equation), **Error bars** (SE/SD/95% CI, direction, cap width), **Ref line X/Y**; log scales |
| Third numeric variable as bubble size | **Bubble Plot** | X, Y numeric; **Size by** numeric; optional Color/Facet | **Max size** option |
| Connected points over an ordered X | **Line Plot** | X and Y numeric; optional Color/Facet; or **Several series** | **Curve** (linear, spline, hv, vh, hvh), markers, **Error bars**, **Trend line**, **Aggregation** (mean/sum/count/median/min/max) |
| Three numeric variables | **3D Scatter Plot** | X, Y, Z numeric | Point opacity, colours; rotate the preview |
| Many points (overplotting) | **Hexbin Plot** | X, Y numeric | **Bins per axis**, colorscale |
| Two numeric variables density | **Contour Plot** / **Marginal Plot** | X, Y numeric; Marginal Plot options include marginal type | **Marginals** (histogram/box/violin/rug), trend line |
| Pairwise relationships among several variables | **Scatterplot Matrix (SPLOM)** or **Correlogram** | Tick 2+ numeric variables | Correlation coefficient on each panel (correlogram) |
| Many numeric variables at once | **Parallel Coordinates** | Tick 2+ numeric variables | Colourscale |
| Two scales on one chart | **Dual Y-axis Combo** | X, Y and Y2 (numeric) | Bars + line with separate axes |

## Time series

| Goal | Chart | Roles | Good options |
|---|---|---|---|
| Values over time | **Time Series Plot** | X = time/date, Y = numeric, optional Color by | **Curve**, markers, trend, error bars, axis date formats |
| Values in run order with a median line | **Run Chart** | X = order, Y = numeric | Curve, trend line |
| Autocorrelation structure | **ACF / PACF Plot** | Y = series, optional X = order by | **Lags** (default 20) |
| Values per date as a calendar grid | **Calendar Heatmap** | X = date; optional Y = value (summed per day) | Colorscale |
| Lag relationship | **Lag Plot** | Y = value; optional X = order by | **Lag** k (default 1) |
| Seasonality across periods | **Seasonal Subseries Plot** | Y = value, X = date/order | Season: Month, Quarter, Day of week, Position in cycle |
| Compact trend lines per group | **Sparklines** | Y = value; optional X = order, Color by = line | — |

For time-series analysis (ARIMA, decomposition, stationarity tests) use the
Time Series analyses in **Analyze → Advanced / Specialized**.

## Composition and hierarchy

| Goal | Chart | Roles | Good options |
|---|---|---|---|
| Shares of a whole | **Pie Chart** | X = category (counts) | **Donut hole** (0 = pie, 0.5 = thin ring) |
| Changing composition over time | **Area Chart** / **Stacked Bar Chart** / **Streamgraph** | X = time/category, Y = value, Color by = part | Area curve shape, stack; Streamgraph needs numeric X |
| Parts of a whole in a grid | **Waffle Chart** | X = category; optional Y = count/weight | — |
| Hierarchy / nested share | **Sunburst** / **Treemap** | X = main category; optional Color by = subcategory | Interactions zoom in the preview |
| Flow between categories | **Mosaic Plot** | X = column variable, Y = row variable | — |
| Two-way share | **Marimekko Chart** | X = column category, Color by = segment, optional Y = value | — |
| Increases and decreases to a total | **Waterfall Chart** | X = category, Y = value | — |

## Multivariate and matrices

- **Heatmap** — X category, Y category; each cell is coloured by the count of
  rows with that pair of categories.
- **Correlation Heatmap** — tick the numeric variables; shows the Pearson
  correlation matrix.
- **Correlogram** — tick numeric variables; pairwise scatter + histogram +
  correlation.
- **Scatterplot Matrix (SPLOM)** — tick at least 2 numeric variables.
- **Parallel Coordinates** — tick numeric variables; one line per case.
- **Parallel Categories** — tick categorical variables; ribbons show
  combinations.
- **Radar / Spider Chart** (listed under Comparison in the chart picker) — tick
  numeric variables (one spoke per variable, showing group means); use
  **Color by** for one shape per group.

## Clinical and diagnostic charts

| Goal | Chart | Roles | Options / note |
|---|---|---|---|
| Kaplan–Meier survival curves | **Kaplan-Meier Plot** | X = Time, Y = Event (1 = event, 0 = censored), optional Color by = Group | **95% CI band**, **Censoring marks**; groups add a log-rank test |
| Compare two ROC curves | **ROC Comparison** | X = Score A, Z = Score B, Y = Outcome (2 values) | DeLong test of AUC difference |
| Single ROC curve | **ROC Curve** | X = Test score, Y = Outcome (2 values) | The higher outcome value is positive |
| Confusion matrix | **Confusion Matrix** | X = Actual class, Y = Predicted class | Accuracy/kappa in the title |
| Threshold trade-offs | **Sensitivity-Specificity Plot** / **Precision-Recall Curve** | X = Test score, Y = Outcome (2 values) | Use for choosing a cut-off / rare positives |
| Calibration of a risk model | **Calibration Plot** | X = Predicted probability, Y = Outcome (2 values) | **Risk groups** (bins) |
| Clinical utility across thresholds | **Decision Curve** | X = Predicted risk (0–1), Y = Outcome (2 values) | **Highest threshold** |
| Pre-test to post-test probability | **Fagan Nomogram** | X = Test result (2 values), Y = Disease status (2 values) | **Pre-test probability** (blank = prevalence) |
| Agreement between two methods | **Bland-Altman Plot** | X = Method A, Y = Method B, optional Color by | **Difference as**: Absolute, Percentage of mean, Ratio (log scale) |
| Differential effect / omics | **Volcano Plot** | X = Effect, Y = p-value; optional Z = label | p threshold, effect threshold |
| Meta-analysis summary | **Forest Plot** | Y = Study label, X = Estimate, Y2 = Lower limit, Z = Upper limit | **No-effect line at** 0 or 1; use log X scale for ratio measures |
| Meta-analysis bias | **Meta-Analysis Funnel Plot**, **Galbraith Plot**, **Baujat Plot**, **Leave-One-Out Forest Plot** | X = Estimate, Y2 = Lower 95% limit, Z = Upper 95% limit; Y = Study label (required for Leave-One-Out Forest Plot, optional for the other three) | **Effect scale**: Difference or Ratio (log scale) |

## Quality / SPC charts

| Goal | Chart | Roles | Options |
|---|---|---|---|
| Individuals monitoring | **I-MR Chart** | Y = Measurement, optional X = order | — |
| Subgroup mean and range | **Xbar-R Chart** | Y = Measurement, X = Subgroup ID (each subgroup 2–10 values) | — |
| Subgroup mean and SD (larger n) | **Xbar-S Chart** | Y = Measurement, X = Subgroup ID | — |
| Proportion defective | **P Chart** | Y = Defective count, Y2 = Sample size, optional X = Sample label | — |
| Number defective (constant n) | **NP Chart** | Y = Number defective, Y2 = Sample size (constant) | — |
| Defect count | **C Chart** | Y = Number of defects, optional X = Unit/order | — |
| Defects per unit | **U Chart** | Y = Defect count, Y2 = Units inspected, optional X = sample label/order | — |
| Small persistent shifts (weighted average) | **EWMA Chart** | Y = Measurement, optional X = Order by | λ and L |
| Small sustained shifts (cumulative sum) | **CUSUM Chart** | Y = Measurement, optional X = Order by | Slack k, decision interval h |
| Process capability with specs | **Capability Histogram** | X = Measurement | **Lower spec (LSL)**, **Upper spec (USL)**, Bins |
| Tolerance interval with CI | **Tolerance Interval Plot** | X = Measurement | Coverage, confidence, interval sides, bins |
| Defect Pareto | **Pareto Chart** | X = defect category | — |

For formal tests behind these charts, use **Analyze → Quality & SPC**
([Quality control and design of experiments](19-quality-control-and-doe.md)).

## Saving and exporting your figure

- **Publication figure** — print sizing, dpi, typeface and text size; save
  PNG/SVG/JPEG or **Add to report**.
- **Export ▾** — PNG, JPEG, SVG at 1×–4×, **Export as HTML**, **Download
  CSV**, **Copy Python code**.
- **Add to report** — keeps the figure in the Report builder with its own
  caption and width.

Graph Builder remembers the dataset, chart, roles and options you set, so the
chart is restored when you return.

Next article: [22. Common study workflows](22-common-workflows.md).
