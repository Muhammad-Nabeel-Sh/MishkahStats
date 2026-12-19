"""Mann-Whitney rank-biserial r: positive when group 1 tends to be higher.

Reference: r = P(X > Y) - P(X < Y), counted by brute force over every (group 1, group 2)
pair, ties counting for neither side (Kerby 2014; R effectsize::rank_biserial; the same
quantity as Cliff's delta). The count below uses no code from the app.
"""

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY
from tests.effects import effect_sizes_two_group
from tests.nonparametric import mann_whitney


def _brute(x, y):
    gt = sum(1 for a in x for b in y if a > b)
    lt = sum(1 for a in x for b in y if a < b)
    return (gt - lt) / (len(x) * len(y))


CASES = [
    # group 1 above group 2 in every pair: +1
    ([10, 11, 12, 13], [1, 2, 3], "two"),
    # group 1 below in every pair: -1
    ([1, 2, 3], [10, 11, 12, 13], "two"),
    # ties within and across groups
    ([3, 3, 4, 5, 5, 7], [1, 3, 3, 4, 6], "two"),
    # one-sided alternatives do not change the effect size
    ([2.5, 3.1, 4.8, 5.0, 6.2, 7.7, 8.1], [1.2, 2.5, 2.9, 3.3, 4.0], "greater"),
    ([2.5, 3.1, 4.8, 5.0, 6.2, 7.7, 8.1], [1.2, 2.5, 2.9, 3.3, 4.0], "less"),
    ([0.4, 1.9, 2.2, 2.2, 3.0], [1.0, 2.2, 2.6, 3.4, 3.9, 4.4], "less"),
]


def _frame(x, y):
    return pd.DataFrame({"val": list(x) + list(y), "grp": ["g1"] * len(x) + ["g2"] * len(y)})


def _rank_biserial(res):
    table = next(b for b in res["blocks"] if b.get("title") == "Mann-Whitney U Test")
    return float(next(row[1] for row in table["data"] if row[0] == "Rank-biserial r"))


def _cliff(res):
    table = next(b for b in res["blocks"] if b.get("title") == "Non-parametric / rank effect sizes")
    return float(next(row[1] for row in table["data"] if row[0] == "Cliff's δ"))


@pytest.mark.parametrize("x,y,tails", CASES)
def test_python_mann_whitney_rank_biserial_is_p_greater_minus_p_less(x, y, tails):
    res = mann_whitney(_frame(x, y), "d", "val", "grp", group1="g1", group2="g2", tails=tails)
    assert _rank_biserial(res) == pytest.approx(_brute(x, y), abs=5e-4)


@pytest.mark.parametrize("x,y,tails", CASES)
def test_rank_biserial_agrees_with_cliffs_delta(x, y, tails):
    mw = mann_whitney(_frame(x, y), "d", "val", "grp", group1="g1", group2="g2", tails=tails)
    es = effect_sizes_two_group(_frame(x, y), "d", "val", "grp", group1="g1", group2="g2")
    assert _rank_biserial(mw) == pytest.approx(_cliff(es), abs=5e-4)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.parametrize("x,y,tails", CASES)
def test_r_mann_whitney_rank_biserial_is_p_greater_minus_p_less(x, y, tails):
    res = TEST_REGISTRY["mann_whitney"]["run"](_frame(x, y), "d", dv="val", group="grp",
                                               group1="g1", group2="g2", tails=tails)
    assert res.get("_engine") == "R", res.get("_fallback_reason")
    assert _rank_biserial(res) == pytest.approx(_brute(x, y), abs=5e-4)
    step = next(s for s in res["steps"] if "rank-biserial" in s["title"].lower())
    assert f"{_brute(x, y):.4f}" in str(step)


def test_python_step_shows_the_conventional_formula():
    x, y = [10, 11, 12], [1, 2]
    res = mann_whitney(_frame(x, y), "d", "val", "grp", group1="g1", group2="g2")
    step = next(s for s in res["steps"] if "rank-biserial" in s["title"].lower())
    assert "1.0000" in str(step) and "-1.0000" not in str(step)
    assert np.isclose(_brute(x, y), 1.0)
