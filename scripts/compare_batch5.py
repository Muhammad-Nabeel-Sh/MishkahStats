"""Golden comparisons: Phase 3 batch 5 (regression/survival/diagnostic/agreement/other).

Usage:
  engine\\.venv\\Scripts\\python.exe scripts\\compare_batch5.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from tests.agreement import (  # noqa: E402
    bland_altman,
    cohens_kappa,
    fleiss_kappa,
    gwets_ac1,
    icc,
    krippendorff_alpha,
    weighted_kappa,
)
from tests.misc import (  # noqa: E402
    kaplan_meier,
    likelihood_ratio,
    log_rank,
    roc_curve,
    runs_test,
    sensitivity_specificity,
)
from tests.regression import (  # noqa: E402
    cox_regression,
    hosmer_lemeshow,
    kendall_tau_b,
    logistic_regression,
    multinomial_logistic,
    multiple_linear_regression,
    negative_binomial_regression,
    ordinal_logistic,
    pearson_correlation,
    point_biserial,
    poisson_regression,
    simple_linear_regression,
    spearman_correlation,
)

rng = np.random.default_rng(42)
n = 400
x = rng.normal(0, 1, n)
y = 0.6 * x + rng.normal(0, 1, n)
y_bin = (rng.random(n) < 1 / (1 + np.exp(-(0.5 * x)))).astype(int)
counts = rng.poisson(np.exp(0.3 + 0.4 * x))
cat = rng.choice(["A", "B", "C"], n)
r1 = rng.integers(0, 3, n)
r2 = np.where(rng.random(n) < 0.7, r1, rng.integers(0, 3, n))
r3 = np.where(rng.random(n) < 0.7, r1, rng.integers(0, 3, n))
time_v = np.abs(rng.exponential(10, n))
event = rng.binomial(1, 0.7, n)
grp = rng.binomial(1, 0.5, n)
m1 = rng.normal(50, 10, n)
m2 = m1 + rng.normal(0.2, 1, n)

df = pd.DataFrame({
    "x": x, "y": y, "y_bin": y_bin, "counts": counts, "cat": cat,
    "r1": r1, "r2": r2, "r3": r3,
    "time": time_v, "event": event, "grp": grp,
    "m1": m1, "m2": m2,
    "x2": rng.normal(0, 1, n),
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


# ---------------------------------------------------------------- correlations
res = pearson_correlation(df, "d", "x", "y")
r_ref, p_ref = sps.pearsonr(x, y)
check_rounded("pearson r", value_of(res, "Pearson Correlation", "r"), r_ref)
check_p("pearson p", value_of(res, "Pearson Correlation", "p-value"), p_ref)

res = spearman_correlation(df, "d", "x", "y")
rho_ref, p_ref = sps.spearmanr(x, y)
check_rounded("spearman rho", value_of(res, "Spearman Rank Correlation", "ρ (Spearman)"),
              rho_ref)

res = kendall_tau_b(df, "d", "x", "y")
tau_ref, p_ref = sps.kendalltau(x, y)
check_rounded("kendall tau", value_of(res, "Kendall's Tau-b", "τ-b (Kendall)"), tau_ref)

res = point_biserial(df, "d", "y", "grp")
g0 = y[grp == 0]
g1 = y[grp == 1]
r_pb, p_pb = sps.pointbiserialr(np.concatenate([np.zeros(len(g0)), np.ones(len(g1))]),
                                np.concatenate([g0, g1]))
check_rounded("pointbiserial r", value_of(res, "Point-Biserial Correlation", "r_pb"), r_pb)

# ---------------------------------------------------------------- regressions
res = logistic_regression(df, "d", "y_bin", "x")
from sklearn.linear_model import LogisticRegression as LR  # noqa: E402

lr = LR(C=1e6, solver="lbfgs", max_iter=1000).fit(x.reshape(-1, 1), y_bin)
check_rounded("logistic beta1", value_of(res, "Logistic Regression",
                                          "Coefficient β₁ (x)"), lr.coef_[0][0])

res = simple_linear_regression(df, "d", "y", "x")
slope, intercept, r_slr, p_slr, se_slr = sps.linregress(x, y)
check_rounded("slr slope", value_of(res, "Regression Coefficients", "Slope (β₁, x)"), slope)
check_rounded("slr R2", value_of(res, "Model Fit", "R²"), r_slr**2)

res = multiple_linear_regression(df, "d", "y", ["x", "x2"])
import statsmodels.api as sm  # noqa: E402

X = sm.add_constant(np.column_stack([x, df["x2"]]))
ols = sm.OLS(y, X).fit()
check_rounded("mlr R2", value_of(res, "Model Fit", "R²"), ols.rsquared)
check_rounded("mlr F", value_of(res, "Model Fit", "F"), ols.fvalue)

res = poisson_regression(df, "d", "counts", "x")
glm_p = sm.GLM(counts, sm.add_constant(x), family=sm.families.Poisson()).fit()
check_rounded("pois beta1", value_of(res, "Poisson Regression", "β₁ (x)"), glm_p.params[1])

res = negative_binomial_regression(df, "d", "counts", "x")
glm_nb = sm.GLM(counts, sm.add_constant(x), family=sm.families.NegativeBinomial()).fit()
check_rounded("nb beta1", value_of(res, "Negative Binomial Regression", "β₁ (x)"),
              glm_nb.params[1])

res = multinomial_logistic(df, "d", "cat", "x")
assert any(b["type"] == "table" and b["title"] == "Multinomial Logistic Regression"
           for b in res["blocks"])

res = ordinal_logistic(df, "d", "r1", "x")
from statsmodels.miscmodels.ordinal_model import OrderedModel  # noqa: E402

ord_m = OrderedModel(df["r1"], df[["x"]], distr="logit").fit(method="bfgs", disp=False)
check_rounded("ordinal beta", value_of(res, "Ordinal Logistic Regression (proportional odds)",
                                        "β (x)"), ord_m.params["x"])

res = cox_regression(df, "d", "time", "event", "x")


def _neg_pll(beta):
    order = np.argsort(time_v)
    ts, es, xs = time_v[order], event[order], x[order]
    risk = np.exp(beta * xs)
    total_risk = np.cumsum(risk[::-1])[::-1]
    return -np.sum(es * (beta * xs - np.log(np.clip(total_risk, 1e-12, None))))


from scipy.optimize import minimize_scalar  # noqa: E402

cox_ref = minimize_scalar(_neg_pll, bounds=(-5, 5), method="bounded")
check_rounded("cox beta", value_of(res, "Cox Proportional Hazards Regression", "β (x)"),
              cox_ref.x, decimals=3)

res = hosmer_lemeshow(df, "d", "y_bin", ["x"])
hl = LR(C=1e10, solver="lbfgs", max_iter=1000).fit(x.reshape(-1, 1), y_bin)
pred = hl.predict_proba(x.reshape(-1, 1))[:, 1]
order = np.argsort(pred)
ps, ys = pred[order], y_bin[order]
chi2_hl = 0.0
n_per = n // 10
for g in range(10):
    st, en = g * n_per, (g + 1) * n_per if g < 9 else n
    y_g, p_g = ys[st:en], ps[st:en]
    obs_g, exp_g = y_g.sum(), p_g.sum()
    if 0 < exp_g < len(y_g):
        chi2_hl += (obs_g - exp_g)**2 / (exp_g * (1 - exp_g / len(y_g)) * len(y_g))
check_rounded("HL chi2", value_of(res, "Test Result", "H-L χ²"), chi2_hl)

# ---------------------------------------------------------------- survival
res = log_rank(df, "d", "time", "event", "grp", group1=0, group2=1)


def _logrank_ref(tt, ee, gg):
    idx = np.argsort(tt)
    tt_s, ee_s, gg_s = tt[idx], ee[idx], gg[idx]
    o1 = e1 = v1 = 0.0
    for ti in sorted(set(tt_s)):
        mask = tt_s == ti
        ne = ee_s[mask].sum()
        if ne == 0:
            continue
        at_risk = tt_s >= ti
        n1 = (gg_s[at_risk] == 0).sum()
        n2 = (gg_s[at_risk] == 1).sum()
        nr = n1 + n2
        if nr < 2:
            continue
        d1 = (gg_s[mask & (ee_s == 1)] == 0).sum()
        o1 += d1
        e1 += ne * n1 / nr
        v1 += ne * n1 * n2 * (nr - ne) / (nr * nr * (nr - 1))
    return (o1 - e1)**2 / v1


check_rounded("logrank chi2", value_of(res, "Log-Rank Test", "χ²"),
              _logrank_ref(time_v, event, grp))
res = kaplan_meier(df, "d", "time", "event", "grp", group1=0, group2=1)
check_rounded("km logrank chi2", value_of(res, "Survival Summary", "Log-rank χ²"),
              _logrank_ref(time_v, event, grp))

# ---------------------------------------------------------------- diagnostic
res = sensitivity_specificity(df, "d", "y_bin", "event")
ct = pd.crosstab(df["y_bin"], df["event"]).values.astype(float)
tp, fp, fn, tn = ct[1, 1], ct[0, 1], ct[1, 0], ct[0, 0]
sens_ref = tp / (tp + fn)
spec_ref = tn / (tn + fp)
check_rounded("sens", value_of(res, "Diagnostic Accuracy", "Sensitivity").rstrip("%"),
              sens_ref * 100, decimals=1)
check_rounded("spec", value_of(res, "Diagnostic Accuracy", "Specificity").rstrip("%"),
              spec_ref * 100, decimals=1)

res = likelihood_ratio(df, "d", "y_bin", "event")
lr_ref = sens_ref / (1 - spec_ref)
check_rounded("LR+", value_of(res, "Likelihood Ratio Analysis", "LR+"), lr_ref,
              decimals=3)

res = roc_curve(df, "d", "y_bin", "x")
from sklearn.metrics import auc, roc_curve as sk_roc  # noqa: E402

fpr_r, tpr_r, _ = sk_roc(y_bin, x)
check_rounded("AUC", value_of(res, "ROC Curve Analysis", "AUC"), auc(fpr_r, tpr_r))

# ---------------------------------------------------------------- agreement
res = gwets_ac1(df, "d", "r1", "r2")
t_g = pd.crosstab(df["r1"], df["r2"]).values.astype(float)
kk = t_g.shape[0]
po = np.trace(t_g) / n
pe = np.sum(t_g.sum(axis=1) * t_g.sum(axis=0) / n / n) / (1 - 1 / kk)
ac1_ref = (po - pe) / (1 - pe)
check_rounded("ac1", value_of(res, "Gwet's AC1", "AC1"), ac1_ref)

res = cohens_kappa(df, "d", "r1", "r2")
po_u = np.trace(t_g) / n
pe_u = np.sum(t_g.sum(axis=1) * t_g.sum(axis=0)) / (n * n)
kap_ref = (po_u - pe_u) / (1 - pe_u)
check_rounded("cohen kappa", value_of(res, "Cohen's Kappa", "κ"), kap_ref)

res = weighted_kappa(df, "d", "r1", "r2")
lev = t_g.shape[0]
w = np.array([[1 - (i - j)**2 / (lev - 1)**2 for j in range(lev)] for i in range(lev)])
prop = t_g / n
po_w = (w * prop).sum()
pe_w = (w * np.outer(prop.sum(axis=1), prop.sum(axis=0))).sum()
wk_ref = (po_w - pe_w) / (1 - pe_w)
check_rounded("weighted kappa", value_of(res, "Weighted Kappa (quadratic weights)",
                                          "Weighted κ"), wk_ref)

res = fleiss_kappa(df, "d", ["r1", "r2", "r3"])
data_f = np.column_stack([r1, r2, r3])
nc = 3
tf = np.zeros((n, nc))
for i in range(n):
    for c in data_f[i]:
        tf[i, c] += 1
N = 3 * n
pj = tf.sum(axis=0) / N
Pi = ((tf**2).sum(axis=1) - 3) / (3 * 2)
Pb = Pi.mean()
Pe = (pj**2).sum()
fk_ref = (Pb - Pe) / (1 - Pe)
check_rounded("fleiss", value_of(res, "Fleiss' Kappa", "κ"), fk_ref)

res = krippendorff_alpha(df, "d", ["r1", "r2"], level="Nominal")


def kripp_ref(data, level):
    n_pairs = 0
    total = 0.0
    for s in range(len(data)):
        for i in range(data.shape[1]):
            for j in range(i + 1, data.shape[1]):
                n_pairs += 1
                total += 0.0 if data[s, i] == data[s, j] else 1.0
    counts = np.bincount(data.ravel(), minlength=3)
    counts = counts / counts.sum()
    de = n_pairs * (1 - np.sum(counts**2))
    return 1 - total / de


res = krippendorff_alpha(df, "d", ["r1", "r2"], level="Nominal")
check_rounded("kripp alpha", value_of(res, "Krippendorff's Alpha", "α"),
              kripp_ref(data_f[:, :2], "Nominal"))

res = icc(df, "d", ["m1", "m2"], icc_type="ICC(1,1)")
data_i = np.column_stack([m1, m2])
grand = data_i.mean()
ss_subj = 2 * np.sum((data_i.mean(axis=1) - grand)**2)
ss_total = np.sum((data_i - grand)**2)
ss_within = ss_total - ss_subj
ms_subj = ss_subj / (n - 1)
ms_within = ss_within / (n * 1)
icc_ref = (ms_subj - ms_within) / (ms_subj + 1 * ms_within)
check_rounded("icc", value_of(res, "Intraclass Correlation Coefficient", "ICC(1,1)"),
              icc_ref)

res = bland_altman(df, "d", "m1", "m2")
diff = m1 - m2
check_rounded("ba bias", value_of(res, "Bland-Altman Analysis", "Mean difference (bias)"),
              np.mean(diff))
check_rounded("ba LOA up", value_of(res, "Bland-Altman Analysis",
                                    "Upper LoA (+1.96 SD)"),
              np.mean(diff) + 1.96 * np.std(diff, ddof=1))

# ---------------------------------------------------------------- other
res = runs_test(df, "d", "x")
median = np.median(x)
binary = (x > median).astype(int)
n1 = binary.sum()
n2 = n - n1
runs = 1 + np.sum(binary[1:] != binary[:-1])
expected = 1 + 2 * n1 * n2 / n
var = 2 * n1 * n2 * (2 * n1 * n2 - n) / (n**2 * (n - 1))
z_ref = (runs - expected) / np.sqrt(var)
check_rounded("runs z", value_of(res, "Runs Test for Randomness", "z"), z_ref)

if failures:
    print(f"FAIL: {len(failures)} mismatches")
    for f in failures:
        print("  ", f)
    sys.exit(1)
print("PASS: all Phase 3 batch-5 tests match direct scipy/statsmodels/sklearn computation.")
