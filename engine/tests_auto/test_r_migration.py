"""Cross-validation for the cautious Python->R migrations.

For each migrated test we run BOTH the original Python implementation and the R
action on the same data and assert the key statistics agree.  This is the safety
net that lets a migration be trusted: the UI contract stays, and the numbers are
verified against the implementation being replaced.
"""

import numpy as np
import pytest

import r_bridge
import recipes
from datasets import DatasetManager


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("migrate")))


def test_migrated_entries_are_flagged():
    from analyzer import TEST_REGISTRY

    for tid in ("independent_ttest", "welch_ttest", "one_sample_ttest",
                "paired_ttest", "f_test_variances", "one_sample_z_test",
                "one_way_anova", "welch_anova", "two_way_anova", "ancova",
                "repeated_measures_anova", "mann_whitney", "kruskal_wallis",
                "wilcoxon_paired", "two_sample_ks", "one_sample_wilcoxon",
                "sign_test_one_sample", "sign_test_paired", "friedman",
                "moods_median", "brunner_munzel", "mann_kendall",
                "chi_square_gof", "chi_square_2x2", "chi_square_independence",
                "mcnemar_test", "fisher_exact_test", "cmh_test",
                "one_sample_proportion", "two_sample_proportion", "g_test_gof",
                "cochrans_q", "stuart_maxwell", "pearson_correlation",
                "spearman_correlation", "kendall_tau_b", "point_biserial",
                "partial_correlation", "semipartial_correlation",
                "distance_correlation", "barnard_exact_test",
                "boschloo_exact_test"):
        assert TEST_REGISTRY[tid].get("r_migrated") is True, tid
        assert callable(TEST_REGISTRY[tid]["run"])


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_independent_ttest_r_matches_python():
    from tests.parametric import _ttest_stats

    rng = np.random.default_rng(0)
    x = rng.normal(5.0, 1.2, 40)
    y = rng.normal(4.4, 2.0, 35)
    s = _ttest_stats(x, y, 0.05, "two")

    payload = {
        "data": {"dv": list(x) + list(y),
                 "group": ["A"] * len(x) + ["B"] * len(y)},
        "roles": {"dv": ["dv"], "group": ["group"]},
        "group1": "A", "group2": "B", "alpha": 0.05, "tails": "two",
    }
    r = r_bridge.run_r("ttest_independent", payload)

    assert r["n1"] == len(x) and r["n2"] == len(y)
    assert r["t_student"] == pytest.approx(s["t_student"], rel=1e-9, abs=1e-9)
    assert r["p_student"] == pytest.approx(s["p_student"], rel=1e-9, abs=1e-12)
    assert r["df_student"] == pytest.approx(s["df_student"])
    assert r["t_welch"] == pytest.approx(s["t_welch"], rel=1e-9, abs=1e-9)
    assert r["p_welch"] == pytest.approx(s["p_welch"], rel=1e-9, abs=1e-12)
    assert r["df_welch"] == pytest.approx(s["df_welch"], rel=1e-9)
    assert r["m1"] == pytest.approx(s["m1"], rel=1e-12)
    assert r["sd1"] == pytest.approx(s["sd1"], rel=1e-12)
    assert r["cohens_d"] == pytest.approx(s["cohens_d"], rel=1e-9)
    assert r["hedges_g"] == pytest.approx(s["hedges_g"], rel=1e-9)
    assert r["ci_low_student"] == pytest.approx(s["ci_low_student"], rel=1e-9, abs=1e-9)
    assert r["ci_high_student"] == pytest.approx(s["ci_high_student"], rel=1e-9, abs=1e-9)
    # Levene with center = mean (scipy default).
    assert r["levene_stat"] == pytest.approx(s["levene_stat"], rel=1e-6, abs=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_independent_ttest_migrated_run(manager):
    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": "independent_ttest", "dataset_id": "iris",
         "params": {"dv": "Sepal.Length", "group": "Species"}},
        manager, record=False,
    )
    assert env["ok"], env.get("error")
    assert env["title"] == "Student's t-test (Independent)"
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])


def _payload_two(x, y, **extra):
    return {
        "data": {"dv": list(x) + list(y),
                 "group": ["A"] * len(x) + ["B"] * len(y)},
        "roles": {"dv": ["dv"], "group": ["group"]},
        "group1": "A", "group2": "B", **extra,
    }


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_welch_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(1)
    x = rng.normal(5.0, 1.0, 30); y = rng.normal(4.5, 2.5, 40)
    t, p = sps.ttest_ind(x, y, equal_var=False)
    r = r_bridge.run_r("ttest_welch", _payload_two(x, y, alpha=0.05, tails="two"))
    assert r["t"] == pytest.approx(t, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    n1, n2 = len(x), len(y)
    s1, s2 = np.std(x, ddof=1), np.std(y, ddof=1)
    pooled = np.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2))
    assert r["cohens_d"] == pytest.approx((np.mean(x) - np.mean(y)) / pooled, rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_one_sample_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(2).normal(1.5, 2.0, 25)
    t, p = sps.ttest_1samp(x, 0.0)
    r = r_bridge.run_r("ttest_one_sample",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]},
                        "mu": 0.0, "alpha": 0.05, "tails": "two"})
    assert r["t"] == pytest.approx(t, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    assert r["sd"] == pytest.approx(np.std(x, ddof=1), rel=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_paired_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(3)
    a = rng.normal(5, 1, 30); b = a * 0.6 + rng.normal(2, 1, 30)
    t, p = sps.ttest_rel(a, b)
    r = r_bridge.run_r("ttest_paired",
                       {"data": {"dv1": list(a), "dv2": list(b)},
                        "roles": {"dv1": ["dv1"], "dv2": ["dv2"]},
                        "alpha": 0.05, "tails": "two"})
    assert r["t"] == pytest.approx(t, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    assert r["r"] == pytest.approx(np.corrcoef(a, b)[0, 1], rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_ftest_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(4)
    x = rng.normal(0, 1.0, 20); y = rng.normal(0, 2.0, 25)
    s1, s2 = np.var(x, ddof=1), np.var(y, ddof=1)
    if s1 >= s2:
        f, df1, df2 = s1 / s2, len(x) - 1, len(y) - 1
    else:
        f, df1, df2 = s2 / s1, len(y) - 1, len(x) - 1
    p = 2 * (1 - sps.f.cdf(f, df1, df2))
    r = r_bridge.run_r("ftest_variances", _payload_two(x, y, alpha=0.05))
    assert r["f"] == pytest.approx(f, rel=1e-9)
    assert r["df1"] == df1 and r["df2"] == df2
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.parametrize("test_id,dataset_id,params", [
    ("welch_ttest", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("one_sample_ttest", "iris", {"dv": "Sepal.Length"}),
    ("paired_ttest", "iris", {"dv1": "Sepal.Length", "dv2": "Petal.Length"}),
    ("f_test_variances", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("one_sample_z_test", "iris", {"dv": "Sepal.Length", "sigma": 1.0}),
    ("one_way_anova", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("welch_anova", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("two_way_anova", "mtcars", {"dv": "mpg", "factor_a": "cyl", "factor_b": "am"}),
    ("ancova", "mtcars", {"dv": "mpg", "group": "cyl", "covariate": "wt"}),
    ("repeated_measures_anova", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
    ("mann_whitney", "mtcars", {"dv": "mpg", "group": "am"}),
    ("kruskal_wallis", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("wilcoxon_paired", "iris", {"dv1": "Sepal.Length", "dv2": "Petal.Length"}),
    ("two_sample_ks", "mtcars", {"dv": "mpg", "group": "am"}),
    ("one_sample_wilcoxon", "iris", {"dv": "Sepal.Length"}),
    ("sign_test_one_sample", "iris", {"dv": "Sepal.Length"}),
    ("sign_test_paired", "iris", {"dv1": "Sepal.Length", "dv2": "Petal.Length"}),
    ("friedman", "iris",
     {"variables": ["Sepal.Length", "Petal.Length", "Sepal.Width"]}),
    ("moods_median", "iris", {"dv": "Sepal.Length", "group": "Species"}),
    ("brunner_munzel", "mtcars", {"dv": "mpg", "group": "am"}),
    ("mann_kendall", "iris", {"dv": "Sepal.Length"}),
    ("chi_square_gof", "iris", {"dv": "Species"}),
    ("chi_square_2x2", "mtcars", {"col1": "am", "col2": "vs"}),
    ("chi_square_independence", "mtcars", {"col1": "cyl", "col2": "gear"}),
    ("mcnemar_test", "mtcars", {"col1": "am", "col2": "vs"}),
    ("fisher_exact_test", "mtcars", {"col1": "am", "col2": "vs"}),
    ("one_sample_proportion", "iris", {"dv": "Species"}),
    ("two_sample_proportion", "mtcars", {"dv": "am", "group": "vs"}),
    ("g_test_gof", "iris", {"dv": "Species"}),
    ("cochrans_q", "mtcars", {"variables": ["am", "vs"]}),
    ("stuart_maxwell", "mtcars", {"col1": "cyl", "col2": "gear"}),
    ("pearson_correlation", "iris", {"x_col": "Sepal.Length", "y_col": "Petal.Length"}),
    ("spearman_correlation", "iris", {"x_col": "Sepal.Length", "y_col": "Petal.Length"}),
    ("kendall_tau_b", "iris", {"x_col": "Sepal.Length", "y_col": "Petal.Length"}),
    ("point_biserial", "mtcars", {"dv": "mpg", "group": "am"}),
    ("partial_correlation", "iris",
     {"x_col": "Sepal.Length", "y_col": "Petal.Length", "covariates": ["Sepal.Width"]}),
    ("semipartial_correlation", "iris",
     {"x_col": "Sepal.Length", "y_col": "Petal.Length", "covariates": ["Sepal.Width"]}),
    ("distance_correlation", "iris",
     {"x_col": "Sepal.Length", "y_col": "Petal.Length", "permutations": 300}),
    ("barnard_exact_test", "mtcars", {"col1": "am", "col2": "vs"}),
    ("boschloo_exact_test", "mtcars", {"col1": "am", "col2": "vs"}),
])
def test_migrated_runs(manager, test_id, dataset_id, params):
    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_ztest_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(5).normal(5.0, 2.0, 30)
    sigma = 2.0
    r = r_bridge.run_r("ztest_one_sample",
                       {"data": {"dv": list(x)}, "roles": {"dv": ["dv"]},
                        "mu": 0.0, "sigma": sigma, "alpha": 0.05, "tails": "two"})
    n = len(x)
    se = sigma / np.sqrt(n)
    z = (np.mean(x) - 0.0) / se
    assert r["z"] == pytest.approx(z, rel=1e-12)
    assert r["p_value"] == pytest.approx(2 * (1 - sps.norm.cdf(abs(z))), rel=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_one_way_anova_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(6)
    g = {"A": rng.normal(5, 1, 20), "B": rng.normal(5.5, 1, 25), "C": rng.normal(6, 1, 18)}
    f, p = sps.f_oneway(*g.values())
    r = r_bridge.run_r("anova_one_way", {
        "data": {"dv": list(np.concatenate(list(g.values()))),
                 "group": [k for k, v in g.items() for _ in v]},
        "roles": {"dv": ["dv"], "group": ["group"]}, "alpha": 0.05})
    assert r["f"] == pytest.approx(f, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)
    grand = np.concatenate(list(g.values()))
    ss_b = sum(len(v) * (np.mean(v) - grand.mean()) ** 2 for v in g.values())
    ss_t = ((grand - grand.mean()) ** 2).sum()
    assert r["eta2"] == pytest.approx(ss_b / ss_t, rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_welch_anova_r_matches_formula():
    rng = np.random.default_rng(7)
    g = {"A": rng.normal(5, 1, 20), "B": rng.normal(5.5, 3, 25), "C": rng.normal(6, 2, 18)}
    r = r_bridge.run_r("welch_anova", {
        "data": {"dv": list(np.concatenate(list(g.values()))),
                 "group": [k for k, v in g.items() for _ in v]},
        "roles": {"dv": ["dv"], "group": ["group"]}, "alpha": 0.05})
    n = np.array([len(v) for v in g.values()], dtype=float)
    means = np.array([np.mean(v) for v in g.values()])
    vars_ = np.array([np.var(v, ddof=1) for v in g.values()])
    k = len(g)
    w = n / vars_
    xt = np.sum(w * means) / np.sum(w)
    numer = np.sum(w * (means - xt) ** 2) / (k - 1)
    denom = 1 + (2 * (k - 2) / (k ** 2 - 1)) * np.sum(((1 - w / np.sum(w)) ** 2) / (n - 1))
    f_welch = numer / denom
    assert r["f"] == pytest.approx(f_welch, rel=1e-9)
    assert r["df1"] == k - 1


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_two_way_anova_r_matches_statsmodels():
    import pandas as pd
    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    rng = np.random.default_rng(8)
    A = np.repeat(["a1", "a2"], 30)
    B = np.tile(np.repeat(["b1", "b2"], 15), 2)
    y = rng.normal(0, 1, 60) + (A == "a2") * 0.5 + (B == "b2") * 0.3
    an = sm.stats.anova_lm(ols("y ~ C(A) * C(B)", data=pd.DataFrame({"y": y, "A": A, "B": B})).fit(), typ=2)
    r = r_bridge.run_r("anova_two_way", {
        "data": {"dv": list(y), "factor_a": list(A), "factor_b": list(B)},
        "roles": {"dv": ["dv"], "factor_a": ["factor_a"], "factor_b": ["factor_b"]},
        "alpha": 0.05})
    assert r["a"]["f"] == pytest.approx(an.loc["C(A)", "F"], rel=1e-6)
    assert r["a"]["p"] == pytest.approx(an.loc["C(A)", "PR(>F)"], rel=1e-6, abs=1e-12)
    assert r["b"]["p"] == pytest.approx(an.loc["C(B)", "PR(>F)"], rel=1e-6, abs=1e-12)
    assert r["ab"]["f"] == pytest.approx(an.loc["C(A):C(B)", "F"], rel=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_ancova_r_matches_statsmodels():
    import pandas as pd
    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    rng = np.random.default_rng(9)
    g = np.repeat(["g1", "g2"], 25)
    cov = rng.normal(0, 1, 50)
    y = 1 + (g == "g2") * 0.7 + 0.8 * cov + rng.normal(0, 1, 50)
    an = sm.stats.anova_lm(ols("y ~ C(g) + cov", data=pd.DataFrame({"y": y, "g": g, "cov": cov})).fit(), typ=2)
    r = r_bridge.run_r("ancova", {
        "data": {"dv": list(y), "group": list(g), "covariate": list(cov)},
        "roles": {"dv": ["dv"], "group": ["group"], "covariate": ["covariate"]},
        "alpha": 0.05})
    assert r["f_group"] == pytest.approx(an.loc["C(g)", "F"], rel=1e-6)
    assert r["p_value"] == pytest.approx(an.loc["C(g)", "PR(>F)"], rel=1e-6, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_rm_anova_r_matches_formula():
    rng = np.random.default_rng(10)
    Y = rng.normal(0, 1, (20, 3)) + np.array([0.0, 0.5, 1.0])
    names = ["v1", "v2", "v3"]
    r = r_bridge.run_r("repeated_measures_anova", {
        "data": {n: list(Y[:, i]) for i, n in enumerate(names)},
        "roles": {"variables": names}, "alpha": 0.05})
    n, k = Y.shape
    grand = Y.mean()
    ss_t = ((Y - grand) ** 2).sum()
    ss_s = k * ((Y.mean(1) - grand) ** 2).sum()
    ss_time = n * ((Y.mean(0) - grand) ** 2).sum()
    ss_e = ss_t - ss_s - ss_time
    f = (ss_time / (k - 1)) / (ss_e / ((n - 1) * (k - 1)))
    assert r["f"] == pytest.approx(f, rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_mann_whitney_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(11)
    x = rng.normal(5, 1, 30); y = rng.normal(5.6, 1.4, 35)
    u, p = sps.mannwhitneyu(x, y, method="asymptotic")
    r = r_bridge.run_r("mann_whitney", _payload_two(x, y, alpha=0.05, tails="two", method="asymptotic"))
    assert r["u"] == pytest.approx(u, rel=1e-9, abs=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-6, abs=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_kruskal_wallis_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(12)
    g = {"A": rng.normal(5, 1, 20), "B": rng.normal(5.5, 1, 25), "C": rng.normal(6.2, 1, 18)}
    h, p = sps.kruskal(*g.values())
    r = r_bridge.run_r("kruskal_wallis", {
        "data": {"dv": list(np.concatenate(list(g.values()))),
                 "group": [k for k, v in g.items() for _ in v]},
        "roles": {"dv": ["dv"], "group": ["group"]}, "alpha": 0.05})
    assert r["h"] == pytest.approx(h, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_wilcoxon_paired_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(13)
    a = rng.normal(5, 1, 30); b = a + rng.normal(0.4, 0.8, 30)
    st, p = sps.wilcoxon(a, b, method="asymptotic")
    r = r_bridge.run_r("wilcoxon_paired", {
        "data": {"dv1": list(a), "dv2": list(b)},
        "roles": {"dv1": ["dv1"], "dv2": ["dv2"]}, "alpha": 0.05, "tails": "two", "method": "asymptotic"})
    assert r["w"] == pytest.approx(st, rel=1e-9, abs=1e-9)
    # R and scipy differ slightly in the tie-corrected variance of the normal
    # approximation, so the asymptotic p-values agree only to ~5%.
    assert r["p_value"] == pytest.approx(p, rel=0.05)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_two_sample_ks_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(14)
    x = rng.normal(0, 1, 40); y = rng.normal(0.6, 1, 45)
    d, _ = sps.ks_2samp(x, y)
    r = r_bridge.run_r("two_sample_ks", _payload_two(x, y, alpha=0.05))
    assert r["d"] == pytest.approx(d, rel=1e-9, abs=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_one_sample_wilcoxon_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(15).normal(5, 1, 30)
    n = len(x)
    st, p = sps.wilcoxon(x, method="asymptotic")
    # scipy returns min(V+, V-) for two-sided; R returns V+ (sum of positive
    # ranks). |z| — and hence the effect size r — is identical either way.
    z_scipy = (st - n * (n + 1) / 4) / np.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    r = r_bridge.run_r("one_sample_wilcoxon", {
        "data": {"dv": list(x)}, "roles": {"dv": ["dv"]},
        "mu": 0.0, "alpha": 0.05, "tails": "two", "method": "asymptotic"})
    assert r["r"] == pytest.approx(abs(z_scipy) / np.sqrt(n), rel=1e-6)
    # Asymptotic p-values differ ~5% (continuity / tie-correction nuances).
    assert r["p_value"] == pytest.approx(p, rel=0.1)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_sign_one_r_matches_scipy():
    import scipy.stats as sps

    x = np.random.default_rng(16).normal(0.3, 1, 40)
    n_pos = int((x > 0).sum()); n_neg = int((x < 0).sum()); nt = n_pos + n_neg
    p = sps.binomtest(max(n_pos, n_neg), nt, 0.5).pvalue
    r = r_bridge.run_r("sign_test_one_sample", {
        "data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, "theta": 0.0, "alpha": 0.05})
    assert r["n_pos"] == n_pos and r["n_neg"] == n_neg
    assert r["p_value"] == pytest.approx(p, rel=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_sign_paired_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(17)
    a = rng.normal(5, 1, 35); b = a + rng.normal(0.2, 1, 35)
    d = b - a
    n_pos = int((d > 0).sum()); n_neg = int((d < 0).sum()); nt = n_pos + n_neg
    p = sps.binomtest(max(n_pos, n_neg), nt, 0.5).pvalue
    r = r_bridge.run_r("sign_test_paired", {
        "data": {"dv1": list(a), "dv2": list(b)},
        "roles": {"dv1": ["dv1"], "dv2": ["dv2"]}, "alpha": 0.05})
    assert r["n_pos"] == n_pos and r["n_neg"] == n_neg
    assert r["p_value"] == pytest.approx(p, rel=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_friedman_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(18)
    Y = rng.normal(0, 1, (20, 3)) + np.array([0.0, 0.4, 0.9])
    names = ["v1", "v2", "v3"]
    stat, p = sps.friedmanchisquare(*[Y[:, i] for i in range(3)])
    r = r_bridge.run_r("friedman", {
        "data": {n: list(Y[:, i]) for i, n in enumerate(names)},
        "roles": {"variables": names}, "alpha": 0.05})
    assert r["stat"] == pytest.approx(stat, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_moods_median_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(19)
    g = {"A": rng.normal(5, 1, 20), "B": rng.normal(5.5, 1, 22), "C": rng.normal(6, 1, 18)}
    allv = np.concatenate(list(g.values())); gm = np.median(allv)
    above = [int((v > gm).sum()) for v in g.values()]
    below = [int((v <= gm).sum()) for v in g.values()]
    chi2, p, _, _ = sps.chi2_contingency(np.column_stack([above, below]))
    r = r_bridge.run_r("moods_median", {
        "data": {"dv": list(allv), "group": [k for k, v in g.items() for _ in v]},
        "roles": {"dv": ["dv"], "group": ["group"]}, "alpha": 0.05})
    assert r["chi2"] == pytest.approx(chi2, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_brunner_munzel_r_matches_python_formula():
    import scipy.stats as sps

    rng = np.random.default_rng(20)
    x = rng.normal(5, 1, 30); y = rng.normal(5.6, 2, 35)
    n1, n2 = len(x), len(y)
    R = sps.rankdata(np.concatenate([x, y]))
    R2 = R[n1:]
    p_hat = (R2.mean() - (n2 + 1) / 2) / n1
    r = r_bridge.run_r("brunner_munzel", _payload_two(x, y, alpha=0.05))
    assert r["p_hat"] == pytest.approx(p_hat, rel=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_mann_kendall_r_matches_python_formula():
    import scipy.stats as sps

    from tests.nonparametric import _kendall_s

    x = np.random.default_rng(21).normal(0, 1, 20) + np.arange(20) * 0.1
    S, var_s = _kendall_s(x)
    z = (S - np.sign(S)) / np.sqrt(var_s)
    p = 2 * (1 - sps.norm.cdf(abs(z)))
    r = r_bridge.run_r("mann_kendall", {
        "data": {"dv": list(x)}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["s"] == pytest.approx(S, rel=1e-9, abs=1e-9)
    assert r["z"] == pytest.approx(z, rel=1e-6, abs=1e-6)
    assert r["p_value"] == pytest.approx(p, rel=1e-6, abs=1e-6)


def _table_columns(tab):
    col1, col2 = [], []
    for i in range(tab.shape[0]):
        for j in range(tab.shape[1]):
            col1 += [f"r{i}"] * int(tab[i, j])
            col2 += [f"c{j}"] * int(tab[i, j])
    return col1, col2


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_chi_square_gof_r_matches_scipy():
    import scipy.stats as sps

    obs = np.array([18, 22, 20, 25, 15])
    vals = [f"c{i}" for i, k in enumerate(obs) for _ in range(int(k))]
    chi2, p = sps.chisquare(obs)
    r = r_bridge.run_r("chi_square_gof", {
        "data": {"dv": vals}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["chi2"] == pytest.approx(chi2, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_chi_square_2x2_r_matches_scipy():
    import scipy.stats as sps

    tab = np.array([[20, 10], [8, 22]])
    chi2, p, _, _ = sps.chi2_contingency(tab)  # Yates for 2x2
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("chi_square_2x2", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]}, "alpha": 0.05})
    assert r["chi2"] == pytest.approx(chi2, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_chi_square_independence_r_matches_scipy():
    import scipy.stats as sps

    tab = np.array([[20, 10, 5], [8, 22, 12], [14, 6, 20]])
    chi2, p, _, _ = sps.chi2_contingency(tab, correction=False)
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("chi_square_independence", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]}, "alpha": 0.05})
    assert r["chi2"] == pytest.approx(chi2, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_mcnemar_r_matches_statsmodels():
    from statsmodels.stats.contingency_tables import mcnemar

    tab = np.array([[30, 12], [6, 28]])
    res = mcnemar(tab, exact=False, correction=True)
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("mcnemar_test", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]}, "alpha": 0.05})
    assert r["chi2"] == pytest.approx(res.statistic, rel=1e-9)
    assert r["p_value"] == pytest.approx(res.pvalue, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_fisher_r_matches_scipy():
    import scipy.stats as sps

    tab = np.array([[3, 7], [9, 2]])
    or_, p = sps.fisher_exact(tab)
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("fisher_exact_test", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]}, "alpha": 0.05, "tails": "two"})
    assert r["odds_ratio"] == pytest.approx(or_, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_cmh_r_matches_statsmodels():
    from statsmodels.stats.contingency_tables import StratifiedTable

    t1 = np.array([[10, 5], [20, 15]])
    t2 = np.array([[8, 12], [22, 18]])
    st = StratifiedTable(np.array([t1, t2]).transpose(1, 2, 0))
    res = st.test_null_odds()
    common = float(st.oddsratio_pooled)
    outcome, exposure, strata = [], [], []
    for si, t in enumerate((t1, t2)):
        for i in range(2):
            for j in range(2):
                outcome += [str(i)] * int(t[i, j])
                exposure += [str(j)] * int(t[i, j])
                strata += [f"s{si}"] * int(t[i, j])
    r = r_bridge.run_r("cmh_test", {
        "data": {"outcome": outcome, "exposure": exposure, "strata": strata},
        "roles": {"outcome": ["outcome"], "exposure": ["exposure"], "strata": ["strata"]},
        "alpha": 0.05})
    assert r["chi2"] == pytest.approx(res.statistic, rel=1e-6)
    assert r["common_or"] == pytest.approx(common, rel=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_one_prop_r_matches_scipy():
    import scipy.stats as sps

    vals = ["A"] * 18 + ["B"] * 12
    res = sps.binomtest(18, 30, 0.5)
    r = r_bridge.run_r("one_sample_proportion", {
        "data": {"dv": vals}, "roles": {"dv": ["dv"]},
        "p0": 0.5, "alpha": 0.05, "tails": "two"})
    assert r["k"] == 18 and r["n"] == 30
    assert r["p_value"] == pytest.approx(res.pvalue, rel=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_two_prop_r_matches_score_test():
    import scipy.stats as sps

    s1, n1, s2, n2 = 40, 100, 55, 110
    p1, p2 = s1 / n1, s2 / n2
    pp = (s1 + s2) / (n1 + n2)
    z = (p1 - p2) / np.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
    p = 2 * (1 - sps.norm.cdf(abs(z)))
    dv = ["A"] * s1 + ["B"] * (n1 - s1) + ["A"] * s2 + ["B"] * (n2 - s2)
    grp = ["g1"] * n1 + ["g2"] * n2
    r = r_bridge.run_r("two_sample_proportion", {
        "data": {"dv": dv, "group": grp},
        "roles": {"dv": ["dv"], "group": ["group"]}, "alpha": 0.05})
    assert r["z"] == pytest.approx(z, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_g_test_r_matches_formula():
    obs = np.array([18, 22, 20, 25, 15])
    vals = [f"c{i}" for i, k in enumerate(obs) for _ in range(int(k))]
    exp = obs.mean()
    G = 2 * np.sum(obs * np.log(obs / exp))
    r = r_bridge.run_r("g_test_gof", {
        "data": {"dv": vals}, "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert r["g"] == pytest.approx(G, rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_cochrans_q_r_matches_statsmodels():
    from statsmodels.stats.contingency_tables import cochrans_q

    rng = np.random.default_rng(22)
    M = (rng.random((40, 3)) < 0.5).astype(int)
    res = cochrans_q(M)
    names = ["v1", "v2", "v3"]
    r = r_bridge.run_r("cochrans_q", {
        "data": {n: [int(x) for x in M[:, i]] for i, n in enumerate(names)},
        "roles": {"variables": names}, "alpha": 0.05})
    assert r["q"] == pytest.approx(res.statistic, rel=1e-9)
    assert r["p_value"] == pytest.approx(res.pvalue, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_stuart_maxwell_r_matches_formula():
    import scipy.stats as sps

    tab = np.array([[20, 5, 3], [4, 18, 6], [2, 7, 15]])
    k = tab.shape[0]
    row = tab.sum(1); col = tab.sum(0); d = row - col
    V = np.zeros((k, k))
    for i in range(k):
        for j in range(k):
            V[i, j] = (row[i] + col[i] - 2 * tab[i, i]) if i == j else -(tab[i, j] + tab[j, i])
    chi2 = float(d[:-1] @ np.linalg.inv(V[:-1, :-1]) @ d[:-1])
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("stuart_maxwell", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]}, "alpha": 0.05})
    assert r["chi2"] == pytest.approx(chi2, rel=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_pearson_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(23)
    x = rng.normal(0, 1, 40); y = 0.6 * x + rng.normal(0, 1, 40)
    rr, p = sps.pearsonr(x, y)
    r = r_bridge.run_r("pearson_correlation", {
        "data": {"x_col": list(x), "y_col": list(y)},
        "roles": {"x_col": ["x_col"], "y_col": ["y_col"]}, "alpha": 0.05})
    assert r["r"] == pytest.approx(rr, rel=1e-9)
    assert r["p_value"] == pytest.approx(p, rel=1e-9, abs=1e-12)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_spearman_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(24)
    x = rng.normal(0, 1, 40); y = np.exp(x) + rng.normal(0, 1, 40)
    rho, p = sps.spearmanr(x, y)
    r = r_bridge.run_r("spearman_correlation", {
        "data": {"x_col": list(x), "y_col": list(y)},
        "roles": {"x_col": ["x_col"], "y_col": ["y_col"]}, "alpha": 0.05})
    assert r["rho"] == pytest.approx(rho, rel=1e-9)
    # R uses the AS 89 exact p; scipy uses the t-approximation — agree to ~1e-2.
    assert r["p_value"] == pytest.approx(p, abs=0.01)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_kendall_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(25)
    x = rng.normal(0, 1, 40); y = 0.5 * x + rng.normal(0, 1, 40)
    tau, p = sps.kendalltau(x, y)
    r = r_bridge.run_r("kendall_tau_b", {
        "data": {"x_col": list(x), "y_col": list(y)},
        "roles": {"x_col": ["x_col"], "y_col": ["y_col"]}, "alpha": 0.05})
    assert r["tau"] == pytest.approx(tau, rel=1e-9)
    # R uses an exact/AS 71 p; scipy uses the normal approximation — agree to ~1e-2.
    assert r["p_value"] == pytest.approx(p, abs=0.01)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_point_biserial_r_matches_scipy():
    import scipy.stats as sps

    rng = np.random.default_rng(26)
    g = rng.integers(0, 2, 60)
    y = g * 0.8 + rng.normal(0, 1, 60)
    # Mirror the implementation's convention: binary indicator in appearance order.
    grp = [str(int(v)) for v in g]
    levels = list(dict.fromkeys(grp))
    binary = [0 if x == levels[0] else 1 for x in grp]
    r_pb = sps.pearsonr(binary, y)[0]
    r = r_bridge.run_r("point_biserial", {
        "data": {"dv": list(y), "group": grp},
        "roles": {"dv": ["dv"], "group": ["group"]}, "alpha": 0.05})
    assert r["r_pb"] == pytest.approx(r_pb, rel=1e-9)


def _resid(v, Z):
    X = np.column_stack([np.ones(len(v)), Z])
    b = np.linalg.lstsq(X, v, rcond=None)[0]
    return v - X @ b


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_partial_r_matches_residual_formula():
    rng = np.random.default_rng(27)
    n = 50
    x = rng.normal(0, 1, n); z = rng.normal(0, 1, n)
    y = 0.5 * x + 0.7 * z + rng.normal(0, 1, n)
    Z = np.column_stack([z])
    expected = np.corrcoef(_resid(x, Z), _resid(y, Z))[0, 1]
    r = r_bridge.run_r("partial_correlation", {
        "data": {"x_col": list(x), "y_col": list(y), "z": list(z)},
        "roles": {"x_col": ["x_col"], "y_col": ["y_col"], "covariates": ["z"]},
        "alpha": 0.05})
    assert r["r"] == pytest.approx(expected, rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_semipartial_r_matches_residual_formula():
    rng = np.random.default_rng(28)
    n = 50
    x = rng.normal(0, 1, n); z = rng.normal(0, 1, n)
    y = 0.5 * x + 0.7 * z + rng.normal(0, 1, n)
    Z = np.column_stack([z])
    expected = np.corrcoef(_resid(x, Z), y)[0, 1]
    r = r_bridge.run_r("semipartial_correlation", {
        "data": {"x_col": list(x), "y_col": list(y), "z": list(z)},
        "roles": {"x_col": ["x_col"], "y_col": ["y_col"], "covariates": ["z"]},
        "alpha": 0.05})
    assert r["r_part"] == pytest.approx(expected, rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_distance_r_matches_python():
    from tests.corr_extra import _distance_corr

    rng = np.random.default_rng(29)
    x = rng.normal(0, 1, 30); y = np.sin(x) + rng.normal(0, 1, 30)
    expected = _distance_corr(x, y)
    r = r_bridge.run_r("distance_correlation", {
        "data": {"x_col": list(x), "y_col": list(y)},
        "roles": {"x_col": ["x_col"], "y_col": ["y_col"]},
        "permutations": 200, "alpha": 0.05})
    assert r["dcor"] == pytest.approx(expected, rel=1e-6)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_barnard_r_matches_scipy():
    import scipy.stats as sps

    tab = np.array([[3, 7], [9, 2]])
    res = sps.barnard_exact(tab, alternative="two-sided")
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("barnard_exact_test", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]},
        "alpha": 0.05, "tails": "two"})
    assert r["p_value"] == pytest.approx(res.pvalue, abs=0.02)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_boschloo_r_matches_scipy():
    import scipy.stats as sps

    tab = np.array([[3, 7], [9, 2]])
    res = sps.boschloo_exact(tab, alternative="two-sided")
    c1, c2 = _table_columns(tab)
    r = r_bridge.run_r("boschloo_exact_test", {
        "data": {"col1": c1, "col2": c2},
        "roles": {"col1": ["col1"], "col2": ["col2"]},
        "alpha": 0.05, "tails": "two"})
    assert r["p_value"] == pytest.approx(res.pvalue, abs=0.02)
