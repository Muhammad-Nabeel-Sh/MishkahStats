"""Pure-function backend for the Study Designs feature.

All functions are side-effect free and return plain dicts/lists suitable
for JSON serialisation. No Streamlit or GUI imports.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from study_design_data import _EMBEDDED_DESIGNS


# ------------------------------------------------------------------
# Simple markdown-to-HTML converter (bold, italic, lists, paragraphs)
# ------------------------------------------------------------------

def _apply_inline(text: str) -> str:
    """Apply inline markdown: code, bold, italic."""
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return text


def _is_table_sep(line: str) -> bool:
    cells = [c.strip() for c in line.split("|") if c.strip()]
    return bool(cells) and all(re.fullmatch(r":?-+:?", c) for c in cells)


def _is_table_row(line: str) -> bool:
    return line.strip().count("|") >= 2


def _table_cells(line: str) -> list[str]:
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def _render_table(header: str, body: list[str]) -> str:
    thead = "".join(f"<th>{_apply_inline(c)}</th>" for c in _table_cells(header))
    rows = []
    for row in body:
        tds = "".join(f"<td>{_apply_inline(c)}</td>" for c in _table_cells(row))
        rows.append(f"<tr>{tds}</tr>")
    return ('<table class="block-table"><thead><tr>' + thead + '</tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


def _md_to_html(md: str) -> str:
    """Convert a subset of markdown to HTML for design sections."""
    lines = md.split("\n")
    out: list[str] = []
    in_list = False
    in_ol = False
    i = 0
    n = len(lines)

    def close_lists() -> None:
        nonlocal in_list, in_ol
        if in_list:
            out.append("</ul>")
            in_list = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    while i < n:
        stripped = lines[i].strip()
        nxt = lines[i + 1].strip() if i + 1 < n else ""

        # Fenced code block (```lang ... ```)
        if stripped.startswith("```"):
            close_lists()
            lang = stripped[3:].strip()
            buf: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            if i < n:
                i += 1  # skip the closing fence
            code = "\n".join(buf)
            code = (code.replace("&", "&amp;")
                        .replace("<", "&lt;")
                        .replace(">", "&gt;"))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{code}</code></pre>")
            continue

        # Table: header row followed by a separator row
        if _is_table_row(lines[i]) and _is_table_sep(nxt):
            close_lists()
            header = lines[i]
            body: list[str] = []
            j = i + 2
            while j < n and _is_table_row(lines[j]):
                body.append(lines[j])
                j += 1
            out.append(_render_table(header, body))
            i = j
            continue

        # Headings (### h3, ## h2, # h1)
        heading_match = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading_match:
            close_lists()
            level = len(heading_match.group(1))
            out.append(f"<h{level}>{_apply_inline(heading_match.group(2))}</h{level}>")
        # Unordered list
        elif stripped.startswith("- "):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_apply_inline(stripped[2:])}</li>")
        # Ordered list (e.g. "1. text")
        elif re.match(r"^\d+\.\s", stripped):
            if in_list:
                out.append("</ul>")
                in_list = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            content = re.sub(r"^\d+\.\s", "", stripped)
            out.append(f"<li>{_apply_inline(content)}</li>")
        else:
            close_lists()
            if not stripped:
                out.append("<br>")
            else:
                out.append(f"<p>{_apply_inline(stripped)}</p>")
        i += 1

    close_lists()
    return "\n".join(out)


def _convert_design_sections(design: Dict[str, Any]) -> Dict[str, Any]:
    """Convert markdown text fields in a design's sections to HTML."""
    if not design or "sections" not in design:
        return design
    sections = design["sections"]
    for key in ("definition", "when_to_use", "causal_inference", "strengths",
                "weaknesses", "common_misuses", "real_world_examples", "summary",
                "statistical_considerations", "software_notes", "worked_example",
                "pitfalls", "further_reading", "reporting_guideline"):
        if key in sections and isinstance(sections[key], str) and sections[key]:
            sections[key] = _md_to_html(sections[key])
    return design

# ---------------------------------------------------------------------------
# Data path – points at the WebApp assets directory.
# ---------------------------------------------------------------------------
_DATA_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "Statistics WebApp",
    "assets",
    "study_designs.json",
)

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

# ---------------------------------------------------------------------------
# Outcome measure definitions (widget types & formulas)
# ---------------------------------------------------------------------------
_OUTCOME_MEASURES: Dict[str, Dict[str, Any]] = {
    "Randomized Controlled Trial (RCT)": {
        "title": "Risk Ratio & Risk Difference",
        "formulas": [
            r"RR = \frac{a/(a+b)}{c/(c+d)}",
            r"RD = \frac{a}{a+b} - \frac{c}{c+d}",
            r"NNT = \frac{1}{|RD|}",
        ],
        "description": "For a binary outcome, the effect is summarized as the risk ratio (RR), risk difference (RD), and number needed to treat (NNT). Adjust sliders to see how cell counts affect the estimates.",
        "widget": "binary_2x2",
    },
    "Prospective Cohort Study": {
        "title": "Cumulative Incidence & Relative Risk",
        "formulas": [
            r"CI_e = \frac{a}{a+b} \quad CI_u = \frac{c}{c+d}",
            r"RR = \frac{CI_e}{CI_u}",
            r"AR = CI_e - CI_u",
        ],
        "description": "Cumulative incidence in exposed (CIe) vs unexposed (CIu), relative risk (RR), and attributable risk (AR).",
        "widget": "binary_2x2",
    },
    "Retrospective Cohort Study": {
        "title": "Relative Risk & Odds Ratio",
        "formulas": [
            r"RR = \frac{a/(a+b)}{c/(c+d)}",
            r"OR = \frac{a/c}{b/d} = \frac{ad}{bc}",
        ],
        "description": "Both RR and OR can be computed in a retrospective cohort when the sampling frame is known.",
        "widget": "binary_2x2",
    },
    "Case-Control Study": {
        "title": "Odds Ratio",
        "formulas": [
            r"OR = \frac{a/c}{b/d} = \frac{ad}{bc}",
        ],
        "description": "In a case-control study, the odds ratio is the only valid measure of association. RR cannot be computed because cases and controls are sampled separately.",
        "widget": "binary_or",
    },
    "Nested Case-Control Study": {
        "title": "Conditional Odds Ratio",
        "formulas": [
            r"OR_{MLE} = \frac{ad}{bc}",
            r"OR_{MH} = \frac{\sum a_i d_i / N_i}{\sum b_i c_i / N_i}",
        ],
        "description": "Odds ratio estimated from matched sets within a cohort. The Mantel-Haenszel estimator combines information across matched strata.",
        "widget": "binary_or",
    },
    "Cross-Sectional Study": {
        "title": "Prevalence & Prevalence Ratio",
        "formulas": [
            r"P = \frac{\text{cases}}{\text{total population}}",
            r"PR = \frac{P_{exposed}}{P_{unexposed}}",
            r"OR = \frac{ad}{bc}",
        ],
        "description": "Prevalence (P), prevalence ratio (PR), and odds ratio (OR) are the typical measures in cross-sectional designs.",
        "widget": "binary_2x2",
    },
    "Case Series / Case Report": {
        "title": "Proportion & Confidence Interval",
        "formulas": [
            r"p = \frac{k}{n}",
            r"CI_{\text{Wilson}} = \frac{p + \frac{z^2}{2n} \pm z\sqrt{\frac{p(1-p)}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}",
        ],
        "description": "A case series reports the proportion of participants with a given outcome. The Wilson confidence interval is recommended for binomial proportions.",
        "widget": "single_proportion",
    },
    "Crossover Trial": {
        "title": "Mean Difference (Paired)",
        "formulas": [
            r"\bar{d} = \frac{1}{n}\sum_{i=1}^n (X_{i,A} - X_{i,B})",
            r"t = \frac{\bar{d}}{s_d / \sqrt{n}}",
            r"d_z = \frac{\bar{d}}{s_d}",
        ],
        "description": "Each participant serves as their own control. The paired t-test evaluates whether the mean within-person difference differs from zero.",
        "widget": "paired_continuous",
    },
    "Factorial Design": {
        "title": "Main Effects & Interaction",
        "formulas": [
            r"A_{\text{effect}} = \frac{1}{2}(\bar{Y}_{A+} - \bar{Y}_{A-})",
            r"AB_{\text{interaction}} = \frac{1}{2}(\bar{Y}_{A+B+} - \bar{Y}_{A+B-} - \bar{Y}_{A-B+} + \bar{Y}_{A-B-})",
        ],
        "description": "Factorial designs estimate main effects of each factor and their interaction. A 2x2 layout with sliders shows the four cell means.",
        "widget": "factorial_2x2",
    },
    "Diagnostic Accuracy Study": {
        "title": "Sensitivity & Specificity",
        "formulas": [
            r"Se = \frac{TP}{TP + FN} \quad Sp = \frac{TN}{TN + FP}",
            r"PPV = \frac{TP}{TP + FP} \quad NPV = \frac{TN}{TN + FN}",
            r"LR+ = \frac{Se}{1-Sp} \quad LR- = \frac{1-Se}{Sp}",
        ],
        "description": "Sensitivity and specificity measure intrinsic test accuracy. PPV and NPV depend on disease prevalence. Likelihood ratios combine both dimensions.",
        "widget": "diagnostic",
    },
    "Non-inferiority / Equivalence Trial": {
        "title": "Non-inferiority Margin & CI",
        "formulas": [
            r"\Delta = p_{\text{new}} - p_{\text{control}}",
            r"H_0: \Delta \leq -\delta \quad H_1: \Delta > -\delta",
        ],
        "description": "Non-inferiority is declared when the lower bound of the CI for the difference exceeds the pre-specified margin -delta. Equivalence requires the entire CI to lie within +/-delta.",
        "widget": "non_inferiority",
    },
    "Single-Arm Trial": {
        "title": "Response Rate",
        "formulas": [
            r"p = \frac{\text{responders}}{n}",
            r"CI_{\text{Wilson}} = \frac{p + \frac{z^2}{2n} \pm z\sqrt{\frac{p(1-p)}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}",
        ],
        "description": "The primary endpoint is typically the proportion of patients achieving a pre-defined response, reported with a Wilson confidence interval.",
        "widget": "single_proportion",
    },
    "Cluster Randomized Trial (CRT)": {
        "title": "Intracluster Correlation & Design Effect",
        "formulas": [
            r"ICC = \frac{\sigma^2_b}{\sigma^2_b + \sigma^2_w}",
            r"DE = 1 + (m-1) \times ICC",
            r"n_{\text{eff}} = \frac{n}{DE}",
        ],
        "description": "The intracluster correlation coefficient (ICC) measures within-cluster similarity. The design effect (DE) inflates the required sample size to account for clustering.",
        "widget": "icc_calculator",
    },
    "Stepped Wedge Design": {
        "title": "Time-Adjusted Treatment Effect",
        "formulas": [
            r"\log\left(\frac{p_{ij}}{1-p_{ij}}\right) = \beta_0 + \beta_1 \cdot X_{ij} + \theta_t + u_i",
        ],
        "description": "In a stepped wedge, the treatment effect is estimated from a mixed model adjusting for time period and cluster random effects. The widget below shows a simplified binary outcome analysis.",
        "widget": "binary_2x2",
    },
    "Systematic Review": {
        "title": "Summary Effect Size",
        "formulas": [
            r"\bar{\theta} = \frac{\sum w_i \theta_i}{\sum w_i}",
            r"w_i = \frac{1}{v_i + \tau^2}",
        ],
        "description": "Individual study effects are weighted by precision. Under a random-effects model, tau-squared accounts for between-study heterogeneity.",
        "widget": "meta_forest",
    },
    "Meta-Analysis": {
        "title": "Pooled Effect & Heterogeneity",
        "formulas": [
            r"\bar{\theta}_{FE} = \frac{\sum w_i \theta_i}{\sum w_i}, \quad w_i = \frac{1}{v_i}",
            r"\bar{\theta}_{RE} = \frac{\sum w_i^* \theta_i}{\sum w_i^*}, \quad w_i^* = \frac{1}{v_i + \hat{\tau}^2}",
            r"I^2 = \frac{Q - (k-1)}{Q} \times 100\%",
        ],
        "description": "Fixed-effect (FE) and random-effects (RE) pooled estimates. I-squared quantifies the proportion of total variation due to heterogeneity.",
        "widget": "meta_forest",
    },
    "Narrative Review": {
        "title": "Narrative Synthesis",
        "formulas": [],
        "description": "A narrative review synthesizes findings qualitatively rather than quantitatively. Outcome measures vary by topic and are reported descriptively. No single formula applies across all narrative reviews.",
        "widget": "descriptive_only",
    },
    "Scoping Review": {
        "title": "Evidence Mapping",
        "formulas": [],
        "description": "Scoping reviews map the literature without quantitative synthesis. Outcome measures are reported as counts of studies, thematic summaries, and knowledge gaps. No single formula applies.",
        "widget": "descriptive_only",
    },
    "Pilot / Feasibility Study": {
        "title": "Feasibility Metrics",
        "formulas": [
            r"\text{Recruitment Rate} = \frac{\text{enrolled}}{\text{eligible} \times \text{time}}",
            r"\text{Retention Rate} = \frac{\text{completed}}{\text{enrolled}}",
            r"\text{Fidelity} = \frac{\text{sessions delivered}}{\text{sessions planned}}",
        ],
        "description": "Pilot studies estimate feasibility parameters -- recruitment, retention, protocol fidelity -- to inform the design of a definitive trial.",
        "widget": "pilot_metrics",
    },
    "Ecological Study": {
        "title": "Standardized Mortality/Morbidity Ratio",
        "formulas": [
            r"SMR = \frac{O}{E}",
            r"CI_{\text{Byar}} = \left( O \left(1 - \frac{1}{9O} - \frac{z}{3\sqrt{O}}\right)^3, (O+1)\left(1 - \frac{1}{9(O+1)} + \frac{z}{3\sqrt{O+1}}\right)^3 \right)",
        ],
        "description": "The standardized mortality ratio (SMR) compares observed events (O) to expected events (E) based on a reference population rate.",
        "widget": "ecological_smr",
    },
    "Critical Review": {
        "title": "Critical Appraisal",
        "formulas": [],
        "description": "Critical reviews evaluate the quality and strength of existing evidence. Outcome measures are not pooled; instead, studies are assessed for bias, relevance, and methodological rigor.",
        "widget": "descriptive_only",
    },
    "State-of-the-Art Review": {
        "title": "Current State Synthesis",
        "formulas": [],
        "description": "State-of-the-art reviews summarize the current knowledge landscape. Quantitative outcome measures are not typically the focus; the review highlights trends, controversies, and future directions.",
        "widget": "descriptive_only",
    },
    "Screening Program Study": {
        "title": "Predictive Values & Detection",
        "formulas": [
            r"PPV = \frac{\text{Se} \times P}{(\text{Se} \times P) + (1-\text{Sp}) \times (1-P)}",
            r"NPV = \frac{\text{Sp} \times (1-P)}{(\text{Sp} \times (1-P)) + (1-\text{Se}) \times P}",
            r"\text{False Positive Rate} = (1-\text{Sp}) \times (1-P)",
            r"\text{Detection Rate} = \text{Se} \times P",
        ],
        "description": "Positive and negative predictive values, plus the detection rate and false-positive rate, computed from sensitivity, specificity, and screening prevalence.",
        "widget": "screening",
    },
    "Economic Evaluation (Health Economics)": {
        "title": "Incremental Cost-Effectiveness",
        "formulas": [
            r"ICER = \frac{C_{\text{new}} - C_{\text{control}}}{Q_{\text{new}} - Q_{\text{control}}}",
            r"NMB = (Q_{\text{new}} - Q_{\text{control}}) \times \lambda - (C_{\text{new}} - C_{\text{control}})",
        ],
        "description": "The incremental cost-effectiveness ratio (ICER) and net monetary benefit (NMB) compare the additional cost of a new intervention against its additional health gain.",
        "widget": "economic_evaluation",
    },
    "N-of-1 Trial": {
        "title": "Within-Patient Mean Difference",
        "formulas": [
            r"\bar{d} = \frac{1}{k}\sum_{j=1}^k (X_{j,\text{active}} - X_{j,\text{placebo}})",
            r"t = \frac{\bar{d}}{s_d / \sqrt{k}}",
        ],
        "description": "In a single patient, repeated active-versus-placebo pairs are compared with a paired t-statistic on the within-patient mean difference.",
        "widget": "paired_continuous",
    },
    "Case-Crossover Study": {
        "title": "Matched-Pairs Odds Ratio",
        "formulas": [
            r"OR = \frac{b}{c}",
        ],
        "description": "The conditional (matched-pairs) odds ratio is the ratio of the two discordant pair counts: b (exposed only in the hazard period) over c (exposed only in a control period).",
        "widget": "case_crossover",
    },
    "Network Meta-Analysis": {
        "title": "Indirect Treatment Comparison (Bucher)",
        "formulas": [
            r"\ln OR_{AB} = \ln OR_{AC} - \ln OR_{BC}",
            r"SE^2 = SE_{AC}^2 + SE_{BC}^2",
        ],
        "description": "The Bucher (indirect) method combines direct estimates of A-vs-C and B-vs-C on the log scale to estimate the A-vs-B comparison and its variance.",
        "widget": "indirect_comparison",
    },
    "Difference-in-Differences (Natural Experiment)": {
        "title": "DiD Estimate",
        "formulas": [
            r"\hat{\delta} = (\bar{Y}_{T,post} - \bar{Y}_{T,pre}) - (\bar{Y}_{C,post} - \bar{Y}_{C,pre})",
        ],
        "description": "The difference-in-differences estimator subtracts the pre/post change in the comparison group from the pre/post change in the treated group, removing parallel time trends.",
        "widget": "diff_in_diff",
    },
    "Decision-Analytic (Markov) Modeling": {
        "title": "Cohort QALYs & Cost",
        "formulas": [
            r"\text{newstate} = \text{oldstate} \times \mathbf{P}",
            r"\text{QALYs} = \sum_t (\text{utility}_t \times \text{alive}_t)",
        ],
        "description": "A Markov cohort model cycles a population through mutually exclusive health states; utilities and costs accumulated each cycle yield total QALYs and cost.",
        "widget": "markov_model",
    },
    "Adaptive / Platform Trial": {
        "title": "Adaptive Decision Metrics",
        "formulas": [],
        "description": "Adaptive and platform trials use pre-planned, data-driven modifications (interim analyses, dropping arms, response-adaptive randomization). Ending metrics vary, so no single formula applies.",
        "widget": "descriptive_only",
    },
}


# ===================================================================
# Data loading
# ===================================================================

def _load_designs() -> List[Dict[str, Any]]:
    """Return the full list of study design dictionaries.

    The desktop app is self-contained: the legacy WebApp JSON may or may
    not be present. Embedded records always win/back-fill so that all
    designs render regardless of the external file's availability.
    """
    external: List[Dict[str, Any]] = []
    if os.path.exists(_DATA_PATH):
        try:
            with open(_DATA_PATH, "r", encoding="utf-8") as f:
                external = json.load(f)
        except (json.JSONDecodeError, OSError):
            external = []

    embedded_by_name = {d["name"]: d for d in _EMBEDDED_DESIGNS}
    seen: set[str] = set()
    result: List[Dict[str, Any]] = []
    for d in external:
        seen.add(d["name"])
        if d["name"] in embedded_by_name:
            merged = {**embedded_by_name[d["name"]], **d}
            merged["sections"] = {
                **embedded_by_name[d["name"]].get("sections", {}),
                **d.get("sections", {}),
            }
            result.append(merged)
        else:
            result.append(d)
    for name, d in embedded_by_name.items():
        if name not in seen:
            result.append(d)
    return result


def get_designs() -> List[Dict[str, Any]]:
    """Return the full list of study design dictionaries."""
    return _load_designs()


def get_design(name: str) -> Optional[Dict[str, Any]]:
    """Return a single design dict matched by *exact* name, or None."""
    for d in _load_designs():
        if d["name"] == name:
            return _convert_design_sections(d)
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
    nnt = abs(_safe_div(1.0, rd, inf_val=float("inf"))) if rd != 0 else float("inf")

    return {
        "measures": [
            {"label": "Risk (Exposed)", "value": round(risk_exposed, 3)},
            {"label": "Risk (Unexposed)", "value": round(risk_unexposed, 3)},
            {"label": "Risk Ratio (RR)", "value": round(rr, 3)},
            {"label": "Risk Difference (RD)", "value": round(rd, 3)},
            {"label": "Odds Ratio (OR)", "value": round(or_val, 3)},
            {"label": "NNT", "value": round(nnt, 1) if nnt != float("inf") else "\u221e"},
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
            {"label": "95% CI (OR)", "value": f"[{ci_low:.3f}, {ci_high:.3f}]"},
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
            {"label": "95% CI (diff)", "value": f"[{ci_low:.3f}, {ci_high:.3f}]"},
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
            {"label": "95% CI", "value": f"[{ci_low:.4f}, {ci_high:.4f}]"},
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
    ab_int = ((y11 - y10) - (y01 - y00)) / 2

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
            {"label": "95% CI (FE)", "value": f"[{fe_ci_low:.3f}, {fe_ci_high:.3f}]"},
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
            {"label": "False Positive Rate", "value": round(fpr, 4)},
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
    """Score all designs against the six radio-button parameters and
    return the top-4 recommendations.

    Parameters
    ----------
    params : dict
        Expected keys (values are the *label strings* from the radio widgets):
        - ``has_intervention``   e.g. "Yes - I control the exposure"
        - ``randomization``      e.g. "Yes" / "No" / "Not applicable (no intervention)"
        - ``timeline``           e.g. "After the intervention (prospective)"
        - ``comparison``         e.g. "Yes - a separate control/comparison group"
        - ``outcome_rarity``     e.g. "No - common outcome (>10%)"
        - ``cluster``            e.g. "No - individual level"

    Returns
    -------
    dict
        ``{"recommendations": [ {"name", "icon", "evidence_pyramid",
        "aliases", "match_pct"} , ...], "all_designs": [...]}``
    """
    designs = _load_designs()

    has_intervention = params.get("has_intervention", "")
    randomization = params.get("randomization", "")
    timeline = params.get("timeline", "")
    comparison = params.get("comparison", "")
    outcome_rarity = params.get("outcome_rarity", "")
    cluster = params.get("cluster", "")

    scores: Dict[str, float] = {}
    for d in designs:
        score = 0.0
        n_criteria = 0

        if has_intervention.startswith("Yes"):
            if randomization == "Yes":
                if cluster == "No - individual level":
                    if timeline == "After the intervention (prospective)":
                        score += 3 if "RCT" in d["name"] else 0
                    else:
                        score += 1 if "RCT" in d["name"] else 0
                else:
                    score += 2 if "Cluster" in d["name"] else 0
                n_criteria += 1
            else:
                if any(kw in d["name"] for kw in ("Case", "Cohort", "Stepped")):
                    score += 1
                n_criteria += 1
        else:
            if comparison == "Yes - a separate control/comparison group":
                if timeline == "Looking back (retrospective)":
                    score += 2 if "Case-Control" in d["name"] else 0
                elif timeline == "After the intervention (prospective)":
                    score += 2 if "Cohort" in d["name"] else 0
                n_criteria += 1

            if outcome_rarity.startswith("Yes"):
                score += 2 if "Case-Control" in d["name"] else 0
                n_criteria += 1
            elif outcome_rarity.startswith("No"):
                score += 2 if "Cohort" in d["name"] or "Cross-Sectional" in d["name"] else 0
                n_criteria += 1

            if timeline == "At the same time (cross-sectional)":
                score += 3 if "Cross-Sectional" in d["name"] else 0
                n_criteria += 1

        if comparison == "Each participant serves as their own control":
            score += 3 if "Crossover" in d["name"] else 0
            n_criteria += 1
        elif comparison == "No - all participants receive the same treatment":
            score += 3 if "Single-Arm" in d["name"] else 0
            n_criteria += 1

        scores[d["name"]] = score / max(n_criteria, 1)

    top_n = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:4]
    top_designs = [(name, score) for name, score in top_n if score > 0]

    recommendations = []
    for name, score in top_designs:
        d = next(dd for dd in designs if dd["name"] == name)
        recommendations.append({
            "name": d["name"],
            "icon": d["icon"],
            "evidence_pyramid": d["evidence_pyramid"],
            "aliases": d.get("aliases", []),
            "match_pct": round(score, 2),
        })

    all_designs = [
        {"name": d["name"], "icon": d["icon"], "evidence_pyramid": d["evidence_pyramid"]}
        for d in designs
    ]

    return {
        "recommendations": recommendations,
        "all_designs": all_designs,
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
