"""Graph Builder charts from ADDITIONS_BACKLOG §2, second tier: the numbers each
chart draws against R (dcurves, cmprsk, pROC, metafor) or the app's own analyses."""
from __future__ import annotations

import base64
import math

import numpy as np
import pandas as pd
import pytest

from graph_builder import ChartError, make_chart
from graph_builder_tier2 import baujat_points, cumulative_incidence, delong, egger_test, net_benefit


def _fa(v):
    if isinstance(v, dict) and "bdata" in v:
        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"])).astype(float)
    return np.asarray(v, dtype=float)


def _title(res):
    return res["layout"]["title"]["text"]


Y = np.array([1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0, 1, 0, 0, 0, 1, 1])
A = np.array([.9, .2, .7, .6, .4, .1, .8, .5, .65, .3, .35, .55, .75, .15, .85, .45, .25, .05, .6, .95])
B = np.array([.6, .3, .5, .7, .6, .2, .4, .5, .55, .1, .45, .35, .65, .25, .75, .4, .5, .15, .3, .8])
YI = np.array([.1, .35, -.05, .42, .2, .6, .15, .3])
SEI = np.array([.12, .15, .1, .2, .09, .3, .11, .25])


def _meta_frame():
    return pd.DataFrame({"study": [f"S{i + 1}" for i in range(len(YI))], "est": YI,
                         "lo": YI - 1.959963984540054 * SEI, "hi": YI + 1.959963984540054 * SEI})


def test_net_benefit_matches_dcurves():
    # dcurves::dca(y ~ a, thresholds = c(.1, .2, .3, .4))
    model, treat_all = net_benefit(A, Y, [0.1, 0.2, 0.3, 0.4])
    assert model == pytest.approx([0.45, 0.4125, 0.3928571429, 0.4], abs=1e-9)
    assert treat_all == pytest.approx([0.4444444444, 0.375, 0.2857142857, 0.1666666667], abs=1e-9)
    res = make_chart(pd.DataFrame({"p": A, "y": Y}), "Decision Curve", {"x": "p", "y": "y"}, {})
    curve = _fa(res["data"][0]["y"])
    assert curve[9] == pytest.approx(0.45, abs=1e-9)  # threshold 0.10


def test_decision_curve_rejects_non_probabilities():
    with pytest.raises(ChartError, match="between 0 and 1"):
        make_chart(pd.DataFrame({"p": A * 3, "y": Y}), "Decision Curve", {"x": "p", "y": "y"}, {})


def test_cumulative_incidence_matches_cmprsk():
    tm = np.array([1, 2, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10], dtype=float)
    cs = np.array([1, 2, 0, 1, 1, 2, 0, 1, 0, 2, 1, 0], dtype=float)
    # cmprsk::timepoints(cuminc(tm, cs), c(2, 5, 9))$est
    for k, want in ((1, [0.08333333333, 0.2685185185, 0.5277777778]),
                    (2, [0.08333333333, 0.1759259259, 0.3240740741])):
        xs, ys = cumulative_incidence(tm, cs, k)
        got = [ys[np.searchsorted(xs, t, side="right") - 1] for t in (2, 5, 9)]
        assert got == pytest.approx(want, abs=1e-9)
    res = make_chart(pd.DataFrame({"t": tm, "c": cs}), "Cumulative Incidence Plot", {"x": "t", "y": "c"}, {})
    assert _fa(res["data"][0]["y"])[-1] == pytest.approx(0.5277777778, abs=1e-9)


def test_delong_matches_proc():
    # pROC::roc.test(roc(y, a), roc(y, b), method = "delong", paired = TRUE)
    auc_a, auc_b, z, p = delong(Y, A, B)
    assert (auc_a, auc_b) == pytest.approx((1.0, 0.815), abs=1e-9)
    assert z == pytest.approx(1.9316767132, abs=1e-8)
    assert p == pytest.approx(0.0533994207, abs=1e-9)
    res = make_chart(pd.DataFrame({"a": A, "b": B, "y": Y}), "ROC Comparison", {"x": "a", "z": "b", "y": "y"}, {})
    assert "z = 1.932" in _title(res)


def test_egger_matches_metafor():
    # metafor::regtest(rma(yi, sei, method = "FE"), model = "lm")
    b0, t, p = egger_test(YI, SEI)
    assert b0 == pytest.approx(2.2494603369, abs=1e-8)
    assert t == pytest.approx(2.3098515070, abs=1e-8)
    assert p == pytest.approx(0.0602810933, abs=1e-9)
    res = make_chart(_meta_frame(), "Meta-Analysis Funnel Plot", {"x": "est", "y2": "lo", "z": "hi"}, {})
    assert "t = 2.310" in _title(res)


def test_baujat_matches_metafor():
    xs, ys = baujat_points(YI, SEI)  # metafor::baujat(rma(yi, sei, method = "FE"))
    assert xs == pytest.approx([0.26830119523, 1.56821591018, 4.50107447506, 1.66207069485, 0.17679821215,
                                2.13006865274, 0.01221498883, 0.30400950121], abs=1e-8)
    assert ys == pytest.approx([0.046272705205, 0.162977547826, 1.209636473990, 0.092935888096,
                                0.062605122845, 0.051340405882, 0.002592080135, 0.010664628140], abs=1e-8)
    res = make_chart(_meta_frame(), "Baujat Plot", {"x": "est", "y2": "lo", "z": "hi", "y": "study"}, {})
    assert "S3 contributes most" in _title(res)
    assert f"Q = {xs.sum():.3f}" in _title(res)


def test_galbraith_slope_is_the_fixed_effect():
    w = 1 / SEI ** 2
    theta = float(np.sum(w * YI) / np.sum(w))
    res = make_chart(_meta_frame(), "Galbraith Plot", {"x": "est", "y2": "lo", "z": "hi"}, {})
    assert f"{theta:.4g}" in _title(res)
    out = int(np.sum(np.abs(YI / SEI - theta / SEI) > 2))
    assert f"{out} of 8" in _title(res)


def test_np_and_c_chart_limits():
    d = np.array([3, 5, 2, 4, 6, 1, 3, 4, 2, 5], dtype=float)
    res = make_chart(pd.DataFrame({"d": d, "n": 50}), "NP Chart", {"y": "d", "y2": "n"}, {})
    pbar = d.sum() / 500
    ucl = 50 * pbar + 3 * math.sqrt(50 * pbar * (1 - pbar))
    assert _fa(next(t for t in res["data"] if t.get("name") == "UCL")["y"])[0] == pytest.approx(ucl)
    res = make_chart(pd.DataFrame({"d": d}), "C Chart", {"y": "d"}, {})
    assert _fa(next(t for t in res["data"] if t.get("name") == "UCL")["y"])[0] == pytest.approx(
        d.mean() + 3 * math.sqrt(d.mean()))
    with pytest.raises(ChartError, match="same sample size"):
        make_chart(pd.DataFrame({"d": d, "n": np.arange(50, 60)}), "NP Chart", {"y": "d", "y2": "n"}, {})


def test_ewma_and_cusum_match_the_quality_analyses():
    from tests.quality import quality_cusum, quality_ewma

    x = np.random.default_rng(4).normal(10, 1, 60)
    x[40:] += 1.2
    frame = pd.DataFrame({"m": x})
    res = make_chart(frame, "EWMA Chart", {"y": "m"}, {})
    ewma = _fa(next(t for t in res["data"] if t.get("name") == "EWMA")["y"])
    ucl = _fa(next(t for t in res["data"] if t.get("name") == "UCL")["y"])
    ref = quality_ewma(frame, "d", "m")
    rows = {r[0]: r[1] for r in ref["blocks"][0]["data"]}
    assert ewma[-1] == pytest.approx(float(rows["Final EWMA"]), abs=1e-4)
    sd = np.mean(np.abs(np.diff(x))) / 1.128
    assert ucl[-1] == pytest.approx(x.mean() + 3 * sd * math.sqrt(0.2 / 1.8 * (1 - 0.8 ** 120)))

    res = make_chart(frame, "CUSUM Chart", {"y": "m"}, {})
    cpos = _fa(res["data"][0]["y"])
    signals = [i + 1 for i in range(len(x)) if cpos[i] > 5 or -_fa(res["data"][1]["y"])[i] > 5]
    rows = {r[0]: r[1] for r in quality_cusum(frame, "d", "m")["blocks"][0]["data"]}
    assert rows["Signal points"] == (", ".join(map(str, signals)) if signals else "none")


def test_lag_plot_autocorrelation_matches_statsmodels():
    from statsmodels.tsa.stattools import acf

    v = np.cumsum(np.random.default_rng(5).normal(size=80))
    res = make_chart(pd.DataFrame({"v": v}), "Lag Plot", {"y": "v"}, {"lag_k": 2})
    assert f"r(2) = {acf(v, nlags=2)[2]:.3f}" in _title(res)


def test_seasonal_subseries_means():
    dates = pd.date_range("2021-01-01", periods=36, freq="MS")
    v = np.arange(36, dtype=float) % 12 * 10
    res = make_chart(pd.DataFrame({"d": dates, "v": v}), "Seasonal Subseries Plot", {"y": "v", "x": "d"}, {})
    assert "highest mean in Dec (110)" in _title(res) and "lowest in Jan (0)" in _title(res)


def test_likert_percentages_sum_to_100():
    frame = pd.DataFrame({"q": ["a"] * 10 + ["b"] * 10, "r": [1, 2, 3, 4, 5] * 4})
    res = make_chart(frame, "Likert Diverging Bar", {"x": "q", "y": "r"}, {})
    total = sum(np.abs(_fa(t["x"]))[0] for t in res["data"])
    assert total == pytest.approx(100)


def test_marimekko_widths_are_shares():
    frame = pd.DataFrame({"c": ["a"] * 30 + ["b"] * 10, "s": ["x", "y"] * 20})
    res = make_chart(frame, "Marimekko Chart", {"x": "c", "color": "s"}, {})
    assert _fa(res["data"][0]["width"]) == pytest.approx([75, 25])


def test_streamgraph_is_centred():
    frame = pd.DataFrame({"t": [1, 1, 2, 2], "v": [2.0, 4.0, 3.0, 3.0], "g": ["a", "b", "a", "b"]})
    res = make_chart(frame, "Streamgraph", {"x": "t", "y": "v", "color": "g"}, {})
    assert _fa(res["data"][0]["y"]) == pytest.approx([-3, -3])
    assert _fa(res["data"][-1]["y"]) == pytest.approx([3, 3])
