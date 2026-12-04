"""Missing data in the model builder: the missing-values table and pooled results.

Every model-builder dialog shows which selected variables are missing and how
those cases were handled. With multiple imputation (``engine/r_scripts/model_mi.R``)
the Linear, Generalized Linear and Survival dialogs show pooled results instead
of their single-fit tables.
"""

from __future__ import annotations

import math
from typing import Any

from results import ci, format_p_value, info, num, result, step, table, warning

_F2 = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}

METHODS = {
    "pmm": "Predictive mean matching",
    "logreg": "Logistic regression",
    "polyreg": "Multinomial logistic regression",
    "polr": "Proportional-odds logistic regression",
    "norm": "Bayesian linear regression",
    "2l.pan": "Two-level normal model with a cluster random intercept (2l.pan)",
    "2l.bin": "Two-level logistic model with a cluster random intercept (2l.bin)",
    "smc": "Substantive-model-compatible (jomo), with the model's interactions",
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
    {"name": "mi_interactions", "label": "Interactions in the imputation model", "kind": "select", "default": "auto",
     "options": [{"value": "auto", "label": "Carry them (within groups, or compatible with the model)"},
                 {"value": "main", "label": "Main effects only"}]},
    {"name": "mnar_variable", "label": "MNAR sensitivity: variable whose imputed values are shifted (the response "
     "or a numeric predictor)", "kind": "text", "placeholder": "Blank: none. E.g. the outcome"},
    {"name": "mnar_deltas", "label": "MNAR sensitivity: shifts (δ) to try", "kind": "text",
     "placeholder": "Blank: ±0.5 and ±1 SD. E.g. -2, -1, 1, 2"},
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
    handling = mi.get("interaction_handling")
    if mi.get("interactions") and handling == "groups":
        blocks.append(info(
            f"**Interactions:** imputed separately within each group of {mi.get('imputed_by')}, so every "
            "interaction with it is carried by the imputations (von Hippel 2009)."))
    elif mi.get("interactions") and handling == "smc":
        blocks.append(info(
            "**Interactions:** imputed compatibly with this model, interactions included (substantive-model-"
            "compatible imputation; Goldstein, Carpenter & Browne 2014, by jomo), so interaction estimates are not "
            "biased toward zero. jomo describes these functions as beta software."))
    elif mi.get("interactions"):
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

    dg = mi.get("diagnostics")
    if dg:
        def _rng(key, fmt):
            d = dg.get(key) or {}
            return f"{num(d.get('median'), fmt)} ({num(d.get('min'), fmt)} to {num(d.get('max'), fmt)})"
        mm = dg.get("m")
        blocks.append(table(
            "Assumption Checks Across Imputations",
            [{"name": "Check", "type": "str"}, {"name": "Median (range) over imputations", "type": "str"},
             {"name": "Imputations flagged", "type": "str"}],
            [["Shapiro–Wilk p (residual normality)", _rng("shapiro_p", ".4f"), f"{dg.get('m_shapiro')} of {mm}"],
             ["Breusch–Pagan p (constant variance)", _rng("bp_p", ".4f"), f"{dg.get('m_bp')} of {mm}"],
             ["Largest Cook's distance", _rng("max_cook", ".3f"), ""],
             ["Cases with Cook's D > 4/n", _rng("n_cook", ".0f"), ""],
             ["Largest leverage", _rng("max_leverage", ".3f"), ""]],
            footnote=("Residual tests have no pooled form, so each is run on every imputed data set's fit "
                      "(van Buuren 2018, §5.2). Flagged = p < 0.05.")))
    mb = mi.get("blocks")
    if mb:
        mb = mb if isinstance(mb, list) else [mb]
        blocks.append(table(
            "Pooled Hierarchical Blocks",
            [{"name": "Block", "type": "int"}, {"name": "Terms added", "type": "str"},
             {"name": "R²", **_F2}, {"name": "ΔR²", **_F2}, {"name": "F (D1)", **_F2},
             {"name": "df1", "type": "float", "format": ".0f"}, {"name": "df2", "type": "float", "format": ".1f"},
             {"name": "p", "type": "str"}],
            [[b.get("block"), b.get("added"), b.get("r2"), b.get("delta_r2"), b.get("f"), b.get("df1"),
              b.get("df2"), format_p_value(b.get("p"))] for b in mb],
            footnote=("Each block's model is fitted to every imputed data set. R² is pooled by Harel's (2009) "
                      "Fisher-z method and ΔR² is the difference of pooled R² values; F tests the terms the block "
                      "adds, jointly, by the D1 statistic in that block's model.")))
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

    blocks.extend(_pooled_emm_blocks(mi, level))
    blocks.extend(_sensitivity_blocks(mi, alpha))

    steps = [
        step(1, "Impute", r"Y_{mis}^{(\ell)} \sim p(Y_{mis} \mid Y_{obs}), \quad \ell = 1, \dots, m",
             subresult=f"m = {m}"),
        step(2, "Fit each data set", r"\hat Q_\ell, \; U_\ell = \widehat{\mathrm{Var}}(\hat Q_\ell)"),
        step(3, "Pool (Rubin's rules)",
             r"\bar Q = \frac{1}{m}\sum_\ell \hat Q_\ell, \quad T = \bar U + \left(1 + \tfrac{1}{m}\right) B"),
    ]
    return result(test_id, title, blocks, steps=steps)


def _pooled_emm_blocks(mi: dict, level: str) -> list[dict]:
    """Pooled marginal means, pairwise comparisons and planned contrasts."""
    blocks: list[dict] = []
    t_cols = [{"name": "SE", **_G}, {"name": "df", "type": "float", "format": ".1f"}, {"name": "t", **_F2},
              {"name": "p", "type": "str"}, {"name": f"{level} CI", "type": "str"}]
    for e in mi.get("emmeans") or []:
        cells = _lst(e, "cell")
        back = e.get("scale") == "back-transformed"
        blocks.append(table(
            f"Pooled Estimated Marginal Means: {e.get('spec')}",
            [{"name": "Cell", "type": "str"}, {"name": "Mean", **_G},
             {"name": "SE (linear-predictor scale)" if back else "SE", **_G},
             {"name": "df", "type": "float", "format": ".1f"}, {"name": f"{level} CI", "type": "str"}, {"name": "FMI", **_F2}],
            [[cells[i], _lst(e, "emmean")[i], _lst(e, "se")[i], _lst(e, "df")[i],
              ci(_lst(e, "low")[i], _lst(e, "high")[i], ".4f"), _lst(e, "fmi")[i]] for i in range(len(cells))],
            footnote="Pooled by Rubin's rules in each cell" + (", on the linear-predictor scale and back-transformed"
                                                              if back else "") + "."))
        pairs = e.get("pairs")
        if pairs:
            labels = _lst(pairs, "contrast")
            within = _lst(pairs, "within")
            adjust = str(pairs.get("adjust"))
            note = f"p adjusted by {adjust.capitalize()}" if adjust != "none" else "p unadjusted"
            if pairs.get("replaced"):
                note += " (Tukey and Scheffé have no pooled form, so Holm is used)"
            blocks.append(table(
                f"Pooled Pairwise Comparisons: {e.get('spec')}",
                ([{"name": "Within", "type": "str"}] if within else []) + [{"name": "Comparison", "type": "str"},
                                                                           {"name": "Difference", **_G}] + t_cols,
                [([within[i]] if within else []) + [labels[i], _lst(pairs, "estimate")[i], _lst(pairs, "se")[i],
                                                    _lst(pairs, "df")[i], _lst(pairs, "stat")[i],
                                                    format_p_value(_lst(pairs, "p")[i]),
                                                    ci(_lst(pairs, "low")[i], _lst(pairs, "high")[i], ".4f")]
                 for i in range(len(labels))],
                footnote=f"On the linear-predictor scale; {note}. CIs are unadjusted."))
    for g in mi.get("planned") or []:
        labels = _lst(g, "label")
        adjust = str(g.get("adjust") or "none")
        blocks.append(table(
            f"Pooled Planned Contrasts: {g.get('factor')}",
            [{"name": "Contrast", "type": "str"}, {"name": "Weights", "type": "str"}, {"name": "Estimate", **_G}] + t_cols,
            [[labels[i], _lst(g, "weights")[i], _lst(g, "estimate")[i], _lst(g, "se")[i], _lst(g, "df")[i],
              _lst(g, "stat")[i], format_p_value(_lst(g, "p")[i]), ci(_lst(g, "low")[i], _lst(g, "high")[i], ".4f")]
             for i in range(len(labels))],
            footnote=(f"Weights apply to: {', '.join(map(str, _lst(g, 'cells')))}. Pooled by Rubin's rules; "
                      + ("p unadjusted." if adjust == "none" else f"p adjusted by {adjust}."))))
    return blocks


def _sensitivity_blocks(mi: dict, alpha: float) -> list[dict]:
    """MNAR delta-adjustment table and tipping points."""
    sens = mi.get("sensitivity")
    if not sens:
        return []
    t = sens.get("table") or {}
    deltas, terms = _lst(t, "delta"), _lst(t, "term")
    var = sens.get("variable")
    blocks = [table(
        f"MNAR Sensitivity: imputed {var} shifted by δ",
        [{"name": "δ", **_G}, {"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G},
         {"name": "p", "type": "str"}],
        [[deltas[i], terms[i], _lst(t, "b")[i], _lst(t, "se")[i], format_p_value(_lst(t, "p")[i])]
         for i in range(len(deltas))],
        footnote=(f"Delta adjustment (van Buuren 2018, §9.2; SAS PROC MI's MNAR ADJUST): every imputed value of {var} "
                  "is shifted by δ inside the chained equations, as if the missing values were systematically higher "
                  "or lower than the observed ones predict; δ = 0 is the missing-at-random analysis above."
                  + (" The shifts are ±0.5 and ±1 standard deviations of the observed values." if sens.get("default_deltas") else "")
                  + (f" Rows missing {var} are imputed and kept, unlike the usual analysis." if sens.get("response") else "")))]
    lines = []
    for tp in sens.get("tipping") or []:
        if tp.get("term") == "Intercept":
            continue
        state = "significant" if tp.get("significant_at_mar") else "not significant"
        parts = [f"δ = {num(tp['below'], '.4g')}" if tp.get("below") is not None else None,
                 f"δ = {num(tp['above'], '.4g')}" if tp.get("above") is not None else None]
        flips = [p for p in parts if p]
        lines.append(f"**{tp.get('term')}** ({state} at α = {alpha:g} under MAR): "
                     + (f"the conclusion changes at {' and at '.join(flips)}." if flips else
                        "the conclusion holds over every δ tried."))
    if lines:
        blocks.append(info("**Tipping points.** " + " ".join(lines)))
    return blocks
