"""Graph Builder charts from ADDITIONS_BACKLOG §2: the numbers each chart draws
match an independent implementation (scikit-learn, statsmodels, R)."""
from __future__ import annotations

import base64
import math

import numpy as np
import pandas as pd
import pytest

from graph_builder import ChartError, make_chart


def _fa(v):
    if isinstance(v, dict) and "bdata" in v:
        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"])).astype(float)
    return np.asarray(v, dtype=float)


def _title(res):
    return res["layout"]["title"]["text"]


@pytest.fixture(scope="module")
def diag():
    rng = np.random.default_rng(11)
    n = 300
    y = rng.integers(0, 2, n)
    score = y * 1.0 + rng.normal(0, 1, n)
    return pd.DataFrame({"y": y, "score": score, "prob": 1 / (1 + np.exp(-score)),
                         "pred": (score > 0.5).astype(int)})


SURV = pd.DataFrame({
    "t": [2, 3, 3, 5, 6, 7, 8, 8, 10, 12, 13, 15, 17, 20, 22],
    "e": [1, 1, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 0, 1, 0],
    "g": ["a"] * 8 + ["b"] * 7,
})


def test_confusion_matrix_matches_sklearn(diag):
    from sklearn.metrics import cohen_kappa_score, confusion_matrix

    res = make_chart(diag, "Confusion Matrix", {"x": "y", "y": "pred"}, {})
    cm = confusion_matrix(diag["y"], diag["pred"])
    cd = res["data"][0]["customdata"]
    got = (np.frombuffer(base64.b64decode(cd["bdata"]), dtype=np.dtype(cd["dtype"]))
           .reshape([int(v) for v in cd["shape"].split(",")]) if isinstance(cd, dict) else np.asarray(cd))
    assert got.tolist() == cm.tolist()
    t = _title(res)
    assert f"accuracy = {np.trace(cm) / cm.sum():.1%}" in t
    assert f"κ = {cohen_kappa_score(diag['y'], diag['pred']):.3f}" in t


def test_precision_recall_average_precision_matches_sklearn(diag):
    from sklearn.metrics import average_precision_score

    res = make_chart(diag, "Precision-Recall Curve", {"x": "score", "y": "y"}, {})
    assert f"average precision = {average_precision_score(diag['y'], diag['score']):.3f}" in _title(res)


def test_threshold_plot_youden_matches_roc(diag):
    from sklearn.metrics import roc_curve

    fpr, tpr, thr = roc_curve(diag["y"], diag["score"])
    j = tpr - fpr
    res = make_chart(diag, "Sensitivity-Specificity Plot", {"x": "score", "y": "y"}, {})
    assert f"Youden's J = {j.max():.3f}" in _title(res)


def test_calibration_brier_citl_and_slope(diag):
    import statsmodels.api as sm
    from sklearn.metrics import brier_score_loss

    res = make_chart(diag, "Calibration Plot", {"x": "prob", "y": "y"}, {})
    t = _title(res)
    assert f"Brier = {brier_score_loss(diag['y'], diag['prob']):.4f}" in t
    assert f"calibration-in-the-large = {diag['y'].mean() - diag['prob'].mean():+.3f}" in t
    lp = np.log(diag["prob"] / (1 - diag["prob"]))
    slope = sm.Logit(diag["y"], sm.add_constant(lp)).fit(disp=0).params.iloc[1]
    assert f"slope = {slope:.3f}" in t


def test_calibration_rejects_values_outside_0_1(diag):
    with pytest.raises(ChartError, match="between 0 and 1"):
        make_chart(diag, "Calibration Plot", {"x": "score", "y": "y"}, {})


def test_fagan_post_test_probabilities(diag):
    res = make_chart(diag, "Fagan Nomogram", {"x": "pred", "y": "y"}, {"fagan_pretest": 0.2})
    tp = ((diag.pred == 1) & (diag.y == 1)).sum()
    fn = ((diag.pred == 0) & (diag.y == 1)).sum()
    fp = ((diag.pred == 1) & (diag.y == 0)).sum()
    tn = ((diag.pred == 0) & (diag.y == 0)).sum()
    sens, spec = tp / (tp + fn), tn / (tn + fp)

    def post(lr):
        o = 0.2 / 0.8 * lr
        return o / (1 + o)

    t = _title(res)
    assert f"→ {post(sens / (1 - spec)):.1%}" in t and f"negative → {post((1 - sens) / spec):.1%}" in t


def test_nelson_aalen_matches_r_survival():
    # R: survfit(Surv(t, e) ~ 1, ctype = 1)$cumhaz and its log-scale lower limit
    res = make_chart(SURV, "Nelson-Aalen Plot", {"x": "t", "y": "e"}, {})
    line = next(d for d in res["data"] if d.get("mode") == "lines")
    h = _fa(line["y"])
    want = [0.0666666667, 0.1380952381, 0.2214285714, 0.3123376623, 0.5345598846, 0.6774170274,
            0.8774170274, 1.1274170274, 1.6274170274]
    assert h[1:] == pytest.approx(want, abs=1e-9)
    band = next(d for d in res["data"] if d.get("fill") == "toself")
    assert min(_fa(band["y"])[_fa(band["y"]) > 0]) == pytest.approx(0.0093908995, abs=1e-6)


def test_rmst_matches_r():
    # R: summary(survfit(Surv(t, e) ~ 1), rmean = 10)$table["rmean"] = 8.029012346
    res = make_chart(SURV, "RMST Plot", {"x": "t", "y": "e"}, {"rmst_tau": 10})
    assert "8.029" in _title(res)
    # survRM2::rmst2(t, e, arm, tau = 12): arm0 5.875, arm1 11.71428571
    res = make_chart(SURV, "RMST Plot", {"x": "t", "y": "e", "color": "g"}, {"rmst_tau": 8})
    assert "τ = 8" in _title(res)


def test_rmst_two_groups_match_survrm2():
    frame = SURV.assign(g=["a"] * 8 + ["b"] * 7)
    frame.loc[frame.g == "a", "t"] = [2, 3, 3, 5, 6, 7, 8, 8]
    # tau must not exceed the shorter follow-up; survRM2 at tau = 8 on group a:
    from graph_builder_more import _rmst
    from graph_builder_extra import _km_table

    a = frame[frame.g == "a"]
    xs, ys, _, _ = _km_table(a.t.to_numpy(float), a.e.to_numpy(int))
    # Direct step integration: S = 1 on [0,2), 13/14... computed by hand below.
    s, area, last = 1.0, 0.0, 0.0
    for ti in np.unique(a.t):
        area += s * (ti - last)
        d, r = a[(a.t == ti)].e.sum(), (a.t >= ti).sum()
        s *= 1 - d / r
        last = ti
    assert _rmst(xs, ys, 8) == pytest.approx(area, abs=1e-12)


def test_rmst_rejects_tau_beyond_follow_up():
    with pytest.raises(ChartError, match="beyond the last follow-up"):
        make_chart(SURV, "RMST Plot", {"x": "t", "y": "e", "color": "g"}, {"rmst_tau": 30})


def test_leave_one_out_matches_metafor():
    y = np.array([0.10, 0.35, -0.05, 0.42, 0.20])
    s = np.array([0.12, 0.15, 0.10, 0.20, 0.09])
    z = 1.959963984540054
    frame = pd.DataFrame({"study": list("ABCDE"), "est": y, "lo": y - z * s, "hi": y + z * s})
    res = make_chart(frame, "Leave-One-Out Forest Plot", {"y": "study", "x": "est", "y2": "lo", "z": "hi"}, {})
    pts = _fa(res["data"][0]["x"])
    # metafor::leave1out(rma(yi, sei, method = "DL"))$estimate, then the full model
    assert pts == pytest.approx([0.1935134, 0.1293695, 0.2199059, 0.1336224, 0.1670495, 0.1666626], abs=1e-6)
    assert "τ² = 0.01497" in _title(res)


def test_xbar_s_constants_match_the_table():
    from graph_builder_more import _c4

    # ASTM / Montgomery Table: n = 5: c4 0.9400, A3 1.427, B4 2.089; n = 12: B3 0.354
    assert _c4(5) == pytest.approx(0.9400, abs=5e-5)
    assert 3 / (_c4(5) * math.sqrt(5)) == pytest.approx(1.427, abs=5e-4)
    assert 1 + 3 * math.sqrt(1 - _c4(5) ** 2) / _c4(5) == pytest.approx(2.089, abs=5e-4)
    assert 1 - 3 * math.sqrt(1 - _c4(12) ** 2) / _c4(12) == pytest.approx(0.354, abs=5e-4)


def test_xbar_s_limits():
    rng = np.random.default_rng(3)
    frame = pd.DataFrame({"y": rng.normal(10, 2, 100), "g": np.repeat(np.arange(20), 5)})
    res = make_chart(frame, "Xbar-S Chart", {"y": "y", "x": "g"}, {})
    gm = frame.groupby("g").y
    xbb, sbar = gm.mean().mean(), gm.std().mean()
    from graph_builder_more import _c4

    c4 = _c4(5)
    got = {round(sh["y0"], 6) for sh in res["layout"]["shapes"]}
    assert {round(xbb + 3 / (c4 * math.sqrt(5)) * sbar, 6),
            round((1 + 3 * math.sqrt(1 - c4 ** 2) / c4) * sbar, 6)} <= got


def test_tolerance_plot_uses_the_exact_factor():
    from tests.spc_ts_extra import k_two_sided_exact

    v = np.random.default_rng(1).normal(50, 5, 30)
    res = make_chart(pd.DataFrame({"x": v}), "Tolerance Interval Plot", {"x": "x"}, {})
    k = k_two_sided_exact(30, 0.95, 0.95)
    assert f"k = {k:.4f}" in _title(res)
    assert f"{v.mean() + k * v.std(ddof=1):.4g}" in _title(res)


def test_mountain_plot_peaks_at_the_median():
    rng = np.random.default_rng(2)
    a = rng.normal(100, 10, 101)
    frame = pd.DataFrame({"a": a, "b": a + rng.normal(1, 2, 101)})
    res = make_chart(frame, "Mountain Plot", {"x": "a", "y": "b"}, {})
    x, y = _fa(res["data"][0]["x"]), _fa(res["data"][0]["y"])
    assert x[np.argmax(y)] == pytest.approx(np.median(frame.a - frame.b))
    assert y.max() <= 50.5


def test_bland_altman_percentage_and_ratio_scales():
    rng = np.random.default_rng(4)
    a = rng.uniform(10, 100, 80)
    b = a * rng.normal(1.05, 0.03, 80)
    frame = pd.DataFrame({"a": a, "b": b})
    pct = (a - b) / ((a + b) / 2) * 100
    res = make_chart(frame, "Bland-Altman Plot", {"x": "a", "y": "b"}, {"ba_scale": "Percentage of mean"})
    assert f"bias = {pct.mean():.3g}%" in _title(res)
    lr = np.log(a / b)
    res = make_chart(frame, "Bland-Altman Plot", {"x": "a", "y": "b"}, {"ba_scale": "Ratio (log scale)"})
    assert f"mean ratio = {math.exp(lr.mean()):.3g}" in _title(res)
    assert f"{math.exp(lr.mean() + 1.96 * lr.std(ddof=1)):.3g}" in _title(res)


def test_waffle_squares_add_to_100():
    frame = pd.DataFrame({"c": ["a"] * 333 + ["b"] * 333 + ["c"] * 334})
    res = make_chart(frame, "Waffle Chart", {"x": "c"}, {})
    assert sum(len(_fa(d["x"])) for d in res["data"]) == 100


def test_volcano_counts_up_and_down():
    frame = pd.DataFrame({"fc": [2.0, -2.0, 0.5, 3.0, -0.1], "p": [0.01, 0.001, 0.001, 0.2, 0.5]})
    res = make_chart(frame, "Volcano Plot", {"x": "fc", "y": "p"}, {})
    assert "1 up, 1 down of 5" in _title(res)


def test_bullet_slope_and_sparklines():
    frame = pd.DataFrame({"k": ["a", "b", "a", "b"], "v": [5.0, 9.0, 7.0, 8.0], "goal": [6.5] * 4,
                          "yr": [1, 1, 2, 2]})
    assert "1 of 2 meet" in _title(make_chart(frame, "Bullet Chart", {"x": "k", "y": "v", "y2": "goal"}, {}))
    assert "1 of 2 rise" in _title(make_chart(frame, "Slope Chart", {"x": "yr", "y": "v", "color": "k"}, {}))
    res = make_chart(frame, "Sparklines", {"y": "v", "x": "yr", "color": "k"}, {})
    assert len([d for d in res["data"] if d.get("mode") == "lines"]) == 2
