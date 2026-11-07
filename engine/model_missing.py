"""Missing data in the model builder: the missing-values table and pooled results.

Every model-builder dialog shows which selected variables are missing and how
those cases were handled. With multiple imputation (``engine/r_scripts/model_mi.R``)
the Linear, Generalized Linear and Survival dialogs show pooled results instead
of their single-fit tables.
"""

from __future__ import annotations

import math
from typing import Any

from results import ci, format_p_value, info, result, step, table, warning

_F2 = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}

METHODS = {
    "pmm": "Predictive mean matching",
    "logreg": "Logistic regression",
    "polyreg": "Multinomial logistic regression",
    "polr": "Proportional-odds logistic regression",
    "norm": "Bayesian linear regression",
}

MISSING_OPTIONS = [
    {"name": "missing", "label": "Missing data", "kind": "select", "default": "listwise",
     "options": [{"value": "listwise", "label": "Listwise deletion (complete cases)"},
                 {"value": "mi", "label": "Multiple imputation of predictors (mice), pooled"}]},
    {"name": "imputations", "label": "Imputations (m)", "kind": "number", "default": 20, "min": 2, "max": 200,
     "step": 1},
    {"name": "mi_iterations", "label": "Imputation iterations", "kind": "number", "default": 10, "min": 1,
     "max": 200, "step": 1},
    {"name": "mi_seed", "label": "Imputation seed", "kind": "number", "default": 1, "step": 1},
]


def _lst(r: dict | None, key: str) -> list:
    v = (r or {}).get(key)
    if v is None:
        return []
    return list(v) if isinstance(v, list) else [v]


def missing_table(r: dict[str, Any]) -> dict | None:
    """Missing values by selected variable, or None when nothing is missing."""
    m = r.get("missing_by_var") or {}
    names, roles, counts = _lst(m, "variable"), _lst(m, "role"), _lst(m, "n_missing")
    imputed = _lst(m, "imputed") or [False] * len(names)
    total = r.get("n_total") or 0
    if not any(counts):
        return None
    rows = []
    for i, name in enumerate(names):
        if not counts[i]:
            continue
        handling = "Imputed" if imputed[i] and r.get("mi") else "Case excluded"
        rows.append([name, roles[i], counts[i], 100 * counts[i] / total if total else None, handling])
    if r.get("mi"):
        foot = (f"{r.get('n')} of {total} cases used. Missing predictor values are imputed; a case missing "
                "any other variable is excluded.")
    else:
        foot = (f"{r.get('n')} of {total} cases used. A case is excluded when any of these is missing, so the "
                "counts can overlap. Complete-case estimates are unbiased only if missingness does not depend "
                "on the outcome given the predictors; otherwise consider multiple imputation.")
    return table(
        "Missing Values",
        [{"name": "Variable", "type": "str"}, {"name": "Role", "type": "str"}, {"name": "Missing", "type": "int"},
         {"name": "% of cases", "type": "float", "format": ".1f"}, {"name": "Handling", "type": "str"}],
        rows, footnote=foot)


def listwise_blocks(r: dict[str, Any]) -> list[dict]:
    """Blocks a single-fit result adds: the table and, if MI was asked for, why it did not run."""
    blocks = []
    if r.get("missing_mode") == "mi" and not r.get("mi"):
        blocks.append(info("Multiple imputation was requested, but no predictor value is missing in the cases "
                           "used, so these are the ordinary estimates."))
    t = missing_table(r)
    if t:
        blocks.append(t)
    return blocks


def mi_result(test_id: str, title: str, header: str, r: dict[str, Any], ratio_label: str | None = None) -> dict:
    """The result for a multiple-imputation fit: `header` names the model."""
    mi = r["mi"]
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    m = mi.get("m")
    blocks: list[dict[str, Any]] = [info(
        f"{header} **Multiple imputation** by chained equations (mice): {m} imputed data sets, "
        f"{mi.get('maxit')} iterations, seed {mi.get('seed')}. N used = {r.get('n')} of {r.get('n_total')}; "
        f"{mi.get('n_incomplete_rows')} of them had at least one imputed value; excluded = {r.get('n_excluded') or 0} "
        "(missing a variable that is not imputed).")]
    t = missing_table(r)
    if t:
        blocks.append(t)
    if mi.get("interactions"):
        blocks.append(warning(
            "**Interactions:** the imputation model has main effects only, so interaction terms are imputed as if "
            "they were zero and their estimates are biased toward zero. Treat interaction tests as conservative, "
            "or impute within groups (von Hippel 2009; Bartlett et al. 2015)."))
    ignored = [str(x) for x in _lst(mi, "ignored")]
    if ignored:
        blocks.append(info(f"Not pooled across imputations, so not shown: {', '.join(ignored)}."))
    notes = [str(n) for n in _lst(mi, "notes")]
    if notes:
        blocks.append(info("R reported: " + "; ".join(notes)))
    if mi.get("theta_range"):
        lo, hi = _lst(mi, "theta_range")
        blocks.append(info(f"Negative binomial θ was estimated in each imputed data set: {lo:.4g} to {hi:.4g}."))

    methods = mi.get("methods") or {}
    variables = _lst(methods, "variable")
    if variables:
        blocks.append(table(
            "Imputation Model",
            [{"name": "Variable", "type": "str"}, {"name": "Missing", "type": "int"}, {"name": "Method", "type": "str"}],
            [[variables[i], _lst(methods, "n_missing")[i],
              METHODS.get(str(_lst(methods, "method")[i]), _lst(methods, "method")[i])] for i in range(len(variables))],
            footnote="Each variable is imputed from all the others in the model, including the response."))

    finite = mi.get("dfcom") is not None
    tests = mi.get("tests") or []
    if tests:
        blocks.append(table(
            "Pooled Tests of Model Effects",
            [{"name": "Source", "type": "str"}, {"name": "F", **_F2}, {"name": "df₁", "type": "int"},
             {"name": "df₂", "type": "float", "format": ".1f"}, {"name": "p", "type": "str"},
             {"name": "RIV", **_F2}],
            [[t.get("term"), t.get("f"), t.get("df1"), t.get("df2"), format_p_value(t.get("p")), t.get("riv")]
             for t in tests],
            footnote=("D1 pooled Wald tests that a term's coefficients are all zero (Li, Raghunathan & Rubin 1991"
                      + ("; small-sample df, Reiter 2007" if finite else "") + "), each given all the other terms "
                      "under sum-to-zero coding, as Type III. A 1-df term is the pooled t test squared. RIV is the "
                      "relative increase in variance due to missing data.")))

    c = mi.get("coefficients") or {}
    terms = _lst(c, "term")
    cols = [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G},
            {"name": "df", "type": "float", "format": ".1f"}, {"name": "t", **_F2}, {"name": "p", "type": "str"},
            {"name": f"{level} CI", "type": "str"}]
    if ratio_label:
        cols += [{"name": ratio_label, **_G}, {"name": f"{level} CI ({ratio_label})", "type": "str"}]
    cols.append({"name": "FMI", **_F2})
    rows = []
    for i, term in enumerate(terms):
        b, low, high = _lst(c, "b")[i], _lst(c, "low")[i], _lst(c, "high")[i]
        row = [term, b, _lst(c, "se")[i], _lst(c, "df")[i], _lst(c, "stat")[i], format_p_value(_lst(c, "p")[i]),
               ci(low, high, ".4f")]
        if ratio_label:
            if term == "Intercept":
                row += [None, ""]
            else:
                row += [math.exp(b), ci(math.exp(low), math.exp(high), ".4f")]
        row.append(_lst(c, "fmi")[i])
        rows.append(row)
    blocks.append(table(
        "Pooled Coefficients", cols, rows,
        footnote=("Rubin's rules: the estimate is the mean over imputations and the variance adds the between-"
                  "imputation variance to the mean within-imputation variance (Rubin 1987), with Barnard & Rubin's "
                  "(1999) df" + ("" if finite else " (no complete-data df: the large-sample case)")
                  + ". FMI is the fraction of missing information.")))

    r2 = mi.get("r2")
    if r2:
        adj = mi.get("adj_r2") or {}
        blocks.append(table(
            "Pooled Model Fit",
            [{"name": "Statistic", "type": "str"}, {"name": "Estimate", **_F2}, {"name": "95% CI", "type": "str"},
             {"name": "FMI", **_F2}],
            [["R²", r2.get("est"), ci(r2.get("lo 95"), r2.get("hi 95"), ".3f"), r2.get("fmi")],
             ["Adjusted R²", adj.get("est"), ci(adj.get("lo 95"), adj.get("hi 95"), ".3f"), adj.get("fmi")]],
            footnote="Pooled on Fisher's z scale of √R² (Harel 2009)."))

    steps = [
        step(1, "Impute", r"Y_{mis}^{(\ell)} \sim p(Y_{mis} \mid Y_{obs}), \quad \ell = 1, \dots, m",
             subresult=f"m = {m}"),
        step(2, "Fit each data set", r"\hat Q_\ell, \; U_\ell = \widehat{\mathrm{Var}}(\hat Q_\ell)"),
        step(3, "Pool (Rubin's rules)",
             r"\bar Q = \frac{1}{m}\sum_\ell \hat Q_\ell, \quad T = \bar U + \left(1 + \tfrac{1}{m}\right) B"),
    ]
    return result(test_id, title, blocks, steps=steps)
