"""Factor Analysis (Phase 5, migrated from features/factor_analysis.py).

Pure function `factor_analysis(df, spec, ...) -> Result`. Ports PCA / Principal
Axis Factoring with varimax/promax rotation, KMO + Bartlett's sphericity,
parallel analysis, scree/variance plots, loadings/clustering/communalities,
Cronbach's alpha reliability, and a factor-score biplot.

No Streamlit calls — output is emit as result blocks (text/table/figure/callouts).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats as sp_stats

import cancellation
from results import (
    step,
    figure,
    info,
    result,
    success,
    table,
    text,
    warning,
    num,
    format_p_value,
)


# ── HELPERS (ported verbatim from the legacy module) ──


def _as_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


def _varimax(loadings, gamma=1.0, max_iter=500, tol=1e-6):
    p, k = loadings.shape
    rotation = np.eye(k)
    d = 0
    for i in range(max_iter):
        loadings_rot = loadings @ rotation
        u, s, vh = np.linalg.svd(
            loadings.T
            @ (
                loadings_rot**3
                - (gamma / p)
                * (loadings_rot * np.sum(loadings_rot**2, axis=0, keepdims=True))
            )
        )
        rotation_new = u @ vh
        d_new = np.sum(s)
        if np.abs(d_new - d) < tol:
            break
        rotation = rotation_new
        d = d_new
    return loadings @ rotation, rotation


def _promax(loadings_rotated, power=4):
    k = loadings_rotated.shape[1]
    target = (
        loadings_rotated
        / (np.sum(loadings_rotated**2, axis=1, keepdims=True) + 1e-10) ** 0.5
    )
    target = np.abs(target) ** (power - 1) * target
    t_mat = np.linalg.inv(loadings_rotated.T @ loadings_rotated) @ (
        loadings_rotated.T @ target
    )
    promax_loadings = loadings_rotated @ t_mat
    norm = np.sqrt(np.sum(promax_loadings**2, axis=0, keepdims=True))
    return promax_loadings / np.where(norm == 0, 1, norm)


def _kmo(corr_matrix):
    corr_inv = np.linalg.inv(corr_matrix)
    partial_cov = -corr_inv / np.sqrt(np.outer(np.diag(corr_inv), np.diag(corr_inv)))
    np.fill_diagonal(partial_cov, 0)
    partial_corr = -partial_cov
    np.fill_diagonal(partial_corr, 1)
    corr_sq = corr_matrix**2
    np.fill_diagonal(corr_sq, 0)
    partial_sq = partial_corr**2
    np.fill_diagonal(partial_sq, 0)
    kmo_num = np.sum(corr_sq, axis=1)
    kmo_den = kmo_num + np.sum(partial_sq, axis=1)
    kmo_per_var = kmo_num / kmo_den
    kmo_total = np.sum(corr_sq) / (np.sum(corr_sq) + np.sum(partial_sq))
    return kmo_total, kmo_per_var


def _bartlett_sphericity(corr_matrix, n):
    p = corr_matrix.shape[0]
    det_corr = np.linalg.det(corr_matrix)
    chi2 = -((n - 1) - (2 * p + 5) / 6) * np.log(det_corr)
    df = p * (p - 1) // 2
    p_val = sp_stats.chi2.sf(chi2, df)
    return chi2, df, p_val


def _parallel_analysis(corr_matrix, n, n_sim=100, seed=42):
    p = corr_matrix.shape[0]
    rng = np.random.default_rng(seed)
    obs_eigenvalues = np.linalg.eigh(corr_matrix)[0][::-1]
    sim_eigenvalues = np.zeros((n_sim, p))
    for i in cancellation.checked(range(n_sim)):
        sim_data = rng.normal(0, 1, size=(n, p))
        sim_corr = np.corrcoef(sim_data, rowvar=False)
        sim_eigenvalues[i] = np.linalg.eigh(sim_corr)[0][::-1]
    sim_mean = sim_eigenvalues.mean(axis=0)
    sim_95 = np.percentile(sim_eigenvalues, 95, axis=0)
    return obs_eigenvalues, sim_mean, sim_95


def _cronbach(items: np.ndarray):
    """items shape (n, k). Returns (alpha, item_rest, alpha_if_deleted)."""
    k = items.shape[1]
    if k < 2 or items.shape[0] < 3:
        return None, None, None
    item_vars = items.var(axis=0, ddof=1)
    total_var = items.sum(axis=1).var(ddof=1)
    alpha = (k / (k - 1)) * (1 - item_vars.sum() / total_var)
    item_rest = []
    alpha_del = []
    for i in range(k):
        rest = np.delete(items, i, axis=1).sum(axis=1)
        r = np.corrcoef(items[:, i], rest)[0, 1]
        item_rest.append(r)
        rest_vars = np.delete(item_vars, i)
        rest_total = rest.var(ddof=1)
        if (k - 1) > 1:
            a = ((k - 1) / (k - 2)) * (1 - rest_vars.sum() / rest_total)
        else:
            a = np.nan
        alpha_del.append(a)
    return alpha, np.array(item_rest), np.array(alpha_del)


def _alpha_interpretation(alpha):
    if alpha >= 0.9:
        return "Excellent"
    if alpha >= 0.8:
        return "Good"
    if alpha >= 0.7:
        return "Acceptable"
    if alpha >= 0.6:
        return "Questionable"
    if alpha >= 0.5:
        return "Poor"
    return "Unacceptable"


def _kmo_interpretation(kmo):
    if kmo >= 0.9:
        return "Marvelous"
    if kmo >= 0.8:
        return "Meritorious"
    if kmo >= 0.7:
        return "Middling"
    if kmo >= 0.6:
        return "Mediocre"
    return "Miserable"


# ── MAIN ──


def factor_analysis(
    df,
    dataset_id,
    variables,
    method="Principal Component Analysis (PCA)",
    criterion="Eigenvalue > 1 (Kaiser)",
    n_factors=None,
    rotation="Varimax (Orthogonal)",
    suppress=True,
    group=None,
    show_biplot=True,
    alpha: float = 0.05,
    **_,
):
    """Pure factor-analysis compute. `variables` is a list of numeric column names."""
    if not variables or len(variables) < 3:
        raise ValueError("Factor analysis requires at least 3 numeric variables.")

    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")

    suppress = _as_bool(suppress)
    show_biplot = _as_bool(show_biplot)

    col_names = list(variables)
    clean = df[col_names].apply(pd.to_numeric, errors="coerce").dropna()
    n, p = clean.shape
    if n < 3:
        raise ValueError("Not enough complete observations after removing missing data.")
    if p < 3:
        raise ValueError("Factor analysis requires at least 3 numeric variables.")

    # zero / near-zero variance guard
    variances = clean.var(ddof=1)
    zero_var = variances[variances < 1e-10].index.tolist()
    if zero_var:
        raise ValueError(
            "Columns with zero or near-zero variance detected: "
            + ", ".join(zero_var)
            + ". Remove them and try again."
        )

    # standardize
    X = (clean - clean.mean()) / clean.std(ddof=0).replace(0, 1)
    X_array = X.values
    corr_matrix = np.corrcoef(X_array, rowvar=False)
    if not np.all(np.isfinite(corr_matrix)):
        raise ValueError(
            "The correlation matrix contains NaN or infinite values. "
            "Check your data for constant or missing columns."
        )

    blocks = []
    dropped = n_orig = len(df)
    if n < dropped:
        n_orig = len(df)
        blocks.append(
            warning(
                f"Dropped {n_orig - n} row(s) with missing values. "
                f"Using {n} complete observations."
            )
        )

    # ── Step 1: correlation matrix ──
    fig_corr = go.Figure(
        data=go.Heatmap(
            z=corr_matrix,
            x=col_names,
            y=col_names,
            colorscale="RdBu_r",
            zmin=-1,
            zmax=1,
            text=np.round(corr_matrix, 2),
            texttemplate="%{text}",
            hovertemplate="%{x} vs %{y}: %{z:.3f}<extra></extra>",
        )
    )
    fig_corr.update_layout(
        template="plotly_dark",
        height=500,
        title="Correlation Matrix",
        xaxis=dict(tickangle=45),
        margin=dict(l=10, r=10, t=40, b=80),
    )
    blocks.append(figure("Correlation Matrix", fig_corr))
    blocks.append(
        info(
            "Factor analysis starts with the correlation matrix. Variables that "
            "correlate highly within clusters and weakly across clusters suggest "
            "latent factors."
        )
    )

    # ── Step 2: sampling adequacy ──
    kmo_total, kmo_per_var = _kmo(corr_matrix)
    chi2, bart_df, bart_p = _bartlett_sphericity(corr_matrix, n)
    kmo_interp = _kmo_interpretation(kmo_total)

    blocks.append(
        table(
            "Sampling Adequacy",
            [
                {"name": "Statistic", "type": "str"},
                {"name": "Value", "type": "str"},
            ],
            [
                ["KMO (Overall)", num(kmo_total, ".4f")],
                ["Bartlett χ²", num(chi2, ".2f")],
                ["Bartlett df", f"{int(bart_df)}"],
                ["Bartlett p-value", num(bart_p, ".6f")],
            ],
        )
    )
    if kmo_total >= 0.6:
        blocks.append(
            success(f"KMO = {kmo_total:.4f} — {kmo_interp}. Correlations are adequate.")
        )
    else:
        blocks.append(
            warning(
                f"KMO = {kmo_total:.4f} — {kmo_interp}. Data may not be suitable for "
                "factor analysis."
            )
        )
    if bart_p < alpha:
        blocks.append(
            success(
                "Bartlett's test is significant — the correlation matrix is not "
                "an identity matrix. Data are suitable for factor analysis."
            )
        )
    else:
        blocks.append(
            warning(
                "Bartlett's test is NOT significant — the correlation matrix may "
                "not differ enough from identity for meaningful factor extraction."
            )
        )

    blocks.append(
        table(
            "KMO per Variable",
            [
                {"name": "Variable", "type": "str"},
                {"name": "KMO", "type": "float", "format": ".4f"},
            ],
            [[col_names[i], kmo_per_var[i]] for i in range(p)],
        )
    )

    # ── Step 3: extraction ──
    try:
        eigenvalues, eigenvectors = np.linalg.eigh(corr_matrix)
    except np.linalg.LinAlgError:
        raise ValueError(
            "Eigenvalue decomposition did not converge. The data matrix is likely "
            "near-singular. Try removing highly correlated variables or increasing "
            "the sample size."
        )
    eigenvalues = eigenvalues[::-1]
    eigenvectors = eigenvectors[:, ::-1]
    total_var = eigenvalues.sum()

    try:
        obs_ev, sim_mean_ev, sim_95_ev = _parallel_analysis(
            corr_matrix, n, n_sim=100, seed=42
        )
    except np.linalg.LinAlgError:
        blocks.append(warning("Parallel analysis could not converge. Using Kaiser only."))
        obs_ev = eigenvalues.copy()
        sim_mean_ev = eigenvalues * 0.5
        sim_95_ev = eigenvalues * 0.7

    if criterion == "Eigenvalue > 1 (Kaiser)":
        n_fac = int(np.sum(eigenvalues > 1))
        n_fac = max(1, n_fac)
    elif criterion == "Fixed Number":
        max_f = min(p, 8)
        n_fac = int(n_factors) if n_factors else min(3, max_f)
        n_fac = max(1, min(n_fac, max_f))
    else:  # Scree + Parallel Analysis
        n_pa = int(np.sum(obs_ev > sim_95_ev))
        n_fac = max(1, n_pa)
        n_k1 = int(np.sum(eigenvalues > 1))
        blocks.append(
            info(
                f"Parallel analysis (95th percentile) retains {n_pa} factor(s); "
                f"Kaiser criterion retains {n_k1}."
            )
        )

    if n_fac >= p:
        n_fac = p - 1

    cum_var = np.cumsum(eigenvalues) / total_var * 100

    fig_scree = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=["Scree Plot", "Variance Explained"],
        column_widths=[0.6, 0.4],
    )
    fig_scree.add_trace(
        go.Scatter(
            x=list(range(1, p + 1)), y=eigenvalues, mode="lines+markers",
            marker=dict(color="#4C78A8", size=8), line=dict(color="#4C78A8"),
            name="Observed",
        ), row=1, col=1,
    )
    fig_scree.add_trace(
        go.Scatter(
            x=list(range(1, p + 1)), y=sim_mean_ev, mode="lines+markers",
            marker=dict(color="#54A24B", size=6, symbol="diamond"),
            line=dict(color="#54A24B", dash="dot"), name="Parallel (mean)",
        ), row=1, col=1,
    )
    fig_scree.add_trace(
        go.Scatter(
            x=list(range(1, p + 1)), y=sim_95_ev, mode="lines+markers",
            marker=dict(color="#E45756", size=6, symbol="diamond-open"),
            line=dict(color="#E45756", dash="dash"), name="Parallel (95th %ile)",
        ), row=1, col=1,
    )
    fig_scree.add_hline(
        y=1, line_dash="dash", line_color="white", opacity=0.3,
        annotation_text="Kaiser (λ=1)", row=1, col=1,
    )
    fig_scree.add_trace(
        go.Bar(
            x=list(range(1, p + 1)), y=eigenvalues / total_var * 100,
            marker_color="#54A24B", name="% Variance",
        ), row=1, col=2,
    )
    fig_scree.add_trace(
        go.Scatter(
            x=list(range(1, p + 1)), y=cum_var, mode="lines+markers",
            marker=dict(color="#B279A2", size=6), line=dict(color="#B279A2"),
            name="Cumulative %",
        ), row=1, col=2,
    )
    fig_scree.update_layout(
        template="plotly_dark", height=400, showlegend=True,
        margin=dict(l=10, r=10, t=40, b=10),
    )
    fig_scree.update_xaxes(title_text="Factor Number", row=1, col=1)
    fig_scree.update_xaxes(title_text="Factor Number", row=1, col=2)
    fig_scree.update_yaxes(title_text="Eigenvalue", row=1, col=1)
    fig_scree.update_yaxes(title_text="Variance (%)", row=1, col=2)
    blocks.append(figure("Scree Plot & Variance Explained", fig_scree))

    blocks.append(
        table(
            "Eigenvalues and Variance Explained",
            [
                {"name": "Factor", "type": "str"},
                {"name": "Eigenvalue", "type": "float", "format": ".4f"},
                {"name": "Parallel (95th)", "type": "float", "format": ".4f"},
                {"name": "% Variance", "type": "float", "format": ".2f"},
                {"name": "Cumulative %", "type": "float", "format": ".2f"},
            ],
            [
                [f"F{i+1}", eigenvalues[i], sim_95_ev[i],
                 eigenvalues[i] / total_var * 100, cum_var[i]]
                for i in range(p)
            ],
        )
    )

    # ── Step 4: loadings ──
    def _pca_loadings():
        return eigenvectors[:, :n_fac] * np.sqrt(eigenvalues[:n_fac])

    if "PCA" in method:
        loadings = _pca_loadings()
        communalities = np.sum(loadings**2, axis=1)
    else:
        try:
            h2_init = 1 - 1 / np.diag(np.linalg.inv(corr_matrix))
            paf_ok = True
        except np.linalg.LinAlgError:
            paf_ok = False

        if paf_ok:
            h2 = h2_init.copy()
            reduced = corr_matrix.copy()
            paf_failed = False
            for iteration in range(1000):
                np.fill_diagonal(reduced, h2)
                try:
                    evals, evecs = np.linalg.eigh(reduced)
                except np.linalg.LinAlgError:
                    paf_failed = True
                    break
                evals = evals[::-1]
                evecs = evecs[:, ::-1]
                loadings = evecs[:, :n_fac] * np.sqrt(
                    np.maximum(evals[:n_fac], 0)
                )
                h2_new = np.sum(loadings**2, axis=1)
                converged = np.max(np.abs(h2_new - h2)) < 1e-8
                h2 = h2_new
                if converged:
                    break
                np.fill_diagonal(reduced, 1)
            if paf_failed:
                blocks.append(
                    warning("PAF iteration failed. Falling back to PCA loadings.")
                )
                loadings = _pca_loadings()
                communalities = np.sum(loadings**2, axis=1)
            else:
                communalities = h2
                if np.any(h2 >= 0.999):
                    bad = ", ".join(str(variables[i]) for i in np.flatnonzero(h2 >= 0.999))
                    blocks.append(warning(
                        f"Heywood case: the communality of {bad} reached 1 (uniqueness ≤ 0), so its "
                        "loadings are not trustworthy. Try fewer factors, drop or combine the variable, "
                        "or use maximum likelihood with bounds (Exploratory Factor Analysis)."))
        else:
            blocks.append(
                warning("PAF could not invert the correlation matrix. Falling back to PCA loadings.")
            )
            loadings = _pca_loadings()
            communalities = np.sum(loadings**2, axis=1)

    # rotation
    if rotation == "Varimax (Orthogonal)":
        loadings_rot, _ = _varimax(loadings)
        rot_label = "Varimax-rotated"
    elif rotation == "Promax (Oblique)":
        loadings_var, _ = _varimax(loadings)
        loadings_rot = _promax(loadings_var, power=4)
        rot_label = "Promax-rotated"
    else:
        loadings_rot = loadings.copy()
        rot_label = "Unrotated"
    # A factor's sign is arbitrary; reflect each so its loadings sum to a positive number.
    loadings_rot = loadings_rot * np.where(loadings_rot.sum(axis=0) < 0, -1.0, 1.0)

    method_label = method.split("(")[0].strip()
    blocks.append(text(f"**Extracting {n_fac} factors using {method_label}**"))

    # loadings heatmap with optional suppression
    loadings_display = loadings_rot.copy()
    if suppress:
        loadings_display = np.where(np.abs(loadings_display) < 0.3, np.nan,
                                    loadings_display)

    fig_load = go.Figure(
        data=go.Heatmap(
            z=loadings_display,
            x=[f"F{i+1}" for i in range(n_fac)],
            y=col_names,
            colorscale="RdBu_r",
            zmin=-1,
            zmax=1,
            text=np.round(loadings_rot, 3),
            texttemplate="%{text}",
            hovertemplate="%{y} → %{x}: %{z:.3f}<extra></extra>",
        )
    )
    fig_load.update_layout(
        template="plotly_dark",
        height=min(600, 40 * p + 100),
        title=f"Factor Loadings ({rot_label})"
        + (" [|r| < 0.3 hidden]" if suppress else ""),
        margin=dict(l=10, r=10, t=40, b=10),
    )
    blocks.append(figure(f"Factor Loading Matrix ({rot_label})", fig_load))

    blocks.append(
        table(
            f"Factor Loading Matrix ({rot_label})",
            [{"name": "Variable", "type": "str"}]
            + [{"name": f"Factor {i+1}", "type": "float", "format": ".4f"}
               for i in range(n_fac)],
            [[col_names[i], *[loadings_rot[i, j] for j in range(n_fac)]]
             for i in range(p)],
        )
    )

    primary = np.argmax(np.abs(loadings_rot), axis=1)
    blocks.append(
        table(
            "Variable Clustering by Primary Factor",
            [
                {"name": "Variable", "type": "str"},
                {"name": "Primary Factor", "type": "str"},
                {"name": "Loading", "type": "float", "format": ".4f"},
            ],
            [
                [col_names[i], f"F{primary[i]+1}", loadings_rot[i, primary[i]]]
                for i in range(p)
            ],
        )
    )

    # ── Step 5: communalities ──
    blocks.append(
        table(
            "Communalities (variance explained by all factors)",
            [
                {"name": "Variable", "type": "str"},
                {"name": "Communality (h²)", "type": "float", "format": ".4f"},
                {"name": "Uniqueness", "type": "float", "format": ".4f"},
            ],
            [
                [col_names[i], communalities[i], 1 - communalities[i]]
                for i in range(p)
            ],
        )
    )
    low_comm = [col_names[i] for i in range(p) if communalities[i] < 0.3]
    if low_comm:
        blocks.append(
            info(
                "Low communality (< 0.3) for: " + ", ".join(low_comm)
                + ". These variables may not be well-represented by the factor "
                "solution and could be candidates for removal."
            )
        )

    # ── Step 6: Cronbach's alpha ──
    items = clean.values.astype(float)
    b_alpha, item_rest, alpha_del = _cronbach(items)
    if b_alpha is not None:
        alpha_interp = _alpha_interpretation(b_alpha)
        blocks.append(text("**Reliability Analysis (Cronbach's Alpha)**"))
        blocks.append(
            table(
                "Cronbach's Alpha",
                [
                    {"name": "Statistic", "type": "str"},
                    {"name": "Value", "type": "str"},
                ],
                [
                    ["Cronbach's α", num(b_alpha, ".4f")],
                    ["Interpretation", alpha_interp],
                    ["Number of Items", f"{items.shape[1]}"],
                    ["Observations", f"{items.shape[0]}"],
                ],
            )
        )
        blocks.append(
            table(
                "Item-Total Statistics",
                [
                    {"name": "Item", "type": "str"},
                    {"name": "Mean", "type": "float", "format": ".2f"},
                    {"name": "SD", "type": "float", "format": ".2f"},
                    {"name": "Item-Rest r", "type": "float", "format": ".4f"},
                    {"name": "α if Deleted", "type": "float", "format": ".4f"},
                ],
                [
                    [clean.columns[i], items[:, i].mean(),
                     items[:, i].std(ddof=1), item_rest[i],
                     (alpha_del[i] if not np.isnan(alpha_del[i]) else 0.0)]
                    for i in range(items.shape[1])
                ],
            )
        )
        notable = [
            f"Removing '{clean.columns[i]}' raises α to {alpha_del[i]:.4f}"
            for i in range(items.shape[1])
            if not np.isnan(alpha_del[i]) and alpha_del[i] > b_alpha
        ]
        if notable:
            blocks.append(info("Items that may improve reliability:\n" + "\n".join(
                f"- {n}" for n in notable)))
        if b_alpha < 0.7:
            blocks.append(
                warning(
                    "Alpha below 0.70 suggests items may not reliably measure a "
                    "single construct. Review which items are reducing consistency."
                )
            )
        else:
            blocks.append(
                success(
                    "Reliability is acceptable or better (α ≥ 0.70) — the items "
                    "demonstrate good internal consistency."
                )
            )

    # ── Step 7: factor score plot (needs ≥ 2 factors) ──
    if n_fac >= 2:
        if "PCA" in method:
            scores = X_array @ eigenvectors[:, :n_fac]
        else:
            scores = X_array @ loadings_rot

        fig_scores = go.Figure()
        colors = px.colors.qualitative.Plotly

        if group and group in df.columns:
            df_aligned = df.loc[clean.index]
            unique_vals = pd.unique(df_aligned[group])
            for idx, g in enumerate(unique_vals):
                mask = (df_aligned[group] == g).to_numpy()
                fig_scores.add_trace(
                    go.Scatter(
                        x=scores[mask, 0], y=scores[mask, 1], mode="markers",
                        marker=dict(size=6, color=colors[idx % len(colors)]),
                        name=str(g), legendgroup=str(g),
                    )
                )
        else:
            fig_scores.add_trace(
                go.Scatter(
                    x=scores[:, 0], y=scores[:, 1], mode="markers",
                    marker=dict(color="#4C78A8", size=6, opacity=0.6),
                    name="Observations",
                )
            )

        if show_biplot:
            score_range = max(np.abs(scores[:, 0]).max(), np.abs(scores[:, 1]).max())
            scale_factor = score_range * 0.85
            biplot_loadings = loadings_rot[:, :2] * scale_factor
            for i in range(p):
                fig_scores.add_annotation(
                    x=biplot_loadings[i, 0], y=biplot_loadings[i, 1],
                    text=col_names[i][:12], showarrow=True, arrowhead=2,
                    arrowsize=1.5, arrowwidth=2, arrowcolor="#E45756",
                    ax=0, ay=0, font=dict(color="#E45756", size=10), opacity=0.8,
                )
            theta = np.linspace(0, 2 * np.pi, 100)
            fig_scores.add_trace(
                go.Scatter(
                    x=scale_factor * np.cos(theta),
                    y=scale_factor * np.sin(theta),
                    mode="lines", line=dict(color="white", dash="dot", width=1),
                    opacity=0.15, name="Unit circle", showlegend=False,
                )
            )

        var1 = eigenvalues[0] / total_var * 100
        var2 = eigenvalues[1] / total_var * 100
        fig_scores.update_layout(
            template="plotly_dark", height=550,
            title=(f"Factor Score Plot with Biplot ({rot_label})" if show_biplot
                   else f"Factor Score Plot ({rot_label})"),
            xaxis_title=f"Factor 1 ({var1:.1f}% variance)",
            yaxis_title=f"Factor 2 ({var2:.1f}% variance)",
            margin=dict(l=10, r=10, t=40, b=10), hovermode="closest",
        )
        fig_scores.update_yaxes(scaleanchor="x", scaleratio=1)
        blocks.append(figure("Factor Score Plot", fig_scores))

    # ── interpretation ──
    blocks.append(
        text(
            "**Interpretation.** |Loading| ≥ 0.70 → excellent; ≥ 0.50 → practically "
            "significant; ≥ 0.30 → minimally acceptable. Cross-loadings "
            "(≥ 0.30 on two+ factors) suggest an ambiguous variable.\n\n"
            f"Current solution: {n_fac} factor(s) extracted using {method_label} "
            f"with {rot_label} rotation. KMO = {kmo_total:.4f} ({kmo_interp}). "
            f"Total variance explained: {cum_var[n_fac - 1]:.1f}% by {n_fac} "
            f"factor(s)."
        )
    )

    var_list = " ".join(col_names)
    a_txt = (f"Cronbach's α = {b_alpha:.3f} ({_alpha_interpretation(b_alpha)})"
             if b_alpha is not None else "not computed")
    steps = [
        step(1, "Standardise the variables and form their correlation matrix",
             r"z_{ij} = \frac{x_{ij} - \bar x_j}{s_j},\quad R = \frac{1}{n} Z^\top Z",
             subresult=f"n = {n} complete cases, p = {p} variables"),
        step(2, "Is the matrix factorable?",
             r"KMO = \frac{\sum r_{ij}^2}{\sum r_{ij}^2 + \sum q_{ij}^2},\quad "
             r"\chi^2 = -\left(n - 1 - \frac{2p + 5}{6}\right)\ln|R|",
             subresult=f"KMO = {kmo_total:.3f} ({kmo_interp}); Bartlett χ²({bart_df:.0f}) = {chi2:.2f}, "
                       f"{format_p_value(bart_p)}"),
        step(3, "Eigen-decomposition of R", r"R = V \Lambda V^\top,\quad \text{share}_k = \lambda_k / p",
             subresult="eigenvalues " + ", ".join(f"{e:.3f}" for e in eigenvalues[:min(p, 6)])
                       + (" …" if p > 6 else "")),
        step(4, "Number of factors", subresult=f"{criterion}: {n_fac} factor(s), explaining "
                                               f"{cum_var[n_fac - 1]:.1f}% of the total variance"),
        step(5, f"Extraction ({method_label})",
             r"L = V_k \Lambda_k^{1/2} \text{ (components)};\ \text{principal axis iterates on } R - \operatorname{diag}(1 - h^2)",
             subresult="communalities h² (sum of squared loadings): "
                       + ", ".join(f"{col_names[i]} {communalities[i]:.2f}" for i in range(min(p, 6)))
                       + (" …" if p > 6 else "")),
        step(6, f"Rotation ({rot_label})",
             subresult="varimax maximises the variance of the squared loadings within each factor (orthogonal); "
                       "promax raises them to a power and lets the factors correlate (oblique)"),
        step(7, "Internal consistency of the items",
             r"\alpha = \frac{p}{p-1}\left(1 - \frac{\sum s_j^2}{s_T^2}\right)", subresult=a_txt),
    ]
    return result(
        "factor_analysis", "Factor Analysis", blocks,
        dataset_id=dataset_id, steps=steps,
    )
