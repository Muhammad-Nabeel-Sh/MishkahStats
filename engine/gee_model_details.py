"""Catalog detail page for the Generalized Estimating Equations dialog."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_gee_model": {
        "name": "Generalized Estimating Equations (Population-Averaged GEE)",
        "test_id": "r_gee_model",
        "objective": "Population-averaged effects for clustered or repeated outcomes",
        "dependent_var": "Continuous, binary, events out of trials, count or positive skewed",
        "independent_var": "Categorical and/or continuous",
        "groups": "Observations within clusters (subjects, clinics, families)",
        "relation": "Linear on the link scale",
        "distribution": "Only the mean and variance function are assumed (quasi-likelihood)",
        "explanation": (
            "Fits a generalized linear model to clustered data and treats the correlation within clusters as a "
            "nuisance. A **working correlation** (exchangeable, AR(1), unstructured or independence) improves "
            "efficiency, and **robust (sandwich) standard errors** stay valid even when that working correlation "
            "is wrong. Effects are **population-averaged**: an odds ratio compares the average risk in two groups "
            "of the population, as a public-health or policy question asks."
        ),
        "formula": (
            "$$ \\sum_i D_i^\\top V_i^{-1}(y_i - \\mu_i) = 0, \\qquad "
            "V_i = \\phi A_i^{1/2} R(\\alpha) A_i^{1/2} $$"
        ),
        "decision_rules": (
            "- GEE answers population-averaged questions; a mixed model answers subject-specific ones. For a "
            "normal outcome with an identity link, the two coincide.\n"
            "- The sandwich SE needs many clusters (about 40 or more). With fewer, use a jackknife SE.\n"
            "- Missing observations must be missing completely at random for GEE to be unbiased; a likelihood-"
            "based mixed model only needs missing at random.\n"
            "- Compare working correlations with QIC; a big gap between robust and model-based SEs suggests a poor one."
        ),
        "core_assumptions": (
            "- The mean model (link and terms) is correct.\n"
            "- Clusters are independent of each other.\n"
            "- Enough clusters for the sandwich estimator.\n"
            "- Missing completely at random, or an analysis that models the dropout."
        ),
        "interpretation": (
            "*Tests of Model Effects* are robust Wald tests. *Coefficients* give population-averaged effects, with "
            "odds or rate ratios for logit and log links. The working correlation and QIC describe the dependence "
            "within clusters."
        ),
        "example": (
            "Does a smoking-cessation programme change the proportion of smokers across 4 annual visits? Response: "
            "smoking (yes/no); factor: programme; covariate: visit; cluster: participant; order: visit; AR(1)."
        ),
        "realworld_apps": (
            "Longitudinal epidemiology, cluster-randomised trials, family studies, panel surveys and repeated "
            "binary or count outcomes where the population average is the target."
        ),
    },
}
