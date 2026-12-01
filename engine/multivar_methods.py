"""Multivariate analyses (MANCOVA, repeated-measures MANOVA) and Cox
martingale residuals.

R-backed via ``car`` and ``survival`` (see ``engine/r_scripts/multivar.R``).
Registered declaratively through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

from results import (
    error_result,
    format_p_value,
    info,
    num,
    result,
    step,
    success,
    table,
    text,
    warning,
)


# ── field helpers (mirror analyzer._role/_num/_sel shapes) ──────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _vars(name: str, label: str, required: bool = True, minimum: int = 1) -> dict:
    return {
        "name": name, "label": label, "kind": "variables",
        "numeric": True, "required": required, "min": minimum,
    }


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
    "mancova": "MANCOVA — Multivariate Analysis of Covariance",
    "rm_manova": "Repeated-Measures MANOVA",
    "martingale_residuals": "Cox Martingale Residuals",
}


def _fmt(x, digits: int = 4) -> str:
    return num(x, f".{digits}g")


def _num_or_none(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ── builders ────────────────────────────────────────────────────────────────

def _multivariate_table(terms: list[dict], title: str, footnote: str | None = None) -> dict:
    rows = []
    for t in terms:
        rows.append([
            str(t.get("term", "—")),
            _num_or_none(t.get("df")),
            _num_or_none(t.get("test_stat")),
            _num_or_none(t.get("approx_f")),
            _num_or_none(t.get("num_df")),
            _num_or_none(t.get("den_df")),
            format_p_value(_num_or_none(t.get("p"))),
        ])
    return table(
        title,
        [
            {"name": "Term", "type": "str"},
            {"name": "Df", "type": "float", "format": ".0f"},
            {"name": "Pillai", "type": "float", "format": ".4f"},
            {"name": "approx F", "type": "float", "format": ".3f"},
            {"name": "num Df", "type": "float", "format": ".1f"},
            {"name": "den Df", "type": "float", "format": ".1f"},
            {"name": "p", "type": "str"},
        ],
        rows,
        footnote=footnote,
    )


def _mancova(action: str, r: dict[str, Any]) -> dict:
    terms = r.get("terms") or []
    dvs = [str(d) for d in (r.get("dvs") or [])]
    group = str(r.get("group", "group"))
    covs = [str(c) for c in (r.get("covariates") or [])]

    blocks: list[dict[str, Any]] = [
        _multivariate_table(
            terms,
            "Type-III multivariate tests (Pillai's trace)",
            footnote=("Pillai's trace is the most robust of the four multivariate "
                      "criteria to assumption violations."),
        ),
    ]

    coefs = r.get("coefficients") or []
    if coefs:
        rows = [[
            str(c.get("response", "—")), str(c.get("term", "—")),
            _num_or_none(c.get("estimate")), _num_or_none(c.get("se")),
            _num_or_none(c.get("t")), format_p_value(_num_or_none(c.get("p"))),
        ] for c in coefs]
        blocks.append(table(
            "Univariate covariate coefficients",
            [
                {"name": "Outcome", "type": "str"},
                {"name": "Term", "type": "str"},
                {"name": "B", "type": "float", "format": ".4f"},
                {"name": "SE", "type": "float", "format": ".4f"},
                {"name": "t", "type": "float", "format": ".3f"},
                {"name": "p", "type": "str"},
            ],
            rows,
            footnote="Each covariate adjusted for the grouping factor and the other covariates.",
        ))

    # Headline verdict for the grouping factor.
    group_term = next((t for t in terms if str(t.get("term")) == group), None)
    if group_term is not None:
        p = _num_or_none(group_term.get("p"))
        verb = ("is significantly associated with" if p is not None and p < 0.05
                else "is not significantly associated with")
        msg = (f"Grouping factor **{group}** {verb} the "
               f"combined outcomes (Pillai = {_fmt(group_term.get('test_stat'))}, "
               f"F({_num_or_none(group_term.get('num_df')):.0f}, "
               f"{_num_or_none(group_term.get('den_df')):.0f}) = "
               f"{_num_or_none(group_term.get('approx_f')):.3f}, {format_p_value(p)}).")
        if p is not None and p < 0.05:
            blocks.append(success(msg))
        else:
            blocks.append(info(msg))

    blocks.append(info(
        f"Model: cbind({', '.join(dvs)}) ~ {group}"
        + (f" + {' + '.join(covs)}" if covs else "")
        + f"; n = {r.get('n', '—')}."
    ))

    steps = [
        step(1, "Model",
             r"\text{cbind}(Y_1,\dots,Y_k) = \text{group} + \text{covariates}",
             subresult=f"outcomes: {', '.join(dvs)}"),
        step(2, "Multivariate test statistic (Pillai's trace)",
             r"V = \operatorname{tr}\!\left(H\,(H+E)^{-1}\right)",
             subresult="H = hypothesis SSP matrix, E = error SSP matrix"),
        step(3, "Type-III F approximation",
             r"F = \frac{2n+s+1}{2m+s+1}\cdot\frac{V}{s-V}",
             subresult=("significant group effect"
                        if group_term is not None
                        and (_num_or_none(group_term.get("p")) or 1) < 0.05
                        else "group effect not significant at α = .05")),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def _rm_manova(action: str, r: dict[str, Any]) -> dict:
    terms = r.get("terms") or []
    measures = [str(m) for m in (r.get("measures") or [])]
    group = str(r.get("group", "group"))

    blocks: list[dict[str, Any]] = [
        _multivariate_table(
            terms,
            "Within-subject multivariate tests (Pillai's trace)",
            footnote=("The within-subject factor is `time` (the repeated "
                      "measurement). The interaction `group:time` tests whether "
                      "the time profile differs between groups."),
        ),
    ]

    time_term = next((t for t in terms if str(t.get("term")) == "time"), None)
    inter_term = next(
        (t for t in terms if str(t.get("term")) == f"{group}:time"), None)

    def _verdict(label: str, term: dict | None) -> str:
        if term is None:
            return f"{label}: not estimable."
        p = _num_or_none(term.get("p"))
        return (f"{label}: Pillai = {_fmt(term.get('test_stat'))}, "
                f"F({_num_or_none(term.get('num_df')):.0f}, "
                f"{_num_or_none(term.get('den_df')):.0f}) = "
                f"{_num_or_none(term.get('approx_f')):.3f}, {format_p_value(p)}.")

    blocks.append(info(
        _verdict("Within-subject time effect", time_term) + "  \n"
        + _verdict("Group × time interaction", inter_term)
    ))

    sig = [t for t in (time_term, inter_term)
           if t is not None and (_num_or_none(t.get("p")) or 1) < 0.05]
    blocks.append(
        success("The repeated-measures profile is significant for at least one "
                "within-subject term.") if sig
        else warning("No within-subject effect reached α = .05.")
    )

    steps = [
        step(1, "Within-subject design",
             r"Y_{ij} = \mu + \text{group}_j + \text{time}_i + (\text{group}\times\text{time})_{ij}",
             subresult=f"repeated measures: {', '.join(measures)}"),
        step(2, "Multivariate test (Pillai's trace)",
             r"V = \operatorname{tr}\!\left(H\,(H+E)^{-1}\right)",
             subresult="computed on the transformed (contrast) responses"),
        step(3, "Decision",
             subresult=(_verdict("time", time_term) + " " + _verdict("group:time", inter_term))),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def _martingale(action: str, r: dict[str, Any]) -> dict:
    summ = r.get("summary") or {}
    preds = [str(p) for p in (r.get("predictors") or [])]

    blocks: list[dict[str, Any]] = [
        table(
            "Martingale residual summary",
            [
                {"name": "Statistic", "type": "str"},
                {"name": "Value", "type": "str"},
            ],
            [
                ["Min", _fmt(summ.get("min"))],
                ["Q1", _fmt(summ.get("q1"))],
                ["Median", _fmt(summ.get("median"))],
                ["Q3", _fmt(summ.get("q3"))],
                ["Max", _fmt(summ.get("max"))],
                ["Mean", _fmt(r.get("mean"))],
                ["SD", _fmt(r.get("sd"))],
                ["n", str(r.get("n", "—"))],
                ["Events", str(r.get("events", "—"))],
            ],
            footnote=("Martingale residuals are centred near 0 and bounded above "
                      "by 1 (they equal δᵢ − Ĥ₀(tᵢ)exp(β̂′xᵢ))."),
        ),
    ]

    bins = r.get("bins") or []
    if bins:
        blocks.append(table(
            "Residuals vs linear predictor (quintile bins)",
            [
                {"name": "LP bin", "type": "str"},
                {"name": "n", "type": "int"},
                {"name": "Mean LP", "type": "float", "format": ".3f"},
                {"name": "Mean residual", "type": "float", "format": ".3f"},
            ],
            [[str(b.get("label", "—")), b.get("n"),
              _num_or_none(b.get("mean_lp")), _num_or_none(b.get("mean_resid"))]
             for b in bins],
            footnote="A flat (linear) trend supports the assumed functional form.",
        ))

    outliers = r.get("outliers") or []
    if outliers:
        blocks.append(table(
            "Largest-magnitude residuals (outlier candidates)",
            [
                {"name": "Row", "type": "int"},
                {"name": "Time", "type": "float", "format": ".3f"},
                {"name": "Status", "type": "float", "format": ".0f"},
                {"name": "Linear predictor", "type": "float", "format": ".3f"},
                {"name": "Residual", "type": "float", "format": ".3f"},
            ],
            [[o.get("row"), _num_or_none(o.get("time")), _num_or_none(o.get("status")),
              _num_or_none(o.get("lp")), _num_or_none(o.get("residual"))]
             for o in outliers],
        ))

    n_large = int(r.get("n_large") or 0)
    cor_lp = _num_or_none(r.get("cor_lp"))
    blocks.append(info(
        f"**{n_large}** residual(s) exceed |r| > 2 (potential outliers). "
        + (f"Correlation with the linear predictor: r = {cor_lp:.3f}." if cor_lp is not None else "")
    ))

    coefs = r.get("coefficients") or []
    if coefs:
        blocks.append(table(
            "Cox model coefficients",
            [
                {"name": "Term", "type": "str"},
                {"name": "coef", "type": "float", "format": ".4f"},
                {"name": "SE", "type": "float", "format": ".4f"},
                {"name": "z", "type": "float", "format": ".3f"},
                {"name": "p", "type": "str"},
            ],
            [[str(c.get("term", "—")), _num_or_none(c.get("estimate")),
              _num_or_none(c.get("se")), _num_or_none(c.get("z")),
              format_p_value(_num_or_none(c.get("p")))] for c in coefs],
        ))

    blocks.append(text(
        "Martingale residuals are used to **check the functional form** of "
        "continuous covariates (a trend vs the linear predictor suggests a "
        "misspecified covariate) and to **detect outliers** (large negative "
        "residuals indicate a subject who survived much longer than predicted)."
    ))

    steps = [
        step(1, "Cox proportional-hazards model",
             r"h(t \mid x) = h_0(t)\,\exp(\beta' x)",
             subresult=f"predictors: {', '.join(preds)}"),
        step(2, "Martingale residual",
             r"r_i = \delta_i - \hat{H}_0(t_i)\,\exp(\hat{\beta}' x_i)",
             subresult=f"n = {r.get('n', '—')}, events = {r.get('events', '—')}"),
        step(3, "Diagnostic",
             subresult=(f"{n_large} residual(s) with |r| > 2; "
                        + (f"cor(LP, r) = {cor_lp:.3f}" if cor_lp is not None else "cor n/a"))),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    if action == "mancova":
        return _mancova(action, r)
    if action == "rm_manova":
        return _rm_manova(action, r)
    if action == "martingale_residuals":
        return _martingale(action, r)
    return error_result(f"r_{action}", f"Unknown multivariate action: {action}")


SPECS: list[dict[str, Any]] = [
    {
        "action": "mancova", "name": "MANCOVA — Multivariate Analysis of Covariance",
        "group": "Compare Groups", "category": "Parametric", "sub": "Parametric",
        "roles": [
            _vars("dvs", "Dependent variables (2+)", minimum=2),
            _role("group", "Grouping factor"),
            _vars("covariates", "Covariates", required=False, minimum=0),
        ],
        "multi": ["dvs", "covariates"],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "rm_manova", "name": "Repeated-Measures MANOVA",
        "group": "Compare Groups", "category": "Parametric", "sub": "Parametric",
        "roles": [
            _vars("measures", "Repeated measures (2+)", minimum=2),
            _role("group", "Between-subject factor"),
        ],
        "multi": ["measures"],
        "options": [],
        "builder": assemble,
    },
    {
        "action": "martingale_residuals", "name": "Cox Martingale Residuals",
        "group": "Advanced / Specialized", "category": "Survival Analysis",
        "sub": "Survival Analysis",
        "roles": [
            _role("time", "Time-to-event"),
            _role("status", "Event status"),
            _vars("predictors", "Predictors", minimum=1),
        ],
        "multi": ["predictors"],
        "options": [],
        "builder": assemble,
    },
]
