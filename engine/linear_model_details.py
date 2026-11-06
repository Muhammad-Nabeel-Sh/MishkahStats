"""Catalog detail page for the Linear Models dialog."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_linear_model": {
        "name": "Linear Models (ANOVA, ANCOVA, Regression)",
        "test_id": "r_linear_model",
        "objective": "Relationship",
        "dependent_var": "Continuous",
        "independent_var": "Categorical and/or continuous",
        "groups": "Any",
        "relation": "N/A",
        "distribution": "Normal (residuals)",
        "explanation": (
            "One dialog for the general linear model: **ANOVA is a linear model with factors, "
            "regression one with covariates, and ANCOVA one with both.** Choose any number of "
            "factors and covariates, the terms and interactions (`A*B + x`, `(A+B+C)^2`, "
            "`A/B`, `I(x^2)`), the sums-of-squares type and the factor coding; add estimated "
            "marginal means with post-hoc comparisons and simple effects, hierarchical blocks "
            "with ΔR², robust standard errors, and save residuals and influence measures back "
            "to the dataset."
        ),
        "formula": (
            "$$ y = X\\beta + \\varepsilon, \\quad \\hat\\beta = (X^\\top X)^{-1} X^\\top y $$"
            "$$ F = \\frac{SS_{term}/df_{term}}{SS_{error}/df_{error}}, \\qquad "
            "\\eta_p^2 = \\frac{SS_{term}}{SS_{term}+SS_{error}} $$"
        ),
        "decision_rules": (
            "- **Sums of squares matter only when cells are unequal.** Type III (SPSS, jamovi) "
            "tests each term after all others; Type II (R's `car`) respects marginality and has "
            "more power for main effects when there is no interaction; Type I depends on term "
            "order. Packages disagree because their defaults differ, so state the type you used.\n"
            "- With a real interaction, interpret simple effects (`A | B`) rather than main effects.\n"
            "- Report effect sizes and intervals, not only p-values.\n"
            "- Choose planned comparisons and the adjustment before seeing the data."
        ),
        "core_assumptions": (
            "- Linearity and correct terms (residuals vs fitted shows no pattern).\n"
            "- Independent errors. Repeated or clustered observations need a mixed model.\n"
            "- Constant error variance. If this fails, use robust SEs.\n"
            "- Normal errors, which matter mainly in small samples.\n"
            "- For ANCOVA: parallel slopes (the *equal slopes* check) and a covariate not "
            "affected by the factor."
        ),
        "interpretation": (
            "*Tests of Model Effects* say which terms explain variance, with partial η² and ω². "
            "*Coefficients* depend on the factor coding, which the footnote names; the tests "
            "of effects and marginal means do not. *Estimated Marginal Means* are means adjusted "
            "for the other terms, weighting cells equally."
        ),
        "example": (
            "Does a teaching method's effect on exam score depend on class size, adjusting for "
            "prior ability? Response: score; factors: method, size; covariate: ability; terms: "
            "`method*size + ability`; marginal means: `method | size`."
        ),
        "realworld_apps": (
            "Factorial experiments, adjusted group comparisons, multiple and hierarchical "
            "regression, dose and trend analyses, and most analyses taught as ANOVA or regression."
        ),
    },
}
