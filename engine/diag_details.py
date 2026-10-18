"""Catalog detail pages for the diagnostic-accuracy extras domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_partial_auc": {
        "name": "Partial AUC (FPR range)",
        "test_id": "r_partial_auc",
        "objective": "Diagnostic Accuracy",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Continuous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **partial AUC** restricts the area under the ROC curve to a "
            "clinically relevant range of false-positive rates (FPR), rather than "
            "averaging discrimination over the whole curve. When only a low-FPR "
            "region is acceptable in practice (e.g. FPR ≤ 0.2), the partial AUC is "
            "a fairer summary than the full AUC. It is corrected so that 0.5 is the "
            "chance level."
        ),
        "formula": (
            "$$ AUC_{partial} = \\frac{1}{2}\\left(\\text{TPR} + \\text{TNR}\\right) "
            "\\ \\text{restricted to}\\ \\text{FPR} \\in [f_{low}, f_{high}] $$"
        ),
        "decision_rules": (
            "- Report the partial AUC together with the FPR window; a value above 0.5 "
            "means discrimination is better than chance in that range.\n"
            "- Compare with the full AUC: a large gap indicates the marker's value is "
            "concentrated outside the clinically acceptable FPR region.\n"
            "- Choose the FPR window **a priori** from clinical considerations, not "
            "from the observed curve."
        ),
        "core_assumptions": (
            "- A binary outcome and a continuous (or ordinal) marker.\n"
            "- Higher marker values indicate the positive class (the direction is "
            "detected automatically and reported).\n"
            "- Observations are independent; complete pairs only."
        ),
        "interpretation": (
            "The partial AUC quantifies discrimination where it matters clinically. "
            "Its confidence interval uses a stratified bootstrap because the DeLong "
            "variance is not defined for a partial region."
        ),
        "example": "A biomarker is evaluated only over the FPR range 0–0.2 that a screening programme can tolerate.",
        "realworld_apps": "Screening tests, biomarker validation, and machine-learning classifiers judged at fixed operating points.",
    },
    "r_youden_index": {
        "name": "Youden Index (optimal cutpoint)",
        "test_id": "r_youden_index",
        "objective": "Diagnostic Accuracy",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Continuous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "Youden's **J = sensitivity + specificity − 1** is maximised over all "
            "cutpoints of a continuous marker to pick a single optimal threshold. The "
            "chosen cutpoint balances false positives and false negatives and is the "
            "most common data-driven rule for dichotomising a diagnostic test."
        ),
        "formula": (
            "$$ J = \\text{Sensitivity} + \\text{Specificity} - 1, \\qquad "
            "c^{*} = \\arg\\max_{c} J(c) $$"
        ),
        "decision_rules": (
            "- The optimal cutpoint is where :orange[$J$] is maximal; values near 1 "
            "indicate near-perfect separation.\n"
            "- Report sensitivity, specificity, PPV and NPV at that cutpoint.\n"
            "- PPV/NPV depend on prevalence, so they should be interpreted in the "
            "context of the study sample."
        ),
        "core_assumptions": (
            "- A binary outcome and a continuous marker.\n"
            "- Higher marker values indicate the positive class (direction is reported).\n"
            "- The cutpoint is data-derived; validate it on an independent sample to "
            "avoid optimistic bias."
        ),
        "interpretation": (
            "Youden's J weighs sensitivity and specificity equally, which is "
            "appropriate when both errors matter equally. If their costs differ, use a "
            "weighted criterion or fix one operating characteristic instead."
        ),
        "example": "Selecting the troponin threshold that best separates patients with and without myocardial infarction.",
        "realworld_apps": "Clinical decision limits, assay cut-offs, and threshold tuning for risk scores.",
    },
    "nri_idi": {
        "name": "NRI / IDI (reclassification)",
        "test_id": "nri_idi",
        "objective": "Prediction",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Multiple Continuous",
        "groups": "2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Net Reclassification Improvement (NRI)** and the **Integrated "
            "Discrimination Improvement (IDI)** quantify how much a new prediction "
            "model improves on an old one. NRI counts upward movement in predicted "
            "risk for cases and downward movement for non-cases; IDI compares the "
            "change in mean predicted risk between cases and non-cases."
        ),
        "formula": (
            "$$ \\text{NRI} = \\text{NRI}_{events} + \\text{NRI}_{non\\text{-}events}, "
            "\\qquad \\text{IDI} = (\\bar{p}_{new} - \\bar{p}_{old})_{events} - "
            "(\\bar{p}_{new} - \\bar{p}_{old})_{non\\text{-}events} $$"
        ),
        "decision_rules": (
            "- :orange[$\\text{NRI} > 0$] favours the new model; the accompanying "
            "$z$-test assesses whether the improvement is significant.\n"
            "- :orange[$\\text{IDI} > 0$] means the new model separates cases from "
            "non-cases better on average.\n"
            "- Relative IDI = IDI ÷ (mean old risk in cases − mean old risk in "
            "non-cases) expresses the gain as a proportion."
        ),
        "core_assumptions": (
            "- Two predicted risks on the **same** subjects (paired, dependent).\n"
            "- A binary outcome and predicted probabilities on the 0–1 scale.\n"
            "- This is the *category-free* (continuous) NRI: any movement counts, so "
            "the movement threshold is 0 and no risk categories are needed."
        ),
        "interpretation": (
            "NRI is intuitive but sensitive to the choice of risk categories; the "
            "category-free version used here avoids that. IDI is threshold-free and "
            "reflects the average gain in separation."
        ),
        "example": "Showing that adding a biomarker to a risk score improves reclassification of cardiovascular events.",
        "realworld_apps": "Adding predictors to clinical risk models, comparing machine-learning vs. regression scores.",
    },
    "fagan": {
        "name": "Fagan Nomogram (post-test probability)",
        "test_id": "fagan",
        "objective": "Diagnostic Accuracy",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Fagan's nomogram** converts a pre-test probability and a test's "
            "likelihood ratio into a post-test probability using Bayes' theorem in "
            "odds form. It shows how much a positive or negative test result should "
            "shift clinical belief."
        ),
        "formula": (
            "$$ \\text{post-test odds} = \\text{pre-test odds} \\times \\text{LR}, "
            "\\qquad \\text{odds} = \\frac{p}{1 - p} $$"
        ),
        "decision_rules": (
            "- A test is useful when it moves the probability across a decision "
            "threshold.\n"
            "- :orange[$\\text{LR}^+ > 10$] or :orange[$\\text{LR}^- < 0.1$] produces "
            "large shifts; values near 1 barely change the probability.\n"
            "- The pre-test probability should come from prevalence or a validated "
            "prediction model, not from the test itself."
        ),
        "core_assumptions": (
            "- The likelihood ratio applies to this patient/population.\n"
            "- Pre-test probability is estimated independently of the test result.\n"
            "- LR+ and LR− are stable across the range of pre-test probabilities "
            "(no strong spectrum effect)."
        ),
        "interpretation": (
            "Post-test probability is the updated belief after seeing the result. "
            "Reporting the odds form makes the multiplicative effect of the LR explicit."
        ),
        "example": "A D-dimer result (LR− ≈ 0.1) lowers a 20% pre-test probability of thrombosis to about 2%.",
        "realworld_apps": "Bedside diagnostic reasoning, screening triage, and teaching evidence-based medicine.",
    },
}
