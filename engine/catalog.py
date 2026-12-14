"""Test-catalog taxonomy: how registry tests are arranged into collections.

This is the single place that decides which workflow section (``main``) and
sub-heading (``sub``) a test appears under in the Test Catalog and the Analyze
page.  It is applied by both ``finder.categorize_registry`` (the catalog /
workflow) and the registry listing, so the two views never drift.

Adding a new test to a collection
---------------------------------
1. Set its ``group`` in ``analyzer.TEST_REGISTRY`` (the coarse workflow stage).
2. Either add an explicit ``"sub"`` key to the registry entry (preferred — it
   travels with the test), or add it to ``SUB`` below.
3. If it belongs to a *refined* section (Compare Groups / Assumptions &
   Diagnostics), add it to ``grouping.py`` instead; those sections ignore
   ``sub`` and split into Parametric / Non-parametric / Categorical etc.

Anything not listed still appears — an unmatched (group, sub) is emitted by the
catch-all at the end so no test is ever silently dropped.
"""

from __future__ import annotations

from collections import defaultdict

import grouping



def categorize_registry(registry: dict) -> list[dict]:
    """Group registry test ids into a workflow-oriented hierarchy.

    Returns an ordered list of workflow sections. Each section contains
    ``main`` (workflow stage), ``sub`` (method sub-category), and ``tests``
    (list of test ids).  Stubs appear with empty test lists.
    """

    # Sub-category mapping: test_id -> sub-category name.
    # Tests not listed here fall into a default bucket for their group.
    SUB: dict[str, str] = {
        # ── Data Preparation ──
        "prep_filter": "Clean & Filter",
        "prep_select_vars": "Clean & Filter",
        "prep_drop_vars": "Clean & Filter",
        "prep_rename": "Clean & Filter",
        "prep_type_convert": "Clean & Filter",
        "prep_compute": "Transform Variables",
        "prep_recode": "Transform Variables",
        "prep_bin": "Transform Variables",
        "prep_standardize": "Transform Variables",
        "prep_scale_range": "Transform Variables",
        "prep_math_transform": "Transform Variables",
        "prep_rank": "Transform Variables",
        "prep_dummy_code": "Transform Variables",
        "prep_aggregate": "Transform Variables",
        "prep_missing_profile": "Missing Data",
        "prep_drop_missing": "Missing Data",
        "prep_fill_missing": "Missing Data",
        "prep_missing_indicator": "Missing Data",
        "prep_sort": "Restructure",
        "prep_merge": "Restructure",
        "prep_split_file": "Restructure",
        "prep_weight": "Restructure",
        "prep_pivot_wider": "Restructure",
        "prep_pivot_longer": "Restructure",
        # ── Explore & Describe ──
        "explore_summary": "Descriptives",
        "explore_summary_by_group": "Descriptives",
        "explore_frequencies": "Frequencies",
        "explore_numeric_bins": "Frequencies",
        "explore_histogram": "Graphs",
        "explore_boxplot": "Graphs",
        "explore_violin": "Graphs",
        "explore_qq": "Graphs",
        "explore_scatter": "Graphs",
        "explore_corr_matrix": "Graphs",
        "explore_crosstab": "Cross-tabulation",
        "explore_missing": "Missing Data",
        "explore_variable_overview": "Variable Overview",
        # ── Tabulation ──
        "tab_frequency": "Frequency Tables",
        "tab_relative_frequency": "Relative Frequency",
        "tab_cumulative_frequency": "Cumulative Frequency",
        "tab_pivot": "Pivot Tables",
        "tab_distribution_summary": "Distribution Summary",
        "tab_crosstab_2x2": "2×2 Contingency",
        "tab_crosstab_rxc": "R×C Contingency",
        "tab_proportion": "Proportion Tables",
        "tab_diagnostic_accuracy": "Diagnostic Accuracy",
        "tab_agreement": "Inter-Rater Agreement",
        "tab_regression_coefficients": "Regression Coefficients",
        "tab_anova": "ANOVA Tables",
        "tab_effect_sizes": "Effect Sizes",
        "tab_odds_ratio": "Odds Ratio & Relative Risk",
        "tab_outliers": "Outlier Detection",
        "tab_posthoc": "Post-Hoc Comparisons",
        "tab_multiple_testing": "Multiple Testing",
        # ── Compare Groups: Parametric ──
        "independent_ttest": "Parametric",
        "one_sample_ttest": "Parametric",
        "paired_ttest": "Parametric",
        "one_way_anova": "Parametric",
        "welch_ttest": "Parametric",
        "f_test_variances": "Parametric",
        "welch_anova": "Parametric",
        "two_way_anova": "Parametric",
        "one_sample_z_test": "Parametric",
        "ancova": "Parametric",
        "repeated_measures_anova": "Parametric",
        "manova": "Parametric",
        "tost_equivalence": "Parametric",
        "yuen_ttest": "Parametric",
        "hotelling_t2": "Parametric",
        # ── Compare Groups: Non-parametric ──
        "mann_whitney": "Non-parametric",
        "kruskal_wallis": "Non-parametric",
        "one_sample_wilcoxon": "Non-parametric",
        "sign_test_one_sample": "Non-parametric",
        "wilcoxon_paired": "Non-parametric",
        "sign_test_paired": "Non-parametric",
        "friedman": "Non-parametric",
        "moods_median": "Non-parametric",
        "permutation_manova": "Non-parametric",
        "brunner_munzel": "Non-parametric",
        "two_sample_ks": "Non-parametric",
        "jonckheere_terpstra": "Non-parametric",
        "page_test": "Non-parametric",
        "mann_kendall": "Non-parametric",
        # ── Compare Groups: Categorical ──
        "one_sample_proportion": "Categorical",
        "binomial_test": "Categorical",
        "multinomial_test": "Categorical",
        "chi_square_gof": "Categorical",
        "poisson_gof": "Categorical",
        "chi_square_2x2": "Categorical",
        "chi_square_independence": "Categorical",
        "mcnemar_test": "Categorical",
        "cochrans_q": "Categorical",
        "fisher_exact_test": "Categorical",
        "cmh_test": "Categorical",
        "two_sample_proportion": "Categorical",
        "g_test_gof": "Categorical",
        "g_test_independence": "Categorical",
        "barnard_exact_test": "Categorical",
        "boschloo_exact_test": "Categorical",
        "stuart_maxwell": "Categorical",
        # ── Association & Regression ──
        "pearson_correlation": "Correlation",
        "spearman_correlation": "Correlation",
        "kendall_tau_b": "Correlation",
        "point_biserial": "Correlation",
        "simple_linear_regression": "Linear Regression",
        "multiple_linear_regression": "Linear Regression",
        "logistic_regression": "Logistic Regression",
        "multinomial_logistic": "Logistic Regression",
        "ordinal_logistic": "Logistic Regression",
        "poisson_regression": "GLM",
        "negative_binomial_regression": "GLM",
        "nonlinear_curve_fit": "Curve Fitting",
        "dose_response": "Curve Fitting",
        "hosmer_lemeshow": "Model Diagnostics",
        # ── Reliability & Agreement ──
        "gwets_ac1": "Agreement",
        "krippendorff_alpha": "Agreement",
        "cohens_kappa": "Agreement",
        "fleiss_kappa": "Agreement",
        "weighted_kappa": "Agreement",
        "conger_kappa": "Agreement",
        "kendalls_w": "Agreement",
        "icc": "Reliability",
        "bland_altman": "Reliability",
        "passing_bablok": "Agreement",
        "deming_regression": "Agreement",
        "lins_concordance": "Agreement",
        # ── Prediction & Accuracy ──
        "sensitivity_specificity": "Classification Metrics",
        "roc_curve": "ROC Analysis",
        "roc_cutpoints": "ROC Analysis",
        "likelihood_ratio": "Classification Metrics",
        # ── Advanced / Specialized ──
        "cox_regression": "Survival Analysis",
        "kaplan_meier": "Survival Analysis",
        "log_rank": "Survival Analysis",
        "posthoc": "Post-hoc Tests",
        "posthoc_repeated": "Post-hoc Tests",
        "runs_test": "Time Series",
        # �� Dimension Reduction ��
        "factor_analysis": "Factor Analysis",
        # ── Assumptions & Diagnostics ──
        "shapiro_wilk": "Normality",
        "ks_normality": "Normality",
        "anderson_darling": "Normality",
        "jarque_bera": "Normality",
        "dagostino": "Normality",
        "shapiro_francia": "Normality",
        "cramer_von_mises": "Normality",
        "levene_test": "Homogeneity",
        "bartlett_test": "Homogeneity",
        "fligner_killeen": "Homogeneity",
        "brown_forsythe": "Homogeneity",
        "cochran_c": "Homogeneity",
        "breusch_pagan": "Homogeneity",
        "white_test": "Homogeneity",
        "durbin_watson": "Independence",
        "ljung_box": "Independence",
        "breusch_godfrey": "Independence",
        "von_neumann": "Independence",
        "rainbow_test": "Linearity",
        "reset_test": "Linearity",
        "chow_test": "Linearity",
        "vif": "Multicollinearity",
        "condition_index": "Multicollinearity",
        "grubbs": "Outliers",
        "rosner": "Outliers",
        "mahalanobis": "Outliers",
        "iqr_outliers": "Outliers",
        "cooks_distance": "Influence",
        "dffits": "Influence",
        "leverage": "Influence",
        "chi2_variance": "Other Diagnostics",
        "mardia": "Other Diagnostics",
        "bartlett_sphericity": "Other Diagnostics",
        "kpss": "Other Diagnostics",
        "adf": "Other Diagnostics",
        "pettitt": "Other Diagnostics",
        "transformation_explorer": "Other Diagnostics",
        # ── New tests (Tiers 1–3) ──
        "tolerance": "Multicollinearity",
        "dfbetas": "Influence",
        "mauchly_sphericity": "Other Diagnostics",
        "robust_outliers_mcd": "Outliers",
        "sem_mdc": "Reliability",
        "prediction_interval": "Linear Regression",
        "non_inferiority": "Parametric",
        "mixed_anova": "Parametric",
        "polynomial_regression": "Linear Regression",
        "calibration": "Logistic Regression",
        "hierarchical_clustering": "Factor Analysis",
        "discriminant_analysis": "Factor Analysis",
        "bootstrap_ci": "Non-parametric",
        "permutation_test": "Non-parametric",
        "parametric_survival": "Survival Analysis",
        "intra_rater_reliability": "Reliability",
        # ── Survival Analysis (R-backed) ──
        "r_cox_assumptions": "Survival Analysis",
        "r_cox_time_varying": "Survival Analysis",
        "r_cox_frailty": "Survival Analysis",
        "r_finegray": "Survival Analysis",
        "r_cause_specific": "Survival Analysis",
        "r_rmst": "Survival Analysis",
        "r_aft": "Survival Analysis",
        "r_tdroc": "Survival Analysis",
        "r_survival_curves": "Survival Analysis",
        # ── Clinical Prediction Models (R-backed) ──
        "r_prediction_validate": "Clinical Prediction Models",
        "r_prediction_calibration": "Clinical Prediction Models",
        "r_decision_curve": "Clinical Prediction Models",
        "r_penalized_cox": "Clinical Prediction Models",
        "r_roc_compare": "Clinical Prediction Models",
        # ── Reporting (R-backed) ──
        "r_summary_table": "Descriptive Tables",
        "r_cross_table": "Descriptive Tables",
        "r_continuous_table": "Descriptive Tables",
        "r_univariate_regression": "Model Tables",
        "r_regression_table": "Model Tables",
        "r_survival_table": "Survival Tables",
        # ── Mixed Models + Missing Data (R-backed) ──
        "r_linear_mixed": "Linear Mixed",
        "r_glmm": "Generalized Mixed",
        "r_mmrm": "Repeated Measures",
        "r_gee": "GEE",
        "r_ordinal_mixed": "Ordinal",
        "r_emmeans_compare": "Estimated Marginal Means",
        "r_mixed_slopes": "Estimated Marginal Means",
        "r_mixed_influence": "Diagnostics",
        "r_mixed_diagnostics": "Diagnostics",
        "r_missing_patterns": "Missing Data",
        "r_multiple_imputation": "Missing Data",
        # ── Psychometrics / SEM / IRT (R-backed) ──
        "r_efa": "Factor Analysis",
        "r_reliability": "Reliability",
        "r_item_analysis": "Reliability",
        "r_cfa": "SEM / CFA",
        "r_sem": "SEM / CFA",
        "r_growth": "SEM / CFA",
        "r_irt": "IRT",
        "r_dif": "DIF",
        # ── Causal Inference (R-backed) ──
        "r_ps_match": "Matching & Weighting",
        "r_ps_weight": "Matching & Weighting",
        "r_aipw": "Doubly-Robust",
        "r_mediation": "Mediation",
        "r_did": "Difference-in-Differences",
        "r_dag": "DAG",
        # ── Quality & SPC ──
        "quality_xbar_r": "Control Charts",
        "quality_xbar_s": "Control Charts",
        "quality_imr": "Control Charts",
        "quality_ewma": "Control Charts",
        "quality_cusum": "Control Charts",
        "quality_p_chart": "Control Charts",
        "quality_np_chart": "Control Charts",
        "quality_c_chart": "Control Charts",
        "quality_u_chart": "Control Charts",
        "quality_hotelling_t2_chart": "Control Charts",
        "quality_mewma": "Control Charts",
        "quality_capability": "Process Capability",
        "quality_gage_rr": "Measurement Systems",
        "quality_gage_linearity": "Measurement Systems",
        "quality_attribute_agreement": "Measurement Systems",
        "quality_factorial": "Design & Analysis",
        "quality_rsm": "Design & Analysis",
        "quality_pareto": "Defect Analysis",
    }

    # Workflow order + sub-category order within each group.
    WORKFLOW: list[tuple[str, list[str]]] = [
        ("Data Preparation", [
            "Clean & Filter", "Transform Variables", "Missing Data", "Restructure",
        ]),
        ("Explore & Describe", [
            "Descriptives", "Frequencies", "Graphs",
            "Cross-tabulation", "Missing Data", "Variable Overview",
        ]),
        ("Tabulation", [
            "Frequency Tables", "Relative Frequency", "Cumulative Frequency",
            "Pivot Tables", "Distribution Summary", "2×2 Contingency",
            "R×C Contingency", "Proportion Tables", "Diagnostic Accuracy",
            "Inter-Rater Agreement", "Regression Coefficients", "ANOVA Tables",
            "Effect Sizes", "Odds Ratio & Relative Risk", "Outlier Detection",
            "Post-Hoc Comparisons", "Multiple Testing",
        ]),
        ("Normality & Distribution", []),
        ("Variance & Homogeneity", []),
        ("Independence & Collinearity", []),
        ("Outliers & Influence", []),
        ("Parametric", []),
        ("Non-parametric", []),
        ("Categorical", []),
        ("Association & Regression", [
            "Linear Models", "Correlation", "Linear Regression", "Logistic Regression",
            "GLM", "Curve Fitting", "Model Diagnostics",
        ]),
        ("Reliability & Agreement", [
            "Agreement", "Reliability",
        ]),
        ("Prediction & Accuracy", [
            "Classification Metrics", "ROC Analysis", "Clinical Prediction Models",
        ]),
        ("Mixed Models", [
            "Linear Mixed", "Generalized Mixed", "Repeated Measures", "GEE",
            "Ordinal", "Estimated Marginal Means", "Diagnostics", "Missing Data",
        ]),
        ("Psychometrics", [
            "Factor Analysis", "Reliability", "SEM / CFA", "IRT", "DIF",
        ]),
        ("Causal Inference", [
            "Matching & Weighting", "Doubly-Robust", "Mediation",
            "Difference-in-Differences", "DAG",
        ]),
        ("Bayesian", []),
        ("Reporting", [
            "Descriptive Tables", "Model Tables", "Survival Tables",
        ]),
        ("Dimension Reduction", [
            "Factor Analysis",
        ]),
        ("Advanced / Specialized", [
            "Survival Analysis", "Post-hoc Tests", "Time Series",
        ]),
        ("Quality & SPC", [
            "Control Charts", "Process Capability", "Measurement Systems",
            "Design & Analysis", "Defect Analysis",
        ]),
    ]

    # Collect test ids by (group, sub). Refined sections (Compare Groups /
    # Diagnostics) are split into smaller mains with no sub-heading.
    by_group_sub: dict[tuple[str, str], list[str]] = defaultdict(list)
    for tid, entry in registry.items():
        g = grouping.refined_group(tid, entry.get("group", "Advanced / Specialized"))
        s = "" if grouping.is_refined(tid) else entry.get("sub") or SUB.get(tid, "")
        by_group_sub[(g, s)].append(tid)

    result: list[dict] = []
    for main, sub_order in WORKFLOW:
        subs_seen = set()
        if sub_order:
            for sub in sub_order:
                key = (main, sub)
                tests = sorted(by_group_sub.pop(key, []))
                result.append({"main": main, "sub": sub, "tests": tests})
                subs_seen.add(sub)
        # catch any remaining subs not in WORKFLOW order
        for (g, s), tests in sorted(by_group_sub.items()):
            if g == main and s not in subs_seen:
                result.append({"main": main, "sub": s or None,
                               "tests": sorted(tests)})
                subs_seen.add(s)
                by_group_sub.pop((g, s), None)
        # stub: emit an empty section only if the main produced nothing
        if not sub_order and not any(r["main"] == main for r in result):
            result.append({"main": main, "sub": None, "tests": []})

    # Catch-all: any (group, sub) whose group is not listed in WORKFLOW.
    # Guarantees no test is silently dropped from the collections.
    for (g, s), tests in sorted(by_group_sub.items()):
        result.append({"main": g, "sub": s or None, "tests": sorted(tests)})

    return result
