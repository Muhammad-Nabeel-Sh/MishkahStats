"""Cross-checks for the most-used analyses: each result is compared with an
independent calculation, R (base, survival, irr, lmtest) when the app computes in
Python, or a hand formula. These move analyses from "experimental" to
"cross-checked" (engine/validation_tiers.py)."""

from __future__ import annotations

import json
import math
import subprocess

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import r_bridge
from analyzer import TEST_REGISTRY

needs_r = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


# ── helpers ──────────────────────────────────────────────────────────────────
def _run(test_id, df, **params):
    res = TEST_REGISTRY[test_id]["run"](df, "ds", **params)
    assert res.get("title") != "Error", res
    return res


def _table(res, title):
    return next(b for b in res["blocks"] if b.get("type") == "table" and str(b.get("title", "")).startswith(title))


def _metric(res, title, row):
    t = _table(res, title)
    for r in t["data"]:
        if str(r[0]).startswith(row):
            return _num(r[1])
    raise KeyError(f"{row} not in {title}: {[r[0] for r in t['data']]}")


def _num(v):
    if isinstance(v, (int, float)):
        return float(v)
    return float(str(v).replace("−", "-").strip().split()[0].strip("[],"))


def _r(tmp_path, df, code):
    """Run R code on data.csv (as `d`) in vanilla R and return its JSON `out`."""
    df.to_csv(tmp_path / "data.csv", index=False)
    script = ('d <- read.csv("data.csv", stringsAsFactors = FALSE)\n' + code +
              '\ncat("RESULT", jsonlite::toJSON(out, digits = NA, auto_unbox = TRUE), "\\n")\n')
    (tmp_path / "a.R").write_text(script, encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "a.R"], cwd=tmp_path, capture_output=True,
                         text=True, timeout=300)
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(next(x for x in run.stdout.splitlines() if x.startswith("RESULT"))[len("RESULT"):])


@pytest.fixture(scope="module")
def df():
    rng = np.random.default_rng(42)
    n = 90
    d = pd.DataFrame({
        "y": np.r_[rng.normal(10, 1, 30), rng.normal(11, 2, 30), rng.normal(12, 3, 30)],
        "g2": np.tile(["c", "t"], 45), "g3": np.repeat(["a", "b", "c"], 30),
        "x": rng.normal(0, 1, n), "r1": rng.integers(1, 4, n),
        "m1": rng.normal(50, 5, n), "time": rng.exponential(10, n), "event": rng.integers(0, 2, n),
        "score": rng.normal(0, 1, n), "dis": rng.integers(0, 2, n), "k": rng.integers(0, 2, n),
    })
    d["r2"] = np.where(rng.random(n) < 0.8, d.r1, rng.integers(1, 4, n))
    d["r3"] = np.where(rng.random(n) < 0.7, d.r1, rng.integers(1, 4, n))
    d["m2"] = d.m1 + rng.normal(1, 2, n)
    d["score"] = d.score + d.dis
    d["y2"] = 2 + 0.5 * d.x + 0.3 * d.x ** 2 + rng.normal(0, 1 + 0.5 * np.abs(d.x), n)
    for i in (1, 2, 3):
        d[f"i{i}"] = d.x + rng.normal(0, 1, n)
    return d


# ── compare groups ───────────────────────────────────────────────────────────
def test_welch_ttest_matches_scipy(df):
    res = _run("welch_ttest", df, dv="y", group="g2")
    ref = stats.ttest_ind(df.y[df.g2 == "c"], df.y[df.g2 == "t"], equal_var=False)
    assert _metric(res, "Welch", "t-statistic") == pytest.approx(ref.statistic, rel=1e-8)
    assert _metric(res, "Welch", "p-value") == pytest.approx(ref.pvalue, rel=1e-6)


def test_one_sample_z_test_matches_the_formula(df):
    res = _run("one_sample_z_test", df, dv="y", mu=10.5, sigma=1.7)
    z = (df.y.mean() - 10.5) / (1.7 / math.sqrt(len(df)))
    assert _metric(res, "One-Sample z", "z-statistic") == pytest.approx(z, rel=1e-10)
    assert _metric(res, "One-Sample z", "p-value") == pytest.approx(2 * stats.norm.sf(abs(z)), rel=1e-8)


def test_tost_matches_the_two_one_sided_tests():
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"v": np.r_[rng.normal(10, 1, 40), rng.normal(10.1, 1, 40)], "g": ["a"] * 40 + ["b"] * 40})
    res = _run("tost_equivalence", d, dv="v", group="g", delta=0.8, alpha=0.05)
    a, b = d.v[d.g == "a"], d.v[d.g == "b"]
    # Each one-sided test as an ordinary t-test against a shifted null.
    lower = stats.ttest_ind(a + 0.8, b, alternative="greater")
    upper = stats.ttest_ind(a - 0.8, b, alternative="less")
    assert _metric(res, "TOST Equivalence", "p lower") == pytest.approx(lower.pvalue, rel=1e-8)
    assert _metric(res, "TOST Equivalence", "p upper") == pytest.approx(upper.pvalue, rel=1e-8)
    assert max(lower.pvalue, upper.pvalue) < 0.05  # clearly equivalent data are found equivalent


@needs_r
def test_tukey_hsd_matches_r(df, tmp_path):
    res = _run("posthoc", df, dv="y", group="g3", method="tukey_hsd")
    ref = _r(tmp_path, df, 't <- TukeyHSD(aov(y ~ g3, data = d))$g3\nout <- list(diff = t[, "diff"], p = t[, "p adj"])')
    rows = _table(res, "Pairwise Comparisons")["data"]
    got = {r[0]: r for r in rows}
    # R reports b - a; the app a - b.
    for k, (pair) in enumerate(["b-a", "c-a", "c-b"]):
        hi, lo = pair.split("-")
        r = got[f"{lo} vs {hi}"]
        assert -_num(r[1]) == pytest.approx(ref["diff"][k], rel=1e-8)
        assert _num(r[2]) == pytest.approx(ref["p"][k], rel=1e-4, abs=1e-6)


# ── agreement and reliability ────────────────────────────────────────────────
def test_cohens_kappa_matches_the_formula(df):
    res = _run("cohens_kappa", df, col1="r1", col2="r2")
    t = pd.crosstab(df.r1, df.r2).to_numpy(float)
    n = t.sum()
    po, pe = np.trace(t) / n, (t.sum(0) * t.sum(1)).sum() / n ** 2
    assert _metric(res, "Cohen", "κ") == pytest.approx((po - pe) / (1 - pe), rel=1e-10)


@needs_r
def test_weighted_kappa_matches_irr(df, tmp_path):
    res = _run("weighted_kappa", df, col1="r1", col2="r2")
    ref = _r(tmp_path, df, 'out <- list(k = irr::kappa2(d[, c("r1", "r2")], weight = "squared")$value)')
    assert _metric(res, "Weighted Kappa", "Weighted κ") == pytest.approx(ref["k"], rel=1e-8)


@needs_r
def test_fleiss_kappa_and_its_z_match_irr(tmp_path):
    from datasets import DatasetManager
    import tempfile

    m = DatasetManager(data_dir=tempfile.mkdtemp())
    d = m.get_df("psych_diagnoses")
    cols = [f"rater{i}" for i in range(1, 7)]
    res = _run("fleiss_kappa", d, variables=cols)
    ref = _r(tmp_path, d, 'f <- irr::kappam.fleiss(d)\nout <- list(k = f$value, z = f$statistic)')
    assert _metric(res, "Fleiss", "κ") == pytest.approx(ref["k"], rel=1e-8)
    assert _metric(res, "Fleiss", "z") == pytest.approx(ref["z"], rel=1e-6)
    assert ref["k"] == pytest.approx(0.430, abs=5e-4)  # Fleiss (1971), as printed


@needs_r
def test_icc_matches_irr(df, tmp_path):
    res = _run("icc", df, variables=["i1", "i2", "i3"], icc_type="ICC(1,1)")
    ref = _r(tmp_path, df, 'i <- irr::icc(d[, c("i1", "i2", "i3")], model = "oneway", type = "consistency", unit = "single")\n'
                           'out <- list(v = i$value, f = i$Fvalue)')
    assert _metric(res, "Intraclass", "ICC(1,1)") == pytest.approx(ref["v"], rel=1e-8)
    assert _metric(res, "Intraclass", "F") == pytest.approx(ref["f"], rel=1e-8)


def test_cronbach_alpha_matches_the_formula(df):
    res = _run("r_reliability", df, variables=["i1", "i2", "i3"])
    items = df[["i1", "i2", "i3"]]
    k = items.shape[1]
    alpha = k / (k - 1) * (1 - items.var(ddof=1).sum() / items.sum(axis=1).var(ddof=1))
    assert _metric(res, "Reliability", "Cronbach") == pytest.approx(alpha, abs=5e-4)  # shown to 3 dp
    r = items.corr().to_numpy()
    rbar = (r.sum() - k) / (k * (k - 1))
    assert _metric(res, "Reliability", "Standardized") == pytest.approx(k * rbar / (1 + (k - 1) * rbar), abs=5e-4)


def test_bland_altman_matches_the_formula(df):
    res = _run("bland_altman", df, col1="m1", col2="m2")
    d = df.m1 - df.m2
    sd = d.std(ddof=1)
    assert _metric(res, "Bland-Altman", "Mean difference") == pytest.approx(d.mean(), rel=1e-10)
    assert _metric(res, "Bland-Altman", "Upper LoA") == pytest.approx(d.mean() + 1.96 * sd, rel=1e-6)
    assert _metric(res, "Bland-Altman", "Lower LoA") == pytest.approx(d.mean() - 1.96 * sd, rel=1e-6)


# ── survival ─────────────────────────────────────────────────────────────────
@needs_r
def test_kaplan_meier_and_log_rank_match_survival(df, tmp_path):
    km = _run("kaplan_meier", df, time_col="time", event_col="event", group="g2")
    lr = _run("log_rank", df, time_col="time", event_col="event", group="g2")
    ref = _r(tmp_path, df, 'library(survival)\nf <- survfit(Surv(time, event) ~ g2, data = d)\n'
                           's <- survdiff(Surv(time, event) ~ g2, data = d)\n'
                           'out <- list(med = unname(summary(f)$table[, "median"]), chisq = s$chisq)')
    assert _metric(km, "Survival Summary", "Median survival (c)") == pytest.approx(ref["med"][0], abs=0.005)  # shown to 2 dp
    assert _metric(km, "Survival Summary", "Median survival (t)") == pytest.approx(ref["med"][1], abs=0.005)
    assert _metric(lr, "Log-Rank", "χ²") == pytest.approx(ref["chisq"], rel=1e-6)


@needs_r
def test_cox_regression_matches_coxph(df, tmp_path):
    res = _run("cox_regression", df, time_col="time", event_col="event", predictor="x")
    ref = _r(tmp_path, df, 'library(survival)\nf <- coxph(Surv(time, event) ~ x, data = d, ties = "efron")\n'
                           'out <- list(b = unname(coef(f)), lr = unname(2 * diff(f$loglik)))')
    assert _metric(res, "Cox", "β (x)") == pytest.approx(ref["b"], rel=1e-5)
    assert _metric(res, "Cox", "LR χ²") == pytest.approx(ref["lr"], rel=1e-5)


# ── diagnosis and prediction ─────────────────────────────────────────────────
def test_roc_auc_equals_the_mann_whitney_probability(df):
    res = _run("roc_curve", df, dv="dis", score="score")
    pos, neg = df.score[df.dis == 1].to_numpy(), df.score[df.dis == 0].to_numpy()
    auc = (pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()
    assert _metric(res, "ROC Curve", "AUC") == pytest.approx(auc, rel=1e-10)


def test_sensitivity_and_specificity_match_the_counts(df):
    res = _run("sensitivity_specificity", df, col1="dis", col2="k")
    tp = ((df.dis == 1) & (df.k == 1)).sum()
    fn = ((df.dis == 1) & (df.k == 0)).sum()
    tn = ((df.dis == 0) & (df.k == 0)).sum()
    fp = ((df.dis == 0) & (df.k == 1)).sum()
    sens, spec = _metric(res, "Diagnostic Accuracy", "Sensitivity"), _metric(res, "Diagnostic Accuracy", "Specificity")
    # Either column order may be the reference; the pair must match one of them exactly.
    assert (sens, spec) in [(pytest.approx(tp / (tp + fn)), pytest.approx(tn / (tn + fp))),
                            (pytest.approx(tp / (tp + fp)), pytest.approx(tn / (tn + fn)))]


def test_binomial_test_matches_scipy(df):
    res = _run("binomial_test", df, dv="k", p0=0.4)
    x, n = int(df.k.sum()), len(df)
    ref = stats.binomtest(x, n, 0.4)
    assert _metric(res, "Binomial Test", "Exact p-value") == pytest.approx(ref.pvalue, rel=1e-8)
    assert _metric(res, "Binomial Test", "95% CI lower") == pytest.approx(ref.proportion_ci().low, rel=1e-6)


# ── regression and diagnostics ───────────────────────────────────────────────
def test_polynomial_regression_matches_numpy(df):
    res = _run("polynomial_regression", df, dv="y2", predictor="x", degree="2")
    c2, c1, c0 = np.polyfit(df.x, df.y2, 2)
    rows = {r[0]: _num(r[1]) for r in _table(res, "Polynomial Regression")["data"]}
    assert rows["x^2"] == pytest.approx(c2, rel=1e-8)
    assert rows["x^1"] == pytest.approx(c1, rel=1e-8)
    assert rows["(Intercept)"] == pytest.approx(c0, rel=1e-8)


@needs_r
def test_breusch_pagan_matches_lmtest(df, tmp_path):
    res = _run("breusch_pagan", df, dv="y2", predictors=["x"])
    ref = _r(tmp_path, df, 'b <- lmtest::bptest(lm(y2 ~ x, data = d))\nout <- list(s = unname(b$statistic), p = b$p.value)')
    assert _metric(res, "Breusch-Pagan", "LM") == pytest.approx(ref["s"], rel=1e-6)
    assert _metric(res, "Breusch-Pagan", "LM p-value") == pytest.approx(ref["p"], rel=1e-6)


def test_pca_eigenvalues_are_those_of_the_correlation_matrix(df):
    res = _run("pca", df, variables=["i1", "i2", "i3"])
    ev = np.sort(np.linalg.eigvalsh(np.corrcoef(df[["i1", "i2", "i3"]].to_numpy().T)))[::-1]
    got = [_num(r[1]) for r in _table(res, "Eigenvalues")["data"]]
    assert got == pytest.approx(list(ev), rel=1e-8)
    assert sum(got) == pytest.approx(3.0, rel=1e-10)
    # Biplot (backlog C-18): each arrow points along the variable's PC1/PC2 loadings,
    # i.e. its correlations with the first two component scores.
    fig = next(b for b in res["blocks"] if b.get("type") == "figure" and b.get("title") == "Biplot")
    spec = fig["plotly"]
    arrows = [a for a in spec["layout"]["annotations"] if a.get("showarrow")]
    z = (df[["i1", "i2", "i3"]] - df[["i1", "i2", "i3"]].mean()) / df[["i1", "i2", "i3"]].std(ddof=0)
    _, vecs = np.linalg.eigh(np.corrcoef(z.to_numpy().T))
    pcs = z.to_numpy() @ vecs[:, ::-1][:, :2]
    load = {r[0]: (_num(r[1]), _num(r[2])) for r in _table(res, "Component Loadings")["data"]}
    k = arrows[0]["x"] / load["i1"][0]
    for a, col in zip(arrows, ["i1", "i2", "i3"]):
        assert (a["x"], a["y"]) == pytest.approx((k * load[col][0], k * load[col][1]), rel=1e-3, abs=1e-3)
        # Loadings are the correlations with the component scores (sign is arbitrary).
        r = [abs(np.corrcoef(df[col], pcs[:, c])[0, 1]) for c in (0, 1)]
        assert (abs(load[col][0]), abs(load[col][1])) == pytest.approx(r, abs=1e-4)


# ── description ──────────────────────────────────────────────────────────────
def test_descriptives_by_group_match_pandas(df):
    res = _run("explore_summary_by_group", df, variables=["y"], group="g3")
    g = df.groupby("g3").y
    rows = {r[0]: r for r in _table(res, "Descriptives by Group")["data"]}
    for lvl in ("a", "b", "c"):
        assert _num(rows[lvl][4]) == pytest.approx(g.mean()[lvl], rel=1e-10)
        assert _num(rows[lvl][5]) == pytest.approx(g.std()[lvl], rel=1e-10)
        se = g.std()[lvl] / math.sqrt(g.count()[lvl])
        assert _num(rows[lvl][9]) == pytest.approx(g.mean()[lvl] - stats.t.ppf(0.975, g.count()[lvl] - 1) * se,
                                                  rel=1e-8)


def test_frequencies_and_crosstab_match_pandas(df):
    fr = _run("explore_frequencies", df, variables=["g3"])
    counts = df.g3.value_counts()
    rows = {r[0]: r for r in _table(fr, "Frequencies")["data"]}
    for lvl in counts.index:
        assert _num(rows[lvl][1]) == pytest.approx(counts[lvl])
    ct = _run("explore_crosstab", df, row="g2", column="g3")
    tab = pd.crosstab(df.g2, df.g3)
    for r in _table(ct, "Crosstabulation")["data"]:
        if str(r[0]) in tab.index and str(r[1]) in tab.columns:
            assert int(str(r[2]).split("|")[0]) == pytest.approx(tab.loc[r[0], r[1]])

# ════════════════════════════════════════════════════════════════════════════
# Batch 2
# ════════════════════════════════════════════════════════════════════════════
def _pairs(x, y):
    """Concordant, discordant, ties only in x, ties only in y (over all pairs)."""
    x, y = np.asarray(x), np.asarray(y)
    dx = np.sign(x[:, None] - x[None, :])
    dy = np.sign(y[:, None] - y[None, :])
    iu = np.triu_indices(len(x), 1)
    dx, dy = dx[iu], dy[iu]
    return ((dx * dy) > 0).sum(), ((dx * dy) < 0).sum(), ((dx == 0) & (dy != 0)).sum(), ((dy == 0) & (dx != 0)).sum()


@pytest.fixture(scope="module")
def ordinal(df):
    rng = np.random.default_rng(9)
    d = df.copy()
    d["o1"] = pd.cut(d.x, 3, labels=False)
    d["o2"] = pd.cut(d.x + rng.normal(0, 1, len(d)), 4, labels=False)
    return d


def test_goodman_kruskal_gamma_matches_pair_counts(ordinal):
    res = _run("r_goodman_kruskal_gamma", ordinal, x="o1", y="o2")
    c, d, *_ = _pairs(ordinal.o1, ordinal.o2)
    assert _metric(res, "Goodman", "Estimate") == pytest.approx((c - d) / (c + d), rel=1e-10)


def test_kendall_tau_c_matches_pair_counts(ordinal):
    res = _run("r_kendall_tau_c", ordinal, x="o1", y="o2")
    c, d, *_ = _pairs(ordinal.o1, ordinal.o2)
    n, m = len(ordinal), min(ordinal.o1.nunique(), ordinal.o2.nunique())
    assert _metric(res, "Kendall", "Estimate") == pytest.approx(2 * m * (c - d) / (n ** 2 * (m - 1)), rel=1e-10)


def test_somers_d_matches_pair_counts(ordinal):
    res = _run("r_somers_d", ordinal, x="o1", y="o2", direction="row")
    c, d, tx, ty = _pairs(ordinal.o1, ordinal.o2)
    # D(row | col) and D(col | row): one of the two, depending on which variable is dependent.
    candidates = [(c - d) / (c + d + tx), (c - d) / (c + d + ty)]
    got = _metric(res, "Somers", "Estimate")
    assert any(got == pytest.approx(v, rel=1e-10) for v in candidates)


def test_yule_q_matches_the_formula(df):
    res = _run("r_yule_q", df, row="dis", col="k")
    t = pd.crosstab(df.dis, df.k).to_numpy(float)
    a, b, c, d = t[0, 0], t[0, 1], t[1, 0], t[1, 1]
    assert _metric(res, "Yule", "Estimate") == pytest.approx((a * d - b * c) / (a * d + b * c), rel=1e-10)


def test_cochran_armitage_matches_the_formula():
    rng = np.random.default_rng(4)
    dose = np.repeat([0, 1, 2, 3], 40)
    y = (rng.random(160) < 0.2 + 0.1 * dose).astype(int)
    res = _run("cochran_armitage", pd.DataFrame({"dose": dose, "y": y}), exposure="dose", outcome="y")
    n_i = np.bincount(dose).astype(float)
    x_i = np.bincount(dose, weights=y)
    N, p = n_i.sum(), y.mean()
    s = np.arange(4)
    T = (s * (x_i - n_i * p)).sum()
    var = p * (1 - p) * ((n_i * s ** 2).sum() - (n_i * s).sum() ** 2 / N)
    z = T / math.sqrt(var)
    assert abs(_metric(res, "Cochran–Armitage", "Trend statistic")) == pytest.approx(abs(z), rel=1e-3)
    assert _metric(res, "Cochran–Armitage", "p-value") == pytest.approx(2 * stats.norm.sf(abs(z)), rel=1e-3)


def test_yuen_trimmed_t_matches_scipy(df):
    res = _run("yuen_ttest", df, dv="y", group="g2", trim=0.2)
    ref = stats.ttest_ind(df.y[df.g2 == "c"], df.y[df.g2 == "t"], equal_var=False, trim=0.2)
    assert _metric(res, "Yuen", "t (Yuen)") == pytest.approx(ref.statistic, rel=1e-8)
    assert _metric(res, "Yuen", "p-value") == pytest.approx(ref.pvalue, rel=1e-6)


def test_alexander_govern_matches_scipy(df):
    res = _run("r_alexander_govern", df, dv="y", group="g3")
    ref = stats.alexandergovern(*[df.y[df.g3 == g] for g in ("a", "b", "c")])
    assert _metric(res, "Non-parametric", "A statistic") == pytest.approx(ref.statistic, rel=1e-6)
    assert _metric(res, "Non-parametric", "p-value") == pytest.approx(ref.pvalue, rel=1e-5)


def test_brown_forsythe_anova_matches_the_formula(df):
    res = _run("r_brown_forsythe_anova", df, dv="y", group="g3")
    groups = [df.y[df.g3 == g].to_numpy() for g in ("a", "b", "c")]
    N = sum(len(g) for g in groups)
    grand = np.concatenate(groups).mean()
    num_ = sum(len(g) * (g.mean() - grand) ** 2 for g in groups)
    w = [(1 - len(g) / N) * g.var(ddof=1) for g in groups]
    F = num_ / sum(w)
    c = np.array(w) / sum(w)
    df2 = 1 / sum(ci ** 2 / (len(g) - 1) for ci, g in zip(c, groups))
    assert _metric(res, "Non-parametric", "F statistic") == pytest.approx(F, rel=1e-8)
    assert _metric(res, "Non-parametric", "df (denominator)") == pytest.approx(df2, rel=1e-8)


def test_van_der_waerden_matches_the_formula(df):
    res = _run("r_van_der_waerden", df, dv="y", group="g3")
    r = stats.rankdata(df.y)
    A = stats.norm.ppf(r / (len(df) + 1))
    s2 = (A ** 2).sum() / (len(df) - 1)
    T = sum((df.g3 == g).sum() * A[(df.g3 == g).to_numpy()].mean() ** 2 for g in ("a", "b", "c")) / s2
    assert _metric(res, "Non-parametric", "χ² statistic") == pytest.approx(T, rel=1e-8)


def test_k_group_effect_sizes_match_the_formulas(df):
    res = _run("effect_size_generalized_eta", df, dv="y", group="g3")
    groups = [df.y[df.g3 == g].to_numpy() for g in ("a", "b", "c")]
    grand = df.y.mean()
    ssb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups)
    sst = ((df.y - grand) ** 2).sum()
    msw = (sst - ssb) / (len(df) - 3)
    rows = {str(r[0]): _num(r[1]) for r in _table(res, "Omnibus effect sizes")["data"]}
    eta = next(v for k_, v in rows.items() if k_.startswith("Eta"))
    omega = next(v for k_, v in rows.items() if k_.startswith("Omega"))
    assert eta == pytest.approx(ssb / sst, rel=1e-10)
    assert omega == pytest.approx((ssb - 2 * msw) / (sst + msw), rel=1e-10)
    h = stats.kruskal(*groups).statistic
    assert _metric(_run("rank_epsilon_squared", df, dv="y", group="g3"), "Kruskal", "ε²") == pytest.approx(
        h / (len(df) - 1), rel=1e-10)


def test_q_values_bh_column_matches_statsmodels():
    from statsmodels.stats.multitest import multipletests

    p = np.random.default_rng(6).uniform(0, 1, 40) ** 2
    res = _run("q_values", pd.DataFrame({"p": p}), p_values="p")
    t = _table(res, "p-values, q-values")
    bh = multipletests(p, method="fdr_bh")[1]
    got = [_num(r[3]) for r in t["data"]]
    assert got == pytest.approx(list(bh), rel=1e-8)


def test_gwet_ac1_matches_the_formula(df):
    res = _run("gwets_ac1", df, col1="r1", col2="r2")
    cats = sorted(set(df.r1) | set(df.r2))
    q = len(cats)
    po = (df.r1 == df.r2).mean()
    pi = np.array([((df.r1 == c).mean() + (df.r2 == c).mean()) / 2 for c in cats])
    pe = (pi * (1 - pi)).sum() / (q - 1)
    assert _metric(res, "Gwet", "AC1") == pytest.approx((po - pe) / (1 - pe), rel=1e-10)


@needs_r
@pytest.mark.parametrize("level", ["Nominal", "Ordinal", "Interval"])
def test_krippendorff_alpha_matches_irr(df, tmp_path, level):
    d = df[["r1", "r2", "r3"]].copy().astype(float)
    d = d.replace(3, 10)  # uneven spacing: the interval metric must use the values themselves
    # A few missing ratings: irr::kripp.alpha weights units correctly only then (with no
    # missing values it uses 1 instead of 1/(m_u - 1) for three or more raters).
    d.iloc[::7, 2] = np.nan
    res = _run("krippendorff_alpha", d, variables=["r1", "r2", "r3"], level=level)
    ref = _r(tmp_path, d, 'm <- t(as.matrix(d[, c("r1", "r2", "r3")]))\n'
                          f'out <- list(a = irr::kripp.alpha(m, method = "{level.lower()}")$value)')
    assert _metric(res, "Krippendorff", "α") == pytest.approx(ref["a"], rel=1e-8)


def test_paired_tost_matches_two_one_sided_tests(df):
    rng = np.random.default_rng(8)
    d = pd.DataFrame({"a": rng.normal(5, 1, 50)})
    d["b"] = d.a + rng.normal(0.1, 0.5, 50)
    res = _run("r_tost_paired", d, x="a", y="b", low=-0.5, high=0.5)
    diff = d.a - d.b
    lower = stats.ttest_1samp(diff, -0.5, alternative="greater").pvalue
    upper = stats.ttest_1samp(diff, 0.5, alternative="less").pvalue
    assert _metric(res, "Equivalence test", "TOST p") == pytest.approx(max(lower, upper), rel=1e-6)


@needs_r
def test_robust_regression_matches_mass_rlm(df, tmp_path):
    res = _run("robust_regression", df, dv="y2", predictors=["x"], norm="huber")
    ref = _r(tmp_path, df, 'f <- MASS::rlm(y2 ~ x, data = d, psi = MASS::psi.huber)\nout <- list(b = unname(coef(f)))')
    rows = {r[0]: _num(r[1]) for r in _table(res, "Robust")["data"]}
    assert rows["const"] == pytest.approx(ref["b"][0], rel=2e-3)
    assert rows["x"] == pytest.approx(ref["b"][1], rel=2e-3)


def test_prediction_interval_matches_statsmodels(df):
    import statsmodels.api as sm

    res = _run("prediction_interval", df, dv="y2", x_col="x")
    fit = sm.OLS(df.y2, sm.add_constant(df.x)).fit()
    pi = fit.get_prediction(sm.add_constant(df.x)).summary_frame(alpha=0.05)
    row = _table(res, "Prediction Intervals")["data"][0]
    assert _num(row[3]) == pytest.approx(pi.obs_ci_lower.iloc[0], rel=1e-8)
    assert _num(row[4]) == pytest.approx(pi.obs_ci_upper.iloc[0], rel=1e-8)


@needs_r
def test_mixed_anova_matches_r_aov(tmp_path):
    rng = np.random.default_rng(12)
    n = 24
    g = np.repeat(["a", "b", "c"], 8)
    base = rng.normal(0, 1, n) + (g == "b") * 0.8
    w = pd.DataFrame({"g": g, "t1": base + rng.normal(0, 1, n), "t2": base + 0.5 + rng.normal(0, 1, n),
                      "t3": base + 1.0 + (g == "c") * 0.7 + rng.normal(0, 1, n)})
    res = _run("mixed_anova", w, group="g", within_vars=["t1", "t2", "t3"])
    ref = _r(tmp_path, w, 'd$id <- factor(seq_len(nrow(d)))\n'
                          'l <- reshape(d, direction = "long", varying = c("t1", "t2", "t3"), v.names = "y",\n'
                          '             timevar = "time", idvar = "id")\n'
                          'l$time <- factor(l$time); l$g <- factor(l$g)\n'
                          's <- summary(aov(y ~ g * time + Error(id / time), data = l))\n'
                          'b <- s[["Error: id"]][[1]]; wi <- s[["Error: id:time"]][[1]]\n'
                          'out <- list(fg = b[["F value"]][1], ft = wi[["F value"]][1], fgt = wi[["F value"]][2])')
    rows = {str(r[0]): r for r in _table(res, "Mixed ANOVA")["data"]}
    assert _num(rows["g (between)"][4]) == pytest.approx(ref["fg"], rel=1e-8)
    within = next(v for k_, v in rows.items() if k_.startswith("Within ("))
    assert _num(within[4]) == pytest.approx(ref["ft"], rel=1e-8)
    assert _num(rows["g × within"][4]) == pytest.approx(ref["fgt"], rel=1e-8)


def test_nelson_aalen_matches_the_hand_cumulative_hazard(df):
    res = _run("nelson_aalen", df, time_col="time", event_col="event", group="g2")
    rows = _table(res, "Nelson–Aalen")["data"]
    for lvl in ("c", "t"):
        sub = df[df.g2 == lvl]
        times = np.sort(sub.time[sub.event == 1].unique())[:20]
        H = np.cumsum([((sub.time == t) & (sub.event == 1)).sum() / (sub.time >= t).sum() for t in times])
        got = [_num(r[5]) for r in rows if r[0] == lvl]
        assert got == pytest.approx(list(np.round(H, 4)), abs=1e-4)


@needs_r
def test_rmst_matches_the_area_under_kaplan_meier(df, tmp_path):
    res = _run("r_rmst", df, time="time", status="event", arm="g2")
    from statsmodels.duration.survfunc import SurvfuncRight

    tau = min(df.time[df.g2 == g].max() for g in ("c", "t"))
    rows = {r[0]: _num(r[1]) for r in _table(res, "Restricted mean survival")["data"]}
    for lvl in ("c", "t"):
        sub = df[df.g2 == lvl]
        sf = SurvfuncRight(sub.time, sub.event)
        t = np.r_[0, sf.surv_times[sf.surv_times <= tau], tau]
        s = np.r_[1, sf.surv_prob[sf.surv_times <= tau]]
        area = float((np.diff(t) * s).sum())
        assert rows[lvl] == pytest.approx(area, abs=0.006)  # shown to 2 dp
