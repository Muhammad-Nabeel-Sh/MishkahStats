"""Catalog detail pages for the ordinal association / stratified categorical domain."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_goodman_kruskal_gamma": {
        "name": "Goodman–Kruskal Gamma",
        "test_id": "r_goodman_kruskal_gamma",
        "objective": "Association/Correlation",
        "dependent_var": "Ordinal",
        "independent_var": "Ordinal",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Goodman–Kruskal gamma** measures the monotone association between two "
            "**ordinal** variables. It compares concordant pairs (C) — pairs ordered "
            "the same way on both variables — with discordant pairs (D), ignoring "
            "ties entirely. $H_0$: there is no ordinal association ($\\gamma = 0$)."
        ),
        "formula": "$$ \\gamma = \\frac{C - D}{C + D} $$\n\nwith :orange[$C$] concordant and :orange[$D$] discordant pairs.",
        "decision_rules": (
            "- :orange[$\\gamma > 0$] — positive monotone association.\n"
            "- :orange[$\\gamma < 0$] — negative monotone association.\n"
            "- Judge significance from the 95% CI (excludes 0 ⇒ significant)."
        ),
        "core_assumptions": (
            "- Both variables are **ordinal** (at least ordinal, ties allowed).\n"
            "- Observations are independent.\n"
            "- Large n for the normal-approximation CI."
        ),
        "interpretation": "γ ranges −1 to +1 and is *symmetric*; it ignores ties, so it can look large when many pairs are tied.",
        "example": "Associating a disease-severity score (mild/moderate/severe) with an ordered tumour grade.",
        "realworld_apps": "Survey Likert scales, clinical severity grading, ordered quality ratings.",
    },
    "r_somers_d": {
        "name": "Somers' D",
        "test_id": "r_somers_d",
        "objective": "Association/Correlation",
        "dependent_var": "Ordinal",
        "independent_var": "Ordinal",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Somers' D** is an asymmetric ordinal association measure that corrects "
            "for ties on the *predictor*. Choosing the direction sets which variable is "
            "treated as the response, so D answers 'how well does X predict the ordering "
            "of Y?'. $H_0$: no association ($D = 0$)."
        ),
        "formula": "$$ D = \\frac{C - D}{C + D + T} $$\n\nwhere :orange[$T$] counts pairs tied on the predictor variable.",
        "decision_rules": (
            "- :orange[$D > 0$] — concordant (positive) association.\n"
            "- :orange[$D < 0$] — discordant (negative) association.\n"
            "- Interpret the CI; D is bounded in [−1, 1]."
        ),
        "core_assumptions": (
            "- Ordinal response and ordinal predictor.\n"
            "- Independent observations; a clear choice of which variable is the response."
        ),
        "interpretation": "Because the denominator drops predictor ties, D is generally smaller than γ; the asymmetry is the point.",
        "example": "Predicting ordered patient satisfaction from ordered wait-time category.",
        "realworld_apps": "Service-quality studies, epidemiology, social-science ordered outcomes.",
    },
    "r_kendall_tau_c": {
        "name": "Kendall's τ-c (Stuart's τ-c)",
        "test_id": "r_kendall_tau_c",
        "objective": "Association/Correlation",
        "dependent_var": "Ordinal",
        "independent_var": "Ordinal",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Kendall's τ-c** (Stuart's τ-c) is a tie-corrected rank correlation "
            "designed for **rectangular** ordinal tables, where the number of rows and "
            "columns differ. It normalises the concordant-minus-discordant count by the "
            "table's smaller dimension. $H_0$: no association ($\\tau_c = 0$)."
        ),
        "formula": "$$ \\tau_c = \\frac{2\\,m\\,(C - D)}{n^2\\,(m - 1)} $$\n\nwith :orange[$m = \\min(r, c)$] the smaller table dimension.",
        "decision_rules": (
            "- :orange[$\\tau_c > 0$] — positive monotone association.\n"
            "- :orange[$\\tau_c < 0$] — negative monotone association.\n"
            "- Prefer τ-c over τ-b when the table is **not square**."
        ),
        "core_assumptions": (
            "- Two ordinal variables forming an r×c table (r ≠ c is fine).\n"
            "- Independent observations; enough pairs for the normal-approximation CI."
        ),
        "interpretation": "τ-c is bounded in [−1, 1] and remains comparable across tables of different shapes.",
        "example": "Relating a 3-level exposure to a 5-level outcome score.",
        "realworld_apps": "Epidemiology (exposure–outcome gradients), psychometrics, ordered survey data.",
    },
    "r_yule_q": {
        "name": "Yule's Q",
        "test_id": "r_yule_q",
        "objective": "Association/Correlation",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Yule's Q** expresses the association in a **2×2** table as a function of "
            "the cross-product ratio (odds ratio). It ranges from −1 (perfect negative "
            "association) through 0 (independence) to +1 (perfect positive association). "
            "$H_0$: the two binary variables are independent ($Q = 0$)."
        ),
        "formula": "$$ Q = \\frac{ad - bc}{ad + bc} $$\n\nfor the 2×2 table $\\begin{smallmatrix}a & b\\\\ c & d\\end{smallmatrix}$.",
        "decision_rules": (
            "- :orange[$Q > 0$] — positive association; :orange[$Q < 0$] — negative.\n"
            "- :orange[$|Q|$] near 1 ⇒ strong association, near 0 ⇒ weak.\n"
            "- Cells must all be non-zero for a finite Q."
        ),
        "core_assumptions": (
            "- Two **binary** variables (a 2×2 contingency table).\n"
            "- Independent observations; non-zero cell counts."
        ),
        "interpretation": "Q is a monotone transform of the odds ratio: Q = (OR − 1)/(OR + 1).",
        "example": "Association between a binary risk factor and a binary disease outcome.",
        "realworld_apps": "Epidemiology 2×2 tables, market research, any binary–binary screen.",
    },
    "r_yule_y": {
        "name": "Yule's Y",
        "test_id": "r_yule_y",
        "objective": "Association/Correlation",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Yule's Y** (the coefficient of colligation) is a square-root-stabilised "
            "version of Yule's Q for a **2×2** table. It is less sensitive to extreme "
            "cell counts than Q while keeping the same −1…+1 range. $H_0$: independence "
            "($Y = 0$)."
        ),
        "formula": "$$ Y = \\frac{\\sqrt{ad} - \\sqrt{bc}}{\\sqrt{ad} + \\sqrt{bc}} $$",
        "decision_rules": (
            "- :orange[$Y > 0$] — positive association; :orange[$Y < 0$] — negative.\n"
            "- :orange[$|Y|$] near 1 ⇒ strong association.\n"
            "- Y is the square-root transform of the odds ratio: $Y = (\\sqrt{OR}-1)/(\\sqrt{OR}+1)$."
        ),
        "core_assumptions": (
            "- Two **binary** variables (a 2×2 contingency table).\n"
            "- Independent observations; non-zero cell counts."
        ),
        "interpretation": "Y is numerically smaller than Q for the same table, so it is a more conservative association summary.",
        "example": "Comparing the strength of a biomarker's link to disease across two studies.",
        "realworld_apps": "Biostatistics, genetics (2×2 case-control tables), education research.",
    },
    "r_bhapkar": {
        "name": "Bhapkar Test (Marginal Homogeneity)",
        "test_id": "r_bhapkar",
        "objective": "Comparison",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Bhapkar test** tests whether two **paired** categorical ratings have "
            "the same marginal distribution (marginal homogeneity) in a square "
            "contingency table. It is a refinement of the Stuart–Maxwell test with a "
            "more accurate reference distribution. $H_0$: the two ratings have identical "
            "margins."
        ),
        "formula": "$$ \\chi^2_B = \\frac{\\chi^2_{SM}}{1 - \\chi^2_{SM}/N} \\sim \\chi^2_{k-1} $$",
        "decision_rules": (
            "- Reject $H_0$ (margins differ) when :orange[$p < \\alpha$].\n"
            "- Non-significant ⇒ the two ratings are exchangeable on the margins."
        ),
        "core_assumptions": (
            "- **Paired** measurements on the same subjects.\n"
            "- A square table of counts with at least two categories.\n"
            "- Adequate expected counts for the χ² approximation."
        ),
        "interpretation": "A significant result means one rating is systematically shifted relative to the other (not just disagreement).",
        "example": "Comparing pre-test and post-test classification of the same patients into ordered categories.",
        "realworld_apps": "Paired diagnostic agreement, pre/post categorical shifts, rater-versus-rater margins.",
    },
    "r_lehmacher": {
        "name": "Lehmacher Test (Marginal Homogeneity)",
        "test_id": "r_lehmacher",
        "objective": "Comparison",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Dependent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Lehmacher test** performs a **per-category** test of marginal "
            "homogeneity for paired categorical ratings, then adjusts the p-values for "
            "multiplicity (Hochberg). It localises *which* category margins differ. "
            "$H_0$: the margins are equal in every category."
        ),
        "formula": "$$ z_k = \\frac{(n_{k\\cdot} - n_{\\cdot k})^2}{n_{k\\cdot} + n_{\\cdot k} - 2 n_{kk}} \\sim \\chi^2_1 $$",
        "decision_rules": (
            "- Reject the margin for category $k$ when the adjusted :orange[$p < \\alpha$].\n"
            "- Compare the raw and Hochberg-adjusted p-values."
        ),
        "core_assumptions": (
            "- **Paired** measurements on a square table of categories.\n"
            "- Sufficient counts per category; independent subjects."
        ),
        "interpretation": "A single significant category pinpoints the shift — e.g. more subjects moved into 'improved' than out of it.",
        "example": "Identifying which severity category shifted between two clinical assessments.",
        "realworld_apps": "Rater agreement refinement, longitudinal category shifts, survey response migration.",
    },
    "r_woolf": {
        "name": "Woolf Test (Homogeneity of Odds Ratios)",
        "test_id": "r_woolf",
        "objective": "Association/Correlation",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Woolf test** checks whether the **odds ratio** of a 2×2 association "
            "is constant across strata — i.e. whether a third variable modifies the "
            "association. It is the 2×2×k analogue of the Breslow–Day / Woolf tests. "
            "$H_0$: the odds ratio is homogeneous across strata."
        ),
        "formula": "$$ X^2 = \\sum_k w_k \\left(\\ln \\hat{OR}_k - \\overline{\\ln OR}\\right)^2 \\sim \\chi^2_{k-1} $$",
        "decision_rules": (
            "- Reject $H_0$ (heterogeneous ORs) when :orange[$p < \\alpha$] ⇒ possible effect modification.\n"
            "- Non-significant ⇒ a single pooled odds ratio is reasonable."
        ),
        "core_assumptions": (
            "- Two binary variables plus a stratification variable (2×2×k table).\n"
            "- Independent observations within and across strata."
        ),
        "interpretation": "A homogeneous result supports reporting one pooled OR; heterogeneity warns that the effect depends on the stratum.",
        "example": "Checking whether a treatment's odds ratio is the same across age groups.",
        "realworld_apps": "Subgroup analysis in trials, confounder assessment, stratified epidemiology.",
    },
    "r_exact_rxc": {
        "name": "Exact Test for Contingency Tables",
        "test_id": "r_exact_rxc",
        "objective": "Association/Correlation",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "An **exact** test of independence for a contingency table, giving a valid "
            "p-value without relying on large-sample χ² approximations. It is the method "
            "of choice when expected cell counts are small. $H_0$: the two categorical "
            "variables are independent. This build of the *Exact* package supports 2×2 "
            "tables."
        ),
        "formula": "$$ p = \\sum_{\\text{tables as extreme}} P(T \\mid \\text{margins}) $$\n\nusing a hypergeometric / Boschloo-style exact distribution.",
        "decision_rules": (
            "- Reject independence when :orange[$p < \\alpha$].\n"
            "- Preferred over Pearson χ² when any expected count is small (< 5)."
        ),
        "core_assumptions": (
            "- Independent observations classified on two categorical variables.\n"
            "- Fixed margins (conditional inference) — standard for exact tests."
        ),
        "interpretation": "An exact p-value is conservative and assumption-light; report it alongside the cell counts.",
        "example": "Testing a rare adverse-event association in a small 2×2 safety table.",
        "realworld_apps": "Small clinical trials, rare-event pharmacovigilance, any sparse contingency table.",
    },
    "r_zelen_test": {
        "name": "Zelen's Exact Test (Homogeneity of Odds Ratios)",
        "test_id": "r_zelen_test",
        "objective": "Association/Correlation",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "**Zelen's exact test** checks whether the odds ratio of a 2×2 "
            "association is constant across strata, using an **exact conditional** "
            "(network-enumeration) null distribution — the exact analogue of the "
            "Breslow–Day/Woolf tests. Preferred for sparse strata."
        ),
        "formula": (
            "$$ P = \\Pr\\big(\\text{as or more extreme than observed} \\mid "
            "\\text{fixed margins}\\big) $$"
        ),
        "decision_rules": (
            "- Reject homogeneity (H₀) when p < α → evidence of effect modification.\n"
            "- Use when expected cell counts are small."
        ),
        "core_assumptions": (
            "- Independent 2×2 tables per stratum; binary exposure/outcome.\n"
            "- Conditioning on the margins; no large-sample assumption."
        ),
        "interpretation": "A small p means the association (odds ratio) differs across strata.",
        "example": "Pooling several small centres where each 2×2 table is sparse.",
        "realworld_apps": "Meta-analysis of sparse 2×2 tables, stratified epidemiology.",
    },
    "r_tarone_breslow_day": {
        "name": "Breslow–Day Test with Tarone Correction",
        "test_id": "r_tarone_breslow_day",
        "objective": "Association/Correlation",
        "dependent_var": "Categorical",
        "independent_var": "Categorical",
        "groups": "More than 2",
        "relation": "Independent",
        "distribution": "Non-normal",
        "explanation": (
            "The **Breslow–Day test** for homogeneity of odds ratios, with "
            "**Tarone's correction** for sparse strata (a bias/continuity "
            "adjustment). Validates whether a Mantel–Haenszel pooled odds ratio "
            "is appropriate."
        ),
        "formula": "$$ X^2 = \\sum_k \\frac{(O_k - E_k)^2}{V_k}\\ (\\text{Tarone-adjusted}) $$",
        "decision_rules": (
            "- Reject homogeneity (H₀) when p < α → do not pool the odds ratios.\n"
            "- Tarone's correction improves the χ² approximation in sparse tables."
        ),
        "core_assumptions": (
            "- Independent 2×2 tables per stratum; adequate expected counts (Tarone "
            "helps when sparse)."
        ),
        "interpretation": "A non-significant result supports pooling the strata into one odds ratio.",
        "example": "Checking a stratified 2×2 analysis before reporting a pooled OR.",
        "realworld_apps": "Case-control studies, stratified 2×2 meta-analysis.",
    },
}
