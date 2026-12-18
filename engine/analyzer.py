"""Analysis dispatch: test registry (with dialog specs) + /api/analyze handling.

Results are cached keyed by (test_id, dataset_id, dataset version, params),
so identical re-runs are instant.
"""

from __future__ import annotations

import json
import threading
from collections import OrderedDict

from results import error_result, success as success_block, warning as warning_block
import cancellation
import case_state
import checklists
import bayes_toggle
import compute_functions as _compute_functions
import model_aliases
import guardrails
import provenance
import grouping
from concurrency import DATA_RW
from tests.agreement import (
    bland_altman,
    cohens_kappa,
    fleiss_kappa,
    gwets_ac1,
    icc,
    intra_rater_reliability,
    krippendorff_alpha,
    sem_mdc,
    weighted_kappa,
)
from tests.method_compare import (
    deming_regression,
    lins_concordance,
    passing_bablok,
)
from tests.categorical import (
    barnard_exact_test,
    binomial_test,
    boschloo_exact_test,
    chi_square_2x2,
    chi_square_gof,
    chi_square_independence,
    cmh_test,
    cochrans_q,
    fisher_exact_test,
    g_test_gof,
    mcnemar_test,
    multinomial_test,
    one_sample_proportion,
    poisson_gof,
    stuart_maxwell,
    two_sample_proportion,
)
from tests.nonparametric import (
    brunner_munzel,
    friedman,
    jonckheere_terpstra,
    kruskal_wallis,
    mann_kendall,
    mann_whitney,
    moods_median,
    one_sample_wilcoxon,
    page_test,
    permutation_manova,
    permutation_test,
    sign_test_one_sample,
    sign_test_paired,
    two_sample_ks,
    wilcoxon_paired,
)
from tests.parametric import (
    ancova,
    f_test_variances,
    hotelling_t2,
    independent_ttest,
    manova,
    mixed_anova,
    non_inferiority,
    one_sample_ttest,
    one_sample_z_test,
    one_way_anova,
    paired_ttest,
    prediction_interval,
    repeated_measures_anova,
    tost_equivalence,
    two_way_anova,
    welch_anova,
    welch_ttest,
    yuen_ttest,
)
from tests.posthoc import posthoc_between, posthoc_repeated
from tests.diagnostics import (
    adf,
    anderson_darling,
    bartlett_sphericity,
    bartlett_test,
    breusch_godfrey,
    breusch_pagan,
    brown_forsythe,
    chi2_variance,
    chow_test,
    cochran_c,
    condition_index,
    cooks_distance,
    dagostino,
    dfbetas,
    dffits,
    durbin_watson,
    fligner_killeen,
    grubbs,
    iqr_outliers,
    jarque_bera,
    kpss,
    ks_normality,
    levene_test,
    leverage,
    ljung_box,
    mahalanobis,
    mauchly_sphericity,
    mardia,
    pettitt,
    rainbow_test,
    reset_test,
    robust_outliers_mcd,
    rosner,
    shapiro_wilk,
    tolerance,
    transformation_explorer,
    vif,
    von_neumann,
    white_test,
)
from tests.misc import (
    bootstrap_ci,
    discriminant_analysis,
    hierarchical_clustering,
    kaplan_meier,
    likelihood_ratio,
    log_rank,
    parametric_survival,
    pca_analysis,
    cluster_analysis,
    roc_curve,
    runs_test,
    sensitivity_specificity,
)
from tests.factor import factor_analysis
from tests.quality import (
    quality_attribute_agreement,
    quality_c_chart,
    quality_capability,
    quality_cusum,
    quality_ewma,
    quality_factorial,
    quality_gage_linearity,
    quality_gage_rr,
    quality_hotelling_t2_chart,
    quality_imr,
    quality_mewma,
    quality_np_chart,
    quality_p_chart,
    quality_pareto,
    quality_rsm,
    quality_u_chart,
    quality_xbar_r,
    quality_xbar_s,
)
from tests.preparation import (
    prep_aggregate,
    prep_bin,
    prep_compute,
    prep_drop_missing,
    prep_drop_vars,
    prep_dummy_code,
    prep_fill_missing,
    prep_filter,
    prep_math_transform,
    prep_merge,
    prep_missing_indicator,
    prep_missing_profile,
    prep_pivot_longer,
    prep_pivot_wider,
    prep_rank,
    prep_recode,
    prep_rename,
    prep_scale_range,
    prep_select_vars,
    prep_sort,
    prep_select_cases,
    prep_split_file,
    prep_standardize,
    prep_type_convert,
    prep_weight,
    prep_multiple_imputation,
    prep_draw_sample,
    prep_define_missing,
    prep_validate_data,
)
from tests.corr_extra import (
    canonical_correlation,
    distance_correlation,
    partial_correlation,
    semipartial_correlation,
)
from tests.effects import (
    effect_size_generalized_eta,
    effect_sizes_two_group,
)
from tests.exact import (
    bowker_test,
    breslow_day,
    cochran_armitage,
    fisher_freeman_halton,
    mcnemar_exact_test,
)
from tests.nonparam_extra import (
    ansari_bradley_test,
    cucconi_test,
    klotz_test,
    lepage_test,
    mood_scale_test,
)
from tests.extended_reg import (
    beta_regression,
    penalized_regression,
    quantile_regression,
    robust_regression,
    tobit_regression,
    zero_inflated_regression,
)
from tests.nonlinear import dose_response, nonlinear_curve_fit
from tests.timeseries import (
    arima_forecast,
    exponential_smoothing,
    seasonal_decomposition,
)
from tests.doe_extra import doe_desirability, taguchi_analysis
from tests.spc_ts_extra import (
    cross_correlation,
    quality_precontrol,
    quality_zone_chart,
    quality_short_run,
    spectral_analysis,
    tolerance_interval,
)
from tests.survival_extra import (
    actuarial_life_table,
    nelson_aalen,
    weighted_logrank,
)
from tests.regression import (
    calibration,
    cox_regression,
    hosmer_lemeshow,
    kendall_tau_b,
    logistic_regression,
    multinomial_logistic,
    multiple_linear_regression,
    negative_binomial_regression,
    ordinal_logistic,
    pearson_correlation,
    point_biserial,
    polynomial_regression,
    poisson_regression,
    simple_linear_regression,
    spearman_correlation,
)
from tests.explore import (
    explore_boxplot,
    explore_corr_matrix,
    explore_crosstab,
    explore_frequencies,
    explore_histogram,
    explore_missing,
    explore_numeric_bins,
    explore_qq,
    explore_scatter,
    explore_summary,
    explore_summary_by_group,
    explore_variable_overview,
    explore_violin,
)
from tests.tabulation import (
    tab_frequency,
    tab_relative_frequency,
    tab_cumulative_frequency,
    tab_pivot,
    tab_distribution_summary,
    tab_crosstab_2x2,
    tab_crosstab_rxc,
    tab_proportion,
    tab_diagnostic_accuracy,
    tab_agreement,
    tab_regression_coefficients,
    tab_anova,
    tab_effect_sizes,
    tab_odds_ratio,
    tab_outliers,
    tab_posthoc,
    tab_multiple_testing,
)

_CACHE_LOCK = threading.Lock()  # guards _RESULT_CACHE (analyses run concurrently)

ALPHA_OPT = {
    "name": "alpha", "label": "Alpha", "kind": "number",
    "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01,
}
RANK_METHOD_OPT = {"name": "method", "label": "p-value", "kind": "select", "default": "auto",
                   "options": [{"value": "auto", "label": "Exact when n < 50 and no ties (as R)"},
                               {"value": "exact", "label": "Exact"},
                               {"value": "asymptotic", "label": "Normal approximation (as SPSS)"}]}
TAILS_OPT = {
    "name": "tails", "label": "Alternative", "kind": "select", "default": "two",
    "options": [
        {"value": "two", "label": "Two-tailed"},
        {"value": "greater", "label": "Greater"},
        {"value": "less", "label": "Less"},
    ],
}
GROUP_LEVELS = [
    {"name": "group1", "label": "Group 1 level", "from": "group"},
    {"name": "group2", "label": "Group 2 level", "from": "group"},
]
DV_ROLE = {"name": "dv", "label": "Test variable", "kind": "variable",
           "numeric": True, "required": True}
GROUP_ROLE = {"name": "group", "label": "Grouping variable", "kind": "variable",
              "required": True}
VARIABLES_ROLE = {
    "name": "variables",
    "label": "Repeated-measure columns (3+)",
    "kind": "variables",
    "numeric": True,
    "required": True,
    "min": 3,
}
DV_MULTI_ROLE = {
    "name": "variables",
    "label": "Dependent variables (2+)",
    "kind": "variables",
    "numeric": True,
    "required": True,
    "min": 2,
}
CAT_ROLE = {
    "name": "dv",
    "label": "Categorical variable",
    "kind": "variable",
    "required": True,
}
BIN_ROLE_1 = {
    "name": "col1",
    "label": "Variable 1 (binary/categorical)",
    "kind": "variable",
    "required": True,
}
BIN_ROLE_2 = {
    "name": "col2",
    "label": "Variable 2 (binary/categorical)",
    "kind": "variable",
    "required": True,
}
SUCCESS_LEVEL = {
    "name": "success",
    "label": "Success category",
    "from": "dv",
}
BINARY_COLS_ROLE = {
    "name": "variables",
    "label": "Binary columns (2+)",
    "kind": "variables",
    "required": True,
    "min": 2,
}
RATER_COLS_ROLE = {
    "name": "variables",
    "label": "Rater columns (2+)",
    "kind": "variables",
    "required": True,
    "min": 2,
}
FLEISS_ROLE = {
    "name": "variables",
    "label": "Rater columns (3+)",
    "kind": "variables",
    "required": True,
    "min": 3,
}
NUM_X_ROLE = {
    "name": "x_col",
    "label": "Variable X",
    "kind": "variable",
    "numeric": True,
    "required": True,
}
NUM_Y_ROLE = {
    "name": "y_col",
    "label": "Variable Y",
    "kind": "variable",
    "numeric": True,
    "required": True,
}
PREDICTORS_ROLE = {
    "name": "predictors",
    "label": "Predictor columns (1+)",
    "kind": "variables",
    "numeric": True,
    "required": True,
    "min": 1,
}


def _diag(num=True, label=None, name="dv", min_vars=None):
    role = {
        "name": name,
        "label": label or "Variable",
        "kind": "variables" if min_vars else "variable",
        "required": True,
    }
    if num:
        role["numeric"] = True
    if min_vars:
        role["min"] = min_vars
    return role


DIAG_DV = {"name": "dv", "label": "Variable", "kind": "variable",
           "numeric": True, "required": True}
DIAG_GROUP = {"name": "group", "label": "Grouping variable", "kind": "variable",
              "required": True}
DIAG_DV_GROUP = [dict(DIAG_DV), dict(DIAG_GROUP)]
DIAG_PRED = {"name": "predictor", "label": "Predictor (X)", "kind": "variable",
             "numeric": True, "required": True}
DIAG_PREDS2 = {"name": "predictors", "label": "Predictors (2+)", "kind": "variables",
               "numeric": True, "required": True, "min": 2}
DIAG_MULTI2 = {"name": "variables", "label": "Variables (2+)", "kind": "variables",
               "numeric": True, "required": True, "min": 2}


def _diag_entry(name, title, roles, options=None, run=None):
    if run is None:
        run = globals().get(name)
    return {
        "name": title,
        "category": "Assumptions & Diagnostics",
        "group": "Assumptions & Diagnostics",
        "kind": "dataset",
        "spec": {
            "roles": roles,
            "levels": [],
            "options": options or [dict(ALPHA_OPT)],
        },
        "run": run,
    }


def _prep_entry(name, title, roles=None, options=None, run=None, previewable=True):
    """Registry entry for a mutating Data Preparation recipe."""
    if run is None:
        run = globals().get(name)
    return {
        "name": title,
        "category": "Data Preparation",
        "group": "Data Preparation",
        "kind": "prep",
        "previewable": previewable,
        "spec": {
            "roles": roles or [],
            "levels": [],
            "options": options or [],
        },
        "run": run,
    }
PH_METHODS_BETWEEN = {
    "name": "method", "label": "Post-hoc method", "kind": "select",
    "default": "tukey_hsd",
    "options": [
        {"value": "tukey_hsd", "label": "ANOVA · Tukey HSD"},
        {"value": "fisher_lsd", "label": "ANOVA · Fisher LSD (unadjusted)"},
        {"value": "bonferroni", "label": "ANOVA · Bonferroni"},
        {"value": "holm_bonferroni", "label": "ANOVA · Holm-Bonferroni"},
        {"value": "sidak", "label": "ANOVA · Šidák"},
        {"value": "scheffe", "label": "ANOVA · Scheffé"},
        {"value": "dunnett", "label": "ANOVA · Dunnett"},
        {"value": "games_howell", "label": "ANOVA · Games-Howell"},
        {"value": "newman_keuls", "label": "ANOVA · Newman-Keuls"},
        {"value": "dunn", "label": "Kruskal-Wallis · Dunn"},
        {"value": "conover", "label": "Kruskal-Wallis · Conover"},
        {"value": "dscf", "label": "Kruskal-Wallis · DSCF"},
    ],
}
PH_METHODS_REPEATED = {
    "name": "method", "label": "Post-hoc method", "kind": "select",
    "default": "holm_paired",
    "options": [
        {"value": "pairwise_paired", "label": "Repeated · Pairwise Paired t (unadjusted)"},
        {"value": "bonferroni_paired", "label": "Repeated · Paired t + Bonferroni"},
        {"value": "holm_paired", "label": "Repeated · Paired t + Holm"},
        {"value": "nemenyi", "label": "Friedman · Nemenyi"},
        {"value": "conover_friedman", "label": "Friedman · Conover"},
        {"value": "wilcoxon_bonferroni", "label": "Friedman · Wilcoxon + Bonferroni"},
    ],
}

# ── Quality & SPC (control charts / capability) ──────────────────────────────
QUALITY_MEASURE_ROLE = {"name": "measure", "label": "Measurement",
                        "kind": "variable", "numeric": True, "required": True}
QUALITY_SUBGROUP_ROLE = {"name": "subgroup", "label": "Subgroup column (optional)",
                         "kind": "variable", "required": False}
QUALITY_DEFECTS_ROLE = {"name": "defects", "label": "Defect count per unit",
                        "kind": "variable", "numeric": True, "required": True}
QUALITY_DEFECTIVES_ROLE = {"name": "defectives", "label": "Defective count",
                           "kind": "variable", "numeric": True, "required": True}
QUALITY_SIZE_ROLE = {"name": "size_col", "label": "Subgroup size column (optional)",
                     "kind": "variable", "numeric": True, "required": False}
SUBGROUP_SIZE_OPT = {"name": "subgroup_size", "label": "Subgroup size (n)",
                     "kind": "number", "default": 5, "min": 2, "max": 10, "step": 1}
LSL_OPT = {"name": "lsl", "label": "Lower spec limit (LSL)",
           "kind": "number", "default": None}
USL_OPT = {"name": "usl", "label": "Upper spec limit (USL)",
           "kind": "number", "default": None}
TARGET_OPT = {"name": "target", "label": "Target", "kind": "number", "default": None}
RULES_OPT = {"name": "rules", "label": "Apply run rules (WE + Nelson)",
             "kind": "checkbox", "default": True}
CAP_METHOD_OPT = {"name": "method", "label": "Capability method", "kind": "select",
                  "default": "normal",
                  "options": [
                      {"value": "normal", "label": "Normal"},
                      {"value": "box-cox", "label": "Box-Cox (non-normal)"},
                      {"value": "percentile", "label": "Percentile (ISO, non-normal)"},
                  ]}
EWMA_LAMBDA_OPT = {"name": "lam", "label": "Smoothing λ", "kind": "number",
                   "default": 0.2, "min": 0.01, "max": 1, "step": 0.05}
EWMA_L_OPT = {"name": "L", "label": "Control width L", "kind": "number",
              "default": 3.0, "min": 1, "max": 6, "step": 0.5}
CUSUM_K_OPT = {"name": "k", "label": "Slack k (σ/2)", "kind": "number",
               "default": 0.5, "min": 0.05, "max": 3, "step": 0.05}
CUSUM_H_OPT = {"name": "h", "label": "Decision interval h", "kind": "number",
               "default": 5.0, "min": 0.5, "max": 20, "step": 0.5}

TEST_REGISTRY = {
    # ── Data Preparation ──────────────────────────────────────────────
    "prep_filter": _prep_entry(
        "prep_filter", "Filter Cases",
        options=[{"name": "expr", "label": "Filter expression (SQL WHERE)",
                  "kind": "text", "required": True,
                  "placeholder": 'e.g. age >= 18 AND group = \'a\''}],
    ),
    "prep_select_vars": _prep_entry(
        "prep_select_vars", "Select / Keep Variables",
        roles=[{"name": "columns", "label": "Variables to keep",
                "kind": "variables_multi", "required": True, "min": 1}],
    ),
    "prep_drop_vars": _prep_entry(
        "prep_drop_vars", "Delete Variables",
        roles=[{"name": "columns", "label": "Variables to delete",
                "kind": "variables_multi", "required": True, "min": 1}],
    ),
    "prep_rename": _prep_entry(
        "prep_rename", "Rename Variable(s)",
        options=[{"name": "rename_map", "label": "Renames (one per line: old = new)",
                  "kind": "text", "required": True, "multiline": True,
                  "placeholder": "oldname = newname"}],
    ),
    "prep_type_convert": _prep_entry(
        "prep_type_convert", "Change Variable Type",
        roles=[{"name": "column", "label": "Variable", "kind": "variable",
                "required": True}],
        options=[{"name": "to", "label": "Convert to", "kind": "select",
                  "default": "numeric",
                  "options": [{"value": v, "label": v} for v in
                              ("numeric", "text", "date", "datetime", "integer", "boolean")]},
                 {"name": "format", "label": "Date format of the text (optional)", "kind": "text",
                  "placeholder": "e.g. %d/%m/%Y or %m/%d/%Y %H:%M; blank: ISO 2024-01-15"}],
    ),
    "prep_compute": _prep_entry(
        "prep_compute", "Compute New Variable",
        options=[
            {"name": "column", "label": "New variable name", "kind": "text",
             "required": True},
            {"name": "expr", "label": "Expression (SQL)", "kind": "text",
             "required": True, "placeholder": 'e.g. list_avg([x, y, z]) or date_diff(\'day\', born, seen)',
             "help": _compute_functions.help_text(), "functions": _compute_functions.FUNCTIONS},
        ],
    ),
    "prep_recode": _prep_entry(
        "prep_recode", "Recode Values",
        roles=[{"name": "column", "label": "Variable", "kind": "variable",
                "required": True}],
        options=[
            {"name": "mapping", "label": "Mapping (JSON)", "kind": "text",
             "required": True, "placeholder": '{"a": "1", "b": "2"}'},
            {"name": "into_new", "label": "Into new variable (optional)",
             "kind": "text"},
        ],
    ),
    "prep_bin": _prep_entry(
        "prep_bin", "Bin / Group into Intervals",
        roles=[{"name": "column", "label": "Numeric variable", "kind": "variable",
                "numeric": True, "required": True}],
        options=[
            {"name": "new_name", "label": "New variable name", "kind": "text",
             "required": True},
            {"name": "strategy", "label": "Bin method", "kind": "select",
             "default": "Equal-width",
             "options": [{"value": v, "label": v} for v in
                         ("Equal-width", "Equal-count", "Custom cut-points")]},
            {"name": "n", "label": "Number of bins", "kind": "number",
             "default": 4, "min": 2, "max": 20, "step": 1},
            {"name": "cutpoints", "label": "Cut-points (comma-separated)",
             "kind": "text", "placeholder": "10, 20, 30"},
            {"name": "labels", "label": "Labels (comma-separated, optional)",
             "kind": "text", "placeholder": "low, mid, high"},
        ],
    ),
    "prep_standardize": _prep_entry(
        "prep_standardize", "Z-Score Standardize",
        roles=[
            {"name": "columns", "label": "Numeric variables", "kind": "variables_multi",
             "numeric": True, "required": True, "min": 1},
            {"name": "group_by", "label": "Within groups of (optional)",
             "kind": "variable", "required": False},
        ],
    ),
    "prep_scale_range": _prep_entry(
        "prep_scale_range", "Rescale Range",
        roles=[{"name": "columns", "label": "Numeric variables", "kind": "variables_multi",
                "numeric": True, "required": True, "min": 1}],
        options=[{"name": "to", "label": "Target range", "kind": "select",
                  "default": "01",
                  "options": [{"value": "01", "label": "[0, 1]"},
                              {"value": "n1p1", "label": "[-1, 1]"}]}],
    ),
    "prep_math_transform": _prep_entry(
        "prep_math_transform", "Math Transform",
        roles=[{"name": "columns", "label": "Numeric variables", "kind": "variables_multi",
                "numeric": True, "required": True, "min": 1}],
        options=[
            {"name": "fn", "label": "Transform", "kind": "select", "default": "log",
             "options": [{"value": v, "label": v} for v in
                         ("log", "ln", "sqrt", "square", "reciprocal", "winsorize")]},
            {"name": "winsorize_pct", "label": "Winsorize % (per tail)",
             "kind": "number", "default": 0.05, "min": 0.001, "max": 0.25,
             "step": 0.01},
        ],
    ),
    "prep_rank": _prep_entry(
        "prep_rank", "Rank Cases",
        roles=[{"name": "column", "label": "Numeric variable", "kind": "variable",
                "numeric": True, "required": True}],
        options=[
            {"name": "new_name", "label": "New variable name", "kind": "text",
             "required": True},
            {"name": "ties", "label": "Ties", "kind": "select", "default": "mean",
             "options": [{"value": v, "label": v} for v in ("mean", "low", "high")]},
            {"name": "direction", "label": "Direction", "kind": "select",
             "default": "asc",
             "options": [{"value": "asc", "label": "Ascending"},
                         {"value": "desc", "label": "Descending"}]},
        ],
    ),
    "prep_dummy_code": _prep_entry(
        "prep_dummy_code", "Dummy-Code Indicator Variables",
        roles=[{"name": "column", "label": "Categorical variable", "kind": "variable",
                "required": True}],
        options=[
            {"name": "prefix", "label": "Variable prefix", "kind": "text"},
            {"name": "reference", "label": "Reference category (optional)",
             "kind": "text"},
        ],
    ),
    "prep_aggregate": _prep_entry(
        "prep_aggregate", "Aggregate (Group Summary)",
        roles=[
            {"name": "group_by", "label": "Break variable(s)", "kind": "variables_multi",
             "required": True, "min": 1},
            {"name": "column", "label": "Target variable", "kind": "variable",
             "numeric": True, "required": True},
        ],
        options=[
            {"name": "statistic", "label": "Statistic", "kind": "select",
             "default": "mean",
             "options": [{"value": v, "label": v} for v in
                         ("mean", "sum", "count", "sd", "median", "min", "max")]},
            {"name": "new_dataset_name", "label": "New dataset name (optional)",
             "kind": "text"},
        ],
    ),
    "prep_pivot_wider": _prep_entry(
        "prep_pivot_wider", "Restructure: Long → Wide",
        roles=[
            {"name": "names_from",
             "label": "Names from (column whose values become headers)",
             "kind": "variable", "required": True},
            {"name": "values_from", "label": "Values from (column of values)",
             "kind": "variable", "required": True},
        ],
        options=[
            {"name": "output", "label": "Output", "kind": "select", "default": "replace",
             "options": [
                 {"value": "replace", "label": "Replace the current dataset"},
                 {"value": "new", "label": "Add as a new dataset"},
                 {"value": "append", "label": "Add as new columns (to the right)"},
             ]},
            {"name": "new_dataset_name", "label": "New dataset name (optional)",
             "kind": "text"},
        ],
        previewable=False,
    ),
    "prep_pivot_longer": _prep_entry(
        "prep_pivot_longer", "Restructure: Wide → Long",
        roles=[
            {"name": "cols", "label": "Columns to stack", "kind": "variables_multi",
             "required": False},
        ],
        options=[
            {"name": "groups", "label": "Variable groups (several new columns)",
             "kind": "variable_groups", "default": []},
            {"name": "index_name", "label": "Index column (groups only)", "kind": "text",
             "default": "index"},
            {"name": "drop_empty", "label": "Drop rows where every group value is missing",
             "kind": "checkbox", "default": False},
            {"name": "names_to", "label": "New 'name' column", "kind": "text",
             "default": "variable"},
            {"name": "values_to", "label": "New 'value' column", "kind": "text",
             "default": "value"},
            {"name": "output", "label": "Output", "kind": "select", "default": "replace",
             "options": [
                 {"value": "replace", "label": "Replace the current dataset"},
                 {"value": "new", "label": "Add as a new dataset"},
                 {"value": "append", "label": "Add as new columns (to the right)"},
             ]},
            {"name": "new_dataset_name", "label": "New dataset name (optional)",
             "kind": "text"},
        ],
        previewable=False,
    ),
    "prep_missing_profile": {
        "name": "Missing Values Report",
        "category": "Data Preparation",
        "group": "Data Preparation",
        "kind": "dataset",
        "spec": {
            "roles": [{"name": "columns", "label": "Variables (all if empty)",
                       "kind": "variables_multi", "required": False}],
            "levels": [],
            "options": [],
        },
        "run": prep_missing_profile,
    },
    "prep_drop_missing": _prep_entry(
        "prep_drop_missing", "Drop Cases with Missing",
        roles=[{"name": "columns", "label": "Variables", "kind": "variables_multi",
                "required": True, "min": 1}],
        options=[{"name": "mode", "label": "Scope", "kind": "select", "default": "any",
                  "options": [{"value": "any", "label": "Any variable missing"},
                              {"value": "all", "label": "All variables missing"}]}],
    ),
    "prep_fill_missing": _prep_entry(
        "prep_fill_missing", "Replace Missing Values",
        roles=[{"name": "column", "label": "Variable", "kind": "variable",
                "required": True}],
        options=[
            {"name": "strategy", "label": "Method", "kind": "select", "default": "mean",
             "options": [{"value": v, "label": v} for v in
                         ("mean", "median", "mode", "constant", "locf")]},
            {"name": "value", "label": "Constant value (for 'constant')",
             "kind": "text"},
        ],
    ),
    "prep_missing_indicator": _prep_entry(
        "prep_missing_indicator", "Create Missing-Value Indicators",
        roles=[{"name": "columns", "label": "Variables", "kind": "variables_multi",
                "required": True, "min": 1}],
    ),
    "prep_sort": _prep_entry(
        "prep_sort", "Sort Cases",
        roles=[{"name": "columns", "label": "Sort by (in order)", "kind": "variables_multi",
                "required": True, "min": 1}],
        options=[{"name": "direction", "label": "Direction", "kind": "select",
                  "default": "asc",
                  "options": [{"value": "asc", "label": "Ascending"},
                              {"value": "desc", "label": "Descending"}]}],
    ),
    "prep_merge": _prep_entry(
        "prep_merge", "Merge / Append Datasets",
        options=[
            {"name": "right", "label": "Dataset to merge (id)", "kind": "text",
             "required": True},
            {"name": "how", "label": "Mode", "kind": "select", "default": "append",
             "options": [{"value": "append", "label": "Append (union rows)"},
                         {"value": "join", "label": "Join (by keys)"}]},
            {"name": "left_on", "label": "Left key (join)", "kind": "text"},
            {"name": "right_on", "label": "Right key (join)", "kind": "text"},
            {"name": "name", "label": "New dataset name (optional)", "kind": "text"},
        ],
        previewable=False,
    ),
    "prep_split_file": _prep_entry(
        "prep_split_file", "Split File / Group Processing",
        roles=[{"name": "group", "label": "Grouping variables (empty = off)",
                "kind": "variables_multi", "required": False, "min": 0}],
        previewable=False,
    ),
    "prep_select_cases": _prep_entry(
        "prep_select_cases", "Select Cases",
        options=[{"name": "expr", "label": "Condition (SQL; empty = all cases)", "kind": "text",
                  "placeholder": "e.g. age >= 18 AND sex = 'F'"}],
        previewable=False,
    ),
    "prep_define_missing": _prep_entry(
        "prep_define_missing", "Define Missing Values",
        roles=[{"name": "columns", "label": "Variables", "kind": "variables", "required": True, "min": 1}],
        options=[{"name": "codes", "label": "Codes that mean missing", "kind": "text",
                  "placeholder": "e.g. 99, -9 or 90-99"}],
        previewable=False,
    ),
    "prep_validate_data": _prep_entry(
        "prep_validate_data", "Validate Data",
        roles=[{"name": "ids", "label": "Case identifiers (optional)", "kind": "variables", "required": False}],
        options=[{"name": "rules", "label": "Rules (optional)", "kind": "text",
                  "placeholder": "age: 0-120; sex: F, M; id: required"}],
        previewable=False,
    ),
    "prep_cdisc_check": _prep_entry(
        "prep_cdisc_check", "CDISC Check (SDTM / ADaM)", run=__import__("cdisc").prep_cdisc_check,
        previewable=False,
    ),
    "prep_multiple_imputation": _prep_entry(
        "prep_multiple_imputation", "Multiple Imputation (new dataset)",
        roles=[{"name": "variables", "label": "Variables to impute and to predict them (include the outcome)",
                "kind": "variables", "required": True, "min": 2}],
        options=[{"name": "m", "label": "Imputations (m)", "kind": "number", "default": 5, "min": 2, "max": 100,
                  "step": 1},
                 {"name": "maxit", "label": "Iterations", "kind": "number", "default": 10, "min": 1, "max": 100,
                  "step": 1},
                 {"name": "seed", "label": "Seed", "kind": "number", "default": 1, "step": 1},
                 {"name": "new_dataset_name", "label": "New dataset name (blank: <name>_imputed)", "kind": "text"}],
        previewable=False,
    ),
    "prep_draw_sample": _prep_entry(
        "prep_draw_sample", "Draw a Sample (new dataset)",
        roles=[{"name": "strata", "label": "Strata (stratified sample)", "kind": "variable", "required": False},
               {"name": "cluster", "label": "Cluster (cluster sample)", "kind": "variable", "required": False}],
        options=[{"name": "method", "label": "Method", "kind": "select", "default": "simple",
                  "options": [{"value": "simple", "label": "Simple random"},
                              {"value": "stratified", "label": "Stratified"},
                              {"value": "systematic", "label": "Systematic (every k-th case)"},
                              {"value": "cluster", "label": "Cluster (whole clusters)"}]},
                 {"name": "n", "label": "Sample size (cases; stratified: total)", "kind": "number", "min": 1,
                  "step": 1},
                 {"name": "fraction", "label": "or sampling fraction (0-1, used when size is empty)",
                  "kind": "number", "min": 0, "max": 1, "step": 0.01},
                 {"name": "replace", "label": "Draw with replacement", "kind": "checkbox", "default": False},
                 {"name": "allocation", "label": "Stratified allocation", "kind": "select",
                  "default": "proportional",
                  "options": [{"value": "proportional", "label": "Proportional to stratum size"},
                              {"value": "equal", "label": "Equal (cases per stratum, or total split equally)"},
                              {"value": "fixed", "label": "Fixed cases per stratum"}]},
                 {"name": "n_per_stratum", "label": "Cases per stratum (equal / fixed)", "kind": "number",
                  "min": 1, "step": 1},
                 {"name": "interval", "label": "Systematic interval k (or leave empty and give the size)",
                  "kind": "number", "min": 1, "step": 1},
                 {"name": "n_clusters", "label": "Clusters to draw (cluster sample)", "kind": "number",
                  "min": 1, "step": 1},
                 {"name": "seed", "label": "Seed (empty: draw one and report it)", "kind": "number", "step": 1},
                 {"name": "new_dataset_name", "label": "New dataset name (blank: <name>_sample)", "kind": "text"}],
        previewable=False,
    ),
    "prep_weight": _prep_entry(
        "prep_weight", "Weight Cases",
        roles=[{"name": "column", "label": "Weight variable (empty = off)",
                "kind": "variable", "required": False}],
        previewable=False,
    ),

    # ── Explore & Describe ──────────────────────────────────────────
    "explore_summary": {
        "name": "Summary Statistics",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "skew_kurtosis", "label": "Skewness, Kurtosis & CV",
                 "kind": "checkbox", "default": True},
                {"name": "percentiles", "label": "Percentiles (P1–P99)",
                 "kind": "checkbox", "default": True},
                {"name": "percentile_def", "label": "Percentile definition", "kind": "select", "default": "r7",
                 "options": [{"value": "r7", "label": "R / Excel (type 7)"},
                             {"value": "spss", "label": "SPSS / Minitab (type 6)"},
                             {"value": "sas5", "label": "SAS PCTLDEF=5 / Stata (type 2)"}]},
                {"name": "ci_mean", "label": "95% CI of Mean",
                 "kind": "checkbox", "default": True},
                {"name": "normality_test", "label": "Normality Tests (Shapiro-Wilk, K-S, A-D)",
                 "kind": "checkbox", "default": True},
                {"name": "lag1_autocorrelation",
                 "label": "Lag-1 autocorrelation (rows in time or collection order)",
                 "kind": "checkbox", "default": False},
                {"name": "histogram", "label": "Histograms with Normal Curve",
                 "kind": "checkbox", "default": True},
                {"name": "boxplot", "label": "Boxplot Comparison",
                 "kind": "checkbox", "default": True},
            ],
        },
        "run": explore_summary,
    },
    "explore_summary_by_group": {
        "name": "Descriptives by Group",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
                {"name": "group", "label": "Grouping variable",
                 "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [],
        },
        "run": explore_summary_by_group,
    },
    "explore_frequencies": {
        "name": "Frequencies",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Categorical variables",
                 "kind": "variables", "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "cumulative_pct", "label": "Show cumulative %",
                 "kind": "checkbox", "default": True},
                {"name": "bar_chart", "label": "Show bar chart",
                 "kind": "checkbox", "default": True},
                {"name": "pareto", "label": "Show Pareto chart",
                 "kind": "checkbox", "default": False},
            ],
        },
        "run": explore_frequencies,
    },
    "explore_numeric_bins": {
        "name": "Frequencies (Numeric, Binned)",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variable", "label": "Numeric variable",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "n_bins", "label": "Number of bins",
                 "kind": "number", "default": 10, "min": 2, "max": 30, "step": 1},
            ],
        },
        "run": explore_numeric_bins,
    },
    "explore_histogram": {
        "name": "Histogram (+ Normal Curve)",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variable", "label": "Numeric variable",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "n_bins", "label": "Number of bins (0 = auto)",
                 "kind": "number", "default": 0, "min": 0, "max": 50, "step": 1},
                {"name": "overlay_normal", "label": "Overlay normal curve",
                 "kind": "checkbox", "default": True},
                {"name": "group_by", "label": "Group by (optional)",
                 "kind": "variable", "required": False},
            ],
        },
        "run": explore_histogram,
    },
    "explore_boxplot": {
        "name": "Boxplot",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variable", "label": "Numeric variable",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "group_by", "label": "Group by (optional)",
                 "kind": "variable", "required": False},
            ],
        },
        "run": explore_boxplot,
    },
    "explore_violin": {
        "name": "Violin Plot",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variable", "label": "Numeric variable",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "group_by", "label": "Group by (optional)",
                 "kind": "variable", "required": False},
            ],
        },
        "run": explore_violin,
    },
    "explore_qq": {
        "name": "Q-Q Plot (Normal)",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variable", "label": "Numeric variable",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [],
        },
        "run": explore_qq,
    },
    "explore_scatter": {
        "name": "Scatter / Scatter Matrix",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables (2+)",
                 "kind": "variables", "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [
                {"name": "color_by", "label": "Color by (optional)",
                 "kind": "variable", "required": False},
            ],
        },
        "run": explore_scatter,
    },
    "explore_corr_matrix": {
        "name": "Correlation Matrix Heatmap",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables (2+)",
                 "kind": "variables", "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [
                {"name": "method", "label": "Correlation method",
                 "kind": "select", "default": "pearson",
                 "options": [
                     {"value": "pearson", "label": "Pearson"},
                     {"value": "spearman", "label": "Spearman"},
                     {"value": "kendall", "label": "Kendall"},
                 ]},
            ],
        },
        "run": explore_corr_matrix,
    },
    "explore_crosstab": {
        "name": "Crosstabulation",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "row", "label": "Row variable",
                 "kind": "variable", "required": True},
                {"name": "column", "label": "Column variable",
                 "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "expected", "label": "Show expected counts",
                 "kind": "checkbox", "default": False},
                {"name": "row_pct", "label": "Show row %",
                 "kind": "checkbox", "default": True},
                {"name": "col_pct", "label": "Show column %",
                 "kind": "checkbox", "default": True},
                {"name": "total_pct", "label": "Show total %",
                 "kind": "checkbox", "default": False},
            ],
        },
        "run": explore_crosstab,
    },
    "explore_missing": {
        "name": "Missing Values Profile",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Variables (all if empty)",
                 "kind": "variables", "required": False},
            ],
            "levels": [],
            "options": [],
        },
        "run": explore_missing,
    },
    "explore_variable_overview": {
        "name": "Data Dictionary / Variable Summary",
        "category": "Explore & Describe",
        "group": "Explore & Describe",
        "kind": "dataset",
        "spec": {
            "roles": [],
            "levels": [],
            "options": [],
        },
        "run": explore_variable_overview,
    },

    "independent_ttest": {
        "name": "Student's t-test (Independent)",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {
                    "name": "dv",
                    "label": "Test variable",
                    "kind": "variable",
                    "numeric": True,
                    "required": True,
                },
                {
                    "name": "group",
                    "label": "Grouping variable",
                    "kind": "variable",
                    "required": True,
                },
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [
                {
                    "name": "alpha",
                    "label": "Alpha",
                    "kind": "number",
                    "default": 0.05,
                    "min": 0.001,
                    "max": 0.5,
                    "step": 0.01,
                },
                {
                    "name": "tails",
                    "label": "Alternative",
                    "kind": "select",
                    "default": "two",
                    "options": [
                        {"value": "two", "label": "Two-tailed"},
                        {"value": "greater", "label": "Greater"},
                        {"value": "less", "label": "Less"},
                    ],
                },
            ],
        },
        "run": independent_ttest,
    },
    "one_sample_ttest": {
        "name": "One-sample t-test",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "mu", "label": "Test value (μ₀)", "kind": "number",
                 "default": 0.0, "step": "any"},
                dict(ALPHA_OPT), dict(TAILS_OPT),
            ],
        },
        "run": one_sample_ttest,
    },
    "paired_ttest": {
        "name": "Paired t-test",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv1", "label": "Variable 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "dv2", "label": "Variable 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": paired_ttest,
    },
    "one_way_anova": {
        "name": "One-way ANOVA",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": one_way_anova,
    },
    "mann_whitney": {
        "name": "Mann-Whitney U Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT), dict(RANK_METHOD_OPT)],
        },
        "run": mann_whitney,
    },
    "kruskal_wallis": {
        "name": "Kruskal-Wallis Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": kruskal_wallis,
    },
    "one_sample_wilcoxon": {
        "name": "One-sample Wilcoxon Signed-Rank Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "mu", "label": "Test value (μ₀)", "kind": "number",
                 "default": 0.0, "step": "any"},
                dict(ALPHA_OPT), dict(TAILS_OPT), dict(RANK_METHOD_OPT),
            ],
        },
        "run": one_sample_wilcoxon,
    },
    "welch_ttest": {
        "name": "Welch's t-test (Unequal Variances)",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": welch_ttest,
    },
    "f_test_variances": {
        "name": "F-Test for Two Variances",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": f_test_variances,
    },
    "welch_anova": {
        "name": "One-way Welch ANOVA",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": welch_anova,
    },
    "two_way_anova": {
        "name": "Two-way ANOVA",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                DV_ROLE,
                {"name": "factor_a", "label": "Factor A", "kind": "variable",
                 "required": True},
                {"name": "factor_b", "label": "Factor B", "kind": "variable",
                 "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": two_way_anova,
    },
    "sign_test_one_sample": {
        "name": "Sign Test (One-sample)",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "theta", "label": "Hypothesized median (θ₀)",
                 "kind": "number", "default": 0.0, "step": "any"},
                dict(ALPHA_OPT),
            ],
        },
        "run": sign_test_one_sample,
    },
    "wilcoxon_paired": {
        "name": "Wilcoxon Signed-Rank Test (paired)",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv1", "label": "Variable 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "dv2", "label": "Variable 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT), dict(RANK_METHOD_OPT)],
        },
        "run": wilcoxon_paired,
    },
    "sign_test_paired": {
        "name": "Sign Test (Paired)",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv1", "label": "Variable 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "dv2", "label": "Variable 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": sign_test_paired,
    },
    "friedman": {
        "name": "Friedman Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(VARIABLES_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": friedman,
    },
    "posthoc": {
        "name": "Post-hoc Tests (Between Groups)",
        "category": "Compare Groups",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(PH_METHODS_BETWEEN), dict(ALPHA_OPT)],
        },
        "run": posthoc_between,
    },
    "posthoc_repeated": {
        "name": "Post-hoc Tests (Repeated Measures)",
        "category": "Compare Groups",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [dict(VARIABLES_ROLE)],
            "levels": [],
            "options": [dict(PH_METHODS_REPEATED), dict(ALPHA_OPT)],
        },
        "run": posthoc_repeated,
    },
    "one_sample_z_test": {
        "name": "One-sample z-test",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [
                {"name": "mu", "label": "Population mean (μ₀)", "kind": "number",
                 "default": 0.0, "step": "any"},
                {"name": "sigma", "label": "Known population σ", "kind": "number",
                 "default": 1.0, "min": 0.0001, "step": "any"},
                dict(ALPHA_OPT), dict(TAILS_OPT),
            ],
        },
        "run": one_sample_z_test,
    },
    "ancova": {
        "name": "ANCOVA",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                DV_ROLE,
                GROUP_ROLE,
                {"name": "covariate", "label": "Covariate (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": ancova,
    },
    "repeated_measures_anova": {
        "name": "Repeated Measures ANOVA",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [{
                "name": "variables",
                "label": "Repeated-measure columns (2+)",
                "kind": "variables",
                "numeric": True,
                "required": True,
                "min": 2,
            }],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": repeated_measures_anova,
    },
    "manova": {
        "name": "MANOVA",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(DV_MULTI_ROLE), GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": manova,
    },
    "tost_equivalence": {
        "name": "Equivalence Test (TOST)",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [
                {"name": "delta", "label": "Equivalence bound (±Δ)",
                 "kind": "number", "default": 1.0, "min": 0.0001, "step": "any"},
                dict(ALPHA_OPT),
            ],
        },
        "run": tost_equivalence,
    },
    "yuen_ttest": {
        "name": "Yuen's Trimmed t-test",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [
                {"name": "trim", "label": "Trim proportion (per tail)",
                 "kind": "number", "default": 0.2, "min": 0.0, "max": 0.45,
                 "step": 0.05},
                dict(ALPHA_OPT),
            ],
        },
        "run": yuen_ttest,
    },
    "hotelling_t2": {
        "name": "Hotelling's T-Squared",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(DV_MULTI_ROLE), GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": hotelling_t2,
    },
    "prediction_interval": {
        "name": "Prediction Interval",
        "category": "Linear Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, NUM_X_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": prediction_interval,
    },
    "non_inferiority": {
        "name": "Non-Inferiority Test",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [
                {"name": "margin", "label": "Non-inferiority margin (δ)",
                 "kind": "number", "default": 1.0, "min": 0.0001, "step": "any"},
                dict(ALPHA_OPT),
            ],
        },
        "run": non_inferiority,
    },
    "mixed_anova": {
        "name": "Mixed ANOVA (Between × Within)",
        "category": "Compare Means",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                GROUP_ROLE,
                {"name": "within_vars", "label": "Within-subjects columns (2+), one per level",
                 "kind": "variables", "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": mixed_anova,
    },
    "moods_median": {
        "name": "Mood's Median Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": moods_median,
    },
    "permutation_manova": {
        "name": "Permutation MANOVA",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(DV_MULTI_ROLE), GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": permutation_manova,
    },
    "brunner_munzel": {
        "name": "Brunner-Munzel Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": brunner_munzel,
    },
    "two_sample_ks": {
        "name": "Two-Sample Kolmogorov-Smirnov Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": two_sample_ks,
    },
    "jonckheere_terpstra": {
        "name": "Jonckheere-Terpstra Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": jonckheere_terpstra,
    },
    "page_test": {
        "name": "Page Test",
        "category": "Compare Groups",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(VARIABLES_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": page_test,
    },
    "mann_kendall": {
        "name": "Mann-Kendall Trend Test",
        "category": "Trend / Time Series",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": mann_kendall,
    },
    "one_sample_proportion": {
        "name": "One-sample Proportion Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(CAT_ROLE)],
            "levels": [dict(SUCCESS_LEVEL)],
            "options": [
                {"name": "p0", "label": "Hypothesized proportion (p₀)",
                 "kind": "number", "default": 0.5, "min": 0.0001, "max": 0.9999,
                 "step": 0.01},
                dict(ALPHA_OPT), dict(TAILS_OPT),
            ],
        },
        "run": one_sample_proportion,
    },
    "binomial_test": {
        "name": "Binomial Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(CAT_ROLE)],
            "levels": [dict(SUCCESS_LEVEL)],
            "options": [
                {"name": "p0", "label": "Hypothesized probability (p₀)",
                 "kind": "number", "default": 0.5, "min": 0.0001, "max": 0.9999,
                 "step": 0.01},
                dict(ALPHA_OPT), dict(TAILS_OPT),
            ],
        },
        "run": binomial_test,
    },
    "multinomial_test": {
        "name": "Multinomial Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(CAT_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": multinomial_test,
    },
    "chi_square_gof": {
        "name": "Chi-Square Goodness-of-Fit Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(CAT_ROLE)],
            "levels": [],
            "options": [
                {"name": "expected", "label": "Expected proportions (blank = equal), e.g. 9,3,3,1 or a=0.5, b=0.5",
                 "kind": "text", "default": ""},
                dict(ALPHA_OPT)],
        },
        "run": chi_square_gof,
    },
    "poisson_gof": {
        "name": "Poisson Goodness-of-Fit Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [{"name": "dv", "label": "Count variable", "kind": "variable",
                       "numeric": True, "required": True}],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": poisson_gof,
    },
    "chi_square_2x2": {
        "name": "Chi-Square Test (2×2)",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": chi_square_2x2,
    },
    "chi_square_independence": {
        "name": "Chi-Square Test of Independence",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": chi_square_independence,
    },
    "mcnemar_test": {
        "name": "McNemar's Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [{"name": "correction", "label": "Continuity correction", "kind": "select", "default": "yes", "options": [{"value": "yes", "label": "Yes (R, SPSS chi-square)"}, {"value": "no", "label": "No (McNemar 1947, Agresti)"}]}, dict(ALPHA_OPT)],
        },
        "run": mcnemar_test,
    },
    "cochrans_q": {
        "name": "Cochran's Q Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BINARY_COLS_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": cochrans_q,
    },
    "fisher_exact_test": {
        "name": "Fisher's Exact Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": fisher_exact_test,
    },
    "cmh_test": {
        "name": "Cochran-Mantel-Haenszel Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "outcome", "label": "Outcome (binary)",
                 "kind": "variable", "required": True},
                {"name": "exposure", "label": "Exposure (binary)",
                 "kind": "variable", "required": True},
                {"name": "strata", "label": "Stratum variable",
                 "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": cmh_test,
    },
    "two_sample_proportion": {
        "name": "Two-sample Proportion Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(CAT_ROLE), dict(GROUP_ROLE)],
            "levels": [dict(SUCCESS_LEVEL), *[dict(f) for f in GROUP_LEVELS]],
            "options": [dict(ALPHA_OPT)],
        },
        "run": two_sample_proportion,
    },
    "g_test_gof": {
        "name": "Goodness-of-Fit G-Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(CAT_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": g_test_gof,
    },
    "barnard_exact_test": {
        "name": "Barnard's Exact Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": barnard_exact_test,
    },
    "boschloo_exact_test": {
        "name": "Boschloo's Exact Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT), dict(TAILS_OPT)],
        },
        "run": boschloo_exact_test,
    },
    "stuart_maxwell": {
        "name": "Stuart-Maxwell Test",
        "category": "Categorical",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": stuart_maxwell,
    },
    "pearson_correlation": {
        "name": "Pearson Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [dict(NUM_X_ROLE), dict(NUM_Y_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": pearson_correlation,
    },
    "spearman_correlation": {
        "name": "Spearman Rank Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [dict(NUM_X_ROLE), dict(NUM_Y_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": spearman_correlation,
    },
    "kendall_tau_b": {
        "name": "Kendall's Tau-b",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [dict(NUM_X_ROLE), dict(NUM_Y_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": kendall_tau_b,
    },
    "point_biserial": {
        "name": "Point-Biserial Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": point_biserial,
    },
    "effect_sizes_two_group": {
        "name": "Effect Sizes (Two Groups)",
        "category": "Effect Sizes",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [dict(ALPHA_OPT)],
        },
        "run": effect_sizes_two_group,
    },
    "effect_size_generalized_eta": {
        "name": "Effect Sizes (k Groups)",
        "category": "Effect Sizes",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": effect_size_generalized_eta,
    },
    "cochran_armitage": {
        "name": "Cochran–Armitage Trend Test",
        "category": "Exact Tests",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "exposure", "label": "Exposure (ordered levels)",
                 "kind": "variable", "required": True},
                {"name": "outcome", "label": "Outcome (binary)",
                 "kind": "variable", "required": True},
            ],
            "levels": [{"name": "success", "label": "Success level", "from": "outcome"}],
            "options": [dict(ALPHA_OPT)],
        },
        "run": cochran_armitage,
    },
    "breslow_day": {
        "name": "Breslow–Day Test",
        "category": "Exact Tests",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "exposure", "label": "Exposure (2 levels)",
                 "kind": "variable", "required": True},
                {"name": "outcome", "label": "Outcome (2 levels)",
                 "kind": "variable", "required": True},
                {"name": "strata", "label": "Strata variable",
                 "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": breslow_day,
    },
    "bowker_test": {
        "name": "Bowker Symmetry Test",
        "category": "Exact Tests",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "First classification",
                 "kind": "variable", "required": True},
                {"name": "col2", "label": "Second classification",
                 "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": bowker_test,
    },
    "mcnemar_exact_test": {
        "name": "Exact McNemar Test",
        "category": "Exact Tests",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "Before / rater 1 (binary)",
                 "kind": "variable", "required": True},
                {"name": "col2", "label": "After / rater 2 (binary)",
                 "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": mcnemar_exact_test,
    },
    "fisher_freeman_halton": {
        "name": "Fisher–Freeman–Halton Exact Test (R×C)",
        "category": "Exact Tests",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "row", "label": "Row variable", "kind": "variable", "required": True},
                {"name": "column", "label": "Column variable", "kind": "variable", "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "sims", "label": "Monte Carlo tables", "kind": "number",
                 "default": 2000, "min": 200, "max": 20000, "step": 100},
                {"name": "seed", "label": "Seed", "kind": "number", "default": 42},
                dict(ALPHA_OPT),
            ],
        },
        "run": fisher_freeman_halton,
    },
    "partial_correlation": {
        "name": "Partial Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "x_col", "label": "X variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "y_col", "label": "Y variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "covariates", "label": "Control variable(s)", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": partial_correlation,
    },
    "semipartial_correlation": {
        "name": "Semi-partial (Part) Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "x_col", "label": "X variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "y_col", "label": "Y variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "covariates", "label": "Control variable(s)", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": semipartial_correlation,
    },
    "distance_correlation": {
        "name": "Distance Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "x_col", "label": "X variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "y_col", "label": "Y variable", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "permutations", "label": "Permutations", "kind": "number",
                 "default": 1000, "min": 200, "max": 10000, "step": 100},
                {"name": "seed", "label": "Seed", "kind": "number", "default": 42},
                dict(ALPHA_OPT),
            ],
        },
        "run": distance_correlation,
    },
    "canonical_correlation": {
        "name": "Canonical Correlation",
        "category": "Correlation",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "set1", "label": "Set 1 (2+ variables)", "kind": "variables",
                 "numeric": True, "required": True, "min": 2},
                {"name": "set2", "label": "Set 2 (2+ variables)", "kind": "variables",
                 "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": canonical_correlation,
    },
    "ansari_bradley_test": {
        "name": "Ansari–Bradley Scale Test",
        "category": "Non-parametric",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Numeric variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable", "kind": "variable", "required": True},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [dict(ALPHA_OPT)],
        },
        "run": ansari_bradley_test,
    },
    "mood_scale_test": {
        "name": "Mood Scale Test",
        "category": "Non-parametric",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Numeric variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable", "kind": "variable", "required": True},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [dict(ALPHA_OPT)],
        },
        "run": mood_scale_test,
    },
    "klotz_test": {
        "name": "Klotz Scale Test",
        "category": "Non-parametric",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Numeric variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable", "kind": "variable", "required": True},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [dict(ALPHA_OPT)],
        },
        "run": klotz_test,
    },
    "lepage_test": {
        "name": "Lepage Location–Scale Test",
        "category": "Non-parametric",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Numeric variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable", "kind": "variable", "required": True},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [dict(ALPHA_OPT)],
        },
        "run": lepage_test,
    },
    "cucconi_test": {
        "name": "Cucconi Location–Scale Test",
        "category": "Non-parametric",
        "group": "Compare Groups",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Numeric variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable", "kind": "variable", "required": True},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [
                {"name": "permutations", "label": "Permutations", "kind": "number",
                 "default": 1000, "min": 200, "max": 10000, "step": 100},
                {"name": "seed", "label": "Seed", "kind": "number", "default": 42},
                dict(ALPHA_OPT),
            ],
        },
        "run": cucconi_test,
    },
    "weighted_logrank": {
        "name": "Weighted Log-Rank Test",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable", "kind": "variable", "required": True},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [
                {"name": "weights", "label": "Weighting", "kind": "select", "default": "logrank",
                 "options": [
                     {"value": "logrank", "label": "Standard log-rank (w = 1)"},
                     {"value": "gehan", "label": "Gehan–Wilcoxon (w = n at risk)"},
                     {"value": "tarone", "label": "Tarone–Ware (w = √n)"},
                     {"value": "peto", "label": "Peto–Prentice (w = modified KM)"},
                     {"value": "fleming", "label": "Fleming–Harrington"},
                 ]},
                {"name": "rho", "label": "FH ρ (early)", "kind": "number", "default": 1,
                 "min": 0, "max": 3, "step": 0.5},
                {"name": "gamma", "label": "FH γ (late)", "kind": "number", "default": 0,
                 "min": 0, "max": 3, "step": 0.5},
                dict(ALPHA_OPT),
            ],
        },
        "run": weighted_logrank,
    },
    "nelson_aalen": {
        "name": "Nelson–Aalen Cumulative Hazard",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Grouping variable (optional)", "kind": "variable",
                 "required": False},
            ],
            "levels": [
                {"name": "group1", "label": "Group 1 level", "from": "group"},
                {"name": "group2", "label": "Group 2 level", "from": "group"},
            ],
            "options": [],
        },
        "run": nelson_aalen,
    },
    "actuarial_life_table": {
        "name": "Actuarial Life Table",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "intervals", "label": "Intervals", "kind": "number",
                 "default": 10, "min": 2, "max": 30, "step": 1},
            ],
        },
        "run": actuarial_life_table,
    },
    "nonlinear_curve_fit": {
        "name": "Nonlinear Curve Fit",
        "category": "Curve Fitting",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "x_col", "label": "X (predictor)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "y_col", "label": "Y (response)", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "model", "label": "Model", "kind": "select",
                 "default": "exponential_decay",
                 "options": [
                     {"value": "exponential_growth", "label": "Exponential growth"},
                     {"value": "exponential_decay", "label": "Exponential decay"},
                     {"value": "power", "label": "Power"},
                     {"value": "logarithmic", "label": "Logarithmic"},
                     {"value": "michaelis_menten", "label": "Michaelis–Menten"},
                     {"value": "logistic", "label": "Logistic (sigmoid)"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": nonlinear_curve_fit,
    },
    "dose_response": {
        "name": "Dose–Response (4PL / 5PL)",
        "category": "Curve Fitting",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "x_col", "label": "Concentration / dose", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "y_col", "label": "Response", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "model", "label": "Model", "kind": "select", "default": "4pl",
                 "options": [
                     {"value": "4pl", "label": "4-parameter logistic (symmetric)"},
                     {"value": "5pl", "label": "5-parameter logistic (asymmetric)"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": dose_response,
    },
    "arima_forecast": {
        "name": "ARIMA / SARIMA Forecast",
        "category": "Time Series",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "value", "label": "Series (numeric)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "time_col", "label": "Time / order variable (optional)", "kind": "variable",
                 "numeric": True, "required": False},
            ],
            "levels": [],
            "options": [
                {"name": "auto", "label": "Auto-select (p,d,q) by AIC", "kind": "checkbox",
                 "default": False},
                {"name": "p", "label": "AR order p", "kind": "number", "default": 1, "min": 0, "max": 4, "step": 1},
                {"name": "d", "label": "Difference d", "kind": "number", "default": 1, "min": 0, "max": 2, "step": 1},
                {"name": "q", "label": "MA order q", "kind": "number", "default": 1, "min": 0, "max": 4, "step": 1},
                {"name": "P", "label": "Seasonal AR P", "kind": "number", "default": 0, "min": 0, "max": 3, "step": 1},
                {"name": "D", "label": "Seasonal difference D", "kind": "number", "default": 0, "min": 0, "max": 2, "step": 1},
                {"name": "Q", "label": "Seasonal MA Q", "kind": "number", "default": 0, "min": 0, "max": 3, "step": 1},
                {"name": "s", "label": "Seasonal period s (0 = none)", "kind": "number",
                 "default": 0, "min": 0, "max": 52, "step": 1},
                {"name": "steps", "label": "Forecast horizon", "kind": "number",
                 "default": 10, "min": 1, "max": 200, "step": 1},
                dict(ALPHA_OPT),
            ],
        },
        "run": arima_forecast,
    },
    "exponential_smoothing": {
        "name": "Exponential Smoothing (Holt–Winters)",
        "category": "Time Series",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "value", "label": "Series (numeric)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "time_col", "label": "Time / order variable (optional)", "kind": "variable",
                 "numeric": True, "required": False},
            ],
            "levels": [],
            "options": [
                {"name": "trend", "label": "Trend", "kind": "select", "default": "add",
                 "options": [{"value": "none", "label": "None"},
                             {"value": "add", "label": "Additive"},
                             {"value": "mul", "label": "Multiplicative"}]},
                {"name": "seasonal", "label": "Seasonal", "kind": "select", "default": "add",
                 "options": [{"value": "none", "label": "None"},
                             {"value": "add", "label": "Additive"},
                             {"value": "mul", "label": "Multiplicative"}]},
                {"name": "seasonal_periods", "label": "Seasonal period", "kind": "number",
                 "default": 12, "min": 2, "max": 52, "step": 1},
                {"name": "steps", "label": "Forecast horizon", "kind": "number",
                 "default": 10, "min": 1, "max": 200, "step": 1},
                dict(ALPHA_OPT),
            ],
        },
        "run": exponential_smoothing,
    },
    "spectral_analysis": {
        "name": "Spectral Analysis (Periodogram)",
        "category": "Time Series",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "value", "label": "Series (numeric)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "time_col", "label": "Time / order variable (optional)", "kind": "variable",
                 "numeric": True, "required": False},
            ],
            "levels": [],
            "options": [
                {"name": "detrend", "label": "Remove before the transform", "kind": "select",
                 "default": "linear", "options": [{"value": "linear", "label": "Linear trend"},
                                                  {"value": "mean", "label": "Mean only"},
                                                  {"value": "none", "label": "Nothing"}]},
                {"name": "smooth", "label": "Daniell smoothing half-width (0 = raw)", "kind": "number",
                 "default": 0, "min": 0, "max": 20, "step": 1},
                dict(ALPHA_OPT),
            ],
        },
        "run": spectral_analysis,
    },
    "cross_correlation": {
        "name": "Cross-Correlation & Granger Causality",
        "category": "Time Series",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "x", "label": "Series X (numeric)", "kind": "variable", "numeric": True, "required": True},
                {"name": "y", "label": "Series Y (numeric)", "kind": "variable", "numeric": True, "required": True},
                {"name": "time_col", "label": "Time / order variable (optional)", "kind": "variable",
                 "numeric": True, "required": False},
            ],
            "levels": [],
            "options": [
                {"name": "max_lag", "label": "Largest lag", "kind": "number", "default": 10, "min": 1,
                 "max": 60, "step": 1},
                {"name": "granger_lags", "label": "Lags in the Granger test", "kind": "number", "default": 2,
                 "min": 1, "max": 12, "step": 1},
                dict(ALPHA_OPT),
            ],
        },
        "run": cross_correlation,
    },
    "seasonal_decomposition": {
        "name": "Seasonal Decomposition",
        "category": "Time Series",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "value", "label": "Series (numeric)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "time_col", "label": "Time / order variable (optional)", "kind": "variable",
                 "numeric": True, "required": False},
            ],
            "levels": [],
            "options": [
                {"name": "period", "label": "Seasonal period", "kind": "number",
                 "default": 12, "min": 2, "max": 52, "step": 1},
                {"name": "model", "label": "Model", "kind": "select", "default": "additive",
                 "options": [{"value": "additive", "label": "Additive"},
                             {"value": "multiplicative", "label": "Multiplicative"}]},
                dict(ALPHA_OPT),
            ],
        },
        "run": seasonal_decomposition,
    },
    "penalized_regression": {
        "name": "Penalised Regression (Ridge / Lasso / Elastic-Net)",
        "category": "Extended Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome", "kind": "variable", "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictors", "kind": "variables",
                 "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [
                {"name": "model", "label": "Penalty", "kind": "select", "default": "ridge",
                 "options": [{"value": "ridge", "label": "Ridge (L2)"},
                             {"value": "lasso", "label": "Lasso (L1)"},
                             {"value": "elasticnet", "label": "Elastic-net"}]},
                {"name": "alpha", "label": "α (penalty strength)", "kind": "number",
                 "default": 1.0, "min": 0.0001, "max": 100, "step": 0.1},
                {"name": "l1_ratio", "label": "Elastic-net L1 ratio", "kind": "number",
                 "default": 0.5, "min": 0, "max": 1, "step": 0.05},
                {"name": "standardize", "label": "Standardise predictors", "kind": "checkbox",
                 "default": True},
            ],
        },
        "run": penalized_regression,
    },
    "quantile_regression": {
        "name": "Quantile Regression",
        "category": "Extended Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome", "kind": "variable", "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictors", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "quantile", "label": "Quantile τ", "kind": "number",
                 "default": 0.5, "min": 0.05, "max": 0.95, "step": 0.05},
                dict(ALPHA_OPT),
            ],
        },
        "run": quantile_regression,
    },
    "robust_regression": {
        "name": "Robust Regression (M-estimator)",
        "category": "Extended Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome", "kind": "variable", "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictors", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "norm", "label": "Influence function", "kind": "select", "default": "huber",
                 "options": [{"value": "huber", "label": "Huber"},
                             {"value": "tukey", "label": "Tukey biweight"},
                             {"value": "andrew", "label": "Andrew wave"},
                             {"value": "ramsay", "label": "Ramsay E"},
                             {"value": "trimmed", "label": "Trimmed mean"}]},
            ],
        },
        "run": robust_regression,
    },
    "beta_regression": {
        "name": "Beta Regression",
        "category": "Extended Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Proportion (0–1)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictors", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [],
        },
        "run": beta_regression,
    },
    "zero_inflated_regression": {
        "name": "Zero-Inflated Regression",
        "category": "Extended Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Count outcome", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictors (count part)", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
                {"name": "inflate", "label": "Predictors (zero part, optional)", "kind": "variables",
                 "numeric": True, "required": False, "min": 0},
            ],
            "levels": [],
            "options": [
                {"name": "model", "label": "Count model", "kind": "select", "default": "poisson",
                 "options": [{"value": "poisson", "label": "Poisson"},
                             {"value": "negbin", "label": "Negative binomial"}]},
            ],
        },
        "run": zero_inflated_regression,
    },
    "tobit_regression": {
        "name": "Tobit Regression (Censored)",
        "category": "Extended Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (censored)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictors", "kind": "variables",
                 "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "lower", "label": "Lower censoring limit (optional)", "kind": "number",
                 "default": None},
                {"name": "upper", "label": "Upper censoring limit (optional)", "kind": "number",
                 "default": None},
                dict(ALPHA_OPT),
            ],
        },
        "run": tobit_regression,
    },
    "logistic_regression": {
        "name": "Logistic Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (binary)", "kind": "variable",
                 "required": True},
                {"name": "predictor", "label": "Predictor (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": logistic_regression,
    },
    "simple_linear_regression": {
        "name": "Simple Linear Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (Y)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictor", "label": "Predictor (X)", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": simple_linear_regression,
    },
    "multiple_linear_regression": {
        "name": "Multiple Linear Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (Y)", "kind": "variable",
                 "numeric": True, "required": True},
                dict(PREDICTORS_ROLE),
            ],
            "levels": [],
            "options": [
                dict(ALPHA_OPT),
                {"name": "intercept", "label": "Include intercept (off = regression through the origin)",
                 "kind": "checkbox", "default": True},
            ],
        },
        "run": multiple_linear_regression,
    },
    "multinomial_logistic": {
        "name": "Multinomial Logistic Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (3+ categories)", "kind": "variable",
                 "required": True},
                {"name": "predictor", "label": "Predictor (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": multinomial_logistic,
    },
    "ordinal_logistic": {
        "name": "Ordinal Logistic Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (ordinal, 3+)", "kind": "variable",
                 "required": True},
                {"name": "predictor", "label": "Predictor (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": ordinal_logistic,
    },
    "poisson_regression": {
        "name": "Poisson Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Count outcome (Y)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictor", "label": "Predictor (X)", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": poisson_regression,
    },
    "negative_binomial_regression": {
        "name": "Negative Binomial Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Count outcome (Y)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictor", "label": "Predictor (X)", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": negative_binomial_regression,
    },
    "polynomial_regression": {
        "name": "Polynomial Regression",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (Y)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictor", "label": "Predictor (X)", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                {"name": "degree", "label": "Polynomial degree",
                 "kind": "select", "default": "2",
                 "options": [
                     {"value": "2", "label": "Quadratic (2)"},
                     {"value": "3", "label": "Cubic (3)"},
                     {"value": "4", "label": "Quartic (4)"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": polynomial_regression,
    },
    "calibration": {
        "name": "Calibration Assessment",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Binary outcome (0/1)", "kind": "variable",
                 "required": True},
                {"name": "predictor", "label": "Predictor (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": calibration,
    },
    "cox_regression": {
        "name": "Cox Proportional Hazards Regression",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event variable (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "predictor", "label": "Predictor (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": cox_regression,
    },
    "hosmer_lemeshow": {
        "name": "Hosmer-Lemeshow Test",
        "category": "Regression",
        "group": "Association & Regression",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (binary)", "kind": "variable",
                 "required": True},
                dict(PREDICTORS_ROLE),
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": hosmer_lemeshow,
    },
    "kaplan_meier": {
        "name": "Kaplan-Meier Survival Analysis",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event variable (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
                GROUP_ROLE,
            ],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": kaplan_meier,
    },
    "log_rank": {
        "name": "Log-Rank Test",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event variable (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
                GROUP_ROLE,
            ],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [dict(ALPHA_OPT)],
        },
        "run": log_rank,
    },
    "sensitivity_specificity": {
        "name": "Sensitivity & Specificity Analysis",
        "category": "Diagnostic",
        "group": "Prediction & Accuracy",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": sensitivity_specificity,
    },
    "roc_curve": {
        "name": "ROC Curve Analysis",
        "category": "Diagnostic",
        "group": "Prediction & Accuracy",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Outcome (binary)", "kind": "variable",
                 "required": True},
                {"name": "score", "label": "Test score (continuous)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": roc_curve,
    },
    "likelihood_ratio": {
        "name": "Likelihood Ratio Analysis",
        "category": "Diagnostic",
        "group": "Prediction & Accuracy",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": likelihood_ratio,
    },
    "gwets_ac1": {
        "name": "Gwet's AC1",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": gwets_ac1,
    },
    "krippendorff_alpha": {
        "name": "Krippendorff's Alpha",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [dict(RATER_COLS_ROLE)],
            "levels": [],
            "options": [
                {"name": "level", "label": "Measurement level", "kind": "select",
                 "default": "Nominal",
                 "options": [
                     {"value": "Nominal", "label": "Nominal"},
                     {"value": "Ordinal", "label": "Ordinal"},
                     {"value": "Interval", "label": "Interval"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": krippendorff_alpha,
    },
    "icc": {
        "name": "Intraclass Correlation Coefficient (ICC)",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [{
                "name": "variables",
                "label": "Rater columns (2+, numeric)",
                "kind": "variables",
                "numeric": True,
                "required": True,
                "min": 2,
            }],
            "levels": [],
            "options": [
                {"name": "icc_type", "label": "ICC type", "kind": "select",
                 "default": "ICC(1,1)",
                 "options": [
                     {"value": "ICC(1,1)", "label": "ICC(1,1) — one-way random"},
                     {"value": "ICC(2,1)", "label": "ICC(2,1) — two-way random"},
                     {"value": "ICC(3,1)", "label": "ICC(3,1) — two-way mixed"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": icc,
    },
    "cohens_kappa": {
        "name": "Cohen's Kappa (Agreement Analysis)",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": cohens_kappa,
    },
    "fleiss_kappa": {
        "name": "Fleiss' Kappa",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [dict(FLEISS_ROLE)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": fleiss_kappa,
    },
    "weighted_kappa": {
        "name": "Weighted Kappa",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [dict(BIN_ROLE_1), dict(BIN_ROLE_2)],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": weighted_kappa,
    },
    "bland_altman": {
        "name": "Bland-Altman Analysis",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "Method 1", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "col2", "label": "Method 2", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": bland_altman,
    },
    "sem_mdc": {
        "name": "SEM & MDC (Measurement Error)",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [RATER_COLS_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": sem_mdc,
    },
    "intra_rater_reliability": {
        "name": "Intra-Rater Reliability (Test-Retest)",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "Test measurement", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "col2", "label": "Retest measurement", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": intra_rater_reliability,
    },
    "passing_bablok": {
        "name": "Passing-Bablok Regression",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "Reference method", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "col2", "label": "Test method", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": passing_bablok,
    },
    "deming_regression": {
        "name": "Deming Regression",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "Reference method", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "col2", "label": "Test method", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [
                dict(ALPHA_OPT),
                {"name": "lambda_ratio", "label": "Error-variance ratio (λ)",
                 "kind": "number", "default": 1.0, "min": 0.01, "max": 100.0,
                 "step": 0.1},
            ],
        },
        "run": deming_regression,
    },
    "lins_concordance": {
        "name": "Lin's Concordance Correlation",
        "category": "Agreement",
        "group": "Reliability & Agreement",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "col1", "label": "Reference method", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "col2", "label": "Test method", "kind": "variable",
                 "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": lins_concordance,
    },
    "runs_test": {
        "name": "Runs Test for Randomness",
        "category": "Other",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": runs_test,
    },

    # ── Quality & SPC: control charts ────────────────────────────────
    "quality_xbar_r": {
        "name": "X̄-R Control Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE), dict(QUALITY_SUBGROUP_ROLE)],
            "levels": [],
            "options": [dict(SUBGROUP_SIZE_OPT), dict(LSL_OPT), dict(USL_OPT),
                        dict(TARGET_OPT), dict(RULES_OPT)],
        },
        "run": quality_xbar_r,
    },
    "quality_xbar_s": {
        "name": "X̄-S Control Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE), dict(QUALITY_SUBGROUP_ROLE)],
            "levels": [],
            "options": [dict(SUBGROUP_SIZE_OPT), dict(LSL_OPT), dict(USL_OPT),
                        dict(TARGET_OPT), dict(RULES_OPT)],
        },
        "run": quality_xbar_s,
    },
    "quality_imr": {
        "name": "Individuals & Moving Range (I-MR) Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE)],
            "levels": [],
            "options": [dict(LSL_OPT), dict(USL_OPT), dict(TARGET_OPT),
                        dict(RULES_OPT)],
        },
        "run": quality_imr,
    },
    "quality_zone_chart": {
        "name": "Zone Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE), dict(QUALITY_SUBGROUP_ROLE)],
            "levels": [],
            "options": [],
        },
        "run": quality_zone_chart,
    },
    "quality_precontrol": {
        "name": "Pre-Control Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE)],
            "levels": [],
            "options": [dict(LSL_OPT), dict(USL_OPT)],
        },
        "run": quality_precontrol,
    },
    "taguchi_analysis": {
        "name": "Taguchi Analysis (S/N Ratios)",
        "category": "Design & Analysis",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "factors", "label": "Factor columns", "kind": "variables", "required": True, "min": 1},
                {"name": "responses", "label": "Response replicate columns (one per noise condition)",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "sn", "label": "Signal-to-noise ratio", "kind": "select", "default": "larger",
                 "options": [{"value": "larger", "label": "Larger is better"},
                             {"value": "smaller", "label": "Smaller is better"},
                             {"value": "nominal", "label": "Nominal is best"}]},
            ],
        },
        "run": taguchi_analysis,
    },
    "doe_desirability": {
        "name": "Desirability Optimisation (several responses)",
        "category": "Design & Analysis",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "factors", "label": "Factors (numeric)", "kind": "variables", "numeric": True,
                 "required": True, "min": 1},
                {"name": "responses", "label": "Responses", "kind": "variables", "numeric": True,
                 "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "goals", "label": "Goals, one per response", "kind": "text", "default": "",
                 "placeholder": "yield: max 70 90; cost: min 10 20; ph: target 7 6.5 7.5 weight 2"},
                {"name": "model", "label": "Model for each response", "kind": "select", "default": "quadratic",
                 "options": [{"value": "linear", "label": "Main effects"},
                             {"value": "interaction", "label": "Main effects + 2-way interactions"},
                             {"value": "quadratic", "label": "Response surface (quadratic)"}]},
            ],
        },
        "run": doe_desirability,
    },
    "quality_short_run": {
        "name": "Short-Run Z-MR Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE),
                      {"name": "part", "label": "Part / product column", "kind": "variable", "required": True}],
            "levels": [],
            "options": [
                {"name": "sigma", "label": "Sigma estimate", "kind": "select", "default": "by_part",
                 "options": [{"value": "by_part", "label": "By part (MR̄/d₂ within each part)"},
                             {"value": "pooled", "label": "Pooled (one process sigma)"}]},
                dict(RULES_OPT),
            ],
        },
        "run": quality_short_run,
    },
    "tolerance_interval": {
        "name": "Tolerance Interval",
        "category": "Process Capability",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE)],
            "levels": [],
            "options": [
                {"name": "coverage", "label": "Coverage (proportion of the population)", "kind": "number",
                 "default": 0.95, "min": 0.5, "max": 0.9999, "step": 0.01},
                {"name": "confidence", "label": "Confidence", "kind": "number",
                 "default": 0.95, "min": 0.5, "max": 0.9999, "step": 0.01},
                {"name": "sides", "label": "Interval", "kind": "select", "default": "two",
                 "options": [{"value": "two", "label": "Two-sided"},
                             {"value": "lower", "label": "Lower limit only"},
                             {"value": "upper", "label": "Upper limit only"}]},
                {"name": "method", "label": "Method", "kind": "select", "default": "normal",
                 "options": [{"value": "normal", "label": "Normal (exact factors)"},
                             {"value": "nonparametric", "label": "Distribution-free (order statistics)"}]},
                dict(ALPHA_OPT),
            ],
        },
        "run": tolerance_interval,
    },
    "quality_ewma": {
        "name": "EWMA Control Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE)],
            "levels": [],
            "options": [dict(EWMA_LAMBDA_OPT), dict(EWMA_L_OPT), dict(RULES_OPT)],
        },
        "run": quality_ewma,
    },
    "quality_cusum": {
        "name": "CUSUM Control Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE)],
            "levels": [],
            "options": [dict(CUSUM_K_OPT), dict(CUSUM_H_OPT)],
        },
        "run": quality_cusum,
    },
    "quality_p_chart": {
        "name": "p-Chart (Proportion Defective)",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_DEFECTIVES_ROLE), dict(QUALITY_SIZE_ROLE)],
            "levels": [],
            "options": [{"name": "size", "label": "Constant subgroup size (if no column)",
                         "kind": "number", "default": 100, "min": 1, "step": 1},
                        dict(RULES_OPT)],
        },
        "run": quality_p_chart,
    },
    "quality_np_chart": {
        "name": "np-Chart (Number Defective)",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_DEFECTIVES_ROLE)],
            "levels": [],
            "options": [{"name": "size", "label": "Constant subgroup size (n)",
                         "kind": "number", "default": 100, "min": 1, "step": 1},
                        dict(RULES_OPT)],
        },
        "run": quality_np_chart,
    },
    "quality_c_chart": {
        "name": "c-Chart (Defect Count)",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_DEFECTS_ROLE)],
            "levels": [],
            "options": [dict(RULES_OPT)],
        },
        "run": quality_c_chart,
    },
    "quality_u_chart": {
        "name": "u-Chart (Defects per Unit)",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_DEFECTS_ROLE), dict(QUALITY_SIZE_ROLE)],
            "levels": [],
            "options": [{"name": "size", "label": "Constant subgroup size (if no column)",
                         "kind": "number", "default": 1, "min": 1, "step": 1},
                        dict(RULES_OPT)],
        },
        "run": quality_u_chart,
    },
    "quality_hotelling_t2_chart": {
        "name": "Hotelling T² Control Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Measured variables (2+)",
                 "kind": "variables", "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [
                {"name": "baseline", "label": "Baseline observations (m)",
                 "kind": "number", "default": None},
                dict(ALPHA_OPT),
            ],
        },
        "run": quality_hotelling_t2_chart,
    },
    "quality_mewma": {
        "name": "Multivariate EWMA (MEWMA) Chart",
        "category": "Control Charts",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Measured variables (2+)",
                 "kind": "variables", "numeric": True, "required": True, "min": 2},
            ],
            "levels": [],
            "options": [
                {"name": "lam", "label": "Smoothing λ", "kind": "number",
                 "default": 0.1, "min": 0.01, "max": 1, "step": 0.05},
                dict(ALPHA_OPT),
            ],
        },
        "run": quality_mewma,
    },
    # ── Quality & SPC: measurement systems ───────────────────────────
    "quality_gage_rr": {
        "name": "Gage R&R (Crossed ANOVA)",
        "category": "Measurement Systems",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "part", "label": "Part / sample ID", "kind": "variable",
                 "required": True},
                {"name": "operator", "label": "Operator / appraiser",
                 "kind": "variable", "required": True},
                {"name": "measurement", "label": "Measurement",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [{"name": "tolerance", "label": "Tolerance (optional)",
                         "kind": "number", "default": None},
                        {"name": "k", "label": "Study-variation multiplier (k)",
                         "kind": "number", "default": 6.0, "min": 1, "max": 6,
                         "step": 0.5}],
        },
        "run": quality_gage_rr,
    },
    "quality_gage_linearity": {
        "name": "Gage Linearity & Bias",
        "category": "Measurement Systems",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "reference", "label": "Reference / true value",
                 "kind": "variable", "numeric": True, "required": True},
                {"name": "measurement", "label": "Measured value",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": quality_gage_linearity,
    },
    "quality_attribute_agreement": {
        "name": "Attribute Agreement Analysis",
        "category": "Measurement Systems",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "item", "label": "Item / part ID", "kind": "variable",
                 "required": True},
                {"name": "appraisers", "label": "Appraiser rating columns (2+)",
                 "kind": "variables", "required": True, "min": 2},
                {"name": "standard", "label": "Reference standard (optional)",
                 "kind": "variable", "required": False},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": quality_attribute_agreement,
    },
    # ── Quality & SPC: process capability ────────────────────────────
    "quality_capability": {
        "name": "Process Capability (Cp/Cpk/Pp/Ppk)",
        "category": "Process Capability",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [dict(QUALITY_MEASURE_ROLE), dict(QUALITY_SUBGROUP_ROLE)],
            "levels": [],
            "options": [dict(LSL_OPT), dict(USL_OPT), dict(TARGET_OPT),
                        dict(CAP_METHOD_OPT)],
        },
        "run": quality_capability,
    },
    # ── Quality & SPC: design & analysis ─────────────────────────────
    "quality_factorial": {
        "name": "Factorial Design Analysis",
        "category": "Design & Analysis",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "response", "label": "Response", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "factors", "label": "Factor columns (2+)",
                 "kind": "variables", "numeric": True, "required": True,
                 "min": 2},
            ],
            "levels": [],
            "options": [
                {"name": "order", "label": "Model", "kind": "select",
                 "default": "two_way",
                 "options": [
                     {"value": "main", "label": "Main effects"},
                     {"value": "two_way", "label": "Main + 2-way interactions"},
                     {"value": "quadratic", "label": "Quadratic"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": quality_factorial,
    },
    "quality_rsm": {
        "name": "Response Surface Analysis",
        "category": "Design & Analysis",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "response", "label": "Response", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "factors", "label": "Factor columns (2–3)",
                 "kind": "variables", "numeric": True, "required": True,
                 "min": 2},
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": quality_rsm,
    },
    # ── Quality & SPC: defect analysis ───────────────────────────────
    "quality_pareto": {
        "name": "Pareto Chart",
        "category": "Defect Analysis",
        "group": "Quality & SPC",
        "kind": "dataset",
        "spec": {
            "roles": [{"name": "category", "label": "Categorical variable",
                       "kind": "variable", "required": True},
                      {"name": "weight", "label": "Weight / count (optional)",
                       "kind": "variable", "numeric": True, "required": False}],
            "levels": [],
            "options": [],
        },
        "run": quality_pareto,
    },

    "factor_analysis": {
        "name": "Factor Analysis (PCA / PAF)",
        "category": "Factor Analysis",
        "group": "Dimension Reduction",
        "kind": "dataset",
        "spec": {
            "roles": [
                {
                    "name": "variables",
                    "label": "Analysis variables (3+)",
                    "kind": "variables",
                    "numeric": True,
                    "required": True,
                    "min": 3,
                },
                {
                    "name": "group",
                    "label": "Color by (optional)",
                    "kind": "variable",
                    "required": False,
                },
            ],
            "levels": [],
            "options": [
                {
                    "name": "method",
                    "label": "Extraction method",
                    "kind": "select",
                    "default": "Principal Component Analysis (PCA)",
                    "options": [
                        {"value": "Principal Component Analysis (PCA)",
                         "label": "Principal Component Analysis (PCA)"},
                        {"value": "Principal Axis Factoring (PAF)",
                         "label": "Principal Axis Factoring (PAF)"},
                    ],
                },
                {
                    "name": "criterion",
                    "label": "Factor retention",
                    "kind": "select",
                    "default": "Eigenvalue > 1 (Kaiser)",
                    "options": [
                        {"value": "Eigenvalue > 1 (Kaiser)",
                         "label": "Eigenvalue > 1 (Kaiser)"},
                        {"value": "Scree Plot + Parallel Analysis",
                         "label": "Scree Plot + Parallel Analysis"},
                        {"value": "Fixed Number",
                         "label": "Fixed Number"},
                    ],
                },
                {
                    "name": "rotation",
                    "label": "Rotation method",
                    "kind": "select",
                    "default": "Varimax (Orthogonal)",
                    "options": [
                        {"value": "Varimax (Orthogonal)", "label": "Varimax (Orthogonal)"},
                        {"value": "Promax (Oblique)", "label": "Promax (Oblique)"},
                        {"value": "None", "label": "None"},
                    ],
                },
                {
                    "name": "n_factors",
                    "label": "Number of factors (fixed)",
                    "kind": "number",
                    "default": 3,
                    "min": 1,
                    "max": 8,
                    "step": 1,
                },
                {
                    "name": "suppress",
                    "label": "Suppress loadings |r| < 0.3",
                    "kind": "select",
                    "default": True,
                    "options": [
                        {"value": True, "label": "Yes"},
                        {"value": False, "label": "No"},
                    ],
                },
                {
                    "name": "show_biplot",
                    "label": "Show biplot (loading vectors)",
                    "kind": "select",
                    "default": True,
                    "options": [
                        {"value": True, "label": "Yes"},
                        {"value": False, "label": "No"},
                    ],
                },
                dict(ALPHA_OPT),
            ],
        },
        "run": factor_analysis,
    },

    "pca": {
        "name": "PCA (Principal Component Analysis)",
        "category": "Dimension Reduction",
        "group": "Dimension Reduction",
        "kind": "dataset",
        "spec": {
            "roles": [
                {
                    "name": "variables",
                    "label": "Analysis variables (2+)",
                    "kind": "variables",
                    "numeric": True,
                    "required": True,
                    "min": 2,
                },
            ],
            "levels": [],
            "options": [
                {
                    "name": "n_components",
                    "label": "Number of components",
                    "kind": "select",
                    "default": 5,
                    "options": [
                        {"value": 2, "label": "2"},
                        {"value": 3, "label": "3"},
                        {"value": 4, "label": "4"},
                        {"value": 5, "label": "5"},
                    ],
                },
            ],
        },
        "run": pca_analysis,
    },

    "cluster_analysis": {
        "name": "Cluster Analysis (K-Means)",
        "category": "Cluster Analysis",
        "group": "Dimension Reduction",
        "kind": "dataset",
        "spec": {
            "roles": [
                {
                    "name": "variables",
                    "label": "Clustering variables (2+)",
                    "kind": "variables",
                    "numeric": True,
                    "required": True,
                    "min": 2,
                },
            ],
            "levels": [],
            "options": [
                {
                    "name": "k",
                    "label": "Number of clusters (k)",
                    "kind": "select",
                    "default": 3,
                    "options": [
                        {"value": 2, "label": "2"},
                        {"value": 3, "label": "3"},
                        {"value": 4, "label": "4"},
                        {"value": 5, "label": "5"},
                    ],
                },
            ],
        },
        "run": cluster_analysis,
    },
    "hierarchical_clustering": {
        "name": "Hierarchical Clustering",
        "category": "Cluster Analysis",
        "group": "Dimension Reduction",
        "kind": "dataset",
        "spec": {
            "roles": [
                {
                    "name": "variables",
                    "label": "Clustering variables (2+)",
                    "kind": "variables",
                    "numeric": True,
                    "required": True,
                    "min": 2,
                },
            ],
            "levels": [],
            "options": [
                {
                    "name": "n_clusters",
                    "label": "Number of clusters",
                    "kind": "select",
                    "default": 3,
                    "options": [
                        {"value": 2, "label": "2"},
                        {"value": 3, "label": "3"},
                        {"value": 4, "label": "4"},
                        {"value": 5, "label": "5"},
                    ],
                },
                dict(ALPHA_OPT),
            ],
        },
        "run": hierarchical_clustering,
    },
    "discriminant_analysis": {
        "name": "Linear Discriminant Analysis",
        "category": "Multivariate",
        "group": "Dimension Reduction",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dv", "label": "Group variable", "kind": "variable",
                 "required": True},
                dict(PREDICTORS_ROLE),
            ],
            "levels": [],
            "options": [dict(ALPHA_OPT)],
        },
        "run": discriminant_analysis,
    },
    "bootstrap_ci": {
        "name": "Bootstrap Confidence Intervals",
        "category": "Estimation",
        "group": "Other",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables (1+)",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "levels": [],
            "options": [
                {"name": "estimator", "label": "Estimator",
                 "kind": "select", "default": "mean",
                 "options": [
                     {"value": "mean", "label": "Mean"},
                     {"value": "median", "label": "Median"},
                     {"value": "std", "label": "Standard Deviation"},
                     {"value": "iqr", "label": "IQR"},
                 ]},
                {"name": "n_boot", "label": "Number of bootstrap samples",
                 "kind": "number", "default": 1000, "min": 100, "max": 10000,
                 "step": 100},
                dict(ALPHA_OPT),
            ],
        },
        "run": bootstrap_ci,
    },
    "parametric_survival": {
        "name": "Parametric Survival Model",
        "category": "Survival",
        "group": "Advanced / Specialized",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "time_col", "label": "Time variable", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "event_col", "label": "Event variable (0/1)", "kind": "variable",
                 "numeric": True, "required": True},
                {"name": "group", "label": "Group variable (optional)",
                 "kind": "variable", "required": False},
            ],
            "levels": [],
            "options": [
                {"name": "model_type", "label": "Distribution",
                 "kind": "select", "default": "weibull",
                 "options": [
                     {"value": "weibull", "label": "Weibull"},
                     {"value": "exponential", "label": "Exponential"},
                     {"value": "log-normal", "label": "Log-Normal"},
                     {"value": "log-logistic", "label": "Log-Logistic"},
                 ]},
                dict(ALPHA_OPT),
            ],
        },
        "run": parametric_survival,
    },
    "permutation_test": {
        "name": "Permutation Test",
        "category": "Compare Groups",
        "group": "Other",
        "kind": "dataset",
        "spec": {
            "roles": [DV_ROLE, GROUP_ROLE],
            "levels": [dict(f) for f in GROUP_LEVELS],
            "options": [
                {"name": "stat", "label": "Test statistic",
                 "kind": "select", "default": "mean_diff",
                 "options": [
                     {"value": "mean_diff", "label": "Mean difference"},
                     {"value": "median_diff", "label": "Median difference"},
                     {"value": "cohens_d", "label": "Cohen's d"},
                     {"value": "t_stat", "label": "t-statistic"},
                 ]},
                {"name": "n_perm", "label": "Number of permutations",
                 "kind": "number", "default": 5000, "min": 100, "max": 50000,
                 "step": 100},
                dict(ALPHA_OPT),
            ],
        },
        "run": permutation_test,
    },

    # ── Diagnostics: Normality ──────────────────────────────────────────
    "shapiro_wilk": _diag_entry(
        "shapiro_wilk", "Shapiro-Wilk Test (Normality)",
        [dict(DIAG_DV)],
    ),
    "ks_normality": _diag_entry(
        "ks_normality", "Kolmogorov-Smirnov Test (Normality)",
        [dict(DIAG_DV)],
    ),
    "anderson_darling": _diag_entry(
        "anderson_darling", "Anderson-Darling Test (Normality)",
        [dict(DIAG_DV)],
    ),
    "jarque_bera": _diag_entry(
        "jarque_bera", "Jarque-Bera Test (Normality)",
        [dict(DIAG_DV)],
    ),
    "dagostino": _diag_entry(
        "dagostino", "D'Agostino-Pearson Test (Normality)",
        [dict(DIAG_DV)],
    ),

    # ── Diagnostics: Homogeneity of Variance ────────────────────────────
    "levene_test": _diag_entry(
        "levene_test", "Levene's Test (Variance Homogeneity)",
        DIAG_DV_GROUP,
    ),
    "bartlett_test": _diag_entry(
        "bartlett_test", "Bartlett's Test (Variance Homogeneity)",
        DIAG_DV_GROUP,
    ),
    "fligner_killeen": _diag_entry(
        "fligner_killeen", "Fligner-Killeen Test (Variance Homogeneity)",
        DIAG_DV_GROUP,
    ),
    "brown_forsythe": _diag_entry(
        "brown_forsythe", "Brown-Forsythe Test (Variance Homogeneity)",
        DIAG_DV_GROUP,
    ),
    "cochran_c": _diag_entry(
        "cochran_c", "Cochran's C Test (Outlier Variance)",
        DIAG_DV_GROUP,
    ),

    # ── Diagnostics: Regression Residuals ───────────────────────────────
    "rainbow_test": _diag_entry(
        "rainbow_test", "Rainbow Test (Linearity)",
        [dict(DIAG_DV), dict(DIAG_PRED)],
    ),
    "durbin_watson": _diag_entry(
        "durbin_watson", "Durbin-Watson Test (Autocorrelation)",
        [dict(DIAG_DV), dict(DIAG_PRED)],
    ),
    "breusch_pagan": _diag_entry(
        "breusch_pagan", "Breusch-Pagan Test (Heteroscedasticity)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),
    "white_test": _diag_entry(
        "white_test", "White's Test (Heteroscedasticity)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),

    # ── Diagnostics: Outlier Detection ──────────────────────────────────
    "grubbs": _diag_entry(
        "grubbs", "Grubbs' Test (Outlier Detection)",
        [dict(DIAG_DV)],
    ),
    "rosner": _diag_entry(
        "rosner", "Rosner's Test (Multiple Outliers)",
        [dict(DIAG_DV)],
        options=[
            {"name": "max_outliers", "label": "Max outliers to test",
             "kind": "number", "default": 3, "min": 1, "max": 20, "step": 1},
            dict(ALPHA_OPT),
        ],
    ),
    "mahalanobis": _diag_entry(
        "mahalanobis", "Mahalanobis Distance (Multivariate Outliers)",
        [dict(DIAG_MULTI2)],
    ),
    "iqr_outliers": _diag_entry(
        "iqr_outliers", "IQR Method (Outlier Detection)",
        [dict(DIAG_DV)],
    ),

    # ── Diagnostics: Multicollinearity ──────────────────────────────────
    "vif": _diag_entry(
        "vif", "Variance Inflation Factor (Multicollinearity)",
        [dict(DIAG_PREDS2)],
    ),
    "condition_index": _diag_entry(
        "condition_index", "Condition Index (Multicollinearity)",
        [dict(DIAG_PREDS2)],
    ),

    # ── Diagnostics: Influence ──────────────────────────────────────────
    "cooks_distance": _diag_entry(
        "cooks_distance", "Cook's Distance (Influential Points)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),
    "dffits": _diag_entry(
        "dffits", "DFFITS (Influential Points)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),
    "leverage": _diag_entry(
        "leverage", "Leverage (Influential Points)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),
    "dfbetas": _diag_entry(
        "dfbetas", "DFBETAs (Influential Points)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),

    # ── Diagnostics: Multicollinearity (new) ───────────────────────────
    "tolerance": _diag_entry(
        "tolerance", "Tolerance (Multicollinearity)",
        [dict(DIAG_PREDS2)],
    ),

    # ── Diagnostics: Sphericity ────────────────────────────────────────
    "mauchly_sphericity": _diag_entry(
        "mauchly_sphericity", "Mauchly's Test of Sphericity",
        [dict(VARIABLES_ROLE)],
    ),

    # ── Diagnostics: Robust Outliers ───────────────────────────────────
    "robust_outliers_mcd": _diag_entry(
        "robust_outliers_mcd", "Robust Outlier Detection (MCD)",
        [dict(DIAG_MULTI2)],
        options=[dict(ALPHA_OPT)],
    ),

    # ── Diagnostics: New Additions ──────────────────────────────────────
    "chi2_variance": _diag_entry(
        "chi2_variance", "χ² Test for Population Variance",
        [dict(DIAG_DV)],
        options=[
            {"name": "sigma0", "label": "Hypothesized σ₀", "kind": "number",
             "default": 1.0, "min": 0.0001, "step": "any"},
            dict(ALPHA_OPT),
        ],
    ),
    "reset_test": _diag_entry(
        "reset_test", "Ramsey RESET Test (Specification)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
    ),
    "breusch_godfrey": _diag_entry(
        "breusch_godfrey", "Breusch-Godfrey Test (Serial Correlation)",
        [dict(DIAG_DV), dict(PREDICTORS_ROLE)],
        options=[
            {"name": "lags", "label": "Number of lags", "kind": "number",
             "default": 2, "min": 1, "max": 50, "step": 1},
            dict(ALPHA_OPT),
        ],
    ),
    "chow_test": _diag_entry(
        "chow_test", "Chow Test (Structural Break)",
        [dict(DIAG_DV), dict(DIAG_PRED)],
        options=[
            {"name": "break_frac", "label": "Break fraction", "kind": "number",
             "default": 0.5, "min": 0.1, "max": 0.9, "step": 0.05},
            dict(ALPHA_OPT),
        ],
    ),
    "mardia": _diag_entry(
        "mardia", "Mardia's Test (Multivariate Normality)",
        [dict(DIAG_MULTI2)],
    ),
    "bartlett_sphericity": _diag_entry(
        "bartlett_sphericity", "Bartlett's Test of Sphericity",
        [dict(DIAG_MULTI2)],
    ),
    "ljung_box": _diag_entry(
        "ljung_box", "Ljung-Box Test (Autocorrelation)",
        [dict(DIAG_DV)],
        options=[
            {"name": "lags", "label": "Number of lags", "kind": "number",
             "default": 10, "min": 1, "max": 50, "step": 1},
            dict(ALPHA_OPT),
        ],
    ),
    "von_neumann": _diag_entry(
        "von_neumann", "von Neumann Ratio Test (Randomness)",
        [dict(DIAG_DV)],
    ),
    "kpss": _diag_entry(
        "kpss", "KPSS Test (Stationarity)",
        [dict(DIAG_DV)],
    ),
    "adf": _diag_entry(
        "adf", "Augmented Dickey-Fuller Test (Unit Root)",
        [dict(DIAG_DV)],
    ),
    "pettitt": _diag_entry(
        "pettitt", "Pettitt Test (Change Point)",
        [dict(DIAG_DV)],
    ),
    "transformation_explorer": _diag_entry(
        "transformation_explorer", "Data Transformation Explorer",
        [dict(DIAG_DV)],
    ),
    # ── Tabulation ──────────────────────────────────────────────────────
    "tab_frequency": {
        "name": "Frequency Tables",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [
                {"name": "nbins", "label": "Number of bins",
                 "kind": "number", "default": 10, "min": 2, "max": 50},
                {"name": "show_cumulative", "label": "Show cumulative frequency",
                 "kind": "checkbox", "default": True},
            ],
        },
        "run": tab_frequency,
    },
    "tab_relative_frequency": {
        "name": "Relative Frequency Tables",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [
                {"name": "nbins", "label": "Number of bins",
                 "kind": "number", "default": 10, "min": 2, "max": 50},
            ],
        },
        "run": tab_relative_frequency,
    },
    "tab_cumulative_frequency": {
        "name": "Cumulative Frequency Tables",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [
                {"name": "nbins", "label": "Number of bins",
                 "kind": "number", "default": 10, "min": 2, "max": 50},
            ],
        },
        "run": tab_cumulative_frequency,
    },
    "tab_pivot": {
        "name": "Pivot Table",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "row", "label": "Row variable",
                 "kind": "variable", "required": True},
                {"name": "column", "label": "Column variable",
                 "kind": "variable", "required": True},
                {"name": "values", "label": "Values (numeric)",
                 "kind": "variable", "numeric": True, "required": True},
            ],
            "options": [
                {"name": "aggfunc", "label": "Aggregation function",
                 "kind": "select", "default": "mean",
                 "options": [
                     {"value": "mean", "label": "Mean"},
                     {"value": "sum", "label": "Sum"},
                     {"value": "count", "label": "Count"},
                     {"value": "median", "label": "Median"},
                     {"value": "min", "label": "Min"},
                     {"value": "max", "label": "Max"},
                     {"value": "std", "label": "Std Dev"},
                 ]},
            ],
        },
        "run": tab_pivot,
    },
    "tab_distribution_summary": {
        "name": "Distribution Summary",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [
                {"name": "nbins", "label": "Number of bins",
                 "kind": "number", "default": 10, "min": 2, "max": 50},
            ],
        },
        "run": tab_distribution_summary,
    },
    "tab_crosstab_2x2": {
        "name": "2×2 Contingency Table",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "row", "label": "Row variable",
                 "kind": "variable", "required": True},
                {"name": "column", "label": "Column variable",
                 "kind": "variable", "required": True},
            ],
            "options": [
                {"name": "show_expected", "label": "Show expected frequencies",
                 "kind": "checkbox", "default": True},
                {"name": "show_heatmap", "label": "Show heatmap",
                 "kind": "checkbox", "default": True},
                {"name": "show_deviations", "label": "Show observed vs expected",
                 "kind": "checkbox", "default": True},
            ],
        },
        "run": tab_crosstab_2x2,
    },
    "tab_crosstab_rxc": {
        "name": "R×C Contingency Table",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "row", "label": "Row variable",
                 "kind": "variable", "required": True},
                {"name": "column", "label": "Column variable",
                 "kind": "variable", "required": True},
            ],
            "options": [
                {"name": "show_expected", "label": "Show expected frequencies",
                 "kind": "checkbox", "default": True},
                {"name": "show_heatmap", "label": "Show heatmap",
                 "kind": "checkbox", "default": True},
                {"name": "show_row_pct", "label": "Show row percentages",
                 "kind": "checkbox", "default": True},
                {"name": "show_col_pct", "label": "Show column percentages",
                 "kind": "checkbox", "default": True},
            ],
        },
        "run": tab_crosstab_rxc,
    },
    "tab_proportion": {
        "name": "Proportion Tables",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Categorical variables",
                 "kind": "variables", "required": True, "min": 1},
            ],
            "options": [],
        },
        "run": tab_proportion,
    },
    "tab_diagnostic_accuracy": {
        "name": "Diagnostic Accuracy",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "test", "label": "Test/diagnostic variable (numeric)",
                 "kind": "variable", "numeric": True, "required": True},
                {"name": "reference", "label": "Reference/gold standard (binary)",
                 "kind": "variable", "required": True},
            ],
            "options": [
                {"name": "cutoff", "label": "Cutoff value (optional)",
                 "kind": "number", "default": None},
            ],
        },
        "run": tab_diagnostic_accuracy,
    },
    "tab_agreement": {
        "name": "Inter-Rater Agreement",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "rater1", "label": "Rater 1",
                 "kind": "variable", "required": True},
                {"name": "rater2", "label": "Rater 2",
                 "kind": "variable", "required": True},
            ],
            "options": [],
        },
        "run": tab_agreement,
    },
    "tab_regression_coefficients": {
        "name": "Regression Coefficients",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dependent", "label": "Dependent variable",
                 "kind": "variable", "numeric": True, "required": True},
                {"name": "predictors", "label": "Predictor variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [
                {"name": "include_intercept", "label": "Include intercept",
                 "kind": "checkbox", "default": True},
            ],
        },
        "run": tab_regression_coefficients,
    },
    "tab_anova": {
        "name": "One-Way ANOVA Table",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dependent", "label": "Dependent variable",
                 "kind": "variable", "numeric": True, "required": True},
                {"name": "factor", "label": "Factor variable",
                 "kind": "variable", "required": True},
            ],
            "options": [],
        },
        "run": tab_anova,
    },
    "tab_effect_sizes": {
        "name": "Effect Size Table",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "group", "label": "Grouping variable",
                 "kind": "variable", "required": True},
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [],
        },
        "run": tab_effect_sizes,
    },
    "tab_odds_ratio": {
        "name": "Odds Ratio & Relative Risk",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "exposure", "label": "Exposure variable",
                 "kind": "variable", "required": True},
                {"name": "outcome", "label": "Outcome variable",
                 "kind": "variable", "required": True},
            ],
            "options": [],
        },
        "run": tab_odds_ratio,
    },
    "tab_outliers": {
        "name": "Outlier Detection",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
            ],
            "options": [
                {"name": "method", "label": "Detection method",
                 "kind": "select", "default": "iqr",
                 "options": [
                     {"value": "iqr", "label": "IQR Method"},
                     {"value": "zscore", "label": "Z-Score Method"},
                 ]},
                {"name": "threshold", "label": "Threshold",
                 "kind": "number", "default": 1.5, "min": 0.5, "max": 5, "step": 0.1},
            ],
        },
        "run": tab_outliers,
    },
    "tab_posthoc": {
        "name": "Post-Hoc Comparisons",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "dependent", "label": "Dependent variable",
                 "kind": "variable", "numeric": True, "required": True},
                {"name": "factor", "label": "Factor variable",
                 "kind": "variable", "required": True},
            ],
            "options": [
                {"name": "method", "label": "Correction method",
                 "kind": "select", "default": "tukey",
                 "options": [
                     {"value": "tukey", "label": "Tukey HSD"},
                     {"value": "bonferroni", "label": "Bonferroni"},
                     {"value": "scheffe", "label": "Scheffé"},
                     {"value": "none", "label": "Uncorrected"},
                 ]},
            ],
        },
        "run": tab_posthoc,
    },
    "tab_multiple_testing": {
        "name": "Multiple Testing Correction",
        "category": "Tabulation",
        "group": "Tabulation",
        "kind": "dataset",
        "spec": {
            "roles": [
                {"name": "variables", "label": "Numeric variables",
                 "kind": "variables", "numeric": True, "required": True, "min": 1},
                {"name": "group", "label": "Grouping variable",
                 "kind": "variable", "required": True},
            ],
            "options": [
                {"name": "corrections", "label": "Corrections",
                 "kind": "select", "default": "all",
                 "options": [
                     {"value": "all", "label": "All (Bonferroni, Holm, BH)"},
                     {"value": "bonferroni", "label": "Bonferroni only"},
                     {"value": "holm", "label": "Holm only"},
                     {"value": "bh", "label": "Benjamini-Hochberg only"},
                 ]},
            ],
        },
        "run": tab_multiple_testing,
    },
}


# ── R-backed analyses (Phase R1) ─────────────────────────────────────────────
# Registered like any other test: ``kind: "r"`` loads the dataset and calls the
# adapter's ``run(df, dataset_id, **params)``. The R bridge serializes the
# selected columns and returns a result built by the domain's assembler.

def _register_r_tests() -> None:
    from r_runner import make_r_test
    import survival_methods as _survival_methods

    def _role(name, label, required=True):
        return {"name": name, "label": label, "kind": "variable", "required": required}

    def _preds(label="Predictors"):
        return {"name": "predictors", "label": label, "kind": "variables", "min": 1}

    def _sel(name, label, options, default):
        return {
            "name": name, "label": label, "kind": "select", "default": default,
            "options": [{"value": v, "label": l} for v, l in options],
        }

    def _num(name, label, default, lo=None, hi=None, step=None):
        f = {"name": name, "label": label, "kind": "number", "default": default}
        if lo is not None:
            f["min"] = lo
        if hi is not None:
            f["max"] = hi
        if step is not None:
            f["step"] = step
        return f

    def _r(name, action, roles, multi=(), options=(), builder=_survival_methods.assemble,
           group="Advanced / Specialized", category=None):
        # Roles of kind "variables" are multi-column selectors; everything else
        # is a single-column role.
        single = [r["name"] for r in roles if r.get("kind") != "variables"]
        multi_names = [r["name"] for r in roles if r.get("kind") == "variables"]
        TEST_REGISTRY[f"r_{action}"] = {
            "name": name,
            "category": category or group,
            "group": group,
            "kind": "r",
            # Publication tables show value and variable labels (_with_labels).
            "labels": group == "Reporting",
            "spec": {"roles": list(roles), "levels": [], "options": list(options)},
            "run": make_r_test(
                action,
                roles=single,
                multi_roles=multi_names,
                options=[o["name"] for o in options],
                builder=builder,
            ),
        }

    # ── survival analysis (Phase R2) ──
    SURV = "Advanced / Specialized"
    _r("Cox PH Assumptions (Schoenfeld)", "cox_assumptions",
       [_role("time", "Time"), _role("status", "Event status"), _preds()],
       group=SURV, category="Survival Analysis")
    _r("Cox Model with Time-Varying Covariates", "cox_time_varying",
       [_role("start", "Start time"), _role("stop", "Stop time"),
        _role("status", "Event status"), _preds()],
       group=SURV, category="Survival Analysis")
    _r("Cox Frailty Model", "cox_frailty",
       [_role("time", "Time"), _role("status", "Event status"),
        _role("cluster", "Cluster / group"), _preds()],
       group=SURV, category="Survival Analysis")
    _r("Fine-Gray Competing-Risks Regression", "finegray",
       [_role("time", "Time"), _role("status", "Event type (0/1/2…)"), _preds()],
       options=[_num("cause", "Cause of interest", 1, 1, 9, 1)],
       group=SURV, category="Survival Analysis")
    _r("Cause-Specific Hazard Model", "cause_specific",
       [_role("time", "Time"), _role("status", "Event type (0/1/2…)"), _preds()],
       options=[_num("cause", "Cause of interest", 1, 1, 9, 1)],
       group=SURV, category="Survival Analysis")
    _r("Restricted Mean Survival Time", "rmst",
       [_role("time", "Time"), _role("status", "Event status"), _role("arm", "Group (0/1)")],
       options=[_num("tau", "Truncation time (blank = max)", 0, 0, None, 0.1)],
       group=SURV, category="Survival Analysis")
    _r("Accelerated Failure Time Model", "aft",
       [_role("time", "Time"), _role("status", "Event status"), _preds()],
       options=[_sel("dist", "Distribution", [
           ("weibull", "Weibull"), ("exponential", "Exponential"),
           ("lognormal", "Log-normal"), ("loglogistic", "Log-logistic"),
           ("gaussian", "Gaussian")], "weibull")],
       group=SURV, category="Survival Analysis")
    _r("Time-Dependent ROC / AUC", "tdroc",
       [_role("time", "Time"), _role("status", "Event status"),
        _role("marker", "Marker / risk score")],
       options=[_num("cause", "Cause", 1, 1, 9, 1)],
       group=SURV, category="Survival Analysis")
    _r("Kaplan-Meier Curves (R)", "survival_curves",
       [_role("time", "Time"), _role("status", "Event status"),
        _role("group", "Group (optional)", required=False)],
       group=SURV, category="Survival Analysis")

    # ── clinical prediction models (Phase R2) ──
    PRED = "Prediction & Accuracy"
    model_type_opt = _sel("model_type", "Model type",
                          [("logistic", "Logistic"), ("cox", "Cox proportional hazards")],
                          "logistic")
    _r("Prediction Model Validation", "prediction_validate",
       [_role("outcome", "Outcome (logistic)", required=False),
        _role("time", "Time (Cox)", required=False),
        _role("status", "Event status (Cox)", required=False),
        _preds()],
       options=[model_type_opt, _num("B", "Bootstrap resamples", 200, 20, 2000, 10),
                _num("seed", "Random seed", 20261009, 1, 2147483647, 1)],
       group=PRED, category="Clinical Prediction Models")
    _r("Calibration Curve", "prediction_calibration",
       [_role("outcome", "Outcome (binary)"), _preds()],
       options=[_sel("model_type", "Model type",
                     [("logistic", "Logistic")], "logistic"),
                _num("B", "Bootstrap resamples", 200, 20, 2000, 10),
                _num("seed", "Random seed", 20261009, 1, 2147483647, 1)],
       group=PRED, category="Clinical Prediction Models")
    _r("Decision Curve Analysis", "decision_curve",
       [_role("outcome", "Outcome (binary)", required=False),
        _role("time", "Time (survival)", required=False),
        _role("status", "Event status (survival)", required=False),
        _preds()],
       options=[_sel("outcome_type", "Outcome type",
                     [("binary", "Binary"), ("survival", "Survival")], "binary")],
       group=PRED, category="Clinical Prediction Models")
    _r("Penalized Cox (Elastic Net)", "penalized_cox",
       [_role("time", "Time"), _role("status", "Event status"), _preds()],
       options=[_num("alpha", "Elastic-net alpha (1 = lasso)", 1, 0, 1, 0.1),
                _num("nfolds", "CV folds", 10, 3, 20, 1),
                _num("seed", "Random seed", 20261009, 1, 2147483647, 1)],
       group=PRED, category="Clinical Prediction Models")
    _r("ROC Comparison (DeLong)", "roc_compare",
       [_role("outcome", "Outcome (binary)"), _role("marker1", "Marker 1"),
        _role("marker2", "Marker 2")],
       group=PRED, category="Clinical Prediction Models")

    # ── reporting / publication tables (Phase R3) ──
    import reporting_methods as _reporting_methods

    def _check(name, label, default=False):
        return {"name": name, "label": label, "kind": "checkbox", "default": default}

    REP = "Reporting"
    _r("Table 1 — Baseline Characteristics", "summary_table",
       [{"name": "variables", "label": "Variables", "kind": "variables", "min": 1},
        _role("strata", "Group / strata (optional)", required=False)],
       options=[
           _sel("test", "Group test", [
               ("auto", "Automatic"), ("parametric", "Parametric"),
               ("nonparametric", "Non-parametric")], "auto"),
           _sel("missing", "Missing values", [
               ("ifany", "If any"), ("always", "Always"), ("no", "None")], "ifany"),
           _check("add_p", "p-value"), _check("add_overall", "Overall column"),
           _check("add_n", "N column"), _check("add_ci", "95% CI"),
           _check("add_difference", "Difference"),
           _check("add_q", "FDR-adjusted p"),
       ],
       builder=_reporting_methods.assemble, group=REP, category="Descriptive Tables")
    _r("Cross-tabulation Table", "cross_table",
       [_role("row", "Row variable"), _role("column", "Column variable")],
       options=[_sel("percent", "Percentages", [
           ("column", "Column %"), ("row", "Row %"), ("cell", "Cell %")], "column"),
           _check("add_p", "p-value")],
       builder=_reporting_methods.assemble, group=REP, category="Descriptive Tables")
    _r("Continuous Outcome by Group", "continuous_table",
       [_role("outcome", "Continuous outcome"), _role("by", "Group variable")],
       options=[_check("add_p", "p-value")],
       builder=_reporting_methods.assemble, group=REP, category="Descriptive Tables")
    _r("Univariate Regression (screening)", "univariate_regression",
       [_role("outcome", "Outcome", required=False),
        _role("time", "Time (Cox)", required=False),
        _role("status", "Event status (Cox)", required=False),
        _preds()],
       options=[_sel("model_type", "Model type",
                     [("linear", "Linear"), ("logistic", "Logistic"), ("cox", "Cox")],
                     "logistic")],
       builder=_reporting_methods.assemble, group=REP, category="Model Tables")
    _r("Regression Table", "regression_table",
       [_role("outcome", "Outcome", required=False),
        _role("time", "Time (Cox)", required=False),
        _role("status", "Event status (Cox)", required=False),
        _preds()],
       options=[_sel("model_type", "Model type",
                     [("linear", "Linear"), ("logistic", "Logistic"), ("cox", "Cox")],
                     "logistic")],
       builder=_reporting_methods.assemble, group=REP, category="Model Tables")
    _r("Survival Summary Table", "survival_table",
       [_role("time", "Time"), _role("status", "Event status"),
        _role("group", "Group (optional)", required=False)],
       builder=_reporting_methods.assemble, group=REP, category="Survival Tables")

    # ── mixed models + missing data (Phase R4 / R4.5) ──
    import mixed_methods as _mixed_methods

    def _vars(name, label, min_vars=1):
        return {"name": name, "label": label, "kind": "variables", "min": min_vars}

    def _text(name, label, default="", placeholder=None, multiline=False, rows=None):
        f = {"name": name, "label": label, "kind": "text", "default": default}
        if placeholder:
            f["placeholder"] = placeholder
        if multiline:
            f["multiline"] = True
        if rows:
            f["rows"] = rows
        return f

    MIX = "Mixed Models"
    mixed_common_roles = [
        _role("y", "Dependent variable"),
        _vars("fixed", "Fixed effects"),
        _vars("random", "Random slopes (optional)", min_vars=0),
        _vars("group", "Grouping variable(s)"),
    ]
    re_opt = _text("re_terms", "Advanced random terms (one per line, e.g. 1 | school/class)",
                   placeholder="1 | id\n1 | school/class", multiline=True)
    _r("Linear Mixed Model", "linear_mixed",
       mixed_common_roles,
       options=[_check("reml", "REML estimation", True),
                _sel("p_method", "p-values", [
                    ("satterthwaite", "Satterthwaite"), ("kenward-roger", "Kenward-Roger"),
                    ("asymptotic", "Asymptotic (z)")], "satterthwaite"),
                _check("type3", "Type III tests"), _check("robust", "Cluster-robust SE (CR2)"),
                re_opt],
       builder=_mixed_methods.assemble, group=MIX, category="Linear Mixed")
    _r("Generalized Linear Mixed Model", "glmm",
       mixed_common_roles,
       options=[_sel("family", "Family", [
           ("binomial", "Binomial"), ("poisson", "Poisson"), ("nbinom", "Negative binomial (NB2)"),
           ("nbinom1", "Negative binomial (NB1)"), ("gamma", "Gamma"), ("beta", "Beta"),
           ("tweedie", "Tweedie"), ("gaussian", "Gaussian")], "binomial"),
           _check("zero_inflated", "Zero-inflated"), _check("type3", "Type III tests"),
           re_opt],
       builder=_mixed_methods.assemble, group=MIX, category="Generalized Mixed")
    _r("Mixed Model for Repeated Measures", "mmrm",
       [_role("outcome", "Outcome"), _role("time", "Time (factor)"),
        _role("subject", "Subject id"), _vars("group", "Treatment group (optional)", min_vars=0),
        _vars("covariates", "Covariates (optional)", min_vars=0)],
       options=[_sel("cov_struct", "Covariance structure", [
           ("us", "Unstructured"), ("ar1", "AR(1)"), ("cs", "Compound symmetry"),
           ("toep", "Toeplitz"), ("ad", "Ante-dependence")], "us")],
       builder=_mixed_methods.assemble, group=MIX, category="Repeated Measures")
    _r("Generalized Estimating Equations", "gee",
       [_role("y", "Dependent variable"), _vars("fixed", "Fixed effects"),
        _role("group", "Cluster / subject id")],
       options=[_sel("family", "Family", [
           ("gaussian", "Gaussian"), ("binomial", "Binomial"), ("poisson", "Poisson")], "gaussian"),
           _sel("corstr", "Working correlation", [
               ("exchangeable", "Exchangeable"), ("independence", "Independence"),
               ("ar1", "AR(1)"), ("unstructured", "Unstructured")], "exchangeable")],
       builder=_mixed_methods.assemble, group=MIX, category="GEE")
    _r("Ordinal Mixed Model", "ordinal_mixed",
       mixed_common_roles,
       options=[_sel("link", "Link", [("logit", "Logit"), ("probit", "Probit"),
                                      ("cloglog", "Complementary log-log")], "logit"), re_opt],
       builder=_mixed_methods.assemble, group=MIX, category="Ordinal")
    _r("Estimated Marginal Means", "emmeans_compare",
       mixed_common_roles,
       options=[_text("spec", "Factor for EMMs", placeholder="e.g. trt"),
                _text("by", "Slice by (optional)", placeholder="e.g. time"),
                _sel("contrast", "Contrast", [
                    ("pairwise", "Pairwise"), ("trt.vs.ctrl", "Treatment vs control"),
                    ("eff", "Effect (deviation)"), ("poly", "Polynomial"),
                    ("consec", "Consecutive")], "pairwise")],
       builder=_mixed_methods.assemble, group=MIX, category="Estimated Marginal Means")
    _r("Simple Slopes", "mixed_slopes",
       mixed_common_roles,
       options=[_text("trend_var", "Continuous variable (slope)", placeholder="e.g. time"),
                _text("spec", "Factor to compare slopes across", placeholder="e.g. trt")],
       builder=_mixed_methods.assemble, group=MIX, category="Estimated Marginal Means")
    _r("Cluster Influence", "mixed_influence",
       mixed_common_roles,
       builder=_mixed_methods.assemble, group=MIX, category="Diagnostics")
    _r("Mixed-Model Diagnostics", "mixed_diagnostics",
       mixed_common_roles,
       options=[_sel("family", "Family", [
           ("gaussian", "Gaussian"), ("binomial", "Binomial"), ("poisson", "Poisson")], "gaussian")],
       builder=_mixed_methods.assemble, group=MIX, category="Diagnostics")
    _r("Missing-Data Patterns", "missing_patterns",
       [_vars("variables", "Variables")],
       builder=_mixed_methods.assemble, group=MIX, category="Missing Data")
    _r("Multiple Imputation (pooled)", "multiple_imputation",
       [_role("outcome", "Outcome"), _vars("predictors", "Predictors"),
        _role("time", "Time (Cox)", required=False),
        _role("status", "Event status (Cox)", required=False)],
       options=[_sel("model_type", "Analysis model", [
           ("linear", "Linear"), ("logistic", "Logistic"), ("cox", "Cox")], "linear"),
           _num("m", "Imputations (m)", 5, 2, 50, 1),
           _num("maxit", "Iterations", 5, 1, 50, 1),
           _num("seed", "Seed", 123, 0, None, 1)],
       builder=_mixed_methods.assemble, group=MIX, category="Missing Data")

    # ── psychometrics / SEM / IRT (Phase R5) ──
    import psych_methods as _psych_methods

    PSY = "Psychometrics"
    sem_model_opt = _text("model", "lavaan model syntax",
                          default="F1 =~ x1 + x2 + x3\nF2 =~ x4 + x5 + x6",
                          placeholder="F1 =~ x1 + x2 + x3", multiline=True, rows=6)
    _r("Exploratory Factor Analysis", "efa",
       [_vars("variables", "Items / indicators")],
       options=[_num("nfactors", "Factors", 1, 1, 20, 1),
                _sel("rotation", "Rotation", [
                    ("oblimin", "Oblimin"), ("varimax", "Varimax"),
                    ("promax", "Promax"), ("none", "None")], "oblimin"),
                _sel("fm", "Extraction", [
                    ("minres", "Minres"), ("ml", "Maximum likelihood"),
                    ("pa", "Principal axis")], "minres"),
                _check("polychoric", "Polychoric correlations"),
                _check("parallel", "Parallel analysis")],
       builder=_psych_methods.assemble, group=PSY, category="Factor Analysis")
    _r("Reliability (omega / alpha)", "reliability",
       [_vars("variables", "Items")],
       options=[_num("nfactors", "Factors", 1, 1, 10, 1)],
       builder=_psych_methods.assemble, group=PSY, category="Reliability")
    _r("Item Analysis", "item_analysis",
       [_vars("variables", "Items")],
       builder=_psych_methods.assemble, group=PSY, category="Reliability")
    _r("Confirmatory Factor Analysis", "cfa",
       [_vars("variables", "Indicators")],
       options=[sem_model_opt,
                _sel("estimator", "Estimator", [
                    ("ML", "ML"), ("MLR", "MLR (robust)"), ("WLSMV", "WLSMV")], "ML"),
                _sel("missing", "Missing", [
                    ("listwise", "Listwise"), ("fiml", "FIML")], "listwise")],
       builder=_psych_methods.assemble, group=PSY, category="SEM / CFA")
    _r("Structural Equation Model", "sem",
       [_vars("variables", "Observed variables")],
       options=[sem_model_opt,
                _sel("estimator", "Estimator", [
                    ("ML", "ML"), ("MLR", "MLR (robust)"), ("WLSMV", "WLSMV")], "ML"),
                _sel("missing", "Missing", [
                    ("listwise", "Listwise"), ("fiml", "FIML")], "listwise")],
       builder=_psych_methods.assemble, group=PSY, category="SEM / CFA")
    _r("Latent Growth Curve", "growth",
       [_vars("variables", "Indicators (repeated measures)")],
       options=[sem_model_opt,
                _sel("estimator", "Estimator", [("ML", "ML"), ("MLR", "MLR (robust)")], "ML"),
                _sel("missing", "Missing", [
                    ("listwise", "Listwise"), ("fiml", "FIML")], "listwise")],
       builder=_psych_methods.assemble, group=PSY, category="SEM / CFA")
    _r("Item Response Theory", "irt",
       [_vars("variables", "Items")],
       options=[_sel("itemtype", "Model", [
           ("Rasch", "Rasch (1PL)"), ("2PL", "2PL"), ("3PL", "3PL"),
           ("graded", "Graded response"), ("gpcm", "GPCM"),
           ("nominal", "Nominal")], "graded"),
           _num("dim", "Dimensions", 1, 1, 5, 1)],
       builder=_psych_methods.assemble, group=PSY, category="IRT")
    _r("Differential Item Functioning", "dif",
       [_vars("variables", "Dichotomous items"), _role("group", "Group variable")],
       options=[_sel("method", "Method", [
           ("MH", "Mantel-Haenszel"), ("logistic", "Logistic regression")], "MH")],
       builder=_psych_methods.assemble, group=PSY, category="DIF")

    # ── causal inference (Phase R6) ──
    import causal_methods as _causal_methods

    CIV = "Causal Inference"
    treat_role = _role("treatment", "Treatment / exposure")
    outcome_role = _role("outcome", "Outcome")
    cov_role = _vars("covariates", "Covariates")
    _r("Propensity-Score Matching", "ps_match",
       [treat_role, outcome_role, cov_role],
       options=[_sel("method", "Matching method", [
           ("nearest", "Nearest neighbour"), ("optimal", "Optimal"),
           ("full", "Full matching"), ("genetic", "Genetic")], "nearest"),
           _num("ratio", "Match ratio", 1, 1, 10, 1),
           _text("caliper", "Caliper (optional, e.g. 0.2)", placeholder="0.2"),
           _sel("estimand", "Estimand", [
               ("ATT", "ATT"), ("ATE", "ATE"), ("ATC", "ATC")], "ATT")],
       builder=_causal_methods.assemble, group=CIV, category="Matching & Weighting")
    _r("Propensity-Score Weighting", "ps_weight",
       [treat_role, outcome_role, cov_role],
       options=[_sel("estimand", "Estimand", [
           ("ATE", "ATE"), ("ATT", "ATT"), ("ATO", "ATO (overlap)")], "ATE"),
           _sel("method", "Weights", [
               ("glm", "GLM"), ("glm2", "GLM (quadratic)"), ("gbm", "GBM")], "glm"),
           _check("stabilize", "Stabilize weights")],
       builder=_causal_methods.assemble, group=CIV, category="Matching & Weighting")
    _r("Doubly-Robust AIPW", "aipw",
       [treat_role, outcome_role, cov_role],
       options=[_sel("outcome_type", "Outcome type", [
           ("continuous", "Continuous"), ("binary", "Binary")], "continuous"),
           _num("trim", "Propensity trim", 0.01, 0, 0.25, 0.01)],
       builder=_causal_methods.assemble, group=CIV, category="Doubly-Robust")
    _r("Causal Mediation", "mediation",
       [treat_role, _role("mediator", "Mediator"), outcome_role, cov_role],
       options=[_num("boot", "Bootstrap replications", 500, 0, 5000, 100)],
       builder=_causal_methods.assemble, group=CIV, category="Mediation")
    _r("Difference-in-Differences", "did",
       [outcome_role, _role("group", "Group (treated/control)"),
        _role("time", "Time (pre/post)"), _vars("covariates", "Covariates (optional)", min_vars=0)],
       builder=_causal_methods.assemble, group=CIV, category="Difference-in-Differences")
    _r("Causal DAG (adjustment sets)", "dag",
       [],
       options=[_text("dag", "DAG (dagitty syntax)",
                      default="dag { X -> Y; Z -> X; Z -> Y }",
                      placeholder="dag { X -> Y; Z -> X; Z -> Y }", multiline=True, rows=5),
                _text("exposure", "Exposure node", default="X", placeholder="X"),
                _text("outcome", "Outcome node", default="Y", placeholder="Y")],
       builder=_causal_methods.assemble, group=CIV, category="DAG")

    # ── Bayesian inference (BayesFactor) ──
    import bayes_methods as _bayes_methods

    BAYES = "Bayesian"
    _draws = _num("iterations", "Posterior draws", 10000, 1000, 100000, 1000)
    _seed = _num("seed", "Random seed", 20261009, 1, 2147483647, 1)
    _rscale = _num("rscale", "Prior scale (rscale)", 0.707, 0.001, 10, 0.001)
    _direction = _sel("direction", "Directional hypothesis", [
        ("greater", "Greater than 0 (one-sided)"),
        ("less", "Less than 0 (one-sided)")], "greater")
    _r("Bayesian t-test", "bayes_ttest",
       [_role("x", "Sample 1"), _role("y", "Sample 2 (optional)", required=False)],
       options=[_check("paired", "Paired samples"),
                _num("mu", "Null value (one-sample)", 0),
                _rscale,
                _draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian ANOVA", "bayes_anova",
       [_role("dv", "Outcome"), _role("group", "Grouping variable")],
       options=[_draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian Linear Regression", "bayes_regression",
       [_role("dv", "Outcome"), _preds()],
       options=[_draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian Correlation", "bayes_correlation",
       [_role("x", "Variable X"), _role("y", "Variable Y")],
       options=[_draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian Binomial Test", "bayes_proportion",
       [],
       options=[_num("successes", "Successes", 1, 0, 1000000, 1),
                _num("n", "Trials", 10, 1, 1000000, 1),
                _num("p", "Null proportion", 0.5, 0.0001, 0.9999, 0.01),
                _draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")

    # ── Bayesian inference — Tier 1 extensions ──
    _r("Directional Bayesian t-test", "bayes_ttest_directional",
       [_role("x", "Sample 1"), _role("y", "Sample 2 (optional)", required=False)],
       options=[_check("paired", "Paired samples"),
                _num("mu", "Null value (one-sample)", 0),
                _direction,
                _rscale,
                _draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian Contingency Table", "bayes_contingency",
       [_role("row", "Row variable (categorical)"),
        _role("col", "Column variable (categorical)")],
       options=[_sel("sampling", "Sampling plan", [
           ("jointMulti", "Joint multinomial"),
           ("indepMulti", "Independent multinomial"),
           ("poisson", "Poisson"),
           ("hypergeom", "Hypergeometric")], "jointMulti"),
           _sel("fixed_margin", "Fixed margin (independent multinomial)", [
               ("rows", "Rows fixed"), ("cols", "Columns fixed")], "rows"),
           _draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian Meta-Analysis (t-tests)", "bayes_meta_ttest",
       [],
       options=[_text("t", "t statistics (comma-separated)",
                      placeholder="2.1, 1.8, 3.2"),
                _text("n", "Sample sizes (comma-separated)",
                      placeholder="20, 25, 30"),
                _direction,
                _rscale,
                _draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian Random-Effects Linear Model", "bayes_mixed",
       [_role("dv", "Outcome"), _preds(),
        _role("random", "Random grouping variable")],
       options=[_num("rscale", "Prior scale (rscale)", 0.354, 0.001, 10, 0.001),
                _draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES, category="Bayesian Inference")
    _r("Bayesian All-Subsets Regression", "bayes_regression_subsets",
       [_role("dv", "Outcome"), _preds()],
       options=[_draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES,
       category="Bayesian Model Comparison")
    _r("Bayesian General Linear Model", "bayes_general",
       [_role("dv", "Outcome"), _preds()],
       options=[_draws, _seed],
       builder=_bayes_methods.assemble, group=BAYES,
       category="Bayesian Model Comparison")

    # ── Extended R-backed domains (declarative; see r_registry_extra) ──
    import r_registry_extra

    r_registry_extra.register_all(TEST_REGISTRY, make_r_test)

    # ── Cautious Python->R migrations (R canonical impl + Python fallback) ──
    import r_migration

    r_migration.apply_all(TEST_REGISTRY, make_r_test)


_register_r_tests()

_RESULT_CACHE: OrderedDict[str, dict] = OrderedDict()
_CACHE_MAX = 200


def _normalize_spec(spec) -> dict:
    """Guarantee roles/levels/options are arrays (some specs omit ``levels``)."""
    if not isinstance(spec, dict):
        return {"roles": [], "levels": [], "options": []}
    return {
        **spec,
        "roles": spec.get("roles") or [],
        "levels": spec.get("levels") or [],
        "options": spec.get("options") or [],
    }


def list_tests() -> list[dict]:
    from summary_input import SUPPORTED as _SUMMARY_SUPPORTED

    return [
        {
            "id": test_id,
            "name": entry["name"],
            "category": entry["category"],
            "group": grouping.refined_group(test_id, entry["group"]),
            "kind": entry["kind"],
            "spec": _normalize_spec(entry.get("spec")),
            "previewable": entry.get("previewable", True),
            "summary": test_id in _SUMMARY_SUPPORTED,
            "validation": entry.get("validation"),
        }
        for test_id, entry in TEST_REGISTRY.items()
    ]


from tests.custom_tables import custom_tables  # noqa: E402

TEST_REGISTRY["custom_tables"] = {
    "name": "Custom Tables (banners, nesting, significance letters)",
    "category": "Descriptive Tables",
    "group": "Explore & Describe",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "rows", "label": "Rows (categorical)", "kind": "variables", "required": False, "min": 0},
            {"name": "columns", "label": "Columns / banner (categorical)", "kind": "variables", "required": True,
             "min": 1},
            {"name": "scale", "label": "Summaries (numeric: mean, SD, median)", "kind": "variables", "numeric": True,
             "required": False, "min": 0},
        ],
        "levels": [],
        "options": [
            {"name": "nesting", "label": "Several row variables", "kind": "select", "default": "stacked",
             "options": [{"value": "stacked", "label": "Stacked (one after another)"},
                         {"value": "nested", "label": "Nested (each within the one before)"}]},
            {"name": "percent", "label": "Percentages", "kind": "select", "default": "column",
             "options": [{"value": "column", "label": "Column %"}, {"value": "row", "label": "Row %"},
                         {"value": "total", "label": "% of table"}]},
            {"name": "sig_test", "label": "Significance letters (compare columns)", "kind": "checkbox",
             "default": True},
            {"name": "adjust", "label": "Bonferroni adjustment (as SPSS)", "kind": "checkbox", "default": True},
            {"name": "totals", "label": "Total column", "kind": "checkbox", "default": True},
            dict(ALPHA_OPT),
        ],
    },
    "run": custom_tables,
}


from mr_sets import mr_crosstabs, mr_frequencies  # noqa: E402

# "mr_sets": the set names in the parameters are replaced by their definitions before the run
# (mr_sets.resolve). "unweighted": Weight Cases is not applied, and the output says so.
_MR_SET_ROLE = {"name": "set", "label": "Multiple-response set", "kind": "mr_set", "required": True}
TEST_REGISTRY["mr_frequencies"] = {
    "name": "Multiple Response Frequencies",
    "category": "Descriptive Statistics",
    "group": "Explore & Describe",
    "sub": "Frequencies",
    "kind": "dataset",
    "mr_sets": True,
    "unweighted": True,
    "spec": {"roles": [dict(_MR_SET_ROLE)], "levels": [], "options": []},
    "run": mr_frequencies,
}
TEST_REGISTRY["mr_crosstabs"] = {
    "name": "Multiple Response Crosstabs",
    "category": "Descriptive Statistics",
    "group": "Explore & Describe",
    "sub": "Cross-tabulation",
    "kind": "dataset",
    "mr_sets": True,
    "unweighted": True,
    "spec": {
        "roles": [
            dict(_MR_SET_ROLE, label="Rows: multiple-response set"),
            # one_of: exactly one of the fields that share the name is needed.
            {"name": "by", "label": "Columns: a variable", "kind": "variable", "required": False,
             "one_of": "columns"},
            {"name": "by_set", "label": "Columns: another multiple-response set", "kind": "mr_set",
             "required": False, "one_of": "columns"},
        ],
        "levels": [],
        "options": [],
    },
    "run": mr_crosstabs,
}


from tests.lab_qc import lab_qc  # noqa: E402
from tests.reference_intervals import reference_intervals  # noqa: E402

TEST_REGISTRY["lab_qc"] = {
    "name": "Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)",
    "category": "Method Comparison & Laboratory",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "value", "label": "Control results (in time order)", "kind": "variable", "numeric": True,
             "required": True},
            {"name": "material", "label": "Control material / level (optional)", "kind": "variable", "required": False},
            {"name": "run", "label": "Run (optional; for R-4s and 2-2s across levels)", "kind": "variable",
             "required": False},
        ],
        "levels": [],
        "options": [
            {"name": "target_mean", "label": "Target mean (one material; blank: from the baseline)", "kind": "number"},
            {"name": "target_sd", "label": "Target SD (one material; blank: from the baseline)", "kind": "number"},
            {"name": "baseline", "label": "Baseline results for the mean and SD", "kind": "number", "default": 20,
             "min": 2, "step": 1},
            {"name": "tea", "label": "Allowable total error TEa, % (for the sigma metric)", "kind": "number"},
            {"name": "bias", "label": "Bias, % (for the sigma metric)", "kind": "number"},
        ],
    },
    "run": lab_qc,
}

TEST_REGISTRY["reference_intervals"] = {
    "name": "Reference Intervals (CLSI EP28-A3c)",
    "category": "Method Comparison & Laboratory",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "value", "label": "Measurements of the reference sample", "kind": "variable", "numeric": True,
             "required": True},
            {"name": "group", "label": "Partition by (optional, e.g. sex)", "kind": "variable", "required": False},
            {"name": "age", "label": "Age, for age-related limits (optional)", "kind": "variable", "numeric": True,
             "required": False},
        ],
        "levels": [],
        "options": [
            {"name": "method", "label": "Method", "kind": "select", "default": "nonparametric",
             "options": [{"value": "nonparametric", "label": "Nonparametric (CLSI, n ≥ 120)"},
                         {"value": "parametric", "label": "Parametric (normal)"},
                         {"value": "boxcox", "label": "Parametric after Box–Cox"},
                         {"value": "robust", "label": "Robust (biweight; small samples)"}]},
            {"name": "coverage", "label": "Coverage", "kind": "number", "default": 0.95, "min": 0.5, "max": 0.999,
             "step": 0.01},
            {"name": "outliers", "label": "Outlier screen", "kind": "select", "default": "dixon",
             "options": [{"value": "dixon", "label": "Dixon / Reed (CLSI)"}, {"value": "tukey", "label": "Tukey fences"},
                         {"value": "none", "label": "None"}]},
            {"name": "exclude_outliers", "label": "Leave flagged outliers out", "kind": "checkbox", "default": False},
        ],
    },
    "run": reference_intervals,
}


def _with_labels(df, params: dict, dataset_id: str, datasets):
    """Publication tables show labels, not codes: value labels replace the codes
    (in code order) and variable labels travel as ``var_labels``."""
    try:
        variables = datasets.meta(dataset_id).get("variables", [])
    except Exception:  # pragma: no cover - a missing dataset fails later, with its own message
        return df, params
    df = df.copy()
    order: dict[str, list[str]] = {}
    labels: dict[str, str] = {}
    # A model's response keeps its codes (an event status must stay 0/1); only the
    # variables a table describes, and the predictors, are shown by their labels.
    keep_codes = {params.get(k) for k in ("status", "time", "outcome") if isinstance(params.get(k), str)}
    for v in variables:
        name = v.get("name")
        if name not in df.columns:
            continue
        if name in keep_codes:
            if v.get("label"):
                labels[name] = str(v["label"])
            continue
        if v.get("label"):
            labels[name] = str(v["label"])
        vl = v.get("value_labels") or {}
        if vl:
            def key(x):
                try:
                    f = float(x)
                    return str(int(f)) if f.is_integer() else str(f)
                except (TypeError, ValueError):
                    return str(x)
            # Keys may be stored as "1" or "1.0" (SPSS codes are doubles): compare them normalised.
            lookup = {key(k): str(lab) for k, lab in vl.items()}
            df[name] = df[name].map(lambda x: None if x is None or (isinstance(x, float) and x != x)
                                    else lookup.get(key(x), str(x)))

            def code_order(k):
                try:
                    return (0, float(k), "")
                except ValueError:
                    return (1, 0.0, str(k))
            order[name] = [lookup[k] for k in sorted(lookup, key=code_order)]
    return df, {**params, "var_labels": labels, "value_order": order}


from tests.method_compare_extra import method_comparison  # noqa: E402
from tests.roc_extra import roc_criteria  # noqa: E402

TEST_REGISTRY["method_comparison"] = {
    "name": "Method Comparison Report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)",
    "category": "Method Comparison & Laboratory",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "col1", "label": "Reference method", "kind": "variable", "numeric": True, "required": True},
            {"name": "col2", "label": "Test method", "kind": "variable", "numeric": True, "required": True},
            {"name": "subject", "label": "Subject (several pairs per subject; optional)", "kind": "variable",
             "required": False},
        ],
        "levels": [],
        "options": [
            {"name": "scale", "label": "Bland–Altman scale", "kind": "select", "default": "absolute",
             "options": [{"value": "absolute", "label": "Differences"},
                         {"value": "percent", "label": "Percentage of the mean"},
                         {"value": "ratio", "label": "Ratios (log scale)"}]},
            {"name": "lambda_ratio", "label": "Deming error-variance ratio λ (test / reference)", "kind": "number",
             "default": 1.0, "min": 0.01, "max": 100, "step": 0.1},
            {"name": "weighted", "label": "Weighted Deming (constant CV)", "kind": "checkbox", "default": False},
            dict(ALPHA_OPT),
        ],
    },
    "run": method_comparison,
}

TEST_REGISTRY["roc_criteria"] = {
    "name": "ROC Criterion Analysis (cut-offs, likelihood ratios, predictive values)",
    "category": "Diagnostic Accuracy",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "dv", "label": "True condition (two values)", "kind": "variable", "required": True},
            {"name": "score", "label": "Test result", "kind": "variable", "numeric": True, "required": True},
        ],
        "levels": [],
        "options": [
            {"name": "positive", "label": "Value meaning diseased (blank: the last in sort order)", "kind": "text"},
            {"name": "direction", "label": "Positive when the result is", "kind": "select", "default": "higher",
             "options": [{"value": "higher", "label": "Higher"}, {"value": "lower", "label": "Lower"}]},
            {"name": "prevalence", "label": "Prevalence for predictive values (blank: the sample's)", "kind": "number"},
            {"name": "method", "label": "Optimal cut-off by", "kind": "select", "default": "youden",
             "options": [{"value": "youden", "label": "Youden index"}, {"value": "cost", "label": "Costs and prevalence"}]},
            {"name": "cost_ratio", "label": "Cost of a false positive / a false negative", "kind": "number",
             "default": 1.0, "min": 0.01, "step": 0.1},
            {"name": "intervals", "label": "Intervals for likelihood ratios, one per line (low, high)", "kind": "text",
             "multiline": True, "rows": 3, "placeholder": "0, 5 / 5, 10 / 10, 100 (one interval per line)"},
            {"name": "n_boot", "label": "Bootstrap resamples (cut-off CI)", "kind": "number", "default": 1000,
             "min": 100, "max": 10000, "step": 100},
            dict(ALPHA_OPT),
        ],
    },
    "run": roc_criteria,
}


from tests.curve_fit_pro import EQUATIONS as _CF_EQUATIONS, curve_fit_pro  # noqa: E402

TEST_REGISTRY["curve_fit_pro"] = {
    "name": "Curve Fitting (equation library, global fits, ROUT, interpolation)",
    "category": "Nonlinear & Dose-Response",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "x_col", "label": "X", "kind": "variable", "numeric": True, "required": True},
            {"name": "y_col", "label": "Y", "kind": "variable", "numeric": True, "required": True},
            {"name": "group", "label": "Data sets (optional; for global fits)", "kind": "variable", "required": False},
        ],
        "levels": [],
        "options": [
            {"name": "equation", "label": "Equation", "kind": "select", "default": "logistic4",
             "options": [{"value": k, "label": v["label"]} for k, v in _CF_EQUATIONS.items()]},
            {"name": "compare", "label": "Compare with (optional)", "kind": "select", "default": "",
             "options": [{"value": "", "label": "No comparison"}]
                        + [{"value": k, "label": v["label"]} for k, v in _CF_EQUATIONS.items()]},
            {"name": "shared", "label": "Parameters shared across data sets", "kind": "text",
             "placeholder": "e.g. Bottom, Top, HillSlope"},
            {"name": "constraints", "label": "Constraints", "kind": "text", "placeholder": "e.g. Bottom = 0; HillSlope > 0"},
            {"name": "weighting", "label": "Weighting", "kind": "select", "default": "none",
             "options": [{"value": "none", "label": "None"}, {"value": "1/y2", "label": "Relative (1/Y²)"},
                         {"value": "1/y", "label": "1/Y (Poisson)"}, {"value": "1/x2", "label": "1/X²"}]},
            {"name": "outliers", "label": "Outliers", "kind": "select", "default": "none",
             "options": [{"value": "none", "label": "Keep all points"}, {"value": "rout", "label": "Find and remove (ROUT)"}]},
            {"name": "rout_q", "label": "ROUT Q (%)", "kind": "number", "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
            {"name": "unknowns", "label": "Interpolate X for these Y values", "kind": "text",
             "placeholder": "e.g. 0.25, 0.5, 1.2"},
            dict(ALPHA_OPT),
        ],
    },
    "run": curve_fit_pro,
}


from tests.life_data import degradation, life_data  # noqa: E402

TEST_REGISTRY["life_data"] = {
    "name": "Life Data Analysis (Weibull, lognormal; censoring; B10 life; warranty)",
    "category": "Reliability",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "time", "label": "Time to failure or censoring", "kind": "variable", "numeric": True,
             "required": True},
            {"name": "event", "label": "Failed (1) or censored (0); blank: all failed", "kind": "variable",
             "required": False},
            {"name": "mode", "label": "Failure mode (optional)", "kind": "variable", "required": False},
        ],
        "levels": [],
        "options": [
            {"name": "dist", "label": "Distribution", "kind": "select", "default": "weibull",
             "options": [{"value": "weibull", "label": "Weibull"}, {"value": "lognormal", "label": "Lognormal"},
                         {"value": "exponential", "label": "Exponential"},
                         {"value": "loglogistic", "label": "Log-logistic"}]},
            {"name": "percentiles", "label": "Percentiles (% failed)", "kind": "text", "default": "10, 50"},
            {"name": "times", "label": "Reliability at times", "kind": "text", "placeholder": "e.g. 100, 500"},
            {"name": "warranty", "label": "Warranty period (optional)", "kind": "number"},
            {"name": "fleet", "label": "Units in the field (optional)", "kind": "number"},
            dict(ALPHA_OPT),
        ],
    },
    "run": life_data,
}

TEST_REGISTRY["degradation"] = {
    "name": "Degradation Analysis (pseudo failure times)",
    "category": "Reliability",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "unit", "label": "Unit", "kind": "variable", "required": True},
            {"name": "time", "label": "Time", "kind": "variable", "numeric": True, "required": True},
            {"name": "value", "label": "Measured degradation", "kind": "variable", "numeric": True, "required": True},
        ],
        "levels": [],
        "options": [
            {"name": "threshold", "label": "Failure threshold", "kind": "number", "required": True},
            {"name": "dist", "label": "Distribution of the failure times", "kind": "select", "default": "weibull",
             "options": [{"value": "weibull", "label": "Weibull"}, {"value": "lognormal", "label": "Lognormal"}]},
            dict(ALPHA_OPT),
        ],
    },
    "run": degradation,
}


from tests.process_models import process  # noqa: E402

TEST_REGISTRY["process"] = {
    "name": "Mediation & Moderation (PROCESS models 1, 4, 6, 7, 14)",
    "category": "Regression",
    "group": "Advanced / Specialized",
    "kind": "dataset",
    "spec": {
        "roles": [
            {"name": "x", "label": "X (predictor)", "kind": "variable", "numeric": True, "required": True},
            {"name": "y", "label": "Y (outcome)", "kind": "variable", "numeric": True, "required": True},
            {"name": "mediators", "label": "Mediators M (in causal order for model 6)", "kind": "variables",
             "numeric": True, "required": False, "min": 0},
            {"name": "moderator", "label": "Moderator W (models 1, 7, 14)", "kind": "variable", "numeric": True,
             "required": False},
            {"name": "covariates", "label": "Covariates", "kind": "variables", "numeric": True, "required": False,
             "min": 0},
        ],
        "levels": [],
        "options": [
            {"name": "model", "label": "Model", "kind": "select", "default": "4",
             "options": [{"value": "1", "label": "1: moderation"}, {"value": "4", "label": "4: (parallel) mediation"},
                         {"value": "6", "label": "6: serial mediation (2 mediators)"},
                         {"value": "7", "label": "7: first-stage moderated mediation"},
                         {"value": "14", "label": "14: second-stage moderated mediation"}]},
            {"name": "n_boot", "label": "Bootstrap resamples", "kind": "number", "default": 5000, "min": 500,
             "max": 50000, "step": 500},
            {"name": "center", "label": "Mean-centre the variables in products", "kind": "checkbox", "default": False},
            dict(ALPHA_OPT),
        ],
    },
    "run": process,
}

bayes_toggle.add_options(TEST_REGISTRY)

# Bundled analysis modules (module_sdk.py); installed ones load when the app starts.
import module_sdk as _module_sdk  # noqa: E402

_module_sdk.load_all(TEST_REGISTRY)


def _cache_key(test_id: str, dataset_id: str, version: int, params: dict) -> str:
    try:
        params_json = json.dumps(params, sort_keys=True, default=str)
    except TypeError:
        params_json = str(params)
    return f"{test_id}|{dataset_id}|{version}|{params_json}"


def analyze(test_id: str, dataset_id: str, params: dict, datasets) -> dict:
    entry = TEST_REGISTRY.get(test_id)
    if entry is None:
        return error_result(test_id, f"Unknown test id: {test_id}")

    # Analyses only read datasets and run concurrently (DatasetManager
    # serializes the DuckDB calls themselves); data-preparation steps change a
    # dataset and run alone, so no analysis sees a half-applied change. A
    # cancelled job stops here or at its next check point.
    cancellation.check()
    if entry.get("kind") == "prep":
        # A dataset change, once started, is never interrupted half-way.
        with DATA_RW.write(), cancellation.shielded():
            result = _analyze_locked(test_id, dataset_id, params, datasets, entry)
    else:
        with DATA_RW.read():
            result = _analyze_locked(test_id, dataset_id, params, datasets, entry)
        # A Python analysis without check points cannot be interrupted; if its
        # job was cancelled meanwhile, the result is discarded, not reported.
        cancellation.check()
        if "save_columns" in result:
            with DATA_RW.write(), cancellation.shielded():
                _save_columns(result, dataset_id, datasets)

    # Reproducibility log: record every fresh run (not cache hits) so it can be
    # replayed and exported as code (audit P0 #1).
    if not result.get("cached"):
        log = getattr(datasets, "log_run", None)
        # A step that chose a value itself (a drawn seed) records it, so a replay repeats the run.
        params = {**params, **(result.pop("_logged_params", None) or {})}
        if callable(log):
            blocks = result.get("blocks") or []
            is_error = bool(blocks) and blocks[0].get("type") == "error"
            try:
                log(
                    kind="prep" if entry.get("kind") == "prep" else "analysis",
                    ref=test_id,
                    title=result.get("title") or entry.get("name", ""),
                    dataset_id=dataset_id,
                    language="engine",
                    params=params,
                    status="error" if is_error else "done",
                    seed=(result.get("provenance") or {}).get("seed"),
                    engine=(result.get("provenance") or {}).get("engine"),
                    provenance=result.get("provenance"),
                )
            except Exception:  # pragma: no cover — logging must never fail a run
                pass
    return result


def _save_columns(result: dict, dataset_id: str, datasets) -> None:
    """Add per-row results the user asked to keep (residuals, ...) to the dataset.

    Result builders only describe them, so an analysis itself never changes data.
    """
    columns = result.pop("save_columns")
    version = result.pop("_read_version", None)
    try:
        saved = datasets.save_computed_columns(dataset_id, columns, expect_version=version)
    except ValueError as exc:
        result["blocks"].append(warning_block(f"Nothing was saved to the dataset: {exc}. Run the analysis again."))
        return
    result["blocks"].append(success_block(
        "Saved to the dataset: " + "; ".join(f"**{s['name']}** ({s['label']})" for s in saved)
        + ". Excluded cases are blank; Undo in the Spreadsheet tab removes them."))
    result["dataset_changed"] = True


def _analyze_locked(test_id: str, dataset_id: str, params: dict, datasets, entry) -> dict:

    try:
        version = datasets.version(dataset_id)
    except KeyError as exc:
        return error_result(test_id, str(exc))

    if entry.get("mr_sets"):
        # Before the cache key, so an edited set (or label) is never served an old result.
        import mr_sets

        try:
            params = mr_sets.resolve(datasets, dataset_id, params, entry["spec"])
        except ValueError as exc:
            return error_result(test_id, str(exc))

    is_prep = entry.get("kind") == "prep"
    # Select Cases / Weight Cases / Split File are dataset settings, not data, so
    # they are part of what a cached result depends on.
    state = case_state.read(datasets, dataset_id) if not is_prep else case_state.CaseState()
    key = _cache_key(test_id, dataset_id, version, params) + "|" + state.key()
    # Preparation runs mutate the dataset: never serve them from cache.
    if not is_prep:
        with _CACHE_LOCK:
            hit = _RESULT_CACHE.get(key)
            if hit is not None:
                _RESULT_CACHE.move_to_end(key)
        if hit is not None:
            cached = dict(hit)
            cached["cached"] = True
            return cached

    try:
        df = datasets.get_df(dataset_id) if is_prep else datasets.get_analysis_df(dataset_id)
        if is_prep:
            # Snapshot before mutating so "Undo last prep" can roll back.
            datasets.checkpoint(dataset_id)
            result = entry["run"](
                df=df, dataset_id=dataset_id, manager=datasets, **params
            )
        else:
            if entry.get("mr_sets"):
                params = {**params, "case_settings": [
                    name for name, on in (("Select Cases", state.select), ("Split File", state.split)) if on]}
            if entry.get("labels"):
                df, params = _with_labels(df, params, dataset_id, datasets)
            result = case_state.run(entry, test_id, df, dataset_id, params, state, datasets)
    except KeyError as exc:
        return error_result(test_id, str(exc))
    except ValueError as exc:
        return error_result(test_id, str(exc))
    except Exception as exc:  # keep the UI alive; surface the traceback in the block
        import traceback

        return error_result(
            test_id, f"Unexpected error: {exc}\n\n{traceback.format_exc(limit=8)}"
        )

    if not is_prep:
        model_aliases.attach(test_id, result, df, params, TEST_REGISTRY)
        checklists.attach(test_id, result)
        bayes_toggle.attach(test_id, result, df, params, TEST_REGISTRY)
        if isinstance(result, dict) and result.get("title") != "Error":
            import validation_tiers

            result["validation"] = validation_tiers.tier_of(test_id)
        try:
            cautions = guardrails.check(test_id, df, params)
            if cautions:
                result["cautions"] = cautions
        except Exception:  # pragma: no cover — guardrails must never break a run
            pass

    provenance.finalize(result, entry, test_id=test_id, dataset_id=dataset_id,
                        dataset_version=version, params=params)
    if not is_prep:
        # The dataset's case settings when it ran, so the run's code can apply them later (syntax_export).
        result["provenance"]["case_settings"] = {"select": state.select, "weight": state.weight,
                                                 "split": list(state.split), "imputation": state.imputation}
    result["cached"] = False
    if "save_columns" in result:
        # Saving happens once per run (see _save_columns), so never from a cache.
        result["_read_version"] = version
    elif not is_prep:
        with _CACHE_LOCK:
            _RESULT_CACHE[key] = result
            if len(_RESULT_CACHE) > _CACHE_MAX:
                _RESULT_CACHE.popitem(last=False)
    return result


# Each analysis's validation tier (validated / cross-checked / experimental),
# from the evidence in this repository (engine/validation_tiers.py).
def _attach_tiers():
    import validation_tiers

    validation_tiers.attach(TEST_REGISTRY)


_attach_tiers()
