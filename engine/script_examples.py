"""Bundled example scripts for the Script editor.

Each entry doubles as documentation: they are short, runnable, and cover the
SDK surface (``data``, ``table``, ``figure``, ``analyze``, ``sql``, ``r_call``,
``save_dataset``). ``category`` groups them in the examples gallery; ``dataset``
is a recommended dataset id (the gallery can offer to switch to it).

Every example is validated against its recommended dataset by
``tests_auto/test_examples.py``.
"""

from __future__ import annotations

PYTHON_EXAMPLES: list[dict] = [
    # ── Getting started ─────────────────────────────────────────────────────
    {
        "id": "hello",
        "title": "Hello, scripting",
        "description": "A first script: text blocks and printed output.",
        "category": "Getting started",
        "language": "python",
        "dataset": None,
        "source": '''text("Hello from the Statistics Desktop script editor!")
info("`data` is the active dataset, `table()`/`figure()` emit blocks, "
     "`analyze()` runs any built-in test.")
for i in range(1, 4):
    print(f"printed line {i}")
''',
    },
    {
        "id": "inspect",
        "title": "Inspect a dataset",
        "description": "Shape, column types, and the first/last rows.",
        "category": "Getting started",
        "language": "python",
        "dataset": "iris",
        "source": '''info(f"{data.shape[0]} rows x {data.shape[1]} columns")
table(pd.DataFrame({"column": data.columns, "dtype": data.dtypes.astype(str).values}),
      title="Columns")
table(data.head(), title="First rows")
table(data.tail(3), title="Last rows")
''',
    },
    {
        "id": "session_info",
        "title": "Session & package versions",
        "description": "Provenance: the engine and library versions for a run.",
        "category": "Getting started",
        "language": "python",
        "dataset": None,
        "source": '''info("Record these versions alongside any reported result.")
pkgs = session()["packages"]
table({"package": list(pkgs.keys()), "version": list(pkgs.values())},
      title="Python packages")
''',
    },
    # ── Data wrangling ──────────────────────────────────────────────────────
    {
        "id": "filter_rows",
        "title": "Filter rows",
        "description": "Boolean indexing to subset observations.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''big = data[data["Sepal.Length"] >= 6.0]
info(f"{len(big)} of {len(data)} rows have sepal length >= 6")
table(big.head(10), title="Subset")
''',
    },
    {
        "id": "select_columns",
        "title": "Select columns",
        "description": "Keep or drop columns.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''subset = data[["Species", "Sepal.Length", "Petal.Length"]]
table(subset.head(), title="Selected columns")
''',
    },
    {
        "id": "sort_rows",
        "title": "Sort rows",
        "description": "Order by one or more columns.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''table(data.sort_values(["Species", "Sepal.Length"], ascending=[True, False]).head(10),
      title="Sorted by species, longest sepal first")
''',
    },
    {
        "id": "new_columns",
        "title": "Compute new columns",
        "description": "Vectorised arithmetic and assignment.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''d = data.copy()
d["sepal_ratio"] = d["Sepal.Length"] / d["Sepal.Width"]
d["petal_area"] = d["Petal.Length"] * d["Petal.Width"]
table(d.head(), title="Derived columns")
''',
    },
    {
        "id": "groupby_agg",
        "title": "Group & aggregate",
        "description": "groupby + multiple aggregations.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''summary = (
    data.groupby("Species")["Sepal.Length"]
    .agg(["count", "mean", "std", "min", "max"])
    .reset_index()
)
table(summary, title="Sepal length by species")
''',
    },
    {
        "id": "pivot_table",
        "title": "Pivot table",
        "description": "Reshape to a species x variable summary.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''pivot = data.pivot_table(
    index="Species",
    values=["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"],
    aggfunc="mean",
).reset_index()
table(pivot, title="Mean measurements by species")
''',
    },
    {
        "id": "missing_summary",
        "title": "Missing values",
        "description": "Count and drop missing data.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "nhanes",
        "source": '''miss = data.isnull().sum()
table(pd.DataFrame({"column": miss.index, "missing": miss.values}),
      title="Missing per column")
complete = data.dropna()
info(f"{len(complete)} complete rows of {len(data)}")
''',
    },
    {
        "id": "rename_and_types",
        "title": "Rename & cast",
        "description": "Rename columns and change dtypes.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''d = data.rename(columns={"Sepal.Length": "sepal_length"}).copy()
d["sepal_length"] = d["sepal_length"].astype(float)
table(d.dtypes.rename("dtype").reset_index(), title="Column types")
''',
    },
    {
        "id": "drop_duplicates",
        "title": "Remove duplicates",
        "description": "Detect and drop duplicate rows.",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "iris",
        "source": '''d = pd.concat([data, data.iloc[:5]], ignore_index=True)
info(f"Before: {len(d)} rows ({d.duplicated().sum()} duplicated)")
d = d.drop_duplicates()
info(f"After: {len(d)} rows")
''',
    },
    # ── Descriptives ────────────────────────────────────────────────────────
    {
        "id": "describe",
        "title": "Describe all variables",
        "description": "Count/mean/std/min/quartiles/max for numeric columns.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "iris",
        "source": '''table(data.describe().T.reset_index(), title="Numeric summary")
''',
    },
    {
        "id": "frequencies",
        "title": "Frequency table",
        "description": "Category counts and proportions.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "iris",
        "source": '''vc = data["Species"].value_counts().reset_index()
vc.columns = ["Species", "count"]
vc["percent"] = (100 * vc["count"] / vc["count"].sum()).round(1)
table(vc, title="Species frequencies")
''',
    },
    {
        "id": "correlation_matrix",
        "title": "Correlation matrix",
        "description": "Pairwise Pearson correlations.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "mtcars",
        "source": '''num = data.select_dtypes("number")
corr = num.corr().round(3).reset_index()
table(corr, title="Correlation matrix")
''',
    },
    {
        "id": "skew_kurtosis",
        "title": "Skewness & kurtosis",
        "description": "Shape diagnostics for every numeric column.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "mtcars",
        "source": '''num = data.select_dtypes("number")
table(pd.DataFrame({"variable": num.columns,
                    "skew": num.skew().values,
                    "kurtosis": num.kurtosis().values}),
      title="Distribution shape")
''',
    },
    {
        "id": "percentiles",
        "title": "Percentiles",
        "description": "Custom quantiles across numeric columns.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "mtcars",
        "source": '''num = data.select_dtypes("number")
qs = [0.05, 0.25, 0.5, 0.75, 0.95]
table(num.quantile(qs).T.reset_index(), title="Percentiles")
''',
    },
    # ── Visualization ───────────────────────────────────────────────────────
    {
        "id": "plotly_scatter",
        "title": "Scatter (plotly)",
        "description": "Interactive scatter coloured by group.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''figure(
    px.scatter(data, x="Sepal.Length", y="Petal.Length", color="Species",
               title="Iris: sepal vs petal length"),
    title="Iris scatter",
)
''',
    },
    {
        "id": "plotly_histogram",
        "title": "Histogram (plotly)",
        "description": "Distribution of a numeric variable.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''figure(px.histogram(data, x="Sepal.Length", nbins=20,
                     title="Sepal length distribution"),
       title="Histogram")
''',
    },
    {
        "id": "plotly_box_by_group",
        "title": "Box plot by group (plotly)",
        "description": "Compare distributions across categories.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''figure(px.box(data, x="Species", y="Sepal.Length", color="Species",
                title="Sepal length by species"),
       title="Box plot")
''',
    },
    {
        "id": "plotly_line",
        "title": "Line chart (plotly)",
        "description": "A run chart over the observation index.",
        "category": "Visualization",
        "language": "python",
        "dataset": "spc_individuals",
        "source": '''figure(px.line(data, x="observation", y="measurement",
                    title="Measurements over time"),
       title="Run chart")
''',
    },
    {
        "id": "plotly_bar",
        "title": "Bar chart (plotly)",
        "description": "Counts per category.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''counts = data["Species"].value_counts().reset_index()
counts.columns = ["Species", "count"]
figure(px.bar(counts, x="Species", y="count", color="Species", title="Counts"),
       title="Bar chart")
''',
    },
    {
        "id": "matplotlib_hist",
        "title": "Matplotlib figure",
        "description": "Build with matplotlib; converted automatically.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''fig, ax = plt.subplots(figsize=(6, 4))
ax.hist(data["Sepal.Length"], bins=15, color="#4da3ff", edgecolor="white")
ax.set_xlabel("Sepal length")
ax.set_ylabel("Count")
ax.set_title("Sepal length distribution")
figure(fig, title="Histogram")
''',
    },
    {
        "id": "matplotlib_subplots",
        "title": "Matplotlib subplots",
        "description": "A two-panel figure.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''fig, axes = plt.subplots(1, 2, figsize=(9, 3.5))
axes[0].hist(data["Sepal.Length"], bins=15, color="#4da3ff")
axes[0].set_title("Sepal length")
axes[1].scatter(data["Sepal.Length"], data["Petal.Length"], s=12, color="#8a7bff")
axes[1].set_title("Sepal vs petal")
figure(fig, title="Two panels")
''',
    },
    # ── Hypothesis tests ────────────────────────────────────────────────────
    {
        "id": "independent_ttest",
        "title": "Independent t-test",
        "description": "Compare two group means (Student's t).",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("independent_ttest", data=data, dv="Sepal.Length", group="Species")
''',
    },
    {
        "id": "one_sample_ttest",
        "title": "One-sample t-test",
        "description": "Test a mean against a reference value.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("one_sample_ttest", data=data, dv="Sepal.Length", mu=5.8)
''',
    },
    {
        "id": "paired_ttest",
        "title": "Paired t-test",
        "description": "Compare two measurements on the same units.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("paired_ttest", data=data, dv1="Sepal.Length", dv2="Petal.Length")
''',
    },
    {
        "id": "one_way_anova",
        "title": "One-way ANOVA",
        "description": "Compare means across 3+ groups.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("one_way_anova", data=data, dv="Sepal.Length", group="Species")
''',
    },
    {
        "id": "kruskal_wallis",
        "title": "Kruskal-Wallis",
        "description": "Non-parametric alternative to one-way ANOVA.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("kruskal_wallis", data=data, dv="Sepal.Length", group="Species")
''',
    },
    {
        "id": "mann_whitney",
        "title": "Mann-Whitney U",
        "description": "Non-parametric two-group comparison.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("mann_whitney", data=data, dv="Sepal.Length", group="Species")
''',
    },
    {
        "id": "wilcoxon_paired",
        "title": "Wilcoxon signed-rank",
        "description": "Non-parametric paired comparison.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("wilcoxon_paired", data=data, dv1="Sepal.Length", dv2="Petal.Length")
''',
    },
    {
        "id": "chi_square_independence",
        "title": "Chi-square independence",
        "description": "Association between two categorical variables.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "clinical_example",
        "source": '''analyze("chi_square_independence", data=data, col1="sex", col2="response")
''',
    },
    {
        "id": "shapiro_wilk",
        "title": "Shapiro-Wilk normality",
        "description": "Test whether a variable is normally distributed.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("shapiro_wilk", data=data, dv="Sepal.Length")
''',
    },
    {
        "id": "levene_test",
        "title": "Levene's test",
        "description": "Homogeneity of variance across groups.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("levene_test", data=data, dv="Sepal.Length", group="Species")
''',
    },
    {
        "id": "correlation_pearson",
        "title": "Pearson correlation",
        "description": "Linear association between two variables.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "mtcars",
        "source": '''analyze("pearson_correlation", data=data, x_col="mpg", y_col="wt")
''',
    },
    {
        "id": "correlation_spearman",
        "title": "Spearman correlation",
        "description": "Rank-based (monotonic) association.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "mtcars",
        "source": '''analyze("spearman_correlation", data=data, x_col="mpg", y_col="hp")
''',
    },
    {
        "id": "tost_equivalence",
        "title": "Equivalence (TOST)",
        "description": "Test two groups for equivalence within a margin.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("tost_equivalence", data=data, dv="Sepal.Length", group="Species", delta=0.5)
''',
    },
    {
        "id": "one_sample_proportion",
        "title": "One-sample proportion",
        "description": "Test an observed proportion against p0.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "clinical_example",
        "source": '''analyze("one_sample_proportion", data=data, dv="response",
        success="Success", p0=0.5)
''',
    },
    {
        "id": "two_sample_proportion",
        "title": "Two-sample proportion",
        "description": "Compare response rates between two groups.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "clinical_example",
        "source": '''analyze("two_sample_proportion", data=data, dv="response", group="sex",
        success="Success")
''',
    },
    # ── Regression & models ─────────────────────────────────────────────────
    {
        "id": "simple_regression",
        "title": "Simple linear regression",
        "description": "One predictor, with diagnostics.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "mtcars",
        "source": '''analyze("simple_linear_regression", data=data, dv="mpg", predictor="wt")
''',
    },
    {
        "id": "multiple_regression",
        "title": "Multiple linear regression",
        "description": "Several predictors at once.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "mtcars",
        "source": '''analyze("multiple_linear_regression", data=data, dv="mpg",
        predictors=["wt", "hp", "disp"])
''',
    },
    {
        "id": "logistic_regression",
        "title": "Logistic regression",
        "description": "Binary outcome from a continuous predictor.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "pima_diabetes",
        "source": '''analyze("logistic_regression", data=data, dv="outcome", predictor="glucose")
''',
    },
    {
        "id": "ancova",
        "title": "ANCOVA",
        "description": "Group comparison adjusting for a covariate.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "clinical_example",
        "source": '''analyze("ancova", data=data, dv="score", group="group", covariate="age")
''',
    },
    {
        "id": "manova",
        "title": "MANOVA",
        "description": "Several outcomes compared across groups.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("manova", data=data, group="Species",
        variables=["Sepal.Length", "Petal.Length", "Petal.Width"])
''',
    },
    {
        "id": "poisson_regression",
        "title": "Poisson regression",
        "description": "Count outcome from a predictor.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "mtcars",
        "source": '''analyze("poisson_regression", data=data, dv="carb", predictor="wt")
''',
    },
    {
        "id": "pca",
        "title": "Principal components (PCA)",
        "description": "Reduce correlated variables to components.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("pca", data=data, n_components=2,
        variables=["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"])
''',
    },
    {
        "id": "cluster_analysis",
        "title": "Cluster analysis",
        "description": "K-means on numeric variables.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("cluster_analysis", data=data, k=3,
        variables=["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"])
''',
    },
    {
        "id": "discriminant_analysis",
        "title": "Discriminant analysis",
        "description": "Classify groups from numeric predictors.",
        "category": "Regression & models",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("discriminant_analysis", data=data, dv="Species",
        predictors=["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"])
''',
    },
    # ── Quality & SPC ───────────────────────────────────────────────────────
    {
        "id": "xbar_r_chart",
        "title": "X-bar / R control chart",
        "description": "Shewhart chart for subgrouped measurements.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_subgroups",
        "source": '''analyze("quality_xbar_r", data=data, measure="measurement", subgroup="subgroup")
''',
    },
    {
        "id": "xbar_s_chart",
        "title": "X-bar / S control chart",
        "description": "Use S when subgroup size is larger.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_subgroups",
        "source": '''analyze("quality_xbar_s", data=data, measure="measurement", subgroup="subgroup")
''',
    },
    {
        "id": "imr_chart",
        "title": "Individuals & moving range",
        "description": "I-MR chart for one measurement per time point.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_individuals",
        "source": '''analyze("quality_imr", data=data, measure="measurement")
''',
    },
    {
        "id": "ewma_chart",
        "title": "EWMA chart",
        "description": "Exponentially weighted moving average control chart.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_individuals",
        "source": '''analyze("quality_ewma", data=data, measure="measurement", lam=0.2, L=3)
''',
    },
    {
        "id": "cusum_chart",
        "title": "CUSUM chart",
        "description": "Cumulative sum chart for small shifts.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_individuals",
        "source": '''analyze("quality_cusum", data=data, measure="measurement")
''',
    },
    {
        "id": "capability",
        "title": "Process capability",
        "description": "Cp/Cpk/Pp/Ppk against specification limits.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_subgroups",
        "source": '''analyze("quality_capability", data=data, measure="measurement", subgroup="subgroup",
        lsl=45, usl=65, target=55)
''',
    },
    {
        "id": "pareto_chart",
        "title": "Pareto chart",
        "description": "Rank categories by frequency (80/20 view).",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "clinical_example",
        "source": '''analyze("quality_pareto", data=data, category="site")
''',
    },
    {
        "id": "p_chart",
        "title": "p-chart (attributes)",
        "description": "Proportion-defective chart with varying batch size.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_attribute",
        "source": '''analyze("quality_p_chart", data=data, defectives="defectives", size_col="size")
''',
    },
    {
        "id": "gage_rr",
        "title": "Gage R&R",
        "description": "Measurement-system analysis (repeatability & reproducibility).",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "gage_rr",
        "source": '''analyze("quality_gage_rr", data=data, part="part", operator="operator",
        measurement="measurement")
''',
    },
    {
        "id": "gage_linearity",
        "title": "Gage linearity & bias",
        "description": "Check a gauge against reference values.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "gage_linearity",
        "source": '''analyze("quality_gage_linearity", data=data, reference="reference", measurement="measurement")
''',
    },
    {
        "id": "attribute_agreement",
        "title": "Attribute agreement",
        "description": "Agreement among appraisers against a standard.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "attribute_agreement",
        "source": '''analyze("quality_attribute_agreement", data=data, item="item",
        appraisers=["appraiser1", "appraiser2", "appraiser3"], standard="standard")
''',
    },
    {
        "id": "multivariate_spc",
        "title": "Multivariate SPC (T² / MEWMA)",
        "description": "Hotelling T² and MEWMA charts for several variables.",
        "category": "Quality & SPC",
        "language": "python",
        "dataset": "spc_multivariate",
        "source": '''analyze("quality_hotelling_t2_chart", data=data,
        variables=["length", "width", "thickness"])
analyze("quality_mewma", data=data, variables=["length", "width", "thickness"])
''',
    },
    {
        "id": "factorial_design",
        "title": "Factorial design analysis",
        "description": "Main effects and interactions from a 2³ design.",
        "category": "Design of experiments",
        "language": "python",
        "dataset": "doe_factorial",
        "source": '''analyze("quality_factorial", data=data, response="response", factors=["A", "B", "C"])
''',
    },
    {
        "id": "response_surface",
        "title": "Response surface (RSM)",
        "description": "Fit a quadratic surface and locate the optimum.",
        "category": "Design of experiments",
        "language": "python",
        "dataset": "doe_rsm",
        "source": '''analyze("quality_rsm", data=data, response="response", factors=["A", "B"])
''',
    },
    # ── Survival & clinical ─────────────────────────────────────────────────
    {
        "id": "kaplan_meier",
        "title": "Kaplan-Meier curves",
        "description": "Survival curves by group with a risk table.",
        "category": "Survival & clinical",
        "language": "python",
        "dataset": "veteran",
        "source": '''analyze("kaplan_meier", data=data, time_col="time", event_col="status", group="trt")
''',
    },
    {
        "id": "cox_regression",
        "title": "Cox proportional hazards",
        "description": "Hazard ratios from a survival model.",
        "category": "Survival & clinical",
        "language": "python",
        "dataset": "veteran",
        "source": '''analyze("cox_regression", data=data, time_col="time", event_col="status",
        predictor="age")
''',
    },
    {
        "id": "log_rank",
        "title": "Log-rank test",
        "description": "Compare survival between two groups.",
        "category": "Survival & clinical",
        "language": "python",
        "dataset": "veteran",
        "source": '''analyze("log_rank", data=data, time_col="time", event_col="status", group="trt")
''',
    },
    # ── Advanced (R-backed) ─────────────────────────────────────────────────
    {
        "id": "mixed_model",
        "title": "Linear mixed model (R)",
        "description": "Random intercepts via lme4 through the R bridge.",
        "category": "Advanced (R-backed)",
        "language": "python",
        "dataset": "sleepstudy",
        "source": '''analyze("r_linear_mixed", data=data, y="Reaction",
        fixed=["Days"], group=["Subject"])
''',
    },
    {
        "id": "exploratory_factor",
        "title": "Exploratory factor analysis (R)",
        "description": "Factor structure of a 9-item scale (psych).",
        "category": "Advanced (R-backed)",
        "language": "python",
        "dataset": "holzinger_swineford",
        "source": '''analyze("r_efa", data=data,
        variables=["x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "x9"],
        nfactors=3)
''',
    },
    {
        "id": "cox_assumptions",
        "title": "Cox PH assumptions (R)",
        "description": "Schoenfeld residual checks for a Cox model.",
        "category": "Advanced (R-backed)",
        "language": "python",
        "dataset": "lung",
        "source": '''analyze("r_cox_assumptions", data=data, time="time", status="status",
        predictors=["age", "sex"])
''',
    },
    {
        "id": "r_bridge",
        "title": "Call R directly",
        "description": "Reuse the bundled R runtime through r_call().",
        "category": "Advanced (R-backed)",
        "language": "python",
        "dataset": None,
        "source": '''info("R is reachable from scripts through r_call().")
packages = r_call("packages").get("packages", {})
names = list(packages.keys())[:12]
table({"package": names, "version": [packages[n] for n in names]},
      title="First 12 bundled R packages")
''',
    },
    # ── SQL ─────────────────────────────────────────────────────────────────
    {
        "id": "sql_groupby",
        "title": "SQL: group & aggregate",
        "description": "DuckDB over the active dataset (`data`).",
        "category": "SQL",
        "language": "python",
        "dataset": "iris",
        "source": '''result = sql(
    'SELECT Species, '
    'AVG("Sepal.Length") AS mean_sepal, '
    'AVG("Petal.Length") AS mean_petal, '
    'COUNT(*) AS n '
    'FROM data GROUP BY Species ORDER BY mean_sepal DESC'
)
table(result, title="Means by species (SQL)")
''',
    },
    {
        "id": "sql_window",
        "title": "SQL: window functions",
        "description": "Rank rows within each group.",
        "category": "SQL",
        "language": "python",
        "dataset": "iris",
        "source": '''result = sql(
    'SELECT Species, "Sepal.Length", '
    'ROW_NUMBER() OVER (PARTITION BY Species ORDER BY "Sepal.Length" DESC) AS rn '
    'FROM data ORDER BY Species, rn LIMIT 12'
)
table(result, title="Top sepal lengths per species")
''',
    },
    {
        "id": "sql_join",
        "title": "SQL: join with a CTE",
        "description": "Join the dataset to a per-group summary.",
        "category": "SQL",
        "language": "python",
        "dataset": "iris",
        "source": '''result = sql(
    'WITH m AS (SELECT Species, AVG("Sepal.Length") AS mean_len FROM data GROUP BY Species) '
    'SELECT d.Species, d."Sepal.Length", m.mean_len '
    'FROM data d JOIN m USING (Species) ORDER BY d.Species LIMIT 10'
)
table(result, title="Rows joined to per-species means")
''',
    },
    # ── Workflow & reproducibility ──────────────────────────────────────────
    {
        "id": "save_dataset",
        "title": "Save a new dataset",
        "description": "Hand a derived table back to the app's Data page.",
        "category": "Workflow & reproducibility",
        "language": "python",
        "dataset": "iris",
        "source": '''clean = data.dropna()
save_dataset("iris_clean", clean)
info(f"Saved iris_clean with {len(clean)} rows - open it from the Data page.")
''',
    },
    {
        "id": "analyze_and_save",
        "title": "Analyse, then save the summary",
        "description": "Run a test and persist its group means as a dataset.",
        "category": "Workflow & reproducibility",
        "language": "python",
        "dataset": "iris",
        "source": '''analyze("one_way_anova", data=data, dv="Sepal.Length", group="Species")
means = data.groupby("Species")["Sepal.Length"].agg(["mean", "std", "count"]).reset_index()
save_dataset("iris_group_means", means)
''',
    },
    {
        "id": "loop_analyses",
        "title": "Loop over several analyses",
        "description": "Batch a normality check across variables.",
        "category": "Workflow & reproducibility",
        "language": "python",
        "dataset": "iris",
        "source": '''for col in ["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"]:
    info(f"Shapiro-Wilk: {col}")
    analyze("shapiro_wilk", data=data, dv=col)
''',
    },
    {
        "id": "scatter_matrix",
        "title": "Scatter matrix (plotly)",
        "description": "All pairwise scatterplots in one figure.",
        "category": "Visualization",
        "language": "python",
        "dataset": "iris",
        "source": '''figure(
    px.scatter_matrix(
        data,
        dimensions=["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"],
        color="Species",
    ),
    title="Scatter matrix",
)
''',
    },
    {
        "id": "heatmap_corr",
        "title": "Correlation heatmap (plotly)",
        "description": "A correlation matrix as a heatmap.",
        "category": "Visualization",
        "language": "python",
        "dataset": "mtcars",
        "source": '''corr = data.select_dtypes("number").corr()
figure(
    px.imshow(corr, text_auto=".2f", color_continuous_scale="RdBu_r",
              zmin=-1, zmax=1, title="Correlation heatmap"),
    title="Correlation heatmap",
)
''',
    },
    {
        "id": "describe_by_group",
        "title": "Describe by group",
        "description": "Per-group summary statistics.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "iris",
        "source": '''table(
    data.groupby("Species")["Sepal.Length"].describe().reset_index(),
    title="Sepal length by species",
)
''',
    },
    {
        "id": "crosstab",
        "title": "Cross-tabulation",
        "description": "Counts of two categorical variables with margins.",
        "category": "Descriptives",
        "language": "python",
        "dataset": "clinical_example",
        "source": '''ct = pd.crosstab(data["sex"], data["response"], margins=True)
table(ct.reset_index(), title="Sex x response")
''',
    },
    {
        "id": "apply_function",
        "title": "Apply a function to columns",
        "description": "Column-wise summary with .apply().",
        "category": "Data wrangling",
        "language": "python",
        "dataset": "mtcars",
        "source": '''num = data.select_dtypes("number")
summary = pd.DataFrame({
    "variable": num.columns,
    "range": num.apply(lambda s: s.max() - s.min()).values,
    "iqr": num.apply(lambda s: s.quantile(0.75) - s.quantile(0.25)).values,
})
table(summary, title="Column spread")
''',
    },
    {
        "id": "filter_and_analyze",
        "title": "Filter, then analyse",
        "description": "Run a built-in test on a filtered subset.",
        "category": "Workflow & reproducibility",
        "language": "python",
        "dataset": "iris",
        "source": '''sub = data[data["Species"].isin(["setosa", "versicolor"])]
info(f"Analysing {len(sub)} rows (two species)")
analyze("independent_ttest", data=sub, dv="Sepal.Length", group="Species")
''',
    },
    {
        "id": "normality_battery",
        "title": "Normality battery",
        "description": "Three normality tests on one variable.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "iris",
        "source": '''for test in ["shapiro_wilk", "anderson_darling", "dagostino"]:
    info(f"Test: {test}")
    analyze(test, data=data, dv="Sepal.Length")
''',
    },
    {
        "id": "kendall_tau",
        "title": "Kendall's tau",
        "description": "Rank correlation robust to ties.",
        "category": "Hypothesis tests",
        "language": "python",
        "dataset": "mtcars",
        "source": '''analyze("kendall_tau_b", data=data, x_col="mpg", y_col="hp")
''',
    },
    {
        "id": "summarize_then_save",
        "title": "Summarise, then save",
        "description": "Aggregate and persist the result as a dataset.",
        "category": "Workflow & reproducibility",
        "language": "python",
        "dataset": "iris",
        "source": '''summary = data.groupby("Species").agg(
    mean_sepal=("Sepal.Length", "mean"),
    mean_petal=("Petal.Length", "mean"),
    n=("Sepal.Length", "size"),
).reset_index()
table(summary, title="Species summary")
save_dataset("iris_species_summary", summary)
''',
    },
]

# R examples live in a sibling module so both languages stay maintainable.
from script_examples_r import R_EXAMPLES  # noqa: E402

EXAMPLES: list[dict] = PYTHON_EXAMPLES + R_EXAMPLES
