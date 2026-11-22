"""Generalized Linear Models: the model builder's dialog for non-normal outcomes.

Logistic, probit, Poisson, quasi-Poisson, negative binomial, Gamma and inverse
Gaussian models on the shared model specification. See
``engine/r_scripts/glm_model.R``; registered through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from linear_model_methods import ADJUST, CODING_OPTIONS, CONTRASTS, _lst, coding_note, planned_blocks
from model_missing import MISSING_OPTIONS, listwise_blocks, mi_result
import model_compat
from results import ci, figure, format_p_value, info, num, result, step, success, table, warning

FAMILIES = {
    "binomial": "Binomial (two-category outcome: logistic, probit)",
    "poisson": "Poisson (counts)",
    "quasipoisson": "Quasi-Poisson (overdispersed counts)",
    "negbin": "Negative binomial (overdispersed counts)",
    "gamma": "Gamma (positive, skewed values)",
    "inverse_gaussian": "Inverse Gaussian (positive, strongly skewed values)",
}
RATIO = {"logit": "Odds ratio", "log": "Ratio"}
PAIR_KIND = {"odds.ratio": "Odds ratio", "ratio": "Ratio"}
SS_LABELS = {"1": "Type I (sequential)", "2": "Type II (marginal to higher-order terms)",
             "3": "Type III (each term last; sum-to-zero coding)"}
SAVED = {
    "fitted": ("PRE", "Predicted values"),
    "linear": ("LP", "Linear predictor"),
    "deviance": ("DEV", "Deviance residuals"),
    "pearson": ("PEA", "Pearson residuals"),
    "standardized": ("SDV", "Standardized deviance residuals"),
    "leverage": ("HAT", "Leverage (hat values)"),
    "cooks": ("COO", "Cook's distance"),
}
_F = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}


def _ratio_name(r: dict) -> str | None:
    link, family = str(r.get("link")), str(r.get("family"))
    if link == "logit":
        return "Odds ratio"
    if link == "log":
        return "Rate ratio" if family in ("poisson", "quasipoisson", "negbin") else "Ratio"
    return None


def _exp(x: Any) -> float | None:
    import math

    try:
        return math.exp(float(x))
    except (TypeError, ValueError, OverflowError):
        return None


def _tests_block(r: dict) -> dict:
    t = r["tests"]
    terms = _lst(t, "term")
    estimated = bool(r.get("estimated"))
    test = str(r.get("test"))
    stat_name = "F" if estimated else ("Wald χ²" if test == "Wald" else "LR χ²")
    head = [{"name": "Source", "type": "str"}, {"name": stat_name, **_F}, {"name": "df", "type": "int"}]
    if estimated:
        head.append({"name": "df₂", "type": "int"})
    head.append({"name": "p", "type": "str"})
    rows = []
    for i, term in enumerate(terms):
        row = [term, _lst(t, "stat")[i], _lst(t, "df")[i]]
        if estimated:
            row.append(r.get("df_residual"))
        row.append(format_p_value(_lst(t, "p")[i]))
        rows.append(row)
    if estimated:
        how = (f"F = (change in deviance / df) / φ̂, with dispersion φ̂ = {num(r.get('phi'), '.4g')} "
               "(Pearson χ² / residual df).")
    elif test == "Wald":
        how = "Wald tests of each term's coefficients together."
    else:
        how = "Likelihood-ratio tests: the change in deviance when the term is removed."
        if r.get("family") == "negbin":
            how += " θ is held at its full-model estimate."
    return table("Tests of Model Effects", head, rows, footnote=f"{SS_LABELS[str(r.get('ss_type'))]}. {how}")


def _fit_block(r: dict) -> dict:
    estimated = bool(r.get("estimated"))
    name = "Model F" if estimated else "Model LR χ²"
    df_text = f"{r.get('model_df')}, {r.get('df_residual')}" if estimated else f"{r.get('model_df')}"
    rows: list[list[Any]] = [
        ["Observations (n)", r.get("n")],
        [f"{name} (df {df_text})", r.get("model_stat")],
        ["Model p", format_p_value(r.get("model_p"))],
        ["Null deviance", r.get("null_deviance")],
        [f"Residual deviance (df {r.get('df_residual')})", r.get("deviance")],
        ["Pearson χ² / df", r.get("dispersion")],
    ]
    if r.get("log_lik") is not None:
        rows.append(["Log-likelihood", r.get("log_lik")])
    if r.get("aic") is not None:
        rows += [["AIC", r.get("aic")], ["BIC", r.get("bic")]]
    if r.get("theta") is not None:
        rows.append(["θ (negative binomial size)", r.get("theta")])
        rows.append(["SE of θ", r.get("theta_se")])
    b = r.get("binary_summary") or {}
    if b:
        rows += [["R² McFadden", b.get("mcfadden")], ["R² Cox & Snell", b.get("cox_snell")],
                 ["R² Nagelkerke", b.get("nagelkerke")], ["R² Tjur", b.get("tjur")]]
        if b.get("auc") is not None:
            rows.append(["AUC (c statistic)", b.get("auc")])
    elif r.get("null_deviance"):
        rows.append(["Deviance explained", 1 - r["deviance"] / r["null_deviance"]])
    foot = None
    if r.get("intercept") is False:
        foot = "Without an intercept, the null deviance compares against a linear predictor of 0."
    return table("Model Fit", [{"name": "Statistic", "type": "str"}, {"name": "Value", **_G}], rows, footnote=foot)


def _coefficient_block(r: dict, level: str) -> dict:
    c = r["coefficients"]
    terms = _lst(c, "term")
    ratio = _ratio_name(r)
    estimated = bool(r.get("estimated"))
    low, high = _lst(c, "low"), _lst(c, "high")
    low = low or [None] * len(terms)
    high = high or [None] * len(terms)
    head = [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G},
            {"name": "t" if estimated else "z", **_F}, {"name": "p", "type": "str"},
            {"name": f"{level} CI", "type": "str"}]
    if ratio:
        head += [{"name": ratio, **_G}, {"name": f"{level} CI ({ratio})", "type": "str"}]
    rows = []
    for i, term in enumerate(terms):
        row = [term, _lst(c, "b")[i], _lst(c, "se")[i], _lst(c, "stat")[i], format_p_value(_lst(c, "p")[i]),
               ci(low[i], high[i], ".4f")]
        if ratio:
            row += [_exp(_lst(c, "b")[i]), ci(_exp(low[i]), _exp(high[i]), ".4f")]
        rows.append(row)
    interval = "profile-likelihood" if c.get("ci_used") == "profile" else "Wald"
    notes = [f"{coding_note(r)}",
             f"B is on the {r.get('link')} scale; {interval} intervals."]
    if r.get("robust") != "none":
        notes.append(f"{r.get('robust')} robust SEs; likelihood-ratio tests above are not robust.")
    if c.get("ci_used") == "profile" and (None in low or None in high):
        notes.append("A limit shown as — is one the data do not bound.")
    aliased = _lst(c, "aliased")
    if aliased:
        notes.append(f"Not estimable (aliased): {', '.join(map(str, aliased))}.")
    return table("Coefficients", head, rows, footnote=" ".join(notes))


def _mean_label(r: dict) -> str:
    return "Probability" if r.get("family") == "binomial" else "Mean"


def _emm_blocks(r: dict, level: str) -> list[dict]:
    blocks: list[dict] = []
    response = str(r.get("response"))
    label = _mean_label(r)
    for e in r.get("emmeans") or []:
        factors = [str(x) for x in _lst(e, "main") + _lst(e, "by")]
        levels = e.get("levels") or {}
        cols = [_lst(levels, f) for f in factors]
        means, ses, lows, highs = (_lst(e, k) for k in ("emmean", "se", "low", "high"))
        rows = [[col[i] for col in cols] + [means[i], ses[i], ci(lows[i], highs[i], ".4f")]
                for i in range(len(means))]
        notes = []
        if _lst(r, "covariates"):
            notes.append(f"Covariates at their means: {', '.join(map(str, _lst(r, 'covariates')))}.")
        if _lst(r, "exposure"):
            notes.append(f"At the mean of {_lst(r, 'exposure')[0]}.")
        notes.append("Back-transformed from the link scale; the intervals are computed there, so they can be asymmetric.")
        blocks.append(table(
            f"Estimated Marginal Means: {e.get('spec')}",
            [{"name": f, "type": "str"} for f in factors]
            + [{"name": label, **_G}, {"name": "SE", **_G}, {"name": f"{level} CI", "type": "str"}],
            rows, footnote=" ".join(notes)))
        if means and len(factors) <= 2:
            fig = go.Figure()
            groups = cols[1] if len(cols) == 2 else [None] * len(means)
            for g in dict.fromkeys(groups):
                idx = [i for i, v in enumerate(groups) if v == g]
                fig.add_trace(go.Scatter(
                    x=[cols[0][i] for i in idx], y=[means[i] for i in idx], mode="lines+markers",
                    name=str(g) if g is not None else label,
                    error_y=dict(type="data", symmetric=False, array=[highs[i] - means[i] for i in idx],
                                 arrayminus=[means[i] - lows[i] for i in idx])))
            fig.update_layout(template="plotly_dark", height=380, xaxis_title=factors[0], xaxis_type="category",
                              yaxis_title=f"Estimated {label.lower()} of {response}",
                              legend_title_text=factors[1] if len(factors) == 2 else None,
                              showlegend=len(factors) == 2)
            blocks.append(figure(f"Means: {e.get('spec')}", fig))
        simple = e.get("simple")
        if simple:
            estimated = bool(r.get("estimated"))
            by_values = _lst(simple, "by")
            head = [{"name": " × ".join(map(str, _lst(e, "by"))), "type": "str"}, {"name": "df", "type": "int"}]
            head += [{"name": "df₂", "type": "int"}, {"name": "F", **_F}] if estimated else [{"name": "Wald χ²", **_F}]
            head.append({"name": "p", "type": "str"})
            rows = []
            for i, by_value in enumerate(by_values):
                df1 = _lst(simple, "df1")[i]
                f = _lst(simple, "f")[i]
                middle = [_lst(simple, "df2")[i], f] if estimated else [f * df1]
                rows.append([by_value, df1, *middle, format_p_value(_lst(simple, "p")[i])])
            blocks.append(table(
                f"Simple Effects of {' × '.join(map(str, _lst(e, 'main')))} within {' × '.join(map(str, _lst(e, 'by')))}",
                head, rows))
        pairs = e.get("pairs")
        if pairs:
            contrasts = _lst(pairs, "contrast")
            by = _lst(pairs, "by")
            kind = PAIR_KIND.get(str(pairs.get("kind")))
            effect = kind or ("Difference" if r.get("link") == "identity" else f"Difference ({r.get('link')} scale)")
            rows = [([by[i]] if by else [])
                    + [contrasts[i], _lst(pairs, "estimate")[i], _lst(pairs, "se")[i], _lst(pairs, "stat")[i],
                       format_p_value(_lst(pairs, "p")[i]), ci(_lst(pairs, "low")[i], _lst(pairs, "high")[i], ".4f")]
                    for i in range(len(contrasts))]
            blocks.append(table(
                f"Pairwise Comparisons: {e.get('spec')}",
                ([{"name": "Within", "type": "str"}] if by else [])
                + [{"name": "Comparison", "type": "str"}, {"name": effect, **_G}, {"name": "SE", **_G},
                   {"name": "t" if r.get("estimated") else "z", **_F}, {"name": "p (adj.)", "type": "str"},
                   {"name": f"{level} CI", "type": "str"}],
                rows, footnote=str(pairs.get("note") or "") or None))
    return blocks


def _binary_blocks(r: dict) -> list[dict]:
    b = r.get("binary_summary") or {}
    out: list[dict] = []
    c = b.get("classification") or {}
    if c:
        tp, fn, fp, tn = (c.get(k) or 0 for k in ("tp", "fn", "fp", "tn"))
        event, reference = str(r.get("event")), str(r.get("reference"))
        share = lambda a, n: a / n if n else None
        out.append(table(
            f"Classification at a Predicted Probability of {num(c.get('cutoff'), '.2f')}",
            [{"name": "Observed", "type": "str"}, {"name": f"Predicted {reference}", "type": "int"},
             {"name": f"Predicted {event}", "type": "int"}, {"name": "% correct", "type": "float", "format": ".1%"}],
            [[reference, tn, fp, share(tn, tn + fp)], [event, fn, tp, share(tp, tp + fn)],
             ["Overall", None, None, share(tp + tn, tp + tn + fp + fn)]],
            footnote=(f"Sensitivity = {num(share(tp, tp + fn), '.3f')}, specificity = {num(share(tn, tn + fp), '.3f')}. "
                      "Measured on the data the model was fitted to, so these are optimistic.")))
    h = b.get("hosmer_lemeshow")
    if h:
        out.append(info(
            f"Hosmer–Lemeshow on deciles of risk: χ²({h.get('df')}) = {num(h.get('stat'), '.3f')}, "
            f"{format_p_value(h.get('p'))}. It has little power in small samples and flags trivial "
            "departures in large ones, so read it with a calibration plot."))
    roc = b.get("roc")
    if roc:
        fig = go.Figure(go.Scatter(x=_lst(roc, "fpr"), y=_lst(roc, "tpr"), mode="lines", name="Model",
                                   line=dict(color="#8a7bff", width=3)))
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", showlegend=False,
                                 line=dict(color="#ff6b6b", dash="dash")))
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="1 − specificity", yaxis_title="Sensitivity",
                          title=f"ROC curve (AUC = {num(b.get('auc'), '.3f')})")
        out.append(figure("ROC curve", fig))
    return out


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    response, formula = str(r.get("response")), str(r.get("formula"))
    family, link = str(r.get("family")), str(r.get("link"))
    blocks: list[dict[str, Any]] = []
    excluded = r.get("n_excluded") or 0
    parts = [f"**{response} ~ {formula}**{'' if r.get('intercept') is not False else ' (no intercept)'}. "
             f"{FAMILIES[family].split(' (')[0]} family, {link} link."]
    if _lst(r, "trials"):
        parts.append(f"Modelling the probability of an event per trial: {response} events out of "
                     f"{_lst(r, 'trials')[0]} trials, the trials as binomial weights.")
    elif r.get("event") is not None:
        parts.append(f"Modelling the probability that {response} = {r.get('event')} (against {r.get('reference')}).")
    if _lst(r, "exposure"):
        parts.append(f"Offset: log({_lst(r, 'exposure')[0]}).")
    if r.get("mi"):
        return mi_result("r_generalized_linear_model", f"Generalized Linear Model — {response}", " ".join(parts), r,
                         _ratio_name(r))
    parts.append(f"N used = {r.get('n')} of {r.get('n_total')}; excluded = {excluded} (listwise, missing in a selected "
                 f"variable{' or zero weight' if _lst(r, 'weight') else ''}).")
    blocks.append(info(" ".join(parts)))
    blocks.extend(listwise_blocks(r))

    if r.get("nesting_warning"):
        blocks.append(warning(str(r["nesting_warning"])))
    if not r.get("converged"):
        blocks.append(warning("**The fit did not converge.** Do not use these estimates. Try a different link, "
                              "simpler terms, or check for a predictor that separates the outcome."))
    if r.get("separated"):
        blocks.append(warning(
            "**Separation:** some predicted probabilities are effectively 0 or 1, so a predictor (or combination) "
            "predicts the outcome almost perfectly. Those estimates and their Wald tests and intervals are "
            "unreliable and can be very large. Prefer the likelihood-ratio tests and profile intervals, combine "
            "sparse categories, or use penalized (Firth) logistic regression."))
    if family in ("poisson",) and (r.get("dispersion") or 0) > 1.5:
        blocks.append(warning(
            f"**Overdispersion:** Pearson χ² / df = {num(r.get('dispersion'), '.2f')} where a Poisson model expects "
            "about 1, so its standard errors and p-values are too small. Consider negative binomial, quasi-Poisson "
            "or robust SEs."))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))
    notes = [str(n) for n in _lst(r, "notes") if "fitted probabilities" not in str(n)]
    if notes:
        blocks.append(info("R reported: " + "; ".join(notes)))

    blocks.append(_tests_block(r))
    blocks.append(_fit_block(r))
    if r.get("blocks"):
        estimated = bool(r.get("estimated"))
        blocks.append(table(
            "Hierarchical Blocks",
            [{"name": "Block", "type": "int"}, {"name": "Terms added", "type": "str"}, {"name": "Deviance", **_G},
             {"name": "F change" if estimated else "LR χ² change", **_F}, {"name": "df", "type": "int"},
             {"name": "p", "type": "str"}, {"name": "AIC", **_G}, {"name": "BIC", **_G}],
            [[b.get("block"), b.get("added"), b.get("deviance"), b.get("stat"), b.get("df"),
              format_p_value(b.get("p")), b.get("aic"), b.get("bic")] for b in r["blocks"]],
            footnote="Each block adds to the previous ones; all use the same cases. The tables here describe the final block."))
    blocks.append(_coefficient_block(r, level))
    blocks.extend(_emm_blocks(r, level))
    blocks.extend(planned_blocks(r, level, _ratio_name(r)))
    blocks.extend(_binary_blocks(r))

    vif = r.get("vif")
    if vif:
        terms = _lst(vif, "term")
        blocks.append(table(
            "Collinearity",
            [{"name": "Term", "type": "str"}, {"name": "GVIF", **_F}, {"name": "df", "type": "int"},
             {"name": "GVIF^(1/(2·df))", **_F}],
            [[terms[i], _lst(vif, "gvif")[i], _lst(vif, "df")[i], _lst(vif, "adjusted")[i]] for i in range(len(terms))]))
    inf = r.get("influence") or {}
    blocks.append(info(
        f"Influence: largest Cook's D = {num(inf.get('max_cooks'), '.3f')} ({inf.get('n_cooks')} above 4/n); "
        f"largest leverage = {num(inf.get('max_leverage'), '.3f')}; "
        f"{inf.get('n_std3')} case(s) with |standardized deviance residual| > 3."))

    p = r.get("plot") or {}
    if _lst(p, "fitted"):
        fig = go.Figure(go.Scattergl(x=_lst(p, "fitted"), y=_lst(p, "residuals"), mode="markers",
                                     marker=dict(color="#8a7bff", size=6)))
        fig.add_hline(y=0, line_dash="dash", line_color="#ff6b6b")
        suffix = " (evenly spaced sample of 5,000)" if p.get("thinned") else ""
        fig.update_layout(template="plotly_dark", height=340, xaxis_title="Linear predictor",
                          yaxis_title="Deviance residual", title="Residuals vs linear predictor" + suffix)
        blocks.append(figure("Residuals vs linear predictor", fig))

    steps = [
        step(1, "Model", r"g(\mu_i) = x_i^\top \beta" + (r" + \log(e_i)" if _lst(r, "exposure") else ""),
             subresult=f"{response} ~ {formula}; {family} family, {link} link"),
        step(2, "Fit by maximum likelihood (iteratively reweighted least squares)",
             r"\beta^{(k+1)} = (X^\top W^{(k)} X)^{-1} X^\top W^{(k)} z^{(k)}",
             subresult="Converged" if r.get("converged") else "Did not converge"),
        step(3, "Deviance", r"D = 2\,[\ell(\text{saturated}) - \ell(\hat\beta)]",
             subresult=f"{num(r.get('deviance'), '.4f')} on {r.get('df_residual')} df"),
        step(4, "Tests of model effects", r"\chi^2 = D_{\text{without term}} - D_{\text{with term}}",
             subresult=SS_LABELS[str(r.get("ss_type"))]),
    ]
    out = result("r_generalized_linear_model", f"Generalized Linear Model — {response}", blocks, steps=steps)
    save = r.get("save") or {}
    columns = [{"prefix": prefix, "label": f"{label} of {response}", "values": _lst(save, key)}
               for key, (prefix, label) in SAVED.items() if key in save]
    if columns:
        out["save_columns"] = columns
    return out


SPECS = [{
    "action": "generalized_linear_model",
    "name": "Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)",
    "group": "Association & Regression",
    "category": "GLM",
    "sub": "GLM",
    "roles": [
        {"name": "dv", "label": "Response (Y)", "kind": "variable", "required": True},
        {"name": "factors", "label": "Factors (categorical)", "kind": "variables", "min": 0},
        {"name": "covariates", "label": "Covariates (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "weight", "label": "Weights (optional)", "kind": "variable", "numeric": True},
        {"name": "exposure", "label": "Exposure, for rates (optional; enters as log)", "kind": "variable", "numeric": True},
        {"name": "trials", "label": "Number of trials (binomial: Y counts events; optional)", "kind": "variable",
         "numeric": True, "auto": False},
    ],
    "multi": ["factors", "covariates"],
    "options": [
        {"name": "family", "label": "Outcome type (family)", "kind": "select", "default": "binomial",
         "options": [{"value": k, "label": v} for k, v in FAMILIES.items()]},
        {"name": "link", "label": "Link", "kind": "select", "default": "auto",
         "options": [{"value": "auto", "label": "Automatic (logit for binomial, log otherwise)"},
                     {"value": "logit", "label": "Logit"}, {"value": "probit", "label": "Probit"},
                     {"value": "cloglog", "label": "Complementary log-log"}, {"value": "log", "label": "Log"},
                     {"value": "identity", "label": "Identity"}, {"value": "sqrt", "label": "Square root"},
                     {"value": "inverse", "label": "Inverse"}, {"value": "1/mu^2", "label": "1/μ²"}]},
        {"name": "event", "label": "Event category (binomial; blank: the last in sort order)", "kind": "text",
         "placeholder": "Yes"},
        {"name": "terms", "label": "Model terms", "kind": "terms", "from": ["factors", "covariates"],
         "placeholder": "Blank: all factor interactions + covariates. E.g. A*B + x"},
        {"name": "ss_type", "label": "Tests of effects", "kind": "select", "default": "3",
         "options": [{"value": "3", "label": "Type III (SPSS default)"}, {"value": "2", "label": "Type II (R car default)"},
                     {"value": "1", "label": "Type I (sequential; order matters)"}]},
        {"name": "test", "label": "Test statistic (known dispersion)", "kind": "select", "default": "LR",
         "options": [{"value": "LR", "label": "Likelihood ratio"}, {"value": "Wald", "label": "Wald (SPSS default)"}]},
        {"name": "ci_method", "label": "Coefficient intervals", "kind": "select", "default": "wald",
         "options": [{"value": "wald", "label": "Wald (estimate ± z·SE; SPSS, Stata)"},
                     {"value": "profile", "label": "Profile likelihood (better for small samples)"}]},
        {"name": "contrast", "label": "Factor coding in the coefficients table", "kind": "select",
         "default": "treatment", "options": [{"value": k, "label": v} for k, v in CONTRASTS.items()]},
        *CODING_OPTIONS,
        {"name": "intercept", "label": "Include an intercept", "kind": "checkbox", "default": True},
        {"name": "emm", "label": "Estimated marginal means", "kind": "text",
         "placeholder": "A, A:B (cells), A | B (A within each B)"},
        {"name": "adjust", "label": "Post-hoc adjustment", "kind": "select", "default": "tukey",
         "options": [{"value": k, "label": v} for k, v in ADJUST.items()]},
        {"name": "blocks", "label": "Hierarchical blocks, one per line (instead of model terms)",
         "kind": "text", "multiline": True, "rows": 3, "placeholder": "age + sex\nA*B"},
        {"name": "robust", "label": "Coefficient SEs", "kind": "select", "default": "none",
         "options": [{"value": "none", "label": "Model-based"}, {"value": "HC3", "label": "HC3 robust"},
                     {"value": "HC0", "label": "HC0 robust (sandwich; SPSS, Stata)"}, {"value": "HC1", "label": "HC1 robust"}]},
        {"name": "cutoff", "label": "Classification cutoff (binomial)", "kind": "number", "default": 0.5,
         "min": 0.001, "max": 0.999, "step": 0.05},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
        *MISSING_OPTIONS,
        {"name": "save_fitted", "label": "Save predicted values", "kind": "checkbox", "default": False},
        {"name": "save_linear", "label": "Save linear predictor", "kind": "checkbox", "default": False},
        {"name": "save_deviance", "label": "Save deviance residuals", "kind": "checkbox", "default": False},
        {"name": "save_pearson", "label": "Save Pearson residuals", "kind": "checkbox", "default": False},
        {"name": "save_standardized", "label": "Save standardized residuals", "kind": "checkbox", "default": False},
        {"name": "save_leverage", "label": "Save leverage", "kind": "checkbox", "default": False},
        {"name": "save_cooks", "label": "Save Cook's distance", "kind": "checkbox", "default": False},
    ],
    "builder": assemble,
}]

# Compatibility mode: another package's defaults (model_compat.py).
SPECS[0]["options"].insert(0, model_compat.OPTION)
SPECS[0]["prepare"] = model_compat.prepare("glm", SPECS[0]["options"])
