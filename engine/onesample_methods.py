"""One-sample Hotelling T² (R) + Kruskal–Wallis rank ε² (Python).

The one-sample Hotelling T² tests a mean **vector** against a hypothesized
vector (R-backed, see ``engine/r_scripts/onesample.R``); the rank ε² effect size
is pure Python (a Kruskal–Wallis companion). Registered declaratively through
``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from results import error_result, format_p_value, info, result, step, success, table


# ── field helpers (mirror equivalence_methods shapes) ───────────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _vars(name: str, label: str, required: bool = True, min_vars: int = 2) -> dict:
    return {"name": name, "label": label, "kind": "variables",
            "required": required, "min": min_vars}


def _num(name: str, label: str, default, lo=None, hi=None, step_=None) -> dict:
    f = {"name": name, "label": label, "kind": "number", "default": default}
    if lo is not None:
        f["min"] = lo
    if hi is not None:
        f["max"] = hi
    if step_ is not None:
        f["step"] = step_
    return f


def _text(name: str, label: str, default: str = "", placeholder: str | None = None) -> dict:
    f = {"name": name, "label": label, "kind": "text", "default": default}
    if placeholder:
        f["placeholder"] = placeholder
    return f


_TITLES = {
    "one_sample_hotelling": "One-Sample Hotelling's T²",
}


def _fmt(x) -> str:
    try:
        return f"{float(x):.4f}"
    except (TypeError, ValueError):
        return "—"


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    title = _TITLES.get(action, f"One-sample: {action}")
    means = r.get("means") or {}
    mu = r.get("mu") or {}
    names = list(means.keys()) if isinstance(means, dict) else []

    def _get(d, k):
        try:
            return float(d[k])
        except (KeyError, TypeError, ValueError):
            return None

    mean_rows = [[k, _get(means, k), _get(mu, k)] for k in names]

    t2 = r.get("t2")
    f = r.get("f")
    df1 = r.get("df1")
    df2 = r.get("df2")
    p = r.get("p")
    n = r.get("n")
    alpha = 0.05

    blocks = [
        table(
            "Sample means vs hypothesized means",
            [{"name": "Variable", "type": "str"},
             {"name": "Sample mean", "type": "float", "format": ".4f"},
             {"name": "Hypothesized", "type": "float", "format": ".4f"}],
            mean_rows,
            footnote=f"n = {n} complete observations across {len(names)} variables.",
        ),
        table(
            "One-sample Hotelling's T²",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["T²", _fmt(t2)],
                ["F (approximation)", _fmt(f)],
                ["df1, df2", f"{df1}, {df2}"],
                ["p-value", format_p_value(p)],
                ["Method", str(r.get("method", "—"))],
            ],
            footnote="Exact transformation of T² to the F-distribution.",
        ),
    ]

    sig = p is not None and p < alpha
    if sig:
        blocks.append(success(
            f"The sample mean vector differs from the hypothesized vector "
            f"(p < {alpha})."))
    else:
        blocks.append(info(
            f"No evidence the mean vector differs from the hypothesized vector "
            f"(α = {alpha})."))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \boldsymbol{\mu} = \boldsymbol{\mu}_0 \quad \text{vs} \quad "
             r"H_1: \boldsymbol{\mu} \neq \boldsymbol{\mu}_0"),
        step(2, "Sample mean vector",
             subresult="; ".join(
                 f"{k}: {_fmt(_get(means, k))} (H₀: {_fmt(_get(mu, k))})"
                 for k in names)),
        step(3, "Hotelling's T² statistic",
             r"T^2 = n\,(\bar{\mathbf{x}} - \boldsymbol{\mu}_0)^\top "
             r"S^{-1} (\bar{\mathbf{x}} - \boldsymbol{\mu}_0) = " + _fmt(t2)),
        step(4, "Transform to the F-statistic",
             r"F = \frac{n - p}{p\,(n - 1)}\,T^2 = " + _fmt(f)),
        step(5, "Degrees of freedom",
             rf"df_1 = p = {df1}, \quad df_2 = n - p = {df2}"),
        step(6, "Find the p-value", subresult=format_p_value(p)),
        step(7, "Decision",
             subresult=(f"p < {alpha} → reject H₀" if sig
                        else f"p ≥ {alpha} → fail to reject H₀")),
    ]
    return result(f"r_{action}", title, blocks, steps=steps)


# ── Python-only: Kruskal–Wallis rank ε² ─────────────────────────────────────

def _epsilon_band(e: float) -> str:
    if e < 0.01:
        return "small"
    if e < 0.14:
        return "medium"
    return "large"


def _rank_epsilon_squared_run(df, dataset_id=None, **params) -> dict:
    dv = params.get("dv")
    group = params.get("group")
    if not dv or dv not in df.columns:
        return error_result("rank_epsilon_squared", "Select a numeric dependent variable.")
    if not group or group not in df.columns:
        return error_result("rank_epsilon_squared", "Select a grouping (factor) variable.")

    sub = df[[dv, group]].dropna()
    if sub.empty:
        return error_result(
            "rank_epsilon_squared", "No complete observations in the selected columns.")
    try:
        y = sub[dv].astype(float).to_numpy()
    except (TypeError, ValueError):
        return error_result(
            "rank_epsilon_squared", "The dependent variable must be numeric.")
    g = sub[group].astype(str).to_numpy()
    levels = list(dict.fromkeys(g.tolist()))
    k = len(levels)
    n = int(y.size)
    if k < 2:
        return error_result(
            "rank_epsilon_squared", "Grouping variable needs at least two levels.")
    if n <= k:
        return error_result(
            "rank_epsilon_squared", "Need more observations than groups.")

    from scipy import stats as sps

    groups = [y[g == lev] for lev in levels]
    groups = [gr for gr in groups if gr.size > 0]
    if len(groups) < 2:
        return error_result(
            "rank_epsilon_squared", "At least two groups need observations.")

    alpha = float(params.get("alpha") or 0.05)
    H, p = sps.kruskal(*groups)
    H = float(H)
    p = float(p)
    eps2 = H * (n + 1) / (n ** 2 - 1)       # rank epsilon-squared
    eps2_corr = (H - k + 1) / (n - k)        # corrected form (app convention)
    eta2_H = H / (n - 1)                     # η²_H (reference)
    band = _epsilon_band(eps2)

    ranks = sps.rankdata(y)
    group_rows = []
    for lev in levels:
        mask = g == lev
        gr = y[mask]
        if gr.size == 0:
            continue
        group_rows.append([str(lev), int(gr.size), float(np.median(gr)),
                           float(ranks[mask].mean())])

    blocks = [
        table(
            "Group statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean rank", "type": "float", "format": ".2f"}],
            group_rows,
        ),
        table(
            "Kruskal–Wallis rank ε²",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["H (Kruskal–Wallis)", f"{H:.4f}"],
                ["df", str(k - 1)],
                ["p-value", format_p_value(p)],
                ["ε² (rank epsilon-squared)", f"{eps2:.4f}"],
                ["η²_H (reference)", f"{eta2_H:.4f}"],
                ["Interpretation", band],
            ],
            footnote=(
                f"ε² = H·(n+1)/(n²−1); the corrected form (H − k + 1)/(n − k) "
                f"= {eps2_corr:.4f}. Bands: < .01 small, .01–.06 medium, ≥ .14 large."
            ),
        ),
    ]

    sig = p < alpha
    if sig:
        blocks.append(success(
            f"Distributions differ among groups (p < {alpha}); ε² = {eps2:.3f} "
            f"({band})."))
    else:
        blocks.append(info(
            f"No significant difference among groups (α = {alpha}); ε² = {eps2:.3f} "
            f"({band})."))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{all groups share the same distribution} \quad \text{vs} "
             r"\quad H_1: \text{at least one differs}"),
        step(2, "Kruskal–Wallis H (tie-corrected)",
             r"H = \frac{12}{n(n+1)} \sum_{i=1}^{k} \frac{R_i^2}{n_i} - 3(n+1)"
             r" = " + f"{H:.4f}"),
        step(3, "Degrees of freedom", rf"df = k - 1 = {k - 1}"),
        step(4, "Find the p-value", subresult=format_p_value(p)),
        step(5, "Rank epsilon-squared effect size",
             r"\varepsilon^2 = \frac{H\,(n+1)}{n^2 - 1} = " + f"{eps2:.4f}"),
        step(6, "Interpretation",
             subresult=f"ε² = {eps2:.4f} → {band} effect"),
        step(7, "Decision",
             subresult=(f"p < {alpha} → reject H₀" if sig
                        else f"p ≥ {alpha} → fail to reject H₀")),
    ]
    return result("rank_epsilon_squared", "Kruskal–Wallis Rank ε²", blocks,
                  dataset_id=dataset_id, steps=steps)


SPECS: list[dict[str, Any]] = [
    {
        "action": "one_sample_hotelling", "name": "One-Sample Hotelling's T²",
        "group": "Compare Groups", "category": "Parametric", "sub": "Parametric",
        "roles": [_vars("variables", "Variables (2+)", min_vars=2)],
        "multi": ["variables"],
        "options": [_text("mu", "Hypothesized means", "0,0",
                          placeholder="0,0 (comma-separated)")],
        "builder": assemble,
    },
]

PY_SPECS: list[dict[str, Any]] = [
    {
        "id": "rank_epsilon_squared", "name": "Kruskal–Wallis Rank ε²",
        "group": "Compare Groups", "category": "Non-parametric",
        "sub": "Non-parametric", "kind": "dataset",
        "roles": [_role("dv", "Dependent variable (numeric)"),
                  _role("group", "Grouping variable (factor)")],
        "options": [_num("alpha", "Alpha", 0.05, 0.001, 0.2, 0.005)],
        "run": _rank_epsilon_squared_run,
    },
]
