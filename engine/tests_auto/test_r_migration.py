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
                "wilcoxon_paired", "two_sample_ks"):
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
    r = r_bridge.run_r("mann_whitney", _payload_two(x, y, alpha=0.05, tails="two"))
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
        "roles": {"dv1": ["dv1"], "dv2": ["dv2"]}, "alpha": 0.05, "tails": "two"})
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
