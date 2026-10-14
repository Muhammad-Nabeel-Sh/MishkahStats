"""Bayesian result assembly (R-backed via BayesFactor).

Maps the raw R payload (``engine/r_scripts/bayes.R``) into the app's result
contract: Bayes factor + evidence label, posterior summary, and a credible-
interval forest plot.
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, success, table, warning

ACTION_TITLES = {
    "bayes_ttest": "Bayesian t-test",
    "bayes_anova": "Bayesian ANOVA",
    "bayes_regression": "Bayesian Linear Regression",
    "bayes_correlation": "Bayesian Correlation",
    "bayes_proportion": "Bayesian Binomial Test",
}

CITATIONS = {
    "BayesFactor": "Morey RD, Rouder JN. BayesFactor: Computation of Bayes factors for common designs. R package.",
    "jeffreys": "Jeffreys H. Theory of Probability. 3rd ed. Oxford University Press; 1961.",
}


def _evidence(bf10: float) -> tuple[str, str]:
    """Jeffreys' evidence label and the callout kind."""
    if bf10 is None or not math.isfinite(bf10):
        return "undetermined", "info"
    if bf10 >= 100:
        return "extreme evidence for H₁", "success"
    if bf10 >= 30:
        return "very strong evidence for H₁", "success"
    if bf10 >= 10:
        return "strong evidence for H₁", "success"
    if bf10 >= 3:
        return "moderate evidence for H₁", "success"
    if bf10 > 1:
        return "anecdotal evidence for H₁", "info"
    bf01 = 1 / bf10 if bf10 > 0 else float("inf")
    if bf01 >= 100:
        return "extreme evidence for H₀", "info"
    if bf01 >= 10:
        return "strong evidence for H₀", "info"
    if bf01 >= 3:
        return "moderate evidence for H₀", "info"
    return "anecdotal evidence for H₀", "info"


def _forest(rows: list[dict[str, Any]], title: str) -> go.Figure:
    terms = [str(r.get("term")) for r in rows]
    med = [r.get("median") for r in rows]
    lo = [r.get("ci_low") for r in rows]
    hi = [r.get("ci_high") for r in rows]
    k = len(terms)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=med, y=list(range(k)), mode="markers", name="Posterior median",
        marker=dict(color="#4C78A8", size=10),
        error_x=dict(
            type="data", symmetric=False,
            array=[(h - m) if (h is not None and m is not None) else 0 for h, m in zip(hi, med)],
            arrayminus=[(m - l) if (l is not None and m is not None) else 0 for l, m in zip(lo, med)],
            color="#4C78A8",
        ),
    ))
    fig.add_vline(x=0, line_dash="dash", line_color="#888")
    fig.update_layout(
        template="plotly_dark", height=max(260, 60 + 40 * k),
        title=title, xaxis_title="posterior estimate (95% credible interval)",
        yaxis=dict(tickmode="array", tickvals=list(range(k)), ticktext=terms),
    )
    return fig


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    title = ACTION_TITLES.get(action, f"Bayesian: {action}")
    bf10 = r.get("bf10")
    bf01 = r.get("bf01")
    rows = list(r.get("posterior") or [])
    label, kind = _evidence(bf10)

    def _fmt(x: Any) -> str:
        try:
            return f"{float(x):.4g}"
        except (TypeError, ValueError):
            return "—"

    blocks = [
        table(
            "Bayes factor",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["BF₁₀ (evidence for H₁)", _fmt(bf10)],
                ["BF₀₁ (evidence for H₀)", _fmt(bf01)],
                ["Evidence (Jeffreys)", label],
                ["Method", str(r.get("method", "BayesFactor"))],
                ["n", str(r.get("n", "—"))],
                ["Posterior draws", str(r.get("iterations", "—"))],
            ],
            footnote="BF₁₀ > 1 favours the alternative; < 1 favours the null. "
                     "Unlike a p-value, a BF can support H₀.",
        ),
    ]
    if rows:
        blocks.append(table(
            "Posterior summary (95% credible interval)",
            [{"name": "Parameter", "type": "str"}, {"name": "Mean", "type": "float", "format": ".4f"},
             {"name": "Median", "type": "float", "format": ".4f"},
             {"name": "2.5%", "type": "float", "format": ".4f"},
             {"name": "97.5%", "type": "float", "format": ".4f"}],
            [[str(x.get("term")), x.get("mean"), x.get("median"), x.get("ci_low"), x.get("ci_high")]
             for x in rows],
            footnote="A credible interval has the direct reading “95% probability the "
                     "parameter lies here”.",
        ))
        blocks.append(figure("Posterior (credible intervals)", _forest(rows, title)))

    callout = {
        "success": success, "info": info, "warning": warning,
    }.get(kind, info)
    blocks.append(callout(f"**{label}** (BF₁₀ = {_fmt(bf10)})."))

    steps = [
        step(1, "Bayes factor",
             r"BF_{10} = \frac{p(\text{data}\mid H_1)}{p(\text{data}\mid H_0)} = " + _fmt(bf10)),
        step(2, "Posterior",
             r"p(\theta\mid y) \propto p(y\mid\theta)\,p(\theta)"),
        step(3, "Evidence label (Jeffreys)",
             subresult=label),
    ]
    return result(f"r_{action}", title, blocks, steps=steps)
