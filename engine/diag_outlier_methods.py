"""Result builders for the outlier / influence / sphericity diagnostics migrated
from Python to R.

Each builder receives the raw R payload (``engine/r_scripts/diag_outlier.R``) and
reproduces the *original* Python test's block layout (``engine/tests/diagnostics.py``)
so the UI is unchanged — only the numbers now come from R's canonical
implementations.  Registered through ``r_migration`` (Python fallback preserved).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go

from results import (
    figure,
    format_p_value,
    info,
    result,
    step,
    success,
    table,
    warning,
    num,
)


def _f(x: Any, nd: int = 4) -> str:
    return num(x, f".{nd}f")


def _conclusion(p, alpha, yes, no):
    return success(yes) if (p is not None and p < alpha) else info(no)


# =========================
# OUTLIERS
# =========================

def _assemble_grubbs(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g = r.get("g")
    g_crit = r.get("g_crit")
    p_val = r.get("p_value")
    suspect = r.get("suspect")
    row = r.get("row")
    is_outlier = bool(r.get("is_outlier"))

    blocks = [
        table("Grubbs' Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["G", _f(g, 5)],
               [f"Critical value (α = {alpha})", _f(g_crit, 5)],
               ["p-value", format_p_value(p_val)],
               ["Suspect value", f"{_f(suspect)} (row {row})"]]),
    ]
    if is_outlier:
        blocks.append(warning(f"Outlier detected at x = {_f(suspect)} (p < α)."))
    else:
        blocks.append(success("No outlier detected (G ≤ critical)."))
    blocks.append(info(
        "Grubbs' test detects a single outlier; use Rosner's test for multiple outliers."))

    vals = list(r.get("values") or [])
    n = len(vals)
    if vals:
        colors = ["#E45756" if (i + 1) == row else "#4C78A8" for i in range(n)]
        sizes = [10 if (i + 1) == row else 5 for i in range(n)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(n)), y=vals, mode="markers",
                                 marker=dict(color=colors, size=sizes)))
        fig.add_hline(y=r.get("mean"), line_dash="dash", line_color="white",
                      annotation_text=f"Mean = {_f(r.get('mean'), 3)}")
        fig.update_layout(template="plotly_dark", height=380,
                          xaxis_title="Index",
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Data with outlier candidate highlighted")
        blocks.append(figure("Outlier plot", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{there are no outliers} \quad \text{vs} \quad H_1: \text{there is exactly one outlier}"),
        step(2, "Find the most extreme deviation from the mean",
             r"G = \frac{\max_i |x_i - \bar{x}|}{s}, \qquad s^2 = \frac{\sum (x_i - \bar{x})^2}{n-1}",
             subresult=f"Suspect value x = {_f(suspect)} (row {row}); s = {_f(r.get('sd'))}."),
        step(3, "Compute the Grubbs statistic",
             rf"G = \frac{{|x_{{(out)}} - \bar{{x}}|}}{{s}} = {_f(g, 5)}, \qquad \bar{{x}} = {_f(r.get('mean'))}"),
        step(4, "Compute the critical value",
             rf"G_{{crit}} = \frac{{n-1}}{{\sqrt{{n}}}} \sqrt{{\frac{{t^2}}{{n - 2 + t^2}}}} = {_f(g_crit, 5)}, \quad t = {_f(r.get('t_crit'))}"),
        step(5, "Find the p-value",
             rf"{format_p_value(p_val)}, \quad df = n - 2 = {n - 2}"),
        step(6, "Decision",
             (rf"G = {_f(g, 5)} > G_{{crit}} = {_f(g_crit, 5)} \rightarrow \text{{outlier detected.}}"
              if is_outlier else
              rf"G = {_f(g, 5)} \leq G_{{crit}} = {_f(g_crit, 5)} \rightarrow \text{{no outlier detected.}}")),
    ]
    return result("grubbs", "Grubbs' Test (Outlier Detection)", blocks,
                  steps=steps)


def _assemble_rosner(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    iters = list(r.get("iter") or [])
    r_i = list(r.get("r_i") or [])
    lambda_i = list(r.get("lambda_i") or [])
    suspect = list(r.get("suspect") or [])
    sig = list(r.get("sig") or [])
    n_sig = int(r.get("n_sig") or 0)

    rows = [[int(iters[i]), r_i[i], lambda_i[i], suspect[i],
             "Yes" if sig[i] else "No"] for i in range(len(iters))]
    blocks = [
        table("Rosner's Test (Generalized ESD)",
              [{"name": "Iteration", "type": "int"}, {"name": "Rᵢ", "type": "float", "format": ".4f"},
               {"name": "λᵢ", "type": "float", "format": ".4f"},
               {"name": "Suspect value", "type": "float", "format": ".4f"},
               {"name": "Significant", "type": "str"}],
              rows,
              footnote=f"α = {alpha}; iterative removal of extreme values."),
    ]
    blocks.append(
        warning(f"{n_sig} outlier(s) detected out of {len(rows)} iterations.")
        if n_sig > 0 else
        success(f"No outliers detected in {len(rows)} iterations."))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{there are no outliers} \quad \text{vs} \quad H_1: \text{there are up to } k \text{ outliers}"),
        step(2, "Iteratively standardize the most extreme remaining value",
             r"R_i = \frac{\max_j |x_j - \bar{x}^{(i)}|}{s^{(i)}}",
             subresult=f"Up to {len(rows)} iterations (max_outliers = {r.get('max_outliers')})."),
        step(3, "Compare each R_i against its critical value",
             r"\lambda_i = \frac{(n_i - i - 1)\, t}{\sqrt{(n_i - i - 1 + t^2)(n_i - i)}}, \quad t = t_{1 - \alpha/(n_i - i),\, n_i - i - 1}",
             table={"columns": ["Iteration", "R_i", "lambda_i", "Suspect value", "Significant"],
                    "data": [[str(int(iters[i])), num(r_i[i], ".4f"), num(lambda_i[i], ".4f"),
                              num(suspect[i], ".4f"), "Yes" if sig[i] else "No"]
                             for i in range(len(iters))]}),
        step(4, "Decision",
             (rf"{n_sig} \text{{ outlier(s) detected out of }} {len(rows)} \text{{ iterations.}}"
              if n_sig > 0 else
              rf"\text{{No outliers detected in }} {len(rows)} \text{{ iterations.}}")),
    ]
    return result("rosner", "Rosner's Test (Multiple Outlier Detection)", blocks,
                  steps=steps)


def _assemble_mahalanobis(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    p = int(r.get("p") or 0)
    md2 = list(r.get("md2") or [])
    p_md = list(r.get("p_md") or [])
    flags = list(r.get("flags") or [])
    top = list(r.get("top") or [])
    sig_count = int(r.get("sig_count") or 0)
    chi2_crit = r.get("chi2_crit")
    alpha_bonf = r.get("alpha_bonf")
    variables = list(r.get("variables") or [])

    rows = [[int(i), md2[i - 1], format_p_value(p_md[i - 1]),
             "Yes" if flags[i - 1] else "No"] for i in top]
    blocks = [
        table("Mahalanobis Distance (top 20)",
              [{"name": "Row", "type": "int"}, {"name": "D²", "type": "float", "format": ".3f"},
               {"name": "p-value", "type": "str"}, {"name": "Outlier", "type": "str"}],
              rows),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Outliers detected", f"{sig_count} / {n}"],
               ["Threshold α (Bonferroni)", num(alpha_bonf, ".5f")],
               [f"χ² critical ({p} df)", num(chi2_crit, ".2f")]]),
    ]
    blocks.append(
        warning(f"{sig_count} multivariate outlier(s) detected.")
        if sig_count > 0 else success("No multivariate outliers detected."))

    if md2:
        colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(n)), y=md2, mode="markers",
                                 marker=dict(color=colors, size=7)))
        fig.add_hline(y=chi2_crit, line_dash="dash", line_color="#E45756",
                      annotation_text=f"χ² threshold = {chi2_crit:.2f}")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                          yaxis_title="Mahalanobis D²")
        blocks.append(figure("Mahalanobis distances", fig))

        col1 = list(r.get("col1") or [])
        col2 = list(r.get("col2") or [])
        if col1 and col2:
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(x=col1, y=col2, mode="markers",
                                      marker=dict(color=colors, size=7)))
            fig2.update_layout(template="plotly_dark", height=400,
                               xaxis_title=variables[0] if variables else "x",
                               yaxis_title=variables[1] if len(variables) > 1 else "y",
                               title="First two variables with outliers highlighted")
            blocks.append(figure("Scatter", fig2))

    max_md2 = float(np.max(md2)) if md2 else float("nan")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the observation is not a multivariate outlier} \quad \text{vs} \quad H_1: \text{it is}",
             subresult=f"{n} observations on {p} variables."),
        step(2, "Compute the centroid and covariance matrix",
             r"\bar{x} = \frac{1}{n}\sum x_i, \qquad S = \frac{1}{n-1}\sum (x_i - \bar{x})(x_i - \bar{x})'",
             subresult=f"Largest squared distance D² = {_f(max_md2, 3)}."),
        step(3, "Compute the squared Mahalanobis distance",
             r"D_i^2 = (x_i - \bar{x})' S^{-1} (x_i - \bar{x}) \sim \chi^2_p"),
        step(4, "Apply the Bonferroni threshold",
             rf"p_i = 1 - \chi^2_{{{p}}}(D_i^2) < \alpha/n = {alpha_bonf:.5f}, \qquad \chi^2_{{crit}} = {chi2_crit:.2f}"),
        step(5, "Decision",
             (rf"{sig_count} \text{{ multivariate outlier(s) detected out of }} {n}."
              if sig_count > 0 else
              rf"\text{{No multivariate outliers detected out of }} {n}.")),
    ]
    return result("mahalanobis", "Mahalanobis Distance (Multivariate Outliers)", blocks,
                  steps=steps)


def _assemble_iqr(r: dict[str, Any], params: dict[str, Any]) -> dict:
    q1 = r.get("q1")
    q3 = r.get("q3")
    iqr = r.get("iqr")
    lo = r.get("lo")
    hi = r.get("hi")
    elo = r.get("elo")
    ehi = r.get("ehi")
    mild = list(r.get("mild") or [])
    extreme = list(r.get("extreme") or [])
    values = list(r.get("values") or [])
    n_out = int(r.get("n_mild") or 0)
    n_extreme = int(r.get("n_extreme") or 0)

    flagged = [i for i, m in enumerate(mild) if m]
    blocks = [
        table("IQR Outlier Detection",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Q1", _f(q1)], ["Q3", _f(q3)], ["IQR", _f(iqr)],
               ["Lower fence (1.5 IQR)", _f(lo)],
               ["Upper fence (1.5 IQR)", _f(hi)],
               ["Mild outliers", f"{n_out}"],
               ["Extreme outliers (3 IQR)", f"{n_extreme}"]]),
        table("Flagged Rows",
              [{"name": "Row", "type": "int"}, {"name": "Value", "type": "float", "format": ".4f"},
               {"name": "Severity", "type": "str"}],
              [[i + 1, values[i], "Extreme" if extreme[i] else "Mild"]
               for i in flagged[:20]],
              footnote="Showing first 20 flagged rows." if n_out > 20 else None),
    ]
    if n_out:
        blocks.append(warning(f"{n_out} observation(s) outside the 1.5×IQR fences."))
    else:
        blocks.append(success("No outliers detected by the IQR rule."))

    if values:
        colors = ["#E45756" if extreme[i] else "#F58518" if mild[i] else "#4C78A8"
                  for i in range(len(values))]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(len(values))), y=values, mode="markers",
                                 marker=dict(color=colors, size=6)))
        fig.add_hline(y=lo, line_dash="dash", line_color="#F58518",
                      annotation_text=f"Lower fence = {lo:.2f}")
        fig.add_hline(y=hi, line_dash="dash", line_color="#F58518",
                      annotation_text=f"Upper fence = {hi:.2f}")
        fig.update_layout(template="plotly_dark", height=400, xaxis_title="Row",
                          yaxis_title=str(params.get("dv") or "value"), title="IQR fences")
        blocks.append(figure("Outlier plot", fig))

    steps = [
        step(1, "Compute the quartiles and the interquartile range",
             r"Q_1 = P_{25}, \qquad Q_3 = P_{75}, \qquad IQR = Q_3 - Q_1",
             subresult=f"Q1 = {_f(q1)}, Q3 = {_f(q3)}, IQR = {_f(iqr)}."),
        step(2, "Form the fences",
             r"\text{lower} = Q_1 - 1.5\,IQR, \qquad \text{upper} = Q_3 + 1.5\,IQR",
             subresult=f"Mild fences: {_f(lo)} to {_f(hi)}; extreme (3×IQR): {_f(elo)} to {_f(ehi)}."),
        step(3, "Flag observations outside the fences",
             table={"columns": ["Row", "Value", "Severity"],
                    "data": [[str(i + 1), num(values[i], ".4f"),
                              "Extreme" if extreme[i] else "Mild"] for i in flagged[:20]]},
             subresult=f"{n_out} flagged row(s) shown (max 20)."),
        step(4, "Count observations outside the fences",
             (rf"{n_out} \text{{ observation(s) outside the }} 1.5 \times IQR \text{{ fences.}}"
              if n_out else r"\text{No outliers detected by the IQR rule.}")),
    ]
    return result("iqr_outliers", "IQR Method (Outlier Detection)", blocks,
                  steps=steps)


def _assemble_mcd(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    p = int(r.get("p") or 0)
    md = list(r.get("md") or [])
    top = list(r.get("top") or [])
    threshold = r.get("threshold")
    n_outliers = int(r.get("n_outliers") or 0)

    rows = [[int(i), md[i - 1], "Yes"] for i in top]
    blocks = [
        table("Robust Mahalanobis Distances (MCD)",
              [{"name": "Row", "type": "int"},
               {"name": "Robust Mahalanobis", "type": "float", "format": ".3f"},
               {"name": "Outlier", "type": "str"}],
              rows[:15] if rows else [["—", "—", "No outliers detected"]],
              footnote=f"Threshold: χ²({p}, {1 - alpha:.0%}) = {threshold:.3f}"),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Variables", f"{p}"],
               ["Observations", f"{n}"],
               ["Outliers detected", f"{n_outliers}"],
               ["Proportion", f"{n_outliers / n:.1%}" if n else "—"]]),
    ]
    if n_outliers:
        blocks.append(warning(f"{n_outliers} multivariate outlier(s) detected (α = {alpha})."))
    else:
        blocks.append(success("No multivariate outliers detected."))

    if md:
        flags = list(r.get("flags") or [])
        colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(n)), y=md, mode="markers",
                                 marker=dict(color=colors, size=5)))
        fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756",
                      annotation_text=f"χ²({p}) = {threshold:.2f}")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                          yaxis_title="Robust Mahalanobis distance")
        blocks.append(figure("Robust Mahalanobis distances", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{there are no multivariate outliers} \quad \text{vs} \quad H_1: \text{at least one exists}"),
        step(2, "Estimate a robust center and covariance with the MCD",
             r"\text{Minimum covariance determinant: the } h = \lfloor 0.75n \rfloor \text{ subset minimising } |\Sigma|",
             subresult=f"n = {n} observations, p = {p} variables."),
        step(3, "Compute the robust squared Mahalanobis distance for each row",
             r"D_i^2 = (x_i - \hat{\mu}_{MCD})^{T}\hat{\Sigma}_{MCD}^{-1}(x_i - \hat{\mu}_{MCD})"),
        step(4, "Apply the chi-square threshold",
             rf"D_i^2 > \chi^2_{{{p},\,{1 - alpha:.2f}}} = {threshold:.3f}",
             subresult=f"{n_outliers} of {n} observations are flagged."),
        step(5, "Flagged observations",
             table={"columns": ["Row", "Robust Mahalanobis", "Outlier"],
                    "data": [[str(r_[0]), str(r_[1]), str(r_[2])] for r_ in rows[:15]] if rows
                    else [["—", "—", "No outliers detected"]]}),
        step(6, "Decision",
             (rf"{n_outliers} \text{{ outlier(s) detected }} \rightarrow \text{{inspect them before modelling.}}"
              if n_outliers else
              r"\text{No observation exceeds the threshold } \rightarrow \text{no multivariate outliers.}")),
    ]
    return result("robust_outliers_mcd", "Robust Outlier Detection (MCD)", blocks,
                  steps=steps)


# =========================
# INFLUENCE
# =========================

def _assemble_cooks(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    k = int(r.get("k") or 0)
    cooks = list(r.get("cooks") or [])
    flags = list(r.get("flags") or [])
    top = list(r.get("top") or [])
    threshold = r.get("threshold")
    n_flag = int(r.get("n_flag") or 0)

    rows = [[int(i), cooks[i - 1], "Yes" if flags[i - 1] else "No"] for i in top]
    blocks = [
        table("Cook's Distance (top 10)",
              [{"name": "Row", "type": "int"}, {"name": "Cook's D", "type": "float", "format": ".4f"},
               {"name": "Influential", "type": "str"}],
              rows),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (4/n)", num(threshold, ".4f")],
               ["Influential rows", f"{n_flag} / {n}"]]),
    ]
    blocks.append(
        warning(f"{n_flag} influential observation(s) detected.")
        if n_flag else success("No influential observations detected."))
    if cooks:
        colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(n)), y=cooks, mode="markers",
                                 marker=dict(color=colors, size=6)))
        fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756",
                      annotation_text=f"4/n = {threshold:.3f}")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                          yaxis_title="Cook's distance")
        blocks.append(figure("Cook's distance", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation is influential} \quad \text{vs} \quad H_1: \text{at least one is}"),
        step(2, "Compute Cook's distance for every observation",
             r"D_i = \frac{\sum_{j=1}^{n}(\hat{y}_j - \hat{y}_{j(i)})^2}{p \cdot MSE}, \qquad p = k + 1",
             subresult=f"n = {n} observations, p = {k} parameters."),
        step(3, "Inspect the largest distances",
             table={"columns": ["Row", "Cook's D", "Influential"],
                    "data": [[str(int(i)), num(cooks[i - 1], ".4f"),
                              "Yes" if flags[i - 1] else "No"] for i in top]}),
        step(4, "Apply the threshold",
             rf"D_i > \frac{{4}}{{n}} = \frac{{4}}{{{n}}} = {threshold:.4f}",
             subresult=f"{n_flag} of {n} observations exceed the threshold."),
        step(5, "Decision",
             (rf"{n_flag} influential observation(s) detected \rightarrow \text{{review those rows.}}"
              if n_flag else
              r"\text{No observation exceeds } 4/n \rightarrow \text{no influential points.}")),
    ]
    return result("cooks_distance", "Cook's Distance (Influential Points)", blocks,
                  steps=steps)


def _assemble_dffits(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    k = int(r.get("k") or 0)
    dff = list(r.get("dff") or [])
    flags = list(r.get("flags") or [])
    top = list(r.get("top") or [])
    threshold = r.get("threshold")
    n_flag = int(r.get("n_flag") or 0)

    rows = [[int(i), dff[i - 1], "Yes" if flags[i - 1] else "No"] for i in top]
    blocks = [
        table("DFFITS (top 10)",
              [{"name": "Row", "type": "int"}, {"name": "DFFITS", "type": "float", "format": ".4f"},
               {"name": "Influential", "type": "str"}],
              rows),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (2√(p/n))", num(threshold, ".4f")],
               ["Influential rows", f"{n_flag} / {n}"]]),
    ]
    blocks.append(
        warning(f"{n_flag} influential observation(s) detected.")
        if n_flag else success("No influential observations detected."))
    if dff:
        colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(n)), y=dff, mode="markers",
                                 marker=dict(color=colors, size=6)))
        fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756")
        fig.add_hline(y=-threshold, line_dash="dash", line_color="#E45756")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                          yaxis_title="DFFITS")
        blocks.append(figure("DFFITS", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation is influential} \quad \text{vs} \quad H_1: \text{at least one is}"),
        step(2, "Compute DFFITS as the standardized change in the fitted value",
             r"DFFITS_i = \frac{\hat{y}_i - \hat{y}_{(i)}}{s_{(i)}\sqrt{h_{ii}}}",
             subresult=f"n = {n} observations, p = {k} parameters."),
        step(3, "Inspect the largest absolute values",
             table={"columns": ["Row", "DFFITS", "Influential"],
                    "data": [[str(int(i)), num(dff[i - 1], ".4f"),
                              "Yes" if flags[i - 1] else "No"] for i in top]}),
        step(4, "Apply the threshold",
             rf"|DFFITS_i| > 2\sqrt{{\frac{{k}}{{n}}}} = 2\sqrt{{\frac{{{k}}}{{{n}}}}} = {threshold:.4f}",
             subresult=f"{n_flag} of {n} observations exceed the threshold."),
        step(5, "Decision",
             (rf"{n_flag} influential observation(s) detected \rightarrow \text{{review those rows.}}"
              if n_flag else
              r"\text{No observation exceeds the threshold } \rightarrow \text{no influential points.}")),
    ]
    return result("dffits", "DFFITS (Influential Points)", blocks,
                  steps=steps)


def _assemble_leverage(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    k = int(r.get("k") or 0)
    h = list(r.get("h") or [])
    flags = list(r.get("flags") or [])
    top = list(r.get("top") or [])
    threshold = r.get("threshold")
    n_flag = int(r.get("n_flag") or 0)

    rows = [[int(i), h[i - 1], "Yes" if flags[i - 1] else "No"] for i in top]
    blocks = [
        table("Leverage (top 10)",
              [{"name": "Row", "type": "int"}, {"name": "Hat value", "type": "float", "format": ".4f"},
               {"name": "High leverage", "type": "str"}],
              rows),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (2p/n)", num(threshold, ".4f")],
               ["High-leverage rows", f"{n_flag} / {n}"]]),
    ]
    blocks.append(
        warning(f"{n_flag} high-leverage observation(s) detected.")
        if n_flag else success("No high-leverage observations detected."))
    if h:
        colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(n)), y=h, mode="markers",
                                 marker=dict(color=colors, size=6)))
        fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756",
                      annotation_text=f"2p/n = {threshold:.3f}")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                          yaxis_title="Leverage (hat value)")
        blocks.append(figure("Leverage", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation has high leverage} \quad \text{vs} \quad H_1: \text{at least one does}"),
        step(2, "Extract the diagonal of the hat matrix",
             r"H = X(X^{T}X)^{-1}X^{T}, \qquad 0 \leq h_{ii} \leq 1",
             subresult=f"Average leverage = k/n = {k}/{n} = {k / n:.4f}." if n else None),
        step(3, "Inspect the largest leverages",
             table={"columns": ["Row", "Hat value", "High leverage"],
                    "data": [[str(int(i)), num(h[i - 1], ".4f"),
                              "Yes" if flags[i - 1] else "No"] for i in top]}),
        step(4, "Apply the threshold",
             rf"h_{{ii}} > \frac{{2k}}{{n}} = \frac{{2 \times {k}}}{{{n}}} = {threshold:.4f}",
             subresult=f"{n_flag} of {n} observations exceed the threshold."),
        step(5, "Decision",
             (rf"{n_flag} high-leverage observation(s) detected \rightarrow \text{{check for unusual }} X."
              if n_flag else
              r"\text{No observation exceeds } 2k/n \rightarrow \text{no high-leverage points.}")),
    ]
    return result("leverage", "Leverage (Influential Points)", blocks,
                  steps=steps)


def _assemble_dfbetas(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    k = int(r.get("k") or 0)
    threshold = r.get("threshold")
    n_flagged = int(r.get("n_flagged") or 0)
    predictor_names = list(r.get("predictor_names") or [])
    max_abs = list(r.get("max_abs") or [])
    top_idx = list(r.get("top_idx") or [])
    max_signed = list(r.get("max_signed") or [])
    dfb_rows = list(r.get("dfb") or [])

    rows = [[predictor_names[j], _f(max_signed[j]) if j < len(max_signed) else "—",
             f"row {top_idx[j]}" if j < len(top_idx) else "—"] for j in range(k)]
    blocks = [
        table("DFBETAs (most influential per predictor)",
              [{"name": "Predictor", "type": "str"},
               {"name": "Max |DFBETA|", "type": "str"},
               {"name": "At row", "type": "str"}],
              rows),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (2/√n)", num(threshold, ".4f")],
               ["Flagged observations", f"{n_flagged} / {n * k}"]],
              footnote="DFBETA measures the standardized change in each coefficient when an observation is removed."),
    ]
    if n_flagged:
        blocks.append(warning(f"{n_flagged} DFBETA value(s) exceed the threshold — check these observations."))
    else:
        blocks.append(success("No influential observations detected by DFBETA."))

    if dfb_rows and k:
        cols = [[dfb_rows[i][j] for i in range(len(dfb_rows))] for j in range(k)]
        fig = go.Figure()
        for j in range(k):
            fig.add_trace(go.Scatter(
                x=list(range(n)), y=cols[j], mode="markers",
                name=predictor_names[j] if j < len(predictor_names) else f"b{j}",
                marker=dict(size=5, opacity=0.7)))
        fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756")
        fig.add_hline(y=-threshold, line_dash="dash", line_color="#E45756")
        fig.update_layout(template="plotly_dark", height=400, xaxis_title="Row",
                          yaxis_title="DFBETA")
        blocks.append(figure("DFBETAs", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation is influential on the coefficients} \quad \text{vs} \quad H_1: \text{at least one is}"),
        step(2, "Compute DFBETAS for each observation and coefficient",
             r"DFBETAS_{ij} = \frac{\hat{\beta}_j - \hat{\beta}_{j(i)}}{SE(\hat{\beta}_{j(i)})}",
             subresult=f"n = {n} observations, p = {k} parameters."),
        step(3, "Inspect the largest absolute DFBETA per coefficient",
             table={"columns": ["Predictor", "Max |DFBETA|", "At row"],
                    "data": [[str(r_[0]), str(r_[1]), str(r_[2])] for r_ in rows]}),
        step(4, "Apply the threshold",
             rf"|DFBETAS_{{ij}}| > \frac{{2}}{{\sqrt{{n}}}} = \frac{{2}}{{\sqrt{{{n}}}}} = {threshold:.4f}",
             subresult=f"{n_flagged} of {n * k} values exceed the threshold."),
        step(5, "Decision",
             (rf"{n_flagged} DFBETA value(s) exceed the threshold \rightarrow \text{{review those observations.}}"
              if n_flagged else
              r"\text{No value exceeds } 2/\sqrt{n} \rightarrow \text{no influential observations.}")),
    ]
    return result("dfbetas", "DFBETAs (Influential Points)", blocks,
                  steps=steps)


# =========================
# OTHER DIAGNOSTICS
# =========================

def _assemble_chi2_variance(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    s2 = r.get("s2")
    sigma0_sq = r.get("sigma0_sq")
    stat = r.get("stat")
    p = r.get("p_value")
    ci_lo = r.get("ci_low")
    ci_hi = r.get("ci_high")
    ci_pct = int((1 - alpha) * 100)

    blocks = [
        table("χ² Test for a Population Variance",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Sample variance (s²)", _f(s2)],
               ["Hypothesized σ₀²", _f(sigma0_sq)],
               ["χ²", _f(stat)], ["df", f"{n - 1}"],
               ["p-value", format_p_value(p)],
               [f"{ci_pct}% CI for σ²", f"[{_f(ci_lo)}, {_f(ci_hi)}]"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — population variance differs from {_f(sigma0_sq)} (p < {alpha}).",
                    f"Fail to reject H₀ — variance consistent with {_f(sigma0_sq)} (α = {alpha})."))
    values = list(r.get("values") or [])
    if values:
        vals = np.asarray(values, dtype=float)
        mu = float(np.mean(vals))
        sigma = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
        fig = go.Figure()
        fig.add_trace(go.Histogram(x=values, nbinsx=min(30, max(1, len(values) // 5)),
                                   marker_color="#4C78A8", opacity=0.7,
                                   histnorm="probability density", name="Observed"))
        if sigma > 0:
            xr = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
            pdf = np.exp(-0.5 * ((xr - mu) / sigma) ** 2) / (sigma * np.sqrt(2 * np.pi))
            fig.add_trace(go.Scatter(x=list(xr), y=list(pdf), mode="lines",
                                     line=dict(color="#E45756", width=2.5), name="Normal fit"))
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Value",
                          yaxis_title="Density", title="Histogram with normal curve")
        blocks.append(figure("Histogram", fig))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \sigma^2 = \sigma_0^2 = {_f(sigma0_sq)} \quad \text{{vs}} \quad H_1: \sigma^2 \neq \sigma_0^2"),
        step(2, "Compute the sample variance",
             r"s^2 = \frac{1}{n-1}\sum_{i=1}^{n}(x_i - \bar{x})^2",
             subresult=f"s² = {_f(s2)} with n = {n}."),
        step(3, "Form the chi-square statistic",
             rf"\chi^2 = \frac{{(n-1)s^2}}{{\sigma_0^2}} = {_f(stat)}",
             subresult=f"df = n - 1 = {n - 1}."),
        step(4, "Find the p-value", rf"{format_p_value(p)}"),
        step(5, "Compute the confidence interval for σ²",
             rf"\left[\frac{{(n-1)s^2}}{{\chi^2_{{1-\alpha/2}}}}, \frac{{(n-1)s^2}}{{\chi^2_{{\alpha/2}}}}\right] = [{_f(ci_lo)}, {_f(ci_hi)}]"),
        step(6, "Decision",
             (rf"{format_p_value(p)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if (p is not None and p < alpha)
              else rf"{format_p_value(p)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("chi2_variance", "χ² Test for a Population Variance", blocks,
                  steps=steps)


def _assemble_bartlett_sphericity(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    p = int(r.get("p") or 0)
    stat = r.get("stat")
    df_b = r.get("df")
    p_val = r.get("p_value")
    logdet = r.get("logdet")
    variables = list(r.get("variables") or [])
    R = list(r.get("R") or [])

    blocks = [
        table("Bartlett's Test of Sphericity",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["χ²", _f(stat)], ["df", f"{int(df_b)}"],
               ["p-value", format_p_value(p_val)], ["n", f"{n}"]]),
    ]
    blocks.append(
        _conclusion(p_val, alpha,
                    f"Reject H₀ — variables are correlated; factor analysis is appropriate (p < {alpha}).",
                    f"Fail to reject H₀ — correlation matrix is not different from identity (α = {alpha})."))
    if R:
        z = [[round(float(v), 2) for v in row] for row in R]
        fig = go.Figure(data=go.Heatmap(z=z, x=variables, y=variables,
                                        colorscale="RdBu_r", zmin=-1, zmax=1,
                                        text=z, texttemplate="%{text}"))
        fig.update_layout(template="plotly_dark", height=420, title="Correlation matrix")
        blocks.append(figure("Correlation matrix", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: R = I \text{ (the variables are uncorrelated)} \quad \text{vs} \quad H_1: R \neq I"),
        step(2, "Compute the determinant of the correlation matrix",
             r"|R| = \prod_{j=1}^{p} \lambda_j",
             subresult=f"ln|R| = {_f(logdet)} with n = {n}, p = {p}."),
        step(3, "Form the Bartlett statistic",
             rf"\chi^2 = -\left(n - 1 - \frac{{2p + 5}}{{6}}\right)\ln|R| = {_f(stat)}"),
        step(4, "Degrees of freedom", rf"df = \frac{{p(p-1)}}{{2}} = {int(df_b)}"),
        step(5, "Find the p-value", rf"p = P(\chi^2_{{{int(df_b)}}} > {_f(stat)}) = {format_p_value(p_val)}"),
        step(6, "Decision",
             (rf"{format_p_value(p_val)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (factor analysis appropriate).}}" if (p_val is not None and p_val < alpha)
              else rf"{format_p_value(p_val)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("bartlett_sphericity", "Bartlett's Test of Sphericity", blocks,
                  steps=steps)


def _assemble_mauchly(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    n = int(r.get("n") or 0)
    p = int(r.get("p") or 0)
    k = max(p - 1, 1)
    W = r.get("W")
    chi2 = r.get("chi2")
    df_m = r.get("df")
    p_m = r.get("p_value")
    eps_gg = r.get("eps_gg")
    eps_hf = r.get("eps_hf")
    eps_lower = r.get("eps_lower")
    rejected = p_m is not None and p_m < alpha

    blocks = [
        table("Mauchly's Test of Sphericity",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["W (sphericity)", _f(W, 6)],
               ["χ²", _f(chi2)],
               ["df", num(df_m, ".0f")],
               ["p-value", format_p_value(p_m)],
               ["Greenhouse-Geisser ε", _f(eps_gg)],
               ["Huynh-Feldt ε", _f(eps_hf)],
               ["Lower-bound ε", _f(eps_lower)]]),
    ]
    if rejected:
        blocks.append(warning(
            f"Sphericity is rejected ({format_p_value(p_m)}). Correct the repeated-measures "
            "degrees of freedom: Greenhouse-Geisser when ε < 0.75, Huynh-Feldt when ε ≥ 0.75."))
    else:
        blocks.append(info(
            f"Sphericity is not rejected ({format_p_value(p_m)}). Mauchly's test has low power "
            "in small samples, so many analysts report the Greenhouse-Geisser correction anyway."))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the covariance of the orthonormal contrasts is spherical} \quad \text{vs} \quad H_1: \text{sphericity is violated}"),
        step(2, "Covariance of the p - 1 orthonormal contrasts and Mauchly's W",
             r"W = \frac{|S_c|}{(\operatorname{tr}(S_c)/k)^{k}}, \quad k = p - 1",
             subresult=f"n = {n} subjects, p = {p} repeated measures, k = {k} contrasts, W = {_f(W, 6)}."),
        step(3, "Bartlett-corrected chi-square",
             rf"\chi^2 = -(n-1)\left(1 - \frac{{2k^2+k+2}}{{6k(n-1)}}\right)\ln W = {_f(chi2)}"),
        step(4, "Degrees of freedom and p-value",
             rf"df = \frac{{k(k+1)}}{{2}} - 1 = {num(df_m, '.0f')}, \qquad {format_p_value(p_m)}"),
        step(5, "Epsilon corrections",
             rf"\varepsilon_{{GG}} = {_f(eps_gg)}, \quad \varepsilon_{{HF}} = {_f(eps_hf)}, \quad \varepsilon_{{\min}} = 1/k = {_f(eps_lower)}"),
        step(6, "Decision",
             (rf"{format_p_value(p_m)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (use corrected df).}}" if rejected
              else rf"{format_p_value(p_m)} \geq \alpha = {alpha} \rightarrow \text{{sphericity not rejected.}}")),
    ]
    return result("mauchly_sphericity", "Mauchly's Test of Sphericity", blocks,
                  steps=steps)


_BUILDERS = {
    "grubbs": _assemble_grubbs,
    "rosner": _assemble_rosner,
    "mahalanobis": _assemble_mahalanobis,
    "iqr_outliers": _assemble_iqr,
    "robust_outliers_mcd": _assemble_mcd,
    "cooks_distance": _assemble_cooks,
    "dffits": _assemble_dffits,
    "leverage": _assemble_leverage,
    "dfbetas": _assemble_dfbetas,
    "chi2_variance": _assemble_chi2_variance,
    "bartlett_sphericity": _assemble_bartlett_sphericity,
    "mauchly_sphericity": _assemble_mauchly,
}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    """Dispatch an R payload to the builder that mirrors the Python layout."""
    builder = _BUILDERS.get(action)
    if builder is None:
        raise KeyError(f"no builder registered for action '{action}'")
    return builder(r, params)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "grubbs": {
        "action": "grubbs",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "rosner": {
        "action": "rosner",
        "roles": ["dv"],
        "options": ["max_outliers", "alpha"],
        "builder": assemble,
    },
    "mahalanobis": {
        "action": "mahalanobis",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "iqr_outliers": {
        "action": "iqr_outliers",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "robust_outliers_mcd": {
        "action": "robust_outliers_mcd",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "cooks_distance": {
        "action": "cooks_distance",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "dffits": {
        "action": "dffits",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "leverage": {
        "action": "leverage",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "dfbetas": {
        "action": "dfbetas",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "chi2_variance": {
        "action": "chi2_variance",
        "roles": ["dv"],
        "options": ["sigma0", "alpha"],
        "builder": assemble,
    },
    "bartlett_sphericity": {
        "action": "bartlett_sphericity",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "mauchly_sphericity": {
        "action": "mauchly_sphericity",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": assemble,
    },
}
