"""Detailed explanations for the Assumptions & Diagnostics registry tests.

Each entry mirrors the field names used by the finder detail pages
(core_assumptions, explanation, formula, decision_rules, interpretation,
example, realworld_apps) so the FinderPage can render the same
"detailed page" layout that comparison / regression tests use.
"""

REGISTRY_DETAILS: dict[str, dict] = {
    # ───────────────────────── Normality ─────────────────────────
    "shapiro_wilk": {
        "name": "Shapiro-Wilk Test",
        "test_id": "shapiro_wilk",
        "explanation": (
            "Tests whether a sample comes from a **normally distributed** population. "
            "It compares the sample order statistics with those expected under normality, "
            "making it one of the most powerful normality tests for moderate sample sizes. "
            "$H_0$: the data are normally distributed. $H_a$: the data are not normally "
            "distributed."
        ),
        "formula": (
            "$$ W = \\dfrac{(\\sum_{i=1}^{n} a_i x_{(i)})^2}{\\sum_{i=1}^{n} (x_i - \\bar{x})^2} $$\n\n"
            "where :orange[$x_{(i)}$] are the ordered sample values, :orange[$a_i$] are "
            "tabulated weights under normality, and :orange[$\\bar{x}$] is the sample mean."
        ),
        "decision_rules": (
            "- If :orange[$p < \\alpha$] (e.g. 0.05), **reject $H_0$** — data are not normal.\n"
            "- If :orange[$p \\geq \\alpha$], fail to reject — no evidence against normality.\n"
            "- Requires $8 \\leq n \\leq 5000$ observations in this implementation."
        ),
        "core_assumptions": (
            "- **Random sample** from the population.\n"
            "- **Continuous** variable measured at interval/ratio level.\n"
            "- No requirement on the null shape other than the normality being tested."
        ),
        "interpretation": (
            "W ranges from 0 to 1; values near 1 indicate the sample is consistent with "
            "normality. As a *gatekeeper* test, violation ($p < \\alpha$) suggests using "
            "non-parametric alternatives or a data transformation."
        ),
        "example": (
            "Before running a t-test comparing two groups of 15 patients, a researcher "
            "checks each group with the Shapiro-Wilk test to confirm the normality "
            "assumption. "
        ),
        "realworld_apps": "Used across medical research, psychology, and quality control before parametric procedures rely on normality.",
    },
    "ks_normality": {
        "name": "Kolmogorov-Smirnov Test (Normality)",
        "test_id": "ks_normality",
        "explanation": (
            "Compares the empirical cumulative distribution function of the sample with the "
            "theoretical normal CDF (using sample mean and standard deviation). "
            "$H_0$: the data follow a normal distribution. This test can be less powerful "
            "than Shapiro-Wilk for detecting departures in the centre of the distribution."
        ),
        "formula": (
            "$$ D = \\max_x \\, |\\, F_n(x) - F_0(x)\\,| $$\n\n"
            "where :orange[$F_n(x)$] is the empirical CDF, :orange[$F_0(x)$] the fitted "
            "normal CDF, and :orange[$D$] the maximum vertical distance between them."
        ),
        "decision_rules": (
            "- Reject $H_0$ (non-normal) when :orange[$p_{\\text{KS}} < \\alpha$].\n"
            "- Large :orange[$D$] ⇒ larger departure from normality."
        ),
        "core_assumptions": (
            "- **Continuous** data collected as a random sample.\n"
            "- Parameters (mean, SD) estimated from the sample (Lilliefors-type correction)."
        ),
        "interpretation": (
            "A small $D$ (large $p$) means the sample CDF tracks the normal curve closely. "
            "Because it is most sensitive around the *median*, combine it with graphical "
            "Q-Q / histogram checks."
        ),
        "example": "An engineer checks 200 resistor measurements for normality before computing a process-capability index.",
        "realworld_apps": "Common in manufacturing (process capability), finance, and as a quick normality screen.",
    },
    "anderson_darling": {
        "name": "Anderson-Darling Test (Normality)",
        "test_id": "anderson_darling",
        "explanation": (
            "A normality test that weights differences between the empirical and theoretical "
            "CDFs more **heavily in the tails**, making it powerful for detecting outliers and "
            "heavy-tailed data. $H_0$: data are normally distributed."
        ),
        "formula": (
            "$$ A^2 = -n - \\frac{1}{n}\\sum_{i=1}^{n} (2i-1)\\left[\\ln F(x_{(i)}) "
            "+ \\ln(1 - F(x_{(n+1-i)}))\\right] $$\n\n"
            "with :orange[$F$] the fitted normal CDF and :orange[$x_{(i)}$] the ordered sample."
        ),
        "decision_rules": (
            "- Reject $H_0$ when :orange[$p < \\alpha$] — data deviate from normality.\n"
            "- :orange[$A^2$] has no upper bound; larger values indicate more departure."
        ),
        "core_assumptions": "Continuous, independent observations; parameters estimated from the sample.",
        "interpretation": (
            "Preferred when tail behavior matters (e.g. financial returns, failure times). "
            "A significant result points to tail outliers or skewness rather than a central shift."
        ),
        "example": "A lab verifies that assay results are normal-tail adequate before setting clinical reference limits.",
        "realworld_apps": "Reference-range studies, environmental monitoring, and reliability analysis.",
    },
    "jarque_bera": {
        "name": "Jarque-Bera Test (Normality)",
        "test_id": "jarque_bera",
        "explanation": (
            "Normality test based on the sample **skewness** and **kurtosis**. Large deviations "
            "of either moment statistic from their normal values (0 and 3) reject normality. "
            "$H_0$: skewness = 0 and excess kurtosis = 0."
        ),
        "formula": (
            "$$ JB = \\frac{n}{6}\\left(S^2 + \\frac{(K-3)^2}{4}\\right) $$\n\n"
            "with :orange[$S$] sample skewness, :orange[$K$] sample kurtosis, :orange[$n$] sample size."
        ),
        "decision_rules": (
            "- Reject $H_0$ when :orange[$p < \\alpha$] — data not normal.\n"
            "- $JB$ is approximately $\\chi^2_2$ distributed under the null."
        ),
        "core_assumptions": "Large-to-moderate sample; continuous data; independent observations.",
        "interpretation": (
            "Simple moment-based check. With small samples the Chi-square approximation is "
            "poor, so prefer this test when $n \\geq 30$."
        ),
        "example": "A data-science team screens dozens of features for normality before applying z-score scaling.",
        "realworld_apps": "Econometrics (normality of regression residuals) and feature screening in machine-learning pipelines.",
    },
    "dagostino": {
        "name": "D'Agostino-Pearson Test (Normality)",
        "test_id": "dagostino",
        "explanation": (
            "Omnibus normality test that combines the standardized sample skewness and kurtosis "
            "into one statistic, detecting *either* asymmetric or heavy-/light-tailed departures "
            "from normality. $H_0$: data come from a normal distribution."
        ),
        "formula": (
            "$$ D = \\sqrt{9}\\left(Z_1^2 + Z_2^2\\right) $$\n\n"
            "where :orange[$Z_1$] and :orange[$Z_2$] are normalizing transforms of the "
            "skewness and kurtosis statistics. Under $H_0$, $D \\sim \\chi^2_2$."
        ),
        "decision_rules": (
            "- Reject $H_0$ when :orange[$p < \\alpha$] — non-normal.\n"
            "- Combines two moment components: skewness and kurtosis."
        ),
        "core_assumptions": "Reasonably large sample (roughly $n \\geq 20$); continuous independent data.",
        "interpretation": (
            "Unlike tests that isolate one feature, this omnibus test catches both symmetric "
            "and asymmetric violations. A non-significant result supports normality for "
            "subsequent parametric testing."
        ),
        "example": "A biostatistician screens baseline lab values across 10 biomarkers before fitting a MANOVA.",
        "realworld_apps": "Multivariate study pre-screening and educational assessment-score validation.",
    },

    # ───────────────────────── Homogeneity of Variance ─────────────────────────
    "levene_test": {
        "name": "Levene's Test (Variance Homogeneity)",
        "test_id": "levene_test",
        "explanation": (
            "Checks whether **two or more groups have equal variances** before ANOVA / t-test. "
            "It runs an ANOVA on the absolute deviations of each observation from its group "
            "mean (or median). $H_0$: group variances are equal. Robust when the DV deviates "
            "from normality."
        ),
        "formula": (
            "$$ W = \\frac{(N - k)}{(k - 1)}\\cdot\\frac{\\sum_{i=1}^{k} n_i (\\bar{z}_{i\\cdot} - \\bar{z}_{\\cdot\\cdot})^2}"
            "{\\sum_{i=1}^{k}\\sum_{j=1}^{n_i} (z_{ij} - \\bar{z}_{i\\cdot})^2}, \\quad z_{ij} = |x_{ij} - \\bar{x}_{i\\cdot}| $$"
        ),
        "decision_rules": (
            "- Reject $H_0$ (variances unequal) when :orange[$p < \\alpha$].\n"
            "- Violation ⇒ prefer **Welch's ANOVA** / unequal-variance t-test."
        ),
        "core_assumptions": (
            "- Independent random samples per group.\n"
            "- Deviations $z_{ij}$ should be ~approximately normal (less strict than raw data)."
        ),
        "interpretation": (
            "Significant statistic means the spread differs across groups. Note that with large "
            "$n$ small differences become significant — inspect standardized-deviation plots too."
        ),
        "example": "Before a one-way ANOVA on 3 teaching methods, a researcher checks variance equality across the 3 classrooms.",
        "realworld_apps": "Standard gatekeeper before parametric ANOVA/t-test; also used in industrial Six-Sigma.",
    },
    "bartlett_test": {
        "name": "Bartlett's Test (Variance Homogeneity)",
        "test_id": "bartlett_test",
        "explanation": (
            "Tests equality of variances across $k$ groups using group sample variances. "
            "Te-sensitive **to non-normality** — use Levene or Fligner-Killeen when the data "
            "are not clearly normal. $H_0$: all group variances are equal."
        ),
        "formula": (
            "$$ T = \\frac{(N-k)\\,\\ln s_p^2 - \\sum (n_i-1)\\,\\ln s_i^2}{1 + "
            "\\frac{1}{3(k-1)}\\left(\\sum \\frac{1}{n_i-1} - \\frac{1}{N-k}\\right)} $$\n\n"
            "with pooled variance :orange[$s_p^2$] and per-group variances :orange[$s_i^2$]. "
            "Under $H_0$, $T \\sim \\chi^2_{k-1}$."
        ),
        "decision_rules": (
            "- Reject $H_0$ (unequal variances) when :orange[$p < \\alpha$].\n"
            "- Use only when data are **approximately normal** per group."
        ),
        "core_assumptions": (
            "- Groups are independent random samples.\n"
            "- Each group is **normally distributed** (key requirement)."
        ),
        "interpretation": (
            "Powerful under normality but the most sensitive of the variance tests to normality "
            "violations. Use it when distributions are clearly normal; otherwise a robust "
            "alternative yields safer conclusions."
        ),
        "example": "An ANOVA user confirms equal variances on clearly bell-shaped household-expenditure groups.",
        "realworld_apps": "ANOVA assumption checking in experimental agronomy and quality engineering where normality is well-established.",
    },
    "fligner_killeen": {
        "name": "Fligner-Killeen Test (Variance Homogeneity)",
        "test_id": "fligner_killeen",
        "explanation": (
            "A **rank-based** test of variance homogeneity that relieves on the medians and "
            "normal-scores of the data. Very robust to outliers and non-normality. "
            "$H_0$: group variances are equal."
        ),
        "formula": (
            "$$ a_{in} = \\Phi^{-1}\\left(\\frac{1}{2} + \\frac{i}{2(n+1)}\\right) $$\n\n"
            "Scores are computed from absolute deviations around group medians ($\\Phi^{-1}$ = "
            "inverse normal CDF), then compared across groups with an ANOVA-type statistic."
        ),
        "decision_rules": "Reject $H_0$ (unequal variances) when :orange[$p < \\alpha$].",
        "core_assumptions": (
            "- Independent groups with continuous DV.\n"
            "- Does **not** assume normality; works well with heavy tails."
        ),
        "interpretation": (
            "Prefer over Bartlett's when data are skewed or contain outliers; offers robust "
            "variance-comparison evidence without normality assumptions."
        ),
        "example": "Variance comparison of reaction times (right-skewed) across 4 experimental conditions.",
        "realworld_apps": "Robust ANOVA screening in behavioural science where response times / ratings are non-normal.",
    },
    "brown_forsythe": {
        "name": "Brown-Forsythe Test (Variance Homogeneity)",
        "test_id": "brown_forsythe",
        "explanation": (
            "A modified Levene test that computes absolute deviations around each group's "
            "**median** instead of the mean, making it robust to skewed distributions and "
            "outliers. $H_0$: group variances are equal."
        ),
        "formula": (
            "$$ W = \\frac{(N - k)}{(k - 1)}\\cdot\\frac{"
            "\\sum_{i=1}^{k} n_i (\\bar{z}_{i\\cdot} - \\bar{z}_{\\cdot\\cdot})^2}{"
            "\\sum_{i=1}^{k}\\sum_{j=1}^{n_i} (z_{ij} - \\bar{z}_{i\\cdot})^2},\\quad "
            "z_{ij} = |x_{ij} - \\text{median}_i| $$"
        ),
        "decision_rules": (
            "- Reject $H_0$ (unequal variances) when :orange[$p < \\alpha$].\n"
            "- Violation ⇒ use a Welch-type procedure."
        ),
        "core_assumptions": "Independent groups; no normality requirement thanks to median centering.",
        "interpretation": "More conservative than Bartlett under skewness; a robust default for variance-homogeneity checks.",
        "example": "Comparing Variance of salaries (skewed) across departments before an ANOVA.",
        "realworld_apps": "Robust variance checks in economics, HR analytics, and biomedical datasets with outliers.",
    },
    "cochran_c": {
        "name": "Cochran's C Test (Outlier Variance)",
        "test_id": "cochran_c",
        "explanation": (
            "Flags a group whose variance is **disproportionately large** relative to the "
            "other groups in balanced designs. $H_0$: the largest variance is not an outlier "
            "relative to the pooled dispersion. Requires **equal group sizes**."
        ),
        "formula": (
            "$$ C = \\frac{s_{\\max}^2}{\\sum_{i=1}^{k} s_i^2} $$\n\n"
            "the ratio of the largest group variance to the sum of all group variances."
        ),
        "decision_rules": (
            "A large :orange[$C > 1/k$] indicates one group dominates the variance structure; "
            "a critical-value comparison decides significance."
        ),
        "core_assumptions": (
            "- Balanced design — **equal $n$ in every group**.\n"
            "- Normal populations (variance ratio interpretation)."
        ),
        "interpretation": (
            "Primarily a *screening* tool for heterogeneous variances in balanced designs; "
            "a flagged group suggests that group's spread drives heteroscedasticity."
        ),
        "example": "A plant trial with 4 equal-size fertilizer plots checks whether one plot's yield variance dwarfs the others.",
        "realworld_apps": "Variance outlier spotting in balanced experimental designs and inter-laboratory comparability studies.",
    },
    "breusch_pagan": {
        "name": "Breusch-Pagan Test (Heteroscedasticity)",
        "test_id": "breusch_pagan",
        "explanation": (
            "Tests whether the **variance of regression residuals depends on the predictors**, "
            "i.e. heteroscedasticity. It regresses squared residuals on the predictors. "
            "$H_0$: residuals are homoscedastic (constant variance)."
        ),
        "formula": (
            "$$ LM = n \\cdot R^2 \\quad \\text{from the auxiliary regression} \\quad "
            "\\hat{e}_i^2 \\sim X $$\n\n"
            "Under $H_0$, $LM \\sim \\chi^2_{k}$ (with $k$ = number of predictors)."
        ),
        "decision_rules": (
            "- Reject $H_0$ (heteroscedasticity present) when :orange[$p < \\alpha$].\n"
            "- Remedy: robust (HC) standard errors or weighted least squares."
        ),
        "core_assumptions": "Based on OLS residuals; the auxiliary regression itself assumes linear dependence (White's test is more general).",
        "interpretation": (
            "Heteroscedastic residuals bias standard errors and hence p-values and confidence "
            "intervals, even though coefficients stay unbiased."
        ),
        "example": "An economist models house prices and finds residual spread grows with price level — Breusch-Pagan confirms it.",
        "realworld_apps": "Everywhere OLS is applied: econometrics, environmental modelling, and finance.",
    },
    "white_test": {
        "name": "White's Test (Heteroscedasticity)",
        "test_id": "white_test",
        "explanation": (
            "A **general** test for heteroscedasticity that regresses squared residuals on the "
            "predictors, their squares, and cross-products — catching non-linear dependence of "
            "error variance without assuming a specific form. $H_0$: homoscedasticity."
        ),
        "formula": (
            "$$ LM = n \\cdot R^2 \\quad \\text{from} \\quad \\hat{e}_i^2 \\sim X, X^2, X_i X_j $$\n\n"
            "$LM \\sim \\chi^2_{q}$, with $q$ the number of auxiliary regressors."
        ),
        "decision_rules": (
            "- Reject $H_0$ (heteroscedasticity) when :orange[$p < \\alpha$].\n"
            "- Use Huber-White (robust) standard errors if rejected."
        ),
        "core_assumptions": "Only requires OLS residuals; more flexible than Breusch-Pagan regarding functional form.",
        "interpretation": (
            "A significant result flags residual variance that varies with the covariates in "
            "any (linear or non-linear) way. In large samples it can over-reject, so pair with "
            "residual-vs-fitted plots."
        ),
        "example": "A policy analyst checks heteroscedasticity in a cross-country growth regression with many covariates.",
        "realworld_apps": "Cross-sectional econometrics, finance asset-pricing models, any OLS with observational data.",
    },

    # ───────────────────────── Independence / Autocorrelation ─────────────────────────
    "durbin_watson": {
        "name": "Durbin-Watson Test (Autocorrelation)",
        "test_id": "durbin_watson",
        "explanation": (
            "Detects **first-order autocorrelation** in regression residuals. Values near 2 "
            "suggest independence; far below 2 positive autocorrelation, far above negative. "
            "$H_0$: no first-order autocorrelation."
        ),
        "formula": (
            "$$ d = \\frac{\\sum_{t=2}^{T} (e_t - e_{t-1})^2}{\\sum_{t=1}^{T} e_t^2} $$\n\n"
            "where :orange[$e_t$] are OLS residuals in observation order."
        ),
        "decision_rules": (
            "- :orange[$d < 1.5$] → possible **positive** autocorrelation.\n"
            "- :orange[$d > 2.5$] → possible **negative** autocorrelation.\n"
            "- :orange[$1.5 \\leq d \\leq 2.5$] → residuals appear independent."
        ),
        "core_assumptions": (
            "- Regression residuals from an OLS model (with constant).\n"
            "- Test is for lag-1 dependence only; use Breusch-Godfrey for higher orders."
        ),
        "interpretation": (
            "Autocorrelated residuals inflate the apparent precision of coefficients — "
            "fix via lagged variables, differencing, or HAC standard errors."
        ),
        "example": "A time-series sales model has d = 0.9, indicating residuals still carry trend — the analyst adds a lagged term.",
        "realworld_apps": "Time-series regression, econometrics, and any longitudinal OLS modelling.",
    },
    "ljung_box": {
        "name": "Ljung-Box Test (Autocorrelation)",
        "test_id": "ljung_box",
        "explanation": (
            "Tests whether a univariate time series has autocorrelation **up to a given lag** "
            "(default 10). Widely used to check whether model residuals still contain "
            "correlation. $H_0$: the series is white noise through lag $m$."
        ),
        "formula": (
            "$$ Q = n(n+2)\\sum_{k=1}^{m} \\frac{\\hat{\\rho}_k^2}{n - k} $$\n\n"
            "with :orange[$\\hat{\\rho}_k$] the sample autocorrelations and :orange[$m$] lags; "
            "$Q \\sim \\chi^2_m$ under $H_0$."
        ),
        "decision_rules": (
            "- Reject $H_0$ (autocorrelation present) when :orange[$p < \\alpha$].\n"
            "- Non-significant result ⇒ residuals behave like white noise."
        ),
        "core_assumptions": "Stationary (or suitably modelled) series; residual-based use requires the model to be appropriate.",
        "interpretation": (
            "After fitting ARIMA/forecasting models, a non-significant Ljung-Box on residuals "
            "supports model adequacy; rejection indicates remaining temporal structure."
        ),
        "example": "After fitting an AR(2) model to weekly demand, Ljung-Box (lag 10) gives p = 0.31 — residuals are adequate.",
        "realworld_apps": "ARIMA diagnostics, forecasting validation, econometric residual checks.",
    },
    "breusch_godfrey": {
        "name": "Breusch-Godfrey Test (Serial Correlation)",
        "test_id": "breusch_godfrey",
        "explanation": (
            "General test for **autocorrelation of any order** (default up to lag 2) in "
            "regression residuals, an extension of the Durbin-Watson idea. "
            "$H_0$: no serial correlation up to the specified lags."
        ),
        "formula": (
            "$$ LM = (n - p)\\,R^2 \\quad \\text{from regressing } e_t \\text{ on } X \\text{ and } e_{t-1},\\dots,e_{t-p} $$\n\n"
            "$LM \\sim \\chi^2_{p}$ under $H_0$."
        ),
        "decision_rules": (
            "- Reject $H_0$ (serial correlation) when :orange[$p < \\alpha$].\n"
            "- Higher-order lags than DW ⇒ suitable when DW is inconclusive."
        ),
        "core_assumptions": "Exogenous predictors; check residual autocorrelation for orders above the lag choice.",
        "interpretation": (
            "Detects lagged residual dependence even when DW is inconclusive — leading to the "
            "same remedies (lagged DV, HAC errors) as DW."
        ),
        "example": "A macro model finds DW = 1.72 (inconclusive); Breusch-Godfrey lag 2 confirms no serial correlation (p = 0.21).",
        "realworld_apps": "Time-series and econometric regression diagnostics where lagged dependence is suspected.",
    },
    "von_neumann": {
        "name": "von Neumann Ratio Test (Randomness)",
        "test_id": "von_neumann",
        "explanation": (
            "Tests whether a sequence's successive differences indicate **randomness** "
            "(no serial dependence). $H_0$: the sequence is random. Rejection suggests "
            "trends, cycles, or smoothing in observation order."
        ),
        "formula": (
            "$$ V = \\frac{\\sum_{t=2}^{n}(x_t - x_{t-1})^2}{\\sum_{t=1}^{n}(x_t - \\bar{x})^2} $$\n\n"
            "with mean 2 and variance $4(n-2)/(n^2-1)$ under randomness; $z = (V-2)/\\sqrt{Var}$."
        ),
        "decision_rules": (
            "- Reject $H_0$ (not random) when :orange[$p < \\alpha$].\n"
            "- $V \\to 0$ ⇒ strong positive serial correlation."
        ),
        "core_assumptions": "Ordered observations; interval-scaled data.",
        "interpretation": (
            "A significant ratio means observations are not independent in sequence — check "
            "for time trends or ordering effects before treating them as independent."
        ),
        "example": "A clinical lab tests whether daily QC values fluctuate randomly around target rather than drifting.",
        "realworld_apps": "Quality-control charts, randomization checks, audit sequences.",
    },

    # ───────────────────────── Linearity ─────────────────────────
    "rainbow_test": {
        "name": "Rainbow Test (Linearity)",
        "test_id": "rainbow_test",
        "explanation": (
            "Checks the **linearity of a regression relationship** by comparing the fit of a "
            "model on all observations vs. only the central (middle) portion. If the middle "
            "fits much better, the full sample hides non-linearity. $H_0$: the linear model is "
            "adequate."
        ),
        "formula": (
            "$$ F = \\frac{(RSS_{full} - RSS_{centre})/df_1}{RSS_{centre}/df_2} $$\n\n"
            "where $df_1 = n - n_c$, $df_2 = n_c - 2k$, with $n_c$ centre points and $k$ parameters."
        ),
        "decision_rules": (
            "- Reject $H_0$ (possible non-linearity) when :orange[$p < \\alpha$].\n"
            "- Non-significant ⇒ a straight-line relationship is adequate."
        ),
        "core_assumptions": "Standard OLS assumptions on the full and centre regressions.",
        "interpretation": (
            "Significant result suggests curvature at the extremes — consider polynomial or "
            "spline terms. Always view the scatter + fitted line alongside the test."
        ),
        "example": "A sales-vs-advertising scatter looks linear in the middle but bends at extremes — Rainbow test flags non-linearity.",
        "realworld_apps": "Regression specification checks in econometrics and market research.",
    },
    "reset_test": {
        "name": "Ramsey RESET Test (Specification)",
        "test_id": "reset_test",
        "explanation": (
            "Detects **omitted non-linear terms or mis-specification** by re-running the "
            "regression with powers of the fitted values, then testing whether they add "
            "explanatory power. $H_0$: no omitted higher-order terms — the linear model is "
            "well specified."
        ),
        "formula": (
            "$$ \\text{RESET adds } \\hat{y}^2, \\hat{y}^3 \\text{ to } y = X\\beta + u $$ "
            "and tests their joint significance with an $F$-test."
        ),
        "decision_rules": (
            "- Reject $H_0$ (mis-specified model) when :orange[$p < \\alpha$].\n"
            "- Suggests adding non-linear terms, interactions, or transforming variables."
        ),
        "core_assumptions": "OLS model with constant; reasonably large sample.",
        "interpretation": (
            "A significant RESET means the conditional mean is not linear in the current "
            "regressors — an invitation to improve the specification rather than a fix."
        ),
        "example": "A wage regression on education/experience fails RESET (p = 0.008) — the analyst adds experience².",
        "realworld_apps": "Model-specification testing in labour economics, finance, and applied econometrics.",
    },
    "chow_test": {
        "name": "Chow Test (Structural Break)",
        "test_id": "chow_test",
        "explanation": (
            "Tests whether the coefficients of a regression **change at a known break point** "
            "by comparing a pooled model against separate models estimated on each segment. "
            "$H_0$: the same coefficients hold across the break."
        ),
        "formula": (
            "$$ F = \\frac{(RSS_{pooled} - (RSS_1 + RSS_2))/k}{(RSS_1 + RSS_2)/(n - 2k)} $$\n\n"
            "with $k$ parameters and $n$ total observations."
        ),
        "decision_rules": (
            "Reject $H_0$ (structural break present) when :orange[$p < \\alpha$] — the "
            "relationship differs before vs. after the break fraction (default 0.5)."
        ),
        "core_assumptions": "Break point chosen *a priori* (not data-snooped); OLS assumptions hold in each segment.",
        "interpretation": (
            "A significant Chow test supports regime change — split the sample or add "
            "an interaction with the period indicator."
        ),
        "example": "Testing whether a marketing campaign changed the price–demand relationship at month 24.",
        "realworld_apps": "Policy evaluation, structural-change analysis in macro time series.",
    },

    # ───────────────────────── Multicollinearity ─────────────────────────
    "vif": {
        "name": "Variance Inflation Factor (Multicollinearity)",
        "test_id": "vif",
        "explanation": (
            "Quantifies how much each predictor's variance is inflated by collinearity with "
            "the other predictors. $VIF_j = 1/(1 - R_j^2)$, where $R_j^2$ is from regressing "
            "predictor $j$ on all others. $H_0$ (implicit): predictor $j$ is not linearly "
            "explained by the rest."
        ),
        "formula": (
            "$$ VIF_j = \\frac{1}{1 - R_j^2}, \\qquad \\text{Tolerance}_j = 1 - R_j^2 = \\frac{1}{VIF_j} $$"
        ),
        "decision_rules": (
            "- :orange[$VIF \\leq 5$] → no concern.\n"
            "- :orange[$VIF > 5$] → moderate multicollinearity.\n"
            "- :orange[$VIF > 10$] → severe; investigate dropping / combining predictors."
        ),
        "core_assumptions": "Predictors entered together; at least 2 predictors; complete cases.",
        "interpretation": (
            "High VIF inflates standard errors and destabilizes coefficient estimates even "
            "though the model's overall fit is unaffected — a red flag for interpretation, "
            "not prediction."
        ),
        "example": "Income and socioeconomic status both enter a health model with VIFs > 12 — the analyst keeps one.",
        "realworld_apps": "Standard OLS/logistic regression screening in social science and epidemiology.",
    },
    "condition_index": {
        "name": "Condition Index (Multicollinearity)",
        "test_id": "condition_index",
        "explanation": (
            "Uses the singular values of the design matrix (with an intercept) to measure "
            "collinearity *as a whole*. The condition number is the ratio of the largest to "
            "smallest singular value. $H_0$ (implicit): no near-dependencies among columns."
        ),
        "formula": (
            "$$ \\kappa = \\sqrt{\\frac{\\lambda_{\\max}}{\\lambda_{\\min}}} $$\n\n"
            "($\\lambda$ = eigenvalues of $X'X$). Condition numbers above the thresholds signal "
            "near-linear dependencies."
        ),
        "decision_rules": (
            "- :orange[$\\kappa \\leq 30$] → no concern.\n"
            "- :orange[$30 < \\kappa \\leq 100$] → moderate.\n"
            "- :orange[$\\kappa > 100$] → severe multicollinearity."
        ),
        "core_assumptions": "Design matrix (constant + predictors) well-conditioned to interpret the index.",
        "interpretation": (
            "Complements VIF by flagging *combinations* of variables (and the constant) that "
            "are near-dependent, even when pairwise correlations are modest."
        ),
        "example": "Three demographic predictors are individually weakly correlated but jointly drive condition number to 140.",
        "realworld_apps": "Regression diagnostics in econometrics and any model where the intercept matters.",
    },

    # ───────────────────────── Outliers / Data Screening ─────────────────────────
    "grubbs": {
        "name": "Grubbs' Test (Outlier Detection)",
        "test_id": "grubbs",
        "explanation": (
            "Detects a **single outlier** in a univariate sample by comparing the largest "
            "absolute deviation from the mean with a critical value derived from the "
            "$t$-distribution. $H_0$: there are no outliers."
        ),
        "formula": (
            "$$ G = \\frac{\\max_i |x_i - \\bar{x}|}{s}, \\qquad G_{crit} = "
            "\\frac{n-1}{\\sqrt{n}}\\sqrt{\\frac{t^2_{\\alpha/(2n),\\,n-2}}{n-2 + t^2_{\\alpha/(2n),\\,n-2}}} $$"
        ),
        "decision_rules": (
            "- Outlier detected when :orange[$G > G_{crit}$] ($p < \\alpha$).\n"
            "- Screens **one** extreme value per run — use Rosner for several."
        ),
        "core_assumptions": "Approximately normal data; small-to-moderate $n$; detects one outlier at a time.",
        "interpretation": (
            "Flags the most extreme observation. Removing flagged points is a judgement call: "
            "verify plausibility and re-run after removal (masking can hide further outliers)."
        ),
        "example": "Screening 30 lab replicates, Grubbs flags a single pipetting-error value far from the rest.",
        "realworld_apps": "LAB QA/QC, assay validation, any univariate screen before trusting summary statistics.",
    },
    "rosner": {
        "name": "Rosner's Test (Multiple Outliers)",
        "test_id": "rosner",
        "explanation": (
            "The Generalized Extreme Studentized Deviate test detects **several outliers** "
            "at once by iteratively removing the most extreme value and re-testing, up to a "
            "maximum number (default 3). $H_0$: no outliers exist among the tested extremes."
        ),
        "formula": (
            "Iteration $i$: $R_i = \\max|x - \\bar{x}|\\,/\\,s$ with critical "
            "$$ \\lambda_i = \\frac{(n_i - i - 1)\\,t_{\\alpha/(n-i),\\,n-i-1}}{\\sqrt{(n_i-i-1+"
            "t^2)\\,(n_i-i)}} $$"
        ),
        "decision_rules": (
            "An iteration is significant when :orange[$R_i > \\lambda_i$]; the number of "
            "significant iterations is the detected outlier count."
        ),
        "core_assumptions": (
            "- Roughly normal data.\n"
            "- Choose :orange[$k$] (max outliers) at least as large as the likely count — "
            "too small a $k$ can miss outliers."
        ),
        "interpretation": (
            "Each significant iteration removes one value, so the final count is the estimated "
            "outlier number — overcoming the masking problem that affects single-outlier tests."
        ),
        "example": "Screening blood-glucose results across 60 patients where two values clearly exceed the rest.",
        "realworld_apps": "Clinical-lab data cleaning, environmental-metric screening, and assay QC with occasional gross errors.",
    },
    "mahalanobis": {
        "name": "Mahalanobis Distance (Multivariate Outliers)",
        "test_id": "mahalanobis",
        "explanation": (
            "Detects **multivariate outliers** by measuring each case's distance from the "
            "multivariate centroid, scaled by the covariance structure (so it accounts for "
            "correlations between variables). $H_0$: the case is not an outlier."
        ),
        "formula": (
            "$$ D_i^2 = (\\mathbf{x}_i - \\bar{\\mathbf{x}})'\\,\\Sigma^{-1}\\,(\\mathbf{x}_i - \\bar{\\mathbf{x}}) $$\n\n"
            "Under normality $D_i^2 \\sim \\chi^2_p$; Bonferroni-corrected $p$-values flag outliers."
        ),
        "decision_rules": (
            "Flag as outlier when the Bonferroni-corrected :orange[$p < \\alpha$]\n"
            "(i.e. :orange[$p_i < \\alpha/n$])."
        ),
        "core_assumptions": (
            "- At least 2 numeric variables; :orange[$n > p + 5$].\n"
            "- Interpretation is cleanest when the joint distribution is (roughly) normal."
        ),
        "interpretation": (
            "An extreme $D^2$ is genuinely distant once correlation is accounted for — e.g. two "
            "variables individually normal but jointly implausible. Use it before MANOVA / "
            "multiple regression."
        ),
        "example": "Before MANOVA, a case with normal-height but impossible weight-for-height shows huge Mahalanobis distance.",
        "realworld_apps": "MANOVA/regression pre-screening, fraud or error flagging in multivariate quality data.",
    },
    "iqr_outliers": {
        "name": "IQR Method (Outlier Detection)",
        "test_id": "iqr_outliers",
        "explanation": (
            "A distribution-free screening rule: points beyond $1.5 \\times$ the inter-quartile "
            "range (IQR) from the quartiles are *mild* outliers; beyond $3 \\times$ IQR they "
            "are *extreme*. Fast and assumption-light. No hypothesis is formally tested."
        ),
        "formula": (
            "$$ \\text{Lower fence} = Q_1 - 1.5\\cdot IQR, \\quad \\text{Upper fence} = Q_3 + 1.5\\cdot IQR $$\n\n"
            "with $IQR = Q_3 - Q_1$; extreme fences use the $3.0$ multiplier."
        ),
        "decision_rules": (
            "- Below lower / above upper fence → **mild** outlier.\n"
            "- Beyond $3\\cdot IQR$ fences → **extreme** outlier."
        ),
        "core_assumptions": "Interval-scaled numeric data; no normality required.",
        "interpretation": (
            "The standard boxplot rule. Because it uses quartiles it is robust to heavy tails; "
            "compare with the boxplot to judge whether flagged values are plausible data or errors."
        ),
        "example": "Income data are right-skewed; IQR flags the few top-0.1% salaries as extreme outliers.",
        "realworld_apps": "Everyday data cleaning in analytics dashboards, finance, and exploratory screening.",
    },

    # ───────────────────────── Influence ─────────────────────────
    "cooks_distance": {
        "name": "Cook's Distance (Influential Points)",
        "test_id": "cooks_distance",
        "explanation": (
            "Measures how much each observation **changes the fitted regression coefficients** "
            "when removed. Combines leverage (extremeness of $X$) with residual size — a case "
            "that is both distant and poorly fitted drives the model. No formal hypothesis; use "
            "an empirical threshold."
        ),
        "formula": (
            "$$ D_i = \\frac{e_i^2}{k\\,s^2}\\cdot\\frac{h_{ii}}{(1 - h_{ii})^2} $$\n\n"
            "with residual $e_i$, hat value $h_{ii}$, $k$ parameters, and MSE $s^2$."
        ),
        "decision_rules": "Flag observations with :orange[$D_i > 4/n$] as influential.",
        "core_assumptions": "OLS regression with 1+ predictors; $n > k$.",
        "interpretation": (
            "Influential points are worth inspecting: a coding error or a genuinely rare case. "
            "Removing them should be justified; also note $D_i > 1$ is a classic strong "
            "influence threshold."
        ),
        "example": "In a salary model one veteran's Cook's $D = 0.35$ vs 4/n = 0.08 — a re-check reveals a miskeyed salary.",
        "realworld_apps": "Regression-model auditing in HR analytics, medicine, and finance.",
    },
    "dffits": {
        "name": "DFFITS (Influential Points)",
        "test_id": "dffits",
        "explanation": (
            "Measures the scaled change in **fitted values** when an observation is deleted, "
            "combining leverage and studentized residual. $H_0$ (implicit): the case is not "
            "influential."
        ),
        "formula": (
            "$$ DFFITS_i = t_i\\,\\sqrt{\\frac{h_{ii}}{1-h_{ii}}} $$\n\n"
            "with studentized residual $t_i$ and hat value $h_{ii}$."
        ),
        "decision_rules": "Flag when :orange[$|DFFITS_i| > 2\\sqrt{k/n}$] ($k$ = parameters incl. constant, $n$ = rows).",
        "core_assumptions": "OLS model; reasonable $n$ relative to $k$.",
        "interpretation": (
            "Sister statistic to Cook's $D$, focusing on fitted-value sensitivity. Similar "
            "actions: verify flagged rows, fit sensitivity analyses with/without them."
        ),
        "example": "A forecasting model's DFFITS flags two extreme ad-campaign weeks that alone move predictions 2 SEs.",
        "realworld_apps": "Model-diagnostics in marketing-mix modelling and credit-risk scoring.",
    },
    "leverage": {
        "name": "Leverage (Influential Points)",
        "test_id": "leverage",
        "explanation": (
            "Measures the **extremeness of a case's predictor values** ($X$ space) via the "
            "diagonal of the hat matrix. High leverage, even with a moderate residual, gives "
            "the case outsized influence. No formal hypothesis — a screening metric."
        ),
        "formula": (
            "$$ h_{ii} = x_i'(X'X)^{-1}x_i, \\qquad 0 \\leq h_{ii} \\leq 1,\\quad \\sum h_{ii} = k $$\n\n"
            "$h_{ii}$ near 1 means the case pins down the fitted value at its $X$."
        ),
        "decision_rules": "Flag cases with :orange[$h_{ii} > 2k/n$] as high-leverage.",
        "core_assumptions": "OLS regression with $k$ parameters including the intercept.",
        "interpretation": (
            "High-leverage points may bend the fitted line even without large residuals — "
            "inspect them and consider whether they belong to the population of interest."
        ),
        "example": "An otherwise well-fitting wage model has one CEO with leverage 10× the 2k/n cutoff.",
        "realworld_apps": "Regression safety checks in compensation studies and survey analysis.",
    },

    # ───────────────────────── Other Diagnostics ─────────────────────────
    "chi2_variance": {
        "name": "χ² Test for Population Variance",
        "test_id": "chi2_variance",
        "explanation": (
            "Tests whether the **population variance equals a hypothesized value** "
            "$\\sigma_0^2$. $H_0$: $\\sigma^2 = \\sigma_0^2$. Useful for target-variance "
            "specifications (e.g. process control)."
        ),
        "formula": (
            "$$ \\chi^2 = \\frac{(n-1)\\,s^2}{\\sigma_0^2} \\sim \\chi^2_{n-1} $$ "
            "with sample variance $s^2$ and hypothesized $\\sigma_0^2$."
        ),
        "decision_rules": (
            "- Two-sided rejection when :orange[$p < \\alpha$].\n"
            "- Also reports the $(1-\\alpha)$ CI for $\\sigma^2$: "
            "$[(n-1)s^2/\\chi^2_{1-\\alpha/2},\\, (n-1)s^2/\\chi^2_{\\alpha/2}]$."
        ),
        "core_assumptions": "**Normal data** — the χ² distribution of the statistic assumes it.",
        "interpretation": (
            "Significant result means observed spread differs from the target; the confidence "
            "interval shows the plausible range of $\\sigma^2$."
        ),
        "example": "A chip manufacturer requires wafer thickness SD ≤ 0.5 μm and tests it formally.",
        "realworld_apps": "Process-capability audits, instrument-precision verification, QC.",
    },
    "mardia": {
        "name": "Mardia's Test (Multivariate Normality)",
        "test_id": "mardia",
        "explanation": (
            "Tests **multivariate normality** through multivariate skewness ($b_{1,p}$) and "
            "kurtosis ($b_{2,p}$). $H_0$: the joint distribution is multivariate normal — "
            "a key assumption before MANOVA / discriminant analysis."
        ),
        "formula": (
            "$$ b_{1,p} = \\frac{1}{n^2}\\sum_{i,j} g_{ij}^3, \\qquad "
            "b_{2,p} = \\frac{1}{n}\\sum_i g_{ii}^2 $$\n\n"
            "based on squared Mahalanobis distances $g_{ij}=\\mathbf{x}_i'\\Sigma^{-1}\\mathbf{x}_j$."
        ),
        "decision_rules": (
            "Reject multivariate normality when either :orange[$p_{\\text{skew}} < \\alpha$] "
            "or :orange[$p_{\\text{kurt}} < \\alpha$]."
        ),
        "core_assumptions": "At least 2 variables; :orange[$n \\geq 20$] recommended.",
        "interpretation": (
            "Skewness departures flag asymmetry, kurtosis departures flag heavy/light tails — "
            "either can invalidate multivariate normal inference."
        ),
        "example": "Before a MANOVA on four biomarkers, Mardia flags kurtosis (p = 0.004) — the team transforms or uses robust MANOVA.",
        "realworld_apps": "Multivariate statistics pre-checks in behavioural and biomedical research.",
    },
    "bartlett_sphericity": {
        "name": "Bartlett's Test of Sphericity",
        "test_id": "bartlett_sphericity",
        "explanation": (
            "Tests whether the correlation matrix is **an identity matrix**. Significant "
            "departure means the variables are sufficiently inter-correlated to make "
            "factor analysis / PCA worthwhile. $H_0$: the correlation matrix equals identity "
            "(variables mutually uncorrelated)."
        ),
        "formula": (
            "$$ \\chi^2 = -\\left(n - 1 - \\frac{2p + 5}{6}\\right)\\ln\\det(R) $$\n\n"
            "with $R$ the correlation matrix, $n$ observations, $p$ variables; under $H_0$ "
            "$\\chi^2 \\sim \\chi^2_{p(p-1)/2}$."
        ),
        "decision_rules": (
            "- Reject $H_0$ (correlations exist — FA appropriate) when :orange[$p < \\alpha$].\n"
            "- Non-significant $\\Rightarrow$ variables are ~independent; factor analysis is likely futile."
        ),
        "core_assumptions": "At least 2 variables; correlations computable (no singular matrix).",
        "interpretation": "A significant test supports that common structure exists; pair it with the KMO measure before extracting factors.",
        "example": "Before running factor analysis on 12 questionnaire items, sphericity is significant (p < 0.001) — items correlate.",
        "realworld_apps": "Psychometrics and survey scale development before EFA/PCA.",
    },
    "kpss": {
        "name": "KPSS Test (Stationarity)",
        "test_id": "kpss",
        "explanation": (
            "Tests the null hypothesis of **trend stationary series** (no unit root). Because "
            "the null is reversed relative to the ADF test, running both tests together provides "
            "a robustness check on stationarity decisions. $H_0$: the series is stationary "
            "around a level (or trend)."
        ),
        "formula": (
            "$$ KPSS = \\frac{\\frac{1}{n^2}\\sum_{t=1}^{n}\\hat{S}_t^2}{\\hat{\\sigma}_\\infty^2} $$\n\n"
            "with $\\hat{S}_t = \\sum_{j=1}^{t} \\hat{e}_j$ partial sums of residuals and "
            "$\\hat{\\sigma}_\\infty^2$ the long-run variance estimate."
        ),
        "decision_rules": (
            "- Reject $H_0$ (not level-stationary) when :orange[$p < \\alpha$] (e.g. p < 0.05).\n"
            "- Compare the statistic to 10%/5%/1% critical values."
        ),
        "core_assumptions": "Time-ordered observations; long-run variance estimated consistently.",
        "interpretation": (
            "Complementary to ADF: KPSS assumes stationarity (reject = non-stationary), ADF "
            "assumes a unit root (reject = stationary). Agreement across both is the common "
            "decision rule."
        ),
        "example": "GDP levels fail KPSS and fail to reject ADF unit root → series is integrated; differences are used instead.",
        "realworld_apps": "Macro time-series modelling, cointegration pre-tests in econometrics.",
    },
    "adf": {
        "name": "Augmented Dickey-Fuller Test (Unit Root)",
        "test_id": "adf",
        "explanation": (
            "Tests whether a time series has a **unit root** (non-stationary). Under $H_0$ the "
            "series is non-stationary; rejecting it supports stationarity — the usual first "
            "step before ARIMA or regression on time-series data."
        ),
        "formula": (
            "$$ \\Delta y_t = \\alpha + \\beta t + \\gamma \\,y_{t-1} + \\sum_{i=1}^{p}\\delta_i \\,\\Delta y_{t-i} + \\varepsilon_t $$\n\n"
            "with $\\gamma = 0$ under $H_0$; the ADF statistic is the $t$-ratio on $\\hat{\\gamma}$."
        ),
        "decision_rules": (
            "- Reject $H_0$ (stationary, no unit root) when :orange[$p < \\alpha$].\n"
            "- Failure to reject ⇒ series needs differencing."
        ),
        "core_assumptions": "Time-ordered observations; lag order auto-selected (AIC here).",
        "interpretation": (
            "Combined with KPSS (null reversed), agreement confirms the stationarity decision. "
            "Autocorrelation can delay rejection — inspect the series plot too."
        ),
        "example": "Quarterly sales fail to reject ADF (p = 0.72) → differenced series is tested and found stationary.",
        "realworld_apps": "Financial time series, macro forecasting, unit-root pre-tests before cointegration.",
    },
    "pettitt": {
        "name": "Pettitt Test (Change Point)",
        "test_id": "pettitt",
        "explanation": (
            "A **non-parametric** test that detects a single change point in the location of "
            "a time series, useful when the break time is unknown. $H_0$: there is no change "
            "point."
        ),
        "formula": (
            "$$ U_{t} = \\sum_{i=1}^{t}\\sum_{j=1}^{t}\\text{sign}(x_t - x_j), \\quad "
            "K = \\max_t |U_t|,\\quad p \\approx 2\\exp\\left(\\frac{-6K^2}{n^3 + n^2}\\right) $$"
        ),
        "decision_rules": (
            "- Reject $H_0$ (change point present) when :orange[$p < \\alpha$]; the "
            "change point is the time maximizing $|U_t|$."
        ),
        "core_assumptions": "Ordered observations; at least a few dozen points for the approximation.",
        "interpretation": "Localizes when the level shifts — useful to detect regime changes, and to segment data for modelling.",
        "example": "River-discharge records show a shift around the opening of an upstream dam; Pettitt dates it precisely.",
        "realworld_apps": "Hydrology, climate series, and quality monitoring for unknown break times.",
    },
    "transformation_explorer": {
        "name": "Data Transformation Explorer",
        "test_id": "transformation_explorer",
        "explanation": (
            "Finds the **optimal power transformation** (Box-Cox for positive data, "
            "Yeo-Johnson otherwise) to reduce skewness toward normality, and quantifies the "
            "improvement via skewness and the Shapiro-Wilk p-value before/after."
        ),
        "formula": (
            "Box-Cox: $\\,y^{(\\lambda)} = \\dfrac{y^{\\lambda} - 1}{\\lambda}\\,(\\lambda\\neq 0)$, "
            "$y^{(0)} = \\ln y$; the optimal $\\lambda$ maximizes the normal log-likelihood. "
            "Yeo-Johnson extends this to non-positive values."
        ),
        "decision_rules": (
            "- A reduction in $|\\text{skewness}|$ (and an improved Shapiro p-value) indicates "
            "the transform helped.\n"
            "- Persistently unchanged skewness → keep the original scale."
        ),
        "core_assumptions": "Numeric variable with $\\geq 10$ non-missing values.",
        "interpretation": (
            "Reports the chosen method, optimal $\\lambda$, and before/after diagnostics so "
            "you can decide whether the transformed scale is worth using in later analyses."
        ),
        "example": "A heavily right-skewed income variable improves from skew 4.1 → 0.2 with a Box-Cox λ ≈ 0.2.",
        "realworld_apps": "Data preparation for parametric methods, skew correction in biomedical and economic variables.",
    },
}