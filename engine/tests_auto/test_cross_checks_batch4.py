"""Cross-checks, batch 4: scale and location–scale tests, blocked designs,
agreement coefficients, paired-table tests, control charts, survival and time
series, and the rest of the Tabulation page. Each result is compared with R
(survival, irrCAC, vegan, polycor, lmtest, PMCMRplus) or scipy/statsmodels/
scikit-learn, or with the textbook formula, so these analyses move from
"experimental" to "cross-checked" (engine/validation_tiers.py)."""

from __future__ import annotations

import itertools
import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from tests_auto.test_cross_checks_common import _metric, _num, _r, _run, _table, needs_r


@pytest.fixture(scope="module")
def d4():
    rng = np.random.default_rng(11)
    n = 120
    d = pd.DataFrame({
        "y": np.r_[rng.normal(10, 1, 60), rng.normal(10.3, 2, 60)],
        "g2": np.repeat(["c", "t"], 60), "g3": np.tile(["a", "b", "c"], 40),
        "x": rng.normal(0, 1, n), "time": rng.exponential(10, n), "event": rng.integers(0, 2, n),
        "out": rng.integers(0, 2, n), "k": rng.integers(0, 2, n), "strat": np.repeat(["s1", "s2", "s3"], 40),
        "r1": rng.integers(1, 4, n), "cat": rng.choice(["A", "B", "C", "D"], n, p=[0.4, 0.3, 0.2, 0.1]),
        "ang": rng.vonmises(0.5, 1.5, n) * 180 / np.pi % 360,
        "part": np.repeat(["P1", "P2", "P3", "P4"], 30),
    })
    d["r2"] = np.where(rng.random(n) < 0.6, d.r1, rng.integers(1, 4, n))
    d["r3"] = np.where(rng.random(n) < 0.6, d.r1, rng.integers(1, 4, n))
    d["w1"] = rng.normal(5, 1, n)
    d["w2"] = d.w1 + rng.normal(0.3, 1.2, n)
    d["p_old"] = 1 / (1 + np.exp(-(d.x * 0.8)))
    d["out2"] = (rng.random(n) < 1 / (1 + np.exp(-(d.x + d.w1 - 5)))).astype(int)
    d["p_new"] = 1 / (1 + np.exp(-(d.x + 0.7 * (d.w1 - 5))))
    d["ts"] = 10 + np.sin(np.arange(n) * 2 * np.pi / 12) * 3 + np.arange(n) * 0.03 + rng.normal(0, 0.8, n)
    d["ts2"] = np.r_[d.ts[2:], [10, 10]] + rng.normal(0, 0.3, n)
    d["t"] = np.arange(n)
    d["meas"] = rng.normal(50, 2, n) + np.where(np.arange(n) > 90, 2.5, 0)
    d["mx"] = d.part.map({"P1": 10, "P2": 20, "P3": 30, "P4": 40}) + rng.normal(0, 1, n)
    d["wt"] = rng.integers(1, 10, n)
    d["v1"] = rng.normal(0, 1, n)
    d["v2"] = 0.5 * d.v1 + rng.normal(0, 1, n)
    d["it1"] = rng.integers(1, 6, n)
    d["it2"] = np.clip(d.it1 + rng.integers(-1, 2, n), 1, 5)
    d["it3"] = np.clip(d.it1 + rng.integers(-2, 3, n), 1, 5)
    d["miss1"] = np.where(rng.random(n) < 0.1, np.nan, d.x)
    d["miss2"] = np.where(rng.random(n) < 0.2, np.nan, d.w1)
    return d


@pytest.fixture(scope="module")
def blocks():
    rng = np.random.default_rng(5)
    nb = 20
    eff = rng.normal(0, 2, nb)
    rows = [(b, f"T{t}", 10 + eff[b] + 0.6 * t + rng.normal(0, 1)) for b in range(nb) for t in range(3)]
    return pd.DataFrame(rows, columns=["blk", "trt", "val"])


def _two(d4):
    return d4.y[d4.g2 == "c"].to_numpy(), d4.y[d4.g2 == "t"].to_numpy()


# ── two-sample scale and location–scale tests ────────────────────────────────
def test_klotz_matches_the_normal_scores_formula(d4):
    res = _run("klotz_test", d4, dv="y", group="g2")
    x, y = _two(d4)
    z = np.r_[x, y]
    N, n1 = len(z), len(x)
    a = stats.norm.ppf(stats.rankdata(z) / (N + 1)) ** 2
    s = a[:n1].sum()
    e = n1 * a.mean()
    v = n1 * (N - n1) / (N * (N - 1)) * ((a - a.mean()) ** 2).sum()
    assert _metric(res, "Test statistic", "Rank-sum") == pytest.approx(s, rel=1e-10)
    assert _metric(res, "Test statistic", "Expected") == pytest.approx(e, rel=1e-10)
    assert _metric(res, "Test statistic", "Variance") == pytest.approx(v, rel=1e-10)
    assert _metric(res, "Test statistic", "p") == pytest.approx(2 * stats.norm.sf(abs(s - e) / math.sqrt(v)), rel=1e-4)


def test_lepage_matches_wilcoxon_and_ansari_bradley_scores(d4):
    res = _run("lepage_test", d4, dv="y", group="g2")
    x, y = _two(d4)
    z = np.r_[x, y]
    N, n1, n2 = len(z), len(x), len(y)
    r = stats.rankdata(z)
    zw = (r[:n1].sum() - n1 * (N + 1) / 2) / math.sqrt(n1 * n2 * (N + 1) / 12)
    ab = np.minimum(r, N + 1 - r)
    zab = (ab[:n1].sum() - n1 * (N + 2) / 4) / math.sqrt(n1 * n2 * (N + 2) * (N - 2) / (48 * (N - 1)))
    assert _metric(res, "Lepage test", "Lepage L") == pytest.approx(zw ** 2 + zab ** 2, rel=1e-8)
    assert _metric(res, "Lepage test", "p") == pytest.approx(stats.chi2.sf(zw ** 2 + zab ** 2, 2), rel=1e-6)


def test_cucconi_statistic_matches_marozzis_formula(d4):
    res = _run("cucconi_test", d4, dv="y", group="g2")
    x, y = _two(d4)
    z = np.r_[x, y]
    N, n1, n2 = len(z), len(x), len(y)
    r = stats.rankdata(z)[:n1]
    den = math.sqrt(n1 * n2 * (N + 1) * (2 * N + 1) * (8 * N + 11) / 5)
    u = (6 * (r ** 2).sum() - n1 * (N + 1) * (2 * N + 1)) / den
    v = (6 * ((N + 1 - r) ** 2).sum() - n1 * (N + 1) * (2 * N + 1)) / den
    rho = 2 * (N * N - 4) / ((2 * N + 1) * (8 * N + 11)) - 1
    c = (u * u + v * v - 2 * rho * u * v) / (2 * (1 - rho * rho))
    assert _metric(res, "Cucconi", "Cucconi statistic") == pytest.approx(c, rel=1e-8)


@needs_r
def test_conover_squared_ranks_matches_the_formula(d4):
    res = _run("r_conover_squared_ranks", d4, x="w1", y="w2")
    x, y = d4.w1.to_numpy(), d4.w2.to_numpy()
    a = np.r_[np.abs(x - x.mean()), np.abs(y - y.mean())]
    N, n1, n2 = len(a), len(x), len(y)
    s = stats.rankdata(a) ** 2
    t = s[:n1].sum()
    v = n1 * n2 / (N * (N - 1)) * ((s - s.mean()) ** 2).sum()
    z = (t - n1 * s.mean()) / math.sqrt(v)
    assert abs(_metric(res, "Non-parametric test", "Z statistic")) == pytest.approx(abs(z), rel=1e-6)


@needs_r
def test_fligner_policello_matches_the_placement_formula(d4):
    res = _run("r_fligner_policello", d4, x="w1", y="w2")
    x, y = d4.w1.to_numpy(), d4.w2.to_numpy()
    px_ = np.array([(y < v).sum() + 0.5 * (y == v).sum() for v in x])
    qy = np.array([(x < v).sum() + 0.5 * (x == v).sum() for v in y])
    vp, vq = ((px_ - px_.mean()) ** 2).sum(), ((qy - qy.mean()) ** 2).sum()
    z = (px_.sum() - qy.sum()) / (2 * math.sqrt(vp + vq + px_.mean() * qy.mean()))
    assert _metric(res, "Non-parametric test", "Mean placement (sample 1)") == pytest.approx(px_.mean(), rel=1e-9)
    assert abs(_metric(res, "Non-parametric test", "Z statistic")) == pytest.approx(abs(z), rel=1e-8)
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(2 * stats.norm.sf(abs(z)), rel=1e-6)


@needs_r
def test_pitman_morgan_matches_the_formula(d4):
    res = _run("r_pitman_morgan", d4, x="w1", y="w2")
    x, y = d4.w1.to_numpy(), d4.w2.to_numpy()
    n = len(x)
    r = np.corrcoef(x, y)[0, 1]
    # Equivalent form: correlation of x + y with x − y.
    rr = np.corrcoef(x + y, x - y)[0, 1]
    t = rr * math.sqrt((n - 2) / (1 - rr * rr))
    assert _metric(res, "Non-parametric test", "Correlation r") == pytest.approx(r, rel=1e-9)
    assert _metric(res, "Non-parametric test", "t statistic") == pytest.approx(t, rel=1e-8)
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(2 * stats.t.sf(abs(t), n - 2), rel=1e-6)


# ── blocked designs ──────────────────────────────────────────────────────────
@needs_r
def test_quade_matches_the_formula(blocks):
    res = _run("r_quade", blocks, dv="val", group="trt", block="blk")
    m = blocks.pivot(index="blk", columns="trt", values="val").to_numpy()
    b, k = m.shape
    rng_ = m.max(1) - m.min(1)
    q = stats.rankdata(rng_)
    s = q[:, None] * (np.apply_along_axis(stats.rankdata, 1, m) - (k + 1) / 2)
    a = (s ** 2).sum()
    bb = (s.sum(0) ** 2).sum() / b
    f = (b - 1) * bb / (a - bb)
    p = stats.f.sf(f, k - 1, (b - 1) * (k - 1))
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(p, rel=1e-6)


@needs_r
@pytest.mark.parametrize("test_id", ["r_durbin", "r_skillings_mack"])
def test_complete_block_rank_tests_reduce_to_friedman(blocks, test_id):
    res = _run(test_id, blocks, dv="val", group="trt", block="blk")
    m = blocks.pivot(index="blk", columns="trt", values="val")
    ref = stats.friedmanchisquare(*[m[c] for c in m.columns])
    assert _metric(res, "Non-parametric test", "χ² statistic") == pytest.approx(ref.statistic, rel=1e-8)
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(ref.pvalue, rel=1e-6)


# ── distribution comparisons ─────────────────────────────────────────────────
@needs_r
def test_cramer_von_mises_two_sample_matches_scipy(d4):
    res = _run("r_cvm_two_sample", d4, x="w1", y="w2")
    ref = stats.cramervonmises_2samp(d4.w1.to_numpy(), d4.w2.to_numpy())
    n, m = len(d4), len(d4)
    # scipy's T; the app reports the unnormalised sum U/(n m)… compare through T.
    x, y = np.sort(d4.w1.to_numpy()), np.sort(d4.w2.to_numpy())
    z = np.r_[x, y]
    fx = np.searchsorted(x, z, side="right") / n
    fy = np.searchsorted(y, z, side="right") / m
    dist = ((fx - fy) ** 2).sum()  # twosamples' statistic: Σ over the pooled sample
    got = _metric(res, "Non-parametric test", "CvM statistic")
    assert got == pytest.approx(dist, rel=1e-10)
    assert got * n * m / (n + m) ** 2 == pytest.approx(ref.statistic, rel=1e-6)  # Anderson's T


# ── agreement ────────────────────────────────────────────────────────────────
def test_sem_and_mdc_follow_from_the_icc(d4):
    res = _run("sem_mdc", d4, variables=["w1", "w2"])
    m = d4[["w1", "w2"]].to_numpy()
    n, k = m.shape
    msr = k * ((m.mean(1) - m.mean()) ** 2).sum() / (n - 1)
    msw = ((m - m.mean(1, keepdims=True)) ** 2).sum() / (n * (k - 1))
    icc = (msr - msw) / (msr + (k - 1) * msw)
    sd = math.sqrt((m[:, 0].var(ddof=1) + m[:, 1].var(ddof=1)) / 2)
    sem = sd * math.sqrt(1 - icc)
    t = "Measurement Error"
    assert _metric(res, t, "ICC") == pytest.approx(icc, rel=1e-8)
    assert _metric(res, t, "Pooled SD") == pytest.approx(sd, rel=1e-8)
    assert _metric(res, t, "SEM (absolute)") == pytest.approx(sem, rel=1e-8)
    assert _metric(res, t, "MDC (absolute)") == pytest.approx(stats.norm.ppf(0.975) * math.sqrt(2) * sem, rel=1e-4)


def test_intra_rater_reliability_matches_scipy(d4):
    res = _run("intra_rater_reliability", d4, col1="w1", col2="w2")
    t = "Test-Retest"
    assert _metric(res, t, "Pearson r") == pytest.approx(stats.pearsonr(d4.w1, d4.w2)[0], rel=1e-10)
    assert _metric(res, t, "Paired t-test p") == pytest.approx(stats.ttest_rel(d4.w1, d4.w2).pvalue, rel=1e-8)
    dd = d4.w1 - d4.w2
    assert _metric(res, t, "Upper LoA") == pytest.approx(dd.mean() + 1.96 * dd.std(ddof=1), rel=1e-6)


@needs_r
def test_brennan_prediger_and_gwet_ac2_match_irrcac(d4, tmp_path):
    ref = _r(tmp_path, d4[["r1", "r2", "r3"]], """
m <- as.matrix(d)
bp <- irrCAC::bp.coeff.raw(m)$est
ac2 <- irrCAC::gwet.ac1.raw(m, weights = "quadratic")$est
out <- list(bp = bp$coeff.val, bp_se = bp$coeff.se, ac2 = ac2$coeff.val, ac2_pe = ac2$pe)
""")
    bp = _run("r_brennan_prediger", d4, raters=["r1", "r2", "r3"])
    assert _metric(bp, "Brennan–Prediger coefficient", "Brennan–Prediger") == pytest.approx(ref["bp"], abs=1e-5)
    assert _metric(bp, "Brennan–Prediger coefficient", "Expected") == pytest.approx(1 / 3, rel=1e-12)
    se = ref["bp_se"]
    assert _metric(bp, "Brennan–Prediger coefficient", "p (two-sided") == pytest.approx(
        2 * stats.t.sf(ref["bp"] / se, len(d4) - 1), rel=1e-3)
    ac2 = _run("r_gwet_ac2", d4, raters=["r1", "r2", "r3"], n_boot=200)
    assert _metric(ac2, "Gwet's AC2", "Gwet's AC2") == pytest.approx(ref["ac2"], abs=1e-5)
    assert _metric(ac2, "Gwet's AC2", "Chance agreement") == pytest.approx(ref["ac2_pe"], abs=1e-6)


@needs_r
def test_bangdiwala_b_matches_the_formula(d4):
    res = _run("r_bangdiwala_b", d4, raters=["r1", "r2"])
    tab = pd.crosstab(d4.r1, d4.r2).to_numpy()
    b = (np.diag(tab) ** 2).sum() / (tab.sum(1) * tab.sum(0)).sum()
    assert _metric(res, "Bangdiwala's B", "Bangdiwala's B") == pytest.approx(b, rel=1e-9)


def test_weighted_kappa_matches_sklearn(d4):
    from sklearn.metrics import cohen_kappa_score

    for w in ("linear", "quadratic"):
        res = _run("mod_weighted_kappa", d4, rater1="r1", rater2="r2", weights=w)
        assert _metric(res, "Weighted Kappa", "κw") == pytest.approx(cohen_kappa_score(d4.r1, d4.r2, weights=w),
                                                                     rel=1e-10)


def test_tabulation_agreement_kappa_matches_sklearn(d4):
    from sklearn.metrics import cohen_kappa_score

    res = _run("tab_agreement", d4, rater1="r1", rater2="r2")
    assert _metric(res, "Agreement Statistics", "Cohen's Kappa") == pytest.approx(cohen_kappa_score(d4.r1, d4.r2),
                                                                                  rel=1e-10)
    assert _metric(res, "Agreement Statistics", "Observed Agreement") == pytest.approx((d4.r1 == d4.r2).mean())


@needs_r
def test_average_measures_icc_match_the_anova_formulas(d4):
    res = _run("r_icc_average", d4, raters=["w1", "w2"])
    m = d4[["w1", "w2"]].to_numpy()
    n, k = m.shape
    gm = m.mean()
    msr = k * ((m.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((m.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((m - m.mean(1, keepdims=True) - m.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    msw = ((m - m.mean(1, keepdims=True)) ** 2).sum() / (n * (k - 1))
    rows = {r[0][:8]: _num(r[1]) for r in _table(res, "Average-measures ICC")["data"]}
    assert rows["ICC(1,k)"] == pytest.approx((msr - msw) / msr, rel=1e-8)
    assert rows["ICC(2,k)"] == pytest.approx((msr - mse) / (msr + (msc - mse) / n), rel=1e-8)
    assert rows["ICC(3,k)"] == pytest.approx((msr - mse) / msr, rel=1e-8)


@needs_r
def test_item_analysis_matches_alpha_and_corrected_item_total(d4):
    res = _run("r_item_analysis", d4, variables=["it1", "it2", "it3"])
    m = d4[["it1", "it2", "it3"]].to_numpy(float)

    def alpha(a):
        k = a.shape[1]
        return k / (k - 1) * (1 - a.var(0, ddof=1).sum() / a.sum(1).var(ddof=1))

    rows = _table(res, "Item statistics")["data"]
    for j, r in enumerate(rows):
        rest = np.delete(m, j, axis=1)
        assert _num(r[3]) == pytest.approx(np.corrcoef(m[:, j], rest.sum(1))[0, 1], abs=6e-4)
        assert _num(r[4]) == pytest.approx(alpha(rest), abs=6e-4)


# ── contingency tables ───────────────────────────────────────────────────────
@needs_r
def test_yule_y_matches_the_formula(d4):
    res = _run("r_yule_y", d4, row="out", col="k")
    (a, b), (c, d) = pd.crosstab(d4.out, d4.k).to_numpy()
    y = (math.sqrt(a * d) - math.sqrt(b * c)) / (math.sqrt(a * d) + math.sqrt(b * c))
    assert abs(_metric(res, "Yule's Y", "Estimate")) == pytest.approx(abs(y), rel=1e-9)


def _fisher_rxc(tab):
    """Freeman–Halton p by enumerating every table with the observed margins."""
    tab = np.asarray(tab)
    rs, cs = tab.sum(1), tab.sum(0)
    n = tab.sum()
    lf = [math.lgamma(i + 1) for i in range(n + 1)]
    const = sum(lf[v] for v in rs) + sum(lf[v] for v in cs) - lf[n]

    def lp(t):
        return const - sum(lf[v] for v in t.ravel())

    obs = lp(tab)
    tot = 0.0
    r, c = tab.shape
    for free in itertools.product(*[range(min(rs[i], cs[j]) + 1) for i in range(r - 1) for j in range(c - 1)]):
        t = np.zeros((r, c), int)
        t[:r - 1, :c - 1] = np.array(free).reshape(r - 1, c - 1)
        t[:r - 1, c - 1] = rs[:r - 1] - t[:r - 1, :c - 1].sum(1)
        t[r - 1, :] = cs - t[:r - 1, :].sum(0)
        if (t < 0).any():
            continue
        v = lp(t)
        if v <= obs + 1e-7:
            tot += math.exp(v)
    return tot


@needs_r
def test_exact_rxc_matches_full_enumeration():
    rows, cols = [], []
    for (i, j), cnt in {(0, 0): 5, (0, 1): 1, (0, 2): 2, (1, 0): 1, (1, 1): 6, (1, 2): 3}.items():
        rows += [f"r{i}"] * cnt
        cols += [f"c{j}"] * cnt
    d = pd.DataFrame({"r": rows, "c": cols})
    res = _run("r_exact_rxc", d, row="r", col="c")
    p = _fisher_rxc(pd.crosstab(d.r, d.c).to_numpy())
    assert _metric(res, "Exact test for the contingency table", "p-value") == pytest.approx(p, rel=1e-6)


def _zelen(tables):
    tables = [np.asarray(t) for t in tables]
    n1 = [t[0].sum() for t in tables]
    m1 = [t[:, 0].sum() for t in tables]
    nn = [t.sum() for t in tables]
    tot = sum(t[0, 0] for t in tables)

    def lp(a):
        return sum(math.log(math.comb(n1[i], a[i])) + math.log(math.comb(nn[i] - n1[i], m1[i] - a[i]))
                   for i in range(len(a)))

    rngs = [range(max(0, n1[i] + m1[i] - nn[i]), min(n1[i], m1[i]) + 1) for i in range(len(tables))]
    probs = [lp(a) for a in itertools.product(*rngs) if sum(a) == tot]
    obs = lp([t[0, 0] for t in tables])
    mx = max(probs)
    w = np.exp(np.array(probs) - mx)
    return float(w[np.array(probs) <= obs + 1e-7].sum() / w.sum())


@needs_r
def test_zelen_exact_test_matches_enumeration():
    tables = [[[3, 15], [9, 13]], [[11, 11], [12, 6]], [[11, 6], [9, 14]]]
    rows = []
    for s, t in enumerate(tables):
        for i in range(2):
            for j in range(2):
                rows += [(1 - i, 1 - j, f"s{s}")] * t[i][j]
    d = pd.DataFrame(rows, columns=["e", "o", "s"])
    res = _run("r_zelen_test", d, row="e", col="o", strata="s")
    tabs = [pd.crosstab(g.e, g.o).to_numpy() for _, g in d.groupby("s")]
    assert _metric(res, "Zelen", "p-value") == pytest.approx(_zelen(tabs), rel=1e-6)
    assert _metric(res, "Zelen", "p-value") < 0.1  # heterogeneous odds ratios


@needs_r
def test_bhapkar_and_lehmacher_match_the_formulas(d4):
    tab = pd.crosstab(d4.r1, d4.r2).to_numpy().astype(float)
    n = tab.sum()
    k = tab.shape[0]
    dvec = (tab.sum(1) - tab.sum(0))[:-1] / n
    p = tab / n
    s = np.zeros((k - 1, k - 1))
    for i in range(k - 1):
        for j in range(k - 1):
            pi_, pj_ = p[i].sum() + p[:, i].sum(), p[j].sum() + p[:, j].sum()
            if i == j:
                s[i, j] = pi_ - 2 * p[i, i] - dvec[i] ** 2
            else:
                s[i, j] = -(p[i, j] + p[j, i]) - dvec[i] * dvec[j]
    w = n * dvec @ np.linalg.solve(s, dvec)
    res = _run("r_bhapkar", d4, row="r1", col="r2")
    assert _metric(res, "Bhapkar", "χ²") == pytest.approx(w, rel=1e-8)
    assert _metric(res, "Bhapkar", "p-value") == pytest.approx(stats.chi2.sf(w, k - 1), rel=1e-6)
    res = _run("r_lehmacher", d4, row="r1", col="r2")
    for i, r in enumerate(_table(res, "Lehmacher")["data"]):
        den = tab[i].sum() + tab[:, i].sum() - 2 * tab[i, i]
        chi = (tab[i].sum() - tab[:, i].sum()) ** 2 / den if den else 0.0
        assert _num(r[1]) == pytest.approx(chi, abs=1e-9)


# ── prediction and diagnostic measures ───────────────────────────────────────
def test_nri_and_idi_match_the_formulas(d4):
    res = _run("nri_idi", d4, outcome="out2", pred_old="p_old", pred_new="p_new")
    y = d4.out2.to_numpy()
    dlt = d4.p_new.to_numpy() - d4.p_old.to_numpy()
    ev, ne = y == 1, y == 0
    nri_e = (dlt[ev] > 0).mean() - (dlt[ev] < 0).mean()
    nri_n = (dlt[ne] < 0).mean() - (dlt[ne] > 0).mean()
    idi = (d4.p_new[ev].mean() - d4.p_new[ne].mean()) - (d4.p_old[ev].mean() - d4.p_old[ne].mean())
    t = "Reclassification"
    assert _metric(res, t, "NRI — events") == pytest.approx(nri_e, rel=1e-12)
    assert _metric(res, t, "NRI — non-events") == pytest.approx(nri_n, rel=1e-12)
    assert _metric(res, t, "NRI (overall)") == pytest.approx(nri_e + nri_n, rel=1e-12)
    assert _metric(res, t, "IDI") == pytest.approx(idi, rel=1e-10)


def test_fagan_nomogram_is_bayes_in_odds_form():
    res = _run("fagan", pd.DataFrame({"z": [0]}), pretest=0.3, lr_positive=4.0, lr_negative=0.25)
    rows = _table(res, "Fagan")["data"]
    got = [_num(r[1]) for r in rows if str(r[0]).startswith("Post-test probability")]
    o = 0.3 / 0.7
    assert got == pytest.approx([o * 4 / (1 + o * 4), o * 0.25 / (1 + o * 0.25)], rel=1e-12)


@needs_r
def test_polyserial_matches_polycor(d4, tmp_path):
    res = _run("r_polyserial", d4, x="x", y="r1")
    ref = _r(tmp_path, d4[["x", "r1"]], "out <- list(rho = polycor::polyserial(d$x, d$r1, ML = TRUE))")
    assert _metric(res, "Latent correlation", "ρ") == pytest.approx(ref["rho"], abs=6e-5)


# ── permutation tests ────────────────────────────────────────────────────────
def test_permutation_test_matches_scipy(d4):
    res = _run("permutation_test", d4, dv="y", group="g2", n_perm=5000)
    x, y = _two(d4)
    assert _metric(res, "Permutation Test Results", "Observed value") == pytest.approx(x.mean() - y.mean(), rel=1e-12)
    ref = stats.permutation_test((x, y), lambda a, b: a.mean() - b.mean(), n_resamples=20000,
                                 rng=np.random.default_rng(0))
    assert _metric(res, "Permutation Test Results", "p-value (two-sided)") == pytest.approx(ref.pvalue, abs=0.012)


@needs_r
def test_permutation_manova_pseudo_f_matches_vegan(d4, tmp_path):
    res = _run("permutation_manova", d4, variables=["w1", "w2"], group="g3")
    ref = _r(tmp_path, d4[["w1", "w2", "g3"]], """
set.seed(1)
a <- vegan::adonis2(dist(d[, c("w1", "w2")]) ~ g3, data = d, permutations = 999)
out <- list(f = a$F[1], r2 = a$R2[1], p = a[["Pr(>F)"]][1])
""")
    assert _metric(res, "Permutation MANOVA", "Pseudo-F") == pytest.approx(ref["f"], rel=1e-8)
    assert _metric(res, "Permutation MANOVA", "R²") == pytest.approx(ref["r2"], rel=1e-8)
    assert _metric(res, "Permutation MANOVA", "p-value") == pytest.approx(ref["p"], abs=0.05)


# ── control charts ───────────────────────────────────────────────────────────
def test_ewma_chart_matches_the_recursion(d4):
    res = _run("quality_ewma", d4, measure="meas")
    x = d4.meas.to_numpy()
    mu = x.mean()
    z = mu
    for v in x:
        z = 0.2 * v + 0.8 * z
    assert _metric(res, "EWMA chart", "μ₀") == pytest.approx(mu, rel=1e-12)
    assert _metric(res, "EWMA chart", "Final EWMA") == pytest.approx(z, rel=1e-12)
    sigma = np.abs(np.diff(x)).mean() / 1.128
    assert _metric(res, "EWMA chart", "σ₀") == pytest.approx(sigma, rel=1e-4)


def test_hotelling_t2_chart_uses_the_phase_one_beta_limit(d4):
    res = _run("quality_hotelling_t2_chart", d4, variables=["v1", "v2"])
    x = d4[["v1", "v2"]].to_numpy()
    m, p = x.shape
    dd = x - x.mean(0)
    t2 = np.einsum("ij,jk,ik->i", dd, np.linalg.inv(np.cov(x.T)), dd)
    ucl = (m - 1) ** 2 / m * stats.beta.ppf(0.95, p / 2, (m - p - 1) / 2)
    assert _metric(res, "Hotelling T² chart", "UCL, baseline") == pytest.approx(ucl, rel=1e-10)
    assert _metric(res, "Hotelling T² chart", "Out of control") == pytest.approx(float((t2 > ucl).sum()))


def test_short_run_chart_targets_and_sigmas(d4):
    res = _run("quality_short_run", d4, measure="mx", part="part")
    for r in _table(res, "Part targets")["data"]:
        v = d4.mx[d4.part == r[0]].to_numpy()
        assert _num(r[2]) == pytest.approx(v.mean(), rel=1e-12)
        assert _num(r[3]) == pytest.approx(np.abs(np.diff(v)).mean() / 1.128, rel=1e-3)


def test_zone_chart_bands_match_the_individuals_sigma(d4):
    res = _run("quality_zone_chart", d4, measure="meas")
    x = d4.meas.to_numpy()
    sigma = np.abs(np.diff(x)).mean() / 1.128
    band = next(r for r in _table(res, "Zone chart")["data"] if r[0].startswith("2σ"))[1]
    lo, hi = [float(v) for v in band.split(" to ")]
    assert lo == pytest.approx(x.mean() + 2 * sigma, abs=2e-3)
    assert hi == pytest.approx(x.mean() + 3 * sigma, abs=2e-3)


def test_pareto_table_matches_the_weighted_counts(d4):
    res = _run("quality_pareto", d4, category="cat", weight="wt")
    w = d4.groupby("cat").wt.sum().sort_values(ascending=False)
    rows = _table(res, "Pareto table")["data"]
    assert [r[0] for r in rows] == list(w.index)
    assert [_num(r[1]) for r in rows] == pytest.approx(list(w.to_numpy(float)))
    assert [_num(r[2]) for r in rows] == pytest.approx(list(100 * w.cumsum() / w.sum()), rel=1e-12)


# ── survival ─────────────────────────────────────────────────────────────────
@needs_r
def test_weighted_logrank_matches_r_survdiff(d4, tmp_path):
    ref = _r(tmp_path, d4[["time", "event", "g2"]], """
library(survival)
out <- list(lr = survdiff(Surv(time, event) ~ g2, data = d, rho = 0)$chisq,
            fh = survdiff(Surv(time, event) ~ g2, data = d, rho = 1)$chisq)
""")
    res = _run("weighted_logrank", d4, time_col="time", event_col="event", group="g2")
    assert _metric(res, "Weighted log-rank", "χ²") == pytest.approx(ref["lr"], abs=6e-5)
    z = _metric(res, "Weighted log-rank", "Z = U")
    assert z * z == pytest.approx(ref["lr"], rel=1e-3)
    res = _run("weighted_logrank", d4, time_col="time", event_col="event", group="g2", weights="fleming", rho=1, gamma=0)
    assert _metric(res, "Weighted log-rank", "χ²") == pytest.approx(ref["fh"], abs=6e-5)


def test_actuarial_life_table_matches_the_formulas(d4):
    res = _run("actuarial_life_table", d4, time_col="time", event_col="event")
    rows = _table(res, "Actuarial life table")["data"]
    s = 1.0
    for r in rows:
        n, dth, w = _num(r[1]), _num(r[2]), _num(r[3])
        q = dth / (n - w / 2)
        s *= 1 - q
        assert _num(r[4]) == pytest.approx(q, abs=6e-5)
        assert _num(r[6]) == pytest.approx(s, abs=6e-5)


@needs_r
@pytest.mark.parametrize("model,dist", [("weibull", "weibull"), ("log-normal", "lognormal"),
                                        ("exponential", "exponential"), ("log-logistic", "loglogistic")])
def test_parametric_survival_matches_r_survreg(d4, tmp_path, model, dist):
    res = _run("parametric_survival", d4, time_col="time", event_col="event", model_type=model)
    ref = _r(tmp_path, d4[["time", "event"]], f"""
library(survival)
f <- survreg(Surv(time, event) ~ 1, data = d, dist = "{dist}")
out <- list(ll = f$loglik[1], med = unname(predict(f, newdata = data.frame(x = 1), type = "quantile", p = 0.5)))
""")
    assert _metric(res, "Parametric Survival", "Log-likelihood") == pytest.approx(ref["ll"], rel=1e-6)
    assert _metric(res, "Parametric Survival", "Median survival") == pytest.approx(ref["med"], rel=1e-4)


# ── time series ──────────────────────────────────────────────────────────────
@needs_r
def test_arima_matches_r_arima_ml(d4, tmp_path):
    res = _run("arima_forecast", d4, value="ts", time_col="t")
    ref = _r(tmp_path, d4[["ts"]], """
f <- arima(d$ts, order = c(1, 1, 1), method = "ML")
out <- list(coef = unname(coef(f)), s2 = f$sigma2, ll = f$loglik)
""")
    rows = {r[0]: _num(r[1]) for r in _table(res, "ARIMA(1, 1, 1) coefficients")["data"]}
    assert rows["ar.L1"] == pytest.approx(ref["coef"][0], abs=2e-3)
    assert rows["ma.L1"] == pytest.approx(ref["coef"][1], abs=2e-3)
    assert rows["sigma2"] == pytest.approx(ref["s2"], rel=2e-3)


@needs_r
def test_cross_correlation_and_granger_match_r(d4, tmp_path):
    res = _run("cross_correlation", d4, x="ts", y="ts2", time_col="t")
    ref = _r(tmp_path, d4[["ts", "ts2"]], """
cc <- ccf(d$ts, d$ts2, lag.max = 10, plot = FALSE)
g1 <- lmtest::grangertest(ts2 ~ ts, order = 2, data = d)
g2 <- lmtest::grangertest(ts ~ ts2, order = 2, data = d)
out <- list(lag = as.vector(cc$lag), r = as.vector(cc$acf), f1 = g1$F[2], f2 = g2$F[2])
""")
    got = {int(_num(r[0])): _num(r[1]) for r in _table(res, "Cross-correlation by lag")["data"]}
    # R's ccf(x, y) at lag k is cor(x[t+k], y[t]); the app's lag k is cor(x[t], y[t+k]).
    for lag, r in zip(ref["lag"], ref["r"]):
        assert got[-int(round(lag))] == pytest.approx(r, abs=1e-10)
    gr = {r[0]: _num(r[1]) for r in _table(res, "Granger causality")["data"]}
    assert gr["ts → ts2"] == pytest.approx(ref["f1"], rel=1e-8)
    assert gr["ts2 → ts"] == pytest.approx(ref["f2"], rel=1e-8)


@needs_r
def test_seasonal_mann_kendall_matches_the_formula(d4):
    res = _run("r_seasonal_mann_kendall", d4, x="ts", frequency=12)
    y = d4.ts.to_numpy()
    s = var = 0.0
    for season in range(12):
        v = y[season::12]
        n = len(v)
        s += sum(np.sign(v[j] - v[i]) for i in range(n) for j in range(i + 1, n))
        var += n * (n - 1) * (2 * n + 5) / 18
    z = (s - np.sign(s)) / math.sqrt(var)
    t = "Seasonal Mann-Kendall"
    assert _metric(res, t, "Seasonal S") == pytest.approx(s)
    assert _metric(res, t, "Var(S)") == pytest.approx(var)
    assert _metric(res, t, "Z") == pytest.approx(z, rel=1e-8)


@needs_r
def test_buishand_and_snht_statistics_match_the_formulas(d4):
    x = d4.meas.to_numpy()
    n = len(x)
    s = np.cumsum(x - x.mean())
    sd = x.std(ddof=1)
    rr = (s.max() - s.min()) / sd / math.sqrt(n)
    res = _run("r_buishand", d4, x="meas", n_boot=200)
    assert _metric(res, "Buishand", "R/√n") == pytest.approx(rr, rel=1e-8)
    z = (x - x.mean()) / x.std(ddof=1)
    t = [k * z[:k].mean() ** 2 + (n - k) * z[k:].mean() ** 2 for k in range(1, n)]
    res = _run("r_snht", d4, x="meas", n_boot=200)
    assert _metric(res, "Standard Normal Homogeneity", "T (max SNHT)") == pytest.approx(max(t), rel=1e-8)
    assert int(_metric(res, "Standard Normal Homogeneity", "Probable change point")) == int(np.argmax(t)) + 1


@needs_r
def test_watson_u2_matches_the_formula(d4):
    res = _run("r_watson_u2", d4, x="ang")
    u = np.sort(np.deg2rad(d4.ang.to_numpy()) % (2 * np.pi)) / (2 * np.pi)
    n = len(u)
    i = np.arange(1, n + 1)
    u2 = ((u - (2 * i - 1) / (2 * n)) ** 2).sum() - n * (u.mean() - 0.5) ** 2 + 1 / (12 * n)
    # circular reports Stephens' modified statistic (U² − 0.1/n + 0.1/n²)(1 + 0.8/n).
    mod = (u2 - 0.1 / n + 0.1 / n ** 2) * (1 + 0.8 / n)
    assert _metric(res, "Watson's U²", "Watson's U²") == pytest.approx(mod, rel=1e-8)


# ── Tabulation page ──────────────────────────────────────────────────────────
def test_tabulation_relative_and_cumulative_frequencies(d4):
    vc = d4.cat.value_counts().sort_index()
    res = _run("tab_relative_frequency", d4, variables=["cat"])
    rows = _table(res, "Relative Frequency")["data"]
    assert [r[0] for r in rows[:4]] == list(vc.index)
    assert [_num(r[2]) for r in rows[:4]] == pytest.approx(list(vc / vc.sum()), abs=5e-5)
    res = _run("tab_cumulative_frequency", d4, variables=["cat"])
    rows = _table(res, "Cumulative Frequency")["data"]
    assert [_num(r[2]) for r in rows] == pytest.approx(list(vc.cumsum().astype(float)))
    # Numeric variables are still binned into class intervals.
    res = _run("tab_relative_frequency", d4, variables=["y"], nbins=8)
    counts, _ = np.histogram(d4.y, bins=8)
    assert [_num(r[1]) for r in _table(res, "Relative Frequency")["data"][:8]] == pytest.approx(list(counts))


def test_tabulation_pivot_matches_pandas(d4):
    res = _run("tab_pivot", d4, row="g3", column="g2", values="y")
    ref = d4.groupby(["g3", "g2"]).y.mean().unstack()
    for r in _table(res, "Pivot Table")["data"]:
        if r[0] in ref.index:
            assert [_num(v) for v in r[1:3]] == pytest.approx(list(ref.loc[r[0]]), rel=1e-12)


def test_tabulation_distribution_summary_shape_statistics(d4):
    res = _run("tab_distribution_summary", d4, variables=["y"])
    y = d4.y.to_numpy()
    n = len(y)
    ses = math.sqrt(6 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3)))
    sek = 2 * ses * math.sqrt((n * n - 1) / ((n - 3) * (n + 5)))
    t = "Shape Statistics"
    assert _metric(res, t, "Skewness") == pytest.approx(stats.skew(y, bias=False), abs=6e-5)
    assert _metric(res, t, "Kurtosis") == pytest.approx(stats.kurtosis(y, bias=False), abs=6e-5)
    assert _metric(res, t, "SE Skewness") == pytest.approx(ses, abs=6e-5)
    assert _metric(res, t, "SE Kurtosis") == pytest.approx(sek, abs=6e-5)


def test_tabulation_outliers_follow_the_iqr_rule(d4):
    res = _run("tab_outliers", d4, variables=["y"])
    q1, q3 = np.percentile(d4.y, [25, 75])
    iqr = q3 - q1
    out = d4.y[(d4.y < q1 - 1.5 * iqr) | (d4.y > q3 + 1.5 * iqr)]
    assert _metric(res, "Outlier Summary", "Outliers Found") == pytest.approx(float(len(out)))
    assert _metric(res, "Outlier Summary", "Q1") == pytest.approx(q1, rel=1e-12)
    got = sorted(_num(r[1]) for r in _table(res, "Outlier Values")["data"])
    assert got == pytest.approx(sorted(out), abs=6e-5)


@needs_r
def test_tabulation_tukey_matches_r(d4, tmp_path):
    res = _run("tab_posthoc", d4, dependent="y", factor="g3")
    ref = _r(tmp_path, d4[["y", "g3"]], 't <- TukeyHSD(aov(y ~ factor(g3), data = d))[[1]]\nout <- list(p = unname(t[, "p adj"]), lwr = unname(t[, "lwr"]))')
    rows = _table(res, "Post-Hoc Comparisons")["data"]
    for k, r in enumerate(rows):  # a vs b, a vs c, b vs c  ↔  R: b-a, c-a, c-b
        assert _num(r[4]) == pytest.approx(ref["p"][k], rel=1e-4, abs=1e-6)
        assert -_num(r[6]) == pytest.approx(ref["lwr"][k], abs=6e-4)


@needs_r
def test_continuous_table_matches_welch(d4):
    res = _run("r_continuous_table", d4, outcome="y", by="g2", add_p=True)
    row = _table(res, "Continuous Outcome by Group")["data"][0]
    x, y = _two(d4)
    assert row[1] == f"{x.mean():.2f} ({x.std(ddof=1):.2f})"
    assert _num(row[3]) == pytest.approx(stats.ttest_ind(x, y, equal_var=False).pvalue, rel=1e-6)


@needs_r
def test_missing_patterns_count_missing_values(d4):
    res = _run("r_missing_patterns", d4, variables=["miss1", "miss2"])
    rows = {r[0]: r for r in _table(res, "Missing values by variable")["data"]}
    for v in ("miss1", "miss2"):
        assert _num(rows[v][1]) == pytest.approx(float(d4[v].isna().sum()))
        assert _num(rows[v][2]) == pytest.approx(100 * d4[v].isna().mean(), abs=0.06)


@needs_r
def test_loa_trend_regression_matches_scipy(d4):
    res = _run("loa_trend", d4, method1="w1", method2="w2")
    dd, avg = d4.w1 - d4.w2, (d4.w1 + d4.w2) / 2
    lr = stats.linregress(avg, dd)
    t = "Bland–Altman limits of agreement"
    assert _metric(res, t, "Regression slope") == pytest.approx(lr.slope, rel=1e-8)
    assert _metric(res, t, "Regression intercept") == pytest.approx(lr.intercept, rel=1e-8)
    assert _metric(res, t, "Slope p-value") == pytest.approx(lr.pvalue, rel=1e-6)
