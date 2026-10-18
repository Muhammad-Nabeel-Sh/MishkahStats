"""Catalog detail pages for the latent-correlation (polychoric/tetrachoric/
polyserial) domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_polychoric": {
        "name": "Polychoric Correlation",
        "test_id": "r_polychoric",
        "objective": "Association/Correlation",
        "dependent_var": "Ordinal",
        "independent_var": "Ordinal",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "Estimates the correlation between two **ordinal** variables by "
            "assuming each observed category is a coarse measurement of an "
            "underlying latent continuous variable. The latent variables are "
            "jointly normal and the polychoric correlation ρ is their linear "
            "association. It recovers the relationship that Pearson's r "
            "understates when coarse ordinal scales are treated as numeric."
        ),
        "formula": (
            "$$ x = j \\iff \\tau^{x}_{j-1} < x^* \\le \\tau^{x}_{j}, \\quad "
            "y = k \\iff \\tau^{y}_{k-1} < y^* \\le \\tau^{y}_{k} $$\n\n"
            "with $(x^*, y^*) \\sim \\mathcal{N}(0, 0, 1, 1, \\rho)$; the "
            "thresholds $\\tau$ and ρ are estimated by maximum likelihood."
        ),
        "decision_rules": (
            "- Report ρ with its standard error and confidence interval.\n"
            "- |ρ| < .10 negligible, < .30 weak, < .50 moderate, < .70 strong, "
            "otherwise very strong.\n"
            "- A significant χ² test of bivariate normality flags departure from "
            "the latent-normal model."
        ),
        "core_assumptions": (
            "- Both variables are **ordinal** (ordered categories).\n"
            "- A continuous latent variable underlies each observed scale.\n"
            "- The latent pair is bivariate normal; independent observations.\n"
            "- Adequate cell counts — sparse category combinations are unstable."
        ),
        "interpretation": (
            "ρ estimates the association between the latent traits rather than "
            "the crudely observed categories, so it is typically larger in "
            "magnitude than Pearson's r computed on the same codes. Treat it as "
            "the correlation the variables would show if measured continuously."
        ),
        "example": (
            "Correlating a 5-point satisfaction item with a 4-level frequency "
            "item in a survey, where treating the codes as interval data would "
            "attenuate the estimate."
        ),
        "realworld_apps": (
            "Psychometrics (Likert-scale items), survey research, and structural "
            "equation models built on ordinal indicators."
        ),
    },
    "r_tetrachoric": {
        "name": "Tetrachoric Correlation",
        "test_id": "r_tetrachoric",
        "objective": "Association/Correlation",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Binary/Dichotomous",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The special case of the polychoric correlation for two **binary** "
            "variables. It assumes each 0/1 variable is a dichotomised version "
            "of a latent continuous trait and estimates the correlation between "
            "those latent traits. Unlike the phi coefficient, ρ is not bounded "
            "away from ±1 by unequal marginals."
        ),
        "formula": (
            "$$ x = 1 \\iff x^* > \\tau^{x}, \\quad y = 1 \\iff y^* > \\tau^{y}, "
            "\\quad (x^*, y^*) \\sim \\mathcal{N}(0, 0, 1, 1, \\rho) $$\n\n"
            "The thresholds reproduce the observed marginal proportions and ρ "
            "reproduces the observed 2×2 association."
        ),
        "decision_rules": (
            "- Report ρ with its SE and confidence interval.\n"
            "- Compare with the phi coefficient: ρ ≥ |phi| in general, and the "
            "gap widens as the marginal splits become more unequal."
        ),
        "core_assumptions": (
            "- Both variables are **binary** (dichotomous).\n"
            "- An underlying continuous, normally distributed liability exists.\n"
            "- The liability pair is bivariate normal; independent observations.\n"
            "- Every 2×2 cell should be non-empty."
        ),
        "interpretation": (
            "ρ measures the association between the latent liabilities, giving "
            "a scale-free effect that is comparable across items with different "
            "base rates. It is the natural correlation for 2×2 tables in "
            "psychometrics."
        ),
        "example": (
            "Correlating two yes/no diagnostic items, or two binary risk "
            "factors, when the phi coefficient understates the shared liability."
        ),
        "realworld_apps": (
            "Item-response and factor analysis of dichotomous items, twin "
            "studies, and epidemiology of binary risk factors."
        ),
    },
    "r_polyserial": {
        "name": "Polyserial Correlation",
        "test_id": "r_polyserial",
        "objective": "Association/Correlation",
        "dependent_var": "Continuous",
        "independent_var": "Ordinal",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "Estimates the correlation between a **continuous** variable and an "
            "**ordinal** variable by treating the ordinal variable as a "
            "coarsely measured latent continuous trait. It generalises the "
            "point-biserial/biserial idea to ordered categories with more than "
            "two levels."
        ),
        "formula": (
            "$$ y = k \\iff \\tau^{y}_{k-1} < y^* \\le \\tau^{y}_{k}, \\quad "
            "(x, y^*) \\sim \\mathcal{N}(0, 0, \\sigma_x^2, 1, \\rho) $$\n\n"
            "where $x$ is observed continuously and ρ is estimated by maximum "
            "likelihood together with the thresholds."
        ),
        "decision_rules": (
            "- Report ρ with its SE and confidence interval.\n"
            "- |ρ| < .10 negligible, < .30 weak, < .50 moderate, < .70 strong, "
            "otherwise very strong."
        ),
        "core_assumptions": (
            "- One variable is **continuous**; the other is **ordinal**.\n"
            "- The ordinal variable reflects an underlying normal latent trait.\n"
            "- The continuous variable and the latent trait are bivariate normal.\n"
            "- Independent observations; each ordinal level should be populated."
        ),
        "interpretation": (
            "ρ is the correlation the two variables would show if the ordinal "
            "one were measured on a continuous scale. It corrects the "
            "attenuation seen when a coarse ordinal code is correlated with a "
            "continuous measure using Pearson's r."
        ),
        "example": (
            "Correlating a continuous test score with a 4-level education "
            "category, or a lab value with an ordered severity rating."
        ),
        "realworld_apps": (
            "Psychometrics (continuous trait vs Likert item), epidemiology "
            "(biomarker vs ordered exposure), and educational measurement."
        ),
    },
}
