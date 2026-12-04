"""Catalog detail pages for the agreement / reliability domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_brennan_prediger": {
        "name": "Brennan–Prediger Coefficient",
        "test_id": "r_brennan_prediger",
        "objective": "Agreement / Reliability",
        "dependent_var": "Ordinal",
        "independent_var": "None",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Brennan–Prediger coefficient** is a chance-corrected "
            "inter-rater agreement index. Unlike kappa, its chance agreement "
            "does not depend on the raters' marginal distributions: it assumes "
            "each of the q categories is equally likely by chance (P_e = 1/q), "
            "so it is not affected by prevalence or by the high-agreement paradox."
        ),
        "formula": (
            "$$ \\hat{\\gamma} = \\frac{P_a - P_e}{1 - P_e}, \\quad "
            "P_e = \\frac{1}{q} \\ (\\text{weighted: } T_w/q^2) $$"
        ),
        "decision_rules": (
            "- γ̂ near 1 indicates strong agreement; values ≤ 0 indicate no "
            "better than chance.\n"
            "- Interpret with the 95% CI: an interval spanning 0 means chance "
            "agreement cannot be ruled out.\n"
            "- Weighting should be chosen **a priori** for ordinal scales."
        ),
        "core_assumptions": (
            "- ≥ 2 raters rate the same subjects on the same categorical scale.\n"
            "- Subjects are independent; raters are exchangeable.\n"
            "- The category set is fixed across raters."
        ),
        "interpretation": (
            "Report γ̂ with its confidence interval. Because Pe uses the "
            "marginals directly, γ̂ is more stable than kappa when one category "
            "dominates."
        ),
        "example": (
            "Three pathologists classify 60 biopsies as benign / borderline / "
            "malignant; the Brennan–Prediger coefficient summarises agreement."
        ),
        "realworld_apps": (
            "Diagnostic imaging reads, content analysis coding, ordinal rating "
            "scales in psychology."
        ),
    },
    "r_bangdiwala_b": {
        "name": "Bangdiwala's B (Agreement Chart)",
        "test_id": "r_bangdiwala_b",
        "objective": "Agreement / Reliability",
        "dependent_var": "Ordinal",
        "independent_var": "None",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "**Bangdiwala's B** is a graphical agreement statistic derived from "
            "the agreement chart: the ratio of the observed agreement area to "
            "the area expected under perfect agreement. It is bounded above by "
            "1 (perfect agreement) and is easy to read alongside the chart."
        ),
        "formula": (
            "$$ B = \\frac{\\sum_k q_k^{2}}{\\sum_k p_k^{2}} $$"
        ),
        "decision_rules": (
            "- B close to 1 = near-perfect agreement; B near 0 = chance-level.\n"
            "- B < 0 signals agreement worse than chance.\n"
            "- Read B together with the agreement chart and its CI."
        ),
        "core_assumptions": (
            "- ≥ 2 raters, categorical (typically ordinal) scale.\n"
            "- Independent subjects; the same category set for all raters."
        ),
        "interpretation": (
            "B summarises how much of the perfect-agreement area is realised by "
            "the observed ratings; it complements kappa-family coefficients."
        ),
        "example": (
            "Two radiologists rate mammograms on a 5-point BI-RADS scale; B "
            "quantifies agreement while the chart shows where they diverge."
        ),
        "realworld_apps": (
            "Medical imaging, quality grading, ordinal scale validation."
        ),
    },
    "r_gwet_ac2": {
        "name": "Gwet's AC2 (Weighted Agreement)",
        "test_id": "r_gwet_ac2",
        "objective": "Agreement / Reliability",
        "dependent_var": "Ordinal",
        "independent_var": "None",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "**Gwet's AC2** is the weighted (ordinal) counterpart of AC1. It "
            "uses Gwet's chance-agreement term (scaled by the total weight) so it stays stable "
            "when agreement is high or one category is very common — the "
            "situations where weighted kappa collapses."
        ),
        "formula": (
            "$$ AC_2 = \\frac{P_a - P_e}{1 - P_e}, \\quad "
            "P_e = \\frac{T_w}{q(q-1)}\\sum_k \\pi_k(1-\\pi_k) $$"
        ),
        "decision_rules": (
            "- AC2 near 1 = strong weighted agreement.\n"
            "- Use quadratic weights for equally-spaced ordinal scales; linear "
            "weights when disagreements are proportional to distance.\n"
            "- Check the bootstrap CI for precision."
        ),
        "core_assumptions": (
            "- ≥ 2 raters, ordinal scale with a known category ordering.\n"
            "- Independent subjects; the weights encode the cost of disagreement."
        ),
        "interpretation": (
            "AC2 penalises larger ordinal disagreements more than smaller ones "
            "and, unlike weighted kappa, does not collapse under high agreement."
        ),
        "example": (
            "Three clinicians grade disease severity on a 1–5 scale; AC2 with "
            "quadratic weights quantifies weighted agreement."
        ),
        "realworld_apps": (
            "Clinical severity scales, Likert ratings, expert panel scoring."
        ),
    },
    "r_icc_average": {
        "name": "ICC — Average-Measures Reliability",
        "test_id": "r_icc_average",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "Normal",
        "explanation": (
            "Average-measures **intraclass correlations** quantify how reliably "
            "the **mean** of k raters reproduces the true score. The three forms "
            "differ in their model: ICC(1,k) one-way random, ICC(2,k) two-way "
            "random (absolute agreement) and ICC(3,k) two-way mixed "
            "(consistency)."
        ),
        "formula": (
            "$$ ICC(k) = \\frac{MS_B - MS_E}{MS_B + (k-1)MS_E} $$"
        ),
        "decision_rules": (
            "- Report the form matching the design: ICC(2,k) when raters are a "
            "random sample and absolute agreement matters; ICC(3,k) for fixed "
            "raters and consistency.\n"
            "- Values ≥ 0.75 are conventionally 'good', ≥ 0.90 'excellent'.\n"
            "- Use the 95% CI, not the point estimate alone."
        ),
        "core_assumptions": (
            "- Continuous measurements, approximately normal within subjects.\n"
            "- ≥ 2 raters measure each subject; subjects are independent."
        ),
        "interpretation": (
            "ICC(k) is the reliability of the average rating across the k raters "
            "and is always ≥ the single-measures ICC."
        ),
        "example": (
            "Three devices measure the same specimens; ICC(2,k) shows how "
            "reliably their mean reproduces the true value."
        ),
        "realworld_apps": (
            "Measurement-system studies, test-retest reliability, instrument "
            "validation, gage R&R."
        ),
    },
    "loa_trend": {
        "name": "Bland–Altman Limits of Agreement (Proportional Bias)",
        "test_id": "loa_trend",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "groups": "2",
        "relation": "Dependent",
        "distribution": "Normal",
        "explanation": (
            "**Bland–Altman** analysis plots the difference between two methods "
            "against their average and reports the bias and limits of agreement "
            "(LoA). When the difference trends with the magnitude of the "
            "measurement, a **proportional bias** is present and regression-based "
            "limits of agreement are required."
        ),
        "formula": (
            "$$ \\bar{d} \\pm z_{1-\\alpha/2}\\, s_d, \\qquad "
            "d_i = a + b\\,\\bar{m}_i + \\varepsilon_i $$"
        ),
        "decision_rules": (
            "- If the slope of d on the average is significant (p < .05), report "
            "regression-based LoA at clinically relevant averages.\n"
            "- Otherwise the constant bias ± z·SD LoA are appropriate.\n"
            "- Check that the differences are approximately normal and free of "
            "outliers."
        ),
        "core_assumptions": (
            "- Paired measurements by the two methods on the same subjects.\n"
            "- Differences approximately normal with constant variance."
        ),
        "interpretation": (
            "Bias is the systematic offset; the LoA bound the 95% range of "
            "method differences. Proportional bias means the LoA must be read as "
            "a function of the measurement level."
        ),
        "example": (
            "Comparing a new point-of-care device with a lab assay across a "
            "concentration range; if differences grow with concentration, "
            "regression-based LoA are used."
        ),
        "realworld_apps": (
            "Method comparison studies, device validation, assay concordance."
        ),
    },
}
