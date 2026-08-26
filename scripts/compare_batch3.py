"""Golden comparisons: Phase 3 batch 3 tests vs direct scipy/statsmodels.

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\compare_batch3.py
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
    brunner_munzel,
    jonckheere_terpstra,
    mann_kendall,
    moods_median,
    page_test,
    permutation_manova,
    two_sample_ks,
)
from tests.parametric import (  # noqa: E402
    ancova,
    hotelling_t2,
    manova,
    one_sample_z_test,
    repeated_measures_anova,
    tost_equivalence,
    yuen_ttest,
)

rng = np.random.default_rng(42)
x = rng.normal(10, 2, 60)
y = rng.normal(12, 2.5, 60)
z = rng.normal(9, 3, 60)
t1 = rng.normal(10, 2, 40)
t2 = t1 + rng.normal(0.8, 1, 40)
t3 = t2 + rng.normal(0.8, 1, 40)
series = np.cumsum(rng.normal(0.05, 1, 80)) + 50


def _pad(a, n):
    return np.concatenate([a, np.full(n - len(a), np.nan)])


df = pd.DataFrame({
    "val": np.concatenate([x, y, z]),
    "grp": ["g1"] * 60 + ["g2"] * 60 + ["g3"] * 60,
    "cov": rng.normal(50, 10, 180),
    "d1": np.concatenate([x, y, z]),
    "d2": np.concatenate([y, x + rng.normal(0, 1, 60), z]),
    "t1": _pad(t1, 180), "t2": _pad(t2, 180), "t3": _pad(t3, 180),
    "ts": _pad(series, 180),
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


def value_of(res, table_title, metric):
    for b in res["blocks"]:
        if b["type"] == "table" and b["title"] == table_title:
            for row in b["data"]:
                if row[0] == metric:
                    return row[1]
    raise KeyError(f"{table_title}/{metric} not found")


# ---------------------------------------------------------------- one-sample z
res = one_sample_z_test(rdf, "d", "t1", mu=10.0, sigma=2.0)
se_z = 2.0 / np.sqrt(40)
z_ref = (np.mean(t1) - 10.0) / se_z
p_ref = 2 * (1 - sps.norm.cdf(abs(z_ref)))
check_rounded("ztest z", value_of(res, "One-Sample z-Test", "z-statistic"), z_ref)
check_p("ztest p", value_of(res, "One-Sample z-Test", "p-value"), p_ref)

# ---------------------------------------------------------------- ANCOVA
res = ancova(df, "d", "val", "grp", "cov")
import statsmodels.api as sm  # noqa: E402
from statsmodels.formula.api import ols  # noqa: E402

d2 = df[["val", "grp", "cov"]].rename(columns={"val": "y", "grp": "g", "cov": "cov"})
m2 = ols("y ~ C(g) + cov", data=d2).fit()
a2 = sm.stats.anova_lm(m2, typ=2)
check_rounded("ancova F", value_of(res, "ANCOVA", "F (group)"), a2.loc["C(g)", "F"])
check_p("ancova p", value_of(res, "ANCOVA", "p-value"), a2.loc["C(g)", "PR(>F)"])
check_rounded("ancova beta", value_of(res, "ANCOVA", "Covariate β (cov)"), m2.params["cov"])

# ---------------------------------------------------------------- RM ANOVA
res = repeated_measures_anova(rdf, "d", ["t1", "t2", "t3"])
from statsmodels.stats.anova import AnovaRM  # noqa: E402

long = pd.DataFrame({
    "subject": np.tile(np.arange(40), 3),
    "time": np.repeat(["t1", "t2", "t3"], 40),
    "y": np.concatenate([t1, t2, t3]),
})
rm = AnovaRM(long, "y", "subject", within=["time"]).fit()
rmt = rm.anova_table
check_rounded("rmanova F", value_of(res, "Repeated Measures ANOVA", "F"),
              rmt.loc["time", "F Value"])
check_p("rmanova p", value_of(res, "Repeated Measures ANOVA", "p-value"),
        rmt.loc["time", "Pr > F"])

# ---------------------------------------------------------------- MANOVA
res = manova(df, "d", ["d1", "d2"], "grp")
G = [df.loc[df["grp"] == l, ["d1", "d2"]].to_numpy() for l in ["g1", "g2", "g3"]]
grand = np.mean(np.vstack(G), axis=0)
H = sum(len(g) * np.outer(np.mean(g, axis=0) - grand, np.mean(g, axis=0) - grand) for g in G)
E = sum((len(g) - 1) * np.cov(g, rowvar=False) for g in G)
wilks = np.linalg.det(E) / np.linalg.det(E + H)
n_tot = sum(len(g) for g in G)
p_dv = 2
f_man = ((1 - wilks) / wilks) * ((n_tot - p_dv - 1) / p_dv)
check_rounded("manova Wilks", value_of(res, "MANOVA (Wilks' Lambda)", "Wilks' Λ"), wilks)
check_rounded("manova F", value_of(res, "MANOVA (Wilks' Lambda)", "F-approx"), f_man)

# ---------------------------------------------------------------- TOST
res = tost_equivalence(df, "d", "val", "grp", group1="g1", group2="g2", delta=1.0)
n1, n2 = 60, 60
m1v, m2v = np.mean(x), np.mean(y)
s1v, s2v = np.std(x, ddof=1), np.std(y, ddof=1)
sp = np.sqrt(((n1 - 1) * s1v**2 + (n2 - 1) * s2v**2) / (n1 + n2 - 2))
se_t = sp * np.sqrt(1 / n1 + 1 / n2)
diff_t = m1v - m2v
df_t = n1 + n2 - 2
t_l = (diff_t + 1.0) / se_t
t_u = (diff_t - 1.0) / se_t
p_tost_ref = max(sps.t.cdf(t_l, df_t), 1 - sps.t.cdf(t_u, df_t))
check_p("tost p", value_of(res, "TOST Equivalence Test", "TOST p-value"), p_tost_ref)

# ---------------------------------------------------------------- Yuen
res = yuen_ttest(df, "d", "val", "grp", group1="g1", group2="g2", trim=0.2)


def yuen_ref(a, b, tr):
    n1, n2 = len(a), len(b)
    n1t, n2t = int(np.floor(n1 * tr)), int(np.floor(n2 * tr))
    xs, ys = np.sort(a), np.sort(b)
    xt = xs[n1t:-n1t] if n1t > 0 else xs
    yt = ys[n2t:-n2t] if n2t > 0 else ys
    h1, h2 = len(xt), len(yt)
    tx, ty = np.mean(xt), np.mean(yt)
    xw, yw = xs.copy(), ys.copy()
    if n1t > 0:
        xw[:n1t] = xs[n1t]
        xw[-n1t:] = xs[-n1t - 1]
    if n2t > 0:
        yw[:n2t] = ys[n2t]
        yw[-n2t:] = ys[-n2t - 1]
    d1 = (n1 - 1) * np.var(xw, ddof=1) / (h1 * (h1 - 1))
    d2 = (n2 - 1) * np.var(yw, ddof=1) / (h2 * (h2 - 1))
    tyu = (tx - ty) / np.sqrt(d1 + d2)
    df = (d1 + d2) ** 2 / (d1**2 / (h1 - 1) + d2**2 / (h2 - 1))
    p = 2 * (1 - sps.t.cdf(abs(tyu), df))
    return tyu, p


ty_ref, py_ref = yuen_ref(x, y, 0.2)
check_rounded("yuen t", value_of(res, "Yuen's Trimmed t-Test", "t (Yuen)"), ty_ref)
check_p("yuen p", value_of(res, "Yuen's Trimmed t-Test", "p-value"), py_ref)

# ---------------------------------------------------------------- Hotelling
res = hotelling_t2(df, "d", ["d1", "d2"], "grp", group1="g1", group2="g2")
H1 = df.loc[df["grp"] == "g1", ["d1", "d2"]].to_numpy()
H2 = df.loc[df["grp"] == "g2", ["d1", "d2"]].to_numpy()
mean1, mean2 = H1.mean(axis=0), H2.mean(axis=0)
diff_h = mean1 - mean2
Sp_h = ((59) * np.cov(H1, rowvar=False) + (59) * np.cov(H2, rowvar=False)) / 118
T2_ref = (60 * 60 / 120) * diff_h @ np.linalg.inv(Sp_h) @ diff_h
f_h = (120 - 2 - 1) / (2 * (120 - 2)) * T2_ref
check_rounded("hotelling T2", value_of(res, "Hotelling's T-Squared", "T²"), T2_ref)
check_rounded("hotelling F", value_of(res, "Hotelling's T-Squared", "F-approx"), f_h)

# ---------------------------------------------------------------- Mood
res = moods_median(df, "d", "val", "grp")
all_vals = np.concatenate([x, y, z])
gm = np.median(all_vals)
above = [np.sum(g > gm) for g in [x, y, z]]
below = [np.sum(g <= gm) for g in [x, y, z]]
chi2_ref, p_ref, *_ = sps.chi2_contingency(np.column_stack([above, below]))
check_rounded("mood chi2", value_of(res, "Mood's Median Test", "χ²"), chi2_ref)
check_p("mood p", value_of(res, "Mood's Median Test", "p-value"), p_ref)

# ---------------------------------------------------------------- Perm MANOVA
res = permutation_manova(df, "d", ["d1", "d2"], "grp", seed=42, n_perms=199)
Gp = [df.loc[df["grp"] == l, ["d1", "d2"]].to_numpy() for l in ["g1", "g2", "g3"]]
yp = np.vstack(Gp)
gpm = np.mean(yp, axis=0)
ss_b = sum(len(g) * np.sum((np.mean(g, axis=0) - gpm) ** 2) for g in Gp)
ss_t = np.sum((yp - gpm) ** 2)
ss_w = ss_t - ss_b
pf_ref = (ss_b / 2) / (ss_w / (180 - 3))
check_rounded("permanova F", value_of(res, "Permutation MANOVA", "Pseudo-F"), pf_ref)
p_perm_s = value_of(res, "Permutation MANOVA", "p-value (permutation)")
p_perm = float(p_perm_s.replace("p = ", "").replace("p < ", "0.0005"))
if not (0.0 < p_perm <= 1.0):
    failures.append(f"permanova p out of range: {p_perm}")

# ---------------------------------------------------------------- Brunner-Munzel
res = brunner_munzel(df, "d", "val", "grp", group1="g1", group2="g2")


def bm_ref(a, b):
    n1, n2 = len(a), len(b)
    R = sps.rankdata(np.concatenate([a, b]))
    R1, R2 = R[:n1], R[n1:]
    p_hat = (np.mean(R2) - (n2 + 1) / 2) / n1
    S_sq, S1_sq, S2_sq = np.var(R, ddof=1), np.var(R1, ddof=1), np.var(R2, ddof=1)
    sigma = (n1 * n2) * (S_sq / (n1 + n2)
                         - (S1_sq / n1 * (n1 - 1) + S2_sq / n2 * (n2 - 1))
                         / ((n1 + n2) * (n1 + n2 - 1)))
    sigma = max(sigma, 1e-10)
    W = (p_hat - 0.5) / np.sqrt(sigma) * np.sqrt(n1 * n2)
    num = (S1_sq / n1 + S2_sq / n2) ** 2
    den = (S1_sq / n1) ** 2 / (n1 - 1) + (S2_sq / n2) ** 2 / (n2 - 1)
    df = num / den
    p = 2 * (1 - sps.t.cdf(abs(W), df))
    return W, p


w_ref, pb_ref = bm_ref(x, y)
check_rounded("bm W", value_of(res, "Brunner-Munzel Test", "W"), w_ref)
check_p("bm p", value_of(res, "Brunner-Munzel Test", "p-value"), pb_ref)

# ---------------------------------------------------------------- 2-sample KS
res = two_sample_ks(df, "d", "val", "grp", group1="g1", group2="g3")
d_ks, p_ks = sps.ks_2samp(x, z)
check_rounded("ks D", value_of(res, "Two-Sample Kolmogorov-Smirnov Test", "D"), d_ks)
check_p("ks p", value_of(res, "Two-Sample Kolmogorov-Smirnov Test", "p-value"), p_ks)

# ---------------------------------------------------------------- Jonckheere
res = jonckheere_terpstra(df, "d", "val", "grp")
groups3 = [x, y, z]
J_ref = 0.0
for i in range(3):
    for j in range(i + 1, 3):
        u_stat, _ = sps.mannwhitneyu(groups3[i], groups3[j], alternative="less")
        J_ref += u_stat
n_total = 180
e_j = (n_total**2 - 3 * 60**2) / 4
var_j = (n_total**2 * (2 * n_total + 3) - 3 * 60**2 * (2 * 60 + 3)) / 72
z_ref = (J_ref - e_j) / np.sqrt(var_j)
check_rounded("jt J", value_of(res, "Jonckheere-Terpstra Test", "J"), J_ref)
check_rounded("jt z", value_of(res, "Jonckheere-Terpstra Test", "z-score"), z_ref)

# ---------------------------------------------------------------- Page
res = page_test(rdf, "d", ["t1", "t2", "t3"])
from scipy.stats import page_trend_test  # noqa: E402

pr = page_trend_test(rdf[["t1", "t2", "t3"]].to_numpy())
check_rounded("page L", value_of(res, "Page's L Test", "L"), pr.statistic)
check_p("page p", value_of(res, "Page's L Test", "p-value"), pr.pvalue)

# ---------------------------------------------------------------- Mann-Kendall
res = mann_kendall(pd.DataFrame({"ts": series}), "d", "ts")
n_mk = len(series)
S_ref = sum(np.sign(series[j] - series[i])
            for i in range(n_mk) for j in range(i + 1, n_mk))
var_s = n_mk * (n_mk - 1) * (2 * n_mk + 5) / 18
z_mk = (S_ref - np.sign(S_ref)) / np.sqrt(var_s)
check_rounded("mk S", value_of(res, "Mann-Kendall Trend Test", "S"), S_ref)
check_rounded("mk z", value_of(res, "Mann-Kendall Trend Test", "z-score"), z_mk)

if failures:
    print(f"FAIL: {len(failures)} mismatches")
    for f in failures:
        print("  ", f)
    sys.exit(1)
print("PASS: all Phase 3 batch-3 tests match direct scipy/statsmodels computation.")
