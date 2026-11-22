"""Generalized Mixed Models: the model builder's dialog for clustered non-normal outcomes.

Logistic, probit, Poisson, negative binomial and Gamma mixed models on the shared
model specification, fitted by maximum likelihood (Laplace or adaptive
Gauss-Hermite quadrature). See ``engine/r_scripts/glmm_model.R``; registered
through ``r_registry_extra``.
"""

from __future__ import annotations

import math
from typing import Any

from glm_model_methods import FAMILIES as GLM_FAMILIES
from linear_model_methods import ADJUST, CODING_OPTIONS, CONTRASTS, _lst, coding_note, planned_blocks
from mixed_model_methods import _variance_blocks
from model_missing import listwise_blocks
import model_compat
from results import ci, format_p_value, info, num, result, step, table, warning

FAMILIES = {k: GLM_FAMILIES[k] for k in ("binomial", "poisson", "negbin", "gamma")}
LINKS = {"auto": "Canonical (logit for binomial, log otherwise)", "logit": "Logit", "probit": "Probit",
         "cloglog": "Complementary log-log", "log": "Log", "identity": "Identity", "inverse": "Inverse"}
SS_LABELS = {"2": "Type II (marginal to higher-order terms)", "3": "Type III (each term last; sum-to-zero coding)"}
ESTIMATION = {"laplace": "Laplace approximation", "agq": "Adaptive Gauss–Hermite quadrature"}
SAVED = {
    "fitted": ("PRE", "Conditional predicted values (with random effects)"),
    "marginal": ("PRM", "Predicted values with random effects at 0"),
    "pearson": ("PEA", "Pearson residuals"),
}
_F = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}


def _ratio_name(r: dict) -> str | None:
    link, family = str(r.get("link")), str(r.get("family"))
    if link == "logit":
        return "Odds ratio"
    if link == "log":
        return "Rate ratio" if family in ("poisson", "negbin") else "Ratio"
    return None


def _exp(x: Any) -> float | None:
    try:
        return math.exp(float(x))
    except (TypeError, ValueError, OverflowError):
        return None


def _tests_block(r: dict) -> dict:
    t = r["tests"]
    terms = _lst(t, "term")
    rows = [[terms[i], _lst(t, "stat")[i], _lst(t, "df")[i], format_p_value(_lst(t, "p")[i])] for i in range(len(terms))]
    return table(
        "Tests of Fixed Effects",
        [{"name": "Source", "type": "str"}, {"name": "Wald χ²", **_F}, {"name": "df", "type": "int"},
         {"name": "p", "type": "str"}],
        rows,
        footnote=(f"{SS_LABELS[str(r.get('ss_type'))]}. Wald tests treat the variance components as known, so they "
                  "run liberal with few groups; likelihood-ratio comparisons or a parametric bootstrap are more "
                  "accurate there."))


def _coefficient_block(r: dict, level: str) -> dict:
    c = r["coefficients"]
    terms = _lst(c, "term")
    ratio = _ratio_name(r)
    head = [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G}, {"name": "z", **_F},
            {"name": "p", "type": "str"}, {"name": f"{level} CI", "type": "str"}]
    if ratio:
        head += [{"name": ratio, **_G}, {"name": f"{level} CI ({ratio})", "type": "str"}]
    rows = []
    for i, term in enumerate(terms):
        b, low, high = _lst(c, "b")[i], _lst(c, "low")[i], _lst(c, "high")[i]
        row = [term, b, _lst(c, "se")[i], _lst(c, "stat")[i], format_p_value(_lst(c, "p")[i]), ci(low, high, ".4f")]
        if ratio:
            row += ([None, ""] if term == "Intercept" else [_exp(b), ci(_exp(low), _exp(high), ".4f")])
        rows.append(row)
    foot = (f"{coding_note(r)} Estimates are conditional "
            "on the random effects (subject-specific), not population-averaged: for a population-averaged effect "
            "use generalized estimating equations.")
    return table("Fixed Effects", head, rows, footnote=foot)


def _emm_blocks(r: dict, level: str) -> list[dict]:
    blocks: list[dict] = []
    scale = "probability" if r.get("family") == "binomial" else "mean"
    for e in r.get("emmeans") or []:
        factors = [str(x) for x in _lst(e, "main") + _lst(e, "by")]
        levels = e.get("levels") or {}
        cols = [_lst(levels, f) for f in factors]
        means, ses, lows, highs = (_lst(e, k) for k in ("emmean", "se", "low", "high"))
        rows = [[col[i] for col in cols] + [means[i], ses[i], ci(lows[i], highs[i], ".4f")] for i in range(len(means))]
        blocks.append(table(
            f"Estimated Marginal Means: {e.get('spec')}",
            [{"name": f, "type": "str"} for f in factors]
            + [{"name": f"Estimated {scale}", **_G}, {"name": "SE", **_G}, {"name": f"{level} CI", "type": "str"}],
            rows,
            footnote=(f"On the {scale} scale, for a group whose random effects are 0 (not averaged over groups)."
                      + (f" Covariates at their means: {', '.join(map(str, _lst(r, 'covariates')))}."
                         if _lst(r, "covariates") else ""))))
        pairs = e.get("pairs")
        if pairs:
            contrasts = _lst(pairs, "contrast")
            by = _lst(pairs, "by")
            kind = {"odds.ratio": "Odds ratio", "ratio": "Ratio"}.get(str(pairs.get("kind")), "Difference")
            head = ([{"name": "Within", "type": "str"}] if by else []) + [
                {"name": "Comparison", "type": "str"}, {"name": kind, **_G}, {"name": "SE", **_G},
                {"name": "z", **_F}, {"name": "p (adj.)", "type": "str"}, {"name": f"{level} CI", "type": "str"}]
            rows = [([by[i]] if by else [])
                    + [contrasts[i], _lst(pairs, "estimate")[i], _lst(pairs, "se")[i], _lst(pairs, "stat")[i],
                       format_p_value(_lst(pairs, "p")[i]), ci(_lst(pairs, "low")[i], _lst(pairs, "high")[i], ".4f")]
                    for i in range(len(contrasts))]
            blocks.append(table(f"Pairwise Comparisons: {e.get('spec')}", head, rows,
                                footnote=str(pairs.get("note") or "") or None))
    return blocks


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    response = str(r.get("response"))
    fixed, random_part = str(r.get("fixed_formula")), str(r.get("random_formula"))
    family, link = str(r.get("family")), str(r.get("link"))
    estimation = ESTIMATION.get(str(r.get("estimation")), r.get("estimation"))
    if r.get("estimation") == "agq":
        estimation += f" ({r.get('nagq')} points)"
    parts = [f"**{response} ~ {fixed} + {random_part}**{'' if r.get('intercept') is not False else ' (no intercept)'}.",
             f"{FAMILIES[family].split(' (')[0]} family, {link} link; maximum likelihood by {estimation}."]
    if _lst(r, "trials"):
        parts.append(f"Modelling the probability of an event per trial: {response} events out of "
                     f"{_lst(r, 'trials')[0]} trials.")
    elif r.get("event") is not None:
        parts.append(f"Modelling the probability that {response} = {r.get('event')} (against {r.get('reference')}).")
    if _lst(r, "exposure"):
        parts.append(f"Offset: log({_lst(r, 'exposure')[0]}).")
    parts.append(f"N used = {r.get('n')} of {r.get('n_total')}; excluded = {r.get('n_excluded') or 0} (missing in a "
                 f"selected variable{' or zero weight' if _lst(r, 'weight') else ''}).")
    blocks: list[dict[str, Any]] = [info(" ".join(parts))]
    blocks.extend(listwise_blocks(r))

    if not r.get("converged", True):
        blocks.append(warning("**The fit may not have converged.** Check the messages below; simpler random terms "
                              "or rescaled covariates usually help."))
    if r.get("singular"):
        blocks.append(warning(
            "**Singular fit:** a variance is estimated at 0 or a correlation at ±1, so the data do not support "
            "this many random effects. Tests can be unreliable. Consider simpler random terms, guided by the "
            "study design rather than by this result alone."))
    notes = [str(n) for n in _lst(r, "notes")]
    if notes:
        blocks.append(warning("R reported: " + "; ".join(notes)))
    disp = r.get("dispersion")
    if family == "poisson" and disp is not None and disp > 1.5:
        blocks.append(warning(
            f"**Overdispersion:** Pearson χ² / df = {num(disp, '.2f')} where a Poisson model expects about 1, so "
            "standard errors are too small. Consider the negative binomial family or an observation-level random "
            "effect."))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))

    blocks.append(_tests_block(r))
    blocks.append(_coefficient_block(r, level))
    blocks.extend(_variance_blocks(r, level))

    rt = r.get("random_tests")
    if rt:
        terms = _lst(rt, "term")
        blocks.append(table(
            "Tests of Random Effects",
            [{"name": "Random term", "type": "str"}, {"name": "Compared with", "type": "str"},
             {"name": "LR χ²", **_F}, {"name": "df", "type": "int"}, {"name": "p", "type": "str"}],
            [[terms[i], _lst(rt, "what")[i], _lst(rt, "stat")[i], _lst(rt, "df")[i], format_p_value(_lst(rt, "p")[i])]
             for i in range(len(terms))],
            footnote=("Likelihood ratios of refitted models. The null value of a variance is on the boundary, so "
                      "these p-values are conservative (about twice too large for a single variance).")))

    g = r.get("group_counts") or {}
    rows: list[list[Any]] = [["Observations (n)", r.get("n")]]
    for i, name in enumerate(_lst(g, "name")):
        rows.append([f"Groups: {name}", _lst(g, "n")[i]])
        rows.append([f"Observations per {name}: mean", _lst(g, "mean")[i]])
    r2 = r.get("r2") or {}
    if r2:
        rows += [["R² marginal (fixed effects)", r2.get("marginal")],
                 ["R² conditional (fixed + random)", r2.get("conditional")]]
    icc = r.get("icc")
    if icc:
        for i, group in enumerate(_lst(icc, "group")):
            rows.append([f"ICC (latent scale): {group}", _lst(icc, "icc")[i]])
    if r.get("theta") is not None:
        rows.append(["Negative binomial θ", r.get("theta")])
    if family == "gamma" and r.get("sigma") is not None:
        rows.append(["Dispersion (σ²)", r.get("sigma") ** 2])
    if disp is not None:
        rows.append(["Pearson χ² / df", disp])
    rows += [["Log-likelihood", r.get("log_lik")], ["Deviance (−2 log-likelihood)", r.get("deviance")],
             ["AIC", r.get("aic")], ["BIC", r.get("bic")]]
    foot = "R² follows Nakagawa, Johnson & Schielzeth (2017)."
    if icc:
        foot += " The latent-scale ICC uses π²/3 (logit) or 1 (probit) as the level-1 variance."
    blocks.append(table("Model Fit", [{"name": "Statistic", "type": "str"}, {"name": "Value", **_G}], rows, footnote=foot))
    blocks.extend(_emm_blocks(r, level))
    blocks.extend(planned_blocks(r, level, _ratio_name(r)))

    steps = [
        step(1, "Model", r"g(E[y \mid u]) = X\beta + Zu, \quad u \sim N(0, G)",
             subresult=f"{response} ~ {fixed} + {random_part}"),
        step(2, "Marginal likelihood", r"L(\beta, \theta) = \prod_j \int f(y_j \mid u_j; \beta)\, \phi(u_j; G)\, du_j",
             subresult=estimation),
        step(3, "Wald tests of fixed effects",
             r"\chi^2 = \hat\beta^\top L^\top (L \widehat{\operatorname{Var}}(\hat\beta) L^\top)^{-1} L \hat\beta",
             subresult=SS_LABELS[str(r.get("ss_type"))]),
    ]
    out = result("r_generalized_mixed_model", f"Generalized Mixed Model — {response}", blocks, steps=steps)
    save = r.get("save") or {}
    columns = [{"prefix": prefix, "label": f"{label} of {response}", "values": _lst(save, key)}
               for key, (prefix, label) in SAVED.items() if key in save]
    if columns:
        out["save_columns"] = columns
    return out


SPECS = [{
    "action": "generalized_mixed_model",
    "name": "Generalized Mixed Models (Logistic, Poisson, Negative Binomial)",
    "group": "Mixed Models",
    "category": "Generalized Mixed",
    "sub": "Generalized Mixed",
    "roles": [
        {"name": "dv", "label": "Response (Y; events when trials are given)", "kind": "variable", "required": True},
        {"name": "factors", "label": "Fixed factors (categorical)", "kind": "variables", "min": 0},
        {"name": "covariates", "label": "Fixed covariates (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "groups", "label": "Grouping variables (subject, school, ...)", "kind": "variables", "min": 1, "auto": False},
        {"name": "random_slopes", "label": "Random slopes (also select them as fixed)", "kind": "variables", "min": 0},
        {"name": "trials", "label": "Number of trials (binomial, optional)", "kind": "variable", "numeric": True,
         "auto": False},
        {"name": "exposure", "label": "Exposure (counts, optional; enters as log offset)", "kind": "variable",
         "numeric": True, "auto": False},
        {"name": "weight", "label": "Weights (optional)", "kind": "variable", "numeric": True, "auto": False},
    ],
    "multi": ["factors", "covariates", "groups", "random_slopes"],
    "options": [
        {"name": "family", "label": "Family", "kind": "select", "default": "binomial",
         "options": [{"value": k, "label": v} for k, v in FAMILIES.items()]},
        {"name": "link", "label": "Link", "kind": "select", "default": "auto",
         "options": [{"value": k, "label": v} for k, v in LINKS.items()]},
        {"name": "event", "label": "Event category (binomial; blank: the last)", "kind": "text", "placeholder": "e.g. yes"},
        {"name": "terms", "label": "Fixed-effect terms", "kind": "terms", "from": ["factors", "covariates"],
         "placeholder": "Blank: all factor interactions + covariates. E.g. A*B + x"},
        {"name": "random", "label": "Random terms (blank: an intercept per group, plus any slopes above)", "kind": "text",
         "placeholder": "(1 + age | subject), (1 | school/class)"},
        {"name": "estimation", "label": "Likelihood approximation", "kind": "select", "default": "laplace",
         "options": [{"value": "laplace", "label": "Laplace (default; any random terms)"},
                     {"value": "agq", "label": "Adaptive quadrature (one random intercept; more accurate)"}]},
        {"name": "nagq", "label": "Quadrature points", "kind": "number", "default": 15, "min": 2, "max": 50, "step": 1},
        {"name": "ss_type", "label": "Tests of effects", "kind": "select", "default": "3",
         "options": [{"value": "3", "label": "Type III (SPSS default)"}, {"value": "2", "label": "Type II"}]},
        {"name": "contrast", "label": "Factor coding in the fixed-effects table", "kind": "select",
         "default": "treatment", "options": [{"value": k, "label": v} for k, v in CONTRASTS.items()]},
        *CODING_OPTIONS,
        {"name": "intercept", "label": "Include a fixed intercept", "kind": "checkbox", "default": True},
        {"name": "emm", "label": "Estimated marginal means", "kind": "text",
         "placeholder": "A, A:B (cells), A | B (A within each B)"},
        {"name": "adjust", "label": "Post-hoc adjustment", "kind": "select", "default": "tukey",
         "options": [{"value": k, "label": v} for k, v in ADJUST.items()]},
        {"name": "random_tests", "label": "Likelihood-ratio tests of random terms", "kind": "checkbox", "default": True},
        {"name": "vc_ci", "label": "Profile intervals for random SDs (slower)", "kind": "checkbox", "default": False},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
        {"name": "save_fitted", "label": "Save conditional predicted values", "kind": "checkbox", "default": False},
        {"name": "save_marginal", "label": "Save predicted values with random effects at 0", "kind": "checkbox",
         "default": False},
        {"name": "save_pearson", "label": "Save Pearson residuals", "kind": "checkbox", "default": False},
    ],
    "builder": assemble,
}]

# Compatibility mode: another package's defaults (model_compat.py).
SPECS[0]["options"].insert(0, model_compat.OPTION)
SPECS[0]["prepare"] = model_compat.prepare("glmm", SPECS[0]["options"])
