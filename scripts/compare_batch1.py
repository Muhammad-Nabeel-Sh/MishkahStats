"""Golden comparisons: new Phase 3 batch engine functions vs direct scipy.

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\compare_batch1.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from tests.nonparametric import kruskal_wallis, mann_whitney, one_sample_wilcoxon  # noqa: E402
from tests.parametric import one_sample_ttest, one_way_anova, paired_ttest  # noqa: E402

rng = np.random.default_rng(42)
x = rng.normal(10, 2, 60)
y = rng.normal(12, 2, 60)
paired2 = x + rng.normal(0.5, 1, 60)
df = pd.DataFrame({
    "a": np.concatenate([x, np.full(60, np.nan)]),
    "b": np.concatenate([paired2, np.full(60, np.nan)]),
    "grp": ["g1"] * 60 + ["g2"] * 60,
    "val": np.concatenate([x, y]),
})

failures = []


def check(label, got, ref, tol=1e-10):
    if not np.isclose(got, ref, rtol=tol, equal_nan=True):
        failures.append(f"{label}: engine={got!r} reference={ref!r}")
        return False
    return True


def check_rounded(label, got_str, ref, decimals=4):
    """Engine tables format values to `decimals` — compare at that precision."""
    got = float(got_str)
    ref_rounded = round(float(ref), decimals)
    if abs(got - ref_rounded) > 10 ** (-decimals) / 2 + 1e-9:
        failures.append(f"{label}: engine={got!r} reference(rounded)={ref_rounded!r}")
        return False
    return True


def check_p(label, got_str, ref):
    got = parse_p(got_str)
    if got_str.strip().startswith("p < "):
        ok = float(ref) < 0.001
    else:
        ok = np.isclose(got, ref, atol=5e-4)
    if not ok:
        failures.append(f"{label}: engine={got_str!r} reference={ref!r}")
    return ok


def parse_p(s: str) -> float:
    s = s.strip()
    if s.startswith("p < "):
        return float(s[4:]) / 2  # midpoint of (0, threshold)
    if s.startswith("p = "):
        return float(s[4:])
    return float(s)


def value_of(res, table_title, metric, col="Value"):
    for b in res["blocks"]:
        if b["type"] == "table" and b["title"] == table_title:
            for row in b["data"]:
                if row[0] == metric:
                    return row[1]
    raise KeyError(f"{table_title}/{metric} not found")


# one-sample t
res = one_sample_ttest(df, "d", "a", mu=10.0)
t, p = sps.ttest_1samp(x, 10.0)
check_rounded("1s-t t", value_of(res, "One-Sample t-Test", "t"), t)
check_p("1s-t p", value_of(res, "One-Sample t-Test", "p-value"), p)

# paired t
res = paired_ttest(df, "d", "a", "b")
t2, p2 = sps.ttest_rel(x, paired2)
check_rounded("paired t", value_of(res, "Paired Samples Test", "t"), t2)
check_p("paired p", value_of(res, "Paired Samples Test", "p-value"), p2)

# one-way ANOVA
res = one_way_anova(df, "d", "val", "grp")
f, p3 = sps.f_oneway(x, y)
check_rounded("anova F", value_of(res, "ANOVA", "F"), f)
check_p("anova p", value_of(res, "ANOVA", "p-value"), p3)

# Mann-Whitney
res = mann_whitney(df, "d", "val", "grp", group1="g1", group2="g2")
u, p4 = sps.mannwhitneyu(x, y, alternative="two-sided")
check_rounded("mw U", value_of(res, "Mann-Whitney U Test", "U"), u)

# Kruskal-Wallis
res = kruskal_wallis(df, "d", "val", "grp")
h, p5 = sps.kruskal(x, y)
check_rounded("kw H", value_of(res, "Kruskal-Wallis Test", "H"), h)

# one-sample Wilcoxon
res = one_sample_wilcoxon(df, "d", "a", mu=10.0)
w, p6 = sps.wilcoxon(x - 10.0, alternative="two-sided")
check_rounded("wilcoxon W", value_of(res, "Wilcoxon Signed-Rank Test (one-sample)", "W"), w)

if failures:
    print(f"FAIL: {len(failures)} mismatches")
    for f in failures:
        print("  ", f)
    sys.exit(1)
print("PASS: all Phase 3 batch-1 tests match direct scipy computation.")
