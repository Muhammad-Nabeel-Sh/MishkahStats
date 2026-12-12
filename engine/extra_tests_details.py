"""Catalog pages for ``extra_tests_methods`` (ADDITIONS_BACKLOG §1)."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "shapiro_francia": {
        "name": "Shapiro–Francia Test (Normality)",
        "test_id": "shapiro_francia",
        "objective": "Assumptions & Diagnostics",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Any",
        "explanation": (
            "A simplification of the Shapiro–Wilk test: $W'$ is the squared correlation between "
            "the ordered sample and the expected normal scores. It behaves much like Shapiro–Wilk "
            "and is often preferred for **leptokurtic** (heavy-tailed) samples. $H_0$: the data are "
            "normally distributed."
        ),
        "formula": (
            "$$ W' = \\operatorname{cor}\\left(x_{(i)}, m_i\\right)^2, \\quad "
            "m_i = \\Phi^{-1}\\left(\\frac{i - 3/8}{n + 1/4}\\right) $$\n\n"
            "The p-value uses Royston's (1993) normal approximation of $\\ln(1 - W')$."
        ),
        "decision_rules": (
            "- Reject $H_0$ when :orange[$p < \\alpha$].\n"
            "- $W'$ near 1 means the Q-Q plot is close to a straight line."
        ),
        "core_assumptions": "Independent observations; $5 \\le n \\le 5000$.",
        "interpretation": (
            "Read it with the Q-Q plot: with large samples a small, harmless departure can still be "
            "significant."
        ),
        "example": "A pharmacologist checks whether log-transformed plasma concentrations are normal before a t-test.",
        "realworld_apps": "Normality screening in laboratory, clinical and industrial data.",
    },
    "cramer_von_mises": {
        "name": "Cramér–von Mises Test (Normality)",
        "test_id": "cramer_von_mises",
        "objective": "Assumptions & Diagnostics",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Any",
        "explanation": (
            "An EDF test: it sums the squared distance between the empirical CDF and the fitted "
            "normal CDF over the whole range. It weights the centre and the tails evenly (the "
            "Anderson–Darling test weights the tails more). $H_0$: the data are normally distributed."
        ),
        "formula": (
            "$$ W^2 = \\frac{1}{12n} + \\sum_{i=1}^{n}\\left(\\Phi(z_{(i)}) - \\frac{2i-1}{2n}\\right)^2 $$\n\n"
            "with $z_{(i)}$ the ordered values standardised by the sample mean and SD. The p-value "
            "comes from Stephens' approximation for $(1 + 0.5/n)W^2$."
        ),
        "decision_rules": "- Reject $H_0$ when :orange[$p < \\alpha$].",
        "core_assumptions": "Independent observations; at least 8 values; mean and SD estimated from the sample.",
        "interpretation": "A large $W^2$ means the sample CDF strays from the normal CDF somewhere in its range.",
        "example": "An engineer checks fill weights for normality before computing capability indices.",
        "realworld_apps": "Goodness-of-fit checks in quality control and simulation studies.",
    },
    "kendalls_w": {
        "name": "Kendall's W (Coefficient of Concordance)",
        "test_id": "kendalls_w",
        "objective": "Agreement / Reliability",
        "dependent_var": "Ordinal",
        "independent_var": "None",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "Measures how far several raters agree in the way they **rank** the same subjects. "
            "Put one subject per row and one rater per column. $W = 0$ means no agreement and "
            "$W = 1$ identical rankings. Pairwise Spearman correlations show which raters agree."
        ),
        "formula": (
            "$$ W = \\frac{12S}{m^2(n^3 - n) - m\\sum (t^3 - t)}, \\quad S = \\sum_i (R_i - \\bar R)^2 $$\n\n"
            "with $m$ raters, $n$ subjects, $R_i$ the rank sum of subject $i$ and $t$ the sizes of tied "
            "groups. $\\chi^2 = m(n-1)W$ with $n - 1$ df."
        ),
        "decision_rules": (
            "- Reject $H_0$ (no agreement) when :orange[$p < \\alpha$].\n"
            "- Rough guide: W < 0.3 weak, 0.3–0.7 moderate, > 0.7 strong agreement."
        ),
        "core_assumptions": "Each rater ranks (or scores) every subject; subjects are independent.",
        "interpretation": (
            "The mean pairwise Spearman correlation equals $(mW - 1)/(m - 1)$, so W summarises the "
            "pairwise table in one number."
        ),
        "example": "Five judges rank ten wines; W tells whether the judges broadly agree on the order.",
        "realworld_apps": "Judging panels, Delphi studies and ranking of priorities by experts.",
    },
    "conger_kappa": {
        "name": "Conger's Kappa (Multiple Raters)",
        "test_id": "conger_kappa",
        "objective": "Agreement / Reliability",
        "dependent_var": "Categorical",
        "independent_var": "None",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "Extends Cohen's kappa to three or more raters. Unlike Fleiss' kappa, chance agreement "
            "uses each rater's **own** category proportions, so it suits a fixed panel of raters "
            "who each rated every subject. With two raters it equals Cohen's kappa."
        ),
        "formula": (
            "$$ \\kappa_C = \\frac{P_a - P_e}{1 - P_e}, \\quad "
            "P_e = \\sum_k\\left(\\bar p_k^2 - \\frac{s_k^2}{r}\\right) $$\n\n"
            "with $\\bar p_k$ the mean and $s_k^2$ the variance across raters of the proportion given category $k$."
        ),
        "decision_rules": (
            "- κ < 0.20 slight, 0.21–0.40 fair, 0.41–0.60 moderate, 0.61–0.80 substantial, > 0.80 almost perfect.\n"
            "- Check the confidence interval for precision."
        ),
        "core_assumptions": "Nominal categories; every rater rates every subject; independent subjects.",
        "interpretation": "Agreement beyond what the raters' own category frequencies would give by chance.",
        "example": "Four radiologists classify 60 scans as normal, benign or malignant.",
        "realworld_apps": "Diagnostic classification, content coding and audit scoring by a fixed panel.",
    },
    "g_test_independence": {
        "name": "G-Test of Independence",
        "test_id": "g_test_independence",
        "objective": "Association",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "2 or more",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The likelihood-ratio counterpart of the chi-square test of independence for an r × c "
            "table. G is additive across nested tables, which makes it convenient in log-linear "
            "analysis. $H_0$: the two variables are independent."
        ),
        "formula": (
            "$$ G = 2\\sum_{i,j} O_{ij}\\ln\\frac{O_{ij}}{E_{ij}}, \\quad E_{ij} = \\frac{R_i C_j}{n} $$\n\n"
            "approximately $\\chi^2$ with $(r-1)(c-1)$ df. Williams' correction divides G by "
            "$q = 1 + \\frac{(n\\sum 1/R_i - 1)(n\\sum 1/C_j - 1)}{6n(r-1)(c-1)}$."
        ),
        "decision_rules": (
            "- Reject $H_0$ when :orange[$p < \\alpha$].\n"
            "- With expected counts below 5, prefer Fisher's exact test."
        ),
        "core_assumptions": "Independent observations; large enough expected counts.",
        "interpretation": "A significant G means the distribution of one variable depends on the other.",
        "example": "An ecologist tests whether plant species is associated with soil type.",
        "realworld_apps": "Ecology, genetics and survey cross-tabulations.",
    },
}

DETAILS.update({
    "roc_cutpoints": {
        "name": "Optimal ROC Cut-off (Youden, Liu, Closest-to-(0,1), Cost)",
        "test_id": "roc_cutpoints",
        "objective": "Prediction / Classification",
        "dependent_var": "Binary",
        "independent_var": "Continuous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Any",
        "explanation": (
            "Chooses the score threshold that best separates two outcome groups by four common criteria and "
            "gives each a bootstrap confidence interval. Youden's J weights sensitivity and specificity "
            "equally; Liu's index maximises their product; the closest-to-(0, 1) point minimises the distance "
            "to perfect classification; the cost-based point uses the prevalence and the relative cost of "
            "false positives and false negatives."
        ),
        "formula": (
            "$$ J = Se + Sp - 1, \\quad L = Se \\times Sp, \\quad d = \\sqrt{(1-Se)^2 + (1-Sp)^2} $$\n\n"
            "$$ \\max_c\\ Se - m(1 - Sp), \\quad m = \\frac{1-\\pi}{\\pi}\\cdot\\frac{C_{FP}}{C_{FN}} $$"
        ),
        "decision_rules": (
            "- Use the cost-based cut-off when the harms of the two errors are known.\n"
            "- Wide bootstrap intervals mean the optimal cut-off is poorly determined by these data."
        ),
        "core_assumptions": "A higher score indicates the positive outcome; independent subjects.",
        "interpretation": "Optimal cut-offs chosen on the same data are optimistic; validate them on new data.",
        "example": "Choosing a troponin threshold to rule in myocardial infarction.",
        "realworld_apps": "Diagnostic test thresholds, screening programmes and risk-score categories.",
    },
    "r_competing_risks": {
        "name": "Competing Risks: Cumulative Incidence and Gray's Test",
        "test_id": "r_competing_risks",
        "objective": "Survival / Time-to-event",
        "dependent_var": "Time-to-event",
        "independent_var": "Categorical",
        "groups": "1 or more",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "When a subject can experience one of several events and the first one stops follow-up (for example "
            "death from cancer versus death from other causes), 1 − Kaplan-Meier overstates the risk of each "
            "event. The Aalen-Johansen cumulative incidence function estimates the probability of each event "
            "type over time, and Gray's test compares it between groups."
        ),
        "formula": (
            "$$ \\hat F_k(t) = \\sum_{t_j \\le t} \\hat S(t_{j-1})\\,\\frac{d_{kj}}{n_j} $$\n\n"
            "with $\\hat S$ the overall event-free survival, $d_{kj}$ events of type $k$ and $n_j$ at risk at $t_j$."
        ),
        "decision_rules": "- Gray's test p < α: the cumulative incidence of that event type differs between groups.",
        "core_assumptions": (
            "- Code the event as 0 = censored and 1, 2, … for each event type.\n"
            "- Censoring is independent of the event process."
        ),
        "interpretation": "The cumulative incidences of all event types add up to at most 1 at any time.",
        "example": "Relapse versus death in remission after a transplant, compared between two conditioning regimens.",
        "realworld_apps": "Oncology, transplantation, cardiovascular and geriatric outcome studies.",
    },
    "r_case_crossover": {
        "name": "Case-Crossover Analysis (Conditional Logistic)",
        "test_id": "r_case_crossover",
        "objective": "Association",
        "dependent_var": "Binary",
        "independent_var": "Continuous or categorical",
        "groups": "Matched sets",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "In a case-crossover design each person who had the event contributes a case period (just before "
            "the event) and one or more control periods. Conditional logistic regression compares exposure in "
            "the case period with the same person's control periods, so characteristics that do not change over "
            "time cancel out. With a time-stratified design this equals conditional Poisson regression."
        ),
        "formula": (
            "$$ L(\\beta) = \\prod_i \\frac{\\exp(x_{i,\\text{case}}\\beta)}{\\sum_{j} \\exp(x_{ij}\\beta)} $$"
        ),
        "decision_rules": "- OR > 1 with a CI excluding 1: the exposure raises the short-term risk of the event.",
        "core_assumptions": (
            "- One row per period, a person/stratum ID and a 0/1 case-period indicator.\n"
            "- The exposure varies over time; control periods are chosen so trends do not bias the comparison."
        ),
        "interpretation": "Estimates the acute effect of a transient exposure.",
        "example": "Does heavy air pollution on the previous day raise the odds of a hospital admission for asthma?",
        "realworld_apps": "Environmental epidemiology, pharmacoepidemiology and injury research.",
    },
})
