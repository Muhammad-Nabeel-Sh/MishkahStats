"""Trial Design calculator (Phase R7) — group-sequential, prediction-model and
cluster-randomised sample-size/power designs, computed in R.

Surfaced through the generic calculator endpoints
(``/api/calculators/trial_design/spec`` and ``.../calculate``); the frontend
Trial Design page renders the spec-driven form. R actions live in
``engine/r_scripts/trial_design.R``.
"""

from __future__ import annotations

from typing import Any

import r_bridge
from r_bridge import RComputationError, RNotAvailable
from results import error_result, figure, info, result, success, table, text, warning


def _num(default: float, minimum: float | None = None, maximum: float | None = None,
         step: float = 1.0) -> dict:
    p = {"kind": "number", "default": default, "step": step}
    if minimum is not None:
        p["min"] = minimum
    if maximum is not None:
        p["max"] = maximum
    return p


def _select(default: str, options: list[tuple[str, str]]) -> dict:
    return {"kind": "select", "default": default,
            "options": [{"value": v, "label": l} for v, l in options]}


def _p(name: str, label: str, **kw) -> dict:
    return {"name": name, "label": label, **kw}


SPEC: dict[str, Any] = {
    "meta": {
        "label": "Trial Design",
        "description": (
            "Group-sequential boundaries, prediction-model sample size, and "
            "cluster-randomised power (R: gsDesign / pmsampsize / WebPower)."
        ),
    },
    "methods": {
        "group_sequential": {
            "label": "Group-sequential design",
            "description": "Alpha-spending boundaries and sample size per interim analysis (gsDesign).",
            "action": "gs_design",
            "params": [
                _p("alpha", "One/two-sided α", **_num(0.025, 0.001, 0.2, 0.005)),
                _p("power", "Target power (1−β)", **_num(0.9, 0.5, 0.999, 0.01)),
                _p("sided", "Sided", **_select("1", [("1", "One-sided"), ("2", "Two-sided")])),
                _p("effect", "Standardised effect (δ/σ)", **_num(0.2, 0.01, 5.0, 0.01)),
                _p("k", "Number of analyses (k)", **_num(3, 2, 10, 1)),
                _p("spending", "Alpha spending", **_select("OF", [
                    ("OF", "O'Brien-Fleming"), ("Pocock", "Pocock"),
                    ("Power", "Power family"), ("Linear", "Linear")])),
            ],
        },
        "prediction_model": {
            "label": "Prediction-model sample size",
            "description": "Minimum sample size for a clinical prediction model (pmsampsize).",
            "action": "pmsampsize",
            "params": [
                _p("type", "Outcome type", **_select("b", [
                    ("b", "Binary"), ("c", "Continuous"), ("s", "Survival")])),
                _p("parameters", "Candidate predictor parameters", **_num(20, 1, 200, 1)),
                _p("shrinkage", "Target shrinkage", **_num(0.9, 0.5, 0.99, 0.01)),
                _p("csrsquared", "Cox-Snell R²", **_num(0.288, 0.01, 0.99, 0.01),
                   **{"when": {"type": ["b", "s"]}}),
                _p("cstatistic", "C-statistic (optional)", **_num(0.0, 0.0, 1.0, 0.01),
                   **{"when": {"type": "b"}}),
                _p("prevalence", "Outcome prevalence", **_num(0.174, 0.001, 0.9, 0.001),
                   **{"when": {"type": "b"}}),
                _p("rsquared", "R² (continuous)", **_num(0.288, 0.001, 0.99, 0.01),
                   **{"when": {"type": "c"}}),
                _p("intercept", "Intercept", **_num(0.0, -100, 100, 0.1),
                   **{"when": {"type": "c"}}),
                _p("sd", "Outcome SD", **_num(1.0, 0.001, 1000, 0.1),
                   **{"when": {"type": "c"}}),
                _p("rate", "Event rate (per unit time)", **_num(0.05, 0.0001, 1, 0.001),
                   **{"when": {"type": "s"}}),
                _p("timepoint", "Time point", **_num(12, 0.1, 1000, 1),
                   **{"when": {"type": "s"}}),
                _p("meanfup", "Mean follow-up", **_num(12, 0.1, 1000, 1),
                   **{"when": {"type": "s"}}),
            ],
        },
        "cluster_rct": {
            "label": "Cluster-randomised trial",
            "description": "Power or number of clusters for a parallel cluster RCT (WebPower).",
            "action": "crt_power",
            "params": [
                _p("solve_for", "Solve for", **_select("power", [
                    ("power", "Power"), ("n", "Number of clusters per arm")])),
                _p("n_clusters", "Clusters per arm", **_num(20, 2, 10000, 1),
                   **{"when": {"solve_for": "power"}}),
                _p("cluster_size", "Subjects per cluster (J)", **_num(10, 2, 10000, 1)),
                _p("effect", "Effect size (f)", **_num(0.25, 0.001, 5, 0.01)),
                _p("icc", "Intra-cluster correlation (ICC)", **_num(0.05, 0.0, 0.99, 0.01)),
                _p("power", "Target power", **_num(0.8, 0.5, 0.999, 0.01),
                   **{"when": {"solve_for": "n"}}),
                _p("alpha", "α", **_num(0.05, 0.001, 0.2, 0.005)),
            ],
        },
    },
}


def _result_blocks_gs(r: dict[str, Any]) -> list[dict]:
    looks = r.get("looks", [])
    rows = [[lk["look"], f"{lk['timing']:.3f}", f"{lk['upper_z']:.4f}",
             ("—" if lk.get("lower_z") is None else f"{lk['lower_z']:.4f}"),
             f"{lk['nominal_p']:.5f}", f"{lk['alpha_spent']:.5f}",
             f"{lk['n']:.1f}"] for lk in looks]
    blocks: list[dict] = [
        table(
            "Group-sequential design",
            [{"name": "Look", "type": "int"},
             {"name": "Information", "type": "str"},
             {"name": "Upper Z", "type": "str"},
             {"name": "Lower Z", "type": "str"},
             {"name": "Nominal p", "type": "str"},
             {"name": "Cum. α spent", "type": "str"},
             {"name": "N", "type": "str"}],
            rows,
            footnote=(f"{r['spending']} spending, k = {r['k']}, "
                      f"α = {r['alpha']}, power = {r['power']:.0%}."),
        ),
    ]
    import plotly.graph_objects as go

    timing = [lk["timing"] for lk in looks]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=timing, y=[lk["upper_z"] for lk in looks],
                             mode="lines+markers", name="Upper boundary",
                             line=dict(color="#E45756")))
    if all(lk.get("lower_z") is not None for lk in looks):
        fig.add_trace(go.Scatter(x=timing, y=[lk["lower_z"] for lk in looks],
                                 mode="lines+markers", name="Lower boundary",
                                 line=dict(color="#4C78A8")))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="Information fraction",
                      yaxis_title="Z boundary",
                      title="Group-sequential boundaries")
    blocks.append(figure("Boundary plot", fig))

    fixed_n = r.get("fixed_n")
    blocks.append(info(
        f"Maximum sample size N = {r['max_n']:.0f} "
        f"(fixed-design N = {fixed_n:.0f}; inflation = {r['inflation']:.3f})."
        if fixed_n else f"Maximum sample size N = {r['max_n']:.0f}."))
    return blocks


def _result_blocks_pmsa(r: dict[str, Any]) -> list[dict]:
    rows = [["Sample size", f"{r['sample_size']:.0f}"],
            ["Predictor parameters", f"{r['parameters']:.0f}"]]
    if r.get("events") is not None:
        rows.append(["Expected events", f"{r['events']:.1f}"])
    if r.get("epp") is not None:
        rows.append(["Events per parameter (EPP)", f"{r['epp']:.1f}"])
    if r.get("shrinkage") is not None:
        rows.append(["Target shrinkage", f"{r['shrinkage']:.2f}"])
    if r.get("rsquared") is not None:
        rows.append(["R² used", f"{r['rsquared']:.3f}"])
    return [
        table(
            f"Prediction-model sample size ({r['type']})",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="pmsampsize (Riley et al.) minimum sample size for model development.",
        ),
        success(f"Minimum sample size: {r['sample_size']:.0f}."),
    ]


def _result_blocks_crt(r: dict[str, Any]) -> list[dict]:
    rows = [
        ["Clusters per arm", f"{r['n_clusters']:.0f}"],
        ["Subjects per cluster", f"{r['cluster_size']:.0f}"],
        ["Total N", f"{r['total_n']:.0f}"],
        ["Design effect (1+(J−1)ICC)", f"{r['design_effect']:.3f}"],
        ["Effective N", f"{r['effective_n']:.1f}"],
        ["Effect size (f)", f"{r['effect']:.3f}"],
        ["ICC", f"{r['icc']:.3f}"],
        ["α", f"{r['alpha']:.3f}"],
        ["Power", f"{r['power']:.3f}"],
    ]
    return [
        table(
            "Cluster-randomised trial",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="WebPower::wp.crt2arm (two-arm parallel cluster design).",
        ),
        success(f"Power = {r['power']:.1%}."
                if r["solve_for"] == "power"
                else f"Required clusters per arm = {r['n_clusters']:.0f} for "
                     f"{r['power']:.0%} power."),
    ]


_BUILDERS = {
    "gs_design": _result_blocks_gs,
    "pmsampsize": _result_blocks_pmsa,
    "crt_power": _result_blocks_crt,
}
_TITLES = {
    "gs_design": "Group-sequential design",
    "pmsampsize": "Prediction-model sample size",
    "crt_power": "Cluster-randomised trial",
}


def trial_design_calculate(params: dict) -> dict:
    method = params.get("method")
    spec = SPEC["methods"].get(method)
    if spec is None:
        return result("trial_design", "Trial Design",
                      [warning(f"Unknown method: {method!r}")])

    action = spec["action"]
    payload: dict[str, Any] = {k: v for k, v in params.items() if k != "method"}
    if action == "gs_design":
        power = float(payload.pop("power", 0.9))
        payload["beta"] = max(0.001, 1.0 - power)
    if action == "pmsampsize":
        # Drop options irrelevant to the chosen outcome type.
        keep = {
            "b": {"csrsquared", "cstatistic", "prevalence"},
            "c": {"rsquared", "intercept", "sd"},
            "s": {"csrsquared", "nagrsquared", "rate", "timepoint", "meanfup"},
        }.get(str(payload.get("type")), set())
        for key in ("csrsquared", "cstatistic", "prevalence", "rsquared",
                    "intercept", "sd", "rate", "timepoint", "meanfup"):
            if key not in keep:
                payload.pop(key, None)

    try:
        raw = r_bridge.run_r(action, payload, timeout=120)
    except RNotAvailable as exc:
        return error_result("trial_design", f"R runtime unavailable: {exc}")
    except RComputationError as exc:
        return result("trial_design", "Trial Design",
                      [warning("; ".join(exc.errors))])

    builder = _BUILDERS.get(action)
    blocks = builder(raw) if builder else [text(f"R action '{action}' completed.")]
    return result("trial_design", _TITLES.get(action, "Trial Design"), blocks,
                  steps=[])


# Self-register with the calculator registry.
from calculators import register  # noqa: E402

register("trial_design", SPEC, trial_design_calculate)
