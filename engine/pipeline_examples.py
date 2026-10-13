"""Bundled preset pipelines for the Pipelines gallery.

Each preset is a ready-to-run pipeline (a starting dataset + ordered steps) that
demonstrates a common workflow. The gallery lets a user load one into the editor,
review it, and run or save it. Validated by ``tests_auto/test_automation.py``
(every preset must run with no failing step).
"""

from __future__ import annotations

_IRIS_NUM = ["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"]

PIPELINE_EXAMPLES: list[dict] = [
    {
        "id": "descriptive_report",
        "title": "Descriptive report",
        "description": "Summarise every variable, test normality, and show a table.",
        "category": "Descriptive",
        "dataset": "iris",
        "steps": [
            {"kind": "analysis", "test_id": "explore_summary", "title": "Summary",
             "params": {"variables": _IRIS_NUM}},
            {"kind": "analysis", "test_id": "shapiro_wilk", "title": "Normality (Sepal.Length)",
             "params": {"dv": "Sepal.Length"}},
            {"kind": "script", "language": "python", "title": "Table",
             "source": "table(data.describe().T.reset_index(), title='Numeric summary')"},
        ],
    },
    {
        "id": "compare_groups",
        "title": "Compare groups",
        "description": "ANOVA, its non-parametric alternative, and variance homogeneity.",
        "category": "Comparison",
        "dataset": "iris",
        "steps": [
            {"kind": "analysis", "test_id": "one_way_anova", "title": "One-way ANOVA",
             "params": {"dv": "Sepal.Length", "group": "Species"}},
            {"kind": "analysis", "test_id": "kruskal_wallis", "title": "Kruskal-Wallis",
             "params": {"dv": "Sepal.Length", "group": "Species"}},
            {"kind": "analysis", "test_id": "levene_test", "title": "Levene's test",
             "params": {"dv": "Sepal.Length", "group": "Species"}},
        ],
    },
    {
        "id": "clinical_comparison",
        "title": "Clinical comparison",
        "description": "Group means, a categorical association, and a logistic model.",
        "category": "Comparison",
        "dataset": "clinical_example",
        "steps": [
            {"kind": "analysis", "test_id": "independent_ttest", "title": "t-test",
             "params": {"dv": "score", "group": "group"}},
            {"kind": "analysis", "test_id": "chi_square_independence", "title": "Sex x response",
             "params": {"col1": "sex", "col2": "response"}},
            {"kind": "analysis", "test_id": "logistic_regression", "title": "Logistic model",
             "params": {"dv": "outcome", "predictor": "test_marker"}},
        ],
    },
    {
        "id": "regression_workflow",
        "title": "Regression workflow",
        "description": "Simple then multiple regression, with a scatter plot.",
        "category": "Regression",
        "dataset": "mtcars",
        "steps": [
            {"kind": "analysis", "test_id": "simple_linear_regression", "title": "Simple (mpg ~ wt)",
             "params": {"dv": "mpg", "predictor": "wt"}},
            {"kind": "analysis", "test_id": "multiple_linear_regression", "title": "Multiple",
             "params": {"dv": "mpg", "predictors": ["wt", "hp", "disp"]}},
            {"kind": "script", "language": "python", "title": "Scatter",
             "source": "figure(px.scatter(data, x='wt', y='mpg', trendline='ols', title='mpg vs wt'), title='mpg vs wt')"},
        ],
    },
    {
        "id": "correlation_pca",
        "title": "Correlation & PCA",
        "description": "Correlation matrix, principal components, and clustering.",
        "category": "Regression",
        "dataset": "iris",
        "steps": [
            {"kind": "analysis", "test_id": "explore_corr_matrix", "title": "Correlations",
             "params": {"variables": _IRIS_NUM}},
            {"kind": "analysis", "test_id": "pca", "title": "PCA",
             "params": {"variables": _IRIS_NUM, "n_components": 2}},
            {"kind": "analysis", "test_id": "cluster_analysis", "title": "K-means",
             "params": {"variables": _IRIS_NUM, "k": 3}},
        ],
    },
    {
        "id": "correlation_report",
        "title": "Correlation report",
        "description": "Pearson, Spearman, and a correlation matrix.",
        "category": "Descriptive",
        "dataset": "mtcars",
        "steps": [
            {"kind": "analysis", "test_id": "pearson_correlation", "title": "Pearson (mpg, wt)",
             "params": {"x_col": "mpg", "y_col": "wt"}},
            {"kind": "analysis", "test_id": "spearman_correlation", "title": "Spearman (mpg, hp)",
             "params": {"x_col": "mpg", "y_col": "hp"}},
            {"kind": "analysis", "test_id": "explore_corr_matrix", "title": "Matrix",
             "params": {"variables": ["mpg", "wt", "hp", "disp"]}},
        ],
    },
    {
        "id": "spc_control_report",
        "title": "SPC control report",
        "description": "X-bar/R chart, individuals chart, and process capability.",
        "category": "Quality & SPC",
        "dataset": "spc_subgroups",
        "steps": [
            {"kind": "analysis", "test_id": "quality_xbar_r", "title": "X-bar/R",
             "params": {"measure": "measurement", "subgroup": "subgroup"}},
            {"kind": "analysis", "test_id": "quality_imr", "title": "I-MR",
             "params": {"measure": "measurement"}},
            {"kind": "analysis", "test_id": "quality_capability", "title": "Capability",
             "params": {"measure": "measurement", "subgroup": "subgroup",
                        "lsl": 45, "usl": 65, "target": 55}},
        ],
    },
    {
        "id": "gage_study",
        "title": "Gage R&R study",
        "description": "Measurement-system analysis on a part x operator design.",
        "category": "Quality & SPC",
        "dataset": "gage_rr",
        "steps": [
            {"kind": "analysis", "test_id": "quality_gage_rr", "title": "Gage R&R",
             "params": {"part": "part", "operator": "operator", "measurement": "measurement"}},
        ],
    },
    {
        "id": "doe_factorial",
        "title": "DOE: factorial analysis",
        "description": "Main effects and interactions from a 2^3 design.",
        "category": "Design of experiments",
        "dataset": "doe_factorial",
        "steps": [
            {"kind": "analysis", "test_id": "quality_factorial", "title": "Factorial",
             "params": {"response": "response", "factors": ["A", "B", "C"]}},
            {"kind": "script", "language": "python", "title": "Main effects",
             "source": "table(data.groupby('A')['response'].mean().reset_index(), title='Mean response by A')"},
        ],
    },
    {
        "id": "doe_rsm",
        "title": "DOE: response surface",
        "description": "Quadratic surface fit and optimum location.",
        "category": "Design of experiments",
        "dataset": "doe_rsm",
        "steps": [
            {"kind": "analysis", "test_id": "quality_rsm", "title": "RSM",
             "params": {"response": "response", "factors": ["A", "B"]}},
        ],
    },
    {
        "id": "survival_report",
        "title": "Survival report",
        "description": "Kaplan-Meier curves, log-rank test, and a Cox model.",
        "category": "Survival",
        "dataset": "veteran",
        "steps": [
            {"kind": "analysis", "test_id": "kaplan_meier", "title": "Kaplan-Meier",
             "params": {"time_col": "time", "event_col": "status", "group": "trt"}},
            {"kind": "analysis", "test_id": "log_rank", "title": "Log-rank",
             "params": {"time_col": "time", "event_col": "status", "group": "trt"}},
            {"kind": "analysis", "test_id": "cox_regression", "title": "Cox model",
             "params": {"time_col": "time", "event_col": "status", "predictor": "age"}},
        ],
    },
    {
        "id": "clean_then_analyse",
        "title": "Clean, then analyse",
        "description": "Standardise on a copy, then run ANOVA (source untouched).",
        "category": "Data prep",
        "dataset": "iris",
        "steps": [
            {"kind": "prep", "test_id": "prep_standardize", "title": "Standardise",
             "params": {"columns": ["Sepal.Length", "Sepal.Width"]}},
            {"kind": "analysis", "test_id": "one_way_anova", "title": "ANOVA (on the copy)",
             "params": {"dv": "Sepal.Length", "group": "Species"}},
            {"kind": "script", "language": "python", "title": "Head of cleaned data",
             "source": "table(data.head(), title='Standardised copy')"},
        ],
    },
]
