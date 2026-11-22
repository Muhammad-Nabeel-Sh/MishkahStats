"""Complex Samples: estimates and tests that honour a survey design.

See ``engine/r_scripts/complex_samples.R`` (the survey package). Registered
through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

from linear_model_methods import _lst
from results import ci, format_p_value, info, result, step, table

_G = {"type": "float", "format": ".5g"}
_F = {"type": "float", "format": ".3f"}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    parts = []
    if _lst(r, "weight"):
        parts.append(f"weights {_lst(r, 'weight')[0]} (population size {r.get('population'):,.0f})"
                     if r.get("population") else f"weights {_lst(r, 'weight')[0]}")
    if _lst(r, "strata"):
        parts.append(f"{r.get('n_strata')} strata ({_lst(r, 'strata')[0]})")
    if _lst(r, "psu"):
        parts.append(f"{r.get('n_psu')} clusters ({_lst(r, 'psu')[0]})")
    if _lst(r, "fpc"):
        parts.append(f"finite population correction ({_lst(r, 'fpc')[0]})")
    blocks: list[dict] = [info(
        f"**Survey design:** {'; '.join(parts)}. {r.get('n')} sampled cases; {r.get('df')} design degrees of freedom "
        "(clusters minus strata). Standard errors by Taylor linearisation; a stratum with a single cluster is "
        "centred at the overall mean.")]

    means = r.get("means") or []
    if means:
        blocks.append(table(
            "Weighted Means and Totals",
            [{"name": "Variable", "type": "str"}, {"name": "Mean", **_G}, {"name": "SE", **_G},
             {"name": f"{level} CI", "type": "str"}, {"name": "Design effect", **_F}, {"name": "Total", **_G},
             {"name": "SE (total)", **_G}],
            [[m.get("variable"), _lst(m, "est")[0], _lst(m, "se")[0], ci(_lst(m, "low")[0], _lst(m, "high")[0], ".4f"),
              (_lst(m, "deff") or [None])[0], _lst(m, "total")[0], _lst(m, "total_se")[0]] for m in means],
            footnote="The design effect is the variance under the design divided by the variance under simple random "
                     "sampling of the same size; above 1, the design loses precision (clustering), below 1 it gains "
                     "(stratification)."))
    for p in r.get("proportions") or []:
        lv = _lst(p, "level")
        blocks.append(table(
            f"Weighted Proportions: {p.get('variable')}",
            [{"name": "Category", "type": "str"}, {"name": "Proportion", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"}, {"name": f"{level} CI", "type": "str"},
             {"name": "Design effect", **_F}],
            [[lv[i], _lst(p, "est")[i], _lst(p, "se")[i], ci(_lst(p, "low")[i], _lst(p, "high")[i], ".4f"),
              (_lst(p, "deff") or [None] * len(lv))[i]] for i in range(len(lv))]))
    for g in r.get("group_means") or []:
        groups = _lst(g, "group")
        blocks.append(table(
            f"Weighted Means of {g.get('variable')} by {g.get('by')}",
            [{"name": str(g.get("by")), "type": "str"}, {"name": "Mean", **_G}, {"name": "SE", **_G}],
            [[groups[i], _lst(g, "est")[i], _lst(g, "se")[i]] for i in range(len(groups))]))
    for x in r.get("crosstabs") or []:
        rows, cols = _lst(x, "rows"), _lst(x, "cols")
        pct, w = _lst(x, "column_pct"), _lst(x, "weighted")
        nr = len(rows)
        blocks.append(table(
            f"Weighted Crosstab: {x.get('variable')} by {x.get('by')}",
            [{"name": str(x.get("variable")), "type": "str"}] + [{"name": str(c), "type": "str"} for c in cols],
            [[rows[i]] + [f"{w[j * nr + i]:,.1f} ({pct[j * nr + i]:.1f}%)" for j in range(len(cols))] for i in range(nr)],
            footnote=(f"Estimated population counts (column %). Rao–Scott adjusted test of independence: "
                      f"F({x.get('df1'):.2f}, {x.get('df2'):.2f}) = {x.get('f'):.3f}, {format_p_value(x.get('p'))} "
                      "(the χ² test assumes simple random sampling and is not valid here).")))
    reg = r.get("regression")
    if reg:
        terms = _lst(reg, "term")
        blocks.append(table(
            f"Design-Based Regression: {reg.get('dv')} ({reg.get('family')})",
            [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G}, {"name": "t", **_F},
             {"name": "p", "type": "str"}, {"name": f"{level} CI", "type": "str"}],
            [[terms[i], _lst(reg, "b")[i], _lst(reg, "se")[i], _lst(reg, "stat")[i], format_p_value(_lst(reg, "p")[i]),
              ci(_lst(reg, "low")[i], _lst(reg, "high")[i], ".4f")] for i in range(len(terms))],
            footnote=f"svyglm with design-based (linearised) SEs and t tests on {reg.get('df')} df."
                     + (" Binomial and Poisson use quasi-likelihood, as is standard for weighted data."
                        if reg.get("family") != "gaussian" else "")))
    steps = [step(1, "Weighted estimate", r"\hat{\bar Y} = \frac{\sum_i w_i y_i}{\sum_i w_i}"),
             step(2, "Linearised variance",
                  r"\hat V = \sum_h (1 - f_h) \frac{n_h}{n_h - 1} \sum_i (z_{hi} - \bar z_h)^2, \quad "
                  r"z_{hi} = \sum_{k \in \text{PSU } hi} w_k (y_k - \hat{\bar Y}) / \textstyle\sum w")]
    return result("r_complex_samples", "Complex Samples", blocks, steps=steps)


SPECS = [{
    "action": "complex_samples",
    "name": "Complex Samples (Survey Design: Means, Proportions, Crosstabs, Regression)",
    "group": "Advanced / Specialized",
    "category": "Survey Analysis",
    "sub": "Survey Analysis",
    "roles": [
        {"name": "weight", "label": "Sampling weights", "kind": "variable", "numeric": True, "auto": False},
        {"name": "strata", "label": "Strata (optional)", "kind": "variable", "auto": False},
        {"name": "psu", "label": "Clusters / primary sampling units (optional)", "kind": "variable", "auto": False},
        {"name": "fpc", "label": "Population size per stratum, for the FPC (optional)", "kind": "variable",
         "numeric": True, "auto": False},
        {"name": "variables", "label": "Means and totals (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "categorical", "label": "Proportions (categorical)", "kind": "variables", "min": 0},
        {"name": "by", "label": "Subgroups / crosstab columns (optional)", "kind": "variable", "auto": False},
        {"name": "dv", "label": "Regression: outcome (optional)", "kind": "variable", "auto": False},
        {"name": "predictors", "label": "Regression: predictors", "kind": "variables", "min": 0},
    ],
    "multi": ["variables", "categorical", "predictors"],
    "options": [
        {"name": "family", "label": "Regression family", "kind": "select", "default": "gaussian",
         "options": [{"value": "gaussian", "label": "Linear"}, {"value": "binomial", "label": "Logistic (0/1 outcome)"},
                     {"value": "poisson", "label": "Poisson (counts)"}]},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
    ],
    "builder": assemble,
}]
