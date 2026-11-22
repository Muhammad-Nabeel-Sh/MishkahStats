"""Large-data figures are drawn from summaries (figure_reduce.py)."""

import json

import numpy as np
import plotly.graph_objects as go
import pytest

from figure_reduce import LIMIT, reduce_figure
from results import figure


def test_a_box_of_a_million_values_becomes_five_numbers_per_group():
    rng = np.random.default_rng(1)
    y = rng.normal(0, 1, 1_000_000)
    g = np.where(np.arange(len(y)) % 2, "b", "a")
    block = figure("box", go.Figure(go.Box(y=y, x=g, boxpoints="outliers")))
    trace = block["plotly"]["data"][0]
    assert trace["x"] == ["a", "b"]
    for i, name in enumerate(["a", "b"]):
        v = y[g == name]
        q1, med, q3 = np.percentile(v, [25, 50, 75])
        assert trace["q1"][i] == pytest.approx(q1) and trace["median"][i] == pytest.approx(med)
        assert trace["q3"][i] == pytest.approx(q3)
        assert trace["upperfence"][i] == pytest.approx(v[v <= q3 + 1.5 * (q3 - q1)].max())
    assert len(json.dumps(block)) < 20_000  # the layout template; the million values were ~10 MB
    assert "Large data" in block["plotly"]["layout"]["annotations"][-1]["text"]


def test_histogram_bars_carry_the_counts_and_the_normalisation():
    x = np.random.default_rng(2).exponential(1, 200_000)
    block = figure("h", go.Figure(go.Histogram(x=x, histnorm="probability density")))
    trace = block["plotly"]["data"][0]
    assert trace["type"] == "bar"
    area = np.sum(np.array(trace["y"]) * np.array(trace["width"]))
    assert area == pytest.approx(1.0, rel=1e-9)
    assert len(trace["x"]) <= 200


def test_scatter_is_thinned_and_small_figures_are_untouched():
    n = 100_000
    fig = reduce_figure(go.Figure(go.Scatter(x=np.arange(n), y=np.arange(n) ** 0.5, mode="lines")).to_dict())
    assert len(fig["data"][0]["x"]) == LIMIT and fig["data"][0]["x"][-1] == n - 1
    small = figure("s", go.Figure(go.Box(y=[1, 2, 3])))
    assert "q1" not in small["plotly"]["data"][0] and not small["plotly"]["layout"].get("annotations")
