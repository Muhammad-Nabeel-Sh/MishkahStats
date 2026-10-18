"""Equivalence (TOST) analyses + FDR q-values.

R-backed TOST via ``TOSTER`` (see ``engine/r_scripts/equivalence.R``); the
q-value analysis is pure Python (no CRAN binary available for the bundled R).
Registered declaratively through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from results import error_result, format_p_value, info, result, step, success, table, warning


# ── field helpers (mirror analyzer._role/_num/_sel shapes) ──────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _num(name: str, label: str, default, lo=None, hi=None, step_=None) -> dict:
    f = {"name": name, "label": label, "kind": "number", "default": default}
    if lo is not None:
        f["min"] = lo
    if hi is not None:
        f["max"] = hi
    if step_ is not None:
        f["step"] = step_
    return f


_TITLES = {
    "tost_paired": "TOST — Paired Equivalence",
    "tost_one": "TOST — One-Sample Equivalence",
    "tost_prop": "TOST — Equivalence of Two Proportions",
}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    title = _TITLES.get(action, f"Equivalence: {action}")
    low = r.get("low")
    high = r.get("high")
    alpha = r.get("alpha", 0.05)
    equivalent = bool(r.get("equivalent"))
    est = r.get("estimate")

    def _fmt(x):
        try:
            return f"{float(x):.4g}"
        except (TypeError, ValueError):
            return "—"

    rows = [
        ["Difference (estimate)", _fmt(est)],
        ["Equivalence bounds", f"[{_fmt(low)}, {_fmt(high)}]"],
        [f"{100 * (1 - 2 * alpha):.0f}% TOST CI", f"[{_fmt(r.get('ci_low'))}, {_fmt(r.get('ci_high'))}]"],
        ["NHST p (difference ≠ 0)", format_p_value(r.get("p_nhst"))],
        ["TOST p (equivalence)", format_p_value(r.get("tost_p"))],
        ["Method", str(r.get("method", "TOSTER"))],
    ]
    if r.get("n") is not None:
        rows.append(["n", str(r.get("n"))])
    if r.get("prop1") is not None:
        rows += [
            ["Proportion 1 / 2", f"{_fmt(r.get('prop1'))} / {_fmt(r.get('prop2'))}"],
            ["n 1 / 2", f"{r.get('n1')} / {r.get('n2')}"],
        ]

    blocks = [
        table(
            "Equivalence test (TOST)",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="Equivalence is concluded when the "
                     f"{100 * (1 - 2 * alpha):.0f}% CI lies entirely within the bounds.",
        ),
    ]
    verdict = (
        f"**Equivalent** — the {100 * (1 - 2 * alpha):.0f}% CI "
        f"[{_fmt(r.get('ci_low'))}, {_fmt(r.get('ci_high'))}] is within "
        f"[{_fmt(low)}, {_fmt(high)}]."
        if equivalent else
        f"**Not shown equivalent** — the {100 * (1 - 2 * alpha):.0f}% CI "
        f"[{_fmt(r.get('ci_low'))}, {_fmt(r.get('ci_high'))}] is not fully within "
        f"[{_fmt(low)}, {_fmt(high)}]."
    )
    blocks.append(success(verdict) if equivalent else warning(verdict))

    steps = [
        step(1, "Equivalence hypotheses",
             r"H_0: |\theta| \ge \Delta \quad\text{vs}\quad H_1: |\theta| < \Delta",
             subresult=f"Δ (bounds) = [{_fmt(low)}, {_fmt(high)}]"),
        step(2, "Two one-sided tests",
             r"p_{TOST} = \max(p_{lower}, p_{upper}) = " + format_p_value(r.get("tost_p"))),
        step(3, f"{100 * (1 - 2 * alpha):.0f}% CI vs bounds",
             subresult=f"[{_fmt(r.get('ci_low'))}, {_fmt(r.get('ci_high'))}] "
                       f"⊂ [{_fmt(low)}, {_fmt(high)}] → {'equivalent' if equivalent else 'not shown equivalent'}"),
    ]
    return result(f"r_{action}", title, blocks, steps=steps)


# ── Python-only: FDR q-values ───────────────────────────────────────────────

def _q_values_run(df, dataset_id=None, **params) -> dict:
    col = params.get("p_values")
    if not col or col not in df.columns:
        return error_result("q_values", "Select a column of p-values.")
    p = df[col].dropna().astype(float).to_numpy()
    p = p[(p >= 0) & (p <= 1)]
    m = int(p.size)
    if m < 2:
        return error_result("q_values", "Need at least two valid p-values in (0, 1).")

    alpha = float(params.get("alpha") or 0.05)
    lam = float(params.get("lambda") or 0.5)
    if not (0 < lam < 1):
        lam = 0.5

    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    ranks = np.arange(1, m + 1)

    # Storey's π₀ (fixed-λ estimator) and q-values.
    pi0 = min(1.0, float((ranked > lam).sum()) / (m * (1 - lam)))
    pi0 = max(pi0, 1.0 / m)
    q = pi0 * m * ranked / ranks
    q = np.clip(np.minimum.accumulate(q[::-1])[::-1], 0, 1)

    # Benjamini–Hochberg adjusted p-values for comparison.
    bh = np.clip(np.minimum.accumulate((m * ranked / ranks)[::-1])[::-1], 0, 1)

    q_orig = np.empty(m); q_orig[order] = q
    bh_orig = np.empty(m); bh_orig[order] = bh

    n_sig_q = int((q_orig < alpha).sum())
    n_sig_bh = int((bh_orig < alpha).sum())

    rows = [[i + 1, float(p[i]), float(q_orig[i]), float(bh_orig[i])] for i in range(m)]
    blocks = [
        table(
            "p-values, q-values and BH-adjusted p-values",
            [{"name": "#", "type": "int"},
             {"name": "p", "type": "float", "format": ".5f"},
             {"name": "q (Storey)", "type": "float", "format": ".5f"},
             {"name": "p (BH)", "type": "float", "format": ".5f"}],
            rows,
            footnote=f"π₀ (Storey) = {pi0:.3f}; λ = {lam}.",
        ),
        info(f"**{n_sig_q}** of {m} tests are significant at q < {alpha} "
             f"(BH: {n_sig_bh})."),
    ]
    steps = [
        step(1, "Estimated proportion of true nulls",
             r"\hat{\pi}_0 = \frac{\#\{p_i > \lambda\}}{m\,(1-\lambda)}",
             subresult=f"π̂₀ = {pi0:.3f}"),
        step(2, "q-value",
             r"q_{(i)} = \min_{j \ge i} \frac{\hat{\pi}_0\, m\, p_{(j)}}{j}"),
        step(3, "Decision",
             subresult=f"{n_sig_q} significant at q < {alpha}"),
    ]
    return result("q_values", "Q-Values (FDR)", blocks, steps=steps)


SPECS: list[dict[str, Any]] = [
    {
        "action": "tost_paired", "name": "TOST — Paired Equivalence",
        "group": "Advanced / Specialized", "category": "Equivalence", "sub": "Equivalence",
        "roles": [_role("x", "Measurement 1"), _role("y", "Measurement 2")],
        "options": [_num("low", "Lower equivalence bound", -0.5),
                    _num("high", "Upper equivalence bound", 0.5),
                    _num("alpha", "Alpha", 0.05, 0.001, 0.2, 0.005)],
        "builder": assemble,
    },
    {
        "action": "tost_one", "name": "TOST — One-Sample Equivalence",
        "group": "Advanced / Specialized", "category": "Equivalence", "sub": "Equivalence",
        "roles": [_role("x", "Sample")],
        "options": [_num("mu", "Reference value", 0),
                    _num("low", "Lower equivalence bound", -0.5),
                    _num("high", "Upper equivalence bound", 0.5),
                    _num("alpha", "Alpha", 0.05, 0.001, 0.2, 0.005)],
        "builder": assemble,
    },
    {
        "action": "tost_prop", "name": "TOST — Equivalence of Two Proportions",
        "group": "Advanced / Specialized", "category": "Equivalence", "sub": "Equivalence",
        "roles": [],
        "options": [_num("prop1", "Proportion 1", 0.4, 0, 1, 0.01),
                    _num("prop2", "Proportion 2", 0.45, 0, 1, 0.01),
                    _num("n1", "n (group 1)", 100, 1, None, 1),
                    _num("n2", "n (group 2)", 100, 1, None, 1),
                    _num("low", "Lower equivalence bound", -0.1),
                    _num("high", "Upper equivalence bound", 0.1),
                    _num("alpha", "Alpha", 0.05, 0.001, 0.2, 0.005)],
        "builder": assemble,
    },
]

PY_SPECS: list[dict[str, Any]] = [
    {
        "id": "q_values", "name": "Q-Values (FDR)",
        "group": "Advanced / Specialized", "category": "Multiple Testing", "sub": "Multiple Testing",
        "kind": "dataset",
        "roles": [_role("p_values", "Column of p-values")],
        "options": [_num("alpha", "Alpha", 0.05, 0.001, 0.2, 0.005),
                    _num("lambda", "π₀ tuning λ", 0.5, 0.05, 0.95, 0.05)],
        "run": _q_values_run,
    },
]
