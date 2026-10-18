"""Catalog detail pages for the multivariate / Cox-residual domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_mancova": {
        "name": "MANCOVA — Multivariate Analysis of Covariance",
        "test_id": "r_mancova",
        "objective": "Comparison",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": "Normal",
        "explanation": (
            "Multivariate Analysis of Covariance extends MANOVA by adjusting "
            "several continuous outcomes for one or more continuous covariates. "
            "It tests whether group means differ on the **combined** dependent "
            "variables after removing covariate effects."
        ),
        "formula": (
            "$$ \\text{cbind}(Y_1,\\dots,Y_k) = \\mu + \\beta_{\\text{group}}"
            " + \\sum_j \\gamma_j X_j + \\varepsilon $$"
        ),
        "decision_rules": (
            "- Reject H₀ for a term when its multivariate p (Pillai's trace) < α.\n"
            "- Pillai's trace is the most robust criterion to assumption violations.\n"
            "- A significant covariate means it predicts the combined outcomes."
        ),
        "core_assumptions": (
            "- Multivariate normality of the residuals within groups.\n"
            "- Homogeneity of covariance matrices across groups (Box's M).\n"
            "- Linear relationship between covariates and outcomes; independent observations."
        ),
        "interpretation": (
            "Report the Type-III multivariate test for each term (Pillai, approx. "
            "F, num/den df, p) and follow a significant group effect with "
            "univariate ANCOVAs / discriminant analysis."
        ),
        "example": (
            "Comparing two teaching methods on a battery of maths and reading "
            "scores, adjusting for prior ability."
        ),
        "realworld_apps": (
            "Psychology experiments, education trials, clinical trials with "
            "multiple correlated endpoints."
        ),
    },
    "r_rm_manova": {
        "name": "Repeated-Measures MANOVA",
        "test_id": "r_rm_manova",
        "objective": "Comparison",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Dependent",
        "distribution": "Normal",
        "explanation": (
            "Repeated-measures MANOVA analyses a within-subject factor when "
            "**several** dependent variables are measured repeatedly. It tests "
            "the multivariate within-subject `time` effect and the "
            "`group × time` interaction."
        ),
        "formula": (
            "$$ Y_{ij} = \\mu + \\text{group}_j + \\text{time}_i"
            " + (\\text{group}\\times\\text{time})_{ij} + \\varepsilon_{ij} $$"
        ),
        "decision_rules": (
            "- A significant `time` effect means the repeated measures differ overall.\n"
            "- A significant `group:time` interaction means the time profile "
            "differs between groups.\n"
            "- Multivariate tests avoid the sphericity assumption of univariate RM-ANOVA."
        ),
        "core_assumptions": (
            "- Multivariate normality of the transformed responses.\n"
            "- Homogeneity of covariance matrices across groups.\n"
            "- Complete (or MCAR) repeated measurements."
        ),
        "interpretation": (
            "Report the within-subject multivariate table (Pillai, approx. F, "
            "num/den df, p) for `time` and `group:time`; follow a significant "
            "interaction with profile plots and simple-effects tests."
        ),
        "example": (
            "Comparing treatment groups on repeated measures of systolic blood "
            "pressure, cholesterol and heart rate over four visits."
        ),
        "realworld_apps": (
            "Longitudinal trials with several correlated outcomes, "
            "pre/post/post clinical assessments."
        ),
    },
    "r_martingale_residuals": {
        "name": "Cox Martingale Residuals",
        "test_id": "r_martingale_residuals",
        "objective": "Survival Analysis",
        "dependent_var": "Time-to-event",
        "independent_var": "Multiple Continuous",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": "Normal",
        "explanation": (
            "Martingale residuals from a Cox proportional-hazards model measure "
            "the excess events observed minus those expected for each subject. "
            "They are used to **check the functional form** of continuous "
            "covariates and to **detect outliers**."
        ),
        "formula": (
            "$$ r_i = \\delta_i - \\hat{H}_0(t_i)\\,\\exp(\\hat{\\beta}' x_i) $$"
        ),
        "decision_rules": (
            "- Plot the residuals against the linear predictor or each covariate; "
            "a non-linear trend suggests a misspecified functional form.\n"
            "- Residuals with |r| > 2 are potential outliers / influential subjects.\n"
            "- The residuals sum to approximately zero by construction."
        ),
        "core_assumptions": (
            "- Proportional hazards and log-linear covariate effects.\n"
            "- Independent censoring; correctly specified model."
        ),
        "interpretation": (
            "Report the residual summary (min/Q1/median/Q3/max), the number of "
            "large-magnitude residuals, and the residuals-vs-linear-predictor "
            "trend. Follow a trend with a transformed covariate (e.g. spline)."
        ),
        "example": (
            "Checking whether age enters a Cox model for lung-cancer survival "
            "linearly, and flagging unusually long survivors."
        ),
        "realworld_apps": (
            "Clinical survival modelling, epidemiology, reliability / "
            "time-to-failure engineering."
        ),
    },
}
