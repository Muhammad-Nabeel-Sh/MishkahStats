"""Golden comparisons: Phase 3 batch 4 categorical tests vs direct scipy/statsmodels.

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\compare_batch4.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from tests.categorical import (  # noqa: E402
    barnard_exact_test,
    binomial_test,
    boschloo_exact_test,
    chi_square_2x2,
    chi_square_gof,
    chi_square_independence,
    cmh_test,
    cochrans_q,
    fisher_exact_test,
    g_test_gof,
    mcnemar_test,
    multinomial_test,
    one_sample_proportion,
    poisson_gof,
    stuart_maxwell,
    two_sample_proportion,
)

rng = np.random.default_rng(42)
n = 300
outcome = (rng.random(n) < 0.6 - 0.15 * (np.where(rng.random(n) < 0.5, "A", "B") == "B")).astype(int)
grp = np.where(rng.random(n) < 0.5, "A", "B")
before = rng.choice(["low", "mid", "high"], n)
after = np.where(rng.random(n) < 0.35, rng.choice(["low", "mid", "high"], n), before)
b1 = rng.binomial(1, 0.5, n)
b2 = rng.binomial(1, 0.55, n)
b3 = rng.binomial(1, 0.6, n)
counts = rng.poisson(3, 200)
stratum = rng.choice(["S1", "S2"], n)

df = pd.DataFrame({
    "outcome": outcome,
    "grp": grp,
    "before": before,
    "after": after,
    "b1": b1, "b2": b2, "b3": b3,
    "counts": np.concatenate([counts, np.full(n - 200, np.nan)]),
    "stratum": stratum,
})

failures = []


def check(label, got, ref, tol=1e-10):
    if not np.isclose(got, ref, rtol=tol, equal_nan=True):
        failures.append(f"{label}: engine={got!r} reference={ref!r}")
        return False
    return True


def check_rounded(label, got_str, ref, decimals=4):
    try:
        got = float(got_str)
    except ValueError:
        failures.append(f"{label}: engine={got_str!r} reference={ref!r} (not numeric)")
        return False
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


def value_of(res, table_title, metric):
    for b in res["blocks"]:
        if b["type"] == "table" and b["title"] == table_title:
            for row in b["data"]:
                if row[0] == metric:
                    return row[1]
    raise KeyError(f"{table_title}/{metric} not found")


def ct(col1, col2):
    c = pd.crosstab(df[col1], df[col2])
    return c.values.astype(float)


# ---------------------------------------------------------------- one-sample proportion
k_out = int((df["outcome"] == 1).sum())
res = one_sample_proportion(df, "d", "outcome", success=1, p0=0.5)
ref = sps.binomtest(k_out, n, 0.5, alternative="two-sided")
check_p("prop p", value_of(res, "One-Sample Proportion Test", "Exact p-value (binomial)"),
        ref.pvalue)
z_ref = (k_out / n - 0.5) / np.sqrt(0.25 / n)
check_rounded("prop z", value_of(res, "One-Sample Proportion Test", "z-approximation"), z_ref)

# ---------------------------------------------------------------- binomial test
res = binomial_test(df, "d", "outcome", success=1, p0=0.5)
ref = sps.binomtest(k_out, n, 0.5)
check_p("binom p", value_of(res, "Binomial Test (Exact)", "Exact p-value"), ref.pvalue)

# ---------------------------------------------------------------- multinomial
vc = df["before"].value_counts()
res = multinomial_test(df, "d", "before")
chi2_ref, p_ref = sps.chisquare(vc.to_numpy())
check_rounded("multinom chi2", value_of(res, "Test Result", "χ²"), chi2_ref)
check_p("multinom p", value_of(res, "Test Result", "p-value"), p_ref)

# ---------------------------------------------------------------- chi-square GOF
res = chi_square_gof(df, "d", "before")
check_rounded("gof chi2", value_of(res, "Test Result", "χ²"), chi2_ref)

# ---------------------------------------------------------------- poisson GOF
x = counts
lam = np.mean(x)
max_k = int(np.max(x))
bins = np.arange(max_k + 1)
obs = np.array([np.sum(x == k) for k in bins], dtype=float)
exp = np.array([sps.poisson.pmf(k, lam) for k in bins]) * len(x)
while len(exp) > 1 and exp[-1] < 1.0:
    obs[-2] += obs[-1]
    exp[-2] += exp[-1]
    obs, exp = obs[:-1], exp[:-1]
exp = np.maximum(exp, 0.5)
exp = exp * (obs.sum() / exp.sum())
chi2_pois, p_pois = sps.chisquare(obs, exp)
res = poisson_gof(df, "d", "counts")
check_rounded("poisson chi2", value_of(res, "Test Result", "χ²"), chi2_pois)
check_p("poisson p", value_of(res, "Test Result", "p-value"), p_pois)

# ---------------------------------------------------------------- chi-square 2x2
t22 = ct("outcome", "grp")
res = chi_square_2x2(df, "d", "outcome", "grp")
chi2_ref, p_ref, dof_ref, _ = sps.chi2_contingency(t22)
check_rounded("2x2 chi2", value_of(res, "Chi-Square Test (2×2)", "χ²"), chi2_ref)
check_p("2x2 p", value_of(res, "Chi-Square Test (2×2)", "p-value"), p_ref)

# ---------------------------------------------------------------- independence
res = chi_square_independence(df, "d", "outcome", "grp")
chi2_ref, p_ref, *_ = sps.chi2_contingency(t22, correction=False)
check_rounded("indep chi2", value_of(res, "Chi-Square Test of Independence", "χ²"), chi2_ref)
check_p("indep p", value_of(res, "Chi-Square Test of Independence", "p-value"), p_ref)

# ---------------------------------------------------------------- McNemar
from statsmodels.stats.contingency_tables import mcnemar  # noqa: E402

tm = ct("b1", "b2")
if tm.shape == (2, 2):
    res = mcnemar_test(df, "d", "b1", "b2")
    ref = mcnemar(tm, exact=False, correction=True)
    check_rounded("mcnemar chi2", value_of(res, "McNemar's Test", "χ²"), ref.statistic)
    check_p("mcnemar p", value_of(res, "McNemar's Test", "p-value"), ref.pvalue)

# ---------------------------------------------------------------- Cochran's Q
from statsmodels.stats.contingency_tables import cochrans_q as sm_cochrans_q  # noqa: E402

data_q = df[["b1", "b2", "b3"]].to_numpy()
res = cochrans_q(df, "d", ["b1", "b2", "b3"])
ref = sm_cochrans_q(data_q)
check_rounded("cochran Q", value_of(res, "Cochran's Q Test", "Q"), ref.statistic)
check_p("cochran p", value_of(res, "Cochran's Q Test", "p-value"), ref.pvalue)

# ---------------------------------------------------------------- Fisher's exact
res = fisher_exact_test(df, "d", "outcome", "grp")
or_ref, p_ref = sps.fisher_exact(t22)
check_rounded("fisher OR", value_of(res, "Fisher's Exact Test", "Odds ratio"), or_ref)
check_p("fisher p", value_of(res, "Fisher's Exact Test", "p-value"), p_ref)

# ---------------------------------------------------------------- CMH
from statsmodels.stats.contingency_tables import StratifiedTable  # noqa: E402

tables_cmh = []
for s in ["S1", "S2"]:
    ssub = df[df["stratum"] == s]
    t = pd.crosstab(ssub["grp"], ssub["outcome"]).values.astype(float)
    tables_cmh.append(t)
res = cmh_test(df, "d", "outcome", "grp", "stratum")
st_ref = StratifiedTable(np.array(tables_cmh))
ref_stat = st_ref.test_null_odds()
check_rounded("cmh chi2", value_of(res, "Cochran-Mantel-Haenszel Test",
                                   "χ² (Mantel-Haenszel)"), ref_stat.statistic)
check_p("cmh p", value_of(res, "Cochran-Mantel-Haenszel Test", "p-value"),
        ref_stat.pvalue)

# ---------------------------------------------------------------- two-sample proportion
from statsmodels.stats.proportion import test_proportions_2indep  # noqa: E402

sub = df[["outcome", "grp"]].dropna()
g1_sub = sub[sub["grp"] == "A"]
g2_sub = sub[sub["grp"] == "B"]
s1, n1 = int((g1_sub["outcome"] == 1).sum()), len(g1_sub)
s2, n2 = int((g2_sub["outcome"] == 1).sum()), len(g2_sub)
res = two_sample_proportion(df, "d", "outcome", "grp", success=1, group1="A", group2="B")
ref = test_proportions_2indep(s1, n1, s2, n2, compare="diff")
check_rounded("2prop z", value_of(res, "Two-Sample Proportion Test", "z-statistic"),
              ref.statistic)
check_p("2prop p", value_of(res, "Two-Sample Proportion Test", "p-value"), ref.pvalue)

# ---------------------------------------------------------------- G-test
obs_g = vc.to_numpy(dtype=float)
exp_g = np.full_like(obs_g, obs_g.sum() / len(obs_g))
mask = obs_g > 0
g_ref = 2 * np.sum(obs_g[mask] * np.log(obs_g[mask] / exp_g[mask]))
res = g_test_gof(df, "d", "before")
check_rounded("gtest G", value_of(res, "Test Result", "G"), g_ref)

# ---------------------------------------------------------------- Barnard
from scipy.stats import barnard_exact  # noqa: E402

res = barnard_exact_test(df, "d", "outcome", "grp")
ref = barnard_exact(t22, alternative="two-sided")
check_p("barnard p", value_of(res, "Barnard's Exact Test", "p-value"), ref.pvalue)

# ---------------------------------------------------------------- Boschloo
from scipy.stats import boschloo_exact  # noqa: E402

res = boschloo_exact_test(df, "d", "outcome", "grp")
ref = boschloo_exact(t22, alternative="two-sided")
check_p("boschloo p", value_of(res, "Boschloo's Exact Test", "p-value (Boschloo)"),
        ref.pvalue)

# ---------------------------------------------------------------- Stuart-Maxwell
tsm = pd.crosstab(df["before"], df["after"]).values.astype(float)
k_sm = tsm.shape[0]
row_m = tsm.sum(axis=1)
col_m = tsm.sum(axis=0)
d = row_m - col_m
V = np.zeros((k_sm, k_sm))
for i in range(k_sm):
    for j in range(k_sm):
        if i == j:
            V[i, j] = row_m[i] + col_m[i] - 2 * tsm[i, i]
        else:
            V[i, j] = -(tsm[i, j] + tsm[j, i])
chi2_sm = d[:-1] @ np.linalg.inv(V[:-1, :-1]) @ d[:-1]
res = stuart_maxwell(df, "d", "before", "after")
check_rounded("sm chi2", value_of(res, "Stuart-Maxwell Test", "χ² (Stuart-Maxwell)"),
              chi2_sm)

if failures:
    print(f"FAIL: {len(failures)} mismatches")
    for f in failures:
        print("  ", f)
    sys.exit(1)
print("PASS: all Phase 3 batch-4 categorical tests match direct scipy/statsmodels computation.")
