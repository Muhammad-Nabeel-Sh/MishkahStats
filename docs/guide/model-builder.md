# The model builder

Six dialogs share one model specification: **Linear Models**, **Generalized Linear Models**, **Mixed Models**
(random effects, or residual covariance structures for repeated measures, MMRM), **Generalized Mixed
Models**, **GEE**, and **Survival Models** (Cox regression, also with entry times for delayed entry and
time-varying covariates).

Each takes factors and covariates, a model formula (`A*B + x`, nesting `A/B`, `poly(x, 2)`), and gives:

- tests of model effects (Type I, II or III, likelihood-ratio or Wald);
- coefficients under a chosen coding, which can differ by factor (treatment, sum, simple, Helmert,
  difference, repeated, polynomial);
- estimated marginal means, pairwise comparisons, simple effects and **planned contrasts** (your own weights);
- missing data by listwise deletion or **multiple imputation** (pooled by Rubin's rules, with an MNAR
  sensitivity analysis and two-level imputation for mixed models);
- **Use the defaults of** SPSS, SAS, Stata or R, which sets the options to that package's procedure and says
  what it set and what the app cannot reproduce;
- **Copy code**: readable R (`lm`, `glm`, `lmer`, `mmrm`, `coxph`, `geeglm`, `glmer`) that refits the model.

Every number is checked in the test suite against an independent implementation or a published example.
