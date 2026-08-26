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
    return [r["name"] for r in _load_definitions() if matches_rule(user_input, r)]


def get_conditional(user_input: dict):
    """Return (question, {option_label: [test_names]}) for disambiguation, or None."""
    obj = user_input.get("objective")
    dv = user_input.get("dependent_var")
    iv = user_input.get("independent_var")
    groups = user_input.get("groups")
    relation = user_input.get("relation")
    dist = user_input.get("distribution")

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


def get_catalog(registry_titles: dict[str, str]) -> dict:
    """Everything the finder page needs in one payload."""
    definitions = []
    for rule in _load_definitions():
        item = dict(rule)
        item["test_id"] = test_id_for_name(rule["name"], registry_titles)
        definitions.append(item)
    return {
        "definitions": definitions,
        "categories": categorize_tests(),
        "checks": _load_checks(),
    }


def categorize_registry(registry: dict) -> list[dict]:
    """Group registry test ids into the finder's 'All Tests' categories.

    Tests that have no legacy definition (e.g. diagnostics added in the desktop
    app) are grouped by their registry `group` field.
    """
    registry_titles = {tid: entry["name"] for tid, entry in registry.items()}
    cat_of_name: dict[str, tuple] = {}
    for cat in categorize_tests():
        for name in cat["tests"]:
            cat_of_name[name] = (cat["main"], cat["sub"])

    name_by_id: dict[str, str] = {}
    for defn in _load_definitions():
        tid = test_id_for_name(defn["name"], registry_titles)
        if tid:
            name_by_id[tid] = defn["name"]

    groups: dict[tuple, list[str]] = defaultdict(list)
    extras: dict[str, list[str]] = defaultdict(list)
    for tid, entry in registry.items():
        name = name_by_id.get(tid)
        if name and name in cat_of_name:
            groups[cat_of_name[name]].append(tid)
        else:
            extras[entry.get("group") or "Other"].append(tid)

    keys: list[tuple] = list(groups.keys())
    for extra_group in sorted(extras.keys()):
        keys.append((extra_group,))
    ordered = sorted(keys, key=lambda k: _CATEGORY_PRIORITY.get(k, 9999))
    result = []
    for key in ordered:
        if len(key) == 1 and key[0] in extras:
            result.append({"main": key[0], "sub": None,
                           "tests": sorted(extras[key[0]])})
        else:
            result.append({
                "main": key[0],
                "sub": key[1] if len(key) > 1 else None,
                "tests": sorted(groups[key]),
            })
    return result
