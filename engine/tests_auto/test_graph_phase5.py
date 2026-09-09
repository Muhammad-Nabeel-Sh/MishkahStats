"""Phase 5 graphing regressions (docs/audit_report.md §7):
Kaplan-Meier 95% CI band, real ln/sqrt axis transforms, area-chart X
ordering, and pandas-2-safe value_counts on count-based charts.
"""

import base64
import json

import numpy as np
import pandas as pd

from graph_builder import make_chart
from graphs.shared import _gen_surv_data, _km_ci
from graphs.survival import kaplan_meier_graph
from results import _sanitize_nan


def _fa(v):
    """Plotly embeds numpy trace arrays in to_dict() as base64 {bdata} blobs."""
    if isinstance(v, dict) and "bdata" in v:
        raw = np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"]))
        return raw.astype(float)
    return np.asarray(v, dtype=float)


def _json_safe(fig_dict: dict) -> None:
    json.dumps(_sanitize_nan(fig_dict))


def _km_fig(controls):
    return kaplan_meier_graph(controls, None)["data"]


def _x_and_y(trace):
    return _fa(trace["x"]), _fa(trace["y"])


def test_km_ci_band_shown_and_disabled():
    on = _km_fig({"show_95_ci": True})
    fills = [t for t in on if t.get("fill") == "toself"]
    assert len(fills) == 2, "one 95% CI band per group"

    off = _km_fig({"show_95_ci": False})
    assert not any(t.get("fill") == "toself" for t in off), "band must honor the toggle"


def test_km_ci_band_within_unit_box_and_mirrored():
    on = _km_fig({"show_95_ci": True})
    for t in on:
        if t.get("fill") != "toself":
            continue
        xs, ys = _x_and_y(t)
        assert len(xs) == len(ys) and len(xs) % 2 == 0
        n = len(xs) // 2
        assert np.all(ys >= 0) and np.all(ys <= 1), "CI must stay inside [0, 1]"
        assert np.array_equal(xs[:n], np.sort(xs[:n])), "forward half ascending"
        assert np.array_equal(xs[n:], xs[:n][::-1]), "band closes on itself"


def test_km_ci_greenwood_helper():
    t, e, g = _gen_surv_data(120, 0.6, 0.3)
    bt, up, lo = _km_ci(t[g == 0], e[g == 0])
    assert np.all(up >= lo), "upper bound must dominate lower"
    assert np.all(up <= 1.0 + 1e-9) and np.all(lo >= 0.0)

    bt_b, up_b, lo_b = _km_ci(t[g == 0], e[g == 0], z=1.0)
    assert np.trapezoid(up_b - lo_b, bt_b) <= np.trapezoid(up - lo, bt), (
        "narrower multiplier must give a tighter band"
    )


def test_km_ci_tightens_with_sample_size():
    t, e, g = _gen_surv_data(400, 0.5, 0.2)
    bt, up, lo = _km_ci(t[g == 0], e[g == 0])
    t2, e2, g2 = _gen_surv_data(40, 0.5, 0.2)
    bt2, up2, lo2 = _km_ci(t2[g2 == 0], e2[g2 == 0])
    assert np.trapezoid(up - lo, bt) <= np.trapezoid(up2 - lo2, bt2), (
        "larger n must give a tighter CI"
    )


def test_area_chart_sorted_x():
    df = pd.DataFrame(
        {"t": [5.0, 1.0, 3.0, 4.0, 2.0, 0.0], "v": [1, 2, 3, 4, 5, 6]}
    )
    res = make_chart(df, "Area Chart", {"x": "t", "y": "v"}, {})
    _json_safe(res)
    traces = [t for t in res["data"] if t["type"] == "scatter"]
    xs, _ = _x_and_y(traces[0])
    xs = xs[np.isfinite(xs)]
    assert np.all(np.diff(xs) >= 0), "area chart x must be ascending after fix"


def _scatter_coords(res, axis):
    tr = next(t for t in res["data"] if t["type"] == "scatter")
    return _fa(tr[axis])


def test_ln_sqrt_axis_transforms():
    base = pd.DataFrame(
        {"x": [1.0, 2.0, 4.0, 10.0, 25.0], "y": [1.0, 4.0, 9.0, 16.0, 49.0]}
    )
    res = make_chart(
        base, "Scatter Plot", {"x": "x", "y": "y"},
        {"x_scale": "ln", "y_scale": "square root"},
    )
    _json_safe(res)
    xl = _scatter_coords(res, "x")
    yl = _scatter_coords(res, "y")
    assert np.allclose(xl, np.log(base["x"].to_numpy())), "ln(x) coordinates"
    assert np.allclose(yl, np.sqrt(base["y"].to_numpy())), "sqrt(y) coordinates"

    xaxis = res["layout"]["xaxis"]
    assert xaxis.get("type", "linear") == "linear", "transformed axes stay linear"
    tv = np.asarray(xaxis.get("tickvals", []), dtype=float)
    tt = np.asarray(xaxis.get("ticktext", []), dtype=float)
    assert len(tv) >= 4, "axis must keep several ticks"
    assert np.allclose(np.exp(tv), tt), "tick labels must be original units"


def test_ln_sqrt_invalid_domains_become_nan():
    bad = pd.DataFrame({"x": [0.0, -1.0, 5.0], "y": [1.0, 2.0, 3.0]})
    res = make_chart(
        bad, "Scatter Plot", {"x": "x", "y": "y"},
        {"x_scale": "square root", "y_scale": "ln"},
    )
    _json_safe(res)
    xv = _scatter_coords(res, "x")
    yv = _scatter_coords(res, "y")
    assert np.isnan(xv[1]), "negative value must map to NaN under sqrt"
    assert np.allclose(xv[2], np.sqrt(5.0)) and np.allclose(xv[0], 0.0)
    assert np.allclose(yv, np.log(bad["y"].to_numpy())), "ln of positives survives"


def test_value_counts_charts_pandas2_safe():
    gdf = pd.DataFrame({"g": ["b", "a", "b", "c", "a", "a"]})
    res_pie = make_chart(gdf, "Pie Chart", {"x": "g"}, {})
    _json_safe(res_pie)
    pie = next(t for t in res_pie["data"] if t["type"] == "pie")
    assert len(pie["labels"]) == 3

    res_par = make_chart(gdf, "Pareto Chart", {"x": "g"}, {})
    _json_safe(res_par)
    bar = next(t for t in res_par["data"] if t["type"] == "bar")
    vals = _fa(bar["y"])
    assert list(vals) == sorted(vals, reverse=True), "pareto must be descending"


def test_km_ci_result_remains_json_safe():
    res = kaplan_meier_graph({"show_95_ci": True}, None)
    _json_safe(res)