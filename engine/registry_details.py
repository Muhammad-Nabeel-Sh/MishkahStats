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
            "Reject equal variances when :orange[$C > C_{crit}$], where "
            "$C_{crit} = [1 + (k-1)/F_{\\alpha/k}(\\nu, (k-1)\\nu)]^{-1}$ with $\\nu = n - 1$. "
            "($C$ is always at least $1/k$, so $C > 1/k$ alone means nothing.)"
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
            "$$ U_{t} = \\sum_{i=1}^{t}\\sum_{j=t+1}^{n}\\text{sign}(x_i - x_j), \\quad "
            "K = \\max_t |U_t|,\\quad p \\approx \\min\\left(1,\\ 2\\exp\\left(\\frac{-6K^2}{n^3 + n^2}\\right)\\right) $$"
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
            "Box-Cox transform:\n\n"
            "$$ y^{(\\lambda)} = \\dfrac{y^{\\lambda} - 1}{\\lambda}\\quad(\\lambda\\neq 0) $$\n\n"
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

    # ───────────────────────── New tests (Tiers 1–3) ─────────────────────────

    "tolerance": {
        "name": "Tolerance (Multicollinearity)",
        "test_id": "tolerance",
        "explanation": (
            "Tolerance quantifies how much of the variability in a predictor is NOT explained "
            "by the other predictors in a regression model. It is computed as 1 − R²ⱼ, where "
            "R²ⱼ is the R-squared from regressing predictor j on all other predictors. A tolerance "
            "near 0 indicates severe multicollinearity, inflating standard errors and making "
            "coefficient estimates unstable."
        ),
        "formula": (
            "$$ \\text{Tolerance}_j = 1 - R_j^2 $$\n\n"
            "where :orange[$R_j^2$] is the R² from regressing predictor :orange[$j$] on all other predictors. "
            "VIF = 1/Tolerance."
        ),
        "decision_rules": (
            "- Tolerance < 0.10: **severe multicollinearity** — consider removing or combining predictors.\n"
            "- Tolerance < 0.20: **moderate concern** — examine correlations.\n"
            "- Tolerance > 0.20: generally acceptable."
        ),
        "core_assumptions": "Multiple regression with ≥ 2 predictors; linear relationships among predictors.",
        "interpretation": (
            "Low tolerance indicates redundancy — the predictor's information is already captured "
            "by others. This does not affect model prediction but destabilizes individual coefficient interpretation."
        ),
        "example": "A house price model with square footage and bedrooms (r = 0.85) yields tolerance = 0.15 for bedrooms.",
        "realworld_apps": "Econometrics, medical research, marketing models — anywhere multicollinearity threatens coefficient interpretability.",
    },

    "dfbetas": {
        "name": "DFBETAs (Influential Points)",
        "test_id": "dfbetas",
        "explanation": (
            "DFBETAs measure how much each coefficient changes when a specific observation is removed. "
            "For observation i and coefficient j: DFBETAᵢⱼ = (β̂ⱼ − β̂ⱼ₍₋ᵢ₎) / SE(β̂ⱼ₍₋ᵢ₎). "
            "Large absolute DFBETAs indicate influential points that disproportionately affect specific coefficients."
        ),
        "formula": (
            "$$ \\text{DFBETA}_{ij} = \\frac{\\hat{\\beta}_j - \\hat{\\beta}_{j(-i)}}{\\text{SE}(\\hat{\\beta}_{j(-i)})} $$"
        ),
        "decision_rules": (
            "- |DFBETAᵢⱼ| > 2/√n: observation i is influential on coefficient j.\n"
            "- Plot DFBETAs vs. observation index to identify patterns."
        ),
        "core_assumptions": "Regression model; adequate sample size for the 2/√n threshold.",
        "interpretation": (
            "Each DFBETA tells you how many standard errors the coefficient shifts when a case is removed. "
            "Values exceeding the threshold warrant investigation — the point may be a data entry error or genuinely unusual."
        ),
        "example": "In a 50-patient study, one patient has |DFBETA| = 2.1 for the treatment coefficient (threshold ≈ 0.28).",
        "realworld_apps": "Clinical trials, econometrics, quality control, social science — detecting influential observations in regression.",
    },

    "sem_mdc": {
        "name": "SEM & MDC (Measurement Error)",
        "test_id": "sem_mdc",
        "explanation": (
            "The Standard Error of Measurement (SEM) quantifies individual test score precision. "
            "The Minimal Detectable Change (MDC) is the smallest change score that can be considered "
            "real (not due to measurement error) at a given confidence level."
        ),
        "formula": (
            "$$ \\text{SEM} = SD \\times \\sqrt{1 - \\text{ICC}} $$\n"
            "$$ \\text{MDC}_{95\\%} = 1.96 \\times \\sqrt{2} \\times \\text{SEM} $$"
        ),
        "decision_rules": (
            "- MDC₉₅ is the smallest change that exceeds measurement error with 95% confidence; it is not the MCID (the smallest change patients find important).\n"
            "- If change score > MDC₉₅, the change is likely real.\n"
            "- Compare MDC to MCID to assess clinical utility."
        ),
        "core_assumptions": "Continuous measurement; test-retest design to estimate ICC; normally distributed scores.",
        "interpretation": (
            "SEM expresses typical error in a single measurement. MDC translates this into a decision rule: "
            "changes smaller than MDC are indistinguishable from noise."
        ),
        "example": "Cognitive test: SD = 15, ICC = 0.85 → SEM = 5.81, MDC₉₅ = 16.13 points.",
        "realworld_apps": "Physical therapy, neuropsychology, education, quality control — interpreting individual change scores.",
    },

    "prediction_interval": {
        "name": "Prediction Interval",
        "test_id": "prediction_interval",
        "explanation": (
            "A prediction interval gives the range within which a new, individual observation is expected "
            "to fall with a specified probability. Unlike a CI (mean response), a PI accounts for both "
            "model parameter uncertainty AND residual variance of individual observations."
        ),
        "formula": (
            "$$ \\hat{y}_0 \\pm t_{\\alpha/2, n-2} \\cdot s_e \\cdot \\sqrt{1 + \\frac{1}{n} + \\frac{(x_0 - \\bar{x})^2}{S_{xx}}} $$"
        ),
        "decision_rules": (
            "- PI is always wider than a CI — this reflects individual variability.\n"
            "- Compare PI width to the practical importance of the outcome.\n"
            "- Narrow PI = good predictive accuracy."
        ),
        "core_assumptions": "Simple linear regression; linearity, independence, homoscedasticity, normal residuals.",
        "interpretation": (
            "A 95% PI means 95% of future individual observations will fall within this range. "
            "It is the appropriate interval for forecasting a single new case."
        ),
        "example": "Weight prediction: ŷ = 90 kg, 95% PI = [79.8, 100.2] kg for a new person.",
        "realworld_apps": "Clinical prediction, manufacturing, finance, environmental science — forecasting individual outcomes.",
    },

    "non_inferiority": {
        "name": "Non-Inferiority Test",
        "test_id": "non_inferiority",
        "explanation": (
            "A non-inferiority test determines whether a new treatment is not worse than an existing "
            "treatment by more than a pre-specified margin (δ). Commonly used when the new treatment "
            "has other advantages (lower cost, fewer side effects)."
        ),
        "formula": (
            "$$ H_0: \\mu_T - \\mu_R \\leq -\\delta \\quad H_a: \\mu_T - \\mu_R > -\\delta $$\n"
            "$$ z = \\frac{(\\bar{x}_T - \\bar{x}_R) + \\delta}{\\text{SE}} $$"
        ),
        "decision_rules": (
            "- Reject H₀ (non-inferiority) if the lower bound of the CI > −δ.\n"
            "- The margin δ must be pre-specified and clinically justified."
        ),
        "core_assumptions": "Two independent groups; continuous outcome; pre-specified non-inferiority margin; assay sensitivity.",
        "interpretation": (
            "Non-inferiority means the new treatment is not unacceptably worse — it may be slightly worse, "
            "slightly better, or equivalent, as long as the degradation is within δ."
        ),
        "example": "Generic drug vs. branded: 95% CI for difference is [−3.2, 4.1] mmHg, margin δ = 5 → non-inferior.",
        "realworld_apps": "Generic drug approval, vaccine trials, surgical techniques, antibiotic trials.",
    },

    "mixed_anova": {
        "name": "Mixed ANOVA (Between × Within)",
        "test_id": "mixed_anova",
        "explanation": (
            "Mixed ANOVA tests the effects of both a between-subjects factor and a within-subjects "
            "(repeated measures) factor, plus their interaction. The interaction tests whether the "
            "within-subjects change pattern differs across groups."
        ),
        "formula": (
            "**Model**:\n\n"
            "$$ Y_{ijk} = \\mu + \\alpha_i + \\pi_{k(i)} + \\beta_j + (\\alpha\\beta)_{ij} + \\epsilon_{ijk} $$\n\n"
            "where :orange[$\\alpha_i$] is the between factor, :orange[$\\beta_j$] is the within factor, "
            "and :orange[$(\\alpha\\beta)_{ij}$] is the interaction."
        ),
        "decision_rules": (
            "- **Interaction (Group × Time)**: If p < α, examine simple effects.\n"
            "- **Main effect of Group**: Groups differ averaged over time.\n"
            "- **Main effect of Time**: Scores change over time averaged across groups.\n"
            "- Use Greenhouse-Geisser correction if sphericity is violated."
        ),
        "core_assumptions": "Normality; sphericity (test with Mauchly's); homogeneity of covariance matrices.",
        "interpretation": (
            "The interaction is the most important effect — it tells you whether treatment groups "
            "differ in how they change over time. If significant, main effects alone are misleading."
        ),
        "example": "Clinical trial: 3 drug groups × 3 time points. Drug × Time interaction p = 0.003 → drugs differ in trajectory.",
        "realworld_apps": "Clinical trials, psychology, education, sports science — any mixed design with groups and repeated measures.",
    },

    "polynomial_regression": {
        "name": "Polynomial Regression",
        "test_id": "polynomial_regression",
        "explanation": (
            "Polynomial regression adds higher-order terms (x², x³) to model nonlinear relationships "
            "between a continuous predictor and outcome. It remains a linear model in the parameters — "
            "only the predictors are transformed."
        ),
        "formula": (
            "$$ \\hat{y} = \\beta_0 + \\beta_1 x + \\beta_2 x^2 + \\cdots + \\beta_p x^p $$"
        ),
        "decision_rules": (
            "- Test each polynomial term's significance (t-test for β₂, β₃, etc.).\n"
            "- Use the highest significant degree, preferring parsimony.\n"
            "- Compare models with ANOVA F-test or AIC/BIC."
        ),
        "core_assumptions": "Continuous predictor and outcome; linearity in parameters; independent, homoscedastic, normal residuals.",
        "interpretation": (
            "A significant β₂ indicates curvature. The turning point of a quadratic is at x* = −β₁/(2β₂). "
            "Higher degrees allow more inflection points but risk overfitting."
        ),
        "example": "Enzyme activity vs. temperature: quadratic (β₂ < 0) captures the inverted-U shape.",
        "realworld_apps": "Dose-response modeling, growth curves, economics, environmental science, engineering calibration.",
    },

    "mauchly_sphericity": {
        "name": "Mauchly's Test of Sphericity",
        "test_id": "mauchly_sphericity",
        "explanation": (
            "Mauchly's test checks the sphericity assumption for repeated-measures ANOVA. Sphericity "
            "means the variances of all pairwise differences between within-subjects levels are equal. "
            "Violation inflates Type I error for the within-subjects F-test."
        ),
        "formula": (
            "$$ W = \\frac{\\det(\\mathbf{S})}{\\left(\\frac{\\text{tr}(\\mathbf{S})}{p}\\right)^p} $$\n\n"
            "**Greenhouse-Geisser epsilon**: $\\hat{\\varepsilon} = \\frac{\\text{tr}(\\mathbf{S})^2}{p \\cdot \\text{tr}(\\mathbf{S}^2)}$"
        ),
        "decision_rules": (
            "- If p < 0.05, reject sphericity — apply GG or HF correction.\n"
            "- If ε < 0.75, use the Greenhouse-Geisser correction; if ε ≥ 0.75, use Huynh-Feldt (GG is too conservative there).\n"
            "- Report which correction was used."
        ),
        "core_assumptions": "Repeated-measures design with ≥ 3 within-subjects levels; multivariate normality.",
        "interpretation": (
            "Sphericity is the repeated-measures equivalent of homogeneity of variance. When violated, "
            "the F-test becomes too liberal. The GG correction adjusts degrees of freedom."
        ),
        "example": "4 time points: Mauchly's W = 0.62, p < .001, ε = 0.71 → use GG correction.",
        "realworld_apps": "Any repeated-measures ANOVA — clinical trials, neuroscience, psychology.",
    },

    "calibration": {
        "name": "Calibration Assessment",
        "test_id": "calibration",
        "explanation": (
            "Calibration assessment evaluates whether a prediction model's predicted probabilities "
            "match the observed event rates. A well-calibrated model produces predicted probabilities "
            "that are reliable — e.g., among patients with predicted 30% risk, ~30% experience the event."
        ),
        "formula": (
            "**Calibration slope** from logistic regression:\n\n"
            "$$ \\text{logit}(P) = a + b \\cdot \\text{LP} $$\n\n"
            "Ideal: :orange[$a = 0, b = 1$].\n\n"
            "**Hosmer-Lemeshow**:\n\n$$ \\chi^2_{HL} = \\sum_{g=1}^{G} \\frac{(O_g - E_g)^2}{E_g(1 - E_g/n_g)} $$"
        ),
        "decision_rules": (
            "- Calibration slope = 1: perfect calibration.\n"
            "- Slope < 1: model is overfitted.\n"
            "- Slope > 1: model is underfitted.\n"
            "- HL p > 0.05: fail to reject perfect calibration."
        ),
        "core_assumptions": "Binary outcome; predicted probabilities from a model; adequate sample size (≥200 events).",
        "interpretation": (
            "Calibration is distinct from discrimination (AUC). A model can have excellent AUC but poor calibration. "
            "For clinical decision-making, calibration is often more important."
        ),
        "example": "Cardiovascular risk model: calibration slope = 0.95, HL p = 0.34 → good calibration.",
        "realworld_apps": "Clinical risk models, diagnostic tests, machine learning, finance — evaluating probabilistic predictions.",
    },

    "hierarchical_clustering": {
        "name": "Hierarchical Clustering",
        "test_id": "hierarchical_clustering",
        "explanation": (
            "Hierarchical clustering builds a tree (dendrogram) of nested clusters. Agglomerative "
            "(bottom-up) starts with each observation as its own cluster and iteratively merges the "
            "two closest. Ward's method minimizes within-cluster variance at each merge."
        ),
        "formula": (
            "**Ward's linkage**:\n\n$$ \\Delta(A, B) = \\frac{|A| \\cdot |B|}{|A| + |B|} \\cdot \\| \\boldsymbol{\\mu}_A - \\boldsymbol{\\mu}_B \\|^2 $$\n\n"
            "**Euclidean distance**:\n\n$$ d(\\mathbf{x}_i, \\mathbf{x}_j) = \\sqrt{\\sum_{k=1}^{p} (x_{ik} - x_{jk})^2} $$"
        ),
        "decision_rules": (
            "- Large jumps in dendrogram height indicate natural cluster boundaries.\n"
            "- Cophenetic correlation > 0.75: good representation.\n"
            "- Silhouette width average > 0.5: reasonable clustering."
        ),
        "core_assumptions": "Continuous variables; standardized when scales differ; no severe outliers; independent observations.",
        "interpretation": (
            "The dendrogram reveals nested structure. Short vertical lines = similar observations; "
            "long lines = distinct clusters. Cut at different heights for different numbers of clusters."
        ),
        "example": "Customer segmentation: Ward's clustering with dendrogram cut at 4 clusters identifies distinct buyer personas.",
        "realworld_apps": "Biology (phylogenetics), marketing, document clustering, image segmentation, crime analysis.",
    },

    "discriminant_analysis": {
        "name": "Linear Discriminant Analysis",
        "test_id": "discriminant_analysis",
        "explanation": (
            "LDA finds linear combinations of predictors that best separate predefined groups. "
            "It maximizes between-group variance relative to within-group variance, producing "
            "discriminant functions for classification."
        ),
        "formula": (
            "**Discriminant function**:\n\n$$ \\mathbf{w} = \\mathbf{S}_W^{-1} (\\boldsymbol{\\mu}_1 - \\boldsymbol{\\mu}_2) $$\n\n"
            "**Classification**: assign $\\mathbf{x}$ to the group with the largest discriminant score."
        ),
        "decision_rules": (
            "- Cross-validated accuracy is the most honest performance metric.\n"
            "- Examine confusion matrix for false positives vs. false negatives.\n"
            "- If group covariances differ, use QDA instead."
        ),
        "core_assumptions": "Multivariate normality within groups; equal covariance matrices; continuous predictors; independent observations.",
        "interpretation": (
            "The discriminant functions reveal which variables separate groups most effectively. "
            "Group centroids on the discriminant axes show where each group center lies."
        ),
        "example": "Bank classifies loan applicants: 85% training accuracy, 80% cross-validated accuracy.",
        "realworld_apps": "Medical diagnosis, finance (credit scoring), ecology, marketing, forensics.",
    },

    "robust_outliers_mcd": {
        "name": "Robust Outlier Detection (MCD)",
        "test_id": "robust_outliers_mcd",
        "explanation": (
            "The Minimum Covariance Determinant (MCD) finds the subset of h observations whose "
            "covariance matrix has the smallest determinant, providing a robust estimate of location "
            "and scatter resistant to up to 50% outliers."
        ),
        "formula": (
            "**MCD estimator**:\n\n$$ \\hat{\\boldsymbol{\\mu}}_{MCD} = \\frac{1}{h} \\sum_{i \\in H} \\mathbf{x}_i $$\n\n"
            "**Outlier flag**:\n\n$$ (\\mathbf{x}_i - \\hat{\\boldsymbol{\\mu}}_{MCD})^T \\hat{\\boldsymbol{\\Sigma}}_{MCD}^{-1} (\\mathbf{x}_i - \\hat{\\boldsymbol{\\mu}}_{MCD}) > \\chi^2_{p, 1-\\alpha} $$"
        ),
        "decision_rules": (
            "- Observations exceeding the chi-squared threshold are flagged as multivariate outliers.\n"
            "- Compare MCD to standard Mahalanobis — discrepancies indicate masking."
        ),
        "core_assumptions": "Continuous variables; at least 50% clean data; p < n; no perfect multicollinearity.",
        "interpretation": (
            "MCD provides a robust summary, unaffected by outliers. Outliers flagged by MCD but not by standard "
            "Mahalanobis are particularly concerning — they mask other outliers."
        ),
        "example": "Quality control: MCD detects 8 outliers in 100 parts that standard Mahalanobis misses.",
        "realworld_apps": "Quality control, finance, chemometrics, anomaly detection.",
    },

    "bootstrap_ci": {
        "name": "Bootstrap Confidence Intervals",
        "test_id": "bootstrap_ci",
        "explanation": (
            "Bootstrap CIs estimate the sampling distribution of a statistic by resampling with "
            "replacement. The percentile method takes the α/2 and 1−α/2 quantiles of the bootstrap "
            "distribution as CI bounds — no distributional assumptions required."
        ),
        "formula": (
            "**Percentile CI**:\n\n$$ [\\hat{\\theta}^{*}_{(\\alpha/2)}, \\hat{\\theta}^{*}_{(1-\\alpha/2)}] $$\n\n"
            "**Procedure**: draw B bootstrap samples, compute statistic on each, take quantiles."
        ),
        "decision_rules": (
            "- B ≥ 1000 for stable percentiles; B ≥ 2000 for BCa.\n"
            "- Check bootstrap distribution for skewness — use BCa if skewed.\n"
            "- Compare to parametric CI if available."
        ),
        "core_assumptions": "Representative sample; independent observations; sufficient sample size (n ≥ 20).",
        "interpretation": (
            "Distribution-free: no assumptions about the population shape. Especially valuable for "
            "statistics (medians, quantiles, ratios) whose sampling distributions are unknown."
        ),
        "example": "Median income: bootstrap 95% CI = [$47,500, $56,800] from 200 households.",
        "realworld_apps": "Any statistic, small samples, skewed data, model comparison, medicine.",
    },

    "permutation_test": {
        "name": "General Permutation Test",
        "test_id": "permutation_test",
        "explanation": (
            "A permutation test computes the exact distribution of a test statistic under H₀ by "
            "enumerating all possible rearrangements of the data labels. The p-value is the proportion "
            "of permuted statistics as extreme as the observed value."
        ),
        "formula": (
            "$$ p = \\frac{\\text{\\# permutations with } |T^{*}| \\geq |T_{obs}|}{B} $$"
        ),
        "decision_rules": (
            "- p < α: reject H₀.\n"
            "- Choice of statistic (mean, median, t, d) determines sensitivity.\n"
            "- For large n, use Monte Carlo approximation (B = 10,000–100,000)."
        ),
        "core_assumptions": "Exchangeability under H₀; independent observations; no distributional assumptions.",
        "interpretation": (
            "Answers: 'If group labels truly didn't matter, how often would we see a difference this large?' "
            "A direct probability statement about the data at hand."
        ),
        "example": "Two groups (n=8 each): observed mean diff = 12 ms, p = 0.0266 from 128,700 permutations.",
        "realworld_apps": "Small-sample studies, clinical trials, A/B testing, genomics, ecology.",
    },

    "parametric_survival": {
        "name": "Parametric Survival Model",
        "test_id": "parametric_survival",
        "explanation": (
            "Parametric survival models assume a specific distribution (Weibull, exponential, "
            "log-normal, log-logistic) for survival times. Unlike Cox (semi-parametric), they "
            "provide a fully specified hazard function for prediction at any time point."
        ),
        "formula": (
            "**Weibull hazard**:\n\n$$ h(t) = \\lambda p t^{p-1} $$\n\n"
            "- p = 1: exponential (constant hazard)\n"
            "- p > 1: increasing hazard\n"
            "- p < 1: decreasing hazard\n\n"
            "**Survival**:\n\n$$ S(t) = \\exp(-\\lambda t^p) $$"
        ),
        "decision_rules": (
            "- Compare parametric to Cox model; large discrepancies suggest misspecification.\n"
            "- Use AIC/BIC to compare Weibull, exponential, log-normal, log-logistic.\n"
            "- Shape parameter reveals hazard trend direction."
        ),
        "core_assumptions": "Correct distributional form; independent, right-censored observations; non-informative censoring.",
        "interpretation": (
            "More efficient than Cox when the distribution is correct. The shape parameter reveals "
            "whether the hazard is increasing, decreasing, or constant — critical for disease dynamics."
        ),
        "example": "Cancer trial: Weibull HR = 0.65, shape = 1.3 (increasing hazard), treatment reduces risk by 35%.",
        "realworld_apps": "Clinical trials, reliability engineering, customer churn, health economics, epidemiology.",
    },

    "intra_rater_reliability": {
        "name": "Intra-Rater Reliability (Test-Retest)",
        "test_id": "intra_rater_reliability",
        "explanation": (
            "Test-retest reliability assesses consistency of measurements by the same rater/instrument "
            "at two time points. Combines: (1) systematic bias (mean difference), (2) random error "
            "(limits of agreement), and (3) correlation (Pearson r or ICC)."
        ),
        "formula": (
            "**Mean difference**:\n\n$$ \\bar{d} = \\frac{1}{n}\\sum(x_{i1} - x_{i2}) $$\n\n"
            "**Limits of agreement**:\n\n$$ \\bar{d} \\pm 1.96 \\cdot s_d $$"
        ),
        "decision_rules": (
            "- Mean difference close to 0: no systematic bias.\n"
            "- 95% LoA narrow enough for clinical use.\n"
            "- Pearson r > 0.90: excellent reliability.\n"
            "- Always examine Bland-Altman plot for patterns."
        ),
        "core_assumptions": "Continuous measurement; two measurements on same subjects; adequate time interval; normally distributed differences.",
        "interpretation": (
            "Correlation alone is insufficient — a measure can have high correlation but poor agreement "
            "(systematic bias). Always report mean difference, LoA, and correlation together."
        ),
        "example": "Gait speed: mean diff = 0.02 m/s, 95% LoA = [−0.15, 0.19], r = 0.94 → excellent reliability.",
        "realworld_apps": "Clinical measurement, imaging, psychology, laboratory medicine, manufacturing (MSA).",
    },

    # ─────────────────── Method comparison (clinical labs) ───────────────────
    "passing_bablok": {
        "name": "Passing-Bablok Regression",
        "test_id": "passing_bablok",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "groups": "any",
        "relation": "Dependent",
        "distribution": "any",
        "explanation": (
            "A robust errors-in-variables regression for method comparison. It fits "
            "**y = β₀ + β₁x** without assuming a normal error distribution, using the "
            "median of all pairwise slopes and the median residual as the intercept. "
            "It is the recommended regression when both methods carry measurement error. "
            "Bias is judged from the confidence intervals: β₁ = 1 (no proportional bias) "
            "and β₀ = 0 (no constant bias)."
        ),
        "formula": (
            "$$ \\hat{\\beta}_1 = \\operatorname{median}_{i<j} "
            "\\left( \\frac{y_j - y_i}{x_j - x_i} \\right), \\quad x_i \\neq x_j $$\n\n"
            "$$ \\hat{\\beta}_0 = \\operatorname{median}_i \\left( y_i - "
            "\\hat{\\beta}_1 x_i \\right) $$"
        ),
        "decision_rules": (
            "- 95% CI for the slope contains 1 → no proportional bias.\n"
            "- 95% CI for the intercept contains 0 → no constant bias.\n"
            "- CIs are obtained by bootstrapping the paired observations."
        ),
        "core_assumptions": (
            "- Paired measurements on the same subjects.\n"
            "- Both methods measured on the same scale.\n"
            "- At least ~40 observations are recommended for stable CIs."
        ),
        "interpretation": (
            "If the slope CI excludes 1 the test method scales differently from the "
            "reference (proportional bias); if the intercept CI excludes 0 there is a "
            "constant offset. Only when both include 1 and 0 can the methods be "
            "considered interchangeable."
        ),
        "example": (
            "A new point-of-care glucose meter is compared with the laboratory assay: "
            "slope = 1.04 [0.99, 1.09], intercept = -0.2 [-0.6, 0.2] → no evidence of bias."
        ),
        "realworld_apps": "Clinical chemistry, immunoassay validation, laboratory method transfer, point-of-care device evaluation.",
    },
    "deming_regression": {
        "name": "Deming Regression",
        "test_id": "deming_regression",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "groups": "any",
        "relation": "Dependent",
        "distribution": "any",
        "explanation": (
            "An errors-in-variables regression for method comparison that models "
            "measurement error in **both** x and y through the ratio λ = σ²(x)/σ²(y). "
            "With λ = 1 it reduces to orthogonal regression. It is more efficient than "
            "Passing-Bablok when errors are approximately Gaussian and λ is known."
        ),
        "formula": (
            "$$ \\hat{\\beta}_1 = \\frac{(S_{yy} - \\lambda S_{xx}) + "
            "\\sqrt{(S_{yy} - \\lambda S_{xx})^2 + 4\\lambda S_{xy}^2}}{2 S_{xy}}, "
            "\\quad \\hat{\\beta}_0 = \\bar{y} - \\hat{\\beta}_1 \\bar{x} $$"
        ),
        "decision_rules": (
            "- 95% CI for the slope contains 1 → no proportional bias.\n"
            "- 95% CI for the intercept contains 0 → no constant bias.\n"
            "- Set λ from replicate measurements or prior knowledge (default 1)."
        ),
        "core_assumptions": (
            "- Paired measurements on the same subjects.\n"
            "- Errors in x and y are independent with constant variance.\n"
            "- The error-variance ratio λ is known or reasonably specified."
        ),
        "interpretation": (
            "The jackknife standard errors give confidence intervals for slope and "
            "intercept; as with Passing-Bablok, interchangeability requires a CI for the "
            "slope covering 1 and a CI for the intercept covering 0."
        ),
        "example": (
            "Comparing two cholesterol assays with λ = 1.2 yields slope = 0.98 "
            "[0.95, 1.01] and intercept = 0.3 [-0.2, 0.8] → methods agree."
        ),
        "realworld_apps": "Laboratory method comparison, assay harmonisation, instrument validation.",
    },
    "lins_concordance": {
        "name": "Lin's Concordance Correlation",
        "test_id": "lins_concordance",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "groups": "any",
        "relation": "Dependent",
        "distribution": "any",
        "explanation": (
            "Lin's concordance correlation coefficient (ρ_c) measures how closely paired "
            "measurements fall on the **45° line** (perfect agreement), combining precision "
            "(Pearson r) and accuracy (bias correction C_b). Unlike Pearson's r it is "
            "penalised by any shift in location or scale."
        ),
        "formula": (
            "$$ \\rho_c = \\frac{2 S_{xy}}{S_{xx} + S_{yy} + "
            "(\\bar{x} - \\bar{y})^2} = r \\cdot C_b $$"
        ),
        "decision_rules": (
            "- ρ_c ≥ 0.99 almost perfect; 0.95–0.99 substantial; 0.90–0.95 moderate.\n"
            "- Report the 95% bootstrap CI for ρ_c.\n"
            "- ρ_c ≈ r only when C_b ≈ 1.0."
        ),
        "core_assumptions": (
            "- Paired measurements on the same subjects.\n"
            "- Roughly bivariate-normal pairing for the classical CI.\n"
            "- At least ~30 pairs for stable estimates."
        ),
        "interpretation": (
            "A high Pearson r with a low ρ_c indicates a systematic shift or scale "
            "difference between methods. C_b below ~0.95 is a warning that agreement is "
            "worse than correlation suggests."
        ),
        "example": (
            "Two blood-pressure devices: r = 0.95, C_b = 0.97, ρ_c = 0.92 → substantial "
            "but imperfect concordance."
        ),
        "realworld_apps": "Biomedical device agreement, assay concordance, reproducibility studies.",
    },

    # ─────────────────── Quality & SPC: control charts ───────────────────
    "quality_xbar_r": {
        "name": "X̄-R Control Chart",
        "test_id": "quality_xbar_r",
        "explanation": (
            "Monitors a continuous process with rational subgroups: the **mean** "
            "(X̄ chart) tracks the process centre and the **range** (R chart) tracks "
            "within-subgroup spread. Control limits come from the average range, so "
            "the chart detects shifts and increasing variability."
        ),
        "formula": (
            "$$ UCL_{\\bar X} = \\bar{\\bar X} + A_2 \\bar R, \\quad "
            "LCL_{\\bar X} = \\bar{\\bar X} - A_2 \\bar R $$\n\n"
            "$$ UCL_R = D_4 \\bar R, \\quad LCL_R = D_3 \\bar R, \\quad "
            "\\hat\\sigma = \\bar R / d_2 $$"
        ),
        "decision_rules": (
            "- Investigate points outside the limits (rule 1) or Western Electric / "
            "Nelson run-rule patterns.\n"
            "- Use n = 2–10 per subgroup (n = 4–5 is typical).\n"
            "- A stable R chart is required before trusting the X̄ chart limits."
        ),
        "core_assumptions": (
            "- Rational, independent subgroups collected in time order.\n"
            "- Constant subgroup size.\n"
            "- Normally distributed measurements (limits are 3σ)."
        ),
        "interpretation": (
            "Points beyond the limits or non-random run patterns signal special-cause "
            "variation. Only common-cause variation should remain once the process is "
            "in statistical control."
        ),
        "example": (
            "Five tablets weighed per hour for 20 hours: X̄ chart limits [49.2, 50.8] g "
            "and R chart UCL 1.9 g; one point above the X̄ UCL flags a shift."
        ),
        "realworld_apps": "Manufacturing SPC, laboratory QC, healthcare monitoring.",
    },
    "quality_xbar_s": {
        "name": "X̄-S Control Chart",
        "test_id": "quality_xbar_s",
        "explanation": (
            "Like the X̄-R chart but uses the subgroup **standard deviation** instead "
            "of the range — preferred for larger or variable subgroup sizes."
        ),
        "formula": (
            "$$ UCL_{\\bar X} = \\bar{\\bar X} + A_3 \\bar S, \\quad "
            "LCL_{\\bar X} = \\bar{\\bar X} - A_3 \\bar S $$\n\n"
            "$$ UCL_S = B_4 \\bar S, \\quad LCL_S = B_3 \\bar S, \\quad "
            "\\hat\\sigma = \\bar S / c_4 $$"
        ),
        "decision_rules": (
            "- Investigate out-of-limit points and run-rule patterns.\n"
            "- Use for n ≥ 10 or when subgroup sizes vary."
        ),
        "core_assumptions": (
            "- Rational, independent subgroups.\n"
            "- Normally distributed measurements.\n"
            "- Subgroup sizes may vary (per-subgroup c₄)."
        ),
        "interpretation": (
            "The S chart is more efficient than R for large n; a stable S chart "
            "supports the X̄ limits."
        ),
        "example": "n = 12 per subgroup; S̄ = 0.42, B₄ = 1.761 → S-chart UCL = 0.74.",
        "realworld_apps": "High-volume manufacturing, chemical process monitoring.",
    },
    "quality_imr": {
        "name": "Individuals & Moving Range (I-MR) Chart",
        "test_id": "quality_imr",
        "explanation": (
            "For processes where only one measurement is available per time point. "
            "The **I chart** monitors individual values and the **MR chart** the "
            "absolute differences between consecutive values."
        ),
        "formula": (
            "$$ \\hat\\sigma = \\overline{MR}/d_2, \\quad "
            "UCL_I = \\bar X + 3\\hat\\sigma, \\quad LCL_I = \\bar X - 3\\hat\\sigma $$\n\n"
            "$$ UCL_{MR} = D_4 \\overline{MR}, \\quad LCL_{MR} = 0 $$"
        ),
        "decision_rules": (
            "- Investigate points outside the I limits or MR UCL.\n"
            "- Because consecutive points are correlated, run rules apply to the I chart."
        ),
        "core_assumptions": (
            "- Measurements are independent over time.\n"
            "- Approximately normal individual values."
        ),
        "interpretation": (
            "Widely used when subgrouping is impractical; moving-range limits are "
            "sensitive to local variability."
        ),
        "example": "Daily assay values: MR̄ = 1.6, σ̂ = 1.42 → I-chart limits ±4.26.",
        "realworld_apps": "Laboratory QC, environmental monitoring, low-volume processes.",
    },
    "quality_ewma": {
        "name": "EWMA Control Chart",
        "test_id": "quality_ewma",
        "explanation": (
            "An exponentially weighted moving average detects **small sustained "
            "shifts** faster than Shewhart charts by smoothing recent observations."
        ),
        "formula": (
            "$$ z_i = \\lambda x_i + (1-\\lambda) z_{i-1}, \\quad "
            "UCL/LCL = \\mu_0 \\pm L\\sigma_0\\sqrt{\\tfrac{\\lambda}{2-\\lambda}"
            "\\left[1-(1-\\lambda)^{2i}\\right]} $$"
        ),
        "decision_rules": (
            "- Signal when z_i falls outside the (time-varying) limits.\n"
            "- Typical λ = 0.05–0.3; L = 3."
        ),
        "core_assumptions": "- Independent, normally distributed measurements.",
        "interpretation": (
            "Small λ gives more smoothing and better detection of small shifts; it "
            "increases the influence of the centre line."
        ),
        "example": "λ = 0.2, L = 3 detects a 1σ shift in ~8 points on average.",
        "realworld_apps": "Process monitoring, financial surveillance, biosurveillance.",
    },
    "quality_cusum": {
        "name": "CUSUM Control Chart",
        "test_id": "quality_cusum",
        "explanation": (
            "A cumulative-sum chart accumulates deviations from a target and flags "
            "when the running sum exceeds a decision interval — optimal for small "
            "persistent shifts."
        ),
        "formula": (
            "$$ C^+_i = \\max(0, C^+_{i-1} + d_i - k), \\quad "
            "C^-_i = \\max(0, C^-_{i-1} - d_i - k), \\quad d_i=(x_i-\\mu_0)/\\sigma_0 $$"
        ),
        "decision_rules": (
            "- Signal when C⁺ or C⁻ exceeds h.\n"
            "- Typical k = 0.5 (detect 1σ shift), h = 5."
        ),
        "core_assumptions": "- Independent, normally distributed measurements.",
        "interpretation": (
            "CUSUM is tuned for a target shift size; it is more sensitive than EWMA "
            "for a specific mean shift."
        ),
        "example": "k = 0.5, h = 5: a sustained +1σ shift triggers after ~10 points.",
        "realworld_apps": "Clinical surveillance, quality control, intrusion detection.",
    },
    "quality_p_chart": {
        "name": "p-Chart (Proportion Defective)",
        "test_id": "quality_p_chart",
        "explanation": (
            "Monitors the **proportion** of defective items per subgroup; limits vary "
            "with subgroup size."
        ),
        "formula": (
            "$$ \\bar p = \\frac{\\sum d_i}{\\sum n_i}, \\quad "
            "\\bar p \\pm 3\\sqrt{\\frac{\\bar p(1-\\bar p)}{n_i}} $$"
        ),
        "decision_rules": (
            "- Investigate subgroups outside the limits.\n"
            "- Requires a meaningful 'defective' definition."
        ),
        "core_assumptions": (
            "- Binomial counts per subgroup.\n"
            "- Independent subgroups."
        ),
        "interpretation": "Detects changes in the fraction nonconforming.",
        "example": "p̄ = 0.04, n = 100 → UCL = 0.0988, LCL = 0.",
        "realworld_apps": "Manufacturing defect rates, service quality, clinical audit.",
    },
    "quality_np_chart": {
        "name": "np-Chart (Number Defective)",
        "test_id": "quality_np_chart",
        "explanation": "Monitors the **number** of defectives when subgroup size is constant.",
        "formula": (
            "$$ n\\bar p \\pm 3\\sqrt{n\\bar p(1-\\bar p)} $$"
        ),
        "decision_rules": "- Constant n required; investigate out-of-limit subgroups.",
        "core_assumptions": "- Binomial counts with constant subgroup size.",
        "interpretation": "Same information as a p-chart, reported as counts.",
        "example": "n = 100, np̄ = 4 → UCL = 9.9, LCL = 0.",
        "realworld_apps": "Constant-batch defect counting.",
    },
    "quality_c_chart": {
        "name": "c-Chart (Defect Count)",
        "test_id": "quality_c_chart",
        "explanation": "Monitors the number of **defects** per unit of constant size (Poisson).",
        "formula": "$$ \\bar c \\pm 3\\sqrt{\\bar c} $$",
        "decision_rules": "- Investigate subgroups above the UCL.",
        "core_assumptions": "- Defects are Poisson-distributed; constant inspection unit.",
        "interpretation": "Detects changes in the rate of defects per unit.",
        "example": "c̄ = 6 → UCL = 13.3, LCL = 0.",
        "realworld_apps": "Defect counts, accident counts, blemish counting.",
    },
    "quality_u_chart": {
        "name": "u-Chart (Defects per Unit)",
        "test_id": "quality_u_chart",
        "explanation": "Monitors defects **per unit** when the inspection unit size varies.",
        "formula": "$$ \\bar u = \\frac{\\sum c_i}{\\sum n_i}, \\quad "
                   "\\bar u \\pm 3\\sqrt{\\bar u / n_i} $$",
        "decision_rules": "- Limits vary with unit size; investigate out-of-limit units.",
        "core_assumptions": "- Poisson defect counts; units may differ in size.",
        "interpretation": "Normalises defect counts for varying inspection units.",
        "example": "ū = 0.6, n = 5 → UCL = 1.64, LCL = 0.",
        "realworld_apps": "Textile defects per m², inspection per varying batch.",
    },
    "quality_capability": {
        "name": "Process Capability (Cp/Cpk/Pp/Ppk)",
        "test_id": "quality_capability",
        "explanation": (
            "Compares the spread and centre of a stable process with its specification "
            "limits. **Cp/Cpk** use within-subgroup variation (potential capability); "
            "**Pp/Ppk** use overall variation (actual performance)."
        ),
        "formula": (
            "$$ C_p = \\frac{USL-LSL}{6\\sigma_w}, \\quad "
            "C_{pk}=\\min\\!\\left(\\frac{USL-\\mu}{3\\sigma_w},\\frac{\\mu-LSL}{3\\sigma_w}\\right) $$"
        ),
        "decision_rules": (
            "- Cpk ≥ 1.33 capable; 1.0–1.33 marginal; < 1.0 not capable.\n"
            "- If data are non-normal use the Box-Cox or percentile method."
        ),
        "core_assumptions": (
            "- Process is in statistical control.\n"
            "- Normality (for the normal method) or a valid transform.\n"
            "- Meaningful specification limits."
        ),
        "interpretation": (
            "Cpk accounts for centring; Cpm additionally penalises departure from a "
            "target. Report the expected PPM out of specification."
        ),
        "example": "LSL 44, USL 56, σ_w = 1.5, μ = 50 → Cp = 1.33, Cpk = 1.33.",
        "realworld_apps": "Manufacturing capability studies, supplier qualification.",
    },
    "quality_pareto": {
        "name": "Pareto Chart",
        "test_id": "quality_pareto",
        "explanation": (
            "Ranks defect categories (or weighted counts) from most to least frequent "
            "and overlays the cumulative percentage, separating the 'vital few' from "
            "the 'trivial many'."
        ),
        "formula": (
            "$$ \\text{Cumulative }\\%_k = 100\\sum_{i\\le k} c_i \\Big/ \\sum_i c_i $$"
        ),
        "decision_rules": (
            "- Focus improvement on categories up to ~80% cumulative.\n"
            "- A flat profile suggests many equally-important causes."
        ),
        "core_assumptions": "- Categories are mutually exclusive and exhaustive.",
        "interpretation": "A steep initial rise identifies the highest-impact categories.",
        "example": "Three of ten defect types account for 80% of all defects.",
        "realworld_apps": "Quality improvement, Six Sigma DMAIC, service failures.",
    },
    "quality_gage_rr": {
        "name": "Gage R&R (Crossed ANOVA)",
        "test_id": "quality_gage_rr",
        "explanation": (
            "Measurement Systems Analysis (MSA): quantifies how much observed "
            "variation comes from the **measurement system** versus **part-to-part** "
            "differences. A crossed two-way random-effects ANOVA splits variation "
            "into repeatability, operator (reproducibility), their interaction, and "
            "parts."
        ),
        "formula": (
            "$$ \\hat\\sigma^2_{repeat} = MS_E, \\quad "
            "\\hat\\sigma^2_{inter} = \\frac{MS_{PO}-MS_E}{r} $$\n\n"
            "$$ \\hat\\sigma^2_{op} = \\frac{MS_O-MS_{PO}}{pr}, \\quad "
            "\\hat\\sigma^2_{part} = \\frac{MS_P-MS_{PO}}{or} $$"
        ),
        "decision_rules": (
            "- %study variation < 10% acceptable; 10–30% marginal; > 30% unacceptable.\n"
            "- ndc ≥ 5 indicates the system can distinguish enough categories.\n"
            "- Requires a balanced design (equal replicates per part × operator)."
        ),
        "core_assumptions": (
            "- Balanced crossed design: every operator measures every part.\n"
            "- ≥ 2 replicates; typically 10 parts × 3 operators × 3 reps.\n"
            "- Random part and operator effects."
        ),
        "interpretation": (
            "Large repeatability points to equipment/within-operator error; large "
            "reproducibility points to operator training or method differences. "
            "Negative variance components are set to zero."
        ),
        "example": (
            "10 parts × 3 operators × 3 reps: %GRR = 12% and ndc = 9 → the gauge is "
            "acceptable for the process."
        ),
        "realworld_apps": "Gauge studies, automotive (AIAG MSA), lab method validation.",
    },
    "quality_factorial": {
        "name": "Factorial Design Analysis",
        "test_id": "quality_factorial",
        "explanation": (
            "Analyses a designed experiment with two or more factors. Estimates "
            "**main effects** and **interactions** from an ANOVA/OLS model; with "
            "coded (−1 / +1) factors the effect of a factor is twice its "
            "coefficient."
        ),
        "formula": (
            "$$ E_{\\text{factor}} = 2\\,\\beta_{\\text{factor}}, \\quad "
            "y = \\beta_0 + \\sum_i \\beta_i x_i + \\sum_{i<j}\\beta_{ij}x_i x_j $$"
        ),
        "decision_rules": (
            "- Significant terms (p < α) drive the response.\n"
            "- Check interaction plots before interpreting main effects.\n"
            "- Verify model adequacy (R², residuals, lack-of-fit)."
        ),
        "core_assumptions": (
            "- Factors are coded and orthogonal (balanced design).\n"
            "- Independent, normally distributed errors with constant variance.\n"
            "- Runs randomised."
        ),
        "interpretation": (
            "Large |effect| indicates an important factor; a significant "
            "interaction means the effect of one factor depends on another."
        ),
        "example": (
            "2³ design: effects A = 4.1, B = 3.0, C = 0.5 with no interactions → "
            "A and B matter, C does not."
        ),
        "realworld_apps": "Process optimisation, screening experiments, robust design.",
    },
    "quality_rsm": {
        "name": "Response Surface Analysis",
        "test_id": "quality_rsm",
        "explanation": (
            "Fits a **second-order (quadratic)** model to optimise a response over "
            "continuous factors, then locates the stationary point (maximum, "
            "minimum, or saddle) via canonical analysis."
        ),
        "formula": (
            "$$ \\hat y = \\beta_0 + \\sum_i \\beta_i x_i + \\sum_i \\beta_{ii} x_i^2 "
            "+ \\sum_{i<j} \\beta_{ij} x_i x_j, \\quad \\nabla \\hat y = 0 $$"
        ),
        "decision_rules": (
            "- Use a significant quadratic model with adequate lack-of-fit p-value.\n"
            "- Inspect the contour/surface for the optimum region.\n"
            "- Confirm the predicted optimum with a validation run."
        ),
        "core_assumptions": (
            "- A response-surface design (CCD, Box-Behnken).\n"
            "- Independent, normally distributed errors.\n"
            "- 2–3 continuous factors."
        ),
        "interpretation": (
            "The stationary point gives the factor settings that maximise (or "
            "minimise) the response; its nature is set by the eigenvalues of the "
            "quadratic coefficient matrix."
        ),
        "example": (
            "CCD in 2 factors: optimum at A = 0.78, B = 0.75 with predicted "
            "response 52.3."
        ),
        "realworld_apps": "Yield/strength optimisation, formulation, chemical processes.",
    },
    "quality_hotelling_t2_chart": {
        "name": "Hotelling T² Control Chart",
        "test_id": "quality_hotelling_t2_chart",
        "explanation": (
            "A **multivariate** control chart for several correlated quality "
            "characteristics measured together. It monitors the squared "
            "Mahalanobis distance of each observation from the process mean "
            "(T²), so it detects shifts that univariate charts miss."
        ),
        "formula": (
            "$$ T^2_i = (\\mathbf{x}_i-\\bar{\\mathbf{x}})' \\mathbf{S}^{-1} "
            "(\\mathbf{x}_i-\\bar{\\mathbf{x}}), \\quad "
            "UCL = \\frac{p(m-1)(m+1)}{m(m-p)} F_{p,\\,m-p,\\,1-\\alpha} $$"
        ),
        "decision_rules": (
            "- Signal when T² exceeds the UCL.\n"
            "- Estimate the mean vector and covariance from a stable baseline.\n"
            "- Investigate which variable(s) contributed (decomposition)."
        ),
        "core_assumptions": (
            "- Multivariate normal observations.\n"
            "- Stable baseline of at least p + 1 observations.\n"
            "- Correlated variables (otherwise use separate charts)."
        ),
        "interpretation": (
            "An out-of-control T² means the joint vector of characteristics moved, "
            "even if no single variable crosses its own limit."
        ),
        "example": (
            "Three correlated dimensions monitored over 120 parts: T² flags a "
            "shift in the joint mean that no single X̄ chart detects."
        ),
        "realworld_apps": "Multivariate manufacturing QC, chemometrics, process monitoring.",
    },
    "quality_mewma": {
        "name": "Multivariate EWMA (MEWMA) Chart",
        "test_id": "quality_mewma",
        "explanation": (
            "Combines the **multivariate** T² idea with EWMA smoothing to detect "
            "**small sustained shifts** in several correlated characteristics."
        ),
        "formula": (
            "$$ \\mathbf{z}_i = \\lambda\\mathbf{x}_i + (1-\\lambda)\\mathbf{z}_{i-1}, "
            "\\quad \\text{MEV}_i = \\mathbf{z}_i' \\mathbf{\\Sigma}_{z_i}^{-1} \\mathbf{z}_i $$"
        ),
        "decision_rules": (
            "- Signal when MEV exceeds the control limit h.\n"
            "- Typical λ = 0.05–0.2; the limit is best obtained by simulation."
        ),
        "core_assumptions": (
            "- Multivariate normal, independent observations.\n"
            "- A stable baseline for the covariance matrix."
        ),
        "interpretation": (
            "MEWMA is more sensitive than T² to small shifts, at the cost of a "
            "slower response to large ones."
        ),
        "example": "λ = 0.1 over 3 variables; the simulated UCL flags a 0.5σ joint shift.",
        "realworld_apps": "Process surveillance, fault detection, industrial monitoring.",
    },
    "quality_gage_linearity": {
        "name": "Gage Linearity & Bias",
        "test_id": "quality_gage_linearity",
        "explanation": (
            "Assesses whether a measurement system is **biased** and whether that "
            "bias changes across the measurement range (**linearity**). It regresses "
            "the measurement bias on the reference value."
        ),
        "formula": (
            "$$ b_i = \\text{measurement}_i - \\text{reference}_i, \\quad b = a + \\beta x $$"
        ),
        "decision_rules": (
            "- Slope p < α → significant linearity (bias changes with magnitude).\n"
            "- Intercept p < α → significant constant bias.\n"
            "- Ideally both are non-significant."
        ),
        "core_assumptions": (
            "- Parts spanning the operating range with known reference values.\n"
            "- Independent measurements; at least 4–5 parts."
        ),
        "interpretation": (
            "A non-zero slope means the gauge reads low at one end of the range and "
            "high at the other; a non-zero intercept means a constant offset."
        ),
        "example": "Bias regressed on reference: slope p = 0.31, intercept p = 0.02 → "
                   "constant bias, no linearity issue.",
        "realworld_apps": "Gauge calibration, MSA, instrument qualification.",
    },
    "quality_attribute_agreement": {
        "name": "Attribute Agreement Analysis",
        "test_id": "quality_attribute_agreement",
        "explanation": (
            "MSA for **attribute** (pass/fail or categorical) ratings. Quantifies how "
            "often appraisers agree with each other and, when a reference standard "
            "exists, how often they agree with the truth."
        ),
        "formula": (
            "$$ p_o = \\text{observed agreement}, \\quad "
            "\\kappa = \\frac{p_o - p_e}{1 - p_e} $$"
        ),
        "decision_rules": (
            "- κ ≥ 0.75 acceptable; 0.40–0.75 marginal; < 0.40 poor.\n"
            "- Compare each appraiser with the standard, not only with each other."
        ),
        "core_assumptions": (
            "- Each item rated by every appraiser.\n"
            "- A stable, well-defined reference standard (if used)."
        ),
        "interpretation": (
            "Low agreement points to unclear criteria or appraiser training needs; "
            "agreement among appraisers can still be high while all are wrong."
        ),
        "example": "Three inspectors grade 30 parts pass/fail: overall agreement 80%, "
                   "κ vs standard 0.62 → marginal.",
        "realworld_apps": "Visual inspection, defect classification, rater training.",
    },
}

# R-backed analyses (Reporting, Mixed Models, Psychometrics, Causal Inference).
# Kept in a sibling module for readability and merged here so
# `REGISTRY_DETAILS` remains the single source of truth for the catalog/finder.
from registry_details_r import R_REGISTRY_DETAILS  # noqa: E402

REGISTRY_DETAILS.update(R_REGISTRY_DETAILS)

# R-backed survival & clinical-prediction analyses (previously absent from the
# catalog). Kept in a sibling module for readability.
from registry_details_r_survival import R_SURVIVAL_DETAILS  # noqa: E402

REGISTRY_DETAILS.update(R_SURVIVAL_DETAILS)

# Extended R-backed domains (declarative; see r_registry_extra.merge_details).
from r_registry_extra import merge_details as _merge_domain_details  # noqa: E402

_merge_domain_details(REGISTRY_DETAILS)

# Legacy Streamlit definition text, migrated to registry test ids. Fill-only:
# the curated entries above win field-by-field, but the legacy finder criteria
# (objective, dependent_var, ...) make every classic test reachable.
from registry_details_legacy import LEGACY_REGISTRY_DETAILS  # noqa: E402

for _tid, _legacy in LEGACY_REGISTRY_DETAILS.items():
    _entry = REGISTRY_DETAILS.setdefault(_tid, {})
    for _key, _value in _legacy.items():
        _entry.setdefault(_key, _value)

REGISTRY_DETAILS.update({
    "mr_frequencies": {
        "name": "Multiple Response Frequencies",
        "test_id": "mr_frequencies",
        "explanation": (
            "Summarises a **\"choose all that apply\"** question stored in several variables (a "
            "multiple-response set, defined in Variable View). It counts how many cases gave each "
            "response and shows it as a percentage of all responses and of all valid cases."
        ),
        "formula": (
            "$$ \\%\\text{ of responses} = 100\\,\\frac{n_j}{\\sum_k n_k}, \\qquad "
            "\\%\\text{ of cases} = 100\\,\\frac{n_j}{N_{\\text{valid}}} $$\n\n"
            "where :orange[$n_j$] is the number of cases that gave response $j$ and "
            ":orange[$N_{valid}$] the number of cases with at least one response."
        ),
        "decision_rules": (
            "- This is a description: there is no hypothesis test.\n"
            "- Percent of cases answers \"what share of people chose this?\" and can add to more than 100%.\n"
            "- Percent of responses answers \"what share of all choices is this?\" and adds to 100%."
        ),
        "core_assumptions": (
            "- **Dichotomy set**: one variable per choice; a case chose it when the variable has the set's "
            "counted value. Rows follow the order of the variables.\n"
            "- **Category set**: each variable holds one answer code. A code repeated within a case counts "
            "once; 1, 1.0 and \"1\" are the same code, and spaces around a text code do not count. Rows are "
            "in code order, only codes found in the data are listed, and at most 100 codes are allowed.\n"
            "- Blank, missing and user-missing values are not responses. A case with no response is left out "
            "of the percentages and reported.\n"
            "- Select Cases and Split File apply. Weight Cases does not: the counts are unweighted."
        ),
        "interpretation": (
            "Say which percentage you report and its base, e.g. \"62.5% of the 8 respondents who chose at "
            "least one medium chose TV\"."
        ),
        "example": "A survey asks which news sources people use (TV, radio, web, paper) and lets them tick several.",
        "realworld_apps": "Market research, health surveys (symptoms, risk factors), and course evaluations.",
    },
    "mr_crosstabs": {
        "name": "Multiple Response Crosstabs",
        "test_id": "mr_crosstabs",
        "explanation": (
            "Crosses a multiple-response set with a categorical variable, or with another set. Each cell "
            "counts **cases**: those in the column that gave the row's response, or, for two sets, those "
            "that chose both."
        ),
        "formula": (
            "$$ \\%_{ij} = 100\\,\\frac{n_{ij}}{N_j} $$\n\n"
            "where :orange[$n_{ij}$] is the number of cases in column $j$ that gave response $i$ and "
            ":orange[$N_j$] the number of valid cases in column $j$."
        ),
        "decision_rules": (
            "- No significance test is given. The ordinary **chi-square test is not valid** here: it needs "
            "each case in one cell, and a case with several responses is in several.\n"
            "- A column can add to more than 100%, because a case can give several responses.\n"
            "- To test one response, cross that single variable with the group (2×2 or R×C table)."
        ),
        "core_assumptions": (
            "- A case is used when it has at least one response in the set **and** a value in the column "
            "variable (or a response in the second set). The others are counted and the reason is given.\n"
            "- Responses are counted as in Multiple Response Frequencies: once per case, with blank and "
            "user-missing values left out.\n"
            "- Select Cases and Split File apply. Weight Cases does not: the counts are unweighted."
        ),
        "interpretation": (
            "Compare a row's percentages across columns: each is the share of that column's valid cases "
            "(its base, shown under the counts) that gave the response."
        ),
        "example": "Which news sources do women and men use, when everyone can tick several?",
        "realworld_apps": "Market research banners, symptom profiles by patient group, and needs assessments.",
    },
    "effect_sizes_two_group": {
        "name": "Effect Sizes (Two Groups)",
        "test_id": "effect_sizes_two_group",
        "explanation": (
            "Quantifies the **size** of the difference between two groups, separately "
            "from its statistical significance. Reports standardised parametric sizes "
            "(Cohen's *d*, Hedges' *g*, Glass's Δ, point-biserial *r*) and rank-based "
            "sizes (Cliff's δ, Vargha–Delaney *A*, common-language)."
        ),
        "formula": (
            "$$ d = \\frac{\\bar{x}_1-\\bar{x}_2}{s_p}, \\qquad "
            "g = d\\left(1-\\frac{3}{4(n_1+n_2)-9}\\right) $$\n\n"
            "$$ \\delta = P(x_1>x_2)-P(x_1<x_2), \\qquad A = \\frac{\\delta+1}{2} $$"
        ),
        "decision_rules": (
            "- Cohen's *d*: ≈0.2 small, 0.5 medium, 0.8 large.\n"
            "- Common-language *A*: the probability a random member of group 1 exceeds "
            "a random member of group 2 (0.5 = no difference).\n"
            "- Prefer the rank-based sizes when the data are skewed or have outliers."
        ),
        "core_assumptions": (
            "- Standardised parametric sizes assume roughly similar shapes/spreads; "
            "rank-based sizes (δ, *A*) do not.\n"
            "- Independent groups for these formulas (paired designs use *d_z*)."
        ),
        "interpretation": (
            "Report the difference in the original units **and** a standardised size "
            "with a confidence interval. A significant p-value with a negligible *d* is "
            "a trivial effect; a large *d* with wide CIs needs more data."
        ),
        "example": (
            "A trial reports a 3-point improvement on a symptom scale; Cohen's *d* = 0.45 "
            "(small-to-medium) with 62% probability of superiority, putting the effect in context."
        ),
        "realworld_apps": "Reported alongside significance in clinical trials, psychology, and education research.",
    },
    "effect_size_generalized_eta": {
        "name": "Effect Sizes (k Groups)",
        "test_id": "effect_size_generalized_eta",
        "explanation": (
            "For three or more groups, reports how much of the outcome variance the "
            "grouping explains: η² (parametric), ω² (less biased), and the rank-based "
            "ε²_R (from Kruskal–Wallis)."
        ),
        "formula": (
            "$$ \\eta^2 = \\frac{SS_{between}}{SS_{total}}, \\qquad "
            "\\omega^2 = \\frac{SS_{between}-(k-1)MS_{within}}{SS_{total}+MS_{within}} $$\n\n"
            "$$ \\varepsilon^2_R = \\frac{H-k+1}{n-k} $$"
        ),
        "decision_rules": (
            "- η²/ω²: ≈0.01 small, 0.06 medium, 0.14 large.\n"
            "- ω² corrects η²'s upward bias, especially with many groups or small n.\n"
            "- ε²_R is robust to non-normality."
        ),
        "core_assumptions": (
            "- η²/ω² assume the usual ANOVA conditions (independence, similar variances).\n"
            "- ε²_R makes no distributional assumption."
        ),
        "interpretation": (
            "A significant omnibus test says *some* groups differ; the effect size says "
            "how much the grouping matters overall. Follow with post-hoc comparisons to "
            "locate the differences."
        ),
        "example": (
            "A four-arm dose study gives η² = 0.11 (medium): about 11% of outcome "
            "variation is explained by dose arm."
        ),
        "realworld_apps": "Standard reporting in multi-group experiments and quality studies.",
    },
    "cochran_armitage": {
        "name": "Cochran–Armitage Trend Test",
        "test_id": "cochran_armitage",
        "explanation": (
            "Tests for a **linear trend in a binary outcome across ordered exposure "
            "levels** (e.g. dose 0/1/2/3), more powerful than an unordered χ² when the "
            "levels have a natural order. $H_0$: no trend in the success proportion."
        ),
        "formula": (
            "$$ z = \\frac{\\sum_i t_i (x_i - n_i \\hat{p})}"
            "{\\sqrt{\\hat{p}(1-\\hat{p})\\left(\\sum_i n_i t_i^2 - "
            "\\frac{(\\sum_i n_i t_i)^2}{N}\\right)}} $$"
        ),
        "decision_rules": (
            "- Reject $H_0$ when :orange[$|z|$] is large (p < α); the sign gives the "
            "direction (increasing/decreasing).\n"
            "- Requires ordered, equally-spaced scores $t_i$."
        ),
        "core_assumptions": (
            "- Binary outcome; ordinal/interval exposure with meaningful order.\n"
            "- Independent observations."
        ),
        "interpretation": (
            "A significant trend means the success proportion rises (or falls) with the "
            "exposure level. It does not test where the departure lies — inspect the "
            "per-level proportions."
        ),
        "example": "A dose-response study finds a significant increasing trend in response across four dose levels.",
        "realworld_apps": "Genetic association studies, dose-response and teratology research.",
    },
    "breslow_day": {
        "name": "Breslow–Day Test",
        "test_id": "breslow_day",
        "explanation": (
            "Tests whether the **odds ratio is constant across strata** (homogeneity). A "
            "significant result means the exposure–outcome OR differs between strata — "
            "i.e. effect modification."
        ),
        "formula": (
            "$$ BD = \\sum_i w_i (\\ln OR_i - \\ln OR_{MH})^2, \\quad "
            "w_i = \\left(\\tfrac1{a_i}+\\tfrac1{b_i}+\\tfrac1{c_i}+\\tfrac1{d_i}\\right)^{-1} $$"
        ),
        "decision_rules": (
            "- BD ~ χ² with (k − 1) df; reject homogeneity when p < α.\n"
            "- Strata with a zero cell are excluded (unstable OR)."
        ),
        "core_assumptions": (
            "- Each stratum supplies a 2×2 table with non-zero cells.\n"
            "- Large-sample χ² approximation."
        ),
        "interpretation": (
            "If ORs are homogeneous, report the Mantel–Haenszel pooled OR. If not, report "
            "**stratum-specific** ORs — pooling would hide a real interaction."
        ),
        "example": "Checking whether a treatment's odds ratio is the same in younger and older patients.",
        "realworld_apps": "Epidemiology and evidence synthesis (a precursor to meta-regression).",
    },
    "bowker_test": {
        "name": "Bowker Symmetry Test",
        "test_id": "bowker_test",
        "explanation": (
            "Tests whether a **square contingency table is symmetric** ($n_{ij} = n_{ji}$) "
            "— the generalisation of McNemar to more than two categories (e.g. a 3×3 table)."
        ),
        "formula": (
            "$$ \\chi^2 = \\sum_{i<j} \\frac{(n_{ij}-n_{ji})^2}{n_{ij}+n_{ji}}, "
            "\\quad df = \\frac{r(r-1)}{2} $$"
        ),
        "decision_rules": (
            "- Reject symmetry when :orange[$\\chi^2$] exceeds the χ² critical value (p < α).\n"
            "- Pairs where $n_{ij}+n_{ji}=0$ are skipped."
        ),
        "core_assumptions": ("- Paired/related classifications on the same units across the same categories.",),
        "interpretation": (
            "Rejecting symmetry means the pattern of disagreements is directional — e.g. "
            "readers more often classify A as B than B as A."
        ),
        "example": "Testing whether two graders' 3-category ratings are symmetric.",
        "realworld_apps": "Agreement studies, longitudinal categorical outcomes.",
    },
    "mcnemar_exact_test": {
        "name": "Exact McNemar Test",
        "test_id": "mcnemar_exact_test",
        "explanation": (
            "An **exact binomial** version of McNemar's test for paired binary data, "
            "recommended with few discordant pairs where the χ² approximation fails."
        ),
        "formula": (
            "$$ p = 2 \\sum_{k=0}^{\\min(b,c)} \\binom{b+c}{k} 0.5^{b+c} $$"
        ),
        "decision_rules": (
            "- Two-sided exact p from $\\mathrm{Binomial}(b+c, 0.5)$.\n"
            "- Prefer exact when the number of discordant pairs < 25."
        ),
        "core_assumptions": ("- Paired binary measurements; independent pairs.",),
        "interpretation": (
            "A significant result means the proportion changed between the two occasions "
            "(or the two raters disagree directionally)."
        ),
        "example": "Before/after a training module: does the pass rate change?",
        "realworld_apps": "Pre/post studies, paired diagnostic agreement.",
    },
    "fisher_freeman_halton": {
        "name": "Fisher–Freeman–Halton Exact Test (R×C)",
        "test_id": "fisher_freeman_halton",
        "explanation": (
            "The **exact test of independence for any R×C table** — the generalisation of "
            "Fisher's exact test. It sums the probability of every table (with the observed "
            "margins) that is no more likely than the observed one."
        ),
        "formula": (
            "$$ P(\\text{table}) = \\frac{\\prod_i r_i! \\prod_j c_j!}"
            "{N! \\prod_{ij} n_{ij}!} $$"
        ),
        "decision_rules": (
            "- Exact p = sum of probabilities ≤ the observed table's probability.\n"
            "- Exact enumeration is used for small tables; larger tables use Monte Carlo."
        ),
        "core_assumptions": ("- Fixed row and column margins; independent observations.",),
        "interpretation": (
            "Any p-value below α indicates an association. Unlike χ², the exact test is "
            "reliable with **small expected counts** — the usual reason to reach for it."
        ),
        "example": "A 3×2 table of adverse-event grades vs treatment arm with sparse cells.",
        "realworld_apps": "Small clinical tables, rare events, regulatory subgroup analyses.",
    },
    "partial_correlation": {
        "name": "Partial Correlation",
        "test_id": "partial_correlation",
        "explanation": (
            "Correlation between two variables **after removing the linear effect of one "
            "or more control variables** — the association that survives adjustment for "
            "confounders."
        ),
        "formula": (
            "$$ r_{xy\\cdot z} = \\frac{r_{xy}-r_{xz}r_{yz}}"
            "{\\sqrt{(1-r_{xz}^2)(1-r_{yz}^2)}} $$"
        ),
        "decision_rules": (
            "- Tested with :orange[$t = r\\sqrt{(n-k-2)/(1-r^2)}$] on $n-k-2$ df.\n"
            "- Compare the zero-order and partial r to see how much the controls explain."
        ),
        "core_assumptions": ("- Linear relationships and approximately bivariate-normal residuals.",),
        "interpretation": (
            "A large drop from the zero-order to the partial correlation suggests the "
            "original association was largely explained by the controls (confounding)."
        ),
        "example": "Height and reading ability correlate until age is controlled for.",
        "realworld_apps": "Epidemiology, psychology — separating confounded associations.",
    },
    "semipartial_correlation": {
        "name": "Semi-partial (Part) Correlation",
        "test_id": "semipartial_correlation",
        "explanation": (
            "Correlation of Y with X **after removing the controls from X only**. Its "
            "square is the unique variance in Y contributed by X in a multiple regression."
        ),
        "formula": "$$ r_{y(x\\cdot z)} = \\operatorname{corr}(y,\\, x - \\hat{x}_z) $$",
        "decision_rules": (
            "- Same t-test as the partial correlation, on $n-k-2$ df.\n"
            "- Part r ≤ partial r in magnitude."
        ),
        "core_assumptions": ("- Linear model with the controls; independent observations.",),
        "interpretation": (
            "Use it to rank predictors by their **unique** contribution; unlike the partial "
            "correlation it does not also remove the controls from Y."
        ),
        "example": "Which of several predictors uniquely explains outcome variance?",
        "realworld_apps": "Regression predictor selection, hierarchical variance partitioning.",
    },
    "distance_correlation": {
        "name": "Distance Correlation",
        "test_id": "distance_correlation",
        "explanation": (
            "A measure of **any** dependence (linear or not) between two variables. It is "
            "**zero if and only if the variables are independent** — unlike Pearson's r, "
            "which only detects linear association."
        ),
        "formula": (
            "$$ \\operatorname{dCor}(X,Y) = \\frac{\\operatorname{dCov}(X,Y)}"
            "{\\sqrt{\\operatorname{dVar}(X)\\,\\operatorname{dVar}(Y)}} $$"
        ),
        "decision_rules": (
            "- Significance is assessed by **permutation** (shuffling Y).\n"
            "- If dCor exceeds |Pearson r| markedly, the relationship is non-linear."
        ),
        "core_assumptions": ("- Independent observations; no distributional assumption.",),
        "interpretation": (
            "A significant distance correlation with a near-zero Pearson r is evidence of a "
            "**non-linear** (e.g. U-shaped) relationship — plot the data."
        ),
        "example": "Detecting a U-shaped dose–response that linear correlation misses.",
        "realworld_apps": "Feature screening in high dimensions, non-linear dependence.",
    },
    "canonical_correlation": {
        "name": "Canonical Correlation",
        "test_id": "canonical_correlation",
        "explanation": (
            "Measures the **strongest linear association between two sets of variables**, "
            "returning successive canonical correlations each maximising the remaining "
            "shared variance."
        ),
        "formula": (
            "$$ \\mathbf{S}_{xx}^{-1}\\mathbf{S}_{xy}\\mathbf{S}_{yy}^{-1}"
            "\\mathbf{S}_{yx}\\,\\mathbf{a} = r^2\\,\\mathbf{a} $$"
        ),
        "decision_rules": (
            "- Each canonical pair is tested with a **Bartlett** χ² on $(p-i)(q-i)$ df.\n"
            "- The number of canonical pairs is min(p, q)."
        ),
        "core_assumptions": ("- Multivariate normality; linear relationships; adequate n.",),
        "interpretation": (
            "The first canonical correlation is the best linear link between the sets; "
            "inspect the standardised weights to see which variables drive it."
        ),
        "example": "Relating a set of cognitive tests to a set of brain-imaging measures.",
        "realworld_apps": "Psychometrics, neuroimaging, multi-block data.",
    },
    "ansari_bradley_test": {
        "name": "Ansari–Bradley Scale Test",
        "test_id": "ansari_bradley_test",
        "explanation": (
            "Tests whether two independent groups have the same **spread (scale)** "
            "without assuming normality. It scores observations by how close their rank "
            "is to the centre, so a group with more central ranks has smaller dispersion."
        ),
        "formula": (
            "$$ a_i = \\min(r_i,\\ N+1-r_i), \\qquad "
            "z = \\frac{\\sum_{i\\in 1} a_i - E(W)}{\\sqrt{\\mathrm{Var}(W)}} $$"
        ),
        "decision_rules": (
            "- Reject equal scale when :orange[$|z|$] is large (p < α).\n"
            "- A companion to the Mann–Whitney test, which is sensitive to location."
        ),
        "core_assumptions": ("- Independent samples; continuous or ordinal data (ties handled by midranks).",),
        "interpretation": (
            "A significant result means the two groups differ in variability, not "
            "necessarily in their typical value."
        ),
        "example": "Comparing measurement precision between two instruments.",
        "realworld_apps": "Quality control, comparing variability across labs or machines.",
    },
    "mood_scale_test": {
        "name": "Mood Scale Test",
        "test_id": "mood_scale_test",
        "explanation": (
            "A rank test for equal **scale** that emphasises the **tails**: scores are "
            "squared deviations of the ranks from the centre, so heavy-tailed groups stand out."
        ),
        "formula": "$$ m_i = \\left(r_i - \\tfrac{N+1}{2}\\right)^2, \\qquad z = \\frac{\\sum_{i\\in 1} m_i - E(M)}{\\sqrt{\\mathrm{Var}(M)}} $$",
        "decision_rules": ("- Reject equal scale when |z| is large (p < α).",),
        "core_assumptions": ("- Independent samples; sensitive to tail weight rather than overall spread.",),
        "interpretation": "Significant ⇒ the groups differ in dispersion, driven by extreme values.",
        "example": "Comparing the spread of lab results between two assays.",
        "realworld_apps": "Non-parametric scale comparison.",
    },
    "klotz_test": {
        "name": "Klotz Scale Test",
        "test_id": "klotz_test",
        "explanation": (
            "A scale test that uses **normal scores**, giving it good power when the "
            "underlying distribution is roughly normal but you prefer a rank-based test."
        ),
        "formula": "$$ k_i = \\left(\\Phi^{-1}\\!\\left(\\tfrac{r_i-0.375}{N+0.25}\\right)\\right)^2 $$",
        "decision_rules": ("- Reject equal scale when |z| is large (p < α).",),
        "core_assumptions": ("- Independent samples; normal-scores variant is optimal near normality.",),
        "interpretation": "A significant result indicates unequal dispersion.",
        "example": "Comparing the variability of two measurement processes.",
        "realworld_apps": "Robust scale comparison with near-normal data.",
    },
    "lepage_test": {
        "name": "Lepage Location–Scale Test",
        "test_id": "lepage_test",
        "explanation": (
            "An omnibus two-sample test that combines a **location** (Wilcoxon) and a "
            "**scale** (Ansari–Bradley) statistic, sensitive to either kind of difference."
        ),
        "formula": "$$ L = z_L^2 + z_S^2 \\sim \\chi^2_2 $$",
        "decision_rules": (
            "- Reject when :orange[$L$] exceeds the χ²₂ critical value (p < α).\n"
            "- Inspect the components: a large $z_L$ means location; a large $z_S$ means scale."
        ),
        "core_assumptions": ("- Independent samples; no normality assumption.",),
        "interpretation": (
            "Useful when the alternative could be a shift, a spread change, or both — it "
            "avoids having to choose in advance."
        ),
        "example": "Comparing two treatments that may shift the mean and increase variability.",
        "realworld_apps": "General two-sample comparison in medicine and engineering.",
    },
    "cucconi_test": {
        "name": "Cucconi Location–Scale Test",
        "test_id": "cucconi_test",
        "explanation": (
            "A **permutation-based** location–scale test combining standardised Wilcoxon "
            "and Mood (squared-rank) statistics — robust to non-normality and to unequal "
            "variances."
        ),
        "formula": "$$ C = z_L^2 + z_M^2, \\quad p \\text{ by permutation} $$",
        "decision_rules": ("- Reject when the observed C is extreme relative to its permutation null.",),
        "core_assumptions": ("- Independent samples; exchangeability under H₀ (used for the permutation null).",),
        "interpretation": "Significant ⇒ the groups differ in location and/or scale.",
        "example": "Comparing two groups when both the centre and the spread might differ.",
        "realworld_apps": "Robust two-sample testing without distributional assumptions.",
    },
    "weighted_logrank": {
        "name": "Weighted Log-Rank Test",
        "test_id": "weighted_logrank",
        "explanation": (
            "Compares survival curves with **weights** that emphasise different parts of "
            "follow-up: Gehan and Tarone–Ware weight early differences, Peto–Prentice the "
            "middle, and Fleming–Harrington (via ρ, γ) can target early (ρ>0) or late (γ>0) gaps."
        ),
        "formula": (
            "$$ Z = \\sum_j w_j \\left(d_{1j} - n_{1j}\\tfrac{d_j}{n_j}\\right), \\quad "
            "w_j = \\hat{S}(t_j-)^\\rho(1-\\hat{S}(t_j-))^\\gamma $$"
        ),
        "decision_rules": (
            "- χ² = Z²/V on 1 df; reject when p < α.\n"
            "- Use γ > 0 when curves are expected to separate **late** (e.g. delayed treatment effect)."
        ),
        "core_assumptions": ("- Non-informative censoring; proportional-hazards not required but weights should be pre-specified.",),
        "interpretation": (
            "A weighted log-rank can be significant when the standard log-rank is not (and "
            "vice versa), so the **weighting must be chosen before looking at the data**."
        ),
        "example": "An immunotherapy trial separating late → Fleming–Harrington with γ = 1.",
        "realworld_apps": "Oncology trials with delayed or crossing survival curves.",
    },
    "nelson_aalen": {
        "name": "Nelson–Aalen Cumulative Hazard",
        "test_id": "nelson_aalen",
        "explanation": (
            "A non-parametric estimate of the **cumulative hazard** Ĥ(t) = Σ dⱼ/nⱼ — the "
            "hazard analogue of the Kaplan–Meier survival curve, and useful when hazards "
            "are of more interest than survival."
        ),
        "formula": "$$ \\hat{H}(t) = \\sum_{t_j \\le t} \\frac{d_j}{n_j}, \\qquad \\hat{S}(t) = e^{-\\hat{H}(t)} $$",
        "decision_rules": ("- An estimator (with a confidence band), not a hypothesis test.",),
        "core_assumptions": ("- Non-informative censoring.",),
        "interpretation": (
            "A steeper cumulative hazard means higher event intensity. Crossing hazards show "
            "up clearly here and also motivate a **weighted** log-rank test."
        ),
        "example": "Comparing cumulative hazard between two exposure groups.",
        "realworld_apps": "Survival analysis, reliability / failure-time modelling.",
    },
    "actuarial_life_table": {
        "name": "Actuarial Life Table",
        "test_id": "actuarial_life_table",
        "explanation": (
            "The classical **life-table** (actuarial) estimate of survival: follow-up is "
            "divided into intervals and the conditional death probability is estimated per "
            "interval, assuming censoring is uniform within the interval."
        ),
        "formula": "$$ q_k = \\frac{d_k}{n_k - w_k/2}, \\qquad S_k = \\prod_{j\\le k}(1-q_j) $$",
        "decision_rules": ("- A descriptive estimate with a Greenwood-style standard error.",),
        "core_assumptions": ("- Uniform censoring within each interval; non-informative censoring.",),
        "interpretation": (
            "Reported as a table of n at risk, deaths, withdrawals, q, p and cumulative "
            "survival — the standard format in demography and clinical survival reports."
        ),
        "example": "A 5-year cancer survival table by yearly interval.",
        "realworld_apps": "Demography, epidemiology, clinical survival reporting.",
    },
    "nonlinear_curve_fit": {
        "name": "Nonlinear Curve Fit",
        "test_id": "nonlinear_curve_fit",
        "explanation": (
            "Fits a chosen nonlinear model to (x, y) data by least squares: exponential "
            "growth/decay, power, logarithmic, Michaelis–Menten, or a logistic sigmoid. "
            "Reports each parameter with a confidence interval, R², RMSE and AICc."
        ),
        "formula": (
            "$$ \\hat{\\theta} = \\arg\\min_\\theta \\sum_i (y_i - f(x_i;\\theta))^2, \\quad "
            "R^2 = 1 - \\tfrac{SS_{res}}{SS_{tot}} $$"
        ),
        "decision_rules": (
            "- Compare candidate models by **AICc** (lower is better) and inspect residuals.\n"
            "- A parameter whose 95% CI excludes 0 is usually needed in the model."
        ),
        "core_assumptions": (
            "- Independent errors with roughly constant variance.\n"
            "- The chosen functional form is plausible for the mechanism."
        ),
        "interpretation": (
            "Nonlinear fits estimate **mechanistic parameters** (rate constants, Vmax/Km, "
            "sigmoid midpoints) rather than just a slope. Always plot the fitted curve and "
            "the residuals."
        ),
        "example": "Fitting drug clearance (one-phase decay) to concentration–time data.",
        "realworld_apps": "Pharmacokinetics, enzyme kinetics, growth curves, calibration.",
    },
    "dose_response": {
        "name": "Dose–Response (4PL / 5PL)",
        "test_id": "dose_response",
        "explanation": (
            "Fits a **4- or 5-parameter logistic** curve to concentration–response data and "
            "estimates **EC50/IC50** — the concentration giving half the maximal effect — "
            "with a confidence interval."
        ),
        "formula": (
            "$$ y = Bottom + \\frac{Top-Bottom}{1 + (EC_{50}/x)^{Hill}} \\quad (\\text{4PL}) $$"
        ),
        "decision_rules": (
            "- EC50 is the key potency measure; a narrower CI means a better-determined potency.\n"
            "- Use the 5PL when the curve is asymmetric (steepness differs on each side)."
        ),
        "core_assumptions": (
            "- Monotonic sigmoidal response over a wide log-dose range; positive concentrations.\n"
            "- Independent, roughly homoscedastic errors."
        ),
        "interpretation": (
            "Compare potencies via EC50 ratios; the Hill slope reflects cooperativity "
            "(≈1 = simple binding). Curves are usually plotted on a log-x axis."
        ),
        "example": "Determining the IC50 of a compound from an inhibition assay.",
        "realworld_apps": "Pharmacology, toxicology, bioassay, high-throughput screening.",
    },
    "arima_forecast": {
        "name": "ARIMA / SARIMA Forecast",
        "test_id": "arima_forecast",
        "explanation": (
            "Fits an **ARIMA(p,d,q)** (optionally seasonal **SARIMA**) model to an ordered "
            "series and forecasts future values with a prediction interval. Auto-selection "
            "chooses (p,d,q) by AIC."
        ),
        "formula": (
            "$$ \\phi(B)(1-B)^d y_t = \\theta(B)\\,\\varepsilon_t, \\qquad "
            "\\varepsilon_t \\sim WN(0,\\sigma^2) $$"
        ),
        "decision_rules": (
            "- Choose the order by AIC/BIC (lower is better) and check the **Ljung–Box** "
            "test on residuals (p > .05 is good).\n"
            "- Difference (d) until the series is stationary."
        ),
        "core_assumptions": (
            "- Stationarity after differencing; residuals white noise.\n"
            "- Ordered, evenly spaced observations."
        ),
        "interpretation": (
            "The forecast is the model's conditional expectation; the interval widens with "
            "horizon. Always validate on a **held-out** tail, not random folds."
        ),
        "example": "Forecasting monthly demand with a seasonal ARIMA.",
        "realworld_apps": "Demand planning, epidemiology, finance, process monitoring.",
    },
    "exponential_smoothing": {
        "name": "Exponential Smoothing (Holt–Winters)",
        "test_id": "exponential_smoothing",
        "explanation": (
            "Holt–Winters exponential smoothing tracks a **level**, an optional **trend**, "
            "and an optional **seasonal** pattern, weighting recent observations more heavily."
        ),
        "formula": (
            "$$ \\ell_t = \\alpha y_t + (1-\\alpha)(\\ell_{t-1}+b_{t-1}) $$"
        ),
        "decision_rules": (
            "- Choose additive vs multiplicative by the data's structure and AIC.\n"
            "- Needs at least two full seasonal periods."
        ),
        "core_assumptions": ("- Level/trend/seasonality are reasonably stable over time.",),
        "interpretation": (
            "Simpler and often more robust than ARIMA for short series; the smoothing "
            "weights show how quickly the model adapts."
        ),
        "example": "Weekly sales forecasting with trend and seasonality.",
        "realworld_apps": "Business forecasting, inventory, monitoring.",
    },
    "seasonal_decomposition": {
        "name": "Seasonal Decomposition",
        "test_id": "seasonal_decomposition",
        "explanation": (
            "Separates a series into **trend**, **seasonal**, and **residual** components "
            "(additive or multiplicative) and reports how much variance each explains, plus "
            "the ACF."
        ),
        "formula": (
            "$$ y_t = T_t + S_t + R_t \\ (\\text{additive}) \\quad\\text{or}\\quad "
            "y_t = T_t \\times S_t \\times R_t $$"
        ),
        "decision_rules": (
            "- Use the multiplicative model when the seasonal swing grows with the level.\n"
            "- A large residual share means the series is mostly noise."
        ),
        "core_assumptions": ("- A stable seasonal pattern; at least two full periods.",),
        "interpretation": (
            "Read the seasonal component for **timing** and the variance shares for "
            "**importance**; the ACF reveals the period length and persistence."
        ),
        "example": "Decomposing monthly temperature or sales into trend and season.",
        "realworld_apps": "Economic series, climate, retail analytics.",
    },
    "penalized_regression": {
        "name": "Penalised Regression (Ridge / Lasso / Elastic-Net)",
        "test_id": "penalized_regression",
        "explanation": (
            "Linear regression with a **penalty** on the coefficients: ridge (L2) shrinks "
            "them, lasso (L1) can set them to exactly zero (variable selection), and "
            "elastic-net blends both. Useful with many or correlated predictors."
        ),
        "formula": (
            "$$ \\hat\\beta = \\arg\\min_\\beta \\; \\|y-X\\beta\\|^2 + \\alpha P(\\beta), \\quad "
            "P = \\|\\beta\\|_2^2 \\;\\text{or}\\; \\lambda\\|\\beta\\|_1+(1-\\lambda)\\|\\beta\\|_2^2 $$"
        ),
        "decision_rules": (
            "- Larger α ⇒ more shrinkage (and, for lasso, fewer retained variables).\n"
            "- Read the regularisation path to see how coefficients stabilise."
        ),
        "core_assumptions": ("- Linear model; standardising predictors puts penalties on a common scale.",),
        "interpretation": (
            "Regularisation trades a little bias for much lower variance — it is the "
            "standard fix for **collinearity and p ≫ n**."
        ),
        "example": "Predicting an outcome from hundreds of correlated biomarkers.",
        "realworld_apps": "High-dimensional regression, genomics, predictive modelling.",
    },
    "quantile_regression": {
        "name": "Quantile Regression",
        "test_id": "quantile_regression",
        "explanation": (
            "Estimates the **τ-quantile** of the outcome as a function of predictors — not "
            "just the mean. At τ = 0.5 it is median regression; other τ describe the tails."
        ),
        "formula": (
            "$$ \\hat\\beta = \\arg\\min_\\beta \\sum_i \\rho_\\tau(y_i - x_i'\\beta), \\quad "
            "\\rho_\\tau(u) = u(\\tau - I(u<0)) $$"
        ),
        "decision_rules": (
            "- Compare τ = 0.25/0.5/0.75 to see whether predictors act differently in the tails.\n"
            "- Robust to outliers and heteroscedasticity."
        ),
        "core_assumptions": ("- Independent observations; no normality requirement.",),
        "interpretation": (
            "A predictor that matters for the upper quantile but not the median reveals a "
            "**heterogeneous** effect — invisible to mean regression."
        ),
        "example": "Modelling how income predictors affect the 90th percentile of spending.",
        "realworld_apps": "Economics, health inequality, growth charts.",
    },
    "robust_regression": {
        "name": "Robust Regression (M-estimator)",
        "test_id": "robust_regression",
        "explanation": (
            "Fits a linear model while **down-weighting outliers** (Huber, Tukey biweight, "
            "etc.), so a few extreme points cannot distort the coefficients."
        ),
        "formula": (
            "$$ \\hat\\beta = \\arg\\min_\\beta \\sum_i \\rho\\!\\left(\\frac{y_i-x_i'\\beta}{\\hat\\sigma}\\right) $$"
        ),
        "decision_rules": (
            "- Compare with OLS: a large change in coefficients signals influential outliers.\n"
            "- The influence function controls how quickly weights fall."
        ),
        "core_assumptions": ("- Errors roughly symmetric; outliers are the exception, not the rule.",),
        "interpretation": (
            "Robust regression gives a fit driven by the **bulk** of the data, but report "
            "the outliers you are down-weighting."
        ),
        "example": "Estimating a calibration line with a few mis-recorded measurements.",
        "realworld_apps": "Analytical chemistry, quality, any data with contamination.",
    },
    "beta_regression": {
        "name": "Beta Regression",
        "test_id": "beta_regression",
        "explanation": (
            "Models a **bounded proportion** in (0,1) directly with a logit link, instead of "
            "transforming it or using OLS (which can predict outside [0,1])."
        ),
        "formula": "$$ \\log\\frac{\\mu_i}{1-\\mu_i} = x_i'\\beta, \\quad y_i \\sim \\mathrm{Beta}(\\mu_i\\phi, (1-\\mu_i)\\phi) $$",
        "decision_rules": ("- Coefficients are on the **log-odds** scale; exponentiate for odds ratios.",),
        "core_assumptions": ("- Outcomes strictly inside (0,1); a precision parameter handles spread.",),
        "interpretation": (
            "A significant coefficient changes the **expected proportion**; the precision φ "
            "captures how tightly values cluster around it."
        ),
        "example": "Modelling the proportion of a budget spent across regions.",
        "realworld_apps": "Ecology (cover), finance (portfolio shares), survey fractions.",
    },
    "zero_inflated_regression": {
        "name": "Zero-Inflated Regression",
        "test_id": "zero_inflated_regression",
        "explanation": (
            "A **two-part** count model: one part predicts *whether* a structural zero occurs "
            "(logit), the other the count mean. Use it when zeros exceed what Poisson/neg-bin "
            "predicts."
        ),
        "formula": "$$ E[y] = (1-\\pi)\\,\\mu, \\quad \\mu = e^{x'\\beta}, \\quad \\mathrm{logit}(\\pi) = z'\\gamma $$",
        "decision_rules": (
            "- `inflate_` terms describe the **structural-zero** probability.\n"
            "- Compare AIC with a plain Poisson/negative-binomial to justify the extra part."
        ),
        "core_assumptions": ("- Counts are non-negative integers; the two processes are distinct.",),
        "interpretation": (
            "Two questions are answered at once: *who is at risk of any event* (inflate part) "
            "and *how many events* among those at risk (count part)."
        ),
        "example": "Modelling dental caries counts with many disease-free children.",
        "realworld_apps": "Health services, ecology, insurance claims.",
    },
    "tobit_regression": {
        "name": "Tobit Regression (Censored)",
        "test_id": "tobit_regression",
        "explanation": (
            "Fits a linear model for a **latent** outcome that is only observed within limits "
            "(left/right censoring), e.g. a value floored at a detection limit."
        ),
        "formula": (
            "$$ \\ln L = \\sum_{uncens}\\ln\\phi(z_i) + \\sum_{left}\\ln\\Phi\\!\\left(\\tfrac{L-\\mu_i}{\\sigma}\\right)"
            " + \\sum_{right}\\ln\\!\\left[1-\\Phi\\!\\left(\\tfrac{U-\\mu_i}{\\sigma}\\right)\\right] $$"
        ),
        "decision_rules": (
            "- Specify the censoring limit(s); values at the limit are treated as censored.\n"
            "- OLS on censored values is biased toward zero — Tobit corrects this."
        ),
        "core_assumptions": ("- Normal, homoscedastic latent errors; the censoring limit is known.",),
        "interpretation": (
            "Coefficients describe the **latent** scale (before censoring), which is usually "
            "the quantity of scientific interest."
        ),
        "example": "Modelling true exposure when the assay has a detection floor.",
        "realworld_apps": "Econometrics, toxicology, any detection-limit or capped outcome.",
    },
    "r_bayes_ttest": {
        "name": "Bayesian t-test",
        "test_id": "r_bayes_ttest",
        "explanation": (
            "Compares one or two means by reporting a **Bayes factor** (the evidence for the "
            "alternative vs the null) and the **posterior distribution** of the effect size "
            "(Cohen's δ). Uses `BayesFactor::ttestBF` with the default Cauchy prior."
        ),
        "formula": "$$ BF_{10} = \\frac{p(\\text{data}\\mid H_1)}{p(\\text{data}\\mid H_0)} $$",
        "decision_rules": (
            "- BF₁₀ > 3 moderate, > 10 strong, > 30 very strong evidence for H₁.\n"
            "- BF₁₀ < 1 favours H₀ — the BF can **support the null**, unlike a p-value."
        ),
        "core_assumptions": ("- Independent (or paired) observations; a prior on the effect (Cauchy, default scale 0.707).",),
        "interpretation": (
            "The **credible interval** on δ has the direct reading “95% probability the effect "
            "lies here”. Report the BF *and* the posterior effect with its interval."
        ),
        "example": "A small pilot where a non-significant p-value still yields BF₁₀ = 4 for a real effect.",
        "realworld_apps": "Anywhere sample sizes are small or evidence for the null matters.",
    },
    "r_bayes_anova": {
        "name": "Bayesian ANOVA",
        "test_id": "r_bayes_anova",
        "explanation": (
            "Quantifies the evidence that group **means differ** (BF₁₀) via `BayesFactor::anovaBF`, "
            "with a posterior for the effect."
        ),
        "formula": "$$ BF_{10} = \\frac{\\int p(\\text{data}\\mid \\mu_g)\\,p(\\mu_g)\\,d\\mu_g}{\\int p(\\text{data}\\mid \\mu)\\,p(\\mu)\\,d\\mu} $$",
        "decision_rules": ("- BF₁₀ > 3/10/30 ⇒ moderate/strong/very-strong evidence for a group effect.",),
        "core_assumptions": ("- Independent observations; default g-prior on effects.",),
        "interpretation": "Report BF₁₀ with the posterior group effects and their credible intervals.",
        "example": "Comparing several treatment arms where a Bayes factor is preferred to an F-test.",
        "realworld_apps": "Clinical and experimental group comparisons.",
    },
    "r_bayes_regression": {
        "name": "Bayesian Linear Regression",
        "test_id": "r_bayes_regression",
        "explanation": (
            "Reports the Bayes factor for the full linear model vs the intercept-only model "
            "(`BayesFactor::lmBF`) and the posterior distribution of each coefficient."
        ),
        "formula": "$$ BF_{10} = \\frac{p(y\\mid X)}{p(y\\mid 1)} $$",
        "decision_rules": ("- A BF₁₀ > 3 indicates the predictors explain the outcome better than chance.",),
        "core_assumptions": ("- Linear model; default Zellner g-prior on coefficients.",),
        "interpretation": (
            "Coefficient credible intervals that exclude 0 indicate effects with high posterior "
            "probability; the BF summarises the model as a whole."
        ),
        "example": "Confirming a regression is supported even with modest n.",
        "realworld_apps": "Predictive modelling with formal evidence for the model.",
    },
    "r_bayes_correlation": {
        "name": "Bayesian Correlation",
        "test_id": "r_bayes_correlation",
        "explanation": (
            "Bayes factor and posterior for the **correlation** ρ (`BayesFactor::correlationBF`), "
            "with a credible interval that respects ρ ∈ (−1, 1)."
        ),
        "formula": "$$ BF_{10} = \\frac{p(\\text{data}\\mid \\rho \\neq 0)}{p(\\text{data}\\mid \\rho = 0)} $$",
        "decision_rules": ("- BF₁₀ > 3/10 ⇒ moderate/strong evidence for a non-zero correlation.",),
        "core_assumptions": ("- Bivariate normality; stretched-beta prior on ρ.",),
        "interpretation": "Report the posterior median ρ with its 95% credible interval and the BF.",
        "example": "Establishing evidence for a correlation in a small sample.",
        "realworld_apps": "Psychometrics, biomarker association studies.",
    },
    "r_bayes_proportion": {
        "name": "Bayesian Binomial Test",
        "test_id": "r_bayes_proportion",
        "explanation": (
            "Bayes factor for a **proportion** against a null value (`BayesFactor::proportionBF`), "
            "with a posterior for the success probability."
        ),
        "formula": "$$ BF_{10} = \\frac{\\int \\text{Bin}(y; n, p)\\,\\pi(p)\\,dp}{\\text{Bin}(y; n, p_0)} $$",
        "decision_rules": ("- BF₁₀ > 3/10 ⇒ moderate/strong evidence that the proportion differs from p₀.",),
        "core_assumptions": ("- Independent Bernoulli trials; default stretched-beta prior.",),
        "interpretation": "Report the posterior median probability with a credible interval and the BF.",
        "example": "A single-arm study testing whether the response rate exceeds 50%.",
        "realworld_apps": "Single-arm trials, conversion rates, diagnostic yield.",
    },
})
# Catalog pages for the analyses that had none (post-hoc tests, laboratory,
# SPC, reliability, time series, Explore & Describe and Tabulation).
from registry_details_more import MORE_REGISTRY_DETAILS  # noqa: E402

for _tid, _page in MORE_REGISTRY_DETAILS.items():
    if _tid in REGISTRY_DETAILS:
        raise ValueError(f"duplicate catalog page: {_tid}")
    REGISTRY_DETAILS[_tid] = _page
