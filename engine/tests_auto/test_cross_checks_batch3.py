"""Cross-checks, batch 3: post-hoc methods, scale and trend tests, categorical
homogeneity, multivariate tests, control charts, the Tabulation page and the
reporting tables. Each result is compared with R (PMCMRplus, DescTools, pROC,
survival, MASS, polycor, gtsummary's own inputs) or scipy/statsmodels, or with
the textbook formula. These move analyses from "experimental" to
"cross-checked" (engine/validation_tiers.py)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests

from tests_auto.test_cross_checks_common import _metric, _num, _r, _run, _table, needs_r


@pytest.fixture(scope="module")
def d3():
    rng = np.random.default_rng(7)
    n = 120
    d = pd.DataFrame({
        "y": np.r_[rng.normal(10, 1, 40), rng.normal(11, 2, 40), rng.normal(11.5, 2.5, 40)],
        "g2": np.tile(["c", "t"], 60), "g3": np.repeat(["a", "b", "c"], 40),
        "x": rng.normal(0, 1, n), "x2": rng.normal(0, 1, n),
        "time": rng.exponential(10, n), "event": rng.integers(0, 2, n),
        "out": rng.integers(0, 2, n), "k": rng.integers(0, 2, n), "strat": np.repeat(["s1", "s2", "s3"], 40),
        "cnt": rng.poisson(2.5, n), "cat": rng.choice(["A", "B", "C", "D"], n, p=[0.4, 0.3, 0.2, 0.1]),
        "r1": rng.integers(1, 4, n),
        "ang": rng.vonmises(0.5, 1.5, n) * 180 / np.pi % 360,
    })
    d["r2"] = np.where(rng.random(n) < 0.6, d.r1, rng.integers(1, 4, n))
    d["m1"] = d.x + d.out
    d["m2"] = d.x2 + 0.5 * d.out
    d["w1"] = rng.normal(5, 1, n)
    d["w2"] = d.w1 + rng.normal(0.4, 1, n)
    d["w3"] = d.w1 + rng.normal(0.8, 1, n)
    d["yr"] = 3 + 2 * d.x + rng.normal(0, 1 + np.abs(d.x), n)
    d["defect"] = rng.binomial(100, 0.05, n)
    d["ssz"] = 100
    d["ts"] = 10 + np.sin(np.arange(n) * 2 * np.pi / 12) * 3 + np.arange(n) * 0.05 + rng.normal(0, 0.5, n)
    d["t"] = np.arange(n)
    return d


def _pairs(res):
    return {r[0]: r for r in _table(res, "Pairwise Comparisons")["data"]}


# ── post-hoc tests ───────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def unequal(d3):
    """Three groups of 40, 40 and 20, so Tukey–Kramer and Games–Howell differ from equal-n shortcuts."""
    return d3.iloc[:100].reset_index(drop=True)


@needs_r
def test_between_group_post_hoc_methods_match_r(unequal, tmp_path):
    ref = _r(tmp_path, unequal, """
d$g3 <- factor(d$g3)
fit <- aov(y ~ g3, data = d)
low <- function(m) c(m[1, 1], m[2, 1], m[2, 2])   # b-a, c-a, c-b from PMCMRplus' lower triangle
pt <- pairwise.t.test(d$y, d$g3, pool.sd = TRUE, p.adjust.method = "none")$p.value
out <- list(
  tukey = unname(TukeyHSD(fit)$g3[, "p adj"]),
  tukey_lwr = unname(TukeyHSD(fit)$g3[, "lwr"]),
  lsd = low(pt),
  bonf = pmin(1, low(pt) * 3),
  holm = p.adjust(low(pt), "holm"),
  scheffe = unname(DescTools::ScheffeTest(fit)$g3[, "pval"]),
  snk = unname(DescTools::PostHocTest(fit, method = "newmankeuls")$g3[, "pval"]),
  gh = low(PMCMRplus::gamesHowellTest(y ~ g3, data = d)$p.value),
  dunn = low(PMCMRplus::kwAllPairsDunnTest(y ~ g3, data = d, p.adjust.method = "holm")$p.value),
  conover = low(PMCMRplus::kwAllPairsConoverTest(y ~ g3, data = d, p.adjust.method = "holm")$p.value),
  dscf = low(PMCMRplus::dscfAllPairsTest(y ~ g3, data = d)$p.value)
)
set.seed(1)
dn <- DescTools::DunnettTest(y ~ g3, data = d)$a
out$dunnett <- unname(dn[, "pval"]); out$dunnett_lwr <- unname(dn[, "lwr.ci"])
""")
    pairs = ["a vs b", "a vs c", "b vs c"]
    for method, key in [("tukey_hsd", "tukey"), ("fisher_lsd", "lsd"), ("bonferroni", "bonf"),
                        ("holm_bonferroni", "holm"), ("scheffe", "scheffe"), ("newman_keuls", "snk"),
                        ("games_howell", "gh"), ("dunn", "dunn"), ("conover", "conover"), ("dscf", "dscf")]:
        got = _pairs(_run("posthoc", unequal, dv="y", group="g3", method=method))
        for k, pair in enumerate(pairs):
            assert _num(got[pair][2]) == pytest.approx(ref[key][k], rel=1e-4, abs=1e-6), (method, pair)
    # Tukey–Kramer simultaneous interval: R reports b - a, the app a - b.
    got = _pairs(_run("posthoc", unequal, dv="y", group="g3", method="tukey_hsd"))
    assert -_num(got["a vs b"][4]) == pytest.approx(ref["tukey_lwr"][0], rel=1e-6)
    # Dunnett (multivariate t, computed by quasi-Monte Carlo on both sides).
    got = _pairs(_run("posthoc", unequal, dv="y", group="g3", method="dunnett"))
    for k, pair in enumerate(["a vs b", "a vs c"]):
        assert _num(got[pair][2]) == pytest.approx(ref["dunnett"][k], abs=2e-3)
        assert _num(got[pair][3]) == pytest.approx(ref["dunnett_lwr"][k], abs=2e-3)


@needs_r
def test_repeated_measures_post_hoc_methods_match_r(d3, tmp_path):
    w = d3[["w1", "w2", "w3"]]
    ref = _r(tmp_path, w, """
v <- c(d$w1, d$w2, d$w3)
g <- factor(rep(c("w1", "w2", "w3"), each = nrow(d)))
b <- factor(rep(seq_len(nrow(d)), 3))
low <- function(x) c(x[1, 1], x[2, 1], x[2, 2])
out <- list(
  nemenyi = low(PMCMRplus::frdAllPairsNemenyiTest(v, g, b)$p.value),
  conover = low(PMCMRplus::frdAllPairsConoverTest(v, g, b, p.adjust.method = "holm")$p.value)
)
""")
    pairs = ["w1 vs w2", "w1 vs w3", "w2 vs w3"]
    for method, key in [("nemenyi", "nemenyi"), ("conover_friedman", "conover")]:
        got = _pairs(_run("posthoc_repeated", d3, variables=["w1", "w2", "w3"], method=method))
        for k, pair in enumerate(pairs):
            assert _num(got[pair][2]) == pytest.approx(ref[key][k], rel=1e-4, abs=1e-8), (method, pair)


def test_paired_post_hoc_holm_is_the_default_and_matches_scipy(d3):
    res = _run("posthoc_repeated", d3, variables=["w1", "w2", "w3"])
    got = _pairs(res)
    raw = [stats.ttest_rel(d3[a], d3[b]).pvalue for a, b in [("w1", "w2"), ("w1", "w3"), ("w2", "w3")]]
    holm = multipletests(raw, method="holm")[1]
    for k, pair in enumerate(["w1 vs w2", "w1 vs w3", "w2 vs w3"]):
        assert _num(got[pair][2]) == pytest.approx(holm[k], rel=1e-8)
    # Unadjusted comparisons say so.
    res = _run("posthoc_repeated", d3, variables=["w1", "w2", "w3"], method="pairwise_paired")
    assert [c["name"] for c in _table(res, "Pairwise Comparisons")["columns"]][2] == "p (unadjusted)"
    assert _num(_pairs(res)["w1 vs w3"][2]) == pytest.approx(raw[1], rel=1e-6)  # far tail, not 2.2e-16


# ── two-sample scale, distribution and exact tests ───────────────────────────
def test_ansari_bradley_matches_scipy(d3):
    res = _run("ansari_bradley_test", d3, dv="y", group="g2")
    ref = stats.ansari(d3.y[d3.g2 == "c"], d3.y[d3.g2 == "t"])
    assert _metric(res, "Test statistic", "Rank-sum") == pytest.approx(ref.statistic)
    assert _metric(res, "Test statistic", "p") == pytest.approx(ref.pvalue, rel=2e-3)


def test_mood_scale_test_matches_scipy(d3):
    res = _run("mood_scale_test", d3, dv="y", group="g2")
    z, p = stats.mood(d3.y[d3.g2 == "c"], d3.y[d3.g2 == "t"])
    assert _metric(res, "Test statistic", "z") == pytest.approx(z, abs=1e-4)
    assert _metric(res, "Test statistic", "p") == pytest.approx(p, rel=1e-3)


def _siegel_tukey_ranks(z):
    n = len(z)
    o = np.argsort(z, kind="stable")
    pos = np.zeros(n)
    i, j, r, turn = 0, n - 1, 1, 0
    while i <= j:
        for _ in range(1 if turn == 0 else 2):
            if i > j:
                break
            if turn % 2 == 0:
                pos[i] = r
                i += 1
            else:
                pos[j] = r
                j -= 1
            r += 1
        turn += 1
    out = np.empty(n)
    out[o] = pos
    return out


@needs_r
def test_siegel_tukey_matches_the_rank_definition(d3):
    res = _run("r_siegel_tukey", d3, x="w1", y="w2")
    x, y = d3.w1.to_numpy(), d3.w2.to_numpy()
    rk = _siegel_tukey_ranks(np.r_[x, y])
    rx, ry = rk[:len(x)], rk[len(x):]
    ref = stats.mannwhitneyu(rx, ry, method="asymptotic", use_continuity=True)
    assert _metric(res, "Non-parametric test", "ST statistic") == pytest.approx(rx.sum())
    assert _metric(res, "Non-parametric test", "Mean rank (sample 1)") == pytest.approx(rx.mean(), rel=1e-9)
    assert _metric(res, "Non-parametric test", "Mean rank (sample 2)") == pytest.approx(ry.mean(), rel=1e-9)
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(ref.pvalue, rel=1e-6)


@needs_r
def test_exact_wilcoxon_matches_scipy_exact(d3):
    res = _run("r_exact_wilcoxon", d3, x="y", g="g2")
    ref = stats.mannwhitneyu(d3.y[d3.g2 == "c"], d3.y[d3.g2 == "t"], method="exact")
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(ref.pvalue, rel=1e-4)


@needs_r
def test_k_sample_anderson_darling_matches_scipy(d3):
    res = _run("r_k_sample_ad", d3, dv="y", group="g3")
    ref = stats.anderson_ksamp([d3.y[d3.g3 == g] for g in "abc"], midrank=False)
    assert _metric(res, "Non-parametric test", "T.AD") == pytest.approx(ref.statistic, abs=1e-3)


@needs_r
def test_bws_statistic_matches_scipy(d3):
    res = _run("r_bws_test", d3, x="w1", y="w2")
    ref = stats.bws_test(d3.w1, d3.w2)
    assert _metric(res, "Non-parametric test", "B statistic") == pytest.approx(ref.statistic, rel=1e-6)


def test_jonckheere_terpstra_matches_the_pair_count(d3):
    res = _run("jonckheere_terpstra", d3, dv="y", group="g3")
    g = [d3.y[d3.g3 == lv].to_numpy() for lv in "abc"]
    j = sum((gj[None, :] > gi[:, None]).sum() + 0.5 * (gj[None, :] == gi[:, None]).sum()
            for a, gi in enumerate(g) for gj in g[a + 1:])
    assert _metric(res, "Jonckheere-Terpstra Test", "J") == pytest.approx(j)
    assert _metric(res, "Jonckheere-Terpstra Test", "z") > 0  # means rise a < b < c


def test_page_test_matches_scipy(d3):
    res = _run("page_test", d3, variables=["w1", "w2", "w3"])
    ref = stats.page_trend_test(d3[["w1", "w2", "w3"]].to_numpy(), method="asymptotic")
    assert _metric(res, "Page's L Test", "L") == pytest.approx(ref.statistic)
    assert _metric(res, "Page's L Test", "p") == pytest.approx(ref.pvalue, rel=1e-3)


# ── trend, circular and one-sample tests ─────────────────────────────────────
@needs_r
def test_theil_sen_and_mann_kendall_match_the_formulas(d3):
    res = _run("r_theil_sen", d3, x="ts")
    y = d3.ts.to_numpy()
    n = len(y)
    assert _metric(res, "Theil-Sen", "Sen's slope") == pytest.approx(stats.theilslopes(y).slope, rel=1e-9)
    s = sum(np.sign(y[j] - y[i]) for i in range(n) for j in range(i + 1, n))
    z = (s - np.sign(s)) / math.sqrt(n * (n - 1) * (2 * n + 5) / 18)
    assert _metric(res, "Theil-Sen", "z statistic") == pytest.approx(z, rel=1e-6)


@needs_r
def test_cox_stuart_matches_the_sign_test(d3):
    res = _run("r_cox_stuart", d3, x="ts")
    y = d3.ts.to_numpy()
    h = len(y) // 2
    up = int((y[h:] > y[:h]).sum())
    assert _metric(res, "Non-parametric test", "S statistic") == up
    p = stats.binomtest(up, h).pvalue
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(p, rel=1e-6)
    assert p > 0


@needs_r
def test_rayleigh_test_matches_the_formula(d3):
    res = _run("r_rayleigh_test", d3, x="ang")
    th = np.deg2rad(d3.ang.to_numpy())
    n = len(th)
    rbar = math.hypot(np.cos(th).mean(), np.sin(th).mean())
    assert _metric(res, "Rayleigh", "Rayleigh R") == pytest.approx(rbar, rel=1e-9)
    rn = n * rbar
    p = math.exp(math.sqrt(1 + 4 * n + 4 * (n * n - rn * rn)) - (1 + 2 * n))  # Zar (2010) eq. 27.4
    assert _metric(res, "Rayleigh", "p-value") == pytest.approx(p, rel=1e-6)


@needs_r
def test_one_sample_tost_matches_the_t_formulas(d3):
    res = _run("r_tost_one", d3, x="w1", mu=5, low=-0.5, high=0.5)
    x = d3.w1.to_numpy()
    n, m, se = len(x), x.mean() - 5, x.std(ddof=1) / math.sqrt(len(x))
    tq = stats.t.ppf(0.95, n - 1)
    lo, hi = [_num(v) for v in str(_metric_raw(res, "Equivalence test", "90% TOST CI")).strip("[]").split(",")]
    assert lo == pytest.approx(m - tq * se, abs=1e-4)
    assert hi == pytest.approx(m + tq * se, abs=1e-4)
    assert _metric(res, "Equivalence test", "NHST p") == pytest.approx(stats.ttest_1samp(x, 5).pvalue, rel=1e-6)


def _metric_raw(res, title, row):
    return next(r[1] for r in _table(res, title)["data"] if str(r[0]).startswith(row))


def test_non_inferiority_matches_the_shifted_t_test(d3):
    res = _run("non_inferiority", d3, dv="y", group="g2", margin=1.0)
    a, b = d3.y[d3.g2 == "c"], d3.y[d3.g2 == "t"]
    ref = stats.ttest_ind(a + 1.0, b, alternative="greater")
    assert _metric(res, "Non-Inferiority Test", "t-statistic") == pytest.approx(ref.statistic, rel=1e-8)
    assert _metric(res, "Non-Inferiority Test", "p") == pytest.approx(ref.pvalue, rel=1e-6)


def test_hotelling_two_sample_matches_the_formula(d3):
    res = _run("hotelling_t2", d3, variables=["w1", "w2"], group="g2")
    a = d3.loc[d3.g2 == "c", ["w1", "w2"]].to_numpy()
    b = d3.loc[d3.g2 == "t", ["w1", "w2"]].to_numpy()
    n1, n2, p = len(a), len(b), 2
    s = ((n1 - 1) * np.cov(a.T) + (n2 - 1) * np.cov(b.T)) / (n1 + n2 - 2)
    dm = a.mean(0) - b.mean(0)
    t2 = n1 * n2 / (n1 + n2) * dm @ np.linalg.solve(s, dm)
    f = (n1 + n2 - p - 1) / (p * (n1 + n2 - 2)) * t2
    assert _metric(res, "Hotelling's T-Squared", "T²") == pytest.approx(t2, rel=1e-8)
    assert _metric(res, "Hotelling's T-Squared", "p") == pytest.approx(stats.f.sf(f, p, n1 + n2 - p - 1), rel=1e-6)


@needs_r
def test_one_sample_hotelling_matches_the_formula(d3):
    res = _run("r_one_sample_hotelling", d3, variables=["w1", "w2"], mu="5,5")
    x = d3[["w1", "w2"]].to_numpy()
    n, p = x.shape
    dm = x.mean(0) - 5
    t2 = n * dm @ np.linalg.solve(np.cov(x.T), dm)
    f = (n - p) / (p * (n - 1)) * t2
    assert _metric(res, "One-sample Hotelling", "T²") == pytest.approx(t2, rel=1e-8)
    assert _metric(res, "One-sample Hotelling", "p") == pytest.approx(stats.f.sf(f, p, n - p), rel=1e-6)


# ── goodness of fit, symmetry, stratified 2×2 tables ─────────────────────────
def test_poisson_gof_matches_the_pooled_chi_square(d3):
    res = _run("poisson_gof", d3, dv="cnt")
    rows = _table(res, "Poisson Goodness-of-Fit")["data"]
    lam = d3.cnt.mean()
    obs = np.array([_num(r[1]) for r in rows])
    exp = np.array([_num(r[2]) for r in rows])
    for r in rows[:-1]:  # every bin but the pooled tail is the plain Poisson probability
        assert _num(r[2]) == pytest.approx(len(d3) * stats.poisson.pmf(int(r[0]), lam), rel=1e-9)
    assert exp.sum() == pytest.approx(len(d3), rel=1e-9)
    assert obs.sum() == len(d3)
    chi2 = float(((obs - exp) ** 2 / exp).sum())
    assert _metric(res, "Test Result", "χ²") == pytest.approx(chi2, rel=1e-9)
    assert _metric(res, "Test Result", "p-value") == pytest.approx(stats.chi2.sf(chi2, len(rows) - 2), rel=1e-8)


def test_multinomial_test_matches_scipy(d3):
    res = _run("multinomial_test", d3, dv="cat")
    ref = stats.chisquare(d3.cat.value_counts().sort_index().to_numpy())
    assert _metric(res, "Test Result", "χ²") == pytest.approx(ref.statistic)
    assert _metric(res, "Test Result", "p-value") == pytest.approx(ref.pvalue, rel=1e-8)


def test_likelihood_ratios_match_the_formula(d3):
    res = _run("likelihood_ratio", d3, col1="out", col2="k")
    tp = ((d3.out == 1) & (d3.k == 1)).sum()
    fn = ((d3.out == 1) & (d3.k == 0)).sum()
    fp = ((d3.out == 0) & (d3.k == 1)).sum()
    tn = ((d3.out == 0) & (d3.k == 0)).sum()
    sens, spec = tp / (tp + fn), tn / (tn + fp)
    t = _table(res, "Likelihood Ratio Analysis")["data"]
    got = {r[0]: _num(r[1]) for r in t}
    # Which variable is the reference standard is a convention; one orientation must match.
    pairs = [(sens, spec), (tp / (tp + fp), tn / (tn + fn))]
    assert any(got["Sensitivity"] == pytest.approx(se_) and got["Specificity"] == pytest.approx(sp_)
               for se_, sp_ in pairs)
    assert got["LR+"] == pytest.approx(got["Sensitivity"] / (1 - got["Specificity"]), abs=6e-4)
    assert got["LR−"] == pytest.approx((1 - got["Sensitivity"]) / got["Specificity"], abs=6e-4)


def test_bowker_symmetry_matches_the_formula(d3):
    res = _run("bowker_test", d3, col1="r1", col2="r2")
    tab = pd.crosstab(d3.r1, d3.r2).to_numpy()
    k = tab.shape[0]
    chi2 = sum((tab[i, j] - tab[j, i]) ** 2 / (tab[i, j] + tab[j, i])
               for i in range(k) for j in range(i + 1, k) if tab[i, j] + tab[j, i] > 0)
    assert _metric(res, "Bowker symmetry test", "χ²") == pytest.approx(chi2, rel=1e-10)
    assert _metric(res, "Bowker symmetry test", "p") == pytest.approx(stats.chi2.sf(chi2, 3), rel=1e-8)


@needs_r
def test_breslow_day_woolf_and_tarone_match_r(d3, tmp_path):
    ref = _r(tmp_path, d3[["k", "out", "strat"]], """
tab <- table(factor(d$k, levels = c(1, 0)), factor(d$out, levels = c(1, 0)), d$strat)
out <- list(bd = unname(DescTools::BreslowDayTest(tab, correct = FALSE)$statistic),
            tarone = unname(DescTools::BreslowDayTest(tab, correct = TRUE)$statistic),
            woolf = unname(DescTools::WoolfTest(tab)$statistic),
            mh = unname(mantelhaen.test(tab)$estimate),
            or = unname(apply(tab, 3, function(t) t[1, 1] * t[2, 2] / (t[1, 2] * t[2, 1]))))
""")
    bd = _run("breslow_day", d3, exposure="k", outcome="out", strata="strat")
    assert _metric(bd, "Breslow–Day test", "Breslow–Day χ²") == pytest.approx(ref["bd"], rel=1e-6)
    assert _metric(bd, "Breslow–Day test", "Mantel–Haenszel") == pytest.approx(ref["mh"], rel=1e-8)
    assert [_num(r[5]) for r in _table(bd, "Per-stratum")["data"]] == pytest.approx(ref["or"], rel=1e-9)
    w = _run("r_woolf", d3, row="k", col="out", strata="strat")
    assert _metric(w, "Woolf test", "χ²") == pytest.approx(ref["woolf"], rel=1e-6)
    assert [_num(r[1]) for r in _table(w, "Odds ratio by stratum")["data"]] == pytest.approx(ref["or"], rel=1e-6)
    t = _run("r_tarone_breslow_day", d3, row="k", col="out", strata="strat")
    assert _metric(t, "Breslow–Day Test with Tarone", "χ²") == pytest.approx(ref["tarone"], rel=1e-6)


# ── regression diagnostics, discrimination, latent correlations ──────────────
def test_white_test_matches_statsmodels(d3):
    import statsmodels.api as sm
    from statsmodels.stats.diagnostic import het_white

    res = _run("white_test", d3, dv="yr", predictors=["x"])
    X = sm.add_constant(d3[["x"]])
    lm, lmp, f, fp = het_white(sm.OLS(d3.yr, X).fit().resid, X)
    assert _metric(res, "White's Test", "LM") == pytest.approx(lm, rel=1e-8)
    assert _metric(res, "White's Test", "LM p") == pytest.approx(lmp, rel=1e-6)
    assert _metric(res, "White's Test", "F") == pytest.approx(f, rel=1e-8)


@needs_r
def test_lda_matches_mass_lda(d3, tmp_path):
    res = _run("discriminant_analysis", d3, dv="g3", predictors=["y", "x"])
    ref = _r(tmp_path, d3[["g3", "y", "x"]], """
fit <- MASS::lda(g3 ~ y + x, data = d)
pr <- predict(fit)$class
out <- list(acc = mean(pr == d$g3), tab = as.vector(t(table(d$g3, pr))))
""")
    assert _metric(res, "LDA Model", "Training accuracy") == pytest.approx(ref["acc"], abs=1e-12)
    cm = [_num(v) for r in _table(res, "Confusion Matrix")["data"] for v in r[1:]]
    assert cm == ref["tab"]


@needs_r
def test_tetrachoric_matches_the_two_step_estimate(d3):
    res = _run("r_tetrachoric", d3, x="out", y="k")
    tab = pd.crosstab(d3.out, d3.k).to_numpy() / len(d3)
    h, k = stats.norm.ppf(tab[0].sum()), stats.norm.ppf(tab[:, 0].sum())
    from scipy.optimize import brentq

    def gap(r):
        return stats.multivariate_normal(mean=[0, 0], cov=[[1, r], [r, 1]]).cdf([h, k]) - tab[0, 0]

    rho = brentq(gap, -0.999, 0.999)
    assert _metric(res, "Latent correlation", "ρ") == pytest.approx(rho, abs=2e-3)


@needs_r
def test_polychoric_matches_polycor(d3, tmp_path):
    res = _run("r_polychoric", d3, x="r1", y="r2")
    ref = _r(tmp_path, d3[["r1", "r2"]], "out <- list(rho = polycor::polychor(d$r1, d$r2, ML = TRUE))")
    assert _metric(res, "Latent correlation", "ρ") == pytest.approx(ref["rho"], abs=2e-3)


# ── ROC ──────────────────────────────────────────────────────────────────────
def _auc(y, s):
    return stats.mannwhitneyu(s[y == 1], s[y == 0]).statistic / ((y == 1).sum() * (y == 0).sum())


def _delong(y, s1, s2):
    """Paired DeLong test, written out from DeLong et al. (1988)."""
    pos, neg = y == 1, y == 0

    def comps(s):
        x, z = s[pos][:, None], s[neg][None, :]
        psi = (x > z) + 0.5 * (x == z)
        return psi.mean(1), psi.mean(0), psi.mean()

    v1, w1, a1 = comps(s1)
    v2, w2, a2 = comps(s2)
    sx = np.cov(np.vstack([v1, v2]))
    sy = np.cov(np.vstack([w1, w2]))
    s = sx / pos.sum() + sy / neg.sum()
    var = s[0, 0] + s[1, 1] - 2 * s[0, 1]
    z = (a1 - a2) / math.sqrt(var)
    return a1, a2, z, 2 * stats.norm.sf(abs(z))


@needs_r
def test_roc_comparison_matches_delong(d3):
    res = _run("r_roc_compare", d3, outcome="out", marker1="m1", marker2="m2")
    a1, a2, z, p = _delong(d3.out.to_numpy(), d3.m1.to_numpy(), d3.m2.to_numpy())
    rows = _table(res, "AUC comparison")["data"]
    assert _num(rows[0][1]) == pytest.approx(a1, abs=1e-4)
    assert _num(rows[1][1]) == pytest.approx(a2, abs=1e-4)
    assert _metric(res, "DeLong test", "AUC difference") == pytest.approx(a1 - a2, abs=1e-4)
    assert _metric(res, "DeLong test", "z") == pytest.approx(z, abs=1e-3)
    assert _metric(res, "DeLong test", "p-value") == pytest.approx(p, rel=1e-4)


@needs_r
def test_youden_index_is_the_best_cutpoint(d3):
    res = _run("r_youden_index", d3, outcome="out", marker="m1")
    y, s = d3.out.to_numpy(), d3.m1.to_numpy()
    best = max((s[y == 1] >= c).mean() + (s[y == 0] < c).mean() - 1 for c in np.unique(s))
    assert _metric(res, "Operating characteristics", "Youden") == pytest.approx(best, abs=1e-9)
    sens = _metric(res, "Operating characteristics", "Sensitivity")
    spec = _metric(res, "Operating characteristics", "Specificity")
    assert sens + spec - 1 == pytest.approx(best, abs=1e-9)


# ── control charts ───────────────────────────────────────────────────────────
def test_p_np_and_u_chart_limits_match_the_formulas(d3):
    pbar = d3.defect.sum() / d3.ssz.sum()
    p = _run("quality_p_chart", d3, defectives="defect", size_col="ssz")
    assert _metric(p, "p-chart", "p̄") == pytest.approx(pbar, rel=1e-12)
    assert _metric(p, "p-chart", "UCL") == pytest.approx(pbar + 3 * math.sqrt(pbar * (1 - pbar) / 100), rel=1e-10)
    np_ = _run("quality_np_chart", d3, defectives="defect", size=100)
    assert _metric(np_, "np-chart", "UCL") == pytest.approx(100 * pbar + 3 * math.sqrt(100 * pbar * (1 - pbar)),
                                                           rel=1e-10)
    beyond = np.flatnonzero(d3.defect / 100 > pbar + 3 * math.sqrt(pbar * (1 - pbar) / 100)) + 1
    rule1 = next(r for r in _table(p, "Run-rule violations")["data"] if str(r[0]) == "1")
    assert [int(v) for v in str(rule1[2]).split(",")] == list(beyond)
    ubar = d3.cnt.mean()
    u = _run("quality_u_chart", d3, defects="cnt", size=1)
    assert _metric(u, "u-chart", "ū") == pytest.approx(ubar, rel=1e-12)
    assert _metric(u, "u-chart", "UCL") == pytest.approx(ubar + 3 * math.sqrt(ubar), rel=1e-10)


def test_cusum_signals_where_the_tabular_cusum_crosses_h():
    rng = np.random.default_rng(3)
    v = np.r_[rng.normal(10, 1, 30), rng.normal(11.5, 1, 20)]
    d = pd.DataFrame({"m": v})
    res = _run("quality_cusum", d, measure="m", target=10, sigma0=1)
    hi = lo = 0.0
    sig = []
    for i, x in enumerate((v - 10) / 1):
        hi = max(0.0, hi + x - 0.5)
        lo = max(0.0, lo - x - 0.5)
        if hi > 5 or lo > 5:
            sig.append(i + 1)
    got = str(_metric_raw(res, "CUSUM chart", "Signal points"))
    assert [float(s) for s in got.split(",")] == pytest.approx([float(v) for v in sig])


# ── Tabulation page ──────────────────────────────────────────────────────────
def test_tabulation_crosstabs_match_scipy(d3):
    for row, col, title in [("out", "k", "Test Statistics"), ("g3", "cat", "Test Statistics")]:
        name = "tab_crosstab_2x2" if row == "out" else "tab_crosstab_rxc"
        res = _run(name, d3, row=row, column=col)
        tab = pd.crosstab(d3[row], d3[col]).to_numpy()
        chi2, p, dof, _ = stats.chi2_contingency(tab, correction=False)
        v = math.sqrt(chi2 / (tab.sum() * (min(tab.shape) - 1)))
        assert _metric(res, title, "χ² (Pearson)") == pytest.approx(chi2, rel=1e-10)
        assert _metric(res, title, "p-value") == pytest.approx(p, rel=1e-8)
        assert _metric(res, title, "Cramér") == pytest.approx(v, rel=1e-10)


def test_tabulation_frequency_and_proportion_tables_count_categories(d3):
    vc = d3.cat.value_counts().sort_index()
    for name, title in [("tab_frequency", "Frequency Table"), ("tab_proportion", "Proportion Table")]:
        res = _run(name, d3, variables=["cat"])
        rows = _table(res, title)["data"]
        assert [r[0] for r in rows[:4]] == list(vc.index)
        assert [_num(r[1]) for r in rows[:4]] == list(vc.to_numpy())
        assert _num(rows[3][4]) == pytest.approx(100.0)


def test_tabulation_anova_and_regression_match_scipy_and_statsmodels(d3):
    import statsmodels.api as sm

    res = _run("tab_anova", d3, dependent="y", factor="g3")
    f, p = stats.f_oneway(*[d3.y[d3.g3 == g] for g in "abc"])
    row = _table(res, "One-Way ANOVA")["data"][0]
    assert _num(row[4]) == pytest.approx(f, rel=1e-4)
    assert _num(row[5]) == pytest.approx(p, rel=1e-6)
    res = _run("tab_regression_coefficients", d3, dependent="yr", predictors=["x", "x2"])
    fit = sm.OLS(d3.yr, sm.add_constant(d3[["x", "x2"]])).fit()
    rows = _table(res, "Regression Coefficients")["data"]
    assert [_num(r[1]) for r in rows] == pytest.approx(list(fit.params), abs=1e-4)
    assert [_num(r[4]) for r in rows] == pytest.approx(list(fit.pvalues), rel=1e-6)
    assert _metric(res, "Model Fit", "R²") == pytest.approx(fit.rsquared, rel=1e-10)


def test_tabulation_effect_sizes_match_the_formulas(d3):
    res = _run("tab_effect_sizes", d3, group="g2", variables=["y"])
    a, b = d3.y[d3.g2 == "c"].to_numpy(), d3.y[d3.g2 == "t"].to_numpy()
    n1, n2 = len(a), len(b)
    sp = math.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2))
    dd = (a.mean() - b.mean()) / sp
    t = "Effect Sizes"
    assert _metric(res, t, "Cohen's d") == pytest.approx(dd, rel=1e-10)
    assert _metric(res, t, "Hedges' g") == pytest.approx(dd * (1 - 3 / (4 * (n1 + n2) - 9)), rel=1e-3)
    # McGraw & Wong's common-language effect size under normality: Φ(d / √2).
    assert _metric(res, t, "CLES") == pytest.approx(stats.norm.cdf(dd / math.sqrt(2)), rel=1e-10)


def test_tabulation_multiple_testing_matches_statsmodels(d3):
    res = _run("tab_multiple_testing", d3, variables=["y", "x", "x2"], group="g2")
    raw = [_num(r[1]) for r in _table(res, "Uncorrected")["data"][:3]]
    for title, method in [("Bonferroni", "bonferroni"), ("Holm", "holm"), ("Benjamini", "fdr_bh")]:
        got = [_num(r[2]) for r in _table(res, title)["data"]]
        assert got == pytest.approx(list(multipletests(raw, method=method)[1]), rel=1e-10)



@pytest.mark.parametrize("choice,titles", [
    ("all", ["Bonferroni", "Holm", "Benjamini"]),
    ("bonferroni", ["Bonferroni"]), ("holm", ["Holm"]), ("bh", ["Benjamini"])])
def test_tabulation_multiple_testing_honours_the_corrections_option(d3, choice, titles):
    """The option's default, "all", must give all three corrected tables, as its label says."""
    res = _run("tab_multiple_testing", d3, variables=["y", "x", "x2"], group="g2", corrections=choice)
    shown = [b.get("title", "") for b in res["blocks"] if b.get("type") == "table"]
    for t in ("Bonferroni", "Holm", "Benjamini"):
        assert any(s.startswith(t) for s in shown) == (t in titles), (choice, shown)
    raw = [_num(r[1]) for r in _table(res, "Uncorrected")["data"][:3]]
    method = {"Bonferroni": "bonferroni", "Holm": "holm", "Benjamini": "fdr_bh"}
    for t in titles:
        got = [_num(r[2]) for r in _table(res, t)["data"]]
        assert got == pytest.approx(list(multipletests(raw, method=method[t])[1]), rel=1e-10)

def test_tabulation_diagnostic_accuracy_gives_a_real_cutoff(d3):
    res = _run("tab_diagnostic_accuracy", d3, test="m1", reference="out")
    y, s = d3.out.to_numpy(), d3.m1.to_numpy()
    assert _metric(res, "ROC Summary", "AUC") == pytest.approx(_auc(y, s), abs=1e-4)
    cut = _metric(res, "ROC Summary", "Optimal Cutoff")
    assert math.isfinite(cut)
    j = (s[y == 1] >= cut).mean() + (s[y == 0] < cut).mean() - 1
    best = max((s[y == 1] >= c).mean() + (s[y == 0] < c).mean() - 1 for c in np.unique(s))
    assert j == pytest.approx(best, abs=1e-9)
    # A test no better than chance still yields a finite cutoff, not ∞.
    res = _run("tab_diagnostic_accuracy", d3, test="k", reference="out")
    assert math.isfinite(_metric(res, "ROC Summary", "Optimal Cutoff"))


# ── reporting tables (gtsummary) ─────────────────────────────────────────────
@needs_r
def test_summary_table_matches_the_underlying_tests(d3):
    res = _run("r_summary_table", d3, variables=["y", "cat"], strata="g2", add_p=True)
    rows = {r[0]: r for r in _table(res, "Table 1")["data"]}
    a, b = d3.y[d3.g2 == "c"], d3.y[d3.g2 == "t"]
    w = stats.mannwhitneyu(a, b, method="asymptotic", use_continuity=True)
    assert _num(rows["y"][3]) == pytest.approx(w.pvalue, rel=1e-6)
    chi = stats.chi2_contingency(pd.crosstab(d3.cat, d3.g2), correction=False)
    assert _num(rows["cat"][3]) == pytest.approx(chi.pvalue, rel=1e-6)
    assert rows["y"][1].startswith(f"{np.median(a):.2f}")
    assert rows["A"][1] == f"{(d3.cat[d3.g2 == 'c'] == 'A').sum()} ({(d3.cat[d3.g2 == 'c'] == 'A').mean():.0%})"


@needs_r
def test_regression_table_matches_r_glm(d3, tmp_path):
    res = _run("r_regression_table", d3, outcome="out", predictors=["x", "x2"], model_type="logistic")
    ref = _r(tmp_path, d3[["out", "x", "x2"]], """
fit <- glm(out ~ x + x2, data = d, family = binomial)
ci <- exp(suppressMessages(confint(fit)))
out <- list(or = unname(exp(coef(fit))[-1]), lo = unname(ci[-1, 1]), hi = unname(ci[-1, 2]),
            p = unname(summary(fit)$coefficients[-1, 4]))
""")
    rows = _table(res, "Regression Table")["data"]
    for k, r in enumerate(rows[:2]):
        assert _num(r[1]) == pytest.approx(ref["or"][k], abs=0.006)
        lo, hi = [float(v) for v in str(r[2]).split(",")]
        assert lo == pytest.approx(ref["lo"][k], abs=0.006)
        assert hi == pytest.approx(ref["hi"][k], abs=0.006)
        assert _num(r[3]) == pytest.approx(ref["p"][k], rel=1e-6)


@needs_r
def test_survival_table_matches_r_survfit(d3, tmp_path):
    res = _run("r_survival_table", d3, time="time", status="event", group="g2")
    ref = _r(tmp_path, d3[["time", "event", "g2"]], """
library(survival)
tt <- signif(median(d$time), 2)
s <- summary(survfit(Surv(time, event) ~ g2, data = d), times = tt)
out <- list(t = tt, surv = s$surv, lo = s$lower, hi = s$upper)
""")
    t = _table(res, "Survival Summary")
    assert t["columns"][1]["name"].endswith(str(ref["t"]))
    rows = {r[0]: r[1] for r in t["data"]}
    for k, lvl in enumerate(("c", "t")):
        assert rows[lvl] == (f"{ref['surv'][k]:.0%} ({ref['lo'][k]:.0%}, {ref['hi'][k]:.0%})")
        assert float(rows[lvl].split("%")[0]) / 100 == pytest.approx(ref["surv"][k], abs=0.005)


@needs_r
def test_cross_table_uses_fisher_when_expected_counts_are_small(d3, tmp_path):
    res = _run("r_cross_table", d3, row="g3", column="cat")
    ref = _r(tmp_path, d3[["g3", "cat"]], "out <- list(p = fisher.test(table(d$g3, d$cat))$p.value)")
    assert _num(_table(res, "Cross-tabulation")["data"][0][6]) == pytest.approx(ref["p"], rel=1e-6)


# ── time series and reliability ──────────────────────────────────────────────
@needs_r
def test_seasonal_decomposition_matches_r_decompose(d3, tmp_path):
    res = _run("seasonal_decomposition", d3, value="ts", time_col="t", period=12)
    ref = _r(tmp_path, d3[["ts"]], """
dc <- decompose(ts(d$ts, frequency = 12))
v <- function(z) { z <- z[is.finite(z)]; mean((z - mean(z))^2) }
tot <- v(d$ts)
out <- list(trend = v(dc$trend) / tot, seasonal = v(dc$seasonal) / tot, resid = v(dc$random) / tot)
""")
    rows = {r[0]: _num(r[1]) for r in _table(res, "Variance shares")["data"]}
    assert rows["Trend"] == pytest.approx(ref["trend"], rel=1e-8)
    assert rows["Seasonal"] == pytest.approx(ref["seasonal"], rel=1e-8)
    assert rows["Residual"] == pytest.approx(ref["resid"], rel=1e-8)


@needs_r
def test_periodogram_matches_r_spec_pgram(d3, tmp_path):
    res = _run("spectral_analysis", d3, value="ts", time_col="t")
    ref = _r(tmp_path, d3[["ts"]], """
s <- spec.pgram(d$ts, taper = 0, detrend = TRUE, fast = FALSE, plot = FALSE)
i <- which.max(s$spec)
k <- s$freq < 0.5  # Fisher's g leaves out the Nyquist ordinate
out <- list(f = s$freq[i], spec = s$spec[i], g = max(s$spec[k]) / sum(s$spec[k]))
""")
    top = _table(res, "Largest spectral peaks")["data"][0]
    assert _num(top[0]) == pytest.approx(ref["f"], abs=1e-4)
    assert _num(top[2]) == pytest.approx(ref["spec"], rel=1e-3)
    g = _num(_table(res, "Fisher's test")["data"][0][0])
    assert g == pytest.approx(ref["g"], rel=1e-6)


@needs_r
def test_life_data_weibull_matches_r_survreg(d3, tmp_path):
    res = _run("life_data", d3, time="time", event="event")
    ref = _r(tmp_path, d3[["time", "event"]], """
library(survival)
w <- survreg(Surv(time, event) ~ 1, data = d, dist = "weibull")
e <- survreg(Surv(time, event) ~ 1, data = d, dist = "exponential")
out <- list(scale = unname(exp(coef(w))), shape = 1 / w$scale, llw = w$loglik[1], lle = e$loglik[1])
""")
    assert _metric(res, "Weibull Parameters", "Scale") == pytest.approx(ref["scale"], rel=1e-4)
    assert _metric(res, "Weibull Parameters", "Shape") == pytest.approx(ref["shape"], rel=1e-4)
    rows = {str(r[0]).rstrip(" ★"): _num(r[1]) for r in _table(res, "Distribution Comparison")["data"]}
    assert rows["Weibull"] == pytest.approx(ref["llw"], rel=1e-6)
    assert rows["Exponential"] == pytest.approx(ref["lle"], rel=1e-6)


@pytest.mark.parametrize("alpha", [0.05, 0.01, 0.10])
def test_posthoc_counts_significance_and_sets_its_intervals_at_the_chosen_alpha(d3, alpha):
    """Alpha sets both the significance count and the interval level (Tukey, against statsmodels)."""
    from statsmodels.stats.multicomp import pairwise_tukeyhsd

    res = _run("posthoc", d3, dv="y", group="g3", method="tukey_hsd", alpha=alpha)
    level = f"{100 * (1 - alpha):g}%"
    tab = _table(res, "Pairwise Comparisons")
    names = [c["name"] for c in tab["columns"]]
    assert f"{level} CI lower" in names and f"{level} CI upper" in names
    ref = pairwise_tukeyhsd(d3.y, d3.g3, alpha=alpha)
    widths = sorted((_num(r[4]) - _num(r[3])) / 2 for r in tab["data"])
    assert widths == pytest.approx(sorted((ref.confint[:, 1] - ref.confint[:, 0]) / 2), rel=1e-6)
    p = [_num(r[2]) for r in tab["data"]]
    n_sig = sum(v < alpha for v in p)
    text = " ".join(str(b.get("content", "")) for b in res["blocks"])
    assert f"{n_sig} comparison(s) significant at α = {alpha:g}" in text
    assert "0.05" not in text or alpha == 0.05


def test_tabulation_multiple_testing_uses_every_group(d3):
    """With three groups, each variable's test is a one-way ANOVA over all three, not a t-test of two."""
    res = _run("tab_multiple_testing", d3, variables=["y", "x", "x2"], group="g3", corrections="holm")
    raw = [_num(r[1]) for r in _table(res, "Uncorrected")["data"][:3]]
    ref = [stats.f_oneway(*[d3.loc[d3.g3 == g, v] for g in ("a", "b", "c")]).pvalue for v in ("y", "x", "x2")]
    assert raw == pytest.approx(ref, rel=1e-6)
    got = [_num(r[2]) for r in _table(res, "Holm")["data"]]
    assert got == pytest.approx(list(multipletests(ref, method="holm")[1]), rel=1e-6)
    assert any("one-way ANOVA" in str(b.get("content", "")) for b in res["blocks"])


def test_tabulation_effect_sizes_compare_every_pair_of_groups(d3):
    res = _run("tab_effect_sizes", d3, group="g3", variables=["y"])
    titles = [b["title"] for b in res["blocks"] if b.get("type") == "table"]
    assert titles == ["Effect Sizes — y (a vs b)", "Effect Sizes — y (a vs c)", "Effect Sizes — y (b vs c)"]
    b, c = d3.y[d3.g3 == "b"], d3.y[d3.g3 == "c"]
    sp = math.sqrt(((len(b) - 1) * b.var() + (len(c) - 1) * c.var()) / (len(b) + len(c) - 2))
    assert _metric(res, "Effect Sizes — y (b vs c)", "Cohen's d") == pytest.approx((b.mean() - c.mean()) / sp, abs=1e-4)
    p = _metric(res, "Effect Sizes — y (b vs c)", "p-value")
    assert p == pytest.approx(stats.ttest_ind(b, c).pvalue, rel=1e-3, abs=1e-4)


@needs_r
@pytest.mark.parametrize("method,adjust", [("bonferroni", "bonferroni"), ("sidak", "sidak"),
                                           ("holm_bonferroni", "bonferroni")])
@pytest.mark.parametrize("alpha", [0.05, 0.01])
def test_posthoc_adjusted_intervals_match_emmeans(d3, tmp_path, method, adjust, alpha):
    """Bonferroni and Šidák intervals are adjusted like their p-values; Holm's are Bonferroni's, as emmeans
    gives them (emmeans changes adjust = "holm" to "bonferroni" for intervals)."""
    res = _run("posthoc", d3, dv="y", group="g3", method=method, alpha=alpha)
    tab = _table(res, "Pairwise Comparisons")
    got = {r[0]: ((_num(r[4]) - _num(r[3])) / 2) for r in tab["data"]}
    ref = _r(tmp_path, d3[["y", "g3"]], f"""
suppressMessages(library(emmeans))
ci <- confint(pairs(emmeans(lm(y ~ g3, data = d), ~ g3), adjust = "{adjust}"), level = {1 - alpha})
out <- as.list(setNames((ci$upper.CL - ci$lower.CL) / 2, as.character(ci$contrast)))
""")
    assert sorted(got.values()) == pytest.approx(sorted(ref.values()), rel=1e-6)


def test_posthoc_paired_bonferroni_intervals_are_adjusted(d3):
    cols = ["w1", "w2", "w3"]
    res = _run("posthoc_repeated", d3, variables=cols, method="bonferroni_paired", alpha=0.05)
    tab = _table(res, "Pairwise Comparisons")
    half = sorted((_num(r[4]) - _num(r[3])) / 2 for r in tab["data"])
    n, m = len(d3), 3
    want = sorted(stats.t.ppf(1 - 0.05 / (2 * m), n - 1) * (d3[a] - d3[b]).std(ddof=1) / math.sqrt(n)
                  for a, b in (("w1", "w2"), ("w1", "w3"), ("w2", "w3")))
    assert half == pytest.approx(want, rel=1e-9)
