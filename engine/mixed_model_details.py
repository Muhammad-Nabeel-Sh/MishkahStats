"""Catalog detail page for the Mixed Models dialog."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_mixed_model": {
        "name": "Mixed Models (Repeated Measures, Clustered Data)",
        "test_id": "r_mixed_model",
        "objective": "Relationship",
        "dependent_var": "Continuous",
        "independent_var": "Categorical and/or continuous, with a grouping variable",
        "groups": "Repeated or clustered",
        "relation": "Dependent",
        "distribution": "Normal (residuals and random effects)",
        "explanation": (
            "Regression and ANOVA for observations that are **not independent**: several "
            "measurements on each person, pupils within schools, patients within clinics. "
            "**Fixed effects** are what you want to estimate. **Random effects** let each group "
            "have its own baseline or slope, which accounts for the correlation inside groups. "
            "Mixed models keep all available observations when some are missing, and allow "
            "unequal group sizes and continuous time."
        ),
        "formula": (
            "$$ y = X\\beta + Zu + \\varepsilon, \\quad u \\sim N(0, G), \\quad "
            "\\varepsilon \\sim N(0, \\sigma^2 I) $$"
            "$$ \\text{Random intercept: } y_{ij} = \\beta_0 + \\beta_1 x_{ij} + u_j + \\varepsilon_{ij} $$"
        ),
        "decision_rules": (
            "- Choose random terms from the **design**: every unit sampled repeatedly gets a random intercept. "
            "If a predictor varies within units, consider its random slope too.\n"
            "- Use REML for reported estimates, and ML only to compare models with different fixed effects.\n"
            "- For a clinical trial with fixed visits (an MMRM), choose a **residual covariance** structure "
            "instead of random effects and put the visit in the Repeated role. Unstructured is the usual "
            "primary analysis; compare simpler structures (AR(1), Toeplitz, compound symmetry) by AIC.\n"
            "- Use Satterthwaite or Kenward–Roger df. With few groups, prefer Kenward–Roger.\n"
            "- A *singular fit* means the random part is too complex for these data."
        ),
        "core_assumptions": (
            "- The groups chosen capture the dependence, and groups are independent of each other.\n"
            "- Linearity, with normal residuals of constant variance (see the plots).\n"
            "- Normal random effects.\n"
            "- Missing data are missing at random given the variables in the model.\n"
            "- Enough groups to estimate a variance: with fewer than about five, a fixed factor is usually better."
        ),
        "interpretation": (
            "*Tests of Fixed Effects* and *Fixed Effects* read like regression output, for the "
            "average group. *Random Effects* show how much groups differ. The *ICC* is the share of "
            "variance between groups. *Marginal R²* counts fixed effects only, and *conditional R²* "
            "adds the random effects."
        ),
        "example": (
            "Does reaction time worsen with days of sleep deprivation? Response: reaction time; "
            "covariate: days; grouping variable: subject; random slope: days, so each person "
            "has a baseline and a rate of decline."
        ),
        "realworld_apps": (
            "Longitudinal studies and clinical trials with repeated visits, multilevel data in "
            "education and health services, multi-centre trials, and within-subject experiments."
        ),
    },
}
