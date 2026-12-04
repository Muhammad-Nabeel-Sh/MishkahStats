"""Catalog detail page for the Survival Models dialog."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_survival_model": {
        "name": "Survival Models (Cox Regression, Kaplan–Meier)",
        "test_id": "r_survival_model",
        "objective": "Time to event",
        "dependent_var": "Time and event status",
        "independent_var": "Categorical and/or continuous",
        "groups": "Any",
        "relation": "N/A",
        "distribution": "None for the baseline hazard (semi-parametric)",
        "explanation": (
            "Models the **time until an event** when some people have not had it by the end of "
            "follow-up (censoring). Cox regression estimates how predictors multiply the hazard, "
            "the instantaneous event rate, without assuming a shape for how that rate changes over "
            "time. Choose any factors, covariates and interactions, stratify, use cluster-robust "
            "SEs, and see Kaplan–Meier curves, median survival and log-rank tests in the same output."
        ),
        "formula": (
            "$$ h(t \\mid x) = h_0(t)\\, \\exp(x^\\top \\beta), \\qquad HR = e^{\\beta} $$"
        ),
        "decision_rules": (
            "- A hazard ratio of 1.5 means a 50% higher event rate at any time, holding the other terms fixed. "
            "It is not a ratio of probabilities or of survival times.\n"
            "- Check the **proportional hazards** table and curves. If a hazard ratio changes over time, a single "
            "number can mislead: stratify on that variable or report time-specific effects.\n"
            "- Keep at least about 10 events per coefficient.\n"
            "- Kaplan–Meier curves are unadjusted. To show groups after adjusting for the other terms, ask for "
            "**adjusted survival curves** by that factor: every subject's predicted curve with the factor set to "
            "each level, averaged over the sample (direct standardisation). These compare the levels in the same "
            "population, unlike curves drawn at the mean covariates, which describe no real subject.\n"
            "- For **delayed entry** (people who join the study after time zero) or a covariate that "
            "**changes during follow-up**, give each row an entry and an exit time: one row per interval in which "
            "the covariates are constant, with the status marking an event at the end of that interval. Add the "
            "subject id so the curves count subjects and overlapping intervals are caught; with recurrent events, "
            "also use it as the cluster for robust SEs.\n"
            "- Say how ties were handled, because packages differ: Efron here and in R, Breslow in SPSS."
        ),
        "core_assumptions": (
            "- Proportional hazards: the hazard ratio is constant over time.\n"
            "- Censoring unrelated to the event risk, given the predictors. Competing events, "
            "such as death from another cause, need a competing-risks analysis.\n"
            "- Independent observations, or a cluster variable for robust SEs.\n"
            "- Linear effect of covariates on the log hazard."
        ),
        "interpretation": (
            "*Tests of Model Effects* say which terms matter. *Hazard Ratios* give the size and direction: "
            "above 1 means higher risk. *Concordance* is the chance the model orders two people's "
            "event times correctly: 0.5 is no better than chance. *Kaplan–Meier* curves "
            "are unadjusted, so they can differ from the adjusted hazard ratios."
        ),
        "example": (
            "Does a new therapy delay relapse, adjusting for age? Time: months to relapse or last visit; "
            "status: relapsed or not; factor: therapy; covariate: age; stratify by centre."
        ),
        "realworld_apps": (
            "Clinical trials and cohort studies, time to relapse or death, device and "
            "component failure, customer churn, and time to employment."
        ),
    },
}
