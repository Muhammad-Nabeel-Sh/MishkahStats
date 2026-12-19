"""Typed test-finder decision metadata.

This module is the bridge between the narrative catalog (``REGISTRY_DETAILS``)
and the finder.  It gives every catalog entry exactly one classification:

``findable``
    The entry has one of the wizard objectives in ``finder_schema`` and
    canonical criteria.  Only these entries can be recommended.

``catalog_only``
    The entry is intentionally not offered by the wizard (diagnostics,
    reporting tables, quality/SPC, Bayesian analyses, and specialist methods
    whose finder objective has not been authored yet).  Each entry carries a
    human-readable reason.

Why this exists
---------------
The legacy data mixed five vocabularies for the same dimensions and used prose
values such as ``"Normal (residuals)"`` or ``"Categorical and/or continuous"``.
The runtime matcher treated those values as wildcards, so the catalog looked
complete while several analyses were unreachable.  Classification plus
canonical criteria validation makes the decision set explicit and fails fast
when the content drifts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from finder_schema import (
    CRITERIA_FIELDS,
    FIELD_OPTIONS,
    OBJECTIVE_ORDER,
)
from registry_details import REGISTRY_DETAILS

Status = Literal["findable", "catalog_only"]


@dataclass(frozen=True)
class TestSpec:
    """One catalog entry's finder decision metadata."""

    test_id: str
    name: str
    status: Status
    objective: str | None
    criteria: dict[str, Any]
    reason: str = ""

    @property
    def findable(self) -> bool:
        return self.status == "findable"

    @property
    def requires_r(self) -> bool:
        return self.test_id.startswith("r_")


# ── canonical criteria overrides ───────────────────────────────────────────
# Entries whose legacy/R metadata used prose objectives or criteria.  Every
# value here must be a canonical FIELD_OPTIONS value or the wildcard "any".
_OVERRIDES: dict[str, dict[str, Any]] = {
    # R model-builder umbrella entries (previously "Relationship" / prose).
    "r_nonlinear_regression": {
        "objective": "Prediction",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
    },
    "r_linear_model": {
        "objective": "Prediction",
        "dependent_var": "Continuous",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "Normal",
    },
    "r_generalized_linear_model": {
        "objective": "Prediction",
        "dependent_var": ["Binary/Dichotomous", "Discrete", "Continuous"],
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "Non-normal",
    },
    "r_mixed_model": {
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "Continuous",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "Normal",
    },
    "r_generalized_mixed_model": {
        "objective": "Multilevel / Longitudinal",
        "dependent_var": ["Binary/Dichotomous", "Discrete"],
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "Non-normal",
    },
    "r_gee_model": {
        "objective": "Multilevel / Longitudinal",
        "dependent_var": ["Continuous", "Binary/Dichotomous", "Discrete", "Ordinal"],
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
    },
    # Kaplan-Meier curves and the log-rank test handle any number of groups.
    "kaplan_meier": {"groups": ["2", "More than 2"]},
    "log_rank": {"groups": ["2", "More than 2"]},
    "r_survival_model": {
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
    },
    # Survival/time-series analyses that already fit an authored objective.
    "weighted_logrank": {
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
    },
    "nelson_aalen": {
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
    },
    "actuarial_life_table": {
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
    },
    "arima_forecast": {
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
    },
    "exponential_smoothing": {
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
    },
    "seasonal_decomposition": {
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
    },
    # Quality / SPC (catalog-only until now).
    "quality_xbar_r": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_xbar_s": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_imr": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_ewma": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_cusum": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_capability": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_factorial": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_rsm": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_gage_rr": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_gage_linearity": {"objective": "Quality / SPC", "dependent_var": "Continuous"},
    "quality_p_chart": {"objective": "Quality / SPC", "dependent_var": "Categorical"},
    "quality_np_chart": {"objective": "Quality / SPC", "dependent_var": "Categorical"},
    "quality_pareto": {"objective": "Quality / SPC", "dependent_var": "Categorical"},
    "quality_attribute_agreement": {"objective": "Quality / SPC", "dependent_var": "Categorical"},
    "quality_c_chart": {"objective": "Quality / SPC", "dependent_var": "Discrete"},
    "quality_u_chart": {"objective": "Quality / SPC", "dependent_var": "Discrete"},
    "quality_hotelling_t2_chart": {"objective": "Quality / SPC", "dependent_var": "Multiple Continuous"},
    "quality_mewma": {"objective": "Quality / SPC", "dependent_var": "Multiple Continuous"},
    # Bayesian inference.
    "r_bayes_ttest": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "None", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_ttest_directional": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "None", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_anova": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_mixed": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_regression": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": ["Continuous", "Multiple Continuous"],
        "groups": "any", "relation": "any", "distribution": "any",
    },
    "r_bayes_regression_subsets": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous", "groups": "any",
        "relation": "any", "distribution": "any",
    },
    "r_bayes_general": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "any", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_correlation": {
        "objective": "Bayesian Inference", "dependent_var": "Continuous",
        "independent_var": "Continuous", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_proportion": {
        "objective": "Bayesian Inference", "dependent_var": "Binary/Dichotomous",
        "independent_var": "None", "groups": "any", "relation": "any",
        "distribution": "any",
    },
    "r_bayes_contingency": {
        "objective": "Bayesian Inference",
        "dependent_var": ["Binary/Dichotomous", "Categorical"],
        "independent_var": ["Binary/Dichotomous", "Categorical"],
        "groups": "any", "relation": "any", "distribution": "any",
    },
    # Specialist association / regression methods now mapped to existing
    # objectives rather than remaining invisible.
    "effect_sizes_two_group": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "any",
    },
    "effect_size_generalized_eta": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "More than 2",
        "relation": "Independent", "distribution": "any",
    },
    "cochran_armitage": {
        "objective": "Association/Correlation", "dependent_var": "Ordinal",
        "independent_var": "Ordinal",
    },
    "breslow_day": {
        "objective": "Association/Correlation",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Binary/Dichotomous", "groups": "2",
        "relation": "Independent",
    },
    "bowker_test": {
        "objective": "Association/Correlation", "dependent_var": "Categorical",
        "independent_var": "Categorical", "relation": "Dependent",
    },
    "mcnemar_exact_test": {
        "objective": "Comparison", "dependent_var": "Binary/Dichotomous",
        "independent_var": "Binary/Dichotomous", "groups": "2",
        "relation": "Dependent",
    },
    "fisher_freeman_halton": {
        "objective": "Association/Correlation", "dependent_var": "Categorical",
        "independent_var": "Categorical",
    },
    "partial_correlation": {
        "objective": "Association/Correlation", "dependent_var": "Continuous",
        "independent_var": "Continuous",
    },
    "semipartial_correlation": {
        "objective": "Association/Correlation", "dependent_var": "Continuous",
        "independent_var": "Continuous",
    },
    "distance_correlation": {
        "objective": "Association/Correlation", "dependent_var": "Continuous",
        "independent_var": "Continuous",
    },
    "canonical_correlation": {
        "objective": "Association/Correlation",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Multiple Continuous",
    },
    "nonlinear_curve_fit": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Continuous",
    },
    "dose_response": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Continuous",
    },
    "penalized_regression": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
    },
    "quantile_regression": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
    },
    "robust_regression": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
    },
    "beta_regression": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
    },
    "zero_inflated_regression": {
        "objective": "Prediction", "dependent_var": "Discrete",
        "independent_var": "Multiple Continuous",
    },
    "tobit_regression": {
        "objective": "Prediction", "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
    },
    # Two-sample scale tests: a comparison family, not location tests.
    "ansari_bradley_test": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "Non-normal",
    },
    "mood_scale_test": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "Non-normal",
    },
    "klotz_test": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "Non-normal",
    },
    "lepage_test": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "Non-normal",
    },
    "cucconi_test": {
        "objective": "Comparison", "dependent_var": "Continuous",
        "independent_var": "Categorical", "groups": "2",
        "relation": "Independent", "distribution": "Non-normal",
    },
}

# Curated preference for the common "best first answer" in a family.  Scores
# are deliberately small and additive on top of criterion specificity; they
# never make an ineligible test match.  Keep this list focused on everyday
# workflows rather than every catalogue entry.
TEST_PRIORITY: dict[str, int] = {
    # one-sample / paired
    "one_sample_ttest": 40, "one_sample_z_test": 30,
    "one_sample_wilcoxon": 40, "sign_test_one_sample": 30,
    "one_sample_proportion": 40, "binomial_test": 30,
    "paired_ttest": 40, "wilcoxon_paired": 30, "sign_test_paired": 20,
    # two-group comparisons
    "welch_ttest": 40, "independent_ttest": 30, "yuen_ttest": 15,
    "f_test_variances": 5, "permutation_test": 10,
    "mann_whitney": 40, "brunner_munzel": 30,
    "chi_square_2x2": 30, "fisher_exact": 40, "two_sample_proportion": 30,
    # multi-group / multivariate
    "one_way_anova": 40, "welch_anova": 30, "two_way_anova": 15,
    "ancova": 10, "kruskal_wallis": 40, "mood_median": 30,
    "manova": 40, "hotelling_t2": 30,
    # association
    "pearson_correlation": 40, "spearman_correlation": 40,
    "kendall_tau": 30, "chi_square_independence": 40,
    "cochran_mantel_haenszel": 20,
    # prediction
    "simple_linear_regression": 40, "multiple_linear_regression": 40,
    "polynomial_regression": 20, "prediction_interval": 10,
    "logistic_regression": 40, "multinomial_logistic": 25,
    "ordinal_logistic": 40, "poisson_regression": 40,
    "negative_binomial_regression": 30,
    # diagnostic / survival
    "roc_curve": 40, "sensitivity_specificity": 40, "likelihood_ratio": 30,
    "kaplan_meier": 40, "log_rank": 35, "cox_regression": 30,
    "parametric_survival": 10,
    # structure / agreement / trend
    "r_efa": 40, "r_cfa": 30, "r_sem": 20, "r_growth": 15, "pca": 10,
    "cluster_analysis": 5, "bland_altman": 40, "icc": 30,
    "passing_bablok": 20, "deming_regression": 15, "lins_concordance": 10,
    "cohens_kappa": 40, "weighted_kappa": 40, "fleiss_kappa": 30,
    "krippendorff_alpha": 20, "mann_kendall": 40, "runs_test": 30,
    # equivalence / causal / multilevel / missing
    "tost_equivalence": 40, "non_inferiority": 30,
    "r_ps_match": 40, "r_ps_weight": 30, "r_aipw": 20, "r_did": 15, "r_dag": 5,
    "r_mmrm": 40, "r_linear_mixed": 30, "r_glmm": 25, "r_gee": 20,
    "r_missing_patterns": 40, "r_multiple_imputation": 30,
    # quality / Bayesian defaults
    "quality_xbar_r": 40, "quality_imr": 35, "quality_xbar_s": 30,
    "quality_ewma": 25, "quality_cusum": 20, "quality_capability": 30,
    "quality_factorial": 20, "quality_rsm": 15, "quality_gage_rr": 20,
    "quality_gage_linearity": 10, "quality_p_chart": 40,
    "quality_np_chart": 30, "quality_c_chart": 40, "quality_u_chart": 30,
    "quality_pareto": 20, "quality_attribute_agreement": 15,
    "quality_hotelling_t2_chart": 40, "quality_mewma": 30,
    "r_bayes_ttest": 40, "r_bayes_ttest_directional": 30,
    "r_bayes_anova": 40, "r_bayes_mixed": 25,
    "r_bayes_regression": 40, "r_bayes_regression_subsets": 20,
    "r_bayes_general": 30, "r_bayes_correlation": 40,
    "r_bayes_proportion": 40, "r_bayes_contingency": 30,
}

# Assumption/diagnostic checks: reachable from analysis guardrails, not the
# primary-test wizard.  Includes both the no-objective diagnostics and the four
# entries tagged with the non-wizard "Assumptions & Diagnostics" objective.
_DIAGNOSTIC_IDS = {
    "anderson_darling", "bartlett_sphericity", "bartlett_test", "breusch_godfrey",
    "breusch_pagan", "brown_forsythe", "chi2_variance", "chow_test", "cochran_c",
    "condition_index", "cooks_distance", "cramer_von_mises", "dagostino", "dfbetas", "dffits",
    "durbin_watson", "fligner_killeen", "grubbs", "iqr_outliers", "jarque_bera",
    "kpss", "ks_normality", "levene_test", "leverage", "ljung_box", "mahalanobis",
    "mardia", "mauchly_sphericity", "pettitt", "rainbow_test", "reset_test",
    "robust_outliers_mcd", "rosner", "shapiro_francia", "shapiro_wilk", "tolerance",
    "transformation_explorer", "vif", "von_neumann", "white_test",
}

_REPORTING_IDS = {
    "r_cross_table", "r_continuous_table", "r_regression_table",
    "r_summary_table", "r_survival_table", "r_univariate_regression",
}


def _catalog_reason(test_id: str, detail: dict) -> str:
    """A short, honest reason a detail is not offered by the wizard."""
    objective = detail.get("objective")
    if objective == "Assumptions & Diagnostics" or test_id in _DIAGNOSTIC_IDS:
        return ("Assumption/diagnostic check: run it from the analysis "
                "guardrails rather than the primary-test wizard.")
    if test_id in _REPORTING_IDS:
        return "Reporting table: use the Reporting or Tabulation workflow."
    if test_id in ("mr_frequencies", "mr_crosstabs", "custom_tables") or test_id.startswith(
            ("explore_", "prep_")):
        return "Descriptive table or graph with no test to recommend: find it under Explore & Describe."
    if test_id.startswith("tab_"):
        return ("Tabulation table: a quick report of a test or summary; use the "
                "Tabulation workflow, or the full analysis the finder recommends.")
    if test_id == "reference_intervals":
        return ("Laboratory method: find it under Method Comparison & Laboratory "
                "(the finder has no reference-interval objective).")
    if test_id == "degradation":
        return ("Reliability analysis of degradation measurements: find it under "
                "Reliability, next to Life Data Analysis.")
    if test_id.startswith("quality_"):
        return ("Quality/SPC analysis: a dedicated Quality objective is "
                "planned for the finder.")
    if test_id.startswith("r_bayes_"):
        return ("Bayesian analysis: a dedicated Bayesian objective is "
                "planned for the finder.")
    return ("Specialist analysis: a dedicated finder objective has not been "
            "authored yet.")


def _canonical_value(field: str, value: Any, *, test_id: str) -> str | list[str] | None:
    """Normalize one criterion, rejecting prose values for findable tests."""
    if value is None:
        return None
    if isinstance(value, (list, tuple, set)):
        kept: list[str] = []
        for item in value:
            if item == "any":
                continue
            if item not in FIELD_OPTIONS[field]:
                raise ValueError(
                    f"{test_id}.{field}: non-canonical criterion {item!r}")
            if item not in kept:
                kept.append(item)
        return kept or None
    if value == "any":
        return None
    if value not in FIELD_OPTIONS[field]:
        raise ValueError(
            f"{test_id}.{field}: non-canonical criterion {value!r}")
    return value


def _canonical_criteria(test_id: str, merged: dict) -> dict[str, Any]:
    criteria: dict[str, Any] = {}
    for field in CRITERIA_FIELDS:
        if field == "objective":
            continue
        normalized = _canonical_value(
            field, merged.get(field), test_id=test_id)
        if normalized is not None:
            criteria[field] = normalized
    return criteria


def _survival_binary_is_categorical(criteria: dict[str, Any]) -> dict[str, Any]:
    """In survival analysis a binary grouping (treatment vs control) is a
    two-level categorical predictor.  Without this, answering "Binary" hid
    Kaplan-Meier, log-rank and Cox and left only the wildcard entries."""
    iv = criteria.get("independent_var")
    values = iv if isinstance(iv, list) else [iv] if iv else []
    if "Categorical" in values and "Binary/Dichotomous" not in values:
        criteria = {**criteria,
                    "independent_var": ["Binary/Dichotomous", *values]}
    return criteria


def _build() -> tuple[dict[str, TestSpec], dict[str, dict]]:
    specs: dict[str, TestSpec] = {}
    effective: dict[str, dict] = {}

    for test_id, detail in REGISTRY_DETAILS.items():
        merged = dict(detail)
        # A few detail modules use one-element tuples for prose fields.  The
        # API contract (and RichText) expects strings.
        for field, value in list(merged.items()):
            if (isinstance(value, tuple) and len(value) == 1
                    and isinstance(value[0], str)):
                merged[field] = value[0]
        override = _OVERRIDES.get(test_id)
        if override:
            merged.update(override)

        objective = merged.get("objective")
        if objective in OBJECTIVE_ORDER:
            status: Status = "findable"
            criteria = _canonical_criteria(test_id, merged)
            if objective == "Survival Analysis":
                criteria = _survival_binary_is_categorical(criteria)
            reason = ""
        else:
            status = "catalog_only"
            criteria = {}
            reason = _catalog_reason(test_id, merged)

        # Remove the old loose criteria keys, then write only canonical values.
        for field in CRITERIA_FIELDS:
            merged.pop(field, None)
        if status == "findable":
            merged["objective"] = objective
            merged.update(criteria)
        else:
            # Keep the null objective for the catalog detail contract; the
            # reason lives in ``finder_catalog_only``.
            merged["objective"] = None

        effective[test_id] = merged
        specs[test_id] = TestSpec(
            test_id=test_id,
            name=detail.get("name", test_id),
            status=status,
            objective=objective if status == "findable" else None,
            criteria=criteria,
            reason=reason,
        )

    return specs, effective


SPECS, EFFECTIVE_DETAILS = _build()
FINDABLE_SPECS = {
    test_id: spec for test_id, spec in SPECS.items() if spec.findable}
CATALOG_ONLY_SPECS = {
    test_id: spec for test_id, spec in SPECS.items() if not spec.findable}
FINDABLE_DETAILS = {
    test_id: EFFECTIVE_DETAILS[test_id] for test_id in FINDABLE_SPECS}


def validate() -> None:
    """Raise if any catalog entry is unclassified or has drifted.

    Called at import time and by the test suite.  A failure here is a content
    bug, not a user-input error.
    """
    errors: list[str] = []
    missing = sorted(set(REGISTRY_DETAILS) - set(SPECS))
    extra = sorted(set(SPECS) - set(REGISTRY_DETAILS))
    if missing:
        errors.append("unclassified details: " + ", ".join(missing))
    if extra:
        errors.append("specs without details: " + ", ".join(extra))

    for test_id, spec in SPECS.items():
        if spec.status == "findable":
            if spec.objective not in OBJECTIVE_ORDER:
                errors.append(f"{test_id}: findable without a wizard objective")
            for field, value in spec.criteria.items():
                values = value if isinstance(value, list) else [value]
                for item in values:
                    if item not in FIELD_OPTIONS[field]:
                        errors.append(
                            f"{test_id}.{field}: non-canonical {item!r}")
        else:
            if not spec.reason.strip():
                errors.append(f"{test_id}: catalog-only without a reason")

    if errors:
        raise ValueError(
            "finder knowledge is inconsistent:\n  " + "\n  ".join(errors))


validate()

FINDER_COUNTS = {
    "details": len(SPECS),
    "findable": len(FINDABLE_SPECS),
    "catalog_only": len(CATALOG_ONLY_SPECS),
}
