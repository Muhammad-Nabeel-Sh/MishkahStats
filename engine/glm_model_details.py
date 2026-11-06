"""Catalog detail page for the Generalized Linear Models dialog."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_generalized_linear_model": {
        "name": "Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)",
        "test_id": "r_generalized_linear_model",
        "objective": "Relationship",
        "dependent_var": "Binary, count or positive continuous",
        "independent_var": "Categorical and/or continuous",
        "groups": "Any",
        "relation": "N/A",
        "distribution": "Binomial, Poisson, negative binomial, Gamma or inverse Gaussian",
        "explanation": (
            "Regression for outcomes a straight line with normal errors does not suit. A **link "
            "function** connects the mean to the predictors, and the **family** describes the "
            "outcome: binomial for yes/no (logistic or probit regression), Poisson or negative "
            "binomial for counts and rates, Gamma or inverse Gaussian for positive, skewed "
            "values such as costs. Choose any factors, covariates and interactions, add "
            "marginal means with post-hocs, blocks, robust SEs, and save predictions back to "
            "the dataset."
        ),
        "formula": (
            "$$ g(\\mu_i) = x_i^\\top \\beta, \\qquad \\operatorname{Var}(y_i) = \\phi\\, V(\\mu_i) $$"
            "$$ \\text{logit}: \\ \\log\\frac{p}{1-p} = x^\\top\\beta, \\qquad "
            "\\text{count}: \\ \\log \\mu = x^\\top\\beta + \\log(\\text{exposure}) $$"
        ),
        "decision_rules": (
            "- **Yes/no outcome:** binomial, logit link. The exponentiated coefficient is an odds ratio.\n"
            "- **Counts:** start with Poisson, then read Pearson χ²/df. Well above 1 means overdispersion: "
            "use negative binomial or quasi-Poisson.\n"
            "- **Rates** (events per person-year): add the exposure variable.\n"
            "- **Positive, skewed values:** Gamma with a log link.\n"
            "- Likelihood-ratio tests are generally more reliable than Wald tests, especially in small "
            "samples or with very large coefficients."
        ),
        "core_assumptions": (
            "- Independent observations. Repeated or clustered data need a mixed model or GEE.\n"
            "- The right family and link, and linearity on the link scale.\n"
            "- Enough events: sparse outcomes or a predictor that separates the outcome make the "
            "estimates unstable.\n"
            "- For Poisson: mean equal to variance, checked through the dispersion."
        ),
        "interpretation": (
            "*Tests of Model Effects* say which terms matter. *Coefficients* are on the link scale; "
            "with logit and log links, the exponentiated values are odds or rate ratios: 1.5 means "
            "50% higher odds or rate per unit, holding the other terms fixed. An odds ratio is not "
            "a risk ratio unless the outcome is rare. *Estimated Marginal Means* are "
            "on the outcome's own scale (probabilities or means)."
        ),
        "example": (
            "Does a treatment reduce infection, adjusting for age? Response: infected (yes/no); "
            "factor: treatment; covariate: age; family: binomial. For infection counts with different "
            "follow-up, use Poisson or negative binomial with follow-up time as the exposure."
        ),
        "realworld_apps": (
            "Clinical risk factors and adjusted odds ratios, incidence rates, event counts, "
            "healthcare costs, and dose-response analysis with a probit link."
        ),
    },
}
