"""Pure-function backend for the Study Designs feature.

All functions are side-effect free and return plain dicts/lists suitable
for JSON serialisation. No Streamlit or GUI imports.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from study_design_schema import (
    WIZARD_GOALS,
    WIZARD_TRIAL_FEATURES,
    DesignRecord,
    load_records,
)
from results import ci

# ---------------------------------------------------------------------------
# Bias metadata (mirrored from the legacy Streamlit module)
# ---------------------------------------------------------------------------
BIAS_LABELS: Dict[str, str] = {
    "selection_bias": "Selection Bias",
    "information_bias": "Information Bias",
    "confounding": "Confounding",
    "performance_bias": "Performance Bias",
    "detection_bias": "Detection Bias",
    "attrition_bias": "Attrition Bias",
    "reporting_bias": "Reporting Bias",
    "lead_time_bias": "Lead-Time Bias",
    "length_time_bias": "Length-Time Bias",
}

BIAS_DESCRIPTIONS: Dict[str, str] = {
    "selection_bias": "Systematic differences between comparison groups in who is selected or who participates",
    "information_bias": "Systematic differences in how exposure or outcome information is collected",
    "confounding": "A third variable associated with both exposure and outcome that distorts the true relationship",
    "performance_bias": "Systematic differences in care, procedures, or co-interventions between groups",
    "detection_bias": "Systematic differences in how outcomes are assessed between groups",
    "attrition_bias": "Systematic differences in who drops out or is lost to follow-up between groups",
    "reporting_bias": "Selective reporting of outcomes, analyses, or subgroups based on results",
    "lead_time_bias": "Earlier detection creates artificial improvements in survival or outcomes",
    "length_time_bias": "Overrepresentation of less aggressive, slower-progressing disease in screening-detected cases",
}

RISK_ORDER: Dict[str, int] = {
    "Very High": 0,
    "High": 1,
    "Moderate": 2,
    "Low": 3,
    "N/A": 4,
}

RISK_COLORS: Dict[str, str] = {
    "Very High": "rgba(228,87,86,0.85)",
    "High": "rgba(228,87,86,0.55)",
    "Moderate": "rgba(241,197,55,0.65)",
    "Low": "rgba(76,120,168,0.55)",
    "N/A": "rgba(128,128,128,0.25)",
}

BIAS_SUGGESTIONS: Dict[str, str] = {
    "Selection Bias": "Use random or consecutive sampling; clearly define eligibility criteria; compare participants vs non-participants.",
    "Information Bias": "Use validated measurement instruments; blind assessors; standardize data collection protocols.",
    "Confounding": "Identify confounders via DAGs; use multivariable regression, propensity scores, or instrumental variables; consider matching.",
    "Performance Bias": "Standardize protocols across groups; blind participants and providers when possible; monitor co-interventions.",
    "Detection Bias": "Blind outcome assessors; use objective outcomes when possible; pre-specify outcome definitions.",
    "Attrition Bias": "Minimize loss to follow-up; track reasons for dropout; use multiple imputation or inverse probability weighting.",
    "Reporting Bias": "Pre-register your study; publish a protocol; report all pre-specified outcomes regardless of significance.",
    "Lead-Time Bias": "Use date of outcome (not date of diagnosis) as the endpoint; consider randomized designs for screening evaluation.",
    "Length-Time Bias": "Use incident (not prevalent) cases; avoid comparing screening-detected vs clinically detected cases without adjustment.",
}

LEVEL_LABELS: Dict[int, str] = {
    # Level II holds randomised designs other than the parallel-group RCT (crossover,
    # factorial, cluster, stepped-wedge, non-inferiority, N-of-1) alongside
    # quasi-experiments and prospective cohorts, so it must not be labelled
    # "quasi-experimental" alone.
    1: "I — RCTs, systematic reviews and meta-analyses",
    2: "II — Other randomised designs, quasi-experiments and prospective cohorts",
    3: "III — Observational (Analytic)",
    4: "IV — Observational (Descriptive)",
    5: "V — Case Reports / Expert Opinion",
}

EV_COLORS: Dict[int, str] = {
    1: "rgba(76,120,168,0.8)",
    2: "rgba(76,120,168,0.6)",
    3: "rgba(241,197,55,0.7)",
    4: "rgba(228,87,86,0.5)",
    5: "rgba(228,87,86,0.7)",
}


def get_study_design_meta() -> Dict[str, Any]:
    """Shared display constants for the Study Designs feature."""
    return {
        "bias_labels": BIAS_LABELS,
        "bias_descriptions": BIAS_DESCRIPTIONS,
        "risk_colors": RISK_COLORS,
        "risk_order": list(RISK_ORDER.keys()),
        "bias_suggestions": BIAS_SUGGESTIONS,
        "level_labels": LEVEL_LABELS,
        "ev_colors": EV_COLORS,
        "families": get_design_families(),
        "wizard_goals": WIZARD_GOALS,
        "wizard_trial_features": WIZARD_TRIAL_FEATURES,
    }


_FAMILIES_PATH = os.path.join(os.path.dirname(__file__), "data", "study_design_families.json")


def get_design_families() -> List[Dict[str, Any]]:
    """Design families for the reference portal, each with named groups of
    design ids.  Every design belongs to exactly one group (checked by the
    content tests)."""
    with open(_FAMILIES_PATH, encoding="utf-8") as fh:
        return json.load(fh)

# ---------------------------------------------------------------------------
# Outcome measure definitions (widget types & formulas)
# ---------------------------------------------------------------------------
_OUTCOME_MEASURES_PATH = os.path.join(
    os.path.dirname(__file__), "data", "outcome_measures.json"
)

# Widget slider specs: key -> (min, max, step). Mirrors the legacy frontend
# slider ranges so all widgets stay data-driven.
_SPEC_RULES: Dict[str, tuple] = {
    "n": (0, 500, 1), "m": (0, 500, 1), "k": (0, 500, 1),
    "eligible": (0, 500, 1), "enrolled": (0, 500, 1), "completed": (0, 500, 1),
    "n_new": (0, 500, 1), "n_ctrl": (0, 500, 1),
    "observed": (0, 500, 1), "expected": (0, 500, 1),
    "tp": (0, 200, 1), "fp": (0, 200, 1), "fn": (0, 200, 1), "tn": (0, 200, 1),
    "icc": (0, 0.5, 0.01),
    "margin": (0.01, 0.2, 0.01),
    "p_new": (0, 1, 0.01), "p_ctrl": (0, 1, 0.01),
    "se": (0, 1, 0.01), "sp": (0, 1, 0.01), "prev": (0, 1, 0.01),
    "se_ac": (0, 1, 0.01), "se_bc": (0, 1, 0.01),
    "util_well": (0, 1, 0.01), "util_dis": (0, 1, 0.01),
    "p_well_dis": (0, 1, 0.01), "p_well_dead": (0, 1, 0.01),
    "p_dis_well": (0, 1, 0.01), "p_dis_dead": (0, 1, 0.01),
    "or_ac": (0, 3, 0.01), "or_bc": (0, 3, 0.01),
    "cycles": (0, 100, 1),
    "lambda": (0, 200, 1),
    "qaly_new": (0, 50, 0.1), "qaly_ctrl": (0, 50, 0.1),
    "mean_diff": (0, 50, 0.5), "sd_diff": (0, 50, 0.5),
    "cost_well": (0, 50, 0.5), "cost_dis": (0, 50, 0.5),
    "cost_new": (0, 200, 1), "cost_ctrl": (0, 200, 1),
    "y11": (0, 100, 0.5), "y10": (0, 100, 0.5),
    "y01": (0, 100, 0.5), "y00": (0, 100, 0.5),
    "y_treat_pre": (0, 100, 0.5), "y_treat_post": (0, 100, 0.5),
    "y_ctrl_pre": (0, 100, 0.5), "y_ctrl_post": (0, 100, 0.5),
}
_DEFAULT_SPEC: tuple = (0, 200, 1)


def _load_outcome_measures() -> Dict[str, Dict[str, Any]]:
    """Load outcome-measure metadata from the canonical store.

    Each entry gains ``param_specs``: a list of {key, min, max, step, default}
    derived from its defaults plus the shared slider-rule table, so the
    frontend renders sliders purely from API data.
    """
    with open(_OUTCOME_MEASURES_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    out: Dict[str, Dict[str, Any]] = {}
    for name, om in raw.items():
        entry = dict(om)
        entry["param_specs"] = [
            {
                "key": key,
                "min": _SPEC_RULES.get(key, _DEFAULT_SPEC)[0],
                "max": _SPEC_RULES.get(key, _DEFAULT_SPEC)[1],
                "step": _SPEC_RULES.get(key, _DEFAULT_SPEC)[2],
                "default": default,
            }
            for key, default in (om.get("defaults") or {}).items()
        ]
        out[name] = entry
    return out


_OUTCOME_MEASURES: Dict[str, Dict[str, Any]] = _load_outcome_measures()


# ===================================================================
# Data loading
# ===================================================================

def _load_designs() -> List[Dict[str, Any]]:
    """Return the full list of study design dictionaries.

    Single source of truth: ``engine/data/study_designs.json``, validated
    against the Pydantic schema in ``study_design_schema.py`` at load time.
    """
    records: List[DesignRecord] = load_records()
    return [r.model_dump() for r in records]


def get_designs() -> List[Dict[str, Any]]:
    """Return the full list of study design dictionaries."""
    return _load_designs()


def get_design(name: str) -> Optional[Dict[str, Any]]:
    """Return a single design dict matched by *exact* name, or None.

    Sections are returned as raw markdown; the frontend renders markdown
    (see ``frontend/src/lib/markdown.js``).
    """
    for d in _load_designs():
        if d["name"] == name:
            return d
    return None


def get_design_by_id(design_id: str) -> Optional[Dict[str, Any]]:
    """Return a single design dict matched by stable id (slug), or None."""
    for d in _load_designs():
        if d.get("id") == design_id:
            return d
    return None


# ===================================================================
# Outcome measure metadata (for the frontend to render formulas etc.)
# ===================================================================

def get_outcome_measure(design_name: str) -> Optional[Dict[str, Any]]:
    """Return title / formulas / description / widget type for *design_name*."""
    return _OUTCOME_MEASURES.get(design_name)


# ===================================================================
#  Compute-outcome dispatchers
# ===================================================================

def compute_outcome(design_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Compute the interactive outcome measures for a given design.

    Parameters
    ----------
    design_name : str
        Must match a key in ``_OUTCOME_MEASURES``.
    params : dict
        Widget-specific parameters (keys match the slider labels used in
        the legacy Streamlit module).

    Returns
    -------
    dict
        ``{"widget": ..., "title": ..., "formulas": ..., "description": ...,
          "result": { ... }}`` where *result* contains the computed values.
        On unknown design or widget type, ``result`` contains an error key.
    """
    om = _OUTCOME_MEASURES.get(design_name)
    if om is None:
        return {"error": f"Unknown design: {design_name}"}

    widget = om["widget"]
    result: Dict[str, Any] = {}

    if widget == "binary_2x2":
        result = _compute_binary_2x2(params)
    elif widget == "binary_or":
        result = _compute_binary_or(params)
    elif widget == "diagnostic":
        result = _compute_diagnostic(params)
    elif widget == "single_proportion":
        result = _compute_single_proportion(params)
    elif widget == "paired_continuous":
        result = _compute_paired_continuous(params)
    elif widget == "non_inferiority":
        result = _compute_non_inferiority(params)
    elif widget == "factorial_2x2":
        result = _compute_factorial_2x2(params)
    elif widget == "icc_calculator":
        result = _compute_icc_calculator(params)
    elif widget == "meta_forest":
        result = _compute_meta_forest(params)
    elif widget == "pilot_metrics":
        result = _compute_pilot_metrics(params)
    elif widget == "ecological_smr":
        result = _compute_ecological_smr(params)
    elif widget == "screening":
        result = _compute_screening(params)
    elif widget == "economic_evaluation":
        result = _compute_economic_evaluation(params)
    elif widget == "case_crossover":
        result = _compute_case_crossover(params)
    elif widget == "indirect_comparison":
        result = _compute_indirect_comparison(params)
    elif widget == "diff_in_diff":
        result = _compute_diff_in_diff(params)
    elif widget == "markov_model":
        result = _compute_markov_model(params)
    elif widget == "descriptive_only":
        result = {
            "measures": [],
            "description": om["description"],
        }
    else:
        result = {"error": f"Unknown widget type: {widget}"}

    return {
        "widget": widget,
        "title": om["title"],
        "formulas": om["formulas"],
        "description": om["description"],
        "result": result,
    }


# -------------------------------------------------------------------
# Individual widget computations
# -------------------------------------------------------------------

def _safe_div(num: float, den: float, inf_val: float = float("inf")) -> float:
    """Divide *num* by *den*, returning *inf_val* when *den* is zero."""
    return num / den if den != 0 else inf_val


def _compute_binary_2x2(p: Dict[str, Any]) -> Dict[str, Any]:
    a = float(p.get("a", 40))
    b = float(p.get("b", 60))
    c = float(p.get("c", 20))
    d = float(p.get("d", 80))

    risk_exposed = _safe_div(a, a + b)
    risk_unexposed = _safe_div(c, c + d)
    rr = _safe_div(risk_exposed, risk_unexposed)
    rd = risk_exposed - risk_unexposed
    or_val = _safe_div(a * d, b * c)
    from number_needed import number_needed
    nn = number_needed(rd)
    nnt = nn["value"]

    return {
        "measures": [
            {"label": "Risk (Exposed)", "value": round(risk_exposed, 3)},
            {"label": "Risk (Unexposed)", "value": round(risk_unexposed, 3)},
            {"label": "Risk Ratio (RR)", "value": round(rr, 3)},
            {"label": "Risk Difference (RD)", "value": round(rd, 3)},
            {"label": "Odds Ratio (OR)", "value": round(or_val, 3)},
            {"label": nn["label"], "value": round(nnt, 1) if nnt != float("inf") else "\u221e"},
        ],
        "heatmap": {"z": [[a, b], [c, d]], "x": ["Outcome+", "Outcome-"], "y": ["Exposed+", "Exposed-"]},
    }


def _compute_binary_or(p: Dict[str, Any]) -> Dict[str, Any]:
    a = float(p.get("a", 30))
    b = float(p.get("b", 10))
    c = float(p.get("c", 20))
    d = float(p.get("d", 40))

    or_val = _safe_div(a * d, b * c)
    log_or = np.log(or_val) if or_val > 0 else 0.0
    se_log_or = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    ci_low = np.exp(log_or - 1.96 * se_log_or)
    ci_high = np.exp(log_or + 1.96 * se_log_or)

    return {
        "measures": [
            {"label": "Odds Ratio (OR)", "value": round(or_val, 3)},
            {"label": "95% CI (OR)", "value": ci(ci_low, ci_high, ".3f")},
            {"label": "log(OR)", "value": round(log_or, 3)},
            {"label": "SE(log OR)", "value": round(se_log_or, 3)},
        ],
        "heatmap": {"z": [[a, b], [c, d]], "x": ["Exposed+", "Exposed-"], "y": ["Cases", "Controls"]},
    }


def _compute_diagnostic(p: Dict[str, Any]) -> Dict[str, Any]:
    tp = float(p.get("tp", 80))
    fp = float(p.get("fp", 20))
    fn = float(p.get("fn", 10))
    tn = float(p.get("tn", 90))

    sens = _safe_div(tp, tp + fn)
    spec = _safe_div(tn, tn + fp)
    ppv = _safe_div(tp, tp + fp)
    npv = _safe_div(tn, tn + fn)
    lr_pos = _safe_div(sens, 1 - spec)
    lr_neg = _safe_div(1 - sens, spec)

    def _fmt(v: float) -> str:
        return round(v, 3) if v != float("inf") else "\u221e"

    return {
        "measures": [
            {"label": "Sensitivity", "value": _fmt(sens)},
            {"label": "Specificity", "value": _fmt(spec)},
            {"label": "PPV", "value": _fmt(ppv)},
            {"label": "NPV", "value": _fmt(npv)},
            {"label": "LR+", "value": _fmt(lr_pos)},
            {"label": "LR-", "value": _fmt(lr_neg)},
        ],
        "heatmap": {"z": [[tp, fp], [fn, tn]], "x": ["Predicted+", "Predicted-"], "y": ["True+", "True-"]},
    }


def _compute_single_proportion(p: Dict[str, Any]) -> Dict[str, Any]:
    n = float(p.get("n", 100))
    k = float(p.get("k", 30))
    n = max(n, 1)
    k = min(k, n)

    prop = k / n
    z = 1.96
    denom = 1 + z ** 2 / n
    center = prop + z ** 2 / (2 * n)
    margin = z * np.sqrt(prop * (1 - prop) / n + z ** 2 / (4 * n ** 2))
    ci_low = (center - margin) / denom
    ci_high = (center + margin) / denom

    return {
        "measures": [
            {"label": "Proportion (p)", "value": round(prop, 4)},
            {"label": "Wilson CI Lower", "value": round(ci_low, 4)},
            {"label": "Wilson CI Upper", "value": round(ci_high, 4)},
        ],
        "bar": {"x": ["Proportion"], "y": [prop]},
    }


def _compute_paired_continuous(p: Dict[str, Any]) -> Dict[str, Any]:
    mean_diff = float(p.get("mean_diff", 5.0))
    sd_diff = float(p.get("sd_diff", 15.0))
    n = float(p.get("n", 30))

    sd_diff = max(sd_diff, 0.01)
    n = max(n, 3)

    se = sd_diff / np.sqrt(n)
    t_stat = mean_diff / se
    p_val = 2 * (1 - scipy_stats.t.cdf(abs(t_stat), df=n - 1))
    d_z = mean_diff / sd_diff
    ci_low = mean_diff - 1.96 * se
    ci_high = mean_diff + 1.96 * se

    return {
        "measures": [
            {"label": "Mean Difference", "value": round(mean_diff, 3)},
            {"label": "SE of Difference", "value": round(se, 3)},
            {"label": "t-statistic", "value": round(t_stat, 3)},
            {"label": "p-value", "value": f"{p_val:.5f}"},
            {"label": "Cohen's d_z", "value": round(d_z, 3)},
            {"label": "95% CI (diff)", "value": ci(ci_low, ci_high, ".3f")},
        ],
        "t_distribution": {
            "df": int(n - 1),
            "t_stat": round(t_stat, 3),
        },
    }


def _compute_non_inferiority(p: Dict[str, Any]) -> Dict[str, Any]:
    p_new = float(p.get("p_new", 0.75))
    p_ctrl = float(p.get("p_ctrl", 0.70))
    n_new = float(p.get("n_new", 200))
    n_ctrl = float(p.get("n_ctrl", 200))
    margin = float(p.get("margin", 0.10))

    n_new = max(n_new, 10)
    n_ctrl = max(n_ctrl, 10)

    diff = p_new - p_ctrl
    p_pool = (p_new * n_new + p_ctrl * n_ctrl) / (n_new + n_ctrl)
    se = np.sqrt(p_pool * (1 - p_pool) * (1 / n_new + 1 / n_ctrl))
    z_stat = (diff + margin) / se
    p_val = 1 - scipy_stats.norm.cdf(z_stat)
    ci_low = diff - 1.96 * se
    ci_high = diff + 1.96 * se

    ni_concluded = ci_low > -margin

    return {
        "measures": [
            {"label": "Difference (New - Control)", "value": f"{diff:+.4f}"},
            {"label": "95% CI", "value": ci(ci_low, ci_high, ".4f")},
            {"label": "z-statistic", "value": round(z_stat, 3)},
            {"label": "p-value (one-sided)", "value": f"{p_val:.5f}"},
            {"label": "Margin (delta)", "value": round(margin, 3)},
        ],
        "ni_concluded": ni_concluded,
        "diff": round(diff, 4),
        "ci": {"low": round(ci_low, 4), "high": round(ci_high, 4)},
        "margin": margin,
    }


def _compute_factorial_2x2(p: Dict[str, Any]) -> Dict[str, Any]:
    y11 = float(p.get("y11", 65.0))
    y10 = float(p.get("y10", 55.0))
    y01 = float(p.get("y01", 50.0))
    y00 = float(p.get("y00", 45.0))

    a_eff = ((y11 + y10) - (y01 + y00)) / 2
    b_eff = ((y11 + y01) - (y10 + y00)) / 2
    # Marginal-means convention: main effect = difference in marginal means,
    # interaction = difference of differences (effect-coded coefficients are half these).
    ab_int = (y11 - y10) - (y01 - y00)

    return {
        "measures": [
            {"label": "Main Effect A", "value": f"{a_eff:+.3f}"},
            {"label": "Main Effect B", "value": f"{b_eff:+.3f}"},
            {"label": "A x B Interaction", "value": f"{ab_int:+.3f}"},
        ],
        "heatmap": {"z": [[y11, y10], [y01, y00]], "x": ["B+", "B-"], "y": ["A+", "A-"]},
    }


def _compute_icc_calculator(p: Dict[str, Any]) -> Dict[str, Any]:
    icc = float(p.get("icc", 0.05))
    m = float(p.get("m", 20))
    n_indiv = float(p.get("n", 400))

    icc = max(0, min(icc, 0.5))
    m = max(m, 2)

    de = 1 + (m - 1) * icc
    neff = n_indiv / de

    return {
        "measures": [
            {"label": "ICC", "value": round(icc, 4)},
            {"label": "Cluster Size (m)", "value": int(m)},
            {"label": "Design Effect (DE)", "value": round(de, 3)},
            {"label": "Nominal n", "value": int(n_indiv)},
            {"label": "Effective n", "value": round(neff, 1)},
        ],
        "icc": icc,
        "m": int(m),
        "de": round(de, 3),
    }


def _compute_meta_forest(p: Dict[str, Any]) -> Dict[str, Any]:
    studies_raw = p.get("studies", None)

    if studies_raw is None:
        studies_raw = [
            (15, 50, 10, 50),
            (18, 55, 12, 55),
            (21, 60, 14, 60),
            (10, 45, 8, 45),
            (25, 65, 18, 65),
        ]

    studies = []
    for s in studies_raw:
        if isinstance(s, (list, tuple)) and len(s) >= 4:
            a_i, n_i, c_i, d_i = float(s[0]), float(s[1]), float(s[2]), float(s[3])
        else:
            a_i = float(s.get("a", 15))
            n_i = float(s.get("n", 50))
            c_i = float(s.get("c", 10))
            d_i = float(s.get("d", 50))
        studies.append((a_i, n_i, c_i, d_i))

    or_vals: List[float] = []
    ci_lows: List[float] = []
    ci_highs: List[float] = []
    weights: List[float] = []
    labels: List[str] = []

    for i, (a_i, n_i, c_i, d_i) in enumerate(studies):
        b_i = n_i - a_i
        d_i_ = d_i - c_i
        or_i = _safe_div(a_i * d_i_, b_i * c_i)
        se_i = np.sqrt(1 / a_i + 1 / b_i + 1 / c_i + 1 / d_i_) if all(x > 0 for x in [a_i, b_i, c_i, d_i_]) else 1
        or_vals.append(or_i)
        ci_lows.append(
            np.exp(np.log(or_i) - 1.96 * se_i) if or_i > 0 and or_i != float("inf") else 0
        )
        ci_highs.append(
            np.exp(np.log(or_i) + 1.96 * se_i) if or_i > 0 and or_i != float("inf") else float("inf")
        )
        weights.append(1 / (se_i ** 2) if se_i > 0 else 0)
        labels.append(f"Study {i + 1}")

    fe_num = sum(w * np.log(max(ov, 0.001)) for w, ov in zip(weights, or_vals))
    fe_den = sum(weights)
    fe_log_or = fe_num / fe_den if fe_den > 0 else 0
    fe_se = np.sqrt(1 / fe_den) if fe_den > 0 else 0
    fe_or = np.exp(fe_log_or)
    fe_ci_low = np.exp(fe_log_or - 1.96 * fe_se)
    fe_ci_high = np.exp(fe_log_or + 1.96 * fe_se)

    studies_out = []
    for i in range(len(labels)):
        studies_out.append({
            "label": labels[i],
            "or": round(or_vals[i], 3),
            "ci_low": round(ci_lows[i], 3),
            "ci_high": round(ci_highs[i], 3),
            "weight": round(weights[i], 3),
        })

    studies_out.append({
        "label": "FE Summary",
        "or": round(fe_or, 3),
        "ci_low": round(fe_ci_low, 3),
        "ci_high": round(fe_ci_high, 3),
        "weight": None,
    })

    return {
        "measures": [
            {"label": "FE Pooled OR", "value": round(fe_or, 3)},
            {"label": "95% CI (FE)", "value": ci(fe_ci_low, fe_ci_high, ".3f")},
            {"label": "I-squared", "value": "N/A"},
        ],
        "studies": studies_out,
    }


def _compute_pilot_metrics(p: Dict[str, Any]) -> Dict[str, Any]:
    eligible = float(p.get("eligible", 100))
    enrolled = float(p.get("enrolled", 60))
    completed = float(p.get("completed", 45))

    eligible = max(eligible, 1)
    enrolled = min(enrolled, eligible)
    completed = min(completed, enrolled)

    rec_rate = _safe_div(enrolled, eligible)
    ret_rate = _safe_div(completed, enrolled)

    return {
        "measures": [
            {"label": "Eligible", "value": int(eligible)},
            {"label": "Enrolled", "value": int(enrolled)},
            {"label": "Completed", "value": int(completed)},
            {"label": "Recruitment Rate", "value": f"{rec_rate:.2%}"},
            {"label": "Retention Rate", "value": f"{ret_rate:.2%}"},
        ],
        "rates": {"recruitment": round(rec_rate, 4), "retention": round(ret_rate, 4)},
    }


def _compute_ecological_smr(p: Dict[str, Any]) -> Dict[str, Any]:
    observed = float(p.get("observed", 120))
    expected = float(p.get("expected", 100))

    observed = max(observed, 1)
    expected = max(expected, 1)

    smr = observed / expected

    byar_low = (
        observed
        * (1 - 1 / (9 * observed) - 1.96 / (3 * np.sqrt(observed))) ** 3
        if observed > 0
        else 0
    )
    byar_high = (
        (observed + 1)
        * (1 - 1 / (9 * (observed + 1)) + 1.96 / (3 * np.sqrt(observed + 1))) ** 3
    )

    return {
        "measures": [
            {"label": "SMR", "value": round(smr, 3)},
            {"label": "Byar 95% CI Lower", "value": round(byar_low, 3)},
            {"label": "Byar 95% CI Upper", "value": round(byar_high, 3)},
        ],
        "smr": round(smr, 3),
        "byar_ci": {"low": round(byar_low, 3), "high": round(byar_high, 3)},
    }


def _compute_screening(p: Dict[str, Any]) -> Dict[str, Any]:
    se = float(p.get("se", 0.85))
    sp = float(p.get("sp", 0.95))
    prev = float(p.get("prev", 0.05))

    se = min(max(se, 0.001), 0.999)
    sp = min(max(sp, 0.001), 0.999)
    prev = min(max(prev, 0.001), 0.999)

    ppv = (se * prev) / ((se * prev) + (1 - sp) * (1 - prev))
    npv = (sp * (1 - prev)) / ((sp * (1 - prev)) + (1 - se) * prev)
    detection = se * prev
    fpr = (1 - sp) * (1 - prev)

    return {
        "measures": [
            {"label": "PPV", "value": round(ppv, 4)},
            {"label": "NPV", "value": round(npv, 4)},
            {"label": "Detection Rate", "value": round(detection, 4)},
            {"label": "False positives (share screened)", "value": round(fpr, 4)},
        ],
        "ppv": round(ppv, 4),
        "npv": round(npv, 4),
        "detection_rate": round(detection, 4),
        "false_positive_rate": round(fpr, 4),
    }


def _compute_economic_evaluation(p: Dict[str, Any]) -> Dict[str, Any]:
    c_new = float(p.get("cost_new", 120))
    c_ctrl = float(p.get("cost_ctrl", 60))
    q_new = float(p.get("qaly_new", 8.5))
    q_ctrl = float(p.get("qaly_ctrl", 6.0))
    lam = float(p.get("lambda", 50))

    dc = c_new - c_ctrl
    dq = q_new - q_ctrl
    icer = dc / dq if dq != 0 else float("inf")
    nmb = (dq * lam) - dc

    return {
        "measures": [
            {"label": "Incremental Cost", "value": round(dc, 2)},
            {"label": "Incremental QALYs", "value": round(dq, 3)},
            {"label": "ICER", "value": round(icer, 2)},
            {"label": "NMB", "value": round(nmb, 2)},
        ],
        "incremental_cost": round(dc, 2),
        "incremental_qalys": round(dq, 3),
        "icer": round(icer, 2),
        "nmb": round(nmb, 2),
    }


def _compute_case_crossover(p: Dict[str, Any]) -> Dict[str, Any]:
    b = float(p.get("b", 40))
    c = float(p.get("c", 20))

    or_val = b / c if c else float("inf")
    se_ln = np.sqrt(1 / b + 1 / c) if b and c else float("inf")
    ci_low = np.exp(np.log(or_val) - 1.96 * se_ln) if b and c else 0
    ci_high = np.exp(np.log(or_val) + 1.96 * se_ln) if b and c else float("inf")

    return {
        "measures": [
            {"label": "OR (b/c)", "value": round(or_val, 3)},
            {"label": "95% CI Lower", "value": round(ci_low, 3)},
            {"label": "95% CI Upper", "value": round(ci_high, 3)},
        ],
        "or": round(or_val, 3),
        "ci": {"low": round(ci_low, 3), "high": round(ci_high, 3)},
    }


def _compute_indirect_comparison(p: Dict[str, Any]) -> Dict[str, Any]:
    or_ac = float(p.get("or_ac", 1.5))
    or_bc = float(p.get("or_bc", 0.8))
    se_ac = float(p.get("se_ac", 0.2))
    se_bc = float(p.get("se_bc", 0.25))

    or_ac = max(or_ac, 1e-6)
    or_bc = max(or_bc, 1e-6)

    ln_or_ab = np.log(or_ac) - np.log(or_bc)
    se_ab = np.sqrt(se_ac**2 + se_bc**2)
    or_ab = np.exp(ln_or_ab)
    ci_low = np.exp(ln_or_ab - 1.96 * se_ab)
    ci_high = np.exp(ln_or_ab + 1.96 * se_ab)

    return {
        "measures": [
            {"label": "Indirect ln(OR)", "value": round(ln_or_ab, 3)},
            {"label": "Indirect OR (A vs B)", "value": round(or_ab, 3)},
            {"label": "95% CI Lower", "value": round(ci_low, 3)},
            {"label": "95% CI Upper", "value": round(ci_high, 3)},
        ],
        "ln_or": round(ln_or_ab, 3),
        "or": round(or_ab, 3),
        "ci": {"low": round(ci_low, 3), "high": round(ci_high, 3)},
    }


def _compute_diff_in_diff(p: Dict[str, Any]) -> Dict[str, Any]:
    y_t_pre = float(p.get("y_treat_pre", 50))
    y_t_post = float(p.get("y_treat_post", 62))
    y_c_pre = float(p.get("y_ctrl_pre", 50))
    y_c_post = float(p.get("y_ctrl_post", 52))

    change_t = y_t_post - y_t_pre
    change_c = y_c_post - y_c_pre
    did = change_t - change_c

    return {
        "measures": [
            {"label": "Change in Treated", "value": round(change_t, 2)},
            {"label": "Change in Comparison", "value": round(change_c, 2)},
            {"label": "DiD Estimate", "value": round(did, 2)},
        ],
        "change_treated": round(change_t, 2),
        "change_comparison": round(change_c, 2),
        "did": round(did, 2),
    }


def _compute_markov_model(p: Dict[str, Any]) -> Dict[str, Any]:
    cycles = int(float(p.get("cycles", 20)))
    cycles = min(max(cycles, 1), 200)
    p_well_dis = float(p.get("p_well_dis", 0.10))
    p_well_dead = float(p.get("p_well_dead", 0.02))
    p_dis_well = float(p.get("p_dis_well", 0.15))
    p_dis_dead = float(p.get("p_dis_dead", 0.05))
    util_well = float(p.get("util_well", 1.0))
    util_dis = float(p.get("util_dis", 0.6))
    cost_well = float(p.get("cost_well", 100))
    cost_dis = float(p.get("cost_dis", 1000))

    well, diseased, dead = 1.0, 0.0, 0.0
    total_qaly = 0.0
    total_cost = 0.0
    alive_trail = 0.0
    for _ in range(cycles):
        total_qaly += well * util_well + diseased * util_dis
        total_cost += well * cost_well + diseased * cost_dis
        alive_trail += well + diseased
        new_well = well * (1 - p_well_dis - p_well_dead) + diseased * p_dis_well
        new_dis = well * p_well_dis + diseased * (1 - p_dis_well - p_dis_dead)
        new_dead = well * p_well_dead + diseased * p_dis_dead + dead
        well, diseased, dead = new_well, new_dis, new_dead

    survival = alive_trail / cycles
    disc = 1.0
    return {
        "measures": [
            {"label": "Total QALYs", "value": round(total_qaly, 3)},
            {"label": "Total Cost", "value": round(total_cost, 2)},
            {"label": "Mean Alive per Cycle", "value": round(survival, 4)},
            {"label": "Dead after Cycles", "value": round(dead, 4)},
        ],
        "total_qalys": round(total_qaly, 3),
        "total_cost": round(total_cost, 2),
        "survival": round(survival, 4),
        "dead": round(dead, 4),
        "disc": disc,
    }


# ===================================================================
# Design Wizard
# ===================================================================

def get_wizard_recommendations(params: Dict[str, Any]) -> Dict[str, Any]:
    """Score every design against the wizard answers.

    Scoring uses the structured ``attributes`` on each design record (no
    name matching).  Only answered questions count.  A design matches a
    question when its attribute equals the answer (``goals`` and
    ``trial_features`` are lists: the answer must be in the list).  A
    design not characterised on an answered question gets half credit for
    it, so a design described only by its goal cannot outrank one that
    matches every answer.  A design whose goals exclude the stated goal is
    never recommended.

    Ranking: match share, then the weight of answered questions the design
    was actually checked against, then evidence level.  Up to five designs
    are returned; designs tying with the fifth go in ``also_matching`` so
    the page can show them instead of dropping them arbitrarily.

    Parameters
    ----------
    params : dict
        Keys (values are the option strings the page sends):
        ``goal`` (a WIZARD_GOALS key), ``trial_feature`` (a
        WIZARD_TRIAL_FEATURES key), ``has_intervention``,
        ``randomization``, ``timeline``, ``comparison``,
        ``outcome_rarity``, ``cluster``.  Empty or "Not sure" answers
        are ignored.
    """
    designs = _load_designs()

    def yn(v: str) -> Optional[bool]:
        # "Not sure" must not read as "No", hence the explicit forms.
        if v == "Yes" or v.startswith("Yes "):
            return True
        if v == "No" or v.startswith("No ") or v.startswith("Not applicable"):
            return False
        return None

    timeline_map = {
        "After the intervention (prospective)": "prospective",
        "Looking back (retrospective)": "retrospective",
        "At the same time (cross-sectional)": "cross_sectional",
    }
    comparison_map = {
        "Yes - a separate control/comparison group": "control_group",
        "Each participant serves as their own control": "own_control",
        "No - all participants receive the same treatment": "single_arm",
    }
    cluster = str(params.get("cluster", "") or "")
    unit = {True: "cluster", False: "individual"}.get(yn(cluster))
    goal = params.get("goal") or None
    feature = params.get("trial_feature") or None
    intervention = yn(str(params.get("has_intervention", "") or ""))

    answers: Dict[str, Any] = {
        "goals": goal if goal in WIZARD_GOALS else None,
        # The trial question only means something when the user assigns
        # the intervention.
        "trial_features": (feature if feature in WIZARD_TRIAL_FEATURES
                           and intervention is not False else None),
        "intervention": intervention,
        "randomized": yn(str(params.get("randomization", "") or "")),
        "timeline": timeline_map.get(params.get("timeline", "")),
        "comparison": comparison_map.get(params.get("comparison", "")),
        "outcome_rare": yn(str(params.get("outcome_rarity", "") or "")),
        "unit": unit,
    }
    weights = {
        "goals": 4,
        "trial_features": 3,
        "intervention": 2,
        "randomized": 3,
        "timeline": 2,
        "comparison": 3,
        "outcome_rare": 2,
        "unit": 2,
    }

    scored = []
    for d in designs:
        attrs = d.get("attributes") or {}
        matched = possible = checked = 0.0
        for key, weight in weights.items():
            answer, attr = answers.get(key), attrs.get(key)
            if answer is None:
                continue
            possible += weight
            if attr is None and key == "trial_features":
                # Only trials carry trial features; anything else cannot
                # be what a user describing a trial is looking for.
                checked += weight
                continue
            if attr is None:
                # Not characterised on this question: half credit, so a
                # design described only by its goal cannot outrank one
                # that matches every answer.
                matched += weight / 2
                continue
            checked += weight
            hit = answer in attr if isinstance(attr, list) else answer == attr
            if hit:
                matched += weight
        # A design whose purpose does not match the stated goal is not a
        # recommendation, however well its data shape fits.
        if answers["goals"] is not None and attrs.get("goals") and \
                answers["goals"] not in attrs["goals"]:
            continue
        if checked and matched:
            scored.append((matched / possible, checked, -d["evidence_pyramid"], d))

    scored.sort(key=lambda t: (t[0], t[1], t[2]), reverse=True)

    def rec(t):
        score, _, _, d = t
        return {
            "id": d.get("id"),
            "name": d["name"],
            "icon": d["icon"],
            "evidence_pyramid": d["evidence_pyramid"],
            "aliases": d.get("aliases", []),
            "match_pct": round(score, 2),
        }

    top = scored[:5]
    extra = []
    if len(top) == 5:
        last = top[-1][:2]
        extra = [t for t in scored[5:] if t[:2] == last]

    return {
        "recommendations": [rec(t) for t in top],
        "also_matching": [rec(t) for t in extra],
        "all_designs": [
            {"name": d["name"], "icon": d["icon"], "evidence_pyramid": d["evidence_pyramid"]}
            for d in designs
        ],
    }


# ===================================================================
# Bias tools
# ===================================================================

def get_bias_matrix() -> List[Dict[str, Any]]:
    """Return one row per design with risk levels for every bias type.

    Each row has a ``"Design"`` key plus a key for each bias label.
    """
    designs = _load_designs()
    rows: List[Dict[str, Any]] = []
    for d in designs:
        bp = d["sections"]["bias_profile"]
        row: Dict[str, Any] = {"Design": f"{d['icon']} {d['name']}"}
        for bk in BIAS_LABELS:
            entry = bp.get(bk, {"risk": "N/A"})
            row[BIAS_LABELS[bk]] = entry["risk"]
        rows.append(row)
    return rows


def get_bias_checklist(design_name: str) -> Dict[str, Any]:
    """Return the bias profile for *design_name* with metadata.

    Returns a dict with ``{"design_name", "biases": [...]}`` where each
    bias dict contains ``key``, ``label``, ``description``, ``risk``,
    ``color``, ``detail``.
    """
    design = get_design(design_name)
    if design is None:
        return {"error": f"Unknown design: {design_name}"}

    bp = design["sections"]["bias_profile"]
    biases = []
    for bk in BIAS_LABELS:
        entry = bp.get(bk, {"risk": "N/A", "detail": ""})
        risk = entry["risk"]
        biases.append({
            "key": bk,
            "label": BIAS_LABELS[bk],
            "description": BIAS_DESCRIPTIONS.get(bk, ""),
            "risk": risk,
            "color": RISK_COLORS.get(risk, "gray"),
            "detail": entry.get("detail", ""),
            "suggestion": BIAS_SUGGESTIONS.get(BIAS_LABELS[bk], ""),
        })

    return {
        "design_name": design_name,
        "biases": biases,
    }
