"""Catalog detail page for the Generalized Mixed Models dialog."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_generalized_mixed_model": {
        "name": "Generalized Mixed Models (Logistic, Poisson, Negative Binomial)",
        "test_id": "r_generalized_mixed_model",
        "objective": "Model a non-normal outcome with clustered or repeated observations",
        "dependent_var": "Binary, events out of trials, count or positive skewed",
        "independent_var": "Categorical and/or continuous, plus grouping variables",
        "groups": "Any; observations nested in groups such as subjects, schools or clinics",
        "relation": "Linear on the link scale (logit, log, ...)",
        "distribution": "Binomial, Poisson, negative binomial or Gamma given the random effects; normal random effects",
        "explanation": (
            "A generalized linear model with **random effects** for the groups the observations come from. "
            "Use it for a yes/no, a count or a skewed positive outcome measured repeatedly on the same people, "
            "or on people within clinics or schools. Each group gets its own intercept (and optionally slopes), "
            "drawn from a normal distribution, so observations in a group are correlated."
        ),
        "formula": (
            "$$ g\\big(E[y_{ij} \\mid u_j]\\big) = x_{ij}^\\top \\beta + z_{ij}^\\top u_j, "
            "\\qquad u_j \\sim N(0, G) $$"
        ),
        "decision_rules": (
            "- Fixed effects here are **conditional** (subject-specific): an odds ratio compares two people "
            "with the same random effect. For a population-averaged effect, use GEE.\n"
            "- Wald tests run liberal with few groups (under about 30). Prefer likelihood-ratio comparisons, or "
            "a parametric bootstrap, there.\n"
            "- With one random intercept, adaptive quadrature is more accurate than the Laplace approximation, "
            "especially for binary outcomes with small clusters.\n"
            "- For counts, check the Pearson χ²/df. Well above 1 means overdispersion; switch to the negative "
            "binomial family."
        ),
        "core_assumptions": (
            "- The outcome follows the chosen family given the random effects, with the chosen link.\n"
            "- Random effects are normal and independent of the predictors.\n"
            "- Groups are independent of each other.\n"
            "- Enough groups to estimate each variance (at least 5–10 per random term)."
        ),
        "interpretation": (
            "*Tests of Fixed Effects* say which terms matter. *Fixed Effects* give odds or rate ratios for a "
            "typical group. *Random Effects* show how much groups vary, and the latent-scale ICC shows how much "
            "of the variation lies between groups. Estimated marginal means are for a group whose random effects "
            "are 0."
        ),
        "example": (
            "Does a new protocol reduce infections across 40 hospitals, adjusting for patient age? Response: "
            "infection (yes/no); factor: protocol; covariate: age; grouping variable: hospital."
        ),
        "realworld_apps": (
            "Multi-centre clinical trials with binary endpoints, repeated counts (seizures, exacerbations), "
            "ecology field surveys, education outcomes within schools, and disease incidence by herd or region."
        ),
    },
}
