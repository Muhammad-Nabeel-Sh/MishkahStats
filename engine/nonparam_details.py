"""Catalog detail pages for the extended non-parametric domain."""

from __future__ import annotations

# Shared finder criteria for the two-sample location/scale tests.
_TWO = {
    "objective": "Comparison",
    "dependent_var": ["Continuous", "Ordinal"],
    "independent_var": "Categorical",
    "groups": "2",
    "relation": "Independent",
    "distribution": "Non-normal",
}

# Shared finder criteria for the k-sample tests (independent groups).
_K = {
    "objective": "Comparison",
    "dependent_var": ["Continuous", "Ordinal"],
    "independent_var": "Categorical",
    "groups": "More than 2",
    "relation": "Independent",
    "distribution": "Non-normal",
}

# Shared finder criteria for the blocked k-sample tests (related samples).
_K_BLOCKED = {
    "objective": "Comparison",
    "dependent_var": ["Continuous", "Ordinal"],
    "independent_var": "Categorical",
    "groups": "More than 2",
    "relation": "Dependent",
    "distribution": "Non-normal",
}


DETAILS: dict[str, dict] = {
    "r_bws_test": {
        **_TWO,
        "name": "Baumgartner–Weiss–Schindler Test",
        "test_id": "r_bws_test",
        "explanation": (
            "The **Baumgartner–Weiss–Schindler (BWS)** test is a powerful "
            "omnibus two-sample test that is sensitive to differences in "
            "*location*, *scale* and *shape*. It ranks the pooled observations "
            "and compares the two groups with a statistic based on the sum of "
            "rank distances."
        ),
        "formula": "$$ B = \\sum_{i=1}^{n_1}\\sum_{j=1}^{n_2} \\phi_{ij} $$",
        "decision_rules": (
            "- Reject H₀ when the B statistic exceeds the critical value "
            "(p < α).\n"
            "- A significant result means the distributions differ in some way, "
            "not necessarily the mean."
        ),
        "core_assumptions": (
            "- Independent random samples; continuous (or ordered) data.\n"
            "- No assumption of normality or equal variance.",
        ),
        "interpretation": (
            "A significant BWS test indicates the two distributions are not "
            "identical; follow up with location- and scale-specific tests."
        ),
        "example": "Comparing the distributions of two measurement methods.",
        "realworld_apps": (
            "Quality control, biomedical assays, A/B testing where any "
            "distributional difference matters."
        ),
    },
    "r_siegel_tukey": {
        **_TWO,
        "name": "Siegel–Tukey Test for Scale",
        "test_id": "r_siegel_tukey",
        "explanation": (
            "The **Siegel–Tukey** test compares the *variability* (scale) of two "
            "independent samples. The pooled values are ranked alternately from "
            "both ends (1 to the smallest, 2 and 3 to the two largest, 4 and 5 to the "
            "next two smallest, ...), so extreme values get low ranks; a Wilcoxon "
            "rank-sum test on these ranks follows. It assumes the two medians are equal."
        ),
        "formula": "$$ ST = \\sum_{i \\in 1} R^{ST}_i $$",
        "decision_rules": (
            "- Reject H₀ of equal variability when p < α.\n"
            "- Report the mean ranks of the two samples to see which is more "
            "variable."
        ),
        "core_assumptions": (
            "- Two independent samples of ordinal or continuous data.\n"
            "- Sensitive to differences in *spread*, not location.",
        ),
        "interpretation": (
            "A significant result means one sample is more dispersed than the "
            "other; it says nothing about their medians."
        ),
        "example": "Testing whether machine A produces more variable parts than B.",
        "realworld_apps": "Process variability, measurement precision, finance risk.",
    },
    "r_moses_test": {
        **_TWO,
        "name": "Moses Test of Extreme Reactions",
        "test_id": "r_moses_test",
        "explanation": (
            "The **Moses** test compares *dispersion* without assuming equal "
            "locations. It counts how far the observations of one group extend "
            "beyond the range of the other, and is robust to a few outliers."
        ),
        "formula": "$$ S = \\sum_i R_i \\;(\\text{span ranks of the target group}) $$",
        "decision_rules": (
            "- Reject H₀ of equal spread when p < α.\n"
            "- One-sided variants test which group shows the extreme reactions."
        ),
        "core_assumptions": (
            "- Two independent samples; ordinal or continuous data.\n"
            "- Does **not** require equal medians.",
        ),
        "interpretation": (
            "A significant result indicates one group has a wider range of "
            "responses (more extreme values)."
        ),
        "example": "Comparing response variability between two treatments.",
        "realworld_apps": "Clinical trials, psychological scale dispersion, reliability.",
    },
    "r_conover_squared_ranks": {
        **_TWO,
        "name": "Conover Squared-Ranks Test (Scale)",
        "test_id": "r_conover_squared_ranks",
        "explanation": (
            "The **Conover squared-ranks (Conover–Iman)** test compares the "
            "variances of two independent samples. Deviations from the group "
            "means are ranked and squared, giving a scale-sensitive statistic."
        ),
        "formula": (
            "$$ Z = \\frac{\\sum_i R_i^2 - E\\!\\left[\\sum R_i^2\\right]}"
            "{\\sqrt{\\operatorname{Var}\\!\\left[\\sum R_i^2\\right]}} $$"
        ),
        "decision_rules": (
            "- Reject H₀: V(Y₁)/V(Y₂) = 1 when p < α.\n"
            "- More robust than the F-test when distributions are non-normal."
        ),
        "core_assumptions": (
            "- Two independent samples; continuous data.\n"
            "- Mean-centering within each sample; sensitive to scale only.",
        ),
        "interpretation": (
            "A significant result means the two samples have different "
            "variances (spreads)."
        ),
        "example": "Testing homogeneity of variance before an ANOVA.",
        "realworld_apps": "Assumption checks, comparing measurement error, biostatistics.",
    },
    "r_fligner_policello": {
        **_TWO,
        "name": "Fligner–Policello Test",
        "test_id": "r_fligner_policello",
        "explanation": (
            "A robust rank test for **stochastic equality** of two independent "
            "samples. Unlike the Mann–Whitney test it does **not** assume equal "
            "shapes/variances (a Behrens–Fisher-style robust alternative to "
            "Brunner–Munzel)."
        ),
        "formula": (
            "$$ FP = \\frac{\\bar{P} - \\bar{Q}}{\\sqrt{V_P/m + V_Q/n}} $$"
        ),
        "decision_rules": (
            "- Reject H₀: P(X > Y) = ½ when p < α.\n"
            "- Use when group variances differ; compare with Brunner–Munzel."
        ),
        "core_assumptions": (
            "- Two independent samples; continuous (or ordinal) data.\n"
            "- No equal-variance assumption; sensitive to location/probability."
        ),
        "interpretation": (
            "A significant result means one group's values tend to exceed the "
            "other's (stochastic inequality), without assuming equal spread."
        ),
        "example": "Comparing two treatments with clearly different variabilities.",
        "realworld_apps": "Robust clinical comparisons, skewed outcome data.",
    },
    "r_exact_wilcoxon": {
        **_TWO,
        "name": "Exact Wilcoxon–Mann–Whitney Test",
        "test_id": "r_exact_wilcoxon",
        "explanation": (
            "The **Wilcoxon–Mann–Whitney** rank-sum test computed with an "
            "**exact** conditional permutation distribution. When the exact "
            "permutation space is infeasible (large n or heavy ties) the test "
            "automatically falls back to the asymptotic approximation."
        ),
        "formula": "$$ Z = \\frac{W - E[W]}{\\sqrt{\\operatorname{Var}[W]}} $$",
        "decision_rules": (
            "- Reject H₀ of equal distributions when p < α.\n"
            "- The exact p-value does not rely on a large-sample approximation."
        ),
        "core_assumptions": (
            "- Two independent samples; ordinal or continuous data.\n"
            "- Distributions assumed to differ only by a location shift.",
        ),
        "interpretation": (
            "A significant result means the two groups differ in central "
            "tendency; report the median difference and effect size."
        ),
        "example": "Comparing two small treatment groups where exact inference matters.",
        "realworld_apps": "Small clinical samples, exact p-values for regulatory work.",
    },
    "r_cox_stuart": {
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "independent_var": "None",
        "groups": "1",
        "relation": "Independent",
        "distribution": "Non-normal",
        "name": "Cox–Stuart Trend Test",
        "test_id": "r_cox_stuart",
        "explanation": (
            "The **Cox–Stuart** test detects a monotone **trend** in an ordered "
            "series. Values are split at the median and pairs across the series "
            "are counted to see whether signs agree more than chance."
        ),
        "formula": "$$ S = \\#\\{(i, j): i < j,\\; (x_i - m)(x_j - m) > 0\\} $$",
        "decision_rules": (
            "- Reject H₀ of randomness (no trend) when p < α.\n"
            "- The alternative is either an increasing or decreasing trend."
        ),
        "core_assumptions": (
            "- Observations are ordered (e.g. by time).\n"
            "- Independent observations; distribution-free.",
        ),
        "interpretation": (
            "A significant result indicates a systematic upward or downward "
            "trend across the sequence."
        ),
        "example": "Testing whether monthly defect counts drift upward over a year.",
        "realworld_apps": "Quality monitoring, environmental series, sales trends.",
    },
    "r_pitman_morgan": {
        "objective": "Comparison",
        "dependent_var": ["Continuous", "Ordinal"],
        "independent_var": "None",
        "groups": "2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "name": "Pitman–Morgan Test for Paired Variances",
        "test_id": "r_pitman_morgan",
        "explanation": (
            "The **Pitman–Morgan** test compares the variances of two **paired** "
            "measurements, accounting for their correlation. It is the paired "
            "analogue of the variance-ratio test."
        ),
        "formula": (
            "$$ t = \\frac{(s_x^2 - s_y^2)\\sqrt{n-2}}"
            "{2\\,s_x s_y \\sqrt{1 - r^2}}, \\quad df = n - 2 $$"
        ),
        "decision_rules": (
            "- Reject H₀: σₓ² = σ_y² when p < α.\n"
            "- Report the variance ratio and the paired correlation r."
        ),
        "core_assumptions": (
            "- Paired observations from a bivariate normal population.\n"
            "- The test is sensitive to the correlation between pairs.",
        ),
        "interpretation": (
            "A significant result means the two measurements have different "
            "variability despite being correlated."
        ),
        "example": "Comparing the precision of two devices measuring the same items.",
        "realworld_apps": "Method-comparison studies, repeated measures precision.",
    },
    "r_brown_forsythe_anova": {
        **_K,
        "name": "Brown–Forsythe (ANOVA) Test",
        "test_id": "r_brown_forsythe_anova",
        "explanation": (
            "The **Brown–Forsythe** test is a robust alternative to the one-way "
            "ANOVA that replaces each observation with its absolute deviation "
            "from the group **median**, then runs an ANOVA on those values."
        ),
        "formula": (
            "$$ F = \\frac{\\sum_i n_i(\\bar{z}_i - \\bar{z})^2/(k-1)}"
            "{\\sum_i \\sum_j (z_{ij} - \\bar{z}_i)^2/(N-k)},"
            "\\quad z_{ij} = |y_{ij} - \\tilde{y}_i| $$"
        ),
        "decision_rules": (
            "- Reject H₀ of equal group means when p < α.\n"
            "- Prefer over classic ANOVA when variances are unequal."
        ),
        "core_assumptions": (
            "- Independent groups; continuous outcome.\n"
            "- Robust to non-normality and heteroscedasticity.",
        ),
        "interpretation": (
            "A significant result indicates at least one group mean differs; "
            "follow with robust post-hoc comparisons."
        ),
        "example": "Comparing test scores across three schools with unequal variances.",
        "realworld_apps": "Education, psychology, any multi-group mean comparison.",
    },
    "r_alexander_govern": {
        **_K,
        "name": "Alexander–Govern Test",
        "test_id": "r_alexander_govern",
        "explanation": (
            "The **Alexander–Govern** test is a robust k-sample test of equal "
            "means for data with unequal variances and non-normality. It pools "
            "weighted, studentised group mean differences."
        ),
        "formula": (
            "$$ A = \\sum_{i=1}^{k} w_i\\, \\xi_i^2,"
            "\\quad w_i = 1/\\operatorname{Var}(\\hat{\\xi}_i) $$"
        ),
        "decision_rules": (
            "- Reject H₀ of equal means when p < α.\n"
            "- Behaves like a heteroscedastic ANOVA without a normality assumption."
        ),
        "core_assumptions": (
            "- Independent groups; continuous outcome.\n"
            "- No assumption of equal variances.",
        ),
        "interpretation": (
            "A significant result means the group means are not all equal; the "
            "test is robust to skew and unequal spread."
        ),
        "example": "Comparing mean incomes across regions with very different spreads.",
        "realworld_apps": "Economics, social science, clinical subgroup comparisons.",
    },
    "r_van_der_waerden": {
        **_K,
        "name": "Van der Waerden Normal-Scores Test",
        "test_id": "r_van_der_waerden",
        "explanation": (
            "The **Van der Waerden** test is a k-sample rank test that uses "
            "**normal scores** (Φ⁻¹ of the relative ranks) instead of raw ranks, "
            "giving near-optimal power for normal data while remaining "
            "distribution-free."
        ),
        "formula": (
            "$$ T = \\sum_{i=1}^{k} \\frac{S_i^2}{n_i},"
            "\\quad S_i = \\sum_{j \\in i} \\Phi^{-1}\\!\\left(\\frac{R_j}{N+1}\\right) $$"
        ),
        "decision_rules": (
            "- Reject H₀ of equal locations when p < α.\n"
            "- More powerful than Kruskal–Wallis under normality.",
        ),
        "core_assumptions": (
            "- Independent groups; ordinal or continuous data.\n"
            "- Continuous distribution (ties handled by mid-ranks).",
        ),
        "interpretation": (
            "A significant result indicates the groups differ in location; "
            "compare normal-score means for direction."
        ),
        "example": "Comparing ranked satisfaction across four product variants.",
        "realworld_apps": "Marketing, survey research, bioequivalence screening.",
    },
    "r_k_sample_ad": {
        **_K,
        "name": "k-Sample Anderson–Darling Test",
        "test_id": "r_k_sample_ad",
        "explanation": (
            "The **k-sample Anderson–Darling** test compares whether several "
            "samples come from a **common distribution**, with extra weight in "
            "the tails. It detects differences in location, scale or shape."
        ),
        "formula": (
            "$$ AD = \\sum_{i=1}^{k} n_i \\int \\frac{(F_i(x) - F(x))^2}"
            "{F(x)(1 - F(x))}\\, dF(x) $$"
        ),
        "decision_rules": (
            "- Reject H₀ of a common distribution when p < α.\n"
            "- Version 1 of the criterion is reported by default."
        ),
        "core_assumptions": (
            "- Independent samples; continuous data (ties reduce power).\n"
            "- No distributional form is assumed.",
        ),
        "interpretation": (
            "A significant result means the samples do not share one "
            "distribution; inspect ECDFs to locate the difference."
        ),
        "example": "Testing whether three suppliers' parts share one distribution.",
        "realworld_apps": "Manufacturing, ecology, genomics (differential expression).",
    },
    "r_quade": {
        **_K_BLOCKED,
        "name": "Quade Test (Blocked)",
        "test_id": "r_quade",
        "explanation": (
            "The **Quade** test extends the Friedman test by weighting each "
            "block according to its range, so blocks that discriminate better "
            "between treatments count more. It is a non-parametric test for "
            "several treatments in randomised complete blocks."
        ),
        "formula": (
            "$$ Q = \\frac{(k-1)\\sum_i S_i^2}"
            "{\\sum_{j}\\sum_i \\left(R_{ij} - \\frac{k+1}{2}\\right)^2} $$"
        ),
        "decision_rules": (
            "- Reject H₀ of equal treatment effects when p < α.\n"
            "- A block / subject variable is required (complete block design)."
        ),
        "core_assumptions": (
            "- Each block contains every treatment (complete blocks).\n"
            "- Ordinal or continuous responses; block effects removed by ranking.",
        ),
        "interpretation": (
            "A significant result indicates a treatment effect after adjusting "
            "for blocks; use post-hoc comparisons for direction."
        ),
        "example": "Comparing four formulations tested by the same panel of raters.",
        "realworld_apps": "Sensory panels, repeated-measures experiments, agriculture.",
    },
    "r_durbin": {
        **_K_BLOCKED,
        "name": "Durbin Test (Balanced Incomplete Blocks)",
        "test_id": "r_durbin",
        "explanation": (
            "The **Durbin** test is the non-parametric analysis for a **balanced "
            "incomplete block design**, where each block contains only a subset "
            "of the treatments but every pair occurs equally often."
        ),
        "formula": "$$ D = \\frac{12}{bk(k+1)}\\sum_{i} R_i^2 - 3b(k+1) $$",
        "decision_rules": (
            "- Reject H₀ of equal treatment effects when p < α.\n"
            "- The design must be balanced across blocks and treatments."
        ),
        "core_assumptions": (
            "- Balanced incomplete blocks: each treatment appears in the same "
            "number of blocks and each pair of treatments co-occurs equally.\n"
            "- Ordinal or continuous responses.",
        ),
        "interpretation": (
            "A significant result indicates a treatment effect in the incomplete "
            "block design; use adjusted post-hoc comparisons."
        ),
        "example": "Ranking six blends when each taster can only try three.",
        "realworld_apps": "Sensory analysis, taste tests, incomplete block experiments.",
    },
    "r_skillings_mack": {
        **_K_BLOCKED,
        "name": "Skillings–Mack Test",
        "test_id": "r_skillings_mack",
        "explanation": (
            "The **Skillings–Mack** test generalises the Friedman and Durbin "
            "tests to **unbalanced** block designs, where blocks may contain "
            "different numbers of treatments and treatments need not be equally "
            "replicated."
        ),
        "formula": "$$ SM = \\sum_{i} \\frac{\\left(\\sum_j a_{ij} R_{ij}\\right)^2}{v_i} $$",
        "decision_rules": (
            "- Reject H₀ of equal treatment effects when p < α.\n"
            "- Works even when some treatment comparisons are missing."
        ),
        "core_assumptions": (
            "- Randomised block design that may be unbalanced or incomplete.\n"
            "- Ordinal or continuous responses; block effects removed by ranking.",
        ),
        "interpretation": (
            "A significant result indicates a treatment effect in an unbalanced "
            "block design; pairwise comparisons locate the differences."
        ),
        "example": "Comparing many treatments when not every subject sees each one.",
        "realworld_apps": "Clinical crossover studies, sports rankings, surveys.",
    },
    "r_cvm_two_sample": {
        **_TWO,
        "name": "Two-Sample Cramér–von Mises Test",
        "test_id": "r_cvm_two_sample",
        "explanation": (
            "An omnibus two-sample test based on the **Cramér–von Mises** "
            "distance between the two empirical CDFs. Sensitive to differences in "
            "location, scale and shape (not just a shift)."
        ),
        "formula": (
            "$$ T = \\frac{mn}{N^2}\\sum_{i=1}^{N}\\big(F_m(z_i) - F_n(z_i)\\big)^2 $$"
        ),
        "decision_rules": (
            "- Reject H₀: F = G when p < α.\n"
            "- More powerful than Kolmogorov–Smirnov for broad distributional shifts."
        ),
        "core_assumptions": (
            "- Two independent samples; continuous or ordinal data.\n"
            "- Distribution-free (permutation p-value)."
        ),
        "interpretation": (
            "A significant result means the two samples differ in distribution "
            "(any of location, scale or shape)."
        ),
        "example": "Comparing two labs' measurement distributions.",
        "realworld_apps": "Omnibus distribution comparison in biostatistics and engineering.",
    },
    "r_epps_singleton": {
        **_TWO,
        "name": "Epps–Singleton Test",
        "test_id": "r_epps_singleton",
        "explanation": (
            "An omnibus two-sample test based on the **empirical characteristic "
            "function (ECF)**. It is sensitive to differences in any moment "
            "(mean, variance, skewness, kurtosis) and works for discrete and "
            "continuous data."
        ),
        "formula": (
            "$$ W = \\mathbf{d}'\\!\\left[\\left(\\tfrac{1}{m}+\\tfrac{1}{n}"
            "\\right)V\\right]^{-1}\\!\\mathbf{d} $$"
        ),
        "decision_rules": (
            "- Reject H₀: F = G when p < α.\n"
            "- p-value by permutation; the asymptotic χ² (4 df) value is also shown."
        ),
        "core_assumptions": (
            "- Two independent samples; no normality assumption.\n"
            "- ECF evaluated at t = (0.4, 0.8)/(IQR/2) of the pooled sample (Epps & Singleton 1986)."
        ),
        "interpretation": (
            "A significant result means the two distributions differ in some "
            "aspect captured by the characteristic function."
        ),
        "example": "Comparing two treatments where variance differs, not the mean.",
        "realworld_apps": "Robust two-sample comparison for non-normal/discrete data.",
    },
    "r_zhang_two_sample": {
        **_TWO,
        "name": "Omnibus ECDF Two-Sample Tests (CvM, AD, KL)",
        "test_id": "r_zhang_two_sample",
        "explanation": (
            "Three omnibus two-sample statistics on the empirical distribution "
            "functions, each permutation-calibrated: a Cramér–von Mises distance, an "
            "Anderson–Darling-weighted distance and a Kullback–Leibler sum. They "
            "follow the idea of Zhang (2006) but are not his likelihood-ratio "
            "statistics Z_K, Z_A, Z_C. "
            "Together they give good power across shift, scale and shape "
            "alternatives."
        ),
        "formula": (
            "$$ Z = \\frac{mn}{N^2}\\sum_i w_i\\,\\big(F_m(z_i) - F_n(z_i)\\big)^2 $$"
        ),
        "decision_rules": (
            "- Reject H₀: F = G when any p < α (a Bonferroni view applies to the "
            "three statistics).\n"
            "- Z_A emphasises the tails; Z_C the bulk; Z_K likelihood-ratio departures."
        ),
        "core_assumptions": (
            "- Two independent samples; distribution-free (permutation p-values)."
        ),
        "interpretation": (
            "A significant statistic indicates the distributions differ; the "
            "pattern across Z_C/Z_A/Z_K hints at where (bulk, tails, likelihood)."
        ),
        "example": "Detecting a distributional difference that shifts in the tails.",
        "realworld_apps": "General-purpose nonparametric two-sample testing.",
    },
}
