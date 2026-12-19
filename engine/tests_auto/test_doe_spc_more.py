"""Taguchi arrays and S/N analysis, desirability optimisation, zone charts and
pre-control, checked against their definitions and hand calculations."""

import numpy as np
import pandas as pd
import pytest

from analyzer import TEST_REGISTRY
from calculators import taguchi
from calculators.doe import doe_calculate
from tests.doe_extra import individual_d, overall_d, parse_goals
from tests.spc_ts_extra import precontrol_run, precontrol_zone, zone_scores


def _run(test_id, df, **params):
    return TEST_REGISTRY[test_id]["run"](df, "ds", **params)


def _text(res):
    return " ".join(str(b.get("content", "")) for b in res["blocks"])


@pytest.mark.parametrize("name,runs,cols", [("L4", 4, 3), ("L8", 8, 7), ("L12", 12, 11), ("L16", 16, 15),
                                            ("L9", 9, 4), ("L27", 27, 13)])
def test_arrays_are_orthogonal_and_balanced(name, runs, cols):
    a = taguchi.array(name)
    assert a.shape == (runs, cols)
    assert taguchi.is_orthogonal(a)
    for j in range(cols):
        assert len(set(np.unique(a[:, j], return_counts=True)[1])) == 1


def test_smallest_array_and_design_method():
    assert taguchi.smallest(4, 3) == "L9"
    assert taguchi.smallest(5, 3) == "L27"
    assert taguchi.smallest(7, 2) == "L8"
    res = doe_calculate({"method": "taguchi", "factors": "A, B, C, D", "levels": "3", "randomize": False})
    sheet = next(b for b in res["blocks"] if b.get("title") == "Run sheet")
    assert len(sheet["data"]) == 9


def test_sn_ratios_match_their_definitions():
    y = np.array([10.0, 12.0, 11.0])
    assert taguchi.sn_ratio(y, "larger") == pytest.approx(-10 * np.log10(np.mean(1 / y ** 2)))
    assert taguchi.sn_ratio(y, "smaller") == pytest.approx(-10 * np.log10(np.mean(y ** 2)))
    assert taguchi.sn_ratio(y, "nominal") == pytest.approx(10 * np.log10(y.mean() ** 2 / y.var(ddof=1)))


def test_taguchi_analysis_finds_the_best_levels():
    a = taguchi.array("L9")
    rng = np.random.default_rng(2)
    # Response rises with A and falls with B; C and D do nothing.
    base = 20 + 3 * a[:, 0] - 2 * a[:, 1]
    df = pd.DataFrame({"A": a[:, 0] + 2, "B": a[:, 1] + 2, "C": a[:, 2] + 2, "D": a[:, 3] + 2,
                       "r1": base + rng.normal(0, 0.2, 9), "r2": base + rng.normal(0, 0.2, 9)})
    res = _run("taguchi_analysis", df, factors=["A", "B", "C", "D"], responses=["r1", "r2"], sn="larger")
    assert "A = 3" in _text(res) and "B = 1" in _text(res)
    t = next(b for b in res["blocks"] if b.get("title") == "Response Table for S/N Ratios")
    ranks = {r[0]: r[-2] for r in t["data"]}
    assert ranks["A"] == 1 and ranks["B"] == 2


def test_desirability_functions():
    g = parse_goals("y: max 10 20; z: target 5 4 6 weight 2; w: min 1 3", ["y", "z", "w"])
    assert individual_d(15, g["y"]) == pytest.approx(0.5)
    assert individual_d(25, g["y"]) == 1 and individual_d(5, g["y"]) == 0
    assert individual_d(5, g["z"]) == 1 and individual_d(4.5, g["z"]) == pytest.approx(0.5)
    assert individual_d(2, g["w"]) == pytest.approx(0.5)
    assert overall_d([0.5, 1.0, 0.5], [1, 2, 1]) == pytest.approx((0.5 * 1 * 0.5) ** (1 / 4))
    assert overall_d([0.5, 0.0], [1, 1]) == 0


def test_desirability_finds_a_known_optimum():
    # y peaks at x1 = 0.3, x2 = -0.2; z increases with x1. Goal: maximise y, keep z near 0.3.
    g = np.linspace(-1, 1, 5)
    X = np.array([(a, b) for a in g for b in g])
    df = pd.DataFrame({"x1": X[:, 0], "x2": X[:, 1]})
    df["y"] = 10 - (df.x1 - 0.3) ** 2 - (df.x2 + 0.2) ** 2
    df["z"] = df.x1
    res = _run("doe_desirability", df, factors=["x1", "x2"], responses=["y", "z"],
               goals="y: max 8 10; z: target 0.3 -1 1")
    opt = {r[0]: r[1] for r in next(b for b in res["blocks"] if b.get("title") == "Optimal Settings")["data"]}
    assert opt["x1"] == pytest.approx(0.3, abs=1e-3)
    assert opt["x2"] == pytest.approx(-0.2, abs=1e-3)


def test_zone_scores_accumulate_and_restart_on_crossing():
    x = [0.5, 1.5, 2.5, -0.5, 3.5]
    s = zone_scores(x, 0.0, 1.0)
    assert list(s) == [1, 3, 7, -1, 8]
    df = pd.DataFrame({"m": [0.5, 1.5, 2.5, 1.2, -0.5, 0.2, -0.3, 0.1, 0.4, -0.2]})
    res = _run("quality_zone_chart", df, measure="m")
    assert "Zone chart" in [b.get("title") for b in res["blocks"]]


def test_precontrol_rules():
    lsl, usl = 0.0, 8.0  # green 2..6, yellow 0..2 and 6..8
    assert [precontrol_zone(v, lsl, usl) for v in (4, 1, 7, 9)] == ["green", "yellow", "yellow", "red"]
    seq = [4, 4, 4, 4, 4,  # qualify
           4, 7,           # green + yellow: continue
           7, 7.5,         # two yellows, same side: adjust
           4, 4, 4, 4, 4,  # requalify
           1, 7]           # yellows on opposite sides: stop
    ev = [d for _, d in precontrol_run(seq, lsl, usl)]
    assert ev[0].startswith("qualified")
    assert ev[1] == "continue"
    assert ev[2].startswith("adjust")
    assert ev[3].startswith("qualified again")
    assert ev[4].startswith("stop: yellows on opposite sides")


def test_zone_chart_with_subgroups_charts_means_with_sigma_of_the_mean():
    """With a subgroup column the zone chart plots subgroup means, with
    sigma = s-bar / c4(n) / sqrt(n); c4 from its gamma-function definition."""
    import math
    rng = np.random.default_rng(5)
    df = pd.DataFrame({"sg": np.repeat(np.arange(20), 5), "m": rng.normal(10, 1, 100)})
    res = _run("quality_zone_chart", df, measure="m", subgroup="sg")
    assert res.get("title") == "Zone Chart", _text(res)
    groups = [g["m"].to_numpy() for _, g in df.groupby("sg")]
    sbar = np.mean([g.std(ddof=1) for g in groups])
    c4 = math.sqrt(2 / 4) * math.gamma(5 / 2) / math.gamma(4 / 2)
    sigma = sbar / c4 / math.sqrt(5)
    zone = next(b for b in res["blocks"] if b.get("title") == "Zone chart" and b.get("type") == "table")
    assert f"σ {sigma:.4f}" in zone["footnote"]
