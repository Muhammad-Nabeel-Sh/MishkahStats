# "Which analysis should I use?" decision flow

Start from the research question and outcome type, then check assumptions and alternatives. Full guidance: [Choosing the right analysis](../manual/09-choosing-an-analysis.md), [Interpreting statistics](../manual/13-interpreting-statistics.md), and the Test Finder in [Reference pages](../manual/07-reference-pages.md). See also the [User manual](../manual/README.md).

| Research question | Outcome / design | Primary analysis | Check first | If assumptions fail / alternatives |
|---|---|---|---|---|
| Compare 2 independent groups | Continuous | Student's & Welch's t-test (side-by-side); report Welch's if unequal variances/default | Normality/outliers, Levene, group sizes | Mann–Whitney U; permutation; bootstrap CI; report medians/IQR |
| Compare 2 paired measurements | Continuous, paired | Paired t-test (mean difference, CI, paired d) | Differences normal? outliers? | Wilcoxon signed-rank; mixed model if >2 times/unbalanced |
| Compare 3+ independent groups | Continuous | One-way ANOVA + Tukey HSD (or planned contrasts) | Levene, residual normality, independence | Welch ANOVA/Games–Howell; Kruskal–Wallis + Dunn; robust |
| Two factors / interaction | Continuous | Two-way ANOVA / Linear Models; inspect interaction, EMMs/simple effects | Cell sizes, variance, coding, SS type | Model builder EMMs, robust SEs, permutation tests |
| Compare proportions / association | Categorical × categorical | Chi-square test of independence (φ/Cramér's V) | Expected counts (≥5; <20% below 5) | Fisher's exact (2×2), Freeman–Halton, exact tests; logistic if adjusting |
| Binary outcome with predictors | Binary 0/1 | Logistic regression (GLM binomial; ORs with CI) | Events per predictor (overfitting), separation, calibration | Penalized/Firth, exact logistic; external validation; ROC/calibration/decision curve |
| Count outcome | Counts | Poisson (with exposure offset if rates) | Overdispersion Pearson χ²/df, zeros | Negative binomial, quasi-Poisson, zero-inflated/hurdle, robust SEs |
| Time to event | Survival time + censor/event | Kaplan–Meier + log-rank; Cox PH (HR) | Proportional hazards (Schoenfeld/log(−log) curves), censoring | Stratified Cox, time-varying/frailty; parametric survival; AFT; competing risks (Fine–Gray/cause-specific) |
| Repeated measures / clustered | Longitudinal/grouped | Mixed model (random intercept/slopes) or GEE; MMRM for trial visits | Within-subject correlation, covariance structure, missingness (MAR) | GEE (population-averaged), robust SEs; multiple imputation; pattern-mixture sensitivity |
| Agreement / reliability | Two methods, raters, scales | Bland–Altman (bias/LoA/proportional bias); ICC or κ/AC1/AC2/α/ω | Scale type, study design (random/fixed raters), replicate pairs | Passing–Bablok/Deming (method comparison); weighted κ/AC2; SEM/MDC; ICC model choice |
| Diagnostic test / marker | Binary disease + score/cut-off | ROC + AUC/criterion (Se, Sp, LR, PPV/NPV); calibration; decision curves | Direction (higher/lower positive), prevalence, in-sample optimism | DeLong comparison, bootstrap CIs, external validation, net reclassification |
| Dose–response / curve | Continuous x–y | Nonlinear regression (Michaelis–Menten/4PL/5PL, global fits) | Shape, starting values, replicates, residuals | Compare models with AICc (nested via F test), weighted fit, ROUT outliers; avoid extrapolation |
| Process monitoring / SPC | Process measurements | X̄-R/X̄-S, I-MR; EWMA/CUSUM; attribute p/np/c/u; capability | Stability/control first, subgroup size, distribution | Box-Cox/percentile capability, tolerance intervals, short-run/zone charts |
| Multivariate / dimension reduction | Many correlated variables | PCA/EFA, clustering (k-means/hierarchical), LDA | KMO/Bartlett, scaling, retention criterion, stability | Parallel analysis, silhouette/stability, cross-validated classification |
| Meta-analysis | Study effects | Random-effects pooling (REML), heterogeneity Q/I²/τ²/prediction interval | Effect scale, model, small-study bias, subgroup/meta-regression | Trim-and-fill (low power), leave-one-out, Knapp–Hartung, GRADE/RoB |
| Bayesian question | Any model | Bayes factors/posterior intervals; priors | Prior scale sensitivity, convergence/iterations | Prior sensitivity, model comparison, posterior predictive checks |

A few alternatives named above (hurdle models, exact logistic regression, pattern-mixture sensitivity analysis) are not built-in analyses; use a specialist package, or the Script editor with R, for those.

**General flow:** (1) State estimand/outcome type and design (paired/clustered/repeated/time-to-event); (2) inspect data/missingness and plot; (3) choose primary + sensitivity analysis; (4) check assumptions but don't choose test by a pre-test p-value alone; (5) report effect size with CI, uncertainty, and limitations. For teaching labs, see the [course kit](../course/README.md); for quick tasks see [Tutorials](../tutorials/README.md).
