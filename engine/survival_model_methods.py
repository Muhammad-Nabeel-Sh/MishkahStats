"""Survival Models: the model builder's dialog for time-to-event outcomes.

Cox proportional hazards regression with Kaplan-Meier curves on the shared model
specification. See ``engine/r_scripts/survival_model.R``; registered through
``r_registry_extra``.
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from linear_model_methods import ADJUST, CODING_OPTIONS, CONTRASTS, _lst, coding_note, planned_blocks
from model_missing import MISSING_OPTIONS, listwise_blocks, mi_result
import model_compat
from results import ci, figure, format_p_value, info, num, result, step, table, warning

SS_LABELS = {"1": "Type I (sequential)", "2": "Type II (marginal to higher-order terms)",
             "3": "Type III (each term last; sum-to-zero coding)"}
TIES = {"efron": "Efron", "breslow": "Breslow", "exact": "Exact"}
SAVED = {
    "linear": ("LP", "Linear predictor"),
    "risk": ("RSK", "Relative risk score"),
    "martingale": ("MAR", "Martingale residuals"),
    "deviance": ("DEV", "Deviance residuals"),
}
_F = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}


def _exp(x: Any) -> float | None:
    try:
        return math.exp(float(x))
    except (TypeError, ValueError, OverflowError):
        return None


def _censored_label(r: dict) -> str:
    values = _lst(r, "censored")
    return str(values[0]) if values else "none"


def _tests_block(r: dict) -> dict:
    t = r["tests"]
    terms = _lst(t, "term")
    wald = r.get("test") == "Wald"
    if r.get("robust"):
        how = "Wald tests with cluster-robust SEs; a likelihood ratio is not valid with clustered data."
    elif wald:
        how = "Wald tests of each term's coefficients together."
    else:
        how = "Likelihood-ratio tests: twice the change in partial log-likelihood when the term is removed."
    return table(
        "Tests of Model Effects",
        [{"name": "Source", "type": "str"}, {"name": "Wald χ²" if wald else "LR χ²", **_F}, {"name": "df", "type": "int"},
         {"name": "p", "type": "str"}],
        [[terms[i], _lst(t, "stat")[i], _lst(t, "df")[i], format_p_value(_lst(t, "p")[i])] for i in range(len(terms))],
        footnote=f"{SS_LABELS[str(r.get('ss_type'))]}. {how}")


def _coefficient_block(r: dict, level: str) -> dict:
    c = r["coefficients"]
    terms = _lst(c, "term")
    rows = []
    for i, term in enumerate(terms):
        b, low, high = _lst(c, "b")[i], _lst(c, "low")[i], _lst(c, "high")[i]
        rows.append([term, b, _lst(c, "se")[i], _lst(c, "stat")[i], format_p_value(_lst(c, "p")[i]),
                     _exp(b), ci(_exp(low), _exp(high), ".4f")])
    notes = [f"{coding_note(r)}",
             f"{TIES[str(r.get('ties'))]} handling of tied event times."]
    if r.get("robust"):
        notes.append(f"Cluster-robust SEs by {_lst(r, 'cluster')[0]}.")
    aliased = _lst(c, "aliased")
    if aliased:
        notes.append(f"Not estimable (aliased): {', '.join(map(str, aliased))}.")
    return table(
        "Hazard Ratios",
        [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G}, {"name": "z", **_F},
         {"name": "p", "type": "str"}, {"name": "Hazard ratio", **_G}, {"name": f"{level} CI", "type": "str"}],
        rows, footnote=" ".join(notes))


def _fit_block(r: dict) -> dict:
    o = r.get("overall") or {}
    rows: list[list[Any]] = [
        ["Observations (n)", r.get("n")], ["Events", r.get("n_events")],
        [f"Likelihood-ratio χ² (df {o.get('lr_df')})", o.get("lr")], ["Likelihood-ratio p", format_p_value(o.get("lr_p"))],
        [f"Wald χ² (df {o.get('wald_df')})", o.get("wald")], ["Wald p", format_p_value(o.get("wald_p"))],
        [f"Score (log-rank) χ² (df {o.get('score_df')})", o.get("score")], ["Score p", format_p_value(o.get("score_p"))],
        ["Concordance (C)", r.get("concordance")], ["SE of concordance", r.get("concordance_se")],
        ["Partial log-likelihood", r.get("log_lik")], ["Null partial log-likelihood", r.get("log_lik_null")],
        ["AIC", r.get("aic")], ["BIC", r.get("bic")],
    ]
    return table("Model Fit", [{"name": "Statistic", "type": "str"}, {"name": "Value", **_G}], rows)


def _km_blocks(r: dict, level: str) -> list[dict]:
    km = r.get("km")
    if not km:
        return []
    names = _lst(km, "group")
    lows, highs, medians = (_lst(km, k) or [None] * len(names) for k in ("low", "high", "median"))
    factors = " × ".join(map(str, _lst(r, "factors"))) or "Group"
    blocks: list[dict] = [table(
        "Kaplan–Meier Summary",
        [{"name": factors, "type": "str"}, {"name": str(km.get("n_label") or "n"), "type": "int"},
         {"name": "Events", "type": "int"},
         {"name": "Median survival", **_G}, {"name": f"{level} CI", "type": "str"}],
        [[names[i], _lst(km, "n")[i], _lst(km, "events")[i], medians[i],
          ci(lows[i], highs[i], ".4g") if lows[i] is not None and highs[i] is not None else
          f"[{num(lows[i], '.4g')}, {num(highs[i], '.4g')}]"] for i in range(len(names))],
        footnote="Unadjusted. A median shown as — was not reached; a limit shown as — is not bounded by the data."
        + (" With entry times, each risk set holds only the rows whose interval covers that time, so the curves are "
           "conditional on having entered." if _lst(r, "entry") else ""))]
    if km.get("logrank"):
        lr = km["logrank"]
        blocks.append(info(f"Log-rank test (unadjusted): χ²({lr.get('df')}) = {num(lr.get('stat'), '.3f')}, "
                           f"{format_p_value(lr.get('p'))}."))
    fig = go.Figure()
    for curve in km.get("curves") or []:
        fig.add_trace(go.Scatter(x=_lst(curve, "time"), y=_lst(curve, "surv"), mode="lines", name=str(curve.get("name")),
                                 line=dict(shape="hv", width=2)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=str(r.get("time")),
                      yaxis_title="Survival probability", yaxis_range=[0, 1.02],
                      showlegend=len(km.get("curves") or []) > 1, title="Kaplan–Meier curves")
    blocks.append(figure("Kaplan–Meier curves", fig))
    return blocks


def _adjusted_blocks(r: dict, level: str) -> list[dict]:
    a = r.get("adjusted")
    if not a:
        return []
    factor = str(a.get("factor"))
    how = (f"Direct standardisation (G-formula): each subject's predicted survival with {factor} set to each level, "
           "averaged over the sample, so the curves compare levels in the same population.")
    t = a.get("table") or {}
    times, levels, surv = _lst(t, "time"), _lst(t, "level"), _lst(t, "surv")
    blocks: list[dict] = []
    if a.get("se"):
        blocks.append(table(
            f"Adjusted Survival by {factor}",
            [{"name": "Time", **_G}, {"name": factor, "type": "str"}, {"name": "Survival", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"}, {"name": f"{level} CI", "type": "str"}],
            [[times[i], levels[i], surv[i], _lst(t, "se")[i], ci(_lst(t, "low")[i], _lst(t, "high")[i], ".4f")]
             for i in range(len(times))],
            footnote=f"{how} SEs from influence functions (riskRegression::ate; Ozenne et al. 2020)."))
        dd = a.get("diff") or {}
        dt = _lst(dd, "time")
        if dt:
            blocks.append(table(
                f"Adjusted Survival Differences (vs {dd.get('reference')})",
                [{"name": "Time", **_G}, {"name": "Comparison", "type": "str"},
                 {"name": "Difference", "type": "float", "format": ".4f"}, {"name": "SE", "type": "float", "format": ".4f"},
                 {"name": f"{level} CI", "type": "str"}, {"name": "p", "type": "str"}],
                [[dt[i], f"{_lst(dd, 'level')[i]} − {dd.get('reference')}", _lst(dd, "diff")[i], _lst(dd, "se")[i],
                  ci(_lst(dd, "low")[i], _lst(dd, "high")[i], ".4f"), format_p_value(_lst(dd, "p")[i])]
                 for i in range(len(dt))],
                footnote="Difference in adjusted survival probability at each time; not adjusted for multiple times or levels."))
    else:
        blocks.append(table(
            f"Adjusted Survival by {factor}",
            [{"name": "Time", **_G}, {"name": factor, "type": "str"}, {"name": "Survival", "type": "float", "format": ".4f"}],
            [[times[i], levels[i], surv[i]] for i in range(len(times))],
            footnote=f"{how} No SEs with {a.get('why_no_se')}: the influence-function SEs assume independent, unweighted subjects."))
    fig = go.Figure()
    for curve in a.get("curves") or []:
        fig.add_trace(go.Scatter(x=_lst(curve, "time"), y=_lst(curve, "surv"), mode="lines", name=str(curve.get("name")),
                                 line=dict(shape="hv", width=2)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=str(r.get("time")),
                      yaxis_title="Adjusted survival probability", yaxis_range=[0, 1.02],
                      title=f"Adjusted survival curves by {factor}")
    blocks.append(figure("Adjusted survival curves", fig))
    return blocks


def _hazard_ratio_blocks(r: dict, level: str) -> list[dict]:
    blocks: list[dict] = []
    for e in r.get("hazard_ratios") or []:
        contrasts = _lst(e, "contrast")
        within = _lst(e, "within")
        rows = [([within[i]] if within else [])
                + [contrasts[i], _lst(e, "ratio")[i], _lst(e, "se")[i], _lst(e, "stat")[i],
                   format_p_value(_lst(e, "p")[i]), ci(_lst(e, "low")[i], _lst(e, "high")[i], ".4f")]
                for i in range(len(contrasts))]
        blocks.append(table(
            f"Pairwise Hazard Ratios: {e.get('spec')}",
            ([{"name": "Within", "type": "str"}] if within else [])
            + [{"name": "Comparison", "type": "str"}, {"name": "Hazard ratio", **_G}, {"name": "SE", **_G},
               {"name": "z", **_F}, {"name": "p (adj.)", "type": "str"}, {"name": f"{level} CI", "type": "str"}],
            rows, footnote=str(e.get("note") or "") or None))
        simple = e.get("simple")
        if simple:
            values = _lst(simple, "by")
            blocks.append(table(
                f"Simple Effects of {' × '.join(map(str, _lst(e, 'main')))} within {' × '.join(map(str, _lst(e, 'by')))}",
                [{"name": " × ".join(map(str, _lst(e, "by"))), "type": "str"}, {"name": "df", "type": "int"},
                 {"name": "Wald χ²", **_F}, {"name": "p", "type": "str"}],
                [[values[i], _lst(simple, "df1")[i], _lst(simple, "f")[i] * _lst(simple, "df1")[i],
                  format_p_value(_lst(simple, "p")[i])] for i in range(len(values))]))
    return blocks


def _surv(r: dict) -> str:
    entry = _lst(r, "entry")
    return f"Surv({entry[0]}, {r.get('time')}, {r.get('status')})" if entry else f"Surv({r.get('time')}, {r.get('status')})"


def _counts(r: dict) -> str:
    rows = "rows" if _lst(r, "entry") else "observations"
    subjects = f" from {r.get('n_subjects')} subjects ({_lst(r, 'id')[0]})" if r.get("n_subjects") else ""
    return f"{r.get('n_events')} events in {r.get('n')} {rows}{subjects}"


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    time, formula = str(r.get("time")), str(r.get("formula"))
    surv = _surv(r)
    blocks: list[dict[str, Any]] = []
    extra = ""
    if _lst(r, "entry"):
        extra += (f" Each row is an interval ({_lst(r, 'entry')[0]}, {time}]: it is in the risk set only inside it, which "
                  "allows delayed entry and covariates that change over follow-up.")
    if _lst(r, "strata"):
        extra += f" Stratified by {_lst(r, 'strata')[0]}: each stratum has its own baseline hazard, so no hazard ratio is estimated for it."
    if r.get("mi"):
        robust = f" Cluster-robust SEs by {_lst(r, 'cluster')[0]}." if _lst(r, "cluster") else ""
        return mi_result(
            "r_survival_model", f"Cox Regression — {time}",
            f"**Surv({time}, {r.get('status')}) ~ {formula}**. Event: {r.get('status')} = {r.get('event')}; "
            f"{r.get('n_events')} events. {TIES.get(str(r.get('ties')), r.get('ties'))} ties.{robust}{extra}",
            r, "Hazard ratio")
    blocks.append(info(
        f"**{surv} ~ {formula}**. Event: {r.get('status')} = {r.get('event')}; censored: "
        f"{_censored_label(r)}. {_counts(r)}. N used = {r.get('n')} of "
        f"{r.get('n_total')}; excluded = {r.get('n_excluded') or 0} (listwise, missing in a selected variable"
        f"{' or zero weight' if _lst(r, 'weight') else ''}).{extra}"))
    blocks.extend(listwise_blocks(r))

    events, n_params = r.get("n_events") or 0, r.get("n_params") or 0
    if n_params and events / n_params < 10:
        blocks.append(warning(
            f"**Few events:** {events} events for {n_params} coefficients ({events / n_params:.1f} per coefficient). "
            "With fewer than about 10 per coefficient, estimates can be unstable. Consider fewer terms."))
    if r.get("separated"):
        blocks.append(warning(
            "**Very large coefficients or non-convergence:** a predictor may order the events almost perfectly, so its "
            "hazard ratio and Wald tests are unreliable. Prefer the likelihood-ratio test, combine sparse categories, "
            "or use penalized (Firth) Cox regression."))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))
    notes = [str(n) for n in _lst(r, "notes")]
    if notes:
        blocks.append(info("R reported: " + "; ".join(notes)))

    blocks.append(_tests_block(r))
    blocks.append(_coefficient_block(r, level))
    blocks.append(_fit_block(r))
    if r.get("blocks"):
        blocks.append(table(
            "Hierarchical Blocks",
            [{"name": "Block", "type": "int"}, {"name": "Terms added", "type": "str"}, {"name": "Partial log-likelihood", **_G},
             {"name": "LR χ² change", **_F}, {"name": "df", "type": "int"}, {"name": "p", "type": "str"},
             {"name": "AIC", **_G}, {"name": "BIC", **_G}],
            [[b.get("block"), b.get("added"), b.get("loglik"), b.get("stat"), b.get("df"), format_p_value(b.get("p")),
              b.get("aic"), b.get("bic")] for b in r["blocks"]],
            footnote="Each block adds to the previous ones; all use the same cases. The tables here describe the final block."))
    blocks.extend(_hazard_ratio_blocks(r, level))
    blocks.extend(planned_blocks(r, level, "Hazard ratio"))

    ph = r.get("ph")
    if ph:
        terms = _lst(ph, "term")
        blocks.append(table(
            "Proportional Hazards Check (Schoenfeld Residuals)",
            [{"name": "Term", "type": "str"}, {"name": "χ²", **_F}, {"name": "df", "type": "int"}, {"name": "p", "type": "str"}],
            [[terms[i], _lst(ph, "stat")[i], _lst(ph, "df")[i], format_p_value(_lst(ph, "p")[i])] for i in range(len(terms))],
            footnote=("A small p suggests a hazard ratio that changes over time. Read it with the size of the change: in "
                      "large samples trivial departures are flagged, and in small ones real ones are missed. Consider "
                      "stratifying on that term, or time-varying effects.")))
        small = [terms[i] for i in range(len(terms)) if (_lst(ph, "p")[i] or 1) < 0.05]
        if small:
            blocks.append(warning(f"The proportional hazards check flags: {', '.join(map(str, small))}. A single hazard ratio "
                                  "may not describe these effects over the whole follow-up."))
    blocks.extend(_adjusted_blocks(r, level))
    blocks.extend(_km_blocks(r, level))
    vif = r.get("vif")
    if vif:
        terms = _lst(vif, "term")
        blocks.append(table(
            "Collinearity",
            [{"name": "Term", "type": "str"}, {"name": "GVIF", **_F}, {"name": "df", "type": "int"},
             {"name": "GVIF^(1/(2·df))", **_F}],
            [[terms[i], _lst(vif, "gvif")[i], _lst(vif, "df")[i], _lst(vif, "adjusted")[i]] for i in range(len(terms))]))

    steps = [
        step(1, "Model", r"h(t \mid x) = h_0(t) \exp(x^\top \beta)", subresult=f"{surv} ~ {formula}"),
        step(2, "Maximise the partial likelihood; the baseline hazard is left unspecified",
             r"L(\beta) = \prod_{i:\,\text{event}} \frac{\exp(x_i^\top \beta)}{\sum_{j \in R(t_i)} \exp(x_j^\top \beta)}"
             + (r", \quad R(t) = \{j : \text{entry}_j < t \le \text{exit}_j\}" if _lst(r, "entry") else ""),
             subresult=f"{TIES[str(r.get('ties'))]} ties; {r.get('n_events')} events"),
        step(3, "Hazard ratios", r"HR = e^{\hat\beta}, \quad CI = e^{\hat\beta \pm z_{1-\alpha/2} SE(\hat\beta)}"),
        step(4, "Tests of model effects", r"\chi^2 = 2\,[\ell(\text{with term}) - \ell(\text{without term})]",
             subresult=SS_LABELS[str(r.get("ss_type"))]),
    ]
    out = result("r_survival_model", f"Cox Regression — {time}", blocks, steps=steps)
    save = r.get("save") or {}
    columns = [{"prefix": prefix, "label": f"{label} of {time}", "values": _lst(save, key)}
               for key, (prefix, label) in SAVED.items() if key in save]
    if columns:
        out["save_columns"] = columns
    return out


SPECS = [{
    "action": "survival_model",
    "name": "Survival Models (Cox Regression, Kaplan–Meier)",
    "group": "Advanced / Specialized",
    "category": "Survival Analysis",
    "sub": "Survival Analysis",
    "roles": [
        {"name": "dv", "label": "Time to event or censoring (exit time)", "kind": "variable", "numeric": True,
         "required": True, "auto": False},
        {"name": "entry", "label": "Entry time (start of each interval; optional)", "kind": "variable", "numeric": True,
         "auto": False},
        {"name": "status", "label": "Event status", "kind": "variable", "required": True, "auto": False},
        {"name": "factors", "label": "Factors (categorical)", "kind": "variables", "min": 0},
        {"name": "covariates", "label": "Covariates (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "strata", "label": "Stratify by (optional)", "kind": "variable", "auto": False},
        {"name": "cluster", "label": "Cluster for robust SEs (optional)", "kind": "variable", "auto": False},
        {"name": "id", "label": "Subject id (several rows per subject; optional)", "kind": "variable", "auto": False},
        {"name": "weight", "label": "Weights (optional)", "kind": "variable", "numeric": True, "auto": False},
    ],
    "multi": ["factors", "covariates"],
    "options": [
        {"name": "event", "label": "Value of status meaning the event happened (blank: the last in sort order)",
         "kind": "text", "placeholder": "1"},
        {"name": "terms", "label": "Model terms", "kind": "terms", "from": ["factors", "covariates"],
         "placeholder": "Blank: all factor interactions + covariates. E.g. A*B + x"},
        {"name": "ties", "label": "Tied event times", "kind": "select", "default": "efron",
         "options": [{"value": "efron", "label": "Efron (R, Stata recommends)"}, {"value": "breslow", "label": "Breslow (SPSS, Stata default)"},
                     {"value": "exact", "label": "Exact (slow with many ties)"}]},
        {"name": "ss_type", "label": "Tests of effects", "kind": "select", "default": "3",
         "options": [{"value": "3", "label": "Type III"}, {"value": "2", "label": "Type II"},
                     {"value": "1", "label": "Type I (sequential; order matters)"}]},
        {"name": "test", "label": "Test statistic", "kind": "select", "default": "LR",
         "options": [{"value": "LR", "label": "Likelihood ratio"}, {"value": "Wald", "label": "Wald (SPSS)"}]},
        {"name": "contrast", "label": "Factor coding in the hazard ratio table", "kind": "select",
         "default": "treatment", "options": [{"value": k, "label": v} for k, v in CONTRASTS.items()]},
        *CODING_OPTIONS,
        {"name": "emm", "label": "Pairwise hazard ratios", "kind": "text",
         "placeholder": "A, A:B (cells), A | B (A within each B)"},
        {"name": "adjust", "label": "Post-hoc adjustment", "kind": "select", "default": "holm",
         "options": [{"value": k, "label": v} for k, v in ADJUST.items() if k != "skip"]},
        {"name": "blocks", "label": "Hierarchical blocks, one per line (instead of model terms)",
         "kind": "text", "multiline": True, "rows": 3, "placeholder": "age + sex\nA*B"},
        {"name": "adjusted", "label": "Adjusted survival curves by (a factor)", "kind": "text",
         "placeholder": "E.g. treatment: curves standardised over the other terms"},
        {"name": "adjusted_times", "label": "Times for the adjusted survival table", "kind": "text",
         "placeholder": "Blank: quartiles of the event times. E.g. 12, 24, 36"},
        {"name": "ph_test", "label": "Check proportional hazards", "kind": "checkbox", "default": True},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
        *MISSING_OPTIONS,
        {"name": "save_linear", "label": "Save linear predictor", "kind": "checkbox", "default": False},
        {"name": "save_risk", "label": "Save relative risk score", "kind": "checkbox", "default": False},
        {"name": "save_martingale", "label": "Save martingale residuals", "kind": "checkbox", "default": False},
        {"name": "save_deviance", "label": "Save deviance residuals", "kind": "checkbox", "default": False},
    ],
    "builder": assemble,
}]

# Compatibility mode: another package's defaults (model_compat.py).
SPECS[0]["options"].insert(0, model_compat.OPTION)
SPECS[0]["prepare"] = model_compat.prepare("survival", SPECS[0]["options"])
