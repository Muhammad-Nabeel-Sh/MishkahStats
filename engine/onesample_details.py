"""Catalog detail pages for the one-sample Hotelling T² / rank ε² domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_one_sample_hotelling": {
        "name": "One-Sample Hotelling's T²",
        "test_id": "r_one_sample_hotelling",
        "objective": "Comparison",
        "dependent_var": "Multiple Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Normal",
        "explanation": (
            "One-sample Hotelling's T² generalises the one-sample t-test to a "
            "**mean vector**: it tests whether several continuous variables have a "
            "joint mean equal to a hypothesized vector, accounting for their "
            "correlations. Reporting a single omnibus test avoids the inflated "
            "Type I error of running one t-test per variable."
        ),
        "formula": (
            "$$ T^2 = n\\,(\\bar{\\mathbf{x}} - \\boldsymbol{\\mu}_0)^\\top "
            "S^{-1} (\\bar{\\mathbf{x}} - \\boldsymbol{\\mu}_0) $$"
            "$$ F = \\frac{n - p}{p\\,(n - 1)}\\,T^2 \\sim F_{p,\\,n-p} $$"
        ),
        "decision_rules": (
            "- Reject $H_0: \\boldsymbol{\\mu} = \\boldsymbol{\\mu}_0$ when $p < \\alpha$.\n"
            "- Requires $n > p$ (more observations than variables) and a "
            "nonsingular covariance matrix.\n"
            "- After a significant result, inspect the univariate means to see "
            "which variables drive the difference."
        ),
        "core_assumptions": (
            "- Independent observations drawn from a **multivariate normal** population.\n"
            "- Homogeneous covariance; no multivariate outliers.\n"
            "- More observations than variables ($n > p$).",
        ),
        "interpretation": (
            "A significant T² means the *combination* of means differs from the "
            "hypothesized vector; the individual variables may or may not differ "
            "on their own."
        ),
        "example": (
            "A lab measures three biomarkers (e.g. systolic BP, cholesterol, "
            "glucose) on a sample and asks whether the joint mean equals a "
            "reference profile such as (120, 180, 100)."
        ),
        "realworld_apps": (
            "Assay/device validation, quality control against a target profile, "
            "and multivariate one-group comparisons in biomedical research."
        ),
    },
    "rank_epsilon_squared": {
        "name": "Kruskal–Wallis Rank ε²",
        "test_id": "rank_epsilon_squared",
        "objective": "Comparison",
        "dependent_var": ["Continuous", "Ordinal"],
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **rank epsilon-squared** (ε²_R) is the effect size that accompanies "
            "the Kruskal–Wallis test. It converts the Kruskal–Wallis H statistic "
            "into the proportion of rank variance explained by group membership, "
            "giving a distribution-free analogue of η² for comparing three or more "
            "independent groups."
        ),
        "formula": (
            "$$ \\varepsilon^2_R = \\frac{H\\,(n+1)}{n^2 - 1} "
            "\\qquad\\left(\\text{corrected: } \\frac{H - k + 1}{n - k}\\right) $$"
        ),
        "decision_rules": (
            "- Interpret alongside the Kruskal–Wallis p-value: reject $H_0$ when "
            "$p < \\alpha$.\n"
            "- Effect size bands: $\\varepsilon^2 < .01$ small, $.01$–$.06$ medium, "
            "$\\geq .14$ large.\n"
            "- Always report ε² with the omnibus H and its df; follow a significant "
            "result with pairwise post-hoc comparisons."
        ),
        "core_assumptions": (
            "- Independent observations; ordinal or continuous outcome.\n"
            "- Groups are independent and the outcome distribution is non-normal "
            "(or the data are ranked).\n"
            "- The shape of the distributions is comparable across groups.",
        ),
        "interpretation": (
            "ε²_R is the share of the ranked outcome's variability attributable to "
            "group membership; η²_H = H/(n−1) is a related unadjusted reference."
        ),
        "example": (
            "Comparing patient satisfaction (ordinal) across three clinics with a "
            "Kruskal–Wallis test, then reporting ε² to quantify how strongly clinic "
            "membership explains satisfaction ranks."
        ),
        "realworld_apps": (
            "Non-parametric group comparisons in psychology, education, medicine, "
            "and any setting with ordinal outcomes or small non-normal samples."
        ),
    },
}
