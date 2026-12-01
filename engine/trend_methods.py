"""Trend / time-series / circular analyses (R-backed).

Monotonic-trend and homogeneity tests via ``trend`` (seasonal Mann-Kendall,
Theil-Sen slope, Buishand range, SNHT) and ``tseries`` (Phillips-Perron unit
root), plus circular-uniformity tests via ``circular`` (Rayleigh, Watson's U²).
See ``engine/r_scripts/trend.R``; registered declaratively through
``r_registry_extra``.
"""

from __future__ import annotations

import re
from typing import Any

from results import error_result, format_p_value, info, result, step, success, table, warning, num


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


def _sel(name: str, label: str, default: str, options: list[dict]) -> dict:
    return {
        "name": name, "label": label, "kind": "select",
        "default": default, "options": options,
    }


GROUP = "Advanced / Specialized"
CATEGORY = "Time Series"
SUB = "Time Series"

_TITLES = {
    "seasonal_mann_kendall": "Seasonal Mann-Kendall Trend Test",
    "theil_sen": "Theil-Sen Slope Estimate",
    "phillips_perron": "Phillips-Perron Unit-Root Test",
    "buishand": "Buishand Range Homogeneity Test",
    "snht": "Standard Normal Homogeneity Test (SNHT)",
    "rayleigh_test": "Rayleigh Test of Circular Uniformity",
    "watson_u2": "Watson's U² Test of Circular Uniformity",
}


def _fmt(x, fmt: str = "{:.4g}") -> str:
    m = re.fullmatch(r"\{:([^{}]+)\}", fmt)
    if m:
        return num(x, m.group(1))
    try:
        return fmt.format(float(x))
    except (TypeError, ValueError):
        return "—"


def _steps_note(n, extra: str = "") -> str:
    tail = f"; {extra}" if extra else ""
    return f"n = {n}{tail}"


# ── per-action builders ─────────────────────────────────────────────────────

def _seasonal_mk(action: str, r: dict, params: dict) -> dict:
    p = r.get("p_value")
    slope = r.get("sen_slope")
    sig = p is not None and float(p) < 0.05
    rows = [
        ["Seasonal S statistic", _fmt(r.get("s"))],
        ["Var(S)", _fmt(r.get("var_s"))],
        ["Z (normal approximation)", _fmt(r.get("statistic"))],
        ["p-value", format_p_value(p)],
        ["Seasonal Sen slope", _fmt(slope)],
        ["Series length (n)", str(r.get("n"))],
        ["Seasonal frequency", str(r.get("frequency"))],
    ]
    blocks = [
        table(
            "Seasonal Mann-Kendall (Hirsch-Slack) test",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="S and Var(S) are summed over the seasonal blocks of the "
                     "series; Z applies a continuity correction.",
        ),
    ]
    direction = "increasing" if (slope or 0) > 0 else "decreasing"
    verdict = (
        f"**Significant seasonal trend** ({direction}) — the null of no monotonic "
        f"trend within seasons is rejected, {format_p_value(p)}."
        if sig else
        f"**No significant seasonal trend** — {format_p_value(p)}; the seasonal "
        "series is consistent with no monotonic trend."
    )
    blocks.append(success(verdict) if sig else warning(verdict))

    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{no monotonic trend within any season} \quad\text{vs}\quad H_1: \text{trend in some season}"),
        step(2, "Seasonal statistic",
             r"S = \sum_{g=1}^{\omega} S_g, \qquad \mathrm{Var}(S) = \sum_{g=1}^{\omega} \mathrm{Var}(S_g)",
             subresult=f"S = {_fmt(r.get('s'))}, Var(S) = {_fmt(r.get('var_s'))}"),
        step(3, "Normal approximation with continuity correction",
             r"Z = \frac{S - \mathrm{sgn}(S)}{\sqrt{\mathrm{Var}(S)}}",
             subresult=f"Z = {_fmt(r.get('statistic'))}, {format_p_value(p)}"),
        step(4, "Seasonal Sen slope",
             subresult=f"β̂ = {_fmt(slope)}"),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def _theil_sen(action: str, r: dict, params: dict) -> dict:
    cl = r.get("conf_level", 0.95)
    pct = f"{100 * float(cl):.0f}%"
    slope = r.get("slope")
    rows = [
        ["Sen's slope", _fmt(slope)],
        [f"{pct} CI", f"[{_fmt(r.get('ci_low'))}, {_fmt(r.get('ci_high'))}]"],
        ["z statistic", _fmt(r.get("statistic"))],
        ["p-value", format_p_value(r.get("p_value"))],
        ["n", str(r.get("n"))],
    ]
    blocks = [
        table(
            "Theil-Sen slope estimate",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="The slope is the median of all pairwise slopes; the CI is "
                     "the distribution-free Sen interval.",
        ),
    ]
    p = r.get("p_value")
    sig = p is not None and float(p) < 0.05
    direction = "increasing" if (slope or 0) > 0 else "decreasing"
    verdict = (
        f"**Significant monotonic trend** ({direction}) — the median pairwise slope "
        f"is {_fmt(slope)} per step, {format_p_value(p)}."
        if sig else
        f"**No significant trend** — the slope {_fmt(slope)} is not distinguishable "
        f"from zero, {format_p_value(p)}."
    )
    blocks.append(success(verdict) if sig else warning(verdict))

    steps = [
        step(1, "Pairwise slopes",
             r"\hat{\beta} = \mathrm{median}_{i<j}\left(\frac{x_j - x_i}{j - i}\right)",
             subresult=f"β̂ = {_fmt(slope)}"),
        step(2, f"{pct} confidence interval",
             subresult=f"[{_fmt(r.get('ci_low'))}, {_fmt(r.get('ci_high'))}]"),
        step(3, "Mann-Kendall significance of the slope",
             subresult=f"z = {_fmt(r.get('statistic'))}, {format_p_value(p)}"),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def _phillips_perron(action: str, r: dict, params: dict) -> dict:
    p = r.get("p_value")
    stationary = p is not None and float(p) < 0.05
    ttype = str(r.get("type", "Z(alpha)"))
    bound = r.get("p_bound") or ""
    p_txt = ("p ≤ 0.01 (beyond the table)" if bound == "below" else
             "p ≥ 0.99 (beyond the table)" if bound == "above" else format_p_value(p))
    rows = [
        ["Statistic type", ttype],
        ["PP statistic", _fmt(r.get("statistic"))],
        ["Truncation lag", str(r.get("lag"))],
        ["p-value", p_txt],
        ["n", str(r.get("n"))],
    ]
    blocks = [
        table(
            "Phillips-Perron unit-root test",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="The null hypothesis is that the series contains a unit root "
                     "(is non-stationary). p is interpolated in the Dickey–Fuller table "
                     "(Banerjee et al. 1993), which spans 0.01 to 0.99 (coarsely between 0.10 and 0.90).",
        ),
    ]
    verdict = (
        f"**Reject the unit root** — the series is stationary, {p_txt}."
        if stationary else
        f"**Fail to reject the unit root** — evidence of non-stationarity, "
        f"{p_txt}. Consider differencing before modelling."
    )
    blocks.append(success(verdict) if stationary else warning(verdict))

    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{the series has a unit root (non-stationary)} \quad\text{vs}\quad H_1: \text{stationary}"),
        step(2, "Test statistic",
             r"\text{PP} = Z(\alpha) \text{ or } Z(t_\alpha) \text{ on } y_t = \alpha + \rho y_{t-1} + \varepsilon_t",
             subresult=f"{ttype} = {_fmt(r.get('statistic'))}, lag = {r.get('lag')}"),
        step(3, "Decision",
             subresult=f"{format_p_value(p)} → {'stationary' if stationary else 'unit root not rejected'}"),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def _homogeneity(action: str, r: dict, params: dict, stat_label: str, stat_formula: str) -> dict:
    p = r.get("p_value")
    change = p is not None and float(p) < 0.05
    m = r.get("n_boot")
    # A Monte-Carlo p of 0 only says p < 1/M.
    p_txt = (f"p < {1 / float(m):.2g} (no simulated series as extreme)"
             if p is not None and float(p) == 0 and m else format_p_value(p))
    rows = [
        [stat_label, _fmt(r.get("statistic"))],
        ["p-value", p_txt],
        ["Probable change point (K)", str(r.get("change_point"))],
        ["n", str(r.get("n"))],
        ["Bootstrap replicates (M)", str(r.get("n_boot"))],
    ]
    blocks = [
        table(
            f"{_TITLES[action]} — result",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="The null hypothesis is homogeneity (no change point); the "
                     "p-value is obtained by Monte-Carlo simulation.",
        ),
    ]
    verdict = (
        f"**Reject homogeneity** — a change point is indicated near position "
        f"{r.get('change_point')}, {p_txt}."
        if change else
        f"**No significant change point** — the series is consistent with "
        f"homogeneity, {p_txt}."
    )
    blocks.append(warning(verdict) if change else success(verdict))

    steps = [
        step(1, "Hypotheses",
             r"H_0: \text{the series is homogeneous} \quad\text{vs}\quad H_1: \text{a change point exists}"),
        step(2, "Test statistic",
             stat_formula,
             subresult=f"{stat_label} = {_fmt(r.get('statistic'))}"),
        step(3, "Monte-Carlo p-value and change point",
             subresult=f"{p_txt}, K = {r.get('change_point')}"),
    ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


def _buishand(action: str, r: dict, params: dict) -> dict:
    return _homogeneity(
        action, r, params,
        "R/√n",
        r"\frac{R}{\sqrt{n}} = \frac{\max_k S_k - \min_k S_k}{s\sqrt{n}},\quad S_k = \sum_{i=1}^{k}(x_i - \bar{x})",
    )


def _snht(action: str, r: dict, params: dict) -> dict:
    return _homogeneity(
        action, r, params,
        "T (max SNHT)",
        r"T = \max_{1 \le k < n} \left[ k\,\bar{z}_1^2 + (n-k)\,\bar{z}_2^2 \right]",
    )


def _circular(action: str, r: dict, params: dict) -> dict:
    p = r.get("p_value")
    band = r.get("p_band")
    units = str(r.get("units", "degrees"))
    if action == "watson_u2":
        rows = [
            ["Watson's U²", _fmt(r.get("statistic"))],
            ["p-value (band)", str(band)],
            ["n", str(r.get("n"))],
            ["Units", units],
        ]
        sig = isinstance(band, str) and (
            band.startswith("<") or band.startswith("0.01") or band.startswith("0.025")
        )
        p_text = f"p {band}"
    else:
        rows = [
            ["Rayleigh R", _fmt(r.get("statistic"))],
            ["p-value", format_p_value(p)],
            ["n", str(r.get("n"))],
            ["Units", units],
        ]
        sig = p is not None and float(p) < 0.05
        p_text = format_p_value(p)
    blocks = [
        table(
            f"{_TITLES[action]} — result",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="The null hypothesis is a uniform (isotropic) circular "
                     "distribution; rejection implies a preferred direction.",
        ),
    ]
    verdict = (
        f"**Non-uniform** — the angles cluster around a preferred direction, {p_text}."
        if sig else
        f"**Consistent with uniformity** — no preferred direction detected, {p_text}."
    )
    blocks.append(success(verdict) if sig else warning(verdict))

    if action == "watson_u2":
        steps = [
            step(1, "Hypotheses",
                 r"H_0: \text{the angles are uniformly distributed on the circle}"),
            step(2, "Watson's U² statistic",
                 r"U^2 = \sum_{i=1}^{n}\left( F_n(\theta_i) - F(\theta_i) - \bar{F} \right)^2 + \frac{1}{12n}",
                 subresult=f"U² = {_fmt(r.get('statistic'))}, n = {r.get('n')}"),
            step(3, "Decision (Stephens critical values)",
                 subresult=f"p {band} (units: {units})"),
        ]
    else:
        steps = [
            step(1, "Hypotheses",
                 r"H_0: \text{the angles are uniformly distributed on the circle}"),
            step(2, "Rayleigh statistic",
                 r"\bar{R} = \frac{1}{n}\sqrt{\left(\sum \cos\theta_i\right)^2 + \left(\sum \sin\theta_i\right)^2}",
                 subresult=f"R = {_fmt(r.get('statistic'))}, n = {r.get('n')}"),
            step(3, "Significance",
                 r"p \approx \exp\left(\sqrt{1 + 4n\bar{R}^2} - (1 + 2n\bar{R}^2)\right)",
                 subresult=f"{format_p_value(p)} (units: {units})"),
        ]
    return result(f"r_{action}", _TITLES[action], blocks, steps=steps)


_BUILDERS = {
    "seasonal_mann_kendall": _seasonal_mk,
    "theil_sen": _theil_sen,
    "phillips_perron": _phillips_perron,
    "buishand": _buishand,
    "snht": _snht,
    "rayleigh_test": _circular,
    "watson_u2": _circular,
}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    builder = _BUILDERS.get(action)
    if builder is None:
        return error_result(f"r_{action}", f"Unknown trend action: {action}")
    return builder(action, r, params)


SPECS: list[dict[str, Any]] = [
    {
        "action": "seasonal_mann_kendall", "name": _TITLES["seasonal_mann_kendall"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Series (ordered values)")],
        "options": [_num("frequency", "Seasonal frequency (periods per cycle)", 12, 2, None, 1)],
        "builder": assemble,
    },
    {
        "action": "theil_sen", "name": _TITLES["theil_sen"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Series (ordered values)")],
        "options": [_num("conf_level", "Confidence level", 0.95, 0.5, 0.999, 0.01)],
        "builder": assemble,
    },
    {
        "action": "phillips_perron", "name": _TITLES["phillips_perron"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Series (ordered values)")],
        "options": [_sel("type", "Test statistic", "Z(alpha)", [
            {"value": "Z(alpha)", "label": "Z(α) (default)"},
            {"value": "Z(t_alpha)", "label": "Z(t_α)"},
        ])],
        "builder": assemble,
    },
    {
        "action": "buishand", "name": _TITLES["buishand"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Series (ordered values)")],
        "options": [_num("n_boot", "Bootstrap replicates (M)", 20000, 100, 100000, 100)],
        "builder": assemble,
    },
    {
        "action": "snht", "name": _TITLES["snht"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Series (ordered values)")],
        "options": [_num("n_boot", "Bootstrap replicates (M)", 20000, 100, 100000, 100)],
        "builder": assemble,
    },
    {
        "action": "rayleigh_test", "name": _TITLES["rayleigh_test"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Angles")],
        "options": [_sel("units", "Angle units", "degrees", [
            {"value": "degrees", "label": "Degrees"},
            {"value": "radians", "label": "Radians"},
        ])],
        "builder": assemble,
    },
    {
        "action": "watson_u2", "name": _TITLES["watson_u2"],
        "group": GROUP, "category": CATEGORY, "sub": SUB,
        "roles": [_role("x", "Angles")],
        "options": [_sel("units", "Angle units", "degrees", [
            {"value": "degrees", "label": "Degrees"},
            {"value": "radians", "label": "Radians"},
        ])],
        "builder": assemble,
    },
]
