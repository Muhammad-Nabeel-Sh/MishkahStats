"""Ported survival, diagnostic-accuracy and other tests (Phase 3 batch 5c).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute
(features/widgets/survival.py, diagnostic.py, other.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats as sps

from results import figure, format_p_value, info, result, success, table, warning


# =========================
# SURVIVAL
# =========================

def _km_est(tt, ee):
    d = pd.DataFrame({"t": tt, "e": ee}).sort_values("t")
    ut = sorted(d["t"].unique())
    s = 1.0
    ot, os = [0.0], [1.0]
    for ti in ut:
        nr = (d["t"] >= ti).sum()
        ne = d.loc[d["t"] == ti, "e"].sum()
        if nr > 0:
            s *= 1 - ne / nr
        ot.extend([ti, ti])
        os.extend([os[-1], s])
    return np.array(ot), np.array(os)


def _km_ci(tt, ee):
    d = pd.DataFrame({"t": tt, "e": ee}).sort_values("t")
    ut = sorted(d["t"].unique())
    s, cv = 1.0, 0.0
    ot, os, olo, ohi = [0.0], [1.0], [1.0], [1.0]
    for ti in ut:
        nr = (d["t"] >= ti).sum()
        ne = d.loc[d["t"] == ti, "e"].sum()
        if nr > 0 and ne > 0:
            s *= 1 - ne / nr
            if nr > ne:
                cv += ne / (nr * (nr - ne))
        elif nr > 0:
            s *= 1 - ne / nr
        se = s * np.sqrt(cv) if cv > 0 else 0.0
        lo = np.clip(s - 1.96 * se, 0, 1)
        hi = np.clip(s + 1.96 * se, 0, 1)
        ot.extend([ti, ti])
        os.extend([os[-1], s])
        olo.extend([olo[-1], lo])
        ohi.extend([ohi[-1], hi])
    return np.array(ot), np.array(os), np.array(olo), np.array(ohi)


def _logrank(tt, ee, gg):
    sort_idx = np.argsort(tt)
    tt_s, ee_s, gg_s = tt[sort_idx], ee[sort_idx], gg[sort_idx]
    ut = sorted(set(tt_s))
    o1 = e1 = v1 = 0.0
    for ti in ut:
        mask_t = tt_s == ti
        ne = ee_s[mask_t].sum()
        if ne == 0:
            continue
        at_risk = tt_s >= ti
        n1 = (gg_s[at_risk] == 0).sum()
        n2 = (gg_s[at_risk] == 1).sum()
        nr = n1 + n2
        if nr < 2:
            continue
        d1 = (gg_s[mask_t & (ee_s == 1)] == 0).sum()
        o1 += d1
        e1 += ne * n1 / nr
        v1 += ne * n1 * n2 * (nr - ne) / (nr * nr * (nr - 1))
    if v1 <= 0:
        return 0.0, 1.0
    chi2 = (o1 - e1) ** 2 / v1
    return chi2, 1 - sps.chi2.cdf(chi2, 1)


def _survival_inputs(df, time_col, event_col, group, group1, group2):
    for col in (time_col, event_col, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[time_col, event_col, group]].dropna()
    t = pd.to_numeric(sub[time_col], errors="coerce")
    e = pd.to_numeric(sub[event_col], errors="coerce")
    sub = sub.assign(_t=t, _e=e).dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    levels = sub[group].unique().tolist()
    g1_val = group1 if group1 in levels else (levels[0] if levels else None)
    g2_val = group2 if (group2 in levels and group2 != g1_val) else next(
        (l for l in levels if l != g1_val), None)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    sub = sub[sub[group].isin([g1_val, g2_val])]
    t = sub["_t"].to_numpy(dtype=float)
    e = sub["_e"].to_numpy(dtype=float)
    g = np.array([0 if v == g1_val else 1 for v in sub[group]])
    if not (np.all(t >= 0) and np.isin(np.unique(e), [0, 1]).all()):
        raise ValueError("Time must be non-negative and event must be 0/1.")
    return t, e, g, str(g1_val), str(g2_val)


def kaplan_meier(df, dataset_id, time_col, event_col, group, group1=None,
                 group2=None, alpha: float = 0.05, **_):
    t, e, g, g1_name, g2_name = _survival_inputs(
        df, time_col, event_col, group, group1, group2)

    t1, s1 = _km_est(t[g == 0], e[g == 0])
    t2, s2 = _km_est(t[g == 1], e[g == 1])
    chi2, p = _logrank(t, e, g)
    med1 = t1[np.where(s1 <= 0.5)[0][0]] if (s1 <= 0.5).any() else None
    med2 = t2[np.where(s2 <= 0.5)[0][0]] if (s2 <= 0.5).any() else None

    blocks = [
        table(
            "Survival Summary",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["N", f"{len(t)}"],
                ["Events", f"{int(e.sum())}"],
                [f"Median survival ({g1_name})",
                 f"{med1:.2f}" if med1 is not None else "Not reached"],
                [f"Median survival ({g2_name})",
                 f"{med2:.2f}" if med2 is not None else "Not reached"],
                ["Log-rank χ²", f"{chi2:.4f}"],
                ["Log-rank p-value", format_p_value(p)],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Survival curves differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant survival difference (α = {alpha})."))

    colors = {g1_name: "#4C78A8", g2_name: "#E45756"}
    fills = {g1_name: "rgba(76,120,168,0.15)", g2_name: "rgba(228,87,86,0.15)"}
    fig = go.Figure()
    for grp, name in ((0, g1_name), (1, g2_name)):
        t_, s_, lo_, hi_ = _km_ci(t[g == grp], e[g == grp])
        fig.add_trace(go.Scatter(
            x=np.concatenate([t_, t_[::-1]]), y=np.concatenate([hi_, lo_[::-1]]),
            fill="toself", fillcolor=fills[name], line=dict(width=0),
            name=f"{name} 95% CI", showlegend=True))
        fig.add_trace(go.Scatter(
            x=t_, y=s_, mode="lines", line=dict(color=colors[name], width=2.5),
            name=name, legendgroup=name,
            hovertemplate="Time=%{x:.1f}<br>Survival=%{y:.3f}<extra></extra>"))
        cens_t = t[(g == grp) & (e == 0)]
        if len(cens_t) > 0:
            idxs = np.searchsorted(t_, cens_t, side="right") - 1
            fig.add_trace(go.Scatter(
                x=cens_t, y=s_[np.maximum(0, idxs)], mode="markers",
                marker=dict(color=colors[name], symbol="line-ns", size=7),
                showlegend=False, hoverinfo="skip"))
    fig.update_layout(template="plotly_dark", height=440, xaxis_title="Time",
                      yaxis_title="Survival probability", hovermode="x unified")
    blocks.append(figure("Kaplan-Meier curves", fig))

    syntax = (f"SURVIVAL TABLE={time_col} /STATUS={event_col}(1) "
              f"/STRATA={group}({g1_name} {g2_name}) /PLOT=SURVIVAL.")
    return result("kaplan_meier", "Kaplan-Meier Survival Analysis", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def log_rank(df, dataset_id, time_col, event_col, group, group1=None,
             group2=None, alpha: float = 0.05, **_):
    t, e, g, g1_name, g2_name = _survival_inputs(
        df, time_col, event_col, group, group1, group2)
    chi2, p = _logrank(t, e, g)

    blocks = [
        table(
            "Log-Rank Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["N", f"{len(t)}"],
                ["Events", f"{int(e.sum())}"],
                ["χ²", f"{chi2:.4f}"],
                ["p-value", format_p_value(p)],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Survival differs significantly between groups (p < {alpha})."))
    else:
        blocks.append(info(f"No significant group difference in survival (α = {alpha})."))

    fig = go.Figure()
    for grp, name in ((0, g1_name), (1, g2_name)):
        tt_g, ee_g = t[g == grp], e[g == grp]
        t_, s_ = _km_est(tt_g, ee_g)
        fig.add_trace(go.Scatter(x=t_, y=s_, mode="lines", name=name,
                                 line=dict(width=2.5)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title="Time",
                      yaxis_title="Survival probability",
                      title=f"Log-rank χ² = {chi2:.3f}")
    blocks.append(figure("Survival curves", fig))

    syntax = (f"SURVIVAL TABLE={time_col} /STATUS={event_col}(1) "
              f"/STRATA={group}({g1_name} {g2_name}) /TEST=LOGRANK.")
    return result("log_rank", "Log-Rank Test", blocks,
                  dataset_id=dataset_id, syntax=syntax)


# =========================
# DIAGNOSTIC ACCURACY
# =========================

def _confusion(df, col1, col2):
    """2×2 confusion metrics; rows=col1 (actual), cols=col2 (predicted).

    Positive = the second category in sorted order (1/Yes/True/...).
    """
    sub = df[[col1, col2]].dropna()
    ct = pd.crosstab(sub[col1], sub[col2])
    t = ct.values.astype(float)
    if t.shape != (2, 2):
        raise ValueError("Requires two binary variables (2×2 table).")
    # categories sorted: index 0 = negative, index 1 = positive
    tp = t[1, 1]
    fp = t[0, 1]
    fn = t[1, 0]
    tn = t[0, 0]
    labels1 = [str(ct.index[0]), str(ct.index[1])]
    labels2 = [str(ct.columns[0]), str(ct.columns[1])]
    return tp, fp, fn, tn, labels1, labels2


def sensitivity_specificity(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    tp, fp, fn, tn, l1, l2 = _confusion(df, col1, col2)
    sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    ppv = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    npv = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    accuracy = (tp + tn) / (tp + tn + fp + fn) if (tp + tn + fp + fn) > 0 else 0.0
    lr_pos = sensitivity / (1 - specificity) if (1 - specificity) > 0 else np.inf
    lr_neg = (1 - sensitivity) / specificity if specificity > 0 else np.inf
    f1 = 2 * (ppv * sensitivity) / (ppv + sensitivity) if (ppv + sensitivity) > 0 else 0.0
    dor = lr_pos / lr_neg if lr_neg > 0 else np.inf

    blocks = [
        table(
            "Diagnostic Accuracy",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Sensitivity", f"{sensitivity:.1%}"],
                ["Specificity", f"{specificity:.1%}"],
                ["Accuracy", f"{accuracy:.1%}"],
                ["PPV", f"{ppv:.1%}"],
                ["NPV", f"{npv:.1%}"],
                ["F1 score", f"{f1:.3f}"],
                ["LR+", f"{lr_pos:.3f}"],
                ["LR−", f"{lr_neg:.3f}"],
                ["Diagnostic odds ratio", f"{dor:.3f}" if np.isfinite(dor) else "∞"],
            ],
            footnote=f"Positive category = '{l1[1]}' (rows: {col1}, columns: {col2}). "
                     f"TP={tp:.0f}, FP={fp:.0f}, FN={fn:.0f}, TN={tn:.0f}.",
        ),
    ]
    blocks.append(info(
        "Rule-of-thumb: LR+ > 10 rules the condition in; LR− < 0.1 rules it out."))

    matrix = np.array([[tp, fn], [fp, tn]])
    fig = go.Figure(data=go.Heatmap(
        z=matrix,
        x=[f"Predicted {l2[1]}", f"Predicted {l2[0]}"],
        y=[f"Actual {l1[1]}", f"Actual {l1[0]}"],
        text=matrix.astype(int), texttemplate="%{text}", colorscale="Blues",
        showscale=False))
    fig.update_layout(template="plotly_dark", height=340, title="Confusion matrix")
    blocks.append(figure("Confusion matrix", fig))

    syntax = f"CROSSTABS /TABLES={col1} BY {col2} /STATISTICS=SENS SPEC."
    return result("sensitivity_specificity", "Sensitivity & Specificity Analysis", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def roc_curve(df, dataset_id, dv, score, alpha: float = 0.05, **_):
    from sklearn.metrics import auc, roc_curve as sk_roc

    if dv not in df.columns or score not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, score]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 20:
        raise ValueError("Need at least 20 complete observations.")
    y_true = (sub[dv].to_numpy() == sub[dv].to_numpy().max()).astype(int)
    if len(np.unique(sub[dv])) != 2:
        raise ValueError("Outcome must be binary.")
    y_scores = sub[score].to_numpy(dtype=float)
    fpr, tpr, _ = sk_roc(y_true, y_scores)
    roc_auc = auc(fpr, tpr)

    blocks = [
        table(
            "ROC Curve Analysis",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["AUC", f"{roc_auc:.4f}"],
                ["n", f"{len(sub)}"],
                ["Events", f"{int(y_true.sum())}"],
            ],
            footnote="AUC: 0.5 = chance, 0.7–0.8 acceptable, 0.8–0.9 excellent, >0.9 outstanding.",
        ),
    ]
    if roc_auc > 0.8:
        blocks.append(success(f"Excellent discrimination (AUC = {roc_auc:.3f})."))
    elif roc_auc > 0.7:
        blocks.append(info(f"Acceptable discrimination (AUC = {roc_auc:.3f})."))
    else:
        blocks.append(info(f"Poor discrimination (AUC = {roc_auc:.3f})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fpr, y=tpr, mode="lines",
                             name=f"ROC curve (AUC = {roc_auc:.3f})", fill="tozeroy"))
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines",
                             line=dict(dash="dash"), name="Random guess"))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="False positive rate (1 − specificity)",
                      yaxis_title="True positive rate (sensitivity)",
                      title=f"ROC — {score} predicting {dv}")
    blocks.append(figure("ROC curve", fig))

    syntax = f"ROC {dv} BY {score} /PLOT=CURVE."
    return result("roc_curve", "ROC Curve Analysis", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def likelihood_ratio(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    tp, fp, fn, tn, l1, l2 = _confusion(df, col1, col2)
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    lr_pos = sens / (1 - spec) if spec < 1 else np.inf
    lr_neg = (1 - sens) / spec if spec > 0 else np.inf

    blocks = [
        table(
            "Likelihood Ratio Analysis",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Sensitivity", f"{sens:.3f}"],
                ["Specificity", f"{spec:.3f}"],
                ["LR+", f"{lr_pos:.3f}" if np.isfinite(lr_pos) else "∞"],
                ["LR−", f"{lr_neg:.3f}" if np.isfinite(lr_neg) else "∞"],
            ],
        ),
    ]
    if lr_pos > 10 and lr_neg < 0.1:
        blocks.append(success("Strong test: rules the condition both in and out."))
    elif lr_pos > 10:
        blocks.append(info("LR+ > 10: strong evidence to rule the condition in."))
    elif lr_neg < 0.1:
        blocks.append(info("LR− < 0.1: strong evidence to rule the condition out."))
    else:
        blocks.append(info("Modest diagnostic value; neither LR threshold met."))

    syntax = f"CROSSTABS /TABLES={col1} BY {col2} /STATISTICS=LR."
    return result("likelihood_ratio", "Likelihood Ratio Analysis", blocks,
                  dataset_id=dataset_id, syntax=syntax)


# =========================
# OTHER
# =========================

def runs_test(df, dataset_id, dv, alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 10:
        raise ValueError("Need at least 10 observations.")
    median = np.median(x)
    binary = (x > median).astype(int)
    n1 = int(np.sum(binary == 1))
    n2 = int(np.sum(binary == 0))
    runs = 1 + int(np.sum(binary[1:] != binary[:-1]))
    expected = 1 + (2 * n1 * n2) / n
    var = (2 * n1 * n2 * (2 * n1 * n2 - n)) / (n**2 * (n - 1))
    z = (runs - expected) / np.sqrt(var) if var > 0 else 0.0
    p = 2 * (1 - sps.norm.cdf(abs(z)))

    blocks = [
        table(
            "Runs Test for Randomness",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Median", f"{median:.4f}"],
                ["Runs (observed)", f"{runs}"],
                ["Runs (expected)", f"{expected:.2f}"],
                ["z", f"{z:.4f}"],
                ["p-value", format_p_value(p)],
                ["Above median", f"{n1}"],
                ["Below/equal median", f"{n2}"],
            ],
            footnote="Too few runs → clustering; too many runs → alternating pattern.",
        ),
    ]
    if p < alpha:
        blocks.append(warning(f"Sequence is not random (p < {alpha})."))
    else:
        blocks.append(success(f"Sequence is consistent with randomness (p = {p:.4f})."))

    colors = ["#4C78A8" if b == 1 else "#F58518" for b in binary]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.arange(n), y=x, mode="lines+markers",
                             marker=dict(color=colors, size=6),
                             line=dict(color="gray", width=1), name="Sequence"))
    fig.add_hline(y=median, line_dash="dash", line_color="#E45756",
                  annotation_text=f"Median = {median:.2f}")
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="Position in sequence", yaxis_title=dv,
                      title=f"{runs} runs observed vs {expected:.1f} expected")
    blocks.append(figure("Sequence plot", fig))

    syntax = f"NPAR TESTS /RUNS (MEDIAN)={dv}."
    return result("runs_test", "Runs Test for Randomness", blocks,
                  dataset_id=dataset_id, syntax=syntax)


# =========================
# PCA
# =========================

def pca_analysis(df, dataset_id=None, variables=None, n_components=5, **_):
    from sklearn.decomposition import PCA as SkPCA
    from sklearn.preprocessing import StandardScaler

    vars_ = variables or []
    if not vars_ or len(vars_) < 2:
        return result("pca", "PCA", [warning("Need at least 2 variables.")],
                      dataset_id=dataset_id)

    X = df[vars_].dropna().values
    n, p = X.shape
    if n < 3:
        return result("pca", "PCA", [warning("Need at least 3 complete observations.")],
                      dataset_id=dataset_id)

    scaler = StandardScaler()
    X_std = scaler.fit_transform(X)

    n_comp = min(p, int(n_components))

    pca = SkPCA(n_components=n_comp)
    scores = pca.fit_transform(X_std)

    eigvals = pca.explained_variance_
    var_ratio = pca.explained_variance_ratio_
    cum_var = np.cumsum(var_ratio)
    loadings = pca.components_.T * np.sqrt(eigvals)

    blocks = [
        info(f"Analyzed {p} variables across {n} observations."),
        table(
            "Eigenvalues & Variance Explained",
            [{"name": "Component", "type": "str"}, {"name": "Eigenvalue", "type": "str"},
             {"name": "Variance %", "type": "str"}, {"name": "Cumulative %", "type": "str"}],
            [
                [f"PC{i+1}", f"{e:.4f}", f"{v*100:.1f}%", f"{c*100:.1f}%"]
                for i, (e, v, c) in enumerate(zip(eigvals, var_ratio, cum_var))
            ],
        ),
        table(
            "Component Loadings",
            [{"name": "Variable", "type": "str"}] + [{"name": f"PC{i+1}", "type": "str"} for i in range(n_comp)],
            [
                [vars_[j]] + [f"{loadings[j, i]:.4f}" for i in range(n_comp)]
                for j in range(p)
            ],
        ),
    ]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=[f"PC{i+1}" for i in range(n_comp)],
                         y=var_ratio, name="Individual"))
    fig.add_trace(go.Scatter(x=[f"PC{i+1}" for i in range(n_comp)],
                             y=cum_var, mode="lines+markers", name="Cumulative"))
    fig.update_layout(template="plotly_dark", height=380,
                      title="Scree Plot", yaxis_title="Variance Explained")
    blocks.append(figure("Scree Plot", fig))

    n_keep = int(np.sum(eigvals > 1.0)) or 1
    blocks.append(success(
        f"Kaiser criterion suggests {n_keep} component(s) "
        f"(eigenvalue > 1). Total variance explained: {cum_var[-1]*100:.1f}%."
    ))

    return result("pca", "PCA", blocks, dataset_id=dataset_id)


# =========================
# CLUSTER ANALYSIS (K-Means)
# =========================

def cluster_analysis(df, dataset_id=None, variables=None, k=3, **_):
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler

    vars_ = variables or []
    if not vars_ or len(vars_) < 2:
        return result("cluster", "Cluster Analysis",
                      [warning("Need at least 2 variables.")],
                      dataset_id=dataset_id)

    X = df[vars_].dropna().values
    n = X.shape[0]
    if n < 4:
        return result("cluster", "Cluster Analysis",
                      [warning("Need at least 4 complete observations.")],
                      dataset_id=dataset_id)

    k = max(2, min(int(k), n - 1))

    scaler = StandardScaler()
    X_std = scaler.fit_transform(X)

    km = KMeans(n_clusters=k, n_init=10, random_state=42)
    labels = km.fit_predict(X_std)
    centers = km.cluster_centers_
    inertia = km.inertia_

    sizes = [int(np.sum(labels == i)) for i in range(k)]
    within_ss = []
    for i in range(k):
        mask = labels == i
        if mask.sum() > 0:
            within_ss.append(float(np.sum((X_std[mask] - centers[i]) ** 2)))
        else:
            within_ss.append(0.0)

    blocks = [
        info(f"K-Means with k={k} clusters on {n} observations, {X.shape[1]} variables."),
        table(
            "Cluster Sizes",
            [{"name": "Cluster", "type": "str"}, {"name": "Size", "type": "str"}, {"name": "Within SS", "type": "str"}],
            [[f"Cluster {i+1}", s, f"{w:.2f}"] for i, (s, w) in enumerate(zip(sizes, within_ss))],
        ),
        table(
            "Cluster Centers (standardized)",
            [{"name": "Variable", "type": "str"}] + [{"name": f"Cluster {i+1}", "type": "str"} for i in range(k)],
            [
                [vars_[j]] + [f"{centers[i, j]:.4f}" for i in range(k)]
                for j in range(X.shape[1])
            ],
        ),
        info(f"Total within-cluster SS: {inertia:.2f}"),
    ]

    if X.shape[1] >= 2:
        from sklearn.decomposition import PCA as SkPCA
        pca = SkPCA(n_components=2)
        X2 = pca.fit_transform(X_std)
        fig = go.Figure()
        colors = px.colors.qualitative.Plotly[:k]
        for i in range(k):
            mask = labels == i
            fig.add_trace(go.Scatter(
                x=X2[mask, 0], y=X2[mask, 1], mode="markers",
                name=f"Cluster {i+1}",
                marker=dict(color=colors[i], size=5, opacity=0.7),
            ))
        fig.add_trace(go.Scatter(
            x=pca.transform(centers)[:, 0], y=pca.transform(centers)[:, 1],
            mode="markers", marker=dict(color="white", size=12, symbol="x"),
            name="Centroids",
        ))
        fig.update_layout(template="plotly_dark", height=420,
                          title=f"K-Means Clustering (k={k})",
                          xaxis_title="PC1", yaxis_title="PC2")
        blocks.append(figure("Cluster Plot", fig))

    blocks.append(success(f"Clustering complete. {k} clusters identified."))

    return result("cluster", "Cluster Analysis", blocks, dataset_id=dataset_id)
