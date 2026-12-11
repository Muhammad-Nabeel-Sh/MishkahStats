"""Refined workflow grouping.

The registry's coarse ``group`` values pack many tests into one Analyze section
(e.g. "Compare Groups" ~48 tests, "Assumptions & Diagnostics" ~39), which makes
the page slow to render. This module maps those tests into smaller sections.

Both ``analyzer.list_tests`` (Test Catalog + analysis dialogs) and
``finder.categorize_registry`` (the Analyze workflow) apply this mapping, so the
two views always agree.
"""

from __future__ import annotations

# ── Compare Groups → three sections ─────────────────────────────────────────
_COMPARE: dict[str, str] = {}

for _tid in (
    "independent_ttest", "one_sample_ttest", "paired_ttest", "one_way_anova",
    "welch_ttest", "f_test_variances", "welch_anova", "two_way_anova",
    "one_sample_z_test", "ancova", "repeated_measures_anova", "manova",
    "tost_equivalence", "yuen_ttest", "hotelling_t2", "non_inferiority",
    "mixed_anova",
    "r_mancova", "r_rm_manova", "r_one_sample_hotelling",
):
    _COMPARE[_tid] = "Parametric"

for _tid in (
    "mann_whitney", "kruskal_wallis", "one_sample_wilcoxon",
    "sign_test_one_sample", "wilcoxon_paired", "sign_test_paired", "friedman",
    "moods_median", "permutation_manova", "brunner_munzel", "two_sample_ks",
    "jonckheere_terpstra", "page_test", "mann_kendall", "bootstrap_ci",
    "permutation_test",
    "ansari_bradley_test", "mood_scale_test", "klotz_test", "lepage_test",
    "cucconi_test",
    "r_bws_test", "r_siegel_tukey", "r_moses_test", "r_conover_squared_ranks",
    "r_exact_wilcoxon", "r_pitman_morgan", "r_brown_forsythe_anova",
    "r_alexander_govern", "r_van_der_waerden", "r_k_sample_ad", "r_quade",
    "r_durbin", "r_skillings_mack", "rank_epsilon_squared",
    "r_fligner_policello", "r_cvm_two_sample", "r_epps_singleton",
    "r_zhang_two_sample", "r_cox_stuart",
):
    _COMPARE[_tid] = "Non-parametric"

for _tid in (
    "one_sample_proportion", "binomial_test", "multinomial_test",
    "chi_square_gof", "poisson_gof", "chi_square_2x2",
    "chi_square_independence", "mcnemar_test", "cochrans_q",
    "fisher_exact_test", "cmh_test", "two_sample_proportion", "g_test_gof", "g_test_independence",
    "barnard_exact_test", "boschloo_exact_test", "stuart_maxwell",
    "r_bhapkar", "r_lehmacher", "r_woolf", "r_exact_rxc",
):
    _COMPARE[_tid] = "Categorical"

# ── Assumptions & Diagnostics → four sections ───────────────────────────────
_DIAGNOSTICS: dict[str, str] = {}

for _tid in (
    "shapiro_wilk", "ks_normality", "anderson_darling", "jarque_bera",
    "shapiro_francia", "cramer_von_mises",
    "dagostino", "mardia", "bartlett_sphericity", "mauchly_sphericity",
    "transformation_explorer",
):
    _DIAGNOSTICS[_tid] = "Normality & Distribution"

for _tid in (
    "levene_test", "bartlett_test", "fligner_killeen", "brown_forsythe",
    "cochran_c", "chi2_variance", "breusch_pagan", "white_test",
):
    _DIAGNOSTICS[_tid] = "Variance & Homogeneity"

for _tid in (
    "durbin_watson", "ljung_box", "breusch_godfrey", "von_neumann",
    "rainbow_test", "reset_test", "chow_test", "kpss", "adf", "pettitt",
    "vif", "tolerance", "condition_index",
):
    _DIAGNOSTICS[_tid] = "Independence & Collinearity"

for _tid in (
    "grubbs", "rosner", "mahalanobis", "iqr_outliers", "robust_outliers_mcd",
    "cooks_distance", "dffits", "leverage", "dfbetas",
):
    _DIAGNOSTICS[_tid] = "Outliers & Influence"

_REFINED: dict[str, str] = {**_COMPARE, **_DIAGNOSTICS}

# The refined section names, in workflow order (used by the frontend colors).
REFINED_SECTIONS: list[str] = [
    "Normality & Distribution",
    "Variance & Homogeneity",
    "Independence & Collinearity",
    "Outliers & Influence",
    "Parametric",
    "Non-parametric",
    "Categorical",
]


def refined_group(test_id: str, default: str) -> str:
    """Return the finer workflow section for a test id (or the default)."""
    return _REFINED.get(test_id, default)


def is_refined(test_id: str) -> bool:
    return test_id in _REFINED
