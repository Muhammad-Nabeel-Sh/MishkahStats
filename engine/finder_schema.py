"""Authored finder configuration: which inputs each research objective needs,
what values they accept, and how to disambiguate among the matched tests.

This module is the single source of truth for the test-finder wizard.  The
frontend renders only ``fields`` for the selected objective, and the backend
intersects each refinement's ``options`` with the rule-matched test set.

Design rules
------------
* ``fields``       ordered criteria asked for this objective (subset of the
                   global CRITERIA_FIELDS).  ``objective`` is always implicit.
* ``fixed``        criteria pinned by the objective (shown read-only, not asked).
* ``refinements``  disambiguation questions.  ``when`` is a mapping of
                   field -> allowed value(s); the first refinement whose guard
                   is satisfied (and that still has matches) is returned.
                   ``options`` maps a human label to canonical test tokens
                   (legacy definition names or registry test ids).
"""

from __future__ import annotations

CRITERIA_FIELDS = [
    "objective", "dependent_var", "independent_var",
    "groups", "relation", "distribution",
]

DV_OPTIONS = [
    "Binary/Dichotomous", "Categorical", "Ordinal", "Discrete",
    "Continuous", "Multiple Continuous", "Time-to-event",
]
IV_OPTIONS = [
    "None", "Binary/Dichotomous", "Categorical", "Ordinal", "Discrete",
    "Continuous", "Multiple Continuous",
]
GROUP_OPTIONS = ["1", "2", "More than 2"]
RELATION_OPTIONS = ["Independent", "Dependent"]
DIST_OPTIONS = ["Normal", "Non-normal", "Unsure"]

FIELD_OPTIONS = {
    "dependent_var": DV_OPTIONS,
    "independent_var": IV_OPTIONS,
    "groups": GROUP_OPTIONS,
    "relation": RELATION_OPTIONS,
    "distribution": DIST_OPTIONS,
}

# User-facing labels live with the field definitions so the frontend does not
# carry a second copy of the wizard vocabulary.
FIELD_LABELS = {
    "dependent_var": "Dependent variable (outcome / Y)",
    "independent_var": "Independent variable (predictor / X)",
    "groups": "Number of groups / raters",
    "relation": "Relationship type",
    "distribution": "Distribution",
}

# Backwards-compatible private alias for older imports.
_FIELD_OPTIONS = FIELD_OPTIONS


def _entry(fields, refinements, fixed=None, hints=None):
    fixed = dict(fixed or {})
    option_fields = list(fields)
    for field in fixed:
        if field not in option_fields:
            option_fields.append(field)
    return {
        "fields": list(fields),
        "fixed": fixed,
        "options": {f: FIELD_OPTIONS[f] for f in option_fields},
        "refinements": refinements,
        "hints": list(hints or []),
    }


# ─────────────────────────────── Comparison ────────────────────────────────
_COMPARISON = [
    {
        "when": {"groups": "1", "independent_var": "None",
                 "dependent_var": "Continuous", "distribution": "Normal"},
        "question": "Do you know the population standard deviation (σ)?",
        "options": {
            "Yes, σ is known — One-Sample Z-test": ["One-sample z-test"],
            "No, σ is unknown — One-Sample t-test": ["One-sample t-test"],
        },
    },
    {
        "when": {"groups": "1", "independent_var": "None",
                 "dependent_var": ["Ordinal", "Continuous"],
                 "distribution": "Non-normal"},
        "question": "What is the shape of your distribution?",
        "options": {
            "Symmetrical — One-Sample Wilcoxon Signed-Rank Test":
                ["One-sample Wilcoxon Signed-Rank Test"],
            "Heavily skewed — Sign Test": ["Sign Test (One-sample)"],
        },
    },
    {
        "when": {"groups": "1", "independent_var": "None",
                 "dependent_var": "Binary/Dichotomous"},
        "question": "What is your sample size?",
        "options": {
            "Large (np ≥ 5) — One-Sample Proportion Z-test":
                ["One-sample Proportion Test (Binomial Test)"],
            "Small (np < 5) — Exact Binomial Test": ["Binomial Test"],
        },
    },
    {
        "when": {"groups": "1", "independent_var": "None",
                 "dependent_var": "Categorical"},
        "question": "What hypothesis are you testing?",
        "options": {
            "Proportions match expected (large sample) — Chi-Square GOF":
                ["Chi-Square Goodness-of-Fit Test"],
            "Proportions match expected (small sample) — Exact Multinomial":
                ["Multinomial Test"],
            "Data follows a Poisson distribution — Poisson GOF":
                ["Poisson Goodness-of-Fit Test"],
        },
    },
    {
        "when": {"groups": "2", "relation": "Independent",
                 "dependent_var": "Continuous", "distribution": "Normal"},
        "question": "What is your analysis goal?",
        "options": {
            "Compare means, equal variances — Student's t-test":
                ["Student's t-test (Independent)"],
            "Compare means, unequal variances — Welch's t-test":
                ["Welch's t-test (Independent, Unequal Variances)"],
            "Compare means with severe outliers — Yuen's Trimmed t-test":
                ["Yuen's Trimmed t-test"],
            "Compare variances — F-Test for Two Variances":
                ["F-Test for Two Variances"],
        },
    },
    {
        "when": {"groups": "2", "relation": "Independent",
                 "dependent_var": ["Ordinal", "Continuous"],
                 "distribution": "Non-normal"},
        "question": "Do the groups have equal spread (variance)?",
        "options": {
            "Equal group spreads — Mann-Whitney U Test": ["Mann-Whitney U Test"],
            "Unequal group spreads — Brunner-Munzel Test": ["Brunner-Munzel Test"],
        },
    },
    {
        "when": {"groups": "2", "relation": "Independent",
                 "dependent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "What is your analysis goal and sample size?",
        "options": {
            "Test association (large sample) — Chi-Square Test": ["Chi-Square Test"],
            "Compare two proportions (large sample) — Two-Proportion Z":
                ["Two-sample Proportion Test"],
            "Small sample (expected cells < 5) — Fisher's Exact Test":
                ["Fisher's Exact Test"],
        },
    },
    {
        "when": {"groups": "2", "relation": "Dependent",
                 "dependent_var": "Continuous", "distribution": "Normal"},
        "question": "Which paired design applies?",
        "options": {
            "Continuous paired outcome — Paired t-test": ["Paired t-test"],
        },
    },
    {
        "when": {"groups": "2", "relation": "Dependent",
                 "dependent_var": ["Ordinal", "Continuous"],
                 "distribution": "Non-normal"},
        "question": "What is the shape of the paired differences?",
        "options": {
            "Symmetrical differences — Wilcoxon Signed-Rank Test":
                ["Wilcoxon Signed-Rank Test"],
            "Heavily skewed differences — Sign Test (Paired)": ["Sign Test (Paired)"],
        },
    },
    {
        "when": {"groups": ["2", "More than 2"], "relation": "Dependent",
                 "dependent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "How many repeated measurements?",
        "options": {
            "Two related measurements — McNemar's Test": ["McNemar's Test"],
            "Three or more, binary outcome — Cochran's Q Test": ["Cochran's Q Test"],
            "Two measurements, multi-category — Stuart-Maxwell Test":
                ["Stuart-Maxwell Test"],
        },
    },
    {
        "when": {"groups": "More than 2", "relation": "Independent",
                 "dependent_var": "Continuous", "distribution": "Normal"},
        "question": "Which design applies?",
        "options": {
            "One categorical independent variable — One-way ANOVA": ["One-way ANOVA"],
            "Two categorical independent variables — Two-way ANOVA": ["Two-way ANOVA"],
            "One categorical IV with continuous covariate(s) — ANCOVA": ["ANCOVA"],
            "Which groups differ, after a significant ANOVA — Post-hoc Tests": ["posthoc"],
        },
    },
    {
        "when": {"groups": "More than 2", "relation": "Independent",
                 "dependent_var": ["Ordinal", "Continuous"],
                 "distribution": "Non-normal"},
        "question": "What best describes your data?",
        "options": {
            "Equal group shapes — Kruskal-Wallis Test": ["Kruskal-Wallis Test"],
            "Unequal shapes / outliers — Mood's Median Test": ["Mood's Median Test"],
            "Which groups differ, after Kruskal-Wallis — Post-hoc Tests (Dunn, Conover)": ["posthoc"],
        },
    },
    {
        "when": {"groups": "More than 2", "relation": "Dependent",
                 "dependent_var": ["Ordinal", "Continuous"],
                 "distribution": "Non-normal"},
        "question": "Is there an ordered hypothesis across conditions?",
        "options": {
            "Unordered repeated measures — Friedman Test": ["Friedman Test"],
            "Ordered (dose-response) hypothesis — Page Test": ["Page Test"],
            "Which conditions differ, after Friedman — Post-hoc Tests (Nemenyi, Conover)":
                ["posthoc_repeated"],
        },
    },
    {
        "when": {"groups": ["2", "More than 2"], "relation": "Independent",
                 "dependent_var": "Multiple Continuous", "distribution": "Normal"},
        "question": "Which multivariate test applies?",
        "options": {
            "Several outcomes, one grouping factor — MANOVA": ["MANOVA"],
            "Two groups, two+ outcomes — Hotelling's T²": ["Hotelling's T-Squared"],
        },
    },
]

# ─────────────────────────── Association / Correlation ─────────────────────
_CORRELATION = [
    {
        "when": {"dependent_var": ["Ordinal", "Continuous"],
                 "independent_var": ["Ordinal", "Continuous"],
                 "distribution": "Non-normal"},
        "question": "Are there many tied ranks?",
        "options": {
            "Few ties — Spearman Rank Correlation": ["Spearman Rank Correlation"],
            "Many ties — Kendall's Tau-b": ["Kendall's Tau-b"],
        },
    },
    {
        "when": {"dependent_var": ["Binary/Dichotomous", "Categorical"],
                 "independent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "How is the association structured?",
        "options": {
            "Uncontrolled association — Chi-Square Test of Independence":
                ["Chi-Square Test of Independence"],
            "Stratified / controlling a third variable — CMH Test":
                ["Cochran-Mantel-Haenszel Test"],
        },
    },
]

# ─────────────────────────────── Prediction ────────────────────────────────
_PREDICTION = [
    {
        "when": {"dependent_var": "Discrete"},
        "question": "How does the variance compare to the mean?",
        "options": {
            "Mean ≈ Variance — Poisson Regression": ["Poisson Regression"],
            "Variance > Mean (overdispersion) — Negative Binomial":
                ["Negative Binomial Regression"],
        },
    },
    {
        "when": {"dependent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "How many outcome categories?",
        "options": {
            "2 outcome categories — Binary Logistic Regression": ["Logistic Regression"],
            "3+ outcome categories — Multinomial Logistic Regression":
                ["Multinomial Logistic Regression"],
        },
    },
    {
        "when": {"dependent_var": "Ordinal"},
        "question": "Which ordinal model applies?",
        "options": {
            "Ordered categories — Ordinal Logistic Regression":
                ["Ordinal Logistic Regression"],
        },
    },
    {
        "when": {"dependent_var": "Continuous",
                 "independent_var": ["Continuous", "Multiple Continuous"]},
        "question": "How many predictors / what functional form?",
        "options": {
            "One predictor — Simple Linear Regression": ["Simple Linear Regression"],
            "Several predictors — Multiple Linear Regression":
                ["Multiple Linear Regression"],
            "Curved relationship — Polynomial Regression": ["Polynomial Regression"],
            "Prediction bounds for a new case — Prediction Interval":
                ["Prediction Interval"],
            "Nonlinear equation (dose-response, decay, kinetics) — Curve Fitting":
                ["curve_fit_pro"],
        },
    },
]

# ─────────────────────────── Diagnostic Accuracy ───────────────────────────
_DIAGNOSTIC = [
    {
        "when": {"independent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "What do you want to report?",
        "options": {
            "Sensitivity / Specificity / PPV / NPV":
                ["Sensitivity & Specificity Analysis"],
            "Likelihood ratios (LR+ / LR-)": ["Likelihood Ratio Analysis"],
        },
    },
]

# ─────────────────────────────── Survival ──────────────────────────────────
_SURVIVAL = [
    {
        "when": {"independent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "Do you need to adjust for covariates?",
        "options": {
            "No — estimate survival curves (Kaplan-Meier)":
                ["Kaplan-Meier Survival Analysis"],
            "No — test for group difference (Log-Rank)": ["Log-Rank Test"],
            "Yes — adjust for covariates (Cox Regression)":
                ["Cox Proportional Hazards Regression"],
            "Yes — fully parametric baseline — Parametric Survival":
                ["Parametric Survival Model"],
        },
    },
    {
        "when": {"independent_var": ["Continuous", "Multiple Continuous"]},
        "question": "Which survival model applies?",
        "options": {
            "Semi-parametric — Cox Proportional Hazards Regression":
                ["Cox Proportional Hazards Regression"],
            "Fully parametric baseline — Parametric Survival Model":
                ["Parametric Survival Model"],
        },
    },
]

# ─────────────────────────── Structure Discovery ───────────────────────────
_STRUCTURE = [
    {
        "when": {"dependent_var": "Binary/Dichotomous"},
        "question": "What is your goal?",
        "options": {
            "IRT (difficulty / discrimination)": ["r_irt"],
            "DIF (item functioning across groups)": ["r_dif"],
        },
    },
    {
        "when": {"dependent_var": "Multiple Continuous"},
        "question": "What is your goal?",
        "options": {
            "Exploratory factor analysis": ["r_efa", "Factor Analysis"],
            "Confirmatory factor analysis": ["r_cfa"],
            "Structural equation model (mediation / latent paths)": ["r_sem"],
            "Latent growth curve": ["r_growth"],
            "Principal component analysis": ["PCA"],
            "Cluster analysis": ["Cluster Analysis", "Hierarchical Clustering"],
        },
    },
    {
        "when": {"dependent_var": "Categorical"},
        "question": "Which structure method applies?",
        "options": {
            "Group observations by known classes — Discriminant Analysis":
                ["Linear Discriminant Analysis"],
        },
    },
]

# ───────────────────────── Agreement / Reliability ─────────────────────────
_AGREEMENT = [
    {
        "when": {"dependent_var": "Continuous"},
        "question": "Which agreement / reliability design applies?",
        "options": {
            "Two methods, same subjects — Bland-Altman Analysis":
                ["Bland-Altman Analysis"],
            "Two+ raters/methods, continuous — ICC":
                ["Intraclass Correlation Coefficient (ICC)"],
            "Method comparison, robust regression — Passing-Bablok":
                ["passing_bablok"],
            "Method comparison, errors-in-variables — Deming regression":
                ["deming_regression"],
            "Method comparison, concordance — Lin's CCC":
                ["lins_concordance"],
            "Same instrument, two occasions — Intra-Rater Reliability":
                ["Intra-Rater Reliability (Test-Retest)"],
            "Measurement error (SEM / MDC)": ["SEM & MDC (Measurement Error)"],
            "Scale reliability (McDonald's ω / Cronbach's α)": ["r_reliability"],
            "Item analysis (item-total, α-if-deleted)": ["r_item_analysis"],
            "Method comparison report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)":
                ["method_comparison"],
        },
    },
    {
        "when": {"dependent_var": ["Categorical", "Binary/Dichotomous", "Ordinal"]},
        "question": "How many raters and what measurement level?",
        "options": {
            "2 raters, nominal categories — Cohen's Kappa":
                ["Cohen's Kappa (Agreement Analysis)"],
            "2 raters, ordinal categories — Weighted Kappa": ["Weighted Kappa"],
            "3+ raters, nominal categories — Fleiss' Kappa": ["Fleiss' Kappa"],
            "2 raters, prevalence-adjusted — Gwet's AC1": ["Gwet's AC1"],
            "3+ raters, any level, missing allowed — Krippendorff's Alpha":
                ["Krippendorff's Alpha"],
        },
    },
]

# ─────────────────────────── Trend / Time Series ───────────────────────────
_TREND = [
    {
        "when": {"dependent_var": ["Continuous", "Binary/Dichotomous"]},
        "question": "What is the nature of your data?",
        "options": {
            "Test for randomness — Runs Test": ["Runs Test for Randomness"],
            "Detect monotonic trend — Mann-Kendall": ["Mann-Kendall Trend Test"],
            "Hidden periodic cycle — Spectral Analysis (periodogram)": ["spectral_analysis"],
            "Two series: does one lead the other? — Cross-Correlation & Granger": ["cross_correlation"],
        },
    },
]

# ─────────────────────── Equivalence / Non-inferiority ─────────────────────
_EQUIVALENCE = [
    {
        "when": {"groups": "2", "relation": "Independent"},
        "question": "Which design applies?",
        "options": {
            "Show equivalence within bounds — TOST":
                ["Equivalence Test (TOST) - Two Independent Samples"],
            "Show non-inferiority against a margin — Non-Inferiority Test":
                ["Non-Inferiority Test"],
        },
    },
]

# ───────────────────────────── Causal Inference ────────────────────────────
_CAUSAL = [
    {
        "when": {"independent_var": ["Continuous", "Multiple Continuous"]},
        "question": "Which causal-inference method for a continuous exposure?",
        "options": {
            "Causal mediation (natural indirect effect)": ["r_mediation"],
            "Mediation / moderation with OLS paths — PROCESS models 1, 4, 6, 7, 14": ["process"],
            "DAG — minimal sufficient adjustment set": ["r_dag"],
        },
    },
    {
        "when": {"independent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "Which causal-inference method?",
        "options": {
            "Propensity-score matching (ATT)": ["r_ps_match"],
            "Propensity-score weighting / overlap weights": ["r_ps_weight"],
            "Doubly-robust AIPW": ["r_aipw"],
            "Difference-in-differences (pre/post design)": ["r_did"],
            "DAG — minimal sufficient adjustment set": ["r_dag"],
        },
    },
]

# ───────────────────────── Multilevel / Longitudinal ───────────────────────
_MULTILEVEL = [
    {
        "when": {"relation": "Dependent", "groups": ["2", "More than 2"]},
        "question": "Which multilevel / longitudinal model fits your design?",
        "options": {
            "Repeated-measures MMRM (continuous outcome)": ["r_mmrm"],
            "Linear mixed model (continuous outcome)": ["r_linear_mixed"],
            "Generalized linear mixed model (binary outcome)": ["r_glmm"],
            "Generalized linear mixed model (count/rate outcome)": ["r_glmm"],
            "Ordinal mixed model (cumulative link)": ["r_ordinal_mixed"],
            "GEE — population-average effects": ["r_gee"],
            "Mixed-model diagnostics": ["r_mixed_diagnostics"],
            "Cluster influence diagnostics": ["r_mixed_influence"],
        },
    },
    {
        "when": {"dependent_var": "Ordinal"},
        "question": "Which multilevel model applies?",
        "options": {
            "Ordinal mixed model (cumulative link)": ["r_ordinal_mixed"],
            "GEE — population-average effects": ["r_gee"],
        },
    },
    {
        "when": {"dependent_var": ["Binary/Dichotomous", "Discrete"]},
        "question": "Which multilevel model applies?",
        "options": {
            "Generalized linear mixed model": ["r_glmm"],
            "GEE — population-average effects": ["r_gee"],
        },
    },
    {
        "when": {"independent_var": "Categorical"},
        "question": "What is your multilevel goal?",
        "options": {
            "Linear mixed model (continuous outcome)": ["r_linear_mixed"],
            "Estimated marginal means / pairwise contrasts": ["r_emmeans_compare"],
            "GEE — population-average effects": ["r_gee"],
            "Mixed-model diagnostics": ["r_mixed_diagnostics"],
        },
    },
    {
        "when": {"independent_var": ["Continuous", "Multiple Continuous"]},
        "question": "What is your multilevel goal?",
        "options": {
            "Linear mixed model (continuous outcome)": ["r_linear_mixed"],
            "Simple slopes (interaction follow-up)": ["r_mixed_slopes"],
            "GEE — population-average effects": ["r_gee"],
            "Mixed-model diagnostics": ["r_mixed_diagnostics"],
        },
    },
    {
        "when": {},
        "question": "What is your multilevel goal?",
        "options": {
            "Linear mixed model (continuous outcome)": ["r_linear_mixed"],
            "GEE — population-average effects": ["r_gee"],
        },
    },
]

# ─────────────────────────────── Missing Data ──────────────────────────────
_MISSING = [
    {
        "when": {"relation": "Dependent"},
        "question": "What is your missing-data goal?",
        "options": {
            "Describe missing-data patterns (MCAR test, upset plot)":
                ["r_missing_patterns"],
            "Multiple imputation + pooled mixed model": ["r_multiple_imputation"],
        },
    },
    {
        "when": {},
        "question": "What is your missing-data goal?",
        "options": {
            "Describe missing-data patterns (MCAR test, upset plot)":
                ["r_missing_patterns"],
            "Multiple imputation with pooled estimates": ["r_multiple_imputation"],
        },
    },
]

# ───────────────────────── Quality / SPC ───────────────────────────────────
_QUALITY = [
    {
        "when": {"dependent_var": "Continuous"},
        "question": "Which quality / SPC analysis?",
        "options": {
            "Control chart (X̄-R / X̄-S / I-MR / EWMA / CUSUM)": [
                "quality_xbar_r", "quality_xbar_s", "quality_imr",
                "quality_ewma", "quality_cusum",
            ],
            "Short runs, zone scores or pre-control (Z-MR / Zone / Pre-Control)": [
                "quality_short_run", "quality_zone_chart", "quality_precontrol",
            ],
            "Laboratory QC (Levey–Jennings, Westgard rules, sigma metric)": ["lab_qc"],
            "Process capability (Cp / Cpk / Pp / Ppk)": ["quality_capability"],
            "Tolerance interval (limits for a proportion of the population)": ["tolerance_interval"],
            "Design of experiments (factorial / response surface / Taguchi)": [
                "quality_factorial", "quality_rsm", "taguchi_analysis",
            ],
            "Measurement systems analysis (Gage R&R / linearity)": [
                "quality_gage_rr", "quality_gage_linearity",
            ],
        },
    },
    {
        "when": {"dependent_var": "Categorical"},
        "question": "Which attribute quality analysis?",
        "options": {
            "Attribute control chart (p / np)": [
                "quality_p_chart", "quality_np_chart",
            ],
            "Pareto analysis": ["quality_pareto"],
            "Attribute agreement analysis": ["quality_attribute_agreement"],
        },
    },
    {
        "when": {"dependent_var": "Discrete"},
        "question": "Which count control chart?",
        "options": {
            "Count control chart (c / u)": ["quality_c_chart", "quality_u_chart"],
        },
    },
    {
        "when": {"dependent_var": "Multiple Continuous"},
        "question": "Which multivariate quality chart?",
        "options": {
            "Multivariate control chart (Hotelling / MEWMA)": [
                "quality_hotelling_t2_chart", "quality_mewma",
            ],
            "Optimise several responses at once — Desirability": ["doe_desirability"],
        },
    },
]

# ─────────────────────────── Bayesian Inference ────────────────────────────
_BAYESIAN = [
    {
        "when": {"dependent_var": "Continuous", "independent_var": "None"},
        "question": "Which one-sample Bayesian analysis?",
        "options": {
            "Bayesian t-test": ["r_bayes_ttest"],
            "Directional Bayesian t-test": ["r_bayes_ttest_directional"],
        },
    },
    {
        "when": {"dependent_var": "Continuous",
                 "independent_var": "Categorical"},
        "question": "Which grouped Bayesian model?",
        "options": {
            "Bayesian ANOVA": ["r_bayes_anova"],
            "Bayesian mixed model": ["r_bayes_mixed"],
        },
    },
    {
        "when": {"dependent_var": "Continuous",
                 "independent_var": ["Continuous", "Multiple Continuous"]},
        "question": "Which continuous-outcome Bayesian model?",
        "options": {
            "Bayesian regression": ["r_bayes_regression", "r_bayes_general"],
            "All-subsets regression": ["r_bayes_regression_subsets"],
            "Bayesian correlation": ["r_bayes_correlation"],
        },
    },
    {
        "when": {"dependent_var": ["Binary/Dichotomous", "Categorical"]},
        "question": "Which Bayesian categorical analysis?",
        "options": {
            "Binomial proportion": ["r_bayes_proportion"],
            "Contingency table": ["r_bayes_contingency"],
        },
    },
    {
        "when": {},
        "question": "Choose a Bayesian analysis",
        "options": {
            "Bayesian general linear model": ["r_bayes_general"],
        },
    },
]

# ─────────────────────────── Comparison hints ──────────────────────────────
# Objective-scoped advice shown in the wizard when the chosen inputs do not
# fit the selected objective.
_COMPARISON_HINTS = [
    {
        "when": {"independent_var": ["Continuous", "Multiple Continuous"]},
        "message": (
            "A continuous predictor is not a group comparison — comparing means "
            "needs a categorical grouping variable. With a continuous predictor "
            "this becomes an association or regression question; switch the "
            "objective to Association/Correlation or Prediction."
        ),
    },
]

OBJECTIVE_SCHEMA: dict[str, dict] = {
    "Comparison": _entry(
        ["dependent_var", "independent_var", "groups", "relation", "distribution"],
        _COMPARISON, hints=_COMPARISON_HINTS),
    "Association/Correlation": _entry(
        ["dependent_var", "independent_var", "distribution"], _CORRELATION),
    "Prediction": _entry(
        ["dependent_var", "independent_var"], _PREDICTION),
    "Diagnostic Accuracy": _entry(
        ["dependent_var", "independent_var"], _DIAGNOSTIC),
    "Survival Analysis": _entry(
        ["independent_var", "groups"], _SURVIVAL,
        fixed={"dependent_var": "Time-to-event"}),
    "Structure Discovery": _entry(
        ["dependent_var"], _STRUCTURE),
    "Agreement / Reliability": _entry(
        ["dependent_var"], _AGREEMENT),
    "Trend / Time Series": _entry(
        ["dependent_var"], _TREND),
    "Equivalence / Non-inferiority": _entry(
        ["groups", "relation"], _EQUIVALENCE,
        fixed={"dependent_var": "Continuous"}),
    "Causal Inference": _entry(
        ["dependent_var", "independent_var", "groups", "relation"], _CAUSAL),
    "Multilevel / Longitudinal": _entry(
        ["dependent_var", "independent_var", "groups", "relation"], _MULTILEVEL),
    "Missing Data": _entry(
        ["relation"], _MISSING),
    "Quality / SPC": _entry(
        ["dependent_var"], _QUALITY),
    "Bayesian Inference": _entry(
        ["dependent_var", "independent_var"], _BAYESIAN),
}

# Sensible starting answers for each objective.  These are deliberately
# objective-specific: the global defaults ("Continuous / None / 1 / ...") are
# only meaningful for a one-sample comparison and produced empty result sets
# for Association, Diagnostic Accuracy, Survival, Structure Discovery and
# Multilevel.  ``fixed`` criteria always win over a default.
_OBJECTIVE_DEFAULTS: dict[str, dict[str, str]] = {
    "Comparison": {
        "dependent_var": "Continuous", "independent_var": "None",
        "groups": "1", "relation": "Independent", "distribution": "Normal",
    },
    "Association/Correlation": {
        "dependent_var": "Continuous", "independent_var": "Continuous",
        "distribution": "Normal",
    },
    "Prediction": {
        "dependent_var": "Continuous", "independent_var": "Continuous",
    },
    "Diagnostic Accuracy": {
        "dependent_var": "Binary/Dichotomous", "independent_var": "Continuous",
    },
    "Survival Analysis": {
        "independent_var": "Categorical", "groups": "2",
    },
    "Structure Discovery": {
        "dependent_var": "Multiple Continuous",
    },
    "Agreement / Reliability": {
        "dependent_var": "Continuous",
    },
    "Trend / Time Series": {
        "dependent_var": "Continuous",
    },
    "Equivalence / Non-inferiority": {
        "groups": "2", "relation": "Independent",
    },
    "Causal Inference": {
        "dependent_var": "Continuous", "independent_var": "Binary/Dichotomous",
        "groups": "2", "relation": "Independent",
    },
    "Multilevel / Longitudinal": {
        "dependent_var": "Continuous", "independent_var": "Categorical",
        "groups": "2", "relation": "Dependent",
    },
    "Missing Data": {
        "relation": "Independent",
    },
    "Quality / SPC": {
        "dependent_var": "Continuous",
    },
    "Bayesian Inference": {
        "dependent_var": "Continuous", "independent_var": "None",
    },
}

for _name, _schema in OBJECTIVE_SCHEMA.items():
    _schema["defaults"] = dict(_OBJECTIVE_DEFAULTS.get(_name, {}))

OBJECTIVE_ORDER = list(OBJECTIVE_SCHEMA.keys())


def _values_match(user_val, allowed) -> bool:
    """True when ``user_val`` is unspecified (wildcard) or within ``allowed``."""
    if user_val is None or user_val in ("any", "Unsure"):
        return True
    if isinstance(allowed, (list, tuple, set)):
        return user_val in allowed
    return user_val == allowed


def refinement_applies(user_input: dict, refinement: dict) -> bool:
    for key, allowed in (refinement.get("when") or {}).items():
        if not _values_match(user_input.get(key), allowed):
            return False
    return True
