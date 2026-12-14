"""New Graph Builder charts: each renders from the roles the UI offers, and the
statistics they draw match an independent calculation."""

import base64

import numpy as np
import pandas as pd
import pytest

from graph_builder import ChartError, get_catalog, get_chart_meta, make_chart
from graph_builder_extra import EXTRA_CHARTS


def _fa(v):
    if isinstance(v, dict) and "bdata" in v:
        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"])).astype(float)
    return np.asarray(v, dtype=float)


def _trace(res, name):
    return next(t for t in res["data"] if t.get("name") == name)


@pytest.fixture(scope="module")
def df():
    rng = np.random.default_rng(7)
    n = 240
    arm = rng.choice(["ctrl", "trt"], n)
    truth = rng.normal(100, 15, n)
    frame = pd.DataFrame({
        "time": rng.exponential(12, n).round(2),
        "event": rng.integers(0, 2, n),
        "arm": arm,
        "site": rng.choice(["A", "B", "C"], n),
        "method_a": truth + rng.normal(0, 4, n),
        "method_b": truth + 2 + rng.normal(0, 4, n),
        "outcome": rng.integers(0, 2, n),
        "subgroup": np.repeat(np.arange(n // 5), 5),
        "defects": rng.integers(0, 9, n),
        "inspected": rng.integers(40, 60, n),
        "age_group": rng.choice(["0-19", "20-39", "40-59", "60+"], n),
        "sex": rng.choice(["F", "M"], n),
        "date": pd.date_range("2024-01-01", periods=n, freq="D"),
        "est": rng.normal(0.2, 0.3, n),
    })
    frame["score"] = frame["outcome"] * 0.8 + rng.normal(0, 1, n)
    frame["series"] = np.cumsum(rng.normal(0, 1, n)) * 0.2 + rng.normal(0, 1, n)
    frame["lo"] = frame["est"] - 0.25
    frame["hi"] = frame["est"] + 0.25
    frame["study"] = [f"Study {i}" for i in range(n)]
    frame["prob"] = 1 / (1 + np.exp(-frame["score"]))
    frame["pred"] = (frame["score"] > 0.4).astype(int)
    frame["pval"] = rng.uniform(1e-6, 1, n)
    frame["fc"] = rng.normal(0, 1.5, n)
    frame["target"] = 110.0
    frame["year"] = rng.choice([2020, 2024], n)
    frame["cause"] = rng.choice([0, 1, 2], n)
    frame["score2"] = frame["outcome"] * 0.5 + rng.normal(0, 1, n)
    frame["date"] = pd.date_range("2020-01-01", periods=n, freq="W")
    frame["resp"] = rng.integers(1, 6, n)
    frame["n50"] = 50
    frame["defective"] = rng.binomial(50, 0.06, n)
    frame.loc[::19, "method_a"] = np.nan
    return frame


MAPPINGS = {
    "Density (KDE) Plot": {"x": "method_a", "color": "arm"},
    "Raincloud Plot": {"y": "method_a", "x": "site"},
    "Means Plot (CI)": {"x": "site", "y": "method_a", "color": "arm"},
    "Lollipop Chart": {"x": "site", "y": "method_a"},
    "Dumbbell Plot": {"y": "site", "x": "method_a", "y2": "method_b"},
    "Paired (Before-After) Plot": {"y": "method_a", "y2": "method_b", "color": "arm"},
    "Population Pyramid": {"x": "age_group", "color": "sex"},
    "100% Stacked Bar": {"x": "site", "color": "arm"},
    "Mosaic Plot": {"x": "site", "y": "arm"},
    "Calendar Heatmap": {"x": "date", "y": "defects"},
    "ACF / PACF Plot": {"y": "series"},
    "I-MR Chart": {"y": "method_b"},
    "Xbar-R Chart": {"y": "method_b", "x": "subgroup"},
    "P Chart": {"y": "defects", "y2": "inspected"},
    "U Chart": {"y": "defects", "y2": "inspected"},
    "Capability Histogram": {"x": "method_b"},
    "Kaplan-Meier Plot": {"x": "time", "y": "event", "color": "arm"},
    "Forest Plot": {"y": "study", "x": "est", "y2": "lo", "z": "hi"},
    "Bland-Altman Plot": {"x": "method_a", "y": "method_b"},
    "ROC Curve": {"x": "score", "y": "outcome"},
    "Confusion Matrix": {"x": "outcome", "y": "pred"},
    "Precision-Recall Curve": {"x": "score", "y": "outcome"},
    "Sensitivity-Specificity Plot": {"x": "score", "y": "outcome"},
    "Calibration Plot": {"x": "prob", "y": "outcome"},
    "Fagan Nomogram": {"x": "pred", "y": "outcome"},
    "Nelson-Aalen Plot": {"x": "time", "y": "event", "color": "arm"},
    "RMST Plot": {"x": "time", "y": "event", "color": "arm"},
    "Volcano Plot": {"x": "fc", "y": "pval", "z": "study"},
    "Leave-One-Out Forest Plot": {"y": "study", "x": "est", "y2": "lo", "z": "hi"},
    "Xbar-S Chart": {"y": "method_b", "x": "subgroup"},
    "Tolerance Interval Plot": {"x": "method_b"},
    "Mountain Plot": {"x": "method_a", "y": "method_b"},
    "Waffle Chart": {"x": "site"},
    "Bullet Chart": {"x": "site", "y": "method_b", "y2": "target"},
    "Slope Chart": {"x": "year", "y": "method_b", "color": "site"},
    "Sparklines": {"y": "series", "color": "site"},
    "Decision Curve": {"x": "prob", "y": "outcome"},
    "Cumulative Incidence Plot": {"x": "time", "y": "cause", "color": "arm"},
    "ROC Comparison": {"x": "score", "z": "score2", "y": "outcome"},
    "Meta-Analysis Funnel Plot": {"x": "est", "y2": "lo", "z": "hi", "y": "study"},
    "Galbraith Plot": {"x": "est", "y2": "lo", "z": "hi"},
    "Baujat Plot": {"x": "est", "y2": "lo", "z": "hi", "y": "study"},
    "NP Chart": {"y": "defective", "y2": "n50"},
    "C Chart": {"y": "defects"},
    "EWMA Chart": {"y": "method_b"},
    "CUSUM Chart": {"y": "method_b"},
    "Lag Plot": {"y": "series"},
    "Seasonal Subseries Plot": {"y": "series", "x": "date"},
    "Likert Diverging Bar": {"x": "site", "y": "resp"},
    "Marimekko Chart": {"x": "site", "color": "arm"},
    "Streamgraph": {"x": "year", "y": "method_b", "color": "site"},
}

_FEW_ROWS = {"Forest Plot", "Leave-One-Out Forest Plot", "Meta-Analysis Funnel Plot", "Galbraith Plot",
             "Baujat Plot"}


def test_every_new_chart_has_a_test_mapping():
    assert set(MAPPINGS) == set(EXTRA_CHARTS)


@pytest.mark.parametrize("chart", sorted(MAPPINGS))
@pytest.mark.parametrize("theme", ["dark", "light"])
def test_new_chart_renders(df, chart, theme):
    frame = df.head(40) if chart in _FEW_ROWS else df
    res = make_chart(frame, chart, MAPPINGS[chart], {"theme": theme})
    assert res["data"], chart
    assert not [a for a in res["layout"].get("annotations") or []
                if str(a.get("text", "")).startswith("Select")]


@pytest.mark.parametrize("chart", sorted(MAPPINGS))
def test_new_chart_asks_for_missing_roles(df, chart):
    res = make_chart(df, chart, {}, {})
    assert any(str(a.get("text", "")).startswith("Select")
               for a in res["layout"].get("annotations") or [])


@pytest.mark.parametrize("chart", sorted(MAPPINGS))
def test_new_chart_survives_generic_options(df, chart):
    frame = df.head(40) if chart in _FEW_ROWS else df
    opts = {"show_values": True, "data_labels": True, "mean_line": True, "median_line": True,
            "error_bars": True, "trend_line": True, "regression_line": True, "fmt_opacity": 0.6,
            "fmt_marker_size": 7, "fmt_line_style": "dash", "ref_line_y": 1, "aggregation": "Mean",
            "title": "T", "legend_position": "bottom", "x_scale": "linear"}
    assert make_chart(frame, chart, MAPPINGS[chart], opts)["data"]


def test_catalog_lists_new_charts_with_role_meta():
    listed = {c for cat in get_catalog() for c in cat["charts"]}
    assert set(EXTRA_CHARTS) <= listed
    meta = get_chart_meta()
    for name in EXTRA_CHARTS:
        m = meta[name]
        assert set(m["required"]) <= set(MAPPINGS[name]), name
        assert set(MAPPINGS[name]) <= set(m["required"]) | set(m["optional"]), name
        for o in m["options"]:
            assert {"key", "label", "kind", "default"} <= set(o), (name, o)


# ── the numbers ─────────────────────────────────────────────────────────────

def test_kaplan_meier_matches_product_limit(df):
    res = make_chart(df, "Kaplan-Meier Plot", {"x": "time", "y": "event"}, {})
    curve = next(t for t in res["data"] if t.get("mode") == "lines" and t.get("fill") is None)
    sub = df.sort_values("time")
    s = 1.0
    for t in np.unique(sub["time"]):
        at_risk = (sub["time"] >= t).sum()
        d = sub.loc[sub["time"] == t, "event"].sum()
        s *= 1 - d / at_risk
    assert _fa(curve["y"])[-1] == pytest.approx(s, abs=1e-9)
    assert _fa(curve["y"])[0] == 1.0 and _fa(curve["x"])[0] == 0.0


def test_kaplan_meier_rejects_non_binary_event(df):
    with pytest.raises(ChartError, match="0/1"):
        make_chart(df, "Kaplan-Meier Plot", {"x": "time", "y": "method_b"}, {})


def test_bland_altman_bias_and_limits(df):
    res = make_chart(df, "Bland-Altman Plot", {"x": "method_a", "y": "method_b"}, {})
    clean = df[["method_a", "method_b"]].dropna()
    diff = clean["method_a"] - clean["method_b"]
    title = res["layout"]["title"]["text"]
    assert f"{diff.mean():.3g}" in title
    ys = sorted(s["y0"] for s in res["layout"]["shapes"])
    assert ys == pytest.approx(sorted([diff.mean() - 1.96 * diff.std(), diff.mean(),
                                       diff.mean() + 1.96 * diff.std()]))


def test_roc_auc_matches_sklearn(df):
    from sklearn.metrics import roc_auc_score
    res = make_chart(df, "ROC Curve", {"x": "score", "y": "outcome"}, {})
    auc = roc_auc_score(df["outcome"], df["score"])
    assert f"{auc:.3f}" in res["layout"]["title"]["text"]
    roc = next(t for t in res["data"] if t.get("name", "").startswith("ROC"))
    assert float(np.trapezoid(_fa(roc["y"]), _fa(roc["x"]))) == pytest.approx(auc, abs=1e-9)


def test_i_chart_limits_use_moving_range(df):
    res = make_chart(df, "I-MR Chart", {"y": "method_b"}, {})
    y = df["method_b"].to_numpy()
    mr_bar = np.abs(np.diff(y)).mean()
    want = {round(y.mean(), 6), round(y.mean() + 2.66 * mr_bar, 6), round(y.mean() - 2.66 * mr_bar, 6),
            round(mr_bar, 6), round(3.267 * mr_bar, 6)}
    got = {round(s["y0"], 6) for s in res["layout"]["shapes"]}
    assert want <= got


def test_xbar_r_limits_for_subgroups_of_five(df):
    res = make_chart(df, "Xbar-R Chart", {"y": "method_b", "x": "subgroup"}, {})
    g = df.groupby("subgroup")["method_b"]
    xbarbar, rbar = g.mean().mean(), (g.max() - g.min()).mean()
    got = {round(s["y0"], 6) for s in res["layout"]["shapes"]}
    assert {round(xbarbar + 0.577 * rbar, 6), round(xbarbar - 0.577 * rbar, 6),
            round(2.114 * rbar, 6)} <= got


def test_p_chart_limits_vary_with_sample_size(df):
    res = make_chart(df, "P Chart", {"y": "defects", "y2": "inspected"}, {})
    pbar = df["defects"].sum() / df["inspected"].sum()
    ucl = _fa(_trace(res, "UCL")["y"])
    want = pbar + 3 * np.sqrt(pbar * (1 - pbar) / df["inspected"].to_numpy())
    assert ucl == pytest.approx(want)


def test_capability_indices(df):
    res = make_chart(df, "Capability Histogram", {"x": "method_b"}, {"spec_lsl": 60, "spec_usl": 150})
    x = df["method_b"]
    # Pp/Ppk use the overall SD; Cp/Cpk the within (moving-range) sigma.
    overall = x.std()
    within = np.abs(np.diff(x.to_numpy())).mean() / 1.128
    nearest = min(150 - x.mean(), x.mean() - 60)
    title = res["layout"]["title"]["text"]
    assert f"Pp = {90 / (6 * overall):.2f}" in title and f"Ppk = {nearest / (3 * overall):.2f}" in title
    assert f"Cp = {90 / (6 * within):.2f}" in title and f"Cpk = {nearest / (3 * within):.2f}" in title


def test_capability_without_spec_limits_asks_for_them(df):
    res = make_chart(df, "Capability Histogram", {"x": "method_b"}, {})
    assert "spec limit" in res["layout"]["title"]["text"]


def test_logrank_matches_statsmodels(df):
    from statsmodels.duration.survfunc import survdiff
    res = make_chart(df, "Kaplan-Meier Plot", {"x": "time", "y": "event", "color": "arm"}, {})
    chi2, p = survdiff(df["time"], df["event"], df["arm"])
    title = res["layout"]["title"]["text"]
    assert f"= {chi2:.2f}" in title and f"p = {p:.3g}" in title


def test_hundred_percent_stacks_sum_to_100(df):
    res = make_chart(df, "100% Stacked Bar", {"x": "site", "color": "arm"}, {})
    total = sum(_fa(t["y"]) for t in res["data"])
    assert total == pytest.approx(np.full(3, 100.0))


def test_mosaic_widths_are_marginal_proportions(df):
    res = make_chart(df, "Mosaic Plot", {"x": "site", "y": "arm"}, {})
    widths = _fa(res["data"][0]["width"])
    want = df["site"].value_counts(normalize=True).sort_index().to_numpy()
    assert widths == pytest.approx(want)
    assert sum(_fa(t["y"]) for t in res["data"]) == pytest.approx(np.ones(3))


def test_acf_matches_statsmodels(df):
    from statsmodels.tsa.stattools import acf, pacf
    res = make_chart(df, "ACF / PACF Plot", {"y": "series"}, {"acf_lags": 10})
    y = df["series"].to_numpy()
    got_acf = _fa(_trace(res, "ACF")["y"])
    got_pacf = _fa(_trace(res, "PACF")["y"])
    assert got_acf == pytest.approx(acf(y, nlags=10, fft=False)[1:], abs=1e-9)
    assert got_pacf == pytest.approx(pacf(y, nlags=10, method="ldb")[1:], abs=1e-6)


def test_population_pyramid_mirrors_first_group(df):
    res = make_chart(df, "Population Pyramid", {"x": "age_group", "color": "sex"}, {})
    left, right = res["data"][0], res["data"][1]
    assert np.all(_fa(left["x"]) <= 0) and np.all(_fa(right["x"]) >= 0)
    assert -_fa(left["x"]).sum() == (df["sex"] == "F").sum()


def test_means_plot_ci_half_width(df):
    from scipy import stats
    res = make_chart(df, "Means Plot (CI)", {"x": "site", "y": "method_b"}, {})
    tr = res["data"][0]
    g = df.groupby("site")["method_b"]
    want = (g.std() / np.sqrt(g.count()) * stats.t.ppf(0.975, g.count() - 1)).to_numpy()
    assert _fa(tr["error_y"]["array"]) == pytest.approx(want)
    assert _fa(tr["y"]) == pytest.approx(g.mean().to_numpy())
