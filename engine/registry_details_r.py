"""Rich detail pages for the R-backed analyses (Reporting, Mixed Models,
Psychometrics, Causal Inference).

Merged into ``REGISTRY_DETAILS`` in ``registry_details.py``. Fields mirror the
comparative/diagnostic entries so the Test Catalog and Finder render the same
detail layout. Entries that should be reachable from the Finder also carry the
criteria keys the finder matcher uses (``objective``, ``dependent_var``,
``independent_var``, ``groups``, ``relation``, ``distribution``).

The six Reporting tables are catalog-only (no finder criteria). Meta-analysis
lives in its own tab and is intentionally not registered as a catalog test.
"""

from __future__ import annotations

# Finder objective vocabulary (kept in sync with the frontend wizard).
#   Comparison | Association/Correlation | Prediction | Diagnostic Accuracy |
#   Survival Analysis | Structure Discovery | Agreement / Reliability |
#   Trend / Time Series | Equivalence / Non-inferiority |
#   Causal Inference | Multilevel / Longitudinal | Missing Data

R_REGISTRY_DETAILS: dict[str, dict] = {
    # ───────────────────────── Reporting (catalog-only) ────────────────────
    "r_summary_table": {
        "name": "Table 1 — Baseline Characteristics",
        "test_id": "r_summary_table",
        "explanation": (
            "Builds a publication-ready 'Table 1' of baseline characteristics "
            "(`gtsummary::tbl_summary`). Continuous variables are summarised as mean "
            "(SD) or median (IQR); categorical variables as counts (%). A grouping "
            "variable adds per-group columns and an automatic p-value."
        ),
        "formula": (
            "Continuous: $\\bar{x} \\pm s$ (or median [Q1, Q3]).\n"
            "Categorical: $n\\ (\\%)$.\n"
            "Group test (Parametric): Welch's t-test for 2 groups, Welch's one-way ANOVA for 3+, "
            "$\\chi^2$ for categories; continuous rows then show mean (SD).\n"
            "Group test (Non-parametric): Wilcoxon rank-sum for 2 groups, Kruskal-Wallis for 3+, "
            "Fisher's exact test for categories."
        ),
        "decision_rules": (
            "- Choose mean (SD) for symmetric data, median (IQR) otherwise.\n"
            "- Report overall or by-group columns consistently.\n"
            "- Interpretation does not depend on significance — describe the sample."
        ),
        "core_assumptions": "Variables are correctly typed (continuous vs categorical); stratification variable is categorical.",
        "interpretation": "Table 1 describes who was studied; it is not a place for hypothesis tests about treatment effects.",
        "example": "Reporting age, sex, BMI and comorbidity by treatment arm for a randomised trial cohort.",
        "realworld_apps": "Every clinical trial and cohort study reports a Table 1.",
    },
    "r_cross_table": {
        "name": "Cross-tabulation Table",
        "test_id": "r_cross_table",
        "explanation": (
            "Cross-tabulates two categorical variables with row/column/cell "
            "percentages and an optional association $p$-value "
            "(`gtsummary::tbl_cross`)."
        ),
        "formula": (
            "$$ \\chi^2 = \\sum \\frac{(O - E)^2}{E}, \\quad E = \\frac{\\text{row} \\times \\text{col}}{N} $$"
        ),
        "decision_rules": (
            "- Use column percentages to compare groups.\n"
            "- Use Fisher's exact test when expected counts are small.\n"
            "- Interpret the effect size (e.g. odds ratio), not only the p-value."
        ),
        "core_assumptions": "Independent observations; expected cell counts adequate for the $\\chi^2$ approximation.",
        "interpretation": "Reading across a row shows the distribution of one variable within each level of the other.",
        "example": "Cross-tabulating smoking status with disease status by sex.",
        "realworld_apps": "Descriptive epidemiology, survey analysis, adverse-event tables.",
    },
    "r_continuous_table": {
        "name": "Continuous Outcome by Group",
        "test_id": "r_continuous_table",
        "explanation": (
            "Summarises a continuous outcome as mean (SD) by a grouping variable with "
            "an automatic group comparison (t-test or ANOVA / non-parametric "
            "alternative)."
        ),
        "formula": "Group mean $\\bar{x}_g \\pm s_g$; two-group difference $\\bar{x}_1 - \\bar{x}_2$.",
        "decision_rules": (
            "- Check the group variances before choosing Student's or Welch's test.\n"
            "- Use a non-parametric test when the outcome is skewed.\n"
            "- Report the mean difference with its CI."
        ),
        "core_assumptions": "Independent groups; approximately normal outcome within groups (for the parametric test).",
        "interpretation": "A clear separation of group means with non-overlapping CIs suggests a real difference.",
        "example": "Comparing mean HbA1c between intervention and control groups.",
        "realworld_apps": "Clinical trials, cohort comparisons, laboratory studies.",
    },
    "r_univariate_regression": {
        "name": "Univariate Regression (Screening)",
        "test_id": "r_univariate_regression",
        "explanation": (
            "Fits one regression model per predictor (linear, logistic or Cox) and "
            "tabulates the unadjusted effect of each — the classic univariate "
            "screening step before multivariable modelling (`gtsummary::tbl_uvregression`)."
        ),
        "formula": "Each predictor $j$ is fitted separately: $g(E[y]) = \\beta_{0j} + \\beta_{1j} x_j$.",
        "decision_rules": (
            "- Use a liberal screening threshold (e.g. $p < 0.20$) only as a guide.\n"
            "- Never conclude causation from univariate associations.\n"
            "- Carry clinically important predictors forward regardless of $p$."
        ),
        "core_assumptions": "Correct link function; independent observations; no unmodelled confounding.",
        "interpretation": "Univariate estimates ignore adjustment; they may change substantially once other variables are included.",
        "example": "Screening candidate risk factors for a diabetes outcome before a multivariable model.",
        "realworld_apps": "Clinical prediction-model development, exploratory factor screening.",
    },
    "r_regression_table": {
        "name": "Regression Table",
        "test_id": "r_regression_table",
        "explanation": (
            "Fits a single multivariable linear, logistic or Cox model and formats the "
            "coefficients as a publication table (odds ratios / hazard ratios with "
            "95% CIs and p-values, `gtsummary::tbl_regression`)."
        ),
        "formula": (
            "Logistic: $\\log\\frac{p}{1-p} = \\beta_0 + \\sum \\beta_j x_j$; "
            "Cox: $h(t) = h_0(t)\\exp(\\sum \\beta_j x_j)$."
        ),
        "decision_rules": (
            "- Report adjusted OR/HR with 95% CI for each predictor.\n"
            "- Exponentiated coefficients equal 1 indicate no association.\n"
            "- Check for multicollinearity and influential points."
        ),
        "core_assumptions": (
            "- Linearity of the logit (logistic) or log-hazard (Cox) in continuous predictors.\n"
            "- No severe multicollinearity.\n"
            "- Proportional hazards for Cox models."
        ),
        "interpretation": "Each coefficient is the adjusted effect of that predictor holding the others constant.",
        "example": "Adjusted odds ratios for age, sex and comorbidity predicting 30-day mortality.",
        "realworld_apps": "Clinical research, epidemiology, health-services research.",
    },
    "r_survival_table": {
        "name": "Survival Summary Table",
        "test_id": "r_survival_table",
        "explanation": (
            "Summarises Kaplan-Meier survival probabilities (or median survival) by "
            "group at chosen time points (`gtsummary::tbl_survfit`)."
        ),
        "formula": "Kaplan-Meier: $\\hat{S}(t) = \\prod_{t_i \\le t}\\big(1 - \\tfrac{d_i}{n_i}\\big)$.",
        "decision_rules": (
            "- Report survival at clinically meaningful time points.\n"
            "- Compare groups with the log-rank test / hazard ratio.\n"
            "- Present with a number-at-risk table."
        ),
        "core_assumptions": "Censoring independent of the event time; adequate follow-up.",
        "interpretation": "Survival probabilities quantify the chance of remaining event-free to each time point.",
        "example": "One-year and five-year overall survival by treatment arm.",
        "realworld_apps": "Oncology trials, registry studies, transplant and chronic-disease cohorts.",
    },

    # ───────────────────────── Mixed Models ────────────────────────────────
    "r_linear_mixed": {
        "name": "Linear Mixed Model",
        "test_id": "r_linear_mixed",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "Continuous",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "Normal",
        "explanation": (
            "A linear mixed-effects model (LMM) extends ordinary least squares to data "
            "that are *clustered* or *repeated*: pupils within schools, visits within "
            "patients, twins within families, or repeated measurements over time. It "
            "models the outcome as a set of **fixed effects** (the population-average "
            "relationships you want to test) plus **random effects** that absorb the "
            "dependency between observations in the same cluster. Fitting is by "
            "restricted maximum likelihood (`lme4::lmer`), which yields unbiased "
            "variance components. Significance of fixed effects is obtained with "
            "Satterthwaite or Kenward–Roger denominator degrees of freedom "
            "(`lmerTest`), because the classical df are not valid once random effects "
            "are present. Unlike complete-case repeated-measures ANOVA, the likelihood "
            "framework uses **all available observations** under a missing-at-random "
            "assumption, so subjects who miss a visit still contribute. Random "
            "intercepts allow each cluster its own baseline; random slopes allow the "
            "effect of a predictor to vary across clusters. The intraclass correlation "
            "(ICC) = σ²_u / (σ²_u + σ²), the share of variance attributable to "
            "clustering, is the key descriptive output."
        ),
        "formula": (
            "$$ y_{ij} = \\underbrace{\\beta_0 + \\beta_1 x_{ij} + \\beta_2 z_{ij}}_"
            "{\\text{fixed effects}} + \\underbrace{u_{0j} + u_{1j} x_{ij}}_"
            "{\\text{random effects}} + \\varepsilon_{ij} $$\n\n"
            "$u_j \\sim N(\\mathbf{0}, \\mathbf{G})$ (random-effect covariance), "
            "$\\varepsilon_{ij} \\sim N(0, \\sigma^2)$ independent of $u_j$.\n\n"
            "$$ \\text{ICC} = \\frac{\\sigma^2_{u_0}}{\\sigma^2_{u_0} + \\sigma^2}, "
            "\\qquad R^2_{\\text{marginal}} = \\frac{\\sigma^2_f}{\\sigma^2_f + "
            "\\sigma^2_u + \\sigma^2}, \\qquad R^2_{\\text{conditional}} = "
            "\\frac{\\sigma^2_f + \\sigma^2_u}{\\sigma^2_f + \\sigma^2_u + \\sigma^2} $$"
        ),
        "decision_rules": (
            "- **Start maximal, then simplify:** begin with the random structure the "
            "design supports (random intercepts for every clustering factor; random "
            "slopes for within-cluster predictors when the design permits) and remove "
            "terms that are singular or non-estimable.\n"
            "- Prefer **REML** for variance components and **ML** when comparing fixed "
            "effects across models by likelihood-ratio test or AIC.\n"
            "- Report fixed-effect estimates, 95% CIs and p-values with Satterthwaite "
            "(default) or Kenward–Roger df; state which.\n"
            "- Interpret the **ICC**: near 0 means clustering can be ignored; large ICC "
            "means the clustered model is essential.\n"
            "- Never drop the random intercept for a level you want to generalise to.\n"
            "- For model comparison use LRT (ML) or AIC/BIC; do not use $R^2$ alone."
        ),
        "core_assumptions": (
            "- **Linearity** in the fixed effects; consider polynomials/splines if not.\n"
            "- **Normality** of residuals and random effects (check with a QQ plot).\n"
            "- **Homoscedasticity** of residuals; a random slope or a variance function "
            "handles heteroscedasticity across clusters.\n"
            "- **Correct random-effects structure** tied to the sampling design.\n"
            "- **MAR missingness** for likelihood-based estimation (not MNAR).\n"
            "- Independent clusters; observations within a cluster are correlated but "
            "not cross-dependent."
        ),
        "interpretation": (
            "A fixed effect is the expected change in the outcome for a one-unit "
            "increase in the predictor, **holding the cluster effect constant** (a "
            "within-cluster, subject-specific effect). The random intercept variance "
            "says how much clusters differ at baseline; a random-slope variance says "
            "how much the predictor's effect varies between clusters. The ICC quantifies "
            "how much of the total variation is between clusters. Marginal $R^2$ is the "
            "variance explained by fixed effects alone; conditional $R^2$ adds the "
            "random effects."
        ),
        "example": (
            "The classic `sleepstudy` data: reaction time increases with each night of "
            "sleep deprivation, but subjects start at very different reaction times. A "
            "model with fixed `days` and a random intercept per subject shows a mean "
            "increase of about 10 ms per day; the large subject intercept variance "
            "(ICC well above 0.5) confirms that ignoring the subject would inflate the "
            "standard error."
        ),
        "realworld_apps": (
            "Longitudinal cohorts and panel studies, multi-centre and cluster-randomised "
            "trials, repeated-measures experiments in psychology, growth-curve modelling, "
            "educational value-added models, and genetics (family/kinship clustering)."
        ),
    },
    "r_glmm": {
        "name": "Generalized Linear Mixed Model",
        "test_id": "r_glmm",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": ["Binary/Dichotomous", "Discrete"],
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "Non-normal",
        "explanation": (
            "A generalized linear mixed model (GLMM) combines a GLM **link function** "
            "(which maps the mean onto a linear predictor for non-normal outcomes) with "
            "**random effects** (which model clustering). It is the right tool whenever "
            "the outcome is binary, a count, a rate, a proportion or a skewed positive "
            "quantity *and* observations are grouped. Fitted by maximum likelihood or "
            "adaptive Gauss–Hermite quadrature (`lme4::glmer`) or by a faster "
            "Laplace/AGQ and zero-inflated framework (`glmmTMB`). Common families: "
            "`binomial` (logistic; logit link), `poisson` (log link), `nbinom2` "
            "(negative-binomial for over-dispersed counts), `Gamma` (log link for "
            "positive skewed data), `beta` (proportions in (0,1)), and `tweedie` "
            "(semi-continuous). `glmmTMB` additionally fits zero-inflated and hurdle "
            "models and dispersion models. Because the link is nonlinear, the "
            "coefficients are **conditional / subject-specific** (on the link scale); "
            "exponentiating a logit coefficient gives an odds ratio for a cluster with "
            "a given random effect, not a population-average OR."
        ),
        "formula": (
            "$$ g\\big(\\mathbb{E}[y_{ij} \\mid u_j]\\big) = \\underbrace{\\beta_0 + "
            "\\beta_1 x_{ij}}_{\\text{fixed}} + \\underbrace{u_{0j}}_{\\text{random}} $$\n\n"
            "Link $g$: $\\text{logit}(p)=\\log\\frac{p}{1-p}$ (binary), "
            "$\\log(\\mu)$ (count/rate), $\\log(-\\log(1-\\mu))$ (cloglog). "
            "$\\operatorname{Var}(y) = \\phi\\, V(\\mu)$ sets the mean–variance "
            "relationship (e.g. $V(\\mu)=\\mu$ for Poisson, $\\mu+\\mu^2/k$ for "
            "negative-binomial)."
        ),
        "decision_rules": (
            "- **Match the family to the outcome:** binary → binomial/logit; counts → "
            "Poisson or negative-binomial; over-dispersed counts → negative-binomial "
            "(test with a dispersion check); proportions → binomial or beta; "
            "positive skewed → Gamma.\n"
            "- If counts have many zeros, fit a **zero-inflated** or **hurdle** model "
            "and compare by AIC.\n"
            "- Use `glmer` (with `nAGQ>1`) for small, clean GLMMs and `glmmTMB` for "
            "large, over-dispersed, zero-inflated or dispersion-modelled fits.\n"
            "- Report **conditional** (subject-specific) effects; if you need "
            "population-average effects use **GEE** instead.\n"
            "- Check for **complete/quasi-complete separation** in sparse binary data "
            "and consider penalised (Firth) estimation.\n"
            "- Exponentiate coefficients for odds/rate/hazard ratios with profile CIs."
        ),
        "core_assumptions": (
            "- Correct **link and variance function** (family) for the outcome.\n"
            "- Random effects are normal **on the link scale**.\n"
            "- **Over-dispersion** and **zero-inflation** are modelled, not ignored.\n"
            "- Observations are conditionally independent given the random effects.\n"
            "- Missingness is MAR for likelihood estimation."
        ),
        "interpretation": (
            "Coefficients live on the link scale: for logistic, a positive coefficient "
            "means higher odds of the event; for Poisson, higher log rate. Exponentiate "
            "to get an OR/RR. Because of the nonlinear link, a random intercept does "
            "**not** merely shift the curve — it changes the implied marginal effect, "
            "so subject-specific and population-average effects differ. Inspect "
            "random-effect variance to judge clustering."
        ),
        "example": (
            "Modelling whether a patient develops a binary complication, with patients "
            "nested in hospitals under a `binomial` family and a hospital random "
            "intercept. A large hospital-level variance means the baseline risk differs "
            "substantially between sites, so a single fixed intercept would understate "
            "uncertainty."
        ),
        "realworld_apps": (
            "Clinical trials with clustered binary events, multi-centre epidemiology, "
            "ecology (counts of animals per site), psychometrics (binary items), "
            "sociology (counts per school/neighbourhood), and longitudinal "
            "patient-reported outcomes modelled per visit."
        ),
    },
    "r_mmrm": {
        "name": "Mixed Model for Repeated Measures (MMRM)",
        "test_id": "r_mmrm",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "Continuous",
        "independent_var": "any",
        "groups": "any",
        "relation": "Dependent",
        "distribution": "any",
        "explanation": (
            "MMRM is the regulatory-standard primary analysis for **continuous "
            "longitudinal endpoints** in randomised trials (ICH E9(R1)). It is a "
            "general linear mixed model in which the repeated measurements are the "
            "outcome and their **within-subject correlation is modelled directly by a "
            "residual covariance structure** (unstructured, AR(1), compound symmetry, "
            "Toeplitz, or ante-dependence), while between-subject effects (treatment, "
            "visit, baseline) are fixed. Crucially, no random effects are required — "
            "the correlation is captured by the covariance matrix — and the model is "
            "fitted to **all observed post-baseline measurements** (`mmrm` package), "
            "so patients who drop out contribute every visit they attended. Under "
            "MAR, MMRM gives a valid, unbiased treatment effect without imputation and "
            "is robust to the (untestable) residual correlation choice. The estimand "
            "is usually the difference in adjusted mean change from baseline at a "
            "given visit, with the treatment × visit interaction tested."
        ),
        "formula": (
            "$$ y_{it} = \\beta_0 + \\beta_1\\,\\text{trt}_i + \\sum_{t} "
            "\\beta_t\\,\\text{visit}_t + \\sum_t \\gamma_t(\\text{trt}_i\\times"
            "\\text{visit}_t) + \\beta_b\\,\\text{base}_i + \\varepsilon_{it} $$\n\n"
            "with $\\varepsilon_i = (\\varepsilon_{i1},\\dots,\\varepsilon_{iT})^\\top "
            "\\sim N(\\mathbf{0}, \\Sigma)$ where $\\Sigma$ is unstructured / AR(1) / "
            "compound-symmetric. The treatment contrast at visit $t$ is "
            "$\\hat{\\beta}_1 + \\hat{\\gamma}_t$."
        ),
        "decision_rules": (
            "- **Primary estimand:** the treatment × visit interaction; report the "
            "adjusted mean difference (and 95% CI) at each visit, plus the overall "
            "contrast.\n"
            "- **Choose the covariance structure** by AIC/BIC or by robustness "
            "(unstructured is the default when the number of visits is modest).\n"
            "- **Do not** use LOCF or complete-case analysis; MMRM already handles "
            "MAR drop-out.\n"
            "- Always **include baseline as a covariate** (ANCOVA-style), not as an "
            "outcome.\n"
            "- Check the model assumptions with residual diagnostics; inspect the "
            "estimated covariance for plausibility.\n"
            "- For non-normal or bounded outcomes, use a GLMM or a beta/binomial MMRM."
        ),
        "core_assumptions": (
            "- Multivariate normal residuals with the specified covariance.\n"
            "- **MAR** missingness (drop-out may depend on observed data, not on the "
            "unobserved value).\n"
            "- The covariance structure is the same across treatment arms "
            "(homogeneous covariance).\n"
            "- Baseline is measured without error and included as a covariate.\n"
            "- Treatment is randomised, so no unmeasured confounding."
        ),
        "interpretation": (
            "Each visit's treatment coefficient is the expected difference in "
            "baseline-adjusted mean change between arms at that visit. A significant "
            "treatment × visit interaction means the benefit changes over time; report "
            "visit-wise differences rather than a single average. The covariance "
            "parameters describe how tightly a patient's own measurements track each "
            "other."
        ),
        "example": (
            "In a placebo-controlled trial of an antidepressant, the primary endpoint "
            "is change in a symptom score at weeks 2, 4, 6 and 8. An MMRM with "
            "unstructured covariance and baseline as a covariate shows a growing "
            "treatment advantage that becomes significant from week 4; patients who "
            "withdrew after week 2 still inform the week-2 estimate."
        ),
        "realworld_apps": (
            "Confirmatory and phase III clinical trials with continuous endpoints, "
            "patient-reported outcomes, respiratory/neurology/psychiatry trials, and "
            "any longitudinal study with MAR drop-out where complete-case or LOCF "
            "analyses are considered inadequate."
        ),
    },
    "r_gee": {
        "name": "Generalized Estimating Equations (GEE)",
        "test_id": "r_gee",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": ["Continuous", "Binary/Dichotomous", "Discrete", "Ordinal"],
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "GEE estimates **population-average (marginal)** regression models for "
            "clustered data. Instead of specifying a full likelihood with random "
            "effects, it specifies only the mean model and a **working correlation "
            "structure** for within-cluster dependence, then solves a set of "
            "quasi-likelihood equations (`geepack::geeglm`). The key feature is that "
            "the **sandwich (robust) variance estimator** remains valid even if the "
            "working correlation is wrong, provided clusters are independent and there "
            "are enough clusters. GEE gives a marginal effect — the average change in "
            "the outcome across the whole population when a covariate changes — which "
            "differs from the subject-specific effect of a GLMM for nonlinear links. "
            "The working correlation (independence, exchangeable, AR(1), unstructured) "
            "can be chosen to improve efficiency, and `QIC` (a GEE analogue of AIC) is "
            "used to compare correlation structures and mean models. GEE with a "
            "`binomial` family and logit link is a common companion to logistic "
            "regression for clustered binary data."
        ),
        "formula": (
            "$$ \\sum_i \\mathbf{D}_i^\\top \\mathbf{V}_i^{-1} (\\mathbf{y}_i - "
            "\\boldsymbol{\\mu}_i) = \\mathbf{0}, \\qquad "
            "\\mathbf{V}_i = \\phi\\,\\mathbf{A}_i^{1/2}\\mathbf{R}(\\alpha)"
            "\\mathbf{A}_i^{1/2} $$\n\n"
            "$\\mathbf{R}(\\alpha)$ is the working correlation; the robust variance is "
            "$\\big(\\sum_i \\mathbf{D}_i^\\top\\mathbf{V}_i^{-1}\\mathbf{D}_i\\big)^{-1}"
            "\\big(\\sum_i \\mathbf{D}_i^\\top\\mathbf{V}_i^{-1}\\mathbf{S}_i"
            "\\mathbf{V}_i^{-1}\\mathbf{D}_i\\big)\\big(\\cdots\\big)^{-1}$."
        ),
        "decision_rules": (
            "- Choose the **working correlation** by QIC (independence is safest when "
            "clusters are many and short).\n"
            "- Rely on **robust (sandwich) SEs**; cluster-robust inference needs a "
            "reasonable number of clusters (rule of thumb ≥ 30–40).\n"
            "- Use GEE for **population-average** questions; use a GLMM for "
            "**subject-specific** questions.\n"
            "- Report the marginal effect and its robust 95% CI.\n"
            "- With few clusters, apply a **small-sample correction** (e.g. "
            "Mancl–DeRouen or bias-reduced GEE).\n"
            "- Do not use GEE when missingness is MAR-dependent in a way you can't "
            "ignore — GEE is valid under MCAR (or MAR with weighted GEE)."
        ),
        "core_assumptions": (
            "- **Clusters are independent** of one another.\n"
            "- The **mean model** is correctly specified (link and covariates).\n"
            "- Working correlation only affects efficiency, not consistency, given "
            "robust SEs.\n"
            "- Missingness is **MCAR** for the standard estimator (use IPW-GEE for MAR).\n"
            "- Enough clusters for the sandwich estimator to behave."
        ),
        "interpretation": (
            "A GEE coefficient is the **population-average** change in the (linked) "
            "mean for a one-unit change in the predictor, marginal over the random "
            "cluster effects. For a logit link, `exp(beta)` is a marginal odds ratio — "
            "typically closer to 1 than the corresponding subject-specific OR from a "
            "GLMM. The working-correlation parameter is not itself interpreted."
        ),
        "example": (
            "Weight gain of pigs measured weekly and clustered by pen, analysed with "
            "an exchangeable working correlation and robust SEs: the `diet` "
            "coefficient is the average weight difference between diets across the "
            "population of pens."
        ),
        "realworld_apps": (
            "Cluster-randomised trials, longitudinal surveys, multi-centre studies, "
            "health-services and claims data, ophthalmology (eyes within patients), "
            "and any analysis needing population-average effects with valid "
            "inference under a possibly misspecified correlation."
        ),
    },
    "r_ordinal_mixed": {
        "name": "Ordinal Mixed Model",
        "test_id": "r_ordinal_mixed",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "Ordinal",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "A cumulative link mixed model (CLMM) fits **ordered categorical** "
            "outcomes (Likert items, severity grades, ordered pain scores) that are "
            "clustered or repeatedly measured (`ordinal::clmm`). It models the "
            "cumulative probability of being in category $k$ or below via a link "
            "function (logit, probit, or complementary log-log) applied to a linear "
            "predictor containing fixed effects and random effects. The model assumes "
            "**proportional odds** — a single set of coefficients shifts the "
            "cumulative probabilities, with category-specific thresholds $\\theta_k$. "
            "Random intercepts capture subject or cluster baseline differences in the "
            "latent scale. This is the clustered counterpart of the proportional-odds "
            "model, and it avoids the information loss of dichotomising at a cut-off "
            "and the inappropriate linearity of treating the scores as interval."
        ),
        "formula": (
            "$$ \\text{logit}\\,P(y_{ij} \\le k) = \\theta_k - "
            "(\\mathbf{x}_{ij}^\\top\\boldsymbol{\\beta} + u_{0j}), \\quad "
            "\\theta_1 < \\theta_2 < \\cdots < \\theta_{K-1} $$\n\n"
            "Random intercept $u_{0j} \\sim N(0,\\sigma_u^2)$. An alternative "
            "parameterisation is $P(y \\le k) = g^{-1}(\\theta_k - \\eta)$."
        ),
        "decision_rules": (
            "- **Test the proportional-odds assumption** (e.g. comparing to a "
            "partial/adjacent-category model); if it fails, use a partial proportional "
            "odds or multinomial model.\n"
            "- Choose the link by fit/interpretation: logit (ORs), probit (z-scores), "
            "cloglog (hazard-like).\n"
            "- Report the coefficient sign/magnitude with 95% CIs; for logit, "
            "`exp(beta)` is a cumulative odds ratio.\n"
            "- Include a random intercept for each clustering/repeated factor you want "
            "to generalise to.\n"
            "- For ordered outcomes with many categories and a true continuum, "
            "consider instead modelling the latent score with a linear mixed model.\n"
            "- Check for **separation** in sparse high/low categories."
        ),
        "core_assumptions": (
            "- **Proportional odds** (parallel lines) across cut-points.\n"
            "- Random effects normal on the latent scale; independent clusters.\n"
            "- The ordered categories are appropriately spaced on the latent "
            "continuum.\n"
            "- No influential outlying clusters.\n"
            "- MAR missingness for likelihood estimation."
        ),
        "interpretation": (
            "A positive fixed-effect coefficient pushes responses **toward higher "
            "categories**: the cumulative odds of being in a lower category multiply "
            "by $e^{\\beta}$ per unit increase in the predictor, holding the random "
            "effect constant. Thresholds $\\theta_k$ set where the category boundaries "
            "lie on the latent scale but are usually not substantively interpreted."
        ),
        "example": (
            "Repeated Likert pain scores (none/mild/moderate/severe) collected from "
            "each patient over several visits. A CLMM with a logit link and a patient "
            "random intercept estimates that each extra week of treatment lowers the "
            "cumulative odds of being in a worse category by a fixed factor."
        ),
        "realworld_apps": (
            "Patient-reported and quality-of-life outcomes, psychometric Likert "
            "scales, clinical severity grading (e.g. NYHA/CTCAE), and any clustered "
            "ordered rating data in psychology, education and marketing research."
        ),
    },
    "r_emmeans_compare": {
        "name": "Estimated Marginal Means",
        "test_id": "r_emmeans_compare",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "Continuous",
        "independent_var": "Categorical",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Estimated marginal means (EMMs), also called **least-squares means**, are "
            "the model-predicted means for each level of a factor **averaged over the "
            "other covariates** on an equal-weight basis (`emmeans`). They are the "
            "correct post-estimation tool after a mixed model, GLMM or ANCOVA, because "
            "raw group means are confounded by imbalance in covariates such as "
            "baseline. `emmeans` computes the EMMs from the fitted model, then forms "
            "**contrasts** between them — pairwise, treatment-vs-control (Dunnett), "
            "consecutive, polynomial (for ordered factors), or custom linear "
            "combinations — with model-based standard errors and degrees of freedom "
            "inherited from the mixed model. This is the recommended follow-up when a "
            "categorical predictor (or interaction) is significant, replacing ad-hoc "
            "t-tests on cell means. Multiplicity adjustment (Tukey, Dunnett, "
            "Bonferroni-Holm, FDR) is applied to the family of contrasts."
        ),
        "formula": (
            "$$ \\widehat{\\text{EMM}}_g = \\frac{1}{|\\mathcal{X}|}\\sum_{"
            "\\mathbf{x}\\in\\mathcal{X}} g^{-1}\\!\\big(\\mathbf{x}^\\top"
            "\\hat{\\boldsymbol{\\beta}} + \\hat{\\mathbf{z}}_g^\\top"
            "\\hat{\\mathbf{u}}\\big) $$\n\n"
            "For a linear model this reduces to $\\hat{\\beta}_0 + \\hat{\\beta}_g$; "
            "contrasts are $\\mathbf{c}^\\top\\hat{\\boldsymbol{\\beta}}$ with "
            "$\\operatorname{SE}$ from the model covariance."
        ),
        "decision_rules": (
            "- Use EMMs whenever groups are **unbalanced** or covariates are adjusted "
            "for — never compare raw means in that case.\n"
            "- **Choose the contrast family to match the question:** all pairwise "
            "(Tukey), each vs control (Dunnett), consecutive (ordered time points), "
            "or polynomial trends.\n"
            "- **Adjust for multiplicity** within the family; declare the adjustment "
            "used.\n"
            "- Report EMMs with SE/CI and pairwise differences with CIs and p-values.\n"
            "- Because EMMs are estimated at fixed covariate values, state the "
            "averaging grid (usually the observed distribution of covariates).\n"
            "- Do not use EMMs to extrapolate to covariate combinations not present in "
            "the data."
        ),
        "core_assumptions": (
            "- The **underlying model is valid** (the EMMs inherit all its "
            "assumptions).\n"
            "- The **averaging grid** is meaningful and representative of the target "
            "population.\n"
            "- Contrasts are specified before looking at the results where possible.\n"
            "- For a mixed model, the reference grid uses the model's random-effect "
            "structure appropriately (usually marginalised)."
        ),
        "interpretation": (
            "An EMM is the covariate-adjusted mean the outcome would take in each "
            "group under a common covariate profile; a contrast is the difference "
            "between two such means. A significant contrast (CI excluding 0) means the "
            "adjusted means differ. The magnitude is directly on the outcome scale, "
            "which makes EMMs more interpretable than raw coefficients for "
            "categorical predictors."
        ),
        "example": (
            "After fitting a mixed model to a three-arm trial with baseline as a "
            "covariate, EMMs give the baseline-adjusted mean response per arm; a "
            "Dunnett contrast shows each active arm differs from control by a given "
            "amount while controlling the family-wise error rate."
        ),
        "realworld_apps": (
            "ANCOVA and factorial trials, repeated-measures designs, dose-response "
            "studies, and any mixed-model analysis needing interpretable adjusted "
            "group means and multiplicity-controlled pairwise comparisons."
        ),
    },
    "r_mixed_slopes": {
        "name": "Simple Slopes",
        "test_id": "r_mixed_slopes",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "Continuous",
        "independent_var": ["Continuous", "Multiple Continuous"],
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Simple slopes are the **conditional effect of a continuous predictor at "
            "specific values (or levels) of a moderator** and are the standard "
            "follow-up to a significant interaction. When a model contains an "
            "interaction $x \\times g$, the coefficient for $x$ alone no longer "
            "describes its effect — the effect is $\\beta_x + \\beta_{x:g}\\,g$. "
            "`emmeans::emtrends` evaluates this slope at each level of a factor or at "
            "chosen values of a continuous moderator (e.g. mean ± 1 SD), with "
            "model-based SEs and degrees of freedom from the mixed model. Paired with "
            "the same machinery, you can formally **contrast the slopes** across groups "
            "to test whether the moderation is statistically meaningful. Plotting the "
            "fitted lines (or the `emtrends` slopes with CIs) makes the interaction "
            "pattern interpretable."
        ),
        "formula": (
            "$$ \\left.\\frac{\\partial \\hat{y}}{\\partial x}\\right|_{g} "
            "= \\hat{\\beta}_x + \\hat{\\beta}_{x:g}\\,g $$\n\n"
            "for a continuous moderator $w$: $\\;\\partial\\hat{y}/\\partial x = "
            "\\hat{\\beta}_x + \\hat{\\beta}_{xw}\\,w$, evaluated at chosen $w$ values."
        ),
        "decision_rules": (
            "- Only probe simple slopes after a **significant interaction** (or a "
            "pre-registered hypothesis).\n"
            "- **Center** continuous predictors before probing so that the main effect "
            "is interpretable and the slope at the mean is meaningful.\n"
            "- Evaluate slopes at **meaningful values** (factor levels, or moderator "
            "mean ± 1 SD), not at arbitrary points.\n"
            "- **Formally contrast** slopes across groups rather than eyeballing "
            "overlap of CIs.\n"
            "- Apply multiplicity adjustment when probing many slopes.\n"
            "- Plot fitted lines over the observed range of $x$; do not extrapolate."
        ),
        "core_assumptions": (
            "- The interaction model is **correctly specified** and includes the "
            "lower-order terms.\n"
            "- **Linearity** of the outcome in the predictor *within* each level of "
            "the moderator.\n"
            "- The moderator values at which slopes are evaluated are within the "
            "observed data.\n"
            "- For a mixed model, the random-effect structure is valid."
        ),
        "interpretation": (
            "A simple slope is the expected change in the outcome per one-unit change "
            "in the predictor **at a given level/value of the moderator**. Different "
            "slopes (CIs not overlapping, or a significant slope-contrast) mean the "
            "predictor's effect depends on the moderator — i.e. a genuine interaction. "
            "A slope of 0 means the predictor is unrelated to the outcome at that "
            "moderator value."
        ),
        "example": (
            "In the `sleepstudy` reaction-time model with a `days × treatment` "
            "interaction, simple slopes show reaction time increases by roughly 10 ms "
            "per day in the control group but much less in the treated group — i.e. "
            "treatment flattens the learning/degradation trend."
        ),
        "realworld_apps": (
            "Moderation and interaction analysis, growth-curve follow-ups, "
            "aptitude–treatment interactions in education and psychology, and "
            "dose-response studies where the effect of one factor depends on another."
        ),
    },
    "r_mixed_influence": {
        "name": "Cluster Influence (Cook's distance)",
        "test_id": "r_mixed_influence",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "any",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "In a mixed model, a single cluster (subject, site, school) can drive the "
            "fixed-effect estimates — a **cluster-level influence** analogue of the "
            "single-observation Cook's distance. This analysis refits the model once "
            "per cluster with that cluster deleted and summarises, for each cluster, "
            "how far the fixed-effect vector moves (a Cook's-distance-style statistic) "
            "relative to a reference threshold such as $4/n$. Because mixed models are "
            "fitted to all available data, excluding a cluster mimics its real-world "
            "**deletion/withdrawal** and reveals whether the headline effect depends "
            "on a small number of clusters. Outputs pair the influence measure with a "
            "direction check: a large distance that does **not** change the sign of "
            "the effect is often benign (larger SE), whereas a sign change means the "
            "conclusion is fragile. Cluster influence is diagnostic, not a formal "
            "test, and should prompt inspection rather than automatic deletion."
        ),
        "formula": (
            "$$ D_j = \\frac{(\\hat{\\boldsymbol{\\beta}}_{(-j)} - "
            "\\hat{\\boldsymbol{\\beta}})^\\top "
            "\\widehat{\\operatorname{Cov}}(\\hat{\\boldsymbol{\\beta}})^{-1} "
            "(\\hat{\\boldsymbol{\\beta}}_{(-j)} - \\hat{\\boldsymbol{\\beta}})}{p} $$\n\n"
            "Reference threshold often $4/n$ (or $4/\\#\\text{clusters}$); "
            "$\\hat{\\boldsymbol{\\beta}}_{(-j)}$ is refit without cluster $j$."
        ),
        "decision_rules": (
            "- **Refit without each flagged cluster** and report the sensitivity of "
            "the effect (estimate, CI, p-value).\n"
            "- Compare the direction **and significance** with and without the "
            "influential clusters.\n"
            "- Use the $4/n$ (or $4/\\#\\text{clusters}$) rule only as a screen, not a "
            "verdict — investigate any cluster above it.\n"
            "- Look for data-quality explanations (entry errors, unusual units) before "
            "considering exclusion.\n"
            "- Never remove clusters silently; justify any exclusion and present the "
            "full-data result as primary."
        ),
        "core_assumptions": (
            "- The **full model is correctly specified**; influence is judged "
            "relative to it.\n"
            "- **Clusters are independent** so that deleting one is meaningful.\n"
            "- The number of clusters is adequate to estimate the reference "
            "distribution of the influence statistic.\n"
            "- The random-effects structure is retained across refits."
        ),
        "interpretation": (
            "A large $D_j$ means cluster $j$ strongly pulls the fixed effects. If the "
            "headline conclusion survives its removal (same sign, similar magnitude, "
            "still significant) the result is **robust**; if it flips or loses "
            "significance, the result is **fragile** and must be reported with that "
            "caveat. Influence is about leverage, not about whether a cluster is "
            "'wrong'."
        ),
        "example": (
            "In a multi-centre analysis of a treatment effect, one small site exhibits "
            "an extreme outcome pattern. Its Cook's distance exceeds $4/n$; refitting "
            "without that site halves the estimated effect and removes significance, "
            "so the finding is reported as sensitive to that site."
        ),
        "realworld_apps": (
            "Multi-centre and cluster-randomised trials, meta-analysis with many "
            "studies, educational value-added models, and any multilevel analysis "
            "where a few clusters could disproportionately drive conclusions."
        ),
    },
    "r_mixed_diagnostics": {
        "name": "Mixed-Model Diagnostics",
        "test_id": "r_mixed_diagnostics",
        "objective": "Multilevel / Longitudinal",
        "dependent_var": "any",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "A consolidated check of a fitted mixed model. **Performance metrics** "
            "summarise fit and variance partitioning: AIC/BIC, marginal and "
            "conditional $R^2$, the ICC, and a **singularity** warning (a random-effect "
            "variance estimated at 0, meaning the structure is over-parameterised). "
            "**DHARMa** provides simulation-based **scaled residuals**: the fitted "
            "model is used to simulate many new datasets, and the observed data are "
            "ranked within those simulations, producing residuals that are uniformly "
            "distributed on $[0,1]$ when the model is correct. This works for LMMs and "
            "GLMMs alike (where raw residuals are badly behaved for non-normal "
            "families). The residual tests probe **uniformity**, **dispersion** "
            "(over/under-dispersion), **zero-inflation**, and **outliers**, while "
            "residuals can be plotted against predictors to reveal missed "
            "non-linearity."
        ),
        "formula": (
            "Scaled (quantile) residual: $\\;r_i = \\operatorname{rank}(y_i \\mid "
            "\\text{simulated } \\tilde{y}^{(1..B)}) / (B+1)$, so under a correct "
            "model $r_i \\sim \\text{Uniform}(0,1)$.\n\n"
            "$$ \\text{Marginal } R^2 = \\frac{\\sigma^2_f}{\\sigma^2_f+\\sigma^2_u+"
            "\\sigma^2}, \\quad \\text{Conditional } R^2 = "
            "\\frac{\\sigma^2_f+\\sigma^2_u}{\\sigma^2_f+\\sigma^2_u+\\sigma^2} $$"
        ),
        "decision_rules": (
            "- **Non-uniform / patterned residuals** challenge the distributional or "
            "functional-form assumption; consider transformations, splines or a "
            "different family.\n"
            "- **Significant dispersion test:** over-dispersion (or under-dispersion) "
            "means the mean–variance relationship is wrong — switch family "
            "(e.g. Poisson → negative-binomial).\n"
            "- **Significant zero-inflation:** fit a zero-inflated/hurdle model.\n"
            "- A **singular fit** means the random structure is too complex; drop the "
            "smallest variance or simplify the slopes.\n"
            "- Report marginal/conditional $R^2$ and ICC as effect-size summaries.\n"
            "- Diagnostics **complement** inference; do not use them as a pass/fail "
            "gate."
        ),
        "core_assumptions": (
            "- Diagnostics assume the fitted model is the **candidate "
            "data-generating model** used for simulation.\n"
            "- A sufficient number of simulations $B$ for stable residual ranks.\n"
            "- For GLMMs the family/link already specify the mean–variance "
            "relationship, so the dispersion test is really about extra dispersion.\n"
            "- Non-independence is already handled by the random effects."
        ),
        "interpretation": (
            "Uniform scaled residuals support the fitted model; systematic departures "
            "(curvature, funnelling, threshold effects) localise the problem. A "
            "singularity warning and a variance near zero both say the model is asking "
            "for more random structure than the data support. $R^2$ and ICC describe "
            "how much variation is explained and how strongly clustered the data are."
        ),
        "example": (
            "DHARMa residuals of a Poisson GLMM fan out (dispersion test p < 0.001), "
            "revealing over-dispersion; refitting with a negative-binomial family "
            "produces uniform residuals and wider, more honest confidence intervals."
        ),
        "realworld_apps": (
            "Any multilevel analysis — clinical trials, ecology, longitudinal cohorts "
            "— where the validity of the model's distributional and random-structure "
            "assumptions must be demonstrated for publication or regulatory review."
        ),
    },
    "r_missing_patterns": {
        "name": "Missing-Data Patterns",
        "test_id": "r_missing_patterns",
        "objective": "Missing Data",
        "dependent_var": "any",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Before choosing any missing-data strategy you must **describe the "
            "missingness**. This analysis reports the number and percentage missing "
            "per variable (`naniar::miss_var_summary`), the number of complete cases, "
            "and the **co-occurrence pattern** of missingness across variables — a "
            "missingness **upset plot** shows which combinations of variables go "
            "missing together, and a missingness **matrix/heatmap** shows whether "
            "gaps are scattered or block-structured. Monotone patterns (drop-out in a "
            "longitudinal study) look very different from scattered item non-response. "
            "The outputs inform the **mechanism** (MCAR vs MAR vs MNAR), which cannot "
            "be tested definitively from the data alone but whose plausibility is "
            "judged from the pattern plus subject-matter knowledge: MCAR means "
            "missingness is unrelated to any variable, MAR means it depends on "
            "observed variables, MNAR means it depends on the unseen value itself. "
            "This step prevents the common error of silently deleting rows and "
            "reporting a biased complete-case analysis."
        ),
        "formula": (
            "$$ \\text{pct.miss}_j = \\frac{\\#\\{i : x_{ij} \\text{ missing}\\}}{n} "
            "\\times 100\\%, \\qquad \\text{complete cases} = \\#\\{i : \\mathbf{x}_i "
            "\\text{ fully observed}\\} $$\n\n"
            "The missingness indicator matrix $M_{ij}=\\mathbb{1}[x_{ij}\\text{ "
            "missing}]$ is what the upset/heatmap visualises."
        ),
        "decision_rules": (
            "- **$<5\\%$ missing per variable:** complete-case analysis is usually "
            "acceptable and rarely biased.\n"
            "- **$5$–$40\\%$ or a non-trivial pattern:** prefer **multiple imputation** "
            "or a likelihood method (mixed model / FIML) that uses all data.\n"
            "- **Monotone (drop-out) pattern:** time-to-event or mixed-model "
            "approaches are natural; imputation must respect the time ordering.\n"
            "- **Block/co-occurrence pattern:** include the co-missing variables "
            "jointly in the imputation model.\n"
            "- **Reason about the mechanism** explicitly and state your assumption; "
            "run a sensitivity analysis for MNAR.\n"
            "- **Never delete listwise** when substantial data are missing without "
            "reporting how much was discarded."
        ),
        "core_assumptions": (
            "- The missingness **mechanism** must be reasoned about (MCAR/MAR/MNAR); "
            "counts alone cannot prove it.\n"
            "- Variables are measured consistently enough that 'missing' has one "
            "meaning.\n"
            "- Any auxiliary variables that predict missingness should be identified "
            "for later use in imputation.\n"
            "- Structural missingness (a question that does not apply) must be "
            "distinguished from genuine non-response."
        ),
        "interpretation": (
            "Per-variable rates show **where** the problem is; the pattern shows "
            "**whether it is structured**. Scattered low-rate missingness is benign; "
            "concentrated or monotone missingness biases complete-case results and "
            "demands imputation or a likelihood approach. The pattern also guides "
            "which variables to include in the imputation model."
        ),
        "example": (
            "A NHANES extract has missing BMI, cholesterol and thyroid status. The "
            "upset plot shows BMI and cholesterol are often missing together (same "
            "examination visit) while thyroid status is missing independently — "
            "informing a chained-equations imputation model that includes visit "
            "attendance."
        ),
        "realworld_apps": (
            "Every applied analysis, especially surveys, registries, electronic "
            "health records, longitudinal cohorts and clinical trials with drop-out; "
            "also the mandatory 'missing data' section of a statistical analysis plan."
        ),
    },
    "r_multiple_imputation": {
        "name": "Multiple Imputation (pooled)",
        "test_id": "r_multiple_imputation",
        "objective": "Missing Data",
        "dependent_var": "any",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Multiple imputation (MI) replaces each missing value with $m$ plausible "
            "draws from its predictive distribution given the observed data, creating "
            "$m$ completed datasets. The **analysis model** is fitted to each, and the "
            "$m$ sets of estimates are **pooled with Rubin's rules**, which combine the "
            "within-imputation variance $\\bar{W}$ and the between-imputation variance "
            "$B$ into a total variance that honestly reflects the uncertainty from "
            "missingness. This analysis uses **chained equations** (`mice`): each "
            "variable with missingness is imputed in turn by a regression on the other "
            "variables (the type matching its scale — PMM for continuous, logistic for "
            "binary, polytomous for unordered factors), iterated until the "
            "conditional distributions stabilise. MI is valid under **MAR** and, unlike "
            "single imputation, does not pretend the filled-in values are known. It "
            "preserves relationships among variables and produces unbiased estimates "
            "with correct standard errors, provided the imputation model is at least as "
            "rich as the analysis model. The output reports each pooled parameter, its "
            "standard error, CI and p-value, plus the **fraction of missing "
            "information (FMI)** per parameter."
        ),
        "formula": (
            "Rubin's rules: $\\bar{\\beta} = \\frac{1}{m}\\sum_{k=1}^{m}"
            "\\hat{\\beta}_k$, $\\bar{W} = \\frac{1}{m}\\sum_k \\widehat{\\text{Var}}"
            "(\\hat{\\beta}_k)$, $B = \\frac{1}{m-1}\\sum_k (\\hat{\\beta}_k - "
            "\\bar{\\beta})^2$.\n\n"
            "$$ T = \\bar{W} + \\left(1 + \\tfrac{1}{m}\\right) B, \\qquad "
            "\\text{FMI} = \\frac{(1+1/m)B}{T}, \\qquad "
            "\\text{df} = (m-1)\\left(1 + \\tfrac{\\bar{W}}{(1+1/m)B}\\right)^2 $$"
        ),
        "decision_rules": (
            "- Use **$m$ at least equal to the percentage of missing data** (commonly "
            "$m = 5$–$20$; more when FMI is high).\n"
            "- Build the imputation model to be **congenial** with the analysis model: "
            "include every analysis variable, the outcome, interactions and any "
            "auxiliary variables that predict missingness or the value.\n"
            "- **Do not** include the outcome in its own predictors incorrectly; let "
            "`mice` use the analysis/variable types you specify.\n"
            "- **Report FMI** per parameter: values near 0 mean missingness barely "
            "matters; values above ~0.5 mean weak conclusions.\n"
            "- Split/stack and **pool with Rubin's rules**, never average the imputed "
            "datasets into one.\n"
            "- Run **sensitivity analyses** (e.g. delta-adjustment, pattern-mixture) "
            "for plausible MNAR departures.\n"
            "- Check **convergence** of the MCMC chains and plausible imputed values."
        ),
        "core_assumptions": (
            "- Missingness is **MAR** given the variables in the imputation model "
            "(weaker than MCAR; MNAR requires sensitivity analysis).\n"
            "- The imputation model is **congenial** with (at least as rich as) the "
            "analysis model.\n"
            "- The imputation model is **correctly specified** (appropriate variable "
            "types and transformations).\n"
            "- Imputations have **converged** to stable conditional distributions.\n"
            "- The number of imputations is sufficient for stable pooling."
        ),
        "interpretation": (
            "A pooled estimate is the average across imputations; its total variance "
            "includes the between-imputation spread, so CIs are **wider** than a naive "
            "complete-case analysis would give. FMI quantifies how much of the "
            "parameter's uncertainty is due to missing data. If adding auxiliary "
            "variables changes the estimate materially, previously-omitted variables "
            "carried information about missingness."
        ),
        "example": (
            "A longitudinal trial with 30% drop-out: the outcome and covariates are "
            "imputed by chained equations ($m = 20$), the treatment effect is fitted "
            "to each completed dataset, and the results are pooled. The pooled effect "
            "is similar to the complete-case estimate but has a wider CI, and FMI ≈ "
            "0.25 shows missingness adds meaningful uncertainty."
        ),
        "realworld_apps": (
            "Clinical trials and cohorts with drop-out, electronic-health-record and "
            "registry analyses, survey non-response, and any study where deleting "
            "incomplete cases would bias results or waste data."
        ),
    },

    # ───────────────────────── Psychometrics ───────────────────────────────
    "r_efa": {
        "name": "Exploratory Factor Analysis",
        "test_id": "r_efa",
        "objective": "Structure Discovery",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Explores the latent structure of a set of items (`psych::fa`) using "
            "minres, maximum-likelihood or principal-axis extraction, with orthogonal "
            "(varimax) or oblique (oblimin, promax) rotation, optional polychoric "
            "correlations and parallel analysis."
        ),
        "formula": "$$ X = \\Lambda F + \\varepsilon $$ where $\\Lambda$ are factor loadings.",
        "decision_rules": (
            "- Choose the number of factors by parallel analysis / scree, not eigenvalues > 1 alone.\n"
            "- KMO > 0.60 and a significant Bartlett test support factorability.\n"
            "- Loadings $\\ge 0.40$ are conventionally salient."
        ),
        "core_assumptions": "Adequate sample size (often $\\ge$ 5–10 per item); continuous/ordinal items; linear relations.",
        "interpretation": "Items loading on the same factor measure a common underlying dimension.",
        "example": "Recovering five personality dimensions from 25 Likert items.",
        "realworld_apps": "Scale development, questionnaire validation, personality research.",
    },
    "r_reliability": {
        "name": "Reliability (McDonald's ω / Cronbach's α)",
        "test_id": "r_reliability",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Quantifies scale reliability with McDonald's $\\omega$ (total and "
            "hierarchical) and Cronbach's $\\alpha$ (`psych::omega`/`alpha`). "
            "$\\omega$ is preferred when item loadings differ."
        ),
        "formula": "$$ \\omega = \\frac{(\\sum \\lambda_j)^2}{(\\sum \\lambda_j)^2 + \\sum \\psi_j} $$",
        "decision_rules": (
            "- $\\ge 0.70$ acceptable, $\\ge 0.90$ excellent for clinical use.\n"
            "- $\\alpha$ assumes tau-equivalence; prefer $\\omega$ when loadings vary.\n"
            "- Report the CI and the number of items."
        ),
        "core_assumptions": "Unidimensional scale (for the total score); continuous/ordinal items.",
        "interpretation": "Higher values mean the items consistently measure the same construct.",
        "example": "A 25-item Big Five subscale with $\\omega \\approx 0.85$.",
        "realworld_apps": "Scale validation, psychometrics, survey design.",
    },
    "r_item_analysis": {
        "name": "Item Analysis",
        "test_id": "r_item_analysis",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Reports per-item means, SDs, item-total correlations and the Cronbach's "
            "$\\alpha$ that would result if each item were deleted, to identify weak "
            "or redundant items."
        ),
        "formula": "Item-total correlation:\n\n$$ r_{j} = \\text{corr}(x_j, X_{(-j)}) $$\n\n$\\alpha_{-j}$ is Cronbach's $\\alpha$ with item $j$ removed.",
        "decision_rules": (
            "- Item-total correlation $< 0.30$: candidate for removal.\n"
            "- $\\alpha$ rising on deletion flags a poor item.\n"
            "- Retain items on substantive grounds too."
        ),
        "core_assumptions": "Unidimensional scale; items measuring the same construct.",
        "interpretation": "Strong items correlate well with the rest of the scale and support internal consistency.",
        "example": "Identifying one weakly performing item in a quality-of-life questionnaire.",
        "realworld_apps": "Questionnaire development, educational testing.",
    },
    "r_cfa": {
        "name": "Confirmatory Factor Analysis",
        "test_id": "r_cfa",
        "objective": "Structure Discovery",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "Normal",
        "explanation": (
            "Tests a hypothesised measurement model (`lavaan::cfa`) with specified "
            "latent factors and indicators, reporting fit indices and standardised "
            "loadings."
        ),
        "formula": "$$ X = \\Lambda \\xi + \\delta $$ with ordered indicators $X$ and latent factors $\\xi$.",
        "decision_rules": (
            "- Good fit: CFI/TLI $\\ge 0.95$, RMSEA $\\le 0.06$, SRMR $\\le 0.08$.\n"
            "- Standardised loadings $\\ge 0.40$ are acceptable.\n"
            "- Inspect modification indices for misspecification."
        ),
        "core_assumptions": "Correctly specified model; multivariate normality (or a robust/WLSMV estimator); adequate $N$.",
        "interpretation": "CFA confirms (or refutes) a pre-specified factor structure.",
        "example": "Confirming the three-factor structure of the Holzinger-Swineford ability tests.",
        "realworld_apps": "Scale validation, construct validity, psychometrics.",
    },
    "r_sem": {
        "name": "Structural Equation Model",
        "test_id": "r_sem",
        "objective": "Structure Discovery",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "Normal",
        "explanation": (
            "Fits a full structural equation model (`lavaan::sem`) combining a "
            "measurement model with structural paths among latent variables, "
            "supporting mediation and multi-group analysis."
        ),
        "formula": "$$ \\eta = B\\eta + \\Gamma\\xi + \\zeta; \\quad X = \\Lambda_x \\xi + \\delta $$",
        "decision_rules": (
            "- Evaluate measurement and structural parts jointly.\n"
            "- Use the same fit thresholds as CFA.\n"
            "- Test indirect effects with bootstrap or delta-method CIs."
        ),
        "core_assumptions": "Correct specification; adequate $N$; appropriate estimator for the data type.",
        "interpretation": "Path coefficients quantify direct and indirect effects among latent constructs.",
        "example": "Testing whether socioeconomic status affects achievement via cognitive ability.",
        "realworld_apps": "Social science, psychology, health-behaviour research.",
    },
    "r_growth": {
        "name": "Latent Growth Curve Model",
        "test_id": "r_growth",
        "objective": "Structure Discovery",
        "dependent_var": "Multiple Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "Normal",
        "explanation": (
            "Models change over time with latent intercept and slope factors "
            "(`lavaan::growth`), optionally with covariates predicting the growth "
            "parameters."
        ),
        "formula": "$$ y_{it} = \\eta_{0i} + \\lambda_t \\eta_{1i} + \\varepsilon_{it} $$",
        "decision_rules": (
            "- Mean slope significant: systematic change over time.\n"
            "- Slope variance significant: individuals change at different rates.\n"
            "- Covariates can predict intercept/slope."
        ),
        "core_assumptions": "Multivariate normality; correctly specified time loadings; MAR missingness (with FIML).",
        "interpretation": "Intercept = baseline level; slope = rate of change.",
        "example": "Growth in reading ability across four measurement waves.",
        "realworld_apps": "Developmental research, longitudinal trials, education.",
    },
    "r_irt": {
        "name": "Item Response Theory",
        "test_id": "r_irt",
        "objective": "Structure Discovery",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Multiple Continuous",
        "groups": "1",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Fits item response theory models (`mirt`) — Rasch/1PL, 2PL, 3PL, graded "
            "response, GPCM or nominal — estimating item discrimination, difficulty "
            "(and guessing) plus limited-information fit."
        ),
        "formula": "2PL item response function:\n\n$$ P_i(\\theta) = \\dfrac{1}{1 + \\exp(-a_i(\\theta - b_i))} $$",
        "decision_rules": (
            "- $a_i$ = discrimination (higher = better); $b_i$ = difficulty location.\n"
            "- Check item and model fit (M2) and local dependence.\n"
            "- Match the model to the item type (dichotomous vs polytomous)."
        ),
        "core_assumptions": "Unidimensionality (for the unidimensional models); local independence; monotonicity.",
        "interpretation": "Item parameters describe how items behave along the latent trait continuum.",
        "example": "Fitting a 2PL model to the five LSAT section-6 items.",
        "realworld_apps": "Educational testing, CAT, patient-reported outcomes.",
    },
    "r_dif": {
        "name": "Differential Item Functioning",
        "test_id": "r_dif",
        "objective": "Structure Discovery",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": "Binary/Dichotomous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "any",
        "explanation": (
            "Detects items that behave differently across groups (e.g. sex, language) "
            "after matching on ability, using the Mantel-Haenszel or logistic-regression "
            "procedures (`difR`). Flagged items indicate potential test bias."
        ),
        "formula": "Mantel-Haenszel common odds ratio:\n\n$$ \\alpha_{MH} = \\frac{\\sum_i a_i d_i / n_i}{\\sum_i b_i c_i / n_i} $$",
        "decision_rules": (
            "- $p < .05$ flags statistically significant DIF.\n"
            "- Interpret with an effect-size measure (e.g. MH delta).\n"
            "- Distinguish uniform from non-uniform DIF."
        ),
        "core_assumptions": "Dichotomous items; a valid group variable; matching on total score controls ability.",
        "interpretation": "A DIF item gives different results for equally able members of different groups — a fairness concern.",
        "example": "A six-item scale where one item performs differently for group B.",
        "realworld_apps": "Test fairness, cross-cultural validation, patient-reported outcomes.",
    },

    # ───────────────────────── Causal Inference ────────────────────────────
    "r_ps_match": {
        "name": "Propensity-Score Matching",
        "test_id": "r_ps_match",
        "objective": "Causal Inference",
        "dependent_var": "Continuous",
        "independent_var": "Binary/Dichotomous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "any",
        "explanation": (
            "Forms a matched comparison group with similar covariate distributions "
            "using the propensity score (`MatchIt`), then estimates the treatment "
            "effect on the matched sample, with covariate-balance diagnostics "
            "(`cobalt`)."
        ),
        "formula": "Propensity score:\n\n$$ e(x) = P(T=1 \\mid X=x) $$\n\nATT $= E[Y(1) - Y(0) \\mid T=1]$.",
        "decision_rules": (
            "- Aim for standardised mean differences $< 0.1$ after matching.\n"
            "- Define the estimand (ATT/ATE) up front.\n"
            "- Report balance before and after, and the matched sample size."
        ),
        "core_assumptions": "- Conditional exchangeability given covariates.\n- Positivity (overlap).\n- No unmeasured confounding.",
        "interpretation": "Matching removes measured confounding; a residual imbalance indicates model failure.",
        "example": "Estimating the effect of a job-training programme on later earnings (LaLonde).",
        "realworld_apps": "Health-services research, pharmacoepidemiology, economics.",
    },
    "r_ps_weight": {
        "name": "Propensity-Score Weighting",
        "test_id": "r_ps_weight",
        "objective": "Causal Inference",
        "dependent_var": "Continuous",
        "independent_var": "Binary/Dichotomous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "any",
        "explanation": (
            "Reweights the sample (IPTW/SMR/overlap weights, `WeightIt`) so that "
            "covariates are balanced between groups, then estimates a marginal "
            "treatment effect with robust standard errors."
        ),
        "formula": "ATE weights:\n\n$$ w_i = \\frac{T_i}{e(x_i)} + \\frac{1 - T_i}{1 - e(x_i)} $$\n\nStabilised and trimmed variants are also available.",
        "decision_rules": (
            "- Check balance (SMD $< 0.1$) and the effective sample size.\n"
            "- Stabilise / trim extreme weights to reduce variance.\n"
            "- Use the estimand that matches the causal question (ATE/ATT/ATO)."
        ),
        "core_assumptions": "Conditional exchangeability; positivity; correct propensity model.",
        "interpretation": "Weighting creates a pseudo-population in which treatment is independent of measured covariates.",
        "example": "Estimating the marginal effect of a treatment while balancing measured confounders.",
        "realworld_apps": "Real-world evidence, comparative effectiveness, observational cohorts.",
    },
    "r_aipw": {
        "name": "Doubly-Robust AIPW",
        "test_id": "r_aipw",
        "objective": "Causal Inference",
        "dependent_var": "Continuous",
        "independent_var": "Binary/Dichotomous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "any",
        "explanation": (
            "Augmented inverse probability weighting combines a propensity model and "
            "an outcome model to estimate the average treatment effect; it is "
            "consistent if **either** model is correct."
        ),
        "formula": "$$ \\hat{\\psi} = \\frac{1}{n}\\sum \\Big(\\hat{m}_1(x) - \\hat{m}_0(x) + \\frac{T(y-\\hat{m}_1)}{e} - \\frac{(1-T)(y-\\hat{m}_0)}{1-e}\\Big) $$",
        "decision_rules": (
            "- Report the ATE with its influence-function CI.\n"
            "- Check positivity (propensity trimming).\n"
            "- Compare with IPW / matching as a robustness check."
        ),
        "core_assumptions": "Conditional exchangeability; positivity; at least one of the two models correct.",
        "interpretation": "The doubly-robust estimate balances bias protection from both models.",
        "example": "ATE of a treatment using logistic propensity and linear outcome models.",
        "realworld_apps": "Causal inference in medicine, economics, policy evaluation.",
    },
    "r_mediation": {
        "name": "Causal Mediation",
        "test_id": "r_mediation",
        "objective": "Causal Inference",
        "dependent_var": "Continuous",
        "independent_var": "Multiple Continuous",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Normal",
        "explanation": (
            "Decomposes a total effect into the average causal mediation effect (ACME, "
            "through the mediator) and the average direct effect (ADE), with bootstrap "
            "CIs (`mediation`)."
        ),
        "formula": "Total effect $=$ ACME $+$ ADE, with proportion mediated\n\n$$ \\text{PM} = \\frac{\\text{ACME}}{\\text{Total}} $$",
        "decision_rules": (
            "- Use nonparametric bootstrap CIs for ACME/ADE.\n"
            "- Report the proportion mediated with caution when the total effect is small.\n"
            "- Sweep the treatment-mediator interaction for sensitivity."
        ),
        "core_assumptions": "- No unmeasured exposure–outcome, exposure–mediator or mediator–outcome confounding.\n- No exposure-dependent mediator–outcome confounding.",
        "interpretation": "A significant ACME means part of the exposure's effect operates through the mediator.",
        "example": "How much of a treatment's effect on outcome works via a biomarker.",
        "realworld_apps": "Mechanistic research, psychology, social epidemiology.",
    },
    "r_did": {
        "name": "Difference-in-Differences",
        "test_id": "r_did",
        "objective": "Causal Inference",
        "dependent_var": "Continuous",
        "independent_var": "Binary/Dichotomous",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": "any",
        "explanation": (
            "Estimates a treatment effect from the group × time interaction, comparing "
            "the change over time in the treated group with the change in a control "
            "group, with robust/clustered standard errors (`estimatr`)."
        ),
        "formula": "$$ y_{it} = \\alpha + \\beta_1 G_i + \\beta_2 T_t + \\beta_3 (G_i \\times T_t) + \\varepsilon_{it} $$; $\\beta_3$ is the DiD estimate.",
        "decision_rules": (
            "- $\\beta_3$ is the causal estimate; report it with its CI.\n"
            "- Check the parallel-trends assumption (pre-period trends).\n"
            "- Cluster standard errors by unit when possible."
        ),
        "core_assumptions": "- Parallel trends in the absence of treatment.\n- No composition changes over time.\n- No anticipation.",
        "interpretation": "The interaction captures the change in the treated group beyond the control-group trend.",
        "example": "Evaluating a policy's effect on health outcomes with a pre/post, treated/control design.",
        "realworld_apps": "Policy evaluation, health economics, natural experiments.",
    },
    "r_dag": {
        "name": "Causal DAG (adjustment sets)",
        "test_id": "r_dag",
        "objective": "Causal Inference",
        "dependent_var": "any",
        "independent_var": "any",
        "groups": "any",
        "relation": "any",
        "distribution": "any",
        "explanation": (
            "Analyses a causal graph expressed in dagitty syntax (`dagitty`): lists "
            "the minimal sufficient adjustment sets, the causal paths, and implied "
            "conditional independencies, guiding covariate selection for the effect "
            "of interest."
        ),
        "formula": "d-separation: a set $Z$ blocks all back-door paths from exposure $X$ to outcome $Y$.",
        "decision_rules": (
            "- Adjust for a minimal sufficient set to avoid over-adjustment.\n"
            "- Do **not** adjust for mediators or colliders on the causal path.\n"
            "- Use implied independencies to test the graph."
        ),
        "core_assumptions": "The graph encodes the analyst's causal assumptions; correctness cannot be verified from data alone.",
        "interpretation": "The adjustment sets tell you the smallest covariate sets that identify the total effect.",
        "example": "A DAG showing that adjusting for Z is sufficient but adjusting for a collider is harmful.",
        "realworld_apps": "Epidemiology, causal inference study design, target-trial emulation.",
    },
    # ───────────────────────── Bayesian (Tier 1) ──────────────────────────
    "r_bayes_ttest_directional": {
        "name": "Directional Bayesian t-test",
        "test_id": "r_bayes_ttest_directional",
        "explanation": (
            "A one-sided Bayes factor: instead of comparing an effect of exactly 0 against "
            "*any* non-zero effect, it compares an effect lying inside a direction interval "
            "(e.g. δ > 0) against no effect, and also reports the interval against its "
            "complement (`BayesFactor::ttestBF`, `nullInterval`)."
        ),
        "formula": "$$ BF_{+0} = \\frac{p(\\text{data}\\mid \\delta \\in (0,\\infty))}{p(\\text{data}\\mid \\delta = 0)},\\quad BF_{+-} = \\frac{BF_{+0}}{BF_{-0}} $$",
        "decision_rules": (
            "- BF₁₀ > 3/10/30 ⇒ moderate/strong/very-strong evidence for the **directional** effect.\n"
            "- The reported BF is the interval-null BF, **not** the two-sided BF — label it as one-sided."
        ),
        "core_assumptions": ("- Independent (or paired) observations; a Cauchy prior on the effect (default scale 0.707).",),
        "interpretation": (
            "Use when the scientific question is directional (\"does the drug lower blood "
            "pressure?\"). The posterior is sampled from the directional model."
        ),
        "example": "Testing whether a new therapy *reduces* symptom scores rather than merely changing them.",
        "realworld_apps": "One-sided clinical hypotheses, non-inferiority-adjacent questions, replication of directional effects.",
    },
    "r_bayes_contingency": {
        "name": "Bayesian Contingency Table",
        "test_id": "r_bayes_contingency",
        "explanation": (
            "Bayes factor for **association** between two categorical variables "
            "(`BayesFactor::contingencyTableBF`). The sampling plan (joint/independent "
            "multinomial, Poisson, hypergeometric) determines the null and alternative models."
        ),
        "formula": "$$ BF_{10} = \\frac{\\int \\prod_{ij} \\pi_{ij}^{n_{ij}}\\,p(\\pi)\\,d\\pi}{\\int \\prod_{ij} \\pi_{i\\cdot}^{n_{i\\cdot}} \\pi_{\\cdot j}^{n_{\\cdot j}}\\,p(\\pi)\\,d\\pi} $$",
        "decision_rules": (
            "- BF₁₀ > 3/10 ⇒ moderate/strong evidence of association (non-independence).\n"
            "- BF₁₀ < 1 supports independence — a Bayes factor can favour H₀."
        ),
        "core_assumptions": (
            "- The chosen sampling plan matches how the data were collected.\n"
            "- Independent observations; a Dirichlet (concentration 1) prior on cell probabilities."
        ),
        "interpretation": (
            "The posterior describes the cell probabilities; report the BF alongside the "
            "observed table and the sampling plan assumed."
        ),
        "example": "A 2×2 table of treatment group vs adverse event, analysed with a joint-multinomial plan.",
        "realworld_apps": "Adverse-event tables, case-control and survey cross-tabulations, diagnostic agreement.",
    },
    "r_bayes_regression_subsets": {
        "name": "Bayesian All-Subsets Regression",
        "test_id": "r_bayes_regression_subsets",
        "explanation": (
            "Computes a Bayes factor for **every predictor subset** against the "
            "intercept-only model (`BayesFactor::regressionBF`) and ranks the subsets, "
            "giving a model-comparison alternative to stepwise selection."
        ),
        "formula": "$$ BF_{10}(M) = \\frac{p(y \\mid X_M)}{p(y \\mid 1)} $$",
        "decision_rules": (
            "- Rank subsets by BF₁₀; the top model has the strongest evidence.\n"
            "- Use the vs-best ratio to gauge how competitive a subset is.\n"
            "- Prefer models that are both strongly supported **and** parsimonious."
        ),
        "core_assumptions": ("- Linear model with independent errors; Zellner g-prior on coefficients.",),
        "interpretation": (
            "The BF already penalises complexity through the prior, so it can be read as "
            "evidence *balancing* fit and parsimony — no separate penalty term is needed."
        ),
        "example": "Choosing which of {wt, hp, cyl} belong in a fuel-economy model.",
        "realworld_apps": "Variable selection in prediction models, sensitivity to predictor sets.",
    },
    "r_bayes_general": {
        "name": "Bayesian General Linear Model",
        "test_id": "r_bayes_general",
        "explanation": (
            "Top-down model comparison for a general linear model "
            "(`BayesFactor::generalTestBF`): each term gets an **inclusion** Bayes factor "
            "comparing the full model with the model that omits that term, plus the "
            "full-model BF against the null."
        ),
        "formula": "$$ BF_{\\text{incl}}(t) = \\frac{p(y \\mid M_{\\text{full}})}{p(y \\mid M_{\\text{full}\\setminus t})} $$",
        "decision_rules": (
            "- Inclusion BF > 3/10 ⇒ moderate/strong evidence the term should be kept.\n"
            "- Inclusion BF < 1 supports dropping the term.\n"
            "- Report the full-model BF₁₀ for the model as a whole."
        ),
        "core_assumptions": ("- Linear model with independent errors; g-prior on fixed effects.",),
        "interpretation": (
            "Inclusion BFs give per-term evidence that respects model uncertainty, unlike "
            "individual p-values which ignore the other terms."
        ),
        "example": "Deciding whether an interaction term earns its place in a regression.",
        "realworld_apps": "Confirmatory model building, per-effect evidence in linear models.",
    },
    "r_bayes_meta_ttest": {
        "name": "Bayesian Meta-Analysis (t-tests)",
        "test_id": "r_bayes_meta_ttest",
        "explanation": (
            "Combines a set of independent one-sample t statistics into a single Bayes "
            "factor for a common standardised effect (`BayesFactor::meta.ttestBF`), with a "
            "posterior for the pooled effect δ."
        ),
        "formula": "$$ BF_{10} = \\frac{p(\\mathbf{t} \\mid \\delta \\neq 0)}{p(\\mathbf{t} \\mid \\delta = 0)} $$",
        "decision_rules": (
            "- BF₁₀ > 3/10/30 ⇒ moderate/strong/very-strong evidence for a pooled effect.\n"
            "- BF₁₀ < 1 supports the absence of an effect across studies."
        ),
        "core_assumptions": (
            "- The t statistics are independent and share a common effect; "
            "one sample size per study (n > 1)."
        ),
        "interpretation": (
            "The posterior on δ is the pooled standardised effect; unlike a fixed/random "
            "meta-analysis it directly quantifies evidence for vs against the null."
        ),
        "example": "Pooling four small pilot studies that each reported only a t statistic.",
        "realworld_apps": "Evidence synthesis from summary statistics, cumulative science, replication.",
    },
    "r_bayes_mixed": {
        "name": "Bayesian Random-Effects Linear Model",
        "test_id": "r_bayes_mixed",
        "explanation": (
            "Linear Bayes factor with a random grouping factor (`BayesFactor::lmBF` with "
            "`whichRandom`), comparing the fixed-effects-plus-random-effects model against "
            "the null and reporting a posterior for every parameter."
        ),
        "formula": "$$ BF_{10} = \\frac{p(y \\mid X, Z)}{p(y \\mid 1)}, \\quad y = X\\beta + Zb + \\varepsilon $$",
        "decision_rules": (
            "- BF₁₀ > 3/10 ⇒ the fixed effects plus random grouping are supported over the null.\n"
            "- Inspect the random-effect posterior (group offsets) for unusually large clusters."
        ),
        "core_assumptions": (
            "- Normally distributed random effects and errors; the grouping factor is "
            "categorical and independent of the fixed effects design."
        ),
        "interpretation": (
            "Accounts for clustering when testing fixed effects, so evidence is not inflated "
            "by treating correlated observations as independent."
        ),
        "example": "Testing a treatment effect while adjusting for hospital-level clustering.",
        "realworld_apps": "Multi-centre trials, clustered survey data, repeated-measures designs.",
    },
}


__all__ = ["R_REGISTRY_DETAILS"]
