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

from registry_details import REGISTRY_DETAILS

_DATA_DIR = Path(__file__).resolve().parent / "data"

CRITERIA_FIELDS = [
    "objective", "dependent_var", "independent_var",
    "groups", "relation", "distribution",
]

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


def matches_rule(user_input: dict, rule: dict) -> bool:
    for key in CRITERIA_FIELDS:
        rule_val = rule.get(key)
        if rule_val is None:
            continue
        user_val = user_input.get(key)
        if rule_val == "any":
            continue
        if isinstance(rule_val, list):
            if user_val not in rule_val:
                return False
        else:
            if user_val != rule_val:
                return False
    return True


def find_matching_tests(user_input: dict) -> list[str]:
    matches = [r["name"] for r in _load_definitions() if matches_rule(user_input, r)]
    # R-backed analyses carry finder criteria on their registry-detail entry.
    # Return the test id (the frontend resolves labels via registry_titles).
    for test_id, detail in REGISTRY_DETAILS.items():
        if "objective" not in detail:
            continue
        if matches_rule(user_input, detail):
            matches.append(test_id)
    return matches


def get_conditional(user_input: dict):
    """Return (question, {option_label: [test_names]}) for disambiguation, or None."""
    obj = user_input.get("objective")
    dv = user_input.get("dependent_var")
    iv = user_input.get("independent_var")
    groups = user_input.get("groups")
    relation = user_input.get("relation")
    dist = user_input.get("distribution")

    # ── R-backed domains (Mixed / Psychometrics / Causal / Missing Data) ──
    # These are tailored to the answer set collected by the wizard (dv / iv /
    # groups / relation / distribution) rather than listing every R test.
    if obj == "Multilevel / Longitudinal":
        options: dict[str, list[str]] = {}
        repeated = relation == "Dependent" and groups in ("2", "More than 2")
        if repeated:
            options["Repeated-measures MMRM (continuous outcome)"] = ["r_mmrm"]
        if dv in ("Continuous", None):
            options["Linear mixed model (continuous outcome)"] = ["r_linear_mixed"]
        if dv == "Binary/Dichotomous":
            options["Generalized linear mixed model (binary outcome)"] = ["r_glmm"]
        if dv == "Count":
            options["Generalized linear mixed model (count/rate outcome)"] = ["r_glmm"]
        if dv == "Ordinal":
            options["Ordinal mixed model (cumulative link)"] = ["r_ordinal_mixed"]
        options["GEE — population-average effects"] = ["r_gee"]
        if iv == "Categorical":
            options["Estimated marginal means / pairwise contrasts"] = ["r_emmeans_compare"]
        if iv in ("Continuous", "Multiple Continuous"):
            options["Simple slopes (interaction follow-up)"] = ["r_mixed_slopes"]
        options["Mixed-model diagnostics (residuals, VIF, singularity)"] = [
            "r_mixed_diagnostics"]
        return ("Which multilevel model fits your design?", options)

    if obj == "Missing Data":
        options = {"Describe missing-data patterns (MCAR test, upset plot)": [
            "r_missing_patterns"]}
        if relation == "Dependent":
            options["Multiple imputation + pooled mixed model"] = ["r_multiple_imputation"]
        else:
            options["Multiple imputation with pooled estimates"] = ["r_multiple_imputation"]
        return ("What is your missing-data goal?", options)

    if obj == "Causal Inference":
        options = {
            "Propensity-score matching (ATT)": ["r_ps_match"],
            "Propensity-score weighting / overlap weights": ["r_ps_weight"],
            "Doubly-robust AIPW": ["r_aipw"],
        }
        if relation == "Dependent" and groups in ("2", "More than 2"):
            options["Difference-in-differences (pre/post design)"] = ["r_did"]
        if iv in ("Continuous", "Multiple Continuous"):
            options["Causal mediation (natural indirect effect)"] = ["r_mediation"]
        options["DAG — minimal sufficient adjustment set"] = ["r_dag"]
        return ("Which causal-inference method?", options)

    if obj == "Structure Discovery" and dv == "Binary/Dichotomous":
        return (
            "What is your goal?",
            {
                "IRT (item response theory: difficulty/discrimination)": ["r_irt"],
                "DIF (differential item functioning across groups)": ["r_dif"],
            },
        )

    if obj == "Structure Discovery":
        return (
            "What is your goal?",
            {
                "Exploratory factor analysis": ["r_efa", "Factor Analysis"],
                "Confirmatory factor analysis": ["r_cfa"],
                "Structural equation model (mediation/latent paths)": ["r_sem"],
                "Latent growth curve": ["r_growth"],
                "Scale reliability (McDonald's ω / Cronbach's α)": ["r_reliability"],
                "Item analysis (item-total, α-if-deleted)": ["r_item_analysis"],
                "Principal component analysis": ["PCA"],
                "Cluster analysis": ["Cluster Analysis"],
            },
        )

    if obj == "Agreement / Reliability" and iv == "Multiple Continuous":
        return (
            "What is your goal?",
            {
                "Reliability (McDonald's ω / Cronbach's α)": ["r_reliability"],
                "Item analysis (item-total, α-if-deleted)": ["r_item_analysis"],
            },
        )

    # 1 — One-sample parametric: σ known → z-test, σ unknown → t-test
    if (obj == "Comparison" and groups == "1" and iv == "None"
            and dv == "Continuous" and dist == "Normal"):
        return (
            "Do you know the population standard deviation (σ)?",
            {
                "Yes, σ is known — One-Sample Z-test": ["One-sample z-test"],
                "No, σ is unknown — One-Sample t-test": ["One-sample t-test"],
            },
        )

    # 2 — One-sample non-parametric
    if (obj == "Comparison" and groups == "1" and iv == "None"
            and dv in ("Ordinal", "Continuous") and dist == "Non-normal"):
        return (
            "What is the shape of your distribution?",
            {
                "Symmetrical — One-Sample Wilcoxon Signed-Rank Test": [
                    "One-sample Wilcoxon Signed-Rank Test"],
                "Heavily skewed — Sign Test": ["Sign Test (One-sample)"],
            },
        )

    # 3 — Two-sample independent parametric
    if (obj == "Comparison" and groups == "2" and relation == "Independent"
            and dv == "Continuous" and dist == "Normal"):
        return (
            "What is your analysis goal?",
            {
                "Compare means, equal variances — Student's t-test": [
                    "Student's t-test (Independent)"],
                "Compare means, unequal variances — Welch's t-test": [
                    "Welch's t-test (Independent, Unequal Variances)"],
                "Compare means with severe outliers — Yuen's Trimmed t-test": [
                    "Yuen's Trimmed t-test"],
                "Test equivalence of means within bounds — TOST": [
                    "Equivalence Test (TOST) - Two Independent Samples"],
                "Compare variances — F-Test for Two Variances": [
                    "F-Test for Two Variances"],
            },
        )

    # 4 — Two-sample independent non-parametric
    if (obj == "Comparison" and groups == "2" and relation == "Independent"
            and dv in ("Ordinal", "Continuous") and dist == "Non-normal"):
        return (
            "Do the groups have equal spread (variance)?",
            {
                "Equal group spreads — Mann-Whitney U Test": ["Mann-Whitney U Test"],
                "Unequal group spreads — Brunner-Munzel Test": ["Brunner-Munzel Test"],
            },
        )

    # 5 — Two-sample binary/categorical (independent)
    if (obj == "Comparison" and groups == "2" and relation == "Independent"
            and dv in ("Binary/Dichotomous", "Categorical")):
        return (
            "What is your analysis goal and sample size?",
            {
                "Test association (large sample) — Chi-Square Test": ["Chi-Square Test"],
                "Compare two specific proportions (large sample) — Two-Proportion Z-test": [
                    "Two-sample Proportion Test"],
                "Small sample (expected cells < 5) — Fisher's Exact Test": [
                    "Fisher's Exact Test"],
            },
        )

    # 6 — Two-sample dependent/paired non-parametric
    if (obj == "Comparison" and groups == "2" and relation == "Dependent"
            and dv in ("Ordinal", "Continuous") and dist == "Non-normal"):
        return (
            "What is the shape of the paired differences?",
            {
                "Symmetrical differences — Wilcoxon Signed-Rank Test": [
                    "Wilcoxon Signed-Rank Test"],
                "Heavily skewed differences — Sign Test (Paired)": ["Sign Test (Paired)"],
            },
        )

    # 7 — One-sample proportion (Binary DV)
    if (obj == "Comparison" and groups == "1" and iv == "None"
            and dv == "Binary/Dichotomous"):
        return (
            "What is your sample size?",
            {
                "Large (np ≥ 5) — One-Sample Proportion Z-test": [
                    "One-sample Proportion Test (Binomial Test)"],
                "Small (np < 5) — Exact Binomial Test": ["Binomial Test"],
            },
        )

    # 8 — One-sample categorical (multi-category DV)
    if (obj == "Comparison" and groups == "1" and iv == "None" and dv == "Categorical"):
        return (
            "What hypothesis are you testing?",
            {
                "Proportions match expected (large sample) — Chi-Square GOF": [
                    "Chi-Square Goodness-of-Fit Test"],
                "Proportions match expected (small sample) — Exact Multinomial Test": [
                    "Multinomial Test"],
                "Data follows a Poisson distribution — Poisson GOF": [
                    "Poisson Goodness-of-Fit Test"],
            },
        )

    # 9 — Multi-sample independent non-parametric
    if (obj == "Comparison" and groups == "More than 2"
            and relation == "Independent"
            and dv in ("Ordinal", "Continuous") and dist == "Non-normal"
            and iv == "Categorical"):
        return (
            "What best describes your data?",
            {
                "Equal group shapes — Kruskal-Wallis Test": ["Kruskal-Wallis Test"],
                "Unequal shapes / outliers — Mood's Median Test": ["Mood's Median Test"],
            },
        )

    # 9.5 — Multi-sample independent parametric (ANOVA family)
    if (obj == "Comparison" and groups == "More than 2"
            and relation == "Independent" and dv == "Continuous"
            and dist == "Normal" and iv == "Categorical"):
        return (
            "Which design applies?",
            {
                "One categorical independent variable — One-way ANOVA": ["One-way ANOVA"],
                "Two categorical independent variables — Two-way ANOVA": ["Two-way ANOVA"],
                "One categorical IV with continuous covariate(s) — ANCOVA": ["ANCOVA"],
            },
        )

    # 10 — Ordinal correlation (Spearman vs Kendall)
    if (obj == "Association/Correlation"
            and dv in ("Ordinal", "Continuous")
            and iv in ("Ordinal", "Continuous")
            and dist == "Non-normal"):
        return (
            "Are there many tied ranks?",
            {
                "Few ties — Spearman Rank Correlation": ["Spearman Rank Correlation"],
                "Many ties — Kendall's Tau-b": ["Kendall's Tau-b"],
            },
        )

    # 11 — Count regression (Poisson vs Negative Binomial)
    if obj == "Prediction" and dv == "Discrete":
        return (
            "How does the variance compare to the mean?",
            {
                "Mean ≈ Variance — Poisson Regression": ["Poisson Regression"],
                "Variance > Mean (overdispersion) — Negative Binomial Regression": [
                    "Negative Binomial Regression"],
            },
        )

    # 11.5 — Binary/Multinomial Logistic Regression
    if (obj == "Prediction"
            and dv in ("Binary/Dichotomous", "Categorical")
            and iv in ("Continuous", "Multiple Continuous", "Categorical")):
        return (
            "How many outcome categories?",
            {
                "2 outcome categories — Binary Logistic Regression": [
                    "Logistic Regression"],
                "3+ outcome categories — Multinomial Logistic Regression": [
                    "Multinomial Logistic Regression"],
            },
        )

    # 12 — Survival two-group (Kaplan-Meier vs Log-Rank vs Cox)
    if (obj == "Survival Analysis" and dv == "Time-to-event"
            and iv == "Categorical" and groups == "2" and relation == "Independent"):
        return (
            "Do you need to adjust for covariates?",
            {
                "No — estimate survival curves (Kaplan-Meier)": [
                    "Kaplan-Meier Survival Analysis"],
                "No — test for group difference (Log-Rank)": ["Log-Rank Test"],
                "Yes — adjust for covariates (Cox Regression)": [
                    "Cox Proportional Hazards Regression"],
            },
        )

    # 13 — Diagnostic binary metrics
    if (obj == "Diagnostic Accuracy" and dv == "Binary/Dichotomous"
            and iv == "Binary/Dichotomous"):
        return (
            "What do you want to report?",
            {
                "Overall accuracy (Sensitivity / Specificity / PPV / NPV)": [
                    "Sensitivity & Specificity Analysis"],
                "Likelihood ratios (LR+ / LR-)": ["Likelihood Ratio Analysis"],
            },
        )

    # 14 — Structure Discovery (PCA / Factor Analysis / Clustering)
    if obj == "Structure Discovery":
        return (
            "What type of data structure are you exploring?",
            {
                "Reduce many continuous variables to fewer components — Principal Component Analysis (PCA)": [
                    "PCA"],
                "Identify latent factors underlying observed variables — Factor Analysis (FA)": [
                    "Factor Analysis"],
                "Group observations by similarity — Cluster Analysis (k-means / hierarchical)": [
                    "Cluster Analysis"],
            },
        )

    # 15 — Agreement / Reliability
    if obj == "Agreement / Reliability":
        if dv == "Continuous":
            return (
                "Which agreement design applies?",
                {
                    "Two methods, same subjects — Bland-Altman Analysis": [
                        "Bland-Altman Analysis"],
                    "Two+ raters/methods, continuous outcome — Intraclass Correlation Coefficient (ICC)": [
                        "Intraclass Correlation Coefficient (ICC)"],
                },
            )
        if dv in ("Categorical", "Binary/Dichotomous"):
            return (
                "How many raters and what measurement level?",
                {
                    "2 raters, nominal categories — Cohen's Kappa": [
                        "Cohen's Kappa (Agreement Analysis)"],
                    "2 raters, ordinal categories — Weighted Kappa": ["Weighted Kappa"],
                    "3+ raters, nominal categories — Fleiss' Kappa": ["Fleiss' Kappa"],
                    "3+ raters, any level, missing data allowed — Krippendorff's Alpha": [
                        "Krippendorff's Alpha"],
                },
            )

    # 16 — Trend / Time Series
    if obj == "Trend / Time Series":
        if groups == "1":
            return (
                "What is the nature of your data?",
                {
                    "Binary/continuous sequence — test for randomness (Runs Test)": [
                        "Runs Test for Randomness"],
                    "Continuous time-series — detect monotonic trend (Mann-Kendall)": [
                        "Mann-Kendall Trend Test"],
                },
            )

    # 17 — Equivalence / Non-inferiority
    if obj == "Equivalence / Non-inferiority":
        if groups == "2" and relation == "Independent" and dv == "Continuous":
            return (
                "Which design applies?",
                {
                    "Two independent groups, continuous outcome — TOST (Two One-Sided Tests)": [
                        "Equivalence Test (TOST) - Two Independent Samples"],
                },
            )

    return None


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
        ("Assumptions & Diagnostics", [
            "Normality", "Homogeneity", "Independence", "Linearity",
            "Multicollinearity", "Outliers", "Influence", "Other Diagnostics",
        ]),
        ("Compare Groups", [
            "Parametric", "Non-parametric", "Categorical",
        ]),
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
        ("Reporting", [
            "Descriptive Tables", "Model Tables", "Survival Tables",
        ]),
        ("Dimension Reduction", [
            "Factor Analysis",
        ]),
        ("Advanced / Specialized", [
            "Survival Analysis", "Post-hoc Tests", "Time Series",
        ]),
    ]

    # Collect test ids by (group, sub).
    by_group_sub: dict[tuple[str, str], list[str]] = defaultdict(list)
    for tid, entry in registry.items():
        g = entry.get("group", "Advanced / Specialized")
        s = _SUB.get(tid, "")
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
        # stubs: always emit a single entry
        if not sub_order:
            result.append({"main": main, "sub": None, "tests": []})

    return result
