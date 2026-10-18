"""Catalog detail pages for the equivalence / FDR domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_tost_paired": {
        "name": "TOST — Paired Equivalence",
        "test_id": "r_tost_paired",
        "objective": "Equivalence / Non-inferiority",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "2",
        "relation": "Dependent",
        "explanation": (
            "Two One-Sided Tests (TOST) for the equivalence of two **paired** "
            "measurements. Rejecting both one-sided nulls shows the mean difference "
            "lies within the equivalence bounds."
        ),
        "formula": "$$ p_{TOST} = \\max(p_{lower}, p_{upper}) $$",
        "decision_rules": (
            "- Conclude equivalence when the 90% CI of the difference lies entirely "
            "within the bounds.\n"
            "- Bounds must be set **a priori** on clinical/biological grounds."
        ),
        "core_assumptions": ("- Paired observations; differences approximately normal (or large n).",),
        "interpretation": "Equivalence is a positive claim: the effect is small enough to be practically negligible.",
        "example": "Showing a new device agrees with a reference within ±0.5 units.",
        "realworld_apps": "Bioequivalence, method agreement, non-inferiority follow-ups.",
    },
    "r_tost_one": {
        "name": "TOST — One-Sample Equivalence",
        "test_id": "r_tost_one",
        "objective": "Equivalence / Non-inferiority",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "explanation": (
            "TOST for a single mean against a reference value, testing whether the "
            "mean is practically equal to the reference within bounds."
        ),
        "formula": "$$ H_0: |\\mu - \\mu_0| \\ge \\Delta \\quad H_1: |\\mu - \\mu_0| < \\Delta $$",
        "decision_rules": ("- Equivalence holds when the 90% CI of (mean − reference) is within the bounds.",),
        "core_assumptions": ("- Independent observations; approximately normal data or large n.",),
        "interpretation": "Report the difference, its 90% CI, and the bounds.",
        "example": "Validating a lab assay against a certified reference value.",
        "realworld_apps": "Calibration, assay validation, tolerance verification.",
    },
    "r_tost_prop": {
        "name": "TOST — Equivalence of Two Proportions",
        "test_id": "r_tost_prop",
        "objective": "Equivalence / Non-inferiority",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Binary/Dichotomous",
        "groups": "2",
        "relation": "Independent",
        "explanation": (
            "TOST on the **difference of two proportions** — shows two groups have "
            "practically equal event rates."
        ),
        "formula": "$$ H_0: |p_1 - p_2| \\ge \\Delta \\quad H_1: |p_1 - p_2| < \\Delta $$",
        "decision_rules": ("- Equivalence holds when the 90% CI of the risk difference is within the bounds.",),
        "core_assumptions": ("- Independent binomial samples; adequate n per group.",),
        "interpretation": "Report the risk difference, its CI, and the equivalence bounds.",
        "example": "Showing two treatments have equivalent response rates.",
        "realworld_apps": "Generic vs originator response rates, two testing sites.",
    },
    "q_values": {
        "name": "Q-Values (FDR)",
        "test_id": "q_values",
        "explanation": (
            "Storey **q-values** — the FDR analogue of p-values — for a column of "
            "p-values. A q-value is the minimum false-discovery rate at which a test "
            "is declared significant. Benjamini–Hochberg adjusted p-values are shown "
            "alongside."
        ),
        "formula": "$$ q_{(i)} = \\min_{j \\ge i} \\frac{\\hat{\\pi}_0\\, m\\, p_{(j)}}{j} $$",
        "decision_rules": (
            "- Declare significance at q < α (e.g. 0.05) for FDR control.\n"
            "- q-values are more powerful than Bonferroni when many tests are truly null."
        ),
        "core_assumptions": ("- Valid, independent (or positively dependent) p-values.",),
        "interpretation": "About α·100% of features called significant at q < α are expected to be false positives.",
        "example": "Screening thousands of genes or many subgroup comparisons.",
        "realworld_apps": "Omics, high-dimensional screening, multiple subgroup analyses.",
    },
}
