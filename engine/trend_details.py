"""Catalog detail pages for the trend / time-series / circular domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_seasonal_mann_kendall": {
        "name": "Seasonal Mann-Kendall Trend Test",
        "test_id": "r_seasonal_mann_kendall",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **seasonal** (Hirsch-Slack) extension of the Mann-Kendall test. "
            "The series is split into seasons of a fixed period, a Mann-Kendall "
            "statistic is computed within each season, and the seasonal statistics "
            "are summed. This removes the confounding effect of a repeating "
            "seasonal cycle when testing for a **monotonic trend**. $H_0$: there is "
            "no monotonic trend within any season."
        ),
        "formula": (
            "$$ S = \\sum_{g=1}^{\\omega} S_g, \\qquad "
            "\\mathrm{Var}(S) = \\sum_{g=1}^{\\omega} \\mathrm{Var}(S_g) $$\n\n"
            "$$ Z = \\frac{S - \\mathrm{sgn}(S)}{\\sqrt{\\mathrm{Var}(S)}} $$\n\n"
            "with :orange[$\\omega$] the number of seasons and :orange[$S_g$] the "
            "within-season Mann-Kendall statistic."
        ),
        "decision_rules": (
            "- Reject $H_0$ (seasonal trend present) when :orange[$p < \\alpha$].\n"
            "- A positive :orange[$Z$] (and Sen slope) indicates an increasing trend; "
            "negative indicates a decreasing trend.\n"
            "- Choose the frequency to match the true cycle (e.g. 12 for monthly data)."
        ),
        "core_assumptions": (
            "- Observations are **ordered in time** and the seasonal period is known.\n"
            "- Within a season the observations are independent (no serial correlation).\n"
            "- Distribution-free — no normality requirement."
        ),
        "interpretation": (
            "A significant $Z$ means at least one season carries a monotonic trend "
            "beyond what seasonality alone explains. Report the seasonal Sen slope as "
            "the robust magnitude (units of the series per time step)."
        ),
        "example": "Monthly river-flow records spanning 20 years are tested for an upward trend while allowing for the annual flood cycle.",
        "realworld_apps": "Hydrology, climate series, air-quality monitoring, and any monthly/quarterly indicator with a strong seasonal cycle.",
    },
    "r_theil_sen": {
        "name": "Theil-Sen Slope Estimate",
        "test_id": "r_theil_sen",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Theil-Sen** estimator of a linear trend: the median of all "
            "pairwise slopes between observations. It is highly robust to outliers "
            "and non-normality, and comes with a distribution-free confidence "
            "interval (the Sen interval). $H_0$: the true slope is zero."
        ),
        "formula": (
            "$$ \\hat{\\beta} = \\mathrm{median}_{i<j}\\left( "
            "\\frac{x_j - x_i}{j - i} \\right) $$\n\n"
            "with :orange[$x_i$] the series values and :orange[$j-i$] the time gap "
            "between the pair."
        ),
        "decision_rules": (
            "- Reject $H_0$ (trend present) when :orange[$p < \\alpha$].\n"
            "- The confidence interval excludes zero exactly when the trend is "
            "significant.\n"
            "- Interpret the slope in the series' units per time step."
        ),
        "core_assumptions": (
            "- Observations are ordered in time.\n"
            "- Trend is monotonic (linear) over the series.\n"
            "- No distributional assumption; robust to outliers."
        ),
        "interpretation": (
            "The median pairwise slope gives an outlier-resistant trend magnitude; "
            "its CI shows the plausible range. It complements the Mann-Kendall "
            "p-value with an effect size."
        ),
        "example": "A robust annual warming rate is estimated from a noisy 50-year temperature record containing several outlier years.",
        "realworld_apps": "Environmental trend estimation, sensor-drift detection, econometric time-series trends.",
    },
    "r_phillips_perron": {
        "name": "Phillips-Perron Unit-Root Test",
        "test_id": "r_phillips_perron",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Phillips-Perron** test checks whether a time series has a unit "
            "root (is non-stationary), using a non-parametric correction for serial "
            "correlation and heteroscedasticity instead of adding lagged differences "
            "as the ADF test does. $H_0$: the series has a unit root."
        ),
        "formula": (
            "$$ y_t = \\alpha + \\rho\\, y_{t-1} + \\varepsilon_t, \\qquad "
            "Z(\\alpha) = n(\\hat{\\rho} - 1) - \\text{correction} $$\n\n"
            "the statistic (either :orange[$Z(\\alpha)$] or :orange[$Z(t_\\alpha)$]) "
            "is compared with the Dickey-Fuller critical values."
        ),
        "decision_rules": (
            "- Reject $H_0$ (stationary) when :orange[$p < \\alpha$].\n"
            "- Failure to reject ⇒ the series needs differencing before ARIMA/regression.\n"
            "- Use together with KPSS (opposite null) for a robustness check."
        ),
        "core_assumptions": (
            "- Time-ordered observations; the truncation lag is chosen automatically.\n"
            "- The non-parametric correction assumes the process satisfies mild "
            "mixing conditions (serial correlation allowed)."
        ),
        "interpretation": (
            "A small p-value supports stationarity; a large p-value means the series "
            "behaves like a random walk. Pair the result with a plot and the KPSS test "
            "before deciding to difference."
        ),
        "example": "A stock-price level fails to reject the unit root (p = 0.6), so the analyst models the differenced return series instead.",
        "realworld_apps": "Macroeconomic and financial time-series pre-tests before ARIMA, VAR, or cointegration analysis.",
    },
    "r_buishand": {
        "name": "Buishand Range Homogeneity Test",
        "test_id": "r_buishand",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Buishand range** test detects a single **change point** (shift in "
            "the mean) in a series of ordered observations. It compares the "
            "rescaled partial sums of deviations from the mean with their expected "
            "range. $H_0$: the series is homogeneous (no change point)."
        ),
        "formula": (
            "$$ R = \\max_{0 \\le k \\le n} \\sum_{i=1}^{k}(x_i - \\bar{x}) "
            "- \\min_{0 \\le k \\le n} \\sum_{i=1}^{k}(x_i - \\bar{x}) $$\n\n"
            "$$ \\text{statistic} = \\frac{R}{s\\sqrt{n}} $$\n\n"
            "with :orange[$\\bar{x}$] the mean and :orange[$s$] the standard deviation."
        ),
        "decision_rules": (
            "- Reject $H_0$ (change point present) when :orange[$p < \\alpha$].\n"
            "- The probable change point :orange[$K$] maximizes the partial-sum "
            "deviation.\n"
            "- The p-value is obtained by Monte-Carlo simulation (M replicates)."
        ),
        "core_assumptions": (
            "- Ordered observations with an approximately constant variance.\n"
            "- Tests for a **single** change in the mean; use segmentation for multiple breaks."
        ),
        "interpretation": (
            "A significant result localizes a shift in the series' level, useful for "
            "detecting regime changes, sensor recalibration, or instrument drift."
        ),
        "example": "A rainfall station's records show a shift around the year a new gauge was installed — Buishand flags the break.",
        "realworld_apps": "Climate-homogeneity testing, hydrology, quality-control records, and sensor calibration monitoring.",
    },
    "r_snht": {
        "name": "Standard Normal Homogeneity Test (SNHT)",
        "test_id": "r_snht",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Standard Normal Homogeneity Test** (Alexandersson) detects a "
            "single change point by comparing the means before and after every "
            "candidate split. It is especially sensitive to a shift near the middle "
            "of a series. $H_0$: the series is homogeneous."
        ),
        "formula": (
            "$$ T = \\max_{1 \\le k < n} \\left[ k\\,\\bar{z}_1^2 + (n-k)\\,\\bar{z}_2^2 \\right] $$\n\n"
            "where :orange[$\\bar{z}_1$] and :orange[$\\bar{z}_2$] are the standardized "
            "means of the two segments and :orange[$k$] is the split position."
        ),
        "decision_rules": (
            "- Reject $H_0$ (change point present) when :orange[$p < \\alpha$].\n"
            "- The split maximizing :orange[$T$] estimates the change point.\n"
            "- The p-value comes from Monte-Carlo simulation (M replicates)."
        ),
        "core_assumptions": (
            "- Ordered observations, approximately normal segments.\n"
            "- A single change point in the mean."
        ),
        "interpretation": (
            "A large $T$ marks a clear level shift; combine with the estimated change "
            "point to segment the series or to flag a suspect instrument period."
        ),
        "example": "A lab screens 30 years of daily temperature readings for a step change caused by a relocated weather station.",
        "realworld_apps": "Climate data homogenization, environmental monitoring networks, and long-term industrial process records.",
    },
    "r_rayleigh_test": {
        "name": "Rayleigh Test of Circular Uniformity",
        "test_id": "r_rayleigh_test",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Rayleigh test** asks whether angles on a circle are uniformly "
            "distributed or cluster around a preferred direction. It is the standard "
            "omnibus test for circular data (wind directions, times of day, "
            "orientations). $H_0$: the angles are uniformly distributed."
        ),
        "formula": (
            "$$ \\bar{R} = \\frac{1}{n}\\sqrt{\\left(\\sum_{i=1}^{n}\\cos\\theta_i\\right)^2 "
            "+ \\left(\\sum_{i=1}^{n}\\sin\\theta_i\\right)^2} $$\n\n"
            "$$ p \\approx \\exp\\left(\\sqrt{1 + 4n\\bar{R}^2} - "
            "\\left(1 + 2n\\bar{R}^2\\right)\\right) $$\n\n"
            "with :orange[$\\theta_i$] the angles and :orange[$\\bar{R}$] the mean "
            "resultant length ($0$ = uniform, $1$ = concentrated)."
        ),
        "decision_rules": (
            "- Reject $H_0$ (non-uniform) when :orange[$p < \\alpha$].\n"
            "- :orange[$\\bar{R}$] near 0 ⇒ uniform; near 1 ⇒ strongly unimodal.\n"
            "- Set the angle units to match the data (degrees or radians)."
        ),
        "core_assumptions": (
            "- Independent angle measurements on the same circle.\n"
            "- The alternative is unimodal (a single preferred direction)."
        ),
        "interpretation": (
            "A significant result means the angles have a mean direction; follow up "
            "with the mean direction and concentration to describe it. A "
            "non-significant result is consistent with isotropy."
        ),
        "example": "Testing whether hurricane approach directions or animal movement bearings deviate from random.",
        "realworld_apps": "Meteorology (wind direction), ecology (animal orientation), chronobiology (time-of-day clustering).",
    },
    "r_watson_u2": {
        "name": "Watson's U² Test of Circular Uniformity",
        "test_id": "r_watson_u2",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Watson's U²** is a Cramér-von Mises-type goodness-of-fit test for "
            "circular uniformity that is sensitive to **multimodal** departures "
            "(e.g. two opposite directions) as well as to a single shift. $H_0$: the "
            "angles are uniformly distributed on the circle."
        ),
        "formula": (
            "$$ U^2 = \\sum_{i=1}^{n}\\left( F_n(\\theta_i) - F(\\theta_i) - \\bar{F} "
            "\\right)^2 + \\frac{1}{12n} $$\n\n"
            "with :orange[$F_n$] the empirical circular CDF, :orange[$F$] the uniform "
            "CDF, and :orange[$\\bar{F}$] its mean."
        ),
        "decision_rules": (
            "- Compare :orange[$U^2$] with Stephens' critical values: "
            "$0.152\\,(10\\%)$, $0.187\\,(5\\%)$, $0.221\\,(2.5\\%)$, $0.267\\,(1\\%)$.\n"
            "- A :orange[$p$-value below $\\alpha$] rejects uniformity.\n"
            "- Requires at least 8 observations."
        ),
        "core_assumptions": (
            "- Independent angle measurements; :orange[$n \\ge 8$].\n"
            "- Detects any departure from uniformity (not only unimodal shifts)."
        ),
        "interpretation": (
            "Because it is omnibus, Watson's U² can reject uniformity when the data "
            "are bimodal — a pattern the Rayleigh test may miss. Use it alongside "
            "Rayleigh and a rose diagram."
        ),
        "example": "Checking whether radio-tagged animals' headings are bimodal (north–south migration) rather than uniform.",
        "realworld_apps": "Ecology and biology (orientation), geosciences (fracture orientations), and time-of-day event studies.",
    },
}
