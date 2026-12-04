"""Inter-rater agreement / reliability extras.

R-backed coefficients via ``irrCAC`` (Brennan-Prediger, Bangdiwala's B) and
``irr`` (average-measures ICC), plus a custom Gwet AC2 implementation (the
installed ``irrCAC`` exports only AC1). The Bland-Altman limits-of-agreement
analysis with proportional-bias testing is pure Python.

Registered declaratively through ``r_registry_extra`` (see
``engine/r_registry_extra.py``).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from results import (
    ci,
    error_result,
    format_p_value,
    info,
    num,
    result,
    step,
    success,
    table,
    warning,
)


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


def _sel(name: str, label: str, default: str, options: list[tuple[str, str]]) -> dict:
    return {
        "name": name, "label": label, "kind": "select", "default": default,
        "options": [{"value": v, "label": l} for v, l in options],
    }


_TITLES = {
    "brennan_prediger": "Brennan–Prediger Coefficient",
    "bangdiwala_b": "Bangdiwala's B (Agreement Chart)",
    "gwet_ac2": "Gwet's AC2 (Weighted Agreement)",
    "icc_average": "ICC — Average-Measures Reliability",
}

_WEIGHT_OPTS = [
    ("unweighted", "Unweighted (nominal)"),
    ("linear", "Linear (ordinal)"),
    ("quadratic", "Quadratic (ordinal)"),
]


def _fmt(x, digits: int = 4) -> str:
    return num(x, f".{digits}g")


def _ci(low, high, digits: int = 3) -> str:
    return ci(low, high, f".{digits}g")


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    """Build the result for the R-backed agreement/reliability actions."""
    title = _TITLES.get(action, f"Agreement: {action}")
    n_sub = r.get("n_subjects")
    n_rat = r.get("n_raters")
    conf = r.get("conflev", 0.95)
    pct = f"{100 * float(conf):.0f}%"

    if action == "brennan_prediger":
        rows = [
            ["Brennan–Prediger coefficient", _fmt(r.get("coeff"))],
            ["Standard error", _fmt(r.get("se"))],
            [f"{pct} CI", _ci(r.get("ci_low"), r.get("ci_high"))],
            ["p (two-sided, coefficient = 0)", format_p_value(r.get("p"))],
            ["Observed agreement (Pa)", _fmt(r.get("pa"))],
            ["Expected agreement (Pe)", _fmt(r.get("pe"))],
            ["Weighting", str(r.get("weights", "unweighted"))],
            ["Subjects / raters", f"{n_sub} / {n_rat}"],
        ]
        blocks = [
            table(
                "Brennan–Prediger coefficient",
                [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
                rows,
                footnote="Chance agreement assumes every category is equally likely: "
                         "Pe = 1/q (weighted: T_w/q², T_w = sum of the weights).",
            ),
            info("The Brennan–Prediger coefficient is a chance-corrected "
                 "agreement index whose chance agreement does not depend on the "
                 "raters' marginal distributions (uniform chance model)."),
        ]
        steps = [
            step(1, "Chance-corrected agreement",
                 r"\hat{\gamma} = \frac{P_a - P_e}{1 - P_e}",
                 subresult=f"Pa = {_fmt(r.get('pa'))}, Pe = {_fmt(r.get('pe'))}"),
            step(2, "Coefficient",
                 subresult=f"γ̂ = {_fmt(r.get('coeff'))} (SE {_fmt(r.get('se'))})"),
            step(3, f"{pct} confidence interval",
                 subresult=f"{_ci(r.get('ci_low'), r.get('ci_high'))}; "
                           f"{format_p_value(r.get('p'))}"),
        ]
        return result(f"r_{action}", title, blocks, steps=steps)

    if action == "bangdiwala_b":
        rows = [
            ["Bangdiwala's B", _fmt(r.get("coeff"))],
            ["Standard error", _fmt(r.get("se"))],
            [f"{pct} CI", _ci(r.get("ci_low"), r.get("ci_high"))],
            ["p (B = 0)", format_p_value(r.get("p"))],
            ["Subjects / raters", f"{n_sub} / {n_rat}"],
            ["Method", str(r.get("method", ""))],
        ]
        blocks = [
            table(
                "Bangdiwala's B (agreement chart)",
                [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
                rows,
                footnote="B is the ratio of the observed agreement area to the "
                         "area expected under perfect agreement in the agreement chart.",
            ),
        ]
        pairwise = r.get("pairwise") or []
        if pairwise:
            blocks.append(table(
                "Pairwise Bangdiwala's B",
                [{"name": "Rater pair", "type": "str"}, {"name": "B", "type": "str"}],
                [[str(p.get("pair")), _fmt(p.get("value"))] for p in pairwise],
                footnote="Each pair scored with irrCAC::bangdiwala.table.",
            ))
        blocks.append(info(
            "Bangdiwala's B is bounded above by 1 and reaches it only under "
            "perfect agreement. Values below 0 indicate agreement no better "
            "than chance."))
        steps = [
            step(1, "Agreement-chart B",
                 r"B = \frac{\sum_k q_k^2}{\sum_k p_k^2}",
                 subresult=f"B = {_fmt(r.get('coeff'))}"),
            step(2, "Observed vs expected areas",
                 subresult="q_k = pairwise joint proportion; p_k = pooled "
                           "marginal proportion per category"),
            step(3, f"{pct} confidence interval",
                 subresult=f"{_ci(r.get('ci_low'), r.get('ci_high'))}"),
        ]
        return result(f"r_{action}", title, blocks, steps=steps)

    if action == "gwet_ac2":
        rows = [
            ["Gwet's AC2", _fmt(r.get("coeff"))],
            ["Standard error (bootstrap)", _fmt(r.get("se"))],
            [f"{pct} CI (percentile)", _ci(r.get("ci_low"), r.get("ci_high"))],
            ["p (two-sided, AC2 = 0)", format_p_value(r.get("p"))],
            ["Observed agreement (Pa)", _fmt(r.get("pa"))],
            ["Chance agreement (Pe)", _fmt(r.get("pe"))],
            ["Gwet's AC1 (comparison)", _fmt(r.get("ac1"))],
            ["Weighting", str(r.get("weights", "quadratic"))],
            ["Subjects / raters", f"{n_sub} / {n_rat}"],
        ]
        blocks = [
            table(
                "Gwet's AC2 (weighted agreement)",
                [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
                rows,
                footnote="AC2 uses Gwet's weighted chance agreement "
                         "Pe = T_w/(q(q−1)) Σ π_k (1−π_k), T_w = sum of the weights; "
                         "SE/CI from a subject-level bootstrap.",
            ),
            info("AC2 is a weighted ordinal agreement coefficient that is "
                 "robust to the high-agreement / prevalence paradox that "
                 "inflates kappa's chance correction."),
        ]
        steps = [
            step(1, "Weighted observed agreement",
                 r"P_a = \frac{1}{n}\sum_i \frac{1}{r(r-1)}\sum_{j\ne l} "
                 r"w(c_{ij}, c_{il})",
                 subresult=f"Pa = {_fmt(r.get('pa'))}"),
            step(2, "Gwet chance agreement",
                 r"P_e = \frac{T_w}{q(q-1)}\sum_k \pi_k (1 - \pi_k)",
                 subresult=f"Pe = {_fmt(r.get('pe'))}"),
            step(3, "AC2",
                 r"AC_2 = \frac{P_a - P_e}{1 - P_e}",
                 subresult=f"AC2 = {_fmt(r.get('coeff'))}; "
                           f"{_ci(r.get('ci_low'), r.get('ci_high'))}"),
        ]
        return result(f"r_{action}", title, blocks, steps=steps)

    if action == "icc_average":
        forms = r.get("icc") or []
        rows = []
        for f in forms:
            rows.append([
                str(f.get("label", "")),
                _fmt(f.get("value")),
                _ci(f.get("ci_low"), f.get("ci_high")),
                format_p_value(f.get("p")),
            ])
        blocks = [
            table(
                "Average-measures ICC forms",
                [{"name": "Form", "type": "str"},
                 {"name": "ICC", "type": "float", "format": ".3f"},
                 {"name": f"{pct} CI", "type": "str"},
                 {"name": "p", "type": "str"}],
                rows,
                footnote="ICC(1,k) one-way random; ICC(2,k) two-way random "
                         "(absolute agreement); ICC(3,k) two-way mixed "
                         "(consistency).",
            ),
        ]
        psych = r.get("psych") or []
        if psych:
            blocks.append(table(
                "psych::ICC cross-check",
                [{"name": "Type", "type": "str"},
                 {"name": "ICC", "type": "float", "format": ".3f"},
                 {"name": f"{pct} CI", "type": "str"},
                 {"name": "p", "type": "str"}],
                [[str(p.get("type", "")), _fmt(p.get("value")),
                  _ci(p.get("ci_low"), p.get("ci_high")),
                  format_p_value(p.get("p"))] for p in psych],
            ))
        primary = forms[1] if len(forms) > 1 else (forms[0] if forms else {})
        val = primary.get("value")
        blocks.append(
            success(f"ICC(2,k) = {_fmt(val)} — "
                    f"{_ci(primary.get('ci_low'), primary.get('ci_high'))} "
                    f"({pct} CI).")
            if val is not None else
            warning("ICC could not be computed for the selected raters."))
        steps = [
            step(1, "Variance components",
                 r"ICC = \frac{\sigma^2_{between}}{\sigma^2_{between} + "
                 r"\sigma^2_{error}}",
                 subresult=f"{n_sub} subjects × {n_rat} raters"),
            step(2, "Average-measures ICC",
                 r"ICC(k) = \frac{MS_B - MS_E}{MS_B + (k-1)MS_E}",
                 subresult="k = number of raters"),
            step(3, "Forms reported",
                 subresult="ICC(1,k), ICC(2,k), ICC(3,k) with 95% CIs"),
        ]
        return result(f"r_{action}", title, blocks, steps=steps)

    return result(
        f"r_{action}", title,
        [warning(f"No builder implemented for '{action}'.")],
        steps=[step(1, "No-op", subresult="unknown action")],
    )


# ── Python-only: Bland-Altman LoA with proportional-bias test ───────────────

def _loa_trend_run(df, dataset_id=None, **params) -> dict:
    from scipy.stats import norm as _norm
    from scipy.stats import t as _t

    c1 = params.get("method1")
    c2 = params.get("method2")
    if not c1 or not c2 or c1 not in df.columns or c2 not in df.columns:
        return error_result("loa_trend", "Select two numeric method columns.")

    a = pd.to_numeric(df[c1], errors="coerce")
    b = pd.to_numeric(df[c2], errors="coerce")
    mask = a.notna() & b.notna()
    a = a[mask].to_numpy(dtype=float)
    b = b[mask].to_numpy(dtype=float)
    n = int(a.size)
    if n < 4:
        return error_result("loa_trend",
                            "Need at least 4 paired observations for the bias regression.")

    conf = float(params.get("conf") or 0.95)
    if not (0.5 < conf < 0.999):
        conf = 0.95
    z = float(_norm.ppf(1 - (1 - conf) / 2))

    diff = a - b
    avg = (a + b) / 2.0
    bias = float(diff.mean())
    sd_diff = float(diff.std(ddof=1))

    loa_low = bias - z * sd_diff
    loa_high = bias + z * sd_diff

    # Proportional-bias regression: difference ~ average.
    slope, intercept = (float(v) for v in np.polyfit(avg, diff, 1))
    resid = diff - (intercept + slope * avg)
    dof = n - 2
    mse = float((resid ** 2).sum() / dof)
    sxx = float(((avg - avg.mean()) ** 2).sum())
    se_slope = float(np.sqrt(mse / sxx)) if sxx > 0 else float("nan")
    if se_slope and np.isfinite(se_slope) and se_slope > 0:
        t_val = slope / se_slope
        p_slope = float(2 * _t.sf(abs(t_val), dof))
    else:
        t_val = float("nan")
        p_slope = float("nan")
    proportional = bool(np.isfinite(p_slope) and p_slope < 0.05)
    sd_resid = float(np.sqrt(mse))

    # Regression-based LoA at the low / mean / high of the averages.
    xs = sorted({float(avg.min()), float(avg.mean()), float(avg.max())})
    reg_rows = []
    for x in xs:
        pred = intercept + slope * x
        reg_rows.append([
            num(x, ".4g"), num(pred, ".4g"),
            ci(pred - z * sd_resid, pred + z * sd_resid, ".4g"),
        ])

    rows = [
        ["n (paired)", str(n)],
        ["Bias (mean difference)", num(bias, ".4g")],
        ["SD of differences", num(sd_diff, ".4g")],
        [f"Classical {100 * conf:.0f}% LoA", ci(loa_low, loa_high, ".4g")],
        ["Regression slope (diff ~ avg)", num(slope, ".4g")],
        ["Regression intercept", num(intercept, ".4g")],
        ["Slope p-value", format_p_value(p_slope)],
        ["Proportional bias", "Present" if proportional else "Not detected"],
        ["Residual SD (regression)", num(sd_resid, ".4g")],
    ]
    blocks = [
        table(
            "Bland–Altman limits of agreement",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="Difference = method 1 − method 2; average = "
                     "(method 1 + method 2) / 2.",
        ),
        table(
            "Regression-based limits of agreement",
            [{"name": "Average", "type": "str"},
             {"name": "Bias at x", "type": "str"},
             {"name": f"{100 * conf:.0f}% LoA at x", "type": "str"}],
            reg_rows,
            footnote="LoA around the fitted bias line; used when the slope is "
                     "significant.",
        ),
        (warning("**Proportional bias present** — the difference depends on the "
                 f"magnitude of the measurement (slope = {slope:.4g}, "
                 f"{format_p_value(p_slope)}). Use the regression-based LoA "
                 "rather than the constant classical LoA.")
         if proportional else
         success("No proportional bias detected — the difference is constant "
                 "across the measurement range; the classical LoA apply "
                 f"(slope {format_p_value(p_slope)}).")),
    ]

    steps = [
        step(1, "Difference and average",
             r"d_i = x_i - y_i, \quad \bar{m}_i = \frac{x_i + y_i}{2}",
             subresult=f"n = {n}"),
        step(2, "Bias and limits of agreement",
             r"\bar{d} \pm z_{1-\alpha/2}\, s_d",
             subresult=f"bias = {bias:.4g}, SD = {sd_diff:.4g}, "
                       f"LoA = [{loa_low:.4g}, {loa_high:.4g}]"),
        step(3, "Proportional-bias test",
             r"d_i = a + b\,\bar{m}_i + \varepsilon_i",
             subresult=f"slope = {slope:.4g}, {format_p_value(p_slope)} → "
                       f"{'proportional bias' if proportional else 'no proportional bias'}"),
        step(4, "Regression-based LoA",
             r"\hat{a} + \hat{b}\,x \pm z_{1-\alpha/2}\, s_{resid}",
             subresult="; ".join(f"x={x:.4g}: "
                                 f"[{intercept + slope * x - z * sd_resid:.4g}, "
                                 f"{intercept + slope * x + z * sd_resid:.4g}]"
                                 for x in xs)),
    ]
    return result("loa_trend", "Bland–Altman Limits of Agreement (Proportional Bias)",
                  blocks, dataset_id=dataset_id, steps=steps)


# ── registry specs ──────────────────────────────────────────────────────────

SPECS: list[dict[str, Any]] = [
    {
        "action": "brennan_prediger", "name": "Brennan–Prediger Coefficient",
        "group": "Reliability & Agreement", "category": "Agreement",
        "sub": "Agreement",
        "roles": [_role("raters", "Rater columns (2 or more)")],
        "multi": ["raters"],
        "options": [
            _sel("weights", "Weighting", "unweighted", _WEIGHT_OPTS),
            _num("conflev", "Confidence level", 0.95, 0.8, 0.99, 0.01),
        ],
        "builder": assemble,
    },
    {
        "action": "bangdiwala_b", "name": "Bangdiwala's B (Agreement Chart)",
        "group": "Reliability & Agreement", "category": "Agreement",
        "sub": "Agreement",
        "roles": [_role("raters", "Rater columns (2 or more)")],
        "multi": ["raters"],
        "options": [
            _num("conflev", "Confidence level", 0.95, 0.8, 0.99, 0.01),
        ],
        "builder": assemble,
    },
    {
        "action": "gwet_ac2", "name": "Gwet's AC2 (Weighted Agreement)",
        "group": "Reliability & Agreement", "category": "Agreement",
        "sub": "Agreement",
        "roles": [_role("raters", "Rater columns (2 or more)")],
        "multi": ["raters"],
        "options": [
            _sel("weights", "Ordinal weighting", "quadratic",
                 [("quadratic", "Quadratic"), ("linear", "Linear")]),
            _num("conflev", "Confidence level", 0.95, 0.8, 0.99, 0.01),
            _num("n_boot", "Bootstrap resamples", 2000, 100, 10000, 100),
        ],
        "builder": assemble,
    },
    {
        "action": "icc_average", "name": "ICC — Average-Measures Reliability",
        "group": "Reliability & Agreement", "category": "Reliability",
        "sub": "Reliability",
        "roles": [_role("raters", "Rater columns (2 or more)")],
        "multi": ["raters"],
        "options": [
            _num("conflev", "Confidence level", 0.95, 0.8, 0.99, 0.01),
        ],
        "builder": assemble,
    },
]

PY_SPECS: list[dict[str, Any]] = [
    {
        "id": "loa_trend",
        "name": "Bland–Altman Limits of Agreement (Proportional Bias)",
        "group": "Reliability & Agreement", "category": "Reliability",
        "sub": "Reliability", "kind": "dataset",
        "roles": [_role("method1", "Method 1 (measurement)"),
                  _role("method2", "Method 2 (measurement)")],
        "options": [
            _num("conf", "Confidence level", 0.95, 0.8, 0.99, 0.01),
        ],
        "run": _loa_trend_run,
    },
]
