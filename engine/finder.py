"""Statistical Test Finder (ported from legacy features/finder_ui.py + core/matching.py).

Pure data + logic, exposed through FastAPI endpoints:
  GET  /api/finder/catalog     -> definitions + categorized "All Tests" tree
  POST /api/finder/match       -> matching tests + conditional refinement question
  GET  /api/finder/definition  -> single definition detail (via ?name=)

Data files: data/test_definitions.json, data/recommended_checks.json
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import grouping

from finder_schema import (
    CRITERIA_FIELDS,
    OBJECTIVE_ORDER,
    OBJECTIVE_SCHEMA,
    refinement_applies,
)
from registry_details import REGISTRY_DETAILS

_DATA_DIR = Path(__file__).resolve().parent / "data"

# Canonical enum values.  Any rule criterion that is not one of these (or a
# list thereof) is treated as a wildcard.  This neutralises the descriptive
# sentinels used in the legacy data ("Not applicable", "any (distribution-free)",
# "Any (distance-based, descriptive)", "None", ...).
_ENUM_VALUES = {
    # Objectives are validated by exact comparison against the user's choice,
    # and a few data-only objectives (e.g. "Assumptions & Diagnostics") exist
    # that the wizard never offers; do not restrict this field.
    "objective": None,
    "dependent_var": {
        "Binary/Dichotomous", "Categorical", "Ordinal", "Discrete",
        "Continuous", "Multiple Continuous", "Time-to-event",
    },
    "independent_var": {
        "None", "Binary/Dichotomous", "Categorical", "Ordinal", "Discrete",
        "Continuous", "Multiple Continuous",
    },
    "groups": {"1", "2", "More than 2"},
    "relation": {"Independent", "Dependent"},
    "distribution": {"Normal", "Non-normal"},
}

_LEGACY_ALIASES = {
    "Welch's t-test (Independent, Unequal Variances)": "welch_ttest",
    "Wilcoxon Signed-Rank Test": "wilcoxon_paired",
    "Equivalence Test (TOST) - Two Independent Samples": "tost_equivalence",
    "Permutation MANOVA or Non-Parametric MANOVA": "permutation_manova",
    "One-sample Proportion Test (Binomial Test)": "one_sample_proportion",
    "Chi-Square Test": "chi_square_2x2",
    "PCA": "pca",
    "Factor Analysis": "factor_analysis",
    "Cluster Analysis": "cluster_analysis",
    "General Permutation Test": "permutation_test",
}

# Map the diagnostic display names used in recommended_checks.json to the
# analysis registry test ids, so the finder page can offer "Run" buttons for
# each recommended assumption check.
_CHECK_TO_TEST_ID = {
    "Breusch-Pagan Test": "breusch_pagan",
    "Condition Index": "condition_index",
    "Cook's Distance": "cooks_distance",
    "DFFITS": "dffits",
    "Durbin-Watson Test": "durbin_watson",
    "Grubbs' Test": "grubbs",
    "IQR-Based Outlier Detection": "iqr_outliers",
    "Kolmogorov-Smirnov Test": "ks_normality",
    "Levene's Test": "levene_test",
    "Leverage / Hat Values": "leverage",
    "Mahalanobis Distance": "mahalanobis",
    "Rosner's Test": "rosner",
    "Shapiro-Wilk Test": "shapiro_wilk",
    "Variance Inflation Factor (VIF)": "vif",
    "White's Test": "white_test",
    # New diagnostic tests (Tiers 1–3)
    "Tolerance (Multicollinearity)": "tolerance",
    "DFBETAs (Influential Points)": "dfbetas",
    "Mauchly's Test of Sphericity": "mauchly_sphericity",
    "Robust Outlier Detection (MCD)": "robust_outliers_mcd",
    "SEM & MDC (Measurement Error)": "sem_mdc",
    # Additional ported diagnostics referenced by recommended checks
    "Anderson-Darling Test": "anderson_darling",
    "ADF Test": "adf",
    "Bartlett's Test": "bartlett_test",
    "Bartlett's Test of Sphericity": "bartlett_sphericity",
    "Breusch-Godfrey Test": "breusch_godfrey",
    "Brown-Forsythe Test": "brown_forsythe",
    "Chow Test": "chow_test",
    "D'Agostino-Pearson Test": "dagostino",
    "Fligner-Killeen Test": "fligner_killeen",
    "Hosmer-Lemeshow Test": "hosmer_lemeshow",
    "Jarque-Bera Test": "jarque_bera",
    "KPSS Test": "kpss",
    "Ljung-Box Test": "ljung_box",
    "Mardia's Test": "mardia",
    "Paired t-test": "paired_ttest",
    "Pettitt Test": "pettitt",
    "Rainbow Test": "rainbow_test",
    "Ramsey RESET Test": "reset_test",
    "Two-Sample Kolmogorov-Smirnov Test": "two_sample_ks",
    "von Neumann Ratio Test": "von_neumann",
}

_cache: dict = {}


def _load_definitions() -> list[dict]:
    if "definitions" not in _cache:
        raw = json.loads(
            (_DATA_DIR / "test_definitions.json").read_text(encoding="utf-8"))
        defs = []
        for entry in raw:
            defs.append({
                "name": entry["name"],
                "objective": entry.get("Objective"),
                "dependent_var": entry.get("Dependent_Variable"),
                "independent_var": entry.get("Independent_Variable"),
                "groups": entry.get("Groups"),
                "relation": entry.get("Relation"),
                "distribution": entry.get("Distribution"),
                "explanation": entry.get("Explanation"),
                "example": entry.get("Example"),
                "formula": entry.get("Formula"),
                "decision_rules": entry.get("Decision Rules"),
                "core_assumptions": entry.get("Core_Assumptions"),
                "interpretation": entry.get("Interpretation"),
                "post_hoc": entry.get("Post-Hoc"),
                "realworld_apps": entry.get("Realworld_Applications"),
            })
        _cache["definitions"] = defs
    return _cache["definitions"]


def _load_checks() -> dict[str, list]:
    if "checks" not in _cache:
        _cache["checks"] = json.loads(
            (_DATA_DIR / "recommended_checks.json").read_text(encoding="utf-8"))
    return _cache["checks"]


def _normalize_rule_value(key: str, value):
    """Restrict a rule criterion to canonical enum values, else wildcard.

    The legacy data carries descriptive values such as "Not applicable",
    "any (distribution-free)" or "None" that the wizard can never produce.
    Those are collapsed to a wildcard so the affected tests stay reachable.
    """
    if value is None:
        return None
    allowed = _ENUM_VALUES.get(key)
    if isinstance(value, (list, tuple, set)):
        kept = [v for v in value if (not allowed or v in allowed)]
        return kept or None
    if allowed and value not in allowed:
        return None
    return value


def _is_wildcard(value) -> bool:
    return value is None or value == "any"


def matches_rule(user_input: dict, rule: dict, active_fields=None) -> bool:
    """Match ``user_input`` against a rule.

    ``active_fields`` limits evaluation to the criteria relevant for the
    chosen objective (``objective`` itself is always evaluated).  Fields
    outside the set are ignored, so only curated criteria drive matching.
    """
    if active_fields is None:
        active_fields = CRITERIA_FIELDS
    keys = ["objective", *[f for f in active_fields if f != "objective"]]

    for key in keys:
        rule_val = _normalize_rule_value(key, rule.get(key))
        if rule_val is None:
            continue
        user_val = user_input.get(key)
        if _is_wildcard(user_val):
            continue
        if isinstance(rule_val, list):
            if user_val not in rule_val:
                return False
        elif user_val != rule_val:
            return False
    return True


def _active_fields(objective: str | None) -> list[str]:
    schema = OBJECTIVE_SCHEMA.get(objective or "")
    return schema["fields"] if schema else CRITERIA_FIELDS


def find_matching_tests(user_input: dict) -> list[str]:
    """Return canonical matches for the wizard answers.

    Legacy tests are returned by definition name (so the detail page and
    "Open in Analyze" keep working) and R-backed analyses by registry test id.
    Only the criteria relevant to the selected objective are evaluated.
    """
    active = _active_fields(user_input.get("objective"))

    matches: list[str] = []
    for rule in _load_definitions():
        if matches_rule(user_input, rule, active):
            matches.append(rule["name"])
    for test_id, detail in REGISTRY_DETAILS.items():
        if "objective" not in detail:
            continue
        if matches_rule(user_input, detail, active):
            matches.append(test_id)

    seen: set[str] = set()
    unique: list[str] = []
    for match in matches:
        if match not in seen:
            seen.add(match)
            unique.append(match)
    return unique


def get_conditional(user_input: dict, matches: list[str] | None = None):
    """Return (question, {option_label: [tests]}) for the first applicable
    refinement, or ``None``.

    Each option's tests are intersected with the rule-matched set, so the
    refinement only narrows the result and never introduces unrelated tests.
    """
    schema = OBJECTIVE_SCHEMA.get(user_input.get("objective") or "")
    if not schema:
        return None
    if matches is None:
        matches = find_matching_tests(user_input)
    available = set(matches)
    if not available:
        return None

    for refinement in schema["refinements"]:
        if not refinement_applies(user_input, refinement):
            continue
        options: dict[str, list[str]] = {}
        for label, tests in refinement["options"].items():
            kept = [t for t in tests if t in available]
            if kept:
                options[label] = kept
        if options:
            return (refinement["question"], options)
    return None


def get_objective_schema() -> list[dict]:
    """Serializable per-objective wizard config for the frontend."""
    out: list[dict] = []
    for name in OBJECTIVE_ORDER:
        schema = OBJECTIVE_SCHEMA[name]
        out.append({
            "objective": name,
            "fields": schema["fields"],
            "fixed": schema["fixed"],
            "options": schema["options"],
            "refinements": [
                {
                    "when": refinement.get("when") or {},
                    "question": refinement["question"],
                    "options": [
                        {"label": label, "tests": list(tests)}
                        for label, tests in refinement["options"].items()
                    ],
                }
                for refinement in schema["refinements"]
            ],
            "hints": [
                {"when": hint.get("when") or {}, "message": hint["message"]}
                for hint in schema.get("hints", [])
            ],
        })
    return out

def _get_groups(groups):
    if isinstance(groups, list):
        if "1" in groups:
            return "1"
        if "2" in groups:
            return "2"
        if "More than 2" in groups:
            return "More than 2"
        return "any"
    return groups


def _get_relation(relation):
    if isinstance(relation, list):
        if "Dependent" in relation:
            return "Dependent"
        if "Independent" in relation:
            return "Independent"
        return "any"
    return relation


def _is_parametric(rule):
    dist = rule.get("distribution") or "any"
    if isinstance(dist, str):
        return dist == "Normal"
    return "Normal" in dist and "Non-normal" not in dist


def _is_nonparametric(rule):
    dist = rule.get("distribution") or "any"
    if isinstance(dist, str):
        return dist == "Non-normal"
    return "Non-normal" in dist and "Normal" not in dist


def _is_any_dist(rule):
    dist = rule.get("distribution") or "any"
    if isinstance(dist, str):
        return dist == "any"
    return "any" in dist or ("Normal" in dist and "Non-normal" in dist)


def _is_categorical(rule):
    """Third bucket: tests whose outcome is categorical/count data."""
    dv = rule.get("dependent_var")
    if isinstance(dv, str):
        return dv in ("Binary/Dichotomous", "Categorical")
    if isinstance(dv, list):
        return any(v in ("Binary/Dichotomous", "Categorical") for v in dv)
    return False


def _third_bucket(rule):
    """Sub-category for distribution-agnostic tests: Categorical vs Non-parametric."""
    return "Categorical" if _is_categorical(rule) else "Non-parametric"


_CATEGORY_PRIORITY = {
    ("One-sample", "Parametric"): 100,
    ("One-sample", "Non-parametric"): 110,
    ("One-sample", "Categorical"): 120,
    ("Two-sample (Independent)", "Parametric"): 200,
    ("Two-sample (Independent)", "Non-parametric"): 210,
    ("Two-sample (Independent)", "Categorical"): 220,
    ("Two-sample (Dependent/Paired)", "Parametric"): 300,
    ("Two-sample (Dependent/Paired)", "Non-parametric"): 310,
    ("Two-sample (Dependent/Paired)", "Categorical"): 320,
    ("Multi-sample (Independent)", "Parametric"): 400,
    ("Multi-sample (Independent)", "Non-parametric"): 410,
    ("Multi-sample (Independent)", "Categorical"): 420,
    ("Multi-sample (Dependent/Paired)", "Parametric"): 500,
    ("Multi-sample (Dependent/Paired)", "Non-parametric"): 510,
    ("Multi-sample (Dependent/Paired)", "Categorical"): 520,
    ("Post-hoc Tests",): 525,
    ("Correlation & Association",): 600,
    ("Regression & Prediction",): 700,
    ("Survival Analysis",): 800,
    ("Diagnostic Accuracy",): 900,
    ("Agreement / Reliability",): 950,
    ("Trend / Time Series",): 970,
    ("Structure Discovery",): 930,
    ("Equivalence / Non-inferiority",): 980,
    ("Other Tests", "Parametric"): 1000,
    ("Other Tests", "Non-parametric"): 1010,
    ("Other Tests", "Categorical"): 1020,
    ("Assumptions & Diagnostics",): 1090,
    ("Diagnostics",): 1100,
}


def categorize_tests() -> list[dict]:
    """Categorize all definitions into an ordered tree for the 'All Tests' section."""
    categories: dict[tuple, set[str]] = defaultdict(set)

    for rule in _load_definitions():
        groups = _get_groups(rule.get("groups", "any"))
        relation = _get_relation(rule.get("relation", "any"))
        objective = rule.get("objective") or "Unknown"

        if objective == "Association/Correlation":
            cat_key = ("Correlation & Association",)
        elif objective == "Prediction":
            cat_key = ("Regression & Prediction",)
        elif objective == "Survival Analysis":
            cat_key = ("Survival Analysis",)
        elif objective == "Diagnostic Accuracy":
            cat_key = ("Diagnostic Accuracy",)
        elif objective == "Agreement / Reliability":
            cat_key = ("Agreement / Reliability",)
        elif objective == "Trend / Time Series":
            cat_key = ("Trend / Time Series",)
        elif objective == "Equivalence / Non-inferiority":
            cat_key = ("Equivalence / Non-inferiority",)
        elif objective == "Structure Discovery":
            cat_key = ("Structure Discovery",)
        elif objective == "Assumptions & Diagnostics":
            cat_key = ("Assumptions & Diagnostics",)
        elif groups == "1":
            if _is_parametric(rule):
                cat_key = ("One-sample", "Parametric")
            elif _is_nonparametric(rule):
                cat_key = ("One-sample", "Non-parametric")
            else:
                cat_key = ("One-sample", _third_bucket(rule))
        elif groups == "2" and relation == "Independent":
            if _is_parametric(rule):
                cat_key = ("Two-sample (Independent)", "Parametric")
            elif _is_nonparametric(rule):
                cat_key = ("Two-sample (Independent)", "Non-parametric")
            else:
                cat_key = ("Two-sample (Independent)", _third_bucket(rule))
        elif groups == "2" and relation == "Dependent":
            if _is_parametric(rule):
                cat_key = ("Two-sample (Dependent/Paired)", "Parametric")
            elif _is_nonparametric(rule):
                cat_key = ("Two-sample (Dependent/Paired)", "Non-parametric")
            else:
                cat_key = ("Two-sample (Dependent/Paired)", _third_bucket(rule))
        elif groups == "More than 2" and relation == "Independent":
            if _is_parametric(rule):
                cat_key = ("Multi-sample (Independent)", "Parametric")
            elif _is_nonparametric(rule):
                cat_key = ("Multi-sample (Independent)", "Non-parametric")
            else:
                cat_key = ("Multi-sample (Independent)", _third_bucket(rule))
        elif groups == "More than 2" and relation == "Dependent":
            if _is_parametric(rule):
                cat_key = ("Multi-sample (Dependent/Paired)", "Parametric")
            elif _is_nonparametric(rule):
                cat_key = ("Multi-sample (Dependent/Paired)", "Non-parametric")
            else:
                cat_key = ("Multi-sample (Dependent/Paired)", _third_bucket(rule))
        else:
            if _is_any_dist(rule):
                cat_key = ("Other Tests", _third_bucket(rule))
            elif _is_parametric(rule):
                cat_key = ("Other Tests", "Parametric")
            else:
                cat_key = ("Other Tests", "Non-parametric")

        categories[cat_key].add(rule["name"])

    ordered = sorted(
        categories.keys(),
        key=lambda k: _CATEGORY_PRIORITY.get(k, 9999),
    )
    return [
        {
            "main": key[0],
            "sub": key[1] if len(key) > 1 else None,
            "tests": sorted(categories[key]),
        }
        for key in ordered
    ]


def test_id_for_name(name: str, registry_titles: dict[str, str]) -> str | None:
    """Map a legacy definition name to a registry test id, if ported."""
    if name in _LEGACY_ALIASES:
        return _LEGACY_ALIASES[name]
    folded = name.casefold()
    for test_id, title in registry_titles.items():
        if title.casefold() == folded:
            return test_id
    return None


def get_catalog(registry_titles: dict[str, str], registry: dict | None = None) -> dict:
    """Everything the finder page needs in one payload."""
    definitions = []
    for rule in _load_definitions():
        item = dict(rule)
        item["test_id"] = test_id_for_name(rule["name"], registry_titles)
        definitions.append(item)
    checks = {}
    for test, entries in _load_checks().items():
        checks[test] = [
            [diag, cat, desc, _CHECK_TO_TEST_ID.get(diag)]
            for diag, cat, desc in entries
        ]
    return {
        "definitions": definitions,
        "categories": categorize_tests(),
        "registry_categories": categorize_registry(registry) if registry else [],
        "registry_titles": registry_titles,
        "checks": checks,
        "registry_details": REGISTRY_DETAILS,
        "objectives": get_objective_schema(),
    }


def categorize_registry(registry: dict) -> list[dict]:
    """Group registry test ids into a workflow-oriented hierarchy.

    Returns an ordered list of workflow sections. Each section contains
    ``main`` (workflow stage), ``sub`` (method sub-category), and ``tests``
    (list of test ids).  Stubs appear with empty test lists.
    """

    # Sub-category mapping: test_id -> sub-category name.
    # Tests not listed here fall into a default bucket for their group.
    _SUB: dict[str, str] = {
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
        "hosmer_lemeshow": "Model Diagnostics",
        # ── Reliability & Agreement ──
        "gwets_ac1": "Agreement",
        "krippendorff_alpha": "Agreement",
        "cohens_kappa": "Agreement",
        "fleiss_kappa": "Agreement",
        "weighted_kappa": "Agreement",
        "icc": "Reliability",
        "bland_altman": "Reliability",
        "passing_bablok": "Agreement",
        "deming_regression": "Agreement",
        "lins_concordance": "Agreement",
        # ── Prediction & Accuracy ──
        "sensitivity_specificity": "Classification Metrics",
        "roc_curve": "ROC Analysis",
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
    _WORKFLOW: list[tuple[str, list[str]]] = [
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
            "Correlation", "Linear Regression", "Logistic Regression",
            "GLM", "Model Diagnostics",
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
        s = "" if grouping.is_refined(tid) else _SUB.get(tid, "")
        by_group_sub[(g, s)].append(tid)

    result: list[dict] = []
    for main, sub_order in _WORKFLOW:
        subs_seen = set()
        if sub_order:
            for sub in sub_order:
                key = (main, sub)
                tests = sorted(by_group_sub.pop(key, []))
                result.append({"main": main, "sub": sub, "tests": tests})
                subs_seen.add(sub)
        # catch any remaining subs not in _WORKFLOW order
        for (g, s), tests in sorted(by_group_sub.items()):
            if g == main and s not in subs_seen:
                result.append({"main": main, "sub": s or None,
                               "tests": sorted(tests)})
                subs_seen.add(s)
        # stub: emit an empty section only if the main produced nothing
        if not sub_order and not any(r["main"] == main for r in result):
            result.append({"main": main, "sub": None, "tests": []})

    return result
