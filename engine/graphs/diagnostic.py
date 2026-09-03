"""Diagnostic Accuracy Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from scipy import stats

from .shared import finalize_figure


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


def confusion_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    prevalence = float(_num(controls, "prevalence", 0.3))
    sensitivity = float(_num(controls, "sensitivity", 0.85))
    specificity = float(_num(controls, "specificity", 0.90))

    np.random.seed(42)
    n_pos = int(n * prevalence)
    n_neg = n - n_pos
    tp = int(n_pos * sensitivity)
    fn = n_pos - tp
    tn = int(n_neg * specificity)
    fp = n_neg - tn
    cm = [[tn, fp], [fn, tp]]
    ppv = tp / (tp + fp) if (tp + fp) > 0 else 0
    npv = tn / (tn + fn) if (tn + fn) > 0 else 0
    acc = (tp + tn) / n
    labels = ["Predicted Negative", "Predicted Positive"]
    true_labels = ["True Negative", "True Positive"]
    fig = go.Figure(
        data=go.Heatmap(
            z=cm,
            x=labels,
            y=true_labels,
            text=[[f"{cm[0][0]}", f"{cm[0][1]}"], [f"{cm[1][0]}", f"{cm[1][1]}"]],
            texttemplate="%{text}",
            textfont=dict(size=16),
            colorscale="Blues",
            showscale=False,
            hovertemplate="%{y}<br>%{x}<br>Count: %{z}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Predicted",
        yaxis_title="Actual",
    )
    return finalize_figure(fig, height=350)


def roc_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    auc = float(_num(controls, "auc", 0.85))
    show_threshold = bool(_num(controls, "show_optimal_threshold", True))
    show_chance = bool(_num(controls, "show_chance_line", True))

    np.random.seed(42)
    n_pos = n // 2
    n_neg = n - n_pos
    d_prime = stats.norm.ppf(auc) * np.sqrt(2) if auc < 0.99 else 5
    scores_pos = np.random.normal(d_prime / 2, 1, n_pos)
    scores_neg = np.random.normal(-d_prime / 2, 1, n_neg)
    scores = np.concatenate([scores_neg, scores_pos])
    labels = np.concatenate([np.zeros(n_neg), np.ones(n_pos)])
    thresholds = np.sort(scores)
    tpr, fpr = [], []
    for thresh in thresholds:
        pred = (scores >= thresh).astype(int)
        tp = np.sum((pred == 1) & (labels == 1))
        fp = np.sum((pred == 1) & (labels == 0))
        fn_ = np.sum((pred == 0) & (labels == 1))
        tn_ = np.sum((pred == 0) & (labels == 0))
        tpr.append(tp / (tp + fn_) if (tp + fn_) > 0 else 0)
        fpr.append(fp / (fp + tn_) if (fp + tn_) > 0 else 0)
    tpr, fpr = np.array(tpr), np.array(fpr)
    idx = np.argsort(fpr)
    fpr_s, tpr_s = fpr[idx], tpr[idx]
    auc_actual = np.trapezoid(tpr_s, fpr_s)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=fpr_s,
            y=tpr_s,
            mode="lines",
            name=f"ROC (AUC = {auc_actual:.3f})",
            line=dict(color="#4C78A8", width=3),
            hovertemplate="FPR = %{x:.3f}<br>TPR = %{y:.3f}<extra></extra>",
        )
    )
    if show_chance:
        fig.add_trace(
            go.Scatter(
                x=[0, 1],
                y=[0, 1],
                mode="lines",
                name="Chance",
                line=dict(color="rgba(200,200,200,0.5)", dash="dash"),
            )
        )
    if show_threshold:
        youden = tpr_s - fpr_s
        best_idx = np.argmax(youden)
        fig.add_trace(
            go.Scatter(
                x=[fpr_s[best_idx]],
                y=[tpr_s[best_idx]],
                mode="markers",
                name="Optimal Threshold",
                marker=dict(color="#E45756", size=12, symbol="star"),
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="False Positive Rate (1 - Specificity)",
        yaxis_title="True Positive Rate (Sensitivity)",
        xaxis=dict(range=[0, 1]),
        yaxis=dict(range=[0, 1]),
    )
    return finalize_figure(fig, height=400)


def pr_curve_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    prevalence = float(_num(controls, "prevalence", 0.1))
    sep = float(_num(controls, "class_separation", 1.5))
    show_baseline = bool(_num(controls, "show_baseline", True))

    np.random.seed(42)
    n_pos = max(1, int(n * prevalence))
    n_neg = n - n_pos
    scores_pos = np.random.normal(sep / 2, 1, n_pos)
    scores_neg = np.random.normal(-sep / 2, 1, n_neg)
    scores = np.concatenate([scores_neg, scores_pos])
    labels = np.concatenate([np.zeros(n_neg), np.ones(n_pos)])
    thresholds = np.sort(scores)
    prec, rec = [], []
    for thresh in thresholds:
        pred = (scores >= thresh).astype(int)
        tp = np.sum((pred == 1) & (labels == 1))
        fp = np.sum((pred == 1) & (labels == 0))
        fn_ = np.sum((pred == 0) & (labels == 1))
        prec.append(tp / (tp + fp) if (tp + fp) > 0 else 1.0)
        rec.append(tp / (tp + fn_) if (tp + fn_) > 0 else 1.0)
    prec, rec = np.array(prec)[::-1], np.array(rec)[::-1]
    baseline = n_pos / n
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=rec,
            y=prec,
            mode="lines",
            name="PR Curve",
            line=dict(color="#4C78A8", width=3),
            fill="tozeroy",
            hovertemplate="Recall = %{x:.3f}<br>Precision = %{y:.3f}<extra></extra>",
        )
    )
    if show_baseline:
        fig.add_hline(
            y=baseline,
            line_dash="dash",
            line_color="rgba(200,200,200,0.5)",
            annotation_text=f"Baseline (Prevalence = {baseline:.2%})",
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="Recall (Sensitivity)",
        yaxis_title="Precision (PPV)",
        xaxis=dict(range=[0, 1]),
        yaxis=dict(range=[0, 1]),
    )
    return finalize_figure(fig, height=400)


def threshold_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    sep = float(_num(controls, "class_separation", 1.5))
    prevalence = float(_num(controls, "prevalence", 0.3))
    cost_fp = float(_num(controls, "cost_fp_relative", 1.0))

    np.random.seed(42)
    n_pos = int(n * prevalence)
    n_neg = n - n_pos
    scores_pos = np.random.normal(sep / 2, 1, n_pos)
    scores_neg = np.random.normal(-sep / 2, 1, n_neg)
    scores = np.concatenate([scores_neg, scores_pos])
    labels = np.concatenate([np.zeros(n_neg), np.ones(n_pos)])
    thresholds = np.linspace(min(scores), max(scores), 100)
    sens, spec, costs = [], [], []
    for thresh in thresholds:
        pred = (scores >= thresh).astype(int)
        tp = np.sum((pred == 1) & (labels == 1))
        fp = np.sum((pred == 1) & (labels == 0))
        fn_ = np.sum((pred == 0) & (labels == 1))
        tn_ = np.sum((pred == 0) & (labels == 0))
        sens.append(tp / max(tp + fn_, 1))
        spec.append(tn_ / max(tn_ + fp, 1))
        costs.append(fp * cost_fp + fn_ * 1.0)
    opt_idx = np.argmin(costs)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=thresholds,
            y=sens,
            mode="lines",
            name="Sensitivity",
            line=dict(color="#4C78A8", width=2),
            hovertemplate="Threshold = %{x:.2f}<br>Sensitivity = %{y:.3f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=thresholds,
            y=spec,
            mode="lines",
            name="Specificity",
            line=dict(color="#E45756", width=2),
            hovertemplate="Threshold = %{x:.2f}<br>Specificity = %{y:.3f}<extra></extra>",
        )
    )
    fig.add_vline(
        x=thresholds[opt_idx],
        line_dash="dash",
        line_color="green",
        annotation_text=f"Optimal = {thresholds[opt_idx]:.2f}",
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="Threshold",
        yaxis_title="Rate",
        yaxis=dict(range=[0, 1]),
    )
    return finalize_figure(fig, height=400)


def calibration_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 500))
    calibration = float(_num(controls, "calibration_slope", 1.0))
    noise = float(_num(controls, "calibration_noise", 0.05))
    n_bins = int(_num(controls, "num_bins", 10))

    np.random.seed(42)
    true_probs = np.random.uniform(0.05, 0.95, n)
    pred_probs = true_probs**calibration
    pred_probs = np.clip(pred_probs + np.random.normal(0, noise, n), 0.01, 0.99)
    y = (np.random.uniform(0, 1, n) < true_probs).astype(int)
    bins = np.linspace(0, 1, n_bins + 1)
    bin_centers = (bins[:-1] + bins[1:]) / 2
    bin_mean_pred, bin_mean_obs = [], []
    for i in range(n_bins):
        mask = (pred_probs >= bins[i]) & (pred_probs < bins[i + 1])
        if mask.sum() > 0:
            bin_mean_pred.append(np.mean(pred_probs[mask]))
            bin_mean_obs.append(np.mean(y[mask]))
        else:
            bin_mean_pred.append(bin_centers[i])
            bin_mean_obs.append(bin_centers[i])
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=bin_mean_pred,
            y=bin_mean_obs,
            mode="markers+lines",
            name="Model",
            marker=dict(color="#4C78A8", size=10),
            line=dict(color="#4C78A8", width=2),
            hovertemplate="Predicted = %{x:.3f}<br>Observed = %{y:.3f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Perfect Calibration",
            line=dict(color="rgba(200,200,200,0.5)", dash="dash"),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="Predicted Probability",
        yaxis_title="Observed Proportion",
        xaxis=dict(range=[0, 1]),
        yaxis=dict(range=[0, 1]),
    )
    return finalize_figure(fig, height=400)


# =========================
# CONTROLS SCHEMAS + HELP
# =========================

_CM_HELP = {
    "interpretation": [
        "Diagonal = correct predictions",
        "Off-diagonal = errors",
        "Top-right (FP) = Type I error",
        "Bottom-left (FN) = Type II error",
        "PPV depends on prevalence",
    ],
    "when_to_use": [
        "Evaluate binary classifiers",
        "Compare diagnostic tests",
        "Understand error types",
        "Choose operating threshold",
    ],
    "tests": [
        "McNemar's test (paired comparison)",
        "Cohen's Kappa",
        "ROC-AUC",
        "Diagnostic likelihood ratios",
    ],
    "mistake": (
        "Accuracy is misleading with imbalanced classes. "
        "A test with 95% accuracy on 5% prevalence "
        "could be useless (always predict negative). "
        "Always report PPV, NPV, and prevalence."
    ),
}

_ROC_HELP = {
    "interpretation": [
        "Curve closer to top-left = better",
        "AUC = probability correct ranking",
        "AUC 0.5 = guessing",
        "AUC 0.8+ = good discrimination",
        "Star = Youden's optimal threshold",
    ],
    "when_to_use": [
        "Compare diagnostic tests",
        "Assess model discrimination",
        "Choose optimal threshold",
        "Meta-analysis of test accuracy",
    ],
    "tests": [
        "DeLong test (compare AUCs)",
        "Hanley-McNeil test",
        "Bootstrap AUC comparison",
        "Sensitivity analysis",
    ],
    "mistake": (
        "AUC ignores calibration - a model can have "
        "high AUC but poorly calibrated probabilities. "
        "Always check calibration (calibration plot) "
        "alongside ROC analysis."
    ),
}

_PR_HELP = {
    "interpretation": [
        "Higher curve = better",
        "Baseline = always-predict-positive",
        "PR better than ROC for imbalanced",
        "AP = area under PR curve",
    ],
    "when_to_use": [
        "Imbalanced classification",
        "Rare disease detection",
        "Fraud/anomaly detection",
        "When PPV matters more",
    ],
    "tests": [
        "Average Precision (AP)",
        "F1 score (harmonic of P,R)",
        "F-beta score (weighted F1)",
        "Bootstrap PR comparison",
    ],
    "mistake": (
        "PR curves from small samples are noisy and "
        "can show high precision simply by chance. "
        "Always use confidence bands (bootstrap) "
        "when sample size is limited."
    ),
}

_THRESHOLD_HELP = {
    "interpretation": [
        "Blue = sensitivity (catch positives)",
        "Red = specificity (avoid false alarms)",
        "Tradeoff: increase one = decrease other",
        "Green = optimal based on costs",
    ],
    "when_to_use": [
        "Choose diagnostic cutoff",
        "Balance sensitivity vs specificity",
        "Incorporate cost of errors",
        "Laboratory test thresholds",
    ],
    "tests": [
        "ROC analysis",
        "Youden's index",
        "Cost-benefit analysis",
        "Decision curve analysis",
    ],
    "mistake": (
        "Youden's index (max sensitivity + specificity - 1) "
        "treats FP and FN equally. In medicine, FN is often "
        "more costly (missed diagnosis). Adjust threshold "
        "based on clinical consequences, not statistics."
    ),
}

_CALIBRATION_HELP = {
    "interpretation": [
        "Points on diagonal = perfectly calibrated",
        "Above diagonal = underestimated probability",
        "Below diagonal = overestimated probability",
        "Slope < 1 = overconfident (common)",
    ],
    "when_to_use": [
        "Assess probability accuracy",
        "Check model reliability",
        "Compare risk prediction models",
        "Before clinical deployment",
    ],
    "tests": [
        "Hosmer-Lemeshow test",
        "Brier score",
        "Spiegelhalter z-test",
        "Calibration intercept & slope",
    ],
    "mistake": (
        "Hosmer-Lemeshow test is sensitive to binning "
        "choices and sample size. Large samples will "
        "reject even well-calibrated models. Use "
        "calibration plots + intercept/slope instead."
    ),
}


GRAPHS = {
    "Confusion Matrix Explorer": _spec("confusion-matrix-explorer", confusion_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 1000, "step": 10, "default": 200},
        {"name": "prevalence", "kind": "number", "min": 0.05, "max": 0.95, "step": 0.05, "default": 0.3,
         "help": "Proportion of actual positives"},
        {"name": "sensitivity", "kind": "number", "min": 0.5, "max": 1.0, "step": 0.01, "default": 0.85},
        {"name": "specificity", "kind": "number", "min": 0.5, "max": 1.0, "step": 0.01, "default": 0.90},
    ], _CM_HELP),
    "ROC Curve Explorer": _spec("roc-curve-explorer", roc_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 100},
        {"name": "auc", "kind": "number", "min": 0.5, "max": 1.0, "step": 0.01, "default": 0.85,
         "help": "0.5 = random, 1.0 = perfect"},
        {"name": "show_optimal_threshold", "kind": "boolean", "default": True},
        {"name": "show_chance_line", "kind": "boolean", "default": True},
    ], _ROC_HELP),
    "Precision-Recall Curve": _spec("precision-recall-curve", pr_curve_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 200},
        {"name": "prevalence", "kind": "number", "min": 0.02, "max": 0.5, "step": 0.01, "default": 0.1,
         "help": "Lower = more imbalanced"},
        {"name": "class_separation", "kind": "number", "min": 0.5, "max": 3.0, "step": 0.1, "default": 1.5},
        {"name": "show_baseline", "kind": "boolean", "default": True},
    ], _PR_HELP),
    "Sensitivity-Specificity Threshold Explorer": _spec("sensitivity-specificity-threshold-explorer", threshold_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 200},
        {"name": "class_separation", "kind": "number", "min": 0.5, "max": 3.0, "step": 0.1, "default": 1.5},
        {"name": "prevalence", "kind": "number", "min": 0.05, "max": 0.95, "step": 0.05, "default": 0.3},
        {"name": "cost_fp_relative", "kind": "number", "min": 0.1, "max": 10.0, "step": 0.1, "default": 1.0,
         "help": "Higher = penalize false positives more"},
    ], _THRESHOLD_HELP),
    "Calibration Plot": _spec("calibration-plot", calibration_graph, [
        {"name": "sample_size", "kind": "number", "min": 100, "max": 2000, "step": 50, "default": 500},
        {"name": "calibration_slope", "kind": "number", "min": 0.0, "max": 2.0, "step": 0.05, "default": 1.0,
         "help": "1.0 = perfect, < 1 = overconfident, > 1 = underconfident"},
        {"name": "calibration_noise", "kind": "number", "min": 0.0, "max": 0.3, "step": 0.01, "default": 0.05},
        {"name": "num_bins", "kind": "number", "min": 5, "max": 20, "step": 1, "default": 10},
    ], _CALIBRATION_HELP),
}
