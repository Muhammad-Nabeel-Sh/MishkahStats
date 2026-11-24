"""Linked brushing: scatter points carry their table row position, so a box or
lasso selection maps back to dataset rows (Select Cases ``rowid IN (...)``)."""

import base64

import numpy as np
import pandas as pd

from graph_builder import make_chart


def _arr(v):
    if isinstance(v, dict) and "bdata" in v:
        a = np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"]))
        return a.reshape([int(k) for k in str(v["shape"]).split(",")]) if "shape" in v else a
    return np.asarray(v)


def _rows(trace):
    cd = _arr(trace["customdata"])
    return [int(c[0]) for c in cd.reshape(len(cd), -1)]


def test_scatter_points_carry_row_positions():
    df = pd.DataFrame({"x": [3.0, 1.0, 2.0, 5.0, 4.0, 6.0],
                       "y": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                       "g": ["a", "b", "a", "b", "a", "b"]})
    res = make_chart(df, "Scatter Plot", {"x": "x", "y": "y", "color": "g"}, {})
    seen = {}
    for t in res["data"]:
        if t.get("customdata") is None:
            continue
        xs = _arr(t["x"]).astype(float)
        for xv, r in zip(xs, _rows(t)):
            seen[r] = xv
    assert sorted(seen) == list(range(len(df)))
    for r, xv in seen.items():
        assert df["x"].iloc[r] == xv


def test_sampled_preview_has_no_row_ids():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [1.0, 4.0, 9.0]})
    res = make_chart(df, "Scatter Plot", {"x": "x", "y": "y"}, {"_sampled": True})
    assert all(t.get("customdata") is None for t in res["data"])


def test_bubble_rows_survive_the_size_filter():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "y": [4.0, 3.0, 2.0, 1.0], "s": [1.0, np.nan, 2.0, 3.0]})
    res = make_chart(df, "Bubble Plot", {"x": "x", "y": "y", "size": "s"}, {})
    rows = [r for t in res["data"] if t.get("customdata") is not None for r in _rows(t)]
    xs = [v for t in res["data"] if t.get("customdata") is not None for v in _arr(t["x"]).astype(float)]
    assert sorted(rows) == [0, 2, 3]
    for r, xv in zip(rows, xs):
        assert df["x"].iloc[r] == xv


def test_3d_and_marginal_plots_carry_rows():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [1.0, 4.0, 9.0], "z": [0.0, 1.0, 0.0]})
    for chart, mapping in (("3D Scatter Plot", {"x": "x", "y": "y", "z": "z"}),
                           ("Marginal Plot", {"x": "x", "y": "y"})):
        res = make_chart(df, chart, mapping, {})
        assert any(t.get("customdata") is not None for t in res["data"]), chart
