"""Laboratory QC (Westgard rules, sigma) and reference intervals (CLSI EP28-A3c).

Westgard rules are checked on sequences built to break exactly one rule each;
reference limits against their definitions (rank percentiles, binomial order
statistics, normal theory) and CLSI's published rank table.
"""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from analyzer import TEST_REGISTRY
from tests.lab_qc import westgard
from tests.reference_intervals import dixon_reed, harris_boyd, order_ci_ranks, percentile_rank


@pytest.mark.parametrize("z, at, rule", [
    ([0.1, -0.2, 3.4], 2, "1-3s"),
    ([0.3, 2.3, 2.6], 2, "2-2s"),
    ([0.0, 1.2, 1.4, 1.1, 1.3], 4, "4-1s"),
    ([0.4] * 10, 9, "10-x"),
    ([0.1, 2.4], 1, "1-2s"),
])
def test_each_rule_fires_where_it_should(z, at, rule):
    hits = westgard(np.array(z, dtype=float))
    assert rule in hits[at]
    assert not any(rule in h for h in hits[:at])  # it fires first where the pattern completes


def test_r4s_needs_both_sides_in_one_run():
    z = np.array([2.5, -2.3, 0.2, 0.1])
    runs = np.array(["r1", "r1", "r2", "r2"])
    mats = np.array(["L1", "L2", "L1", "L2"])
    hits = westgard(z, runs, mats)
    assert "R-4s" in hits[0] and "R-4s" in hits[1] and not hits[2]
    assert "1-2s" not in hits[0]  # a rejection replaces the warning


def test_lab_qc_counts_rejections_and_the_sigma_metric():
    df = pd.DataFrame({"x": [100, 101, 99, 100, 103.5, 100, 102.2, 102.3, 100, 100]})
    res = TEST_REGISTRY["lab_qc"]["run"](df=df, dataset_id="d", value="x", target_mean=100, target_sd=1, tea=10, bias=2)
    viol = next(b for b in res["blocks"] if b.get("title") == "Westgard Rule Violations")["data"]
    rules = {row[0]: row[5] for row in viol}
    assert rules[5] == "1-3s" and "2-2s" in rules[8]
    sigma = next(b for b in res["blocks"] if b.get("title") == "Sigma Metric")["data"][0]
    assert sigma[4] == pytest.approx((10 - 2) / 1.0)  # CV = 1 / 100 = 1%


def test_rank_percentiles_follow_clsi():
    x = np.arange(1, 240, dtype=float)  # n = 239: rank 0.025 * 240 = 6
    assert percentile_rank(x, 0.025) == 6.0 and percentile_rank(x, 0.975) == 234.0
    x = np.arange(1, 120, dtype=float) * 2  # n = 119: rank 3, value 6
    assert percentile_rank(x, 0.025) == pytest.approx(6.0)


def test_confidence_ranks_match_clsi_table_and_cover_90_percent():
    # CLSI EP28-A3c, Table 8: for n = 120 the 90% CI of the lower limit runs from rank 1 to rank 7.
    assert order_ci_ranks(120, 0.025) == (1, 7)
    for n in (120, 200, 400, 1000):
        j, k = order_ci_ranks(n, 0.025)
        cover = stats.binom.cdf(k - 1, n, 0.025) - stats.binom.cdf(j - 1, n, 0.025)
        assert cover >= 0.90


def test_parametric_limits_and_their_intervals():
    rng = np.random.default_rng(4)
    x = rng.normal(140, 2.5, 200)
    res = TEST_REGISTRY["reference_intervals"]["run"](df=pd.DataFrame({"na": x}), dataset_id="d", value="na",
                                                      method="parametric", outliers="none")
    row = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Reference Interval"))["data"][0]
    m, s, z = x.mean(), x.std(ddof=1), stats.norm.ppf(0.975)
    assert row[2] == pytest.approx(m - z * s, rel=1e-12) and row[4] == pytest.approx(m + z * s, rel=1e-12)
    se = s * np.sqrt(1 / 200 + z ** 2 / (2 * 199))
    lo = float(row[3].strip("[]").split(",")[0])
    assert lo == pytest.approx(m - z * s - stats.norm.ppf(0.95) * se, rel=1e-4)


def test_outliers_and_partitioning():
    x = np.r_[np.linspace(10, 20, 50), 45.0]
    assert dixon_reed(x) == [50]
    a, b = np.random.default_rng(1).normal(10, 1, 150), np.random.default_rng(2).normal(11, 1, 150)
    hb = harris_boyd(a, b)
    assert hb["partition"] and hb["z_crit"] == pytest.approx(3 * np.sqrt(150 / 120))


def test_nonparametric_interval_end_to_end():
    x = np.random.default_rng(3).lognormal(1, 0.3, 240)
    res = TEST_REGISTRY["reference_intervals"]["run"](df=pd.DataFrame({"v": x}), dataset_id="d", value="v")
    row = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Reference Interval"))["data"][0]
    xs = np.sort(x)
    # Ranks 0.025 * 241 = 6.025 and 0.975 * 241 = 234.975, interpolated between order statistics.
    assert row[2] == pytest.approx(xs[5] + 0.025 * (xs[6] - xs[5]), rel=1e-12)
    assert row[4] == pytest.approx(xs[233] + 0.975 * (xs[234] - xs[233]), rel=1e-12)
