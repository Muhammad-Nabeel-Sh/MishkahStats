"""Multivariate Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from .shared import finalize_figure, _gen_corr


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


# =========================
# WIDGETS
# =========================


def pca_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    n_groups = int(_opt(controls, "num_groups", 3))
    separation = float(_num(controls, "separation", 2.0))
    n_features = int(_opt(controls, "n_features", 5))
    show_ellipse = bool(_num(controls, "show_ellipse", True))

    k, n_f = int(n_groups), int(n_features)
    np.random.seed(42)
    X_list, y_list = [], []
    for i in range(k):
        center = np.random.uniform(-separation, separation, n_f) * (i / max(k - 1, 1))
        X_list.append(np.random.normal(center, 1, (n // k, n_f)))
        y_list.append(np.full(n // k, i))
    X = np.vstack(X_list)
    y = np.concatenate(y_list)
    pca = PCA(n_components=2)
    X_pca = pca.fit_transform(StandardScaler().fit_transform(X))
    var_expl = pca.explained_variance_ratio_
    colors = px.colors.qualitative.Plotly[:k]
    fig = go.Figure()
    for i in range(k):
        mask = y == i
        fig.add_trace(
            go.Scatter(
                x=X_pca[mask, 0],
                y=X_pca[mask, 1],
                mode="markers",
                name=f"Group {i}",
                marker=dict(color=colors[i], size=5, opacity=0.7),
                hovertemplate=f"Group {i}<br>PC1 = %{{x:.2f}}<br>PC2 = %{{y:.2f}}<extra></extra>",
            )
        )
        if show_ellipse and mask.sum() > 2:
            x_c, y_c = np.mean(X_pca[mask, 0]), np.mean(X_pca[mask, 1])
            angle = np.linspace(0, 2 * np.pi, 50)
            cov_ = np.cov(X_pca[mask].T)
            try:
                eigvals2, eigvecs = np.linalg.eigh(cov_)
                order = eigvals2.argsort()[::-1]
                eigvals2, eigvecs = eigvals2[order], eigvecs[:, order]
                theta = np.arctan2(eigvecs[1, 0], eigvecs[0, 0])
                a, b = 2 * np.sqrt(eigvals2[0]), 2 * np.sqrt(eigvals2[1])
                x_e = (
                    x_c
                    + a * np.cos(theta) * np.cos(angle)
                    - b * np.sin(theta) * np.sin(angle)
                )
                y_e = (
                    y_c
                    + a * np.sin(theta) * np.cos(angle)
                    + b * np.cos(theta) * np.sin(angle)
                )
                fig.add_trace(
                    go.Scatter(
                        x=x_e,
                        y=y_e,
                        mode="lines",
                        line=dict(color=colors[i], width=1.5, dash="dash"),
                        showlegend=False,
                    )
                )
            except Exception:
                pass
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title=f"PC1 ({var_expl[0]:.1%} variance)",
        yaxis_title=f"PC2 ({var_expl[1]:.1%} variance)",
    )
    return finalize_figure(fig, height=400)


def manova_graph(controls, dataset=None):
    n = int(_num(controls, "samples_per_group", 30))
    n_groups = int(_opt(controls, "num_groups", 3))
    n_dims = int(_opt(controls, "num_dvs", 2))
    effect = float(_num(controls, "separation_effect", 2.0))
    show_centroids = bool(_num(controls, "show_centroids", True))

    k = int(n_groups)
    d = int(n_dims)
    np.random.seed(42)
    groups, names, colors = [], [], []
    for i in range(k):
        center = np.full(d, i * effect)
        cov = np.eye(d) * 0.5
        groups.append(np.random.multivariate_normal(center, cov, n))
        names.append(f"Group {chr(65 + i)}")
        colors.append(px.colors.qualitative.Plotly[i])
    fig = go.Figure()
    if d == 2:
        for i, (g, name, color) in enumerate(zip(groups, names, colors)):
            fig.add_trace(
                go.Scatter(
                    x=g[:, 0],
                    y=g[:, 1],
                    mode="markers",
                    name=name,
                    marker=dict(color=color, size=5, opacity=0.7),
                    hovertemplate=f"{name}<br>DV1 = %{{x:.2f}}<br>DV2 = %{{y:.2f}}<extra></extra>",
                )
            )
            if show_centroids:
                fig.add_trace(
                    go.Scatter(
                        x=[np.mean(g[:, 0])],
                        y=[np.mean(g[:, 1])],
                        mode="markers",
                        marker=dict(color=color, size=15, symbol="x"),
                        showlegend=False,
                    )
                )
        fig.update_layout(
            height=400,
            margin=dict(l=10, r=10, t=30, b=10),
            hovermode="closest",
            xaxis_title="DV1",
            yaxis_title="DV2",
        )
    else:
        for i, (g, name, color) in enumerate(zip(groups, names, colors)):
            fig.add_trace(
                go.Scatter3d(
                    x=g[:, 0],
                    y=g[:, 1],
                    z=g[:, 2],
                    mode="markers",
                    name=name,
                    marker=dict(color=color, size=4, opacity=0.7),
                    hovertemplate=f"{name}<br>DV1=%{{x:.2f}}<br>DV2=%{{y:.2f}}<br>DV3=%{{z:.2f}}<extra></extra>",
                )
            )
            if show_centroids:
                fig.add_trace(
                    go.Scatter3d(
                        x=[np.mean(g[:, 0])],
                        y=[np.mean(g[:, 1])],
                        z=[np.mean(g[:, 2])],
                        mode="markers",
                        marker=dict(color=color, size=8, symbol="diamond"),
                        showlegend=False,
                    )
                )
        fig.update_layout(
            height=450,
            margin=dict(l=10, r=10, t=30, b=10),
            scene=dict(
                xaxis_title="DV1",
                yaxis_title="DV2",
                zaxis_title="DV3",
                camera=dict(eye=dict(x=1.5, y=1.5, z=0.8)),
            ),
        )
    return finalize_figure(fig, height=None)


def cluster_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 150))
    k_true = int(_opt(controls, "true_clusters", 3))
    separation = float(_num(controls, "separation", 2.0))
    n_features = int(_opt(controls, "project_features", 2))
    show_centers = bool(_num(controls, "show_centers", True))

    k, n_f = int(k_true), int(n_features)
    np.random.seed(42)
    if n_f == 2:
        centers = [
            [
                np.cos(2 * np.pi * i / k) * separation,
                np.sin(2 * np.pi * i / k) * separation,
            ]
            for i in range(k)
        ]
        X = np.vstack(
            [np.random.normal(centers[i], 0.5, (n // k, 2)) for i in range(k)]
        )
    else:
        X_list = []
        for i in range(k):
            center = np.random.uniform(-separation, separation, n_f) * (
                i / max(k - 1, 1)
            )
            X_list.append(np.random.normal(center, 1, (n // k, n_f)))
        X = np.vstack(X_list)
        X = PCA(n_components=2).fit_transform(StandardScaler().fit_transform(X))
    kmeans = KMeans(n_clusters=k, n_init=10, random_state=42)
    labels = kmeans.fit_predict(X)
    centers2 = kmeans.cluster_centers_
    colors = px.colors.qualitative.Plotly[:k]
    fig = go.Figure()
    for i in range(k):
        mask = labels == i
        fig.add_trace(
            go.Scatter(
                x=X[mask, 0],
                y=X[mask, 1],
                mode="markers",
                name=f"Cluster {i}",
                marker=dict(color=colors[i], size=5, opacity=0.6),
                hovertemplate=f"Cluster {i}<br>x = %{{x:.2f}}<br>y = %{{y:.2f}}<extra></extra>",
            )
        )
    if show_centers:
        fig.add_trace(
            go.Scatter(
                x=centers2[:, 0],
                y=centers2[:, 1],
                mode="markers",
                marker=dict(
                    color="black",
                    size=12,
                    symbol="x",
                    line=dict(color="white", width=1),
                ),
                name="Centers",
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="PC1 / Feature 1",
        yaxis_title="PC2 / Feature 2",
    )
    return finalize_figure(fig, height=400)


def scatter3d_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    n_groups = int(_opt(controls, "num_groups", 2))
    correlation = float(_num(controls, "correlation", 0.5))
    spread = float(_num(controls, "spread", 1.0))
    rotate = bool(_num(controls, "auto_rotate", True))

    k = int(n_groups)
    np.random.seed(42)
    cov_mat = np.array(
        [
            [1, correlation, correlation],
            [correlation, 1, correlation],
            [correlation, correlation, 1],
        ]
    )
    eigvals = np.linalg.eigvalsh(cov_mat)
    if min(eigvals) <= 0:
        cov_mat += np.eye(3) * (abs(min(eigvals)) + 0.01)
    colors = px.colors.qualitative.Plotly[:k]
    fig = go.Figure()
    for i in range(k):
        offset = np.full(3, i * spread * 1.5)
        data = np.random.multivariate_normal(offset, cov_mat * spread, n // k)
        fig.add_trace(
            go.Scatter3d(
                x=data[:, 0],
                y=data[:, 1],
                z=data[:, 2],
                mode="markers",
                name=f"Group {chr(65 + i)}" if k > 1 else "Data",
                marker=dict(
                    color=colors[i] if k > 1 else "#4C78A8", size=4, opacity=0.7
                ),
                hovertemplate=f"{'Group ' + chr(65 + i) if k > 1 else 'Point'}"
                f"<br>X=%{{x:.2f}}<br>Y=%{{y:.2f}}<br>Z=%{{z:.2f}}<extra></extra>",
            )
        )
    fig.update_layout(
        height=450,
        margin=dict(l=10, r=10, t=30, b=10),
        scene=dict(
            xaxis_title="X",
            yaxis_title="Y",
            zaxis_title="Z",
            camera=dict(eye=dict(x=1.5, y=1.5, z=0.8)),
        ),
    )
    return finalize_figure(fig, height=450)


def parallel_coords_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    n_dims = int(_opt(controls, "n_dims", 5))
    n_clusters = int(_opt(controls, "n_clusters", 2))

    np.random.seed(42)
    k = int(n_dims)
    c = int(n_clusters)
    cluster_centers = np.random.uniform(-3, 3, (c, k))
    data_list = []
    labels = []
    for i in range(c):
        n_per = n // c
        data_list.append(np.random.normal(cluster_centers[i], 0.6, (n_per, k)))
        labels.extend([i] * n_per)
    X = np.vstack(data_list)[:n]
    labels = np.array(labels[:n])
    col_names = [f"Dim {i+1}" for i in range(k)]
    df = pd.DataFrame(X, columns=col_names)
    df["Cluster"] = labels
    fig = px.parallel_coordinates(
        df, color="Cluster", dimensions=col_names, color_continuous_scale="Viridis"
    )
    fig.update_layout(height=500, margin=dict(l=10, r=10, t=30, b=10))
    return finalize_figure(fig, height=500)


def contour_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 300))
    bw = float(_num(controls, "bandwidth", 0.3))
    dist = _opt(controls, "distribution", "Bivariate Normal")

    np.random.seed(42)
    if dist == "Bivariate Normal":
        x = np.random.normal(0, 1, n)
        y = np.random.normal(0, 1, n)
    elif dist == "Two Clusters":
        x = np.concatenate(
            [np.random.normal(-2, 0.8, n // 2), np.random.normal(2, 0.8, n // 2)]
        )
        y = np.concatenate(
            [np.random.normal(0, 0.8, n // 2), np.random.normal(0, 0.8, n // 2)]
        )
    else:
        angles = np.random.uniform(0, 2 * np.pi, n)
        radii = np.random.normal(2, 0.4, n)
        x = radii * np.cos(angles)
        y = radii * np.sin(angles)
    kde = stats.gaussian_kde(np.vstack([x, y]), bw_method=bw)
    xi, yi = np.meshgrid(
        np.linspace(min(x) - 1, max(x) + 1, 50), np.linspace(min(y) - 1, max(y) + 1, 50)
    )
    zi = kde(np.vstack([xi.ravel(), yi.ravel()])).reshape(xi.shape)
    fig = go.Figure()
    fig.add_trace(
        go.Contour(
            x=xi[0],
            y=yi[:, 0],
            z=zi,
            colorscale="Viridis",
            contours=dict(coloring="heatmap"),
            hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<br>density=%{z:.4f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            marker=dict(color="white", size=2, opacity=0.3),
            name="Data",
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="X",
        yaxis_title="Y",
    )
    return finalize_figure(fig, height=400)


# =========================
# CONTROLS SCHEMAS + HELP
# =========================

_PCA_HELP = {
    "interpretation": ["PCs = directions of max variance",
                       "Close points = similar profiles",
                       "Separated groups = distinct clusters",
                       "Ellipses = 95% confidence region",
                       "Axis labels show % variance explained"],
    "when_to_use": ["Reduce dimensionality",
                    "Visualize high-dim data",
                    "Check for natural clusters",
                    "Exploratory data analysis"],
    "tests": ["MANOVA (on PCs or raw)",
              "Factor analysis",
              "K-means clustering",
              "PERMANOVA"],
    "mistake": "PCA assumes linear relationships. Non-linear structure (e.g., U-shape, spiral) will NOT be captured. Use t-SNE or UMAP for non-linear dimensionality reduction.",
}

_MANOVA_HELP = {
    "interpretation": ["Each color = one group",
                       "Distance between = group difference",
                       "Overlap = no significant difference",
                       "X marks = group centroid (mean)",
                       "Ellipsoid shape = covariance"],
    "when_to_use": ["Compare groups on multiple DVs",
                    "Control for correlated outcomes",
                    "Multivariate experimental design",
                    "Protect against inflated Type I error"],
    "tests": ["Pillai's Trace",
              "Wilks' Lambda",
              "Hotelling-Lawley Trace",
              "Roy's Largest Root"],
    "mistake": "MANOVA requires multivariate normality and homogeneity of covariance matrices. Violations inflate Type I error. When assumptions fail, consider PERMANOVA or non-parametric alternatives.",
}

_CLUSTER_HELP = {
    "interpretation": ["Each color = discovered cluster",
                       "X marks = cluster center",
                       "Tight clusters = well-separated",
                       "Overlap = ambiguous assignment",
                       "K-means assumes spherical clusters"],
    "when_to_use": ["Discover natural groupings",
                    "Segment patients/populations",
                    "Pattern recognition",
                    "Exploratory data mining"],
    "tests": ["Silhouette score",
              "Elbow method (WCSS)",
              "Gap statistic",
              "Davies-Bouldin index"],
    "mistake": "K-means requires specifying k beforehand and assumes spherical, equally-sized clusters. Elongated or irregular clusters will be incorrectly split. Use DBSCAN or GMM for complex shapes.",
}

_SCATTER3D_HELP = {
    "interpretation": ["Each axis = one variable",
                       "Position in 3D space = multi-dim profile",
                       "Clusters = groups with similar profiles",
                       "Rotation reveals different patterns",
                       "Elliptical shape = correlated variables"],
    "when_to_use": ["Explore 3-variable relationships",
                    "Identify 3D clusters",
                    "Present multivariate patterns",
                    "Interactive data exploration"],
    "tests": ["MANOVA",
              "Multivariate regression",
              "Canonical correlation",
              "3D PCA visualization"],
    "mistake": "3D plots can obscure patterns depending on viewing angle. Always rotate and view from multiple perspectives. Pre-projected 2D views (PCA) often reveal structure more clearly.",
}

_PARCOORDS_HELP = {
    "interpretation": ["Each vertical axis = one variable",
                       "Each line = one observation",
                       "Crossing lines = negative correlation",
                       "Parallel lines = positive correlation"],
    "when_to_use": ["Visualize high-dimensional data",
                    "Identify variable relationships",
                    "Find multivariate patterns",
                    "Complement to PCA"],
    "tests": ["MANOVA",
              "Canonical correlation",
              "Discriminant analysis",
              "Cluster validation"],
    "mistake": "Axis order affects interpretation. Reorder axes to highlight patterns. Too many observations creates clutter — consider sampling.",
}

_CONTOUR_HELP = {
    "interpretation": ["Lines = constant density",
                       "Closer lines = steeper gradient",
                       "Peaks = dense regions",
                       "Color = density intensity"],
    "when_to_use": ["Visualize 2D distribution",
                    "Identify density peaks",
                    "Replace scatter for large n",
                    "Topographic data display"],
    "tests": ["Bivariate normality test",
              "Hotelling's T-squared",
              "Multivariate outlier test",
              "Kernel density estimation"],
    "mistake": "Bandwidth changes contours dramatically. Too low = spikes, too high = oversmoothed. Use cross-validation.",
}


GRAPHS = {
    "PCA Scatter Plot": _spec("pca-scatter-plot", pca_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 100},
        {"name": "num_groups", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "separation", "kind": "number", "min": 0.0, "max": 5.0, "step": 0.1, "default": 2.0},
        {"name": "n_features", "kind": "select", "options": [5, 10, 20], "default": 5},
        {"name": "show_ellipse", "kind": "boolean", "default": True},
    ], _PCA_HELP),
    "MANOVA Group Clouds": _spec("manova-group-clouds", manova_graph, [
        {"name": "samples_per_group", "kind": "number", "min": 10, "max": 100, "step": 1, "default": 30},
        {"name": "num_groups", "kind": "select", "options": [2, 3], "default": 3},
        {"name": "num_dvs", "kind": "select", "options": [2, 3], "default": 2},
        {"name": "separation_effect", "kind": "number", "min": 0.0, "max": 5.0, "step": 0.1, "default": 2.0},
        {"name": "show_centroids", "kind": "boolean", "default": True},
    ], _MANOVA_HELP),
    "Cluster Visualization": _spec("cluster-visualization", cluster_graph, [
        {"name": "sample_size", "kind": "number", "min": 30, "max": 500, "step": 10, "default": 150},
        {"name": "true_clusters", "kind": "select", "options": [2, 3, 4, 5], "default": 3},
        {"name": "separation", "kind": "number", "min": 0.5, "max": 5.0, "step": 0.1, "default": 2.0},
        {"name": "project_features", "kind": "select", "options": [2, 5, 10], "default": 2},
        {"name": "show_centers", "kind": "boolean", "default": True},
    ], _CLUSTER_HELP),
    "3D Scatter Explorer": _spec("3d-scatter-explorer", scatter3d_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 100},
        {"name": "num_groups", "kind": "select", "options": [1, 2, 3], "default": 2},
        {"name": "correlation", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.05, "default": 0.5},
        {"name": "spread", "kind": "number", "min": 0.2, "max": 3.0, "step": 0.1, "default": 1.0},
        {"name": "auto_rotate", "kind": "boolean", "default": True},
    ], _SCATTER3D_HELP),
    "Parallel Coordinates Plot": _spec("parallel-coordinates-plot", parallel_coords_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 500, "step": 10, "default": 200},
        {"name": "n_dims", "kind": "select", "options": [4, 5, 6, 7, 8], "default": 5},
        {"name": "n_clusters", "kind": "select", "options": [2, 3, 4], "default": 2},
    ], _PARCOORDS_HELP),
    "Contour Plot": _spec("contour-plot", contour_graph, [
        {"name": "sample_size", "kind": "number", "min": 100, "max": 1000, "step": 10, "default": 300},
        {"name": "bandwidth", "kind": "number", "min": 0.1, "max": 1.0, "step": 0.05, "default": 0.3},
        {"name": "distribution", "kind": "select",
         "options": ["Bivariate Normal", "Two Clusters", "Donut"], "default": "Bivariate Normal"},
    ], _CONTOUR_HELP),
}
