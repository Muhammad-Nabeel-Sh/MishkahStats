"""Analysis checklists: the questions to ask before trusting a result (as Prism's).

Each result gets the checklist for its kind of analysis, attached after it runs
(``attach``); the Output page shows it under the result. The questions are the
assumptions and design checks the guardrails cannot decide from the data alone.
"""

from __future__ import annotations

import re

CHECKLISTS: list[tuple[str, str, list[str]]] = [
    (r"t_?test|ttest|welch", "t test", [
        "Are the observations independent (one value per subject per group, no clusters)?",
        "Is the outcome roughly normal in each group, or are the groups large (n ≥ 30)?",
        "For an unpaired test, were the groups sampled independently? For a paired test, is each pair matched?",
        "Is the difference big enough to matter, not just significant? Read the CI and the effect size.",
        "Was the test, one- or two-sided, chosen before seeing the data?"]),
    (r"anova|ancova|r_linear_model", "ANOVA / linear model", [
        "Are the observations independent? Repeated measures need a mixed model or repeated-measures ANOVA.",
        "Are the residuals roughly normal with equal spread across groups (see the residual plots and Levene)?",
        "With unequal group sizes, is the sum-of-squares type the one your field reports (Type III in SPSS)?",
        "Were the comparisons planned? Post-hoc comparisons need an adjustment for multiplicity.",
        "With covariates: is the covariate's slope the same in every group (no group × covariate interaction)?"]),
    (r"regression|r_generalized_linear_model|logistic|poisson|negative_binomial", "regression", [
        "Is the relation linear on the model's scale (check residuals against fitted values and each predictor)?",
        "Are there influential points (Cook's distance, leverage) driving the result?",
        "Are the predictors collinear (VIF above 5–10)?",
        "For logistic or count models: about 10 events per coefficient, and no separation?",
        "Is the model a description or a causal claim? Confounders must be in it for the latter."]),
    (r"survival|cox|kaplan|km_|logrank", "survival analysis", [
        "Is censoring unrelated to prognosis (non-informative)?",
        "Do the hazards look proportional (Schoenfeld test, crossing curves)?",
        "Is there a competing event (e.g. death from another cause) that needs a competing-risks model?",
        "Is time zero the same, meaningful moment for everyone (no immortal-time bias)?",
        "About 10 events per coefficient?"]),
    (r"mixed|glmm|gee|mmrm", "clustered or repeated data", [
        "Does the grouping (subject, school, centre) capture all the dependence in the data?",
        "Are there enough groups to estimate a variance (about five or more)?",
        "Is missing data plausibly missing at random given what is in the model?",
        "Are random slopes needed for predictors that vary within groups?"]),
    (r"correlation|pearson|spearman|kendall", "correlation", [
        "Is each pair of values from a different, independent subject?",
        "Is the relation monotonic (Spearman) or linear (Pearson)? Plot it.",
        "Could a third variable, or a restricted range, explain the correlation?",
        "Are there outliers that create or hide the correlation?"]),
    (r"^mr_", "multiple responses", [
        "Do all the variables of the set belong to one \"choose all that apply\" question?",
        "Is a case without any response a real \"none of these\" answer, or was the question skipped? It is left out of the percentages.",
        "Do you report which percentage you use (of cases or of responses) and its base?"]),
    (r"chi|fisher|contingency|crosstab|mcnemar|cochran", "contingency table", [
        "Is every subject counted once, in one cell?",
        "Are the expected counts large enough (≥ 5) for χ², or is an exact test used?",
        "For paired or matched data, is it McNemar's test rather than χ²?"]),
    (r"mann|wilcoxon|kruskal|friedman|nonparam", "nonparametric test", [
        "Are the observations independent (or correctly paired)?",
        "Do the groups have similar shapes? Otherwise the test compares distributions, not medians.",
        "Is the effect described with a statistic that fits the test (e.g. Hodges–Lehmann shift)?"]),
    (r"curve_fit|nonlinear|dose_response", "curve fitting", [
        "Are the residuals random, without runs above or below the curve?",
        "Is the equation plausible for the system, and are the data spread over the range its parameters describe?",
        "Is each parameter determined (narrow CI, dependency below 0.99)?",
        "Is the scatter about the same at every X, or should the fit be weighted?",
        "Were outliers removed by a stated rule (ROUT) rather than by eye?"]),
    (r"roc|youden|diagnostic", "diagnostic accuracy", [
        "Did every subject get both the test and the reference standard (no verification bias)?",
        "Was the reference standard read without knowing the test result?",
        "Is the sample's spectrum of disease like the one where the test will be used?",
        "Was the cut-off chosen on these data? Then it needs validation on new data."]),
    (r"method_comparison|bland|passing|deming|lins_", "method comparison", [
        "Do the samples span the whole measuring range (CLSI EP09: at least 40)?",
        "Is the bias acceptable at the medical decision levels, compared with the allowable error?",
        "Is the relation linear (Passing–Bablok cusum test)?",
        "Is the scatter constant, or should differences be expressed as percentages or ratios?"]),
    (r"reference_interval", "reference intervals", [
        "Were the reference individuals healthy, and selected the way patients will be?",
        "At least 120 per partition for nonparametric limits?",
        "Should the limits differ by sex or age (partitioning)?",
        "Were pre-analytical conditions (fasting, time of day, sample handling) standardised?"]),
    (r"lab_qc", "quality control", [
        "Are the target mean and SD from the current lot of control material?",
        "Were rejected runs investigated before patient results were released?",
        "Is the sigma metric high enough for the rules used (fewer rules at 6 sigma)?"]),
]


def checklist_for(test_id: str) -> tuple[str, list[str]] | None:
    for pattern, title, questions in CHECKLISTS:
        if re.search(pattern, test_id or "", re.I):
            return title, questions
    return None


def attach(test_id: str, result: dict) -> None:
    if result.get("title") == "Error" or not result.get("blocks") or str(test_id).startswith("prep_"):
        return
    found = checklist_for(test_id)
    if found:
        result["checklist"] = {"title": f"Checklist: {found[0]}", "items": found[1]}
