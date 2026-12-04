"""Cross-checks, batch 5: measurement systems and designed experiments, equivalence
and partial AUC, causal estimates, multivariate and factor models, curve fitting,
clustering, bootstrap, survival extras and the Explore tables. Each result is
compared with R (survival, psych/stats::factanal, cmprsk, stats::nls, hclust,
kmeans) or statsmodels/scipy/scikit-learn, or with the textbook formula."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, stats

from tests_auto.test_cross_checks_common import _metric, _num, _r, _run, _table, needs_r


@pytest.fixture(scope="module")
def d5():
    rng = np.random.default_rng(21)
    n = 120
    d = pd.DataFrame({
        "x": rng.normal(0, 1, n), "x2": rng.normal(0, 1, n),
        "g2": np.repeat(["c", "t"], 60), "g3": np.tile(["a", "b", "c"], 40),
        "time": rng.exponential(10, n), "status": rng.integers(0, 3, n),
        "out": rng.integers(0, 2, n),
    })
    d["event"] = (d.status > 0).astype(int)
    d["m1"] = d.x + d.out
    d["y"] = 2 + 0.8 * d.x + 0.5 * (d.g2 == "t") + rng.normal(0, 1, n)
    d["y2"] = 1 + 0.4 * d.x + 0.3 * (d.g2 == "t") + rng.normal(0, 1, n)
    d["period"] = np.tile([0, 1], 60)
    d["did_y"] = 5 + 1 * (d.g2 == "t") + 0.5 * d.period + 0.8 * (d.g2 == "t") * d.period + rng.normal(0, 1, n)
    d["trt"] = (rng.random(n) < 1 / (1 + np.exp(-d.x))).astype(int)
    d["yo"] = 1 + d.x + 0.7 * d.trt + rng.normal(0, 1, n)
    d["w1"] = rng.normal(5, 1, n)
    for i in range(1, 5):
        d[f"f{i}"] = d.x * (0.9 - 0.1 * i) + rng.normal(0, 0.6, n)
    for i in range(5, 7):
        d[f"f{i}"] = d.x2 * 0.8 + rng.normal(0, 0.6, n)
    d["xd"] = np.linspace(0.1, 10, n)
    d["yd"] = 5 * np.exp(-0.3 * d.xd) + rng.normal(0, 0.1, n)
    d["dose"] = np.tile(np.logspace(-2, 2, 12), 10)
    d["resp"] = 10 + (90 - 10) / (1 + (d.dose / 1.5) ** 1.2) + rng.normal(0, 2, n)
    d.loc[[4, 9], "x2"] = np.nan
    return d


FAC = ["f1", "f2", "f3", "f4", "f5", "f6"]


# ── measurement systems and designed experiments ─────────────────────────────
def test_gage_rr_matches_the_crossed_anova_components():
    rng = np.random.default_rng(4)
    parts = np.repeat(np.arange(10), 9)
    ops = np.tile(np.repeat(["A", "B", "C"], 3), 10)
    meas = 50 + rng.normal(0, 2, 10)[parts] + np.array([{"A": 0, "B": 0.4, "C": -0.3}[o] for o in ops]) \
        + rng.normal(0, 0.5, 90)
    d = pd.DataFrame({"part": parts, "op": ops, "meas": meas})
    res = _run("quality_gage_rr", d, part="part", operator="op", measurement="meas")
    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    a = sm.stats.anova_lm(ols("meas ~ C(part) * C(op)", d).fit())
    ms = a["sum_sq"] / a["df"]
    p, o, r = 10, 3, 3
    rep = ms["Residual"]
    inter = max((ms["C(part):C(op)"] - rep) / r, 0)
    oper = max((ms["C(op)"] - ms["C(part):C(op)"]) / (p * r), 0)
    part = max((ms["C(part)"] - ms["C(part):C(op)"]) / (o * r), 0)
    rows = {row[0]: _num(row[1]) for row in _table(res, "Gage R&R")["data"]}
    assert rows["Repeatability"] == pytest.approx(rep, rel=1e-8)
    assert rows["Reproducibility"] == pytest.approx(oper, rel=1e-8)
    assert rows["Interaction"] == pytest.approx(inter, rel=1e-8)
    assert rows["Part-to-part"] == pytest.approx(part, rel=1e-8)
    assert rows["Total GRR"] == pytest.approx(rep + oper + inter, rel=1e-8)


def test_gage_linearity_regresses_bias_on_the_reference():
    rng = np.random.default_rng(6)
    ref = np.repeat([2.0, 4, 6, 8, 10], 12)
    d = pd.DataFrame({"ref": ref, "meas": ref + 0.7 - 0.13 * ref + rng.normal(0, 0.3, 60)})
    res = _run("quality_gage_linearity", d, reference="ref", measurement="meas")
    lr = stats.linregress(d.ref, d.meas - d.ref)
    t = "Linearity & bias"
    assert _metric(res, t, "Slope") == pytest.approx(lr.slope, rel=1e-8)
    assert _metric(res, t, "Intercept") == pytest.approx(lr.intercept, rel=1e-8)
    assert _metric(res, t, "Mean bias") == pytest.approx((d.meas - d.ref).mean(), rel=1e-8)


def test_attribute_agreement_kappas_match_sklearn():
    from sklearn.metrics import cohen_kappa_score

    rng = np.random.default_rng(8)
    std = rng.integers(0, 2, 30)
    d = pd.DataFrame({"item": np.arange(30), "std": std})
    for a in ("A1", "A2", "A3"):
        d[a] = np.where(rng.random(30) < 0.85, std, 1 - std)
    res = _run("quality_attribute_agreement", d, item="item", appraisers=["A1", "A2", "A3"], standard="std")
    for r in _table(res, "Appraiser agreement")["data"]:
        assert _num(r[3]) == pytest.approx(cohen_kappa_score(d[r[0]], d[r[1]]), rel=1e-10)
        assert _num(r[2]) == pytest.approx((d[r[0]] == d[r[1]]).mean())
    for r in _table(res, "Agreement with standard")["data"]:
        assert _num(r[2]) == pytest.approx(cohen_kappa_score(d[r[0]], d["std"]), rel=1e-10)


def test_taguchi_signal_to_noise_ratios():
    l9 = np.array([[1, 1, 1, 1], [1, 2, 2, 2], [1, 3, 3, 3], [2, 1, 2, 3], [2, 2, 3, 1], [2, 3, 1, 2],
                   [3, 1, 3, 2], [3, 2, 1, 3], [3, 3, 2, 1]])
    rng = np.random.default_rng(2)
    d = pd.DataFrame(l9, columns=["A", "B", "C", "D"])
    for r in ("r1", "r2", "r3"):
        d[r] = 20 + 2 * d.A - d.B + rng.normal(0, 0.5, 9)
    y = d[["r1", "r2", "r3"]].to_numpy()
    sn = {"larger": -10 * np.log10((1 / y ** 2).mean(1)), "smaller": -10 * np.log10((y ** 2).mean(1)),
          "nominal": 10 * np.log10(y.mean(1) ** 2 / y.var(1, ddof=1))}
    for kind, ref in sn.items():
        res = _run("taguchi_analysis", d, factors=["A", "B", "C", "D"], responses=["r1", "r2", "r3"], sn=kind)
        got = [_num(r[5]) for r in _table(res, "Runs")["data"]]
        assert got == pytest.approx(list(ref), rel=1e-10)
        delta = {r[0]: _num(r[4]) for r in _table(res, "Response Table for S/N")["data"]}
        lv = pd.Series(ref).groupby(d.A).mean()
        assert delta["A"] == pytest.approx(lv.max() - lv.min(), rel=1e-10)


def test_response_surface_matches_statsmodels():
    import statsmodels.formula.api as smf

    rng = np.random.default_rng(9)
    a = np.array([-1, 1, -1, 1, -1.414, 1.414, 0, 0, 0, 0, 0, 0, 0])
    b = np.array([-1, -1, 1, 1, 0, 0, -1.414, 1.414, 0, 0, 0, 0, 0])
    y = 80 + 2 * a + 3 * b - 2.5 * a * a - 1.5 * b * b + a * b + rng.normal(0, 0.5, 13)
    d = pd.DataFrame({"A": a, "B": b, "y": y})
    res = _run("quality_rsm", d, response="y", factors=["A", "B"])
    fit = smf.ols("y ~ A + B + A:B + I(A**2) + I(B**2)", d).fit()
    got = {r[0]: _num(r[1]) for r in _table(res, "Model coefficients")["data"]}
    assert got["A"] == pytest.approx(fit.params["A"], rel=1e-8)
    assert got["A:B"] == pytest.approx(fit.params["A:B"], rel=1e-8)
    assert got["I(B ** 2)"] == pytest.approx(fit.params["I(B ** 2)"], rel=1e-8)
    # Stationary point: solve the gradient of the fitted quadratic.
    bb = fit.params
    H = np.array([[2 * bb["I(A ** 2)"], bb["A:B"]], [bb["A:B"], 2 * bb["I(B ** 2)"]]])
    xs = np.linalg.solve(H, -np.array([bb["A"], bb["B"]]))
    text = next(b["content"] for b in res["blocks"] if "Stationary point" in str(b.get("content")))
    assert float(text.split("A = ")[1].split(",")[0]) == pytest.approx(xs[0], abs=6e-4)


# ── equivalence, ROC ─────────────────────────────────────────────────────────
@needs_r
def test_tost_for_two_proportions_matches_the_wald_formulas():
    res = _run("r_tost_prop", pd.DataFrame({"z": [0]}), prop1=0.4, prop2=0.45, n1=100, n2=120, low=-0.1, high=0.1)
    se = math.sqrt(0.4 * 0.6 / 100 + 0.45 * 0.55 / 120)
    dd = -0.05
    p_lo, p_hi = stats.norm.sf((dd + 0.1) / se), stats.norm.cdf((dd - 0.1) / se)
    t = "Equivalence test"
    assert _metric(res, t, "TOST p") == pytest.approx(max(p_lo, p_hi), rel=1e-6)
    assert _metric(res, t, "NHST p") == pytest.approx(2 * stats.norm.sf(abs(dd) / se), rel=1e-6)


def _roc(y, s):
    thr = np.r_[np.inf, np.sort(np.unique(s))[::-1]]
    tpr = np.array([(s[y == 1] >= c).mean() for c in thr])
    fpr = np.array([(s[y == 0] >= c).mean() for c in thr])
    return fpr, tpr


@needs_r
def test_partial_auc_matches_the_trapezoid_and_mcclish_correction(d5):
    res = _run("r_partial_auc", d5, outcome="out", marker="m1", fpr_low=0.0, fpr_high=0.2)
    fpr, tpr = _roc(d5.out.to_numpy(), d5.m1.to_numpy())
    area = 0.0  # trapezoids along the ROC polyline, cut at FPR = 0.2
    for (f0, t0), (f1, t1) in zip(zip(fpr, tpr), zip(fpr[1:], tpr[1:])):
        if f0 >= 0.2:
            break
        if f1 > 0.2:
            t1 = t0 + (t1 - t0) * (0.2 - f0) / (f1 - f0)
            f1 = 0.2
        area += (f1 - f0) * (t0 + t1) / 2
    lo, hi = 0.2 ** 2 / 2, 0.2
    corr = 0.5 * (1 + (area - lo) / (hi - lo))
    assert _metric(res, "Partial AUC", "Partial AUC (corrected") == pytest.approx(corr, abs=2e-3)
    full = float(np.sum(np.diff(fpr) * (tpr[1:] + tpr[:-1]) / 2))
    assert _metric(res, "Partial AUC", "Full AUC") == pytest.approx(full, abs=1e-9)


# ── causal estimates ─────────────────────────────────────────────────────────
@needs_r
def test_did_matches_ols_with_hc2(d5):
    import statsmodels.formula.api as smf

    res = _run("r_did", d5, outcome="did_y", group="g2", time="period")
    fit = smf.ols("did_y ~ C(g2) * period", d5).fit(cov_type="HC2")
    row = next(r for r in _table(res, "DiD regression")["data"] if ":" in r[0])
    term = [k for k in fit.params.index if ":" in k][0]
    assert _num(row[1]) == pytest.approx(fit.params[term], abs=6e-5)
    assert _num(row[2]) == pytest.approx(fit.bse[term], abs=6e-5)
    tval = fit.params[term] / fit.bse[term]
    assert _num(row[4]) == pytest.approx(2 * stats.t.sf(abs(tval), len(d5) - 4), rel=1e-4)  # t(n − k)


@needs_r
def test_ipw_ate_matches_the_hajek_estimator(d5):
    import statsmodels.api as sm

    res = _run("r_ps_weight", d5, treatment="trt", outcome="yo", covariates=["x"])
    ps = sm.Logit(d5.trt, sm.add_constant(d5[["x"]])).fit(disp=0).predict()
    t, y = d5.trt.to_numpy(), d5.yo.to_numpy()
    w = np.where(t == 1, 1 / ps, 1 / (1 - ps))
    ate = np.average(y[t == 1], weights=w[t == 1]) - np.average(y[t == 0], weights=w[t == 0])
    row = next(r for r in _table(res, "Treatment effect")["data"] if r[0] == "trt")
    assert _num(row[1]) == pytest.approx(ate, abs=6e-5)
    ess = w.sum() ** 2 / (w ** 2).sum()
    text = next(b["content"] for b in res["blocks"] if "effective sample size" in str(b.get("content")))
    assert float(text.split("≈ ")[1].rstrip(".")) == pytest.approx(ess, abs=0.06)


# ── multivariate, factor models, clustering ──────────────────────────────────
@needs_r
def test_mancova_pillai_matches_statsmodels(d5):
    from statsmodels.multivariate.manova import MANOVA

    res = _run("r_mancova", d5, dvs=["y", "y2"], group="g3", covariates=["x"])
    mv = MANOVA.from_formula("y + y2 ~ C(g3) + x", d5).mv_test()
    rows = {r[0]: r for r in _table(res, "Type-III multivariate tests")["data"]}
    for term, key in (("g3", "C(g3)"), ("x", "x")):
        st = mv.results[key]["stat"]
        assert _num(rows[term][2]) == pytest.approx(st.loc["Pillai's trace", "Value"], rel=1e-8)
        assert _num(rows[term][6]) == pytest.approx(st.loc["Pillai's trace", "Pr > F"], rel=1e-6)


def _align(a, b):
    """Columns of b permuted and sign-flipped to best match a."""
    import itertools

    best = None
    for perm in itertools.permutations(range(b.shape[1])):
        bb = b[:, perm]
        bb = bb * np.sign((a * bb).sum(0))
        err = np.abs(a - bb).max()
        if best is None or err < best[0]:
            best = (err, bb)
    return best[1]


@needs_r
def test_principal_axis_factoring_matches_psych(tmp_path):
    rng = np.random.default_rng(31)
    f, g = rng.normal(size=200), rng.normal(size=200)
    d = pd.DataFrame({f"f{i}": 0.7 * f + rng.normal(0, 0.7, 200) for i in range(1, 4)}
                     | {f"f{i}": 0.7 * g + rng.normal(0, 0.7, 200) for i in range(4, 7)})
    res = _run("factor_analysis", d, variables=FAC, method="Principal Axis Factoring (PAF)",
               criterion="Fixed Number", n_factors=2, rotation="Varimax (Orthogonal)")
    ref = _r(tmp_path, d[FAC], """
f <- psych::fa(d, nfactors = 2, fm = "pa", rotate = "varimax", min.err = 1e-10, max.iter = 5000)
out <- list(L = as.vector(unclass(f$loadings)), h2 = as.numeric(f$communality))
""")
    got = np.array([[_num(v) for v in r[1:3]] for r in _table(res, "Factor Loading Matrix")["data"]])
    L = np.array(ref["L"]).reshape(2, 6).T
    assert _align(got, L) == pytest.approx(got, abs=2e-3)
    h2 = [_num(r[1]) for r in _table(res, "Communalities")["data"]]
    assert h2 == pytest.approx(ref["h2"], abs=2e-3)


@needs_r
def test_ml_efa_matches_factanal(d5, tmp_path):
    res = _run("r_efa", d5, variables=FAC, nfactors=2, fm="ml", rotation="varimax")
    ref = _r(tmp_path, d5[FAC], """
f <- factanal(d, factors = 2, rotation = "varimax")
out <- list(L = as.vector(unclass(f$loadings)), u = as.numeric(f$uniquenesses))
""")
    rows = _table(res, "Factor loadings")["data"]
    got = np.array([[_num(v) for v in r[1:3]] for r in rows])
    L = np.array(ref["L"]).reshape(2, 6).T
    assert _align(got, L) == pytest.approx(got, abs=3e-3)
    assert [_num(r[4]) for r in rows] == pytest.approx(ref["u"], abs=3e-3)


@needs_r
def test_ward_clustering_matches_r_hclust(d5, tmp_path):
    from sklearn.metrics import adjusted_rand_score

    res = _run("hierarchical_clustering", d5, variables=["f1", "f5"], n_clusters=3)
    ref = _r(tmp_path, d5[["f1", "f5"]], """
h <- hclust(dist(scale(d)), method = "ward.D2")
out <- list(cl = as.vector(cutree(h, 3)))
""")
    from scipy.cluster.hierarchy import fcluster, linkage

    z = (d5[["f1", "f5"]] - d5[["f1", "f5"]].mean()) / d5[["f1", "f5"]].std(ddof=0)
    mine = fcluster(linkage(z, "ward"), 3, "maxclust")
    assert adjusted_rand_score(mine, ref["cl"]) == pytest.approx(1.0)
    from sklearn.metrics import silhouette_score

    assert _metric(res, "Hierarchical Clustering", "Silhouette") == pytest.approx(silhouette_score(z, mine), abs=6e-5)


@needs_r
def test_kmeans_reaches_rs_best_within_ss(d5, tmp_path):
    res = _run("cluster_analysis", d5, variables=["f1", "f5"], k=3)
    ref = _r(tmp_path, d5[["f1", "f5"]], """
set.seed(1)
z <- scale(d) * sqrt(nrow(d) / (nrow(d) - 1))
k <- kmeans(z, 3, nstart = 100, iter.max = 100)
out <- list(w = k$tot.withinss)
""")
    within = sum(_num(r[2]) for r in _table(res, "Cluster Sizes")["data"])
    assert within == pytest.approx(ref["w"], rel=1e-6)


def test_bootstrap_ci_matches_scipy_percentile(d5):
    res = _run("bootstrap_ci", d5, variables=["w1"], n_boot=4000)
    row = _table(res, "Bootstrap Mean CIs")["data"][0]
    x = d5.w1.to_numpy()
    assert _num(row[1]) == pytest.approx(x.mean(), rel=1e-12)
    ref = stats.bootstrap((x,), np.mean, n_resamples=20000, method="percentile", rng=np.random.default_rng(0))
    assert _num(row[2]) == pytest.approx(ref.standard_error, rel=0.08)
    assert _num(row[3]) == pytest.approx(ref.confidence_interval.low, abs=0.03)
    assert _num(row[4]) == pytest.approx(ref.confidence_interval.high, abs=0.03)


# ── curve fitting ────────────────────────────────────────────────────────────
@needs_r
def test_exponential_decay_matches_r_nls(d5, tmp_path):
    res = _run("nonlinear_curve_fit", d5, x_col="xd", y_col="yd", model="exponential_decay")
    ref = _r(tmp_path, d5[["xd", "yd"]], """
f <- nls(yd ~ a * exp(-b * xd) + c, data = d, start = list(a = 4, b = 0.2, c = 0))
s <- summary(f)$coefficients
out <- list(est = unname(s[, 1]), se = unname(s[, 2]))
""")
    rows = _table(res, "Fitted parameters")["data"]
    assert [_num(r[1]) for r in rows] == pytest.approx(ref["est"], rel=1e-5)
    assert [_num(r[2]) for r in rows] == pytest.approx(ref["se"], rel=1e-4)


@needs_r
def test_four_parameter_logistic_matches_r_nls(d5, tmp_path):
    res = _run("dose_response", d5, x_col="dose", y_col="resp", model="4pl")
    ref = _r(tmp_path, d5[["dose", "resp"]], """
f <- nls(resp ~ bottom + (top - bottom) / (1 + (dose / ec50)^hill), data = d,
         start = list(bottom = 10, top = 90, ec50 = 1, hill = 1))
s <- summary(f)$coefficients
out <- list(est = unname(s[, 1]), se = unname(s[, 2]))
""")
    got = {r[0]: (_num(r[1]), _num(r[2])) for r in _table(res, "4PL dose–response parameters")["data"]}
    # R's parameterisation: top = response at zero dose, hill > 0 for a falling curve.
    assert got["Bottom"][0] == pytest.approx(ref["est"][0], rel=1e-5)
    assert got["Top"][0] == pytest.approx(ref["est"][1], rel=1e-5)
    assert got["EC50"][0] == pytest.approx(ref["est"][2], rel=1e-5)
    assert -got["Hill"][0] == pytest.approx(ref["est"][3], rel=1e-5)
    assert got["EC50"][1] == pytest.approx(ref["se"][2], rel=1e-3)


# ── survival extras ──────────────────────────────────────────────────────────
@needs_r
def test_survival_curves_match_km_and_the_risk_set(d5):
    from statsmodels.duration.survfunc import SurvfuncRight

    res = _run("r_survival_curves", d5, time="time", status="event", group="g2")
    med = {r[0]: _num(r[1]) for r in _table(res, "Median survival")["data"]}
    risk = _table(res, "Number at risk")["data"]
    for lvl in ("c", "t"):
        sub = d5[d5.g2 == lvl]
        sf = SurvfuncRight(sub.time, sub.event)
        m = sf.surv_times[np.argmax(sf.surv_prob <= 0.5)]
        assert med[lvl] == pytest.approx(m, abs=0.06)
        col = 1 if lvl == "c" else 2
        for row in risk:
            assert _num(row[col]) == pytest.approx(float((sub.time >= _num(row[0])).sum()), abs=0.0) or \
                _num(row[0]) != round(_num(row[0]), 1)


@needs_r
def test_martingale_residuals_match_the_breslow_formula(d5):
    from statsmodels.duration.hazard_regression import PHReg

    res = _run("r_martingale_residuals", d5, time="time", status="event", predictors=["x"])
    fit = PHReg(d5.time, d5[["x"]], status=d5.event, ties="breslow").fit()
    coef = next(r for r in _table(res, "Cox model coefficients")["data"] if r[0] == "x")
    assert _num(coef[1]) == pytest.approx(fit.params[0], abs=1e-6)
    lp = d5.x.to_numpy() * fit.params[0]
    t, e = d5.time.to_numpy(), d5.event.to_numpy()
    order = np.sort(np.unique(t[e == 1]))
    h0 = np.array([((t == u) & (e == 1)).sum() / np.exp(lp[t >= u]).sum() for u in order])
    H = np.array([h0[order <= ti].sum() for ti in t])
    mres = e - H * np.exp(lp)
    t_ = "Martingale residual summary"
    assert _metric(res, t_, "Min") == pytest.approx(mres.min(), abs=1e-6)
    assert _metric(res, t_, "SD") == pytest.approx(mres.std(ddof=1), abs=1e-6)


@needs_r
def test_cause_specific_cox_matches_statsmodels(d5):
    from statsmodels.duration.hazard_regression import PHReg

    res = _run("r_cause_specific", d5, time="time", status="status", predictors=["x"], cause=1)
    fit = PHReg(d5.time, d5[["x"]], status=(d5.status == 1).astype(int), ties="efron").fit()
    row = _table(res, "Coefficient estimates")["data"][0]
    assert _num(row[1]) == pytest.approx(fit.params[0], abs=6e-5)
    assert _num(row[2]) == pytest.approx(fit.bse[0], abs=6e-5)


@needs_r
def test_fine_gray_matches_cmprsk(d5, tmp_path):
    res = _run("r_finegray", d5, time="time", status="status", predictors=["x"], cause=1)
    ref = _r(tmp_path, d5[["time", "status", "x"]], """
f <- cmprsk::crr(d$time, d$status, cov1 = as.matrix(d$x), failcode = 1, cencode = 0)
out <- list(b = unname(f$coef), se = unname(sqrt(diag(f$var))))
""")
    row = _table(res, "Coefficient estimates")["data"][0]
    assert _num(row[1]) == pytest.approx(ref["b"], abs=2e-4)
    assert _num(row[2]) == pytest.approx(ref["se"], abs=2e-3)


@needs_r
def test_weibull_aft_matches_a_hand_maximum_likelihood(d5):
    res = _run("r_aft", d5, time="time", status="event", predictors=["x"])
    t, e, x = np.log(d5.time.to_numpy()), d5.event.to_numpy(), d5.x.to_numpy()

    def nll(p):
        b0, b1, ls = p
        s = math.exp(ls)
        w = (t - b0 - b1 * x) / s
        return -np.sum(np.where(e == 1, w - np.exp(w) - ls, -np.exp(w)))

    r = optimize.minimize(nll, [t.mean(), 0, 0], method="Nelder-Mead", options={"xatol": 1e-10, "fatol": 1e-12,
                                                                                   "maxiter": 20000})
    rows = {row[0]: _num(row[1]) for row in _table(res, "Coefficient estimates")["data"]}
    assert rows["(Intercept)"] == pytest.approx(r.x[0], abs=2e-4)
    assert rows["x"] == pytest.approx(r.x[1], abs=2e-4)


# ── Explore tables ───────────────────────────────────────────────────────────
def test_explore_binned_frequencies_match_numpy(d5):
    res = _run("explore_numeric_bins", d5, variable="w1", n_bins=10)
    counts, edges = np.histogram(d5.w1, bins=10)
    rows = _table(res, "Frequencies")["data"]
    assert [_num(r[1]) for r in rows] == pytest.approx(list(counts.astype(float)))
    assert rows[0][0].startswith(f"[{edges[0]:.3g}")
    assert rows[-1][0].endswith("]")


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_explore_correlation_matrix_matches_pandas(d5, method):
    res = _run("explore_corr_matrix", d5, variables=["f1", "f2", "x2"], method=method)
    ref = d5[["f1", "f2", "x2"]].dropna().corr(method=method)  # listwise, as the footnote says
    rows = _table(res, "Correlation Matrix")["data"]
    for r in rows:
        assert [_num(v) for v in r[1:]] == pytest.approx(list(ref.loc[r[0]]), abs=6e-5)


def test_explore_missing_profile_counts(d5):
    res = _run("explore_missing", d5, variables=["x", "x2"])
    rows = {r[0]: r for r in _table(res, "Missing Values Profile")["data"]}
    assert _num(rows["x2"][3]) == pytest.approx(float(d5.x2.isna().sum()))
    assert _num(rows["x2"][4]) == pytest.approx(100 * d5.x2.isna().mean(), abs=0.06)
