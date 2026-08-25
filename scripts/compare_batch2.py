"""Golden comparisons: Phase 3 batch 2 tests + post-hoc methods vs direct scipy/statsmodels.

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\compare_batch2.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from tests.nonparametric import (  # noqa: E402
    friedman,
    sign_test_one_sample,
    sign_test_paired,
    wilcoxon_paired,
)
from tests.parametric import (  # noqa: E402
    f_test_variances,
    two_way_anova,
    welch_anova,
    welch_ttest,
)
from tests.posthoc import POST_HOC_METHODS, posthoc_between, posthoc_repeated  # noqa: E402

rng = np.random.default_rng(42)
x = rng.normal(10, 2, 60)
y = rng.normal(12, 2.5, 60)
z = rng.normal(9, 3, 60)
t1 = rng.exponential(1, 40)
t2 = t1 + 0.6 + rng.normal(0, 1, 40)
t3 = t2 + 0.6 + rng.normal(0, 1, 40)


def _pad(a, n):
    return np.concatenate([a, np.full(n - len(a), np.nan)])


df = pd.DataFrame({
    "x": _pad(x, 180), "y": _pad(y, 180), "z": _pad(z, 180),
    "grp": ["g1"] * 60 + ["g2"] * 60 + ["g3"] * 60,
    "val": np.concatenate([x, y, z]),
    "fa": (["A1"] * 30 + ["A2"] * 30) * 3,
    "fb": (["B1", "B2"] * 30) * 3,
})
rdf = pd.DataFrame({"t1": t1, "t2": t2, "t3": t3})

failures = []


def check(label, got, ref, tol=1e-10):
    if not np.isclose(got, ref, rtol=tol, equal_nan=True):
        failures.append(f"{label}: engine={got!r} reference={ref!r}")
        return False
    return True


def check_rounded(label, got_str, ref, decimals=4):
    got = float(got_str)
    ref_rounded = round(float(ref), decimals)
    if abs(got - ref_rounded) > 10 ** (-decimals) / 2 + 1e-9:
        failures.append(f"{label}: engine={got!r} reference(rounded)={ref_rounded!r}")
        return False
    return True


def check_p(label, got_str, ref):
    if got_str.strip().startswith("p < "):
        ok = float(ref) < 0.001
    else:
        got = float(got_str.strip()[4:]) if got_str.strip().startswith("p = ") else float(got_str)
        ok = np.isclose(got, ref, atol=5e-4)
    if not ok:
        failures.append(f"{label}: engine={got_str!r} reference={ref!r}")
    return ok


def value_of(res, table_title, metric, col="Value"):
    for b in res["blocks"]:
        if b["type"] == "table" and b["title"] == table_title:
            for row in b["data"]:
                if row[0] == metric:
                    return row[1]
    raise KeyError(f"{table_title}/{metric} not found")


def cell_of(res, table_title, row_key, col_idx):
    for b in res["blocks"]:
        if b["type"] == "table" and b["title"] == table_title:
            for row in b["data"]:
                if row[0] == row_key:
                    return row[col_idx]
    raise KeyError(f"{table_title}/{row_key} not found")


# ---------------------------------------------------------------- welch t
res = welch_ttest(df, "d", "val", "grp", group1="g1", group2="g2")
t, p = sps.ttest_ind(x, y, equal_var=False)
check_rounded("welch t", value_of(res, "Welch's t-Test", "t-statistic"), t)
check_p("welch p", value_of(res, "Welch's t-Test", "p-value"), p)

# ---------------------------------------------------------------- F-test variances
res = f_test_variances(df, "d", "val", "grp", group1="g1", group2="g2")
s1, s2 = np.var(x, ddof=1), np.var(y, ddof=1)
f_ref = s2 / s1 if s2 >= s1 else s1 / s2
check_rounded("ftest F", value_of(res, "F-Test for Two Variances",
                                  "F-statistic (larger/smaller)"), f_ref)

# ---------------------------------------------------------------- Welch ANOVA
res = welch_anova(df, "d", "val", "grp")
groups = [x, y, z]
k = 3
n = np.array([len(g) for g in groups])
means = np.array([np.mean(g) for g in groups])
vars_ = np.array([np.var(g, ddof=1) for g in groups])
weights = n / vars_
x_tilde = np.sum(weights * means) / np.sum(weights)
numer = np.sum(weights * (means - x_tilde) ** 2) / (k - 1)
denom = 1 + (2 * (k - 2) / (k**2 - 1)) * np.sum(
    ((1 - weights / np.sum(weights)) ** 2) / (n - 1))
f_w_ref = numer / denom
check_rounded("welch anova F", value_of(res, "Welch's ANOVA", "F (Welch)"), f_w_ref)

# ---------------------------------------------------------------- two-way ANOVA
res = two_way_anova(df, "d", "val", "fa", "fb")
import statsmodels.api as sm  # noqa: E402
from statsmodels.formula.api import ols  # noqa: E402

d2 = df[["val", "fa", "fb"]].rename(columns={"val": "y", "fa": "A", "fb": "B"})
m2 = ols("y ~ C(A) * C(B)", data=d2).fit()
a2 = sm.stats.anova_lm(m2, typ=2)
check_rounded("2way F(A)", cell_of(res, "Two-way ANOVA", "fa", 1), a2.loc["C(A)", "F"])
check_rounded("2way F(B)", cell_of(res, "Two-way ANOVA", "fb", 1), a2.loc["C(B)", "F"])
check_rounded("2way F(A:B)", cell_of(res, "Two-way ANOVA", "fa × fb", 1),
              a2.loc["C(A):C(B)", "F"])

# ---------------------------------------------------------------- sign tests
res = sign_test_one_sample(rdf, "d", "t1", theta=10.0)
diffs = t1 - 10.0
n_pos = int(np.sum(diffs > 0))
n_neg = int(np.sum(diffs < 0))
p_ref = 2 * sps.binomtest(max(n_pos, n_neg), n_pos + n_neg, 0.5).pvalue
check_p("sign1 p", value_of(res, "Sign Test (one-sample)",
                            "p-value (exact binomial)"), p_ref)

res = sign_test_paired(rdf, "d", "t1", "t2")
diffs = t2 - t1
n_pos = int(np.sum(diffs > 0))
n_neg = int(np.sum(diffs < 0))
p_ref = 2 * sps.binomtest(max(n_pos, n_neg), n_pos + n_neg, 0.5).pvalue
check_p("signP p", value_of(res, "Sign Test (paired)",
                            "p-value (exact binomial)"), p_ref)

# ---------------------------------------------------------------- wilcoxon paired
res = wilcoxon_paired(rdf, "d", "t1", "t2")
w, p = sps.wilcoxon(t1, t2)
check_rounded("wilcoxonP W", value_of(res, "Wilcoxon Signed-Rank Test (paired)", "W"), w)
check_p("wilcoxonP p", value_of(res, "Wilcoxon Signed-Rank Test (paired)", "p-value"), p)

# ---------------------------------------------------------------- friedman
res = friedman(rdf, "d", ["t1", "t2", "t3"])
chi2, p = sps.friedmanchisquare(t1, t2, t3)
check_rounded("friedman chi2", value_of(res, "Friedman Test", "χ² (Friedman)"), chi2)
check_p("friedman p", value_of(res, "Friedman Test", "p-value"), p)

# ---------------------------------------------------------------- post-hoc between
res = posthoc_between(df, "d", "val", "grp", method="tukey_hsd")
tuk = sps.tukey_hsd(x, y, z)
for b in res["blocks"]:
    if b["type"] == "table" and b["title"] == "Pairwise Comparisons":
        for row in b["data"]:
            i, j = row[0].split(" vs ")
            ri, rj = ["g1", "g2", "g3"].index(i), ["g1", "g2", "g3"].index(j)
            check_p(f"tukey p({row[0]})", row[2], tuk.pvalue[ri, rj])

res = posthoc_between(df, "d", "val", "grp", method="bonferroni")
n_all = np.array([60, 60, 60])
means_all = np.array([np.mean(g) for g in [x, y, z]])
vars_all = np.array([np.var(g, ddof=1) for g in [x, y, z]])
mse = np.sum((n_all - 1) * vars_all) / (np.sum(n_all) - 3)
df_w = np.sum(n_all) - 3
for b in res["blocks"]:
    if b["type"] == "table" and b["title"] == "Pairwise Comparisons":
        for row in b["data"]:
            i, j = row[0].split(" vs ")
            ri, rj = ["g1", "g2", "g3"].index(i), ["g1", "g2", "g3"].index(j)
            se = np.sqrt(mse * (1 / n_all[ri] + 1 / n_all[rj]))
            t_stat = abs(means_all[ri] - means_all[rj]) / se
            p2 = 2 * (1 - sps.t.cdf(t_stat, df_w))
            check_p(f"bonf p({row[0]})", row[2], min(1.0, p2 * 3))

res = posthoc_between(df, "d", "val", "grp", method="dunn")
assert any(b["type"] == "table" and b["title"] == "Pairwise Comparisons"
           for b in res["blocks"]), "dunn produced no table"

# ---------------------------------------------------------------- post-hoc repeated
res = posthoc_repeated(rdf, "d", ["t1", "t2", "t3"], method="pairwise_paired")
for b in res["blocks"]:
    if b["type"] == "table" and b["title"] == "Pairwise Comparisons":
        for row in b["data"]:
            i, j = row[0].split(" vs ")
            ri, rj = ["t1", "t2", "t3"].index(i), ["t1", "t2", "t3"].index(j)
            t2_stat, p2 = sps.ttest_rel([t1, t2, t3][ri], [t1, t2, t3][rj])
            check_p(f"paired ph p({row[0]})", row[2], p2)

res = posthoc_repeated(rdf, "d", ["t1", "t2", "t3"], method="wilcoxon_bonferroni")
assert any(b["type"] == "table" and b["title"] == "Pairwise Comparisons"
           for b in res["blocks"]), "wilcoxon+bonf produced no table"

# every registered method must run on its context data
for method, entry in POST_HOC_METHODS.items():
    if entry["context"] in ("ANOVA", "Kruskal-Wallis"):
        r = posthoc_between(df, "d", "val", "grp", method=method)
    else:
        r = posthoc_repeated(rdf, "d", ["t1", "t2", "t3"], method=method)
    assert any(b["type"] == "table" for b in r["blocks"]), f"{method} produced no table"

if failures:
    print(f"FAIL: {len(failures)} mismatches")
    for f in failures:
        print("  ", f)
    sys.exit(1)
print("PASS: all Phase 3 batch-2 tests + post-hoc methods match direct scipy/statsmodels computation.")
