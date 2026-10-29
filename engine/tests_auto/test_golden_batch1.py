"""Golden engine-vs-scipy comparisons, promoted from scripts/compare_batch1.py
(audit S7).  Same data + tolerances as the original script, but as pytest
assertions so regressions fail CI instead of printing.)

"""

import numpy as np
import pandas as pd
from scipy import stats as sps

from tests.nonparametric import kruskal_wallis, mann_whitney, one_sample_wilcoxon
from tests.parametric import one_sample_ttest, one_way_anova, paired_ttest

rng = np.random.default_rng(42)
x = rng.normal(10, 2, 60)
y = rng.normal(12, 2, 60)
paired2 = x + rng.normal(0.5, 1, 60)
DF = pd.DataFrame(
    {
        "a": np.concatenate([x, np.full(60, np.nan)]),
        "b": np.concatenate([paired2, np.full(60, np.nan)]),
        "grp": ["g1"] * 60 + ["g2"] * 60,
        "val": np.concatenate([x, y]),
    }
)


def value_of(res, table_title, metric, col="Value"):
    for b in res["blocks"]:
        if b["type"] == "table" and b["title"] == table_title:
            for row in b["data"]:
                if row[0] == metric:
                    return row[1]
    raise KeyError(f"{table_title}/{metric} not found")


def parse_p(s: str) -> float:
    s = s.strip()
    if s.startswith("p < "):
        return float(s[4:]) / 2  # midpoint of (0, threshold)
    if s.startswith("p = "):
        return float(s[4:])
    return float(s)


def assert_rounded(got_str, ref, decimals=4):
    assert abs(float(got_str) - round(float(ref), decimals)) <= 10 ** (-decimals) / 2 + 1e-9


def assert_p(got_str, ref):
    if got_str.strip().startswith("p < "):
        assert float(ref) < 0.001
    else:
        assert np.isclose(parse_p(got_str), ref, atol=5e-4)


def test_one_sample_ttest():
    res = one_sample_ttest(DF, "d", "a", mu=10.0)
    t, p = sps.ttest_1samp(x, 10.0)
    assert_rounded(value_of(res, "One-Sample t-Test", "t"), t)
    assert_p(value_of(res, "One-Sample t-Test", "p-value"), p)


def test_paired_ttest():
    res = paired_ttest(DF, "d", "a", "b")
    t2, p2 = sps.ttest_rel(x, paired2)
    assert_rounded(value_of(res, "Paired Samples Test", "t"), t2)
    assert_p(value_of(res, "Paired Samples Test", "p-value"), p2)


def test_one_way_anova():
    res = one_way_anova(DF, "d", "val", "grp")
    f, p3 = sps.f_oneway(x, y)
    between = next(b for b in res["blocks"] if b.get("title") == "ANOVA")["data"][0]
    assert between[0] == "Between groups"
    assert np.isclose(between[4], f, rtol=1e-10)  # F, full precision
    assert_p(between[5], p3)


def test_mann_whitney():
    res = mann_whitney(DF, "d", "val", "grp", group1="g1", group2="g2")
    u, _ = sps.mannwhitneyu(x, y, alternative="two-sided")
    assert_rounded(value_of(res, "Mann-Whitney U Test", "U"), u)


def test_kruskal_wallis():
    res = kruskal_wallis(DF, "d", "val", "grp")
    h, _ = sps.kruskal(x, y)
    assert_rounded(value_of(res, "Kruskal-Wallis Test", "H"), h)


def test_one_sample_wilcoxon():
    res = one_sample_wilcoxon(DF, "d", "a", mu=10.0)
    w, p6 = sps.wilcoxon(x - 10.0, alternative="two-sided")
    assert_rounded(value_of(res, "Wilcoxon Signed-Rank Test (one-sample)", "W"), w)
    assert_p(value_of(res, "Wilcoxon Signed-Rank Test (one-sample)", "p-value"), p6)