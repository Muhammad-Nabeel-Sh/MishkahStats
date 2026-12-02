"""Laboratory quality control: Levey-Jennings charts, Westgard multirules, sigma metrics.

Each control result is scored as z = (value - target mean) / target SD, using the
control material's established mean and SD (or, when not given, the mean and SD
of the baseline runs). The Westgard rules (Westgard et al. 1981) are applied in
order of time, per control material, and within each run across materials:

    1-2s  warning: one result beyond 2 SD
    1-3s  reject: one result beyond 3 SD (random error)
    2-2s  reject: two consecutive results beyond 2 SD on the same side
          (across runs for one material, or across materials in one run)
    R-4s  reject: in one run, one result above +2 SD and another below -2 SD
    4-1s  reject: four consecutive results beyond 1 SD on the same side
    10-x  reject: ten consecutive results on the same side of the mean

The sigma metric (Westgard & Westgard 2006) is (TEa - |bias|) / CV, all in percent
of the target: 6 or more is world class, below 3 is poor.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from results import error_result, figure, info, result, step, table, warning

RULES = ["1-3s", "2-2s", "R-4s", "4-1s", "10-x"]


def _same_side_run(z: np.ndarray, i: int, k: int, limit: float) -> bool:
    if i + 1 < k:
        return False
    window = z[i - k + 1: i + 1]
    return bool(np.all(window > limit) or np.all(window < -limit))


def westgard(z: np.ndarray, runs: np.ndarray | None = None, materials: np.ndarray | None = None) -> list[list[str]]:
    """Rules violated at each result (z scores in time order)."""
    n = len(z)
    hits: list[list[str]] = [[] for _ in range(n)]
    mats = materials if materials is not None else np.zeros(n, dtype=object)
    for m in pd.unique(mats):
        idx = np.flatnonzero(mats == m)
        zm = z[idx]
        for pos, i in enumerate(idx):
            if abs(zm[pos]) > 3:
                hits[i].append("1-3s")
            if _same_side_run(zm, pos, 2, 2):
                hits[i].append("2-2s")
            if _same_side_run(zm, pos, 4, 1):
                hits[i].append("4-1s")
            if _same_side_run(zm, pos, 10, 0):
                hits[i].append("10-x")
            if abs(zm[pos]) > 2 and not hits[i]:
                hits[i].append("1-2s")
    if runs is not None:
        for r in pd.unique(runs):
            idx = np.flatnonzero(runs == r)
            zr = z[idx]
            if len(idx) > 1 and zr.max() > 2 and zr.min() < -2:
                for i in idx[(zr > 2) | (zr < -2)]:
                    if "R-4s" not in hits[i]:
                        hits[i].append("R-4s")
            # 2-2s across materials within one run.
            if len(idx) > 1 and (np.sum(zr > 2) >= 2 or np.sum(zr < -2) >= 2):
                side = zr > 2 if np.sum(zr > 2) >= 2 else zr < -2
                for i in idx[side]:
                    if "2-2s" not in hits[i]:
                        hits[i].append("2-2s")
    for h in hits:
        if any(r in RULES for r in h) and "1-2s" in h:
            h.remove("1-2s")
    return hits


def lab_qc(df, dataset_id, value=None, material=None, run=None, target_mean=None, target_sd=None, baseline=20,
           tea=None, bias=None, **_) -> dict:
    if not value or value not in df.columns:
        return error_result("lab_qc", "Choose the control results.")
    cols = [value] + [c for c in (material, run) if c]
    d = df[cols].dropna(subset=[value]).reset_index(drop=True)
    if not pd.api.types.is_numeric_dtype(d[value]):
        return error_result("lab_qc", f"'{value}' must be numeric.")
    mats = d[material].astype(str).to_numpy() if material else np.array(["control"] * len(d), dtype=object)
    runs = d[run].astype(str).to_numpy() if run else None
    y = d[value].to_numpy(dtype=float)
    z = np.empty(len(y))
    targets = []
    for m in pd.unique(mats):
        idx = np.flatnonzero(mats == m)
        given = target_mean not in (None, "") and target_sd not in (None, "") and not material
        if given:
            mu, sd, source = float(target_mean), float(target_sd), "given"
        else:
            base = y[idx[: int(baseline)]]
            if len(base) < 2:
                return error_result("lab_qc", f"Material {m}: at least 2 baseline results are needed.")
            mu, sd, source = float(base.mean()), float(base.std(ddof=1)), f"first {len(base)} results"
        if sd <= 0:
            return error_result("lab_qc", f"Material {m}: the SD must be positive.")
        z[idx] = (y[idx] - mu) / sd
        targets.append((m, mu, sd, source, len(idx)))
    hits = westgard(z, runs, mats if material else None)
    rejected = sum(any(r in RULES for r in h) for h in hits)
    warned = sum(h == ["1-2s"] for h in hits)

    blocks: list[dict[str, Any]] = [table(
        "Control Targets",
        [{"name": "Material", "type": "str"}, {"name": "Mean", "type": "float", "format": ".5g"},
         {"name": "SD", "type": "float", "format": ".5g"}, {"name": "CV %", "type": "float", "format": ".2f"},
         {"name": "From", "type": "str"}, {"name": "Results", "type": "int"}],
        [[m, mu, sd, 100 * sd / abs(mu) if mu else None, src, n] for m, mu, sd, src, n in targets])]
    flagged = [[i + 1, mats[i], (runs[i] if runs is not None else ""), y[i], z[i], ", ".join(h)]
               for i, h in enumerate(hits) if h]
    blocks.append(table(
        "Westgard Rule Violations",
        [{"name": "#", "type": "int"}, {"name": "Material", "type": "str"}, {"name": "Run", "type": "str"},
         {"name": "Result", "type": "float", "format": ".5g"}, {"name": "z", "type": "float", "format": ".2f"},
         {"name": "Rules", "type": "str"}],
        flagged, footnote=("1-2s is a warning; 1-3s and R-4s suggest random error, 2-2s, 4-1s and 10-x systematic "
                           "error (Westgard et al. 1981).")))
    if rejected:
        blocks.append(warning(f"**{rejected} result(s) break a rejection rule**; {warned} only warn (1-2s)."))
    else:
        blocks.append(info(f"No rejection rule broken; {warned} result(s) give the 1-2s warning."))

    if tea not in (None, ""):
        rows = []
        for m, mu, sd, _, _ in targets:
            cv = 100 * sd / abs(mu)
            b = abs(float(bias)) if bias not in (None, "") else 0.0
            sigma = (float(tea) - b) / cv
            grade = ("world class" if sigma >= 6 else "excellent" if sigma >= 5 else "good" if sigma >= 4
                     else "marginal" if sigma >= 3 else "poor")
            rows.append([m, float(tea), b, cv, sigma, grade])
        blocks.append(table(
            "Sigma Metric",
            [{"name": "Material", "type": "str"}, {"name": "TEa %", "type": "float", "format": ".3g"},
             {"name": "|Bias| %", "type": "float", "format": ".3g"}, {"name": "CV %", "type": "float", "format": ".3g"},
             {"name": "Sigma", "type": "float", "format": ".2f"}, {"name": "Rating", "type": "str"}],
            rows, footnote="Sigma = (TEa - |bias|) / CV (Westgard & Westgard 2006)."))

    fig = go.Figure()
    for m in pd.unique(mats):
        idx = np.flatnonzero(mats == m)
        fig.add_trace(go.Scatter(x=idx + 1, y=z[idx], mode="lines+markers", name=str(m)))
        bad = [i for i in idx if any(r in RULES for r in hits[i])]
        if bad:
            fig.add_trace(go.Scatter(x=np.array(bad) + 1, y=z[bad], mode="markers", name=f"{m}: rejected",
                                     marker=dict(size=12, symbol="x", color="#E45756")))
    for k, dash in ((1, "dot"), (2, "dash"), (3, "solid")):
        for sgn in (1, -1):
            fig.add_hline(y=sgn * k, line=dict(dash=dash, width=1, color="#888"))
    fig.add_hline(y=0, line=dict(width=1, color="#aaa"))
    fig.update_layout(template="plotly_dark", height=420, title="Levey–Jennings chart", xaxis_title="Result (in order)",
                      yaxis_title="SD from the target mean")
    blocks.append(figure("Levey–Jennings chart", fig))
    steps = [step(1, "Score each control result", r"z = (x - \mu_{target}) / \sigma_{target}"),
             step(2, "Apply the Westgard rules in time order",
                  r"1_{3s},\ 2_{2s},\ R_{4s},\ 4_{1s},\ 10_{\bar x} \text{ reject}; \ 1_{2s} \text{ warns}"),
             step(3, "Sigma metric", r"\sigma = (TE_a - |bias|) / CV")]
    return result("lab_qc", "Laboratory Quality Control", blocks, dataset_id=dataset_id, steps=steps)
