"""Custom Tables (tests/custom_tables.py): counts, percentages and significance letters.

Letters are checked against statsmodels' pooled two-proportion z test and a
pooled-variance t test computed here, with SPSS's Bonferroni adjustment.
"""

import itertools

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

from analyzer import TEST_REGISTRY


def _run(df, **params):
    return TEST_REGISTRY["custom_tables"]["run"](df=df, dataset_id="d", **params)


def _data(seed=8):
    rng = np.random.default_rng(seed)
    n = 600
    arm = rng.choice(["A-drug", "B-placebo", "C-other"], n, p=[0.35, 0.35, 0.3])
    p_yes = np.select([arm == "A-drug", arm == "B-placebo"], [0.6, 0.35], 0.45)
    outcome = np.where(rng.random(n) < p_yes, "yes", "no")
    sex = rng.choice(["F", "M"], n)
    score = rng.normal(np.select([arm == "A-drug", arm == "B-placebo"], [12.0, 10.0], 10.4), 3)
    return pd.DataFrame({"arm": arm, "outcome": outcome, "sex": sex, "score": score})


def _cells(block, label):
    return next(r for r in block["data"] if str(r[0]).strip() == label)


def test_counts_percentages_and_proportion_letters():
    df = _data()
    res = _run(df, rows=["outcome"], columns=["arm"])
    block = next(b for b in res["blocks"] if b.get("title") == "Custom Table")
    row = _cells(block, "yes")
    arms = ["A-drug", "B-placebo", "C-other"]
    counts = np.array([((df.arm == a) & (df.outcome == "yes")).sum() for a in arms])
    totals = np.array([(df.arm == a).sum() for a in arms])
    expected = [""] * 3
    for i, j in itertools.combinations(range(3), 2):
        _, p = proportions_ztest([counts[i], counts[j]], [totals[i], totals[j]])
        if min(1, 3 * p) < 0.05:
            w = i if counts[i] / totals[i] > counts[j] / totals[j] else j
            expected[w] += "ABC"[j if w == i else i]
    for k in range(3):
        text = row[1 + k]
        assert text.startswith(f"{counts[k]} ({100 * counts[k] / totals[k]:.1f}%)")
        assert text.split("%)")[1].strip() == expected[k]
    assert expected[0]  # the drug arm is larger than at least one other: the test is not vacuous


def test_mean_letters_use_the_pooled_variance():
    df = _data()
    res = _run(df, scale=["score"], columns=["arm"])
    block = next(b for b in res["blocks"] if b.get("title") == "Custom Table: Summaries")
    row = _cells(block, "Mean")
    groups = [df.score[df.arm == a].to_numpy() for a in ["A-drug", "B-placebo", "C-other"]]
    dfe = sum(len(g) for g in groups) - 3
    pooled = sum(((g - g.mean()) ** 2).sum() for g in groups) / dfe
    expected = [""] * 3
    for i, j in itertools.combinations(range(3), 2):
        t = (groups[i].mean() - groups[j].mean()) / np.sqrt(pooled * (1 / len(groups[i]) + 1 / len(groups[j])))
        if min(1, 3 * 2 * stats.t.sf(abs(t), dfe)) < 0.05:
            w = i if t > 0 else j
            expected[w] += "ABC"[j if w == i else i]
    for k in range(3):
        mean_text, *mark = row[1 + k].split(" ")
        assert float(mean_text) == pytest.approx(groups[k].mean(), abs=0.005)
        assert "".join(mark) == expected[k]


def test_nested_rows_and_stacked_banners():
    df = _data()
    res = _run(df, rows=["sex", "outcome"], columns=["arm", "sex"], nesting="nested", sig_test=False)
    block = next(b for b in res["blocks"] if b.get("title") == "Custom Table")
    names = [c["name"] for c in block["columns"]]
    assert "arm: A-drug (A)" in names and "sex: F (A)" in names and names[-1] == "Total"
    row = _cells(block, "F › yes")
    n = ((df.sex == "F") & (df.outcome == "yes")).sum()
    assert row[-1].startswith(f"{n} (")


def test_requests_that_cannot_work_are_explained():
    df = _data()
    assert "at least one column" in _run(df, rows=["outcome"])["blocks"][0]["content"]
    assert "must be numeric" in _run(df, scale=["arm"], columns=["sex"])["blocks"][0]["content"]
