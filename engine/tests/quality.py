"""Statistical process control (SPC) and process capability.

Pure functions ``df, dataset_id, roles, options, **_ -> result(...)`` with
step-by-step derivations. Python-only (numpy/scipy/plotly); see
``engine/quality_methods.py`` for constants, run rules, and figure builders.
"""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from quality_methods import (
    A2, B3, B4, D3, D4, RULE_LABELS, capability_figure, clamp_n,
    contour_figure, control_chart_figure, c4, d2, detect_runs, detect_runs_std,
    effects_figure, gage_components_figure, pareto_figure, surface_figure,
)
from results import figure, format_p_value, info, result, step, success, table, warning, num


# ── helpers ──────────────────────────────────────────────────────────────────
def _series(df, col):
    if col not in df.columns:
        raise ValueError(f"Column not found: {col}")
    x = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
    if len(x) < 2:
        raise ValueError(f"Column '{col}' needs at least 2 numeric values.")
    return x


def _subgroups(df, measure, subgroup_col=None, size=None):
    """Return a list of numeric subgroups (equal-length where possible)."""
    if subgroup_col and subgroup_col in df.columns:
        sub = df[[measure, subgroup_col]].dropna()
        groups = [g[measure].to_numpy(dtype=float)
                  for _, g in sub.groupby(subgroup_col, sort=False)]
        groups = [g for g in groups if len(g) >= 2]
        if len(groups) < 2:
            raise ValueError("Need at least 2 subgroups with >= 2 points.")
        return groups
    x = _series(df, measure)
    if size and int(size) >= 2:
        n = int(size)
        k = len(x) // n
        if k < 2:
            raise ValueError(f"Not enough data for subgroup size {n}.")
        return [x[i * n:(i + 1) * n] for i in range(k)]
    raise ValueError("Provide a subgroup column or a constant subgroup size (>= 2).")


def _violation_table(violations):
    if not violations:
        return None
    rows = [[v["rule"], v["label"], ", ".join(str(i) for i in v["indices"])]
            for v in violations]
    return table("Run-rule violations", [
        {"name": "Rule", "type": "int"},
        {"name": "Description", "type": "str"},
        {"name": "Points", "type": "str"},
    ], rows, footnote="Western Electric / Nelson rules.")


def _rules_from(param):
    if param is False:
        return []
    if param is True or param in (None, "", "all", "All"):
        return None
    if isinstance(param, (list, tuple)):
        return [int(x) for x in param] or None
    return None


# ── X̄-R chart ────────────────────────────────────────────────────────────────
def quality_xbar_r(df, dataset_id, measure, subgroup=None, subgroup_size=5,
                   lsl=None, usl=None, target=None, rules=None, alpha=0.05, **_):
    groups = _subgroups(df, measure, subgroup, subgroup_size)
    sizes = np.array([len(g) for g in groups])
    n = int(np.median(sizes))
    n_c = clamp_n(n)
    xbar = np.array([g.mean() for g in groups])
    rng = np.array([g.max() - g.min() for g in groups])
    xbarbar = float(xbar.mean())
    rbar = float(rng.mean())
    sigma = rbar / d2[n_c]
    uniform = int(sizes.min()) == int(sizes.max())

    if uniform:
        a2, d3, d4 = A2[n_c], D3[n_c], D4[n_c]
        x_ucl, x_lcl = xbarbar + a2 * rbar, xbarbar - a2 * rbar
        r_ucl, r_lcl = d4 * rbar, d3 * rbar
        x_ucl_s = x_lcl_s = r_ucl_s = r_lcl_s = None
        size_note = f"Subgroup size n = {n} ({len(groups)} subgroups)"
        x_lim_txt = f"{x_ucl:.4f}", f"{x_lcl:.4f}"
        r_lim_txt = f"{r_ucl:.4f}", f"{r_lcl:.4f}"
        x_ucl_rep, x_lcl_rep, r_ucl_rep, r_lcl_rep = x_ucl, x_lcl, r_ucl, r_lcl
    else:
        a2_i = np.array([A2[clamp_n(int(s))] for s in sizes])
        d3_i = np.array([D3[clamp_n(int(s))] for s in sizes])
        d4_i = np.array([D4[clamp_n(int(s))] for s in sizes])
        x_ucl_s = xbarbar + a2_i * rbar
        x_lcl_s = xbarbar - a2_i * rbar
        r_ucl_s = d4_i * rbar
        r_lcl_s = d3_i * rbar
        a2 = float(a2_i.mean())
        x_ucl = x_lcl = r_ucl = r_lcl = float("nan")
        x_ucl_rep, x_lcl_rep = float(x_ucl_s.mean()), float(x_lcl_s.mean())
        r_ucl_rep, r_lcl_rep = float(r_ucl_s.mean()), float(r_lcl_s.mean())
        size_note = (f"Varying subgroup sizes ({int(sizes.min())}–{int(sizes.max())}); "
                     f"limits computed per subgroup")
        x_lim_txt = f"{x_ucl_rep:.4f} (avg)", f"{x_lcl_rep:.4f} (avg)"
        r_lim_txt = f"{r_ucl_rep:.4f} (avg)", f"{r_lcl_rep:.4f} (avg)"

    sigma_x = float((np.mean(a2_i) if not uniform else a2) * rbar / 3)
    viol = detect_runs(xbar, sigma_x, xbarbar, _rules_from(rules))

    blocks = [
        table("X̄-R chart limits", [
            {"name": "Chart", "type": "str"},
            {"name": "Center", "type": "str"},
            {"name": "UCL", "type": "str"},
            {"name": "LCL", "type": "str"},
        ], [
            ["X̄", num(xbarbar, ".4f"), x_lim_txt[0], x_lim_txt[1]],
            ["R", num(rbar, ".4f"), r_lim_txt[0], r_lim_txt[1]],
        ], footnote=f"{size_note}; σ̂ = R̄/d₂ = {sigma:.4f}."),
        figure("X̄ chart", control_chart_figure(
            xbar, xbarbar, x_ucl, x_lcl, title="X̄ chart (subgroup means)",
            ylabel=measure, sigma=sigma_x, violations=viol,
            series_name="Subgroup mean", ucl_series=x_ucl_s, lcl_series=x_lcl_s)),
        figure("R chart", control_chart_figure(
            rng, rbar, r_ucl, r_lcl, title="R chart (subgroup ranges)",
            ylabel="Range", series_name="Range", ucl_series=r_ucl_s,
            lcl_series=r_lcl_s)),
    ]
    if viol:
        blocks.append(warning(f"{len(viol)} run-rule violation(s) detected."))
    else:
        blocks.append(success("Process appears in control (no rule violations)."))
    vt = _violation_table(viol)
    if vt:
        blocks.append(vt)

    steps = [
        step(1, "Subgroup statistics",
             subresult=f"{len(groups)} subgroups, n = {n}."),
        step(2, "Grand mean and mean range",
             rf"\bar{{\bar{{X}}}} = {xbarbar:.4f}, \quad \bar{{R}} = {rbar:.4f}"),
        step(3, "X̄ chart limits",
             rf"UCL = \bar{{\bar{{X}}}} + A_2 \bar{{R}} = {x_ucl_rep:.4f}, \quad "
             rf"LCL = \bar{{\bar{{X}}}} - A_2 \bar{{R}} = {x_lcl_rep:.4f} \quad (A_2 = {a2:.3f})"),
        step(4, "R chart limits",
             rf"UCL = D_4 \bar{{R}} = {r_ucl_rep:.4f}, \quad LCL = D_3 \bar{{R}} = {r_lcl_rep:.4f}"),
        step(5, "Estimate process σ",
             rf"\hat{{\sigma}} = \bar{{R}} / d_2 = {sigma:.4f}"),
        step(6, "Run rules",
             subresult=f"{len(viol)} violation(s) of the Western Electric / Nelson rules."),
    ]
    return result("quality_xbar_r", "X̄-R Control Chart", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── X̄-S chart ────────────────────────────────────────────────────────────────
def quality_xbar_s(df, dataset_id, measure, subgroup=None, subgroup_size=5,
                   lsl=None, usl=None, target=None, rules=None, alpha=0.05, **_):
    groups = _subgroups(df, measure, subgroup, subgroup_size)
    n = int(np.median([len(g) for g in groups]))
    n_c = clamp_n(n)
    xbar = np.array([g.mean() for g in groups])
    s = np.array([g.std(ddof=1) for g in groups])
    xbarbar = float(xbar.mean())
    sbar = float(s.mean())
    a3 = 3.0 / (c4[n_c] * np.sqrt(n_c))
    b3, b4 = B3[n_c], B4[n_c]
    x_ucl, x_lcl = xbarbar + a3 * sbar, xbarbar - a3 * sbar
    s_ucl, s_lcl = b4 * sbar, b3 * sbar
    sigma = sbar / c4[n_c]
    sigma_x = a3 * sbar / 3
    viol = detect_runs(xbar, sigma_x, xbarbar, _rules_from(rules))

    blocks = [
        table("X̄-S chart limits", [
            {"name": "Chart", "type": "str"},
            {"name": "Center", "type": "str"},
            {"name": "UCL", "type": "str"},
            {"name": "LCL", "type": "str"},
        ], [
            ["X̄", num(xbarbar, ".4f"), num(x_ucl, ".4f"), num(x_lcl, ".4f")],
            ["S", num(sbar, ".4f"), num(s_ucl, ".4f"), num(s_lcl, ".4f")],
        ], footnote=(f"Subgroup size n = {n} ({len(groups)} subgroups); "
                     f"σ̂ = S̄/c₄ = {sigma:.4f}.")),
        figure("X̄ chart", control_chart_figure(
            xbar, xbarbar, x_ucl, x_lcl, title="X̄ chart (subgroup means)",
            ylabel=measure, sigma=sigma_x, violations=viol,
            series_name="Subgroup mean")),
        figure("S chart", control_chart_figure(
            s, sbar, s_ucl, s_lcl, title="S chart (subgroup SDs)",
            ylabel="Std. dev.", series_name="Subgroup SD")),
    ]
    if viol:
        blocks.append(warning(f"{len(viol)} run-rule violation(s) detected."))
    else:
        blocks.append(success("Process appears in control (no rule violations)."))
    vt = _violation_table(viol)
    if vt:
        blocks.append(vt)

    steps = [
        step(1, "Subgroup means and SDs",
             subresult=f"{len(groups)} subgroups, n = {n}."),
        step(2, "Grand mean and mean SD",
             rf"\bar{{\bar{{X}}}} = {xbarbar:.4f}, \quad \bar{{S}} = {sbar:.4f}"),
        step(3, "X̄ chart limits",
             rf"UCL = \bar{{\bar{{X}}}} + A_3 \bar{{S}} = {x_ucl:.4f}, \quad "
             rf"LCL = {x_lcl:.4f} \quad (A_3 = {a3:.4f})"),
        step(4, "S chart limits",
             rf"UCL = B_4 \bar{{S}} = {s_ucl:.4f}, \quad LCL = B_3 \bar{{S}} = {s_lcl:.4f}"),
        step(5, "Estimate process σ",
             rf"\hat{{\sigma}} = \bar{{S}} / c_4 = {sigma:.4f}"),
    ]
    return result("quality_xbar_s", "X̄-S Control Chart", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── I-MR chart ───────────────────────────────────────────────────────────────
def quality_imr(df, dataset_id, measure, lsl=None, usl=None, target=None,
                rules=None, alpha=0.05, **_):
    x = _series(df, measure)
    if len(x) < 5:
        raise ValueError("I-MR needs at least 5 observations.")
    mr = np.abs(np.diff(x))
    mrbar = float(mr.mean())
    xbar = float(x.mean())
    sigma = mrbar / d2[2]
    ucl, lcl = xbar + 3 * sigma, xbar - 3 * sigma
    mr_ucl = D4[2] * mrbar
    viol = detect_runs(x, sigma, xbar, _rules_from(rules))

    blocks = [
        table("I-MR chart limits", [
            {"name": "Chart", "type": "str"},
            {"name": "Center", "type": "str"},
            {"name": "UCL", "type": "str"},
            {"name": "LCL", "type": "str"},
        ], [
            ["Individuals", num(xbar, ".4f"), num(ucl, ".4f"), num(lcl, ".4f")],
            ["Moving range", num(mrbar, ".4f"), num(mr_ucl, ".4f"), "0"],
        ], footnote=(f"n = {len(x)}; σ̂ = MR̄/d₂ = {sigma:.4f} "
                     f"(E₂ = 2.66 gives the same I-chart limits).")),
        figure("I chart", control_chart_figure(
            x, xbar, ucl, lcl, title="Individuals chart", ylabel=measure,
            sigma=sigma, violations=viol, series_name="Individual value")),
        figure("MR chart", control_chart_figure(
            mr, mrbar, mr_ucl, 0.0, title="Moving range chart",
            ylabel="Moving range", xlabel="Observation", series_name="Moving range")),
    ]
    if viol:
        blocks.append(warning(f"{len(viol)} run-rule violation(s) detected."))
    else:
        blocks.append(success("Process appears in control (no rule violations)."))
    vt = _violation_table(viol)
    if vt:
        blocks.append(vt)

    steps = [
        step(1, "Individuals and moving ranges",
             subresult=f"{len(x)} observations, {len(mr)} moving ranges."),
        step(2, "Center lines",
             rf"\bar{{X}} = {xbar:.4f}, \quad \overline{{MR}} = {mrbar:.4f}"),
        step(3, "Estimate σ",
             rf"\hat{{\sigma}} = \overline{{MR}} / d_2 = {sigma:.4f}"),
        step(4, "I-chart limits",
             rf"\bar{{X}} \pm 3\hat{{\sigma}} = [{lcl:.4f},\, {ucl:.4f}]"),
        step(5, "MR-chart limits",
             rf"UCL = D_4 \overline{{MR}} = {mr_ucl:.4f}, \quad LCL = 0"),
    ]
    return result("quality_imr", "Individuals & Moving Range (I-MR) Chart",
                  blocks, dataset_id=dataset_id, steps=steps)


# ── attribute charts ─────────────────────────────────────────────────────────
def _attr_chart(kind, values, sizes, *, center, limits, sigma, rules, blocks, steps,
                sd_i=None):
    """Attribute chart. ``sd_i`` (per-subgroup sigma) draws limits that vary with
    the subgroup size and applies the run rules to standardised values."""
    if sd_i is not None and np.ptp(sd_i) > 1e-12 * max(1.0, float(np.max(sd_i))):
        sd_i = np.asarray(sd_i, dtype=float)
        viol = detect_runs_std((np.asarray(values, dtype=float) - center) / sd_i,
                               _rules_from(rules))
        fig = control_chart_figure(
            values, center, limits[0], limits[1], title=f"{kind} chart", ylabel=kind,
            sigma=None, violations=viol, ucl_series=center + 3 * sd_i,
            lcl_series=np.maximum(0.0, center - 3 * sd_i))
    else:
        viol = detect_runs(values, sigma, center, _rules_from(rules))
        fig = control_chart_figure(
            values, center, limits[0], limits[1], title=f"{kind} chart",
            ylabel=kind, sigma=sigma, violations=viol)
    blocks.append(figure(f"{kind} chart", fig))
    if viol:
        blocks.append(warning(f"{len(viol)} run-rule violation(s) detected."))
    else:
        blocks.append(success("Process appears in control (no rule violations)."))
    vt = _violation_table(viol)
    if vt:
        blocks.append(vt)


def quality_p_chart(df, dataset_id, defectives, size=None, size_col=None,
                    rules=None, alpha=0.05, **_):
    d = _series(df, defectives)
    if size_col and size_col in df.columns:
        n = pd.to_numeric(df[size_col], errors="coerce").dropna().to_numpy(dtype=float)[:len(d)]
    else:
        n = np.full(len(d), float(size) if size else float(len(d)))
    if np.any(n <= 0):
        raise ValueError("Subgroup sizes must be positive.")
    pbar = float(d.sum() / n.sum())
    ucl = pbar + 3 * np.sqrt(pbar * (1 - pbar) / n)
    lcl = np.maximum(0.0, pbar - 3 * np.sqrt(pbar * (1 - pbar) / n))
    p_i = d / n
    sigma = float(np.sqrt(pbar * (1 - pbar) / n.mean()))
    blocks = [
        table("p-chart", [{"name": "Metric", "type": "str"},
                          {"name": "Value", "type": "str"}], [
            ["Subgroups", f"{len(d)}"],
            ["Mean subgroup size", num(n.mean(), ".1f")],
            ["p̄ (center)", num(pbar, ".5f")],
            ["UCL (avg n)", num(ucl.mean(), ".5f")],
            ["LCL (avg n)", num(lcl.mean(), ".5f")],
        ], footnote="Limits vary with subgroup size."),
    ]
    _attr_chart("p", p_i, n, center=pbar, limits=(ucl.mean(), lcl.mean()),
                sigma=sigma, rules=rules, blocks=blocks, steps=None,
                sd_i=np.sqrt(pbar * (1 - pbar) / n))
    steps = [
        step(1, "Proportion defective per subgroup", subresult=f"p_i = d_i/n_i, k = {len(d)}"),
        step(2, "Center line",
             rf"\bar{{p}} = \frac{{\sum d_i}}{{\sum n_i}} = {pbar:.5f}"),
        step(3, "Control limits",
             rf"\bar{{p}} \pm 3\sqrt{{\frac{{\bar{{p}}(1-\bar{{p}})}}{{n_i}}}}"),
    ]
    return result("quality_p_chart", "p-Chart (Proportion Defective)", blocks,
                  dataset_id=dataset_id, steps=steps)


def quality_np_chart(df, dataset_id, defectives, size=None, rules=None, alpha=0.05, **_):
    d = _series(df, defectives)
    n = float(size) if size else None
    if not n:
        raise ValueError("np-chart requires a constant subgroup size (n).")
    pbar = float(d.mean() / n)
    npbar = float(d.mean())
    ucl = npbar + 3 * np.sqrt(npbar * (1 - pbar))
    lcl = max(0.0, npbar - 3 * np.sqrt(npbar * (1 - pbar)))
    sigma = float(np.sqrt(npbar * (1 - pbar)))
    blocks = [
        table("np-chart", [{"name": "Metric", "type": "str"},
                           {"name": "Value", "type": "str"}], [
            ["Constant n", num(n, ".0f")],
            ["n̄p (center)", num(npbar, ".4f")],
            ["UCL", num(ucl, ".4f")],
            ["LCL", num(lcl, ".4f")],
        ]),
    ]
    _attr_chart("np", d, None, center=npbar, limits=(ucl, lcl), sigma=sigma,
                rules=rules, blocks=blocks, steps=None)
    steps = [
        step(1, "Defective counts", subresult=f"k = {len(d)}, n = {n:.0f}"),
        step(2, "Center line", rf"n\bar{{p}} = {npbar:.4f}"),
        step(3, "Control limits",
             rf"n\bar{{p}} \pm 3\sqrt{{n\bar{{p}}(1-\bar{{p}})}} = [{lcl:.4f},\, {ucl:.4f}]"),
    ]
    return result("quality_np_chart", "np-Chart (Number Defective)", blocks,
                  dataset_id=dataset_id, steps=steps)


def quality_c_chart(df, dataset_id, defects, rules=None, alpha=0.05, **_):
    c = _series(df, defects)
    cbar = float(c.mean())
    ucl = cbar + 3 * np.sqrt(cbar)
    lcl = max(0.0, cbar - 3 * np.sqrt(cbar))
    sigma = float(np.sqrt(cbar))
    blocks = [
        table("c-chart", [{"name": "Metric", "type": "str"},
                          {"name": "Value", "type": "str"}], [
            ["Subgroups", f"{len(c)}"],
            ["c̄ (center)", num(cbar, ".4f")],
            ["UCL", num(ucl, ".4f")],
            ["LCL", num(lcl, ".4f")],
        ]),
    ]
    _attr_chart("c", c, None, center=cbar, limits=(ucl, lcl), sigma=sigma,
                rules=rules, blocks=blocks, steps=None)
    steps = [
        step(1, "Defect counts per unit", subresult=f"k = {len(c)}"),
        step(2, "Center line", rf"\bar{{c}} = {cbar:.4f}"),
        step(3, "Control limits",
             rf"\bar{{c}} \pm 3\sqrt{{\bar{{c}}}} = [{lcl:.4f},\, {ucl:.4f}]"),
    ]
    return result("quality_c_chart", "c-Chart (Defect Count)", blocks,
                  dataset_id=dataset_id, steps=steps)


def quality_u_chart(df, dataset_id, defects, size=None, size_col=None,
                    rules=None, alpha=0.05, **_):
    c = _series(df, defects)
    if size_col and size_col in df.columns:
        n = pd.to_numeric(df[size_col], errors="coerce").dropna().to_numpy(dtype=float)[:len(c)]
    else:
        n = np.full(len(c), float(size) if size else 1.0)
    if np.any(n <= 0):
        raise ValueError("Subgroup sizes must be positive.")
    ubar = float(c.sum() / n.sum())
    u_i = c / n
    ucl = ubar + 3 * np.sqrt(ubar / n)
    lcl = np.maximum(0.0, ubar - 3 * np.sqrt(ubar / n))
    sigma = float(np.sqrt(ubar / n.mean()))
    blocks = [
        table("u-chart", [{"name": "Metric", "type": "str"},
                          {"name": "Value", "type": "str"}], [
            ["Subgroups", f"{len(c)}"],
            ["ū (center)", num(ubar, ".5f")],
            ["UCL (avg n)", num(ucl.mean(), ".5f")],
            ["LCL (avg n)", num(lcl.mean(), ".5f")],
        ], footnote="Limits vary with subgroup size."),
    ]
    _attr_chart("u", u_i, n, center=ubar, limits=(ucl.mean(), lcl.mean()),
                sigma=sigma, rules=rules, blocks=blocks, steps=None,
                sd_i=np.sqrt(ubar / n))
    steps = [
        step(1, "Defects per unit", subresult=f"u_i = c_i/n_i, k = {len(c)}"),
        step(2, "Center line",
             rf"\bar{{u}} = \frac{{\sum c_i}}{{\sum n_i}} = {ubar:.5f}"),
        step(3, "Control limits",
             rf"\bar{{u}} \pm 3\sqrt{{\bar{{u}}/n_i}}"),
    ]
    return result("quality_u_chart", "u-Chart (Defects per Unit)", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── EWMA / CUSUM ─────────────────────────────────────────────────────────────
def quality_ewma(df, dataset_id, measure, lam=0.2, L=3.0, mu0=None, sigma0=None,
                 rules=None, alpha=0.05, **_):
    x = _series(df, measure)
    lam = float(lam)
    if not (0 < lam <= 1):
        raise ValueError("λ must be in (0, 1].")
    mu = float(mu0) if mu0 is not None else float(x.mean())
    # Short-term σ from the average moving range (MR̄/d₂, d₂ = 1.128), so a shift in the
    # process does not inflate the σ the chart is built on (Montgomery).
    sd = float(sigma0) if sigma0 is not None else float(np.mean(np.abs(np.diff(x))) / 1.128)
    z = np.empty(len(x))
    prev = mu
    for i, xi in enumerate(x):
        prev = lam * xi + (1 - lam) * prev
        z[i] = prev
    factor = np.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * np.arange(1, len(x) + 1))))
    ucl = mu + L * sd * factor
    lcl = mu - L * sd * factor
    # The EWMA series is autocorrelated, so the Western Electric / Nelson run
    # rules would give false alarms; the chart signals only beyond its own
    # limits (at the chosen L), as in Montgomery.
    beyond = [i + 1 for i in range(len(z)) if z[i] > ucl[i] or z[i] < lcl[i]]
    viol = [{"rule": 1, "label": "Beyond the EWMA limits", "indices": beyond}] if beyond else []
    blocks = [
        table("EWMA chart", [{"name": "Metric", "type": "str"},
                             {"name": "Value", "type": "str"}], [
            ["λ", f"{lam}"], ["L", f"{L}"],
            ["μ₀", num(mu, ".4f")], ["σ₀", num(sd, ".4f")],
            ["Final EWMA", num(z[-1], ".4f")],
        ], footnote=("σ₀ = MR̄/d₂ unless given; limits μ₀ ± L σ₀ √(λ/(2−λ)(1−(1−λ)^{2i})). "
                     "Run rules are not applied: successive EWMA values are correlated.")),
        figure("EWMA chart", control_chart_figure(
            z, mu, float(ucl[-1]), float(lcl[-1]), title="EWMA control chart",
            ylabel="EWMA", sigma=None, violations=viol, series_name="EWMA",
            ucl_series=ucl, lcl_series=lcl)),
    ]
    if beyond:
        blocks.append(warning(f"{len(beyond)} point(s) beyond the EWMA limits: "
                              f"{', '.join(map(str, beyond))}."))
    else:
        blocks.append(success("No points beyond the EWMA limits."))
    steps = [
        step(1, "Target and process sigma", subresult=f"μ₀ = {mu:.4f}, σ = {sd:.4f}"),
        step(2, "Exponentially weighted moving average", r"z_i = \lambda x_i + (1 - \lambda) z_{i-1},\quad z_0 = \mu_0",
             subresult=f"λ = {lam:g}; last z = {z[-1]:.4f}"),
        step(3, "Time-varying control limits",
             r"\mu_0 \pm L\sigma\sqrt{\frac{\lambda}{2-\lambda}\left[1 - (1-\lambda)^{2i}\right]}",
             subresult=f"L = {L:g}; steady-state limits {mu - L * sd * np.sqrt(lam / (2 - lam)):.4f} to "
                       f"{mu + L * sd * np.sqrt(lam / (2 - lam)):.4f}"),
        step(4, "Signals", subresult=f"{len(beyond)} point(s) beyond the limits"),
    ]
    return result("quality_ewma", "EWMA Control Chart", blocks,
                  dataset_id=dataset_id, steps=steps)


def quality_cusum(df, dataset_id, measure, k=0.5, h=5.0, target=None, sigma0=None,
                  alpha=0.05, **_):
    x = _series(df, measure)
    mu = float(target) if target is not None else float(x.mean())
    # Short-term σ from the average moving range (MR̄/d₂, d₂ = 1.128), so a shift in the
    # process does not inflate the σ the chart is built on (Montgomery).
    sd = float(sigma0) if sigma0 is not None else float(np.mean(np.abs(np.diff(x))) / 1.128)
    k = float(k); h = float(h)
    cpos = np.zeros(len(x)); cneg = np.zeros(len(x))
    for i, xi in enumerate(x):
        dev = (xi - mu) / sd
        cpos[i] = max(0.0, (cpos[i - 1] if i else 0.0) + dev - k)
        cneg[i] = max(0.0, (cneg[i - 1] if i else 0.0) - dev - k)
    hits = [i + 1 for i in range(len(x)) if cpos[i] > h or cneg[i] > h]
    blocks = [
        table("CUSUM chart", [{"name": "Metric", "type": "str"},
                              {"name": "Value", "type": "str"}], [
            ["k (slack)", f"{k}"], ["h (decision)", f"{h}"],
            ["Target μ₀", num(mu, ".4f")], ["σ₀", num(sd, ".4f")],
            ["Signal points", ", ".join(map(str, hits)) if hits else "none"],
        ]),
    ]
    fig = control_chart_figure(cpos, 0.0, h, 0.0, title="CUSUM chart (C⁺ / C⁻)",
                               ylabel="Cumulative sum", sigma=h / 3,
                               series_name="C⁺")
    import plotly.graph_objects as go
    fig.add_trace(go.Scatter(x=np.arange(1, len(x) + 1), y=cneg, mode="lines+markers",
                             name="C⁻", line=dict(color="#F58518")))
    blocks.append(figure("CUSUM chart", fig))
    if hits:
        blocks.append(warning(f"CUSUM signal at point(s): {', '.join(map(str, hits))}."))
    else:
        blocks.append(success("No CUSUM signal (process in control)."))
    steps = [
        step(1, "Standardised deviations",
             rf"d_i = (x_i - \mu_0)/\sigma_0, \quad \mu_0 = {mu:.4f}"),
        step(2, "CUSUM statistics",
             rf"C^+_i = \max(0, C^+_{{i-1}} + d_i - k), \quad "
             rf"C^-_i = \max(0, C^-_{{i-1}} - d_i - k)"),
        step(3, "Decision rule",
             rf"\text{{signal when }} C^+_i > h \text{{ or }} C^-_i > h \quad (h = {h})"),
    ]
    return result("quality_cusum", "CUSUM Control Chart", blocks,
                  dataset_id=dataset_id, steps=steps)


def _c4(n: int) -> float:
    """Unbiasing constant c4(n) = sqrt(2/(n-1)) * Gamma(n/2) / Gamma((n-1)/2)."""
    from scipy.special import gammaln
    if n < 2:
        return 1.0
    return float(np.sqrt(2.0 / (n - 1)) * np.exp(gammaln(n / 2) - gammaln((n - 1) / 2)))


# ── process capability ───────────────────────────────────────────────────────
def quality_capability(df, dataset_id, measure, lsl=None, usl=None, target=None,
                       method="normal", subgroup=None, alpha=0.05, **_):
    x = _series(df, measure)
    if len(x) < 5:
        raise ValueError("Capability needs at least 5 observations.")
    if lsl is None and usl is None:
        raise ValueError("Provide at least one specification limit (LSL or USL).")
    method = (method or "normal").lower()

    shapiro_p = float(sps.shapiro(x).pvalue) if 3 <= len(x) <= 5000 else float("nan")
    x_raw, lsl_raw, usl_raw, target_raw = x, lsl, usl, target

    # Box-Cox: transform the data, the specification limits and the target with
    # the same lambda, then compute every index on the transformed scale.
    lam = None

    def tf(v):
        return v
    if method == "box-cox":
        if np.any(x <= 0) or (lsl is not None and lsl <= 0) or (usl is not None and usl <= 0):
            raise ValueError("Box-Cox needs positive data and positive specification limits.")
        lam = float(sps.boxcox_normmax(x, method="mle"))

        def tf(v):
            v = np.asarray(v, dtype=float)
            return np.log(v) if abs(lam) < 1e-12 else (v ** lam - 1) / lam
        x = tf(x)
        lsl = float(tf(lsl)) if lsl is not None else None
        usl = float(tf(usl)) if usl is not None else None
        target = float(tf(target)) if target is not None else None

    # Within-subgroup sigma: pooled SD over subgroups with the c4(d + 1)
    # unbiasing constant (d = sum of n_i - 1), else the average moving range / d2.
    try:
        groups = [tf(g) for g in _subgroups(df, measure, subgroup, None)]
        dof = sum(len(g) - 1 for g in groups)
        pooled = np.sqrt(sum((len(g) - 1) * g.var(ddof=1) for g in groups) / dof)
        sigma_w = float(pooled / _c4(dof + 1))
    except ValueError:
        sigma_w = float(np.mean(np.abs(np.diff(x))) / d2[2])

    mu = float(x.mean())
    sigma_o = float(x.std(ddof=1))
    if method == "percentile":
        p_lo, p_hi = np.percentile(x, [0.135, 99.865])
        sigma_o = float((p_hi - p_lo) / 6)
        sigma_w = sigma_o
        mu = float(np.median(x))

    def _cp(sig):
        return ((usl - lsl) / (6 * sig)) if (lsl is not None and usl is not None
                                             and sig > 0) else float("nan")

    def _cpk(sig):
        parts = []
        if usl is not None:
            parts.append((usl - mu) / (3 * sig))
        if lsl is not None:
            parts.append((mu - lsl) / (3 * sig))
        return min(parts) if parts and sig > 0 else float("nan")

    cp, cpk = _cp(sigma_w), _cpk(sigma_w)
    pp, ppk = _cp(sigma_o), _cpk(sigma_o)
    cpm = float("nan")
    if lsl is not None and usl is not None and target is not None and sigma_o > 0:
        cpm = (usl - lsl) / (6 * np.sqrt(sigma_o ** 2 + (mu - target) ** 2))

    def _ppm(sig):
        total = 0.0
        if lsl is not None:
            total += sps.norm.cdf((lsl - mu) / sig) * 1e6
        if usl is not None:
            total += (1 - sps.norm.cdf((usl - mu) / sig)) * 1e6
        return total

    ppm = _ppm(sigma_o) if sigma_o > 0 else float("nan")

    rows = [
        ["Cp", f"{cp:.4f}" if np.isfinite(cp) else "—"],
        ["Cpk", f"{cpk:.4f}" if np.isfinite(cpk) else "—"],
        ["Pp", f"{pp:.4f}" if np.isfinite(pp) else "—"],
        ["Ppk", f"{ppk:.4f}" if np.isfinite(ppk) else "—"],
        ["Cpm", f"{cpm:.4f}" if np.isfinite(cpm) else "—"],
        ["Within σ", num(sigma_w, ".4f")],
        ["Overall σ", num(sigma_o, ".4f")],
        ["Expected PPM", f"{ppm:.1f}" if np.isfinite(ppm) else "—"],
        ["Shapiro-Wilk p", format_p_value(shapiro_p) if np.isfinite(shapiro_p) else "—"],
    ]
    if lam is not None:
        rows.append(["Box-Cox λ", num(lam, ".4f")])
    note = (f"Method: {method}. Spec: LSL={lsl_raw}, USL={usl_raw}, target={target_raw}."
            + (" Indices, σ and PPM are on the Box-Cox scale; the limits were transformed "
               "with the same λ." if lam is not None else "")
            + (" Within σ is the pooled subgroup SD divided by c4." if subgroup else
               " Within σ is the average moving range divided by d2."))
    blocks = [
        table("Process capability", [
            {"name": "Index", "type": "str"}, {"name": "Value", "type": "str"},
        ], rows, footnote=note),
        figure("Capability histogram", capability_figure(
            x, lsl, usl, target, mu, sigma_o,
            title="Capability histogram" + (" (Box-Cox scale)" if lam is not None else ""))),
    ]
    if np.isfinite(cpk):
        if cpk >= 1.33:
            blocks.append(success(f"Cpk = {cpk:.2f} — capable process (≥ 1.33)."))
        elif cpk >= 1.0:
            blocks.append(info(f"Cpk = {cpk:.2f} — marginally capable."))
        else:
            blocks.append(warning(f"Cpk = {cpk:.2f} — process is not capable."))
    if np.isfinite(shapiro_p) and shapiro_p < alpha and method == "normal":
        blocks.append(warning(
            "Data depart from normality; consider the Box-Cox or percentile method."))

    steps = [
        step(1, "Process mean and spread",
             rf"\bar{{X}} = {mu:.4f}, \quad \hat{{\sigma}}_{{within}} = {sigma_w:.4f}, "
             rf"\hat{{\sigma}}_{{overall}} = {sigma_o:.4f}"),
        step(2, "Cp (potential capability)",
             rf"C_p = \frac{{USL-LSL}}{{6\hat{{\sigma}}_{{within}}}} = {cp:.4f}"
             if np.isfinite(cp) else "Cp requires both LSL and USL."),
        step(3, "Cpk (actual capability)",
             rf"C_{{pk}} = \min\left(\frac{{USL-\bar{{X}}}}{{3\sigma}},"
             rf"\frac{{\bar{{X}}-LSL}}{{3\sigma}}\right) = {cpk:.4f}"
             if np.isfinite(cpk) else "—"),
        step(4, "Pp / Ppk (overall)",
             rf"P_p = {pp:.4f}, \quad P_{{pk}} = {ppk:.4f}"),
        step(5, "Expected defects",
             rf"\text{{PPM}} = {ppm:.1f}"),
    ]
    return result("quality_capability", "Process Capability (Cp/Cpk/Pp/Ppk)",
                  blocks, dataset_id=dataset_id, steps=steps)


# ── Pareto ───────────────────────────────────────────────────────────────────
def quality_pareto(df, dataset_id, category, weight=None, alpha=0.05, **_):
    if category not in df.columns:
        raise ValueError(f"Column not found: {category}")
    if weight and weight in df.columns:
        agg = df.groupby(category, sort=False)[weight].sum()
    else:
        agg = df[category].value_counts()
    agg = agg.sort_values(ascending=False)
    labels = [str(i) for i in agg.index]
    counts = agg.to_numpy(dtype=float)
    total = counts.sum()
    cumulative = np.cumsum(counts) / total * 100 if total > 0 else counts
    blocks = [
        table("Pareto table", [
            {"name": "Category", "type": "str"},
            {"name": "Count", "type": "float", "format": ".0f"},
            {"name": "Cumulative %", "type": "float", "format": ".1f"},
        ], [[labels[i], counts[i], cumulative[i]] for i in range(len(labels))]),
        figure("Pareto chart", pareto_figure(labels, counts, cumulative)),
    ]
    vital = int(np.searchsorted(cumulative, 80) + 1) if total > 0 else 0
    steps = [
        step(1, "Total per category, sorted from largest", subresult=", ".join(
            f"{l}: {c:g}" for l, c in list(zip(labels, counts))[:8]) + (" …" if len(labels) > 8 else "")),
        step(2, "Cumulative percentage", r"C_k = 100 \times \frac{\sum_{i \le k} n_i}{\sum_i n_i}",
             subresult=", ".join(f"{c:.1f}%" for c in cumulative[:8])),
        step(3, "The vital few (Pareto principle)", subresult=f"the first {vital} of {len(labels)} categories "
                                                               "account for 80% of the total"),
    ]
    return result("quality_pareto", "Pareto Chart", blocks, dataset_id=dataset_id, steps=steps)


# ── Gage R&R (measurement systems analysis) ─────────────────────────────────
def quality_gage_rr(df, dataset_id, part, operator, measurement, tolerance=None,
                    k=6.0, alpha=0.05, **_):
    for c in (part, operator, measurement):
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[[part, operator, measurement]].copy()
    sub[measurement] = pd.to_numeric(sub[measurement], errors="coerce")
    sub = sub.dropna()
    counts = sub.groupby([part, operator]).size()
    if counts.empty or counts.min() < 2:
        raise ValueError("Gage R&R needs >= 2 replicates per part x operator.")
    if counts.nunique() > 1:
        raise ValueError("Gage R&R requires a balanced design "
                         "(same number of replicates per part x operator).")
    r = int(counts.min())
    p = sub[part].nunique()
    o = sub[operator].nunique()
    if p < 2 or o < 2:
        raise ValueError("Need at least 2 parts and 2 operators.")

    grand = float(sub[measurement].mean())
    part_means = sub.groupby(part)[measurement].mean()
    op_means = sub.groupby(operator)[measurement].mean()
    cell_means = sub.groupby([part, operator])[measurement].mean()

    ss_part = float(o * r * ((part_means - grand) ** 2).sum())
    ss_op = float(p * r * ((op_means - grand) ** 2).sum())
    ss_cells = float(r * ((cell_means - grand) ** 2).sum())
    ss_inter = ss_cells - ss_part - ss_op
    ss_total = float(((sub[measurement] - grand) ** 2).sum())
    ss_error = ss_total - ss_cells

    df_part, df_op = p - 1, o - 1
    df_inter = (p - 1) * (o - 1)
    df_error = p * o * (r - 1)
    ms_part = ss_part / df_part
    ms_op = ss_op / df_op
    ms_inter = ss_inter / df_inter if df_inter > 0 else 0.0
    ms_error = ss_error / df_error

    ev = ms_error
    inter = max(0.0, (ms_inter - ms_error) / r)
    av = max(0.0, (ms_op - ms_inter) / (p * r))
    pv = max(0.0, (ms_part - ms_inter) / (o * r))
    grr = ev + inter + av
    tv = grr + pv

    def pct_contribution(v):
        return 100 * v / tv if tv > 0 else 0.0

    def pct_study(v):
        return 100 * np.sqrt(v / tv) if tv > 0 else 0.0

    comps = {"Repeatability": ev, "Reproducibility": av, "Interaction": inter,
             "Part-to-part": pv}
    grr_sd, pv_sd = np.sqrt(grr), np.sqrt(pv)
    ndc = int(np.floor(1.41 * pv_sd / grr_sd)) if grr_sd > 0 else 0

    rows = []
    for name, v in comps.items():
        rows.append([name, num(v, ".5f"), num(pct_contribution(v), ".1f"),
                     num(pct_study(v), ".1f")])
    rows.append(["Total GRR", num(grr, ".5f"), num(pct_contribution(grr), ".1f"),
                 num(pct_study(grr), ".1f")])
    rows.append(["Total variation", num(tv, ".5f"), "100.0", "100.0"])

    blocks = [
        table("Gage R&R (ANOVA)", [
            {"name": "Source", "type": "str"},
            {"name": "Variance", "type": "str"},
            {"name": "% Contribution", "type": "str"},
            {"name": "% Study var", "type": "str"},
        ], rows, footnote=(f"Parts = {p}, operators = {o}, replicates = {r}. "
                           f"ndc = {ndc}.")),
        figure("Components", gage_components_figure(
            {k: pct_contribution(v) for k, v in comps.items()})),
    ]
    if tolerance:
        pct_tol = 100 * k * grr_sd / float(tolerance)
        blocks.append(table("Tolerance", [
            {"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"},
        ], [["Study variation (k×σ_GRR)", num(k * grr_sd, ".4f")],
            ["Tolerance", f"{tolerance}"],
            ["% Tolerance", num(pct_tol, ".1f")]]))
    sv = pct_study(grr)
    if sv < 10:
        blocks.append(success(f"Measurement system acceptable (%study var = {sv:.1f}%)."))
    elif sv < 30:
        blocks.append(info(f"Measurement system marginal (%study var = {sv:.1f}%)."))
    else:
        blocks.append(warning(f"Measurement system unacceptable (%study var = {sv:.1f}%)."))

    steps = [
        step(1, "Two-way random-effects model",
             subresult=f"{p} parts × {o} operators × {r} replicates."),
        step(2, "ANOVA mean squares",
             subresult=f"MS_part={ms_part:.4f}, MS_op={ms_op:.4f}, "
                       f"MS_inter={ms_inter:.4f}, MS_error={ms_error:.4f}."),
        step(3, "Variance components",
             rf"\hat\sigma^2_{{repeat}} = MS_E = {ev:.4f}, \quad "
             rf"\hat\sigma^2_{{inter}} = \frac{{MS_{{PO}}-MS_E}}{{r}} = {inter:.4f}"),
        step(4, "Operator and part components",
             rf"\hat\sigma^2_{{op}} = \frac{{MS_O-MS_{{PO}}}}{{pr}} = {av:.4f}, \quad "
             rf"\hat\sigma^2_{{part}} = \frac{{MS_P-MS_{{PO}}}}{{or}} = {pv:.4f}"),
        step(5, "GRR and total variation",
             rf"\sigma^2_{{GRR}} = {grr:.4f}, \quad \sigma^2_{{TV}} = {tv:.4f}, \quad "
             rf"\%\text{{study var}} = {sv:.1f}\%"),
        step(6, "Number of distinct categories",
             rf"ndc = \left\lfloor 1.41\,\frac{{\sigma_{{part}}}}{{\sigma_{{GRR}}}}\right\rfloor = {ndc}"),
    ]
    return result("quality_gage_rr", "Gage R&R (Crossed ANOVA)", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── DOE analysis: factorial + response surface ───────────────────────────────
def _fit_ols(formula, data):
    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    model = ols(formula, data=data).fit()
    anova = sm.stats.anova_lm(model, typ=2)
    return model, anova


def _safe_frame(sub, response, factors):
    work = pd.DataFrame({"y": sub[response].to_numpy(dtype=float)})
    safe: dict[str, str] = {}
    for i, f in enumerate(factors):
        key = f"f{i}"
        safe[f] = key
        work[key] = sub[f].to_numpy(dtype=float)
    return work, safe


def _unsafe(term, safe):
    for name, key in sorted(safe.items(), key=lambda kv: len(kv[1]), reverse=True):
        term = term.replace(key, name)
    return term


def _anova_table(anova, title="ANOVA", safe=None):
    rows = []
    for term, row in anova.iterrows():
        rows.append([_unsafe(str(term), safe) if safe else str(term), f"{row['sum_sq']:.4f}", f"{row['df']:.0f}",
                     f"{row['F']:.4f}" if np.isfinite(row.get("F", np.nan)) else "—",
                     format_p_value(row["PR(>F)"]) if np.isfinite(row.get("PR(>F)", np.nan)) else "—"])
    return table(title, [
        {"name": "Source", "type": "str"}, {"name": "SS", "type": "str"},
        {"name": "df", "type": "str"}, {"name": "F", "type": "str"},
        {"name": "p", "type": "str"},
    ], rows)


def quality_factorial(df, dataset_id, response, factors, order="two_way",
                      alpha=0.05, **_):
    from itertools import combinations

    factors = list(factors)
    if len(factors) < 2:
        raise ValueError("Select at least 2 factors.")
    for c in [response, *factors]:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[[response, *factors]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(factors) + 3:
        raise ValueError("Not enough complete rows for the model.")

    work, safe = _safe_frame(sub, response, factors)
    rhs = " + ".join(safe[f] for f in factors)
    if order in ("two_way", "2-way", "interactions", "quadratic"):
        for a, b in itertools.combinations(factors, 2):
            rhs += f" + {safe[a]}:{safe[b]}"
    if order == "quadratic":
        for f in factors:
            rhs += f" + I({safe[f]}**2)"

    model, anova = _fit_ols(f"y ~ {rhs}", work)
    coef = model.params
    terms = [t for t in coef.index if t != "Intercept"]
    effects = {t: 2 * float(coef[t]) for t in terms}  # coded ±1 factors
    clean = {_unsafe(t, safe): v for t, v in effects.items()}

    rows = [[_unsafe(t, safe), num(coef[t], ".4f"), num(effects[t], ".4f")]
            for t in terms]
    blocks = [
        table("Coded effects", [
            {"name": "Term", "type": "str"},
            {"name": "Coefficient", "type": "float", "format": ".4f"},
            {"name": "Effect", "type": "float", "format": ".4f"},
        ], rows, footnote="Effect = 2 × coefficient for coded (−1 / +1) factors."),
        figure("Effects", effects_figure(list(clean.keys()),
                                         list(clean.values()), title="Effect sizes")),
        _anova_table(anova, "Factorial ANOVA", safe),
    ]
    r2 = float(model.rsquared)
    adj = float(model.rsquared_adj)
    blocks.append(info(f"Model R² = {r2:.3f} (adj. {adj:.3f}); "
                       f"n = {len(sub)} runs."))

    steps = [
        step(1, "Fit the factorial model",
             subresult=f"response ~ {rhs}"),
        step(2, "Effect estimate",
             r"E = 2 \times \beta \quad \text{(coded factors)}"),
        step(3, "Assess significance",
             subresult=f"Model R² = {r2:.3f}."),
    ]
    return result("quality_factorial", "Factorial Design Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


def quality_rsm(df, dataset_id, response, factors, alpha=0.05, **_):
    factors = list(factors)
    k = len(factors)
    if k not in (2, 3):
        raise ValueError("Response surface analysis supports 2 or 3 factors.")
    for c in [response, *factors]:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[[response, *factors]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < (k + 1) * (k + 2) // 2 + 1:
        raise ValueError("Not enough runs for a quadratic model.")

    work, safe = _safe_frame(sub, response, factors)
    rhs = " + ".join(safe[f] for f in factors)
    for a, b in itertools.combinations(factors, 2):
        rhs += f" + {safe[a]}:{safe[b]}"
    for f in factors:
        rhs += f" + I({safe[f]}**2)"
    model, anova = _fit_ols(f"y ~ {rhs}", work)

    coef = model.params
    rows = [[_unsafe(t, safe), num(coef[t], ".4f")] for t in coef.index]
    blocks = [
        _anova_table(anova, "Response surface ANOVA", safe),
        table("Model coefficients", [
            {"name": "Term", "type": "str"}, {"name": "Estimate", "type": "str"},
        ], rows),
    ]

    # Stationary point: solve gradient = 0 (B x = -b/2).
    b = np.array([coef.get(safe[f], 0.0) for f in factors], dtype=float)
    B = np.zeros((k, k))
    for i, f in enumerate(factors):
        B[i, i] = coef.get(f"I({safe[f]} ** 2)", 0.0)
    for i in range(k):
        for j in range(k):
            if i != j:
                # The model stores each interaction once (f0:f1), so look up both orders;
                # B must be symmetric.
                a_, b_ = safe[factors[min(i, j)]], safe[factors[max(i, j)]]
                B[i, j] = coef.get(f"{a_}:{b_}", coef.get(f"{b_}:{a_}", 0.0)) / 2
    try:
        x_star = np.linalg.solve(2 * B, -b)
        pred = float(model.predict(pd.DataFrame(
            {safe[f]: [x_star[i]] for i, f in enumerate(factors)})).iloc[0])
        blocks.append(info("Stationary point: "
                           + ", ".join(f"{f} = {x_star[i]:.3f}" for i, f in enumerate(factors))
                           + f"; predicted response = {pred:.3f}."))
    except np.linalg.LinAlgError:
        blocks.append(warning("Stationary point not estimable (singular system)."))

    # Contour over the first two factors (any third held at 0).
    if k >= 2:
        f1, f2 = factors[0], factors[1]
        g = np.linspace(sub[f1].min(), sub[f1].max(), 40)
        g2 = np.linspace(sub[f2].min(), sub[f2].max(), 40)
        X, Y = np.meshgrid(g, g2)
        grid = {safe[f1]: X.ravel(), safe[f2]: Y.ravel()}
        for f in factors[2:]:
            grid[safe[f]] = np.zeros(X.size)
        Z = model.predict(pd.DataFrame(grid)).to_numpy().reshape(X.shape)
        blocks.append(figure("Contour", contour_figure(
            [f1, f2], g, Z, title=f"Response surface ({f1} × {f2})")))
        if k == 3:
            blocks.append(figure("3D surface", surface_figure(
                [f1, f2], g, g2, Z,
                title=f"Response surface ({f1} × {f2}, {factors[2]} = 0)")))

    r2 = float(model.rsquared)
    blocks.append(info(f"Quadratic R² = {r2:.3f}; n = {len(sub)} runs."))
    steps = [
        step(1, "Fit the quadratic (second-order) model",
             subresult=f"response ~ {rhs}"),
        step(2, "Canonical analysis",
             r"\nabla \hat y = 0 \;\Rightarrow\; \mathbf{x}^* = -\tfrac{1}{2}\mathbf{B}^{-1}\mathbf{b}"),
        step(3, "Assess fit", subresult=f"R² = {r2:.3f}."),
    ]
    return result("quality_rsm", "Response Surface Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── multivariate SPC: Hotelling T² and MEWMA ─────────────────────────────────
def _mv_arrays(df, variables):
    variables = list(variables)
    if len(variables) < 2:
        raise ValueError("Select at least 2 numeric variables.")
    for c in variables:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    X = df[variables].apply(pd.to_numeric, errors="coerce").dropna().to_numpy(dtype=float)
    if len(X) < len(variables) + 3:
        raise ValueError("Not enough complete rows.")
    return variables, X


def quality_hotelling_t2_chart(df, dataset_id, variables, baseline=None,
                               alpha=0.05, **_):
    variables, X = _mv_arrays(df, variables)
    p = len(variables)
    n = len(X)
    b = int(baseline) if baseline else n
    b = max(p + 1, min(b, n))
    base = X[:b]
    mu = base.mean(axis=0)
    S = np.cov(base, rowvar=False, ddof=1)
    Sinv = np.linalg.pinv(S)
    d = X - mu
    t2 = np.einsum("ij,jk,ik->i", d, Sinv, d)
    # Phase I (points that helped estimate the mean and covariance): the beta limit
    # of Tracy, Young & Mason (1992). Phase II (later points): the F limit.
    ucl1 = (b - 1) ** 2 / b * sps.beta.ppf(1 - alpha, p / 2, (b - p - 1) / 2) if b > p + 1 else np.nan
    ucl2 = (p * (b - 1) * (b + 1) / (b * (b - p))) * sps.f.ppf(1 - alpha, p, b - p) if b > p else np.nan
    limit = np.where(np.arange(n) < b, ucl1, ucl2)
    ucl = float(ucl1 if b == n else ucl2)
    center = float(t2[:b].mean())
    flagged = [i + 1 for i in range(n) if t2[i] > limit[i]]
    viol = [{"rule": 1, "label": "T² above the control limit",
             "indices": flagged}] if flagged else []

    blocks = [
        table("Hotelling T² chart", [
            {"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"},
        ], [
            ["Variables", str(p)],
            ["Observations", str(n)],
            ["Baseline (m)", str(b)],
            ["UCL, baseline points (Phase I, beta)", num(ucl1, ".4f")],
            ["UCL, later points (Phase II, F)", num(ucl2, ".4f") if b < n else "— (no later points)"],
            ["Out of control", str(len(flagged))],
        ], footnote="T² from the baseline mean vector and covariance. Points in the baseline are judged "
                    "against the beta limit (Tracy, Young & Mason 1992); later points against the F limit."),
        figure("T² chart", control_chart_figure(
            t2, center, float(ucl), 0.0, title="Hotelling T² control chart",
            ylabel="T²", violations=viol, series_name="T²",
            ucl_series=limit if b < n else None)),
    ]
    if flagged:
        blocks.append(warning(f"{len(flagged)} observation(s) out of control: "
                              f"{', '.join(map(str, flagged))}."))
    else:
        blocks.append(success("Process appears in control (all T² within limits)."))
    steps = [
        step(1, "Estimate the mean vector and covariance",
             subresult=f"from the first m = {b} observations (p = {p})."),
        step(2, "Hotelling T² statistic",
             r"T^2_i = (\mathbf{x}_i-\bar{\mathbf{x}})' \mathbf{S}^{-1} (\mathbf{x}_i-\bar{\mathbf{x}})"),
        step(3, "Upper control limits",
             rf"UCL_{{I}} = \frac{{(m-1)^2}}{{m}} B_{{1-\alpha}}\!\left(\tfrac{{p}}{{2}}, \tfrac{{m-p-1}}{{2}}\right) = {ucl1:.4f},"
             rf"\quad UCL_{{II}} = \frac{{p(m-1)(m+1)}}{{m(m-p)}} F_{{p,\,m-p,\,1-\alpha}} = {ucl2:.4f}"),
    ]
    return result("quality_hotelling_t2_chart", "Hotelling T² Control Chart",
                  blocks, dataset_id=dataset_id, steps=steps)


def quality_mewma(df, dataset_id, variables, lam=0.1, alpha=0.05, n_sim=2000,
                  seed=20261009, **_):
    variables, X = _mv_arrays(df, variables)
    p = len(variables)
    n = len(X)
    lam = float(lam)
    if not (0 < lam <= 1):
        raise ValueError("λ must be in (0, 1].")
    mu = X.mean(axis=0)
    S = np.cov(X, rowvar=False, ddof=1)

    def mev_series(Z):
        # Z: (sims, n, p). Phase I: each sample is centred on its own mean
        # and standardised by its own covariance, as the observed data are.
        sims = Z.shape[0]
        Zc = Z - Z.mean(axis=1, keepdims=True)
        cov = np.einsum("sni,snj->sij", Zc, Zc) / (n - 1)
        Sinv = np.linalg.pinv(cov)
        z = np.zeros((sims, p))
        out = np.zeros((sims, n))
        for i in range(n):
            z = lam * Zc[:, i, :] + (1 - lam) * z
            f = lam / (2 - lam) * (1 - (1 - lam) ** (2 * (i + 1)))
            out[:, i] = np.einsum("si,sij,sj->s", z, Sinv, z) / f
        return out

    observed = mev_series(X[None, :, :])[0]
    rng = np.random.default_rng(int(seed))
    Zsim = rng.multivariate_normal(np.zeros(p), S, size=(int(n_sim), n))
    sim_max = mev_series(Zsim).max(axis=1)
    ucl = float(np.quantile(sim_max, 1 - alpha))
    center = float(np.mean(observed))
    flagged = [i + 1 for i in range(n) if observed[i] > ucl]
    viol = [{"rule": 1, "label": "MEV above the control limit",
             "indices": flagged}] if flagged else []

    blocks = [
        table("MEWMA chart", [
            {"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"},
        ], [
            ["Variables", str(p)], ["λ", f"{lam}"],
            ["First MEV", num(observed[0], ".6f")],
            ["Largest MEV", num(observed.max(), ".6f")],
            ["UCL (simulated)", num(ucl, ".4f")], ["Simulations", str(n_sim)],
            ["Seed", str(seed)],
            ["Out of control", str(len(flagged))],
        ], footnote=("Observations are centred on the sample mean and scaled by "
                     "the sample covariance (Phase I). UCL is the "
                     f"{1 - alpha:.0%} quantile of the largest MEV in "
                     "simulated in-control samples of the same size, each "
                     "centred and scaled the same way.")),
        figure("MEWMA chart", control_chart_figure(
            observed, center, ucl, 0.0, title="Multivariate EWMA control chart",
            ylabel="MEV", violations=viol, series_name="MEV")),
    ]
    if flagged:
        blocks.append(warning(f"{len(flagged)} observation(s) out of control: "
                              f"{', '.join(map(str, flagged))}."))
    else:
        blocks.append(success("Process appears in control (all MEV within limits)."))
    steps = [
        step(1, "Multivariate EWMA vector",
             r"\mathbf{z}_i = \lambda (\mathbf{x}_i - \bar{\mathbf{x}}) + (1-\lambda)\mathbf{z}_{i-1}"),
        step(2, "MEWMA statistic",
             r"\text{MEV}_i = \mathbf{z}_i' \mathbf{\Sigma}_{z_i}^{-1} \mathbf{z}_i"),
        step(3, "Control limit",
             subresult=f"UCL = {ucl:.4f} (simulated, α = {alpha})."),
    ]
    return result("quality_mewma", "Multivariate EWMA (MEWMA) Chart", blocks,
                  dataset_id=dataset_id, steps=steps)


# ── attribute agreement ──────────────────────────────────────────────────────
def _cohen_kappa(a, b):
    labels = sorted(set(a) | set(b))
    idx = {l: i for i, l in enumerate(labels)}
    cm = np.zeros((len(labels), len(labels)))
    for x, y in zip(a, b):
        cm[idx[x], idx[y]] += 1
    n = cm.sum()
    po = np.trace(cm) / n
    pe = (cm.sum(axis=0) * cm.sum(axis=1)).sum() / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 0.0


def quality_attribute_agreement(df, dataset_id, item, appraisers, standard=None,
                                alpha=0.05, **_):
    appraisers = list(appraisers)
    if len(appraisers) < 2:
        raise ValueError("Select at least 2 appraiser columns.")
    cols = [item, *appraisers] + ([standard] if standard else [])
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[cols].dropna()
    if len(sub) < 3:
        raise ValueError("Need at least 3 rated items.")

    pair_rows = []
    for i in range(len(appraisers)):
        for j in range(i + 1, len(appraisers)):
            a = sub[appraisers[i]].astype(str).to_numpy()
            b = sub[appraisers[j]].astype(str).to_numpy()
            pair_rows.append([appraisers[i], appraisers[j],
                              num((a == b).mean(), ".3f"),
                              num(_cohen_kappa(a, b), ".3f")])
    vals = sub[appraisers].astype(str)
    overall = float((vals.nunique(axis=1) == 1).mean())

    blocks = [
        table("Appraiser agreement", [
            {"name": "Appraiser A", "type": "str"},
            {"name": "Appraiser B", "type": "str"},
            {"name": "% agreement", "type": "str"},
            {"name": "Cohen's κ", "type": "str"},
        ], pair_rows, footnote=f"Overall agreement (all appraisers) = {overall:.1%}."),
    ]
    if standard:
        std_rows = []
        for a in appraisers:
            x = sub[a].astype(str).to_numpy()
            y = sub[standard].astype(str).to_numpy()
            std_rows.append([a, num((x == y).mean(), ".3f"), num(_cohen_kappa(x, y), ".3f")])
        blocks.append(table("Agreement with standard", [
            {"name": "Appraiser", "type": "str"},
            {"name": "% agreement", "type": "str"},
            {"name": "Cohen's κ", "type": "str"},
        ], std_rows))
    blocks.append(info(f"Overall agreement across {len(appraisers)} appraisers "
                       f"is {overall:.1%} over {len(sub)} items."))

    steps = [
        step(1, "Pairwise agreement",
             subresult=f"{len(appraisers)} appraisers, {len(sub)} items."),
        step(2, "Chance-corrected agreement (κ)",
             r"\kappa = \frac{p_o - p_e}{1 - p_e}"),
        step(3, "Agreement with the reference standard",
             subresult="κ ≥ 0.75 is generally acceptable." if standard else
                       "No reference standard supplied."),
    ]
    return result("quality_attribute_agreement", "Attribute Agreement Analysis",
                  blocks, dataset_id=dataset_id, steps=steps)


# ── Gage linearity & bias ────────────────────────────────────────────────────
def quality_gage_linearity(df, dataset_id, reference, measurement, alpha=0.05, **_):
    for c in (reference, measurement):
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = pd.DataFrame({
        "ref": pd.to_numeric(df[reference], errors="coerce"),
        "meas": pd.to_numeric(df[measurement], errors="coerce"),
    }).dropna()
    if len(sub) < 4:
        raise ValueError("Need at least 4 parts with reference values.")
    x = sub["ref"].to_numpy(dtype=float)
    bias = (sub["meas"] - sub["ref"]).to_numpy(dtype=float)
    slope, intercept, r, _, _ = sps.linregress(x, bias)
    n = len(x)
    xbar = x.mean()
    sxx = ((x - xbar) ** 2).sum()
    resid = bias - (intercept + slope * x)
    s = np.sqrt((resid ** 2).sum() / (n - 2))
    se_int = s * np.sqrt(1 / n + xbar ** 2 / sxx) if sxx > 0 else np.nan
    se_slope = s / np.sqrt(sxx) if sxx > 0 else np.nan
    t_int = intercept / se_int if se_int else np.nan
    p_int = 2 * (1 - sps.t.cdf(abs(t_int), n - 2)) if np.isfinite(t_int) else np.nan
    t_slope = slope / se_slope if se_slope else np.nan
    p_slope = 2 * (1 - sps.t.cdf(abs(t_slope), n - 2)) if np.isfinite(t_slope) else np.nan
    mean_bias = float(bias.mean())

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=bias, mode="markers", name="Bias",
                             marker=dict(color="#4C78A8", size=8)))
    grid = np.linspace(x.min(), x.max(), 50)
    fig.add_trace(go.Scatter(x=grid, y=intercept + slope * grid, mode="lines",
                             name="Fit", line=dict(color="#21c354")))
    fig.add_hline(y=0, line_dash="dash", line_color="#9aa0b5")
    fig.update_layout(template="plotly_dark", height=440,
                      title="Gage linearity & bias",
                      xaxis_title="Reference value", yaxis_title="Bias (meas − ref)")

    blocks = [
        table("Linearity & bias", [
            {"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"},
        ], [
            ["Mean bias", num(mean_bias, ".4f")],
            ["Slope (linearity)", num(slope, ".5f")],
            ["Intercept (bias)", num(intercept, ".4f")],
            ["Linearity p (slope = 0)", format_p_value(p_slope)],
            ["Bias p (intercept = 0)", format_p_value(p_int)],
            ["Parts", str(n)],
        ], footnote="Regress bias on the reference value."),
        figure("Linearity plot", fig),
    ]
    notes = []
    if np.isfinite(p_slope) and p_slope < alpha:
        notes.append("significant linearity (slope ≠ 0)")
    if np.isfinite(p_int) and p_int < alpha:
        notes.append("significant bias (intercept ≠ 0)")
    if notes:
        blocks.append(warning("Evidence of " + " and ".join(notes) + "."))
    else:
        blocks.append(success("No significant bias or linearity issues."))

    steps = [
        step(1, "Compute bias per part",
             r"b_i = \text{measurement}_i - \text{reference}_i"),
        step(2, "Regress bias on the reference value",
             r"b = a + \beta\,x"),
        step(3, "Test linearity and bias",
             subresult=f"slope p = {p_slope:.4f}, intercept p = {p_int:.4f}"
             if np.isfinite(p_slope) else "—"),
    ]
    return result("quality_gage_linearity", "Gage Linearity & Bias", blocks,
                  dataset_id=dataset_id, steps=steps)
