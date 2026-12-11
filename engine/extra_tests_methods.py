"""Analyses added from docs/ADDITIONS_BACKLOG.md §1 (the small items).

Python implementations, each checked against R in the tests:

* ``shapiro_francia``   port of ``nortest::sf.test``
* ``cramer_von_mises``  port of ``nortest::cvm.test``
* ``kendalls_w``        ``irr::kendall(correct = TRUE)``, plus pairwise Spearman
* ``g_test_independence`` ``DescTools::GTest`` (none / Williams)
* ``conger_kappa``      ``irrCAC::conger.kappa.raw`` (unweighted, complete cases)

Registered declaratively through ``r_registry_extra`` (``PY_SPECS``).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import ci, error_result, figure, format_p_value, info, num, result, step, success, table, warning


def _metric_table(title, rows, footnote=None):
    return table(title, [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
                 rows, footnote=footnote)


def _decision(p, alpha, reject_text, keep_text):
    return warning(reject_text) if p < alpha else success(keep_text)


def _num_column(df, dv, min_n):
    if not dv or dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = pd.to_numeric(df[dv], errors="coerce").dropna().to_numpy(dtype=float)
    if len(x) < min_n:
        raise ValueError(f"Need at least {min_n} observations.")
    return np.sort(x)


def _columns(df, variables, min_cols, what):
    variables = list(variables or [])
    if len(variables) < min_cols:
        raise ValueError(f"Select at least {min_cols} {what} columns.")
    missing = [c for c in variables if c not in df.columns]
    if missing:
        raise ValueError(f"Column not found: {', '.join(missing)}")
    return variables


def _guarded(test_id):
    """Turn a ValueError into an error result, as the other dataset tests do."""
    def wrap(fn):
        def run(df, dataset_id=None, **params):
            try:
                return fn(df, dataset_id, **params)
            except ValueError as exc:
                return error_result(test_id, str(exc))
        run.__name__ = fn.__name__
        run.__doc__ = fn.__doc__
        return run
    return wrap


# ── Normality: Shapiro–Francia and Cramér–von Mises ─────────────────────────

def shapiro_francia_stat(x) -> tuple[float, float]:
    """W' and p, as nortest::sf.test (Royston's 1993 normal approximation)."""
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    if n < 5 or n > 5000:
        raise ValueError("Shapiro–Francia needs between 5 and 5000 observations.")
    y = sps.norm.ppf((np.arange(1, n + 1) - 3 / 8) / (n + 1 / 4))
    w = float(np.corrcoef(x, y)[0, 1] ** 2)
    u = np.log(n)
    v = np.log(u)
    mu = -1.2725 + 1.0521 * (v - u)
    sig = 1.0308 - 0.26758 * (v + 2 / u)
    z = (np.log(1 - w) - mu) / sig
    return w, float(sps.norm.sf(z))


def cramer_von_mises_stat(x) -> tuple[float, float]:
    """W² and p, as nortest::cvm.test (mean and SD estimated from the sample)."""
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    if n < 8:
        raise ValueError("Cramér–von Mises needs at least 8 observations.")
    p = sps.norm.cdf((x - x.mean()) / x.std(ddof=1))
    w = 1 / (12 * n) + float(np.sum((p - (2 * np.arange(1, n + 1) - 1) / (2 * n)) ** 2))
    ww = (1 + 0.5 / n) * w
    if ww < 0.0275:
        pval = 1 - np.exp(-13.953 + 775.5 * ww - 12542.61 * ww ** 2)
    elif ww < 0.051:
        pval = 1 - np.exp(-5.903 + 179.546 * ww - 1515.29 * ww ** 2)
    elif ww < 0.092:
        pval = np.exp(0.886 - 31.62 * ww + 10.897 * ww ** 2)
    elif ww < 1.1:
        pval = np.exp(1.111 - 34.242 * ww + 12.832 * ww ** 2)
    else:
        pval = 7.37e-10
    return w, float(pval)


def _normality_result(test_id, title, stat_name, stat, p, x, alpha, dataset_id, formula, footnote):
    from tests.diagnostics import _hist_with_normal, _qq_plot

    blocks = [
        _metric_table(title, [[stat_name, num(stat, ".5f")], ["p-value", format_p_value(p)],
                              ["n", f"{len(x)}"]], footnote=footnote),
        _decision(p, alpha, f"Reject normality (p < {alpha}).",
                  f"No departure from normality detected (α = {alpha})."),
        figure("Histogram", _hist_with_normal(x)),
        figure("Q-Q plot", _qq_plot(x)),
    ]
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data are normally distributed} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, f"Compute {stat_name}", formula, subresult=f"{stat_name} = {stat:.5f} with n = {len(x)}."),
        step(3, "Find the p-value", subresult=format_p_value(p)),
        step(4, "Decision",
             subresult=(f"p < α = {alpha}: reject H₀." if p < alpha else f"p ≥ α = {alpha}: do not reject H₀.")),
    ]
    return result(test_id, title, blocks, dataset_id=dataset_id, steps=steps)


@_guarded("shapiro_francia")
def shapiro_francia(df, dataset_id=None, dv=None, alpha: float = 0.05, **_):
    x = _num_column(df, dv, 5)
    w, p = shapiro_francia_stat(x)
    return _normality_result(
        "shapiro_francia", "Shapiro–Francia Test (Normality)", "W′", w, p, x, float(alpha), dataset_id,
        r"W' = \operatorname{cor}\!\left(x_{(i)},\, \Phi^{-1}\!\left(\tfrac{i - 3/8}{n + 1/4}\right)\right)^2",
        "W′ is the squared correlation between the ordered data and normal scores; "
        "p from Royston's (1993) normal approximation of log(1 − W′), as nortest::sf.test.")


@_guarded("cramer_von_mises")
def cramer_von_mises(df, dataset_id=None, dv=None, alpha: float = 0.05, **_):
    x = _num_column(df, dv, 8)
    w, p = cramer_von_mises_stat(x)
    return _normality_result(
        "cramer_von_mises", "Cramér–von Mises Test (Normality)", "W²", w, p, x, float(alpha), dataset_id,
        r"W^2 = \frac{1}{12n} + \sum_{i=1}^{n}\left(\Phi(z_{(i)}) - \frac{2i-1}{2n}\right)^2",
        "Mean and SD are estimated from the sample; p from Stephens' (1986) approximation "
        "for the modified statistic (1 + 0.5/n)·W², as nortest::cvm.test.")


# ── Kendall's W ─────────────────────────────────────────────────────────────

def kendall_w_stat(m: np.ndarray) -> dict[str, float]:
    """Kendall's W with the tie correction (irr::kendall(correct = TRUE)).

    ``m`` has one row per subject (the things ranked) and one column per rater.
    """
    ns, nr = m.shape
    ranks = np.column_stack([sps.rankdata(m[:, j]) for j in range(nr)])
    ties = 0.0
    for j in range(nr):
        _, counts = np.unique(ranks[:, j], return_counts=True)
        counts = counts[counts > 1].astype(float)
        ties += float(np.sum(counts ** 3 - counts))
    rsum = ranks.sum(axis=1)
    s = float(np.sum((rsum - rsum.mean()) ** 2))
    w = 12 * s / (nr ** 2 * (ns ** 3 - ns) - nr * ties)
    chi2 = nr * (ns - 1) * w
    return {"w": w, "chi2": chi2, "df": ns - 1, "p": float(sps.chi2.sf(chi2, ns - 1)),
            "ties": ties, "mean_rank_sum": float(rsum.mean())}


@_guarded("kendalls_w")
def kendalls_w(df, dataset_id=None, variables=None, alpha: float = 0.05, **_):
    from statsmodels.stats.multitest import multipletests

    alpha = float(alpha)
    cols = _columns(df, variables, 2, "rater")
    sub = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 3:
        raise ValueError("Need at least 3 subjects rated by every rater.")
    m = sub.to_numpy(dtype=float)
    res = kendall_w_stat(m)
    nr = m.shape[1]
    mean_rho = (nr * res["w"] - 1) / (nr - 1)

    pairs, ps = [], []
    for i in range(nr):
        for j in range(i + 1, nr):
            rho, p = sps.spearmanr(m[:, i], m[:, j])
            pairs.append((cols[i], cols[j], float(rho)))
            ps.append(float(p))
    holm = multipletests(ps, method="holm")[1] if ps else []
    blocks = [
        _metric_table("Kendall's Coefficient of Concordance", [
            ["W (tie-corrected)", num(res["w"], ".4f")],
            ["χ²", num(res["chi2"], ".4f")],
            ["df", f"{res['df']}"],
            ["p-value", format_p_value(res["p"])],
            ["Mean pairwise Spearman ρ = (mW − 1)/(m − 1)", num(mean_rho, ".4f")],
            ["Subjects / raters", f"{m.shape[0]} / {nr}"],
        ], footnote="Ranks are taken within each rater (column) across subjects. W runs from 0 "
                    "(no agreement) to 1 (identical rankings); χ² = m(n − 1)W with n − 1 df, "
                    "as irr::kendall(correct = TRUE)."),
        table("Pairwise Rater Agreement (Spearman)",
              [{"name": "Rater A", "type": "str"}, {"name": "Rater B", "type": "str"},
               {"name": "Spearman ρ", "type": "float", "format": ".4f"},
               {"name": "p", "type": "str"}, {"name": "p (Holm)", "type": "str"}],
              [[a, b, rho, format_p_value(p), format_p_value(h)]
               for (a, b, rho), p, h in zip(pairs, ps, holm)],
              footnote="Post-hoc: which pairs of raters agree; p-values adjusted with Holm's method."),
        (success(f"The raters' rankings agree beyond chance (W = {res['w']:.3f}, p < {alpha}).")
         if res["p"] < alpha else
         info(f"No evidence that the raters' rankings agree (W = {res['w']:.3f}, α = {alpha}).")),
    ]
    rank_sums = np.column_stack([sps.rankdata(m[:, j]) for j in range(nr)]).sum(axis=1)
    fig = go.Figure(go.Bar(x=[str(i) for i in sub.index], y=rank_sums, marker_color="#4C78A8"))
    fig.add_hline(y=res["mean_rank_sum"], line_dash="dash", line_color="#E45756")
    fig.update_layout(template="plotly_dark", height=340, xaxis_title="Subject (row)",
                      yaxis_title="Sum of ranks across raters")
    blocks.append(figure("Rank sums by subject", fig))
    steps = [
        step(1, "Rank each rater's scores across the n subjects", subresult="Average ranks for ties."),
        step(2, "Sum the ranks for each subject",
             r"S = \sum_i (R_i - \bar R)^2"),
        step(3, "Kendall's W (tie-corrected)",
             r"W = \frac{12 S}{m^2(n^3 - n) - m \sum_j \sum (t^3 - t)}",
             subresult=f"W = {res['w']:.4f}"),
        step(4, "Test W = 0", rf"\chi^2 = m(n-1)W = {res['chi2']:.4f},\ df = {res['df']}",
             subresult=format_p_value(res["p"])),
    ]
    return result("kendalls_w", "Kendall's W (Coefficient of Concordance)", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── G-test of independence ──────────────────────────────────────────────────

def g_independence_stat(t: np.ndarray) -> dict[str, float]:
    """G, Williams-corrected G and their p-values (DescTools::GTest)."""
    n = t.sum()
    e = np.outer(t.sum(axis=1), t.sum(axis=0)) / n
    mask = t > 0
    g = 2 * float(np.sum(t[mask] * np.log(t[mask] / e[mask])))
    r, c = t.shape
    dof = (r - 1) * (c - 1)
    q = 1 + (n * np.sum(1 / t.sum(axis=1)) - 1) * (n * np.sum(1 / t.sum(axis=0)) - 1) / (6 * n * dof)
    return {"g": g, "df": dof, "p": float(sps.chi2.sf(g, dof)), "q": float(q),
            "g_williams": g / q, "p_williams": float(sps.chi2.sf(g / q, dof)), "expected": e}


@_guarded("g_test_independence")
def g_test_independence(df, dataset_id=None, col1=None, col2=None, alpha: float = 0.05, **_):
    alpha = float(alpha)
    for c in (col1, col2):
        if not c or c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[[col1, col2]].dropna()
    ct = pd.crosstab(sub[col1], sub[col2])
    if ct.shape[0] < 2 or ct.shape[1] < 2:
        raise ValueError("The G-test needs at least 2 categories in each variable.")
    t = ct.to_numpy(dtype=float)
    res = g_independence_stat(t)
    n = t.sum()
    cramers_v = np.sqrt(res["g"] / (n * (min(t.shape) - 1)))
    rows = [str(v) for v in ct.index]
    cols = [str(v) for v in ct.columns]
    low = int(np.sum(res["expected"] < 5))
    blocks = [
        table("Observed (expected) counts",
              [{"name": f"{col1} \\ {col2}", "type": "str"}, *[{"name": c, "type": "str"} for c in cols]],
              [[rows[i], *[f"{int(t[i, j])} ({res['expected'][i, j]:.1f})" for j in range(len(cols))]]
               for i in range(len(rows))]),
        _metric_table("G-Test of Independence", [
            ["G", num(res["g"], ".4f")],
            ["df", f"{res['df']}"],
            ["p-value", format_p_value(res["p"])],
            ["Williams' correction q", num(res["q"], ".4f")],
            ["G (Williams-corrected)", num(res["g_williams"], ".4f")],
            ["p (Williams-corrected)", format_p_value(res["p_williams"])],
            ["Effect size (√(G / (n(k − 1))))", num(cramers_v, ".4f")],
            ["n", f"{int(n)}"],
        ], footnote="G = 2 Σ O ln(O/E) is the likelihood-ratio counterpart of Pearson's χ², "
                    "with (r − 1)(c − 1) df. Williams' correction improves the χ² approximation "
                    "in small samples."),
    ]
    if low:
        blocks.append(warning(f"{low} expected count(s) are below 5; the χ² approximation may be poor. "
                              "Consider Fisher's exact test."))
    blocks.append(success(f"The variables are associated (p < {alpha}).") if res["p"] < alpha
                  else info(f"No evidence of association (α = {alpha})."))
    from tests.categorical import _contingency_figure
    blocks.append(figure("Contingency table", _contingency_figure(t, rows, cols)))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two variables are independent} \quad \text{vs} \quad H_1: \text{they are associated}"),
        step(2, "Expected counts", r"E_{ij} = \frac{R_i C_j}{n}"),
        step(3, "Likelihood-ratio statistic", rf"G = 2\sum O \ln\frac{{O}}{{E}} = {res['g']:.4f}"),
        step(4, "Degrees of freedom", rf"df = (r-1)(c-1) = {res['df']}"),
        step(5, "Find the p-value", subresult=format_p_value(res["p"])),
    ]
    return result("g_test_independence", "G-Test of Independence", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── Conger's kappa ──────────────────────────────────────────────────────────

def conger_kappa_stat(m: np.ndarray, conflev: float = 0.95) -> dict[str, float]:
    """Unweighted Conger's kappa with Gwet's SE, as irrCAC::conger.kappa.raw
    on complete data. ``m`` holds category codes: one row per subject, one column per rater."""
    n, r = m.shape
    cats = np.unique(m)
    q = len(cats)
    if q < 2:
        raise ValueError("Conger's kappa needs at least two rating categories.")
    onehot = (m[:, :, None] == cats[None, None, :]).astype(float)   # n × r × q
    agree = onehot.sum(axis=1)                                       # n × q
    pa_i = np.sum(agree * (agree - 1), axis=1) / (r * (r - 1))
    pa = float(pa_i.mean())
    pgk = onehot.mean(axis=0)                                        # r × q
    pbar = pgk.mean(axis=0)
    s2 = pgk.var(axis=0, ddof=1)
    pe = float(np.sum(pbar ** 2 - s2 / r))
    kappa = (pa - pe) / (1 - pe)
    # lambda_ig = r * pbar[c] - p_g[c] for the category c that rater g gave subject i.
    lam = np.einsum("igk,k->ig", onehot, r * pbar) - np.einsum("igk,gk->ig", onehot, pgk)
    pe_i = lam.sum(axis=1) / (r * (r - 1))
    k_i = (pa_i - pe) / (1 - pe)
    k_x = k_i - 2 * (1 - kappa) * (pe_i - pe) / (1 - pe)
    se = float(np.sqrt(np.sum((k_x - kappa) ** 2) / (n * (n - 1))))
    tcrit = sps.t.ppf(1 - (1 - conflev) / 2, n - 1)
    p = float(2 * sps.t.sf(abs(kappa / se), n - 1)) if se > 0 else float("nan")
    return {"kappa": kappa, "pa": pa, "pe": pe, "se": se, "lo": kappa - tcrit * se,
            "hi": kappa + tcrit * se, "p": p, "q": q}


@_guarded("conger_kappa")
def conger_kappa(df, dataset_id=None, variables=None, conflev: float = 0.95, **_):
    from tests.agreement import _kappa_interpretation

    conflev = float(conflev)
    cols = _columns(df, variables, 2, "rater")
    sub = df[cols].dropna()
    if len(sub) < 3:
        raise ValueError("Need at least 3 subjects rated by every rater.")
    m = sub.astype(str).to_numpy()
    res = conger_kappa_stat(m, conflev)
    pct = f"{conflev:.0%}"
    blocks = [
        _metric_table("Conger's Kappa", [
            ["Conger's κ", num(res["kappa"], ".4f")],
            ["Standard error", num(res["se"], ".4f")],
            [f"{pct} CI", ci(res["lo"], res["hi"], ".4f")],
            ["p (two-sided, κ = 0)", format_p_value(res["p"])],
            ["Observed agreement (Pa)", num(res["pa"], ".4f")],
            ["Chance agreement (Pe)", num(res["pe"], ".4f")],
            ["Interpretation", _kappa_interpretation(res["kappa"])],
            ["Subjects / raters / categories", f"{m.shape[0]} / {m.shape[1]} / {res['q']}"],
        ], footnote="Chance agreement uses each rater's own category proportions (Conger 1980), "
                    "so with two raters κ equals Cohen's kappa. SE from Gwet's (2014) linearisation; "
                    "CI and p use t with n − 1 df, as irrCAC::conger.kappa.raw (whose printed p is one-sided)."),
        info("Fleiss' kappa pools the raters' proportions; Conger's kappa keeps them separate, which "
             "suits a fixed set of raters who each rated every subject."),
    ]
    steps = [
        step(1, "Observed agreement", r"P_a = \frac{1}{n}\sum_i \frac{\sum_k r_{ik}(r_{ik}-1)}{r(r-1)}",
             subresult=f"Pa = {res['pa']:.4f}"),
        step(2, "Chance agreement from each rater's proportions",
             r"P_e = \sum_k \left(\bar p_{k}^2 - \frac{s_k^2}{r}\right)", subresult=f"Pe = {res['pe']:.4f}"),
        step(3, "Kappa", r"\kappa_C = \frac{P_a - P_e}{1 - P_e}", subresult=f"κ = {res['kappa']:.4f}"),
        step(4, f"{pct} confidence interval", subresult=ci(res["lo"], res["hi"], ".4f")),
    ]
    return result("conger_kappa", "Conger's Kappa (Multiple Raters)", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── registry specs ──────────────────────────────────────────────────────────

_ALPHA = {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05,
          "min": 0.001, "max": 0.5, "step": 0.01}
_DV = {"name": "dv", "label": "Variable", "kind": "variable", "numeric": True, "required": True}
_RATERS = {"name": "variables", "label": "Rater columns (2+)", "kind": "variables", "required": True, "min": 2}

PY_SPECS: list[dict[str, Any]] = [
    {"id": "shapiro_francia", "name": "Shapiro–Francia Test (Normality)",
     "group": "Assumptions & Diagnostics", "category": "Assumptions & Diagnostics", "kind": "dataset",
     "roles": [dict(_DV)], "options": [dict(_ALPHA)], "run": shapiro_francia},
    {"id": "cramer_von_mises", "name": "Cramér–von Mises Test (Normality)",
     "group": "Assumptions & Diagnostics", "category": "Assumptions & Diagnostics", "kind": "dataset",
     "roles": [dict(_DV)], "options": [dict(_ALPHA)], "run": cramer_von_mises},
    {"id": "kendalls_w", "name": "Kendall's W (Coefficient of Concordance)",
     "group": "Reliability & Agreement", "category": "Agreement", "sub": "Agreement", "kind": "dataset",
     "roles": [dict(_RATERS, numeric=True)], "options": [dict(_ALPHA)], "run": kendalls_w},
    {"id": "conger_kappa", "name": "Conger's Kappa (Multiple Raters)",
     "group": "Reliability & Agreement", "category": "Agreement", "sub": "Agreement", "kind": "dataset",
     "roles": [dict(_RATERS)],
     "options": [{"name": "conflev", "label": "Confidence level", "kind": "number", "default": 0.95,
                  "min": 0.8, "max": 0.99, "step": 0.01}],
     "run": conger_kappa},
    {"id": "g_test_independence", "name": "G-Test of Independence",
     "group": "Compare Groups", "category": "Categorical", "kind": "dataset",
     "roles": [{"name": "col1", "label": "Variable 1 (categorical)", "kind": "variable", "required": True},
               {"name": "col2", "label": "Variable 2 (categorical)", "kind": "variable", "required": True}],
     "options": [dict(_ALPHA)], "run": g_test_independence},
]
