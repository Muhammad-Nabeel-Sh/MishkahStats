"""Mixed Models: the model builder's dialog for clustered and repeated data.

Linear mixed models on the shared model specification. See
``engine/r_scripts/mixed_model.R``; registered through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from linear_model_methods import ADJUST, CODING_OPTIONS, CONTRASTS, _lst, coding_note, planned_blocks
from model_missing import MISSING_OPTIONS, listwise_blocks, mi_result
import model_compat
from results import ci, figure, format_p_value, info, num, result, step, table, warning

DDF = {"satterthwaite": "Satterthwaite", "kenward-roger": "Kenward–Roger", "asymptotic": "Asymptotic (z, χ²)"}
SS_LABELS = {"1": "Type I (sequential)", "2": "Type II (marginal to higher-order terms)",
             "3": "Type III (each term last; sum-to-zero coding)"}
SAVED = {
    "fitted": ("PRE", "Conditional fitted values (with random effects)"),
    "marginal": ("PRM", "Marginal fitted values (fixed effects only)"),
    "residuals": ("RES", "Conditional residuals"),
    "marginal_residuals": ("REM", "Marginal residuals"),
    "standardized": ("ZRE", "Standardized conditional residuals"),
}
_F = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}
_DF = {"type": "float", "format": ".2f"}


def _pad(values: list, n: int) -> list:
    """A single all-missing value arrives as null, not as [null]."""
    return values or [None] * n


def _tests_block(r: dict) -> dict:
    t = r["tests"]
    terms = _lst(t, "term")
    asymptotic = r.get("ddf") == "asymptotic"
    if asymptotic:
        head = [{"name": "Source", "type": "str"}, {"name": "Wald χ²", **_F}, {"name": "df", "type": "int"},
                {"name": "p", "type": "str"}]
        rows = [[terms[i], _lst(t, "stat")[i], _lst(t, "num_df")[i], format_p_value(_lst(t, "p")[i])]
                for i in range(len(terms))]
        how = "Asymptotic Wald tests ignore uncertainty in the variance components, so they run liberal in small samples."
    else:
        head = [{"name": "Source", "type": "str"}, {"name": "F", **_F}, {"name": "df₁", "type": "int"},
                {"name": "df₂", **_DF}, {"name": "p", "type": "str"}]
        rows = [[terms[i], _lst(t, "stat")[i], _lst(t, "num_df")[i], _lst(t, "den_df")[i],
                 format_p_value(_lst(t, "p")[i])] for i in range(len(terms))]
        how = f"{DDF[str(r.get('ddf'))]} denominator df."
    return table("Tests of Fixed Effects", head, rows, footnote=f"{SS_LABELS[str(r.get('ss_type'))]}. {how}")


def _coefficient_block(r: dict, level: str) -> dict:
    c = r["coefficients"]
    terms = _lst(c, "term")
    asymptotic = r.get("ddf") == "asymptotic"
    dfs = _pad(_lst(c, "df"), len(terms))
    head = [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G}]
    if not asymptotic:
        head.append({"name": "df", **_DF})
    head += [{"name": "z" if asymptotic else "t", **_F}, {"name": "p", "type": "str"}, {"name": f"{level} CI", "type": "str"}]
    rows = []
    for i, term in enumerate(terms):
        row = [term, _lst(c, "b")[i], _lst(c, "se")[i]]
        if not asymptotic:
            row.append(dfs[i])
        row += [_lst(c, "stat")[i], format_p_value(_lst(c, "p")[i]), ci(_lst(c, "low")[i], _lst(c, "high")[i], ".4f")]
        rows.append(row)
    return table("Fixed Effects", head, rows,
                 footnote=f"{coding_note(r)}")


def _variance_blocks(r: dict, level: str) -> list[dict]:
    v = r["variance"]
    groups = _lst(v, "group")
    lows, highs = _lst(v, "sd_low"), _lst(v, "sd_high")
    has_ci = bool(lows)
    head = [{"name": "Group", "type": "str"}, {"name": "Term", "type": "str"}, {"name": "Variance", **_G}, {"name": "SD", **_G}]
    if has_ci:
        head.append({"name": f"{level} CI (SD)", "type": "str"})
    rows = []
    for i, group in enumerate(groups):
        row = [group, _lst(v, "term")[i], _lst(v, "variance")[i], _lst(v, "sd")[i]]
        if has_ci:
            row.append(ci(lows[i], highs[i], ".4f"))
        rows.append(row)
    foot = "Intervals are profile likelihood; they respect the lower bound of 0." if has_ci else None
    blocks = [table("Random Effects", head, rows, footnote=foot)]
    if v.get("ci_note"):
        blocks.append(info(str(v["ci_note"])))
    corr = v.get("correlations")
    if corr:
        names = _lst(corr, "group")
        blocks.append(table(
            "Correlations of Random Effects",
            [{"name": "Group", "type": "str"}, {"name": "Between", "type": "str"}, {"name": "r", **_F}],
            [[names[i], f"{_lst(corr, 'term1')[i]} and {_lst(corr, 'term2')[i]}", _lst(corr, "r")[i]] for i in range(len(names))]))
    return blocks


def _emm_blocks(r: dict, level: str) -> list[dict]:
    blocks: list[dict] = []
    response = str(r.get("response"))
    asymptotic = r.get("ddf") == "asymptotic"
    for e in r.get("emmeans") or []:
        factors = [str(x) for x in _lst(e, "main") + _lst(e, "by")]
        levels = e.get("levels") or {}
        cols = [_lst(levels, f) for f in factors]
        means, ses, lows, highs = (_lst(e, k) for k in ("emmean", "se", "low", "high"))
        dfs = _pad(_lst(e, "df"), len(means))
        head = [{"name": f, "type": "str"} for f in factors] + [{"name": "Mean", **_G}, {"name": "SE", **_G}]
        if not asymptotic:
            head.append({"name": "df", **_DF})
        head.append({"name": f"{level} CI", "type": "str"})
        rows = [[col[i] for col in cols] + [means[i], ses[i]] + ([] if asymptotic else [dfs[i]]) + [ci(lows[i], highs[i], ".4f")]
                for i in range(len(means))]
        foot = None
        if _lst(r, "covariates"):
            foot = f"Covariates at their means: {', '.join(map(str, _lst(r, 'covariates')))}."
        blocks.append(table(f"Estimated Marginal Means: {e.get('spec')}", head, rows, footnote=foot))
        if means and len(factors) <= 2:
            fig = go.Figure()
            groups = cols[1] if len(cols) == 2 else [None] * len(means)
            for g in dict.fromkeys(groups):
                idx = [i for i, v in enumerate(groups) if v == g]
                fig.add_trace(go.Scatter(
                    x=[cols[0][i] for i in idx], y=[means[i] for i in idx], mode="lines+markers",
                    name=str(g) if g is not None else "Mean",
                    error_y=dict(type="data", symmetric=False, array=[highs[i] - means[i] for i in idx],
                                 arrayminus=[means[i] - lows[i] for i in idx])))
            fig.update_layout(template="plotly_dark", height=380, xaxis_title=factors[0], xaxis_type="category",
                              yaxis_title=f"Estimated mean of {response}",
                              legend_title_text=factors[1] if len(factors) == 2 else None,
                              showlegend=len(factors) == 2)
            blocks.append(figure(f"Means: {e.get('spec')}", fig))
        simple = e.get("simple")
        if simple:
            by_values = _lst(simple, "by")
            df2s = _pad(_lst(simple, "df2"), len(by_values))
            head = [{"name": " × ".join(map(str, _lst(e, "by"))), "type": "str"}, {"name": "df₁", "type": "int"}]
            head += [{"name": "Wald χ²", **_F}] if asymptotic else [{"name": "df₂", **_DF}, {"name": "F", **_F}]
            head.append({"name": "p", "type": "str"})
            rows = []
            for i, value in enumerate(by_values):
                df1, f = _lst(simple, "df1")[i], _lst(simple, "f")[i]
                middle = [f * df1] if asymptotic else [df2s[i], f]
                rows.append([value, df1, *middle, format_p_value(_lst(simple, "p")[i])])
            blocks.append(table(
                f"Simple Effects of {' × '.join(map(str, _lst(e, 'main')))} within {' × '.join(map(str, _lst(e, 'by')))}",
                head, rows))
        pairs = e.get("pairs")
        if pairs:
            contrasts = _lst(pairs, "contrast")
            by = _lst(pairs, "by")
            pair_dfs = _pad(_lst(pairs, "df"), len(contrasts))
            head = ([{"name": "Within", "type": "str"}] if by else []) + [
                {"name": "Comparison", "type": "str"}, {"name": "Difference", **_G}, {"name": "SE", **_G}]
            if not asymptotic:
                head.append({"name": "df", **_DF})
            head += [{"name": "z" if asymptotic else "t", **_F}, {"name": "p (adj.)", "type": "str"},
                     {"name": f"{level} CI", "type": "str"}]
            rows = [([by[i]] if by else [])
                    + [contrasts[i], _lst(pairs, "estimate")[i], _lst(pairs, "se")[i]]
                    + ([] if asymptotic else [pair_dfs[i]])
                    + [_lst(pairs, "stat")[i], format_p_value(_lst(pairs, "p")[i]),
                       ci(_lst(pairs, "low")[i], _lst(pairs, "high")[i], ".4f")]
                    for i in range(len(contrasts))]
            blocks.append(table(f"Pairwise Comparisons: {e.get('spec')}", head, rows,
                                footnote=str(pairs.get("note") or "") or None))
    return blocks


COVARIANCE = {
    "none": "None: independent residuals, correlation from random effects",
    "us": "Unstructured (every variance and covariance free)",
    "toep": "Toeplitz (one correlation per distance)",
    "toeph": "Heterogeneous Toeplitz",
    "ar1": "AR(1) (correlation decays with distance)",
    "ar1h": "Heterogeneous AR(1)",
    "ad": "Antedependence",
    "adh": "Heterogeneous antedependence",
    "cs": "Compound symmetry (all pairs equally correlated)",
    "csh": "Heterogeneous compound symmetry",
}


def _assemble_marginal(r: dict[str, Any], level: str) -> dict:
    """A residual covariance structure (mmrm): no random effects, a covariance matrix instead."""
    response = str(r.get("response"))
    fixed = str(r.get("fixed_formula"))
    method = "REML" if r.get("reml") else "ML"
    cov_name = COVARIANCE[str(r.get("covariance"))].split(" (")[0]
    g = r.get("group_counts") or {}
    blocks: list[dict[str, Any]] = [info(
        f"**{response} ~ {fixed}**, {cov_name.lower()} residual covariance over {r.get('repeated')} within "
        f"{_lst(r, 'groups')[0]}. {method} estimation. N used = {r.get('n')} of {r.get('n_total')} in "
        f"{_lst(g, 'n')[0]} subjects; excluded = {r.get('n_excluded') or 0} (missing in a selected variable). "
        "Subjects with missed visits keep their other observations, which is valid when data are missing at random.")]
    blocks.extend(listwise_blocks(r))
    notes = [str(n) for n in _lst(r, "notes")]
    if notes:
        blocks.append(warning("R reported: " + "; ".join(notes)))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))
    blocks.append(_tests_block(r))
    blocks.append(_coefficient_block(r, level))

    cm = r.get("covariance_matrix") or {}
    visits = [str(v) for v in _lst(cm, "visits")]
    values, corr = _lst(cm, "values"), _lst(cm, "correlation")
    k = len(visits)
    if k and len(values) == k * k:
        blocks.append(table(
            f"Residual Covariance ({cov_name})",
            [{"name": r.get("repeated") or "Visit", "type": "str"}] + [{"name": v, **_G} for v in visits],
            [[visits[i]] + values[i * k:(i + 1) * k] for i in range(k)],
            footnote="Variances on the diagonal, covariances off it."))
        blocks.append(table(
            "Residual Correlations",
            [{"name": r.get("repeated") or "Visit", "type": "str"}] + [{"name": v, **_F} for v in visits],
            [[visits[i]] + corr[i * k:(i + 1) * k] for i in range(k)]))

    rows: list[list[Any]] = [["Observations (n)", r.get("n")], ["Subjects", _lst(g, "n")[0]],
                             ["Observations per subject: minimum", _lst(g, "min")[0]],
                             ["Observations per subject: maximum", _lst(g, "max")[0]],
                             ["Covariance parameters", len(_lst(r, "theta"))],
                             [f"{method} log-likelihood", r.get("log_lik")], [f"{method} deviance", r.get("deviance")],
                             ["AIC", r.get("aic")], ["BIC", r.get("bic")]]
    foot = "Compare covariance structures by AIC or BIC with the same fixed effects."
    if r.get("reml"):
        foot += " To compare models with different fixed effects, refit them with ML."
    blocks.append(table("Model Fit", [{"name": "Statistic", "type": "str"}, {"name": "Value", **_G}], rows, footnote=foot))
    blocks.extend(_emm_blocks(r, level))
    blocks.extend(planned_blocks(r, level))

    steps = [
        step(1, "Marginal model", r"y_i = X_i\beta + \varepsilon_i, \quad \varepsilon_i \sim N(0, \Sigma_i(\theta))",
             subresult=f"{response} ~ {fixed}; Σ: {cov_name}"),
        step(2, f"Estimate the covariance by {method}", r"\hat\theta = \arg\max_\theta \; \ell_{" + method + r"}(\theta)"),
        step(3, "Fixed effects by generalized least squares",
             r"\hat\beta = \Big(\sum_i X_i^\top \Sigma_i^{-1} X_i\Big)^{-1} \sum_i X_i^\top \Sigma_i^{-1} y_i"),
        step(4, "Tests of fixed effects",
             r"F = \frac{\hat\beta^\top L^\top (L \widehat{\operatorname{Var}}(\hat\beta) L^\top)^{-1} L \hat\beta}{\operatorname{rank}(L)}",
             subresult=f"{DDF[str(r.get('ddf'))]}; {SS_LABELS[str(r.get('ss_type'))]}"),
    ]
    out = result("r_mixed_model", f"Mixed Model (MMRM) — {response}", blocks, steps=steps)
    save = r.get("save") or {}
    columns = [{"prefix": prefix, "label": f"{label} of {response}", "values": _lst(save, key)}
               for key, (prefix, label) in SAVED.items() if key in save]
    if columns:
        out["save_columns"] = columns
    return out


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    if r.get("covariance"):
        return _assemble_marginal(r, f"{100 * (1 - alpha):g}%")
    level = f"{100 * (1 - alpha):g}%"
    if r.get("mi"):
        out = mi_result(
            "r_mixed_model", f"Linear Mixed Model — {r.get('response')}",
            f"**{r.get('response')} ~ {r.get('formula')} + {r.get('random')}**. {'REML' if r.get('reml') else 'ML'} "
            f"estimation. Two-level imputation within {r['mi'].get('multilevel')} (a random intercept in each "
            "imputation model, so the imputed values keep the variation between groups).", r)
        v = r["mi"].get("variance") or {}
        groups = _lst(v, "group")
        if groups:
            out["blocks"].append(table(
                "Variance Components (averaged over imputations)",
                [{"name": "Group", "type": "str"}, {"name": "Term", "type": "str"}, {"name": "Variance", **_G},
                 {"name": "SD", **_G}],
                [[groups[i], _lst(v, "term")[i], _lst(v, "variance")[i], _lst(v, "sd")[i]] for i in range(len(groups))],
                footnote="The mean of each variance over the imputed data sets; Rubin's rules do not give them SEs."))
        return out
    response = str(r.get("response"))
    fixed, random_part = str(r.get("fixed_formula")), str(r.get("random_formula"))
    method = "REML" if r.get("reml") else "ML"
    blocks: list[dict[str, Any]] = []
    blocks.append(info(
        f"**{response} ~ {fixed} + {random_part}**{'' if r.get('intercept') is not False else ' (no intercept)'}. "
        f"{method} estimation. N used = {r.get('n')} of {r.get('n_total')}; excluded = {r.get('n_excluded') or 0} "
        f"(missing in a selected variable{' or zero weight' if _lst(r, 'weight') else ''}). Unlike repeated-measures "
        "ANOVA, a case with a missing value loses only that observation, not the whole subject."))
    blocks.extend(listwise_blocks(r))

    if r.get("singular"):
        blocks.append(warning(
            "**Singular fit:** a variance is estimated at 0 or a correlation at ±1, so the data do not support "
            "this many random effects. Tests can be unreliable. Consider simpler random terms, guided by the "
            "study design rather than by this result alone."))
    notes = [str(n) for n in _lst(r, "notes")]
    if notes:
        blocks.append(warning("R reported: " + "; ".join(notes)))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))
    if _lst(r, "weight"):
        blocks.append(info(f"Weights from {_lst(r, 'weight')[0]}: inversely proportional to each case's residual variance."))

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
            footnote=(f"{'REML' if r.get('reml') else 'ML'} likelihood ratios. The null value of a variance is on the "
                      "boundary, so these p-values are conservative (about twice too large for a single variance). "
                      "Random terms reflect the design, so a large p is not by itself a reason to remove one.")))

    g = r.get("group_counts") or {}
    r2 = r.get("r2") or {}
    rows: list[list[Any]] = [["Observations (n)", r.get("n")]]
    names = _lst(g, "name")
    for i, name in enumerate(names):
        rows.append([f"Groups: {name}", _lst(g, "n")[i]])
        rows.append([f"Observations per {name}: minimum", _lst(g, "min")[i]])
        rows.append([f"Observations per {name}: mean", _lst(g, "mean")[i]])
        rows.append([f"Observations per {name}: maximum", _lst(g, "max")[i]])
    rows += [["R² marginal (fixed effects)", r2.get("marginal")], ["R² conditional (fixed + random)", r2.get("conditional")]]
    icc = r.get("icc")
    if icc:
        for i, group in enumerate(_lst(icc, "group")):
            rows.append([f"ICC: {group}", _lst(icc, "icc")[i]])
    rows += [["Residual SD", r.get("sigma")], [f"{method} log-likelihood", r.get("log_lik")],
             [f"{method} deviance", r.get("deviance")], ["AIC", r.get("aic")], ["BIC", r.get("bic")]]
    foot = "R² follows Nakagawa & Schielzeth (2013) and Johnson (2014)."
    if r.get("reml"):
        foot += " To compare models with different fixed effects by AIC or BIC, refit them with ML."
    blocks.append(table("Model Fit", [{"name": "Statistic", "type": "str"}, {"name": "Value", **_G}], rows, footnote=foot))
    blocks.extend(_emm_blocks(r, level))
    blocks.extend(planned_blocks(r, level))

    blups = r.get("blups")
    if blups:
        values = _lst(blups, "value")
        blocks.append(table(
            "Random Effect Estimates (BLUPs)",
            [{"name": "Group", "type": "str"}, {"name": "Level", "type": "str"}, {"name": "Term", "type": "str"}, {"name": "Estimate", **_G}],
            [[_lst(blups, "group")[i], _lst(blups, "level")[i], _lst(blups, "term")[i], values[i]] for i in range(len(values))],
            footnote="Each is a group's deviation from the fixed effects, shrunk toward 0."))

    p = r.get("plot") or {}
    if _lst(p, "fitted"):
        suffix = " (evenly spaced sample of 5,000)" if p.get("thinned") else ""
        fig = go.Figure(go.Scattergl(x=_lst(p, "fitted"), y=_lst(p, "residuals"), mode="markers",
                                     marker=dict(color="#8a7bff", size=6)))
        fig.add_hline(y=0, line_dash="dash", line_color="#ff6b6b")
        fig.update_layout(template="plotly_dark", height=340, xaxis_title="Conditional fitted value",
                          yaxis_title="Conditional residual", title="Residuals vs fitted" + suffix)
        blocks.append(figure("Residuals vs fitted", fig))
        qx, qy = _lst(p, "qq_x"), _lst(p, "qq_y")
        qq = go.Figure(go.Scattergl(x=qx, y=qy, mode="markers", marker=dict(color="#8a7bff", size=6)))
        lim = [min(qx), max(qx)]
        qq.add_trace(go.Scatter(x=lim, y=lim, mode="lines", line=dict(color="#ff6b6b", dash="dash"), showlegend=False))
        qq.update_layout(template="plotly_dark", height=340, xaxis_title="Theoretical quantile",
                         yaxis_title="Standardized residual", title="Normal Q–Q of residuals" + suffix, showlegend=False)
        blocks.append(figure("Normal Q–Q", qq))

    steps = [
        step(1, "Model", r"y = X\beta + Zu + \varepsilon, \quad u \sim N(0, G), \quad \varepsilon \sim N(0, \sigma^2 I)",
             subresult=f"{response} ~ {fixed} + {random_part}"),
        step(2, f"Estimate the variance components by {method}",
             r"\hat\theta = \arg\max_\theta \; \ell_{" + method + r"}(\theta)",
             subresult=f"Residual SD = {num(r.get('sigma'), '.4g')}"),
        step(3, "Fixed effects, given the variance components",
             r"\hat\beta = (X^\top V^{-1} X)^{-1} X^\top V^{-1} y, \quad V = Z G Z^\top + \sigma^2 I"),
        step(4, "Tests of fixed effects",
             r"F = \frac{\hat\beta^\top L^\top (L \widehat{\operatorname{Var}}(\hat\beta) L^\top)^{-1} L \hat\beta}{\operatorname{rank}(L)}",
             subresult=f"{DDF[str(r.get('ddf'))]}; {SS_LABELS[str(r.get('ss_type'))]}"),
    ]
    out = result("r_mixed_model", f"Mixed Model — {response}", blocks, steps=steps)
    save = r.get("save") or {}
    columns = [{"prefix": prefix, "label": f"{label} of {response}", "values": _lst(save, key)}
               for key, (prefix, label) in SAVED.items() if key in save]
    if columns:
        out["save_columns"] = columns
    return out


SPECS = [{
    "action": "mixed_model",
    "name": "Mixed Models (Repeated Measures, Clustered Data)",
    "group": "Mixed Models",
    "category": "Linear Mixed",
    "sub": "Linear Mixed",
    "roles": [
        {"name": "dv", "label": "Response (Y)", "kind": "variable", "numeric": True, "required": True},
        {"name": "factors", "label": "Fixed factors (categorical)", "kind": "variables", "min": 0},
        {"name": "covariates", "label": "Fixed covariates (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "groups", "label": "Grouping variables (subject, school, ...)", "kind": "variables", "min": 1, "auto": False},
        {"name": "random_slopes", "label": "Random slopes (also select them as fixed)", "kind": "variables", "min": 0},
        {"name": "repeated", "label": "Repeated measure (visit, time; for a residual covariance structure)",
         "kind": "variable", "auto": False},
        {"name": "weight", "label": "Weights (optional)", "kind": "variable", "numeric": True},
    ],
    "multi": ["factors", "covariates", "groups", "random_slopes"],
    "options": [
        {"name": "terms", "label": "Fixed-effect terms", "kind": "terms", "from": ["factors", "covariates"],
         "placeholder": "Blank: all factor interactions + covariates. E.g. A*B + x"},
        {"name": "random", "label": "Random terms (blank: an intercept per group, plus any slopes above)", "kind": "text",
         "placeholder": "(1 + age | subject), (1 | school/class)"},
        {"name": "covariance", "label": "Residual covariance (repeated measures, as SPSS REPEATED / SAS MMRM)",
         "kind": "select", "default": "none", "options": [{"value": k, "label": v} for k, v in COVARIANCE.items()]},
        {"name": "method", "label": "Estimation", "kind": "select", "default": "reml",
         "options": [{"value": "reml", "label": "REML (default; less biased variances)"},
                     {"value": "ml", "label": "ML (to compare fixed effects by likelihood)"}]},
        {"name": "ddf", "label": "Denominator df", "kind": "select", "default": "satterthwaite",
         "options": [{"value": "satterthwaite", "label": "Satterthwaite (SPSS, jamovi default)"},
                     {"value": "kenward-roger", "label": "Kenward–Roger (better in small samples; slower)"},
                     {"value": "asymptotic", "label": "Asymptotic (z, χ²; Stata default)"}]},
        {"name": "ss_type", "label": "Tests of effects", "kind": "select", "default": "3",
         "options": [{"value": "3", "label": "Type III (SPSS, jamovi default)"}, {"value": "2", "label": "Type II"},
                     {"value": "1", "label": "Type I (sequential; order matters)"}]},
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
        {"name": "blups", "label": "List random effect estimates", "kind": "checkbox", "default": False},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
        *[o for o in MISSING_OPTIONS if not o["name"].startswith("mnar_")],
        {"name": "save_fitted", "label": "Save conditional fitted values", "kind": "checkbox", "default": False},
        {"name": "save_marginal", "label": "Save marginal fitted values", "kind": "checkbox", "default": False},
        {"name": "save_residuals", "label": "Save conditional residuals", "kind": "checkbox", "default": False},
        {"name": "save_marginal_residuals", "label": "Save marginal residuals", "kind": "checkbox", "default": False},
        {"name": "save_standardized", "label": "Save standardized residuals", "kind": "checkbox", "default": False},
    ],
    "builder": assemble,
}]

# Compatibility mode: another package's defaults (model_compat.py).
SPECS[0]["options"].insert(0, model_compat.OPTION)
SPECS[0]["prepare"] = model_compat.prepare("mixed", SPECS[0]["options"])
