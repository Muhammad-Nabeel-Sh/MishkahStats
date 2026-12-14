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
            "cluster-randomised power (R: gsDesign / pmsampsize / pmvalsampsize / WebPower)."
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
        "prediction_validation": {
            "label": "Prediction-model external validation",
            "description": ("Minimum sample size to validate an existing prediction model for a binary "
                            "outcome in new data: precise O/E, calibration slope, C-statistic and "
                            "(optionally) net benefit (pmvalsampsize; Riley et al. 2021)."),
            "action": "pmvalsampsize",
            "params": [
                _p("prevalence", "Outcome prevalence in the validation population", **_num(0.1, 0.001, 0.9, 0.001)),
                _p("cstatistic", "Anticipated C-statistic", **_num(0.75, 0.51, 0.99, 0.01)),
                _p("lp", "Linear-predictor distribution", **_select("normal", [
                    ("normal", "Normal (mean, SD)"), ("beta", "Beta (on the risk scale)")])),
                _p("lp_mean", "LP mean (log-odds scale)", **_num(-2.0, -20, 20, 0.1), **{"when": {"lp": "normal"}}),
                _p("lp_sd", "LP SD", **_num(1.5, 0.01, 20, 0.1), **{"when": {"lp": "normal"}}),
                _p("lp_a", "Beta shape a", **_num(1.0, 0.01, 1000, 0.1), **{"when": {"lp": "beta"}}),
                _p("lp_b", "Beta shape b", **_num(9.0, 0.01, 1000, 0.1), **{"when": {"lp": "beta"}}),
                _p("oe", "Anticipated O/E", **_num(1.0, 0.1, 10, 0.01)),
                _p("oeciwidth", "Target 95% CI width for O/E", **_num(0.2, 0.01, 5, 0.01)),
                _p("cslope", "Anticipated calibration slope", **_num(1.0, 0.1, 5, 0.01)),
                _p("csciwidth", "Target 95% CI width for the calibration slope", **_num(0.2, 0.01, 5, 0.01)),
                _p("cstatciwidth", "Target 95% CI width for the C-statistic", **_num(0.1, 0.01, 1, 0.01)),
                _p("threshold", "Risk threshold for net benefit (0 = skip)", **_num(0.0, 0.0, 0.99, 0.01)),
                _p("sensitivity", "Anticipated sensitivity at the threshold", **_num(0.8, 0.01, 0.99, 0.01)),
                _p("specificity", "Anticipated specificity at the threshold", **_num(0.6, 0.01, 0.99, 0.01)),
                _p("nbciwidth", "Target 95% CI width for standardised net benefit", **_num(0.2, 0.01, 2, 0.01)),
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
        "stepped_wedge": {
            "label": "Stepped-wedge cluster design",
            "description": "Power for a complete stepped-wedge cluster design (swdpwr).",
            "action": "stepped_wedge",
            "params": [
                _p("K", "Number of clusters (K)", **_num(8, 3, 60, 1)),
                _p("family", "Outcome family", **_select("binomial", [
                    ("binomial", "Binary"), ("gaussian", "Continuous")])),
                _p("type", "Design", **_select("cross-sectional", [
                    ("cross-sectional", "Cross-sectional"), ("closed", "Closed cohort")])),
                _p("meanresponse_start", "Baseline mean (period 1)", **_num(0.3, 0.001, 0.99, 0.01)),
                _p("effect", "Treatment effect (β)", **_num(0.5, -5, 5, 0.01)),
                _p("typeIerror", "Type I error (α)", **_num(0.05, 0.001, 0.2, 0.005)),
            ],
        },
        "mixed_power": {
            "label": "Mixed-model simulation power",
            "description": "Simulation-based power for a random-intercept model (simr).",
            "action": "mixed_power",
            "params": [
                _p("family", "Outcome family", **_select("gaussian", [
                    ("gaussian", "Gaussian"), ("binomial", "Binary"),
                    ("poisson", "Count")])),
                _p("n_clusters", "Number of clusters", **_num(30, 3, 2000, 1)),
                _p("cluster_size", "Subjects per cluster", **_num(10, 2, 1000, 1)),
                _p("effect", "Fixed effect (slope)", **_num(0.3, 0.01, 5, 0.01)),
                _p("icc", "Intra-cluster correlation (ICC)", **_num(0.2, 0.0, 0.95, 0.01)),
                _p("nsim", "Simulations", **_num(100, 10, 2000, 10)),
                _p("alpha", "α", **_num(0.05, 0.001, 0.2, 0.005)),
                _p("seed", "Random seed", **_num(20261009, 1, 1e9, 1)),
            ],
        },
        "sem_power": {
            "label": "SEM power (RMSEA)",
            "description": "Power / sample size for structural equation models via RMSEA (WebPower).",
            "action": "sem_power",
            "params": [
                _p("solve_for", "Solve for", **_select("power", [
                    ("power", "Power"), ("n", "Sample size")])),
                _p("n", "Sample size", **_num(200, 20, 100000, 10),
                   **{"when": {"solve_for": "power"}}),
                _p("power", "Target power", **_num(0.8, 0.5, 0.999, 0.01),
                   **{"when": {"solve_for": "n"}}),
                _p("df", "Model degrees of freedom", **_num(20, 1, 1000, 1)),
                _p("rmsea0", "RMSEA under H0", **_num(0.05, 0.0, 1, 0.005)),
                _p("rmsea1", "RMSEA under H1", **_num(0.08, 0.0, 1, 0.005)),
                _p("type", "Test", **_select("close", [
                    ("close", "Close fit"), ("notclose", "Not-close fit")])),
                _p("alpha", "α", **_num(0.05, 0.001, 0.2, 0.005)),
            ],
        },
        "mediation_power": {
            "label": "Mediation power",
            "description": "Power / sample size for the indirect effect a·b (WebPower).",
            "action": "mediation_power",
            "params": [
                _p("solve_for", "Solve for", **_select("power", [
                    ("power", "Power"), ("n", "Sample size")])),
                _p("n", "Sample size", **_num(100, 10, 100000, 5),
                   **{"when": {"solve_for": "power"}}),
                _p("power", "Target power", **_num(0.8, 0.5, 0.999, 0.01),
                   **{"when": {"solve_for": "n"}}),
                _p("a", "Path a (X→M)", **_num(0.5, 0.01, 5, 0.05)),
                _p("b", "Path b (M→Y)", **_num(0.5, 0.01, 5, 0.05)),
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


def _result_blocks_pmval(r: dict[str, Any]) -> list[dict]:
    crit = r.get("criteria") or []
    if isinstance(crit, dict):
        crit = [crit]
    rows = [[c["criterion"].replace("Criteria", "Criterion"), f"{c['n']:.0f}", f"{c['perf']:.3g}",
             f"{c['se']:.4f}", f"{c['width']:.3g}"] for c in crit]
    return [
        table("External-validation sample size (binary outcome)",
              [{"name": "Criterion", "type": "str"}, {"name": "Sample size", "type": "str"},
               {"name": "Anticipated value", "type": "str"}, {"name": "Target SE", "type": "str"},
               {"name": "Target CI width", "type": "str"}], rows,
              footnote=("pmvalsampsize (Riley et al., 2021): the final sample size is the largest of the "
                        "criteria, so every performance measure is estimated precisely. Calibration-slope "
                        "and net-benefit criteria use a simulated linear predictor (10⁶ draws, seed 123456).")),
        success(f"Minimum validation sample size: {r['sample_size']:.0f} "
                f"(about {r['events']:.0f} events at prevalence {r['prevalence']:g})."),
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


def _result_blocks_mixed(r: dict[str, Any]) -> list[dict]:
    rows = [
        ["Estimated power", f"{r['power']:.1%}"],
        ["95% CI", f"[{r['ci_low']:.1%}, {r['ci_high']:.1%}]"],
        ["Simulations", f"{r['nsim']} ({r.get('n_valid', r['nsim'])} valid)"],
        ["Clusters / size", f"{r['n_clusters']:.0f} × {r['cluster_size']:.0f}"],
        ["Total N", f"{r['total_n']:.0f}"],
        ["Family", r["family"]],
        ["Fixed effect", f"{r['effect']:.3f}"],
        ["ICC", f"{r['icc']:.3f}"],
    ]
    return [
        table("Mixed-model simulation power (simr)",
              [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
              rows,
              footnote="Monte-Carlo power for the fixed effect (random-intercept model)."),
        success(f"Estimated power = {r['power']:.1%} "
                f"({r['ci_low']:.1%}–{r['ci_high']:.1%})."),
    ]


def _result_blocks_swd(r: dict[str, Any]) -> list[dict]:
    rows = [
        ["Power", f"{r['power']:.3f}"],
        ["Clusters (K)", f"{r['K']:.0f}"],
        ["Periods", f"{r['periods']:.0f}"],
        ["Design", r["type"]],
        ["Family", r["family"]],
        ["Baseline mean", f"{r['meanresponse_start']:.3f}"],
        ["Treatment effect (β)", f"{r['effect']:.3f}"
         if r.get("effect") is not None else "—"],
        ["Type I error", f"{r['typeIerror']:.3f}"],
    ]
    return [
        table("Stepped-wedge cluster design (swdpwr)",
              [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
              rows,
              footnote="Complete stepped-wedge design; cluster i switches after period i."),
        success(f"Power = {r['power']:.1%} for K = {r['K']:.0f} clusters "
                f"over {r['periods']:.0f} periods."),
    ]


def _result_blocks_sem(r: dict[str, Any]) -> list[dict]:
    primary = ("Power" if r["solve_for"] == "power" else "Sample size")
    primary_val = (f"{r['power']:.3f}" if r["solve_for"] == "power"
                   else f"{r['n']:.0f}")
    rows = [
        [primary, primary_val],
        ["Sample size (n)", f"{r['n']:.0f}"],
        ["Model df", f"{r['df']:.0f}"],
        ["RMSEA (H0)", f"{r['rmsea0']:.3f}"],
        ["RMSEA (H1)", f"{r['rmsea1']:.3f}"],
        ["Test", r["type"]],
        ["α", f"{r['alpha']:.3f}"],
        ["Power", f"{r['power']:.3f}"],
    ]
    return [
        table("SEM power (RMSEA)",
              [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
              rows, footnote="WebPower::wp.sem.rmsea."),
        success(f"{primary} = {primary_val}."),
    ]


def _result_blocks_mediation(r: dict[str, Any]) -> list[dict]:
    primary = ("Power" if r["solve_for"] == "power" else "Sample size")
    primary_val = (f"{r['power']:.3f}" if r["solve_for"] == "power"
                   else f"{r['n']:.0f}")
    rows = [
        [primary, primary_val],
        ["Sample size (n)", f"{r['n']:.0f}"],
        ["Power", f"{r['power']:.3f}"],
        ["Path a (X→M)", f"{r['a']:.3f}"],
        ["Path b (M→Y)", f"{r['b']:.3f}"],
        ["Indirect effect a·b", f"{r['indirect_effect']:.3f}"],
        ["α", f"{r['alpha']:.3f}"],
    ]
    return [
        table("Mediation power",
              [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
              rows, footnote="WebPower::wp.mediation (indirect effect a·b)."),
        success(f"{primary} = {primary_val}."),
    ]


_BUILDERS = {
    "gs_design": _result_blocks_gs,
    "pmsampsize": _result_blocks_pmsa,
    "pmvalsampsize": _result_blocks_pmval,
    "crt_power": _result_blocks_crt,
    "mixed_power": _result_blocks_mixed,
    "stepped_wedge": _result_blocks_swd,
    "sem_power": _result_blocks_sem,
    "mediation_power": _result_blocks_mediation,
}
_TITLES = {
    "gs_design": "Group-sequential design",
    "pmsampsize": "Prediction-model sample size",
    "pmvalsampsize": "Prediction-model external validation",
    "crt_power": "Cluster-randomised trial",
    "mixed_power": "Mixed-model simulation power",
    "stepped_wedge": "Stepped-wedge cluster design",
    "sem_power": "SEM power (RMSEA)",
    "mediation_power": "Mediation power",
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

    if action == "pmvalsampsize":
        lp = str(payload.get("lp", "normal"))
        keep_lp = {"normal": {"lp_mean", "lp_sd"}, "beta": {"lp_a", "lp_b"}}.get(lp, set())
        for key in ("lp_mean", "lp_sd", "lp_a", "lp_b"):
            if key not in keep_lp:
                payload.pop(key, None)
        if not float(payload.get("threshold") or 0) > 0:
            for key in ("threshold", "sensitivity", "specificity", "nbciwidth"):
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
