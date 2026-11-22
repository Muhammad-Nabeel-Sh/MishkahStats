"""Generalized Estimating Equations: population-averaged models for clustered outcomes.

Marginal GLMs (normal, binomial, Poisson, Gamma) with a working correlation and
sandwich standard errors, on the shared model specification. See
``engine/r_scripts/gee_model.R``; registered through ``r_registry_extra``.
"""

from __future__ import annotations

import math
from typing import Any

from glm_model_methods import FAMILIES as GLM_FAMILIES
from linear_model_methods import ADJUST, CODING_OPTIONS, CONTRASTS, _lst, coding_note, planned_blocks
from model_missing import listwise_blocks
import model_compat
from results import ci, format_p_value, info, result, step, table, warning

FAMILIES = {"gaussian": "Normal (continuous outcome)",
            **{k: GLM_FAMILIES[k] for k in ("binomial", "poisson", "gamma")}}
LINKS = {"auto": "Canonical (identity, logit or log)", "identity": "Identity", "logit": "Logit", "probit": "Probit",
         "cloglog": "Complementary log-log", "log": "Log", "sqrt": "Square root", "inverse": "Inverse"}
CORSTR = {"exchangeable": "Exchangeable (all pairs equally correlated)",
          "independence": "Independence (robust SEs only)",
          "ar1": "AR(1) (correlation decays with distance in order)",
          "unstructured": "Unstructured (every pair of positions its own)"}
STD_ERR = {"san.se": "Robust sandwich (default)", "jack": "Approximate jackknife (fewer clusters)",
           "fij": "Fully iterated jackknife (fewest clusters; slow)"}
SAVED = {"fitted": ("PRE", "Predicted values (population-averaged)"), "pearson": ("PEA", "Pearson residuals")}
_F = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}


def _ratio_name(r: dict) -> str | None:
    link, family = str(r.get("link")), str(r.get("family"))
    if link == "logit":
        return "Odds ratio"
    if link == "log":
        return "Rate ratio" if family == "poisson" else "Ratio"
    return None


def _exp(x: Any) -> float | None:
    try:
        return math.exp(float(x))
    except (TypeError, ValueError, OverflowError):
        return None


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    response, formula = str(r.get("response")), str(r.get("formula"))
    family, link = str(r.get("family")), str(r.get("link"))
    corstr = str(r.get("corstr"))
    parts = [f"**{response} ~ {formula}**{'' if r.get('intercept') is not False else ' (no intercept)'}.",
             f"{FAMILIES[family].split(' (')[0]} family, {link} link; {CORSTR[corstr].split(' (')[0].lower()} working "
             f"correlation within {r.get('cluster')}"
             + (f", ordered by {_lst(r, 'order')[0]}" if _lst(r, "order") else "") + "."]
    if _lst(r, "trials"):
        parts.append(f"{response} events out of {_lst(r, 'trials')[0]} trials.")
    elif r.get("event") is not None:
        parts.append(f"Modelling the probability that {response} = {r.get('event')} (against {r.get('reference')}).")
    if _lst(r, "exposure"):
        parts.append(f"Offset: log({_lst(r, 'exposure')[0]}).")
    parts.append(f"N used = {r.get('n')} of {r.get('n_total')} in {r.get('clusters')} clusters; excluded = "
                 f"{r.get('n_excluded') or 0} (missing in a selected variable).")
    blocks: list[dict[str, Any]] = [info(" ".join(parts))]
    blocks.extend(listwise_blocks(r))

    clusters = r.get("clusters") or 0
    if clusters < 40 and r.get("std_err") == "san.se":
        blocks.append(warning(
            f"**Few clusters ({clusters}):** the sandwich SE is biased downward with fewer than about 40 clusters, "
            "so tests run liberal. Use a jackknife SE, and treat borderline p-values with caution."))
    if not r.get("converged", True):
        blocks.append(warning("**The estimating equations did not converge.** Do not use these estimates."))
    notes = [str(n) for n in _lst(r, "notes")]
    if notes:
        blocks.append(warning("R reported: " + "; ".join(notes)))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))

    t = r["tests"]
    terms = _lst(t, "term")
    se_label = STD_ERR[str(r.get("std_err"))].split(" (")[0].lower()
    blocks.append(table(
        "Tests of Model Effects",
        [{"name": "Source", "type": "str"}, {"name": "Wald χ²", **_F}, {"name": "df", "type": "int"},
         {"name": "p", "type": "str"}],
        [[terms[i], _lst(t, "stat")[i], _lst(t, "df")[i], format_p_value(_lst(t, "p")[i])] for i in range(len(terms))],
        footnote=(f"Type III Wald tests from a sum-to-zero fit with {se_label} standard errors. GEE has no "
                  "likelihood, so there are no likelihood-ratio tests.")))

    c = r["coefficients"]
    ratio = _ratio_name(r)
    head = [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G}, {"name": "z", **_F},
            {"name": "p", "type": "str"}, {"name": f"{level} CI", "type": "str"}]
    if ratio:
        head += [{"name": ratio, **_G}, {"name": f"{level} CI ({ratio})", "type": "str"}]
    head.append({"name": "Model-based SE", **_G})
    rows = []
    for i, term in enumerate(_lst(c, "term")):
        b, low, high = _lst(c, "b")[i], _lst(c, "low")[i], _lst(c, "high")[i]
        row = [term, b, _lst(c, "se")[i], _lst(c, "stat")[i], format_p_value(_lst(c, "p")[i]), ci(low, high, ".4f")]
        if ratio:
            row += ([None, ""] if term == "Intercept" else [_exp(b), ci(_exp(low), _exp(high), ".4f")])
        row.append(_lst(c, "se_naive")[i])
        rows.append(row)
    blocks.append(table(
        "Coefficients", head, rows,
        footnote=(f"{STD_ERR[str(r.get('std_err'))]} standard errors. "
                  f"{coding_note(r)} These are population-averaged effects "
                  "(averaged over clusters), unlike a mixed model's subject-specific ones. A large gap between the "
                  "robust and model-based SEs suggests the working correlation is a poor fit.")))

    w = r.get("working") or {}
    q = r.get("qic") or {}
    fit_rows: list[list[Any]] = [["Observations (n)", r.get("n")], ["Clusters", clusters],
                                 ["Observations per cluster: minimum", r.get("cluster_min")],
                                 ["Observations per cluster: mean", r.get("cluster_mean")],
                                 ["Observations per cluster: maximum", r.get("cluster_max")]]
    names = _lst(w, "name")
    values = _lst(w, "value")
    if len(values) <= 10:
        for i, v in enumerate(values):
            fit_rows.append([f"Working correlation: {names[i] if i < len(names) else 'alpha'}", v])
    else:
        blocks.append(info(f"Unstructured working correlation: {len(values)} pairs, from {min(values):.3f} "
                           f"to {max(values):.3f}."))
    fit_rows.append(["Scale (dispersion)", r.get("scale")])
    for key in ("QIC", "QICu", "CIC"):
        if q.get(key) is not None:
            fit_rows.append([key, q.get(key)])
    blocks.append(table("Model Fit", [{"name": "Statistic", "type": "str"}, {"name": "Value", **_G}], fit_rows,
                        footnote="QIC (Pan 2001) compares working correlations and terms; smaller is better."))

    for e in r.get("emmeans") or []:
        factors = [str(x) for x in _lst(e, "main") + _lst(e, "by")]
        levels = e.get("levels") or {}
        cols = [_lst(levels, f) for f in factors]
        means, ses, lows, highs = (_lst(e, k) for k in ("emmean", "se", "low", "high"))
        blocks.append(table(
            f"Estimated Marginal Means: {e.get('spec')}",
            [{"name": f, "type": "str"} for f in factors]
            + [{"name": "Mean", **_G}, {"name": "SE", **_G}, {"name": f"{level} CI", "type": "str"}],
            [[col[i] for col in cols] + [means[i], ses[i], ci(lows[i], highs[i], ".4f")] for i in range(len(means))],
            footnote="On the response scale, with robust standard errors."))
        pairs = e.get("pairs")
        if pairs:
            kind = {"odds.ratio": "Odds ratio", "ratio": "Ratio"}.get(str(pairs.get("kind")), "Difference")
            by = _lst(pairs, "by")
            contrasts = _lst(pairs, "contrast")
            blocks.append(table(
                f"Pairwise Comparisons: {e.get('spec')}",
                ([{"name": "Within", "type": "str"}] if by else [])
                + [{"name": "Comparison", "type": "str"}, {"name": kind, **_G}, {"name": "SE", **_G},
                   {"name": "z", **_F}, {"name": "p (adj.)", "type": "str"}, {"name": f"{level} CI", "type": "str"}],
                [([by[i]] if by else []) + [contrasts[i], _lst(pairs, "estimate")[i], _lst(pairs, "se")[i],
                                            _lst(pairs, "stat")[i], format_p_value(_lst(pairs, "p")[i]),
                                            ci(_lst(pairs, "low")[i], _lst(pairs, "high")[i], ".4f")]
                 for i in range(len(contrasts))],
                footnote=str(pairs.get("note") or "") or None))
    blocks.extend(planned_blocks(r, level, _ratio_name(r)))

    steps = [
        step(1, "Marginal model", r"g(E[y_{ij}]) = x_{ij}^\top \beta", subresult=f"{response} ~ {formula}"),
        step(2, "Estimating equations",
             r"\sum_i D_i^\top V_i^{-1} (y_i - \mu_i) = 0, \quad V_i = \phi A_i^{1/2} R(\alpha) A_i^{1/2}",
             subresult=CORSTR[corstr]),
        step(3, "Sandwich variance",
             r"\widehat{\operatorname{Var}}(\hat\beta) = B^{-1} \Big(\sum_i D_i^\top V_i^{-1} \hat e_i \hat e_i^\top V_i^{-1} D_i\Big) B^{-1}"),
    ]
    out = result("r_gee_model", f"GEE — {response}", blocks, steps=steps)
    save = r.get("save") or {}
    columns = [{"prefix": prefix, "label": f"{label} of {response}", "values": _lst(save, key)}
               for key, (prefix, label) in SAVED.items() if key in save]
    if columns:
        out["save_columns"] = columns
    return out


SPECS = [{
    "action": "gee_model",
    "name": "Generalized Estimating Equations (Population-Averaged GEE)",
    "group": "Mixed Models",
    "category": "GEE",
    "sub": "GEE",
    "roles": [
        {"name": "dv", "label": "Response (Y)", "kind": "variable", "required": True},
        {"name": "factors", "label": "Factors (categorical)", "kind": "variables", "min": 0},
        {"name": "covariates", "label": "Covariates (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "cluster", "label": "Cluster (subject, clinic, ...)", "kind": "variable", "required": True,
         "auto": False},
        {"name": "order", "label": "Order within cluster (visit, time; needed for AR(1), unstructured)",
         "kind": "variable", "numeric": True, "auto": False},
        {"name": "trials", "label": "Number of trials (binomial, optional)", "kind": "variable", "numeric": True,
         "auto": False},
        {"name": "exposure", "label": "Exposure (counts, optional; log offset)", "kind": "variable", "numeric": True,
         "auto": False},
        {"name": "weight", "label": "Weights (optional)", "kind": "variable", "numeric": True, "auto": False},
    ],
    "multi": ["factors", "covariates"],
    "options": [
        {"name": "family", "label": "Family", "kind": "select", "default": "gaussian",
         "options": [{"value": k, "label": v} for k, v in FAMILIES.items()]},
        {"name": "link", "label": "Link", "kind": "select", "default": "auto",
         "options": [{"value": k, "label": v} for k, v in LINKS.items()]},
        {"name": "event", "label": "Event category (binomial; blank: the last)", "kind": "text", "placeholder": "e.g. yes"},
        {"name": "corstr", "label": "Working correlation", "kind": "select", "default": "exchangeable",
         "options": [{"value": k, "label": v} for k, v in CORSTR.items()]},
        {"name": "std_err", "label": "Standard errors", "kind": "select", "default": "san.se",
         "options": [{"value": k, "label": v} for k, v in STD_ERR.items()]},
        {"name": "terms", "label": "Model terms", "kind": "terms", "from": ["factors", "covariates"],
         "placeholder": "Blank: all factor interactions + covariates. E.g. A*B + x"},
        {"name": "contrast", "label": "Factor coding in the coefficients table", "kind": "select",
         "default": "treatment", "options": [{"value": k, "label": v} for k, v in CONTRASTS.items()]},
        *CODING_OPTIONS,
        {"name": "intercept", "label": "Include an intercept", "kind": "checkbox", "default": True},
        {"name": "emm", "label": "Estimated marginal means", "kind": "text",
         "placeholder": "A, A:B (cells), A | B (A within each B)"},
        {"name": "adjust", "label": "Post-hoc adjustment", "kind": "select", "default": "tukey",
         "options": [{"value": k, "label": v} for k, v in ADJUST.items()]},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
        {"name": "save_fitted", "label": "Save predicted values", "kind": "checkbox", "default": False},
        {"name": "save_pearson", "label": "Save Pearson residuals", "kind": "checkbox", "default": False},
    ],
    "builder": assemble,
}]

# Compatibility mode: another package's defaults (model_compat.py).
SPECS[0]["options"].insert(0, model_compat.OPTION)
SPECS[0]["prepare"] = model_compat.prepare("gee", SPECS[0]["options"])
