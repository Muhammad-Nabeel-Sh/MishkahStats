"""Test Catalog pages for the analyses that had none.

Each page describes what the analysis in ``tests/`` actually does: its roles,
options and defaults, the methods it uses and the tables and charts it
reports.  Pages that carry finder criteria (``objective`` and the canonical
fields) can be recommended by the Test Finder; the rest are catalog-only, with
the reason given in ``finder_knowledge._catalog_reason``.

Merged into ``registry_details.REGISTRY_DETAILS``.
"""

MORE_REGISTRY_DETAILS: dict[str, dict] = {
    # ───────────────────────── Post-hoc tests ─────────────────────────
    "posthoc": {
        "name": "Post-hoc Tests (Between Groups)",
        "test_id": "posthoc",
        "objective": "Comparison",
        "dependent_var": "Continuous",
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": ["Normal", "Non-normal"],
        "explanation": (
            "After an ANOVA or a Kruskal-Wallis test shows that **some** groups differ, a post-hoc "
            "test finds **which pairs** differ, while controlling the chance of a false positive "
            "across all the pairs. It compares every pair of the $k$ groups, $m = k(k-1)/2$ "
            "comparisons, except Dunnett's test, which compares each group with the first group "
            "in the data (the control).\n\n"
            "Methods after an ANOVA: Tukey HSD (the default), Fisher LSD (unadjusted), Bonferroni, "
            "Holm-Bonferroni, Šidák, Scheffé, Dunnett, Games-Howell (unequal variances) and "
            "Newman-Keuls. Methods after a Kruskal-Wallis test: Dunn, Conover and DSCF "
            "(Dwass-Steel-Critchlow-Fligner)."
        ),
        "formula": (
            "Tukey HSD, for groups $i$ and $j$:\n\n"
            "$$ q = \\dfrac{|\\bar{y}_i - \\bar{y}_j|}{\\sqrt{\\dfrac{MS_W}{2}\\left(\\dfrac{1}{n_i} + "
            "\\dfrac{1}{n_j}\\right)}} $$\n\n"
            "compared with the studentized range distribution with :orange[$k$] groups and "
            ":orange[$N - k$] df. Bonferroni multiplies each pairwise p-value by :orange[$m$]; "
            "Holm applies the multipliers $m, m-1, \\ldots, 1$ to the ordered p-values."
        ),
        "decision_rules": (
            "- A pair differs when its **adjusted p < α** (the Alpha option, 0.05 by default).\n"
            "- For the parametric methods, a pair differs when its :orange[$100(1-\\alpha)\\%$] "
            "confidence interval for the difference excludes 0. The intervals are adjusted like the "
            "p-values (Bonferroni at :orange[$1-\\alpha/m$], Šidák at :orange[$(1-\\alpha)^{1/m}$]); "
            "Holm adjusts p-values only, so its intervals are Bonferroni's.\n"
            "- Fisher LSD p-values are **not adjusted**; with several pairs the family-wise error "
            "rate exceeds α, and the output says so."
        ),
        "core_assumptions": (
            "- At least **3 groups**, independent observations.\n"
            "- ANOVA methods: roughly normal outcomes in each group; Tukey, Bonferroni, Holm, "
            "Šidák, Scheffé, Dunnett and Newman-Keuls also assume **equal variances**. Games-Howell "
            "does not.\n"
            "- Kruskal-Wallis methods (Dunn, Conover, DSCF): an ordinal or continuous outcome; no "
            "normality assumption."
        ),
        "interpretation": (
            "The output gives a table of pairwise differences with adjusted p-values (and, for the "
            "parametric methods, confidence intervals), a confidence-interval plot and a heatmap of "
            "the p-values. Report the method, each pair's difference and its adjusted p-value. "
            "Choose Games-Howell when the group variances differ."
        ),
        "example": (
            "A one-way ANOVA finds that sepal length differs between three iris species. Tukey HSD "
            "then shows that all three pairs of species differ."
        ),
        "realworld_apps": (
            "Comparing several treatments, doses, diets or teaching methods after a significant "
            "overall test."
        ),
    },
    "posthoc_repeated": {
        "name": "Post-hoc Tests (Repeated Measures)",
        "test_id": "posthoc_repeated",
        "objective": "Comparison",
        "dependent_var": "Continuous",
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Dependent",
        "distribution": ["Normal", "Non-normal"],
        "explanation": (
            "Pairwise comparisons of **three or more repeated measurements** on the same subjects, "
            "after a repeated-measures ANOVA or a Friedman test. Each measurement is one column; "
            "only subjects with every column present are used.\n\n"
            "Methods after a repeated-measures ANOVA: paired t-tests unadjusted, with Bonferroni, "
            "or with Holm (the default). Methods after a Friedman test: Nemenyi, Conover, and "
            "Wilcoxon signed-rank tests with Bonferroni."
        ),
        "formula": (
            "Paired t-test for columns $i$ and $j$:\n\n"
            "$$ t = \\dfrac{\\bar{d}}{s_d / \\sqrt{n}}, \\quad d = y_i - y_j, \\quad df = n - 1 $$\n\n"
            "Bonferroni multiplies each p-value by :orange[$m = k(k-1)/2$]; Holm applies "
            "$m, m-1, \\ldots, 1$ to the ordered p-values."
        ),
        "decision_rules": (
            "- A pair of measurements differs when its **adjusted p < α** (the Alpha option, 0.05 "
            "by default); the paired confidence intervals are at :orange[$100(1-\\alpha)\\%$].\n"
            "- The unadjusted paired t-tests do not control the family-wise error rate."
        ),
        "core_assumptions": (
            "- At least **3 columns** and 3 complete subjects.\n"
            "- Paired t methods: the differences are roughly normal.\n"
            "- Friedman methods: ordinal or continuous measurements; no normality assumption."
        ),
        "interpretation": (
            "The table lists each pair of columns with the mean difference (the median difference "
            "for Wilcoxon), the adjusted p-value and, for the paired t methods, a confidence "
            "interval. A confidence-interval plot and a p-value heatmap follow."
        ),
        "example": (
            "Pain scores at baseline, 1 week and 4 weeks differ (Friedman test). Nemenyi tests show "
            "that both follow-ups differ from baseline but not from each other."
        ),
        "realworld_apps": "Longitudinal studies, crossover trials and within-subject experiments.",
    },
    # ───────────────────────── Method comparison & laboratory ─────────────────────────
    "method_comparison": {
        "name": "Method Comparison Report (CLSI EP09: Bland–Altman, Passing–Bablok, Deming)",
        "test_id": "method_comparison",
        "objective": "Agreement / Reliability",
        "dependent_var": "Continuous",
        "explanation": (
            "One report with the views CLSI EP09 asks for when a new measurement method is "
            "compared with a reference method on the same samples: **Bland–Altman** limits of "
            "agreement, **Passing–Bablok** regression with its linearity test, **Deming** "
            "regression and a **mountain plot**.\n\n"
            "The Bland–Altman scale can be the differences (default), the percentage of the mean, "
            "or the ratios on the log scale (positive values only). When a subject column is given "
            "(several pairs per subject), the limits follow Bland & Altman (2007) for repeated "
            "measurements. Deming regression uses the error-variance ratio λ (default 1) and can be "
            "weighted for a constant CV (Linnet 1990)."
        ),
        "formula": (
            "$$ \\text{LoA} = \\bar{d} \\pm z_{1-\\alpha/2}\\, s_d, \\quad "
            "SE_{\\text{LoA}} = s_d\\sqrt{\\dfrac{1}{n} + \\dfrac{z^2}{2(n-1)}} $$\n\n"
            "with :orange[$d$] = test − reference. With repeated pairs, "
            ":orange[$s_d^2 = s^2_{between} + s^2_{within}$] from a one-way ANOVA of the "
            "differences on subject. Deming slope:\n\n"
            "$$ b = \\dfrac{(q - \\lambda u) + \\sqrt{(q - \\lambda u)^2 + 4\\lambda p^2}}{2p} $$"
        ),
        "decision_rules": (
            "- A **slope CI that excludes 1** shows proportional bias; an **intercept CI that "
            "excludes 0** shows constant bias.\n"
            "- A small Passing–Bablok cusum p-value means the relation is not linear.\n"
            "- Judge the bias and the limits of agreement against the **allowable error** at the "
            "medical decision levels, not only by significance."
        ),
        "core_assumptions": (
            "- Paired measurements of the same samples by both methods; at least **10 pairs** "
            "(CLSI recommends 40 or more over the measuring range).\n"
            "- Bland–Altman: differences roughly normal and of constant spread on the chosen scale.\n"
            "- Deming: λ is the ratio of the two methods' error variances (test / reference)."
        ),
        "interpretation": (
            "The report gives the bias and the limits of agreement with their CIs, a regression "
            "table with Passing–Bablok and Deming slopes and intercepts (Deming CIs by jackknife), "
            "a Bland–Altman plot and a mountain plot of the folded distribution of the differences."
        ),
        "example": (
            "A laboratory compares a new glucose analyser with its reference method on 80 patient "
            "samples measured twice each, giving the sample as the subject."
        ),
        "realworld_apps": "Laboratory method validation, device approval and instrument replacement.",
    },
    "lab_qc": {
        "name": "Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)",
        "test_id": "lab_qc",
        "objective": "Quality / SPC",
        "dependent_var": "Continuous",
        "explanation": (
            "Internal quality control for a laboratory test. Each control result is turned into a "
            "z-score from the control material's target mean and SD, plotted on a "
            "**Levey–Jennings chart**, and checked with the **Westgard multirules** in time order.\n\n"
            "The target mean and SD can be given (for one material), or are taken from the first "
            "baseline results of each material (default 20). With a run column, the R-4s rule is "
            "applied within each run and 2-2s also across materials within a run. Giving the allowable total "
            "error TEa (and optionally the bias) adds a **sigma metric** for each material."
        ),
        "formula": (
            "$$ z = \\dfrac{x - \\mu_{target}}{\\sigma_{target}}, \\qquad "
            "\\text{Sigma} = \\dfrac{TE_a - |bias|}{CV} $$\n\n"
            "with :orange[$TE_a$], :orange[$bias$] and :orange[$CV$] in percent of the target."
        ),
        "decision_rules": (
            "- **1-2s** (one result beyond 2 SD) is a warning.\n"
            "- Reject the run on **1-3s**, **2-2s** (two in a row beyond 2 SD on one side), "
            "**R-4s** (with a run column: one above +2 SD and another below −2 SD in one run), **4-1s** (four in a row beyond "
            "1 SD on one side) or **10-x** (ten in a row on one side of the mean).\n"
            "- Sigma ≥ 6 is world class, 5 excellent, 4 good, 3 marginal, below 3 poor."
        ),
        "core_assumptions": (
            "- Control results in the **order they were measured**.\n"
            "- Stable target values: the baseline results come from a period when the method was "
            "in control.\n"
            "- At least 2 baseline results per material."
        ),
        "interpretation": (
            "The output lists the targets of each material, every result that breaks a rule with "
            "the rules it breaks, a count of rejected and warning results, the sigma metric when "
            "TEa is given, and the Levey–Jennings chart with rejected results marked. 1-3s and R-4s "
            "point to random error; 2-2s, 4-1s and 10-x to systematic error."
        ),
        "example": (
            "Two control levels are run in each of 40 runs; the 2-2s rule across levels flags a run "
            "where both levels read high, pointing to a calibration shift."
        ),
        "realworld_apps": "Clinical chemistry, haematology and immunoassay quality control.",
    },
    "reference_intervals": {
        "name": "Reference Intervals (CLSI EP28-A3c)",
        "test_id": "reference_intervals",
        "explanation": (
            "Estimates the **reference interval** of a laboratory test: the central 95% (by "
            "default) of results in a healthy reference population, with a 90% confidence "
            "interval for each limit, as CLSI EP28-A3c recommends.\n\n"
            "Methods: **nonparametric** (the default and CLSI's preferred method, rank-based "
            "percentiles), **parametric** (normal), parametric after a **Box–Cox** transformation, "
            "or **robust** (Tukey biweight, for small samples). Possible outliers are screened by "
            "Dixon's rule with Reed's one-third criterion (default) or Tukey's fences, listed, and "
            "left out only if asked. A grouping variable gives separate intervals per group and, "
            "for two groups, the Harris–Boyd test of whether to partition. An age variable adds "
            "age-related limits that change smoothly with age."
        ),
        "formula": (
            "Nonparametric limits at ranks :orange[$r = p\\,(n + 1)$], $p = 0.025, 0.975$, with "
            "each limit's 90% CI from the binomial distribution of order statistics. Parametric:\n\n"
            "$$ \\bar{x} \\pm z_{0.975}\\, s, \\quad SE = s\\sqrt{\\dfrac{1}{n} + "
            "\\dfrac{z^2}{2(n-1)}} $$\n\n"
            "Harris–Boyd: partition when "
            ":orange[$z = |\\bar{x}_1 - \\bar{x}_2| / \\sqrt{s_1^2/n_1 + s_2^2/n_2} > 3\\sqrt{\\bar{n}/120}$] "
            "or the larger SD is more than 1.5 times the smaller."
        ),
        "decision_rules": (
            "- Use the nonparametric method with **at least 120** reference values per group; with "
            "fewer, its 90% CIs cannot all be formed and the output warns.\n"
            "- Groups with fewer than 20 values are skipped.\n"
            "- Report separate intervals when the Harris–Boyd test calls for partitioning."
        ),
        "core_assumptions": (
            "- A sample of **healthy, representative** individuals.\n"
            "- Parametric method: the values (or their Box–Cox transform) are normal. Box–Cox needs "
            "positive values.\n"
            "- Age-related limits need at least 60 cases with an age."
        ),
        "interpretation": (
            "The interval table gives n, the lower and upper limits and the 90% CI of each, for the "
            "whole sample and each group. Possible outliers are listed. The age-related limits come "
            "from quantile regression of each centile on a natural cubic spline of age."
        ),
        "example": (
            "A laboratory estimates the ALT reference interval from 240 healthy adults, split by "
            "sex after the Harris–Boyd test shows the sexes differ."
        ),
        "realworld_apps": "Establishing or verifying laboratory reference ranges.",
    },
    "roc_criteria": {
        "name": "ROC Criterion Analysis (cut-offs, likelihood ratios, predictive values)",
        "test_id": "roc_criteria",
        "objective": "Diagnostic Accuracy",
        "dependent_var": "Binary/Dichotomous",
        "independent_var": ["Continuous", "Ordinal", "Discrete"],
        "explanation": (
            "Lists **every possible cut-off** of a numeric test result against a two-valued true "
            "condition, with sensitivity and specificity (exact CIs), the positive and negative "
            "likelihood ratios and the predictive values, and picks the **optimal cut-off**.\n\n"
            "The optimal cut-off maximises the Youden index (default), or, by cost, "
            "$Se - m(1 - Sp)$, which weighs the prevalence and the cost of a false positive "
            "against a false negative. Its CI comes from a bootstrap stratified by outcome (1,000 "
            "resamples by default, fixed seed). Predictive values use a stated prevalence or the "
            "sample's. Result bands can be given to get **interval likelihood ratios**."
        ),
        "formula": (
            "$$ LR^+ = \\dfrac{Se}{1 - Sp}, \\quad LR^- = \\dfrac{1 - Se}{Sp}, \\quad "
            "PPV = \\dfrac{Se\\,P}{Se\\,P + (1 - Sp)(1 - P)} $$\n\n"
            "Youden index :orange[$J = Se + Sp - 1$]; cost criterion :orange[$Se - m(1 - Sp)$] with "
            "$m = \\dfrac{1-P}{P}\\,\\dfrac{C_{FP}}{C_{FN}}$."
        ),
        "decision_rules": (
            "- A result **at or above** the cut-off is called positive (or at or below, when "
            "positive means lower).\n"
            "- $LR^+ > 10$ or $LR^- < 0.1$ changes the probability of disease a lot; values near 1 "
            "add little.\n"
            "- The ★ in the table marks the optimal cut-off."
        ),
        "core_assumptions": (
            "- The true condition has exactly **two values**; the positive value is the one named, "
            "or the last in sort order.\n"
            "- At least two cases in each group.\n"
            "- The predictive values are valid only at the prevalence used."
        ),
        "interpretation": (
            "The criterion table shows the trade-off between sensitivity and specificity at each "
            "cut-off. The optimal criterion table gives the cut-off with its bootstrap CI and its "
            "sensitivity, specificity and Youden J. For the AUC and its CI, or to compare curves, "
            "use ROC Curve Analysis."
        ),
        "example": (
            "For S100B against a poor outcome after subarachnoid haemorrhage, the table shows the "
            "cut-off with the best Youden index and the likelihood ratios of low, middle and high "
            "result bands."
        ),
        "realworld_apps": "Choosing clinical decision thresholds for biomarkers and screening tests.",
    },
    # ───────────────────────── Quality / SPC ─────────────────────────
    "tolerance_interval": {
        "name": "Tolerance Interval",
        "test_id": "tolerance_interval",
        "objective": "Quality / SPC",
        "dependent_var": "Continuous",
        "explanation": (
            "A tolerance interval contains **at least a stated proportion of the population** "
            "(coverage, default 95%) with a stated **confidence** (default 95%). Unlike a "
            "confidence interval, it describes where individual values fall, not where the mean "
            "lies.\n\n"
            "The interval can be two-sided (default), lower only or upper only. The **normal** "
            "method (default) uses exact factors: Odeh & Owen's for two-sided intervals (Howe's "
            "approximation is quoted for comparison) and the noncentral t for one-sided limits. "
            "The **distribution-free** method uses order statistics (Wilks 1941)."
        ),
        "formula": (
            "$$ \\bar{x} \\pm k\\, s $$\n\n"
            "One-sided: :orange[$k = t'_{\\gamma;\\,n-1,\\ \\delta = z_p\\sqrt{n}} / \\sqrt{n}$]. "
            "Distribution-free: the interval from the :orange[$m$]-th smallest to the $m$-th "
            "largest value, with confidence $1 - I_p(n - r + 1,\\ r)$, $r$ the number of values "
            "trimmed."
        ),
        "decision_rules": (
            "- With the stated confidence, at least the stated proportion of the population lies "
            "inside the limits.\n"
            "- When the normal method is used and Shapiro–Wilk rejects normality (p < α), the "
            "output warns: use the distribution-free method or a transformation.\n"
            "- When n is too small for the distribution-free method, the output says how many "
            "values are needed."
        ),
        "core_assumptions": (
            "- A random sample, at least 3 values.\n"
            "- Normal method: the population is normal; the limits are sensitive to the tails.\n"
            "- Distribution-free method: only a continuous population; it needs larger samples "
            "(about 93 for 95% coverage with 95% confidence, two-sided)."
        ),
        "interpretation": (
            "The output states the interval in words, then a table with the method, the target "
            "(coverage and confidence), the factor k (or the order statistic used) and the limits."
        ),
        "example": (
            "From 60 measured parts, the 95%/95% normal tolerance interval is 46.4 to 53.7: with "
            "95% confidence at least 95% of all parts lie in that range."
        ),
        "realworld_apps": "Setting specification limits, validation acceptance criteria and environmental limits.",
    },
    "quality_short_run": {
        "name": "Short-Run Z-MR Chart",
        "test_id": "quality_short_run",
        "objective": "Quality / SPC",
        "dependent_var": "Continuous",
        "explanation": (
            "A control chart for a process that makes **several parts in short runs**, too few of "
            "each for its own chart. Each measurement is standardised by its part's mean and sigma, "
            "so all parts share one Z chart with limits at ±3, and a moving-range chart of Z.\n\n"
            "Sigma is estimated by the average moving range within each part (default) or pooled "
            "over all parts (one process sigma). The Western Electric and Nelson run rules are "
            "applied by default."
        ),
        "formula": (
            "$$ Z_i = \\dfrac{x_i - \\bar{x}_{part}}{\\hat{\\sigma}_{part}}, \\quad "
            "\\hat{\\sigma} = \\overline{MR} / d_2 $$\n\n"
            "Z chart: centre 0, limits ±3. MR chart of Z: :orange[$UCL = D_4\\,\\overline{MR}_Z$]."
        ),
        "decision_rules": (
            "- A point beyond ±3 on the Z chart, or a run-rule violation, signals a special cause.\n"
            "- The output lists each violation with its rule."
        ),
        "core_assumptions": (
            "- Measurements in production order; at least 6 in all and **2 per part**.\n"
            "- The parts share one process, so standardised values are comparable.\n"
            "- With sigma by part, every part must show some variation."
        ),
        "interpretation": (
            "The table gives each part's mean (target) and sigma. The Z and MR charts show the whole "
            "sequence. A clean result says the process is in control across parts."
        ),
        "example": "A machining cell makes four part numbers in batches of 5 to 10; one Z chart monitors them all.",
        "realworld_apps": "Job shops, low-volume and high-mix manufacturing.",
    },
    "quality_zone_chart": {
        "name": "Zone Chart",
        "test_id": "quality_zone_chart",
        "objective": "Quality / SPC",
        "dependent_var": "Continuous",
        "explanation": (
            "A control chart that scores each point by the **zone** it falls in (within 1σ, 1–2σ, "
            "2–3σ, beyond 3σ: scores 1, 2, 4 and 8) and adds the scores while points stay on one "
            "side of the centre line (Jaroszewski 1992). A total of 8 signals. The scores "
            "approximate the Western Electric rules in one number.\n\n"
            "Without a subgroup column it charts the individual values with σ = MR̄/d₂. With a "
            "subgroup column it charts the subgroup means with σ of the mean = s̄/c₄/√n."
        ),
        "formula": (
            "Score of a point: 1, 2, 4 or 8 by its zone; cumulative score restarts when a point "
            "crosses the centre line.\n\n"
            "$$ \\sigma = \\overline{MR}/d_2 \\ \\text{(individuals)}, \\qquad "
            "\\sigma_{\\bar{x}} = \\dfrac{\\bar{s}}{c_4\\sqrt{n}} \\ \\text{(subgroups)} $$"
        ),
        "decision_rules": (
            "- A **cumulative score of 8 or more** signals an out-of-control point.\n"
            "- The output lists the samples that signal."
        ),
        "core_assumptions": (
            "- Data in time order; at least 5 individual values.\n"
            "- Limits are estimated from the data themselves (a Phase I chart)."
        ),
        "interpretation": (
            "The table gives the zone bands and their scores; the chart shows each point with its "
            "cumulative score, signals in red."
        ),
        "example": "Subgroup means of five parts per hour are charted; a run of points in the 1–2σ zone reaches 8.",
        "realworld_apps": "Simple shop-floor charts where operators apply one rule instead of several.",
    },
    "quality_precontrol": {
        "name": "Pre-Control Chart",
        "test_id": "quality_precontrol",
        "objective": "Quality / SPC",
        "dependent_var": "Continuous",
        "explanation": (
            "Pre-control (Shainin; Bhote 1991) judges **conformance to the specification** from "
            "the specification limits alone. The middle half of the tolerance is green, the outer "
            "quarters yellow, and outside the limits red. The process qualifies on **5 consecutive "
            "greens**, then pairs of consecutive units decide whether to continue, adjust or stop."
        ),
        "formula": (
            "$$ \\text{green} = \\left[LSL + \\tfrac{USL - LSL}{4},\\ USL - \\tfrac{USL - LSL}{4}\\right] $$"
        ),
        "decision_rules": (
            "- Green-green or green-yellow: **continue**.\n"
            "- Two yellows on the same side: **adjust** (recentre) and requalify.\n"
            "- Yellows on opposite sides, or any red: **stop**, find the cause and requalify."
        ),
        "core_assumptions": (
            "- Both specification limits are given, LSL below USL.\n"
            "- Units in production order.\n"
            "- Pre-control does not test statistical control; use a control chart for that."
        ),
        "interpretation": (
            "The output gives the zones and the counts of green, yellow and red units, a table of "
            "the decisions other than 'continue', and the chart coloured by zone."
        ),
        "example": "A filling line with limits 9 to 11 g qualifies after 5 greens and stops at the first red unit.",
        "realworld_apps": "Set-up approval and simple shop-floor monitoring against specifications.",
    },
    "taguchi_analysis": {
        "name": "Taguchi Analysis (S/N Ratios)",
        "test_id": "taguchi_analysis",
        "objective": "Quality / SPC",
        "dependent_var": "Continuous",
        "explanation": (
            "Analyses a Taguchi (orthogonal array) experiment. Each run has replicate responses in "
            "several columns (one per noise condition), and each run gets a **signal-to-noise "
            "ratio**: larger-is-better (default), smaller-is-better or nominal-is-best. The mean "
            "S/N at each level of each factor gives the **best level** of each factor, the factors' "
            "ranks by their delta (max − min), and the predicted S/N at the best levels (Phadke "
            "1989)."
        ),
        "formula": (
            "$$ S/N_{larger} = -10\\log_{10}\\left(\\tfrac{1}{n}\\sum 1/y_i^2\\right), \\quad "
            "S/N_{smaller} = -10\\log_{10}\\left(\\tfrac{1}{n}\\sum y_i^2\\right), \\quad "
            "S/N_{nominal} = 10\\log_{10}\\left(\\bar{y}^2/s^2\\right) $$\n\n"
            "Predicted S/N: :orange[$\\hat{\\eta} = \\bar{\\eta} + \\sum_f (\\bar{\\eta}_{f,best} - \\bar{\\eta})$]."
        ),
        "decision_rules": (
            "- The best level of a factor is the level with the **highest mean S/N**.\n"
            "- Rank 1 is the factor with the largest delta: it matters most for robustness."
        ),
        "core_assumptions": (
            "- The factors act **additively** on the S/N scale (interactions are ignored).\n"
            "- Nominal-is-best needs at least two replicate columns.\n"
            "- Larger-is-better needs nonzero responses."
        ),
        "interpretation": (
            "The output gives the best settings and predicted S/N, the response table for S/N "
            "ratios, the S/N and mean of every run, and a main-effects plot. Confirm the best "
            "settings with a confirmation run."
        ),
        "example": "An L9 array with three noise replicates finds the temperature and pressure that make yield least sensitive to noise.",
        "realworld_apps": "Robust design in manufacturing and product engineering.",
    },
    "doe_desirability": {
        "name": "Desirability Optimisation (several responses)",
        "test_id": "doe_desirability",
        "objective": "Quality / SPC",
        "dependent_var": "Multiple Continuous",
        "explanation": (
            "Finds the factor settings that best satisfy **several responses at once** (Derringer & "
            "Suich 1980). Each response is fitted by least squares (a quadratic response surface by "
            "default, or main effects, or main effects with two-way interactions), given a goal "
            "(maximise, minimise or hit a target, between limits, with an optional weight), and "
            "turned into an individual desirability between 0 and 1. The overall desirability is "
            "their weighted geometric mean, maximised inside the range of the factors in the data.\n\n"
            "Goals are written one per response, for example `yield: max 70 90; cost: min 10 20; "
            "purity: target 95 90 99 weight 2`."
        ),
        "formula": (
            "$$ d_{max} = \\dfrac{y - L}{U - L}, \\quad d_{min} = \\dfrac{U - y}{U - L} "
            "\\ (\\text{clipped to } [0,1]), \\quad D = \\left(\\prod d_i^{w_i}\\right)^{1/\\sum w_i} $$\n\n"
            "For a target :orange[$T$]: $d = (y - L)/(T - L)$ below $T$ and $(U - y)/(U - T)$ above it."
        ),
        "decision_rules": (
            "- $D$ near 1: every response is near its goal. $D = 0$: no setting meets every goal's "
            "limits, and the output warns.\n"
            "- Check each response's model R² before trusting the optimum."
        ),
        "core_assumptions": (
            "- Numeric factors and responses from a designed experiment.\n"
            "- More complete runs than model coefficients.\n"
            "- The optimum is searched only within the factors' observed ranges."
        ),
        "interpretation": (
            "The output gives the optimal settings, each response's goal, predicted value, "
            "desirability, weight and model R², and a desirability profile for each factor."
        ),
        "example": "A formulation experiment balances high yield, low cost and a target viscosity.",
        "realworld_apps": "Process and formulation optimisation with competing goals.",
    },
    # ───────────────────────── Reliability ─────────────────────────
    "life_data": {
        "name": "Life Data Analysis (Weibull, lognormal; censoring; B10 life; warranty)",
        "test_id": "life_data",
        "objective": "Survival Analysis",
        "independent_var": ["None", "Categorical"],
        "groups": "1",
        "explanation": (
            "Fits a **life distribution** to failure times with right censoring, by maximum "
            "likelihood: Weibull (default), lognormal, exponential or log-logistic. All four are "
            "compared by AIC. The chosen fit gives its parameters with CIs, **percentiles** (B10 "
            "and B50 life by default) and reliability at given times, and a probability plot.\n\n"
            "A failure-mode column fits each mode with the other modes' failures censored "
            "(competing modes). A warranty period and fleet size give the expected failures in the "
            "fleet. Events: a value above 0 is a failure, 0 is censored; without an event column "
            "every unit failed."
        ),
        "formula": (
            "$$ \\log T = \\mu + \\sigma W, \\qquad L = \\prod_{failed} f(t_i) \\prod_{censored} S(t_i) $$\n\n"
            "Weibull percentile :orange[$t_p = \\exp(\\mu + \\sigma w_p)$], "
            "$w_p = \\log(-\\log(1 - p))$; percentile CIs by the delta method on the log scale."
        ),
        "decision_rules": (
            "- The distribution with the **lowest AIC** (★) fits best.\n"
            "- With fewer than 10 failures the shape and the extreme percentiles are poorly "
            "determined, and the output warns."
        ),
        "core_assumptions": (
            "- Positive times; at least **3 failures**.\n"
            "- Censoring unrelated to the failure process.\n"
            "- One failure mechanism per fit (or a mode column for several)."
        ),
        "interpretation": (
            "The Weibull shape β > 1 means wear-out, β < 1 early failures, β ≈ 1 random failures. "
            "B10 life is the time by which 10% of units fail. The warranty table gives the "
            "probability of failure within the warranty and the expected failures in the fleet."
        ),
        "example": "60 bearings, 14 still running, give a Weibull β of 2.1 and a B10 life of about 430 hours.",
        "realworld_apps": "Reliability engineering, warranty forecasting and maintenance planning.",
    },
    "degradation": {
        "name": "Degradation Analysis (pseudo failure times)",
        "test_id": "degradation",
        "explanation": (
            "When units are measured repeatedly as they wear, but few or none have failed, each "
            "unit's degradation path gives a **pseudo failure time**: a straight line per unit, "
            "extrapolated to the failure threshold. The pseudo failure times are then fitted like "
            "Life Data Analysis, with a Weibull (default) or lognormal distribution."
        ),
        "formula": (
            "$$ y = a + b\\,t \\ \\Rightarrow\\ t_f = \\dfrac{y_{thr} - a}{b} $$"
        ),
        "decision_rules": (
            "- Only units whose path heads towards the threshold get a pseudo failure time; at "
            "least three are needed.\n"
            "- Read the fitted distribution, percentiles and probability plot as in Life Data "
            "Analysis."
        ),
        "core_assumptions": (
            "- Each unit's path is **linear** in time up to the threshold.\n"
            "- At least two distinct times per unit; the failure threshold is given."
        ),
        "interpretation": (
            "The first table lists each unit's intercept, slope and time to the threshold; the "
            "distribution comparison, parameters, percentiles and probability plot follow. "
            "Extrapolating far beyond the observed times assumes the path stays straight."
        ),
        "example": "LED light output measured every 1,000 hours is extrapolated to the 70% lumen threshold.",
        "realworld_apps": "Accelerated testing, battery capacity fade, wear of tools and coatings.",
    },
    # ───────────────────────── Time series ─────────────────────────
    "spectral_analysis": {
        "name": "Spectral Analysis (Periodogram)",
        "test_id": "spectral_analysis",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "explanation": (
            "Breaks a time series into **cycles of different frequencies** and shows how much "
            "variance each carries: the periodogram. A linear trend is removed first by default "
            "(or the mean only, or nothing). The periodogram can be smoothed with a Daniell kernel "
            "(default 0 = raw). **Fisher's g test** asks whether one frequency stands out from "
            "white noise, i.e. whether there is a hidden periodic component."
        ),
        "formula": (
            "$$ I(f_k) = \\dfrac{1}{n}\\left|\\sum_t x_t e^{-2\\pi i f_k t}\\right|^2, \\quad "
            "f_k = k/n, \\qquad g = \\dfrac{\\max I(f_k)}{\\sum_{k=1}^{m} I(f_k)} $$\n\n"
            "with :orange[$m = \\lfloor (n-1)/2 \\rfloor$] and an exact p-value (Fisher 1929)."
        ),
        "decision_rules": (
            "- Fisher's **p < α**: a periodic component at the peak frequency (period = 1/f "
            "observations).\n"
            "- Otherwise no single frequency stands out from white noise."
        ),
        "core_assumptions": (
            "- Equally spaced observations in time order (a time variable sorts them).\n"
            "- Stationary after the trend is removed.\n"
            "- Fisher's test is for one dominant periodicity in white noise."
        ),
        "interpretation": (
            "The output lists the five largest spectral peaks with their periods and χ²-based CIs, "
            "Fisher's test, and the periodogram on a log scale."
        ),
        "example": "Monthly airline passengers show a dominant period of 12 months.",
        "realworld_apps": "Seasonality detection, vibration analysis, biological rhythms.",
    },
    "cross_correlation": {
        "name": "Cross-Correlation & Granger Causality",
        "test_id": "cross_correlation",
        "objective": "Trend / Time Series",
        "dependent_var": "Continuous",
        "explanation": (
            "Measures how two time series move together at different **lags** (does X lead Y, or Y "
            "lead X?), and runs **Granger causality** F-tests in both directions: do past values "
            "of one series help predict the other beyond its own past? The largest lag defaults to "
            "10 (at most n/3) and the Granger test uses 2 lags by default."
        ),
        "formula": (
            "$$ r_{xy}(k) = \\dfrac{\\sum_t (x_t - \\bar{x})(y_{t+k} - \\bar{y})}{n\\,s_x s_y}, "
            "\\qquad F = \\dfrac{(RSS_r - RSS_u)/p}{RSS_u/df_2} $$\n\n"
            "Positive :orange[$k$]: X leads Y. White-noise band :orange[$\\pm z_{1-\\alpha/2}/\\sqrt{n}$]."
        ),
        "decision_rules": (
            "- A cross-correlation outside the band is larger than white noise would give.\n"
            "- Granger **p < α**: the first series helps predict the second ('Granger-causes' means "
            "'helps predict', not causation)."
        ),
        "core_assumptions": (
            "- At least 12 paired observations in time order.\n"
            "- Both series **stationary** (check with ADF or KPSS); autocorrelated series inflate "
            "cross-correlations, so prewhiten or difference them first."
        ),
        "interpretation": (
            "The output gives the strongest cross-correlation and its lag, a bar chart and table of "
            "r by lag, and the Granger F, df and p-value in each direction."
        ),
        "example": "Advertising spend leads sales by two months; past spend Granger-causes sales.",
        "realworld_apps": "Economics, environmental monitoring, physiology (lead-lag relations).",
    },
    # ───────────────────────── Regression / curves ─────────────────────────
    "process": {
        "name": "Mediation & Moderation (PROCESS models 1, 4, 6, 7, 14)",
        "test_id": "process",
        "objective": "Causal Inference",
        "dependent_var": "Continuous",
        "independent_var": ["Continuous", "Binary/Dichotomous"],
        "relation": "Independent",
        "explanation": (
            "Mediation and moderation in the style of Hayes's PROCESS. Every equation is an OLS "
            "regression; covariates enter every equation.\n\n"
            "- **Model 1**, moderation: the effect of X on Y depends on W.\n"
            "- **Model 4** (default), parallel mediation: X affects Y through one or more mediators.\n"
            "- **Model 6**, serial mediation with two mediators in causal order.\n"
            "- **Model 7**, first-stage moderated mediation (W moderates X → M).\n"
            "- **Model 14**, second-stage moderated mediation (W moderates M → Y).\n\n"
            "Indirect effects get percentile bootstrap CIs (5,000 resamples by default, fixed "
            "seed). Model 1 gives conditional effects and the Johnson–Neyman region. Variables in "
            "products can be mean-centred."
        ),
        "formula": (
            "Model 4: :orange[$M_j = a_j X$], :orange[$Y = c' X + \\sum_j b_j M_j$]; indirect effect "
            "$a_j b_j$, total $c = c' + \\sum_j a_j b_j$.\n\n"
            "Model 1: $Y = b_0 + b_1 X + b_2 W + b_3 XW$, conditional effect "
            ":orange[$\\theta(W) = b_1 + b_3 W$]. Model 7: indirect $(a_1 + a_3 W)\\,b$, index $a_3 b$; "
            "model 14: indirect $a\\,(b_1 + b_3 W)$, index $a\\,b_3$."
        ),
        "decision_rules": (
            "- An indirect effect is significant when its **bootstrap CI excludes 0**.\n"
            "- Moderated mediation: the index of moderated mediation's CI excludes 0.\n"
            "- Moderation: the interaction term's p-value; Johnson–Neyman gives the values of W "
            "where the effect of X changes significance."
        ),
        "core_assumptions": (
            "- Numeric X, Y, mediators, moderator and covariates (code a binary X as 0/1).\n"
            "- The usual OLS assumptions for each equation.\n"
            "- A causal reading needs the causal order and no unmeasured confounding."
        ),
        "interpretation": (
            "The output gives one coefficient table per outcome (with R²), then the indirect "
            "effects with bootstrap SEs and CIs, and for models 4 and 6 the total, direct and "
            "indirect effects. Conditional effects are shown at the mean and ±1 SD of W (or at "
            "each of its values when it has two)."
        ),
        "example": "Horsepower lowers fuel economy partly through weight: the indirect effect's CI excludes 0.",
        "realworld_apps": "Psychology, health and organisational research on mechanisms and conditions.",
    },
    "curve_fit_pro": {
        "name": "Curve Fitting (equation library, global fits, ROUT, interpolation)",
        "test_id": "curve_fit_pro",
        "objective": "Prediction",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "explanation": (
            "Fits a **nonlinear equation** to X and Y by least squares, in the manner of GraphPad "
            "Prism. Equations: straight line, quadratic, 3- and 4-parameter logistic dose-response "
            "(X = log dose; 4PL is the default), asymmetric 5PL, Michaelis–Menten, one-phase decay "
            "and association, two-phase decay, Gaussian and Boltzmann.\n\n"
            "A data-set column fits several curves; parameters named as shared take one value "
            "across all sets (global fitting). Constraints fix or bound parameters (`Bottom = 0`, "
            "`HillSlope > 0`). Weighting can be 1/Y², 1/Y or 1/X². ROUT finds and removes "
            "outliers. A second equation can be compared, and unknown Y values interpolated to X "
            "(standard curves)."
        ),
        "formula": (
            "4PL: $$ Y = Bottom + \\dfrac{Top - Bottom}{1 + 10^{(LogEC50 - X)\\,HillSlope}} $$\n\n"
            "Model comparison: extra-sum-of-squares :orange[$F = \\dfrac{(SS_1 - SS_2)/(df_1 - df_2)}"
            "{SS_2/df_2}$] (nested models) and AICc. Dependency of a parameter: "
            ":orange[$1 - 1/(C_{ii}(C^{-1})_{ii})$]."
        ),
        "decision_rules": (
            "- Dependency above 0.99 means the data cannot pin that parameter down (ambiguous fit); "
            "the output warns.\n"
            "- Replicates test p small: the curve misses the data by more than the replicates "
            "scatter; try another equation.\n"
            "- Comparison: the F test p < α favours the more complex nested model; AICc gives each "
            "model's probability of being correct."
        ),
        "core_assumptions": (
            "- The equation is plausible for the process studied.\n"
            "- Residuals independent and of constant spread (or weighted accordingly), roughly "
            "normal.\n"
            "- More points than parameters; data spread over the range the parameters describe."
        ),
        "interpretation": (
            "The output gives the best-fit values with SEs, CIs and dependencies; goodness of fit "
            "(sum of squares, df, R², Sy.x, AICc and the replicates test); the comparison; the "
            "interpolated X values with delta-method CIs; and the fitted curves."
        ),
        "example": "Two compounds' dose-response curves are fitted with a shared Hill slope to compare their EC50s.",
        "realworld_apps": "Pharmacology (EC50/IC50), enzyme kinetics, immunoassay standard curves.",
    },
    "custom_tables": {
        "name": "Custom Tables (banners, nesting, significance letters)",
        "test_id": "custom_tables",
        "explanation": (
            "Banner tables in the style of SPSS Custom Tables. Rows are categorical variables, "
            "stacked (default) or nested in one another; columns are one or more banner "
            "variables side by side. Categorical cells show counts with column % (default), row % "
            "or % of the table. Scale variables are summarised by mean, SD, median and n in each "
            "column. A total column is shown by default.\n\n"
            "**Significance letters** (on by default) mark the columns a cell is significantly "
            "larger than: z tests of column proportions and t tests of column means, with a "
            "Bonferroni adjustment within each row (on by default)."
        ),
        "formula": (
            "$$ z = \\dfrac{p_1 - p_2}{\\sqrt{\\bar{p}(1 - \\bar{p})(1/n_1 + 1/n_2)}}, \\qquad "
            "t = \\dfrac{\\bar{y}_1 - \\bar{y}_2}{\\sqrt{s_p^2(1/n_1 + 1/n_2)}},\\ df = N - k $$\n\n"
            "with :orange[$s_p^2$] pooled over all :orange[$k$] columns of the row; Bonferroni "
            "$p_{adj} = \\min(1,\\ p \\cdot k(k-1)/2)$."
        ),
        "decision_rules": (
            "- A letter in a cell: that cell's proportion (or mean) is significantly larger "
            "(p < α) than in the column with that letter.\n"
            "- Columns with fewer than 2 cases, or proportions of 0 or 1 in both columns, are not "
            "tested."
        ),
        "core_assumptions": (
            "- Banner variables with at least two categories.\n"
            "- Letters compare columns within one banner variable at a time.\n"
            "- Missing values are left out of each table separately."
        ),
        "interpretation": (
            "Read each row across the banner columns; the footnote maps letters to columns. Use "
            "the letters as a guide to where differences lie, not as a formal test of the whole "
            "table."
        ),
        "example": "Chest-pain type by sex, with column % and letters showing which types are more common in men.",
        "realworld_apps": "Survey reporting and market research banner tables.",
    },
}


def _short(test_id: str, name: str, *, explanation: str, formula: str, decision_rules: str,
           core_assumptions: str, interpretation: str, example: str, realworld_apps: str) -> dict:
    return {
        "name": name, "test_id": test_id, "explanation": explanation, "formula": formula,
        "decision_rules": decision_rules, "core_assumptions": core_assumptions,
        "interpretation": interpretation, "example": example, "realworld_apps": realworld_apps,
    }


_NO_TEST = "- A descriptive summary: no hypothesis is tested."

# ───────────────────────── Explore & Describe ─────────────────────────
MORE_REGISTRY_DETAILS.update({
    "explore_summary": _short(
        "explore_summary", "Summary Statistics",
        explanation=(
            "Descriptive statistics for one or more numeric variables: n, missing, mean, SD, "
            "variance, SE, sum and the 95% CI of the mean; minimum, maximum, range, quartiles, "
            "IQR, MAD, 5% trimmed mean and geometric mean; skewness, kurtosis (with SEs) and CV; "
            "percentiles P1 to P99; normality tests (Shapiro-Wilk, Kolmogorov-Smirnov, "
            "Anderson-Darling); histograms with a normal curve and boxplots. Each part can be "
            "turned off, and the lag-1 autocorrelation can be added. Percentiles follow R/Excel "
            "(type 7, default), SPSS/Minitab (type 6) or SAS/Stata (type 2)."
        ),
        formula=("$$ \\bar{x} \\pm t_{0.975,\\,n-1}\\,\\dfrac{s}{\\sqrt{n}} $$\n\n"
                 "Quartiles and the IQR use the chosen percentile definition."),
        decision_rules=("- Shapiro-Wilk or K-S p > 0.05: no evidence against normality.\n"
                        "- Anderson-Darling statistic below its 5% critical value: consistent with normality."),
        core_assumptions="- Numeric variables; missing values are left out and counted.",
        interpretation="Use it to describe the sample and check the shape of each variable before testing.",
        example="Summarising sepal length in the iris data before an ANOVA.",
        realworld_apps="The first table of almost every report.",
    ),
    "explore_summary_by_group": _short(
        "explore_summary_by_group", "Descriptives by Group",
        explanation=(
            "The summary statistics of each numeric variable within each group of a grouping "
            "variable: n, missing, mean, SD, variance, SE, sum and the 95% CI of the mean, then "
            "the range, quartiles, IQR, MAD, trimmed and geometric means, skewness, kurtosis and CV."
        ),
        formula="$$ \\bar{x}_g \\pm t_{0.975,\\,n_g-1}\\,\\dfrac{s_g}{\\sqrt{n_g}} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Numeric variables and one grouping variable.",
        interpretation="Compare centre and spread across groups before choosing a comparison test.",
        example="Sepal length by iris species.",
        realworld_apps="Table 1 of a study, split by treatment arm.",
    ),
    "explore_frequencies": _short(
        "explore_frequencies", "Frequencies",
        explanation=(
            "A frequency table for each categorical variable: count, %, valid % and cumulative % "
            "(on by default), with a bar chart (on by default) and an optional Pareto chart."
        ),
        formula="$$ \\text{Valid \\%} = 100\\,\\dfrac{n_i}{n_{valid}} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Categorical (or few-valued) variables. Valid % leaves missing values out of the denominator.",
        interpretation="Check category sizes and sparse categories before a chi-square test.",
        example="Counts of chest-pain types in a cardiology dataset.",
        realworld_apps="Survey answers, diagnosis codes, product categories.",
    ),
    "explore_numeric_bins": _short(
        "explore_numeric_bins", "Frequencies (Numeric, Binned)",
        explanation=(
            "A frequency table of a numeric variable grouped into equal-width bins (10 by "
            "default): count, % and cumulative % in each interval, with a histogram."
        ),
        formula="$$ \\text{bin width} = \\dfrac{\\max - \\min}{k} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- One numeric variable.",
        interpretation="Shows the shape of the distribution as a table.",
        example="Sepal length in 10 intervals from 4.3 to 7.9.",
        realworld_apps="Grouped frequency tables in reports and teaching.",
    ),
    "explore_crosstab": _short(
        "explore_crosstab", "Crosstabulation",
        explanation=(
            "A two-way table of counts for two categorical variables, with row % and column % (on "
            "by default) and optionally total % and expected counts, plus a heatmap. It has no "
            "test; use the Chi-Square Test of Independence for that."
        ),
        formula="$$ E_{ij} = \\dfrac{R_i\\, C_j}{N} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Two categorical variables.",
        interpretation="Row % compares the distribution of the column variable across rows; column % the reverse.",
        example="Chest-pain type by sex.",
        realworld_apps="Survey cross-tabs, exposure by outcome tables.",
    ),
    "explore_histogram": _short(
        "explore_histogram", "Histogram (+ Normal Curve)",
        explanation=(
            "A histogram of a numeric variable with a fitted normal curve (on by default), "
            "optionally one histogram per group. The number of bins is chosen automatically (√n, "
            "between 10 and 50) unless given."
        ),
        formula="$$ k = \\min(50,\\ \\max(10,\\ \\lfloor\\sqrt{n}\\rfloor)) $$",
        decision_rules="- A graph: judge symmetry, skewness, outliers and modes by eye.",
        core_assumptions="- One numeric variable.",
        interpretation="A curve that follows the bars suggests a roughly normal distribution.",
        example="Sepal length with its normal curve.",
        realworld_apps="Checking distributions before parametric tests.",
    ),
    "explore_boxplot": _short(
        "explore_boxplot", "Boxplot",
        explanation=(
            "A boxplot of a numeric variable, optionally one box per group: the median, the "
            "quartiles, whiskers and the points beyond 1.5 IQR from the quartiles."
        ),
        formula="$$ \\text{outlier if } x < Q_1 - 1.5\\,IQR \\ \\text{or}\\ x > Q_3 + 1.5\\,IQR $$",
        decision_rules="- A graph: points beyond the whiskers are possible outliers.",
        core_assumptions="- One numeric variable; an optional grouping variable.",
        interpretation="Compare medians and spreads across groups; the summary gives the median, IQR and outlier count.",
        example="Sepal length by species.",
        realworld_apps="Comparing distributions and spotting outliers.",
    ),
    "explore_violin": _short(
        "explore_violin", "Violin Plot",
        explanation=(
            "A violin plot of a numeric variable, optionally by group: a kernel density on each "
            "side with a box for the median and IQR and a line for the mean."
        ),
        formula="Kernel density estimate $$ \\hat{f}(x) = \\dfrac{1}{nh}\\sum_i K\\!\\left(\\dfrac{x - x_i}{h}\\right) $$",
        decision_rules="- A graph: look for skewness and several modes.",
        core_assumptions="- One numeric variable; an optional grouping variable.",
        interpretation="Wider parts of the violin are where values are most common.",
        example="Sepal length by species.",
        realworld_apps="Showing full distributions where a boxplot hides bimodality.",
    ),
    "explore_qq": _short(
        "explore_qq", "Q-Q Plot (Normal)",
        explanation=(
            "Plots the sorted values against normal quantiles at R's plotting positions, with a "
            "reference line through the first and third quartiles (as R's qqline), and reports "
            "the correlation between the two."
        ),
        formula="$$ q_i = \\Phi^{-1}\\!\\left(\\dfrac{i - a}{n + 1 - 2a}\\right), \\quad a = 3/8 \\ (n \\le 10),\\ 1/2 \\ \\text{otherwise} $$",
        decision_rules="- A correlation below 0.95 is flagged as a departure from normality; check with Shapiro-Wilk.",
        core_assumptions="- One numeric variable with at least 4 values.",
        interpretation="Points on a straight line suggest normality; curved ends show skewness or heavy tails.",
        example="Sepal length gives a correlation of 0.989 with the normal quantiles.",
        realworld_apps="Checking normality of data or residuals.",
    ),
    "explore_scatter": _short(
        "explore_scatter", "Scatter / Scatter Matrix",
        explanation=(
            "A scatter plot of two numeric variables, or a scatter matrix of three or more, "
            "optionally coloured by a grouping variable. For two variables the Pearson r is "
            "reported."
        ),
        formula="$$ r = \\dfrac{\\sum (x_i - \\bar{x})(y_i - \\bar{y})}{\\sqrt{\\sum (x_i - \\bar{x})^2 \\sum (y_i - \\bar{y})^2}} $$",
        decision_rules="- A graph: look for linear or curved patterns, clusters and outliers.",
        core_assumptions="- Two or more numeric variables.",
        interpretation="Use it to see a relationship before computing a correlation or fitting a model.",
        example="Sepal length against sepal width, coloured by species.",
        realworld_apps="Exploring relationships between measurements.",
    ),
    "explore_corr_matrix": _short(
        "explore_corr_matrix", "Correlation Matrix Heatmap",
        explanation=(
            "A correlation matrix of two or more numeric variables, Pearson (default), Spearman or "
            "Kendall, as a table and a heatmap. Cases with any missing value are left out "
            "(listwise)."
        ),
        formula="$$ r_{jk} = \\text{corr}(x_j, x_k) \\quad (\\text{Pearson, Spearman's } \\rho \\text{ or Kendall's } \\tau) $$",
        decision_rules="- A descriptive matrix: no p-values. Use the correlation tests for inference.",
        core_assumptions="- Numeric variables; Pearson assumes linear relations, Spearman and Kendall only monotonic ones.",
        interpretation="Values near ±1 are strong relations; look for blocks of related variables.",
        example="Correlations of mpg, horsepower and weight in the mtcars data.",
        realworld_apps="Screening variables before regression or factor analysis.",
    ),
    "explore_missing": _short(
        "explore_missing", "Missing Values Profile",
        explanation=(
            "Counts and percentages of missing values in each variable (all variables if none "
            "are chosen), and the most common patterns of missingness across variables."
        ),
        formula="$$ \\%\\,\\text{missing} = 100\\,\\dfrac{n_{missing}}{N} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Any variables.",
        interpretation="Variables with many missing values, or patterns shared by many cases, need attention before analysis.",
        example="Which clinical measurements are missing together.",
        realworld_apps="Data cleaning and planning multiple imputation.",
    ),
    "explore_variable_overview": _short(
        "explore_variable_overview", "Data Dictionary / Variable Summary",
        explanation=(
            "One row per variable of the dataset: its measurement level (Scale, Nominal or Date), "
            "storage type, valid and missing counts, number of distinct values and an example."
        ),
        formula="No formula: counts per variable.",
        decision_rules=_NO_TEST,
        core_assumptions="- None; it describes the whole dataset.",
        interpretation="Check that each variable has the type and level you expect before analysing it.",
        example="The five variables of the iris data: four numeric, one categorical.",
        realworld_apps="Documenting a dataset and checking an import.",
    ),
    "prep_missing_profile": _short(
        "prep_missing_profile", "Missing Values Report",
        explanation=(
            "The number of valid and missing values, and the percentage missing, for each "
            "variable (all variables if none are chosen)."
        ),
        formula="$$ \\%\\,\\text{missing} = 100\\,\\dfrac{n_{missing}}{N} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Any variables.",
        interpretation="Then use Replace Missing Values or Drop Cases with Missing to handle them.",
        example="Checking a survey file for unanswered questions.",
        realworld_apps="Data preparation.",
    ),
})

# ───────────────────────── Tabulation ─────────────────────────
MORE_REGISTRY_DETAILS.update({
    "tab_frequency": _short(
        "tab_frequency", "Frequency Tables",
        explanation=(
            "A grouped frequency table of each numeric variable in equal-width class intervals "
            "(10 by default): frequency, relative frequency, percentage and cumulative % (on by "
            "default), with a chart."
        ),
        formula="$$ f_i^{rel} = \\dfrac{f_i}{N} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Numeric variables.",
        interpretation="Shows how the values are spread over the range.",
        example="Sepal length in 10 class intervals.",
        realworld_apps="Grouped frequency tables in reports and teaching.",
    ),
    "tab_relative_frequency": _short(
        "tab_relative_frequency", "Relative Frequency Tables",
        explanation=(
            "Frequency, relative frequency and percentage of each numeric variable in equal-width "
            "class intervals (10 by default), with a chart."
        ),
        formula="$$ f_i^{rel} = \\dfrac{f_i}{N}, \\quad \\sum_i f_i^{rel} = 1 $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Numeric variables.",
        interpretation="The relative frequencies add up to 1 (100%).",
        example="The share of flowers in each sepal-length interval.",
        realworld_apps="Comparing distributions of samples of different sizes.",
    ),
    "tab_cumulative_frequency": _short(
        "tab_cumulative_frequency", "Cumulative Frequency Tables",
        explanation=(
            "For each numeric variable, the upper bound of each of the equal-width intervals (10 "
            "by default) with its frequency, cumulative frequency and cumulative %, and a "
            "cumulative frequency chart."
        ),
        formula="$$ F_i = \\sum_{j \\le i} f_j $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Numeric variables.",
        interpretation="Read how many observations fall at or below each value.",
        example="How many flowers have a sepal length of 6 cm or less.",
        realworld_apps="Ogives, percentile reading in teaching and reports.",
    ),
    "tab_distribution_summary": _short(
        "tab_distribution_summary", "Distribution Summary",
        explanation=(
            "For each numeric variable, a binned table (10 intervals by default) with frequency, "
            "relative frequency, cumulative frequency and cumulative %, and a table of shape "
            "statistics: n, mean, SD, skewness and kurtosis with their standard errors."
        ),
        formula="$$ SE_{kurt} = \\sqrt{\\dfrac{24n(n-1)^2}{(n-3)(n-2)(n+3)(n+5)}} $$",
        decision_rules="- Skewness or kurtosis more than about twice its SE suggests a non-normal shape.",
        core_assumptions="- Numeric variables.",
        interpretation="Combines the shape of the distribution with numbers that describe it.",
        example="Sepal length: skewness 0.31 (SE 0.20).",
        realworld_apps="Describing distributions in reports.",
    ),
    "tab_proportion": _short(
        "tab_proportion", "Proportion Tables",
        explanation="For each categorical variable, the count, proportion, percentage and cumulative % of each category.",
        formula="$$ p_i = \\dfrac{n_i}{N} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Categorical variables.",
        interpretation="The proportions add up to 1.",
        example="The share of each chest-pain type.",
        realworld_apps="Reporting categorical outcomes.",
    ),
    "tab_pivot": _short(
        "tab_pivot", "Pivot Table",
        explanation=(
            "A pivot table of a numeric variable by a row variable and a column variable, with "
            "the mean (default), sum, count, median, minimum, maximum or SD in each cell, and a "
            "heatmap."
        ),
        formula="$$ \\text{cell}_{ij} = \\text{agg}\\{y : \\text{row} = i,\\ \\text{column} = j\\} $$",
        decision_rules=_NO_TEST,
        core_assumptions="- Two categorical variables and one numeric variable.",
        interpretation="Compare the summary across combinations of the two categories.",
        example="Mean cholesterol by sex and chest-pain type.",
        realworld_apps="Summary tables in reports and dashboards.",
    ),
    "tab_crosstab_2x2": _short(
        "tab_crosstab_2x2", "2×2 Contingency Table",
        explanation=(
            "A 2×2 table of two binary variables with totals, expected frequencies, observed vs "
            "expected cells and their χ² contributions, and a heatmap (each part on by default). "
            "The test table gives Pearson's χ² with Yates' corrected χ², Cramér's V, the odds "
            "ratio and Fisher's exact p."
        ),
        formula="$$ \\chi^2 = \\sum \\dfrac{(O - E)^2}{E}, \\quad V = \\sqrt{\\dfrac{\\chi^2}{N}} \\ (2\\times 2) $$",
        decision_rules="- p < 0.05: the two variables are associated. Prefer Fisher's exact p when expected counts are below 5.",
        core_assumptions="- Two variables with two values each; independent observations.",
        interpretation="The odds ratio and Cramér's V describe the strength of the association.",
        example="Sex by fasting blood sugar above 120 mg/dL.",
        realworld_apps="Exposure by outcome tables in epidemiology.",
    ),
    "tab_crosstab_rxc": _short(
        "tab_crosstab_rxc", "R×C Contingency Table",
        explanation=(
            "A table of two categorical variables of any size with totals, row and column "
            "percentages, expected frequencies and a heatmap (each on by default), and Pearson's "
            "χ² test with Cramér's V."
        ),
        formula="$$ \\chi^2 = \\sum \\dfrac{(O - E)^2}{E}, \\quad df = (r-1)(c-1), \\quad V = \\sqrt{\\dfrac{\\chi^2}{N(\\min(r,c) - 1)}} $$",
        decision_rules="- p < 0.05: the variables are associated. Expected counts below 5 make the χ² test unreliable.",
        core_assumptions="- Two categorical variables; independent observations.",
        interpretation="Cramér's V near 0 is a weak association, near 1 a strong one.",
        example="Sex by chest-pain type (2×4).",
        realworld_apps="Survey and clinical cross-tabulations.",
    ),
    "tab_odds_ratio": _short(
        "tab_odds_ratio", "Odds Ratio & Relative Risk",
        explanation=(
            "From a 2×2 table of a binary exposure and a binary outcome: the odds ratio and the "
            "relative risk with 95% CIs on the log scale, the attributable risk, the number needed "
            "to treat or harm, and Yates-corrected χ² with its p-value."
        ),
        formula="$$ OR = \\dfrac{ad}{bc}, \\ SE(\\ln OR) = \\sqrt{\\tfrac{1}{a} + \\tfrac{1}{b} + \\tfrac{1}{c} + \\tfrac{1}{d}}; \\quad RR = \\dfrac{a/(a+b)}{c/(c+d)} $$",
        decision_rules="- A CI for OR or RR that excludes 1 shows an association.",
        core_assumptions="- Two binary variables; the CIs need every cell above 0.",
        interpretation="OR > 1 (or RR > 1): the outcome is more likely with the exposure. The RR is meaningful only in cohort data.",
        example="Sex and high fasting blood sugar: OR 1.35 (95% CI 0.66 to 2.75).",
        realworld_apps="Epidemiology and clinical research.",
    ),
    "tab_agreement": _short(
        "tab_agreement", "Inter-Rater Agreement",
        explanation=(
            "The agreement matrix of two raters' categorical ratings, a heatmap, and Cohen's κ "
            "with its large-sample SE (Fleiss, Cohen & Everitt 1969) and 95% CI, the observed and "
            "expected agreement, and for 2×2 tables the prevalence and bias indices."
        ),
        formula="$$ \\kappa = \\dfrac{P_o - P_e}{1 - P_e} $$",
        decision_rules="- Landis & Koch benchmarks: below 0.20 slight, 0.21–0.40 fair, 0.41–0.60 moderate, 0.61–0.80 substantial, above 0.80 almost perfect.",
        core_assumptions="- Two raters rating the same subjects into the same nominal categories.",
        interpretation="κ corrects the observed agreement for agreement expected by chance.",
        example="Two psychiatrists' diagnoses of 30 patients: κ = 0.65.",
        realworld_apps="Reliability of diagnoses and coding.",
    ),
    "tab_diagnostic_accuracy": _short(
        "tab_diagnostic_accuracy", "Diagnostic Accuracy",
        explanation=(
            "A numeric test against a binary reference. Without a cutoff it gives the ROC curve, "
            "the AUC and the cutoff with the best Youden index with its sensitivity and "
            "specificity. With a cutoff it gives the 2×2 table and sensitivity, specificity, PPV, "
            "NPV, accuracy, Youden's J and prevalence at that cutoff. A result at or above the "
            "cutoff is positive."
        ),
        formula="$$ Se = \\dfrac{TP}{TP + FN}, \\quad Sp = \\dfrac{TN}{TN + FP}, \\quad J = Se + Sp - 1 $$",
        decision_rules="- AUC 0.5 is no better than chance; 0.7–0.8 acceptable, 0.8–0.9 excellent, above 0.9 outstanding.",
        core_assumptions="- A numeric test and a reference with two values (coded 0/1 is clearest).",
        interpretation="For CIs and every cutoff, use ROC Curve Analysis or ROC Criterion Analysis.",
        example="Glucose against diabetes: AUC 0.79, best cutoff 124.",
        realworld_apps="Quick screening-test summaries.",
    ),
    "tab_anova": _short(
        "tab_anova", "One-Way ANOVA Table",
        explanation=(
            "The classic one-way ANOVA table of a numeric variable by a factor: sums of squares, "
            "df, mean squares, F, p and η², with each group's n, mean and SD."
        ),
        formula="$$ F = \\dfrac{MS_{between}}{MS_{within}}, \\quad \\eta^2 = \\dfrac{SS_{between}}{SS_{total}} $$",
        decision_rules="- p < 0.05: at least one group mean differs.",
        core_assumptions="- Independent groups, roughly normal outcomes, equal variances.",
        interpretation="Follow a significant F with post-hoc comparisons.",
        example="Sepal length by species: F(2, 147) = 119.3, η² = 0.62.",
        realworld_apps="Reporting group comparisons.",
    ),
    "tab_posthoc": _short(
        "tab_posthoc", "Post-Hoc Comparisons",
        explanation=(
            "All pairwise comparisons of group means after a one-way ANOVA, by Tukey HSD (Tukey–"
            "Kramer; default), Bonferroni, Scheffé or uncorrected (LSD): mean difference, SE, t, "
            "p, 95% CI and both group sizes."
        ),
        formula="$$ t = \\dfrac{\\bar{y}_1 - \\bar{y}_2}{\\sqrt{MS_W(1/n_1 + 1/n_2)}} $$",
        decision_rules="- A pair differs when its p < 0.05 (adjusted, except for uncorrected).",
        core_assumptions="- The one-way ANOVA assumptions; at least 3 groups.",
        interpretation="The CIs are simultaneous for the chosen method (not for uncorrected).",
        example="Tukey comparisons of the three iris species.",
        realworld_apps="Reporting which groups differ.",
    ),
    "tab_effect_sizes": _short(
        "tab_effect_sizes", "Effect Size Table",
        explanation=(
            "Effect sizes for the difference between **each pair of groups** of the grouping "
            "variable, for each numeric variable: group n, means and SDs, Cohen's d, Hedges' g, "
            "Glass's Δ and the common-language effect size, with a Student t-test. With more than "
            "two groups the pairs' p-values are not adjusted for their number."
        ),
        formula="$$ d = \\dfrac{\\bar{x}_1 - \\bar{x}_2}{s_p}, \\quad g = d\\left(1 - \\dfrac{3}{4(n_1 + n_2) - 9}\\right) $$",
        decision_rules="- Cohen's d: below 0.2 negligible, 0.2–0.5 small, 0.5–0.8 medium, above 0.8 large.",
        core_assumptions="- A grouping variable with at least two groups; every pair of groups is compared.",
        interpretation="Report an effect size alongside every p-value.",
        example="Setosa vs versicolor sepal length: d = −2.10.",
        realworld_apps="Reporting and meta-analysis.",
    ),
    "tab_regression_coefficients": _short(
        "tab_regression_coefficients", "Regression Coefficients",
        explanation=(
            "An OLS regression of a numeric variable on numeric predictors, with an intercept by "
            "default: each coefficient with SE, t, p and 95% CI, and the model's R², adjusted R², "
            "F test and residual SE."
        ),
        formula="$$ \\hat{\\beta} = (X^\\top X)^{-1} X^\\top y $$",
        decision_rules="- A predictor's p < 0.05 (CI excluding 0): it adds to the model given the others.",
        core_assumptions="- Linear relations, independent errors of constant variance, roughly normal residuals.",
        interpretation="For diagnostics and categorical predictors use Linear Regression.",
        example="mpg on horsepower and weight: R² = 0.83.",
        realworld_apps="Reporting regression results.",
    ),
    "tab_outliers": _short(
        "tab_outliers", "Outlier Detection",
        explanation=(
            "Flags outliers in each numeric variable by the IQR rule (default, fences at "
            "threshold × IQR beyond the quartiles, threshold 1.5) or by |z| above the threshold "
            "(set it to 3 for the usual z rule). It lists the flagged values with a summary and a "
            "boxplot."
        ),
        formula="$$ \\text{IQR rule: } x < Q_1 - c\\,IQR \\ \\text{or} \\ x > Q_3 + c\\,IQR; \\qquad \\text{z rule: } |z| > c $$",
        decision_rules="- Flagged values deserve a check; do not remove them only because they are flagged.",
        core_assumptions="- Numeric variables. The z rule assumes roughly normal data.",
        interpretation="The summary gives the fences and the mean and SD without the outliers.",
        example="Four sepal widths lie outside the IQR fences.",
        realworld_apps="Data cleaning.",
    ),
    "tab_multiple_testing": _short(
        "tab_multiple_testing", "Multiple Testing Correction",
        explanation=(
            "For each numeric variable, one test across **all the groups** of the grouping "
            "variable (a Student t-test for two groups, a one-way ANOVA for more), then the "
            "p-values corrected for multiple testing: "
            "Bonferroni, Holm and Benjamini-Hochberg (all by default), or one of them."
        ),
        formula="$$ p_{Bonf} = \\min(1, m\\,p), \\quad p_{(i)}^{BH} = \\min_{j \\ge i}\\left(\\dfrac{m}{j}\\,p_{(j)}\\right) $$",
        decision_rules="- A corrected p < 0.05 is significant. Bonferroni and Holm control the family-wise error rate; BH the false discovery rate.",
        core_assumptions="- A grouping variable with at least two groups; each variable's test uses all of them.",
        interpretation="Holm is never less powerful than Bonferroni; BH finds more effects at the cost of some false discoveries.",
        example="Three flower measurements compared between two species.",
        realworld_apps="Several outcomes or biomarkers tested at once.",
    ),
})
